"""Independent two-App, 600-second owned carrier move/park supervision."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import subprocess
import struct
import sys
import threading
import time
import traceback

import _cr12_owned_process as legacy
import _cr12_owned_process as shared
import _cr12_private_user_config as prepare
from _cr12_carrier_motion_profile import PROFILE_NAME,PASS,TASK,MAX_APPS,MAX_TICKS,NAV_TICKS,RAW_NAME,profile_manifest,validate_profile_manifest
from run_cr12_carrier_move_park import ENTRY,validate_frozen_inputs

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion'
SELF_PATH=Path(__file__).resolve()
base=legacy
read_json,exclusive_json,sha=legacy.read_json,legacy.exclusive_json,legacy.sha
AUTHORIZATION_NAME='authorization.json'
REQUEST_SHA256='c03e83d77ae74213bb90eb346511ef899f9efcfba568ba185efc2090c211d95d'
MUTEX_NAME=r'Local\IsaacLabHARL_CR12_20261012_KinematicCarrierShortMotion'


def validate_cpu_evidence(frozen):
    evidence=frozen.get('cpu_evidence_sha256')
    if not isinstance(evidence,dict) or not evidence:
        raise ValueError('Actual targeted CPU evidence hashes required')
    covered=set()
    for name,digest in evidence.items():
        path=(ROOT/name).resolve(strict=True)
        if not path.is_relative_to(OUTPUT/'repro') or sha(path)!=digest:
            raise ValueError('CPU evidence identity differs: '+name)
        value=read_json(path)
        unittest_evidence=type(value.get('methods')) is int and value['methods']>0
        composition_evidence=(value.get('evidence_kind')=='CORE_USD_COMPOSITION_AND_REAL_AUTHOR_NOT_PHYSX_PARSER'
            and len(value.get('checks',()))==2 and type(value.get('negative_cases')) is int
            and value['negative_cases']==6 and len(value.get('rejected',{}))==6
            and value.get('app_creations')==value.get('physics_steps')==0 and value.get('cuda_used') is False)
        if (value.get('status')!='PASS' or value.get('source_hashes_unchanged') is not True
                or not (unittest_evidence or composition_evidence)):
            raise ValueError('Targeted CPU methods/source stability did not pass: '+name)
        sources=value.get('source_sha256')
        if not isinstance(sources,dict) or not sources:raise ValueError('CPU source hashes missing')
        for source,h in sources.items():
            if frozen['direct_input_sha256'].get(source)!=h:
                raise ValueError('CPU tested source differs from frozen execution: '+source)
            covered.add(source)
    required={ENTRY,SELF_PATH.relative_to(ROOT).as_posix(),
        'scripts/environments/_cr12_owned_process.py','scripts/environments/_cr12_private_user_config.py',
        'scripts/environments/_cr12_carrier_motion_profile.py','scripts/environments/_cr12_carrier_motion_runtime.py',
        'scripts/environments/_cr12_kinematic_carrier.py'}
    if not required<=covered:raise ValueError('New implementation lacks current targeted CPU coverage')


def reference_pose(tick):
    if type(tick) is not int or not 0<=tick<=MAX_TICKS:raise ValueError('Invalid bounded reference tick')
    u=min(tick,NAV_TICKS)/NAV_TICKS;s=10*u**3-15*u**4+6*u**5
    angle=math.pi/180*s
    return [.01*s,0.,.053,math.cos(angle/2),0.,0.,math.sin(angle/2)]


def authorization():
    value=read_json(OUTPUT/AUTHORIZATION_NAME)
    expected=dict(version=1,task=TASK,profile=PROFILE_NAME,maximum_apps=2,initial_actual_creations=0,
        user_request_sha256=REQUEST_SHA256,legacy_task='20261010_cr12_native_root_move_scan',
        legacy_actual_creations=4,legacy_maximum_apps=4,legacy_budget_read_only=True,
        legacy_static_task='20261012_cr12_transport_envelope_runtime',legacy_static_actual_creations=1,legacy_static_maximum_apps=2,
        legacy_motion_task='20261012_cr12_transport_envelope_native_motion',legacy_motion_actual_creations=1,legacy_motion_maximum_apps=2,
        allowed_retries=['constructor_same_configuration','local_engineering_fix'],physical_conclusion_retry=False)
    if set(value)!=set(expected)|{'historical_evidence_sha256'} or any(type(value[k]) is not type(v) or value[k]!=v for k,v in expected.items()):
        raise ValueError('Independent authorization differs from the exact two-App user scope')
    history=value['historical_evidence_sha256']
    required={f'logs/scan_assignment/20261010_cr12_native_root_move_scan/app_budget/attempt_{i:02d}_process_created.json' for i in range(1,5)}
    required.add('logs/scan_assignment/20261012_cr12_transport_envelope_runtime/app_budget/attempt_01_process_created.json')
    required.add('logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/app_budget/attempt_01_process_created.json')
    if not isinstance(history,dict) or not required<=set(history):raise ValueError('All six historical creation facts must remain hash-linked')
    for name,digest in history.items():
        path=(ROOT/name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or sha(path)!=digest:raise ValueError('Historical evidence changed: '+name)
    for name in required:
        if read_json(ROOT/name).get('process_created') is not True:raise ValueError('Old actual 4/4 facts differ')
    return value


def attempt_path(index):
    if type(index) is not int or index not in (1,2):raise ValueError('Only independent attempt 01 or 02 exists')
    return OUTPUT/f'attempt_{index:02d}'


def budget_file(index,event):
    attempt_path(index)
    if event not in ('reserved','process_created'):raise ValueError('Unknown budget event')
    return OUTPUT/'app_budget'/f'attempt_{index:02d}_{event}.json'


def budget_status():
    authorization()
    actual=[];unknown=[]
    directory=OUTPUT/'app_budget'
    if directory.exists():
        allowed={budget_file(i,event).name for i in (1,2) for event in ('reserved','process_created')}
        if any(p.name not in allowed for p in directory.iterdir()):raise ValueError('Unexpected budget fact; cannot reset or extend quota')
    for i in (1,2):
        reserved=budget_file(i,'reserved');created=budget_file(i,'process_created')
        if created.exists() and not reserved.exists():raise ValueError('Unreserved process creation')
        if not reserved.exists():continue
        r=read_json(reserved)
        if r.get('attempt_index')!=i or r.get('maximum_apps')!=2 or r.get('task')!=TASK:raise ValueError('Reservation identity differs')
        if not created.exists():unknown.append(i);continue
        fact=read_json(created)
        if fact.get('attempt_index')!=i or fact.get('reservation_sha256')!=sha(reserved):raise ValueError('Creation fact identity differs')
        if fact.get('process_created') is True:actual.append(i)
        elif fact.get('process_created') is not False:unknown.append(i)
    return dict(maximum_apps=2,actual_processes_created=len(actual),actual_attempts=actual,
        creation_unknown_attempts=unknown,conservative_consumed=len(actual)+len(unknown),
        remaining=max(0,2-len(actual)-len(unknown)))


def retry_conditions(entry,result,reason,*,same_configuration):
    """Read-only policy; a physical conclusion never grants another sample."""
    if (result.get('all_owned_processes_exited') is not True or result.get('remaining_owned_pids')!=[]
            or result.get('source_config_unchanged') is not True or result.get('input_code_unchanged') is not True):
        raise ValueError('Previous process/input closure must be known before any retry')
    ticks=entry.get('completed_physics_steps')
    if type(ticks) is not int or ticks<0:raise ValueError('Previous physical count unknown')
    if ticks>=MAX_TICKS or entry.get('diagnostic_window_complete') is True or result.get('classification')==PASS:
        raise ValueError('An effective completed window stops this task')
    stages=set(result.get('stage_names',[]));kind=reason.get('kind')
    if kind=='constructor_same_configuration':
        if (ticks!=0 or entry.get('controlled_step_attempted') is not False
                or entry.get('host_summary') or entry.get('authority_claims')
                or 'app_constructor_begin' not in stages or 'app_ready' in stages
                or 'cr12_host_constructor_begin' in stages or not same_configuration
                or (result.get('timed_out') is True and result.get('timeout_phase')!='app_creation')):
            raise ValueError('Same-config retry is limited to constructor-only failure without physical data')
        return kind
    if kind!='local_engineering_fix':raise ValueError('No retry reason is authorized')
    diagnostic=entry.get('transport_diagnostic') or {}
    first=diagnostic.get('first_failure') or {}
    # Some source-level API checks use the same typed category as physical native
    # guards. Only a frozen direct defect explanation may disambiguate that type.
    native_wiring=(first.get('category')=='CARRIER_NATIVE'
        and reason.get('native_failure_classification')=='PROVEN_API_WIRING_DEFECT'
        and reason.get('parser_or_physical_unsupported') is False
        and reason.get('defect_kind') in ('dtype','device','api_mapping','initialization_order')
        and isinstance(reason.get('direct_defect_description'),str)
        and bool(reason['direct_defect_description'].strip())
        and bool(reason.get('engineering_fix_evidence_sha256')))
    if ((diagnostic.get('stop_reason') in ('TRANSPORT_GUARD','OTHER_PHYSICAL_GUARD') and not native_wiring)
            or reason.get('physical_guard_conclusion_present') is not False
            or reason.get('recording_or_supervision_only') is not False
            or reason.get('failure_scope')!='execution_api_wiring'
            or reason.get('cpu_checks_passed') is not True):
        raise ValueError('Physical/backend unsupported and recording-only conclusions cannot be retried')
    if result.get('timed_out') is not False or result.get('termination_requested') is not False:
        raise ValueError('Engineering retries require naturally closed prior processes')
    failures=entry.get('failures',[])
    ordinary={'TypeError','ValueError','KeyError','AttributeError','ImportError','ModuleNotFoundError',
        'NameError','UnboundLocalError','FileNotFoundError','UnicodeEncodeError'}
    if (not failures or (failures[0].get('type') not in ordinary
            and not (native_wiring and failures[0].get('type')=='PoseCheckError')) or not reason.get('engineering_fix_evidence_sha256')
            or reason.get('physical_contract_unchanged') is not True):
        raise ValueError('A concrete ordinary engineering defect and unchanged physical contract are required')
    if ticks>0:
        diagnostic=entry.get('transport_diagnostic',{}); first=diagnostic.get('first_failure') or {}
        if (reason.get('failure_scope')!='execution_api_wiring' or reason.get('cpu_checks_passed') is not True
                or reason.get('physical_guard_conclusion_present') is not False
                or reason.get('recording_or_supervision_only') is not False
                or (diagnostic.get('stop_reason')!='ENGINEERING_ERROR' and not native_wiring)
                or (first.get('category') not in ordinary and not native_wiring)
                or entry.get('transport_recording_incomplete') or entry.get('secondary_failures')):
            raise ValueError('A physical/recording conclusion is not an execution API repair')
    return kind


def check_frozen(frozen,index):
    validate_frozen_inputs(frozen,ROOT)
    if frozen.get('task')!=TASK or type(frozen.get('attempt_index')) is not int or frozen['attempt_index']!=index:
        raise ValueError('Frozen task/attempt differs')
    if frozen.get('authorization_sha256')!=sha(OUTPUT/AUTHORIZATION_NAME):raise ValueError('Independent authorization not frozen')
    authorization()
    required={SELF_PATH.relative_to(ROOT).as_posix(),
        'scripts/environments/_cr12_owned_process.py','scripts/environments/_cr12_private_user_config.py',
        'scripts/environments/_cr12_mobile_startup_diagnostics.py','scripts/environments/_cr12_mobile_window_observer.py',
        (OUTPUT/AUTHORIZATION_NAME).relative_to(ROOT).as_posix()}
    if not required<=set(frozen['direct_input_sha256']):raise ValueError('Owned supervision dependencies missing')
    validate_cpu_evidence(frozen)
    if len([p for p in frozen['direct_input_sha256'] if p.startswith(
        'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/')])!=29:
        raise ValueError('All original 29 asset files must be protected')
    reason=frozen.get('retry_reason',{})
    kinds=('initial',) if index==1 else ('constructor_same_configuration','local_engineering_fix')
    if (reason.get('kind') not in kinds or reason.get('previous_attempt')!=index-1
            or not isinstance(reason.get('summary'),str) or not reason['summary'].strip()
            or not isinstance(reason.get('evidence_sha256'),dict) or not reason['evidence_sha256']):
        raise ValueError('Concrete frozen first-attempt/retry evidence is required')
    for field in ('evidence_sha256','engineering_fix_evidence_sha256'):
        for name,digest in reason.get(field,{}).items():
            path=(ROOT/name).resolve(strict=True)
            if not path.is_relative_to(ROOT) or sha(path)!=digest:raise ValueError('Retry evidence changed: '+name)


def retry_admission(index,frozen):
    status=budget_status()
    if status['creation_unknown_attempts']:raise ValueError('Unknown creation cannot be bypassed')
    if status['remaining']<=0 or budget_file(index,'reserved').exists():raise ValueError('Budget exhausted or attempt already consumed/reserved')
    if index==1:
        if status['actual_processes_created']!=0:raise ValueError('Initial attempt cannot restart this budget')
    else:
        if status['actual_attempts']!=[1]:raise ValueError('Attempt02 requires exactly one closed prior actual creation')
        previous=attempt_path(1)
        old=read_json(previous/'preflight.json')
        same=all(frozen.get(k)==old.get(k) for k in ('profile','mobile_profile','startup_recovery','startup_diagnostics','installed_source_sha256'))
        if frozen['retry_reason']['kind']=='constructor_same_configuration':
            # New evidence/auth files may be appended, but every previous attempt executable/input byte remains identical.
            same=bool(same and all(frozen['direct_input_sha256'].get(k)==v for k,v in old['direct_input_sha256'].items()))
        retry_conditions(read_json(previous/'result.json'),read_json(previous/'supervisor_result.json'),
            frozen['retry_reason'],same_configuration=same)
    return status


@contextmanager
def runtime_lock():
    if os.name!='nt':raise RuntimeError('Windows owned-process supervision only')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_bool,ctypes.c_wchar_p];kernel.CreateMutexW.restype=ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint];kernel.WaitForSingleObject.restype=ctypes.c_uint
    kernel.ReleaseMutex.argtypes=[ctypes.c_void_p];kernel.CloseHandle.argtypes=[ctypes.c_void_p]
    handle=kernel.CreateMutexW(None,False,MUTEX_NAME)
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    acquired=False
    try:
        wait=kernel.WaitForSingleObject(handle,0)
        if wait!=0:raise RuntimeError('Task is running or abandoned mutex requires external-state review')
        acquired=True;yield
    finally:
        if acquired:kernel.ReleaseMutex(handle)
        kernel.CloseHandle(handle)


def verify_prepared(index):
    attempt=attempt_path(index)
    for name in ('command.json','result.json','console.log','supervisor_result.json','startup_diagnostics.jsonl','startup_windows.jsonl',RAW_NAME):
        if (attempt/name).exists():raise FileExistsError('Attempt already has runtime evidence: '+name)
    frozen=read_json(attempt/'preflight.json');check_frozen(frozen,index);retry_admission(index,frozen)
    summary=read_json(attempt/'source_private_config_summary.json');private=attempt/'private_config/user.config.json'
    source_now,source_tree=prepare.snapshot(legacy.SOURCE_CONFIG);_,private_tree=prepare.snapshot(private)
    if (source_now!=frozen['source_config_before'] or sha(private)!=frozen['private_config_sha256']
            or sha(attempt/'source_private_config_summary.json')!=frozen['config_summary_sha256']
            or summary.get('source_unchanged') is not True or summary.get('all_other_values_equal') is not True
            or summary.get('bytecopy_sha256_matched') is not True
            or prepare.validate_allowed_changes(source_tree,private_tree)!=summary.get('diff')):
        raise ValueError('Prepared private/source config identity changed')
    return frozen


def prepare_attempt(index):
    with runtime_lock():
        frozen=read_json(OUTPUT/f'repro/attempt_{index:02d}_preflight.json')
        check_frozen(frozen,index);retry_admission(index,frozen)
        attempt=attempt_path(index);attempt.mkdir(exist_ok=False)
        config,_,_=prepare.prepare(legacy.SOURCE_CONFIG,attempt/'private_config/user.config.json')
        exclusive_json(attempt/'source_private_config_summary.json',config)
        frozen.update(private_config_sha256=sha(attempt/'private_config/user.config.json'),
            source_config_before=config['source_before'],config_summary_sha256=sha(attempt/'source_private_config_summary.json'))
        exclusive_json(attempt/'preflight.json',frozen);verify_prepared(index)
        print('Prepared this independent attempt; no App/process created',flush=True)


def build_command(attempt,frozen):
    from _cr12_policy_startup_recovery import validate_manifest
    validate_manifest(frozen['startup_recovery'])
    tokens=['--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix(),
        '--/app/window/scaleToMonitor=false','--/app/window/dpiScaleOverride=1.0',*frozen['startup_recovery']['kit_tokens']]
    return [legacy.CONDA,'run','--no-capture-output','-p',str(legacy.ENV_PREFIX),'python','-u',ENTRY,
        '--usd-path',str(legacy.USD),'--output-dir',str(attempt),'--device','cuda:0',
        '--external-forces-every-iteration','on','--enable_cameras','--info',
        '--integration-case',PROFILE_NAME,'--mobile-preflight',str(attempt/'preflight.json'),
        '--gui-startup-diagnostics','--mobile-startup-diagnostics','--kit_args='+' '.join(tokens)]


def reserve_attempt(index,frozen):
    before=retry_admission(index,frozen);(OUTPUT/'app_budget').mkdir(exist_ok=True)
    exclusive_json(budget_file(index,'reserved'),dict(task=TASK,maximum_apps=2,attempt_index=index,
        attempt=str(attempt_path(index)),preflight_sha256=sha(attempt_path(index)/'preflight.json'),
        authorization_sha256=sha(OUTPUT/AUTHORIZATION_NAME),reserved_at=base.now()))
    return before


def record_process_creation(index,*,pid=None,error=None):
    exclusive_json(budget_file(index,'process_created'),dict(task=TASK,attempt_index=index,
        reservation_sha256=sha(budget_file(index,'reserved')),recorded_at=base.now(),
        process_created=True if type(pid) is int and pid>0 else None,pid=pid,error=error,
        creation_state='CREATED' if type(pid) is int and pid>0 else 'UNKNOWN'))


# Reuse pure recorded-geometry predicates; runtime-specific clocks/phases remain local.
_number,_vector,_close=shared._number,shared._vector,shared._close
envelope_row_valid=shared.envelope_row_valid


def motion_interval_valid(value,q,moving_parts):
    """Check the declared moving interval, retaining its conditional character."""
    try:
        from _cr12_native_time import NATIVE_DT
        rows=value['parts']
        return bool(value['status']=='CONDITIONAL_INTERVAL_PASS' and value['centre_q_rad']==q
            and value['interval_seconds']==NATIVE_DT and value['joint_halfwidth_rad']==.25*NATIVE_DT
            and value['intersample_dynamics_proved'] is False and value['old_zero_neighbourhood_certificate_used'] is False
            and value['common_ancestor_factored'] is True and value['contact_offset_each_m']==.002
            and len(rows)==7 and {r['part'] for r in rows}==set(moving_parts)
            and all(all(_number(r[k]) and r[k]>=0 for k in
                ('conditional_displacement_m','source_uncertainty_m','remaining_after_interval_m')) for r in rows)
            and _number(value['minimum_remaining_space_m']) and value['minimum_remaining_space_m']>=0
            and _number(value['minimum_self_separation_m']) and value['minimum_self_separation_m']>1e-6
            and _number(value['minimum_arm_ground_m']) and value['minimum_arm_ground_m']>=-1e-6
            and value['forbidden_pairs']==32 and value['exempt_pairs']==13)
    except (KeyError,TypeError,ValueError,OverflowError):return False


def root_enclosure_valid(value,previous_root,reference,*,navigation,moving_parts):
    """Bind interval metadata to already recorded poses, without recomputing FK."""
    try:
        import numpy as np
        import _cr12_pose_control as pc
        v=value['root_motion_enclosure'];actual=pc.pose_from_wxyz(previous_root[:3],previous_root[3:])
        recorded=np.asarray(v['actual_root_pose_matrix'],dtype=float)
        if recorded.shape!=(4,4) or not np.isfinite(recorded).all() or not np.allclose(recorded,actual,rtol=0,atol=1e-12):return False
        if not (v['commanded_pose_present'] is navigation and v['body_frame_containment_root_cancels'] is True
                and v['self_common_ancestor_root_cancels'] is True
                and v['ground_uses_actual_to_command_plus_tracking_and_conditional_drift'] is True
                and v['external_navigation_circle_margin_added_to_internal_bounds'] is False):return False
        translation=angle=0.
        if navigation:
            command=pc.pose_from_wxyz(reference[:3],reference[3:]);saved=np.asarray(v['commanded_root_pose_matrix'],dtype=float)
            if saved.shape!=(4,4) or not np.isfinite(saved).all() or not np.allclose(saved,command,rtol=0,atol=1e-12):return False
            translation,angle=pc.pose_error(command,actual)
        elif v['commanded_root_pose_matrix'] is not None:return False
        if (not _number(v['root_command_translation_m']) or not _number(v['root_command_rotation_rad'])
                or abs(v['root_command_translation_m']-translation)>1e-12
                or abs(v['root_command_rotation_rad']-angle)>1e-12):return False
        parts=v['parts']
        if len(parts)!=7 or {p['part'] for p in parts}!=set(moving_parts):return False
        for p in parts:
            if not all(_number(p[k]) and p[k]>=0 for k in ('root_radius_m','declared_pose_jump_bound_m',
                    'tracking_bound_m','conditional_root_motion_m','root_command_translation_m','root_command_rotation_rad')):return False
            if (p['root_radius_m']<=0 or p['conditional_root_motion_m']<=p['declared_pose_jump_bound_m']+p['tracking_bound_m']
                    or p['root_command_translation_m']!=v['root_command_translation_m']
                    or p['root_command_rotation_rad']!=v['root_command_rotation_rad']):return False
            if navigation:
                if p['tracking_bound_m']<=0 or p['declared_pose_jump_bound_m']+1e-12<translation:return False
                if angle>1e-12 and p['declared_pose_jump_bound_m']<=0:return False
            elif p['tracking_bound_m']!=0 or p['declared_pose_jump_bound_m']!=0:return False
        return True
    except (KeyError,TypeError,ValueError,OverflowError,IndexError):return False


def _native_limits(parking=False):
    from _cr12_mobile_native import THRESHOLDS as t
    limits={k:t[k] for k in ('root_body_position_m','root_body_rotation_rad','fk_position_m',
        'fk_rotation_rad','jacobian_max_abs','instantaneous_twist_max_abs','position_tracking_m',
        'rotation_tracking_rad','fd_linear_mps','fd_angular_rps')}
    limits.update(root_body_twist_max_abs=1e-4,
        base_linear_speed_mps=t['base_linear_speed_mps']+t['native_linear_velocity_resolution_mps'],
        base_angular_speed_rps=t['base_angular_speed_rps']+t['native_angular_velocity_resolution_rps'],
        base_translation_increment_m=t['base_linear_speed_mps']/120+2*t['native_pose_resolution_m'],
        base_rotation_increment_rad=t['base_angular_speed_rps']/120+2*t['native_rotation_resolution_rad'],
        base_linear_acceleration_mps2=t['base_linear_acceleration_mps2']+t['native_linear_acceleration_allowance_mps2'],
        base_angular_acceleration_rps2=t['base_angular_acceleration_rps2']+t['native_angular_acceleration_allowance_rps2'],
        carrier_position_error_m=.0005,carrier_rotation_error_rad=.001)
    if parking:limits.update(carrier_parking_linear_speed_mps=1e-4,carrier_parking_angular_speed_rps=1e-4)
    return limits


def carrier_row_valid(row,reference):
    """Verify independent carrier/agv evidence; carrier NAV twist may be zero."""
    try:
        c=row['carrier_native'];metrics=row['carrier_metrics'];p=c['pose_xyzw']
        if not (_vector(p,7) and c['clock']==row['clock'] and c['phase']=='S4'
                and c['source']=='dedicated_carrier_native_getters'
                and _vector(c['com_velocity_w'],6) and _vector(c['link_velocity_w'],6)
                and _vector(c['com_local_xyz_xyzw'],7)
                and max(map(abs,c['com_local_xyz_xyzw'][:3]))<=1e-6):return False
        carrier=p[:3]+[p[6]]+p[3:6]
        cp,ca=legacy._pose_error(carrier,reference)
        mp,ma=legacy._pose_error(carrier,row['actual_root_pose_wxyz'])
        ap,aa=legacy._pose_error(row['actual_root_pose_wxyz'],reference)
        wanted=dict(carrier_position_error_m=cp,carrier_rotation_error_rad=ca,
            mount_position_error_m=mp,mount_rotation_error_rad=ma,
            agv_total_position_error_m=ap,agv_total_rotation_error_rad=aa)
        if any(not _number(metrics[k]) or abs(metrics[k]-v)>1e-7 for k,v in wanted.items()):return False
        if cp>.0005+1e-12 or ca>.001+1e-12 or ap>.0005+1e-12 or aa>.001+1e-12:return False
        # Both component values may individually be small while actual agv total fails.
        packets=row['diagnostic_packets'];s4=packets['S4a']
        if not (s4['clock']==row['clock'] and s4['phase']=='S4a' and s4['complete'] is True):return False
        if row['business_step']<=NAV_TICKS:
            s2=packets['S2a']
            if not (s2['clock']==row['command_input']['clock'] and s2['phase']=='S2a' and s2['complete'] is True):return False
        if row['business_step']>=NAV_TICKS:
            if legacy._norm(c['link_velocity_w'][:3])>1e-4 or legacy._norm(c['link_velocity_w'][3:])>1e-4:return False
        return True
    except (KeyError,ValueError,TypeError,IndexError,OverflowError):return False


def validate_carrier_rows(rows,diagnostic,binding,*,expected_length):
    """Normal physical rows only: cross-row identity, native clock, guards and target accounting."""
    try:
        from _cr12_native_time import NativeClockContract,NATIVE_DT,NOMINAL_DT
        rt=diagnostic['envelope_runtime'];motion=diagnostic['carrier_motion']
        initial=rt['binding_snapshot'];qref=rt['q_ref'];parts=rt['geometry']['parts']
        if type(expected_length) is not int or not 1<=expected_length<=MAX_TICKS or len(rows)!=expected_length or not _vector(qref,6):return False
        clock=NativeClockContract(initial['clock'],max_business_ticks=MAX_TICKS)
        digest=hashlib.sha256(struct.pack('<6d',*qref)).hexdigest()
        previous_cmd=initial['q_cmd'];previous_q=initial['native_q'];previous_dq=initial['native_dq']
        generation=initial['integrator_generation'];previous_clock=initial['clock'];previous_root=initial['root_pose_wxyz']
        guards={'guard_'+k for k in ('clock','joint','contact','geometry','frame','render_clock')}
        goal=(diagnostic['physical_evidence']['last_observed']['saved_raw_sample'] or {})['goal_hash']
        for i,row in enumerate(rows,1):
            command=row['command_input'];ce=clock.evidence(row['clock'],i);clock.evidence(command['clock'],i-1)
            if not (row['record_kind']=='physical_tick' and type(row['business_step']) is int and row['business_step']==i
                    and row['binding']==binding and row['physics_phase']==('NAVIGATING' if i<=NAV_TICKS else 'PARK')
                    and row['write_calls']==row['carrier_target_submissions']==min(i,NAV_TICKS)
                    and row['cr12_root_pose_writes']==row['cr12_root_velocity_writes']==0
                    and row['target_submitted_this_tick'] is (i<=NAV_TICKS) and row['physics_occurred'] is True
                    and row['fully_guarded'] is True and row['first_failure'] is None and row['native_sample_current'] is True
                    and row['q_source']=='original_executor_native_state' and row['q_ref']==qref and row['q_ref_sha256']==digest
                    and row['integrator_generation']==generation+i and command['generation']==generation+i-1
                    and command['previous_cmd']==previous_cmd and command['q_ref']==command['transport_q']==qref
                    and command['dt']==NOMINAL_DT and command['clock']==previous_clock
                    and _close(command['actual_q'],previous_q) and _close(command['actual_dq'],previous_dq)
                    and _close(command['q'],command['actual_q']) and _close(command['dq'],command['actual_dq'])
                    and set(row['guard_status'])==guards and all(v=='PASS' for v in row['guard_status'].values())
                    and row['goal_hash']==goal and row['clock_evidence']==ce and row['fd_denominator_s']==NATIVE_DT):return False
            if not all(_vector(row[k],6) for k in ('q','dq','q_cmd','dq_cmd','root_com_velocity_w','root_link_velocity_w','interval_twist_w')):return False
            if (max(map(abs,row['dq']))>.25+1e-7 or max(map(abs,row['dq_cmd']))>.15+1e-9
                    or max(abs(a-b) for a,b in zip(row['q_cmd'],previous_cmd))>.15/120+1e-9):return False
            if not all(envelope_row_valid(row[k],parts) for k in ('pre_envelope','post_envelope')):return False
            moving=[p['part'] for p in row['pre_envelope']['parts_bounds_B'] if not p['fixed']]
            reference=reference_pose(i)
            if not (motion_interval_valid(row['pre_interval'],command['actual_q'],moving)
                    and root_enclosure_valid(row['pre_interval'],previous_root,reference,navigation=i<=NAV_TICKS,moving_parts=moving)
                    and carrier_row_valid(row,reference)):return False
            packet=row['native_packet']
            if not (packet['clock']==row['clock'] and packet['source']=='independent_native_getters'
                    and packet['root_pose_wxyz']==row['actual_root_pose_wxyz']
                    and _close(packet['q'],row['q']) and _close(packet['dq'],row['dq'])
                    and packet['root_com_velocity_w']==row['root_com_velocity_w']
                    and packet['root_link_velocity_w']==row['root_link_velocity_w']
                    and set(packet['body_poses_wxyz'])=={'agv',*[f'link_{j}' for j in range(1,7)]}
                    and len(packet['body_com_velocity_w'])==len(packet['body_link_velocity_w'])==7):return False
            if (row['scene_identity_sha256']!=motion['scene_scope']['scene_identity_sha256']
                    or row['scope_content_sha256']!=motion['scope_content_sha256']
                    or row['path_identity_sha256']!=_digest(motion['path_admission'])):return False
            command_error=legacy._pose_error(row['command_root_pose_wxyz'],reference)
            if command_error[0]>1e-9 or command_error[1]>1e-7:return False
            linear=legacy._norm([a-b for a,b in zip(row['root_link_velocity_w'][:3],row['interval_twist_w'][:3])])
            angular=legacy._norm([a-b for a,b in zip(row['root_link_velocity_w'][3:],row['interval_twist_w'][3:])])
            if (abs(linear-row['fd_linear_error_mps'])>1e-12 or abs(angular-row['fd_angular_error_rps'])>1e-12
                    or linear>.0017 or angular>.0025):return False
            limits=_native_limits(i>=NAV_TICKS)
            if set(row['native_maxima'])!=set(limits) or any(not _number(row['native_maxima'][k])
                    or not 0<=row['native_maxima'][k]<=lim for k,lim in limits.items()):return False
            previous_cmd=row['q_cmd'];previous_q=row['q'];previous_dq=row['dq'];previous_clock=row['clock'];previous_root=row['actual_root_pose_wxyz']
        return True
    except (KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError,struct.error):return False


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def _rows(attempt):
    path=attempt/RAW_NAME
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def composition_valid(topology):
    try:
        t=topology
        return bool(t['source']=='final_composed_USD_not_native_parser' and t['layout']=='carrier_floating'
            and t['old_root_active'] is False and t['articulation_roots']==['/World/CR12/agv']
            and t['paths']==dict(robot_root='/World/CR12',carrier='/World/CR12Carrier',mount='/World/CR12CarrierMount')
            and len(set(t['cr12_body_paths']))==7 and len(set(t['cr12_joint_paths']))==6 and len(set(t['collider_paths']))==10
            and t['carrier_kinematic_composed'] is True and t['carrier_collision_paths']==[]
            and t['mount_body0']==['/World/CR12Carrier'] and t['mount_body1']==['/World/CR12/agv'] and t['mount_excluded'] is True
            and t['carrier_mass_kg']==1. and t['carrier_com_m']==[0.,0.,0.]
            and all(abs(v-.01)<=1e-9 for v in t['carrier_diagonal_inertia'])
            and len(t['original_body_contract_sha256'])==64 and t['articulation_attributes']
            and t['composition_sha256']==_digest({k:v for k,v in t.items() if k not in ('author_layer','composition_sha256')}))
    except (KeyError,ValueError,TypeError):return False


def completion_checks(entry,result,attempt):
    """Evaluate every group independently; unavailable evidence is explicitly recorded."""
    checks={};details={}
    def check(name,callback):
        try:
            value=callback()
            checks[name]=value is True
            details[name]={'evaluation':'EVALUATED','passed':checks[name]}
        except (OSError,KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError,struct.error) as exc:
            checks[name]=False
            details[name]={'evaluation':'UNAVAILABLE','passed':False,'error':repr(exc)}
    def diag():return entry['transport_diagnostic']
    def rt():return diag()['envelope_runtime']
    def motion():return diag()['carrier_motion']
    def binding():return entry['mobile_execution']['adapter_binding']
    def source_admission():
        frozen=read_json(attempt/'preflight.json');validate_profile_manifest(frozen['profile'])
        d=diag();r=rt();m=motion();scope=m['scene_scope'];path=m['path_admission'];g=r['geometry']
        return bool(d['profile']==PROFILE_NAME and d['runtime_profile']==frozen['profile']==r['profile']==entry['carrier_motion_profile']
            and r['geometry_source_loaded_once'] is True and g['part_count']==10 and g['frame']=='agv' and g['units']=='m'
            and all(frozen['direct_input_sha256'].get(Path(p).resolve().relative_to(ROOT).as_posix())==h for p,h in g['source_sha256'].items())
            and composition_valid(scope['topology']) and scope['status']=='SCENE_SCOPE_CONFIRMED'
            and scope['robot_root']=='/World/CR12' and scope['robot_count']==1 and len(scope['robot_colliders'])==10
            and scope['support_ground']=='/World/Ground/CollisionPlane' and scope['external_obstacle_colliders']==[]
            and scope['robot_collider_set_matches_original_inspection'] is True and scope['scene_mutation_performed'] is False
            and scope['physics_steps']==0 and scope['clock']==r['initial_snapshot']['clock']
            and scope['scene_identity_sha256']==_digest({k:v for k,v in scope.items() if k!='scene_identity_sha256'})
            and m['scope_content_sha256']==_digest(scope) and path['map_revision']==scope['scene_identity_sha256']
            and path['path_admitted'] is True and path['checked_segments']==1 and path['blockers']==[]
            and path['waypoints_xy_yaw']==[[0.,0.,0.],[.01,0.,math.pi/180]])
    check('A_frozen_composition',source_admission)
    def native_views():
        n=diag()['native'];p=n['provider'];i=p['identity'];c=p['carrier'];ci=c['identity'];init=c['initialization'];mapping=p['mapping']
        return bool(p['layout']=='carrier_floating' and p['device']=='cuda:0' and i['fixed_base'] is False
            and i['body_count']==7 and i['joint_count']==6 and i['collider_count']==10
            and i['root_paths']==['/World/CR12/agv'] and '/World/CR12Carrier' not in i['body_paths']
            and sorted(i['body_indices'])==list(range(7)) and sorted(i['joint_indices'])==list(range(6))
            and mapping['layout']=='carrier_floating' and mapping['jacobian_shape']==[1,7,6,12]
            and mapping['jacobian_row']==mapping['ee_body_index'] and mapping['arm_columns']==[6+j for j in mapping['joint_ids']]
            and p['getter_metadata']['get_jacobians']['shape']==[1,7,6,12]
            and ci['count']==1 and ci['prim_paths']==['/World/CR12Carrier'] and ci['max_shapes']==0 and ci['device']=='cuda:0'
            and composition_valid(c['composition']) and init['calls']==1 and init['returned_false'] is False
            and init['hidden_physics_steps']==0 and init['before_clock']==init['after_clock']==rt()['initial_snapshot']['clock']
            and c['getter_metadata']['get_transforms']['shape']==[1,7] and c['getter_metadata']['get_velocities']['shape']==[1,6]
            and c['getter_metadata']['get_coms']['device']=='cpu'
            and c['index_metadata']['api_dtype']=='uint32' and c['index_metadata']['storage_dtype']=='torch.int32'
            and c['index_metadata']['device']=='cuda:0' and c['index_metadata']['values']==[0])
    check('B_native_views',native_views)
    def claim_qref():
        r=rt();initial=r['initial_snapshot'];admitted=r['admission_observed_snapshot'];bound=r['binding_snapshot']
        q=r['q_ref'];source=r['q_ref_source'];preview=r['admission_preview'];h=entry['host_summary']
        return bool(_vector(q,6) and r['q_ref_freeze_count']==1 and source['source']=='independent_native_getters'
            and source['binding']==binding() and source['actual_q']==q and source['identity']==diag()['native']['provider']['identity']
            and source['reference_sha256']==hashlib.sha256(struct.pack('<6d',*q)).hexdigest()
            and source['clock']==initial['clock']==admitted['clock']==bound['clock']
            and _close(q,admitted['native_q']) and _close(q,bound['q'])
            and initial['controller_object_id']==admitted['controller_object_id']==bound['controller_object_id']
            and initial['trust_anchor_q']==admitted['trust_anchor_q']==bound['trust_anchor_q']
            and initial['trust_radians']==admitted['trust_radians']==bound['trust_radians']
            and preview['generation_before']==preview['generation_after']==bound['integrator_generation']==0
            and preview['previous_before']==preview['previous_after']==initial['integrator_previous']
            and preview['committed'] is False and preview['submitted'] is False and preview['physics_steps']==0
            and r['old_zero_q_guard_used'] is False and h['control_context_count']==h['robots']==h['tasks']==1
            and len(h['rebuilds'])==1 and h['proxy_env_constructed'] is False
            and diag()['lifecycle']['authority_claim_committed'] is True)
    check('C_claim_qref_admission',claim_qref)
    def navigation():
        rows=_rows(attempt);m=motion();mechanism=m['mechanism']
        observed=legacy._pose_error(rows[NAV_TICKS-1]['actual_root_pose_wxyz'],rt()['initial_snapshot']['root_pose_wxyz'])
        return bool(len(rows)>=NAV_TICKS and validate_carrier_rows(rows[:NAV_TICKS],diag(),binding(),expected_length=NAV_TICKS)
            and m['navigation_ticks']==NAV_TICKS and mechanism['passed'] is True and mechanism['tick']==NAV_TICKS
            and observed[0]>=.009-1e-12 and observed[1]>=math.pi/180-.002-1e-12
            and abs(mechanism['observed_translation_m']-observed[0])<1e-7 and abs(mechanism['observed_angle_rad']-observed[1])<1e-7
            and rows[NAV_TICKS-1]['carrier_target_submissions']==NAV_TICKS)
    check('D_short_navigation',navigation)
    def parking():
        from _cr12_native_time import NATIVE_DT
        rows=_rows(attempt);park=rows[NAV_TICKS-1:];m=motion();p=m['parking'];n=diag()['native']
        return bool(checks['D_short_navigation'] and len(rows)==MAX_TICKS and len(park)==121
            and m['parking_new_ticks']==120 and m['parking_samples']==121 and m['parking_target_submissions']==0
            and p['reached'] is True and p['samples']==121 and abs(p['stable_span_s']-120*NATIVE_DT)<=1e-12
            and n['carrier_parking']['samples']==121 and abs(n['carrier_parking']['span_s']-120*NATIVE_DT)<=1e-12
            and all(r['carrier_target_submissions']==120 and (j==0 or r['target_submitted_this_tick'] is False) for j,r in enumerate(park))
            and all(legacy._norm(r['root_link_velocity_w'][:3])<=1e-4 and legacy._norm(r['root_link_velocity_w'][3:])<=1e-4
                and legacy._norm(r['carrier_native']['link_velocity_w'][:3])<=1e-4
                and legacy._norm(r['carrier_native']['link_velocity_w'][3:])<=1e-4 for r in park)
            and park[-1]['clock'][0]-park[0]['clock'][0]==120
            and abs(park[-1]['clock'][1]-park[0]['clock'][1]-120*NATIVE_DT)<=1e-12
            and m['ready_for_arm'] is False)
    check('E_parking_121',parking)
    check('F_actual_envelope_interval',lambda: validate_carrier_rows(_rows(attempt),diag(),binding(),expected_length=MAX_TICKS)
        and _rows(attempt)[-1]['envelope_check_counts']==rt()['check_counts'])
    def controls():
        from _cr12_mobile_native import THRESHOLDS,GETTERS
        n=diag()['native'];p=n['provider'];counts=n['check_counts'];ec=rt()['check_counts'];c=diag()['counters']
        guards=entry['pose_summary']['guard_pass_counts']
        spatial=('identity','root_body','fk','jacobian','instantaneous_twist','carrier_tracking')
        temporal=('clock','root_tracking','root_interval_velocity','base_native_speed','base_actual_increment','base_native_acceleration')
        return bool(n['thresholds']==THRESHOLDS and n['write_api']=='RigidBodyView.set_kinematic_targets'
            and n['root_write_attempts']==n['root_write_calls']==n['root_velocity_writes']==n['joint_state_writes']==n['physics_step_calls']==0
            and n['carrier_target_attempts']==n['carrier_target_calls']==120 and p['carrier']['target_calls']==120
            and n['observations']==240 and n['hold_no_write_checks']==120 and n['first_failure'] is None
            and n['poisoned'] is False and n['pending_command'] is False
            and set(counts)==set(spatial+temporal+('carrier_parking',))
            and all(counts[k]==241 for k in spatial) and all(counts[k]==240 for k in temporal) and counts['carrier_parking']==121
            and p['synchronization_advances_clock'] is False and p['native_reads']==p['read_attempts']==242
            and p['synchronization_calls']==242
            and ec['initial_envelope']==ec['binding_admission']==1
            and all(ec[k]==240 for k in ('pre_envelope','pre_interval','post_envelope','pre_actual_control','command_commit','fully_guarded'))
            and set(guards)=={'clock','joint','contact','geometry','frame','render_clock'} and all(v==240 for v in guards.values())
            and c['physics_ticks']==c['command_submissions']==c['integrator_generation']==240 and c['warm_ticks']==2
            and c['root_pose_writes']==c['root_velocity_writes']==c['joint_state_writes']==0
            and c['carrier_target_submissions']==120 and c['parking_target_submissions']==0
            and diag()['original_host_horizon']==360 and diag()['original_claim_admission_ticks']==3132
            and diag()['diagnostic_cap_is_terminal_time_limit'] is False)
    check('F_original_control_native',controls)
    def authority():
        d=diag();life=d['lifecycle'];a=entry['current_at_diagnostic_stop'];h=entry['host_summary'];claims=entry['authority_claims']
        trace=[json.loads(line) for line in (attempt/'carrier_lifecycle_trace.jsonl').read_text(encoding='utf-8').splitlines()]
        return bool(len(claims)==1 and all(claims[0].get(k)==v for k,v in binding().items())
            and entry['authority_deliveries']==[] and h['terminal_finished'] is False and life['retained_binding'] is True
            and life['claims']==life['host_successful_begin_claim_records']==1
            and life['capture_requests']==life['deliveries']==life['pending_terminal_slots']==0
            and a['ownership']==[[0]] and a['completion_count']==[[0]] and a['failed_pairs']==[[[False]]]
            and a['termination_reason']==[0] and rt()['runtime_task_complete'] is False
            and entry['terminal_transport']=={'historical_rows':0,'ack_completed':False}
            and h['total_transitions']==20 and h['global_physics_ticks']==240 and h['partial_block_ticks']==0
            and len(trace)==20 and all(r['ordinary_nonterminal_transition']==i and r['physics_ticks']==i*12
                and r['terminal_historical_rows']==0 and r['terminal_ack_completed'] is False and r['claims']==1
                and r['deliveries']==0 and r['after']['ownership']==[[0]] and r['after']['completion_count']==[[0]]
                and r['after']['failed_pairs']==[[[False]]] and r['after']['termination_reason']==[0] for i,r in enumerate(trace,1))
            and trace[-1]['after']==a and all(entry[k]=='NOT_RUN' for k in ('scanning','inter_task_transport')))
    check('authority_live_no_completion',authority)
    def camera():
        c=entry['camera_backend'];counts=diag()['counters'];execution=entry['mobile_execution']
        return bool(c['request_count']==c['lifecycle']['begin_calls']==0 and c['product_event_count']==c['unique_product_event_count']==0
            and c['request'] is None and c['camera_update_count']==0 and c['acquired'] is False and c['retirements']==[]
            and c['off']['updates_enabled'] is False and c['errors']==[]
            and counts['camera_begin_calls']==counts['camera_on_count']==counts['host_capture_request_starts']==0
            and execution['camera_on_during_navigation']==0 and execution['camera_off_checks']>=240
            and all(r['actual'] is False and r['requested'] is False for r in c['switches']))
    check('F_camera_disabled',camera)
    def recording_resources():
        d=diag()
        return bool(d['diagnostic_recording_version']==2 and d['numeric_evidence_valid'] is True
            and d['diagnostic_evidence_complete'] is True and d['runtime_summary_status']=='AVAILABLE'
            and not entry.get('transport_recording_incomplete') and entry['failures']==entry['secondary_failures']==[]
            and d['first_failure'] is None and d['stop_reason']=='WINDOW_COMPLETE'
            and entry['status']=='WORK_COMPLETED_PENDING_PROCESS_EXIT' and entry['classification']==PASS
            and entry['carrier_window_pass'] is True and entry['diagnostic_window_complete'] is True
            and entry['business_execution_pass'] is False and entry['original_move_scan_pass'] is False
            and d['last_observed_physics_tick']==d['last_fully_guarded_tick']==MAX_TICKS
            and entry['camera_resources_released'] is True and entry['resource_release_before_stop'] is True
            and entry['simulation_stop_returned'] is True and entry['camera_release']['complete'] is True
            and entry['camera_release']['errors']==[])
    check('F_recording_resources',recording_resources)
    def configuration():
        app=entry['app'];console=result['console_evidence'];tokens=console['final_kit_argv']
        expected={'--/app/vulkan=false','--/app/window/scaleToMonitor=false','--/app/window/dpiScaleOverride=1.0',
            '--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix()}
        return bool(result['input_code_unchanged'] is True and result['source_config_unchanged'] is True
            and app['device']=='cuda:0' and app['headless'] is False and app['enable_cameras'] is True and app['vulkan_setting'] is False
            and result['kit_log']['actual_graphics_api']=='D3D12' and result['native_fault_evidence']==[]
            and all(tokens.count(t)==1 and sum(v.startswith(t.split('=',1)[0]+'=') for v in tokens)==1 for t in expected)
            and len(console['loaded_user_configs'])==1
            and Path(console['loaded_user_configs'][0]).resolve()==(attempt/'private_config/user.config.json').resolve()
            and entry['gui_startup_diagnostics']['after_app']['frozen_startup_checks_passed'] is True)
    check('configuration',configuration)
    check('startup_recovery',lambda:legacy.startup_recovery_pass(entry,result))
    check('F_natural_exit',lambda:result.get('process_exit_pass') is True and legacy.natural_exit_pass(result))
    result['completion_check_details']=details
    return checks


def prefix_evidence(entry,attempt):
    """Do not equate a half getter packet or a pre-step failure with a new physics tick."""
    report=dict(status='NOT_RUN',checks={},business_ticks=entry.get('completed_physics_steps'),error=None)
    try:
        from _cr12_native_time import NativeClockContract
        d=entry.get('transport_diagnostic');path=attempt/RAW_NAME
        initialization_failure=entry.get('carrier_control_initialization_failure')
        if initialization_failure is not None:
            report['carrier_control_initialization_failure']=initialization_failure
            if not path.exists():
                report.update(status='INITIALIZATION_ONLY',saved_rows=0)
                return report
        if d is None and not path.exists():return report
        if not isinstance(d,dict):raise ValueError('Raw exists but physical-first diagnostic is absent')
        rows=_rows(attempt) if path.exists() else []
        ticks=entry['completed_physics_steps'];good=d['last_fully_guarded_tick'];initial=d['initial_snapshot']
        if initial is None:
            report.update(status='INITIALIZATION_ONLY',first_failure=d.get('first_failure'),saved_rows=len(rows));return report
        clock=NativeClockContract(initial['clock'],max_business_ticks=MAX_TICKS)
        physical=[r for r in rows if r.get('record_kind')=='physical_tick']
        attempts=[r for r in rows if r.get('record_kind')=='failed_unadvanced_attempt']
        checks=report['checks']
        checks['physical_counts_aligned']=bool(type(ticks) is int and 0<=ticks<=MAX_TICKS
            and d['last_observed_physics_tick']==ticks and entry['host_summary']['global_physics_ticks']==ticks)
        checks['ordered_physical_rows']=bool(len(physical)==ticks and all(r.get('business_step')==i for i,r in enumerate(physical,1)))
        checks['failed_unadvanced_tail']=bool(len(attempts)<=1 and len(physical)+len(attempts)==len(rows)
            and (not attempts or (rows[-1] is attempts[0] and attempts[0]['business_step']==ticks
                and attempts[0]['attempted_business_tick']==ticks+1 and attempts[0]['physics_occurred'] is False
                and attempts[0]['fully_guarded'] is False and attempts[0]['first_failure'] is not None)))
        valid=True
        for i,row in enumerate(physical,1):
            try:clock.evidence(row['clock'],i)
            except (KeyError,TypeError,ValueError):valid=False
        checks['native_clock_prefix']=valid if physical else None
        checks['guarded_prefix_durable']=bool(type(good) is int and 0<=good<=ticks and all(r.get('fully_guarded') is True for r in physical[:good]))
        failure=d.get('first_failure')
        checks['first_failure_durable']=bool(failure and entry.get('transport_primary_failure')) if failure else None
        report.update(first_failure=failure,last_observed_tick=ticks,last_good_tick=good,saved_rows=len(rows),
            physical_rows=len(physical),unadvanced_attempt_rows=len(attempts),last_attempt=None if not attempts else attempts[0])
        if rows:
            last=rows[-1]
            report['last_observation']={k:last.get(k) for k in ('clock','target_submitted_this_tick','physics_occurred',
                'guard_status','native_sample_current','native_packet','carrier_native','provider_partial_raw_read',
                'partial_native','partial_carrier','diagnostic_packets')}
            report['native_packet_limit']='Missing/partial getter evidence stays UNKNOWN; no post-failure getter or command-derived actual is permitted.'
        report['status']='SAVED_PREFIX' if all(v is not False for v in checks.values()) else 'INCOMPLETE_EVIDENCE'
        return report
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:
        report.update(status='UNKNOWN',error=repr(exc));return report


def layered_results(entry,result,prefix):
    c=result.get('completion_checks',{});d=entry.get('transport_diagnostic') or {};m=d.get('carrier_motion') or {}
    ticks=entry.get('completed_physics_steps',0);failure=d.get('first_failure') or {}
    physical=d.get('stop_reason') in ('TRANSPORT_GUARD','OTHER_PHYSICAL_GUARD')
    def outcome(key,started):
        if c.get(key) is True:return 'PASS'
        if not started:return 'NOT_RUN'
        return 'FAIL_PHYSICAL_GUARD' if physical else 'PARTIAL'
    return dict(A_authored_composition=('PASS_SOURCE_COMPOSITION' if composition_valid(entry.get('carrier_topology'))
                    else 'NOT_RUN' if entry.get('carrier_topology') is None else 'INCOMPLETE'),
        A_composition=outcome('A_frozen_composition',bool(m.get('scene_scope'))),
        B_native_views=outcome('B_native_views',bool(entry.get('carrier_initialization') or d.get('native')
                    or entry.get('carrier_control_initialization_failure'))),
        C_claim_qref=outcome('C_claim_qref_admission',bool((d.get('lifecycle') or {}).get('authority_claim_committed'))),
        D_short_navigation=outcome('D_short_navigation',type(ticks) is int and ticks>0),
        E_parking=outcome('E_parking_121',type(ticks) is int and ticks>=NAV_TICKS),
        F_recording=prefix['status'],F_successful_natural_exit=bool(c.get('F_natural_exit')),
        F_owned_tree_exited=result.get('all_owned_processes_exited'),
        G_long_route='NOT_RUN',G_scanning='NOT_RUN',G_task_completion='NOT_RUN',
        G_inter_task_transport='NOT_RUN',G_surface='NOT_RUN',G_dual_robot='NOT_RUN',
        physical_first_failure_category=failure.get('category'),
        interpretation='Completion false is an unmet predicate. Independent evaluation details and stage states retain NOT_RUN/UNKNOWN; resource release is not task completion.')


def supervise(index):
    with runtime_lock():return _supervise_locked(index)


def _supervise_locked(index):
    attempt=attempt_path(index);frozen=verify_prepared(index)
    if not base.check_input_desktop()['input_desktop_opened']:raise RuntimeError('No input desktop; no headless fallback')
    command=build_command(attempt,frozen);child_env=os.environ.copy();child_env.update(legacy.OVERRIDES)
    record=dict(recorded_at=base.now(),task=TASK,attempt_index=index,cwd=str(ROOT),argv=command,
        windows_command_line=subprocess.list2cmdline(command),app_limit_seconds=180.,total_limit_seconds=600.,
        child_environment_overrides=legacy.OVERRIDES,maximum_apps=2,retry_reason=frozen['retry_reason'],
        authorization_sha256=sha(OUTPUT/AUTHORIZATION_NAME),startup_recovery=frozen['startup_recovery'],
        startup_diagnostics=frozen['startup_diagnostics'],profile=frozen['profile'])
    result={**record,'conda_pid':None,'target_pid':None,'conda_exit_code':None,'target_exit_code':None,
        'timed_out':False,'termination_requested':False,'job_assigned':False,'process_resumed':False,
        'all_owned_processes_exited':False,'remaining_owned_pids':[],'console_drain_complete':False,
        'supervisor_errors':[],'stage_names':[],'stage_events':[],'app_ready_event':None,
        'process_created':False,'app_attempts_consumed':0,'started_at':base.now()}
    job=process=reader=target=observer=None;events=queue.Queue();seen=set()
    started,started_epoch=time.monotonic(),time.time();app_started=None;app_ready=False
    def consume():
        nonlocal target,app_started,app_ready
        while True:
            try:kind,item,received,stamp=events.get_nowait()
            except queue.Empty:return
            if kind=='eof':result['console_drain_complete']=True
            elif kind=='error':result['supervisor_errors'].append(item)
            else:
                stage=item['stage'];result['stage_names'].append(stage)
                result['stage_events'].append(dict(stage=stage,elapsed_seconds=stamp-started,pid=item.get('pid')))
                if target is None:
                    if type(item.get('pid')) is not int or item['pid']<=0:raise RuntimeError('Missing target PID')
                    target=job.open_owned_process(item['pid']);result['target_pid']=item['pid'];seen.add(item['pid'])
                if item.get('pid')!=result['target_pid']:raise RuntimeError('Foreign runtime event')
                if stage=='app_constructor_begin':
                    if app_started is not None:raise RuntimeError('Second App creation forbidden')
                    app_started=stamp
                elif stage=='app_ready':
                    if app_started is None:raise RuntimeError('App ready without constructor')
                    app_ready=True;result['app_ready_event']=item;result['app_creation_seconds']=stamp-app_started
                    if stamp-app_started>180:result.update(timed_out=True,timeout_phase='app_creation')
                if stage in ('app_constructor_begin','app_ready','carrier_window_completed','work_failed','app_close_begin'):
                    print('[ENVELOPE_SUPERVISOR] '+stage+f' elapsed={stamp-started:.3f}s',flush=True)
    try:
        job=base.WindowsJob();verify_prepared(index)
        from _cr12_mobile_window_observer import OwnedWindowObserver
        observer=OwnedWindowObserver(attempt/'startup_windows.jsonl',attempt_id=attempt.name)
        observer.collect([],'supervisor_before_process',force=True);result['window_observer']=observer.summary()
        result['budget_before']=reserve_attempt(index,frozen);exclusive_json(attempt/'command.json',record)
        try:
            process=subprocess.Popen(command,cwd=ROOT,env=child_env,stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0,creationflags=0x00000004)
        except BaseException as exc:
            record_process_creation(index,error=repr(exc));raise
        result.update(conda_pid=process.pid,process_created=True,app_attempts_consumed=1)
        record_process_creation(index,pid=process.pid);job.assign(process);result['job_assigned']=True;seen.add(process.pid)
        reader=threading.Thread(target=base.drain_output,args=(process.stdout,attempt/'console.log',events),daemon=True)
        reader.start();job.resume(process);result['process_resumed']=True
        while True:
            consume();active=job.pids();seen.update(active);legacy.observe_owned_windows(observer,active,result)
            if time.monotonic()-started>=590:result.update(timed_out=True,timeout_phase='total_reserved_cleanup')
            if app_started is not None and not app_ready and time.monotonic()-app_started>=180:
                result.update(timed_out=True,timeout_phase='app_creation')
            if result['timed_out'] or result['supervisor_errors'] or (process.poll() is not None and not active):break
            time.sleep(.1)
    except BaseException as exc:
        result['supervisor_errors'].append(repr(exc));result['supervisor_traceback']=traceback.format_exc()
    finally:
        try:
            if process is not None:
                if result['job_assigned']:
                    if job.pids():result['termination_requested']=True;job.terminate()
                    while job.pids() and time.monotonic()-started<598:time.sleep(.05)
                    result['remaining_owned_pids']=job.pids();result['all_owned_processes_exited']=not result['remaining_owned_pids']
                else:
                    if process.poll() is None:result['termination_requested']=True;process.terminate()
                    process.wait(timeout=2);result['all_owned_processes_exited']=True
                result['conda_exit_code']=process.poll()
            else:result['all_owned_processes_exited']=True
            if reader is not None:reader.join(timeout=1);consume()
            if target is not None:result['target_exit_code']=job.exit_code(target)
            legacy.observe_owned_windows(observer,result['remaining_owned_pids'],result,force=True)
        except BaseException as exc:result['supervisor_errors'].append('cleanup: '+repr(exc))
        finally:
            if target is not None:job.kernel.CloseHandle(target)
            if job is not None:job.close()
    result.update(ended_at=base.now(),elapsed_seconds=time.monotonic()-started,seen_owned_pids=sorted(seen))
    if result['elapsed_seconds']>600:result.update(timed_out=True,timeout_phase='total_including_cleanup')
    result['process_exit_pass']=legacy.natural_exit_pass(result)
    try:
        result['budget_after']=budget_status();result['console_evidence']=base.console_evidence(attempt)
        result['kit_log']=base.copy_same_run_kit_log(result,attempt,started_epoch)
        paths=[attempt/'console.log']
        if result['kit_log'].get('destination'):paths.append(Path(result['kit_log']['destination']))
        result['excluded_audio_notifications'],result['native_fault_evidence']=legacy.scan_native_faults(paths)
        after,_=prepare.snapshot(legacy.SOURCE_CONFIG);result['source_config_unchanged']=after==frozen['source_config_before']
        result['input_code_unchanged']=(all(sha(ROOT/n)==v for n,v in frozen['direct_input_sha256'].items())
            and all(sha(n)==v for n,v in frozen['installed_source_sha256'].items()))
        entry,result['entry_read_error']=base.read_entry_result(attempt)
        result['completion_checks']=completion_checks(entry or {},result,attempt)
        result['startup_diagnostics_result']=legacy.startup_diagnostic_checks(result,attempt)
        result['completion_checks']['S_instrumented_startup']=result['startup_diagnostics_result']['status']=='PASS'
        result['prefix_evidence']=prefix_evidence(entry or {},attempt)
        result['layered_results']=layered_results(entry or {},result,result['prefix_evidence'])
        result['carrier_move_park_pass']=all(v is True for v in result['completion_checks'].values())
    except BaseException as exc:
        result['supervisor_errors'].append('final evidence: '+repr(exc));result['carrier_move_park_pass']=False
    result.update(classification=PASS if result['carrier_move_park_pass'] else 'CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_FAIL',
        scanning='NOT_RUN',task_completion='NOT_RUN',inter_task_transport='NOT_RUN')
    exclusive_json(attempt/'supervisor_result.json',result)
    print(json.dumps({k:result.get(k) for k in ('classification','process_exit_pass','elapsed_seconds','budget_after','completion_checks')}),flush=True)
    return 0 if result['carrier_move_park_pass'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--run',action='store_true')
    parser.add_argument('--attempt',type=int,choices=(1,2),required=True);args=parser.parse_args()
    if (os.name!='nt' or Path.cwd().resolve()!=ROOT or Path(sys.executable).resolve()!=(legacy.ENV_PREFIX/'python.exe').resolve()
            or sys.flags.utf8_mode!=1 or SELF_PATH!=ROOT/'scripts/environments/supervise_cr12_carrier_move_park.py'):
        raise RuntimeError('Fixed project interpreter/cwd/UTF8 supervisor entry required')
    if args.prepare:prepare_attempt(args.attempt);return 0
    return supervise(args.attempt)


if __name__=='__main__':raise SystemExit(main())



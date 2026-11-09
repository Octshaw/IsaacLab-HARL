"""Independent two-creation budget and owned-process supervision for stationary envelope hold."""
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

import supervise_cr12_mobile_base_scan as legacy
from _cr12_transport_envelope_hold_profile import PROFILE_NAME,PASS,TASK,MAX_APPS,RAW_NAME,profile_manifest,validate_profile_manifest
from run_cr12_transport_envelope_hold import ENTRY,validate_frozen_inputs

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'logs/scan_assignment/20261012_cr12_transport_envelope_runtime'
SELF_PATH=Path(__file__).resolve()
base,prepare=legacy.base,legacy.prepare
read_json,exclusive_json,sha=legacy.read_json,legacy.exclusive_json,legacy.sha
AUTHORIZATION_NAME='authorization.json'
REQUEST_SHA256='153b9f6455d55cf34eb21ef053a918e55a6a084a02a6a88a3a8cad90649c5ac7'
MUTEX_NAME=r'Local\IsaacLabHARL_CR12_20261012_TransportEnvelopeHold'


def authorization():
    value=read_json(OUTPUT/AUTHORIZATION_NAME)
    expected=dict(version=1,task=TASK,profile=PROFILE_NAME,maximum_apps=2,initial_actual_creations=0,
        user_request_sha256=REQUEST_SHA256,legacy_task='20261010_cr12_native_root_move_scan',
        legacy_actual_creations=4,legacy_maximum_apps=4,legacy_budget_read_only=True,
        allowed_retries=['constructor_same_configuration','local_engineering_fix'],physical_conclusion_retry=False)
    if set(value)!=set(expected)|{'historical_evidence_sha256'} or any(type(value[k]) is not type(v) or value[k]!=v for k,v in expected.items()):
        raise ValueError('Independent authorization differs from the exact two-App user scope')
    history=value['historical_evidence_sha256']
    required={f'logs/scan_assignment/20261010_cr12_native_root_move_scan/app_budget/attempt_{i:02d}_process_created.json' for i in range(1,5)}
    if not isinstance(history,dict) or not required<=set(history):raise ValueError('Old four creation facts must remain hash-linked')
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
    if ticks>=120 or entry.get('diagnostic_window_complete') is True or result.get('classification')==PASS:
        raise ValueError('An effective completed window stops this task')
    stages=set(result.get('stage_names',[]));kind=reason.get('kind')
    if kind=='constructor_same_configuration':
        if (ticks!=0 or entry.get('controlled_step_attempted') is not False
                or entry.get('host_summary') or entry.get('authority_claims')
                or 'app_ready' in stages or 'cr12_host_constructor_begin' in stages or not same_configuration
                or (result.get('timed_out') is True and result.get('timeout_phase')!='app_creation')):
            raise ValueError('Same-config retry is limited to constructor-only failure without physical data')
        return kind
    if kind!='local_engineering_fix':raise ValueError('No retry reason is authorized')
    if result.get('timed_out') is not False or result.get('termination_requested') is not False:
        raise ValueError('Engineering retries require naturally closed prior processes')
    failures=entry.get('failures',[])
    ordinary={'TypeError','ValueError','KeyError','AttributeError','ImportError','ModuleNotFoundError',
        'NameError','UnboundLocalError','FileNotFoundError','UnicodeEncodeError'}
    if (not failures or failures[0].get('type') not in ordinary or not reason.get('engineering_fix_evidence_sha256')
            or reason.get('physical_contract_unchanged') is not True):
        raise ValueError('A concrete ordinary engineering defect and unchanged physical contract are required')
    if ticks>0:
        diagnostic=entry.get('transport_diagnostic',{}); first=diagnostic.get('first_failure') or {}
        if (reason.get('failure_scope')!='execution_api_wiring' or reason.get('cpu_checks_passed') is not True
                or reason.get('physical_guard_conclusion_present') is not False
                or reason.get('recording_or_supervision_only') is not False
                or diagnostic.get('stop_reason')!='ENGINEERING_ERROR'
                or first.get('category') not in ordinary
                or entry.get('transport_recording_incomplete') or entry.get('secondary_failures')):
            raise ValueError('A physical/recording conclusion is not an execution API repair')
    return kind


def check_frozen(frozen,index):
    validate_frozen_inputs(frozen,ROOT)
    if frozen.get('task')!=TASK or type(frozen.get('attempt_index')) is not int or frozen['attempt_index']!=index:
        raise ValueError('Frozen task/attempt differs')
    if frozen.get('authorization_sha256')!=sha(OUTPUT/AUTHORIZATION_NAME):raise ValueError('Independent authorization not frozen')
    authorization()
    required={SELF_PATH.relative_to(ROOT).as_posix(),legacy.SELF_PATH.relative_to(ROOT).as_posix(),
        legacy.OLD_PATH.relative_to(ROOT).as_posix(),legacy.policy.HELPER_PATH.relative_to(ROOT).as_posix(),
        legacy.policy.PREPARE_PATH.relative_to(ROOT).as_posix(),
        'scripts/environments/_cr12_mobile_startup_diagnostics.py','scripts/environments/_cr12_mobile_window_observer.py',
        (OUTPUT/AUTHORIZATION_NAME).relative_to(ROOT).as_posix()}
    if not required<=set(frozen['direct_input_sha256']):raise ValueError('Owned supervision dependencies missing')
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
            # New evidence/auth files may be appended, but every old executable/input byte remains identical.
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
        process_created=True if type(pid) is int and pid>0 else False,pid=pid,error=error))


def _number(value):
    return type(value) in (int,float) and math.isfinite(value)


def _vector(value,size):
    return isinstance(value,list) and len(value)==size and all(_number(v) for v in value)


def _close(left,right,tolerance=1e-7):
    return _vector(left,len(right)) and _vector(right,len(right)) and all(abs(a-b)<=tolerance for a,b in zip(left,right))


def envelope_row_valid(value,parts):
    """Check recorded geometry evidence, without re-running FK or enlarging the box."""
    try:
        from _cr12_transport_envelope_contract import candidate_manifest
        candidate=candidate_manifest();tol=candidate['numerical_tolerance_m']
        rows=value['parts_bounds_B']
        if not (value['input_status']=='VALID' and value['containment_status']=='CONSERVATIVE_CONTAINMENT_PASS'
                and value['contained'] is True and value['violations']==[]
                and len(rows)==10 and {r['part'] for r in rows}==set(parts)
                and sum(r['fixed'] is True for r in rows)==3):return False
        for row in rows:
            margin=0. if row['fixed'] is True else .02
            if type(row['fixed']) is not bool or row['internal_margin_m']!=margin:return False
            for key in ('lower','upper','remaining_lower_m','remaining_upper_m'):
                if not _vector(row[key],3):return False
            for i in range(3):
                if (row['lower'][i]>=row['upper'][i]
                    or row['lower'][i]<candidate['bounds_B_m']['lower'][i]+margin-tol
                    or row['upper'][i]>candidate['bounds_B_m']['upper'][i]-margin+tol
                    or row['remaining_lower_m'][i]<-tol or row['remaining_upper_m'][i]<-tol):return False
            if not _number(row['minimum_margin_m']) or row['minimum_margin_m']<-tol:return False
        return all(_number(value[k]) and value[k]>=-tol for k in ('minimum_fixed_margin_m','minimum_moving_margin_m'))
    except (KeyError,TypeError,ValueError,OverflowError):return False


def interval_row_valid(value,q,moving_parts):
    try:
        rows=value['parts']
        return bool(value['status']=='CONDITIONAL_INTERVAL_PASS' and value['centre_q_rad']==q
            and value['interval_seconds']==1/120 and value['joint_halfwidth_rad']==.25/120
            and value['intersample_dynamics_proved'] is False and value['old_zero_neighbourhood_certificate_used'] is False
            and value['common_ancestor_factored'] is True and value['contact_offset_each_m']==.002
            and len(rows)==7 and {r['part'] for r in rows}==set(moving_parts)
            and all(all(_number(r[k]) and r[k]>=0 for k in
                ('conditional_displacement_m','source_uncertainty_m','remaining_after_interval_m')) for r in rows)
            and _number(value['minimum_remaining_space_m']) and value['minimum_remaining_space_m']>=0
            and _number(value['minimum_self_separation_m']) and value['minimum_self_separation_m']>1e-6
            and _number(value['minimum_arm_ground_m']) and value['minimum_arm_ground_m']>=-1e-6
            and type(value['forbidden_pairs']) is int and value['forbidden_pairs']==32
            and type(value['exempt_pairs']) is int and value['exempt_pairs']==13)
    except (KeyError,TypeError,ValueError,OverflowError):return False


def validate_hold_rows(rows,diagnostic,binding):
    """Replay only evidence identity/order/bounds; never reproduce controller mathematics."""
    try:
        from _cr12_mobile_native import THRESHOLDS
        rt=diagnostic['envelope_runtime'];initial=rt['binding_snapshot'];qref=rt['q_ref'];parts=rt['geometry']['parts']
        if len(rows)!=120 or not _vector(qref,6):return False
        digest=hashlib.sha256(struct.pack('<6d',*qref)).hexdigest()
        previous=initial['q_cmd'];generation=initial['integrator_generation'];clock=initial['clock']
        previous_actual_q=initial['native_q'];previous_actual_dq=initial['native_dq']
        native_limits={k:THRESHOLDS[k] for k in ('root_body_position_m','root_body_rotation_rad','fk_position_m',
            'fk_rotation_rad','jacobian_max_abs','instantaneous_twist_max_abs','position_tracking_m',
            'rotation_tracking_rad','fd_linear_mps','fd_angular_rps')}
        native_limits.update(legacy._motion_limits(THRESHOLDS),root_body_twist_max_abs=1e-4)
        guards={'guard_'+k for k in ('clock','joint','contact','geometry','frame','render_clock')}
        for i,row in enumerate(rows,1):
            command=row['command_input'];actual_clock=row['clock']
            if not (type(row['business_step']) is int and row['business_step']==i and row['binding']==binding
                    and row['mode']=='NO_ROOT_WRITE' and row['write_calls']==0 and row['q_ref']==qref
                    and row['q_ref_sha256']==digest and row['fully_guarded'] is True and row['first_failure'] is None
                    and row['native_sample_current'] is True and row['q_source']=='original_executor_native_state'
                    and _vector(actual_clock,2) and actual_clock[0]==clock[0]+i
                    # Match EnvelopeHoldControl._assert_sample's cumulative clock bound.
                    and abs(actual_clock[1]-clock[1]-i/120)<=1e-7
                    and row['integrator_generation']==generation+i
                    and command['generation']==generation+i-1 and command['previous_cmd']==previous
                    and command['q_ref']==command['transport_q']==qref and command['dt']==1/120
                    and command['clock'][0]==clock[0]+i-1
                    and abs(command['clock'][1]-clock[1]-(i-1)/120)<=1e-7
                    and _close(command['actual_q'],command['q']) and _close(command['actual_dq'],command['dq'])
                    and _close(command['actual_q'],previous_actual_q) and _close(command['actual_dq'],previous_actual_dq)
                    and set(row['guard_status'])==guards and all(v=='PASS' for v in row['guard_status'].values())
                    and row['goal_hash']==diagnostic['physical_evidence']['last_observed']['saved_raw_sample']['goal_hash']):return False
            if not all(_vector(row[k],6) for k in ('q','dq','q_cmd','dq_cmd')):return False
            if (max(map(abs,row['dq']))>.25+1e-7 or max(map(abs,row['dq_cmd']))>.15+1e-9
                    or max(abs(a-b) for a,b in zip(row['q_cmd'],previous))>.15/120+1e-9):return False
            if not all(envelope_row_valid(row[k],parts) for k in ('pre_envelope','post_envelope')):return False
            moving=[p['part'] for p in row['pre_envelope']['parts_bounds_B'] if not p['fixed']]
            if not interval_row_valid(row['pre_interval'],command['actual_q'],moving):return False
            if (set(row['native_maxima'])!=set(native_limits)
                    or any(not _number(row['native_maxima'][k]) or not 0<=row['native_maxima'][k]<=lim
                           for k,lim in native_limits.items())):return False
            previous=row['q_cmd']
            previous_actual_q=row['q'];previous_actual_dq=row['dq']
        return rows[-1]['envelope_check_counts']==rt['check_counts']
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError,struct.error):return False


def completion_checks(entry,result,attempt):
    names=('profile_and_recording_v2','initialization','q_ref_admission','bounded_120_window',
        'actual_pre_post_envelope','original_control_and_native_guards','claim_retained_no_task_completion',
        'camera_disabled_no_request','resource_release','configuration','startup_recovery','E_natural_exit')
    checks={k:False for k in names}
    checks['E_natural_exit']=bool(result.get('process_exit_pass') is True and legacy.natural_exit_pass(result))
    try:
        frozen=read_json(attempt/'preflight.json');validate_profile_manifest(frozen['profile'])
        d=entry['transport_diagnostic'];rt=d['envelope_runtime'];host=entry['host_summary'];execution=entry['mobile_execution']
        n=d['native'];provider=n['provider'];identity=provider['identity'];counters=d['counters'];life=d['lifecycle']
        raw=Path(d['raw_path']).resolve()
        if raw!=(attempt/RAW_NAME).resolve():return checks
        rows=[json.loads(line) for line in raw.read_text(encoding='utf-8').splitlines()]
        checks['profile_and_recording_v2']=bool(d['profile']==PROFILE_NAME and d['runtime_profile']==frozen['profile']==rt['profile']
            and entry['envelope_hold_profile']==frozen['profile'] and d['diagnostic_recording_version']==2
            and d['numeric_evidence_valid'] is True and d['diagnostic_evidence_complete'] is True
            and d['runtime_summary_status']=='AVAILABLE' and not entry.get('transport_recording_incomplete')
            and entry['failures']==entry['secondary_failures']==[] and d['first_failure'] is None
            and entry['status']=='WORK_COMPLETED_PENDING_PROCESS_EXIT' and entry['classification']==PASS
            and entry['envelope_hold_window_pass'] is True
            and entry['business_execution_pass'] is False and entry['original_move_scan_pass'] is False
            and rt['continuous_intersample_dynamics']=='CONDITIONAL_NOT_PROVED'
            and all(entry[k]=='NOT_RUN' for k in ('navigation','scanning','inter_task_transport')))
        initial=rt['initial_snapshot'];admitted=rt['admission_observed_snapshot'];bound=rt['binding_snapshot'];geometry=rt['geometry']
        geometry_hashes={Path(p).resolve().relative_to(ROOT).as_posix():v for p,v in geometry['source_sha256'].items()}
        checks['initialization']=bool(initial['clock'][0]==2 and initial['business_tick']==0
            and initial['integrator_generation']==0 and host['control_context_count']==1
            and host['robots']==host['tasks']==host['num_envs']==1 and host['proxy_env_constructed'] is False
            and len(host['rebuilds'])==1 and rt['geometry_source_loaded_once'] is True
            and geometry['part_count']==10 and geometry['frame']=='agv' and geometry['units']=='m'
            and geometry['evidence_kind']=='source_asset_geometry'
            and geometry_hashes and all(frozen['direct_input_sha256'].get(p)==v for p,v in geometry_hashes.items()))
        qref=rt['q_ref'];source=rt['q_ref_source'];preview=rt['admission_preview'];binding=execution['adapter_binding']
        checks['q_ref_admission']=bool(_vector(qref,6) and rt['q_ref_freeze_count']==1
            and source['source']=='independent_native_getters' and source['binding']==binding
            and source['actual_q']==qref and source['identity']==identity
            and source['reference_sha256']==hashlib.sha256(struct.pack('<6d',*qref)).hexdigest()
            and source['clock']==admitted['clock']==initial['clock']==bound['clock']
            and _close(qref,admitted['native_q']) and _close(qref,bound['q'])
            and initial['controller_object_id']==admitted['controller_object_id']==bound['controller_object_id']
            and initial['trust_anchor_q']==admitted['trust_anchor_q']==bound['trust_anchor_q']
            and initial['trust_radians']==admitted['trust_radians']==bound['trust_radians']
            and preview['generation_before']==preview['generation_after']==bound['integrator_generation']==0
            and preview['previous_before']==preview['previous_after']==initial['integrator_previous']
            and preview['committed'] is False and preview['submitted'] is False and preview['physics_steps']==0
            and rt['old_zero_q_guard_used'] is False)
        checks['bounded_120_window']=bool(len(rows)==120 and entry['completed_physics_steps']==120
            and d['completed_business_ticks']==d['last_fully_guarded_tick']==d['last_observed_physics_tick']==120
            and host['global_physics_ticks']==host['last_completed_guarded_tick']==120 and host['partial_block_ticks']==0
            and d['stop_reason']=='WINDOW_COMPLETE' and entry['diagnostic_window_complete'] is True
            and host['total_transitions']==d['ordinary_nonterminal_transitions']==10
            and d['original_host_horizon']==360 and d['original_claim_admission_ticks']==3132
            and d['diagnostic_cap_is_terminal_time_limit'] is False
            and counters['warm_ticks']==2 and counters['physics_ticks']==120
            and counters['command_submissions']==counters['integrator_generation']==120
            and counters['root_pose_writes']==counters['root_velocity_writes']==counters['joint_state_writes']==0
            and rt['observed_business_ticks']==rt['last_fully_guarded_tick']==120)
        checks['actual_pre_post_envelope']=validate_hold_rows(rows,d,binding)
        from _cr12_mobile_native import THRESHOLDS,GETTERS,WRITE_API
        spatial=('identity','root_body','fk','jacobian','instantaneous_twist')
        temporal=('clock','root_tracking','root_interval_velocity','base_native_speed','base_actual_increment','base_native_acceleration')
        counts=n['check_counts'];ec=rt['check_counts']; guards=entry['pose_summary']['guard_pass_counts']
        checks['original_control_and_native_guards']=bool(n['thresholds']==THRESHOLDS and n['write_api']==WRITE_API
            and n['root_write_attempts']==n['root_write_calls']==n['root_velocity_writes']==n['joint_state_writes']==n['physics_step_calls']==0
            and n['observations']==n['hold_no_write_checks']==120 and n['first_failure'] is None and n['poisoned'] is False
            and n['pending_command'] is False and n['mechanism_window_raw_count']==0
            and set(counts)==set(spatial+temporal) and all(counts[k]==121 for k in spatial) and all(counts[k]==120 for k in temporal)
            and provider['device']=='cuda:0' and provider['native_reads']==provider['read_attempts']==122
            and provider['synchronization_calls']==122 and provider['synchronization_advances_clock'] is False
            and set(provider['getter_calls'])==set(GETTERS) and all(v==122 for v in provider['getter_calls'].values())
            and identity['fixed_base'] is True and identity['body_count']==7 and identity['joint_count']==6 and identity['collider_count']==10
            and len(set(identity['body_paths']))==7 and len(set(identity['joint_paths']))==6
            and ec['initial_envelope']==ec['binding_admission']==1
            and all(ec[k]==120 for k in ('pre_envelope','pre_interval','post_envelope','pre_actual_control','command_commit','fully_guarded'))
            and set(guards)=={'clock','joint','contact','geometry','frame','render_clock'} and all(v==120 for v in guards.values()))
        authority=entry['current_at_diagnostic_stop'];claims=entry['authority_claims']
        trace=[json.loads(line) for line in (attempt/'envelope_lifecycle_trace.jsonl').read_text(encoding='utf-8').splitlines()]
        checks['claim_retained_no_task_completion']=bool(len(claims)==1 and all(claims[0].get(k)==v for k,v in binding.items())
            and entry['authority_deliveries']==[] and host['terminal_finished'] is False
            and life['authority_claim_committed'] is True and life['retained_binding'] is True
            and life['claims']==life['host_successful_begin_claim_records']==1
            and life['capture_requests']==life['deliveries']==life['pending_terminal_slots']==0
            and authority['ownership']==[[0]] and authority['completion_count']==[[0]] and authority['failed_pairs']==[[[False]]]
            and authority['termination_reason']==[0] and rt['runtime_task_complete'] is False
            and entry['terminal_transport']=={'historical_rows':0,'ack_completed':False}
            and len(trace)==10 and all(r['ordinary_nonterminal_transition']==i and r['physics_ticks']==i*12
                and r['terminal_historical_rows']==0 and r['terminal_ack_completed'] is False
                and r['claims']==1 and r['deliveries']==0 and r['after']['ownership']==[[0]]
                and r['after']['completion_count']==[[0]] and r['after']['failed_pairs']==[[[False]]]
                and r['after']['termination_reason']==[0] for i,r in enumerate(trace,1))
            and trace[-1]['after']==authority)
        camera=entry['camera_backend']
        checks['camera_disabled_no_request']=bool(camera['request_count']==camera['lifecycle']['begin_calls']==0
            and camera['product_event_count']==camera['unique_product_event_count']==0 and camera['request'] is None
            and camera['camera_update_count']==0 and camera['acquired'] is False and camera['retirements']==[]
            and camera['off']['updates_enabled'] is False and camera['errors']==[]
            and counters['camera_begin_calls']==counters['camera_on_count']==counters['host_capture_request_starts']==0
            and execution['camera_on_during_navigation']==0 and execution['camera_off_checks']>=120
            and all(r['actual'] is False and r['requested'] is False for r in camera['switches']))
        checks['resource_release']=bool(entry['camera_resources_released'] is True and entry['resource_release_before_stop'] is True
            and entry['simulation_stop_returned'] is True and entry['camera_release']['complete'] is True and entry['camera_release']['errors']==[])
        app=entry['app'];console=result['console_evidence'];tokens=console['final_kit_argv']
        expected={'--/app/vulkan=false','--/app/window/scaleToMonitor=false','--/app/window/dpiScaleOverride=1.0',
            '--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix()}
        checks['configuration']=bool(result['input_code_unchanged'] is True and result['source_config_unchanged'] is True
            and app['device']=='cuda:0' and app['headless'] is False and app['enable_cameras'] is True and app['vulkan_setting'] is False
            and result['kit_log']['actual_graphics_api']=='D3D12' and result['native_fault_evidence']==[]
            and all(tokens.count(t)==1 and sum(v.startswith(t.split('=',1)[0]+'=') for v in tokens)==1 for t in expected)
            and len(console['loaded_user_configs'])==1
            and Path(console['loaded_user_configs'][0]).resolve()==(attempt/'private_config/user.config.json').resolve()
            and entry['gui_startup_diagnostics']['after_app']['frozen_startup_checks_passed'] is True)
        checks['startup_recovery']=legacy.startup_recovery_pass(entry,result)
    except (OSError,KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError,struct.error):pass
    return checks


def supervise(index):
    with runtime_lock():return _supervise_locked(index)


def _supervise_locked(index):
    attempt=attempt_path(index);frozen=verify_prepared(index)
    if not base.check_input_desktop()['input_desktop_opened']:raise RuntimeError('No input desktop; no headless fallback')
    command=build_command(attempt,frozen);child_env=os.environ.copy();child_env.update(legacy.OVERRIDES)
    record=dict(recorded_at=base.now(),task=TASK,attempt_index=index,cwd=str(ROOT),argv=command,
        windows_command_line=subprocess.list2cmdline(command),app_limit_seconds=180.,total_limit_seconds=900.,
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
                if stage in ('app_constructor_begin','app_ready','envelope_hold_window_completed','work_failed','app_close_begin'):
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
            if time.monotonic()-started>=890:result.update(timed_out=True,timeout_phase='total_reserved_cleanup')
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
                    while job.pids() and time.monotonic()-started<898:time.sleep(.05)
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
    if result['elapsed_seconds']>900:result.update(timed_out=True,timeout_phase='total_including_cleanup')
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
        result['envelope_hold_pass']=all(v is True for v in result['completion_checks'].values())
    except BaseException as exc:
        result['supervisor_errors'].append('final evidence: '+repr(exc));result['envelope_hold_pass']=False
    result.update(classification=PASS if result['envelope_hold_pass'] else 'CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_FAIL',
        navigation='NOT_RUN',scanning='NOT_RUN',inter_task_transport='NOT_RUN')
    exclusive_json(attempt/'supervisor_result.json',result)
    print(json.dumps({k:result.get(k) for k in ('classification','process_exit_pass','elapsed_seconds','budget_after','completion_checks')}),flush=True)
    return 0 if result['envelope_hold_pass'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',action='store_true');mode.add_argument('--run',action='store_true')
    parser.add_argument('--attempt',type=int,choices=(1,2),required=True);args=parser.parse_args()
    if (os.name!='nt' or Path.cwd().resolve()!=ROOT or Path(sys.executable).resolve()!=(legacy.ENV_PREFIX/'python.exe').resolve()
            or sys.flags.utf8_mode!=1 or SELF_PATH!=ROOT/'scripts/environments/supervise_cr12_transport_envelope_hold.py'):
        raise RuntimeError('Fixed project interpreter/cwd/UTF8 supervisor entry required')
    if args.prepare:prepare_attempt(args.attempt);return 0
    return supervise(args.attempt)


if __name__=='__main__':raise SystemExit(main())

"""One newly authorized shared-task App, with independent handover completion checks.

Importing this module never creates an attempt, process, App, private config or
Windows handle. Historic process/config helpers are reused, not their budgets.
"""
from __future__ import annotations
import argparse
import copy
import ctypes
from ctypes import wintypes
import importlib.util
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import traceback

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT/'scripts/environments'))
import _cr12_shared_task_profile as profile

BASE_PATH = REPO_ROOT/'logs/scan_assignment/20261008_cr12_dual_gui_startup/repro/supervise_cr12_dual_gui_startup.py'
spec = importlib.util.spec_from_file_location('_shared_task_owned_process_tools', BASE_PATH)
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
ENTRY = 'scripts/environments/run_cr12_shared_task_handover.py'
OUTPUT_ROOT = REPO_ROOT/'logs/scan_assignment/20261009_cr12_shared_task_handover'
TASK = 'cr12_shared_task_handover'
CASE = profile.CASE
PASS_LABEL = 'CR12_SHARED_TASK_HANDOVER_INTEGRATION_PASS'
FAIL_LABEL = 'CR12_SHARED_TASK_HANDOVER_INTEGRATION_FAIL'
APP_LIMIT_SECONDS = profile.APP_CONSTRUCTOR_SECONDS
CASE_LIMITS = {CASE: {'total_seconds':profile.WALL_SECONDS}}
CONDA, ENV_PREFIX = base.CONDA, base.ENV_PREFIX
PREPARE_HELPER = BASE_PATH.parent/'prepare_private_user_config.py'
MODE_OVERRIDES, DPI_TOKENS = base.MODE_OVERRIDES, base.DPI_TOKENS
REQUIRED_CHECKS = frozenset(('shared_profile_and_guard_cpu', 'nominal_production_aabb_rollout',
    'shared_setup_and_executor_cpu', 'shared_runner_adapter_cpu', 'shared_host_authority_terminal_cpu',
    'shared_supervisor_cpu', 'syntax_checks', 'no_runtime_started'))
now, write_json, sha256 = base.now, base.write_json, base.sha256
WindowsJob, drain_output = base.WindowsJob, base.drain_output
check_input_desktop = base.check_input_desktop
read_entry_result, console_evidence = base.read_entry_result, base.console_evidence
copy_same_run_kit_log, native_fault_evidence = base.copy_same_run_kit_log, base.native_fault_evidence
integer = base.integer


def required_code_paths():
    names = [ENTRY, 'scripts/environments/_cr12_shared_task_profile.py',
        'scripts/environments/_cr12_gui_startup_diagnostics.py', 'scripts/environments/_cr12_lifecycle_host.py',
        'scripts/environments/_cr12_capture_runner.py', 'scripts/environments/_cr12_scan_executor.py',
        'scripts/environments/run_cr12_single_view_capture.py', 'scripts/environments/_cr12_single_view_capture.py',
        'scripts/environments/run_cr12_lifecycle_integration.py', 'scripts/environments/_cr12_runtime_support.py',
        'scripts/environments/_cr12_camera_capture.py', 'scripts/environments/_cr12_camera_mount.py',
        'scripts/environments/run_cr12_pose_target.py', 'scripts/environments/_cr12_pose_control.py']
    task = 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/'
    names += [task+n+'.py' for n in ('assignment_cr12_execution_adapter', 'assignment_event_profile_runtime_domain',
        'assignment_event_terminal_critic_sidecar', 'assignment_event_policy_evidence')]
    names += [p.relative_to(REPO_ROOT).as_posix() for p in (Path(__file__).resolve(),BASE_PATH,PREPARE_HELPER)]
    return frozenset(names)


def shared_preflight():
    path = OUTPUT_ROOT/'repro/preflight.json'
    value = json.loads(path.read_text(encoding='utf-8'))
    checks, code = value.get('checks'), value.get('code_sha256')
    if (value.get('task') != TASK or value.get('all_passed') is not True
            or not isinstance(checks,dict) or not REQUIRED_CHECKS <= set(checks)
            or any(v is not True for v in checks.values())
            or not isinstance(code,dict) or not required_code_paths() <= set(code)):
        raise ValueError('Missing fixed shared-task CPU preflight or directly used code inputs')
    for relative,digest in code.items():
        target=(REPO_ROOT/relative).resolve()
        if (not target.is_relative_to(REPO_ROOT) or not isinstance(digest,str)
                or re.fullmatch('[0-9a-f]{64}',digest) is None or sha256(target)!=digest):
            raise ValueError('Frozen direct input changed: '+relative)
    return path,value


def build_command(attempt,case):
    if case != CASE: raise ValueError('Only the shared cancel/clear/handover case is authorized')
    return base.build_command(attempt,case)


def budget_for_attempt(attempt,case):
    attempt=Path(attempt).resolve()
    if case != CASE or attempt.parent != OUTPUT_ROOT.resolve() or attempt.name!='attempt_01':
        raise ValueError('This new task authorizes only its fixed case and attempt_01')
    if attempt.exists() or any(p.is_dir() and p.name.startswith('attempt_') for p in OUTPUT_ROOT.iterdir()):
        raise FileExistsError('One App maximum; existing attempts cannot be replaced or retried')
    return {'task':TASK,'profile':profile.PROFILE_NAME,'max_apps':1,'automatic_apps':0,
            'automatic_controlled':0,'retry_allowed':False}


def acquire_run_lock():
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    kernel.CreateMutexW.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
    ctypes.set_last_error(0)
    handle=kernel.CreateMutexW(None,False,'Local\\IsaacLabHARL_CR12_20261009_SharedTask_Runtime')
    error=ctypes.get_last_error()
    if not handle: raise ctypes.WinError(error)
    if error==183:
        kernel.CloseHandle(handle)
        raise RuntimeError('Another supervisor owns this task slot')
    return kernel,handle


# Only these generic helpers resolve task-owned inputs via module globals. The
# old module is loaded privately; no historic file, output or budget is changed.
base.ENTRY,base.OUTPUT_ROOT,base.CASE_LIMITS=ENTRY,OUTPUT_ROOT,CASE_LIMITS
base.shared_preflight=shared_preflight
verify_pre_popen,prepare_attempt=base.verify_pre_popen,base.prepare_attempt
post_config_summary,expected_kit_tokens=base.post_config_summary,base.expected_kit_tokens


def close_valid(off):
    return bool(isinstance(off,dict) and off.get('confirmed') is True and off.get('updates_enabled') is False
        and off.get('independent_observer_active') is True and integer(off.get('opportunity_count'),30)
        and integer(off.get('quiet_opportunities'),6,off['opportunity_count']))


def request_valid(row,directory,*,cancelled):
    try:
        req=row['request']; arrival=req['arrival']
        if (req.get('state') != ('FAILED_OFF' if cancelled else 'SUCCEEDED_OFF')
                or req.get('acquired') is not (not cancelled) or req.get('custody_held') is not (not cancelled)
                or req.get('off_confirmed') is not True or req.get('delivery_policy')!='raw-held-with-custody'
                or row.get('cancel_issued') is not cancelled or row.get('cancel_raced') is not False
                or row.get('retired_after_receipt') is not True or row.get('metadata_saved') is not True
                or not integer(req.get('completed_physics_steps'),1,profile.REQUEST_STEPS)
                or not integer(req.get('capture_steps'),0,profile.CAPTURE_MAX_STEPS)
                or not integer(req.get('close_steps'),0,profile.CLOSE_MAX_STEPS)
                or not integer(arrival.get('physics_step'),1,profile.POSE_STEPS)
                or not integer(arrival.get('stable_samples'),profile.STABLE_SAMPLES)
                or not finite(arrival.get('stable_span_s'),lower=profile.STABLE_SECONDS-1e-6)
                or not close_valid(row.get('off_confirmation'))): return False
        if cancelled:
            if (req.get('failure',{}).get('category')!='CANCELLED'
                    or row.get('capture_metadata') is not None or row.get('artifact_saved') is not False
                    or (directory/'camera_rgba.png').exists()): return False
        elif req.get('failure') is not None or base.source_identity(row) is None: return False
        stored=json.loads((directory/'capture_metadata.json').read_text(encoding='utf-8'))
        return all(stored.get(k)==row.get(k) for k in ('request','authority_receipt','retired_after_receipt',
            'capture_metadata','off_confirmation','scanner_task_target','cleanup_target','clear_evidence'))
    except (OSError,KeyError,TypeError,ValueError,AttributeError): return False


def finite(value,*,lower=-math.inf,upper=math.inf):
    return type(value) in (int,float) and math.isfinite(value) and lower<=value<=upper


def setup_valid(entry):
    try:
        instances={r['robot_id']:r for r in entry['instance_setup']}
        init=entry['initialization'];before,after=init['before_reset_clock'],init['after_reset_clock']
        publication=entry['common_camera_publication']
        maps=[instances[i]['native_instance_mapping'] for i in (0,1)]
        return bool(set(instances)=={0,1} and init['reset_calls']==1 and init['hidden_settle_steps']==0
            and after[0]-before[0]==2 and abs(after[1]-before[1]-2*profile.DT)<=1e-6
            and publication['pass'] is True and publication['forward_calls']==1 and publication['instance_count']==2
            and len({r['object_id'] for r in maps})==len({r['view_object_id'] for r in maps})==2
            and all(m['verified'] is True and m['prim_path']==f'/World/CR12_{i}'
                and len(m['native_body_paths'])==7 and len(m['native_dof_paths'])==6
                and all(p.startswith(f'/World/CR12_{i}/') for p in m['native_body_paths']+m['native_dof_paths'])
                for i,m in enumerate(maps))
            and all(instances[i]['preinit_instance_mapping']['independent_expected_root']==profile.root_pose(i).tolist()
                and instances[i]['preinit_instance_mapping']['body_and_joint_paths_verified'] is True
                and instances[i]['initialization']['joint_state_writes']==1
                and instances[i]['initialization']['root_state_writes']==0 for i in (0,1)))
    except (KeyError,TypeError,ValueError,IndexError): return False


def completion_checks(entry,result,attempt):
    checks=dict(work_and_exit=False,setup_mapping=False,nonzero_setup=False,host_and_authority=False,
        a_cancel_off=False,clear_release_handover=False,b_fresh_off=False,resource_continuity=False,
        terminal_transport=False,pose_and_physics=False,artifact_delivery_pass=False)
    try:
        if not isinstance(entry,dict) or result.get('case')!=CASE: return checks
        ready=result.get('app_ready_event') or {}
        checks['work_and_exit']=bool(result.get('process_exit_pass') is True
            and result.get('failure_events')==[] and result.get('native_fault_evidence')==[]
            and result.get('kit_log',{}).get('actual_graphics_api')=='D3D12'
            and ready.get('enable_cameras') is True and ready.get('headless') is False
            and ready.get('device')=='cuda:0' and ready.get('vulkan_setting') is False
            and Path(ready.get('experience','')).name=='isaaclab.python.rendering.kit'
            and entry.get('integration_case')==CASE and entry.get('case_work_pass') is True
            and entry.get('business_execution_pass') is True and entry.get('classification')==PASS_LABEL
            and entry.get('case_classification')==PASS_LABEL and entry.get('work_completed') is True
            and entry.get('diagnostics_complete') is True and entry.get('failures')==[]
            and entry.get('secondary_failures')==[])
        checks['setup_mapping']=setup_valid(entry)
        host=entry['host_summary'];handover=entry['shared_handover'];setup=handover['setup']
        total=entry['completed_physics_steps'];s=setup['ticks'];transitions=host['total_transitions']
        checks['nonzero_setup']=bool(setup['status']=='SETUP_HOLD_READY'
            and integer(s,profile.STABLE_SAMPLES,profile.SETUP_MAX_STEPS)
            and integer(setup['stable_samples'],profile.STABLE_SAMPLES,s)
            and finite(setup['stable_span_s'],lower=profile.STABLE_SECONDS-1e-6)
            and setup['claim_count']==setup['authority_transitions']==0)
        if not integer(total,1,profile.TOTAL_CONTROLLED_MAX_STEPS): return checks
        rows,claims,deliveries=entry['requests'],entry['authority_claims'],entry['authority_deliveries']
        if not all(isinstance(v,list) and len(v)==2 for v in (rows,claims,deliveries)): return checks
        a,b=rows
        attribution=True
        for i,(row,claim,receipt) in enumerate(zip(rows,claims,deliveries)):
            attribution &= bool(row['robot_id']==claim['robot_id']==receipt['robot_id']==i
                and row['task_id']==claim['task_id']==receipt['task_id']==0
                and row['authority_receipt']==receipt and receipt['outcome']==('cancelled' if i==0 else 'completed')
                and receipt['acquired'] is (i==1) and row['attempt_id']==attempt.name
                and all(row[k]==claim[k]==receipt[k] for k in ('goal_id','capture_id','attempt_id','claim_token','episode_generation'))
                and integer(receipt['facts_consume_token'],1) and integer(receipt['authority_receipt_id'],1)
                and row['scanner_task_target']==profile.scanner_target().tolist()
                and claim['target_matrix']==profile.scanner_target().tolist()
                and row['receipt_then_retire_step']==row['global_end_step']
                and (row['global_start_step']-s)%profile.BLOCK_STEPS==0
                and (row['global_end_step']-s)%profile.BLOCK_STEPS==0
                and 0<row['global_end_step']-row['global_start_step']<=
                    (profile.A_BINDING_TICKS if i==0 else profile.B_BINDING_TICKS)+profile.BLOCK_STEPS)
        checks['host_and_authority']=bool(attribution and a['global_start_step']==s
            and a['global_end_step']==b['global_start_step'] and b['global_end_step']==total
            and a['claim_token']!=b['claim_token'] and a['goal_id']!=b['goal_id'] and a['capture_id']!=b['capture_id']
            and integer(transitions,1,profile.HOST_TRANSITIONS) and total==s+profile.BLOCK_STEPS*transitions
            and host['global_physics_ticks']==total and host['render_count']==total//profile.RENDER_INTERVAL
            and host['setup_ticks']==s and host['partial_block_ticks']==0
            and all(host.get(k)==v for k,v in (('num_envs',1),('robots',2),('tasks',1),('control_decimation',12),
                ('dt',profile.DT),('render_interval',2),('request_count',2),('bind_count',2),
                ('transaction_count',transitions),('delivered_count',2),('control_context_count',2)))
            and host['terminal_finished'] is True and host['cancel_consumed'] is True
            and host['proxy_env_constructed'] is False and entry['schema_dimensions']=={'actor':73,'critic':71})
        checks['a_cancel_off']=request_valid(a,base.request_directory(attempt,a),cancelled=True)
        checks['b_fresh_off']=bool(request_valid(b,base.request_directory(attempt,b),cancelled=False)
            and a['request']['render_product_path']!=b['request']['render_product_path'])
        clear=a['clear_evidence'];release=handover['clear_release'];admission=handover['b_admission']
        end=a['global_end_step']
        phases={row['phase']:row['global_step'] for row in a['execution_phases']}
        checks['clear_release_handover']=bool(integer(clear['stable_samples'],121)
            and finite(clear['stable_span_s'],lower=1-1e-6) and clear['physics_step']==end
            and clear['window_end_step']==end and clear['peer_physics_step']==end and clear['peer_park_verified'] is True
            and finite(clear['fixed_q_error_rad'],lower=0,upper=math.radians(profile.TUBE_DEG))
            and finite(clear['position_error_m'],lower=0,upper=.002)
            and finite(clear['orientation_error_rad'],lower=0,upper=math.radians(.25))
            and finite(clear['max_abs_native_dq_rad_s'],lower=0,upper=.01)
            and clear['claim_token']==a['claim_token'] and clear['goal_id']==a['goal_id']
            and a['cleanup_start']['global_step']==phases['RETREATING_BOUND']
            and phases['OFF_CONFIRMED_NO_DATA']<=phases['RETREATING_BOUND']<phases['CLEAR_HOLD_READY']<=end
            and end-a['cleanup_start']['global_step']<=profile.CLEANUP_STEPS+profile.BLOCK_STEPS
            and release['pending_step']==end==admission['step']==b['global_start_step']
            and admission['a_off_clear'] is True and admission['a_retired_after_receipt'] is True
            and a['block_end_checks'] and any(row['global_step']==end for row in a['block_end_checks'])
            and all(row['off'] is True
                and row['holding'] is True and row['healthy'] is True and row['no_data'] is True
                for row in a['block_end_checks'] if row['global_step']==end))
        checks['artifact_delivery_pass']=bool(entry.get('artifact_delivery_pass') is True
            and b.get('artifact_saved') is True and base.saved_artifact_valid(b,base.request_directory(attempt,b))
            and a.get('artifact_saved') is False)
        backends,releases,ids=entry['camera_backends_final'],entry['camera_releases'],entry['device_identity_samples']
        groups=[[r['identity'] for r in ids if r['robot_id']==i] for i in (0,1)]
        custody=entry['custody_after_rebuild']
        checks['resource_continuity']=bool(entry['device_identity_unchanged'] is True and len(ids)==4
            and all(len(g)==2 and all(integer(g[0].get(k),1) and g[0][k]==g[1][k] for k in base.IDENTITY_KEYS) for g in groups)
            and all(groups[0][0][k]!=groups[1][0][k] for k in base.IDENTITY_KEYS)
            and all(backends[str(i)]['errors']==[] and backends[str(i)]['integration_mode'] is True
                and all(backends[str(i)]['lifecycle'].get(k)==1 for k in ('prepare_calls','initialize_calls','begin_calls',
                    'off_confirmed_count','retire_effective_count','release_effective_count'))
                and releases[str(i)]['complete'] is True and releases[str(i)]['errors']==[] for i in (0,1))
            and custody['count']==1 and custody['all_readonly'] is True and len(custody['rgba_sha256'])==1)
        history=entry['terminal_history'];transport=entry['terminal_transport'];pre=entry['terminal_before_reset'];post=entry['current_after_reset']
        rebuilds=host['rebuilds']
        checks['terminal_transport']=bool(len(history)==1 and history[0]['coverage_after_transition']==[True]
            and history[0]['completion_count']==[0,1] and history[0]['updated_failed_pairs']==[[False],[False]]
            and history[0]['terminated'] is True and history[0]['truncated'] is False
            and history[0]['sidecar_critic_dimension']==history[0]['sidecar_audit_dimension']==71
            and transport['historical_rows']==1 and transport['pending_slots_after_facade']==0 and transport['ack_completed'] is True
            and pre['result_present'] is True and post['result_present'] is False
            and pre['episode_generation'][0]+1==post['episode_generation'][0]
            and pre['transition_generation']==post['transition_generation'] and post['completion_count']==[[0,0]]
            and [r['kind'] for r in rebuilds]==['initial','safe_terminal_logical']
            and rebuilds[1]['physics_unchanged'] is True and rebuilds[1]['clock_before']==rebuilds[1]['clock_after']
            and rebuilds[1]['robots_before']==rebuilds[1]['robots_after'])
        instances=entry['instance_setup'];cross=entry['cross_robot_geometry'];forces=entry['external_forces_setup']
        readbacks={r['phase']:r for r in forces['readbacks']}
        checks['pose_and_physics']=bool(all(r['native_parameters_unchanged'] is True
            and all(r['physical_summary'].get(k) is True for k in ('all_guards_passed','native_lifecycle_pass',
                'visual_preinit_pass','mount_pose_checks_pass'))
            and all(r['physical_summary']['guard_pass_counts'][k]==total for k in base.GUARDS) for r in instances)
            and entry.get('asset_protection',{}).get('pass') is True
            and all(entry.get(k) is True for k in ('camera_resources_released','resource_release_before_stop',
                'simulation_stop_returned','app_close_requested'))
            and cross['actual_checks']>=total and cross['command_checks']==2*total
            and cross['calls']==cross['actual_checks']+cross['command_checks']+1
            and cross['logical_pair_checks']==100*cross['calls'] and finite(cross['minimum_axis_gap_m'],lower=0)
            and forces['mode']=='on' and forces['source']=='explicit_cli'
            and forces['before']['resolved'] is False and forces['after']['resolved'] is True
            and all(readbacks[p]['resolved'] is True and readbacks[p]['matches_expected'] is True
                for p in ('after_apply','after_first_reset','before_exit')))
    except (OSError,KeyError,TypeError,ValueError,AttributeError,IndexError): pass
    return checks


def finish_result(entry,result,attempt,config_pre,source_tree,private_tree):
    entry=entry if isinstance(entry,dict) else {}
    checks=result['completion_checks']=completion_checks(entry,result,attempt)
    try:
        config_post=post_config_summary(attempt,config_pre,source_tree,private_tree)
    except BaseException as exc:
        config_post={'source_status':'UNKNOWN','source_unchanged':None,'errors':[repr(exc)]}
    write_json(attempt/'config_runtime_summary.json',config_post)
    evidence=result['console_evidence'];tokens=evidence.get('final_kit_argv') or []
    argv_pass=bool(all(tokens.count(t)==1 for t in expected_kit_tokens(attempt))
        and all(sum(t.startswith(token.split('=')[0]+'=') for t in tokens)==1 for token in DPI_TOKENS)
        and sum(t.startswith('--/app/userConfigPath=') for t in tokens)==1 and not evidence.get('parse_errors'))
    loaded=evidence.get('loaded_user_configs') or []
    private_loaded=bool(len(loaded)==1 and Path(loaded[0]).resolve()==(attempt/'private_config/user.config.json').resolve())
    isolation=bool(config_pre and config_post.get('source_unchanged') is True and not config_post.get('errors')
                   and argv_pass and private_loaded)
    result['layer_checks']={'level_0_config_isolation':isolation}
    gui=base.startup_layers(entry,result)['GUI_APP_CONSTRUCTION']=='PASS'
    result.update(config_isolation_status=config_post['source_status'],
        final_kit_argv_private_and_d3d12=argv_pass,loaded_private_user_config=private_loaded,
        gui_startup_diagnostics_pass=gui,artifact_delivery_pass=checks['artifact_delivery_pass'],
        integration_business_pass=all(v for k,v in checks.items() if k not in ('work_and_exit','artifact_delivery_pass')),
        integration_runtime_pass=bool(all(checks.values()) and isolation and gui),formal_acceptance_written=False)
    result['classification']=(PASS_LABEL if result['integration_runtime_pass'] else
        'NOT_HIT' if entry.get('case_classification')=='NOT_HIT' else FAIL_LABEL)
    if result.get('conda_pid') is None and result.get('desktop_preflight',{}).get('input_desktop_opened') is False:
        result['classification']='NOT_RUN_NO_GUI'
    def layer(passed,reached): return 'PASS' if passed else 'FAIL' if reached else 'NOT_REACHED'
    handover=entry.get('shared_handover') or {};rows=entry.get('requests') or []
    result['validation_layers']={
        'IMPLEMENTATION_CPU':layer(bool(config_pre and config_pre.get('all_passed')),True),
        'GUI_APP_CONSTRUCTION':layer(gui,'app_constructor_begin' in result['stage_names']),
        'STARTUP_AND_INSTANCE_SETUP':layer(checks['setup_mapping'],bool(entry.get('instance_setup'))),
        'NONZERO_SETUP_HOLD':layer(checks['nonzero_setup'],bool(handover.get('setup'))),
        'A_APPROACH_AND_CANCEL_OFF':layer(checks['a_cancel_off'] or
            entry.get('validation_layers',{}).get('A_APPROACH_AND_CANCEL_OFF')=='PASS',
            bool(entry.get('authority_claims'))),
        'A_BOUND_RETREAT_AND_CLEAR_RELEASE':layer(checks['clear_release_handover'],bool(handover.get('retreat_switch'))),
        'B_SHARED_TASK_CAPTURE':layer(checks['b_fresh_off'] and checks['artifact_delivery_pass'],
                                    any(r.get('robot_id')==1 for r in entry.get('authority_claims',[]))),
        'AUTHORITY_TERMINAL_AND_SHUTDOWN':layer(checks['terminal_transport'] and result['process_exit_pass'],
                                              bool(entry.get('terminal_history')))}
    result['input_code_unchanged']=False
    try:
        shared_preflight()
        result['input_code_unchanged']=True
    except BaseException as exc:
        result['supervisor_errors'].append('frozen input post-check: '+repr(exc))
        result.update(integration_runtime_pass=False,classification=FAIL_LABEL)
    write_json(attempt/'supervisor_result.json',result)


def supervise(attempt, case, decision_note, budget):
    execution_authority = 'AUTOMATIC'
    total_limit = CASE_LIMITS[case]['total_seconds']
    work_limit = total_limit - 10.0
    command = build_command(attempt, case)
    child_env = os.environ.copy()
    child_env.update(MODE_OVERRIDES)
    record = {'recorded_at': now(), 'case': case, 'cwd': str(REPO_ROOT), 'argv': command,
              'windows_command_line': subprocess.list2cmdline(command), 'decision_note': decision_note,
              'app_limit_seconds': APP_LIMIT_SECONDS, 'total_limit_seconds': total_limit,
              'child_environment_overrides': MODE_OVERRIDES, 'execution_authority': execution_authority,
              'budget_before': budget, 'work_limit_seconds': work_limit}
    write_json(attempt / 'command.json', record)
    result = {**record, 'started_at': None, 'conda_pid': None, 'target_pid': None,
              'conda_exit_code': None, 'target_exit_code': None, 'all_owned_processes_exited': False,
              'timed_out': False, 'termination_requested': False, 'job_assigned': False,
              'process_resumed': False, 'controlled_step_attempted': False, 'console_drain_complete': False, 'supervisor_errors': [],
              'failure_events': [], 'stage_names': [], 'stage_events': [], 'app_ready_event': None,
              'process_exit_pass': False, 'integration_runtime_pass': False}
    job = process = reader = target_handle = None
    events = queue.Queue()
    started = started_epoch = app_started = None
    app_ready = False
    seen = set()
    config_pre = source_tree = private_tree = None

    def consume():
        nonlocal target_handle, app_started, app_ready
        while True:
            try:
                kind, item, received_at, stamp = events.get_nowait()
            except queue.Empty:
                return
            if kind == 'eof':
                result['console_drain_complete'] = True
            elif kind == 'error':
                result['supervisor_errors'].append(item)
            else:
                stage = item['stage']
                result['stage_names'].append(stage)
                result['stage_events'].append({'stage': stage, 'received_at': received_at,
                                               'elapsed_seconds': stamp-started, 'pid': item.get('pid'),
                                               'goal_id': item.get('goal_id'), 'capture_id': item.get('capture_id'),
                                               'attempt_id': item.get('attempt_id'), 'global_step': item.get('global_step'),
                                               'robot_id': item.get('robot_id'), 'task_id': item.get('task_id')})
                result['last_stage'] = stage
                if target_handle is None:
                    pid = item.get('pid')
                    if type(pid) is not int or pid <= 0:
                        raise RuntimeError('Missing target pid in runtime event')
                    target_handle = job.open_owned_process(pid)
                    result['target_pid'] = pid
                    seen.add(pid)
                if item.get('pid') != result['target_pid']:
                    raise RuntimeError('Runtime event from a different target pid')
                if stage == 'app_constructor_begin':
                    if app_started is not None:
                        raise RuntimeError('Duplicate App creation')
                    app_started = stamp
                elif stage == 'app_ready':
                    app_ready = True
                    result['app_ready_event'] = item
                    if app_started is None:
                        raise RuntimeError('App ready without begin')
                    result['app_creation_seconds'] = stamp - app_started
                    if stamp - app_started > APP_LIMIT_SECONDS:
                        result.update(timed_out=True, timeout_phase='app_creation')
                elif stage in ('work_failed', 'app_close_failed', 'close_failure'):
                    result['failure_events'].append(item)
                elif stage == 'controlled_step_begin':
                    result['controlled_step_attempted'] = True
                elif stage == 'work_completed':
                    result['work_completed_event'] = item
                print('[SUPERVISOR] ' + stage + f' elapsed={stamp-started:.3f}s', flush=True)

    try:
        result['desktop_preflight'] = check_input_desktop()
        if not result['desktop_preflight']['input_desktop_opened']:
            raise RuntimeError('No input desktop; no headless substitution')
        job = WindowsJob()
        started, started_epoch = time.monotonic(), time.time()
        result['started_at'] = now()
        config_pre, source_tree, private_tree = verify_pre_popen(attempt)
        result['preflight_task'] = config_pre['task']
        write_json(attempt / 'config_runtime_summary.json', {'pre_popen': config_pre, 'status': 'PRE_POPEN_VERIFIED'})
        process = subprocess.Popen(command, cwd=REPO_ROOT, env=child_env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0,
                                   creationflags=0x00000004)
        result['conda_pid'] = process.pid
        job.assign(process)
        result['job_assigned'] = True
        seen.add(process.pid)
        reader = threading.Thread(target=drain_output, args=(process.stdout, attempt / 'console.log', events), daemon=True)
        reader.start()
        job.resume(process)
        result['process_resumed'] = True
        while True:
            consume()
            active = job.pids()
            seen.update(active)
            elapsed = time.monotonic() - started
            if elapsed >= work_limit:
                result.update(timed_out=True, timeout_phase='work_reserved_cleanup')
            if not app_ready and app_started is not None and time.monotonic()-app_started >= APP_LIMIT_SECONDS:
                result.update(timed_out=True, timeout_phase='app_creation')
            if result['timed_out'] or result['supervisor_errors']:
                break
            if process.poll() is not None and not active:
                break
            time.sleep(0.1)
    except BaseException as error:
        result['supervisor_errors'].append(f'{type(error).__name__}: {error}')
        result['supervisor_traceback'] = traceback.format_exc()
    finally:
        deadline = time.monotonic() if started is None else started + total_limit
        try:
            if process is not None:
                if result['job_assigned']:
                    if job.pids():
                        result['termination_requested'] = True
                        job.terminate()
                    while job.pids() and time.monotonic() < deadline - 2:
                        time.sleep(0.05)
                    result['remaining_owned_pids'] = job.pids()
                    result['all_owned_processes_exited'] = not result['remaining_owned_pids']
                else:
                    if process.poll() is None:
                        result['termination_requested'] = True
                        process.terminate()
                    process.wait(timeout=max(0.01, min(5, deadline-time.monotonic())))
                    result['all_owned_processes_exited'] = True
                result['conda_exit_code'] = process.poll()
            else:
                result['all_owned_processes_exited'] = True
            if reader is not None:
                reader.join(timeout=max(0.0, min(1.0, deadline-time.monotonic())))
                consume()
            if target_handle is not None:
                result['target_exit_code'] = job.exit_code(target_handle)
        except BaseException as error:
            result['supervisor_errors'].append(f'cleanup: {error!r}')
        finally:
            if target_handle is not None:
                job.kernel.CloseHandle(target_handle)
            if job is not None:
                job.close()
        result['ended_at'] = now()
        result['seen_owned_pids'] = sorted(seen)
        result['elapsed_seconds'] = None if started is None else time.monotonic()-started
        if started is not None and result['elapsed_seconds'] > total_limit:
            result.update(timed_out=True, timeout_phase='total_including_cleanup')
        result['process_exit_pass'] = bool(
            {'process_started','app_constructor_begin','app_ready','app_close_begin'}.issubset(result['stage_names'])
            and result['conda_exit_code'] == 0 and result['target_exit_code'] == 0
            and result['all_owned_processes_exited'] and result['console_drain_complete']
            and not result['timed_out'] and not result['termination_requested'] and not result['supervisor_errors'])
        result['console_evidence'] = console_evidence(attempt)
        result['kit_log'] = copy_same_run_kit_log(result, attempt, started_epoch)
        paths = [attempt / 'console.log']
        if result['kit_log'].get('destination'):
            paths.append(Path(result['kit_log']['destination']))
        result['native_fault_evidence'] = native_fault_evidence(paths)
        entry, result['entry_read_error'] = read_entry_result(attempt)
        result['controlled_attempt_counted'] = bool(result['controlled_step_attempted']
            or (entry or {}).get('controlled_step_attempted') is True
            or (type((entry or {}).get('completed_physics_steps')) is int
                and entry['completed_physics_steps'] > 0))
        result['budget_after'] = {**budget, 'automatic_apps': budget.get('automatic_apps', 0) + (execution_authority == 'AUTOMATIC'),
            'automatic_controlled': budget.get('automatic_controlled', 0) + (execution_authority == 'AUTOMATIC' and result['controlled_attempt_counted'])}
        finish_result(entry, result, attempt, config_pre, source_tree, private_tree)
    print(json.dumps({k:result[k] for k in ('classification','integration_runtime_pass','process_exit_pass',
                                          'timed_out','all_owned_processes_exited','elapsed_seconds')}), flush=True)
    return 0 if result['integration_runtime_pass'] else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt-dir',type=Path,required=True)
    parser.add_argument('--integration-case',choices=(CASE,),required=True)
    args=parser.parse_args()
    if (os.name!='nt' or Path.cwd().resolve()!=REPO_ROOT
            or Path(sys.executable).resolve()!=(Path(ENV_PREFIX)/'python.exe').resolve() or sys.flags.utf8_mode!=1):
        parser.error('Use the approved repository, harl Python and UTF8 mode')
    kernel,lock=acquire_run_lock()
    try:
        attempt=args.attempt_dir.resolve()
        budget=budget_for_attempt(attempt,args.integration_case)
        prepare_attempt(attempt)
        verify_pre_popen(attempt)
        return supervise(attempt,args.integration_case,'One authorized shared cancel/clear/handover App; no retry',budget)
    finally:
        kernel.CloseHandle(lock)


if __name__=='__main__':
    raise SystemExit(main())

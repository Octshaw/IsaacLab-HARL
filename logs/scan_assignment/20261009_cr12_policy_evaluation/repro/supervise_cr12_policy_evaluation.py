"""One authorized policy App. Reuse owned Job/drain, never historical run gates."""
from __future__ import annotations

import argparse
import hashlib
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

ROOT = Path(__file__).resolve().parents[4]
OUTPUT = ROOT / 'logs/scan_assignment/20261009_cr12_policy_evaluation'
ATTEMPT = OUTPUT / 'attempt_01'
HELPER_PATH = ROOT / 'logs/scan_assignment/20261008_cr12_dual_gui_startup/repro/supervise_cr12_dual_gui_startup.py'
PREPARE_PATH = HELPER_PATH.with_name('prepare_private_user_config.py')
ENTRY = 'scripts/environments/run_cr12_policy_evaluation.py'
ENV_PREFIX = Path(r'C:\isaacenvs\isaac45_harl')
SOURCE_CONFIG = ENV_PREFIX / 'Lib/site-packages/omni/data/Kit/Isaac-Sim/4.5/user.config.json'
CONDA = r'D:\miniconda3\Scripts\conda.exe'
USD = ROOT / 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd'
PASS = 'CR12_POLICY_EVALUATION_COMPLETE_LOOP_PASS'
OVERRIDES = {'PYTHONUTF8': '1', 'HEADLESS': '0', 'ENABLE_CAMERAS': '1', 'LIVESTREAM': '0', 'XR': '0'}
EXACT_AUDIO_INFO = re.compile(
    r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[[\d,]+ms\] '
    r'\[Info\] \[carb\.audio\.notify\] audio device notification DEVICE_REMOVED '
    r'\{device = 0x[0-9a-fA-F]+, direction = playback, context = [0-9a-fA-F]+\}')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


base = load_module('_policy_owned_process_helpers', HELPER_PATH)
prepare = load_module('_policy_private_config', PREPARE_PATH)
profile = load_module('_policy_frozen_profile', ROOT / 'scripts/environments/_cr12_policy_profile.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + '\n', encoding='utf-8')


def check_frozen(frozen):
    if (frozen.get('cpu_checks_passed') is not True or frozen.get('path_preflight', {}).get('passed') is not True
            or frozen.get('path_preflight', {}).get('status') != 'NOMINAL_PATH_PREFLIGHT_PASS'
            or frozen.get('path_preflight', {}).get('physics_runtime_performed') is not False
            or frozen.get('profile') != profile.profile_manifest()):
        raise ValueError('CPU/path/profile admission missing')
    if ENTRY not in frozen.get('direct_input_sha256', {}):
        raise ValueError('Missing direct input hashes')
    for name, digest in frozen['direct_input_sha256'].items():
        source = (ROOT / name).resolve(strict=True)
        if not source.is_relative_to(ROOT) or sha(source) != digest:
            raise ValueError('Frozen input changed: ' + name)
    for name, digest in frozen.get('installed_model_source_sha256', {}).items():
        if sha(name) != digest: raise ValueError('Installed model input changed: ' + name)


def prepare_attempt():
    frozen = json.loads((OUTPUT / 'repro/preflight.json').read_text(encoding='utf-8-sig'))
    check_frozen(frozen)
    ATTEMPT.mkdir(exist_ok=False)
    config, _, _ = prepare.prepare(SOURCE_CONFIG, ATTEMPT / 'private_config/user.config.json')
    write_json(ATTEMPT / 'source_private_config_summary.json', config)
    frozen['private_config_sha256'] = sha(ATTEMPT / 'private_config/user.config.json')
    frozen['source_config_before'] = config['source_before']
    write_json(ATTEMPT / 'preflight.json', frozen)
    print('Prepared only; no App/process started', flush=True)


def build_command():
    tokens = ['--/app/userConfigPath=' + (ATTEMPT / 'private_config/user.config.json').as_posix(),
              '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0']
    return [CONDA, 'run', '--no-capture-output', '-p', str(ENV_PREFIX), 'python', '-u', ENTRY,
        '--usd-path', str(USD), '--output-dir', str(ATTEMPT), '--device', 'cuda:0',
        '--external-forces-every-iteration', 'on', '--enable_cameras', '--info',
        '--integration-case', profile.PROFILE_NAME, '--policy-seed', str(profile.FORMAL_SEED),
        '--policy-preflight', str(ATTEMPT / 'preflight.json'), '--gui-startup-diagnostics',
        '--kit_args=' + ' '.join(tokens)]


def split_native_faults(rows):
    excluded, faults = [], []
    for row in rows:
        (excluded if EXACT_AUDIO_INFO.fullmatch(row.get('text', '')) else faults).append(row)
    return excluded, faults


def scan_native_faults(paths):
    """Exclude exact audio INFO before the real-fault example limit is applied.

    Count source-line occurrences, including a line repeated in console and Kit
    logs. Continue scanning after the fault limit so the harmless count remains
    accurate; repeated audio notices cannot consume the real-fault allowance.
    """
    excluded_count, excluded_examples, faults = 0, [], []
    for source in paths:
        source = Path(source)
        if not source.is_file():
            continue
        with source.open('r', encoding='utf-8', errors='replace') as stream:
            for number, line in enumerate(stream, 1):
                if not base.NATIVE_FAULT.search(line):
                    continue
                raw = line.rstrip()
                row = dict(path=str(source), line=number, text=raw[:1500])
                if EXACT_AUDIO_INFO.fullmatch(raw):
                    excluded_count += 1
                    if len(excluded_examples) < 20:
                        excluded_examples.append(row)
                elif len(faults) < 20:
                    faults.append(row)
    return (dict(count=excluded_count, count_basis='matching source-line occurrences; not deduplicated',
                 examples=excluded_examples, example_limit=20), faults)


def validate_policy_trace(trace, entry):
    """Audit saved canonical records; never infer success from a nonempty file."""
    try:
        count = entry['host_summary']['total_transitions']
        if type(count) is not int or not 0 < count <= 420 or len(trace) != 2*count:
            return False
        metrics = entry['policy_metrics']
        if (metrics['complete_transitions'] != count or metrics['attempted_proposal_steps'] != count
                or metrics['stopped_after_terminal'] is not True or metrics['aborted'] is not False
                or metrics['training_buffer_created'] is not False):
            return False
        totals = [dict(valid_decisions=0, multiple_task_decisions=0, no_claim=0,
                       task_proposals=0, forced_rows=0, raw_action_frequencies={str(i): 0 for i in range(5)})
                  for _ in range(2)]
        completed, sources = {}, {}
        original_fields = ('source_identity', 'source_publication', 'raw_action', 'decoded_action',
            'behavior_logprob', 'available_actions', 'dvm', 'active', 'row_kind',
            'policy_proposal_present', 'physical_evidence', 'actor_input_digest',
            'actor_input_on_policy_rows', 'execution_before', 'resolution_interpretations',
            'requested_task_by_robot', 'selected_env_ids', 'critic_input', 'fresh_critic_value_interface_only')
        previous = None
        for index in range(count):
            start, end = trace[2*index:2*index+2]
            if (start['event'] != 'proposal_start' or end['event'] != 'transition_complete'
                    or start['trace_index'] != index or end['trace_index'] != index
                    or start['status'] != 'proposal_captured' or end['status'] != 'completed_transition'
                    or any(start[key] != end[key] for key in original_fields)):
                return False
            pub, identity = start['source_publication'], start['source_identity']
            if (identity['episode_generations'] != pub['episode_generation']
                    or identity['transition_generations'] != pub['transition_generation']
                    or not identity['publication_identity'] or not identity['open_window_identity']
                    or (previous is not None and previous != pub)):
                return False
            sources[pub['store_version']] = (index, start, end)
            previous = end['current_publication']
            if (start['execution_before']['completed_physics_steps'] != index*12
                    or end['execution_after']['completed_physics_steps'] != (index+1)*12
                    or end['execution_after']['partial_block_ticks'] != 0
                    or len(start['critic_input']) != 1 or len(start['critic_input'][0]) != 143
                    or start['active'] != [[[1.], [1.]]]):
                return False
            for key in ('raw_action', 'decoded_action', 'behavior_logprob', 'available_actions', 'dvm',
                        'policy_proposal_present'):
                if len(start[key]) != 1 or len(start[key][0]) != 2:
                    return False
            observed = {r['robot_id']: r['observation'] for r in start['actor_input_on_policy_rows']}
            for robot in (0, 1):
                raw, decoded = start['raw_action'][0][robot], start['decoded_action'][0][robot]
                mask, dvm = start['available_actions'][0][robot], start['dvm'][0][robot]
                logprob = start['behavior_logprob'][0][robot]
                if (type(raw) is not int or raw not in range(5) or decoded != (-1 if raw == 4 else raw)
                        or len(mask) != 5 or any(type(v) is not bool for v in mask) or not mask[raw]
                        or len(dvm) != 1 or type(dvm[0]) is not bool or len(logprob) != 1
                        or not math.isfinite(logprob[0]) or start['policy_proposal_present'][0][robot] != dvm):
                    return False
                tally = totals[robot]
                if dvm[0]:
                    if robot not in observed or len(observed[robot]) != 145:
                        return False
                    tally['valid_decisions'] += 1
                    tally['multiple_task_decisions'] += int(sum(mask[:4]) >= 2)
                    tally['no_claim' if raw == 4 else 'task_proposals'] += 1
                    tally['raw_action_frequencies'][str(raw)] += 1
                else:
                    if robot in observed or logprob[0] != 0.:
                        return False
                    tally['forced_rows'] += 1
                effective = end['effective_assignment'][0][robot]
                owners = end['post_claim_publication']['ownership'][0]
                owned = [task for task, owner in enumerate(owners) if owner == robot]
                if owned != ([] if effective == -1 else [effective]):
                    return False
            facts = end['execution_after']['last_authority_result']
            if (facts['episode_generation'] != pub['episode_generation']
                    or facts['transition_generation'] != [pub['transition_generation'][0]+1]
                    or any(facts['released_tasks'][0]) or any(any(v) for v in facts['new_failed_pairs'][0])):
                return False
            for task, done in enumerate(facts['completed_tasks'][0]):
                signals = facts['completion_signals'][0]
                if bool(done) != any(signals[r][task] for r in (0, 1)):
                    return False
                if done:
                    robot = task//2
                    if task in completed or not signals[robot][task] or signals[1-robot][task]:
                        return False
                    completed[task] = facts
            if index == count-1:
                if (end.get('terminal_ack_completed') is not True or len(end['terminal_history']) != 1
                        or end['terminal_history'][0]['completion_count'] != [2, 2]
                        or end['terminal_history'][0]['sidecar_critic_dimension'] != 143):
                    return False
            elif end.get('terminal_history') or end.get('terminal_ack_completed'):
                return False
        if (set(completed) != set(range(4)) or totals != metrics['by_robot']
                or any(t['multiple_task_decisions'] < 1 for t in totals)):
            return False
        claims, deliveries, requests = entry['authority_claims'], entry['authority_deliveries'], entry['requests']
        if any(len(rows) != 4 for rows in (claims, deliveries, requests)):
            return False
        for claim in claims:
            task, robot = claim['task_id'], claim['robot_id']
            index, start, end = sources[claim['source_store_version']]
            if (robot != task//2 or start['raw_action'][0][robot] != task
                    or start['dvm'][0][robot] != [True] or claim['global_start_step'] != index*12
                    or claim['committed_store_version'] != end['post_claim_publication']['store_version']):
                return False
            receipt = [r for r in deliveries if r['robot_id'] == robot and r['task_id'] == task]
            request = [r for r in requests if r['robot_id'] == robot and r['task_id'] == task]
            if len(receipt) != 1 or len(request) != 1:
                return False
            receipt, request = receipt[0], request[0]
            if any(receipt[key] != claim[key] for key in ('claim_token', 'goal_id', 'capture_id', 'attempt_id',
                    'episode_generation', 'source_store_version', 'committed_store_version')):
                return False
            facts = completed[task]
            if (any(receipt[key] != facts[key][0] for key in
                    ('facts_consume_token', 'authority_receipt_id', 'transition_generation'))
                    or receipt['outcome'] != 'completed' or receipt['acquired'] is not True
                    or request['authority_receipt'] != receipt or request['retired_after_receipt'] is not True):
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return False


def completion_checks(entry, result, attempt):
    """Policy predicates have no fixed order/stagger/old inventory dependency."""
    checks = {'business': False, 'authority_terminal': False, 'capture_off_custody': False,
              'budget_and_single_episode': False, 'setup': False, 'policy_trace': False,
              'safety_and_resources': False, 'configuration': False, 'natural_exit': False}
    try:
        host = entry['host_summary']; history = entry['terminal_history'][0]
        rows = entry['requests']; deliveries = entry['authority_deliveries']; claims = entry['authority_claims']
        checks['business'] = bool(entry['classification'] == PASS and entry['case_work_pass'] is True
            and entry['business_execution_pass'] is True and entry['work_completed'] is True
            and entry['failures'] == [] and entry['secondary_failures'] == [])
        checks['authority_terminal'] = bool(len(entry['terminal_history']) == 1
            and history['completion_count'] == [2, 2] and history['coverage_after_transition'] == [True]*4
            and history['terminated'] is True and history['truncated'] is False
            and history['sidecar_critic_dimension'] == history['sidecar_audit_dimension'] == 143
            and len(entry['terminal_audit_projection']) == 143
            and entry['terminal_transport'] == {'historical_rows': 1, 'pending_slots_after_facade': 0, 'ack_completed': True}
            and len(rows) == len(deliveries) == len(claims) == 4
            and sorted(row['task_id'] for row in rows) == list(range(4))
            and all(r['robot_id'] == r['task_id']//2 and r['outcome'] == 'completed' for r in deliveries))
        checks['capture_off_custody'] = bool(all(base.request_complete(row,
            base.request_directory(attempt, row), cancelled=False) for row in rows)
            and entry['custody_after_rebuild']['count'] == 4
            and entry['custody_after_rebuild']['all_readonly'] is True and entry['artifact_delivery_pass'] is True)
        checks['budget_and_single_episode'] = bool(host['total_transitions'] <= 420
            and entry['completed_physics_steps'] == 12*host['total_transitions'] <= 5040
            and host['partial_block_ticks'] == 0 and host['setup_ticks'] == 0
            and host['request_count'] == host['bind_count'] == host['delivered_count'] == 4
            and len(host['rebuilds']) == 2 and host['rebuilds'][1]['physics_unchanged'] is True
            and host['proxy_env_constructed'] is False and host['terminal_finished'] is True)
        checks['setup'] = base.setup_stage_pass(entry)
        trace = [json.loads(line) for line in (attempt / 'policy_execution_trace.jsonl').read_text(encoding='utf-8').splitlines()]
        # Detailed row/lineage checks are bound to the bridge's canonical records.
        checks['policy_trace'] = bool(validate_policy_trace(trace, entry) and entry['interface_contract_result'] == 'PASS'
            and entry['policy_profile'] == profile.profile_manifest()
            and entry['policy_model']['seed'] == profile.FORMAL_SEED
            and entry['policy_quality'] == 'NOT_EVALUATED_FRESH_NETWORK')
        robots = entry['instance_setup']
        checks['safety_and_resources'] = bool(entry['asset_protection']['pass'] is True
            and entry['camera_resources_released'] is True and entry['resource_release_before_stop'] is True
            and entry['device_identity_unchanged'] is True and entry['simulation_stop_returned'] is True
            and all(release['complete'] is True and release['errors'] == [] for release in entry['camera_releases'].values())
            and len(robots) == 2 and all(r['failures'] == [] and r['secondary_failures'] == []
                and r['native_parameters_unchanged'] is True and r['physical_summary']['all_guards_passed'] is True
                and set(r['physical_summary']['guard_pass_counts']) == set(base.GUARDS)
                and all(n == entry['completed_physics_steps'] for n in r['physical_summary']['guard_pass_counts'].values())
                for r in robots)
            and not result['native_fault_evidence'])
        app = entry['app']; console = result['console_evidence']
        expected = {'--/app/vulkan=false', '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0',
                    '--/app/userConfigPath=' + (attempt/'private_config/user.config.json').as_posix()}
        checks['configuration'] = bool(result['source_config_unchanged'] and result['input_code_unchanged']
            and app['device'] == 'cuda:0' and app['headless'] is False and app['enable_cameras'] is True
            and app['vulkan_setting'] is False and result['kit_log']['actual_graphics_api'] == 'D3D12'
            and all((console.get('final_kit_argv') or []).count(token) == 1
                and sum(arg.startswith(token.split('=')[0]+'=') for arg in console['final_kit_argv']) == 1
                for token in expected)
            and len(console['loaded_user_configs']) == 1
            and Path(console['loaded_user_configs'][0]).resolve() == (attempt/'private_config/user.config.json').resolve()
            and entry['gui_startup_diagnostics']['after_app']['frozen_startup_checks_passed'] is True)
        checks['natural_exit'] = result['process_exit_pass']
    except (OSError, KeyError, ValueError, TypeError, IndexError) as exc:
        checks['predicate_error'] = repr(exc)
    return checks


def supervise():
    # Refuse reuse before desktop/process interaction, even for a failed launch.
    if (OUTPUT/'app_budget_consumed.json').exists():
        raise FileExistsError('The single policy App allowance was already consumed')
    for filename in ('command.json', 'result.json', 'console.log', 'supervisor_result.json'):
        if (ATTEMPT/filename).exists(): raise FileExistsError(ATTEMPT/filename)
    frozen = json.loads((ATTEMPT/'preflight.json').read_text(encoding='utf-8-sig'))
    check_frozen(frozen)
    source, _ = prepare.snapshot(SOURCE_CONFIG)
    if source != frozen['source_config_before'] or sha(ATTEMPT/'private_config/user.config.json') != frozen['private_config_sha256']:
        raise ValueError('Source/private config changed since preparation')
    if not base.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop; no App launched and no headless fallback')
    for filename in ('command.json', 'result.json', 'console.log', 'supervisor_result.json'):
        if (ATTEMPT/filename).exists(): raise FileExistsError(ATTEMPT/filename)
    # Fresh task token consumes the sole authorization before process launch;
    # constructor failure/zero physics never grants a retry.
    with (OUTPUT/'app_budget_consumed.json').open('x', encoding='utf-8') as stream:
        json.dump({'maximum_apps': 1, 'reserved_apps': 1, 'at': base.now(), 'attempt': str(ATTEMPT)}, stream)
    command = build_command(); child_env = os.environ.copy(); child_env.update(OVERRIDES)
    record = dict(recorded_at=base.now(), cwd=str(ROOT), argv=command,
        windows_command_line=subprocess.list2cmdline(command), app_limit_seconds=180., total_limit_seconds=900.,
        child_environment_overrides=OVERRIDES, maximum_apps=1)
    write_json(ATTEMPT/'command.json', record)
    result = {**record, 'conda_pid': None, 'target_pid': None, 'conda_exit_code': None, 'target_exit_code': None,
        'timed_out': False, 'termination_requested': False, 'job_assigned': False, 'process_resumed': False,
        'all_owned_processes_exited': False, 'console_drain_complete': False, 'supervisor_errors': [],
        'stage_names': [], 'stage_events': [], 'app_ready_event': None, 'app_attempts_consumed': 1}
    job = process = reader = target = None; events = queue.Queue(); seen = set()
    started = time.monotonic(); started_epoch = time.time(); app_started = None; app_ready = False
    result['started_at'] = base.now()

    def consume():
        nonlocal target, app_started, app_ready
        while True:
            try: kind, item, received, stamp = events.get_nowait()
            except queue.Empty: return
            if kind == 'eof': result['console_drain_complete'] = True
            elif kind == 'error': result['supervisor_errors'].append(item)
            else:
                stage = item['stage']; result['stage_names'].append(stage)
                result['stage_events'].append({'stage': stage, 'elapsed_seconds': stamp-started, 'pid': item.get('pid')})
                if target is None:
                    target = job.open_owned_process(item['pid']); result['target_pid'] = item['pid']; seen.add(item['pid'])
                if item.get('pid') != result['target_pid']: raise RuntimeError('Foreign runtime event')
                if stage == 'app_constructor_begin':
                    if app_started is not None: raise RuntimeError('Second App creation')
                    app_started = stamp
                elif stage == 'app_ready':
                    if app_started is None: raise RuntimeError('Ready without App begin')
                    app_ready = True; result['app_ready_event'] = item
                    result['app_creation_seconds'] = stamp-app_started
                    if stamp-app_started > 180: result.update(timed_out=True, timeout_phase='app_creation')
                if stage in ('app_constructor_begin','app_ready','policy_models_ready','policy_episode_completed','work_failed','app_close_begin'):
                    print('[POLICY_SUPERVISOR] '+stage+f' elapsed={stamp-started:.3f}s', flush=True)
    try:
        job = base.WindowsJob()
        process = subprocess.Popen(command, cwd=ROOT, env=child_env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, creationflags=0x00000004)
        result['conda_pid'] = process.pid; job.assign(process); result['job_assigned'] = True; seen.add(process.pid)
        reader = threading.Thread(target=base.drain_output, args=(process.stdout, ATTEMPT/'console.log', events), daemon=True)
        reader.start(); job.resume(process); result['process_resumed'] = True
        while True:
            consume(); active = job.pids(); seen.update(active)
            if time.monotonic()-started >= 890: result.update(timed_out=True, timeout_phase='total_reserved_cleanup')
            if app_started is not None and not app_ready and time.monotonic()-app_started >= 180:
                result.update(timed_out=True, timeout_phase='app_creation')
            if result['timed_out'] or result['supervisor_errors'] or (process.poll() is not None and not active): break
            time.sleep(.1)
    except BaseException as exc:
        result['supervisor_errors'].append(repr(exc)); result['supervisor_traceback'] = traceback.format_exc()
    finally:
        try:
            if process is not None:
                if result['job_assigned']:
                    if job.pids(): result['termination_requested'] = True; job.terminate()
                    while job.pids() and time.monotonic()-started < 898: time.sleep(.05)
                    result['remaining_owned_pids'] = job.pids()
                    result['all_owned_processes_exited'] = not result['remaining_owned_pids']
                else:
                    if process.poll() is None: result['termination_requested'] = True; process.terminate()
                    process.wait(timeout=2); result['all_owned_processes_exited'] = True
                result['conda_exit_code'] = process.poll()
            else: result['all_owned_processes_exited'] = True
            if reader is not None: reader.join(timeout=1); consume()
            if target is not None: result['target_exit_code'] = job.exit_code(target)
        except BaseException as exc: result['supervisor_errors'].append('cleanup: '+repr(exc))
        finally:
            if target is not None: job.kernel.CloseHandle(target)
            if job is not None: job.close()
    result.update(ended_at=base.now(), elapsed_seconds=time.monotonic()-started, seen_owned_pids=sorted(seen))
    if result['elapsed_seconds'] > 900: result.update(timed_out=True, timeout_phase='total_including_cleanup')
    result['process_exit_pass'] = bool(result['conda_exit_code'] == result['target_exit_code'] == 0
        and result['all_owned_processes_exited'] and result['console_drain_complete']
        and not result['timed_out'] and not result['termination_requested'] and not result['supervisor_errors']
        and {'process_started','app_constructor_begin','app_ready','app_close_begin'} <= set(result['stage_names']))
    try:
        result['console_evidence'] = base.console_evidence(ATTEMPT)
        result['kit_log'] = base.copy_same_run_kit_log(result, ATTEMPT, started_epoch)
        paths = [ATTEMPT/'console.log']
        if result['kit_log'].get('destination'): paths.append(Path(result['kit_log']['destination']))
        result['excluded_audio_notifications'], result['native_fault_evidence'] = scan_native_faults(paths)
        after, _ = prepare.snapshot(SOURCE_CONFIG)
        result['source_config_unchanged'] = after == frozen['source_config_before']
        result['input_code_unchanged'] = (all(sha(ROOT/name) == digest for name,digest in frozen['direct_input_sha256'].items())
            and all(sha(name) == digest for name,digest in frozen.get('installed_model_source_sha256', {}).items()))
        entry, result['entry_read_error'] = base.read_entry_result(ATTEMPT)
        result['completion_checks'] = completion_checks(entry or {}, result, ATTEMPT)
        result['integration_runtime_pass'] = bool(result['completion_checks'] and
            all(value is True for value in result['completion_checks'].values()))
    except BaseException as exc:
        result['supervisor_errors'].append('final evidence: '+repr(exc)); result['integration_runtime_pass'] = False
    result['classification'] = PASS if result['integration_runtime_pass'] else 'CR12_POLICY_EVALUATION_FAIL'
    write_json(ATTEMPT/'supervisor_result.json', result)
    print(json.dumps({k:result.get(k) for k in ('classification','process_exit_pass','elapsed_seconds','completion_checks')}), flush=True)
    return 0 if result['integration_runtime_pass'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.prepare == args.run: parser.error('Select exactly one of --prepare or --run')
    if args.prepare: prepare_attempt()
    else: raise SystemExit(supervise())

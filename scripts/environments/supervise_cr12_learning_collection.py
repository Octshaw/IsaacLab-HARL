"""Two-App L2 budget; isolated attempts, real canonical collection, natural owned-tree exit."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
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

ROOT = Path(__file__).resolve().parents[2]
TASK = 'cr12_learning_l2'
OUTPUT = ROOT / 'logs/scan_assignment/20261010_cr12_learning_l2'
OLD_PATH = ROOT / 'logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py'
RECOVERY_PATH = ROOT / 'scripts/environments/_cr12_policy_startup_recovery.py'
SELF_PATH = Path(__file__).resolve()
MAX_APPS = 2
MUTEX_NAME = r'Local\IsaacLabHARL_CR12_20261010_LearningL2'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


policy = load_module('_policy_runtime_validation_previous_predicates', OLD_PATH)
base, prepare = policy.base, policy.prepare
profile = load_module('_cr12_l2_frozen_profile', ROOT / 'scripts/environments/_cr12_learning_l2_profile.py')
ENV_PREFIX, SOURCE_CONFIG = policy.ENV_PREFIX, policy.SOURCE_CONFIG
CONDA, USD, OVERRIDES = policy.CONDA, policy.USD, policy.OVERRIDES
ENTRY, PASS = 'scripts/environments/run_cr12_learning_collection.py', profile.PASS
sha, write_json = policy.sha, policy.write_json
scan_native_faults = policy.scan_native_faults


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Non-finite JSON: ' + value)
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                      object_pairs_hook=pairs, parse_constant=invalid)


def exclusive_json(path, value):
    """Never replace a reservation, process-creation fact, or immutable input."""
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def attempt_path(index):
    if type(index) is not int or not 1 <= index <= MAX_APPS:
        raise ValueError('Only attempt 1 or 2 in this fixed task is authorized')
    attempt = OUTPUT / f'attempt_{index:02d}'
    if attempt.resolve().parent != OUTPUT.resolve():
        raise ValueError('Attempt must remain inside the fixed task root')
    return attempt


@contextmanager
def runtime_lock():
    """Fixed named mutex survives path/script copying as one task-wide lock."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, MUTEX_NAME)
    error = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(error)
    if error == 183:
        kernel.CloseHandle(handle)
        raise RuntimeError('Another supervisor owns this task runtime slot')
    try:
        yield
    finally:
        kernel.CloseHandle(handle)


def budget_file(index, event):
    attempt_path(index)
    if event not in ('reserved', 'process_created', 'no_process_created'):
        raise ValueError('Unknown budget event')
    return OUTPUT / 'app_budget' / f'attempt_{index:02d}_{event}.json'


def budget_status():
    rows = []
    for index in range(1, MAX_APPS + 1):
        reservation = budget_file(index, 'reserved')
        created, absent = (budget_file(index, kind) for kind in ('process_created', 'no_process_created'))
        if not reservation.exists():
            if created.exists() or absent.exists():
                raise ValueError('Process fact lacks its task reservation')
            continue
        row = read_json(reservation)
        if (row.get('task') != TASK or type(row.get('attempt_index')) is not int
                or row['attempt_index'] != index or type(row.get('maximum_apps')) is not int
                or row['maximum_apps'] != MAX_APPS
                or Path(row.get('attempt', '')).resolve() != attempt_path(index).resolve()
                or not re.fullmatch(r'[0-9a-f]{64}', row.get('preflight_sha256', ''))):
            raise ValueError('Invalid task budget reservation')
        if created.exists() and absent.exists():
            raise ValueError('Conflicting process-creation facts')
        state = 'UNKNOWN'
        for path, expected in ((created, True), (absent, False)):
            if path.exists():
                fact = read_json(path)
                if (fact.get('task') != TASK or fact.get('attempt_index') != index
                        or fact.get('reservation_sha256') != sha(reservation)
                        or fact.get('process_created') is not expected
                        or expected and (type(fact.get('conda_pid')) is not int or fact['conda_pid'] <= 0)):
                    raise ValueError('Invalid process-creation fact')
                state = 'CREATED' if expected else 'NOT_CREATED'
        rows.append({'attempt_index': index, 'creation_state': state})
    if [row['attempt_index'] for row in rows] != list(range(1, len(rows) + 1)):
        raise ValueError('Non-contiguous task budget reservations')
    return {'task': TASK, 'maximum_apps': MAX_APPS, 'reserved_attempts': len(rows),
            'actual_processes_created': sum(row['creation_state'] == 'CREATED' for row in rows),
            'unknown_creation_attempts': sum(row['creation_state'] == 'UNKNOWN' for row in rows),
            'attempts': rows}


def record_process_creation(index, *, pid=None, error=None):
    created = pid is not None
    if created and (type(pid) is not int or pid <= 0):
        raise ValueError('Created process requires an actual positive PID')
    if not created and not isinstance(error, str):
        raise ValueError('No-process fact requires the Popen failure')
    reservation = budget_file(index, 'reserved')
    opposite = budget_file(index, 'no_process_created' if created else 'process_created')
    if opposite.exists():
        raise ValueError('Conflicting process-creation fact')
    exclusive_json(budget_file(index, 'process_created' if created else 'no_process_created'),
        dict(task=TASK, attempt_index=index, process_created=created, conda_pid=pid,
             popen_error=error, reservation_sha256=sha(reservation), recorded_at=base.now()))


def check_frozen(frozen, index):
    from run_cr12_learning_collection import validate_frozen_inputs
    validate_frozen_inputs(frozen, ROOT)
    if (frozen.get('task') != TASK or type(frozen.get('attempt_index')) is not int
            or frozen['attempt_index'] != index):
        raise ValueError('Frozen task/attempt identity differs')
    required = {SELF_PATH.relative_to(ROOT).as_posix(), RECOVERY_PATH.relative_to(ROOT).as_posix(),
                OLD_PATH.relative_to(ROOT).as_posix(), policy.HELPER_PATH.relative_to(ROOT).as_posix(),
                policy.PREPARE_PATH.relative_to(ROOT).as_posix(),
                'scripts/environments/_cr12_learning_l2_profile.py'}
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing runtime supervisor/recovery/predicate input hashes')
    recovery = load_module('_policy_runtime_validation_recovery', RECOVERY_PATH)
    recovery.validate_manifest(frozen.get('startup_recovery'))
    reason = frozen.get('retry_reason')
    allowed = {'initial_collection'} if index == 1 else {'local_engineering_fix'}
    if (not isinstance(reason, dict) or reason.get('kind') not in allowed
            or type(reason.get('previous_attempt')) is not int or reason['previous_attempt'] != index - 1
            or not isinstance(reason.get('summary'), str) or not reason['summary'].strip()
            or not isinstance(reason.get('evidence_sha256'), dict) or not reason['evidence_sha256']):
        raise ValueError('A concrete frozen startup/retry reason is required')
    for name, digest in reason['evidence_sha256'].items():
        evidence = (ROOT / name).resolve(strict=True)
        if not evidence.is_relative_to(ROOT) or sha(evidence) != digest:
            raise ValueError('Retry evidence identity changed: ' + name)


def retry_admission(index, frozen):
    """No automatic retries, sample selection, live-tree reuse, or post-PASS runs."""
    status = budget_status()
    if status['reserved_attempts'] >= MAX_APPS:
        raise RuntimeError('Both task attempt slots have been used')
    if status['unknown_creation_attempts']:
        raise RuntimeError('Unresolved process creation; refuse another App')
    if status['reserved_attempts'] != index - 1:
        raise RuntimeError('Attempt must follow the task-wide budget sequence')
    for previous in range(1, index):
        folder = attempt_path(previous)
        result = read_json(folder / 'supervisor_result.json')
        if result.get('integration_runtime_pass') is True or result.get('classification') == PASS:
            raise RuntimeError('Complete policy loop already passed; task must stop')
        if (result.get('all_owned_processes_exited') is not True
                or result.get('remaining_owned_pids') != []):
            raise RuntimeError('Previous owned process tree is not confirmed closed')
        entry = read_json(folder / 'result.json') if (folder / 'result.json').exists() else {}
        if entry.get('learning_stop_reason') in ('EXECUTION_BUDGET_ADMISSION_ABORT', 'UNSAFE_DEADLINE_ABORT'):
            raise RuntimeError('Real execution budget/deadline outcome cannot be retried')
        failures = entry.get('failures', []) + entry.get('secondary_failures', [])
        # An explicit original DriveCheckError is a guard/contract outcome. Only
        # a demonstrable ordinary Python wiring error is eligible after App ready.
        if any(row.get('type') == 'DriveCheckError' for row in failures):
            raise RuntimeError('Original guard/authority/data condition failed; do not retry it')
        if 'app_ready' in result.get('stage_names', []):
            permitted_errors = {'TypeError', 'ValueError', 'KeyError', 'AttributeError',
                                'ImportError', 'ModuleNotFoundError', 'NameError', 'UnboundLocalError',
                                'FileNotFoundError', 'PermissionError', 'UnicodeEncodeError'}
            # A read-only candidate mismatch occurs before Host construction;
            # it is not a physical safety or policy-outcome retry.
            if (entry.get('policy_startup_recovery', {}).get('passed') is False
                    and not entry.get('learning_collection') and not entry.get('host_summary')
                    and entry.get('completed_physics_steps') == 0):
                permitted_errors.add('RuntimeError')
            evidenced_constructor = evidenced_valuenorm_constructor_failure(entry, result, folder, frozen)
            if (not failures or any(row.get('type') not in permitted_errors for row in failures)) and not evidenced_constructor:
                raise RuntimeError('Business/native outcome lacks a proven local engineering error')
            if frozen['retry_reason']['kind'] != 'local_engineering_fix':
                raise RuntimeError('Post-App ordinary software error requires a local engineering fix')
    if index > 1:
        previous_frozen = read_json(attempt_path(index - 1) / 'preflight.json')
        old = previous_frozen['retry_reason']
        new = frozen['retry_reason']
        if new['summary'] == old['summary'] and new['evidence_sha256'] == old['evidence_sha256']:
            raise RuntimeError('Repeat has no new local evidence or diagnostic purpose')
        changed = {path for path, digest in frozen['direct_input_sha256'].items()
                   if previous_frozen['direct_input_sha256'].get(path) != digest}
        claimed = new.get('changed_input_paths')
        if (new.get('cpu_checks_passed') is not True or not isinstance(claimed, list) or not claimed
                or any(path not in changed for path in claimed)):
            raise RuntimeError('Second App requires a concrete changed input and passing local-fix CPU proof')
    return status


def evidenced_valuenorm_constructor_failure(entry, result, folder, frozen):
    """One evidenced device-copy registry defect, before reset or any sample.

    This exception does not admit other learning-contract or physical outcomes.
    The old failed attempt and its empty trace remain immutable evidence.
    """
    try:
        failures = entry['failures']
        secondary = entry['secondary_failures']
        if (len(failures) != 1 or failures[0]['type'] != 'Cr12LearningContractError'
                or failures[0]['message'] != 'live_valuenorm: ValueNorm statistics must have the expected finite dtype/device/shape'
                or failures[0]['category'] != 'runtime_exception'
                or type(entry['completed_physics_steps']) is not int or entry['completed_physics_steps'] != 0
                or entry['controlled_step_attempted'] is not False or entry['work_completed'] is not False
                or entry['learning_stop_reason'] != 'LEARNING_COLLECTION_ABORT'
                or entry['policy_startup_recovery']['passed'] is not True
                or any(key in entry for key in ('host_summary', 'learning_collection', 'learning_failure',
                    'instance_setup', 'initialization', 'common_camera_publication'))
                or any(entry.get(key, []) != [] for key in ('requests', 'authority_claims', 'authority_deliveries',
                                                           'acknowledged_receipts_on_failure'))
                or len(secondary) > 1 or any(row != {'phase': 'learning_failure_diagnostics',
                    'type': 'KeyError', 'message': '0'} for row in secondary)
                or result['process_exit_pass'] is not True or not natural_exit_pass(result)
                or result['native_fault_evidence'] != [] or result['input_code_unchanged'] is not True
                or result['source_config_unchanged'] is not True
                or not (folder/'learning_execution_trace.jsonl').is_file()
                or (folder/'learning_execution_trace.jsonl').stat().st_size != 0):
            return False
        reason = frozen['retry_reason']
        if reason['kind'] != 'local_engineering_fix' or reason['cpu_checks_passed'] is not True:
            return False
        fix_path, cpu_path = OUTPUT/'repro/engineering_fix_01.json', OUTPUT/'repro/cpu_admission_after_fix.json'
        for path in (fix_path, cpu_path, folder/'result.json', folder/'supervisor_result.json'):
            if reason['evidence_sha256'].get(path.relative_to(ROOT).as_posix()) != sha(path):
                return False
        fix, cpu = read_json(fix_path), read_json(cpu_path)
        backend = 'scripts/environments/_cr12_event_learning_backend.py'
        previous_frozen = read_json(folder/'preflight.json')
        installed = fix['installed_source']
        return bool(fix['kind'] == 'local_engineering_fix'
            and fix['observed_failure'] == 'ValueNorm device-changing Parameter.to loses registration'
            and fix['app_1_failure_sha256'] == sha(folder/'result.json')
            and fix['app_1_supervisor_sha256'] == sha(folder/'supervisor_result.json')
            and fix['strict_validator_unchanged'] is True and fix['statistics_or_math_changed'] is False
            and type(fix['physical_steps_in_failed_attempt']) is int and fix['physical_steps_in_failed_attempt'] == 0
            and fix['formal_seed'] == profile.FORMAL_SEED and fix['cpu_summary_sha256'] == sha(cpu_path)
            and cpu['passed'] is True and cpu['app_launches_during_cpu'] == 0 and cpu['cuda_used'] is False
            and cpu['source_sha256'][backend] == frozen['direct_input_sha256'][backend] == sha(ROOT/backend)
            and previous_frozen['direct_input_sha256'][backend] != frozen['direct_input_sha256'][backend]
            and backend in reason['changed_input_paths']
            and str(installed).replace('\\', '/').endswith('/valuenorm.py')
            and previous_frozen['installed_model_source_sha256'][installed]
                == frozen['installed_model_source_sha256'][installed] == sha(installed))
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return False


def reserve_attempt(index, frozen):
    before = retry_admission(index, frozen)
    directory = OUTPUT / 'app_budget'
    directory.mkdir(exist_ok=True)
    exclusive_json(budget_file(index, 'reserved'), dict(task=TASK, maximum_apps=MAX_APPS,
        attempt_index=index, attempt=str(attempt_path(index)),
        preflight_sha256=sha(attempt_path(index) / 'preflight.json'), reserved_at=base.now()))
    return before


def verify_prepared(index):
    attempt = attempt_path(index)
    for name in ('command.json', 'result.json', 'console.log', 'supervisor_result.json'):
        if (attempt / name).exists():
            raise FileExistsError('Attempt already has runtime output: ' + name)
    frozen = read_json(attempt / 'preflight.json')
    check_frozen(frozen, index)
    retry_admission(index, frozen)
    summary = read_json(attempt / 'source_private_config_summary.json')
    private = attempt / 'private_config/user.config.json'
    if private.resolve().parent != (attempt / 'private_config').resolve():
        raise ValueError('Private config escapes its attempt')
    source_now, source_tree = prepare.snapshot(SOURCE_CONFIG)
    _, private_tree = prepare.snapshot(private)
    if (source_now != frozen['source_config_before'] or sha(private) != frozen['private_config_sha256']
            or sha(attempt / 'source_private_config_summary.json') != frozen['config_summary_sha256']
            or summary.get('source_unchanged') is not True or summary.get('all_other_values_equal') is not True
            or summary.get('bytecopy_sha256_matched') is not True
            or prepare.validate_allowed_changes(source_tree, private_tree) != summary.get('diff')):
        raise ValueError('Prepared source/private config identity or permitted differences changed')
    return frozen


def prepare_attempt(index):
    with runtime_lock():
        attempt = attempt_path(index)
        frozen = read_json(OUTPUT / f'repro/attempt_{index:02d}_preflight.json')
        check_frozen(frozen, index)
        retry_admission(index, frozen)
        attempt.mkdir(exist_ok=False)
        config, _, _ = prepare.prepare(SOURCE_CONFIG, attempt / 'private_config/user.config.json')
        exclusive_json(attempt / 'source_private_config_summary.json', config)
        frozen.update(private_config_sha256=sha(attempt / 'private_config/user.config.json'),
            source_config_before=config['source_before'],
            config_summary_sha256=sha(attempt / 'source_private_config_summary.json'))
        exclusive_json(attempt / 'preflight.json', frozen)
        verify_prepared(index)
        print('Prepared immutable attempt inputs; no process/App created', flush=True)


def build_command(attempt, frozen):
    recovery = load_module('_policy_runtime_validation_command_recovery', RECOVERY_PATH)
    recovery.validate_manifest(frozen['startup_recovery'])
    tokens = ['--/app/userConfigPath=' + (attempt / 'private_config/user.config.json').as_posix(),
              '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0',
              *frozen['startup_recovery']['kit_tokens']]
    return [CONDA, 'run', '--no-capture-output', '-p', str(ENV_PREFIX), 'python', '-u', ENTRY,
        '--usd-path', str(USD), '--output-dir', str(attempt), '--device', 'cuda:0',
        '--external-forces-every-iteration', 'on', '--enable_cameras', '--info',
        '--integration-case', profile.PROFILE_NAME, '--policy-seed', str(profile.FORMAL_SEED),
        '--policy-preflight', str(attempt / 'preflight.json'), '--gui-startup-diagnostics',
        '--kit_args=' + ' '.join(tokens)]


def natural_exit_pass(result):
    return bool(result.get('conda_exit_code') == result.get('target_exit_code') == 0
        and result.get('all_owned_processes_exited') is True and result.get('remaining_owned_pids') == []
        and result.get('console_drain_complete') is True and result.get('timed_out') is False
        and result.get('termination_requested') is False and result.get('supervisor_errors') == []
        and {'process_started', 'app_constructor_begin', 'app_ready', 'app_close_begin'}
            <= set(result.get('stage_names', [])))


def startup_recovery_pass(entry, result):
    """Same successful native-window candidate; no settings are changed here."""
    passed = False
    try:
        recovery = load_module('_policy_runtime_validation_result_recovery', RECOVERY_PATH)
        expected = recovery.recovery_manifest()
        recovery.validate_manifest(result['startup_recovery'])
        row = entry['policy_startup_recovery']
        tokens = result['console_evidence']['final_kit_argv']
        passed = bool(row['passed'] is True and row['read_only'] is True
            and row['candidate'] == expected['candidate']
            and row['native_size'] == expected['expected_native_size']
            and row['native_maximized'] is False
            and json.dumps(row['composed_settings'], sort_keys=True, allow_nan=False)
                == json.dumps(expected['expected_settings'], sort_keys=True, allow_nan=False)
            and set(row['checks']) == set(expected['expected_settings']) | {'native_size_1440x900', 'native_not_maximized'}
            and all(value is True for value in row['checks'].values())
            and all(tokens.count(token) == 1
                and sum(value.startswith(token.split('=', 1)[0]+'=') for value in tokens) == 1
                for token in expected['kit_tokens'])
            and 'policy_startup_recovery_verified' in result['stage_names'])
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        pass
    return passed


def supervise(index):
    with runtime_lock():
        return _supervise_locked(index)


def request_directory(attempt, row):
    generation = row['episode_generation']
    if type(generation) is not int or generation < 0:
        raise ValueError('Artifact directory needs its actual episode generation')
    return (attempt / f'episode_{generation:03d}' / f"robot_{row['robot_id']}"
            / f"task_{row['task_id']}" / f"claim_{row['claim_token']}")


def validate_learning_trace(trace, entry):
    """Offline audit of diagnostic projections; it does not rehydrate a rollout."""
    try:
        collection = entry['learning_collection']
        stats, length = collection['collection_stats'], collection['collection_stats']['effective_length']
        if (type(length) is not int or not 0 < length <= 840 or len(trace) != 2*length+2
                or trace[0]['event'] != 'learning_initialized'
                or trace[-1]['event'] != 'exact_prefix_sealed_readonly_preflight'
                or trace[0]['models'] != collection['models'] or trace[-1]['result'] != collection
                or any(len(entry[key]) != 8 for key in ('authority_claims', 'authority_deliveries', 'requests'))):
            return False
        previous, domain, physics_end = trace[0]['initial_identity'], None, None
        sources, completed, histories = {}, {}, []
        policy_rows, forced_rows, no_claim = 0, 0, 0
        seal_slots = collection['seal']['slots']
        if len(seal_slots) != length:
            return False
        for slot in range(length):
            start, end = trace[2*slot+1:2*slot+3]
            if (start['event'] != 'proposal_before_physics' or end['event'] != 'canonical_slot_committed'
                    or start['slot'] != slot or end['slot'] != slot or start['identity'] != previous
                    or end['current'] != previous or end['collector_consumptions'] != slot+1
                    or any(start[name] != end[name] for name in ('raw_action', 'behavior_logprob', 'dvm'))
                    or seal_slots[slot]['slot'] != slot
                    or seal_slots[slot]['tensor_digest'] != end['tensor_digest']
                    or seal_slots[slot]['reward_transition_key'] != end['reward']['transition_key']
                    or not re.fullmatch('[0-9a-f]{64}', end['tensor_digest'])):
                return False
            if domain is None:
                domain = end['domain_identity']
            if domain != end['domain_identity']:
                return False
            pub, reward, facts = start['publication'], end['reward'], end['execution_after']['last_authority_result']
            episode, generation = pub['episode_generation'][0], pub['transition_generation'][0]
            if (previous['episode_generations'] != [episode] or previous['transition_generations'] != [generation]
                    or pub['store_version'] in sources
                    or reward['transition_key'] != [0, episode, generation+1]
                    or facts['episode_generation'] != [episode] or facts['transition_generation'] != [generation+1]
                    or facts['facts_consume_token'] != [reward['facts_consume_token']]
                    or facts['authority_receipt_id'] != [reward['authority_receipt_id']]
                    or any(facts['released_tasks'][0]) or any(any(r) for r in facts['new_failed_pairs'][0])):
                return False
            sources[pub['store_version']] = (slot, start, end)
            before, after = reward['physics_step_before'], reward['physics_step_after']
            if (type(before) is not int or type(after) is not int or after-before != 12
                    or physics_end is not None and before != physics_end
                    or not math.isclose(reward['delta_seconds'], .1, abs_tol=1.e-12)):
                return False
            physics_end = after
            owners = [[task, task//2] for task, done in enumerate(facts['completed_tasks'][0]) if done]
            if reward['owners'] != owners or reward['delta_completion'] != len(owners):
                return False
            for task, robot in owners:
                key = (episode, task)
                if (key in completed or not facts['completion_signals'][0][robot][task]
                        or facts['completion_signals'][0][1-robot][task]):
                    return False
                completed[key] = facts
            if (reward['team'][0][0] != reward['team'][0][1] or len(reward['team']) != 1
                    or not math.isclose(reward['team'][0][0][0], len(owners)-.0004, abs_tol=1.e-6)):
                return False
            observed = {row['robot_id']: row['observation'] for row in start['policy_row_inputs']}
            for robot in (0, 1):
                raw = start['raw_action'][0][robot][0]
                mask, dvm = start['available_actions'][0][robot], start['dvm'][0][robot][0]
                lp = start['behavior_logprob'][0][robot][0]
                active = end['active'][robot][0][0]
                if (type(raw) is not int or raw not in range(5) or len(mask) != 5
                        or any(type(v) is not bool for v in mask) or not mask[raw]
                        or type(dvm) is not bool or type(lp) not in (int, float) or not math.isfinite(lp)
                        or active not in (0., 1.) or start['proposal_present'][0][robot] != [dvm]):
                    return False
                if dvm:
                    if (start['row_kind'][0][robot] != 0 or active != 1.
                            or len(observed.get(robot, [])) != 145
                            or not all(type(v) in (float, int) and math.isfinite(v) for v in observed[robot])):
                        return False
                    policy_rows += 1
                    no_claim += int(raw == 4)
                else:
                    if robot in observed or lp != 0. or start['row_kind'][0][robot] not in (1, 2):
                        return False
                    forced_rows += 1
                effective = end['effective'][0][robot]
                if effective not in (-1, 2*robot, 2*robot+1):
                    return False
                if start['row_kind'][0][robot] == 1:
                    owned = [task for task, owner in enumerate(pub['ownership'][0]) if owner == robot]
                    if owned != [effective] or raw != effective:
                        return False
            if not math.isfinite(end['critic_value'][0][0]):
                return False
            terminal = bool(end['terminal_history'])
            if any(value is not terminal for value in end['done'][0]):
                return False
            if terminal:
                if (len(end['terminal_history']) != 1 or end['next']['episode_generations'] != [episode+1]
                        or end['terminal_history'][0]['episode_generation'] != episode
                        or end['terminal_history'][0]['facts_consume_token'] != reward['facts_consume_token']
                        or end['terminal_history'][0]['authority_receipt_id'] != reward['authority_receipt_id']
                        or len(end['terminal_history'][0]['sidecar_terminal_audit_projection']) != 143):
                    return False
                histories.extend(end['terminal_history'])
            elif end['next']['episode_generations'] != [episode] or end['next']['transition_generations'] != [generation+1]:
                return False
            previous = end['next']
        if (histories != collection['terminal_history'] or len(histories) != 2
                or set(completed) != {(h['episode_generation'], task) for h in histories for task in range(4)}
                or stats['actual_i3_calls'] != length or stats['stages']['policy_rows'] != policy_rows
                or stats['stages']['forced_rows'] != forced_rows
                or stats['stages'].get('no_claim_policy_rows', 0) != no_claim
                or sum(collection['guard']['actual_actor_forward_calls']) != policy_rows
                or collection['guard']['actual_critic_forward_calls'] != length):
            return False
        for claim in entry['authority_claims']:
            slot, start, end = sources[claim['source_store_version']]
            robot, task, episode = claim['robot_id'], claim['task_id'], claim['episode_generation']
            if (start['raw_action'][0][robot] != [task] or start['dvm'][0][robot] != [True]
                    or start['publication']['episode_generation'] != [episode]
                    or claim['global_start_step'] != slot*12):
                return False
            selected = lambda rows: [r for r in rows if (r['episode_generation'], r['task_id']) == (episode, task)]
            deliveries, requests = selected(entry['authority_deliveries']), selected(entry['requests'])
            if len(deliveries) != 1 or len(requests) != 1:
                return False
            delivery, request = deliveries[0], requests[0]
            if (any(delivery[key] != claim[key] for key in ('claim_token', 'goal_id', 'capture_id', 'attempt_id',
                    'episode_generation', 'source_store_version', 'committed_store_version'))
                    or any(delivery[key] != completed[(episode, task)][key][0] for key in
                           ('facts_consume_token', 'authority_receipt_id', 'transition_generation'))
                    or request['authority_receipt'] != delivery or request['retired_after_receipt'] is not True):
                return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, OverflowError, AttributeError):
        return False


def completion_checks(entry, result, attempt):
    """L2 evidence is separate from old one-episode evaluation predicates."""
    checks = {name: False for name in ('business', 'terminal_history', 'authority_attribution',
        'capture_off_custody', 'budgets', 'continuous_episodes', 'camera_lifetime',
        'canonical_storage', 'exact_prefix_seal', 'read_only_preflight', 'frozen_learning_state',
        'fresh_models', 'learning_trace', 'setup', 'safety_and_resources', 'configuration',
        'startup_recovery', 'natural_exit', 'two_episode_transport')}
    try:
        collection, host = entry['learning_collection'], entry['host_summary']
        stats, seal, counts = collection['collection_stats'], collection['seal'], collection['counters']
        histories = collection['terminal_history']
        length = stats['effective_length']
        rows, claims, deliveries = entry['requests'], entry['authority_claims'], entry['authority_deliveries']
        checks['business'] = bool(entry['classification'] == PASS and entry['case_work_pass'] is True
            and entry['business_execution_pass'] is True and entry['work_completed'] is True
            and entry['failures'] == [] and entry['secondary_failures'] == [])
        generations = [row['episode_generation'] for row in histories]
        checks['terminal_history'] = bool(len(histories) == 2 and len(set(generations)) == 2
            and generations[1] == generations[0]+1 and entry['terminal_history'] == histories
            and all(row['completion_count'] == [2, 2] and row['coverage_after_transition'] == [True]*4
                and not any(any(pair) for pair in row['updated_failed_pairs'])
                and row['terminated'] is True and row['truncated'] is False
                and row['sidecar_critic_dimension'] == row['sidecar_audit_dimension'] == 143
                and row['sidecar_bootstrap_present'] is False for row in histories))
        checks['authority_attribution'] = bool(len(rows) == len(claims) == len(deliveries) == 8
            and all(sorted((row['episode_generation'], row['task_id']) for row in group)
                == sorted((episode, task) for episode in generations for task in range(4))
                and all(row['robot_id'] == row['task_id']//2 for row in group)
                for group in (rows, claims, deliveries))
            and all(row['outcome'] == 'completed' and row['acquired'] is True for row in deliveries))
        checks['capture_off_custody'] = bool(all(base.request_complete(row,
            request_directory(attempt, row), cancelled=False) for row in rows)
            and len({str(request_directory(attempt, row)) for row in rows}) == 8
            and entry['custody_after_rebuild']['count'] == 8
            and entry['custody_after_rebuild']['all_readonly'] is True and entry['artifact_delivery_pass'] is True)
        checks['budgets'] = bool(type(length) is int and 0 < length <= 840
            and counts['admitted_resets'] == 1 and counts['logical_rebuilds'] == 2
            and counts['business_transitions'] == host['total_transitions'] == length
            and counts['business_physics_ticks'] == entry['completed_physics_steps'] == 12*length <= 10080
            and counts['setup_physics_ticks'] == host['setup_ticks'] == 0
            and host['partial_block_ticks'] == 0 and host['process_transition_limit'] == 840
            and host['request_count'] == host['bind_count'] == host['delivered_count'] == 8)
        rebuilds = host['rebuilds']
        checks['continuous_episodes'] = bool(len(rebuilds) == 3 and all(
            row['physics_unchanged'] is True and row['continuity_before'] == row['continuity_after']
            for row in rebuilds[1:]) and host['completed_episode_count'] == 2
            and host['learning_abort'] is None and host['learning_continuation_pending'] is False
            and host['terminal_finished'] is True and host['proxy_env_constructed'] is False)
        cameras = entry['camera_backends_final']
        checks['camera_lifetime'] = bool(set(cameras) == {'0', '1'}
            and all(camera['max_requests'] == camera['request_count'] == 4 and camera['errors'] == []
                and camera['close_evidence_errors'] == []
                and all(camera['lifecycle'][key] == n for key, n in (('prepare_calls', 1), ('initialize_calls', 1),
                    ('begin_calls', 4), ('off_confirmed_count', 4), ('retire_effective_count', 4),
                    ('release_effective_count', 1))) for camera in cameras.values())
            and entry['device_identity_unchanged'] is True
            and all(len([row for row in entry['device_identity_samples'] if row['robot_id'] == robot]) == 5
                and len({json.dumps(row['identity'], sort_keys=True) for row in entry['device_identity_samples']
                         if row['robot_id'] == robot}) == 1 for robot in (0, 1)))
        checks['canonical_storage'] = bool(stats['completed_episodes'] == 2
            and stats['collector_consumptions'] == counts['collector_consumptions'] == length
            and stats['storage_imports'] == counts['storage_imports'] == length
            and stats['target_collector_consumptions'] == 0
            and stats['actor_state_slots'] == [length+1]*2 and stats['critic_state_slots'] == length+1
            and stats['terminal_keys'] == stats['target_terminal_keys']
            and sorted(stats['terminal_keys']) == sorted([row['env_id'], row['episode_generation'],
                row['transition_generation']] for row in histories))
        checks['exact_prefix_seal'] = bool(seal['status'] == seal['target_state'] == 'SEALED_READY'
            and seal['source_kind'] == 'cr12_runtime' and seal['source_state'] == 'SEALED_TRANSFERRED'
            and seal['effective_length'] == length and seal['completed_episodes'] == 2
            and seal['numeric_equivalence_pass'] is True and len(seal['resource_snapshots']) >= 2
            and all(row['source_kind'] == 'cr12_runtime' and row['phase'] == 'open'
                and all(row[key] == 0 for key in ('active_requests', 'live_bindings', 'pending_receipts',
                                                 'pending_terminal_artifacts'))
                and row['cameras_off'] == row['resources_healthy'] == [True, True]
                and row['poisoned'] is False for row in seal['resource_snapshots']))
        preflight = collection['preflight']
        checks['read_only_preflight'] = bool(preflight['status'] == 'PASS'
            and isinstance(preflight['checks'], list) and bool(preflight['checks'])
            and preflight['execution_permit_requested'] is False and preflight['execution_permit_granted'] is False)
        guard = collection['guard']
        checks['frozen_learning_state'] = bool(all(guard[key] is True for key in
            ('weights_unchanged', 'valuenorm_unchanged', 'optimizer_unchanged'))
            and all(type(guard[key]) is int and guard[key] == 0 for key in
                ('backward_calls', 'optimizer_steps', 'valuenorm_updates', 'returns_calls',
                 'finish_rollout_calls', 'checkpoint_calls', 'execution_permit_calls')))
        models = collection['models']
        checks['fresh_models'] = bool(models['seed'] == profile.FORMAL_SEED and models['device'] == 'cuda:0'
            and models['model_initializations'] == models['rng_seedings'] == 1
            and entry['learning_profile'] == profile.profile_manifest()
            and entry['policy_quality'] == 'NOT_EVALUATED_FRESH_NETWORK')
        trace = [json.loads(line) for line in (attempt/'learning_execution_trace.jsonl').read_text(
            encoding='utf-8').splitlines()]
        checks['learning_trace'] = validate_learning_trace(trace, entry)
        checks['setup'] = base.setup_stage_pass(entry)
        robots = entry['instance_setup']
        checks['safety_and_resources'] = bool(entry['asset_protection']['pass'] is True
            and entry['camera_resources_released'] is True and entry['resource_release_before_stop'] is True
            and entry['simulation_stop_returned'] is True
            and all(row['complete'] is True and row['errors'] == [] for row in entry['camera_releases'].values())
            and len(robots) == 2 and all(row['failures'] == [] and row['secondary_failures'] == []
                and row['native_parameters_unchanged'] is True and row['physical_summary']['all_guards_passed'] is True
                and set(row['physical_summary']['guard_pass_counts']) == set(base.GUARDS)
                and all(n == entry['completed_physics_steps'] for n in row['physical_summary']['guard_pass_counts'].values())
                for row in robots) and result['native_fault_evidence'] == [])
        app, console = entry['app'], result['console_evidence']
        expected = {'--/app/vulkan=false', '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0',
                    '--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix()}
        checks['configuration'] = bool(result['source_config_unchanged'] is True and result['input_code_unchanged'] is True
            and app['device'] == 'cuda:0' and app['headless'] is False and app['enable_cameras'] is True
            and app['vulkan_setting'] is False and result['kit_log']['actual_graphics_api'] == 'D3D12'
            and all(console['final_kit_argv'].count(token) == 1 and sum(
                arg.startswith(token.split('=', 1)[0]+'=') for arg in console['final_kit_argv']) == 1 for token in expected)
            and len(console['loaded_user_configs']) == 1
            and Path(console['loaded_user_configs'][0]).resolve() == (attempt/'private_config/user.config.json').resolve()
            and entry['gui_startup_diagnostics']['after_app']['frozen_startup_checks_passed'] is True)
        checks['startup_recovery'] = startup_recovery_pass(entry, result)
        checks['natural_exit'] = result['process_exit_pass'] is True and natural_exit_pass(result)
        checks['two_episode_transport'] = bool(entry['terminal_transport'] == {
            'historical_rows': 2, 'pending_slots_after_facade': 0, 'ack_completed': True}
            and 'learning_collection_completed' in result['stage_names'])
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError) as exc:
        checks['predicate_error'] = repr(exc)
    return checks


def _supervise_locked(index):
    attempt = attempt_path(index)
    frozen = verify_prepared(index)
    if not base.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop; no App launched and no headless fallback')
    command = build_command(attempt, frozen)
    child_env = os.environ.copy()
    child_env.update(OVERRIDES)
    record = dict(recorded_at=base.now(), task=TASK, attempt_index=index, cwd=str(ROOT), argv=command,
        windows_command_line=subprocess.list2cmdline(command), app_limit_seconds=180., total_limit_seconds=1800.,
        child_environment_overrides=OVERRIDES, maximum_apps=MAX_APPS,
        retry_reason=frozen['retry_reason'], startup_recovery=frozen['startup_recovery'])
    result = {**record, 'conda_pid': None, 'target_pid': None, 'conda_exit_code': None, 'target_exit_code': None,
        'timed_out': False, 'termination_requested': False, 'job_assigned': False, 'process_resumed': False,
        'all_owned_processes_exited': False, 'remaining_owned_pids': [], 'console_drain_complete': False,
        'supervisor_errors': [], 'stage_names': [], 'stage_events': [], 'app_ready_event': None,
        'process_created': False, 'app_attempts_consumed': 0}
    job = process = reader = target = None
    events = queue.Queue()
    seen = set()
    started, started_epoch = time.monotonic(), time.time()
    app_started, app_ready = None, False
    result['started_at'] = base.now()

    def consume():
        nonlocal target, app_started, app_ready
        while True:
            try:
                kind, item, received, stamp = events.get_nowait()
            except queue.Empty:
                return
            if kind == 'eof':
                result['console_drain_complete'] = True
            elif kind == 'error':
                result['supervisor_errors'].append(item)
            else:
                stage = item['stage']
                result['stage_names'].append(stage)
                result['stage_events'].append(dict(stage=stage, elapsed_seconds=stamp-started, pid=item.get('pid')))
                if target is None:
                    if type(item.get('pid')) is not int or item['pid'] <= 0:
                        raise RuntimeError('Missing target pid in runtime event')
                    target = job.open_owned_process(item['pid'])
                    result['target_pid'] = item['pid']
                    seen.add(item['pid'])
                if item.get('pid') != result['target_pid']:
                    raise RuntimeError('Foreign runtime event')
                if stage == 'app_constructor_begin':
                    if app_started is not None:
                        raise RuntimeError('Second App creation')
                    app_started = stamp
                elif stage == 'app_ready':
                    if app_started is None:
                        raise RuntimeError('Ready without App begin')
                    app_ready = True
                    result['app_ready_event'] = item
                    result['app_creation_seconds'] = stamp-app_started
                    if stamp-app_started > 180:
                        result.update(timed_out=True, timeout_phase='app_creation')
                if stage in ('app_constructor_begin', 'app_ready', 'learning_models_ready',
                             'learning_collection_completed', 'work_failed', 'app_close_begin'):
                    print('[LEARNING_L2_SUPERVISOR] ' + stage + f' elapsed={stamp-started:.3f}s', flush=True)
    try:
        job = base.WindowsJob()
        # Recheck frozen bytes at the last boundary before recording the launch.
        verify_prepared(index)
        result['budget_before'] = reserve_attempt(index, frozen)
        exclusive_json(attempt / 'command.json', record)
        try:
            process = subprocess.Popen(command, cwd=ROOT, env=child_env, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, creationflags=0x00000004)
        except BaseException as exc:
            record_process_creation(index, error=repr(exc))
            raise
        result.update(conda_pid=process.pid, process_created=True, app_attempts_consumed=1)
        record_process_creation(index, pid=process.pid)
        job.assign(process)
        result['job_assigned'] = True
        seen.add(process.pid)
        reader = threading.Thread(target=base.drain_output,
            args=(process.stdout, attempt / 'console.log', events), daemon=True)
        reader.start()
        job.resume(process)
        result['process_resumed'] = True
        while True:
            consume()
            active = job.pids()
            seen.update(active)
            if time.monotonic()-started >= 1790:
                result.update(timed_out=True, timeout_phase='total_reserved_cleanup')
            if app_started is not None and not app_ready and time.monotonic()-app_started >= 180:
                result.update(timed_out=True, timeout_phase='app_creation')
            if result['timed_out'] or result['supervisor_errors'] or (process.poll() is not None and not active):
                break
            time.sleep(.1)
    except BaseException as exc:
        result['supervisor_errors'].append(repr(exc))
        result['supervisor_traceback'] = traceback.format_exc()
    finally:
        try:
            if process is not None:
                if result['job_assigned']:
                    if job.pids():
                        result['termination_requested'] = True
                        job.terminate()
                    while job.pids() and time.monotonic()-started < 1798:
                        time.sleep(.05)
                    result['remaining_owned_pids'] = job.pids()
                    result['all_owned_processes_exited'] = not result['remaining_owned_pids']
                else:
                    if process.poll() is None:
                        result['termination_requested'] = True
                        process.terminate()
                    process.wait(timeout=2)
                    result['all_owned_processes_exited'] = True
                result['conda_exit_code'] = process.poll()
            else:
                result['all_owned_processes_exited'] = True
            if reader is not None:
                reader.join(timeout=1)
                consume()
            if target is not None:
                result['target_exit_code'] = job.exit_code(target)
        except BaseException as exc:
            result['supervisor_errors'].append('cleanup: ' + repr(exc))
        finally:
            if target is not None:
                job.kernel.CloseHandle(target)
            if job is not None:
                job.close()
    result.update(ended_at=base.now(), elapsed_seconds=time.monotonic()-started, seen_owned_pids=sorted(seen))
    if result['elapsed_seconds'] > 1800:
        result.update(timed_out=True, timeout_phase='total_including_cleanup')
    result['process_exit_pass'] = natural_exit_pass(result)
    try:
        result['budget_after'] = budget_status()
        result['console_evidence'] = base.console_evidence(attempt)
        result['kit_log'] = base.copy_same_run_kit_log(result, attempt, started_epoch)
        paths = [attempt / 'console.log']
        if result['kit_log'].get('destination'):
            paths.append(Path(result['kit_log']['destination']))
        result['excluded_audio_notifications'], result['native_fault_evidence'] = scan_native_faults(paths)
        after, _ = prepare.snapshot(SOURCE_CONFIG)
        result['source_config_unchanged'] = after == frozen['source_config_before']
        result['input_code_unchanged'] = (
            all(sha(ROOT / name) == digest for name, digest in frozen['direct_input_sha256'].items())
            and all(sha(name) == digest for name, digest in frozen.get('installed_model_source_sha256', {}).items()))
        entry, result['entry_read_error'] = base.read_entry_result(attempt)
        result['completion_checks'] = completion_checks(entry or {}, result, attempt)
        result['integration_runtime_pass'] = bool(result['completion_checks'] and
            all(value is True for value in result['completion_checks'].values()))
    except BaseException as exc:
        result['supervisor_errors'].append('final evidence: ' + repr(exc))
        result['integration_runtime_pass'] = False
    result['classification'] = PASS if result['integration_runtime_pass'] else 'CR12_LEARNING_L2_FAIL'
    exclusive_json(attempt / 'supervisor_result.json', result)
    print(json.dumps({key: result.get(key) for key in
        ('classification', 'process_exit_pass', 'elapsed_seconds', 'budget_after', 'completion_checks')}), flush=True)
    return 0 if result['integration_runtime_pass'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare', action='store_true')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--attempt', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    if (os.name != 'nt' or Path.cwd().resolve() != ROOT.resolve()
            or Path(sys.executable).resolve() != (ENV_PREFIX / 'python.exe').resolve()
            or sys.flags.utf8_mode != 1 or SELF_PATH != ROOT / 'scripts/environments/supervise_cr12_learning_collection.py'):
        parser.error('Use this fixed task script in the Windows repository/authorized Python with UTF8 enabled')
    if args.prepare:
        prepare_attempt(args.attempt)
        return 0
    return supervise(args.attempt)


if __name__ == '__main__':
    raise SystemExit(main())

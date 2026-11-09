"""Three-App task budget; isolated attempts and unchanged policy success predicates."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import importlib.util
import json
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
TASK = 'cr12_policy_runtime_validation'
OUTPUT = ROOT / 'logs/scan_assignment/20261009_cr12_policy_runtime_validation'
OLD_PATH = ROOT / 'logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py'
RECOVERY_PATH = ROOT / 'scripts/environments/_cr12_policy_startup_recovery.py'
SELF_PATH = Path(__file__).resolve()
MAX_APPS = 3
MUTEX_NAME = r'Local\IsaacLabHARL_CR12_20261009_PolicyRuntimeValidation'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


policy = load_module('_policy_runtime_validation_previous_predicates', OLD_PATH)
base, prepare, profile = policy.base, policy.prepare, policy.profile
ENTRY, ENV_PREFIX, SOURCE_CONFIG = policy.ENTRY, policy.ENV_PREFIX, policy.SOURCE_CONFIG
CONDA, USD, PASS, OVERRIDES = policy.CONDA, policy.USD, policy.PASS, policy.OVERRIDES
sha, write_json = policy.sha, policy.write_json
validate_policy_trace = policy.validate_policy_trace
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
        raise ValueError('Only attempt 1, 2, or 3 in this fixed task is authorized')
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
    policy.check_frozen(frozen)
    if (frozen.get('task') != TASK or type(frozen.get('attempt_index')) is not int
            or frozen['attempt_index'] != index):
        raise ValueError('Frozen task/attempt identity differs')
    required = {SELF_PATH.relative_to(ROOT).as_posix(), RECOVERY_PATH.relative_to(ROOT).as_posix(),
                OLD_PATH.relative_to(ROOT).as_posix()}
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing runtime supervisor/recovery/predicate input hashes')
    recovery = load_module('_policy_runtime_validation_recovery', RECOVERY_PATH)
    recovery.validate_manifest(frozen.get('startup_recovery'))
    reason = frozen.get('retry_reason')
    allowed = {'startup_recovery'} if index == 1 else {'local_engineering_fix', 'new_startup_diagnostic'}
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
        raise RuntimeError('All three task attempt slots have been used')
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
        if entry.get('policy_stop_reason') in ('EXECUTION_BUDGET_ADMISSION_ABORT', 'UNSAFE_DEADLINE_ABORT'):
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
                    and not entry.get('policy_model') and not entry.get('host_summary')
                    and entry.get('completed_physics_steps') == 0):
                permitted_errors.add('RuntimeError')
            if not failures or any(row.get('type') not in permitted_errors for row in failures):
                raise RuntimeError('Business/native outcome lacks a proven local engineering error')
            if frozen['retry_reason']['kind'] != 'local_engineering_fix':
                raise RuntimeError('Post-App ordinary software error requires a local engineering fix')
    if index > 1:
        old = read_json(attempt_path(index - 1) / 'preflight.json')['retry_reason']
        new = frozen['retry_reason']
        if new['summary'] == old['summary'] and new['evidence_sha256'] == old['evidence_sha256']:
            raise RuntimeError('Repeat has no new local evidence or diagnostic purpose')
    return status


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


def completion_checks(entry, result, attempt):
    """Keep every original business predicate and add only candidate proof."""
    checks = policy.completion_checks(entry, result, attempt)
    checks['startup_recovery'] = False
    try:
        recovery = load_module('_policy_runtime_validation_result_recovery', RECOVERY_PATH)
        expected = recovery.recovery_manifest()
        recovery.validate_manifest(result['startup_recovery'])
        row = entry['policy_startup_recovery']
        tokens = result['console_evidence']['final_kit_argv']
        checks['startup_recovery'] = bool(row['passed'] is True and row['read_only'] is True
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
    return checks


def supervise(index):
    with runtime_lock():
        return _supervise_locked(index)


def _supervise_locked(index):
    attempt = attempt_path(index)
    frozen = verify_prepared(index)
    if not base.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop; no App launched and no headless fallback')
    command = build_command(attempt, frozen)
    child_env = os.environ.copy()
    child_env.update(OVERRIDES)
    record = dict(recorded_at=base.now(), task=TASK, attempt_index=index, cwd=str(ROOT), argv=command,
        windows_command_line=subprocess.list2cmdline(command), app_limit_seconds=180., total_limit_seconds=900.,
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
                if stage in ('app_constructor_begin', 'app_ready', 'policy_models_ready',
                             'policy_episode_completed', 'work_failed', 'app_close_begin'):
                    print('[POLICY_RUNTIME_SUPERVISOR] ' + stage + f' elapsed={stamp-started:.3f}s', flush=True)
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
            if time.monotonic()-started >= 890:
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
                    while job.pids() and time.monotonic()-started < 898:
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
    if result['elapsed_seconds'] > 900:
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
    result['classification'] = PASS if result['integration_runtime_pass'] else 'CR12_POLICY_EVALUATION_FAIL'
    exclusive_json(attempt / 'supervisor_result.json', result)
    print(json.dumps({key: result.get(key) for key in
        ('classification', 'process_exit_pass', 'elapsed_seconds', 'budget_after', 'completion_checks')}), flush=True)
    return 0 if result['integration_runtime_pass'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare', action='store_true')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--attempt', type=int, choices=(1, 2, 3), required=True)
    args = parser.parse_args()
    if (os.name != 'nt' or Path.cwd().resolve() != ROOT.resolve()
            or Path(sys.executable).resolve() != (ENV_PREFIX / 'python.exe').resolve()
            or sys.flags.utf8_mode != 1 or SELF_PATH != OUTPUT / 'repro' / SELF_PATH.name):
        parser.error('Use this fixed task script in the Windows repository/authorized Python with UTF8 enabled')
    if args.prepare:
        prepare_attempt(args.attempt)
        return 0
    return supervise(args.attempt)


if __name__ == '__main__':
    raise SystemExit(main())

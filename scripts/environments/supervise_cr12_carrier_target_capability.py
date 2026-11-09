"""Own at most two Apps for the single-carrier target capability probe."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import traceback

import _cr12_owned_process as owned
import _cr12_private_user_config as private
from _cr12_policy_startup_recovery import recovery_manifest
from _cr12_carrier_target_probe import profile_manifest

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'logs/scan_assignment/20261012_cr12_carrier_target_capability'
ENTRY = 'scripts/environments/run_cr12_carrier_target_capability_probe.py'
SELF = 'scripts/environments/supervise_cr12_carrier_target_capability.py'


def attempt_path(index):
    if type(index) is not int or index not in (1, 2):
        raise ValueError('Independent App limit is two')
    return OUTPUT / f'attempt_{index:02d}'


def check_frozen(index):
    attempt = attempt_path(index)
    f = owned.read_json(attempt / 'preflight.json')
    if f['candidate'] != 'usd_kinematic_single_transform_op_v1' or f['cpu_checks_passed'] is not True:
        raise ValueError('Candidate and targeted CPU admission required')
    if json.dumps(f['profile'], sort_keys=True, allow_nan=False) != json.dumps(profile_manifest(), sort_keys=True):
        raise ValueError('Probe profile differs from the frozen single candidate')
    required = {ENTRY, SELF, 'scripts/environments/_cr12_carrier_target_probe.py',
                'scripts/environments/_cr12_owned_process.py',
                'scripts/environments/_cr12_private_user_config.py',
                'scripts/environments/_cr12_mobile_startup_diagnostics.py',
                'scripts/environments/_cr12_mobile_window_observer.py',
                'scripts/environments/_cr12_policy_startup_recovery.py',
                'scripts/environments/_windows_runtime_startup.py'}
    if not required <= set(f['direct_input_sha256']):
        raise ValueError('Missing direct probe inputs')
    for name, digest in f['direct_input_sha256'].items():
        p = (ROOT / name).resolve(strict=True)
        if not p.is_relative_to(ROOT) or 'AgentRead' in p.parts or owned.sha(p) != digest:
            raise ValueError('Direct input changed or includes navigation: ' + name)
    if not f['installed_source_sha256'] or not f['cpu_evidence_sha256']:
        raise ValueError('Installed source and actual CPU evidence cannot be empty')
    for name, digest in f['installed_source_sha256'].items():
        if owned.sha(name) != digest:
            raise ValueError('Installed source changed: ' + name)
    for name, digest in f['cpu_evidence_sha256'].items():
        if owned.sha(ROOT / name) != digest:
            raise ValueError('CPU evidence changed: ' + name)
    source, _ = private.snapshot(owned.SOURCE_CONFIG)
    if source != f['private_config']['source_before']:
        raise ValueError('Original user config changed')
    prepared, _ = private.snapshot(attempt / 'private_config/user.config.json')
    if prepared != f['private_config']['private_pre_app']:
        raise ValueError('Private config changed before App')
    limits = dict(apps=2, constructor_s=180, owned_tree_s=600, init_physics=4,
                  probe_physics=12, total_physics=16, target_calls=4)
    if f['startup_recovery'] != recovery_manifest() or json.dumps(f['limits'], sort_keys=True) != json.dumps(limits, sort_keys=True):
        raise ValueError('Frozen startup or limits differ')
    if index == 2:
        prior = owned.read_json(attempt_path(1) / 'supervisor_result.json')
        reason = f['retry_reason']
        if not prior['all_owned_processes_exited'] or prior.get('capability_observed'):
            raise ValueError('Prior App must be fully closed and must not have established capability')
        if reason['kind'] == 'constructor_same_configuration':
            if (prior.get('stage_names', []).count('app_constructor_begin') != 1 or
                    prior.get('app_ready_event') is not None or prior.get('probe_physics', 0) != 0):
                raise ValueError('Same-configuration retry is constructor-only')
            previous = owned.read_json(attempt_path(1) / 'preflight.json')
            for key in ('direct_input_sha256', 'installed_source_sha256', 'profile', 'startup_recovery'):
                if previous[key] != f[key]:
                    raise ValueError('Constructor retry changed configuration: ' + key)
            if previous['private_config']['private_pre_app']['sha256'] != prepared['sha256']:
                raise ValueError('Constructor retry changed private config bytes')
        elif reason['kind'] == 'reviewed_engineering_fix':
            # Root must preserve concrete source/CPU evidence; no automatic fallback.
            if prior.get('candidate_stop_required') is not False or not reason.get('evidence'):
                raise ValueError('Effective mechanism failure cannot use engineering retry')
        else:
            raise ValueError('No authorized retry reason')
    return f


def build_command(attempt, frozen):
    tokens = ['--/app/userConfigPath=' + (attempt / 'private_config/user.config.json').as_posix(),
              '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0']
    tokens += frozen['startup_recovery']['kit_tokens']
    return [owned.CONDA, 'run', '--no-capture-output', '-p', str(owned.ENV_PREFIX),
            'python', '-u', '-X', 'utf8', '-B', ENTRY, '--output-dir', str(attempt),
            '--preflight', str(attempt / 'preflight.json'), '--device', 'cuda:0',
            '--enable_cameras', '--info', '--mobile-startup-diagnostics', '--kit_args=' + ' '.join(tokens)]


def candidate_stop_required(entry, entry_read_error, native_fault_evidence):
    if (entry.get('target_consumption_observed') is True or entry.get('probe_physics') or
            entry.get('native_errors') or entry.get('target_attempts') or native_fault_evidence):
        return True
    complete_zero = (type(entry.get('target_attempts')) is int and entry['target_attempts'] == 0
                     and type(entry.get('probe_physics')) is int and entry['probe_physics'] == 0
                     and entry.get('native_errors') == []
                     and isinstance(entry.get('status'), str)
                     and entry['status'] not in ('RUNNING', 'NOT_RUN'))
    return False if not entry_read_error and complete_zero else None


def supervise(index):
    attempt = attempt_path(index)
    frozen = check_frozen(index)
    if not owned.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop')
    command = build_command(attempt, frozen)
    env = os.environ.copy()
    env.update(owned.OVERRIDES)
    record = dict(task='cr12_carrier_target_capability', recorded_at=owned.now(), attempt=index,
                  cwd=str(ROOT), argv=command, windows_command_line=subprocess.list2cmdline(command),
                  child_environment_overrides=owned.OVERRIDES, limits=frozen['limits'],
                  preflight_sha256=owned.sha(attempt / 'preflight.json'))
    result = dict(record, conda_pid=None, target_pid=None, conda_exit_code=None, target_exit_code=None,
                  timed_out=False, termination_requested=False, job_assigned=False, process_resumed=False,
                  all_owned_processes_exited=False, remaining_owned_pids=[], console_drain_complete=False,
                  supervisor_errors=[], stage_names=[], stage_events=[], app_ready_event=None,
                  process_created=False, app_attempts_consumed=0)
    events, seen = queue.Queue(), set()
    job = process = reader = target = observer = None
    started, epoch = time.monotonic(), time.time()
    constructor = None

    def consume():
        nonlocal target, constructor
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
                if target is None:
                    target = job.open_owned_process(item['pid'])
                    result['target_pid'] = item['pid']
                if item['pid'] != result['target_pid']:
                    raise RuntimeError('Foreign runtime event')
                result['stage_names'].append(stage)
                result['stage_events'].append(dict(stage=stage, elapsed_seconds=stamp-started, pid=item['pid']))
                if stage == 'app_constructor_begin':
                    if constructor is not None:
                        raise RuntimeError('Second constructor within one attempt')
                    constructor = stamp
                if stage == 'app_ready':
                    if constructor is None:
                        raise RuntimeError('Missing constructor event')
                    result['app_ready_event'] = item
                    result['app_creation_seconds'] = stamp-constructor
                    if stamp-constructor > 180:
                        result.update(timed_out=True, timeout_phase='constructor')
                print('[TARGET_PROBE_SUPERVISOR] ' + stage + f' {stamp-started:.3f}s', flush=True)

    try:
        job = owned.WindowsJob()
        from _cr12_mobile_window_observer import OwnedWindowObserver
        observer = OwnedWindowObserver(attempt / 'startup_windows.jsonl', attempt_id=attempt.name)
        observer.collect([], 'supervisor_before_process', force=True)
        check_frozen(index)
        owned.exclusive_json(OUTPUT / f'repro/attempt_{index:02d}_reserved.json', record)
        owned.exclusive_json(attempt / 'command.json', record)
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0,
                                   creationflags=0x00000004)
        result.update(conda_pid=process.pid, process_created=True, app_attempts_consumed=1)
        owned.exclusive_json(OUTPUT / f'repro/attempt_{index:02d}_process_created.json',
                             dict(pid=process.pid, recorded_at=owned.now(), app_budget_consumed=1))
        job.assign(process)
        result['job_assigned'] = True
        reader = threading.Thread(target=owned.drain_output, args=(process.stdout, attempt / 'console.log', events), daemon=True)
        reader.start()
        job.resume(process)
        result['process_resumed'] = True
        while True:
            consume()
            active = job.pids()
            seen.update(active)
            owned.observe_owned_windows(observer, active, result)
            elapsed = time.monotonic()-started
            if elapsed >= 590:
                result.update(timed_out=True, timeout_phase='tree_reserved_cleanup')
            if constructor is not None and result['app_ready_event'] is None and time.monotonic()-constructor >= 180:
                result.update(timed_out=True, timeout_phase='constructor')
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
                    while job.pids() and time.monotonic()-started < 598:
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
            owned.observe_owned_windows(observer, result['remaining_owned_pids'], result, force=True)
        except BaseException as exc:
            result['supervisor_errors'].append('cleanup: ' + repr(exc))
        finally:
            if target is not None:
                job.kernel.CloseHandle(target)
            if job is not None:
                job.close()
    result.update(ended_at=owned.now(), elapsed_seconds=time.monotonic()-started, seen_owned_pids=sorted(seen))
    if result['elapsed_seconds'] > 600:
        result.update(timed_out=True, timeout_phase='tree_including_cleanup')
    result['process_exit_pass'] = owned.natural_exit_pass(result)
    result['console_evidence'] = owned.console_evidence(attempt)
    result['kit_log'] = owned.copy_same_run_kit_log(result, attempt, epoch)
    paths = [attempt / 'console.log']
    if result['kit_log'].get('destination'):
        paths.append(Path(result['kit_log']['destination']))
    result['excluded_audio_notifications'], result['native_fault_evidence'] = owned.scan_native_faults(paths)
    entry, result['entry_read_error'] = owned.read_entry_result(attempt)
    entry = entry or {}
    result['entry_classification'] = entry.get('classification', 'CAPABILITY_NOT_OBSERVED')
    result['probe_physics'] = entry.get('probe_physics', 0)
    result['capability_observed'] = entry.get('target_consumption_observed') is True
    result['candidate_stop_required'] = candidate_stop_required(entry, result['entry_read_error'], result['native_fault_evidence'])
    after, _ = private.snapshot(owned.SOURCE_CONFIG)
    result['source_config_unchanged'] = after == frozen['private_config']['source_before']
    result['frozen_inputs_unchanged'] = all(owned.sha(ROOT/n) == h for n,h in frozen['direct_input_sha256'].items()) and all(
        owned.sha(n) == h for n,h in frozen['installed_source_sha256'].items())
    result['startup_diagnostics_result'] = owned.startup_diagnostic_checks(result, attempt)
    result['passed'] = bool(entry.get('repeated_target_and_hold_observed') is True and result['process_exit_pass']
                          and result['source_config_unchanged'] and result['frozen_inputs_unchanged']
                          and not result['native_fault_evidence'] and not result['supervisor_errors']
                          and result['startup_diagnostics_result']['status'] == 'PASS')
    result['classification'] = 'SINGLE_CARRIER_TARGET_CAPABILITY_OBSERVED' if result['passed'] else 'CAPABILITY_PROBE_STOP'
    owned.exclusive_json(attempt / 'supervisor_result.json', result)
    print(json.dumps({k:result[k] for k in ('classification', 'entry_classification', 'probe_physics',
                     'elapsed_seconds', 'process_exit_pass', 'candidate_stop_required')}), flush=True)
    return 0 if result['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    if (os.name != 'nt' or Path.cwd().resolve() != ROOT or
            Path(sys.executable).resolve() != (owned.ENV_PREFIX / 'python.exe').resolve() or sys.flags.utf8_mode != 1):
        raise RuntimeError('Fixed environment, cwd and UTF8 required')
    return supervise(args.attempt)


if __name__ == '__main__':
    raise SystemExit(main())

"""One explicitly selected contact-precision retest; at most three new Apps.

No automatic retry loop. The old owned-process/config/business implementation
is loaded privately and reused without changing its file or historic evidence.
Importing this module creates no process, App, directory, or Windows handle.
"""
from __future__ import annotations

import argparse
import copy
import ctypes
from ctypes import wintypes
import importlib.util
import json
import os
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]
OLD_PATH = REPO_ROOT/'logs/scan_assignment/20261009_cr12_shared_task_handover/repro/supervise_cr12_shared_task.py'
spec = importlib.util.spec_from_file_location('_contact_retest_shared_owned_tools', OLD_PATH)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
base, profile = old.base, old.profile
OUTPUT_ROOT = REPO_ROOT/'logs/scan_assignment/20261009_cr12_contact_precision_retest'
TASK = 'cr12_contact_precision_retest'
CASE, ENTRY = old.CASE, old.ENTRY
PASS_LABEL = 'CR12_CONTACT_PRECISION_AND_HANDOVER_RETEST_PASS'
FAIL_LABEL = 'CR12_CONTACT_PRECISION_AND_HANDOVER_RETEST_FAIL'
CONDA, ENV_PREFIX = old.CONDA, old.ENV_PREFIX
APP_LIMIT_SECONDS, CASE_LIMITS = old.APP_LIMIT_SECONDS, old.CASE_LIMITS
MODE_OVERRIDES, DPI_TOKENS = old.MODE_OVERRIDES, old.DPI_TOKENS
REQUIRED_CHECKS = frozenset(('contact_numeric_contract_cpu', 'contact_runtime_cpu',
    'contact_supervisor_cpu', 'affected_integration_cpu', 'syntax_checks', 'no_runtime_started'))
PROFILE_PATH = 'scripts/environments/_cr12_shared_task_profile.py'
BODY_NAMES = ('agv', 'link_1', 'link_2', 'link_3', 'link_4', 'link_5', 'link_6')
sha256, write_json, now = old.sha256, old.write_json, old.now
_ACTIVE_PREFLIGHT = None
_ACTIVE_ATTEMPT = None
_ACTIVE_REPAIR = None
_old_finish = old.finish_result
_old_verify_pre_popen = old.verify_pre_popen


def required_code_paths():
    return old.required_code_paths() | {Path(__file__).relative_to(REPO_ROOT).as_posix(),
        OLD_PATH.relative_to(REPO_ROOT).as_posix(), 'scripts/environments/_cr12_contact_time.py'}


def checked_evidence(item):
    if not isinstance(item, dict) or not isinstance(item.get('path'), str):
        raise ValueError('Evidence requires a repository-relative path and SHA256')
    path = (REPO_ROOT/item['path']).resolve()
    if (not path.is_relative_to(REPO_ROOT.resolve()) or not path.is_file()
            or not re.fullmatch('[0-9a-f]{64}', str(item.get('sha256', '')))
            or sha256(path) != item['sha256']):
        raise ValueError('Evidence bytes changed or missing: '+str(item.get('path')))
    return path


def numeric_contract(preflight):
    evidence = preflight.get('contact_numeric_contract', {})
    if evidence.get('all_passed') is not True:
        raise ValueError('Contact numeric contract CPU evidence is not passing')
    checked_evidence(evidence)
    return copy.deepcopy(evidence)


def frozen_contract(value):
    inputs = value.get('frozen_physics_inputs')
    if (not isinstance(inputs, dict) or PROFILE_PATH not in inputs
            or value.get('frozen_contract_sha256') != inputs[PROFILE_PATH]):
        raise ValueError('Physical/business contract requires its frozen profile and protected inputs')
    for relative, digest in inputs.items():
        checked_evidence({'path': relative, 'sha256': digest})
    return inputs


def shared_preflight():
    if _ACTIVE_PREFLIGHT is None or _ACTIVE_ATTEMPT is None:
        raise ValueError('Select an explicit attempt and its independent preflight')
    path = Path(_ACTIVE_PREFLIGHT).resolve()
    expected = OUTPUT_ROOT/'repro'/('preflight_'+_ACTIVE_ATTEMPT.name+'.json')
    if path != expected.resolve():
        raise ValueError('Preflight must belong to this specific attempt')
    value = json.loads(path.read_text(encoding='utf-8'))
    checks, code = value.get('checks'), value.get('code_sha256')
    if (value.get('task') != TASK or value.get('attempt') != _ACTIVE_ATTEMPT.name
            or value.get('all_passed') is not True or not isinstance(checks, dict)
            or not REQUIRED_CHECKS <= checks.keys() or any(v is not True for v in checks.values())
            or not isinstance(code, dict) or not required_code_paths() <= code.keys()):
        raise ValueError('Missing independent contact CPU/code preflight')
    for relative, digest in code.items(): checked_evidence({'path': relative, 'sha256': digest})
    frozen_contract(value)
    numeric_contract(value)
    first = OUTPUT_ROOT/'attempt_01/preflight.json'
    if _ACTIVE_ATTEMPT.name != 'attempt_01':
        anchor = json.loads(first.read_text(encoding='utf-8'))
        if (value['frozen_contract_sha256'] != anchor.get('frozen_contract_sha256')
                or value['frozen_physics_inputs'] != anchor.get('frozen_physics_inputs')):
            raise ValueError('A retry cannot replace the original physics/business contract')
    return path, value


def owned_pid_exited(pid):
    """Read only one previously owned PID; no enumeration or termination."""
    if type(pid) is not int or pid <= 0: raise ValueError('Invalid owned PID')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetExitCodeProcess.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]; kernel.CloseHandle.restype = wintypes.BOOL
    handle = kernel.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
    if not handle:
        error = ctypes.get_last_error()
        if error == 87: return True  # no such process
        raise OSError(error, 'Cannot establish that the previous owned process exited')
    try:
        code = wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)): raise ctypes.WinError(ctypes.get_last_error())
        return code.value != 259  # STILL_ACTIVE; reused living PIDs conservatively block
    finally:
        kernel.CloseHandle(handle)


def app_counted(result):
    if 'app_constructor_begin' in result.get('stage_names', []): return True
    # If the target died before its first flushed event, absence cannot prove no App.
    return bool(result.get('conda_pid') is not None and result.get('process_resumed') is True)


def validate_repair(path, previous, current_preflight):
    if path is None: raise ValueError('A retry needs a specific cause, fix and passing targeted CPU evidence')
    path = Path(path).resolve()
    if path != (OUTPUT_ROOT/'repro'/('repair_'+_ACTIVE_ATTEMPT.name+'.json')).resolve():
        raise ValueError('Repair evidence must address this exact retry')
    value = json.loads(path.read_text(encoding='utf-8'))
    fix, cpu = value.get('fix', {}), value.get('cpu_validation', {})
    if (value.get('previous_attempt') != previous.name
            or value.get('requires_new_app') is not True or value.get('within_authorized_scope') is not True
            or value.get('unresolved_safety_or_semantic_issue') is not False
            or not isinstance(value.get('cause'), str) or not value['cause'].strip()
            or value.get('failure_kind') not in ('numeric_contract', 'local_wiring', 'diagnostic_serialization', 'supervisor_readback')
            or fix.get('restores_existing_contract') is not True or not fix.get('symbols')
            or not fix.get('changed_files') or cpu.get('passed') is not True or not cpu.get('command')):
        raise ValueError('Unproven, unchanged or out-of-scope retry is not authorized')
    evidence = value.get('direct_evidence')
    if not isinstance(evidence, list) or not evidence: raise ValueError('Direct failure evidence is required')
    for item in evidence: checked_evidence(item)
    checked_evidence(cpu)
    old_preflight = json.loads((previous/'preflight.json').read_text(encoding='utf-8'))
    prior = old_preflight['code_sha256']; current = current_preflight['code_sha256']
    changed = {key for key in set(prior) | set(current) if prior.get(key) != current.get(key)}
    if not changed or not changed <= set(fix['changed_files']):
        raise ValueError('Every changed direct input needs explicit fix evidence; unchanged reruns are forbidden')
    value['evidence_sha256'] = sha256(path)
    value['changed_direct_inputs'] = sorted(changed)
    return value


def budget_for_attempt(attempt, case, *, preflight=None, repair=None, pid_exited=owned_pid_exited):
    attempt = Path(attempt).resolve()
    if (case != CASE or attempt.parent != OUTPUT_ROOT.resolve()
            or re.fullmatch('attempt_0[123]', attempt.name) is None):
        raise ValueError('Only the fixed contact retest attempt_01..03 is authorized')
    if attempt.exists(): raise FileExistsError('Each explicit attempt requires fresh output and private config')
    index = int(attempt.name[-2:])
    directories = sorted(p.name for p in OUTPUT_ROOT.glob('attempt_*') if p.is_dir())
    if directories != [f'attempt_{i:02d}' for i in range(1, index)]:
        raise ValueError('Attempts must be sequential; no reused, skipped or hidden task slot')
    previous_results = []
    for i in range(1, index):
        previous = OUTPUT_ROOT/f'attempt_{i:02d}'
        result = json.loads((previous/'supervisor_result.json').read_text(encoding='utf-8'))
        if result.get('integration_runtime_pass') is True or result.get('classification') == PASS_LABEL:
            raise ValueError('A complete pass stops all additional Apps')
        for reanalysis in previous.glob('reanalysis_*.json'):
            analyzed = json.loads(reanalysis.read_text(encoding='utf-8'))
            if analyzed.get('integration_runtime_pass') is True:
                raise ValueError('An evidence-supported offline pass also stops additional Apps')
        if (result.get('all_owned_processes_exited') is not True or result.get('remaining_owned_pids', [])
                or not result.get('ended_at')):
            raise ValueError('Previous owned process tree must have ended')
        for pid in result.get('seen_owned_pids', []):
            if not pid_exited(pid): raise ValueError('A previous owned PID is still alive')
        previous_results.append(result)
    counted = sum(app_counted(result) for result in previous_results)
    if counted >= 3: raise ValueError('App budget exhausted')
    fix = None
    if index > 1:
        fix = validate_repair(repair, OUTPUT_ROOT/f'attempt_{index-1:02d}', preflight)
    elif repair is not None:
        raise ValueError('The primary run must not pretend to be a repair retry')
    return dict(task=TASK, profile=profile.PROFILE_NAME, max_apps=3, automatic_apps=counted,
        automatic_controlled=sum(r.get('controlled_attempt_counted') is True for r in previous_results),
        explicit_attempt=index, max_repair_retries=2, retry_evidence=fix, automatic_retry=False)


def verify_ready_attempt(attempt):
    if (attempt.parent != OUTPUT_ROOT.resolve() or re.fullmatch('attempt_0[123]', attempt.name) is None
            or not attempt.is_dir()): raise ValueError('Wrong task attempt')
    if any((attempt/name).exists() for name in base.RESERVED_OUTPUTS):
        raise FileExistsError('Existing runtime output cannot be overwritten')
    for name in ('preflight.json', base.SUMMARY_NAME, 'private_config/user.config.json'):
        if not (attempt/name).is_file(): raise ValueError('Missing prepared input: '+name)
    if (attempt/'private_config/user.config.json').resolve().parent != attempt/'private_config':
        raise ValueError('Private config escaped its fresh attempt')


def verify_pre_popen(attempt):
    # Recheck prior owned trees at the final no-App boundary as well as admission.
    for index in range(1, int(attempt.name[-2:])):
        previous = json.loads((OUTPUT_ROOT/f'attempt_{index:02d}'/'supervisor_result.json').read_text(encoding='utf-8'))
        if previous.get('all_owned_processes_exited') is not True or previous.get('remaining_owned_pids', []):
            raise ValueError('Previous owned process tree is not closed at pre-Popen')
        if previous.get('integration_runtime_pass') is True:
            raise ValueError('A successful prior attempt forbids Popen')
        for pid in previous.get('seen_owned_pids', []):
            if not owned_pid_exited(pid): raise ValueError('Previous owned PID is active at pre-Popen')
    return _old_verify_pre_popen(attempt)


def contact_runtime_checks(entry):
    """Validate compact real per-sensor evidence; missing reads never become zeros."""
    result = dict(complete=False, sensor_count=0, all_sensors_valid=False, passed_actual_steps=None,
                  actual_boundary_32=False, actual_boundary_64=False, old_new_divergence=False, sensors=[])
    try:
        total = entry['completed_physics_steps']
        instances = {row['robot_id']: row for row in entry['instance_setup']}
        if not old.integer(total, 1, profile.TOTAL_CONTROLLED_MAX_STEPS) or set(instances) != {0, 1}: return result
        valid, minimum = True, total
        identities, generations = set(), set()
        for robot in (0, 1):
            summaries = instances[robot]['contact_summary']
            if set(summaries) != set(BODY_NAMES): return result
            for body in BODY_NAMES:
                sensor = summaries[body]; diag = sensor['diagnostics']; last = diag['last_sample']
                checks = last['checks']; baseline = diag['first_baseline']
                time_check = last['time_validation']
                expected_path = instances[robot]['usd_readback']['body_paths'][body]
                current, last_update = last['current'], last['last_update']
                dtype, device = current['dtype'], current['device']
                identity, generation = sensor['sensor_object_id'], sensor['generation']
                covered = bool(diag['schema'] == 'contact_freshness_v1' and diag['first_failure'] is None
                    and diag['advance_pass_count'] == total == sensor['updates']
                    and diag['update_call_count'] == total+1 and diag['baseline_pass_count'] == 1
                    and diag['check_attempt_count'] == total+1+diag['readonly_pass_count']
                    and old.integer(diag['readonly_pass_count'], 0)
                    and baseline['passed'] is True and last['passed'] is True
                    and sensor['body_path'] == expected_path and expected_path.startswith(f'/World/CR12_{robot}/')
                    and expected_path.endswith('/'+body)
                    and old.integer(identity, 1) and identity not in identities
                    and isinstance(generation,str) and generation and generation not in generations
                    and last['sensor_object_id'] == baseline['sensor_object_id'] == identity
                    and last['generation'] == baseline['generation'] == generation
                    and last['context']['global_physics_step'] == total
                    and last['context']['physics_clock'][0] == total+2
                    and old.finite(last['context']['physics_clock'][1], lower=0)
                    and dtype in ('float32','float64') and device == 'cuda:0'
                    and current['shape'] == last_update['shape'] == [1]
                    and current['finite'] is True and last_update['finite'] is True
                    and last_update['dtype'] == dtype and last_update['device'] == device
                    and baseline['current']['dtype'] == dtype and baseline['current']['device'] == device
                    and current['value'] == last_update['value'] and last['outdated']['value'] is False
                    and last['read_state']['force'] == last['read_state']['clock'] == 'READ'
                    and all(checks.get(k) is True for k in ('sensor_initialized','sensor_identity','mapping',
                        'force_shape','force_finite','force_device','clock_metadata','call_mode','time','force_threshold'))
                    and time_check.get('passed') is True
                    and old.finite(diag['max_force_n'], lower=0, upper=.1))
                identities.add(identity); generations.add(generation)
                valid &= covered
                minimum = min(minimum, diag['advance_pass_count'])
                bounds = diag['boundary_samples']; shadows = diag['first_shadow_disagreements']
                def crossed(label):
                    rows = bounds.get(label, [])
                    return bool(rows and all(s.get('passed') is True for s in rows)
                        and min(s['current']['value'] for s in rows) < float(label)
                        and max(s['current']['value'] for s in rows) > float(label))
                boundary32, boundary64 = crossed('32'), crossed('64')
                shadow = shadows.get('old_reject_new_accept')
                divergence = bool(shadow and shadow.get('passed') is True
                    and shadow.get('time_validation', {}).get('old_shadow_pass') is False
                    and shadow.get('time_validation', {}).get('passed') is True)
                result['sensors'].append(dict(robot_id=robot, body=body, full_coverage=covered,
                    advance_pass_count=diag['advance_pass_count'], update_call_count=diag['update_call_count'],
                    boundary_32=boundary32, boundary_64=boundary64, old_new_divergence=divergence,
                    dtype=dtype, device=device))
        result.update(sensor_count=len(result['sensors']), all_sensors_valid=valid, passed_actual_steps=minimum,
            actual_boundary_32=all(s['boundary_32'] for s in result['sensors']),
            actual_boundary_64=all(s['boundary_64'] for s in result['sensors']),
            old_new_divergence=all(s['old_new_divergence'] for s in result['sensors']))
        result['complete'] = bool(valid and result['sensor_count'] == 14 and total > 3842
            and result['actual_boundary_32'] and result['old_new_divergence']
            and (total/120 < 64.025 or result['actual_boundary_64']))
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    return result


def extend_result(entry, result, preflight):
    numeric = False
    try: numeric = numeric_contract(preflight).get('all_passed') is True
    except (OSError, ValueError, TypeError): pass
    result['contact_runtime_checks'] = contact_runtime_checks(entry)
    contact = result['contact_runtime_checks']['complete']
    business_checks = result.get('completion_checks', {})
    business = bool(business_checks and all(v for k,v in business_checks.items() if k != 'work_and_exit'))
    terminal = bool(business_checks.get('terminal_transport') is True and result.get('process_exit_pass') is True
                    and business_checks.get('work_and_exit') is True)
    result['shared_handover_runtime_pass'] = result.get('integration_runtime_pass') is True
    result.setdefault('validation_layers', {}).update(CONTACT_NUMERIC_CONTRACT='PASS' if numeric else 'FAIL',
        CONTACT_RUNTIME_FRESHNESS='PASS' if contact else ('FAIL' if entry.get('instance_setup') else 'NOT_REACHED'),
        SHARED_HANDOVER_EXECUTION='PASS' if business else ('FAIL' if entry.get('authority_claims') else 'NOT_REACHED'),
        TERMINAL_AND_SHUTDOWN='PASS' if terminal else ('FAIL' if entry.get('terminal_history') else 'NOT_REACHED'))
    result['integration_runtime_pass'] = bool(result['shared_handover_runtime_pass'] and numeric and contact)
    result['classification'] = PASS_LABEL if result['integration_runtime_pass'] else (
        'NOT_HIT' if entry.get('case_classification') == 'NOT_HIT' else FAIL_LABEL)
    if result.get('conda_pid') is None and result.get('desktop_preflight', {}).get('input_desktop_opened') is False:
        result['classification'] = 'NOT_RUN_NO_GUI'
    result['app_attempt_counted'] = app_counted(result)
    before = result.get('budget_before', {})
    result['budget_after'] = {**before, 'automatic_apps': before.get('automatic_apps', 0)+int(app_counted(result)),
        'automatic_controlled': before.get('automatic_controlled', 0)+int(result.get('controlled_attempt_counted') is True)}
    return result


def finish_result(entry, result, attempt, config_pre, source_tree, private_tree):
    # Preserve old comprehensive business, config, natural-exit, and native checks.
    # Do not expose an intermediate old-business PASS before the contact layer.
    original_writer = old.write_json
    def deferred_writer(path, value):
        if Path(path) != attempt/'supervisor_result.json': original_writer(path, value)
    try:
        old.write_json = deferred_writer
        _old_finish(entry, result, attempt, config_pre, source_tree, private_tree)
    except BaseException as exc:
        result.setdefault('supervisor_errors', []).append('final classification: '+repr(exc))
        result.update(integration_runtime_pass=False, classification=FAIL_LABEL)
    finally:
        old.write_json = original_writer
    try:
        preflight = json.loads((attempt/'preflight.json').read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        result.setdefault('supervisor_errors', []).append('final preflight: '+repr(exc))
        preflight = {}
    extend_result(entry or {}, result, preflight)
    write_json(attempt/'supervisor_result.json', result)


def acquire_run_lock():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]; kernel.CloseHandle.restype = wintypes.BOOL
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, 'Local\\IsaacLabHARL_CR12_20261009_ContactPrecision_Runtime')
    error = ctypes.get_last_error()
    if not handle: raise ctypes.WinError(error)
    if error == 183:
        kernel.CloseHandle(handle)
        raise RuntimeError('Another explicit contact attempt is still owned')
    return kernel, handle


def reanalyze(attempt, output):
    """New offline result only; never rewrite raw runtime evidence or launch App."""
    attempt, output = Path(attempt).resolve(), Path(output).resolve()
    if (attempt.parent != OUTPUT_ROOT.resolve() or output.parent != attempt
            or re.fullmatch('reanalysis_[a-zA-Z0-9_]+[.]json', output.name) is None or output.exists()):
        raise ValueError('Offline analysis needs a new explicitly named result inside its original attempt')
    files = {name: sha256(attempt/name) for name in ('result.json','supervisor_result.json','preflight.json')}
    entry = json.loads((attempt/'result.json').read_text(encoding='utf-8'))
    original = json.loads((attempt/'supervisor_result.json').read_text(encoding='utf-8'))
    result = copy.deepcopy(original)
    result['completion_checks'] = old.completion_checks(entry, result, attempt)
    result['integration_runtime_pass'] = bool(all(result['completion_checks'].values())
        and result.get('layer_checks',{}).get('level_0_config_isolation') is True
        and result.get('gui_startup_diagnostics_pass') is True and result.get('input_code_unchanged') is True)
    extend_result(entry, result, json.loads((attempt/'preflight.json').read_text(encoding='utf-8')))
    result['offline_reanalysis'] = {'created_at': now(), 'raw_inputs_sha256': files,
        'original_classification': original.get('classification'), 'tool_sha256': sha256(Path(__file__)),
        'no_app_started': True, 'no_missing_runtime_fields_fabricated': True}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2); stream.write('\n')
    if any(sha256(attempt/name) != digest for name,digest in files.items()):
        raise RuntimeError('Raw inputs changed during offline analysis')
    return result


# These are isolated imported modules; only references used by the reused helper
# change. Old files and output roots are never written or executed as entrypoints.
old.OUTPUT_ROOT, old.TASK = OUTPUT_ROOT, TASK
old.shared_preflight, old.finish_result = shared_preflight, finish_result
old.verify_pre_popen = verify_pre_popen
base.OUTPUT_ROOT, base.shared_preflight = OUTPUT_ROOT, shared_preflight
base.verify_ready_attempt = verify_ready_attempt
build_command, expected_kit_tokens = old.build_command, old.expected_kit_tokens


def main():
    global _ACTIVE_PREFLIGHT, _ACTIVE_ATTEMPT, _ACTIVE_REPAIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt-dir', type=Path, required=True)
    parser.add_argument('--integration-case', choices=(CASE,), default=CASE)
    parser.add_argument('--preflight', type=Path)
    parser.add_argument('--repair-evidence', type=Path)
    parser.add_argument('--reanalyze-to', type=Path)
    args = parser.parse_args()
    if args.reanalyze_to is not None:
        result = reanalyze(args.attempt_dir, args.reanalyze_to)
        print(json.dumps({'classification': result['classification'], 'no_app_started': True}))
        return 0 if result['integration_runtime_pass'] else 1
    if (os.name != 'nt' or Path.cwd().resolve() != REPO_ROOT
            or Path(sys.executable).resolve() != (Path(ENV_PREFIX)/'python.exe').resolve() or sys.flags.utf8_mode != 1):
        parser.error('Use approved Windows repository, harl Python and UTF8 mode')
    _ACTIVE_ATTEMPT, _ACTIVE_PREFLIGHT, _ACTIVE_REPAIR = args.attempt_dir.resolve(), args.preflight, args.repair_evidence
    kernel, lock = acquire_run_lock()
    try:
        _, preflight = shared_preflight()
        budget = budget_for_attempt(_ACTIVE_ATTEMPT, args.integration_case,
                                    preflight=preflight, repair=_ACTIVE_REPAIR)
        base.prepare_attempt(_ACTIVE_ATTEMPT)
        old.verify_pre_popen(_ACTIVE_ATTEMPT)
        return old.supervise(_ACTIVE_ATTEMPT, args.integration_case,
            'Explicit primary or evidenced local repair; no automatic retry', budget)
    finally:
        kernel.CloseHandle(lock)


if __name__ == '__main__':
    raise SystemExit(main())

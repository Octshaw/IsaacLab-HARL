"""Original two-App facts plus explicit 2026-10-11 amendment; one move/scan claim."""
from __future__ import annotations

import argparse
import hashlib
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
import struct
import subprocess
import sys
import threading
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
TASK = 'cr12_native_root_move_scan'
OUTPUT = ROOT / 'logs/scan_assignment/20261010_cr12_native_root_move_scan'
OLD_PATH = ROOT / 'logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py'
RECOVERY_PATH = ROOT / 'scripts/environments/_cr12_policy_startup_recovery.py'
SELF_PATH = Path(__file__).resolve()
MAX_APPS = 2
AMENDMENT_NAME = 'authorization_amendment_20261011.json'
AMENDMENT_ID = 'cr12_mobile_startup_recovery_20261011'
AUTHORIZATION_REQUEST_SHA256 = '70f95afdf74d4194601cd0dd607d782589924eebd6efe71be3201ba4311c64be'
STARTUP_DIAGNOSTICS = dict(enabled=True, schema='cr12_mobile_startup_diagnostics_v1',
    trace='startup_diagnostics.jsonl', settings_observer='already_loaded_carb_settings_read_only',
    window_observer='owned_pid_win32_read_only')
TRANSPORT_AMENDMENT_NAME = 'authorization_transport_hold_20261011.json'
TRANSPORT_AMENDMENT_ID = 'cr12_transport_hold_baseline_20261011'
TRANSPORT_REQUEST_SHA256 = '1ae43882cc4ea196b7360ff623800ffef8bc0dd8a8afbab37922d5d6f12cad51'
TRANSPORT_ENTRY = 'scripts/environments/run_cr12_transport_hold.py'
TRANSPORT_PROFILE = 'cr12_transport_hold_baseline_v1'
TRANSPORT_COMPLETE = 'CR12_TRANSPORT_HOLD_DIAGNOSTIC_COMPLETE'
TRANSPORT_FAILED = 'CR12_TRANSPORT_HOLD_DIAGNOSTIC_INCOMPLETE'
INTERVENTIONS = ('C0_NO_ROOT_SETTER', 'C1_FIXED_B0_SETTER')
C0_ACQUISITION_NAME = 'authorization_c0_acquisition_20261011.json'
C0_ACQUISITION_ID = 'cr12_c0_same_configuration_acquisition_20261011'
C0_ACQUISITION_KIND = 'same_configuration_c0_acquisition'
C0_ACQUISITION_REQUEST_SHA256 = '8f969c4726cfb3f45eb8dbc942783814c76cd832b8e80867aaac2c27643d26fe'
MUTEX_NAME = r'Local\IsaacLabHARL_CR12_20261010_NativeRootMoveScan'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


policy = load_module('_policy_runtime_validation_previous_predicates', OLD_PATH)
base, prepare = policy.base, policy.prepare
from run_cr12_mobile_base_scan import PROFILE_NAME, PASS, profile_manifest
ENV_PREFIX, SOURCE_CONFIG = policy.ENV_PREFIX, policy.SOURCE_CONFIG
CONDA, USD, OVERRIDES = policy.CONDA, policy.USD, policy.OVERRIDES
ENTRY = 'scripts/environments/run_cr12_mobile_base_scan.py'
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


def authorization_amendment():
    """A fixed append-only authorization, never a rewrite of original 1/2 facts."""
    path = OUTPUT / AMENDMENT_NAME
    if not path.exists():
        return None
    value = read_json(path)
    expected = dict(version=1, task=TASK, amendment_id=AMENDMENT_ID, authorized_on='2026-10-11',
        historical_maximum_apps=2, historical_actual_processes_created=1, retained_original_balance=1,
        newly_added_apps=1, maximum_new_apps=2, effective_maximum_apps=3, allowed_new_attempts=[2, 3],
        user_request_sha256=AUTHORIZATION_REQUEST_SHA256,
        purpose='instrumented_startup_diagnosis_then_original_move_scan')
    if set(value) != set(expected) | {'historical_evidence_sha256'}:
        raise ValueError('Authorization amendment fields differ')
    for key, item in expected.items():
        if type(value[key]) is not type(item) or value[key] != item:
            raise ValueError('Authorization amendment differs: ' + key)
    evidence = value['historical_evidence_sha256']
    required = {str((OUTPUT / p).resolve().relative_to(ROOT)).replace('\\', '/') for p in (
        'app_budget/attempt_01_reserved.json', 'app_budget/attempt_01_process_created.json',
        'attempt_01/preflight.json', 'attempt_01/supervisor_result.json', 'attempt_01/result.json')}
    if not isinstance(evidence, dict) or not required <= set(evidence):
        raise ValueError('Original authorization and process facts must be hash-linked')
    for name, digest in evidence.items():
        source = (ROOT / name).resolve(strict=True)
        if not source.is_relative_to(ROOT.resolve()) or sha(source) != digest:
            raise ValueError('Preserved historical evidence changed: ' + name)
    old = read_json(OUTPUT / 'app_budget/attempt_01_reserved.json')
    fact = read_json(OUTPUT / 'app_budget/attempt_01_process_created.json')
    if (old.get('maximum_apps') != MAX_APPS or old.get('attempt_index') != 1
            or fact.get('process_created') is not True or fact.get('attempt_index') != 1
            or fact.get('reservation_sha256') != sha(OUTPUT / 'app_budget/attempt_01_reserved.json')):
        raise ValueError('Amendment must retain one actual creation under the old two-App limit')
    return value


def transport_authorization_amendment():
    path = OUTPUT / TRANSPORT_AMENDMENT_NAME
    if not path.exists():
        return None
    prior = authorization_amendment()
    if prior is None:
        raise ValueError('Transport amendment requires the preserved startup amendment')
    value = read_json(path)
    expected = dict(version=1, task=TASK, amendment_id=TRANSPORT_AMENDMENT_ID, authorized_on='2026-10-11',
        historical_effective_maximum_apps=3, historical_actual_processes_created=2,
        retained_original_balance=1, newly_added_apps=1, maximum_new_apps=2,
        effective_maximum_apps=4, allowed_new_attempts=[3,4], user_request_sha256=TRANSPORT_REQUEST_SHA256,
        previous_amendment_sha256=sha(OUTPUT/AMENDMENT_NAME),
        purpose='bounded_transport_hold_root_setter_discrimination')
    if set(value) != set(expected) | {'historical_evidence_sha256'}:
        raise ValueError('Transport authorization fields differ')
    if any(type(value[k]) is not type(v) or value[k] != v for k,v in expected.items()):
        raise ValueError('Transport authorization values differ')
    evidence = value['historical_evidence_sha256']
    required = {(OUTPUT/AMENDMENT_NAME).relative_to(ROOT).as_posix()}
    for index in (1,2):
        required.update((OUTPUT/name).relative_to(ROOT).as_posix() for name in (
            f'app_budget/attempt_{index:02d}_reserved.json', f'app_budget/attempt_{index:02d}_process_created.json',
            f'attempt_{index:02d}/preflight.json',f'attempt_{index:02d}/result.json',f'attempt_{index:02d}/supervisor_result.json'))
    if not isinstance(evidence,dict) or not required <= set(evidence):
        raise ValueError('Both historical attempts and authorizations must be hash-linked')
    for name,digest in evidence.items():
        source=(ROOT/name).resolve(strict=True)
        if not source.is_relative_to(ROOT.resolve()) or sha(source)!=digest:
            raise ValueError('Preserved transport history changed: '+name)
    second=read_json(OUTPUT/'app_budget/attempt_02_reserved.json')
    fact=read_json(OUTPUT/'app_budget/attempt_02_process_created.json')
    if (second.get('maximum_apps')!=3 or second.get('attempt_index')!=2
        or second.get('authorization_amendment_sha256')!=sha(OUTPUT/AMENDMENT_NAME)
        or fact.get('process_created') is not True or fact.get('attempt_index')!=2
        or fact.get('reservation_sha256')!=sha(OUTPUT/'app_budget/attempt_02_reserved.json')):
        raise ValueError('Transport amendment must preserve the second actual process under max3')
    return value


def effective_max_apps():
    transport = transport_authorization_amendment()
    if transport is not None:
        return transport['effective_maximum_apps']
    amendment = authorization_amendment()
    return MAX_APPS if amendment is None else amendment['effective_maximum_apps']


def c0_acquisition_authorization():
    """One existing slot, expressly authorized without a fix or new observation."""
    path = OUTPUT / C0_ACQUISITION_NAME
    if not path.exists() or transport_authorization_amendment() is None:
        raise ValueError('Same-configuration C0 requires its explicit remaining-slot authorization')
    value = read_json(path)
    expected = dict(version=1, task=TASK, authorization_id=C0_ACQUISITION_ID,
        authorized_on='2026-10-11', attempt_index=4, previous_attempt=3,
        profile=TRANSPORT_PROFILE, intervention_id=INTERVENTIONS[0],
        historical_actual_processes_created=3, effective_maximum_apps=4,
        newly_added_apps=0, maximum_remaining_apps=1, allow_without_engineering_fix=True,
        allow_without_new_observation=True, same_configuration_required=True,
        user_request_sha256=C0_ACQUISITION_REQUEST_SHA256,
        previous_transport_authorization_sha256=sha(OUTPUT / TRANSPORT_AMENDMENT_NAME))
    if (set(value) != set(expected) | {'historical_evidence_sha256'}
            or any(type(value[k]) is not type(v) or value[k] != v for k,v in expected.items())):
        raise ValueError('C0 acquisition authorization fields or values differ')
    evidence = value['historical_evidence_sha256']
    names = (TRANSPORT_AMENDMENT_NAME, 'attempt_03/preflight.json', 'attempt_03/result.json',
        'attempt_03/supervisor_result.json', 'app_budget/attempt_03_reserved.json',
        'app_budget/attempt_03_process_created.json')
    required = {(OUTPUT / name).relative_to(ROOT).as_posix() for name in names}
    if not isinstance(evidence, dict) or not required <= set(evidence):
        raise ValueError('C0 acquisition must preserve the actual third attempt and its budget')
    for name,digest in evidence.items():
        source = (ROOT / name).resolve(strict=True)
        if not source.is_relative_to(ROOT.resolve()) or sha(source) != digest:
            raise ValueError('C0 acquisition history changed: ' + name)
    return value


def validate_c0_acquisition_inputs(frozen, index):
    c0_acquisition_authorization()
    name = (OUTPUT / C0_ACQUISITION_NAME).relative_to(ROOT).as_posix()
    if (type(index) is not int or index != 4
            or frozen.get('transport_diagnostic', {}).get('intervention_id') != INTERVENTIONS[0]
            or frozen.get('c0_acquisition_authorization_sha256') != sha(OUTPUT / C0_ACQUISITION_NAME)
            or frozen.get('direct_input_sha256', {}).get(name) != sha(OUTPUT / C0_ACQUISITION_NAME)):
        raise ValueError('C0 acquisition is bound only to attempt_04 and its frozen authorization')
    prior = read_json(OUTPUT / 'attempt_03/preflight.json')
    for key in ('python', 'profile', 'path_preflight', 'startup_recovery', 'startup_diagnostics',
                'transport_diagnostic', 'installed_source_sha256'):
        if key not in prior or key not in frozen or frozen[key] != prior[key]:
            raise ValueError('Same-configuration C0 input differs: ' + key)
    if sha(SOURCE_CONFIG) != prior['source_config_before']['sha256']:
        raise ValueError('Same-configuration C0 original user configuration changed')
    if ('private_config_sha256' in frozen
            and frozen['private_config_sha256'] != prior['private_config_sha256']):
        raise ValueError('Same-configuration C0 private configuration bytes changed')
    # Only authorization plumbing and historical navigation may differ in old inputs.
    exceptions = {'scripts/environments/supervise_cr12_mobile_base_scan.py',
        'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/TASK_PROGRESS.md',
        'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/REPORT_INDEX.md'}
    current = frozen['direct_input_sha256']
    if (not set(prior['direct_input_sha256']) <= set(current)
            or any(current[name] != digest for name,digest in prior['direct_input_sha256'].items()
                   if name not in exceptions)):
        raise ValueError('Same-configuration C0 changed or omitted a protected input')
    if any(name.startswith(('scripts/', 'source/')) and not name.startswith('source/isaaclab_tasks/test/')
           for name in set(current) - set(prior['direct_input_sha256'])):
        raise ValueError('Same-configuration C0 cannot add an execution input')


def attempt_path(index):
    if type(index) is not int or not 1 <= index <= effective_max_apps():
        raise ValueError('Attempt exceeds the fixed task authorization')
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
    amendment = authorization_amendment()
    transport = transport_authorization_amendment()
    maximum = 4 if transport is not None else MAX_APPS if amendment is None else amendment['effective_maximum_apps']
    directory = OUTPUT / 'app_budget'
    allowed = {f'attempt_{i:02d}_{kind}.json' for i in range(1, maximum+1)
               for kind in ('reserved', 'process_created', 'no_process_created')}
    if directory.exists() and any(p.name not in allowed for p in directory.glob('attempt_*.json')):
        raise ValueError('Unexpected or out-of-budget task ledger record')
    rows = []
    for index in range(1, maximum + 1):
        reservation = budget_file(index, 'reserved')
        created, absent = (budget_file(index, kind) for kind in ('process_created', 'no_process_created'))
        if not reservation.exists():
            if created.exists() or absent.exists():
                raise ValueError('Process fact lacks its task reservation')
            continue
        row = read_json(reservation)
        if (row.get('task') != TASK or type(row.get('attempt_index')) is not int
                or row['attempt_index'] != index or type(row.get('maximum_apps')) is not int
                or row['maximum_apps'] != (4 if transport is not None and index>=3 else
                                           MAX_APPS if index==1 or amendment is None else 3)
                or Path(row.get('attempt', '')).resolve() != attempt_path(index).resolve()
                or not re.fullmatch(r'[0-9a-f]{64}', row.get('preflight_sha256', ''))):
            raise ValueError('Invalid task budget reservation')
        if amendment is not None and index >= 2 and row.get('authorization_amendment_sha256') != sha(OUTPUT / AMENDMENT_NAME):
            raise ValueError('New reservation is not bound to this authorization amendment')
        if transport is not None and index>=3 and row.get('transport_authorization_amendment_sha256')!=sha(OUTPUT/TRANSPORT_AMENDMENT_NAME):
            raise ValueError('Diagnostic reservation is not bound to the transport authorization')
        if 'c0_acquisition_authorization_sha256' in row:
            c0_acquisition_authorization()
            if index != 4 or row['c0_acquisition_authorization_sha256'] != sha(OUTPUT / C0_ACQUISITION_NAME):
                raise ValueError('Remaining-slot C0 reservation authorization differs')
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
    return {'task': TASK, 'maximum_apps': maximum, 'historical_maximum_apps': MAX_APPS,
            'authorization_amendment_id': None if amendment is None else AMENDMENT_ID,
            'transport_authorization_amendment_id': None if transport is None else TRANSPORT_AMENDMENT_ID,
            'reserved_attempts': len(rows),
            'actual_processes_created': sum(row['creation_state'] == 'CREATED' for row in rows),
            'actual_new_processes_created': sum(row['creation_state'] == 'CREATED' and row['attempt_index'] >= 2 for row in rows),
            'actual_diagnostic_processes_created': sum(row['creation_state'] == 'CREATED' and row['attempt_index'] >= 3 for row in rows),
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


def validate_attempt_intent(frozen, index):
    """Bound new observation to changed frozen inputs and the prior immutable failure."""
    amendment = authorization_amendment()
    if amendment is None or index not in (2, 3):
        raise ValueError('New diagnostic intent requires the explicit 2026-10-11 amendment')
    if frozen.get('authorization_amendment_sha256') != sha(OUTPUT / AMENDMENT_NAME):
        raise ValueError('Attempt is not bound to the current amendment')
    if frozen.get('startup_diagnostics') != STARTUP_DIAGNOSTICS:
        raise ValueError('Exact opt-in startup/window diagnosis manifest is required')
    intent = frozen.get('attempt_intent', {})
    if (intent.get('kind') not in ('instrumented_diagnostic', 'local_engineering_fix')
            or type(intent.get('previous_attempt')) is not int or intent['previous_attempt'] != index-1
            or intent.get('continue_original_business') is not True):
        raise ValueError('Attempt intent must continue the original business in this App')
    for key in ('new_evidence_objectives', 'unresolved_explanations', 'distinguishability', 'observation_ids'):
        values = intent.get(key)
        if (not isinstance(values, list) or not values or any(type(x) is not str or not x.strip() for x in values)
                or len(set(values)) != len(values)):
            raise ValueError('Nonempty distinct intent descriptions are required: ' + key)
    evidence = intent.get('prior_evidence_sha256', {})
    required = {(OUTPUT / f'attempt_{index-1:02d}' / name).relative_to(ROOT).as_posix()
                for name in ('result.json', 'supervisor_result.json', 'console.log')}
    if not isinstance(evidence, dict) or not required <= set(evidence):
        raise ValueError('Intent must cite the immediately prior raw failure and console')
    for name, digest in evidence.items():
        path = (ROOT/name).resolve(strict=True)
        if not path.is_relative_to(OUTPUT.resolve()) or sha(path) != digest:
            raise ValueError('Prior evidence changed: ' + name)
    prior = read_json(OUTPUT / f'attempt_{index-1:02d}/preflight.json')
    changed = intent.get('changed_input_paths')
    if (not isinstance(changed, list) or not changed or len(set(changed)) != len(changed)
            or any(type(name) is not str or name not in frozen['direct_input_sha256']
                or frozen['direct_input_sha256'][name] == prior['direct_input_sha256'].get(name) for name in changed)):
        raise ValueError('A diagnostic/fix needs an actual changed frozen implementation input')
    for name in changed:
        source = (ROOT/name).resolve(strict=True)
        if not source.is_relative_to(ROOT) or sha(source) != frozen['direct_input_sha256'][name]:
            raise ValueError('Changed implementation input differs: ' + name)
    if intent['kind'] == 'local_engineering_fix':
        if type(intent.get('local_fix_evidence')) is not str or not intent['local_fix_evidence'].strip():
            raise ValueError('Local fix must state the concrete prior evidence')
    elif index == 3:
        old_ids = prior.get('attempt_intent', {}).get('observation_ids')
        if (not isinstance(old_ids, list) or not set(intent['observation_ids'])-set(old_ids)
                or not isinstance(intent.get('newly_identified_missing_observations'), list)
                or not intent['newly_identified_missing_observations']
                or any(type(x) is not str or not x.strip() for x in intent['newly_identified_missing_observations'])):
            raise ValueError('Attempt 3 requires a newly identified, distinct discriminating observation')
    return intent


def check_frozen(frozen, index):
    from run_cr12_mobile_base_scan import validate_frozen_inputs
    validate_frozen_inputs(frozen, ROOT)
    if frozen.get('task') != TASK or type(frozen.get('attempt_index')) is not int or frozen['attempt_index'] != index:
        raise ValueError('Frozen task/attempt identity differs')
    required = {ENTRY, SELF_PATH.relative_to(ROOT).as_posix(), RECOVERY_PATH.relative_to(ROOT).as_posix(),
        OLD_PATH.relative_to(ROOT).as_posix(), policy.HELPER_PATH.relative_to(ROOT).as_posix(),
        policy.PREPARE_PATH.relative_to(ROOT).as_posix(),
        'scripts/environments/_cr12_mobile_base.py', 'scripts/environments/_cr12_mobile_base_profile.py',
        'scripts/environments/_cr12_mobile_native.py', 'scripts/environments/_cr12_lifecycle_host.py',
        'scripts/environments/_cr12_mobile_execution.py',
        'scripts/environments/_cr12_scan_executor.py', 'scripts/environments/run_cr12_single_view_capture.py'}
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing actual execution/supervision input hashes')
    if not isinstance(frozen.get('installed_source_sha256'), dict) or not frozen['installed_source_sha256']:
        raise ValueError('Installed native API source hashes are required')
    assets = [p for p in frozen['direct_input_sha256'] if p.startswith(
        'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/')]
    if len(assets) != 29:
        raise ValueError('All 29 original CR12 asset files must be protected')
    reason = frozen.get('retry_reason', {})
    diagnostic = transport_authorization_amendment() is not None and index>=3
    amended = index >= 2 and authorization_amendment() is not None
    kind = validate_transport_intent(frozen,index) if diagnostic else validate_attempt_intent(frozen, index)['kind'] if amended else (
        'initial_move_scan' if index == 1 else 'local_engineering_fix')
    if amended:
        extra = {(OUTPUT / AMENDMENT_NAME).relative_to(ROOT).as_posix(),
            'scripts/environments/_cr12_mobile_startup_diagnostics.py',
            'scripts/environments/_cr12_mobile_window_observer.py'}
        if not extra <= set(frozen['direct_input_sha256']):
            raise ValueError('Amended execution must freeze authorization and both observation helpers')
    if diagnostic:
        required_diagnostic={TRANSPORT_ENTRY,'scripts/environments/_cr12_transport_hold.py',
            'scripts/environments/_cr12_transport_hold_analysis.py',
            (OUTPUT/TRANSPORT_AMENDMENT_NAME).relative_to(ROOT).as_posix()}
        if not required_diagnostic<=set(frozen['direct_input_sha256']):
            raise ValueError('Diagnostic entry/profile/authorization must be frozen')
    if (reason.get('kind') != kind or type(reason.get('previous_attempt')) is not int
            or reason['previous_attempt'] != index-1 or not isinstance(reason.get('summary'), str)
            or not reason['summary'].strip() or not isinstance(reason.get('evidence_sha256'), dict)
            or not reason['evidence_sha256']):
        raise ValueError('Concrete, frozen initial/retry evidence is required')
    for name, digest in reason['evidence_sha256'].items():
        path = (ROOT/name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or sha(path) != digest:
            raise ValueError('Retry evidence changed: '+name)


def retry_admission(index, frozen):
    status = budget_status()
    if status['reserved_attempts'] >= status['maximum_apps'] or status['unknown_creation_attempts']:
        raise RuntimeError('Task App slots exhausted or a process creation remains unresolved')
    if status['reserved_attempts'] != index-1:
        raise RuntimeError('Attempt must follow the one task-wide budget sequence')
    if index == 1:
        return status
    if transport_authorization_amendment() is not None and index>=3:
        return transport_retry_admission(index,frozen,status)
    if authorization_amendment() is not None:
        return amended_retry_admission(index, frozen, status)
    folder = attempt_path(1)
    result = read_json(folder/'supervisor_result.json')
    entry = read_json(folder/'result.json') if (folder/'result.json').exists() else {}
    if (result.get('integration_runtime_pass') is True or result.get('classification') == PASS
            or entry.get('case_work_pass') is True or entry.get('business_execution_pass') is True
            or any(r.get('outcome') == 'completed' for r in entry.get('authority_deliveries', []))):
        raise RuntimeError('Completed business must not be repeated to repair supervisor classification')
    if result.get('all_owned_processes_exited') is not True or result.get('remaining_owned_pids') != []:
        raise RuntimeError('Previous owned tree is not confirmed closed')
    if (result.get('timed_out') is not False or result.get('termination_requested') is not False
            or result.get('native_fault_evidence') != []):
        raise RuntimeError('Native fault or unsafe timeout/termination is not an ordinary retry')
    failures = entry.get('failures', []) + entry.get('secondary_failures', [])
    ordinary = {'TypeError', 'ValueError', 'KeyError', 'AttributeError', 'ImportError', 'ModuleNotFoundError',
                'NameError', 'UnboundLocalError', 'FileNotFoundError', 'PermissionError', 'UnicodeEncodeError'}
    if not failures or any(r.get('type') not in ordinary for r in failures):
        raise RuntimeError('A native/guard/mechanism outcome cannot be relabelled as an engineering retry')
    prior = read_json(folder/'preflight.json')
    reason = frozen['retry_reason']
    changed = {name for name, digest in frozen['direct_input_sha256'].items()
               if prior['direct_input_sha256'].get(name) != digest}
    claimed = reason.get('changed_input_paths')
    if (reason.get('kind') != 'local_engineering_fix' or reason.get('cpu_checks_passed') is not True
            or not isinstance(claimed, list) or not claimed or any(name not in changed for name in claimed)
            or reason.get('previous_failure_sha256') != sha(folder/'result.json')
            or frozen['profile'] != prior['profile'] or frozen['path_preflight'] != prior['path_preflight']):
        raise RuntimeError('Retry requires exact failed evidence, a local tested fix and unchanged route/profile')
    return status


def validate_transport_intent(frozen,index):
    if index not in (3,4) or transport_authorization_amendment() is None:
        raise ValueError('Transport diagnosis requires its cumulative4 authorization')
    if (frozen.get('transport_authorization_amendment_sha256')!=sha(OUTPUT/TRANSPORT_AMENDMENT_NAME)
        or frozen.get('authorization_amendment_sha256')!=sha(OUTPUT/AMENDMENT_NAME)
        or frozen.get('startup_diagnostics')!=STARTUP_DIAGNOSTICS or frozen.get('cpu_checks_passed') is not True):
        raise ValueError('Frozen diagnosis lacks authorization or startup/CPU qualification')
    profile=frozen.get('transport_diagnostic',{})
    expected=dict(profile=TRANSPORT_PROFILE,stationary_root_pose_wxyz=[0.,0.,.053,1.,0.,0.,0.],
        maximum_business_ticks=120,warm_ticks=2,tree_timeout_seconds=900,constructor_timeout_seconds=180)
    if (set(profile)!=set(expected)|{'intervention_id','comparison_contract'}
        or any(profile.get(key)!=value for key,value in expected.items())
        or profile.get('intervention_id') not in INTERVENTIONS
        or not isinstance(profile.get('comparison_contract'),dict) or not profile['comparison_contract']):
        raise ValueError('Frozen stationary intervention/limits/comparison contract differ')
    from _cr12_transport_hold_analysis import validate_comparison_contract
    validate_comparison_contract(profile['comparison_contract'])
    intervention=profile['intervention_id']
    if index==3 and intervention!=INTERVENTIONS[0]:
        raise ValueError('First new App must perform C0 without business root setters')
    reason=frozen.get('retry_reason',{})
    allowed=('transport_hold_baseline',) if index==3 else (
        ('conditional_fixed_setter',) if intervention==INTERVENTIONS[1] else
        ('local_engineering_fix','instrumented_diagnostic',C0_ACQUISITION_KIND))
    if reason.get('kind') not in allowed:
        raise ValueError('Frozen diagnostic branch reason is not authorized')
    if reason['kind'] == C0_ACQUISITION_KIND:
        validate_c0_acquisition_inputs(frozen, index)
    original=read_json(OUTPUT/'attempt_02/preflight.json')
    if frozen.get('profile')!=original['profile'] or frozen.get('path_preflight')!=original['path_preflight']:
        raise ValueError('Original mobile profile/task capacity/path evidence must remain unchanged')
    protected={name for name in original['direct_input_sha256'] if '/assets/rokeaCR12/' in name
        or name.endswith('/_cr12_pose_control.py') or name.endswith('/_cr12_scan_executor.py')
        or name.endswith('/_cr12_mobile_base_profile.py')
        or '/scan_mobile_manipulator/assignment_' in name}
    if any(frozen['direct_input_sha256'].get(name)!=original['direct_input_sha256'][name] for name in protected):
        raise ValueError('Original control mathematics, assets or canonical authority inputs changed')
    return reason['kind']


def transport_retry_admission(index,frozen,status):
    kind=validate_transport_intent(frozen,index)
    prior_folder=OUTPUT/f'attempt_{index-1:02d}'
    previous=read_json(prior_folder/'supervisor_result.json')
    entry=read_json(prior_folder/'result.json')
    if (previous.get('all_owned_processes_exited') is not True or previous.get('remaining_owned_pids')!=[]
        or previous.get('timed_out') is not False or previous.get('termination_requested') is not False
        or previous.get('console_drain_complete') is not True or previous.get('supervisor_errors')!=[]):
        raise RuntimeError('The immediately preceding owned tree did not close cleanly')
    if index==3:
        # The new user instruction explicitly authorizes C0 after the preserved H0 physical stop.
        if status['actual_processes_created']!=2:
            raise RuntimeError('C0 requires the preserved two historical process creations')
        return status
    prior=read_json(prior_folder/'preflight.json')
    if prior.get('transport_diagnostic',{}).get('intervention_id')!=INTERVENTIONS[0]:
        raise RuntimeError('No further App after C1 or a foreign prior case')
    diagnostic=entry.get('transport_diagnostic',{})
    current_intervention=frozen['transport_diagnostic']['intervention_id']
    if kind == C0_ACQUISITION_KIND:
        if (status.get('maximum_apps') != 4 or status.get('actual_processes_created') != 3
                or status.get('reserved_attempts') != 3 or status.get('unknown_creation_attempts') != 0
                or 'app_ready' in previous.get('stage_names', []) or previous.get('app_ready_event') is not None
                or type(entry.get('completed_physics_steps')) is not int or entry['completed_physics_steps'] != 0
                or entry.get('controlled_step_attempted') is not False or entry.get('authority_claims')
                or entry.get('authority_deliveries') or 'transport_diagnostic' in entry
                or (prior_folder / 'transport_hold_ticks.jsonl').exists()):
            raise RuntimeError('Remaining-slot C0 requires exactly three Apps and no prior C0 physical evidence')
        return status
    if current_intervention==INTERVENTIONS[1]:
        checks=transport_completion_checks(entry,previous,prior_folder)
        comparison=diagnostic.get('initial_comparability',{})
        if (kind!='conditional_fixed_setter' or diagnostic.get('stop_reason')!='WINDOW_COMPLETE'
            or diagnostic.get('transport_constraint_pass') is not True
            or diagnostic.get('completed_business_ticks')!=120
            or not checks or not all(value is True for value in checks.values())
            or comparison.get('available_observations_match') is not True
            or diagnostic.get('profile')!=TRANSPORT_PROFILE
            or frozen['transport_diagnostic']['comparison_contract']!=prior['transport_diagnostic']['comparison_contract']):
            raise RuntimeError('C1 requires an independently valid comparable 120-tick C0 pass')
        return status
    if diagnostic.get('stop_reason') in ('WINDOW_COMPLETE','TRANSPORT_GUARD','OTHER_PHYSICAL_GUARD'):
        raise RuntimeError('A completed window or physical guard stop cannot be retried to change its outcome')
    ordinary={'TypeError','ValueError','KeyError','AttributeError','ImportError','ModuleNotFoundError',
        'NameError','UnboundLocalError','FileNotFoundError','PermissionError','UnicodeEncodeError'}
    failures=entry.get('failures',[])
    startup_only=('app_ready' not in previous.get('stage_names',[]) and entry.get('completed_physics_steps',0)==0
        and entry.get('controlled_step_attempted',False) is False and not entry.get('authority_claims'))
    engineering=bool(failures and all(row.get('type') in ordinary for row in failures)
        and diagnostic.get('stop_reason')=='ENGINEERING_ERROR')
    if not (startup_only or engineering):
        raise RuntimeError('Only an evidenced startup/ordinary engineering failure permits a replacement C0')
    reason=frozen['retry_reason']
    changed=reason.get('changed_input_paths')
    if (not isinstance(changed,list) or not changed
        or any(name not in frozen['direct_input_sha256'] or frozen['direct_input_sha256'][name]
               ==prior['direct_input_sha256'].get(name) for name in changed)
        or reason.get('previous_failure_sha256')!=sha(prior_folder/'result.json')
        or reason.get('cpu_checks_passed') is not True):
        raise RuntimeError('Replacement C0 requires prior failure hash and affected CPU-tested changed inputs')
    if kind=='instrumented_diagnostic' and (not startup_only or not reason.get('new_evidence_objectives')):
        raise RuntimeError('Startup retry requires a genuinely new discriminating observation objective')
    return status


def amended_retry_admission(index, frozen, status):
    intent = validate_attempt_intent(frozen, index)
    original = read_json(OUTPUT / 'attempt_01/preflight.json')
    if frozen['profile'] != original['profile'] or frozen['path_preflight'] != original['path_preflight']:
        raise RuntimeError('Startup amendment does not alter the original route or profile')
    protected = {'scripts/environments/_cr12_mobile_base_profile.py', 'scripts/environments/_cr12_mobile_base.py',
        'scripts/environments/_cr12_mobile_native.py', 'scripts/environments/_cr12_mobile_execution.py'}
    protected.update(name for name in original['direct_input_sha256'] if '/assets/rokeaCR12/' in name
        or '/assignment_' in name and any(k in name for k in ('authority', 'schema', 'reward')))
    if any(frozen['direct_input_sha256'].get(name) != original['direct_input_sha256'].get(name) for name in protected):
        raise RuntimeError('Original mobile/authority/schema/reward/asset inputs cannot change under startup diagnosis')
    for previous in range(1, index):
        folder = OUTPUT / f'attempt_{previous:02d}'
        result, entry = read_json(folder/'supervisor_result.json'), read_json(folder/'result.json')
        if (result.get('integration_runtime_pass') is True or result.get('classification') == PASS
                or entry.get('case_work_pass') is True or entry.get('business_execution_pass') is True
                or any(r.get('outcome') == 'completed' for r in entry.get('authority_deliveries', []))):
            raise RuntimeError('Successful business or committed C must not be repeated for supervision or startup repeatability')
        if (result.get('all_owned_processes_exited') is not True or result.get('remaining_owned_pids') != []
                or result.get('console_drain_complete') is not True or result.get('supervisor_errors') != []
                or result.get('timed_out') is not False or result.get('termination_requested') is not False):
            raise RuntimeError('Prior owned tree/diagnostics did not close cleanly')
        if previous != index-1:
            continue
        stages = result.get('stage_names', [])
        startup_only = ('app_constructor_begin' in stages and 'app_ready' not in stages
            and entry.get('completed_physics_steps') == 0 and entry.get('controlled_step_attempted') is False
            and not entry.get('host_summary') and not entry.get('initialization')
            and not entry.get('authority_claims') and not entry.get('authority_deliveries')
            and not (folder/'mobile_native_ticks.jsonl').exists())
        if not startup_only:
            # Do not reinterpret a real mechanism/frame/collision/FD rejection as
            # an observation opportunity. Future concrete API fixes need their own
            # narrow, source-supported admission rather than a RuntimeError bypass.
            raise RuntimeError('This diagnostic admission is limited to startup-only failures; physical failures must stop')
        if intent['kind'] == 'instrumented_diagnostic' and not frozen.get('cpu_checks_passed') is True:
            raise RuntimeError('New instrumentation must pass its affected CPU checks')
    return status


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _vector(value, length):
    return isinstance(value, list) and len(value) == length and all(finite_number(x) for x in value)


def _norm(values):
    return math.sqrt(sum(x*x for x in values))


def _pose_error(a, b):
    if not _vector(a, 7) or not _vector(b, 7):
        raise ValueError('Finite xyz/wxyz poses required')
    if abs(_norm(a[3:])-1.) > 1e-5 or abs(_norm(b[3:])-1.) > 1e-5:
        raise ValueError('Unit pose quaternions required')
    dot = abs(sum(x*y for x,y in zip(a[3:], b[3:])) / (_norm(a[3:])*_norm(b[3:])))
    return _norm([x-y for x,y in zip(a[:3], b[:3])]), 2*math.acos(min(1., dot))


def _reference_pose(tick):
    u = min(tick, 720)/720
    s = 10*u**3-15*u**4+6*u**5
    angle = math.pi/12*s
    return [.3*s, 0., .053, math.cos(angle/2), 0., 0., math.sin(angle/2)]


def _motion_limits(thresholds):
    return dict(base_linear_speed_mps=thresholds['base_linear_speed_mps']+thresholds['native_linear_velocity_resolution_mps'],
        base_angular_speed_rps=thresholds['base_angular_speed_rps']+thresholds['native_angular_velocity_resolution_rps'],
        base_translation_increment_m=thresholds['base_linear_speed_mps']/120+2*thresholds['native_pose_resolution_m'],
        base_rotation_increment_rad=thresholds['base_angular_speed_rps']/120+2*thresholds['native_rotation_resolution_rad'],
        base_linear_acceleration_mps2=thresholds['base_linear_acceleration_mps2']+thresholds['native_linear_acceleration_allowance_mps2'],
        base_angular_acceleration_rps2=thresholds['base_angular_acceleration_rps2']+thresholds['native_angular_acceleration_allowance_rps2'])


def _raw_native_valid(rows, initial, limits):
    """A prefix may pass independently; a malformed/failed later row cannot pass this check."""
    try:
        if not rows: return False
        for i,row in enumerate(rows,1):
            previous=initial if i==1 else rows[i-2]['actual_root_pose_wxyz']
            actual=row['actual_root_pose_wxyz']
            pose_error=_pose_error(actual,_reference_pose(i))
            command_error=_pose_error(row['command_root_pose_wxyz'],_reference_pose(i))
            increment=_pose_error(actual,previous)
            velocity=row['root_link_velocity_w']
            interval=row['interval_twist_w']
            if not (type(row['business_step']) is int and row['business_step']==i
                and row['checks_passed'] is True and row['native_source']=='independent_native_getters'
                and row['mode']==('NAVIGATING' if i<=720 else 'NO_ROOT_WRITE')
                and row['write_calls']==row['navigation_tick']==min(i,720)
                and type(row['clock'][0]) is int and row['clock'][0]==rows[0]['clock'][0]+i-1
                and finite_number(row['clock'][1]) and abs(row['clock'][1]-rows[0]['clock'][1]-(i-1)/120)<1e-6
                and pose_error[0]<=.0005 and pose_error[1]<=.001
                and command_error[0]<=1e-10 and command_error[1]<=1e-7
                and _vector(velocity,6) and _vector(interval,6)
                and finite_number(row['fd_linear_error_mps']) and 0<=row['fd_linear_error_mps']<=.0017
                and finite_number(row['fd_angular_error_rps']) and 0<=row['fd_angular_error_rps']<=.0025
                and abs(_norm([x-y for x,y in zip(velocity[:3],interval[:3])])-row['fd_linear_error_mps'])<1e-8
                and abs(_norm([x-y for x,y in zip(velocity[3:],interval[3:])])-row['fd_angular_error_rps'])<1e-8
                and all(abs((actual[k]-previous[k])*120-interval[k])<1e-8 for k in range(3))
                and abs(_norm(interval[3:])/120-increment[1])<1e-7
                and all(finite_number(row[k]) and 0<=row[k]<=limit for k,limit in limits.items())
                and abs(row['base_linear_speed_mps']-_norm(velocity[:3]))<1e-8
                and abs(row['base_angular_speed_rps']-_norm(velocity[3:]))<1e-8
                and abs(row['base_translation_increment_m']-increment[0])<1e-8
                and abs(row['base_rotation_increment_rad']-increment[1])<1e-7): return False
            if i>1:
                prior_velocity=rows[i-2]['root_link_velocity_w']
                if (abs(row['base_linear_acceleration_mps2']-_norm([x-y for x,y in zip(velocity[:3],prior_velocity[:3])])*120)>1e-8
                    or abs(row['base_angular_acceleration_rps2']-_norm([x-y for x,y in zip(velocity[3:],prior_velocity[3:])])*120)>1e-8):return False
            if i<=840 and not (_vector(row['q'],6) and _vector(row['q_cmd'],6) and _vector(row['dq_cmd'],6)
                and max(map(abs,row['q']))<=math.radians(.1) and max(map(abs,row['dq_cmd']))<=.15
                and max(abs(x-y) for x,y in zip(row['q_cmd'],rows[i-2]['q_cmd'] if i>1 else [0.]*6))<=.00125+1e-10):return False
            if 720<=i<=840 and (_norm(velocity[:3])>.0001 or _norm(velocity[3:])>.0001):return False
        return True
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError):return False


def mobile_checks(entry, attempt):
    """Numeric witnesses are post-physics data; these checks never execute a model."""
    checks = {key: False for key in ('A_native_mechanism', 'A_native_consistency',
        'B_navigation_and_measured_hold', 'B_fixed_goal_and_identity', 'C_navigation_camera_off')}
    try:
        execution, ticks = entry['mobile_execution'], entry['completed_physics_steps']
        native, provider = execution['native'], execution['native']['provider']
        if type(ticks) is not int or not 0 < ticks <= 4320:
            return checks
        path = Path(execution['raw_path']).resolve()
        if path != (attempt/'mobile_native_ticks.jsonl').resolve():
            return checks
        rows = [read_json_line(line) for line in path.read_text(encoding='utf-8').splitlines()]
        from _cr12_mobile_native import THRESHOLDS, WRITE_API, GETTERS
        identity = provider['identity']
        counts = native['check_counts']
        metric_limits = {key: THRESHOLDS[key] for key in ('root_body_position_m', 'root_body_rotation_rad',
            'fk_position_m', 'fk_rotation_rad', 'jacobian_max_abs', 'instantaneous_twist_max_abs',
            'position_tracking_m', 'rotation_tracking_rad', 'fd_linear_mps', 'fd_angular_rps')}
        metric_limits['root_body_twist_max_abs'] = 1e-4
        motion_limits=_motion_limits(THRESHOLDS)
        metric_limits.update(motion_limits)
        initial = native['initial_root_pose_wxyz']
        checks['A_native_consistency'] = bool(native['write_api'] == WRITE_API
            and native['thresholds'] == THRESHOLDS
            and len(rows)==ticks and _raw_native_valid(rows,initial,motion_limits)
            and native['root_write_attempts'] == native['root_write_calls'] == min(ticks,720)
            and native['root_velocity_writes'] == native['joint_state_writes'] == native['physics_step_calls'] == 0
            and native['observations'] == ticks and native['hold_no_write_checks'] == max(0,ticks-720)
            and native['first_failure'] is None and native['poisoned'] is False and native['pending_command'] is False
            and set(counts) == {'clock', 'identity', 'root_body', 'fk', 'jacobian',
                'instantaneous_twist', 'root_tracking', 'root_interval_velocity',
                'base_native_speed','base_actual_increment','base_native_acceleration'}
            and all(counts[k] == ticks for k in ('clock', 'root_tracking', 'root_interval_velocity',
                'base_native_speed','base_actual_increment','base_native_acceleration'))
            and all(counts[k] == ticks+1 for k in ('identity', 'root_body', 'fk', 'jacobian', 'instantaneous_twist'))
            and set(native['maxima']) == set(metric_limits)
            and all(finite_number(native['maxima'][k]) and 0 <= native['maxima'][k] <= limit for k,limit in metric_limits.items())
            and provider['device'] == 'cuda:0' and provider['native_reads'] == provider['read_attempts'] == ticks+1
            and provider['synchronization_calls'] == ticks+1 and provider['synchronization_advances_clock'] is False
            and set(provider['getter_calls']) == set(GETTERS)
            and all(n == ticks+1 for n in provider['getter_calls'].values())
            and identity['fixed_base'] is True and identity['body_count'] == 7 and identity['joint_count'] == 6
            and identity['collider_count'] == 10 and len(set(identity['body_paths'])) == 7
            and len(set(identity['joint_paths'])) == 6 and len(identity['root_paths']) == 1
            and len(identity['colliders']) == len({r[0] for r in identity['colliders']}) == 10
            and sorted(identity['body_indices']) == list(range(7)) and sorted(identity['joint_indices']) == list(range(6)))
        if len(rows)<120:return checks
        initial_error = _pose_error(initial, _reference_pose(0))
        window = native['mechanism_window']
        expected = _pose_error(_reference_pose(120), _reference_pose(0))
        measured = _pose_error(rows[119]['actual_root_pose_wxyz'], initial)
        checks['A_native_mechanism'] = bool(_raw_native_valid(rows[:120],initial,motion_limits)
            and initial_error[0] <= .0005 and initial_error[1] <= .001
            and window['completed'] is True and window['ticks'] == window['raw_row_count'] == native['mechanism_window_raw_count'] == 120
            and abs(window['expected_translation_m']-expected[0]) < 1e-8
            and abs(window['expected_rotation_rad']-expected[1]) < 1e-7
            and abs(window['measured_translation_m']-measured[0]) < 1e-8
            and abs(window['measured_rotation_rad']-measured[1]) < 1e-7
            and measured[0] >= expected[0]-.001 and measured[1] >= expected[1]-.002
            and execution['mechanism_window']['passed'] is True
            and all(set(r['body_link_poses']) == {'agv', 'link_1', 'link_2', 'link_3', 'link_4', 'link_5', 'link_6'}
                and all(_vector(v, 7) for v in r['body_link_poses'].values())
                and len(r['body_com_velocity_w']) == len(r['body_link_velocity_w']) == 7
                and all(_vector(v, 6) for v in r['body_com_velocity_w']+r['body_link_velocity_w']) for r in rows[:120]))
        if len(rows)<840:return checks
        hold = execution['base_hold']
        checks['B_navigation_and_measured_hold'] = bool(_raw_native_valid(rows[:840],initial,motion_limits)
            and execution['navigation_ticks'] == 720
            and execution['hold_ticks'] == 120 and execution['arm_start_step'] == 840
            and hold['reached'] is True and hold['samples'] == 121 and abs(hold['stable_span_s']-1.) < 1e-9
            and execution['phase'] in ('ARM_POSITIONING','STOP_UNCONFIRMED')
            and execution['actual_path_length_m'] >= .299)
        goal = execution['world_goal']
        if len(goal) != 4 or any(not _vector(r, 4) for r in goal):
            raise ValueError('Fixed matrix shape')
        digest = hashlib.sha256(struct.pack('<16d', *(x for r in goal for x in r))).hexdigest()
        preflight = read_json(attempt/'preflight.json')['path_preflight']
        binding = execution['binding']
        claim = entry['authority_claims'][0]
        phases = execution['stage_events']
        checks['B_fixed_goal_and_identity'] = bool(execution['goal_hash_unchanged'] is True
            and digest == execution['goal_hash'] == preflight['target_world_sha256']
            and goal == preflight['target_world_matrix'] == claim['target_matrix']
            and all(claim[k] == v for k,v in binding.items())
            and all(r['binding'] == binding and r['goal_hash'] == digest for r in rows)
            and [(p['phase'],p['business_step']) for p in phases] == [('PRECLAIM',0),('NAVIGATING',0),
                ('BASE_HOLD',720),('BASE_HOLD_READY',840),('ARM_POSITIONING',840)]
            and all(p['goal_hash'] == digest for p in phases))
        checks['C_navigation_camera_off'] = bool(execution['camera_on_during_navigation'] == 0
            and execution['camera_off_checks'] >= 840 and execution['camera_render_checks'] >= 420
            and execution['camera_identity'] == entry['device_identity_samples'][0]
            and entry['requests'][0]['global_start_step'] == 840)
    except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError):
        pass
    return checks


def lifecycle_checks(entry, attempt):
    checks = {name: False for name in ('D_authority_terminal_ack', 'C_capture_off_custody', 'budgets',
                                     'lifecycle_trace', 'resource_lifetime')}
    try:
        from types import SimpleNamespace
        from run_cr12_mobile_base_scan import verify_business
        histories = entry['terminal_history']
        host = entry['host_summary']
        claims, deliveries, requests = (entry[key] for key in ('authority_claims', 'authority_deliveries', 'requests'))
        verify_business(SimpleNamespace(claims=claims, deliveries=deliveries, requests=requests),
                        histories, [], critic_dimension=entry['terminal_critic_dimension'])
        final, terminal, current = histories[0], entry['terminal_before_reset'], entry['current_after_reset']
        rebuilds = host['rebuilds']
        checks['D_authority_terminal_ack'] = bool(entry['terminal_transport'] == {
                'historical_rows': 1, 'pending_slots_after_facade': 0, 'ack_completed': True}
            and terminal['completion_count'] == [[1]] and terminal['ownership'] == [[-1]]
            and terminal['facts_consume_token'] == [final['facts_consume_token']]
            and terminal['authority_receipt_id'] == [final['authority_receipt_id']]
            and current['episode_generation'] == [final['episode_generation']+1]
            and current['transition_generation'] == [0] and current['completion_count'] == [[0]]
            and len(rebuilds) == 2 and rebuilds[1]['kind'] == 'safe_terminal_logical'
            and rebuilds[1]['physics_unchanged'] is True
            and rebuilds[1]['clock_before'] == rebuilds[1]['clock_after']
            and host['terminal_finished'] is True and host['proxy_env_constructed'] is False)
        request = requests[0]
        checks['C_capture_off_custody'] = bool(base.request_complete(request, attempt/'request_01', cancelled=False)
            and request['authority_receipt'] == deliveries[0]
            and entry['custody_after_rebuild']['count'] == 1
            and entry['custody_after_rebuild']['all_readonly'] is True
            and len(entry['custody_after_rebuild']['rgba_sha256']) == 1)
        count, ticks = host['total_transitions'], entry['completed_physics_steps']
        init = entry['initialization']
        warm = init['after_reset_clock'][0]-init['before_reset_clock'][0]
        checks['budgets'] = bool(type(count) is int and 0 < count <= 360 and ticks == count*12 <= 4320
            and warm == 2 and ticks+warm <= 4322 and init['reset_calls'] == 1
            and init['hidden_settle_steps'] == 0 and host['setup_ticks'] == host['partial_block_ticks'] == 0
            and host['request_count'] == host['bind_count'] == host['delivered_count'] == 1
            and host['transaction_count'] == count and host['robots'] == host['tasks'] == host['num_envs'] == 1
            and host['global_physics_ticks'] == host['task_physics_ticks'] == ticks)
        trace = [read_json_line(line) for line in (attempt/'mobile_lifecycle_trace.jsonl').read_text(
            encoding='utf-8').splitlines()]
        checks['lifecycle_trace'] = bool(len(trace) == count
            and [row['index'] for row in trace] == list(range(1, count+1))
            and all(row['event'] == 'mobile_canonical_transition' and row['claims'] == 1 for row in trace)
            and trace[0]['claim_committed'] is True
            and all(row['claim_committed'] is False for row in trace[1:])
            and all(row['admitted_effective_assignment'] == [[0]] for row in trace)
            and all(row['terminal_history'] == [] and row['deliveries'] == row['requests'] == 0 for row in trace[:-1])
            and trace[-1]['terminal_history'] == histories and trace[-1]['deliveries'] == trace[-1]['requests'] == 1
            and trace[-1]['after'] == current
            and all(a['after'] == b['before'] for a,b in zip(trace,trace[1:]))
            and all(row['before']['episode_generation'] == [final['episode_generation']] for row in trace)
            and all(row['after']['ownership'] == [[0]] for row in trace[:-1]))
        camera = entry['camera_backend_final']
        identities = entry['device_identity_samples']
        checks['resource_lifetime'] = bool(camera['max_requests'] == camera['request_count'] == 1
            and camera['errors'] == camera['close_evidence_errors'] == []
            and all(camera['lifecycle'][key] == 1 for key in ('prepare_calls', 'initialize_calls', 'begin_calls',
                'off_confirmed_count', 'retire_effective_count', 'release_effective_count'))
            and len(identities) == 2 and identities[0] == identities[1]
            and entry['device_identity_unchanged'] is True)
    except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError):
        pass
    return checks


def read_json_line(line):
    return json.loads(line, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def completion_checks(entry, result, attempt):
    """Independent A/B/C/D/E layers; no status string grants physical success."""
    checks = lifecycle_checks(entry, attempt)
    checks.update(mobile_checks(entry, attempt))
    checks.update({name: False for name in ('entry_work', 'safety_and_resources', 'configuration',
                                          'startup_recovery', 'E_natural_exit')})
    checks['E_natural_exit'] = bool(result.get('process_exit_pass') is True and natural_exit_pass(result))
    try:
        checks['entry_work'] = bool(entry['classification'] == PASS and entry['case_work_pass'] is True
            and entry['business_execution_pass'] is True and entry['work_completed'] is True
            and entry['mobile_profile'] == profile_manifest()
            and entry['policy_quality'] == 'NOT_EVALUATED_NO_NETWORK'
            and entry['failures'] == entry['secondary_failures'] == [])
        physical = entry['physical_summary']
        checks['safety_and_resources'] = bool(entry['asset_protection']['pass'] is True
            and entry['native_parameters_unchanged'] is True and physical['all_guards_passed'] is True
            and set(physical['guard_pass_counts']) == set(base.GUARDS)
            and all(type(n) is int and n == entry['completed_physics_steps'] for n in physical['guard_pass_counts'].values())
            and entry['camera_resources_released'] is True and entry['resource_release_before_stop'] is True
            and entry['camera_release']['complete'] is True and entry['camera_release']['errors'] == []
            and entry['simulation_stop_returned'] is True and result['native_fault_evidence'] == [])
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
    except (OSError, KeyError, ValueError, TypeError, IndexError, AttributeError):
        pass
    return checks


def _stationary_rows_valid(rows, diagnostic, binding, goal_hash):
    """Independent post-step witnesses; a valid transport failure remains a failure."""
    try:
        initial=diagnostic['initial_snapshot']; kind=diagnostic['intervention_id']
        from _cr12_mobile_native import THRESHOLDS
        limits=_motion_limits(THRESHOLDS)
        qlimit=math.radians(.1)
        failure=diagnostic['stop_reason']=='TRANSPORT_GUARD'
        if not rows or not (_vector(initial['q'],6) and _vector(initial['dq'],6)
            and _vector(initial['q_cmd'],6) and _vector(initial['integrator_previous'],6)
            and initial['q_cmd']==initial['integrator_previous']
            and type(initial['integrator_generation']) is int and initial['integrator_generation']==0
            and initial['business_tick']==0 and initial['clock'][0]==2
            and max(map(abs,initial['q']))<=qlimit+1e-12):return False
        for i,row in enumerate(rows,1):
            prev=initial if i==1 else rows[i-2]
            previous_q=prev['q']; previous_dq=prev['dq']; previous_cmd=prev['q_cmd']
            previous_pose=initial['root_pose_wxyz'] if i==1 else prev['actual_root_pose_wxyz']
            previous_velocity=prev['root_link_velocity_w']
            command=row['command_input']; actual=row['actual_root_pose_wxyz']
            pose_error=_pose_error(actual,[0.,0.,.053,1.,0.,0.,0.])
            cmd_error=_pose_error(row['command_root_pose_wxyz'],[0.,0.,.053,1.,0.,0.,0.])
            increment=_pose_error(actual,previous_pose)
            velocity=row['root_link_velocity_w']; interval=row['interval_twist_w']
            last_failed=failure and i==len(rows)
            if not (type(row['business_step']) is int and row['business_step']==i
                and row['intervention_id']==row['mode']==kind and row['binding']==binding and row['goal_hash']==goal_hash
                and row['write_calls']==(0 if kind==INTERVENTIONS[0] else i)
                and type(row['clock'][0]) is int and row['clock'][0]==initial['clock'][0]+i
                and finite_number(row['clock'][1]) and abs(row['clock'][1]-initial['clock'][1]-i/120)<1e-6
                and _vector(command['actual_q'],6) and _vector(command['actual_dq'],6)
                and all(abs(x-y)<=1e-7 for x,y in zip(command['actual_q'],previous_q))
                and all(abs(x-y)<=1e-7 for x,y in zip(command['actual_dq'],previous_dq))
                and command['previous_cmd']==previous_cmd and command['generation']==i-1
                and command['transport_q']==[0.]*6 and abs(command['dt']-1/120)<1e-15
                and command['clock']==prev['clock']
                and _vector(row['q'],6) and _vector(row['dq'],6)
                and _vector(row['post_physics_q'],6) and _vector(row['post_physics_dq'],6)
                and all(abs(x-y)<=1e-7 for x,y in zip(row['post_physics_q'],row['q']))
                and all(abs(x-y)<=1e-7 for x,y in zip(row['post_physics_dq'],row['dq']))
                and _vector(row['q_cmd'],6) and _vector(row['dq_cmd'],6)
                and max(map(abs,row['dq']))<=.25
                and max(map(abs,row['dq_cmd']))<=.15
                and max(abs(q-old) for q,old in zip(row['q_cmd'],previous_cmd))<=.00125+1e-10
                and max(abs(q-actual_q) for q,actual_q in zip(row['q_cmd'],previous_q))<=.035
                and row['transport_error_rad']==[abs(q) for q in row['q']]
                and row['transport_constraint_limit_rad']==qlimit
                and (max(map(abs,row['q']))>qlimit+1e-12 if last_failed else max(map(abs,row['q']))<=qlimit+1e-12)
                and row['transport_constraint_pass'] is (not last_failed)
                and row['fully_guarded'] is (not last_failed)
                and row['checks_passed'] is True and row['moving_mechanism_pass'] is False
                and pose_error[0]<=.0005 and pose_error[1]<=.001 and cmd_error[0]<=1e-12 and cmd_error[1]<=1e-7
                and _vector(velocity,6) and _vector(interval,6)
                and all(finite_number(row[k]) and 0<=row[k]<=limit for k,limit in limits.items())
                and finite_number(row['fd_linear_error_mps']) and 0<=row['fd_linear_error_mps']<=.0017
                and finite_number(row['fd_angular_error_rps']) and 0<=row['fd_angular_error_rps']<=.0025
                and abs(_norm([x-y for x,y in zip(velocity[:3],interval[:3])])-row['fd_linear_error_mps'])<1e-8
                and abs(_norm([x-y for x,y in zip(velocity[3:],interval[3:])])-row['fd_angular_error_rps'])<1e-8
                and all(abs((actual[k]-previous_pose[k])*120-interval[k])<1e-8 for k in range(3))
                and abs(_norm(interval[3:])/120-increment[1])<1e-7
                and abs(row['base_linear_speed_mps']-_norm(velocity[:3]))<1e-8
                and abs(row['base_angular_speed_rps']-_norm(velocity[3:]))<1e-8
                and abs(row['base_translation_increment_m']-increment[0])<1e-8
                and abs(row['base_rotation_increment_rad']-increment[1])<1e-7
                and abs(row['base_linear_acceleration_mps2']-_norm([x-y for x,y in zip(velocity[:3],previous_velocity[:3])])*120)<1e-8
                and abs(row['base_angular_acceleration_rps2']-_norm([x-y for x,y in zip(velocity[3:],previous_velocity[3:])])*120)<1e-8):return False
            expected_guards={f'guard_{name}':('NOT_RUN' if last_failed and name in ('geometry','frame','render_clock') else 'PASS')
                             for name in ('clock','joint','contact','geometry','frame','render_clock')}
            if row['guard_status']!=expected_guards:return False
            if last_failed:
                first=row['first_failure']
                if (first!=diagnostic['first_failure'] or first['category']!='mobile_transport'
                    or first['observed_physics_steps']!=i
                    or first['message']!='Transport q deviation exceeds the frozen enclosure'):return False
            elif row['first_failure'] is not None:return False
            expected_render=(i-1 if last_failed else i)//2
            if row['render_count']!=expected_render:return False
        return True
    except (KeyError,TypeError,ValueError,IndexError,AttributeError,OverflowError):return False


def transport_completion_checks(entry,result,attempt):
    checks={name:False for name in ('diagnostic_identity','bounded_stop','stationary_raw_and_feedback',
        'native_guard_evidence','claim_and_no_completion','camera_disabled_no_request','resource_release',
        'configuration','startup_recovery','E_natural_exit')}
    checks['E_natural_exit']=bool(result.get('process_exit_pass') is True and natural_exit_pass(result))
    try:
        frozen=read_json(attempt/'preflight.json'); declared=frozen['transport_diagnostic']
        d=entry['transport_diagnostic']; n=d['native']; provider=n['provider']; identity=provider['identity']
        ticks=d['completed_business_ticks']; failure=d['stop_reason']=='TRANSPORT_GUARD'
        path=Path(d['raw_path']).resolve()
        if path!=(attempt/'transport_hold_ticks.jsonl').resolve():return checks
        rows=[read_json_line(line) for line in path.read_text(encoding='utf-8').splitlines()]
        checks['diagnostic_identity']=bool(all(d.get(k)==v for k,v in declared.items())
            and d['profile']==TRANSPORT_PROFILE and d['intervention_id'] in INTERVENTIONS
            and d['original_move_scan_pass'] is False and d['moving_mechanism_pass'] is False
            and d['diagnostic_cap_is_terminal_time_limit'] is False
            and d['original_host_horizon']==360 and d['original_claim_admission_ticks']==3132
            and d['initial_comparability']['schema']=='cr12_transport_hold_analysis_v1'
            and type(d['initial_comparability']['available_observations_match']) is bool
            and 'comparison_recording_error' not in d)
        counters=d['counters']; host=entry['host_summary']; expected_writes=0 if d['intervention_id']==INTERVENTIONS[0] else ticks
        checks['bounded_stop']=bool(type(ticks) is int and 0<ticks<=120 and len(rows)==ticks
            and ticks==entry['completed_physics_steps']==counters['physics_ticks']==host['global_physics_ticks']
            and counters['warm_ticks']==2 and d['initial_snapshot']['clock'][0]==2
            and counters['root_pose_writes']==expected_writes
            and counters['root_velocity_writes']==counters['joint_state_writes']==0
            and counters['command_submissions']==counters['integrator_generation']==ticks
            and d['diagnostic_evidence_complete'] is True and d['transport_constraint_pass'] is (not failure)
            and d['last_fully_guarded_tick']==host['last_completed_guarded_tick']==ticks-int(failure)
            and host['total_transitions']==((ticks-1)//12 if failure else ticks//12)
            and ((failure and d['first_failure']['category']=='mobile_transport'
                  and len(entry['failures'])==1 and entry['failures'][0]['category']=='mobile_transport')
                 or (d['stop_reason']=='WINDOW_COMPLETE' and ticks==120 and d['first_failure'] is None and entry['failures']==[]))
            and entry['secondary_failures']==[])
        claims=entry['authority_claims']; execution=entry['mobile_execution']; binding=execution['adapter_binding']
        goal_hash=frozen['path_preflight']['target_world_sha256']
        checks['stationary_raw_and_feedback']=_stationary_rows_valid(rows,d,binding,goal_hash)
        from _cr12_mobile_native import THRESHOLDS,WRITE_API,GETTERS
        metric_limits={key:THRESHOLDS[key] for key in ('root_body_position_m','root_body_rotation_rad','fk_position_m',
            'fk_rotation_rad','jacobian_max_abs','instantaneous_twist_max_abs','position_tracking_m',
            'rotation_tracking_rad','fd_linear_mps','fd_angular_rps')}
        metric_limits.update(_motion_limits(THRESHOLDS),root_body_twist_max_abs=1e-4)
        counts=n['check_counts']
        spatial=('identity','root_body','fk','jacobian','instantaneous_twist')
        temporal=('clock','root_tracking','root_interval_velocity','base_native_speed','base_actual_increment','base_native_acceleration')
        checks['native_guard_evidence']=bool(n['write_api']==WRITE_API and n['thresholds']==THRESHOLDS
            and n['root_write_attempts']==n['root_write_calls']==expected_writes
            and n['root_velocity_writes']==n['joint_state_writes']==n['physics_step_calls']==0
            and n['observations']==n['stationary_diagnostic_observations']==ticks
            and n['mechanism_window'] is None and n['moving_mechanism_qualification']=='NOT_APPLICABLE_STATIONARY_DIAGNOSTIC'
            and n['first_failure'] is None and n['poisoned'] is False and n['pending_command'] is False
            and set(counts)==set(spatial+temporal)
            and all(counts[k]==ticks+1 for k in spatial) and all(counts[k]==ticks for k in temporal)
            and set(n['maxima'])==set(metric_limits)
            and all(finite_number(n['maxima'][k]) and 0<=n['maxima'][k]<=lim for k,lim in metric_limits.items())
            and provider['device']=='cuda:0' and provider['native_reads']==provider['read_attempts']==ticks+1
            and provider['synchronization_calls']==ticks+1 and provider['synchronization_advances_clock'] is False
            and set(provider['getter_calls'])==set(GETTERS) and all(v==ticks+1 for v in provider['getter_calls'].values())
            and identity['fixed_base'] is True and identity['body_count']==7 and identity['joint_count']==6
            and identity['collider_count']==10 and len(set(identity['body_paths']))==7 and len(set(identity['joint_paths']))==6
            and sorted(identity['body_indices'])==list(range(7)) and sorted(identity['joint_indices'])==list(range(6)))
        checks['claim_and_no_completion']=bool(len(claims)==1 and all(claims[0][k]==v for k,v in binding.items())
            and claims[0]['global_start_step']==0 and claims[0]['target_matrix']==frozen['path_preflight']['target_world_matrix']
            and execution['goal_hash']==goal_hash and execution['goal_hash_unchanged'] is True
            and execution['arm_start_step']==0 and execution['hold_ticks']==0 and execution['pending_result'] is False
            and entry['authority_deliveries']==[]
            and d['lifecycle']['claims']==d['lifecycle']['preallocated_claim_requests']==1
            and d['lifecycle']['capture_requests']==d['lifecycle']['deliveries']==d['lifecycle']['pending_terminal_slots']==0
            and d['lifecycle']['retained_binding'] is True
            and entry['terminal_transport']['historical_rows']==0 and entry['terminal_transport']['ack_completed'] is False)
        camera=entry['camera_backend']
        checks['camera_disabled_no_request']=bool(camera['request_count']==camera['lifecycle']['begin_calls']==0
            and camera['product_event_count']==camera['unique_product_event_count']==0 and camera['request'] is None
            and camera['camera_update_count']==0 and camera['acquired'] is False and camera['retirements']==[]
            and camera['off']['updates_enabled'] is False and camera['errors']==[]
            and counters['camera_begin_calls']==counters['camera_on_count']==0
            and execution['camera_on_during_navigation']==0 and execution['camera_off_checks']>=ticks
            and all(row['actual'] is False and row['requested'] is False for row in camera['switches']))
        checks['resource_release']=bool(entry['camera_resources_released'] is True
            and entry['resource_release_before_stop'] is True and entry['simulation_stop_returned'] is True
            and entry['camera_release']['complete'] is True and entry['camera_release']['errors']==[])
        app=entry['app']; console=result['console_evidence']
        expected={'--/app/vulkan=false','--/app/window/scaleToMonitor=false','--/app/window/dpiScaleOverride=1.0',
            '--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix()}
        checks['configuration']=bool(result['input_code_unchanged'] is True and result['source_config_unchanged'] is True
            and app['device']=='cuda:0' and app['headless'] is False and app['enable_cameras'] is True
            and app['vulkan_setting'] is False and result['kit_log']['actual_graphics_api']=='D3D12'
            and result['native_fault_evidence']==[]
            and all(console['final_kit_argv'].count(token)==1 and sum(a.startswith(token.split('=',1)[0]+'=')
                for a in console['final_kit_argv'])==1 for token in expected)
            and len(console['loaded_user_configs'])==1
            and Path(console['loaded_user_configs'][0]).resolve()==(attempt/'private_config/user.config.json').resolve()
            and entry['gui_startup_diagnostics']['after_app']['frozen_startup_checks_passed'] is True)
        checks['startup_recovery']=startup_recovery_pass(entry,result)
    except (OSError,KeyError,ValueError,TypeError,IndexError,AttributeError,OverflowError):pass
    return checks


def reserve_attempt(index, frozen):
    before = retry_admission(index, frozen)
    directory = OUTPUT / 'app_budget'
    directory.mkdir(exist_ok=True)
    reservation = dict(task=TASK, maximum_apps=before['maximum_apps'],
        attempt_index=index, attempt=str(attempt_path(index)),
        preflight_sha256=sha(attempt_path(index) / 'preflight.json'), reserved_at=base.now())
    if index >= 2 and authorization_amendment() is not None:
        reservation['authorization_amendment_sha256'] = sha(OUTPUT / AMENDMENT_NAME)
    if index>=3 and transport_authorization_amendment() is not None:
        reservation['transport_authorization_amendment_sha256']=sha(OUTPUT/TRANSPORT_AMENDMENT_NAME)
    if frozen.get('retry_reason', {}).get('kind') == C0_ACQUISITION_KIND:
        reservation['c0_acquisition_authorization_sha256'] = frozen['c0_acquisition_authorization_sha256']
    exclusive_json(budget_file(index, 'reserved'), reservation)
    return before


def verify_prepared(index):
    attempt = attempt_path(index)
    for name in ('command.json', 'result.json', 'console.log', 'supervisor_result.json',
                 'startup_diagnostics.jsonl', 'startup_windows.jsonl', 'transport_hold_ticks.jsonl'):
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
    diagnostic_args = []
    if 'startup_diagnostics' in frozen:
        if frozen['startup_diagnostics'] != STARTUP_DIAGNOSTICS:
            raise ValueError('Unknown startup diagnostic manifest')
        diagnostic_args = ['--mobile-startup-diagnostics']
    transport=frozen.get('transport_diagnostic')
    intervention_args=[] if transport is None else ['--intervention-id',transport['intervention_id']]
    return [CONDA, 'run', '--no-capture-output', '-p', str(ENV_PREFIX), 'python', '-u',
        ENTRY if transport is None else TRANSPORT_ENTRY,
        '--usd-path', str(USD), '--output-dir', str(attempt), '--device', 'cuda:0',
        '--external-forces-every-iteration', 'on', '--enable_cameras', '--info',
        '--integration-case', PROFILE_NAME if transport is None else TRANSPORT_PROFILE,
        *intervention_args,
        '--mobile-preflight', str(attempt / 'preflight.json'), '--gui-startup-diagnostics',
        *diagnostic_args,
        '--kit_args=' + ' '.join(tokens)]


def observe_owned_windows(observer, active_pids, result, *, force=False):
    """Read only the current Job membership; diagnostic errors never change ownership."""
    if observer is None:
        return
    stage = ('closing' if 'app_close_begin' in result['stage_names'] else
             'app_ready' if 'app_ready' in result['stage_names'] else 'constructor_pending')
    try:
        observer.collect(list(active_pids), stage, target_pid=result['target_pid'], force=force)
        result['window_observer'] = observer.summary()
    except Exception as exc:
        result.setdefault('startup_observation_errors', []).append(repr(exc))


def startup_diagnostic_checks(result, attempt):
    """S is independent of physical A-D and successful process exit E."""
    checks = dict(ordered_same_target_milestones=False, actual_d3d12=False,
                  no_native_graphics_faults=False)
    report = dict(status='UNKNOWN', checks=checks, trace='startup_diagnostics.jsonl',
                  native_window_consumption_instant='UNKNOWN', error=None)
    try:
        rows = [json.loads(line) for line in (attempt/'startup_diagnostics.jsonl').read_text(
            encoding='utf-8-sig').splitlines() if line.strip()]
        pid = result['target_pid']
        valid = bool(rows and type(pid) is int and pid > 0 and all(
            row.get('schema') == STARTUP_DIAGNOSTICS['schema'] and row.get('pid') == pid
            and type(row.get('sequence')) is int and row['sequence'] == i
            and finite_number(row.get('monotonic_seconds')) for i,row in enumerate(rows)))
        milestones = [row.get('stage') for row in rows if row.get('event') == 'milestone']
        required = ('constructor_begin', 'constructor_return', 'app_ready')
        checks['ordered_same_target_milestones'] = bool(valid and all(milestones.count(s) == 1 for s in required)
            and [milestones.index(s) for s in required] == sorted(milestones.index(s) for s in required)
            and 'app_ready' in result.get('stage_names', []))
        checks['actual_d3d12'] = result.get('kit_log', {}).get('actual_graphics_api') == 'D3D12'
        scope = startup_native_fault_scope(result, attempt)
        report['native_fault_scope'] = scope
        checks['no_native_graphics_faults'] = scope['no_startup_faults']
        report['status'] = ('PASS' if all(value is True for value in checks.values()) else
                            'UNKNOWN' if any(value is None for value in checks.values()) else 'FAIL')
        report['milestones'] = milestones
        report['row_count'] = len(rows)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        report['error'] = repr(exc)
    return report


def startup_native_fault_scope(result, attempt):
    """A later physics fault cannot retrospectively erase constructor completion."""
    lines = (attempt/'console.log').read_text(encoding='utf-8', errors='replace').splitlines()
    prefix = base.PREFIX.decode('ascii')
    ready = []
    faults = []
    for number,line in enumerate(lines, 1):
        if line.startswith(prefix):
            event = json.loads(line[len(prefix):])
            if event.get('stage', event.get('event')) == 'app_ready' and event.get('pid') == result['target_pid']:
                ready.append(number)
        if base.NATIVE_FAULT.search(line) and not policy.EXACT_AUDIO_INFO.fullmatch(line):
            faults.append(dict(line=number,text=line[:1500]))
    boundary = ready[0] if len(ready) == 1 else None
    before = [row for row in faults if boundary is None or row['line'] < boundary]
    # A Kit-only fault has no proven position relative to the console boundary.
    unscoped = [row for row in result.get('native_fault_evidence', [])
                if row.get('text') not in {item['text'] for item in faults}]
    return dict(no_startup_faults=False if before else None if boundary is None or unscoped else True,
                app_ready_console_line=boundary, startup_console_faults=before,
                later_console_faults=[row for row in faults if boundary is not None and row['line'] > boundary],
                unscoped_native_faults=unscoped,
                scope='console prefix through same-target app_ready; unmatched Kit faults remain UNKNOWN')


def natural_exit_pass(result):
    return bool(type(result.get('conda_exit_code')) is int and type(result.get('target_exit_code')) is int
        and result.get('conda_exit_code') == result.get('target_exit_code') == 0
        and result.get('job_assigned') is True and result.get('process_resumed') is True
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


def _supervise_locked(index):
    attempt = attempt_path(index)
    frozen = verify_prepared(index)
    diagnostic='transport_diagnostic' in frozen
    total_limit=900. if diagnostic else 1800.
    if not base.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop; no App launched and no headless fallback')
    command = build_command(attempt, frozen)
    child_env = os.environ.copy()
    child_env.update(OVERRIDES)
    record = dict(recorded_at=base.now(), task=TASK, attempt_index=index, cwd=str(ROOT), argv=command,
        windows_command_line=subprocess.list2cmdline(command), app_limit_seconds=180., total_limit_seconds=total_limit,
        child_environment_overrides=OVERRIDES, maximum_apps=effective_max_apps(),
        retry_reason=frozen['retry_reason'], startup_recovery=frozen['startup_recovery'])
    if 'startup_diagnostics' in frozen:
        record.update(startup_diagnostics=frozen['startup_diagnostics'], attempt_intent=frozen.get('attempt_intent',frozen['retry_reason']),
                      authorization_amendment_sha256=frozen['authorization_amendment_sha256'])
    if diagnostic:
        record.update(transport_diagnostic=frozen['transport_diagnostic'],
                      transport_authorization_amendment_sha256=frozen['transport_authorization_amendment_sha256'])
    if 'c0_acquisition_authorization_sha256' in frozen:
        record['c0_acquisition_authorization_sha256'] = frozen['c0_acquisition_authorization_sha256']
    result = {**record, 'conda_pid': None, 'target_pid': None, 'conda_exit_code': None, 'target_exit_code': None,
        'timed_out': False, 'termination_requested': False, 'job_assigned': False, 'process_resumed': False,
        'all_owned_processes_exited': False, 'remaining_owned_pids': [], 'console_drain_complete': False,
        'supervisor_errors': [], 'stage_names': [], 'stage_events': [], 'app_ready_event': None,
        'process_created': False, 'app_attempts_consumed': 0}
    job = process = reader = target = observer = None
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
                if stage in ('app_constructor_begin', 'app_ready', 'mobile_mechanism_passed',
                             'mobile_move_scan_completed', 'work_failed', 'app_close_begin'):
                    print('[MOBILE_SUPERVISOR] ' + stage + f' elapsed={stamp-started:.3f}s', flush=True)
    try:
        job = base.WindowsJob()
        # Recheck frozen bytes at the last boundary before recording the launch.
        verify_prepared(index)
        if 'startup_diagnostics' in frozen:
            from _cr12_mobile_window_observer import OwnedWindowObserver
            observer = OwnedWindowObserver(attempt/'startup_windows.jsonl', attempt_id=attempt.name)
            observer.collect([], 'supervisor_before_process', force=True)
            result['window_observer'] = observer.summary()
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
            observe_owned_windows(observer, active, result)
            if time.monotonic()-started >= total_limit-10:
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
                    while job.pids() and time.monotonic()-started < total_limit-2:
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
            observe_owned_windows(observer, result['remaining_owned_pids'], result, force=True)
        except BaseException as exc:
            result['supervisor_errors'].append('cleanup: ' + repr(exc))
        finally:
            if target is not None:
                job.kernel.CloseHandle(target)
            if job is not None:
                job.close()
    result.update(ended_at=base.now(), elapsed_seconds=time.monotonic()-started, seen_owned_pids=sorted(seen))
    if result['elapsed_seconds'] > total_limit:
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
            and all(sha(name) == digest for name, digest in frozen.get('installed_source_sha256', {}).items()))
        entry, result['entry_read_error'] = base.read_entry_result(attempt)
        result['completion_checks'] = (transport_completion_checks(entry or {},result,attempt) if diagnostic else
                                       completion_checks(entry or {}, result, attempt))
        if 'startup_diagnostics' in frozen:
            result['startup_diagnostics_result'] = startup_diagnostic_checks(result, attempt)
            result['completion_checks']['S_instrumented_startup'] = result['startup_diagnostics_result']['status'] == 'PASS'
        all_pass=bool(result['completion_checks'] and all(value is True for value in result['completion_checks'].values()))
        result['integration_runtime_pass'] = all_pass if not diagnostic else False
        if diagnostic:
            result.update(diagnostic_runtime_pass=all_pass,
                transport_constraint_pass=(entry or {}).get('transport_diagnostic',{}).get('transport_constraint_pass'),
                original_move_scan_pass=False,moving_mechanism_qualification='NOT_APPLICABLE_STATIONARY_DIAGNOSIS')
    except BaseException as exc:
        result['supervisor_errors'].append('final evidence: ' + repr(exc))
        result['integration_runtime_pass'] = False
    result['classification'] = ((TRANSPORT_COMPLETE if result.get('diagnostic_runtime_pass') is True else TRANSPORT_FAILED)
        if diagnostic else PASS if result['integration_runtime_pass'] else 'CR12_NATIVE_ROOT_MOVE_AND_SCAN_FAIL')
    exclusive_json(attempt / 'supervisor_result.json', result)
    print(json.dumps({key: result.get(key) for key in
        ('classification', 'process_exit_pass', 'elapsed_seconds', 'budget_after', 'completion_checks')}), flush=True)
    return 0 if (result.get('diagnostic_runtime_pass') if diagnostic else result['integration_runtime_pass']) else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare', action='store_true')
    mode.add_argument('--run', action='store_true')
    parser.add_argument('--attempt', type=int, choices=(1, 2, 3, 4), required=True)
    args = parser.parse_args()
    if (os.name != 'nt' or Path.cwd().resolve() != ROOT.resolve()
            or Path(sys.executable).resolve() != (ENV_PREFIX / 'python.exe').resolve()
            or sys.flags.utf8_mode != 1 or SELF_PATH != ROOT / 'scripts/environments/supervise_cr12_mobile_base_scan.py'):
        parser.error('Use this fixed task script in the Windows repository/authorized Python with UTF8 enabled')
    if args.prepare:
        prepare_attempt(args.attempt)
        return 0
    return supervise(args.attempt)


if __name__ == '__main__':
    raise SystemExit(main())

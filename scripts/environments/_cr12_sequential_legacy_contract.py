"""Explicit serial legacy contract; no simulator imports or runtime creation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import _cr12_fabric_off_execution_contract as previous

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT/'logs/scan_assignment/20261015_cr12_sequential_legacy'
CANDIDATE = 'cr12_fabric_off_sequential_legacy_v2'
GUARD_SCHEMA = 'cr12_sequential_legacy_guard_v1'
INIT, TARGET = previous.INIT, previous.TARGET
CASES = frozenset((TARGET,))
LIMITS = dict(previous.LIMITS)
DIAGNOSTIC_ENV_KEYS = previous.DIAGNOSTIC_ENV_KEYS
HISTORICAL_INIT = 'logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_02'
HISTORICAL_FILES = {'preflight_sha256': 'preflight.json', 'result_sha256': 'result.json',
    'supervisor_result_sha256': 'supervisor_result.json', 'probe_trace_sha256': 'probe_trace.jsonl'}
UNCHANGED_INITIALIZATION_SOURCES = (
    'scripts/environments/_cr12_carrier_reference_runtime.py',
    'scripts/environments/_cr12_fabric_initialization.py',
    'scripts/environments/_cr12_fabric_off_target_runtime.py',
    'scripts/environments/_cr12_fabric_intervention.py',
    'scripts/environments/_cr12_policy_startup_recovery.py',
    'scripts/environments/_cr12_private_user_config.py',
    'scripts/environments/_cr12_role_aware_closeout.py')


def require_case(case):
    if case not in CASES:
        raise ValueError('Sequential legacy currently admits only the fresh target case')
    return case


def limits(case):
    require_case(case)
    return previous.limits(case)


def observation_contract():
    return dict(schema=GUARD_SCHEMA,
        entry='original_legacy_callback_only', ownership='nonblocking_exclusive_owner_token',
        thread_migration='allowed_only_after_previous_durable_exit',
        reentry='reject_without_wait', incomplete_guard='reject_without_automatic_reset',
        exit='durable_finally_once_with_matching_owner',
        physical_identity='same_stage_play_view_and_clock_through_each_callback',
        interval='same_phase_delta_pre_post_one',
        observation='next_original_legacy_callback_before_target_write',
        stop='permanent_target_gate_late_callbacks_no_target')


def profile_manifest():
    return dict(previous.profile_manifest(), schema=CANDIDATE, cases=sorted(CASES),
        sequential_contract=observation_contract(), historical_init_allowed=HISTORICAL_INIT,
        current_fresh_initialization_required=True)


def fabric_contract(case):
    require_case(case)
    return previous.fabric_contract(case)


def execution_conditions(base_conditions):
    return dict(previous.execution_conditions(base_conditions), legacy_observation_contract=GUARD_SCHEMA)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_historical_initialization(frozen):
    """Read a fixed prior qualification, never relabel it as a current App."""
    reference = frozen.get('historical_init_reference') or {}
    if (set(reference) != {'attempt_path', *HISTORICAL_FILES}
            or reference.get('attempt_path') != HISTORICAL_INIT):
        raise ValueError('Sequential target requires the exact historical uninstrumented INIT02')
    directory = ROOT/HISTORICAL_INIT
    if any(_sha(directory/name) != reference[key] for key, name in HISTORICAL_FILES.items()):
        raise ValueError('Historical initialization artifact bytes differ')
    values = {key: json.loads((directory/name).read_text(encoding='utf-8')) for key, name in
              (('preflight', 'preflight.json'), ('result', 'result.json'),
               ('supervisor_result', 'supervisor_result.json'))}
    result, outer, preflight = values['result'], values['supervisor_result'], values['preflight']
    runtime = result.get('runtime') or {}
    if (any(row.get('candidate') != previous.CANDIDATE or row.get('case_id') != INIT
            for row in (result, outer, preflight))
            or result.get('run_role') != INIT or result.get('target_attempts') != 0
            or runtime.get('initialization_boundary_reached') is not True
            or runtime.get('native_parameters_complete') is not True
            or runtime.get('source_calls') != dict(create=1, tensor_start=1, target=0)
            or runtime.get('first_failure') is not None or runtime.get('observed_phase') != 'OUTSIDE_STEP'
            or result.get('project_native_capture') != 'NOT_APPLICABLE'
            or any(result.get(key) is not False for key in ('project_cupti_registration',
                'project_native_capture_adapter_loaded', 'project_native_capture_resource_present'))
            or result.get('effective_app_fast_shutdown') is not True
            or outer.get('advance_allowed') is not True or outer.get('init_qualification') is not True
            or outer.get('experiment_evidence_status') != 'PASS'
            or outer.get('simulation_stop_status') != 'PASS'
            or outer.get('core_exit_status') != 'CORE_NATURAL_EXIT_PASS'
            or outer.get('owned_remainder_status') != 'OWNED_REMAINDER_ZERO'
            or outer.get('all_owned_processes_exited') is not True
            or outer.get('remaining_owned_pids') != []):
        raise ValueError('Historical INIT02 qualification or uninstrumented initial state is incomplete')
    return values


def validate_initialization_compatibility(frozen, historical=None):
    """Bind an explicit reviewed source delta while preserving common inputs."""
    historical = read_historical_initialization(frozen) if historical is None else historical
    old = historical['preflight']
    for key in ('installed_source_sha256', 'asset_sha256', 'comparison', 'startup_recovery',
                'closeout_policy', 'helper_images', 'historical_fabric_on'):
        if not old.get(key) or old[key] != frozen.get(key):
            raise ValueError('Historical initialization common input changed: '+key)
    conditions = dict(frozen.get('execution_conditions') or {})
    if conditions.pop('legacy_observation_contract', None) != GUARD_SCHEMA or conditions != old['execution_conditions']:
        raise ValueError('Initialization physics/loading conditions changed')
    before, after = old['direct_input_sha256'], frozen['direct_input_sha256']
    changed_entry_points = {'scripts/environments/run_cr12_carrier_poisson_reference.py',
                           'scripts/environments/supervise_cr12_carrier_poisson_reference.py'}
    for path, digest in before.items():
        if path not in changed_entry_points and after.get(path) != digest:
            raise ValueError('Prior direct input changed outside the reviewed entry/supervisor: '+path)
    for path in UNCHANGED_INITIALIZATION_SOURCES:
        if path not in before or before[path] != after.get(path):
            raise ValueError('Original initialization implementation changed: '+path)
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    review = frozen.get('initialization_compatibility') or {}
    if (review.get('classification') != 'sequential_guard_and_profile_wiring_only'
            or review.get('initialization_semantics_unchanged') is not True
            or review.get('changed_paths') != changed
            or review.get('reference_sha256') != {p: before.get(p) for p in changed}
            or review.get('current_sha256') != {p: after.get(p) for p in changed}):
        raise ValueError('Exact initialization compatibility review is missing')
    evidence = review.get('evidence')
    if not isinstance(evidence, list) or not evidence:
        raise ValueError('Compatibility needs source-backed review evidence')
    for row in evidence:
        path = (ROOT/row['path']).resolve(strict=True)
        if not path.is_relative_to(ROOT.resolve()) or _sha(path) != row.get('sha256'):
            raise ValueError('Initialization compatibility review bytes differ')
    return historical

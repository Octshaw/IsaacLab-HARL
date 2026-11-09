"""Sixty-sample admission/statistics on the existing passive raw/closeout reviewer."""
from pathlib import Path
import _cr12_mounted_drive_supervision as previous
import _cr12_mounted_drive_contract as drive_contract
import _cr12_mounted_settling_contract as contract
from _cr12_mounted_settling_statistics import readiness_statistics

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_mounted_settling.py'
SELF = 'scripts/environments/supervise_cr12_mounted_settling.py'
HELPER = 'scripts/environments/_cr12_mounted_settling_supervision.py'
NEW_CPU_SOURCES = previous.NEW_CPU_SOURCES | {ENTRY, SELF, HELPER,
    'scripts/environments/_cr12_carrier_reference_runtime.py',
    'scripts/environments/_cr12_mounted_readiness_supervision.py',
    'scripts/environments/_cr12_mounted_settling_contract.py',
    'scripts/environments/_cr12_mounted_settling_statistics.py'}
REQUIRED = previous.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in previous.COMMON if k not in ('prior_readiness_reference', 'prior_diagnosis_reference')) + (
    'prior_drive_reference', 'prior_drive_analysis_reference')
sha, read_json, read_rows, exact, require = previous.sha, previous.read_json, previous.read_rows, previous.exact, previous.require
PRIOR = ROOT / 'logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01'
ANALYSIS = 'logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/analysis.json'


def read_prior(frozen):
    """Accepted immutable Scheme C artifacts; never replay old hashes against new code."""
    refs = frozen.get('prior_drive_reference') or {}
    require(set(refs) == {'preflight.json', 'result.json', 'supervisor_result.json', 'probe_trace.jsonl'},
        'The four immediate Scheme C evidence files must be bound')
    for name, digest in refs.items():
        require(sha(PRIOR / name) == digest, 'Prior Scheme C evidence changed: ' + name)
    entry, outer = read_json(PRIOR / 'result.json'), read_json(PRIOR / 'supervisor_result.json')
    runtime = entry['runtime']
    require(entry['candidate'] == drive_contract.CANDIDATE and runtime['drive_evidence_complete'] is True
        and runtime['readiness_sample_count'] == 4 and runtime['target_attempts'] == 0
        and outer['diagnostic_capture_complete'] is True and outer['diagnostic_success'] is True
        and outer['motion_qualification'] is False and outer['all_owned_processes_exited'] is True
        and outer['remaining_owned_pids'] == [], 'Prior accepted capture identity, zero targets or closeout differs')
    reference = frozen.get('prior_drive_analysis_reference') or {}
    require(set(reference) == {'path', 'sha256'} and reference['path'] == ANALYSIS
        and sha(ROOT / ANALYSIS) == reference['sha256'], 'Prior Scheme C analysis binding differs')
    analysis = read_json(ROOT / ANALYSIS)
    require(analysis['status'] == 'PASS' and all(analysis['provenance'].get(k) == v for k, v in refs.items()),
        'Prior analysis does not bind the immediate immutable raw files')
    return True


def validate_frozen(frozen, *, index=None):
    require('prior_readiness_reference' not in frozen and 'prior_diagnosis_reference' not in frozen,
        'Settling has its own direct references and new ledger')
    return previous.validate_frozen(frozen, index=index, candidate_contract=contract,
        required_sources=REQUIRED, cpu_sources=NEW_CPU_SOURCES, reference_validator=read_prior,
        first_reason='bounded_passive_settling')


def same_execution(left, right):
    return previous.same_execution(left, right, common_keys=COMMON)


def admit_case(index, frozen, state, *, shared):
    return previous.admit_case(index, frozen, state, shared=shared, candidate_contract=contract,
        common_keys=COMMON, reference_validator=read_prior, first_reason='bounded_passive_settling')


def interval_contract():
    return previous.interval_contract(contract)


def target_constancy(target_evidence):
    """Finite changes remain diagnostic observations, never a reason to write zero."""
    baseline = None
    first_change = None
    changes = []
    scalar_count = 0
    for sample in target_evidence.get('samples', []):
        current = {(row['joint_name'], field): row[field]['native']
            for row in sample['comparison']['rows'] for field in ('position', 'velocity')}
        scalar_count += len(current)
        if baseline is None:
            baseline = current
        changed = [dict(joint_name=key[0], target_kind=key[1], first_sample_value=baseline[key],
            current_value=value, difference=value-baseline[key])
            for key, value in current.items() if value != baseline[key]]
        if changed:
            item = dict(clock=sample['clock'], changes=changed)
            changes.append(item)
            if first_change is None:
                first_change = item
    return dict(constant_sampled_targets=baseline is not None and not changes,
        first_target_change=first_change, changed_samples=changes, scalar_comparison_count=scalar_count,
        independent_experiment_count=1 if baseline is not None else 0)


def raw_checks(entry, attempt, *, shared):
    result = previous.raw_checks(entry, attempt, shared=shared, candidate_contract=contract, allow_prefix=True)
    runtime = entry.get('runtime') or {}
    acquisition_complete = result.get('acquisition_window_complete', result['complete'])
    statistics = readiness_statistics(result.get('statistics_input_rows', result.get('speed_sequence', [])), expected_samples=contract.SAMPLE_LIMIT,
        h=contract.H, time_tolerance_s=contract.TIME_TOLERANCE_S, window_complete=acquisition_complete,
        truncation_reason=None if acquisition_complete else runtime.get('first_failure'))
    if acquisition_complete or result.get('valid_failure_prefix'):
        if not exact(statistics, runtime.get('readiness_persistence')):
            result['errors'].append('Runtime persistence differs from independently replayed actual native samples')
            result.update(complete=False, valid_failure_prefix=False, capture_status=contract.PARTIAL)
    result.update(readiness_persistence=statistics,
        native_target_constancy=target_constancy(result.get('target_evidence') or {}),
        motion_qualification=False, milestone_stop_required=True)
    return result


def completion_checks(entry, outer, attempt, *, shared):
    return previous.completion_checks(entry, outer, attempt, shared=shared, candidate_contract=contract,
        reference_validator=read_prior, raw_reviewer=raw_checks)


def outcome(entry, outer):
    value = previous.outcome(entry, outer, completion_reason='sixty_sample_passive_window_capture_complete')
    value['passive_window_capture_complete'] = value['diagnostic_capture_complete']
    value['readiness_persistence'] = (outer.get('transfer_validation') or {}).get('readiness_persistence')
    return value

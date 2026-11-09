"""Strict compact decoding followed by the unchanged mounted numerical reviewer."""
from pathlib import Path
import math
import _cr12_compact_closeout_contract as contract
import _cr12_mounted_drive_supervision as previous
import _cr12_mounted_settling_contract as historical_contract
from _cr12_mounted_settling_statistics import readiness_statistics
from _cr12_mounted_settling_supervision import target_constancy
import _cr12_role_aware_closeout as closeout

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_compact_closeout.py'
SELF = 'scripts/environments/supervise_cr12_compact_closeout.py'
HELPER = 'scripts/environments/_cr12_compact_closeout_supervision.py'
NEW_CPU_SOURCES = previous.NEW_CPU_SOURCES | {ENTRY, SELF, HELPER} | {
    'scripts/environments/' + name + '.py' for name in (
        '_cr12_compact_closeout_contract', '_cr12_compact_closeout_runtime',
        '_cr12_compact_closeout_io', '_cr12_compact_evidence',
        '_cr12_mounted_readiness_supervision', '_cr12_mounted_settling_statistics',
        '_cr12_role_aware_closeout', 'run_cr12_carrier_poisson_reference')}
REQUIRED = previous.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in previous.COMMON if k not in (
    'prior_readiness_reference', 'prior_diagnosis_reference')) + (
        'prior_settling_reference', 'prior_settling_analysis_reference')
sha, read_json, read_rows, exact, require = previous.sha, previous.read_json, previous.read_rows, previous.exact, previous.require
PRIOR = ROOT / 'logs/scan_assignment/20261019_cr12_mounted_passive_settling/attempt_01'
REFERENCE_FILES = frozenset(('preflight.json', 'command.json', 'result.json', 'probe_result.json',
    'probe_trace.jsonl', 'supervisor_result.json', 'process_roles.jsonl', 'force_events.jsonl'))
ANALYSIS = 'logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/analysis_01.json'


def read_prior(frozen):
    """Bind accepted acquisition and the immutable failed CORE closeout separately."""
    refs = frozen.get('prior_settling_reference') or {}
    require(set(refs) == REFERENCE_FILES, 'Exact immediate sixty-sample evidence bindings required')
    for name, digest in refs.items():
        require(sha(PRIOR / name) == digest, 'Historical settling evidence changed: ' + name)
    outer = read_json(PRIOR / 'supervisor_result.json')
    observed = outer.get('transfer_validation') or {}
    require(outer.get('candidate') == historical_contract.CANDIDATE
        and observed.get('complete') is True and observed.get('readiness_samples') == 60
        and (observed.get('native_target_constancy') or {}).get('scalar_comparison_count') == 720
        and observed.get('zero_runtime_target_writes') is True
        and outer.get('diagnostic_success') is False and outer.get('resource_closeout_pass') is False
        and outer.get('core_exit_status') == 'FAIL' and outer.get('forced_termination_any') is True
        and outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids') == [],
        'Historical acquisition or failed closeout facts differ')
    identities = {row['identity']['pid']: row['identity'] for row in read_rows(PRIOR / 'process_roles.jsonl')
        if row.get('event') in ('role_discovered', 'role_evidence_update')}
    exits = {row['pid']: row for row in outer['owned_process_exit_records']}
    force = read_rows(PRIOR / 'force_events.jsonl')
    requests = [row for row in force if row['event'] == 'request']
    require(len(requests) == 3 and all(identities[row['pid']]['role'] == closeout.CORE
        and identities[row['pid']]['creation_filetime'] == row['creation_filetime']
        and exits[row['pid']]['creation_filetime'] == row['creation_filetime']
        and exits[row['pid']]['actual_exit_code'] == 124 for row in requests),
        'The three historical forced CORE identities must remain failed')
    reference = frozen.get('prior_settling_analysis_reference') or {}
    require(set(reference) == {'path', 'sha256'} and reference['path'] == ANALYSIS
        and sha(ROOT / ANALYSIS) == reference['sha256'], 'Historical raw analysis binding differs')
    analysis = read_json(ROOT / ANALYSIS)
    require(analysis.get('status') == 'COMPLETE' and analysis.get('raw_unchanged') is True
        and analysis.get('scalar_comparisons') == 720 and analysis.get('diagnostic_capture_complete') is True
        and all(refs.get(k) == v for k, v in analysis['provenance'].items()),
        'Historical independent analysis does not bind accepted raw acquisition')
    return True


def validate_frozen(frozen, *, index=None):
    require(not any(k in frozen for k in ('prior_drive_reference', 'prior_drive_analysis_reference',
        'prior_readiness_reference', 'prior_diagnosis_reference')), 'Compact closeout has independent direct references')
    return previous.validate_frozen(frozen, index=index, candidate_contract=contract,
        required_sources=REQUIRED, cpu_sources=NEW_CPU_SOURCES, reference_validator=read_prior,
        first_reason='bounded_compact_closeout')


def same_execution(left, right):
    return previous.same_execution(left, right, common_keys=COMMON)


def admit_case(index, frozen, state, *, shared):
    return previous.admit_case(index, frozen, state, shared=shared, candidate_contract=contract,
        common_keys=COMMON, reference_validator=read_prior, first_reason='bounded_compact_closeout')


def interval_contract():
    return previous.interval_contract(contract)


def hydrate(entry, attempt, *, candidate_contract=contract):
    from _cr12_compact_evidence import hydrate_entry
    return hydrate_entry(entry, attempt, expected_attempt=str(Path(attempt).resolve()),
        expected_profile=candidate_contract.CANDIDATE)


def review_hydrated(decoded, attempt, *, shared, candidate_contract=contract):
    """Reusable for new four-sample runs and separately labelled historical CPU replay."""
    entry = decoded['entry']
    result = previous.raw_checks(entry, attempt, shared=shared, candidate_contract=candidate_contract,
        allow_prefix=True, raw_rows=decoded['raw_rows'], disk_seal=decoded['sealed_probe'])
    runtime = entry.get('runtime') or {}
    complete = result.get('acquisition_window_complete', result['complete'])
    statistics = readiness_statistics(result.get('statistics_input_rows', result.get('speed_sequence', [])),
        expected_samples=candidate_contract.SAMPLE_LIMIT, h=candidate_contract.H,
        time_tolerance_s=candidate_contract.TIME_TOLERANCE_S, window_complete=complete,
        truncation_reason=None if complete else runtime.get('first_failure'))
    if complete or result.get('valid_failure_prefix'):
        if not exact(statistics, runtime.get('readiness_persistence')):
            result['errors'].append('Compact reconstruction persistence differs from independently replayed native samples')
            result.update(complete=False, valid_failure_prefix=False, capture_status=candidate_contract.PARTIAL)
    result.update(compact_seal_verified=True, prefix_verification=decoded['prefix_verification'],
        readiness_persistence=statistics, native_target_constancy=target_constancy(result.get('target_evidence') or {}),
        motion_qualification=False)
    return result


def raw_checks(entry, attempt, *, shared, candidate_contract=contract):
    try:
        decoded = hydrate(entry, attempt, candidate_contract=candidate_contract)
        return review_hydrated(decoded, attempt, shared=shared, candidate_contract=candidate_contract)
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        return dict(complete=False, valid_failure_prefix=False, compact_seal_verified=False,
            capture_status=candidate_contract.NOT_ESTABLISHED, errors=[repr(exc)], motion_qualification=False)


def timing_checks(entry, outer, attempt, *, require_final_sample=True):
    """Require actual small enter/return records, never infer a missing return."""
    result = dict(complete=False, errors=[], durations_s={}, app_close_returned='UNKNOWN')
    try:
        rows = [row for row in read_rows(Path(attempt) / 'entry_trace.jsonl')
            if row.get('event') == 'closeout_timing']
        require(rows, 'Compact lifecycle timing records missing')
        for row in rows:
            require(row.get('pid') == outer.get('target_pid')
                and all(type(row.get(key)) is int and row[key] > 0
                    for key in ('pid', 'python_thread_id', 'native_thread_id'))
                and type(row.get('monotonic_seconds')) in (int, float)
                and math.isfinite(row['monotonic_seconds']) and row['monotonic_seconds'] >= 0,
                'Compact lifecycle marker identity or monotonic clock differs')
        def one(phase):
            found = [row for row in rows if row.get('phase') == phase]
            require(len(found) == 1, 'Exactly one lifecycle marker required: ' + phase)
            return found[0]
        sample_marked = any(row.get('phase') in ('last_sample_raw_write_begin', 'last_sample_raw_write_return') for row in rows)
        sample_pairs = (('last_sample_raw_write_begin', 'last_sample_raw_write_return'),) if require_final_sample or sample_marked else ()
        for begin, end in sample_pairs + (('compact_seal_begin', 'compact_seal_return'), ('probe_write_begin', 'probe_write_return'),
                ('timeline_stop_begin', 'timeline_stop_return'), ('closing_summary_begin', 'closing_summary_return'),
                ('source_STOPPED_cleanup_begin', 'source_STOPPED_cleanup_return'),
                ('source_on_shutdown_begin', 'source_on_shutdown_return'),
                ('source_views_release_begin', 'source_views_release_return'),
                ('tensor_restore_begin', 'tensor_restore_return')):
            left, right = one(begin), one(end)
            require(rows.index(left) < rows.index(right)
                and all(left[key] == right[key] for key in ('python_thread_id', 'native_thread_id'))
                and left['monotonic_seconds'] <= right['monotonic_seconds'], 'Lifecycle call/return ordering differs: ' + begin)
            result['durations_s'][begin.removesuffix('_begin')] = right['monotonic_seconds'] - left['monotonic_seconds']
        intent, received = one('stop_intent'), one('main_stop_received')
        stopped, skipped, app = one('STOPPED_observed'), one('fabric_restore_skipped'), one('app_close_call_begin')
        require(received.get('owner_active') is False, 'Main stop observed an active owner')
        require((not sample_pairs or intent['monotonic_seconds'] <= one('last_sample_raw_write_begin')['monotonic_seconds'])
            and intent['monotonic_seconds'] <= one('compact_seal_begin')['monotonic_seconds']
            and one('compact_seal_return')['monotonic_seconds'] <= received['monotonic_seconds']
            <= one('timeline_stop_begin')['monotonic_seconds'] <= stopped['monotonic_seconds']
            <= one('source_on_shutdown_begin')['monotonic_seconds'] <= skipped['monotonic_seconds']
            <= one('source_on_shutdown_return')['monotonic_seconds'] <= app['monotonic_seconds'],
            'Stop intent, owner release, STOPPED or private shutdown ordering differs')
        require(one('source_STOPPED_cleanup_return')['monotonic_seconds']
            <= one('source_on_shutdown_begin')['monotonic_seconds'],
            'Original STOPPED cleanup must return before private source shutdown')
        first = entry.get('first_stop_request_monotonic_seconds')
        require(type(first) in (int, float) and math.isfinite(first)
            and first <= intent['monotonic_seconds'], 'Actual earliest stop intent timestamp missing')
        returns = [row for row in rows if row.get('phase') == 'app_close_call_return']
        require(len(returns) <= 1, 'Duplicate App close return')
        if returns:
            require(app['monotonic_seconds'] <= returns[0]['monotonic_seconds'], 'App close return precedes call')
            result['app_close_returned'] = True
            result['durations_s']['app_close_call'] = returns[0]['monotonic_seconds'] - app['monotonic_seconds']
        result.update(complete=True, stop_intent_to_main_stop_s=received['monotonic_seconds'] - first,
            stop_intent_to_app_close_call_s=app['monotonic_seconds'] - first,
            final_sample_markers_required=require_final_sample, final_sample_markers_observed=sample_marked,
            attribution='paired markers bound only their named actual call scopes; no historical unique-cause claim')
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        result['errors'].append(repr(exc))
    return result


def completion_checks(entry, outer, attempt, *, shared):
    try:
        decoded = hydrate(entry, attempt)
        reviewed_entry = decoded['entry']
        raw = review_hydrated(decoded, attempt, shared=shared)
    except (OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError) as exc:
        reviewed_entry = entry
        raw = dict(complete=False, valid_failure_prefix=False, compact_seal_verified=False,
            capture_status=contract.NOT_ESTABLISHED, errors=[repr(exc)], motion_qualification=False)
    completed = previous.completion_checks(reviewed_entry, outer, attempt, shared=shared,
        candidate_contract=contract, reference_validator=read_prior,
        raw_reviewer=lambda *args, **kwargs: raw)
    checks = completed['checks']
    timings = timing_checks(entry, outer, attempt)
    checks.update(compact_seal_integrity=raw.get('compact_seal_verified') is True,
        source_exit_cleanup=closeout.source_cleanup_returned(entry),
        compact_recording_clean=entry.get('compact_recording_failures', []) == []
            and entry.get('secondary_failures') == [],
        lifecycle_timing_complete=timings['complete'],
        app_close_call_observed=entry.get('app_close_started') is True
            and 'app_close_begin' in (outer.get('stage_names') or []))
    roles = read_rows(Path(attempt) / 'process_roles.jsonl') if (Path(attempt) / 'process_roles.jsonl').exists() else []
    frozen = read_json(Path(attempt) / 'preflight.json')
    completed['role_aware_closeout'] = closeout.summarize_closeout(entry, outer,
        outer.get('owned_process_exit_records') or [], roles, policy=frozen['closeout_policy'],
        helper_images=frozen['helper_images'], experiment_pass=all(checks.values()))
    raw['source_cleanup_status'] = 'PRIVATE_EXIT_CLEANUP_RETURNED' if checks['source_exit_cleanup'] else 'NOT_ESTABLISHED'
    raw['lifecycle_timing'] = timings
    raw['artifact_bytes'] = {name: (Path(attempt) / name).stat().st_size for name in
        ('result.json', 'probe_result.json', 'probe_trace.jsonl') if (Path(attempt) / name).exists()}
    return completed


def outcome(entry, outer):
    """A documented engineering repair may follow a failed closeout, never a pass."""
    value = previous.outcome(entry, outer, completion_reason='compact_native_closeout_complete')
    runtime = entry.get('runtime') or {}
    raw = outer.get('transfer_validation') or {}
    captured = raw.get('complete') is True
    passed = outer.get('advance_allowed') is True
    unresolved = outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids', []) != []
    failure = runtime.get('first_failure') or next(iter(entry.get('failures') or []), {})
    category = failure.get('category')
    hard_failure = category in ('MOBILE_NATIVE', 'PHYSICS_GUARD', 'MOUNTED_GEOMETRY_FAILURE',
        'NATIVE_DRIVE_TARGET_API_UNSUPPORTED') or bool(outer.get('native_fault_evidence'))
    closeout_repair = captured and not passed and not unresolved and not hard_failure
    seal_repair = category == 'EVIDENCE_SEAL_INCOMPLETE' and not unresolved and not hard_failure
    recovery = closeout_repair or seal_repair or (value['milestone_stop_required'] is False and not hard_failure)
    stop = passed or unresolved or not recovery
    value.update(milestone_stop_required=stop, milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING',
        milestone_reason='compact_native_closeout_complete' if passed else
            'owned_remainder_unresolved' if unresolved else 'reviewed_compact_closeout_engineering_repair_only'
            if recovery else value['milestone_reason'], diagnostic_capture_complete=captured,
        diagnostic_success=passed, native_closeout_smoke_status='PASS' if passed else 'FAIL',
        native_closeout_tested_sample_count=raw.get('readiness_samples', 0),
        source_cleanup_status=raw.get('source_cleanup_status', 'NOT_ESTABLISHED'),
        engineering_recovery_eligible=recovery and not passed, motion_qualification=False)
    return value

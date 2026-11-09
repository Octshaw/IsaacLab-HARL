"""Cached transport failure evidence only; no simulator or authority operations."""
from __future__ import annotations
import copy
import json
import math
from pathlib import Path


def secondary_once(recorder, exc, phase):
    identity = (phase, type(exc).__name__, str(exc))
    if not any((row.get('phase'), row.get('type'), row.get('message')) == identity
               for row in recorder.result.get('secondary_failures', ())):
        recorder.secondary(exc, phase)


def save_record(recorder, phase):
    """Check strict JSON before Recorder.save can open/truncate its result file."""
    try:
        from _cr12_runtime_support import _json_safe
        json.dumps(_json_safe(recorder.result), allow_nan=False)
        recorder.save()
        return True
    except Exception as exc:
        recorder.result['transport_recording_incomplete'] = dict(
            phase=phase, type=type(exc).__name__, message=str(exc), durable_output='UNKNOWN')
        secondary_once(recorder, exc, phase)
        return False


def _diagnostic_numbers(value, invalid, path='transport_diagnostic'):
    # This is only the diagnostic payload. Invalid numbers remain explicitly
    # invalid, not zero or evidence that a numerical guard passed.
    if isinstance(value, float) and not math.isfinite(value):
        invalid.append(dict(path=path, value=str(value)))
        return None
    if isinstance(value, dict):
        return {key: _diagnostic_numbers(item, invalid, path+'.'+str(key)) for key,item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_diagnostic_numbers(item, invalid, path+'['+str(i)+']') for i,item in enumerate(value)]
    return value


def _tick(value):
    return value if type(value) is int and value >= 0 else None


def protect_cached_physical(recorder, previous):
    """Do not downgrade the two existing cached physical summaries on cleanup."""
    def rank(name, value):
        if not isinstance(value, dict):
            return (-1, -1, -1)
        step = value.get('global_physics_ticks' if name == 'host_summary' else 'business_physics_ticks')
        good = value.get('last_completed_guarded_tick' if name == 'host_summary' else 'last_fully_guarded_tick')
        native = value.get('native') or {}
        record = native.get('last_record') or {}
        clock = record.get('clock')
        return (-1 if _tick(step) is None else step,
                -1 if not clock or _tick(clock[0]) is None else clock[0],
                -1 if _tick(good) is None else good)
    for name, old in previous.items():
        current = recorder.result.get(name)
        if (rank(name, current) < rank(name, old) or
                rank(name, current) == rank(name, old) and isinstance(old, dict) and old.get('failure')
                and isinstance(current, dict) and not current.get('failure')):
            recorder.result[name] = old
            rejected = recorder.result.setdefault('transport_stale_cached_sources_ignored', [])
            if name not in rejected:
                rejected.append(name)


def physical_diagnostic(host, recorder, frozen, primary_error=None, *, diagnostic_tick_limit=120):
    """Copy existing records without Camera/lifecycle/native queries."""
    if type(diagnostic_tick_limit) is not int or diagnostic_tick_limit not in (120,240,840):
        raise ValueError('Only the explicit 120/240/840 diagnostic tick limits are supported')
    result = recorder.result
    previous = result.get('transport_diagnostic', {})
    mobile = result.get('mobile_execution') or {}
    host_summary = result.get('host_summary') or {}
    control = getattr(host, 'mobile_control', None)
    initial = copy.deepcopy(getattr(control, 'initial_snapshot', previous.get('initial_snapshot')))
    native = copy.deepcopy(mobile.get('native'))
    observed = _tick(result.get('completed_physics_steps'))
    good = _tick(mobile.get('last_fully_guarded_tick', host_summary.get('last_completed_guarded_tick')))
    failure = copy.deepcopy(mobile.get('failure'))
    primary = None if primary_error is None else dict(type=type(primary_error).__name__,
        message=str(primary_error), category=getattr(primary_error, 'category', 'runtime_exception'))
    if failure is None and primary is not None:
        failure = dict(primary, observed_physics_steps=observed)
    category = None if failure is None else failure.get('category')
    reason = ('TRANSPORT_GUARD' if category == 'mobile_transport' else
        'OTHER_PHYSICAL_GUARD' if category and (category.startswith('mobile_') or category in
            ('contact','geometry','geometry_guard','frame','PHYSICS_GUARD','JOINT_GUARD')) else
        'ENGINEERING_ERROR' if failure else 'WINDOW_COMPLETE' if observed == diagnostic_tick_limit else 'RUNNING')
    raw_path = getattr(control, 'raw_path', previous.get('raw_path'))
    raw_last = raw_good = None
    raw_error = None
    if raw_path is not None:
        try:
            with Path(raw_path).open(encoding='utf-8') as stream:
                for index,line in enumerate(stream):
                    if index >= diagnostic_tick_limit:
                        raise ValueError(f'Transport diagnostic raw exceeds its fixed {diagnostic_tick_limit}-tick cap')
                    row = json.loads(line)
                    step = _tick(row.get('business_step'))
                    if step is None or observed is None or step > observed:
                        raise ValueError('Saved transport tick cannot be aligned with the observed counter')
                    raw_last = row
                    if row.get('fully_guarded') is True and step == good:
                        raw_good = row
        except Exception as exc:
            raw_error = dict(type=type(exc).__name__, message=str(exc))
            secondary_once(recorder, exc, 'transport_saved_tick_read')
    native_record = None if native is None else native.get('last_record')
    native_clock = None if native_record is None else native_record.get('clock')
    # A root snapshot clock does not establish that a full native sample exists.
    snapshot_clock = None if native is None else native.get('current_native_snapshot_clock')
    initial_clock = None if initial is None else initial.get('clock')
    native_tick = (native_clock[0]-initial_clock[0]
        if native_clock is not None and initial_clock is not None else None)
    raw_tick = None if raw_last is None else _tick(raw_last.get('business_step'))
    stats = getattr(getattr(control, 'session', None), 'stats', {})
    integrator = getattr(getattr(control, 'session', None), 'controller_ref', None)
    counters = dict(warm_ticks=None if initial_clock is None else initial_clock[0], physics_ticks=observed,
        partial_block_ticks=host_summary.get('partial_block_ticks'),
        root_pose_writes=None if native is None else native.get('root_write_calls'),
        root_velocity_writes=None if native is None else native.get('root_velocity_writes'),
        joint_state_writes=None if native is None else native.get('joint_state_writes'),
        camera_begin_calls=None, host_capture_request_starts=None,
        camera_on_count=mobile.get('camera_on_during_navigation'),
        render_calls=host_summary.get('render_count'),
        command_submissions=stats.get('submitted_target_checks', result.get('pose_summary', {}).get('submitted_target_checks')),
        integrator_generation=getattr(integrator, 'generation', None),
        completed_transitions=host_summary.get('total_transitions'))
    return dict(**copy.deepcopy(frozen.get('transport_diagnostic', getattr(control, 'diagnostic', {}))),
        diagnostic_recording_version=2, initial_snapshot=initial,
        completed_business_ticks=observed, last_observed_physics_tick=observed,
        last_fully_guarded_tick=good, stop_reason=reason, first_failure=failure, primary_failure=primary,
        transport_constraint_pass=False if reason=='TRANSPORT_GUARD' else True if reason=='WINDOW_COMPLETE' else None,
        diagnostic_evidence_complete=bool(reason in ('TRANSPORT_GUARD','WINDOW_COMPLETE') and raw_error is None
            and raw_last is not None and raw_last.get('business_step') == observed),
        raw_path=None if raw_path is None else str(raw_path), counters=counters, native=native,
        ordinary_nonterminal_transitions=host_summary.get('total_transitions'),
        original_host_horizon=previous.get('original_host_horizon'),
        original_claim_admission_ticks=previous.get('original_claim_admission_ticks'),
        diagnostic_cap_is_terminal_time_limit=False, original_move_scan_pass=False, moving_mechanism_pass=False,
        physical_evidence=dict(
            initial=dict(clock=initial_clock, source='original initial_snapshot; cached/native provenance retained'),
            last_fully_guarded=dict(tick=good, sample=raw_good, source='existing fully_guarded raw row',
                                   available=raw_good is not None),
            last_observed=dict(tick=observed, native_clock=native_clock, native_sample_tick=native_tick,
                native_stale=None if native_tick is None or observed is None else native_tick != observed,
                native_sample_available=native_record is not None,
                native_clock_source='mobile_execution.native.last_record.clock' if native_clock is not None else 'UNKNOWN',
                native_snapshot_clock=snapshot_clock,
                native_snapshot_clock_source='mobile_execution.native.current_native_snapshot_clock'
                    if snapshot_clock is not None else 'UNKNOWN',
                native_sample=native_record, saved_raw_sample=raw_last,
                saved_raw_sample_available=raw_last is not None, saved_raw_sample_tick=raw_tick,
                raw_stale=None if raw_tick is None or observed is None else raw_tick != observed,
                source='cached mobile_execution.native and existing raw; no new native read'),
            original_pose_summary_final_fields='retained unchanged; may describe the last successful tick',
            raw_read_error=raw_error))


def commit_physical(recorder, candidate):
    previous = recorder.result.get('transport_diagnostic', {})
    old_tick = _tick(previous.get('last_observed_physics_tick', previous.get('completed_business_ticks')))
    new_tick = _tick(candidate.get('last_observed_physics_tick'))
    # Equal/lower repeated observations must not erase a previously stored failure.
    if (old_tick is not None and (new_tick is None or old_tick > new_tick
            or old_tick == new_tick and previous.get('first_failure') is not None)):
        candidate = copy.deepcopy(previous)
    elif previous.get('initial_snapshot') is not None:
        candidate['initial_snapshot'] = copy.deepcopy(previous['initial_snapshot'])
    invalid = copy.deepcopy(candidate.get('nonfinite_diagnostic_values', []))
    candidate = _diagnostic_numbers(candidate, invalid)
    candidate['nonfinite_diagnostic_values'] = invalid
    candidate['numeric_evidence_valid'] = not invalid
    if invalid:
        candidate['diagnostic_evidence_complete'] = False
        secondary_once(recorder, ValueError('Nonfinite diagnostic values: '+str(invalid)), 'transport_diagnostic_numbers')
    try:
        # Clone only after strict serialization succeeds; unsupported objects never
        # replace a previously durable JSON-compatible physical record.
        candidate = json.loads(json.dumps(candidate, allow_nan=False))
    except Exception as exc:
        recorder.result['transport_recording_incomplete'] = dict(
            phase='transport_physical_serialization', type=type(exc).__name__, message=str(exc))
        secondary_once(recorder, exc, 'transport_physical_serialization')
        return False
    recorder.result.update(transport_diagnostic=candidate, case_work_pass=False,
        business_execution_pass=False, original_move_scan_pass=False)
    return save_record(recorder, 'transport_physical_save')

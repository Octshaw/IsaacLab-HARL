"""Post-exit, raw-first review of one fixed M1N1 route and parking window.

The compact journal is authenticated before decoding. Source guards, exact
compiled submissions, response numerics and parking are independent gates;
an observed parking failure cannot erase an earlier valid motion result.
"""
from __future__ import annotations

import copy
import hashlib
import math
from pathlib import Path
import numpy as np

import _cr12_task_station_planar_contract as contract
import _cr12_task_station_planar_handoff as handoff
import _cr12_identifiable_translation_supervision as previous
import _cr12_parking_observation_contract as parking_contract

compact, drive, readiness = previous.compact, previous.drive, previous.readiness
mounted, native, pc, closeout = previous.mounted, previous.native, previous.pc, previous.closeout
ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_task_station_planar_motion.py'
SELF = 'scripts/environments/supervise_cr12_task_station_planar_motion.py'
HELPER = 'scripts/environments/_cr12_task_station_planar_supervision.py'
NEW_CPU_SOURCES = previous.NEW_CPU_SOURCES | {ENTRY, SELF, HELPER} | {
    'scripts/environments/_cr12_task_station_planar_' + name + '.py'
    for name in ('contract', 'runtime', 'adapter', 'handoff')}
REQUIRED = previous.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in previous.COMMON if k not in ('prior_compact_reference', 'design_reference')) + (
    'prior_translation_reference', 'task_motion_design_reference')
PRIOR = ROOT / 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01'
DESIGN = ROOT / 'logs/scan_assignment/20261020_cr12_task_motion_handoff/repro'
REFERENCE_FILES = compact.REFERENCE_FILES
DESIGN_FILES = frozenset(('planar_candidate.json', 'trajectory.csv', 'response_cases.json',
    'response_extensions.json', 'first_boundary_checks.json', 'stop_response_checks.json',
    'controller_handoff.json', 'handoff_contract.json', 'final_integrity.json', 'final_delivery.json'))
PREFIX = 'task_station_planar'
sha, read_json, read_rows, exact, require = previous.sha, previous.read_json, previous.read_rows, previous.exact, previous.require
_events, _one = previous._events, previous._one


def _parking_observation(candidate_contract):
    return candidate_contract.CANDIDATE in (parking_contract.PROFILE, contract.REREAD_PROFILE,
        contract.SLEEP_PROFILE,contract.SLEEP_OFF_PROFILE,contract.ARM_PROFILE,contract.HOLD_CAMERA_PROFILE,
        'cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1')


def read_prior(frozen):
    refs = frozen.get('prior_translation_reference') or {}
    require(set(refs) == REFERENCE_FILES, 'Exact immediate translation artifacts required')
    for name, digest in refs.items():
        require(sha(PRIOR / name) == digest, 'Historical translation changed: ' + name)
    outer = read_json(PRIOR / 'supervisor_result.json')
    observed = outer.get('transfer_validation') or {}
    require(outer.get('candidate') == previous.contract.CANDIDATE
        and observed.get('complete') is True and observed.get('counts', {}).get('consumed_targets') == 83
        and observed.get('counts', {}).get('measurement_rows_complete') == 91
        and outer.get('forced_termination_any') is False
        and outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids') == [],
        'Historical limited translation or closeout facts differ')
    design = frozen.get('task_motion_design_reference') or {}
    require(set(design) == DESIGN_FILES, 'Exact approved task-motion design artifacts required')
    for name, digest in design.items():
        require(sha(DESIGN / name) == digest, 'Approved design changed: ' + name)
    require(read_json(DESIGN / 'final_integrity.json').get('status') == 'PASS'
        and read_json(DESIGN / 'final_delivery.json').get('status') == 'CPU_DELIVERY_AUDIT_PASS',
        'Final corrected design audit is not established')
    return True


def validate_frozen(frozen, *, index=None):
    return drive.validate_frozen(frozen, index=index, candidate_contract=contract,
        required_sources=REQUIRED, cpu_sources=NEW_CPU_SOURCES, reference_validator=read_prior,
        first_reason='bounded_task_station_planar_motion')


def same_execution(left, right):
    return drive.same_execution(left, right, common_keys=COMMON)


def admit_case(index, frozen, state, *, shared):
    return drive.admit_case(index, frozen, state, shared=shared, candidate_contract=contract,
        common_keys=COMMON, reference_validator=read_prior, first_reason='bounded_task_station_planar_motion')


def interval_contract(callbacks=None, *, candidate_contract=contract):
    contract = candidate_contract
    return dict(contract.protocol_manifest(), callback_limit=contract.SOURCE_LIMIT if callbacks is None else callbacks,
        native_pair_clock=True)


def hydrate(entry, attempt, *, candidate_contract=contract):
    return compact.hydrate(entry, attempt, candidate_contract=candidate_contract)


def _source_checks(entry, rows, identity, samples, decisions, *, candidate_contract=contract):
    contract = candidate_contract
    receipts, targets = previous._source_checks(entry, rows, identity, samples, decisions,
        candidate_contract=contract, event_prefix=PREFIX)
    if entry['runtime'].get('drive_evidence_partial_sample_count') == 0:
        count = len(samples)
        require(len(_events(rows,'mounted_drive_target_sample')) == count
            and not _events(rows,'mounted_drive_target_partial')
            and all(len(_events(rows,name)) == 2*count for name in
                ('mounted_drive_target_attempt','mounted_drive_target_raw','mounted_drive_target_success'))
            and sum(r.get('event') == 'mounted_native_getter' and r.get('scope') == 'articulation'
                and r.get('api') in ('get_dof_position_targets','get_dof_velocity_targets') for r in rows) == 2*count
            and targets['attempts'] == targets['successes'] == dict(position=count,velocity=count),
            'Complete source prefix must contain exactly one fresh getter of each target kind per sample')
    compared = targets.pop('samples')
    targets.update(sample_count=len(compared), scalar_comparison_count=sum(
        len(row['comparison']['rows']) for row in compared), samples_ref='mounted_drive_target_sample')
    return receipts, targets


def _submission_checks(rows, plan, baseline_step, decisions, *, candidate_contract=contract):
    contract = candidate_contract
    return previous._submission_checks(rows, plan, baseline_step, decisions,
        candidate_contract=contract, event_prefix=PREFIX)


def forbidden_write_checks(runtime, rows):
    previous.forbidden_write_checks(runtime, rows)
    for api in (runtime.get('mounted_backend') or {}).get('calls', {}):
        require('.write_' not in api, 'Forbidden state writer attempted: '+api)
    for row in rows:
        if row.get('event') in ('mounted_native_getter', 'mounted_native_call'):
            require(not row['api'].startswith('write_'), 'Forbidden native state writer record')
    require(runtime.get('actual_arm_enable') is False
        and runtime.get('scanner_camera') == runtime.get('host_authority') == 'NOT_RUN',
        'Arm, Camera or Host scope changed')
    return True


def _task_request(rows, sample, attempt, *, candidate_contract=contract):
    contract = candidate_contract
    fact = _one(rows, PREFIX + '_request')
    model = pc.KinematicModel.from_derived_urdf(previous.DEFAULT_URDF)
    request = fact['request']
    options = {} if contract.CANDIDATE == globals()['contract'].CANDIDATE else dict(profile=contract.CANDIDATE)
    require(request == handoff.make_fixture_request(model, Path(attempt).name, **options),
        'Fixture request, fixed task world goal or attempt identity changed')
    require(fact['clock']['post_count'] == sample['clock'][0] == 1
        and abs(fact['clock']['completed_time_s']-contract.H) <= contract.TIME_TOLERANCE_S,
        'Fixed task request was not created at the first actual source')
    return request, model


def _acceleration_review(entry, rows, samples, decisions, attempt, *, candidate_contract=contract):
    """Rebuild observations from authenticated native packets, not event verdicts."""
    import _cr12_acceleration_diagnostic_contract as acceleration
    interval_name = PREFIX+'_acceleration_interval'
    recorded = _events(rows, interval_name)
    if candidate_contract.CANDIDATE != acceleration.PROFILE and not _parking_observation(candidate_contract):
        require(not recorded and 'acceleration_diagnostics' not in entry['runtime'],
            'Legacy evidence cannot borrow a new diagnostic policy')
        return None
    require(exact(entry.get('profile'), candidate_contract.profile_manifest())
        and exact(entry.get('protocol'), candidate_contract.protocol_manifest()),
        'Runtime/reviewer acceleration policy versions differ')
    admissions = _events(rows, PREFIX+'_admission')
    require(len(admissions) <= 1, 'Diagnostic policy has repeated admission')
    admission = admissions[0] if admissions else None
    b = None if admission is None else admission['clock']['post_count']
    require(b is None or type(b) is int and 2 <= b <= 4, 'Diagnostic admission clock differs')
    native_rows = _events(rows, 'mounted_native_sample')
    require(len(native_rows) == len(samples), 'Diagnostic native source references differ')
    by_clock = {}
    for raw in recorded:
        key = tuple(raw['observation']['clock'])
        require(key not in by_clock, 'Duplicate durable acceleration interval')
        by_clock[key] = raw
    accumulator = acceleration.AccelerationAccumulator(Path(attempt).name,
        profile=candidate_contract.CANDIDATE)
    options = {}; first_ref = last_ref = first_deviation = None; durable = 0
    used = set()
    for index, (sample, decision) in enumerate(zip(samples, decisions), 1):
        clock = tuple(sample['clock']); relative = 0 if b is None or index <= b else index-b
        evidence = decision['evidence']
        require(evidence['relative_row'] == relative, 'Diagnostic phase cannot precede actual admission')
        reference = None
        if relative:
            baseline = samples[b-1]
            phase_context=None
            if getattr(candidate_contract,'HOLD_CAMERA',False) and relative>1023:
                phase_context=evidence.get('phase_context')
                require(isinstance(phase_context,dict),'Active hold source lacks its entry phase context')
            native_before, native_current = native_rows[index-2:index]
            refs = {name:dict(event='mounted_native_sample', journal_sequence=raw['journal_sequence'],
                clock=list(source['clock'])) for name,raw,source in (
                    ('previous',native_before,samples[index-2]),('current',native_current,sample))}
            scope = dict(policy_version=acceleration.VERSION, profile=candidate_contract.CANDIDATE,
                attempt_id=Path(attempt).name, row=relative, phase=acceleration.phase_for_row(relative,profile=candidate_contract.CANDIDATE,phase_context=phase_context),
                baseline_clock=list(baseline['clock']), admission_ref=dict(event=PREFIX+'_admission',
                    journal_sequence=admission['journal_sequence']),
                expected_articulation_identity=copy.deepcopy(baseline['identity']),
                expected_carrier_identity=copy.deepcopy(baseline['carrier']['identity']), raw_refs=refs)
            if phase_context is not None:scope.update(copy.deepcopy(phase_context))
            options[clock] = dict(acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
                acceleration_scope=scope)
            raw = by_clock.get(clock)
            if raw is None:
                require(index == len(samples) and evidence['status'] != 'COMPLETE'
                    and evidence.get('source_receipt') is None,
                    'Complete post-admission source lacks its durable acceleration observation')
                accumulator.mark_unknown(clock=list(clock), row=relative,
                    reason='interval_not_evaluable_before_execution_failure')
            else:
                expected = acceleration.evaluate_acceleration(samples[index-2], sample,
                    policy=acceleration.RECORD_MODEL_BUDGET_EVENT, scope=scope,
                    thresholds=native.THRESHOLDS, h=candidate_contract.H)
                require(exact(raw['observation'], expected), 'Acceleration values/phase/policy/raw references differ')
                require(native_current['journal_sequence'] < raw['journal_sequence'] < decision['journal_sequence']
                    and raw['legacy_owner_token'] == raw['legacy_accepted_sequence']
                    == decision['legacy_owner_token'] == native_current['legacy_owner_token']
                    and exact(raw['clock'], decision['clock']),
                    'Acceleration observation escaped its controlled current boundary')
                fresh_events = accumulator.observe(expected)
                reference = dict(event=interval_name, journal_sequence=raw['journal_sequence'],
                    row=relative, clock=list(clock))
                first_ref = first_ref or copy.deepcopy(reference)
                last_ref = copy.deepcopy(reference); durable += 1; used.add(clock)
                if fresh_events and first_deviation is None:
                    first_deviation = dict(evidence=copy.deepcopy(fresh_events[0]), raw_ref=copy.deepcopy(reference))
            require(exact(evidence.get('acceleration_interval_ref'), reference),
                'Source decision has a stale acceleration interval reference')
        else:
            require(clock not in by_clock, 'Fresh admission was evaluated with post-admission policy')
        receipt = evidence.get('source_receipt')
        if receipt is not None:
            expected_receipt = dict(policy_version=acceleration.VERSION, profile=candidate_contract.CANDIDATE,
                policy=acceleration.RECORD_MODEL_BUDGET_EVENT if relative else acceleration.STOP_ON_MODEL_BUDGET,
                disposition='MEASURED_AND_DURABLY_RECORDED_NOT_ASSERTED_WITHIN_BUDGET' if relative
                    else 'ORIGINAL_FRESH_CHECKS; FIRST_SAMPLE_HAS_NO_PREVIOUS_PAIR', interval_ref=reference)
            require(exact(receipt.get('acceleration'), expected_receipt),
                'Source receipt misstates acceleration disposition or durable evidence')
    require(used == set(by_clock), 'Acceleration history includes unobserved or cleanup intervals')
    summary = dict(accumulator.summary(), policy_version=acceleration.VERSION,
        profile=candidate_contract.CANDIDATE, attempt_id=Path(attempt).name, durable_interval_count=durable,
        first_interval_ref=first_ref, last_interval_ref=last_ref,
        first_model_deviation_ref=None if first_deviation is None else copy.deepcopy(first_deviation['raw_ref']),
        history_event=interval_name,
        qualification_scope='evaluated native intervals; not a source/consumption or safety certificate')
    runtime = entry['runtime']
    postseal=None
    if not exact(runtime.get('acceleration_diagnostics'), summary) and candidate_contract.CANDIDATE==contract.HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_supervision import review_postseal_model_tail
        postseal=review_postseal_model_tail(entry,rows,summary)
    require((postseal is not None or exact(runtime.get('acceleration_diagnostics'), summary))
        and exact(runtime.get('first_model_deviation'), first_deviation)
        and exact(runtime.get('first_execution_failure'), runtime.get('first_failure')),
        'Sticky model deviation or first execution failure differs from raw history')
    return dict(summary=summary, options=options, first_model_deviation=first_deviation,
        postseal_observation_tail=postseal)


def raw_checks(entry, attempt, *, shared, candidate_contract=contract):
    result = dict(complete=False, protocol_complete=False, valid_failure_prefix=False,
        compact_seal_verified=False, physical_decision_obtained=False, errors=[],
        motion_qualification=False, actual_arm_enable=False, camera_requests=0, host_transactions=0)
    try:
        decoded = hydrate(entry, attempt, candidate_contract=candidate_contract)
        result.update(compact_seal_verified=True, prefix_verification=decoded['prefix_verification'])
        _review_decoded(decoded, attempt, shared=shared, result=result, candidate_contract=candidate_contract)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AssertionError, RuntimeError) as exc:
        result['errors'].append(repr(exc))
    return result


def _response_receipt_check(fact, decision, receipt):
    """Bind response persistence to the already independently reviewed source."""
    evidence = decision['evidence']
    saved = fact.get('source_receipt')
    reference = evidence.get('acceleration_interval_ref')
    require(isinstance(saved, dict) and isinstance(reference, dict)
        and exact(saved, evidence.get('source_receipt'))
        and set(saved.get('checks', [])) == set(receipt['checks'])
        and all(exact(saved.get(k), v) for k,v in receipt.items() if k != 'checks')
        and exact(fact.get('acceleration_interval_ref'), reference)
        and exact(saved.get('acceleration', {}).get('interval_ref'), reference)
        and reference['journal_sequence'] < fact['journal_sequence'] < decision['journal_sequence']
        and fact['legacy_owner_token'] == fact['legacy_accepted_sequence'] == decision['legacy_owner_token']
        and fact['clock'] == decision['clock'],
        'Durable response does not bind its current reviewed source and model interval')


def _parking_step_checks(state, sample, *, row, baseline_clock, decision, fact,
        response_fact, candidate_contract):
    """Recompute the four values and both counters from an already reviewed source."""
    require(_parking_observation(candidate_contract), 'Explicit parking observation profile required')
    measured = candidate_contract.parking_metrics(sample, row=row, baseline_clock=baseline_clock,
        previous_parking_clock=state['last_observed_clock'], parking_policy=parking_contract.VERSION)
    updated = parking_contract.advance(state, measured)
    require(fact is not None and exact(fact['evidence'], measured)
        and exact(fact['window'], updated) and exact(decision['evidence']['parking'], measured),
        'Parking observation values or independent progress/qualification counters differ')
    require(response_fact['journal_sequence'] < fact['journal_sequence'] < decision['journal_sequence']
        and fact['legacy_owner_token'] == fact['legacy_accepted_sequence'] == decision['legacy_owner_token']
        and exact(fact['clock'], decision['clock']),
        'Parking observation escaped its current durable source/response boundary')
    return measured, updated


def _review_decoded(decoded, attempt, *, shared, result, candidate_contract=contract):
    contract = candidate_contract
    entry, rows = decoded['entry'], decoded['raw_rows']
    runtime = entry['runtime']
    require([r['journal_sequence'] for r in rows] == list(range(1, len(rows)+1)), 'Journal sequence differs')
    require(all(r['profile'] == contract.CANDIDATE and r['case_id'] == contract.CASE
        for r in rows if 'guard_schema' in r), 'Wrong raw candidate')
    identity = previous._identity(entry, rows)
    forbidden_write_checks(runtime, rows)
    readiness._common_raw(entry, attempt, rows, limits=contract.LIMITS, disk_seal=decoded['sealed_probe'])
    decisions = _events(rows, 'mounted_drive_evidence_sample')
    samples, _ = previous._samples(rows, identity)
    require(samples and len(samples) == len(decisions) <= contract.SOURCE_LIMIT, 'Source coverage differs')
    model_review = _acceleration_review(entry, rows, samples, decisions, attempt,
        candidate_contract=contract)
    if model_review is not None:
        result.update(acceleration_diagnostics=model_review['summary'],
            first_model_deviation=model_review['first_model_deviation'],
            acceleration_policy_independently_recomputed=True)
        if model_review.get('postseal_observation_tail') is not None:
            result['postseal_observation_tail']=model_review['postseal_observation_tail']
    request, model = _task_request(rows, samples[0], attempt, candidate_contract=contract)
    result.update(observed_native_samples=len(samples), task_source_and_request_binding='PASS',
        observed_target_attempts=len(_events(rows, PREFIX+'_target_before')),
        observed_target_returns=len(_events(rows, PREFIX+'_target_return')),
        observed_target_exceptions=len(_events(rows, PREFIX+'_target_exception')))
    reread=None
    sleep_off=None
    if contract.CANDIDATE==globals()['contract'].REREAD_PROFILE:
        from _cr12_root_body_twist_reread_supervision import review_transaction
        observed=runtime.get('root_body_twist_reread') or {}
        result['root_body_twist_reread']=dict(independently_verified=False,
            trigger_status=observed.get('trigger_status','UNKNOWN'),
            transaction_status=observed.get('transaction_status','UNKNOWN'),
            diagnostic_conclusion='INCONCLUSIVE',projection_source='UNVERIFIED_RUNTIME_SUMMARY')
        reread=review_transaction(entry,rows,samples,decisions,attempt)
        result['root_body_twist_reread']=reread
        result['diagnostic_capture_complete']=reread['transaction_status']=='COMPLETE'
    elif contract.CANDIDATE==globals()['contract'].SLEEP_PROFILE:
        from _cr12_root_link_sleep_state_supervision import review_transaction
        observed=runtime.get('root_link_sleep_state') or {}
        result['root_link_sleep_state']=dict(independently_verified=False,
            trigger_status=observed.get('trigger_status','UNKNOWN'),
            transaction_status=observed.get('transaction_status','UNKNOWN'),
            diagnostic_conclusion='INCONCLUSIVE',projection_source='UNVERIFIED_RUNTIME_SUMMARY')
        reread=review_transaction(entry,rows,samples,decisions,attempt)
        result['root_link_sleep_state']=reread
        result['diagnostic_capture_complete']=reread['transaction_status']=='COMPLETE'
    elif contract.CANDIDATE in (globals()['contract'].SLEEP_OFF_PROFILE,globals()['contract'].ARM_PROFILE,
            globals()['contract'].HOLD_CAMERA_PROFILE,'cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1'):
        from _cr12_sleep_off_intervention_supervision import review_intervention
        sleep_off=review_intervention(entry,rows,samples,decisions,attempt,candidate_contract=contract,
            historical=contract.CANDIDATE not in (globals()['contract'].ARM_PROFILE,
                globals()['contract'].HOLD_CAMERA_PROFILE,'cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1'))
        result['sleep_off_intervention']=sleep_off
    partial = [i for i, row in enumerate(decisions) if row['evidence']['status'] != 'COMPLETE']
    if partial:
        require(partial == [len(decisions)-1], 'Only final source acquisition may be partial')
        _review_partial_source(decoded, attempt, shared=shared, result=result,
            identity=identity, samples=samples, decisions=decisions, request=request, model=model,
            candidate_contract=contract, model_review=model_review)
        if (reread is not None and reread.get('original_guard',{}).get('writer_status')=='NOT_RUN') \
                or (sleep_off is not None and sleep_off.get('original_guard_not_run') is True):
            result['unexecuted_original_guards_cpu_recomputed']=result.get('first_physical_failure')
            result.update(physical_decision_obtained=False,first_physical_failure=None,
                original_hard_and_motion_guards_status='NOT_RUN_AT_DIAGNOSTIC_TERMINAL',
                first_execution_failure=copy.deepcopy(runtime.get('first_failure')))
        return
    receipts, targets = _source_checks(entry, rows, identity, samples, decisions, candidate_contract=contract)
    result.update(source_samples=len(samples), zero_forbidden_writes=True,
        native_target_evidence=targets, original_source_guards='PASS')
    _protocol_checks(entry, rows, samples, decisions, receipts, result, request=request, model=model,
        candidate_contract=contract, model_review=model_review)
    diagnostic_terminal=reread is not None and reread.get('trigger_status')=='OBSERVED'
    serial = shared.sequential_record_checks(entry, attempt,
        require_complete=not runtime.get('first_failure') and not diagnostic_terminal,
        interval_contract=interval_contract(len(decisions), candidate_contract=contract), raw_rows=rows)
    require(serial['complete'], 'Sequential owner/exit proof differs: '+str(serial['errors']))
    result.update(sequential=serial, complete=bool(result['protocol_complete'] and not runtime.get('first_failure')),
        valid_failure_prefix=bool(not result['protocol_complete'] and runtime.get('first_failure')))
    if diagnostic_terminal:
        result['valid_diagnostic_prefix']=True


def _protocol_checks(entry, rows, samples, decisions, receipts, result, *, request, model,
        partial_decision=None, candidate_contract=contract, model_review=None):
    contract = candidate_contract
    observation_profile = _parking_observation(contract)
    runtime = entry['runtime']
    summary = runtime['task_station_planar']
    events = {}
    for raw in rows:
        events.setdefault(raw.get('event'), []).append(raw)
    admitted = events.get(PREFIX+'_admission', [])
    require(len(admitted) <= 1, 'Fresh admission was repeated or recentered')
    b = admitted[0]['clock']['post_count'] if admitted else None
    require(b is None or type(b) is int and 2 <= b <= 4, 'Initialization admission outside 2..4')
    require(len(samples) <= (4 if b is None else b+contract.MEASUREMENT_COUNT), 'Source prefix exceeds window')
    by_response = {r['row']: r for r in events.get(PREFIX+'_response', [])}
    by_endpoint = {r['row']: r for r in events.get(PREFIX+'_endpoint', [])}
    by_park = {r['row']: r for r in events.get(PREFIX+'_parking', [])}
    for suffix, index in (('response', by_response), ('endpoint', by_endpoint), ('parking', by_park)):
        require(len(index) == len(events.get(PREFIX+'_'+suffix, [])), 'Repeated '+suffix+' event')
    admissions, responses, endpoints = [], [], {}
    previous_sample = baseline = plan = stop_baseline = None
    motion = None; first_failure = None; handoff_fact = None
    parking = (parking_contract.initial_state() if observation_profile else
        dict(passed=False, count=0, attempted_count=0, first_clock=None,
            last_clock=None, first_failure=None, status='NOT_ESTABLISHED'))
    original = object.__new__(native.RootMotionWriter)
    original.measurement_dt, original.dt = contract.H, pc.DT
    original.check_counts = {k:0 for k in ('base_native_speed', 'base_actual_increment', 'base_native_acceleration')}
    original.maxima = {}
    for index, (sample, decision, receipt) in enumerate(zip(samples, decisions, receipts), 1):
        ev, stamp = decision['evidence'], sample['clock']
        require(stamp[0] == index and abs(stamp[1]-index*contract.H) <= contract.TIME_TOLERANCE_S,
            'Source clocks must begin at real completed boundary one')
        relative = 0 if b is None or index <= b else index-b
        require(ev['relative_row'] == relative
            and ev['phase'] == ('MEASUREMENT' if relative else 'INITIALIZATION'), 'Source phase/row relabelled')
        saved_receipt = ev['source_receipt']
        require(set(saved_receipt['checks']) == set(receipt['checks'])
            and all(exact(saved_receipt[k], receipt[k]) for k in receipt if k != 'checks'),
            'Receipt does not bind independently reconstructed source')
        if previous_sample is not None:
            motion_options = {} if model_review is None else model_review['options'].get(tuple(stamp), {})
            pair = contract.pair_metrics(previous_sample, sample, **motion_options)
            original.last = previous_sample
            # This CPU sink receives independently reconstructed observations;
            # it never writes or substitutes a missing durable runtime record.
            writer_options = dict(motion_options, acceleration_sink=lambda observation: None) if motion_options else {}
            metrics = {}; original._check_base_motion_limits(sample, metrics, **writer_options)
            saved_motion = ev['original_motion']
            require(saved_motion is not None and saved_motion['checks_passed'] is True
                and saved_motion['clock'] == list(stamp) and saved_motion['previous_clock'] == list(previous_sample['clock'])
                and exact(saved_motion['same_point_pair'], pair)
                and all((math.isclose(saved_motion[k], v, rel_tol=1e-10, abs_tol=1e-12)
                    if isinstance(v, (int, float)) else exact(saved_motion[k], v)) for k,v in metrics.items()),
                'Original same-point motion diagnostics differ')
            reference = samples[0]['root_pose'] if not relative else contract._xyzw(
                plan['targets_xyzw'][min(relative-1, contract.TARGET_COUNT-1)])
            require(exact(saved_motion['reference_pose'], contract.plain(reference)), 'Original tracking reference changed')
            for name, pose in (('root', sample['root_pose']), ('carrier', sample['carrier']['pose'])):
                pe, ae = pc.pose_error(pose, reference)
                require(pe <= native.THRESHOLDS['position_tracking_m']
                    and ae <= native.THRESHOLDS['rotation_tracking_rad'], 'Original '+name+' tracking failed')
            fd = native.interval_twist(previous_sample['root_pose'], sample['root_pose'], contract.H)
            require(exact(saved_motion['interval_twist_w'], fd.tolist())
                and saved_motion['fd_denominator_s'] == contract.H and pair['passed'], 'Original FD/pair gate differs')
        else:
            require(ev['original_motion'] is None, 'Invented pre-first-sample actual')
        if not relative:
            candidate_plan = None
            if previous_sample is not None:
                try:
                    candidate_plan = contract.compile_trajectory(sample)
                except ValueError:
                    # The formal admission function records a fresh input-domain
                    # rejection as a physical no-admission decision.
                    pass
            admission = contract.admission_metrics(previous_sample, sample,
                previous_receipt=None if previous_sample is None else receipts[index-2],
                current_receipt=receipt, plan=candidate_plan)
            require(exact(ev['admission'], admission), 'Fresh online admission formula differs')
            admissions.append(admission)
            if admission['passed']:
                require(index == b, 'First admissible boundary was not selected')
                plan, baseline = candidate_plan, sample
                fact, saved = admitted[0], admitted[0]['evidence']
                require(exact(saved['baseline'], contract.plain(sample))
                    and exact(saved['previous'], contract.plain(previous_sample))
                    and exact(saved['admission'], admission) and exact(saved['plan'], contract.plain(plan)),
                    'Frozen baseline, M0, complete quantized plan or admission differs')
                for key, rec in (('previous_receipt', receipts[index-2]), ('current_receipt', receipt)):
                    require(set(saved[key]['checks']) == set(rec['checks'])
                        and all(exact(saved[key][k], rec[k]) for k in rec if k != 'checks'), 'Admission receipt differs')
                ref = dict(event=PREFIX+'_admission', targets_sha256=hashlib.sha256(
                    plan['targets_xyzw'].tobytes()).hexdigest(), baseline_clock=list(stamp))
                require(exact(saved['plan_ref'], ref) and exact(summary['plan_ref'], ref)
                    and saved['request_ref'] == PREFIX+'_request'
                    and fact['journal_sequence'] < decision['journal_sequence'], 'Plan identity/order differs')
            else:
                require(b is None or index < b, 'Accepted baseline failed actual admission')
        else:
            require(plan is not None and baseline is not None, 'Response before fresh admission')
            response = contract.response_metrics(baseline, previous_sample, sample,
                row=relative, plan=plan, stop_baseline=stop_baseline, **motion_options)
            fact = by_response.get(relative)
            require(fact is not None and exact(fact['evidence'], response) and exact(ev['response'], response)
                and fact['target_index'] == (relative-1 if relative <= contract.TARGET_COUNT else None),
                'Response or target-to-consumption mapping differs')
            if model_review is not None:
                _response_receipt_check(fact, decision, receipt)
            responses.append(dict(row=relative, result=response, source_sequence=decision['journal_sequence']))
            if not response['passed']:
                require(index == len(samples), 'Acquisition continued after failed response')
                first_failure = dict(layer='PLANAR_RESPONSE', row=relative, clock=list(stamp), failures=response['failures'])
            else:
                if relative in contract.ENDPOINT_ROWS:
                    endpoint = contract.endpoint_metrics(baseline, sample, plan)
                    endpoints[str(relative)] = endpoint
                    require(relative in by_endpoint and exact(by_endpoint[relative]['evidence'], endpoint),
                        'Fixed endpoint evidence differs')
                if relative == contract.TARGET_COUNT:
                    stop_baseline = sample
                    motion = dict(status='PASS', row=relative, clock=list(stamp),
                        target_attempts=contract.TARGET_COUNT, target_returns=contract.TARGET_COUNT,
                        consumed_targets=contract.TARGET_COUNT, central_rows_passed=4,
                        endpoint=endpoints[str(relative)])
                    m = _one(rows, PREFIX+'_motion_complete')
                    require(exact(m['evidence'], motion) and exact(ev['motion_complete'], motion)
                        and m['journal_sequence'] < by_park[relative]['journal_sequence'],
                        'Motion completion must be independently saved before PARK')
                if relative >= contract.TARGET_COUNT:
                    p = by_park.get(relative)
                    if observation_profile:
                        park, parking = _parking_step_checks(parking, sample, row=relative,
                            baseline_clock=baseline['clock'], decision=decision, fact=p,
                            response_fact=fact, candidate_contract=contract)
                        if not park['passed']:
                            require(index == len(samples), 'Observation continued after a non-speed parking failure')
                            first_failure = dict(layer='PARKING_OBSERVATION_HARD_FAILURE', row=relative,
                                clock=list(stamp), failures=park['failures'])
                    else:
                        park = contract.parking_metrics(sample, row=relative,
                            baseline_clock=baseline['clock'], previous_parking_clock=parking['last_clock'])
                        parking['attempted_count'] += 1
                        if parking['first_clock'] is None: parking['first_clock'] = list(stamp)
                        if park['passed']:
                            parking['count'] += 1; parking['last_clock'] = list(stamp)
                            parking['passed'] = parking['count'] == contract.PARK_COUNT
                            parking['status'] = 'PASS' if parking['passed'] else 'PREFIX_ONLY'
                        else:
                            parking['status'] = 'NOT_ESTABLISHED'
                            parking['first_failure'] = dict(row=relative, clock=list(stamp), evidence=park)
                            require(index == len(samples), 'Fixed PARK slid or continued after its first invalid sample')
                            first_failure = dict(layer='FIXED_WINDOW_PARK', row=relative, clock=list(stamp), failures=park['failures'])
                        require(p is not None and exact(p['evidence'], park) and exact(p['window'], parking)
                            and exact(ev['parking'], park), 'Fixed PARK state/numeric projection differs')
                    if relative == contract.MEASUREMENT_COUNT and park['passed']:
                        handoff_facts = events.get(PREFIX+'_handoff', [])
                        require(len(handoff_facts) <= 1, 'Repeated readonly analysis event')
                        handoff_fact = handoff_facts[0] if handoff_facts else None
                        require(observation_profile or handoff_fact is not None, 'Readonly export missing')
                        if handoff_fact is not None:
                            require(p['journal_sequence'] < handoff_fact['journal_sequence']
                                < decision['journal_sequence'], 'Readonly export escaped final same source boundary')
        previous_sample = sample
    submission = _submission_checks(rows, plan, b, decisions, candidate_contract=contract)
    successful = sum(r['result']['passed'] for r in responses)
    consumed = sum(r['row'] <= contract.TARGET_COUNT and r['result']['passed'] for r in responses)
    stop = [r for r in responses if r['row'] in contract.NO_SUBMISSION_ROWS]
    central = [r for r in responses if r['row'] in contract.CENTRAL_ROWS]
    counts = dict(admission_completed=b, source_valid_samples=len(samples), original_pair_checks=max(0,len(samples)-1),
        target_attempts=submission['attempts'], target_returns=submission['returns'], target_exceptions=submission['exceptions'],
        measurement_rows_attempted=len(responses)+int(partial_decision is not None and partial_decision['evidence']['relative_row']>0),
        measurement_rows_complete=successful, consumption_observations=sum(r['row']<=contract.TARGET_COUNT for r in responses),
        consumed_targets=consumed, no_submission_intervals=sum(r['result']['passed'] for r in stop),
        central_rows_passed=sum(r['result']['passed'] for r in central))
    require(all(exact(summary.get(k), v) for k,v in counts.items()), 'Planar summary counters differ from raw prefix')
    require(runtime['target_attempts'] == submission['attempts'] and runtime['target_returns'] == submission['returns']
        and runtime['responses'] == consumed and runtime['holds'] == counts['no_submission_intervals']
        and runtime['measured_intervals'] == successful, 'Outer counters differ from raw prefix')
    require(exact(summary['parking'], parking) and exact(summary['motion_complete'], motion), 'Motion/PARK projection differs')
    if observation_profile:
        require(runtime.get('parking_policy') == parking_contract.VERSION
            and runtime.get('parking_observation_complete') is parking['observed_complete']
            and exact(runtime.get('first_speed_failure'), parking['first_speed_failure'])
            and runtime.get('readonly_analysis_status') == summary['handoff']['status']
            and runtime.get('control_authority') == 'NONE' and runtime.get('analysis_use') == 'READONLY_ANALYSIS',
            'Observation policy, speed failure or no-authority projection differs')
    require(len(by_response) == len(responses) and len(by_park) == parking['attempted_count']
        and len(by_endpoint) == len(endpoints), 'Extra response, endpoint or PARK record')
    if motion is None: require(not events.get(PREFIX+'_motion_complete'), 'Unestablished motion marked complete')
    exported = _handoff_checks(entry, rows, samples, decisions, receipts, request, model,
        summary, parking, motion, handoff_fact, b, candidate_contract=contract,
        model_summary=None if model_review is None else model_review['summary'])
    no_admission = b is None and len(samples) == 4 and not any(a['passed'] for a in admissions)
    complete = bool(motion is not None and successful == contract.MEASUREMENT_COUNT
        and submission['attempts'] == submission['returns'] == consumed == contract.TARGET_COUNT
        and not submission['exceptions'] and (parking['observed_complete'] if observation_profile
            else parking['passed'] and exported['exported']))
    failed_gates = [] if first_failure is None else [f['gate'] for f in first_failure['failures']]
    def failure_status(keys, success):
        return 'PASS' if success else 'FAIL' if any(any(k in gate for k in keys) for gate in failed_gates) else 'NOT_ESTABLISHED'
    central_linear = len(central) == 4 and all(not any('central_' in f['gate'] and 'linear' in f['gate']
        for f in r['result']['failures']) for r in central)
    central_angular = len(central) == 4 and all(not any('central_' in f['gate'] and 'angular' in f['gate']
        for f in r['result']['failures']) for r in central)
    layers = dict(TASK_SOURCE_AND_REQUEST_BINDING='PASS',
        PLANAR_MOTION_START_ADMISSION='PASS' if b is not None else 'NOT_ESTABLISHED',
        CARRIER_TARGET_CONSUMPTION=failure_status(('consumption',), consumed == contract.TARGET_COUNT),
        AGV_TRANSLATION_PROPAGATION=failure_status(('propagation_m','translation_gain','lateral'), motion is not None),
        # AGV yaw gain is diagnostic; the executed full-orientation checks own
        # this layer. A carrier response gain is not an AGV station check.
        AGV_YAW_PROPAGATION=failure_status(('frozen_M0_propagation_rad','actual_agv_fixed_station_rotation_rad'), motion is not None),
        FIXED_LINEAR_VELOCITY_WITNESS='PASS' if central_linear else 'FAIL' if any(
            'central_' in g and 'linear' in g for g in failed_gates) else 'NOT_ESTABLISHED',
        FIXED_ANGULAR_VELOCITY_WITNESS='PASS' if central_angular else 'FAIL' if any(
            'central_' in g and 'angular' in g for g in failed_gates) else 'NOT_ESTABLISHED',
        BASE_AT_TASK_STATION='PASS' if motion is not None else failure_status(('fixed_station','endpoint'), False),
        FIXED_WINDOW_PARK='PASS' if parking['passed'] else 'NOT_ESTABLISHED',
        READONLY_HANDOFF_EXPORT='PASS' if exported['exported'] else 'NOT_ESTABLISHED',
        ARM_CPU_PREVIEW=exported['preview_status'])
    result.update(acquisition_complete=complete,
        protocol_complete=complete and (observation_profile or exported['preview_status'] == 'ARM_CPU_PREVIEW_ACCEPTED'),
        physical_decision_obtained=bool(complete or no_admission or first_failure),
        planar_motion_status='PASS' if motion is not None else 'FAIL' if first_failure else 'NOT_ESTABLISHED',
        layers=layers, admission_completed=b, admission_recomputed=admissions,
        plan_ref=summary['plan_ref'], compiled_plan_metrics=None if plan is None else contract.plain(plan['metrics']),
        endpoints=endpoints, counts=counts, parking=parking, readonly_handoff=exported,
        first_physical_failure=first_failure, original_hard_and_motion_guards_status='PASS',
        response_row_count=len(responses), response_raw_ref=PREFIX+'_response',
        submission_chain=dict(attempts=submission['attempts'], returns=submission['returns'],
            exceptions=submission['exceptions'], raw_ref=PREFIX+'_target_before/return/exception'),
        parking_qualification=parking['passed'], parking_qualification_scope='UNCHANGED_AUTHORED_TARGETS fixed 121 samples',
        mechanism_qualification=False, source_request_sha256=request['request_sha256'])
    if model_review is not None:
        result['first_execution_failure'] = copy.deepcopy(first_failure or runtime.get('first_failure'))
    if observation_profile:
        result.update(parking_observation_complete=parking['observed_complete'],
            parking_observation_status=parking['observation_status'],
            first_speed_failure=copy.deepcopy(parking['first_speed_failure']),
            parking_policy_independently_recomputed=True, control_authority='NONE')
        result['layers']['PARKING_OBSERVATION'] = parking['observation_status']
    return plan


def _native_preview_sample(sample):
    """Replay NativeBaseProvider.read's C-order arm-Jacobian copy, without changing values."""
    result = dict(sample)
    # NativeBaseProvider.read selects arm columns and calls .copy() (C order).
    # The independent packet decoder's advanced indexing produces F order.
    # Match the provider's arithmetic layout for exact DLS replay only after
    # independent source checks; hashes and numeric comparisons stay exact.
    result['jacobian'] = np.array(sample['jacobian'], dtype=np.float64, order='C', copy=True)
    return result


def _handoff_checks(entry, rows, samples, decisions, receipts, request, model, summary, parking, motion, fact, b,
        *, candidate_contract=contract, model_summary=None):
    contract = candidate_contract
    observation_profile = _parking_observation(contract)
    if fact is None:
        if observation_profile:
            failures = _events(rows, PREFIX+'_analysis_failure')
            require(len(failures) <= 1 and not _events(rows, PREFIX+'_handoff'),
                'Repeated or contradictory readonly analysis outcome')
            if failures:
                failure = failures[0]
                require(motion is not None and parking['observed_complete']
                    and len(samples) == b+contract.MEASUREMENT_COUNT,
                    'Analysis failure is outside the complete observation boundary')
                reference = dict(event=PREFIX+'_analysis_failure', journal_sequence=failure['journal_sequence'])
                expected = dict(status='READONLY_ANALYSIS_ERROR', analysis_ref=None, snapshot_ref=None,
                    preview_status='NOT_RUN', error_ref=reference)
                require(exact(summary['handoff'], expected)
                    and exact(decisions[-1]['evidence']['handoff'], expected)
                    and exact(entry['runtime'].get('first_analysis_error'),
                        dict(error=failure['error'], raw_ref=reference))
                    and failure['legacy_owner_token'] == failure['legacy_accepted_sequence']
                        == decisions[-1]['legacy_owner_token']
                    and exact(failure['clock'], decisions[-1]['clock'])
                    and _events(rows, PREFIX+'_parking')[-1]['journal_sequence']
                        < failure['journal_sequence'] < decisions[-1]['journal_sequence'],
                    'Readonly analysis failure lacks its current durable error evidence')
                require(failure['error'].get('category') != 'READONLY_ANALYSIS_SOURCE_INVALID',
                    'Required analysis source failure cannot be downgraded to optional preview failure')
                return dict(exported=False, analysis_recorded=True, status=expected['status'],
                    preview_status='NOT_RUN', first_analysis_error=entry['runtime']['first_analysis_error'],
                    actual_arm_enable=False, control_authority='NONE')
            diagnostic_endpoint=(contract.CANDIDATE==globals()['contract'].REREAD_PROFILE
                and entry['runtime'].get('root_body_twist_reread',{}).get('endpoint_reached') is True) or (
                contract.CANDIDATE==globals()['contract'].SLEEP_PROFILE
                and entry['runtime'].get('root_link_sleep_state',{}).get('endpoint_reached') is True)
            require(not parking['observed_complete'] or entry['runtime'].get('first_failure') or diagnostic_endpoint,
                'Complete observation lacks a durable analysis outcome')
        require(not _events(rows, PREFIX+'_handoff')
            and summary['handoff'] == dict(status='NOT_ESTABLISHED', snapshot_ref=None, preview_status='NOT_RUN'),
            'Readonly handoff was fabricated before its full fixed window')
        return dict(exported=False, preview_status='NOT_RUN')
    require(motion is not None and (parking['observed_complete'] if observation_profile else parking['passed'])
        and len(samples) == b+contract.MEASUREMENT_COUNT,
        'Handoff lacks complete motion and fixed PARK')
    if observation_profile:
        require(not _events(rows, PREFIX+'_analysis_failure'),
            'Analysis result overlaps an implementation failure event')
    before = _events(rows, PREFIX+'_target_before')[-1]
    last_target = dict(target_index=902, attempted=True, returned=True, exception=None,
        expected_consumption_clock=[b+903,(b+903)*contract.H], before_context=before['before_context'],
        consumed=True, consumed_clock=[b+903,(b+903)*contract.H])
    require(exact(summary['last_target'], last_target) and summary['pending_target'] is None,
        'Last command/consumption identity differs')
    initial = _one(rows, 'mounted_readiness_controller_created')['state']
    ev = decisions[-1]['evidence']
    # Receipt checks are a set; retain its actual ordered serialization for a
    # byte-identical snapshot hash after checking the independently rebuilt set.
    model_options = {} if model_summary is None else dict(acceleration_diagnostics=model_summary)
    operation = handoff.export_readonly_analysis if observation_profile else handoff.export_readonly_handoff
    calculated = operation(_native_preview_sample(samples[-1]), model=model, request=request,
        controller=ev['controller'], initial_controller=initial, drive_targets=ev['drive_targets'],
        frozen_targets=contract.freeze_targets(decisions[0]['evidence']['drive_targets']),
        baseline_completed=b, last_target=last_target, pending_target=None, parking=parking,
        source_receipt=ev['source_receipt'], context=ev['drive_targets']['context'],
        joint_limits=entry['runtime']['mounted_backend']['parameter_admission']['joints']['get_dof_limits'],
        **model_options)
    require(exact(fact['evidence'], calculated), 'Readonly snapshot or CPU preview differs from raw actual state')
    reference = dict(event=PREFIX+'_handoff', journal_sequence=fact['journal_sequence'])
    expected = dict(status=calculated['status'], snapshot_ref=reference,
        preview_status=calculated['preview']['status'])
    if observation_profile:
        expected.update(analysis_ref=reference, error_ref=None,
            snapshot_ref=reference if calculated.get('snapshot') is not None else None)
        error = ((calculated.get('error') or calculated['preview'].get('error'))
            if calculated.get('status') == 'READONLY_ANALYSIS_ERROR'
            or calculated['preview']['status'] == 'CPU_PREVIEW_ERROR' else None)
        expected_error = None if error is None else dict(error=error, raw_ref=reference)
        require(exact(entry['runtime'].get('first_analysis_error'), expected_error),
            'Analysis error projection differs from its independently recomputed result')
    require(exact(summary['handoff'], expected) and exact(ev['handoff'], expected)
        and fact['legacy_owner_token'] == decisions[-1]['legacy_owner_token'], 'Handoff owner/reference differs')
    snapshot = calculated.get('snapshot')
    value = dict(exported=snapshot is not None, snapshot_ref=expected['snapshot_ref'],
        snapshot_sha256=None if snapshot is None else snapshot['snapshot_sha256'],
        preview_status=calculated['preview']['status'], actual_arm_enable=False, camera_requests=0, host_transactions=0)
    if observation_profile:
        value.update(analysis_recorded=True, analysis_ref=reference, status=calculated['status'],
            snapshot_status=calculated['snapshot_status'], control_authority='NONE',
            first_analysis_error=expected_error)
    return value


def _review_partial_source(decoded, attempt, *, shared, result, identity, samples, decisions, request, model,
        candidate_contract=contract, model_review=None):
    contract = candidate_contract
    entry, rows = decoded['entry'], decoded['raw_rows']
    current, partial = samples[-1], decisions[-1]
    valid_samples, valid_decisions = samples[:-1], decisions[:-1]
    contact_failures, contact_errors = _partial_contact_failures(entry, rows, current, partial, candidate_contract=contract)
    if not valid_samples:
        failure = entry['runtime'].get('first_failure') or {}
        raw_failure = _events(rows,'mounted_guard_failure')
        require(failure and raw_failure and raw_failure[0]['message'] == failure['message']
            and raw_failure[0]['error_type'] == failure['type'], 'First partial source lacks its original durable error')
        require(not _events(rows,PREFIX+'_target_before'), 'Target preceded the first valid source')
        serial = shared.sequential_record_checks(entry,attempt,require_complete=False,
            interval_contract=interval_contract(len(decisions), candidate_contract=contract),raw_rows=rows)
        require(serial['complete'],'First partial source owner/exit proof differs: '+str(serial['errors']))
        result.update(source_samples=0,zero_forbidden_writes=True,valid_failure_prefix=True,
            physical_decision_obtained=bool(contact_failures),last_good_clock=None,
            last_observed_clock=list(current['clock']),partial_source_clock=list(current['clock']),
            original_source_guards='NO_COMPLETE_SOURCE_PREFIX',
            original_hard_and_motion_guards_status='FAIL' if contact_failures else 'INCONCLUSIVE',
            first_physical_failure=dict(layer='ORIGINAL_CONTACT',row=0,clock=list(current['clock']),
                failures=contact_failures) if contact_failures else None,
            contact_prefix_verification_errors=contact_errors,sequential=serial)
        return
    clocks = {tuple(s['clock']) for s in valid_samples}
    prefix_rows = [r for r in rows if r.get('event') != 'mounted_contact_sample' or tuple(r['clock']) in clocks]
    prefix_entry = dict(entry, runtime=dict(entry['runtime'], mounted_backend=dict(
        entry['runtime']['mounted_backend'], contacts=[r for r in entry['runtime']['mounted_backend']['contacts']
            if tuple(r['clock']) in clocks])))
    receipts, targets = _source_checks(prefix_entry, prefix_rows, identity, valid_samples, valid_decisions,
        candidate_contract=contract)
    result.update(source_samples=len(valid_samples), native_target_evidence=targets,
        zero_forbidden_writes=True, original_source_guards='VALID_PREFIX',
        partial_source_clock=list(current['clock']), last_good_clock=list(valid_samples[-1]['clock']),
        last_observed_clock=list(current['clock']))
    plan = _protocol_checks(entry, rows, valid_samples, valid_decisions, receipts, result,
        request=request, model=model, partial_decision=partial, candidate_contract=contract,
        model_review=model_review)
    motion_options = {} if model_review is None else model_review['options'].get(tuple(current['clock']), {})
    failures = previous._partial_physical_failures(entry, rows, valid_samples, current, plan,
        candidate_contract=contract, event_prefix=PREFIX, motion_options=motion_options)
    failures.extend(contact_failures)
    failure = entry['runtime'].get('first_failure') or {}
    raw_failure = _events(rows, 'mounted_guard_failure')
    require(failure and raw_failure and raw_failure[0]['message'] == failure['message']
        and raw_failure[0]['error_type'] == failure['type'], 'Partial source lost its durable first failure')
    require(not any(r['journal_sequence'] > partial['journal_sequence']
        for r in _events(rows, PREFIX+'_target_before')), 'Target after failed source')
    serial = shared.sequential_record_checks(entry, attempt, require_complete=False,
        interval_contract=interval_contract(len(decisions), candidate_contract=contract), raw_rows=rows)
    require(serial['complete'], 'Failed source prefix owner/exit proof differs: '+str(serial['errors']))
    result.update(complete=False, protocol_complete=False, valid_failure_prefix=True,
        physical_decision_obtained=bool(failures), original_hard_and_motion_guards_status='FAIL' if failures else 'INCONCLUSIVE',
        first_physical_failure=dict(layer='ORIGINAL_SOURCE', row=partial['evidence']['relative_row'],
            clock=list(current['clock']), failures=failures) if failures else None,
        contact_prefix_verification_errors=contact_errors,sequential=serial)
    if model_review is not None:
        result['first_execution_failure'] = copy.deepcopy(result['first_physical_failure'] or failure)


def _partial_contact_failures(entry, rows, sample, decision, *, candidate_contract=contract, contact_index=None):
    contract = candidate_contract
    """A failed group can prove a forbidden pair without fabricating its tail."""
    from _cr12_asset_math import BODY_NAMES
    geometry=entry['carrier_configuration']['evidence']['geometry']
    clock=list(sample['clock']); owner=decision['legacy_owner_token']
    failures=[]; errors=[]
    if contact_index is None:contact_index=mounted._contact_getter_index(rows)
    for row in contact_index['contacts_by_clock'].get(tuple(clock),[]):
        if row['clock'] != clock: continue
        try:
            name=row['body']; evidence=row['evidence']; meta=evidence['identity']
            require(name in set(BODY_NAMES)|{'carrier'},'Unknown contact sensor body')
            if name=='carrier':
                path=contract.BODY_PATH
                filters=list(geometry['body_paths'].values())+[previous.scene.GROUND]
            else:
                path=geometry['body_paths'][name]; bi=BODY_NAMES.index(name)
                filters=[geometry['body_paths'][other] for j,other in enumerate(BODY_NAMES) if abs(bi-j)>1]
                if name!='agv': filters.append(previous.scene.GROUND)
                filters.append(contract.BODY_PATH)
            require(row['native_dt_s']==contract.H and row['source']=='direct_native_contact_view'
                and row['lab_sensor_timestamp']=='NOT_APPLICABLE' and meta['sensor_paths']==[path]
                and meta['sensor_count']==1 and meta['filter_count']==len(filters)
                and set(meta['filter_paths'])==set(filters)
                and meta['source']=='same_numpy_simulation_contact_child' and meta['native_view_id']
                and row['legacy_owner_token']==row['legacy_accepted_sequence']==owner,
                'Partial contact sensor/filter/clock/owner identity differs')
            earlier=next((r for r in contact_index['contacts_by_body'].get(name,[])
                if r['body']==name and r['journal_sequence']<row['journal_sequence']),None)
            if earlier is not None: require(exact(earlier['evidence']['identity'],meta),'Contact view changed')
            force=np.asarray(evidence['force_matrix'],dtype=float)
            net=np.asarray(evidence['net_forces'],dtype=float)
            require(force.shape==(1,len(filters),3) and net.shape==(1,3)
                and np.isfinite(force).all() and np.isfinite(net).all(),'Partial contact packet shape/finite gate')
            for api,values in (('get_contact_force_matrix',force),('get_net_contact_forces',net)):
                packets=[r for r in contact_index['getters_by_key'].get(('contact:'+name,api,tuple(clock)),[])
                    if r['scope']=='contact:'+name and r['api']==api and r['before_clock']==clock]
                require(len(packets)==1,'Partial contact native getter absent or duplicated')
                packet=packets[0]
                require(packet['after_clock']==clock and packet['legacy_owner_token']==packet['legacy_accepted_sequence']==owner
                    and packet['journal_sequence']<row['journal_sequence']<decision['journal_sequence']
                    and np.array_equal(mounted._array(packet['packet'],values.shape),values),
                    'Partial contact lacks matching controlled native packet')
            maximum=float(np.linalg.norm(force[0],axis=-1).max())
            if maximum>.1:
                failures.append(dict(gate='original_forbidden_pair_contact',body=name,
                    value=maximum,limit=.1,unit='N',clock=clock,
                    raw_sequence=row['journal_sequence'],net_force_is_not_the_forbidden_pair_gate=True))
        except (KeyError,TypeError,ValueError,IndexError) as exc:
            errors.append(dict(raw_sequence=row.get('journal_sequence'),error=str(exc)))
    return failures,errors


def _completion_timing_checks(entry,outer,attempt,raw,*,candidate_contract=contract):
    proof=raw.get('arm_terminal_evidence') or {}
    arm_terminal=(candidate_contract.CANDIDATE==contract.ARM_PROFILE
        and entry.get('candidate')==contract.ARM_PROFILE and raw.get('complete') is True
        and not raw.get('errors') and proof.get('verified') is True
        and proof.get('profile')==contract.ARM_PROFILE
        and proof.get('schema')=='cr12_arm_terminal_evidence_v1'
        and exact(proof.get('sealed_prefix'),entry.get('sealed_probe',{}).get('raw_evidence_ref'))
        and proof.get('final_clock')==entry.get('runtime',{}).get('sample_coverage',{}).get('last_clock'))
    hold_proof=raw.get('hold_camera_terminal_evidence') or {}
    hold_terminal=(getattr(candidate_contract,'HOLD_CAMERA',False)
        and entry.get('candidate')==candidate_contract.CANDIDATE and raw.get('complete') is True
        and not raw.get('errors') and hold_proof.get('verified') is True
        and hold_proof.get('profile')==candidate_contract.CANDIDATE
        and hold_proof.get('schema')=='cr12_hold_camera_terminal_evidence_v1'
        and exact(hold_proof.get('sealed_prefix'),entry.get('sealed_probe',{}).get('raw_evidence_ref'))
        and hold_proof.get('final_clock')==entry.get('runtime',{}).get('sample_coverage',{}).get('last_clock'))
    result=compact.timing_checks(entry,outer,attempt,
        require_final_sample=raw['complete'] and not (arm_terminal or hold_terminal))
    if arm_terminal:
        result.update(final_sample_evidence_kind='VERIFIED_ARM_SOURCE_TERMINAL_SEAL_ORDER',
            final_sample_duration='NOT_RECORDED',final_sample_durability_proof=copy.deepcopy(proof))
    if hold_terminal:
        result.update(final_sample_evidence_kind='VERIFIED_HOLD_SOURCE_TERMINAL_SEAL_ORDER',
            final_sample_duration='NOT_RECORDED',final_sample_durability_proof=copy.deepcopy(hold_proof))
    return result


def execution_scope_checks(entry,raw,*,candidate_contract=contract):
    """The legacy entry counter is a placeholder for the new explicit profile."""
    if entry.get('lab_reset_calls')!=0 or entry.get('explicit_simulate_fetch_render_calls')!=0:return False
    if not getattr(candidate_contract,'LIFECYCLE_RECONNECTION',False):return entry.get('business_transitions')==0
    business=raw.get('lifecycle_reconnection') or {}
    actual=entry.get('runtime',{}).get('lifecycle_reconnection',{}).get('business') or {}
    count=business.get('business_transition_count')
    return bool(business.get('verified') is True and type(count) is int
        and 0<=count<=getattr(candidate_contract,'BUSINESS_TRANSITION_LIMIT',236)
        and count==actual.get('blocks_completed')==actual.get('finalize_count')
        and business.get('business_intervals')==count*12==actual.get('business_intervals')
        and actual.get('physics_calls')==actual.get('native_calls')==actual.get('camera_calls')==0
        and entry.get('runtime',{}).get('hold_camera',{}).get('learning')=='NOT_RUN')


def completion_checks(entry, outer, attempt, *, shared, candidate_contract=contract, reference_validator=read_prior,
        raw_reviewer=None):
    contract = candidate_contract
    frozen = read_json(Path(attempt)/'preflight.json')
    runtime = entry.get('runtime') or {}
    raw = (raw_checks(entry, attempt, shared=shared, candidate_contract=contract) if raw_reviewer is None
        else raw_reviewer(entry,attempt,shared=shared))
    scene_result = mounted.scene_checks(entry, attempt, require_execution_endpoint=raw['complete'],
        require_initialization_endpoint=runtime.get('initialization_boundary_reached') is True)
    audit = shared.execution_native_audit(entry, outer, frozen)
    p, limits = runtime.get('physics') or {}, contract.LIMITS
    counts = all(type(p.get(k)) is int and 0 <= p[k] <= cap for k,cap in
        (('started',contract.TOTAL_PHYSICS_LIMIT),('completed',contract.TOTAL_PHYSICS_LIMIT),('initialization_completed',4),
         ('measurement_completed',contract.MEASUREMENT_COUNT),('drain_completed',4)))
    counts = counts and p.get('pending') == 0 and p.get('started') == p.get('completed') == p.get('total_completed') \
        and p.get('total_completed') == sum(p.get(k,9999) for k in
            ('initialization_completed','measurement_completed','drain_completed'))
    bounds = all(type(entry.get(k)) in (int,float) and math.isfinite(entry[k]) and 0 <= entry[k] <= cap
        for k,cap in (('stage_outer_updates',limits['stage_updates']),('playing_outer_updates',limits['playing_updates']),
            ('stage_elapsed_s',limits['stage_s']),('playing_elapsed_s',limits['playing_s'])))
    timings = _completion_timing_checks(entry,outer,attempt,raw,candidate_contract=contract)
    checks = dict(candidate_identity=entry.get('candidate') == contract.CANDIDATE
        and entry.get('case_id') == entry.get('run_role') == outer.get('run_role') == contract.CASE
        and exact(entry.get('profile'),contract.profile_manifest()) and exact(entry.get('protocol'),contract.protocol_manifest()),
        historical_reference=reference_validator(frozen), fresh_scene=scene_result['complete'],
        task_station_planar_protocol=raw['complete'], zero_forbidden_writes=raw.get('zero_forbidden_writes') is True,
        compact_seal_integrity=raw['compact_seal_verified'], native_clean=audit['clean'], bounded_physics=counts and bounds,
        unchanged_scope=execution_scope_checks(entry,raw,candidate_contract=contract),
        stop_and_recording=entry.get('simulation_stop_requested') is True
            and entry.get('simulation_stop_returned') is True and entry.get('simulation_stopped_event_observed') is True
            and runtime.get('stopped_event_observed') is True and runtime.get('secondary_errors') == []
            and outer.get('supervisor_errors') == [],
        source_exit_cleanup=closeout.source_cleanup_returned(entry),
        compact_recording_clean=entry.get('compact_recording_failures',[]) == [] and entry.get('secondary_failures') == [],
        lifecycle_timing_complete=timings['complete'],
        app_close_call_observed=entry.get('app_close_started') is True and 'app_close_begin' in (outer.get('stage_names') or []),
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result',{}).get('status') == 'PASS')
    roles = read_rows(Path(attempt)/'process_roles.jsonl') if (Path(attempt)/'process_roles.jsonl').exists() else []
    facts = closeout.summarize_closeout(entry, outer, outer.get('owned_process_exit_records') or [], roles,
        policy=frozen['closeout_policy'], helper_images=frozen['helper_images'], experiment_pass=all(checks.values()))
    raw.setdefault('layers', {}).update(CORE_EXIT=facts['core_exit_status'],
        RESOURCE_CLOSEOUT='PASS' if facts['resource_closeout_pass'] else 'FAIL')
    raw.update(scene=scene_result, bounded_physics=counts and bounds, lifecycle_timing=timings)
    return dict(checks=checks, protocol_records=raw, native_capture_audit=audit, role_aware_closeout=facts)


def outcome(entry, outer):
    runtime = entry.get('runtime') or {}; raw = outer.get('transfer_validation') or {}
    passed = outer.get('advance_allowed') is True
    unresolved = outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids',[]) != []
    failure = runtime.get('first_failure') or next(iter(entry.get('failures') or []), {})
    constructor = (not unresolved and not raw.get('source_samples') and not runtime.get('target_attempts')
        and 'app_constructor_begin' in (outer.get('stage_names') or [])
        and outer.get('app_ready_event') is None and 'app_ready' not in (outer.get('stage_names') or []))
    hard = failure.get('category') in ('MOBILE_NATIVE','PHYSICS_GUARD','MOUNTED_GEOMETRY_FAILURE',
        'MOTION_START_ADMISSION_NOT_ESTABLISHED','ORIGINAL_MOTION_GUARD_FAILURE','FORBIDDEN_RUNTIME_WRITE',
        'TASK_STATION_PLANAR_RESPONSE_FAILED','TASK_STATION_ENDPOINT_FAILED','FIXED_WINDOW_PARK_NOT_ESTABLISHED') \
        or bool(outer.get('native_fault_evidence'))
    engineering = bool(not passed and not unresolved and not hard and not raw.get('physical_decision_obtained')
        and (failure.get('type') in ('KeyError','AttributeError','NameError','UnboundLocalError','TypeError','OSError')
            or failure.get('category') == 'EVIDENCE_SEAL_INCOMPLETE'))
    stop = bool(passed or unresolved or raw.get('physical_decision_obtained') or not (constructor or engineering))
    value = drive.outcome(entry, outer, completion_reason='limited_task_station_planar_complete')
    value.update(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING', milestone_stop_required=stop,
        milestone_reason='limited_task_station_planar_complete' if passed else
            'owned_remainder_unresolved' if unresolved else 'valid_physical_task_station_decision' if raw.get('physical_decision_obtained')
            else 'same_configuration_constructor_recovery' if constructor else
            'reviewed_task_station_engineering_repair_only' if engineering else 'bounded_task_station_stop',
        constructor_recovery_eligible=constructor, engineering_recovery_eligible=engineering,
        limited_task_station_planar_protocol_status='PASS' if passed else 'FAIL' if raw.get('physical_decision_obtained') else 'INCONCLUSIVE',
        comparison_status=(raw.get('native_target_evidence') or {}).get('comparison_status','COMPARISON_UNKNOWN'),
        diagnostic_success=passed, planar_motion_status=raw.get('planar_motion_status','NOT_ESTABLISHED'),
        stage_results=raw.get('layers',{}), motion_qualification=False, mechanism_qualification=False,
        parking_qualification=raw.get('parking_qualification') is True,
        parking_qualification_scope='UNCHANGED_AUTHORED_TARGETS fixed 121 samples only',
        actual_arm_enable=False, camera_requests=0, host_transactions=0, scanning='NOT_RUN', learning='NOT_RUN')
    return value

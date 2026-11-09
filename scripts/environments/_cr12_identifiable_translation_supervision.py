"""Independent native-packet review of the private identifiable translation.

This module runs after owned-process cleanup. It reuses strict compact decoding
and original mounted guards; the old passive zero-carrier-write predicate is
neither changed nor used to qualify the new protocol.
"""
from __future__ import annotations
import copy
import hashlib
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np

import _cr12_identifiable_translation_contract as contract
import _cr12_compact_closeout_supervision as compact
import _cr12_mounted_drive_supervision as drive
import _cr12_mounted_readiness_supervision as readiness
import _cr12_mounted_transfer_supervision as mounted
import _cr12_mounted_transfer_scene as scene
import _cr12_mobile_native as native
import _cr12_pose_control as pc
import _cr12_role_aware_closeout as closeout
from _cr12_transport_envelope import load_cr12_geometry, DEFAULT_URDF

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_mounted_identifiable_translation.py'
SELF = 'scripts/environments/supervise_cr12_mounted_identifiable_translation.py'
HELPER = 'scripts/environments/_cr12_identifiable_translation_supervision.py'
NEW_CPU_SOURCES = compact.NEW_CPU_SOURCES | {ENTRY, SELF, HELPER} | {
    'scripts/environments/_cr12_identifiable_translation_' + name + '.py'
    for name in ('contract', 'adapter', 'runtime')}
REQUIRED = compact.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in compact.COMMON if k not in
    ('prior_settling_reference', 'prior_settling_analysis_reference')) + (
    'prior_compact_reference', 'design_reference')
sha, read_json, read_rows, exact, require = drive.sha, drive.read_json, drive.read_rows, drive.exact, drive.require
PRIOR = ROOT / 'logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01'
DESIGN = ROOT / 'logs/scan_assignment/20261019_cr12_motion_codesign/repro'
REFERENCE_FILES = compact.REFERENCE_FILES
DESIGN_FILES = frozenset(('trajectory_v2.json', 'admission_checks_v2.json',
    'response_checks.json', 'response_phase_variants.json',
    'response_current_source_binding.json', 'final_integrity.json'))
FORBIDDEN_EVENTS = frozenset(('mounted_q_ref_frozen', 'mounted_joint_hold_before',
    'mounted_joint_hold_return', 'mounted_hold', 'target_before', 'target_return',
    'target_exception', 'mounted_raw_propagation'))


def read_prior(frozen):
    refs = frozen.get('prior_compact_reference') or {}
    require(set(refs) == REFERENCE_FILES, 'Exact immediate compact-closeout references required')
    for name, digest in refs.items():
        require(sha(PRIOR / name) == digest, 'Prior compact evidence changed: ' + name)
    outer = read_json(PRIOR / 'supervisor_result.json')
    require(outer.get('candidate') == compact.contract.CANDIDATE
        and outer.get('native_closeout_smoke_status') == 'PASS'
        and outer.get('native_closeout_tested_sample_count') == 4
        and outer.get('advance_allowed') is True and outer.get('forced_termination_any') is False
        and outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids') == []
        and outer.get('motion_qualification') is False,
        'Prior four-sample limited closeout facts differ')
    design = frozen.get('design_reference') or {}
    require(set(design) == DESIGN_FILES, 'Authoritative v2 and response sidecar bindings required')
    for name, digest in design.items():
        require(sha(DESIGN / name) == digest, 'Approved design evidence changed: ' + name)
    binder = read_json(DESIGN / 'response_current_source_binding.json')
    require(binder['status'] == 'PASS' and binder['current_design_matches_v2_artifacts'] is True
        and binder['all_old_new_target_records_and_trajectory_metrics_equal'] is True
        and read_json(DESIGN / 'final_integrity.json')['status'] == 'PASS',
        'Authoritative v2 response binding is not established')
    return True


def validate_frozen(frozen, *, index=None):
    require(not any(k in frozen for k in ('prior_drive_reference', 'prior_drive_analysis_reference',
        'prior_readiness_reference', 'prior_diagnosis_reference', 'prior_settling_reference',
        'prior_settling_analysis_reference')), 'Translation has its own direct prerequisite bindings')
    return drive.validate_frozen(frozen, index=index, candidate_contract=contract,
        required_sources=REQUIRED, cpu_sources=NEW_CPU_SOURCES, reference_validator=read_prior,
        first_reason='bounded_identifiable_translation')


def same_execution(left, right):
    return drive.same_execution(left, right, common_keys=COMMON)


def admit_case(index, frozen, state, *, shared):
    return drive.admit_case(index, frozen, state, shared=shared, candidate_contract=contract,
        common_keys=COMMON, reference_validator=read_prior, first_reason='bounded_identifiable_translation')


def interval_contract(callbacks=None):
    return dict(contract.protocol_manifest(), callback_limit=(contract.LIMITS['protocol_callbacks']
        if callbacks is None else callbacks), native_pair_clock=True)


def hydrate(entry, attempt):
    return compact.hydrate(entry, attempt, candidate_contract=contract)


def _events(rows, name):
    return [row for row in rows if row.get('event') == name]


def _one(rows, name):
    values = _events(rows, name)
    require(len(values) == 1, 'Exactly one ' + name + ' required')
    return values[0]


def forbidden_write_checks(runtime, rows):
    """Only the new scoped carrier setter is permitted; old paths stay closed."""
    backend = runtime.get('mounted_backend') or {}
    require(runtime.get('source_calls') == dict(create=1, tensor_start=1, target=0),
        'Original source target path was invoked')
    require(backend.get('q_ref') is None and backend.get('controller_generation') == 0
        and backend.get('hold_submissions') == 0
        and all(type(backend.get(k)) is int and backend[k] == 0 for k in
            ('simulation_views_created', 'physics_steps', 'root_pose_writes',
             'root_velocity_writes', 'joint_state_writes', 'parameter_writes')),
        'Forbidden native state/control mutation observed')
    require(not any(r.get('event') in FORBIDDEN_EVENTS for r in rows),
        'Old motion/joint hold/freeze event in translation profile')
    for key in backend.get('calls', {}):
        require(not ('.set_' in key or '.apply_' in key)
            or key == 'carrier.set_kinematic_targets_hook', 'Forbidden setter/force attempted: ' + key)
    for row in rows:
        if row.get('event') in ('mounted_native_getter', 'mounted_native_call'):
            api = row['api']
            require(not api.startswith(('set_', 'apply_'))
                or (row['scope'] == 'carrier' and api == 'set_kinematic_targets_hook'),
                'Forbidden native mutation record')
    return True


def _identity(entry, rows):
    identity = _one(rows, 'mounted_adapter_identity')['identity']
    runtime = entry['runtime']
    require(exact(identity, runtime['mounted_backend']['identity'])
        and identity['frontend'] == 'FrontendNumpy' and identity['backend_ordinal'] == -1
        and identity['carrier_frontend_is_sim_frontend'] is True
        and identity['articulation']['frontend_is_sim_frontend'] is True
        and identity['carrier_count'] == identity['carrier_max_shapes'] == 1
        and identity['articulation']['fixed_base'] is False
        and identity['articulation']['link_count'] == 7 and identity['articulation']['dof_count'] == 6
        and identity['articulation']['max_shapes'] == 10 and runtime['simulation_view_creations'] == 1,
        'Original single NumPy native view identity differs')
    return identity


def _samples(rows, identity):
    packets, samples, sample_rows = {}, [], []
    for row in rows:
        if row.get('event') == 'mounted_native_getter':
            require(row['before_clock'] == row['after_clock'], 'Native getter crossed physics')
            packets[row['scope'] + '.' + row['api']] = row
        elif row.get('event') == 'mounted_native_sample':
            clock = [row['clock']['post_count'], row['clock']['completed_time_s']]
            require(row['sample']['clock'] == clock and all(
                packets['articulation.' + name]['after_clock'] == clock for name in native.GETTERS)
                and all(packets['carrier.' + name]['after_clock'] == clock
                    for name in ('get_transforms', 'get_velocities', 'get_coms')),
                'Native sample contains stale articulation/carrier packets')
            sample = mounted._native_sample(row['sample'], packets, identity)
            require(exact(sample['carrier']['pose_xyzw'], packets['carrier.get_transforms']['packet']['values'][0]),
                'Carrier float32 origin differs from original getter')
            samples.append(sample); sample_rows.append(row)
    return samples, sample_rows


def _source_checks(entry, rows, identity, samples, decisions, *, candidate_contract=None,
        event_prefix='identifiable_translation'):
    """Re-run original spatial, joint, geometry, contact and target checks."""
    selected = contract if candidate_contract is None else candidate_contract
    backend = entry['runtime']['mounted_backend']
    geometry = entry['carrier_configuration']['evidence']['geometry']
    context = dict(geometry=geometry, info=dict(colliders=[dict(item,
        bbox_min=item['local_bbox_min'], bbox_max=item['local_bbox_max']) for item in geometry['colliders']]),
        envelope_geometry=load_cr12_geometry())
    writer = object.__new__(native.RootMotionWriter)
    writer.provider = SimpleNamespace(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF), layout='carrier_floating')
    writer.check_counts = {k: 0 for k in ('identity', 'root_body', 'fk', 'jacobian', 'instantaneous_twist')}
    writer.maxima = {}
    controller = pc.CommandIntegrator(samples[0]['q'], limits=backend['parameter_admission']['joints']['get_dof_limits'])
    initial = _one(rows, 'mounted_readiness_controller_created')['state']
    require(initial['initial_q'] == samples[0]['q'].tolist()
        and initial['previous'] == controller.previous.tolist()
        and initial['trust_radians'] == controller.trust_radians.tolist() and initial['generation'] == 0,
        'Controller must retain its original first-sample anchor')
    receipts = []
    actual_reads = {}
    for actual_row in _events(rows, 'actual_read'):
        actual_reads.setdefault(tuple(actual_row['actual']['clock'][k] for k in ('post_count', 'completed_time_s'))
            if isinstance(actual_row['actual']['clock'], dict)
            else tuple(actual_row['actual']['clock']), []).append(actual_row)
    for sample, decision in zip(samples, decisions):
        evidence = decision['evidence']
        writer._check_spatial(sample)
        writer._metric('carrier_com_max_abs_m', np.max(np.abs(sample['carrier']['com_local_xyz_xyzw'][:3])), 1e-6)
        controller.check_actual(sample['q'], sample['dq'])
        evaluated = scene.validate_current_geometry(context, sample)
        require(evaluated['status'] == 'PASS' and exact(evaluated, evidence['checks']['geometry']),
            'Fresh complete geometry/envelope projection differs')
        mp, ma = pc.pose_error(sample['carrier']['pose'], sample['root_pose'])
        require(mp <= native.THRESHOLDS['position_tracking_m'] and ma <= native.THRESHOLDS['rotation_tracking_rad'],
            'Original authored mount exceeds its unchanged budget')
        require(exact(evidence['sample'], native._plain(sample)) and evidence['controller'] == initial
            and evidence['backend']['q_ref'] is None
            and evidence['backend']['controller_generation'] == evidence['backend']['hold_submissions'] == 0
            and evidence['q_ref_freezes'] == evidence['controller_commits'] == 0,
            'Source/controller state projection differs')
        clock_key = tuple(decision['clock'][k] for k in ('post_count', 'completed_time_s')) if isinstance(decision['clock'], dict) else tuple(decision['clock'])
        actuals = actual_reads.get(clock_key, [])
        require(len(actuals) == 1 and actuals[0]['actual']['clock'] == decision['clock']
            and exact(actuals[0]['actual'], evidence['carrier_actual']),
            'Carrier actual is not backed by its controlled native read')
        receipts.append(dict(clock=list(sample['clock']), identity=copy.deepcopy(sample['identity']),
            owner_token=decision['legacy_owner_token'], checks=sorted(selected.REQUIRED_SOURCE_CHECKS),
            phase='OUTSIDE_STEP', pending=0))
    # This original helper also asserts no old hold transaction. The one new
    # carrier hook was separately checked above and is outside joint admission.
    contact_rows = [r for r in rows if not (r.get('event') == 'mounted_native_call'
        and r.get('scope') == 'carrier' and r.get('api') == 'set_kinematic_targets_hook')]
    mounted._parameter_and_contact_checks(contact_rows, samples, identity, backend, geometry,
        readiness_profile=True, ready_index=None, expected_holds=0)
    target_event_index = None
    if candidate_contract is not None:
        target_event_index = {}
        for raw in rows:
            target_event_index.setdefault(raw.get('event'), []).append(raw)
    targets = drive._target_checks(entry, rows, decisions, identity,
        candidate_contract=selected, prefix=True, event_index=target_event_index)
    require(targets['preplay_source_complete'] is True
        and targets['comparison_status'] == 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE',
        'Fresh native targets do not match approved composed source')
    captures = [d['evidence']['drive_targets'] for d in decisions]
    require(captures and all(exact(row[k]['packet']['values'], captures[0][k]['packet']['values'])
        for row in captures for k in ('position', 'velocity')), 'Native arm targets changed after freeze')
    frozen = _one(rows, event_prefix + '_arm_targets_frozen')
    expected_frozen = selected.freeze_targets(captures[0])
    require(exact(frozen['evidence'], expected_frozen) and frozen['clock'] == list(samples[0]['clock'])
        and frozen['legacy_owner_token'] == decisions[0]['legacy_owner_token']
        and frozen['journal_sequence'] < decisions[0]['journal_sequence'],
        'Arm target freeze is not the actual first-source capture')
    return receipts, targets


def raw_checks(entry, attempt, *, shared):
    result = dict(complete=False, valid_failure_prefix=False, errors=[], compact_seal_verified=False,
        physical_decision_obtained=False, motion_qualification=False)
    try:
        decoded = hydrate(entry, attempt)
        result.update(compact_seal_verified=True, prefix_verification=decoded['prefix_verification'])
        _review_decoded(decoded, attempt, shared=shared, result=result)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AssertionError, RuntimeError) as exc:
        result['errors'].append(repr(exc))
    return result


def _review_decoded(decoded, attempt, *, shared, result):
    # The response-chain replay is kept separate from resource closeout and
    # receives only reconstituted, byte-bound original records.
    entry, rows = decoded['entry'], decoded['raw_rows']
    runtime = entry['runtime']
    require([r['journal_sequence'] for r in rows] == list(range(1, len(rows) + 1)), 'Journal sequence differs')
    require(all(r['profile'] == contract.CANDIDATE and r['case_id'] == contract.CASE
        for r in rows if 'guard_schema' in r), 'Wrong raw candidate')
    identity = _identity(entry, rows)
    forbidden_write_checks(runtime, rows)
    readiness._common_raw(entry, attempt, rows, limits=contract.LIMITS, disk_seal=decoded['sealed_probe'])
    decisions = _events(rows, 'mounted_drive_evidence_sample')
    samples, sample_rows = _samples(rows, identity)
    require(samples and len(samples) == len(decisions), 'Sample/decision coverage differs')
    result.update(observed_native_samples=len(samples),
        observed_target_attempts=len(_events(rows, 'identifiable_translation_target_before')),
        observed_target_returns=len(_events(rows, 'identifiable_translation_target_return')),
        observed_target_exceptions=len(_events(rows, 'identifiable_translation_target_exception')))
    partial = [i for i, row in enumerate(decisions) if row['evidence']['status'] != 'COMPLETE']
    if partial:
        require(partial == [len(decisions)-1], 'Only the final acquisition may be partial')
        return _review_partial_source(decoded, attempt, shared=shared, result=result,
            identity=identity, samples=samples, decisions=decisions)
    receipts, targets = _source_checks(entry, rows, identity, samples, decisions)
    result.update(source_samples=len(samples), zero_forbidden_writes=True,
        native_target_evidence=targets, original_source_guards='PASS')
    _protocol_checks(entry, rows, samples, decisions, receipts, result)
    serial = shared.sequential_record_checks(entry, attempt, require_complete=not runtime.get('first_failure'),
        interval_contract=interval_contract(len(decisions)), raw_rows=rows)
    require(serial['complete'], 'Sequential owner/exit contract differs: ' + str(serial['errors']))
    result['sequential'] = serial
    result['complete'] = bool(result.get('protocol_complete') and not runtime.get('first_failure'))
    result['valid_failure_prefix'] = bool(not result['complete'] and runtime.get('first_failure'))


def _protocol_checks(entry, rows, samples, decisions, receipts, result, *, partial_decision=None):
    runtime = entry['runtime']
    saved_summary = runtime['identifiable_translation']
    admitted = _events(rows, 'identifiable_translation_admission')
    require(len(admitted) <= 1, 'Fresh admission was repeated or recentered')
    b = admitted[0]['clock']['post_count'] if admitted else None
    require(b is None or type(b) is int and 2 <= b <= 4, 'Admission baseline is outside initialization')
    require(len(samples) <= (4 if b is None else b + 91), 'Acquisition exceeded its declared prefix')
    admissions, responses, endpoints, pairs = [], [], {}, []
    previous, baseline, plan, stopped = None, None, None, None
    first_physical_failure = None
    # Re-run the original method, in addition to the pure same-point checks.
    original = object.__new__(native.RootMotionWriter)
    original.measurement_dt, original.dt = contract.H, pc.DT
    original.check_counts = {key: 0 for key in
        ('base_native_speed', 'base_actual_increment', 'base_native_acceleration')}
    original.maxima = {}
    for index, (sample, decision, receipt) in enumerate(zip(samples, decisions, receipts), 1):
        ev = decision['evidence']; stamp = sample['clock']
        require(stamp[0] == index and abs(stamp[1] - index*contract.H) <= contract.TIME_TOLERANCE_S,
            'Absolute acquisition clocks must start at the first real completed boundary')
        relative = 0 if b is None or index <= b else index-b
        require(ev['relative_row'] == relative and ev['phase'] == ('MEASUREMENT' if relative else 'INITIALIZATION'),
            'Initialization or measurement row was relabelled')
        recorded_receipt = ev['source_receipt']
        require(set(recorded_receipt['checks']) == set(receipt['checks'])
            and all(exact(recorded_receipt[k], receipt[k]) for k in receipt if k != 'checks'),
            'Source receipt does not bind independently replayed original guards')
        if previous is not None:
            pair = contract.pair_metrics(previous, sample)
            original.last = previous; metrics = {}
            original._check_base_motion_limits(sample, metrics)
            pairs.append(pair)
            motion = ev['original_motion']
            require(motion is not None and motion['checks_passed'] is True
                and motion['clock'] == list(stamp) and motion['previous_clock'] == list(previous['clock'])
                and exact(motion['same_point_pair'], pair)
                and all(math.isclose(motion[k], value, rel_tol=1e-10, abs_tol=1e-12)
                    for k, value in metrics.items()), 'Original motion diagnostics differ from raw actual pair')
            reference = (samples[0]['root_pose'] if not relative else
                contract._xyzw(np.asarray(plan['targets_xyzw'])[min(relative-1, 82)]))
            require(exact(motion['reference_pose'], contract.plain(reference)), 'Original tracking reference differs')
            for name, pose in (('root', sample['root_pose']), ('carrier', sample['carrier']['pose'])):
                pe, ae = pc.pose_error(pose, reference)
                require(pe <= native.THRESHOLDS['position_tracking_m'] and ae <= native.THRESHOLDS['rotation_tracking_rad'],
                    'Original ' + name + ' target tracking failed')
            fd = native.interval_twist(previous['root_pose'], sample['root_pose'], contract.H)
            require(exact(motion['interval_twist_w'], fd.tolist()) and motion['fd_denominator_s'] == contract.H,
                'Original same-root FD projection differs')
            require(pair['passed'], 'Original same-point motion pair failed')
        else:
            require(ev['original_motion'] is None, 'First sample invented a previous physics state')
        if not relative:
            admission = contract.admission_metrics(previous, sample,
                previous_receipt=receipts[index-2] if previous is not None else None, current_receipt=receipt)
            require(exact(ev['admission'], admission), 'Fresh motion admission differs from original raw states')
            admissions.append(admission)
            if admission['passed']:
                require(index == b, 'Runtime did not select the first admissible fresh boundary')
                plan = contract.compile_trajectory(sample['carrier']['pose_xyzw'], sample['body_poses']['agv'])
                baseline = sample
                fact = admitted[0]; saved = fact['evidence']
                require(exact(saved['baseline'], contract.plain(sample))
                    and exact(saved['previous'], contract.plain(previous))
                    and exact(saved['admission'], admission) and exact(saved['plan'], contract.plain(plan)),
                    'Frozen B0/M0/trajectory or admission projection differs')
                for key, actual_receipt in (('current_receipt', receipt), ('previous_receipt', receipts[index-2])):
                    require(set(saved[key]['checks']) == set(actual_receipt['checks'])
                        and all(exact(saved[key][k], actual_receipt[k]) for k in actual_receipt if k != 'checks'),
                        'Frozen admission receipt differs')
                expected_ref = dict(event='identifiable_translation_admission',
                    targets_sha256=hashlib.sha256(plan['targets_xyzw'].tobytes()).hexdigest(), baseline_clock=list(stamp))
                require(exact(saved['plan_ref'], expected_ref) and exact(saved_summary['plan_ref'], expected_ref),
                    'Frozen compiled-target hash/reference differs')
                require(fact['journal_sequence'] < decision['journal_sequence'], 'Admission was not saved before its baseline sample/target')
            else:
                require(b is None or index < b, 'Admitted baseline does not satisfy the frozen formula')
        else:
            require(baseline is not None and plan is not None, 'Response precedes fresh plan admission')
            response = contract.response_metrics(baseline, previous, sample,
                row=relative, plan=plan, stop_baseline=stopped)
            raw_response = [r for r in _events(rows, 'identifiable_translation_response') if r['row'] == relative]
            require(len(raw_response) == 1 and exact(raw_response[0]['evidence'], response)
                and raw_response[0]['target_index'] == (relative-1 if relative <= 83 else None)
                and exact(ev['response'], response), 'Response predicates or raw target mapping differ')
            responses.append(dict(row=relative, absolute_clock=list(stamp), result=response,
                source_sequence=decision['journal_sequence']))
            if not response['passed']:
                require(index == len(samples), 'Acquisition continued after a failed physical response')
                first_physical_failure = dict(row=relative, clock=list(stamp), failures=response['failures'])
            if relative in contract.ENDPOINT_ROWS:
                endpoint = contract.endpoint_metrics(baseline, sample, plan)
                endpoints[str(relative)] = endpoint
                raw_endpoint = [r for r in _events(rows, 'identifiable_translation_endpoint') if r['row'] == relative]
                if response['passed']:
                    require(len(raw_endpoint) == 1 and exact(raw_endpoint[0]['evidence'], endpoint),
                        'Fixed endpoint observation missing or differs')
            if relative == 83:
                stopped = sample
        previous = sample
    submission = _submission_checks(rows, plan, b, decisions)
    successful = sum(row['result']['passed'] for row in responses)
    consumed = sum(row['row'] <= 83 and row['result']['passed'] for row in responses)
    observed_consumption = sum(row['row'] <= 83 for row in responses)
    central = [row for row in responses if row['row'] in contract.CENTRAL_ROWS]
    stop_rows = [row for row in responses if row['row'] in contract.NO_SUBMISSION_ROWS]
    central_pass = len(central) == 4 and all(row['result']['passed'] for row in central)
    stop_pass = len(stop_rows) == 8 and all(row['result']['passed'] for row in stop_rows)
    ready = []
    for row in stop_rows:
        sample = samples[b+row['row']-1]
        twist = np.asarray(sample['root_link_velocity_w'])
        ready.append(bool(np.linalg.norm(twist[:3]) <= 1e-4 and np.linalg.norm(twist[3:]) <= 1e-4))
    ready_count, ready_pairs = sum(ready), sum(a and d for a, d in zip(ready, ready[1:]))
    expected_counts = dict(admission_completed=b, target_attempts=submission['attempts'],
        target_returns=submission['returns'], target_exceptions=submission['exceptions'],
        measurement_rows_attempted=len(responses)+int(partial_decision is not None
            and partial_decision['evidence']['relative_row'] > 0), measurement_rows_complete=successful,
        consumption_observations=observed_consumption, consumed_targets=consumed,
        no_submission_intervals=sum(r['result']['passed'] for r in stop_rows),
        central_rows_passed=sum(r['result']['passed'] for r in central),
        no_submission_readiness_qualified_observations=ready_count,
        no_submission_readiness_consecutive_pairs=ready_pairs)
    require(all(exact(saved_summary.get(k), value) for k, value in expected_counts.items()),
        'Translation counts differ from independently observed raw prefix')
    require(runtime['target_attempts'] == submission['attempts'] and runtime['target_returns'] == submission['returns']
        and runtime['responses'] == consumed and runtime['holds'] == sum(r['result']['passed'] for r in stop_rows)
        and runtime['measured_intervals'] == successful, 'Outer execution counters differ from raw')
    no_admission = b is None and len(samples) == 4 and not any(r['passed'] for r in admissions)
    complete = bool(b is not None and len(responses) == 91 and successful == 91
        and submission['attempts'] == submission['returns'] == consumed == 83
        and submission['exceptions'] == 0 and central_pass and stop_pass)
    propagation_complete = bool(consumed == 83 and endpoints.get('83', {}).get('passed') is True
        and all(row['result']['metrics'][key]['margin'] >= 0 for row in responses
            for key in ('frozen_M0_propagation_m', 'frozen_M0_propagation_rad')))
    result.update(protocol_complete=complete, physical_decision_obtained=bool(complete or no_admission or first_physical_failure),
        motion_start_admission_status='MOTION_START_ADMISSION_PASS' if b is not None else 'NOT_ESTABLISHED',
        carrier_target_consumption_status='PASS' if consumed == 83 else
            'FAIL' if first_physical_failure and any('consumption' in f['gate'] for f in first_physical_failure['failures']) else 'INCONCLUSIVE',
        mounted_agv_translation_propagation_status='PASS' if propagation_complete else
            'FAIL' if first_physical_failure and any('propagation' in f['gate'] or 'gain' in f['gate']
                for f in first_physical_failure['failures']) else 'INCONCLUSIVE',
        fixed_window_native_velocity_compatibility_status='PASS' if central_pass else
            'FAIL' if central and any(not r['result']['passed'] for r in central) else 'NOT_RUN',
        no_submission_observation_status='PASS' if stop_pass else
            'FAIL' if stop_rows and any(not r['result']['passed'] for r in stop_rows) else 'NOT_RUN',
        original_hard_and_motion_guards_status='PASS', admission_completed=b,
        admission_recomputed=admissions, compiled_plan=None if plan is None else contract.plain(plan),
        rows=responses, endpoints=endpoints, submission_chain=submission, counts=expected_counts,
        first_physical_failure=first_physical_failure,
        old_readiness_stop_observations=ready_count, old_readiness_stop_consecutive_pairs=ready_pairs,
        parking_qualification=False, mechanism_qualification=False)


def _review_partial_source(decoded, attempt, *, shared, result, identity, samples, decisions):
    """A raw-complete native state can prove the first original guard failure.

    No receipt or successful drive pair is invented for its failed acquisition.
    Earlier complete source states are reviewed under their own actual records.
    """
    entry, rows = decoded['entry'], decoded['raw_rows']
    current, partial = samples[-1], decisions[-1]
    valid_samples, valid_decisions = samples[:-1], decisions[:-1]
    require(valid_samples, 'No earlier complete source state; partial raw acquisition retained without physical qualification')
    clocks = {tuple(s['clock']) for s in valid_samples}
    prefix_rows = [r for r in rows if r.get('event') != 'mounted_contact_sample' or tuple(r['clock']) in clocks]
    prefix_entry = dict(entry, runtime=dict(entry['runtime'], mounted_backend=dict(
        entry['runtime']['mounted_backend'], contacts=[r for r in entry['runtime']['mounted_backend']['contacts']
            if tuple(r['clock']) in clocks])))
    receipts, targets = _source_checks(prefix_entry, prefix_rows, identity, valid_samples, valid_decisions)
    result.update(source_samples=len(valid_samples), native_target_evidence=targets,
        zero_forbidden_writes=True, original_source_guards='VALID_PREFIX',
        partial_source_clock=list(current['clock']), last_good_clock=list(valid_samples[-1]['clock']),
        last_observed_clock=list(current['clock']))
    _protocol_checks(entry, rows, valid_samples, valid_decisions, receipts, result, partial_decision=partial)
    failures = _partial_physical_failures(entry, rows, valid_samples, current, result.get('compiled_plan'))
    failure = entry['runtime'].get('first_failure') or {}
    raw_failure = _events(rows, 'mounted_guard_failure')
    require(failure and raw_failure and raw_failure[0]['message'] == failure['message']
        and raw_failure[0]['error_type'] == failure['type'], 'Partial acquisition lacks its durable original first error')
    require(not any(r['journal_sequence'] > partial['journal_sequence']
        for r in _events(rows, 'identifiable_translation_target_before')), 'A target followed the failed source sample')
    serial = shared.sequential_record_checks(entry, attempt, require_complete=False,
        interval_contract=interval_contract(len(decisions)), raw_rows=rows)
    require(serial['complete'], 'Failed physical prefix lost its original owner/exit proof: ' + str(serial['errors']))
    result.update(complete=False, protocol_complete=False, valid_failure_prefix=True,
        physical_decision_obtained=bool(failures), original_hard_and_motion_guards_status='FAIL' if failures else 'INCONCLUSIVE',
        first_physical_failure=dict(clock=list(current['clock']), relative_row=partial['evidence']['relative_row'],
            failures=failures) if failures else None,
        partial_source_evidence=partial['evidence'], sequential=serial)


def _partial_physical_failures(entry, rows, valid_samples, current, plan, *,
        candidate_contract=None, event_prefix='identifiable_translation', motion_options=None):
    """Evaluate original numeric methods on the final copied native sample."""
    selected = contract if candidate_contract is None else candidate_contract
    failures = []
    writer = object.__new__(native.RootMotionWriter)
    writer.provider = SimpleNamespace(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF), layout='carrier_floating')
    writer.check_counts = {key: 0 for key in ('identity', 'root_body', 'fk', 'jacobian', 'instantaneous_twist',
        'base_native_speed', 'base_actual_increment', 'base_native_acceleration')}
    writer.maxima = {}; writer.measurement_dt, writer.dt = selected.H, pc.DT
    writer.last = valid_samples[-1]
    def evaluate(label, function):
        try:
            function()
        except pc.PoseCheckError as exc:
            failures.append(dict(gate=label, type=type(exc).__name__, message=str(exc),
                details=contract.plain(getattr(exc, 'details', {}))))
    evaluate('original_spatial', lambda: writer._check_spatial(current))
    evaluate('original_carrier_com', lambda: writer._metric('carrier_com_max_abs_m',
        np.max(np.abs(current['carrier']['com_local_xyz_xyzw'][:3])), 1e-6))
    controller = pc.CommandIntegrator(valid_samples[0]['q'],
        limits=entry['runtime']['mounted_backend']['parameter_admission']['joints']['get_dof_limits'])
    evaluate('original_joint_actual', lambda: controller.check_actual(current['q'], current['dq']))
    metrics = {}
    writer_options = dict(motion_options, acceleration_sink=lambda observation: None) if motion_options else {}
    evaluate('original_base_motion', lambda: writer._check_base_motion_limits(
        current, metrics, **writer_options))
    pair = selected.pair_metrics(valid_samples[-1], current, **(motion_options or {}))
    failures.extend(copy.deepcopy(pair['failures']))
    geometry = entry['carrier_configuration']['evidence']['geometry']
    context = dict(geometry=geometry, info=dict(colliders=[dict(item,
        bbox_min=item['local_bbox_min'], bbox_max=item['local_bbox_max']) for item in geometry['colliders']]),
        envelope_geometry=load_cr12_geometry())
    evaluated = scene.validate_current_geometry(context, current)
    if evaluated['status'] != 'PASS':
        failures.append(dict(gate='original_geometry_envelope', evidence=evaluated))
    reference = valid_samples[0]['root_pose']
    if plan is not None:
        baseline = _one(rows, event_prefix + '_admission')['clock']['post_count']
        reference = selected._xyzw(np.asarray(plan['targets_xyzw'])[min(
            current['clock'][0]-baseline-1, selected.TARGET_COUNT-1)])
    for name, left, right, plimit, alimit in (
        ('original_authored_mount', current['carrier']['pose'], current['root_pose'],
            native.THRESHOLDS['position_tracking_m'], native.THRESHOLDS['rotation_tracking_rad']),
        ('original_root_tracking', current['root_pose'], reference,
            native.THRESHOLDS['position_tracking_m'], native.THRESHOLDS['rotation_tracking_rad']),
        ('original_carrier_tracking', current['carrier']['pose'], reference,
            native.THRESHOLDS['position_tracking_m'], native.THRESHOLDS['rotation_tracking_rad'])):
        pe, ae = pc.pose_error(left, right)
        if pe > plimit or ae > alimit:
            failures.append(dict(gate=name, position_m=pe, rotation_rad=ae,
                position_limit_m=plimit, rotation_limit_rad=alimit))
    return failures


def _submission_checks(rows, plan, baseline_step, decisions, *, candidate_contract=None,
        event_prefix='identifiable_translation'):
    selected = contract if candidate_contract is None else candidate_contract
    before = _events(rows, event_prefix + '_target_before')
    returned = _events(rows, event_prefix + '_target_return')
    exceptions = _events(rows, event_prefix + '_target_exception')
    require(len(before) <= selected.TARGET_COUNT and len(returned) <= len(before) and len(exceptions) <= 1,
        'Target submission count exceeded the fixed prefix')
    if plan is None:
        require(not before and not returned and not exceptions, 'Target attempted before fresh admission')
        return dict(attempts=0, returns=0, exceptions=0, rows=[])
    table = []
    for index, fact in enumerate(before):
        expected_step = baseline_step+index
        decision = decisions[expected_step-1]
        context = decision['evidence']['drive_targets']['context']
        require(fact['target_index'] == index and fact['clock'] == decision['clock']
            and fact['expected_consumption_clock'] == [expected_step+1, (expected_step+1)*selected.H]
            and fact['stage'] == ('IDENTITY' if index == 0 else 'MOVE' if index <= selected.N else 'REPEAT_FINAL')
            and fact['before_context'] == context
            and fact['legacy_owner_token'] == decision['legacy_owner_token']
            and decision['journal_sequence'] < fact['journal_sequence'],
            'Submission escaped its one approved owner boundary or phase')
        require(decision['evidence'].get('response') is None or decision['evidence']['response']['passed'] is True,
            'A target was submitted after a failed actual response')
        packet = fact['submitted_input']; meta = packet['metadata']
        values = mounted._array(dict(values=packet['target'], descriptor=meta['target']), (1, 7))
        indices = mounted._array(dict(values=packet['indices'], descriptor=meta['indices']), (1,), dtype='uint32')
        require(np.array_equal(values, plan['targets_xyzw'][index:index+1]) and indices.tolist() == [0.]
            and meta['api'] == 'RigidBodyView.set_kinematic_targets' and meta['frame'] == 'world'
            and meta['body_path'] == selected.BODY_PATH and meta['target']['type'] == 'numpy.ndarray'
            and meta['indices']['type'] == 'numpy.ndarray' and meta['indices']['logical_dtype'] == 'uint32'
            and meta['indices']['native_descriptor_dtype'] == 'uint32', 'Actual setter arguments differ from exact compiled float32 target')
        wanted_ref = dict(event=event_prefix + '_admission',
            targets_sha256=hashlib.sha256(plan['targets_xyzw'].tobytes()).hexdigest(),
            baseline_clock=[baseline_step, baseline_step*selected.H])
        require(exact(fact['plan_ref'], wanted_ref), 'Submission target plan identity changed')
        ends = [r for r in returned+exceptions if r['target_index'] == index]
        require(len(ends) == 1, 'Attempt lacks exactly one durable native return or exception')
        end = ends[0]
        require(fact['journal_sequence'] < end['journal_sequence']
            and end['before_sequence'] == fact['journal_sequence']
            and end['before_context'] == context and end['legacy_owner_token'] == fact['legacy_owner_token']
            and end['submitted_input'] == packet and end['attempted'] == index+1,
            'Submission return/exception does not bind its actual before record')
        success = end['event'] == event_prefix + '_target_return'
        if success:
            require(end['after_context'] == context and end['returned'] is not False
                and end['return_count'] == index+1, 'Setter normal return/identity differs')
        else:
            require(index == len(before)-1 and end['error'], 'Submission continued after exception')
        consumer = decisions[expected_step] if expected_step < len(decisions) else None
        if consumer is not None:
            require(success and consumer['evidence']['relative_row'] == index+1
                and end['journal_sequence'] < consumer['journal_sequence'], 'Consumption did not follow the scheduled normal return')
        table.append(dict(target_index=index, attempted=True, returned=success,
            before_sequence=fact['journal_sequence'], end_sequence=end['journal_sequence'],
            expected_consumption_clock=fact['expected_consumption_clock'], consumption_observed=consumer is not None))
    require(len(returned)+len(exceptions) == len(before), 'Duplicate/missing target terminal record')
    return dict(attempts=len(before), returns=len(returned), exceptions=len(exceptions), rows=table)


def completion_checks(entry, outer, attempt, *, shared):
    frozen = read_json(Path(attempt) / 'preflight.json')
    runtime = entry.get('runtime') or {}
    raw = raw_checks(entry, attempt, shared=shared)
    scene_result = mounted.scene_checks(entry, attempt, require_execution_endpoint=raw['complete'],
        require_initialization_endpoint=runtime.get('initialization_boundary_reached') is True)
    audit = shared.execution_native_audit(entry, outer, frozen)
    p, limits = runtime.get('physics') or {}, contract.LIMITS
    counts = all(type(p.get(k)) is int and 0 <= p[k] <= cap for k, cap in
        (('started', 99), ('completed', 99), ('initialization_completed', 4),
         ('measurement_completed', 91), ('drain_completed', 4)))
    counts = counts and p.get('pending') == 0 and p.get('started') == p.get('completed') == p.get('total_completed') \
        and p.get('total_completed') == sum(p.get(k, 999) for k in
            ('initialization_completed', 'measurement_completed', 'drain_completed'))
    bounds = all(type(entry.get(k)) in (int, float) and math.isfinite(entry[k]) and 0 <= entry[k] <= cap
        for k, cap in (('stage_outer_updates', limits['stage_updates']), ('playing_outer_updates', limits['playing_updates']),
            ('stage_elapsed_s', limits['stage_s']), ('playing_elapsed_s', limits['playing_s'])))
    timings = compact.timing_checks(entry, outer, attempt, require_final_sample=raw['complete'])
    checks = dict(candidate_identity=entry.get('candidate') == contract.CANDIDATE
        and entry.get('case_id') == entry.get('run_role') == outer.get('run_role') == contract.CASE
        and exact(entry.get('profile'), contract.profile_manifest())
        and exact(entry.get('protocol'), contract.protocol_manifest()),
        historical_reference=read_prior(frozen), fresh_scene=scene_result['complete'],
        limited_translation_protocol=raw['complete'], zero_forbidden_writes=raw.get('zero_forbidden_writes') is True,
        compact_seal_integrity=raw['compact_seal_verified'], native_clean=audit['clean'], bounded_physics=counts and bounds,
        unchanged_scope=entry.get('lab_reset_calls') == entry.get('explicit_simulate_fetch_render_calls')
            == entry.get('business_transitions') == 0,
        stop_and_recording=entry.get('simulation_stop_requested') is True
            and entry.get('simulation_stop_returned') is True and entry.get('simulation_stopped_event_observed') is True
            and runtime.get('stopped_event_observed') is True and runtime.get('secondary_errors') == []
            and outer.get('supervisor_errors') == [],
        source_exit_cleanup=closeout.source_cleanup_returned(entry),
        compact_recording_clean=entry.get('compact_recording_failures', []) == [] and entry.get('secondary_failures') == [],
        lifecycle_timing_complete=timings['complete'], app_close_call_observed=entry.get('app_close_started') is True
            and 'app_close_begin' in (outer.get('stage_names') or []),
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result', {}).get('status') == 'PASS')
    roles = read_rows(Path(attempt) / 'process_roles.jsonl') if (Path(attempt) / 'process_roles.jsonl').exists() else []
    facts = closeout.summarize_closeout(entry, outer, outer.get('owned_process_exit_records') or [], roles,
        policy=frozen['closeout_policy'], helper_images=frozen['helper_images'], experiment_pass=all(checks.values()))
    raw.update(scene=scene_result, bounded_physics=counts and bounds, lifecycle_timing=timings)
    return dict(checks=checks, protocol_records=raw, native_capture_audit=audit, role_aware_closeout=facts)


def outcome(entry, outer):
    runtime = entry.get('runtime') or {}
    raw = outer.get('transfer_validation') or {}
    passed = outer.get('advance_allowed') is True
    unresolved = outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids', []) != []
    failure = runtime.get('first_failure') or next(iter(entry.get('failures') or []), {})
    constructor = (not unresolved and not raw.get('source_samples') and not runtime.get('target_attempts')
        and 'app_constructor_begin' in (outer.get('stage_names') or [])
        and outer.get('app_ready_event') is None and 'app_ready' not in (outer.get('stage_names') or []))
    hard = failure.get('category') in ('MOBILE_NATIVE', 'PHYSICS_GUARD', 'MOUNTED_GEOMETRY_FAILURE',
        'MOTION_START_ADMISSION_NOT_ESTABLISHED', 'ORIGINAL_MOTION_GUARD_FAILURE',
        'TRANSLATION_RESPONSE_FAILED', 'TRANSLATION_ENDPOINT_FAILED', 'FORBIDDEN_RUNTIME_WRITE') \
        or bool(outer.get('native_fault_evidence'))
    engineering = bool(not passed and not unresolved and not hard and not raw.get('physical_decision_obtained')
        and (failure.get('type') in ('KeyError', 'AttributeError', 'NameError', 'UnboundLocalError', 'TypeError', 'OSError')
            or failure.get('category') == 'EVIDENCE_SEAL_INCOMPLETE'))
    stop = bool(passed or unresolved or raw.get('physical_decision_obtained') or not (constructor or engineering))
    value = drive.outcome(entry, outer, completion_reason='limited_identifiable_translation_complete')
    value.update(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING', milestone_stop_required=stop,
        milestone_reason='limited_identifiable_translation_complete' if passed else
            'owned_remainder_unresolved' if unresolved else 'valid_physical_translation_decision' if raw.get('physical_decision_obtained')
            else 'same_configuration_constructor_recovery' if constructor else
            'reviewed_translation_engineering_repair_only' if engineering else 'bounded_translation_stop',
        constructor_recovery_eligible=constructor, engineering_recovery_eligible=engineering,
        limited_translation_protocol_status='PASS' if passed else 'FAIL' if raw.get('physical_decision_obtained') else 'INCONCLUSIVE',
        comparison_status=(raw.get('native_target_evidence') or {}).get('comparison_status', 'COMPARISON_UNKNOWN'),
        diagnostic_success=passed, motion_qualification=False, mechanism_qualification=False,
        parking_qualification=False, scanning='NOT_RUN', learning='NOT_RUN')
    for key in ('motion_start_admission_status', 'carrier_target_consumption_status',
        'mounted_agv_translation_propagation_status', 'fixed_window_native_velocity_compatibility_status',
        'no_submission_observation_status', 'original_hard_and_motion_guards_status'):
        value[key] = raw.get(key, 'NOT_ESTABLISHED')
    return value

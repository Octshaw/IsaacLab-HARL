"""Independent, raw-first review of four passive native drive-target samples.

Diagnostic completion is independent of both readiness and target agreement.
The original mounted numeric checks and owned-process closeout remain separate.
"""
from __future__ import annotations
import copy
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np

import _cr12_mounted_drive_contract as contract
import _cr12_mounted_readiness_supervision as readiness
import _cr12_mounted_transfer_supervision as previous
import _cr12_mounted_transfer_scene as scene
import _cr12_mobile_native as native
import _cr12_pose_control as pc
import _cr12_role_aware_closeout as closeout
from _cr12_transport_envelope import load_cr12_geometry, DEFAULT_URDF

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_mounted_drive_evidence.py'
SELF = 'scripts/environments/supervise_cr12_mounted_drive_evidence.py'
HELPER = 'scripts/environments/_cr12_mounted_drive_supervision.py'
NEW_CPU_SOURCES = {ENTRY, SELF, HELPER,
    'scripts/environments/run_cr12_carrier_transfer.py',
    'scripts/environments/run_cr12_mounted_transfer.py',
    'scripts/environments/supervise_cr12_carrier_poisson_reference.py'} | {
    'scripts/environments/_cr12_mounted_drive_' + name + '.py'
    for name in ('contract', 'runtime', 'capture')}
REQUIRED = readiness.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in readiness.COMMON if k != 'prior_transfer_reference') + (
    'prior_readiness_reference', 'prior_diagnosis_reference')
sha, read_json, read_rows, exact = previous.sha, previous.read_json, previous.read_rows, previous.exact
require = previous._require
PRIOR = ROOT / 'logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01'
DIAGNOSIS = 'logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/analysis.json'


def read_prior(frozen):
    """Bind the immediately relevant immutable evidence, not an archive inventory."""
    refs = frozen.get('prior_readiness_reference') or {}
    require(set(refs) == {'preflight.json', 'result.json', 'supervisor_result.json', 'probe_trace.jsonl'},
            'Exact four prior readiness artifacts required')
    for name, digest in refs.items():
        require(sha(PRIOR / name) == digest, 'Prior readiness artifact changed: ' + name)
    entry = read_json(PRIOR / 'result.json')
    outer = read_json(PRIOR / 'supervisor_result.json')
    runtime = entry['runtime']
    require(entry['candidate'] == readiness.contract.CANDIDATE
            and runtime['first_failure']['category'] == readiness.contract.NOT_READY
            and runtime['readiness_sample_count'] == 4 and runtime['target_attempts'] == 0
            and outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids'] == [],
            'Prior readiness identity, failure or closeout differs')
    reference = frozen.get('prior_diagnosis_reference') or {}
    require(set(reference) == {'path', 'sha256'} and reference['path'] == DIAGNOSIS
            and sha(ROOT / DIAGNOSIS) == reference['sha256'], 'Prior CPU diagnosis binding differs')
    diagnosis = read_json(ROOT / DIAGNOSIS)
    require(diagnosis['status'] == 'PASS'
            and diagnosis['provenance']['raw_sha256'] == refs['probe_trace.jsonl'],
            'Prior diagnosis does not bind these raw samples')
    return True


def validate_frozen(frozen, *, index=None, candidate_contract=contract,
                    required_sources=REQUIRED, cpu_sources=NEW_CPU_SOURCES,
                    reference_validator=None, first_reason='bounded_drive_evidence'):
    contract = candidate_contract
    require(type(frozen.get('attempt_index')) is int and 1 <= frozen['attempt_index'] <= contract.LIMITS['apps'],
            'Independent drive evidence permits at most three Apps')
    require('minimal_carrier_reference' not in frozen and 'prior_transfer_reference' not in frozen,
            'The new ledger cannot borrow an old milestone reservation')
    return previous.validate_frozen(frozen, index=index, candidate_contract=contract,
        required_sources=required_sources, cpu_sources=cpu_sources, reference_validator=reference_validator or read_prior,
        minimum_attempt=1, reason_kinds=(first_reason, 'reviewed_engineering_fix',
            'same_configuration_constructor_recovery'))


def same_execution(left, right, *, common_keys=COMMON):
    return all(exact(left.get(k), right.get(k)) for k in common_keys + ('direct_input_sha256',))


def admit_case(index, frozen, state, *, shared, candidate_contract=contract, common_keys=COMMON,
               reference_validator=None, first_reason='bounded_drive_evidence'):
    contract = candidate_contract
    require(index == len(state) + 1 and index <= contract.LIMITS['apps']
            and all(r['events'][-1] == 'completed' for r in state.values())
            and shared.cumulative_tree_seconds(state) < contract.LIMITS['cumulative_tree_s'],
            'Independent App budget or prior reservation unresolved')
    (reference_validator or read_prior)(frozen)
    reason = frozen['recovery_reason']
    if index == 1:
        require(reason['kind'] == first_reason, 'First App needs its explicit passive evidence purpose')
        return
    old = read_json(shared.attempt_path(index - 1) / 'preflight.json')
    outer = read_json(shared.attempt_path(index - 1) / 'supervisor_result.json')
    checked = shared.reconcile_attempt(index - 1)
    require(outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids'] == []
            and checked['owned_remainder_status'] == 'OWNED_REMAINDER_ZERO'
            and checked.get('milestone_stop_required') is False,
            'Complete evidence, unsupported API, physical stop or unresolved tree cannot be retried')
    require(all(exact(old.get(k), frozen.get(k)) for k in common_keys), 'Repair altered a frozen physical condition')
    if reason['kind'] == 'same_configuration_constructor_recovery':
        require(checked.get('constructor_recovery_eligible') is True
                and old['direct_input_sha256'] == frozen['direct_input_sha256']
                and not any(r.get('recovery_kind') == reason['kind'] for r in state.values()),
                'Only one unchanged constructor recovery without effective capture is allowed')
        return
    require(reason['kind'] == 'reviewed_engineering_fix', 'A further App requires a concrete engineering repair')
    before, after = old['direct_input_sha256'], frozen['direct_input_sha256']
    changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    repair = reason.get('repair') or {}
    require(changed and repair.get('changed_paths') == changed
            and repair.get('reference_sha256') == {k: before.get(k) for k in changed}
            and repair.get('current_sha256') == {k: after.get(k) for k in changed}
            and repair.get('physical_contract_unchanged') is True,
            'Repair lacks exact reviewed source difference')
    previous.review(repair.get('evidence'))


def interval_contract(candidate_contract=contract):
    return dict(candidate_contract.protocol_manifest(), callback_limit=candidate_contract.LIMITS['init_physics'], native_pair_clock=True)


def _zero_writes(runtime, rows):
    backend = runtime.get('mounted_backend') or {}
    require(all(type(runtime.get(k)) is int and runtime[k] == 0 for k in
                ('target_attempts', 'target_returns', 'responses', 'holds', 'measured_intervals')),
            'Diagnostic runtime entered a motion/target path')
    require(runtime.get('source_calls') == dict(create=1, tensor_start=1, target=0)
            and runtime.get('target_gate_closed') is True, 'Source target path was not permanently closed')
    require(backend.get('q_ref') is None and backend.get('controller_generation') == 0
            and backend.get('hold_submissions') == 0
            and all(backend.get(k) == 0 for k in ('simulation_views_created', 'physics_steps',
                'root_pose_writes', 'root_velocity_writes', 'joint_state_writes', 'parameter_writes')),
            'Runtime state/control mutation observed')
    require(not any('.set_' in key or '.apply_' in key for key in backend.get('calls', {})),
            'Native setter or force API was attempted')
    forbidden = {'mounted_q_ref_frozen', 'mounted_joint_hold_before', 'mounted_joint_hold_return',
        'target_before', 'target_return', 'target_exception', 'mounted_hold', 'mounted_raw_propagation'}
    require(not any(r.get('event') in forbidden for r in rows), 'Forbidden motion/freeze raw event present')
    for row in rows:
        if row.get('event') in ('mounted_native_getter', 'mounted_native_call'):
            require(not row['api'].startswith(('set_', 'apply_')), 'Native mutation raw event present')
    return True


def _readiness_rows(samples, *, candidate_contract=contract):
    """Recompute the old numeric predicate; continuing after a pair is intentional."""
    streak = 0
    contract = candidate_contract
    ever_ready = False
    result = []
    for index, sample in enumerate(samples, 1):
        step, time = sample['clock']
        require(step == index and abs(time - index * contract.H) <= contract.TIME_TOLERANCE_S,
                'The original global completed indices are not covered consecutively')
        v = np.asarray(sample['root_link_velocity_w'], dtype=float)
        require(v.shape == (6,) and np.isfinite(v).all(), 'Readiness twist is malformed')
        linear, angular = float(np.linalg.norm(v[:3])), float(np.linalg.norm(v[3:]))
        passed = linear <= 1e-4 and angular <= 1e-4
        streak = streak + 1 if passed else 0
        ever_ready = ever_ready or streak >= 2
        result.append(dict(clock=[step, time], linear_speed_mps=linear, angular_speed_rps=angular,
            linear_pass=linear <= 1e-4, angular_pass=angular <= 1e-4, complete_pass=passed,
            consecutive_passes=streak, ready=streak >= 2, readiness_ever_observed=ever_ready,
            capture_window_complete=step == contract.LIMITS['init_physics'], motion_authorized=False))
        if getattr(contract, 'PERSISTENCE_STATISTICS', False):
            result[-1]['other_admission_pass'] = True
    return result, ever_ready


def raw_checks(entry, attempt, *, shared, candidate_contract=contract, allow_prefix=False,
               raw_rows=None, disk_seal=None):
    contract = candidate_contract
    limit = contract.LIMITS['init_physics']
    result = dict(complete=False, valid_failure_prefix=False, errors=[],
        capture_status=contract.NOT_ESTABLISHED, readiness_recomputed=False)
    try:
        rows = read_rows(Path(attempt) / 'probe_trace.jsonl') if raw_rows is None else raw_rows
        runtime = entry['runtime']
        failure = runtime.get('first_failure') or {}
        sealed = entry.get('sealed_probe') or {}
        failure_after_window = ((failure.get('clock') or {}).get('post_count', 0) > limit
            or failure.get('where') in ('sequential_stop_request', 'source_STOPPED_cleanup',
                'source_STOPPED_cleanup_context', 'app_close', 'native_teardown'))
        preserve_acquisition = bool(allow_prefix and sealed.get('drive_evidence_complete') is True
            and failure and failure_after_window)
        def many(event): return [r for r in rows if r.get('event') == event]
        def one(event):
            values = many(event)
            require(len(values) == 1, 'Exactly one ' + event + ' required')
            return values[0]
        require([r['journal_sequence'] for r in rows] == list(range(1, len(rows) + 1)),
                'Journal sequence incomplete')
        require(all(r['profile'] == contract.CANDIDATE and r['case_id'] == contract.CASE
                    for r in rows if 'guard_schema' in r), 'Wrong raw candidate')
        identity = one('mounted_adapter_identity')['identity']
        backend = runtime['mounted_backend']
        require(exact(identity, backend['identity']) and identity['frontend'] == 'FrontendNumpy'
                and identity['backend_ordinal'] == -1 and identity['carrier_frontend_is_sim_frontend']
                and identity['articulation']['frontend_is_sim_frontend']
                and identity['carrier_count'] == identity['carrier_max_shapes'] == 1
                and identity['articulation']['fixed_base'] is False
                and identity['articulation']['link_count'] == 7
                and identity['articulation']['dof_count'] == 6
                and identity['articulation']['max_shapes'] == 10
                and runtime['simulation_view_creations'] == 1, 'Original single native view identity differs')
        _zero_writes(runtime, rows)
        # The old helper uses initialization_boundary as a motion-origin marker.
        # Here it is only an endpoint observation: the complete passive window remains init.
        common_rows = [r for r in rows if r.get('event') != 'initialization_boundary']
        seal = one('probe_sealed')
        if preserve_acquisition:
            # Validate the durable acquired window under its actual sealed
            # physics counts. Later drain/closing failure remains in the full
            # entry and still prevents overall diagnostic completion below.
            acquired_entry = dict(entry, runtime=dict(runtime, physics=copy.deepcopy(sealed['physics'])))
            acquired_rows = [r for r in common_rows if r.get('event') not in ('physics_pre', 'physics_post')
                or r['journal_sequence'] < seal['journal_sequence']]
            readiness._common_raw(acquired_entry, attempt, acquired_rows, limits=contract.LIMITS, disk_seal=disk_seal)
        else:
            readiness._common_raw(entry, attempt, common_rows, limits=contract.LIMITS, disk_seal=disk_seal)
        physics = runtime['physics']
        prefix = allow_prefix and runtime.get('drive_evidence_complete') is not True and not preserve_acquisition
        require(preserve_acquisition or (physics['initialization_completed'] <= limit if prefix else physics['initialization_completed'] == limit)
                and physics['measurement_completed'] == 0
                and 0 <= physics['drain_completed'] <= contract.LIMITS['drain_physics']
                and physics['started'] <= contract.LIMITS['total_physics']
                and physics['pending'] == 0, 'Diagnostic physics partition differs')
        all_decisions = many('mounted_drive_evidence_sample')
        all_sample_rows = many('mounted_native_sample')
        decisions = [r for r in all_decisions if r['evidence']['status'] == 'COMPLETE'] if prefix else all_decisions
        count = len(decisions)
        sample_rows = all_sample_rows[:count] if prefix else all_sample_rows
        require(0 < count <= limit and (prefix or count == limit)
                and len(sample_rows) == count
                and all(r['journal_sequence'] < seal['journal_sequence'] for r in all_decisions + all_sample_rows)
                and (prefix or len(all_sample_rows) == limit),
                'Diagnostic samples must cover the fixed window or its original valid prefix before seal')
        boundary = one('initialization_boundary')
        require(boundary['clock'] == sample_rows[0]['clock'], 'Initialization endpoint is not the first actual sample')
        packets, samples = {}, []
        for row in rows:
            if row.get('event') == 'mounted_native_getter':
                require(row['before_clock'] == row['after_clock'], 'Getter crossed physics')
                packets[row['scope'] + '.' + row['api']] = row
            elif row.get('event') == 'mounted_native_sample' and len(samples) < count:
                clock = [row['clock']['post_count'], row['clock']['completed_time_s']]
                require(row['sample']['clock'] == clock
                        and all(packets['articulation.' + name]['after_clock'] == clock for name in native.GETTERS),
                        'Stale native sample projection')
                samples.append(previous._native_sample(row['sample'], packets, identity))
        speed_rows, ready = _readiness_rows(samples, candidate_contract=contract)
        geometry = entry['carrier_configuration']['evidence']['geometry']
        context = dict(geometry=geometry, info=dict(colliders=[dict(item,
            bbox_min=item['local_bbox_min'], bbox_max=item['local_bbox_max']) for item in geometry['colliders']]),
            envelope_geometry=load_cr12_geometry())
        writer = object.__new__(native.RootMotionWriter)
        writer.provider = SimpleNamespace(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF), layout='carrier_floating')
        writer.check_counts = {k: 0 for k in ('identity', 'root_body', 'fk', 'jacobian', 'instantaneous_twist')}
        writer.maxima = {}
        controller = pc.CommandIntegrator(samples[0]['q'], limits=backend['parameter_admission']['joints']['get_dof_limits'])
        initial_state = one('mounted_readiness_controller_created')['state']
        require(initial_state['initial_q'] == samples[0]['q'].tolist()
                and initial_state['previous'] == controller.previous.tolist()
                and initial_state['trust_radians'] == controller.trust_radians.tolist()
                and initial_state['generation'] == 0, 'Original controller anchor differs')
        for sample, saved, expected in zip(samples, decisions, speed_rows):
            evidence = saved['evidence']
            writer._check_spatial(sample)
            controller.check_actual(sample['q'], sample['dq'])
            evaluated = scene.validate_current_geometry(context, sample)
            require(evaluated['status'] == 'PASS' and exact(evaluated, evidence['checks']['geometry']),
                    'Fresh agv-frame geometry differs')
            mp, ma = pc.pose_error(sample['carrier']['pose'], sample['root_pose'])
            require(mp <= native.THRESHOLDS['position_tracking_m']
                    and ma <= native.THRESHOLDS['rotation_tracking_rad'], 'Original mount guard failed')
            require(exact(evidence['sample'], native._plain(sample)) and evidence['controller'] == initial_state
                    and all(exact(evidence['decision'].get(k), value) for k, value in expected.items())
                    and evidence['status'] == 'COMPLETE'
                    and evidence['carrier_target_attempts'] == evidence['q_ref_freezes'] == evidence['controller_commits'] == 0
                    and evidence['backend']['q_ref'] is None
                    and evidence['backend']['controller_generation'] == evidence['backend']['hold_submissions'] == 0,
                    'Passive decision, controller or sample differs')
            carrier_rows = [r for r in many('actual_read') if r['actual']['clock'] == saved['clock']]
            require(len(carrier_rows) == 1 and exact(carrier_rows[0]['actual'], evidence['carrier_actual']),
                    'Carrier native actual does not bind this sample')
            require(evidence['physics']['initialization_completed'] == sample['clock'][0]
                    and evidence['physics']['measurement_completed'] == 0, 'Initialization relabelled as motion')
        contact_rows = rows
        contact_backend = backend
        if prefix:
            contact_rows = [r for r in rows if r.get('event') != 'mounted_contact_sample' or r['clock'][0] <= count]
            contact_backend = dict(backend, contacts=backend['contacts'][:count])
        previous._parameter_and_contact_checks(contact_rows, samples, identity, contact_backend, geometry,
            readiness_profile=True, ready_index=None, expected_holds=0)
        require(exact(runtime['drive_evidence_samples'], [r['evidence'] for r in all_decisions])
                and exact(runtime['readiness_samples'], runtime['drive_evidence_samples'])
                and (prefix or (runtime['readiness_sample_count'] == limit and runtime['readiness_complete'] is ready
                    and (preserve_acquisition or runtime['drive_target_capture_status'] == contract.PASS))), 'Diagnostic summary differs')
        expected_clocks = {key: None for key in runtime['evidence_clocks']}
        passed = [r for r in all_decisions if r['evidence']['decision']['complete_pass']]
        expected_clocks['last_valid_readiness_clock'] = passed[-1]['clock'] if passed else None
        expected_clocks['last_legitimate_actual_clock'] = all_sample_rows[-1]['clock']
        drains = [r for r in many('physics_post') if r['journal_sequence'] > seal['journal_sequence']]
        expected_clocks['drain_end_clock'] = drains[-1]['clock'] if drains else None
        require(exact(runtime['evidence_clocks'], expected_clocks), 'Evidence clocks or motion NOT_RUN differ')
        calls = {}
        returned_calls = set()
        for row in rows:
            if row.get('event') in ('mounted_native_getter', 'mounted_native_call'):
                key = row['scope'] + '.' + row['api']
                calls[key] = calls.get(key, 0) + 1
                returned_calls.add((key, tuple(row['before_clock'])))
            elif prefix and row.get('event') == 'mounted_native_exception':
                key = row['scope'] + '.' + row['api']
                # An actual getter attempt can fail before producing any array.
                # A rejected returned packet already has a getter row and must
                # not be counted twice when its exception is recorded later.
                if (key, tuple(row['before_clock'])) not in returned_calls:
                    calls[key] = calls.get(key, 0) + 1
        require(exact(calls, backend['calls']), 'Native API call summary differs from raw')
        target_result = _target_checks(entry, rows, decisions, identity, candidate_contract=contract, prefix=prefix)
        serial = shared.sequential_record_checks(entry, attempt, require_complete=not (prefix or preserve_acquisition),
            interval_contract=interval_contract(contract), raw_rows=rows)
        require(serial['complete'], 'Serial owner/exit/STOPPED contract differs: ' + str(serial.get('errors')))
        if prefix:
            failure = runtime.get('first_failure') or {}
            proof = many('mounted_guard_failure')
            require(failure and proof and (proof[0]['category'] or 'OBSERVATION_CONTRACT_NOT_ESTABLISHED') == failure['category']
                    and proof[0]['error_type'] == failure['type'] and proof[0]['message'] == failure['message']
                    and runtime.get('probe_evidence_complete') is False,
                    'Truncated data lacks its durable first failure')
        else:
            require((preserve_acquisition or runtime.get('first_failure') is None and runtime.get('drive_evidence_complete') is True
                    and runtime.get('probe_evidence_complete') is True) and runtime.get('protocol_callbacks') == limit,
                    'A hard failure or incomplete capture cannot be diagnostic success')
        result.update(complete=not (prefix or preserve_acquisition), valid_failure_prefix=prefix,
            capture_status=contract.PARTIAL if prefix or preserve_acquisition else contract.PASS,
            readiness_recomputed=True, readiness_complete=ready, readiness_samples=count,
            speed_sequence=speed_rows, geometry_pass=True, zero_runtime_target_writes=True,
            target_evidence=target_result, sequential=serial, strong_propagation='NOT_ESTABLISHED')
        if allow_prefix:
            result['acquisition_window_complete'] = not prefix
            result['post_capture_failure'] = copy.deepcopy(failure) if preserve_acquisition else None
            statistics_rows = copy.deepcopy(speed_rows)
            for row in all_decisions[count:]:
                unknown = copy.deepcopy(row['evidence']['decision'])
                unknown['other_admission_pass'] = None
                statistics_rows.append(unknown)
            result['statistics_input_rows'] = statistics_rows
    except (OSError, KeyError, TypeError, ValueError, IndexError, AssertionError, RuntimeError) as exc:
        result['errors'].append(repr(exc))
        # An incomplete diagnostic remains useful evidence. Do not turn a
        # copied first getter into a complete pair or discard it on closeout.
        if 'rows' in locals():
            attempts = [r for r in rows if r.get('event') == 'mounted_drive_target_attempt']
            successes = [r for r in rows if r.get('event') == 'mounted_drive_target_success']
            result['observed_getter_attempts'] = {k: sum(r.get('kind') == k for r in attempts) for k in ('position', 'velocity')}
            result['observed_getter_successes'] = {k: sum(r.get('kind') == k for r in successes) for k in ('position', 'velocity')}
            if successes:
                result['capture_status'] = contract.PARTIAL
    return result


def _target_checks(entry, rows, decisions, identity, *, candidate_contract=contract, prefix=False,
        event_index=None):
    """Replay copied native packets against final composed source and actual q/dq."""
    from _cr12_mounted_drive_capture import COMPARISON_POLICY, resolve_target_mapping, compare_target_evidence
    contract = candidate_contract
    count = len(decisions)
    runtime = entry['runtime']
    def many(name):
        return ([r for r in rows if r.get('event') == name] if event_index is None
            else event_index.get(name, []))
    def only(values, why):
        require(len(values) == 1, why)
        return values[0]
    preplay = only(many('mounted_preplay_composed_evidence'), 'Exactly one pre-PLAY composed snapshot required')
    source = preplay['evidence']
    play = only(many('play_armed'), 'Exactly one PLAY required')
    require(preplay['journal_sequence'] < play['journal_sequence']
            and preplay['clock']['pre_count'] == preplay['clock']['post_count'] == 0
            and source['context']['playing'] is False and source['context']['phase'] == 'STOPPED_PREPLAY'
            and source['edit_target_before'] == source['edit_target_after']
            and source['property_setters'] == source['scene_edits'] == 0
            and exact(source['comparison_policy'], COMPARISON_POLICY)
            and exact(source, runtime['preplay_composed_snapshot']), 'Pre-PLAY source identity/timing/projection differs')
    capture = runtime['mounted_backend']['drive_target_capture']
    require(exact(capture['source_snapshot'], source) and (prefix or capture['sealed'] is True)
            and exact(capture['comparison_policy'], COMPARISON_POLICY)
            and (prefix or capture['attempts'] == capture['successes'] == dict(position=count, velocity=count)),
            'Exact fixed-window target getter counts required')
    all_native_rows = many('mounted_drive_target_sample')
    native_rows = all_native_rows[:count] if prefix else all_native_rows
    require(len(native_rows) == count and (prefix or not many('mounted_drive_target_partial'))
            and exact(capture['samples'][:count] if prefix else capture['samples'], [r['evidence'] for r in native_rows]),
            'Target capture raw/summary coverage differs')
    require(prefix or len(many('mounted_drive_target_attempt')) == len(many('mounted_drive_target_raw'))
            == len(many('mounted_drive_target_success')) == 2*count, 'Getter attempt/raw/success events incomplete')
    statuses, compared = [], []
    properties = (('state_position', 'degree'), ('state_velocity', 'degree/second'),
        ('position_target', 'degree'), ('velocity_target', 'degree/second'))
    source_complete = len(source.get('joints', [])) == 6
    for joint in source.get('joints', []):
        source_complete = source_complete and joint.get('state_api_valid') is True and joint.get('drive_api_valid') is True
        for name, unit in properties:
            prop = joint.get('properties', {}).get(name, {})
            value = prop.get('value')
            source_complete = bool(source_complete and prop.get('valid') is True
                and prop.get('name') and prop.get('type_name') and prop.get('unit') == unit
                and prop.get('classification') in ('AUTHORED', 'SCHEMA_FALLBACK')
                and prop.get('read_error') is None and type(value) in (int, float) and math.isfinite(value))
    for index, (native_row, decision) in enumerate(zip(native_rows, decisions), 1):
        target = native_row['evidence']
        sample = decision['evidence']['sample']
        clock = sample['clock']
        context = target['context']
        require(target['status'] == 'COMPLETE' and target['clock'] == clock
                and target['actual_q'] == sample['q'] and target['actual_dq'] == sample['dq']
                and exact(target, decision['evidence']['drive_targets']) and exact(target['identity'], identity),
                'Target sample does not bind the same complete native sample')
        require(context['clock'] == decision['clock'] and context['owner']['clock'] == decision['clock']
                and context['owner']['owner_token'] == native_row['legacy_owner_token']
                and context['owner']['accepted_sequence'] == native_row['legacy_accepted_sequence']
                and exact(context['identity'], decision['evidence']['carrier_actual']['identity'])
                and context['view_identity']['simulation_view_id'] == identity['simulation_view_id']
                and context['view_identity']['rigid_view_id'] == identity['carrier_view_id'],
                'Getter owner/clock/Stage/PLAY/view identity differs')
        metadata = target['native_mapping_metadata']
        require(metadata['native_names'] == identity['articulation']['joint_names']
                and metadata['native_paths'] == identity['articulation']['dof_paths']
                and metadata['provider_joint_ids'] == sample['identity']['joint_indices'],
                'Native mapping metadata differs from admitted original view')
        mapping = resolve_target_mapping(source, **metadata)
        require(exact(mapping, target['mapping']), 'Joint mapping projection differs')
        for kind, api, unit in (('position', 'get_dof_position_targets', 'radian'),
                ('velocity', 'get_dof_velocity_targets', 'radian/second')):
            evidence = target[kind]
            value = previous._array(evidence['packet'], (1, 6))
            descriptor = evidence['packet']['descriptor']
            require(descriptor['type'] == 'numpy.ndarray' and descriptor['cpu_copy_from_cuda'] is False
                    and descriptor['device_ordinal'] == -1 and len(descriptor['strides_bytes']) == 2
                    and all(type(v) is int and v >= 0 for v in descriptor['strides_bytes'])
                    and evidence['api'] == api and evidence['unit'] == unit and evidence['valid'] is True
                    and evidence['before_clock'] == evidence['after_clock'] == clock
                    and evidence['context_before'] == evidence['context_after'] == context
                    and evidence['native_view_id'] == identity['articulation']['native_view_id'],
                    'Original NumPy target packet/clock/identity differs')
            attempt = only([r for r in many('mounted_drive_target_attempt') if r['kind'] == kind and r['clock'] == clock],
                'Target attempt missing or duplicated')
            success = only([r for r in many('mounted_drive_target_success') if r['kind'] == kind and r['clock'] == clock],
                'Target success missing or duplicated')
            raw = only([r for r in many('mounted_drive_target_raw') if r['kind'] == kind
                and r['evidence']['before_clock'] == clock], 'Target copied raw packet missing or duplicated')
            original = only([r for r in many('mounted_native_getter') if r['scope'] == 'articulation'
                and r['api'] == api and r['before_clock'] == clock], 'No original public native target getter packet')
            require(attempt['attempt'] == success['success'] == index and attempt['api'] == api
                    and attempt['context'] == context and attempt['native_view_id'] == evidence['native_view_id']
                    and original['before_clock'] == original['after_clock'] == clock
                    and exact(original['packet'], evidence['packet'])
                    and exact(raw['evidence'], dict(evidence, valid=False))
                    and exact(success['evidence'], evidence)
                    and attempt['journal_sequence'] < original['journal_sequence'] < raw['journal_sequence']
                    < success['journal_sequence'] < native_row['journal_sequence'] < decision['journal_sequence'],
                    'Target success is not backed by this copied native getter result')
            require(all(r['legacy_owner_token'] == native_row['legacy_owner_token']
                        and r['legacy_accepted_sequence'] == native_row['legacy_accepted_sequence']
                        for r in (attempt, original, raw, success)), 'Target getter changed serial owner')
        comparison = compare_target_evidence(source, mapping, target['position']['packet']['values'],
            target['velocity']['packet']['values'], sample['q'], sample['dq'])
        if getattr(contract, 'COMPACT_SAMPLE_EVIDENCE', False):
            from _cr12_mounted_drive_capture import compact_target_comparison
            comparison = compact_target_comparison(comparison)
        require(exact(comparison, target['comparison']), 'Source/native comparison projection differs')
        statuses.append(comparison['status'])
        compared.append(dict(clock=clock, comparison=comparison))
    status = ('SAMPLED_NATIVE_TARGETS_MATCH_SOURCE' if all(v == 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE' for v in statuses)
        else 'DIFFERENCE_OBSERVED' if 'DIFFERENCE_OBSERVED' in statuses else 'COMPARISON_UNKNOWN')
    return dict(comparison_status=status, samples=compared, attempts=capture['attempts'], successes=capture['successes'],
        preplay_source_complete=source_complete, step_zero_native_state='UNKNOWN')


def completion_checks(entry, outer, attempt, *, shared, candidate_contract=contract,
                       reference_validator=None, raw_reviewer=None):
    contract = candidate_contract
    limits = contract.LIMITS
    frozen = read_json(Path(attempt) / 'preflight.json')
    runtime = entry.get('runtime') or {}
    raw = (raw_reviewer(entry, attempt, shared=shared) if raw_reviewer is not None
        else raw_checks(entry, attempt, shared=shared, candidate_contract=contract))
    scene_result = previous.scene_checks(entry, attempt, require_execution_endpoint=raw['complete'],
        require_initialization_endpoint=runtime.get('initialization_boundary_reached') is True)
    audit = shared.execution_native_audit(entry, outer, frozen)
    p = runtime.get('physics') or {}
    counts = all(type(p.get(k)) is int and 0 <= p[k] <= cap for k, cap in
        (('started', limits['total_physics']), ('completed', limits['total_physics']),
         ('initialization_completed', limits['init_physics']), ('measurement_completed', 0), ('drain_completed', limits['drain_physics'])))
    counts = counts and p.get('initialization_completed') == limits['init_physics'] and p.get('pending') == 0 \
        and p.get('started') == p.get('completed') == p.get('total_completed') \
        and p.get('total_completed') == sum(p.get(k, 99) for k in ('initialization_completed', 'measurement_completed', 'drain_completed'))
    bounds = all(type(entry.get(k)) in (int, float) and math.isfinite(entry[k]) and 0 <= entry[k] <= cap
        for k, cap in (('stage_outer_updates', limits['stage_updates']), ('playing_outer_updates', limits['playing_updates']),
                      ('stage_elapsed_s', limits['stage_s']), ('playing_elapsed_s', limits['playing_s'])))
    checks = dict(candidate_identity=entry.get('candidate') == contract.CANDIDATE
            and entry.get('case_id') == entry.get('run_role') == outer.get('run_role') == contract.CASE
            and exact(entry.get('profile'), contract.profile_manifest())
            and exact(entry.get('protocol'), contract.protocol_manifest()),
        historical_reference=(reference_validator or read_prior)(frozen), fresh_scene=scene_result['complete'],
        raw_diagnostic_capture=raw['complete'], zero_runtime_target_writes=raw.get('zero_runtime_target_writes') is True,
        native_clean=audit['clean'], bounded_physics=counts and bounds,
        unchanged_scope=entry.get('lab_reset_calls') == entry.get('explicit_simulate_fetch_render_calls')
            == entry.get('business_transitions') == 0 and entry.get('strong_propagation') == 'NOT_ESTABLISHED',
        stop_and_recording=entry.get('simulation_stop_requested') is True
            and entry.get('simulation_stop_returned') is True
            and entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True
            and runtime.get('secondary_errors') == [] and outer.get('supervisor_errors') == [],
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result', {}).get('status') == 'PASS')
    roles = read_rows(Path(attempt) / 'process_roles.jsonl') if (Path(attempt) / 'process_roles.jsonl').exists() else []
    facts = closeout.summarize_closeout(entry, outer, outer.get('owned_process_exit_records') or [], roles,
        policy=frozen['closeout_policy'], helper_images=frozen['helper_images'], experiment_pass=all(checks.values()))
    raw.update(scene=scene_result, bounded_physics=counts and bounds)
    return dict(checks=checks, protocol_records=raw, native_capture_audit=audit, role_aware_closeout=facts)


def outcome(entry, outer, *, completion_reason='four_sample_native_drive_evidence_complete'):
    runtime = entry.get('runtime') or {}
    raw = outer.get('transfer_validation') or {}
    captured = raw.get('complete') is True
    passed = outer.get('advance_allowed') is True
    unresolved = outer.get('all_owned_processes_exited') is not True
    failure = runtime.get('first_failure') or next(iter(entry.get('failures') or []), {})
    engineering = (not captured and not unresolved
        and failure.get('type') in ('KeyError', 'AttributeError', 'NameError', 'UnboundLocalError', 'TypeError', 'OSError')
        and failure.get('category') not in ('NATIVE_DRIVE_TARGET_API_UNSUPPORTED', 'MOBILE_NATIVE', 'PHYSICS_GUARD'))
    constructor = (not captured and not unresolved and not runtime.get('drive_evidence_samples')
        and 'app_constructor_begin' in (outer.get('stage_names') or [])
        and outer.get('app_ready_event') is None and 'app_ready' not in (outer.get('stage_names') or []))
    stop = captured or passed or unresolved or not (engineering or constructor)
    return dict(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING', milestone_stop_required=stop,
        milestone_reason=completion_reason if captured else
            'owned_remainder_unresolved' if unresolved else 'same_configuration_constructor_recovery' if constructor else
            'reviewed_drive_evidence_engineering_repair_only' if engineering else 'bounded_drive_evidence_stop',
        diagnostic_capture_complete=captured, diagnostic_success=passed, constructor_recovery_eligible=constructor,
        readiness_established=raw.get('readiness_complete') is True,
        comparison_status=(raw.get('target_evidence') or {}).get('comparison_status', 'COMPARISON_UNKNOWN'),
        motion_qualification=False, mounted_short_pose_observed=False, strong_propagation='NOT_ESTABLISHED',
        mechanism_qualification=False, cr12_full_transport_qualified=False, parking_qualification=False,
        original_r1_qualified=False, d1_qualified=False, original_r1_qualification=False,
        original_d1_qualification=False, init_qualification=False, target_pose_protocol_qualification=False,
        minimal_carrier_qualification=False, physical_target_failure=False, target_stage='NOT_RUN')

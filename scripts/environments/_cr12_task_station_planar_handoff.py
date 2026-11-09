"""Same-boundary read-only export and CPU-only command preview.

Inputs must already be copied by the single controlled runtime and its original
guards. This numerical helper cannot authenticate an arbitrary external dict.
No controller transfer, native call, Camera, Host or authority port exists here.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import numpy as np

import _cr12_pose_control as pc
import _cr12_mobile_base as mobile
import _cr12_mobile_base_profile as mobile_profile
import _cr12_acceleration_diagnostic_contract as acceleration
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_identifiable_translation_contract import (
    H, TIME_TOLERANCE_S, freeze_targets, source_receipt_metrics, plain)

PROFILE = 'cr12_task_station_planar_motion_v1'
CASE = 'TASK_STATION_PLANAR_MOTION'
GOAL_SHA256 = '086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b'
SCHEMA = 'cr12_task_station_readonly_handoff_v1'


class HandoffError(ValueError):
    category = 'READONLY_HANDOFF_NOT_ESTABLISHED'


class AnalysisSourceError(HandoffError):
    """A required same-boundary/source fact failed, not a preview refusal."""
    category = 'READONLY_ANALYSIS_SOURCE_INVALID'


class _AnalysisIntegrator(pc.CommandIntegrator):
    """Original CPU proposal mathematics with no usable commit operation."""
    def commit(self, *args, **kwargs):
        raise HandoffError('Readonly analysis integrator cannot commit')


def digest(value):
    return hashlib.sha256(json.dumps(plain(value), sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('utf-8')).hexdigest()


def goal_digest(goal):
    a = np.asarray(goal, dtype='<f8')
    if a.shape != (4, 4) or not np.isfinite(a).all():
        raise HandoffError('Invalid fixed world goal')
    return hashlib.sha256(a.tobytes(order='C')).hexdigest()


def require(value, message):
    if not value:
        raise HandoffError(message)


def require_boundary_clock(stamp, expected):
    require(isinstance(stamp, dict), 'Original runtime clock dictionary required')
    require(type(stamp.get('pre_count')) is int and type(stamp.get('post_count')) is int
            and stamp['pre_count'] == stamp['post_count'] == expected[0]
            and type(stamp.get('pending')) is int and stamp['pending'] == 0
            and stamp.get('phase') == 'OUTSIDE_STEP', 'Runtime boundary counts/phase differ')
    require(math.isfinite(float(stamp.get('completed_time_s', float('nan')))) and
            abs(stamp['completed_time_s']-expected[1]) <= TIME_TOLERANCE_S,
            'Runtime completed time differs')


def make_fixture_request(model, attempt_id, *, profile=PROFILE, task_id=0, robot_id=None):
    """Build the authored task, never from the current robot end effector."""
    if profile==acceleration.MULTI_ROBOT_PROFILE:
        from _cr12_multi_robot_fixture import make_request
        return make_request(model,attempt_id,task_id//2 if robot_id is None else robot_id,task_id)
    require(isinstance(attempt_id, str) and bool(attempt_id), 'Explicit fixture attempt required')
    require(profile == PROFILE or profile in acceleration.PROFILES, 'Unknown task station fixture profile')
    plan = mobile.MobileBasePlan(model)
    goal = plan.world_goal
    require(goal_digest(goal) == plan.world_goal_sha256 == GOAL_SHA256,
            'Current authored Scanner world goal differs from the approved source')
    require(tuple(mobile_profile.END_POSE) == (0.3, 0.0, 0.053, math.pi / 12),
            'Current authored AGV station differs')
    request = _request_from_fixed_goal(goal, attempt_id, profile)
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_fixture import task_input
        require(type(task_id) is int and task_id in (0,1), 'Two-task fixture task ID must be 0 or 1')
        request['task_id']=task_id
        request['task']=task_input(task_id)
        request.pop('request_sha256')
        request['request_sha256']=digest(request)
    else:
        require(type(task_id) is int and task_id==0, 'Original fixture has exactly task0')
    return request


def _request_from_fixed_goal(goal, attempt_id, profile):
    """Serialize the authored request; never derive its goal from current EE."""
    request = dict(schema='cr12_task_station_fixture_request_v1', scope='FIXTURE_ONLY',
        profile=profile, case_id=CASE, attempt_id=attempt_id, robot_id=0, task_id=0,
        task=dict(world_goal=goal.tolist(), world_goal_sha256=GOAL_SHA256,
                  world_goal_bytes_hex=np.asarray(goal, dtype='<f8').tobytes(order='C').hex(),
                  goal_encoding='little-endian-float64-row-major-4x4',
                  base_goal_xyzyaw=list(mobile_profile.END_POSE),
                  base_goal_frame='world / AGV link origin',
                  source='MobileBasePlan configured END_POSE and GOAL_Q_DEG',
                  stance_selection='one original configured fixture stance'),
        claim_created=False, production_binding_created=False, authority_transaction=False,
        arm_enable=False, camera_requests=0)
    request['request_sha256'] = digest(request)
    return request


def validate_request(request, model):
    require(isinstance(request, dict), 'Fixture request missing')
    if request.get('profile')==acceleration.MULTI_ROBOT_PROFILE:
        from _cr12_multi_robot_fixture import validate_request as validate_m2
        return validate_m2(request,model)
    require(request == make_fixture_request(model, request.get('attempt_id'), profile=request.get('profile'),task_id=request.get('task_id')),
            'Request, original station or immutable world goal changed')
    return np.array(request['task']['world_goal'], dtype=np.float64, copy=True)


def reconstruct_original_integrator(state, joint_limits=None, *, analysis_only=False):
    """An independent preview copy; the original object is never passed here."""
    require(isinstance(state, dict) and isinstance(state.get('object_id'), str),
            'Original controller identity missing')
    limits = pc.JOINT_LIMITS if joint_limits is None else np.asarray(joint_limits, dtype=float)
    factory = _AnalysisIntegrator if analysis_only else pc.CommandIntegrator
    replica = factory(np.asarray(state['initial_q'], dtype=float), limits=limits)
    require(type(state.get('generation')) is int and state['generation'] == replica.generation == 0,
            'Actual-only controller generation changed')
    require(np.array_equal(replica.previous, state['previous']) and
            np.array_equal(replica.trust_radians, state['trust_radians']),
            'Controller previous/trust cannot be inherited exactly')
    require(hex(id(replica)) != state['object_id'], 'CPU replica must have a separate identity')
    return replica


def unchanged(replica, state):
    return bool(np.array_equal(replica.initial_q, state['initial_q']) and
                np.array_equal(replica.previous, state['previous']) and
                np.array_equal(replica.trust_radians, state['trust_radians']) and
                replica.generation == state['generation'])


def numpy_dls_actual(sample, reference, model):
    """Existing DLS equation at lambda=.01; no Torch/native execution."""
    q = np.asarray(sample['q'], dtype=float)
    base = np.asarray(sample['body_poses']['agv'], dtype=float)
    ee = np.asarray(sample['body_poses']['link_6'], dtype=float)
    com = np.asarray(sample['com_local'], dtype=float)[-1]
    native = np.asarray(sample['jacobian'], dtype=float)
    mapping = pc.resolve_mapping(
        [p.rsplit('/', 1)[-1] for p in sample['identity']['body_paths']],
        [p.rsplit('/', 1)[-1] for p in sample['identity']['joint_paths']],
        sample['identity']['fixed_base'], layout='carrier_floating')
    require(sample.get('layout') == 'carrier_floating', 'Floating source layout required')
    require(sample['identity']['body_indices'] == mapping['body_ids'] and
            sample['identity']['joint_indices'] == mapping['joint_ids'], 'Named mapping changed')
    actor, center = model.jacobians(q, base, com)
    adapter = pc.select_jacobian_adapter(native, actor, center)
    jacobian = pc.adapt_jacobian(native, adapter['reference_point'], base, ee, com)
    actual = pc.in_root(base, ee)
    desired = pc.in_root(base, pc.ee_from_scanner(reference))
    rotation = np.eye(4)
    rotation[:3, :3] = desired[:3, :3] @ actual[:3, :3].T
    quat = pc.pose_to_wxyz(rotation)[1]
    sine = float(np.linalg.norm(quat[1:]))
    angle = np.zeros(3) if sine < 1e-15 else quat[1:] * (2 * math.atan2(sine, quat[0]) / sine)
    error = np.r_[desired[:3, 3] - actual[:3, 3], angle]
    delta = jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + .01**2 * np.eye(6), error)
    return q + delta, plain(dict(mapping=mapping, reference_point=adapter,
        adapted_six_arm_column_jacobian=jacobian, actual_ee_in_actual_base=actual,
        reference_ee_in_actual_base=desired, pose_error_vector=error, raw_delta=delta,
        arithmetic='float64 NumPy CPU equation; not Torch float32 equivalence',
        base_columns_used=False, base_twist_compensation=False, com_conversion_count=int(adapter['reference_point']=='com')))


def proposal_preview(sample, state, q_ik, native_targets, joint_limits=None, *, analysis_only=False):
    replica = reconstruct_original_integrator(state, joint_limits, analysis_only=analysis_only)
    before = digest(state)
    try:
        p = replica.propose(sample['q'], sample['dq'], q_ik)
        actual = np.asarray(sample['q']); target = np.asarray(native_targets)[0]
        result = plain(dict(status='CPU_PROPOSAL_ACCEPTED', q_ik=q_ik, q_cmd=p.q,
            dq_cmd=p.dq, raw_delta=p.raw_delta,
            q_cmd_minus_actual=p.q-actual, q_cmd_minus_previous=p.q-replica.previous,
            q_cmd_minus_native_target=p.q-target,
            maximum_abs_qcmd_minus_actual_rad=float(np.max(np.abs(p.q-actual))),
            maximum_abs_qcmd_minus_previous_rad=float(np.max(np.abs(p.q-replica.previous))),
            maximum_abs_qcmd_minus_native_target_rad=float(np.max(np.abs(p.q-target))),
            maximum_abs_dqcmd_rad_s=float(np.max(np.abs(p.dq))),
            minimum_trust_margin_rad=float(np.min(replica.trust_radians-np.abs(p.q-replica.initial_q)))))
    except pc.PoseCheckError as exc:
        result = dict(status='CPU_PROPOSAL_REJECTED', category=exc.category,
                      message=str(exc), details=plain(exc.details), q_ik=plain(q_ik))
    require(unchanged(replica, state) and digest(state) == before, 'Preview changed controller snapshot')
    result.update(real_controller_object_id=state['object_id'], cpu_replica_is_distinct=True,
                  inherited_context_sha256=before, controller_unchanged=True,
                  setter_calls=0, commit_calls=0, actual_arm_enable=False)
    return result


def export_readonly_handoff(sample, *, model, request, controller, initial_controller,
        drive_targets, frozen_targets, baseline_completed, last_target, pending_target,
        parking, source_receipt, context, joint_limits=None, acceleration_diagnostics=None):
    """Called once after complete fixed PARK, at the same controlled boundary."""
    before = digest(dict(sample=sample, controller=controller, request=request, context=context))
    goal = validate_request(request, model)
    require(request['profile'] in (PROFILE, acceleration.PROFILE), 'Legacy handoff profile required')
    require(type(baseline_completed) is int and 2 <= baseline_completed <= 4, 'Invalid admission boundary')
    completed = baseline_completed + 1023
    require(sample['source'] == 'independent_native_getters', 'Actual source must be controlled native getters')
    require(sample['clock'][0] == completed and abs(sample['clock'][1]-completed*H) <= TIME_TOLERANCE_S,
            'Handoff must occur at fixed row1023')
    require(source_receipt_metrics(sample, source_receipt)['passed'], 'Original source checks incomplete')
    if request['profile'] == acceleration.PROFILE:
        diagnostics = acceleration_diagnostics
        require(isinstance(diagnostics, dict) and diagnostics.get('schema') == acceleration.SUMMARY_SCHEMA
            and diagnostics.get('profile') == acceleration.PROFILE
            and diagnostics.get('policy_version') == acceleration.VERSION
            and diagnostics.get('attempt_id') == request['attempt_id'], 'Diagnostic profile/attempt coverage missing')
        require(diagnostics.get('observed_interval_count') == diagnostics.get('durable_interval_count') == 1023
            and diagnostics.get('unknown_interval_count') == diagnostics.get('coverage_gap_count') == 0,
            'Readonly export lacks the required durable interval diagnostics')
        last = diagnostics.get('last_interval_ref') or {}
        require(last.get('row') == 1023 and last.get('clock') == list(sample['clock']),
            'Diagnostic snapshot is not current at the handoff boundary')
        disposition = source_receipt.get('acceleration') or {}
        require(disposition.get('policy') == acceleration.RECORD_MODEL_BUDGET_EVENT
            and disposition.get('policy_version') == acceleration.VERSION
            and disposition.get('interval_ref') == last, 'Source receipt diagnostic policy/ref differs')
    else:
        require(acceleration_diagnostics is None, 'Legacy handoff cannot claim diagnostic profile coverage')
    require_boundary_clock(context['clock'], sample['clock'])
    require_boundary_clock(context['owner']['clock'], sample['clock'])
    require(context['owner']['owner_token'] == source_receipt['owner_token'], 'Owner token mismatch')
    require(context['owner']['clock']['phase'] == 'OUTSIDE_STEP' and
            context['owner']['clock']['pending'] == 0 and context['view_identity'], 'Illegal owner phase/view')
    require(pending_target is None and last_target['target_index'] == 902 and
            last_target['returned'] is True and last_target.get('exception') is None,
            'Final target missing, exceptional or still pending')
    final_clock = [baseline_completed + 903, (baseline_completed + 903)*H]
    require(plain(last_target['expected_consumption_clock']) == final_clock and
            last_target.get('consumed') is True and plain(last_target.get('consumed_clock')) == final_clock,
            'Last actual consumption clock differs or is unconfirmed')
    require(parking['passed'] is True and parking['count'] == 121 and parking.get('first_failure') is None,
            'Complete fixed parking window required')
    require(plain(parking['first_clock']) == final_clock and
            plain(parking['last_clock']) == plain(sample['clock']), 'Parking window shifted or stale')
    require(abs(parking['last_clock'][1]-parking['first_clock'][1]-120*H) <= TIME_TOLERANCE_S,
            'Fixed parking duration differs')
    for name, twist in [('root', sample['root_link_velocity_w']), ('carrier', sample['carrier']['link_velocity_w'])]:
        v = np.asarray(twist, dtype=float)
        require(v.shape == (6,) and np.isfinite(v).all() and
                np.linalg.norm(v[:3]) <= 1e-4 and np.linalg.norm(v[3:]) <= 1e-4,
                name+' no longer stationary at handoff')
    station = mobile.se2_pose(*mobile_profile.END_POSE)
    error = pc.pose_error(np.asarray(sample['body_poses']['agv']), station)
    require(error[0] <= .0005 and error[1] <= .001, 'Actual AGV left the immutable task station')
    require(plain(controller) == plain(initial_controller), 'Controller reanchored or identity changed')
    try:
        current_targets = freeze_targets(drive_targets)
    except (KeyError, TypeError, ValueError) as exc:
        raise HandoffError('Current native target capture is invalid: '+str(exc)) from exc
    require(current_targets == plain(frozen_targets), 'Authored/native targets changed')
    reconstruct_original_integrator(controller, joint_limits)
    scanner = pc.scanner_from_ee(np.asarray(sample['body_poses']['link_6']))
    local_goal = np.linalg.inv(np.asarray(sample['body_poses']['agv'])) @ goal
    snapshot = plain(dict(schema=SCHEMA, scope='FIXTURE_ONLY', request=request,
        sample=sample, source_receipt=source_receipt, owner_context=context,
        controller=controller, initial_controller=initial_controller, native_targets=frozen_targets,
        last_carrier_target=last_target, pending_target=None, parking=parking,
        scanner_from_actual_link6=scanner, fixed_world_goal=goal, goal_in_actual_agv=local_goal,
        actual_station_error=error, valid_only_at=list(sample['clock']),
        condition_version='fixed_task_station_121_samples_v1', actual_arm_enable=False,
        authority_binding='NOT_CREATED', camera_requests=0))
    if acceleration_diagnostics is not None:
        # DEVIATION is an observed model-budget fact, never an arm-enable or
        # readonly-export veto. Full events remain in the compact journal.
        snapshot['acceleration_diagnostics'] = plain(copy.deepcopy(acceleration_diagnostics))
    snapshot['snapshot_sha256'] = digest(snapshot)
    first_reference = FrozenPoseSegment(scanner, goal).reference(pc.DT)
    try:
        q_ik, dls = numpy_dls_actual(sample, first_reference, model)
        preview = dict(first_reference=plain(first_reference), dls=dls,
            first_reference_proposal=proposal_preview(sample, controller, q_ik, frozen_targets['position'], joint_limits),
            actual_q_reference_proposal=proposal_preview(sample, controller, np.asarray(sample['q']), frozen_targets['position'], joint_limits))
        accepted = preview['first_reference_proposal']['status'] == 'CPU_PROPOSAL_ACCEPTED'
        preview['status'] = 'ARM_CPU_PREVIEW_ACCEPTED' if accepted else 'ARM_PREVIEW_REJECTED'
    except (pc.PoseCheckError, np.linalg.LinAlgError, HandoffError) as exc:
        preview = dict(status='ARM_PREVIEW_REJECTED', type=type(exc).__name__, message=str(exc),
                       category=getattr(exc, 'category', None), details=plain(getattr(exc, 'details', {})))
    require(before == digest(dict(sample=sample, controller=controller, request=request, context=context)),
            'Pure preview changed its input state')
    return dict(status='READONLY_HANDOFF_EXPORTED', snapshot=snapshot, preview=preview,
                actual_arm_enable=False, camera_requests=0, host_transactions=0, setter_calls=0, commit_calls=0)


def validate_handoff_consumption(snapshot, *, sample, request, controller, source_receipt, context):
    """A token cannot survive a new boundary, actual state or ownership change."""
    body = {k:v for k,v in snapshot.items() if k != 'snapshot_sha256'}
    require(snapshot.get('snapshot_sha256') == digest(body), 'Handoff contents changed')
    for key, value in [('sample', sample), ('request', request), ('controller', controller),
                       ('source_receipt', source_receipt), ('owner_context', context)]:
        require(snapshot[key] == plain(value), 'Stale or cross-context handoff: '+key)
    require(snapshot['actual_arm_enable'] is False and snapshot['authority_binding'] == 'NOT_CREATED',
            'Readonly token cannot grant an execution or authority permission')
    return dict(status='SAME_BOUNDARY_READONLY_INPUT_ACCEPTED', actual_arm_enable=False)


ANALYSIS_SCHEMA = 'cr12_task_station_readonly_analysis_v1'


def _analysis_require(value, message):
    if not value:
        raise AnalysisSourceError(message)


def _analysis_source(sample, *, request, controller, initial_controller, drive_targets,
        frozen_targets, baseline_completed, last_target, pending_target, parking,
        source_receipt, context, acceleration_diagnostics):
    """Validate copied facts already acquired by the sole native owner.

    This is not a substitute for the runtime or raw reviewer's source checks.
    In particular, no source/observation receipt is created here.
    """
    import _cr12_parking_observation_contract as observation
    check = _analysis_require
    try:
        check(request['profile'] in (observation.PROFILE, 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', acceleration.ARM_PROFILE, acceleration.HOLD_PROFILE, acceleration.LIFECYCLE_PROFILE, acceleration.TWO_TASK_PROFILE),
              'Readonly analysis requires its explicit profile')
        goal = np.array(request['task']['world_goal'], dtype=np.float64, copy=True)
        check(goal_digest(goal) == GOAL_SHA256, 'Immutable Scanner world goal differs')
        check(isinstance(request['attempt_id'], str) and bool(request['attempt_id']), 'Missing fixture attempt')
        check(tuple(mobile_profile.END_POSE) == (0.3, 0., .053, math.pi/12), 'Authored station differs')
        check(request == _request_from_fixed_goal(goal, request['attempt_id'], request['profile']),
              'Request/profile/robot/task/authority fields differ')
        check(type(baseline_completed) is int and 2 <= baseline_completed <= 4, 'Invalid admission boundary')
        completed = baseline_completed + observation.END
        stamp = [completed, completed*H]
        check(sample['source'] == 'independent_native_getters' and sample['layout'] == 'carrier_floating',
              'Controlled floating actual source required')
        check(type(sample['clock'][0]) is int and sample['clock'][0] == completed and
              abs(sample['clock'][1]-stamp[1]) <= TIME_TOLERANCE_S, 'Analysis must use fixed row1023 actual')
        check(source_receipt_metrics(sample, source_receipt)['passed'], 'Required source receipt incomplete')
        # These are required by the original source, not new preview prerequisites.
        for key, shape in (('root_pose',(4,4)), ('q',(6,)), ('dq',(6,)), ('jacobian',(6,6)),
                ('com_local',(7,3)), ('root_com_velocity_w',(6,)), ('root_link_velocity_w',(6,)),
                ('body_com_velocity_w',(7,6)), ('body_link_velocity_w',(7,6))):
            value = np.asarray(sample[key], dtype=np.float64)
            check(value.shape == shape and np.isfinite(value).all(), 'Required finite source value invalid: '+key)
        pc._transform(sample['root_pose'])
        for name in pc.BODY_NAMES:
            pc._transform(sample['body_poses'][name])
        pc._transform(sample['carrier']['pose'])
        for key, shape in (('com_local_xyz_xyzw',(7,)), ('com_velocity_w',(6,)), ('link_velocity_w',(6,))):
            value = np.asarray(sample['carrier'][key], dtype=np.float64)
            check(value.shape == shape and np.isfinite(value).all(), 'Required carrier actual invalid: '+key)
        check(plain(sample['carrier']['clock']) == plain(sample['clock']), 'Carrier snapshot is stale')
        mapping = pc.resolve_mapping([p.rsplit('/',1)[-1] for p in sample['identity']['body_paths']],
            [p.rsplit('/',1)[-1] for p in sample['identity']['joint_paths']],
            sample['identity']['fixed_base'], layout='carrier_floating')
        check(sample['identity']['body_indices'] == mapping['body_ids'] and
              sample['identity']['joint_indices'] == mapping['joint_ids'], 'Current arm-column mapping differs')
        require_boundary_clock(context['clock'], sample['clock'])
        require_boundary_clock(context['owner']['clock'], sample['clock'])
        check(context['owner']['owner_token'] == source_receipt['owner_token'], 'Current owner differs')
        check(bool(context['identity']) and bool(context['view_identity']), 'Current Stage/view identity missing')
        check(drive_targets['context'] == plain(context) and
              plain(drive_targets['clock']) == plain(sample['clock']), 'Target snapshot is not at current owner/context')
        for kind in ('position', 'velocity'):
            evidence = drive_targets[kind]
            check(plain(evidence['before_clock']) == plain(evidence['after_clock']) == plain(sample['clock']) and
                  evidence['context_before'] == evidence['context_after'] == plain(context),
                  'Native '+kind+' target crossed boundary or identity')
        check(freeze_targets(drive_targets) == plain(frozen_targets), 'Native targets or their views changed')
        check(plain(controller) == plain(initial_controller), 'Original controller was changed/reanchored')
        check(isinstance(controller['object_id'], str) and bool(controller['object_id']) and
              type(controller['generation']) is int and controller['generation'] == 0, 'Actual-only controller identity/generation differs')
        initial = np.asarray(controller['initial_q'], dtype=np.float64)
        previous = np.asarray(controller['previous'], dtype=np.float64)
        trust = np.asarray(controller['trust_radians'], dtype=np.float64)
        check(initial.shape == previous.shape == trust.shape == (6,) and
              np.isfinite(initial).all() and np.isfinite(previous).all() and np.isfinite(trust).all() and
              np.array_equal(previous, initial.astype(np.float32).astype(np.float64)) and
              np.array_equal(trust, np.radians(pc.FORMAL_PROFILE.trust_degrees)),
              'Original controller anchor/previous/trust cannot be inherited exactly')
        final_clock = [baseline_completed+observation.START, (baseline_completed+observation.START)*H]
        check(pending_target is None and last_target['target_index'] == 902 and
              last_target['returned'] is True and last_target.get('exception') is None and
              last_target.get('consumed') is True and
              plain(last_target['expected_consumption_clock']) == final_clock and
              plain(last_target['consumed_clock']) == final_clock, 'Final target was not fully consumed before stop')
        check(parking['schema'] == observation.VERSION and parking['observed_complete'] is True and
              parking['observation_status'] == 'PARKING_OBSERVATION_COMPLETE' and
              parking['observed_count'] == parking['attempted_count'] == observation.COUNT and
              parking.get('first_hard_failure') is None, 'Complete fixed observation required')
        check(plain(parking['first_clock']) == final_clock and
              plain(parking['last_clock']) == plain(parking['last_observed_clock']) == plain(sample['clock']) and
              abs(parking['last_observed_clock'][1]-parking['first_clock'][1]-120*H) <= TIME_TOLERANCE_S,
              'Fixed observation window shifted or stale')
        qualified = parking['qualified_count']
        check(type(qualified) is int and 0 <= qualified <= observation.COUNT and
              parking['count'] == qualified and parking['all_samples_pass'] is (qualified == observation.COUNT) and
              parking['passed'] is parking['all_samples_pass'], 'Observation and original PARK counters disagree')
        check((parking['first_speed_failure'] is None) is parking['all_samples_pass'],
              'Original fixed PARK speed failure was cleared or fabricated')
        # Speed failures are retained. They do not participate in this gate.
        error = pc.pose_error(np.asarray(sample['body_poses']['agv']), mobile.se2_pose(*mobile_profile.END_POSE))
        check(error[0] <= .0005 and error[1] <= .001, 'Actual AGV left the immutable task station')
        disposition = source_receipt.get('acceleration') or {}
        interval = disposition.get('interval_ref') or {}
        check(disposition.get('profile') == request['profile'] and
              disposition.get('policy_version') == acceleration.VERSION and
              disposition.get('policy') == acceleration.RECORD_MODEL_BUDGET_EVENT and
              interval.get('event') == 'task_station_planar_acceleration_interval' and
              type(interval.get('journal_sequence')) is int and interval['journal_sequence'] > 0 and
              interval.get('row') == observation.END and interval.get('clock') == plain(sample['clock']),
              'Current source acceleration policy or durable interval identity differs')
        diagnostics = copy.deepcopy(acceleration_diagnostics)
        if diagnostics is None:
            diagnostics = dict(model_consistency='UNKNOWN', summary_status='NOT_AVAILABLE',
                current_interval_ref=copy.deepcopy(interval))
        elif isinstance(diagnostics, dict):
            # Optional summary omissions/UNKNOWN do not veto a valid analysis.
            # Contradictory known identities still cannot be attached as current.
            for key, value in (('profile', request['profile']), ('policy_version', acceleration.VERSION),
                               ('attempt_id', request['attempt_id'])):
                check(key not in diagnostics or diagnostics[key] == value, 'Diagnostic '+key+' belongs to another source')
            if diagnostics.get('last_interval_ref') is not None:
                check(diagnostics['last_interval_ref'] == interval, 'Diagnostic last interval is stale')
        else:
            diagnostics = dict(model_consistency='UNKNOWN', summary_status='UNAVAILABLE_FORMAT',
                supplied_summary=plain(diagnostics), current_interval_ref=copy.deepcopy(interval))
        return goal, error, mapping, diagnostics
    except AnalysisSourceError:
        raise
    except (KeyError, IndexError, TypeError, ValueError, pc.PoseCheckError) as exc:
        raise AnalysisSourceError('Required analysis source/context invalid: '+str(exc)) from exc


def export_readonly_analysis(sample, *, model, request, controller, initial_controller,
        drive_targets, frozen_targets, baseline_completed, last_target, pending_target,
        parking, source_receipt, context, joint_limits=None, acceleration_diagnostics=None):
    """New profile only: complete observation -> snapshot -> isolated CPU preview.

    Required source/context errors propagate. Preview-only omissions, numerical
    refusals and implementation errors retain the already copied snapshot and
    never grant control or alter observation/PARK qualification.
    """
    import _cr12_parking_observation_contract as observation
    inputs = dict(sample=sample,request=request,controller=controller,initial_controller=initial_controller,
        drive_targets=drive_targets,frozen_targets=frozen_targets,last_target=last_target,parking=parking,
        source_receipt=source_receipt,context=context,joint_limits=joint_limits,acceleration_diagnostics=acceleration_diagnostics)
    goal, error, mapping, diagnostics = _analysis_source(sample,request=request,controller=controller,
        initial_controller=initial_controller,drive_targets=drive_targets,frozen_targets=frozen_targets,
        baseline_completed=baseline_completed,last_target=last_target,pending_target=pending_target,
        parking=parking,source_receipt=source_receipt,context=context,acceleration_diagnostics=acceleration_diagnostics)
    before = digest(inputs)
    scanner = pc.scanner_from_ee(np.asarray(sample['body_poses']['link_6']))
    snapshot = plain(dict(schema=ANALYSIS_SCHEMA,scope='FIXTURE_ONLY',use='READONLY_ANALYSIS',
        control_authority='NONE',request=copy.deepcopy(request),sample=copy.deepcopy(sample),
        source_receipt=copy.deepcopy(source_receipt),owner_context=copy.deepcopy(context),
        controller=copy.deepcopy(controller),initial_controller=copy.deepcopy(initial_controller),
        native_targets=copy.deepcopy(frozen_targets),joint_limits=copy.deepcopy(joint_limits),
        last_carrier_target=copy.deepcopy(last_target),pending_target=None,
        parking=copy.deepcopy(parking),condition_version=observation.VERSION,
        observation_status=parking['observation_status'],scanner_from_actual_link6=scanner,
        fixed_world_goal=goal,goal_in_actual_agv=pc.in_root(np.asarray(sample['body_poses']['agv']),goal),
        actual_station_error=error,valid_only_at=list(sample['clock']),
        native_jacobian_mapping=mapping,raw_jacobian_reference_validation='see independent preview.dls.reference_point',
        acceleration_diagnostics=diagnostics,actual_arm_enable=False,authority_binding='NOT_CREATED',
        camera_requests=0,host_transactions=0))
    snapshot['snapshot_sha256'] = digest(snapshot)
    result = dict(status='READONLY_ANALYSIS_EXPORTED',snapshot_status='EXPORTED',snapshot=snapshot,
        preview=None,use='READONLY_ANALYSIS',control_authority='NONE',actual_arm_enable=False,
        camera_requests=0,host_transactions=0,setter_calls=0,commit_calls=0)
    missing = [name for name,value in (('model',model),('joint_limits',joint_limits)) if value is None]
    if missing:
        result['preview'] = dict(status='CPU_PREVIEW_MISSING_INPUT',missing_inputs=missing,
            actual_arm_enable=False,control_authority='NONE')
    else:
        preview = dict(status='CPU_PREVIEW_NOT_RUN',first_reference_proposal=None,
            actual_q_reference_proposal=None,reference_time_s=pc.DT,reference_segment_seconds=pc.REFERENCE_SECONDS,
            native_h_s=H,actual_arm_enable=False,control_authority='NONE',commit_capability='DISABLED')
        result['preview'] = preview
        try:
            first_reference = FrozenPoseSegment(scanner,goal).reference(pc.DT)
            q_ik,dls = numpy_dls_actual(sample,first_reference,model)
            preview.update(first_reference=plain(first_reference),dls=dls,
                first_reference_proposal=proposal_preview(sample,controller,q_ik,frozen_targets['position'],
                    joint_limits,analysis_only=True),
                actual_q_reference_proposal=proposal_preview(sample,controller,np.asarray(sample['q']),
                    frozen_targets['position'],joint_limits,analysis_only=True))
            preview['status'] = ('CPU_PREVIEW_ACCEPTED' if preview['first_reference_proposal']['status'] ==
                'CPU_PROPOSAL_ACCEPTED' else 'CPU_PREVIEW_REJECTED')
        except (pc.PoseCheckError, np.linalg.LinAlgError, HandoffError) as exc:
            preview.update(status='CPU_PREVIEW_REJECTED',error=dict(type=type(exc).__name__,message=str(exc),
                category=getattr(exc,'category',None),details=plain(getattr(exc,'details',{}))))
        except Exception as exc:
            # Only CPU preview is isolated; native/source/parking validation is
            # outside this block and cannot be promoted by this error result.
            preview.update(status='CPU_PREVIEW_ERROR',error=dict(type=type(exc).__name__,message=str(exc),
                category=getattr(exc,'category',None)))
    _analysis_require(before == digest(inputs), 'Readonly analysis mutated copied source/controller context')
    return result


def validate_analysis_consumption(snapshot, *, sample, request, controller, source_receipt, context):
    """Same-boundary data validation, explicitly not a transferable control token."""
    import _cr12_parking_observation_contract as observation
    _analysis_require(snapshot.get('schema') == ANALYSIS_SCHEMA and snapshot.get('condition_version') == observation.VERSION
        and snapshot.get('use') == 'READONLY_ANALYSIS' and snapshot.get('control_authority') == 'NONE'
        and request.get('profile') in (observation.PROFILE, 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1'),
        'Not an authority-free analysis snapshot')
    validate_handoff_consumption(snapshot,sample=sample,request=request,controller=controller,
        source_receipt=source_receipt,context=context)
    require_boundary_clock(context['clock'],sample['clock'])
    _analysis_require(snapshot['valid_only_at'] == plain(sample['clock']), 'Analysis snapshot is stale')
    return dict(status='SAME_BOUNDARY_READONLY_ANALYSIS_ACCEPTED',actual_arm_enable=False,
        control_authority='NONE',use='READONLY_ANALYSIS')

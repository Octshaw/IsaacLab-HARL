"""Pure contract for the authorized M1N1 station route and fixed parking window.

Only copied numeric state is consumed. Native provenance and the original
source guards remain the responsibility of the controlled owner and independent
raw reviewer. No dated design module or simulation interface is imported.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import numpy as np

from _cr12_identifiable_translation_contract import *
import _cr12_identifiable_translation_contract as legacy
import _cr12_mobile_base as mobile
import _cr12_mobile_base_profile as task_profile
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_parking_observation_contract as parking_observation

_array = legacy._array
_pose = legacy._pose
_xyzw = legacy._xyzw
_points = legacy._points
_result = legacy._result
_upper = legacy._upper
_same = legacy._same
_sample_clock = legacy._sample_clock

CANDIDATE = 'cr12_task_station_planar_motion_v1'
CASE = 'TASK_STATION_PLANAR_MOTION'
CASES = ACTIVE_CASES = frozenset((CASE,))
OUTPUT = ROOT / 'logs/scan_assignment/20261020_cr12_task_station_planar_motion'
PASS = 'LIMITED_TASK_STATION_PLANAR_AND_READONLY_HANDOFF_PASS'
DIAGNOSTIC_PASS = 'LIMITED_TASK_STATION_ACCELERATION_DIAGNOSTIC_EXECUTION_COMPLETE'
REREAD_PROFILE = 'cr12_root_body_twist_reread_diagnostic_v1'
SLEEP_PROFILE = 'cr12_root_link_sleep_state_diagnostic_v1'
SLEEP_OFF_PROFILE = 'cr12_task_station_sleep_off_intervention_v1'
ARM_PROFILE = 'cr12_task_station_arm_positioning_v1'
HOLD_CAMERA_PROFILE = 'cr12_task_station_hold_camera_v1'
LIFECYCLE_PROFILE = 'cr12_task_station_lifecycle_m1n1_v1'
PARTIAL = 'TASK_STATION_PLANAR_PREFIX_ONLY'
NOT_ESTABLISHED = 'TASK_STATION_PLANAR_NOT_ESTABLISHED'
N = 900
TAIL = 2
OBSERVE = 120
TARGET_COUNT = 903
MEASUREMENT_COUNT = 1023
PARK_COUNT = 121
INITIALIZATION_LIMIT = 4
SAMPLE_LIMIT = MAX_ACQUISITION = SOURCE_LIMIT = 1027
TOTAL_PHYSICS_LIMIT = MAX_PHYSICS = 1031
CENTRAL_ROWS = (450, 451, 452, 453)
CENTRAL_TARGETS = (449, 450, 451, 452)
ENDPOINT_ROWS = (901, 903, 1023)
PARK_ROWS = tuple(range(903, 1024))
NO_SUBMISSION_ROWS = tuple(range(904, 1024))
WORLD_GOAL_SHA256 = '086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b'
START_POSE = (0., 0., .053, 0.)
END_POSE = (.3, 0., .053, math.pi / 12.)
GOAL_Q_DEG = (0., .5, -.5, 0., .5, 0.)
LIMITS = dict(legacy.LIMITS, playing_updates=2400, playing_s=360,
    measurement_intervals=1023, total_physics=1031, target_calls=903,
    protocol_callbacks=1027, legacy_callbacks=1027, parking_samples=121,
    no_submission_intervals=120, source_acquisition=1027)
RESPONSE_LIMITS = dict(legacy.RESPONSE_LIMITS,
    central_projected_linear_mps=.03, central_world_z_angular_rps=.02,
    station_position_m=.0005, station_rotation_rad=.001,
    parking_linear_mps=1e-4, parking_angular_rps=1e-4)
# Dynamic task execution checks the AGV at its fixed station and mount.
# Historical PARK measurements and the kinematic Carrier retain RESPONSE_LIMITS.
OPERATIONAL_AGV_PARKING_LIMITS = dict(parking_linear_mps=5e-4, parking_angular_rps=5e-4)
# The old route's world-X witness and fixed AQ are not this route's budget.
RESPONSE_LIMITS.pop('central_fd_x_mps')
RESPONSE_LIMITS.pop('command_acceleration_mps2')
AQ = None
D = None


def require_case(case):
    if case != CASE:
        raise ValueError('Explicit task-station planar profile required')
    return case


def limits(case=CASE):
    require_case(case)
    return dict(LIMITS)


def task_definition(model):
    """Read the original deterministic task; never construct a goal from actual EE."""
    if (tuple(task_profile.START_POSE) != START_POSE
            or tuple(task_profile.END_POSE) != END_POSE
            or tuple(task_profile.GOAL_Q_DEG) != GOAL_Q_DEG):
        raise ValueError('Approved M1N1 task configuration changed')
    task = mobile.MobileBasePlan(model)
    goal = np.asarray(task.world_goal, dtype='<f8')
    data = goal.tobytes(order='C')
    if task.world_goal_sha256 != WORLD_GOAL_SHA256 or hashlib.sha256(data).hexdigest() != WORLD_GOAL_SHA256:
        raise ValueError('Original Scanner world goal differs from the accepted complete matrix')
    return dict(schema='cr12_task_station_definition_v1', source_profile=task_profile.PROFILE_NAME,
        scope='FIXTURE_ONLY', robot_id=0, task_id=0, world_frame='world', base_frame='agv',
        station_pose=mobile.se2_pose(*END_POSE).tolist(), station_se2=list(END_POSE),
        goal_q_source_deg=list(GOAL_Q_DEG), world_goal=goal.tolist(),
        world_goal_sha256=WORLD_GOAL_SHA256, world_goal_bytes_hex=data.hex(),
        world_goal_encoding='little-endian float64 row-major 4x4 T_WS',
        world_goal_quaternion_convention='WXYZ', authority_transaction=False)


def readiness_contract():
    return dict(schema='cr12_task_station_fixed_parking_v1',
        linear_norm_limit_mps=1e-4, angular_norm_limit_rps=1e-4,
        fresh_readiness_observational_only=True, drives_motion_admission=False,
        parking_rows=[903, 1023], samples=121, span_s=120*H, sliding_window=False,
        points=['root link origin', 'carrier link origin'],
        qualification_scope='UNCHANGED_AUTHORED_TARGETS only; actual arm enable remains BLOCKED')


def _profile(profile):
    if profile not in (CANDIDATE, ARM_PROFILE, HOLD_CAMERA_PROFILE, *acceleration.PROFILES):
        raise ValueError('Unknown task-station execution profile')
    return profile


def acceleration_contract(profile=acceleration.PROFILE):
    if profile not in acceleration.PROFILES: raise ValueError('Unknown acceleration diagnostic profile')
    return dict(acceleration.policy_manifest(profile=profile), schema=acceleration.VERSION, profile=profile,
        fresh_admission=acceleration.STOP_ON_MODEL_BUDGET,
        post_admission=acceleration.RECORD_MODEL_BUDGET_EVENT,
        measurement_rows=[1, 5544 if profile == acceleration.TWO_TASK_PROFILE else 2832 if profile == LIFECYCLE_PROFILE else 2824 if profile == HOLD_CAMERA_PROFILE else 1983 if profile == ARM_PROFILE else MEASUREMENT_COUNT], object='root',
        reference_point='world link origin', raw_event='task_station_planar_acceleration_interval',
        comparisons='original base acceleration plus native allowance expressions',
        fd_role='fixed independent engineering consistency gate',
        continuous_actual_acceleration_bound='NOT_ESTABLISHED',
        deviation_changes_execution_qualification=False, actual_arm_enable=False)


def root_body_reread_contract():
    from _cr12_root_body_twist_reread import SCHEMA
    return dict(schema=SCHEMA, profile=REREAD_PROFILE, trigger_rows=[903,1023],
        trigger='first exact numerical difference of original copied root and mapped AGV COM six-vectors',
        signed_zero_equal=True, original_root_body_max_abs=1e-4,
        original_guard_and_sample_unchanged=True, extra_getters=['get_link_velocities','get_root_velocities'],
        maximum_extra_getters=2, maximum_transactions=1, extra_physics=0, extra_update=0,
        extra_control_writes=0, original_before_extra_durable=True,
        invalid_returns_preserved_before_validation=True, canonical_source='NOT_SELECTED',
        backend_update_generation='UNKNOWN', stop='first diagnostic endpoint or independent original failure',
        no_trigger='NOT_REPRODUCED_IN_THIS_RUN at original row1023; no extended window')


def root_link_sleep_state_contract():
    return dict(schema='cr12_root_link_sleep_state_v1', profile=SLEEP_PROFILE,
        trigger_rows=[903,1023], trigger='first exact numerical difference of original copied root and mapped AGV COM six-vectors',
        signed_zero_equal=True, original_root_body_max_abs=1e-4,
        query='IPhysxSimulation.is_sleeping(stage_id, encoded_body_path)',
        object_binding='current runtime Stage ID and info.body_paths.agv encoded by PhysicsSchemaTools.sdfPathToInt',
        maximum_queries=1, maximum_extra_getters=0, extra_physics=0, extra_update=0,
        extra_control_writes=0, original_before_query_durable=True,
        original_guard_and_sample_unchanged=True, optional_unknown_preserves_original_guard=True,
        canonical_source='NOT_SELECTED', sleep_causality='NOT_ESTABLISHED', actual_arm_enable=False,
        stop='first diagnostic endpoint or independent original failure',
        no_trigger='NOT_REPRODUCED_IN_THIS_RUN at original row1023; no extended window')


def sleep_off_intervention_contract():
    return dict(schema='cr12_sleep_off_intervention_v1', profile=SLEEP_OFF_PROFILE,
        override=dict(api='PhysxArticulationAPI', property='physxArticulation:sleepThreshold',
            prim='/World/CR12/agv', value=0.0, layer='fresh Stage session layer',
            timing='after mounted scene construction before first PLAY/native creation',
            maximum_writes=1, restore_edit_target=True, asset_save=False),
        fixed_query_rows=[919,1023], maximum_queries=3,
        additional_query='first original root/body max_abs > 1e-4 in parking domain at another boundary',
        before_row919='no routine queries; original hard-failure-associated query only',
        query='IPhysxSimulation.is_sleeping(stage_id, encoded_body_path)',
        maximum_extra_getters=0, extra_update=0, extra_physics=0, extra_control_writes=0,
        original_before_query_durable=True, original_guard_and_sample_unchanged=True,
        optional_unknown_preserves_original_guard=True, query_result_is_business_gate=False,
        exact_inequality_is_stop=False, stop='original hard failure or fixed row1023 endpoint',
        original_root_body_max_abs=1e-4, canonical_source='NOT_SELECTED',
        historical_comparison='finite historical control; observation schedule differs; not randomized',
        native_parameter_readback='NOT_OBTAINED', actual_arm_enable=False)


def arm_positioning_contract():
    return dict(schema='cr12_arm_positioning_v1', profile=ARM_PROFILE,
        prefix_measurement_rows=1023, transfer='fresh c0=b+1023 before terminal seal; one active instance',
        inherited_controller=['initial_q','previous','trust_radians','generation','limits','dt','profile'],
        maximum_commands=960, maximum_feedback=960, command_boundary='c0+n-1', feedback_boundary='c0+n',
        reference_seconds=4., maximum_seconds=8., control_dt_s=1/120, native_dt_s=H,
        world_goal_sha256=WORLD_GOAL_SHA256, setters=['set_dof_position_targets','set_dof_velocity_targets'],
        setter_order='position then velocity; normal return None; no atomicity assumption',
        command_dtype='float32', command_shape=[1,6], indices_dtype='uint32', indices=[0],
        commit='same-boundary exact dual readback and durable prerequisites; one original commit',
        failure='no retries/rollback; preserve partial writes, commit state and pending feedback',
        fixed_park_is_arm_prerequisite=False, transport_containment='ACTIVE_DIAGNOSTIC',
        passive_drift='ACTIVE_DIAGNOSTIC using original row903 reference',
        station_limits=dict(position_m=.0005,rotation_rad=.001),
        active_rows=[1024,1983], positioning='original PoseMonitor 2mm/0.25deg/dq0.01; 121 samples/1s by n960',
        actual_arm_enable='ARM_POSITIONING_ONLY',camera_requests=0,host_transactions=0,
        scanning='NOT_RUN',learning='NOT_RUN',stop_confirmation='STOP_UNCONFIRMED without independent proof')


def motion_contract(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import motion_contract as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import motion_contract as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import motion_contract as selected
        return selected()
    _profile(profile)
    value = legacy.motion_contract()
    value.pop('distance_m', None)
    value.update(schema=CANDIDATE, movement_intervals=N, target_calls=TARGET_COUNT,
        measurement_intervals=MEASUREMENT_COUNT, no_submission_intervals=OBSERVE,
        central_rows=list(CENTRAL_ROWS), response_limits=dict(RESPONSE_LIMITS),
        task_station_se2=list(END_POSE), task_world_goal_sha256=WORLD_GOAL_SHA256,
        curve='fixed quintic phase; world-Z left multiplication about moving AGV origin',
        carrier_mapping='T_WC_ref=T_WA_ref@inverse(fresh_M0)',
        parking_qualification='fixed 121 samples, independently fallible',
        navigation='limited original M1N1 task station only', actual_arm_enable=False,
        camera_requests=0, host_transactions=0, runtime_q_ref_freezes=0)
    if profile in acceleration.PROFILES:
        value.update(schema=profile, acceleration_diagnostics=acceleration_contract(profile))
    if profile in (parking_observation.PROFILE,REREAD_PROFILE,SLEEP_PROFILE,SLEEP_OFF_PROFILE,ARM_PROFILE):
        value['parking_observation'] = parking_observation.manifest()
    if profile == REREAD_PROFILE:
        value['root_body_twist_reread'] = root_body_reread_contract()
    if profile == SLEEP_PROFILE:
        value['root_link_sleep_state'] = root_link_sleep_state_contract()
    if profile == SLEEP_OFF_PROFILE:
        value['sleep_off_intervention'] = sleep_off_intervention_contract()
    if profile == ARM_PROFILE:
        value.update(measurement_intervals=1983,actual_arm_enable='ARM_POSITIONING_ONLY',
            arm_policy='PASSIVE_AUTHORED_PREFIX_THEN_LAST_COMMITTED_COMMAND',
            controller_commits=960,joint_target_calls=1920,
            only_setter='carrier prefix; two scoped joint target setters only after one-way transfer',
            arm_positioning=arm_positioning_contract(),sleep_off_intervention=dict(
                sleep_off_intervention_contract(),profile=ARM_PROFILE,stop='prefix c0 then approved bounded arm phase'))
    return value


def backend_contract(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import backend_contract as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import backend_contract as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import backend_contract as selected
        return selected()
    value=dict(legacy.backend_contract(), target_getter_count_each='one per acquired legal sample, maximum 1027',
        runtime_target_writes=903, sample_limit=1027)
    if profile == ARM_PROFILE:
        value.update(sample_limit=1987,joint_target_writes=1920,joint_target_setters_each=960,
            target_getter_count_each='one per source plus one per command postwrite, maximum 2947',
            articulation_joint_targets='readonly authored prefix; after one-way transfer two approved target setters and exact readbacks',
            joint_write_scope='new profile only; after one-way transfer; two named private methods')
    return value


def sealing_contract(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import sealing_contract as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import sealing_contract as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import sealing_contract as selected
        return selected()
    value=dict(legacy.sealing_contract(), sample_limit=1027,
        motion_qualification='separate motion, witness, station, parking and readonly handoff stages',
        static_evidence='task and request, source/mapping, fresh B0/A0/M0 and 903 targets saved once')
    if profile == ARM_PROFILE:value.update(sample_limit=1987,
        motion_qualification='prefix, fixed PARK, arm admission/transactions/feedback/positioning and resources separate')
    return value


def execution_conditions(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import execution_conditions as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import execution_conditions as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import execution_conditions as selected
        return selected()
    value=dict(legacy.execution_conditions(), sample_limit=1027,
        qualification_scope='fixed M1N1 station; fixed parking; conditional readonly handoff; no arm/Camera/Host')
    if profile == ARM_PROFILE:value.update(sample_limit=1987,
        arm_policy='PASSIVE_AUTHORED_PREFIX_THEN_LAST_COMMITTED_COMMAND',
        qualification_scope='fixed M1N1 prefix and same-App finite arm positioning only; no Camera/Host/learning')
    return value


def comparison_contract(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import comparison_contract as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import comparison_contract as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import comparison_contract as selected
        return selected()
    value=legacy.comparison_contract()
    if profile == ARM_PROFILE:value.update(after_first_native_match=
        'prefix freezes original targets; active source matches last committed command; postwrite exact current targets')
    return value


def protocol_manifest(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import protocol_manifest as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import protocol_manifest as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import protocol_manifest as selected
        return selected()
    _profile(profile)
    value = dict(schema=profile, case=CASE, native_dt_s=H, time_tolerance_s=TIME_TOLERANCE_S,
        initialization_completed_limit=4, measurement_interval_limit=1023, target_limit=903,
        drain_completed_limit=4, total_physics_limit=1031, callback_limit=1027,
        required_observed_phase='OUTSIDE_STEP', sequential_contract=observation_contract(),
        readiness=readiness_contract(), motion=motion_contract(profile), sealing=sealing_contract(profile),
        comparison=comparison_contract(profile), source_checks=sorted(REQUIRED_SOURCE_CHECKS),
        baseline='fresh completed b=2..4; relative row j is absolute completed b+j',
        central_target_indices=list(CENTRAL_TARGETS), central_rows=list(CENTRAL_ROWS),
        endpoint_rows=list(ENDPOINT_ROWS), protocol_endpoint_row=903,
        no_submission_rows=list(NO_SUBMISSION_ROWS), parking_rows=[903, 1023],
        parking_samples=121, parking_span_s=120*H,
        phases=['fresh source pair and same-boundary P0', '903 next-boundary consumptions',
            'row903 motion verdict before parking sample1', '120 true no-submission intervals',
            'conditional same-boundary readonly export and CPU preview', 'compact seal and bounded closeout'],
        full_mechanism_qualification=False, actual_arm_enable=False)
    if profile in acceleration.PROFILES:
        value['acceleration_diagnostics'] = acceleration_contract(profile)
    if profile in (parking_observation.PROFILE,REREAD_PROFILE,SLEEP_PROFILE,SLEEP_OFF_PROFILE,ARM_PROFILE):
        value['parking_observation'] = parking_observation.manifest()
    if profile == REREAD_PROFILE:
        value['root_body_twist_reread'] = root_body_reread_contract()
    if profile == SLEEP_PROFILE:
        value['root_link_sleep_state'] = root_link_sleep_state_contract()
    if profile == SLEEP_OFF_PROFILE:
        value['sleep_off_intervention'] = sleep_off_intervention_contract()
    if profile == ARM_PROFILE:
        value.update(measurement_interval_limit=1983,total_physics_limit=1991,callback_limit=1987,
            actual_arm_enable='ARM_POSITIONING_ONLY',arm_positioning=arm_positioning_contract(),
            sleep_off_intervention=motion_contract(profile)['sleep_off_intervention'])
        value['phases'][-1:]=['same-boundary one-way controller transfer',
            'up to 960 ordered command/readback/commit/next-boundary actual intervals','compact seal and bounded closeout']
    return value


def profile_manifest(profile=CANDIDATE):
    if profile == acceleration.TWO_TASK_PROFILE:
        from _cr12_two_task_continuation_profile import profile_manifest as selected
        return selected()
    if profile == LIFECYCLE_PROFILE:
        from _cr12_lifecycle_reconnection_profile import profile_manifest as selected
        return selected()
    if profile == HOLD_CAMERA_PROFILE:
        from _cr12_hold_camera_profile import profile_manifest as selected
        return selected()
    _profile(profile)
    value = legacy.profile_manifest()
    value.update(schema=profile, case=CASE, source_case_id=CASE, backend=backend_contract(profile),
        protocol=protocol_manifest(profile), readiness=readiness_contract(), motion=motion_contract(profile),
        sealing=sealing_contract(profile), comparison=comparison_contract(profile), strongest_pass=PASS,
        runtime_target_writes=903, joint_target_writes=0,
        historical_prerequisite='accepted task-motion design including first-boundary and stop-response supplements',
        motion_qualification='current original M1N1 station only; stage outcomes remain independent',
        parking_qualification='conditional fixed121 window under unchanged authored arm targets',
        task_scope='FIXTURE_ONLY; no claim, receipt, authority, Host, arm enable or Camera',
        q_ref_policy='never freeze runtime q_ref; original actual-only controller stays generation zero')
    if profile in acceleration.PROFILES:
        value['acceleration_diagnostics'] = acceleration_contract(profile)
        value['strongest_pass'] = DIAGNOSTIC_PASS
    if profile in (parking_observation.PROFILE,REREAD_PROFILE,SLEEP_PROFILE,SLEEP_OFF_PROFILE,ARM_PROFILE):
        value['parking_observation'] = parking_observation.manifest()
        value['strongest_pass'] = parking_observation.PASS
    if profile == REREAD_PROFILE:
        value['root_body_twist_reread'] = root_body_reread_contract()
        value['strongest_pass'] = 'ROOT_BODY_TWIST_DIAGNOSTIC_ENDPOINT'
    if profile == SLEEP_PROFILE:
        value['root_link_sleep_state'] = root_link_sleep_state_contract()
        value['strongest_pass'] = 'ROOT_LINK_SLEEP_STATE_DIAGNOSTIC_ENDPOINT'
    if profile == SLEEP_OFF_PROFILE:
        value['sleep_off_intervention'] = sleep_off_intervention_contract()
        value['strongest_pass'] = 'LIMITED_SLEEP_OFF_OBSERVATION_COMPLETE'
    if profile == ARM_PROFILE:
        value.update(arm_positioning=arm_positioning_contract(),
            sleep_off_intervention=motion_contract(profile)['sleep_off_intervention'],
            strongest_pass='LIMITED_ARM_POSITIONING_COMPLETE',joint_target_writes=1920,
            arm_policy='PASSIVE_AUTHORED_PREFIX_THEN_LAST_COMMITTED_COMMAND',
            historical_prerequisite='accepted sleep-off physical prefix and approved arm takeover implementation task',
            task_scope='FIXTURE_ONLY bounded arm POSITIONING; no Camera/Host/claim/learning',
            q_ref_policy='no q_ref freeze; original initial anchor retained; generation follows actual successful commits')
    return value


def contract_sha256(profile=CANDIDATE):
    return hashlib.sha256(json.dumps(profile_manifest(profile), sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def row_contract(baseline_completed, row):
    if type(baseline_completed) is not int or not 2 <= baseline_completed <= 4:
        raise ValueError('Fresh baseline must be initialization boundary 2..4')
    if type(row) is not int or not 0 <= row <= MEASUREMENT_COUNT:
        raise ValueError('Relative row outside 0..1023')
    return dict(row=row, absolute_completed=baseline_completed+row,
        phase='BASELINE' if row == 0 else 'TARGET_CONSUMPTION' if row <= TARGET_COUNT else 'NO_SUBMISSION',
        consumed_target_index=row-1 if 1 <= row <= TARGET_COUNT else None,
        submit_target_index=0 if row == 0 else row if row < TARGET_COUNT else None,
        central_velocity_witness=row in CENTRAL_ROWS,
        parking_index=row-TARGET_COUNT+1 if row in PARK_ROWS else None,
        last_possible_completed_with_four_drain=baseline_completed+MEASUREMENT_COUNT+4)


def completion_counts(*, attempted, returned, consumed, measurements, no_submission, parking_samples=None):
    failures = []
    expected = dict(attempted=903, returned=903, consumed=903, measurements=1023, no_submission=120)
    actual = dict(attempted=attempted, returned=returned, consumed=consumed,
        measurements=measurements, no_submission=no_submission)
    if parking_samples is not None:
        expected['parking_samples'] = 121
        actual['parking_samples'] = parking_samples
    for key, limit in expected.items():
        if type(actual[key]) is not int or actual[key] != limit:
            failures.append(dict(gate='complete_'+key, value=actual[key], limit=limit))
    return _result(failures, scope='counts only, independent numeric/source/stage and resource verdicts required')


def _packet(pose):
    position, quaternion = pc.pose_to_wxyz(pose)
    return np.r_[position, quaternion[[1, 2, 3, 0]]]


def _series(poses):
    velocity = np.zeros((len(poses), 6))
    velocity[1:] = [native.interval_twist(a, b, H) for a, b in zip(poses, poses[1:])]
    acceleration = np.zeros_like(velocity)
    acceleration[1:] = np.diff(velocity, axis=0)/H
    return dict(velocity=velocity, acceleration=acceleration,
        linear_speed=float(np.linalg.norm(velocity[:, :3], axis=1).max()),
        angular_speed=float(np.linalg.norm(velocity[:, 3:], axis=1).max()),
        linear_acceleration=float(np.linalg.norm(acceleration[:, :3], axis=1).max()),
        angular_acceleration=float(np.linalg.norm(acceleration[:, 3:], axis=1).max()))


def station_metrics(actual_agv, station=None, *, profile=None, scenario=None, robot_id=None, task_id=None):
    failures = []; metrics = {}
    from _cr12_shared_task_scenario import PROFILES as SHARED_PROFILES,require_scenario
    if profile in SHARED_PROFILES:
        scenario=require_scenario(scenario,profile=profile)
        expected=scenario.station(robot_id,task_id)
        if station is None or tuple(station)!=expected: raise ValueError('Shared pair station differs')
    elif scenario is not None: raise ValueError('Shared scenario requires its explicit profile')
    elif station is None: station=END_POSE
    else:
        from _cr12_two_task_fixture import station as fixed_station
        legal=(tuple(END_POSE),fixed_station(1))
        if profile==acceleration.MULTI_ROBOT_PROFILE:
            from _cr12_multi_robot_fixture import station as team_station
            legal=tuple(team_station(t) for t in range(4))
        if tuple(station) not in legal:
            raise ValueError('Unknown fixed task station')
    pe, ae = pc.pose_error(_pose(actual_agv), mobile.se2_pose(*station))
    _upper(failures, metrics, 'actual_agv_fixed_station_position_m', pe, .0005)
    _upper(failures, metrics, 'actual_agv_fixed_station_rotation_rad', ae, .001)
    return _result(failures, metrics=metrics, position_error_m=pe, rotation_error_rad=ae)


def transport_leg_intervals(distance, turn, planning_v_max, work):
    """Number of quintic motion intervals for one stopped-to-stopped leg."""
    if work is None:
        return max(900, math.ceil(max(900*H, 1.875*distance/planning_v_max, 1.875*abs(turn)/.15)/H))
    from _cr12_bounded_motion import duration
    linear = duration(distance, min(planning_v_max, work['carrier_reference_m_s']), work['carrier_acceleration_m_s2'])
    angular = duration(abs(turn), work['yaw_reference_rad_s'], work['yaw_acceleration_rad_s2'])
    return max(1, math.ceil(max(linear, angular)/H))


def compile_trajectory(B0_xyzw, A0_pose=None, *, task_id=0, profile=None, robot_id=None, first_route=None, scenario=None, planning_policy=None, peer_footprints=None):
    """Compile fresh input once. Original source/mount checks precede admission."""
    if A0_pose is None and isinstance(B0_xyzw, dict):
        sample = B0_xyzw
        B0_xyzw, A0_pose = sample['carrier']['pose_xyzw'], sample['body_poses']['agv']
    B0 = _array(B0_xyzw, (7,), 'fresh native carrier XYZW')
    if not np.array_equal(B0, B0.astype(np.float32).astype(float)):
        raise ValueError('Fresh carrier packet must retain exact native float32 values')
    if abs(float(np.linalg.norm(B0[3:]))-1.) > 1e-6:
        raise ValueError('Native carrier quaternion is not unit within float32 representation')
    C0 = _xyzw(B0); A0 = _pose(A0_pose); M0 = pc.inverse_pose(C0)@A0
    from _cr12_shared_task_scenario import PROFILES as SHARED_PROFILES,require_scenario
    from _cr12_planning_speed_margin_policy import PROFILES as MARGIN_PROFILES,require_policy
    shared=profile in SHARED_PROFILES
    if shared: scenario=require_scenario(scenario,profile=profile)
    elif scenario is not None: raise ValueError('Shared scenario requires its explicit profile')
    if profile in MARGIN_PROFILES:
        planning_policy=require_policy(planning_policy,profile)
        if planning_policy.identity()!=scenario.planning_policy.identity():
            raise ValueError('Compiler and scenario planning policies differ')
    elif planning_policy is not None:
        raise ValueError('Planning speed margin requires its explicit v2 execution profile')
    multi=profile==acceleration.MULTI_ROBOT_PROFILE or shared
    n=N;target_count=TARGET_COUNT;coordinate_domain=1.;central_targets=CENTRAL_TARGETS
    continuation=profile==acceleration.TWO_TASK_PROFILE and task_id==1
    if shared:
        scenario.require_pair(robot_id,task_id)
        if type(first_route) is not bool: raise ValueError('Explicit shared first-route flag required')
        starts=[scenario.initial_station(robot_id)] if first_route else [scenario.station(robot_id,t)
            for t in scenario.legal_tasks(robot_id)
            if t!=task_id or scenario.allow_station_translation_without_yaw]
        errors=[pc.pose_error(A0,mobile.se2_pose(*value)) for value in starts]
        if not any(pe<=.0005 and ae<=.001 for pe,ae in errors):
            raise ValueError('Shared actual start is outside legal pair station tolerance')
        start_station=starts[min(range(len(starts)),key=lambda i:sum(errors[i]))]
        end_station=scenario.station(robot_id,task_id);observe=OBSERVE if first_route else 0
        continuation=not first_route;coordinate_domain=scenario.coordinate_domain_m
    elif multi:
        from _cr12_multi_robot_fixture import station,initial_station
        if type(robot_id) is not int or robot_id not in (0,1) or task_id not in (2*robot_id,2*robot_id+1) or type(first_route) is not bool:
            raise ValueError('M2 route requires its explicit robot, legal fixed task and first-route flag')
        starts=[initial_station(robot_id)] if first_route else [station(2*robot_id),station(2*robot_id+1)]
        errors=[pc.pose_error(A0,mobile.se2_pose(*value)) for value in starts]
        if not any(pe<=.0005 and ae<=.001 for pe,ae in errors):
            raise ValueError('M2 actual start is outside this robot legal station tolerance')
        start_station=starts[min(range(len(starts)),key=lambda i:sum(errors[i]))]
        end_station=station(task_id);observe=OBSERVE if first_route else 0
        continuation=not first_route;coordinate_domain=4.
    elif continuation:
        from _cr12_two_task_fixture import station
        start_station,end_station,observe=station(0),station(1),0
    else:
        if task_id!=0 or profile not in (None,acceleration.TWO_TASK_PROFILE):
            raise ValueError('Only the original route or explicit second fixed route is supported')
        start_station,end_station,observe=START_POSE,END_POSE,OBSERVE
    pe, ae = pc.pose_error(A0, mobile.se2_pose(*start_station))
    if pe > .0005 or ae > .001:
        raise ValueError('Fresh actual AGV is outside original START_POSE tolerance')
    delta = np.array([end_station[0], end_station[1], A0[2, 3]])-A0[:3, 3]
    distance = float(np.linalg.norm(delta))
    dyaw = (end_station[3]-math.atan2(A0[1, 0], A0[0, 0])+math.pi) % (2*math.pi)-math.pi
    general_station=bool(shared and scenario.allow_station_translation_without_yaw)
    if not general_station and (distance <= 0 or (not multi and abs(dyaw-math.pi/12) > .001) or (multi and abs(dyaw)<=1e-12)):
        raise ValueError('Fresh route is outside approved task direction/yaw domain')
    route_record=None
    legs=[(A0[:3,3].copy(),0.,delta,dyaw)]
    chord_length=distance
    if getattr(scenario,'route_planner',None):
        from _cr12_point_to_point import RouteUnavailable,select
        if peer_footprints is None:
            raise ValueError('Point-to-point transport requires current peer footprints')
        start=[*A0[:3,3],math.atan2(A0[1,0],A0[0,0])]
        route_record=select(start,end_station,scenario._document['workpiece']['expected_world_bounds'],
                            peer_footprints,scenario.route_planner,coordinate_domain)
        if not route_record['waypoints']:
            raise RouteUnavailable(route_record)
        if route_record['selection']=='detour':
            legs=[]
            angle=0.
            for source,target in zip(route_record['waypoints'],route_record['waypoints'][1:]):
                turn=(target[3]-source[3]+math.pi)%(2*math.pi)-math.pi
                offset=np.array([target[0]-source[0],target[1]-source[1],0.])
                legs.append((np.array([*source[:2],A0[2,3]]),angle,offset,turn))
                angle+=turn
            distance=route_record['length_m']
    if multi:
        planning_v_max=.1 if planning_policy is None else planning_policy.planning_v_max
        if planning_policy is not None:
            policy_domain=planning_policy.validate_domain(lever_m=float(np.linalg.norm(M0[:3,3])),
                h_native=H,coordinate_domain_m=coordinate_domain)
        from _cr12_speed_integration import work_for
        work=work_for(scenario,robot_id)
        intervals=[transport_leg_intervals(float(np.linalg.norm(offset)), turn, planning_v_max, work)
                   for _,_,offset,turn in legs]
        n=sum(intervals)
        target_count=n+3;central_targets=tuple(n//2+i for i in (-1,0,1,2))
        route_cap=(scenario.first_route_cap if first_route else scenario.continuation_route_cap) if shared else (1042 if first_route else 903)
        if target_count>route_cap:
            raise ValueError('Compiled M2 route exceeds its approved first/continuation target budget')
    A = []; C = []
    intervals=intervals if multi else [n]
    for leg,(origin,angle,offset,turn) in enumerate(legs):
        steps=intervals[leg]
        for index in range(0 if leg==0 else 1,steps+1):
            u=index/steps
            s=10*u**3-15*u**4+6*u**5
            pose=A0.copy()
            pose[:3,3]=origin+s*offset
            pose[:3,:3]=pc.rotation_axis_angle([0,0,1],angle+s*turn)@A0[:3,:3]
            A.append(pose); C.append(pose@pc.inverse_pose(M0))
    A.extend([A[-1]]*2); C.extend([C[-1]]*2)
    targets = np.asarray([_packet(pose) for pose in C], dtype=np.float32)
    targets[0] = B0
    for index in range(1, target_count):
        if targets[index-1, 3:]@targets[index, 3:] < 0:
            targets[index, 3:] *= -1
    if not np.isfinite(targets).all() or np.max(np.abs(targets[:, :3])) >= coordinate_domain:
        raise ValueError('All target XYZ must be strictly inside the explicit coordinate quantization domain')
    actual_C = [_xyzw(packet) for packet in targets]
    actual_A = [pose@M0 for pose in actual_C]
    station_kwargs=dict(profile=profile,scenario=scenario,robot_id=robot_id,task_id=task_id)
    if not station_metrics(actual_A[-1],end_station,**station_kwargs)['passed']:
        raise ValueError('Preserved actual Z/roll/pitch cannot satisfy the fixed final station')
    c = _series(actual_C+[actual_C[-1]]*observe)
    a = _series(actual_A+[actual_A[-1]]*observe)
    ci = _series(C+[C[-1]]*observe); ai = _series(A+[A[-1]]*observe)
    ep = math.sqrt(3)*2**-24*coordinate_domain; eq = 2*2**-24
    etheta = 4*math.asin(eq/(1-eq)); lever = float(np.linalg.norm(M0[:3, 3]))
    ep_agv = ep+2*lever*math.sin(etheta/2)
    aq = max(ci['linear_acceleration'], ai['linear_acceleration'])+4*ep_agv/H**2
    wq = max(ci['angular_acceleration'], ai['angular_acceleration'])+4*1.001*etheta/H**2
    if max(ci['angular_speed'], c['angular_speed'])*H+2*etheta >= .1:
        raise ValueError('SO(3) relative rotation exceeds the approved Log domain')
    direct = work if getattr(scenario, 'carrier_profile_bytes', None) else {}
    linear_command_limit = direct.get('input_linear_speed_m_s', work['carrier_reference_m_s'] if multi and work else .1)
    decoded = max(c['linear_acceleration'], a['linear_acceleration'])
    nominal = max(ci['linear_acceleration'], ai['linear_acceleration'])
    global_bound = aq
    if direct:
        aq = max(nominal, decoded)
        # Immutable backing also prevents setflags(write=True) after admission.
        targets = np.frombuffer(targets.tobytes(), dtype=np.float32).reshape(targets.shape)
    speed_sources = (c, a, ci, ai) if direct else (c, a)
    if (max(v['linear_speed'] for v in speed_sources) > linear_command_limit
            or max(v['angular_speed'] for v in speed_sources) > direct.get('input_yaw_speed_rad_s', .15)
            or not decoded <= global_bound or not 0 <= aq <= direct.get('input_linear_acceleration_m_s2', .1)
            or not max(c['angular_acceleration'], a['angular_acceleration']) <= wq <= direct.get('input_angular_acceleration_rad_s2', .3)):
        raise ValueError('Fresh float32 command exceeds original input speed/acceleration budget' if not direct
                         else 'Fresh float32 command exceeds direct profile input budget')
    if (not np.array_equal(targets[0], B0.astype(np.float32))
            or not np.array_equal(targets[n], targets[n+1]) or not np.array_equal(targets[n+1], targets[n+2])
            or np.any(c['velocity'][n+2:]) or np.any(c['acceleration'][n+2:])):
        raise ValueError('Identity, exact final repeats or true-stop transition changed')
    direction = delta/chord_length if chord_length>0 else np.zeros(3)
    witness = {}
    for name, series in (('carrier', c), ('agv', a)):
        linear = min(float(series['velocity'][i, :3]@direction) for i in central_targets)
        angular = min(float(series['velocity'][i, 5])*(1 if dyaw>0 else -1) for i in central_targets)
        lm = linear-2*native.THRESHOLDS['native_pose_resolution_m']/H-.03
        am = angular-2*native.THRESHOLDS['native_rotation_resolution_rad']/H-.02
        if min(lm, am) <= 0 and not general_station:
            raise ValueError('Fresh sequence lacks the fixed linear/angular witness margin')
        witness[name] = dict(minimum_projected_linear_mps=linear, minimum_world_z_angular_rps=angular,
            linear_margin_mps=lm, angular_margin_rps=am)
        if general_station:witness[name]['scope']='DIAGNOSTIC_ONLY_FIXED_DEMO_MOTION_WITNESS_NOT_GENERAL_STATION_ADMISSION'
    rotation_budget = 2*math.sin(native.THRESHOLDS['native_rotation_resolution_rad'])*lever
    remaining = 50e-6-4*native.THRESHOLDS['native_pose_resolution_m']-rotation_budget
    if remaining <= 0:
        raise ValueError('No positive frozen-M0 propagation error budget')
    quantization = dict(domain=f'all carrier |XYZ|<{coordinate_domain:g}m; normalized quaternion components<=1',
        domain_position_error_bound_m=ep, domain_rotation_error_bound_rad=etheta,
        quaternion_rounding_norm_bound=eq, agv_position_bound_including_M0_lever_m=ep_agv,
        linear_Aq_mps2=aq, angular_Aq_rps2=wq, angular_Log_domain_rad=.1, angular_Log_lipschitz_factor=1.001,
        position_max_error_m=max(float(np.linalg.norm(x[:3, 3]-y[:3, 3])) for x, y in zip(actual_C, C)),
        angle_max_error_rad=max(float(np.linalg.norm(native.interval_twist(x, y, 1.)[3:])) for x, y in zip(actual_C, C)),
        quaternion_norm_max_error=float(np.max(np.abs(np.linalg.norm(targets[:, 3:].astype(float), axis=1)-1.))))
    if (quantization['position_max_error_m'] > ep
            or quantization['angle_max_error_rad'] > etheta
            or quantization['quaternion_norm_max_error'] > eq):
        raise ValueError('Actual float32 sequence exceeds the proved position/quaternion quantization bounds')
    result=dict(schema='cr12_task_station_compiled_trajectory_v1', B0_xyzw=B0.copy(),
        B0_pose=C0.copy(), A0_pose=A0.copy(), M0=M0.copy(),
        targets_xyzw=targets, targets=targets[:, :3].copy(), C=np.asarray(actual_C), A=np.asarray(actual_A),
        direction_world=direction, displacement_vector_agv_world=delta, delta_yaw_rad=dyaw,
        quantization=quantization,
        task_id=task_id, profile=profile, station=list(end_station), continuation=continuation,
        route_steps=n,target_count=target_count,central_rows=[i+1 for i in central_targets],
        endpoint_rows=[n+1,n+3,n+3+observe],robot_id=robot_id,
        metrics=dict(submissions=target_count, measurements=target_count+observe, no_submission=observe, movement_intervals=n,
            duration_s=n*H, distance_m=distance, fixed_station=station_metrics(actual_A[-1],end_station,**station_kwargs),
            witness=witness, target_sha256=hashlib.sha256(targets.tobytes()).hexdigest(),
            float32_metrics={name: {k: v for k, v in series.items() if k not in ('velocity', 'acceleration')}
                for name, series in (('carrier', c), ('agv', a))},
            final_repeat_velocity=c['velocity'][n+2].tolist(),
            first_no_submission_acceleration=c['acceleration'][n+3].tolist() if observe else None),
        error_budget=dict(four_end_position_allowance_m=20e-6, full_M0_translation_norm_m=lever,
            rotation_lever_allowance_m=rotation_budget, remaining_propagation_budget_m=remaining))
    if direct:
        result['metrics']['carrier_input'] = dict(
            method='D', nominal={name: {k: v for k, v in series.items() if k not in ('velocity', 'acceleration')}
                                 for name, series in (('carrier', ci), ('agv', ai))},
            linear_d_mps2=aq, representation_g_mps2=global_bound, angular_wq_rps2=wq)
    if route_record is not None:
        result['point_to_point']=dict(route_record,segment_intervals=intervals)
    if shared: result['scenario']=scenario.identity()
    if planning_policy is not None:
        result.update(planning_policy=planning_policy.manifest(),planning_policy_input_domain=policy_domain,
            execution_contract_sha256=scenario.execution_contract_sha256(),route_cap=route_cap)
    if not multi:
        for key in ('route_steps','target_count','central_rows','endpoint_rows','robot_id'):result.pop(key)
    return result


def work_for_plan(plan):
    if not plan or plan.get('planning_policy',{}).get('policy_id')!='layout_b_r5b_work_margin_v1':
        return None
    from _cr12_speed_integration import work_for
    return work_for(validate_plan_execution_identity(plan),plan['robot_id'])


def validate_plan_execution_identity(plan):
    """Route/admission consumers reject mixed versions, even when both use N900."""
    from _cr12_shared_task_scenario import PROFILES as SHARED_PROFILES,scenario_from_identity
    from _cr12_planning_speed_margin_policy import PROFILES as MARGIN_PROFILES
    profile=plan.get('profile')
    policy_fields=('planning_policy','planning_policy_input_domain','execution_contract_sha256','route_cap')
    if profile in SHARED_PROFILES:
        scenario=scenario_from_identity(plan.get('scenario'))
        if scenario.profile!=profile: raise ValueError('Compiled plan and scenario execution profile differ')
        if profile in MARGIN_PROFILES:
            policy=scenario.planning_policy
            if plan.get('planning_policy')!=policy.manifest():
                raise ValueError('Compiled plan is missing or mixes its immutable planning policy')
            cap=scenario.continuation_route_cap if plan.get('continuation') else scenario.first_route_cap
            if plan.get('route_cap')!=cap or plan.get('execution_contract_sha256')!=scenario.execution_contract_sha256():
                raise ValueError('Compiled plan execution cap/budget identity differs')
            domain=policy.validate_domain(lever_m=float(np.linalg.norm(np.asarray(plan['M0'])[:3,3])),
                h_native=H,coordinate_domain_m=scenario.coordinate_domain_m)
            if plan.get('planning_policy_input_domain')!=domain:
                raise ValueError('Compiled plan planning-policy input domain differs')
        elif any(key in plan for key in policy_fields):
            raise ValueError('Legacy shared plan cannot carry v2 planning policy fields')
        return scenario
    if any(key in plan for key in policy_fields):
        raise ValueError('Planning policy appears outside its explicit shared v2 profile')
    return None


STARTUP_LINEAR_BUDGET = 'identity_boundary_and_route_v1'


def residual_budget(sample, plan, *, startup_linear_budget=None):
    failures = []; budgets = {}; q = plan['quantization']
    aq, wq = float(q['linear_Aq_mps2']), float(q['angular_Aq_rps2'])
    direct = plan.get('scenario', {}).get('carrier_profile', {})
    if direct and startup_linear_budget not in (None, STARTUP_LINEAR_BUDGET):
        raise ValueError('Unknown startup linear budget')
    if (not math.isfinite(aq+wq) or not 0 <= aq <= direct.get('input_linear_acceleration_m_s2', .1)
            or not 0 <= wq <= direct.get('input_angular_acceleration_rad_s2', .3)):
        raise ValueError('Invalid fresh command quantization budget')
    for name, raw in (('carrier', sample['carrier']['link_velocity_w']), ('agv', sample['body_link_velocity_w'][0])):
        twist = _array(raw, (6,), name+' world link-origin twist')
        allowance = 2*native.THRESHOLDS['native_linear_velocity_resolution_mps']/H
        angular_allowance = 2*native.THRESHOLDS['native_angular_velocity_resolution_rps']/H
        components = {}
        if direct or startup_linear_budget == STARTUP_LINEAR_BUDGET:
            # The first setter repeats B0. Only this transition has the
            # measured link velocity as its predecessor. Later differences
            # already include float32 rounding and the fixed mount in Aq.
            poses, origin = ('C', 'B0_pose') if name == 'carrier' else ('A', 'A0_pose')
            initial = np.asarray(plan[origin])[:3, 3]
            first = np.asarray(plan[poses][0])[:3, 3]
            command_velocity = (first-initial)/H
            boundary = float(np.linalg.norm(command_velocity-twist[:3]))/H
            linear = (boundary if direct else max(boundary, aq))+allowance
            components = dict(startup_linear_budget=startup_linear_budget,
                first_command_velocity_world_mps=command_velocity.tolist(),
                boundary_linear_mps2=boundary, velocity_allowance_mps2=allowance)
        elif startup_linear_budget is None:
            linear = aq+float(np.linalg.norm(twist[:3]))/H+allowance
        else:
            raise ValueError('Unknown startup linear budget')
        angular = wq+float(np.linalg.norm(twist[3:]))/H+angular_allowance
        budgets[name] = dict(actual_twist_world_link=twist.tolist(), linear_total_mps2=linear,
            angular_total_rps2=angular, linear_margin_mps2=.1-linear, angular_margin_rps2=.3-angular,
            fresh_command_Aq_mps2=aq, fresh_command_Wq_rps2=wq, **components)
        if linear > .1: failures.append(dict(gate=name+'_start_linear_budget', value=linear, limit=.1))
        if angular > .3: failures.append(dict(gate=name+'_start_angular_budget', value=angular, limit=.3))
    return _result(failures, budgets=budgets)


def admission_metrics(previous_sample, sample, *, previous_receipt, current_receipt, plan=None, startup_linear_budget=None):
    """Original team/single-device fresh initialization; global b=2..4."""
    return _admission_metrics(previous_sample, sample, previous_receipt=previous_receipt,
        current_receipt=current_receipt, plan=plan, team_origin=None, startup_linear_budget=startup_linear_budget)


SHARED_FIRST_ROUTE_ADMISSION = 'shared_current_state_first_route_v1'


def shared_first_route_admission_metrics(previous_sample, sample, *, previous_receipt,
                                        current_receipt, plan, team_origin):
    """Current shared first route after an already established fresh team origin.

    Binding/owner and same-boundary write authority remain the caller's original
    lifecycle checks. This entry reuses all original numeric admission checks.
    """
    from _cr12_demo_spec import PROFILE
    if plan.get('profile') != PROFILE or plan.get('continuation') is not False:
        raise ValueError('Current shared first-route plan required')
    validate_plan_execution_identity(plan)
    if (not isinstance(team_origin, (tuple, list)) or len(team_origin) != 2
            or type(team_origin[0]) is not int or not 2 <= team_origin[0] <= 4
            or abs(team_origin[1]-team_origin[0]*H) > TIME_TOLERANCE_S
            or _sample_clock(sample)[0] <= team_origin[0]):
        raise ValueError('Delayed first route requires the original completed fresh team origin')
    return _admission_metrics(previous_sample, sample, previous_receipt=previous_receipt,
        current_receipt=current_receipt, plan=plan, team_origin=team_origin)


def _admission_metrics(previous_sample, sample, *, previous_receipt, current_receipt, plan, team_origin, startup_linear_budget=None):
    from _cr12_demo_fd_diagnostic import for_scenario
    fd_revision=for_scenario(validate_plan_execution_identity(plan)) if plan is not None else None
    failures = list(source_receipt_metrics(sample, current_receipt)['failures'])
    failures.extend(source_pose_metrics(sample)['failures'])
    pair = None; budget = None
    if previous_sample is None:
        failures.append(dict(gate='need_previous_valid_sample', value=None, limit='two validated adjacent actual samples'))
    else:
        for result in (source_receipt_metrics(previous_sample, previous_receipt), source_pose_metrics(previous_sample)):
            failures.extend(dict(f, gate='previous:'+f['gate']) for f in result['failures'])
        if (isinstance(previous_receipt, dict) and isinstance(current_receipt, dict)
                and type(previous_receipt.get('owner_token')) is int and type(current_receipt.get('owner_token')) is int
                and current_receipt['owner_token'] <= previous_receipt['owner_token']):
            failures.append(dict(gate='pair_owner_sequence', value=current_receipt['owner_token'], limit='strictly increasing'))
        pair = pair_metrics(previous_sample, sample,root_linear_fd_revision=fd_revision,work=work_for_plan(plan)); failures.extend(pair['failures'])
    step, _ = _sample_clock(sample)
    if team_origin is None and not 2 <= step <= 4:
        failures.append(dict(gate='fresh_baseline_index', value=step, limit=[2, 4]))
    # Compilation and residual budget follow the original source/pair checks.
    if not failures:
        try:
            plan = compile_trajectory(sample) if plan is None else plan
            validate_plan_execution_identity(plan)
            _same(failures, 'fresh_plan_B0', plan['B0_xyzw'], sample['carrier']['pose_xyzw'])
            _same(failures, 'fresh_plan_A0', plan['A0_pose'], sample['body_poses']['agv'])
            budget = residual_budget(sample, plan, startup_linear_budget=startup_linear_budget)
            failures.extend(budget['failures'])
        except (KeyError, TypeError, ValueError) as exc:
            failures.append(dict(gate='fresh_trajectory_compile', value=str(exc), limit='complete approved input domain'))
    return _result(failures, admissible=not failures, pair=pair,
        budgets={} if budget is None else budget['budgets'],
        qualification='PLANAR_MOTION_START_ADMISSION_PASS' if not failures else 'PLANAR_MOTION_START_ADMISSION_NOT_ESTABLISHED')


def endpoint_metrics(baseline, sample, plan):
    failures = []; metrics = {}; points = _points(sample); initial = _points(baseline); values = {}
    scenario=validate_plan_execution_identity(plan)
    general_station=bool(scenario is not None and scenario.allow_station_translation_without_yaw)
    carrier_reference = plan['C']
    packet_yaw = float(native.interval_twist(carrier_reference[0], carrier_reference[-1], 1.)[5])
    nominal_yaw = float(plan['delta_yaw_rad'])
    # The compiler bounds the orientation error of each decoded float32 pose.
    # Only defer to endpoint tracking when even the submitted reference cannot
    # satisfy the nominal response band and both turns fit the rounding budget.
    rounding = plan['quantization']['domain_rotation_error_bound_rad']
    quantization_limited = (general_station and 0 < abs(nominal_yaw) <= rounding
                            and abs(packet_yaw) <= rounding and not .9 <= packet_yaw / nominal_yaw <= 1.1)
    for name, reference in (('carrier', np.asarray(plan['C'])), ('agv', np.asarray(plan['A']))):
        delta = points[name][0][:3, 3]-initial[name][0][:3, 3]
        expected = reference[-1, :3, 3]-reference[0, :3, 3]
        denominator = float(np.linalg.norm(expected))
        direction = expected/denominator if denominator>0 else np.zeros(3)
        numerator = float(delta@direction); gain = numerator/denominator if denominator>0 else None
        lateral = float(np.linalg.norm(delta-numerator*direction))
        angle = float(native.interval_twist(initial[name][0], points[name][0], 1.)[5])
        yaw_denominator = float(plan['delta_yaw_rad']); yaw_gain = angle/yaw_denominator if yaw_denominator!=0 else None
        if numerator <= 0 and (denominator>0 or not general_station):
            failures.append(dict(gate=name+'_positive_displacement', value=numerator, limit='>0'))
        for key, value in (('translation_gain', gain), ('yaw_gain', yaw_gain)):
            # AGV orientation is enforced by full-pose M0 propagation and the
            # absolute task station below. Its relative yaw response remains a
            # diagnostic, not an extra percentage-accuracy requirement on tiny
            # turns. Keep carrier yaw and both translation gain checks intact.
            if key == 'yaw_gain' and (name == 'agv' or quantization_limited):continue
            # Gain is undefined for a commanded zero component. Absolute pose,
            # station, twist, consumption and parking checks still apply.
            if value is None and general_station:continue
            if value is None or not .9 <= value <= 1.1:
                failures.append(dict(gate=name+'_'+key, value=value, limit=[.9, 1.1]))
        _upper(failures, metrics, name+'_lateral_m', lateral, 50e-6)
        values[name] = dict(displacement_world_m=delta.tolist(), direction_world=direction.tolist(),
            translation_numerator_m=numerator, translation_denominator_m=denominator, translation_gain=gain,
            yaw_numerator_world_z_rad=angle, yaw_denominator_rad=yaw_denominator, yaw_gain=yaw_gain,
            yaw_gain_role=('DIAGNOSTIC_ONLY' if name=='agv' else
                'ABSOLUTE_ENDPOINT_QUANTIZATION_LIMITED' if quantization_limited else
                'NOT_APPLICABLE_ZERO_COMMAND' if yaw_gain is None and general_station else 'HARD_RESPONSE_CHECK'),
            lateral_m=lateral)
        if name == 'carrier':
            values[name]['decoded_target_yaw_rad'] = packet_yaw
    pe, ae = pc.pose_error(points['carrier'][0], np.asarray(plan['C'])[-1])
    _upper(failures, metrics, 'carrier_endpoint_position_m', pe, 1e-6)
    _upper(failures, metrics, 'carrier_endpoint_rotation_rad', ae, 1e-6)
    station = station_metrics(points['agv'][0],plan.get('station'),profile=plan.get('profile'),scenario=scenario,
        robot_id=plan.get('robot_id'),task_id=plan.get('task_id')); failures.extend(station['failures'])
    return _result(failures, metrics=metrics, points=values, station=station)


def response_metrics(baseline, previous_sample, sample, *, row, plan, stop_baseline=None,
                     acceleration_policy=acceleration.STOP_ON_MODEL_BUDGET, acceleration_scope=None):
    return _response_metrics(baseline,previous_sample,sample,row=row,plan=plan,stop_baseline=stop_baseline,
        acceleration_policy=acceleration_policy,acceleration_scope=acceleration_scope)


def _response_metrics(baseline, previous_sample, sample, *, row, plan, stop_baseline=None,
                     acceleration_policy=acceleration.STOP_ON_MODEL_BUDGET, acceleration_scope=None,
                     source_pose=None, source_pair=None):
    """Assemble the response from this call's source reductions, when shared.

    The public entry computes independently at the original positions. M2 shares
    only results just computed for the same inputs, never a prior qualification.
    The existing _result conversion keeps output branches independently mutable.
    """
    from _cr12_shared_task_scenario import PROFILES as SHARED_PROFILES
    multi=plan.get('profile') in (acceleration.MULTI_ROBOT_PROFILE,*SHARED_PROFILES)
    target_count=plan['metrics']['submissions'] if multi else TARGET_COUNT
    central_rows=plan['central_rows'] if multi else CENTRAL_ROWS
    endpoint_rows=plan['endpoint_rows'] if multi else ENDPOINT_ROWS
    if multi:
        if type(row) is not int or not 1<=row<=plan['metrics']['measurements']:
            raise ValueError('M2 response outside this compiled local route')
        spec=dict(consumed_target_index=row-1 if row<=target_count else None)
    elif plan.get('continuation'):
        if plan.get('profile')!=acceleration.TWO_TASK_PROFILE or plan.get('task_id')!=1 or type(row) is not int or not 1<=row<=903:
            raise ValueError('Second transport response requires its903-interval domain')
        spec=dict(consumed_target_index=row-1)
    else:
        spec = row_contract(_sample_clock(baseline)[0], row)
    if row == 0: raise ValueError('A response requires row1..1023')
    failures = []; metrics = {}; current = _points(sample); base = _points(baseline)
    b, bt = _sample_clock(baseline); observed = _sample_clock(sample)
    if observed[0] != b+row or abs(observed[1]-bt-row*H) > TIME_TOLERANCE_S:
        failures.append(dict(gate='absolute_response_clock', value=observed, limit=[b+row, bt+row*H]))
    from _cr12_demo_fd_diagnostic import for_scenario
    scenario=validate_plan_execution_identity(plan)
    fd_revision=for_scenario(scenario)
    pair = (pair_metrics(previous_sample, sample, acceleration_policy=acceleration_policy,
        acceleration_scope=acceleration_scope,root_linear_fd_revision=fd_revision,work=work_for_plan(plan)) if source_pair is None else source_pair)
    failures.extend(pair['failures'])
    _same(failures, 'baseline_articulation_identity', sample['identity'], baseline['identity'])
    _same(failures, 'baseline_carrier_identity', sample['carrier']['identity'], baseline['carrier']['identity'])
    frozen = pc.inverse_pose(base['carrier'][0])@base['agv'][0]
    _same(failures, 'frozen_M0_changed', plan['M0'], frozen)
    _same(failures, 'frozen_B0_changed', plan['B0_pose'], base['carrier'][0])
    reference = _xyzw(np.asarray(plan['targets_xyzw'])[min(row-1, target_count-1)])
    if row <= target_count:
        pe, ae = pc.pose_error(current['carrier'][0], reference)
        _upper(failures, metrics, 'carrier_consumption_position_m', pe, 1e-6)
        _upper(failures, metrics, 'carrier_consumption_rotation_rad', ae, 1e-6)
    # Original root tracking remains relative to the carrier command, not command@M0.
    for name in ('carrier', 'root'):
        pe, ae = pc.pose_error(current[name][0], reference)
        _upper(failures, metrics, 'original_'+name+'_target_tracking_m', pe, .0005)
        _upper(failures, metrics, 'original_'+name+'_target_tracking_rad', ae, .001)
    pose_checks = source_pose_metrics(sample) if source_pose is None else source_pose
    failures.extend(pose_checks['failures']); metrics.update(pose_checks['metrics'])
    pe, ae = pc.pose_error(current['agv'][0], current['carrier'][0]@frozen)
    _upper(failures, metrics, 'frozen_M0_propagation_m', pe, 50e-6)
    _upper(failures, metrics, 'frozen_M0_propagation_rad', ae, .001)
    central = {}
    if row in central_rows:
        direction = _array(plan['direction_world'], (3,), 'frozen path direction')
        for name in ('carrier', 'agv'):
            fd = np.asarray(pair['points'][name]['fd_twist_world']); twist = current[name][1]
            data = dict(fd_projected_linear_mps=float(fd[:3]@direction),
                native_projected_linear_mps=float(twist[:3]@direction),
                fd_world_z_angular_rps=float(fd[5]), native_world_z_angular_rps=float(twist[5]),
                native_fd_linear_error_mps=pair['metrics'][name+'_fd_linear_mps']['value'],
                native_fd_angular_error_rps=pair['metrics'][name+'_fd_angular_rps']['value'],
                fd_twist_world=fd.tolist(), native_link_twist_world=twist.tolist())
            for key in ('fd_projected_linear_mps', 'native_projected_linear_mps',
                    'fd_world_z_angular_rps', 'native_world_z_angular_rps'):
                threshold = .03 if 'linear' in key else .02
                projected=data[key]*(1 if plan['delta_yaw_rad']>0 else -1) if multi and 'angular' in key else data[key]
                if projected < threshold and not (scenario is not None and scenario.allow_station_translation_without_yaw):
                    failures.append(dict(gate=name+'_central_'+key, value=data[key], limit=threshold))
            central[name] = data
    if row > target_count:
        if stop_baseline is None:
            failures.append(dict(gate='stop_baseline_missing', value=None, limit='frozen actual row903'))
        else:
            stamp = _sample_clock(stop_baseline)
            if stamp[0] != b+target_count or abs(stamp[1]-bt-target_count*H) > TIME_TOLERANCE_S:
                failures.append(dict(gate='stop_baseline_clock', value=stamp, limit=[b+target_count, bt+target_count*H]))
            _same(failures, 'stop_baseline_identity', stop_baseline['identity'], baseline['identity'])
            stopped = _points(stop_baseline)
            for name in ('carrier', 'agv'):
                pe, ae = pc.pose_error(current[name][0], stopped[name][0])
                _upper(failures, metrics, name+'_no_submission_drift_m', pe, 50e-6)
                _upper(failures, metrics, name+'_no_submission_rotation_rad', ae, .001)
    endpoint = endpoint_metrics(baseline, sample, plan) if row in endpoint_rows else None
    if row == target_count: failures.extend(endpoint['failures'])
    twist = current['root'][1]
    return _result(failures, row=row, target_index=spec['consumed_target_index'], metrics=metrics,
        pair=pair, central_velocity_witness=central, endpoint=endpoint,
        old_readiness_observation=bool(np.linalg.norm(twist[:3]) <= 1e-4 and np.linalg.norm(twist[3:]) <= 1e-4))


def parking_metrics(sample, *, row, baseline_clock, previous_parking_clock=None, parking_policy=None):
    """One fixed-window sample, after its motion response. No readiness latch."""
    if parking_policy not in (None, parking_observation.VERSION):
        raise ValueError('Unknown parking disposition policy')
    if type(row) is not int or row not in PARK_ROWS:
        raise ValueError('Parking row must be in the fixed903..1023 window')
    b, bt = _sample_clock(dict(clock=baseline_clock)); stamp = _sample_clock(sample)
    failures = []; metrics = {}
    if not 2 <= b <= 4 or stamp[0] != b+row or abs(stamp[1]-bt-row*H) > TIME_TOLERANCE_S:
        failures.append(dict(gate='parking_absolute_clock', value=stamp, limit=[b+row, bt+row*H]))
    if row == 903:
        if previous_parking_clock is not None:
            failures.append(dict(gate='parking_restarted', value=previous_parking_clock, limit=None))
    elif previous_parking_clock is None:
        failures.append(dict(gate='parking_prefix_missing', value=None, limit='previous fixed parking boundary'))
    else:
        prior = _sample_clock(dict(clock=previous_parking_clock))
        if prior[0]+1 != stamp[0] or abs(stamp[1]-prior[1]-H) > TIME_TOLERANCE_S:
            failures.append(dict(gate='parking_nonconsecutive', value=[prior, stamp], limit='one h'))
    points = _points(sample)
    for name in ('root', 'carrier'):
        twist = points[name][1]
        _upper(failures, metrics, name+'_parking_linear_mps', np.linalg.norm(twist[:3]), 1e-4)
        _upper(failures, metrics, name+'_parking_angular_rps', np.linalg.norm(twist[3:]), 1e-4)
    station = station_metrics(points['agv'][0]); failures.extend(station['failures'])
    result = _result(failures, row=row, parking_index=row-902, metrics=metrics, station=station,
        clock=list(stamp), span_s=(row-903)*H,
        final_sample=row == 1023, required_samples=121,
        full_prefix_required=True, actual_arm_enable=False)
    if parking_policy is not None:
        speed = [v for v in failures if v['gate'] in parking_observation.SPEED_GATES]
        hard = [v for v in failures if v['gate'] not in parking_observation.SPEED_GATES]
        result.update(passed=not hard, failures=hard, sample_qualified=not failures,
            speed_failures=speed, policy_version=parking_policy,
            original_sample_passed=not failures)
    return result

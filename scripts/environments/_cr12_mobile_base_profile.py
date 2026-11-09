"""Frozen, explicit M1/N1 native-root fixture. No runtime imports or side effects."""
from __future__ import annotations

import math

PROFILE_NAME = 'cr12_native_root_move_scan_m1n1_v1'
CASE = PROFILE_NAME
PASS = 'CR12_NATIVE_ROOT_MOVE_AND_SCAN_PASS'
PREFLIGHT_PASS = 'CR12_MOBILE_BASE_CPU_PREFLIGHT_PASS'
DT = 1.0 / 120.0
CONTROL_DECIMATION = 12
NAVIGATION_TICKS = 720
NAVIGATION_MAX_TICKS = 1200
BASE_HOLD_MAX_TICKS = 120
SCAN_REQUEST_RESERVE_TICKS = 1800
ADMISSION_RESERVE_TICKS = 3132
ADMISSION_TICKS = ADMISSION_RESERVE_TICKS
MAX_BUSINESS_TRANSITIONS = 360
MAX_BUSINESS_PHYSICS_TICKS = 4320
WARM_PHYSICS_TICKS = 2
MAX_TOTAL_PHYSICS_TICKS = 4322
START_POSE = (0., 0., .053, 0.)  # metres, radians; yaw about world Z
END_POSE = (.3, 0., .053, math.pi / 12.)
TRANSPORT_Q = (0.,) * 6
GOAL_Q_DEG = (0., .5, -.5, 0., .5, 0.)
LINEAR_SPEED_LIMIT = .1
LINEAR_ACCELERATION_LIMIT = .1
YAW_SPEED_LIMIT = .15
YAW_ACCELERATION_LIMIT = .3
CONTACT_OFFSET_M = .002
BASE_POSITION_ERROR_M = .0005
BASE_ORIENTATION_ERROR_RAD = .001
TRANSPORT_Q_ERROR_RAD = math.radians(.1)
MECHANISM_WINDOW_TICKS = 120
BASE_HOLD_SAMPLES = 121  # includes the entry boundary, then 120 real ticks
BASE_HOLD_LINEAR_SPEED_M_S = .0001
BASE_HOLD_ANGULAR_SPEED_RAD_S = .0001
# Numerical comparison tolerances, not extra geometry/tracking allowances.
FLOAT_POSITION_RESOLUTION_M = 5e-6
FLOAT_ANGLE_RESOLUTION_RAD = 5e-6
NATIVE_FD_LINEAR_TOLERANCE_M_S = .0017
NATIVE_FD_ANGULAR_TOLERANCE_RAD_S = .0025
NUMERICAL_EPSILON = 1e-12


class MobileProfileError(ValueError):
    category = 'mobile_profile'


def profile_manifest():
    """Return fresh JSON primitives; callers cannot mutate the frozen constants."""
    return dict(profile=PROFILE_NAME, version=1, num_envs=1, num_robots=1, num_tasks=1,
        ordered_agent_names=['cr12'], ordered_task_ids=[0], robot_id=0, task_id=0,
        claims=1, camera_requests=1, episodes=1, policy='deterministic_legal_proposal',
        networks_created=False, training_allowed=False, checkpoint_allowed=False,
        dt_seconds=DT, control_decimation=CONTROL_DECIMATION,
        start_base_xyzyaw=list(START_POSE), end_base_xyzyaw=list(END_POSE),
        transport_q_rad=list(TRANSPORT_Q), goal_q_deg=list(GOAL_Q_DEG),
        navigation_seconds=6., navigation_reference_ticks=NAVIGATION_TICKS,
        navigation_max_ticks=NAVIGATION_MAX_TICKS, base_hold_max_ticks=BASE_HOLD_MAX_TICKS,
        scanner_request_reserve_ticks=SCAN_REQUEST_RESERVE_TICKS,
        block_tail_reserve_ticks=CONTROL_DECIMATION, admission_reserve_ticks=ADMISSION_RESERVE_TICKS,
        max_business_transitions=MAX_BUSINESS_TRANSITIONS,
        max_business_physics_ticks=MAX_BUSINESS_PHYSICS_TICKS,
        warm_physics_ticks=WARM_PHYSICS_TICKS, max_total_physics_ticks=MAX_TOTAL_PHYSICS_TICKS,
        arm_monitor_max_ticks=960, arm_budget_included_in_scanner_reserve=True,
        linear_speed_limit_m_s=LINEAR_SPEED_LIMIT,
        linear_acceleration_limit_m_s2=LINEAR_ACCELERATION_LIMIT,
        yaw_speed_limit_rad_s=YAW_SPEED_LIMIT, yaw_acceleration_limit_rad_s2=YAW_ACCELERATION_LIMIT,
        contact_offset_m=CONTACT_OFFSET_M, base_position_error_m=BASE_POSITION_ERROR_M,
        base_orientation_error_rad=BASE_ORIENTATION_ERROR_RAD,
        transport_q_error_rad=TRANSPORT_Q_ERROR_RAD,
        mechanism_window_ticks=MECHANISM_WINDOW_TICKS,
        base_hold_samples=BASE_HOLD_SAMPLES,
        base_hold_linear_speed_m_s=BASE_HOLD_LINEAR_SPEED_M_S,
        base_hold_angular_speed_rad_s=BASE_HOLD_ANGULAR_SPEED_RAD_S,
        float_position_resolution_m=FLOAT_POSITION_RESOLUTION_M,
        float_angle_resolution_rad=FLOAT_ANGLE_RESOLUTION_RAD,
        native_fd_linear_tolerance_m_s=NATIVE_FD_LINEAR_TOLERANCE_M_S,
        native_fd_angular_tolerance_rad_s=NATIVE_FD_ANGULAR_TOLERANCE_RAD_S,
        native_fd_tolerance_basis='each endpoint 5e-6: 2*5e-6/dt plus half-step acceleration bound; rounded up',
        interpolation='10u^3-15u^4+6u^5; u=t/6; clamped endpoint hold',
        docking_candidates=1, world_goal_rule='T_WB(end) @ FK_link6(q_goal) @ existing_T_ES',
        target_reinstantiation_after_claim=False, transport_anchor_recenter=False,
        root_write_route='write_root_link_pose_to_sim', root_velocity_writes=False,
        base_pose_source='post_physics_native_link_transforms_not_writer_cache',
        collision_scope='single CR12/free scene/ground; no aircraft obstacle imported',
        ground_exception='agv only; arm-ground and forbidden nonadjacent self pairs remain guarded',
        hardware_calibrated=False, wheel_dynamics=False, native_motion_established=False,
        app_constructor_timeout_s=180, owned_process_timeout_s=1800, app_attempt_limit=2)


def validate_profile_manifest(value):
    """Exact keys, types and values; notably reject bool in integer/float fields."""
    def compare(actual, expected, path):
        if type(actual) is not type(expected):
            raise MobileProfileError(f'{path}: incorrect type')
        if isinstance(expected, dict):
            if actual.keys() != expected.keys():
                raise MobileProfileError(f'{path}: missing or additional fields')
            for key, item in expected.items():
                compare(actual[key], item, f'{path}.{key}')
        elif isinstance(expected, list):
            if len(actual) != len(expected):
                raise MobileProfileError(f'{path}: incorrect length')
            for index, item in enumerate(expected):
                compare(actual[index], item, f'{path}[{index}]')
        elif actual != expected or isinstance(actual, float) and not math.isfinite(actual):
            raise MobileProfileError(f'{path}: differs from frozen fixture')
    compare(value, profile_manifest(), 'mobile_profile')


assert ADMISSION_RESERVE_TICKS == (NAVIGATION_MAX_TICKS + BASE_HOLD_MAX_TICKS
    + SCAN_REQUEST_RESERVE_TICKS + CONTROL_DECIMATION)
assert ADMISSION_RESERVE_TICKS <= MAX_BUSINESS_PHYSICS_TICKS

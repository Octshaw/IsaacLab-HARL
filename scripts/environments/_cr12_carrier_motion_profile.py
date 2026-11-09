"""Explicit private carrier short-motion contract. No runtime imports."""
from __future__ import annotations
import math
from _cr12_native_time import NOMINAL_DT, NATIVE_DT, clock_manifest
from _cr12_transport_envelope_contract import candidate_manifest

PROFILE_NAME = 'cr12_kinematic_carrier_short_move_m1n1_v1'
PASS = 'CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_PASS'
TASK = 'cr12_kinematic_carrier_short_motion'
MAX_TICKS, NAV_TICKS, PARK_TICKS, MAX_APPS = 240, 120, 120, 2
RAW_NAME = 'carrier_motion_ticks.jsonl'
START_POSE = (0., 0., .053, 0.)
END_POSE = (.01, 0., .053, math.pi/180.)


def candidate_clock_manifest():
    value = clock_manifest()
    value.update(shared_clock_supported_maximum_business_ticks=value['maximum_business_ticks'],
                 shared_clock_supported_maximum_total_ticks=value['maximum_total_ticks'],
                 maximum_business_ticks=240, maximum_total_ticks=242,
                 route_progress='integer navigation tick / 120')
    return value


def profile_manifest():
    return dict(schema='cr12_kinematic_carrier_short_motion_v1', name=PROFILE_NAME, case=PROFILE_NAME,
        max_business_ticks=MAX_TICKS, warm_ticks=2, maximum_total_ticks=242,
        dt=NOMINAL_DT, native_dt=NATIVE_DT, control_decimation=12, max_transitions=20,
        original_horizon=360, original_claim_admission_ticks=3132,
        max_apps=MAX_APPS, constructor_timeout_seconds=180, tree_timeout_seconds=600,
        navigation_ticks=NAV_TICKS, parking_new_ticks=PARK_TICKS, parking_samples=121,
        carrier_target_submissions=120, parking_target_submissions=0,
        business_root_pose_writes=0, business_root_velocity_writes=0, extra_joint_state_writes=0,
        preparation_ticks=0, camera_requests=0, camera_on_count=0, raw_name=RAW_NAME,
        q_ref_policy='one same-clock actual copy after legal claim and independent admission',
        control_policy='original propose(actual_q,actual_dq,frozen_q_ref), targets, verify, commit exactly once',
        diagnostic_cap_is_task_time_limit=False, ready_for_arm_allowed=False,
        startup_device='cuda:0', gui=True, graphics_api='D3D12', enable_cameras=True,
        external_forces_every_iteration=True,
        topology='external kinematic carrier -> excluded ordinary fixed mount -> floating agv articulation',
        carrier_path='/World/CR12Carrier', mount_path='/World/CR12CarrierMount', robot_root='/World/CR12',
        carrier_mass_kg=1., carrier_com_m=[0.,0.,0.], carrier_principal_axes_wxyz=[1.,0.,0.,0.],
        carrier_diagonal_inertia_kg_m2=[.01,.01,.01], carrier_collision_enabled=False,
        carrier_parameters_source='frozen engineering candidate; not hardware mass',
        mount_transform_CB=[[1.,0.,0.,0.],[0.,1.,0.,0.],[0.,0.,1.,0.],[0.,0.,0.,1.]],
        native_layout='carrier_floating', expected_bodies=7, expected_arm_dofs=6, expected_colliders=10,
        expected_jacobian_shape=[1,7,6,12], jacobian_arm_columns='6 + actual named joint index',
        floating_base_column_reference='UNKNOWN_NOT_USED',
        scene_scope='one CR12, original ground and initialization resources, exact collision-free carrier/mount',
        cpu_envelope_contract=candidate_manifest(),
        start_base_xyzyaw=list(START_POSE), end_base_xyzyaw=list(END_POSE),
        nominal_navigation_seconds=1., reference_derivative_seconds=120*NATIVE_DT,
        route_progress='integer navigation tick / 120', interpolation='10u^3-15u^4+6u^5',
        clock_contract=candidate_clock_manifest(),
        base_linear_speed_m_s=.1, base_angular_speed_rad_s=.15,
        base_linear_acceleration_m_s2=.1, base_angular_acceleration_rad_s2=.3,
        base_position_error_m=.0005, base_orientation_error_rad=.001,
        tracking_budget='single total actual agv-to-reference budget; carrier/mount components recorded without additive allowances',
        base_hold_linear_speed_m_s=.0001, base_hold_angular_speed_rad_s=.0001,
        fd_linear_error_m_s=.0017, fd_angular_error_rad_s=.0025,
        fd_guard_subject='independent dynamic agv link-origin twist; carrier raw velocity recorded separately',
        fd_time_source='frozen native h; original nominal control dt unchanged',
        parking_window='tick120 post sample1; tick121..240 no target submissions; exact121 samples',
        parking_root_target='frozen short B1; no relabeling last actual',
        mechanism_min_translation_m=.01-2*.0005,
        mechanism_min_rotation_rad=math.pi/180.-2*.001,
        snapshots=dict(s2_post_target='S2a_after_target_unsynchronized: articulation root transform/twist and carrier transform/twist/CPU COM getters; PARK NOT_OBSERVED',
                       post_physics_pre_sync='S4a_after_physics_before_sync: articulation root transform/twist and carrier transform/twist/CPU COM getters',
                       s4='after original single legal synchronization; full two-view native raw copied before guards'),
        continuous_between_sample_velocity_bound='CONDITIONAL_NOT_FORMALLY_ESTABLISHED',
        runtime_qualification='REQUIRES_THIS_RUN_EVIDENCE', scanning='NOT_RUN',
        task_completion='NOT_RUN', inter_task_transport='NOT_RUN')


def validate_profile_manifest(value):
    def exact(actual, expected):
        if type(actual) is not type(expected): return False
        if isinstance(expected, dict):
            return actual.keys() == expected.keys() and all(exact(actual[k], v) for k, v in expected.items())
        if isinstance(expected, list):
            return len(actual) == len(expected) and all(exact(a,b) for a,b in zip(actual,expected))
        return actual == expected
    if not exact(value, profile_manifest()):
        raise ValueError('Carrier motion differs from the explicit frozen short-route contract')

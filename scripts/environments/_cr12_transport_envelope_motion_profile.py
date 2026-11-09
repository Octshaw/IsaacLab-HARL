"""Explicit single-route envelope motion and parking contract; no runtime imports."""
from __future__ import annotations
import math
from _cr12_transport_envelope_contract import candidate_manifest
from _cr12_native_time import NOMINAL_DT,NATIVE_DT,clock_manifest

PROFILE_NAME='cr12_transport_envelope_native_move_m1n1_v1'
PASS='CR12_TRANSPORT_ENVELOPE_NATIVE_MOVE_AND_PARK_PASS'
TASK='cr12_transport_envelope_native_motion'
MAX_TICKS=840
NAV_TICKS=720
PARK_TICKS=120
MECHANISM_TICKS=120
MAX_APPS=2
RAW_NAME='transport_envelope_motion_ticks.jsonl'
CONTRACT_SHA256='2aa775136cf9d7d605b1fe98eae4fbc1dd44c487725d8d8a2ce077a7610602ec'


def profile_manifest():
    return dict(schema='cr12_transport_envelope_native_motion_runtime_v1',name=PROFILE_NAME,case=PROFILE_NAME,
        max_business_ticks=MAX_TICKS,warm_ticks=2,dt=NOMINAL_DT,native_dt=NATIVE_DT,
        control_decimation=12,max_transitions=70,original_horizon=360,original_claim_admission_ticks=3132,
        max_apps=MAX_APPS,constructor_timeout_seconds=180,tree_timeout_seconds=1800,
        navigation_ticks=NAV_TICKS,parking_new_ticks=PARK_TICKS,parking_samples=121,mechanism_ticks=MECHANISM_TICKS,
        business_root_pose_writes=720,business_root_velocity_writes=0,extra_joint_state_writes=0,
        camera_requests=0,camera_on_count=0,raw_name=RAW_NAME,
        q_ref_policy='one copy of same-clock actual after legal claim and independent admission',
        control_policy='original propose(actual_q,actual_dq,frozen_q_ref), targets, verify, commit exactly once',
        diagnostic_cap_is_task_time_limit=False,preparation_ticks=0,ready_for_arm_allowed=False,
        startup_device='cuda:0',gui=True,graphics_api='D3D12',enable_cameras=True,
        external_forces_every_iteration=True,
        scene_scope='original single CR12 and support ground; no added skin/map/obstacle',
        cpu_envelope_contract=candidate_manifest(),cpu_envelope_contract_sha256=CONTRACT_SHA256,
        start_base_xyzyaw=[0.,0.,.053,0.],end_base_xyzyaw=[.3,0.,.053,math.pi/12],
        nominal_navigation_seconds=6.,route_progress='integer navigation tick / 720',
        interpolation='10u^3-15u^4+6u^5',clock_contract=clock_manifest(),
        fd_time_source='frozen native dt; nominal control integration remains unchanged',
        parking_root_target='frozen B1; never last actual pose',
        parking_window='tick720 post sample then 120 new physics ticks; no root writes',
        base_position_error_m=.0005,base_orientation_error_rad=.001,
        base_hold_linear_speed_m_s=.0001,base_hold_angular_speed_rad_s=.0001,
        mechanism_semantics='original identifiable first120 root displacement and yaw; every-tick first-error stop',
        continuous_between_sample_velocity_bound='CONDITIONAL_NOT_FORMALLY_ESTABLISHED',
        runtime_qualification='REQUIRES_THIS_RUN_EVIDENCE',scanning='NOT_RUN',
        task_completion='NOT_RUN',inter_task_transport='NOT_RUN')


def validate_profile_manifest(value):
    def exact(actual,expected):
        if type(actual) is not type(expected):return False
        if isinstance(expected,dict):return actual.keys()==expected.keys() and all(exact(actual[k],v) for k,v in expected.items())
        if isinstance(expected,list):return len(actual)==len(expected) and all(exact(a,b) for a,b in zip(actual,expected))
        return actual==expected
    if not exact(value,profile_manifest()):raise ValueError('Native envelope motion differs from the fixed explicit contract')

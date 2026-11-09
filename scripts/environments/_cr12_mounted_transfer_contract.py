"""Conditional four-callback mounted observation; all old numeric guards retained."""
from __future__ import annotations

import ast
import hashlib
import json
import math
from pathlib import Path
import struct

import _cr12_carrier_transfer_contract as minimal
from _cr12_transport_envelope_contract import candidate_manifest

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=minimal.OUTPUT
CANDIDATE='cr12_mounted_carrier_numpy_short_observation_v1'
CASE=MOUNTED_CR12='MOUNTED_CR12'
CASES=ACTIVE_CASES=frozenset((CASE,))
PASS='MOUNTED_CR12_SHORT_TARGET_POSE_OBSERVED'
H=NATIVE_DT=minimal.H
TIME_TOLERANCE_S=minimal.TIME_TOLERANCE_S
TARGET_DELTA_X_M=5e-6
RAW_PROPAGATION_MIN_M=1e-6
INITIAL_ROOT_LINEAR_SPEED_MPS=1e-4
INITIAL_ROOT_ANGULAR_SPEED_RPS=1e-4
HOLD_LINEAR_SPEED_MPS=HOLD_ANGULAR_SPEED_RPS=1e-4
HOLD_RAW_POSITION_TOLERANCE_M=1e-6
HOLD_RAW_ROTATION_TOLERANCE_RAD=1e-6
EXPECTED_PHASE='OUTSIDE_STEP'
CARRIER_POSITION_TOLERANCE_M=1e-6
CARRIER_ROTATION_TOLERANCE_RAD=1e-6
SCENE_PATH='/World/physicsScene'
BODY_PATH='/World/CR12Carrier'
ROBOT_ROOT='/World/CR12'
MOUNT_PATH='/World/CR12CarrierMount'
GUARD_SCHEMA=minimal.GUARD_SCHEMA
DIAGNOSTIC_ENV_KEYS=minimal.DIAGNOSTIC_ENV_KEYS
LIMITS=dict(minimal.LIMITS,measurement_intervals=3,total_physics=11,target_calls=1,protocol_callbacks=4)
NATIVE_GUARD_SOURCE='scripts/environments/_cr12_mobile_native.py'


def require_case(case):
    if case!=CASE:raise ValueError('Only the conditional mounted short observation is admitted')
    return case


def limits(case=CASE):require_case(case);return dict(LIMITS)


def observation_contract():return minimal.observation_contract()


def f32(value):return struct.unpack('f',struct.pack('f',value))[0]


def target_pose(initial):
    if (type(initial) is not list or len(initial)!=7
            or any(type(v) not in (int,float) or not math.isfinite(v) for v in initial)):
        raise ValueError('Current actual native carrier pose required')
    result=[f32(v) for v in initial];result[0]=f32(initial[0]+TARGET_DELTA_X_M)
    delta=result[0]-initial[0]
    if not 4e-6<=delta<=6e-6:raise ValueError('Current float32 origin cannot represent the frozen 5um candidate within 1um')
    return result


def native_thresholds():
    """Read the unchanged literal contract without importing NumPy/native code."""
    tree=ast.parse((ROOT/NATIVE_GUARD_SOURCE).read_text(encoding='utf-8'))
    assignment=next(node for node in tree.body if isinstance(node,ast.Assign)
        and any(isinstance(target,ast.Name) and target.id=='THRESHOLDS' for target in node.targets))
    return ast.literal_eval(assignment.value)


def motion_contract():
    return dict(schema='cr12_mounted_five_micrometre_short_observation_v1',
        target_delta_world_m=[TARGET_DELTA_X_M,0.,0.],initial_reference='current native carrier B0 only',
        pose_buffer='contiguous CPU numpy.float32 [1,7]',indices='contiguous CPU numpy.uint32 [0]',
        one_target=True,one_next_callback=True,two_new_no_submission_intervals=True,
        actual_observation_phase='OUTSIDE_STEP',pre_equals_post=True,
        native_dt_s=H,initial_root_linear_speed_mps_max=INITIAL_ROOT_LINEAR_SPEED_MPS,
        initial_root_angular_speed_rps_max=INITIAL_ROOT_ANGULAR_SPEED_RPS,
        carrier_position_tolerance_m=CARRIER_POSITION_TOLERANCE_M,
        carrier_rotation_tolerance_rad=CARRIER_ROTATION_TOLERANCE_RAD,
        raw_carrier_forward_displacement_min_m=RAW_PROPAGATION_MIN_M,
        raw_agv_forward_displacement_min_m=RAW_PROPAGATION_MIN_M,
        hold_root_linear_speed_mps_max=HOLD_LINEAR_SPEED_MPS,
        hold_root_angular_speed_rps_max=HOLD_ANGULAR_SPEED_RPS,
        hold_raw_agv_position_drift_from_response_m_max=HOLD_RAW_POSITION_TOLERANCE_M,
        hold_raw_agv_rotation_drift_from_response_rad_max=HOLD_RAW_ROTATION_TOLERANCE_RAD,
        hold_reference='actual c2 agv native pose; two distinct new no-target intervals',
        original_native_pose_resolution_m=5e-6,original_two_endpoint_pose_allowance_m=1e-5,
        suggested_100um_admitted=False,suggested_100um_exact_velocity_acceleration_mps2=1e-4/H/H,
        nominal_target_fd_mps=TARGET_DELTA_X_M/H,nominal_target_discrete_acceleration_mps2=TARGET_DELTA_X_M/H/H,
        target_plus_1um_and_initial_speed_bound_acceleration_mps2=(6e-6/H+INITIAL_ROOT_LINEAR_SPEED_MPS)/H,
        original_linear_acceleration_gate_mps2=.1012,
        feasibility='Conditional discrete input feasibility; all actual native velocity/FD/acceleration guards remain mandatory',
        propagation_claim='Native float32 raw state changes exceed 1um; not a propagation measurement beyond the original 10um two-endpoint allowance',
        strong_propagation='NOT_ESTABLISHED',mechanism_qualification=False,parking_qualification=False,
        full_transport_qualification=False,velocity_semantics='Raw native and FD retained separately; guard pass is not broader velocity qualification')


def backend_contract():
    return dict(schema='cr12_single_numpy_view_mounted_backend_v1',
        simulation_view_creations=1,selected_frontend='numpy',frontend='FrontendNumpy',backend_ordinal=-1,
        stage_id_argument=-1,shared_simulation_view=True,gpu_dynamics=True,gpu_broadphase=True,solver='TGS',
        fabric_enabled=False,suppress_readback=False,carrier_path=BODY_PATH,carrier_max_shapes=1,
        articulation_count=1,articulation_body_count=7,articulation_dof_count=6,original_collider_count=10,
        floating=True,fixed_base=False,jacobian_shape=[1,7,6,12],joint_columns='6 + actual named arm joint index',
        root_pose_writes=0,root_velocity_writes=0,joint_state_writes=0,lab_reset_calls=0,
        articulation_joint_targets='original controller position and velocity targets through CPU NumPy native API',
        contact='same-view direct native contact matrix; no fabricated Lab ContactSensor refresh timestamp')


def scene_contract():return minimal.scene_contract()


def execution_conditions():
    values=minimal.execution_conditions()
    values.update(source_loader='repo_local_mounted_carrier_installed_AsyncDemoBase',
        physics_contract='mounted_cr12_m_120hz_gpu_async_outside_step_v1',
        qualification_scope='limited_mounted_raw_pose_observation_no_strong_propagation')
    return values


def protocol_manifest():
    return dict(schema='cr12_mounted_carrier_four_callback_v1',case=CASE,native_dt_s=H,
        time_tolerance_s=TIME_TOLERANCE_S,callback_limit=4,target_limit=1,measurement_interval_limit=3,holds=2,
        initialization_completed_limit=4,drain_completed_limit=4,total_physics_limit=11,
        phases=['c1 fresh native initialization and one target','c2 next-callback response',
            'c3 no-submission hold 1','c4 no-submission hold 2'],
        required_observed_phase='OUTSIDE_STEP',sequential_contract=observation_contract(),motion=motion_contract())


def profile_manifest():
    return dict(schema=CANDIDATE,case=CASE,source_case_id=CASE,
        conditional_on_current_milestone_minimal_carrier_pass=True,
        original_r1_qualification=False,original_d1_qualification=False,
        expected_fabric_enabled=False,fast_shutdown=True,project_native_capture='NOT_APPLICABLE',
        project_cupti_registration=False,current_fresh_initialization_required=True,
        scene=scene_contract(),backend=backend_contract(),protocol=protocol_manifest(),
        original_native_thresholds=native_thresholds(),envelope=candidate_manifest(),
        q_ref_policy='copy current independently admitted native q once; never reset to zero',
        strongest_pass=PASS,strong_propagation='NOT_ESTABLISHED',mechanism_qualification=False,
        full_transport_qualification=False,parking_qualification=False,camera='NOT_RUN',learning='NOT_RUN')


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

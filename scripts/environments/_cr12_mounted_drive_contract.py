"""Four passive initialization samples; target evidence never grants motion."""
from _cr12_mounted_transfer_contract import *
import _cr12_mounted_transfer_contract as previous

OUTPUT = ROOT / 'logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence'
CANDIDATE = 'cr12_mounted_native_drive_evidence_v1'
CASE = 'MOUNTED_DRIVE_TARGET_EVIDENCE'
CASES = ACTIVE_CASES = frozenset((CASE,))
PASS = 'NATIVE_DRIVE_TARGET_CAPTURE_COMPLETE'
PARTIAL = 'NATIVE_DRIVE_TARGET_EVIDENCE_PARTIAL'
NOT_ESTABLISHED = 'NATIVE_DRIVE_TARGET_EVIDENCE_NOT_ESTABLISHED'
NOT_READY = 'MOUNTED_INITIALIZATION_READINESS_NOT_ESTABLISHED'
LIMITS = dict(previous.LIMITS, apps=3, cumulative_tree_s=2700,
    init_physics=4, measurement_intervals=0, drain_physics=4, total_physics=8,
    target_calls=0, protocol_callbacks=4, legacy_callbacks=4)


def require_case(case):
    if case != CASE:
        raise ValueError('Explicit mounted native drive evidence profile required')
    return case


def limits(case=CASE):
    require_case(case)
    return dict(LIMITS)


def readiness_contract():
    return dict(schema='cr12_readiness_observation_without_motion_admission_v1',
        completed_indices=[1, 2, 3, 4], consecutive_complete_passes=2,
        linear_reference='world agv link origin', linear_norm_limit_mps=1e-4,
        angular_norm_limit_rps=1e-4, observational_only=True,
        q_ref_freezes=0, controller_commits=0, joint_targets=0, carrier_targets=0,
        readiness_pass_does_not_end_capture=True, readiness_miss_does_not_fail_capture=True)


def motion_contract():
    return dict(schema='cr12_mounted_drive_evidence_motion_disabled_v1',
        motion_authorized=False, target_calls=0, joint_target_calls=0,
        q_ref_freezes=0, controller_commits=0, hold_submissions=0,
        root_pose_writes=0, root_velocity_writes=0, joint_state_writes=0,
        external_force_or_torque_writes=0, measurement_intervals=0,
        navigation='NOT_RUN', parking='NOT_RUN', mechanism_qualification=False,
        full_transport_qualification=False)


def backend_contract():
    return dict(previous.backend_contract(),
        articulation_joint_targets='read-only same-view get_dof_position_targets and get_dof_velocity_targets',
        target_getter_dtype='float32', target_getter_shape=[1, 6],
        target_getter_backend='original NumPy CPU array; immediate independent copy',
        target_getter_count_each=4, runtime_target_writes=0,
        external_force_or_torque_writes=0)


def comparison_contract():
    return dict(schema='cr12_native_drive_comparison_frozen_v1',
        source='current final pre-PLAY composed angular state and drive attributes',
        source_position_unit='degree', source_velocity_unit='degree/s',
        native_position_unit='rad', native_velocity_unit='rad/s',
        conversion='source float64 value times pi/180 exactly once, followed by float32 quantization',
        mapping='independent native DOF name/type and source joint prim/name mapping',
        zero_comparison='numeric exact zero; +0 and -0 equivalent',
        nonzero_comparison='exact native float32 equality to independently converted float32 source',
        differences='preserve raw source, native float32 values and float64 differences without correction',
        missing_source_units_or_mapping='COMPARISON_UNKNOWN; never substitute zero',
        readiness_tolerance_used=False, equality_required_for_capture_completion=False)


def execution_conditions():
    return dict(previous.execution_conditions(),
        qualification_scope='four_fixed_initialization_native_drive_target_evidence_only')


def protocol_manifest():
    return dict(schema=CANDIDATE, case=CASE, native_dt_s=H,
        time_tolerance_s=TIME_TOLERANCE_S, completed_indices=[1, 2, 3, 4],
        callback_limit=4, target_limit=0, measurement_interval_limit=0,
        initialization_completed_limit=4, drain_completed_limit=4, total_physics_limit=8,
        phases=['pre-PLAY composed read only', 'four passive initialization samples',
            'seal capture and command gates', 'bounded original stop and cleanup'],
        required_observed_phase='OUTSIDE_STEP', sequential_contract=observation_contract(),
        readiness=readiness_contract(), motion=motion_contract(), comparison=comparison_contract(),
        diagnostic_completion='four complete legal captures; independent of readiness and source/native equality',
        comparison_note='frozen source/native unit and float32 conversion policy; no tolerance borrowed from readiness')


def profile_manifest():
    value = previous.profile_manifest()
    value.update(schema=CANDIDATE, case=CASE, source_case_id=CASE,
        conditional_on_current_milestone_minimal_carrier_pass=False,
        historical_prerequisite='accepted mounted source/CPU diagnosis; independent 3-App ledger',
        backend=backend_contract(), protocol=protocol_manifest(), readiness=readiness_contract(),
        comparison=comparison_contract(), strongest_pass=PASS,
        q_ref_policy='never freeze; preserve first controller identity, anchor, previous, trust and generation',
        runtime_target_writes=0, motion_qualification=False,
        step_zero_native_state='UNKNOWN')
    return value


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()

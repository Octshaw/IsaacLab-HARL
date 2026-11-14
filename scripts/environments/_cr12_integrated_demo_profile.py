"""One authorized shared-task attempt with the fixed planning-margin policy."""
from __future__ import annotations
import hashlib
import json
import _cr12_shared_speed_margin_profile as prior
from _cr12_planning_speed_margin_policy import POLICY as PLANNING_POLICY
from _cr12_demo_spec import PROFILE as CANDIDATE
import _cr12_demo_reference  # CPU solver imported before App/physics ownership
from _cr12_shared_task_scenario import execution_contract_for_profile

ROOT=prior.ROOT
OUTPUT=ROOT/'logs/scan_assignment/20261112_cr12_fixed5s_handoff_integrated_demo'
CASE=prior.CASE
ACTIVE_CASES=frozenset((CASE,))
MULTI_ROBOT_BASELINE=SHARED_TASK_EVALUATION=True
HOLD_CAMERA=ARM_POSITIONING=LIFECYCLE_RECONNECTION=SLEEP_OFF_INTERVENTION=True
COMPACT_RUNTIME_EVIDENCE=True
TWO_TASK_CONTINUATION=False
METHOD='nearest'
SOLVER_SEED=INSTANCE_SEED=None
_B=execution_contract_for_profile(CANDIDATE)
REQUEST_LIMITS=tuple(_B['request_limits'])
JOINT_LIMITS=tuple(_B['joint_limits'])
CARRIER_LIMITS=tuple(_B['carrier_limits'])
TARGET_GETTER_LIMITS=tuple(_B['target_getter_limits'])
PHYSICS_DT=H=_B['physics_dt']
LOGICAL_BUSINESS_DT=_B['logical_business_dt']
EVALUATION_HORIZON_S=_B['evaluation_horizon_s']
TIME_TOLERANCE_S=prior.TIME_TOLERANCE_S
MEASUREMENT_COUNT=BUSINESS_INTERVAL_LIMIT=_B['business_interval_limit']
SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=_B['source_limit']
TOTAL_PHYSICS_LIMIT=MAX_PHYSICS=_B['physics_limit']
ARM_COMMAND_LIMIT=ARM_FEEDBACK_LIMIT=max(JOINT_LIMITS)
BUSINESS_TRANSITION_LIMIT=_B['business_transition_limit']
MOBILE_REQUEST_LIMIT=3
TASK_EXECUTION_SECONDS=tuple(_B['task_execution_seconds'])
BODY_PATH=prior.BODY_PATH
SCENE_PATH=prior.SCENE_PATH
PASS='LIMITED_M2N4_INTEGRATED_DEMO_SAME_EPISODE_COMPLETE'
PARTIAL='M2N4_INTEGRATED_DEMO_PREFIX_ONLY'
NOT_ESTABLISHED='M2N4_INTEGRATED_DEMO_NOT_ESTABLISHED'
LIMITS=dict(prior.LIMITS)
LIMITS.update(apps=_B['apps'],cumulative_tree_s=_B['cumulative_tree_s'],owned_tree_s=_B['owned_tree_s'],
    playing_s=_B['playing_s'],playing_updates=_B['playing_updates'],
    measurement_intervals=MEASUREMENT_COUNT,total_physics=TOTAL_PHYSICS_LIMIT,
    protocol_callbacks=SOURCE_LIMIT,legacy_callbacks=SOURCE_LIMIT,source_acquisition=SOURCE_LIMIT,
    source_robot_rows=_B['source_robot_rows'],scene_updates=SOURCE_LIMIT,
    arm_commands=ARM_COMMAND_LIMIT,arm_feedback=ARM_FEEDBACK_LIMIT,
    joint_position_setters=ARM_COMMAND_LIMIT,joint_velocity_setters=ARM_COMMAND_LIMIT,
    controller_commits=ARM_COMMAND_LIMIT,joint_target_getters_each=max(TARGET_GETTER_LIMITS),
    joint_target_getters_total=_B['target_getter_total'],business_transitions=BUSINESS_TRANSITION_LIMIT,
    target_calls=_B['carrier_total'],carrier_targets=_B['carrier_total'],
    carrier_targets_each_robot=max(CARRIER_LIMITS),carrier_targets_first_segment=_B['first_route_cap'],
    carrier_targets_second_segment=_B['continuation_route_cap'],
    task0_execution_s=TASK_EXECUTION_SECONDS[0],task1_execution_s=TASK_EXECUTION_SECONDS[1],task2_execution_s=TASK_EXECUTION_SECONDS[2],
    request_limits=list(REQUEST_LIMITS),joint_commands_each_robot=list(JOINT_LIMITS),
    carrier_targets_each_robot_by_id=list(CARRIER_LIMITS),
    joint_target_getters_each_kind_by_id=list(TARGET_GETTER_LIMITS),evaluation_horizon_s=EVALUATION_HORIZON_S)


def load_scenario():
    from _cr12_shared_task_scenario import load_scenario as load
    from _cr12_demo_fd_diagnostic import TWIST_REVISION
    from _cr12_camera_mount import RTX_OPTICS
    return load(profile=CANDIDATE,planning_policy=PLANNING_POLICY,root_linear_fd_revision=TWIST_REVISION,
                camera_optics_representation=RTX_OPTICS)


def require_case(case):
    if case!=CASE: raise ValueError('Only the authorized shared speed-margin case is supported')
    return case


def limits(case=CASE):
    require_case(case)
    return dict(LIMITS)


def scene_contract(*, scenario=None):
    from _cr12_multi_robot_scene import scene_contract as declared
    return declared(scenario=load_scenario() if scenario is None else scenario)


def lifecycle_contract(*, scenario=None):
    return dict(prior.lifecycle_contract(),schema=CANDIDATE,scenario=(load_scenario() if scenario is None else scenario).identity(),
        maximum_business_intervals=BUSINESS_INTERVAL_LIMIT,maximum_business_transitions=BUSINESS_TRANSITION_LIMIT)


def hold_camera_contract(*, scenario=None):
    return dict(prior.hold_camera_contract(),profile=CANDIDATE,command_limit=ARM_COMMAND_LIMIT,
        lifecycle=lifecycle_contract(scenario=scenario),positioning_feedback_limit=3120,ordinary_request_limit=3960)


def backend_contract():
    return dict(prior.backend_contract(),schema=CANDIDATE,request_limits=list(REQUEST_LIMITS),
        joint_limits=list(JOINT_LIMITS),carrier_limits=list(CARRIER_LIMITS),
        target_getter_limits=list(TARGET_GETTER_LIMITS),sample_limit_each_robot=SOURCE_LIMIT,
        joint_target_setters_each_kind_each_robot=ARM_COMMAND_LIMIT,
        joint_target_getters_each_kind_each_robot=max(TARGET_GETTER_LIMITS),
        carrier_targets_each_robot=max(CARRIER_LIMITS))


def motion_contract(*, scenario=None):
    value=prior.motion_contract()
    value.update(schema=CANDIDATE,physics_dt=H,measurement_intervals=MEASUREMENT_COUNT,
        total_physics=TOTAL_PHYSICS_LIMIT,planning_policy=PLANNING_POLICY.manifest(),
        N_rule=PLANNING_POLICY.manifest()['N_rule'],first_target_limit=_B['first_route_cap'],
        later_target_limit=_B['continuation_route_cap'],
        arm_positioning=dict(value['arm_positioning'],local_positioning_limit_each=3120,command_limit_each_robot=ARM_COMMAND_LIMIT,reference_seconds=20.,maximum_seconds=26.,maximum_commands=3120,maximum_feedback=3120,reference='actual_start_task_IK_quintic_FK'),
        sleep_off_intervention=dict(value['sleep_off_intervention'],profile=CANDIDATE),
        hold_camera=hold_camera_contract(scenario=scenario),lifecycle=lifecycle_contract(scenario=scenario))
    return value


def sealing_contract(): return dict(prior.sealing_contract(),schema=CANDIDATE)


def protocol_manifest(*, scenario=None):
    return dict(schema=CANDIDATE,case=CASE,limits=limits(),motion=motion_contract(scenario=scenario),
        backend=backend_contract(),lifecycle=lifecycle_contract(scenario=scenario),sealing=sealing_contract(),
        initialization_physics_limit=4,measurement_interval_limit=MEASUREMENT_COUNT,
        total_physics_limit=TOTAL_PHYSICS_LIMIT,callback_limit=SOURCE_LIMIT,
        one_source_callback_per_global_boundary=True,planning_policy=PLANNING_POLICY.identity())


def execution_conditions():
    return dict(prior.execution_conditions(),profile=CANDIDATE,sample_limit=SOURCE_LIMIT,
        qualification_scope='fixed shared E1/M2/N4; one speed-margin attempt; original nearest and RGBA only')


def observation_contract(): return prior.observation_contract()


def profile_manifest(*, scenario=None):
    from _cr12_multi_robot_fixture import fixture_manifest
    scenario=load_scenario() if scenario is None else scenario
    return dict(schema=CANDIDATE,backend=backend_contract(),protocol=protocol_manifest(scenario=scenario),
        motion=motion_contract(scenario=scenario),sealing=sealing_contract(),tasks=fixture_manifest(scenario=scenario),
        scenario=scenario.identity(),planning_policy=PLANNING_POLICY.manifest(),
        execution_contract=scenario.execution_contract(),method=METHOD,solver_seed=SOLVER_SEED,
        instance_seed=INSTANCE_SEED,physics_dt=PHYSICS_DT,logical_business_dt=LOGICAL_BUSINESS_DT,
        evaluation_horizon_s=EVALUATION_HORIZON_S,strongest_pass=PASS,
        scope='one App/world/physical episode; fixed shared tasks; no method comparison or dynamics guarantee')


def contract_sha256(*, scenario=None):
    return hashlib.sha256(json.dumps(profile_manifest(scenario=scenario),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def __getattr__(name): return getattr(prior,name)


class CameraCheckContract:
    """Same execution contract with one explicit immutable scene variant."""
    def __init__(self):
        from _cr12_central_camera_check import MOUNT
        from _cr12_demo_fd_diagnostic import TWIST_REVISION
        from _cr12_shared_task_scenario import load_scenario as load
        from _cr12_camera_mount import RTX_OPTICS
        self.scenario=load(profile=CANDIDATE,planning_policy=PLANNING_POLICY,
                           root_linear_fd_revision=TWIST_REVISION,camera_mount_selection=MOUNT,
                           camera_optics_representation=RTX_OPTICS)
    def load_scenario(self):return self.scenario
    def __getattr__(self,name):
        if name in ('scene_contract','lifecycle_contract','hold_camera_contract','motion_contract',
                    'protocol_manifest','profile_manifest','contract_sha256'):
            return lambda:globals()[name](scenario=self.scenario)
        return globals()[name] if name in globals() else getattr(prior,name)

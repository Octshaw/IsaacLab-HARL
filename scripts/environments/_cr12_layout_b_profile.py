"""Explicit Layout-B probe selection over the existing owned runtime and controls."""
import hashlib
import json
import _cr12_integrated_demo_profile as base
from _cr12_layout_b_scenario import load_scenario

SELECTION='layout-b-m3n50-probe'
FIRST_REQUEST_SELECTION='layout-b-m3n50-first-requests'
SOURCES={'scripts/environments/'+name+'.py' for name in (
    '_cr12_layout_b_profile','_cr12_layout_b_scenario','_cr12_layout_b_collection',
    '_cr12_layout_b_workpiece','_cr12_scan_task_input','run_cr12_layout_b_probe')}
CONFIG='scripts/environments/configs/cr12_layout_b_m3n50_probe_v1.json'
FIRST_REQUEST_CONFIG='scripts/environments/configs/cr12_layout_b_m3n50_first_requests_v1.json'
RESELECTED_SELECTION='layout-b-m3n50-reselected-first-requests'
RESELECTED_CONFIG='scripts/environments/configs/cr12_layout_b_m3n50_reselected_first_requests_v1.json'
CONTROLLED_CONFIG='scripts/environments/configs/cr12_layout_b_m3n50_controlled_first_requests_v1.json'
CONTROLLED_SOURCES={'scripts/environments/_cr12_frozen_scenario_reuse.py','scripts/environments/_cr12_reselected_control.py','scripts/environments/_cr12_carrier_box_refinement.py','scripts/environments/_cr12_authored_collision_refinement.py'}
CONTROLLED_TEST='source/isaaclab_tasks/test/test_cr12_controlled_first_requests.py'
TEST='source/isaaclab_tasks/test/test_cr12_layout_b_integration.py'

class LayoutBExecutionContract:
    METHOD='bounded_probe'
    SHARED_LEARNING=False

    def __init__(self,scenario=None):
        self.scenario=load_scenario() if scenario is None else scenario;b=self.scenario.execution_contract()
        self.PLANNING_POLICY=self.scenario.planning_policy
        self.REQUEST_LIMITS=tuple(b['request_limits']);self.JOINT_LIMITS=tuple(b['joint_limits'])
        self.CARRIER_LIMITS=tuple(b['carrier_limits']);self.TARGET_GETTER_LIMITS=tuple(b['target_getter_limits'])
        self.MEASUREMENT_COUNT=self.BUSINESS_INTERVAL_LIMIT=b['business_interval_limit']
        self.SOURCE_LIMIT=self.SAMPLE_LIMIT=self.MAX_ACQUISITION=b['source_limit']
        self.TOTAL_PHYSICS_LIMIT=self.MAX_PHYSICS=b['physics_limit']
        self.BUSINESS_TRANSITION_LIMIT=b['business_transition_limit']
        self.EVALUATION_HORIZON_S=b['evaluation_horizon_s']
        self.MOBILE_REQUEST_LIMIT=1
        self.LIMITS=dict(base.LIMITS)
        if self.scenario.wall_contract is not None:
            # These fields are request ordinals; never fall through to the old base tuple.
            self.TASK_EXECUTION_SECONDS=tuple(b['task_execution_seconds'])
            self.LIMITS.update({key:b[key] for key in ('playing_s','owned_tree_s','cumulative_tree_s')})
            self.LIMITS.update({f'task{i}_execution_s':v for i,v in enumerate(self.TASK_EXECUTION_SECONDS)})
        self.LIMITS.update(measurement_intervals=self.MEASUREMENT_COUNT,total_physics=self.TOTAL_PHYSICS_LIMIT,
            protocol_callbacks=self.SOURCE_LIMIT,legacy_callbacks=self.SOURCE_LIMIT,source_acquisition=self.SOURCE_LIMIT,
            scene_updates=self.SOURCE_LIMIT,source_robot_rows=b['source_robot_rows'],
            business_transitions=self.BUSINESS_TRANSITION_LIMIT,target_calls=b['carrier_total'],carrier_targets=b['carrier_total'],
            carrier_targets_each_robot=max(self.CARRIER_LIMITS),carrier_targets_first_segment=b['first_route_cap'],
            carrier_targets_second_segment=b['continuation_route_cap'],request_limits=list(self.REQUEST_LIMITS),
            joint_commands_each_robot=list(self.JOINT_LIMITS),carrier_targets_each_robot_by_id=list(self.CARRIER_LIMITS),
            joint_target_getters_each_kind_by_id=list(self.TARGET_GETTER_LIMITS),
            joint_target_getters_total=b['target_getter_total'],evaluation_horizon_s=self.EVALUATION_HORIZON_S)
        if 'control_execution' in self.scenario._document:
            from _cr12_reselected_control import positioning_cap
            cap=positioning_cap(self.scenario._document['control_execution']['budget_joint_limits'])
            self.ARM_COMMAND_LIMIT=self.ARM_FEEDBACK_LIMIT=max(self.JOINT_LIMITS)
            self.LIMITS.update(arm_commands=self.ARM_COMMAND_LIMIT,arm_feedback=self.ARM_FEEDBACK_LIMIT,
                joint_position_setters=self.ARM_COMMAND_LIMIT,joint_velocity_setters=self.ARM_COMMAND_LIMIT,
                controller_commits=self.ARM_COMMAND_LIMIT,joint_target_getters_each=max(self.TARGET_GETTER_LIMITS),
                positioning_feedback=cap,playing_updates=b['playing_updates'])

    def __getattr__(self,name):return getattr(base,name)
    def load_scenario(self):return self.scenario
    def limits(self,case=base.CASE):
        base.require_case(case);return dict(self.LIMITS)
    def scene_contract(self):return base.scene_contract(scenario=self.scenario)
    def lifecycle_contract(self):
        return dict(base.lifecycle_contract(scenario=self.scenario),
            maximum_business_intervals=self.BUSINESS_INTERVAL_LIMIT,maximum_business_transitions=self.BUSINESS_TRANSITION_LIMIT)
    def hold_camera_contract(self):
        value=dict(base.hold_camera_contract(scenario=self.scenario),lifecycle=self.lifecycle_contract())
        if 'control_execution' in self.scenario._document:
            from _cr12_reselected_control import positioning_cap
            cap=positioning_cap(self.scenario._document['control_execution']['budget_joint_limits'])
            value.update(positioning_feedback_limit=cap,ordinary_request_limit=cap+841,
                command_limit=max(self.JOINT_LIMITS),controller_transfer_count=3,controller_continuation_coupled_limit=3,
                robot_ids=[0,1,2],task_ids=[t for _,t in self.scenario._document['probe_requests']],
                reference_restarted='each request actual-start plan, no historical initial state injection')
        return value
    def backend_contract(self):
        value=dict(base.backend_contract(),request_limits=list(self.REQUEST_LIMITS),joint_limits=list(self.JOINT_LIMITS),
            carrier_limits=list(self.CARRIER_LIMITS),target_getter_limits=list(self.TARGET_GETTER_LIMITS),
            sample_limit_each_robot=self.SOURCE_LIMIT,carrier_targets_each_robot=max(self.CARRIER_LIMITS))
        if 'control_execution' in self.scenario._document:
            value.update(joint_target_setters_each_kind_each_robot=max(self.JOINT_LIMITS),
                joint_target_getters_each_kind_each_robot=max(self.TARGET_GETTER_LIMITS))
        return value
    def motion_contract(self):
        b=self.scenario.execution_contract()
        value=dict(base.motion_contract(scenario=self.scenario),measurement_intervals=self.MEASUREMENT_COUNT,
            total_physics=self.TOTAL_PHYSICS_LIMIT,planning_policy=self.PLANNING_POLICY.manifest(),
            N_rule=self.PLANNING_POLICY.manifest()['N_rule'],first_target_limit=b['first_route_cap'],
            later_target_limit=b['continuation_route_cap'],hold_camera=self.hold_camera_contract(),lifecycle=self.lifecycle_contract())
        if 'control_execution' in self.scenario._document:
            from _cr12_reselected_control import positioning_cap,VERSION,SETTLE_STEPS
            from _cr12_pose_control import DT
            cap=positioning_cap(self.scenario._document['control_execution']['budget_joint_limits'])
            value['arm_positioning'].update(local_positioning_limit_each=cap,command_limit_each_robot=max(self.JOINT_LIMITS),
                reference_seconds=(cap-SETTLE_STEPS)*DT,reference_seconds_is_upper_bound=True,
                maximum_seconds=cap*DT,maximum_commands=cap,maximum_feedback=cap,reference=VERSION,
                timing='actual q0/solved q1 determines plan; these fields are frozen upper bounds, not required waits')
        return value
    def protocol_manifest(self):
        return dict(base.protocol_manifest(scenario=self.scenario),limits=self.limits(),motion=self.motion_contract(),
            backend=self.backend_contract(),lifecycle=self.lifecycle_contract(),
            measurement_interval_limit=self.MEASUREMENT_COUNT,total_physics_limit=self.TOTAL_PHYSICS_LIMIT,
            callback_limit=self.SOURCE_LIMIT,planning_policy=self.PLANNING_POLICY.identity())
    def execution_conditions(self):
        return dict(base.execution_conditions(),sample_limit=self.SOURCE_LIMIT,
            qualification_scope=('E1/M3/N50 Layout-B PROBE_ONLY; first requests at fixed horizon; no learning update, reset, or capability mask'
                if self.scenario.scenario_id.endswith('first_requests_v1') else
                'E1/M3/N50 Layout-B PROBE_ONLY; two D12 slots; no learning update, reset, or capability mask'))
    def profile_manifest(self):
        value=base.profile_manifest(scenario=self.scenario)
        if 'control_execution' in self.scenario._document:
            value['control_execution']=self.scenario._document['control_execution']
        return dict(value,backend=self.backend_contract(),protocol=self.protocol_manifest(),motion=self.motion_contract(),
            planning_policy=self.PLANNING_POLICY.manifest(),method=self.METHOD,evaluation_horizon_s=self.EVALUATION_HORIZON_S,
            probe_only=dict(schema='layout_b_bounded_native_probe_v1',actual=[1,3,50],capacity=[10,300],
                seed=20261114,deterministic=True,collector_slots=self.BUSINESS_TRANSITION_LIMIT,updates=0,formal_static_feasibility=None),
            strongest_pass='M3N50_NATIVE_D12_PREFIX_PASS',scope=self.execution_conditions()['qualification_scope'])
    def contract_sha256(self):
        return hashlib.sha256(json.dumps(self.profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

class LayoutBTrainingContract(LayoutBExecutionContract):
    METHOD = 'bounded_happo'

    def __init__(self, scenario):
        super().__init__(scenario)
        budget = scenario.execution_contract()
        self.TASK_EXECUTION_SECONDS = tuple(budget['task_execution_seconds'])
        self.MOBILE_REQUEST_LIMIT = max(self.REQUEST_LIMITS)
        self.ARM_COMMAND_LIMIT = self.ARM_FEEDBACK_LIMIT = max(self.JOINT_LIMITS)
        from _cr12_reselected_control import training_a2, positioning_cap
        if training_a2(scenario):
            from _cr12_pose_control import JOINT_LIMITS
            from _cr12_single_view_capture import CAPTURE_STEPS, CLOSE_STEPS
            cap = positioning_cap(JOINT_LIMITS)
            self.LIMITS.update(positioning_feedback=cap, ordinary_request_ticks=cap+CAPTURE_STEPS+CLOSE_STEPS)
        self.LIMITS.update(arm_commands=self.ARM_COMMAND_LIMIT, arm_feedback=self.ARM_FEEDBACK_LIMIT,
                           joint_position_setters=self.ARM_COMMAND_LIMIT, joint_velocity_setters=self.ARM_COMMAND_LIMIT,
                           controller_commits=self.ARM_COMMAND_LIMIT, joint_target_getters_each=max(self.TARGET_GETTER_LIMITS),
                           camera_products=3, camera_prepare=3, camera_initialize=3,
                           camera_release_effective=3, rgb_annotator_bindings=3, reference_time_bindings=3,
                           camera_query_limits=budget['camera_query_limits'])

    def hold_camera_contract(self):
        value = super().hold_camera_contract()
        from _cr12_reselected_control import training_a2
        if training_a2(self.scenario):
            cap = self.LIMITS['positioning_feedback']
            value.update(positioning_feedback_limit=cap, ordinary_request_limit=self.LIMITS['ordinary_request_ticks'],
                         timing='Upper bounds only. The owned request freezes its actual segment at arm takeover.')
        value.update(lifecycle=self.lifecycle_contract(), robot_ids=list(range(self.scenario.robot_count)),
                     task_ids=list(range(self.scenario.task_count)), command_limit=self.ARM_COMMAND_LIMIT)
        return value

    def motion_contract(self):
        value = super().motion_contract()
        if getattr(self.scenario, 'carrier_profile_bytes', None):
            value.update(carrier_profile=json.loads(self.scenario.carrier_profile_bytes),
                         abs_target_coordinate_domain_m=self.scenario.coordinate_domain_m,
                         linear_command_admission='D', fresh_linear_boundary='measured_jump_plus_resolution')
        from _cr12_reselected_control import training_a2, VERSION, SETTLE_STEPS
        if training_a2(self.scenario):
            from _cr12_pose_control import DT
            cap = self.LIMITS['positioning_feedback']
            value['arm_positioning'].update(reference=VERSION, reference_seconds=(cap-SETTLE_STEPS)*DT,
                reference_seconds_is_upper_bound=True, maximum_seconds=cap*DT, maximum_commands=cap,
                maximum_feedback=cap, local_positioning_limit_each=cap, command_limit_each_robot=self.ARM_COMMAND_LIMIT)
        return value

    def execution_conditions(self):
        return dict(base.execution_conditions(), sample_limit=self.SOURCE_LIMIT,
                    qualification_scope='E1/M3/N50 Layout-B bounded continuous training')

    def profile_manifest(self):
        manifest = super().profile_manifest()
        manifest.pop('probe_only')
        manifest.update(strongest_pass='reviewed bounded training update', training=True)
        return manifest

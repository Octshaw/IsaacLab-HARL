"""Explicitly authorized single-world E1/M2/N4 shared-task evaluation profile."""
from __future__ import annotations
import hashlib,json
import _cr12_two_task_continuation_profile as prior

CANDIDATE='cr12_task_station_lifecycle_m2n4_shared_eval_v1'
ROOT=prior.ROOT
OUTPUT=ROOT/'logs/scan_assignment/20261030_cr12_shared_task_evaluation'
CASE=prior.CASE
ACTIVE_CASES=frozenset((CASE,))
MULTI_ROBOT_BASELINE=True
SHARED_TASK_EVALUATION=True
METHOD="nearest"
SOLVER_SEED=None
INSTANCE_SEED=None
REQUEST_LIMITS=(2,3)
JOINT_LIMITS=(10999,11673)
CARRIER_LIMITS=(5887,7157)
TARGET_GETTER_LIMITS=(23703,24377)
PHYSICS_DT=prior.H
LOGICAL_BUSINESS_DT=1./120.
EVALUATION_HORIZON_S=12696*PHYSICS_DT

def load_scenario():
 from _cr12_shared_task_scenario import load_scenario as load
 return load()
HOLD_CAMERA=ARM_POSITIONING=LIFECYCLE_RECONNECTION=SLEEP_OFF_INTERVENTION=True
COMPACT_RUNTIME_EVIDENCE=True
TWO_TASK_CONTINUATION=False
H=prior.H
TIME_TOLERANCE_S=prior.TIME_TOLERANCE_S
MEASUREMENT_COUNT=BUSINESS_INTERVAL_LIMIT=12696
SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=12700
TOTAL_PHYSICS_LIMIT=MAX_PHYSICS=12704
ARM_COMMAND_LIMIT=ARM_FEEDBACK_LIMIT=11673
BUSINESS_TRANSITION_LIMIT=1058
MOBILE_REQUEST_LIMIT=3
TASK_EXECUTION_SECONDS=(4500.,4500.,4500.)
BODY_PATH='/World/CR12_0Carrier'
SCENE_PATH=prior.SCENE_PATH
PASS='LIMITED_M2N4_SHARED_EVALUATION_SAME_EPISODE_COMPLETE'
PARTIAL='M2N4_SHARED_EVALUATION_PREFIX_ONLY'
NOT_ESTABLISHED='M2N4_SHARED_EVALUATION_NOT_ESTABLISHED'
LIMITS=dict(prior.LIMITS)
LIMITS.update(apps=2,cumulative_tree_s=23000,owned_tree_s=11500,constructor_s=180,
 stage_s=120,stage_updates=120,closing_s=60,playing_s=11000,playing_updates=17740,
 measurement_intervals=12696,total_physics=12704,protocol_callbacks=12700,legacy_callbacks=12700,
 source_acquisition=12700,source_robot_rows=25400,scene_updates=12700,arm_commands=11673,
 arm_feedback=11673,joint_position_setters=11673,joint_velocity_setters=11673,controller_commits=11673,
 joint_target_getters_each=24377,joint_target_getters_total=96160,business_transitions=1058,
 target_calls=8737,carrier_targets=8737,carrier_targets_each_robot=7157,
 carrier_targets_first_segment=3035,carrier_targets_second_segment=2854,
 claims=4,execution_bindings=4,completion_C=4,completion_receipts=4,
 camera_retire_effective=4,adapter_retire_effective=4,terminal_history_ack=1,
 camera_products=2,camera_prepare=2,camera_initialize=2,camera_begin=4,camera_business_off=4,
 camera_release_effective=2,accepted_rgba_frames=4,rgb_annotator_bindings=2,reference_time_bindings=2,
 camera_pose_queries=4800,off_opportunity_consumptions=4800,off_outer_readbacks=4800,
 post_positioning_updates=1200,task0_execution_s=4500,task1_execution_s=4500,task2_execution_s=4500,
 rgba_bytes=4915200,camera_initialization_s=60,camera_initialization_updates=240)

LIMITS.update(request_limits=list(REQUEST_LIMITS),joint_commands_each_robot=list(JOINT_LIMITS),
 carrier_targets_each_robot_by_id=list(CARRIER_LIMITS),joint_target_getters_each_kind_by_id=list(TARGET_GETTER_LIMITS),
 camera_query_limits_by_id=[2400,3600],evaluation_horizon_s=EVALUATION_HORIZON_S)

def require_case(case):
 if case!=CASE:raise ValueError('Only the explicitly authorized M2 baseline case is supported')
 return case
def limits(case=CASE):require_case(case);return dict(LIMITS)
def scene_contract():
 from _cr12_multi_robot_scene import scene_contract as declared
 return declared(scenario=load_scenario())
def lifecycle_contract():
 return dict(schema=CANDIDATE,domain_scale=dict(E=1,M=2,N=4),execution_profile='dual_m2n4',
  baseline='NearestAssignmentSolver',pair_scope=[[0,1],[0,2,3]],scenario=load_scenario().identity(),one_domain=True,one_physics_owner=True,
  common_D=12,maximum_business_intervals=12696,maximum_business_transitions=1058,
  completion='one team finalize per common block; exact per-binding delivery',
  terminal='one team pre-reset history, logical rebuild and ACK; no new physical episode')
def hold_camera_contract():
 v=prior.hold_camera_contract()
 v.update(profile=CANDIDATE,command_limit=11673,lifecycle=lifecycle_contract(),
  mrta='E1_M2_N4_SHARED_NEAREST',controller_transfer_count=2,
  controller_transfer_count_each_robot=[1,2],controller_continuation_coupled_limit=2,robot_ids=[0,1],task_ids=[0,1,2,3],
  host_transactions='one team finalize per complete common D12 block')
 v.pop('robot_id',None);v.pop('task_id',None)
 v['phases'].insert(v['phases'].index('CLOSE'),'IDLE_JOINT_HOLD')
 v['camera']=dict(v['camera'],products=2,requests=4,mobile_request_limit_each=[2,3],
  resource_reuse='independent Camera/product/observer per robot; request retirement and final device release',
  product_names=['CR12_R0_Capture','CR12_R1_Capture'])
 return v
def backend_contract():
 return dict(schema=CANDIDATE,request_limits=list(REQUEST_LIMITS),joint_limits=list(JOINT_LIMITS),carrier_limits=list(CARRIER_LIMITS),target_getter_limits=list(TARGET_GETTER_LIMITS),frontend='numpy',common_simulation_views=1,
  exact_articulation_child_views=2,exact_carrier_child_views=2,local_instance_row_each=0,
  sample_limit_each_robot=12700,joint_target_setters_each_kind_each_robot=11673,
  joint_target_getters_each_kind_each_robot=24377,carrier_targets_each_robot=7157,
  task_free_maintenance='same controller; fixed last fully-feedback-confirmed q_cmd reference')
def motion_contract():
 return dict(schema=CANDIDATE,physics_dt=H,measurement_intervals=12696,total_physics=12704,
  trajectory='10u^3-15u^4+6u^5',N_rule='max(900,ceil(max(900h,1.875*d/.1,1.875*abs(shortest_dyaw)/.15)/h))',
  target_count='N+3',initial_observation_intervals=120,later_observation_intervals=0,
  first_target_limit=3035,later_target_limit=2854,abs_target_coordinate_domain_m=4.,
  arm_positioning=dict(local_positioning_limit_each=960,command_limit_each_robot=11673,
   controller_recreated=False,initial_transport='authored passive arm targets'),
  sleep_off_intervention=dict(profile=CANDIDATE,per_articulation=True,pre_play=True,persist_asset=False),
  hold_camera=hold_camera_contract(),lifecycle=lifecycle_contract(),
  acceleration_diagnostics='original DEVIATION classification; actual adjacent states retained')
def sealing_contract():
 return dict(schema=CANDIDATE,raw='one tracked journal; sequence and SHA checkpoints',
  reviewer='M2 incremental all-event numeric and semantic review; no full decoded rows retention',
  saved_payloads=4,physical_stop='STOP_UNCONFIRMED absent independent evidence')
def protocol_manifest():
 return dict(schema=CANDIDATE,case=CASE,limits=limits(),motion=motion_contract(),
  backend=backend_contract(),lifecycle=lifecycle_contract(),sealing=sealing_contract(),
  initialization_physics_limit=4,measurement_interval_limit=12696,total_physics_limit=12704,
  callback_limit=12700,one_source_callback_per_global_boundary=True)
def execution_conditions():
 return dict(prior.execution_conditions(),profile=CANDIDATE,sample_limit=12700,
  qualification_scope='fixed shared E1/M2/N4; original nearest and RGBA only')
def observation_contract():return prior.observation_contract()
def profile_manifest():
 from _cr12_multi_robot_fixture import fixture_manifest
 return dict(schema=CANDIDATE,backend=backend_contract(),protocol=protocol_manifest(),
  motion=motion_contract(),sealing=sealing_contract(),tasks=fixture_manifest(scenario=load_scenario()),
  scenario=load_scenario().identity(),method=METHOD,solver_seed=SOLVER_SEED,instance_seed=INSTANCE_SEED,
  physics_dt=PHYSICS_DT,logical_business_dt=LOGICAL_BUSINESS_DT,evaluation_horizon_s=EVALUATION_HORIZON_S,
  strongest_pass=PASS,scope='one App/world/physical episode; one shared task; no learned policy or method comparison')
def contract_sha256():
 return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def __getattr__(name):return getattr(prior,name)

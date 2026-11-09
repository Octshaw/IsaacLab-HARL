"""Explicitly authorized single-world E1/M2/N4 partition baseline profile."""
from __future__ import annotations
import hashlib,json
import _cr12_two_task_continuation_profile as prior

CANDIDATE='cr12_task_station_lifecycle_m2n4_baseline_v1'
ROOT=prior.ROOT
OUTPUT=ROOT/'logs/scan_assignment/20261029_cr12_multi_robot_baseline'
CASE=prior.CASE
ACTIVE_CASES=frozenset((CASE,))
MULTI_ROBOT_BASELINE=True
HOLD_CAMERA=ARM_POSITIONING=LIFECYCLE_RECONNECTION=SLEEP_OFF_INTERVENTION=True
COMPACT_RUNTIME_EVIDENCE=True
TWO_TASK_CONTINUATION=False
H=prior.H
TIME_TOLERANCE_S=prior.TIME_TOLERANCE_S
MEASUREMENT_COUNT=BUSINESS_INTERVAL_LIMIT=5676
SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=5680
TOTAL_PHYSICS_LIMIT=MAX_PHYSICS=5684
ARM_COMMAND_LIMIT=ARM_FEEDBACK_LIMIT=4653
BUSINESS_TRANSITION_LIMIT=473
MOBILE_REQUEST_LIMIT=2
TASK_EXECUTION_SECONDS=(1800.,2100.)
BODY_PATH='/World/CR12_0Carrier'
SCENE_PATH=prior.SCENE_PATH
PASS='LIMITED_M2N4_BASELINE_SAME_EPISODE_COMPLETE'
PARTIAL='M2N4_BASELINE_PREFIX_ONLY'
NOT_ESTABLISHED='M2N4_BASELINE_NOT_ESTABLISHED'
LIMITS=dict(prior.LIMITS)
LIMITS.update(apps=2,cumulative_tree_s=9000,owned_tree_s=4500,constructor_s=180,
 stage_s=120,stage_updates=120,closing_s=60,playing_s=4000,playing_updates=6800,
 measurement_intervals=5676,total_physics=5684,protocol_callbacks=5680,legacy_callbacks=5680,
 source_acquisition=5680,source_robot_rows=11360,scene_updates=5680,arm_commands=4653,
 arm_feedback=4653,joint_position_setters=4653,joint_velocity_setters=4653,controller_commits=4653,
 joint_target_getters_each=10337,joint_target_getters_total=41348,business_transitions=473,
 target_calls=3890,carrier_targets=3890,carrier_targets_each_robot=1945,
 carrier_targets_first_segment=1042,carrier_targets_second_segment=903,
 claims=4,execution_bindings=4,completion_C=4,completion_receipts=4,
 camera_retire_effective=4,adapter_retire_effective=4,terminal_history_ack=1,
 camera_products=2,camera_prepare=2,camera_initialize=2,camera_begin=4,camera_business_off=4,
 camera_release_effective=2,accepted_rgba_frames=4,rgb_annotator_bindings=2,reference_time_bindings=2,
 camera_pose_queries=4800,off_opportunity_consumptions=4800,off_outer_readbacks=4800,
 post_positioning_updates=1200,task0_execution_s=1800,task1_execution_s=2100,
 rgba_bytes=4915200,camera_initialization_s=60,camera_initialization_updates=240)

def require_case(case):
 if case!=CASE:raise ValueError('Only the explicitly authorized M2 baseline case is supported')
 return case
def limits(case=CASE):require_case(case);return dict(LIMITS)
def scene_contract():
 from _cr12_multi_robot_scene import scene_contract as declared
 return declared()
def lifecycle_contract():
 return dict(schema=CANDIDATE,domain_scale=dict(E=1,M=2,N=4),execution_profile='dual_m2n4',
  baseline='NearestAssignmentSolver',pair_scope=[[0,1],[2,3]],one_domain=True,one_physics_owner=True,
  common_D=12,maximum_business_intervals=5676,maximum_business_transitions=473,
  completion='one team finalize per common block; exact per-binding delivery',
  terminal='one team pre-reset history, logical rebuild and ACK; no new physical episode')
def hold_camera_contract():
 v=prior.hold_camera_contract()
 v.update(profile=CANDIDATE,command_limit=4653,lifecycle=lifecycle_contract(),
  mrta='E1_M2_N4_PARTITION_NEAREST',controller_transfer_count=2,
  controller_transfer_count_each_robot=1,robot_ids=[0,1],task_ids=[0,1,2,3],
  host_transactions='one team finalize per complete common D12 block')
 v.pop('robot_id',None);v.pop('task_id',None)
 v['phases'].insert(v['phases'].index('CLOSE'),'IDLE_JOINT_HOLD')
 v['camera']=dict(v['camera'],products=2,requests=4,mobile_request_limit_each=2,
  resource_reuse='independent Camera/product/observer per robot; request retirement and final device release',
  product_names=['CR12_R0_Capture','CR12_R1_Capture'])
 return v
def backend_contract():
 return dict(schema=CANDIDATE,frontend='numpy',common_simulation_views=1,
  exact_articulation_child_views=2,exact_carrier_child_views=2,local_instance_row_each=0,
  sample_limit_each_robot=5680,joint_target_setters_each_kind_each_robot=4653,
  joint_target_getters_each_kind_each_robot=10337,carrier_targets_each_robot=1945,
  task_free_maintenance='same controller; fixed last fully-feedback-confirmed q_cmd reference')
def motion_contract():
 return dict(schema=CANDIDATE,physics_dt=H,measurement_intervals=5676,total_physics=5684,
  trajectory='10u^3-15u^4+6u^5',N_rule='max(900,ceil(max(900h,1.875*d/.1,1.875*abs(shortest_dyaw)/.15)/h))',
  target_count='N+3',initial_observation_intervals=120,later_observation_intervals=0,
  first_target_limit=1042,later_target_limit=903,abs_target_coordinate_domain_m=4.,
  arm_positioning=dict(local_positioning_limit_each=960,command_limit_each_robot=4653,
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
  initialization_physics_limit=4,measurement_interval_limit=5676,total_physics_limit=5684,
  callback_limit=5680,one_source_callback_per_global_boundary=True)
def execution_conditions():
 return dict(prior.execution_conditions(),profile=CANDIDATE,sample_limit=5680,
  qualification_scope='fixed partition E1/M2/N4; two mobile CR12s, original nearest and RGBA only')
def observation_contract():return prior.observation_contract()
def profile_manifest():
 from _cr12_multi_robot_fixture import fixture_manifest
 return dict(schema=CANDIDATE,backend=backend_contract(),protocol=protocol_manifest(),
  motion=motion_contract(),sealing=sealing_contract(),tasks=fixture_manifest(),
  strongest_pass=PASS,scope='one App/world/physical episode; no learned policy or shared physical competition')
def contract_sha256():
 return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def __getattr__(name):return getattr(prior,name)

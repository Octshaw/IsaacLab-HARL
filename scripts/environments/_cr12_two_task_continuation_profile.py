"""Explicit approved E1/M1/N2 same-App continuation; old defaults unchanged."""
from _cr12_lifecycle_reconnection_profile import *
import hashlib
import json
import _cr12_lifecycle_reconnection_profile as single

CANDIDATE='cr12_task_station_lifecycle_m1n2_v1'
TWO_TASK_CONTINUATION=True
LIFECYCLE_RECONNECTION=True
OUTPUT=ROOT/'logs/scan_assignment/20261028_cr12_two_task_continuation'
PASS='LIMITED_TWO_TASK_SAME_EPISODE_COMPLETE'
PARTIAL='TWO_TASK_CONTINUATION_PREFIX_ONLY'
NOT_ESTABLISHED='TWO_TASK_CONTINUATION_NOT_ESTABLISHED'
MEASUREMENT_COUNT=BUSINESS_INTERVAL_LIMIT=5544
SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=5548
TOTAL_PHYSICS_LIMIT=MAX_PHYSICS=5552
ARM_COMMAND_LIMIT=ARM_FEEDBACK_LIMIT=4521
BUSINESS_TRANSITION_LIMIT=462
SECOND_TRANSPORT_TARGETS=903
MOBILE_REQUEST_LIMIT=2
TASK_EXECUTION_SECONDS=(850.,1100.)
LIMITS=dict(single.LIMITS)
LIMITS.update(apps=2,cumulative_tree_s=4800,owned_tree_s=2400,
    constructor_s=180,stage_s=120,stage_updates=120,closing_s=60,
    playing_s=2000,playing_updates=6400,measurement_intervals=5544,total_physics=5552,
    protocol_callbacks=5548,legacy_callbacks=5548,source_acquisition=5548,
    arm_commands=4521,arm_feedback=4521,joint_position_setters=4521,
    joint_velocity_setters=4521,controller_commits=4521,joint_target_getters_each=10069,
    joint_target_getters_total=20138,business_transitions=462,
    target_calls=1806,carrier_targets=1806,carrier_targets_each_segment=903,
    claims=2,execution_bindings=2,completion_C=2,completion_receipts=2,
    camera_retire_effective=2,adapter_retire_effective=2,terminal_history_ack=1,
    camera_begin=2,camera_business_off=2,accepted_rgba_frames=2,
    camera_pose_queries=2400,off_opportunity_consumptions=2400,off_outer_readbacks=2400,
    post_positioning_updates=1200,task0_execution_s=850,task1_execution_s=1100)

def lifecycle_contract():
    v=single.lifecycle_contract()
    v.update(schema='cr12_two_task_same_app_lifecycle_v1',profile=CANDIDATE,
        domain_scale=dict(E=1,M=1,N=2),execution_profile='single_m1n2',
        binding_count=2,request_count=2,maximum_business_intervals=5544,
        maximum_business_transitions=462,
        preclaim='same immutable readiness record across proposal/claim/bind; current revision checked',
        nonterminal='C0/receipt/request retirements -> OPEN without rebuild or device release',
        same_boundary_handoff='new serial control scope, original lock/view; no callback impersonation',
        completion_order=['final_feedback','guard','record_pending','report','finalize','outcome_ack',
            'receipt','camera_retire','adapter_retire','nonterminal_OPEN_or_final_rebuild',
            'admission_complete','final_terminal_history_copy_ack_only','per_task_artifact_save',
            'next_task_claim_or_final_seal_release'])
    v['tail']=dict(v['tail'],formula='12*ceil((global_W+pending)/12)',per_request=True)
    return v

def hold_camera_contract():
    v=single.hold_camera_contract()
    v.update(profile=CANDIDATE,command_limit=4521,
        phases=['INIT_OFF','MOVE','PARK_OBSERVE','ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF',
            'COMPLETION_BLOCK_HOLD','REQUEST_COMPLETE','TRANSPORT_JOINT_HOLD','CLOSE','DRAIN'],
        controller_transfer_count=1,controller_reanchor=False,
        reference_restarted='task-local from fresh actual after second transport; fixed goal unchanged',
        mrta='E1_M1_N2_CANONICAL_TWO_REQUESTS',lifecycle=lifecycle_contract())
    v['camera']=dict(v['camera'],requests=2,mobile_request_limit=2,
        resource_reuse='same Camera/product/observer; per-request retirement and final release')
    return v

def limits(case=CASE):
    base.require_case(case)
    return dict(LIMITS)

def motion_contract():
    v=single.motion_contract()
    v.update(schema=CANDIDATE,measurement_intervals=5544,controller_commits=4521,
        target_calls=1806,target_calls_each_segment=903,
        joint_target_calls=9042,hold_camera=hold_camera_contract(),lifecycle=lifecycle_contract(),
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE),
        second_transport=dict(targets=903,joint_holds=903,extra_passive_intervals=0,
            source='current actual carrier/AGV/M0',reference='fixed q_hold locked once at C0'))
    v['arm_positioning']=dict(v['arm_positioning'],profile=CANDIDATE,
        maximum_commands=4521,maximum_feedback=4521,active_rows=[1024,5544],
        local_positioning_limit_each=960,global_generation_continuous=True)
    v['sleep_off_intervention']=dict(v['sleep_off_intervention'],profile=CANDIDATE)
    return v

def backend_contract():
    return dict(single.backend_contract(),sample_limit=5548,joint_target_writes=9042,
        runtime_target_writes=1806,runtime_target_writes_each_segment=903,
        joint_target_setters_each=4521,
        target_getter_count_each='source plus postwrite plus any counted handoff read, maximum10069')

def sealing_contract():
    return dict(single.sealing_contract(),sample_limit=5548,
        motion_qualification='per-task execution, C/receipt/retirement, continuation, final terminal, artifacts and resources separate')

def execution_conditions():
    return dict(single.execution_conditions(),sample_limit=5548,
        qualification_scope='two fixed RGBA tasks, same E1/M1/N2 episode, no learning')

def protocol_manifest():
    v=single.protocol_manifest()
    motion=motion_contract()
    v.update(schema=CANDIDATE,measurement_interval_limit=5544,total_physics_limit=5552,
        target_limit=1806,target_limit_each_segment=903,
        callback_limit=5548,motion=motion,sealing=sealing_contract(),
        arm_positioning=motion['arm_positioning'],sleep_off_intervention=motion['sleep_off_intervention'],
        hold_camera=hold_camera_contract(),lifecycle=lifecycle_contract(),
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE))
    v['phases'][-4:]=['task0 actual completion and nonterminal request retirement',
        'same-boundary claim1,903 carrier and joint hold intervals,retarget',
        'task1 positioning/fresh RGBA/OFF/C/receipt and final terminal ACK',
        'two artifacts,one compact seal and bounded closeout']
    return v

def profile_manifest():
    from _cr12_two_task_fixture import fixture_manifest
    v=single.profile_manifest()
    motion=motion_contract()
    v.update(schema=CANDIDATE,backend=backend_contract(),protocol=protocol_manifest(),
        motion=motion,sealing=sealing_contract(),arm_positioning=motion['arm_positioning'],
        sleep_off_intervention=motion['sleep_off_intervention'],hold_camera=hold_camera_contract(),
        lifecycle=lifecycle_contract(),strongest_pass=PASS,joint_target_writes=9042,
        runtime_target_writes=1806,runtime_target_writes_each_segment=903,
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE),tasks=fixture_manifest(),
        historical_prerequisite='accepted single-request runtime and two-task continuation design',
        task_scope='one App and episode; two fixed tasks; same controller and Camera; no third task')
    return v

def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

class _PrefixContract:
    MEASUREMENT_COUNT=1023
    SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=1027
    def __getattr__(self,name):return globals()[name] if name in globals() else getattr(single,name)

PREFIX_CONTRACT=_PrefixContract()
def __getattr__(name):return getattr(single,name)

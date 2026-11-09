"""Explicit bounded post-positioning hold and one owned Camera request."""
from _cr12_arm_positioning_profile import *
import hashlib
import json
import _cr12_arm_positioning_profile as arm
import _cr12_task_station_planar_contract as base

CANDIDATE='cr12_task_station_hold_camera_v1'
HOLD_CAMERA=True
ARM_POSITIONING=True
SLEEP_OFF_INTERVENTION=True
OUTPUT=ROOT/'logs/scan_assignment/20261025_cr12_hold_camera'
PASS='LIMITED_HOLD_CAMERA_ACQUISITION_COMPLETE'
PARTIAL='HOLD_CAMERA_PREFIX_ONLY'
NOT_ESTABLISHED='HOLD_CAMERA_NOT_ESTABLISHED'
PREFIX_MEASUREMENT_COUNT=1023
POSITIONING_FEEDBACK_LIMIT=960
REQUEST_LIMIT=1800
ARM_COMMAND_LIMIT=ARM_FEEDBACK_LIMIT=1801
MEASUREMENT_COUNT=2824
SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=2828
TOTAL_PHYSICS_LIMIT=MAX_PHYSICS=2832
HOLD_CAPTURE_TICKS=600
HOLD_OFF_TICKS=240
FINAL_FEEDBACK_TICKS=1
HOLD_CAPTURE_SECONDS=60.
HOLD_OFF_SECONDS=30.
FINAL_FEEDBACK_SECONDS=10.
CAMERA_INITIALIZATION_SECONDS=30.
POST_POSITIONING_OUTER_LIMIT=1200
CAMERA_INITIALIZATION_OUTER_LIMIT=120
LIMITS=dict(arm.LIMITS,apps=2,cumulative_tree_s=2500,owned_tree_s=1250,
    playing_s=850,playing_updates=3720,measurement_intervals=2824,total_physics=2832,
    protocol_callbacks=2828,legacy_callbacks=2828,source_acquisition=2828,
    arm_commands=1801,arm_feedback=1801,joint_position_setters=1801,
    joint_velocity_setters=1801,joint_target_getters_each=4629,controller_commits=1801,
    positioning_feedback=960,ordinary_request_ticks=1800,hold_capture_ticks=600,
    hold_capture_s=60,hold_off_ticks=240,hold_off_s=30,final_feedback_ticks=1,
    final_feedback_s=10,camera_initialization_s=30,camera_initialization_updates=120,
    post_positioning_updates=1200,camera_pose_queries=1200,off_opportunity_consumptions=1200,
    off_outer_readbacks=1200,camera_products=1,camera_prepare=1,camera_initialize=1,
    camera_begin=1,camera_business_off=1,camera_release_effective=1,
    rgb_annotator_bindings=1,reference_time_bindings=1,accepted_rgba_frames=1,rgba_bytes=1228800)


def hold_camera_contract():
    return dict(schema='cr12_hold_camera_execution_v1',profile=CANDIDATE,
        scope='FIXTURE_ONLY',robot_id=0,task_id=0,
        phases=['INIT_OFF','MOVE','PARK_OBSERVE','ARM_POSITIONING','HOLD_CAPTURE',
                'HOLD_OFF','FINAL_FEEDBACK','CLOSE','DRAIN'],
        positioned_transition='first fresh monitor success before stop/seal; same active controller',
        controller_transfer_count=1,controller_reanchor=False,reference_restarted=False,
        positioning_feedback_limit=960,ordinary_request_limit=1800,command_limit=1801,
        capture_start='first POSITIONED boundary including graphics admission',
        hold_capture=dict(ticks=600,wall_s=60),hold_off=dict(ticks=240,wall_s=30),
        final_feedback=dict(intervals=1,wall_s=10,ordinary_request_observe_tick=False),
        camera_initialization=dict(wall_s=30,outer_returns=120,after_first_legal_source=True),
        current_hold=dict(position_m=.002,rotation_rad=.25*3.141592653589793/180,max_abs_dq=.01),
        camera=dict(products=1,requests=1,channel='RGBA',resolution=[640,480],dtype='uint8',
            payload_bytes=1228800,frequency=-1,integration_mode=True,mobile_single_request=True,
            publication_mode='engine_published',world_pose_writes=0,fixture_creation=False,
            actual_pose_api='Camera.get_world_pose(world)',pose_position_m=1e-4,pose_rotation_rad=1e-4),
        freshness='owned product; frame>baseline; rational source>ON; buffer ReferenceTime frame matches event',
        off=dict(minimum_opportunities=30,minimum_quiet=6,source_time='>=OFF same SDG domain',
            event='current Stage NEW_FRAME',maximum_consumptions_per_outer=1,
            same_outer_remainder='discard; never replay as future quiet'),
        custody='immutable bytes-backed local RGBA; no authority receipt; exclusive PNG/metadata',
        physics_owner='existing serial legacy callback and original app.update loop',
        extra_step_reset_render_publication=0,host_transactions=0,mrta='NOT_RUN',learning='NOT_RUN',
        physical_stop='STOP_UNCONFIRMED without independent proof')


def limits(case=CASE):base.require_case(case);return dict(LIMITS)


def motion_contract():
    value=base.motion_contract(base.ARM_PROFILE)
    value.update(schema=CANDIDATE,measurement_intervals=2824,actual_arm_enable='POSITIONING_THEN_HOLD_CAMERA',
        controller_commits=1801,joint_target_calls=3602,camera_requests=1,
        hold_camera=hold_camera_contract(),
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE))
    value['arm_positioning']=dict(value['arm_positioning'],profile=CANDIDATE,
        maximum_commands=1801,maximum_feedback=1801,positioning_feedback_limit=960,
        active_rows=[1024,2824],actual_arm_enable='POSITIONING_THEN_HOLD_CAMERA',camera_requests=1)
    value['sleep_off_intervention']=dict(value['sleep_off_intervention'],profile=CANDIDATE,
        stop='original hard failure or bounded hold/Camera closeout')
    return value


def backend_contract():
    return dict(base.backend_contract(base.ARM_PROFILE),sample_limit=2828,joint_target_writes=3602,
        joint_target_setters_each=1801,target_getter_count_each='one per source plus one per command postwrite, maximum 4629')


def sealing_contract():
    return dict(base.sealing_contract(base.ARM_PROFILE),sample_limit=2828,
        motion_qualification='prefix, positioned history, current hold, graphics, request data, OFF, artifact, final feedback and resources separate',
        endpoint_binding='named phase plus exact clock, sequence and payload; no arbitrary endpoint selection')


def execution_conditions():
    return dict(base.execution_conditions(base.ARM_PROFILE),sample_limit=2828,
        qualification_scope='fixed M1N1; same controller positioning/hold; one RGBA request; local custody; no Host/learning')


def comparison_contract():return base.comparison_contract(base.ARM_PROFILE)


def protocol_manifest():
    value=base.protocol_manifest(base.ARM_PROFILE)
    value.update(schema=CANDIDATE,measurement_interval_limit=2824,total_physics_limit=2832,
        callback_limit=2828,motion=motion_contract(),sealing=sealing_contract(),
        actual_arm_enable='POSITIONING_THEN_HOLD_CAMERA',arm_positioning=motion_contract()['arm_positioning'],
        sleep_off_intervention=motion_contract()['sleep_off_intervention'],hold_camera=hold_camera_contract(),
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE))
    value['phases'][-1:]=['same active controller fixed-world hold and one Camera request',
        'actual NEW_FRAME OFF observation and immutable local custody','at most one final feedback',
        'compact seal and bounded closeout']
    return value


def profile_manifest():
    value=base.profile_manifest(base.ARM_PROFILE)
    value.update(schema=CANDIDATE,backend=backend_contract(),protocol=protocol_manifest(),
        motion=motion_contract(),sealing=sealing_contract(),comparison=comparison_contract(),
        arm_positioning=motion_contract()['arm_positioning'],sleep_off_intervention=motion_contract()['sleep_off_intervention'],
        hold_camera=hold_camera_contract(),strongest_pass=PASS,joint_target_writes=3602,
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE),
        historical_prerequisite='accepted positioning and hold/Camera plan; explicit current implementation/runtime task',
        task_scope='FIXTURE_ONLY positioning, hold, one RGBA and local custody; no Host/claim/receipt/MRTA/learning')
    return value


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


class _PrefixContract:
    MEASUREMENT_COUNT=1023
    SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=1027
    def __getattr__(self,name):return globals()[name] if name in globals() else getattr(base,name)


PREFIX_CONTRACT=_PrefixContract()


def __getattr__(name):return getattr(base,name)

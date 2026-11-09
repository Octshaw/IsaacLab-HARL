"""Approved E1/M1/N1 execution and canonical lifecycle reconnection bounds."""
from _cr12_hold_camera_profile import *
import hashlib
import json
import _cr12_hold_camera_profile as hold

CANDIDATE = 'cr12_task_station_lifecycle_m1n1_v1'
LIFECYCLE_RECONNECTION = True
OUTPUT = ROOT / 'logs/scan_assignment/20261028_cr12_lifecycle_reconnection'
PASS = 'LIMITED_SINGLE_REQUEST_LIFECYCLE_COMPLETE'
PARTIAL = 'LIFECYCLE_RECONNECTION_PREFIX_ONLY'
NOT_ESTABLISHED = 'LIFECYCLE_RECONNECTION_NOT_ESTABLISHED'
MEASUREMENT_COUNT = BUSINESS_INTERVAL_LIMIT = 2832
SOURCE_LIMIT = SAMPLE_LIMIT = MAX_ACQUISITION = 2836
TOTAL_PHYSICS_LIMIT = MAX_PHYSICS = 2840
ARM_COMMAND_LIMIT = ARM_FEEDBACK_LIMIT = 1809
COMPLETION_TAIL_TICKS = 12
COMPLETION_TAIL_SECONDS = 10.
DECIMATION = 12
BUSINESS_TRANSITION_LIMIT = 236
LIMITS = dict(hold.LIMITS)
LIMITS.update(measurement_intervals=2832, total_physics=2840,
    protocol_callbacks=2836, legacy_callbacks=2836, source_acquisition=2836,
    arm_commands=1809, arm_feedback=1809, joint_position_setters=1809,
    joint_velocity_setters=1809, controller_commits=1809, joint_target_getters_each=4645,
    joint_target_getters_total=9290, business_transitions=236,
    completion_tail_intervals=12, completion_tail_s=10,
    final_feedback_ticks=0, final_feedback_included_in_completion_tail=True,
    claims=1, execution_bindings=1, completion_C=1, completion_receipts=1,
    camera_retire_effective=1, adapter_retire_effective=1, terminal_history_ack=1)


def lifecycle_contract():
    return dict(schema='cr12_single_request_lifecycle_v1', profile=CANDIDATE,
        domain_scale=dict(E=1,M=1,N=1), claim_before_first_task_write=True,
        binding_count=1, request_count=1, decimation=12, physics_dt=1/120,
        business_origin='fresh admitted source c_b, b in [2,4]',
        interval_coverage='(c_b+12*(k-1), c_b+12*k]',
        execution_owner='original serial physics owner',
        business_owner='main thread in one ContextVar context',
        tail=dict(formula='12*ceil((1023+n_OFF+p)/12)', intervals=12, wall_s=10,
            includes_final_feedback=True, phase='COMPLETION_BLOCK_HOLD',
            terminal_request_observe_tick=False, additional_FINAL1=0),
        maximum_business_intervals=2832, maximum_business_transitions=236,
        authority='existing unique lifecycle authority; ordinary C only',
        completion_order=['final_feedback','guard','record_pending','report','finalize',
            'outcome_ack','receipt','camera_retire','adapter_retire','episode_rebuild',
            'admission_complete','terminal_history_copy_ack','artifact_save','seal_release'],
        lifecycle_extra_physics=0, training='NOT_RUN', physical_stop='STOP_UNCONFIRMED')


def hold_camera_contract():
    value=hold.hold_camera_contract()
    value.update(profile=CANDIDATE, command_limit=1809,
        phases=['INIT_OFF','MOVE','PARK_OBSERVE','ARM_POSITIONING','HOLD_CAPTURE',
            'HOLD_OFF','COMPLETION_BLOCK_HOLD','CLOSE','DRAIN'],
        final_feedback=dict(included_in_completion_tail=True, additional_intervals=0),
        custody='typed immutable RawCaptureCustody; actual authority receipt and ordered retirement',
        host_transactions='one ordinary finalize per complete D12 block',
        mrta='E1_M1_N1_CANONICAL_SINGLE_REQUEST', lifecycle=lifecycle_contract())
    return value


def limits(case=CASE):
    base.require_case(case)
    return dict(LIMITS)


def motion_contract():
    value=hold.motion_contract()
    value.update(schema=CANDIDATE,measurement_intervals=2832,
        actual_arm_enable='POSITIONING_HOLD_CAMERA_LIFECYCLE',controller_commits=1809,
        joint_target_calls=3618,hold_camera=hold_camera_contract(),lifecycle=lifecycle_contract(),
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE))
    value['arm_positioning']=dict(value['arm_positioning'],profile=CANDIDATE,
        maximum_commands=1809,maximum_feedback=1809,active_rows=[1024,2832])
    value['sleep_off_intervention']=dict(value['sleep_off_intervention'],profile=CANDIDATE)
    return value


def backend_contract():
    return dict(hold.backend_contract(),sample_limit=2836,joint_target_writes=3618,
        joint_target_setters_each=1809,
        target_getter_count_each='one per source plus one per command postwrite, maximum 4645')


def sealing_contract():
    return dict(hold.sealing_contract(),sample_limit=2836,
        motion_qualification='physical, current completion evidence, authority, receipt, retirement, terminal, artifact and resources separate')


def execution_conditions():
    return dict(hold.execution_conditions(),sample_limit=2836,
        qualification_scope='fixed E1/M1/N1; one legal claim and binding; canonical D12/C/receipt/terminal; no learning')


def comparison_contract():return hold.comparison_contract()


def protocol_manifest():
    value=hold.protocol_manifest()
    value.update(schema=CANDIDATE,measurement_interval_limit=2832,total_physics_limit=2840,
        callback_limit=2836,motion=motion_contract(),sealing=sealing_contract(),
        actual_arm_enable='POSITIONING_HOLD_CAMERA_LIFECYCLE',
        arm_positioning=motion_contract()['arm_positioning'],
        sleep_off_intervention=motion_contract()['sleep_off_intervention'],
        hold_camera=hold_camera_contract(),lifecycle=lifecycle_contract(),
        acceleration_diagnostics=base.acceleration_contract(CANDIDATE))
    value['phases'][-4:]=['same controller hold and one Camera request',
        'actual OFF and bounded COMPLETION_BLOCK_HOLD including final feedback',
        'canonical complete D12 finalization, receipt, retirements and terminal ACK',
        'artifact save, compact seal and bounded closeout']
    return value


def profile_manifest():
    value=hold.profile_manifest()
    value.update(schema=CANDIDATE,backend=backend_contract(),protocol=protocol_manifest(),
        motion=motion_contract(),sealing=sealing_contract(),comparison=comparison_contract(),
        arm_positioning=motion_contract()['arm_positioning'],
        sleep_off_intervention=motion_contract()['sleep_off_intervention'],
        hold_camera=hold_camera_contract(),lifecycle=lifecycle_contract(),strongest_pass=PASS,
        joint_target_writes=3618,acceleration_diagnostics=base.acceleration_contract(CANDIDATE),
        historical_prerequisite='accepted hold/Camera runtime and single-request reconnection design',
        task_scope='one fixture claim through physical execution, C, receipt, retirement and terminal; no learning')
    return value


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


class _PrefixContract:
    MEASUREMENT_COUNT=1023
    SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=1027
    def __getattr__(self,name):return globals()[name] if name in globals() else getattr(hold,name)


PREFIX_CONTRACT=_PrefixContract()
def __getattr__(name):return getattr(hold,name)

"""Artifact/authorization identity only; the approved physical profile is unchanged."""
from pathlib import Path
import hashlib,re
ROOT=Path(__file__).resolve().parents[2]
CANDIDATE='cr12_task_station_lifecycle_m1n2_v1'
MULTI_ROBOT='cr12_task_station_lifecycle_m2n4_baseline_v1'
SHARED='cr12_task_station_lifecycle_m2n4_shared_eval_v1'
from _cr12_demo_spec import PROFILE as DEMO_PROFILE
SPEED_MARGIN='cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2'

def validate_speed_margin_output(path, *, closeout_contract=None,wait_policy=None,normal_watchdog_s=None):
    path=Path(path).resolve()
    from _cr12_failure_closeout_contract import validate_wait_policy
    selected=validate_wait_policy(wait_policy,normal_watchdog_s)
    if selected['wait_policy'] is not None and closeout_contract!='failed_closeout_v1':
        raise ValueError('W5 requires the explicit failed-closeout software contract')
    pattern=(r'\d{8}_cr12_fixed5s_handoff(?:_[a-zA-Z0-9_]+)?' if selected['wait_policy'] else
        r'\d{8}_cr12_handoff_closeout_recovery(?:_[a-zA-Z0-9_]+)?'
        if closeout_contract=='failed_closeout_v1' else r'\d{8}_cr12_shared_speed_margin(?:_[a-zA-Z0-9_]+)?')
    if closeout_contract not in (None,'failed_closeout_v1'):
        raise ValueError('Unknown explicit closeout contract')
    if path.parent!=ROOT/'logs/scan_assignment' or not re.fullmatch(pattern,path.name):
        raise ValueError('Explicit independent speed-margin run group required')
    return path

def validate_shared_output(path):
    path=Path(path).resolve()
    if path.parent!=ROOT/'logs/scan_assignment' or not re.fullmatch(r'\d{8}_cr12_shared_task_evaluation(?:_[a-zA-Z0-9_]+)?',path.name):
        raise ValueError('Explicit independent shared evaluation run group required')
    return path

def validate_multi_robot_output(path):
    path=Path(path).resolve()
    if (path.parent != ROOT/'logs/scan_assignment' or
        not re.fullmatch(r'\d{8}_cr12_(?:multi_robot_baseline|m2_handoff_recovery)(?:_[a-zA-Z0-9_]+)?',path.name)):
        raise ValueError('Explicit local M2 baseline or handoff recovery run group required')
    return path


def is_multi_robot_handoff_group(frozen):
    group=frozen.get('run_group') or {}
    return bool(re.fullmatch(r'\d{8}_cr12_m2_handoff_recovery(?:_[a-zA-Z0-9_]+)?',str(group.get('group_id',''))))

def validate_output(path):
    path=Path(path).resolve()
    if (path.parent != ROOT/'logs/scan_assignment' or
        not re.fullmatch(r'\d{8}_cr12_two_task_recovery(?:_[a-zA-Z0-9_]+)?',path.name)):
        raise ValueError('Explicit local two-task recovery run group required')
    return path

def validate_run_group(frozen,*,candidate_contract):
    group=frozen.get('run_group')
    if group is None:
        if candidate_contract.CANDIDATE in (MULTI_ROBOT,SHARED,SPEED_MARGIN,DEMO_PROFILE):raise ValueError('M2 requires its own authorization run group')
        return candidate_contract.OUTPUT
    multi=candidate_contract.CANDIDATE in (MULTI_ROBOT,SHARED,SPEED_MARGIN,DEMO_PROFILE)
    if candidate_contract.CANDIDATE not in (CANDIDATE,MULTI_ROBOT,SHARED,SPEED_MARGIN,DEMO_PROFILE) or group.get('schema')!=(
            'cr12_shared_speed_margin_run_group_v1' if candidate_contract.CANDIDATE in (SPEED_MARGIN,DEMO_PROFILE) else
            'cr12_shared_evaluation_run_group_v1' if candidate_contract.CANDIDATE==SHARED else 'cr12_multi_robot_run_group_v1' if multi else 'cr12_two_task_run_group_v1'):
        raise ValueError('Run-group identity requires the original explicit N2 profile')
    if candidate_contract.CANDIDATE in (SPEED_MARGIN,DEMO_PROFILE):
        output=validate_speed_margin_output(ROOT/group['output_relative_path'],closeout_contract=frozen.get('closeout_contract'),
            wait_policy=frozen.get('wait_policy'),normal_watchdog_s=frozen.get('normal_watchdog_s'))
    else:
        if frozen.get('closeout_contract') is not None:raise ValueError('Closeout contract requires the explicit speed-margin profile')
        if frozen.get('wait_policy') is not None or frozen.get('normal_watchdog_s') is not None:
            raise ValueError('Explicit wait policy requires the speed-margin profile')
        output=(validate_shared_output if candidate_contract.CANDIDATE==SHARED else validate_multi_robot_output if multi else validate_output)(ROOT/group['output_relative_path'])
    if group.get('group_id')!=output.name:raise ValueError('Run group ID and artifact directory differ')
    auth=group.get('authorization') or {};path=Path(auth['path'])
    if (not path.is_absolute() or hashlib.sha256(path.read_bytes()).hexdigest()!=auth.get('sha256')
        or auth['sha256']!=frozen.get('request_sha256')):
        raise ValueError('Independent run group lacks its exact current authorization')
    return output

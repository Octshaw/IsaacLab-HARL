"""Accepted fixed optical-goal layout, using the existing demo execution contract."""
from pathlib import Path

SELECTION = 'staggered-multidirection-demo'
SCENARIO_ID = 'cr12_shared_task_m2n4_staggered_multidirection_v1'
CONFIG_PATH = Path(__file__).resolve().parent/'configs'/(SCENARIO_ID+'.json')
FILE_SHA256 = '74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3'
GOAL_SHA256 = ('ecd45ef0039de8cbfeea9081612c048e242ef380f670c9ec7b2cbb55c06dd989',
 '2dbd839a753d116210f418ff89d691d20efec8301a313c8015ea9019c3825e37',
 'f0d25c7ddcc3c36cfd937ae9cb927522d04fed7a3b992d0fef1da2d079ca9fc2',
 'fc700148064d4389d5ea89f3ee4f53ae9226386dd8e56d8ea87eb6cfd5444a74')


def contract():
    from _cr12_integrated_demo_profile import CameraCheckContract, CANDIDATE, PLANNING_POLICY
    from _cr12_central_camera_check import MOUNT
    from _cr12_demo_fd_diagnostic import TWIST_REVISION
    from _cr12_camera_mount import RTX_OPTICS
    from _cr12_shared_task_scenario import load_scenario
    selected=CameraCheckContract()
    selected.scenario=load_scenario(profile=CANDIDATE,planning_policy=PLANNING_POLICY,
        root_linear_fd_revision=TWIST_REVISION,camera_mount_selection=MOUNT,
        camera_optics_representation=RTX_OPTICS,layout_selection=SELECTION)
    return selected

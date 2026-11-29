"""Full r1/t1 point positioning, with the frozen R6-E native Force configuration."""
from pathlib import Path

import run_cr12_arm_gravity_comparison as gravity
import run_cr12_force_gravity_comparison as force
from run_cr12_point_positioning import PointRuntime
from run_cr12_pure_position import GROUP as R6B, pure_fixture

GROUP=R6B.parent/'s2_b_r6_f_native_force_full_positioning'
ENTRY=R6B/'launch01/frozen.json'
CANDIDATE=force.GROUP/'controlled'
EXPERIMENT='S2_B_R6_F_FORCE_FULL_POSITIONING'

class ForcePointRuntime(gravity.ArmGravityReadback,PointRuntime):
    """Read covered link flags before PointRuntime binds the first actual source."""

def selected(f):
    old=gravity.load(ENTRY)
    tested=gravity.load(CANDIDATE/'attempt_01/loaded_candidate.json')
    assert f['local_experiment']==EXPERIMENT and f['standard_servo']==f['servo_config']==tested['servo']==gravity.load(force.CONFIG)
    assert f['gravity_candidate']==tested['gravity_candidate']
    for k in ('initial','scenario','limits','local_speed','asset_sha256','positioning_contract'):
        assert f[k]==old[k]
    c=pure_fixture()
    assert c.scenario.positioning_contract==f['positioning_contract'] and c.speed==tested['speed']==f['local_speed']
    c.servo_settings=tested['servo']
    return gravity.with_arm_gravity_disabled(c)

def prepare(folder):
    f=gravity.load(ENTRY)
    tested=gravity.load(CANDIDATE/'attempt_01/loaded_candidate.json')
    f.update(local_experiment=EXPERIMENT,classification='CONTROLLED_R1_T1_NATIVE_FORCE',
             test=dict(kind='FULL_POINT_POSITIONING',robot=1,task=1,entry_source=6683),
             servo_config=tested['servo'],standard_servo=tested['servo'],gravity_candidate=tested['gravity_candidate'],
             run_group=dict(output_relative_path=folder.relative_to(gravity.ROOT).as_posix()))
    scripts=Path(__file__).parent
    for p in [ENTRY,Path(__file__),force.CONFIG,gravity.CONFIG,CANDIDATE/'attempt_01/loaded_candidate.json',
              *[scripts/(n+'.py') for n in ('_cr12_formal_servo','_cr12_multi_robot_numeric_review','review_cr12_formal_servo',
                  'run_cr12_arm_gravity_comparison','run_cr12_force_gravity_comparison','review_cr12_bounded_motion',
                  '_cr12_reselected_control','_cr12_demo_reference','_cr12_multi_robot_control')]]:
        f['direct_input_sha256'][p.resolve().relative_to(gravity.ROOT).as_posix()]=gravity.digest(p)
    gravity.verify_inputs(f);selected(f)
    folder.mkdir(parents=True,exist_ok=False)
    gravity.c6.camera.atomic_compact_json(folder/'frozen.json',f)

if __name__=='__main__':
    gravity.main(group=GROUP,freeze=prepare,select=selected,runtime_type=ForcePointRuntime)

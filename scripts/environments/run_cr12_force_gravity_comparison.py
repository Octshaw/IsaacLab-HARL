"""Single local R6-E candidate, with the R6-D gravity scope and recorded targets."""
from pathlib import Path
import numpy as np

import run_cr12_arm_gravity_comparison as d
from _cr12_formal_servo import NATIVE_FORCE

ROOT=d.ROOT
HISTORY=d.GROUP/'controlled'
GROUP=d.GROUP.parent/'s2_b_r6_e_native_force_gravity_disabled'
CONFIG=Path(__file__).with_name('configs')/(NATIVE_FORCE+'.json')
C1=GROUP.parent/'20261124_cr12_phys_r8_full_arm/01_c1_screen'
EXPERIMENT='S2_B_R6_E_NATIVE_FORCE_GRAVITY_DISABLED'
load=d.load

class FrozenMotion(d.FrozenMotion):
    reference_folder=HISTORY

class ForceGravityRuntime(d.GravityRuntime):
    motion_class=FrozenMotion

def selected(f):
    old=load(HISTORY/'frozen.json')
    cfg=load(CONFIG)
    assert f['local_experiment']==EXPERIMENT and cfg==f['servo_config']==f['standard_servo']
    for k in ('initial','limits','scenario','local_speed','gravity_candidate','reference_sha256','asset_sha256'):
        assert f[k]==old[k]
    assert f['test']==dict(kind='T1_T2',gain_source='mounted_C1',drive_type='force')
    history=load(C1/'frozen.json')['settings']
    measured=load(C1/'attempt_01/r8_response.json')
    assert measured['native_parameter_match'] and measured['arm']=='C1'
    for k,getter in [('kp','get_dof_stiffnesses'),('kd','get_dof_dampings')]:
        assert cfg[k]==history[k]==measured['joints'][getter]
    assert cfg['kp'][3]==300 and cfg['identity']==NATIVE_FORCE and cfg['drive_type']=='force'
    base=old['servo_config']
    for k in ('joint_names','effort_limit','max_velocity_rad_s','actual_speed_guard_rad_s','external_effort',
              'physical_gravity','reference_acceleration_rad_s2','reference_limit_deg_s'):
        assert cfg[k]==base[k]
    assert d.references(HISTORY)[2]==old['reference_sha256']
    c=d.c6.pure_fixture()
    assert c.speed==old['local_speed']
    c.servo_settings=cfg
    return d.with_arm_gravity_disabled(c)

def prepare(folder):
    f=load(HISTORY/'frozen.json')
    cfg=load(CONFIG)
    f.update(local_experiment=EXPERIMENT,classification='PARKED_FORCE_ARM_LINK_GRAVITY_COMPARISON',
             test=dict(kind='T1_T2',gain_source='mounted_C1',drive_type='force'),
             servo_config=cfg,standard_servo=cfg,run_group=dict(output_relative_path=folder.relative_to(ROOT).as_posix()))
    scripts=Path(__file__).parent
    for p in [Path(__file__),CONFIG,C1/'frozen.json',C1/'attempt_01/r8_response.json',
              HISTORY/'frozen.json',HISTORY/'paired.npz',HISTORY/'response.json',
              scripts/'_cr12_formal_servo.py',scripts/'run_cr12_arm_gravity_comparison.py',scripts/'review_cr12_bounded_motion.py']:
        f['direct_input_sha256'][p.resolve().relative_to(ROOT).as_posix()]=d.digest(p)
    d.verify_inputs(f)
    selected(f)
    folder.mkdir(parents=True,exist_ok=False)
    d.c6.camera.atomic_compact_json(folder/'frozen.json',f)

if __name__=='__main__':
    d.main(group=GROUP,freeze=prepare,select=selected,runtime_type=ForceGravityRuntime)

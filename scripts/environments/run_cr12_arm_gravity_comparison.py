"""Scoped R6-D response. Select joint children on the stopped composed Stage only."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import run_cr12_acceleration_tuning as c6
from _cr12_bounded_motion import LocalMotion
from _cr12_m2_a_representative import verify_inputs

ROOT=c6.camera.ROOT
GROUP=c6.GROUP.parent/'s2_b_r6_d_arm_gravity_disabled_comparison'
HISTORY=c6.GROUP/'w24_z15'
CONFIG=Path(__file__).with_name('configs')/'cr12_r6d_arm_link_gravity_disabled_v1.json'
EXPERIMENT='S2_B_R6_D_ARM_LINK_GRAVITY'
ATTR='physxRigidBody:disableGravity'

def load(p):
    return json.loads(p.read_bytes())

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def references(folder=HISTORY):
    with np.load(folder/'paired.npz') as archive:
        q,v=(np.ascontiguousarray(archive[k],dtype='<f4') for k in ('q_ref','dq_ref'))
        np.testing.assert_array_equal(archive['k'],np.arange(1,541))
    assert q.shape==v.shape==(540,6)
    sha=hashlib.sha256(q.tobytes()+v.tobytes()).hexdigest()
    assert sha==load(folder/'response.json')['consumed_ref_sha256']
    return q,v,sha

class FrozenMotion(LocalMotion):
    reference_folder=HISTORY
    def __init__(self,initial,speed):
        super().__init__(initial,speed)
        self.qrows,self.vrows,self.sha=references(self.reference_folder)
        self.warm=self.b_end=0
        self.total=len(self.qrows)

    def at(self,n):
        row=super().at(n)
        if not 0<=n<=self.total:raise IndexError(n)
        row['q'],row['v']=self.qrows[max(0,n-1)],self.vrows[max(0,n-1)]
        if 240<n<=480:
            row['a']=c6.AMPLITUDE*(2*np.pi)**2*np.cos(2*np.pi*(n-240)/120)
        return row

from _cr12_arm_link_gravity import apply_gravity, native_readback, selection

def selected(f):
    old=load(HISTORY/'frozen.json')
    cfg=load(CONFIG)
    assert f['local_experiment']==EXPERIMENT and f['gravity_candidate']==cfg
    for k in ('initial','servo_config','standard_servo','test','asset_sha256','local_speed','limits','scenario'):
        assert f[k]==old[k]
    c=c6.tuning_fixture(f)
    assert c.servo_settings==f['servo_config'] and c.servo_settings['kp']==[cfg['stiffness']]*6
    assert c.servo_settings['kd']==[cfg['damping']]*6 and c.servo_settings['effort_limit']==cfg['effort_limits_Nm']
    assert f['reference_sha256']==references()[2]
    return with_arm_gravity_disabled(c)

def with_arm_gravity_disabled(c):
    original=c.apply_c1
    def apply(stage,team,runtime):
        result=original(stage,team,runtime)
        assert not runtime._armed and runtime.sim_view is None
        runtime.gravity_usd=apply_gravity(stage,team)
        c6.camera.atomic_compact_json(runtime.folder/'gravity_usd.json',runtime.gravity_usd)
        return result
    c.apply_c1=apply
    return c

class ArmGravityReadback:
    def _initialize_team(self,demo):
        super()._initialize_team(demo)
        receipt=native_readback(self)
        c6.camera.atomic_compact_json(self.folder/'gravity_native.json',receipt)
        self.event('r6d_gravity_admitted',**receipt)

class GravityRuntime(ArmGravityReadback,c6.ResponseRuntime):
    motion_class=FrozenMotion
    def __init__(self,**kw):
        c6.PointRuntime.__init__(self,**kw)
        self.motion=self.motion_class(self.initial,self.profile.speed)

def prepare(folder):
    f=load(HISTORY/'frozen.json')
    f.update(local_experiment=EXPERIMENT,classification='PARKED_ARM_LINK_GRAVITY_COMPARISON',
             gravity_candidate=load(CONFIG),reference_sha256=references()[2],
             run_group=dict(output_relative_path=folder.relative_to(ROOT).as_posix()))
    for p in [Path(__file__),CONFIG,HISTORY/'frozen.json',HISTORY/'paired.npz',HISTORY/'response.json',
              Path(__file__).with_name('review_cr12_bounded_motion.py')]:
        f['direct_input_sha256'][p.resolve().relative_to(ROOT).as_posix()]=digest(p)
    verify_inputs(f);selected(f)
    folder.mkdir(parents=True,exist_ok=False)
    c6.camera.atomic_compact_json(folder/'frozen.json',f)

def main(*,group=GROUP,freeze=prepare,select=selected,runtime_type=GravityRuntime):
    p=argparse.ArgumentParser()
    p.add_argument('--prepare');p.add_argument('--launch');p.add_argument('--child',type=Path)
    a=p.parse_args()
    if a.prepare:return freeze(group/a.prepare)
    folder=a.child or group/a.launch
    f=load(folder/('preflight.json' if a.child else 'frozen.json'))
    verify_inputs(f);c=select(f)
    if a.child:
        c6.camera.atomic_compact_json(folder/'loaded_candidate.json',dict(servo=c.servo_settings,speed=c.speed,
            asset_sha256=f['asset_sha256'],test=f['test'],factory=runtime_type.__name__,gravity_candidate=f['gravity_candidate'],
            positioning_contract=c.scenario.positioning_contract))
        c6.camera.child(folder,selected_contract=c,isolated_runtime=runtime_type)
    else:
        assert load(folder/'cpu.json')['passed'] and not (folder/'attempt_01').exists()
        import inspect
        prior=sum(load(p)['elapsed_s'] for p in group.glob('*/attempt_01/owner.json'))
        c6.camera.run_owned(f,folder/'attempt_01',prior,Path(inspect.getfile(runtime_type)).resolve(),f['limits']['owned_tree_s'])

if __name__=='__main__':main()

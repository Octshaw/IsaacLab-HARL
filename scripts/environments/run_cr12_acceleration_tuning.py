"""Parked CR12 gain response using the existing pure-native target owner."""
import argparse
import json
import hashlib
from pathlib import Path

import numpy as np

from _cr12_bounded_motion import LocalMotion, duration
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_fixture import initial_station
from _cr12_surface_contract import POINT_INPUT, natural_record
from run_cr12_pure_position import CONFIG, GROUP as R6B, HORIZON, PointRuntime, camera, pc, pure_fixture
from run_cr12_full_arm_tuning import official_wave, GAIN_SOURCE

GROUP=R6B.parent/'s2_b_r6_c_native_acceleration_gain_tuning'
EXPERIMENT='S2_B_R6_C_GAIN_RESPONSE'
HOLD=240
PERIOD=120
RETURN_HOLD=60
AMPLITUDE=np.array([0.,.012,.014,0.,0.,0.])

def tuning_fixture(f):
    c=pure_fixture()
    w=float(f['test']['omega_rad_s'])
    z=float(f['test']['zeta'])
    if not (np.isfinite([w,z]).all() and min(w,z)>0):
        raise ValueError('Invalid nominal gain design')
    c.servo_settings=dict(c.servo_settings,kp=[w*w]*6,kd=[2*z*w]*6)
    return c

class ResponseMotion(LocalMotion):
    def __init__(self,initial,speed):
        super().__init__(initial,speed)
        self.kind=initial['response_test']
        self.wave=official_wave(self.q0+AMPLITUDE,AMPLITUDE,PERIOD*pc.DT)
        self.warm=self.b_end=0
        self.total=HOLD+2*PERIOD+RETURN_HOLD if self.kind=='T1_T2' else self.joint_steps+120
        if self.kind not in ('T1_T2','T3'):raise ValueError('Unknown response test')

    def at(self,n):
        row=super().at(n)
        if self.kind=='T1_T2':
            k=max(0,min(2*PERIOD,n-HOLD))
            t=k*pc.DT
            row['q'],row['v']=self.wave[0](t),self.wave[1](t)
            row['a']=(AMPLITUDE*(2*np.pi/(PERIOD*pc.DT))**2*np.cos(2*np.pi*k/PERIOD)
                      if HOLD<n<=HOLD+2*PERIOD else np.zeros(6))
        return row

class ResponseRuntime(PointRuntime):
    def __init__(self,**kw):
        super().__init__(**kw)
        self.motion=ResponseMotion(self.initial,self.profile.speed)
    def observation_complete(self,samples):
        return self.submitted==self.motion.total

def verify(f):
    c=tuning_fixture(f)
    assert f['local_experiment']==EXPERIMENT and f['standard_servo']==f['servo_config']==c.servo_settings
    assert f['local_speed']==c.speed and f['limits']==c.LIMITS and f['normal_watchdog_s']==8.
    assert c.LIMITS['soft_resource_wall'] and f['initial']['response_test']==f['test']['kind']
    if c.scenario.world_goal(f['initial']['task_id']).shape!=(4,4):
        raise ValueError('Local task identity cannot resolve the inherited scene goal')
    return c

def prepare(folder,w,z,kind):
    hist=json.loads((R6B/'launch01/frozen.json').read_bytes())['initial']
    f=natural_record(POINT_INPUT,folder,HORIZON,3600,3720)
    f['test']=dict(omega_rad_s=w,zeta=z,kind=kind)
    c=tuning_fixture(f)
    q=np.asarray(hist['q'])
    def parked(r):
        carrier=se2_pose(*initial_station(r,scenario=c.scenario))
        base=carrier@np.asarray(hist['mount'])
        return dict(q=q.tolist(),dq=[0.]*6,q_target=q.tolist(),v_target=[0.]*6,
                    root=base.tolist(),carrier=carrier.tolist(),source_agv=base.tolist(),
                    root_com_twist=[0.]*6,standard_servo=True)
    # The multi-axis segment is a prefix of the existing geometric joint arc, at the open parking station.
    end=q if kind=='T1_T2' else q+.25*(np.array(hist['joint_endpoint'])-q)
    init=dict(parked(1),robot_id=1,task_id=hist['task_id'],parked_peers=[parked(0),None,parked(2)],response_test=kind,
              source_posture='R6B source 6683 transport posture; standard scene parking positions; STOPPED at rest',
              joint_endpoint=end.tolist(),segments=['A'],mount=hist['mount'],offset=[0.]*3,yaw=0.,
              waypoint_observation=dict(initial_hold_steps=0,expected_play_s=2400))
    f.pop('c1_experiment',None)
    f.update(local_experiment=EXPERIMENT,initial=init,mode='bounded_motion',classification='PARKED_GAIN_RESPONSE',
             standard_servo=c.servo_settings,servo_config=c.servo_settings,local_speed=c.speed)
    for p in [CONFIG,Path(__file__),GAIN_SOURCE,*[Path(__file__).with_name(n+'.py') for n in
            ('run_cr12_full_arm_tuning','run_cr12_pure_position','run_cr12_point_positioning','run_cr12_waypoint_observation',
             'run_cr12_isolated_camera','run_cr12_bounded_motion','_cr12_native_position_servo','_cr12_workpiece_pairs',
             '_cr12_formal_servo','review_cr12_bounded_motion','analyze_cr12_surface_domain')]]:
        p=p.resolve()
        key=p.relative_to(camera.ROOT).as_posix() if p.is_relative_to(camera.ROOT) else str(p)
        f['direct_input_sha256'][key]=hashlib.sha256(p.read_bytes()).hexdigest()
    folder.mkdir(parents=True,exist_ok=False)
    camera.atomic_compact_json(folder/'frozen.json',f)
    verify(f)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--prepare');p.add_argument('--omega',type=float);p.add_argument('--zeta',type=float,default=1.)
    p.add_argument('--kind',choices=['T1_T2','T3'],default='T1_T2');p.add_argument('--launch');p.add_argument('--child',type=Path)
    a=p.parse_args()
    if a.prepare:
        prepare(GROUP/a.prepare,a.omega,a.zeta,a.kind)
        return
    folder=a.child or GROUP/a.launch
    f=json.loads((folder/('preflight.json' if a.child else 'frozen.json')).read_bytes())
    c=verify(f)
    if a.child:
        camera.atomic_compact_json(folder/'loaded_candidate.json',dict(servo=c.servo_settings,speed=c.speed,
            asset_sha256=f['asset_sha256'],test=f['test'],factory='ResponseRuntime'))
        camera.child(folder,selected_contract=c,isolated_runtime=ResponseRuntime)
    else:
        from _cr12_m2_a_representative import verify_inputs
        verify_inputs(f)
        assert json.loads((folder/'cpu.json').read_bytes())['passed'] and not (folder/'attempt_01').exists()
        prior=sum(json.loads(v.read_bytes())['elapsed_s'] for v in GROUP.glob('*/attempt_01/owner.json'))
        camera.run_owned(f,folder/'attempt_01',prior,Path(__file__).resolve(),f['limits']['owned_tree_s'])

if __name__=='__main__':main()

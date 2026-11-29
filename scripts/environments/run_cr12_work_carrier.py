"""One controlled nonzero-posture continuation from station t2 to t1."""
import argparse
import json
from pathlib import Path

import numpy as np

from _cr12_point_to_point import peer_disks
from _cr12_surface_contract import R5B, SurfaceContract
from _cr12_task_station_planar_contract import _packet, compile_trajectory, response_metrics, station_metrics
from run_cr12_bounded_motion import MotionRuntime, camera, pc
from _cr12_speed_integration import work_for

EXPERIMENT='S2_B_R5_B_CARRIER'
WARM=24
PARK=120


def fixture(horizon):
    c=SurfaceContract(horizon,task_wall=3600,owned_wall=3720,input_path=R5B)
    c.speed=dict(work_for(c.scenario,1),robot_ids=[0,1,2])
    return c


def compile_leg(scene,samples):
    return compile_trajectory(samples[1],profile=scene.profile,scenario=scene,robot_id=1,task_id=1,
                              first_route=False,planning_policy=scene.planning_policy,
                              peer_footprints=peer_disks(samples,1))


class CarrierMotion:
    def __init__(self,initial):
        self.q=np.asarray(initial['joint_endpoint'])
        self.start=np.asarray(initial['carrier'])
        self.plan=None
        self.warm=WARM
        self.has_carrier=True
        self.joint_steps=0
        self.b_end=WARM
        self.total=WARM+1

    def bind(self,plan):
        if self.plan is not None:
            raise ValueError('Carrier route was already compiled')
        self.plan=plan
        self.b_end=self.warm+plan['target_count']
        self.total=self.b_end+PARK

    def sends_carrier(self,n):
        return self.plan is not None and self.warm<n<=self.b_end

    def at(self,n):
        if n<=self.warm:
            pose=self.start
            packet=_packet(pose).astype(np.float32)
        else:
            i=min(n-self.warm-1,self.plan['target_count']-1)
            pose=self.plan['C'][i]
            packet=self.plan['targets_xyzw'][i]
        return dict(q=self.q,v=np.zeros(6),a=np.zeros(6),carrier=pose,packet=packet,
                    phase='INITIAL_HOLD' if n<=self.warm else 'B')


class CarrierRuntime(MotionRuntime):
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self.motion=CarrierMotion(self.initial)
        self.baseline=None
        self.stop_sample=None

    def observation_complete(self,samples):
        s=samples[1]
        n=self.submitted
        if n==WARM:
            plan=compile_leg(self.scenario,samples)
            if self.slots[1].previous is None or plan['point_to_point']['selection']!=self.initial['route_selection']:
                raise ValueError('Actual continuation route differs from the screened route')
            self.motion.bind(plan)
            if self.motion.total+1>self.profile.SOURCE_LIMIT:
                raise ValueError('Compiled continuation exceeds frozen source budget')
            self.baseline=s
            self.event('r5b_carrier_route',clock=s['clock'],metrics=plan['metrics'],route=plan['point_to_point'],
                       quantization=plan['quantization'],fixed_q=self.motion.q)
        elif self.baseline is not None and n>WARM:
            plan=self.motion.plan
            row=n-WARM
            if row<=plan['target_count']:
                result=response_metrics(self.baseline,self.slots[1].previous,s,row=row,plan=plan)
                if result['failures']:
                    raise ValueError(str(result['failures']))
                if row==plan['target_count']:
                    self.stop_sample=s
            else:
                for current,stopped in [(s['carrier']['pose'],self.stop_sample['carrier']['pose']),
                                        (s['body_poses']['agv'],self.stop_sample['body_poses']['agv'])]:
                    pos,angle=pc.pose_error(current,stopped)
                    if pos>50e-6 or angle>.001:
                        raise ValueError(f'No-submission parking drift {pos} m, {angle} rad')
                result=station_metrics(s['body_poses']['agv'],plan['station'],profile=self.scenario.profile,
                                       scenario=self.scenario,robot_id=1,task_id=1)
                if result['failures']:
                    raise ValueError(str(result['failures']))
            if row==plan['target_count'] or n==self.motion.total:
                self.event('r5b_carrier_stop',clock=s['clock'],row=row,station=plan['station'],
                           carrier_twist=s['carrier']['link_velocity_w'],root_twist=s['root_link_velocity_w'],
                           dq=s['dq'],q=s['q'],no_submission_intervals=n-self.motion.b_end)
        return False


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--child',type=Path,required=True)
    dest=parser.parse_args().child
    f=json.loads((dest/'preflight.json').read_bytes())
    c=fixture(f['scenario']['horizon'])
    if f['local_experiment']!=EXPERIMENT or c.servo_settings!=f['servo_config'] or c.speed!=f['local_speed'] or c.LIMITS!=f['limits']:
        raise ValueError('R5-B Carrier child inputs differ from freeze')
    camera.atomic_compact_json(dest/'loaded_candidate.json',dict(servo=c.servo_settings,speed=c.speed,scenario=c.scenario.identity()))
    camera.child(dest,selected_contract=c,isolated_runtime=CarrierRuntime)

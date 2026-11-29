"""One stationary r2/t3 positioning request. No carrier command or business owner."""
import argparse
import json
from pathlib import Path

import numpy as np

from _cr12_bounded_motion import LocalMotion
from _cr12_demo_reference import POINT_TO_POINT
from _cr12_reselected_control import ActualStartReference
from _cr12_speed_integration import work_for
from _cr12_standard_joint_servo import reference as joint_reference
from _cr12_surface_contract import POINT_INPUT, SurfaceContract
from run_cr12_waypoint_observation import WaypointRuntime, camera, pc

EXPERIMENT='S2_B_R5_B_R2_POINT_TO_POINT'
HORIZON=2100  # source capacity; segment timeout follows the actual reference, independently.


def fixture():
    c=SurfaceContract(HORIZON,task_wall=3600,owned_wall=3720,input_path=POINT_INPUT)
    c.speed=dict(work_for(c.scenario,2),robot_ids=[0,1,2])
    return c


class PointMotion(LocalMotion):
    def bind(self,sample,model,scenario,robot,task,limits):
        self.positioning_contract=scenario.positioning_contract
        self.segment=ActualStartReference(sample,scenario.world_goal(task),model,limits,
                                          scenario.endpoint_seeds[robot,task],scenario=scenario,robot=robot)
        self.joint_steps=self.segment.arc_steps
        self.total=self.segment.total_steps
        self.q0=self.segment.q0
        self.dq=self.segment.q1-self.q0
        return self.segment.record()

    def at(self,n):
        row=super().at(n)
        row['q'],row['v']=joint_reference(self.segment,n)
        return row


class PointRuntime(WaypointRuntime):
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self.motion=PointMotion(self.initial,self.profile.speed)

    def after_outer_update(self,outer):
        super().after_outer_update(outer)
        if self._initial_post is not None and not self.camera_initialized:
            self.camera_initial_started=self._now()
            off=self.camera_team.initialize_off(self.sim_view,now=self._now,per_camera_seconds=30.)
            self.camera_initialized=True
            self.camera_init_returns=1
            self.event('m2_camera_initialized_off',evidence=off,isolation=self.camera_team.isolation)

    def observation_complete(self,samples):
        if self.submitted==0:
            sample=samples[self.scan_robot]
            record=self.motion.bind(sample,self.context['robots'][self.scan_robot]['model'],self.scenario,
                                    self.scan_robot,self.initial['task_id'],self.slots[self.scan_robot].adapter.controller.limits)
            self.event('point_reference_bound',positioning_contract=self.motion.positioning_contract,
                       clock=sample['clock'],source_ref=self.slots[self.scan_robot].source_ref,segment=record,
                       dq=sample['dq'],carrier=sample['carrier']['pose'],limits=self.slots[self.scan_robot].adapter.controller.limits)
        return super().observation_complete(samples)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--child',type=Path,required=True)
    folder=parser.parse_args().child
    f=json.loads((folder/'preflight.json').read_bytes())
    c=fixture()
    if (f['positioning_contract']!=c.scenario.positioning_contract or f['local_experiment']!=EXPERIMENT
            or f['servo_config']!=c.servo_settings or f['local_speed']!=c.speed or f['limits']!=c.LIMITS):
        raise ValueError('Point positioning fixture differs from freeze')
    camera.atomic_compact_json(folder/'loaded_candidate.json',dict(positioning_contract=POINT_TO_POINT,
        servo=c.servo_settings,speed=c.speed,asset_sha256=f['asset_sha256'],surface_input=c.input_path.name))
    camera.child(folder,selected_contract=c,isolated_runtime=PointRuntime)

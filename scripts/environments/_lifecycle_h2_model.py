"""A small position-progress executor, not a CR12/native dynamics simulator.

Tasks and ownership come only from the lifecycle bridge. This module owns only
positions, per-attempt progress, and modeled stop/OFF/drain state.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np


CONFIG_PATH=Path(__file__).resolve().parent/'configs/lifecycle_h2_model_v1.json'


def load_config(path=CONFIG_PATH):
    from _cr12_shared_task_scenario import load_scenario,GOAL_SHA256
    from _cr12_pose_control import pose_to_wxyz
    config=json.loads(Path(path).read_text(encoding='utf-8'))
    scenario=load_scenario()
    raw=json.loads(scenario.raw.decode('utf-8-sig'))
    config['scenario_source_sha256']=scenario.file_sha256
    config['initial_positions']=[np.asarray(r['initial_scanner_world_transform'])[:3,3].tolist()
        for r in raw['robots']]
    config['initial_quaternions']=[pose_to_wxyz(np.asarray(r['initial_scanner_world_transform']))[1].tolist()
        for r in raw['robots']]
    config['feasible_pairs']=[[scenario.legal_pair(r,t) for t in config['task_ids']]
        for r in config['robot_ids']]
    config['task_goals']={str(t):dict(goal_id=f'shared_t{t}',goal_sha256=GOAL_SHA256[t],
        world_goal=scenario.world_goal(t).tolist(),position=scenario.world_goal(t)[:3,3].tolist(),
        quaternion_wxyz=pose_to_wxyz(scenario.world_goal(t))[1].tolist())
        for t in config['task_ids']}
    distances=[]
    for r,initial in enumerate(config['initial_positions']):
        destinations=[config['task_goals'][str(t)]['position'] for t in scenario.legal_tasks(r)]
        distances.extend(float(np.linalg.norm(np.array(a)-b)) for a in [initial,*destinations] for b in destinations)
    longest=max(distances);dt=config['model_dt_s']
    travel=math.ceil(longest/config['position_speed_mps']/dt)*dt
    failures=config['max_attempts_per_pair']  # Only one predeclared pair can stall.
    shutdown=(config['stop_ack_steps']+config['operation_drain_steps'])*dt
    config['horizon_basis']=dict(max_model_trip_m=longest,max_rounded_trip_s=travel,
        max_failed_attempts=failures,successful_tasks=4,
        conservative_serial_s=(4+failures)*(travel+shutdown)
            +failures*(config['stall_confirm_s']+config['retry_cooldown_s']))
    config['horizon_steps']=round(config['evaluation_horizon_s']/dt)
    payload=json.dumps(config,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    config['config_id']=hashlib.sha256(payload).hexdigest()
    return config


@dataclass
class PositionAttempt:
    binding: object
    goal: np.ndarray
    remaining: float
    phase: str='WORKING'
    active_steps: int=0
    stagnant_steps: int=0
    actuator_enabled: bool=True
    inflight_operations: int=1
    acquisition_off: bool=False
    stall_confirmed: bool=False
    stop_reason: str|None=None
    stop_steps: int=0
    teardown_reported: bool=False

    @property
    def handoff_ready(self):
        return (self.phase=='READY' and not self.actuator_enabled
            and self.inflight_operations==0 and self.acquisition_off)

    def state(self):
        return dict(stopped=not self.actuator_enabled,off=self.acquisition_off,
            inflight=self.inflight_operations,handoff_safe=self.handoff_ready)


class PairDisturbance:
    """Pair/time/phase only. It never receives a method or recovery decision."""
    def __init__(self,config,case,emit):
        self.config=config;self.case=case;self.emit=emit
        self.start_step=None;self.end_reported=False

    def update_clock(self,step):
        if (self.case=='short_pause' and self.start_step is not None and not self.end_reported
                and step-self.start_step>=round(self.config['injection']['short_pause_s']/self.config['model_dt_s'])):
            self.end_reported=True
            self.emit('InjectionEnd',robot_id=self.config['injection']['robot_id'],
                task_id=self.config['injection']['task_id'],reason='fixed_pause_duration_elapsed')

    def blocks(self,robot,attempt,step):
        rule=self.config['injection'];dt=self.config['model_dt_s']
        if self.case=='no_disturbance' or (robot,attempt.binding.task_id)!=(rule['robot_id'],rule['task_id']):
            return False
        if self.start_step is None and attempt.active_steps>=round(rule['after_active_s']/dt):
            self.start_step=step
            self.emit('InjectionStart',robot_id=robot,task_id=attempt.binding.task_id,
                attempt_id=attempt.binding.attempt_id,phase=attempt.phase,
                ends_after_s=rule['short_pause_s'] if self.case=='short_pause' else None)
        if self.start_step is None:return False
        if self.case=='persistent_stall':return True
        return step-self.start_step<round(rule['short_pause_s']/dt)

    def final_status(self):
        return dict(start_step=self.start_step,ended=self.end_reported,
            rule_still_active=self.case=='persistent_stall' and self.start_step is not None,
            end_reason=('fixed_pause_duration_elapsed' if self.end_reported else
                'not_injected' if self.start_step is None else 'persistent_through_evaluation_window'))


class PositionExecutionModel:
    def __init__(self,config,case,emit):
        self.config=config;self.emit=emit;self.positions=np.array(config['initial_positions'],dtype=float)
        self.attempts=[None,None]
        self.pair_attempts=np.zeros((2,4),dtype=int)
        self.cooldown_until=np.zeros((2,4),dtype=int)
        self.disturbance=PairDisturbance(config,case,emit)

    def start(self,binding):
        r=binding.robot_id;t=binding.task_id
        if self.attempts[r] is not None:raise RuntimeError('Model still has an unretired attempt')
        goal=np.array(self.config['task_goals'][str(t)]['position'],dtype=float)
        self.attempts[r]=PositionAttempt(binding,goal,float(np.linalg.norm(goal-self.positions[r])))
        self.pair_attempts[r,t]+=1

    def eligible_pairs(self,step):
        return (np.array(self.config['feasible_pairs'],dtype=bool)
            & (self.pair_attempts<self.config['max_attempts_per_pair']) & (step>=self.cooldown_until))

    def problem(self):
        import torch
        goals=np.array([self.config['task_goals'][str(t)]['position'] for t in range(4)])
        f=lambda x:torch.tensor(x,dtype=torch.float32,device='cpu')
        b=lambda x:torch.tensor(x,dtype=torch.bool,device='cpu')
        # These are explicitly model geometry inputs to the existing proposal
        # contract. No field purports to be a native source or a Camera result.
        return dict(num_envs=1,num_agents=2,num_viewpoints=4,agent_names=('cr12_0','cr12_1'),
            viewpoint_ids=(0,1,2,3),base_pos=f([self.positions.tolist()]),base_yaw=f([[0.,0.]]),
            scanner_pos=f([self.positions.tolist()]),scanner_quat=f([self.config['initial_quaternions']]),
            viewpoint_pos=f([goals.tolist()]),viewpoint_quat=f([[self.config['task_goals'][str(t)]['quaternion_wxyz'] for t in range(4)]]),
            arm_reach=f([1.,1.]),scanner_min_range=f([0.,0.]),scanner_max_range=f([10.,10.]),
            scanner_fov_deg=f([180.,180.]),feasible_mask=b([self.config['feasible_pairs']]),
            cost_matrix=f([np.linalg.norm(self.positions[:,None,:]-goals[None,:,:],axis=2).tolist()]))

    def _stop(self,attempt,reason):
        attempt.phase='STOPPING';attempt.stop_reason=reason;attempt.stop_steps=0

    def advance(self,step):
        """Step the plant, then detect stagnation from ordinary progress only."""
        dt=self.config['model_dt_s'];self.disturbance.update_clock(step)
        for r,attempt in enumerate(self.attempts):
            if attempt is None:continue
            before=attempt.remaining;was_working=attempt.phase=='WORKING'
            if was_working:
                blocked=self.disturbance.blocks(r,attempt,step)
                if not blocked:
                    delta=attempt.goal-self.positions[r];distance=float(np.linalg.norm(delta))
                    move=self.config['position_speed_mps']*dt
                    self.positions[r]=(attempt.goal.copy() if distance<=move
                        else self.positions[r]+delta*(move/distance))
                attempt.active_steps+=1
                attempt.remaining=float(np.linalg.norm(attempt.goal-self.positions[r]))
                if attempt.remaining==0.:self._stop(attempt,'completed')
            elif attempt.phase=='STOPPING':
                attempt.stop_steps+=1
                if attempt.stop_steps>=self.config['stop_ack_steps']:
                    attempt.actuator_enabled=False
                if attempt.stop_steps>=self.config['stop_ack_steps']+self.config['operation_drain_steps']:
                    attempt.inflight_operations=0;attempt.acquisition_off=True;attempt.phase='READY'
            progress_expected=attempt.phase=='WORKING'
            # The detector consumes only phase and measured error reduction,
            # never the injector's case/blocked/start/end fields.
            if progress_expected:
                attempt.stagnant_steps=(attempt.stagnant_steps+1
                    if before-attempt.remaining<=self.config['progress_epsilon_m'] else 0)
            else:attempt.stagnant_steps=0
            fields=dict(robot_id=r,task_id=attempt.binding.task_id,attempt_id=attempt.binding.attempt_id)
            self.emit('Progress',**fields,phase=attempt.phase,position=self.positions[r].tolist(),
                remaining_work=attempt.remaining,progress_expected=progress_expected,
                stagnant_s=attempt.stagnant_steps*dt,model_state=attempt.state())
            if progress_expected and attempt.stagnant_steps>=round(self.config['stall_confirm_s']/dt):
                attempt.stall_confirmed=True
                self.emit('FailureConfirmed',**fields,reason='observed_position_no_progress',
                    phase=attempt.phase,remaining_work=attempt.remaining,
                    no_progress_s=attempt.stagnant_steps*dt)
                self._stop(attempt,'cancelled')
            if attempt.handoff_ready and not attempt.teardown_reported:
                self.emit('TeardownComplete',**fields,reason=attempt.stop_reason,model_state=attempt.state())
                attempt.teardown_reported=True

    def retire(self,robot,step,outcome):
        attempt=self.attempts[robot]
        if attempt is None or not attempt.handoff_ready:raise RuntimeError('Model retirement before stop/OFF/drain')
        if outcome=='cancelled':
            self.cooldown_until[robot,attempt.binding.task_id]=step+round(
                self.config['retry_cooldown_s']/self.config['model_dt_s'])
        self.attempts[robot]=None

    def feedback(self,step,feedback_type):
        dt=self.config['model_dt_s'];rows={}
        for r,attempt in enumerate(self.attempts):
            if attempt is None:
                rows[r]=feedback_type(binding=None,step=step,time_s=round(step*dt,10),phase='IDLE',
                    remaining_work=0.,progress_expected=False,actuator_enabled=False,
                    inflight_operations=0,acquisition_off=True,stall_confirmed=False)
            else:
                rows[r]=feedback_type(binding=attempt.binding,step=step,time_s=round(step*dt,10),
                    phase=attempt.phase,remaining_work=attempt.remaining,progress_expected=attempt.phase=='WORKING',
                    actuator_enabled=attempt.actuator_enabled,inflight_operations=attempt.inflight_operations,
                    acquisition_off=attempt.acquisition_off,stall_confirmed=attempt.stall_confirmed)
        return rows


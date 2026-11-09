"""SOURCE+CPU candidate: original CR12 business chain, explicit device doubles.

This does NOT implement mobile Camera cancellation. The production Camera gap
is deliberately reported, not hidden by claiming that this device port is it.
No model execution adapter, Isaac imports, physics, or production file writes.
"""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
import argparse
import copy
import inspect
import json
import sys
import textwrap
import numpy as np

ROOT=Path(__file__).resolve().parents[4]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(ROOT/'source/isaaclab_tasks/test')]
import test_cr12_lifecycle_execution_adapter  # canonical namespace bootstrap only
import _cr12_multi_robot_bridge as B
import _cr12_pose_control as pc
import _cr12_multi_robot_fixture as fixed
from _cr12_mobile_base import se2_pose
from _cr12_shared_task_scenario import load_scenario


def require(condition,message):
    if not condition:raise AssertionError(message)


@dataclass
class Proof:
    robot:int
    candidate_task:dict
    boundary:dict
    def summary(self):return vars(self)


class CpuDevicePort:
    """Stateful device replacement; NOT OwnedCameraCapture or native evidence.

    Identity, OFF/data state and receipt association are exercised here, while
    native Camera retirement is a documented unresolved implementation seam.
    """
    def __init__(self):
        self.bindings={};self.proofs={};self.off={0:True,1:True}
        self.custodies={};self.retired=[];self.frame=100
    def preclaim(self,robot,task,*,boundary,hold_verified,candidate_task=None):
        require(hold_verified and self.off[robot],'device preclaim not OFF/hold')
        require(robot not in self.bindings,'unretired fixture device request')
        proof=Proof(robot,dict(task_id=task),dict(boundary));self.proofs[robot]=proof
        return proof
    def validate_preclaim(self,robot,proof):
        require(self.proofs.get(robot) is proof,'foreign device proof')
    def bind(self,robot,binding,proof):
        self.validate_preclaim(robot,proof);self.bindings[robot]=binding
    def boundary_facts(self,robot,binding):
        require(self.bindings.get(robot) is binding,'fixture device binding mismatch')
        return dict(off_confirmed=self.off[robot],no_pending_data=robot not in self.custodies,
            resource_healthy=True,source='EXPLICIT_CPU_DEVICE_PORT_NOT_NATIVE')
    def acquire_then_off(self,robot):
        binding=self.bindings[robot];self.off[robot]=False;self.frame+=1
        # Distinct raw fixture buffer and full current binding identity. This
        # proves business identity handling, not native freshness or scanning.
        metadata=dict(goal_id=binding.goal_id,capture_id=binding.capture_id,
            attempt_id=binding.attempt_id,robot_id=robot,task_id=binding.task_id,
            claim_token=binding.claim_token,fresh=True,source_frame=self.frame,rendering_frame=self.frame,
            evidence='SYNTHETIC_DEVICE_CUSTODY_NOT_CAMERA_VALIDATION')
        self.custodies[robot]=dict(rgba=np.full((2,3,4),self.frame%255,np.uint8),metadata=metadata)
        self.off[robot]=True
    def prepare_completion(self,robots,physical_boundaries):
        prepared={}
        for r in robots:
            p=physical_boundaries[r]
            require(self.off[r] and p['holding'] and p['continuous_hold']
                and p['native_valid'] and not p['joint_pending'],'completion physical fixture not ready')
            require(r in self.custodies,'missing fixture data')
            prepared[r]=dict(custody=self.custodies[r],revision=self.frame)
        return prepared
    @contextmanager
    def completion_guard(self,prepared):
        # Deliberately a device-port substitute, not the real Camera guard.
        for r in prepared:require(self.off[r] and r in self.custodies,'device fixture changed')
        yield {'evidence':'CPU_DEVICE_PORT_GUARD_ONLY'}
    def retire(self,robot,receipt,validator,*,hold_verified):
        binding=self.bindings[robot]
        ids={k:getattr(binding,k) for k in ('goal_id','attempt_id','capture_id')}
        require(hold_verified and self.off[robot],'device retirement not OFF/hold')
        require(validator(receipt,ids),'real authority receipt association rejected')
        self.retired.append(receipt.summary());self.bindings.pop(robot);self.custodies.pop(robot,None)


class CandidateBridge(B.MultiRobotLifecycleBridge):
    """Only selected cancellation plumbing and temporary availability differ."""
    retry_eligible=np.ones((1,2,4),dtype=bool)
    cancel_selected=()
    def after_cancel_retire(self,receipt):
        if receipt.pending.outcome=='cancelled':
            pair=(receipt.binding.robot_id,receipt.binding.task_id)
            self.retry_until[pair]=self.counts['blocks_completed']+1
    def current_retry_eligible(self):
        result=np.ones((1,2,4),bool)
        for r in (0,1):
            for t in range(4):
                result[0,r,t]=(self.pair_attempts.get((r,t),0)<2
                    and self.counts['blocks_completed']>=self.retry_until.get((r,t),0))
        return result & self.retry_eligible
    def cancellation_ready(self,robot,physical):
        binding=self.adapter.binding_for(robot)
        camera=self.camera_team.boundary_facts(robot,binding)
        # This is the proposed *producer* seam, not an added global gate.
        # Space facts come from an explicit plant fixture below; a native
        # implementation must obtain them from actual retreat/hold evidence.
        return bool(binding is not None and physical['native_valid'] and physical['holding']
            and physical['continuous_hold'] and not physical['joint_pending']
            and physical.get('physical_clear') is True and physical.get('hold_basis')=='clear'
            and camera['off_confirmed'] and camera['no_pending_data'] and camera['resource_healthy'])


def install_candidate_methods():
    """Compile narrow in-memory method edits; originals remain untouched."""
    begin=textwrap.dedent(inspect.getsource(B.MultiRobotLifecycleBridge.begin_block))
    original="available = bundle.available_actions_bool[..., :4] & rows.unsqueeze(-1)"
    replacement="""available = bundle.available_actions_bool[..., :4] & B._b(self.current_retry_eligible())
        rows = rows & available.any(dim=-1)
        available = available & rows.unsqueeze(-1)"""
    require(begin.count(original)==1,'begin source seam changed')
    begin=begin.replace(original,replacement)
    begin=begin.replace("physical_problem_source='copied current two-robot native boundary'",
        "physical_problem_source='explicit CPU device and physical fixture; not native observation'")
    original="raw = torch.where(rows, torch.where(proposal < 0, 4, proposal), bundle.forced_action_id[..., 0])"
    replacement="raw = torch.where(rows, torch.where(proposal < 0, 4, proposal), torch.where(bundle.forced_action_id[..., 0] < 0, 4, bundle.forced_action_id[..., 0]))"
    require(begin.count(original)==1,'NOOP source seam changed');begin=begin.replace(original,replacement)
    finish=textwrap.dedent(inspect.getsource(B.MultiRobotLifecycleBridge._finish_block))
    original='self.close_task_writes(complete)'
    replacement="""cancelled=tuple(self.cancel_selected)
    if set(cancelled) & set(complete):raise ValueError('cancel and complete overlap')
    for robot in cancelled:
        if not self.cancellation_ready(robot,physical_boundaries[robot]):
            raise ValueError('candidate cancellation not ready')
    self.close_task_writes((*complete,*cancelled))"""
    require(finish.count(original)==1,'finish source seam changed');finish=finish.replace(original,replacement)
    original='for robot in complete:\n            self.adapter.record_pending'
    replacement="""for robot in cancelled:
            self.adapter.record_pending(self.adapter.binding_for(robot),outcome='cancelled',
                acquired=False,custody=None,physics_step=step,
                metadata={'cancellation_source':'arm_no_progress_after_clear',
                    'evidence':'CPU_CANDIDATE_DEVICE_PHYSICS_NOT_NATIVE'})
        for robot in complete:
            self.adapter.record_pending"""
    require(finish.count(original)==1,'pending source seam changed');finish=finish.replace(original,replacement)
    finish=finish.replace('complete=list(complete), camera_boundary_facts=camera_facts,',
        'complete=list(complete), cancelled=list(cancelled), camera_boundary_facts=camera_facts,')
    finish=finish.replace('metadata=dict(receipt.pending.custody.metadata)',
        'metadata={} if receipt.pending.custody is None else dict(receipt.pending.custody.metadata)')
    finish=finish.replace('self.adapter.retire_request(receipt.binding, receipt)',
        'self.adapter.retire_request(receipt.binding, receipt)\n        self.after_cancel_retire(receipt)')
    finish=finish.replace("physical_problem_source='copied current two-robot D12 native boundary'",
        "physical_problem_source='explicit CPU D12 fixture; not native observation'")
    namespace=dict(vars(B));namespace['B']=B
    exec(compile(begin+'\n'+finish,'<ISOLATED_H2_BUSINESS_CANDIDATE>','exec'),namespace)
    CandidateBridge.begin_block=namespace['begin_block']
    CandidateBridge._finish_block=namespace['_finish_block']


class PlantFixture:
    """SYNTHETIC physical readback/command settlement, never a native getter."""
    def __init__(self,scenario):
        self.scenario=scenario;self.pending={0:False,1:False};self.station={r:scenario.initial_station(r) for r in (0,1)}
        self.model=pc.KinematicModel.from_derived_urdf(ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf')
    def samples(self,step):
        return [dict(clock=[step,step*self.scenario.physics_dt],
            source='EXPLICIT_CPU_PHYSICAL_FIXTURE',evidence='NOT_NATIVE',
            body_poses=self.model.forward(np.zeros(6),se2_pose(*self.station[r])),
            identity=dict(root_paths=[fixed.paths(r)['articulation']])) for r in (0,1)]
    def boundary(self,r,step,*,clear=False):
        actual=np.asarray(self.station[r]);target=np.array([.6,-1.25,.053,.2])
        # Exact fixture endpoint plus settled final feedback. No inherited
        # fixed-base clear-window threshold; native parking keeps its own
        # current evidence contract, which this CPU port does not validate.
        verified=bool(clear and np.array_equal(actual,target) and not self.pending[r])
        return dict(physics_step=step,holding=not self.pending[r],native_valid=True,
            continuous_hold=not self.pending[r],joint_pending=self.pending[r],
            hold_basis='clear' if clear else 'scanner_task',physical_clear=verified)
    def problem(self,samples):
        # Replace only the native sampling adapter. Do not forge its required
        # independent_native_getters source string for CPU FK fixture values.
        bases=[s['body_poses']['agv'] for s in samples]
        scanners=[pc.scanner_from_ee(s['body_poses']['link_6']) for s in samples]
        goals=[self.scenario.world_goal(t) for t in range(4)]
        xyz=np.array([s[:3,3] for s in scanners]);goalxyz=np.array([g[:3,3] for g in goals])
        return dict(base_pos=np.array([[b[:3,3] for b in bases]]),
            base_yaw=np.array([[np.arctan2(b[1,0],b[0,0]) for b in bases]]),
            scanner_pos=xyz[None],scanner_quat=np.array([[pc.pose_to_wxyz(s)[1] for s in scanners]]),
            viewpoint_pos=goalxyz[None],viewpoint_quat=np.array([[pc.pose_to_wxyz(g)[1] for g in goals]]),
            feasible_mask=np.array([[[self.scenario.legal_pair(r,t) for t in range(4)] for r in (0,1)]],bool),
            cost_matrix=np.linalg.norm(xyz[:,None,:]-goalxyz[None,:,:],axis=-1)[None],
            cost_source='EXPLICIT_CPU_FK_FIXTURE_EUCLIDEAN_NOT_NATIVE',cost_units='m',
            source_clock=list(samples[0]['clock']),scenario=self.scenario.identity())


def run():
    install_candidate_methods();scenario=load_scenario();plant=PlantFixture(scenario);device=CpuDevicePort();events=[]
    pair_attempts={}
    def on_binding(robot,binding,proof):
        pair=(robot,binding.task_id);pair_attempts[pair]=pair_attempts.get(pair,0)+1
    bridge=CandidateBridge(run_instance_id='CPU_H2_BUSINESS_CANDIDATE',
        problem_provider=plant.problem,camera_team=device,on_new_binding=on_binding,
        camera_config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.),arm_reach_m=3.,
        scenario=scenario,emit=lambda event,**payload:events.append((event,payload)))
    bridge.retry_eligible=np.ones((1,2,4),bool)
    bridge.pair_attempts=pair_attempts;bridge.retry_until={}
    def begin():
        step=1 if bridge._last_step is None else bridge._last_step
        facts={r:dict(source_valid=True,budget_ready=True,pending_clear=not plant.pending[r],motion_ready=True,
            hold_verified=not plant.pending[r],boundary=dict(physics_step=step,physics_time=step*scenario.physics_dt)) for r in (0,1)}
        result=bridge.begin_block(plant.samples(step),facts)
        if bridge._origin is None:bridge.set_business_origin(3,3*scenario.physics_dt)
        return result
    def finish(complete=(),cancel=(),clear=False):
        for _ in range(12):
            s=bridge._last_step+1
            bridge.observe_interval(s,s*scenario.physics_dt,{r:dict(physics_step=s) for r in (0,1)})
        s=bridge._last_step;bridge.cancel_selected=cancel
        return bridge.finish_block(plant.samples(s),{r:plant.boundary(r,s,clear=(clear and r==0)) for r in (0,1)},complete=complete)
    def state():return B.plain(bridge.current().lifecycle_state)

    # A distinct short fixture boundary proves that an empty *temporary*
    # action mask cannot become permanent physical infeasibility.
    bridge.retry_eligible[:]=False
    waiting=begin();require(waiting['solver_proposal']==[[-1,-1]],'temporary empty candidates should NOOP')
    nominal=bridge.assignment_problem()['feasible_mask'].clone()
    empty=finish();require(not empty['terminal'],'temporary suppression incorrectly terminalized team')
    require(np.array_equal(nominal.numpy(),bridge.assignment_problem()['feasible_mask'].numpy()),'nominal feasibility changed')
    bridge.retry_eligible[:]=True
    first=begin();require(first['solver_proposal']==[[1,2]],'unexpected original nearest first claim')
    for r in (0,1):device.acquire_then_off(r)
    finish((0,1))
    second=begin();require(second['solver_proposal']==[[0,3]],'t0/r0 must be naturally selected from fixture costs')
    old=bridge.adapter.binding_for(0);same_world=scenario.world_goal(old.task_id).copy()
    plant.pending[0]=True
    require(not bridge.cancellation_ready(0,plant.boundary(0,bridge._last_step,clear=True)),'pending must block cancellation')
    device.acquire_then_off(1);finish((1,))
    waiting_owner=B.plain(bridge.current().lifecycle_state.ownership)
    require(waiting_owner[0][0]==0,'Owner changed during synthetic unsettled command')
    begin();plant.pending[0]=False
    require(not bridge.cancellation_ready(0,plant.boundary(0,bridge._last_step,clear=True)),'not-clear should wait')
    finish();require(bridge.adapter.binding_for(0) is old,'ordinary wait changed binding')
    begin();plant.station[0]=(.6,-1.25,.053,.2)
    cancelled=finish(cancel=(0,),clear=True);release_receipt=bridge.receipts[0]
    require(cancelled['outcome']['released_tasks']==[[True,False,False,False]],'actual Release absent')
    require(not bool(bridge.current().lifecycle_state.cumulative_failed_pairs.any()),'ordinary cancellation wrote failed-pair')
    require(bridge.adapter.binding_for(0) is None,'adapter did not retire after receipt')

    # The cancellation receipt, not a fixed robot/task exception, arms exactly
    # one existing D12 of suppression. Its expiration is business-block based.
    release_mask=bridge.current_retry_eligible().tolist()
    require(not release_mask[0][0][old.task_id],'cancelled pair cooldown absent')
    takeover=begin();new=bridge.adapter.binding_for(1)
    require(new is not None and new.task_id==old.task_id,'peer did not get same task')
    require(np.array_equal(same_world,scenario.world_goal(new.task_id)),'WORLD target changed')
    require(new.claim_token!=old.claim_token and new.goal_id!=old.goal_id and new.capture_id!=old.capture_id,'new claim identity missing')
    require(new.attempt_id==old.attempt_id,'mobile attempt_id should remain App identity')
    old_error=None
    try:bridge.adapter.record_pending(old,outcome='completed',acquired=True,custody=None,
        physics_step=bridge._last_step,metadata={})
    except B.A.Cr12ExecutionAdapterError as error:old_error=error.failure_code
    require(old_error=='result_binding','old request was not rejected before result mutation')
    device.acquire_then_off(1);completed=finish((1,))
    require(completed['terminal'] and bridge.finished,'new binding normal Complete failed')
    require(bridge.counts['completion_count']==4 and bridge.counts['bind_count']==5,'attempt/task accounting differs')
    require(bridge.current_retry_eligible()[0,0,old.task_id],'one-D12 pair cooldown did not expire')
    return dict(scope='SOURCE_CPU_ISOLATED_CR12_BUSINESS_CANDIDATE_WITH_EXPLICIT_DEVICE_AND_PHYSICAL_DOUBLES',
        formal_business_pass=True,mobile_camera_cancellation_implemented=False,native_run=False,
        production_modules_modified=False,model_adapter_used=False,
        original_methods=['Cr12ExecutionAdapter all methods','domain/authority/facade/resolver/Claim',
            'MultiRobotLifecycleBridge constructor/reset/builder/observe_interval/receipt_validator/finish wrapper'],
        isolated_proposed_methods=['M2 begin_block temporary available mask and forced NOOP',
            'M2 _finish_block cancel collection and null-custody receipt metadata'],
        device_limit='CpuDevicePort replaces Camera guard and retirement; actual pre-ON mobile Camera gap remains',
        physical_limit='all samples, hold, request data and retreat settlement explicitly synthetic',
        first_proposal=first['solver_proposal'],second_proposal=second['solver_proposal'],
        owner_during_unsettled_command=waiting_owner,release=release_receipt.summary(),
        retry_policy=dict(cooldown='one next OPEN/D12; until completed_blocks+1 after cancellation retirement',
            max_attempts_per_pair=2,mask_at_release=release_mask,pair_attempts={str(k):v for k,v in pair_attempts.items()},
            expired_after_next_D12=True),
        no_candidate_terminal=empty['terminal'],nominal_feasibility_unchanged=True,
        takeover=takeover['solver_proposal'],old_binding=old.summary(),new_binding=new.summary(),
        old_late_result_rejected=old_error,world_goal_unchanged=True,failed_pair_written=False,
        counts=bridge.counts,event_order=[{'event':e,'robot_id':p.get('robot_id'),
            'receipt':p.get('receipt')} for e,p in events if e in ('m2_binding','m2_receipt','m2_adapter_retired')],
        business_prefix_note='Short synthetic CPU prefix creates actual initial claims/completions; not a native run or normal long-chain revalidation')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=run();args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(B.plain(result),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('formal_business_pass','mobile_camera_cancellation_implemented','native_run','counts')},ensure_ascii=False))

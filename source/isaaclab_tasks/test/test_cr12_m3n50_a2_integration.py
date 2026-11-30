"""M3/N50 A2. Analytic CPU joints and synthetic device callbacks on one D12 clock."""
from fractions import Fraction
from dataclasses import replace
import copy
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
import test_cr12_layout_b_integration as layout
from analyze_cr12_m3n50_recovery import Study
from test_cr12_controlled_first_requests import context
from test_cr12_multi_robot_bridge import TeamFixture
import _cr12_pose_control as pc
import _cr12_reselected_control as a2
from _cr12_bounded_training_config import TrainingConfig, DEVELOPMENT
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_camera_capture import CameraCaptureError
from _cr12_demo_reference import make_reference, make_monitor
from _cr12_identifiable_translation_adapter import ActualOnlyController
from _cr12_identifiable_translation_contract import REQUIRED_SOURCE_CHECKS
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_control import MultiRobotArmSession
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_multi_robot_runtime import MultiRobotRuntime, Slot, plain
from _cr12_native_time import NATIVE_DT
from _cr12_shared_task_scenario import scenario_from_identity
from _cr12_single_view_capture import CaptureRequestError, SingleViewRequest
from _cr12_task_station_planar_contract import compile_trajectory
from _cr12_task_station_planar_handoff import numpy_dls_actual
from _cr12_transport_envelope import DEFAULT_URDF
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import Cr12TeamRewardLedgerV1
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_actions import lift_bounded_policy_decision
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import (
    PolicyCapacity, ActualPolicyIdentity, EntitySlot, project_bounded_policy_observation)

CONFIG = layout.ROOT / 'scripts/environments/configs'
MAP = CONFIG / 'cr12_layout_b_m3n50_a2_cpu_integration_v1.json'
OLD = CONFIG / 'cr12_m3n50_m1_cpu_v1/cr12_layout_b_m3n50_cpu_candidate_v1.json'
H = 12000  # Only this CPU fixture; the training launcher configuration is untouched.


def save(directory, name, value):
    path = Path(os.environ.get('CR12_R2A_EVIDENCE', directory))
    path.mkdir(parents=True, exist_ok=True)
    (path / (name+'.json')).write_text(json.dumps(plain(value), indent=2, allow_nan=False)+'\n', encoding='utf8')


class Joints:
    def __init__(self, model, robot):
        self.model = model
        bodies = load_accepted_inputs(DEFAULT_URDF)['bodies']
        self.com = np.array([bodies[name]['com'] for name in pc.BODY_NAMES])
        self.identity = dict(body_paths=[f'/World/CR12_{robot}/'+n for n in pc.BODY_NAMES],
                             joint_paths=list(pc.JOINT_NAMES), body_indices=list(range(7)),
                             joint_indices=list(range(6)), fixed_base=False)

    def sample(self, step, base, q, dq):
        return dict(clock=[step,step*NATIVE_DT], q=q, dq=dq, body_poses=self.model.forward(q,base),
                    jacobian=self.model.jacobians(q,base,self.com[-1])[0], com_local=self.com,
                    identity=self.identity, layout='carrier_floating', source='independent_native_getters',
                    provenance='SYNTHETIC ideal float32 command feedback / analytic actor Jacobian')


def controller():
    return ActualOnlyController(np.zeros(6), profile=pc.select_motion_profile(pc.DEMO_NO_ANCHOR))


def test_training_selection_and_actual_takeover():
    defaults = TrainingConfig.read(DEVELOPMENT)
    config = replace(defaults,execution_file=str(MAP))
    contract = config.contract()
    scene = contract.load_scenario()
    assert config.horizon == defaults.horizon and defaults.execution_file is None
    assert not a2.enabled(scene) and a2.training_a2(scene)
    assert [(r,t) for r in range(3) for t in scene.legal_tasks(r)] == [(0,20),(1,13),(2,46)]
    old = replace(config,execution_file=str(OLD)).contract()
    assert not a2.training_a2(old.load_scenario())
    assert old.motion_contract()['arm_positioning']['local_positioning_limit_each'] == 3120
    assert scene.identity()['task_goal_sha256'] == old.load_scenario().identity()['task_goal_sha256']
    assert contract.hold_camera_contract()['ordinary_request_limit'] == contract.LIMITS['positioning_feedback']+840
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    base = se2_pose(*scene.station(1,13))
    base[0,3] += .0001
    q=np.array([.01,.02,-.01,0.,0.,0.])
    sample=Joints(model,1).sample(1070,base,q,np.zeros(6))
    ref=make_reference(scene.profile,sample,scene.world_goal(13),model,scenario=scene,
                       request=scene.make_request(model,'SYNTHETIC',1,13),controller=controller())
    np.testing.assert_array_equal(ref.q0,q)
    np.testing.assert_array_equal(ref.base,base)
    np.testing.assert_array_equal(ref.goal,old.load_scenario().world_goal(13))


@pytest.mark.parametrize('robot,task,version,expected,reason', [
    (2,46,MAP,8465,'POSE_REACHED'), (0,20,MAP,8541,'q_IK violates hard-limit margin'),
    (1,13,OLD,398,'Raw DLS update exceeds 0.035 rad')])
def test_representative_numeric(robot, task, version, expected, reason, tmp_path):
    scene = load_training_scenario(version,H)
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    joints = Joints(model,robot)
    base = se2_pose(*scene.station(robot,task))
    q = dq = np.zeros(6)
    ctrl = pc.CommandIntegrator(q,profile=controller().profile)
    sample = joints.sample(0,base,q,dq)
    goal = scene.world_goal(task)
    request = scene.make_request(model,'SYNTHETIC_NUMERIC',robot,task)
    ref = make_reference(scene.profile,sample,goal,model,scenario=scene,request=request,controller=ctrl)
    mon = make_monitor(ref,ctrl)
    status = None
    for n in range(1,mon.profile.max_steps+1):
        target = ref.reference(n*pc.DT)
        try:
            if isinstance(ref,a2.ActualStartReference):
                command,_,_ = a2.propose(ctrl,sample,ref,n)
            else:
                ik,_ = numpy_dls_actual(sample,target,model)
                command = ctrl.propose(q,dq,ik)
            ctrl.commit(command,command.q,command.dq)
            q,dq = command.q.astype(float),command.dq.astype(float)
            sample = joints.sample(n,base,q,dq)
            mon.observe(n,n*pc.DT,pc.scanner_from_ee(sample['body_poses']['link_6']),target,goal,dq)
            if mon.reached:
                status = 'POSE_REACHED'
                break
        except pc.PoseCheckError as exc:
            status = str(exc)
            break
    save(tmp_path,f'r{robot}_t{task}_numeric',dict(step=n,outcome=status,commits=ctrl.generation,plan=ref.record(),
                                                scenario=scene.identity(),station=scene.station(robot,task)))
    assert n == expected and reason in status


def preclaim(step):
    return {r:dict(source_valid=True,budget_ready=True,pending_clear=True,motion_ready=True,hold_verified=True,
                   boundary=dict(physics_step=step,physics_time=step*NATIVE_DT,source_ref=f'SYNTHETIC_{r}_{step}'))
            for r in range(3)}


def test_current_binding_cannot_be_rearmed_or_replaced():
    from test_cr12_m3n50_recovery import claim
    scene=load_training_scenario(MAP,H)
    f=layout.Fixture(scenario=scene)
    try:
        claim(f,13,1)
        r=1
        request=f.team.requests[r]
        binding=f.bridge.adapter.binding_for(r)
        physical=scene.make_request(f.model,binding.attempt_id,r,13)
        sample=Joints(f.model,r).sample(1026,se2_pose(*scene.station(r,13)),np.zeros(6),np.zeros(6))
        segment=make_reference(scene.profile,sample,scene.world_goal(13),f.model,scenario=scene,
                               request=physical,controller=controller())
        handoff=SimpleNamespace(request=physical,robot_id=r,task_id=13,segment=segment)
        foreign=SimpleNamespace(**dict(vars(handoff),request=dict(physical,attempt_id='other_attempt')))
        with pytest.raises(ValueError,match='current owned request'):
            f.team.start_positioning(r,0.,session=foreign)
        assert request.state=='READY_OFF'
        record=f.team.start_positioning(r,0.,session=handoff)
        assert record['binding']['claim_token']==binding.claim_token and record['pose_steps']==segment.total_steps
        with pytest.raises(CameraCaptureError,match='Prior bound request remains live'):
            f.team.bind(r,binding,f.team.proofs[r])
        assert f.team.requests[r] is request and len(f.team.owners[r]._request_bindings)==1
    finally:
        f.close()


def test_request_deadlines(tmp_path):
    scene = load_training_scenario(MAP,H)
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    initial = Joints(model,1).sample(1026,se2_pose(*scene.station(1,13)),np.zeros(6),np.zeros(6))
    req = scene.make_request(model,'CPU',1,13)
    seg = make_reference(scene.profile,initial,scene.world_goal(13),model,scenario=scene,request=req,controller=controller())
    observed = []
    for version,plan,limit in [(None,None,3120),(a2.TRAINING_A2,seg,9241)]:
        def fresh():
            return SingleViewRequest('g','attempt','/Render/cpu','cap',delivery_policy='raw-held-with-custody',
                                     execution_profile=scene.profile, positioning_version=version)
        cam = fresh()
        off = dict(updates_enabled=False)
        cam.start_motion(off,0.,positioning_segment=plan)
        for i in range(1,limit+1):
            cam.observe_tick(dict(step=i,controlled_time_s=i*pc.DT,physics_time_s=(1026+i)*NATIVE_DT),False,0.)
        with pytest.raises(CaptureRequestError) as err:
            cam.observe_tick(dict(step=i+1,controlled_time_s=(i+1)*pc.DT,physics_time_s=(1027+i)*NATIVE_DT),False,0.)
        assert err.value.category == 'POSE_TIMEOUT'
        observed.append([cam.pose_steps,cam.total_steps,cam.step,err.value.category])
        cam = fresh()
        cam.start_motion(off,0.,positioning_segment=plan)
        cam.observe_tick(dict(step=1,controlled_time_s=pc.DT,physics_time_s=NATIVE_DT),False,0.)
        with pytest.raises(CaptureRequestError):
            cam.start_motion(off,0.,positioning_segment=plan)
        assert cam.step == 1 and cam.pose_steps == limit and cam.failure['category']=='STATE'
    save(tmp_path,'deadlines',observed)


def test_one_clock_claim_through_next_open(tmp_path):
    scene = load_training_scenario(MAP,H)
    f = layout.Fixture(scenario=scene)
    try:
        run_chain(f, tmp_path)
    finally:
        f.close()


def run_chain(f, tmp_path, *, representative=None):
    b,scene,model = f.bridge,f.scenario,f.model
    r,t = 1,13
    ledger = Cr12TeamRewardLedgerV1(run_instance_id=b.run_instance_id,current_read_port=b.domain.current_read_port,
                                    max_transitions=H//12)
    if representative is None:
        initial = b.initial_learning_bundle(f.samples(1))
    else:
        runtime = SimpleNamespace(bridge=b, slots=[SimpleNamespace(sample=s) for s in f.samples(1)],
            nearest_reward_path=tmp_path/'nearest_reward.jsonl', event=b._emit, native_clock=lambda:(b._last_step,0.))
        initial = representative.initial_open(runtime)
    snapshot=initial.evidence_snapshot
    actual=ActualPolicyIdentity(b.run_instance_id,scene.taskset_sha256,
        tuple(EntitySlot(key,i,i) for i,key in enumerate(snapshot.scale_contract['ordered_agent_names'])),
        tuple(EntitySlot(f'{scene.taskset_sha256}/{i}',i,i) for i in snapshot.scale_contract['ordered_task_ids']),
        snapshot.identity)
    obs=project_bounded_policy_observation(snapshot=snapshot,actual=actual,capacity=PolicyCapacity(10,300))
    lifted=lift_bounded_policy_decision(observation=obs,decision=initial)
    assert tuple(lifted.policy_action_mask.shape)==(1,10,301)
    def choose(problem):
        target = t if not b.decisions else -1
        if target >= 0:
            assert problem['available_mask'][0,r,t]
        return torch.tensor([[-1,target,-1]])
    if representative is None:
        b.solver = SimpleNamespace(solve=choose,identity=lambda:dict(method='SYNTHETIC_SCRIPTED'),last_call=None)
    b.begin_block(f.samples(1),preclaim(1))
    binding = b.adapter.binding_for(r)
    assert binding.task_id==t
    camera = f.team.requests[r]
    ids = dict(f.team.ids[r])
    origin = step = 3
    b.set_business_origin(step,step*NATIVE_DT)
    admission = ledger.begin_transition(admitted_publication=b._admission.admitted_publication,physics_step_before=step)
    base = se2_pose(*scene.initial_station(r))
    xyz,quat = pc.pose_to_wxyz(base)
    plan = compile_trajectory(np.array([*xyz,*quat[1:],quat[0]],np.float32).astype(float),base,profile=scene.profile,
                              robot_id=r,task_id=t,first_route=True,scenario=scene,planning_policy=scene.planning_policy)
    travel = plan['metrics']['measurements']
    joints = Joints(model,r)
    geometry = Study(r)
    q = dq = np.zeros(6)
    slot = Slot(r)
    slot.binding = binding
    slot.source_valid = slot.needs_arm = True
    slot.source_ref = dict(provenance='SYNTHETIC')
    slot.request = scene.make_request(model,b.run_instance_id,r,t)
    def begin_arm(sample, **kwargs):
        kwargs.pop('predicted_guard')  # The CPU loop checks source geometry before each synthetic readback.
        slot.adapter.arm_session = MultiRobotArmSession(sample,model=model,old_controller=controller(),
                                                        record=lambda row:None,**kwargs)
    slot.adapter = SimpleNamespace(arm_session=None,begin_arm=begin_arm)
    arm_rows = []
    def event(name,**fields):
        if name=='m2_arm_started':
            arm_rows.append(fields)
    host = SimpleNamespace(servo_team=None,_handoff_active=True,bridge=b,scenario=scene,profile=SimpleNamespace(CANDIDATE=scene.profile),
        _scope=lambda *args:None,context=dict(robots=[{}]*3),_capture_context=lambda robot:context(slot.sample),
        event=event,emit=lambda row:None,_initial_post=origin,_now=lambda:f.wall,camera_team=f.team,
        native_clock=lambda:(step,step*NATIVE_DT),tracking_diagnostic=None)
    f.frame,f.source,f.wall,f.outer = 100,Fraction(5),0.,0
    trace = []
    delivery = []
    checks = {}
    while step-origin < H:
        age = step-origin
        if age==travel:
            assert camera.step==0 and camera.state=='READY_OFF'
            slot.sample=joints.sample(step,base,q,dq)
            slot.receipt=dict(clock=slot.sample['clock'],identity=slot.sample['identity'],phase='OUTSIDE_STEP',
                              pending=0,owner_token=step,checks=sorted(REQUIRED_SOURCE_CHECKS))
            MultiRobotRuntime._begin_arm.__wrapped__(host,slot)
            reviewer=review_start(scene,model,slot,ids,arm_rows[0])
            review=reviewer.controls[r]
            station=[*base[:3,3],np.arctan2(base[1,0],base[0,0])]
        if age>=travel:
            b.require_task_write(r,binding,step=step)
            arm=slot.session
            cmd=arm.prepare(slot.sample,context=context(slot.sample),source_ref=slot.source_ref)
            proposal=cmd['proposal']
            reviewer.sources[r]=slot.sample
            reviewer._proposal(r,cmd['evidence'])
            candidate=review['command']
            for label,pose in [('midpoint',(q+proposal.q.astype(float))*.5),('endpoint',proposal.q.astype(float))]:
                checked=geometry.geometry(station,pose,arm.phase)
                if checked['failures']:
                    save(tmp_path,'first_geometry_failure',dict(step=step,phase=arm.phase,point=label,result=checked))
                    pytest.fail(str(checked))
            arm.committed(cmd,slot.sample,context(slot.sample),proposal.q,proposal.dq)
            review['controller'].commit(candidate,proposal.q,proposal.dq)
            review['command']=None
            review['pending']=dict(command_id=review['controller'].generation,clock=list(slot.sample['clock']),
                q_cmd=candidate.q.tolist(),dq_cmd=candidate.dq.tolist(),generation=review['controller'].generation,
                controller_id=review['identity'])
            q,dq=proposal.q.astype(float),proposal.dq.astype(float)
            trace.append([proposal.q.copy(),proposal.dq.copy()])
        else:
            base=plan['A'][min(age,len(plan['A'])-1)]
        step+=1
        b.observe_interval(step,step*NATIVE_DT,{i:dict(physics_step=step,robot_id=i,source_ref=f'SYNTHETIC_{i}_{step}')
                                                for i in range(3)})
        if age>=travel:
            slot.sample=joints.sample(step,base,q,dq)
            slot.last_feedback=arm.observe(slot.sample,context=context(slot.sample),source_ref=slot.source_ref)
            reviewer.sources[r]=slot.sample
            reviewer._feedback(r,slot.last_feedback)
            MultiRobotRuntime._camera_tick(host,slot)
            if camera.step==3121:
                checks['old_limit_crossing']=[step,camera.step,camera.state]
            if camera.state=='ARRIVED_HOLD_OFF':
                assert arm.positioned and arm.positioned_at==camera.step
                for rt in f.runtimes.values():
                    rt.source_now=f.source
                f.team.begin_capture(r,f.wall)
                slot.camera_on=True
            elif camera.state=='WAITING_DATA':
                TeamFixture.data_off(f,[r])
                assert camera.state=='SUCCEEDED_OFF'
                slot.camera_off=True
                arm.request_hold_off()
                reviewer._consume(dict(event='arm_positioning_hold_off_scope',robot_id=r,phase_context=arm.phase_context()),{})
                arm.request_completion_block_hold(arm.feedback_count+12-len(b._intervals))
                reviewer._consume(dict(event='arm_positioning_completion_scope',robot_id=r,phase_context=arm.phase_context()),{})
        if not b.block_ready:
            continue
        samples=f.samples(step)
        samples[r]['body_poses']=model.forward(q,base)
        boundaries={i:dict(physics_step=step,holding=True,native_valid=True,continuous_hold=True,joint_pending=False)
                    for i in (0,2)}
        hold = slot.session and slot.session.last_hold
        holding=bool(hold and hold['passed'] and hold['clock']==samples[r]['clock'])
        boundaries[r]=dict(physics_step=step,holding=holding,native_valid=True,continuous_hold=holding,
                            joint_pending=bool(slot.session and slot.session.pending))
        complete=[]
        if slot.session and slot.session.phase=='STOPPED':
            slot.session.complete_request()
            reviewer._consume(dict(event='arm_positioning_request_complete',robot_id=r),{})
            complete=[r]
        def deliver(robot, receipt):
            assert robot==r and receipt.binding is binding and b.receipt_validator(r,receipt,ids)
            delivery.append(receipt.summary())
        result=b.finish_block(samples,boundaries,complete=complete,on_delivery=deliver)
        if representative is not None:
            assert representative.park_after_delivery(runtime,result) == bool(complete)
        reward=ledger.complete_transition(admission=admission,outcome=b.last_outcome,physics_step_after=step)
        if complete:
            break
        assert reward.delta_completion==0 and not result['terminal']
        b.begin_block(samples,preclaim(step))
        assert b.adapter.binding_for(r) is binding and f.team.requests[r] is camera and f.team.ids[r]==ids
        admission=ledger.begin_transition(admitted_publication=b._admission.admitted_publication,physics_step_before=step)
    assert delivery and len(delivery)==1 and not result['terminal']
    nxt=b.capture_learning_bundle()
    expected=initial.available_actions_bool[...,:50].clone()
    expected[:,:,t]=False
    assert torch.equal(nxt.available_actions_bool[...,:50],expected)
    assert b.counts['receipt_count']==b.counts['camera_retire_count']==b.counts['adapter_retire_count']==1
    assert reward.delta_completion==1 and reward.team_reward==pytest.approx(.9996)
    assert arm.positioned_at==8761 and arm.segment.arc_steps==8521 and arm.segment.total_steps==9241
    assert checks['old_limit_crossing'][2]=='MOVING_OFF'
    assert review['phase']=='REQUEST_COMPLETE' and reviewer.counts[r]['feedback']==reviewer.counts[r]['proposals']==len(trace)
    directory=Path(os.environ.get('CR12_R2A_EVIDENCE',tmp_path))
    directory.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(directory/'r1_t13_commands.npz',commands=np.asarray(trace,dtype='<f4'))
    save(tmp_path,'chain',dict(provenance='CPU analytic joints; SYNTHETIC renderer events and RGBA', actual=[3,50],
        capacity=[10,300],horizon=H,scenario=scene.identity(),binding=binding.summary(),origin=origin,claim_step=1,
        carrier=dict(measurements=travel,submissions=plan['target_count'],target_sha256=plan['metrics']['target_sha256'],base_end=base),
        source_geometry=dict(positioning_points=2*arm.positioned_at,all_arm_points=2*len(trace),failures=0),
        numeric_replay=dict(proposals=reviewer.counts[r]['proposals'],feedback=reviewer.counts[r]['feedback'],
                            final_phase=review['phase']),
        arm=arm_rows[0],arrival=arm.positioned_feedback['monitor'],observed_positioning=arm.positioned_at,
        trajectory_sha256=hashlib.sha256(np.asarray(trace[:arm.positioned_at],dtype='<f4').tobytes()).hexdigest(),
        checks=checks,camera=camera.summary(),delivery=delivery,counts=b.counts,feedback=arm.feedback_count,
        phase=arm.phase,final_step=step,terminal=result['terminal'],reward=dict(key=reward.transition_key,
        authority_receipt_id=reward.authority_receipt_id,facts_consume_token=reward.facts_consume_token,
        start=reward.physics_step_before,end=reward.physics_step_after,delta=reward.delta_completion,
        seconds=reward.delta_seconds,value=reward.team_reward,owners=reward.completed_task_owners),
        next_available=torch.nonzero(nxt.available_actions_bool[0,:,:50]).tolist()))


def review_start(scene, model, slot, ids, row):
    # Use the frozen map and a second solver/controller to reconstruct the takeover.
    rebuilt=scenario_from_identity(scene.identity())
    sink=NumericSourceSink(dict(scenario=rebuilt.identity(),robots=[dict(model=model) for _ in range(3)]),scenario=rebuilt)
    r=slot.robot
    ref=make_reference(rebuilt.profile,slot.sample,rebuilt.world_goal(slot.binding.task_id),
                       model,scenario=rebuilt,request=slot.request,controller=controller())
    ctrl=pc.CommandIntegrator(np.zeros(6),profile=controller().profile)
    sink.controls[r]=dict(segment=ref,request=slot.request,segment_clock=list(slot.sample['clock']),controller=ctrl,
        monitor=make_monitor(ref,ctrl),segment_start=0,arm_start=0,phase='ARM_POSITIONING',request_index=0,
        goal=rebuilt.world_goal(slot.binding.task_id),positioned=None,off=None,tail=None,pending=None,command=None,
        identity=hex(id(slot.session.controller)),context=context(slot.sample))
    assert sink.consume(dict(event='m2_camera_bound',robot_id=r,binding=ids),dict(journal_sequence=1))
    event=dict(event='m2_arm_started',**row)
    assert sink.consume(event,dict(journal_sequence=2)),sink.failure
    bad=dict(event,camera_timing=dict(event['camera_timing'],pose_steps=3120))
    corrupt=copy.copy(sink)
    assert not corrupt.consume(bad,dict(journal_sequence=3))
    assert 'timing differs' in corrupt.failure['message']
    return sink

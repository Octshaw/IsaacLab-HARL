"""CPU execution recovery. Camera, source samples and authority input evidence are synthetic."""
import json
import pytest
from test_cr12_multi_robot_bridge import TeamFixture
from _cr12_surface_contract import RECOVERY_INPUT, STARTUP_INPUT, ROOT, natural_record
from _cr12_m2_a_representative import contract_from_record


def test_recovery_selection():
    for path, pair in [(RECOVERY_INPUT,(1,2)),(STARTUP_INPUT,None)]:
        record=json.loads(json.dumps(natural_record(path,ROOT/'cpu_surface_input_fixture',12000,28800,46800)))
        for offline in (False,True):
            contract=contract_from_record(record,offline_review=offline)
            assert contract.formal_force and contract.startup_linear_budget
            assert contract.scenario.fixed_entry_reference_pair==pair
            assert contract.scenario.positioning_contract==contract.scenario.departure_contract


@pytest.mark.parametrize(('fixed_count','completed'),[(0,()),(0,(0,)),(12,(0,))])
def test_release_with_peer_completion_and_rearm(fixed_count,completed):
    x=TeamFixture()
    try:
        x.begin()
        x.start_capture(completed)
        x.team.start_positioning(1,x.wall)
        x.team.cancel_before_on(1,x.wall)
        ids=x.team.ids[1]
        owner=x.team.owners[1]
        with pytest.raises(Exception):
            owner.eligible_to_cancel(ids,hold_verified=True)
        x.data_off(completed)
        x.intervals()
        step=x.bridge._last_step
        evidence=dict(start_step=step-12,step=step,deadline=12,fixed_feedbacks=fixed_count,
                      entry_q=[0.]*6,endpoint_q=[1.]*6,target_error_ratio=2.,capture_id=ids['capture_id'])
        boundaries={r:dict(physics_step=step,holding=True,native_valid=True,continuous_hold=True,
                           joint_pending=False,hold_basis='cancel_reference' if r else 'scanner_task') for r in (0,1)}
        row=x.bridge.finish_block(x.samples(step),boundaries,complete=completed,cancelled={1:evidence})
        assert row['outcome']['released_tasks']==[[False,False,True,False]]
        assert row['outcome']['completed_tasks']==[[bool(completed),False,False,False]]
        assert row['outcome']['new_failed_pairs'][0][1][2]==bool(fixed_count)
        assert x.team.deliveries[1].pending.custody is None
        assert len(owner.retired_captures())==0
        assert x.team.boundary_facts(1,None)['resource_healthy']
        proof=x.team.preclaim(1,3,boundary=dict(physics_step=step),hold_verified=True)
        assert proof.previous_receipt is x.team.deliveries[1]
    finally:
        x.close()


def test_original_monitor_consumes_last_pair_once_and_peer_continues(monkeypatch):
    import sys
    monkeypatch.setattr(sys,'meta_path',list(sys.meta_path))
    import numpy as np
    from check_cr12_integrated_positioning import BoundaryFixture, SurfaceStudy, context
    from _cr12_surface_contract import SurfaceContract
    c=SurfaceContract(12000,input_path=RECOVERY_INPUT)
    from _cr12_native_position_servo import NativePositionServo
    slots=[BoundaryFixture(c,r,t,SurfaceStudy(r,c.scenario)) for r,t in [(1,2),(2,3)]]
    failed,peer=slots
    from _cr12_single_view_capture import SingleViewRequest
    from _cr12_multi_robot_runtime import MultiRobotRuntime
    request=SingleViewRequest('goal','attempt','/product','test_capture',delivery_policy='raw-held-with-custody',
                              positioning_version=c.scenario.positioning_version)
    request.start_motion(dict(updates_enabled=False),0.,positioning_segment=failed.session.segment)
    failed.team.camera_team.requests={1:request}
    failed.team.camera_team.observe_tick=lambda robot,tick,**kwargs:request.observe_tick(tick,**kwargs)
    for slot in slots:
        slot.drive=NativePositionServo(slot.f.art,c.servo_settings,['fixture',slot.slot.robot,'test_capture'])
    for k in range(1,failed.session.segment.total_steps+3):
        for slot in slots:
            s=slot.session;before=slot.slot.sample;ctx=context(slot.f)
            if s.phase=='IDLE_MAINTENANCE':
                ctx['maintenance_scope']=dict(robot_id=s.robot_id,reference_sha256=s.idle_reference_digest,
                    view_identity=ctx['view_identity'],Ak_identity={'cpu':True})
            qr,vr=s.prepare(before,context=ctx,source_ref=slot.slot.source_ref)
            phase=s.phase
            if slot is failed:
                np.testing.assert_array_equal(qr,s.segment.q0.astype(np.float32) if phase=='CANCEL_HOLD' else s.segment.q0)
                assert not np.any(vr)
            drive=slot.drive
            cmd=drive.prepare(drive.owner,before['clock'][0],before['q'],before['dq'],qr,vr,None)
            writes=[]
            drive.commit(drive.owner,cmd,lambda:before['clock'],writes.append)
            calls=writes[0]['target_calls']
            assert [v['suffix'] for v in calls]==['position_targets','velocity_targets']
            s.commits+=1
            s.pending=s.last_committed=dict(command_id=s.commits,clock=before['clock'],q_ref=calls[0]['getter'].tolist(),
                dq_ref=calls[1]['getter'].tolist(),mode='native_position_velocity',owner=['fixture',s.robot_id,'test_capture'])
            s._last_actual=before
            sample=slot.set_pose(qr,before['body_poses']['agv'],before['clock'][0]+1)
            row=s.observe(sample,context=context(slot.f),source_ref=slot.slot.source_ref)
            assert row['command_id']==s.feedback_count==k and s.pending is None
            if slot is failed:
                slot.slot.last_feedback=row
                MultiRobotRuntime._camera_tick.__wrapped__(slot.team,slot.slot)
                if row.get('arm_deadline_failure'):
                    assert request.state=='MOVING_OFF' and request.failure is None and request.step==k
                    request.cancel(0.)
                    request.request_close(0.)
                    slot.slot.camera_off=True
                if phase=='CANCEL_HOLD':
                    assert request.state=='CLOSING_AFTER_FAILURE' and request.failure['category']=='CANCELLED'
            if slot is failed and phase=='ARM_POSITIONING':
                rv=slot.review;r=s.robot_id
                rv.last[r]=dict(cmd,phase=phase,segment='ARM',local_step=k)
                rv.pairs[r]=rv.writes[r]=k
                rv.awaiting_position_feedback.add(r)
                rv._position_feedback(r,row)
            if slot is failed and k==s.segment.total_steps:
                assert slot.review.position_checks[s.robot_id][2]['deadline_failure']==row['arm_deadline_failure']
                assert row['arm_deadline_failure']['fixed_feedbacks']==k and s.monitor.failure.category=='TIMEOUT'
                assert s.failure is None and s.phase=='CANCEL_HOLD'
                with pytest.raises(Exception):
                    s.observe(sample,context=context(slot.f),source_ref=slot.slot.source_ref)
            if slot is peer and s.phase=='HOLD_CAPTURE':
                s.request_hold_off()
                s.request_completion_block_hold(s.feedback_count)
                s.complete_request()
                s.enter_idle(sample,context=context(slot.f),source_ref=slot.slot.source_ref,
                             retirement_record={'synthetic_prior_delivery':True})
        assert peer.session.feedback_count==failed.session.feedback_count
    assert failed.session.last_hold['passed'] and peer.session.historical_positioned
    # Bridge tests exercise real retirement. Here supply its boundary to the physical session.
    s=failed.session
    s.phase='REQUEST_CANCELLED'
    retired=dict(cpu_prior_release=True)
    sample=failed.slot.sample
    ctx=context(failed.f)
    s.enter_idle(sample,context=ctx,source_ref=failed.slot.source_ref,retirement_record=retired)
    ctx['maintenance_scope']=dict(robot_id=1,reference_sha256=s.idle_reference_digest,
                                   view_identity=ctx['view_identity'],Ak_identity={'cpu':True})
    qr,vr=s.prepare(sample,context=ctx,source_ref=failed.slot.source_ref)
    np.testing.assert_array_equal(qr,s.cancel_reference)
    assert not np.any(vr) and s.phase=='IDLE_MAINTENANCE'
    next_request=c.scenario.make_request(s.model,'SYNTHETIC_ONLY',1,1)
    s.begin_transport_hold(sample,request=next_request,context=ctx,source_ref=failed.slot.source_ref,
                           completion_record=retired,route_targets=1)
    assert s.phase=='TRANSPORT_JOINT_HOLD' and s.task_id==1 and s.used_task_ids=={1,2}
    qr,vr=s.prepare(sample,context=ctx,source_ref=failed.slot.source_ref)
    np.testing.assert_array_equal(qr,sample['q'])
    assert not np.any(vr)


@pytest.mark.parametrize('source',['departure_deadline','arm_overspeed'])
def test_nonrecoverable_monitor_failure_keeps_original_protection(monkeypatch,source):
    import sys
    monkeypatch.setattr(sys,'meta_path',list(sys.meta_path))
    import numpy as np
    from check_cr12_integrated_positioning import BoundaryFixture, SurfaceStudy, context, pc
    from _cr12_native_position_servo import NativePositionServo
    from _cr12_surface_contract import SurfaceContract
    c=SurfaceContract(14400,input_path=RECOVERY_INPUT)
    fixture=BoundaryFixture(c,1,2,SurfaceStudy(1,c.scenario))
    s=fixture.session
    segment=fixture.departure() if source=='departure_deadline' else s.segment
    drive=NativePositionServo(fixture.f.art,c.servo_settings,['fixture',1,'capture'])
    count=segment.total_steps if source=='departure_deadline' else 1
    with pytest.raises(pc.PoseCheckError) as error:
        for k in range(1,count+1):
            before=fixture.slot.sample
            qr,vr=s.prepare(before,context=context(fixture.f),source_ref=fixture.slot.source_ref)
            cmd=drive.prepare(drive.owner,before['clock'][0],before['q'],before['dq'],qr,vr,None)
            writes=[]
            drive.commit(drive.owner,cmd,lambda:before['clock'],writes.append)
            pos,vel=writes[0]['target_calls']
            s.commits+=1
            s.pending=s.last_committed=dict(command_id=s.commits,clock=before['clock'],owner=drive.owner,
                q_ref=pos['getter'].tolist(),dq_ref=vel['getter'].tolist(),mode='native_position_velocity')
            s._last_actual=before
            sample=fixture.set_pose(segment.q0,before['body_poses']['agv'],before['clock'][0]+1,
                                    np.full(6,2.1) if source=='arm_overspeed' else np.zeros(6))
            s.observe(sample,context=context(fixture.f),source_ref=fixture.slot.source_ref)
    assert k==count and s.deadline_failure is None and s.phase!='CANCEL_HOLD'
    if source=='departure_deadline':
        assert s.failure is not None and error.value is s.monitor.failure and error.value.category=='TIMEOUT'
    else:
        assert 'speed' in str(error.value).lower() and s.feedback_count==0 and s.pending is not None


def test_bounded_collector_mixed_release_and_new_claim():
    import torch
    from test_cr12_shared_requests_camera import SharedCameraFixture
    from _cr12_bounded_continuous_training import BoundedTrainingEpisode
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_history import BoundedHistoryCollector
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_models import build_bounded_policy_models,bounded_policy_values
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningProfileV1
    x=SharedCameraFixture()
    threads=torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        b=x.bridge
        ep=BoundedTrainingEpisode(b,capacity=PolicyCapacity(10,300),taskset_id='cpu-shared',samples=x.samples(1))
        profile=Cr12LearningProfileV1()
        models=build_bounded_policy_models(observation=ep.current.observation,model_args=profile.model_args(),device='cpu')
        with torch.no_grad():
            for actor,priorities in zip(models.actors,[(0,1),(2,0)]):
                bias=list(actor.actor.parameters())[-1]
                bias[priorities[0]]=100.;bias[priorities[1]]=50.
        history=BoundedHistoryCollector(buffer_args=dict(profile.algo_args(),episode_length=3,n_rollout_threads=1),
                                      initial=ep.current,source_namespace=ep.namespace,behavior_policy_version='cpu-frozen')
        for i in range(3):
            def advance(_):
                dec=x.begin()
                if i==0:
                    assert dec['effective']==[[0,2]]
                    x.team.start_positioning(0,x.wall)
                    x.team.cancel_before_on(0,x.wall)
                    x.start_capture((1,))
                if i==1:
                    assert dec['decision_valid']==[[[False],[False]]]
                    x.data_off((1,))
                if i==2:
                    assert dec['legal_mask'][0][0][:2]==[False,True] and dec['legal_mask'][0][1][0]
                    assert dec['decision_valid']==[[[True],[True]]] and dec['effective']==[[1,0]]
                    x.start_capture((0,1));x.data_off((0,1))
                x.intervals()
                step=b._last_step
                physical={r:dict(physics_step=step,holding=True,native_valid=True,continuous_hold=True,joint_pending=False,
                          hold_basis='cancel_reference' if r==0 and i<2 else 'scanner_task') for r in (0,1)}
                cancels={}
                if i==1:
                    cancels[0]=dict(capture_id=x.team.ids[0]['capture_id'],start_step=3,step=15,deadline=12,
                                    fixed_feedbacks=12,entry_q=[0]*6,endpoint_q=[1]*6,target_error_ratio=8.)
                b.finish_block(x.samples(step),physical,complete=[(),(1,),(0,1)][i],cancelled=cancels)
            obs=ep.current.observation
            value,rnn=bounded_policy_values(models=models,observation=obs,rnn_states=obs.actor_obs.new_zeros((1,*models.rnn_shape)),
                                           masks=obs.actor_obs.new_ones((1,1)))
            effective,reward=ep.advance(models,advance)
            ep.current=ep.lift(b.capture_learning_bundle())
            history.append(slot=i,effective=effective,reward=reward,next_decision=ep.current,value_preds=value,
                           next_critic_rnn=rnn,behavior_policy_version='cpu-frozen',next_source_namespace=ep.namespace)
            assert reward.team_reward.item()==pytest.approx([-.0004,.9996,1.9996][i],abs=1e-7)
            policy_sample=effective.resolver_result.receipt.sample
            assert torch.equal(history.critic_buffer.share_obs[i],obs.semantic_share_obs)
            assert history.critic_buffer.rewards[i].item()==pytest.approx(reward.team_reward.item())
            assert history.records[i].behavior_policy_version=='cpu-frozen'
            if i==1:
                assert (policy_sample.policy_raw_capacity==-1).all() and torch.isnan(policy_sample.behavior_logprob).all()
            else:
                assert policy_sample.policy_raw_capacity[0,:2,0].tolist()==([0,2] if i==0 else [1,0])
            out=b.blocks[-1]['outcome']
            if i==0:
                assert out['updated_ownership'][0][0]==0 and not any(out['released_tasks'][0])
            if i==1:
                assert out['updated_ownership'][0][0]==-1 and out['updated_task_state'][0][0]==0
            assert out['updated_failed_pairs'][0][0][0]==(i>=1)
        assert history.full and len({r.transition_keys[0] for r in history.records})==3
        assert b.counts['business_intervals']==36 and b.counts['receipt_count']==4
        assert [a['receipt'].pending.outcome for a in x.team.archives if a['ids']['task_id']==0]==['cancelled','completed']
    finally:
        torch.set_num_threads(threads)
        x.close()


@pytest.mark.parametrize('deadline_offset',[5,12])
def test_m3_five_bindings_and_independent_business_replay(monkeypatch,tmp_path,deadline_offset):
    import sys
    monkeypatch.setattr(sys,'meta_path',list(sys.meta_path))
    import copy
    from fractions import Fraction
    from types import SimpleNamespace
    import numpy as np
    from test_cr12_layout_b_integration import Fixture
    from test_cr12_multi_robot_bridge import B
    from _cr12_multi_robot_business_review import BusinessCameraSink
    from _cr12_surface_contract import SurfaceContract
    from _cr12_reselected_control import ActualStartReference
    from _cr12_asset_math import JOINT_LIMITS
    from _cr12_mobile_base import se2_pose
    c=SurfaceContract(12000,input_path=RECOVERY_INPUT)
    s=c.scenario
    x=Fixture(scenario=s,build_bridge=False)
    x.frame,x.source,x.wall,x.outer=100,Fraction(5),0.,0
    def emit(event,**p):
        x.events.append((event,B.plain(p)))
    b=B.MultiRobotLifecycleBridge(run_instance_id='s3b-m3-cpu',scenario=s,problem_provider=s.assignment_problem,
          camera_team=x.team,on_new_binding=lambda *a:None,camera_config=SimpleNamespace(near_m=.01,far_m=10.,
          horizontal_fov_deg=60.),arm_reach_m=3.,proposal_method=c.METHOD,emit=emit,
          initial_task_ids=c.settings['initial_task_ids'],followup_task_ids=c.settings['followup_task_ids'])
    x.bridge=b
    from _cr12_nearest_reward import NearestRewardObservation
    from _cr12_surface_delivery_review import SurfaceDeliveryReview
    b.nearest_reward=NearestRewardObservation(b,tmp_path/'nearest_reward.jsonl')
    from _cr12_multi_robot_runtime import MultiRobotRuntime, Slot
    slots=[Slot(r) for r in range(3)]
    observed=[]
    def noop(*args,**kwargs):
        pass
    def observe(robot,sample,**kwargs):
        session=slots[robot].session
        assert session.pending==sample['clock'][0]-1
        session.pending=None
        observed.append((robot,sample['clock'][0]))
        row=dict(clock=list(sample['clock']))
        if robot==1 and deadline_now:
            row['arm_deadline_failure']=proof
            session.phase='CANCEL_HOLD'
            emit('arm_positioning_feedback',robot_id=robot,evidence=row)
        return row
    for slot in slots:
        slot.adapter=SimpleNamespace(arm_session=SimpleNamespace(phase='ARM_POSITIONING',pending=None),
            observe_arm=lambda sample,robot=slot.robot,**kw:observe(robot,sample,**kw))
    def dispatch():
        for slot in slots:
            assert slot.session.pending is None
            slot.session.pending=step
    # Synthetic source, device reads and writer. The real callback owns slot order and interval accounting.
    runtime=SimpleNamespace(slots=slots,bridge=b,_business_started=True,scenario=s,_waiting_main=False,
        protocol_callback_attempts=0,protocol_callbacks=0,failed_closeout_enabled=False,
        initialization_boundary_reached=True,tracking_diagnostic=None,servo_team=None,
        team=SimpleNamespace(capture_boundary=lambda:dict(samples=x.samples(step),contacts=[None]*3)),
        _source_ref=lambda r,sample:dict(physics_step=sample['clock'][0],robot_id=r,source_ref=f'cpu-{r}-{step}'),
        _guard=noop,_source_checks=noop,_complete_source_receipt=noop,_common_geometry=noop,
        _cache_camera_context=noop,_camera_tick=noop,_capture_context=lambda r:{},_dispatch=dispatch,
        native_clock=lambda:(step,step/120),clock=lambda:dict(phase='cpu',step=step),event=emit)
    def moving(r):
        ids=x.team.ids[r];t=ids['task_id'];base=se2_pose(*s.station(r,t))
        segment=ActualStartReference(dict(q=np.zeros(6),body_poses=x.model.forward(np.zeros(6),base)),
            s.world_goal(t),x.model,JOINT_LIMITS,s.endpoint_seeds[r,t],scenario=s,robot=r)
        x.team.start_positioning(r,x.wall,session=SimpleNamespace(robot_id=r,task_id=t,segment=segment,
            request=s.make_request(x.model,b.run_instance_id,r,t)))
    def complete(robots):
        x.wall+=.1;x.source+=1
        for port in x.runtimes.values():
            port.source_now=x.source
        for r in robots:
            moving(r)
            x.team.observe_tick(r,dict(step=1,controlled_time_s=1/120,physics_time_s=b._last_step/120,
                pose_reached=True,dq=[0.]*6,sample=dict(stable_samples=121,stable_span_s=1.,
                target_position_error_m=0.,target_orientation_error_rad=0.)),updates_enabled=False,now=x.wall)
            x.team.begin_capture(r,x.wall)
        TeamFixture.data_off(x,robots)
    try:
        for i,robots in enumerate([(2,),(0,),(),(0,2)]):
            step=b._last_step or 1
            samples=x.samples(step)
            emit('m2_source_boundary',samples=samples)
            facts={r:dict(source_valid=True,budget_ready=True,pending_clear=True,motion_ready=True,hold_verified=True,
                      boundary=dict(physics_step=step,physics_time=step/120)) for r in range(3)}
            dec=b.begin_block(samples,facts)
            if i==0:
                b.set_business_origin(3,3/120)
                assert dec['effective']==[[0,2,3]]
                moving(1)
            if i==1:
                assert dec['effective'][0][2]==-1
            if i==3:
                assert dec['effective']==[[1,-1,2]] and not dec['legal_mask'][0][1][2]
            complete(robots)
            for n in range(1,13):
                step=b._last_step+1
                deadline_now=i==1 and n==deadline_offset
                if i==0 and n==1:
                    for slot in slots:
                        slot.session.pending=step-1
                if deadline_now:
                    cap=x.team.ids[1]['capture_id']
                    proof=dict(capture_id=cap,step=step,start_step=step-12,deadline=12,entry_q=[0.]*6,
                               endpoint_q=[1.]*6,target_error_ratio=2.,fixed_feedbacks=12)
                MultiRobotRuntime.callback(runtime,None,1/120,None)
                assert observed[-3:]==[(r,step) for r in range(3)]
                assert runtime._waiting_main==(deadline_now or n==12)
                if deadline_now:
                    x.team.cancel_before_on(1,x.wall)
                    owner=x.team.owners[1]
                    request=x.team.requests[1]
                    with pytest.raises(Exception):
                        owner.eligible_to_cancel(x.team.ids[1],hold_verified=True)
                    from unittest.mock import patch
                    from threading import Lock
                    with patch.object(owner,'_drawable_scan',SimpleNamespace(lock=Lock(),pending={'generation':0}),create=True):
                        x.outer+=1
                        assert not x.team.observe_outer(x.outer,x.wall)[1]['confirmed']
                    metadata=dict(capture_id=cap)
                    with patch.object(owner,'_raw_snapshot',dict(metadata=metadata)):
                        x.outer+=1
                        assert not x.team.observe_outer(x.outer,x.wall)[1]['confirmed']
                    x.outer+=1
                    off=x.team.observe_outer(x.outer,x.wall)[1]
                    assert off['confirmed'] and off['off_policy']=='never_on_no_data_v1'
                    assert off['opportunity_count']==off['quiet_opportunities']==0 and not off['diagnostic_quiet_confirmed']
                    assert request.state=='FAILED_OFF' and not request.acquired and b.adapter.binding_for(1) is not None
                if runtime._waiting_main:
                    # Emulate common main service and next write after the boundary is settled.
                    if n<12:
                        dispatch()
                    runtime._waiting_main=False
            bounds={r:dict(physics_step=step,native_valid=True,joint_pending=False,holding=True,continuous_hold=True,
                           hold_basis='cancel_reference' if r==1 and i==2 else 'scanner_task') for r in range(3)}
            if i==2:
                emit('arm_positioning_feedback',robot_id=1,evidence=dict(cancel_hold=dict(passed=True,continuous=True,clock=[step,step/120])))
            samples=x.samples(step)
            emit('m2_source_boundary',samples=samples)
            b.finish_block(samples,bounds,complete=robots,cancelled={1:proof} if i==2 else {})
            if i<3:
                dispatch()
        assert runtime.protocol_callbacks==48 and len(set(observed))==3*48
        assert b.counts['completion_count']==4 and b.counts['terminal_ack_count']==1
        assert b.counts['bind_count']==b.counts['receipt_count']==b.counts['camera_retire_count']==b.counts['adapter_retire_count']==5
        assert not b.current().lifecycle_state.cumulative_failed_pairs.any()
        def replay(tamper=None):
            sink=BusinessCameraSink(scenario=s,method=c.METHOD,initial_task_ids=c.settings['initial_task_ids'],
                                    followup_task_ids=c.settings['followup_task_ids'])
            for index,(event,payload) in enumerate(x.events):
                row=dict(event=event,**copy.deepcopy(B.plain(payload)))
                if tamper=='mask' and event=='m2_block_begin' and row['block_index']==4:
                    row['legal_mask'][0][1][2]=True
                if tamper=='open' and event=='m2_block_begin' and row['block_index']==4:
                    row['open_lifecycle']['ownership'][0][2]=1
                if tamper=='failed_pair' and event=='m2_block_complete' and row['cancelled']:
                    row['outcome']['new_failed_pairs'][0][1][2]=False
                if tamper=='receipt' and event=='m2_receipt' and row['receipt']['outcome']=='cancelled':
                    row['receipt']['outcome']='completed'
                if tamper=='close' and event=='m2_camera_cancel_before_on':
                    row['evidence']['boundary']['generation']+=1
                if tamper=='never_on' and event=='m2_camera_off_observation' and row['evidence'].get('off_policy')=='never_on_no_data_v1' and row['evidence']['confirmed']:
                    row['evidence']['pre_on']['active_generation']=row['evidence']['pre_on']['generation']
                sink.consume(row,dict(journal_sequence=index+1))
            sink.finish()
            return sink.summary()
        surface=SurfaceDeliveryReview(tmp_path,c)
        for index,(event,payload) in enumerate(x.events):
            surface.consume(dict(event=event,**B.plain(payload)),dict(journal_sequence=index+1))
        surface.finish()
        assert not surface.errors and not surface.complete and len(surface.released)==1 and len(surface.deliveries)==4
        rewards=[json.loads(line) for line in (tmp_path/'nearest_reward.jsonl').read_text().splitlines()]
        assert [v['team_reward'] for v in rewards if v['event']=='reward']==pytest.approx([.9996,.9996,-.0004,1.9996])
        summary=replay()
        assert summary['verified'] and summary['failed_pairs']==[(1,2)] and summary['retirements']==5
        assert summary['completed_tasks_by_robot']==[[0,1],[],[2,3]] and summary['request_counts']==[2,1,2]
        for change in ('failed_pair','receipt','close','mask','open','never_on'):
            with pytest.raises(ValueError):
                replay(change)
    finally:
        x.close()


def test_cli_parses_review_budget_without_creating_attempt(monkeypatch):
    import runpy
    import sys
    import _cr12_surface_contract as surface
    entry=ROOT/'scripts/environments/run_cr12_native_bounded_training.py'
    attempt=ROOT/'logs/scan_assignment/s3_c_recovery/launch01/attempt_01'
    class Parsed(Exception):
        pass
    from pathlib import Path
    from types import SimpleNamespace as NS
    from time import monotonic
    from _cr12_m2_a_representative import verify_inputs
    from _cr12_multi_robot_runtime import run_multi_robot_baseline
    import _cr12_m2_a_representative as representative
    from run_cr12_native_bounded_training import child
    from supervise_cr12_carrier_poisson_reference import build_child_environment,build_failed_closeout_administrative_budget
    records=[]
    def capture(*args,**kwargs):
        record=natural_record(*args,**kwargs)
        records.append(record)
        return record
    def before_attempt(path,*args,**kwargs):
        assert path==attempt
        raise Parsed()
    with monkeypatch.context() as parent:
        parent.setattr(surface,'natural_record',capture)
        parent.setattr(Path,'mkdir',before_attempt)
        parent.setattr(sys,'argv',[str(entry),str(attempt),'--surface-input',str(RECOVERY_INPUT),
            '--surface-horizon','14400','--surface-request-wall-s','14400','--surface-owned-wall-s','25200'])
        with pytest.raises(Parsed):
            runpy.run_path(str(entry),run_name='__main__')
    frozen=json.loads(json.dumps(records[0]))
    assert frozen['surface_budget']==dict(horizon=14400,task_wall=14400.,owned_wall=25200.)
    contract=contract_from_record(frozen,offline_review=True)
    assert contract.settings['followup_task_ids']==[1,None,2] and contract.formal_force
    budget=build_failed_closeout_administrative_budget(frozen,started=monotonic(),issued_at_s=monotonic(),
        prior_cumulative_s=0,cumulative_limit_s=25200.,attempt=attempt)
    env,_,_=build_child_environment(frozen,attempt=attempt,administrative_budget=budget)
    assert budget['owned_hard_deadline_s'] is None
    for key in ('CR12_FAILED_CLOSEOUT_BUDGET_JSON','CR12_WAIT_POLICY_JSON'):
        monkeypatch.setenv(key,env[key])
    read=Path.read_text
    monkeypatch.setattr(Path,'read_text',lambda path,*a,**kw:
        json.dumps(frozen) if path==attempt/'pilot.json' else read(path,*a,**kw))
    def before_app(f):
        assert f==frozen and contract_from_record(f).scenario.fixed_entry_reference_pair==(1,2)
        raise Parsed()
    monkeypatch.setattr(representative,'contract_from_record',before_app)
    with pytest.raises(Parsed):
        child(attempt)
    def noop(*args,**kw):
        pass
    def outer(*args,runtime_class,**kwargs):
        identity=dict(stage='cpu',stage_id=11,playing=False)
        return runtime_class(execution_case=contract.CASE,run_role=contract.CASE,journal=noop,request_stop=noop,
            identity=identity,native_error_check=noop,view_ready=noop,identity_check=lambda:identity,
            endpoint_state_check=noop,expected_phase=getattr(contract,'EXPECTED_PHASE',None))
    monkeypatch.setattr('run_cr12_carrier_transfer.candidate_outer_steps',outer)
    runtime=run_multi_robot_baseline(NS(output_dir=attempt),frozen,NS(note_stop_intent=noop,mark=noop),
        None,dict(journal=NS(snapshot_prefix=lambda:{})),candidate_contract=contract)
    assert runtime.scenario is contract.scenario and runtime.scenario.fixed_entry_reference_pair==(1,2)
    assert runtime.nearest_reward_path==attempt/'nearest_reward.jsonl' and runtime.bounded_episode is None



def test_previous_off_cannot_qualify_next_cancel():
    x=TeamFixture()
    try:
        x.begin();x.start_capture((0,))
        with pytest.raises(ValueError):
            x.team.cancel_before_on(0,x.wall)
        x.data_off((0,));x.intervals();x.finish((0,));x.begin()
        owner=x.team.owners[0];prior=x.team.deliveries[0]
        assert owner._off['confirmed'] and prior.pending.custody is not None
        x.team.start_positioning(0,x.wall);x.team.cancel_before_on(0,x.wall)
        assert not owner._off['confirmed']
        with pytest.raises(Exception):
            owner.eligible_to_cancel(x.team.ids[0],hold_verified=True)
        x.data_off(())
        from threading import Lock
        from types import SimpleNamespace
        from unittest.mock import patch
        with patch.object(owner,'_drawable_scan',SimpleNamespace(lock=Lock(),pending={'generation':owner._bound_generation}),create=True):
            with pytest.raises(Exception,match='no-data close'):
                owner.eligible_to_cancel(x.team.ids[0],hold_verified=True)
        proof=owner.eligible_to_cancel(x.team.ids[0],hold_verified=True)
        owner.assert_off('cpu-intervening-read')
        with pytest.raises(Exception):
            with owner.cancel_evidence_guard(x.team.ids[0],hold_verified=True,expected_revision=proof['evidence_revision']):
                pytest.fail('stale evidence entered guard')
        assert owner.retired_captures()[0].receipt is prior
        owner._record_error('synthetic_device_error',RuntimeError('CPU backend error'),close_invalid=True)
        assert not x.team.boundary_facts(0,x.bridge.adapter.binding_for(0))['resource_healthy']
        with pytest.raises(Exception):
            owner.eligible_to_cancel(x.team.ids[0],hold_verified=True)
    finally:
        x.close()

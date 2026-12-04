"""Replay the production departure from a synthetic retired t1 boundary, using NumPy device doubles."""
import copy
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest
from _cr12_arm_positioning_session import plain
from _cr12_identifiable_translation_adapter import ActualOnlyController
from _cr12_multi_robot_control import MultiRobotArmSession
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_surface_contract import SurfaceContract,REVIEWED,ROUTED
from _cr12_demo_spec import motion_for
from _cr12_mobile_base import se2_pose
from _cr12_pose_control import CommandIntegrator
from review_cr12_surface_schedule import SurfaceStudy


@pytest.mark.parametrize('mode',['legacy_direct','reviewed_direct','departure','routed_direct','routed_detour','routed_departure','routed_no_path'])
def test_departure_journal_through_transport(mode,tmp_path):
    from test_cr12_shared_requests_control import shared_arm_fixture
    from test_cr12_arm_positioning_adapter import context,receipt
    from test_cr12_multi_robot_control import native_sample
    routed=mode.startswith('routed')
    departure=mode in ('departure','routed_departure')
    r,prior,target=(0,3,0) if mode in ('routed_detour','routed_departure','routed_no_path') else (1,1,2)
    c=SurfaceContract(30000,input_path=ROUTED if routed else REVIEWED)
    scene=c.scenario
    study=SurfaceStudy(r,scene)
    contexts=[dict(ctx,model=study.model,scenario=scene.identity()) for ctx in study.contexts]
    contexts[r]=dict(study.guard,model=study.model,scenario=scene.identity())
    context_all=dict(robots=contexts,scenario=scene.identity())
    sink=NumericSourceSink(context_all,scenario=scene)
    f,_,kw=shared_arm_fixture(robot=r,task=prior,scenario=scene,begin=False)
    adapter=f.adapter
    adapter.execution_scenario=scene
    base=se2_pose(*scene.station(r,prior))
    q=np.array(scene.endpoint_seeds[r,prior])
    if not departure:q=np.array(c.departure_waypoints[f'r{r}_t{prior}'])
    sample=native_sample(f,1025,q=q,base=base)
    old=ActualOnlyController(q,profile=motion_for(scene.profile,scenario=scene))
    session=MultiRobotArmSession(sample,profile=scene.profile,model=adapter.model,request=kw['request'],
        old_controller=old,context=context(f),source_receipt=receipt(sample),baseline_completed=2,
        source_ref={},record=adapter._emit,first_arm_boundary=1025,scenario=scene)
    adapter.arm_session=session
    session.phase='REQUEST_COMPLETE'
    session.last_feedback=dict(clock=list(sample['clock']))
    previous=dict(fixture='synthetic retired t1',task_id=prior)
    state=dict(controller=CommandIntegrator(q,profile=old.profile),request=session.request,phase='REQUEST_COMPLETE',
        pending=None,command=None,request_index=0,context=context(f),identity=hex(id(session.controller)),intent=None)
    sink.controls[r]=state
    sequence=0
    def emit(row):
        nonlocal sequence
        sequence+=1
        # Exercise serializable producer values and the incremental consumer's public interface.
        row=json.loads(json.dumps(plain(dict(row,robot_id=r))))
        assert sink.consume(row,dict(journal_sequence=sequence)),sink.failure
        return dict(last_sequence=sequence)
    def source(sample):
        sink.sources[r]=copy.deepcopy(sample)
        seq=emit(dict(event='mounted_native_sample',sample=sample))['last_sequence']
        return dict(event='mounted_native_sample',journal_sequence=seq,robot_id=r,
            physics_step=sample['clock'][0],clock=list(sample['clock']))
    def drain():
        for row in f.rows:
            if row['event'].startswith(('arm_positioning_','mounted_native_return','mounted_native_getter')):
                emit(row)
        f.rows.clear()
    new=scene.make_request(adapter.model,'SYNTHETIC_ONLY',r,target)
    identity=dict(robot_id=r,task_id=target,capture_id='synthetic_new',claim_token=3,attempt_id='next',goal_id=f't{target}',
        source_store_version=7,committed_store_version=8)
    binding=NS(task_id=target,summary=lambda:identity)
    slot=NS(robot=r,sample=sample,request=new,requests_started=2,binding=binding,source_ref=source(sample),
        phase='CLAIMED',departure_wait_deferred=False,session=session,delivery=NS(summary=lambda:previous))
    emit(dict(event='m2_camera_retired',receipt=previous))
    emit(dict(event='m2_adapter_retired',receipt=previous))
    emit(dict(event='m2_binding',binding=identity))
    emit(dict(event='m2_camera_bound',binding={k:v for k,v in identity.items() if not k.endswith('store_version')}))
    f.rows.clear()
    def event(kind,**fields):
        drain()
        if kind=='m3n4_departure_start':
            bad=copy.copy(sink)
            wrong=dict(fields,source_ref=dict(fields['source_ref'],journal_sequence=0))
            assert not bad.consume(dict(event=kind,**wrong),dict(journal_sequence=sequence+1))
        if kind=='m2_route_begin':
            bad=copy.copy(sink)
            import _cr12_task_station_planar_contract as planar
            wrong_start=copy.deepcopy(slot.sample)
            wrong_start['carrier']['pose_xyzw'][0]+=np.float32(.00015)
            wrong_start['carrier']['pose_xyzw']=wrong_start['carrier']['pose_xyzw'].astype(np.float32)
            wrong_start['body_poses']['agv'][0,3]+=.00015
            wrong_plan=planar.compile_trajectory(wrong_start,profile=c.CANDIDATE,robot_id=r,task_id=target,
                first_route=False,scenario=scene,planning_policy=scene.planning_policy,**sink._route_arguments(r))
            wrong=dict(fields,plan=wrong_plan)
            assert not bad.consume(dict(event=kind,**wrong),dict(journal_sequence=sequence+1))
            assert 'compiled route' in bad.failure['message']
            if routed:
                for key in ('station','point_to_point','targets_xyzw'):
                    altered=dict(fields['plan'])
                    if key=='point_to_point':
                        altered[key]=dict(altered[key],waypoints=list(reversed(altered[key]['waypoints'])))
                    else:
                        altered[key]=np.array(altered[key]).copy()
                        altered[key].flat[0]+=.01
                    bad=copy.copy(sink)
                    assert not bad.consume(dict(event=kind,**dict(fields,plan=altered)),dict(journal_sequence=sequence+1))
                    assert 'compiled route' in bad.failure['message']
        return emit(dict(event=kind,**fields))
    team=NS(bridge=NS(require_task_write=lambda *args,**kw:None),_business_started=True,
        native_clock=lambda:slot.sample['clock'],_handoff_active=True,profile=c,scenario=scene,
        _planning_arguments=lambda:dict(planning_policy=scene.planning_policy),context=context_all,
        _capture_context=lambda r:context(f),event=event)
    team.slots=[NS(sample=v) for v in study.parked]
    team._blocked_route_candidate=MultiRobotRuntime._blocked_route_candidate.__get__(team)
    team.slots[r]=slot
    for j in range(len(team.slots)):
        if j!=r:sink.sources[j]=team.slots[j].sample
    slot.carrier_returns=0
    team._carrier_limit=lambda robot:scene.execution_contract()['carrier_limits'][robot]
    sink.route_history[r]=[dict(task_id=prior)]
    sink.routes[r]=dict(metrics=dict(measurements=1))
    sink.route_rows[r]=1
    if mode=='legacy_direct':
        team.profile=NS(CANDIDATE=c.CANDIDATE)
    if mode=='routed_no_path':
        from _cr12_point_to_point import RouteUnavailable
        occupied=study.model.forward(np.zeros(6),se2_pose(*scene.station(r,target)))
        team.slots[1].sample=dict(body_poses=occupied)
        sink.sources[1]=team.slots[1].sample
        with pytest.raises(RouteUnavailable) as raised:
            MultiRobotRuntime._begin_route.__wrapped__(team,slot)
        assert raised.value.route['selection']=='goal_blocked' and sink.failure is None
        assert sink.route_rows[r]==1 and slot.phase=='CLAIMED' and slot.carrier_returns==0
        (tmp_path/'departure_case.json').write_text(json.dumps(dict(mode=mode,route=raised.value.route)))
        return
    MultiRobotRuntime._begin_route.__wrapped__(team,slot)
    if not departure:
        assert slot.phase=='ROUTE' and state['phase']=='TRANSPORT_JOINT_HOLD' and not sink.departures
        assert sink.route_rows[r]==0 and sink.routes[r]['target_count']==slot.plan['target_count']
        if mode=='routed_detour':assert slot.plan['point_to_point']['selection']=='detour'
        else:assert slot.plan['target_count']==4975
        if routed:
            from _cr12_multi_robot_control import validate_slot_source
            team._guard=lambda:None
            team.bridge._admission=object()
            team.target_attempts=team.target_returns=slot.carrier_attempts=0
            slot.adapter=adapter
            packet=slot.plan['targets_xyzw'][:1]
            indices=np.array([0],dtype=np.uint32)
            slot.carrier_scope=dict(used=False,target=packet,indices=indices,clock=team.native_clock(),
                binding=binding,Ak=team.bridge._admission,target_index=0)
            sink.baseline=list(sample['clock'])
            sink.last_common_clock=list(sample['clock'])
            sink.last_common_carriers=list(slot.plan['C'][:1])*3
            MultiRobotRuntime._carrier_submit.__wrapped__(team,r,packet,indices)
            np.testing.assert_allclose(adapter.raw_carrier.command, slot.plan['C'][0],atol=1e-12)
            current=native_sample(f,1026,q=q,base=adapter.raw_carrier.command@slot.plan['M0'])
            sink.previous[r]=sample
            source(current)
            checks=validate_slot_source(current,sample,robot_id=r,phase='TRANSPORT_JOINT_HOLD',plan=slot.plan,
                route_baseline=sample,route_row=1,scenario=scene)
            assert checks['passed'],checks['failures']
            state['last']=None
            emit(dict(event='m2_slot_source',phase='TRANSPORT_JOINT_HOLD',task_id=target,clock=current['clock'],
                source_receipt=receipt(current),checks=checks,route_row=1))
            assert sink.carrier_counts[r]['consumed']==1 and sink.route_rows[r]==1
            prefix=copy.copy(sink)
            prefix.finish()
            assert prefix.verified and not prefix.complete
        (tmp_path/'departure_case.json').write_text(json.dumps(dict(mode=mode,targets=slot.plan['target_count'],departure=False,carrier_counts=sink.carrier_counts[r],verified_prefix=routed)))
        return
    assert slot.phase=='DEPARTING' and state['departing']
    for n in range(1,session.segment.total_steps+1):
        source_ref=slot.source_ref
        cmd=adapter.prepare_arm(sample,context=context(f),source_ref=source_ref,predicted_guard=kw['predicted_guard'])
        proposal=cmd['proposal']
        # The common team geometry sink is tested independently. Supply its checked candidate here.
        sink.last_common_clock=list(sample['clock'])
        sink.last_common_q=[None]*3
        sink.last_common_q[r]=proposal.q
        if n==1:
            bad=copy.copy(sink)
            # Ordered readback without its matching preceding command cannot verify.
            assert not bad.consume(dict(event='arm_positioning_commit_ready',robot_id=r,
                command_id=1,generation_before=0),dict(journal_sequence=sequence+1))
        adapter.submit_prepared_arm(cmd,sample,context=context(f),source_ref=source_ref)
        drain()
        f.fx.dq=proposal.dq.astype(float)
        sample=native_sample(f,1025+n,q=proposal.q,base=base)
        f.rows.clear()
        slot.source_ref=source(sample)
        session.observe(sample,context=context(f),source_ref=slot.source_ref)
        drain()
        if n==1:
            assert sink.departures[0]['feedback']==1 and not sink.departures[0]['stable']
            prefix=copy.copy(sink)
            prefix.finish()
            assert prefix.verified and not prefix.complete and prefix.departures[0]['route_clock'] is None
            bad=copy.copy(sink)
            assert not bad.consume(dict(event='m2_camera_on',robot_id=r),dict(journal_sequence=sequence+1))
        if session.monitor.reached:break
    slot.sample=sample
    assert sink.departures[0]['stable'] and state['positioned'] is None
    MultiRobotRuntime._begin_route.__wrapped__(team,slot)
    assert sink.failure is None and sink.departures[0]['route_targets']==slot.plan['target_count'] and slot.phase=='ROUTE'
    assert state['phase']=='TRANSPORT_JOINT_HOLD' and np.array_equal(state['reference'],sample['q'])

    (tmp_path/'departure_case.json').write_text(json.dumps(dict(mode=mode,segment=sink.departures[0],counts=sink.counts[r],last_sequence=sequence)))

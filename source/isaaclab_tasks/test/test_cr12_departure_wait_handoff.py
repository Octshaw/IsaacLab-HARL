"""CPU boundary tests for a refused departure while the dynamic base is settling."""
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'scripts/environments'))
from _cr12_multi_robot_runtime import MultiRobotRuntime, ReferenceFailure, Slot


def runtime_at_departure():
    rt = object.__new__(MultiRobotRuntime)
    rt.slots = [Slot(i) for i in range(3)]
    rt._business_started = rt._handoff_active = True
    rt._initial_post = 2
    rt._remember_failure = Mock()
    rt._guard = Mock()
    rt.profile = NS()
    rt.scenario = NS(departure_contract='cr12_explicit_point_to_point_v1')
    rt.context = dict(robots=[{} for _ in rt.slots])
    rt.bridge = NS(finished=False,block_ready=False,_block_start=98,_admission=object(),require_task_write=Mock())
    rt.event = Mock()
    rt.servo_team = NS(prepare=Mock(side_effect=lambda s: dict(robot=s.robot)),commit=Mock())
    rt._effort_geometry = Mock()
    rt.route_admission = NS()
    for slot in rt.slots:
        slot.sample = dict(clock=[100,100/120],dq=np.zeros(6),carrier=dict(link_velocity_w=np.zeros(6)),
                           body_link_velocity_w=[np.zeros(6)])
        slot.source_valid = True
        slot.binding = NS(task_id=slot.robot,summary=Mock())
        slot.request = object()
        slot.adapter = NS(arm_session=NS(phase='ARM_POSITIONING'),submit_carrier_target=Mock())
    mover = rt.slots[1]
    mover.phase = 'DEPARTING'
    mover.requests_started = 2
    mover.plan = dict(target_count=5)
    mover.route_submitted = mover.route_completed = 5
    mover.delivery = object()
    mover.sample['body_link_velocity_w'][0][3] = .0006
    mover.session.__dict__.update(segment_kind='DEPARTURE',task_id=1,feedback_count=4,commits=4,pending=None,
                                  command=None,monitor=NS(reached=True),standard_servo=True,
                                  last_committed=dict(mode='native_position_velocity'),last_feedback=dict(clock=[100,100/120]))
    rt.native_clock = lambda: mover.sample['clock']
    rt.slots[0].phase = 'ROUTE'
    rt.slots[0].plan = dict(C=[np.eye(4)],metrics=dict(submissions=1),targets_xyzw=np.zeros((1,7),np.float32))
    rt.slots[2].phase = 'ARM'
    return rt,mover


def test_deferred_robot_and_both_peers_share_the_original_dispatch():
    rt,s = runtime_at_departure()
    ids = (s.binding,s.request)
    with patch('_cr12_multi_robot_runtime.scene.validate_slot_geometry',return_value={'status':'PASS'}), \
            patch('_cr12_multi_robot_runtime.planar.compile_trajectory',side_effect=AssertionError('unexpected recompile')):
        assert not rt._wait_continuation_route(s,{'reason':'peer occupancy'})
        rt._dispatch()
    assert s.departure_wait_deferred and s.phase=='DEPARTING' and s.continuation_wait is None
    assert (s.binding,s.request)==ids and s.route_submitted==5
    s.adapter.submit_carrier_target.assert_not_called()
    assert [args.args[0].robot for args in rt.servo_team.commit.call_args_list]==[0,1,2]
    rt._effort_geometry.assert_called_once()
    rt.slots[0].adapter.submit_carrier_target.assert_called_once()
    assert rt.slots[0].route_submitted==1 and rt.slots[2].commands_this_boundary


@pytest.mark.parametrize('linear,angular',[(.0006,.0006),(.0006,0.),(0.,.0006)])
def test_unsettled_departure_keeps_original_segment(linear,angular):
    rt,s = runtime_at_departure()
    s.sample['body_link_velocity_w'][0][:]=[linear,0,0,angular,0,0]
    with patch('_cr12_multi_robot_runtime.scene.validate_slot_geometry',return_value={'status':'PASS'}):
        assert not rt._wait_continuation_route(s,{})
    assert s.departure_wait_deferred and s.session.segment_kind=='DEPARTURE'
    assert s.route_wait_inputs is None and s.continuation_wait is None


def test_nonfinite_or_moving_carrier_does_not_gain_a_hold():
    rt,s = runtime_at_departure()
    for field,val in [(s.sample['body_link_velocity_w'][0],np.nan),(s.sample['carrier']['link_velocity_w'],.02)]:
        field[0]=val
        with pytest.raises(ReferenceFailure,match='moving base or joint'):
            rt._wait_continuation_route(s,{})
        field[0]=0
    assert not s.departure_wait_deferred


def test_parked_feedback_must_still_qualify_at_the_current_departure_endpoint():
    rt,slot = runtime_at_departure()
    slot.departure_wait_deferred = True
    slot.sample['body_link_velocity_w'][0][:] = 0.
    slot.session.last_feedback['departure_monitor'] = {'status': 'RUNNING'}
    with patch('_cr12_multi_robot_runtime.scene.validate_slot_geometry',return_value={'status':'PASS'}), \
            patch('_cr12_multi_robot_runtime.planar.compile_trajectory',side_effect=AssertionError('premature launch')):
        rt._begin_route(slot)
    assert slot.session.monitor.reached and slot.departure_wait_deferred
    assert slot.phase == 'DEPARTING' and slot.continuation_wait is None


def test_completed_pair_can_skip_motion_only_after_the_original_measured_window():
    import _cr12_pose_control as pc
    rt,mover=runtime_at_departure()
    rt.profile.observation_vnext=True
    rt.slots=[mover]
    mover.robot=0
    mover.session.phase='REQUEST_COMPLETE'
    mover.session.last_hold={'passed':True}
    mover.session.hold_failure=None
    mover.departure_goal_local=pc.scanner_from_ee(np.eye(4))
    mover.sample['body_poses']={'agv':np.eye(4),'link_6':np.eye(4)}
    with patch('_cr12_multi_robot_runtime.scene.validate_slot_geometry',return_value={'status':'PASS'}):
        for step in range(121):
            mover.sample['clock']=[step,step/120]
            mover.session.last_hold['clock']=list(mover.sample['clock'])
            rt._observe_delivered_target(mover)
            row=rt._physical_boundaries()[0]
            assert row['robot_ready']==(step==120)
            assert row['retraction_pending']==(step<120)
            assert row['retraction_feedback_valid']==(step==120)
        mover.sample['body_poses']['link_6'][0,3]+=.05
        mover.sample['clock']=[121,121/120]
        rt._observe_delivered_target(mover)
        assert not mover.departure_already_stable
        assert rt._physical_boundaries()[0]['retraction_pending']


def test_ownerless_moving_feedback_and_confirmed_endpoint_are_distinct():
    rt,s=runtime_at_departure()
    rt.profile.observation_vnext=True
    rt.slots=[s]
    s.phase='RETRACTING'
    s.binding=None
    s.delivery=NS(binding=NS(task_id=2,capture_id='prior'),summary=lambda:{'capture_id':'prior'})
    s.session.last_hold=s.session.hold_failure=None
    s.last_feedback=dict(clock=list(s.sample['clock']),departure_monitor={'status':'RUNNING'})
    moving=rt._physical_boundaries()[s.robot]
    assert moving['native_valid'] and not moving['holding'] and not moving['continuous_hold']
    assert moving['retraction_pending'] and not moving['robot_ready'] and moving['retraction_feedback_valid']
    assert moving['control_segment_id']=='departure:prior'
    rt._scope=Mock()
    rt._capture_context=Mock(return_value={})
    s.last_feedback['departure_monitor']['status']='POSE_REACHED'
    s.session.enter_idle=Mock(side_effect=lambda *a,**k:setattr(s.session,'phase','IDLE_MAINTENANCE'))
    with patch('_cr12_multi_robot_runtime.scene.validate_slot_geometry',return_value={'status':'PASS'}):
        rt._finish_retraction(s)
    confirmed=rt._physical_boundaries()[s.robot]
    assert confirmed['robot_ready'] and confirmed['holding'] and not confirmed['retraction_pending']
    assert confirmed['control_segment_id']=='departure:prior' and confirmed['retraction_feedback_valid']
    assert s.departure_confirmed['clock']==list(s.sample['clock'])


@pytest.mark.parametrize('already_parked',[True,False])
def test_new_claim_inherits_previous_departure_but_wait_keeps_its_own_parking_guard(already_parked):
    rt,s=runtime_at_departure()
    if already_parked:
        s.sample['body_link_velocity_w'][0][:]=0.
    s.phase='CLAIMED'
    s.session.phase='IDLE_MAINTENANCE'
    s.session.segment_kind='IDLE'
    s.session.task_id=2
    s.binding=NS(task_id=1,summary=lambda:{'task_id':1})
    s.delivery=NS(binding=NS(task_id=2,capture_id='prior'),summary=lambda:{'capture_id':'prior'})
    s.departure_confirmed=dict(task_id=2,capture_id='prior',clock=[98,98/120])
    s.session.begin_transport_hold=Mock(side_effect=lambda *a,**k:setattr(s.session,'task_id',1))
    s.session.start_transport_wait=Mock(side_effect=lambda:setattr(s.session,'segment_kind','ADMISSION_WAIT'))
    rt._capture_context=Mock(return_value={})
    with patch('_cr12_multi_robot_runtime.scene.validate_slot_geometry',return_value={'status':'PASS'}):
        assert rt._wait_continuation_route(s,{'reason':'start_blocked'})==already_parked
        assert s.continuation_wait['after_departure'] and s.phase=='WAIT_CONTINUATION_ROUTE'
        assert s.departure_wait_deferred==bool(not already_parked)
        assert rt._check_continuation_route_wait(s,allow_departure_hold=not already_parked)==already_parked
        s.sample['body_link_velocity_w'][0][:]=0.
        assert rt._check_continuation_route_wait(s)
    s.session.begin_transport_hold.assert_called_once()
    assert s.carrier_attempts==s.continuation_wait['carrier_attempts']==0


def test_bound_wait_excludes_another_robots_active_tail_from_no_progress():
    rt,slot=runtime_at_departure()
    rt.bridge._block_start=slot.sample['clock'][0]
    for peer in rt.slots:
        peer.phase='WAIT_FIRST_ROUTE'
        peer.first_route_wait=dict(persistent_rigid_blockers=[0])
    other=rt.slots[0]
    other.binding=None
    other.phase='RETRACTING'
    rt._check_wait_progress(slot)
    rt.event.assert_not_called()


def test_preclaim_camera_hold_offer_uses_published_ready():
    rt,tail=runtime_at_departure()
    rt.profile.observation_vnext=True
    rt.route_admission=None
    rt._request_limit=lambda robot:4
    rt.bridge.initialized=True
    rt.bridge.current=lambda:NS(lifecycle_state=NS(robot_ready=np.array([[True,False,False]])))
    rt.bridge.begin_block=Mock()
    for slot in rt.slots:
        slot.session.pending=None
    tail.binding=None
    tail.phase='RETRACTING'
    rt._begin_block()
    facts=rt.bridge.begin_block.call_args.args[1]
    assert facts[0]['hold_verified'] and facts[0]['motion_ready']
    assert facts[tail.robot]['source_valid'] and facts[tail.robot]['pending_clear']
    assert not facts[tail.robot]['hold_verified'] and not facts[tail.robot]['motion_ready']


def test_unowned_retraction_keeps_its_receipt_and_claim_index_during_real_reference_feedback():
    from _cr12_identifiable_translation_adapter import ActualOnlyController
    from _cr12_multi_robot_control import MultiRobotArmSession
    from _cr12_surface_contract import SurfaceContract,ROUTED
    from _cr12_demo_spec import motion_for
    from _cr12_mobile_base import se2_pose
    from test_cr12_shared_requests_control import shared_arm_fixture
    from test_cr12_arm_positioning_adapter import context,receipt
    from test_cr12_multi_robot_control import native_sample

    contract=SurfaceContract(30000,input_path=ROUTED)
    scene=contract.scenario
    robot,task=0,3
    f,_,kw=shared_arm_fixture(robot=robot,task=task,scenario=scene,begin=False)
    adapter=f.adapter
    adapter.execution_scenario=scene
    base=se2_pose(*scene.station(robot,task))
    q=np.array(scene.endpoint_seeds[robot,task])
    sample=native_sample(f,1025,q=q,base=base)
    controller=ActualOnlyController(q,profile=motion_for(scene.profile,scenario=scene))
    session=MultiRobotArmSession(sample,profile=scene.profile,model=adapter.model,request=kw['request'],
        old_controller=controller,context=context(f),source_receipt=receipt(sample),baseline_completed=2,
        source_ref={},record=adapter._emit,first_arm_boundary=1025,scenario=scene)
    adapter.arm_session=session
    session.phase='REQUEST_COMPLETE'
    session.historical_positioned=True
    session.last_feedback={'clock':list(sample['clock'])}
    retired=NS(binding=NS(task_id=task,robot_id=robot,capture_id='prior'),pending=NS(outcome='completed'),
               summary=lambda:{'capture_id':'prior'})
    waypoint=contract.departure_waypoints[f'r{robot}_t{task}']
    def scoped():
        return dict(context(f),retraction_scope=dict(robot_id=robot,task_id=task,capture_id='prior',Ak_identity=1))
    adapter.capture_context=scoped
    with pytest.raises(Exception,match='current admitted execution scope'):
        session.start_delivered_departure(sample,waypoint,context=context(f),source_ref={},receipt=retired)
    session.start_delivered_departure(sample,waypoint,context=scoped(),source_ref={},receipt=retired)
    with pytest.raises(Exception,match='current admitted execution scope'):
        session.prepare(sample,context=context(f),source_ref={})
    command=adapter.prepare_arm(sample,context=scoped(),source_ref={},predicted_guard=kw['predicted_guard'])
    adapter.submit_prepared_arm(command,sample,context=scoped(),source_ref={})
    sample=native_sample(f,1026,q=command['proposal'].q,base=base)
    row=session.observe(sample,context=scoped(),source_ref={})
    assert row['local_step']==1 and row['departure_monitor']['status']=='RUNNING'
    assert 'hold' not in row and session.task_id==task and session.request_index==0
    assert session.used_task_ids=={task} and session.commits==session.feedback_count==1

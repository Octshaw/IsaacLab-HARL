"""CPU route/ownership boundary regressions. Synthetic sources never advance an App."""
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import numpy as np
import pytest

from test_cr12_shared_requests_control import shared_arm_fixture
from test_cr12_arm_positioning_adapter import context
from test_cr12_multi_robot_control import native_sample
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_runtime import MultiRobotRuntime, Slot
from _cr12_multi_robot_control import MultiRobotArmSession
from _cr12_formal_servo import FormalServoTeam
from _cr12_route_admission import TeamRouteAdmission
from _cr12_surface_contract import ROUTED, SurfaceContract
from review_cr12_surface_schedule import SurfaceStudy


def test_departure_feedback_wait_then_recompile_and_admit():
    r, prior, task = 0, 3, 0
    contract = SurfaceContract(30000, input_path=ROUTED)
    scene = contract.scenario
    study = SurfaceStudy(r, scene)
    runtime = object.__new__(MultiRobotRuntime)
    runtime.scenario, runtime.profile = scene, contract
    runtime.bridge = NS(require_task_write=Mock(), spatial_allocation=object())
    runtime._handoff_active = runtime._business_started = True
    runtime.slots = [Slot(i) for i in range(scene.robot_count)]
    runtime.context = dict(robots=[dict(ctx, model=study.model, scenario=scene.identity()) for ctx in study.contexts])
    runtime.context['robots'][r] = dict(study.guard, model=study.model, scenario=scene.identity())
    runtime.event = Mock(return_value={'last_sequence': 1})
    runtime._remember_failure = Mock()
    runtime._carrier_limit = lambda robot: scene.execution_contract()['carrier_limits'][robot]
    slot = runtime.slots[r]
    f, original, kw = shared_arm_fixture(robot=r, task=prior, scenario=scene, begin=False)
    runtime._capture_context = lambda robot: context(f)
    runtime.native_clock = lambda: slot.sample['clock']
    slot.adapter = f.adapter
    slot.source_valid = True
    slot.delivery = NS(summary=lambda: {'retired': prior})
    slot.request = scene.make_request(study.model,'CPU',r,task)
    owner = slot.binding = NS(task_id=task, capture_id='cpu', summary=lambda: {'task_id': task})
    slot.requests_started = 2
    slot.phase = 'CLAIMED'
    slot.plan = {'target_count': 1, 'metrics': {'target_sha256': 'old-completed'}}
    slot.route_submitted = slot.carrier_attempts = slot.carrier_returns = 1
    base = se2_pose(*scene.station(r,prior))
    f.adapter.arm_session = MultiRobotArmSession(original,
        **{k:v for k,v in kw.items() if k!='predicted_guard'},
        model=f.adapter.model, old_controller=f.adapter.controller, standard_servo=True, record=f.adapter._emit)
    slot.sample = native_sample(f,1025,q=np.array(scene.endpoint_seeds[r,prior]),base=base)
    session = slot.session
    session.phase = 'REQUEST_COMPLETE'
    session.last_feedback = dict(clock=list(slot.sample['clock']))
    for peer,p in zip(runtime.slots,study.parked):
        if peer is not slot:
            peer.sample = dict(p)
    runtime._begin_route(slot)
    assert slot.phase == 'DEPARTING'
    # Existing numeric-replay tests drive the whole departure monitor. Inject its
    # qualified last feedback to exercise the subsequent handoff and hold here.
    q = contract.departure_waypoints[f'r{r}_t{prior}']
    slot.sample = native_sample(f,1026,q=q,base=base)
    # Same nonplanar residual at admission, each WAIT hold and normal relaunch.
    residual = np.array([0.,0.,.00036,.00037,0.,0.])
    slot.sample['body_link_velocity_w'][0] = residual
    session.monitor.reached = True
    session.last_feedback = dict(clock=list(slot.sample['clock']))
    old_plan = slot.plan
    checks = []
    def admission(s, plan):
        checks.append((tuple(s.sample['clock']), plan))
        return dict(reason='cpu_conflict',blocker=1) if len(checks)==1 else None
    runtime.route_admission = NS(launch=admission,waiting_inputs=Mock(return_value='cpu'))
    runtime._begin_route(slot)
    assert slot.phase == 'WAIT_CONTINUATION_ROUTE' and session.segment_kind == 'ADMISSION_WAIT'
    assert slot.binding is owner and session.transport_target_count is None
    servo = object.__new__(FormalServoTeam)
    servo.runtime,servo.pure,servo.prepared = runtime,True,{}
    runtime._guard=Mock()
    runtime.run_instance_id='CPU'
    servo.drives={r:NS(commit=Mock())}
    for i in range(12):
        assert runtime._check_continuation_route_wait(slot)
        qref,vref=session.prepare(slot.sample,context=context(f),source_ref={})
        np.testing.assert_array_equal(qref,session.transport_q_hold)
        np.testing.assert_array_equal(vref,np.zeros(6))
        cmd=dict(q_ref=qref,dq_ref=vref,command_id=i+1)
        servo.prepared[r]=(slot.source_ref,cmd)
        servo.commit(slot,cmd)
        slot.sample=native_sample(f,slot.sample['clock'][0]+1,q=q,base=base)
        slot.sample['body_link_velocity_w'][0] = residual
        session.observe(slot.sample,context=context(f),source_ref={})
    assert session.feedback_count == session.commits == 12
    assert slot.plan is old_plan and slot.route_submitted == slot.carrier_attempts == 1
    assert not slot.camera_on and not slot.request_started_fsm
    slot.sample['dq'][0] = 1
    with pytest.raises(Exception,match='moving base or joint'):
        runtime._check_continuation_route_wait(slot)
    slot.sample['dq'][0] = 0
    runtime._begin_route(slot)
    assert checks[0][1] is not checks[1][1] and checks[1][0][0]-checks[0][0][0] == 12
    assert checks[1][1] is slot.plan and slot.route_submitted == slot.route_completed == 0
    assert slot.phase == 'ROUTE' and slot.binding is owner and slot.carrier_attempts == 1
    assert session.segment_kind == 'TRANSPORT' and session.segment_start_command_id == session.feedback_count
    assert session.transport_target_count == slot.plan['target_count']


def test_pending_and_remaining_occupancy_and_deferred_continuation():
    s = Slot(0)
    s.requests_started, s.phase, s.route_submitted = 1, 'ROUTE', 13
    s.plan = dict(target_count=50)
    s.sample = dict(clock=[14,14/120])
    s.source_valid = True
    s.binding = NS(task_id=3)
    rt = NS(slots=[s], event=Mock())
    guard = TeamRouteAdmission(rt)
    guard._side = Mock()
    guard._current_side(s)
    guard._side.assert_called_once_with(s,s.plan,13,3,'remaining_route')
    s.phase = 'WAIT_FIRST_ROUTE'
    guard._current_side(s)
    guard._side.assert_called_with(s,task=3)
    s.phase = 'OBSERVE'
    s.route_submitted = 50
    guard._current_side(s)
    guard._side.assert_called_with(s,task=3)
    s.binding = None
    assert guard.proposal(0,4,()) is None
    assert rt.event.call_args.args == ('route_preview_deferred',)


def test_wait_inputs_track_actual_occupancy_and_reject_stale_open():
    slots = [Slot(r) for r in range(2)]
    for s in slots:
        s.source_valid = True
        s.sample = dict(clock=[2,2/120], carrier=dict(pose_xyzw=np.zeros(7),pose=np.eye(4)),
                        q=np.zeros(6),dq=np.zeros(6),body_poses={'agv':np.eye(4)})
    waiting, peer = slots
    waiting.binding = NS(task_id=7)
    station = [1., 0., 0., 0.]
    team = NS(slots=slots, servo_team=NS(holds={}), scenario=NS(station=lambda r,t: station))
    guard = TeamRouteAdmission(team)
    with pytest.raises(ValueError,match='sampled OPEN'):
        guard.proposal(1,6,(),source_clock=[1,1/120])
    assert not guard.previews and not guard.proposal_order
    expected = guard.waiting_inputs(waiting)
    for s in slots:
        s.sample['clock']=[14,14/120]
    assert guard.waiting_inputs(waiting) == expected
    peer.sample['carrier']['pose'][1,3] += .2
    assert guard.waiting_inputs(waiting) != expected
    peer.sample['carrier']['pose'][1,3] -= .2
    assert guard.waiting_inputs(waiting) == expected
    peer.route_submitted += 1
    assert guard.waiting_inputs(waiting) != expected
    peer.route_submitted -= 1
    station[0] += 1.
    assert guard.waiting_inputs(waiting) != expected
    station[0] -= 1.
    assert guard.waiting_inputs(waiting) == expected
    team.servo_team.holds[peer.robot] = np.ones(6)
    assert guard.waiting_inputs(waiting) != expected


def test_rejected_preview_only_publishes_compact_witness():
    import _cr12_route_admission as admission
    slots = [Slot(r) for r in range(2)]
    candidate, peer = slots
    for s in slots:
        s.source_valid = True
        s.sample = dict(clock=[2,2/120],q=np.zeros(6))
        s.source_ref = {'robot_id':s.robot,'physics_step':2}
    owner = peer.binding = NS(task_id=6,summary=lambda:{'task_id':6,'capture_id':'peer'})
    peer.phase = 'WAIT_FIRST_ROUTE'
    team = NS(slots=slots,servo_team=None,context=dict(robots=[{},{}]),event=Mock(),
              scenario=NS(),profile=NS(CANDIDATE='fixture'),_planning_arguments=lambda:{})
    guard = TeamRouteAdmission(team)
    plan = dict(C=np.eye(4)[None],profile='fixture',scenario={'file_sha256':'scene'},
                station=[0.,0.,0.,0.],metrics={'target_sha256':'proposed'},
                B0_xyzw=np.zeros(7),M0=np.eye(4),point_to_point={'peer_disks':[[0.,0.,1.]]})
    envelope = NS(nbytes=120,preparation_s=0.,packets=1)
    conflict = dict(compatible=False,first_conflict={'interval':0,'left_variant':'actual','right_variant':'endpoint'})
    with patch.object(admission,'peer_disks',return_value=[]), \
            patch.object(admission.planar,'compile_trajectory',return_value=plan), \
            patch.object(admission,'route_envelope',return_value=envelope), \
            patch.object(admission,'compare_routes',return_value=conflict):
        reason=guard.proposal(0,9,(),source_clock=candidate.sample['clock'])
    assert reason['blocker']==peer.robot and reason['peer']['binding']==owner.summary()
    assert reason['candidate']['packet_sha256']=='proposed' and reason['first_conflict']==conflict['first_conflict']
    assert team.event.call_args.args==('team_route_check',) and team.event.call_args.kwargs['stage']=='preclaim'
    assert candidate.binding is candidate.plan is candidate.session is None and peer.binding is owner
    assert not guard.previews and candidate.route_submitted==candidate.route_completed==candidate.carrier_attempts==0

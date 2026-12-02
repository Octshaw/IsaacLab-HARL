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

"""Physical-unit Observation queries on a prepared S5 draw and analytic feedback."""
from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
from _cr12_bounded_training_config import CONFIGS, TrainingConfig
from _cr12_mobile_base import se2_pose
from _cr12_observation_features import ExecutionFeatures, MEASURE_DELIVERY_SECONDS, PHASES, nominal_transport_seconds
from _cr12_pose_control import JOINT_LIMITS, KinematicModel
from _cr12_reselected_control import ActualStartReference
from _cr12_task_station_planar_contract import H, OBSERVE, _packet, compile_trajectory
from _cr12_transport_envelope import DEFAULT_URDF


@pytest.fixture(scope='module')
def prepared():
    config = TrainingConfig.read(CONFIGS/'cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json')
    contract = replace(config, mode='fresh', checkpoint_input=None).contract()
    scene = contract.load_scenario()
    model = KinematicModel.from_derived_urdf(DEFAULT_URDF)
    adapter = SimpleNamespace(model=model, parameter_admission={'joints': {'get_dof_limits': JOINT_LIMITS}})
    return scene, contract, adapter


def slots_for(scene, adapter):
    rows = []
    for r in range(scene.robot_count):
        base = se2_pose(*scene.initial_station(r))
        q = np.zeros(6)
        sample = dict(q=q, clock=(24, 24*H), body_poses=adapter.model.forward(q, base))
        rows.append(SimpleNamespace(robot=r, phase='INITIAL_AUTHORED', sample=sample, adapter=adapter,
                                    session=None, requests_started=0))
    return rows


def test_nominal_transport_matches_actual_compiler_and_distinguishes_zero_motion(prepared):
    scene, contract, adapter = prepared
    rows = slots_for(scene, adapter)
    slot = rows[0]
    task = scene.legal_tasks(0)[0]
    base = slot.sample['body_poses']['agv']
    features = ExecutionFeatures(scene, contract.departure_waypoints)
    plan = compile_trajectory(_packet(base).astype(np.float32), base, task_id=task, robot_id=0, first_route=True,
                              scenario=scene, profile=scene.profile, planning_policy=scene.planning_policy,
                              peer_footprints=[])
    expected = plan['metrics']['measurements'] * H
    assert features._transport(slot, task, True) == expected
    assert features._transport(slot, task, False) == (plan['target_count'] * H)
    point = scene.initial_station(0)
    work = features.work[0]
    speed = scene.planning_policy.planning_v_max
    assert nominal_transport_seconds([point, point], speed, work, False) == 4 * H
    turn = [*point[:3], point[3] + .2]
    assert nominal_transport_seconds([point, turn], speed, work, True) > (OBSERVE + 4) * H
    old = features.starts[0]
    base[0, 3] += .0001
    features._transport(slot, task, True)
    assert features.starts[0] != old and list(features.transport_cost[0]) == [(task, True)]


def test_station_time_matches_two_production_references(prepared):
    scene, contract, adapter = prepared
    rows = slots_for(scene, adapter)
    r, t = 0, scene.legal_tasks(0)[0]
    features = ExecutionFeatures(scene, contract.departure_waypoints)
    allowed = np.zeros((3, scene.task_count), dtype=bool)
    allowed[r, t] = True
    values, valid = features.candidates(rows, allowed)
    assert valid.sum() == 2 and allowed.sum() == 1
    base = se2_pose(*scene.station(r, t))
    model = adapter.model
    q = rows[r].sample['q']
    sample = dict(q=q, body_poses=model.forward(q, base))
    positioned = ActualStartReference(sample, scene.world_goal(t), model, JOINT_LIMITS,
                                      scene.endpoint_seeds[r, t], scenario=scene, robot=r)
    waypoint = contract.departure_waypoints[f'r{r}_t{t}']
    from _cr12_pose_control import scanner_from_ee
    departure = ActualStartReference(dict(q=positioned.q1, body_poses=model.forward(positioned.q1, base)),
                                    scanner_from_ee(model.forward(waypoint, base)['link_6']), model,
                                    JOINT_LIMITS, waypoint, scenario=scene, robot=r)
    assert values[r, t, 1] == pytest.approx((positioned.reference_steps + departure.reference_steps)*H
                                         + 2. + MEASURE_DELIVERY_SECONDS)
    assert len(features.endpoints) == 1
    missing = ExecutionFeatures(scene, {})
    missing_values, missing_valid = missing.candidates(rows, allowed)
    assert missing_valid[r, t].tolist() == [True, False] and missing_values[r, t, 1] == 0.
    # Moving the measured start outside the old static planner domain affects only transport.
    rows[r].sample['body_poses']['agv'][0, 3] = scene.coordinate_domain_m + 1.
    assert features.candidates(rows, allowed)[1][r, t].tolist() == [False, True]


def test_remaining_uses_consumed_intervals_and_real_wait_clock(prepared):
    scene, contract, adapter = prepared
    features = ExecutionFeatures(scene, contract.departure_waypoints)
    slots = slots_for(scene, adapter)
    t = scene.legal_tasks(0)[0]
    slot = slots[0]
    slot.phase, slot.requests_started = 'ROUTE', 1
    slot.route_submitted, slot.route_completed = 41, 40
    slot.plan = dict(metrics=dict(submissions=100))
    def capture(task=t, ready=False, pending=False, tail=0):
        return features.capture(slots, owned_tasks=[task, -1, -1], robot_ready=[ready, True, False],
                                retraction_pending=[pending, False, False], remaining_block_intervals=tail)
    result = capture()
    assert result['remaining_time'][0, 0] == (100+OBSERVE-40)*H
    assert result['remaining_time_valid'].tolist() == [[True, True], [True, True], [False, False]]
    slot.phase = 'WAIT_FIRST_ROUTE'
    slot.first_route_wait = dict(started=12)
    assert capture()['current_wait_duration'][0] == 12*H
    slot.phase = 'ARM'
    slot.session = SimpleNamespace(phase='HOLD_CAPTURE', segment_kind='ARM', task_id=t,
                                   positioned_at=40, feedback_count=42, completion_feedback_command_id=None)
    slot.camera_off = True
    measured = capture(tail=7)
    assert measured['execution_phase'][0] == PHASES.index('MEASUREMENT') and measured['current_wait_duration'][0] == 0
    retract = capture(-1, pending=True)
    assert measured['remaining_time'][0, 1] == pytest.approx(retract['remaining_time'][0, 1] + 7*H)
    slot.session.segment_kind = 'DEPARTURE'
    slot.session.segment = SimpleNamespace(reference_steps=300)
    slot.session.monitor = SimpleNamespace(last_step=310, stable_count=61, reached=False)
    active = capture(-1, pending=True)
    assert active['execution_phase'][0] == PHASES.index('RETRACTION') and active['remaining_time'][0, 1] == .5
    assert capture(-1, ready=True)['remaining_time'][0].tolist() == [0., 0.]

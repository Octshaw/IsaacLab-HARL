"""Physical-unit CR12 execution features for one immutable scene and task draw."""
import math

import numpy as np

import _cr12_pose_control as pc
from _cr12_mobile_base import se2_pose
from _cr12_point_to_point import select
from _cr12_reselected_control import BRIDGE_STEPS, joint_arc_intervals, planning_domain, solve_endpoint
from _cr12_speed_integration import work_for
from _cr12_task_station_planar_contract import H, OBSERVE, transport_leg_intervals


PHASES = ('IDLE', 'TRANSPORT', 'POSITIONING', 'MEASUREMENT', 'RETRACTION', 'WAIT_ROUTE', 'OTHER')
# R16: median Camera ON -> delivery receipt was 9 physics intervals (19 real deliveries).
MEASURE_DELIVERY_SECONDS = 9 * H
# Existing waypoint monitor requires a one-second span after reaching the final reference.
STABLE_SPAN_SECONDS = 1.


def nominal_transport_seconds(waypoints, planning_speed, work, first_route):
    if not waypoints:
        return None
    intervals = 0
    for source, target in zip(waypoints, waypoints[1:]):
        distance = float(np.linalg.norm(np.subtract(target[:2], source[:2])))
        turn = (target[3] - source[3] + math.pi) % (2 * math.pi) - math.pi
        intervals += transport_leg_intervals(distance, turn, planning_speed, work)
    return (intervals + 3 + (OBSERVE if first_route else 0)) * H


def _joint_seconds(q0, q1, work):
    return (joint_arc_intervals(q0, q1, work) + BRIDGE_STEPS) * pc.DT + STABLE_SPAN_SECONDS


def _active_joint_seconds(session):
    """The monitor advances only when the owning segment consumes actual feedback."""
    monitor = session.monitor
    if monitor.reached:
        return 0.
    reference_left = max(0, session.segment.reference_steps - monitor.last_step)
    stable_elapsed = max(0., (monitor.stable_count - 1) * pc.DT)
    return reference_left * pc.DT + max(0., STABLE_SPAN_SECONDS - stable_elapsed)


def _phase(slot, task, ready, pending):
    if pending:
        return 'RETRACTION'
    if task < 0:
        return 'IDLE' if ready else 'OTHER'
    if slot.phase in ('WAIT_FIRST_ROUTE', 'WAIT_CONTINUATION_ROUTE'):
        return 'WAIT_ROUTE'
    if slot.phase in ('CLAIMED', 'ROUTE', 'OBSERVE'):
        return 'TRANSPORT'
    if slot.session is not None:
        phase = slot.session.phase
        if phase in ('HOLD_CAPTURE', 'HOLD_OFF', 'COMPLETION_BLOCK_HOLD', 'STOPPED', 'REQUEST_COMPLETE'):
            return 'MEASUREMENT'
        if phase == 'ARM_POSITIONING' and slot.session.segment_kind == 'ARM':
            return 'POSITIONING'
    return 'OTHER'


class ExecutionFeatures:
    """Owns nominal endpoints and last exact-start transport costs for this scene only."""

    def __init__(self, scenario, departure_waypoints):
        self.scenario = scenario
        self.work = tuple(work_for(scenario, robot) for robot in range(scenario.robot_count))
        self.departures = departure_waypoints
        self.seeds = getattr(scenario, 'endpoint_seeds', {})
        self.stations = {(r, t): tuple(scenario.station(r, t)) for r in range(scenario.robot_count)
                         for t in scenario.legal_tasks(r)}
        self.endpoints = {}
        self.starts = {}
        self.transport_cost = {}

    def _transport(self, slot, task, first):
        pose = np.asarray(slot.sample['body_poses']['agv'])
        start = (*pose[:3, 3], math.atan2(pose[1, 0], pose[0, 0]))
        r = slot.robot
        if self.starts.get(r) != start:
            self.starts[r] = start
            self.transport_cost[r] = {}
        costs = self.transport_cost[r]
        key = (task, first)
        if key not in costs:
            station = self.stations.get((r, task))
            config = getattr(self.scenario, 'route_planner', None)
            if station is None or config is None:
                return None
            bounds = self.scenario._document['workpiece']['expected_world_bounds']
            route = select(start, station, bounds, (), config, self.scenario.coordinate_domain_m)
            costs[key] = nominal_transport_seconds(route['waypoints'], self.scenario.planning_policy.planning_v_max,
                                                   self.work[r], first)
        return costs[key]

    def _endpoints(self, slot, task):
        pair = (slot.robot, task)
        key = f'r{slot.robot}_t{task}'
        if pair not in self.seeds or key not in self.departures:
            return None
        # The physical adapter/model and its measured joint limits belong to this scene.
        adapter = slot.adapter
        limits = adapter.parameter_admission['joints']['get_dof_limits']
        cache_key = (pair, adapter.model, np.asarray(limits).tobytes())
        if cache_key not in self.endpoints:
            base = se2_pose(*self.stations[pair])
            domain = planning_domain(limits)
            def fk(q):
                return pc.scanner_from_ee(adapter.model.forward(q, base)['link_6'])
            departure = self.departures[key]
            try:
                q_measure = solve_endpoint(fk, self.scenario.world_goal(task), self.seeds[pair], domain)[0]
                q_departure = solve_endpoint(fk, fk(departure), departure, domain)[0]
                endpoints = (q_measure, q_departure)
            except (ValueError, pc.PoseCheckError, np.linalg.LinAlgError):
                # A failed nominal endpoint query affects only its time-channel validity.
                endpoints = None
            self.endpoints[cache_key] = endpoints
        return self.endpoints[cache_key]

    def _service(self, slot, task, phase, remaining_block_intervals):
        session = slot.session
        if phase == 'RETRACTION' and session is not None and session.segment_kind == 'DEPARTURE':
            return _active_joint_seconds(session)
        ends = self._endpoints(slot, task)
        if ends is None:
            return None
        measure, departure = ends
        work = self.work[slot.robot]
        if phase == 'RETRACTION':
            return _joint_seconds(slot.sample['q'], departure, work)
        if phase == 'MEASUREMENT':
            if session.completion_feedback_command_id is not None:
                measurement_left = max(0, session.completion_feedback_command_id - session.feedback_count) * H
            elif slot.camera_off:
                measurement_left = remaining_block_intervals * H
            else:
                elapsed = max(0, session.feedback_count - session.positioned_at) * H
                measurement_left = max(0., MEASURE_DELIVERY_SECONDS - elapsed)
            return measurement_left + _joint_seconds(slot.sample['q'], departure, work)
        if phase == 'POSITIONING':
            position_left = _active_joint_seconds(session)
            measure = session.segment.q1
        else:
            position_left = _joint_seconds(slot.sample['q'], measure, work)
        return position_left + MEASURE_DELIVERY_SECONDS + _joint_seconds(measure, departure, work)

    def candidates(self, slots, legal):
        """Return independent transport/service estimates and valid bits in actual axes."""
        legal = np.asarray(legal, dtype=bool)
        values = np.zeros((*legal.shape, 2))
        valid = np.zeros_like(values, dtype=bool)
        for r, t in zip(*np.nonzero(legal)):
            slot, task = slots[r], int(t)
            transport = self._transport(slot, task, slot.requests_started == 0)
            service = self._service(slot, task, 'TRANSPORT', 0)
            for channel, duration in enumerate((transport, service)):
                if duration is not None:
                    values[r, t, channel] = duration
                    valid[r, t, channel] = True
        return values, valid

    def capture(self, slots, *, owned_tasks, robot_ready, retraction_pending, remaining_block_intervals=0):
        """Take owned/ready/pending from the publication for this physical boundary."""
        m = len(slots)
        phase_ids = np.zeros(m, dtype=np.int64)
        remaining = np.zeros((m, 2))
        valid = np.zeros((m, 2), dtype=bool)
        waits = np.zeros(m)
        for slot, task, ready, pending in zip(slots, owned_tasks, robot_ready, retraction_pending, strict=True):
            r = slot.robot
            task = -1 if task is None else int(task)
            phase = _phase(slot, task, ready, pending)
            phase_ids[r] = PHASES.index(phase)
            if phase == 'OTHER':
                continue
            if phase == 'IDLE':
                valid[r] = True
                continue
            if phase == 'RETRACTION':
                # At the C boundary the old task is still on this physical session.
                task = int(slot.session.task_id)
            if phase == 'WAIT_ROUTE':
                wait = slot.first_route_wait if slot.phase == 'WAIT_FIRST_ROUTE' else slot.continuation_wait
                waits[r] = (slot.sample['clock'][0] - wait['started']) * H
            if phase in ('WAIT_ROUTE', 'TRANSPORT'):
                first = slot.requests_started == 1
                if slot.phase in ('ROUTE', 'OBSERVE'):
                    total = slot.plan['metrics']['submissions'] + (OBSERVE if first else 0)
                    transport = max(0, total - slot.route_completed) * H
                else:
                    transport = self._transport(slot, task, first)
            else:
                transport = 0.
            service = self._service(slot, task, phase, remaining_block_intervals)
            for channel, duration in enumerate((transport, service)):
                if duration is not None:
                    remaining[r, channel] = duration
                    valid[r, channel] = True
        return dict(execution_phase=phase_ids, remaining_time=remaining,
                    remaining_time_valid=valid, current_wait_duration=waits)

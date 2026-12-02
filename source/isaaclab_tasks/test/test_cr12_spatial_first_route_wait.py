"""Bound spatial wait and fresh D12 re-entry on the shared CPU clock."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

import test_cr12_shared_runtime_integration as native
import test_cr12_shared_requests_camera as shared
import _cr12_point_to_point as planner
from _cr12_demo_spec import current_contract
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_multi_robot_runtime import MultiRobotRuntime, ReferenceFailure, Slot, planar


class BoundFirstRouteWaitTests(unittest.TestCase):
    def test_real_planner_peer_endpoint_and_mixed_blockers(self):
        runtime = object.__new__(MultiRobotRuntime)
        runtime.profile = SimpleNamespace(CANDIDATE='test')
        runtime.scenario = SimpleNamespace(route_planner=True, planning_policy=None,
                                           initial_station=lambda robot: [0., 0., 0., 0.])
        runtime.slots = [Slot(0), Slot(1)]
        slot = runtime.slots[0]
        slot.binding = SimpleNamespace(task_id=0, summary=lambda: {'robot':0, 'task':0})
        slot.requests_started = 1
        slot.source_valid = True
        slot.sample = {'body_poses': {'agv': np.eye(4)}, 'clock': [2, 2 * planar.H],
                       'carrier': {'link_velocity_w': np.zeros(6)}, 'body_link_velocity_w': [np.zeros(6)]}
        slot.previous = {'clock': [1, planar.H]}
        runtime.bridge = SimpleNamespace(require_task_write=Mock(), spatial_allocation=SimpleNamespace(
            occupied_by=lambda samples, robot, task: ()))
        runtime._business_started = False
        runtime.event = Mock()
        runtime._remember_failure = Mock()
        config = {'algorithm':'networkx.dijkstra_path'}
        goal = [4., 0., 0., 0.]
        disks = [[4., 0., planner.base_radius()]]

        def run(bounds):
            route = planner.select([0., 0., 0., 0.], goal, bounds, disks, config, 20.)
            self.assertEqual(route['selection'], 'goal_blocked')
            with patch.object(planner, 'peer_disks', return_value=disks), \
                    patch.object(planar, 'compile_trajectory', side_effect=planner.RouteUnavailable(route)):
                runtime._begin_route(slot)

        run(([8., 8.], [9., 9.]))
        self.assertEqual(slot.first_route_wait['rigid_blockers'], [1])
        self.assertEqual(slot.first_route_wait['persistent_rigid_blockers'], [])
        self.assertEqual(slot.carrier_attempts, 0)
        with self.assertRaises(planner.RouteUnavailable):
            run(([3.9, -.1], [4.1, .1]))
        slot.sample['carrier']['link_velocity_w'][0] = 1.
        with self.assertRaisesRegex(ReferenceFailure, 'moving feedback'):
            run(([8., 8.], [9., 9.]))
        slot.carrier_attempts = 1
        with self.assertRaisesRegex(ReferenceFailure, 'never-moved'):
            run(([8., 8.], [9., 9.]))

    def test_first_transport_waits_then_submits_original_first_packet(self):
        contract = current_contract('staggered-multidirection-demo')
        with patch.object(native, 'SharedCameraFixture', lambda **kw: shared.SharedCameraFixture(
                scenario=contract.load_scenario(), **kw)), \
                patch.object(native, 'CpuProfile', lambda scenario: contract), \
                patch.object(native, 'BusinessCameraSink', lambda **kw: BusinessCameraSink(
                    scenario=kw['scenario'], method='nearest')):
            fixture = native.SharedRuntimeFixture()
        self.addCleanup(fixture.close)
        runtime = fixture.runtime
        slot, peer = runtime.slots
        checks = []
        original_begin = runtime._begin_route

        def occupied(samples, robot, task):
            self.assertEqual(samples[0]['clock'], samples[1]['clock'])
            checks.append((robot, task, samples[robot]['clock'][0]))
            return (1,) if robot == 0 and samples[robot]['clock'][0] in (2, 14) else ()

        spatial = SimpleNamespace(occupied_by=occupied, shape=(2, 4),
                                  parked_base_blockers=lambda samples, query: {(0, slot.binding.task_id): (1,)})

        def begin(selected):
            with patch.object(runtime.bridge, 'spatial_allocation', spatial, create=True):
                original_begin(selected)

        with patch.object(runtime, '_begin_route', side_effect=begin):
            for _ in range(2):
                self.assertTrue(fixture.advance(), runtime.first_failure)
            owner = slot.binding
            self.assertEqual(slot.phase, 'WAIT_FIRST_ROUTE')
            self.assertEqual(slot.first_route_wait['reason'], 'measured_station_occupancy')
            self.assertEqual(slot.first_route_wait['rigid_blockers'], [1])
            self.assertIsNotNone(owner)
            self.assertGreater(peer.carrier_returns, 0)
            for _ in range(12):
                self.assertTrue(fixture.advance(), runtime.first_failure)
                self.assertIs(slot.binding, owner)
                self.assertEqual(slot.carrier_attempts, 0)
                self.assertIsNone(slot.plan)
            self.assertEqual(slot.first_route_wait['reason'], 'measured_station_occupancy')
            self.assertEqual(slot.first_route_wait['started'], 2)
            self.assertEqual(runtime.bridge.counts['business_intervals'], 12)
            self.assertFalse(slot.camera_on)
            for _ in range(12):
                self.assertTrue(fixture.advance(), runtime.first_failure)
        self.assertEqual([step for robot, _, step in checks if robot == 0], [2, 14, 26])
        self.assertEqual(slot.phase, 'ROUTE')
        self.assertIs(slot.binding, owner)
        self.assertEqual(slot.route_start, 26)
        self.assertEqual(runtime.business_origin[0], 2)
        self.assertIsNotNone(slot.first_admission)
        self.assertEqual(slot.route_submitted, 1)
        self.assertEqual(slot.carrier_target_packet['target_index'], 0)
        self.assertEqual(slot.requests_started, 1)
        self.assertEqual(runtime.bridge.counts['business_intervals'], 24)
        self.assertIsNone(runtime.first_failure)
        runtime.bridge.fail(RuntimeError('SYNTHETIC bounded wait regression end'))

    def test_clearance_requires_stationary_rigid_blocker_and_no_remaining_mover(self):
        waiting = SimpleNamespace(robot=0, binding=SimpleNamespace(task_id=2), phase='WAIT_FIRST_ROUTE',
            first_route_wait=dict(persistent_rigid_blockers=[1]), sample={'clock':[14, 14 * planar.H]})
        peer = SimpleNamespace(robot=1, binding=None, phase='INITIAL_AUTHORED', source_valid=True,
            sample={'carrier': {'link_velocity_w': np.zeros(6)}, 'body_link_velocity_w': [np.zeros(6)]})
        rows = [{'selectable_count': 0}, {'selectable_count': 1}]
        runtime = SimpleNamespace(_handoff_active=True, slots=[waiting, peer], event=Mock(),
            bridge=SimpleNamespace(_block_start=14, decisions=[{'spatial_allocation': {'rows': rows}}]))
        MultiRobotRuntime._check_wait_progress(runtime, waiting)
        rows[1]['selectable_count'] = 0
        peer.binding = object()
        peer.phase = 'ROUTE'
        MultiRobotRuntime._check_wait_progress(runtime, waiting)
        peer.phase = 'WAIT_FIRST_ROUTE'
        peer.first_route_wait = {'persistent_rigid_blockers':[]}
        MultiRobotRuntime._check_wait_progress(runtime, waiting)
        peer.binding = None
        peer.phase = 'INITIAL_AUTHORED'
        peer.sample['body_link_velocity_w'][0][0] = 1.
        MultiRobotRuntime._check_wait_progress(runtime, waiting)
        peer.sample['body_link_velocity_w'][0][0] = 0.
        with self.assertRaises(ReferenceFailure) as caught:
            MultiRobotRuntime._check_wait_progress(runtime, waiting)
        self.assertEqual(caught.exception.category, 'SPATIAL_CLEARANCE_UNAVAILABLE')
        self.assertEqual(runtime.event.call_args.kwargs['bound_requests'],
                         [{'robot':0, 'task':2, 'blocking_robots':[1]}])
        waiting.first_route_wait['persistent_rigid_blockers'] = []
        MultiRobotRuntime._check_wait_progress(runtime, waiting)

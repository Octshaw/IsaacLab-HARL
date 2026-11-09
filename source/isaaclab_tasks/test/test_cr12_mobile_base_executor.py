"""Real executor/bridge CPU contracts with synthetic native physics boundaries."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np
import test_cr12_scan_executor as session_fixtures
import test_cr12_mobile_native as native_fixtures

pc, ex = session_fixtures.pc, session_fixtures.ex


class TestMobileExecutor(unittest.TestCase):
    def test_transport_uses_original_integrator_and_skips_world_scanner_monitor(self):
        for phase in ('NAVIGATING', 'BASE_HOLD'):
            with self.subTest(phase=phase):
                session = session_fixtures.SessionTests.fixture(self)
                session._idle_hold = True  # Stronger than the actual single-mobile default.
                session.q[1] = np.deg2rad(.05)
                initial_q = session.q.copy()
                integrator, anchor = session.controller_ref, session.controller_ref.initial_q.copy()
                previous = integrator.previous
                far_target = session.actual_scanner.copy()
                far_target[0, 3] += .3
                session.target = session_fixtures.FrozenPoseSegment(session.actual_scanner, far_target)
                order = []
                control = SimpleNamespace(transport_active=True, phase=phase, transport_q=np.zeros(6),
                    prepare_tick=mock.Mock(side_effect=lambda: order.append('transport_prepare')),
                    submit_root=mock.Mock(side_effect=lambda: order.append('root_submit')),
                    observe_physics=mock.Mock(side_effect=lambda: order.append('native_observe')),
                    frame_guard=mock.Mock())
                session.mobile_control = control
                session.robot.set_joint_position_target.side_effect = lambda *a, **k: order.append('position')
                session.robot.set_joint_velocity_target.side_effect = lambda *a, **k: order.append('velocity')
                session.robot.write_data_to_sim.side_effect = lambda: order.append('write_data')
                session.robot.update.side_effect = lambda dt: order.append('robot_update')
                original_commit = integrator.commit
                def commit(*args):
                    result = original_commit(*args)
                    order.append('integrator_commit')
                    return result
                def frame_check(*args, **kwargs):
                    kwargs['mobile_guard'](session.poses['agv'])
                    return 0., 0., {}
                import _cr12_single_view_capture as single
                with mock.patch.object(integrator, 'commit', side_effect=commit), \
                        mock.patch.object(session.controller, 'compute', side_effect=AssertionError('DLS during transport')), \
                        mock.patch.object(ex, '_native_jacobian', side_effect=AssertionError('DLS Jacobian during transport')), \
                        mock.patch.object(ex, '_check_frames', side_effect=frame_check), \
                        mock.patch.object(session.monitor, 'observe', side_effect=AssertionError('World Scanner monitor during transport')), \
                        mock.patch.object(single, 'check_arrived_hold', side_effect=AssertionError('World Scanner idle hold during transport')):
                    token = session.prepare_tick()
                    self.assertEqual(order, ['transport_prepare'])
                    self.assertIs(session.controller_ref, integrator)
                    self.assertEqual(integrator.generation, 0)
                    self.assertGreater(abs(float(token.dq[1])), 0.)
                    self.assertLess(float(token.dq[1]), 0.)
                    self.assertLessEqual(float(np.max(np.abs(token.dq))), .15)
                    self.assertLessEqual(float(np.max(np.abs(token.q-previous))), .00125)
                    np.testing.assert_array_equal(session.reference, session.actual_scanner)
                    np.testing.assert_array_equal(session.q, initial_q)
                    session.submit_prepared(token)
                    self.assertEqual(order, ['transport_prepare', 'position', 'velocity', 'write_data',
                        'integrator_commit', 'root_submit'])
                    self.assertEqual(integrator.generation, 1)
                    np.testing.assert_array_equal(integrator.previous, token.q)
                    np.testing.assert_array_equal(integrator.initial_q, anchor)
                    before = session.sim.clock
                    session.sim.clock = (before[0]+1, before[1]+pc.DT)  # Synthetic step only.
                    session.observe_physics(before, session.sim.clock)
                    tick = session.finish_tick(False)
                self.assertLess(order.index('robot_update'), order.index('native_observe'))
                session.controller.set_command.assert_not_called()
                control.frame_guard.assert_called_once()
                self.assertEqual(tick['sample']['status'], phase)
                self.assertFalse(tick['pose_reached'])
                self.assertEqual(session.monitor.last_step, 0)
                self.assertGreater(tick['sample']['target_position_error_m'], .29)
                self.assertEqual(session.trace.count, 1)
                self.assertEqual(set(session.counts.values()), {1})

    def test_bridge_failed_native_or_post_native_tick_counts_actual_displacement_once(self):
        from _cr12_mobile_execution import MobileExecutionControl, _digest
        from _cr12_mobile_base import MobileBasePlan, MechanismWindow
        from _cr12_runtime_support import DriveCheckError
        for failure in ('native_guard', 'cache_after_native_acceptance'):
            with self.subTest(failure=failure):
                fixture = native_fixtures.Fixture()
                control = MobileExecutionControl.__new__(MobileExecutionControl)
                writer = native_fixtures.native.RootMotionWriter(fixture.provider())
                control.writer, control.provider = writer, writer.provider
                control.plan = MobileBasePlan(fixture.model)
                control.window = MechanismWindow(control.plan)
                control.actual = writer.initial
                control.window.observe(0, control.actual['root_pose'], control.actual['q'])
                control.target = control.plan.world_goal
                control.goal_hash = _digest(control.target)
                control.camera_identity = {'camera': 'fake-owned-camera'}
                control.capture = SimpleNamespace(device_identity=lambda: dict(control.camera_identity))
                control.phase = 'NAVIGATING'
                control.binding = SimpleNamespace(summary=lambda: {'claim': 'cpu-fake'})
                control.transport_q = np.zeros(6)
                control.navigation_ticks = control.hold_ticks = 0
                control.actual_path_length_m = control.actual_navigation_path_length_m = 0.
                control.prepared = None
                control.sweep = SimpleNamespace(check_interval=lambda *args: {'synthetic': True})
                control.recorder = SimpleNamespace(result={'completed_physics_steps': 0})
                control.session = SimpleNamespace(index=0, poses=control.actual['body_poses'],
                    q=control.actual['q'], dq=control.actual['dq'], submitted_q=np.zeros(6), submitted_dq=np.zeros(6))
                with tempfile.TemporaryDirectory() as directory:
                    control.raw_path = Path(directory)/'ticks.jsonl'
                    control.raw_path.touch()
                    control.prepare_tick()
                    control.submit_root()
                    pose, twist = native_fixtures.reference(1)
                    if failure == 'native_guard':
                        pose[0, 3] += .001  # Failed real guard, but native displacement is observable.
                    else:
                        control.session.q = control.session.q.copy()
                        control.session.q[0] = .01  # Independent cache mismatch after successful native read.
                    fixture.step(root=pose, twist=twist)
                    control.recorder.result['completed_physics_steps'] = 1
                    with self.assertRaises((pc.PoseCheckError, DriveCheckError)):
                        control.observe_physics()
                    measured = float(np.linalg.norm(control.provider.last_sample['root_pose'][:3, 3]
                        -writer.initial['root_pose'][:3, 3]))
                    self.assertGreater(measured, 0.)
                    self.assertEqual(control.actual_path_length_m, measured)
                    self.assertEqual(control.actual_navigation_path_length_m, measured)
                    rows = [json.loads(line) for line in control.raw_path.read_text().splitlines()]
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0]['actual_path_length_m'], measured)
                    self.assertIn('post_native_failure', rows[0])
                    self.assertEqual(writer.summary()['poisoned'], failure == 'native_guard')
                    self.assertEqual(control.navigation_ticks, 0)


if __name__ == '__main__':
    unittest.main()

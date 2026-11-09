"""CPU failure bookkeeping with real lifecycle and explicitly synthetic physics.

The budget case injects an insufficient Host horizon to reach its fail-closed
admission branch.  It does not claim this boundary is reachable in the frozen
one-task initial profile.  No real native motion or runtime is exercised.
"""
from contextlib import ExitStack
import tempfile
import unittest
from unittest.mock import patch

import test_cr12_mobile_base_host as fixture_module


class InjectedGuardFailure(RuntimeError):
    pass


class MobileFailureTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        old = fixture_module.old_fixture
        self.stack.enter_context(patch.object(old.shared, 'native_validity', lambda *a: {'cpu_fixture': True}))
        camera_pose = lambda *a, **k: {'position_error_m': 0., 'orientation_error_rad': 0.}
        self.stack.enter_context(patch.object(old.runner_module, 'actual_camera_pose', camera_pose))
        self.stack.enter_context(patch.object(fixture_module.mount, 'actual_camera_pose', camera_pose))
        self.fixture = fixture_module.MobileHostFixture(self.directory)

    def tearDown(self):
        self.stack.close()

    def assert_no_completion_or_retirement(self, expected_ticks):
        fixture, host = self.fixture, self.fixture.host
        self.assertEqual(fixture.sim.steps, expected_ticks)
        self.assertIsNotNone(host.adapter.binding)
        self.assertEqual(host.adapter.bind_count, 1)
        self.assertEqual(host.adapter.transition_count, 0)
        self.assertEqual(host.adapter.history, ())
        self.assertIsNone(host.adapter.pending_result())
        self.assertIsNone(host.runner)
        self.assertEqual(host.session.submissions, 0)
        self.assertEqual(host.contexts[0].requests_started, 0)
        self.assertEqual(host.requests, [])
        self.assertEqual(host.deliveries, [])
        self.assertFalse(host.finished)
        self.assertIsNone(host.capture.summary()['request'])
        self.assertFalse(host.capture.read_updates_enabled())
        self.assertEqual(host.capture.summary()['unique_product_event_count'], 0)
        self.assertEqual(len(host.rebuilds), 1)
        snapshot = host.mobile_execution_summary()
        self.assertEqual(snapshot['adapter_binding'], host.adapter.binding.summary())
        self.assertFalse(snapshot['pending_result'])
        self.assertFalse(snapshot['admitted_snapshot_is_current_authority'])
        admitted = snapshot['admitted_publication_snapshot']
        self.assertEqual(admitted['ownership'], [[0]])
        self.assertEqual(admitted['task_state'], [[int(fixture_module.contracts.C.TaskLifecycleState.CLAIMED)]])
        self.assertEqual(admitted['robot_state'], [[int(fixture_module.contracts.C.RobotLifecycleState.EXECUTING)]])
        self.assertEqual(host.summary()['global_physics_ticks'], expected_ticks)
        # Poisoned authority cannot be read as if it were the current boundary.
        with self.assertRaises(Exception):
            host.domain.current_read_port.read_current()
        with self.assertRaises(Exception):
            fixture.step()
        self.assertEqual(fixture.sim.steps, expected_ticks)

    def test_post_claim_budget_rejection_keeps_cached_binding_without_begin(self):
        host = self.fixture.host
        self.assertEqual(host.horizon, 360)
        # Explicit fixture-only fault. Production profile/constants stay intact.
        host.horizon = 260  # 3120 ticks < the frozen 3132-tick admission reserve.
        with self.assertRaisesRegex(Exception, 'Insufficient time'):
            self.fixture.step()
        self.assertEqual(host.claims, [])  # Local begin/log was never reached.
        self.assertIsNone(host.mobile_control.binding)
        self.assertEqual(host.mobile_control.phase, 'PRECLAIM')
        self.assertEqual(host.mobile_profile['max_business_transitions'], 360)
        self.assertEqual(host.partial_block_ticks, 0)
        self.assert_no_completion_or_retirement(0)

    def test_fifth_physics_tick_guard_failure_preserves_partial_clock_and_claim(self):
        host, fixture = self.fixture.host, self.fixture
        original_observe = host.session.observe_physics
        def fail_after_step(before, after):
            if fixture.sim.steps == 5:
                raise InjectedGuardFailure('explicit CPU post-step guard failure')
            return original_observe(before, after)
        with patch.object(host.session, 'observe_physics', fail_after_step):
            with self.assertRaisesRegex(InjectedGuardFailure, 'post-step guard failure'):
                fixture.step()
        self.assertEqual(host.total_transitions, 0)
        self.assertEqual(host.partial_block_ticks, 5)
        self.assertEqual(host.recorder.result['completed_physics_steps'], 5)
        self.assertEqual(host.summary()['last_completed_guarded_tick'], 4)
        self.assertEqual(len(host.claims), 1)
        self.assertIs(host.mobile_control.binding, host.adapter.binding)
        self.assertEqual(host.mobile_control.phase, 'STOP_UNCONFIRMED')
        self.assertTrue(host.session.aborted)
        self.assert_no_completion_or_retirement(5)


if __name__ == '__main__':
    unittest.main()

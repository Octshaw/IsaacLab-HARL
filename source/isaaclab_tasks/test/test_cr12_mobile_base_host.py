"""One mobile Host wiring case: canonical authority/FSM, explicitly fake physics.

No native support, Isaac/Kit, CUDA, policy, training or hardware claim follows
from this test.  The explicit mobile_control_factory seam supplies motion;
the production mobile phase/hold and Host/Camera/receipt paths are retained.
"""
from __future__ import annotations

import copy
from contextlib import ExitStack
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import test_cr12_lifecycle_host as old_fixture
import _cr12_mobile_base as math_base
import _cr12_mobile_base_profile as profile
import _cr12_mobile_execution as execution
import _cr12_camera_mount as mount

contracts = old_fixture.contracts


class FakeMobileControl(execution.MobileExecutionControl):
    """Synthetic roots/twists; inherited production phase/hold/Camera gates."""
    def __init__(self, context, manifest):
        profile.validate_profile_manifest(manifest)
        self.context, self.session = context, context.session
        self.scene, self.capture, self.recorder = context.scene, context.capture, context.recorder
        self.plan = math_base.MobileBasePlan(self.session.model)
        self.target = self.plan.world_goal
        self.target.setflags(write=False)
        self.goal_hash = self.plan.world_goal_sha256
        self.window = math_base.MechanismWindow(self.plan)
        self.hold = math_base.BaseHoldMonitor(self.plan)
        self.window_result = self.window.observe(0, self.plan.sample(0)['root_pose'], np.zeros(6))
        self.writer = SimpleNamespace(mechanism_window=None)
        self.phase, self.binding = 'PRECLAIM', None
        self.navigation_ticks = self.hold_ticks = self.arm_start_step = 0
        self.camera_off_checks = self.camera_render_checks = 0
        self.camera_on_during_navigation = 0
        self.latest_camera = {}
        self.camera_identity = copy.deepcopy(self.capture.device_identity())
        self.event_origin = self.capture.summary()['unique_product_event_count']
        self.stage_events, self.failure = [], None
        self.hold_result = None
        self.actual = {'root_pose': self.plan.sample(0)['root_pose'], 'q': np.zeros(6),
                       'root_link_velocity_w': np.zeros(6)}

    def observe_fake_motion(self, step):
        sample = self.plan.sample(step)
        self.actual = {'root_pose': sample['root_pose'], 'q': np.zeros(6),
            'root_link_velocity_w': np.r_[sample['link_linear_velocity_world'],sample['angular_velocity_world']]}
        if self.phase == 'NAVIGATING':
            self.navigation_ticks += 1
            if step <= profile.MECHANISM_WINDOW_TICKS:
                self.window_result = self.window.observe(step, sample['root_pose'], np.zeros(6))
                if self.window.passed:
                    # This marker satisfies the inherited phase contract only.
                    self.writer.mechanism_window = {'synthetic_fixture_only': True}
        elif self.phase == 'BASE_HOLD':
            self.hold_ticks += 1

    def abort(self, exc):
        self.failure = {'synthetic_fixture_only': True, 'message': str(exc)}
        self.phase = 'STOP_UNCONFIRMED'

    def summary(self):
        return dict(synthetic_fixture_only=True, native_motion_established=False,
            phase=self.phase, navigation_ticks=self.navigation_ticks, hold_ticks=self.hold_ticks,
            arm_start_step=self.arm_start_step, goal_hash=self.goal_hash,
            stage_events=copy.deepcopy(self.stage_events), failure=self.failure)


class FakeMobileSession(old_fixture.FakeSession):
    """Ideal CPU motion; no root writer, native getter or real actuator."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.model = math_base.pc.KinematicModel.from_derived_urdf(math_base.DEFAULT_URDF)
        self.goal_id = None
        self.mobile_control = None
        poses = self.model.forward(np.zeros(6), math_base.se2_pose(*profile.START_POSE))
        scanner = math_base.pc.scanner_from_ee(poses['link_6'])
        self.state.update(poses=poses, scanner=scanner, target=scanner.copy())
        self.target = scanner.copy()

    @property
    def index(self):
        return self.state['step']

    def submit_goal(self, goal_id, target, latest_actual_boundary=None):
        assert self.mobile_control.phase == 'ARM_POSITIONING'
        assert self.index == 840 and self.mobile_control.hold_ticks == 120
        assert latest_actual_boundary['step'] == self.index
        super().submit_goal(goal_id, target, latest_actual_boundary)

    def observe_physics(self, before, after):
        assert after[0] == before[0]+1
        control = self.mobile_control
        if control.transport_active:
            control.observe_fake_motion(self.sim.steps)
        root = control.plan.sample(self.sim.steps)['root_pose']
        poses = self.model.forward(np.zeros(6), root)
        scanner = math_base.pc.scanner_from_ee(poses['link_6']) if self.goal_id is None else self.target.copy()
        self.state.update(step=self.sim.steps, physics_time_s=self.sim.current_time,
            controlled_time_s=self.sim.steps/120, poses=poses, scanner=scanner,
            target=control.plan.world_goal, local_step=self.sim.steps-self.goal_start,
            local_time_s=(self.sim.steps-self.goal_start)/120, goal_id=self.goal_id)
        self.render_due = self.sim.steps % 2 == 0
        return self.current_state()

    def finish_tick(self, rendered):
        tick = super().finish_tick(rendered)
        if self.goal_id is None:
            self.state['pose_reached'] = False
            self.state['sample'].update(stable_samples=0, stable_span_s=0.)
            tick = self.current_state()
        return tick


class MobileHostFixture:
    def __init__(self, directory):
        self.resources, self.recorder = {}, old_fixture.QuietRecorder()
        self.args = SimpleNamespace(device='cpu', output_dir=Path(directory), integration_case=profile.PROFILE_NAME)
        self.config = SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.)
        self.events, self.context = old_fixture.events.runtime_fixture(), {}
        self.sim = old_fixture.FakeSim(self.events)
        self.scene = {'sim': self.sim, 'robot': object()}
        self.initial = {'baseline': (2, 2/120)}

        def setup():
            capture = old_fixture.camera.OwnedCameraCapture.prepare('/World/FakeMobileCamera', (4,3),
                context_provider=lambda: self.context, runtime=self.events, max_requests=1,
                integration_mode=True, mobile_single_request=True)
            capture.initialize_off()
            self.sim.capture = self.resources['capture'] = capture
            self.recorder.result['initialization'] = {'before_reset_clock': [0, 0.]}
            return dict(scene=self.scene, initial=self.initial, receive_context=self.context,
                mount_aggregate={'count': 0, 'maximum_position_error_m': 0., 'maximum_orientation_error_rad': 0.},
                initial_camera={}, initial_parameters={})

        self.host = old_fixture.host_module.CR12IntegrationHost(self.args, None, self.recorder,
            self.resources, {}, self.config, setup=setup, session_factory=FakeMobileSession,
            mobile_profile=profile.profile_manifest(), mobile_control_factory=FakeMobileControl)
        domain = self.host.domain
        runtime = contracts.S.EventProfileSynchronousRuntimeCoordinator(environment=self.host,
            current_read_port=domain.current_read_port, production_claim_port=domain.production_claim_port,
            physical_step_admission_port=domain.physical_step_admission_port,
            standalone_reset_admission_port=domain.standalone_reset_admission_port,
            terminal_consumer_port=domain.terminal_consumer_port, fence_read_port=domain.interstep_fence_read_port)
        self.facade = contracts.F._compose_event_assignment_runtime_facade(
            resolved_assignment_profile=self.host.profile, runtime_domain=domain, synchronous_runtime=runtime)
        self.facade.reset()

    def step(self):
        host = self.host
        if not host.claims:
            problem = host.assignment_problem()
            decision = self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
                cost_matrix=problem['cost_matrix'])
            return self.facade.resolve_and_step_proposals(raw_action_ids=host.i([[0]]), decoded_proposal=host.i([[0]]),
                decision=decision, action_builder=host.bind_effective_assignment)
        return self.facade.step_without_new_claim(action_builder=host.bind_effective_assignment)


class MobileHostTests(unittest.TestCase):
    def test_one_claim_navigation_hold_delayed_scan_completion_terminal_ack(self):
        with ExitStack() as stack:
            directory = stack.enter_context(tempfile.TemporaryDirectory())
            stack.enter_context(patch.object(old_fixture.shared, 'native_validity', lambda *a: {'cpu_fixture': True}))
            camera_pose = lambda *a, **k: {'position_error_m': 0., 'orientation_error_rad': 0.}
            stack.enter_context(patch.object(old_fixture.runner_module, 'actual_camera_pose', camera_pose))
            stack.enter_context(patch.object(mount, 'actual_camera_pose', camera_pose))
            fixture = MobileHostFixture(directory)
            host, control = fixture.host, fixture.host.mobile_control
            immutable_goal = host.targets[0].copy()
            identity = host.capture.device_identity()
            receipt, binding = fixture.step(), host.adapter.binding
            self.assertEqual((host.num_robots, host.num_tasks, host.request_limit), (1,1,1))
            self.assertEqual(len(host.claims), 1)
            self.assertIs(control.binding, binding)
            while fixture.sim.steps < 840:
                self.assertIs(host.adapter.binding, binding)
                self.assertIsNone(host.runner)
                self.assertEqual(host.contexts[0].requests_started, 0)
                self.assertEqual(host.session.submissions, 0)
                self.assertIsNone(host.capture.summary()['request'])
                self.assertEqual(host.capture.summary()['unique_product_event_count'], 0)
                self.assertFalse(host.capture.read_updates_enabled())
                np.testing.assert_array_equal(host.targets[0], immutable_goal)
                receipt = fixture.step()
            self.assertEqual(fixture.sim.steps, 840)
            self.assertEqual((control.navigation_ticks, control.hold_ticks), (720,120))
            self.assertEqual(control.hold_result['samples'], 121)
            self.assertEqual(control.hold_result['stable_span_s'], 1.)
            self.assertEqual(control.arm_start_step, 840)
            self.assertEqual(host.runner.start_step, 840)
            self.assertIs(host.runner.binding, binding)
            self.assertEqual((host.contexts[0].requests_started, host.session.submissions), (1,1))
            self.assertFalse(host.capture.read_updates_enabled())
            while not host.finished:
                self.assertIs(host.adapter.binding, binding)
                receipt = fixture.step()
            history = old_fixture.entry.historical_summary(receipt.terminal_historical_payload[0])
            self.assertEqual(history['completion_count'], [1])
            self.assertEqual(history['coverage_after_transition'], [True])
            self.assertEqual(history['sidecar_critic_dimension'], 43)
            self.assertEqual([row['outcome'] for row in host.deliveries], ['completed'])
            self.assertEqual(len(host.claims), 1)
            self.assertEqual(len(host.adapter.history), 1)
            self.assertEqual(len(host.requests), 1)
            self.assertTrue(host.requests[0]['retired_after_receipt'])
            self.assertIsNone(host.adapter.binding)
            self.assertIsNone(host.adapter.pending_result())
            self.assertIsNone(host.runner)
            self.assertEqual(host.domain.terminal_consumer_port.capture_pending_terminal_artifacts(), ())
            self.assertFalse(host.domain.current_read_port.read_current().result)
            self.assertEqual(host.capture.device_identity(), identity)
            self.assertEqual(host.capture.summary()['lifecycle']['initialize_calls'], 1)
            self.assertEqual(fixture.sim.steps, host.total_transitions*12)
            self.assertLessEqual(fixture.sim.steps, profile.ADMISSION_TICKS)
            self.assertGreater(host.adapter.continuation_count, 70)
            np.testing.assert_array_equal(host.targets[0], immutable_goal)
            self.assertTrue(control.summary()['synthetic_fixture_only'])
            self.assertFalse(control.summary()['native_motion_established'])


if __name__ == '__main__':
    unittest.main()

"""Pure CPU native-protocol doubles, never a PhysX root-motion qualification."""
from __future__ import annotations

import ast
import copy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import _cr12_mobile_native as native
import _cr12_pose_control as pc
from _cr12_asset_math import APPROVED_BODIES, BODY_NAMES, JOINT_NAMES

URDF = ROOT / 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf'


def root_pose(x=0., yaw=0.):
    value = np.eye(4)
    value[:3, :3] = pc.rotation_axis_angle([0, 0, 1], yaw)
    value[:3, 3] = [x, 0., .053]
    return value


def reference(tick):
    u = tick / 720
    s = 10*u**3-15*u**4+6*u**5
    ds = (30*u**2-60*u**3+30*u**4)/6
    return root_pose(.3*s, np.deg2rad(15)*s), np.array([.3*ds, 0, 0, 0, 0, np.deg2rad(15)*ds])


class FakeView:
    def __init__(self, fixture):
        self.fixture = fixture
        self.prim_paths = ['/World/CR12/root_joint']
        self.link_paths = [[f'/World/CR12/{name}' for name in BODY_NAMES]]
        self.dof_paths = [[f'/World/CR12/joints/{name}' for name in JOINT_NAMES]]
        self.values = {}

    def __getattr__(self, name):
        if name in native.GETTERS:
            return lambda: self.values[name]
        raise AttributeError(name)


class DeviceTaggedArray(np.ndarray):
    """CPU storage with a test-only device label; no accelerator is created."""
    def __new__(cls, value, device):
        instance = np.asarray(value, dtype=np.float32).view(cls)
        instance.device_label = device
        return instance

    def __array_finalize__(self, obj):
        self.device_label = getattr(obj, 'device_label', 'cpu')

    @property
    def device(self):
        return self.device_label


class FakeRobot:
    is_initialized = is_fixed_base = True
    num_instances, num_bodies, num_joints = 1, 7, 6

    def __init__(self, fixture):
        self.fixture = fixture
        self.body_names, self.joint_names = list(BODY_NAMES), list(JOINT_NAMES)
        self.root_physx_view = FakeView(fixture)
        self.command = None
        self.writes = 0
        self.data = object()  # A provider touching command/cache properties fails.

    def write_root_link_pose_to_sim(self, value):
        if value.shape != (1, 7) or value.dtype != np.float32:
            raise AssertionError('Writer must submit one float32 WXYZ link pose')
        self.command = pc.pose_from_wxyz(value[0, :3], value[0, 3:])
        self.writes += 1


class Fixture:
    """Analytical fake supplies known link COM twists and a native-shaped J."""
    def __init__(self):
        self.model = pc.KinematicModel.from_derived_urdf(URDF)
        self.robot = FakeRobot(self)
        self.tick = 2
        self.time = 2/120
        self.inside = False
        self.sync_calls = 0
        self.root = root_pose()
        self.q, self.dq = np.zeros(6), np.zeros(6)
        self.coms = np.array([APPROVED_BODIES[name]['com'] for name in BODY_NAMES])
        self.info = dict(body_paths={n: f'/World/CR12/{n}' for n in BODY_NAMES},
                         joint_paths={n: f'/World/CR12/joints/{n}' for n in JOINT_NAMES},
                         fixed_joint='/World/CR12/root_joint',
                         articulation_roots=['/World/CR12/root_joint'],
                         fixed_bindings=[[], ['/World/CR12/agv']], colliders=[])
        for name, count in zip(BODY_NAMES, (3, 1, 1, 1, 1, 1, 2)):
            for index in range(count):
                self.info['colliders'].append(dict(path=f'/World/CR12/{name}/collisions/{index}', body=name))
        self.state(self.root, np.zeros(6))

    def clock(self):
        return self.tick, self.time

    def sync(self):
        self.sync_calls += 1

    def provider(self):
        return native.NativeBaseProvider(self.robot, self.info, self.model,
            clock=self.clock, synchronize=self.sync, physics_in_progress=lambda: self.inside,
            expected_device='cpu')

    def state(self, root, link_twist):
        self.root = root.copy()
        poses, origins, axes = self.model._chain(self.q, root)
        native_poses, twists = [], []
        for i, name in enumerate(BODY_NAMES):
            pose = poses[name]
            p, q = pc.pose_to_wxyz(pose)
            native_poses.append(np.r_[p, q[[1, 2, 3, 0]]])
            com = p + pose[:3, :3] @ self.coms[i]
            twist = np.r_[link_twist[:3]+np.cross(link_twist[3:], com-root[:3, 3]), link_twist[3:]]
            for j in range(i):
                twist += np.r_[np.cross(axes[j], com-origins[j]), axes[j]] * self.dq[j]
            twists.append(twist)
        _, jacobian = self.model.jacobians(self.q, root, self.coms[-1])
        native_j = np.zeros((1, 6, 6, 6), dtype=np.float32)
        native_j[0, 5] = jacobian
        p, q = pc.pose_to_wxyz(root)
        values = dict(get_root_transforms=[np.r_[p, q[[1, 2, 3, 0]]]],
                      get_root_velocities=[twists[0]], get_link_transforms=[native_poses],
                      get_link_velocities=[twists], get_coms=[np.c_[self.coms, np.tile([0, 0, 0, 1], (7, 1))]],
                      get_dof_positions=[self.q], get_dof_velocities=[self.dq], get_jacobians=native_j)
        self.robot.root_physx_view.values = {k: np.asarray(v, dtype=np.float32) for k, v in values.items()}

    def step(self, root=None, twist=None):
        self.tick += 1
        self.time += 1/120
        self.state(self.robot.command if root is None else root,
                   np.zeros(6) if twist is None else twist)


class TestCr12MobileNative(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture()

    def test_native_reader_is_independent_copied_and_com_correct(self):
        twist = np.array([.04, -.01, 0, 0, 0, .08])
        self.fx.state(root_pose(.2, .21), twist)
        provider = self.fx.provider()
        sample = provider.read()
        np.testing.assert_allclose(sample['root_link_velocity_w'], twist, atol=1e-8, rtol=0)
        self.assertGreater(np.linalg.norm(sample['root_com_velocity_w'][:3]-twist[:3]), 1e-4)
        self.fx.robot.root_physx_view.values['get_root_transforms'][:] = 999
        self.assertAlmostEqual(sample['root_pose'][0, 3], .2, places=6)
        self.assertEqual(provider.summary()['native_reads'], 1)
        self.assertEqual(set(provider.summary()['getter_calls'].values()), {1})
        self.assertEqual(provider.summary()['synchronization_calls'], 1)

    def test_snapshot_rejects_identity_dtype_shape_nonfinite_and_sync_step(self):
        cases = ('identity', 'dtype', 'shape', 'nan', 'clock', 'sync_rejected', 'inside')
        for case in cases:
            with self.subTest(case=case):
                fixture = Fixture()
                provider = fixture.provider()
                if case == 'identity':
                    fixture.robot.root_physx_view.link_paths[0][0] = '/Wrong/agv'
                elif case == 'dtype':
                    fixture.robot.root_physx_view.values['get_root_velocities'] = np.zeros((1, 6), dtype=np.float64)
                elif case == 'shape':
                    fixture.robot.root_physx_view.values['get_dof_positions'] = np.zeros((1, 7), dtype=np.float32)
                elif case == 'nan':
                    fixture.robot.root_physx_view.values['get_coms'][0, 0, 0] = np.nan
                elif case == 'clock':
                    provider.synchronize = lambda: setattr(fixture, 'tick', fixture.tick+1)
                elif case == 'sync_rejected':
                    provider.synchronize = lambda: False
                else:
                    fixture.inside = True
                with self.assertRaises(pc.PoseCheckError):
                    provider.read()

    def test_installed_com_getter_is_cpu_while_state_getters_use_view_device(self):
        view = self.fx.robot.root_physx_view
        for name, value in view.values.items():
            view.values[name] = DeviceTaggedArray(value, 'cpu' if name == 'get_coms' else 'cuda:0')
        provider = native.NativeBaseProvider(self.fx.robot, self.fx.info, self.fx.model,
            clock=self.fx.clock, synchronize=self.fx.sync, expected_device='cuda:0')
        provider.read()
        metadata = provider.summary()['getter_metadata']
        self.assertEqual(metadata['get_coms']['device'], 'cpu')
        self.assertEqual(metadata['get_root_transforms']['device'], 'cuda:0')
        view.values['get_coms'] = DeviceTaggedArray(view.values['get_coms'], 'cuda:0')
        with self.assertRaises(pc.PoseCheckError):
            provider.read()

    def test_writer_is_pose_only_one_step_and_preparation_is_owned(self):
        writer = native.RootMotionWriter(self.fx.provider())
        pose, twist = reference(1)
        token = writer.prepare(pose, reference_twist_w=twist, navigation_tick=1)
        with self.assertRaises(pc.PoseCheckError):
            writer.submit(object())
        pose[0, 3] = 100  # mutation cannot affect internal copied command
        record = writer.submit(token)
        self.assertLess(record['root_pose_wxyz'][0], 1e-7)
        with self.assertRaises(pc.PoseCheckError):
            writer.submit(token)
        self.fx.step(twist=twist)
        observation = writer.observe()
        self.assertTrue(observation['record']['checks_passed'])
        self.assertEqual(writer.summary()['root_write_calls'], 1)
        self.assertEqual(writer.summary()['root_velocity_writes'], 0)
        self.assertEqual(writer.summary()['physics_step_calls'], 0)
        self.assertEqual(self.fx.tick, 3)

    def test_known_motion_demonstrates_120_tick_window_without_runtime_claim(self):
        writer = native.RootMotionWriter(self.fx.provider())
        for tick in range(1, 121):
            pose, twist = reference(tick)
            token = writer.prepare(pose, reference_twist_w=twist, navigation_tick=tick)
            writer.submit(token)
            self.fx.step(twist=twist)
            writer.observe()
        summary = writer.summary()
        window = summary['mechanism_window']
        self.assertEqual(window['ticks'], 120)
        self.assertAlmostEqual(window['expected_translation_m'], .010648148148, places=11)
        self.assertGreater(window['measured_translation_m'], .009648)
        self.assertGreater(window['measured_rotation_rad'], .007292)
        self.assertEqual(summary['mechanism_window_raw_count'], 120)
        self.assertNotIn('mechanism_window_rows', summary)
        self.assertEqual(len(writer.summary(include_window_rows=True)['mechanism_window_rows']), 120)
        self.assertEqual(summary['check_counts']['root_interval_velocity'], 120)
        for key in ('base_native_speed', 'base_actual_increment', 'base_native_acceleration'):
            self.assertEqual(summary['check_counts'][key], 120)
        self.assertIn('CPU doubles', summary['evidence_limit'])

    def test_zero_motion_and_zero_velocity_cannot_pass_window(self):
        for mode in ('root_never_moves', 'native_velocities_zero'):
            with self.subTest(mode=mode):
                fixture = Fixture()
                writer = native.RootMotionWriter(fixture.provider())
                failed = None
                for tick in range(1, 121):
                    pose, twist = reference(tick)
                    token = writer.prepare(pose, reference_twist_w=twist, navigation_tick=tick)
                    writer.submit(token)
                    fixture.step(root=root_pose() if mode == 'root_never_moves' else None,
                                 twist=np.zeros(6))
                    try:
                        writer.observe()
                    except pc.PoseCheckError:
                        failed = tick
                        break
                self.assertIsNotNone(failed)
                self.assertLessEqual(failed, 120)
                self.assertTrue(writer.summary()['poisoned'])
                self.assertIsNone(writer.summary()['mechanism_window'])
                self.assertIsNotNone(writer.summary()['first_failure'])

    def test_fk_jacobian_and_joint_velocity_contributions_are_checked(self):
        for mode in ('fk_stale', 'jacobian_stale', 'dq_contribution_missing'):
            with self.subTest(mode=mode):
                fixture = Fixture()
                writer = native.RootMotionWriter(fixture.provider())
                pose, twist = reference(1)
                token = writer.prepare(pose, reference_twist_w=twist, navigation_tick=1)
                writer.submit(token)
                fixture.step(twist=twist)
                values = fixture.robot.root_physx_view.values
                if mode == 'fk_stale':
                    values['get_link_transforms'][0, 6, 0] += .001
                elif mode == 'jacobian_stale':
                    values['get_jacobians'][0, 5, 0, 0] += .001
                else:
                    values['get_dof_velocities'][0, 1] = .01
                with self.assertRaises(pc.PoseCheckError):
                    writer.observe()
                self.assertTrue(writer.summary()['poisoned'])

    def test_hold_observes_native_without_root_write_and_rejects_pullback(self):
        writer = native.RootMotionWriter(self.fx.provider())
        pose, twist = reference(1)
        writer.submit(writer.prepare(pose, reference_twist_w=twist, navigation_tick=1))
        self.fx.step(twist=twist)
        writer.observe()
        for _ in range(3):
            self.fx.step(root=pose, twist=np.zeros(6))
            writer.observe_hold(pose)
        self.assertEqual(writer.summary()['root_write_calls'], 1)
        self.assertEqual(writer.summary()['hold_no_write_checks'], 3)
        moved = pose.copy()
        moved[0, 3] -= .001
        self.fx.step(root=moved, twist=np.zeros(6))
        with self.assertRaises(pc.PoseCheckError):
            writer.observe_hold(pose)
        self.assertEqual(self.fx.robot.writes, 1)
        self.assertAlmostEqual(writer.summary()['current_root_pose_wxyz'][0], moved[0, 3], places=8)
        self.assertNotEqual(writer.summary()['current_native_snapshot_clock'], writer.summary()['last_accepted_clock'])

    def test_clock_duplicate_and_double_integration_fail(self):
        for mode in ('no_step', 'two_steps', 'extra_integration'):
            with self.subTest(mode=mode):
                fixture = Fixture()
                writer = native.RootMotionWriter(fixture.provider())
                # A deliberately inconsistent post-step movement; the writer must
                # reject it regardless of command cache agreement.
                pose, twist = reference(1)
                writer.submit(writer.prepare(pose, reference_twist_w=twist, navigation_tick=1))
                if mode == 'two_steps':
                    fixture.step(twist=twist)
                    fixture.step(twist=twist)
                elif mode == 'extra_integration':
                    bad = pose.copy()
                    bad[0, 3] += .001
                    fixture.step(root=bad, twist=np.array([.12, 0, 0, 0, 0, 0]))
                with self.assertRaises(pc.PoseCheckError):
                    writer.observe()

    def test_com_conversion_yaw_interval_and_actual_dq_positive(self):
        self.fx.q = np.array([.01, -.02, .03, -.01, .02, 0])
        self.fx.dq = np.array([.001, -.002, .003, -.001, .002, 0])
        self.fx.state(root_pose(.15, .25), np.array([.02, 0, 0, 0, 0, .04]))
        writer = native.RootMotionWriter(self.fx.provider())
        self.assertLess(writer.summary()['maxima']['instantaneous_twist_max_abs'], 1e-4)
        interval = native.interval_twist(root_pose(0, np.deg2rad(179)), root_pose(.01, np.deg2rad(-179)), .1)
        np.testing.assert_allclose(interval, [.1, 0, 0, 0, 0, np.deg2rad(20)], atol=1e-12, rtol=0)

    def test_actual_base_speed_increment_and_acceleration_reject_independently(self):
        # Each analytical native snapshot remains FK/J/twist-consistent.  The
        # selected new guard rejects before tracking/FD can mask its diagnosis.
        cases = (
            ('linear_speed', root_pose(), [.10002, 0, 0, 0, 0, 0], 'base_linear_speed_mps'),
            ('angular_speed', root_pose(), [0, 0, 0, 0, 0, .15002], 'base_angular_speed_rps'),
            ('translation_increment', root_pose(.0009), [0]*6, 'base_translation_increment_m'),
            ('rotation_increment', root_pose(0, .0013), [0]*6, 'base_rotation_increment_rad'),
            ('linear_acceleration', root_pose(.000004), [.001, 0, 0, 0, 0, 0], 'base_linear_acceleration_mps2'),
            ('angular_acceleration', root_pose(0, .000015), [0, 0, 0, 0, 0, .003], 'base_angular_acceleration_rps2'),
        )
        for mode in ('NAVIGATING', 'NO_ROOT_WRITE'):
            for case, pose, twist, metric in cases:
                with self.subTest(mode=mode, case=case):
                    fixture = Fixture()
                    writer = native.RootMotionWriter(fixture.provider())
                    if mode == 'NAVIGATING':
                        writer.submit(writer.prepare(pose, reference_twist_w=np.asarray(twist), navigation_tick=1))
                    fixture.step(root=pose, twist=np.asarray(twist))
                    with self.assertRaises(pc.PoseCheckError) as raised:
                        writer.observe() if mode == 'NAVIGATING' else writer.observe_hold(pose)
                    self.assertEqual(raised.exception.details['metric'], metric)
                    summary = writer.summary()
                    self.assertTrue(summary['poisoned'])
                    self.assertEqual(summary['first_failure']['details']['metric'], metric)
                    self.assertEqual(summary['first_failure'][metric], summary['maxima'][metric])
                    self.assertEqual(summary['root_write_calls'], int(mode == 'NAVIGATING'))

    def test_actual_base_bounds_apply_to_no_write_observation_without_joint_clamp(self):
        writer = native.RootMotionWriter(self.fx.provider())
        self.fx.dq[1] = .003
        self.fx.q[1] = self.fx.dq[1]/120
        self.fx.step(root=root_pose(), twist=np.zeros(6))
        row = writer.observe_hold(root_pose())['record']
        self.assertTrue(row['checks_passed'])
        self.assertGreater(np.max(np.abs(writer.last['body_link_velocity_w'][1:])), 0.)
        self.assertEqual(row['base_linear_speed_mps'], 0.)
        self.assertEqual(row['base_angular_speed_rps'], 0.)
        self.assertEqual(writer.summary()['check_counts']['base_native_acceleration'], 1)
        self.assertEqual(writer.summary()['root_write_calls'], 0)

    def test_source_has_no_runtime_import_or_forbidden_write(self):
        path = ROOT / 'scripts/environments/_cr12_mobile_native.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module]
                self.assertFalse(any(n and n.split('.')[0] in ('torch', 'isaaclab', 'isaacsim', 'pxr', 'omni') for n in names))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                self.assertNotIn(node.func.attr, ('step', 'reset', 'set_root_velocities', 'write_root_velocity_to_sim',
                    'write_joint_state_to_sim', 'Set', 'Save', 'set_world_pose'))

    def test_real_bridge_opaque_token_native_observe_and_parking_do_not_rewrite(self):
        # Real bridge methods, real original FK/plan/native writer; synthetic
        # physics and sweep admission only.  No Camera or canonical success.
        from _cr12_mobile_execution import MobileExecutionControl, _digest
        from _cr12_mobile_base import MobileBasePlan, MechanismWindow
        control = MobileExecutionControl.__new__(MobileExecutionControl)
        writer = native.RootMotionWriter(self.fx.provider())
        control.writer, control.provider = writer, writer.provider
        control.plan = MobileBasePlan(self.fx.model)
        control.window = MechanismWindow(control.plan)
        control.actual = writer.initial
        control.window.observe(0, control.actual['root_pose'], control.actual['q'])
        control.target = control.plan.world_goal
        control.goal_hash = _digest(control.target)
        control.camera_identity = {'camera': 'fake-owned-camera'}
        control.capture = SimpleNamespace(device_identity=lambda: dict(control.camera_identity))
        control.phase, control.binding = 'NAVIGATING', SimpleNamespace(summary=lambda: {'claim': 'cpu-fake'})
        control.transport_q = np.zeros(6)
        control.navigation_ticks = control.hold_ticks = 0
        control.actual_path_length_m = 0.
        control.actual_navigation_path_length_m = 0.
        control.prepared = None
        control.sweep = SimpleNamespace(check_interval=lambda tick, root, q: {'tick': tick, 'fake': True})
        control.recorder = SimpleNamespace(result={'completed_physics_steps': 0})
        control.session = SimpleNamespace(index=0, poses=control.actual['body_poses'],
            q=control.actual['q'], dq=control.actual['dq'], submitted_q=np.zeros(6),
            submitted_dq=np.array([.001, 0, 0, 0, 0, 0]))
        with tempfile.TemporaryDirectory() as directory:
            control.raw_path = Path(directory) / 'ticks.jsonl'
            control.raw_path.touch()
            control.prepare_tick()
            self.assertIsNotNone(control.prepared)
            control.submit_root()
            pose, twist = reference(1)
            self.fx.step(twist=twist)
            native_sample = control.provider.read()
            control.session.poses = native_sample['body_poses']
            control.session.q, control.session.dq = native_sample['q'], native_sample['dq']
            control.recorder.result['completed_physics_steps'] = 1
            control.observe_physics()
            self.assertEqual(control.navigation_ticks, 1)
            self.assertIsNone(control.prepared)
            self.assertEqual(writer.write_calls, 1)
            # Preserve a nonzero dq_cmd from the original joint integrator.
            import json
            row = json.loads(control.raw_path.read_text().splitlines()[-1])
            self.assertEqual(row['dq_cmd'][0], .001)
            # The bridge's parking submission branch must never replay token.
            control.phase = 'BASE_HOLD'
            control.submit_root()
            self.assertEqual(writer.write_calls, 1)


if __name__ == '__main__':
    unittest.main()

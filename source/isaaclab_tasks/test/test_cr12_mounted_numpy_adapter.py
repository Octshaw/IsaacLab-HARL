"""One-view NumPy adapter against analytical CPU doubles; never PhysX/Kit."""
from __future__ import annotations
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))
import _cr12_mounted_numpy_adapter as mounted
import _cr12_pose_control as pc
from _cr12_asset_math import APPROVED_BODIES, BODY_NAMES, JOINT_NAMES, JOINT_LIMITS, TOTAL_MASS
from _cr12_native_time import NATIVE_DT
from _cr12_kinematic_carrier import CarrierMotionWriter
from test_cr12_kinematic_carrier import CarrierFixture, FakeCarrierView

PD = dict(stiffness=[200., 4000., 2000., 200., 1000., 150.], damping=[20., 550., 166., 12., 37., 7.])


class FrontendNumpy:
    pass


class RawArt:
    def __init__(self, fixture):
        old = fixture.fx.robot.root_physx_view
        self.fixture = fixture
        self.values = old.values
        self.prim_paths, self.link_paths, self.dof_paths = old.prim_paths, old.link_paths, old.dof_paths
        self.count, self.max_links, self.max_dofs, self.max_shapes = 1, 7, 6, 10
        self.is_homogeneous = True
        self.shared_metatype = SimpleNamespace(fixed_base=False, link_count=7, dof_count=6,
            link_names=list(BODY_NAMES), dof_names=list(JOINT_NAMES))
        self._frontend = fixture.frontend
        self.calls = []

    def __getattr__(self, name):
        if name.startswith('get_'):
            def read():
                self.calls.append(name)
                if name == self.fixture.fail_getter: raise RuntimeError('SYNTHETIC native getter fails')
                value = self.values[name]
                if self.fixture.getter_mutation: self.fixture.getter_mutation(name, self.fixture)
                return value
            return read
        raise AssertionError('Unexpected mutable native API: ' + name)

    def set_dof_position_targets(self, values, indices):
        self.calls.append('set_dof_position_targets')
        self.values['get_dof_position_targets'] = values.copy()
        if self.fixture.target_mismatch: self.values['get_dof_position_targets'][0, 0] += .001

    def set_dof_velocity_targets(self, values, indices):
        self.calls.append('set_dof_velocity_targets')
        self.values['get_dof_velocity_targets'] = values.copy()


class Contact:
    def __init__(self, fixture, path, targets):
        self.fixture = fixture
        self.sensor_paths, self.filter_paths = [path], list(targets)
        self.sensor_count, self.filter_count = 1, len(targets)
        self._frontend = fixture.frontend
        self.forces = np.zeros((1, len(targets), 3), np.float32)
        self.net = np.zeros((1, 3), np.float32)
        self.dts = []

    def get_contact_force_matrix(self, dt):
        self.dts.append(dt)
        return self.forces.copy()

    def get_net_contact_forces(self, dt):
        self.dts.append(dt)
        return self.net.copy()


class Sim:
    def __init__(self, fixture):
        self.fixture = fixture
        self._frontend = fixture.frontend
        self.device_ordinal, self.is_valid = -1, True
        self.factories, self.sync_calls = [], 0

    def create_articulation_view(self, path):
        self.factories.append(('articulation', path))
        return self.fixture.art

    def create_rigid_contact_view(self, path, filters):
        self.factories.append(('contact', path, list(filters)))
        view = Contact(self.fixture, path, filters)
        self.fixture.contact_views.append(view)
        return view

    def update_articulations_kinematic(self):
        self.sync_calls += 1
        if self.fixture.sync_crosses: self.fixture.fx.tick += 1
        return self.fixture.sync_return


class Fixture:
    def __init__(self):
        self.fx = CarrierFixture()  # All ports are analytical NumPy CPU doubles.
        self.fx.tick, self.fx.time = 1, NATIVE_DT
        self.frontend = FrontendNumpy()
        self.rows, self.contact_views = [], []
        self.active = True
        self.sync_crosses = self.target_mismatch = False
        self.sync_return = None
        self.fail_getter = self.getter_mutation = None
        self.art = RawArt(self)
        self.fx.robot.root_physx_view = self.art
        self.carrier = FakeCarrierView(self.fx)
        self.carrier.max_shapes = 1
        self.carrier._frontend = self.frontend
        self.sim = Sim(self)
        self.usd_bodies, self.com_principal = {}, []
        for name in BODY_NAMES:
            inertia = np.array(APPROVED_BODIES[name]['inertia3x3'])
            diagonal, axes = np.linalg.eigh(inertia)
            if np.linalg.det(axes) < 0: axes[:, 0] *= -1
            pose = np.eye(4); pose[:3, :3] = axes
            _, quaternion = pc.pose_to_wxyz(pose)
            self.com_principal.append(quaternion[[1, 2, 3, 0]])
            self.usd_bodies[name] = dict(diagonalInertia=diagonal.tolist())
        self.configuration = SimpleNamespace(EXPECTED_TOTAL_MASS_KG=TOTAL_MASS,
            EFFORT_LIMITS=[20., 60., 30., 10., 10., 5.], VELOCITY_LIMIT=.2)
        self.refresh_parameters()
        self.adapter = mounted.MountedNumpyAdapter(self.sim, self.carrier,
            info=self.fx.info, model=self.fx.model, expected_bodies=APPROVED_BODIES,
            usd_bodies=self.usd_bodies, configuration=self.configuration, selected_pd=PD,
            ground_path='/World/Ground', clock=self.fx.clock, guard=self.guard,
            record=lambda row: self.rows.append(copy.deepcopy(row)))

    def guard(self):
        if not self.active: raise RuntimeError('SYNTHETIC outside-step owner absent')

    def refresh_parameters(self):
        values = self.art.values
        values['get_coms'][0, :, 3:] = np.asarray(self.com_principal, np.float32)
        parameters = dict(get_masses=[[APPROVED_BODIES[name]['mass'] for name in BODY_NAMES]],
            get_inertias=[[np.array(APPROVED_BODIES[name]['inertia3x3']).reshape(9) for name in BODY_NAMES]],
            get_dof_limits=[JOINT_LIMITS], get_dof_stiffnesses=[PD['stiffness']], get_dof_dampings=[PD['damping']],
            get_dof_max_forces=[self.configuration.EFFORT_LIMITS], get_dof_max_velocities=[[.2] * 6],
            get_dof_friction_coefficients=[[0.] * 6], get_dof_armatures=[[0.] * 6])
        values.update({name: np.asarray(value, np.float32) for name, value in parameters.items()})

    def next(self, *, x=0., twist=None):
        self.fx.tick += 1; self.fx.time += NATIVE_DT
        root = self.fx.root.copy(); root[0, 3] = x
        self.fx.carrier_pose = root.copy()
        self.fx.state(root, np.zeros(6) if twist is None else twist)
        self.refresh_parameters()


class MountedNumpyAdapterTests(unittest.TestCase):
    def test_one_sim_native_identity_parameters_and_original_writer_initial_capture(self):
        f = Fixture(); result = f.adapter.initialize()
        self.assertIs(result['provider'], f.adapter.provider)
        sample = result['first_sample']
        self.assertEqual(sample['clock'], (1, NATIVE_DT))
        self.assertEqual(f.sim.sync_calls, 1)
        self.assertEqual(len(f.sim.factories), 9)
        self.assertEqual(f.sim.factories[0], ('articulation', '/World/CR12/agv'))
        self.assertEqual(f.adapter.identity['articulation']['max_shapes'], 10)
        writer = CarrierMotionWriter(f.adapter.provider)
        self.assertEqual(f.sim.sync_calls, 1, 'Original writer must consume explicit initial capture')
        self.assertIs(writer.initial, sample)
        self.assertEqual(writer.floating_jacobian_adapter['reference_point'], 'com')
        s = f.adapter.summary()
        for key in ('simulation_views_created', 'physics_steps', 'root_pose_writes', 'root_velocity_writes',
                    'joint_state_writes', 'parameter_writes'):
            self.assertEqual(s[key], 0)
        self.assertTrue(s['initialized']); self.assertIsNone(s['first_failure'])

    def test_cpu_frontend_shape_floating_mapping_and_no_foreign_views(self):
        for mode in ('ordinal', 'frontend', 'carrier_shape', 'foreign_carrier', 'fixed', 'shapes', 'names', 'path'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'ordinal': f.sim.device_ordinal = 0
                elif mode == 'frontend': f.sim._frontend = SimpleNamespace()
                elif mode == 'carrier_shape': f.carrier.max_shapes = 0
                elif mode == 'foreign_carrier': f.carrier._frontend = FrontendNumpy()
                elif mode == 'fixed': f.art.shared_metatype.fixed_base = True
                elif mode == 'shapes': f.art.max_shapes = 11
                elif mode == 'names': f.art.shared_metatype.dof_names = ['joint_1'] * 6
                else: f.art.prim_paths = ['/Wrong/root']
                with self.assertRaises((mounted.MountedAdapterError, pc.PoseCheckError, ValueError)):
                    f.adapter.initialize()
                self.assertFalse(f.adapter.initialized)

    def test_original_parameter_tolerances_and_raw_first_rejections(self):
        for name, index, value in (
            ('get_masses', (0, 0), 1.), ('get_coms', (0, 0, 0), 1.),
            ('get_inertias', (0, 0, 0), 0.), ('get_dof_limits', (0, 0, 0), -2.),
            ('get_dof_stiffnesses', (0, 0), 1.), ('get_dof_dampings', (0, 0), 1.),
            ('get_dof_max_forces', (0, 0), 1.), ('get_dof_max_velocities', (0, 0), 1.),
            ('get_dof_friction_coefficients', (0, 0), .1), ('get_dof_armatures', (0, 0), .1)):
            with self.subTest(getter=name):
                f = Fixture(); f.art.values[name][index] = value
                with self.assertRaises((mounted.MountedAdapterError, ValueError)): f.adapter.initialize()
                self.assertTrue(any(row.get('event') == 'mounted_native_getter' and row.get('api') == name for row in f.rows))
                self.assertFalse(f.adapter.initialized)

    def test_native_descriptor_nonfinite_and_boundary_failures_precede_next_call(self):
        for mode in ('dtype', 'shape', 'nan', 'getter_raise', 'clock', 'owner', 'sync_false'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'dtype': f.art.values['get_masses'] = f.art.values['get_masses'].astype(np.float64)
                elif mode == 'shape': f.art.values['get_masses'] = f.art.values['get_masses'][:, :-1]
                elif mode == 'nan': f.art.values['get_masses'][0, 0] = np.nan
                elif mode == 'getter_raise': f.fail_getter = 'get_masses'
                elif mode == 'clock': f.getter_mutation = lambda name, w: setattr(w.fx, 'tick', w.fx.tick + 1) if name == 'get_masses' else None
                elif mode == 'owner': f.active = False
                else: f.sync_return = False
                with self.assertRaises((mounted.MountedAdapterError, RuntimeError)): f.adapter.initialize()
                self.assertFalse(f.adapter.initialized)
                if mode in ('dtype', 'nan', 'clock'):
                    self.assertIn('articulation.get_masses', f.adapter.getter_packets)

    def test_original_joint_integrator_targets_and_real_target_readback(self):
        f = Fixture(); first = f.adapter.initialize()['first_sample']
        f.adapter.freeze_q_ref(first)
        f.adapter.submit_hold(first)
        self.assertEqual(f.adapter.hold_submissions, 1)
        self.assertEqual(f.adapter.controller.generation, 1)
        self.assertEqual(f.adapter.controller.dt, 1 / 120)
        self.assertEqual(f.art.values['get_dof_position_targets'].dtype, np.float32)
        self.assertEqual(f.art.values['get_dof_position_targets'].tolist(), [first['q'].tolist()])
        self.assertEqual(f.art.values['get_dof_velocity_targets'].tolist(), [[0.] * 6])
        self.assertEqual([name for name in f.art.calls if name.startswith('set_')],
            ['set_dof_position_targets', 'set_dof_velocity_targets'])
        f.adapter.provider.read()  # Consume the explicit initializer capture.
        f.next()
        sample = f.adapter.provider.read(); f.adapter.submit_hold(sample)
        self.assertEqual(f.adapter.hold_submissions, 2)
        self.assertEqual(f.adapter.q_ref.tolist(), first['q'].tolist())

    def test_joint_safety_and_failed_readback_never_commit(self):
        for mode in ('speed', 'margin', 'reference_repeat', 'target_mismatch', 'same_clock', 'controller_replace'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'speed': f.art.values['get_dof_velocities'][0, 0] = .251
                elif mode == 'margin': f.art.values['get_dof_positions'][0, 0] = JOINT_LIMITS[0][1] - .001
                first = f.adapter.initialize()['first_sample']
                if mode in ('speed', 'margin'):
                    with self.assertRaises(pc.PoseCheckError): f.adapter.freeze_q_ref(first)
                    self.assertEqual(f.adapter.hold_submissions, 0); continue
                f.adapter.freeze_q_ref(first)
                if mode == 'target_mismatch': f.target_mismatch = True
                elif mode == 'controller_replace': f.adapter.controller = pc.CommandIntegrator(first['q'])
                if mode == 'reference_repeat':
                    with self.assertRaises(mounted.MountedAdapterError): f.adapter.freeze_q_ref(first)
                elif mode == 'same_clock':
                    f.adapter.submit_hold(first)
                    with self.assertRaises(mounted.MountedAdapterError): f.adapter.submit_hold(first)
                else:
                    with self.assertRaises(mounted.MountedAdapterError): f.adapter.submit_hold(first)
                    self.assertEqual(f.adapter.controller.generation, 0)

    def test_q_reference_cannot_be_frozen_from_a_mutated_sample(self):
        f = Fixture(); sample = f.adapter.initialize()['first_sample']
        sample['q'][0] += .001
        with self.assertRaises(mounted.MountedAdapterError): f.adapter.freeze_q_ref(sample)
        self.assertIsNone(f.adapter.controller)

    def test_direct_contact_pairs_dt_and_no_fabricated_sensor_clock(self):
        f = Fixture(); f.adapter.initialize()
        packet = f.adapter.read_contacts()
        self.assertTrue(packet['complete'])
        self.assertEqual(packet['source'], 'direct_native_contact_view')
        self.assertEqual(packet['lab_sensor_timestamp'], 'NOT_APPLICABLE')
        self.assertEqual(set(packet['bodies']), set(BODY_NAMES) | {'carrier'})
        for index, name in enumerate(BODY_NAMES):
            expected = {f.fx.info['body_paths'][other] for j, other in enumerate(BODY_NAMES) if abs(index - j) > 1}
            if name != 'agv': expected.add('/World/Ground')
            expected.add('/World/CR12Carrier')
            self.assertEqual(set(f.adapter.contacts[name]['targets']), expected)
        self.assertEqual(len(f.adapter.contacts['carrier']['targets']), 8)
        self.assertTrue(all(view.dts == [NATIVE_DT, NATIVE_DT] for view in f.contact_views))
        self.assertFalse(any('_timestamp' in row for row in packet['bodies'].values()))
        f.next(); self.assertTrue(f.adapter.read_contacts()['complete'])

    def test_contact_failure_preserves_raw_and_mapping_clock_fail_closed(self):
        for mode in ('force', 'mapping', 'shape', 'same_clock', 'frontend'):
            with self.subTest(mode=mode):
                f = Fixture(); f.adapter.initialize()
                view = f.contact_views[0]
                if mode == 'force': view.forces[0, 0, 0] = .1001
                elif mode == 'mapping': view.filter_paths[0] = '/Wrong/body'
                elif mode == 'shape': view.forces = np.zeros((1, 1, 3), np.float32)
                elif mode == 'frontend': view._frontend = FrontendNumpy()
                else: f.adapter.read_contacts()
                with self.assertRaises(mounted.MountedAdapterError): f.adapter.read_contacts()
                if mode in ('force', 'shape'):
                    self.assertTrue(any(r.get('event') == 'mounted_contact_sample' for r in f.rows))
                self.assertIsNotNone(f.adapter.first_failure)

    def test_carrier_target_hook_uses_supplied_raw_view_with_no_root_writes(self):
        f = Fixture(); seen = []
        def hook(target, indices):
            seen.append((target.copy(), indices.copy(), f.fx.clock()))
            return f.carrier.set_kinematic_targets(target, indices)
        f.adapter.setter_hook = hook
        f.adapter.initialize()
        pose = f.fx.root.copy(); pose[0, 3] += 5e-6
        before = f.fx.root.copy()
        returned = f.adapter.carrier.submit_target(pose)
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0][0].dtype, np.float32)
        self.assertEqual(seen[0][1].dtype, np.uint32)
        self.assertEqual(f.carrier.calls, 1)
        self.assertEqual(f.adapter.carrier.target_calls, 1)
        np.testing.assert_array_equal(f.fx.root, before)
        self.assertAlmostEqual(returned[0], float(np.float32(5e-6)))

    def test_actual_state_read_guard_and_native_view_change_are_not_cached(self):
        f = Fixture(); f.adapter.initialize(); f.adapter.provider.read()
        for mode in ('metatype', 'carrier', 'inactive'):
            with self.subTest(mode=mode):
                f = Fixture(); f.adapter.initialize(); f.adapter.provider.read()
                if mode == 'metatype': f.art.shared_metatype.dof_names.reverse()
                elif mode == 'carrier': f.carrier.max_shapes = 0
                else: f.active = False
                with self.assertRaises((mounted.MountedAdapterError, RuntimeError)):
                    f.adapter.provider.read()


if __name__ == '__main__': unittest.main()

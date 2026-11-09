"""Actual initialization adapter and installed method AST; all physics is fake."""
from __future__ import annotations

import ast
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _cr12_carrier_reference_runtime as rr
import _cr12_fabric_initialization as fi
from _cr12_fabric_intervention_contract import OFF_CAPTURE, OFF_CONFIRM, ON_MATCH
from test_cr12_carrier_reference_runtime import FakeInstalledDemo, Fixture as FormalFakeFixture

ASYNC_SOURCE = Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/'
                    'omni.physx.demos/omni/physxdemos/utils/__init__.py')


def dispatch_method(name):
    tree = ast.parse(ASYNC_SOURCE.read_text(encoding='utf-8-sig'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'AsyncDemoBase')
    node = copy.deepcopy(next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name))
    namespace = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 str(ASYNC_SOURCE), 'exec'), namespace)
    return namespace[name]


class OriginalDispatchDemo(FakeInstalledDemo):
    _can_callback_physics_step = dispatch_method('_can_callback_physics_step')
    _on_physics_step = dispatch_method('_on_physics_step')


class FrontendNumpy:
    pass


class FakeNative:
    def __init__(self, fixture):
        self.fixture = fixture
        self.count = 1
        self.prim_paths = [rr.BODY_PATH]
        self._backend = SimpleNamespace(kind='SYNTHETIC_RIGID_BACKEND')

    def read(self, name):
        f = self.fixture
        f.getters.append(name)
        if f.fail_getter == name:
            raise RuntimeError('SYNTHETIC native getter failure: '+name)
        value = f.values[name].copy()
        if name == f.cross_getter:
            f.runtime.on_post(rr.NATIVE_DT)
        if name == f.identity_change_getter:
            f.current_identity['stage_id'] += 1
        if name == f.native_error_getter:
            f.native_error = True
        return value

    def get_masses(self): return self.read('get_masses')
    def get_coms(self): return self.read('get_coms')
    def get_inertias(self): return self.read('get_inertias')
    def get_transforms(self): return self.read('get_transforms')
    def get_velocities(self): return self.read('get_velocities')

    def set_kinematic_targets(self, target, indices):
        self.fixture.native_setters += 1
        raise AssertionError('SYNTHETIC setter must never be reached')


class FakeSimulationView:
    def __init__(self, fixture):
        self.fixture = fixture
        self.device_ordinal = -1
        self.is_valid = True
        self._frontend = FrontendNumpy()
        self._backend = SimpleNamespace(kind='SYNTHETIC_SIMULATION_BACKEND')

    def create_rigid_body_view(self, path):
        self.fixture.rigid_creations.append(path)
        return self.fixture.native


class Fixture:
    def __init__(self, role=OFF_CAPTURE, *, fail_journal=None):
        self.rows, self.stop_requests, self.getters = [], [], []
        self.frontends, self.rigid_creations = [], []
        self.native_setters = self.endpoint_checks = 0
        self.native_error = False
        self.fail_getter = self.cross_getter = self.identity_change_getter = self.native_error_getter = None
        self.current_identity = dict(stage='SYNTHETIC_STAGE', stage_id=29,
                                     scene='/World/physicsScene', generation=1)
        self.values = {key: np.array([value], dtype=np.float32) for key, value in (
            ('get_masses', [1.]), ('get_coms', [0., 0., 0., 0., 0., 0., 1.]),
            ('get_inertias', [1., 0., 0., 0., 1., 0., 0., 0., 1.]),
            ('get_transforms', list(rr.INITIAL_POSE)), ('get_velocities', [0.]*6))}
        self.native, self.sim = FakeNative(self), FakeSimulationView(self)
        def sink(row):
            if row['event'] == fail_journal:
                raise OSError('SYNTHETIC durable writer failure')
            self.rows.append(copy.deepcopy(row))
        self.runtime = fi.InitializationRuntime(run_role=role, journal=sink,
            request_stop=self.stop_requests.append, identity=self.current_identity,
            native_error_check=self.check_native, view_ready=lambda native, sim:dict(
                evidence_kind='SYNTHETIC_IDENTITY_PORT'), endpoint_state_check=self.endpoint,
            identity_check=lambda:copy.deepcopy(self.current_identity))
        cls = rr.build_reference_demo(OriginalDispatchDemo, self.runtime,
                                      is_stopped_event=lambda event:event == 'STOPPED')
        self.demo = cls()
        self.demo._tensor_api = SimpleNamespace(create_simulation_view=self.create_view)
        self.demo.create('SYNTHETIC_STAGE_TOKEN')
        self.runtime.arm_play(scene_identity='/World/physicsScene')

    def check_native(self):
        if self.native_error:
            raise rr.ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'SYNTHETIC native error')

    def create_view(self, frontend):
        self.frontends.append(frontend)
        return self.sim

    def endpoint(self):
        self.endpoint_checks += 1
        return dict(evidence_kind='SYNTHETIC_ENDPOINT_STATE', isolated=True,
                    fabric_enabled=self.runtime.run_role == ON_MATCH, tensors_enabled=True)

    def physics(self, *, legacy=True, outside=False):
        self.runtime.on_pre(rr.NATIVE_DT)
        if legacy and not outside:
            self.demo._on_physics_step(rr.NATIVE_DT)
        self.runtime.on_post(rr.NATIVE_DT)
        if legacy and outside:
            self.demo._on_physics_step(rr.NATIVE_DT)


class FabricInitializationTests(unittest.TestCase):
    def test_instance_local_adapter_does_not_replace_formal_first_callback(self):
        diagnostic = Fixture(); diagnostic.physics()
        formal = FormalFakeFixture(); formal.physics()
        self.assertEqual(diagnostic.runtime.source_calls['target'], 0)
        self.assertEqual(formal.runtime.source_calls['target'], 1)
        self.assertEqual(formal.native_calls, 1)
        self.assertEqual(formal.runtime.submitted_inputs[0]['target'][0][0], rr.EXPECTED_X[0])

    def test_original_tensor_ast_once_static_native_read_and_never_t1(self):
        for role in (OFF_CAPTURE, OFF_CONFIRM, ON_MATCH):
            for outside in (False, True):
                with self.subTest(role=role, outside=outside):
                    f = Fixture(role)
                    f.physics(outside=outside)
                    s = f.runtime.summary()
                    self.assertEqual(s['status'], fi.REACHED)
                    self.assertEqual(s['source_calls'], dict(create=1, tensor_start=1, target=0))
                    self.assertEqual(f.frontends, ['numpy'])
                    self.assertEqual(f.rigid_creations, [rr.BODY_PATH])
                    self.assertEqual(f.getters, list(f.values))
                    self.assertEqual(f.native_setters, 0)
                    self.assertEqual(f.demo._time, 0.)
                    self.assertEqual(s['last_accepted']['pose_xyzw'], list(rr.INITIAL_POSE))
                    self.assertEqual(s['last_accepted']['raw_twist'], [0.]*6)
                    self.assertEqual(s['target_attempts'], 0)
                    self.assertTrue(s['target_policy_closed'])
                    self.assertFalse(s['original_r1_qualified'])
                    self.assertFalse(s['d1_qualified'])
                    self.assertEqual(s['physics']['initialization_completed'], int(outside))
                    self.assertEqual(s['physics']['drain_completed'], int(not outside))
                    self.assertEqual(s['physics']['measurement_completed'], 0)
                    events = [row['event'] for row in f.rows]
                    for name in ('source_tensor_start_return', 'view_ready', 'actual_read',
                                 'initialization_boundary', 'probe_sealed'):
                        self.assertEqual(events.count(name), 1)
                    self.assertEqual(events.count('native_parameter'), 3)
                    self.assertLess(events.index('initialization_boundary'), events.index('probe_sealed'))
                    sealed = copy.deepcopy(f.runtime.sealed_probe)
                    f.physics()
                    self.assertEqual(f.runtime.sealed_probe, sealed)
                    self.assertEqual(len(f.getters), 5)
                    self.assertEqual(f.demo._time, 0.)

    def test_getter_failure_preserves_only_obtained_raw_prefix(self):
        order = list(Fixture().values)
        for getter in order:
            with self.subTest(getter=getter):
                f = Fixture(); f.fail_getter = getter
                f.physics()
                s = f.runtime.summary()
                self.assertFalse(s['probe_evidence_complete'])
                self.assertFalse(s['initialization_boundary_reached'])
                self.assertEqual(f.getters, order[:order.index(getter)+1])
                raw = [r for r in f.rows if r['event'] in ('native_parameter', 'native_getter_partial')]
                self.assertEqual([r['getter'] for r in raw], order[:order.index(getter)])
                self.assertIsNone(s['last_observed'])
                self.assertTrue(f.stop_requests)
                self.assertEqual(f.native_setters, 0)
                f.physics()
                self.assertEqual(f.getters, order[:order.index(getter)+1])

    def test_raw_invalid_dtype_shape_and_nonfinite_values_fail_after_copy(self):
        for getter, mode in (('get_masses', 'nan'), ('get_coms', 'shape'),
                             ('get_inertias', 'dtype'), ('get_transforms', 'nan'),
                             ('get_velocities', 'shape')):
            with self.subTest(getter=getter, mode=mode):
                f = Fixture()
                if mode == 'nan': f.values[getter][0, 0] = np.nan
                elif mode == 'shape': f.values[getter] = f.values[getter][:, :-1]
                else: f.values[getter] = f.values[getter].astype(np.float64)
                f.physics()
                raw = next(r for r in f.rows if r.get('getter') == getter and 'packet' in r)
                if mode == 'nan': self.assertEqual(raw['packet']['values'][0][0], {'invalid_float':'nan'})
                self.assertNotEqual(f.runtime.summary()['status'], fi.REACHED)
                self.assertEqual(f.getters[-1], getter)
                self.assertEqual(f.native_setters, 0)

    def test_native_view_and_generation_rejection_precedes_all_getters(self):
        for mode in ('ordinal', 'count', 'invalid', 'frontend', 'path', 'stage', 'scene', 'generation'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'ordinal': f.sim.device_ordinal = 0
                elif mode == 'count': f.native.count = 2
                elif mode == 'invalid': f.sim.is_valid = False
                elif mode == 'frontend': f.sim._frontend = SimpleNamespace()
                elif mode == 'path': f.native.prim_paths = ['/World/WrongBody']
                else: f.current_identity[mode] = 'CHANGED'
                f.physics()
                self.assertEqual(f.getters, [])
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])

    def test_native_error_before_initialization_or_between_getters_stops_prefix(self):
        for getter in (None, 'get_masses', 'get_transforms'):
            with self.subTest(getter=getter):
                f = Fixture()
                f.native_error = getter is None
                f.native_error_getter = getter
                f.physics()
                if getter is None:
                    self.assertEqual(f.frontends, [])
                    self.assertEqual(f.getters, [])
                else:
                    self.assertEqual(f.getters[-1], getter)
                    self.assertTrue(any(r.get('getter') == getter for r in f.rows))
                first = copy.deepcopy(f.runtime.first_failure)
                f.physics()
                self.assertEqual(f.runtime.first_failure, first)
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])

    def test_getter_crossing_physics_or_stage_preserves_raw_and_forbids_next_getter(self):
        for crossing in ('physics', 'stage'):
            with self.subTest(crossing=crossing):
                f = Fixture()
                if crossing == 'physics': f.cross_getter = 'get_transforms'
                else: f.identity_change_getter = 'get_transforms'
                f.runtime.on_pre(rr.NATIVE_DT)
                f.demo._on_physics_step(rr.NATIVE_DT)
                self.assertEqual(f.getters[-1], 'get_transforms')
                raw = next(r for r in f.rows if r.get('getter') == 'get_transforms')
                self.assertEqual(raw['packet']['values'][0], list(rr.INITIAL_POSE))
                self.assertIsNone(f.runtime.last_observed)
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])

    def test_legal_boundary_dt_repeat_play_and_closed_submit(self):
        for mode in ('outside_callback', 'wrong_dt', 'second_play', 'submit'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'outside_callback':
                    with self.assertRaises(rr.ReferenceFailure): f.runtime.finish_initialization(f.demo, rr.NATIVE_DT)
                elif mode == 'wrong_dt':
                    f.demo._on_physics_step(1/60)
                    self.assertIsNotNone(f.runtime.first_failure)
                elif mode == 'second_play':
                    with self.assertRaises(rr.ReferenceFailure): f.runtime.arm_play()
                else:
                    with self.assertRaises(rr.ReferenceFailure): f.runtime.submit(None, None)
                    self.assertEqual(f.runtime.blocked_target_invocations, 1)
                    self.assertTrue(f.stop_requests)
                self.assertEqual(f.getters, [])
                self.assertEqual(f.native_setters, 0)

    def test_initialization_four_drain_four_total_eight_limits_keep_actual_counts(self):
        f = Fixture()
        for _ in range(4): f.physics(legacy=False)
        f.physics()
        self.assertEqual(f.runtime.summary()['status'], fi.REACHED)
        for _ in range(3): f.physics()
        s = f.runtime.summary()
        self.assertEqual((s['physics']['initialization_completed'], s['physics']['drain_completed']), (4, 4))
        self.assertEqual((s['physics']['started'], s['physics']['completed']), (8, 8))
        self.assertEqual(s['status'], fi.REACHED)
        sealed = copy.deepcopy(f.runtime.sealed_probe)
        f.runtime.on_pre(rr.NATIVE_DT)
        self.assertEqual(f.runtime.physics_counts()['started'], 9)
        self.assertNotEqual(f.runtime.summary()['status'], fi.REACHED)
        self.assertEqual(f.runtime.sealed_probe, sealed)
        f.runtime.on_post(rr.NATIVE_DT)
        self.assertEqual(f.runtime.physics_counts()['completed'], 9)
        for mode in ('initialization', 'drain'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'drain': f.physics()
                for _ in range(5): f.physics(legacy=False)
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])

    def test_no_error_no_boundary_is_not_success_and_endpoint_failure_keeps_actual(self):
        f = Fixture()
        self.assertEqual(f.runtime.summary()['status'], fi.NOT_REACHED)
        f.physics(legacy=False)
        self.assertFalse(f.runtime.summary()['probe_evidence_complete'])
        f.runtime.abort('SYNTHETIC outer budget ended')
        self.assertFalse(f.runtime.summary()['initialization_boundary_reached'])
        f = Fixture()
        def endpoint_failure(): raise RuntimeError('SYNTHETIC intervention no longer isolated')
        f.runtime._endpoint_state_check = endpoint_failure
        f.physics()
        self.assertEqual(f.runtime.last_observed['pose_xyzw'], list(rr.INITIAL_POSE))
        self.assertIsNone(f.runtime.last_accepted)
        self.assertFalse(f.runtime.summary()['probe_evidence_complete'])

    def test_journal_failure_first_error_and_source_stopped_do_not_forge_success(self):
        for event in ('native_parameter', 'actual_read', 'initialization_boundary', 'probe_sealed'):
            with self.subTest(event=event):
                f = Fixture(fail_journal=event)
                f.physics()
                self.assertTrue(f.stop_requests)
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])
                self.assertEqual(f.native_setters, 0)
        f = Fixture(); f.physics()
        first_sample = copy.deepcopy(f.runtime.last_accepted)
        f.demo.on_simulation_event('STOPPED')
        self.assertTrue(f.runtime.summary()['stopped_event_observed'])
        self.assertEqual(f.runtime.last_accepted, first_sample)
        self.assertEqual(f.demo.cleanup_ran, 1)

    def test_only_independent_roles_and_hooks_are_admitted(self):
        for role in ('R1', 'D1', 'DIAG_NATIVE', None):
            with self.subTest(role=role):
                with self.assertRaises(ValueError): Fixture(role)
        f = Fixture()
        with self.assertRaises(TypeError):
            fi.InitializationRuntime(run_role=OFF_CAPTURE, journal=f.rows.append,
                request_stop=f.stop_requests.append, identity=f.current_identity,
                native_error_check=None, view_ready=lambda *_:{},
                endpoint_state_check=lambda:{}, identity_check=lambda:f.current_identity)


if __name__ == '__main__':
    unittest.main(verbosity=2)

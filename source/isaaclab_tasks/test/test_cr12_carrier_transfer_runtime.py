"""Real carrier adapter and installed dispatch AST; synthetic CPU native ports only."""
from __future__ import annotations
import ast
import copy
from pathlib import Path
import queue
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import _cr12_carrier_transfer_contract as contract
import _cr12_carrier_transfer_runtime as transfer
import _cr12_carrier_reference_runtime as original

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


class CarrierSource:
    """Only original installed dispatch, with the new frozen carrier generator."""
    _can_callback_physics_step = dispatch_method('_can_callback_physics_step')
    _on_physics_step = dispatch_method('_on_physics_step')
    on_tensor_start = transfer.carrier_on_tensor_start
    on_physics_step = transfer.carrier_on_physics_step

    def __init__(self):
        self._is_stopped = False
        self._tensor_started = False
        self.cleanup_threads = []

    def create(self, stage):
        self._carrier_target_index = 0

    def on_simulation_event(self, event):
        if event == 'STOPPED':
            self.cleanup_threads.append((threading.get_ident(), threading.get_native_id()))


class FrontendNumpy:
    pass


class Native:
    def __init__(self, fixture):
        self.fixture = fixture
        self.count, self.max_shapes = 1, 1
        self.prim_paths = [contract.BODY_PATH]
        self._backend = SimpleNamespace(kind='SYNTHETIC_CARRIER_RIGID_BACKEND')

    def read(self, name):
        f = self.fixture
        f.getters.append(name)
        if name == f.fail_getter:
            raise RuntimeError('SYNTHETIC getter failure: ' + name)
        result = f.values[name].copy()
        if f.getter_mutation:
            f.getter_mutation(name, f)
        return result

    def get_masses(self): return self.read('get_masses')
    def get_coms(self): return self.read('get_coms')
    def get_inertias(self): return self.read('get_inertias')
    def get_transforms(self): return self.read('get_transforms')
    def get_velocities(self): return self.read('get_velocities')

    def set_kinematic_targets(self, target, indices):
        f = self.fixture
        f.native_setters += 1
        f.native_buffers.append((target.copy(), indices.copy()))
        f.pending_target = target.copy()
        if f.immediate_echo:
            f.values['get_transforms'] = target.copy()
        if f.setter_mutation:
            f.setter_mutation(f)
        if f.setter_exception:
            raise RuntimeError('SYNTHETIC setter rejection')
        return f.setter_return


class SimulationView:
    def __init__(self, fixture):
        self.fixture = fixture
        self.device_ordinal, self.is_valid = -1, True
        self._frontend = FrontendNumpy()
        self._backend = SimpleNamespace(kind='SYNTHETIC_CARRIER_SIMULATION_BACKEND')

    def create_rigid_body_view(self, path):
        self.fixture.rigid_creations.append(path)
        return self.fixture.native


class Fixture:
    """Reusable actual runtime fixture for the independent supervisor CPU gate."""
    def __init__(self, *, expected_phase=None, phase='OUTSIDE_STEP'):
        self.phase = phase
        self.rows, self.stop_requests, self.getters, self.frontends = [], [], [], []
        self.rigid_creations, self.native_buffers, self.endpoint_phases = [], [], []
        self.native_setters = 0
        self.pending_target = None
        self.playing = True
        self.no_response = self.immediate_echo = self.native_error = self.setter_exception = False
        self.setter_return = None
        self.fail_getter = self.endpoint_failure = None
        self.journal_mutation = self.getter_mutation = self.setter_mutation = None
        self.current_identity = dict(stage='SYNTHETIC_CARRIER_STAGE', stage_id=29,
            scene=contract.SCENE_PATH, generation=1)
        p = contract.parameter_contract()
        self.values = {key: np.array(value, dtype=np.float32) for key, value in (
            ('get_masses', p['masses']), ('get_coms', p['coms']), ('get_inertias', p['inertias']),
            ('get_transforms', p['initial_transforms']), ('get_velocities', [[0.] * 6]))}
        self.native, self.sim = Native(self), SimulationView(self)
        self.runtime = transfer.CarrierTransferRuntime(execution_case=contract.MINIMAL_RIGID,
            run_role=contract.MINIMAL_RIGID, journal=self.sink, request_stop=self.stop_requests.append,
            identity=self.current_identity, native_error_check=self.check_native,
            view_ready=lambda native, sim: dict(evidence_kind='SYNTHETIC_CARRIER_NATIVE_PORT'),
            endpoint_state_check=self.endpoint, expected_phase=expected_phase,
            identity_check=lambda: dict(copy.deepcopy(self.current_identity), playing=self.playing))
        self.demo = transfer.build_carrier_demo(CarrierSource, self.runtime,
            is_stopped_event=lambda event: event == 'STOPPED')()
        self.demo._tensor_api = SimpleNamespace(create_simulation_view=self.create_view)
        self.demo.create('SYNTHETIC_CARRIER_STAGE_TOKEN')
        self.runtime.arm_play(scene_identity=contract.SCENE_PATH)

    def sink(self, row):
        self.rows.append(dict(copy.deepcopy(row), journal_sequence=len(self.rows) + 1))
        if self.journal_mutation:
            self.journal_mutation(row, self)

    def create_view(self, frontend):
        self.frontends.append(frontend)
        return self.sim

    def check_native(self):
        if self.native_error:
            raise original.ReferenceFailure('NATIVE_RUNTIME_FAILURE', 'SYNTHETIC native error')

    def endpoint(self, phase=None):
        self.endpoint_phases.append(phase)
        if phase == self.endpoint_failure:
            raise original.ReferenceFailure('CONFIGURATION_NOT_ESTABLISHED', 'SYNTHETIC endpoint admission failed')
        return dict(phase=phase, fabric_enabled=False, tensors_enabled=True,
            observed=contract.scene_contract(), admission_problems=[],
            evidence=dict(kind='SYNTHETIC_CONFIG_PORT_NOT_USD', geometry=contract.geometry_contract()))

    def physics(self, *, legacy=True, outside=None, dt=None):
        outside = (self.phase == 'OUTSIDE_STEP') if outside is None else outside
        dt = contract.H if dt is None else dt
        self.runtime.on_pre(dt)
        if legacy and not outside:
            self.demo._on_physics_step(dt)
        if self.pending_target is not None and not self.no_response:
            self.values['get_transforms'] = self.pending_target.copy()
            self.pending_target = None
        self.runtime.on_post(dt)
        if legacy and outside:
            self.demo._on_physics_step(dt)

    def step(self):
        self.physics()


class Worker:
    def __init__(self):
        self.commands = queue.Queue()
        self.thread = threading.Thread(target=self.loop)
        self.thread.start()

    def loop(self):
        while True:
            task = self.commands.get()
            if task is None:
                return
            function, done, errors = task
            try:
                function()
            except BaseException as exc:
                errors.append(exc)
            finally:
                done.set()

    def call(self, function):
        done, errors = threading.Event(), []
        self.commands.put((function, done, errors))
        if not done.wait(3):
            raise AssertionError('SYNTHETIC worker did not return')
        if errors:
            raise errors[0]

    def close(self):
        self.commands.put(None)
        self.thread.join(3)
        if self.thread.is_alive():
            raise AssertionError('SYNTHETIC worker leaked')


def complete_fixture(*, migrate=False, phase='OUTSIDE_STEP', stopped=True, drain=True):
    f = Fixture(phase=phase)
    if migrate:
        workers = [Worker(), Worker()]
        try:
            for index in range(6):
                workers[index % 2].call(f.step)
        finally:
            for worker in workers:
                worker.close()
    else:
        for _ in range(6):
            f.step()
    if drain:
        f.physics(legacy=False)
    if stopped:
        f.demo.on_simulation_event('STOPPED')
    return f


class CarrierTransferRuntimeTests(unittest.TestCase):
    def test_explicit_contract_float32_target_precision_and_old_defaults(self):
        self.assertEqual(contract.H, float(np.float32(1 / 120)))
        self.assertEqual(contract.scene_contract()['gravity'], float(np.float32(9.81)))
        self.assertEqual(contract.geometry_contract()['collision_prim_count'], 2)
        self.assertEqual(original.BODY_PATH, '/World/MovingBody')
        self.assertEqual(original.NATIVE_DT, float(np.float32(1 / 60)))
        self.assertEqual(original.INITIAL_POSE, (115., 0., 150., 0., 0., 0., 1.))
        self.assertNotEqual(contract.parameter_hash(), '')
        for index in (1, 2, 3):
            with self.subTest(index=index):
                target, indices = transfer.target_buffers(index)
                self.assertEqual(target.dtype, np.float32)
                self.assertEqual(indices.dtype, np.uint32)
                self.assertEqual(target.shape, (1, 7))
                self.assertEqual(target.tolist(), [contract.target_pose(index)])
                self.assertTrue(target.flags.c_contiguous)
                self.assertEqual(target[0, 2], np.float32(.053))
        for case in ('R1', 'D1', 'MOUNTED_CR12', 'OFF_NUMPY_TARGET'):
            with self.subTest(case=case), self.assertRaises(ValueError):
                contract.require_case(case)

    def test_six_callback_protocol_both_phases_and_real_serial_migration(self):
        for phase in ('OUTSIDE_STEP', 'BETWEEN_PRE_AND_POST'):
            for migrate in (False, True):
                with self.subTest(phase=phase, migrate=migrate):
                    f = complete_fixture(phase=phase, migrate=migrate)
                    s = f.runtime.summary()
                    self.assertEqual(s['status'], contract.PASS, s['first_failure'])
                    self.assertTrue(s['probe_evidence_complete'])
                    self.assertTrue(s['sequential_contract_complete'])
                    self.assertEqual((s['protocol_callbacks'], s['responses'], s['holds'], s['measured_intervals']), (6, 3, 2, 5))
                    self.assertEqual((f.native_setters, s['target_attempts'], s['target_returns']), (3, 3, 3))
                    self.assertEqual(s['source_calls'], dict(create=1, tensor_start=1, target=3))
                    self.assertEqual(s['observed_phase'], phase)
                    self.assertEqual(f.frontends, ['numpy'])
                    self.assertEqual(f.rigid_creations, [contract.BODY_PATH])
                    self.assertEqual(s['initialization_view_identity']['max_shapes'], 1)
                    self.assertEqual(s['sequential_guard']['thread_migrations'], 5 if migrate else 0)
                    self.assertEqual(s['physics']['completed'], 7)
                    self.assertEqual(f.endpoint_phases, ['initialization_endpoint', 'execution_endpoint'])
                    self.assertTrue(all(row['source_case_id'] == contract.MINIMAL_RIGID for row in f.rows))
                    self.assertEqual(s['source_case_id'], contract.MINIMAL_RIGID)
                    self.assertEqual(s['velocity_phase'], 'UNKNOWN')
                    for interval in f.runtime.interval_evidence:
                        self.assertEqual(interval['fd_linear_mps'], interval['reference_linear_mps'])
                        self.assertEqual(interval['raw_native_twist'], [0.] * 6)
                    self.assertLess(f.runtime.interval_evidence[2]['fd_linear_mps'][0], 0)
                    self.assertEqual([row['fd_linear_mps'] for row in f.runtime.interval_evidence[3:]], [[0.] * 3, [0.] * 3])

    def test_raw_before_assert_and_initial_shape_mass_com_inertia_admission(self):
        changes = [('get_masses', 0, 0.), ('get_coms', 0, .5), ('get_inertias', 4, 0.),
                   ('get_transforms', 2, 150.), ('get_velocities', 0, float('nan'))]
        for getter, index, value in changes:
            with self.subTest(getter=getter):
                f = Fixture(); f.values[getter][0, index] = value
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.native_setters, 0)
                packet = next(row['packet'] for row in f.rows if row.get('getter') == getter and 'packet' in row)
                self.assertEqual(packet['values'][0][index], {'invalid_float': 'nan'} if np.isnan(value) else value)
        for mode in ('ordinal', 'count', 'max_shapes', 'path', 'frontend', 'invalid'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'ordinal': f.sim.device_ordinal = 0
                elif mode == 'count': f.native.count = 2
                elif mode == 'max_shapes': f.native.max_shapes = 0
                elif mode == 'path': f.native.prim_paths = ['/World/MovingBody']
                elif mode == 'frontend': f.sim._frontend = SimpleNamespace()
                else: f.sim.is_valid = False
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual((f.native_setters, len(f.getters)), (0, 0))

    def test_native_getter_clock_generation_view_and_shape_changes_stop_before_target(self):
        for mode in ('clock', 'generation', 'view', 'max_shapes', 'playing', 'exception'):
            with self.subTest(mode=mode):
                f = Fixture()
                def mutate(name, world):
                    if name != 'get_transforms': return
                    if mode == 'clock': world.runtime.on_pre(contract.H)
                    elif mode == 'generation': world.current_identity['generation'] = 2
                    elif mode == 'view': world.sim.is_valid = False
                    elif mode == 'max_shapes': world.native.max_shapes = 0
                    elif mode == 'playing': world.playing = False
                if mode == 'exception': f.fail_getter = 'get_transforms'
                else: f.getter_mutation = mutate
                f.step()
                self.assertEqual(f.native_setters, 0)
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertFalse(f.runtime.summary()['sequential_guard']['lock_locked'])

    def test_60hz_wrong_phase_repeated_or_skipped_interval_rejected(self):
        for mode in ('60hz', 'expected_phase', 'repeated', 'skipped'):
            with self.subTest(mode=mode):
                f = Fixture(expected_phase='BETWEEN_PRE_AND_POST' if mode == 'expected_phase' else None)
                if mode == '60hz':
                    f.physics(dt=original.NATIVE_DT)
                else:
                    f.step()
                    if mode == 'repeated': f.demo._on_physics_step(contract.H)
                    elif mode == 'skipped':
                        f.physics(legacy=False); f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.native_setters, int(mode in ('repeated', 'skipped')))

    def test_no_response_immediate_echo_and_hold_drift_are_physical_failures(self):
        for mode in ('no_response', 'echo', 'hold_drift'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'no_response': f.no_response = True
                elif mode == 'echo': f.immediate_echo = True
                for _ in range(4 if mode == 'hold_drift' else 1): f.step()
                if mode == 'hold_drift': f.values['get_transforms'][0, 0] += .00001
                if mode != 'echo': f.step()
                self.assertEqual(f.runtime.first_failure['category'], 'TARGET_POSE_RESPONSE_MISMATCH')
                self.assertEqual(f.native_setters, 3 if mode == 'hold_drift' else 1)
                self.assertEqual(f.runtime.holds, 0)

    def test_invalid_target_descriptors_and_old_formula_never_reach_native(self):
        for mode in ('shape', 'dtype', 'index_dtype', 'index_value', 'old_formula', 'nan', 'strided'):
            with self.subTest(mode=mode):
                f = Fixture(); target, indices = transfer.target_buffers(1)
                if mode == 'shape': target = target[:, :-1]
                elif mode == 'dtype': target = target.astype(np.float64)
                elif mode == 'index_dtype': indices = indices.astype(np.int32)
                elif mode == 'index_value': indices[0] = 1
                elif mode == 'old_formula': target[0, 0] = original.EXPECTED_X[0]
                elif mode == 'nan': target[0, 0] = np.nan
                elif mode == 'strided':
                    base = np.zeros((1, 14), dtype=np.float32); base[:, ::2] = target; target = base[:, ::2]
                with patch.object(transfer, 'target_buffers', return_value=(target, indices)):
                    f.step()
                self.assertEqual(f.native_setters, 0)
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(sum(row['event'] == 'source_input' for row in f.rows), 1)

    def test_api_rejection_and_target_identity_checks_preserve_first_failure(self):
        for mode in ('false', 'exception', 'journal_view', 'native_generation'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'false': f.setter_return = False
                elif mode == 'exception': f.setter_exception = True
                elif mode == 'journal_view':
                    f.journal_mutation = lambda row, world: setattr(world.sim, 'is_valid', False) if row['event'] == 'target_before' else None
                else: f.setter_mutation = lambda world: world.current_identity.update(generation=2)
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.native_setters, 0 if mode == 'journal_view' else 1)
                self.assertEqual(len(f.stop_requests), 1)
                if mode in ('false', 'exception'):
                    self.assertEqual(f.runtime.first_failure['category'], 'TARGET_API_REJECTED')

    def test_nonblocking_foreign_overlap_does_not_read_or_journal(self):
        for location in ('native', 'journal'):
            with self.subTest(location=location):
                f = Fixture(); entered, release = threading.Event(), threading.Event()
                def hold():
                    entered.set()
                    if not release.wait(3): raise AssertionError('SYNTHETIC owner timeout')
                if location == 'native': f.setter_mutation = lambda world: hold()
                else: f.journal_mutation = lambda row, world: hold() if row['event'] == 'target_before' else None
                owner = threading.Thread(target=f.step); owner.start()
                self.assertTrue(entered.wait(3))
                before = (len(f.rows), len(f.getters))
                contender = threading.Thread(target=lambda: f.demo._on_physics_step(contract.H))
                try:
                    contender.start(); contender.join(.5)
                    self.assertFalse(contender.is_alive())
                    self.assertEqual((len(f.rows), len(f.getters)), before)
                    self.assertIsNone(f.runtime.sealed_probe)
                finally:
                    release.set(); owner.join(3); contender.join(3)
                self.assertFalse(owner.is_alive())
                self.assertEqual(f.runtime.first_failure['message'], 'TRUE_REENTRANCY')
                self.assertFalse(f.runtime.summary()['sequential_guard']['lock_locked'])

    def test_nested_reentry_and_stale_owner_do_not_release_foreign_owner(self):
        f = Fixture(); snapshots = []
        def nested(world):
            token = world.runtime._seq_owner
            world.demo._on_physics_step(contract.H)
            snapshots.append((world.runtime._seq_owner is token, world.runtime._seq_lock.locked()))
        f.setter_mutation = nested; f.step()
        self.assertEqual(snapshots, [(True, True)])
        self.assertEqual(f.runtime.first_failure['message'], 'TRUE_REENTRANCY')
        self.assertEqual(f.native_setters, 1)
        f = Fixture(); f.runtime._legacy_busy = True; f.step()
        self.assertEqual(f.runtime.first_failure['message'], 'STALE_OR_INCOMPLETE_GUARD')
        self.assertEqual(f.native_setters, 0)

    def test_seal_exit_stop_cleanup_order_and_no_late_target(self):
        f = complete_fixture()
        sealed = copy.deepcopy(f.runtime.sealed_probe)
        self.assertEqual((sealed['sequential_guard']['accepted_entries'], sealed['sequential_guard']['completed_exits']), (6, 5))
        self.assertEqual(sealed['sequential_guard']['active_owner']['owner_token'], 6)
        exits = [row for row in f.rows if row['event'] == 'sequential_legacy_exit']
        stop = next(row for row in f.rows if row['event'] == 'sequential_stop_requested')
        cleanup = next(row for row in f.rows if row['event'] == 'source_STOPPED_cleanup')
        self.assertLess(exits[-1]['journal_sequence'], stop['journal_sequence'])
        self.assertLess(stop['journal_sequence'], cleanup['journal_sequence'])
        self.assertTrue(stop['actual_request_returned'])
        self.assertEqual(f.demo.cleanup_threads, [(cleanup['cleanup_python_thread_id'], cleanup['cleanup_native_thread_id'])])
        self.assertEqual(cleanup['cleanup_python_thread_id'], cleanup['sequential_cleanup_request']['python_thread_id'])
        f.demo._on_physics_step(contract.H)
        self.assertEqual((f.native_setters, len(f.stop_requests)), (3, 1))
        self.assertEqual(f.runtime.sealed_probe, sealed)

    def test_stopped_overlap_does_not_migrate_source_cleanup(self):
        f = Fixture(); entered, release = threading.Event(), threading.Event()
        def hold(world):
            entered.set()
            if not release.wait(3): raise AssertionError('SYNTHETIC owner timeout')
        f.setter_mutation = hold
        owner = threading.Thread(target=f.step); owner.start()
        self.assertTrue(entered.wait(3))
        try:
            f.demo.on_simulation_event('STOPPED')
            self.assertEqual(f.demo.cleanup_threads, [])
        finally:
            release.set(); owner.join(3)
        self.assertFalse(owner.is_alive())
        self.assertEqual(f.demo.cleanup_threads, [])
        self.assertEqual(f.runtime.first_failure['where'], 'source_STOPPED_cleanup_context')
        self.assertEqual(f.runtime.summary()['sequential_guard']['cleanup_rejections'][0]['cleanup_status'], 'NOT_EXECUTED')

    def test_endpoint_change_or_second_view_rejected_without_extra_target(self):
        for mode in ('initial_endpoint', 'final_endpoint', 'second_tensor_start'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode != 'second_tensor_start':
                    f.endpoint_failure = 'initialization_endpoint' if mode == 'initial_endpoint' else 'execution_endpoint'
                    for _ in range(6): f.step()
                else:
                    f.step(); f.demo._tensor_started = False; f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.native_setters, {'initial_endpoint': 0, 'final_endpoint': 3, 'second_tensor_start': 1}[mode])
                self.assertEqual(f.frontends, ['numpy'])


if __name__ == '__main__':
    unittest.main()

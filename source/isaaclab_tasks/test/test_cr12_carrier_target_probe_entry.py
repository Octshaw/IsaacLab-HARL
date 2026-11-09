"""Bounded CPU checks of target-probe admission and entry boundaries.

Temporary fixtures exercise real hash/config/retry validators. No test creates an
App, invokes a native getter/setter, or supplies a fake runtime PASS certificate.
"""
from __future__ import annotations

import ast
import copy
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
ENVIRONMENTS = ROOT / 'scripts/environments'
sys.path.insert(0, str(ENVIRONMENTS))
import _cr12_carrier_target_probe as probe
import supervise_cr12_carrier_target_capability as supervisor
import run_cr12_carrier_target_capability_probe as entry


@contextmanager
def recorder_fixture():
    with tempfile.TemporaryDirectory() as directory:
        recorder = entry.Recorder(directory)
        try:
            yield directory, recorder
        finally:
            recorder.trace.close()


class FrozenFixture:
    """Independent temporary source/config bytes, using actual file readers."""
    NAMES = (
        supervisor.ENTRY, supervisor.SELF,
        'scripts/environments/_cr12_carrier_target_probe.py',
        'scripts/environments/_cr12_owned_process.py',
        'scripts/environments/_cr12_private_user_config.py',
        'scripts/environments/_cr12_mobile_startup_diagnostics.py',
        'scripts/environments/_cr12_mobile_window_observer.py',
        'scripts/environments/_cr12_policy_startup_recovery.py',
        'scripts/environments/_windows_runtime_startup.py',
    )

    def __init__(self, root):
        self.root = Path(root)
        self.output = self.root / 'logs/probe'
        self.source_config = self.root / 'source_config.json'
        self.config = {'persistent': {'app': {'window': {
            'width': 1440, 'height': 900, 'maximized': False}}}}
        self.write(self.source_config, self.config)
        for name in self.NAMES:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('# distinct CPU admission fixture: ' + name, encoding='utf-8')
        self.installed = self.root / 'installed_source.py'
        self.installed.write_text('# stand-in source bytes; no imports\n', encoding='utf-8')
        evidence = self.root / 'cpu.json'
        self.write(evidence, {'kind': 'test fixture evidence, not runtime evidence'})
        self.base = dict(candidate='usd_kinematic_single_transform_op_v1',
            cpu_checks_passed=True, profile=probe.profile_manifest(),
            direct_input_sha256={p: supervisor.owned.sha(self.root / p) for p in self.NAMES},
            installed_source_sha256={str(self.installed): supervisor.owned.sha(self.installed)},
            cpu_evidence_sha256={'cpu.json': supervisor.owned.sha(evidence)},
            startup_recovery=supervisor.recovery_manifest(),
            limits=dict(apps=2, constructor_s=180, owned_tree_s=600, init_physics=4,
                        probe_physics=12, total_physics=16, target_calls=4))
        self.frozen = {}
        for index in (1, 2):
            attempt = self.output / f'attempt_{index:02d}'
            private = attempt / 'private_config/user.config.json'
            self.write(private, self.config)
            f = copy.deepcopy(self.base)
            f['private_config'] = {
                'source_before': supervisor.private.snapshot(self.source_config)[0],
                'private_pre_app': supervisor.private.snapshot(private)[0]}
            f['retry_reason'] = dict(kind='constructor_same_configuration')
            self.frozen[index] = f
            self.save(index)
        self.prior = dict(all_owned_processes_exited=True, capability_observed=False,
            app_ready_event=None, probe_physics=0, candidate_stop_required=None,
            stage_names=['process_started', 'app_constructor_begin'])
        self.save_prior()

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, allow_nan=False), encoding='utf-8')

    def save(self, index):
        self.write(self.output / f'attempt_{index:02d}/preflight.json', self.frozen[index])

    def save_prior(self):
        self.write(self.output / 'attempt_01/supervisor_result.json', self.prior)


class SupervisorAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.f = FrozenFixture(self.temp.name)
        for owner, name, value in ((supervisor, 'ROOT', self.f.root),
                                    (supervisor, 'OUTPUT', self.f.output),
                                    (supervisor.owned, 'SOURCE_CONFIG', self.f.source_config)):
            p = patch.object(owner, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_two_apps_strict_integer_cap_and_probe_only_command(self):
        for value in (0, 3, -1, True, 1.0, '1', None):
            with self.subTest(attempt=value), self.assertRaises(ValueError):
                supervisor.attempt_path(value)
        f = supervisor.check_frozen(1)
        command = supervisor.build_command(supervisor.attempt_path(1), f)
        self.assertEqual(command.count(supervisor.ENTRY), 1)
        self.assertEqual(command[command.index('--device')+1], 'cuda:0')
        self.assertIn('--enable_cameras', command)  # Startup capability flag, no Camera construction.
        self.assertNotIn('--headless', command)
        self.assertFalse(any('run_cr12_carrier_move_park' in token for token in command))

    def test_strict_profile_limits_cpu_and_dependency_admission(self):
        original = copy.deepcopy(self.f.frozen[1])
        for kind in ('profile', 'cpu_boolean', 'empty_cpu', 'empty_installed',
                     'missing_input', 'limit_type', 'limit_increase'):
            with self.subTest(kind=kind):
                f = copy.deepcopy(original)
                if kind == 'profile':
                    f['profile']['targets'][0]['x_m'] *= 2
                elif kind == 'cpu_boolean':
                    f['cpu_checks_passed'] = 1
                elif kind == 'empty_cpu':
                    f['cpu_evidence_sha256'] = {}
                elif kind == 'empty_installed':
                    f['installed_source_sha256'] = {}
                elif kind == 'missing_input':
                    del f['direct_input_sha256'][self.f.NAMES[-1]]
                elif kind == 'limit_type':
                    f['limits']['apps'] = 2.0
                else:
                    f['limits']['target_calls'] = 5
                self.f.frozen[1] = f
                self.f.save(1)
                with self.assertRaises(ValueError):
                    supervisor.check_frozen(1)

    def test_actual_file_changes_fail_before_any_process_or_desktop_call(self):
        p = self.f.root / self.f.NAMES[0]
        p.write_text('changed after freeze', encoding='utf-8')
        with patch.object(supervisor.subprocess, 'Popen') as popen, \
                patch.object(supervisor.owned, 'check_input_desktop') as desktop:
            with self.assertRaises(ValueError):
                supervisor.supervise(1)
        popen.assert_not_called()
        desktop.assert_not_called()

    def test_same_configuration_constructor_retry_requires_closed_unused_state(self):
        supervisor.check_frozen(2)
        initial = copy.deepcopy(self.f.prior)
        for change in ({'all_owned_processes_exited': False}, {'capability_observed': True},
                       {'app_ready_event': {'pid': 10}}, {'probe_physics': 1},
                       {'stage_names': ['process_started']}):
            with self.subTest(change=change):
                self.f.prior = dict(initial, **change)
                self.f.save_prior()
                with self.assertRaises(ValueError):
                    supervisor.check_frozen(2)
        self.f.prior = initial
        self.f.save_prior()
        # Both snapshots have valid hashes, but a constructor retry cannot change source bytes.
        source = self.f.root / self.f.NAMES[0]
        source.write_text('locally changed candidate', encoding='utf-8')
        self.f.frozen[2]['direct_input_sha256'][self.f.NAMES[0]] = supervisor.owned.sha(source)
        self.f.save(2)
        with self.assertRaisesRegex(ValueError, 'Constructor retry changed configuration'):
            supervisor.check_frozen(2)

    def test_engineering_retry_requires_explicit_false_and_concrete_review_evidence(self):
        self.f.frozen[2]['retry_reason'] = dict(kind='reviewed_engineering_fix', evidence=['review.json'])
        self.f.save(2)
        for stop in (True, None, 0, 'false'):
            with self.subTest(candidate_stop_required=stop):
                self.f.prior['candidate_stop_required'] = stop
                self.f.save_prior()
                with self.assertRaises(ValueError):
                    supervisor.check_frozen(2)
        self.f.prior['candidate_stop_required'] = False
        self.f.save_prior()
        supervisor.check_frozen(2)
        self.f.frozen[2]['retry_reason']['evidence'] = []
        self.f.save(2)
        with self.assertRaises(ValueError):
            supervisor.check_frozen(2)

    def test_stop_policy_preserves_unknown_and_stops_on_native_or_partial_attempt(self):
        clean = dict(status='FAILED', classification='ENGINEERING_ERROR', target_attempts=0,
                     probe_physics=0, native_errors=[], target_consumption_observed=False)
        self.assertIs(supervisor.candidate_stop_required(clean, None, []), False)
        self.assertIs(supervisor.candidate_stop_required(dict(clean, wrapper_attempts=1), None, []), False)
        for entry, error in (({}, None), ({}, 'invalid JSON'), ({'status': 'RUNNING'}, None)):
            with self.subTest(entry=entry, error=error):
                self.assertIsNone(supervisor.candidate_stop_required(entry, error, []))
        for field, value in (('target_attempts', 1), ('probe_physics', 1),
                             ('target_consumption_observed', True),
                             ('native_errors', [{'message': 'kinematic target setting not implemented'}])):
            with self.subTest(field=field):
                self.assertIs(supervisor.candidate_stop_required(dict(clean, **{field: value}), None, []), True)
        # A missing/invalid result cannot erase same-run native evidence.
        self.assertIs(supervisor.candidate_stop_required({}, 'missing result',
            [{'line': 'GPU Rigid Body View kinematic target setting not implemented'}]), True)


class EntryBoundaryTests(unittest.TestCase):
    def test_entry_frozen_gui_defaults_and_no_business_or_old_setter_path(self):
        with tempfile.TemporaryDirectory() as directory:
            f = FrozenFixture(directory)
            attempt = f.output / 'attempt_01'
            args = SimpleNamespace(device='cuda:0', headless=False, enable_cameras=True,
                livestream=0, xr=False, output_dir=attempt,
                preflight=attempt/'preflight.json', mobile_startup_diagnostics=True,
                kit_args='--/app/userConfigPath=' + str(attempt/'private_config/user.config.json')
                    + ' ' + ' '.join(f.base['startup_recovery']['kit_tokens']))
            with patch.object(entry, 'ROOT', f.root), patch.object(entry, 'OUTPUT', f.output), \
                    patch.dict(entry.os.environ, {'HEADLESS': '0', 'LIVESTREAM': '0',
                                                 'XR': '0', 'ENABLE_CAMERAS': '1'}):
                entry.validate_arguments(args)
                entry.validate_frozen(args)
                for name, value in (('device', 'cpu'), ('headless', True), ('enable_cameras', False)):
                    with self.subTest(argument=name):
                        changed = copy.deepcopy(args)
                        setattr(changed, name, value)
                        with self.assertRaises(ValueError):
                            entry.validate_arguments(changed)
        tree = ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        imports = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        self.assertFalse(imports & {'_cr12_lifecycle_host', '_cr12_runtime_support',
            '_cr12_kinematic_carrier', 'run_cr12_single_view_capture'})
        attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        self.assertFalse(attributes & {'set_kinematic_targets', 'set_transforms',
            'set_velocities', 'write_root_pose_to_sim', '_prepare_cuda_before_app',
            'matmul', 'claim', 'compute_returns', 'backward'})
        functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        setter_calls = [ast.unparse(node.func) for node in ast.walk(functions['target_setter'])
                        if isinstance(node, ast.Call)]
        self.assertEqual(setter_calls.count('op.Set'), 1)
        step_calls = [ast.unparse(node.func) for node in ast.walk(functions['step_once'])
                      if isinstance(node, ast.Call)]
        self.assertEqual(step_calls.count('sim.step'), 1)
        self.assertNotIn('op.Set', step_calls)
        self.assertFalse(any(name.startswith(('torch', 'isaaclab', 'isaacsim', 'omni', 'carb'))
                             for name in sys.modules))

    def test_actual_callback_clock_records_initialization_and_refuses_further_dispatch(self):
        with recorder_fixture() as (directory, recorder):
            clock = entry.PhysicsClock(recorder)
            for _ in range(4):
                clock.callback(probe.DT)
            entry.validate_context_clock(clock.read(), {'step': 4, 'time_s': 4*probe.DT})
            for context in ({'step': 3, 'time_s': 4*probe.DT}, {'step': 4, 'time_s': 5*probe.DT}):
                with self.subTest(context=context), self.assertRaises(RuntimeError):
                    entry.validate_context_clock(clock.read(), context)
            clock.begin_probe()
            for _ in range(12):
                clock.before_step()
                clock.callback(probe.DT)
            self.assertEqual(clock.read()['step'], 16)
            self.assertEqual(recorder.result['initialization_physics'], 4)
            self.assertEqual(recorder.result['probe_physics'], 12)
            with self.assertRaises(RuntimeError):
                clock.before_step()
            saved = json.loads((Path(directory)/'result.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['physics_callbacks'][-1]['callback_count'], 16)
            self.assertEqual(saved['target_attempts'], 0)
            # Independent negative clocks do not call a simulator or replay any rollout.
            for kind in ('initial_overflow', 'wrong_dt'):
                with self.subTest(kind=kind):
                    other = entry.PhysicsClock(recorder)
                    if kind == 'initial_overflow':
                        for _ in range(5):
                            other.callback(probe.DT)
                    else:
                        other.callback(.1)
                    with self.assertRaises(RuntimeError):
                        other.begin_probe()

    def test_native_error_latch_persists_before_preventing_next_dispatch(self):
        with recorder_fixture() as (directory, recorder):
            latch = entry.NativeErrorLatch(recorder, error_level=3)
            latch.callback('plugin', 2, 'native.cpp', 1, 'ordinary information')
            latch.check()
            self.assertEqual(recorder.result['native_errors'], [])
            latch.phase = 'target_set'
            latch.callback('omni.physx.tensors.plugin', 3, 'native.cpp', 2,
                           'GPU Rigid Body View kinematic target setting not implemented')
            dispatches = []
            with self.assertRaises(RuntimeError):
                latch.check()
                dispatches.append('would advance only after check')
            self.assertEqual(dispatches, [])
            saved = json.loads((Path(directory)/'result.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['native_errors'][0]['phase'], 'target_set')
            self.assertIs(supervisor.candidate_stop_required(saved, None, []), True)
            self.assertEqual(saved['probe_physics'], 0)
            self.assertEqual(saved['camera_objects'], 0)
            self.assertEqual(saved['render_products'], 0)


class CleanupTests(unittest.TestCase):
    """Execute real cleanup/STOP-callback AST with CPU-only ports, never Kit.

    The frozen runtime version is a negative fixture. Its render-loop entry is
    bounded by a sentinel exception, not by running or timing out a real loop.
    These tests do not establish native shutdown or alter the actual exit124.
    """
    FROZEN_ENTRY = ROOT / ('logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/'
                          'run_cr12_carrier_target_capability_probe.runtime_attempt_01.py')
    LAB_CONTEXT = ROOT / 'source/isaaclab/isaaclab/sim/simulation_context.py'

    @classmethod
    def source_callback(cls, timeline):
        tree = ast.parse(cls.LAB_CONTEXT.read_text(encoding='utf-8'))
        context = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                       and node.name == 'SimulationContext')
        callback = copy.deepcopy(next(node for node in context.body
            if isinstance(node, ast.FunctionDef) and node.name == '_app_control_on_stop_handle_fn'))
        module = ast.Module(body=[ast.ImportFrom(module='__future__',
            names=[ast.alias(name='annotations')], level=0), callback], type_ignores=[])
        namespace = {'omni': SimpleNamespace(timeline=SimpleNamespace(
            get_timeline_interface=lambda: timeline))}
        exec(compile(ast.fix_missing_locations(module), str(cls.LAB_CONTEXT), 'exec'), namespace)
        return namespace[callback.name]

    @staticmethod
    def cleanup_ast(path):
        tree = ast.parse(Path(path).read_text(encoding='utf-8'))
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
        outer = next(node for node in main.body if isinstance(node, ast.Try) and node.finalbody)
        return ast.fix_missing_locations(ast.Module(body=copy.deepcopy(outer.finalbody), type_ignores=[]))

    def execute_cleanup(self, path, *, stop_error=False):
        timeline = SimpleNamespace(is_playing=lambda: False)
        callback = self.source_callback(timeline)

        class RenderLoopSentinel(RuntimeError):
            pass

        class FakeSimulation:
            _disable_app_control_on_stop_handle = False
            stop_calls = 0
            render_calls = 0

            def render(self):
                self.render_calls += 1
                raise RenderLoopSentinel('CPU sentinel: original STOP callback entered its render loop')

            def stop(self):
                self.stop_calls += 1
                if stop_error:
                    if self._disable_app_control_on_stop_handle is not True:
                        raise AssertionError('STOP flag was not set before dispatch')
                    raise RuntimeError('CPU-injected stop failure')
                callback(self, None)

        sim = FakeSimulation()
        app_calls, observer_calls = [], []
        snapshot = dict(step=3, time_s=3*probe.DT, callback_count=3, last_callback_dt_s=probe.DT)
        clock = SimpleNamespace(read=lambda: copy.deepcopy(snapshot))
        primary = dict(category='POST_STEP_TARGET_MISMATCH', stage='target_post',
                       message='Independent post-physics pose did not match target')
        with recorder_fixture() as (directory, recorder):
            recorder.result.update(status='FAILED', classification='STOPPED',
                probe=dict(failure=copy.deepcopy(primary)), failures=[copy.deepcopy(primary)])
            namespace = dict(resources=dict(sim=sim, clock=clock), recorder=recorder,
                app=SimpleNamespace(close=lambda: app_calls.append('close')),
                observer=lambda *values: observer_calls.append(values), exit_code=1)
            exec(compile(self.cleanup_ast(path), str(path), 'exec'), namespace)
            saved = json.loads((Path(directory)/'result.json').read_text(encoding='utf-8'))
        return sim, saved, primary, snapshot, app_calls, observer_calls

    def test_frozen_render_loop_negative_and_current_nonrendering_stop(self):
        self.assertEqual(supervisor.owned.sha(self.FROZEN_ENTRY),
                         '7ad173d99f271f0f3ec16abc595cefca433a6e685ffaa581473c639699d1ce18')
        for path, expected_render in ((self.FROZEN_ENTRY, 1), (Path(entry.__file__), 0)):
            with self.subTest(source='frozen_negative' if expected_render else 'corrected_cleanup'):
                sim, saved, primary, clock, app_calls, _ = self.execute_cleanup(path)
                self.assertEqual(sim.stop_calls, 1)
                self.assertEqual(sim.render_calls, expected_render)
                self.assertEqual(app_calls, ['close'])
                self.assertEqual(saved['probe']['failure'], primary)
                self.assertEqual(saved['failures'], [primary])
                self.assertEqual(saved['clock_before_stop'], clock)
                self.assertEqual(saved['clock_after_close'], clock)
                self.assertTrue(saved['cleanup_physics_unchanged'])
                if expected_render:
                    self.assertNotIn('simulation_stopped', saved)
                    self.assertEqual(saved['secondary_failures'][0]['phase'], 'simulation_stop')
                    self.assertEqual(saved['secondary_failures'][0]['type'], 'RenderLoopSentinel')
                else:
                    self.assertTrue(saved['simulation_stopped'])
                    self.assertTrue(saved['app_close_returned'])
                    self.assertEqual(saved['secondary_failures'], [])
                self.assertEqual(saved['entry_exit_code'], 1)  # The original probe failure remains.

    def test_stop_exception_preserves_primary_and_continues_close_without_physics(self):
        sim, saved, primary, clock, app_calls, observers = self.execute_cleanup(entry.__file__, stop_error=True)
        self.assertEqual((sim.stop_calls, sim.render_calls), (1, 0))
        self.assertEqual(app_calls, ['close'])
        self.assertEqual(saved['probe']['failure'], primary)
        self.assertEqual(saved['failures'], [primary])
        self.assertEqual(saved['secondary_failures'], [dict(phase='simulation_stop',
            type='RuntimeError', message='CPU-injected stop failure')])
        self.assertEqual(saved['clock_before_stop'], clock)
        self.assertEqual(saved['clock_after_close'], clock)
        self.assertTrue(saved['cleanup_physics_unchanged'])
        self.assertTrue(saved['app_close_returned'])
        self.assertEqual(saved['entry_exit_code'], 1)
        self.assertEqual([item[0] for item in observers], ['app_close_begin', 'exit'])


if __name__ == '__main__':
    unittest.main(verbosity=2)

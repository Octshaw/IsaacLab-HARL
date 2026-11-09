"""Stdlib-only startup diagnostics checks; real main AST, fake runtime imports.

No real AppLauncher, Kit, CUDA, window or renderer is imported or constructed.
The isolated main keeps production control flow and replaces native boundaries.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_mobile_startup_diagnostics as diagnostics

SHARED = ROOT/'scripts/environments/run_cr12_single_view_capture.py'


class BrokenStderr:
    def write(self, value):
        raise OSError('synthetic stderr write failure')
    def flush(self):
        raise OSError('synthetic stderr flush failure')


class FakeSettings:
    def __init__(self):
        self.values = {'/app/window/width': 1440, '/app/window/maximized': False}
        self.callbacks = {}
        self.removed = []
    def get(self, key):
        if key == '/log/file':
            raise LookupError('synthetic setting unavailable')
        return self.values.get(key)
    def subscribe_to_node_change_events(self, key, callback):
        handle = len(self.callbacks)+1
        self.callbacks[handle] = (key, callback)
        return handle
    def unsubscribe_to_change_events(self, handle):
        self.removed.append(handle)


class MainHarness:
    """Compile only production main/cleanup/phase functions; every import fake."""
    def __init__(self, directory, *, constructor_error=None, constructor_check=None):
        self.directory = Path(directory)
        self.order, self.imports, self.recorders = [], [], []
        self.private_path = self.directory/'private.json'
        self.private_path.write_text(json.dumps({'persistent': {'app': {'window':
            {'width': 1440, 'height': 900, 'maximized': False}}}}), encoding='utf-8')
        self.args = argparse.Namespace(output_dir=self.directory/'output',
            usd_path=self.directory/'asset/usd/cr12.usd', private_user_config=str(self.private_path),
            manual_check=False, external_forces_source='explicit_cli', device='cuda:0',
            gui_startup_diagnostics=False, kit_args='--/app/vulkan=false', enable_cameras=True)
        harness = self
        class FakeRecorder:
            def __init__(self):
                self.phase, self.path = 'arguments', None
                self.primary = None
                self.events = []
                self.result = dict(work_completed=False, completed_physics_steps=0,
                                   failures=[], secondary_failures=[])
                harness.recorders.append(self)
            def emit(self, event, **details):
                self.events.append(event)
            def save(self):
                if self.path is not None:
                    self.path.write_text(json.dumps(self.result), encoding='utf-8')
            def fail(self, exc):
                self.primary = exc
                self.result['failures'].append({'type': type(exc).__name__, 'message': str(exc)})
                self.save()
            def secondary(self, exc, phase):
                self.result['secondary_failures'].append({'phase': phase, 'error': str(exc)})
        class FakeLauncher:
            def __init__(self, args):
                harness.order.append('constructor')
                if constructor_check is not None:
                    constructor_check()
                if constructor_error is not None:
                    raise constructor_error
                self.app = SimpleNamespace(close=lambda: harness.order.append('close'))
                self._headless, self._enable_cameras = False, True
                self._livestream, self._xr = 0, False
                self._sim_experience_file = 'synthetic-camera-experience'
                self._sim_app_config = {'headless': False}
        self.launcher_type = FakeLauncher
        def windows(args, argv):
            harness.order.append('windows_prepare')
            return {'requested_backend': 'D3D12'}
        def cuda(device):
            harness.order.append('cuda_prepare')
            assert device == 'cuda:0'
            return {'performed': False, 'synthetic_cpu_boundary': True}
        settings = SimpleNamespace(get=lambda key: {'/app/vulkan': False,
            '/app/userConfigPath': str(self.private_path), '/log/file': 'fake.log'}.get(key))
        kit_app = SimpleNamespace(get_app=lambda: SimpleNamespace(get_update_event_stream=lambda:
            SimpleNamespace(create_subscription_to_pop=lambda *a, **k: object())))
        self.modules = {
            'isaaclab.app': SimpleNamespace(AppLauncher=FakeLauncher),
            '_cr12_camera_mount': SimpleNamespace(resolve_virtual_mount=lambda path:
                SimpleNamespace(record=lambda: {'synthetic_mount': True})),
            '_cr12_collision_refinement': SimpleNamespace(load_accepted_inputs=lambda path: {'synthetic': True}),
            '_cr12_hold_diagnostics': SimpleNamespace(select_pd_profile=lambda name: {'name': name}),
            '_windows_runtime_startup': SimpleNamespace(prepare_windows_runtime_args=windows),
            'view_scan_assignment': SimpleNamespace(_prepare_cuda_before_app=cuda),
            'carb': SimpleNamespace(settings=SimpleNamespace(get_settings=lambda: settings)),
            'omni.kit.app': SimpleNamespace(kit=SimpleNamespace(app=kit_app)),
        }
        def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
            harness.imports.append(name)
            if name not in harness.modules:
                raise AssertionError('Unapproved runtime import in isolated main: '+name)
            return harness.modules[name]
        def parse(launcher, **kwargs):
            self.order.append('parse')
            assert launcher is FakeLauncher
            return self.args
        def dispatch(*args):
            self.order.append('default_business')
        self.default_dispatch = mock.Mock(side_effect=dispatch)
        self.validator = mock.Mock(side_effect=lambda args: self.order.append('validate'))
        tree = ast.parse(SHARED.read_text(encoding='utf-8'), filename=str(SHARED))
        selected = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name in ('main', 'phase_saved', 'cleanup_failure')]
        self.namespace = {'__builtins__': dict(vars(builtins), __import__=fake_import),
            '__file__': str(SHARED), 'Recorder': FakeRecorder, 'DriveCheckError': RuntimeError,
            'parse_args': parse, 'protected_inputs': lambda path: {'synthetic_input': 'hash'},
            'run_capture': self.default_dispatch, 'count_app_update': lambda *args: None,
            'os': os, 'sys': sys, 'Path': Path, 'time': __import__('time')}
        exec(compile(ast.Module(body=selected, type_ignores=[]), str(SHARED), 'exec'), self.namespace)

    def run(self, **options):
        return self.namespace['main'](pre_app_validator=self.validator, **options)


class StartupDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def observer(self):
        observer = diagnostics.StartupDiagnostics(self.directory/'diagnostics.jsonl')
        self.addCleanup(lambda: observer.stream.close() if not observer.stream.closed else None)
        return observer

    @staticmethod
    def rows(observer):
        return [json.loads(line) for line in observer.path.read_text(encoding='utf-8').splitlines()]

    def test_typed_copy_keeps_exact_types_and_detaches_nested_input(self):
        original = {'flag': False, 'count': 1, 'ratio': 1., 'path': self.directory,
                    'nested': [True, {'width': 1440}], 'unknown': object()}
        copied = diagnostics.typed(original)
        original['flag'] = 1
        original['nested'][1]['width'] = 0
        values = copied['value']
        self.assertEqual(values['flag'], {'type': 'bool', 'value': False})
        self.assertEqual(values['count'], {'type': 'int', 'value': 1})
        self.assertEqual(values['ratio'], {'type': 'float', 'value': 1.})
        self.assertEqual(values['path']['value'], str(self.directory))
        self.assertEqual(values['nested']['value'][1]['value']['width']['value'], 1440)
        self.assertEqual(values['unknown'], {'type': 'object', 'value': 'UNKNOWN'})

    def test_missing_settings_module_never_imports_it_and_reports_unknown(self):
        observer = self.observer()
        with mock.patch.dict(sys.modules, {'carb.settings': None}), \
                mock.patch('builtins.__import__', side_effect=AssertionError('No imports permitted')):
            observer.observe_settings('before_constructor', subscribe=True)
        row = self.rows(observer)[0]
        self.assertEqual(row['event'], 'settings_unavailable')
        self.assertEqual(row['status'], 'UNKNOWN')
        self.assertEqual(observer.subscriptions, [])

    def test_settings_getter_failure_and_absent_values_are_unknown(self):
        observer = self.observer()
        with mock.patch.dict(sys.modules, {'carb.settings': SimpleNamespace(
                get_settings=mock.Mock(side_effect=RuntimeError('native interface unavailable')))}):
            observer('app_launcher_import_after')
        self.assertEqual(self.rows(observer)[-1]['status'], 'UNKNOWN')
        observer.settings = FakeSettings()
        self.assertEqual(observer.read_setting('/missing')['status'], 'UNKNOWN')
        self.assertEqual(observer.read_setting('/log/file')['status'], 'UNKNOWN')
        self.assertEqual(observer.read_setting('/app/window/maximized'),
                         {'status': 'OBSERVED', 'type': 'bool', 'value': False})

    def test_registered_callbacks_observe_current_values_and_unsubscribe_once(self):
        observer = self.observer()
        settings = FakeSettings()
        with mock.patch.dict(sys.modules, {'carb.settings': SimpleNamespace(get_settings=lambda: settings)}):
            observer('app_launcher_import_after')
            observer.observe_settings('constructor_begin', subscribe=True)
            self.assertEqual(len(settings.callbacks), len(diagnostics.KEYS))
            settings.values['/app/window/width'] = 120
            callback = next(cb for key, cb in settings.callbacks.values() if key == '/app/window/width')
            callback(object(), 'CHANGED')
            row = self.rows(observer)[-1]
            self.assertEqual(row['observed_value'], {'status': 'OBSERVED', 'type': 'int', 'value': 120})
            self.assertEqual(row['native_window_consumed_value'], 'UNKNOWN')
            observer('app_close_begin')
            observer('exit')
        self.assertEqual(len(settings.removed), len(diagnostics.KEYS))
        self.assertEqual(len(set(settings.removed)), len(settings.removed))
        self.assertTrue(observer.closed)

    def test_partial_subscription_failure_preserves_owned_handles_for_cleanup(self):
        observer = self.observer()
        settings = FakeSettings()
        original = settings.subscribe_to_node_change_events
        def subscribe(key, callback):
            if key == '/app/window/height':
                raise RuntimeError('synthetic single subscription failure')
            return original(key, callback)
        settings.subscribe_to_node_change_events = subscribe
        observer.settings = settings
        observer.observe_settings('before', subscribe=True)
        observer.unsubscribe()
        self.assertEqual(len(settings.removed), len(diagnostics.KEYS)-1)
        failures = [row for row in self.rows(observer) if row['event'] == 'observation_unavailable']
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]['status'], 'UNKNOWN')

    def test_constructor_exception_keeps_flushed_milestones_and_private_hash(self):
        observer = self.observer()
        primary = RuntimeError('original constructor failure')
        def before_failure():
            # Read from another descriptor while helper is still open, before
            # main handles the error or calls its finally/exit observer.
            rows = self.rows(observer)
            self.assertIn('constructor_begin', [r.get('stage') for r in rows])
            self.assertFalse(observer.stream.closed)
            self.assertNotIn('diagnostic_end', [r['event'] for r in rows])
        harness = MainHarness(self.directory, constructor_error=primary, constructor_check=before_failure)
        with mock.patch.dict(sys.modules, {'carb.settings': None}), \
                mock.patch.object(diagnostics.os, 'fsync', wraps=os.fsync) as synchronized:
            with self.assertRaises(RuntimeError) as raised:
                harness.run(startup_observer=observer)
        self.assertIs(raised.exception, primary)
        self.assertIs(harness.recorders[0].primary, primary)
        rows = self.rows(observer)
        self.assertEqual(synchronized.call_count, len(rows))
        private = next(row for row in rows if row['event'] == 'private_file_snapshot')
        self.assertEqual(private['sha256'], hashlib.sha256(harness.private_path.read_bytes()).hexdigest())
        parsed = next(row for row in rows if row.get('stage') == 'args_parsed')
        self.assertEqual(parsed['parameter_container_type'], 'Namespace')
        self.assertEqual(parsed['parameters']['enable_cameras'], {'type': 'bool', 'value': True})
        self.assertNotIn('constructor_return', [r.get('stage') for r in rows])
        self.assertEqual(rows[-1]['event'], 'diagnostic_end')
        self.assertEqual([r['sequence'] for r in rows], list(range(len(rows))))

    def test_default_main_has_no_observer_hooks_and_preserves_original_dispatch(self):
        harness = MainHarness(self.directory)
        self.assertEqual(harness.run(), 0)
        self.assertEqual(harness.order, ['parse', 'validate', 'windows_prepare',
            'cuda_prepare', 'constructor', 'default_business', 'close'])
        harness.default_dispatch.assert_called_once()
        self.assertNotIn('_cr12_mobile_startup_diagnostics', harness.imports)
        self.assertTrue(harness.recorders[0].result['work_completed'])

    def test_opt_in_event_order_and_supplied_original_business_dispatch(self):
        harness = MainHarness(self.directory)
        stages = []
        observer = lambda stage, details: stages.append(stage)
        business = mock.Mock(side_effect=lambda *args: harness.order.append('supplied_business'))
        self.assertEqual(harness.run(startup_observer=observer, capture_runner=business), 0)
        self.assertEqual(stages, ['app_launcher_import_before', 'app_launcher_import_after',
            'args_parsed', 'pre_app_validation_complete', 'windows_preparation_begin',
            'windows_preparation_return', 'cuda_preparation_begin', 'cuda_preparation_return',
            'constructor_begin', 'constructor_return', 'app_ready', 'original_business_dispatch',
            'app_close_begin', 'app_close_returned', 'exit'])
        business.assert_called_once()
        harness.default_dispatch.assert_not_called()
        self.assertLess(harness.order.index('cuda_prepare'), harness.order.index('constructor'))
        self.assertLess(harness.order.index('constructor'), harness.order.index('supplied_business'))

    def test_observer_and_stderr_failures_cannot_replace_constructor_primary(self):
        primary = RuntimeError('preserve this constructor object')
        harness = MainHarness(self.directory, constructor_error=primary)
        def observer(stage, details):
            if stage in ('primary_exception', 'exit'):
                raise OSError('synthetic auxiliary callback failure')
        with mock.patch.object(sys, 'stderr', BrokenStderr()):
            with self.assertRaises(RuntimeError) as raised:
                harness.run(startup_observer=observer)
        self.assertIs(raised.exception, primary)
        self.assertIs(harness.recorders[0].primary, primary)

    def test_helper_emit_and_stderr_failure_remain_auxiliary(self):
        observer = self.observer()
        with mock.patch.object(observer, 'emit', side_effect=OSError('synthetic JSONL failure')), \
                mock.patch.object(sys, 'stderr', BrokenStderr()):
            observer('constructor_begin')
        self.assertEqual(observer.errors[0]['phase'], 'constructor_begin')

    def test_bootstrap_is_opt_in_and_rejects_unowned_outputs(self):
        with mock.patch.object(diagnostics, 'StartupDiagnostics', side_effect=AssertionError('unexpected file open')):
            self.assertIsNone(diagnostics.bootstrap(['entry.py', '--help']))
            cases = (['entry.py', '--mobile-startup-diagnostics'],
                ['entry.py', '--mobile-startup-diagnostics', '--output-dir', str(self.directory)],
                ['entry.py', '--mobile-startup-diagnostics', '--output-dir', str(self.directory),
                 '--output-dir', str(self.directory)])
            for argv in cases:
                with self.subTest(argv=argv), self.assertRaises(ValueError):
                    diagnostics.bootstrap(argv)

    def test_helper_imports_are_stdlib_and_mobile_bootstrap_is_script_only(self):
        tree = ast.parse(Path(diagnostics.__file__).read_text(encoding='utf-8'))
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.append(node.module.split('.')[0])
        self.assertTrue(set(imported) <= {'__future__', 'datetime', 'hashlib', 'json', 'os',
                                        'pathlib', 'sys', 'threading', 'time'})
        mobile = ast.parse((ROOT/'scripts/environments/run_cr12_mobile_base_scan.py').read_text())
        calls = [node for node in mobile.body if isinstance(node, ast.If)
                 and isinstance(node.test, ast.Compare) and ast.unparse(node.test) == "__name__ == '__main__'"]
        self.assertEqual(len(calls), 2)
        self.assertIn('bootstrap(sys.argv)', ast.unparse(calls[0]))
        self.assertNotIn('bootstrap(', ast.unparse(calls[-1]))


if __name__ == '__main__':
    unittest.main()

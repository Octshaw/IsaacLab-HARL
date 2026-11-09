"""CPU tests of the GC-only entry ports; no Kit, App, CUDA or real physics."""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import run_cr12_carrier_gc_target_capability_probe as entry
import _cr12_carrier_gc_probe as protocol


def valid_configuration():
    return dict(scene=dict(gpu_dynamics=True, broadphase='GPU', solver='TGS',
                          external_forces_every_iteration=True),
        public=dict(gpu_dynamics=True, broadphase='GPU', solver='TGS', physics_device='cpu',
                    physics_dt_s=protocol.NATIVE_DT, context_use_gpu_sim=False, context_use_gpu_pipeline=False),
        channel=dict(suppress_readback=False, cuda_device=0, fabric_enabled=True,
                     output_velocities_local_space=False, backend_ordinal=-1,
                     simulation_backend_type='fixture.CpuSimulationView',
                     simulation_frontend_type='omni.physics.tensors.impl.frontend_torch.FrontendTorch'))


class GCEntryTests(unittest.TestCase):
    def recorder(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        recorder = entry.Recorder(temporary.name)
        self.addCleanup(recorder.trace.close)
        return recorder

    def test_public_configuration_order_precedes_any_physics_view_or_play(self):
        calls = []
        pc = SimpleNamespace(set_broadphase_type=lambda v: calls.append(('broadphase', v)),
            enable_gpu_dynamics=lambda v: calls.append(('dynamics', v)),
            enable_fabric=lambda v: calls.append(('fabric', v)))
        settings = SimpleNamespace(set_int=lambda k, v: calls.append((k, v)),
                                   set_bool=lambda k, v: calls.append((k, v)))
        clock = SimpleNamespace(read=lambda: {'step': 0})
        entry.apply_gc_configuration(pc, settings, clock=clock,
                                     view_supplier=lambda: None, playing_supplier=lambda: False)
        self.assertEqual(calls, [('broadphase', 'GPU'), ('dynamics', True), ('fabric', True),
                                ('/physics/cudaDevice', 0), ('/physics/suppressReadback', False)])
        for step, view, playing in ((1, None, False), (0, object(), False), (0, None, True)):
            with self.subTest(step=step, view_present=view is not None, playing=playing):
                calls.clear()
                with self.assertRaises(entry.ConfigurationMismatch):
                    entry.apply_gc_configuration(pc, settings,
                        clock=SimpleNamespace(read=lambda: {'step': step}),
                        view_supplier=lambda: view, playing_supplier=lambda: playing)
                self.assertEqual(calls, [])

    def test_gc_admission_distinguishes_dynamics_from_channel_and_rejects_reset_drift(self):
        value = valid_configuration()
        self.assertTrue(all(entry.validate_gc_configuration(value, require_view=True).values()))
        # The installed context's two GPU flags are both False for the CPU data channel.
        self.assertFalse(value['public']['context_use_gpu_sim'])
        for group, key, invalid in (('scene', 'gpu_dynamics', False), ('public', 'gpu_dynamics', False),
            ('scene', 'broadphase', 'MBP'), ('scene', 'solver', 'PGS'),
            ('channel', 'backend_ordinal', 0), ('channel', 'backend_ordinal', True),
            ('channel', 'suppress_readback', True), ('channel', 'cuda_device', 1),
            ('channel', 'fabric_enabled', False), ('channel', 'output_velocities_local_space', True),
            ('channel', 'simulation_frontend_type', 'fixture.FrontendNumpy')):
            with self.subTest(group=group, key=key, invalid=invalid):
                changed = copy.deepcopy(value)
                changed[group][key] = invalid
                with self.assertRaises(entry.ConfigurationMismatch):
                    entry.validate_gc_configuration(changed, require_view=True)
        before_view = copy.deepcopy(value)
        before_view['channel']['backend_ordinal'] = None
        self.assertTrue(all(entry.validate_gc_configuration(before_view, require_view=False).values()))

    def test_actual_cpu_target_and_index_snapshot_are_detached_and_described(self):
        import torch
        self.assertFalse(torch.cuda.is_initialized())
        buffers = entry.make_target_buffers(protocol.target_pose(0), torch)
        packet = entry.serialize_target_buffers(buffers)
        original = copy.deepcopy(packet)
        buffers[0][0, 0] = 99
        buffers[1][0] = 2
        self.assertEqual(packet, original)
        self.assertEqual(packet['metadata']['target'], dict(dtype='torch.float32', device='cpu',
                         shape=[1, 7], contiguous=True))
        self.assertEqual(packet['indices'], [0])
        self.assertEqual(packet['metadata']['indices']['dtype'], 'torch.int32')
        self.assertEqual(packet['metadata']['indices']['logical_dtype'], 'uint32')
        self.assertEqual(packet['metadata']['indices']['descriptor_dtype'], 'int32')
        self.assertFalse(torch.cuda.is_initialized())

    def test_original_cuda_descriptor_rejected_before_copy_or_second_getter(self):
        class ForbiddenCuda:
            dtype, device, shape = 'torch.float32', 'cuda:0', (1, 7)
            def is_contiguous(self): return True
            def detach(self): raise AssertionError('No CUDA copy is allowed to fake a CPU getter')
            def cpu(self): raise AssertionError('No CUDA-to-CPU fallback is allowed')
        recorder = self.recorder()
        clock = entry.PhysicsClock(recorder)
        native = SimpleNamespace(get_transforms=lambda: ForbiddenCuda(),
            get_velocities=lambda: self.fail('Second getter must not run after rejected original descriptor'))
        with self.assertRaises(entry.ConfigurationMismatch):
            entry.read_native_actual(native, SimpleNamespace(device_ordinal=-1), clock,
                recorder, SimpleNamespace(check=lambda: None))
        partial = recorder.result['last_native_read_attempt']
        self.assertFalse(partial['complete'])
        self.assertEqual(partial['pose_original_descriptor']['device'], 'cuda:0')
        self.assertNotIn('pose', partial)
        self.assertNotIn('last_complete_native_actual', recorder.result)

    def test_real_entry_ports_connect_to_new_protocol_five_cpu_fake_steps(self):
        import torch
        recorder = self.recorder()
        clock = entry.PhysicsClock(recorder)
        for _ in range(2): clock.callback(protocol.NATIVE_DT)
        clock.begin_probe()
        state = dict(actual=torch.tensor([[0., 0., .053, 0., 0., 0., 1.]], dtype=torch.float32), target=None,
                     target_calls=0, steps=0)
        native = SimpleNamespace(get_transforms=lambda: state['actual'],
                                  get_velocities=lambda: torch.zeros((1, 6), dtype=torch.float32))
        view = SimpleNamespace(device_ordinal=-1)
        def setter(buffers):
            state['target'] = buffers[0].clone()
            state['target_calls'] += 1
            return None  # Actual installed wrapper's normal return semantics.
        def step():
            clock.before_step()
            state['actual'] = state['target'].clone()
            state['steps'] += 1
            clock.callback(protocol.NATIVE_DT)
        probe = protocol.CarrierGCProbe(actual_reader=lambda: entry.read_native_actual(native,
            view, clock, recorder, SimpleNamespace(check=lambda: None)),
            target_setter=setter, step_once=step, clock_reader=clock.read, evidence_sink=recorder.row,
            target_factory=lambda p: entry.make_target_buffers(p, torch),
            target_serializer=entry.serialize_target_buffers)
        result = probe.run()
        self.assertEqual(result['status'], protocol.PASS)
        self.assertEqual((state['target_calls'], state['steps']), (3, 5))
        self.assertEqual(result['target_call_returns'], 3)
        self.assertEqual(result['no_submission_hold_observations'], 2)
        self.assertEqual(result['velocity_phase_status'], 'VELOCITY_PHASE_NOT_ESTABLISHED')
        self.assertEqual(clock.read()['step'], 7)
        self.assertFalse(torch.cuda.is_initialized())

    def test_strict_native_clock_caps_and_closing_are_separate(self):
        recorder = self.recorder()
        clock = entry.PhysicsClock(recorder)
        for _ in range(4): clock.callback(protocol.NATIVE_DT)
        clock.begin_probe()
        for _ in range(5):
            clock.before_step()
            clock.callback(protocol.NATIVE_DT)
        with self.assertRaises(RuntimeError): clock.before_step()
        with self.assertRaises(RuntimeError): clock.begin_probe()
        clock.begin_closing()
        clock.callback(protocol.NATIVE_DT)  # Explicit negative injection, not real physics.
        self.assertEqual(recorder.result['probe_physics'], 5)
        self.assertEqual(recorder.result['closing_physics'], 1)
        self.assertEqual(recorder.result['total_physics'], 10)
        with self.assertRaises(RuntimeError): clock.check()
        bad = entry.PhysicsClock(recorder)
        bad.callback(protocol.DT)
        with self.assertRaisesRegex(RuntimeError, 'native dt'): bad.begin_probe()
        with self.subTest(phase='closing_after_initialization_failure'):
            partial = entry.PhysicsClock(recorder)
            partial.callback(protocol.NATIVE_DT)
            partial.begin_closing()
            partial.callback(protocol.NATIVE_DT)
            self.assertEqual((recorder.result['initialization_physics'], recorder.result['probe_physics'],
                              recorder.result['closing_physics'], recorder.result['total_physics']), (1, 0, 1, 2))
            with self.assertRaisesRegex(RuntimeError, 'closing'): partial.check()

    def test_real_closing_path_flushes_before_stop_preserves_primary_and_flags_extra_ticks(self):
        for mode in ('normal', 'stop_error', 'closing_physics'):
            with self.subTest(mode=mode):
                recorder = self.recorder()
                clock = entry.PhysicsClock(recorder)
                clock.callback(protocol.NATIVE_DT)
                clock.begin_probe()
                clock.callback(protocol.NATIVE_DT)
                primary = {'category': 'POST_STEP_TARGET_MISMATCH'}
                recorder.result.update(status='FAILED', classification='STOPPED', failures=[primary])
                calls = []
                class FakeSim:
                    _disable_app_control_on_stop_handle = False
                    def stop(inner):
                        self.assertTrue(inner._disable_app_control_on_stop_handle)
                        saved = json.loads(recorder.path.read_text(encoding='utf-8'))
                        self.assertEqual(saved['closing_begin']['last_clock']['step'], 2)
                        calls.append('stop')
                        if mode == 'stop_error': raise RuntimeError('CPU injected STOP failure')
                        if mode == 'closing_physics': clock.callback(protocol.NATIVE_DT)
                result = entry.close_resources(recorder, {'sim': FakeSim(), 'clock': clock},
                    SimpleNamespace(close=lambda: calls.append('close')),
                    lambda stage, *args: calls.append(stage), 1)
                self.assertEqual(result, 1)
                self.assertEqual(recorder.result['failures'], [primary])
                self.assertEqual(calls, ['closing_begin', 'stop', 'app_close_begin', 'close'])
                self.assertEqual(recorder.result['closing_physics'], int(mode == 'closing_physics'))
                self.assertEqual(recorder.result['cleanup_physics_unchanged'], mode != 'closing_physics')
                self.assertTrue(recorder.result['app_close_returned'])

    def test_cli_cpu_and_actual_launcher_source_keep_render_gpu_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root/'attempt_01'
            private = output/'private_config/user.config.json'
            private.parent.mkdir(parents=True)
            private.write_text(json.dumps({'persistent': {'app': {'window': {
                'width': 1440, 'height': 900, 'maximized': False}}}}), encoding='utf-8')
            (output/'preflight.json').write_text('{}', encoding='utf-8')
            args = SimpleNamespace(device='cpu', headless=False, enable_cameras=True, livestream=0,
                xr=False, distributed=False, output_dir=output, preflight=output/'preflight.json',
                kit_args='--/app/userConfigPath='+str(private), mobile_startup_diagnostics=True)
            with patch.object(entry, 'OUTPUT', root), patch.dict(entry.os.environ,
                    {'HEADLESS': '0', 'LIVESTREAM': '0', 'XR': '0', 'ENABLE_CAMERAS': '1'}):
                entry.validate_arguments(args)
                args.device = 'cuda:0'
                with self.assertRaises(ValueError): entry.validate_arguments(args)
        path = ROOT/'source/isaaclab/isaaclab/app/app_launcher.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'AppLauncher')
        method = copy.deepcopy(next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                                   and n.name == '_resolve_device_settings'))
        namespace = {'os': entry.os, 'sys': sys, 'AppLauncher': SimpleNamespace(_APPLAUNCHER_CFG_INFO={'device': ([], 'cuda:0')})}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])), str(path), 'exec'), namespace)
        launcher = SimpleNamespace(_xr=False)
        arguments = {'device': 'cpu'}
        namespace['_resolve_device_settings'](launcher, arguments)
        self.assertEqual((launcher.device_id, arguments['active_gpu'], arguments['physics_gpu']), (0, 0, 0))
        tree = ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        calls = [ast.unparse(n.func) for n in ast.walk(functions['run_probe']) if isinstance(n, ast.Call)]
        self.assertEqual(calls.count('sim.reset'), 1)
        self.assertEqual(calls.count('sim.step'), 1)
        self.assertNotIn('recording.run_probe', calls)
        self.assertNotIn('SimulationManager.set_physics_sim_device', calls)
        self.assertFalse(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                             and n.func.attr == 'cpu' for n in ast.walk(tree)))


if __name__ == '__main__':
    unittest.main(verbosity=2)

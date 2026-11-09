"""CPU-only viewport recorder contracts; no Kit, renderer or GPU imports."""
from __future__ import annotations

import ast
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('cr12_visual_recording_cpu', ROOT/'scripts/environments/_cr12_visual_recording.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
FFMPEG = Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe')
SIZE = MODULE.WIDTH * MODULE.HEIGHT * 4


def context(step):
    return dict(global_step=step, physics_step=step+2, simulation_time=(step+2)/120,
                render_index=step//2, setup=step < 20, robot_phases=['SETUP_HOLD']*2,
                claim_count=0, delivery_count=0)


def rgba(color=(120, 40, 20, 255)):
    return bytes(color) * (MODULE.WIDTH*MODULE.HEIGHT)


def eventually(check):
    deadline = time.monotonic()+3
    while not check():
        if time.monotonic() >= deadline:
            raise AssertionError('CPU worker did not reach expected state')
        time.sleep(.005)


class Viewport:
    camera_path = '/OmniverseKit_Persp'
    resolution = (1280, 720)

    def get_render_product_path(self):
        return '/Render/ViewportProduct'


class Scheduler:
    def __init__(self):
        self.callbacks = []

    def __call__(self, viewport, source, complete, error):
        delegate = object()
        self.callbacks.append((source, complete, error, delegate))
        return delegate

    def deliver(self, index, *, number=None, pixels=None, product='/Render/ViewportProduct'):
        source, complete, error, _ = self.callbacks[index]
        try:
            source(dict(frame_number=index+100 if number is None else number,
                        swh_frame_number=None, resolution=[1280, 720], viewport_handle=1,
                        result_handle=index+200, render_product_path=product))
            complete(rgba() if pixels is None else pixels, SIZE, 1280, 720, 'RGBA8_UNORM')
        except BaseException as exc:
            error(exc)


class Pipe:
    def __init__(self, chunk=SIZE, fail=False):
        self.chunk, self.fail = chunk, fail
        self.payload = bytearray()
        self.closed = False

    def write(self, data):
        if self.fail:
            raise BrokenPipeError('synthetic encoder failure')
        count = min(len(data), self.chunk)
        self.payload.extend(data[:count])
        return count

    def close(self):
        self.closed = True


class Process:
    def __init__(self, chunk=SIZE, code=0, fail=False):
        self.stdin = Pipe(chunk, fail)
        self.code, self.killed = code, False

    def wait(self, timeout=None):
        return self.code

    def poll(self):
        return self.code if self.stdin.closed else None

    def kill(self):
        self.killed = True
        self.code = -9


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)/'video'
        self.scheduler = Scheduler()
        self.process = Process()
        self.patcher = mock.patch.object(MODULE.subprocess, 'Popen', return_value=self.process)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        # Only existence is required by the fake process; no shell is involved.
        self.executable = Path(__file__)

    def recorder(self, **kwargs):
        recording = MODULE.VisualRecording(self.output, ffmpeg=self.executable, enabled=True,
            viewport=kwargs.pop('viewport', Viewport()), scheduler=self.scheduler, **kwargs)
        self.addCleanup(recording.finish)
        return recording

    def rows(self):
        return [json.loads(line) for line in (self.output/'viewport_frames.jsonl').read_text().splitlines()]

    def test_disabled_has_no_process_files_or_runtime_import(self):
        recording = MODULE.VisualRecording(self.output)
        recording.before_render({'not': 'a runtime context'})
        self.assertFalse(recording.ready_for_claim())
        self.assertEqual(recording.finish()['status'], 'DISABLED')
        MODULE.subprocess.Popen.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_samples_only_four_ticks_and_ready_after_real_write(self):
        recording = self.recorder()
        recording.before_render(context(2))
        self.assertEqual(len(self.scheduler.callbacks), 0)
        recording.before_render(context(4))
        self.assertFalse(recording.ready_for_claim())
        self.scheduler.deliver(0)
        eventually(recording.ready_for_claim)
        result = recording.finish()
        self.assertTrue(result['complete'])
        self.assertEqual(result['frames_written'], 1)
        self.assertTrue(Path(result['setup_preview_path']).is_file())
        self.assertTrue(Path(result['raw_path']).is_absolute())
        self.assertEqual(result, recording.finish())

    def test_resolution_changes_only_existing_viewport_product(self):
        viewport = Viewport()
        viewport.resolution = (640, 480)
        recording = self.recorder(viewport=viewport)
        self.assertEqual(viewport.resolution, (1280, 720))
        self.assertEqual(recording.summary()['viewport_resolution_before'], [640, 480])
        self.assertEqual(recording.summary()['viewport_render_product_path'], '/Render/ViewportProduct')

    def test_wrong_camera_rejected_before_encoder(self):
        viewport = Viewport()
        viewport.camera_path = '/World/CR12_0/Camera'
        with self.assertRaisesRegex(ValueError, 'spectator'):
            self.recorder(viewport=viewport)
        MODULE.subprocess.Popen.assert_not_called()

    def test_callbacks_reordered_keep_request_time_grid_and_actual_source(self):
        recording = self.recorder()
        recording.before_render(context(4))
        recording.before_render(context(8))
        self.scheduler.deliver(1, pixels=rgba((10, 160, 20, 255)))
        self.scheduler.deliver(0, pixels=rgba((140, 10, 20, 255)))
        result = recording.finish()
        self.assertTrue(result['complete'], result['errors'])
        rows = self.rows()
        self.assertEqual([row['request_index'] for row in rows], [0, 1])
        self.assertEqual([row['completion_order'] for row in rows], [1, 0])
        self.assertEqual([row['source']['frame_number'] for row in rows], [100, 101])
        self.assertEqual([row['pts_seconds'] for row in rows], [0, 1/30])
        self.assertEqual(bytes(self.process.stdin.payload[:4]), bytes((140, 10, 20, 255)))
        self.assertEqual(bytes(self.process.stdin.payload[SIZE:SIZE+4]), bytes((10, 160, 20, 255)))
        self.assertAlmostEqual(result['sampled_duration_s'], 1/30)

    def test_borrowed_copy_is_independent_and_bgra_is_converted(self):
        data = bytearray(rgba((12, 25, 200, 255)))
        copied, stats = MODULE.copy_rgba(data, SIZE, 1280, 720, 'BGRA8_UNORM')
        data[:4] = bytes(4)
        self.assertEqual(copied[:4], bytes((200, 25, 12, 255)))
        self.assertEqual(stats['rgb_max'], 200)
        with self.assertRaisesRegex(ValueError, 'format'):
            MODULE.copy_rgba(data, SIZE, 1280, 720, 'RGBA32_FLOAT')

    def test_native_capsule_is_copied_before_borrowed_memory_changes(self):
        native = MODULE.ctypes.create_string_buffer(rgba())
        make_capsule = MODULE.ctypes.pythonapi.PyCapsule_New
        make_capsule.restype = MODULE.ctypes.py_object
        make_capsule.argtypes = [MODULE.ctypes.c_void_p, MODULE.ctypes.c_char_p, MODULE.ctypes.c_void_p]
        capsule = make_capsule(MODULE.ctypes.addressof(native), None, None)
        copied, _ = MODULE.copy_rgba(capsule, SIZE, 1280, 720, 'RGBA8_UNORM')
        native[0] = bytes((0,))
        self.assertEqual(copied[0], 120)

    def test_final_missing_slot_is_explicit_hold_not_time_compression(self):
        recording = self.recorder()
        recording.before_render(context(4)); self.scheduler.deliver(0)
        eventually(recording.ready_for_claim)
        recording.before_render(context(8))
        result = recording.finish()
        self.assertTrue(result['complete'], result['errors'])
        self.assertEqual(result['encoded_frames'], 2)
        self.assertEqual(result['repeated_hold_frames'], 1)
        self.assertIn('no_synthesized', self.rows()[-1]['gap_policy'].replace(' ', '_'))
        self.assertEqual(self.rows()[-1]['pts_seconds'], 1/30)
        self.assertEqual(self.process.stdin.payload[:SIZE], self.process.stdin.payload[SIZE:])

    def test_duplicate_source_is_disclosed_hold(self):
        recording = self.recorder()
        recording.before_render(context(4)); self.scheduler.deliver(0, number=10)
        eventually(recording.ready_for_claim)
        recording.before_render(context(8)); self.scheduler.deliver(1, number=10)
        result = recording.finish()
        self.assertTrue(result['complete'])
        self.assertEqual(result['missing_frames'], 1)
        self.assertEqual(self.rows()[1]['missing_reason'], 'duplicate_or_regressed_drawable_source')

    def test_black_source_and_wrong_product_latch_failure(self):
        recording = self.recorder()
        recording.before_render(context(4))
        self.scheduler.deliver(0, pixels=rgba((0, 0, 0, 255)))
        self.assertFalse(recording.ready_for_claim())
        self.assertTrue(any('black' in error for error in recording.summary()['errors']))
        recording.before_render(context(8))
        self.assertEqual(len(self.scheduler.callbacks), 1)
        self.assertFalse(recording.finish()['complete'])

    def test_source_product_mismatch_is_not_an_accepted_frame(self):
        recording = self.recorder()
        recording.before_render(context(4))
        self.scheduler.deliver(0, product='/Render/ScanCameraProduct')
        self.assertTrue(any('another render product' in error for error in recording.summary()['errors']))
        self.assertFalse(recording.finish()['complete'])

    def test_missing_requested_time_slot_fails_instead_of_compressing(self):
        recording = self.recorder()
        recording.before_render(context(4)); self.scheduler.deliver(0)
        eventually(recording.ready_for_claim)
        recording.before_render(context(12)); self.scheduler.deliver(1)
        result = recording.finish()
        self.assertFalse(result['complete'])
        self.assertTrue(any('compress' in error for error in result['errors']))

    def test_partial_pipe_writes_are_fully_retried_and_encoder_failure_is_auxiliary(self):
        self.process.stdin.chunk = 65536
        recording = self.recorder()
        recording.before_render(context(4)); self.scheduler.deliver(0)
        result = recording.finish()
        self.assertTrue(result['complete'])
        self.assertEqual(len(self.process.stdin.payload), SIZE)

    def test_complete_13800_tick_grid_accepts_native_represented_dt_without_compression(self):
        native_dt = MODULE.struct.unpack('f', MODULE.struct.pack('f', 1/120))[0]
        for dt in (1/120, native_dt):
            native_time, first_time, previous, count = 2*dt, None, None, 0
            for step in range(1, 13801):
                native_time += dt
                if step % 4:
                    continue
                request = context(step)
                request['simulation_time'] = native_time
                if first_time is None:
                    first_time = native_time
                timing = MODULE.sample_timing(request, first_time, 4, count, previous)
                self.assertEqual(timing['pts_seconds'], count/30)
                previous = native_time
                count += 1
            self.assertEqual(count, 3450)
            self.assertAlmostEqual(timing['requested_elapsed_simulation_time'], 13796*dt, places=9)
            if dt == native_dt:
                self.assertGreater(timing['requested_elapsed_simulation_time']-timing['pts_seconds'], 5e-6)

    def test_sampling_clock_jump_is_rejected_and_leading_gap_remains_visible(self):
        request = context(8)
        request['simulation_time'] += 1/120
        with self.assertRaisesRegex(RuntimeError, 'four physics ticks'):
            MODULE.sample_timing(request, context(4)['simulation_time'], 4, 1, context(4)['simulation_time'])
        recording = self.recorder()
        recording.before_render(context(4))
        recording.before_render(context(8)); self.scheduler.deliver(1)
        result = recording.finish()
        self.assertTrue(result['complete'], result['errors'])
        self.assertEqual(result['leading_unavailable_frames'], 1)
        self.assertEqual(result['encoded_frames']+result['leading_unavailable_frames'], result['requested_frames'])
        self.assertEqual(result['first_global_step'], 8)
        self.assertFalse(self.rows()[0]['encoded'])

    def test_broken_encoder_is_sticky_and_finish_does_not_raise(self):
        self.process.stdin.fail = True
        recording = self.recorder()
        recording.before_render(context(4)); self.scheduler.deliver(0)
        result = recording.finish()
        self.assertFalse(result['complete'])
        self.assertTrue(any('encoder failure' in error for error in result['errors']))

    def test_queue_is_bounded_and_overflow_never_escapes_to_business(self):
        recording = self.recorder(queue_size=2)
        with mock.patch.object(recording._queue, 'put_nowait', side_effect=MODULE.queue.Full):
            recording.before_render(context(4)); self.scheduler.deliver(0)
        self.assertFalse(recording.finish()['complete'])
        self.assertTrue(any('queue is full' in error for error in recording.summary()['errors']))

    def test_finish_timeout_kills_encoder_and_never_reports_complete(self):
        import threading
        release = threading.Event()
        entered = threading.Event()
        def blocked_write(data):
            entered.set()
            release.wait(2)
            raise BrokenPipeError('released synthetic blocked pipe')
        self.process.stdin.write = blocked_write
        original_kill = self.process.kill
        def kill():
            original_kill()
            release.set()
        self.process.kill = kill
        recording = self.recorder()
        recording.before_render(context(4)); self.scheduler.deliver(0)
        self.assertTrue(entered.wait(1))
        started = time.monotonic()
        result = recording.finish(timeout_s=.05)
        self.assertLess(time.monotonic()-started, .5)
        self.assertTrue(self.process.killed)
        self.assertFalse(result['complete'])
        recording._worker.join(1)
        self.assertFalse(recording._worker.is_alive())

    def test_source_contains_no_physics_render_or_app_advancement_calls(self):
        tree = ast.parse(Path(MODULE.__file__).read_text(encoding='utf-8'))
        forbidden = {'step', 'render', 'update', 'next_update_async', 'wait_for_result', 'create_render_product'}
        # dict.update is ordinary data handling, so identify object names for it.
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                name = node.func.attr
                if name == 'update':
                    self.assertIn(ast.unparse(node.func.value), ('record[\'row\']', 'row', 'self._state'))
                else:
                    self.assertNotIn(name, forbidden)


class RealCpuEncoderTests(unittest.TestCase):
    def test_existing_libx264_encodes_and_fully_decodes_four_frames(self):
        self.assertTrue(FFMPEG.is_file(), 'Task requires the already installed explicit CPU encoder')
        with tempfile.TemporaryDirectory() as directory:
            schedule = Scheduler()
            recording = MODULE.VisualRecording(Path(directory)/'video', ffmpeg=FFMPEG, enabled=True,
                                               viewport=Viewport(), scheduler=schedule)
            try:
                for index in range(4):
                    recording.before_render(context(4*(index+1)))
                    schedule.deliver(index, pixels=rgba((160, 30+index*20, 20, 255)))
                result = recording.finish()
            finally:
                recording.finish()
            self.assertTrue(result['complete'], result['errors'])
            self.assertEqual(result['frames_written'], 4)
            decoded = subprocess.run([str(FFMPEG), '-hide_banner', '-i', result['raw_path'],
                '-progress', 'pipe:1', '-nostats', '-f', 'null', '-'], capture_output=True, timeout=10)
            self.assertEqual(decoded.returncode, 0, decoded.stderr.decode(errors='replace'))
            self.assertIn(b'frame=4', decoded.stdout)
            self.assertIn(b'h264', decoded.stderr)
            self.assertIn(b'1280x720', decoded.stderr)
            self.assertIn(b'30 fps', decoded.stderr)
            first = subprocess.run([str(FFMPEG), '-v', 'error', '-i', result['raw_path'], '-frames:v', '1',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24', 'pipe:1'], capture_output=True, timeout=10)
            self.assertEqual(first.returncode, 0)
            self.assertEqual(len(first.stdout), 1280*720*3)
            red, green, blue = first.stdout[:3]
            self.assertGreater(red, green+80)
            self.assertGreater(red, blue+80)
            print('CPU_SYNTHETIC_ENCODE_DECODE: h264 1280x720 30fps frames=4 full_decode=PASS first_rgb=' + str([red, green, blue]))


if __name__ == '__main__':
    unittest.main(verbosity=2)

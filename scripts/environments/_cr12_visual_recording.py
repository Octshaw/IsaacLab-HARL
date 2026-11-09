"""Optional spectator viewport recording. No physics, render or app advancement.

Only capture delegates access Kit, on its callback thread. A bounded CPU worker
orders copied images and streams libx264. Source drawable IDs are real; the API
does not expose a source simulation timestamp, so request/completion intervals
remain explicit. This module never decides business success.
"""
from __future__ import annotations

import copy
import ctypes
import json
import math
from pathlib import Path
import queue
import struct
import subprocess
import threading
import time
import zlib

WIDTH, HEIGHT, FPS, STRIDE = 1280, 720, 30, 4


def encoder_command(ffmpeg, output, width=WIDTH, height=HEIGHT):
    return [str(ffmpeg), '-hide_banner', '-loglevel', 'error', '-nostdin', '-n',
        '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', f'{width}x{height}',
        '-framerate', str(FPS), '-i', 'pipe:0', '-an', '-c:v', 'libx264',
        '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-threads', '2',
        '-movflags', '+faststart', str(output)]


def copy_rgba(buffer, size, width, height, byte_format):
    """Copy during the native callback; never retain its borrowed capsule."""
    import numpy as np
    if (width, height) != (WIDTH, HEIGHT) or size != WIDTH*HEIGHT*4:
        raise ValueError(f'Unexpected viewport buffer size: {width}x{height}/{size}')
    name = str(getattr(byte_format, 'name', byte_format)).split('.')[-1]
    if name not in ('RGBA8_UNORM', 'RGBA8_SRGB', 'BGRA8_UNORM', 'BGRA8_SRGB'):
        raise ValueError('Unsupported viewport pixel format: '+str(byte_format))
    if isinstance(buffer, (bytes, bytearray, memoryview)):
        data = memoryview(buffer).tobytes()
        if len(data) != size:
            raise ValueError('Viewport byte buffer length differs')
    else:
        get_pointer = ctypes.pythonapi.PyCapsule_GetPointer
        get_pointer.restype, get_pointer.argtypes = ctypes.c_void_p, [ctypes.py_object, ctypes.c_char_p]
        pointer = get_pointer(buffer, None)
        if not pointer:
            raise ValueError('Null viewport capsule pointer')
        data = ctypes.string_at(pointer, size)
    pixels = np.frombuffer(data, dtype=np.uint8).reshape(HEIGHT, WIDTH, 4)
    if name.startswith('BGRA'):
        data = pixels[:, :, [2, 1, 0, 3]].tobytes()
        pixels = np.frombuffer(data, dtype=np.uint8).reshape(HEIGHT, WIDTH, 4)
    rgb = pixels[:, :, :3]
    stats = {'rgb_max': int(rgb.max()), 'rgb_mean': float(rgb.mean()),
             'nonblack_fraction': float(np.mean(np.max(rgb, axis=2) > 8))}
    if stats['rgb_max'] <= 8 or stats['nonblack_fraction'] < .001:
        raise ValueError('Severely black viewport buffer')
    return data, stats


def save_preview(path, rgba):
    """One real setup preview, using the same copied pixels as the source movie."""
    def chunk(kind, data):
        return struct.pack('!I', len(data))+kind+data+struct.pack('!I', zlib.crc32(kind+data)&0xffffffff)
    rows = b''.join(b'\0'+rgba[y*WIDTH*4:(y+1)*WIDTH*4] for y in range(HEIGHT))
    payload = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR', struct.pack('!2I5B', WIDTH, HEIGHT, 8, 6, 0, 0, 0))
               +chunk(b'IDAT', zlib.compress(rows, 3))+chunk(b'IEND', b''))
    with Path(path).open('xb') as stream:
        stream.write(payload)


def _context(value):
    result = copy.deepcopy(value)
    for key in ('global_step', 'physics_step', 'render_index'):
        if type(result.get(key)) is not int or result[key] < 0:
            raise ValueError('Invalid recording context '+key)
    if not isinstance(result.get('simulation_time'), (int, float)) or not math.isfinite(result['simulation_time']):
        raise ValueError('Invalid recording simulation time')
    json.dumps(result, allow_nan=False)
    return result


def sample_timing(request, first_time, first_step, output_index, previous_time):
    """Validate actual request slots; constant video PTS do not invent source time."""
    step_delta = request['global_step']-first_step
    if step_delta % STRIDE or output_index != step_delta//STRIDE:
        raise RuntimeError('Missing request slots would compress simulation time')
    if previous_time is not None:
        delta = request['simulation_time']-previous_time
        represented_dt = struct.unpack('f', struct.pack('f', 1/120))[0]
        if not any(math.isclose(delta, stride_dt, rel_tol=0., abs_tol=1e-9)
                   for stride_dt in (STRIDE/120, STRIDE*represented_dt)):
            raise RuntimeError('Simulation sampling clock differs from four physics ticks')
    return dict(pts_seconds=output_index/FPS,
                requested_elapsed_simulation_time=request['simulation_time']-first_time)


def _kit_scheduler(viewport, on_source, on_complete, on_error):
    from omni.kit.widget.viewport.capture import ByteCapture

    class ObservedCapture(ByteCapture):
        def __init__(self):
            super().__init__(aov_name='LdrColor')

        def capture(self, aov_map, frame_info, hydra_texture, result_handle):
            try:
                source = {key: frame_info.get(key) for key in
                    ('frame_number', 'swh_frame_number', 'resolution', 'viewport_handle', 'subframe_count')}
                source['result_handle'] = int(result_handle)
                source['render_product_path'] = str(hydra_texture.get_render_product_path())
                on_source(source)
                if 'LdrColor' not in aov_map:
                    raise ValueError('Viewport has no LdrColor AOV')
                super().capture(aov_map, frame_info, hydra_texture, result_handle)
            except BaseException as exc:
                on_error(exc)

        def on_capture_completed(self, buffer, buffer_size, width, height, byte_format):
            on_complete(buffer, buffer_size, width, height, byte_format)

    return viewport.schedule_capture(ObservedCapture())


class VisualRecording:
    """Methods catch and latch observer faults, keeping business errors separate."""
    def __init__(self, output_dir, *, ffmpeg=None, enabled=False, viewport=None, scheduler=None, queue_size=8):
        self.enabled = bool(enabled)
        self.output_dir = Path(output_dir).resolve()
        self._lock = threading.RLock()
        self._latest = None
        self._pending = {}
        self._last_request_step = None
        self._accepting = self.enabled
        self._closing = False
        self._closed = False
        self._stop = threading.Event()
        self._queue = queue.Queue(maxsize=queue_size)
        self._worker = self._process = self._stderr = None
        self._next_index = 0
        self._last_source = None
        self._first_request = None
        self._state = dict(enabled=self.enabled, status='RECORDING' if self.enabled else 'DISABLED',
            complete=False, errors=[], raw_path=str(self.output_dir/'shared_handover_raw.mp4'),
            frame_log_path=str(self.output_dir/'viewport_frames.jsonl'),
            setup_preview_path=str(self.output_dir/'setup_preview.png'), encoder_exit_code=None,
            requested_frames=0, completed_frames=0, encoded_frames=0, repeated_hold_frames=0,
            missing_frames=0, leading_unavailable_frames=0, late_callbacks=0, first_global_step=None, last_global_step=None,
            first_simulation_time=None, last_simulation_time=None, video_duration_s=0.,
            t_sim_start=None, frames_written=0, sampled_duration_s=0.,
            width=WIDTH, height=HEIGHT, fps=FPS, sample_stride=STRIDE, first_frame_ready=False,
            queue_max_seen=0, pending_max_seen=0, source_frame_first=None, source_frame_last=None,
            max_callback_delay_steps=0, max_drawable_delay_steps=0, max_consecutive_missing=0,
            max_sampled_clock_vs_pts_error_s=0.,
            source_timing='scheduled simulation slots; actual drawable frame ID plus request/drawable/buffer intervals; exact source simulation timestamp unavailable',
            buffer_orientation='API row order; no vertical flip', source_pixels='viewport LdrColor; not scan sensor data')
        if not self.enabled:
            return
        if type(queue_size) is not int or not 2 <= queue_size <= 16:
            raise ValueError('Recording queue must be bounded to 2..16 images')
        ffmpeg = Path(ffmpeg)
        if not ffmpeg.is_file():
            raise FileNotFoundError('Explicit existing FFmpeg binary required')
        if viewport is None:
            from omni.kit.viewport.utility import get_active_viewport
            viewport = get_active_viewport()
        if viewport is None:
            raise ValueError('Existing viewport unavailable')
        self._viewport, self._scheduler = viewport, scheduler or _kit_scheduler
        self._state['viewport_camera_path'] = str(viewport.camera_path)
        if self._state['viewport_camera_path'] != '/OmniverseKit_Persp':
            raise ValueError('Recording must use the existing spectator camera')
        product = str(viewport.get_render_product_path())
        if not product or not product.startswith('/'):
            raise ValueError('Existing viewport render product unavailable')
        self._state['viewport_render_product_path'] = product
        self._state['viewport_resolution_before'] = list(viewport.resolution)
        if tuple(viewport.resolution) != (WIDTH, HEIGHT):
            viewport.resolution = (WIDTH, HEIGHT)
        if tuple(viewport.resolution) != (WIDTH, HEIGHT):
            raise ValueError('Existing viewport resolution did not become 1280x720')
        if str(viewport.get_render_product_path()) != product:
            raise ValueError('Viewport product changed during resolution setup')
        self._state['viewport_resolution_after'] = list(viewport.resolution)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        for key in ('raw_path', 'frame_log_path', 'setup_preview_path'):
            if Path(self._state[key]).exists():
                raise FileExistsError(self._state[key])
        self._stderr = (self.output_dir/'encoder_stderr.log').open('xb')
        try:
            command = encoder_command(ffmpeg, self._state['raw_path'])
            self._state['encoder_command'] = command
            self._process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                             stderr=self._stderr, bufsize=0)
            self._worker = threading.Thread(target=self._encode, name='cr12-viewport-cpu-encoder', daemon=True)
            self._worker.start()
        except BaseException:
            if self._process is not None and self._process.poll() is None:
                self._process.kill()
                self._process.wait(timeout=1.)
            self._stderr.close()
            raise

    def _fail(self, error):
        with self._lock:
            message = f'{type(error).__name__}: {error}'
            if message not in self._state['errors'] and len(self._state['errors']) < 16:
                self._state['errors'].append(message)
            self._state['status'] = 'RECORDING_FAILED'
            self._accepting = False

    def _enqueue(self, row, pixels):
        try:
            self._queue.put_nowait((copy.deepcopy(row), pixels))
            self._state['queue_max_seen'] = max(self._state['queue_max_seen'], self._queue.qsize())
        except queue.Full:
            self._fail(RuntimeError('Bounded encoder queue is full'))

    def _missing(self, index, reason):
        record = self._pending.pop(index, None)
        if record is not None:
            row = record['row']
            row['missing_reason'] = reason
            row['completion_context'] = copy.deepcopy(self._latest)
            self._enqueue(row, None)

    def before_render(self, context):
        if not self.enabled or self._closed:
            return
        try:
            value = _context(context)
            with self._lock:
                self._latest = value
                for index, record in list(self._pending.items()):
                    if value['global_step'] - record['row']['request_context']['global_step'] >= 16:
                        self._missing(index, 'callback_not_observed_within_16_physics_ticks')
                if not self._accepting or value['global_step'] % STRIDE:
                    return
                if self._last_request_step is not None and value['global_step'] <= self._last_request_step:
                    raise ValueError('Recording request clock repeated or regressed')
                if len(self._pending) >= self._queue.maxsize:
                    raise RuntimeError('Bounded pending capture limit reached')
                index = self._state['requested_frames']
                self._state['requested_frames'] += 1
                self._last_request_step = value['global_step']
                if self._first_request is None:
                    self._first_request = value
                row = dict(request_index=index, request_order=index, request_context=value,
                    request_wall_time=time.time(), source=None, drawable_context=None,
                    completion_context=None, completion_order=None, missing_reason=None)
                self._pending[index] = {'row': row, 'delegate': None}
                self._state['pending_max_seen'] = max(self._state['pending_max_seen'], len(self._pending))
                def source(info):
                    with self._lock:
                        record = self._pending.get(index)
                        if record is None:
                            return
                        number = info.get('frame_number')
                        if not isinstance(number, (int, float)) or not math.isfinite(number):
                            raise ValueError('Drawable frame number unavailable')
                        if info.get('render_product_path') != self._state['viewport_render_product_path']:
                            raise ValueError('Drawable source belongs to another render product')
                        if tuple(info.get('resolution', ())) != (WIDTH, HEIGHT):
                            raise ValueError('Drawable source resolution differs')
                        record['row'].update(source=copy.deepcopy(info), drawable_context=copy.deepcopy(self._latest))
                        delay = self._latest['global_step'] - value['global_step']
                        self._state['max_drawable_delay_steps'] = max(self._state['max_drawable_delay_steps'], delay)
                def complete(buffer, size, width, height, fmt):
                    self._complete(index, buffer, size, width, height, fmt)
                delegate = self._scheduler(self._viewport, source, complete, self._fail)
                if index in self._pending:
                    self._pending[index]['delegate'] = delegate
        except BaseException as exc:
            self._fail(exc)

    def after_render(self, context):
        if not self.enabled or self._closed:
            return
        try:
            with self._lock:
                self._latest = _context(context)
        except BaseException as exc:
            self._fail(exc)

    def _complete(self, index, buffer, size, width, height, fmt):
        try:
            with self._lock:
                record = self._pending.get(index)
                if record is None or self._closed:
                    self._state['late_callbacks'] += 1
                    return
                if record['row']['source'] is None:
                    raise ValueError('Buffer arrived without a drawable source identity')
                pixels, stats = copy_rgba(buffer, size, width, height, fmt)
                row = record['row']
                row.update(completion_context=copy.deepcopy(self._latest),
                    completion_order=self._state['completed_frames'], completion_wall_time=time.time(),
                    pixel_format=str(getattr(fmt, 'name', fmt)), pixel_statistics=stats)
                self._state['completed_frames'] += 1
                delay = self._latest['global_step']-row['request_context']['global_step']
                self._state['max_callback_delay_steps'] = max(self._state['max_callback_delay_steps'], delay)
                del self._pending[index]
                self._enqueue(row, pixels)
        except BaseException as exc:
            self._fail(exc)

    def _encode(self):
        reorder, next_index, previous, consecutive = {}, 0, None, 0
        previous_request_time = None
        try:
            with Path(self._state['frame_log_path']).open('x', encoding='utf-8') as log:
                while not self._stop.is_set() or not self._queue.empty():
                    try:
                        row, pixels = self._queue.get(timeout=.05)
                    except queue.Empty:
                        continue
                    reorder[row['request_index']] = (row, pixels)
                    if len(reorder) > self._queue.maxsize:
                        raise RuntimeError('Bounded callback reorder limit reached')
                    while next_index in reorder:
                        row, pixels = reorder.pop(next_index)
                        next_index += 1
                        source = row['source']
                        if pixels is not None and self._last_source is not None and source['frame_number'] <= self._last_source:
                            row['missing_reason'] = 'duplicate_or_regressed_drawable_source'
                            pixels = None
                        if pixels is None:
                            consecutive += 1
                            with self._lock:
                                self._state['missing_frames'] += 1
                                self._state['max_consecutive_missing'] = max(self._state['max_consecutive_missing'], consecutive)
                            if previous is None:
                                with self._lock:
                                    self._state['leading_unavailable_frames'] += 1
                                    if self._state['missing_frames'] > 3 or consecutive > 2:
                                        self._fail(RuntimeError('Recording has excessive missing frames'))
                                row.update(encoded=False, gap_policy='leading_unavailable_trimmed')
                                log.write(json.dumps(row, allow_nan=False)+'\n'); log.flush()
                                continue
                            pixels = previous
                            row['gap_policy'] = 'previous_real_frame_held; no synthesized_motion'
                            with self._lock:
                                self._state['repeated_hold_frames'] += 1
                        else:
                            consecutive = 0
                            self._last_source = source['frame_number']
                            previous = pixels
                            with self._lock:
                                if self._state['source_frame_first'] is None:
                                    self._state['source_frame_first'] = self._last_source
                                self._state['source_frame_last'] = self._last_source
                        request = row['request_context']
                        with self._lock:
                            first = self._state['first_simulation_time']
                            if first is None:
                                first = self._state['first_simulation_time'] = request['simulation_time']
                                self._state['first_global_step'] = request['global_step']
                                self._state['t_sim_start'] = first
                            output_index = self._state['encoded_frames']
                            # Native physics may represent dt as float32 and accumulate
                            # it in double. Validate local increments, not total drift
                            # against an ideal double dt over the full movie.
                            timing = sample_timing(request, first, self._state['first_global_step'],
                                                   output_index, previous_request_time)
                        if output_index == 0:
                            save_preview(self._state['setup_preview_path'], pixels)
                        # Unbuffered Windows pipes may accept only a prefix.
                        remaining = memoryview(pixels)
                        while remaining:
                            written = self._process.stdin.write(remaining)
                            if not written:
                                raise BrokenPipeError('Encoder pipe accepted no bytes')
                            remaining = remaining[written:]
                        row.update(frame_index=output_index, encoded=True, **timing)
                        previous_request_time = request['simulation_time']
                        log.write(json.dumps(row, allow_nan=False)+'\n'); log.flush()
                        with self._lock:
                            self._state.update(encoded_frames=output_index+1, first_frame_ready=True,
                                frames_written=output_index+1, sampled_duration_s=request['simulation_time']-first,
                                last_global_step=request['global_step'], last_simulation_time=request['simulation_time'],
                                video_duration_s=(output_index+1)/FPS)
                            self._state['max_sampled_clock_vs_pts_error_s'] = max(
                                self._state['max_sampled_clock_vs_pts_error_s'],
                                abs(request['simulation_time']-first-output_index/FPS))
                            if self._state['missing_frames'] > 3 or consecutive > 2:
                                self._fail(RuntimeError('Recording has excessive missing frames'))
                if reorder:
                    raise RuntimeError('Unresolved callback ordering at close')
        except BaseException as exc:
            self._fail(exc)
        finally:
            try:
                self._process.stdin.close()
            except BaseException as exc:
                self._fail(exc)

    def ready_for_claim(self):
        with self._lock:
            return bool(self.enabled and self._state['first_frame_ready'] and not self._state['errors'])

    def summary(self):
        with self._lock:
            return copy.deepcopy(self._state)

    def finish(self, timeout_s=10):
        if not self.enabled or self._closed:
            return self.summary()
        deadline = time.monotonic()+max(0., min(float(timeout_s), 10.))
        try:
            with self._lock:
                self._accepting = False
                self._closing = True
                for index in list(self._pending):
                    self._missing(index, 'not_completed_at_final_normal_render; no_extra_render')
            self._stop.set()
            self._worker.join(max(0., deadline-time.monotonic()))
            if self._worker.is_alive():
                raise TimeoutError('Bounded recording worker drain timed out')
            self._state['encoder_exit_code'] = self._process.wait(timeout=max(.01, deadline-time.monotonic()))
            if self._state['encoder_exit_code'] != 0:
                raise RuntimeError('FFmpeg encoder exited unsuccessfully')
            if not self._state['encoded_frames']:
                raise RuntimeError('No actual viewport frames encoded')
            if self._state['encoded_frames'] + self._state['leading_unavailable_frames'] != self._state['requested_frames']:
                raise RuntimeError('Not all requested simulation slots were resolved')
        except BaseException as exc:
            self._fail(exc)
            if self._process is not None and self._process.poll() is None:
                self._process.kill()
                try:
                    self._state['encoder_exit_code'] = self._process.wait(timeout=max(.01, deadline-time.monotonic()))
                except BaseException:
                    pass
            if self._worker is not None and self._worker.is_alive():
                self._worker.join(max(0., deadline-time.monotonic()))
        finally:
            self._closed = True
            if self._stderr is not None:
                self._stderr.close()
            self._pending.clear()
            with self._lock:
                self._state['complete'] = bool(not self._state['errors'] and self._state['encoded_frames']
                                               and self._state['encoder_exit_code'] == 0)
                self._state['status'] = 'RECORDED' if self._state['complete'] else 'RECORDING_FAILED'
        return self.summary()

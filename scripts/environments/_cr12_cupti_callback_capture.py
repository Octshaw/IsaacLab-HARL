"""Bounded official CUPTI driver callbacks; import is standard-library only.

Only start_capture loads the frozen installed CUPTI DLL in the charged target.
There are no CUDA driver/runtime calls, hooks, synchronization or context APIs.
Python callbacks acquire the GIL; stack walks and serialized file I/O perturb
timing and can block native worker threads. Runtime applicability is unproven
until the separately charged diagnostic records real callbacks.
"""
from __future__ import annotations

from collections import deque
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import threading
import time


TOOL = 'cupti_driver_callbacks_v1'
LIBRARY = 'C:/isaacenvs/isaac45_harl/Lib/site-packages/torch/lib/cupti64_2023.1.1.dll'
LIBRARY_SHA256 = '26fcbaa723970aaa75a0a48b1f4707af405c2558015ea29009ee96bd54661e2f'
MAX_BYTES = 128 * 1024 * 1024
FATAL_CODES = {700, 710, 719}
# Failed unsubscribe must not leave a registered raw callback address dangling.
# No atexit CUDA/CUPTI work: the process owns the final lifetime on failure.
_ACTIVE_CAPTURES = set()


class CaptureError(RuntimeError):
    def __init__(self, message, category='TOOL_ERROR'):
        super().__init__(message)
        self.category = category


class CallbackData(C.Structure):
    # NVIDIA CUPTI 12.1.105 cupti_callbacks.h:275-350, Win64 default alignment.
    _fields_ = [('callbackSite', C.c_int), ('functionName', C.c_void_p),
                ('functionParams', C.c_void_p), ('functionReturnValue', C.c_void_p),
                ('symbolName', C.c_void_p), ('context', C.c_void_p),
                ('contextUid', C.c_uint32), ('correlationData', C.c_void_p),
                ('correlationId', C.c_uint32)]


class FreeHostParams(C.Structure):
    _fields_ = [('p', C.c_void_p)]


class CopyDtoHParams(C.Structure):
    _fields_ = [('dstHost', C.c_void_p), ('srcDevice', C.c_uint64), ('ByteCount', C.c_size_t)]


class AllocParams(C.Structure):
    _fields_ = [('output', C.c_void_p), ('bytesize', C.c_size_t)]


class LegacyHostAllocParams(C.Structure):
    _fields_ = [('output', C.c_void_p), ('bytesize', C.c_uint)]


class HostAllocParams(C.Structure):
    _fields_ = [('output', C.c_void_p), ('bytesize', C.c_size_t), ('flags', C.c_uint)]


class RegisterParams(C.Structure):
    _fields_ = [('p', C.c_void_p), ('bytesize', C.c_size_t), ('flags', C.c_uint)]


class LaunchParams(C.Structure):
    _fields_ = [('f', C.c_void_p), ('gridDimX', C.c_uint), ('gridDimY', C.c_uint),
                ('gridDimZ', C.c_uint), ('blockDimX', C.c_uint), ('blockDimY', C.c_uint),
                ('blockDimZ', C.c_uint), ('sharedMemBytes', C.c_uint), ('hStream', C.c_void_p),
                ('kernelParams', C.c_void_p), ('extra', C.c_void_p)]


CALLBACK = getattr(C, 'WINFUNCTYPE', C.CFUNCTYPE)(None, C.c_void_p, C.c_int, C.c_uint32, C.c_void_p)


def _pointer(value):
    return hex(int(value or 0))


def _string(pointer):
    return C.cast(pointer, C.c_char_p).value.decode('utf-8', 'replace')[:1024] if pointer else None


def _validate(supplement):
    expected = dict(tool=TOOL, library_path=LIBRARY, library_sha256=LIBRARY_SHA256,
                    file_version='2023.1.1.0', expected_api_version=18,
                    output='capture/cupti_driver.jsonl', max_bytes=MAX_BYTES,
                    stack_frames=48, ring_events=256)
    if type(supplement) is not dict or set(supplement) != set(expected):
        raise CaptureError('Incomplete or unknown CUPTI supplement keys', 'TOOL_NOT_APPLICABLE')
    for key, value in expected.items():
        if key == 'max_bytes':
            if type(supplement[key]) is not int or not 4096 <= supplement[key] <= MAX_BYTES:
                raise CaptureError('Invalid bounded CUPTI output budget', 'TOOL_NOT_APPLICABLE')
        elif type(supplement[key]) is not type(value) or supplement[key] != value:
            raise CaptureError('Unreviewed CUPTI supplement value: '+key, 'TOOL_NOT_APPLICABLE')
    if C.sizeof(C.c_void_p) != 8 or C.sizeof(CallbackData) != 72:
        raise CaptureError('CUPTI adapter requires the audited Win64 layout', 'TOOL_NOT_APPLICABLE')
    return dict(supplement)


class _WindowsBackend:
    """Official subscription plus current-process Windows stack APIs only."""
    def __init__(self, spec):
        if os.name != 'nt':
            raise CaptureError('CUPTI target requires Windows', 'TOOL_NOT_APPLICABLE')
        path = Path(spec['library_path'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != spec['library_sha256']:
            raise CaptureError('Frozen installed CUPTI bytes changed', 'TOOL_NOT_APPLICABLE')
        self.library = C.WinDLL(str(path))
        self.library.cuptiGetVersion.argtypes = [C.POINTER(C.c_uint32)]
        self.library.cuptiGetVersion.restype = C.c_int
        self.library.cuptiSubscribe.argtypes = [C.POINTER(C.c_void_p), CALLBACK, C.c_void_p]
        self.library.cuptiSubscribe.restype = C.c_int
        self.library.cuptiEnableDomain.argtypes = [C.c_uint32, C.c_void_p, C.c_int]
        self.library.cuptiEnableDomain.restype = C.c_int
        self.library.cuptiUnsubscribe.argtypes = [C.c_void_p]
        self.library.cuptiUnsubscribe.restype = C.c_int
        self.kernel = C.WinDLL('kernel32', use_last_error=True)
        self.ntdll = C.WinDLL('ntdll', use_last_error=True)
        self.ntdll.RtlCaptureStackBackTrace.argtypes = [C.c_uint32, C.c_uint32,
            C.POINTER(C.c_void_p), C.POINTER(C.c_uint32)]
        self.ntdll.RtlCaptureStackBackTrace.restype = C.c_ushort
        self.kernel.GetModuleHandleExW.argtypes = [C.c_uint32, C.c_void_p, C.POINTER(C.c_void_p)]
        self.kernel.GetModuleHandleExW.restype = C.c_int
        self.kernel.GetModuleFileNameW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_uint32]
        self.kernel.GetModuleFileNameW.restype = C.c_uint32

    def loaded_identity(self):
        buffer = C.create_unicode_buffer(32768)
        length = self.kernel.GetModuleFileNameW(self.library._handle, buffer, len(buffer))
        return dict(handle=_pointer(self.library._handle),
                    path=buffer.value if 0 < length < len(buffer) else 'UNKNOWN')

    def get_version(self):
        version = C.c_uint32()
        rc = self.library.cuptiGetVersion(C.byref(version))
        return int(rc), version.value

    def subscribe(self, callback):
        handle = C.c_void_p()
        rc = self.library.cuptiSubscribe(C.byref(handle), callback, None)
        return int(rc), handle.value

    def enable_domain(self, handle, enable):
        return int(self.library.cuptiEnableDomain(enable, handle, 1))

    def unsubscribe(self, handle):
        return int(self.library.cuptiUnsubscribe(handle))

    def stack(self, limit):
        frames = (C.c_void_p * limit)()
        count = int(self.ntdll.RtlCaptureStackBackTrace(0, limit, frames, None))
        rows = []
        for index in range(min(count, limit)):
            address = int(frames[index] or 0)
            module = C.c_void_p()
            row = dict(address=hex(address), module='UNKNOWN', module_base=None, offset=None)
            # Flags FROM_ADDRESS|UNCHANGED_REFCOUNT; never FreeLibrary or pin.
            if self.kernel.GetModuleHandleExW(6, address, C.byref(module)):
                buffer = C.create_unicode_buffer(32768)
                length = self.kernel.GetModuleFileNameW(module, buffer, len(buffer))
                row.update(module=buffer.value if 0 < length < len(buffer) else 'UNKNOWN',
                           module_base=_pointer(module.value), offset=hex(address-int(module.value)))
            rows.append(row)
        return dict(frames=rows, requested=limit, returned=count,
                    complete='UNKNOWN', mapping_race='Loaded-module lookup may race an unload')


def _decode_params(cbid, pointer, *, site, result):
    if not pointer:
        return None
    if cbid in (38, 126, 302, 245):
        value = C.cast(pointer, C.POINTER(FreeHostParams)).contents
        key = 'dptr' if cbid == 245 else 'hStream' if cbid == 126 else 'p'
        return {key:_pointer(value.p), key+'_is_null':not bool(value.p)}
    if cbid in (37, 39, 243, 294):
        cls = HostAllocParams if cbid == 39 else LegacyHostAllocParams if cbid == 37 else AllocParams
        value = C.cast(pointer, C.POINTER(cls)).contents
        row = dict(output_address=_pointer(value.output), bytesize=int(value.bytesize))
        if cbid == 39:
            row['flags'] = int(value.flags)
        # Only the documented scalar allocation OUT parameter after success.
        # Never dereference allocation payload memory or failed/ENTER outputs.
        row['allocated_pointer'] = (_pointer(C.cast(value.output, C.POINTER(C.c_void_p)).contents.value)
            if site == 'exit' and result == 0 and value.output else None)
        return row
    if cbid in (301, 379):
        value = C.cast(pointer, C.POINTER(RegisterParams)).contents
        return dict(p=_pointer(value.p), bytesize=int(value.bytesize), flags=int(value.flags))
    if cbid in (278, 398):
        value = C.cast(pointer, C.POINTER(CopyDtoHParams)).contents
        return dict(dstHost=_pointer(value.dstHost), srcDevice=_pointer(value.srcDevice),
                    ByteCount=int(value.ByteCount))
    if cbid in (307, 442):
        value = C.cast(pointer, C.POINTER(LaunchParams)).contents
        return dict(f=_pointer(value.f), grid=[value.gridDimX, value.gridDimY, value.gridDimZ],
                    block=[value.blockDimX, value.blockDimY, value.blockDimZ],
                    sharedMemBytes=value.sharedMemBytes, hStream=_pointer(value.hStream),
                    kernelParams=_pointer(value.kernelParams), extra=_pointer(value.extra))
    # Unknown/version-specific argument structures remain opaque.
    return None


class Capture:
    def __init__(self, output_dir, supplement, *, backend_factory=_WindowsBackend):
        self.spec = _validate(supplement)
        self.output_dir = Path(output_dir).resolve(strict=True)
        self.path = self.output_dir/self.spec['output']
        if not self.path.resolve().is_relative_to(self.output_dir):
            raise CaptureError('CUPTI output escaped its owned attempt', 'TOOL_NOT_APPLICABLE')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._stream = self.path.open('xb', buffering=0)
        self._lock = threading.RLock()
        self._ring = deque(maxlen=self.spec['ring_events'])
        self._callback_ref = CALLBACK(self._callback)
        self._backend = None
        self._handle = None
        self._enabled = False
        self._closed = False
        self._host_phase = 'target_before_app_launcher'
        self._sequence = self._bytes = self._written = self._rollovers = self._unpersisted_evictions = 0
        self._counts = dict(callbacks=0, enters=0, exits=0, nonzero_returns=0,
                            unknown_parameter_layout=0, ignored_domains=0, late_after_close=0,
                            query_not_ready=0, error_stacks=0, error_stacks_omitted=0)
        self._stack_signatures = set()
        self._ordinary_stacks = 0
        self._free_host_stack_taken = False
        self.first_fatal = self.first_error = self.tool_error = None
        self.capture_truncated = False
        try:
            self._write(dict(event='capture_start', tool=TOOL, pid=os.getpid(),
                native_tid=threading.get_native_id(), wall_seconds=time.time(), monotonic_seconds=time.monotonic(),
                phase=self._host_phase, spec=self.spec, scope='driver callbacks only; no CUDA API calls',
                coverage='Ring window plus selected lifecycle/kernel records; not a complete API trace',
                timing_impact='Python GIL acquisition, native stack walking and serialized file IO can perturb or block target threads'))
            self._backend = backend_factory(self.spec)
            identity = self._backend.loaded_identity()
            self._write(dict(event='cupti_loaded_library', **identity))
            if identity['path'] == 'UNKNOWN' or Path(identity['path']).resolve() != Path(self.spec['library_path']).resolve():
                raise CaptureError('Loaded CUPTI module path differs from frozen library', 'TOOL_NOT_APPLICABLE')
            rc, version = self._backend.get_version()
            self._write(dict(event='cupti_get_version', result=rc, api_version=version))
            if rc or version != self.spec['expected_api_version']:
                raise CaptureError('CUPTI version capability not established', 'TOOL_NOT_APPLICABLE')
            rc, self._handle = self._backend.subscribe(self._callback_ref)
            if rc == 0 and self._handle:
                _ACTIVE_CAPTURES.add(self)
            self._write(dict(event='cupti_subscribe', result=rc, subscriber=_pointer(self._handle)))
            if rc or not self._handle:
                self._handle = None
                raise CaptureError('CUPTI subscribe failed: '+str(rc), 'TOOL_NOT_APPLICABLE')
            rc = self._backend.enable_domain(self._handle, 1)
            self._write(dict(event='cupti_enable_driver_domain', result=rc, domain=1))
            if rc:
                raise CaptureError('CUPTI enable domain failed: '+str(rc), 'TOOL_NOT_APPLICABLE')
            self._enabled = True
            self._write(dict(event='callback_coverage_begin', domain=1, pid=os.getpid(),
                native_tid=threading.get_native_id(), wall_seconds=time.time(), monotonic_seconds=time.monotonic(),
                query_policy='cuEventQuery/cuStreamQuery status600: counted, ring retained, compact samples; no stack or error-prefix flush',
                stack_policy='At most15 ordinary distinct non-query error stacks, one reserved first FreeHost error stack, one reserved first fatal stack; total<=17'))
            self.check()
        except BaseException as exc:
            self._tool_failure(exc, category=getattr(exc, 'category', 'TOOL_NOT_APPLICABLE'))
            try:
                self.close()
            except BaseException:
                pass
            if isinstance(exc, CaptureError):
                raise
            raise CaptureError(str(exc), 'TOOL_NOT_APPLICABLE') from exc

    def _write(self, row, *, final=False):
        payload = (json.dumps(row, ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n').encode('utf-8')
        # Reserve a small closing summary inside the same hard file budget.
        cap = self.spec['max_bytes'] if final else self.spec['max_bytes']-2048
        if self._bytes+len(payload) > cap:
            self.capture_truncated = True
            self._request_stop('CAPTURE_TRUNCATED_CUPTI_OUTPUT_LIMIT', truncated=True)
            return False
        if self._stream.write(payload) != len(payload):
            raise OSError('Incomplete CUPTI capture file write')
        self._bytes += len(payload)
        return True

    def _write_event(self, row):
        if row.get('_persisted'):
            return
        if self._write({key:value for key,value in row.items() if key != '_persisted'}):
            row['_persisted'] = True
            self._written += 1

    def _flush_ring(self):
        for row in self._ring:
            self._write_event(row)

    def _request_stop(self, reason, *, fatal=False, truncated=False):
        destination = self.output_dir/'capture_stop_request.json'
        if destination.exists():
            return
        packet = dict(schema='cr12_native_capture_stop_v1', source=TOOL, reason=reason,
            fatal=bool(fatal), capture_truncated=bool(truncated), pid=os.getpid(),
            native_tid=threading.get_native_id(), observed_wall_seconds=time.time(),
            observed_monotonic_s=time.monotonic(), first_native_failure=self.first_fatal)
        temporary = self.output_dir/f'.cupti_stop_{os.getpid()}_{threading.get_native_id()}.tmp'
        try:
            with temporary.open('x', encoding='utf-8') as stream:
                json.dump(packet, stream, ensure_ascii=False, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if os.name == 'nt':
                    os.rename(temporary, destination)  # Windows never overwrites existing destination.
                else:
                    os.link(temporary, destination)  # CPU portability: atomic create, no overwrite.
            except FileExistsError:
                pass
        finally:
            if temporary.exists():
                temporary.unlink()

    def _tool_failure(self, exc, *, category='TOOL_ERROR'):
        # Must remain non-throwing even for IO errors inside a C ABI callback.
        try:
            with self._lock:
                if self.tool_error is None:
                    self.tool_error = dict(category=category, message=repr(exc)[:1024], phase=self._host_phase)
                    try:
                        self._write(dict(event='tool_error', **self.tool_error))
                    except BaseException:
                        pass
                try:
                    self._request_stop('CUPTI_'+category, fatal=self.first_fatal is not None)
                except BaseException:
                    pass
        except BaseException:
            pass

    def _callback(self, userdata, domain, cbid, pointer):
        try:
            self._on_callback(domain, cbid, pointer)
        except BaseException as exc:
            self._tool_failure(exc)

    def _on_callback(self, domain, cbid, pointer):
        with self._lock:
            if self._closed:
                self._counts['late_after_close'] += 1
                return
            if domain != 1:
                self._counts['ignored_domains'] += 1
                return
            if not pointer:
                raise CaptureError('Null driver callback payload')
            data = C.cast(pointer, C.POINTER(CallbackData)).contents
            if data.callbackSite not in (0, 1):
                raise CaptureError('Unknown callback site')
            site = 'enter' if data.callbackSite == 0 else 'exit'
            name = _string(data.functionName)
            if not name:
                raise CaptureError('Missing driver function name')
            result = None
            if site == 'exit':
                if not data.functionReturnValue:
                    raise CaptureError('Missing driver EXIT return pointer')
                result = C.cast(data.functionReturnValue, C.POINTER(C.c_int)).contents.value
            self._sequence += 1
            params = _decode_params(cbid, data.functionParams, site=site, result=result)
            row = dict(event='driver_api', seq=self._sequence, pid=os.getpid(), native_tid=threading.get_native_id(),
                wall_seconds=time.time(), monotonic_seconds=time.monotonic(), host_phase=self._host_phase,
                phase_semantics='most recently observed host boundary; not asynchronous operation origin',
                domain=domain, cbid=cbid, site=site, function=name, result=result,
                symbol=_string(data.symbolName) if cbid in (307, 442, 652, 653) else None,
                context=_pointer(data.context), context_uid=int(data.contextUid),
                correlation_id=int(data.correlationId), params=params,
                parameter_layout='decoded_official_12_1_105' if params is not None else 'OPAQUE',
                after_first_fatal=self.first_fatal is not None)
            self._counts['callbacks'] += 1
            self._counts['enters' if site == 'enter' else 'exits'] += 1
            if params is None:
                self._counts['unknown_parameter_layout'] += 1
            query_pending = (site == 'exit' and result == 600
                             and name.startswith(('cuEventQuery', 'cuStreamQuery')))
            error = site == 'exit' and result != 0 and not query_pending
            if site == 'exit' and result != 0:
                self._counts['nonzero_returns'] += 1
            if query_pending:
                self._counts['query_not_ready'] += 1
                row['return_semantics'] = 'normal_not_ready_poll; not classified as failure'
            if error:
                if self.first_error is None:
                    self.first_error = dict(seq=row['seq'], function=name, result=result, params=params)
                first_fatal = result in FATAL_CODES and self.first_fatal is None
                if first_fatal:
                    self.first_fatal = dict(seq=row['seq'], function=name, result=result,
                        pid=row['pid'], native_tid=row['native_tid'], context=row['context'], params=params)
                signature = (cbid, result)
                first_free_host_error = cbid == 38 and not self._free_host_stack_taken
                ordinary_stack = (not first_fatal and cbid != 38
                    and signature not in self._stack_signatures and self._ordinary_stacks < 15)
                if first_fatal or first_free_host_error or ordinary_stack:
                    if first_free_host_error:
                        self._free_host_stack_taken = True
                    if ordinary_stack:
                        self._ordinary_stacks += 1
                    self._stack_signatures.add(signature)
                    self._counts['error_stacks'] += 1
                    try:
                        row['native_stack'] = self._backend.stack(self.spec['stack_frames'])
                    except BaseException as exc:
                        row['native_stack_error'] = repr(exc)
                        self._tool_failure(exc)
                else:
                    self._counts['error_stacks_omitted'] += 1
                    row['native_stack'] = 'OMITTED_BY_BOUNDED_DUPLICATE_ERROR_POLICY'
            if len(self._ring) == self._ring.maxlen:
                self._rollovers += 1
                if not self._ring[0].get('_persisted'):
                    self._unpersisted_evictions += 1
            self._ring.append(row)
            if error:
                self._flush_ring()
            elif query_pending:
                number = self._counts['query_not_ready']
                if number <= 8 or number & (number-1) == 0:
                    row['query_not_ready_count'] = number
                    self._write_event(row)
            elif cbid in (37, 38, 39, 243, 245, 294, 301, 302, 379) or name == 'cuInit' or name.startswith(
                    ('cuCtx', 'cuDevicePrimaryCtx', 'cuModule', 'cuLibrary', 'cuLaunch')):
                self._write_event(row)
            if result in FATAL_CODES:
                self._request_stop('CUPTI_FATAL_CUDA_RETURN', fatal=True)

    def check(self):
        with self._lock:
            if self.first_fatal is not None:
                raise CaptureError('Latched CUPTI fatal CUDA return: '+repr(self.first_fatal), 'NATIVE_FATAL')
            if self.tool_error is not None:
                raise CaptureError('Latched CUPTI tool failure: '+repr(self.tool_error), self.tool_error['category'])
            if self.capture_truncated:
                raise CaptureError('CUPTI output budget exhausted', 'CAPTURE_TRUNCATED')

    def phase(self, name):
        with self._lock:
            if self._closed:
                return
            self._host_phase = str(name)[:160]
            self._write(dict(event='host_phase', phase=self._host_phase, pid=os.getpid(),
                native_tid=threading.get_native_id(), wall_seconds=time.time(), monotonic_seconds=time.monotonic()))

    def summary(self):
        with self._lock:
            return dict(tool=TOOL, callback_counts=dict(self._counts), unique_events_written=self._written,
                latest_sequence=self._sequence, ring_capacity=self.spec['ring_events'], ring_rollovers=self._rollovers,
                unpersisted_events_evicted=self._unpersisted_evictions,
                ring_pending_unpersisted=sum(not row.get('_persisted', False) for row in self._ring),
                first_error=self.first_error, first_fatal=self.first_fatal, tool_error=self.tool_error,
                capture_truncated=self.capture_truncated, closed=self._closed, captured_bytes=self._bytes,
                coverage='Selected lifecycle/kernel records plus rolling256 callback windows; sort/deduplicate by seq; not full trace')

    def close(self):
        if self._closed:
            return self.summary()
        # NEVER hold callback lock around CUPTI control calls: they may wait for callbacks.
        failures = []
        if self._handle is not None:
            if self._enabled:
                try:
                    rc = self._backend.enable_domain(self._handle, 0)
                    if rc:
                        failures.append('disable_domain='+str(rc))
                except BaseException as exc:
                    failures.append('disable_domain_exception='+repr(exc)[:512])
            try:
                rc = self._backend.unsubscribe(self._handle)
                if rc:
                    failures.append('unsubscribe='+str(rc))
                else:
                    self._handle = None
            except BaseException as exc:
                failures.append('unsubscribe_exception='+repr(exc)[:512])
            self._enabled = False
        with self._lock:
            if failures:
                self._tool_failure(CaptureError(';'.join(failures)))
            try:
                self._flush_ring()
                self._closed = True
                self._write(dict(event='callback_coverage_end', wall_seconds=time.time(),
                    monotonic_seconds=time.monotonic(), unsubscribe_completed=self._handle is None,
                    later_app_close_coverage='NOT_COVERED_BY_CUPTI; driver log remains independent'))
                self._write(dict(event='capture_stop', wall_seconds=time.time(), monotonic_seconds=time.monotonic(),
                    summary=self.summary(), subscription_close_errors=failures), final=True)
            except BaseException as exc:
                failures.append('capture_close_write='+repr(exc)[:512])
                self._tool_failure(exc)
            finally:
                self._closed = True
                self._stream.close()
        if self._handle is None:
            _ACTIVE_CAPTURES.discard(self)
        # Keep library and callback references on this object even after unsubscribe.
        if failures:
            raise CaptureError('CUPTI close failed: '+';'.join(failures))
        return self.summary()


def start_capture(output_dir, supplement):
    return Capture(output_dir, supplement)

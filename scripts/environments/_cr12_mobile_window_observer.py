"""Task-local, read-only Win32 observation of caller-supplied owned PIDs.

No window titles, class names, desktop pixels, setters, hooks or target code.
The caller owns polling, process ownership and budgets. Polls are not window
creation events and cannot establish a HWND-to-swapchain association.
"""
from __future__ import annotations

import copy
import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import time


class MONITORINFO(ct.Structure):
    _fields_ = [('cbSize', wt.DWORD), ('rcMonitor', wt.RECT),
                ('rcWork', wt.RECT), ('dwFlags', wt.DWORD)]


def _unknown(reason, *, error=None):
    result = {'status': 'UNKNOWN', 'value': None, 'reason': str(reason)}
    if error is not None:
        result['error'] = {'type': type(error).__name__, 'message': str(error)[:320],
                           'winerror': getattr(error, 'winerror', None)}
    return result


def _observed(call):
    try:
        return {'status': 'OK', 'value': call()}
    except Exception as exc:
        return _unknown('Read-only API did not supply a value', error=exc)


def _handle(value):
    return None if not value else hex(int(value))


def _rect(rect):
    values = [int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)]
    return {'rect': values, 'width': values[2]-values[0], 'height': values[3]-values[1]}


class WindowsWindowAPI:
    """Only getter/enumeration calls. No DPI context modification is performed."""
    MAX_IDENTITY_PROBES = 16384
    MAX_OWNED_WINDOWS = 256

    def __init__(self):
        if os.name != 'nt':
            raise OSError('Win32 observation is unavailable on this platform')
        self.user = ct.WinDLL('user32', use_last_error=True)
        self.kernel = ct.WinDLL('kernel32', use_last_error=True)
        try:
            self.shcore = ct.WinDLL('shcore', use_last_error=True)
        except OSError:
            self.shcore = None
        self.callback_type = ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        self._bind(self.user, 'EnumWindows', [self.callback_type, wt.LPARAM], wt.BOOL)
        self._bind(self.user, 'EnumChildWindows', [wt.HWND, self.callback_type, wt.LPARAM], wt.BOOL)
        self._bind(self.user, 'GetWindowThreadProcessId', [wt.HWND, ct.POINTER(wt.DWORD)], wt.DWORD)
        for name in ('GetWindowRect', 'GetClientRect'):
            self._bind(self.user, name, [wt.HWND, ct.POINTER(wt.RECT)], wt.BOOL)
        for name in ('IsWindowVisible', 'IsIconic', 'IsZoomed'):
            self._bind(self.user, name, [wt.HWND], wt.BOOL)
        self._bind(self.user, 'GetParent', [wt.HWND], wt.HWND)
        self._bind(self.user, 'GetAncestor', [wt.HWND, wt.UINT], wt.HWND)
        self._bind(self.user, 'MonitorFromWindow', [wt.HWND, wt.DWORD], wt.HANDLE)
        self._bind(self.user, 'GetMonitorInfoW', [wt.HANDLE, ct.POINTER(MONITORINFO)], wt.BOOL)
        self._bind(self.user, 'GetWindowDpiAwarenessContext', [wt.HWND], ct.c_void_p, optional=True)
        self._bind(self.user, 'GetDpiForWindow', [wt.HWND], wt.UINT, optional=True)
        self._bind(self.user, 'GetThreadDpiAwarenessContext', [], ct.c_void_p, optional=True)
        self._bind(self.user, 'GetAwarenessFromDpiAwarenessContext', [ct.c_void_p], ct.c_int, optional=True)
        self._bind(self.kernel, 'GetCurrentThreadId', [], wt.DWORD)
        self._bind(self.kernel, 'ProcessIdToSessionId', [wt.DWORD, ct.POINTER(wt.DWORD)], wt.BOOL)
        self._bind(self.kernel, 'OpenProcess', [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE)
        self._bind(self.kernel, 'CloseHandle', [wt.HANDLE], wt.BOOL)
        self._bind(self.kernel, 'GetProcessTimes', [wt.HANDLE]+[ct.POINTER(wt.FILETIME)]*4, wt.BOOL)
        if self.shcore is not None:
            self._bind(self.shcore, 'GetProcessDpiAwareness', [wt.HANDLE, ct.POINTER(ct.c_int)], ct.c_long, optional=True)

    @staticmethod
    def _bind(library, name, arguments, result, optional=False):
        try:
            function = getattr(library, name)
        except AttributeError:
            if optional:
                return
            raise
        function.argtypes, function.restype = arguments, result

    @staticmethod
    def _require(value):
        if not value:
            raise ct.WinError(ct.get_last_error())
        return value

    def identity(self, hwnd):
        pid = wt.DWORD()
        tid = int(self._require(self.user.GetWindowThreadProcessId(hwnd, ct.byref(pid))))
        if not pid.value:
            raise ValueError('Window PID is unavailable')
        return int(pid.value), tid

    def enumerate_owned(self, pids):
        rows, seen, errors = [], set(), []
        probe_count, truncated = 0, False

        def probe(hwnd, kind):
            nonlocal probe_count, truncated
            if probe_count >= self.MAX_IDENTITY_PROBES or len(rows) >= self.MAX_OWNED_WINDOWS:
                truncated = True
                return False
            probe_count += 1
            try:
                pid, tid = self.identity(hwnd)
            except Exception:
                # Races in unrelated windows must not leak their details.
                return True
            if pid in pids and int(hwnd) not in seen:
                seen.add(int(hwnd))
                rows.append({'hwnd': int(hwnd), 'pid': pid, 'tid': tid, 'enumeration_kind': kind})
            return True

        def child(hwnd, _data):
            try:
                return int(probe(hwnd, 'child'))
            except Exception as exc:
                errors.append(type(exc).__name__)
                return 0

        child_callback = self.callback_type(child)

        def top(hwnd, _data):
            try:
                if not probe(hwnd, 'top_level'):
                    return 0
                # Identity-only probes discover owned children even if their
                # top-level parent belongs to another process. No foreign
                # title, class, rectangle, state or DPI is queried.
                self.user.EnumChildWindows(hwnd, child_callback, 0)
                return int(not truncated and not errors)
            except Exception as exc:
                errors.append(type(exc).__name__)
                return 0

        top_callback = self.callback_type(top)  # Strong refs span synchronous callbacks.
        success = self.user.EnumWindows(top_callback, 0)
        if not success and not truncated and not errors:
            self._require(success)
        return {'status': 'UNKNOWN' if truncated or errors else 'OK', 'windows': rows,
                'truncated': truncated, 'callback_errors': errors,
                'scope': 'EnumWindows current desktop plus descendants; message-only/other desktops not covered'}

    def _awareness(self, context):
        if not context:
            raise ValueError('No DPI awareness context')
        value = int(self.user.GetAwarenessFromDpiAwarenessContext(context))
        if value not in (0, 1, 2):
            raise ValueError('Invalid DPI awareness enum')
        return {'context': _handle(context), 'awareness': value,
                'name': ('unaware', 'system_aware', 'per_monitor_aware')[value]}

    def observer_context(self):
        return {'pid': os.getpid(), 'thread_id': int(self.kernel.GetCurrentThreadId()),
                'thread_dpi': _observed(lambda: self._awareness(self.user.GetThreadDpiAwarenessContext())),
                'scope': 'observer current thread only; never a target-thread value'}

    def process(self, pid):
        def session():
            value = wt.DWORD()
            self._require(self.kernel.ProcessIdToSessionId(pid, ct.byref(value)))
            return int(value.value)
        row = {'pid': pid, 'session_id': _observed(session)}
        handle = self.kernel.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION only.
        if not handle:
            error = ct.WinError(ct.get_last_error())
            row.update(creation_filetime=_unknown('Process query handle unavailable', error=error),
                       process_dpi_awareness=_unknown('Process query handle unavailable', error=error))
            return row
        try:
            def birth():
                values = [wt.FILETIME() for _ in range(4)]
                self._require(self.kernel.GetProcessTimes(handle, *[ct.byref(v) for v in values]))
                return (int(values[0].dwHighDateTime)<<32)|int(values[0].dwLowDateTime)
            def awareness():
                if self.shcore is None:
                    raise LookupError('GetProcessDpiAwareness is unavailable')
                value = ct.c_int()
                result = int(self.shcore.GetProcessDpiAwareness(handle, ct.byref(value)))
                if result != 0 or value.value not in (0, 1, 2):
                    raise OSError('GetProcessDpiAwareness HRESULT='+hex(result & 0xffffffff))
                return {'awareness': int(value.value),
                        'scope': 'specified process API result; does not recover a remote thread current context'}
            row.update(creation_filetime=_observed(birth), process_dpi_awareness=_observed(awareness))
        finally:
            self.kernel.CloseHandle(handle)  # Only our OpenProcess handle is closed.
        return row

    def window(self, hwnd):
        def rectangle(api):
            rect = wt.RECT()
            self._require(getattr(self.user, api)(hwnd, ct.byref(rect)))
            return _rect(rect)
        def monitor():
            handle = self.user.MonitorFromWindow(hwnd, 0)  # NULL when no associated monitor.
            if not handle:
                raise LookupError('No associated monitor returned')
            info = MONITORINFO(); info.cbSize = ct.sizeof(info)
            self._require(self.user.GetMonitorInfoW(handle, ct.byref(info)))
            return {'handle': _handle(handle), 'monitor_rect': _rect(info.rcMonitor),
                    'work_rect': _rect(info.rcWork), 'primary': bool(info.dwFlags & 1)}
        def dpi():
            value = int(self.user.GetDpiForWindow(hwnd))
            if value <= 0:
                raise ValueError('GetDpiForWindow supplied zero')
            return value
        return {
            'window_rect': _observed(lambda: rectangle('GetWindowRect')),
            'client_rect': _observed(lambda: rectangle('GetClientRect')),
            'visible': _observed(lambda: bool(self.user.IsWindowVisible(hwnd))),
            'iconic': _observed(lambda: bool(self.user.IsIconic(hwnd))),
            'zoomed': _observed(lambda: bool(self.user.IsZoomed(hwnd))),
            'parent_or_owner': _observed(lambda: _handle(self.user.GetParent(hwnd))),
            'ancestor_parent': _observed(lambda: _handle(self.user.GetAncestor(hwnd, 1))),
            'ancestor_root': _observed(lambda: _handle(self.user.GetAncestor(hwnd, 2))),
            'ancestor_root_owner': _observed(lambda: _handle(self.user.GetAncestor(hwnd, 3))),
            'monitor': _observed(monitor),
            'window_dpi_context': _observed(lambda: self._awareness(self.user.GetWindowDpiAwarenessContext(hwnd))),
            'window_dpi': _observed(dpi),
            'remote_thread_current_dpi': _unknown('No remote-thread getter; window context is not a live thread query')}


class OwnedWindowObserver:
    """One exclusive JSONL; caller invokes collect in its existing budget loop."""
    def __init__(self, path, *, attempt_id, api=None, wall_clock=time.time, monotonic_clock=time.monotonic):
        if not isinstance(attempt_id, str) or not attempt_id or len(attempt_id)>128:
            raise ValueError('Nonempty bounded attempt_id required')
        self.path, self.attempt_id = Path(path), attempt_id
        if not self.path.parent.is_dir():
            raise ValueError('Observer requires an existing attempt directory')
        self.wall_clock, self.monotonic_clock = wall_clock, monotonic_clock
        self.api_error = None
        try:
            self.api = WindowsWindowAPI() if api is None else api
        except Exception as exc:
            self.api = None
            self.api_error = _unknown('Win32 observer unavailable', error=exc)
        with self.path.open('x', encoding='utf-8'):
            pass
        self.polls = self.records = self.maximum_windows = 0
        self._signature = self._last_write = self._last_sample = None
        self._present = {}
        self._previous_poll = None

    def collect(self, target_pids, stage, *, target_pid=None, force=False):
        supplied = tuple(target_pids)
        if any(type(pid) is not int or pid<=0 for pid in supplied):
            raise ValueError('Only explicit positive integer owned PIDs are accepted')
        pids = tuple(sorted(set(supplied)))
        if target_pid is not None and (type(target_pid) is not int or target_pid<=0):
            raise ValueError('target_pid is None or a positive integer')
        if not isinstance(stage, str) or not stage or len(stage)>128 or type(force) is not bool:
            raise ValueError('Bounded stage and boolean force required')
        wall, mono = float(self.wall_clock()), float(self.monotonic_clock())
        if not math.isfinite(wall) or not math.isfinite(mono):
            raise ValueError('Finite clocks required')
        self.polls += 1
        windows, processes, present = [], [], {}
        observer = _unknown('Observer API unavailable')
        enumeration = {'status': 'UNKNOWN', 'windows': [], 'reason': 'Win32 API unavailable'}
        if self.api is not None:
            observer = _observed(self.api.observer_context)
            for pid in pids:
                record = _observed(lambda pid=pid: self.api.process(pid))
                processes.append({'pid': pid, 'observed': record})
            if pids:
                try:
                    enumeration = self.api.enumerate_owned(set(pids))
                except Exception as exc:
                    enumeration = {'status': 'UNKNOWN', 'windows': [], 'error': _unknown('Enumeration failed', error=exc)}
            else:
                enumeration = {'status': 'OK', 'windows': [], 'reason': 'No currently owned PIDs supplied; no enumeration performed'}
            process_by_pid = {p['pid']: p['observed'] for p in processes}
            for item in enumeration.get('windows', []):
                if item['pid'] not in pids:
                    continue  # Defensive filtering also applies to injected readers.
                hwnd, pid, tid = item['hwnd'], item['pid'], item['tid']
                row = {'hwnd': _handle(hwnd), 'pid': pid, 'thread_id': tid,
                       'enumeration_kind': item['enumeration_kind'], 'status': 'UNKNOWN'}
                try:
                    if self.api.identity(hwnd) != (pid, tid):
                        raise RuntimeError('Window identity changed before detail read')
                    details = self.api.window(hwnd)
                    if self.api.identity(hwnd) != (pid, tid):
                        raise RuntimeError('Window identity changed during detail read; details discarded')
                    process = process_by_pid[pid]
                    birth = (process['value'].get('creation_filetime', {}) if process['status']=='OK' else {})
                    born = birth.get('value') if birth.get('status')=='OK' else 'UNKNOWN_sample_'+str(self.polls)
                    key = (pid, born, hwnd, tid)
                    first = self._present.get(key, {'wall_time_s': wall, 'monotonic_s': mono,
                        'previous_poll_wall_time_s': self._previous_poll})
                    present[key] = first
                    row.update(status='OK', details=details, process_creation_filetime=born,
                        first_seen=first, window_creation_time='UNKNOWN',
                        first_seen_semantics='first observed in this contiguous sighting; not a native creation event',
                        swapchain_association='UNKNOWN')
                except Exception as exc:
                    row['error'] = _unknown('Unstable or unavailable window identity; no mixed detail record retained', error=exc)
                windows.append(row)
        self._present = present
        self._previous_poll = wall
        self.maximum_windows = max(self.maximum_windows, len(windows))
        sample = {'schema': 'cr12_mobile_owned_window_observer_v1', 'attempt_id': self.attempt_id,
            'observer_pid': os.getpid(), 'sample_index': self.polls,
            'wall_time_s': wall, 'utc_time': datetime.fromtimestamp(wall,timezone.utc).isoformat(),
            'monotonic_s': mono, 'stage': stage, 'owned_pids': list(pids), 'target_pid': target_pid,
            'target_pid_in_owned_snapshot': target_pid in pids if target_pid is not None else False,
            'observer_context': observer, 'processes': processes, 'windows': windows,
            'window_observation': ('OWNED_WINDOWS_OBSERVED' if windows else
                'NO_OWNED_WINDOWS_OBSERVED' if enumeration['status']=='OK' else 'UNKNOWN'),
            'enumeration': {k:v for k,v in enumeration.items() if k!='windows'}, 'api_error': self.api_error,
            'semantics': {'read_only': True, 'window_creation_events_captured': False,
                'sampling_atomic': False, 'swapchain_association': 'UNKNOWN',
                'rect_units': 'Win32 screen/client coordinates in unchanged observer DPI context; outer rect can be DPI-virtualized and include invisible borders; not renderer pixels',
                'window_dpi': 'GetDpiForWindow depends on that window awareness; not raw monitor hardware DPI',
                'dpi_context': 'window context belongs to HWND; observer context belongs to caller; remote current thread context UNKNOWN',
                'privacy': 'No titles/classes/pixels; non-owned windows receive PID identity probes only'}}
        signature = json.dumps({k:v for k,v in sample.items() if k not in
            ('sample_index','wall_time_s','utc_time','monotonic_s')},sort_keys=True,allow_nan=False)
        changed = signature != self._signature
        wrote = force or changed or self._last_write is None or mono-self._last_write>=5.
        if wrote:
            sample['record_reason'] = 'forced' if force else 'changed' if changed else 'heartbeat'
            with self.path.open('a', encoding='utf-8', newline='\n') as stream:
                stream.write(json.dumps(sample,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
                stream.flush()
            self.records += 1
            self._last_write, self._signature = mono, signature
        self._last_sample = sample
        return {'sample_index': self.polls, 'record_written': wrote, 'record_count': self.records,
                'window_observation': sample['window_observation'], 'window_count': len(windows),
                'enumeration_status': enumeration['status']}

    def summary(self):
        return {'path': str(self.path), 'attempt_id': self.attempt_id, 'poll_count': self.polls,
                'record_count': self.records, 'maximum_observed_windows': self.maximum_windows,
                'last_window_observation': None if self._last_sample is None else self._last_sample['window_observation'],
                'last_wall_time_s': None if self._last_sample is None else self._last_sample['wall_time_s'],
                'last_monotonic_s': None if self._last_sample is None else self._last_sample['monotonic_s'],
                'last_stage': None if self._last_sample is None else self._last_sample['stage'],
                'api_error': copy.deepcopy(self.api_error), 'read_only': True,
                'window_creation_time': 'UNKNOWN', 'swapchain_association': 'UNKNOWN'}


Observer = OwnedWindowObserver

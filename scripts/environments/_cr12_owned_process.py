"""Owned Windows processes and read-only startup evidence; no runtime imports.

Selected accepted helpers copied into normal source; historical entry points,
authorization logic and dated module loaders are deliberately not imported.
"""
from __future__ import annotations
import ast
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
ENV_PREFIX = Path('C:/isaacenvs/isaac45_harl')
CONDA = 'D:/miniconda3/Scripts/conda.exe'
SOURCE_CONFIG = ENV_PREFIX/'Lib/site-packages/omni/data/Kit/Isaac-Sim/4.5/user.config.json'
USD = ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd'
KIT_LOG_ROOT = ENV_PREFIX/'Lib/site-packages/omni/logs/Kit'
RESERVED_OUTPUTS = ('command.json','console.log','result.json','supervisor_result.json','config_runtime_summary.json')
PREFIX = b'[RUNTIME_CHECK] '
OVERRIDES = {'PYTHONUTF8':'1','HEADLESS':'0','ENABLE_CAMERAS':'1','LIVESTREAM':'0','XR':'0'}
STARTUP_DIAGNOSTICS = dict(enabled=True,schema='cr12_mobile_startup_diagnostics_v1',trace='startup_diagnostics.jsonl',
    settings_observer='already_loaded_carb_settings_read_only',window_observer='owned_pid_win32_read_only')


def owned_process_metadata(job, handle, *, image_path=None, parent_pid=None,
                           creation_filetime=None):
    """Opt-in read-only enrichment through an already-owned process handle.

    Never opens/enumerates a process or loads another DLL.  Class 60 is the
    native ProcessCommandLineInformation declaration in System Informer phnt;
    it is not a Microsoft stable public contract. Unsupported/access-denied
    queries remain UNKNOWN. No PEB read, remote-memory read or role inference.
    """
    row = dict(schema='cr12_owned_handle_metadata_v1', image_path=image_path or 'UNKNOWN',
        parent_pid=parent_pid if parent_pid is not None else 'UNKNOWN',
        creation_filetime=creation_filetime if creation_filetime is not None else 'UNKNOWN',
        command_line='UNKNOWN', image_sha256='UNKNOWN', publisher='UNKNOWN', purpose='UNKNOWN',
        same_attempt_job=False, evidence=[], errors=[])
    kernel = job.kernel
    belongs = wintypes.BOOL()
    if not kernel.IsProcessInJob(handle, job.handle, ctypes.byref(belongs)) or not belongs.value:
        row['errors'].append('Already-held handle is not confirmed in this attempt Job')
        return row
    row['same_attempt_job'] = True
    row['evidence'].append('IsProcessInJob on already-held handle')
    if image_path is None:
        try:
            query = kernel.QueryFullProcessImageNameW
            query.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
            query.restype = wintypes.BOOL
            buffer = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(buffer))
            if not query(handle, 0, buffer, ctypes.byref(length)):
                raise OSError('QueryFullProcessImageNameW failed: '+str(ctypes.get_last_error()))
            row['image_path'] = buffer.value
            row['evidence'].append('QueryFullProcessImageNameW on already-held handle')
        except BaseException as exc:
            row['errors'].append(type(exc).__name__+': '+str(exc))
    if row['image_path'] != 'UNKNOWN':
        try:
            path = Path(row['image_path'])
            before = path.stat()
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise OSError('Image bytes changed during SHA read')
            row.update(image_sha256=digest, image_size=after.st_size, image_mtime_ns=after.st_mtime_ns)
            row['evidence'].append('Image file SHA256; not an Authenticode publisher verification')
        except BaseException as exc:
            row['errors'].append(type(exc).__name__+': '+str(exc))
    try:
        class UnicodeString(ctypes.Structure):
            _fields_ = [('Length', ctypes.c_uint16), ('MaximumLength', ctypes.c_uint16),
                        ('Buffer', ctypes.c_void_p)]
        query = job.ntdll.NtQueryInformationProcess
        query.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
                          ctypes.POINTER(ctypes.c_uint32)]
        query.restype = ctypes.c_int32
        length = ctypes.c_uint32()
        status = int(query(handle, 60, None, 0, ctypes.byref(length)))
        row['command_line_size_status'] = f'0x{status & 0xffffffff:08x}'
        if status & 0xffffffff not in (0xc0000004, 0xc0000023, 0) or not (
                ctypes.sizeof(UnicodeString) <= length.value <= 131072):
            raise OSError('Native command-line size unavailable or outside bounded buffer')
        buffer = ctypes.create_string_buffer(length.value)
        returned = ctypes.c_uint32()
        status = int(query(handle, 60, buffer, len(buffer), ctypes.byref(returned)))
        row['command_line_status'] = f'0x{status & 0xffffffff:08x}'
        if status & 0x80000000 or not (ctypes.sizeof(UnicodeString) <= returned.value <= len(buffer)):
            raise OSError('Native command-line query failed or returned invalid length')
        value = UnicodeString.from_buffer(buffer)
        address = int(value.Buffer or 0)
        start = ctypes.addressof(buffer)
        if (value.Length % 2 or value.Length > value.MaximumLength
                or not start+ctypes.sizeof(UnicodeString) <= address <= start+returned.value
                or address+value.Length > start+returned.value):
            raise OSError('Native command-line UNICODE_STRING is outside returned buffer')
        row['command_line'] = ctypes.string_at(address, value.Length).decode('utf-16-le')
        row['evidence'].append('NtQueryInformationProcess(ProcessCommandLineInformation=60), bounded local result')
    except BaseException as exc:
        row['errors'].append(type(exc).__name__+': '+str(exc))
    return row

# Source logs/scan_assignment/20261008_cr12_dual_gui_startup/repro/supervise_cr12_dual_gui_startup.py sha256=b2a08cf0d6cfe5860bd2f1eb284a4cd4e1fbef91b6310fe4cb2ffd883d93bd25
# Source logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py sha256=d06527270573c2d5b3072168d6a5b21008dd0d54eb4ec8b22fb0f0475e1d5be5
# Source scripts/environments/supervise_cr12_mobile_base_scan.py sha256=f311299bc41a94445fb0c790d6d9371d5ca6a9f366015029b0727f7bcf185e89
# Source scripts/environments/supervise_cr12_transport_envelope_hold.py sha256=1ee4328fcc8d9d68092c5582a48606b53d3b5099637582bd39f883a99286c8d9

NATIVE_FAULT = re.compile(
    r"CUDA error|cudaError[A-Z]|illegal memory access|device[ _-](?:lost|removed)|"
    r"0xc0000005|access violation|out of (?:GPU |CUDA )?memory|"
    r"\[(?:Error|Fatal)\].*\[(?:omni\.physx|gpu\.|carb\.graphics|rtx\.)",
    re.IGNORECASE,
)

EXACT_AUDIO_INFO = re.compile(
    r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[[\d,]+ms\] '
    r'\[Info\] \[carb\.audio\.notify\] audio device notification DEVICE_REMOVED '
    r'\{device = 0x[0-9a-fA-F]+, direction = playback, context = [0-9a-fA-F]+\}')

def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")

def check_input_desktop() -> dict:
    """Read-only check; never switch desktops or substitute a headless launch."""
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    user.CloseDesktop.restype = wintypes.BOOL
    desktop = user.OpenInputDesktop(0, False, 0x0001)  # DESKTOP_READOBJECTS
    if not desktop:
        return {"input_desktop_opened": False, "winerror": ctypes.get_last_error()}
    user.CloseDesktop(desktop)
    return {"input_desktop_opened": True, "winerror": None}

class WindowsJob:
    """Handle-scoped ownership and cleanup; breakaway is deliberately disabled."""

    def __init__(self) -> None:
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.ntdll = ctypes.WinDLL("ntdll")
        self._configure_signatures()
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())

        class BasicLimits(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IoCounters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_ulonglong) for name in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
            )]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BasicLimits), ("IoInfo", IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        limits = ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x00002000  # KILL_ON_JOB_CLOSE
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def _configure_signatures(self) -> None:
        signatures = {
            "CreateJobObjectW": ([ctypes.c_void_p, wintypes.LPCWSTR], wintypes.HANDLE),
            "SetInformationJobObject": ([wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD], wintypes.BOOL),
            "QueryInformationJobObject": ([wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p], wintypes.BOOL),
            "AssignProcessToJobObject": ([wintypes.HANDLE, wintypes.HANDLE], wintypes.BOOL),
            "IsProcessInJob": ([wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)], wintypes.BOOL),
            "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
            "GetExitCodeProcess": ([wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
            "TerminateJobObject": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
            "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
        }
        for name, (args, result) in signatures.items():
            function = getattr(self.kernel, name)
            function.argtypes, function.restype = args, result
        self.ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
        self.ntdll.NtResumeProcess.restype = ctypes.c_long

    def assign(self, process: subprocess.Popen) -> None:
        if not self.kernel.AssignProcessToJobObject(self.handle, wintypes.HANDLE(int(process._handle))):
            raise ctypes.WinError(ctypes.get_last_error())

    def resume(self, process: subprocess.Popen) -> None:
        status = self.ntdll.NtResumeProcess(wintypes.HANDLE(int(process._handle)))
        if status < 0:
            raise OSError(f"NtResumeProcess failed: NTSTATUS=0x{status & 0xffffffff:08x}")

    def pids(self) -> list[int]:
        capacity = 32
        while capacity <= 65536:
            class PidList(ctypes.Structure):
                _fields_ = [
                    ("NumberOfAssignedProcesses", wintypes.DWORD),
                    ("NumberOfProcessIdsInList", wintypes.DWORD),
                    ("ProcessIdList", ctypes.c_size_t * capacity),
                ]
            data = PidList()
            if self.kernel.QueryInformationJobObject(self.handle, 3, ctypes.byref(data), ctypes.sizeof(data), None):
                return [int(data.ProcessIdList[i]) for i in range(data.NumberOfProcessIdsInList)]
            error = ctypes.get_last_error()
            if error != 234:  # ERROR_MORE_DATA
                raise ctypes.WinError(error)
            capacity = max(capacity * 2, data.NumberOfAssignedProcesses)
        raise RuntimeError("Unexpectedly large owned process tree")

    def open_owned_process(self, pid: int):
        handle = self.kernel.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        belongs = wintypes.BOOL()
        if not self.kernel.IsProcessInJob(handle, self.handle, ctypes.byref(belongs)) or not belongs.value:
            self.kernel.CloseHandle(handle)
            raise RuntimeError(f"PID {pid} is not confirmed in this attempt's Job Object")
        return handle

    def exit_code(self, handle) -> int:
        value = wintypes.DWORD()
        if not self.kernel.GetExitCodeProcess(handle, ctypes.byref(value)):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(value.value)

    def terminate(self) -> None:
        if not self.kernel.TerminateJobObject(self.handle, 124):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self) -> None:
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None

def drain_output(pipe, console_path: Path, messages: queue.Queue) -> None:
    """Preserve bytes promptly, even when an output line is incomplete."""
    pending = b""
    try:
        with console_path.open("xb", buffering=0) as console:
            while True:
                chunk = os.read(pipe.fileno(), 65536)
                if not chunk:
                    break
                console.write(chunk)
                pending += chunk
                lines = pending.split(b"\n")
                pending = lines.pop()
                for line in lines:
                    if line.startswith(PREFIX):
                        try:
                            event = json.loads(line[len(PREFIX):].decode("utf-8"))
                            if not isinstance(event, dict):
                                raise ValueError("event must be an object")
                            stage = event.get("stage", event.get("event"))
                            if not isinstance(stage, str) or not stage:
                                raise ValueError("event must contain a stage/event string")
                            if "stage" in event and "event" in event and event["stage"] != event["event"]:
                                raise ValueError("event and stage disagree")
                            event["stage"] = stage
                            messages.put(("event", event, now(), time.monotonic()))
                        except (UnicodeError, ValueError) as error:
                            messages.put(("error", f"Invalid runtime event: {error}", now(), time.monotonic()))
                if len(pending) > 1024 * 1024:
                    messages.put(("error", "Console line exceeds 1 MiB; bytes remain saved", now(), time.monotonic()))
                    pending = b""
            if pending.startswith(PREFIX):
                messages.put(("error", "Runtime event missing its terminating newline", now(), time.monotonic()))
    except BaseException as error:
        messages.put(("error", f"Console drain failed: {error!r}", now(), time.monotonic()))
    finally:
        pipe.close()
        messages.put(("eof", None, now(), time.monotonic()))

def read_entry_result(attempt: Path) -> tuple[dict | None, str | None]:
    try:
        value = json.loads((attempt / "result.json").read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Entry result is not an object")
        return value, None
    except (OSError, ValueError) as error:
        return None, f"{type(error).__name__}: {error}"

def console_evidence(attempt: Path) -> dict:
    """Parse only this attempt's console; no directory or latest-file discovery."""
    output = {"logging_paths": [], "starting_kit_argv": None, "passing_kit_argv": None,
              "final_kit_argv": None, "startup_final_kit_args": None, "loaded_user_configs": [],
              "native_window_sizes": [], "parse_errors": []}
    console = attempt / "console.log"
    if not console.is_file():
        return output
    list_prefixes = {"Starting kit application with the following args:": "starting_kit_argv",
                     "Passing the following args to the base kit application:": "passing_kit_argv"}
    with console.open("r", encoding="utf-8", errors="replace") as stream:
        for number, line in enumerate(stream, 1):
            logging = re.search(r"Logging to file:\s*(.+?)\s*$", line)
            if logging:
                value = logging.group(1).strip().strip("'\"")
                if value not in output["logging_paths"]:
                    output["logging_paths"].append(value)
            loaded = re.search(r"Loading user config located at:\s*['\"]([^'\"]+)['\"]", line)
            if loaded and loaded.group(1) not in output["loaded_user_configs"]:
                output["loaded_user_configs"].append(loaded.group(1))
            window = re.search(r"Created window:\s*width\s*=\s*(\d+)\s*,\s*height\s*=\s*(\d+)", line, re.I)
            if window:
                output["native_window_sizes"].append({"line": number, "width": int(window[1]),
                                                      "height": int(window[2]), "source": "omni.appwindow Created window"})
            for prefix, key in list_prefixes.items():
                if line.startswith(prefix):
                    try:
                        value = ast.literal_eval(line[len(prefix):].strip())
                        if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
                            raise ValueError("Kit argv is not a string list")
                        if output[key] is not None:
                            raise ValueError("Repeated Kit argv line")
                        output[key] = value
                    except (ValueError, SyntaxError) as error:
                        output["parse_errors"].append({"line": number, "error": str(error)})
            if line.startswith(PREFIX.decode("ascii")):
                try:
                    item = json.loads(line[len(PREFIX):])
                    if item.get("event", item.get("stage")) == "startup_prepared":
                        output["startup_final_kit_args"] = item.get("final_kit_args")
                except (ValueError, TypeError, AttributeError):
                    pass  # Live event drain records the primary malformed-event failure.
    if output["starting_kit_argv"] is not None and output["passing_kit_argv"] is not None:
        output["final_kit_argv"] = output["starting_kit_argv"] + output["passing_kit_argv"]
    return output

def copy_same_run_kit_log(result: dict, attempt: Path, started_epoch: float | None) -> dict:
    """Use app_ready, or the unique Logging-to-file path in this attempt's console."""
    event = result.get("app_ready_event") or {}
    value = event.get("kit_log_file", event.get("kit_log_path"))
    origin = "app_ready"
    if not value:
        candidates = result.get("console_evidence", {}).get("logging_paths", [])
        value = candidates[0] if len(candidates) == 1 else None
        origin = "unique_same_console_logging_path"
    record = {"status": "NOT_COPIED", "source": value, "path_origin": origin,
              "actual_graphics_api": "UNKNOWN"}
    if not value or started_epoch is None or result["all_owned_processes_exited"] is not True:
        record["reason"] = "No unique same-run log path or no confirmed complete process cleanup"
        return record
    try:
        source = Path(value).resolve(strict=True)
        if not source.is_relative_to(KIT_LOG_ROOT.resolve()) or source.suffix.lower() != ".log":
            raise ValueError("Reported log is outside the authorized environment Kit log directory")
        stat = source.stat()
        if not (started_epoch - 2.0 <= stat.st_mtime <= time.time() + 2.0):
            raise ValueError("Reported log timestamp does not match this attempt")
        if source.name in RESERVED_OUTPUTS:
            raise ValueError("Reported log name conflicts with attempt output")
        destination = attempt / source.name
        matches = []
        with source.open("rb") as original, destination.open("xb") as copied:
            shutil.copyfileobj(original, copied)
        with destination.open("r", encoding="utf-8", errors="replace") as copied:
            for number, line in enumerate(copied, 1):
                if "Graphics API" in line:
                    matches.append({"line": number, "text": line.rstrip()})
        apis = set()
        for match in matches:
            if re.search(r"\b(D3D12|DX12)\b", match["text"], re.IGNORECASE):
                apis.add("D3D12")
            if re.search(r"\bVulkan\b", match["text"], re.IGNORECASE):
                apis.add("Vulkan")
        record.update(status="COPIED", destination=str(destination), matched_lines=matches,
                      source_mtime_ns=stat.st_mtime_ns,
                      actual_graphics_api=next(iter(apis)) if len(apis) == 1 else "UNKNOWN")
    except (OSError, ValueError, TypeError) as error:
        record["reason"] = f"{type(error).__name__}: {error}"
    return record

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def scan_native_faults(paths):
    """Exclude exact audio INFO before the real-fault example limit is applied.

    Count source-line occurrences, including a line repeated in console and Kit
    logs. Continue scanning after the fault limit so the harmless count remains
    accurate; repeated audio notices cannot consume the real-fault allowance.
    """
    excluded_count, excluded_examples, faults = 0, [], []
    for source in paths:
        source = Path(source)
        if not source.is_file():
            continue
        with source.open('r', encoding='utf-8', errors='replace') as stream:
            for number, line in enumerate(stream, 1):
                if not NATIVE_FAULT.search(line):
                    continue
                raw = line.rstrip()
                row = dict(path=str(source), line=number, text=raw[:1500])
                if EXACT_AUDIO_INFO.fullmatch(raw):
                    excluded_count += 1
                    if len(excluded_examples) < 20:
                        excluded_examples.append(row)
                elif len(faults) < 20:
                    faults.append(row)
    return (dict(count=excluded_count, count_basis='matching source-line occurrences; not deduplicated',
                 examples=excluded_examples, example_limit=20), faults)

def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Non-finite JSON: ' + value)
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                      object_pairs_hook=pairs, parse_constant=invalid)

def exclusive_json(path, value):
    """Never replace a reservation, process-creation fact, or immutable input."""
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())

def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)

def _norm(values):
    return math.sqrt(sum(x*x for x in values))

def observe_owned_windows(observer, active_pids, result, *, force=False):
    """Read only the current Job membership; diagnostic errors never change ownership."""
    if observer is None:
        return
    stage = ('closing' if 'app_close_begin' in result['stage_names'] else
             'app_ready' if 'app_ready' in result['stage_names'] else 'constructor_pending')
    try:
        observer.collect(list(active_pids), stage, target_pid=result['target_pid'], force=force)
        result['window_observer'] = observer.summary()
    except Exception as exc:
        result.setdefault('startup_observation_errors', []).append(repr(exc))

def startup_diagnostic_checks(result, attempt):
    """S is independent of physical A-D and successful process exit E."""
    checks = dict(ordered_same_target_milestones=False, actual_d3d12=False,
                  no_native_graphics_faults=False)
    report = dict(status='UNKNOWN', checks=checks, trace='startup_diagnostics.jsonl',
                  native_window_consumption_instant='UNKNOWN', error=None)
    try:
        rows = [json.loads(line) for line in (attempt/'startup_diagnostics.jsonl').read_text(
            encoding='utf-8-sig').splitlines() if line.strip()]
        pid = result['target_pid']
        valid = bool(rows and type(pid) is int and pid > 0 and all(
            row.get('schema') == STARTUP_DIAGNOSTICS['schema'] and row.get('pid') == pid
            and type(row.get('sequence')) is int and row['sequence'] == i
            and finite_number(row.get('monotonic_seconds')) for i,row in enumerate(rows)))
        milestones = [row.get('stage') for row in rows if row.get('event') == 'milestone']
        required = ('constructor_begin', 'constructor_return', 'app_ready')
        checks['ordered_same_target_milestones'] = bool(valid and all(milestones.count(s) == 1 for s in required)
            and [milestones.index(s) for s in required] == sorted(milestones.index(s) for s in required)
            and 'app_ready' in result.get('stage_names', []))
        checks['actual_d3d12'] = result.get('kit_log', {}).get('actual_graphics_api') == 'D3D12'
        scope = startup_native_fault_scope(result, attempt)
        report['native_fault_scope'] = scope
        checks['no_native_graphics_faults'] = scope['no_startup_faults']
        report['status'] = ('PASS' if all(value is True for value in checks.values()) else
                            'UNKNOWN' if any(value is None for value in checks.values()) else 'FAIL')
        report['milestones'] = milestones
        report['row_count'] = len(rows)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        report['error'] = repr(exc)
    return report

def startup_native_fault_scope(result, attempt):
    """A later physics fault cannot retrospectively erase constructor completion."""
    lines = (attempt/'console.log').read_text(encoding='utf-8', errors='replace').splitlines()
    prefix = PREFIX.decode('ascii')
    ready = []
    faults = []
    for number,line in enumerate(lines, 1):
        if line.startswith(prefix):
            event = json.loads(line[len(prefix):])
            if event.get('stage', event.get('event')) == 'app_ready' and event.get('pid') == result['target_pid']:
                ready.append(number)
        if NATIVE_FAULT.search(line) and not EXACT_AUDIO_INFO.fullmatch(line):
            faults.append(dict(line=number,text=line[:1500]))
    boundary = ready[0] if len(ready) == 1 else None
    before = [row for row in faults if boundary is None or row['line'] < boundary]
    # A Kit-only fault has no proven position relative to the console boundary.
    unscoped = [row for row in result.get('native_fault_evidence', [])
                if row.get('text') not in {item['text'] for item in faults}]
    return dict(no_startup_faults=False if before else None if boundary is None or unscoped else True,
                app_ready_console_line=boundary, startup_console_faults=before,
                later_console_faults=[row for row in faults if boundary is not None and row['line'] > boundary],
                unscoped_native_faults=unscoped,
                scope='console prefix through same-target app_ready; unmatched Kit faults remain UNKNOWN')

def natural_exit_pass(result):
    return bool(type(result.get('conda_exit_code')) is int and type(result.get('target_exit_code')) is int
        and result.get('conda_exit_code') == result.get('target_exit_code') == 0
        and result.get('job_assigned') is True and result.get('process_resumed') is True
        and result.get('all_owned_processes_exited') is True and result.get('remaining_owned_pids') == []
        and result.get('console_drain_complete') is True and result.get('timed_out') is False
        and result.get('termination_requested') is False and result.get('supervisor_errors') == []
        and {'process_started', 'app_constructor_begin', 'app_ready', 'app_close_begin'}
            <= set(result.get('stage_names', [])))

def startup_recovery_pass(entry, result):
    """Same successful native-window candidate; no settings are changed here."""
    passed = False
    try:
        import _cr12_policy_startup_recovery as recovery
        expected = recovery.recovery_manifest()
        recovery.validate_manifest(result['startup_recovery'])
        row = entry['policy_startup_recovery']
        tokens = result['console_evidence']['final_kit_argv']
        passed = bool(row['passed'] is True and row['read_only'] is True
            and row['candidate'] == expected['candidate']
            and row['native_size'] == expected['expected_native_size']
            and row['native_maximized'] is False
            and json.dumps(row['composed_settings'], sort_keys=True, allow_nan=False)
                == json.dumps(expected['expected_settings'], sort_keys=True, allow_nan=False)
            and set(row['checks']) == set(expected['expected_settings']) | {'native_size_1440x900', 'native_not_maximized'}
            and all(value is True for value in row['checks'].values())
            and all(tokens.count(token) == 1
                and sum(value.startswith(token.split('=', 1)[0]+'=') for value in tokens) == 1
                for token in expected['kit_tokens'])
            and 'policy_startup_recovery_verified' in result['stage_names'])
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        pass
    return passed

def _number(value):
    return type(value) in (int,float) and math.isfinite(value)

def _vector(value,size):
    return isinstance(value,list) and len(value)==size and all(_number(v) for v in value)

def _close(left,right,tolerance=1e-7):
    return _vector(left,len(right)) and _vector(right,len(right)) and all(abs(a-b)<=tolerance for a,b in zip(left,right))


def _pose_error(a, b):
    """Stable quaternion angle; no small-angle acos cancellation."""
    if not _vector(a,7) or not _vector(b,7):
        raise ValueError('Finite xyz/wxyz poses required')
    if abs(_norm(a[3:])-1)>1e-5 or abs(_norm(b[3:])-1)>1e-5:
        raise ValueError('Unit quaternions required')
    aw,ax,ay,az=a[3:];bw,bx,by,bz=b[3:]
    relative=[-aw*bx+bw*ax-ay*bz+az*by,
              -aw*by+bw*ay-az*bx+ax*bz,
              -aw*bz+bw*az-ax*by+ay*bx]
    dot=aw*bw+ax*bx+ay*by+az*bz
    return _norm([x-y for x,y in zip(a[:3],b[:3])]),2*math.atan2(_norm(relative),abs(dot))

def envelope_row_valid(value,parts):
    """Check recorded geometry evidence, without re-running FK or enlarging the box."""
    try:
        from _cr12_transport_envelope_contract import candidate_manifest
        candidate=candidate_manifest();tol=candidate['numerical_tolerance_m']
        rows=value['parts_bounds_B']
        if not (value['input_status']=='VALID' and value['containment_status']=='CONSERVATIVE_CONTAINMENT_PASS'
                and value['contained'] is True and value['violations']==[]
                and len(rows)==10 and {r['part'] for r in rows}==set(parts)
                and sum(r['fixed'] is True for r in rows)==3):return False
        for row in rows:
            margin=0. if row['fixed'] is True else .02
            if type(row['fixed']) is not bool or row['internal_margin_m']!=margin:return False
            for key in ('lower','upper','remaining_lower_m','remaining_upper_m'):
                if not _vector(row[key],3):return False
            for i in range(3):
                if (row['lower'][i]>=row['upper'][i]
                    or row['lower'][i]<candidate['bounds_B_m']['lower'][i]+margin-tol
                    or row['upper'][i]>candidate['bounds_B_m']['upper'][i]-margin+tol
                    or row['remaining_lower_m'][i]<-tol or row['remaining_upper_m'][i]<-tol):return False
            if not _number(row['minimum_margin_m']) or row['minimum_margin_m']<-tol:return False
        return all(_number(value[k]) and value[k]>=-tol for k in ('minimum_fixed_margin_m','minimum_moving_margin_m'))
    except (KeyError,TypeError,ValueError,OverflowError):return False

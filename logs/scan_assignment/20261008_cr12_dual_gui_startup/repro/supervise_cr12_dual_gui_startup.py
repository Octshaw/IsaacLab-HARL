"""One bounded GUI startup experiment followed by the frozen dual lifecycle case.
Exactly one new task attempt; no retry, historical recovery, or simulator imports.
"""
from __future__ import annotations
import argparse
import ast
import copy
import hashlib
import importlib.util
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback

REPO_ROOT = Path(r"E:\Project\IsaacLab_HARL")
CONDA = r"D:\miniconda3\Scripts\conda.exe"
ENV_PREFIX = r"C:\isaacenvs\isaac45_harl"
ENTRY = "scripts/environments/run_cr12_dual_lifecycle_integration.py"
APPROVED_USD = REPO_ROOT / "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd"
OUTPUT_ROOT = REPO_ROOT / "logs/scan_assignment/20261008_cr12_dual_gui_startup"
SOURCE_CONFIG = Path(ENV_PREFIX) / "Lib/site-packages/omni/data/Kit/Isaac-Sim/4.5/user.config.json"
PREPARE_HELPER = OUTPUT_ROOT / "repro/prepare_private_user_config.py"
SUMMARY_NAME = "source_private_config_summary.json"
RESERVED_OUTPUTS = ("command.json", "console.log", "result.json", "supervisor_result.json", "config_runtime_summary.json")
TARGET_PATHS = {"/persistent/app/window/" + key for key in ("width", "height", "maximized")}
KIT_LOG_ROOT = Path(ENV_PREFIX) / "Lib/site-packages/omni/logs/Kit"
APP_LIMIT_SECONDS = 180.0
CASE_LIMITS = {
    'dual_normal_staggered': {'total_seconds': 480.0, 'host_transitions': 420, 'physics_steps': 5040},
}
PASS_LABEL = 'CR12_DUAL_ROBOT_LIFECYCLE_INTEGRATION_PASS'
PREFIX = b"[RUNTIME_CHECK] "
MODE_OVERRIDES = {"PYTHONUTF8":"1", "HEADLESS":"0", "ENABLE_CAMERAS":"1", "LIVESTREAM":"0", "XR":"0"}
DPI_TOKENS = ("--/app/window/scaleToMonitor=false", "--/app/window/dpiScaleOverride=1.0")

NATIVE_FAULT = re.compile(
    r"CUDA error|cudaError[A-Z]|illegal memory access|device[ _-](?:lost|removed)|"
    r"0xc0000005|access violation|out of (?:GPU |CUDA )?memory|"
    r"\[(?:Error|Fatal)\].*\[(?:omni\.physx|gpu\.|carb\.graphics|rtx\.)",
    re.IGNORECASE,
)

def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds")

def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_prepare_helper():
    """Only the task-owned pure-stdlib preparation helper is imported."""
    spec = importlib.util.spec_from_file_location("_cr12_private_config_supervisor_prepare", PREPARE_HELPER)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load private-config preparation helper")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build_command(attempt: Path, case: str) -> list[str]:
    if case not in CASE_LIMITS:
        raise ValueError("Unknown integration case")
    private = (attempt / "private_config/user.config.json").resolve()
    payload = " ".join(("--/app/userConfigPath=" + private.as_posix(), *DPI_TOKENS))
    command = [CONDA, "run", "--no-capture-output", "-p", ENV_PREFIX, "python", "-u", ENTRY,
               "--usd-path", str(APPROVED_USD), "--output-dir", str(attempt), "--device", "cuda:0",
               "--external-forces-every-iteration", "on", "--enable_cameras", "--info",
               "--integration-case", case, "--gui-startup-diagnostics", "--kit_args=" + payload]
    return command


def expected_kit_tokens(attempt: Path) -> list[str]:
    return ["--/app/userConfigPath=" + (attempt / "private_config/user.config.json").resolve().as_posix(),
            *DPI_TOKENS, "--/app/vulkan=false"]

def verify_ready_attempt(attempt: Path) -> None:
    if attempt.parent != OUTPUT_ROOT.resolve() or attempt.name != "attempt_01" or not attempt.is_dir():
        raise ValueError("Only this task's sole fresh attempt_01 is permitted")
    if any((attempt / name).exists() for name in RESERVED_OUTPUTS):
        raise ValueError("Attempt already contains runtime output; cannot overwrite or repeat it")
    for name in ("preflight.json", SUMMARY_NAME, "private_config/user.config.json"):
        if not (attempt / name).is_file():
            raise ValueError("Missing prepared input: " + name)
    if (attempt / "private_config/user.config.json").resolve().parent != (attempt / "private_config"):
        raise ValueError("Private config must resolve inside this attempt's private_config directory")

def same_snapshot(actual: dict, expected: dict) -> bool:
    keys = ("size", "mtime_ns", "sha256", "json_parse_ok", "three_values")
    return (Path(actual["path"]).resolve() == Path(expected["path"]).resolve()
            and all(actual.get(key) == expected.get(key) for key in keys))

def verify_pre_popen(attempt: Path) -> tuple[dict, object, object]:
    """Recheck prepared bytes and frozen code immediately before the sole Popen."""
    preflight_path = attempt / "preflight.json"
    preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
    shared_path, shared = shared_preflight()
    if (preflight.get("shared_preflight_sha256") != sha256(shared_path)
            or preflight.get("task") != shared.get("task")
            or preflight.get("code_sha256") != shared.get("code_sha256")):
        raise ValueError("Attempt preflight no longer agrees with this task's code/checks")
    summary_path = attempt / SUMMARY_NAME
    if preflight.get("prepared_summary_file") != SUMMARY_NAME:
        raise ValueError("Preflight must identify this attempt's preparation summary")
    if preflight.get("expected_kit_tokens") != expected_kit_tokens(attempt):
        raise ValueError("Preflight Kit tokens do not match private path/D3D12 request")
    for name in (SUMMARY_NAME, "private_config/user.config.json"):
        if preflight.get("prepared_sha256", {}).get(name) != sha256(attempt / name):
            raise ValueError("Prepared input changed: " + name)
    helper = load_prepare_helper()
    prepared = json.loads(summary_path.read_text(encoding="utf-8"))
    if (prepared.get("source_unchanged") is not True or prepared.get("all_other_values_equal") is not True
            or prepared.get("bytecopy_sha256_matched") is not True
            or type(prepared.get("diff_count")) is not int or not 0 <= prepared["diff_count"] <= 3):
        raise ValueError("Preparation summary does not prove a zero-to-three subset of permitted changes")
    source, source_tree = helper.snapshot(SOURCE_CONFIG)
    private, private_tree = helper.snapshot(attempt / "private_config/user.config.json")
    if (not same_snapshot(source, prepared["source_before"])
            or not same_snapshot(private, prepared["private_pre_app"])):
        raise ValueError("Source or private config changed since preparation")
    if Path(prepared["private_path"]).resolve() != Path(private["path"]).resolve():
        raise ValueError("Preparation summary names another private config")
    differences = helper.validate_allowed_changes(source_tree, private_tree)
    if differences != prepared.get("diff") or len(differences) != prepared["diff_count"]:
        raise ValueError("Preparation difference metadata is inconsistent")
    provenance = {"checked_at": now(), "all_passed": True, "code_input_count": len(shared["code_sha256"]),
                  "task": preflight.get("task"),
                  "preflight_sha256": sha256(preflight_path), "source_pre_popen": source,
                  "private_pre_popen": private, "expected_kit_tokens": expected_kit_tokens(attempt),
                  "prepared_summary_file": str(summary_path.resolve()),
                  "requested_renderer_size": [1280, 720], "requested_window_size": [1440, 900],
                  "composed_window_settings": "UNKNOWN",
                  "composed_settings_reason": "Not sampled before App; target diagnostics record post-App if reached"}
    return provenance, source_tree, private_tree

def post_config_summary(attempt: Path, pre: dict | None, source_tree, private_tree) -> dict:
    """Keep unrelated personal values out of post-run semantic-diff evidence."""
    summary = {"recorded_at": now(), "pre_popen": pre, "errors": [],
               "source_unchanged": None, "source_status": "UNKNOWN"}
    helper = load_prepare_helper()
    for label, path, before_tree in (
        ("source", SOURCE_CONFIG, source_tree),
        ("private", attempt / "private_config/user.config.json", private_tree),
    ):
        try:
            after, after_tree = helper.snapshot(path)
            summary[label + "_after"] = after
            if label == "source" and pre is not None:
                unchanged = same_snapshot(after, pre["source_pre_popen"])
                summary["source_unchanged"] = unchanged
                summary["source_status"] = ("UNCHANGED" if unchanged else "SOURCE_CONFIG_CHANGED_DURING_RUN")
            if before_tree is not None:
                diff = helper.semantic_diff(before_tree, after_tree)
                compact = [{k: value for k, value in item.items()
                            if k in ("path", "before_type", "after_type")
                            or item["path"] in TARGET_PATHS} for item in diff]
                summary[label + "_semantic_diff_count"] = len(diff)
                summary[label + "_semantic_diff"] = compact
        except (OSError, ValueError, TypeError, KeyError) as error:
            summary["errors"].append(label + ": " + repr(error))
    return summary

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

def acquire_run_lock():
    """An ephemeral named handle prevents concurrent attempts, without lock files."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, "Local\\IsaacLabHARL_CR12_20261008_DualGuiStartup_Runtime")
    error = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(error)
    if error == 183:  # ERROR_ALREADY_EXISTS
        kernel.CloseHandle(handle)
        raise RuntimeError("Another supervisor already owns this task's runtime slot")
    return kernel, handle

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

def native_fault_evidence(paths: list[Path]) -> list[dict]:
    found = []
    for path in paths:
        if not path.is_file():
            continue
        with path.open("r", encoding="utf-8", errors="replace") as stream:
            for line_number, line in enumerate(stream, 1):
                if NATIVE_FAULT.search(line):
                    found.append({"path": str(path), "line": line_number, "text": line.rstrip()[:1500]})
                    if len(found) >= 20:
                        return found
    return found



IDENTITY_KEYS = ("camera_id", "product_id", "hydra_texture_id", "observer_id",
                 "rgb_annotator_id", "reference_time_annotator_id")
GUARDS = ("clock", "joint", "contact", "geometry", "frame", "render_clock")


def integer(value, lower=0, upper=None):
    return type(value) is int and value >= lower and (upper is None or value <= upper)


def source_identity(row):
    """Same product/frame and exact rational source time strictly after this ON."""
    from fractions import Fraction
    try:
        data, baseline, request = row["capture_metadata"], row["on_baseline"], row["request"]
        frame = data["rendering_frame"]
        if (not integer(frame, 1) or data.get("source_frame") != frame
                or not integer(baseline.get("source_frame_baseline"))
                or frame <= baseline["source_frame_baseline"]
                or any(data.get(k) != baseline.get(k) or data.get(k) != row.get(k)
                       or data.get(k) != request.get(k) for k in ("goal_id", "capture_id", "attempt_id"))
                or data.get("render_product_path") != request["render_product_path"] or data.get("fresh") is not True):
            return None
        for obj, n, d in ((data, "source_time_numerator", "source_time_denominator"),
                          (baseline, "on_source_time_numerator", "on_source_time_denominator")):
            if not integer(obj.get(n)) or not integer(obj.get(d), 1):
                return None
        source = Fraction(data["source_time_numerator"], data["source_time_denominator"])
        on = Fraction(baseline["on_source_time_numerator"], baseline["on_source_time_denominator"])
        if source <= on:
            return None
        return {"frame": frame, "source": source, "on": on, "baseline": baseline["source_frame_baseline"]}
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None


def saved_artifact_valid(row, directory):
    """Persistence is separate from business C; only claimed saves are validated."""
    try:
        request = row["request"]
        if row.get("artifact_saved") is not request.get("artifact_saved"):
            return False
        if row["artifact_saved"] is False:
            return not row["request"]["acquired"] or isinstance(row.get("artifact_error"), str)
        if row["artifact_saved"] is not True:
            return False
        path = Path(row["artifact_path"]).resolve(strict=True)
        if path != (directory / "camera_rgba.png").resolve() or request["artifact_path"] != str(path):
            return False
        blob, facts = path.read_bytes(), row["artifact"]
        return bool(len(blob) >= 32 and blob[:8] == b"\x89PNG\r\n\x1a\n"
            and blob[-12:-8] == b"\0\0\0\0" and blob[-8:-4] == b"IEND"
            and facts["sha256"] == hashlib.sha256(blob).hexdigest() and facts["bytes"] == len(blob)
            and facts["width"] == 640 and facts["height"] == 480 and facts["channels"] == 4
            and int.from_bytes(blob[16:20], "big") == 640 and int.from_bytes(blob[20:24], "big") == 480
            and blob[24:26] == bytes((8, 6)))
    except (OSError, KeyError, TypeError, ValueError):
        return False


def request_complete(row, directory, *, cancelled):
    try:
        request, off = row["request"], row["off_confirmation"]
        checks = row["block_end_checks"]
        arrival = request["arrival"]
        if (request.get("delivery_policy") != "raw-held-with-custody"
                or request.get("state") != ("FAILED_OFF" if cancelled else "SUCCEEDED_OFF")
                or request.get("acquired") is not (not cancelled)
                or request.get("custody_held") is not (not cancelled)
                or request.get("off_confirmed") is not True
                or row.get("retired_after_receipt") is not True
                or row.get("cancel_raced") is not False
                or row.get("cancel_issued") is not cancelled
                or not integer(request.get("completed_physics_steps"), 1, 1800)
                or not integer(request.get("capture_steps"), 0, 600)
                or not integer(request.get("close_steps"), 0, 240)
                or not integer(arrival.get("stable_samples"), 121)
                or not isinstance(arrival.get("stable_span_s"), (int, float))
                or not math.isfinite(arrival["stable_span_s"]) or arrival["stable_span_s"] < 1-1e-9
                or off.get("confirmed") is not True or off.get("updates_enabled") is not False
                or off.get("independent_observer_active") is not True
                or not integer(off.get("opportunity_count"), 30)
                or not integer(off.get("quiet_opportunities"), 6, off["opportunity_count"])
                or not isinstance(checks, list) or not checks
                or not all(c.get("global_step") == row["global_end_step"] and c.get("off") is True
                    and c.get("holding") is True and c.get("healthy") is True
                    and c.get("no_data") is cancelled and c.get("eligibility", {}).get("eligible") is True
                    for c in checks)
                or not integer(row.get("tail_hold_ticks"), 0, 11)
                or row["global_end_step"] - row["global_terminal_step"] != row["tail_hold_ticks"]
                or row.get("receipt_then_retire_step") != row["global_end_step"]
                or row.get("metadata_saved") is not True):
            return False
        failure = request.get("failure")
        if cancelled:
            if not isinstance(failure, dict) or failure.get("category") != "CANCELLED" or row.get("capture_metadata") is not None:
                return False
        elif failure is not None or source_identity(row) is None:
            return False
        stored = json.loads((directory / "capture_metadata.json").read_text(encoding="utf-8"))
        if any(stored.get(k) != row.get(k) for k in
               ("request", "authority_receipt", "retired_after_receipt", "capture_metadata", "off_confirmation")):
            return False
        return saved_artifact_valid(row, directory)
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return False


def request_directory(attempt, row):
    return attempt / f"robot_{row['robot_id']}" / f"task_{row['task_id']}" / f"claim_{row['claim_token']}"


def isolation_complete(parallel, rows, total):
    """Require an ordered actual OFF-A/fresh-B render, not just separate paths."""
    try:
        if (not integer(parallel.get("simultaneous_actual_motion_ticks"), 1, total)
                or parallel.get("mixed_stage_observed") is not True):
            return False
        for piece in parallel.get("off_a_fresh_b", []):
            a, b = piece["off_robot"], piece["fresh_robot"]
            step, index = piece["global_step"], piece["global_render_index"]
            if {a, b} != {0, 1} or not integer(step, 1, total) or step % 2 or index != step//2:
                continue
            before, after, data = piece["before"], piece["after"], piece["fresh_metadata"]
            matches = [r for r in rows if r["robot_id"] == b and r["capture_id"] == data.get("capture_id")]
            if len(matches) != 1:
                continue
            row = matches[0]
            if (before[a]["updates_enabled"] is False and after[a]["updates_enabled"] is False
                    and before[a]["observer_active"] is True and after[a]["observer_active"] is True
                    and before[a]["own_unique_completions"] == after[a]["own_unique_completions"]
                    and before[b]["updates_enabled"] is True
                    and after[b]["own_unique_completions"] > before[b]["own_unique_completions"]
                    and data == row["capture_metadata"] and data.get("fresh") is True
                    and data.get("received_context", {}).get("controlled_step") == step
                    and piece.get("data_acquired_then_closed") is True):
                return True
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return False
    return False


def completion_checks(entry, result, attempt):
    """Four business effects, independent products and one global terminal/exit."""
    checks = dict(work_and_exit=False, setup_mapping=False, host_and_authority=False,
                  capture_save_off=False, resource_continuity=False, terminal_transport=False,
                  pose_and_physics=False, artifact_delivery_pass=False, parallel_product_isolation=False)
    try:
        if not isinstance(entry, dict) or result.get("case") != "dual_normal_staggered":
            return checks
        total = entry.get("completed_physics_steps")
        camera = result.get("app_ready_event") or {}
        covered = entry.get("coverage_complete")
        label = PASS_LABEL if covered is True else "COVERAGE_INCOMPLETE"
        checks["work_and_exit"] = bool(result.get("process_exit_pass") is True
            and result.get("failure_events") == [] and result.get("native_fault_evidence") == []
            and result.get("kit_log", {}).get("actual_graphics_api") == "D3D12"
            and camera.get("enable_cameras") is True and camera.get("headless") is False
            and camera.get("device") == "cuda:0" and camera.get("vulkan_setting") is False
            and Path(camera.get("experience", "")).name == "isaaclab.python.rendering.kit"
            and entry.get("integration_case") == "dual_normal_staggered"
            and type(covered) is bool and entry.get("case_work_pass") is covered
            and entry.get("classification") == label and entry.get("case_classification") == label
            and entry.get("business_execution_pass") is True
            and entry.get("work_completed") is True and entry.get("diagnostics_complete") is True
            and entry.get("failures") == [] and entry.get("secondary_failures") == [])
        if not integer(total, 12, 5040) or total % 12:
            return checks
        instances = entry["instance_setup"]
        if not isinstance(instances, list) or len(instances) != 2:
            return checks
        by_robot = {r["robot_id"]: r for r in instances}
        if set(by_robot) != {0, 1}:
            return checks
        init = entry["initialization"]
        before, after = init["before_reset_clock"], init["after_reset_clock"]
        mappings = [by_robot[r]["native_instance_mapping"] for r in (0, 1)]
        checks["setup_mapping"] = bool(entry.get("validation_layers", {}).get("SETUP_AND_MAPPING") == "PASS"
            and entry.get("schema_dimensions") == {"actor":145, "critic":143}
            and init.get("reset_calls") == 1 and init.get("hidden_settle_steps") == 0
            and after[0]-before[0] == 2 and abs(after[1]-before[1]-2/120) <= 1e-6
            and total+after[0]-before[0] <= 5042
            and entry.get("common_camera_publication", {}).get("pass") is True
            and entry["common_camera_publication"].get("forward_calls") == 1
            and entry["common_camera_publication"].get("instance_count") == 2
            and all(m.get("verified") is True and m.get("prim_path") == f"/World/CR12_{r}"
                    and len(m["native_body_paths"]) == 7 and len(m["native_dof_paths"]) == 6
                    and all(p.startswith(f"/World/CR12_{r}/") for p in m["native_body_paths"]+m["native_dof_paths"])
                    for r,m in enumerate(mappings))
            and len({m["object_id"] for m in mappings}) == 2
            and len({m["view_object_id"] for m in mappings}) == 2
            and not set(mappings[0]["native_body_paths"]) & set(mappings[1]["native_body_paths"])
            and all(by_robot[r]["preinit_instance_mapping"].get("body_and_joint_paths_verified") is True
                and by_robot[r]["preinit_instance_mapping"]["independent_expected_root"] ==
                    [[1.,0.,0.,0.],[0.,1.,0.,2.*r],[0.,0.,1.,.053],[0.,0.,0.,1.]]
                for r in (0,1)))
        host = entry["host_summary"]
        rows, claims, deliveries = entry["requests"], entry["authority_claims"], entry["authority_deliveries"]
        if not all(isinstance(v,list) and len(v) == 4 for v in (rows, claims, deliveries)):
            return checks
        maps = [{r["task_id"]:r for r in v} for v in (rows, claims, deliveries)]
        if any(set(m) != set(range(4)) for m in maps):
            return checks
        attribution = True
        for task in range(4):
            row, claim, receipt = (m[task] for m in maps)
            attribution &= bool(row.get("robot_id") == task//2 and receipt.get("outcome") == "completed"
                and receipt.get("acquired") is True and row.get("authority_receipt") == receipt
                and row.get("attempt_id") == attempt.name
                and all(row.get(k) == claim.get(k) == receipt.get(k) for k in
                    ("goal_id","capture_id","attempt_id","claim_token","task_id","robot_id","episode_generation"))
                and integer(receipt.get("facts_consume_token"),1) and integer(receipt.get("authority_receipt_id"),1)
                and row.get("global_start_step") == claim.get("global_start_step")
                and integer(row.get("global_start_step"),0,total) and row["global_start_step"] % 12 == 0
                and integer(row.get("global_end_step"),row["global_start_step"]+1,total) and row["global_end_step"] % 12 == 0
                and integer(row["request"]["arrival"].get("physics_step"),1,960))
        starts = [maps[0][task]["global_start_step"] for task in range(4)]
        ends = [maps[0][task]["global_end_step"] for task in range(4)]
        transitions = host.get("total_transitions")
        stagger = entry.get("stagger_actual", {})
        checks["host_and_authority"] = bool(attribution and starts[0] == starts[2] == 0
            and starts[1] == ends[0] and starts[3] == max(ends[2], starts[1]+72)
            and starts[3]-starts[1] >= 72 and max(ends) == total
            and stagger.get("task1_start_step") == starts[1] and stagger.get("task3_start_step") == starts[3]
            and stagger.get("delta_ticks") == starts[3]-starts[1]
            and integer(transitions,1,420) and transitions*12 == total
            and host.get("global_physics_ticks") == total and host.get("render_count") == total//2
            and all(host.get(k) == v for k,v in (("num_envs",1),("robots",2),("tasks",4),
                ("control_decimation",12),("dt",1/120),("render_interval",2),("request_count",4),
                ("bind_count",4),("transaction_count",transitions),("delivered_count",4),("control_context_count",2)))
            and integer(host.get("continuation_count"),0,2*transitions-4)
            and host.get("terminal_finished") is True and host.get("single_control_context") is False
            and host.get("proxy_env_constructed") is False and host.get("cancel_consumed") is False
            and all(len({r[k] for r in rows}) == 4 for k in ("goal_id","capture_id"))
            and maps[1][0]["claim_token"] == maps[1][2]["claim_token"])
        fresh_by_robot = [[source_identity(maps[0][t]) for t in (2*r,2*r+1)] for r in (0,1)]
        products = [[maps[0][t]["request"]["render_product_path"] for t in (2*r,2*r+1)] for r in (0,1)]
        checks["capture_save_off"] = bool(
            all(request_complete(row,request_directory(attempt,row),cancelled=False) for row in rows)
            and all(all(f is not None for f in pair) and pair[1]["baseline"] >= pair[0]["frame"]
                    and pair[1]["on"] >= pair[0]["source"] for pair in fresh_by_robot)
            and all(len(set(pair)) == 1 for pair in products) and products[0][0] != products[1][0])
        checks["artifact_delivery_pass"] = bool(entry.get("artifact_delivery_pass") is True
            and all(row.get("artifact_saved") is True and saved_artifact_valid(row,request_directory(attempt,row)) for row in rows))
        backends, releases, identities = entry["camera_backends_final"], entry["camera_releases"], entry["device_identity_samples"]
        groups = [[r["identity"] for r in identities if r["robot_id"] == robot] for robot in (0,1)]
        custody = entry["custody_after_rebuild"]
        checks["resource_continuity"] = bool(entry.get("device_identity_unchanged") is True
            and set(backends) == set(releases) == {"0","1"} and len(identities) == 6
            and all(len(group) == 3 and all(all(integer(row.get(k),1) and row[k] == group[0][k]
                    for k in IDENTITY_KEYS) for row in group) for group in groups)
            and all(groups[0][0][k] != groups[1][0][k] for k in IDENTITY_KEYS)
            and all(backends[str(r)].get("integration_mode") is True and backends[str(r)].get("errors") == []
                and all(backends[str(r)]["lifecycle"].get(k) == v for k,v in (
                    ("prepare_calls",1),("initialize_calls",1),("begin_calls",2),("off_confirmed_count",2),
                    ("release_effective_count",1),("retire_effective_count",2)))
                and releases[str(r)].get("complete") is True and releases[str(r)].get("errors") == [] for r in (0,1))
            and custody.get("count") == 4 and custody.get("all_readonly") is True
            and len(custody.get("rgba_sha256",[])) == 4
            and all(isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) for v in custody["rgba_sha256"]))
        history, transport = entry["terminal_history"], entry["terminal_transport"]
        pre, post, rebuilds = entry["terminal_before_reset"], entry["current_after_reset"], host["rebuilds"]
        checks["terminal_transport"] = bool(len(history) == 1 and history[0]["coverage_after_transition"] == [True]*4
            and history[0]["completion_count"] == [2,2] and history[0]["updated_failed_pairs"] == [[False]*4]*2
            and history[0]["terminated"] is True and history[0]["truncated"] is False
            and history[0]["sidecar_critic_dimension"] == 143 and history[0]["sidecar_audit_dimension"] == 143
            and transport.get("historical_rows") == 1 and transport.get("pending_slots_after_facade") == 0
            and transport.get("ack_completed") is True and post.get("result_present") is False
            and pre.get("result_present") is True and pre["episode_generation"][0]+1 == post["episode_generation"][0]
            and pre["transition_generation"] == post["transition_generation"] and post["completion_count"] == [[0,0]]
            and len(rebuilds) == 2 and rebuilds[0].get("kind") == "initial"
            and rebuilds[1].get("kind") == "safe_terminal_logical" and rebuilds[1].get("physics_unchanged") is True
            and rebuilds[1]["clock_before"] == rebuilds[1]["clock_after"]
            and rebuilds[1]["robots_before"] == rebuilds[1]["robots_after"])
        setup = entry["external_forces_setup"]
        readbacks = {r.get("phase"):r for r in setup.get("readbacks",[]) if isinstance(r,dict)}
        cross = entry["cross_robot_geometry"]
        checks["pose_and_physics"] = bool(
            all(all(by_robot[r]["physical_summary"].get(k) is True for k in
                    ("all_guards_passed","native_lifecycle_pass","visual_preinit_pass","mount_pose_checks_pass"))
                and all(by_robot[r]["physical_summary"].get("guard_pass_counts",{}).get(k) == total for k in GUARDS)
                and by_robot[r].get("native_parameters_unchanged") is True for r in (0,1))
            and entry.get("asset_protection",{}).get("pass") is True
            and all(entry.get(k) is True for k in ("camera_resources_released","resource_release_before_stop",
                                                 "simulation_stop_returned","app_close_requested"))
            and cross.get("actual_checks") == total and cross.get("command_checks") == 2*total
            and cross.get("calls") == 3*total+1 and cross.get("logical_pair_checks") == 100*(3*total+1)
            and isinstance(cross.get("minimum_axis_gap_m"),(int,float)) and math.isfinite(cross["minimum_axis_gap_m"])
            and cross["minimum_axis_gap_m"] >= 0
            and setup.get("mode") == "on" and setup.get("source") == "explicit_cli"
            and setup.get("before",{}).get("resolved") is False and setup.get("after",{}).get("resolved") is True
            and all(readbacks.get(p,{}).get("resolved") is True and readbacks.get(p,{}).get("matches_expected") is True
                    for p in ("after_apply","after_first_reset","before_exit")))
        checks["parallel_product_isolation"] = bool(covered is True
            and entry.get("validation_layers",{}).get("PARALLEL_AND_PRODUCT_ISOLATION") == "PASS"
            and isolation_complete(entry["parallel_evidence"],rows,total))
    except (OSError, KeyError, TypeError, ValueError, AttributeError, IndexError):
        pass
    return checks

def setup_stage_pass(entry):
    """Validate initialized dual setup independently of later controlled-step count."""
    try:
        instances = entry["instance_setup"]
        if not isinstance(instances, list) or len(instances) != 2:
            return False
        by_robot = {row["robot_id"]: row for row in instances}
        if set(by_robot) != {0, 1}:
            return False
        init = entry["initialization"]
        before, after = init["before_reset_clock"], init["after_reset_clock"]
        mappings = [by_robot[r]["native_instance_mapping"] for r in (0, 1)]
        return bool(entry.get("validation_layers", {}).get("SETUP_AND_MAPPING") == "PASS"
            and entry.get("schema_dimensions") == {"actor":145, "critic":143}
            and init.get("reset_calls") == 1 and init.get("hidden_settle_steps") == 0
            and after[0]-before[0] == 2 and abs(after[1]-before[1]-2/120) <= 1e-6
            and entry.get("common_camera_publication", {}).get("pass") is True
            and entry["common_camera_publication"].get("forward_calls") == 1
            and entry["common_camera_publication"].get("instance_count") == 2
            and all(m.get("verified") is True and m.get("prim_path") == f"/World/CR12_{r}"
                    and len(m["native_body_paths"]) == 7 and len(m["native_dof_paths"]) == 6
                    and all(p.startswith(f"/World/CR12_{r}/") for p in m["native_body_paths"]+m["native_dof_paths"])
                    for r,m in enumerate(mappings))
            and len({m["object_id"] for m in mappings}) == 2
            and len({m["view_object_id"] for m in mappings}) == 2
            and not set(mappings[0]["native_body_paths"]) & set(mappings[1]["native_body_paths"])
            and all(by_robot[r]["preinit_instance_mapping"].get("body_and_joint_paths_verified") is True
                and by_robot[r]["preinit_instance_mapping"]["independent_expected_root"] ==
                    [[1.,0.,0.,0.],[0.,1.,0.,2.*r],[0.,0.,1.,.053],[0.,0.,0.,1.]]
                for r in (0,1)))
    except (KeyError, TypeError, ValueError, IndexError):
        return False


def startup_layers(entry, result):
    """Additional reporting only; the frozen business predicates remain intact."""
    entry = entry if isinstance(entry, dict) else {}
    diagnostics = entry.get('gui_startup_diagnostics') or {}
    post = diagnostics.get('after_app') or {}
    checked = post.get('frozen_startup_checks')
    expected_checks = {'window_width_1440', 'window_height_900', 'scale_to_monitor_false',
        'dpi_override_1', 'native_dpi_override_1', 'd3d12_requested_effective', 'rendering_experience',
        'private_config', 'gui_camera_mode', 'requested_window_1440x900', 'renderer_1280x720',
        'actual_d3d12_same_log'}
    diagnostic_pass = bool(isinstance(diagnostics.get('before_app'), dict)
        and diagnostics['before_app'].get('pid') == result.get('target_pid')
        and isinstance(checked, dict) and expected_checks <= set(checked)
        and all(value is True for value in checked.values())
        and post.get('frozen_startup_checks_passed') is True
        and post.get('context', {}).get('pid') == result.get('target_pid'))
    checks = result.get('completion_checks') or {}
    stages = result.get('stage_names') or []
    layers = entry.get('validation_layers') or {}
    startup_gui_pass = bool(diagnostic_pass and result.get('app_ready_event')
        and result.get('kit_log', {}).get('actual_graphics_api') == 'D3D12')
    setup_reached = bool(layers or entry.get('initialization') or entry.get('instance_setup')
        or layers.get('SETUP_AND_MAPPING') not in (None, 'NOT_REACHED'))
    business_reached = bool(result.get('controlled_attempt_counted') or entry.get('authority_claims')
        or entry.get('requests') or entry.get('business_execution_pass') is True)
    parallel = entry.get('parallel_evidence') or {}
    isolation_reached = bool(integer(parallel.get('simultaneous_actual_motion_ticks'), 1)
        or parallel.get('phase_intervals') or parallel.get('off_a_fresh_b')
        or layers.get('PARALLEL_AND_PRODUCT_ISOLATION') not in (None, 'NOT_REACHED'))
    terminal_reached = bool(entry.get('terminal_history') or entry.get('terminal_transport')
        or layers.get('TERMINAL_AND_SHUTDOWN') not in (None, 'NOT_REACHED'))
    business_pass = bool(entry.get('business_execution_pass') is True and all(checks.get(key) is True for key in
        ('host_and_authority', 'capture_save_off', 'resource_continuity', 'pose_and_physics', 'artifact_delivery_pass')))
    def outcome(passed, reached):
        return 'PASS' if passed else 'FAIL' if reached else 'NOT_REACHED'
    return {
        'CONFIG_AND_LAUNCH_INPUT': outcome(result.get('layer_checks', {}).get('level_0_config_isolation') is True,
                          result.get('preflight_task') is not None),
        'GUI_APP_CONSTRUCTION': outcome(startup_gui_pass, 'app_constructor_begin' in stages),
        'DUAL_SETUP': outcome(setup_stage_pass(entry), setup_reached),
        'DUAL_BUSINESS': outcome(business_pass, business_reached),
        'PARALLEL_AND_PRODUCT_ISOLATION': ('COVERAGE_INCOMPLETE' if entry.get('business_execution_pass') is True
                      and entry.get('coverage_complete') is False else
                      outcome(checks.get('parallel_product_isolation') is True, isolation_reached)),
        'TERMINAL_AND_SHUTDOWN': outcome(checks.get('terminal_transport') is True and result.get('process_exit_pass') is True,
                            terminal_reached),
    }


def supervise(attempt, case, decision_note, budget):
    execution_authority = 'AUTOMATIC'
    total_limit = CASE_LIMITS[case]['total_seconds']
    work_limit = total_limit - 10.0
    command = build_command(attempt, case)
    child_env = os.environ.copy()
    child_env.update(MODE_OVERRIDES)
    record = {'recorded_at': now(), 'case': case, 'cwd': str(REPO_ROOT), 'argv': command,
              'windows_command_line': subprocess.list2cmdline(command), 'decision_note': decision_note,
              'app_limit_seconds': APP_LIMIT_SECONDS, 'total_limit_seconds': total_limit,
              'child_environment_overrides': MODE_OVERRIDES, 'execution_authority': execution_authority,
              'budget_before': budget, 'work_limit_seconds': work_limit}
    write_json(attempt / 'command.json', record)
    result = {**record, 'started_at': None, 'conda_pid': None, 'target_pid': None,
              'conda_exit_code': None, 'target_exit_code': None, 'all_owned_processes_exited': False,
              'timed_out': False, 'termination_requested': False, 'job_assigned': False,
              'process_resumed': False, 'controlled_step_attempted': False, 'console_drain_complete': False, 'supervisor_errors': [],
              'failure_events': [], 'stage_names': [], 'stage_events': [], 'app_ready_event': None,
              'process_exit_pass': False, 'integration_runtime_pass': False}
    job = process = reader = target_handle = None
    events = queue.Queue()
    started = started_epoch = app_started = None
    app_ready = False
    seen = set()
    config_pre = source_tree = private_tree = None

    def consume():
        nonlocal target_handle, app_started, app_ready
        while True:
            try:
                kind, item, received_at, stamp = events.get_nowait()
            except queue.Empty:
                return
            if kind == 'eof':
                result['console_drain_complete'] = True
            elif kind == 'error':
                result['supervisor_errors'].append(item)
            else:
                stage = item['stage']
                result['stage_names'].append(stage)
                result['stage_events'].append({'stage': stage, 'received_at': received_at,
                                               'elapsed_seconds': stamp-started, 'pid': item.get('pid'),
                                               'goal_id': item.get('goal_id'), 'capture_id': item.get('capture_id'),
                                               'attempt_id': item.get('attempt_id'), 'global_step': item.get('global_step'),
                                               'robot_id': item.get('robot_id'), 'task_id': item.get('task_id')})
                result['last_stage'] = stage
                if target_handle is None:
                    pid = item.get('pid')
                    if type(pid) is not int or pid <= 0:
                        raise RuntimeError('Missing target pid in runtime event')
                    target_handle = job.open_owned_process(pid)
                    result['target_pid'] = pid
                    seen.add(pid)
                if item.get('pid') != result['target_pid']:
                    raise RuntimeError('Runtime event from a different target pid')
                if stage == 'app_constructor_begin':
                    if app_started is not None:
                        raise RuntimeError('Duplicate App creation')
                    app_started = stamp
                elif stage == 'app_ready':
                    app_ready = True
                    result['app_ready_event'] = item
                    if app_started is None:
                        raise RuntimeError('App ready without begin')
                    result['app_creation_seconds'] = stamp - app_started
                    if stamp - app_started > APP_LIMIT_SECONDS:
                        result.update(timed_out=True, timeout_phase='app_creation')
                elif stage in ('work_failed', 'app_close_failed', 'close_failure'):
                    result['failure_events'].append(item)
                elif stage == 'controlled_step_begin':
                    result['controlled_step_attempted'] = True
                elif stage == 'work_completed':
                    result['work_completed_event'] = item
                print('[SUPERVISOR] ' + stage + f' elapsed={stamp-started:.3f}s', flush=True)

    try:
        result['desktop_preflight'] = check_input_desktop()
        if not result['desktop_preflight']['input_desktop_opened']:
            raise RuntimeError('No input desktop; no headless substitution')
        job = WindowsJob()
        started, started_epoch = time.monotonic(), time.time()
        result['started_at'] = now()
        config_pre, source_tree, private_tree = verify_pre_popen(attempt)
        result['preflight_task'] = config_pre['task']
        write_json(attempt / 'config_runtime_summary.json', {'pre_popen': config_pre, 'status': 'PRE_POPEN_VERIFIED'})
        process = subprocess.Popen(command, cwd=REPO_ROOT, env=child_env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0,
                                   creationflags=0x00000004)
        result['conda_pid'] = process.pid
        job.assign(process)
        result['job_assigned'] = True
        seen.add(process.pid)
        reader = threading.Thread(target=drain_output, args=(process.stdout, attempt / 'console.log', events), daemon=True)
        reader.start()
        job.resume(process)
        result['process_resumed'] = True
        while True:
            consume()
            active = job.pids()
            seen.update(active)
            elapsed = time.monotonic() - started
            if elapsed >= work_limit:
                result.update(timed_out=True, timeout_phase='work_reserved_cleanup')
            if not app_ready and app_started is not None and time.monotonic()-app_started >= APP_LIMIT_SECONDS:
                result.update(timed_out=True, timeout_phase='app_creation')
            if result['timed_out'] or result['supervisor_errors']:
                break
            if process.poll() is not None and not active:
                break
            time.sleep(0.1)
    except BaseException as error:
        result['supervisor_errors'].append(f'{type(error).__name__}: {error}')
        result['supervisor_traceback'] = traceback.format_exc()
    finally:
        deadline = time.monotonic() if started is None else started + total_limit
        try:
            if process is not None:
                if result['job_assigned']:
                    if job.pids():
                        result['termination_requested'] = True
                        job.terminate()
                    while job.pids() and time.monotonic() < deadline - 2:
                        time.sleep(0.05)
                    result['remaining_owned_pids'] = job.pids()
                    result['all_owned_processes_exited'] = not result['remaining_owned_pids']
                else:
                    if process.poll() is None:
                        result['termination_requested'] = True
                        process.terminate()
                    process.wait(timeout=max(0.01, min(5, deadline-time.monotonic())))
                    result['all_owned_processes_exited'] = True
                result['conda_exit_code'] = process.poll()
            else:
                result['all_owned_processes_exited'] = True
            if reader is not None:
                reader.join(timeout=max(0.0, min(1.0, deadline-time.monotonic())))
                consume()
            if target_handle is not None:
                result['target_exit_code'] = job.exit_code(target_handle)
        except BaseException as error:
            result['supervisor_errors'].append(f'cleanup: {error!r}')
        finally:
            if target_handle is not None:
                job.kernel.CloseHandle(target_handle)
            if job is not None:
                job.close()
        result['ended_at'] = now()
        result['seen_owned_pids'] = sorted(seen)
        result['elapsed_seconds'] = None if started is None else time.monotonic()-started
        if started is not None and result['elapsed_seconds'] > total_limit:
            result.update(timed_out=True, timeout_phase='total_including_cleanup')
        result['process_exit_pass'] = bool(
            {'process_started','app_constructor_begin','app_ready','app_close_begin'}.issubset(result['stage_names'])
            and result['conda_exit_code'] == 0 and result['target_exit_code'] == 0
            and result['all_owned_processes_exited'] and result['console_drain_complete']
            and not result['timed_out'] and not result['termination_requested'] and not result['supervisor_errors'])
        result['console_evidence'] = console_evidence(attempt)
        result['kit_log'] = copy_same_run_kit_log(result, attempt, started_epoch)
        paths = [attempt / 'console.log']
        if result['kit_log'].get('destination'):
            paths.append(Path(result['kit_log']['destination']))
        result['native_fault_evidence'] = native_fault_evidence(paths)
        entry, result['entry_read_error'] = read_entry_result(attempt)
        result['controlled_attempt_counted'] = bool(result['controlled_step_attempted']
            or (entry or {}).get('controlled_step_attempted') is True
            or (type((entry or {}).get('completed_physics_steps')) is int
                and entry['completed_physics_steps'] > 0))
        result['budget_after'] = {**budget, 'automatic_apps': budget.get('automatic_apps', 0) + (execution_authority == 'AUTOMATIC'),
            'automatic_controlled': budget.get('automatic_controlled', 0) + (execution_authority == 'AUTOMATIC' and result['controlled_attempt_counted'])}
        result['completion_checks'] = completion_checks(entry, result, attempt)
        result['integration_business_pass'] = all(v for k,v in result['completion_checks'].items()
                                                if k not in ('artifact_delivery_pass','parallel_product_isolation'))
        result['artifact_delivery_pass'] = result['completion_checks']['artifact_delivery_pass']
        result['coverage_complete'] = result['completion_checks']['parallel_product_isolation']
        result['integration_runtime_pass'] = all(result['completion_checks'].values())
        result['classification'] = (PASS_LABEL if result['integration_runtime_pass'] else
            'COVERAGE_INCOMPLETE' if result['integration_business_pass'] and not result['coverage_complete']
            else 'CR12_DUAL_ROBOT_LIFECYCLE_INTEGRATION_FAIL')
        result['formal_acceptance_written'] = False
        try:
            config_post = post_config_summary(attempt, config_pre, source_tree, private_tree)
        except BaseException as error:
            config_post = {'source_status': 'UNKNOWN', 'source_unchanged': None, 'errors': [repr(error)]}
        write_json(attempt / 'config_runtime_summary.json', config_post)
        evidence = result['console_evidence']
        tokens = evidence.get('final_kit_argv') or []
        expected = expected_kit_tokens(attempt)
        requested_private = (attempt / 'private_config/user.config.json').resolve()
        loaded_paths = evidence.get('loaded_user_configs', [])
        argv_pass = bool(all(tokens.count(token) == 1 for token in expected)
                         and all(sum(t.startswith(token.split('=')[0] + '=') for t in tokens) == 1 for token in DPI_TOKENS)
                         and len([t for t in tokens if t.startswith('--/app/userConfigPath=')]) == 1
                         and not evidence.get('parse_errors'))
        loaded_private = (len(loaded_paths) == 1 and Path(loaded_paths[0]).resolve() == requested_private)
        windows = evidence.get('native_window_sizes', [])
        result['config_isolation_status'] = config_post['source_status']
        result['requested_renderer_size'] = [1280, 720]
        result['requested_window_size'] = [1440, 900]
        diagnostic_post = (entry or {}).get('gui_startup_diagnostics', {}).get('after_app') or {}
        result['composed_window_settings'] = diagnostic_post.get('settings', 'UNKNOWN')
        result['composed_settings_reason'] = 'Post-App target readback only; constructor-time state remains UNKNOWN'
        result['layer_checks'] = {
            'level_0_config_isolation': bool(config_pre and config_post.get('source_unchanged') is True
                                           and not config_post.get('errors') and argv_pass and loaded_private),
            'level_1_gui': bool(result.get('app_ready_event') and windows
                               and all(w['width'] > 0 and w['height'] > 0 for w in windows)
                               and result['kit_log'].get('actual_graphics_api') == 'D3D12'
                               and type(result.get('target_exit_code')) is int
                               and 0 <= result['target_exit_code'] < 0x80000000
                               and result['all_owned_processes_exited']
                               and not result['native_fault_evidence']),
            'level_2_capture_save_off': result['completion_checks'].get('capture_save_off', False),
            'level_3_pose_and_physics': result['completion_checks'].get('pose_and_physics', False),
            'level_4_complete_and_exit': result['integration_runtime_pass'],
        }
        result['final_kit_argv_private_and_d3d12'] = argv_pass
        result['loaded_private_user_config'] = loaded_private
        result['private_user_config_validation_pass'] = all(result['layer_checks'].values())
        result['inspection_and_exit_pass'] = result['integration_runtime_pass']
        result['integration_runtime_pass'] = result['private_user_config_validation_pass']
        # Preserve internal/runtime facts if source provenance fails separately.
        result['runtime_classification'] = result['classification']
        result['classification'] = (PASS_LABEL if result['private_user_config_validation_pass']
            else 'COVERAGE_INCOMPLETE' if result['runtime_classification'] == 'COVERAGE_INCOMPLETE'
                and result['layer_checks']['level_0_config_isolation'] and result['layer_checks']['level_1_gui']
            else 'CR12_DUAL_ROBOT_LIFECYCLE_INTEGRATION_FAIL')
        if process is None and result.get('desktop_preflight', {}).get('input_desktop_opened') is False:
            result['classification'] = 'NOT_RUN_NO_GUI'
        result['startup_layers'] = startup_layers(entry, result)
        result['original_dual_validation_pass'] = result['private_user_config_validation_pass']
        result['gui_startup_diagnostics_pass'] = result['startup_layers']['GUI_APP_CONSTRUCTION'] == 'PASS'
        result['private_user_config_validation_pass'] = bool(result['original_dual_validation_pass']
            and result['gui_startup_diagnostics_pass'])
        result['integration_runtime_pass'] = result['private_user_config_validation_pass']
        result['original_dual_classification'] = result['classification']
        if not result['gui_startup_diagnostics_pass'] and result['classification'] == PASS_LABEL:
            result['classification'] = 'CR12_DUAL_GUI_STARTUP_DIAGNOSTICS_FAIL'
        write_json(attempt / 'supervisor_result.json', result)
    print(json.dumps({k:result[k] for k in ('integration_runtime_pass','process_exit_pass','timed_out',
                                          'all_owned_processes_exited','elapsed_seconds')}) , flush=True)
    return 0 if result['private_user_config_validation_pass'] else 1


def budget_for_attempt(attempt, case):
    """A new experiment owns exactly one App; no old budget or repair path."""
    if (case != "dual_normal_staggered" or attempt.parent != OUTPUT_ROOT.resolve()
            or attempt.name != "attempt_01"):
        raise ValueError("Only this experiment's fixed case and attempt_01 are authorized")
    if attempt.exists():
        raise FileExistsError("The one attempt cannot be replaced or repeated")
    # Only inspect immediate task-owned attempt metadata, never historic topics.
    if any(folder.is_dir() and folder.name.startswith("attempt_") for folder in OUTPUT_ROOT.iterdir()):
        raise ValueError("An attempt directory already exists; this experiment permits one App only")
    return {"automatic_apps": 0, "automatic_controlled": 0, "max_apps": 1,
            "task": "cr12_dual_gui_startup", "retry_allowed": False}


def shared_preflight():
    """Freeze only directly relevant code and passing CPU evidence, not an asset inventory."""
    path = OUTPUT_ROOT/"repro/preflight.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    checks,code = data.get("checks"),data.get("code_sha256")
    required = {ENTRY, "scripts/environments/_cr12_gui_startup_diagnostics.py", "scripts/environments/_cr12_lifecycle_host.py",
        "scripts/environments/_cr12_capture_runner.py", "scripts/environments/_cr12_scan_executor.py",
        "scripts/environments/run_cr12_single_view_capture.py", "scripts/environments/_cr12_single_view_capture.py",
        "scripts/environments/run_cr12_lifecycle_integration.py", "scripts/environments/_cr12_runtime_support.py",
        "scripts/environments/_cr12_camera_capture.py", "scripts/environments/_cr12_camera_mount.py",
        "scripts/environments/run_cr12_pose_target.py", "scripts/environments/_cr12_pose_control.py",
        "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py",
        "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_profile_runtime_domain.py",
        "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_terminal_critic_sidecar.py",
        "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_policy_evidence.py",
        Path(__file__).resolve().relative_to(REPO_ROOT.resolve()).as_posix(),
        PREPARE_HELPER.resolve().relative_to(REPO_ROOT.resolve()).as_posix()}
    if (data.get("task")!="cr12_dual_gui_startup" or data.get("all_passed") is not True
            or not isinstance(checks,dict) or not checks or any(v is not True for v in checks.values())
            or not isinstance(code,dict) or not required <= set(code)):
        raise ValueError("Missing passing current-task preflight or directly relevant code hashes")
    for relative,digest in code.items():
        target = (REPO_ROOT/relative).resolve()
        if (not target.is_relative_to(REPO_ROOT.resolve()) or not isinstance(digest,str)
                or not re.fullmatch(r"[0-9a-f]{64}",digest) or sha256(target)!=digest):
            raise ValueError("Preflight code input changed: "+relative)
    return path,data


def prepare_attempt(attempt):
    """Only exclusive per-App private copies; no source mutation or source fallback."""
    shared_path,preflight = shared_preflight()
    if attempt.exists():
        raise FileExistsError("Each App needs an exclusive new attempt directory")
    attempt.mkdir(parents=False,exist_ok=False)
    metadata,_,_ = load_prepare_helper().prepare(SOURCE_CONFIG,attempt/"private_config/user.config.json")
    write_json(attempt/SUMMARY_NAME,metadata)
    derived = copy.deepcopy(preflight)
    derived.update(prepared_summary_file=SUMMARY_NAME,expected_kit_tokens=expected_kit_tokens(attempt),
        shared_preflight_file=str(shared_path),shared_preflight_sha256=sha256(shared_path),
        prepared_sha256={name:sha256(attempt/name) for name in (SUMMARY_NAME,"private_config/user.config.json")})
    write_json(attempt/"preflight.json",derived)
    verify_ready_attempt(attempt)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt-dir",type=Path,required=True)
    parser.add_argument("--integration-case",choices=CASE_LIMITS,required=True)
    args=parser.parse_args()
    if (os.name!="nt" or Path.cwd().resolve()!=REPO_ROOT.resolve()
            or Path(sys.executable).resolve()!=(Path(ENV_PREFIX)/"python.exe").resolve()
            or sys.flags.utf8_mode!=1):
        parser.error("Use the authorized Windows repository/Python with UTF8 enabled")
    attempt=args.attempt_dir.resolve()
    kernel,lock=acquire_run_lock()
    try:
        budget=budget_for_attempt(attempt,args.integration_case)
        prepare_attempt(attempt)
        verify_pre_popen(attempt)
        return supervise(attempt,args.integration_case,"Single authorized DPI-group experiment with target-process read-only diagnostics",budget)
    finally:
        kernel.CloseHandle(lock)


if __name__=="__main__":
    raise SystemExit(main())


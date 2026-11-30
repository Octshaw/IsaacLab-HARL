"""Opt-in S4-A-P1 observation. No Kit imports, native reads or changes to the measured transactions."""
from functools import wraps
from pathlib import Path
from time import perf_counter_ns, thread_time_ns
import json
import os
import threading


def _window(post, origin):
    if origin is None or post <= origin:
        return None, "warm"
    block = (post - origin - 1) // 12 + 1
    if block in (3, 6, 9):
        return block, "reference"
    if block in (4, 7, 10):
        return block, "coarse"
    if block in (5, 8):
        return block, "detail"
    return block, "warm"


class _ModuleView:
    """Override a single caller module's imported name, leaving the standard library untouched."""
    def __init__(self, module, **observed):
        self._module = module
        self.__dict__.update(observed)

    def __getattr__(self, name):
        return getattr(self._module, name)


class Profile:
    def __init__(self, attempt):
        self.path = Path(attempt) / "s4_p1_timing.json"
        self.local = threading.local()
        self.rows = []
        self.guard = threading.Lock()
        self.path_ids = {}

    def _call(self, frame, label, target, args, kwargs, size=0):
        stack = frame["stack"]
        parent = stack[-1] if stack else None
        key = (parent[0] if parent else -1, label)
        # Within an invocation tree, a path is shared by all repeated calls.
        path_id = self.path_ids.get(key)
        if path_id is None:
            with self.guard:
                path_id = self.path_ids.setdefault(key, len(self.path_ids))
        span = [path_id, 0, 0]
        stack.append(span)
        cpu_start = thread_time_ns()
        wall_start = perf_counter_ns()
        try:
            return target(*args, **kwargs)
        finally:
            wall = perf_counter_ns() - wall_start
            cpu = thread_time_ns() - cpu_start
            stack.pop()
            if parent is not None:
                parent[1] += wall
                parent[2] += cpu
            metrics = frame["totals"].setdefault(path_id, [0, 0, 0, 0, 0, 0])
            metrics[0] += 1
            metrics[1] += wall
            metrics[2] += wall - span[1]
            metrics[3] += cpu
            metrics[4] += cpu - span[2]
            metrics[5] += size

    def wrap(self, target, label, *, detail=False, sized=False):
        @wraps(target)
        def measured(*args, **kwargs):
            frame = getattr(self.local, "frame", None)
            if frame is None or frame["level"] < (2 if detail else 1):
                return target(*args, **kwargs)
            name = label if isinstance(label, str) else label(args, kwargs)
            size = len(args[1]) if sized else 0
            return self._call(frame, name, target, args, kwargs, size)
        return measured

    def root(self, target, label):
        @wraps(target)
        def measured(runtime, *args, **kwargs):
            post = runtime._post
            clock = getattr(runtime, "business_origin", None)
            origin = None if clock is None else clock[0]
            block, mode = _window(post, origin)
            previous = getattr(self.local, "frame", None)
            if previous is not None:
                return self._call(previous, label, target, (runtime, *args), kwargs)
            frame = dict(level={"coarse": 1, "detail": 2}.get(mode, 0), stack=[], totals={})
            self.local.frame = frame
            start = perf_counter_ns()
            try:
                return self._call(frame, label, target, (runtime, *args), kwargs)
            finally:
                end = perf_counter_ns()
                self.local.frame = previous
                row = dict(root=label, post=post, origin=origin, block=block, mode=mode,
                           thread=threading.get_native_id(), start_ns=start, end_ns=end,
                           values=[[key, *v] for key, v in frame["totals"].items()])
                with self.guard:
                    self.rows.append(row)
        return measured

    def save(self):
        with self.guard:
            paths = [key for key, index in sorted(self.path_ids.items(), key=lambda pair: pair[1])]
            rows = list(self.rows)
        data = dict(schema="s4_p1_timing_v1", clock="perf_counter_ns; thread_time_ns",
                    pid=os.getpid(), paths=paths, rows=rows,
                    columns=["path_id", "count", "inclusive_wall_ns", "self_wall_ns",
                             "inclusive_cpu_ns", "self_cpu_ns", "payload_bytes"],
                    scope="completed run_legacy and after_outer_update roots; same-thread nested calls only")
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
        temporary.replace(self.path)

    def instrument(self):
        import _cr12_arm_positioning_adapter as arm
        import _cr12_compact_evidence as evidence
        import _cr12_formal_servo as servo
        import _cr12_layout_b_scenario as layout
        import _cr12_mobile_native as mobile
        import _cr12_mounted_numpy_adapter as mounted
        import _cr12_multi_robot_native as native
        import _cr12_multi_robot_runtime as runtime
        import _cr12_multi_robot_scene as scene

        rt = runtime.MultiRobotRuntime
        adapter = mounted.MountedNumpyAdapter
        writer = evidence.TrackedDurableJournal
        def hook(owner, name, label, **options):
            setattr(owner, name, self.wrap(getattr(owner, name), label, **options))

        rt.run_legacy = self.root(rt.run_legacy, "callback")
        rt.after_outer_update = self.root(rt.after_outer_update, "main")
        hook(rt, "callback", "callback_body")
        hook(native.TeamNative, "capture_boundary", "source")
        hook(mobile.NativeBaseProvider, "capture_post_physics", "sample_robot")
        hook(adapter, "read_contacts", "contacts")
        hook(rt, "_source_checks", "source_checks")
        hook(rt, "_complete_source_receipt", "source_receipt")
        hook(rt, "_common_geometry", lambda args, kw: kw.get("kind") or "actual_geometry")
        hook(scene, "validate_team_candidates", "geometry_validate")
        hook(rt, "_dispatch", "dispatch")
        hook(rt, "_carrier_submit", "carrier_submit")
        for name in ("prepare", "commit", "feedback"):
            hook(servo.FormalServoTeam, name, "servo_" + name)
        # The production bridge imports Isaac task packages after Kit starts.
        # Observe its actual instance at the first OPEN, keeping that import order.
        original_begin = rt._begin_block
        bridge_instrumented = False
        @wraps(original_begin)
        def begin(runtime_instance):
            nonlocal bridge_instrumented
            if not bridge_instrumented:
                for name in ("begin_block", "finish_block", "observe_interval"):
                    hook(type(runtime_instance.bridge), name, name)
                bridge_instrumented = True
            return original_begin(runtime_instance)
        rt._begin_block = begin
        hook(rt, "emit", "emit")
        hook(writer, "write", "journal_write")
        hook(writer, "_append_bytes", "journal_append", sized=True)

        hook(rt, "_guard", "runtime_guard", detail=True)
        hook(adapter, "_current_identity", "adapter_identity", detail=True)
        hook(adapter, "_guard", "adapter_guard", detail=True)
        hook(mounted, "array_snapshot", "array_snapshot", detail=True)
        hook(layout.LayoutBTrainingScenario, "execution_contract", "execution_contract", detail=True)
        hook(scene, "validate_slot_geometry", "local_geometry", detail=True)
        hook(scene, "cross_geometry", "cross_geometry", detail=True)
        hook(scene, "geometry_record", "geometry_projection", detail=True)
        hook(runtime, "owned_runtime_packet", "owned_packet", detail=True)
        hook(writer, "_write_unlocked", "journal_locked_body", detail=True)
        evidence.os = _ModuleView(evidence.os, fsync=self.wrap(evidence.os.fsync, "file_fsync", detail=True))
        evidence.json = _ModuleView(evidence.json, dumps=self.wrap(evidence.json.dumps, "json_dumps", detail=True))

        original = mounted.guarded_native_call
        @wraps(original)
        def guarded(adapter, scope, api, operation, *, array=False):
            frame = getattr(self.local, "frame", None)
            if frame is None or frame["level"] != 2:
                return original(adapter, scope, api, operation, array=array)
            def timed_operation():
                return self._call(frame, "operation." + api, operation, (), {})
            return self._call(frame, "guarded_api", original,
                              (adapter, scope, api, timed_operation), {"array": array})
        mounted.guarded_native_call = arm.guarded_native_call = guarded


def install(attempt):
    """Called once only in the explicitly selected short native profiling child."""
    profile = Profile(attempt)
    profile.instrument()
    return profile

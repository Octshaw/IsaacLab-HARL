"""Instance-local extension intervention and read-only effective-state witnesses."""
import copy
import threading
import time

from _cr12_fabric_intervention_contract import EXTENSION, expected_fabric_enabled, require_role

CRITICAL = ("omni.physx", "omni.physx.foundation", "omni.physx.tensors",
    "omni.physics.tensors", "omni.physx.demos", "omni.physx.commands", "omni.usd",
    "omni.kit.renderer.core", "omni.kit.viewport.window", "usdrt.scenegraph")
REQUIRED = ("omni.physx", "omni.physx.tensors", "omni.physics.tensors",
            "omni.physx.demos", "omni.physx.commands")
OUTPUT_SETTINGS = ("/physics/updateToUsd", "/physics/updateVelocitiesToUsd",
    "/physics/suppressReadback", "/physics/cudaDevice", "/persistent/physics/overrideGPUSettings",
    "/renderer/activeGpu", "/app/vulkan", "/app/window/enabled")


class InterventionError(RuntimeError):
    category = "INTERVENTION_NOT_ISOLATED"


class FabricIntervention:
    def __init__(self, *, manager, settings, timeline, stage_getter, record, run_role,
                 execution_case=None):
        self.manager, self.settings, self.timeline = manager, settings, timeline
        self.stage_getter, self.record = stage_getter, record
        self.execution_case = execution_case
        if execution_case is None:
            self.role = require_role(run_role)
            self.expected = expected_fabric_enabled(self.role)
        else:
            from _cr12_fabric_off_execution_contract import require_case
            self.role = require_case(execution_case)
            if run_role != execution_case:
                raise ValueError('Execution case and role must match')
            self.expected = False
        self.hooks = None
        self._phase = "observer_registration"
        self._lock = threading.RLock()
        self._baseline = None
        self.evidence = dict(schema="cr12_fabric_intervention_state_v1", role=self.role,
            extension=EXTENSION, required_enabled=self.expected, intervention_applied=False,
            dependencies_isolated=False, snapshots={}, events=[], call_result="NOT_CALLED",
            intervention_count=0, event_capture_errors=[],
            limitations="Manager state and related lifecycle hooks; not proof every native callback was unbound")

    def register_events(self):
        def event(enabled, extension_id):
            # This official hook also reports currently enabled extensions at registration.
            # Preserve that phase instead of claiming every callback is a new transition.
            value = str(extension_id)
            if not any(s in value.lower() for s in ("physx", "physics", "fabric", "renderer", "usdrt")):
                return
            row = dict(event="fabric_related_extension_event", extension_id=value,
                enabled=enabled, phase=self._phase, unix_seconds=time.time(),
                native_thread_id=threading.get_native_id())
            try:
                with self._lock:
                    self.evidence["events"].append(row)
                self.record(row)
            except BaseException as exc:
                with self._lock:
                    self.evidence["event_capture_errors"].append(str(exc))
        self.hooks = self.manager.subscribe_to_extension_enable(
            lambda name: event(True, name), lambda name: event(False, name),
            ext_name="", hook_name="cr12_fabric_intervention_readonly_events")
        self._phase = "original_constructor"

    def snapshot(self, phase, *, enforce=True):
        self._phase = phase
        enabled = {str(item["name"]): str(item["id"])
                   for item in self.manager.get_extensions() if item["enabled"]}
        critical = {name: bool(self.manager.is_extension_enabled(name)) for name in CRITICAL}
        stage = self.stage_getter()
        row = dict(fabric_enabled=bool(self.manager.is_extension_enabled(EXTENSION)),
            critical_extensions=critical, enabled_extension_ids=enabled,
            output_settings={name: copy.deepcopy(self.settings.get(name)) for name in OUTPUT_SETTINGS},
            stage_present=stage is not None, timeline_playing=bool(self.timeline.is_playing()),
            changes_from_baseline={"enabled": [], "disabled": [], "version_changed": []})
        if self._baseline is not None:
            before = self._baseline["enabled_extension_ids"]
            row["changes_from_baseline"] = dict(
                enabled=sorted(set(enabled)-set(before)), disabled=sorted(set(before)-set(enabled)),
                version_changed=sorted(k for k in set(before) & set(enabled) if before[k] != enabled[k]))
        with self._lock:
            self.evidence["snapshots"][phase] = copy.deepcopy(row)
        self.record(dict(event="fabric_effective_state", phase=phase, state=row))
        if enforce:
            problems = []
            if row["fabric_enabled"] is not self.expected:
                problems.append("required Fabric state differs")
            if any(not critical[name] for name in REQUIRED):
                problems.append("required PhysX/tensor/source extension disabled")
            if self._baseline is None or critical != self._baseline["critical_extensions"]:
                problems.append("critical extension state changed or baseline missing")
            if self._baseline is not None:
                disabled = row["changes_from_baseline"]["disabled"]
                if any(name != EXTENSION and any(s in name.lower() for s in ("physx", "physics", "fabric", "renderer", "usdrt"))
                       for name in disabled):
                    problems.append("related dependency disabled in addition to requested output")
                if row["changes_from_baseline"]["version_changed"]:
                    problems.append("enabled dependency version changed")
            if self.evidence["event_capture_errors"]:
                problems.append("extension event recording incomplete")
            if (phase == "initialization_endpoint" or
                    (self.execution_case is not None and phase in ("execution_endpoint", "hold_camera_final_endpoint"))):
                admitted = self.evidence["snapshots"].get("pre_play", {}).get("output_settings")
                if admitted is None or row["output_settings"] != admitted:
                    problems.append("effective output/backend settings changed after pre-PLAY admission")
            if problems:
                self.evidence["dependencies_isolated"] = False
                self.evidence.setdefault("problems", []).append(dict(phase=phase, problems=problems))
                raise InterventionError("; ".join(problems))
            self.evidence["dependencies_isolated"] = True
        return copy.deepcopy(row)

    def apply_before_stage(self):
        if self.evidence["intervention_count"] or self._baseline is not None:
            raise InterventionError("Intervention cannot repeat")
        if self.timeline.is_playing() or self.stage_getter() is not None:
            raise InterventionError("Intervention must follow original constructor and precede experimental Stage/PLAY")
        self._baseline = self.snapshot("before_intervention", enforce=False)
        if self._baseline["fabric_enabled"] is not True:
            raise InterventionError("Original constructor did not establish Fabric enabled")
        if any(not self._baseline["critical_extensions"][name] for name in REQUIRED):
            raise InterventionError("Original critical dependency baseline not established")
        if self.expected:
            self.evidence["call_result"] = "NOT_REQUESTED_ON_MATCH"
        else:
            self._phase = "intervention_call"
            self.evidence["intervention_count"] = 1
            try:
                result = self.manager.set_extension_enabled_immediate(EXTENSION, False)
                self.evidence["call_result"] = result
            except BaseException as exc:
                self.evidence["call_exception"] = dict(type=type(exc).__name__, message=str(exc))
                self.snapshot("after_intervention", enforce=False)
                raise
            self.evidence["intervention_applied"] = result is True
            after = self.snapshot("after_intervention")
            if result is not True:
                raise InterventionError("Official disable call did not report success")
            return after
        return self.snapshot("after_intervention")

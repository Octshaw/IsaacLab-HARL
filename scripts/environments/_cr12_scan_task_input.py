"""Versioned external 6DoF input and explicit CR12 execution mapping.

Pure parsing/conversion only. Loading poses does not select a scene, prove
feasibility, create resources or authorize execution. Existing CSV v1 stays
unchanged; frame registration and allowed pairs are separate supplied inputs.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import _cr12_pose_control as pc

TASK_SOURCE = Path(__file__).resolve().parents[2] / "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator"
if str(TASK_SOURCE) not in sys.path:
    sys.path.insert(0, str(TASK_SOURCE))
from viewpoint_csv import load_fixed_viewpoint_csv, VIEWPOINT_CSV_FORMAT

SCHEMA = "scan_viewpoint_taskset_v1"
REGISTRATION_SCHEMA = "cr12_scan_frame_registration_v1"
EXECUTION_SCHEMA = "cr12_scan_execution_map_v1"
IMAGING_REGISTRATION_SCHEMA = "cr12_imaging_frame_registration_v1"
IMAGING_TARGET_SCHEMA = "cr12_imaging_execution_targets_v1"
CONVENTIONS = dict(position_units="m", quaternion_order="wxyz", scanner_forward_axis="+X",
    scanner_up_axis="+Z", pose_meaning="T_FS: scanner S in reference frame F; column vectors")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _name(value, label):
    if type(value) is not str or not value.strip():
        raise ValueError(f"Explicit {label} reference required")
    return value


def _id(value, count, label):
    if type(value) is not int or not 0 <= value < count:
        raise ValueError(f"{label} outside actual ordered identities")
    return value


@dataclass(frozen=True)
class ScanTaskSetV1:
    reference_frame: str
    scanner_frame: str
    poses: tuple
    source_ref: str
    source_sha256: str

    def __post_init__(self):
        for key in ("reference_frame", "scanner_frame", "source_ref"):
            _name(getattr(self, key), key)
        if (type(self.source_sha256) is not str or len(self.source_sha256) != 64
                or any(c not in "0123456789abcdef" for c in self.source_sha256)):
            raise ValueError("Source SHA256 required")
        rows = []
        for pose in self.poses:
            row = pc._array(pose, (7,), "external scanner pose")
            pc.pose_from_wxyz(row[:3], row[3:])  # Original CR12 quaternion tolerance.
            rows.append(tuple(float(x) for x in row))
        if not rows:
            raise ValueError("A taskset must contain external poses")
        object.__setattr__(self, "poses", tuple(rows))

    @property
    def task_ids(self):
        return tuple(range(len(self.poses)))

    @property
    def no_claim(self):
        return len(self.poses)

    def document(self):
        return dict(schema=SCHEMA, conventions=dict(CONVENTIONS), reference_frame=self.reference_frame,
            scanner_frame=self.scanner_frame,
            tasks=[dict(task_id=t, pose=list(p)) for t, p in enumerate(self.poses)])

    @property
    def taskset_sha256(self):
        # Semantic identity excludes machine-specific path and source encoding.
        return _digest(self.document())

    def pose(self, task_id):
        return pc.pose_from_wxyz(self.poses[_id(task_id, len(self.poses), "task_id")][:3],
            self.poses[task_id][3:])


def load_taskset_csv(path, *, reference_frame, scanner_frame):
    """Name this CSV's source world/scanner; do not register them to Native yet."""
    loaded = load_fixed_viewpoint_csv(path)
    return ScanTaskSetV1(reference_frame, scanner_frame, loaded.poses,
        f"{VIEWPOINT_CSV_FORMAT}:{loaded.path}", hashlib.sha256(loaded.path.read_bytes()).hexdigest())


def load_taskset_json(path):
    raw = Path(path).read_bytes()
    value = json.loads(raw.decode("utf-8-sig"))
    if value.get("schema") != SCHEMA or value.get("conventions") != CONVENTIONS:
        raise ValueError("Unsupported scan viewpoint schema/conventions")
    rows = value["tasks"]
    if any(type(row["task_id"]) is not int or row["task_id"] != t for t, row in enumerate(rows)):
        raise ValueError("Task IDs must remain contiguous and in file order")
    return ScanTaskSetV1(value["reference_frame"], value["scanner_frame"], tuple(row["pose"] for row in rows),
        str(path), hashlib.sha256(raw).hexdigest())


def registered_world_goals(taskset, registration):
    """T_WS = T_WF @ T_FV @ T_VS; all registration transforms are supplied.

    V is the external scanner frame, S the existing CR12 scanner frame. The
    original Camera mount then supplies T_SC separately; this is not T_WC.
    No default identity, scale factor or inferred look-at is applied.
    """
    if not isinstance(taskset, ScanTaskSetV1) or not isinstance(registration, dict):
        raise ValueError("Taskset and explicit frame registration required")
    if (registration.get("schema") != REGISTRATION_SCHEMA
            or registration.get("taskset_sha256") != taskset.taskset_sha256
            or registration.get("reference_frame") != taskset.reference_frame
            or registration.get("scanner_frame") != taskset.scanner_frame):
        raise ValueError("Registration taskset/frame identity differs")
    for key in ("scene_ref", "native_world_frame", "native_scanner_frame", "camera_mount_ref", "registration_source"):
        _name(registration.get(key), key)
    world_from_reference = pc._transform(registration["T_WF"], "T_WF")
    input_scanner_from_native_scanner = pc._transform(registration["T_VS"], "T_VS")
    return tuple(world_from_reference @ taskset.pose(t) @ input_scanner_from_native_scanner for t in taskset.task_ids)


def compile_execution_inputs(taskset, registration, execution):
    """Compile supplied allowed pairs/stations for existing CR12 consumers.

    An omitted pair is static false only when the input explicitly declares a
    complete allowed set. No reachability rule, cost threshold or failed-pair
    fact is inferred. This function does not construct SharedTaskScenario.
    """
    goals = registered_world_goals(taskset, registration)
    if (not isinstance(execution, dict) or execution.get("schema") != EXECUTION_SCHEMA
            or execution.get("taskset_sha256") != taskset.taskset_sha256
            or execution.get("scene_ref") != registration["scene_ref"]
            or execution.get("pair_semantics") != "complete_allowed_set"):
        raise ValueError("Execution taskset/scene/allowed-pair semantics differ")
    _name(execution.get("feasibility_source"), "feasibility_source")
    names = execution["ordered_robot_ids"]
    if not isinstance(names, (list, tuple)) or not names or any(type(x) is not str or not x for x in names) or len(set(names)) != len(names):
        raise ValueError("Unique ordered robot identities required")
    feasible = np.zeros((len(names), len(goals)), dtype=bool)
    stations = {}
    for pair in execution["pairs"]:
        r, t = _id(pair["robot_id"], len(names), "robot_id"), _id(pair["task_id"], len(goals), "task_id")
        if (r, t) in stations or pair.get("station_frame") != "WORLD / AGV link origin":
            raise ValueError("Duplicate pair or incorrect station frame")
        _name(pair.get("station_source"), "station_source")
        station = pc._array(pair["station_xyzyaw"], (4,), "station_xyzyaw")
        stations[r, t] = tuple(float(x) for x in station)
        feasible[r, t] = True
    return dict(taskset_sha256=taskset.taskset_sha256, registration_sha256=_digest(registration),
        execution_sha256=_digest(execution), ordered_robot_ids=tuple(names), task_ids=taskset.task_ids,
        no_claim=taskset.no_claim, world_goals=goals, feasible_mask=feasible, stations=stations,
        evidence_scope="SUPPLIED_MAPPING_COMPILED_NOT_NATIVE_VERIFIED")


def derive_imaging_execution_targets(taskset, registration, *, scenario):
    """Keep external viewing intent distinct from CR12 scanner/EE targets.

    F/V are the original data reference/view frames. Explicit T_WF and T_VC
    define desired Camera world-style (+X forward/+Z up) pose T_WC. The old
    Runtime's mount resolver supplies T_SC; callers cannot supply that mount.
    A virtual-scanner look-at source remains such a source, not Camera readback.
    No Stage, camera, reachability or physical acceptance check happens here.
    """
    from _cr12_camera_mount import resolve_scenario_mount, usd_camera_transform
    from _cr12_shared_task_scenario import require_scenario
    from _cr12_transport_envelope import DEFAULT_URDF

    if (not isinstance(taskset, ScanTaskSetV1) or not isinstance(registration, dict)
            or registration.get("schema") != IMAGING_REGISTRATION_SCHEMA
            or registration.get("taskset_sha256") != taskset.taskset_sha256
            or registration.get("reference_frame") != taskset.reference_frame
            or registration.get("scanner_frame") != taskset.scanner_frame
            or registration.get("target_semantics") != "camera_world_axes_pose"):
        raise ValueError("Imaging registration taskset/frame/target semantics differ")
    for key in ("scene_ref", "native_world_frame", "native_scanner_frame", "registration_source", "source_pose_semantics"):
        _name(registration.get(key), key)
    if any(key in registration for key in ("T_SC", "T_ES", "T_EC")):
        raise ValueError("Camera mount comes from the existing Runtime configuration")
    t_wf = pc._transform(registration["T_WF"], "T_WF")
    t_vc = pc._transform(registration["T_VC"], "T_VC")
    require_scenario(scenario)
    mount = resolve_scenario_mount(DEFAULT_URDF, scenario)
    mount_record = mount.record()
    t_vs = t_vc @ pc.inverse_pose(mount.t_sc)
    execution_registration = dict(schema=REGISTRATION_SCHEMA, taskset_sha256=taskset.taskset_sha256,
        reference_frame=taskset.reference_frame, scanner_frame=taskset.scanner_frame,
        scene_ref=registration["scene_ref"], native_world_frame=registration["native_world_frame"],
        native_scanner_frame=registration["native_scanner_frame"], camera_mount_ref=mount.name,
        registration_source=registration["registration_source"], T_WF=t_wf.tolist(), T_VS=t_vs.tolist())
    scanner_goals = registered_world_goals(taskset, execution_registration)
    targets = []
    for t, scanner in enumerate(scanner_goals):
        desired_camera = t_wf @ taskset.pose(t) @ t_vc
        ee = pc.ee_from_scanner(scanner)
        targets.append(dict(task_id=t, original_pose=list(taskset.poses[t]),
            desired_camera_world=desired_camera.tolist(), execution_scanner_world=scanner.tolist(),
            execution_end_effector_world=ee.tolist(),
            desired_camera_usd_world=usd_camera_transform(desired_camera).tolist()))
    return dict(schema=IMAGING_TARGET_SCHEMA, taskset_sha256=taskset.taskset_sha256,
        source_ref=taskset.source_ref, source_sha256=taskset.source_sha256,
        source_pose_semantics=registration["source_pose_semantics"],
        source_reference_frame=taskset.reference_frame, source_scanner_frame=taskset.scanner_frame,
        target_semantics=registration["target_semantics"], registration_sha256=_digest(registration),
        T_WF=t_wf.tolist(), T_VC=t_vc.tolist(), mount=mount_record, mount_sha256=_digest(mount_record),
        mount_scenario_identity=scenario.identity(),
        mount_evidence_kind="EXISTING_RUNTIME_CONFIGURATION_NOT_NEW_STAGE_READBACK",
        execution_registration=execution_registration, tasks=targets,
        evidence_scope="CPU_GEOMETRIC_DERIVATION_NOT_NATIVE_MAPPING_ACCEPTANCE")


def compile_imaging_execution_inputs(taskset, registration, execution, *, scenario):
    """Reuse the original explicit Pair/station compiler, retaining both goals."""
    imaging = derive_imaging_execution_targets(taskset, registration, scenario=scenario)
    result = compile_execution_inputs(taskset, imaging["execution_registration"], execution)
    result["imaging_targets"] = imaging
    return result

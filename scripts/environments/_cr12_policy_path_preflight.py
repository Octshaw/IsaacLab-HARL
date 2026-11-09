"""Read-only, NumPy-only path admission for the fixed CR12 policy fixture.

This is nominal kinematics with an ideal actuator, NOT a PhysX simulation or a
proof of actual tracking. It imports the production FK, reference, command
integrator, arrival monitor and AABB guard, but never the task package or Kit.
The independent whole-trust-box enclosure covers arbitrary relative robot
progress, including policy waits; it does not prove whole-box self-collision
safety or reachability from arbitrary joint configurations.
"""
from __future__ import annotations

import hashlib
import itertools
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

import _cr12_asset_math as am
import _cr12_pose_control as pc
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_runtime_support import _check_geometry


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_USD = ROOT / "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd"
PROFILE = "cr12_partitioned_m2n4_policy_eval_v1"
CONTACT_OFFSET = .002
LAYOUT_CLEARANCE = .25
EXPECTED_MASK = np.array([[[True, True, False, False], [False, False, True, True]]])


class PolicyPathPreflightError(RuntimeError):
    category = "policy_path_preflight"


def _require(condition, message):
    if not condition:
        raise PolicyPathPreflightError(message)


def _roots(instance_specs):
    roots = []
    for robot in (0, 1):
        root = np.eye(4)
        root[:3, 3] = [0., 2.*robot, .053]
        roots.append(root)
    if instance_specs is not None:
        specs = tuple(instance_specs)
        _require(len(specs) == 2 and [s.get("robot_id") for s in specs] == [0, 1],
                 "Exactly the ordered fixed robots 0 and 1 are required")
        for index, spec in enumerate(specs):
            _require(np.array_equal(np.asarray(spec.get("expected_root_pose")), roots[index]),
                     "A changed root is outside the admitted fixed layout")
            _require(spec.get("prim_path") == f"/World/CR12_{index}",
                     "A changed robot namespace is outside this fixture")
    return roots


def _read_assets(usd_path):
    usd = Path(usd_path).resolve(strict=True)
    _require(usd == DEFAULT_USD.resolve(), "Only the existing fixed_lift0_v1 USD is admitted")
    names = [usd, *(usd.parent / "configuration" / f"cr12_fixed_lift0_{kind}.usd"
                    for kind in ("base", "physics", "sensor"))]
    layers = []
    for path in names:
        _require(path.is_file(), f"Missing required v1 layer: {path}")
        with path.open("rb") as stream:
            header = stream.read(8)
        _require(header == b"PXR-USDC", f"Unexpected v1 USD header: {path}")
        layers.append({"path": str(path), "size_bytes": path.stat().st_size,
                       "header": header.decode("ascii")})
    urdf = usd.parent.parent / "cr12_fixed_lift0.urdf"
    document = ET.parse(urdf).getroot()
    colliders, dependencies = [], []
    for link in document.findall("link"):
        for node in (*link.findall("visual"), *link.findall("collision")):
            mesh = node.find("geometry/mesh")
            _require(mesh is not None, "The fixed fixture requires explicit mesh geometry")
            path = (urdf.parent / mesh.get("filename")).resolve(strict=True)
            _require(path.is_file() and path.stat().st_size > 0, f"Missing direct mesh: {path}")
            dependencies.append(str(path))
            if node.tag != "collision":
                continue
            origin, rpy = am._origin(node)
            geometry = {"filename": str(path), "scale": am._vector(mesh, "scale", "1 1 1"),
                        "origin_xyz": origin, "origin_rpy": rpy}
            lower, upper = am.geometry_body_bounds(geometry)
            colliders.append({"body": link.get("name"), "path": node.get("name"),
                              "local_bbox_min": lower, "local_bbox_max": upper})
    _require(len(dependencies) == 20 and len(colliders) == 10,
             "Expected exactly 20 direct geometry references and 10 collision shapes")
    _require({c["body"] for c in colliders} == set(pc.BODY_NAMES), "Missing collision body")
    return urdf, colliders, {"usd_layers": layers, "derived_urdf": str(urdf),
        "derived_sha256": hashlib.sha256(urdf.read_bytes()).hexdigest(),
        "direct_mesh_references": dependencies,
        "usd_composition_reparsed": False,
        "scope": "four known required USDC files and current URDF direct meshes exist; no USD/Kit import"}


def _shape_math(model, colliders):
    corners, levers = [], []
    for collider in colliders:
        vertices = np.asarray(list(itertools.product(*zip(collider["local_bbox_min"],
                                                         collider["local_bbox_max"]))), dtype=np.float64)
        count = pc.BODY_NAMES.index(collider["body"])
        radius = float(np.linalg.norm(vertices, axis=1).max())
        corners.append(vertices)
        levers.append(np.asarray([sum(np.linalg.norm(v) for v in model.origins[j+1:count]) + radius
                                  for j in range(count)]))
    return corners, levers


def _world_bounds(colliders, corners, poses):
    boxes = []
    for collider, vertices in zip(colliders, corners):
        transform = poses[collider["body"]]
        world = vertices @ transform[:3, :3].T + transform[:3, 3]
        boxes.append((world.min(axis=0), world.max(axis=0)))
    return np.asarray(boxes)


def _radius(levers, angles):
    return float(np.sum(2*np.sin(np.asarray(angles[:len(levers)])*.5)*levers))


def _cross_trust_envelope(model, colliders, corners, levers, roots):
    """Telescoping rotation bound, independent per robot/shape/progress."""
    angles = np.radians(pc.FORMAL_PROFILE.trust_degrees)
    radii = np.array([_radius(lever, angles) for lever in levers])
    envelopes = []
    for root in roots:
        boxes = _world_bounds(colliders, corners, model.forward(np.zeros(6), root))
        boxes[:, 0] -= radii[:, None] + CONTACT_OFFSET
        boxes[:, 1] += radii[:, None] + CONTACT_OFFSET
        envelopes.append(boxes)
    gaps = [float(envelopes[1][j, 0, 1]-envelopes[0][i, 1, 1])
            for i in range(len(colliders)) for j in range(len(colliders))]
    _require(min(gaps) >= LAYOUT_CLEARANCE,
             "Full independent trust boxes do not retain the reviewed 0.25 m layout clearance")
    return {"axis": "Y", "cross_shape_pairs": len(gaps),
        "minimum_margin_expanded_gap_m": min(gaps), "required_layout_clearance_m": LAYOUT_CLEARANCE,
        "trust_degrees_per_joint": list(pc.FORMAL_PROFILE.trust_degrees),
        "nominal_anchor_q_rad": [0.]*6, "per_shape_displacement_bound_m": radii.tolist(),
        "all_relative_progress_and_waits": True,
        "root_bounds": [{"min": boxes[:, 0].min(axis=0).tolist(),
                         "max": boxes[:, 1].max(axis=0).tolist()} for boxes in envelopes],
        "formula": "sum_j 2*sin(abs(delta_q_j)/2)*(sum(norm(origin_k),k=j+1..body-1)+max(norm(local_bbox_corner)))",
        "limitation": "nominal fixed-root FK; not a whole-box self/ground, tracking or PhysX proof"}


def _nominal_dls(model, q, root, scanner_reference):
    """NumPy reproduction of DiffIK's pose/DLS lambda=.01 mathematics.

    Source: isaaclab/controllers/differential_ik.py compute and DLS branch.
    Unlike runtime native readback this uses analytic end-origin Jacobians and
    float64 arithmetic. No claim of exact native/float32 numerical equivalence.
    """
    poses = model.forward(q, root)
    actual = pc.in_root(root, poses["link_6"])
    desired = pc.in_root(root, pc.ee_from_scanner(scanner_reference))
    relative = np.eye(4)
    relative[:3, :3] = desired[:3, :3] @ actual[:3, :3].T
    quaternion = pc.pose_to_wxyz(relative)[1]
    sine = float(np.linalg.norm(quaternion[1:]))
    rotation_error = np.zeros(3) if sine < 1e-15 else quaternion[1:] * (2*math.atan2(sine, quaternion[0])/sine)
    error = np.r_[desired[:3, 3]-actual[:3, 3], rotation_error]
    jacobian = model.jacobians(q, np.eye(4), np.zeros(3))[0]
    return q + jacobian.T @ np.linalg.solve(jacobian @ jacobian.T + .01**2*np.eye(6), error)


def _continuous_nominal_geometry(model, colliders, corners, levers, root, before, after):
    """Bound straight interpolation between two ideal-actuator q samples."""
    center = (before+after)*.5
    boxes = _world_bounds(colliders, corners, model.forward(center, root))
    half_difference = np.abs(after-before)*.5
    radii = np.array([_radius(lever, half_difference) for lever in levers])
    boxes[:, 0] -= radii[:, None]
    boxes[:, 1] += radii[:, None]
    min_ground, min_pair = math.inf, math.inf
    for index, collider in enumerate(colliders):
        if collider["body"] != "agv":
            min_ground = min(min_ground, float(boxes[index, 0, 2]))
    _require(min_ground >= -1e-6, "Nominal between-sample enclosure crosses ground")
    for left, right in itertools.combinations(range(len(colliders)), 2):
        if abs(pc.BODY_NAMES.index(colliders[left]["body"])-pc.BODY_NAMES.index(colliders[right]["body"])) <= 1:
            continue
        gap = float(np.max(np.maximum(boxes[right, 0]-boxes[left, 1],
                                      boxes[left, 0]-boxes[right, 1])-2*CONTACT_OFFSET))
        _require(gap >= 0., "Nominal between-sample forbidden self AABBs overlap")
        min_pair = min(min_pair, gap)
    return min_ground, min_pair


def _check_sequence(model, colliders, corners, levers, root, robot_id, order):
    q, dq = np.zeros(6), np.zeros(6)
    integrator = pc.CommandIntegrator(q)
    initial = pc.scanner_from_ee(model.forward(q, root)["link_6"])
    targets = (pc.FrozenPoseTarget(initial).target, initial)
    requests = []
    minimum_ground = minimum_self = math.inf
    max_raw = max_command_step = max_speed = max_joint = 0.
    checks = 0
    for local_task in order:
        actual = pc.scanner_from_ee(model.forward(q, root)["link_6"])
        segment = FrozenPoseSegment(actual, targets[local_task])
        monitor = pc.PoseMonitor()
        generation_start = integrator.generation
        for tick in range(1, pc.MAX_STEPS+1):
            reference = segment.reference(tick*pc.DT)
            proposal = integrator.propose(q, dq, _nominal_dls(model, q, root, reference))
            for _, poses in model.sanity_samples(q, proposal.q, root):
                _check_geometry(colliders, poses, CONTACT_OFFSET)
                checks += 1
            lower, gap = _continuous_nominal_geometry(model, colliders, corners, levers, root, q, proposal.q)
            minimum_ground, minimum_self = min(minimum_ground, lower), min(minimum_self, gap)
            max_raw = max(max_raw, float(np.max(np.abs(proposal.raw_delta))))
            max_command_step = max(max_command_step, float(np.max(np.abs(proposal.q-q))))
            integrator.commit(proposal, proposal.q, proposal.dq)
            # Explicit ideal-actuator assumption: these are NOT native states.
            q, dq = proposal.q.astype(np.float64), proposal.dq.astype(np.float64)
            integrator.check_actual(q, dq)
            max_speed = max(max_speed, float(np.max(np.abs(dq))))
            max_joint = max(max_joint, float(np.max(np.abs(q))))
            poses = model.forward(q, root)
            _check_geometry(colliders, poses, CONTACT_OFFSET)
            checks += 1
            result = monitor.observe(tick, tick*pc.DT, pc.scanner_from_ee(poses["link_6"]),
                                     reference, targets[local_task], dq)
            if monitor.reached:
                break
        _require(monitor.reached, "A mask-allowed nominal sequence did not reach the existing arrival criteria")
        requests.append({"task_id": 2*robot_id+local_task, "ideal_ticks_to_arrival": tick,
                         "integrator_generation_start": generation_start,
                         "integrator_generation_end": integrator.generation,
                         "position_error_m": result["position_error_m"],
                         "orientation_error_rad": result["orientation_error_rad"],
                         "stable_samples": monitor.stable_count,
                         "start_scanner": actual.tolist(), "target_scanner": targets[local_task].tolist()})
    return {"robot_id": robot_id, "task_order": [2*robot_id+t for t in order], "requests": requests,
        "production_AABB_checks": checks, "minimum_arm_ground_bound_m": minimum_ground,
        "minimum_forbidden_self_separation_bound_m": minimum_self,
        "maximum_abs_joint_rad": max_joint, "maximum_raw_DLS_update_rad": max_raw,
        "maximum_command_step_rad": max_command_step, "maximum_command_velocity_rad_s": max_speed,
        "controller_integrator_continuous": True,
        "scope": "two nominal pose segments; independent of Camera timing; actual guards remain mandatory"}


def run_policy_path_preflight(*, usd_path=DEFAULT_USD, instance_specs=None, feasible_mask=None):
    """Return compact JSON-safe PASS evidence; raise for any excluded candidate.

    Inputs must match the fixed profile exactly; no mask narrowing or runtime
    action substitution is performed here. Caller owns serialization and the
    final App admission. This function writes no files and consumes no RNG.
    """
    roots = _roots(instance_specs)
    mask = EXPECTED_MASK if feasible_mask is None else np.asarray(feasible_mask)
    _require(mask.dtype == np.bool_ and np.array_equal(mask, EXPECTED_MASK),
             "The complete fixed partition mask must remain unchanged")
    urdf, colliders, assets = _read_assets(usd_path)
    model = pc.KinematicModel.from_derived_urdf(urdf)
    corners, levers = _shape_math(model, colliders)
    cross = _cross_trust_envelope(model, colliders, corners, levers, roots)
    sequences = [_check_sequence(model, colliders, corners, levers, roots[robot], robot, order)
                 for robot in (0, 1) for order in ((0, 1), (1, 0))]
    return {"status": "NOMINAL_PATH_PREFLIGHT_PASS", "passed": True, "profile": PROFILE,
        "physics_runtime_performed": False, "assets": assets,
        "feasible_mask": mask.tolist(), "sequences": sequences, "cross_robot_envelope": cross,
        "covered_initial_choice_combinations": [[a, b] for a in (0, 1) for b in (2, 3)],
        "deterministic_stagger_required": False,
        "limits": ["No Kit, torch, USD composition, CUDA, Camera, policy or PhysX execution.",
            "Ideal q follows each admitted command; no gravity/PD/friction/native Jacobian prediction.",
            "Nominal task targets use zero-joint FK; runtime freezes targets from checked actual initial scanner.",
            "Cross-robot full trust boxes cover arbitrary independent progress/waits under nominal fixed roots.",
            "Self/ground continuous bounds cover the checked ideal-actuator segments, not all of the trust box.",
            "No claim of every admissible actual handoff configuration reaching the target; runtime per-tick guards and reserve apply.",
            "Only the trajectory actually taken by the future App can gain new PhysX evidence."]}

"""Offline PHYS-R1 reconstruction. Run with -B. Writes JSON to stdout only."""
import copy
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

import numpy as np

import _cr12_asset_math as am
import _cr12_pose_control as pc

ROOT = am.REPO_ROOT
LOG = ROOT / "logs/scan_assignment"
N27 = LOG / "20261120_s3_c2_n27_gravity_torque/repro"
N30 = LOG / "20261120_s3_c2_n30_high_configuration_native_retest/repro"
M2 = LOG / "20261122_m3n50_m2_a"
CONFIG = Path(__file__).parent / "configs/cr12_physical_candidate_r1300_v1.json"
URDF = am.DEFAULT_SOURCE_URDF.parent / "derived/fixed_lift0_v1/cr12_fixed_lift0.urdf"
N24 = LOG / "20261120_s3_c2_n24_dual_target_drive/repro"
# The N27 gravity, energy and finite-difference definitions used by both audits.
G = 9.8100004196167


def gravity(model, q, root, bodies, g=G):
    """Serial accepted chain; body i has joints 0..i-1 as ancestors.

    COM xyz is already body-local. The following quaternion is principal-axis
    orientation, NOT a second rotation of that translation. Units m,kg,rad,Nm.
    """
    poses, origins, axes = model._chain(q, root)
    jacobians, centers, contributions = {}, {}, {}
    for i, name in enumerate(poses):
        t = poses[name]
        c = t[:3, 3] + t[:3, :3] @ np.asarray(bodies[name]['com'][:3])
        jv = np.zeros((3, len(axes)))
        for j in range(i):
            jv[:, j] = np.cross(axes[j], c-origins[j])
        centers[name] = c
        jacobians[name] = jv
        contributions[name] = jv.T @ np.array([0., 0., -g*bodies[name]['mass']])
    applied = sum(contributions.values())
    potential = sum(bodies[n]['mass']*g*centers[n][2] for n in poses)
    return dict(applied=applied, hold=-applied, potential=potential,
                centers=centers, jacobians=jacobians, contributions=contributions,
                axes=np.asarray(axes), origins=np.asarray(origins))

def energy(model, q, root, bodies, g=G):
    # Separate scalar FK path: never consumes the Jacobian/contribution results.
    return sum(bodies[n]['mass']*g*(t[:3,3]+t[:3,:3]@np.asarray(bodies[n]['com'][:3]))[2]
               for n,t in model.forward(q, root).items())

def gradient(model, q, root, bodies, h, g=G):
    q=np.asarray(q, dtype=float)
    return np.array([(energy(model,q+np.eye(len(q))[j]*h,root,bodies,g)-
                      energy(model,q-np.eye(len(q))[j]*h,root,bodies,g))/(2*h)
                     for j in range(len(q))])


def read(path):
    return json.loads(path.read_bytes())


def near(actual, expected, atol=1e-10):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=atol)


def check_tensor(body):
    result = am.inertia_checks(body["inertia3x3"])
    assert result["positive_definite"] and result["triangle_valid"]


def audit_models(source, cfg):
    components = source["candidates"]
    scanner = cfg["scanner"]
    local = components["scanner"]
    near(scanner["old_mass_kg"], local["mass"])
    near(scanner["bbox_min_m"], local["bounds_min"])
    near(scanner["bbox_max_m"], local["bounds_max"])
    replacement = am.box_properties(scanner["scanner_frame"]["mass"], local["bounds_min"], local["bounds_max"])
    rot = am.rpy_matrix(scanner["rpy_link6_rad"])
    shift = scanner["translation_link6_m"]
    near(rot, pc.T_ES[:3, :3])
    near(shift, pc.T_ES[:3, 3])
    def wrist(bare, payload):
        return am.merge_properties([(bare, np.eye(3), np.zeros(3)), (payload, rot, shift)])

    baseline = source["bodies"]
    changed = dict(baseline, link_6=wrist(components["link_6"], replacement))
    for key in ("mass", "com", "inertia3x3"):
        near(wrist(components["link_6"], local)[key], baseline["link_6"][key])
        near(replacement[key], scanner["scanner_frame"][key])
        near(changed["link_6"][key], scanner["merged_link6_frame"][key])
    # Independent parallel-axis check at the link origin using only the increment.
    extra = replacement["mass"] - local["mass"]
    center = rot @ np.array(local["com"]) + shift
    def parallel(c):
        return np.dot(c, c)*np.eye(3) - np.outer(c, c)
    def about_origin(body):
        return np.array(body["inertia3x3"]) + body["mass"]*parallel(body["com"])
    near(about_origin(changed["link_6"]) - about_origin(baseline["link_6"]),
         extra * (rot @ np.array(local["inertia3x3"]) @ rot.T / local["mass"] + parallel(center)))
    near(sum(x["mass"] for x in changed.values()), sum(x["mass"] for x in components.values()) + extra)
    ros = copy.deepcopy(cfg["study_only_ros"]["local_properties"])
    for body in ros.values():
        check_tensor(body)
    ros["link_6"]["com"] = (np.array(ros["link_6"]["com"]) + cfg["study_only_ros"]["link6_offset_m"]).tolist()
    study = dict(baseline, **ros)
    models = dict(baseline=baseline, scanner_only=changed,
                  ros_links_only=dict(study, link_6=wrist(ros["link_6"], local)),
                  ros_and_scanner=dict(study, link_6=wrist(ros["link_6"], replacement)))
    for bodies in models.values():
        for body in bodies.values():
            check_tensor(body)
    return models


def historical_states():
    states = []
    def add(label, physics, q, root, reference=None):
        states.append((label, physics, q, root, reference))
    history = read(N27 / "selected_inputs.json")["states"]
    cached = read(N27 / "gravity_analysis.json")["states"]
    for s in history:
        if s["source"] == "N21" and s["robot"] == 1:
            ref = next(r for r in cached if (r["source"], r["robot"], r["physics"]) == ("N21", 1, s["physics"]))
            add("N21 r1/t29", s["physics"], s["q"], s["root_pose"], ref["hold_nm"])
    analysis = read(N30 / "analysis.json")
    assert analysis["mass_COM_equal_N27"]
    with (N30 / "six_axis_response.csv").open(newline="") as f:
        switch = next(row for row in csv.DictReader(f) if int(row["physics"]) == analysis["switch"]["clock"][0])
    s = analysis["switch"]
    near(s["q"], [float(switch[f"q{i}"]) for i in range(1, 7)])
    add("N30", s["clock"][0], s["q"], s["root_pose"], [float(switch[f"tau_hold_gravity{i}"]) for i in range(1, 7)])
    s = analysis["last_source_gravity"]
    add("N30", s["clock"][0], s["q"], s["root_pose"], s["tau_hold_gravity"])
    # The compact boundary review carries only the arrival root. Fetch two
    # indexed source records to use simultaneous root and q at the late boundaries.
    review = read(M2 / "attempt_01/m2_a_control_boundary_review.json")
    locations = {4028: (3511083895, 58959), 4029: (3511971312, 58973)}
    with (M2 / "attempt_01/episode_000/probe_trace.jsonl").open("rb") as f:
        for point in review["points"]:
            physics = point["physics"]
            if physics == 1025:
                root = review["reference"]["actual_base"]
                near(point["actual_q"], review["reference"]["q_start"])
            else:
                offset, length = locations[physics]
                f.seek(offset)
                row = json.loads(f.read(length))
                assert row["event"] == "m2_source_boundary" and row["journal_sequence"] == point["source_sequence"]
                s = next(x for x in row["samples"] if x["identity"]["root_paths"] == ["/World/CR12_1/agv"])
                assert s["clock"][0] == physics
                near(s["q"], point["actual_q"], 0)
                root = s["root_pose"]
            add("M2-A r1/t13", physics, point["actual_q"], root)
    native = next(s["bodies"] for s in history if s["source"] == "N21" and s["robot"] == 1)
    return states, native


def main():
    cfg = read(CONFIG)
    source = am.analyze_source()
    assert source["source_signature"] == cfg["source_signature"]
    receipt = M2 / "preflight/prepared.json"
    assert hashlib.sha256(receipt.read_bytes()).hexdigest() == "64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b"
    frozen = read(receipt)
    counts = {}
    for group in ("direct_input_sha256", "asset_sha256"):
        for name, digest in frozen[group].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        counts[group] = len(frozen[group])
    assert hashlib.sha256(URDF.read_bytes()).hexdigest() == cfg["baseline_derived_sha256"]
    goal = np.array(frozen["imaging"]["execution_scanner_world"], dtype="<f8")
    assert hashlib.sha256(goal.tobytes()).hexdigest() == frozen["pair"]["world_goal_sha256"]
    near(pc.T_ES, frozen["mount"]["T_ES"])
    near(goal @ frozen["mount"]["T_SC"], frozen["imaging"]["desired_camera_world"])
    models = audit_models(source, cfg)
    states, native = historical_states()
    derived = ET.parse(URDF)
    for name, body in models["baseline"].items():
        node = derived.find(f"link[@name='{name}']/inertial")
        near(float(node.find("mass").get("value")), body["mass"])
        near(list(map(float, node.find("origin").get("xyz").split())), body["com"])
        near(list(map(float, node.find("origin").get("rpy").split())), np.zeros(3))
        components = [float(node.find("inertia").get(key)) for key in ("ixx","ixy","ixz","iyy","iyz","izz")]
        near(am.inertia_matrix(components), body["inertia3x3"])
        near(body["com"], native[name]["com"][:3], 1e-7)
        near(body["mass"], native[name]["mass"], 3e-6)
        near(body["inertia3x3"], native[name]["inertia"], 1e-5)
        rotation = am.quaternion_matrix(native[name]["com"][3:], order="xyzw")
        principal = rotation.T @ np.array(native[name]["inertia"]) @ rotation
        near(principal, np.diag(np.diag(principal)), 1e-5)
    baseline_fk = pc.KinematicModel.from_derived_urdf(URDF)
    # Exercise the actual URDF reader with the complete candidate wrist inertia.
    inertial = derived.find("link[@name='link_6']/inertial")
    wrist = models["scanner_only"]["link_6"]
    inertial.find("mass").set("value", str(wrist["mass"]))
    inertial.find("origin").set("xyz", " ".join(map(str, wrist["com"])))
    for key, (i, j) in zip(("ixx","ixy","ixz","iyy","iyz","izz"), zip(*np.triu_indices(3))):
        inertial.find("inertia").set(key, str(wrist["inertia3x3"][i][j]))
    with TemporaryDirectory() as directory:
        path = Path(directory) / "candidate.urdf"
        derived.write(path)
        candidate_fk = pc.KinematicModel.from_derived_urdf(path)
    rows = []
    max_gradient_error = 0.
    for label, physics, q, root, reference in states:
        root = np.array(root)
        original = baseline_fk.forward(q, root)
        updated = candidate_fk.forward(q, root)
        for name in original:
            near(original[name], updated[name], 0)
        near(pc.scanner_from_ee(original["link_6"]), updated["link_6"] @ frozen["mount"]["T_ES"])
        row = dict(source=label, physics=physics, q=q, root_pose=root.tolist(), hold_nm={})
        for model_name, bodies in models.items():
            b = native if model_name == "baseline" else bodies
            hold = gravity(candidate_fk, q, root, b)["hold"]
            fd = gradient(candidate_fk, q, root, b, 1e-5)
            max_gradient_error = max(max_gradient_error, float(np.max(np.abs(fd - hold))))
            near(hold, fd, 2e-6)
            if reference is not None and model_name == "baseline":
                near(hold, reference, 1e-8)
            row["hold_nm"][model_name] = hold.tolist()
        rows.append(row)
    return dict(version=cfg["version"], checks="PASS", frozen_hashes=counts,
                world_goal_sha256=frozen["pair"]["world_goal_sha256"], max_gradient_error_nm=max_gradient_error,
                original_urdf=source["original"], visual_boxes=source["candidates"], joints=source["joints"],
                models=models, native_bodies=native, gravity=rows)


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, allow_nan=False))

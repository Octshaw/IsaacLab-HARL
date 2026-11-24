"""Offline R2 audit. Read pinned sources and compact R1 evidence, emit JSON on stdout."""
import hashlib
from itertools import product
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from scipy.spatial.transform import Rotation

import audit_cr12_physical_candidate as r1
from _cr12_asset_math import inertia_matrix

ROOT = r1.ROOT
REPRO = r1.LOG / "20261123_cr12_phys_r2/repro"
CONFIG = r1.CONFIG.with_name("cr12_physical_dynamics_candidate_r2_v1.json")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vector(node, attr):
    return np.fromstring(node.get(attr), sep=" ")


def geometry(link, source, official, scale):
    """Compare support distances at declared mesh placement, without registration."""
    name = link["project"]
    mesh = next(x for x in source["geometries"][name] if x["source_link"] == name and x["kind"] == "visual")
    project = r1.am._vertices(Path(mesh["filename"])) * mesh["scale"]
    assert sha(official) == link["official_mesh_sha256"]
    raw = official.read_bytes()
    triangles = int.from_bytes(raw[80:84], "little")
    assert len(raw) == 84 + triangles * 50
    points = np.ndarray((triangles, 3, 3), dtype="<f4", buffer=raw, offset=96,
                        strides=(50, 12, 4)).reshape(-1, 3) * scale
    directions = np.array([d for d in product((-1, 0, 1), repeat=3) if any(d)], dtype=float)
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    delta = (points @ directions.T).max(axis=0) - (project @ directions.T).max(axis=0)
    shift = np.array(link["chain_frame_offset_in_project_m"])
    return dict(local_bounds_max_difference_mm=1000*max(abs(points.min(0)-project.min(0)).max(),
                                                        abs(points.max(0)-project.max(0)).max()),
                local_support_max_difference_mm=1000*abs(delta).max(),
                chain_aligned_support_max_difference_mm=1000*abs(delta + directions @ shift).max())


def verify_joint(joint, expected):
    assert joint.find("parent").get("link") == expected["parent"]
    assert joint.find("child").get("link") == expected["child"]
    r1.near(vector(joint.find("origin"), "xyz"), expected["xyz_m"])
    r1.near(vector(joint.find("origin"), "rpy"), expected["rpy_rad"])
    r1.near(vector(joint.find("axis"), "xyz"), expected["axis"])
    r1.near([float(joint.find("limit").get(key)) for key in ("lower", "upper")], expected["limits_rad"])


def main():
    cfg = r1.read(CONFIG)
    for name, digest in cfg["baseline_sha256"].items():
        assert sha(ROOT / name) == digest, name
    frozen = r1.read(r1.M2 / "preflight/prepared.json")
    for group in ("direct_input_sha256", "asset_sha256"):
        for name, digest in frozen[group].items():
            assert sha(ROOT / name) == digest, name
    assert sha(r1.URDF) == cfg["derived_urdf_sha256"]
    saved = r1.read(r1.LOG / "20261123_cr12_phys_r1/repro/physical_audit.json")
    source = r1.am.analyze_source()
    old = r1.read(r1.CONFIG)
    assert source["source_signature"] == old["source_signature"]
    models = r1.audit_models(source, old)
    drives = cfg["candidates"]
    base, test = drives["D0"], drives["D1"]
    pd = r1.read(CONFIG.with_name("cr12_pd_runtime_reference_v1.json"))["pd_selection"]
    for k, p in (("kp","stiffness"), ("kd","damping"), ("max_force_nm","effort_limits"),
                 ("max_joint_velocity_rad_s","velocity_limit")):
        r1.near(base[k], pd[p])
    admission = r1.read(r1.N24 / "initialization_extract.json")
    native = next(x["row"]["evidence"]["joints"] for x in admission["rows"]
                  if x["row"]["event"] == "mounted_parameter_admission" and x["row"]["robot_id"] == 1)
    for k, getter in (("kp","stiffnesses"),("kd","dampings"),("max_force_nm","max_forces"),
                      ("friction","friction_coefficients"),("armature","armatures"),
                      ("max_joint_velocity_rad_s","max_velocities")):
        r1.near(native["get_dof_"+getter], base[k], 1e-7)
    assert test["classification"] == "EXPERIMENTAL_DRIVE_HYPOTHESIS" and test["continuous_torque"] == "UNKNOWN"
    assert test["inherits"] == "B0" and test["changed_property"] == "max_force_nm"
    assert test["changed_joints"] == [2, 3] and not {"kp","kd","max_joint_velocity_rad_s"}.intersection(test)
    ds = cfg["drive_sources"]
    refs = np.minimum(ds["manual_joint_overload_limit_nm"], ds["ros_effort_nm"])
    ratio = np.max(np.array(base["max_force_nm"])[1:3] / refs[1:3])
    fraction = float(2**(np.floor(np.log2(ratio))+1))
    r1.near(fraction, test["fraction_of_lower_reference"])
    limits = np.array(base["max_force_nm"], dtype=float)
    limits[1:3] = fraction * refs[1:3]
    r1.near(test["max_force_nm"], limits)
    assert not cfg["production_default"] and not cfg["future_native"]["approved"]
    assert not drives["combined"]["enabled"] and drives["I1"]["classification"] == "STUDY_ONLY"
    xacro = REPRO / "official/xMateCR12.urdf.xacro"
    assert sha(xacro) == cfg["sources"]["ros"]["sha256"]
    official = ET.parse(xacro)
    project = ET.parse(r1.am.DEFAULT_SOURCE_URDF)
    assert official.find("link[@name='xMateCR12_base']/inertial") is None
    assert official.find("link[@name='scanner']") is None
    partial = dict(models["baseline"])
    shape = {}
    for index, link in enumerate(cfg["mapping"], 1):
        name = link["project"]
        original = official.find(f"link[@name='{link['official']}']")
        joint = official.find(f"joint[@name='joint{index}']")
        local_joint = project.find(f"joint[@name='joint_{index}']")
        verify_joint(joint, link["official_joint"])
        verify_joint(local_joint, link["project_joint"])
        r1.near(native["get_dof_limits"][index-1], link["project_joint"]["limits_rad"], 5e-7)
        r1.near(vector(joint.find("axis"), "xyz") * link["q_ros_over_project"], link["project_joint"]["axis"])
        r1.near(float(joint.find("limit").get("effort")), ds["ros_effort_nm"][index-1])
        r1.near(np.rad2deg(float(joint.find("limit").get("velocity"))), ds["manufacturer_max_speed_deg_s"][index-1])
        r1.near(float(local_joint.find("limit").get("effort")), ds["project_original_effort_nm"][index-1])
        props = link["official_mass_properties"]
        inertial = original.find("inertial")
        r1.near(float(inertial.find("mass").get("value")), props["mass"])
        r1.near(vector(inertial.find("origin"), "xyz"), props["com"])
        r1.near(vector(inertial.find("origin"), "rpy"), np.zeros(3))
        tensor = inertia_matrix([float(inertial.find("inertia").get(k)) for k in ("ixx","ixy","ixz","iyy","iyz","izz")])
        r1.near(tensor, props["inertia3x3"])
        r1.check_tensor(props)
        visual = original.find("visual")
        r1.near(vector(visual.find("origin"), "rpy"), np.zeros(3))
        r1.near(vector(visual.find("origin"), "xyz"), np.zeros(3))
        mesh = visual.find("geometry/mesh")
        assert mesh.get("filename").endswith("/" + link["official"] + ".stl")
        shape[name] = geometry(link, source, REPRO / f"official/link{index}.stl", vector(mesh, "scale"))
        if link["use_in_partial_I1"]:
            assert link["geometry_mapping_status"] == "MAPPED_WITH_EVIDENCE"
            partial[name] = props
    selected = [link["project"] for link in cfg["mapping"] if link["use_in_partial_I1"]]
    assert selected == drives["I1"]["replace_bare_links"] == list(r1.am.BODY_NAMES[1:6])
    assert cfg["mapping"][-1]["geometry_mapping_status"] == "MAPPING_UNRESOLVED"
    assert tuple(partial) == r1.am.BODY_NAMES and partial["link_6"] is models["baseline"]["link_6"]
    total_mass = sum(b["mass"] for b in partial.values())
    delta_mass = sum(partial[n]["mass"] - source["candidates"][n]["mass"] for n in selected)
    r1.near(total_mass, drives["B0"]["mass_kg"] + delta_mass)
    goal = np.array(frozen["imaging"]["execution_scanner_world"], dtype="<f8")
    assert hashlib.sha256(goal.tobytes()).hexdigest() == frozen["pair"]["world_goal_sha256"] == saved["world_goal_sha256"]
    r1.near(r1.pc.T_ES, frozen["mount"]["T_ES"])
    r1.near(goal @ frozen["mount"]["T_SC"], frozen["imaging"]["desired_camera_world"])
    model = r1.pc.KinematicModel.from_derived_urdf(r1.URDF)
    rows = []
    max_frame_error, max_gradient_error = 0., 0.
    for state in saved["gravity"]:
        q, root = state["q"], np.array(state["root_pose"])
        poses = model.forward(q, root)
        world = root.copy()
        world[:3, 3] += world[:3, :3] @ model.origins[0]  # project agv to arm base at lift=0
        for i, link in enumerate(cfg["mapping"]):
            joint = link["official_joint"]
            world[:3, 3] += world[:3, :3] @ joint["xyz_m"]
            angle = q[i] * link["q_ros_over_project"]
            world[:3, :3] = world[:3, :3] @ Rotation.from_rotvec(np.array(joint["axis"])*angle).as_matrix()
            local = np.eye(4)
            local[:3,:3] = Rotation.from_euler("xyz", link["frame_rotation_rpy_rad"]).as_matrix()
            local[:3,3] = link["chain_frame_offset_in_project_m"]
            project_pose = poses[link["project"]]
            max_frame_error = max(max_frame_error, float(np.max(abs(project_pose @ local - world))))
            r1.near(project_pose @ local, world)
            props = link["official_mass_properties"]
            c = np.r_[props["com"], 1.]
            r1.near(world @ c, project_pose @ (local @ c))
            R = world[:3,:3]
            Q = project_pose[:3,:3] @ local[:3,:3]
            r1.near(R @ props["inertia3x3"] @ R.T, Q @ props["inertia3x3"] @ Q.T)
        result = {}
        for name, bodies in (("B0", saved["native_bodies"]), ("S1",models["scanner_only"]),
                             ("I1_partial",partial), ("D1",saved["native_bodies"])):
            hold = r1.gravity(model, q, root, bodies)["hold"]
            ref = state["hold_nm"]
            if name in ("B0","D1","S1"):
                r1.near(hold, ref["scanner_only" if name == "S1" else "baseline"])
            else:
                error = float(max(abs(r1.gradient(model,q,root,bodies,1e-5) - hold)))
                max_gradient_error = max(max_gradient_error, error)
                r1.near(error, 0., 2e-6)
            result[name] = hold.tolist()
        r1.near(result["D1"],result["B0"],0)
        rows.append(dict(source=state["source"], physics=state["physics"], hold_nm=result))
    return dict(config_sha256=sha(CONFIG), geometry=shape, I1_partial_kg=total_mass,
                frame_max_abs_matrix_error=max_frame_error, I1_max_abs_gradient_error_nm=max_gradient_error,
                frozen_files={k:len(frozen[k]) for k in ("direct_input_sha256","asset_sha256")},
                gravity=rows, native_verified=False)


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False, indent=2))

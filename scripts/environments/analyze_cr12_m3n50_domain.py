"""Offline Layout-B training-contract station and route study. No physics owner."""
import argparse
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

CONFIG = Path(__file__).resolve().parent / "configs"
MAP_NAME = "cr12_layout_b_m3n50_cpu_candidate_v1.json"


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def route(start, end, peers, bounds, radius, speed):
    from _cr12_transport_path import _point_segment_distance, _segment_box_distance
    from _cr12_native_time import NATIVE_DT

    distance = math.dist(start[:2], end[:2])
    yaw = (end[3] - start[3] + math.pi) % (2 * math.pi) - math.pi
    move = max(900, math.ceil(max(900 * NATIVE_DT, 1.875 * distance / speed,
                                  1.875 * abs(yaw) / .15) / NATIVE_DT))
    gap = _segment_box_distance(start, end, bounds[0], bounds[1]) - radius
    peer_gap = min(_point_segment_distance(p, start, end) - 2 * radius for p in peers)
    return dict(distance_m=distance, yaw_rad=yaw, nominal_submissions=move + 3,
                workpiece_gap_m=gap, parked_peer_gap_m=peer_gap, base_screen=bool(min(gap, peer_gap) > 0))


def alternatives(task, original, goal, controlled):
    from _cr12_pose_control import ee_from_scanner

    yield "base.tasks", original
    if task in controlled:
        yield "controlled.tasks", controlled[task]
    # Place the station relative to the unmodified EE target. Test a wider
    # lateral approach only for the five priority tasks.
    offsets = [(0., .9), (0., 1.10)]
    if task in (1, 2, 23, 29, 43):
        offsets += [(sign * math.pi / 3, .95) for sign in (-1, 1)]
    ee = ee_from_scanner(goal)
    for angle, reach in offsets:
        yaw = original[3] + angle
        rot = np.array([[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]])
        xy = ee[:2, 3] - rot @ [reach, -.15]
        yield f"EE_local_xy=({reach},-0.15);yaw_offset={angle:.8f}", [*xy, original[2], yaw]


def source_context(inputs):
    from scipy.spatial import ConvexHull
    import _cr12_asset_math as am
    from _cr12_authored_collision_refinement import CollisionSnapshot, RefinementContext
    from _cr12_transport_envelope import load_cr12_geometry
    from _cr12_demo_spec import PROFILE

    snapshots = []
    colliders = inputs["colliders"]
    for item in colliders:
        shape = next(g for g in inputs["geometries"][item["body"]] if g["name"] == item["shape_id"])
        points = am._vertices(Path(shape["filename"])) * shape["scale"]
        points = points @ am.rpy_matrix(shape["origin_rpy"]).T + shape["origin_xyz"]
        # Extreme vertices suffice for the same convex support function.
        hull = points[ConvexHull(points).vertices]
        snapshots.append(CollisionSnapshot.from_mesh_points(item, hull, np.eye(4), body_path=item["body"],
            scene_path="CPU", approximation="source convex support", provenance="derived URDF OBJ",
            profile=PROFILE))
    return dict(info=dict(colliders=colliders), geometry=dict(colliders=colliders),
                _collision_refiner=RefinementContext("OFFLINE_SOURCE_MESH", tuple(snapshots)),
                envelope_geometry=load_cr12_geometry())


def pose_check(context, model, station, q, phase):
    from _cr12_mobile_base import se2_pose
    from _cr12_mounted_transfer_scene import validate_current_geometry
    from _cr12_demo_spec import PROFILE

    base = se2_pose(*station)
    sample = dict(q=q, dq=np.zeros(6), root_pose=base, carrier=dict(pose=base),
                  body_poses=model.forward(q, base))
    return validate_current_geometry(context, sample, execution_phase=phase, profile=PROFILE)


def arm_trial(model, guard, colliders, bounds, station, goal, q0):
    from _cr12_mobile_base import se2_pose
    from _cr12_demo_reference import TaskJointArcReference
    from _cr12_layout_b_workpiece import check_source_boxes
    import _cr12_pose_control as pc

    base = se2_pose(*station)
    ref = TaskJointArcReference(dict(q=q0, body_poses=model.forward(q0, base)), goal, model)
    final = pc.scanner_from_ee(model.forward(ref.q1, base)["link_6"])
    pe, ae = pc.pose_error(final, goal)
    failures = []
    context = dict(info=dict(colliders=colliders), workpiece=dict(source_world_bounds=bounds))
    for fraction in np.linspace(0., 1., 5):
        poses = model.forward(q0 + fraction * (ref.q1 - q0), base)
        result = pose_check(guard, model, station, q0 + fraction*(ref.q1-q0), "ARM_POSITIONING")
        if result["status"] != "PASS":
            failures.append([fraction, "training_geometry", result["problems"], result.get("exception")])
        if any(not v["separated"] for v in check_source_boxes(context, dict(body_poses=poses))):
            failures.append([fraction, "workpiece_enclosure"])
    hold = pose_check(guard, model, station, ref.q1, "TRANSPORT_JOINT_HOLD")
    return dict(endpoint_q=ref.q1.tolist(), seed_sign=ref.ik_diagnostics[ref.selected_seed_index]["seed_sign"],
                departure_hold_problems=hold["problems"],
                position_error_m=pe, angle_error_rad=ae,
                joint_limit_margin_rad=float(np.min(np.minimum(ref.q1-pc.JOINT_LIMITS[:, 0],
                                                                pc.JOINT_LIMITS[:, 1]-ref.q1))),
                arc_peak_nominal_rad_s=1.875 * float(np.max(np.abs(ref.q1-q0))) / 20,
                failures=failures, supported=bool(pe <= pc.POSITION_TOLERANCE and ae <= pc.ANGLE_TOLERANCE and not failures))


def ideal_positioning(scene, model, com, robot, task):
    """Replay the training controller with perfect next-command tracking."""
    import _cr12_pose_control as pc
    from _cr12_demo_reference import make_monitor, make_reference
    from _cr12_demo_spec import motion_for, positioning_limit
    from _cr12_mobile_base import se2_pose
    from _cr12_task_station_planar_handoff import numpy_dls_actual

    q, dq = np.zeros(6), np.zeros(6)
    goal = scene.world_goal(task)
    base = se2_pose(*scene.station(robot, task))
    controller = pc.CommandIntegrator(q, profile=motion_for(scene.profile, scenario=scene))
    sample = dict(q=q, body_poses=model.forward(q, base), com_local=com, layout="carrier_floating",
                  identity=dict(body_paths=list(pc.BODY_NAMES), joint_paths=list(pc.JOINT_NAMES),
                                body_indices=list(range(7)), joint_indices=list(range(6)), fixed_base=False))
    reference = make_reference(scene.profile, sample, goal, model, scenario=scene, controller=controller)
    monitor = make_monitor(reference, controller)
    for step in range(1, positioning_limit(scene.profile, segment=reference) + 1):
        target = reference.reference(step * pc.DT)
        sample.update(q=q, body_poses=model.forward(q, base), jacobian=model.jacobians(q, base, com[-1])[0])
        qik, _ = numpy_dls_actual(sample, target, model)
        try:
            command = controller.propose(q, dq, qik)
            controller.commit(command, command.q, command.dq)
            q, dq = command.q.astype(float), command.dq.astype(float)
            scanner = pc.scanner_from_ee(model.forward(q, base)["link_6"])
            monitor.observe(step, step * pc.DT, scanner, target, goal, dq)
        except pc.PoseCheckError as exc:
            return dict(robot=robot, task=task, status=exc.category, step=step, reason=str(exc),
                        raw_delta_rad=float(np.max(np.abs(qik-sample["q"]))), committed=controller.generation)
        if monitor.reached:
            return dict(robot=robot, task=task, status="POSE_REACHED", step=step)
    return dict(robot=robot, task=task, status="BUDGET_WITHOUT_POSE_REACHED", step=step)


def serial_peer_geometry(scene, model, colliders, legs):
    from types import SimpleNamespace
    from _cr12_mobile_base import se2_pose
    from _cr12_multi_robot_fixture import paths
    from _cr12_multi_robot_scene import cross_geometry, mounted
    from _cr12_runtime_support import DriveCheckError

    contexts = []
    bases = [np.array(scene.initial_station(r)) for r in range(3)]
    joints = [np.zeros(6) for _ in bases]
    for r in range(3):
        ids = paths(r, scenario=scene)
        shapes = [dict(c, path=c["path"].replace("/World/CR12/", ids["robot"] + "/")) for c in colliders]
        contexts.append(dict(info=dict(body_paths={"agv":ids["articulation"]}, colliders=shapes),
                             configuration=SimpleNamespace(CONTACT_OFFSET=mounted.OFFSET)))
    for leg in legs:
        r = leg["robot"]
        start = bases[r].copy()
        delta = np.asarray(leg["station"]) - start
        delta[3] = leg["route"]["yaw_rad"]
        q0 = joints[r].copy()
        dq = np.asarray(leg["arm"]["endpoint_q"]) - q0
        checks = []
        for phase in ("base", "arm"):
            for u in np.linspace(0., 1., 5):
                if phase == "base":
                    bases[r] = start + u * delta
                else:
                    joints[r] = q0 + u * dq
                transforms = [se2_pose(*p) for p in bases]
                samples = [dict(body_poses=model.forward(q, b), carrier=dict(pose=b))
                           for q,b in zip(joints, transforms)]
                try:
                    result = cross_geometry(dict(robots=contexts), samples)
                    gap = min(min(p["minimum_axis_gap_m"], p["carrier_min_axis_gap_m"])
                              for p in result["robot_pairs"])
                    checks.append(dict(phase=phase, fraction=u, minimum_axis_gap_m=gap))
                except DriveCheckError as exc:
                    checks.append(dict(phase=phase, fraction=u, failure=str(exc)))
        leg["sampled_peer_geometry"] = checks


def build(output):
    from _cr12_collision_refinement import load_accepted_inputs
    from _cr12_layout_b_scenario import load_training_scenario
    from _cr12_layout_b_workpiece import geometry
    from _cr12_mobile_base import se2_pose
    from _cr12_pose_control import KinematicModel, scanner_from_ee
    from _cr12_transport_envelope import DEFAULT_URDF

    tech = CONFIG / "cr12_layout_b_m3n50_technical_validation_pairs_v1.json"
    scene = load_training_scenario(tech, 120)
    _, _, world = geometry(scene)
    bounds = [world.min(0).tolist(), world.max(0).tolist()]
    inputs = load_accepted_inputs(DEFAULT_URDF)
    colliders = inputs["colliders"]
    guard = source_context(inputs)
    model = KinematicModel.from_derived_urdf(DEFAULT_URDF)
    parts = [c for c in colliders if c["body"] == "agv"]
    extent = np.max([np.abs(c[k][:2]) for c in parts for k in ("local_bbox_min", "local_bbox_max")], axis=0)
    radius = float(np.linalg.norm(extent))
    initial = [scene.initial_station(r) for r in range(3)]
    speed = scene.planning_policy.planning_v_max
    q0 = np.zeros(6)
    scanner = [scanner_from_ee(model.forward(q0, se2_pose(*p))["link_6"]) for p in initial]
    doc = scene._document
    old = {(v["robot_id"], v["task_id"]): v["status"] for v in doc["pair_evidence"]}
    technical = json.loads(tech.read_text())
    controlled = {p["task_id"]: p["station_xyzyaw"] for p in technical["pairs"]}
    prefixes = {(p["robot_id"], p["task_id"]): p["historical_evidence"] for p in technical["pairs"]}
    prefixes[1, 1] = "N7 base.tasks station: positioning DIVERGENCE at Physics 1397; zero Complete."
    rows, trials, pairs = [], [], []
    for t, task in enumerate(doc["tasks"]):
        goal = scene.world_goal(t)
        options = []
        for source, station in alternatives(t, task["station_xyzyaw"], goal, controlled):
            routes = [route(initial[r], station, [p for j, p in enumerate(initial) if j != r],
                            bounds, radius, speed) for r in range(3)]
            evidence = dict(id=len(trials), task_id=t, source=source, station=list(station), routes=routes)
            if any(v["base_screen"] for v in routes):
                evidence["arm"] = arm_trial(model, guard, colliders, bounds, station, goal, q0)
            trials.append(evidence)
            options.append(evidence)
            if t not in (1, 2, 23, 29, 43) and evidence.get("arm", {}).get("supported"):
                break
        for r in range(3):
            def rank(v):
                segment = v["routes"][r]
                arm = v.get("arm", {})
                return (segment["base_screen"] and arm.get("supported", False), segment["base_screen"],
                        arm.get("departure_hold_problems") == [],
                        -len(arm.get("failures", [])), -arm.get("position_error_m", math.inf),
                        -segment["nominal_submissions"])
            selected = max(options, key=rank)
            supported = rank(selected)[0]
            status = "CPU_SUPPORTED" if supported else (
                "SUPPORTED_CANDIDATE" if old[r, t] == "SUPPORTED_CANDIDATE" else "UNKNOWN")
            rows.append(dict(robot_id=r, task_id=t, evidence_status=status, trial=selected["id"],
                             historical_initial_screen=old[r, t], native_prefix_at_historical_station=prefixes.get((r,t)),
                             scanner_distance_m=float(np.linalg.norm(scanner[r][:3,3]-goal[:3,3])),
                             continuation="see schedule and transition inventory"))
            if supported:
                pairs.append(dict(robot_id=r, task_id=t, station_frame="WORLD / AGV link origin",
                                  station_xyzyaw=selected["station"], station_source=selected["source"],
                                  world_goal_sha256=task["world_goal_sha256"]))
    candidate = {k:technical[k] for k in ("schema", "scene_ref", "taskset_sha256", "ordered_robot_ids", "pair_semantics")}
    candidate.update(version="m1_v1", feasibility_source="CPU_CANDIDATE / NOT_NATIVE_VALIDATED",
                     scope="Geometric first-request candidates ONLY. Controller replay and departure counterexamples are in the sidecars; no authorization for training.",
                     pairs=pairs)
    output.mkdir(exist_ok=True, parents=True)
    save(output / MAP_NAME, candidate)
    training = load_training_scenario(output / MAP_NAME, 120)
    study = schedule(training, rows, trials, initial, radius, speed, bounds, model, guard, colliders)
    serial_peer_geometry(training, model, colliders, study["legs"])
    import _cr12_pose_control as pc
    com = np.array([inputs["bodies"][name]["com"] for name in pc.BODY_NAMES])
    probes = {(leg["robot"], leg["task"]) for leg in study["legs"]}
    probes.update((p["robot_id"],p["task_id"]) for p in pairs if p["task_id"] in (2,23,29,43))
    replays = [ideal_positioning(training, model, com, r, t) for r,t in sorted(probes)]
    replay_by_pair = {(p["robot"],p["task"]): p for p in replays}
    for row in rows:
        row["ideal_tracking"] = replay_by_pair.get((row["robot_id"],row["task_id"]), "NOT_TESTED")
    study["ideal_tracking_scope"] = "Production reference, DLS, integrator and monitor with analytic actor Jacobian, perfect tracking of committed commands, nominal source geometry. No real physics or contacts."
    study["ideal_tracking"] = replays
    study["legs_scope"] = "Geometric ordering only. See individual controller replay before interpreting any arm leg."
    save(output / "pair_evidence.json", dict(contract="layout-b-training / TaskJointArcReference",
         scope="CPU_SUPPORTED is initial base-disc route + nominal q0=0 endpoint and five source-geometry samples. No closed-loop or native guarantee.",
         unknowns=["actual q/dq", "continuous arm sweep", "carrier-arm interaction", "dynamic peers", "capture"],
         urdf_sha256=inputs["source_urdf_sha256"], base_radius_m=radius, rows=rows, trials=trials))
    save(output / "reference_schedule.json", study)

def schedule(scene, rows, trials, initial, radius, speed, bounds, model, guard, colliders):
    from _cr12_mobile_base import se2_pose
    from _cr12_pose_control import scanner_from_ee
    from _cr12_task_station_planar_contract import compile_trajectory

    selected = {(p["robot_id"], p["task_id"]): trials[p["trial"]] for p in rows if p["evidence_status"] == "CPU_SUPPORTED"}
    degrees = [sum((r,t) in selected for r in range(3)) for t in range(50)]
    legal = [list(scene.legal_tasks(r)) for r in range(3)]
    positions = list(initial)
    previous = [None] * 3
    joints = [np.zeros(6) for _ in initial]
    done, legs, rejected = set(), [], []
    workload = [0] * 3
    tested = set()
    mask_counts = Counter()
    open_windows = []
    while True:
        costs = []
        choices = [[t for t in tasks if t not in done] for tasks in legal]
        open_windows.append(choices)
        for tasks in choices:
            mask_counts["multiple" if len(tasks)>1 else "unique" if tasks else "only_no_claim"] += 1
        for r, tasks in enumerate(choices):
            for t in tasks:
                station = scene.station(r,t)
                segment = route(positions[r], station, [p for j,p in enumerate(positions) if j!=r], bounds, radius, speed)
                tested.add((r, previous[r], t))
                if segment["base_screen"]:
                    costs.append((bool(selected[r,t]["arm"]["departure_hold_problems"]),
                                  workload[r] + segment["nominal_submissions"], r, t, segment))
        for _, _, r, t, segment in sorted(costs, key=lambda item:item[:4]):
            station = scene.station(r,t)
            hold = pose_check(guard, model, positions[r], joints[r], "TRANSPORT_JOINT_HOLD")
            if hold["status"] != "PASS":
                rejected.append(dict(robot=r, previous=previous[r], task=t, reason=hold["problems"]))
                continue
            arm = selected[r,t]["arm"] if previous[r] is None else arm_trial(
                model, guard, colliders, bounds, station, scene.world_goal(t), joints[r])
            if not arm["supported"]:
                rejected.append(dict(robot=r, previous=previous[r], task=t, reason="arm_trial", arm=arm))
                continue
            # Compile representative first and continuation segments; retain the
            # analytic time law and explicit unverified packet status elsewhere.
            packet_check = None
            kind = "first" if previous[r] is None else "continuation"
            if not any(x["robot"]==r and x["kind"]==kind for x in legs):
                import _cr12_pose_control as pc
                base = se2_pose(*positions[r])
                xyz, quat = pc.pose_to_wxyz(base)
                packet = np.array([*xyz,*quat[1:],quat[0]],dtype=np.float32).astype(float)
                try:
                    plan = compile_trajectory(packet, base, profile=scene.profile, robot_id=r, task_id=t,
                        first_route=previous[r] is None, scenario=scene, planning_policy=scene.planning_policy)
                except ValueError as exc:
                    rejected.append(dict(robot=r, previous=previous[r], task=t, reason=str(exc)))
                    continue
                packet_check = plan["metrics"]["submissions"]
            start_fk = scanner_from_ee(model.forward(joints[r],se2_pose(*positions[r]))["link_6"])
            legs.append(dict(robot=r, previous=previous[r], task=t, kind=kind, start=positions[r], station=station,
                             scanner_distance_m=float(np.linalg.norm(start_fk[:3,3]-scene.world_goal(t)[:3,3])),
                             packet_submissions=packet_check, route=segment, arm=arm))
            previous[r], positions[r], joints[r] = t, station, np.array(arm["endpoint_q"])
            workload[r] += segment["nominal_submissions"]
            done.add(t)
            break
        else:
            break
    # Alternative assignment cost at the initial stations (not a trajectory).
    load_options = []
    for reverse in (False, True):
        loads = [0,0,0]
        counts = [0,0,0]
        for t in range(50):
            options = [(selected[r,t]["routes"][r]["nominal_submissions"],r) for r in range(3) if (r,t) in selected]
            if options:
                n,r = (max if reverse else min)(options)
                loads[r] += n
                counts[r] += 1
        load_options.append(dict(most_expensive=reverse, tasks=counts, initial_route_sum=loads))
    transitions = []
    for r, tasks in enumerate(legal):
        peers = [p for j, p in enumerate(initial) if j != r]
        representative_compiled = False
        for before in tasks:
            start = scene.station(r, before)
            for after in tasks:
                if before == after:
                    continue
                segment = route(start, scene.station(r, after), peers, bounds, radius, speed)
                scanner_delta = scene.world_goal(before)[:3, 3] - scene.world_goal(after)[:3, 3]
                record = dict(robot=r, previous=before, task=after, route=segment,
                              scanner_goal_distance_m=float(np.linalg.norm(scanner_delta)),
                              departure_hold_problems=selected[r, before]["arm"]["departure_hold_problems"])
                if segment["base_screen"] and not representative_compiled:
                    import _cr12_pose_control as pc
                    base = se2_pose(*start)
                    xyz, quat = pc.pose_to_wxyz(base)
                    packet = np.array([*xyz, *quat[1:], quat[0]], dtype=np.float32).astype(float)
                    try:
                        plan = compile_trajectory(packet, base, profile=scene.profile, robot_id=r, task_id=after,
                            first_route=False, scenario=scene, planning_policy=scene.planning_policy)
                        record["packet_submissions"] = plan["metrics"]["submissions"]
                    except ValueError as exc:
                        record["compiler_failure"] = str(exc)
                    representative_compiled = True
                transitions.append(record)
    return dict(scope="Serial nominal base moves, peers parked; nominal previous endpoint retained. Arm vs peers, moving concurrency and physical tracking unverified.",
                degrees=degrees, legal_tasks=legal, shared=[t for t,n in enumerate(degrees) if n>1],
                legs=legs, uncovered_by_schedule=sorted(set(range(50))-done), rejected=rejected,
                robot_transport_submissions=workload, alternative_initial_loads=load_options,
                open_choices=open_windows, open_robot_rows=dict(mask_counts),
                one_active_forced_continue_scenarios=len(legs),
                transition_scope="All directed distinct allowed pairs per robot, peers at initial stations; Euclidean goal-to-goal scanner proxy. Packet-only compiles do not imply executable departures.",
                nominal_station_transitions=transitions,
                screened_transitions=[list(x) for x in sorted(tested,key=lambda x:(x[0],-1 if x[1] is None else x[1],x[2]))],
                distinct_possible_nonself_continuations=sum(len(tasks)*(len(tasks)-1) for tasks in legal))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    from _cr12_gui_preparation import cpu_context
    cpu_context()
    build(parser.parse_args().output)

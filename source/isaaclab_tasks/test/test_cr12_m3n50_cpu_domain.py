"""M1 candidate domain, using source geometry and synthetic M3 device feedback."""
from fractions import Fraction
import hashlib
import json

import numpy as np
import test_cr12_layout_b_integration as layout
from test_cr12_multi_robot_bridge import TeamFixture
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_bounded_continuous_training import BoundedTrainingEpisode
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from analyze_cr12_m3n50_domain import CONFIG, MAP_NAME, pose_check, source_context

DATA = CONFIG / "cr12_m3n50_m1_cpu_v1"


def read(name):
    return json.loads((DATA / name).read_bytes())


def test_multitask_candidate_schedule_uses_original_goals_and_separate_permissions():
    from _cr12_m2_a_representative import MAP
    from _cr12_mobile_base import se2_pose
    from _cr12_pose_control import KinematicModel, pose_error, scanner_from_ee
    from _cr12_transport_envelope import DEFAULT_URDF

    folder = CONFIG / "cr12_m3n50_multitask_cpu_v1"
    schedule = json.loads((folder / "reference_schedule.json").read_bytes())
    scene = load_training_scenario(folder / schedule["candidate_map"], 120)
    representative = load_training_scenario(MAP, 120)
    parallel = {(v["robot"], v["task"]) for v in schedule["parallel"]["initial_tasks"]}
    consecutive = {(schedule["consecutive"]["robot"], t) for t in schedule["consecutive"]["tasks"]}
    shared = {(v["robot"], schedule["shared"]["task"]) for v in schedule["shared"]["options"]}
    assert set(scene.endpoint_seeds) == parallel | consecutive | shared
    assert [representative.legal_tasks(r) for r in range(3)] == [(), (13,), ()]
    model = KinematicModel.from_derived_urdf(DEFAULT_URDF)
    for (r, t), seed in scene.endpoint_seeds.items():
        assert scene.legal_pair(r, t)
        assert np.array_equal(scene.world_goal(t), representative.world_goal(t))
        pose = model.forward(np.asarray(seed), se2_pose(*scene.station(r, t)))["link_6"]
        position, angle = pose_error(scanner_from_ee(pose), scene.world_goal(t))
        assert position <= .002 and angle <= np.deg2rad(.25)
    inventory = json.loads((folder / "pair_inventory.json").read_bytes())
    assert {(v["robot"], v["task"]) for v in inventory["pairs"]} == {
        (r, t) for r in range(3) for t in range(50)}
    src = json.loads((folder / schedule["consecutive"]["start"]).read_bytes())
    assert src["clock"][0] == 9793 and src["previous_commit"]["clock"][0] == 9792
    assert np.array_equal(src["q_target"], src["previous_commit"]["model_q"])
    assert not np.array_equal(src["q"], src["q_target"])


def test_original_ids_goals_and_evidence_membership():
    candidate = read(MAP_NAME)
    study = read("pair_evidence.json")
    scene = load_training_scenario(DATA / MAP_NAME, 120)
    original = layout.load_scenario()
    assert [v["task_id"] for v in scene._document["tasks"]] == list(range(50))
    assert candidate["taskset_sha256"] == scene.taskset_sha256
    assert scene.feasibility_source == "CPU_CANDIDATE / NOT_NATIVE_VALIDATED"
    for t, imaging in enumerate(scene._imaging["tasks"]):
        np.testing.assert_array_equal(scene.world_goal(t), original.world_goal(t))
        np.testing.assert_allclose(scene.world_goal(t) @ scene._imaging["mount"]["T_SC"],
                                   imaging["desired_camera_world"], atol=1e-12)
    rows = {(p["robot_id"], p["task_id"]): p for p in study["rows"]}
    allowed = {(p["robot_id"], p["task_id"]): p for p in candidate["pairs"]}
    assert len(rows) == len(study["rows"]) == 150
    assert len(allowed) == len(candidate["pairs"])
    assert set(rows) == {(r,t) for r in range(3) for t in range(50)}
    for (r,t), row in rows.items():
        assert scene.legal_pair(r,t) == ((r,t) in allowed) == (row["evidence_status"] == "CPU_SUPPORTED")
        trial = study["trials"][row["trial"]]
        assert trial["task_id"] == t
        if (r,t) in allowed:
            pair = allowed[r,t]
            assert pair["world_goal_sha256"] == hashlib.sha256(scene.world_goal(t).astype("<f8").tobytes()).hexdigest()
            assert tuple(pair["station_xyzyaw"]) == tuple(scene.station(r,t)) == tuple(trial["station"])
            assert trial["routes"][r]["base_screen"] and trial["arm"]["supported"]
            assert not trial["arm"]["failures"] and trial["arm"]["joint_limit_margin_rad"] > 0
    assert any(p["evidence_status"] == "UNKNOWN" for p in rows.values())


def test_actual_initial_policy_mask_and_capacity():
    scene = load_training_scenario(DATA / MAP_NAME, 120)
    f = layout.Fixture(scenario=scene)
    try:
        # Production initial publication, projection and action lift. No sampler.
        episode = BoundedTrainingEpisode(f.bridge, capacity=PolicyCapacity(10,300),
                                        taskset_id=scene.taskset_sha256, samples=f.samples(1))
        mask = episode.current.policy_action_mask[0]
        costs = scene.assignment_problem(f.samples(1))["cost_matrix"][0]
        for p in read("pair_evidence.json")["rows"]:
            np.testing.assert_allclose(costs[p["robot_id"],p["task_id"]], p["scanner_distance_m"], atol=1e-12)
        assert tuple(mask.shape) == (10,301)
        assert not mask[3:].any() and not mask[:3,50:300].any() and mask[:3,300].all()
        assert episode.current.decision_valid_mask[0,:,0].tolist() == [True]*3 + [False]*7
        for r in range(3):
            assert mask[r,:50].nonzero().flatten().tolist() == list(scene.legal_tasks(r))
        assert mask[[0,2],2].all() and mask[[0,1],23].all() and mask[[0,1],43].all()
    finally:
        f.close()


def test_complete_reopens_robot_and_excludes_task_for_all():
    scene = load_training_scenario(DATA / MAP_NAME, 120)
    f = layout.Fixture(scenario=scene)
    f.frame, f.source, f.wall, f.outer = 100, Fraction(5), 0., 0
    try:
        step = 1
        facts = {r: dict(source_valid=True, budget_ready=True, pending_clear=True, motion_ready=True,
                         hold_verified=True, boundary=dict(physics_step=step, physics_time=step*layout.NATIVE_DT,
                         source_ref=f"synthetic_{r}")) for r in range(3)}
        f.bridge.begin_block(f.samples(step), facts)
        f.bridge.set_business_origin(3, 3*layout.NATIVE_DT)
        r = 0
        task = f.bridge.adapter.binding_for(r).task_id
        TeamFixture.start_capture(f, [r])
        TeamFixture.data_off(f, [r])
        for _ in range(12):
            step = f.bridge._last_step + 1
            f.bridge.observe_interval(step, step*layout.NATIVE_DT, {i: dict(physics_step=step, robot_id=i,
                                     source_ref=f"synthetic_{i}_{step}") for i in range(3)})
        boundaries = {i: dict(physics_step=step, holding=True, native_valid=True, continuous_hold=True,
                              joint_pending=False) for i in range(3)}
        result = f.bridge.finish_block(f.samples(step), boundaries, complete=[r])
        assert result["complete"] == [r] and f.bridge.counts["receipt_count"] == 1
        next_open = f.bridge.capture_learning_bundle()
        assert next_open.decision_valid_mask[0,:,0].tolist() == [True,False,False]
        assert not next_open.available_actions_bool[0,:,task].any()
        assert next_open.available_actions_bool[0,r,:50].sum() >= 2
        assert next_open.available_actions_bool[0,r,50]
    finally:
        f.close()


def test_schedule_coverage_compiled_cost_and_departure():
    from _cr12_collision_refinement import load_accepted_inputs
    from _cr12_pose_control import KinematicModel
    from _cr12_transport_envelope import DEFAULT_URDF

    scene = load_training_scenario(DATA / MAP_NAME, 120)
    schedule = read("reference_schedule.json")
    evidence = read("pair_evidence.json")
    tasks = [leg["task"] for leg in schedule["legs"]]
    assert len(tasks) == len(set(tasks)) and tasks
    assert sorted(tasks + schedule["uncovered_by_schedule"]) == list(range(50))
    edges = {(p["robot_id"],p["task_id"]): evidence["trials"][p["trial"]]
             for p in evidence["rows"] if p["evidence_status"] == "CPU_SUPPORTED"}
    transitions = schedule["nominal_station_transitions"]
    expected = {(r,t,u) for r,t in edges for u in scene.legal_tasks(r) if t != u}
    assert {(x["robot"],x["previous"],x["task"]) for x in transitions} == expected
    assert len(transitions) == len(expected)
    model = KinematicModel.from_derived_urdf(DEFAULT_URDF)
    context = source_context(load_accepted_inputs(DEFAULT_URDF))
    probes = [row for row in transitions if "packet_submissions" in row]
    assert {p["robot"] for p in probes} == {0,1,2}
    for probe in probes:
        r,t = probe["robot"],probe["previous"]
        q = np.array(edges[r,t]["arm"]["endpoint_q"])
        checked = pose_check(context, model, scene.station(r,t), q, "TRANSPORT_JOINT_HOLD")
        assert probe["route"]["base_screen"]
        assert probe["packet_submissions"] == probe["route"]["nominal_submissions"]
        assert checked["problems"] == probe["departure_hold_problems"]
    previous = {}
    for leg in schedule["legs"]:
        r,t = leg["robot"],leg["task"]
        assert leg["previous"] == previous.get(r) and (r,t) in edges
        start = scene.initial_station(r) if r not in previous else scene.station(r,previous[r])
        np.testing.assert_allclose(leg["start"], start)
        np.testing.assert_allclose(leg["station"], scene.station(r,t))
        assert leg["route"]["base_screen"] and leg["arm"]["supported"]
        assert len(leg["sampled_peer_geometry"]) == 10
        assert all(p["minimum_axis_gap_m"] > 0 for p in leg["sampled_peer_geometry"])
        if leg["packet_submissions"] is not None:
            assert leg["packet_submissions"] == leg["route"]["nominal_submissions"]
        previous[r] = t


def test_controller_counterexample_with_ideal_feedback():
    import _cr12_pose_control as pc
    from _cr12_collision_refinement import load_accepted_inputs
    from _cr12_transport_envelope import DEFAULT_URDF
    from analyze_cr12_m3n50_domain import ideal_positioning

    scene = load_training_scenario(DATA / MAP_NAME, 120)
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    inputs = load_accepted_inputs(DEFAULT_URDF)
    com = np.array([inputs["bodies"][name]["com"] for name in pc.BODY_NAMES])
    record = ideal_positioning(scene, model, com, 1, 29)
    saved = next(p["ideal_tracking"] for p in read("pair_evidence.json")["rows"]
                 if (p["robot_id"],p["task_id"]) == (1,29))
    assert record["status"] == saved["status"] == "COMMAND_REJECTED"
    assert record["step"] == saved["step"] and record["committed"] == record["step"] - 1
    assert "Raw DLS" in record["reason"] and record["raw_delta_rad"] > .035

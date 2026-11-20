"""C2 input and three-slot adapter CPU checks; physical/camera evidence is fake."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
import _cr12_scan_task_input as inputs
import _cr12_pose_control as pc
from test_cr12_dual_execution_adapter import DualFakeHost, A, SC
import test_cr12_m3n50_reward_contract as prior


def registration(tasks):
    # Explicit test registration only; never a proposed real N50 mapping.
    return dict(schema=inputs.REGISTRATION_SCHEMA, taskset_sha256=tasks.taskset_sha256,
        reference_frame=tasks.reference_frame, scanner_frame=tasks.scanner_frame,
        scene_ref="CPU-fixture-only", native_world_frame="CPU-world", native_scanner_frame="CPU-CR12-scanner",
        camera_mount_ref="CPU-existing-mount-reference", registration_source="CPU-test-explicit-identity",
        T_WF=np.eye(4).tolist(), T_VS=np.eye(4).tolist())


def execution(tasks, pairs):
    return dict(schema=inputs.EXECUTION_SCHEMA, taskset_sha256=tasks.taskset_sha256,
        scene_ref="CPU-fixture-only", pair_semantics="complete_allowed_set", feasibility_source="CPU-only",
        ordered_robot_ids=["r0", "r1", "r2"], pairs=[dict(robot_id=r, task_id=t,
            station_xyzyaw=[float(r), float(t), .053, 0.], station_frame="WORLD / AGV link origin",
            station_source="CPU-only-not-native-layout") for r, t in pairs])


def taskset():
    return inputs.load_taskset_csv(prior.DATA / "component_mesh_jittered_n50.csv",
        reference_frame="component-generation-world", scanner_frame="csv-scanner")


class ScanInputTests(unittest.TestCase):
    def test_csv_json_roundtrip_preserves_all_poses_without_mapping(self):
        for name in ("component_mesh_jittered_n50.csv", "synthetic_smoke_n50.csv"):
            tasks = inputs.load_taskset_csv(prior.DATA / name, reference_frame="input-world", scanner_frame="input-scanner")
            self.assertEqual(tasks.task_ids, tuple(range(50)))
            self.assertEqual(tasks.no_claim, 50)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "tasks.json"
                path.write_text(json.dumps(tasks.document()), encoding="utf-8")
                restored = inputs.load_taskset_json(path)
                self.assertEqual(restored.taskset_sha256, tasks.taskset_sha256)
                self.assertEqual(restored.poses, tasks.poses)
                invalid = tasks.document()
                invalid["tasks"][0], invalid["tasks"][49] = invalid["tasks"][49], invalid["tasks"][0]
                path.write_text(json.dumps(invalid), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "file order"):
                    inputs.load_taskset_json(path)
            with self.assertRaises(ValueError):
                inputs.registered_world_goals(tasks, None)
            for bad in (-1, 50, True):
                with self.assertRaises(ValueError): tasks.pose(bad)

    def test_explicit_frame_composition_has_correct_order_and_no_alias(self):
        tasks = inputs.ScanTaskSetV1("input", "scanner", ((1., 0., 0., 2**-.5, 0., 0., 2**-.5),), "test", "0" * 64)
        reg = registration(tasks)
        reg["T_WF"] = pc.pose_from_wxyz([10., 0., 0.], [2**-.5, 0., 0., 2**-.5]).tolist()
        reg["T_VS"][0][3] = 2.
        goal = inputs.registered_world_goals(tasks, reg)[0]
        np.testing.assert_allclose(goal[:3, 3], [8., 1., 0.], atol=1e-12)
        np.testing.assert_allclose(goal[:3, :3], np.diag([-1., -1., 1.]), atol=1e-12)
        goal[:] = 0
        self.assertNotEqual(inputs.registered_world_goals(tasks, reg)[0].sum(), 0.)
        for change in ({"reference_frame": "wrong"}, {"taskset_sha256": "wrong"}, {"T_WF": (np.eye(4) * 2).tolist()}):
            with self.assertRaises((ValueError, pc.PoseCheckError)):
                inputs.registered_world_goals(tasks, dict(reg, **change))

    def test_original_m2_goals_roundtrip_and_sparse_pair_identity(self):
        from _cr12_demo_spec import current_contract
        scenario = current_contract("staggered-multidirection-demo").load_scenario()
        poses = tuple(tuple(np.concatenate(pc.pose_to_wxyz(scenario.world_goal(t)))) for t in range(4))
        tasks = inputs.ScanTaskSetV1("old-CR12-world", "old-CR12-scanner", poses, scenario.scenario_id, scenario.file_sha256)
        actual = inputs.registered_world_goals(tasks, registration(tasks))
        for t, goal in enumerate(actual):
            np.testing.assert_allclose(goal, scenario.world_goal(t), atol=1e-12)
        tasks = taskset()
        config = execution(tasks, [(0, 0), (1, 24), (2, 49)])
        compiled = inputs.compile_execution_inputs(tasks, registration(tasks), config)
        self.assertEqual(compiled["feasible_mask"].shape, (3, 50))
        self.assertEqual(np.argwhere(compiled["feasible_mask"]).tolist(), [[0, 0], [1, 24], [2, 49]])
        self.assertEqual(compiled["stations"][2, 49], (2., 49., .053, 0.))
        for mode in ("robot", "task", "duplicate", "unknown", "scene"):
            bad = copy.deepcopy(config)
            if mode == "robot": bad["pairs"][0]["robot_id"] = 3
            elif mode == "task": bad["pairs"][0]["task_id"] = 50
            elif mode == "duplicate": bad["pairs"].append(bad["pairs"][0])
            elif mode == "unknown": bad.pop("pair_semantics")
            else: bad["scene_ref"] = "foreign"
            with self.assertRaises(ValueError): inputs.compile_execution_inputs(tasks, registration(tasks), bad)


def imaging_registration(tasks):
    value = registration(tasks)
    value.update(schema=inputs.IMAGING_REGISTRATION_SCHEMA,
        source_pose_semantics="virtual_scanner_look_at_pose_in_source_world",
        target_semantics="camera_world_axes_pose", T_VC=np.eye(4).tolist())
    value.pop("T_VS")
    value.pop("camera_mount_ref")
    return value


class ImagingGeometryTests(unittest.TestCase):
    def setUp(self):
        from _cr12_demo_spec import current_contract
        self.scenario = current_contract("staggered-multidirection-demo").load_scenario()
        self.tasks = taskset()

    def test_original_generator_defines_virtual_scanner_look_at_not_usd_axes(self):
        import generate_mesh_viewpoint_csv as generator
        from viewpoint_csv import VIEWPOINT_CSV_CONVENTIONS
        self.assertEqual(VIEWPOINT_CSV_CONVENTIONS["pose_type"], "scanner_pose_in_world")
        targets = ([3., -.37225806617853807, 1.3605626627239955],)
        position = self.tasks.poses[0][:3]
        q, fallback = generator._look_at_quat_wxyz(position, targets[0])
        self.assertFalse(fallback)
        original = self.tasks.pose(0)
        np.testing.assert_allclose(pc.pose_from_wxyz(position, q), original, atol=1e-9)
        np.testing.assert_allclose(original[:3, 0], [-1., 0., 0.], atol=1e-9)
        # Original data/semantic identity are not rewritten to camera_pose.
        self.assertIn("scanner S", self.tasks.document()["conventions"]["pose_meaning"])

    def test_five_representatives_recover_camera_through_scanner_and_ee(self):
        from _cr12_camera_mount import resolve_scenario_mount, usd_camera_transform
        from _cr12_transport_envelope import DEFAULT_URDF
        mount = resolve_scenario_mount(DEFAULT_URDF, self.scenario)
        old = self.tasks.document()
        reg = imaging_registration(self.tasks)
        # Second world registration is an explicit CPU fixture, not a Stage proposal.
        for t_wf in (np.eye(4), pc.pose_from_wxyz([2., -3., .4], [np.cos(.3), 0., np.sin(.3), 0.])):
            reg["T_WF"] = t_wf.tolist()
            result = inputs.derive_imaging_execution_targets(self.tasks, reg, scenario=self.scenario)
            self.assertEqual(result["mount"], mount.record())
            self.assertEqual(result["source_pose_semantics"], reg["source_pose_semantics"])
            for t in (0, 1, 2, 3, 49):
                row = result["tasks"][t]
                expected = t_wf @ self.tasks.pose(t)
                scanner, ee = np.array(row["execution_scanner_world"]), np.array(row["execution_end_effector_world"])
                self.assertEqual(row["original_pose"], list(self.tasks.poses[t]))
                np.testing.assert_allclose(row["desired_camera_world"], expected, atol=1e-12)
                np.testing.assert_allclose(scanner @ mount.t_sc, expected, atol=1e-12)
                np.testing.assert_allclose(ee @ mount.t_ec, expected, atol=1e-12)
                usd = np.array(row["desired_camera_usd_world"])
                np.testing.assert_allclose(usd, usd_camera_transform(expected), atol=1e-12)
                np.testing.assert_allclose(usd[:3, :3] @ [0., 0., -1.], expected[:3, 0], atol=1e-12)
                np.testing.assert_allclose(usd[:3, :3] @ [0., 1., 0.], expected[:3, 2], atol=1e-12)
                self.assertFalse(np.allclose(expected @ mount.t_sc, expected))
            self.assertEqual(self.tasks.document(), old)

    def test_nonidentity_source_camera_relation_and_original_pair_compiler(self):
        reg = imaging_registration(self.tasks)
        # Future input may use a different optical reference; it must be explicit.
        reg["T_VC"] = pc.pose_from_wxyz([.1, .2, .3], [2**-.5, 2**-.5, 0., 0.]).tolist()
        result = inputs.compile_imaging_execution_inputs(self.tasks, reg,
            execution(self.tasks, [(0, 0), (1, 1), (2, 49)]), scenario=self.scenario)
        self.assertEqual(result["stations"][2, 49], (2., 49., .053, 0.))
        self.assertEqual(np.argwhere(result["feasible_mask"]).tolist(), [[0, 0], [1, 1], [2, 49]])
        row = result["imaging_targets"]["tasks"][49]
        np.testing.assert_allclose(row["desired_camera_world"], self.tasks.pose(49) @ reg["T_VC"], atol=1e-12)
        np.testing.assert_allclose(result["world_goals"][49], row["execution_scanner_world"], atol=1e-12)
        for change in ({"T_SC": np.eye(4).tolist()}, {"scanner_frame": "foreign"},
                       {"target_semantics": "usd_camera_pose"}, {"source_pose_semantics": ""}):
            with self.assertRaises(ValueError):
                inputs.derive_imaging_execution_targets(self.tasks, dict(reg, **change), scenario=self.scenario)
        missing = dict(reg); missing.pop("T_WF")
        with self.assertRaises(KeyError):
            inputs.derive_imaging_execution_targets(self.tasks, missing, scenario=self.scenario)


def host():
    problem = prior.i4._problem(E=1, M=3, N=50)
    scale = SC.build_event_policy_scale_contract_v2(M=3, N=50, ordered_agent_names=problem["agent_names"],
        ordered_task_ids=tuple(range(50)), scene_env_spacing=12., sim_dt_seconds=1/120,
        control_decimation=12, episode_time_limit_seconds=42.)
    return DualFakeHost(problem=problem, scale_contract=scale, execution_profile="shared_m3n50")


class ThreeSlotExecutionTests(unittest.TestCase):
    def test_claim_continue_completion_release_and_reward_through_original_adapter(self):
        h = host()
        ledger = prior.R.Cr12TeamRewardLedgerV1(run_instance_id="CPU-three-slot", current_read_port=h.domain.current_read_port)
        admissions = []
        h.before_finalize = lambda x: admissions.append(ledger.begin_transition(
            admitted_publication=x.domain.current_read_port.read_current(), physics_step_before=x.step_count - 12))
        h.after_finalize = lambda x: ledger.complete_transition(admission=admissions[-1], outcome=x.latest, physics_step_after=x.step_count)
        h.claim([0, 24, 49], {0: "completed", 1: "cancelled"})
        keep = h.adapter.binding_for(2)
        self.assertEqual((keep.robot_id, keep.task_id), (2, 49))
        self.assertEqual(len({b.goal_id for b in h.new_bindings}), 3)
        self.assertEqual(len({b.capture_id for b in h.new_bindings}), 3)
        self.assertEqual(len(h.receipts), 2)
        self.assertTrue(bool(h.latest.result.completed_tasks[0, 0]))
        self.assertTrue(bool(h.latest.result.released_tasks[0, 24]))
        self.assertFalse(bool(h.latest.result.updated_failed_pairs.any()))
        self.assertEqual(len(ledger.receipts), 1)
        self.assertEqual(ledger.receipts[0].completed_task_owners, ((0, 0),))
        h.claim([1, 25, 49])
        self.assertIs(h.adapter.binding_for(2), keep)
        h.continue_step({2: "completed"})
        self.assertEqual(ledger.receipts[-1].completed_task_owners, ((49, 2),))
        self.assertEqual(h.receipts[0].binding, keep)
        self.assertIsNone(h.adapter.binding_for(2))
        self.assertEqual(len(ledger.receipts), 3)
        self.assertEqual(tuple(h.report._physical_report._raw_new_candidate.shape), (1, 3, 50))

    def test_third_slot_idle_wrong_camera_identity_and_wrong_profile_rejected(self):
        h = host(); h.claim([50, 50, 50])
        self.assertEqual(h.adapter.bind_count, 0)
        h.claim([0, 24, 49])
        keep = h.adapter.binding_for(2)
        h.overrides[2] = dict(capture_id=h.adapter.binding_for(0).capture_id)
        with self.assertRaises(A.Cr12ExecutionAdapterError): h.continue_step({2: "completed"})
        self.assertIs(h.adapter.binding_for(2), keep)
        self.assertEqual(h.adapter.history, ())
        old = DualFakeHost()
        with self.assertRaisesRegex(A.Cr12ExecutionAdapterError, "integration_scale"):
            A.Cr12ExecutionAdapter(current_read_port=old.domain.current_read_port,
                run_instance_id="wrong-domain", execution_profile="shared_m3n50")


if __name__ == "__main__":
    unittest.main(verbosity=2)

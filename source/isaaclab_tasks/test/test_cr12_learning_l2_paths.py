"""Finite nominal L2 paths and fail-closed admission; no simulator or models."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
import _cr12_learning_path_preflight as paths


class LearningContinuationPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = paths.run_learning_path_preflight()

    def test_all_terminal_orders_and_all_next_first_remaining_candidates(self):
        self.assertEqual(self.result["status"], "NOMINAL_LEARNING_PATH_PREFLIGHT_PASS")
        self.assertEqual(len(self.result["initial_terminal_cases"]), 4)
        self.assertEqual(len(self.result["continuation_cases"]), 8)
        for robot in (0, 1):
            terminal = [row for row in self.result["initial_terminal_cases"] if row["robot_id"] == robot]
            self.assertEqual({tuple(row["task_order"]) for row in terminal},
                             {(2*robot, 2*robot+1), (2*robot+1, 2*robot)})
            for source in terminal:
                children = [row for row in self.result["continuation_cases"]
                            if row["source_terminal_case"] == source["case_id"]]
                self.assertEqual({tuple(row["task_order"]) for row in children},
                                 {(2*robot, 2*robot+1), (2*robot+1, 2*robot)})

    def test_zero_step_handoff_preserves_state_command_anchor_and_clock(self):
        sources = {row["case_id"]: row for row in self.result["initial_terminal_cases"]}
        for row in self.result["continuation_cases"]:
            with self.subTest(case=row["case_id"]):
                self.assertEqual(row["initial_state"], sources[row["source_terminal_case"]]["terminal_state"])
                self.assertEqual(row["handoff_ticks"], 0)
                self.assertTrue(row["controller_state_inherited"])
                self.assertEqual(row["initial_state"]["trust_anchor_q_rad"], [0.]*6)
                first, second = row["requests"]
                self.assertEqual(first["start_state"], row["initial_state"])
                self.assertEqual(first["end_state"], second["start_state"])
                self.assertEqual(second["end_state"], row["terminal_state"])
                for request in row["requests"]:
                    self.assertEqual(request["end_state"]["integrator_generation"] -
                                     request["start_state"]["integrator_generation"],
                                     request["ideal_ticks_to_arrival"])

    def test_targets_are_frozen_from_original_initial_pose(self):
        targets = {}
        for row in self.result["initial_terminal_cases"]:
            for request in row["requests"]:
                targets[request["task_id"]] = request["frozen_target_scanner"]
        for row in self.result["continuation_cases"]:
            self.assertFalse(row["targets_refrozen"])
            for request in row["requests"]:
                self.assertEqual(request["frozen_target_scanner"], targets[request["task_id"]])

    def test_original_joint_pose_and_continuous_geometry_bounds_hold(self):
        for row in self.result["initial_terminal_cases"] + self.result["continuation_cases"]:
            with self.subTest(case=row["case_id"]):
                self.assertGreater(row["production_AABB_checks"], 0)
                self.assertEqual(row["continuous_intervals"], sum(r["ideal_ticks_to_arrival"] for r in row["requests"]))
                self.assertGreater(row["minimum_arm_ground_bound_m"], 0.)
                self.assertGreater(row["minimum_forbidden_self_separation_bound_m"], 0.)
                self.assertLessEqual(row["maximum_abs_joint_rad"], np.radians(5.))
                self.assertLessEqual(row["maximum_raw_DLS_update_rad"], .035)
                self.assertLessEqual(row["maximum_command_step_rad"], .00125)
                self.assertLessEqual(row["maximum_command_velocity_rad_s"], .15)
                for request in row["requests"]:
                    self.assertGreaterEqual(request["stable_samples"], 121)
                    self.assertLessEqual(request["ideal_ticks_to_arrival"], 960)
                    self.assertLessEqual(request["position_error_m"], .002)
                    self.assertLessEqual(request["orientation_error_rad"], np.radians(.25))

    def test_independent_parallel_combinations_and_waits_keep_cross_clearance(self):
        pairs = self.result["parallel_order_combinations"]
        self.assertEqual(len(pairs), 16)
        self.assertEqual(len({tuple(pair) for pair in pairs}), 16)
        envelope = self.result["cross_robot_envelope"]
        self.assertEqual(envelope["cross_shape_pairs"], 100)
        self.assertTrue(envelope["all_relative_progress_and_waits"])
        self.assertGreaterEqual(envelope["minimum_margin_expanded_gap_m"], .25)
        self.assertFalse(self.result["deterministic_stagger_required"])

    def test_mask_or_root_changes_block_instead_of_narrowing_candidates(self):
        for mask in (np.zeros((1, 2, 4), dtype=bool), np.ones((1, 2, 4), dtype=bool),
                     paths.base.EXPECTED_MASK.astype(np.int64)):
            with self.subTest(mask=mask.tolist()), mock.patch.object(paths.base, "_read_assets") as assets:
                with self.assertRaises(paths.LearningPathPreflightError):
                    paths.run_learning_path_preflight(feasible_mask=mask)
                assets.assert_not_called()
        roots = paths.base._roots(None)
        specs = [dict(robot_id=r, prim_path=f"/World/CR12_{r}", expected_root_pose=roots[r]) for r in (0, 1)]
        broken = copy.deepcopy(specs)
        broken[1]["expected_root_pose"][1, 3] = 1.
        with self.assertRaises(paths.LearningPathPreflightError):
            paths.run_learning_path_preflight(instance_specs=broken)

    def test_first_blocked_cross_episode_candidate_is_not_skipped(self):
        # Fault injection tests fail-closed orchestration only. The successful
        # nominal evidence above uses the actual mathematical driver/guards.
        calls = []
        def injected(*args):
            calls.append(args[7])
            if len(calls) == 3:
                raise paths.base.pc.PoseCheckError("COMMAND_REJECTED", "synthetic next-episode guard rejection")
            return {}
        with mock.patch.object(paths, "_advance_nominal_task", side_effect=injected):
            with self.assertRaises(paths.LearningPathPreflightError) as raised:
                paths.run_learning_path_preflight()
        self.assertEqual(raised.exception.category, "PREFLIGHT_BLOCKED")
        self.assertEqual(raised.exception.candidate, "r0_ep1_01_ep2_01")
        self.assertEqual(len(calls), 3)

    def test_blocked_cli_writes_evidence_and_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "blocked.json"
            error = paths.LearningPathPreflightError("synthetic refusal", candidate="r1_ep1_10_ep2_01")
            with mock.patch.object(paths, "run_learning_path_preflight", side_effect=error):
                self.assertEqual(paths.main(["--output", str(output)]), 2)
            result = json.loads(output.read_text(encoding="utf-8"))
            self.assertFalse(result["passed"])
            self.assertEqual(result["status"], "PREFLIGHT_BLOCKED")
            self.assertEqual(result["failed_candidate"], error.candidate)

    def test_evidence_json_and_runtime_limitations_are_explicit(self):
        json.dumps(self.result, allow_nan=False)
        self.assertFalse(self.result["physics_runtime_performed"])
        self.assertFalse(self.result["policy_sampling_performed"])
        self.assertTrue(self.result["contact_force_and_freshness"].startswith("NOT_EVALUATED"))
        self.assertIn("no Camera/C/receipt", self.result["terminal_proxy"])
        self.assertEqual(len(self.result["assets"]["usd_layers"]), 4)
        self.assertEqual(len(self.result["assets"]["direct_mesh_references"]), 20)

    def test_import_does_not_load_tensor_or_simulator_libraries(self):
        source = (
            "import sys; sys.path.insert(0, 'scripts/environments'); "
            "import _cr12_learning_path_preflight; "
            "assert not any(n.split('.')[0] in ('torch','isaaclab','isaaclab_tasks','omni','pxr') "
            "for n in sys.modules); print('CPU_IMPORT_ONLY')"
        )
        result = subprocess.run([sys.executable, "-I", "-B", "-c", source], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CPU_IMPORT_ONLY", result.stdout)


if __name__ == "__main__":
    unittest.main()

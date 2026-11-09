"""Targeted CPU nominal-path checks; no simulator or policy sampling."""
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
import _cr12_policy_path_preflight as preflight


class PolicyPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = preflight.run_policy_path_preflight()

    def test_both_orders_and_all_initial_choice_pairs_have_nominal_evidence(self):
        result = self.result
        self.assertTrue(result["passed"])
        self.assertFalse(result["physics_runtime_performed"])
        self.assertEqual([r["task_order"] for r in result["sequences"]],
                         [[0, 1], [1, 0], [2, 3], [3, 2]])
        self.assertEqual(result["covered_initial_choice_combinations"], [[0, 2], [0, 3], [1, 2], [1, 3]])
        for row in result["sequences"]:
            self.assertTrue(row["controller_integrator_continuous"])
            self.assertGreater(row["production_AABB_checks"], 0)
            self.assertGreater(row["minimum_forbidden_self_separation_bound_m"], 0)
            self.assertGreater(row["minimum_arm_ground_bound_m"], 0)
            first, second = row["requests"]
            self.assertEqual(first["integrator_generation_end"], second["integrator_generation_start"])
            self.assertLessEqual(row["maximum_raw_DLS_update_rad"], .035)
            self.assertLessEqual(row["maximum_command_step_rad"], .00125)
            self.assertLessEqual(row["maximum_command_velocity_rad_s"], .15)
            for request in row["requests"]:
                self.assertGreaterEqual(request["stable_samples"], 121)
                self.assertLessEqual(request["ideal_ticks_to_arrival"], 960)
                self.assertLessEqual(request["position_error_m"], .002)
                self.assertLessEqual(request["orientation_error_rad"], np.radians(.25))

    def test_reverse_order_includes_real_zero_displacement_candidate(self):
        for row in (self.result["sequences"][1], self.result["sequences"][3]):
            first = row["requests"][0]
            np.testing.assert_array_equal(first["start_scanner"], first["target_scanner"])
            self.assertEqual(first["position_error_m"], 0.)
            self.assertGreaterEqual(first["ideal_ticks_to_arrival"], 600)

    def test_trust_boxes_cover_independent_progress_without_stagger(self):
        result = self.result["cross_robot_envelope"]
        self.assertEqual(result["cross_shape_pairs"], 100)
        self.assertTrue(result["all_relative_progress_and_waits"])
        self.assertGreaterEqual(result["minimum_margin_expanded_gap_m"], .25)
        self.assertFalse(self.result["deterministic_stagger_required"])
        self.assertIn("not a whole-box", result["limitation"])

    def test_cross_envelope_rejects_overlap_not_only_equal_progress(self):
        urdf, colliders, _ = preflight._read_assets(preflight.DEFAULT_USD)
        model = preflight.pc.KinematicModel.from_derived_urdf(urdf)
        corners, levers = preflight._shape_math(model, colliders)
        roots = preflight._roots(None)
        roots[1][1, 3] = 1.5
        with self.assertRaises(preflight.PolicyPathPreflightError):
            preflight._cross_trust_envelope(model, colliders, corners, levers, roots)

    def test_changed_or_narrowed_mask_is_rejected_before_assets(self):
        for mask in (np.zeros((1, 2, 4), dtype=bool), np.ones((1, 2, 4), dtype=bool),
                     preflight.EXPECTED_MASK.astype(np.int64)):
            with self.subTest(mask=mask.tolist()), self.assertRaises(preflight.PolicyPathPreflightError):
                preflight.run_policy_path_preflight(feasible_mask=mask)

    def test_changed_roots_are_not_silently_qualified(self):
        roots = preflight._roots(None)
        specs = [dict(robot_id=r, prim_path=f"/World/CR12_{r}", expected_root_pose=roots[r]) for r in (0, 1)]
        np.testing.assert_array_equal(preflight._roots(specs)[1], roots[1])
        broken = copy.deepcopy(specs)
        broken[1]["expected_root_pose"][1, 3] = 1.
        with self.assertRaises(preflight.PolicyPathPreflightError):
            preflight._roots(broken)

    def test_asset_evidence_is_direct_and_json_safe(self):
        assets = self.result["assets"]
        self.assertEqual(len(assets["usd_layers"]), 4)
        self.assertEqual(len(assets["direct_mesh_references"]), 20)
        self.assertFalse(assets["usd_composition_reparsed"])
        self.assertTrue(all(Path(r["path"]).is_file() for r in assets["usd_layers"]))
        json.dumps(self.result, allow_nan=False)

    def test_missing_usd_layer_blocks_before_any_numeric_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cr12_fixed_lift0.usd"
            path.write_bytes(b"PXR-USDC" + b"fixture")
            # An explicit file-availability fixture, not a simulator substitute.
            with mock.patch.object(preflight, "DEFAULT_USD", path):
                with self.assertRaises(preflight.PolicyPathPreflightError):
                    preflight._read_assets(path)

    def test_import_has_no_tensor_or_simulator_side_effects(self):
        source = (
            "import sys; sys.path.insert(0, 'scripts/environments'); "
            "import _cr12_policy_path_preflight; "
            "assert not any(n.split('.')[0] in ('torch','isaaclab','isaaclab_tasks','omni','pxr') "
            "for n in sys.modules); print('CPU_IMPORT_ONLY')"
        )
        result = subprocess.run([sys.executable, "-I", "-B", "-c", source], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CPU_IMPORT_ONLY", result.stdout)


if __name__ == "__main__":
    unittest.main()

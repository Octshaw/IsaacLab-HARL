"""C2 partial CPU contracts: real Authority, synthetic physical reports.

CSV poses are checked as external data only. No Native mapping, Articulation,
Camera, actual Collector integration, learned policy or App is claimed here.
"""
import csv
import importlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
import test_assignment_phase_b2_i4_authoritative_prereset_terminal_critic_sidecar_pure as i4
import test_assignment_phase_b2_i1_immutable_policy_evidence_current_projectors_pure as evidence

base = i4.BASE
R = importlib.import_module(evidence.PACKAGE + ".assignment_cr12_learning_contract")
CSV = importlib.import_module(evidence.PACKAGE + ".viewpoint_csv")
I2 = importlib.import_module(evidence.PACKAGE + ".assignment_event_policy_decision")
DATA = ROOT / "source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/configs/viewpoints"


class ActualCpuFixture:
    def __init__(self):
        self.wrapper, self.raw, _, self.domain = base._compose(envs=1, robots=3, tasks=50)
        self.wrapper.reset()
        self.problem = i4._problem(E=1, M=3, N=50)
        poses = torch.tensor(CSV.load_fixed_viewpoint_csv(DATA / "synthetic_smoke_n50.csv").poses)
        self.problem.update(viewpoint_pos=poses[None, :, :3], viewpoint_quat=poses[None, :, 3:])
        # These robot poses/feasibility are CPU fixture inputs, not a Native map.
        self.problem["cost_matrix"] = torch.cdist(self.problem["scanner_pos"], self.problem["viewpoint_pos"])
        self.scale = evidence.SCHEMA.build_event_policy_scale_contract_v2(
            M=3, N=50, ordered_agent_names=self.problem["agent_names"], ordered_task_ids=tuple(range(50)),
            scene_env_spacing=12., sim_dt_seconds=1/120, control_decimation=12, episode_time_limit_seconds=42.)
        self.ledger = R.Cr12TeamRewardLedgerV1(run_instance_id="C2-CPU-synthetic-physics",
            current_read_port=self.domain.current_read_port)
        self.steps = 0

    def snapshot(self):
        physical = evidence.EVIDENCE.capture_event_policy_physical_problem_evidence_v2(
            assignment_problem=self.problem, episode_progress_steps=torch.tensor([self.steps]), scale_contract=self.scale)
        return evidence.EVIDENCE.capture_current_event_policy_evidence_snapshot_v2(
            current_publication=self.domain.current_read_port.read_current(),
            current_open_window_view=self.domain.interstep_fence_read_port.read(),
            physical_evidence=physical, scale_contract=self.scale)

    def step(self, proposals, *, complete=False):
        def physical(command):
            self.raw.validation.validate_physical_step_entry_for_active_call()
            self.raw.validation.validate_physical_finalization_for_active_call()
            current = self.domain.current_read_port.read_current()
            self.admission = self.ledger.begin_transition(admitted_publication=current, physics_step_before=self.steps * 12)
            state = current.lifecycle_state
            signals = torch.zeros(1, 3, 50, dtype=torch.bool)
            if complete:
                for task in range(50):
                    owner = int(state.ownership[0, task])
                    if owner >= 0:
                        signals[0, owner, task] = True
            self.steps += 1
            report = i4.DOMAIN._StagedPreResetPhysicalReport(device=torch.device("cpu"),
                coverage_before_transition=state.task_state == int(base.TaskState.COMPLETED),
                raw_new_candidate=signals, physical_truncated=torch.tensor([False]), time_limit_reached=torch.tensor([False]))
            self.outcome = self.domain.environment_port.finalize_physical_transition(report)
            self.receipt = self.ledger.complete_transition(admission=self.admission,
                outcome=self.outcome, physics_step_after=self.steps * 12)
            return (self.raw._obs(), {a: self.receipt.rewards[:, r, 0] for r, a in enumerate(self.raw.possible_agents)},
                {a: self.outcome.terminated for a in self.raw.possible_agents},
                {a: self.outcome.truncated for a in self.raw.possible_agents}, {})
        decision = base._decision(self.wrapper, feasible=self.problem["feasible_mask"], costs=self.problem["cost_matrix"])
        with patch.object(self.raw, "step", side_effect=physical):
            return base._step(self.wrapper, decision, [proposals])


class M3N50RewardTests(unittest.TestCase):
    def test_external_csv_order_conventions_and_rejected_reordering(self):
        for name in ("synthetic_smoke_n50.csv", "component_mesh_jittered_n50.csv"):
            loaded = CSV.load_fixed_viewpoint_csv(DATA / name)
            self.assertEqual(loaded.ids, tuple(range(50)))
            self.assertEqual(loaded.conventions, CSV.VIEWPOINT_CSV_CONVENTIONS)
            with (DATA / name).open(newline="", encoding="utf-8-sig") as source:
                rows = list(csv.DictReader(source))
            for t, row in enumerate(rows):
                self.assertEqual(loaded.poses[t], tuple(float(row[k]) for k in ("x", "y", "z", "qw", "qx", "qy", "qz")))
            with tempfile.TemporaryDirectory() as directory:
                invalid = Path(directory) / "reordered.csv"
                rows[0], rows[49] = rows[49], rows[0]
                with invalid.open("w", newline="", encoding="utf-8") as target:
                    writer = csv.DictWriter(target, fieldnames=CSV.VIEWPOINT_CSV_COLUMNS)
                    writer.writeheader(); writer.writerows(rows)
                with self.assertRaisesRegex(ValueError, "file order"):
                    CSV.load_fixed_viewpoint_csv(invalid)

    def test_three_owner_completions_are_one_team_receipt(self):
        f = ActualCpuFixture()
        f.step([0, 24, 49])
        f.step([0, 24, 49], complete=True)
        self.assertEqual(len(f.ledger.receipts), 2)
        r = f.receipt
        self.assertEqual(r.completed_task_owners, ((0, 0), (24, 1), (49, 2)))
        self.assertEqual(r.delta_completion, 3)
        self.assertAlmostEqual(r.team_reward, 3 - .004 * .1)
        self.assertEqual(tuple(r.rewards.shape), (1, 3, 1))
        self.assertTrue(torch.equal(r.rewards, torch.full((1, 3, 1), r.team_reward)))
        self.assertEqual(int((r.result.updated_ownership >= 0).sum()), 0)
        self.assertIs(r.result, f.outcome.result)
        with self.assertRaisesRegex(R.Cr12LearningContractError, "admission_identity"):
            f.ledger.complete_transition(admission=f.admission, outcome=f.outcome, physics_step_after=24)
        self.assertEqual(len(f.ledger.receipts), 2)
        f.step([50, 50, 50])
        self.assertEqual(len(f.ledger.receipts), 3)
        self.assertEqual(f.receipt.delta_completion, 0)
        self.assertAlmostEqual(f.receipt.team_reward, -.0004)

    def test_original_resolver_conflict_no_claim_and_capacity_rejection(self):
        f = ActualCpuFixture()
        f.problem["cost_matrix"][0, :, 49] = torch.tensor([900., 800., 700.])
        f.step([49, 49, 49])
        state = f.domain.current_read_port.read_current().lifecycle_state
        self.assertEqual(int(state.ownership[0, 49]), 2)
        self.assertEqual(int((state.ownership >= 0).sum()), 1)
        self.assertFalse(bool(state.cumulative_failed_pairs.any()))
        f.step([50, 50, 49])
        self.assertEqual(f.receipt.delta_completion, 0)
        old = f.domain.current_read_port.read_current()
        before = len(f.ledger.receipts)
        with self.assertRaises(ValueError):
            f.step([300, 50, 49])
        self.assertIs(f.domain.current_read_port.read_current(), old)
        self.assertEqual(len(f.ledger.receipts), before)
        with self.assertRaises(R.Cr12LearningContractError):
            R.validate_cr12_team_rewards_v1(torch.zeros(1, 10, 1), device="cpu", num_robots=3)
        with self.assertRaises(R.Cr12LearningContractError):
            R.validate_cr12_team_rewards_v1(torch.tensor([[[0.], [0.], [1.]]]), device="cpu", num_robots=3)

    def test_actual_v2_all_rows_and_mask_use_same_order(self):
        f = ActualCpuFixture()
        f.problem["feasible_mask"][0, 2, 49] = False
        snapshot = f.snapshot()
        self.assertEqual(tuple(snapshot.actor_obs.shape), (1, 3, 1523))
        self.assertEqual(tuple(snapshot.semantic_share_obs.shape), (1, 1520))
        def block(name, shape):
            row = next(r for r in snapshot.critic_block_layout if r.name == name)
            return snapshot.semantic_share_obs[:, row.start:row.stop].reshape(shape)
        torch.testing.assert_close(block("task_pose", (1, 50, 7))[..., :3], f.problem["viewpoint_pos"] / 12.)
        torch.testing.assert_close(block("explicit_physical_feasibility", (1, 3, 50)), f.problem["feasible_mask"].float())
        torch.testing.assert_close(block("geometric_pair_ranking_cost", (1, 3, 50)), f.problem["cost_matrix"] / 12.)
        decision = I2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=snapshot)
        self.assertEqual(tuple(decision.available_actions_bool.shape), (1, 3, 51))
        self.assertFalse(bool(decision.available_actions_bool[0, 2, 49]))
        self.assertTrue(bool(decision.available_actions_bool[0, :, 50].all()))
        self.assertEqual(snapshot.scale_contract["ordered_task_ids"], tuple(range(50)))


if __name__ == "__main__":
    unittest.main(verbosity=2)

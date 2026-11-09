"""Real canonical authority/adapter, explicitly synthetic CPU physics and custody.

No simulation, optimization, returns, ValueNorm update or checkpoint operation.
"""
from dataclasses import replace
import unittest

import torch

from test_cr12_lifecycle_execution_adapter import module
from test_cr12_dual_execution_adapter import DualFakeHost

R = module("assignment_cr12_learning_contract")


class RewardFixture:
    def __init__(self, **kwargs):
        self.host = DualFakeHost()
        self.ledger = R.Cr12TeamRewardLedgerV1(run_instance_id="synthetic_cpu_reward",
            current_read_port=self.host.domain.current_read_port, **kwargs)
        self.receipts = []
        self.admissions = []
        self.host.before_finalize = self.before
        self.host.after_finalize = self.after

    def before(self, host):
        self.admissions.append(self.ledger.begin_transition(
            admitted_publication=host.domain.current_read_port.read_current(), physics_step_before=host.step_count-12))

    def after(self, host):
        self.receipts.append(self.ledger.complete_transition(admission=self.admissions[-1],
            outcome=host.latest, physics_step_after=host.step_count))


class RewardContractTests(unittest.TestCase):
    def test_zero_one_and_two_owner_qualified_completions(self):
        for modes, count, reward in (({},0,-.0004), ({0:"completed"},1,.9996),
                                    ({0:"completed",1:"completed"},2,1.9996)):
            with self.subTest(count=count):
                f = RewardFixture(); f.host.claim([0,2], modes)
                r = f.receipts[-1]
                self.assertEqual(r.delta_completion, count)
                self.assertAlmostEqual(r.team_reward, reward, places=12)
                self.assertEqual(r.delta_seconds, .1)
                self.assertTrue(torch.equal(r.rewards, torch.full((1,2,1), reward)))
                self.assertIs(r.result, f.host.latest.result)
                self.assertIs(f.ledger.validate_receipt(r), r)

    def test_two_tasks_have_distinct_owner_keys_in_one_transition(self):
        f=RewardFixture(); f.host.claim([0,2], {0:"completed",1:"completed"})
        r=f.receipts[-1]
        self.assertEqual(r.completed_task_owners, ((0,0),(2,1)))
        self.assertEqual(r.authority_receipt_id, int(f.host.latest.result.authority_receipt_id[0]))
        self.assertEqual(r.facts_consume_token, int(f.host.latest.result.facts_consume_token[0]))

    def test_duplicate_completion_and_receipt_do_not_mutate_ledger(self):
        f=RewardFixture(); f.host.claim([0,2], {0:"completed"})
        before=f.ledger.receipts
        for _ in range(2):
            with self.assertRaisesRegex(R.Cr12LearningContractError, "admission_identity"):
                f.ledger.complete_transition(admission=f.admissions[-1], outcome=f.host.latest, physics_step_after=12)
        self.assertEqual(f.ledger.receipts, before)

    def test_release_then_new_claim_can_complete_once(self):
        f=RewardFixture(); f.host.claim([0,2], {0:"cancelled"})
        self.assertEqual(f.receipts[-1].delta_completion, 0)
        self.assertTrue(bool(f.receipts[-1].result.released_tasks[0,0]))
        f.host.claim([0,2], {0:"completed"})
        self.assertEqual(f.receipts[-1].completed_task_owners, ((0,0),))
        self.assertEqual(sum(r.delta_completion for r in f.receipts), 1)

    def test_unavailable_fact_adds_no_credit_beyond_its_real_completion(self):
        f=RewardFixture(); f.host.overrides[0]={"resource_healthy":False}
        # The current execution adapter implements C+U, not a U-only reporter.
        f.host.claim([0,2], {0:"completed_unavailable"})
        self.assertEqual(f.receipts[-1].delta_completion, 1)
        self.assertAlmostEqual(f.receipts[-1].team_reward, .9996)
        self.assertEqual(int(f.receipts[-1].result.updated_robot_state[0,0]), 3)

    def test_new_episode_same_task_is_new_instance_and_history_ack_are_not_reward(self):
        f=RewardFixture(); f.host.claim([0,2], {0:"completed",1:"completed"})
        terminal=f.host.claim([1,3], {0:"completed",1:"completed"})
        old=f.receipts[-1]
        self.assertEqual(len(f.ledger.receipts), 2)
        self.assertEqual(len(terminal.terminal_historical_payload), 1)
        self.assertEqual(f.host.domain.terminal_consumer_port.capture_pending_terminal_artifacts(), ())
        # Rebuild/copy/ACK did not create another receipt or consume physical time.
        f.host.claim([0,2], {0:"completed",1:"completed"})
        self.assertEqual(f.receipts[-1].episode_generation, old.episode_generation+1)
        self.assertEqual(f.receipts[-1].transition_generation, old.transition_generation+1)
        self.assertEqual(sum(r.delta_completion for r in f.receipts), 6)

    def test_idle_forced_and_capture_wait_still_cost_physics_time(self):
        f=RewardFixture(); f.host.claim([4,4]); f.host.claim([0,2]); f.host.continue_step()
        self.assertEqual([r.team_reward for r in f.receipts], [-.0004]*3)
        self.assertEqual([r.physics_step_after for r in f.receipts], [12,24,36])

    def test_actual_first_baseline_excludes_warm_setup(self):
        f=RewardFixture(); f.host.step_count=2; f.host.claim([4,4])
        r=f.receipts[-1]
        self.assertEqual((r.physics_step_before,r.physics_step_after), (2,14))
        self.assertEqual(r.delta_seconds, .1)

    def test_reward_tensor_clones_cannot_change_historical_receipt(self):
        f=RewardFixture(); f.host.claim([0,2], {0:"completed"})
        r=f.receipts[-1]; t=r.rewards; t.zero_()
        self.assertAlmostEqual(float(r.rewards[0,0,0]), .9996, places=6)
        copied=replace(r)
        with self.assertRaisesRegex(R.Cr12LearningContractError, "reward_receipt"):
            f.ledger.validate_receipt(copied)

    def test_foreign_current_publication_is_rejected(self):
        f=RewardFixture(); other=DualFakeHost()
        with self.assertRaisesRegex(R.Cr12LearningContractError, "domain_identity"):
            f.ledger.begin_transition(admitted_publication=other.domain.current_read_port.read_current(), physics_step_before=0)

    def test_owner_requires_the_post_claim_admitted_state(self):
        f=RewardFixture()
        admission=f.ledger.begin_transition(admitted_publication=f.host.domain.current_read_port.read_current(), physics_step_before=0)
        f.host.before_finalize=None
        f.host.after_finalize=lambda h: None
        f.host.claim([0,2], {0:"completed"})
        with self.assertRaisesRegex(R.Cr12LearningContractError, "completion_owner"):
            f.ledger.complete_transition(admission=admission, outcome=f.host.latest, physics_step_after=12)
        self.assertEqual(f.ledger.receipts, ())

    def test_historical_result_after_rebuild_cannot_be_rewarded(self):
        f=RewardFixture(); f.host.claim([0,2], {0:"completed",1:"completed"})
        f.host.after_finalize=lambda h: None
        f.host.claim([1,3], {0:"completed",1:"completed"})
        with self.assertRaisesRegex(R.Cr12LearningContractError, "authority_source"):
            f.ledger.complete_transition(admission=f.admissions[-1], outcome=f.host.latest, physics_step_after=24)
        self.assertEqual(len(f.ledger.receipts), 1)

    def test_partial_and_admission_abort_never_create_slot(self):
        for status, ticks in (("partial",5),("admission_abort",0),("unsafe",12)):
            with self.subTest(status=status):
                f=RewardFixture()
                a=f.ledger.begin_transition(admitted_publication=f.host.domain.current_read_port.read_current(), physics_step_before=2)
                with self.assertRaisesRegex(R.Cr12LearningContractError, "incomplete_transition"):
                    f.ledger.complete_transition(admission=a, outcome=None, physics_step_after=2+ticks,status=status)
                self.assertTrue(f.ledger.poisoned); self.assertEqual(f.ledger.receipts, ())
                self.assertEqual(f.ledger.abort_evidence, (2,2+ticks,status))

    def test_wrong_tick_span_and_boolean_clock_rejected_atomically(self):
        f=RewardFixture(); f.host.after_finalize=lambda h: None; f.host.claim([0,2])
        for ticks in (11,13,True):
            with self.assertRaises(R.Cr12LearningContractError):
                f.ledger.complete_transition(admission=f.admissions[-1], outcome=f.host.latest,physics_step_after=ticks)
        self.assertEqual(f.ledger.receipts, ())
        f.after(f.host)

    def test_current_outcome_not_camera_or_history_projection(self):
        f=RewardFixture(); f.host.after_finalize=lambda h: None; f.host.claim([0,2])
        for invalid in (f.host.latest.result, {"completed": True}, "SUCCEEDED_OFF"):
            with self.assertRaisesRegex(R.Cr12LearningContractError, "outcome_type"):
                f.ledger.complete_transition(admission=f.admissions[-1],outcome=invalid,physics_step_after=12)

    def test_capacity_and_clock_continuity_are_bounded(self):
        f=RewardFixture(max_transitions=1); f.host.claim([4,4])
        with self.assertRaisesRegex(R.Cr12LearningContractError, "reward_capacity"):
            f.ledger.begin_transition(admitted_publication=f.host.domain.current_read_port.read_current(),physics_step_before=12)
        g=RewardFixture(); g.host.claim([4,4])
        with self.assertRaisesRegex(R.Cr12LearningContractError, "tick_continuity"):
            g.ledger.begin_transition(admitted_publication=g.host.domain.current_read_port.read_current(),physics_step_before=13)

    def test_team_shape_dtype_finite_and_gradient_rejections(self):
        bad=(torch.tensor([[[0.],[1.]]]), torch.zeros((1,1,1)), torch.zeros((1,2,1),dtype=torch.float64),
             torch.full((1,2,1),float("nan")), torch.full((1,2,1),float("inf")),
             torch.ones((1,2,1),requires_grad=True), [[[0.],[0.]]])
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(R.Cr12LearningContractError): R.validate_cr12_team_rewards_v1(value,device="cpu")
        good=torch.ones((1,2,1)); out=R.validate_cr12_team_rewards_v1(good,device="cpu")
        self.assertNotEqual(good.data_ptr(),out.data_ptr())


if __name__ == "__main__":
    unittest.main()

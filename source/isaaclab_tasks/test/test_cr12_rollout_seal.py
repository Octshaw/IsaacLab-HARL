"""Targeted L1 canonical CPU prefix tests; no PhysX or optimizer execution."""
from __future__ import annotations

from dataclasses import replace
import unittest
from unittest.mock import patch

import torch

from cr12_learning_fixture import LearningFixture, NoLearningOperations, CB, module


class PrefixSealTests(unittest.TestCase):
    def setUp(self):
        self.traps = NoLearningOperations()
        self.traps.__enter__()

    def tearDown(self):
        self.traps.close()

    def assert_tensor_equal(self, left, right):
        self.assertEqual(left.dtype, right.dtype)
        self.assertEqual(left.device, right.device)
        self.assertEqual(left.shape, right.shape)
        torch.testing.assert_close(left, right, rtol=0, atol=0, equal_nan=True)

    def assert_exact_prefix(self, fixture, certificate):
        source, target, length = fixture.route, certificate.target_route, certificate.effective_length
        self.assertEqual(target.episode_length, length)
        self.assertEqual(target.critic_buffer.episode_length, length)
        self.assertIs(target.current_decision_bundle, source.current_decision_bundle)
        self.assertEqual(source.prefix_ownership_state, "SEALED_TRANSFERRED")
        self.assertEqual(target.prefix_ownership_state, "SEALED_READY")
        self.assertFalse(source.poisoned)
        for old, new in zip(source.actor_storages, target.actor_storages):
            self.assertEqual(new.next_action_slot, length)
            self.assertEqual(len(new.decision_bundle_refs), length + 1)
            for first, second in zip(old.decision_bundle_refs[:length + 1], new.decision_bundle_refs):
                self.assertIs(first, second)
            for name in ("obs", "available_actions", "decision_valid_masks", "active_masks", "action_ids", "action_logprobs"):
                new_value = getattr(new, name)
                self.assert_tensor_equal(getattr(old, name)[:len(new_value)], new_value)
        for name in ("share_obs", "rnn_states_critic", "masks", "bad_masks", "value_preds", "rewards",
                     "termination_reason", "timeout_bootstrap_masks", "timeout_bootstrap_value_preds"):
            new_value = getattr(target.critic_buffer, name)
            self.assert_tensor_equal(getattr(source.critic_buffer, name)[:len(new_value)], new_value)
        for old, new in zip(source.prefix_actor_state_v1(), target.prefix_actor_state_v1()):
            self.assert_tensor_equal(old[:length + 1], new)
        self.assertEqual(tuple(source.collector.consumed_terminal_keys), tuple(target.collector.consumed_terminal_keys))
        self.assertEqual(certificate.counter_evidence.business_transitions, length)
        self.assertEqual(certificate.counter_evidence.business_physics_ticks, length * 12)
        self.assertEqual(certificate.counter_evidence.storage_imports, length)
        self.assertEqual(fixture.counters().storage_imports, 0)
        self.assertEqual(source.collector.consumption_count, length)
        self.assertEqual(target.collector.consumption_count, 0)
        self.assertEqual(target.collector.imported_slot_count, length)
        self.assertEqual(certificate.source_kind, "cpu_synthetic")

    def test_short_prefix_real_canonical_storage_and_identity(self):
        f = LearningFixture(capacity=7, episode_count=1)
        f.collect_episode()
        self.assertEqual(len(f.journal.entries), 4)
        self.assertEqual([bool(e.receipt.proposal_envelope.decision_valid_mask.all()) for e in f.journal.entries],
                         [True, False, True, False])
        sample_calls = tuple(len(actor.calls) for actor in f.actors)
        critic_calls = len(f.critic.calls)
        seal = f.journal.seal_completed_prefix()
        self.assert_exact_prefix(f, seal)
        self.assertEqual(tuple(len(actor.calls) for actor in f.actors), sample_calls)
        self.assertEqual(len(f.critic.calls), critic_calls)
        self.assertEqual(seal.completed_episodes, 1)
        self.assertEqual(tuple(seal.target_route.critic_buffer.share_obs.shape), (5, 1, 143))
        self.assertEqual(tuple(seal.target_route.actor_storages[0].obs.shape), (5, 1, 145))

    def test_capacity_exact_with_wrapped_buffer_cursor(self):
        f = LearningFixture(capacity=4, episode_count=1)
        f.collect_episode()
        self.assertEqual(f.critic_buffer.step, 0)
        self.assertEqual(f.route.actor_storages[0].next_action_slot, 4)
        self.assert_exact_prefix(f, f.journal.seal_completed_prefix())

    def test_two_episodes_same_tasks_keep_old_evidence_and_distinct_keys(self):
        f = LearningFixture(capacity=11, episode_count=2)
        f.collect_episode()
        first_terminal = f.journal.entries[-1]
        old_history = first_terminal.receipt.facade_result.terminal_historical_payload
        old_input = first_terminal.receipt.decision_bundle.evidence_snapshot.actor_obs.clone()
        f.collect_episode()
        self.assertEqual(f.counters().admitted_resets, 1)
        self.assertEqual(f.counters().logical_rebuilds, 2)
        self.assertEqual(len(f.journal.entries), 8)
        self.assertEqual(sum(r.delta_completion for r in f.host.reward_receipts), 8)
        self.assertEqual({r.episode_generation for r in f.host.reward_receipts}, {0, 1})
        self.assertIs(first_terminal.receipt.facade_result.terminal_historical_payload, old_history)
        self.assert_tensor_equal(first_terminal.receipt.decision_bundle.evidence_snapshot.actor_obs, old_input)
        self.assertEqual(len(f.route.collector.consumed_terminal_keys), 2)
        self.assert_exact_prefix(f, f.journal.seal_completed_prefix())

    def test_raw_no_claim_and_forced_rows_keep_time_reward_and_behavior(self):
        f = LearningFixture(capacity=9, episode_count=1, actions=([4], [4]))
        first = f.journal.collect_step()
        self.assertEqual(first.proposal_envelope.action_ids.tolist(), [[[4], [4]]])
        self.assertEqual(first.facade_result.admitted_effective_assignment.tolist(), [[-1, -1]])
        self.assertTrue(bool(first.proposal_envelope.decision_valid_mask.all()))
        self.assertEqual(f.latest_reward_receipt.delta_completion, 0)
        self.assertAlmostEqual(f.latest_reward_receipt.team_reward, -.0004)
        f.collect_episode()
        seal = f.journal.seal_completed_prefix()
        self.assertEqual(seal.effective_length, 5)
        self.assert_exact_prefix(f, seal)

    def test_timeout_uses_old_sidecar_once_and_does_not_reevaluate_on_import(self):
        f = LearningFixture(capacity=4, episode_count=1, timeout_at=1, actions=([4], [4]))
        receipt = f.collect_episode()
        self.assertTrue(bool(receipt.harl_step_result[3].all()))
        self.assertTrue(bool(f.critic_buffer.timeout_bootstrap_masks[0].all()))
        self.assertEqual(len(f.critic.calls), 2)  # current plus canonical old-sidecar timeout.
        original_batch = f.route.committed_prefix_entries[0][1]
        original_keys = tuple(f.route.collector.consumed_terminal_keys)
        seal = f.journal.seal_completed_prefix()
        self.assertIs(seal.entries[0].event_batch, original_batch)
        self.assertEqual(len(f.critic.calls), 2)
        self.assertEqual(tuple(seal.target_route.collector.consumed_terminal_keys), original_keys)
        self.assert_exact_prefix(f, seal)

    def test_empty_and_nonterminal_prefix_are_not_sealable(self):
        f = LearningFixture()
        with self.assertRaises(Exception):
            f.journal.seal_completed_prefix()
        f.journal.collect_step()
        with self.assertRaises(Exception):
            f.journal.seal_completed_prefix()
        self.assertEqual(len(f.journal.entries), 1)

    def test_route_step_outside_journal_creates_detectable_hole(self):
        f = LearningFixture()
        f.route.collect_step()
        with self.assertRaises(Exception):
            f.journal.collect_step()
        self.assertEqual(len(f.journal.entries), 0)

    def test_live_unacked_unhealthy_or_poisoned_boundary_rejected(self):
        cases = ({"active_requests": 1}, {"live_bindings": 1}, {"pending_receipts": 1},
                 {"pending_terminal_artifacts": 1}, {"cameras_off": (True, False)},
                 {"resources_healthy": (False, True)}, {"poisoned": True},
                 {"domain_identity": object()}, {"current_publication_identity": object()})
        for override in cases:
            with self.subTest(override=override):
                f = LearningFixture(capacity=6, episode_count=1)
                f.collect_episode()
                f.boundary_overrides = override  # Explicit synthetic negative witness.
                with self.assertRaises(Exception):
                    f.journal.seal_completed_prefix()
                self.assertNotEqual(f.journal.state, "SEALED_TRANSFERRED")

    def test_wrong_reset_physics_or_import_counters_rejected(self):
        for override in ({"admitted_resets": 2}, {"business_transitions": 5},
                         {"business_physics_ticks": 47}, {"collector_consumptions": 3}, {"storage_imports": 4}):
            with self.subTest(override=override):
                f = LearningFixture(capacity=6, episode_count=1)
                f.collect_episode()
                f.counter_overrides = override
                with self.assertRaises(Exception):
                    f.journal.seal_completed_prefix()

    def test_partial_abort_never_commits_normal_slot(self):
        f = LearningFixture()
        f.host.partial_abort = True
        with self.assertRaises(Exception):
            f.journal.collect_step()
        self.assertEqual(f.host.step_count, 5)
        self.assertEqual(len(f.journal.entries), 0)
        self.assertEqual(f.route.actor_storages[0].next_action_slot, 0)
        self.assertTrue(f.route.poisoned)
        with self.assertRaises(Exception):
            f.journal.seal_completed_prefix()

    def test_failed_collect_between_critic_and_actor_insert_cannot_seal(self):
        f = LearningFixture()
        f.fail_observer_at = "I5a_critic_buffer_insert"
        with self.assertRaisesRegex(RuntimeError, "observer failure"):
            f.journal.collect_step()
        self.assertEqual(f.host.complete_transitions, 1)
        self.assertEqual(f.route.collector.consumption_count, 1)
        self.assertEqual(f.critic_buffer.step, 1)
        self.assertEqual(f.route.actor_storages[0].next_action_slot, 0)
        self.assertEqual(f.route.committed_prefix_entries, ())
        self.assertEqual(f.journal.entries, ())
        self.assertTrue(f.route.poisoned)
        with self.assertRaises(Exception):
            f.journal.seal_completed_prefix()

    def test_source_retired_collection_finish_and_new_transfer_denied(self):
        f = LearningFixture(capacity=6, episode_count=1)
        f.collect_episode()
        seal = f.journal.seal_completed_prefix()
        for buffer in (f.critic_buffer, seal.target_route.critic_buffer):
            # Unpatched stock entry must reject ownership before any math.
            with self.assertRaises(CB.EventCriticBufferError) as caught:
                buffer.compute_returns(torch.zeros((1, 1)), f.value_normalizer)
            self.assertEqual(caught.exception.failure_code, "prefix_ownership")
        for call in (f.journal.collect_step, f.route.collect_step, f.route.finish_rollout,
                     f.journal.seal_completed_prefix, f.route.require_reviewed_preflight_owner_v1,
                     f.route.critic_buffer.require_update_owner_v1,
                     seal.target_route.collect_step,
                     lambda: seal.target_route.import_completed_prefix_v1(receipts=(), event_batches=(), seal_token=object())):
            with self.assertRaises(Exception):
                call()
        self.assertFalse(f.route.poisoned)

    def test_evidence_tensor_getters_do_not_alias_retained_objects(self):
        f = LearningFixture(capacity=7, episode_count=1)
        receipt = f.journal.collect_step()
        original = receipt.proposal_envelope.action_logprobs.clone()
        exposed = receipt.proposal_envelope.action_logprobs
        exposed.fill_(123.)
        self.assert_tensor_equal(receipt.proposal_envelope.action_logprobs, original)
        obs = receipt.decision_bundle.evidence_snapshot.actor_obs
        expected = obs.clone()
        obs.zero_()
        self.assert_tensor_equal(receipt.decision_bundle.evidence_snapshot.actor_obs, expected)
        f.collect_episode()
        self.assert_exact_prefix(f, f.journal.seal_completed_prefix())

    def test_mutated_public_critic_storage_cannot_seal(self):
        f = LearningFixture(capacity=6, episode_count=1)
        f.collect_episode()
        f.critic_buffer.rewards[0].add_(1.)  # Deliberate public tensor alias attack.
        with self.assertRaises(Exception):
            f.journal.seal_completed_prefix()
        self.assertNotEqual(f.journal.state, "SEALED_TRANSFERRED")

    def test_stale_actual_current_rejected_before_transfer(self):
        f = LearningFixture(capacity=6, episode_count=1)
        f.collect_episode()
        f.facade.reset()  # Real extra reset changes P2; never fabricate a private identity.
        with self.assertRaises(Exception):
            f.journal.seal_completed_prefix()

    def test_import_failure_freezes_source_without_second_owner(self):
        f = LearningFixture(capacity=6, episode_count=1)
        f.collect_episode()
        # Failure injection only at the new empty-target construction seam.
        # All canonical validators/authority/facts remain real and unpatched.
        with patch.object(CB.EventOnPolicyCriticBufferEPV2, "create_empty_prefix_buffer_v1",
                          side_effect=RuntimeError("injected exact-target allocation failure")):
            with self.assertRaisesRegex(RuntimeError, "injected exact-target"):
                f.journal.seal_completed_prefix()
        self.assertEqual(f.journal.state, "FAILED_CLOSED")
        self.assertEqual(f.route.prefix_ownership_state, "TRANSFER_FAILED")
        self.assertFalse(f.route.poisoned)
        self.assertEqual(len(f.journal.entries), 4)
        with self.assertRaises(Exception):
            f.route.collect_step()
        with self.assertRaises(Exception):
            f.route.require_reviewed_preflight_owner_v1()


if __name__ == "__main__":
    unittest.main()

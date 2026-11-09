"""Fresh real CPU HARL collection and read-only reviewed admission for CR12 L1."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

import torch

from cr12_learning_fixture import LearningFixture, NoLearningOperations, CB, module


class FreshCpuIntegrationTests(unittest.TestCase):
    def test_real_happo_critic_valuenorm_two_episodes_seal_and_mock_permit(self):
        with NoLearningOperations():
            f = LearningFixture(capacity=32, episode_count=2, fresh_models=True)
            networks = [actor.actor for actor in f.actors] + [f.critic.critic]
            initial = [{key: value.clone() for key, value in network.state_dict().items()} for network in networks]
            value_norm_initial = {key: value.clone() for key, value in f.value_normalizer.state_dict().items()}
            forward_counts = [0, 0, 0]
            def count(index):
                def hook(*args):
                    forward_counts[index] += 1
                return hook
            hooks = [network.register_forward_hook(count(index)) for index, network in enumerate(networks)]
            try:
                f.collect_episode()
                f.collect_episode()
                observed_counts = tuple(forward_counts)
                self.assertGreater(observed_counts[0], 0)
                self.assertGreater(observed_counts[1], 0)
                self.assertEqual(f.host.logical_rebuilds, 2)
                self.assertEqual(sum(receipt.delta_completion for receipt in f.host.reward_receipts), 8)
                seal = f.journal.seal_completed_prefix()
                args = f.reviewed_algo_args(seal.effective_length)
                admission = seal.preflight_reviewed_update(actors=f.actors, critic=f.critic,
                    live_value_normalizer=f.value_normalizer, algo_args=args)
                self.assertEqual(admission.config.resolved_T, seal.effective_length)
                self.assertEqual((admission.config.resolved_E, admission.config.resolved_M, admission.config.resolved_N), (1, 2, 4))
                self.assertEqual(admission.config.actor_epoch_count, 1)
                self.assertEqual(admission.config.critic_epoch_count, 1)
                self.assertEqual(len(admission.terminal_keys), 2)
                self.assertIn("returns_and_advantages", admission.deferred_checks)
                self.assertIn("optimizer_and_valuenorm_execution", admission.deferred_checks)
                self.assertEqual(tuple(forward_counts), observed_counts)
                changed_args = {"train": dict(args["train"]), "algo": dict(args["algo"])}
                changed_args["algo"].update(ppo_epoch=5, critic_epoch=5,
                    actor_num_mini_batch=2, critic_num_mini_batch=2)
                with self.assertRaises(Exception):
                    seal.preflight_reviewed_update(actors=f.actors, critic=f.critic,
                        live_value_normalizer=f.value_normalizer, algo_args=changed_args)
                with self.assertRaises(Exception):
                    seal.acquire_reviewed_execution_permit(actors=f.actors, critic=f.critic,
                        live_value_normalizer=f.value_normalizer, algo_args=args, dry_run=False)
                for override in ({"live_bindings": 1}, {"cameras_off": (False, True)}):
                    with self.subTest(post_seal_resource_change=override):
                        f.boundary_overrides = override
                        with self.assertRaises(Exception):
                            seal.preflight_reviewed_update(actors=f.actors, critic=f.critic,
                                live_value_normalizer=f.value_normalizer, algo_args=args)
                f.boundary_overrides = {}
                self.assertEqual(f.counters().admitted_resets, 1)
                self.assertEqual(f.counters().collector_consumptions, seal.effective_length)
                self.assertEqual(seal.counter_evidence.storage_imports, seal.effective_length)
                preflight = module("assignment_event_training_real_isaac_adapter").preflight_real_isaac_single_transaction_v1
                common = dict(route=seal.target_route, actors=f.actors, critic=f.critic,
                    live_value_normalizer=f.value_normalizer, algo_args=args)
                for reset_count, step_count in ((2, seal.effective_length), (1, seal.effective_length + 1)):
                    with self.subTest(reset_count=reset_count, step_count=step_count), self.assertRaises(Exception):
                        preflight(**common, real_environment_resets=reset_count, real_rollout_steps=step_count)
                permit = seal.acquire_mock_execution_permit(actors=f.actors, critic=f.critic,
                    live_value_normalizer=f.value_normalizer, algo_args=args)
                self.assertTrue(permit.dry_run)
                self.assertEqual(seal.target_route.prefix_ownership_state, "DRY_RUN_PERMITTED")
                with self.assertRaises(Exception):
                    seal.acquire_mock_execution_permit(actors=f.actors, critic=f.critic,
                        live_value_normalizer=f.value_normalizer, algo_args=args)
                with self.assertRaises(Exception):
                    seal.target_route.consume_reviewed_update_permit_v1(permit)
                with self.assertRaises(CB.EventCriticBufferError) as caught:
                    seal.target_route.critic_buffer.compute_returns(torch.zeros((1, 1)), f.value_normalizer)
                self.assertEqual(caught.exception.failure_code, "prefix_ownership")
                with self.assertRaises(Exception):
                    f.route.require_reviewed_preflight_owner_v1()
                self.assertEqual(tuple(forward_counts), observed_counts)
                parameter = next(f.actors[0].actor.parameters())
                saved_parameter = parameter.detach().clone()
                try:
                    # Explicit CPU corruption negative case, never a learning update.
                    with torch.no_grad():
                        parameter.add_(.125)
                    with self.assertRaises(Exception):
                        seal.preflight_reviewed_update(actors=f.actors, critic=f.critic,
                            live_value_normalizer=f.value_normalizer, algo_args=args)
                finally:
                    with torch.no_grad():
                        parameter.copy_(saved_parameter)
                # Change actual canonical authority state after seal. No private
                # identity fabrication: stale preflight must fail before a forward.
                f.facade.reset()
                with self.assertRaises(Exception):
                    seal.preflight_reviewed_update(actors=f.actors, critic=f.critic,
                        live_value_normalizer=f.value_normalizer, algo_args=args)
                self.assertEqual(tuple(forward_counts), observed_counts)
                for network, before in zip(networks, initial):
                    self.assertFalse(network.training)
                    for key, value in network.state_dict().items():
                        self.assertTrue(torch.equal(value, before[key]), key)
                    self.assertTrue(all(parameter.device.type == "cpu" and parameter.grad is None for parameter in network.parameters()))
                for key, value in f.value_normalizer.state_dict().items():
                    self.assertTrue(torch.equal(value, value_norm_initial[key]), key)
                self.assertTrue(all(len(actor.actor_optimizer.state) == 0 for actor in f.actors))
                self.assertEqual(len(f.critic.critic_optimizer.state), 0)
                print(json.dumps({"evidence": "CR12_L1_CPU_SYNTHETIC_FRESH_PREFIX",
                    "seed": 12345, "effective_length": seal.effective_length,
                    "completed_episodes": seal.completed_episodes,
                    "actor_valid_rows": [int(storage.decision_valid_masks[:-1].sum()) for storage in seal.target_route.actor_storages],
                    "source_consumptions": f.route.collector.consumption_count,
                    "target_consumptions": seal.target_route.collector.consumption_count,
                    "target_imported_slots": seal.target_route.collector.imported_slot_count,
                    "admitted_resets_in_seal": seal.counter_evidence.admitted_resets,
                    "logical_rebuilds_in_seal": seal.counter_evidence.logical_rebuilds,
                    "physical_ticks_synthetic": seal.counter_evidence.business_physics_ticks,
                    "collection_forward_counts": observed_counts,
                    "preflight_checks": admission.checks,
                    "backward_optimizer_valuenorm_update_rollover_checkpoint_calls": 0}), flush=True)
            finally:
                for hook in hooks:
                    hook.remove()

    def test_disabled_route_prefix_port_preserves_old_collection_default(self):
        with NoLearningOperations():
            f = LearningFixture(capacity=4, episode_count=1, enable_prefix_transfer=False)
            receipt = f.route.collect_step()  # Existing direct route path, no journal use.
            self.assertEqual(receipt.transition_slot, 0)
            self.assertEqual(f.route.actor_storages[0].next_action_slot, 1)
            self.assertEqual(f.route.committed_prefix_entries, ())
            self.assertEqual(f.backend.validated_rewards, ())
            self.assertEqual(f.route.collector.consumption_count, 1)
            self.assertTrue(torch.equal(receipt.harl_step_result[2], f.latest_reward_receipt.rewards))
            self.assertTrue(torch.equal(f.critic_buffer.rewards[0], f.latest_reward_receipt.rewards[:, 0]))
            self.assertFalse(f.route.poisoned)
            with self.assertRaises(Exception):
                f.route.import_completed_prefix_v1(receipts=(receipt,), event_batches=(), seal_token=object())

    def test_full_capacity_does_not_allow_hidden_extra_physics(self):
        with NoLearningOperations():
            f = LearningFixture(capacity=4, episode_count=1)
            f.collect_episode()
            ticks, rewards = f.host.step_count, len(f.reward_ledger.receipts)
            with self.assertRaises(Exception):
                f.journal.collect_step()
            self.assertEqual(f.host.step_count, ticks)
            self.assertEqual(len(f.reward_ledger.receipts), rewards)
            self.assertEqual(len(f.journal.entries), 4)

    def test_profile_scale_mismatch_is_rejected_before_sampling(self):
        with NoLearningOperations():
            f = LearningFixture(capacity=6, episode_count=1, initialize=False)
            schema = module("assignment_event_profile_schema_contract_v2")
            f.host.scale = schema.build_event_policy_scale_contract_v2(M=2, N=4,
                ordered_agent_names=("cr12_0", "cr12_1"), ordered_task_ids=(0, 1, 2, 3),
                scene_env_spacing=2., sim_dt_seconds=1 / 120, control_decimation=12,
                episode_time_limit_seconds=42.)
            f.scale = f.host.scale
            f.route.reset()
            with self.assertRaises(Exception):
                f.journal.collect_step()
            self.assertEqual(f.host.step_count, 0)
            self.assertEqual(sum(len(actor.calls) for actor in f.actors), 0)

    def test_mid_import_failure_after_target_allocation_freezes_both_routes(self):
        with NoLearningOperations():
            f = LearningFixture(capacity=6, episode_count=1)
            f.collect_episode()
            route_module = module("assignment_event_learned_route")
            original_factory = route_module._compose_dormant_event_learned_policy_route_v2
            allocated = []
            def failing_target_factory(**kwargs):
                # Explicit failure at the new transfer's target validation callback.
                # Original current validator is always run first and is not bypassed.
                validator = kwargs["current_decision_validator"]
                def verify_then_fail(bundle):
                    validator(bundle)
                    raise RuntimeError("injected after-target import validation failure")
                kwargs["current_decision_validator"] = verify_then_fail
                target = original_factory(**kwargs)
                allocated.append(target)
                return target
            with patch.object(route_module, "_compose_dormant_event_learned_policy_route_v2", failing_target_factory):
                with self.assertRaisesRegex(RuntimeError, "injected after-target"):
                    f.journal.seal_completed_prefix()
            self.assertEqual(len(allocated), 1)
            self.assertEqual(f.route.prefix_ownership_state, "TRANSFER_FAILED")
            self.assertEqual(allocated[0].prefix_ownership_state, "TRANSFER_FAILED")
            for route in (f.route, allocated[0]):
                with self.assertRaises(Exception):
                    route.require_reviewed_preflight_owner_v1()
            self.assertEqual(f.host.step_count, 48)
            self.assertEqual(len(f.journal.entries), 4)


if __name__ == "__main__":
    unittest.main()

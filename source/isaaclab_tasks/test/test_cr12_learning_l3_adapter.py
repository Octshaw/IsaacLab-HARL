"""L3 binding CPU contracts: canonical collection, fake physics, no optimizer."""
from __future__ import annotations

import ast
from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import torch

from cr12_learning_fixture import LearningFixture, NoLearningOperations, module

A = module("assignment_cr12_event_training_adapter")
E = module("assignment_event_training_evidence")
ROOT = Path(__file__).resolve().parents[3]


class Cr12LearningL3AdapterTests(unittest.TestCase):
    def setUp(self):
        self.traps = NoLearningOperations()
        self.traps.__enter__()

    def tearDown(self):
        self.traps.close()

    def fixture(self, *, episodes=8):
        fixture = LearningFixture(capacity=2048, episode_count=episodes, fresh_models=True)
        for _ in range(episodes):
            fixture.collect_episode()
        certificate = fixture.journal.seal_completed_prefix()
        return fixture, certificate

    def binding(self, fixture, certificate, **overrides):
        args = dict(certificate=certificate, actors=fixture.actors, critic=fixture.critic,
            live_value_normalizer=fixture.value_normalizer,
            repository_head="1" * 40, dirty_state_classification="CPU synthetic L3 binding contract",
            repo_source_hashes={"canonical-repo-fixture.py": "2" * 64},
            installed_harl_source_hashes=(E.B2RSourceDigestV1("installed-fixture.py", "3" * 64),),
            update_id="cr12-l3-explicit-cpu-mock-0001", order_seed=12345,
            data_admission_validator=lambda cert: {"source": "CPU_SYNTHETIC", "episodes": cert.completed_episodes},
            pre_mutation_observer=lambda payload: None, post_update_validator=lambda evidence: None)
        args.update(overrides)
        return A.Cr12ReviewedUpdateBindingV1(**args)

    def test_exact_k8_cpu_preflight_uses_real_collection_counts_and_preserves_models(self):
        f, cert = self.fixture()
        binding = self.binding(f, cert)
        before = cert.learning_state_digest
        counts = f.counters()
        reviewed = binding.preflight()
        self.assertEqual(reviewed.config.resolved_T, len(cert.entries))
        self.assertEqual(len(reviewed.terminal_keys), 8)
        self.assertEqual(f.counters(), counts)
        self.assertEqual(cert.learning_state_digest, before)
        self.assertEqual(binding.progression_state.completed_update_index, 0)
        self.assertEqual(binding.progression_state.total_update_count, 1)
        self.assertFalse(binding.runtime_guard_snapshot.transaction_complete)
        self.assertEqual(binding.state, "READY")
        self.assertFalse(cert.target_route.critic_buffer._event_returns_computed)
        self.assertEqual(f.route.collector.consumption_count, cert.effective_length)
        self.assertEqual(cert.target_route.collector.consumption_count, 0)
        self.assertEqual(cert.target_route.collector.imported_slot_count, cert.effective_length)

    def test_cpu_mock_permit_exposes_original_kwargs_but_never_calls_update_or_progression(self):
        f, cert = self.fixture()
        binding = self.binding(f, cert)
        observed = []
        permit = binding.acquire_mock_permit_v1(observed.append)
        self.assertTrue(permit.dry_run)
        self.assertIs(permit.route, cert.target_route)
        self.assertEqual(len(observed), 1)
        kwargs = observed[0]
        self.assertIs(kwargs["prefix_update_permit"], permit)
        self.assertIs(kwargs["route"], cert.target_route)
        self.assertEqual(kwargs["real_environment_resets"], f.host.admitted_resets)
        self.assertEqual(kwargs["real_rollout_steps"], f.host.complete_transitions)
        self.assertNotIn("logical_rebuilds", kwargs)
        self.assertTrue(kwargs["proposal_effective_authority_separate"])
        self.assertEqual(kwargs["profile_name"], A.PROFILE_NAME)
        self.assertEqual(kwargs["algo_args"]["train"]["episode_length"], cert.effective_length)
        self.assertEqual(binding.progression_state.completed_update_index, 0)
        self.assertFalse(binding.runtime_guard_snapshot.transaction_complete)
        self.assertEqual(len(binding.execution_counts), 8)
        self.assertTrue(all(value == 0 for value in binding.execution_counts.values()))
        external_counts = binding.execution_counts
        external_counts['reviewed_transaction_calls'] = 99
        self.assertEqual(binding.execution_counts['reviewed_transaction_calls'], 0)
        self.assertEqual(cert.target_route.prefix_ownership_state, "DRY_RUN_PERMITTED")
        self.assertFalse(cert.target_route.critic_buffer._event_returns_computed)
        with self.assertRaises(Exception):
            cert.target_route.consume_reviewed_update_permit_v1(permit)
        with self.assertRaises(Exception):
            cert.target_route.acquire_reviewed_update_permit_v1(seal_token=permit.seal_token, dry_run=False)
        with self.assertRaises(Exception):
            binding.acquire_mock_permit_v1()
        with self.assertRaises(Exception):
            binding.execute_once()

    def test_cpu_certificate_cannot_enter_real_execution_even_before_mock(self):
        f, cert = self.fixture()
        binding = self.binding(f, cert)
        with self.assertRaisesRegex(Exception, "CPU/mock witnesses"):
            binding.execute_once()
        self.assertEqual(binding.state, "READY")
        self.assertEqual(cert.target_route.prefix_ownership_state, "SEALED_READY")
        self.assertEqual(binding.progression_state.completed_update_index, 0)

        self.assertTrue(all(value == 0 for value in binding.execution_counts.values()))

    def test_incomplete_k_rejected_without_returns_or_permit(self):
        f, cert = self.fixture(episodes=2)
        binding = self.binding(f, cert)
        with self.assertRaisesRegex(Exception, "K8/T2048"):
            binding.preflight()
        self.assertEqual(cert.target_route.prefix_ownership_state, "SEALED_READY")
        self.assertFalse(cert.target_route.critic_buffer._event_returns_computed)

    def test_boundary_recheck_rejects_live_resources_stale_identity_and_real_counter_drift(self):
        f, cert = self.fixture()
        for changes in (dict(cameras_off=(True, False)), dict(live_bindings=1),
                        dict(pending_receipts=1), dict(current_publication_identity=object())):
            with self.subTest(changes=tuple(changes)):
                f.boundary_overrides = changes
                with self.assertRaises(Exception):
                    cert.validate_execution_boundary_v1()
        f.boundary_overrides = {}
        for name in ("admitted_resets", "logical_rebuilds", "business_transitions", "business_physics_ticks"):
            with self.subTest(counter=name):
                f.counter_overrides = {name: getattr(f.counters(), name) + 1}
                with self.assertRaises(Exception):
                    cert.validate_execution_boundary_v1()
                f.counter_overrides = {}
        cert.validate_execution_boundary_v1()

    def test_data_validator_failure_does_not_grant_permit_or_advance_progression(self):
        f, cert = self.fixture()
        def rejected(_):
            raise RuntimeError("explicit CPU nondegenerate-data rejection")
        binding = self.binding(f, cert, data_admission_validator=rejected)
        with self.assertRaisesRegex(RuntimeError, "nondegenerate"):
            binding.acquire_mock_permit_v1()
        self.assertEqual(cert.target_route.prefix_ownership_state, "SEALED_READY")
        self.assertEqual(binding.progression_state.completed_update_index, 0)
        self.assertFalse(cert.target_route.critic_buffer._event_returns_computed)

    def test_metadata_and_mandatory_post_update_callback_are_strict(self):
        f, cert = self.fixture()
        cases = (dict(repository_head="not-a-head"), dict(order_seed=True),
                 dict(repo_source_hashes={"fixture": "bad-sha"}),
                 dict(installed_harl_source_hashes=()), dict(post_update_validator=None))
        for changes in cases:
            with self.subTest(changes=tuple(changes)), self.assertRaises(Exception):
                self.binding(f, cert, **changes)

    def test_model_mutation_and_forged_length_are_rejected_before_permit(self):
        f, cert = self.fixture()
        wrong = replace(cert, effective_length=cert.effective_length + 1)
        with self.assertRaises(Exception):
            self.binding(f, wrong).preflight()
        binding = self.binding(f, cert)
        parameter = next(f.actors[0].actor.parameters())
        with torch.no_grad():
            parameter.add_(.125)
        with self.assertRaisesRegex(Exception, "changed"):
            binding.preflight()
        self.assertEqual(cert.target_route.prefix_ownership_state, "SEALED_READY")

    def test_static_original_executor_owns_returns_and_s10_precedes_progression(self):
        tree = ast.parse(Path(A.__file__).read_text(encoding="utf-8"))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Cr12ReviewedUpdateBindingV1")
        execute = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "execute_once")
        calls = sorted((n.lineno, getattr(n.func, "id", getattr(n.func, "attr", "")))
                       for n in ast.walk(execute) if isinstance(n, ast.Call))
        names = [name for _, name in calls]
        expected = ("execute_real_isaac_single_transaction_v1", "_validate_completed_transaction",
                    "post_update_validator", "record_completed_update", "mark_update_complete")
        self.assertEqual([names.index(name) for name in expected], sorted(names.index(name) for name in expected))
        for operation, call_name in (
            ('real_permit_acquire', 'acquire_reviewed_execution_permit'),
            ('reviewed_transaction', 'execute_real_isaac_single_transaction_v1'),
            ('progression_record_completed_update', 'record_completed_update'),
            ('guard_mark_update_complete', 'mark_update_complete')):
            increments = {node.target.slice.value: node.lineno for node in ast.walk(execute)
                if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Subscript)
                and isinstance(node.target.value, ast.Attribute)
                and node.target.value.attr == '_execution_counts'
                and isinstance(node.target.slice, ast.Constant)}
            line = next(line for line, name in calls if name == call_name)
            self.assertLess(increments[operation+'_calls'], line)
            self.assertGreater(increments[operation+'_returns'], line)
        all_calls = {getattr(n.func, "id", getattr(n.func, "attr", "")) for n in ast.walk(tree)
                     if isinstance(n, ast.Call) and not (
                         isinstance(n.func, ast.Attribute) and n.func.attr == "after_update"
                         and isinstance(n.func.value, ast.Name) and n.func.value.id == "OptimizationProgressionState")}
        self.assertFalse(all_calls & {"compute_returns", "compute_event_returns", "finish_rollout", "after_update",
                                     "execute_full_learner_transaction_v1", "linear_lr_for_next_update",
                                     "save_optimization_checkpoint", "load_optimization_checkpoint"})


class CpuOriginalPlanBoundaryTests(unittest.TestCase):
    """Original legacy route, synthetic CPU only; stop before any backward.

    This exercises the original returns/immutable plan producers without a CR12
    real permit. No synthetic seal is relabeled and no dry permit is promoted.
    """
    def test_original_returns_and_immutable_plan_reach_s4_then_stop_before_mutation(self):
        from harl.common.valuenorm import ValueNorm
        real = module("assignment_event_training_real_isaac_adapter")
        seals = module("assignment_cr12_rollout_seal")
        checkpoint = module("assignment_optimization_checkpoint")
        buffer_type = module("assignment_event_critic_buffer").EventOnPolicyCriticBufferEPV2
        fixture = LearningFixture(capacity=12, episode_count=8, fresh_models=True,
                                  enable_prefix_transfer=False)
        for _ in range(12):
            fixture.route.collect_step()
        progression = checkpoint.OptimizationProgressionTracker(
            checkpoint.OptimizationProgressionState.after_update(0, 1))
        before = seals._learning_state_digest(fixture.route)
        capture, forbidden = {}, {}
        calls = dict(returns=0)

        class StopBeforeMutation(RuntimeError):
            pass

        def trap(name):
            forbidden[name] = 0
            def fail(*args, **kwargs):
                forbidden[name] += 1
                raise AssertionError("CPU original-plan probe forbids " + name)
            return fail

        def plan_observer(name, producer):
            def observed(**kwargs):
                result = producer(**kwargs)
                self.assertNotIn(name, capture)
                capture[name] = result
                return result
            return observed

        original_returns = buffer_type.compute_event_returns
        def observed_returns(buffer, *args, **kwargs):
            calls['returns'] += 1
            return original_returns(buffer, *args, **kwargs)

        def stop(payload):
            from _cr12_event_learning_update_backend import _plain
            json.dumps(_plain(payload), allow_nan=False)
            capture['payload'] = payload
            self.assertEqual(payload['event_return_compute_count'], 1)
            self.assertEqual(len(payload['current_s0_s4_state_history']), 5)
            self.assertTrue(payload['current_stage_before_first_actor_mutation'].startswith('S5'))
            self.assertTrue(payload['durable_before_first_actor_optimizer_step'])
            self.assertEqual(payload['actor_optimizer_steps_before_emit'], 0)
            self.assertEqual(payload['critic_optimizer_steps_before_emit'], 0)
            self.assertEqual(payload['live_valuenorm_updates_before_emit'], 0)
            actor_plan, critic_plan = capture['actor'], capture['critic']
            self.assertEqual(actor_plan.actor_permutation, payload['actor_order'])
            self.assertEqual(actor_plan.plan_digest, payload['actor_plan_digest'])
            self.assertEqual(critic_plan.plan_digest, payload['critic_plan_digest'])
            self.assertEqual(actor_plan.expected_optimizer_step_count_by_actor,
                             payload['expected_actor_optimizer_step'])
            self.assertTrue(all(n > 0 for _, n in actor_plan.expected_backward_count_by_actor))
            self.assertGreater(critic_plan.expected_backward_count, 0)
            self.assertEqual(critic_plan.expected_valuenorm_update_count, payload['expected_live_valuenorm_update'])
            for actor_id in range(2):
                for epoch in range(actor_plan.actor_epoch_count):
                    batches = [b for b in actor_plan.minibatches if b.actor_id == actor_id and b.epoch == epoch]
                    rows = tuple(row for b in batches for row in b.canonical_partition_indices)
                    self.assertEqual(sorted(rows), list(range(12)))
                    loss = tuple(row for b in batches for row in b.active_and_dvm_loss_indices)
                    storage = fixture.route.actor_storages[actor_id]
                    actual = (storage.decision_valid_masks[:-1] & storage.active_masks[:-1].bool()).reshape(-1)
                    self.assertEqual(sorted(loss), actual.nonzero().flatten().tolist())
                    self.assertEqual(len(loss), len(set(loss)))
            for partitions in critic_plan.partitions_by_epoch:
                self.assertEqual(sorted(row for partition in partitions for row in partition), list(range(12)))
            owners = []
            for owner, module_name, optimizer_name in (
                *((actor, 'actor', 'actor_optimizer') for actor in fixture.actors),
                (fixture.critic, 'critic', 'critic_optimizer')):
                parameters = tuple(getattr(owner, module_name).parameters())
                optimizer = getattr(owner, optimizer_name)
                optim_parameters = tuple(p for group in optimizer.param_groups for p in group['params'])
                self.assertEqual({id(p) for p in parameters}, {id(p) for p in optim_parameters})
                self.assertEqual(len(parameters), len(optim_parameters))
                self.assertTrue(all(p.grad is None for p in parameters))
                owners.extend(map(id, parameters))
            self.assertEqual(len(owners), len(set(owners)))
            self.assertEqual(seals._learning_state_digest(fixture.route), before)
            raise StopBeforeMutation('CPU_SYNTHETIC_ORIGINAL_PLAN_ONLY')

        with ExitStack() as stack:
            for owner, name in ((torch.Tensor, 'backward'), (torch.autograd, 'backward'),
                                (torch.optim.Adam, 'step'), (ValueNorm, 'update'),
                                (buffer_type, 'after_update'), (torch, 'save'), (torch, 'load')):
                stack.enter_context(patch.object(owner, name, trap(getattr(owner, '__name__', str(owner))+'.'+name)))
            stack.enter_context(patch.object(buffer_type, 'compute_event_returns', observed_returns))
            stack.enter_context(patch.object(real, 'build_actor_update_plan_v1',
                plan_observer('actor', real.build_actor_update_plan_v1)))
            stack.enter_context(patch.object(real, 'build_critic_update_plan_v1',
                plan_observer('critic', real.build_critic_update_plan_v1)))
            with self.assertRaisesRegex(StopBeforeMutation, 'CPU_SYNTHETIC_ORIGINAL_PLAN_ONLY'):
                real.execute_real_isaac_single_transaction_v1(
                    repository_head='1'*40, dirty_state_classification='CPU synthetic plan probe; no optimizer',
                    repo_source_hashes=(E.B2RSourceDigestV1('canonical-fixture.py', '2'*64),),
                    installed_harl_source_hashes=(E.B2RSourceDigestV1('installed-fixture.py', '3'*64),),
                    route=fixture.route, actors=fixture.actors, critic=fixture.critic,
                    live_value_normalizer=fixture.value_normalizer, algo_args=fixture.reviewed_algo_args(12),
                    environment_identity='CPU_SYNTHETIC_LEGACY_PLAN_ONLY', profile_name='cpu_plan_probe',
                    real_environment_resets=fixture.host.admitted_resets,
                    real_rollout_steps=fixture.host.complete_transitions,
                    precedence_resolution_evidence_digest='4'*64, terminal_correlation_evidence_digest='5'*64,
                    timeout_critic_evidence_digest='6'*64, effective_assignment_evidence_digest='7'*64,
                    proposal_effective_authority_separate=True, update_id='cpu-original-plan-no-update',
                    order_seed=12345, pre_mutation_observer=stop)
        self.assertEqual(calls['returns'], 1)
        self.assertTrue(all(value == 0 for value in forbidden.values()))
        self.assertTrue(fixture.route.critic_buffer._event_returns_computed)
        self.assertEqual(seals._learning_state_digest(fixture.route), before)
        self.assertEqual(progression.state.completed_update_index, 0)
        self.assertIn('payload', capture)
        from _cr12_event_learning_update_backend import _plain
        self.__class__.last_evidence = dict(
            classification='CPU_SYNTHETIC_ORIGINAL_RETURNS_IMMUTABLE_PLAN_STOP_BEFORE_MUTATION',
            real_execution_permit=False, formal_seed_sampled=False, device='cpu', seed=12345,
            canonical_physical_rows=12, real_adapter_returns_calls=calls['returns'],
            actor_order=list(capture['actor'].actor_permutation),
            actor_expected_backward=list(capture['actor'].expected_backward_count_by_actor),
            actor_expected_step=list(capture['actor'].expected_optimizer_step_count_by_actor),
            critic_expected_backward=capture['critic'].expected_backward_count,
            critic_expected_step=capture['critic'].expected_optimizer_step_count,
            expected_valuenorm_update=capture['critic'].expected_valuenorm_update_count,
            complete_nonduplicated_partition_coverage=True,
            optimizer_parameter_ownership=True, pre_mutation_payload_strict_json=True,
            observed_s0_s4=list(capture['payload']['current_s0_s4_state_history']),
            immutable_plan_payload=_plain(capture['payload']),
            forbidden_operation_calls=forbidden, progression_completed_updates=0,
            weights_optimizer_and_valuenorm_unchanged=True, optimizer_transaction_completed=False)


if __name__ == "__main__":
    unittest.main()

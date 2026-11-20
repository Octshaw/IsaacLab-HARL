"""R3-B genuine CPU Reviewed optimizer tests; controlled canonical D12 fixtures."""
from contextlib import ExitStack
import importlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_assignment_bounded_policy_history as r3a

r2, r1, f = r3a.r2, r3a.r1, r3a.f
returns = importlib.import_module(f.PACKAGE + ".assignment_bounded_policy_returns")
update = importlib.import_module(f.PACKAGE + ".assignment_bounded_policy_update")
from harl.common.valuenorm import ValueNorm

HEAD = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


class SmallStream(r3a.CpuStream):
    def capture(self):
        decision = super().capture()
        source = decision.observation
        obs = r1.project(source.source_snapshot, (4, 8), source.actual)
        return r2.actions.lift_bounded_policy_decision(observation=obs, decision=decision.actual_decision)


def models_for(stream, *, active_task_actor=None, task=2):
    args = r2.profiles.Cr12LearningProfileV1().model_args()
    models = r2.models_api.build_bounded_policy_models(observation=stream.current.observation,
        model_args=args, device=torch.device("cpu"))
    # Choose a reproducible distribution BEFORE collection. Sampling and all
    # behavior logprobs still use the real installed HAPPO categorical policy.
    with torch.no_grad():
        for i, actor in enumerate(models.actors):
            bias = list(actor.actor.parameters())[-1]
            assert bias.shape == (9,)
            bias.zero_()
            bias[task if i == active_task_actor else 8] = 1.5
    return models


def learning(stream, K, *, active_task_actor=None, task=2):
    models = models_for(stream, active_task_actor=active_task_actor, task=task)
    vn = ValueNorm(1)
    vn.update(torch.tensor([[2.], [6.]]))  # Known nonidentity pre-rollout scale.
    h = r3a.collector(stream.current, K, stream.name)
    return returns.BoundedLearningRollout(history=h, models=models, value_normalizer=vn)


def record(owner, stream, *, reward, next_stream=None, **step_args):
    effective = stream.step(owner.models, real_sample=True, **step_args)
    evidence = r3a.history.capture_bounded_reward_evidence(effective=effective,
        fixture_reward=torch.tensor([[reward]]), fixture_id="R3B-controlled-CPU-reward")
    return owner.append(effective=effective, reward=evidence,
        next_decision=(next_stream or stream).current,
        next_source_namespace=None if next_stream is None else next_stream.name)


def prepare(owner, name):
    profile = r2.profiles.Cr12LearningProfileV1()
    return update.BoundedReviewedUpdate(rollout=owner, algo_args={"train":profile.train_args(),"algo":profile.algo_args()},
        repository_head=HEAD, update_id=name, order_seed=0)


def parameters(module):
    return torch.cat([p.detach().flatten() for p in module.parameters()]).clone()


def steps(optimizer):
    return tuple(float(s["step"]) for s in optimizer.state.values() if "step" in s)


class BoundedUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        torch.manual_seed(472)
        cls.guard = ExitStack()
        cls.addClassCleanup(cls.guard.close)
        cls.io_traps = [cls.guard.enter_context(patch.object(torch, name,
            side_effect=AssertionError("checkpoint IO forbidden"))) for name in ("save", "load")]
        a = SmallStream(2, 4, "A", mixed=True)
        owner = learning(a, 4, active_task_actor=2)
        record(owner, a, reward=.2, complete=True)
        b = SmallStream(3, 5, "B")
        b.problem["feasible_mask"][:, 1] = False  # Actual zero-DVM Actor, distinct from slot3 padding.
        b.problem["viewpoint_pos"] += 24.
        b.current = b.capture()
        record(owner, a, reward=.5, timeout=True, next_stream=b)
        record(owner, b, reward=-.1)
        record(owner, b, reward=.8)
        cls.owner, cls.a, cls.b = owner, a, b
        cls.reward = owner.history.critic_buffer.rewards.clone()
        cls.value_preds = owner.history.critic_buffer.value_preds.clone()
        cls.vn_before = {k: v.clone() for k,v in returns.canonical_live_valuenorm_state_v1(owner.value_normalizer).items()}
        cls.reset_trap_value, _ = owner._values(a.current.observation.semantic_share_obs)
        cls.result = owner.freeze_returns()
        cls.timeout_values = owner.history.critic_buffer.timeout_bootstrap_value_preds.clone()
        cls.ready = owner.history.critic_buffer.timeout_bootstrap_value_ready.clone()
        cls.old_vn = ValueNorm(1)
        for name, value in cls.vn_before.items():
            getattr(cls.old_vn, name).copy_(value)
        cls.binding = prepare(owner, "r3b-mixed")
        cls.actor_before = [parameters(a.actor) for a in owner.models.actors]
        cls.critic_before = parameters(owner.models.critic.critic)
        cls.factor_trace = []
        cls.actor_evaluations = []
        original_factor = update.R3.compute_full_index_factor_transition_v1
        def observe_factor(**kwargs):
            result = original_factor(**kwargs)
            cls.factor_trace.append((kwargs, result.factor_after))
            return result
        # Any attempted evaluation of either unsampled Actor is an immediate test failure.
        with ExitStack() as checks:
            checks.enter_context(patch.object(update.R3, "compute_full_index_factor_transition_v1", side_effect=observe_factor))
            for i in (0,2):
                original_evaluate = owner.models.actors[i].evaluate_actions
                def observe_evaluate(*args, _i=i, _original=original_evaluate, **kwargs):
                    cls.actor_evaluations.append((_i,args[0].clone(),args[2].clone(),args[4].clone()))
                    return _original(*args,**kwargs)
                checks.enter_context(patch.object(owner.models.actors[i],"evaluate_actions",side_effect=observe_evaluate))
            for i in (1, 3):
                checks.enter_context(patch.object(owner.models.actors[i], "evaluate_actions",
                    side_effect=AssertionError("zero-DVM actor forward")))
                checks.enter_context(patch.object(owner.models.actors[i].actor_optimizer, "step",
                    side_effect=AssertionError("zero-DVM actor step")))
            cls.transaction = cls.binding.execute_once()
        cls.summary = dict(actor_steps=owner.counter.actor_step_by_actor,
            actor_backward=owner.counter.actor_backward_by_actor,
            critic_steps=owner.counter.critic_step_executed, critic_backward=owner.counter.critic_backward_executed,
            valuenorm_updates=owner.counter.live_valuenorm_executed,
            actor_order=cls.binding.order.actor_order,
            final_factor=cls.factor_trace[-1][1].flatten().tolist(),
            actor_samples=[int(s.sample_present.sum()) for s in owner.history.actor_storages],
            timeout_normalized=float(cls.timeout_values[1,0,0]),
            timeout_raw=float(cls.result.bootstrap_values[1,0,0]),
            returns=cls.result.returns.flatten().tolist(),
            advantages=cls.result.advantages.flatten().tolist(),
            actor_parameter_max_delta=[float((parameters(a.actor)-old).abs().max())
                                       for a,old in zip(owner.models.actors,cls.actor_before)],
            critic_parameter_max_delta=float((parameters(owner.models.critic.critic)-cls.critic_before).abs().max()),
            progression=cls.binding.progression_after.to_mapping())
        print("R3B_REAL_CPU_TRANSACTION=" + json.dumps(cls.summary, sort_keys=True))

    def test_t01_t12_shapes_and_mixed_identity(self):
        h, p = self.owner.history, self.binding
        self.assertEqual(self.result.returns.shape, (4,1,1))
        self.assertEqual(self.result.advantages.shape, (4,1,1))
        self.assertEqual(p.critic_inputs.shared_obs.shape, (4,377))
        self.assertEqual(p.critic_inputs.returns_storage.shape, (5,1,1))
        self.assertEqual([(len(r.instance.robots),len(r.instance.tasks)) for r in h.records], [(2,4),(2,4),(3,5),(3,5)])
        self.assertEqual(p.authority.base_authority.resolved_config.resolved_M, 4)
        self.assertEqual(dict(p.authority.base_authority.resolved_config.ppo_happo_settings)["dimension_domain"], "policy_capacity")
        self.assertTrue(p.actor_reconciliation.exact_match)

    def test_t02_t04_t05_timeout_boundary_and_valuenorm_oracle(self):
        owner, result = self.owner, self.result
        terminal_input = owner.timeout_evidence[0][2]
        self.assertEqual(terminal_input.shape, (1,377))
        # Old episode terminal vs reset/current instance are visibly different.
        self.assertFalse(torch.equal(terminal_input, owner.history.records[1].next_decision.observation.semantic_share_obs))
        self.assertFalse(torch.allclose(self.timeout_values[1], self.reset_trap_value, atol=1e-6, rtol=1e-6))
        expected_timeout = self.old_vn.denormalize(self.timeout_values[1])
        self.assertTrue(torch.equal(result.bootstrap_values[1], expected_timeout))
        self.assertTrue(bool(self.ready.all()))
        self.assertEqual(result.trace_continue_masks.flatten().tolist(), [1.,0.,1.,1.])
        # Independent short-segment numerical oracle, with nonidentity ValueNorm.
        raw_value = self.old_vn.denormalize(self.value_preds[:-1])
        final = self.old_vn.denormalize(owner.next_value)
        expected_return = torch.zeros_like(result.returns)
        expected_return[3] = self.reward[3] + .999 * final
        expected_return[2] = self.reward[2] + .999 * expected_return[3]
        expected_return[1] = self.reward[1] + .999 * expected_timeout
        expected_return[0] = self.reward[0] + .999 * expected_return[1]
        torch.testing.assert_close(result.returns, expected_return, atol=1e-6, rtol=1e-6)
        torch.testing.assert_close(result.advantages, expected_return-raw_value)
        self.assertEqual(int(owner.history.records[-1].terminal_correlation.termination_reason[0,0]), 0)
        self.assertEqual(self.b.steps, 2)

    def test_t06_t07_t08_real_sample_raw_mask_and_nan_safety(self):
        h, p = self.owner.history, self.binding
        self.assertEqual([int(s.sample_present.sum()) for s in h.actor_storages], [3,0,1,0])
        for i, inputs in p.actor_inputs.items():
            self.assertTrue(bool(torch.isfinite(inputs.behavior_old_logprobs).all()))
            self.assertTrue(bool(torch.isfinite(inputs.advantages).all()))
            for t,r in enumerate(h.records):
                sample = r.effective.resolver_result.receipt.sample
                if bool(inputs.decision_valid_mask[t]):
                    self.assertEqual(int(inputs.actions[t]), int(sample.policy_raw_capacity[0,i,0]))
                    self.assertTrue(torch.equal(inputs.available_actions[t], sample.historical_capacity_mask[0,i].float()))
                else:
                    self.assertTrue(torch.isnan(sample.behavior_logprob[0,i,0]))
        self.assertEqual(int(p.actor_inputs[0].actions[1]), 8)
        self.assertEqual(int(h.records[1].effective.resolver_result.receipt.resolver_raw_actual[0,0]), 4)
        self.assertEqual(int(p.actor_inputs[2].actions[2]), 2)
        for i, obs, actions, mask in self.actor_evaluations:
            inputs=p.actor_inputs[i]
            valid=inputs.decision_valid_mask[:,0]
            self.assertTrue(torch.equal(obs,inputs.obs[valid]))
            self.assertTrue(torch.equal(actions,inputs.actions[valid]))
            self.assertTrue(torch.equal(mask,inputs.available_actions[valid]))

    def test_t09_t10_factor_and_real_mutations(self):
        owner, txn = self.owner, self.transaction
        self.assertEqual(owner.counter.actor_step_by_actor, [1,0,1,0])
        self.assertEqual(owner.counter.actor_backward_by_actor, [1,0,1,0])
        for i,actor in enumerate(owner.models.actors):
            self.assertEqual(torch.equal(self.actor_before[i], parameters(actor.actor)), i in (1,3))
            self.assertEqual(set(steps(actor.actor_optimizer)), set() if i in (1,3) else {1.})
        self.assertEqual(self.binding.order.actor_order, (0,1,3,2))
        segments = txn.actor_sequence_receipt.actor_segments
        for previous, current in zip(segments,segments[1:]):
            self.assertEqual(previous.factor_transition.factor_after_digest, current.factor_before_digest)
        for segment in segments:
            if segment.skipped:
                self.assertTrue(segment.prior_accumulation_preserved)
                self.assertTrue(segment.prior_accumulation_witness_indices)
            self.assertTrue(segment.factor_transition.off_dvm_exact_one)
        factor = torch.ones(4,1,1)
        for kwargs, after in self.factor_trace:
            self.assertTrue(torch.equal(kwargs["factor_before"],factor))
            ratio = torch.ones_like(factor)
            valid = kwargs["decision_valid_mask"]
            if not kwargs.get("skipped_actor",False):
                inputs=self.binding.actor_inputs[kwargs["actor_id"]]
                torch.testing.assert_close(kwargs["factor_pre_logprob"][valid],
                    inputs.behavior_old_logprobs.reshape(4,1,1)[valid],atol=1e-6,rtol=1e-6)
                ratio[valid] = (kwargs["factor_post_logprob"][valid]-kwargs["factor_pre_logprob"][valid]).exp()
            self.assertTrue(torch.equal(after,factor*ratio))
            self.assertTrue(torch.equal(after[~valid],factor[~valid]))
            self.assertTrue(bool(torch.isfinite(after).all()))
            factor = after
        self.assertFalse(torch.equal(factor,torch.ones_like(factor)))

    def test_t13_t14_critic_progression_and_no_duplicate(self):
        owner = self.owner
        self.assertFalse(torch.equal(self.critic_before, parameters(owner.models.critic.critic)))
        self.assertEqual(set(steps(owner.models.critic.critic_optimizer)), {1.})
        self.assertEqual(owner.counter.live_valuenorm_executed, 1)
        self.assertTrue(any(not torch.equal(value, getattr(owner.value_normalizer,name))
                            for name,value in self.vn_before.items()))
        self.assertEqual(self.binding.progression_before.completed_update_index, 0)
        self.assertEqual(self.binding.progression_after.completed_update_index, 1)
        before = update.R5._component_state_digest(owner.models.actors,owner.models.critic,owner.value_normalizer)
        with self.assertRaisesRegex(Exception, "fresh S0"):
            self.binding.execute_once()
        self.assertEqual(before,update.R5._component_state_digest(owner.models.actors,owner.models.critic,owner.value_normalizer))
        self.assertEqual(owner.counter.successful_transactions,1)
        self.assertTrue(self.transaction.transaction_success)

    def test_t11_all_zero_dvm_still_updates_critic(self):
        stream = SmallStream(2,4,"zero",mixed=True)
        owner = learning(stream,2)
        record(owner,stream,reward=.1)
        record(owner,stream,reward=.7)
        owner.freeze_returns()
        binding = prepare(owner,"r3b-zero")
        with ExitStack() as traps:
            for actor in owner.models.actors:
                traps.enter_context(patch.object(actor,"evaluate_actions",side_effect=AssertionError("empty actor forward")))
            txn=binding.execute_once()
        self.assertEqual(owner.counter.actor_step_by_actor,[0,0,0,0])
        self.assertEqual(owner.counter.actor_backward_by_actor,[0,0,0,0])
        self.assertEqual(owner.counter.critic_step_executed,1)
        self.assertEqual(owner.counter.live_valuenorm_executed,1)
        self.assertTrue(txn.critic_parameter_mutated)

    def test_t03_true_terminals_cut_bootstrap_and_trace(self):
        for failure in (False,True):
            stream=SmallStream(2 if failure else 1,4 if failure else 1,"terminal"+str(failure),failure=failure)
            owner=learning(stream,1,active_task_actor=None if failure else 0,task=0)
            record(owner,stream,reward=1.,complete=not failure)
            result=owner.freeze_returns()
            self.assertEqual(result.returns.item(),1.)
            self.assertEqual(result.bootstrap_values.item(),0.)
            self.assertEqual(result.trace_continue_masks.item(),0.)
            self.assertEqual(owner.timeout_evidence,())

    def test_guard_and_frozen_training_identity(self):
        stream=SmallStream(2,4,"guard")
        owner=learning(stream,1)
        record(owner,stream,reward=.25,timeout=True)
        owner.value_normalizer.update(torch.tensor([[20.]]))
        with self.assertRaisesRegex(Exception,"ValueNorm changed"):
            owner.freeze_returns()
        self.assertFalse(bool(owner.history.critic_buffer.timeout_bootstrap_value_ready.all()))
        stream=SmallStream(2,4,"tamper")
        owner=learning(stream,1)
        record(owner,stream,reward=.25)
        owner.freeze_returns()
        binding=prepare(owner,"r3b-tamper")
        binding.actor_inputs[0].actions[0]=0
        with self.assertRaisesRegex(Exception,"training inputs changed"):
            binding.execute_once()
        self.assertEqual(owner.counter.actor_step_executed,0)

    def test_partial_mutation_poison_and_no_progression(self):
        stream=SmallStream(2,4,"partial")
        owner=learning(stream,1)
        record(owner,stream,reward=.3)
        owner.freeze_returns()
        binding=prepare(owner,"r3b-partial")
        optimizer=owner.models.actors[0].actor_optimizer
        original_step=optimizer.step
        def fail_after_real_step(*args,**kwargs):
            original_step(*args,**kwargs)
            raise RuntimeError("controlled backend failure after real Adam mutation")
        before=parameters(owner.models.actors[0].actor)
        with patch.object(optimizer,"step",side_effect=fail_after_real_step):
            with self.assertRaisesRegex(RuntimeError,"controlled backend failure"):
                binding.execute_once()
        self.assertFalse(torch.equal(before,parameters(owner.models.actors[0].actor)))
        self.assertTrue(owner.route_state.route_poisoned)
        self.assertTrue(owner.route_state.last_failure.partial_update)
        self.assertEqual(binding.progression.state.completed_update_index,0)
        self.assertEqual(owner.counter.critic_rollovers,0)
        self.assertEqual(owner.counter.terminal_ledger_resets,0)
        with self.assertRaisesRegex(Exception,"fresh S0"):
            binding.execute_once()

    def test_namespaced_terminal_keys_do_not_collapse(self):
        a=SmallStream(2,4,"keys-A")
        b=SmallStream(3,5,"keys-B")
        owner=learning(a,2)
        record(owner,a,reward=.1,timeout=True,next_stream=b)
        record(owner,b,reward=.2,timeout=True)
        owner.freeze_returns()
        binding=prepare(owner,"r3b-keys")
        pairs=binding.terminal_key_mapping
        self.assertEqual(pairs[0][0][1:],pairs[1][0][1:])
        self.assertNotEqual(pairs[0][0][0],pairs[1][0][0])
        self.assertNotEqual(pairs[0][1],pairs[1][1])
        self.assertEqual(len(binding.resources.consumed_terminal_keys),2)
        self.assertEqual(owner.event_result.trace_continue_masks.flatten().tolist(),[0.,0.])


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""R2 CPU construction/inference/codec tests. No optimization or checkpoint IO."""
from contextlib import ExitStack
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_assignment_bounded_policy_representation as r1

f, rep = r1.fixture, r1.policy
models_api = importlib.import_module(f.PACKAGE + ".assignment_bounded_policy_models")
actions = importlib.import_module(f.PACKAGE + ".assignment_bounded_policy_actions")
i2 = importlib.import_module(f.PACKAGE + ".assignment_event_policy_decision")
profiles = importlib.import_module(f.PACKAGE + ".assignment_cr12_learning_profile")
proposal = importlib.import_module(f.PACKAGE + ".assignment_event_proposal_adapter")


def context(M=3, N=4, capacity=(4, 8), *, mixed=False, taskset="views-A", snapshot_data=None):
    if snapshot_data is None:
        tensors = f._state_tensors(M=M, N=N)
        if mixed:
            tensors[1][0, 1] = int(f.RobotState.WAITING_FOR_TASK)
        snapshot_data = f._snapshot(M=M, N=N, tensors=tensors)
    snapshot = snapshot_data[0]
    observation = r1.project(snapshot, capacity, r1.identity(snapshot, taskset=taskset))
    decision = i2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=snapshot)
    lifted = actions.lift_bounded_policy_decision(observation=observation, decision=decision)
    return lifted, snapshot_data


def sample(models, decision, deterministic=True):
    E, Mc = decision.robot_valid.shape
    return actions.sample_bounded_policy_actions(
        models=models, decision=decision, rnn_states=torch.zeros(E, Mc, *models.rnn_shape),
        masks=torch.ones(E, Mc, 1), deterministic=deterministic)


def controlled_sample(models, decision, raw):
    """Codec oracle fixture only; genuine HARL inference is separately exercised."""
    def choose(obs, rnn, masks, available_actions, deterministic):
        return (torch.full((len(obs), 1), raw, dtype=torch.int64),
                torch.zeros(len(obs), 1), rnn.clone())
    with ExitStack() as stack:
        for actor in models.actors:
            stack.enter_context(patch.object(actor, "get_actions", side_effect=choose))
        return sample(models, decision)


class BoundedActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from harl.common.valuenorm import ValueNorm
        cls.guard = ExitStack()
        cls.addClassCleanup(cls.guard.close)
        cls.traps = []
        for owner, name in ((torch.optim.Adam, "step"), (torch.Tensor, "backward"),
                            (torch, "save"), (torch, "load"), (ValueNorm, "update")):
            cls.traps.append(cls.guard.enter_context(patch.object(
                owner, name, side_effect=AssertionError("forbidden R2 operation: " + name))))
        cls.old_threads = torch.get_num_threads()
        cls.addClassCleanup(torch.set_num_threads, cls.old_threads)
        torch.set_num_threads(2)
        torch.manual_seed(12345)
        # Shared profile inherits this exact method; its constructor needs a native
        # scene contract, which is outside this pure model-construction boundary.
        cls.args = profiles.Cr12LearningProfileV1().model_args()
        assert profiles.Cr12SharedLearningProfileV1.model_args is profiles.Cr12LearningProfileV1.model_args
        cls.small_decision, cls.small_source = context(mixed=True)
        cls.large_decision, cls.large_source = context(M=3, N=50, capacity=(10, 300))
        cls.small = models_api.build_bounded_policy_models(
            observation=cls.small_decision.observation, model_args=cls.args, device=torch.device("cpu"))
        cls.large = models_api.build_bounded_policy_models(
            observation=cls.large_decision.observation, model_args=cls.args, device=torch.device("cpu"))

    @classmethod
    def tearDownClass(cls):
        try:
            assert all(trap.call_count == 0 for trap in cls.traps)
            print("R2 forbidden-operation calls: 0; optimizer states remain empty:",
                  all(not a.actor_optimizer.state for m in (cls.small, cls.large) for a in m.actors)
                  and all(not m.critic.critic_optimizer.state for m in (cls.small, cls.large)))
        finally:
            cls.guard.close()
            torch.set_num_threads(cls.old_threads)

    def equal(self, a, b):
        self.assertTrue(torch.equal(a, b))

    def test_t01_spaces_actual_model_count_and_value_forward(self):
        for model in (self.small, self.large):
            self.assertEqual(model.actor_space.shape, (model.capacity.actor_dimension,))
            self.assertEqual(model.critic_space.shape, (model.capacity.critic_dimension,))
            self.assertEqual(model.action_space.n, model.capacity.N_max + 1)
            self.assertEqual(model.actors[0].args, self.args)
        self.assertEqual((self.large.actor_space.shape, self.large.critic_space.shape,
                          self.large.action_space.n), ((19751,), (19741,), 301))
        counts = [sum(p.numel() for p in actor.actor.parameters()) for actor in self.large.actors]
        critic_count = sum(p.numel() for p in self.large.critic.critic.parameters())
        self.assertEqual(sum(counts) + critic_count, 57562377)
        print("10/300 actual parameter counts:", counts, "critic:", critic_count,
              "total:", sum(counts) + critic_count)
        for model, decision in ((self.small, self.small_decision), (self.large, self.large_decision)):
            values, _ = models_api.bounded_policy_values(
                models=model, observation=decision.observation,
                rnn_states=torch.zeros(2, *model.rnn_shape), masks=torch.ones(2, 1))
            self.assertEqual(values.shape, (2, 1))
            self.assertTrue(torch.isfinite(values).all())

    def test_t02_independent_actor_parameters_optimizers_and_order(self):
        model = self.large
        self.assertEqual(len(model.actors), 10)
        self.assertEqual(len({id(a) for a in model.actors}), 10)
        self.assertEqual(len({id(a.actor_optimizer) for a in model.actors}), 10)
        seen = set()
        for slot, actor in enumerate(model.actors):
            addresses = {p.data_ptr() for p in actor.actor.parameters()}
            self.assertFalse(addresses & seen)
            seen |= addresses
            self.assertIs(model.actors[slot], actor)
            self.assertFalse(actor.actor_optimizer.state)
            self.assertFalse(actor.args["share_param"])
        self.assertFalse({p.data_ptr() for p in model.critic.critic.parameters()} & seen)

    def check_mask(self, decision, N, M):
        lifted = decision.policy_action_mask
        original = decision.actual_decision.available_actions_bool
        self.equal(lifted[:, :M, :N], original[..., :N])
        self.equal(lifted[:, :M, -1], original[..., N])
        self.assertFalse(lifted[:, :, N:-1].any())
        self.assertFalse(lifted[:, M:].any())
        self.equal(decision.decision_valid_mask[:, :M], decision.actual_decision.decision_valid_mask)

    def test_t03_m3_n50_mask_and_real_actor_forward(self):
        decision = self.large_decision
        self.check_mask(decision, 50, 3)
        output = sample(self.large, decision)
        present = decision.proposal_present
        selected = output.policy_raw_capacity[present]
        self.assertTrue(((selected < 50) | (selected == 300)).all())
        self.assertTrue(torch.isfinite(output.behavior_logprob[present]).all())
        self.assertFalse(decision.policy_action_mask[0, 1, 1])  # failed pair
        self.assertFalse(decision.policy_action_mask[0, 2, 0])  # owned task
        self.assertFalse(decision.policy_action_mask[0, 2, 49])  # completed task

    def test_t04_second_actual_scale_reuses_exact_models(self):
        decision, _ = context(M=5, N=100, capacity=(10, 300), taskset="views-B")
        before = [id(a) for a in self.large.actors]
        self.check_mask(decision, 100, 5)
        output = sample(self.large, decision, deterministic=False)
        self.assertEqual(before, [id(a) for a in self.large.actors])
        self.assertEqual(decision.observation.schema_identity, self.large.schema_identity)
        selected = output.policy_raw_capacity[decision.proposal_present]
        self.assertTrue(((selected < 100) | (selected == 300)).all())

    def test_t05_codec_fixed_no_claim_real_task_and_padding_rejection(self):
        for M, N in ((3, 50), (5, 100)):
            decision, _ = context(M=M, N=N, capacity=(10, 300))
            out = controlled_sample(self.large, decision, 300)
            receipt = actions.map_bounded_policy_actions(sample=out, observation=decision.observation)
            valid = decision.proposal_present[:, :M, 0]
            self.assertTrue((receipt.resolver_raw_actual[valid] == N).all())
            self.assertTrue((receipt.decoded_actual[valid] == -1).all())
            self.assertTrue((receipt.policy_raw_capacity[decision.proposal_present] == 300).all())
            real = controlled_sample(self.large, decision, 17)
            mapped = actions.map_bounded_policy_actions(sample=real, observation=decision.observation)
            self.assertTrue((mapped.resolver_raw_actual[valid] == 17).all())
            with self.assertRaisesRegex(actions.BoundedPolicyActionError, "illegal/padding"):
                controlled_sample(self.large, decision, N)

    def test_t06_invalid_and_forced_rows_never_call_actor_or_categorical(self):
        decision = self.small_decision
        calls, cat_rows = [[] for _ in self.small.actors], [[] for _ in self.small.actors]
        with ExitStack() as stack:
            for slot, actor in enumerate(self.small.actors):
                original = actor.get_actions
                def counted(obs, *args, _slot=slot, _original=original, **kwargs):
                    calls[_slot].append(len(obs))
                    return _original(obs, *args, **kwargs)
                stack.enter_context(patch.object(actor, "get_actions", side_effect=counted))
                def hook(module, inputs, output, _slot=slot):
                    cat_rows[_slot].append(len(inputs[0]))
                handle = actor.actor.act.action_out.register_forward_hook(hook)
                stack.callback(handle.remove)
            output = sample(self.small, decision)
        self.assertEqual(calls, [[1], [1], [2], []])
        self.assertEqual(cat_rows, calls)
        self.assertTrue((output.policy_raw_capacity[~decision.proposal_present] == -1).all())
        self.assertTrue(torch.isnan(output.behavior_logprob[~decision.proposal_present]).all())
        self.assertFalse(decision.policy_action_mask[:, 3].any())

    def test_t07_forced_continue_noop_and_active_no_claim_distinct(self):
        decision = self.small_decision
        output = controlled_sample(self.small, decision, 8)
        receipt = actions.map_bounded_policy_actions(sample=output, observation=decision.observation)
        self.assertEqual(receipt.resolver_raw_actual[0, 0].item(), 0)  # continuation
        self.assertEqual(receipt.resolver_raw_actual[0, 1].item(), 4)  # forced noop
        self.assertEqual(receipt.resolver_raw_actual[0, 2].item(), 4)  # active NO_CLAIM
        self.assertEqual(output.policy_raw_capacity[0, :, 0].tolist(), [-1, -1, 8, -1])
        self.assertEqual(decision.proposal_present[0, :, 0].tolist(), [False, False, True, False])

    def test_t08_deterministic_mode_and_stochastic_masked_distribution(self):
        # Use real installed HARL, frozen weights and original masks.
        decision, model = self.small_decision, self.small
        deterministic = sample(model, decision, True)
        stochastic = sample(model, decision, False)
        for slot, actor in enumerate(model.actors):
            rows = decision.proposal_present[:, slot, 0].nonzero(as_tuple=True)[0]
            if not len(rows):
                continue
            obs = decision.observation.actor_obs[rows, slot]
            mask = decision.policy_action_mask[rows, slot]
            with torch.no_grad():
                _, _, distribution = actor.evaluate_actions(
                    obs, torch.zeros(len(rows), *model.rnn_shape),
                    deterministic.policy_raw_capacity[rows, slot], torch.ones(len(rows), 1),
                    available_actions=mask)
            self.equal(deterministic.policy_raw_capacity[rows, slot], distribution.probs.argmax(-1, keepdim=True))
            self.assertTrue((distribution.probs[~mask] == 0).all())
            self.assertTrue(mask.gather(1, stochastic.policy_raw_capacity[rows, slot]).all())
        # Replaying the CPU RNG replays a stochastic draw; no change of evaluation protocol.
        state = torch.random.get_rng_state()
        first = sample(model, decision, False)
        torch.random.set_rng_state(state)
        second = sample(model, decision, False)
        self.equal(first.policy_raw_capacity, second.policy_raw_capacity)

    def test_t09_behavior_probability_and_historical_mask_survive_codec(self):
        decision, model = self.small_decision, self.small
        output = sample(model, decision, False)
        old_raw, old_mask = output.policy_raw_capacity, output.historical_capacity_mask
        receipt = actions.map_bounded_policy_actions(sample=output, observation=decision.observation)
        for slot, actor in enumerate(model.actors):
            rows = decision.proposal_present[:, slot, 0].nonzero(as_tuple=True)[0]
            if not len(rows):
                continue
            with torch.no_grad():
                reevaluated, _, _ = actor.evaluate_actions(
                    decision.observation.actor_obs[rows, slot], torch.zeros(len(rows), *model.rnn_shape),
                    output.policy_raw_capacity[rows, slot], torch.ones(len(rows), 1),
                    available_actions=output.historical_capacity_mask[rows, slot])
            torch.testing.assert_close(reevaluated, output.behavior_logprob[rows, slot], rtol=0, atol=0)
        receipt.resolver_raw_actual.fill_(0)
        output.policy_raw_capacity.fill_(0)
        output.historical_capacity_mask.zero_()
        self.equal(output.policy_raw_capacity, old_raw)
        self.equal(output.historical_capacity_mask, old_mask)

    def test_t10_original_resolver_three_way_conflict_and_source_binding(self):
        decision, data = context()
        out = controlled_sample(self.small, decision, 2)
        receipt = actions.map_bounded_policy_actions(sample=out, observation=decision.observation)
        profile = f.PROFILE.resolve_assignment_profile(
            f.PROFILE.AssignmentProfileName.EVENT_GATED_LOCAL_MRTA,
            f.PROFILE.AssignmentProfileResolutionOrigin.FORMAL_ENTRYPOINT)
        adapter = proposal.EventProposalAdapter(profile)
        result = actions.resolve_bounded_policy_proposals(
            receipt=receipt, adapter=adapter, current_publication=data[1], current_open_window_view=data[2])
        self.equal(result.resolution.raw_action_ids, receipt.resolver_raw_actual)
        self.equal(result.resolution.decoded_proposal, receipt.decoded_actual)
        self.assertEqual(result.resolution.conflict_winner_mask[1].tolist(), [True, False, False])
        self.assertEqual(result.resolution.conflict_loser_mask[1].tolist(), [False, True, True])
        self.assertEqual(receipt.policy_raw_capacity[1, :3, 0].tolist(), [2, 2, 2])
        self.assertEqual(result.resolution.interpretations[0][0].name, "CONTINUE_EXISTING")
        self.assertIsNone(result.effective_assignment)  # No Authority commit at a pure resolver boundary.
        fresh = f._snapshot(M=3, N=4)
        with self.assertRaises(Exception):
            actions.resolve_bounded_policy_proposals(receipt=receipt, adapter=adapter,
                current_publication=fresh[1], current_open_window_view=fresh[2])
        # Existing pure CPU environment + real canonical Authority/facade. This
        # consumes the exact resolution; it is not an Isaac/native execution.
        original = importlib.import_module("test_assignment_phase_b1w_i4_2_proposal_effective_commit_pure")
        wrapper, _, _, domain = original._compose(envs=2, robots=3, tasks=4)
        wrapper.reset()
        publication = domain.current_read_port.read_current()
        open_view = domain.interstep_fence_read_port.read()
        snapshot = f.EVIDENCE.capture_current_event_policy_evidence_snapshot_v2(
            current_publication=publication, current_open_window_view=open_view,
            physical_evidence=f._physical(M=3, N=4), scale_contract=f._scale(M=3, N=4))
        live, _ = context(snapshot_data=(snapshot, publication, open_view))
        selected = controlled_sample(self.small, live, 2)
        receipt = actions.map_bounded_policy_actions(sample=selected, observation=live.observation)
        facade = wrapper._event_runtime_facade
        resolved = actions.resolve_bounded_policy_proposals(
            receipt=receipt, adapter=proposal.EventProposalAdapter(facade.resolved_assignment_profile),
            current_publication=publication, current_open_window_view=open_view)
        committed = facade.step_resolved_proposals(
            resolution=resolved.resolution, action_builder=lambda env, assignment: assignment.clone())
        bound = actions.bind_bounded_effective_result(resolver_result=resolved, authoritative_result=committed)
        self.assertEqual(bound.effective_assignment.tolist(), [[2, -1, -1], [2, -1, -1]])
        self.assertEqual(bound.resolver_result.receipt.policy_raw_capacity[:, :3, 0].tolist(), [[2, 2, 2], [2, 2, 2]])
        bound.effective_assignment.zero_()
        self.equal(bound.effective_assignment, committed.admitted_effective_assignment)
        with self.assertRaisesRegex(actions.BoundedPolicyActionError, "another resolution"):
            actions.bind_bounded_effective_result(resolver_result=result, authoritative_result=committed)

    def test_spatial_rejection_preserves_same_task_fallback_and_batch_isolation(self):
        original = importlib.import_module("test_assignment_phase_b1w_i4_2_proposal_effective_commit_pure")
        wrapper, _, _, domain = original._compose(envs=2, robots=3, tasks=4)
        wrapper.reset()
        facade = wrapper._event_runtime_facade
        raw = torch.tensor([[0, 1, 1], [0, 1, 1]], dtype=torch.int64)
        costs = torch.ones(2, 3, 4)
        costs[:, 1, 1] = 2
        costs[:, 2, 1] = 3
        blocked = torch.zeros_like(costs, dtype=torch.bool)
        blocked[1, 0, 0] = True
        def conflicts(robot, task, peer, peer_task):
            return {(robot, task), (peer, peer_task)} == {(0, 0), (1, 1)}
        decision = facade.capture_proposal_decision(
            feasible_mask=torch.ones_like(blocked), cost_matrix=costs,
            spatial_blocked=blocked, spatial_conflicts=conflicts)
        blocked.zero_()  # Current occupancy can change after capturing this OPEN.
        resolution = facade.resolve_proposals(raw_action_ids=raw, decoded_proposal=raw.clone(), decision=decision)
        self.assertEqual([[v.name for v in row] for row in resolution.interpretations], [
            ["NEW_CLAIM_SELECTED", "SPATIAL_CONFLICT_LOSER", "NEW_CLAIM_SELECTED"],
            ["SPATIALLY_BLOCKED", "NEW_CLAIM_SELECTED", "CONFLICT_LOSER"]])
        self.equal(raw, resolution.raw_action_ids)
        self.equal(resolution.requested_task_by_robot, torch.tensor([[0, -1, 1], [-1, 1, -1]]))
        self.assertTrue((domain.current_read_port.read_current().lifecycle_state.ownership == -1).all())
        committed = facade.step_resolved_proposals(
            resolution=resolution, action_builder=lambda env, assignment: assignment.clone())
        self.equal(committed.admitted_effective_assignment, resolution.requested_task_by_robot)

    def test_t11_mapping_identity_input_and_parameter_protection(self):
        decision, data = self.small_decision, self.small_source
        before = decision.observation.actor_obs
        parameters = [p.detach().clone() for a in self.small.actors for p in a.actor.parameters()]
        out = sample(self.small, decision)
        other, _ = context(taskset="different-instance", mixed=True)
        self.assertEqual(other.observation.schema_identity, decision.observation.schema_identity)
        self.assertNotEqual(other.observation.actual.mapping_identity, decision.observation.actual.mapping_identity)
        with self.assertRaisesRegex(actions.BoundedPolicyActionError, "mapping identity"):
            actions.map_bounded_policy_actions(sample=out, observation=other.observation)
        # Same records but another canonical episode also cannot reuse a sample.
        tensors = f._state_tensors(M=3, N=4)
        publication, domain, _, _ = f._publication(M=3, N=4, episode=(30, 40), tensors=tensors)
        open_view, _ = f._open_view(domain)
        physical = f._physical(M=3, N=4)
        snapshot = f.EVIDENCE.capture_current_event_policy_evidence_snapshot_v2(
            current_publication=publication, current_open_window_view=open_view,
            physical_evidence=physical, scale_contract=f._scale(M=3, N=4))
        next_episode = r1.project(snapshot, (4, 8))
        with self.assertRaisesRegex(actions.BoundedPolicyActionError, "mapping identity"):
            actions.map_bounded_policy_actions(sample=out, observation=next_episode)
        receipt = actions.map_bounded_policy_actions(sample=out, observation=decision.observation)
        self.assertIs(receipt.canonical_identity, data[0].identity)
        self.equal(decision.observation.actor_obs, before)
        for old, new in zip(parameters, (p for a in self.small.actors for p in a.actor.parameters())):
            self.equal(old, new)
        self.equal(decision.actual_decision.available_actions_bool,
                   i2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=data[0]).available_actions_bool)

    def test_t12_legacy_v2_and_i2_key_regressions(self):
        snapshot = f._snapshot(M=2, N=4)[0]
        bundle = i2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=snapshot)
        self.assertEqual((snapshot.actor_obs.shape[-1], snapshot.semantic_share_obs.shape[-1],
                          bundle.available_actions_bool.shape[-1]), (145, 143, 5))
        old = importlib.import_module(
            "test_assignment_phase_b2_i2_lifecycle_legality_dvm_row_plan_decision_bundle_pure")
        for name in ("test_four_robot_states_and_exact_row_semantics",
                     "test_needs_with_zero_legal_target_is_forced_noop",
                     "test_ownership_failed_pair_and_explicit_feasibility_conjunction",
                     "test_same_task_multi_robot_conflict_is_preserved"):
            getattr(old, name)()


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""Versioned bounded-history input binding to the unchanged Reviewed R5 learner.

Only data/identity/rollover adaptation lives here. R3 owns Actor loss/Adam and
full-index Factor, R4 owns Critic/ValueNorm, R5 owns mutation order and poison.
Resolved M/N are explicitly POLICY CAPACITY, never canonical actual dimensions.
"""
from __future__ import annotations

from dataclasses import replace
import hashlib
import inspect
from pathlib import Path
from types import SimpleNamespace

import torch

from .assignment_bounded_policy_history import BoundedActorSlotStorage
from .assignment_bounded_policy_returns import BoundedLearningRollout, _require
from .assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
from .assignment_event_happo_policy_math import normalize_event_policy_advantages_v2
from .assignment_event_training_evidence import (
    B2RSourceDigestV1, B2RUpdateAuthorityV1, B2RFrozenTrainingInputsV1,
    canonical_digest_v1 as digest, fingerprint_tensor_v1,
)
from .assignment_event_training_control import B2RUpdateStageV1
from .assignment_event_training_plans import (
    build_exact_partitions_v1, build_actor_update_plan_v1, build_critic_update_plan_v1,
)
from .assignment_event_training_real_isaac_adapter import _resolved_config
from . import assignment_event_training_actor_mutation as R3
from . import assignment_event_training_critic_mutation as R4
from . import assignment_event_training_full_transaction as R5
from .assignment_optimization_checkpoint import OptimizationProgressionState, OptimizationProgressionTracker


BOUNDED_REVIEWED_UPDATE_V1 = "bounded_reviewed_update_v1"


def td(value):
    return fingerprint_tensor_v1(value).content_digest


def _source_hashes(paths):
    return tuple(B2RSourceDigestV1(str(path), hashlib.sha256(path.read_bytes()).hexdigest())
                 for path in sorted(set(paths)))


class _ActorRollover:
    def __init__(self, storage, final_decision):
        self.actor_id = storage.agent_id
        self.current = storage
        self.final_decision = final_decision
        self.final_current_slot_digest = self._slot(-1)

    def _slot(self, t):
        s = self.current
        return digest(tuple(td(x[t]) for x in (s.obs, s.available_actions, s.decision_valid_masks, s.active_masks)))

    @property
    def slot_zero_digest(self):
        return self._slot(0)

    @property
    def next_action_slot(self):
        return self.current.next_action_slot

    @property
    def storage_digest(self):
        s = self.current
        return digest((s.next_action_slot, *(td(x) for x in (s.obs, s.available_actions,
                      s.decision_valid_masks, s.active_masks, s.action_ids, s.action_logprobs))))

    def rollover_from_final_current_slot(self):
        self.current = BoundedActorSlotStorage(K=self.current.episode_length,
            slot=self.actor_id, initial=self.final_decision)


class _CriticRollover:
    """Explicit learning capability; the R3-A public history API stays closed."""
    def __init__(self, buffer):
        self.buffer = buffer

    def __getattr__(self, name):
        return getattr(self.buffer, name)

    def after_update(self):
        EventOnPolicyCriticBufferEPV2.after_update(self.buffer)
        self.buffer.timeout_bootstrap_value_ready.zero_()


class _RolloverResources:
    def __init__(self, history, terminal_keys):
        self.critic_buffer = _CriticRollover(history.critic_buffer)
        self.actor_storages = tuple(_ActorRollover(s, history._current) for s in history.actor_storages)
        self.terminal_collector = self
        self.consumed_terminal_keys = terminal_keys

    def reset_consumption_ledger_after_buffer_update(self):
        _require(not self.critic_buffer._event_returns_computed
                 and not bool(self.critic_buffer._event_slot_written.any()), "critic rollover must precede ledger reset")
        self.consumed_terminal_keys = ()

    @property
    def critic_rollover_digest(self):
        b = self.critic_buffer
        return digest((b.step, b._event_returns_computed, *(td(x) for x in
            (b.share_obs, b.rnn_states_critic, b.masks, b.bad_masks, b.termination_reason,
             b.timeout_bootstrap_value_preds, b.timeout_bootstrap_masks, b._event_slot_written))))


class BoundedReviewedUpdate:
    """Prepare typed plans once, then execute exactly the existing R5 transaction.

    Source namespaces are mapped bijectively to transaction environment IDs
    solely for R5's three-integer terminal audit keys. The manifest keeps the
    original four-part keys, actual mapping IDs and canonical DTO references.
    No canonical publication or lifecycle identity is changed.
    """
    schema_version = BOUNDED_REVIEWED_UPDATE_V1

    def __init__(self, *, rollout: BoundedLearningRollout, algo_args, repository_head,
                 update_id, order_seed, progression=None):
        _require(type(rollout) is BoundedLearningRollout and rollout.event_result is not None,
                 "freeze bounded event returns before preparing Reviewed inputs")
        rollout.validate_collection_state()
        _require(not hasattr(rollout, "reviewed_update"), "this rollout already has its Reviewed plan")
        self.rollout = rollout
        h, models = rollout.history, rollout.models
        b, actors, critic, vn = h.critic_buffer, models.actors, models.critic, rollout.value_normalizer
        self.progression = progression or OptimizationProgressionTracker(OptimizationProgressionState.after_update(0, 1))
        _require(self.progression.state.next_update_index <= self.progression.state.total_update_count,
                 "optimization progression is already complete")
        T, E, M, N = h.K, h.E, h.capacity.M_max, h.capacity.N_max
        B = T * E
        self.history_manifest = tuple((r.rollout_slot, r.transition_keys, r.instance,
                                      r.behavior_policy_version, r.schema_identity) for r in h.records)
        route_view = SimpleNamespace(episode_length=T, actor_storages=h.actor_storages, critic_buffer=b)
        config = _resolved_config(route=route_view, actors=actors, critic=critic,
                                  live_value_normalizer=vn, algo_args=algo_args)
        config = replace(config, schema_version="bounded_reviewed_config_v1", ppo_happo_settings=tuple(sorted(
            config.ppo_happo_settings + (("dimension_domain", "policy_capacity"),
            ("bounded_schema_identity", h.schema_identity), ("history_manifest_digest", digest(self.history_manifest))))))
        root = Path(__file__).parent
        repo_paths = [Path(__file__), Path(inspect.getfile(type(rollout))),
                      Path(inspect.getfile(type(h))), Path(inspect.getfile(R3)),
                      Path(inspect.getfile(R4)), Path(inspect.getfile(R5))]
        repo_paths += [root / name for name in ("assignment_bounded_policy_representation.py",
            "assignment_bounded_policy_actions.py", "assignment_bounded_policy_models.py",
            "assignment_event_gae_returns.py", "assignment_event_training_plans.py",
            "assignment_event_happo_policy_math.py", "assignment_event_training_real_isaac_adapter.py")]
        base = B2RUpdateAuthorityV1(update_id=update_id, slice_identity="B2-R1", repository_head=repository_head,
            dirty_state_classification="bounded R1-R3 uncommitted implementation",
            repo_source_hashes=_source_hashes(repo_paths),
            installed_harl_source_hashes=_source_hashes([Path(inspect.getfile(type(x))) for x in (actors[0], critic, vn)]),
            resolved_config=config, authorization_scope=("r1_contracts", "r3_actor_sequence", "r4_critic_valuenorm_sequence",
                "r5_private_full_transaction", BOUNDED_REVIEWED_UPDATE_V1),
            forbidden_operations=("isaac", "training_campaign", "checkpoint_weight_io", "public_route_activation"))
        self.order = R3.B2R3ActorOrderFreezerV1(base).freeze(rng_seed=order_seed)
        self.initial_factor = torch.ones(T, E, 1)
        actor_inputs, dvm_rows, active_rows, expected_rows, observed_rows = {}, {}, {}, [], []
        for i, s in enumerate(h.actor_storages):
            _require(type(s) is BoundedActorSlotStorage and s.next_action_slot == T
                     and (s.M, s.N, s.obs_dim) == (M, N, h.capacity.actor_dimension), "bounded storage identity/shape mismatch")
            valid = s.sample_present
            active = s.active_masks[:-1].bool()
            _require(torch.equal(valid, s.decision_valid_masks[:-1] & active), "sample_present and actual DVM differ")
            for t, row in enumerate(h.records):
                sample = row.effective.resolver_result.receipt.sample
                decision = sample.decision
                wanted = decision.robot_valid[:, i, None] & decision.decision_valid_mask[:, i] & decision.proposal_present[:, i]
                _require(torch.equal(valid[t], wanted)
                         and torch.equal(s.obs[t], decision.observation.actor_obs[:, i])
                         and torch.equal(s.available_actions[t], sample.historical_capacity_mask[:, i].float())
                         and torch.equal(s.action_ids[t][wanted], sample.policy_raw_capacity[:, i][wanted])
                         and torch.equal(s.action_logprobs[t][wanted], sample.behavior_logprob[:, i][wanted]),
                         "bounded training row differs from immutable R2 behavior evidence")
                for env in wanted[:, 0].nonzero().flatten().tolist():
                    _, _, episode, transition = row.transition_keys[env]
                    expected_rows.append((update_id, i, t, env, episode, transition - 1))
            for t, env in valid[..., 0].nonzero().tolist():
                identity = s.decision_bundle_refs[t].evidence_snapshot.identity
                observed_rows.append((update_id, i, t, env, int(identity.episode_generations[env]),
                                      int(identity.transition_generations[env])))
            norm = normalize_event_policy_advantages_v2(advantages=rollout.event_result.advantages, policy_loss_mask=valid)
            actor_inputs[i] = R3.B2R3ActorInputsV1(obs=s.obs[:-1].reshape(B, -1),
                rnn_states=torch.zeros(B, *models.rnn_shape), actions=s.action_ids.reshape(B, 1),
                masks=b.masks[:-1].reshape(B, 1).clone(), available_actions=s.available_actions[:-1].reshape(B, N+1),
                behavior_old_logprobs=s.action_logprobs.reshape(B, 1), advantages=norm.normalized_advantages.reshape(B, 1),
                decision_valid_mask=valid.reshape(B, 1), active_mask=active.reshape(B, 1))
            dvm_rows[i] = tuple(valid.reshape(-1).nonzero().flatten().tolist())
            active_rows[i] = tuple(active.reshape(-1).nonzero().flatten().tolist())
        self.actor_inputs = actor_inputs
        reconciliation = R5.reconcile_actor_evidence_v1(update_id=update_id, actor_ids=tuple(range(M)),
            expected_actor_rows=tuple(expected_rows), observed_actor_rows=tuple(observed_rows))
        self.actor_reconciliation = reconciliation
        namespaces = tuple(dict.fromkeys(r.source_namespace for r in h.records))
        self.terminal_key_mapping = tuple((r.transition_keys[env],
            (namespaces.index(r.source_namespace) * E + env, terminal.correlation_key.episode_generation,
             terminal.correlation_key.transition_generation)) for r in h.records
            for env, terminal in enumerate(r.terminal_correlation.records) if terminal is not None)
        terminal_keys = tuple(mapped for _, mapped in self.terminal_key_mapping)
        expected_terminal = tuple((namespaces.index(r.source_namespace) * E + env, *r.transition_keys[env][2:])
            for r in h.records for env in range(E) if int(b.termination_reason[r.rollout_slot, env, 0]) != 0)
        terminal_reconciliation = R5.reconcile_terminal_evidence_v1(
            expected_terminal_keys=expected_terminal, observed_terminal_keys=terminal_keys)
        behavior = tuple((i, td(actor_inputs[i].behavior_old_logprobs)) for i in range(M))
        common_forbidden = ("scheduler_step", "full_learner_update", "isaac", "training", "evaluation_playback",
                            "checkpoint_weight_io", "public_route_activation")
        actor_authority = R3.B2R3MutationAuthorityV1(base, update_id+"-actor", "B2-R3", self.order, behavior,
            ("actor_zero_grad", "actor_backward", "actor_gradient_clip", "actor_optimizer_step",
             "actor_post_step_evaluation", "factor_attribution"),
            common_forbidden+("critic_backward", "critic_optimizer_step", "critic_parameter_mutation", "live_valuenorm_update"))
        critic_authority = R4.B2R4MutationAuthorityV1(base, update_id+"-critic", "B2-R4",
            ("live_valuenorm_update", "critic_backward", "critic_gradient_clip", "critic_optimizer_step"),
            common_forbidden+("actor_backward", "actor_optimizer_step", "actor_parameter_mutation"))
        self.authority = R5.B2R5FullUpdateAuthorityV1(base, actor_authority, critic_authority, update_id+"-transaction", "B2-R5",
            ("actor_sequence", "critic_sequence", "live_valuenorm_update", "training_mode_entry", "rollout_mode_restore",
             "critic_rollover", "terminal_ledger_reset", "actor_storage_rollover"),
            ("isaac", "real_environment_rollout", "training_campaign", "evaluation_playback", "checkpoint_weight_io",
             "public_route_activation", "r6", "r7", "scheduler_redesign"))
        self.actor_plan = build_actor_update_plan_v1(authority=base, authority_config_digest=base.config_digest,
            actor_permutation=self.order.actor_order, approved_partitions_by_epoch=build_exact_partitions_v1(B=B,
                epoch_count=config.actor_epoch_count, minibatch_count=config.actor_minibatch_count,
                partition_policy=config.actor_partition_policy), dvm_indices_by_actor=dvm_rows, active_indices_by_actor=active_rows,
            factor_input_digest=td(self.initial_factor), optimizer_step_policy="match_backward")
        raw_target = b.returns[:-1].reshape(B, 1)
        self.critic_plan = build_critic_update_plan_v1(authority=base, authority_config_digest=base.config_digest,
            approved_partitions_by_epoch=build_exact_partitions_v1(B=B, epoch_count=config.critic_epoch_count,
                minibatch_count=config.critic_minibatch_count, partition_policy=config.critic_partition_policy),
            raw_target_digest=td(raw_target), optimizer_step_policy="match_backward")
        self.critic_inputs = R4.B2R4CriticInputsV1(b.share_obs[:-1].reshape(B, -1).clone(),
            b.rnn_states_critic[:-1].reshape(B, *models.rnn_shape).clone(), b.masks[:-1].reshape(B, 1).clone(),
            b.value_preds[:-1].reshape(B, 1).clone(), b.returns.detach().clone())
        field_digest = lambda name: digest(tuple(td(getattr(actor_inputs[i], name)) for i in range(M)))
        reason_digest = td(b.termination_reason)
        timeout_digest = digest((td(b.timeout_bootstrap_masks), td(b.timeout_bootstrap_value_preds)))
        self.frozen = B2RFrozenTrainingInputsV1(update_id=update_id, authority_config_digest=base.config_digest,
            actor_canonical_identities=tuple((i,t,e) for i in range(M) for t in range(T) for e in range(E)),
            historical_actor_observation_digest=field_digest("obs"), historical_available_action_mask_digest=field_digest("available_actions"),
            original_proposal_action_digest=field_digest("actions"), original_behavior_logprob_digest=digest(behavior),
            dvm_digest=field_digest("decision_valid_mask"), active_mask_digest=field_digest("active_mask"),
            selected_reason_grid_digest=reason_digest, termination_domain_valid=True, exactly_one_selected_category=True,
            precedence_resolution_evidence_digest=digest(self.history_manifest),
            terminal_correlation_evidence_digest=digest(self.terminal_key_mapping),
            timeout_critic_evidence_digest=digest(rollout.timeout_evidence), event_return_result_digest=td(rollout.event_result.returns),
            critic_training_slice_digest=td(raw_target), final_structural_return_slot_digest=td(b.returns[-1]),
            return_equality_proof="original event GAE result equals capacity critic training slice",
            return_no_alias_proof="detached event result and independent training snapshot",
            baseline_value_digest=td(rollout.event_result.arithmetic_value_preds), advantage_digest=field_digest("advantages"))
        self.resources = _RolloverResources(h, terminal_keys)
        self.rollout_evidence = R5.B2R5RolloutCompleteEvidenceV1(update_id=update_id, authority_config_digest=base.config_digest,
            resolved_T=T, resolved_E=E, resolved_M=M, resolved_N=N, actor_storage_complete=(True,)*M,
            critic_transition_storage_complete=True, terminal_learner_evidence_complete=bool(b.timeout_bootstrap_value_ready.all()),
            termination_reason_digest=reason_digest, timeout_sidecar_digest=timeout_digest,
            proposal_action_logprob_digest=digest((field_digest("actions"), digest(behavior))),
            dvm_active_availability_digest=digest((field_digest("decision_valid_mask"), field_digest("active_mask"), field_digest("available_actions"))),
            actor_evidence_expected_rows=reconciliation.expected_actor_rows, actor_evidence_observed_rows=reconciliation.observed_actor_rows,
            actor_evidence_reconciliation_digest=reconciliation.evidence_digest,
            current_final_slot_digest_by_actor=tuple((i, s.final_current_slot_digest) for i,s in enumerate(self.resources.actor_storages)),
            actor_buffer_cursors=(T,)*M, critic_buffer_cursor=b.step, expected_terminal_keys=terminal_reconciliation.expected_terminal_keys,
            terminal_consumption_keys=terminal_keys, terminal_reconciliation_digest=terminal_reconciliation.evidence_digest,
            terminal_evidence_is_historical_pre_reset=True, runtime_ack_is_separate_from_learner_consumption=True,
            final_value_evaluated=True, selected_termination_domain_valid=True, event_returns_compute_count=1)
        self.plan = R5.B2R5ImmutableUpdatePlanV1(update_id, base.config_digest, self.order.actor_order,
            self.actor_plan.plan_digest, self.critic_plan.plan_digest,
            self.actor_plan.expected_backward_count_by_actor, self.actor_plan.expected_optimizer_step_count_by_actor,
            self.critic_plan.expected_backward_count, self.critic_plan.expected_optimizer_step_count,
            self.critic_plan.expected_valuenorm_update_count, self.rollout_evidence.evidence_digest,
            digest((td(rollout.event_result.returns), td(raw_target), td(b.returns[-1]))),
            R5._component_state_digest(actors, critic, vn), td(self.initial_factor), tuple(B2RUpdateStageV1))
        self._training_digest = self._inputs_digest()
        rollout.reviewed_update = self

    def _inputs_digest(self):
        return digest((tuple(sorted(self.actor_inputs.items())), self.critic_inputs, self.rollout.event_result))

    def execute_once(self):
        r, models = self.rollout, self.rollout.models
        # R5 owns the one-use stage and failure classification, including a
        # second invocation. Do not create another independent permit ledger.
        if r.route_state.machine.current is B2RUpdateStageV1.S0_ROLLOUT_COMPLETE and not r.route_state.route_poisoned:
            r.validate_collection_state()
            _require(self._training_digest == self._inputs_digest(), "frozen bounded training inputs changed")
        before = self.progression.state
        components_before = R5._component_state_digest(models.actors, models.critic, r.value_normalizer)
        try:
            transaction = R5.execute_full_learner_transaction_v1(authority=self.authority,
                rollout_evidence=self.rollout_evidence, frozen_inputs=self.frozen, immutable_plan=self.plan,
                actor_plan=self.actor_plan, critic_plan=self.critic_plan, actors=models.actors, critic=models.critic,
                live_value_normalizer=r.value_normalizer, actor_inputs=self.actor_inputs, initial_factor=self.initial_factor,
                critic_inputs=self.critic_inputs, event_returns_result=r.event_result.returns,
                rollover_resources=self.resources, route_state=r.route_state, counter=r.counter)
        except BaseException:
            # Unexpected backend exceptions also retain R5's partial-mutation
            # poison rule; never roll back a partially completed Adam sequence.
            if r.route_state.last_failure is None:
                r.route_state.record_failure(stop_code="bounded reviewed backend failure",
                    actor_steps=r.counter.actor_step_executed, critic_steps=r.counter.critic_step_executed,
                    valuenorm_updates=r.counter.live_valuenorm_executed)
            # A backend can throw after changing parameters but before returning
            # to the Reviewed step counter. Actual mutation still poisons this
            # same R5 route; do not fabricate an optimizer execution count.
            if components_before != R5._component_state_digest(models.actors, models.critic, r.value_normalizer):
                r.route_state.machine.poison()
                r.route_state.route_poisoned = True
                r.route_state.last_failure = replace(r.route_state.last_failure,
                    partial_update=True, route_poisoned=True, next_rollout_allowed=False)
            raise
        R5.validate_quiescence_claim_v1(transaction.quiescence_evidence)
        _require(self.progression.state == before, "progression changed before complete transaction")
        self.progression_before, self.progression_after = before, self.progression.record_completed_update()
        self.transaction = transaction
        return transaction

"""R3-B: bind a bounded CPU rollout to its frozen critic and original event GAE.

The history-only API remains available. This opt-in learning owner is captured
before collection; it supplies current values and seals terminal values before
any optimizer/ValueNorm mutation. No native driver or checkpoint capability.
"""
from __future__ import annotations

import torch

from .assignment_bounded_policy_history import BoundedHistoryCollector, BoundedHistoryError
from .assignment_bounded_policy_models import BoundedPolicyModels
from .assignment_bounded_policy_representation import project_bounded_critic_values
from .assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
from .assignment_event_terminal_learner_transport import capture_event_rollout_critic_guard_v2
from .assignment_event_training_evidence import canonical_digest_v1, canonical_live_valuenorm_state_v1
from .assignment_event_training_full_transaction import B2R5TransactionRouteStateV1, B2R5ExecutionCounterV1
from .assignment_lifecycle_transition_contract import TerminationReason


BOUNDED_RETURNS_V1 = "bounded_policy_returns_v1"


def _require(condition, message):
    if not condition:
        raise BoundedHistoryError(message)


def _actor_versions(models):
    return tuple((actor.actor.training, tuple((id(p), p.data_ptr(), p._version)
                 for p in actor.actor.parameters())) for actor in models.actors)


class BoundedLearningRollout:
    """One in-process learning owner of a complete, nonrecurrent CPU rollout.

    R5's existing state machine owns update consumption and poison semantics.
    The completed history/journal is retained for audit; continuous collection
    and checkpoint ownership transfer are intentionally outside this API.
    """
    schema_version = BOUNDED_RETURNS_V1

    def __init__(self, *, history: BoundedHistoryCollector, models: BoundedPolicyModels,
                 value_normalizer):
        _require(type(history) is BoundedHistoryCollector and history.next_slot == 0,
                 "capture the learning owner before the first bounded transition")
        _require(not hasattr(history, "_learning_owner"), "history already has a learning owner")
        _require(type(models) is BoundedPolicyModels and models.device.type == "cpu",
                 "R3-B supports the explicit CPU bounded model bundle")
        models.validate_observation(history._current.observation)
        _require(all(not a.use_recurrent_policy and not a.use_naive_recurrent_policy for a in models.actors)
                 and not models.critic.use_recurrent_policy and not models.critic.use_naive_recurrent_policy,
                 "bounded history v1 stores the existing nonrecurrent profile only")
        self.history, self.models, self.value_normalizer = history, models, value_normalizer
        self.critic_guard = capture_event_rollout_critic_guard_v2(models.critic)
        self.actor_versions = _actor_versions(models)
        self.valuenorm_digest = self._valuenorm_digest()
        self.route_state = B2R5TransactionRouteStateV1()
        self.counter = B2R5ExecutionCounterV1(models.capacity.M_max)
        self.event_result = None
        self.timeout_evidence = ()
        history._learning_owner = self

    def _valuenorm_digest(self):
        return canonical_digest_v1(canonical_live_valuenorm_state_v1(self.value_normalizer))

    def validate_collection_state(self):
        self.critic_guard.validate(self.models.critic, stage="bounded_pre_update_values")
        _require(self.actor_versions == _actor_versions(self.models), "behavior actors changed during rollout")
        _require(self.valuenorm_digest == self._valuenorm_digest(), "rollout ValueNorm changed before returns freeze")

    @torch.no_grad()
    def _values(self, obs, masks=None):
        E = obs.shape[0]
        rnn = torch.zeros(E, *self.models.rnn_shape, device=obs.device)
        masks = torch.ones(E, 1, device=obs.device) if masks is None else masks
        values, next_rnn = self.models.critic.get_values(obs, rnn, masks)
        _require(values.shape == (E, 1) and values.dtype == torch.float32
                 and bool(torch.isfinite(values).all()), "invalid capacity critic value")
        return values.detach().clone(), next_rnn.detach().clone()

    def append(self, *, effective, reward, next_decision, next_source_namespace=None):
        """Record one supplied canonical D12, using this rollout's critic values."""
        self.validate_collection_state()
        history = self.history
        value, rnn = self._values(history._current.observation.semantic_share_obs)
        return history.append(slot=history.next_slot, effective=effective, reward=reward,
            next_decision=next_decision, value_preds=value, next_critic_rnn=rnn,
            behavior_policy_version=history.behavior_policy_version,
            next_source_namespace=next_source_namespace)

    def freeze_returns(self):
        """Network outputs stay normalized; original event GAE denormalizes once.

        True terminations never call the terminal critic. TIME_LIMIT gets the
        old episode's pre-reset projection and cuts the trace. Ordinary K-end
        gets the actual next current state. No reset/release/claim is issued.
        """
        self.validate_collection_state()
        h, buffer = self.history, self.history.critic_buffer
        _require(h.full and self.event_result is None and not buffer._event_returns_computed,
                 "returns require a complete, not previously frozen rollout")
        timeout_values = torch.zeros_like(buffer.timeout_bootstrap_value_preds)
        evidence = []
        for row in h.records:
            t = row.rollout_slot
            obs = row.effective.resolver_result.receipt.sample.decision.observation
            self.models.validate_observation(obs)
            _require(torch.equal(buffer.termination_reason[t], row.terminal_correlation.termination_reason)
                     and torch.equal(buffer.timeout_bootstrap_masks[t], row.terminal_correlation.timeout_bootstrap_masks),
                     "terminal buffer/correlation mismatch")
            for env, terminal in enumerate(row.terminal_correlation.records):
                if terminal is None or terminal.termination_reason != int(TerminationReason.TIME_LIMIT):
                    continue
                expected = row.transition_keys[env][1:]
                _require(terminal.correlation_key.value == expected and terminal.bootstrap_projection_valid,
                         "timeout correlation differs from history slot")
                _require(terminal.source_p2_publication_identity is
                         row.effective.authoritative_result.terminal_historical_payload[
                             next(i for i, item in enumerate(row.effective.authoritative_result.terminal_historical_payload)
                                  if item.env_id == env)].optional_sidecar.source_p2_publication_identity,
                         "timeout publication differs from retained pre-reset source")
                if obs.capacity.observation_vnext:
                    from .assignment_observation_vnext import VERSION
                    _require(terminal.critic_schema_version == VERSION, "timeout Critic observation schema differs")
                capacity_obs = project_bounded_critic_values(
                    share=terminal.bootstrap_critic_obs.unsqueeze(0), source_snapshot=obs.source_snapshot,
                    actual=obs.actual, capacity=obs.capacity)
                value, _ = self._values(capacity_obs)
                timeout_values[t, env] = value[0]
                evidence.append((row.transition_keys[env], obs.actual.mapping_identity,
                                 capacity_obs.clone(), value.clone()))
        next_value, _ = self._values(buffer.share_obs[-1], buffer.masks[-1])
        self.validate_collection_state()
        # All source checks/evaluations succeeded. Only now publish readiness.
        buffer.timeout_bootstrap_value_preds.copy_(timeout_values)
        buffer.timeout_bootstrap_value_ready.fill_(True)
        self.event_result = EventOnPolicyCriticBufferEPV2.compute_event_returns(
            buffer, next_value, self.value_normalizer)
        self.timeout_evidence = tuple(evidence)
        self.next_value = next_value.clone()
        return self.event_result

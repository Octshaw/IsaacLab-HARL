"""R3-A versioned capacity storage adapter, with actual canonical history intact.

Reuses I3 read-only actor storage views, EP critic allocation/insertion and I5a
terminal correlation. No collection driver, return arithmetic or optimizer path.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from types import MappingProxyType

import torch
from harl.common.buffers.on_policy_critic_buffer_ep import OnPolicyCriticBufferEP

from .assignment_bounded_policy_actions import (
    BoundedPolicyDecision, BoundedEffectiveResult, bind_bounded_effective_result,
    map_bounded_policy_actions, _copy_property, _seal,
)
from .assignment_event_actor_collection import EventPolicyActorSlotStorageV2, _tensor_contract
from .assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
from .assignment_event_terminal_learner_transport import (
    capture_event_learner_transition_expectation_v2,
    attach_event_terminal_infos_to_harl_step_v2, correlate_event_terminal_infos_v2,
)
from .assignment_lifecycle_transition_contract import TerminationReason


BOUNDED_HISTORY_V1 = "bounded_policy_history_v1"


class BoundedHistoryError(ValueError):
    """Historical representation error; does not change physical execution rules."""


def _require(ok, message):
    if not ok:
        raise BoundedHistoryError(message)


def _text(value):
    _require(type(value) is str and bool(value.strip()), "stable nonempty identity required")


def _tensor(value, shape, device, name, dtype=torch.float32):
    return _tensor_contract(value, field_name=name, shape=shape, dtype=dtype,
                            device=device, stage="bounded_history", finite=dtype.is_floating_point)


class ActorHistoryKind(IntEnum):
    INACTIVE = 0
    FORCED_CONTINUE = 1
    FORCED_NOOP = 2
    ACTIVE_NO_CLAIM = 3
    ACTIVE_TASK = 4


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundedRewardEvidence:
    effective: BoundedEffectiveResult
    source_kind: str
    stable_source_id: str
    ledger_receipt: object
    _team_reward: torch.Tensor = field(repr=False)

    def __init__(self, *args, **kwargs):
        raise BoundedHistoryError("use capture_bounded_reward_evidence")

    team_reward = _copy_property("_team_reward")


def capture_bounded_reward_evidence(*, effective: BoundedEffectiveResult, ledger=None,
                                    ledger_receipt=None, fixture_reward=None, fixture_id=None):
    """Issued original CR12 ledger receipt OR explicitly labeled CPU fixture.

    The original ledger is still E1/M2/N4. No general-M reward authority is invented.
    This adapter does not certify that a fixture executed physical D12 ticks.
    """
    _require(type(effective) is BoundedEffectiveResult, "R2 effective evidence required")
    obs = effective.resolver_result.receipt.sample.decision.observation
    E, device = obs.source_snapshot.identity.num_envs, obs.actor_obs.device
    if ledger is not None:
        from .assignment_cr12_learning_contract import Cr12TeamRewardLedgerV1
        _require(type(ledger) is Cr12TeamRewardLedgerV1 and fixture_reward is None and fixture_id is None,
                 "original reward ledger or fixture, never both")
        receipt = ledger.validate_receipt(ledger_receipt)
        result = effective.authoritative_result
        _require(E == 1 and receipt.admitted_publication is result.admitted_publication,
                 "reward admission differs from effective result")
        _require(receipt.result is result.current_publication.result or any(
            (row.env_id, row.episode_generation, row.transition_generation) == receipt.transition_key
            for row in result.terminal_historical_payload), "reward transition differs from outcome")
        reward = receipt.rewards[:, 0]
        kind, source = "cr12_reward_ledger_v1", receipt.run_instance_id
    else:
        _require(ledger_receipt is None and fixture_reward is not None, "explicit reward provenance required")
        _text(fixture_id)
        reward, kind, source = fixture_reward, "cpu_canonical_fixture", fixture_id
    reward = _tensor(reward, (E, 1), device, "team_reward")
    return _seal(BoundedRewardEvidence, effective=effective, source_kind=kind,
                 stable_source_id=source, ledger_receipt=ledger_receipt, _team_reward=reward)


class BoundedActorSlotStorage(EventPolicyActorSlotStorageV2):
    """I3 tensor/view convention, separate version; M/N describe storage ONLY."""

    def __init__(self, *, K, slot, initial):
        obs = initial.observation
        self.schema_version, self.episode_length, self.agent_id = BOUNDED_HISTORY_V1, K, slot
        self.E, self.M, self.N = obs.source_snapshot.identity.num_envs, obs.capacity.M_max, obs.capacity.N_max
        self.obs_dim, self.device = obs.capacity.actor_dimension, obs.actor_obs.device
        self._obs = torch.zeros(K + 1, self.E, self.obs_dim, device=self.device)
        self._available_actions = torch.zeros(K + 1, self.E, self.N + 1, device=self.device)
        self._decision_valid_masks = torch.zeros(K + 1, self.E, 1, dtype=torch.bool, device=self.device)
        self._active_masks = torch.zeros(K + 1, self.E, 1, device=self.device)
        self._action_ids = torch.zeros(K, self.E, 1, dtype=torch.int64, device=self.device)
        self._action_logprobs = torch.zeros(K, self.E, 1, device=self.device)
        self._sample_present = torch.zeros(K, self.E, 1, dtype=torch.bool, device=self.device)
        self._kinds = torch.zeros(K, self.E, 1, dtype=torch.int64, device=self.device)
        self._decision_bundle_refs = [None] * (K + 1)
        self._next_action_slot = 0
        self._write_state(0, initial)

    sample_present = _copy_property("_sample_present")
    sample_kinds = _copy_property("_kinds")

    def _write_state(self, t, decision):
        i = self.agent_id
        self._obs[t] = decision.observation.actor_obs[:, i]
        self._available_actions[t] = decision.policy_action_mask[:, i]
        self._decision_valid_masks[t] = decision.decision_valid_mask[:, i]
        self._active_masks[t] = decision.robot_valid[:, i, None].float()
        self._decision_bundle_refs[t] = decision.actual_decision

    def insert_transition(self, **kwargs):
        raise BoundedHistoryError("capacity storage requires coordinated BoundedHistoryCollector.append")

    def selected_samples(self):
        """Return only real samples with full (rollout_slot, env_id) coordinates."""
        rows = self._sample_present[:self._next_action_slot, :, 0].nonzero(as_tuple=True)
        return dict(rollout_slot=rows[0].clone(), env_id=rows[1].clone(),
                    obs=self._obs[rows].clone(), available_actions=self._available_actions[rows].clone(),
                    action_ids=self._action_ids[rows].clone(), action_logprobs=self._action_logprobs[rows].clone())


class BoundedCriticHistoryBuffer(EventOnPolicyCriticBufferEPV2):
    """Original EP storage/terminal field convention, explicitly history-only.

    TIME_LIMIT retains the original actual-domain pre-reset DTO, not a fake v2
    capacity DTO or reset-state value. Capacity timeout value evaluation is R3-B.
    """
    schema_version = BOUNDED_HISTORY_V1

    def __init__(self, args, share_obs_space, device):
        super().__init__(args, share_obs_space, device=device)
        # Inherited numeric zeros are storage payload, not evaluated timeout values.
        self.timeout_bootstrap_value_ready = torch.zeros_like(self.timeout_bootstrap_masks)

    def insert_event(self, *args, **kwargs):
        raise BoundedHistoryError("use coordinated bounded history insertion")

    def compute_event_returns(self, *args, **kwargs):
        raise BoundedHistoryError("R3-A history only: capacity timeout value binding/returns belong to R3-B")

    def after_update(self):
        raise BoundedHistoryError("R3-A does not perform update/rollover transactions")

    def _insert_history(self, *, slot, next_obs, rnn, value, reward, correlation):
        self.validate_event_slot_available(slot)
        reason = correlation.termination_reason
        done = reason != int(TerminationReason.NONE)
        timeout = correlation.timeout_bootstrap_masks
        OnPolicyCriticBufferEP.insert(self, next_obs, rnn, value, reward,
                                     (~done).float(), (~timeout).float())
        self.termination_reason[slot] = reason
        self.timeout_bootstrap_masks[slot] = timeout
        self.timeout_bootstrap_value_ready[slot] = ~timeout
        self._event_slot_written[slot] = True


@dataclass(frozen=True, slots=True)
class BoundedInstanceMetadata:
    mapping_identity: str
    instance_id: str
    taskset_id: str
    robots: tuple
    tasks: tuple


@dataclass(frozen=True, slots=True)
class BoundedHistorySlot:
    rollout_slot: int
    source_namespace: str
    next_source_namespace: str
    behavior_policy_version: str
    schema_identity: str
    instance: BoundedInstanceMetadata
    transition_keys: tuple
    expectation: object
    effective: BoundedEffectiveResult
    reward: BoundedRewardEvidence
    terminal_correlation: object
    next_decision: BoundedPolicyDecision | None
    rollout_boundary: bool

    def bootstrap_source(self, env_id):
        """History-only bootstrap provenance; never substitute a reset state."""
        _require(type(env_id) is int and 0 <= env_id < len(self.transition_keys), "invalid environment index")
        terminal = self.terminal_correlation.records[env_id]
        if terminal is None:
            return "NEXT_CURRENT", self.next_decision.observation
        if terminal.termination_reason == int(TerminationReason.TIME_LIMIT):
            return "TIME_LIMIT_PRE_RESET_ACTUAL_V2", terminal
        return "TRUE_TERMINATION_ZERO", terminal


class BoundedHistoryCollector:
    """Small fixed-K storage coordinator. Caller supplies completed canonical D12s.

    No physical step/reset, actor forward, return, factor, checkpoint or optimizer
    capability. Multiple source namespaces mean offline history composition, not
    dynamic robot creation in an App. A namespace must identify a retained source.
    """
    def __init__(self, *, buffer_args, initial: BoundedPolicyDecision,
                 source_namespace: str, behavior_policy_version: str):
        _text(source_namespace)
        _text(behavior_policy_version)
        _require(type(initial) is BoundedPolicyDecision, "R2 initial decision required")
        obs = initial.observation
        self.K, self.E = buffer_args["episode_length"], obs.source_snapshot.identity.num_envs
        _require(type(self.K) is int and self.K > 0 and buffer_args["n_rollout_threads"] == self.E,
                 "fixed K/E mismatch")
        self.capacity, self.schema_identity = obs.capacity, obs.schema_identity
        self.behavior_policy_version = behavior_policy_version
        self._current, self._namespace = initial, source_namespace
        self._records, self._consumed, self._instances = [], set(), {}
        self._domains = {source_namespace: obs.actual.canonical_identity.p2_publication_identity._domain_identity}
        self.actor_storages = tuple(BoundedActorSlotStorage(K=self.K, slot=i, initial=initial)
                                    for i in range(self.capacity.M_max))
        self.critic_buffer = BoundedCriticHistoryBuffer(
            buffer_args, [self.capacity.critic_dimension], device=obs.actor_obs.device)
        self.critic_buffer.share_obs[0] = obs.semantic_share_obs

    @property
    def records(self):
        return tuple(self._records)

    @property
    def instances(self):
        return MappingProxyType(dict(self._instances))

    @property
    def next_slot(self):
        return len(self._records)

    @property
    def full(self):
        return self.next_slot == self.K

    def append(self, *, slot, effective: BoundedEffectiveResult, reward: BoundedRewardEvidence,
               next_decision: BoundedPolicyDecision, value_preds, next_critic_rnn,
               behavior_policy_version: str, next_source_namespace: str | None = None,
               terminal_without_reset: bool = False):
        _require(type(slot) is int and slot == self.next_slot and slot < self.K, "slot duplicate/out of order/full")
        _require(behavior_policy_version == self.behavior_policy_version, "behavior policy version mismatch")
        _require(type(effective) is BoundedEffectiveResult and type(reward) is BoundedRewardEvidence
                 and reward.effective is effective, "effective/reward source mismatch")
        linked = bind_bounded_effective_result(resolver_result=effective.resolver_result,
                                              authoritative_result=effective.authoritative_result)
        _require(torch.equal(linked.effective_assignment, effective.effective_assignment), "effective evidence changed")
        receipt = effective.resolver_result.receipt
        decision, obs = receipt.sample.decision, receipt.sample.decision.observation
        _require(decision is self._current, "historical current decision mismatch")
        expected = map_bounded_policy_actions(sample=receipt.sample, observation=obs)
        _require(receipt.schema_identity == self.schema_identity and receipt.mapping_identity == obs.actual.mapping_identity
                 and receipt.codec_version == expected.codec_version
                 and torch.equal(expected.resolver_raw_actual, receipt.resolver_raw_actual)
                 and torch.equal(expected.decoded_actual, receipt.decoded_actual), "codec/schema/mapping history mismatch")
        resolution = effective.resolver_result.resolution
        _require(torch.equal(resolution.raw_action_ids, receipt.resolver_raw_actual)
                 and torch.equal(resolution.decoded_proposal, receipt.decoded_actual), "resolution raw relation mismatch")
        _require(type(terminal_without_reset) is bool, "explicit terminal tail disposition required")
        if terminal_without_reset:
            terminals=effective.authoritative_result.terminal_historical_payload
            _require(next_decision is None and slot==self.K-1 and len(terminals)==self.E
                     and {r.env_id for r in terminals}==set(range(self.E))
                     and all(r.termination_reason==int(TerminationReason.TIME_LIMIT) for r in terminals)
                     and next_source_namespace in (None,self._namespace),
                     "only final all-TIME_LIMIT slot may omit next decision without reset")
            # The current source supplies shape/identity only. Tail storage is explicitly
            # vacant; timeout values continue to come from the original terminal sidecar.
            next_obs=obs
        else:
            _require(type(next_decision) is BoundedPolicyDecision, "R2 next decision required")
            next_obs = next_decision.observation
        _require(next_obs.capacity == self.capacity and next_obs.schema_identity == self.schema_identity
                 and next_obs.source_snapshot.identity.num_envs == self.E, "next capacity/schema/E mismatch")
        namespace = self._namespace if next_source_namespace is None else next_source_namespace
        _text(namespace)
        device, M = obs.actor_obs.device, obs.actual.M_actual
        _require(next_obs.actor_obs.device == device, "history device mismatch")
        value = _tensor(value_preds, (self.E, 1), device, "value_preds")
        rnn = _tensor(next_critic_rnn, tuple(self.critic_buffer.rnn_states_critic.shape[1:]), device, "critic_rnn")
        team_reward = _tensor(reward.team_reward, (self.E, 1), device, "reward")
        expectation = capture_event_learner_transition_expectation_v2(decision.actual_decision)
        done = torch.zeros(self.E, M, dtype=torch.bool, device=device)
        facade = effective.authoritative_result
        for row in facade.terminal_historical_payload:
            done[row.env_id] = True
        tail_actor=torch.zeros_like(obs.actor_obs) if terminal_without_reset else next_obs.actor_obs
        tail_critic=torch.zeros_like(obs.semantic_share_obs) if terminal_without_reset else next_obs.semantic_share_obs
        base = (tail_actor, tail_critic, team_reward, done,
                [[{} for _ in range(M)] for _ in range(self.E)], None)
        transported = attach_event_terminal_infos_to_harl_step_v2(
            harl_step_result=base, facade_result=facade, expectation=expectation)
        correlation = correlate_event_terminal_infos_v2(expectation=expectation, dones=done, infos=transported[4])
        for terminal in correlation.records:
            if terminal is not None:
                if obs.capacity.observation_vnext:
                    from . import assignment_observation_vnext as vnext
                    dimension = vnext.width(vnext.CRITIC, obs.actual.M_actual, obs.actual.N_actual)
                    _require(terminal.critic_schema_version == vnext.VERSION, "terminal vNext schema mismatch")
                else:
                    dimension = obs.source_snapshot.semantic_share_obs.shape[-1]
                _require(terminal.critic_dimension == dimension,
                         "terminal sidecar actual critic domain mismatch")
        keys = tuple((self._namespace, *expectation.expected_key(e).value) for e in range(self.E))
        _require(not (set(keys) & self._consumed), "canonical transition already consumed")
        # Changing actual domain/mapping is allowed only across fully ended episodes.
        changed = namespace != self._namespace or next_obs.actual.mapping_identity != obs.actual.mapping_identity
        _require(not changed or bool(done.all()), "mapping/domain changed inside an episode")
        next_domain = next_obs.actual.canonical_identity.p2_publication_identity._domain_identity
        _require(namespace not in self._domains or self._domains[namespace] is next_domain,
                 "stable source namespace rebound to another domain")
        if namespace == self._namespace and not terminal_without_reset:
            _require(next_obs.source_snapshot.source_publication is facade.current_publication,
                     "next canonical publication differs from completed D12")
        else:
            _require(bool(done.all()), "new source requires an episode boundary")
        valid = decision.robot_valid.unsqueeze(-1) & decision.decision_valid_mask & decision.proposal_present
        raw, lp = receipt.sample.policy_raw_capacity, receipt.sample.behavior_logprob
        mask = receipt.sample.historical_capacity_mask
        _require(torch.equal(mask, decision.policy_action_mask), "historical capacity mask changed")
        _require(bool(torch.isfinite(lp[valid]).all()), "nonfinite sampled behavior logprob")
        _require(bool(((raw[valid] >= 0) & (raw[valid] <= self.capacity.N_max)).all()), "invalid policy raw")
        _require(bool(mask[valid[..., 0]].gather(1, raw[valid].reshape(-1, 1)).all()), "masked policy raw")
        _require(bool((raw[~valid] == -1).all()) and bool(torch.isnan(lp[~valid]).all()), "no-sample evidence mismatch")
        # Select before copying: never multiply a NaN by DVM or form dense ratios.
        safe_raw, safe_lp = torch.zeros_like(raw), torch.zeros_like(lp)
        safe_raw[valid], safe_lp[valid] = raw[valid], lp[valid]
        kinds = torch.full_like(raw, int(ActorHistoryKind.INACTIVE))
        kinds[:, :M][decision.actual_decision.forced_continuation_mask] = int(ActorHistoryKind.FORCED_CONTINUE)
        kinds[:, :M][decision.actual_decision.forced_noop_mask] = int(ActorHistoryKind.FORCED_NOOP)
        kinds[valid & (raw == self.capacity.N_max)] = int(ActorHistoryKind.ACTIVE_NO_CLAIM)
        kinds[valid & (raw != self.capacity.N_max)] = int(ActorHistoryKind.ACTIVE_TASK)
        for storage in self.actor_storages:
            i = storage.agent_id
            _require(storage.next_action_slot == slot
                     and torch.equal(storage.obs[slot], obs.actor_obs[:, i])
                     and torch.equal(storage.available_actions[slot], mask[:, i].float()), "actor historical slot changed")
        self.critic_buffer.validate_event_slot_available(slot)
        _require(torch.equal(self.critic_buffer.share_obs[slot], obs.semantic_share_obs), "critic historical slot changed")
        # All input/identity validation precedes the coordinated storage write.
        actual = obs.actual
        metadata = self._instances.get(actual.mapping_identity) or BoundedInstanceMetadata(
            actual.mapping_identity, actual.instance_id, actual.taskset_id, actual.robots, actual.tasks)
        record = BoundedHistorySlot(slot, self._namespace, namespace, behavior_policy_version,
            self.schema_identity, metadata, keys, expectation, effective, reward, correlation, next_decision,
            slot == self.K - 1)
        self.critic_buffer._insert_history(slot=slot, next_obs=tail_critic, rnn=rnn,
                                           value=value, reward=team_reward, correlation=correlation)
        for storage in self.actor_storages:
            i = storage.agent_id
            storage._action_ids[slot] = safe_raw[:, i]
            storage._action_logprobs[slot] = safe_lp[:, i]
            storage._sample_present[slot] = valid[:, i]
            storage._kinds[slot] = kinds[:, i]
            if not terminal_without_reset:storage._write_state(slot + 1, next_decision)
            storage._next_action_slot += 1
        self._instances[metadata.mapping_identity] = metadata
        self._domains[namespace] = next_domain
        self._consumed.update(keys)
        self._records.append(record)
        self._current, self._namespace = next_decision, namespace
        return record

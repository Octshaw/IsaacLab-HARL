"""CR12 learning-only committed journal and exact completed-prefix binding.

No simulator, optimizer, returns, checkpoint or public runner is invoked here.
The canonical route owns insertion and ledger transfer. This module adds the
CR12 reward, schema, controlled-clock and quiescent-episode admission checks.
Resource witnesses explicitly distinguish CPU synthetic evidence from runtime.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import hashlib

import torch

from .assignment_cr12_learning_contract import (
    Cr12TeamRewardLedgerV1, Cr12TeamRewardReceiptV1,
    Cr12LearningContractError, validate_cr12_team_rewards_v1,
)
from .assignment_cr12_learning_profile import (
    Cr12LearningProfileV1, Cr12SharedLearningProfileV1, Cr12LearningCounterEvidenceV1,
    PREFIX_SEAL_CONTRACT_VERSION,
)
from .assignment_event_learned_route import (
    EventDormantLearnedPolicyRouteV2, EventDormantLearnedStepReceiptV2,
)
from .assignment_event_terminal_learner_transport import EventTerminalCriticEvaluationBatchV2
from .assignment_event_profile_schema_contract_v2 import build_assignment_event_profile_schema_v2_descriptor
from .assignment_lifecycle_transition_contract import TerminationReason


def _require(condition, code, message):
    if not condition:
        raise Cr12LearningContractError(code, message)


@dataclass(frozen=True, slots=True)
class Cr12SealBoundaryEvidenceV1:
    """Backend-observed resource state, sampled at the retained final current P2.

This is an attestation boundary, not a replacement lifecycle authority. L1
fixtures use cpu_synthetic; a real resource supplier must be qualified in L2.
"""
    source_kind: str
    run_instance_id: str
    domain_identity: object = field(repr=False)
    current_publication_identity: object = field(repr=False)
    active_requests: int
    live_bindings: int
    pending_receipts: int
    pending_terminal_artifacts: int
    cameras_off: tuple[bool, bool]
    resources_healthy: tuple[bool, bool]
    poisoned: bool = False

    def validate(self, *, ledger, publication_identity):
        _require(self.source_kind in ("cpu_synthetic", "cr12_runtime"),
                 "boundary_source", "Explicit resource evidence source required")
        _require(self.run_instance_id == ledger.run_instance_id
                 and self.domain_identity is ledger.domain_identity
                 and self.current_publication_identity is publication_identity,
                 "boundary_identity", "Boundary must describe this run/domain and exact final current P2")
        for name in ("active_requests", "live_bindings", "pending_receipts", "pending_terminal_artifacts"):
            value = getattr(self, name)
            _require(type(value) is int and value == 0, "unsafe_boundary", f"{name} must be observed zero")
        for name in ("cameras_off", "resources_healthy"):
            value = getattr(self, name)
            _require(type(value) is tuple and len(value) == 2 and all(item is True for item in value),
                     "unsafe_boundary", f"Both robots require confirmed {name}")
        _require(self.poisoned is False and not ledger.poisoned,
                 "poisoned_boundary", "Poisoned or aborted data cannot be sealed")


class Cr12LearningBackendV1:
    """Explicit pre-collector reward gate; evaluation never instantiates this."""
    def __init__(self, *, profile, reward_ledger):
        _require(type(profile) in (Cr12LearningProfileV1, Cr12SharedLearningProfileV1) and type(reward_ledger) is Cr12TeamRewardLedgerV1,
                 "backend_contract", "Exact CR12 profile and canonical reward ledger required")
        _require(reward_ledger.max_transitions == profile.collector_capacity,
                 "backend_capacity", "Reward journal and collector must share the same bound")
        self.profile, self.reward_ledger = profile, reward_ledger
        self._validated_rewards = []
        self._journal = None

    @property
    def validated_rewards(self):
        return tuple(self._validated_rewards)

    def validate_harl_step(self, step):
        """Called by the route after terminal attachment, BEFORE collector read."""
        _require(type(step) is tuple and len(step) == 6, "learning_step", "Canonical six-tuple required")
        receipts = self.reward_ledger.receipts
        _require(not self.reward_ledger.poisoned and len(receipts) == len(self._validated_rewards) + 1,
                 "reward_step_count", "Exactly one new complete authority reward must precede each collector insert")
        reward = receipts[-1]
        actual = validate_cr12_team_rewards_v1(step[2], device=reward.device)
        _require(torch.equal(actual, reward.rewards), "reward_authority_binding", "Step reward must equal this exact authority receipt")
        dones = step[3]
        _require(type(dones) is torch.Tensor and dones.dtype is torch.bool
                 and tuple(dones.shape) == (1, 2)
                 and torch.equal(dones, (reward.result.termination_reason != int(TerminationReason.NONE))[:, None].expand(1, 2)),
                 "reward_done_binding", "Collector done must match the reward authority transition")
        self._validated_rewards.append(reward)


def _digest_tensor(digest, label, tensor):
    _require(type(tensor) is torch.Tensor and not tensor.requires_grad,
             "journal_tensor", f"{label} must be detached canonical tensor data")
    _require(not tensor.is_floating_point() or bool(torch.isfinite(tensor).all()),
             "journal_nonfinite", f"{label} contains nonfinite data")
    value = tensor.detach().cpu().contiguous()
    digest.update(f"{label}:{tuple(value.shape)}:{value.dtype}:".encode())
    digest.update(value.numpy().tobytes())


def _learning_state_digest(route):
    """Read-only frozen weights, gradients, optimizer and ValueNorm fingerprint.

Synthetic actors need no learned module; reviewed readiness separately requires
the real model contract. This never evaluates a policy or updates statistics.
"""
    digest = hashlib.sha256()

    def add(label, value):
        if type(value) is torch.Tensor:
            _digest_tensor(digest, label, value.detach())
        elif isinstance(value, dict):
            for key in sorted(value, key=str):
                add(f"{label}.{key}", value[key])
        elif isinstance(value, (tuple, list)):
            for index, item in enumerate(value):
                add(f"{label}.{index}", item)
        else:
            digest.update(f"{label}:{value!r}".encode())

    for label, owner, module_name, optimizer_name in (
        *((f"actor{index}", actor, "actor", "actor_optimizer") for index, actor in enumerate(route.actors)),
        ("critic", route.critic, "critic", "critic_optimizer"),
        ("valuenorm", route.value_normalizer_v1, "", ""),
    ):
        model = owner if isinstance(owner, torch.nn.Module) else getattr(owner, module_name, None)
        if isinstance(model, torch.nn.Module):
            add(label + ".state", dict(model.state_dict()))
            for name, parameter in model.named_parameters():
                add(label + ".grad." + name, parameter.grad)
        optimizer = getattr(owner, optimizer_name, None)
        if optimizer is not None:
            add(label + ".optimizer", optimizer.state_dict())
    return digest.hexdigest()


def _slot_digest(route, receipt, event_batch):
    """Small persistent digest, no duplicate tensor inventory or Camera arrays.

The source storage retains numeric tensors. Exact immutable canonical objects
remain in the route and journal. Rechecking catches mutable HARL buffer aliases.
"""
    digest = hashlib.sha256()
    slot = receipt.transition_slot
    envelope, bundle, next_bundle = receipt.proposal_envelope, receipt.decision_bundle, receipt.next_decision_bundle
    envelope.validate_decision_bundle(bundle)
    for name in ("action_ids", "action_logprobs", "decision_valid_mask", "next_rnn_states"):
        _digest_tensor(digest, "envelope." + name, getattr(envelope, name))
    for agent, storage in enumerate(route.actor_storages):
        _require(storage.decision_bundle_refs[slot] is bundle
                 and storage.decision_bundle_refs[slot+1] is next_bundle,
                 "journal_bundle_identity", "Actor slots must retain the original current/next decision objects")
        for name in ("obs", "available_actions", "decision_valid_masks", "active_masks"):
            _digest_tensor(digest, f"actor{agent}.{name}", getattr(storage, name)[slot:slot+2])
        for name in ("action_ids", "action_logprobs"):
            _digest_tensor(digest, f"actor{agent}.{name}", getattr(storage, name)[slot])
    for offset in (0, 1):
        rnn, masks = route.prefix_actor_state_v1(state_slot=slot+offset)
        _digest_tensor(digest, f"actor_rnn.{offset}", rnn)
        _digest_tensor(digest, f"actor_masks.{offset}", masks)
    buffer = route.critic_buffer
    for name in ("share_obs", "rnn_states_critic", "masks", "bad_masks"):
        _digest_tensor(digest, "critic."+name, getattr(buffer, name)[slot:slot+2])
    for name in ("value_preds", "rewards", "termination_reason", "timeout_bootstrap_masks", "timeout_bootstrap_value_preds"):
        _digest_tensor(digest, "critic."+name, getattr(buffer, name)[slot])
    for name in bundle.evidence_snapshot.scale_contract["ordered_agent_names"]:
        _digest_tensor(digest, f"step.obs.{name}", receipt.harl_step_result[0][name])
    for index in (1, 2, 3, 5):
        _digest_tensor(digest, f"step[{index}]", receipt.harl_step_result[index])
    for name in ("termination_reason", "timeout_bootstrap_masks", "timeout_bootstrap_value_preds"):
        _digest_tensor(digest, "event."+name, getattr(event_batch, name))
    _digest_tensor(digest, "effective", receipt.facade_result.admitted_effective_assignment)
    return digest.hexdigest()


@dataclass(frozen=True, slots=True, eq=False)
class Cr12CommittedPrefixEntryV1:
    receipt: EventDormantLearnedStepReceiptV2 = field(repr=False)
    event_batch: EventTerminalCriticEvaluationBatchV2 = field(repr=False)
    reward_receipt: Cr12TeamRewardReceiptV1 = field(repr=False)
    tensor_digest: str


@dataclass(frozen=True, slots=True, eq=False)
class Cr12PrefixSealCertificateV1:
    source_route: EventDormantLearnedPolicyRouteV2 = field(repr=False)
    target_route: EventDormantLearnedPolicyRouteV2 = field(repr=False)
    entries: tuple[Cr12CommittedPrefixEntryV1, ...] = field(repr=False)
    profile: Cr12LearningProfileV1
    profile_fingerprint: str
    counter_evidence: Cr12LearningCounterEvidenceV1
    boundary: Cr12SealBoundaryEvidenceV1
    effective_length: int
    completed_episodes: int
    learning_state_digest: str
    _journal: object = field(repr=False)
    _seal_token: object = field(repr=False)
    contract_version: str = PREFIX_SEAL_CONTRACT_VERSION

    @property
    def source_kind(self):
        return self.boundary.source_kind

    def validate_execution_boundary_v1(self):
        """Recheck retained physical identity/counts before or after an update.

        This deliberately does not compare learner parameters or consumed storage:
        those change in the reviewed transaction. It preserves the exact resource
        and real-collection checks also used by the pre-update preflight.
        """
        _require(self.source_route.prefix_ownership_state == "SEALED_TRANSFERRED"
                 and not self.source_route.poisoned and not self.target_route.poisoned,
                 "certificate_owner", "A retired source and healthy exact target are required")
        self.target_route._current_decision_validator(self.target_route.current_decision_bundle)
        boundary = self._journal._boundary_supplier()
        _require(type(boundary) is Cr12SealBoundaryEvidenceV1 and boundary.source_kind == self.source_kind,
                 "certificate_boundary", "Current resource witness source must match the sealed batch")
        boundary.validate(ledger=self._journal.backend.reward_ledger,
            publication_identity=self.target_route.current_decision_bundle.evidence_identity.p2_publication_identity)
        current_counts = self._journal._counters_supplier()
        _require(current_counts == replace(self.counter_evidence, storage_imports=0),
                 "certificate_counters", "Real collection counters changed after seal")
        return boundary, current_counts

    def preflight_reviewed_update(self, *, actors, critic, live_value_normalizer, algo_args):
        """No forward/returns/mutation; uses real counters, never an import reset."""
        from .assignment_event_training_real_isaac_adapter import preflight_real_isaac_single_transaction_v1
        self.validate_execution_boundary_v1()
        _require(self.profile.fingerprint == self.profile_fingerprint, "certificate_profile", "Sealed profile changed")
        _require(_learning_state_digest(self.target_route) == self.learning_state_digest,
                 "learning_state_changed", "Weights, optimizer or ValueNorm changed since collection began")
        _require(type(algo_args) is dict and algo_args.get("algo") == self.profile.algo_args()
                 and algo_args.get("train") == self.profile.train_args(self.effective_length),
                 "certificate_config", "Reviewed inputs must use the exact sealed learning candidate and actual T_eff")
        buffer = self.target_route.critic_buffer
        _require(buffer.gamma == .999 and buffer.gae_lambda == 1. and buffer.use_gae
                 and buffer.use_proper_time_limits and live_value_normalizer is not None,
                 "certificate_returns_config", "Actual buffer and live ValueNorm must match the sealed candidate")
        self.profile.validate_live_models(actors=actors, critic=critic,
            live_value_normalizer=live_value_normalizer)
        for entry in self.entries:
            _require(_slot_digest(self.target_route, entry.receipt, entry.event_batch) == entry.tensor_digest,
                     "sealed_data_changed", "Target data changed after exact transfer")
        self.counter_evidence.validate(profile=self.profile, effective_length=self.effective_length,
            completed_episodes=self.completed_episodes, transferred=True)
        return preflight_real_isaac_single_transaction_v1(
            route=self.target_route, actors=actors, critic=critic,
            live_value_normalizer=live_value_normalizer, algo_args=algo_args,
            real_environment_resets=self.counter_evidence.admitted_resets,
            real_rollout_steps=self.counter_evidence.business_transitions)

    def acquire_reviewed_execution_permit(self, *, actors, critic, live_value_normalizer, algo_args, dry_run=True):
        """One permit after all current checks; CPU witnesses can only dry-run.

The non-dry branch is used only by an explicitly authorized real binding.
The caller still supplies the original reviewed transaction evidence/plan.
"""
        _require(type(dry_run) is bool and (dry_run or self.source_kind == "cr12_runtime"),
                 "cpu_execution_permit", "CPU synthetic evidence cannot authorize a real optimizer transaction")
        self.preflight_reviewed_update(actors=actors, critic=critic,
            live_value_normalizer=live_value_normalizer, algo_args=algo_args)
        return self.target_route.acquire_reviewed_update_permit_v1(seal_token=self._seal_token, dry_run=dry_run)

    def acquire_mock_execution_permit(self, **kwargs):
        return self.acquire_reviewed_execution_permit(**kwargs, dry_run=True)


class Cr12CommittedPrefixJournalV1:
    """One bounded online route, one journal, one exact transfer, no resampling."""
    def __init__(self, *, route, backend, boundary_supplier, counters_supplier):
        _require(type(route) is EventDormantLearnedPolicyRouteV2 and type(backend) is Cr12LearningBackendV1,
                 "journal_contract", "Canonical route and explicit learning backend required")
        _require(backend._journal is None and len(route.committed_prefix_entries) == 0,
                 "journal_origin", "Journal must attach once, before the first online collect")
        _require(route.episode_length == backend.profile.collector_capacity,
                 "journal_capacity", "Online route length must equal explicit capacity")
        _require(callable(boundary_supplier) and callable(counters_supplier), "journal_supplier", "Live witnesses required")
        self.route, self.backend = route, backend
        self._boundary_supplier, self._counters_supplier = boundary_supplier, counters_supplier
        self._entries = []
        self._state = "COLLECTING"
        self._profile_fingerprint = backend.profile.fingerprint
        self._learning_state_digest = _learning_state_digest(route)
        backend._journal = self

    @property
    def entries(self):
        return tuple(self._entries)

    @property
    def state(self):
        return self._state

    def _validate_profile_bundle(self, bundle):
        identity = bundle.evidence_identity
        _require((identity.num_envs, identity.M, identity.N) == (1, 2, 4), "prefix_domain", "Expected fixed E1/M2/N4")
        descriptor = build_assignment_event_profile_schema_v2_descriptor(scale_contract=bundle.evidence_snapshot.scale_contract)
        self.backend.profile.validate_schema(descriptor)
        _require(tuple(bundle.evidence_snapshot.actor_obs.shape) == (1, 2, 145)
                 and tuple(bundle.evidence_snapshot.runner_share_obs.shape) == (1, 2, 143)
                 and tuple(bundle.runner_available_actions.shape) == (1, 2, 5),
                 "prefix_schema", "Actor/critic/action projections must preserve v2")

    def _check_collect_slot(self):
        _require(self._state == "COLLECTING", "journal_state", "A sealed or failed journal cannot collect")
        slot = len(self._entries)
        _require(slot < self.backend.profile.collector_capacity, "journal_full", "No sampling beyond bounded capacity")
        _require(len(self.route.committed_prefix_entries) == slot, "journal_hole", "All source steps must commit through this journal")
        self._validate_profile_bundle(self.route.current_decision_bundle)
        return slot

    def begin_collect_step(self):
        self._check_collect_slot()
        try:
            return self.route.begin_collect_step()
        except Exception:
            self._state = "FAILED_CLOSED"
            self.route.freeze_prefix_transfer_v1("CR12 journal begin failed")
            raise

    def complete_collect_step(self, facade_result):
        slot = self._check_collect_slot()
        try:
            return self._record_receipt(slot, self.route.complete_collect_step(facade_result))
        except Exception:
            self._state = "FAILED_CLOSED"
            self.route.freeze_prefix_transfer_v1("CR12 journal complete failed")
            raise

    def collect_step(self):
        slot = self._check_collect_slot()
        try:
            return self._record_receipt(slot, self.route.collect_step())
        except Exception:
            self._state = "FAILED_CLOSED"
            self.route.freeze_prefix_transfer_v1("CR12 journal collect failed")
            raise

    def _record_receipt(self, slot, receipt):
        try:
            entries = self.route.committed_prefix_entries
            _require(len(entries) == slot+1 and entries[-1][0] is receipt and receipt.transition_slot == slot,
                     "journal_commit", "Only an actual successful canonical collect_step may commit")
            event_batch = entries[-1][1]
            rewards = self.backend.validated_rewards
            _require(len(rewards) == slot+1 and rewards[-1] is self.backend.reward_ledger.receipts[-1],
                     "precollector_reward_gate", "CR12 reward must have passed the explicit pre-collector gate")
            reward = rewards[-1]
            _require(receipt.facade_result.admitted_publication is reward.admitted_publication,
                     "reward_facade_identity", "Reward and physical facade must use the same admitted P2 object")
            expectation = event_batch.correlation.expectation
            _require(expectation.expected_key(0).value == reward.transition_key,
                     "reward_transition_identity", "Reward and collector terminal expectation must name the same transition")
            history = receipt.facade_result.terminal_historical_payload
            if history:
                _require(len(history) == 1 and history[0].facts_consume_token == reward.facts_consume_token
                         and history[0].authority_receipt_id == reward.authority_receipt_id
                         and (history[0].env_id, history[0].episode_generation, history[0].transition_generation)
                             == reward.transition_key
                         and torch.equal(history[0].completed_tasks, reward.result.completed_tasks[0]),
                         "reward_history_identity", "Copied terminal history must preserve this reward authority receipt")
            else:
                _require(receipt.facade_result.current_publication.result is reward.result,
                         "reward_result_identity", "Nonterminal facade must retain this exact authority result")
            if self._entries:
                _require(self._entries[-1].receipt.next_decision_bundle is receipt.decision_bundle,
                         "prefix_identity_chain", "Route-retained next/current bundle identity must be continuous")
            if receipt.next_decision_bundle is not None:
                self._validate_profile_bundle(receipt.next_decision_bundle)
            else:
                _require(bool(receipt.facade_result.current_publication.truncated.all()) and bool(history),
                         "terminal_tail", "Absent next decision requires a committed stopped terminal")
            digest = _slot_digest(self.route, receipt, event_batch)
            self._entries.append(Cr12CommittedPrefixEntryV1(receipt, event_batch, reward, digest))
            if receipt.next_decision_bundle is None:
                # This C1 endpoint records history only. Resume/reset and a
                # fixed-K training driver belong to the later integration.
                self._state = "TERMINAL_COMMITTED"
            return receipt
        except Exception:
            self._state = "FAILED_CLOSED"
            self.route.freeze_prefix_transfer_v1("CR12 journal collect/commit failed")
            raise

    def seal_completed_prefix(self):
        _require(self._state == "COLLECTING", "journal_state", "Only an untransferred source can seal")
        length = len(self._entries)
        profile, ledger = self.backend.profile, self.backend.reward_ledger
        _require(0 < length <= profile.collector_capacity, "seal_length", "A nonempty bounded prefix is required")
        _require(profile.fingerprint == self._profile_fingerprint, "seal_profile", "Collection profile cannot change")
        _require(_learning_state_digest(self.route) == self._learning_state_digest,
                 "learning_state_changed", "Weights, optimizer or ValueNorm changed during collection")
        canonical = self.route.committed_prefix_entries
        _require(len(canonical) == length == len(ledger.receipts) == len(self.backend.validated_rewards),
                 "seal_holes", "Route, reward and committed journal lengths must exactly agree")
        completed = 0
        for slot, entry in enumerate(self._entries):
            _require(canonical[slot][0] is entry.receipt and canonical[slot][1] is entry.event_batch
                     and entry.receipt.transition_slot == slot, "seal_commit_identity", "Exact successful source commit required")
            _require(_slot_digest(self.route, entry.receipt, entry.event_batch) == entry.tensor_digest,
                     "source_data_changed", "A retained source tensor was overwritten after commit")
            completed += int(entry.receipt.harl_step_result[3].all().item())
        final = self._entries[-1]
        history = final.receipt.facade_result.terminal_historical_payload
        reason = int(final.event_batch.termination_reason[0, 0])
        _require(bool(final.receipt.harl_step_result[3].all()) and len(history) == 1
                 and reason != int(TerminationReason.NONE)
                 and history[0].termination_reason == reason
                 and (history[0].env_id, history[0].episode_generation, history[0].transition_generation)
                     == final.reward_receipt.transition_key,
                 "seal_episode_boundary", "Seal requires the completed old episode and its exact copied/ACKed history")
        current = self.route.current_decision_bundle
        _require(current is final.receipt.next_decision_bundle, "seal_current_identity", "Final T+1 must remain the retained current bundle")
        _require(current.evidence_identity.episode_generations == (final.reward_receipt.episode_generation+1,),
                 "seal_rebuild", "Completed episode must be logically rebuilt before seal")
        self._validate_profile_bundle(current)
        boundary, counters = self._boundary_supplier(), self._counters_supplier()
        _require(type(boundary) is Cr12SealBoundaryEvidenceV1 and type(counters) is Cr12LearningCounterEvidenceV1,
                 "seal_witness_type", "Typed resource and count witnesses required")
        boundary.validate(ledger=ledger, publication_identity=current.evidence_identity.p2_publication_identity)
        counters.validate(profile=profile, effective_length=length, completed_episodes=completed)
        self._state = "SEALING"
        target = None
        token = object()
        try:
            target = self.route.import_completed_prefix_v1(
                receipts=tuple(entry.receipt for entry in self._entries),
                event_batches=tuple(entry.event_batch for entry in self._entries), seal_token=token)
            for entry in self._entries:
                _require(_slot_digest(target, entry.receipt, entry.event_batch) == entry.tensor_digest,
                         "transfer_equivalence", "Exact imported actor/critic numeric data must match every committed slot")
            transferred = replace(counters, storage_imports=length)
            transferred.validate(profile=profile, effective_length=length, completed_episodes=completed, transferred=True)
            certificate = Cr12PrefixSealCertificateV1(self.route, target, tuple(self._entries), profile,
                self._profile_fingerprint, transferred, boundary, length, completed, self._learning_state_digest, self, token)
            self._state = "SEALED_TRANSFERRED"
            return certificate
        except Exception:
            self._state = "FAILED_CLOSED"
            self.route.freeze_prefix_transfer_v1("CR12 exact transfer failed")
            if target is not None:
                target.freeze_prefix_transfer_v1("CR12 exact transfer postcheck failed")
            raise

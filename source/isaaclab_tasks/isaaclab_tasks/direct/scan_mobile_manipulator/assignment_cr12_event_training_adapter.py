"""One CR12 sealed runtime batch into the original reviewed update, no new math.

The real adapter owns returns, plan construction, mutation, rollover and S10.
This binding owns CR12 provenance, one-shot admission and the caller-side
progression boundary. It neither steps physics nor performs checkpoint I/O.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
import re

from .assignment_cr12_learning_contract import Cr12LearningContractError
from .assignment_cr12_learning_profile import Cr12SharedLearningProfileV1, SHARED_LEARNING_PROFILE_VERSION
from .assignment_cr12_rollout_seal import Cr12PrefixSealCertificateV1
from .assignment_event_training_evidence import B2RSourceDigestV1, canonical_digest_v1
from .assignment_event_training_real_isaac_adapter import (
    B2R5IRealTransactionEvidenceV1, execute_real_isaac_single_transaction_v1,
)
from .assignment_event_training_full_transaction import validate_quiescence_claim_v1
from .assignment_optimization_checkpoint import (
    OptimizationCheckpointRuntimeGuard, OptimizationProgressionState,
    OptimizationProgressionTracker,
)

PROFILE_NAME = "cr12_partitioned_m2n4_learning_l3_v1"
CLASSIFICATION = "CR12_LEARNING_L3_REAL_REVIEWED_UPDATE_PASS"


def _require(condition, code, message):
    if not condition:
        raise Cr12LearningContractError(code, message)


def _sources(value, label):
    if isinstance(value, Mapping):
        result = tuple(B2RSourceDigestV1(path, digest) for path, digest in sorted(value.items()))
    else:
        _require(type(value) is tuple, "training_sources", f"{label} requires a mapping or canonical tuple")
        result = value
    _require(bool(result) and all(type(item) is B2RSourceDigestV1 for item in result)
             and len({item.path for item in result}) == len(result),
             "training_sources", f"{label} requires unique canonical source records")
    return result


@dataclass(frozen=True, slots=True)
class Cr12ReviewedUpdateResultV1:
    transaction: B2R5IRealTransactionEvidenceV1
    binding_digest: str
    progression_before: OptimizationProgressionState
    progression_after: OptimizationProgressionState
    runtime_guard: object
    data_admission: object
    post_update_audit: object
    resource_boundary_unchanged: bool
    source_state: str
    target_state: str
    checkpoint_io: int = 0


class Cr12ReviewedUpdateBindingV1:
    """Single-use binding; CPU evidence can obtain only the explicit mock permit.

    Both validators are required assertions, optionally returning compact audit
    mappings. The post-update validator runs after canonical S10/ownership and
    before progression. All supplied observers keep the original signatures.
    """
    def __init__(self, *, certificate, actors: Sequence[object], critic,
                 live_value_normalizer, repository_head: str,
                 dirty_state_classification: str, repo_source_hashes,
                 installed_harl_source_hashes, update_id: str, order_seed: int,
                 data_admission_validator: Callable,
                 pre_mutation_observer: Callable,
                 post_update_validator: Callable,
                 factor_segment_observer: Callable | None = None,
                 critic_progress_observer: Callable | None = None,
                 post_failure_observer: Callable | None = None):
        _require(type(certificate) is Cr12PrefixSealCertificateV1,
                 "training_certificate", "A canonical in-memory seal certificate is required")
        _require(type(repository_head) is str and re.fullmatch(r"[0-9a-fA-F]{40}", repository_head) is not None,
                 "training_head", "A full repository HEAD identity is required")
        _require(all(type(value) is str and value.strip() for value in (dirty_state_classification, update_id)),
                 "training_identity", "Explicit dirty-state and unique update identity are required")
        _require(type(order_seed) is int and order_seed >= 0,
                 "training_order", "The actor order seed must be an explicit nonnegative integer")
        for name, callback in (("data_admission_validator", data_admission_validator),
                               ("pre_mutation_observer", pre_mutation_observer),
                               ("post_update_validator", post_update_validator)):
            _require(callable(callback), "training_callback", name + " is mandatory")
        for callback in (factor_segment_observer, critic_progress_observer, post_failure_observer):
            _require(callback is None or callable(callback), "training_callback", "Observer must be callable")
        self.certificate, self.actors, self.critic = certificate, tuple(actors), critic
        self.live_value_normalizer = live_value_normalizer
        self.repository_head, self.dirty_state_classification = repository_head, dirty_state_classification
        self.repo_source_hashes = _sources(repo_source_hashes, "repository")
        self.installed_harl_source_hashes = _sources(installed_harl_source_hashes, "installed HARL")
        self.update_id, self.order_seed = update_id, order_seed
        self.data_admission_validator = data_admission_validator
        self.pre_mutation_observer = pre_mutation_observer
        self.post_update_validator = post_update_validator
        self.factor_segment_observer = factor_segment_observer
        self.critic_progress_observer = critic_progress_observer
        self.post_failure_observer = post_failure_observer
        self._progression = OptimizationProgressionTracker(OptimizationProgressionState.after_update(0, 1))
        self._guard = OptimizationCheckpointRuntimeGuard()
        self._state = "READY"
        self._pre_mutation_payload = None
        self._result = None
        self._failure = None
        self._admission = None
        self._boundary = None
        self._execution_counts = {operation + suffix: 0 for operation in (
            "real_permit_acquire", "reviewed_transaction",
            "progression_record_completed_update", "guard_mark_update_complete")
            for suffix in ("_calls", "_returns")}
        self._evidence = self._derive_evidence()
        shared = type(certificate.profile) is Cr12SharedLearningProfileV1
        self.profile_name = SHARED_LEARNING_PROFILE_VERSION if shared else PROFILE_NAME
        self.backend_name = "MultiRobotLifecycleBridge" if shared else "CR12IntegrationHost"
        self.classification = "CR12_SHARED_HAPPO_REVIEWED_UPDATE_PASS" if shared else CLASSIFICATION
        self.binding_digest = canonical_digest_v1(dict(
            backend=self.backend_name, profile=self.profile_name,
            run_instance_id=certificate.boundary.run_instance_id, update_id=update_id,
            repository_head=repository_head, repo=self.repo_source_hashes,
            installed=self.installed_harl_source_hashes, order_seed=order_seed,
            profile_fingerprint=certificate.profile_fingerprint,
            learning_state_digest=certificate.learning_state_digest,
            real_counts=certificate.counter_evidence, evidence=self._evidence))

    @property
    def state(self):
        return self._state

    @property
    def progression_state(self):
        return self._progression.state

    @property
    def runtime_guard_snapshot(self):
        return self._guard.snapshot()

    @property
    def failure(self):
        return None if self._failure is None else dict(self._failure)

    @property
    def execution_counts(self):
        """Observed call entries and successful returns, including failed runs."""
        return dict(self._execution_counts)

    @property
    def algo_args(self):
        return dict(train=self.certificate.profile.train_args(self.certificate.effective_length),
                    algo=self.certificate.profile.algo_args())

    def _derive_evidence(self):
        cert = self.certificate
        entries = cert.entries
        return dict(
            precedence_resolution_evidence_digest=canonical_digest_v1(tuple(
                (entry.receipt.transition_slot, entry.reward_receipt.result.termination_reason,
                 entry.event_batch.termination_reason) for entry in entries)),
            terminal_correlation_evidence_digest=canonical_digest_v1(tuple(
                (entry.receipt.transition_slot, tuple((row.env_id, row.episode_generation,
                    row.transition_generation, row.authority_receipt_id, row.facts_consume_token)
                    for row in entry.receipt.facade_result.terminal_historical_payload)) for entry in entries)),
            timeout_critic_evidence_digest=canonical_digest_v1((
                cert.target_route.critic_buffer.termination_reason,
                cert.target_route.critic_buffer.timeout_bootstrap_masks,
                cert.target_route.critic_buffer.timeout_bootstrap_value_preds)),
            effective_assignment_evidence_digest=canonical_digest_v1(tuple(
                (entry.receipt.transition_slot, entry.receipt.proposal_envelope.action_ids,
                 entry.receipt.facade_result.admitted_effective_assignment) for entry in entries)),
            proposal_effective_authority_separate=True)

    def _boundary_now(self):
        actual = self.certificate.validate_execution_boundary_v1()
        if self._boundary is not None:
            _require(actual == self._boundary, "training_resources_changed",
                     "Physics counters or the retained CR12 resource boundary changed during update")
        return actual

    def preflight(self):
        _require(self._state == "READY", "training_once", "This binding no longer owns update preparation")
        cert, profile = self.certificate, self.certificate.profile
        if type(profile) is Cr12SharedLearningProfileV1:
            _require(profile.episode_count == cert.completed_episodes == 1,
                     "training_profile", "Only the single completed shared episode is admitted")
        else:
            _require((profile.episode_count, profile.collector_capacity, profile.process_transition_limit,
                      profile.episode_transition_limit, profile.control_decimation) == (8, 2048, 2048, 420, 12)
                     and cert.completed_episodes == 8, "training_profile", "Only the explicit complete L3 K8/T2048 batch is admitted")
        _require(cert.source_route.prefix_ownership_state == "SEALED_TRANSFERRED"
                 and cert.target_route.prefix_ownership_state == "SEALED_READY",
                 "training_owner", "Only a fresh exact target can prepare this update")
        _require(self._derive_evidence() == self._evidence, "training_evidence_changed", "Sealed evidence changed after binding")
        result = cert.preflight_reviewed_update(actors=self.actors, critic=self.critic,
            live_value_normalizer=self.live_value_normalizer, algo_args=self.algo_args)
        self._admission = self.data_admission_validator(cert)
        # A validator is not allowed to change the admitted learner or storage.
        cert.preflight_reviewed_update(actors=self.actors, critic=self.critic,
            live_value_normalizer=self.live_value_normalizer, algo_args=self.algo_args)
        self._boundary = self._boundary_now()
        return result

    def _reviewed_kwargs(self, permit):
        cert = self.certificate
        return dict(repository_head=self.repository_head,
            dirty_state_classification=self.dirty_state_classification,
            repo_source_hashes=self.repo_source_hashes,
            installed_harl_source_hashes=self.installed_harl_source_hashes,
            route=cert.target_route, actors=self.actors, critic=self.critic,
            live_value_normalizer=self.live_value_normalizer, algo_args=self.algo_args,
            environment_identity=self.backend_name + ":" + cert.boundary.run_instance_id,
            profile_name=self.profile_name, real_environment_resets=cert.counter_evidence.admitted_resets,
            real_rollout_steps=cert.counter_evidence.business_transitions,
            **self._evidence, update_id=self.update_id, order_seed=self.order_seed,
            classification=self.classification, prefix_update_permit=permit,
            pre_mutation_observer=self._before_mutation,
            factor_segment_observer=self.factor_segment_observer,
            critic_progress_observer=self.critic_progress_observer,
            post_failure_observer=self.post_failure_observer)

    def _before_mutation(self, payload):
        _require(self._state == "RUNNING" and self._pre_mutation_payload is None,
                 "training_plan_once", "The original plan must arrive once before mutation")
        _require(payload["event_return_compute_count"] == 1
                 and payload["durable_before_first_actor_optimizer_step"] is True
                 and payload["actor_optimizer_steps_before_emit"] == 0
                 and payload["critic_optimizer_steps_before_emit"] == 0
                 and payload["live_valuenorm_updates_before_emit"] == 0,
                 "training_mutation_order", "Original returns/plan/zero-mutation order is required")
        self._boundary_now()
        self.pre_mutation_observer(payload)
        self._boundary_now()
        self._pre_mutation_payload = dict(payload)

    def _validate_completed_transaction(self, transaction):
        _require(type(transaction) is B2R5IRealTransactionEvidenceV1,
                 "training_result", "Original canonical reviewed transaction evidence required")
        plan, cert = self._pre_mutation_payload, self.certificate
        _require(plan is not None, "training_plan", "Missing pre-mutation immutable-plan evidence")
        validate_quiescence_claim_v1(transaction.r5_transaction.quiescence_evidence)
        counts = dict(transaction.exact_execution_counts)
        _require(transaction.r5_transaction.transaction_success
                 and transaction.next_rollout_ready is False
                 and cert.source_route.prefix_ownership_state == "SEALED_TRANSFERRED"
                 and cert.target_route.prefix_ownership_state == "UPDATE_CONSUMED"
                 and not cert.target_route.poisoned,
                 "training_completion", "Canonical S10 and one-use imported ownership must complete")
        expected = {
            "actor_backward_by_actor": tuple(n for _, n in plan["expected_actor_backward"]),
            "actor_optimizer_step_by_actor": tuple(n for _, n in plan["expected_actor_optimizer_step"]),
            "critic_backward": plan["expected_critic_backward"],
            "critic_optimizer_step": plan["expected_critic_optimizer_step"],
            "live_valuenorm_update": plan["expected_live_valuenorm_update"],
            "successful_real_full_learner_transactions": 1, "s10_entries": 1,
        }
        _require(all(counts.get(key) == value for key, value in expected.items())
                 and transaction.real_audit.event_return_compute_count == 1,
                 "training_counts", "Actual update counts must match this immutable plan, not historical constants")
        _require(transaction.checkpoint_weight_io == transaction.training_campaigns
                 == transaction.evaluation_playback == transaction.public_route_activations == 0,
                 "training_scope", "No checkpoint, campaign, playback or public activation is admitted")

    def execute_once(self):
        _require(self._state == "READY", "training_once", "This batch cannot execute twice")
        _require(self.certificate.source_kind == "cr12_runtime",
                 "training_runtime", "CPU/mock witnesses cannot authorize the real transaction")
        before = self._progression.state
        try:
            self.preflight()
            self._execution_counts["real_permit_acquire_calls"] += 1
            permit = self.certificate.acquire_reviewed_execution_permit(
                actors=self.actors, critic=self.critic, live_value_normalizer=self.live_value_normalizer,
                algo_args=self.algo_args, dry_run=False)
            self._execution_counts["real_permit_acquire_returns"] += 1
            self._state = "RUNNING"
            self._guard.mark_rollout_or_update_started()
            reviewed_kwargs = self._reviewed_kwargs(permit)
            self._execution_counts["reviewed_transaction_calls"] += 1
            transaction = execute_real_isaac_single_transaction_v1(**reviewed_kwargs)
            self._execution_counts["reviewed_transaction_returns"] += 1
            self._validate_completed_transaction(transaction)
            self._boundary_now()
            audit = self.post_update_validator(transaction)
            self._boundary_now()
            _require(self._progression.state == before, "training_progression", "Progression advanced before complete audit")
            self._execution_counts["progression_record_completed_update_calls"] += 1
            after = self._progression.record_completed_update()
            self._execution_counts["progression_record_completed_update_returns"] += 1
            self._execution_counts["guard_mark_update_complete_calls"] += 1
            self._guard.mark_update_complete()
            self._execution_counts["guard_mark_update_complete_returns"] += 1
            self._state = "COMPLETE"
            self._result = Cr12ReviewedUpdateResultV1(transaction, self.binding_digest, before, after,
                self._guard.snapshot(), self._admission, audit, True,
                self.certificate.source_route.prefix_ownership_state,
                self.certificate.target_route.prefix_ownership_state)
            return self._result
        except BaseException as exc:
            self._state = "FAILED"
            self._guard.mark_update_failed()
            self._failure = dict(type=type(exc).__name__, message=str(exc),
                progression=self._progression.state.to_mapping(),
                execution_counts=self.execution_counts,
                target_state=self.certificate.target_route.prefix_ownership_state)
            self.certificate.target_route.freeze_prefix_transfer_v1("CR12 reviewed binding failed: " + type(exc).__name__)
            raise

    def acquire_mock_permit_v1(self, mock_consumer=None):
        """CPU-only contract probe: no real executor, ownership consumption or S10.

        A test may explicitly inspect the derived kwargs via a fake consumer.
        Its output is only mock evidence and never advances real progression.
        The canonical dry-run permit cannot be consumed by the real adapter.
        """
        _require(self._state == "READY" and self.certificate.source_kind == "cpu_synthetic"
                 and str(self.certificate.target_route.critic_buffer.share_obs.device) == "cpu",
                 "training_mock", "Mock execution is confined to a fresh CPU synthetic certificate")
        _require(mock_consumer is None or callable(mock_consumer), "training_mock", "Mock consumer must be callable")
        self.preflight()
        permit = self.certificate.acquire_mock_execution_permit(actors=self.actors, critic=self.critic,
            live_value_normalizer=self.live_value_normalizer, algo_args=self.algo_args)
        self._state = "MOCK_PERMITTED"
        if mock_consumer is not None:
            mock_consumer(self._reviewed_kwargs(permit))
        _require(self._progression.state.completed_update_index == 0,
                 "training_mock", "Mock evidence cannot advance real progression")
        return permit

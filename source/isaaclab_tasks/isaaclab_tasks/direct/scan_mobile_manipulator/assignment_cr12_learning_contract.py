"""Explicit CR12 learning reward; no changes to the zero-reward evaluation host.

The retained domain is the authority source. Capture an admission before its
physical finalization, and consume the exact current outcome BEFORE logical
rebuild. A receipt is historical evidence, not another source of completion.
Ticks are supplied by the backend owner; this contract does not certify PhysX.
Only a successful full collect_step may put its receipt into a learning journal.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

import torch

from .assignment_event_contract import LifecycleEventType
from .assignment_event_profile_runtime_domain import (
    _EnvironmentPhysicalTransitionOutcome, _EventProfileLifecycleCurrentReadPort,
)
from .assignment_initial_claim_runtime import _EventRuntimeCurrentPublication
from .assignment_lifecycle_transition_contract import LifecycleTransitionResult, TaskLifecycleState


REWARD_CONTRACT_VERSION = "cr12_team_completion_time_v1"
TIME_COST_PER_SECOND = .004


class Cr12LearningContractError(ValueError):
    def __init__(self, code, message):
        self.failure_code = code
        super().__init__(f"{code}: {message}")


def _require(condition, code, message):
    if not condition:
        raise Cr12LearningContractError(code, message)


def _integer(value, name, minimum=0):
    _require(type(value) is int and value >= minimum, "integer", f"{name} must be an exact integer >= {minimum}")
    return value


def validate_cr12_team_rewards_v1(rewards, *, device, num_robots=2):
    """Validate one team reward broadcast to actual robots, not M reward slots.

    The default preserves existing M2 callers. Other callers must supply the
    retained actual domain's cardinality, never the policy capacity.
    """
    _integer(num_robots, "num_robots", 1)
    _require(type(rewards) is torch.Tensor, "reward_type", "A torch.Tensor is required")
    _require(tuple(rewards.shape) == (1, num_robots, 1), "reward_shape", "Expected E1/actual-M team reward")
    _require(rewards.dtype == torch.float32 and rewards.device == torch.device(device),
             "reward_dtype_device", "Expected float32 on the retained domain device")
    _require(not rewards.requires_grad and bool(torch.isfinite(rewards).all()),
             "reward_finite", "Reward must be finite and detached")
    _require(torch.equal(rewards, rewards[:, :1].expand_as(rewards)), "team_reward", "All robots must receive exactly the same reward")
    return rewards.detach().clone().contiguous()


@dataclass(frozen=True, slots=True, eq=False)
class Cr12RewardStepAdmissionV1:
    run_instance_id: str
    domain_identity: object = field(repr=False)
    admitted_publication: object = field(repr=False)
    physics_step_before: int
    _issuer: object = field(repr=False)


@dataclass(frozen=True, slots=True, eq=False)
class Cr12TeamRewardReceiptV1:
    """Small immutable reward evidence; authority objects remain exact references."""
    run_instance_id: str
    domain_identity: object = field(repr=False)
    env_id: int
    episode_generation: int
    transition_generation: int
    facts_consume_token: int
    authority_receipt_id: int
    completed_task_owners: tuple[tuple[int, int], ...]
    physics_step_before: int
    physics_step_after: int
    delta_seconds: float
    team_reward: float
    device: torch.device
    result: LifecycleTransitionResult = field(repr=False)
    admitted_publication: object = field(repr=False)
    _issuer: object = field(repr=False)
    contract_version: str = REWARD_CONTRACT_VERSION

    @property
    def delta_completion(self):
        return len(self.completed_task_owners)

    @property
    def transition_key(self):
        return self.env_id, self.episode_generation, self.transition_generation

    @property
    def rewards(self):
        return validate_cr12_team_rewards_v1(
            torch.full((1, self.result.num_robots, 1), self.team_reward, dtype=torch.float32, device=self.device),
            device=self.device, num_robots=self.result.num_robots)


class Cr12TeamRewardLedgerV1:
    """Bounded, exactly-once reward consumption within one real retained domain.

The ledger must be created before the first business transition. It neither
ACKs terminal history nor resets the domain. Abnormal steps poison this reward
run; earlier receipts remain readable but cannot authorize a learning batch.
"""
    def __init__(self, *, run_instance_id, current_read_port, physics_dt_seconds=1/120,
                 control_decimation=12, max_transitions=2048):
        _require(type(run_instance_id) is str and bool(run_instance_id.strip()), "run_identity", "Nonempty run identity required")
        _require(type(current_read_port) is _EventProfileLifecycleCurrentReadPort,
                 "domain_port", "A canonical retained current-read port is required")
        _require(type(physics_dt_seconds) in (float, int) and math.isfinite(physics_dt_seconds)
                 and physics_dt_seconds > 0, "physics_dt", "Positive finite physical dt required")
        _integer(control_decimation, "control_decimation", 1)
        _require(control_decimation == 12 and math.isclose(physics_dt_seconds, 1/120, rel_tol=0., abs_tol=1e-15),
                 "timebase", "This CR12 v1 contract is D12/dt1/120")
        _integer(max_transitions, "max_transitions", 1)
        self.run_instance_id, self.domain_identity = run_instance_id, current_read_port.domain_identity
        # Construction can precede the first reset/publication. Bind scale from
        # this retained domain's first admission, not its opaque identity token.
        self.num_robots = self.num_tasks = None
        self._port, self._issuer = current_read_port, object()
        self.physics_dt_seconds, self.control_decimation = float(physics_dt_seconds), control_decimation
        self.max_transitions = max_transitions
        self._active = None
        self._receipts = []
        self._completed = set()
        self._consumed = set()
        self._poisoned = False
        self._abort = None

    @property
    def receipts(self):
        return tuple(self._receipts)

    @property
    def poisoned(self):
        return self._poisoned

    @property
    def abort_evidence(self):
        return self._abort

    def _publication(self, publication):
        _require(type(publication) is _EventRuntimeCurrentPublication,
                 "publication_type", "Canonical publication required")
        _require(publication.publication_identity._domain_identity is self.domain_identity,
                 "domain_identity", "Publication belongs to another retained domain")
        state = publication.lifecycle_state
        _require(state.task_state.shape[0] == state.robot_state.shape[0] == 1
                 and publication.env_id.tolist() == [0], "fixed_cardinality", "CR12 reward requires E1/env_id=0")
        if self.num_robots is None:
            self.num_robots, self.num_tasks = state.robot_state.shape[1], state.task_state.shape[1]
        _require(tuple(state.task_state.shape) == (1, self.num_tasks)
                 and tuple(state.robot_state.shape) == (1, self.num_robots)
                 and publication.env_id.tolist() == [0], "fixed_cardinality", "Expected retained actual M/N with env_id=0")

    def begin_transition(self, *, admitted_publication, physics_step_before):
        _require(not self._poisoned and self._active is None, "ledger_state", "No active or aborted reward transition allowed")
        _require(len(self._receipts) < self.max_transitions, "reward_capacity", "Reward journal capacity exhausted")
        _integer(physics_step_before, "physics_step_before")
        self._publication(admitted_publication)
        _require(self._port.read_current() is admitted_publication, "admitted_publication", "Admission must capture the current pre-finalization P2")
        if self._receipts:
            last = self._receipts[-1]
            episode = int(admitted_publication.episode_generation[0])
            transition = int(admitted_publication.transition_generation[0])
            _require(physics_step_before == last.physics_step_after, "tick_continuity", "Business ticks cannot skip or rewind across rebuild")
            _require(transition == last.transition_generation and episode in (last.episode_generation, last.episode_generation+1),
                     "generation_continuity", "No omitted transition or episode is allowed")
        admission = Cr12RewardStepAdmissionV1(self.run_instance_id, self.domain_identity,
            admitted_publication, physics_step_before, self._issuer)
        self._active = admission
        return admission

    def abort_transition(self, *, admission, physics_step_after, reason):
        _require(admission is self._active and admission is not None, "admission_identity", "Abort requires this live admission")
        _integer(physics_step_after, "physics_step_after")
        _require(physics_step_after >= admission.physics_step_before and type(reason) is str and bool(reason),
                 "abort_evidence", "Abort requires nonnegative actual ticks and a reason")
        self._abort = (admission.physics_step_before, physics_step_after, reason)
        self._poisoned, self._active = True, None

    def complete_transition(self, *, admission, outcome, physics_step_after, status="complete"):
        _require(not self._poisoned, "ledger_poisoned", "An aborted reward run cannot produce normal slots")
        _require(type(admission) is Cr12RewardStepAdmissionV1 and admission is self._active
                 and admission._issuer is self._issuer, "admission_identity", "Admission was already consumed or is foreign")
        if status != "complete":
            self.abort_transition(admission=admission, physics_step_after=physics_step_after, reason=str(status))
            raise Cr12LearningContractError("incomplete_transition", "Partial/unsafe/admission abort cannot create a reward slot")
        _integer(physics_step_after, "physics_step_after")
        _require(physics_step_after-admission.physics_step_before == self.control_decimation,
                 "tick_span", "A reward slot requires exactly one complete business block")
        _require(type(outcome) is _EnvironmentPhysicalTransitionOutcome,
                 "outcome_type", "A history DTO, camera state or arbitrary result is not a current domain outcome")
        current = self._port.read_current()
        self._publication(current)
        result = outcome.result
        _require(type(result) is LifecycleTransitionResult, "result_type", "Canonical authority result required")
        result.validate_finalized()
        _require(current.result is result and current.lifecycle_view is outcome.published_view,
                 "authority_source", "Consume the exact retained domain authority publication before rebuild")
        old = admission.admitted_publication
        _require((result.num_envs, result.num_robots, result.num_tasks) == (1, self.num_robots, self.num_tasks)
                 and torch.equal(result.env_id, old.env_id)
                 and torch.equal(result.episode_generation, old.episode_generation)
                 and torch.equal(result.transition_generation, old.transition_generation+1),
                 "result_generation", "Outcome must advance this admitted episode by one authority transition")
        env, episode, transition = (int(v[0]) for v in
            (result.env_id, result.episode_generation, result.transition_generation))
        token, receipt_id = int(result.facts_consume_token[0]), int(result.authority_receipt_id[0])
        consume_key = (env, episode, transition, token, receipt_id)
        _require(consume_key not in self._consumed, "duplicate_receipt", "An authority transition cannot be rewarded twice")
        completed = result.completed_tasks
        old_state = old.lifecycle_state
        signals = outcome.completion_signals
        _require(tuple(signals.shape) == (1, self.num_robots, self.num_tasks) and signals.dtype == torch.bool
                 and torch.equal(signals.any(dim=1), completed) and bool((signals.sum(dim=1) <= 1).all()),
                 "completion_facts", "Completion signals must exactly match the authority's new completed tasks")
        expected_events = {}
        for event in result.lifecycle_events:
            if event.event_type is LifecycleEventType.TASK_COMPLETED:
                _require(event.task_id not in expected_events, "duplicate_completion", "Repeated C event")
                expected_events[event.task_id] = event
        owners = []
        fresh_keys = []
        for task in completed[0].nonzero(as_tuple=False).flatten().tolist():
            owner = int(old_state.ownership[0, task])
            event = expected_events.get(task)
            _require(0 <= owner < self.num_robots and int(old_state.task_state[0, task]) in
                     (int(TaskLifecycleState.CLAIMED), int(TaskLifecycleState.NAVIGATING), int(TaskLifecycleState.ALIGNING))
                     and bool(signals[0, owner, task]) and int(result.updated_ownership[0, task]) == -1,
                     "completion_owner", "C must release the genuinely active admitted owner")
            _require(event is not None and event.robot_id == owner and event.env_id == env
                     and event.episode_generation == episode and event.transition_generation == transition
                     and event.facts_consume_token == token and event.authority_id is result.authority_id,
                     "completion_event", "Owner-qualified C event must belong to this consumed result")
            key = (env, episode, task)
            _require(key not in self._completed, "duplicate_completion", "An episode/task completion was already rewarded")
            owners.append((task, owner)); fresh_keys.append(key)
        _require(set(expected_events) == {task for task, _ in owners}, "completion_event", "C event/task sets differ")
        seconds = self.control_decimation*self.physics_dt_seconds
        reward = len(owners)-TIME_COST_PER_SECOND*seconds
        receipt = Cr12TeamRewardReceiptV1(self.run_instance_id, self.domain_identity, env, episode, transition,
            token, receipt_id, tuple(owners), admission.physics_step_before, physics_step_after,
            seconds, reward, result.device, result, old, self._issuer)
        validate_cr12_team_rewards_v1(receipt.rewards, device=result.device, num_robots=self.num_robots)
        # No consumption or completion mutation until every row has validated.
        self._completed.update(fresh_keys)
        self._consumed.add(consume_key)
        self._receipts.append(receipt)
        self._active = None
        return receipt

    def validate_receipt(self, receipt):
        _require(type(receipt) is Cr12TeamRewardReceiptV1 and receipt._issuer is self._issuer
                 and any(item is receipt for item in self._receipts), "reward_receipt", "Receipt is not an issued reward record")
        receipt.result.validate_finalized()
        return receipt

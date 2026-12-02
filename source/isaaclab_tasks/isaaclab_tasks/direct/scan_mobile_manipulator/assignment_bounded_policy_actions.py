"""R2 I2 mask lift, DVM-only inference, dual-raw receipt and actual resolver boundary.

No lifecycle rules, claims, collector, learner or physical runtime are implemented
here. Non-sampled capacity cells have raw=-1 and logprob=NaN, never fake NO_CLAIM.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import torch

from .assignment_bounded_policy_representation import BoundedPolicyObservation
from .assignment_bounded_policy_models import BoundedPolicyModels
from .assignment_event_policy_decision import EventPolicyDecisionBundle
from .assignment_event_proposal_adapter import EventProposalAdapter, EventProposalResolution
from .assignment_initial_claim_runtime import NO_CLAIM


BOUNDED_ACTION_CODEC_V1 = "bounded_policy_to_actual_action_codec_v1"


class BoundedPolicyActionError(ValueError):
    """Representation/action identity error; never a physical stop condition."""


def _require(ok, message):
    if not ok:
        raise BoundedPolicyActionError(message)


def _seal(cls, **values):
    result = object.__new__(cls)
    for name, value in values.items():
        object.__setattr__(result, name, value.detach().clone() if isinstance(value, torch.Tensor) else value)
    return result


def _copy_property(name):
    return property(lambda self: getattr(self, name).detach().clone())


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundedPolicyDecision:
    observation: BoundedPolicyObservation
    actual_decision: EventPolicyDecisionBundle
    _policy_action_mask: torch.Tensor = field(repr=False)
    _decision_valid_mask: torch.Tensor = field(repr=False)
    _proposal_present: torch.Tensor = field(repr=False)
    _forced_action_actual: torch.Tensor = field(repr=False)

    def __init__(self, *args, **kwargs):
        raise BoundedPolicyActionError("use lift_bounded_policy_decision")

    policy_action_mask = _copy_property("_policy_action_mask")
    decision_valid_mask = _copy_property("_decision_valid_mask")
    proposal_present = _copy_property("_proposal_present")
    forced_action_actual = _copy_property("_forced_action_actual")

    @property
    def robot_valid(self):
        return self.observation.robot_valid


def lift_bounded_policy_decision(*, observation: BoundedPolicyObservation,
                                 decision: EventPolicyDecisionBundle) -> BoundedPolicyDecision:
    _require(type(observation) is BoundedPolicyObservation and type(decision) is EventPolicyDecisionBundle,
             "exact R1 observation and I2 decision required")
    decision.validate_evidence_snapshot(observation.source_snapshot)
    M, N = observation.actual.M_actual, observation.actual.N_actual
    Mc, Nc = observation.capacity.M_max, observation.capacity.N_max
    source = decision.available_actions_bool
    E = source.shape[0]
    mask = source.new_zeros((E, Mc, Nc + 1))
    # R1 verifies the explicit prefix slot mapping; reuse its records, no sorting.
    for robot in observation.actual.robots:
        for task in observation.actual.tasks:
            mask[:, robot.slot, task.slot] = source[:, robot.actual_id, task.actual_id]
        mask[:, robot.slot, Nc] = source[:, robot.actual_id, N]
    dvm = torch.zeros((E, Mc, 1), dtype=torch.bool, device=source.device)
    present = torch.zeros_like(dvm)
    forced = torch.full((E, Mc, 1), -1, dtype=torch.int64, device=source.device)
    dvm[:, :M] = decision.decision_valid_mask
    present[:, :M] = decision.policy_proposal_present_mask
    forced[:, :M] = decision.forced_action_id
    _require(torch.equal(dvm, present), "I2 DVM/proposal eligibility mismatch")
    return _seal(BoundedPolicyDecision, observation=observation, actual_decision=decision,
                 _policy_action_mask=mask, _decision_valid_mask=dvm,
                 _proposal_present=present, _forced_action_actual=forced)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundedPolicySample:
    decision: BoundedPolicyDecision
    deterministic: bool
    _policy_raw_capacity: torch.Tensor = field(repr=False)
    _behavior_logprob: torch.Tensor = field(repr=False)
    _historical_capacity_mask: torch.Tensor = field(repr=False)
    _next_rnn_states: torch.Tensor = field(repr=False)

    def __init__(self, *args, **kwargs):
        raise BoundedPolicyActionError("use sample_bounded_policy_actions")

    policy_raw_capacity = _copy_property("_policy_raw_capacity")
    behavior_logprob = _copy_property("_behavior_logprob")
    historical_capacity_mask = _copy_property("_historical_capacity_mask")
    next_rnn_states = _copy_property("_next_rnn_states")


@torch.no_grad()
def sample_bounded_policy_actions(*, models: BoundedPolicyModels, decision: BoundedPolicyDecision,
                                  rnn_states: torch.Tensor, masks: torch.Tensor,
                                  deterministic: bool = False) -> BoundedPolicySample:
    _require(type(decision) is BoundedPolicyDecision, "bounded decision required")
    observation = decision.observation
    models.validate_observation(observation)
    obs, available, dvm = observation.actor_obs, decision.policy_action_mask, decision.decision_valid_mask
    E, Mc, _ = obs.shape
    _require(tuple(rnn_states.shape) == (E, Mc, *models.rnn_shape)
             and tuple(masks.shape) == (E, Mc, 1), "actor RNN/mask shape mismatch")
    _require(rnn_states.device == masks.device == obs.device
             and rnn_states.dtype == masks.dtype == torch.float32, "actor RNN/mask dtype/device mismatch")
    _require(type(deterministic) is bool, "deterministic must be bool")
    raw = torch.full((E, Mc, 1), -1, dtype=torch.int64, device=obs.device)
    logprob = torch.full((E, Mc, 1), torch.nan, dtype=torch.float32, device=obs.device)
    next_rnn = rnn_states.detach().clone()
    for slot, actor in enumerate(models.actors):
        rows = (dvm[:, slot, 0] & observation.robot_valid[:, slot]).nonzero(as_tuple=True)[0]
        if not rows.numel():
            continue  # Includes nonexistent robots and real forced-only rows.
        selected = available[rows, slot]
        _require(bool(selected.any(-1).all()), "DVM row has no legal policy action")
        action, probability, recurrent = actor.get_actions(
            obs[rows, slot], rnn_states[rows, slot], masks[rows, slot],
            available_actions=selected, deterministic=deterministic)
        _require(action.dtype == torch.int64 and tuple(action.shape) == (len(rows), 1),
                 "HARL discrete action tensor mismatch")
        _require(bool(((action >= 0) & (action <= observation.capacity.N_max)).all()),
                 "policy raw outside capacity")
        _require(bool(selected.gather(1, action).all()), "policy raw selected an illegal/padding action")
        _require(tuple(probability.shape) == (len(rows), 1) and probability.dtype == torch.float32
                 and bool(torch.isfinite(probability).all()), "behavior logprob mismatch")
        _require(recurrent.shape == rnn_states[rows, slot].shape, "returned RNN shape mismatch")
        raw[rows, slot], logprob[rows, slot], next_rnn[rows, slot] = action, probability, recurrent
    return _seal(BoundedPolicySample, decision=decision, deterministic=deterministic,
                 _policy_raw_capacity=raw, _behavior_logprob=logprob,
                 _historical_capacity_mask=available, _next_rnn_states=next_rnn)


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundedActionMappingReceipt:
    codec_version: str
    schema_identity: str
    mapping_identity: str
    sample: BoundedPolicySample
    _resolver_raw_actual: torch.Tensor = field(repr=False)
    _decoded_actual: torch.Tensor = field(repr=False)

    def __init__(self, *args, **kwargs):
        raise BoundedPolicyActionError("use map_bounded_policy_actions")

    resolver_raw_actual = _copy_property("_resolver_raw_actual")
    decoded_actual = _copy_property("_decoded_actual")

    @property
    def policy_raw_capacity(self):
        return self.sample.policy_raw_capacity

    @property
    def canonical_identity(self):
        return self.sample.decision.observation.actual.canonical_identity


def map_bounded_policy_actions(*, sample: BoundedPolicySample,
                               observation: BoundedPolicyObservation) -> BoundedActionMappingReceipt:
    _require(type(sample) is BoundedPolicySample and sample.decision.observation is observation,
             "sample/observation mapping identity mismatch")
    decision = sample.decision
    M, N, Nc = observation.actual.M_actual, observation.actual.N_actual, observation.capacity.N_max
    # Forced values remain actual-domain I2 actions; they are never policy samples.
    actual_raw = decision.forced_action_actual[:, :M, 0]
    raw = sample.policy_raw_capacity
    present = decision.proposal_present[..., 0]
    historical = sample.historical_capacity_mask
    _require(torch.equal(historical, decision.policy_action_mask), "historical mask changed")
    task_ids = {task.slot: task.actual_id for task in observation.actual.tasks}
    for robot in observation.actual.robots:
        for env in present[:, robot.slot].nonzero(as_tuple=True)[0].tolist():
            value = int(raw[env, robot.slot, 0])
            _require(0 <= value <= Nc and bool(historical[env, robot.slot, value]),
                     "policy raw is illegal under historical capacity mask")
            _require(value == Nc or value in task_ids, "padding task cannot enter actual resolver")
            actual_raw[env, robot.actual_id] = N if value == Nc else task_ids[value]
    _require(bool(((actual_raw >= 0) & (actual_raw <= N)).all()), "actual forced/raw domain mismatch")
    decoded = torch.where(actual_raw == N, torch.full_like(actual_raw, NO_CLAIM), actual_raw)
    return _seal(BoundedActionMappingReceipt, codec_version=BOUNDED_ACTION_CODEC_V1,
                 schema_identity=observation.schema_identity, mapping_identity=observation.actual.mapping_identity,
                 sample=sample, _resolver_raw_actual=actual_raw, _decoded_actual=decoded)


@dataclass(frozen=True, slots=True)
class BoundedResolverResult:
    receipt: BoundedActionMappingReceipt
    resolution: EventProposalResolution

    @property
    def effective_assignment(self):
        """No Authority commit at this pure boundary; never relabel selected claims."""
        return None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundedEffectiveResult:
    resolver_result: BoundedResolverResult
    authoritative_result: object
    _effective_assignment: torch.Tensor = field(repr=False)

    def __init__(self, *args, **kwargs):
        raise BoundedPolicyActionError("use bind_bounded_effective_result")

    effective_assignment = _copy_property("_effective_assignment")


def bind_bounded_effective_result(*, resolver_result: BoundedResolverResult,
                                  authoritative_result) -> BoundedEffectiveResult:
    """Link a subsequent original facade result; never commit or synthesize claims.

    Requires the exact resolution that the original Authority/facade consumed.
    Its admitted assignment remains separate from both raw coordinate systems.
    """
    from .assignment_event_runtime_facade import EventFacadeProposalStepResult

    _require(type(resolver_result) is BoundedResolverResult
             and type(authoritative_result) is EventFacadeProposalStepResult,
             "exact resolver result and original authoritative facade result required")
    _require(authoritative_result.resolution is resolver_result.resolution,
             "effective result belongs to another resolution")
    identity = resolver_result.receipt.canonical_identity
    _require(authoritative_result.source_publication.publication_identity is identity.p2_publication_identity,
             "effective result source publication mismatch")
    return _seal(BoundedEffectiveResult, resolver_result=resolver_result,
                 authoritative_result=authoritative_result,
                 _effective_assignment=authoritative_result.admitted_effective_assignment)


def resolve_bounded_policy_proposals(*, receipt: BoundedActionMappingReceipt, adapter: EventProposalAdapter,
                                    current_publication, current_open_window_view) -> BoundedResolverResult:
    """Invoke the original actual-domain resolver with exact source and dual-raw checks.

    A result contains selected claims/continuations, not an admitted effective
    assignment. Authority/facade commit and physical integration are subsequent work.
    """
    _require(type(receipt) is BoundedActionMappingReceipt, "codec receipt required")
    observation = receipt.sample.decision.observation
    _require(receipt.codec_version == BOUNDED_ACTION_CODEC_V1
             and receipt.schema_identity == observation.schema_identity
             and receipt.mapping_identity == observation.actual.mapping_identity, "receipt identity mismatch")
    expected = map_bounded_policy_actions(sample=receipt.sample, observation=observation)
    _require(torch.equal(receipt.resolver_raw_actual, expected.resolver_raw_actual)
             and torch.equal(receipt.decoded_actual, expected.decoded_actual), "receipt dual-raw relation mismatch")
    source = observation.source_snapshot
    source.validate_current(current_publication=current_publication,
                            current_open_window_view=current_open_window_view)
    bundle = receipt.sample.decision.actual_decision
    bundle.validate_evidence_snapshot(source)
    physical = source.physical_evidence
    decision = adapter.capture_decision(
        current_publication=current_publication, current_window_identity=source.identity.open_window_identity,
        feasible_mask=physical.explicit_physical_feasibility,
        spatial_blocked=physical.spatial_blocked, spatial_conflicts=physical.spatial_conflicts,
        route_conflicts=physical.route_conflicts,
        cost_matrix=physical.geometric_pair_ranking_cost,
        available_mask=(bundle.available_actions_bool[..., :observation.actual.N_actual]
                        & bundle.policy_row_mask))
    resolution = adapter.resolve(
        current_publication=current_publication, current_window_identity=source.identity.open_window_identity,
        decision=decision, raw_action_ids=receipt.resolver_raw_actual, decoded_proposal=receipt.decoded_actual)
    _require(torch.equal(resolution.raw_action_ids, receipt.resolver_raw_actual)
             and torch.equal(resolution.decoded_proposal, receipt.decoded_actual), "resolver raw/decode mismatch")
    return BoundedResolverResult(receipt, resolution)

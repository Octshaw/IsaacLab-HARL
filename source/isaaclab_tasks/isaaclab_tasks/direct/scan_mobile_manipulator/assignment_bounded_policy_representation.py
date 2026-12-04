"""R1: read-only bounded policy representation of an existing v2 snapshot.

No action routing, learner, Authority mutation, or simulator imports. Capacity
is explicit; actual cardinality comes from ordered records. The source remains
an actual-domain canonical snapshot, never a padded canonical publication.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import math

import torch
from . import assignment_observation_vnext as vnext

from .assignment_event_policy_evidence import EventPolicyEvidenceSnapshot
from .assignment_event_profile_schema_contract_v2 import (
    EventPolicyEvidenceIdentityV2,
    build_assignment_event_profile_schema_v2_descriptor,
    event_policy_actor_observation_dimension_v2,
    event_policy_critic_observation_dimension_v2,
)


BOUNDED_POLICY_SCHEMA_V1 = "bounded_policy_observation_schema_v1"
EXPLICIT_VALIDITY_V1 = "robot_valid_task_valid_append_v1"
PREFIX_MAPPING_V1 = "actual_to_capacity_prefix_mapping_v1"


class BoundedPolicyRepresentationError(ValueError):
    """Representation/identity mismatch, not a lifecycle or physical failure."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise BoundedPolicyRepresentationError(message)


def _text(value: str, name: str) -> None:
    _require(type(value) is str and bool(value.strip()), f"{name} must be a nonempty string")


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class PolicyCapacity:
    """Selected representation capacity; no default research capacity."""

    M_max: int
    N_max: int
    observation_vnext: bool = False

    def __post_init__(self) -> None:
        for name in ("M_max", "N_max"):
            value = getattr(self, name)
            _require(type(value) is int and value > 0, f"{name} must be a positive integer")

    @property
    def actor_dimension(self) -> int:
        if self.observation_vnext:
            return vnext.width(vnext.ACTOR, self.M_max, self.N_max)
        return event_policy_actor_observation_dimension_v2(M=self.M_max, N=self.N_max) + self.M_max + self.N_max

    @property
    def critic_dimension(self) -> int:
        if self.observation_vnext:
            return vnext.width(vnext.CRITIC, self.M_max, self.N_max)
        return event_policy_critic_observation_dimension_v2(M=self.M_max, N=self.N_max) + self.M_max + self.N_max

    @property
    def action_dimension(self) -> int:
        """Metadata only; R1 does not construct an Action Layer or codec."""
        return self.N_max + 1


@dataclass(frozen=True, slots=True)
class EntitySlot:
    """An explicit external key / canonical integer ID / policy slot row."""

    external_key: str
    actual_id: int
    slot: int

    def __post_init__(self) -> None:
        _text(self.external_key, "external_key")
        _require(type(self.actual_id) is int and self.actual_id >= 0, "actual_id must be nonnegative integer")
        _require(type(self.slot) is int and self.slot >= 0, "slot must be nonnegative integer")


def _records(rows: tuple[EntitySlot, ...], name: str) -> None:
    _require(type(rows) is tuple and bool(rows), f"{name} must be a nonempty ordered tuple")
    _require(all(type(row) is EntitySlot for row in rows), f"{name} requires EntitySlot records")
    _require(len({row.external_key for row in rows}) == len(rows), f"duplicate {name} external identity")
    _require(tuple(row.actual_id for row in rows) == tuple(range(len(rows))),
             f"{name} actual IDs must be unique contiguous IDs in explicit order")
    _require(tuple(row.slot for row in rows) == tuple(range(len(rows))),
             f"{name} mapping must be the R1 prefix mapping")


@dataclass(frozen=True, slots=True)
class ActualPolicyIdentity:
    """Snapshot-bound identity record; numeric input never includes these keys.

    Re-capturing another transition uses the same ordered records and instance
    references, with its own canonical identity. No global mapping registry or
    checkpoint identity is introduced. External task keys are caller-supplied
    provenance; canonical task IDs are checked against the source scale.
    """

    instance_id: str
    taskset_id: str
    robots: tuple[EntitySlot, ...]
    tasks: tuple[EntitySlot, ...]
    canonical_identity: EventPolicyEvidenceIdentityV2 = field(repr=False)

    def __post_init__(self) -> None:
        _text(self.instance_id, "instance_id")
        _text(self.taskset_id, "taskset_id")
        _records(self.robots, "robot")
        _records(self.tasks, "task")
        _require(type(self.canonical_identity) is EventPolicyEvidenceIdentityV2,
                 "actual identity requires the original canonical evidence identity")
        _require((self.M_actual, self.N_actual) == (self.canonical_identity.M, self.canonical_identity.N),
                 "ordered records differ from the actual canonical M/N")

    @property
    def M_actual(self) -> int:
        return len(self.robots)

    @property
    def N_actual(self) -> int:
        return len(self.tasks)

    @property
    def mapping_identity(self) -> str:
        # No object id, transition number, pose sorting, or capacity in this key.
        return _digest({
            "version": PREFIX_MAPPING_V1, "instance": self.instance_id, "taskset": self.taskset_id,
            "robots": [(r.external_key, r.actual_id, r.slot) for r in self.robots],
            "tasks": [(t.external_key, t.actual_id, t.slot) for t in self.tasks],
        })


@dataclass(frozen=True, slots=True)
class PolicyBlockLayout:
    name: str
    shape: tuple[int, ...]
    start: int
    stop: int


def _layout(blocks, M: int, N: int, *, validity: bool) -> tuple[PolicyBlockLayout, ...]:
    """Resolve the existing public v2 descriptor, not a copied field table."""
    axes = {"M": M, "N": N, "M+1": M + 1, "N+1": N + 1}
    rows = []
    offset = 0
    for index, block in enumerate(blocks, 1):
        _require(block["order"] == index and block["model_input"] is True,
                 "v2 block order/model_input differs")
        shape = tuple(axis if type(axis) is int else axes[axis] for axis in block["shape"])
        width = math.prod(shape)
        rows.append(PolicyBlockLayout(block["name"], shape, offset, offset + width))
        offset += width
    if validity:
        for name, width in (("robot_valid", M), ("task_valid", N)):
            rows.append(PolicyBlockLayout(name, (width,), offset, offset + width))
            offset += width
    return tuple(rows)


def _check_source_layout(actual, expected, descriptors) -> None:
    _require(len(actual) == len(expected), "v2 block layout length differs")
    for row, wanted, descriptor in zip(actual, expected, descriptors):
        _require((row.order, row.name, row.start, row.stop, row.semantic_shape) ==
                 (descriptor["order"], wanted.name, wanted.start, wanted.stop, descriptor["shape"]),
                 "v2 block layout/shape differs from the declared descriptor")


@dataclass(frozen=True, slots=True, init=False, eq=False)
class BoundedPolicyObservation:
    """Sealed policy-only values. Tensor properties return detached copies.

    actor_obs is [E,M_max,Da]. Every row has the same common state and R/V;
    only real actor slots have an identity one-hot. Inactive rows are storage
    payload, not actor samples. semantic_share_obs is [E,Dc], without actor ID.
    This object is deliberately not an EventPolicyEvidenceSnapshot/I2 bundle.
    """

    capacity: PolicyCapacity
    actual: ActualPolicyIdentity
    source_snapshot: EventPolicyEvidenceSnapshot = field(repr=False)
    schema_identity: str
    schema_version: str
    validity_version: str
    actor_block_layout: tuple[PolicyBlockLayout, ...]
    critic_block_layout: tuple[PolicyBlockLayout, ...]
    _actor_obs: torch.Tensor = field(repr=False)
    _semantic_share_obs: torch.Tensor = field(repr=False)
    _robot_valid: torch.Tensor = field(repr=False)
    _task_valid: torch.Tensor = field(repr=False)

    def __init__(self, *args, **kwargs) -> None:
        raise BoundedPolicyRepresentationError("use project_bounded_policy_observation")

    @property
    def actor_obs(self) -> torch.Tensor:
        return self._actor_obs.detach().clone()

    @property
    def semantic_share_obs(self) -> torch.Tensor:
        return self._semantic_share_obs.detach().clone()

    @property
    def robot_valid(self) -> torch.Tensor:
        return self._robot_valid.clone()

    @property
    def task_valid(self) -> torch.Tensor:
        return self._task_valid.clone()


def _project_critic_blocks(*, share, source_layout, target_layout, M, N, capacity):
    """One pure padding kernel for current and pre-reset terminal v2 values."""
    E, Mc, Nc = share.shape[0], capacity.M_max, capacity.N_max
    _require(M <= Mc and N <= Nc and M > 0 and N > 0, "actual/capacity mismatch")
    _require(tuple(share.shape) == (E, source_layout[-1].stop)
             and share.dtype == torch.float32 and bool(torch.isfinite(share).all()),
             "critic block source shape/dtype/values differ")
    common = {}
    for src, dst in zip(source_layout, target_layout):
        block = share[:, src.start:src.stop].reshape(E, *src.shape)
        padded = share.new_zeros((E, *dst.shape))
        if src.name == "task_ownership":
            padded[:, :N, :M] = block[:, :, :M]
            padded[:, :N, Mc] = block[:, :, M]
        elif src.name == "current_robot_owned_task":
            padded[:, :M, :N] = block[:, :, :N]
            padded[:, :M, Nc] = block[:, :, N]
        else:
            padded[(slice(None), *(slice(0, size) for size in src.shape))] = block
        common[src.name] = padded
    common["robot_valid"] = (torch.arange(Mc, device=share.device).expand(E, Mc) < M).float()
    common["task_valid"] = (torch.arange(Nc, device=share.device).expand(E, Nc) < N).float()
    return common


def project_bounded_critic_values(*, share, source_snapshot, actual, capacity):
    """Project v2 critic numbers using the source instance's existing descriptor.

    This pure numeric seam does not manufacture a current snapshot or authorize
    terminal consumption. The caller must bind terminal correlation/provenance.
    """
    _require(type(source_snapshot) is EventPolicyEvidenceSnapshot
             and type(actual) is ActualPolicyIdentity and type(capacity) is PolicyCapacity,
             "original source and explicit actual/capacity identities required")
    _require(source_snapshot.identity is actual.canonical_identity, "source identity differs")
    if capacity.observation_vnext:
        return vnext.capacity_critic(share, actual.M_actual, actual.N_actual, capacity)
    blocks = build_assignment_event_profile_schema_v2_descriptor(
        scale_contract=source_snapshot.scale_contract)["critic_schema"]["blocks"]
    source = _layout(blocks, actual.M_actual, actual.N_actual, validity=False)
    target = _layout(blocks, capacity.M_max, capacity.N_max, validity=True)
    _check_source_layout(source_snapshot.critic_block_layout, source, blocks)
    common = _project_critic_blocks(share=share, source_layout=source, target_layout=target,
                                  M=actual.M_actual, N=actual.N_actual, capacity=capacity)
    return torch.cat([common[row.name].reshape(share.shape[0], -1) for row in target], dim=-1).detach().clone()


def bounded_schema_identity(capacity, descriptor):
    Mc, Nc = capacity.M_max, capacity.N_max
    if capacity.observation_vnext:
        scale = descriptor["scale_contract"]
        return _digest(dict(contract=vnext.semantics(), capacity=[Mc, Nc], dtype="float32",
                            mapping=PREFIX_MAPPING_V1, no_claim=Nc,
                            horizon_steps=scale["episode_horizon_steps"],
                            business_dt_seconds=scale["sim_dt_seconds"] * scale["control_decimation"]))
    ab, cb = descriptor["actor_schema"]["blocks"], descriptor["critic_schema"]["blocks"]
    # Bind field definitions as well as shapes; exclude actual instance/time values.
    return _digest({
        "schema": BOUNDED_POLICY_SCHEMA_V1, "validity": EXPLICIT_VALIDITY_V1,
        "mapping": PREFIX_MAPPING_V1, "capacity": [Mc, Nc], "dtype": "float32",
        "source_contract": descriptor["contract_version"],
        "actor_source_schema": descriptor["actor_schema"]["schema_version"],
        "critic_source_schema": descriptor["critic_schema"]["schema_version"],
        "actor_blocks": [dict(row) for row in ab], "critic_blocks": [dict(row) for row in cb],
        "normalization": "preserve_actual_v2_values_no_renormalization",
        "padding": "zero_payload_relocate_owner_and_owned_task_sentinels",
    })


def project_bounded_policy_observation(
    *, snapshot: EventPolicyEvidenceSnapshot, actual: ActualPolicyIdentity, capacity: PolicyCapacity,
    vnext_inputs=None,
) -> BoundedPolicyObservation:
    """Project an already interpreted v2 capture, preserving its normalization.

    Does not validate live freshness or authorize execution. Consumers needing
    a current snapshot must still use the original canonical freshness checks.
    Only prefix mappings are supported in R1. No action mask/codec is produced.
    """
    _require(type(snapshot) is EventPolicyEvidenceSnapshot, "expected original v2 snapshot")
    _require(type(actual) is ActualPolicyIdentity and type(capacity) is PolicyCapacity,
             "explicit actual identity and policy capacity required")
    _require(actual.canonical_identity is snapshot.identity, "canonical source identity differs")
    M, N, E = actual.M_actual, actual.N_actual, snapshot.identity.num_envs
    Mc, Nc = capacity.M_max, capacity.N_max
    _require(M <= Mc and N <= Nc, f"representation capacity mismatch: actual {M}/{N}, capacity {Mc}/{Nc}")
    descriptor = build_assignment_event_profile_schema_v2_descriptor(scale_contract=snapshot.scale_contract)
    scale = descriptor["scale_contract"]
    _require((scale["M"], scale["N"]) == (M, N), "source scale differs from actual records")
    _require(tuple(r.external_key for r in actual.robots) == scale["ordered_agent_names"],
             "ordered external robot keys differ from canonical agent names")
    _require(tuple(t.actual_id for t in actual.tasks) == scale["ordered_task_ids"],
             "ordered task IDs differ from the canonical task order")
    if capacity.observation_vnext:
        if vnext_inputs is None:
            raise BoundedPolicyRepresentationError("vNext requires the same OPEN features and legal set")
        bundle, features = vnext_inputs
        _require(bundle.evidence_snapshot is snapshot, "vNext feature OPEN differs from source")
        legal = bundle.available_actions_bool[..., :N] & bundle.decision_valid_mask
        return vnext.project(snapshot, actual, capacity, features, bundle.base_eligibility, legal)
    ab, cb = descriptor["actor_schema"]["blocks"], descriptor["critic_schema"]["blocks"]
    source_a, source_c = _layout(ab, M, N, validity=False), _layout(cb, M, N, validity=False)
    target_a, target_c = _layout(ab, Mc, Nc, validity=True), _layout(cb, Mc, Nc, validity=True)
    _check_source_layout(snapshot.actor_block_layout, source_a, ab)
    _check_source_layout(snapshot.critic_block_layout, source_c, cb)
    obs, share = snapshot.actor_obs, snapshot.semantic_share_obs
    _require(tuple(obs.shape) == (E, M, source_a[-1].stop) and
             tuple(share.shape) == (E, source_c[-1].stop), "v2 observation tensor shape differs")
    _require(obs.dtype == share.dtype == torch.float32 and obs.device == share.device,
             "v2 tensors must share float32 dtype and device")
    _require(bool(torch.isfinite(obs).all()) and bool(torch.isfinite(share).all()),
             "v2 observation contains nonfinite payload")
    _require(target_a[-1].stop == capacity.actor_dimension and target_c[-1].stop == capacity.critic_dimension,
             "bounded layout differs from manifest-derived capacity dimensions")
    by_actor = {row.name: row for row in source_a}
    identity = by_actor["actor_robot_identity_one_hot"]
    expected_identity = torch.eye(M, dtype=obs.dtype, device=obs.device).expand(E, M, M)
    _require(torch.equal(obs[..., identity.start:identity.stop], expected_identity),
             "actual actor identity one-hot differs from ordered robot IDs")
    for src in source_c:
        ar = by_actor[src.name]
        _require(torch.equal(obs[..., ar.start:ar.stop],
                             share[:, src.start:src.stop].unsqueeze(1).expand(E, M, -1)),
                 f"actor/critic source block differs: {src.name}")
    common = _project_critic_blocks(share=share, source_layout=source_c, target_layout=target_c,
                                  M=M, N=N, capacity=capacity)
    robot_valid, task_valid = common["robot_valid"].bool(), common["task_valid"].bool()
    actor_identity = obs.new_zeros((E, Mc, Mc))
    actor_identity[:, :M, :M] = expected_identity
    actor_parts = [actor_identity if row.name == "actor_robot_identity_one_hot" else
                   common[row.name].reshape(E, -1).unsqueeze(1).expand(E, Mc, -1) for row in target_a]
    actor = torch.cat(actor_parts, dim=-1).contiguous()
    critic = torch.cat([common[row.name].reshape(E, -1) for row in target_c], dim=-1).contiguous()
    schema_identity = bounded_schema_identity(capacity, descriptor)
    result = object.__new__(BoundedPolicyObservation)
    for name, value in dict(capacity=capacity, actual=actual, source_snapshot=snapshot,
                            schema_identity=schema_identity, schema_version=BOUNDED_POLICY_SCHEMA_V1,
                            validity_version=EXPLICIT_VALIDITY_V1, actor_block_layout=target_a,
                            critic_block_layout=target_c, _actor_obs=actor.detach().clone(),
                            _semantic_share_obs=critic.detach().clone(), _robot_valid=robot_valid.clone(),
                            _task_valid=task_valid.clone()).items():
        object.__setattr__(result, name, value)
    return result

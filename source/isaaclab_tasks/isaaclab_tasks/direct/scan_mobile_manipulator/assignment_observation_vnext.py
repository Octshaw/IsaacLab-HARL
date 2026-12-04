"""Observation vNext layout and shared physical projection for OPEN and pre-reset states."""
from __future__ import annotations

import math
import torch
from torch.nn.functional import one_hot

from .assignment_event_policy_evidence import _canonicalize_quaternion

VERSION = "lifecycle_mrta_observation_vnext_1"
VALIDITY = "vnext_factored_geometry_independent_time_valid_1"
PHASES = ("IDLE", "TRANSPORT", "POSITIONING", "MEASUREMENT", "RETRACTION", "WAIT_ROUTE", "OTHER")
LENGTH_M = 4.0
GAP_M = 4.0
TIME_S = 30.0

COMMON = (
    ("robot_physical_state", ("M", 12)), ("robot_lifecycle", ("M", 4)),
    ("robot_ready", ("M",)), ("execution_phase", ("M", len(PHASES))),
    ("remaining_time", ("M", 2)), ("remaining_time_valid", ("M", 2)),
    ("current_wait_duration", ("M",)), ("reserved_station", ("M", 3)),
    ("candidate_counts", ("M", 2)), ("robot_valid", ("M",)),
    ("task_pose", ("N", 7)), ("task_lifecycle", ("N", 6)),
    ("task_owner", ("N", "M+1")), ("task_valid", ("N",)),
    ("static_feasibility", ("M", "N")), ("failed_pair", ("M", "N")),
    ("start_disk", ("M", "M-1")), ("episode_progress", (1,)),
)
ACTOR = (("actor_robot_identity_one_hot", ("M",)), *COMMON, ("local_candidates", ("N", 10)))
CRITIC = (*COMMON, ("all_pair_station_xy", ("M", "N", 2)))
CANDIDATE_COLUMNS = ("station_x", "station_y", "nominal_transport", "nominal_service",
                     "transport_valid", "service_valid", "actual_min", "reserved_min", "goal_min", "legal")


def semantics():
    return dict(schema=VERSION, actor=ACTOR, critic=CRITIC, phase=PHASES, candidates=CANDIDATE_COLUMNS,
                validity=VALIDITY, length_m=LENGTH_M, gap_m=GAP_M, time_s=TIME_S,
                origin="fixed_scene_expected_world_bounds_midpoint_world_axes",
                cycle="scan_completes_task_feedback_clears_retraction_before_next_claim_and_success")


def shape(axes, m, n):
    sizes = {"M": m, "N": n, "M+1": m + 1, "M-1": m - 1}
    return tuple(sizes.get(axis, axis) for axis in axes)


def width(fields, m, n):
    return sum(math.prod(shape(axes, m, n)) for _, axes in fields)


def layouts(fields, m, n):
    from .assignment_bounded_policy_representation import PolicyBlockLayout
    result, offset = [], 0
    for name, axes in fields:
        sizes = shape(axes, m, n)
        end = offset + math.prod(sizes)
        result.append(PolicyBlockLayout(name, sizes, offset, end))
        offset = end
    return tuple(result)


def capture_features(values, *, device):
    """Own each numerical source before the Slot, reservation or scene can change."""
    return {k: torch.as_tensor(v.copy() if hasattr(v, "copy") else v, device=device).detach().clone()
            for k, v in values.items()}


def actual_inputs(physical, state, scale, features, base, legal, *, actor):
    """Actual entities only. Geometry and session clocks refer to the physical source of this publication."""
    m, n = physical.M, physical.N
    origin = features["center"].float()
    # The bridge supplies [E,...] for all physical-domain fields including the scene center.
    origin_xy = origin[:, None, :2]
    feasible = physical.explicit_physical_feasibility
    def position(world):
        return (world - origin[:, None, :]) / LENGTH_M

    def valid_number(value, valid, divisor):
        return torch.where(valid, value.float() / divisor, 0.)

    scanner = _canonicalize_quaternion(physical.scanner_quat, field_name="scanner_quat")
    viewpoint = _canonicalize_quaternion(physical.task_quat, field_name="viewpoint_quat")
    reservation = features["reserved_station"].float()
    has_reservation = reservation[..., 2:3].bool()
    station = torch.where(feasible[..., None],
                          (features["station_xy"].float() - origin_xy[:, :, None]) / LENGTH_M, 0.)
    owner = state.ownership
    remaining_valid = features["remaining_time_valid"].bool()
    values = dict(
        robot_physical_state=torch.cat((position(physical.base_pos), physical.base_yaw.sin().unsqueeze(-1),
            physical.base_yaw.cos().unsqueeze(-1), position(physical.scanner_pos), scanner), dim=-1),
        robot_lifecycle=one_hot(state.robot_state, 4), robot_ready=state.robot_ready,
        execution_phase=one_hot(features["execution_phase"].long(), len(PHASES)),
        remaining_time=valid_number(features["remaining_time"], remaining_valid, TIME_S),
        remaining_time_valid=remaining_valid, current_wait_duration=features["current_wait_duration"].float()/TIME_S,
        reserved_station=torch.cat((torch.where(has_reservation, (reservation[..., :2]-origin_xy)/LENGTH_M, 0.),
                                    has_reservation), dim=-1),
        candidate_counts=torch.stack((base.sum(-1), legal.sum(-1)), dim=-1).float()/n,
        robot_valid=torch.ones_like(state.robot_state), task_valid=torch.ones_like(state.task_state),
        task_pose=torch.cat((position(physical.task_pos), viewpoint), dim=-1),
        task_lifecycle=one_hot(state.task_state, 6),
        task_owner=one_hot(torch.where(owner >= 0, owner, m), m+1), static_feasibility=feasible,
        failed_pair=state.cumulative_failed_pairs, start_disk=features["start_disk"].float()/GAP_M,
        episode_progress=(physical.episode_progress_steps.float()/scale["episode_horizon_steps"]).clamp(0, 1)[:, None],
        all_pair_station_xy=station)
    if actor:
        valid = features["nominal_valid"].bool() & legal[..., None]
        times = valid_number(features["nominal"], valid, TIME_S)
        gaps = valid_number(features["target_gaps"], legal[..., None], GAP_M)
        values["local_candidates"] = torch.cat((station, times, valid, gaps, legal.unsqueeze(-1)), -1)
    return {name: value.float() for name, value in values.items()}


def flatten_critic(values, m, n):
    parts = []
    for row in layouts(CRITIC, m, n):
        value = values[row.name]
        if value.shape[1:] != row.shape:
            raise ValueError(f"vNext actual shape differs for {row.name}: {tuple(value.shape)}")
        parts.append(value.flatten(1))
    return torch.cat(parts, 1)


def capacity_critic(share, m, n, capacity):
    mc, nc = capacity.M_max, capacity.N_max
    if m > mc or n > nc or share.shape[1] != width(CRITIC, m, n):
        raise ValueError("vNext critic dimensions differ from the source or capacity")
    target = share.new_zeros((share.shape[0], capacity.critic_dimension))
    for src, dst in zip(layouts(CRITIC, m, n), layouts(CRITIC, mc, nc), strict=True):
        old = share[:, src.start:src.stop].reshape(share.shape[0], *src.shape)
        new = target[:, dst.start:dst.stop].view(share.shape[0], *dst.shape)
        if src.name == "task_owner":
            new[:, :n, :m] = old[:, :, :m]
            new[:, :n, mc] = old[:, :, m]
        else:
            new[(slice(None), *(slice(0, size) for size in src.shape))] = old
    return target


def project(snapshot, actual, capacity, features, base, legal):
    from .assignment_bounded_policy_representation import BoundedPolicyObservation, bounded_schema_identity
    m, n, e = actual.M_actual, actual.N_actual, snapshot.identity.num_envs
    mc, nc = capacity.M_max, capacity.N_max
    raw = actual_inputs(snapshot.physical_evidence, snapshot, snapshot.scale_contract, features, base, legal, actor=True)
    critic = capacity_critic(flatten_critic(raw, m, n), m, n, capacity)
    actor_layout, critic_layout = layouts(ACTOR, mc, nc), layouts(CRITIC, mc, nc)
    actor = critic.new_zeros((e, mc, capacity.actor_dimension))
    actor[:, :m, :m] = torch.eye(m, device=actor.device)
    common_end = critic_layout[-1].start
    actor[:, :, mc:mc+common_end] = critic[:, None, :common_end]
    actor[:, :, actor_layout[-1].start:].view(e, mc, nc, 10)[:, :m, :n] = raw["local_candidates"]
    if not (torch.isfinite(actor).all() and torch.isfinite(critic).all()):
        raise ValueError("nonfinite vNext observation on the declared valid domain")
    result = object.__new__(BoundedPolicyObservation)
    for name, value in dict(capacity=capacity, actual=actual, source_snapshot=snapshot,
            schema_identity=bounded_schema_identity(capacity, {"scale_contract": snapshot.scale_contract}),
            schema_version=VERSION, validity_version=VALIDITY, actor_block_layout=actor_layout,
            critic_block_layout=critic_layout, _actor_obs=actor, _semantic_share_obs=critic,
            _robot_valid=(torch.arange(mc, device=actor.device).expand(e, mc) < m),
            _task_valid=(torch.arange(nc, device=actor.device).expand(e, nc) < n)).items():
        object.__setattr__(result, name, value)
    return result

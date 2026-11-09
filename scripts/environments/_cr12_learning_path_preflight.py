"""Finite CPU-only continuation admission for the fixed two-episode CR12 scene.

These are counterfactual nominal kinematic paths, not a policy rollout, Camera
completion, contact measurement, or PhysX proof. All allowed task orders are
enumerated without RNG. The accepted controls, targets, roots and assets stay
unchanged; actual runtime guards remain mandatory.
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import math
from pathlib import Path

import numpy as np

import _cr12_policy_path_preflight as base
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_single_view_capture import check_arrived_hold


PROFILE = "cr12_partitioned_m2n4_learning_l2_v1"
ORDERS = ((0, 1), (1, 0))
DEFAULT_OUTPUT = base.ROOT / "logs/scan_assignment/20261010_cr12_learning_l2/repro/path_preflight.json"


class LearningPathPreflightError(RuntimeError):
    category = "PREFLIGHT_BLOCKED"

    def __init__(self, message, *, candidate=None):
        super().__init__(message)
        self.candidate = candidate


def _require(condition, message):
    if not condition:
        raise LearningPathPreflightError(message)


def _new_state():
    q = np.zeros(6, dtype=np.float64)
    return {"q": q, "dq": np.zeros(6), "integrator": base.pc.CommandIntegrator(q)}


def _state_record(state, model, root):
    control = state["integrator"]
    return {"q_rad": state["q"].tolist(), "dq_rad_s": state["dq"].tolist(),
            "q_cmd_rad": control.previous.tolist(), "integrator_generation": control.generation,
            "nominal_physics_time_s": control.generation * base.pc.DT,
            "trust_anchor_q_rad": control.initial_q.tolist(),
            "scanner": base.pc.scanner_from_ee(model.forward(state["q"], root)["link_6"]).tolist()}


def _metrics():
    return {"production_AABB_checks": 0, "continuous_intervals": 0,
            "minimum_arm_ground_bound_m": math.inf,
            "minimum_forbidden_self_separation_bound_m": math.inf,
            "maximum_abs_joint_rad": 0., "maximum_raw_DLS_update_rad": 0.,
            "maximum_command_step_rad": 0., "maximum_command_velocity_rad_s": 0.}


def _advance_nominal_task(state, model, colliders, corners, levers, root, target, task_id, metrics):
    """One original pose segment; retain the same integrator and trust anchor."""
    control = state["integrator"]
    start = _state_record(state, model, root)
    segment = FrozenPoseSegment(np.asarray(start["scanner"]), target)
    monitor = base.pc.PoseMonitor()
    for tick in range(1, base.pc.MAX_STEPS + 1):
        q, dq = state["q"], state["dq"]
        reference = segment.reference(tick * base.pc.DT)
        proposal = control.propose(q, dq, base._nominal_dls(model, q, root, reference))
        for _, poses in model.sanity_samples(q, proposal.q, root):
            base._check_geometry(colliders, poses, base.CONTACT_OFFSET)
            metrics["production_AABB_checks"] += 1
        ground, gap = base._continuous_nominal_geometry(model, colliders, corners, levers, root, q, proposal.q)
        metrics["continuous_intervals"] += 1
        metrics["minimum_arm_ground_bound_m"] = min(metrics["minimum_arm_ground_bound_m"], ground)
        metrics["minimum_forbidden_self_separation_bound_m"] = min(metrics["minimum_forbidden_self_separation_bound_m"], gap)
        metrics["maximum_raw_DLS_update_rad"] = max(metrics["maximum_raw_DLS_update_rad"], float(np.max(np.abs(proposal.raw_delta))))
        metrics["maximum_command_step_rad"] = max(metrics["maximum_command_step_rad"], float(np.max(np.abs(proposal.q - q))))
        control.commit(proposal, proposal.q, proposal.dq)
        state["q"], state["dq"] = proposal.q.astype(np.float64), proposal.dq.astype(np.float64)
        control.check_actual(state["q"], state["dq"])
        metrics["maximum_abs_joint_rad"] = max(metrics["maximum_abs_joint_rad"], float(np.max(np.abs(state["q"]))))
        metrics["maximum_command_velocity_rad_s"] = max(metrics["maximum_command_velocity_rad_s"], float(np.max(np.abs(state["dq"]))))
        poses = model.forward(state["q"], root)
        base._check_geometry(colliders, poses, base.CONTACT_OFFSET)
        metrics["production_AABB_checks"] += 1
        result = monitor.observe(tick, tick * base.pc.DT, base.pc.scanner_from_ee(poses["link_6"]),
                                 reference, target, state["dq"])
        if monitor.reached:
            break
    _require(monitor.reached, "A mask-allowed continuation did not meet the original arrival criteria")
    check_arrived_hold(result["position_error_m"], result["orientation_error_rad"], state["dq"])
    return {"task_id": task_id, "ideal_ticks_to_arrival": tick,
            "stable_samples": monitor.stable_count, "position_error_m": result["position_error_m"],
            "orientation_error_rad": result["orientation_error_rad"], "start_state": start,
            "end_state": _state_record(state, model, root), "frozen_target_scanner": target.tolist()}


def run_learning_path_preflight(*, usd_path=base.DEFAULT_USD, instance_specs=None, feasible_mask=None):
    """Enumerate every fixed local order and raise before App admission on failure.

    No seed/model/action sampling is used. Terminal states are explicit nominal
    arrival-boundary proxies; runtime OFF/receipt/hold and actual readback are
    additional, nonreplaceable requirements.
    """
    candidate = None
    try:
        roots = base._roots(instance_specs)
        mask = base.EXPECTED_MASK if feasible_mask is None else np.asarray(feasible_mask)
        _require(mask.dtype == np.bool_ and np.array_equal(mask, base.EXPECTED_MASK),
                 "The complete original fixed-partition mask must remain unchanged")
        urdf, colliders, assets = base._read_assets(usd_path)
        model = base.pc.KinematicModel.from_derived_urdf(urdf)
        corners, levers = base._shape_math(model, colliders)
        cross = base._cross_trust_envelope(model, colliders, corners, levers, roots)
        terminals, continuations = [], []
        for robot_id, root in enumerate(roots):
            initial = base.pc.scanner_from_ee(model.forward(np.zeros(6), root)["link_6"])
            targets = (base.pc.FrozenPoseTarget(initial).target, initial.copy())
            for first_order in ORDERS:
                case_id = f"r{robot_id}_ep1_{first_order[0]}{first_order[1]}"
                candidate = case_id
                state, metrics = _new_state(), _metrics()
                requests = [_advance_nominal_task(state, model, colliders, corners, levers, root,
                    targets[task], 2 * robot_id + task, metrics) for task in first_order]
                terminal = _state_record(state, model, root)
                terminals.append({"case_id": case_id, "robot_id": robot_id,
                    "task_order": [2 * robot_id + task for task in first_order],
                    "requests": requests, "terminal_state": terminal, **metrics})
                for next_order in ORDERS:
                    continuation_id = f"{case_id}_ep2_{next_order[0]}{next_order[1]}"
                    candidate = continuation_id
                    # A finite counterfactual branch copies the controller state;
                    # it does not call reset or re-anchor its trust region.
                    branch = copy.deepcopy(state)
                    initial_state = _state_record(branch, model, root)
                    _require(initial_state == terminal, "Episode handoff changed a nominal physical/controller state")
                    branch_metrics = _metrics()
                    next_requests = [_advance_nominal_task(branch, model, colliders, corners, levers, root,
                        targets[task], 2 * robot_id + task, branch_metrics) for task in next_order]
                    _require(np.array_equal(branch["integrator"].initial_q, np.zeros(6)),
                             "Continuation changed the initial trust anchor")
                    continuations.append({"case_id": continuation_id, "source_terminal_case": case_id,
                        "robot_id": robot_id, "task_order": [2 * robot_id + task for task in next_order],
                        "initial_state": initial_state, "terminal_state": _state_record(branch, model, root),
                        "requests": next_requests, "handoff_ticks": 0, "controller_state_inherited": True,
                        "targets_refrozen": False, **branch_metrics})
        paired = [[left["case_id"], right["case_id"]] for left, right in itertools.product(
            [row for row in continuations if row["robot_id"] == 0],
            [row for row in continuations if row["robot_id"] == 1])]
        return {"status": "NOMINAL_LEARNING_PATH_PREFLIGHT_PASS", "passed": True, "profile": PROFILE,
            "physics_runtime_performed": False, "policy_sampling_performed": False,
            "feasible_mask": mask.tolist(), "assets": assets, "initial_terminal_cases": terminals,
            "continuation_cases": continuations, "parallel_order_combinations": paired,
            "cross_robot_envelope": cross, "deterministic_stagger_required": False,
            "terminal_proxy": "second-task original PoseMonitor reached plus original check_arrived_hold; no Camera/C/receipt is simulated",
            "contact_force_and_freshness": "NOT_EVALUATED; original runtime contact guards remain mandatory",
            "limits": [
                "Four nominal Episode-1 terminal proxies and eight Episode-2 local order candidates; no seed or action selection.",
                "No Kit, torch, USD composition, CUDA, Camera or PhysX execution.",
                "Ideal actuator follows admitted float32 commands; DLS uses analytic FK/Jacobian and float64 math.",
                "Targets remain frozen from initial zero-joint FK; runtime uses its checked actual initialized scanner.",
                "No q/dq/q_cmd/clock reset or new trust anchor occurs at the nominal episode boundary.",
                "The cross-robot enclosure covers all independent progress and waits inside both original trust boxes.",
                "Self/ground bounds cover enumerated nominal interpolation intervals, not the entire trust box.",
                "Actual post-C/OFF hold duration and PhysX terminal deviations are not predicted by these nominal proxies.",
                "Actual per-tick joint/contact/geometry/native/hold guards and original request reserve still apply."]}
    except Exception as exc:
        raise LearningPathPreflightError(str(exc), candidate=candidate) from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    try:
        result = run_learning_path_preflight()
        exit_code = 0
    except LearningPathPreflightError as exc:
        result = {"status": "PREFLIGHT_BLOCKED", "passed": False, "profile": PROFILE,
                  "physics_runtime_performed": False, "policy_sampling_performed": False,
                  "failed_candidate": exc.candidate, "error": str(exc)}
        exit_code = 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "output": str(args.output)}, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

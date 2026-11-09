"""Independent CPU reduction of the H2 model's observed lifecycle events.

This module never calls an authority or creates execution/completion facts.  The
input is the runner's ordered event stream, including references to real formal
authority transitions.  Model teardown evidence is not a native SDK receipt.
"""
from __future__ import annotations

from collections import Counter
import copy
import json
import math


SCHEMA = "lifecycle_h2_event_evaluation_v1"
CASES = frozenset({"no_disturbance", "short_pause", "persistent_stall"})
METHODS = frozenset({"recovery", "persistent_assignment"})
EVENTS = frozenset({
    "Claim", "FailureConfirmed", "TeardownComplete", "Release", "Complete",
    "Progress", "InjectionStart", "InjectionEnd", "End", "LateFeedbackIgnored", "Decision",
})


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    return float(value)


def _integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(name + " must be an integer")
    return value


def _identity(value):
    """JSON identity, preserving list order and rejecting NaN/Infinity."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def reduce_events(events, config):
    """Return validation, metrics and timelines without mutating ``events``.

    Config fixes ``config_id``, ``evaluation_horizon_s``, ``task_ids`` and
    ``robot_ids`` before execution. Optional ``task_goals`` binds goal_id and
    goal_sha256 to that declaration. Invalid event streams retain an accepted
    prefix projection, but cannot produce a fixed-horizon comparison value.
    """
    horizon = _number(config["evaluation_horizon_s"], "evaluation_horizon_s")
    if horizon <= 0:
        raise ValueError("evaluation_horizon_s must be positive")
    task_ids = list(config["task_ids"])
    robot_ids = list(config["robot_ids"])
    for name, ids in (("task_ids", task_ids), ("robot_ids", robot_ids)):
        if not ids or any(isinstance(x, bool) or not isinstance(x, int) for x in ids):
            raise ValueError(name + " must be a nonempty integer list")
        if len(set(ids)) != len(ids):
            raise ValueError(name + " contains duplicates")
    config_id = config["config_id"]
    if not isinstance(config_id, str) or not config_id:
        raise ValueError("config_id must be a nonempty string")
    goal_config = config.get("task_goals", {})
    goals = {}
    for task in task_ids:
        goal = goal_config.get(str(task), goal_config.get(task))
        if goal is not None:
            goals[task] = (goal["goal_id"], goal["goal_sha256"])

    errors = []
    counts = Counter()
    attempts = {}
    current_task = {task: None for task in task_ids}
    current_robot = {robot: None for robot in robot_ids}
    completed = {}
    injections = []
    ignored_feedback = []
    authority_timeline = []
    end = None
    case_id = method = None
    previous_seq = None
    previous_time = 0.0
    last_observed = 0.0
    last_accepted = 0.0
    prefix_valid = True
    event_count = 0

    def check(condition, message):
        if not condition:
            raise ValueError(message)

    def binding(row, *, full=False):
        robot = _integer(row["robot_id"], "robot_id")
        task = _integer(row["task_id"], "task_id")
        check(robot in current_robot and task in current_task, "unknown robot/task")
        attempt_id = row["attempt_id"]
        check(isinstance(attempt_id, str) and bool(attempt_id), "missing attempt identity")
        if full:
            check("claim_token" in row and row["claim_token"] is not None, "missing claim_token")
            _identity(row["claim_token"])
            check(isinstance(row.get("authority_ref"), dict) and bool(row["authority_ref"]),
                  "missing formal authority reference")
            _identity(row["authority_ref"])
            check(isinstance(row.get("goal_id"), str) and bool(row["goal_id"]), "missing goal_id")
            check(isinstance(row.get("goal_sha256"), str) and bool(row["goal_sha256"]),
                  "missing goal_sha256")
            goal = (row["goal_id"], row["goal_sha256"])
            check(task not in goals or goals[task] == goal, "task goal changed")
        return robot, task, attempt_id

    def current_attempt(row, *, full=False):
        robot, task, attempt_id = binding(row, full=full)
        check(attempt_id in attempts, "unknown attempt")
        attempt = attempts[attempt_id]
        check((attempt["robot_id"], attempt["task_id"]) == (robot, task), "attempt binding changed")
        check(current_task[task] == attempt_id and current_robot[robot] == attempt_id,
              "event does not belong to current owner/attempt")
        if "claim_token" in row:
            check(_identity(row["claim_token"]) == _identity(attempt["claim_token"]), "claim_token changed")
        return attempt

    for index, supplied in enumerate(events):
        event_count += 1
        row = copy.deepcopy(supplied)
        seq = row.get("seq") if isinstance(row, dict) else None
        kind = row.get("event") if isinstance(row, dict) else None
        try:
            check(isinstance(row, dict), "event must be an object")
            seq = _integer(row["seq"], "seq")
            t_s = _number(row["t_s"], "t_s")
            check(seq >= 0 and (previous_seq is None or seq > previous_seq), "event sequence is not increasing")
            check(t_s >= 0.0 and t_s >= previous_time, "model event time moved backwards")
            check(t_s <= horizon + 1e-9 * max(1.0, horizon), "event is beyond fixed horizon")
            check(row["config_id"] == config_id, "config identity differs")
            check(row["case_id"] in CASES and row["method"] in METHODS, "unknown case/method")
            if case_id is None:
                case_id, method = row["case_id"], row["method"]
            check((case_id, method) == (row["case_id"], row["method"]), "case/method changed")
            check(kind in EVENTS, "unknown event kind")
            check(end is None, "event appears after End")
            previous_seq, previous_time = seq, t_s
            last_observed = t_s
            counts[kind] += 1
            # Once a stream breaks, preserve later identities/counts but do not
            # reconstruct a supposedly continuous authority history past it.
            if not prefix_valid:
                if kind == "End":
                    end = row
                continue

            if kind == "Decision":
                # Proposal diagnostics describe the actual OPEN/solver call;
                # only authority-backed Claim/Release/Complete change owners.
                pass
            elif kind == "Claim":
                robot, task, attempt_id = binding(row, full=True)
                check(attempt_id not in attempts, "attempt identity reused")
                check(task not in completed, "completed task claimed again")
                check(current_task[task] is None and current_robot[robot] is None,
                      "Claim overlaps an existing task/robot owner")
                # A formal assignment batch shares its token across robots.
                # This experiment has one episode; only a robot/token repeat
                # would reuse that robot's earlier Claim identity.
                check(all(a["robot_id"] != robot or _identity(a["claim_token"]) != _identity(row["claim_token"])
                          for a in attempts.values()), "robot claim_token reused")
                goals[task] = (row["goal_id"], row["goal_sha256"])
                attempts[attempt_id] = {
                    "attempt_id": attempt_id, "robot_id": robot, "task_id": task,
                    "claim_token": row["claim_token"], "goal_id": row["goal_id"],
                    "goal_sha256": row["goal_sha256"], "claim_seq": seq, "claim_s": t_s,
                    "failure_seq": None, "failure_s": None,
                    "teardown_seq": None, "teardown_s": None, "teardown_reason": None,
                    "release_seq": None, "release_s": None,
                    "complete_seq": None, "complete_s": None,
                    "progress_observation_count": 0,
                }
                current_task[task] = current_robot[robot] = attempt_id
                authority_timeline.append(row)
            elif kind == "FailureConfirmed":
                attempt = current_attempt(row)
                check(attempt["failure_seq"] is None, "duplicate failure confirmation")
                attempt["failure_seq"], attempt["failure_s"] = seq, t_s
            elif kind == "TeardownComplete":
                attempt = current_attempt(row)
                check(attempt["teardown_seq"] is None, "duplicate teardown completion")
                reason = row.get("reason")
                check(reason in {"completed", "cancelled"}, "unknown modeled teardown reason")
                check(reason != "cancelled" or attempt["failure_seq"] is not None,
                      "cancelled teardown precedes failure confirmation")
                state = row["model_state"]
                check(isinstance(state, dict), "missing model teardown state")
                check(state.get("stopped") is True and state.get("off") is True
                      and state.get("handoff_safe") is True,
                      "modeled stop/OFF/handoff is not established")
                check(_integer(state["inflight"], "inflight") == 0, "modeled operation is still in flight")
                attempt["teardown_seq"], attempt["teardown_s"] = seq, t_s
                attempt["teardown_reason"] = reason
            elif kind == "Release":
                attempt = current_attempt(row, full=True)
                check(attempt["failure_seq"] is not None, "Release precedes failure confirmation")
                check(attempt["teardown_seq"] is not None, "Release precedes modeled teardown")
                check(attempt["teardown_reason"] == "cancelled", "Release lacks cancelled modeled teardown")
                attempt["release_seq"], attempt["release_s"] = seq, t_s
                current_task[attempt["task_id"]] = current_robot[attempt["robot_id"]] = None
                authority_timeline.append(row)
            elif kind == "Complete":
                attempt = current_attempt(row, full=True)
                check(attempt["failure_seq"] is None, "failed attempt completed without a new Claim")
                check(attempt["teardown_seq"] is not None and attempt["teardown_reason"] == "completed",
                      "Complete precedes completed modeled teardown")
                task, robot = attempt["task_id"], attempt["robot_id"]
                check(task not in completed, "duplicate task completion")
                attempt["complete_seq"], attempt["complete_s"] = seq, t_s
                completed[task] = {"t_s": t_s, "seq": seq, "attempt_id": attempt["attempt_id"], "robot_id": robot}
                current_task[task] = current_robot[robot] = None
                authority_timeline.append(row)
            elif kind == "Progress":
                attempt = current_attempt(row)
                check(isinstance(row.get("phase"), str), "Progress has no phase")
                check(any(key in row for key in ("remaining_work", "remaining_work_s", "error", "remaining_m")),
                      "Progress has no observed work/error")
                attempt["progress_observation_count"] += 1
            elif kind in {"InjectionStart", "InjectionEnd"}:
                robot = _integer(row["robot_id"], "robot_id")
                task = _integer(row["task_id"], "task_id")
                check(robot in current_robot and task in current_task, "unknown injection pair")
                injections.append(row)
            elif kind == "LateFeedbackIgnored":
                robot, task, attempt_id = binding(row)
                check(attempt_id in attempts, "ignored feedback references unknown attempt")
                attempt = attempts[attempt_id]
                check((robot, task) == (attempt["robot_id"], attempt["task_id"]), "ignored feedback binding differs")
                check(current_task[task] != attempt_id, "ignored feedback is still the current attempt")
                ignored_feedback.append(row)
            elif kind == "End":
                observed = _number(row["observed_until_s"], "observed_until_s")
                check(observed == t_s, "End clock differs from event clock")
                check(row["reason"] in {"all_completed", "horizon", "implementation_error"}, "unknown end reason")
                check(_number(row["cpu_wall_s"], "cpu_wall_s") >= 0, "negative CPU wall span")
                owners = [attempts[current_task[t]]["robot_id"] if current_task[t] else -1 for t in task_ids]
                assignments = [attempts[current_robot[r]]["task_id"] if current_robot[r] else -1 for r in robot_ids]
                check(row["final_task_owners"] == owners, "End task owners differ from event reduction")
                check(row["final_robot_assignments"] == assignments, "End robot assignments differ from event reduction")
                actual_completed = row["completed_tasks"]
                check(isinstance(actual_completed, list) and len(actual_completed) == len(set(actual_completed))
                      and set(actual_completed) == set(completed), "End completed tasks differ from event reduction")
                check(row["reason"] != "all_completed" or len(completed) == len(task_ids), "false all_completed End")
                check(row["reason"] != "horizon" or observed >= horizon, "horizon End occurs before H")
                end = row
            last_accepted = t_s
        except (KeyError, TypeError, ValueError) as exc:
            errors.append({"index": index, "seq": seq, "event": kind, "error": str(exc)})
            prefix_valid = False

    if end is None:
        errors.append({"index": event_count, "seq": None, "event": "End", "error": "missing End event"})
    valid = not errors
    all_complete = len(completed) == len(task_ids)
    observed_until = last_accepted
    end_reason = end.get("reason") if end else None
    horizon_known = valid and end_reason != "implementation_error" and (
        observed_until >= horizon or (end_reason == "all_completed" and all_complete))
    if not valid:
        unknown_reason = "INVALID_EVENT_STREAM"
    elif end_reason == "implementation_error":
        unknown_reason = "IMPLEMENTATION_ERROR_PREFIX_ONLY"
    elif not horizon_known:
        unknown_reason = "UNKNOWN_UNOBSERVED_FUTURE"
    else:
        unknown_reason = None

    def area(until):
        return sum(max(0.0, until - c["t_s"]) for c in completed.values()) / len(task_ids)

    curve = [{"t_s": 0.0, "completed_count": 0, "completion_fraction": 0.0, "kind": "origin"}]
    running_count = 0
    for t_s in sorted({c["t_s"] for c in completed.values()}):
        running_count += sum(c["t_s"] == t_s for c in completed.values())
        curve.append({"t_s": t_s, "completed_count": running_count,
                      "completion_fraction": running_count / len(task_ids), "kind": "observed_Complete"})
    curve.append({"t_s": observed_until, "completed_count": len(completed),
                  "completion_fraction": len(completed) / len(task_ids), "kind": "observed_prefix_end"})
    if horizon_known and observed_until < horizon:
        curve.append({"t_s": horizon, "completed_count": len(completed),
                      "completion_fraction": 1.0, "kind": "statistical_absorbing_tail_no_execution"})

    recovery = []
    ordered_attempts = list(attempts.values())
    for attempt in ordered_attempts:
        if attempt["failure_seq"] is None:
            continue
        successor = next((a for a in ordered_attempts if a["task_id"] == attempt["task_id"]
                          and attempt["release_seq"] is not None and a["claim_seq"] > attempt["release_seq"]), None)
        release_s = attempt["release_s"]
        recovery.append({
            "task_id": attempt["task_id"], "failed_robot_id": attempt["robot_id"],
            "failed_attempt_id": attempt["attempt_id"], "failure_confirmed_s": attempt["failure_s"],
            "teardown_complete_s": attempt["teardown_s"], "release_s": release_s,
            "failure_to_release_s": None if release_s is None else release_s - attempt["failure_s"],
            "failure_to_release_null_reason": "NO_RELEASE_OBSERVED" if release_s is None else None,
            "new_attempt_id": successor["attempt_id"] if successor else None,
            "new_robot_id": successor["robot_id"] if successor else None,
            "new_claim_s": successor["claim_s"] if successor else None,
            "changed_robot": successor["robot_id"] != attempt["robot_id"] if successor else None,
            "release_to_new_claim_s": successor["claim_s"] - release_s if successor else None,
            "release_to_new_claim_null_reason": None if successor else ("NO_RELEASE_OBSERVED" if release_s is None else "NO_RECLAIM_OBSERVED"),
            "new_claim_to_complete_s": successor["complete_s"] - successor["claim_s"] if successor and successor["complete_s"] is not None else None,
            "new_claim_to_complete_null_reason": None if successor and successor["complete_s"] is not None else ("NO_RECLAIM_OBSERVED" if successor is None else "SUCCESSOR_ATTEMPT_NOT_COMPLETED"),
        })

    task_attempts = Counter(a["task_id"] for a in ordered_attempts)
    pair_attempts = Counter((a["robot_id"], a["task_id"]) for a in ordered_attempts)
    injected_pairs = {(e["robot_id"], e["task_id"]) for e in injections if e["event"] == "InjectionStart"}
    short_release_count = sum(a["release_seq"] is not None and (a["robot_id"], a["task_id"]) in injected_pairs
                              for a in ordered_attempts) if case_id == "short_pause" else None
    final_owners = [attempts[current_task[t]]["robot_id"] if current_task[t] else -1 for t in task_ids]
    final_assignments = [attempts[current_robot[r]]["task_id"] if current_robot[r] else -1 for r in robot_ids]
    return {
        "schema": SCHEMA, "case_id": case_id, "method": method, "config_id": config_id,
        "evidence_level": "FORMAL_LIFECYCLE_WITH_EXPLICIT_CPU_EXECUTION_MODEL",
        "validation": {"pass": valid, "errors": errors, "event_count": event_count,
                       "event_counts": dict(counts), "accepted_prefix_until_s": last_accepted,
                       "last_observed_event_s": last_observed},
        "metrics": {
            "evaluation_horizon_s": horizon, "observed_until_s": observed_until,
            "fixed_horizon_known": horizon_known, "fixed_horizon_null_reason": unknown_reason,
            "completed_count": len(completed), "completion_fraction": len(completed) / len(task_ids),
            "completed_count_at_H": len(completed) if horizon_known else None,
            "completion_fraction_at_H": len(completed) / len(task_ids) if horizon_known else None,
            "completion_auc_at_H": area(horizon) / horizon if horizon_known else None,
            "observed_completion_area_s": area(observed_until),
            "observed_completion_auc": area(observed_until) / observed_until if observed_until > 0 else None,
            "makespan_s": max(c["t_s"] for c in completed.values()) if valid and all_complete else None,
            "makespan_null_reason": None if valid and all_complete else ("INVALID_EVENT_STREAM" if not valid else "NOT_ALL_TASKS_COMPLETED"),
            "attempt_count": len(attempts), "retry_count": sum(max(0, n - 1) for n in task_attempts.values()),
            "same_pair_retry_count": sum(max(0, n - 1) for n in pair_attempts.values()),
            "attempts_by_task": {str(t): task_attempts[t] for t in task_ids},
            "attempts_by_pair": [{"robot_id": r, "task_id": t, "attempts": n} for (r, t), n in sorted(pair_attempts.items())],
            "release_count": sum(a["release_seq"] is not None for a in ordered_attempts),
            "failure_confirmation_count": len(recovery),
            "short_pause_release_count_observed": short_release_count,
            "short_pause_false_release_count": short_release_count if case_id == "short_pause" and horizon_known and injected_pairs else None,
            "short_pause_false_release_null_reason": ("NOT_SHORT_PAUSE_CASE" if case_id != "short_pause" else
                "NO_INJECTION_OBSERVED" if not injected_pairs else unknown_reason),
            "ignored_old_attempt_feedback_count": len(ignored_feedback),
            "cpu_wall_s": end.get("cpu_wall_s") if end else None,
            "end_reason": end_reason,
        },
        "completion_curve": curve, "recovery_timeline": recovery, "authority_timeline": authority_timeline,
        "attempts": ordered_attempts, "injection_events": injections,
        "final_state": {"task_ids": task_ids, "robot_ids": robot_ids,
                        "task_owners": final_owners, "robot_assignments": final_assignments,
                        "completed_tasks": sorted(completed),
                        "goal_identities": {str(t): {"goal_id": g[0], "goal_sha256": g[1]} for t, g in goals.items()}},
        "scope": {"independent_event_reduction": True, "formal_authority_reexecution": False,
                  "native_or_camera_validation": False,
                  "exception_future_padding": False, "first_Claim_counts_as_retry": False},
    }

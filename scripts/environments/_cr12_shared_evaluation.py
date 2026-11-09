"""Pure CPU shared evaluation reducer over immutable observed fact projections.

No task state, authority, native operation or completion side effect is created.
"""
from __future__ import annotations

import copy
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys
import time

SCHEMA = {
    "schema": "cr12_shared_task_evaluation_metrics_v1",
    "status": "FORMAL_FACT_PROJECTION_ONLY",
    "scale": {"E": 1, "M": 2, "N": 4},
    "identity_required": ["scenario_id", "scenario_sha256", "method", "solver_seed",
        "instance_seed", "source_version", "goal_pair_identity", "initial_state_reference",
        "input_evidence_level"],
    "time_contract": {
        "business_origin": "common source step/time of first admitted business interval; not process start",
        "t_s": "common simulation/business seconds relative to that origin; never robot-time sum",
        "observed_until_s": "last observed common business time; null if startup never established origin",
        "evaluation_horizon_s": "fixed before any method result is observed",
        "makespan": "last unique authority task C minus business origin, only if all N C observed",
        "incomplete": "time_to_all_complete_s=null and right_censored=true; retain prefix and observed span",
        "auc": "exact step integral of unique authority C/N, not per-step coverage average",
        "tail": "C=1 to H only after all distinct tasks completed; mathematical convention, no extra physics",
        "unobserved_failure_tail": "unknown; no implicit zero padding, successful-run filtering or best retry selection",
        "prebusiness_setup": "initial claim/decision may have negative relative t_s; preserve source timestamp, clip ownership integration to business origin",
    },
    "event_common": ["event_id", "kind", "t_s", "source_reference"],
    "binding_fields": ["robot_id", "task_id", "claim_id", "capture_id"],
    "event_kinds": {
        "claim": "original claim/binding identity; immutable task goal identity",
        "authority_C": "original authority result task C + exact binding + authority_reference + receipt_id",
        "receipt_delivery": "per-binding delivery, not distinct receipt numbering",
        "artifact": "request identity + path + metadata_reference + rgba_sha256; equal pixels allowed",
        "camera_retire": "original request retirement receipt",
        "adapter_retire": "original request retirement receipt",
        "terminal_ACK": "one original team history ACK after normal completion chain",
        "decision": "window_id and original decision_valid/raw/effective/mask/cost projections per robot",
        "task_write": "original admitted write reference and current binding; no command-count progress credit",
        "authority_release": "actual explicit authority release fact only; not inferred from normal completion",
        "block": "common original D12 start/end source steps, each observed once",
        "phase_interval": "nonoverlapping measured [begin_s,end_s) by robot; MOVE/POSITION/HOLD/CAPTURE_WAIT/OFF_WAIT/IDLE",
        "source": "actual AGV link-origin WORLD xyz_m/yaw_rad and step; interval_phase classifies previous-to-current displacement",
        "planned_route": "original planner route_length_m/plan_duration_s and exact request identity",
        "local_clock_start/end": "future paired compact events for request/position/capture/OFF/tail; monotonic_s + outer_counter + source_step",
    },
    "cost_contract": {
        "policy_euclidean_m": "selected effective task distance in current decision cost row, only decision-valid rows",
        "planned_route_m_and_s": "planner output; separate axes",
        "actual_translation_m_and_yaw_rad": "sum consecutive same-robot observed source increments, phase split",
        "missing_source": "whole actual metric null, retain observed segment subtotal and missing-pair count",
        "scalar_combination": "none; m, rad and s are never directly added",
    },
    "outcome_axes": ["unique_task_completion", "lifecycle_chain_complete", "algorithm_failure",
        "execution_failure", "engineering_startup_failure", "administrative_wall_timeout",
        "administrative_horizon", "resource_closeout", "physical_stop"],
    "projection_completeness": "a declared subset leaves full-episode/lifecycle verdict null; absence from subset does not establish absence in producer",
    "solver_clocks": {
        "solver_wall_ns": "perf_counter_ns elapsed; includes scheduling/waiting during provider + solver + scoped RNG",
        "solver_process_cpu_ns": "process_time_ns delta; total process CPU during call, not exclusive solver CPU",
        "solver_calling_thread_cpu_ns": "thread_time_ns delta; calling thread only, excludes worker-thread CPU",
        "legacy_solver_cpu_ns": "historical misnamed wall field; never promoted to a CPU measurement",
        "short_call_zero": "an observed zero delta may reflect clock resolution; not proof of zero compute cost",
        "unit_conversion": "ns / 1e9 for each independently named clock; no addition to simulation makespan",
    },
    "future_local_clock_contract": {
        "start": "at actual phase/request admission, after original operation has returned",
        "end": "at actual phase exit/OFF confirmation/final feedback, before request retirement",
        "keys": ["run_instance", "episode_generation", "robot_id", "task_id", "claim_token", "capture_id", "scope"],
        "fields": ["monotonic_s", "outer_counter", "source_step", "common_sim_time_s", "event_sequence", "exact_raw_reference"],
        "summary": "end-start only for matching keys and common clock domain; missing start/end -> null with reason",
        "no_extra_native_reads": True,
        "historical_backfill": False,
    },
}


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " requires a finite number")
    return float(value)


def binding(row):
    return tuple(row[k] for k in ("robot_id", "task_id", "claim_id", "capture_id"))


def clock_key(row):
    return (binding(row),row['scope'],row.get('run_instance_id'),row.get('episode_generation'),row.get('scope_generation'))


def duplicates(values):
    counts = Counter(v for v in values if v >= 0)
    return sum(n * (n - 1) // 2 for n in counts.values())


def solver_clock_costs(calls):
    """Keep the three measured clocks distinct, including missing/legacy fields."""
    output={"provider_calls_observed":len(calls),"legacy_misnamed_field_present":any("solver_cpu_ns" in row for row in calls)}
    for key in ("solver_wall_ns","solver_process_cpu_ns","solver_calling_thread_cpu_ns"):
        values=[row.get(key) for row in calls]
        known=bool(calls) and all(isinstance(v,int) and not isinstance(v,bool) and v>=0 for v in values)
        output[key.removesuffix("_ns")+"_s"]=sum(values)/1e9 if known else None
    output["clock_scope"]=copy.deepcopy(SCHEMA["solver_clocks"])
    return output


def reduce_trace(meta, events):
    """Reduce a single fixed E1/M2/N4 evidence projection; never mutate it."""
    for key in SCHEMA["identity_required"]:
        if key not in meta:
            raise ValueError("Missing identity field: " + key)
    H = finite(meta["evaluation_horizon_s"], "H")
    if H <= 0:
        raise ValueError("H must be fixed and positive")
    observed = meta.get("observed_until_s")
    if observed is not None:
        observed = finite(observed, "observed_until_s")
        if observed < 0:
            raise ValueError("negative observed span")
    errors, seen = [], {}
    active, completed, claim_rows = {}, {}, []
    clocks, local_durations = {}, []
    receipts, artifacts, camera_retired, adapter_retired = {}, {}, set(), set()
    counters = Counter()
    phase_times = [defaultdict(float), defaultdict(float)]
    decision_observed = [False,False]
    phase_end = [0., 0.]
    source = [[], []]
    planned = [dict(length_m=0., duration_s=0., routes=0), dict(length_m=0., duration_s=0., routes=0)]
    occupancy = [0., 0.]
    policy_cost, last_block_end, windows = [0., 0.], meta.get("business_origin",{}).get("source_step"), set()
    delivery_last = retirement_last = terminal_last = None
    released_tasks = set()
    for row in events:
        key = row["event_id"]
        if key in seen:
            if seen[key] != row:
                errors.append("EVENT_ID_PAYLOAD_CHANGED:" + str(key))
            counters["event_replays"] += 1
            continue
        seen[key] = copy.deepcopy(row)
        t = finite(row["t_s"], "event time")
        kind = row["kind"]
        pre_business_setup = kind in ("claim", "decision", "planned_route", "local_clock_start")
        if observed is None or (t < 0 and not pre_business_setup) or t > observed:
            raise ValueError("event outside observed business span")
        if kind == "decision":
            window = row["window_id"]
            if window in windows:
                errors.append("DUPLICATE_DECISION_WINDOW")
            windows.add(window)
            valid_rows = [r for r in row["rows"] if r["decision_valid"]]
            for r in row["rows"]:decision_observed[r["robot_id"]]=True
            counters["decision_valid_windows"] += int(bool(valid_rows))
            counters["decision_valid_rows"] += len(valid_rows)
            counters["forced_continuation_rows"] += sum(bool(r.get("forced_continuation")) for r in row["rows"])
            counters["forced_other_rows"] += sum(not r["decision_valid"] and not r.get("forced_continuation") for r in row["rows"])
            counters["raw_proposal_conflict_pairs"] += duplicates([r["raw_proposal"] for r in valid_rows])
            counters["effective_conflict_pairs"] += duplicates([r["effective_assignment"] for r in row["rows"]])
            for r in valid_rows:
                raw, effective = r["raw_proposal"], r["effective_assignment"]
                mask = r["legal_mask"]
                if len(mask) != 4 or len(r["cost_row_m"]) != 4:
                    raise ValueError("fixed N4 decision shape")
                counters["no_claim_with_legal_candidate"] += int(raw == -1 and any(mask))
                counters["resolver_rejected_valid_raw_rows"] += int(raw >= 0 and effective != raw)
                if effective >= 0:
                    if effective >= 4 or not mask[effective]:
                        errors.append("EFFECTIVE_TASK_OUTSIDE_MASK")
                    else:
                        policy_cost[r["robot_id"]] += finite(r["cost_row_m"][effective], "selected policy distance")
            if counters["effective_conflict_pairs"]:
                errors.append("EFFECTIVE_ASSIGNMENT_CONFLICT")
        elif kind == "claim":
            rid, task, claim, capture = binding(row)
            if rid not in (0, 1) or task not in range(4):
                raise ValueError("fixed M2/N4 binding")
            if rid in active or task in completed or any(binding(a)[1] == task for a in active.values()):
                errors.append("CLAIM_OCCUPANCY_CONFLICT")
            if task in released_tasks:
                counters["reassign_claims_after_explicit_release"] += 1
            active[rid] = row
            claim_rows.append(row)
            counters["claims"] += 1
        elif kind == "task_write":
            rid = row["robot_id"]
            counters["task_writes"] += 1
            if rid not in active or binding(active[rid]) != binding(row):
                counters["task_writes_without_current_claim"] += 1
                errors.append("TASK_WRITE_WITHOUT_CURRENT_CLAIM")
        elif kind == "authority_release":
            rid, task, _, _ = binding(row)
            if not row.get("authority_reference"):
                errors.append("RELEASE_WITHOUT_AUTHORITY_REFERENCE")
                counters["unconfirmed_release_claims"] += 1
                continue
            if rid not in active or binding(active[rid]) != binding(row):
                errors.append("RELEASE_IDENTITY_UNCONFIRMED")
            else:
                occupancy[rid] += t - max(0.,active.pop(rid)["t_s"])
            released_tasks.add(task)
            counters["explicit_authority_releases"] += 1
        elif kind == "authority_C":
            rid, task, _, _ = binding(row)
            if rid not in (0,1) or task not in range(4):
                raise ValueError("fixed M2/N4 authority identity")
            if not row.get("authority_reference"):
                errors.append("C_WITHOUT_AUTHORITY_REFERENCE")
                counters["unconfirmed_C_claims"] += 1
                continue
            if task in completed:
                counters["duplicate_task_C_events"] += 1
                errors.append("DUPLICATE_TASK_C")
                continue
            if rid not in active or binding(active[rid]) != binding(row):
                errors.append("C_BINDING_MISMATCH")
            else:
                occupancy[rid] += t - max(0.,active.pop(rid)["t_s"])
            # Preserve an observed authority side effect even if identity audit fails.
            completed[task] = row
        elif kind in ("receipt_delivery", "artifact", "camera_retire", "adapter_retire"):
            rid, task, _, capture = binding(row)
            C = completed.get(task)
            if C is None or binding(C) != binding(row) or C["receipt_id"] != row["receipt_id"]:
                errors.append("CUSTODY_OR_RECEIPT_MISMATCH")
            if kind == "receipt_delivery":
                if capture in receipts:
                    errors.append("DUPLICATE_BINDING_DELIVERY")
                receipts[capture] = row
                delivery_last = t
            elif kind == "artifact":
                if capture in artifacts:
                    errors.append("DUPLICATE_REQUEST_ARTIFACT")
                artifacts[capture] = row
            elif kind == "camera_retire":
                if capture not in receipts or capture in camera_retired:
                    errors.append("CAMERA_RETIRE_ORDER_OR_DUPLICATE")
                camera_retired.add(capture)
                retirement_last = t
            else:
                if capture not in camera_retired or capture in adapter_retired:
                    errors.append("ADAPTER_RETIRE_ORDER_OR_DUPLICATE")
                adapter_retired.add(capture)
                retirement_last = t
        elif kind == "terminal_ACK":
            counters["terminal_ACK"] += 1
            terminal_last = t
            if len(completed) != 4 or len(adapter_retired) != 4 or len(artifacts) != 4 or counters["terminal_ACK"] != 1:
                errors.append("TERMINAL_ACK_CHAIN_OR_COUNT")
        elif kind == "block":
            begin, end = row["start_step"], row["end_step"]
            if end - begin != 12 or (last_block_end is not None and begin != last_block_end):
                errors.append("MISSING_DUPLICATE_OR_NON_D12_BLOCK")
            last_block_end = end
            counters["business_intervals"] += end - begin
            counters["complete_D12"] += 1
        elif kind == "phase_interval":
            rid = row["robot_id"]
            begin, end = finite(row["begin_s"], "phase begin"), finite(row["end_s"], "phase end")
            if not (0 <= begin <= end <= observed) or begin < phase_end[rid]:
                errors.append("PHASE_TIME_OVERLAP_OR_RANGE")
            phase_times[rid][row["phase"]] += max(0., end - begin)
            phase_end[rid] = end
        elif kind == "source":
            source[row["robot_id"]].append(row)
        elif kind == "planned_route":
            p = planned[row["robot_id"]]
            p["length_m"] += finite(row["route_length_m"], "planned m")
            p["duration_s"] += finite(row["plan_duration_s"], "planned s")
            p["routes"] += 1
        elif kind == "local_clock_start":
            if clock_key(row) in clocks:
                errors.append("DUPLICATE_LOCAL_CLOCK_START")
            clocks[clock_key(row)] = row
        elif kind == "local_clock_end":
            start = clocks.pop(clock_key(row), None)
            wall = outer = ticks = None
            same_domain=start is not None and start.get('clock_domain') is not None and start.get('clock_domain')==row.get('clock_domain')
            if start is not None and not same_domain:start=None
            if start is not None and start.get("monotonic_s") is not None and row.get("monotonic_s") is not None:
                wall = row["monotonic_s"] - start["monotonic_s"]
                if wall < 0:
                    errors.append("LOCAL_CLOCK_REVERSED")
            if start is not None and start.get("outer_counter") is not None and row.get("outer_counter") is not None:
                outer = row["outer_counter"] - start["outer_counter"]
                if outer < 0:
                    errors.append("LOCAL_OUTER_COUNTER_REVERSED")
            if start is not None and start.get('source_step') is not None and row.get('source_step') is not None:
                ticks=row['source_step']-start['source_step']
                if ticks<0:errors.append('LOCAL_SOURCE_CLOCK_REVERSED')
            local_durations.append(dict(binding=list(binding(row)), scope=row["scope"], wall_s=wall,
                outer_updates=outer,source_ticks=ticks,clock_domain=row.get('clock_domain'),
                start_reference=None if start is None else start.get('source_reference'),end_reference=row.get('source_reference'),
                missing_reason=None if wall is not None and outer is not None else "MISSING_MATCHING_CLOCK_FIELDS_OR_DOMAIN"))
        else:
            raise ValueError("unsupported proposed metric event: " + kind)

    for start in clocks.values():
        local_durations.append(dict(binding=list(binding(start)),scope=start['scope'],wall_s=None,
            outer_updates=None,source_ticks=None,clock_domain=start.get('clock_domain'),
            start_reference=start.get('source_reference'),end_reference=None,missing_reason='MISSING_MATCHING_END'))
    clocks.clear()
    for rid, claim in active.items():
        occupancy[rid] += observed - max(0.,claim["t_s"])
    C = len(completed)
    all_complete = C == 4
    completion_times = sorted(row["t_s"] for row in completed.values())
    def area(until):
        return sum(max(0., until - t) / 4. for t in completion_times if t <= until)
    progress = []
    for t, count in sorted(Counter(completion_times).items()):
        progress.append(dict(t_s=t, completed_increment=count,
            completed_total=sum(x <= t for x in completion_times), C=sum(x <= t for x in completion_times)/4.))
    horizon_known = observed is not None and (observed >= H or all_complete)
    auc = area(H)/H if horizon_known else None
    actual = []
    expected_window = meta.get("source_step_window")
    for rid, rows in enumerate(source):
        subtotals = defaultdict(lambda: dict(translation_m=0., abs_yaw_rad=0., segments=0))
        missed = 0
        for before, after in zip(rows, rows[1:]):
            if after["step"] != before["step"] + 1 or before.get("xyz_m") is None or after.get("xyz_m") is None:
                missed += 1
                continue
            group = after["interval_phase"]
            subtotals[group]["translation_m"] += math.dist(before["xyz_m"], after["xyz_m"])
            delta = after["yaw_rad"] - before["yaw_rad"]
            subtotals[group]["abs_yaw_rad"] += abs(math.atan2(math.sin(delta), math.cos(delta)))
            subtotals[group]["segments"] += 1
        complete_sources = bool(rows) and expected_window is not None and [r["step"] for r in rows] == list(range(expected_window[0], expected_window[1]+1)) and not missed and all(r.get("xyz_m") is not None and len(r["xyz_m"])==3 and all(math.isfinite(v) for v in r["xyz_m"]) and math.isfinite(r["yaw_rad"]) for r in rows)
        actual.append(dict(robot_id=rid, status="OBSERVED_COMPLETE_SOURCE_WINDOW" if complete_sources else "UNKNOWN_INCOMPLETE_SOURCE",
            total_translation_m=sum(x["translation_m"] for x in subtotals.values()) if complete_sources else None,
            total_abs_yaw_rad=sum(x["abs_yaw_rad"] for x in subtotals.values()) if complete_sources else None,
            observed_segment_subtotals=dict(subtotals), missing_adjacent_pairs=missed,
            endpoint_straight_line_m=math.dist(rows[0]["xyz_m"], rows[-1]["xyz_m"]) if rows and rows[0].get("xyz_m") is not None and rows[-1].get("xyz_m") is not None else None))
    chain = all_complete and len(receipts) == len(artifacts) == len(camera_retired) == len(adapter_retired) == 4 and counters["terminal_ACK"] == 1
    full_evidence = meta.get("full_episode_evidence",True)
    by_robot_C = [sum(row["robot_id"] == rid for row in completed.values()) for rid in range(2)]
    outcome = meta.get("observed_end_reason", "INCOMPLETE")
    resource = meta.get("resource_closeout_status", "UNKNOWN")
    return dict(schema=SCHEMA["schema"], evidence_level=meta["input_evidence_level"],
        identity={key:meta[key] for key in SCHEMA["identity_required"]+[
            key for key in ('execution_profile','planning_policy','metric_schema') if key in meta]},
        completion=dict(unique_tasks=sorted(completed), task_completion_rate=C/4., per_robot_tasks=by_robot_C,
            all_tasks_complete=all_complete, lifecycle_chain_complete=chain if full_evidence else None,
            episode_success=(chain and not errors and outcome=="TASKS_COMPLETE" and resource=="PASS") if full_evidence and resource!='UNKNOWN' else None,
            projection_scope=meta.get("projection_scope","FULL_DECLARED_EVENT_SCHEMA"),
            completed_task_records=[copy.deepcopy(completed[t]) for t in sorted(completed)],
            per_binding_delivery_count=len(receipts), distinct_completion_receipt_ids=sorted({r["receipt_id"] for r in completed.values()}),
            artifacts=len(artifacts), distinct_pixel_hashes=len({a["rgba_sha256"] for a in artifacts.values()}),
            camera_retirements=len(camera_retired), adapter_retirements=len(adapter_retired)),
        timing=dict(observed_business_s=observed, time_to_all_complete_s=max(completion_times) if all_complete else None,
            right_censored=not all_complete, last_valid_C_s=max(completion_times) if completion_times else None,
            last_delivery_s=delivery_last, last_retirement_s=retirement_last, terminal_ACK_s=terminal_last,
            local_durations=local_durations,
            missing_clock_starts_or_ends=len(clocks)+sum(d["missing_reason"] is not None for d in local_durations), process_costs=copy.deepcopy(meta.get("process_costs",{}))),
        progress=dict(points=progress, evaluation_horizon_s=H, normalized_auc_H=auc,
            observed_area_s=area(observed) if observed is not None else None,
            observed_auc=area(observed)/observed if observed else None,
            horizon_status="OBSERVED_FULL_HORIZON" if observed is not None and observed>=H else "ALL_C_ABSORBING_STATISTICAL_TAIL_NO_EXTRA_PHYSICS" if all_complete else "UNKNOWN_UNOBSERVED_FUTURE",
            statistical_tail_s=max(0., H-observed) if observed is not None and all_complete else 0.),
        cost=dict(policy_euclidean_m_by_robot=[v if decision_observed[rid] else None for rid,v in enumerate(policy_cost)],
            policy_cost_observation=["OBSERVED_DECISION_PROJECTIONS" if v else "UNKNOWN_NO_DECISION_PROJECTION" for v in decision_observed],
            planned_routes_by_robot=[p if p["routes"] else dict(length_m=None,duration_s=None,routes=0,status="UNKNOWN_NO_ROUTE_PROJECTION") for p in planned], actual_AGV=actual,
            scalar_m_plus_rad_plus_s=None),
        workload=dict(phase_seconds_by_robot=[dict(x) if x else None for x in phase_times], ownership_seconds_by_robot=occupancy,
            completion_is_only_task_progress=True, hold_idle_commands_are_not_task_progress=True),
        lifecycle_counts=dict(counters), consistency=dict(errors=errors, passed=not errors),
        outcome=dict(observed_end_reason=outcome, resource_closeout_status=resource,
            failure_facts=copy.deepcopy(meta.get("failure_facts")),
            physical_stop=meta.get("physical_stop","STOP_UNCONFIRMED"),
            engineering_failure_after_C_does_not_erase_confirmed_prefix=True))



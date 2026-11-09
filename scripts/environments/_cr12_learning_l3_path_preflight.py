"""NumPy-only K8 nominal prefix tree, preserving the original path mathematics.

Every local order prefix is evaluated once. No approximate state merging,
sampling, task-mask narrowing, PhysX, Camera, or model is involved. The checked
states are arrival-boundary proxies; actual hold/tracking deviations still
require the unchanged runtime guards.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import copy
import hashlib
import itertools
import json
import multiprocessing
from pathlib import Path
import time

import numpy as np

import _cr12_learning_path_preflight as previous
from _cr12_learning_l3_profile import EPISODE_COUNT, PROFILE_NAME

base = previous.base
PROFILE = PROFILE_NAME
STATUS = 'NOMINAL_LEARNING_L3_PATH_PREFLIGHT_PASS'
DEFAULT_OUTPUT = base.ROOT / 'logs/scan_assignment/20261010_cr12_learning_l3/repro/path_preflight.json'
LearningPathPreflightError = previous.LearningPathPreflightError


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode('utf-8')).hexdigest()


def _branch_job(job, stop=None):
    """One of four independent first-order branches; copy state only at forks."""
    robot_id, first_order, root_values, usd_path, progress = job
    started = time.perf_counter()
    rows, candidate = [], None
    try:
        urdf, colliders, _ = base._read_assets(usd_path)
        model = base.pc.KinematicModel.from_derived_urdf(urdf)
        corners, levers = base._shape_math(model, colliders)
        root = np.asarray(root_values)
        initial = base.pc.scanner_from_ee(model.forward(np.zeros(6), root)['link_6'])
        targets = (base.pc.FrozenPoseTarget(initial).target, initial.copy())

        def visit(state, prefix, order):
            nonlocal candidate
            if stop is not None and stop.is_set():
                raise LearningPathPreflightError('Another finite branch failed; remaining work cancelled')
            sequence = (*prefix, tuple(order))
            candidate = f"r{robot_id}:" + '/'.join(''.join(map(str, item)) for item in sequence)
            parent = None if not prefix else f"r{robot_id}:" + '/'.join(''.join(map(str, item)) for item in prefix)
            start_state = previous._state_record(state, model, root)
            metrics = previous._metrics()
            requests = [previous._advance_nominal_task(state, model, colliders, corners, levers,
                root, targets[task], 2*robot_id+task, metrics) for task in order]
            previous._require(np.array_equal(state['integrator'].initial_q, np.zeros(6)),
                              'A nominal prefix changed the original trust anchor')
            end_state = previous._state_record(state, model, root)
            row = dict(candidate=candidate, parent=parent, robot_id=robot_id,
                episode_count=len(sequence), local_order_prefix=[list(item) for item in sequence],
                start_state_sha256=_digest(start_state), end_state_sha256=_digest(end_state),
                start_integrator_generation=start_state['integrator_generation'],
                end_integrator_generation=end_state['integrator_generation'],
                requests=[{key: request[key] for key in ('task_id', 'ideal_ticks_to_arrival',
                    'stable_samples', 'position_error_m', 'orientation_error_rad')} for request in requests],
                zero_step_handoff=True, original_trust_anchor_preserved=True, **metrics)
            rows.append(row)
            if progress and (len(rows) == 1 or len(rows) % 16 == 0 or len(rows) == 255):
                print(json.dumps(dict(event='nominal_prefix_progress', robot_id=robot_id,
                    first_order=list(first_order), completed=len(rows), total=255,
                    elapsed_seconds=time.perf_counter()-started), sort_keys=True), flush=True)
            if len(sequence) < EPISODE_COUNT:
                for following in previous.ORDERS:
                    branch = copy.deepcopy(state)
                    previous._require(previous._state_record(branch, model, root) == end_state,
                                      'A prefix fork changed physical/controller/clock state')
                    visit(branch, sequence, following)

        visit(previous._new_state(), (), first_order)
        return dict(passed=True, rows=rows, elapsed_seconds=time.perf_counter()-started)
    except Exception as exc:
        if stop is not None:
            stop.set()
        return dict(passed=False, failed_candidate=candidate, error=str(exc),
                    completed_prefixes=len(rows), elapsed_seconds=time.perf_counter()-started)


def _validate_tree(rows):
    """Require the complete, unique fixed tree and exact parent-state handoffs."""
    expected = {f"r{robot}:" + '/'.join(''.join(map(str, order)) for order in sequence)
        for robot in (0, 1) for depth in range(1, EPISODE_COUNT+1)
        for sequence in itertools.product(previous.ORDERS, repeat=depth)}
    by_id = {row['candidate']: row for row in rows}
    previous._require(len(rows) == len(by_id) and set(by_id) == expected,
                      'The K8 qualification must contain every prefix exactly once')
    for row in rows:
        previous._require(len(row['requests']) == 2 and row['zero_step_handoff']
                          and row['original_trust_anchor_preserved'], 'Incomplete prefix evidence')
        if row['parent'] is not None:
            parent = by_id[row['parent']]
            previous._require(row['start_state_sha256'] == parent['end_state_sha256'] and
                row['start_integrator_generation'] == parent['end_integrator_generation'],
                'A child prefix did not inherit the exact nominal parent state')


def run_learning_path_preflight(*, usd_path=base.DEFAULT_USD, instance_specs=None,
                               feasible_mask=None, workers=4, progress=False):
    """Evaluate all 1,020 prefixes/2,040 segments, with at most four CPU workers."""
    previous._require(type(workers) is int and 1 <= workers <= 4, 'CPU worker count must be 1..4')
    previous._require(type(progress) is bool, 'progress must be an explicit bool')
    roots = base._roots(instance_specs)
    mask = base.EXPECTED_MASK if feasible_mask is None else np.asarray(feasible_mask)
    previous._require(mask.dtype == np.bool_ and np.array_equal(mask, base.EXPECTED_MASK),
                      'The complete original fixed-partition mask must remain unchanged')
    urdf, colliders, assets = base._read_assets(usd_path)
    model = base.pc.KinematicModel.from_derived_urdf(urdf)
    corners, levers = base._shape_math(model, colliders)
    cross = base._cross_trust_envelope(model, colliders, corners, levers, roots)
    jobs = [(robot, order, roots[robot].tolist(), str(usd_path), progress)
            for robot in (0, 1) for order in previous.ORDERS]
    results, started = [], time.perf_counter()
    if workers == 1:
        for job in jobs:
            result = _branch_job(job)
            results.append(result)
            if not result['passed']:
                break
    else:
        context = multiprocessing.get_context('spawn')
        with context.Manager() as manager:
            stop = manager.Event()
            with ProcessPoolExecutor(max_workers=workers, mp_context=context) as executor:
                futures = [executor.submit(_branch_job, job, stop) for job in jobs]
                for future in as_completed(futures):
                    results.append(future.result())
    failures = [result for result in results if not result['passed']]
    if failures:
        failure = next((item for item in failures if 'remaining work cancelled' not in item['error']), failures[0])
        raise LearningPathPreflightError(failure['error'], candidate=failure['failed_candidate'])
    rows = sorted([row for result in results for row in result['rows']], key=lambda row: row['candidate'])
    _validate_tree(rows)
    metrics = {key: sum(row[key] for row in rows) for key in ('production_AABB_checks', 'continuous_intervals')}
    for key in previous._metrics():
        if key.startswith('minimum_'):
            metrics[key] = min(row[key] for row in rows)
        elif key.startswith('maximum_'):
            metrics[key] = max(row[key] for row in rows)
    return dict(status=STATUS, passed=True, profile=PROFILE, episode_count=EPISODE_COUNT,
        physics_runtime_performed=False, policy_sampling_performed=False,
        feasible_mask=mask.tolist(), assets=assets, cross_robot_envelope=cross,
        episode_prefix_count=len(rows), nominal_task_segment_count=2*len(rows),
        local_complete_sequence_count=2*(2**EPISODE_COUNT),
        parallel_complete_sequence_combinations=(2**EPISODE_COUNT)**2,
        episode_prefixes=rows, episode_prefixes_sha256=_digest(rows), metrics=metrics,
        workers=workers, elapsed_seconds=time.perf_counter()-started,
        deterministic_stagger_required=False, targets_refrozen=False,
        terminal_proxy='original PoseMonitor arrival plus check_arrived_hold; no Camera/C/receipt simulation',
        contact_force_and_freshness='NOT_EVALUATED; original runtime guards remain mandatory',
        limits=[
            'Every binary local-order prefix through K8 is evaluated; no state merging or seed/action sampling.',
            'Each branch retains q/dq/q_cmd/integrator generation and its original zero-joint trust anchor.',
            'Independent trust-box cross enclosure covers all relative progress and waits, including parallel starts.',
            'Self/ground bounds cover enumerated ideal tracking intervals, not every state in the trust box.',
            'Targets are frozen initial FK targets; native initialized scanner and PhysX deviations require runtime checks.',
            'Additional post-arrival Camera/OFF/idle hold intervals are not simulated by nominal arrival proxies.',
            'No Kit, torch, USD composition, Camera, CUDA, optimizer or physical simulation is imported or executed.'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise FileExistsError(f'Refusing to overwrite existing evidence: {args.output}')
    try:
        result = run_learning_path_preflight(workers=args.workers, progress=True)
        exit_code = 0
    except Exception as exc:
        result = dict(status='PREFLIGHT_BLOCKED', passed=False, profile=PROFILE,
            episode_count=EPISODE_COUNT, physics_runtime_performed=False, policy_sampling_performed=False,
            failed_candidate=getattr(exc, 'candidate', None), error=str(exc))
        exit_code = 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    print(json.dumps(dict(status=result['status'], output=str(args.output))), flush=True)
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())

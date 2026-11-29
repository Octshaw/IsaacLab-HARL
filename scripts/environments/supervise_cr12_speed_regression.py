"""Freeze or run the R5 short reference with the R8 shared servo."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from _cr12_bounded_motion import LocalMotion, frozen_joint_arrays
from _cr12_surface_contract import frozen
from review_cr12_bounded_motion import counter_test
from run_cr12_waypoint_observation import BATCH_SERVO, BATCH_SHORT, J1_GROUP, camera, closeout, observation_fixture, sources

GROUP = J1_GROUP.parent / 's2_b_r5_speed_integration'
R5 = GROUP.parent / 's2_b_r5_a_r5_shared_servo_local/launch01'
ENTRY = Path(__file__).with_name('run_cr12_waypoint_observation.py')


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(folder):
    original = read(R5 / 'frozen.json')
    historical = read(R5 / 'attempt_01/motion_review.json')
    receipt = read(J1_GROUP / 'launch01/attempt_01/loaded_candidate.json')
    assert historical['motion_complete_verified']
    assert read(BATCH_SERVO) == receipt['servo']
    initial = dict(original['initial'], fixed_world_goal=historical['waypoint']['goal_world'])
    speed = dict(original['local_speed'], servo_base=BATCH_SERVO.name,
                 native_joint_rad_s=receipt['speed']['native_joint_rad_s'],
                 actual_joint_guard_rad_s=receipt['speed']['actual_joint_guard_rad_s'])
    fixture = observation_fixture(original['scenario']['horizon'], original['limits']['owned_tree_s'], speed, BATCH_SHORT)
    motion = LocalMotion(initial, speed)
    assert (motion.warm, motion.joint_steps, motion.total) == (240, 502, 1702)
    rows = [motion.at(n) for n in range(motion.total+1)]
    arrays = {key:np.stack([row[key] for row in rows]) for key in ('q', 'v', 'a')}
    count = 0
    with (R5 / 'attempt_01/probe_trace.jsonl').open('rb') as trace:
        for line in trace:
            if b'"r5_reference"' in line[:80]:
                row = json.loads(line)
                count += 1
                assert row['n'] == count
                for key in arrays:
                    np.testing.assert_array_equal(row[key], arrays[key][count])
    assert count == historical['written']//3 and count > 742
    for key in arrays:
        np.testing.assert_array_equal(arrays[key][count:], np.broadcast_to(arrays[key][count], arrays[key][count:].shape))
    folder.mkdir(parents=True, exist_ok=False)
    ref = folder / 'reference.npz'
    np.savez(ref, **arrays)
    f = frozen(fixture, folder)
    f.pop('c1_experiment')
    f.update(initial=initial, local_speed=speed, servo_config=fixture.servo_settings,
             local_experiment=BATCH_SHORT, joint_reference_file=dict(path=ref.relative_to(camera.ROOT).as_posix(),sha256=sha(ref)))
    for k in ('mode','classification','history_record'):
        f[k] = original[k]
    f['direct_input_sha256'].update(sources(BATCH_SHORT))
    for path in [Path(__file__),ref,*[ENTRY.with_name(name) for name in (
            'review_cr12_bounded_motion.py','review_cr12_waypoint_observation.py',
            'supervise_cr12_carrier_poisson_reference.py','_cr12_standard_joint_servo.py')]]:
        f['direct_input_sha256'][path.resolve().relative_to(camera.ROOT).as_posix()] = sha(path)
    camera.atomic_compact_json(folder/'frozen.json',f)
    loaded = frozen_joint_arrays(read(folder/'frozen.json'))
    for key in arrays:
        np.testing.assert_array_equal(loaded[key], arrays[key])
    runtime = SimpleNamespace(profile=fixture, original_play_started_at=0., camera_initialized=True, slots=[],
                              wait_policy=f['wait_policy'], normal_watchdog_s=8., _now=lambda:200000.)
    wait = closeout.active_owner_wait_budget(runtime)
    assert wait['timeout_s']==8 and len(wait['terms'])==1
    cpu = dict(passed=True, r5_submitted_rows_compared=count, frozen_rows=motion.total+1,
               endpoint_extension_identical=True, counter=counter_test(f), resource_eta_overrun=wait,
               peak_reference_rad_s=np.max(abs(arrays['v']),axis=0).tolist())
    camera.atomic_compact_json(folder/'cpu.json',cpu)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','launch'])
    parser.add_argument('label')
    args = parser.parse_args()
    folder = GROUP / 'A' / args.label
    if args.action == 'prepare':
        prepare(folder)
    else:
        f = read(folder/'frozen.json')
        assert read(folder/'cpu.json')['passed'] and f['limits']['soft_resource_wall']
        for name,digest in f['direct_input_sha256'].items():
            assert sha(camera.ROOT/name) == digest,name
        prior = sum(read(path)['elapsed_s'] for path in folder.parent.glob('*/attempt_01/owner.json'))
        camera.run_owned(f,folder/'attempt_01',prior,ENTRY,f['limits']['owned_tree_s'])

"""Freeze and explicitly launch a single representative stationary-base departure arc."""
import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from _cr12_bounded_motion import LocalMotion, load_speed
from _cr12_multi_robot_runtime import pc, plain
from _cr12_surface_contract import frozen
from review_cr12_bounded_motion import counter_test
from run_cr12_waypoint_observation import CANDIDATE_T, J1_EXPERIMENT, J1_GROUP, LONG_EXPERIMENT, SHARED_EXPERIMENT, SHARED_SERVO, WaypointRuntime, camera, closeout, observation_fixture, sources

ROOT=camera.ROOT
GROUP=ROOT/'logs/scan_assignment/s2_b_r5_a_r2_hold_observation'
T_GROUP=GROUP.parent/'s2_b_r5_a_r4_candidate_t'
SHARED_GROUP=GROUP.parent/'s2_b_r5_a_r5_shared_servo_local'
R1=GROUP.parent/'s2_b_r5_a_r1_representative_motion/launch01/frozen.json'
ENTRY=Path(__file__).with_name('run_cr12_waypoint_observation.py')
READ=lambda path:json.loads(path.read_bytes())


def budget_checks(f):
    cfg=f['initial']['waypoint_observation']
    runtime=SimpleNamespace(original_play_started_at=100.,profile=SimpleNamespace(LIMITS=f['limits']),
        camera_initialized=False,camera_initial_started=None,camera_team=None,slots=[],wait_policy=f['wait_policy'],
        normal_watchdog_s=f['normal_watchdog_s'],_now=lambda:100.+cfg['expected_play_s']+1)
    wait=closeout.active_owner_wait_budget(runtime)
    assert wait['timeout_s']==8. and {i['scope'] for i in wait['terms']}=={'PLAY','NORMAL_ENGINEERING_WATCHDOG'}
    play_end=runtime.original_play_started_at+f['limits']['playing_s']
    runtime._failed_closeout_budget=dict(earlier_closing_started_s=None,closing_seconds=60.,closing_reserve_s=5.,
        owned_hard_deadline_s=play_end+90.,owned_reserve_s=10.,cumulative_hard_deadline_s=play_end+90.,cumulative_reserve_s=10.,
        play_hard_deadline_s=play_end,source='cpu',clock_domain='test')
    runtime.failure_at_s=play_end+.1
    runtime.failed_closeout_deadlines=None
    cleanup=WaypointRuntime._refresh_failure_deadlines(runtime)
    assert cleanup['soft_deadline_s']==runtime.failure_at_s+55. and 'PLAY' not in cleanup['hard_deadlines_s']
    assert WaypointRuntime.begin_waypoint_closeout(runtime)==cleanup
    return dict(after_eta=wait,after_play=cleanup)


def prepare(folder,remaining,*,candidate_t=False,shared=False):
    derived=candidate_t or shared
    old=READ(GROUP/'launch01/frozen.json' if derived else R1)
    initial=old['initial'].copy()
    speed=load_speed()
    assert old['local_speed']==speed and initial['segments']==['A']
    original=LocalMotion(initial,speed)
    if derived:
        observation=dict(initial['waypoint_observation'])
        throughput=READ(GROUP/'r2_endpoint.json')['wall']['mean']
        if candidate_t:
            speed=dict(speed,joint_acceleration_rad_s2=.2)
        else:
            speed=dict(speed,servo_base=SHARED_SERVO.name)
    else:
        observation=dict(initial_hold_steps=240,expected_hold_steps=600,max_hold_steps=960)
        throughput=1.71
    initial['waypoint_observation']=observation
    motion=LocalMotion(initial,speed)
    observation['expected_play_s']=math.ceil((motion.warm+motion.joint_steps+observation['expected_hold_steps']+1)*throughput)
    assert original.joint_steps==502 and motion.joint_steps==(697 if candidate_t else 502)
    # p95 1.703 s over R1. Use 1.95 s for the full window, plus W8 and startup/cleanup.
    minimum=math.ceil((motion.total+1)*1.95)+8+120
    if remaining<minimum:
        raise ValueError('Maximum observation, one next feedback, W8 and closing exceed remaining owned budget')
    owned=minimum if derived else remaining
    experiment=SHARED_EXPERIMENT if shared else CANDIDATE_T if candidate_t else None
    fixture=observation_fixture(12*math.ceil((motion.total+24)/12),owned,speed,experiment)
    folder.mkdir(parents=True,exist_ok=False)
    f=frozen(fixture,folder)
    f.pop('c1_experiment',None)
    f.update(initial=initial,local_speed=speed,mode='bounded_motion',servo_config=fixture.servo_settings,
             classification='LOCAL_DEPARTURE_WAYPOINT_OBSERVATION',history_record=initial['source'])
    if derived:
        f['local_experiment']=experiment
        assert all(f[k]==old[k] for k in ('asset_sha256','wait_policy','normal_watchdog_s','history_record'))
        assert {k for k in initial if initial[k]!=old['initial'][k]}=={'waypoint_observation'}
        assert {k for k in observation if observation[k]!=old['initial']['waypoint_observation'][k]}=={'expected_play_s'}
    f['direct_input_sha256'].update(sources(experiment))
    for p in (Path(__file__),Path(__file__).with_name('review_cr12_waypoint_observation.py'),
              Path(__file__).with_name('review_cr12_bounded_motion.py')):
        f['direct_input_sha256'][p.resolve().relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    camera.atomic_compact_json(folder/'frozen.json',plain(f))
    disk=READ(folder/'frozen.json')
    assert disk==plain(f)
    if shared:
        assert disk['servo_config']==dict(READ(SHARED_SERVO),max_velocity_rad_s=.8)
        for key in ('kp','joint_names','drive_type','effort_limit','implicit_stiffness','implicit_damping','max_velocity_rad_s'):
            assert disk['servo_config'][key]==old['servo_config'][key]
    else:
        assert disk['servo_config']==old['servo_config']
    law=LocalMotion(disk['initial'],disk['local_speed'])
    for n in range(1,law.total+1):
        k=min(original.total,max(1,n-law.warm+original.warm))
        assert plain(law.at(n))==plain(motion.at(n))
        if not candidate_t:
            for key in ('q','v','a'):
                np.testing.assert_array_equal(law.at(n)[key],original.at(k)[key])
    assert disk['limits']['init_physics']==4 and disk['limits']['cumulative_tree_s']==(7200 if shared else 5400 if candidate_t else 3600)
    assert disk['limits']['measurement_intervals']>=motion.total
    start=None
    count=0
    for j in range(121):
        start,count,span,done=pc.stable_waypoint_sample(start,count,j/120.,True,.002,pc.ANGLE_TOLERANCE,.01)
        assert done==(j==120)
    assert pc.stable_waypoint_sample(start,count,121/120.,True,.002,pc.ANGLE_TOLERANCE,.01001)[1]==0
    cpu=dict(passed=True,reference_rows=motion.total,physics_sources=motion.total+1,maximum_estimate_s=minimum,
             budget=budget_checks(disk),counter=counter_test(disk),reference_identity='R1 exact q/v/a; shifted warm and fixed endpoint',
             startup_and_close_s=120,expected_play_s=observation['expected_play_s'],limits=disk['limits'])
    if derived:
        refs=[law.at(k) for k in range(law.warm,law.warm+law.joint_steps+1)]
        for ref,q in zip((refs[0],refs[-1]),(initial['q'],initial['joint_endpoint'])):
            np.testing.assert_allclose(ref['q'],q,rtol=0,atol=1.e-14)
            assert not np.any(ref['v']) and not np.any(ref['a'])
        peaks={key:np.degrees(np.max(np.abs([r[key] for r in refs]),axis=0)).tolist() for key in ('v','a')}
        want=[29.9674,22.0579] if shared else [21.5833,11.4421]
        np.testing.assert_allclose([peaks['v'][5],peaks['a'][5]],want,rtol=0,atol=.0001)
        assert law.warm==240 and law.total-law.warm-law.joint_steps==960 and law.total==(1702 if shared else 1897)
        cpu.update(reference_identity='R2 exact q/v/a, all intervals' if shared else 'R2 frozen geometry; Candidate T quintic',expected_full_owned_s=(law.total+1)*throughput+120.,
                   estimated_seconds_per_source=throughput,joint_steps=law.joint_steps,reference_peaks_degrees=peaks,
                   movement_seconds=law.joint_steps*pc.DT)
    camera.atomic_compact_json(folder/'cpu.json',plain(cpu))
    print('CPU PASS',motion.total,'submissions, final source',motion.total+1,'maximum planning estimate',minimum)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','launch'])
    parser.add_argument('label',choices=['launch01','launch02','launch03'])
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--candidate-t',action='store_true')
    mode.add_argument('--shared-servo',action='store_true')
    mode.add_argument('--long-motion',action='store_true')
    mode.add_argument('--shared-j1',action='store_true')
    args=parser.parse_args()
    group=SHARED_GROUP if args.shared_servo else T_GROUP if args.candidate_t else GROUP
    if args.long_motion:
        group=GROUP.parent/'s2_b_r5_a_r6_shared_servo_long_motion'
    if args.shared_j1:
        group=J1_GROUP
    folder=group/args.label
    attempts=sorted(group.glob('*/attempt_01/preflight.json'))
    if len(attempts)!=int(args.label[-2:])-1:
        raise ValueError('Attempt ledger mismatch')
    if attempts and not (group/(args.label+'_engineering_repair.json')).is_file():
        raise ValueError('Missing diagnosed engineering repair')
    prior=sum(READ(p.with_name('owner.json'))['elapsed_s'] for p in attempts)
    if args.shared_servo or args.long_motion or args.shared_j1:
        budget=READ(group/'work_budget.json')
        remaining=min(7200.-prior,budget['deadline_unix']-time.time()-budget['review_reserve_s'])
    else:
        remaining=(5400. if args.candidate_t else 3600.)-prior
    if args.action=='prepare':
        if args.shared_j1:
            from prepare_cr12_shared_j1 import prepare_shared_j1
            prepare_shared_j1(folder,remaining)
        elif args.long_motion:
            from prepare_cr12_long_motion import prepare_long
            prepare_long(folder,remaining)
        else:
            prepare(folder,remaining,candidate_t=args.candidate_t,shared=args.shared_servo)
    else:
        f=READ(folder/'frozen.json')
        cpu=READ(folder/'cpu.json')
        owned=f['limits']['owned_tree_s']
        assert cpu['passed'] and remaining>=owned>=cpu['maximum_estimate_s']
        assert f.get('local_experiment')==(J1_EXPERIMENT if args.shared_j1 else LONG_EXPERIMENT if args.long_motion else SHARED_EXPERIMENT if args.shared_servo else CANDIDATE_T if args.candidate_t else None)
        camera.run_owned(f,folder/'attempt_01',prior,ENTRY,owned)

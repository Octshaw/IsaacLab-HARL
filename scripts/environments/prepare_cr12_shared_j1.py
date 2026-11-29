"""Prepare the R7 J1 candidate on the byte-identical R6 reference, CPU only."""
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import numpy as np

from _cr12_bounded_motion import LocalMotion, frozen_joint_arrays
from _cr12_multi_robot_runtime import pc, plain
from _cr12_surface_contract import frozen
from review_cr12_bounded_motion import counter_test
from review_cr12_waypoint_observation import examine
from run_cr12_waypoint_observation import J1_EXPERIMENT, J1_GROUP, J1_SERVO, camera, observation_fixture, sources
from supervise_cr12_waypoint_observation import budget_checks

ROOT=camera.ROOT
R6=J1_GROUP.parent/'s2_b_r5_a_r6_shared_servo_long_motion/launch01'
DRAFT=J1_GROUP.parent/'s2_b_r5_a_r7_shared_servo_review/shared_servo_draft.json'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_shared_j1(folder,remaining):
    prior=read(R6/'frozen.json')
    receipt=read(R6/'attempt_01/loaded_candidate.json')
    review=read(R6/'attempt_01/motion_review.json')
    assert receipt['servo']==prior['servo_config'] and receipt['speed']==prior['local_speed']
    assert review['motion_complete_verified'] and review['source_boundaries']==1697
    owned=prior['limits']['owned_tree_s']
    if remaining<owned:
        raise ValueError('Remaining time cannot cover the reference and cleanup reserves')
    speed=dict(receipt['speed'],servo_base=J1_SERVO.name)
    fixture=observation_fixture(prior['scenario']['horizon'],owned,speed,J1_EXPERIMENT)
    cfg=fixture.servo_settings
    base=receipt['servo']
    draft=read(DRAFT)
    assert base.keys()==cfg.keys() and all(cfg[k]==base[k] for k in base if k not in ('identity','kd'))
    assert all(cfg[k]==draft[k] for k in base if k not in ('identity','max_velocity_rad_s'))
    assert (base['kd'][0],cfg['kd'][0])==(4.34745310495818,15.669083617937714) and cfg['kd'][1:]==base['kd'][1:]
    assert speed['robot_ids']==[0,1,2] and cfg['joint_names']==['joint_'+str(i) for i in range(1,7)]
    folder.mkdir(parents=True,exist_ok=False)
    local=folder/'reference.npz'
    shutil.copyfile(R6/'reference.npz',local)
    sha=digest(local)
    assert sha==digest(R6/'reference.npz')==read(R6/'cpu.json')['reference_sha256']
    f=frozen(fixture,folder)
    f.pop('c1_experiment',None)
    for k in ('initial','mode','classification','history_record'):
        f[k]=prior[k]
    f.update(local_speed=speed,servo_config=cfg,local_experiment=J1_EXPERIMENT,
             joint_reference_file=dict(path=local.relative_to(ROOT).as_posix(),sha256=sha,
                                       source=(R6/'reference.npz').relative_to(ROOT).as_posix()))
    f['direct_input_sha256'].update(sources(J1_EXPERIMENT))
    for p in [Path(__file__),Path(__file__).with_name('supervise_cr12_waypoint_observation.py'),
              Path(__file__).with_name('review_cr12_waypoint_observation.py'),Path(__file__).with_name('review_cr12_bounded_motion.py'),
              Path(__file__).with_name('_cr12_standard_joint_servo.py'),DRAFT,local]:
        f['direct_input_sha256'][p.resolve().relative_to(ROOT).as_posix()]=digest(p)
    camera.atomic_compact_json(folder/'frozen.json',f)
    disk=read(folder/'frozen.json')
    for k in prior:
        if k not in ('run_group','direct_input_sha256','servo_config','local_speed','local_experiment','attempt_index'):
            assert prior[k]==disk[k],k
    law=LocalMotion(disk['initial'],disk['local_speed'],frozen_joint_arrays(disk))
    with np.load(R6/'reference.npz',allow_pickle=False) as ref:
        for n in range(law.total+1):
            row=law.at(n)
            for k in ('q','v','a'):
                np.testing.assert_array_equal(row[k],ref[k][n])
    assert (law.warm,law.joint_steps,law.total)==(240,496,1696)
    # Exercise the independent observer on a labeled CPU fixture that qualifies
    # from the endpoint onward. The counter also exercises the full 1697-source cap.
    goal=np.asarray(disk['initial']['fixed_world_goal'])
    link=goal@pc.inverse_pose(pc.T_ES)
    end=law.warm+law.joint_steps
    def qualifying_rows():
        for step in range(1,end+122):
            k=step-1
            ref=law.at(k)
            sample=dict(clock=[step,step/120],body_poses=dict(agv=np.eye(4),link_6=link),q=ref['q'],dq=ref['v'])
            yield dict(event='m2_source_boundary',samples=[None,sample,None])
    with TemporaryDirectory() as tmp:
        temp=Path(tmp)
        shutil.copyfile(folder/'frozen.json',temp/'preflight.json')
        check=examine(temp,records=qualifying_rows())
    assert check['first_inside_hold_steps']==0 and check['stable_hold_steps']==120 and check['best_count']==121
    rate=review['first_to_last_source_wall_s']/1696
    cpu=dict(passed=True,only_physical_change={'J1_Kd_Nm_s_rad':[base['kd'][0],cfg['kd'][0]]},
             reference=disk['joint_reference_file'],arrays_equal=['q','v','a'],rows_per_array=1697,
             initialization_world_goal_and_guards_equal=True,maximum_per_robot=law.total,maximum_team=3*law.total,
             last_source=1697,endpoint_source=737,endpoint_observations_at_cap=961,
             reviewer_synthetic_earliest_window_source=end+121,reviewer_synthetic_scope='historical_endpoint_only',
             counter=counter_test(disk),budgets=budget_checks(disk),
             r6_seconds_per_interval=rate,full_estimate_with_start_close_s=1697*rate+120,
             maximum_estimate_s=owned,review_reserve_s=read(J1_GROUP/'work_budget.json')['review_reserve_s'])
    camera.atomic_compact_json(folder/'cpu.json',plain(cpu))
    print('CPU PASS. Reference SHA256',sha,'maximum submissions',law.total,'/robot, last source',1697)

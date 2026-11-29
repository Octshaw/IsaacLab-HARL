"""Assemble a versioned N4 from the screened front/rear panel candidates."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from analyze_cr12_surface_domain import CONFIG,POOL,Study,domain,imaging,read
from _cr12_layout_b_scenario import SURFACE_ID
from _cr12_scan_task_input import TASK_SOURCE
from generate_mesh_viewpoint_csv import _write_csv

EVIDENCE=Path(__file__).resolve().parents[2]/'logs/scan_assignment/20261125_m3n4_r6'
SELECTION=[('supplement',0),('roll',9),('roll',7),('supplement',5)]


def build():
    combined_pool()
    sources={'pool':POOL,'supplement':POOL.with_name('cr12_skin_supplement_v1.csv'),'roll':POOL.with_name('cr12_skin_roll_options_v1.csv')}
    analyses={'pool':read(EVIDENCE/'stations_triangles.json'),'supplement':read(EVIDENCE/'supplement_stations.json'),
              'roll':read(EVIDENCE/'roll_all.json')}
    controlled=read(EVIDENCE/'roll_stations.json')
    rows=[]
    scene=Study(1).scene
    for task,(name,cid) in enumerate(SELECTION):
        with sources[name].open() as stream:
            rows.append(dict(list(csv.DictReader(stream))[cid],id=str(task)))
    final=POOL.with_name('cr12_skin_n4_v1.csv')
    _write_csv(final,rows)
    taskset,reg,im=imaging(final,scene)
    reg['scene_ref']=SURFACE_ID
    tasks,pairs,inventory=[],[],[]
    for task,(name,cid) in enumerate(SELECTION):
        target=im['tasks'][task]
        goal=np.array(target['execution_scanner_world'],dtype='<f8')
        sha=hashlib.sha256(goal.tobytes()).hexdigest()
        trials=[r for r in analyses[name] if r['candidate_id']==cid]
        source=f'{name}/{cid}'
        valid=[r for r in trials if 'candidate_robots' in r]
        tasks.append(dict(task_id=task,candidate=source,world_goal_sha256=sha,station_xyzyaw=valid[0]['station']))
        for robot in range(3):
            eligible=[r for r in valid if robot in r['candidate_robots']]
            record=dict(robot_id=robot,task_id=task,candidate=source,camera_world=target['desired_camera_world'],
                        scanner_world=goal.tolist(),stations_examined=len(trials),native='UNKNOWN')
            if eligible:
                preferred=[r for r in controlled if name=='roll' and r['candidate_id']==cid and robot in r.get('candidate_robots',[])]
                best=min(preferred or eligible,key=lambda r:r['routes'][robot]['nominal_submissions'])
                pair=dict(robot_id=robot,task_id=task,world_goal_sha256=sha,station_xyzyaw=best['station'],
                          station_frame='WORLD / AGV link origin',station_source='R6 source geometry and direct first-route screen',
                          endpoint_seed=best['endpoint_seed'])
                pairs.append(pair)
                record.update(status='CPU_CANDIDATE',pair=pair,first_route_screen=best['routes'][robot],
                              branch=best['branch'],endpoint_and_intermediate=best['trials'][-1])
            else:
                record.update(status='NO_ACCEPTED_SAMPLED_STATION',route_passes=sum(r['routes'][robot]['base_screen'] for r in trials))
            inventory.append(record)
    origin=scene._document
    domain.save(CONFIG/'scene.json',dict(schema='cr12_layout_b_surface_tasks_v1',scenario_id=SURFACE_ID,
        E=1,M=3,N=4,robots=origin['robots'],workpiece=origin['workpiece'],registration=reg,tasks=tasks,
        task_source=dict(origin['task_source'],path=final.relative_to(TASK_SOURCE).as_posix(),
                         sha256=taskset.source_sha256,taskset_sha256=taskset.taskset_sha256)))
    domain.save(CONFIG/'execution.json',dict(schema='cr12_scan_execution_map_v1',scene_ref=SURFACE_ID,
        taskset_sha256=taskset.taskset_sha256,ordered_robot_ids=['cr12_0','cr12_1','cr12_2'],
        pair_semantics='complete_allowed_set',feasibility_source='R6_CPU_FIRST_STATION',positioning_version='layout_b_training_a2_v1',pairs=pairs))
    domain.save(CONFIG/'pair_inventory.json',inventory)
    print([(p['robot_id'],p['task_id']) for p in pairs])


def combined_pool():
    rows=[]
    index=[]
    for name,path in [('pool',POOL),('supplement',POOL.with_name('cr12_skin_supplement_v1.csv'))]:
        with path.open() as stream:
            for row in csv.DictReader(stream):
                index.append(dict(candidate_id=len(rows),source_manifest=name+'_manifest.json',source_id=int(row['id'])))
                rows.append(dict(row,id=str(len(rows))))
    _write_csv(POOL.with_name('cr12_skin_all32_v1.csv'),rows)
    domain.save(CONFIG/'pool_index.json',index)


def roll_options():
    from scipy.spatial.transform import Rotation
    with POOL.open() as stream: pool=list(csv.DictReader(stream))
    rows=[]
    manifest=[]
    for deg in (0,-35,35,-90,90):
        for cid in (3,4,12,19):
            r=pool[cid].copy()
            R=Rotation.from_quat([float(r[k]) for k in ('qx','qy','qz','qw')])*Rotation.from_euler('x',deg,degrees=True)
            r.update({k:format(v,'.12g') for k,v in zip(('qx','qy','qz','qw'),R.as_quat())})
            r['id']=str(len(rows))
            rows.append(r)
            manifest.append(dict(id=int(r['id']),parent=cid,roll_deg=deg))
    _write_csv(POOL.with_name('cr12_skin_roll_options_v1.csv'),rows)
    domain.save(CONFIG/'roll_sources.json',manifest)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--roll-options',action='store_true')
    if parser.parse_args().roll_options:
        roll_options()
    else:
        build()

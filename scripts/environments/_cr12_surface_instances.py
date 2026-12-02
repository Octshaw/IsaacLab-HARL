"""Materialize immutable local task/plan identities from a prepared scan pool."""
import csv
import hashlib
import json
import random
import tempfile
from pathlib import Path

from _cr12_layout_b_scenario import PREPARED_ID
from _cr12_scan_task_input import load_taskset_csv

CONFIG = Path(__file__).parent/'configs/cr12_m3n4_surface_v1'
CACHE = Path(__file__).resolve().parents[2]/'logs/scan_assignment/s5_surface_instances'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def preparation_inputs():
    from _cr12_arm_link_gravity import CONFIG as gravity
    from _cr12_speed_integration import MOTION
    from _cr12_surface_contract import FORCE_CONFIG, STARTUP_INPUT
    template=json.loads((CONFIG/'s2a_r5b_execution.json').read_bytes())
    sources=(CONFIG/'scene.json', CONFIG/'s2a_r5b_execution.json', CONFIG/template['departure_file'],
             CONFIG/'final_targets.json', CONFIG/'roll_sources.json', STARTUP_INPUT, FORCE_CONFIG, gravity,
             MOTION, CONFIG.parent/'cr12_carrier_direct_v1.json', CONFIG.parent/'trackscan_sharp49_ideal_v1.json')
    return {p.name:digest(json.dumps(json.loads(p.read_bytes()),sort_keys=True,separators=(',',':')).encode())
            for p in sources}


def select_tasks(tasks, robots, n, seed, episode, mode):
    if mode not in ('fixed','random') or episode < 0:
        raise ValueError('Expected fixed/random sampling and a nonnegative episode')
    eligible = [row for row in tasks if any(p['robot_id'] in robots for p in row['plans'])]
    generation = 0 if mode=='fixed' else episode
    return random.Random(f'{seed}/{generation}').sample(eligible,n)


def materialize(pool_file, robots, count, seed, episode, mode, expected, cache=CACHE):
    from generate_mesh_viewpoint_csv import _write_csv
    path = Path(pool_file)
    raw = path.read_bytes()
    if digest(raw)!=expected:
        raise ValueError('Prepared pool differs from training selection')
    pool = json.loads(raw)
    if pool['preparation_inputs'] != preparation_inputs():
        raise ValueError('S4 inputs differ from the prepared pool')
    poses_path = path.with_name('viewpoints.csv')
    poses_raw = poses_path.read_bytes()
    if digest(poses_raw)!=pool['viewpoints_sha256']:
        raise ValueError('Pool viewpoints changed')
    poses = list(csv.DictReader(poses_raw.decode('utf-8-sig').splitlines()))
    chosen = select_tasks(pool['tasks'],set(robots),count,seed,episode,mode)
    scene = json.loads((CONFIG/'scene.json').read_bytes())
    execution = json.loads((CONFIG/'s2a_r5b_execution.json').read_bytes())
    if list(robots)!=[row['robot_id'] for row in scene['robots']]:
        raise ValueError('Robot identities differ from prepared station layout')
    ids = [row['global_id'] for row in chosen]
    manifest = dict(pool_sha256=expected,local_to_global=ids,seed=seed,
                    draw=episode if mode=='random' else 0,mode=mode)
    cache.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        folder = Path(tmp)/'instance'
        folder.mkdir()
        rows = []
        pairs = []
        departures = {}
        tasks = []
        for local,row in enumerate(chosen):
            pose = poses[row['global_id']]
            if int(pose['id'])!=row['global_id']:
                raise ValueError('Pool pose identity mismatch')
            rows.append(dict(pose,id=str(local)))
            tasks.append(dict(task_id=local,world_goal_sha256=row['world_goal_sha256']))
            for plan in row['plans']:
                robot = plan['robot_id']
                if robot in robots:
                    pairs.append(dict(tasks[-1],robot_id=robot,station_xyzyaw=plan['station_xyzyaw'],
                                      station_frame='WORLD / AGV link origin',station_source='S5 offline primary',
                                      endpoint_seed=plan['endpoint_seed']))
                    departures[f'r{robot}_t{local}']=plan['departure']
        csv_path=folder/'viewpoints.csv'
        _write_csv(csv_path,rows)
        source=scene['task_source']
        taskset=load_taskset_csv(csv_path,reference_frame=source['reference_frame'],scanner_frame=source['scanner_frame'])
        sha=taskset.taskset_sha256
        source.update(path=csv_path.name,sha256=taskset.source_sha256,taskset_sha256=sha)
        scene.update(scenario_id=PREPARED_ID,N=count,tasks=tasks,instance=manifest)
        scene['registration'].update(scene_ref=PREPARED_ID,taskset_sha256=sha)
        execution.update(scene_ref=PREPARED_ID,taskset_sha256=sha,pairs=pairs,departure_file='departures.json',
                         feasibility_source='S5_CPU_SAMPLED_GEOMETRY_AND_S4_NOMINAL_MOTION')
        for name,doc in [('scene.json',scene),('execution.json',execution),('departures.json',departures)]:
            (folder/name).write_text(json.dumps(doc,separators=(',',':'),allow_nan=False),encoding='utf8')
        files=sorted(folder.iterdir())
        key=digest(''.join(digest(f.read_bytes()) for f in files).encode())
        final=cache/key
        try:
            folder.rename(final)
        except OSError:
            if not final.is_dir() or any(f.read_bytes()!=(final/f.name).read_bytes() for f in files):
                raise
    return final/'execution.json'

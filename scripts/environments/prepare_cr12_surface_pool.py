"""Prepare primary plans for a visible_skin_region candidate CSV against the S4 motion profile."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from analyze_cr12_surface_domain import imaging
from generate_mesh_viewpoint_csv import _write_csv
from prepare_cr12_execution_domain import CONFIG, SurfaceStudy, pc, read, se2_pose
from _cr12_point_to_point import peer_disks, select
from _cr12_reselected_control import ActualStartReference
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_bounded_motion import duration
from _cr12_surface_instances import preparation_inputs


def route_seconds(path, work):
    seconds = 0.
    for a, b in zip(path, path[1:]):
        angle = abs((b[3]-a[3]+np.pi) % (2*np.pi)-np.pi)
        seconds += max(duration(np.linalg.norm(np.subtract(a[:2], b[:2])),
                                work['carrier_reference_m_s'], work['carrier_acceleration_m_s2']),
                       duration(angle, work['yaw_reference_rad_s'], work['yaw_acceleration_rad_s2']))
    return seconds


def prepare(folder, scene_result):
    template = read(CONFIG/'s2a_r5b_execution.json')
    carrier = read(CONFIG.parent/'cr12_carrier_direct_v1.json')
    scene = load_training_scenario(CONFIG/'s2a_r5b_execution.json', 120, carrier)
    studies = [SurfaceStudy(r, scene) for r in range(scene.robot_count)]
    from _cr12_offline_positioning import PositioningStudy
    paths_study = PositioningStudy(scene, read(scene_result)['carrier_configuration']['evidence'])
    peers = [peer_disks(s.parked, s.robot) for s in studies]
    bounds = scene._document['workpiece']['expected_world_bounds']
    departures = read(CONFIG/template['departure_file'])
    previous = read(CONFIG/'final_targets.json')
    rolls = read(CONFIG/'roll_sources.json')
    metadata = read(folder/'generation.json')['generation_stats']['candidates']
    with (folder/'candidates.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    anchors = []
    for row, item in zip(rows, metadata, strict=True):
        normal = np.array(item['normal_world'])
        compatible = [p for p in previous if np.dot(np.array(p['camera_world'])[:3,0], normal)<0]
        anchor = min(compatible, key=lambda p: np.linalg.norm(
            np.array(p['camera_world'])[:3,3]-item['camera_world_m']))
        anchors.append(anchor['task_id'])
        source, index = anchor['candidate'].split('/')
        deg = rolls[int(index)]['roll_deg'] if source=='roll' else 0
        keys = ('qx','qy','qz','qw')
        rotated = Rotation.from_quat([float(row[k]) for k in keys])*Rotation.from_euler('x',deg,degrees=True)
        row.update({k:format(v,'.12g') for k,v in zip(keys,rotated.as_quat())})
    _write_csv(folder/'viewpoints.csv', rows)
    _, _, targets = imaging(folder/'viewpoints.csv',scene)
    tasks = []
    for t, (item, target, anchor) in enumerate(zip(metadata, targets['tasks'], anchors, strict=True)):
        goal = np.array(target['execution_scanner_world'])
        delta = goal[:2,3]-scene.world_goal(anchor)[:2,3]
        plans = []
        rejected = {}
        for r, study in enumerate(studies):
            station = np.array(scene.station(r,anchor))
            station[:2] += delta
            path = select(scene.initial_station(r),station,bounds,peers[r],scene.route_planner,scene.coordinate_domain_m)
            if not path['waypoints']:
                rejected[r] = path['selection']
                continue
            base = se2_pose(*station)
            waypoint = np.array(departures[f'r{r}_t{anchor}'])
            try:
                ref = ActualStartReference(study.sample(np.zeros(6),base),goal,study.model,pc.JOINT_LIMITS,
                                           scene.endpoint_seeds[r,anchor],scenario=scene,robot=r)
            except pc.PoseCheckError as exc:
                rejected[r] = str(exc)
                continue
            fractions = np.linspace(0,1,7)
            errors = study.geometry(station,waypoint,'TRANSPORT_JOINT_HOLD')['failures']
            for start in (np.zeros(6),waypoint):
                for fraction in fractions:
                    if errors:
                        break
                    errors = study.geometry(station,start+fraction*(ref.q1-start))['failures']
            if errors:
                rejected[r] = errors[0]
                continue
            primary=dict(robot_id=r,station_xyzyaw=station.tolist(),endpoint_seed=ref.q1.tolist(),
                              departure=waypoint.tolist(),fk_error=list(ref.endpoint_error),
                              route_length_m=path['length_m'],route_s=route_seconds(path['waypoints'],ref.work),
                              arm_intervals=ref.reference_steps,route_selection=path['selection'])
            checked=paths_study.check_plan(r,goal,primary,full_mounted=True)
            if not checked['passed']:
                rejected[r]=checked
                continue
            plans.append(primary)
        tasks.append(dict(global_id=t,reference=item['target_world_m'],side=item['side'],first_face=item['face'],
                          center_z_m=item['center_z_m'],anchor=anchor,
                          world_goal_sha256=hashlib.sha256(goal.astype('<f8').tobytes()).hexdigest(),
                          plans=plans, rejected=rejected))
        if t%15==0:
            print(t,Counter(len(x['plans']) for x in tasks),flush=True)
    if len({tuple(x['reference']) for x in tasks})!=len(tasks):
        raise ValueError('Duplicated independent surface target')
    (folder/'pool.json').write_text(json.dumps(dict(tasks=tasks,preparation_inputs=preparation_inputs(),viewpoints_sha256=hashlib.sha256(
        (folder/'viewpoints.csv').read_bytes()).hexdigest()),separators=(',',':'),allow_nan=False),encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--scene-result',type=Path,required=True,
                        help='Composed-scene result containing the authored collider snapshots')
    args=parser.parse_args()
    prepare(args.folder,args.scene_result)

"""Reproduce S5 pool, OPEN, nominal schedule and route evidence on CPU."""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

# The existing fixture installs the CPU package paths without importing Isaac Kit.
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'source/isaaclab_tasks/test'))
from test_cr12_layout_b_integration import Fixture
from _cr12_bounded_continuous_training import BoundedTrainingEpisode
from _cr12_bounded_motion import duration
from _cr12_bounded_training_config import TrainingConfig
from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge
from _cr12_point_to_point import peer_disks, select
from _cr12_surface_instances import select_tasks
from _cr12_task_station_planar_contract import compile_trajectory
from prepare_cr12_surface_pool import SurfaceStudy, pc, route_seconds, se2_pose
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_models import build_capacity_models
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningProfileV1


def extrema(values):
    return [float(f(values)) for f in (np.min, np.median, np.max)]


def graph(tasks, robots):
    sets = [{t['global_id'] for t in tasks if any(p['robot_id']==r for p in t['plans'])} for r in robots]
    counts = Counter(len(t['plans']) for t in tasks)
    return dict(tasks=len(tasks), coverage=len(set.union(*sets)), degrees=dict(sorted(counts.items())),
                density=sum(map(len,sets))/(len(robots)*len(tasks)), by_robot=list(map(len,sets)),
                shared=sum(v for k,v in counts.items() if k>1), exclusive=counts[1],
                intersections={f'{r}/{s}':len(sets[r]&sets[s]) for r in robots for s in robots if r<s},
                sides=dict(Counter(t['side'] for t in tasks)))


def open_episode(contract, cfg, ordinal):
    scene=contract.load_scenario()
    f=Fixture(scenario=scene,build_bridge=False)
    try:
        bridge=f.bridge=MultiRobotLifecycleBridge(run_instance_id=f'CPU_S5_{ordinal}',
            problem_provider=scene.assignment_problem,camera_team=f.team,on_new_binding=lambda *a:None,
            camera_config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.),arm_reach_m=3.,
            scenario=scene,proposal_method=contract.METHOD,business_interval_limit=contract.BUSINESS_INTERVAL_LIMIT,
            episode_horizon=contract.training_horizon)
        samples=f.samples(1)
        problem=scene.assignment_problem(samples)
        capacity=PolicyCapacity(*cfg.capacity)
        ep=BoundedTrainingEpisode(bridge,capacity=capacity,taskset_id=scene.taskset_sha256,samples=samples)
        obs=ep.current.observation
        mask=ep.current.policy_action_mask[0]
        dvm=ep.current.decision_valid_mask.flatten()
        m,n=scene.robot_count,scene.task_count
        assert dvm.nonzero().flatten().tolist()==list(range(m))
        assert obs.robot_valid.sum()==m and obs.task_valid.sum()==n
        assert np.array_equal(mask[:m,:n],problem['feasible_mask'][0])
        assert mask[:m,-1].all() and not mask[m:].any() and not mask[:m,n:-1].any()
        assert bridge.initial_task_ids is None and bridge.followup_task_ids is None and not bridge.births
        assert all(t.external_key==f'{scene.taskset_sha256}/{t.slot}' for t in obs.actual.tasks)
        models=build_capacity_models(capacity,obs.schema_identity,Cr12LearningProfileV1().model_args(),'cpu')
        models.validate_observation(obs)
        effective,evidence=ep.advance(models,lambda _:f.block())
        raw=effective.resolver_result.receipt.sample.policy_raw_capacity.flatten()[:m].tolist()
        owners={r:b.task_id for r in range(m) if (b:=bridge.adapter.binding_for(r)) is not None}
        return dict(namespace=ep.namespace,actor_shape=list(obs.actor_obs.shape),critic_shape=list(obs.semantic_share_obs.shape),
                    mask_shape=list(mask.shape),dvm=dvm.tolist(),raw=raw,bound_after_d12=owners,
                    initial_shared_options=int((mask[:m,:n].sum(dim=0)>1).sum()),
                    same_task_proposal_duplicates=sum(v-1 for k,v in Counter(raw).items() if k<n and v>1),
                    reward=evidence.ledger_receipt.team_reward,valid_robots=m,valid_tasks=n,
                    feasible_cost_min_median_max=extrema(problem['cost_matrix'][problem['feasible_mask']]),
                    shared_cost_spread_min_median_max=extrema([np.ptp(problem['cost_matrix'][0,:,t][mask[:m,t].numpy()])
                        for t in range(n) if mask[:m,t].sum()>1]))
    finally:
        f.close()


def schedule(scene,tasks,work):
    robots=range(scene.robot_count)
    stations=[scene.initial_station(r) for r in robots]
    studies=[SurfaceStudy(r,scene) for r in robots]
    disks=[peer_disks(s.parked,s.robot) for s in studies]
    bounds=scene._document['workpiece']['expected_world_bounds']
    previous=[None for r in robots]
    times=[0. for r in robots]
    remaining=set(range(len(tasks)))
    rows=[]
    witnesses=[]
    while remaining:
        choices=[]
        for t in sorted(remaining):
            for plan in tasks[t]['plans']:
                r=plan['robot_id']
                target=plan['station_xyzyaw']
                path=select(stations[r],target,bounds,disks[r],scene.route_planner,scene.coordinate_domain_m)
                if not path['waypoints']:
                    continue
                travel=route_seconds(path['waypoints'],work)
                arm=plan['arm_intervals']/120
                dep=0.
                if previous[r] is not None:
                    prior=previous[r]
                    delta=np.max(abs(np.subtract(prior['endpoint_seed'],prior['departure'])))
                    dep=duration(delta,work['joint_reference_rad_s'],work['joint_acceleration_rad_s2'])
                    delta=np.max(abs(np.subtract(plan['endpoint_seed'],prior['departure'])))
                    arm=duration(delta,work['joint_reference_rad_s'],work['joint_acceleration_rad_s2'])
                choices.append((times[r]+dep+travel+arm,r,t,travel,arm,dep,plan))
        if not choices:
            break
        end,r,t,travel,arm,dep,plan=min(choices,key=lambda v:v[:3])
        first=previous[r] is None
        if (r,first) not in [(w['robot'],w['first']) for w in witnesses]:
            start=se2_pose(*stations[r])
            xyz,quat=pc.pose_to_wxyz(start)
            packet=np.float32([*xyz,*quat[1:],quat[0]]).astype(float)
            native_plan=compile_trajectory(packet,start,profile=scene.profile,scenario=scene,planning_policy=scene.planning_policy,
                robot_id=r,task_id=t,first_route=first,peer_footprints=disks[r])
            metrics=native_plan['metrics']
            study=studies[r]
            departure=np.zeros(6) if first else np.array(previous[r]['departure'])
            indices=sorted({0,len(native_plan['A'])-1,*range(0,len(native_plan['A']),40)})
            problems=set()
            for i in indices:
                b=native_plan['A'][i]
                st=[*b[:3,3],np.arctan2(b[1,0],b[0,0])]
                problems.update(study.geometry(st,departure,'TRANSPORT_JOINT_HOLD')['failures'])
            for u in np.linspace(0,1,7):
                q=departure+u*(np.array(plan['endpoint_seed'])-departure)
                problems.update(study.geometry(plan['station_xyzyaw'],q)['failures'])
            witnesses.append(dict(robot=r,first=first,task=t,carrier_intervals=len(native_plan['A']),
                                  geometry_samples=len(indices)+7,geometry_findings=sorted(problems),
                                  measurements=metrics['measurements'],endpoint_error_m=float(np.linalg.norm(
                                    native_plan['A'][-1][:3,3]-plan['station_xyzyaw'][:3]))))
        rows.append(dict(robot=r,local=t,global_id=tasks[t]['global_id'],start=round(times[r],3),end=round(end,3),
                         travel=round(travel,3),arm=round(arm,3),departure=round(dep,3)))
        stations[r]=plan['station_xyzyaw']
        times[r]=end
        previous[r]=plan
        remaining.remove(t)
    # Substitute a real supported peer station and arm endpoint for its parked footprint.
    changed=None
    for row in rows:
        if changed:break
        r,t=row['robot'],row['local']
        for peer in tasks[t]['plans']:
            s=peer['robot_id']
            if s==r:continue
            moved=list(studies[r].parked)
            moved[s]=dict(body_poses=studies[s].model.forward(np.array(peer['endpoint_seed']),se2_pose(*peer['station_xyzyaw'])))
            route=select(scene.initial_station(r),scene.station(r,t),bounds,peer_disks(moved,r),scene.route_planner,scene.coordinate_domain_m)
            changed=dict(robot=r,local=t,peer_at_same_task=s,selection=route['selection'],direct_blockers=route['direct_blockers'])
            break
    return dict(rows=rows,remaining=sorted(remaining),time_by_robot=times,witnesses=witnesses,occupied_peer=changed)


def measurement(folder,scene,tasks):
    from _cr12_surface_viewpoints import Intersections
    from _cr12_scanner_measurement import profile
    from _cr12_layout_b_workpiece import geometry
    from analyze_cr12_surface_domain import imaging

    _,mesh,vertices=geometry(scene)
    rays=Intersections(vertices[np.array(mesh.faces)])
    _,_,registered=imaging(folder/'viewpoints.csv',scene)
    near,far=profile()['derived_simulation_parameter']['measurement_depth_range_m']
    errors=[]
    depths=[]
    for task,entry in zip(tasks,registered['tasks'],strict=True):
        camera=np.array(entry['desired_camera_world'])
        start=camera[:3,3]
        axis=camera[:3,0]
        face,z=rays.first(start,axis)
        assert face==task['first_face'] and near<=z<=far
        hit=start+z*axis
        np.testing.assert_allclose(hit,task['reference'],atol=1e-6,rtol=0)
        errors.append(np.linalg.norm(hit-task['reference']))
        depths.append(z)
    return dict(count=len(errors),depth_range=[near,far],first_hit_depth=extrema(depths),
                max_surface_error_m=max(errors))


def compact_budget(values):
    result={}
    for k,v in values.items():
        if isinstance(v,list) and len(v)>50 and len(set(v))==1:
            result[k]=dict(count=len(v),each=v[0])
        else:
            result[k]=v
    return result


def review(folder):
    cfg=TrainingConfig.read(folder/'training.json')
    pool=json.loads((folder/'pool.json').read_bytes())['tasks']
    robots=range(len(cfg.robots))
    torch.set_num_threads(2)
    torch.manual_seed(cfg.seed)
    contracts=[cfg.contract(episode=i) for i in range(2)]
    scenes=[c.load_scenario() for c in contracts]
    ids=[s._document['instance']['local_to_global'] for s in scenes]
    assert ids[0]!=ids[1] and all(len(set(row))==len(cfg.tasks) for row in ids)
    assert cfg.contract().load_scenario().execution_sha256==scenes[0].execution_sha256
    assert select_tasks(pool,robots,len(cfg.tasks),cfg.instance_seed,0,'fixed')==select_tasks(pool,robots,len(cfg.tasks),cfg.instance_seed,9,'fixed')
    by_id={t['global_id']:t for t in pool}
    for scene,mapping in zip(scenes,ids):
        for t,g in enumerate(mapping):
            row=by_id[g]
            assert hashlib.sha256(scene.world_goal(t).astype('<f8').tobytes()).hexdigest()==row['world_goal_sha256']
            assert {r for r in robots if scene.legal_pair(r,t)}=={p['robot_id'] for p in row['plans']}
            for p in row['plans']:
                r=p['robot_id']
                np.testing.assert_array_equal(scene.station(r,t),p['station_xyzyaw'])
                np.testing.assert_array_equal(scene.endpoint_seeds[r,t],p['endpoint_seed'])
    instance=[by_id[g] for g in ids[0]]
    xyz=np.array([t['reference'] for t in pool])
    assert len(np.unique(xyz,axis=0))==len(pool)
    return dict(measurement=measurement(folder,scenes[0],pool),pool=graph(pool,robots),supported=graph([t for t in pool if t['plans']],robots),instance=graph(instance,robots),
                first_hit_z_m=extrema([t['center_z_m'] for t in pool]),bounds=[xyz.min(0).tolist(),xyz.max(0).tolist()],
                ids=ids,tasksets=[s.taskset_sha256 for s in scenes],execution=[s.execution_sha256 for s in scenes],
                open=[open_episode(c,cfg,i) for i,c in enumerate(contracts)],
                budget=compact_budget(scenes[0].execution_contract()),limits=compact_budget(contracts[0].LIMITS),
                schedule=schedule(scenes[0],instance,contracts[0].speed))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    result=review(args.folder)
    (args.folder/'cpu_review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')

"""CPU motion witnesses for the Layout-B candidate map, using the frozen M1 tools."""
import argparse
import math
from pathlib import Path

import numpy as np

import analyze_cr12_m3n50_domain as domain
import analyze_cr12_m3n50_recovery as recovery
import _cr12_pose_control as pc
from _cr12_mobile_base import se2_pose
from _cr12_demo_spec import motion_for
from _cr12_task_station_planar_contract import compile_trajectory
from _cr12_multi_robot_scene import cross_geometry


def reached(row):
    return row['status']=='POSE_REACHED' and not row['initial_geometry']['failures'] and not row['geometry_failures']


def consecutive(output, source):
    s=recovery.Study(1)
    state=recovery.read(source)
    base=np.array(state['agv'])
    station=[*base[:3,3],math.atan2(base[1,0],base[0,0])]
    prior=recovery.read(recovery.OUT/'chain_r1.json')
    choices=next(e['data'] for e in prior['events'] if e['stage']=='transport_waypoint')
    waypoint=next(v for v in choices if v['geometry']['contained'] and not v['geometry']['failures'])
    ctrl=pc.CommandIntegrator(state['q_target'],profile=motion_for(s.scene.profile,scenario=s.scene))
    witness=dict(source=source.name,source_sha256=recovery.digest(source),clock=state['clock'],
        actual_q=state['q'],previous_target=state['q_target'],actual_dq=state['dq'],root=state['root'],
        carrier=state['carrier'],scanner=state['scanner'],station=station,
        initial_transport=s.geometry(station,np.array(state['q']),'TRANSPORT_JOINT_HOLD'),waypoint=waypoint['q'])
    def save():
        domain.save(output/'consecutive.json',witness)
    save()
    depart,ctrl,_=recovery.replay(s,13,'B2',output,controller=ctrl,start_q=state['q'],
        start_dq=state['dq'],endpoint=np.array(waypoint['q']),base_override=base)
    witness['stationary_departure']=depart['label']
    if reached(depart) and not depart['end_hold_geometry']['failures']:
        route=recovery.carrier_segment(s,np.array(state['carrier']),41,False,ctrl,
                                       np.array(depart['dq_end']),agv_start=base)
        witness['route']=route
        save()
        if not route['failures']:
            scan,_,_=recovery.replay(s,41,'SECOND',output,controller=ctrl,start_dq=route['dq_end'],
                                      base_override=np.array(route['end']))
            witness.update(second_scan=scan['label'],second_reached=reached(scan))
    save()


def first_route(study,task):
    start=se2_pose(*study.scene.initial_station(study.robot))
    xyz,quat=pc.pose_to_wxyz(start)
    packet=np.float32([*xyz,*quat[1:],quat[0]]).astype(float)
    extra={}
    if getattr(study.scene,'route_planner',None):
        from _cr12_point_to_point import peer_disks
        extra['peer_footprints']=peer_disks(study.parked,study.robot)
    return compile_trajectory(packet,start,**extra,profile=study.scene.profile,robot_id=study.robot,task_id=task,
        first_route=True,scenario=study.scene,planning_policy=study.scene.planning_policy)


def concurrent(output):
    studies=[recovery.Study(i) for i in range(3)]
    routes=[];commands=[];legs=[]
    for s,task in zip(studies,(48,13,46)):
        plan=first_route(s,task)
        routes.append(plan)
        if s.robot==0:
            row,_,trace=recovery.replay(s,task,'A2',output,base_override=plan['A'][-1])
        else:
            label=f'r{s.robot}_t{task}_A2'
            row=recovery.read(recovery.OUT/(label+'.json'))
            with np.load(recovery.OUT/(label+'.npz')) as archive:
                trace=archive['commands'].copy()
        commands.append(trace)
        legs.append(dict(robot=s.robot,task=task,route=plan['metrics'],station=row['station'],
            endpoint_seed=row['seed'],scan=row['label'],reached=reached(row),source_sha256=(
                recovery.digest((output if s.robot==0 else recovery.OUT)/(row['label']+'.npz'))),
            base_difference_m=float(np.linalg.norm(plan['A'][-1][:3,3]-np.array(row['station'][:3])))))
    parks=[p['metrics']['measurements'] for p in routes]
    lengths=[n+len(c) for n,c in zip(parks,commands)]
    boundaries={0,*lengths,*parks,*(len(p['A']) for p in routes)}
    indices=sorted(boundaries|set(range(0,max(lengths)+1,40)))
    gaps={};failures=[]
    from _cr12_runtime_support import DriveCheckError
    for i in indices:
        team=[]
        for s,p,trace,park in zip(studies,routes,commands,parks):
            index=min(max(0,i-1),len(p['A'])-1)
            base=p['A'][index] if i else se2_pose(*s.scene.initial_station(s.robot))
            carrier=p['C'][index] if i else base
            j=i-park-1
            q=np.zeros(6) if j<0 else trace[min(j,len(trace)-1),0]
            team.append(dict(body_poses=s.model.forward(q,base),carrier=dict(pose=carrier)))
        try:
            for row in cross_geometry(dict(robots=studies[0].contexts),team)['robot_pairs']:
                pair=str(row['robot_pair'])
                gap=min(row['minimum_axis_gap_m'],row['carrier_min_axis_gap_m'])
                gaps[pair]=min(gaps.get(pair,math.inf),gap)
        except DriveCheckError as exc:
            failures.append(dict(index=i,error=str(exc)))
    domain.save(output/'parallel.json',dict(legs=legs,samples=len(indices),stride=40,aligned_start=True,
        end_indices=lengths,minimum_axis_gaps_m=gaps,failures=failures,
        scope='Ideal route and accepted float32 target histories, sampled concurrent geometry, end poses held.'))


def shared(output):
    options=[]
    for robot in (1,2):
        study=recovery.Study(robot)
        scan,_,_=recovery.replay(study,38,'A2',output)
        option=dict(robot=robot,task=38,station=scan['station'],endpoint=scan['seed'],
            reached=reached(scan),scan=scan['label'])
        try:
            option['route']=first_route(study,38)['metrics']
        except (ValueError,RuntimeError) as exc:
            option['route_error']=str(exc)
        options.append(option)
        domain.save(output/'shared.json',options)


def coverage(output, *, closer=False):
    """Bounded station search at each uncovered scanner goal, using M1 screening."""
    study=recovery.Study(0)
    scene=study.scene
    baseline=recovery.read(recovery.M1/domain.MAP_NAME)
    evidence=recovery.read(recovery.M1/'pair_evidence.json')
    covered={p['task_id'] for p in baseline['pairs']}
    starts=[scene.initial_station(r) for r in range(3)]
    bounds=study.guard['workpiece']['source_world_bounds']
    candidates=[];trials=[]
    for task in sorted(set(range(50))-covered):
        doc=scene._document['tasks'][task]
        original=doc['station_xyzyaw']
        goal=scene.world_goal(task)
        ee=pc.ee_from_scanner(goal)
        best={}
        for angle in ((-30,30) if closer else (-30,30,-60,60)):
            yaw=original[3]+math.radians(angle)
            rot=np.array([[math.cos(yaw),-math.sin(yaw)],[math.sin(yaw),math.cos(yaw)]])
            for reach in ((.6,.78) if closer else (.95,1.1)):
                xy=ee[:2,3]-rot@[reach,-.15]
                station=[*xy,original[2],yaw]
                routes=[domain.route(starts[r],station,[s for j,s in enumerate(starts) if j!=r],
                    bounds,evidence['base_radius_m'],scene.planning_policy.planning_v_max) for r in range(3)]
                row=dict(task=task,angle=angle,reach=reach,station=station,routes=routes)
                trials.append(row)
                if not any(v['base_screen'] for v in routes):
                    continue
                try:
                    arm=domain.arm_trial(study.model,study.guard,study.guard['info']['colliders'],
                                         bounds,station,goal,np.zeros(6))
                except (ValueError,RuntimeError) as exc:
                    row['error']=str(exc)
                    continue
                row['arm']=arm
                for r,route in enumerate(routes):
                    if route['base_screen'] and arm['supported'] and (
                            r not in best or route['nominal_submissions']<best[r]['routes'][r]['nominal_submissions']):
                        best[r]=row
        for r,row in best.items():
            candidates.append(dict(robot_id=r,task_id=task,station_frame='WORLD / AGV link origin',
                station_xyzyaw=row['station'],station_source=f"CPU yaw {row['angle']} deg, EE reach {row['reach']} m",
                world_goal_sha256=doc['world_goal_sha256']))
    path=output/('coverage_closer.json' if closer else 'coverage.json')
    domain.save(path,dict(trials=trials,additional_pairs=candidates))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=('consecutive','parallel','shared','coverage','coverage-closer'))
    parser.add_argument('output',type=Path)
    parser.add_argument('--source',type=Path)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    if args.phase=='consecutive':
        if args.source is None:parser.error('consecutive requires --source')
        consecutive(args.output,args.source)
    elif args.phase=='parallel':
        concurrent(args.output)
    elif args.phase=='shared':
        shared(args.output)
    else:
        coverage(args.output,closer=args.phase=='coverage-closer')

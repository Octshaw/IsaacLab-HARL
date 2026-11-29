"""Prepare one nominal primary plan per requested CR12/CSV pair, entirely offline."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import os
import tempfile
import time

import numpy as np

from analyze_cr12_surface_domain import CONFIG, domain, pc, se2_pose, stations
from analyze_cr12_surface_schedule import replay
from analyze_cr12_m3n50_multitask import first_route
from review_cr12_surface_schedule import SurfaceStudy
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_demo_reference import TaskJointArcReference
from _cr12_demo_spec import current_contract
from _cr12_layout_b_scenario import PREPARED_ID, load_training_scenario
from _cr12_m2_b_c1 import selection
from _cr12_scan_task_input import TASK_SOURCE, load_taskset_csv, derive_imaging_execution_targets
from _cr12_transport_envelope import DEFAULT_URDF
from audit_cr12_physical_candidate import gravity

DEFAULT_SEARCH = dict(angles=[0,-25,25,-50,50,-75,75,-90,90], reaches=[.80,.95,1.10,.66,1.25],
                      lateral=[-.15,0.,.15], batch=10)


def read(path):
    return json.loads(path.read_bytes())


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checkpoint(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,suffix='.tmp') as f:
        tmp=Path(f.name)
    try:
        domain.save(tmp,value)
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)


def dependencies(template, inputs, search):
    here = Path(__file__).resolve().parent
    files = {Path(DEFAULT_URDF), TASK_SOURCE/template['workpiece']['path'],
             CONFIG.parent/'trackscan_sharp49_ideal_v1.json', CONFIG.parent/'cr12_full_arm_drive_tuned_r8_v1.json'}
    files.update(Path(shape['filename']) for shapes in inputs['geometries'].values() for shape in shapes)
    files.update(here.glob('_cr12_*.py'))
    files.update(here/name for name in ('analyze_cr12_m3n50_domain.py','analyze_cr12_m3n50_recovery.py',
        'analyze_cr12_m3n50_multitask.py','analyze_cr12_surface_domain.py','analyze_cr12_surface_schedule.py',
        'review_cr12_surface_schedule.py','audit_cr12_physical_candidate.py',Path(__file__).name))
    return dict(files={str(p.name)+':'+str(p.parent.name):file_hash(p) for p in sorted(files)},
                robots=template['robots'],workpiece=template['workpiece'],drive=selection()['parameters'],
                search=search,initial_q=[0.]*6,initial_dq=[0.]*6)


def prepare(csv, template_path, output, cache, search, requested=None, excluded=(), route_config=None):
    template=read(template_path)
    output.mkdir(parents=True,exist_ok=True)
    cache.mkdir(parents=True,exist_ok=True)
    reg=dict(template['registration'])
    taskset=load_taskset_csv(csv,reference_frame=reg['reference_frame'],scanner_frame=reg['scanner_frame'])
    reg.update(scene_ref=PREPARED_ID,taskset_sha256=taskset.taskset_sha256)
    imaging=derive_imaging_execution_targets(taskset,reg,scenario=current_contract('staggered-multidirection-demo').load_scenario())
    source=output/'viewpoints.csv'
    if csv.resolve()!=source.resolve():
        shutil.copyfile(csv,source)
    tasks=[dict(task_id=item['task_id'],world_goal_sha256=hashlib.sha256(np.asarray(
        item['execution_scanner_world'],dtype='<f8').tobytes()).hexdigest()) for item in imaging['tasks']]
    scene_doc=dict(template,scenario_id=PREPARED_ID,N=len(tasks),tasks=tasks,registration=reg,
        task_source=dict(template['task_source'],path=source.name,sha256=taskset.source_sha256,taskset_sha256=taskset.taskset_sha256))
    domain.save(output/'scene.json',scene_doc)
    execution=dict(schema='cr12_scan_execution_map_v1',scene_ref=PREPARED_ID,taskset_sha256=taskset.taskset_sha256,
        ordered_robot_ids=['cr12_0','cr12_1','cr12_2'],pair_semantics='complete_allowed_set',
        feasibility_source='S1_CPU_FIRST_STATION_A2',positioning_version='layout_b_training_a2_v1',pairs=[])
    if route_config is not None:
        execution['route_planner']=route_config
    path=output/'execution.json'
    domain.save(path,execution)
    scene=load_training_scenario(path,120)
    studies=[SurfaceStudy(r,scene) for r in range(scene.robot_count)]
    inputs=load_accepted_inputs(DEFAULT_URDF)
    deps=dependencies(template,inputs,search)
    from _cr12_surface_viewpoints import Intersections
    from _cr12_scanner_measurement import profile
    source_mesh=Intersections(studies[0].parts[1])
    depth_interval=profile()['derived_simulation_parameter']['measurement_depth_range_m']
    deps.update(planning=scene.planning_policy.identity(),mount=imaging['mount_sha256'],
                control_revision=scene.control_revision)
    kin_dependencies=digest([file_hash(DEFAULT_URDF),file_hash(Path(pc.__file__)),
                             file_hash(Path(__file__).with_name('_cr12_demo_reference.py')),
                             file_hash(Path(__file__).with_name('audit_cr12_physical_candidate.py')),
                             file_hash(Path(__file__).with_name('_cr12_collision_refinement.py')),
                             file_hash(Path(__file__)),np.zeros(6).tolist()])

    drive=deps['drive']
    domain.save(output/'dependencies.json',deps)
    common_key=digest([deps,route_config]) if route_config else digest(deps)
    bounds=template['workpiece']['expected_world_bounds']
    shapes=[c for c in inputs['colliders'] if c['body']=='agv']
    radius=float(np.linalg.norm(np.max([np.abs(c[k][:2]) for c in shapes for k in ('local_bbox_min','local_bbox_max')],axis=0)))
    starts=[scene.initial_station(r) for r in range(scene.robot_count)]
    if route_config:
        from _cr12_point_to_point import geometry_indices,peer_disks,select
        parked=[peer_disks(studies[r].parked,r) for r in range(len(starts))]
    all_pairs={(r,t['task_id']) for r in range(len(starts)) for t in tasks}
    wanted=all_pairs if requested is None else set(requested)
    if not wanted<=all_pairs:
        raise ValueError('Requested pair outside CSV or robot configuration')
    summaries=[]
    for target,task in zip(imaging['tasks'],tasks):
        t=task['task_id']
        robots=sorted(r for r,task_id in wanted if task_id==t)
        if not robots:
            continue
        begin=time.monotonic()
        goal=np.array(target['execution_scanner_world'])
        traces=[]
        counts=Counter()
        result=dict(task_id=t,camera_world=target['desired_camera_world'],scanner_world=goal.tolist(),
                    stations=traces,pairs={},counts=counts)
        camera=np.asarray(target['desired_camera_world'])
        face,depth=source_mesh.first(camera[:3,3],camera[:3,0])
        result['center_ray']=dict(source_face=face,axial_depth_m=depth,
            within_measurement_range=depth is not None and depth_interval[0]<=depth<=depth_interval[1])
        key=digest([common_key,goal.tolist()])
        kin_folder=cache/'kinematics'/digest([kin_dependencies,goal.tolist()])
        kin_folder.mkdir(parents=True,exist_ok=True)
        folder=cache/key
        folder.mkdir(exist_ok=True)
        exclusions=[e for e in excluded if e['world_goal_sha256']==task['world_goal_sha256']]
        pending=[]
        def pair_key(robot):
            return digest([key,robot,[e for e in exclusions if e['robot_id']==robot]])
        for r in robots:
            stored=folder/(pair_key(r)+'.json')
            if stored.is_file():
                saved=read(stored)
                row=dict(saved['pair'],robot_id=r,task_id=t)
                execution['pairs'].append(row)
                checkpoint(path,execution)
                studies[r].scene=load_training_scenario(path,120)
                plan=first_route(studies[r],t)
                if plan['metrics']['measurements']!=saved['route']['measurements']:
                    raise ValueError('Cached first route disagrees with freshly compiled route')
                # Copy the checked trace under the current CSV identity. Recompile carrier arrays for this request.
                artifact=folder/pair_key(r)
                receipt=read(artifact/'leg.json')
                receipt.update(robot_id=r,task_id=t,route=plan['metrics'])
                domain.save(output/f'r{r}_t{t}.json',receipt)
                with np.load(artifact/'arm.npz') as old:
                    np.savez_compressed(output/f'r{r}_t{t}.npz',q=old['q'],bases=plan['A'],carriers=plan['C'])
                result['pairs'][r]=dict(saved,reused=True,pair=row,route=plan['metrics'])
            else:
                pending.append(r)
        batch=[]
        def try_batch():
            for _,branch,station,q,tau,fk,eligible,trial in sorted(batch,key=lambda v:v[0]):
                for r in sorted(set(eligible)&set(pending)):
                    s=studies[r]
                    if any(e['robot_id']==r and np.allclose(e['station_xyzyaw'],station,atol=1e-9,rtol=0)
                           and np.allclose(e['endpoint_seed'],q,atol=1e-6,rtol=0) for e in exclusions):
                        counts['prior_native_configuration']+=1
                        continue
                    errors=[]
                    for f in (1.,0.,.25,.5,.75):
                        errors=s.geometry(station,q*f)['failures']
                        if errors: break
                    if errors:
                        counts['geometry']+=1
                        trial.setdefault('rejections',[]).append([r,'geometry',errors])
                        continue
                    row=dict(task,robot_id=r,station_xyzyaw=station,station_frame='WORLD / AGV link origin',
                             station_source='S1 bounded CSV preparation',endpoint_seed=q.tolist())
                    candidate=output/'candidate.json'
                    domain.save(candidate,dict(execution,pairs=execution['pairs']+[row]))
                    try:
                        _,passed,_=replay(row,candidate,output,study=s)
                        receipt=read(output/f'r{r}_t{t}.json')
                        if not passed:
                            errors=[check for check in receipt['checks'] if check['local']!='PASS'
                                    or check['unresolved'] or check['peer_gap_m'] is None][:1]
                            if not errors:
                                errors=[receipt['monitor']]
                        if passed:
                            with np.load(output/f'r{r}_t{t}.npz') as data:
                                bases=data['bases']
                                indices=(geometry_indices(len(bases),receipt['point_to_point']) if route_config
                                         else {len(bases)-1,*range(0,len(bases),40)})
                                for i in sorted(indices):
                                    b=bases[i]
                                    rt=[*b[:3,3],np.arctan2(b[1,0],b[0,0])]
                                    errors=s.geometry(rt,np.zeros(6),'PASSIVE')['failures']
                                    if errors: break
                            passed=not errors
                    except (pc.PoseCheckError,RuntimeError,ValueError) as exc:
                        passed=False
                        errors=[str(exc)]
                    if not passed:
                        counts['route_or_A2']+=1
                        trial.setdefault('rejections',[]).append([r,'route_or_A2',errors or receipt['monitor']])
                        continue
                    evidence=dict(pair=row,branch=branch,fk_error=fk,model_static_Nm=tau.tolist(),
                        predicted_offset_rad=(tau/drive['kp']).tolist(),route=receipt['route'],
                        a2_steps=receipt['steps'],geometry_samples=len(receipt['checks']),reused=False)
                    artifact=folder/pair_key(r)
                    artifact.mkdir(exist_ok=True)
                    checkpoint(artifact/'leg.json',receipt)
                    with np.load(output/f'r{r}_t{t}.npz') as traced:
                        with tempfile.NamedTemporaryFile(dir=artifact,suffix='.npz',delete=False) as tmp:
                            np.savez_compressed(tmp,q=traced['q'])
                        os.replace(tmp.name,artifact/'arm.npz')
                    checkpoint(folder/(pair_key(r)+'.json'),evidence)
                    result['pairs'][r]=evidence
                    execution['pairs'].append(row)
                    checkpoint(path,execution)
                    pending.remove(r)
                    print('selected',r,t,station,tau.round(2),flush=True)
                if not pending: break
            batch.clear()
        index=0
        for lateral in search['lateral']:
            for station in stations(goal,search['angles'],search['reaches'],lateral):
                if not pending: break
                index+=1
                routes={r:domain.route(starts[r],station,[v for j,v in enumerate(starts) if j!=r],bounds,radius,
                                       scene.planning_policy.planning_v_max) for r in pending}
                if route_config:
                    tested={r:select(starts[r],station,bounds,parked[r],route_config,scene.coordinate_domain_m) for r in pending}
                    eligible=[r for r,route in tested.items() if route['waypoints']]
                    for r,route in tested.items():
                        counts[route['selection']]+=1
                else:
                    eligible=[r for r,route in routes.items() if route['base_screen']]
                trial=dict(index=index,station=station,eligible=eligible)
                if route_config:
                    trial['path_selection']={r:route['selection'] for r,route in tested.items()}
                traces.append(trial)
                if not eligible:
                    counts['route_screen']+=1
                    continue
                base=se2_pose(*station)
                s=studies[0]
                kin=kin_folder/(digest(station)+'.json')
                if kin.is_file():
                    branches=read(kin)
                    counts['ik_cache_hits']+=1
                else:
                    reference=TaskJointArcReference(s.sample(np.zeros(6),base),goal,s.model)
                    branches=[]
                    for branch,q in enumerate(reference.endpoint_solutions):
                        fk=pc.pose_error(pc.scanner_from_ee(s.model.forward(q,base)['link_6']),goal)
                        tau=gravity(s.model,q,base,inputs['bodies'])['hold']
                        branches.append(dict(branch=branch,q=q.tolist(),fk=list(fk),tau=tau.tolist()))
                    checkpoint(kin,branches)
                previous=[]
                for v in branches:
                    if any(np.allclose(v['q'],q,atol=1e-10,rtol=0) for q in previous):
                        counts['equivalent_IK_solution']+=1
                        continue
                    previous.append(v['q'])
                    fk=v['fk']
                    tau=np.array(v['tau'])
                    if fk[0]>pc.POSITION_TOLERANCE or fk[1]>pc.ANGLE_TOLERANCE:
                        counts['IK_FK']+=1
                    elif np.any(abs(tau)>drive['max_force']) or np.max(abs(tau/drive['kp']))>.035:
                        counts['static_drive_or_gap']+=1
                    else:
                        batch.append((float(max(abs(tau/drive['kp']))),v['branch'],station,np.array(v['q']),tau,fk,eligible,trial))
                if len(batch)>=search['batch']: try_batch()
        if pending and batch: try_batch()
        for r in pending:result['pairs'][r]=dict(status='NO_PLAN_IN_BOUNDED_SEARCH')
        result['seconds']=round(time.monotonic()-begin,3)
        summaries.append(result)
        checkpoint(output/'preparation.json',dict(dependency_id=common_key,tasks=summaries))
        print('task',t,result['seconds'],dict(counts),flush=True)
    load_training_scenario(path,120)
    return execution


def prepare_departures(output, execution):
    """Compile departures from nonzero postures witnessed on the selected first-leg A2 trace."""
    from _cr12_demo_spec import motion_for
    from review_cr12_surface_schedule import position
    scene=load_training_scenario(output/'execution.json',240)
    studies={}
    waypoints={}
    results={}
    for pair in execution['pairs']:
        r,t=pair['robot_id'],pair['task_id']
        if r not in studies:
            studies[r]=SurfaceStudy(r,scene)
        s=studies[r]
        name=f'r{r}_t{t}'
        leg=read(output/(name+'.json'))
        q,dq=np.asarray(leg['final_q']),np.asarray(leg['final_dq'])
        station=scene.station(r,t)
        base=se2_pose(*station)
        result=dict(original=s.geometry(station,q,'TRANSPORT_JOINT_HOLD'))
        with np.load(output/(name+'.npz')) as archive:
            for waypoint in archive['q'][::-120]:
                if s.geometry(station,waypoint,'TRANSPORT_JOINT_HOLD')['failures']:
                    continue
                controller=pc.CommandIntegrator(q,profile=motion_for(scene.profile,scenario=scene))
                goal=pc.scanner_from_ee(s.model.forward(waypoint,base)['link_6'])
                try:
                    end,_,departure=position(s,controller,q,dq,base,goal,waypoint)
                except pc.PoseCheckError as error:
                    result.setdefault('first_rejected_waypoint',dict(q=waypoint.tolist(),reason=str(error)))
                    continue
                hold=s.geometry(station,end,'TRANSPORT_JOINT_HOLD')
                if departure['reached'] and not departure['errors'] and not hold['failures']:
                    waypoints[name]=waypoint.tolist()
                    result.update(departure=departure,transport=hold)
                    break
            else:
                result.update(status='NO_WITNESSED_DEPARTURE_IN_SAMPLED_TRACE')
        results[name]=result
    checkpoint(output/'departure_waypoints.json',waypoints)
    checkpoint(output/'departure_review.json',results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv',type=Path)
    p.add_argument('--scene',type=Path,default=CONFIG/'scene.json')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--cache',type=Path)
    p.add_argument('--search',type=Path)
    p.add_argument('--pair',nargs=2,type=int,action='append',metavar=('ROBOT','TASK'))
    p.add_argument('--exclude',type=Path,help='Specific previously failed robot/goal/station/seed records')
    p.add_argument('--route-config',type=Path,help='Enable versioned point-to-point route selection')
    p.add_argument('--departures',action='store_true',help='Compile nonzero departure waypoints from selected A2 traces')
    a=p.parse_args()
    execution=prepare(a.csv,a.scene,a.output,a.cache or a.output/'plans',read(a.search) if a.search else DEFAULT_SEARCH,
            None if a.pair is None else map(tuple,a.pair),read(a.exclude) if a.exclude else (),read(a.route_config) if a.route_config else None)
    if a.departures:
        prepare_departures(a.output,execution)

"""Sample simultaneous motion, then evaluate a sequential departure using actual-start A2."""
import math
import numpy as np
from analyze_cr12_surface_domain import CONFIG,Study,domain,part_bounds,part_check,pc,read,se2_pose
from prepare_cr12_surface_n4 import EVIDENCE
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_multi_robot_scene import cross_geometry
from analyze_cr12_m3n50_recovery import carrier_segment
from _cr12_reselected_control import ActualStartReference,monitor,propose
from _cr12_runtime_support import DriveCheckError


class SurfaceStudy(Study):
    def __init__(self,robot,scene=None):
        super().__init__(robot,scene or load_training_scenario(CONFIG/'execution.json',240))
        self.parts=part_bounds(self.scene)
        self.snapshots={c.path:c for c in self.guard['_collision_refiner'].snapshots}

    def geometry(self,station,q,phase='ARM_POSITIONING'):
        result=super().geometry(station,q,phase)
        if any(x.startswith('workpiece:') for x in result['failures']):
            boxes=part_check(self.parts,self.guard['info']['colliders'],self.model.forward(q,se2_pose(*station)),self.snapshots)
            separated={'workpiece:'+c['path'] for c in self.guard['info']['colliders'] if boxes[c['shape_id']]['separated']}
            result['failures']=[x for x in result['failures'] if x not in separated]
        return result


def concurrent():
    s=SurfaceStudy(1)
    legs=[(0,0),(1,1),(2,2)]
    runs=[]
    for r,t in legs:
        row=read(EVIDENCE/f'r{r}_t{t}.json')
        with np.load(EVIDENCE/f'r{r}_t{t}.npz') as f:
            runs.append((row,{k:f[k] for k in f}))
    lengths=[r['route']['measurements']+r['steps'] for r,_ in runs]
    indices=sorted({0,*lengths,*(r['route']['measurements'] for r,_ in runs),
        *(len(data['bases']) for _,data in runs),*range(0,max(lengths)+1,40)})
    minimum=math.inf
    failures=[]
    for i in indices:
        team=[]
        for robot,(row,data) in enumerate(runs):
            base=se2_pose(*s.scene.initial_station(robot)) if i==0 else data['bases'][min(i,len(data['bases']))-1]
            carrier=base if i==0 else data['carriers'][min(i,len(data['carriers']))-1]
            j=i-row['route']['measurements']-1
            q=np.zeros(6) if j<0 else data['q'][min(j,len(data['q'])-1)]
            team.append(dict(body_poses=s.model.forward(q,base),carrier=dict(pose=carrier)))
        try:
            rows=cross_geometry(dict(robots=s.contexts),team)['robot_pairs']
            minimum=min(minimum,*(min(r['minimum_axis_gap_m'],r['carrier_min_axis_gap_m']) for r in rows))
        except DriveCheckError as exc:
            failures.append(dict(step=i,error=str(exc)))
    return dict(legs=legs,sampled_boundaries=len(indices),step_stride=40,lengths=lengths,min_peer_gap_m=minimum,failures=failures)


def first_transport():
    rows=[]
    for r in range(3):
        study=SurfaceStudy(r)
        for t in study.scene.legal_tasks(r):
            with np.load(EVIDENCE/f'r{r}_t{t}.npz') as trace:
                bases=trace['bases']
            indices=sorted({0,len(bases)-1,*range(0,len(bases),40)})
            failures=[]
            gaps=[]
            for i in indices:
                base=bases[i]
                station=[*base[:3,3],math.atan2(base[1,0],base[0,0])]
                check=study.geometry(station,np.zeros(6),'PASSIVE')
                if check['failures']:failures.append(dict(index=i,problems=check['failures']))
                if check['peer_gap_m'] is not None:gaps.append(check['peer_gap_m'])
            rows.append(dict(robot=r,task=t,samples=len(indices),failures=failures,min_peer_gap_m=min(gaps) if gaps else None))
    return rows


def position(s,ctrl,q,dq,base,goal,seed):
    ref=ActualStartReference(s.sample(q,base),goal,s.model,ctrl.limits,seed)
    mon=monitor(ref,ctrl)
    errors=[]
    station=[*base[:3,3],math.atan2(base[1,0],base[0,0])]
    for n in range(1,ref.total_steps+1):
        packet=s.sample(q,base)
        packet['dq']=dq
        cmd,_,_=propose(ctrl,packet,ref,n)
        ctrl.commit(cmd,cmd.q,cmd.dq)
        q,dq=cmd.q.astype(float),cmd.dq.astype(float)
        mon.observe(n,n*pc.DT,pc.scanner_from_ee(s.model.forward(q,base)['link_6']),ref.pose(n),goal,dq)
        if n%40==0 or mon.reached or n==1:
            problems=s.geometry(station,q)['failures']
            if problems:errors.append(dict(step=n,problems=problems))
        if mon.reached:break
    return q,dq,dict(reached=mon.reached,steps=n,errors=errors)


def consecutive(old=1,new=2):
    s=SurfaceStudy(1)
    leg=read(EVIDENCE/f'r1_t{old}.json')
    q=np.array(leg['final_q'])
    dq=np.array(leg['final_dq'])
    station=s.scene.station(1,old)
    base=se2_pose(*station)
    from _cr12_demo_spec import motion_for
    ctrl=pc.CommandIntegrator(q,profile=motion_for(s.scene.profile,scenario=s.scene))
    # Select an actually visited nonzero posture from the first task trajectory.
    with np.load(EVIDENCE/f'r1_t{old}.npz') as f:
        trace=f['q']
    rows=dict(leg=[old,new],robot=1,prior_cpu_endpoint=q.tolist(),initial_hold=s.geometry(station,q,'TRANSPORT_JOINT_HOLD'))
    for candidate in trace[::-120]:
        if not s.geometry(station,candidate,'TRANSPORT_JOINT_HOLD')['failures']:
            break
    else:return dict(rows,outcome='NO_SAMPLED_CONTAINED_DEPARTURE')
    q,dq,depart=position(s,ctrl,q,dq,base,pc.scanner_from_ee(s.model.forward(candidate,base)['link_6']),candidate)
    rows.update(waypoint=candidate.tolist(),stationary_departure=depart,hold=s.geometry(station,q,'TRANSPORT_JOINT_HOLD'))
    if depart['errors'] or not depart['reached'] or rows['hold']['failures']:return rows
    route=carrier_segment(s,base,new,False,ctrl,dq,agv_start=base)
    rows['route']=route
    if route['failures']:return rows
    final_q,_,second=position(s,ctrl,np.array(route['q_end']),np.array(route['dq_end']),np.array(route['end']),
        s.scene.world_goal(new),s.scene.endpoint_seeds[1,new])
    rows['second_positioning']=second
    rows['second_q']=final_q.tolist()
    return rows


def shared(departure=None):
    s=SurfaceStudy(1)
    if departure is None:departure=consecutive(2,1)
    result=dict(task=2,previous_robot=1,incoming_robot=2,departure=departure)
    old_q=read(EVIDENCE/'r1_t2.json')['final_q']
    states=[('occupied',2,old_q)]
    second=departure.get('second_positioning',{})
    if second.get('reached') and not second['errors']:
        states.append(('after_departure',1,departure['second_q']))
    with np.load(EVIDENCE/'r2_t2.npz') as path:
        bases,carriers,arm=(path[k] for k in ('bases','carriers','q'))
    route_end=read(EVIDENCE/'r2_t2.json')['route']['measurements']
    end=route_end+len(arm)
    steps=sorted({0,len(bases),route_end,end,*range(0,end+1,40)})
    for label,task,q in states:
        team=list(s.parked)
        base=se2_pose(*s.scene.station(1,task))
        team[1]=dict(body_poses=s.model.forward(np.asarray(q),base),carrier=dict(pose=base))
        failures=[]
        gap=math.inf
        for step in steps:
            b=bases[min(step,len(bases))-1] if step else se2_pose(*s.scene.initial_station(2))
            c=carriers[min(step,len(bases))-1] if step else b
            joints=arm[step-route_end-1] if step>route_end else np.zeros(6)
            team[2]=dict(body_poses=s.model.forward(joints,b),carrier=dict(pose=c))
            try:
                peers=cross_geometry(dict(robots=s.contexts),team)['robot_pairs']
                gap=min(gap,*(min(p['minimum_axis_gap_m'],p['carrier_min_axis_gap_m']) for p in peers))
            except DriveCheckError as exc:
                failures.append(dict(step=step,message=str(exc)))
        result[label]=dict(sample_count=len(steps),failed_samples=len(failures),
            first_failure=next(iter(failures),None),min_passing_gap_m=gap if math.isfinite(gap) else None)
    return result


if __name__=='__main__':
    import sys
    path=CONFIG/'reference_schedule.json'
    schedule=read(path) if len(sys.argv)>1 else dict(parallel=concurrent(),consecutive=consecutive())
    if '--transport-only' not in sys.argv:
        schedule['shared']=shared()
    if '--shared-only' not in sys.argv:
        schedule['first_transport']=first_transport()
    domain.save(path,schedule)

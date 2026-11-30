"""Sample the S3-B candidate with ideal kinematics and production route/reference constructors."""
import json
import math

import numpy as np

from prepare_cr12_speed_schedule import (ActualStartReference, JOINT_LIMITS, SurfaceStudy, geometry_indices,
    plain, route, sample_body, scanner_from_ee, se2_pose, station)
from _cr12_pose_control import pose_error
from _cr12_surface_contract import RECOVERY_INPUT, SurfaceContract


def screen():
    contract=SurfaceContract(14400,input_path=RECOVERY_INPUT)
    scene=contract.scenario
    studies=[SurfaceStudy(r,scene) for r in range(3)]
    traces=[]
    for r in range(3):
        b=se2_pose(*scene.initial_station(r))
        traces.append([(b,b,np.zeros(6),'INITIAL','IDLE_MAINTENANCE')])
    marks={0}
    routes=[]
    arms=[]
    failures=[]
    def team(k):
        return [sample_body(st,tr[min(len(tr)-1,k)]) for st,tr in zip(studies,traces)]
    def move(r,t,first):
        tr=traces[r];k=len(tr)-1;b,c,q,*_=tr[-1]
        plan=route(scene,r,t,first,b,c,team(k))
        path=plan['point_to_point']
        routes.append(dict(robot=r,task=t,start=k,targets=plan['target_count'],path=path['selection'],
                           length=path['length_m'],peers=path['peer_disks']))
        for b,c in zip(plan['A'],plan['C']):
            tr.append((b,c,q,'MOVE','TRANSPORT_JOINT_HOLD'))
        marks.update(k+i+1 for i in geometry_indices(len(plan['A']),path))
        tr.extend([(b,c,q,'PARK','TRANSPORT_JOINT_HOLD')]*plan['metrics']['no_submission'])
    def arm(r,t,*,previous=None,restricted=False):
        tr=traces[r];k=len(tr)-1;b,c,q,*_=tr[-1];st=studies[r]
        seed=scene.endpoint_seeds[r,t] if previous is None else contract.departure_waypoints[f'r{r}_t{previous}']
        goal=scene.world_goal(t) if previous is None else scanner_from_ee(st.model.forward(seed,b)['link_6'])
        ref=ActualStartReference(st.sample(q,b),goal,st.model,JOINT_LIMITS,seed,scenario=scene,robot=r)
        duration=ref.total_steps if restricted else ref.reference_steps+120
        arms.append(dict(robot=r,task=t,previous=previous,start=k,ideal_end=k+duration,
                         deadline=k+ref.total_steps,entry_error=pose_error(ref.initial,goal)))
        for n in range(1,duration+1):
            tr.append((b,c,q if restricted else ref.joint(n),'ARM','ARM_POSITIONING'))
        marks.update((k,k+ref.arc_steps,k+duration))
        if previous is None:
            wait=30 if restricted else 3
            end=12*math.ceil((k+duration+wait)/12)
            tr.extend([(b,c,tr[-1][2],'CANCEL' if restricted else 'SCAN','CANCEL_HOLD' if restricted else 'HOLD_OFF')]*(end-k-duration))
            marks.add(end)
    for r,t in enumerate((0,2,3)):
        move(r,t,True)
        arm(r,t,restricted=r==1)
    for r,old,t in [(0,0,1),(2,3,2)]:
        tr=traces[r]
        if r==2:
            tr.extend([tr[-1]]*max(0,len(traces[1])-len(tr)))
        st=studies[r];st.parked=team(len(tr)-1);b,c,q,*_=tr[-1]
        if not st.geometry(station(b),q,'TRANSPORT_JOINT_HOLD')['contained']:
            arm(r,t,previous=old)
    for r,t in [(0,1),(2,2)]:
        move(r,t,False)
        arm(r,t)
    end=max(map(len,traces))-1
    marks.update(range(0,end+1,40))
    from analyze_cr12_m3n50_domain import source_context
    from _cr12_collision_refinement import load_accepted_inputs
    from _cr12_transport_envelope import DEFAULT_URDF
    from _cr12_workpiece_pairs import KEY
    from _cr12_multi_robot_scene import validate_team_candidates
    # Relabel the accepted source solids for the three physical instances.
    contexts=[]
    for r,st in enumerate(studies):
        instance=st.contexts[r]
        ctx=source_context(dict(load_accepted_inputs(DEFAULT_URDF),colliders=instance['info']['colliders']))
        work=scene._document['workpiece']
        ctx['geometry'][KEY]=dict(placement=work,sha256=work['sha256'],collision_path=work['prim_path']+'/Mesh')
        ctx.update(instance,model=st.model,scenario=scene.identity())
        contexts.append(ctx)
    joint_marks={a[key] for a in arms for key in ('start','ideal_end')}|{v['start'] for v in routes}|{end}
    for k in sorted(joint_marks):
        source=[];next_q=[];next_carrier=[];phases=[]
        for st,tr in zip(studies,traces):
            b,c,q,_,phase=tr[min(k,len(tr)-1)]
            nb,nc,nq,_,_=tr[min(k+1,len(tr)-1)]
            source.append(dict(clock=[k,k/120],q=q,dq=np.zeros(6),root_pose=b,
                               body_poses=st.model.forward(q,b),carrier=dict(pose=c)))
            next_q.append(nq);next_carrier.append(nc);phases.append(phase)
        validate_team_candidates(dict(robots=contexts),source,next_q,next_carrier,phases)
    gap=math.inf
    for k in sorted(marks):
        peers=team(k)
        for r,(st,tr) in enumerate(zip(studies,traces)):
            b,c,q,name,phase=tr[min(k,len(tr)-1)]
            st.parked=peers
            g=st.geometry(station(b),q,phase)
            if g['failures']:
                failures.append(dict(k=k,r=r,stage=name,problems=g['failures']))
            if g['peer_gap_m'] is not None:
                gap=min(gap,g['peer_gap_m'])
    return dict(routes=routes,arms=arms,end=end,mixed_boundaries=len(joint_marks),marks=len(marks),min_gap=gap,
                rejected=len(failures),first_failure=next(iter(failures),None))


if __name__=='__main__':
    print(json.dumps(plain(screen()),indent=2))

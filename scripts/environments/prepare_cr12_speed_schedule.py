"""Screen the specified four-task schedule with the selected formal compiler."""
import json
import math
from pathlib import Path

import numpy as np

from _cr12_asset_math import JOINT_LIMITS
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_runtime import plain
from _cr12_multi_robot_scene import cross_geometry
from _cr12_runtime_support import DriveCheckError
from _cr12_point_to_point import geometry_indices, peer_disks
from _cr12_pose_control import scanner_from_ee
from _cr12_reselected_control import ActualStartReference
from _cr12_surface_contract import R5B, SurfaceContract
from _cr12_task_station_planar_contract import _packet, compile_trajectory
from review_cr12_surface_schedule import SurfaceStudy

GROUP=Path(__file__).resolve().parents[2]/'logs/scan_assignment/s2_b_r5_speed_integration'
HORIZON=12000


def route(scene,r,t,first,base,carrier,team):
    return compile_trajectory(_packet(carrier).astype(np.float32).astype(float),base,task_id=t,
                              robot_id=r,first_route=first,profile=scene.profile,scenario=scene,
                              planning_policy=scene.planning_policy,peer_footprints=peer_disks(team,r))


def station(base):
    return [*base[:3,3],math.atan2(base[1,0],base[0,0])]


def sample_body(study,state):
    base,carrier,joint,_,_=state
    return dict(body_poses=study.model.forward(joint,base),carrier=dict(pose=carrier))


def schedule():
    fixture=SurfaceContract(HORIZON,task_wall=28800,owned_wall=46800,input_path=R5B)
    scene=fixture.scenario
    studies=[SurfaceStudy(r,scene) for r in range(3)]
    traces=[[] for _ in studies]
    marks={0}
    routes=[]
    arms=[]
    for r,trace in enumerate(traces):
        b=se2_pose(*scene.initial_station(r))
        trace.append((b,b,np.zeros(6),'INITIAL','IDLE_MAINTENANCE'))
    def states(k):
        return [tr[min(k,len(tr)-1)] for tr in traces]
    def add_route(r,t,first):
        tr=traces[r]
        k=len(tr)-1
        b,c,q,*_=tr[-1]
        peers=[sample_body(studies[i],v) for i,v in enumerate(states(k))]
        plan=route(scene,r,t,first,b,c,peers)
        entry=dict(robot=r,task=t,first=first,begin=k,metrics=plan['metrics'],
                   route=plan['point_to_point'],quantization=plan['quantization'],policy=plan['planning_policy'])
        routes.append(entry)
        for b,c in zip(plan['A'],plan['C']):
            tr.append((b,c,q,'MOVE','TRANSPORT_JOINT_HOLD'))
        marks.update(k+i+1 for i in geometry_indices(len(plan['A']),plan['point_to_point']))
        tr.extend([(b,c,q,'PARK','TRANSPORT_JOINT_HOLD')]*plan['metrics']['no_submission'])
        marks.add(len(tr)-1)
    def add_arm(r,t,depart=False):
        tr=traces[r]
        k=len(tr)-1
        b,c,q,*_=tr[-1]
        st=studies[r]
        seed=fixture.departure_waypoints[f'r{r}_t2'] if depart else scene.endpoint_seeds[r,t]
        goal=scanner_from_ee(st.model.forward(seed,b)['link_6']) if depart else scene.world_goal(t)
        ref=ActualStartReference(st.sample(q,b),goal,st.model,JOINT_LIMITS,seed,scenario=scene,robot=r)
        arms.append(dict(robot=r,task=t,departure=depart,begin=k,reference=ref.record()))
        for i in range(1,ref.reference_steps+121):
            tr.append((b,c,ref.joint(i),'DEPARTURE' if depart else 'POSITION','ARM_POSITIONING'))
        marks.update([k+1,k+ref.arc_steps,k+ref.reference_steps,len(tr)-1])
        if not depart:
            delivery=12*math.ceil((len(tr)-1+3)/12)
            tr.extend([(b,c,ref.q1,'RETIRED_POSITION','IDLE_MAINTENANCE')]*(delivery-len(tr)+1))
            marks.add(delivery)
    # All three initial plans see the same starting footprint even when traces have already been expanded.
    for r,t in enumerate((0,2,3)):
        add_route(r,t,True)
        add_arm(r,t)
    add_arm(1,1,True)
    add_route(1,1,False)
    add_arm(1,1)
    end=max(map(len,traces))-1
    marks.update(range(0,end+1,40))
    failures=[]
    minimum=None
    for k in sorted(marks):
        values=states(k)
        team=[sample_body(st,v) for st,v in zip(studies,values)]
        for r,(st,(b,c,q,name,phase)) in enumerate(zip(studies,values)):
            st.parked=team
            g=st.geometry(station(b),q,phase)
            if g['failures']:
                failures.append(dict(step=k,robot=r,phase=name,geometry=g))
            if g['peer_gap_m'] is not None:
                minimum=g['peer_gap_m'] if minimum is None else min(minimum,g['peer_gap_m'])
    all_clock_min=None
    all_clock_failures=[]
    for k in range(end+1):
        values=states(k)
        team=[sample_body(st,v) for st,v in zip(studies,values)]
        try:
            pairs=cross_geometry(dict(robots=studies[0].contexts),team)['robot_pairs']
        except DriveCheckError as error:
            all_clock_failures.append(dict(step=k,error=str(error),details=error.details))
            continue
        gap=min(min(p['minimum_axis_gap_m'],p['carrier_min_axis_gap_m']) for p in pairs)
        all_clock_min=gap if all_clock_min is None else min(all_clock_min,gap)
    # r1 has three arm segments and two camera/delivery requests on its critical path.
    critical_path=next(r for r in reversed(arms) if r['robot']==1)
    assert critical_path['task']==1 and end==len(traces[1])-1
    conservative=end+3*(1080-120)+2*852
    result=dict(critical_path_allowance_end=conservative,scope='CPU ideal synchronous schedule, earliest 121-sample arrival after bridge, three illustrative scan intervals and next D12; retired slots hold last pose',
                horizon=HORIZON,end=end,routes=routes,arms=arms,sampled_team_states=len(marks),
                min_peer_gap_m=minimum,all_clock_peer_checks=end+1,all_clock_peer_min_m=all_clock_min,
                all_clock_peer_failures=all_clock_failures,failures=failures,
                passed=not failures and not all_clock_failures and conservative<HORIZON)
    path=GROUP/'C/schedule.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(plain(result),indent=2,allow_nan=False))
    print('Schedule',end,'checked',len(marks),'geometry failures',len(failures))


if __name__=='__main__':
    schedule()

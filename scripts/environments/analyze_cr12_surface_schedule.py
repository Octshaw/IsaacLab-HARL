"""Replay each selected first station using the real A2/controller and route compiler."""
from concurrent.futures import ProcessPoolExecutor
import math
import numpy as np

from analyze_cr12_surface_domain import CONFIG, Study, domain, part_bounds,part_check,pc,read,se2_pose
from prepare_cr12_surface_n4 import EVIDENCE
from _cr12_layout_b_scenario import load_training_scenario
from analyze_cr12_m3n50_multitask import first_route
from _cr12_multi_robot_scene import cross_geometry
import _cr12_reselected_control as a2


def replay(pair,execution=CONFIG/'execution.json',output=EVIDENCE,*,study=None):
    r,t=pair['robot_id'],pair['task_id']
    s=study or Study(r)
    s.scene=load_training_scenario(execution,120)
    base=se2_pose(*s.scene.station(r,t))
    plan=first_route(s,t)
    parts=s.parts if hasattr(s,"parts") else part_bounds(s.scene)
    snapshots={c.path:c for c in s.guard['_collision_refiner'].snapshots}
    q=np.zeros(6)
    dq=np.zeros(6)
    ctrl=s.controller()
    goal=s.scene.world_goal(t)
    ref=a2.ActualStartReference(s.sample(q,base),goal,s.model,ctrl.limits,pair['endpoint_seed'])
    mon=a2.monitor(ref,ctrl)
    checks=[]
    history=[]
    for i in range(1,ref.total_steps+1):
        data=s.sample(q,base)
        data['dq']=dq
        cmd,_,_=a2.propose(ctrl,data,ref,i)
        ctrl.commit(cmd,cmd.q,cmd.dq)
        q,dq=cmd.q.astype(float),cmd.dq.astype(float)
        history.append(q)
        poses=s.model.forward(q,base)
        mon.observe(i,i*pc.DT,pc.scanner_from_ee(poses['link_6']),ref.pose(i),goal,dq)
        if i==1 or i%40==0 or mon.reached:
            boxes=part_check(parts,s.guard['info']['colliders'],poses,snapshots)
            local=domain.pose_check(s.guard,s.model,s.scene.station(r,t),q,'ARM_POSITIONING')
            peers=list(s.parked)
            peers[r]=dict(body_poses=poses,carrier=dict(pose=base))
            try:
                cross=cross_geometry(dict(robots=s.contexts),peers)['robot_pairs']
                gap=min(min(v['minimum_axis_gap_m'],v['carrier_min_axis_gap_m']) for v in cross)
            except RuntimeError:
                gap=None
            checks.append(dict(step=i,local=local['status'],peer_gap_m=gap,workpiece_gap_m=min(v['gap_m'] for v in boxes.values()),
                               unresolved=[k for k,v in boxes.items() if not v['separated']]))
        if mon.reached:break
    hold=domain.pose_check(s.guard,s.model,s.scene.station(r,t),q,'TRANSPORT_JOINT_HOLD')
    name=f'r{r}_t{t}'
    row=dict(robot_id=r,task_id=t,route=plan['metrics'],reached=mon.reached,steps=i,final_q=q.tolist(),final_dq=dq.tolist(),
        monitor=mon.last_sample,checks=checks,departure_hold=dict(status=hold['status'],problems=hold['problems']),
        passed=bool(mon.reached and all(c['local']=='PASS' and not c['unresolved'] and c['peer_gap_m'] is not None for c in checks)))
    if 'point_to_point' in plan:row['point_to_point']=plan['point_to_point']
    np.savez_compressed(output/(name+'.npz'),q=np.array(history),bases=plan['A'],carriers=plan['C'])
    domain.save(output/(name+'.json'),row)
    return name,row['passed'],row['steps']


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as executor:
        for row in executor.map(replay,read(CONFIG/'execution.json')['pairs']):
            print(row,flush=True)

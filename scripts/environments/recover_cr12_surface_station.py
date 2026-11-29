"""Bounded recovery of the R6 r0/t3 station using its existing camera and first-route candidates."""
import shutil
import numpy as np
from analyze_cr12_surface_domain import CONFIG,read,domain,TaskJointArcReference,pc,se2_pose
from analyze_cr12_surface_schedule import replay
from review_cr12_surface_schedule import SurfaceStudy
from prepare_cr12_surface_n4 import EVIDENCE
from _cr12_surface_contract import selection
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_transport_envelope import DEFAULT_URDF
from audit_cr12_physical_candidate import gravity

OUT=EVIDENCE.with_name('20261125_m3n4_r6_r1')/'station_recovery'


def recover():
    OUT.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(CONFIG/'scene.json',OUT/'scene.json')
    doc=read(CONFIG/'execution.json')
    pair=next(r for r in doc['pairs'] if (r['robot_id'],r['task_id'])==(0,3))
    s=SurfaceStudy(0)
    goal=s.scene.world_goal(3)
    bodies=load_accepted_inputs(DEFAULT_URDF)['bodies']
    drive=selection()['parameters']
    outcomes=[]
    rows=[r for r in read(EVIDENCE/'supplement_stations.json') if r['candidate_id']==5 and r['routes'][0]['base_screen']]
    # Shorten the required arm reach around the two direct-route candidates.
    from analyze_cr12_surface_domain import M1
    radius=read(M1/'pair_evidence.json')['base_radius_m']
    start=s.scene.initial_station(0)
    others=[s.scene.initial_station(i) for i in (1,2)]
    for original in rows.copy():
        base=np.array(original['station'])
        for forward in (.08,.16,.24,.32):
            for lateral in (-.12,0.,.12):
                station=base.copy()
                station[:2]+=se2_pose(*base)[:2,:2]@[forward,lateral]
                route=domain.route(start,station,others,s.guard['workpiece']['source_world_bounds'],radius,s.scene.planning_policy.planning_v_max)
                if route['base_screen']:rows.append(dict(station=station.tolist()))
    for row in rows:
        station=row['station']
        base=se2_pose(*station)
        ref=TaskJointArcReference(s.sample(np.zeros(6),base),goal,s.model)
        for branch,q in enumerate(ref.endpoint_solutions):
            p,a=pc.pose_error(ref.model.forward(q,base)['link_6'],pc.ee_from_scanner(goal))
            tau=gravity(s.model,q,base,bodies)['hold']
            trial=dict(station=station,branch=branch,seed=q.tolist(),torque=tau.tolist(),fk=[p,a])
            outcomes.append(trial)
            if p>pc.POSITION_TOLERANCE or a>pc.ANGLE_TOLERANCE or np.any(abs(tau)>drive['max_force']) or np.max(abs(tau/drive['kp']))>.035:
                continue
            trial['geometry']=[s.geometry(station,q*f)['failures'] for f in np.linspace(0.,1.,21)]
            if any(trial['geometry']):continue
            pair.update(station_xyzyaw=station,endpoint_seed=q.tolist(),station_source='R6-R1 r0/t3 recovered station')
            path=OUT/'candidate.json'
            domain.save(path,doc)
            result=replay(pair,path,OUT)
            trial['a2']=result
            if result[1]:
                domain.save(OUT/'station_trials.json',outcomes)
                print(result,flush=True)
                return
    domain.save(OUT/'station_trials.json',outcomes)
    print('No replacement in bounded first-station set')


if __name__=='__main__':
    recover()

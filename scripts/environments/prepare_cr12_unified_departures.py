"""Recover nonzero transport postures from accepted first-leg A2 traces."""
import numpy as np
from prepare_cr12_surface_n4 import EVIDENCE
from analyze_cr12_surface_domain import CONFIG,read,domain,se2_pose,pc
from review_cr12_surface_schedule import SurfaceStudy,position
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_demo_spec import motion_for
from recover_cr12_surface_station import OUT

def build():
    scene=load_training_scenario(OUT/'candidate.json',240)
    options,review={},{}
    previous_results=read(CONFIG/'reference_schedule.json')
    for r in range(3):
        s=SurfaceStudy(r)
        s.scene=scene
        for task in scene.legal_tasks(r):
            key=f'r{r}_t{task}'
            evidence=OUT if (r,task)==(0,3) else EVIDENCE
            leg=read(evidence/(key+'.json'))
            base=se2_pose(*scene.station(r,task))
            station=scene.station(r,task)
            with np.load(evidence/(key+'.npz')) as f:
                trace=f['q']
            q=np.asarray(leg['final_q'])
            dq=np.asarray(leg['final_dq'])
            original=s.geometry(station,q,'TRANSPORT_JOINT_HOLD')
            for waypoint in trace[::-120]:
                if s.geometry(station,waypoint,'TRANSPORT_JOINT_HOLD')['failures']:continue
                if r==1:
                    prior=previous_results['consecutive'] if task==1 else previous_results['shared']['departure']
                    if np.array_equal(waypoint,prior['waypoint']):
                        result=prior['stationary_departure']
                        hold=prior['hold']
                        break
                ctrl=pc.CommandIntegrator(q,profile=motion_for(scene.profile,scenario=scene))
                actual,_,result=position(s,ctrl,q,dq,base,pc.scanner_from_ee(s.model.forward(waypoint,base)['link_6']),waypoint)
                hold=s.geometry(station,actual,'TRANSPORT_JOINT_HOLD')
                if result['reached'] and not result['errors'] and not hold['failures']:break
            else:raise ValueError('No witnessed departure for '+key)
            options[key]=waypoint.tolist()
            review[key]=dict(original=original,departure=result,transport=hold)
            print(key,result['steps'],hold['moving_margin_m'],flush=True)
    domain.save(CONFIG/'departure_waypoints.json',options)
    domain.save(CONFIG/'unified_departure_review.json',review)

if __name__=='__main__':
    build()

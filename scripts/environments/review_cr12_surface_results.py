"""Independently read R6 native feedback, selected optical rays and ideal endpoint loads."""
import json
import numpy as np

from analyze_cr12_surface_domain import CONFIG, domain, pc, read, se2_pose
from prepare_cr12_surface_n4 import EVIDENCE
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_layout_b_workpiece import geometry
from _cr12_scanner_measurement import profile
from _cr12_surface_viewpoints import Intersections, component_labels
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_transport_envelope import DEFAULT_URDF
from audit_cr12_physical_candidate import gravity


def audit_native(mode):
    folder=EVIDENCE/mode/'attempt_01'
    load=lambda name: read(folder/(name+'.json'))
    native,cam,run,owner,warm,initial=(load(k) for k in ('native','camera_result','result','owner','initial_warmup','preflight'))
    initial=initial['initial']
    goal=np.array(initial['scanner'])
    feedback=[]
    streak=longest=0
    with (folder/'probe_trace.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            if '"event": "mounted_native_sample"' not in line:
                continue
            row=json.loads(line)
            if row.get('event')!='mounted_native_sample' or row.get('robot_id')!=1:continue
            sample=row['sample']
            position,angle=pc.pose_error(pc.scanner_from_ee(np.array(sample['body_poses']['link_6'])),goal)
            speed=max(abs(np.array(sample['dq'])))
            valid=position<=pc.POSITION_TOLERANCE and angle<=pc.ANGLE_TOLERANCE and speed<=.01
            streak=streak+1 if valid else 0
            longest=max(longest,streak)
            feedback.append(dict(clock=sample['clock'],position_mm=position*1000,angle_deg=np.degrees(angle),
                max_abs_dq=float(speed),joint2_target_gap=float(initial['q_target'][1]-sample['q'][1])))
    fail=native['first_failure']
    summary=native['owner_summary']
    assert [r['clock'][0] for r in feedback]==list(range(1,len(feedback)+1))
    return dict(mode=mode,task=initial['task_id'],initial=initial,read_samples=len(feedback),first=feedback[0],last=feedback[-1],
        longest_in_tolerance_samples=longest,failure={k:fail[k] for k in ('category','where','message','details')},
        headless=native['headless'],warmup_updates=warm['steps'],warmup_physics_unchanged=warm['before']==warm['after'],
        arrived=native['arrived'],task_begin_calls=summary['lifecycle']['begin_calls'],windows=len(summary['request_reuse']['windows']),
        rgb_reads=cam['rgb_reads']['count'],depth_reads=cam['depth_reads']['count'],frame=cam['frame'],finished_camera=cam['finished_camera'],
        business_off=summary['lifecycle']['off_confirmed_count'],exit_code=owner['exit_code'],forced=owner['forced'],
        remaining=owner['remaining'],app_closed=run['app_close_returned'],playing_s=run['playing_elapsed_s'],owned_s=owner['elapsed_s'])


def final_targets(scene):
    _,mesh,v=geometry(scene)
    faces=np.array(mesh.faces)
    lab=component_labels(faces,len(v))
    ray=Intersections(v[faces])
    manifest=read(CONFIG/'pool_manifest.json')['generation_stats']
    panel=manifest['component']
    optics=profile()['derived_simulation_parameter']
    w,h=optics['resolution']
    near,far=optics['measurement_depth_range_m']
    targets=[]
    for t,im in enumerate(scene._imaging['tasks']):
        camera=np.array(im['desired_camera_world'])
        np.testing.assert_allclose(scene.world_goal(t)@scene._imaging['mount']['T_SC'],camera,rtol=0,atol=1e-12)
        rays=[]
        for y in (-1,0,1):
            for x in (-1,0,1):
                direction=camera[:3,:3]@[1,-x*(w-1)/(2*optics['nominal_focal_px']),-y*(h-1)/(2*optics['nominal_focal_px'])]
                i,z=ray.first(camera[:3,3],direction)
                rays.append(dict(pixel_offset=[x,y],first_face=i,z_m=z,selected_panel=i is not None and lab[i].item()==panel,
                    in_range=z is not None and near<=z<=far))
        assert rays[4]['selected_panel'] and abs(rays[4]['z_m']-.3)<1e-7
        targets.append(dict(task_id=t,candidate=scene._document['tasks'][t]['candidate'],camera_world=camera.tolist(),
            scanner_world=scene.world_goal(t).tolist(),rays=rays))
    return targets


def inventory(scene,native):
    rows=read(CONFIG/'pair_inventory.json')
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    bodies=load_accepted_inputs(DEFAULT_URDF)['bodies']
    baseline=read(CONFIG.parent/'cr12_pd_runtime_reference_v1.json')['pd_selection']['effort_limits']
    c1=read(CONFIG.parent/'cr12_full_arm_drive_tuned_r8_v1.json')['max_force']
    for row in rows:
        r,t=row['robot_id'],row['task_id']
        row['experiment_permitted']=scene.legal_pair(r,t)
        if not row['experiment_permitted']:
            row.update(physical_feasibility='UNKNOWN',ideal_a2=None)
            continue
        trace=read(EVIDENCE/f'r{r}_t{t}.json')
        limits=c1 if r==1 else baseline
        tau=gravity(model,np.array(scene.endpoint_seeds[r,t]),se2_pose(*scene.station(r,t)),bodies)['hold']
        row.update(ideal_a2=dict(reached=trace['reached'],passed=trace['passed'],steps=trace['steps'],
            geometry_samples=len(trace['checks']),minimum_peer_gap_m=min(c['peer_gap_m'] for c in trace['checks'])),
            route=trace['route'],static_torque_Nm=tau.tolist(),effort_limits_Nm=limits,
            static_over_limit_joints=(np.flatnonzero(abs(tau)>limits)+1).tolist(),
            physical_feasibility='UNVERIFIED')
        match=next((v for v in native if r==1 and t==v['task']),None)
        if match:
            row['native']=dict(outcome='STOPPED_BEFORE_SCAN',mode=match['mode'],step=match['last']['clock'][0],
                failure=match['failure']['category'])
    return rows


if __name__=='__main__':
    scene=load_training_scenario(CONFIG/'execution.json',240)
    outcomes=[audit_native(s) for s in ('S1','S2')]
    domain.save(EVIDENCE/'native_review.json',outcomes)
    domain.save(CONFIG/'final_targets.json',final_targets(scene))
    domain.save(CONFIG/'pair_inventory.json',inventory(scene,outcomes))

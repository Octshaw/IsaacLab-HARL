"""Independent CPU review of a servo prefix, including next actual feedback."""
import argparse
import json
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import _cr12_pose_control as pc
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_transport_envelope import DEFAULT_URDF
from _cr12_transport_envelope import load_cr12_geometry
from _cr12_authored_collision_refinement import restore_context
from _cr12_multi_robot_scene import validate_team_candidates
from audit_cr12_physical_candidate import gradient, gravity


def review(folder):
    start=time.perf_counter()
    read=lambda n:json.loads((folder/n).read_bytes())
    f=read('preflight.json')
    init=f['initial']
    cfg=f['servo_config']
    owner=read('owner.json')
    data=[json.loads(line) for line in (folder/'servo.jsonl').open()] if (folder/'servo.jsonl').exists() else []
    commits=[r for r in data if r['kind']=='commit']
    selected_steps={r['step'] for r in commits[::120]+commits[-1:]}
    geometry_sources=selected_steps|{step+1 for step in selected_steps}
    replayed_intervals=[]
    teams={}
    context=None
    frames={}
    with (folder/'probe_trace.jsonl').open('rb') as stream:
        for line in stream:
            if b'"m2_native_context"' in line[:90]:
                row=json.loads(line)
                if row['event']=='m2_native_context':
                    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
                    geo=load_cr12_geometry()
                    robots=row['robots']
                    for robot in robots:
                        robot.update(model=model,envelope_geometry=geo,configuration=SimpleNamespace(**robot['configuration']),
                                     scenario=row['scenario'])
                        restore_context(robot)
                    context=dict(robots=robots,scenario=row['scenario'])
            if b'"mounted_native_sample"' not in line[:90]:
                continue
            row=json.loads(line)
            if row['event']=='mounted_native_sample' and row['sample']['clock'][0] in geometry_sources:
                teams.setdefault(row['sample']['clock'][0],{})[row['robot_id']]=row['sample']
            if row['event']=='mounted_native_sample' and row['robot_id']==init['robot_id']:
                s=row['sample']
                frames[s['clock'][0]]={k:s[k] for k in ('clock','root_pose','q','dq','carrier')}
                frames[s['clock'][0]]['scanner']=pc.scanner_from_ee(s['body_poses']['link_6'])
    selected=lambda name:[r for r in data if r['kind']==name]
    result=dict(owned_wall_s=owner['elapsed_s'],remaining=owner['remaining'],forced=owner['forced'],actual_boundaries=len(frames),
                first_failure=read('native.json').get('first_failure'),written=len(commits),paired=0)
    if not commits:
        status=read('native.json')
        result.update(native_phase=status['phase'],native_error=status.get('error'),physics=status['physics'],
                      reviewer_s=time.perf_counter()-start)
        return result
    setup=selected('setup')[0]
    j=setup['parameters']['joints']
    np.testing.assert_array_equal(j['get_dof_max_forces'],cfg['effort_limit'])
    for key in ('get_dof_stiffnesses','get_dof_dampings'): np.testing.assert_array_equal(j[key],np.zeros(6))
    np.testing.assert_allclose(j['get_dof_max_velocities'],.2)
    ref=selected('reference')[0]['value']
    first=commits[0]['step']
    assert np.array_equal(frames[first]['q'],np.float32(init['q'])) and np.array_equal(frames[first]['dq'],np.float32(init['dq']))
    ids=[setup['identity']['articulation']['joint_names'].index(n) for n in cfg['joint_names']]
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    bodies=load_accepted_inputs(DEFAULT_URDF)['bodies']
    def at(k):
        u=np.clip(k/ref['arc_steps'],0.,1.)
        return np.array(ref['q_start'])+(np.array(ref['q_endpoint_ik'])-ref['q_start'])*(u**3*(10+u*(-15+6*u)))
    props={r['step']:r for r in selected('proposal')}
    samples=[]
    mask=[]
    energy_gradient_deltas=[]
    for i,c in enumerate(commits):
        step=c['step']
        assert step==first+i
        s=frames[step]
        p=props[step]
        k=init['start_k']+i+1
        assert p['k']==k
        qr=at(k)
        vr=(qr-at(k-1))/pc.DT
        np.testing.assert_allclose(qr,p['q_ref'],atol=2e-7,rtol=0)
        np.testing.assert_allclose(vr,p['dq_ref'],atol=1e-7,rtol=0)
        g=np.array(p['gravity_native'])[6+np.array(ids)]
        np.testing.assert_array_equal(g,p['gravity'])
        hold=gravity(model,np.array(s['q']),np.array(s['root_pose']),bodies)['hold']
        raw=np.float32(cfg['kp'])*(np.float32(qr)-np.float32(s['q']))+np.float32(cfg['kd'])*(np.float32(vr)-np.float32(s['dq']))+np.float32(g)
        np.testing.assert_allclose(raw,p['raw'],atol=3e-5,rtol=2e-6)
        clipped=np.clip(raw,-np.array(cfg['effort_limit']),np.array(cfg['effort_limit']))
        np.testing.assert_allclose(clipped,p['effort'],atol=3e-5,rtol=2e-6)
        for key in ('setter','getter'):
            np.testing.assert_array_equal(np.array(c[key])[ids],p['effort'])
        if step in selected_steps:
            numerical=gradient(model,np.asarray(s['q']),np.asarray(s['root_pose']),bodies,1e-5)
            energy_gradient_deltas.append(abs(numerical-g))
            samples_team=[teams[step][r] for r in range(len(context['robots']))]
            for source in samples_team:
                source['body_poses']={name:np.asarray(pose) for name,pose in source['body_poses'].items()}
                source['carrier']['pose']=np.asarray(source['carrier']['pose'])
            phases=['PASSIVE']*len(samples_team)
            phases[init['robot_id']]='ARM_POSITIONING'
            predicted=np.array(s['q'])+pc.DT*np.clip(s['dq'],-.2,.2)
            for endpoint in (predicted,qr):
                commands=[None]*len(samples_team)
                commands[init['robot_id']]=endpoint
                check=validate_team_candidates(context,samples_team,q_commands=commands,phases=phases)
                assert check['status']=='PASS'
            after=teams.get(step+1,{})
            if len(after)==len(samples_team):
                check=validate_team_candidates(context,samples_team,q_commands=[after[r]['q'] for r in range(len(after))],
                                               carrier_poses=[np.asarray(after[r]['carrier']['pose']) for r in range(len(after))],phases=phases)
                assert check['status']=='PASS'
                replayed_intervals.append(step)
        if step+1 in frames:
            v=frames[step+1]
            assert abs(v['clock'][1]-s['clock'][1]-.008333333767950535)<1e-12
            goal_err=pc.pose_error(v['scanner'],ref['fixed_world_goal'])
            ref_scanner=pc.scanner_from_ee(model.forward(qr,np.array(ref['actual_base']))['link_6'])
            reference_error=pc.pose_error(v['scanner'],ref_scanner)
            displacement=np.array(v['q'])-s['q']
            prediction_error=displacement-pc.DT*np.clip(s['dq'],-.2,.2)
            samples.append([k,qr,vr,v['q'],v['dq'],g,raw,clipped,goal_err,abs(g-hold),displacement,prediction_error,reference_error])
            mask.append((abs(raw)>cfg['effort_limit']).tolist())
    if samples:
        keys=('k','q_ref','dq_ref','q','dq','gravity','raw','effort','goal_error','gravity_error','measured_step','prediction_error','reference_error')
        a={key:np.array(vals) for key,vals in zip(keys,zip(*samples))}
        stable=(a['goal_error'][:,0]<=.002)&(a['goal_error'][:,1]<=np.deg2rad(.25))&(abs(a['dq']).max(axis=1)<=.01)&(a['k']>=ref['reference_steps'])
        a['stable']=stable
        np.savez_compressed(folder/'review_samples.npz',**a)
        runs=np.diff(np.where(np.r_[True,~stable,True])[0])-1
        result.update(paired=len(samples),range_k=[samples[0][0],samples[-1][0]],peak_gravity_model_delta_Nm=np.max(a['gravity_error'],axis=0).tolist(),
                      peak_tracking_rad=np.max(abs(a['q_ref']-a['q']),axis=0).tolist(),peak_speed_rad_s=abs(a['dq']).max(axis=0).tolist(),
                      peak_effort_Nm=abs(a['effort']).max(axis=0).tolist(),clipped_samples=np.sum(mask,axis=0).tolist(),
                      peak_prediction_error_rad=abs(a['prediction_error']).max(axis=0).tolist(),
                      peak_actual_step_rad=abs(a['measured_step']).max(axis=0).tolist(),
                      peak_scanner_reference_error_m_rad=a['reference_error'].max(axis=0).tolist(),
                      longest_clip_samples=[int((np.diff(np.where(np.r_[True,~v,True])[0])-1).max()) for v in np.array(mask).T],
                      longest_stable_count=int(runs.max()),final_scanner_m_rad=a['goal_error'][-1].tolist(),
                      final_tracking_rad=(a['q_ref']-a['q'])[-1].tolist())
    result.update(gravity_offset=6,named_indices=ids,parameters=j,reference=ref,
                  energy_gradient_delta_Nm=np.max(energy_gradient_deltas,axis=0).tolist(),
                  finished_window=bool(selected('window_complete')),first_physics=first,
                  independently_replayed_geometry_steps=sorted(selected_steps),
                  independently_replayed_measured_intervals=replayed_intervals,
                  geometry={kind:len(selected(kind)) for kind in ('initial_geometry','measured_interval_geometry','predicted_geometry','nominal_geometry')},
                  cost_s={name:sum(float(r[name]) for r in rows) for name,rows in
                          [('gravity_s',list(props.values())),('pd_s',list(props.values())),('conversion_s',list(props.values())),('write_read_s',commits)]},
                  reviewer_s=time.perf_counter()-start)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    folder=p.parse_args().folder
    result=review(folder)
    (folder/'independent_servo_review.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf8')
    print(result['written'],result['paired'],result.get('range_k'),result.get('peak_gravity_model_delta_Nm'))

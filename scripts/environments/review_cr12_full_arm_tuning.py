"""Stream current R8 traces into compact, independently calculated response metrics."""
import gzip
import json
from pathlib import Path
import sys
import numpy as np
import _cr12_pose_control as pc

def review(attempt):
    frozen=json.loads((attempt/'preflight.json').read_bytes())
    groups={}; monitors={}; params=None; rejection=None; ref=None; posts=0; prev=0; sealed=None
    with (attempt/'probe_trace.jsonl').open(encoding='utf8') as fd:
        for line in fd:
            if not any(token in line for token in ('"r8_', '"mounted_parameter_admission"', '"physics_post"', '"probe_sealed"')):
                continue
            e=json.loads(line); k=e['event']
            if k=='physics_post':
                posts+=1
                assert posts==e['clock']['post_count']
            if k=='mounted_parameter_admission':params=e['evidence']['joints']
            if k=='r8_reference':ref=e['value']
            if k=='r8_rejected':rejection=e
            if k=='r8_monitor':monitors[e['n']]=e['monitor']
            if k=='probe_sealed':
                sealed={field:e['probe'].get(field) for field in ('status','first_failure','completed','protocol_callbacks')}
            if k=='r8_sample':
                clock=e['clock']
                assert clock[0]==posts and (not prev or prev+1==posts)
                prev=posts
                groups.setdefault(e['case'],[]).append(e)
    results={}
    for name,rows in groups.items():
        n=len(rows)
        assert [r['n'] for r in rows]==list(range(n))
        q,dq,qt,vt=[np.array([r[k] for r in rows]) for k in ('q','dq','q_target','v_target')]
        err=q-qt; vel=dq-vt; tail=err[-120:]
        metrics=dict(samples=n,clock0=rows[0]['clock'],clock1=rows[-1]['clock'],q_peak_abs_rad=abs(err).max(axis=0),
                     q_rms_rad=np.sqrt((err**2).mean(axis=0)),dq_rms_rad_s=np.sqrt((vel**2).mean(axis=0)),
                     tail_mean_rad=tail.mean(axis=0),tail_range_rad=np.ptp(tail,axis=0),tail_dq_rms=np.sqrt((dq[-120:]**2).mean(axis=0)),
                     actual_displacement=q[-1]-q[0],q_final=q[-1],dq_final=dq[-1],scanner_last=rows[-1]['scanner'],max_dq_abs=abs(dq).max(axis=0))
        if name!='A2':
            case=next(c for c in frozen['cases'] if c['name']==name)
            assert n==case['steps']+1
            assert np.array_equal(q[0],np.float32(case['q']))
            assert np.array_equal(qt[0],np.float32(case['target'])) and not np.any(vt[0])
            assert not np.any(dq[0])
            if name not in ('T2','T3'):
                assert np.all(qt==np.float32(case['target'])) and not np.any(vt)
            metrics['max_forbidden_N']=max((r.get('forbidden_N') or 0 for r in rows))
            metrics['max_root_carrier_xyz_m']=max(np.linalg.norm(np.array(r['root'][:3])-r['carrier'][:3]) for r in rows)
            if name=='T2':
                # Relative response removes the loaded hold bias using late actual plateau.
                base=float(q[0,1]);final=float(q[-120:,1].mean()); change=final-base
                hit=np.flatnonzero((q[:,1]-base)/change>=.9) if change else []
                metrics.update(actual_response90_s=float(hit[0]/120) if len(hit) else None,
                    overshoot_relative_to_final_rad=float(max(0,((q[:,1]-final)*np.sign(change)).max())))
            if name=='T3':
                metrics['tracking_range_rad']=np.ptp(q[1:481],axis=0)
                metrics['command_range_rad']=np.ptp(qt[1:481],axis=0)
                metrics['settled_cycle_range_rad']=np.ptp(q[241:481],axis=0)
                metrics['settled_cycle_rms_vel_error']=np.sqrt((vel[241:481]**2).mean(axis=0))
        else:
            # Target at row i+1 is the native readback after integrating the
            # command accepted on row i. Measure its original proposal margin.
            assert np.max(abs((qt[1:]-qt[:-1])/pc.DT-vt[1:]),initial=0.)<1e-6
            metrics['max_committed_candidate_error_rad']=abs(qt[1:]-q[:-1]).max(axis=0,initial=0.)
            assert np.max(metrics['max_committed_candidate_error_rad'])<=.035
            assert np.max(abs(vt))<=.15
            stable_start=None; stable_count=0
            for row in rows[1:]:
                i=row['n']
                if i not in monitors:
                    continue
                m=monitors[i]
                actual=pc.pose_from_wxyz(*row['scanner'])
                pos,angle=pc.pose_error(actual,frozen['goal'])
                assert np.allclose([pos,angle],[m['position_error_m'],m['orientation_error_rad']],atol=1e-10,rtol=0)
                stable=(m['time']>=ref['reference_seconds']-1e-6 and pos<=pc.POSITION_TOLERANCE and
                        angle<=pc.ANGLE_TOLERANCE and max(abs(x) for x in row['dq'])<=.01)
                if stable and stable_start is None:stable_start=m['time']
                if not stable:stable_start=None
                stable_count=stable_count+1 if stable else 0
                assert stable_count==m['stable_count']
            metrics['independent_stable_count']=stable_count
            metrics['independent_stable_span_s']=0 if stable_start is None else monitors[max(monitors)]['time']-stable_start
            times=np.array([r['clock'][1] for r in rows])
            assert np.allclose(times-times[0],np.arange(n)*pc.DT,atol=1e-5,rtol=0)
            if monitors and monitors[max(monitors)]['status']=='POSE_REACHED':
                assert sorted(monitors)==list(range(1,n)) and stable_count>=121
                assert metrics['independent_stable_span_s']>=1.-1e-6
                assert rejection is None and sealed and sealed['first_failure'] is None and sealed['status']=='COMPLETE'
        results[name]=metrics
    f=frozen['settings'];matched=bool(params) and all(np.allclose(params[k],v) for k,v in
        [('get_dof_stiffnesses',f['kp']),('get_dof_dampings',f['kd']),('get_dof_max_forces',f['max_force']),('get_dof_max_velocities',[.2]*6)])
    result=dict(arm=frozen['arm'],mode=frozen['mode'],native_parameter_match=matched,joints=params,physics_posts=posts,cases=results,
                reference=ref,feedback_count=len(monitors),last_monitor=monitors.get(max(monitors,default=0)),rejection=rejection,sealed=sealed)
    with (attempt/'r8_response.json').open('w',encoding='utf8') as file:
        json.dump(result,file,indent=2,default=lambda x:x.tolist(),allow_nan=False)
    with gzip.open(attempt/'r8_feedback.jsonl.gz','wt',encoding='utf8') as file:
        for name,rows in groups.items():
            for row in rows:
                data={k:row[k] for k in ('case','n','clock','q','dq','q_target','v_target','root','carrier','scanner')}
                if name=='A2':data['monitor']=monitors.get(row['n'])
                else:data['forbidden_N']=row['forbidden_N']
                file.write(json.dumps(data,separators=(',',':'))+'\n')

if __name__=='__main__':
    review(Path(sys.argv[1]))


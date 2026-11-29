"""Recompute fixed WORLD waypoint errors and signed servo terms from one local Journal."""
import json
import math
from pathlib import Path

import numpy as np

from _cr12_bounded_motion import LocalMotion, WaypointPositioning, frozen_joint_arrays
from _cr12_multi_robot_runtime import pc, plain
from _cr12_transport_envelope import DEFAULT_URDF
from run_cr12_isolated_camera import atomic_compact_json


def journal_records(folder):
    with (folder/'probe_trace.jsonl').open('rb') as stream:
        for line in stream:
            if any(k in line[:110] for k in (b'"m2_source_boundary"', b'"r4_servo_proposal"', b'"r4_servo_commit"',
                                             b'"r4_servo_feedback"', b'"waypoint_observation"', b'"waypoint_goal"')):
                yield json.loads(line)


def examine(folder, records=None):
    f = json.loads((folder/'preflight.json').read_bytes())
    init, cfg = f['initial'], f['servo_config']
    motion = LocalMotion(init, f['local_speed'], frozen_joint_arrays(f))
    end = motion.warm + motion.joint_steps
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    rows, phases, proposals, commits, feedback, recorded = [], {}, {}, {}, set(), {}
    goal = None
    guard_contract = None
    guard = None
    count = best = 0
    first = stable = None
    for item in (journal_records(folder) if records is None else records):
        ev = item['event']
        if ev == 'm2_source_boundary':
            s = item['samples'][1]
            step, t = s['clock']
            if goal is None:
                goal = pc.scanner_from_ee(model.forward(init['joint_endpoint'], s['body_poses']['agv'])['link_6'])
                if 'fixed_world_goal' in init:
                    goal = np.asarray(init['fixed_world_goal'])
            pos, ang = pc.pose_error(pc.scanner_from_ee(s['body_poses']['link_6']), goal)
            q, v = np.array(s['q']), np.array(s['dq'])
            consumed = step - 1
            assert consumed == len(rows)
            r = motion.at(max(1, consumed))
            e = q - r['q']
            phase = 'initial' if not consumed else 'warm' if consumed <= motion.warm else 'motion' if consumed <= end else 'hold'
            inside = pos <= .002 and ang <= math.radians(.25) and max(abs(v)) <= .01
            if guard_contract and consumed == motion.b_end:
                guard = WaypointPositioning(motion, model, s, goal, f['local_speed']['actual_joint_guard_rad_s'])
            if not guard_contract and consumed >= end and inside:
                if not count:
                    began = t
                count += 1
                best = max(best, count)
                if first is None:
                    first = consumed-end
                if count >= 121 and t-began >= 1.-1.e-6 and stable is None:
                    stable = consumed-end
            else:
                count = 0
            row = dict(step=step, consumed=consumed, phase=phase, time=t, q=q, dq=v, error=e,
                       ref=r['q'], vref=r['v'], aref=r['a'], pos_m=pos, angle_deg=math.degrees(ang),
                       stable_count=count, hold_steps=consumed-end)
            rows.append(row)
            phases.setdefault(phase, []).append(row)
        elif ev=='waypoint_goal':
            np.testing.assert_allclose(item['target_world'],goal,rtol=0,atol=1.e-12)
            guard_contract = item.get('guard_contract')
            assert guard_contract in (None, WaypointPositioning.contract)
        elif ev=='waypoint_observation':
            if guard_contract:
                k = item['prior_step']
                assert guard is not None and k in feedback and k == item['consumed'] == rows[-1]['consumed']
                assert item['clock'] == s['clock']
                try:
                    check = guard.observe(s,k)
                except pc.PoseCheckError:
                    check = guard.monitor.last_sample
                assert check.keys() == item['monitor'].keys()
                for key,value in check.items():
                    if isinstance(value,float):
                        np.testing.assert_allclose(value,item['monitor'][key],rtol=0,atol=1.e-11)
                    else:
                        assert value == item['monitor'][key]
                count=guard.monitor.stable_count
                rows[-1]['stable_count']=count
                best=max(best,count)
                if count and first is None:first=k-end
                if guard.monitor.reached:stable=k-end
            recorded[item['consumed']]=item
        elif item.get('robot_id')==1:
            if ev=='r4_servo_proposal':
                k=item['step']
                r=motion.at(k)
                source_row=rows[k-1]
                p=np.float32(cfg['kp'])*(np.float32(r['q'])-np.float32(source_row['q']))
                d=np.float32(cfg['kd'])*(np.float32(r['v'])-np.float32(source_row['dq']))
                np.testing.assert_allclose(p+d+np.float32(item['gravity']),item['raw'],atol=3.e-5,rtol=2.e-6)
                proposals[k]=dict(p=p,d=d,g=item['gravity'],raw=item['raw'],effort=item['effort'],ids=item['ids'])
            elif ev=='r4_servo_commit':
                k=item['step']
                value=np.array(item['getter'])[proposals[k]['ids']]
                np.testing.assert_array_equal(value,proposals[k]['effort'])
                commits[k]=value
            elif ev=='r4_servo_feedback':
                k=item['prior_step']
                assert k==rows[-1]['consumed'] and k not in feedback
                np.testing.assert_array_equal(np.array(item['getter'])[proposals[k]['ids']],commits[k])
                feedback.add(k)
    if not rows:
        return dict(source_boundaries=0)
    if guard_contract and recorded:
        assert list(recorded)==list(range(motion.b_end+1,max(recorded)+1))
    elif recorded:
        assert set(recorded)==set(range(end,rows[-1]['consumed']+1))
    if not guard_contract:
        for k,obs in recorded.items():
            r=rows[k]
            np.testing.assert_allclose([obs['position_m'],math.degrees(obs['angle_rad'])],[r['pos_m'],r['angle_deg']],atol=1.e-11)
            assert obs['stable_count']==r['stable_count']
    summaries={}
    for phase, group in phases.items():
        e=np.array([r['error'] for r in group])
        v=np.array([r['dq'] for r in group])
        idx=abs(e).argmax(axis=0)
        summaries[phase]=dict(intervals=len(group),signed_peak_error=e[idx,np.arange(6)],
            peak_error_feedback_step=[group[i]['step'] for i in idx],abs_peak_velocity=abs(v).max(axis=0))
    keys={1,motion.warm+1,motion.warm+2,end+1,len(rows)}
    keys.update(motion.warm+j for j in (101,176,252,326,401,452))
    keys.update(end+1+j for j in (24,48,73,98,112,120,240,360,480,600,720,840,960))
    cuts=[]
    for step in sorted(keys):
        if step<1 or step>len(rows):
            continue
        r=rows[step-1].copy()
        k=r['consumed']
        if k in commits:
            r['paired_j3_terms']={a:proposals[k][a][2] for a in ('p','d','g','raw','effort')}
            r['paired_j3_terms']['getter']=commits[k][2]
            r['paired_j3_terms']['source_step']=k
        cuts.append(r)
    result=dict(guard_contract=guard_contract or 'historical_endpoint_only',
                guard_first_failure=None if guard is None or guard.monitor.failure is None else guard.monitor.failure.category,
                goal_world=goal,phases=summaries,first_inside_hold_steps=first,stable_hold_steps=stable,
                best_count=best,measured_end=rows[-1],checkpoints=cuts,submitted=len(commits),
                paired=len(feedback),unpaired=sorted(commits.keys()-feedback),online_observations=len(recorded),
                reference_velocity_peak=np.max(np.abs([r['vref'] for r in rows]),axis=0),
                reference_accel_peak=np.max(np.abs([r['aref'] for r in rows]),axis=0))
    if 'fixed_world_goal' in init:
        result['endpoint_trace'] = [[r['step'], r['time'], r['pos_m'], r['angle_deg'],
                                     max(abs(r['dq'])), r['stable_count']] for r in rows if r['consumed'] >= end]
    return plain(result)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    atomic_compact_json(args.output,examine(args.folder))

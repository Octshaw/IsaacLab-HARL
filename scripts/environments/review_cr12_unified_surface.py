"""Offline review of the R6-R1 raw mounted data and the changed first-station route."""
import math
import numpy as np
from _cr12_surface_contract import CONFIG, selection
from _cr12_pose_control import scanner_from_ee, pose_error
from analyze_cr12_surface_domain import domain, read
from prepare_cr12_surface_n4 import EVIDENCE
from recover_cr12_surface_station import OUT
from review_cr12_surface_schedule import SurfaceStudy

ROOT = OUT.parent
DRIVE = selection()['parameters']


def review_attempt(folder):
    import json
    pre = read(folder/'preflight.json')['initial']
    robot = pre['robot_id']
    active = np.array(pre['q_target'], dtype=np.float32).astype(float)
    velocity = np.array(pre['v_target'], dtype=np.float32).astype(float)
    rows, parameters, graphics = [], {}, []
    commits = 0
    with (folder/'probe_trace.jsonl').open(encoding='utf-8') as trace:
        for line in trace:
            e = json.loads(line)
            if e['event'] == 'mounted_parameter_admission':
                parameters[e['robot_id']] = e['evidence']
            elif e['event'] == 'm2_camera_graphics':
                p = e['evidence']['query']['pose']
                graphics.append({k:p[k] for k in ('physics_clock','position_error_m','orientation_error_rad','pass')})
            elif e['event'] == 'mounted_native_sample' and e['robot_id'] == robot:
                sample = e['sample']
                gap = active - sample['q']
                p, a = pose_error(scanner_from_ee(np.array(sample['body_poses']['link_6'])), pre['scanner'])
                model = gap * DRIVE['kp'] + (velocity - sample['dq']) * DRIVE['kd']
                rows.append(dict(clock=sample['clock'], q=sample['q'], dq=sample['dq'], prior_active_q=active.tolist(),
                    prior_active_dq=velocity.tolist(), gap_rad=gap.tolist(), linear_PD_estimate_Nm=model.tolist(),
                    position_mm=p*1000, angle_deg=math.degrees(a), max_abs_dq=max(map(abs,sample['dq']))))
            elif e['event'] == 'isolated_a2_commit':
                active, velocity = map(np.asarray, (e['q_cmd'], e['dq_cmd']))
                commits += 1
    camera = read(folder/'camera_result.json')
    native, owner, result = (read(folder/name) for name in ('native.json','owner.json','result.json'))
    same = all(p['joint_order']==parameters[0]['joint_order'] and p['joints']==parameters[0]['joints']
               and p['bodies']==parameters[0]['bodies'] for p in parameters.values())
    expected = {'get_dof_stiffnesses':DRIVE['kp'],'get_dof_dampings':DRIVE['kd'],
        'get_dof_max_forces':DRIVE['max_force'],'get_dof_max_velocities':[.2]*6}
    c1 = {r:all(np.allclose(p['joints'][k],v,atol=1e-6,rtol=0) for k,v in expected.items())
          for r,p in parameters.items()}
    f = native.get('first_failure') or {}
    return dict(pair=[robot,pre['task_id']],nominal_q=pre['q'],nominal_dq=pre['dq'],static_torque_Nm=pre['static_hold_torque_Nm'],
        rows=rows,parameters=parameters,identical_body_and_joint_getters=same,all_C1=c1,dual_commits=commits,
        graphics=graphics,arrival=camera['arrival'],camera_finished=camera['finished_camera'],phases=camera['phase_history'],
        first_failure={k:f.get(k) for k in ('category','message','details','where')},owned_seconds=owner['elapsed_s'],
        forced=owner['forced'],remaining=owner['remaining'],exit_code=owner['exit_code'],
        close={k:result[k] for k in ('simulation_stop_returned','simulation_stopped_event_observed','app_close_returned','source_cleanup')})


def domain_review(attempts):
    execution = read(CONFIG/'unified_execution.json')['pairs']
    mapping = {(p['robot_id'],p['task_id']):p for p in execution}
    inventory = []
    schedule = read(CONFIG/'reference_schedule.json')
    for old in read(CONFIG/'pair_inventory.json'):
        key = old['robot_id'],old['task_id']
        row = dict(robot_id=key[0],task_id=key[1],experiment_permitted=key in mapping,previous_status=old['status'],
                   cpu_basis=old['status'],static_model='NO_SELECTED_CONFIGURATION',native_trials=[],physical_feasibility='UNKNOWN')
        for mode,a in attempts.items():
            if list(key)==a['pair']:
                row['native_trials'].append(dict(mode=mode,stable=a['arrival'] is not None,
                    camera_finished=a['camera_finished'],first_failure=a['first_failure']['message'],last_physics=a['rows'][-1]['clock'][0]))
        if key in mapping:
            changed = key==(0,3)
            prefix = 'r%d_t%d'%key
            leg = read((OUT if changed else EVIDENCE)/(prefix+'.json'))
            trial = read(OUT/'station_trials.json')[-1] if changed else None
            torque = trial['torque'] if changed else old['static_torque_Nm']
            row.update(pair=mapping[key],station_changed=changed,ideal_A2_reached=leg['reached'],steps=leg['steps'],
                cpu_basis='compiled first route and ideal A2',static_model='gravity at selected endpoint; linear PD diagnostic',
                branch=trial['branch'] if changed else old['branch'],
                fk_error_m_rad=trial['fk'] if changed else old['endpoint_and_intermediate']['fk_error'],
                route=leg['route'],static_torque_Nm=torque,max_force_Nm=DRIVE['max_force'],
                static_PD_offset_rad=(np.array(torque)/DRIVE['kp']).tolist(),sampled_geometry_count=len(leg['checks']),
                sampled_geometry_pass=all(x['local']=='PASS' and not x['unresolved'] and x['peer_gap_m'] is not None for x in leg['checks']))
            if changed:
                s=SurfaceStudy(key[0])
                with np.load(OUT/(prefix+'.npz')) as data:bases=data['bases']
                indices=sorted({0,len(bases)-1,*range(0,len(bases),40)})
                failures,gaps=[],[]
                for i in indices:
                    b=bases[i]
                    check=s.geometry([*b[:3,3],math.atan2(b[1,0],b[0,0])],np.zeros(6),'PASSIVE')
                    if check['failures']:failures.append(dict(index=i,problems=check['failures']))
                    if check['peer_gap_m'] is not None:gaps.append(check['peer_gap_m'])
                record=dict(robot=key[0],task=key[1],samples=len(indices),failures=failures,min_peer_gap_m=min(gaps))
                index=next(i for i,x in enumerate(schedule['first_transport']) if (x['robot'],x['task'])==key)
                schedule['first_transport'][index]=record
        inventory.append(row)
    domain.save(CONFIG/'unified_reference_schedule.json',schedule)
    domain.save(CONFIG/'unified_pair_inventory.json',inventory)


if __name__=='__main__':
    attempts={}
    for mode in ('S1','S2','U1','U0','U2','U1R'):
        folder=(EVIDENCE if mode.startswith('S') else ROOT)/mode/'attempt_01'
        attempts[mode]=review_attempt(folder)
        domain.save(ROOT/(mode+'_independent_review.json'),attempts[mode])
    domain_review(attempts)

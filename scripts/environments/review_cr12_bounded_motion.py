"""Independent review of the local journal, including a prefix stopped before motion."""
import hashlib
import json
import threading
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from _cr12_acceleration_diagnostic_contract import ACCELERATION_GATES
from _cr12_authored_collision_refinement import restore_context
from _cr12_bounded_motion import LocalMotion, frozen_joint_arrays
from _cr12_carrier_reference_runtime import ReferenceRuntime
from _cr12_carrier_transfer_runtime import CarrierTransferRuntime
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_identifiable_translation_contract import pair_metrics, source_pose_metrics
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_multi_robot_runtime import pc, plain, scene
from _cr12_task_station_planar_contract import H
from _cr12_transport_envelope import DEFAULT_URDF, load_cr12_geometry
from audit_cr12_physical_candidate import gravity
from run_cr12_bounded_motion import MotionFixture, MotionRuntime, camera, phases
from supervise_cr12_bounded_motion import GROUP


def counter_test(f):
    """Exercise the same physics counter logic and the released-side transition without Kit."""
    motion=LocalMotion(f['initial'],f['local_speed'])
    limits=f['limits']
    results={}
    for fix in (False,True):
        errors=[]
        class CounterFixture:
            clock=ReferenceRuntime.clock
            physics_counts=ReferenceRuntime.physics_counts
            _physics=ReferenceRuntime._physics
            _check_dt=CarrierTransferRuntime._check_dt
            begin_hold_measurement=camera.CameraRuntime.begin_hold_measurement
            _physics_limits=lambda self:limits
            _idle_stamp=lambda self:self.clock()
            emit=lambda self,row:None
            fail=lambda self,exc,where:errors.append((self._post,where,str(exc)))
        r=CounterFixture()
        r._pre=r._post=r._event_sequence=0
        r._last_event=None
        r._pre_time=r._post_time=0.
        r.identity=dict(scene='/World/physicsScene')
        r._armed=True
        r._stopped=False
        r._lock=threading.RLock()
        r._initial_post=r._sealed_post=None
        r.initialization_boundary_reached=False
        r.scan_robot=1
        r.slots=[None,SimpleNamespace(sample={}),None]
        r.current_boundary_handoff=SimpleNamespace(ready=lambda stamp:True)
        for i in range(1,motion.total+2):
            r._physics('pre',H)
            r._physics('post',H)
            if errors:
                break
            r.slots[1].sample['clock']=(i,i*H)
            r.initialization_boundary_reached=True
            if fix:
                MotionRuntime.after_outer_update(r,i)
        results['fixed' if fix else 'previous']=dict(failures=errors, counts=r.physics_counts())
    assert results['previous']['failures'][0][:2]==(5,'physics_post')
    assert results['fixed']['failures']==[]
    assert results['fixed']['counts']['initialization_completed']==1
    assert results['fixed']['counts']['measurement_completed']==motion.total
    return results


def phase_stats(frames):
    """Attribute k+1 native feedback to command k, including the preceding source time."""
    out={}
    for before,after in zip(frames,frames[1:]):
        phase=after['phase']
        group=out.setdefault(phase,dict(first_step=after['step'],source_before=before['step'],
            intervals=0,wall_s=0.,sim_s=0.,joint_peak=0.,q_tracking_peak_rad=0.,
            dq_tracking_peak_rad_s=0.,channels={}))
        group['last_step']=after['step']
        group['intervals']+=1
        group['wall_s']+=after['wall']-before['wall']
        dt=after['clock'][1]-before['clock'][1]
        group['sim_s']+=dt
        dq=np.asarray(after['dq'])
        axis=int(np.argmax(abs(dq)))
        desired=np.asarray(after['dq_ref'])
        j=int(np.argmax(abs(desired)))
        if abs(desired[j])>group.get('reference_joint_peak',0.):
            group.update(reference_joint_peak=float(abs(desired[j])),reference_peak_axis=j+1,
                         actual_at_reference_peak=float(dq[j]),reference_peak_feedback_step=after['step'])
        if abs(dq[axis])>=group['joint_peak']:
            group.update(joint_peak=float(abs(dq[axis])),joint_peak_axis=axis+1,joint_peak_step=after['step'])
        for key,value in [('q_tracking_peak_rad',np.asarray(after['q'])-after['q_ref']),
                          ('dq_tracking_peak_rad_s',dq-after['dq_ref'])]:
            group[key]=max(group[key],float(np.max(abs(value))))
        for name in ('root','agv','carrier'):
            channel=group['channels'].setdefault(name,dict(v=0.,w=0.,a=0.,alpha=0.))
            twist=np.asarray(after[name+'_twist']); acceleration=(twist-before[name+'_twist'])/dt
            for k,v in [('v',twist[:3]),('w',twist[3:]),('a',acceleration[:3]),('alpha',acceleration[3:])]:
                channel[k]=max(channel[k],float(np.linalg.norm(v)))
        group['carrier_displacement_m']=float(np.linalg.norm(np.asarray(after['carrier_xyz'])-frames[group['source_before']-1]['carrier_xyz']))
    return out


def closeout_receipts(folder):
    load=lambda name:json.loads((folder/name).read_bytes())
    owner=load('owner.json')
    native=load('native.json')
    entry=list(map(json.loads,(folder/'entry_trace.jsonl').read_bytes().splitlines()))
    events=[x.get('phase') for x in entry]
    close=load('result.json')
    failure=native.get('first_failure') or {}
    result=dict(owner={k:owner[k] for k in ('pid','elapsed_s','remaining','exit_code','forced')},
        close=dict(timeline_stop_returned='timeline_stop_return' in events,stopped=close['simulation_stopped_event_observed'],
                   cleanup=close['source_cleanup'],app_close_call='app_close_call_begin' in events,
                   app_close_returned=close['app_close_returned']),
        first_failure={k:failure[k] for k in ('category','where','message','clock') if k in failure},
        construction_error=native.get('error'),paired=0,written=0,unpaired=[],commands_by_phase={})
    return result,close,native,failure


def review(folder, *, journal_lines=iter):
    load=lambda name:json.loads((folder/name).read_bytes())
    f=load('preflight.json')
    result={}
    journal=folder/'probe_trace.jsonl'
    if not journal.exists():
        return closeout_receipts(folder)[0]
    cfg=f['servo_config']
    speed=f['local_speed']
    motion=LocalMotion(f['initial'],speed,frozen_joint_arrays(f))
    fixture=MotionFixture(f['scenario']['horizon'],f['limits']['owned_tree_s'])
    is_carrier=f.get('local_experiment')=='S2_B_R5_B_CARRIER'
    force_point=f.get('local_experiment')=='S2_B_R6_F_FORCE_FULL_POSITIONING'
    force_short=f.get('local_experiment')=='S2_B_R6_E_NATIVE_FORCE_GRAVITY_DISABLED'
    force_gravity=force_short or force_point
    arm_gravity=force_short or f.get('local_experiment')=='S2_B_R6_D_ARM_LINK_GRAVITY'
    tuning=arm_gravity or f.get('local_experiment')=='S2_B_R6_C_GAIN_RESPONSE'
    pure=tuning or force_point or f.get('local_experiment')=='S2_B_R6_B_PURE_NATIVE_POSITION'
    is_point=force_point or f.get('local_experiment') in ('S2_B_R6_B_PURE_NATIVE_POSITION','S2_B_R5_B_R2_POINT_TO_POINT')
    active=f['initial'].get('robot_id',1)
    if is_point:
        from run_cr12_point_positioning import PointMotion,fixture as point_fixture
        from review_cr12_point_positioning import PointReview
        if force_point:
            from run_cr12_force_full_positioning import selected
            fixture=selected(f)
            actual=load('loaded_candidate.json')
            assert actual['factory']=='ForcePointRuntime' and actual['gravity_candidate']==f['gravity_candidate']
        elif pure:
            from run_cr12_pure_position import pure_fixture
            fixture=pure_fixture()
        else:
            fixture=point_fixture()
        motion=PointMotion(f['initial'],speed)
        point=PointReview(f)
        loaded=load('loaded_candidate.json')
        assert loaded['servo']==cfg==fixture.servo_settings and loaded['speed']==speed==fixture.speed
        assert loaded['asset_sha256']==f['asset_sha256'] and loaded['positioning_contract']==f['positioning_contract']
    if tuning:
        if force_gravity:
            from run_cr12_force_gravity_comparison import FrozenMotion as ResponseMotion, selected as verify
        elif arm_gravity:
            from run_cr12_arm_gravity_comparison import FrozenMotion as ResponseMotion, selected as verify
        else:
            from run_cr12_acceleration_tuning import ResponseMotion,verify
        fixture=verify(f)
        motion=ResponseMotion(f['initial'],speed)
        loaded=load('loaded_candidate.json')
        assert loaded['servo']==cfg and loaded['test']==f['test'] and loaded['speed']==speed
        assert loaded['asset_sha256']==f['asset_sha256']
        expected_factory='ForceGravityRuntime' if force_gravity else 'GravityRuntime'
        assert loaded['factory']==(expected_factory if arm_gravity else 'ResponseRuntime')
        if arm_gravity:
            assert loaded['gravity_candidate']==f['gravity_candidate']
    limits={}
    if pure:
        from _cr12_workpiece_pairs import KEY
        from run_cr12_pure_position import HISTORY
        source_geometry=json.loads((HISTORY/'fast_sources.json').read_bytes())
    if is_carrier:
        from run_cr12_work_carrier import CarrierMotion,fixture as carrier_fixture,compile_leg,WARM
        from _cr12_task_station_planar_contract import response_metrics,station_metrics
        fixture=carrier_fixture(f['scenario']['horizon'])
        motion=CarrierMotion(f['initial'])
    route_baseline=None
    route_failures=[]
    stops=[]
    events=Counter()
    geometry=Counter()
    writes=Counter()
    diagnostics=[]
    params={}
    software_parameters={}
    clipped_submissions=0
    clip_run=np.zeros((3,6),dtype=int)
    longest_clip=clip_run.copy()
    data={}
    samples_seen={}
    commits={}
    paired=set()
    guards=set()
    support=[]
    boundary_times=[]
    geom_steps={}
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    bodies=load_accepted_inputs(DEFAULT_URDF)['bodies']
    digest=hashlib.sha256()
    metrics={}
    frames=[]
    def peak(key,value):
        metrics[key]=max(metrics.get(key,0.),float(np.max(np.abs(value))))
    sink=None
    last_ref=None
    completed_steps=None
    from run_cr12_waypoint_observation import LONG_EXPERIMENT, SHARED_EXPERIMENT, J1_EXPERIMENT, BATCH_SHORT
    review_waypoint = bool(f['initial'].get('waypoint_observation'))
    effort_peaks = np.zeros((3,6))
    clip_counts = np.zeros((3,6), dtype=int)
    def reviewed_records():
        nonlocal sink, last_ref, completed_steps, clipped_submissions, context,route_baseline
        with journal.open('rb') as stream:
            for line in journal_lines(stream):
                digest.update(line)
                row=json.loads(line)
                ev=row['event'];events[ev]+=1
                r=row.get('robot_id')
                seq=row['journal_sequence']
                if pure and ev=='carrier_scene_configuration':
                    observed=row['configuration']['observed']
                    assert observed['solver']=='TGS' and abs(observed['gravity']-9.81)<1e-5 and observed['gpu']
                    assert observed['rate']==120 and observed['external_forces_every_iteration']
                    assert row['configuration']['evidence']['workpiece']==source_geometry['workpiece']
                    result['scene_settings']=observed
                if ev=='m2_native_context':
                    context=dict(robots=row['robots'],scenario=row['scenario'])
                    if pure:
                        for robot in context['robots']:
                            assert robot['geometry'][KEY]==source_geometry['workpiece']
                            current=[s['vertices_sha256'] for s in robot['geometry']['collision_refinement']['snapshots'] if s['body']=='link_6']
                            assert current==[s['vertices_sha256'] for s in source_geometry['snapshots']]
                    for c in context['robots']:
                        c.update(model=model,envelope_geometry=load_cr12_geometry(),configuration=SimpleNamespace(**c['configuration']),
                                 scenario=row['scenario'],static_obstacle_paths=(fixture.scenario.fixture_manifest()['workpiece']['prim_path']+'/Mesh',))
                        restore_context(c)
                    sink=NumericSourceSink(context,scenario=fixture.scenario,geometry_evidence='compact_pass_v1')
                if ev in ('mounted_native_getter','m2_source_boundary'):
                    sink._consume(row,dict(journal_sequence=seq,event=ev))
                if is_point and ev=='mounted_native_getter' and row['api']=='get_dof_limits':
                    limits[r]=row['packet']['values'][0]
                if is_point and ev=='point_reference_bound':
                    point.bind(row,motion,sink.sources[active],model,fixture.scenario,limits[active],samples_seen[active])
                if is_point and ev=='waypoint_observation':
                    point.observe(row,sink.sources[active],model,paired)
                if is_carrier and ev=='r5b_carrier_route':
                    plan=compile_leg(fixture.scenario,sink.sources)
                    assert plain(plan['metrics'])==row['metrics'] and plain(plan['point_to_point'])==row['route']
                    motion.bind(plan)
                    route_baseline=sink.sources[1]
                if is_carrier and ev=='r5b_carrier_stop':
                    stops.append(row)
                if ev=='r4_servo_parameters':
                    assert r not in params
                    idx=row['ids']
                    assert idx==[row['names'].index(name) for name in cfg['joint_names']]
                    for api,want in [('get_dof_max_velocities',[speed['native_joint_rad_s']]*6),('get_dof_max_forces',cfg['effort_limit']),
                                     ('get_dof_stiffnesses',cfg['kp'] if pure else [0]*6),('get_dof_dampings',cfg['kd'] if pure else [0]*6)]:
                        np.testing.assert_allclose(row['values'][api],want,rtol=1e-6,atol=0.)
                    params[r]=row['values']
                    if pure:
                        np.testing.assert_array_equal(params[r]['get_drive_types'],[1 if force_gravity else 2]*6)
                        if force_gravity:
                            assert cfg['drive_type']=='force' and params[r]['initial_external_effort_clear'] is True
                        np.testing.assert_array_equal(params[r]['get_dof_actuation_forces'],[0]*6)
                        init=f['initial']
                        pose=init if r==active else init['parked_peers'][r]
                        for getter,target in [('get_dof_position_targets','q_target'),('get_dof_velocity_targets','v_target')]:
                            np.testing.assert_allclose(params[r][getter],pose[target],atol=3e-7,rtol=0)
                        np.testing.assert_allclose(params[r]['get_dof_limits'],pc.JOINT_LIMITS,atol=1e-6,rtol=1e-4)
                        assert 'software_servo' not in row
                    elif is_carrier or is_point or f.get('local_experiment') in (SHARED_EXPERIMENT, LONG_EXPERIMENT, J1_EXPERIMENT, BATCH_SHORT):
                        selected=row['software_servo']
                        assert selected['identity']==cfg['identity'] and selected['actuator']=='IdealPDActuator'
                        assert selected['joint_names']==cfg['joint_names']
                        for gain,tensor in [('kp','stiffness_tensor'),('kd','damping_tensor')]:
                            assert selected[gain]==cfg[gain]
                            np.testing.assert_array_equal(selected[tensor],np.float32(cfg[gain]))
                        software_parameters[r]=selected
                elif ev=='m2_source_boundary':
                    boundary_times.append(row['source_record_started_at_s'])
                    for i,s in enumerate(sink.sources):
                        step=s['clock'][0]
                        assert source_pose_metrics(s)['passed']
                        peak('mount_position_m',pc.pose_error(s['root_pose'],s['carrier']['pose'])[0])
                        peak('mount_rotation_rad',pc.pose_error(s['root_pose'],s['carrier']['pose'])[1])
                        peak('team_actual_joint_speed_rad_s',s['dq'])
                        assert max(abs(s['dq']))<=speed['actual_joint_guard_rad_s']
                        if sink.previous[i] is not None:
                            pair=pair_metrics(sink.previous[i],s,root_linear_fd_revision=sink.root_linear_fd_revision,work=fixture.speed if is_carrier or is_point or tuning else None)
                            for err in pair['failures']:
                                if is_carrier and (err['gate'] not in ACCELERATION_GATES or (i==1 and last_ref['phase']=='B')):
                                    route_failures.append(dict(step=step,robot=i,**err))
                                else:
                                    assert err['gate'] in ACCELERATION_GATES and (i!=active or last_ref['phase']!='B')
                                diagnostics.append(dict(robot=i,step=step,**err))
                        for body in row['contacts'][i]['bodies'].values():
                            peak('forbidden_force_N',np.linalg.norm(body['force_matrix'],axis=-1))
                        if i==active:
                            # Recheck the actual nonzero posture against the original transport geometry
                            # even during the brief initialization prefix.
                            slot_phase='ARM_POSITIONING' if not motion.has_carrier or (last_ref and last_ref['phase']=='A') else 'TRANSPORT_JOINT_HOLD'
                            checked=scene.validate_slot_geometry(context['robots'][i],s,phase=slot_phase)
                            assert checked['status']=='PASS'
                            evidence=checked['evidence']
                            support.append(dict(step=step,phase=slot_phase,envelope_contained=evidence['original_envelope']['contained'],
                                                carrier_ground_clearance_m=evidence['carrier_geometry']['ground_clearance_m']))
                            frame=dict(step=step,clock=s['clock'],q=s['q'],dq=s['dq'],carrier_xyz=s['carrier']['pose'][:3,3],
                                       carrier_twist=s['carrier']['link_velocity_w'],q_source_error=s['q']-f['initial']['q'])
                            if pure:
                                frame.update(link=s['body_poses']['link_6'],base=s['body_poses']['agv'])
                            if is_carrier and route_baseline is not None:
                                row_index=step-route_baseline['clock'][0]
                                if 1<=row_index<=motion.plan['target_count']:
                                    resp=response_metrics(route_baseline,sink.previous[i],s,row=row_index,plan=motion.plan)
                                    route_failures.extend(dict(step=step,robot=i,**v) for v in resp['failures'])
                                frame.update(root_twist=s['root_link_velocity_w'],agv_twist=s['body_link_velocity_w'][0],
                                             measured_hold_error=np.asarray(s['q'])-f['initial']['joint_endpoint'])
                            if f['initial'].get('segments')==['A']:
                                k=step-1
                                if f.get('local_experiment') and k==motion.warm:
                                    frame.update(agv_world=s['body_poses']['agv'],root_world=s['root_pose'],
                                                 carrier_world=s['carrier']['pose'])
                                frame.update(wall=boundary_times[-1],consumed=k,phase=(
                                    'initial' if k==0 else 'warm' if k<=motion.warm else
                                    'motion' if k<=motion.b_end+motion.joint_steps else 'end_hold'),
                                    agv_twist=s['body_link_velocity_w'][0],root_twist=s['root_link_velocity_w'],
                                    q_ref=None if last_ref is None else last_ref['q'],
                                    dq_ref=None if last_ref is None else last_ref['v'])
                            frames.append(plain(frame))
                elif ev=='mounted_native_sample':
                    samples_seen[r]=seq
                elif ev=='r5_source_checks':
                    guards.add(row['actual_guard'])
                    assert row['actual_guard']==speed['actual_joint_guard_rad_s'] and row['contact_complete']
                    if row['failures'] and is_carrier:
                        route_failures.append(dict(source_ref=row['source_ref'],failures=row['failures']))
                    else:
                        assert not row['failures']
                elif pure and ev=='native_position_proposal':
                    step=row['step']
                    assert row['source_ref']['journal_sequence']==samples_seen[r]
                    assert row['owner'][1]==r and row['command_id']==step+1
                    ref=motion.at(step if tuning else step-point.start[0]+1)
                    qr,vr=(ref['q'],ref['v']) if r==active else (data.setdefault(('hold',r),sink.sources[r]['q'].copy()),np.zeros(6))
                    np.testing.assert_array_equal(row['q_ref'],np.float32(qr))
                    np.testing.assert_array_equal(row['dq_ref'],np.float32(vr))
                    data[r,step]=row
                elif pure and ev=='native_position_commit':
                    step=row['step']
                    proposal=data[r,step]
                    assert row['owner']==proposal['owner'] and row['command_id']==proposal['command_id']
                    assert geom_steps['predicted']==geom_steps['nominal']==step
                    assert [c['suffix'] for c in row['target_calls']]==['position_targets','velocity_targets']
                    for c,key in zip(row['target_calls'],('q_ref','dq_ref')):
                        np.testing.assert_array_equal(c['getter'],proposal[key])
                    commits[r,step]=row
                    writes[last_ref['phase']]+=1
                elif pure and ev=='native_position_feedback':
                    key=r,row['prior_step']
                    assert key not in paired and key[1]+1==sink.sources[r]['clock'][0]
                    assert row['source_ref']['journal_sequence']==samples_seen[r]
                    for field in ('owner','command_id','target_calls'):
                        assert row[field]==commits[key][field]
                    np.testing.assert_array_equal(row['external'],[0]*6)
                    if r==active:
                        assert frames[-1]['step']==key[1]+1
                        frames[-1]['native_pair_verified']=True
                    paired.add(key)
                elif ev=='r4_servo_proposal':
                    assert not pure
                    s=sink.sources[r]
                    step=row['step']
                    ref=motion.at(step)
                    assert row['source_ref']['journal_sequence']==samples_seen[r]
                    qr,vr=(ref['q'],ref['v']) if r==active else (data.setdefault(('hold',r),s['q'].copy()),np.zeros(6))
                    np.testing.assert_allclose(row['q_ref'],qr,rtol=1e-6,atol=1e-7)
                    np.testing.assert_allclose(row['dq_ref'],vr,rtol=1e-6,atol=1e-7)
                    g=np.asarray(row['gravity_native'])[row['offset']+np.asarray(row['ids'])]
                    np.testing.assert_array_equal(g,row['gravity'])
                    hold=gravity(model,s['q'],s['body_poses']['agv'],bodies)['hold']
                    assert np.linalg.norm(g-hold)<=max(.02,.02*np.linalg.norm(hold))
                    p=np.float32(cfg['kp'])*(np.float32(qr)-np.float32(s['q']))+np.float32(cfg['kd'])*(np.float32(vr)-np.float32(s['dq']))
                    raw=p+np.float32(g)
                    np.testing.assert_allclose(row['raw'],raw,rtol=2e-6,atol=3e-5)
                    np.testing.assert_allclose(row['effort'],np.clip(raw,-np.array(cfg['effort_limit']),cfg['effort_limit']),rtol=2e-6,atol=3e-5)
                    peak('gravity_model_error_Nm',g-hold)
                    peak('PD_Nm',p);peak('gravity_Nm',g);peak('total_request_Nm',raw);peak('effort_Nm',row['effort'])
                    metrics['clipped_axes']=metrics.get('clipped_axes',0)+int(np.sum(abs(raw)>cfg['effort_limit']))
                    if software_parameters:
                        clipped=abs(np.asarray(row['raw']))>cfg['effort_limit']
                        effort_peaks[r]=np.maximum(effort_peaks[r],abs(np.asarray(row['effort'])))
                        clip_counts[r]+=clipped
                        clipped_submissions+=int(np.any(clipped))
                        clip_run[r]=(clip_run[r]+1)*clipped
                        longest_clip[r]=np.maximum(longest_clip[r],clip_run[r])
                    data[r,step]=row
                elif ev=='r5_geometry':
                    kind=row['kind'];step=sink.sources[0]['clock'][0]
                    samples=sink.previous if kind=='measured' else sink.sources
                    qs=cs=None
                    if kind=='measured':
                        qs=[s['q'] for s in sink.sources]
                        cs=[s['carrier']['pose'] for s in sink.sources]
                    elif kind in ('nominal','predicted'):
                        ref=motion.at(step)
                        qs=([data[i,step]['q_ref'] for i in range(3)] if kind=='nominal' else
                            [s['q']+pc.DT*np.clip(s['dq'],-speed['native_joint_rad_s'],speed['native_joint_rad_s']) for s in samples])
                        cs=[None,ref['carrier'] if motion.sends_carrier(step) else None,None]
                    calc=scene.validate_team_candidates(context,samples,qs,cs,phases(row['phase'],active))
                    compact=scene.geometry_record(calc,phases(row['phase'],active),list(samples[0]['clock']))
                    assert plain(compact)==row['result']
                    geometry[kind]+=1
                    geom_steps[kind]=step
                elif ev=='r5_reference':
                    last_ref=motion.at(row['n'])
                    for key in last_ref:
                        if key=='phase':assert row[key]==last_ref[key]
                        else:np.testing.assert_allclose(row[key],last_ref[key],atol=1e-12,rtol=0)
                elif ev=='r5_window_complete':
                    assert completed_steps is None
                    completed_steps=row['steps']
                elif ev=='r4_servo_commit':
                    step=row['step'];p=data[r,step]
                    assert row['owner']==p['owner'] and geom_steps['predicted']==geom_steps['nominal']==step
                    for k in ('setter','getter'):
                        np.testing.assert_array_equal(np.asarray(row[k])[p['ids']],p['effort'])
                    commits[r,step]=row
                    writes[last_ref['phase']]+=1
                elif ev=='r4_servo_feedback':
                    k=(r,row['prior_step'])
                    assert k not in paired and k[1]+1==sink.sources[r]['clock'][0] and row['owner']==commits[k]['owner']
                    assert row['source_ref']['journal_sequence']==samples_seen[r]
                    np.testing.assert_array_equal(row['getter'],commits[k]['getter'])
                    peak('next_q_tracking_error_rad',sink.sources[r]['q']-data[k]['q_ref'])
                    paired.add(k)
                if review_waypoint:
                    yield row
    context = None
    observation = None
    if is_point:
        from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
        reuse=FrozenScenarioReuse.from_frozen(f,run_id=str(folder),role='INDEPENDENT_REVIEWER')
        with reuse.activate():
            for _ in reviewed_records():
                pass
        result.update(point_positioning=point.summary,camera_initialized_off=events['m2_camera_initialized_off'],
                      effort_peak_Nm_by_robot_axis=effort_peaks.tolist(),clip_counts_by_robot_axis=clip_counts.tolist())
    elif tuning:
        from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
        with FrozenScenarioReuse.from_frozen(f,run_id=str(folder),role='INDEPENDENT_REVIEWER').activate():
            for _ in reviewed_records():
                pass
        result['camera_initialized_off']=events['m2_camera_initialized_off']
    elif review_waypoint:
        from review_cr12_waypoint_observation import examine
        observation = examine(folder, records=reviewed_records())
        result.update(waypoint=observation, effort_peak_Nm_by_robot_axis=effort_peaks.tolist(),
                      clip_counts_by_robot_axis=clip_counts.tolist())
    elif is_carrier:
        from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
        reuse=FrozenScenarioReuse.from_frozen(f,run_id=str(folder),role='INDEPENDENT_REVIEWER')
        with reuse.activate():
            for _ in reviewed_records():
                pass
    else:
        for _ in reviewed_records():
            pass
    closed,close,native,failure=closeout_receipts(folder)
    result.update(closed)
    result.update(journal_bytes=journal.stat().st_size,journal_sha256=digest.hexdigest(),parameters=params,
                  source_boundaries=events['m2_source_boundary'],geometry=geometry,frames=frames,metrics=metrics,
                  model_accel_observations=diagnostics,commands_by_phase=writes,paired=len(paired),written=len(commits),
                  unpaired=sorted(commits.keys()-paired),failed_effort_writes=events['r4_servo_failed_write'],
                  carrier_attempts=events['r5_carrier_before'],carrier_returns=events['r5_carrier_return'],
                  business_transitions=close['business_transitions'],window_complete=bool(events['r5_window_complete']),
                  transport_geometry_at_rest=support,first_to_last_source_wall_s=boundary_times[-1]-boundary_times[0] if boundary_times else None,
                  software_guard_readbacks=sorted(guards))
    if is_carrier:
        count=0 if motion.plan is None else motion.plan['target_count']
        result.update(route_failures=route_failures,station_observations=stops,software_parameters=software_parameters,
                      peak_effort_Nm=effort_peaks.tolist(),clip_counts=clip_counts.tolist(),
                      motion_complete_verified=bool(not failure and not native.get('error') and not route_failures
                      and completed_steps==motion.total and result['source_boundaries']==motion.total+1
                      and len(commits)==len(paired)==3*motion.total and len(params)==len(software_parameters)==3
                      and len(stops)==2 and result['carrier_returns']==result['carrier_attempts']==count
                      and count>0 and not result['business_transitions']))
    if frames and 'phase' in frames[0]:
        if software_parameters:
            result.update(software_parameters=software_parameters,clipped_submissions=clipped_submissions,
                          longest_clip_run_by_robot_axis=longest_clip.tolist())
        result['measured_phases']=phase_stats(frames)
        expected=motion.total
        if is_point:
            expected=point.mon.last_step if point.mon is not None and point.mon.reached else None
        elif not tuning and f['initial'].get('waypoint_observation') and completed_steps is not None:
            from review_cr12_waypoint_observation import examine
            if observation is None:
                observation=examine(folder)
            result['waypoint']=observation
            if observation['stable_hold_steps'] is not None:
                expected=motion.b_end+motion.joint_steps+observation['stable_hold_steps']
        result['motion_complete_verified']=bool(result['window_complete'] and not failure and not native.get('error')
            and (not observation or observation.get('guard_contract')!='formal_joint_waypoint_v1'
                 or observation.get('stable_hold_steps') is not None)
            and completed_steps==expected and result['source_boundaries']==expected+1 and len(commits)==len(paired)==3*expected
            and not result['failed_effort_writes'] and len(params)==3 and not result['business_transitions']
            and not result['carrier_attempts'] and not result['carrier_returns'])
    if pure:
        assert events['r4_servo_proposal']==events['r4_servo_commit']==0
        result.pop('effort_peak_Nm_by_robot_axis',None)
        result.pop('clip_counts_by_robot_axis',None)
        result.update(drive_torque='UNKNOWN',drive_saturation='UNKNOWN',failed_target_writes=events['native_position_failed_write'])
    return plain(result)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--attempt',type=Path)
    folder=parser.parse_args().attempt
    if folder is not None:
        outcome=review(folder)
        camera.atomic_compact_json(folder/'motion_review.json',plain(outcome))
        print(json.dumps({k:v for k,v in outcome.items() if k in
                          ('source_boundaries','written','paired','unpaired','motion_complete_verified','first_failure')}))
        raise SystemExit(0)
    output={p.parent.name:review(p) for p in sorted(GROUP.glob('*/attempt_01'))}
    cfg=json.loads((GROUP/'launch02/frozen.json').read_bytes())
    output['postrepair_cpu_counter']=counter_test(cfg)
    output['postrepair_runtime_sha256']=hashlib.sha256(Path(__file__).with_name('run_cr12_bounded_motion.py').read_bytes()).hexdigest()
    camera.atomic_compact_json(GROUP/'review.json',plain(output))

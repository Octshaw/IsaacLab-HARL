"""N28 frozen inputs and one streaming independent short-record review."""
import hashlib,json,math,copy
from pathlib import Path
import numpy as np
import _cr12_high_configuration_probe as contract
import _cr12_isolated_drive_supervision as prior
ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_high_configuration_probe.py'
REQUIRED=set(prior.REQUIRED)|{ENTRY,'scripts/environments/_cr12_high_configuration_probe.py',
    'scripts/environments/_cr12_high_configuration_supervision.py','scripts/environments/supervise_cr12_high_configuration_probe.py'}
same_execution=prior.same_execution
outcome=prior.outcome

def validate_frozen(frozen,*,index=None):
    if contract.OUTPUT is not None and Path(contract.OUTPUT).parent.name=='20261123_cr12_phys_r3_drive_pair':
        assert 'drive_pair' in frozen, 'R3 run group requires explicit arm selection'
    if 'fresh_pair' in frozen or (contract.OUTPUT is not None and
            Path(contract.OUTPUT).parent.name == '20261123_cr12_phys_r3_r2_fresh_drive_pair'):
        from _cr12_high_configuration_fresh_pair import validate
        validate(frozen, contract.OUTPUT)
    elif 'drive_pair' in frozen:
        from _cr12_high_configuration_drive_pair import identity, GROUP
        spec=frozen['drive_pair']
        assert spec==identity(spec['arm'],spec['b0_anchor'])
        assert contract.OUTPUT is None or Path(contract.OUTPUT).resolve()==GROUP/spec['arm']
        if spec['arm']=='D1':
            anchor=GROUP/'B0/repro/anchor.json'
            assert json.loads(anchor.read_bytes())==spec['b0_anchor']
            assert anchor.relative_to(ROOT).as_posix() in frozen['cpu_evidence_sha256']
    assert frozen['candidate']==contract.CANDIDATE and frozen['case_id']==frozen['run_role']==contract.CASE
    assert frozen['attempt_index']==1 and index in (None,1) and frozen['limits']==contract.LIMITS
    assert frozen['cpu_checks_passed'] is True and frozen['protocol']==contract.protocol_manifest()
    assert frozen['scene_contract']==contract.scene_contract()
    s=contract.current_contract(contract.SELECTION).scenario
    assert s.identity()==frozen['scenario_identity']
    assert list(s.initial_station(1))==frozen['initial_station'] and list(s.station(1,29))==frozen['station']
    assert s.world_goal(29).tolist()==frozen['scanner_goal']
    for group in ('direct_input_sha256','installed_source_sha256','asset_sha256','cpu_evidence_sha256'):
        for name,digest in frozen[group].items():
            p=Path(name);p=p if p.is_absolute() else ROOT/p
            assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
    return True
def admit_case(index,frozen,state,*,shared):
    assert index==1 and not state,'N28 permits only one App including construction failure'
    validate_frozen(frozen,index=index)

def numerical_review(attempt):
    path=Path(attempt)/'independent_high_configuration_review.json'
    if path.exists():return json.loads(path.read_text(encoding='utf-8'))
    result=dict(verified=False,complete=False,errors=[],scope='N28_CURRENT_ATTEMPT_ONLY',saturation='UNKNOWN')
    derived=[];commits=0;carrier=0;pre=post=0;init=None;route=None;source=None;last=None;active=None
    ref=None;controller=None;decel_q=None;decel_v=None;last_command=None;takeover=None;switch=None;prediction=None
    try:
        import _cr12_pose_control as pc
        from _cr12_reselected_control import ActualStartReference,propose
        from _cr12_mounted_transfer_scene import DEFAULT_URDF
        from _cr12_mobile_native import interval_twist
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
        frozen=json.loads((Path(attempt)/'preflight.json').read_text(encoding='utf-8'))
        entry=json.loads((Path(attempt)/'result.json').read_text(encoding='utf-8'))
        validate_frozen(frozen,index=1)
        condition=entry['preplay_drive_evidence']['condition']
        assert condition['gravity_magnitude']==9.8100004196167 and condition['gravity_direction']==[0.,0.,-1.]
        assert condition['physics_scenes']==[contract.SCENE_PATH]
        assert all(value is False for value in condition['disable_gravity'].values())
        assert entry['preplay_drive_evidence']['scenario_input_only']==frozen['scenario_identity']
        assert entry['preplay_drive_evidence']['task29_goal']==frozen['scanner_goal']
        scenario=contract.current_contract(contract.SELECTION).scenario
        def array_sample(s):
            s=copy.deepcopy(s)
            for k in ['q','dq','root_pose','jacobian','com_local']:s[k]=np.asarray(s[k])
            s['body_poses']={k:np.asarray(v) for k,v in s['body_poses'].items()}
            return s
        with (Path(attempt)/'probe_trace.jsonl').open(encoding='utf-8') as stream:
            for line in stream:
                row=json.loads(line);event=row['event']
                assert not event.startswith(('authority_','collector_','reward_','camera_capture_','m2_claim'))
                if event=='physics_pre':pre+=1
                if event=='physics_post':
                    post+=1;assert row['clock']['post_count']==post and post<=5000
                if event=='n28_initialized':
                    assert init is None;init=row
                    assert row['identity']['articulation']['count']==1
                    assert len(row['parameters']['bodies'])==7
                    assert row['parameters']['joints']['get_dof_max_forces'][2]==30
                    result['actual_parameter_admission']=row['parameters']
                    result['actual_stage_identity']=entry['stage_identity']
                    result['actual_model_identity']=row['identity']
                if event=='mounted_native_sample' and row.get('n28_source'):
                    source=array_sample(row['sample']);source['journal_sequence']=row['journal_sequence']
                    assert source['clock'][0]==post
                if event=='n28_route_begin':
                    route=contract.planar.compile_trajectory(source,profile=scenario.profile,robot_id=1,task_id=29,
                        first_route=True,scenario=scenario,planning_policy=scenario.planning_policy)
                    assert np.array_equal(route['targets_xyzw'],row['plan']['targets_xyzw'])
                    assert row['expected_physics']==source['clock'][0]+route['metrics']['measurements']+2925+360+1
                    assert row['expected_physics']<=5000
                if event=='n28_carrier_commit':
                    assert row['target_index']==carrier and route is not None
                    assert np.array_equal(row['target'][0],np.asarray(route['targets_xyzw'][carrier],np.float32));carrier+=1
                if event=='n28_takeover':
                    takeover=row;transfer=row['transfer'];state=transfer['old_controller']
                    assert source['clock']==row['clock'];assert source['q'].tolist()==row['reference']['q_start']
                    assert row['clock'][0]==transfer['baseline_completed']+route['metrics']['measurements']
                    assert route['metrics']['no_submission']==120
                    controller=pc.CommandIntegrator(state['initial_q'],limits=state['limits'],dt=state['dt'],profile=pc.select_motion_profile(state['profile']))
                    controller._previous=np.asarray(state['previous'],np.float32);controller.generation=state['generation']
                    seed=next(x['endpoint_seed'] for x in scenario._document['control_execution']['requests'] if x['robot_id']==1 and x['task_id']==29)
                    ref=ActualStartReference(source,scenario.world_goal(29),model,controller.limits,seed)
                    assert ref.record()==row['reference']
                if event=='arm_positioning_n28_switch':
                    switch=row['evidence'];assert commits==2925 and switch['local_feedback']==2925
                    assert switch['last_committed']['q_cmd']==last_command['model_q']
                    assert switch['last_committed']['dq_cmd']==last_command['model_dq']
                    decel_q=np.asarray(last_command['model_q'],np.float32);decel_v=np.asarray(last_command['model_dq'],np.float32)
                    anchor=frozen.get('drive_pair',{}).get('b0_anchor')
                    if anchor:
                        decel_q=np.asarray(anchor['position'],np.float32);decel_v=np.asarray(anchor['velocity'],np.float32)
                if event=='n28_prediction':prediction=row
                if event=='arm_positioning_commit':
                    tx=row['evidence'];assert tx['clock']==source['clock'] and tx['committed']
                    assert prediction is not None and prediction['clock']==tx['clock']
                    assert tx['setter_returns']==['position','velocity'] and tx['generation_before']==commits and tx['generation_after']==commits+1
                    for kind in ['position','velocity']:assert tx['readbacks'][kind]['values']==tx[kind]
                    n=commits+1
                    if n<=2925:p,_,_=propose(controller,source,ref,n);q=p.q;v=p.dq
                    else:
                        k=n-2925;assert decel_q is not None and 1<=k<=360
                        integral=sum(.5*(1+math.cos(math.pi*j/120)) for j in range(1,min(k,120)+1))/120
                        q=(decel_q.astype(float)+decel_v.astype(float)*integral).astype(np.float32)
                        previous=decel_q if k==1 else controller.previous
                        v=((q.astype(float)-previous.astype(float))*120).astype(np.float32) if k<=120 else np.zeros(6,np.float32)
                        controller.check_actual(source['q'],source['dq']);controller._proposal_limits(q.astype(float),source['q'])
                        p=pc.CommandProposal(controller,controller.generation,q,v,q.astype(float)-source['q'])
                    assert np.array_equal(q,tx['model_q']) and np.array_equal(v,tx['model_dq'])
                    assert np.max(abs(v))<=.15
                    controller.commit(p,q,v);commits+=1;last_command=tx;active=dict(q=q.copy(),v=v.copy(),clock=tx['clock'])
                if event=='n28_boundary':
                    q=np.array(row['q']);dq=np.array(row['dq']);pack=row['target_readbacks']
                    qt=np.array(pack['position']['values'])[0];vt=np.array(pack['velocity']['values'])[0]
                    assert np.array_equal(q,source['q']) and row['clock']==source['clock']
                    assert row['source_ref']['journal_sequence']==source['journal_sequence']
                    assert not contract.source_contract.source_pose_metrics(source)['failures']
                    poses=model.forward(q,source['root_pose'])
                    for body,pose in poses.items():
                        pe,ae=pc.pose_error(pose,source['body_poses'][body]);assert pe<=.0005 and ae<=.001
                    limits=np.asarray(init['parameters']['joints']['get_dof_limits'])
                    assert np.all(q>=limits[:,0]-.001) and np.all(q<=limits[:,1]+.001) and np.max(abs(dq))<=.25
                    if active is not None:
                        assert active['clock'][0]+1==row['clock'][0]
                        assert np.array_equal(qt,active['q']) and np.array_equal(vt,active['v'])
                    fd=None;bodyfd=None
                    axis=np.array(row['link_2'])[:3,:3]@model.axes[2]
                    omega=np.asarray(row['body_velocities']);bodydq=float(axis@(omega[3,3:]-omega[2,3:]))
                    if last is not None:
                        dt=row['clock'][1]-last['clock'][1];assert row['clock'][0]==last['clock'][0]+1 and abs(dt-contract.H)<1e-12
                        fd=(q-np.array(last['q']))/dt
                        prev=pc.inverse_pose(last['link_2'])@np.array(last['link_3']);now=pc.inverse_pose(row['link_2'])@np.array(row['link_3'])
                        bodyfd=float(interval_twist(prev,now,dt)[4])
                    eq=qt-q;ev=vt-dq
                    assert np.isfinite(q).all() and np.isfinite(dq).all()
                    assert not row['checks']['failures']
                    for value in row['contact_max'].values():assert value is None or value<=.1
                    derived.append(dict(clock=row['clock'],phase=row['phase'],q=q.tolist(),dq=dq.tolist(),qt=qt.tolist(),vt=vt.tolist(),
                        eq=eq.tolist(),ev=ev.tolist(),fd=None if fd is None else fd.tolist(),bodydq3=bodydq,bodyfd3=bodyfd,
                        root_pose=row['root_pose'],source_sequence=source['journal_sequence'],boundary_sequence=row['journal_sequence'],
                        local_feedback=row['local_feedback'],proxy3=float(2000*eq[2]+166*ev[2])))
                    last=row
        assert pre==post and post<=5000
        runtime=entry['runtime']
        complete=runtime['prefix_feedback']==2925 and runtime['deceleration_feedback']==120 and runtime['hold_feedback']==240
        assert len(derived)<=post
        result.update(verified=True,complete=complete,physics=post,commits=commits,carrier_targets=carrier,derived=derived,
            takeover=takeover,switch=switch,first_failure=runtime.get('first_failure'),last_source=source,
            prefix_feedback=runtime['prefix_feedback'],deceleration_feedback=runtime['deceleration_feedback'],hold_feedback=runtime['hold_feedback'])
    except Exception as e:result['errors'].append(repr(e));result.update(derived=derived,physics=post,commits=commits,carrier_targets=carrier)
    def plain(x):return contract.plain(x)
    path.write_text(json.dumps(plain(result),indent=2,ensure_ascii=False),encoding='utf-8')
    return plain(result)

def completion_checks(entry,outer,attempt,*,shared):
    from _cr12_role_aware_closeout import summarize_closeout
    attempt=Path(attempt);review=numerical_review(attempt)
    frozen=json.loads((attempt/'preflight.json').read_text(encoding='utf-8'))
    roles=[json.loads(x) for x in (attempt/'process_roles.jsonl').read_text().splitlines()]
    checks=dict(numerical_review=review['verified'],sequence_complete=review['complete'],frozen_inputs=outer.get('frozen_inputs_unchanged') is True,
        no_source_failure=(entry.get('runtime') or {}).get('first_failure') is None and not entry.get('failures'),
        diagnostic_closed=(entry.get('tracking_diagnostic_closeout') or {}).get('closed') is True)
    facts=summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=all(checks.values()))
    return dict(checks=checks,protocol_records=review,native_capture_audit=dict(scope='NOT_REQUESTED'),role_aware_closeout=facts)

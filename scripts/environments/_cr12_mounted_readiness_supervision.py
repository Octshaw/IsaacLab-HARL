"""Independent readiness ledger and raw reconstruction over the original owned loop."""
import copy
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import _cr12_mounted_readiness_contract as contract
import _cr12_mounted_transfer_supervision as previous
import _cr12_mounted_transfer_scene as scene
import _cr12_mobile_native as native
import _cr12_pose_control as pc
import _cr12_role_aware_closeout as closeout
from _cr12_mounted_readiness_runtime import ReadinessWindow
from _cr12_transport_envelope import load_cr12_geometry,DEFAULT_URDF

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_mounted_readiness.py'
SELF='scripts/environments/supervise_cr12_mounted_readiness.py'
HELPER='scripts/environments/_cr12_mounted_readiness_supervision.py'
NEW_CPU_SOURCES=previous.NEW_CPU_SOURCES|{ENTRY,SELF,HELPER}|{
    'scripts/environments/_cr12_mounted_readiness_'+name+'.py' for name in ('contract','adapter','runtime')}
REQUIRED=previous.REQUIRED|NEW_CPU_SOURCES
COMMON=tuple(k for k in previous.COMMON if k!='minimal_carrier_reference')+('prior_transfer_reference',)
sha,read_json,read_rows,exact=previous.sha,previous.read_json,previous.read_rows,previous.exact
require=previous._require
PRIOR=ROOT/'logs/scan_assignment/20261016_cr12_carrier_transfer'

def read_prior(frozen):
    refs=frozen.get('prior_transfer_reference') or {}
    wanted={f'attempt_{i:02d}/{name}' for i in (1,2) for name in previous.REFERENCE_FILES.values()}
    require(set(refs)==wanted,'Exact immutable A and B historical references required')
    for name,digest in refs.items():require(sha(PRIOR/name)==digest,'Historical evidence changed: '+name)
    a=read_json(PRIOR/'attempt_01/supervisor_result.json')
    b=read_json(PRIOR/'attempt_02/supervisor_result.json')
    require(a['minimal_carrier_qualification'] is True and a['advance_allowed'] is True,'Historical A not qualified')
    for index,outer in ((1,a),(2,b)):
        require(outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids']==[],'Prior tree remains')
        old=read_json(PRIOR/f'attempt_{index:02d}/preflight.json')
        for name,digest in old['direct_input_sha256'].items():
            require(sha(PRIOR/f'repro/runtime_sources/attempt_{index:02d}'/name)==digest,'Historical source snapshot differs')
    return True

def validate_frozen(frozen,*,index=None):
    require('minimal_carrier_reference' not in frozen,'New ledger cannot borrow old A slot')
    return previous.validate_frozen(frozen,index=index,candidate_contract=contract,
        required_sources=REQUIRED,cpu_sources=NEW_CPU_SOURCES,reference_validator=read_prior,
        minimum_attempt=1,reason_kinds=('bounded_readiness','reviewed_engineering_fix'))

def same_execution(left,right):return all(exact(left.get(k),right.get(k)) for k in COMMON+('direct_input_sha256',))

def admit_case(index,frozen,state,*,shared):
    require(index==len(state)+1 and index<=4 and all(r['events'][-1]=='completed' for r in state.values())
        and shared.cumulative_tree_seconds(state)<3600,'Independent App budget or prior reservation unresolved')
    read_prior(frozen);reason=frozen['recovery_reason']
    if index==1:
        require(reason['kind']=='bounded_readiness','First App requires new bounded readiness purpose');return
    old=read_json(shared.attempt_path(index-1)/'preflight.json')
    outer=read_json(shared.attempt_path(index-1)/'supervisor_result.json')
    checked=shared.reconcile_attempt(index-1)
    require(outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids']==[]
        and checked['owned_remainder_status']=='OWNED_REMAINDER_ZERO' and checked['resource_closeout_pass'] is True
        and checked['milestone_stop_required'] is False and reason['kind']=='reviewed_engineering_fix',
        'Valid physical stop or unresolved tree cannot be retried')
    require(all(exact(old.get(k),frozen.get(k)) for k in COMMON),'Repair altered frozen physical conditions')
    before,after=old['direct_input_sha256'],frozen['direct_input_sha256']
    changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k));repair=reason.get('repair') or {}
    require(changed and repair.get('changed_paths')==changed and repair.get('reference_sha256')=={k:before.get(k) for k in changed}
        and repair.get('current_sha256')=={k:after.get(k) for k in changed} and repair.get('physical_contract_unchanged') is True,
        'Repair lacks exact reviewed source difference')
    previous.review(repair.get('evidence'))

def interval_contract(callbacks):return dict(contract.protocol_manifest(),callback_limit=callbacks,native_pair_clock=True)

def raw_checks(entry,attempt,*,shared):
    result=dict(complete=False,valid_failure_prefix=False,readiness_recomputed=False,errors=[])
    try:
        rows=read_rows(Path(attempt)/'probe_trace.jsonl');runtime=entry['runtime']
        def many(event):return [r for r in rows if r.get('event')==event]
        def one(event):
            values=many(event);require(len(values)==1,'Exactly one '+event+' required');return values[0]
        require([r['journal_sequence'] for r in rows]==list(range(1,len(rows)+1)),'Journal sequence incomplete')
        require(all(r['profile']==contract.CANDIDATE and r['case_id']==contract.CASE for r in rows if 'guard_schema' in r),'Wrong raw candidate')
        identity=one('mounted_adapter_identity')['identity'];backend=runtime['mounted_backend']
        require(exact(identity,backend['identity']) and identity['frontend']=='FrontendNumpy' and identity['backend_ordinal']==-1
            and identity['carrier_frontend_is_sim_frontend'] and identity['articulation']['frontend_is_sim_frontend']
            and identity['carrier_count']==identity['carrier_max_shapes']==1 and identity['articulation']['fixed_base'] is False
            and identity['articulation']['link_count']==7 and identity['articulation']['dof_count']==6
            and identity['articulation']['max_shapes']==10 and runtime['simulation_view_creations']==1,'Same-view original mounted identity differs')
        require(all(backend[k]==0 for k in ('simulation_views_created','physics_steps','root_pose_writes','root_velocity_writes',
            'joint_state_writes','parameter_writes')),'Unexpected state writes')
        _common_raw(entry,attempt,rows)
        packets={};samples=[];sample_rows=[]
        for row in rows:
            if row.get('event')=='mounted_native_getter':
                require(row['before_clock']==row['after_clock'],'Getter crossed physics')
                packets[row['scope']+'.'+row['api']]=row
            elif row.get('event')=='mounted_native_sample':
                clock=[row['clock']['post_count'],row['clock']['completed_time_s']]
                require(row['sample']['clock']==clock and all(packets['articulation.'+name]['after_clock']==clock for name in native.GETTERS),'Stale native projection')
                samples.append(previous._native_sample(row['sample'],packets,identity));sample_rows.append(row)
        geometry=entry['carrier_configuration']['evidence']['geometry']
        context=dict(geometry=geometry,info=dict(colliders=[dict(item,bbox_min=item['local_bbox_min'],bbox_max=item['local_bbox_max'])
            for item in geometry['colliders']]),envelope_geometry=load_cr12_geometry())
        decisions=many('mounted_readiness_sample');window=ReadinessWindow();n=len(decisions)
        require(1<=n<=4 and len(samples)>=n,'Readiness samples missing')
        writer=object.__new__(native.RootMotionWriter)
        writer.provider=SimpleNamespace(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF),layout='carrier_floating')
        writer.check_counts={k:0 for k in ('identity','root_body','fk','jacobian','instantaneous_twist')};writer.maxima={}
        controller=pc.CommandIntegrator(samples[0]['q'],limits=backend['parameter_admission']['joints']['get_dof_limits'])
        created=one('mounted_readiness_controller_created');initial_state=created['state']
        require(initial_state['initial_q']==samples[0]['q'].tolist() and initial_state['previous']==controller.previous.tolist()
            and initial_state['trust_radians']==controller.trust_radians.tolist() and initial_state['generation']==0,'Initial original controller differs')
        for sample,row,saved in zip(samples, sample_rows,decisions):
            evidence=saved['evidence'];writer._check_spatial(sample);controller.check_actual(sample['q'],sample['dq'])
            evaluated=scene.validate_current_geometry(context,sample)
            require(evaluated['status']=='PASS' and exact(evaluated,evidence['checks']['geometry']),'Fresh agv-frame geometry differs')
            mp,ma=pc.pose_error(sample['carrier']['pose'],sample['root_pose'])
            require(mp<=native.THRESHOLDS['position_tracking_m'] and ma<=native.THRESHOLDS['rotation_tracking_rad'],'Mount exceeds original budget')
            recomputed=window.add(sample['clock'],sample['root_link_velocity_w'])
            require(exact(recomputed,evidence['decision']) and exact(evidence['sample'],native._plain(sample))
                and evidence['controller']==initial_state and evidence['backend']['q_ref'] is None
                and evidence['backend']['controller_generation']==evidence['backend']['hold_submissions']==0
                and evidence['carrier_target_attempts']==evidence['q_ref_freezes']==evidence['controller_commits']==0
                and not any('.set_' in k for k in evidence['backend']['calls']),'Passive readiness evidence or decision differs')
            carrier_rows=[r for r in many('actual_read') if r['phase']=='readiness_pre_write' and r['actual']['clock']==saved['clock']]
            require(len(carrier_rows)==1 and exact(carrier_rows[0]['actual'],evidence['carrier_actual']),
                'Readiness B0 differs from independent native actual')
            require(evidence['physics']['initialization_completed']==sample['clock'][0]
                and evidence['physics']['measurement_completed']==0,'Readiness clock relabelled as motion')
        require(exact(runtime['readiness_samples'],[r['evidence'] for r in decisions]) and runtime['readiness_complete']==window.ready,'Readiness summary differs')
        result.update(readiness_recomputed=True,readiness_complete=window.ready,readiness_samples=n,
            speed_sequence=copy.deepcopy(window.rows),geometry_pass=True)
        refs=many('mounted_q_ref_frozen');targets=many('target_before');failure=runtime.get('first_failure') or {}
        actuals=many('actual_read')
        for row in actuals:
            a=row['actual'];previous.minimal.clock_valid(a['clock'])
            require(a['clock']==a['after_clock'] and a['clock']['phase']=='OUTSIDE_STEP' and a['clock']['pending']==0,'Illegal actual read')
        clocks={k:None for k in runtime['evidence_clocks']}
        passed=[r for r in decisions if r['evidence']['decision']['complete_pass']]
        clocks['last_valid_readiness_clock']=passed[-1]['clock'] if passed else None
        clocks['last_legitimate_actual_clock']=sample_rows[-1]['clock']
        if refs:clocks['q_ref_frozen_clock']=next(r['clock'] for r in sample_rows if r['sample']['clock']==refs[0]['evidence']['clock'])
        attempted=many('target_return')+many('target_exception')
        if attempted:clocks['target_submitted_clock']=attempted[0]['before_clock']
        guards=many('mounted_original_guards')
        # Acceptance requires the later propagation/hold guard too.
        accepted=runtime.get('mounted_observations') or []
        if accepted:clocks['last_accepted_motion_clock']=next(r['clock'] for r in guards if r['callback']==accepted[-1]['callback'])
        seal=one('probe_sealed');drains=[r for r in many('physics_post') if r['journal_sequence']>seal['journal_sequence']]
        if drains:clocks['drain_end_clock']=drains[-1]['clock']
        require(exact(clocks,runtime['evidence_clocks']),'Six distinct evidence clocks do not match raw events')
        result['evidence_clocks']=clocks
        if not window.ready:
            require(window.rows[-1]['exhausted'] and failure.get('category')==contract.NOT_READY
                and not refs and not targets and not attempted and runtime['target_attempts']==0
                and runtime['protocol_callbacks']==runtime['measured_intervals']==0,'Unready must stop at global fourth interval without target')
            previous._parameter_and_contact_checks(rows,samples,identity,backend,geometry,
                readiness_profile=True,ready_index=None,expected_holds=0)
        else:
            require(len(refs)==1 and refs[0]['evidence']['actual_q']==samples[n-1]['q'].tolist()
                and refs[0]['evidence']['controller_before']==refs[0]['evidence']['controller_after']==initial_state,'Current q_ref or controller continuity differs')
            # A complete short protocol must also pass unchanged original numeric replay.
            require(runtime['probe_evidence_complete'] is True and len(samples)==n+3 and len(targets)==1
                and len(many('target_return'))==1 and len(guards)==3,'Conditional motion not complete')
            initial=decisions[-1]['evidence']['carrier_actual'];target=contract.target_pose(initial['pose_xyzw'])
            source=one('source_input')['packet']
            require(source['target']==[target] and source['indices']==[0],'Target not relative to current actual B0')
            previous._array(dict(values=source['target'],descriptor=source['metadata']['target']),(1,7))
            previous._array(dict(values=source['indices'],descriptor=source['metadata']['indices']),(1,),'uint32')
            returned=one('target_return');immediate=[r for r in actuals if r['phase']=='target_immediate']
            require(exact(targets[0]['source_input'],source) and exact(targets[0]['submitted_input'],source)
                and exact(targets[0]['pre_actual'],initial),'Actual setter input differs from source/current B0')
            require(returned['returned'] is not False and returned['before_clock']==returned['after_clock']==initial['clock']
                and len(immediate)==1 and previous.minimal.match_pose(immediate[0]['actual']['pose_xyzw'],initial['pose_xyzw']),
                'Setter/actual/clock evidence differs')
            motion=[r['actual'] for r in actuals if r['phase']=='callback_pre_write']
            require(len(motion)==3 and runtime['responses']==1 and runtime['holds']==2,'Response/hold count differs')
            for a,b in zip([initial]+motion,motion):
                require(b['clock']['post_count']==a['clock']['post_count']+1 and abs(b['clock']['completed_time_s']-a['clock']['completed_time_s']-contract.H)<1e-12
                    and previous.minimal.match_pose(b['pose_xyzw'],target),'New interval or target actual differs')
            previous._original_numeric(samples,guards,target,runtime['mounted_writer'],readiness_count=n)
            previous._parameter_and_contact_checks(rows,samples,identity,backend,geometry,readiness_profile=True,ready_index=n-1)
            for sample in samples[n:]:require(scene.validate_current_geometry(context,sample)['status']=='PASS','Motion geometry fails')
            georows=many('mounted_geometry')
            require(len(georows)==len(samples) and all(exact(scene.validate_current_geometry(context,s),r['evidence'])
                for s,r in zip(samples,georows)),'Geometry durable projection differs')
            require(motion[0]['pose_xyzw'][0]-initial['pose_xyzw'][0]>1e-6
                and samples[n]['root_pose'][0,3]-samples[n-1]['root_pose'][0,3]>1e-6,'Raw mounted displacement not observed')
            for sample in samples[n+1:]:
                p,a=pc.pose_error(sample['root_pose'],samples[n]['root_pose'])
                require(p<=1e-6 and a<=1e-6 and np.linalg.norm(sample['root_link_velocity_w'][:3])<=1e-4
                    and np.linalg.norm(sample['root_link_velocity_w'][3:])<=1e-4,'Mounted no-target hold fails')
            require(len(many('mounted_hold'))==2 and len(many('mounted_raw_propagation'))==1,'Missing hold/propagation raw records')
        serial=shared.sequential_record_checks(entry,attempt,require_complete=window.ready,
            interval_contract=interval_contract(n+3 if window.ready else 4))
        require(serial['complete'],'Serial prefix/complete contract differs: '+str(serial.get('errors')))
        result.update(complete=window.ready,valid_failure_prefix=not window.ready,
            sequential=serial,strong_propagation='NOT_ESTABLISHED')
    except (OSError,KeyError,TypeError,ValueError,IndexError,AssertionError,RuntimeError) as exc:
        result['errors'].append(repr(exc))
    return result

def _common_raw(entry,attempt,rows,*,limits=None,disk_seal=None):
    """Original native provenance, physics and durable seal gates for any prefix."""
    runtime=entry['runtime']
    def many(name):return [r for r in rows if r.get('event')==name]
    def one(name):
        values=many(name);require(len(values)==1,'Exactly one '+name+' required');return values[0]
    actuals=many('actual_read');require(actuals,'Native carrier actual absent')
    initial=actuals[0]['actual'];stage=initial['identity']
    create,tensor,view=(one(n) for n in ('simulation_view_create_attempt','source_tensor_start_return','initialization_view_identity'))
    v=view['evidence']
    require(create['source_frontend']==create['selected_frontend']=='numpy' and tensor['before_clock']==tensor['after_clock']
        and tensor['source_calls']==dict(create=1,tensor_start=1,target=0) and v['backend_ordinal']==-1
        and v['count']==v['max_shapes']==1 and v['valid'] is True and v['frontend']=='FrontendNumpy'
        and v['prim_paths']==[contract.BODY_PATH] and exact(v['stage_identity'],stage)
        and exact(v,runtime['initialization_view_identity']),'Fresh carrier source/view differs')
    identity=one('mounted_adapter_identity')['identity']
    require(identity['simulation_view_id']==v['simulation_view_id'] and identity['carrier_view_id']==v['rigid_view_id'],'Multiple native views')
    for row in actuals:
        a=row['actual'];stamp=a['clock'];previous.minimal.clock_valid(stamp)
        require(stamp['phase']=='OUTSIDE_STEP' and stamp['pending']==0 and stamp==a['after_clock']
            and exact(a['identity'],stage) and a['source']=='native_rigid_body_view' and a['body_path']==contract.BODY_PATH
            and a['frame']=='world' and a['meters_per_stage_unit']==1.,'Native actual provenance differs')
        for field,meta,width in (('pose_xyzw','pose',7),('raw_twist','twist',6)):
            previous.minimal.packet(dict(values=[a[field]],descriptor=a['metadata'][meta]),width)
    for name,expected in dict(get_masses=[1.],get_coms=[0.,0.,0.,0.,0.,0.,1.],get_inertias=[.01,0.,0.,0.,.01,0.,0.,0.,.01]).items():
        found=[r for r in many('native_parameter') if r['getter']==name];require(len(found)==1,'Carrier native parameter missing')
        row=found[0];values=previous.minimal.packet(row['packet'],len(expected))
        require(np.allclose(values,expected,atol=1e-6,rtol=0) and row['before_clock']==row['after_clock']==initial['clock']
            and exact(row['identity'],stage) and exact(row['packet'],runtime['native_parameter_packets'][name]),'Carrier parameter differs')
    pre=post=0
    for row in rows:
        if row.get('event') not in ('physics_pre','physics_post'):continue
        if row['event']=='physics_pre':require(pre==post,'Unpaired pre');pre+=1
        else:require(pre==post+1,'Unpaired post');post+=1
        stamp=row['clock']
        require(stamp['pre_count']==pre and stamp['post_count']==post and stamp['pending']==pre-post
            and abs(row['callback_dt_s']-contract.H)<=1e-12
            and abs(stamp['started_time_s']-pre*contract.H)<=1e-12
            and abs(stamp['completed_time_s']-post*contract.H)<=1e-12,'Physics event counts/time differ')
    p=runtime['physics'];seal=one('probe_sealed');sealed=entry['sealed_probe']
    # A versioned compact reader may supply its already verified and hydrated
    # seal. Legacy callers still compare the original on-disk object exactly.
    disk=read_json(Path(attempt)/'probe_result.json') if disk_seal is None else disk_seal
    disk=disk.get('probe',disk)
    require(exact(seal['probe'],sealed) and exact(disk,sealed),'Durable seal differs')
    boundary=many('initialization_boundary');origin=boundary[0]['clock']['post_count'] if boundary else None
    end=sealed['physics']['completed'];initialization=end if origin is None else origin
    expected=dict(started=pre,completed=post,pending=pre-post,initialization_completed=initialization,
        measurement_completed=0 if origin is None else end-origin,drain_completed=post-end,total_completed=post)
    cap=limits or dict(total_physics=11,init_physics=4,measurement_intervals=3,drain_physics=4)
    require(p==expected and pre==post and pre<=cap['total_physics'] and initialization<=cap['init_physics']
        and p['measurement_completed']<=cap['measurement_intervals']
        and 0<=p['drain_completed']<=cap['drain_physics'],'Physics total/partition differs')
    require(exact(runtime['last_observed'],actuals[-1]['actual']),'Last actual summary differs')
    if runtime.get('probe_evidence_complete'):
        require(exact(runtime['last_accepted'],actuals[-1]['actual']),'Last accepted summary differs')
    _endpoint_state_checks(entry,rows)


def _endpoint_state_checks(entry,rows):
    """Bind the current endpoint to its exact raw sequence and scene snapshot."""
    runtime=entry['runtime']
    for event,field,phase in (('initialization_endpoint_state','endpoint_state_evidence','initialization_endpoint'),
        ('execution_endpoint_state','execution_endpoint_state_evidence','execution_endpoint')):
        found=[row for row in rows if row.get('event')==event]
        if found:
            if runtime.get('profile') in ('cr12_task_station_arm_positioning_v1','cr12_task_station_hold_camera_v1',
                    'cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1') and event=='execution_endpoint_state':
                from _cr12_compact_evidence import resolve_static_reference
                selected=resolve_static_reference(runtime,rows,event,runtime['static_event_refs'][event])
            else:
                require(len(found)==1,'Exactly one '+event+' required')
                selected=found[0]
            require(exact(selected['evidence'],runtime[field])
                and exact(selected['evidence'],entry['fabric_intervention']['snapshots'][phase]),'Endpoint native state differs')

def completion_checks(entry,outer,attempt,*,shared):
    frozen=read_json(Path(attempt)/'preflight.json');runtime=entry.get('runtime') or {};p=runtime.get('physics') or {}
    raw=raw_checks(entry,attempt,shared=shared)
    failure_prefix=failure_prefix_checks(entry,attempt,shared=shared)
    raw['hard_failure_prefix']=failure_prefix
    raw['valid_failure_prefix']=raw['valid_failure_prefix'] or failure_prefix['complete']
    scene_result=previous.scene_checks(entry,attempt,require_execution_endpoint=raw['complete'],
        require_initialization_endpoint=runtime.get('initialization_boundary_reached') is True)
    audit=shared.execution_native_audit(entry,outer,frozen)
    bounds=all(type(entry.get(k)) in (int,float) and math.isfinite(entry[k]) and 0<=entry[k]<=limit for k,limit in
        (('stage_outer_updates',120),('playing_outer_updates',60),('stage_elapsed_s',120),('playing_elapsed_s',30)))
    counts=all(type(p.get(k)) is int and 0<=p[k]<=limit for k,limit in
        (('started',11),('completed',11),('initialization_completed',4),('measurement_completed',3),('drain_completed',4)))
    counts=counts and p.get('started')==p.get('completed')==p.get('total_completed') and p.get('pending')==0
    checks=dict(candidate_identity=entry.get('candidate')==contract.CANDIDATE and entry.get('case_id')==contract.CASE
        and exact(entry.get('profile'),contract.profile_manifest()) and exact(entry.get('protocol'),contract.protocol_manifest()),
        historical_reference=read_prior(frozen),fresh_scene=scene_result['complete'],readiness=raw.get('readiness_complete') is True,
        raw_conditional_motion=raw['complete'],native_clean=audit['clean'],bounded_physics=counts and bounds,
        unchanged_scope=entry.get('lab_reset_calls')==entry.get('explicit_simulate_fetch_render_calls')==entry.get('business_transitions')==0
            and entry.get('strong_propagation')=='NOT_ESTABLISHED',
        stop_and_recording=entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True
            and runtime.get('secondary_errors')==[] and outer.get('supervisor_errors')==[],
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result',{}).get('status')=='PASS')
    roles=read_rows(Path(attempt)/'process_roles.jsonl') if (Path(attempt)/'process_roles.jsonl').exists() else []
    facts=closeout.summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=all(checks.values()))
    raw.update(scene=scene_result,bounded_physics=counts and bounds)
    return dict(checks=checks,protocol_records=raw,native_capture_audit=audit,role_aware_closeout=facts)

def failure_prefix_checks(entry,attempt,*,shared):
    """Reproduce hard numeric/geometry/contact failures without granting motion PASS."""
    result=dict(complete=False,errors=[])
    try:
        runtime=entry.get('runtime') or {};failure=runtime.get('first_failure') or {};category=failure.get('category')
        if category not in ('MOBILE_NATIVE','PHYSICS_GUARD','COMMAND_REJECTED','SETUP_JACOBIAN_SEMANTICS',
                'MOUNTED_GEOMETRY_FAILURE','MOUNTED_BACKEND_NOT_ESTABLISHED',
                'MOUNTED_HOLD_NOT_OBSERVED','MOUNTED_RAW_PROPAGATION_NOT_OBSERVED','TARGET_POSE_RESPONSE_MISMATCH','TARGET_API_REJECTED'):
            return dict(complete=False,reason='NOT_A_HARD_PHYSICAL_PREFIX',errors=[])
        rows=read_rows(Path(attempt)/'probe_trace.jsonl')
        _common_raw(entry,attempt,rows)
        proof=next(r for r in rows if r.get('event')=='mounted_guard_failure')
        require(proof['category']==category and proof['message']==failure['message'],'Hard failure does not bind first error')
        serial=shared.sequential_record_checks(entry,attempt,require_complete=False,interval_contract=interval_contract(7))
        require(serial['complete'],'Hard failure lacks legal durable serial prefix')
        configured=previous.scene_checks(entry,attempt,require_execution_endpoint=False,
            require_initialization_endpoint=runtime.get('initialization_boundary_reached') is True)
        require(configured['complete'],'Hard failure lacks actual configured scene')
        identity=next(r['identity'] for r in rows if r.get('event')=='mounted_adapter_identity')
        packets={};samples=[]
        for row in rows:
            if row.get('event')=='mounted_native_getter':
                require(row['before_clock']==row['after_clock'],'Native failure packet crossed clock')
                packets[row['scope']+'.'+row['api']]=row
            elif row.get('event') in ('mounted_initial_native_state','mounted_native_sample'):
                sample=previous._native_sample(row['sample'],packets,identity)
                if not samples or samples[-1]['clock']!=sample['clock']:samples.append(sample)
        require(samples,'Hard guard has no independent complete native sample')
        sample=samples[-1];actual_failure=False;reproduced=None
        geometry=entry['carrier_configuration']['evidence']['geometry']
        context=dict(geometry=geometry,info=dict(colliders=[dict(item,bbox_min=item['local_bbox_min'],bbox_max=item['local_bbox_max'])
            for item in geometry['colliders']]),envelope_geometry=load_cr12_geometry())
        if category=='MOUNTED_GEOMETRY_FAILURE':
            actual_failure=scene.validate_current_geometry(context,sample)['status']!='PASS'
        elif category=='MOUNTED_BACKEND_NOT_ESTABLISHED':
            for row in rows:
                if row.get('event')!='mounted_contact_sample':continue
                e=row['evidence'];force=np.asarray(e['force_matrix'],dtype=float)
                clock=row['clock'];packet=next(r for r in rows if r.get('event')=='mounted_native_getter'
                    and r['scope']=='contact:'+row['body'] and r['api']=='get_contact_force_matrix' and r['before_clock']==clock)
                require(np.array_equal(previous._array(packet['packet'],force.shape),force),'Contact failure lacks native matrix')
                actual_failure |= bool(np.isfinite(force).all() and np.linalg.norm(force,axis=-1).max()>.1)
        elif category in ('MOBILE_NATIVE','PHYSICS_GUARD','COMMAND_REJECTED','SETUP_JACOBIAN_SEMANTICS'):
            writer=object.__new__(native.RootMotionWriter)
            writer.provider=SimpleNamespace(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF),layout='carrier_floating')
            writer.check_counts={k:0 for k in ('identity','root_body','fk','jacobian','instantaneous_twist',
                'base_native_speed','base_actual_increment','base_native_acceleration')};writer.maxima={};writer.measurement_dt=contract.H;writer.dt=pc.DT
            controller=pc.CommandIntegrator(samples[0]['q'],limits=runtime['mounted_backend']['parameter_admission']['joints']['get_dof_limits'])
            try:
                for current in samples:writer._check_spatial(current);controller.check_actual(current['q'],current['dq'])
                mp,ma=pc.pose_error(sample['carrier']['pose'],sample['root_pose'])
                writer._metric('readiness_mount_position_m',mp,native.THRESHOLDS['position_tracking_m'])
                writer._metric('readiness_mount_rotation_rad',ma,native.THRESHOLDS['rotation_tracking_rad'])
                if runtime['target_attempts'] and len(samples)>1:
                    writer.last=samples[-2];writer._check_base_motion_limits(sample,{})
                    average=native.interval_twist(writer.last['root_pose'],sample['root_pose'],contract.H)
                    for key,value in (('fd_linear_mps',np.linalg.norm(sample['root_link_velocity_w'][:3]-average[:3])),
                        ('fd_angular_rps',np.linalg.norm(sample['root_link_velocity_w'][3:]-average[3:]))):writer._metric(key,value,native.THRESHOLDS[key])
                    target=runtime['mounted_initialization']['target_xyzw'];pose=pc.pose_from_wxyz(target[:3],[target[6],*target[3:6]])
                    p,a=pc.pose_error(sample['root_pose'],pose)
                    writer._metric('position_tracking_m',p,native.THRESHOLDS['position_tracking_m'])
                    writer._metric('rotation_tracking_rad',a,native.THRESHOLDS['rotation_tracking_rad'])
                if category=='COMMAND_REJECTED':
                    q_ref=runtime['mounted_backend']['q_ref']
                    controller.propose(sample['q'],sample['dq'],sample['q'] if q_ref is None else q_ref)
            except pc.PoseCheckError as exc:
                reproduced=dict(category=exc.category,message=str(exc),details=native._plain(exc.details))
                actual_failure=exc.category==category and str(exc)==failure['message'] and exact(reproduced['details'],proof['details'])
        else:
            require(runtime['target_attempts']==1 and runtime['readiness_complete'],'Target failure lacks ready/submitted prefix')
            if category=='MOUNTED_HOLD_NOT_OBSERVED':
                row=next(r for r in reversed(rows) if r.get('event')=='mounted_hold');e=row['evidence']
                actual_failure=e['position_drift_m']>1e-6 or e['rotation_drift_rad']>1e-6 or e['linear_speed_mps']>1e-4 or e['angular_speed_rps']>1e-4
            elif category=='MOUNTED_RAW_PROPAGATION_NOT_OBSERVED':
                e=next(r['evidence'] for r in rows if r.get('event')=='mounted_raw_propagation')
                actual_failure=e['carrier_delta_world_m'][0]<=1e-6 or e['agv_delta_world_m'][0]<=1e-6
            elif category=='TARGET_POSE_RESPONSE_MISMATCH':
                current=runtime['last_observed']['pose_xyzw'];target=runtime['mounted_initialization']['target_xyzw']
                actual_failure=not previous.minimal.match_pose(current,target)
            elif category=='TARGET_API_REJECTED':
                actual_failure=any(r.get('event')=='target_exception' or
                    (r.get('event')=='target_return' and r.get('returned') is False) for r in rows)
        require(actual_failure,'Hard failure was not independently reproduced from its native prefix')
        require(runtime['target_gate_closed'] is True,'Hard failure did not close target latch')
        if not runtime.get('readiness_complete'):
            require(runtime['target_attempts']==0 and runtime['mounted_backend']['q_ref'] is None
                and runtime['mounted_backend']['hold_submissions']==0,'Pre-ready hard failure performed business write')
        result.update(complete=True,category=category,reproduced=reproduced,serial=serial)
    except (OSError,KeyError,TypeError,ValueError,IndexError,AssertionError,RuntimeError,StopIteration) as exc:
        result['errors'].append(repr(exc))
    return result

def outcome(entry,outer):
    value=previous.outcome(entry,outer);runtime=entry.get('runtime') or {};raw=outer.get('transfer_validation') or {}
    value.update(readiness_established=raw.get('readiness_complete') is True,
        initialization_failure=raw.get('valid_failure_prefix') is True and runtime.get('target_attempts')==0,
        physical_target_failure=raw.get('valid_failure_prefix') is True and runtime.get('target_attempts',0)>0,
        target_stage='NOT_RUN' if runtime.get('target_attempts',0)==0 else 'OBSERVED' if raw['complete'] else 'INCONCLUSIVE')
    return value

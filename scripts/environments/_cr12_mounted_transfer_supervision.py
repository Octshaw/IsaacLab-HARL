"""Conditional mounted admission and raw-only checks over the shared owned loop."""
from __future__ import annotations
import json
import math
import copy
import hashlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import _cr12_carrier_transfer_supervision as minimal
import _cr12_carrier_transfer_contract as a_contract
import _cr12_mounted_transfer_contract as contract
import _cr12_mounted_transfer_scene as scene
import _cr12_role_aware_closeout as closeout
from _cr12_policy_startup_recovery import recovery_manifest

ROOT=Path(__file__).resolve().parents[2]
ENTRY='scripts/environments/run_cr12_mounted_transfer.py'
SELF='scripts/environments/supervise_cr12_mounted_transfer.py'
HELPER='scripts/environments/_cr12_mounted_transfer_supervision.py'
REQUIRED=set(minimal.REQUIRED)|{ENTRY,SELF,HELPER}|{'scripts/environments/'+name+'.py' for name in (
    '_cr12_mounted_transfer_contract','_cr12_mounted_transfer_runtime','_cr12_mounted_transfer_scene',
    '_cr12_mounted_numpy_adapter',
    '_cr12_mobile_native','_cr12_pose_control','_cr12_asset_math','_cr12_kinematic_carrier',
    '_cr12_runtime_support','_cr12_carrier_motion_profile',
    '_cr12_transport_envelope','_cr12_transport_envelope_runtime','_cr12_transport_envelope_interval',
    '_cr12_transport_envelope_contract')}
REQUIRED.update(path.relative_to(ROOT).as_posix() for path in (scene.CONFIG,scene.PRIOR/'result.json',scene.PRIOR/'preflight.json'))
NEW_CPU_SOURCES={ENTRY,SELF,HELPER,'scripts/environments/run_cr12_carrier_transfer.py',
    'scripts/environments/_cr12_mounted_numpy_adapter.py',
    'scripts/environments/supervise_cr12_carrier_poisson_reference.py'}|{
    'scripts/environments/_cr12_mounted_transfer_'+name+'.py' for name in ('contract','runtime','scene')}
COMMON=('candidate','case_id','run_role','profile','protocol','observation_contract','motion_contract',
    'scene_contract','geometry_contract','backend_contract','limits','startup_recovery',
    'execution_conditions','closeout_policy','helper_images','installed_source_sha256','asset_sha256',
    'minimal_carrier_reference')
exact,sha,read_json,read_rows=minimal.exact,minimal.sha,minimal.read_json,minimal.read_rows
REFERENCE_FILES=dict(preflight_sha256='preflight.json',result_sha256='result.json',
    supervisor_result_sha256='supervisor_result.json',probe_trace_sha256='probe_trace.jsonl')


def repository_path(name):
    path=Path(name)
    if path.is_absolute():raise ValueError('Direct repository evidence must be relative')
    path=(ROOT/path).resolve(strict=True)
    if not path.is_relative_to(ROOT) or 'AgentRead' in path.parts:raise ValueError('Evidence escapes direct scope')
    return path


def review(items):
    if type(items) is not list or not items:raise ValueError('Reviewed source/CPU evidence required')
    for item in items:
        if not item.get('review') or sha(repository_path(item['path']))!=item['sha256']:
            raise ValueError('Review evidence missing or changed')


def read_minimal_reference(frozen):
    reference=frozen.get('minimal_carrier_reference') or {}
    if (set(reference)!={'attempt_index',*REFERENCE_FILES} or type(reference.get('attempt_index')) is not int
            or not 1<=reference['attempt_index']<frozen['attempt_index']<=4):
        raise ValueError('B requires a preceding current-milestone A artifact binding')
    index=reference['attempt_index'];directory=contract.OUTPUT/f'attempt_{index:02d}'
    for key,name in REFERENCE_FILES.items():
        if sha(directory/name)!=reference[key]:raise ValueError('Current A evidence changed: '+name)
    inputs,result,outer=(read_json(directory/name) for name in ('preflight.json','result.json','supervisor_result.json'))
    if (any(value.get('candidate')!=a_contract.CANDIDATE or value.get('case_id')!=a_contract.MINIMAL_RIGID
            for value in (inputs,result,outer)) or outer.get('minimal_carrier_qualification') is not True
            or outer.get('advance_allowed') is not True or outer.get('all_owned_processes_exited') is not True
            or outer.get('remaining_owned_pids')!=[] or outer.get('resource_closeout_pass') is not True):
        raise ValueError('A qualification and full owned closure are not established')
    snapshots=contract.OUTPUT/'repro/runtime_sources'/f'attempt_{index:02d}'
    for name,digest in inputs['direct_input_sha256'].items():
        path=(snapshots/name).resolve(strict=True)
        if not path.is_relative_to(snapshots.resolve()) or sha(path)!=digest:
            raise ValueError('Historical A runtime snapshot differs: '+name)
    # A may have older entry/supervisor bytes; they are checked against its
    # immutable runtime snapshot, never falsely compared with the B wiring.
    for name,digest in inputs['installed_source_sha256'].items():
        if sha(name)!=digest:raise ValueError('Installed A prerequisite changed')
    return dict(attempt=directory,preflight=inputs,result=result,supervisor_result=outer)


def validate_frozen(frozen,*,index=None,candidate_contract=contract,required_sources=REQUIRED,
                    cpu_sources=NEW_CPU_SOURCES,reference_validator=None,
                    minimum_attempt=2,reason_kinds=('conditional_mounted','reviewed_engineering_fix')):
    contract=candidate_contract
    reference_validator=reference_validator or read_minimal_reference
    case=contract.require_case(frozen.get('case_id'));actual=frozen.get('attempt_index')
    if (frozen.get('candidate')!=contract.CANDIDATE or frozen.get('run_role')!=case
            or type(actual) is not int or not minimum_attempt<=actual<=4 or (index is not None and actual!=index)
            or frozen.get('cpu_checks_passed') is not True):raise ValueError('Conditional mounted identity or budget differs')
    expected=dict(profile=contract.profile_manifest(),protocol=contract.protocol_manifest(),
        observation_contract=contract.observation_contract(),motion_contract=contract.motion_contract(),
        scene_contract=contract.scene_contract(),geometry_contract=scene.geometry_manifest(),
        backend_contract=contract.backend_contract(),limits=contract.limits(),
        startup_recovery=recovery_manifest(),execution_conditions=contract.execution_conditions())
    for key,value in expected.items():
        if not exact(frozen.get(key),value):raise ValueError('Mounted frozen contract differs: '+key)
    for key in ('capture_plan','native_supplement','diagnostic_contract','r1_attempt','r1_reference',
                'historical_init_reference','init_attempt','init_reference','closeout_recovery'):
        if key in frozen:raise ValueError('Mounted profile rejects '+key)
    if frozen.get('diagnostic_environment',{})!={}:raise ValueError('B must be uninstrumented')
    closeout.validate_policy(frozen.get('closeout_policy'),frozen.get('helper_images'))
    for value in frozen['helper_images'].values():
        if sha(value['path'])!=value['sha256']:raise ValueError('Helper image identity changed')
    reason=frozen.get('recovery_reason') or {}
    if (reason.get('kind') not in reason_kinds
            or reason.get('previous_attempt')!=actual-1):raise ValueError('Mounted purpose/previous attempt differs')
    for key in ('purpose','change','falsifier','semantic_impact'):
        if type(reason.get(key)) is not str or not reason[key].strip():raise ValueError('Missing reason '+key)
    review(reason.get('previous_evidence'))
    if not required_sources<=set(frozen.get('direct_input_sha256') or {}):raise ValueError('Mounted dependencies missing')
    for key in ('direct_input_sha256','installed_source_sha256','asset_sha256','cpu_evidence_sha256'):
        values=frozen.get(key)
        if type(values) is not dict or not values:raise ValueError('Missing '+key)
        for name,digest in values.items():
            p=Path(name)
            if key=='installed_source_sha256' and not p.is_absolute():raise ValueError('Installed source requires absolute path')
            p=p if p.is_absolute() and key in ('installed_source_sha256','asset_sha256') else repository_path(name)
            if sha(p)!=digest:raise ValueError('Mounted frozen source/asset changed: '+name)
    covered=set()
    for name in frozen['cpu_evidence_sha256']:
        if Path(name).suffix!='.json':continue
        report=read_json(repository_path(name))
        if (report.get('status')!='PASS' or report.get('errors')!=[] or report.get('failures')!=[]
                or report.get('source_hashes_unchanged',report.get('source_bytes_unchanged_during_check')) is not True):
            raise ValueError('Mounted CPU report is not a stable pass')
        for name,digest in report['source_sha256'].items():
            p=Path(name);p=p if p.is_absolute() else repository_path(name)
            relative=p.resolve().relative_to(ROOT).as_posix()
            if sha(p)!=digest or frozen['direct_input_sha256'].get(relative)!=digest:raise ValueError('Mounted CPU binding differs: '+relative)
            covered.add(relative)
    if not cpu_sources<=covered:raise ValueError('Mounted changes lack source-bound CPU coverage')
    reference_validator(frozen)
    return True


def same_execution(left,right):return all(exact(left.get(k),right.get(k)) for k in COMMON+('direct_input_sha256',))


def admit_case(index,frozen,state,*,shared):
    if (index!=len(state)+1 or any(row['events'][-1]!='completed' for row in state.values())
            or index>4 or shared.cumulative_tree_seconds(state)>=3600):raise ValueError('Shared A+B App budget or prior reservation unresolved')
    reference=read_minimal_reference(frozen);a_index=frozen['minimal_carrier_reference']['attempt_index']
    if a_index not in state or state[a_index]['case_id']!=a_contract.MINIMAL_RIGID:raise ValueError('A is not in this same ledger')
    a=shared.reconcile_attempt(a_index)
    if a.get('minimal_carrier_qualification') is not True or a.get('resource_closeout_pass') is not True:
        raise ValueError('Independent current A raw/role reconciliation does not qualify B')
    previous=read_json(shared.attempt_path(index-1)/'supervisor_result.json')
    if previous.get('all_owned_processes_exited') is not True or previous.get('remaining_owned_pids')!=[]:
        raise ValueError('Preceding owned tree is not fully closed')
    prior_b=[i for i,row in state.items() if row['case_id']==contract.CASE]
    reason=frozen['recovery_reason']
    if not prior_b:
        if reason['kind']!='conditional_mounted':raise ValueError('First B needs its explicit conditional reason')
        return
    if prior_b[-1]!=index-1:raise ValueError('Mounted engineering repair must follow the immediately preceding B')
    checked=shared.reconcile_attempt(index-1)
    if checked.get('milestone_stop_required') is not False or reason['kind']!='reviewed_engineering_fix':
        raise ValueError('Completed observation or valid mounted failure closes B')
    old=read_json(shared.attempt_path(index-1)/'preflight.json')
    if any(not exact(old.get(k),frozen.get(k)) for k in COMMON):raise ValueError('Repair changed a frozen mounted condition')
    before,after=old['direct_input_sha256'],frozen['direct_input_sha256']
    changed=sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p));repair=reason.get('repair') or {}
    if (not changed or repair.get('changed_paths')!=changed
            or repair.get('reference_sha256')!={p:before.get(p) for p in changed}
            or repair.get('current_sha256')!={p:after.get(p) for p in changed}
            or repair.get('physical_contract_unchanged') is not True):raise ValueError('Mounted repair lacks exact source delta')
    review(repair.get('evidence'))


def _require(condition,message):
    if not condition:raise ValueError(message)


def interval_contract():
    return dict(contract.protocol_manifest(),native_pair_clock=True)


def _array(packet,shape,dtype='float32'):
    d=packet['descriptor'];value=np.asarray(packet['values'],dtype=float)
    _require(d.get('shape')==list(shape) and d.get('dtype')==dtype and d.get('device')=='cpu'
        and d.get('contiguous') is True and value.shape==tuple(shape) and np.isfinite(value).all(),
        'Actual contiguous CPU packet shape/dtype/finiteness differs')
    return value


def _native_sample(sample,packets,identity):
    """Reconstruct public getter projections; never call a native API offline."""
    import _cr12_mobile_native as native
    from _cr12_asset_math import BODY_NAMES
    import _cr12_pose_control as pc
    mapping=pc.resolve_mapping(identity['articulation']['body_names'],identity['articulation']['joint_names'],False,layout='carrier_floating')
    bids,jids=mapping['body_ids'],mapping['joint_ids']
    def get(name,shape,scope='articulation'):
        return _array(packets[scope+'.'+name]['packet'],shape)
    root=native._pose_xyzw(get('get_root_transforms',(1,7))[0])
    root_com=get('get_root_velocities',(1,6))[0]
    poses={name:native._pose_xyzw(row) for name,row in zip(BODY_NAMES,get('get_link_transforms',(1,7,7))[0,bids])}
    coms=get('get_coms',(1,7,7))[0,bids];twists=get('get_link_velocities',(1,7,6))[0,bids]
    expected=dict(root_pose=root,body_poses=poses,root_com_velocity_w=root_com,
        root_link_velocity_w=native.com_to_link_twist(root_com,root,coms[0,:3]),
        body_com_velocity_w=twists,body_link_velocity_w=np.asarray([native.com_to_link_twist(t,poses[n],p[:3])
            for n,t,p in zip(BODY_NAMES,twists,coms)]),com_local=coms[:,:3],
        q=get('get_dof_positions',(1,6))[0,jids],dq=get('get_dof_velocities',(1,6))[0,jids],
        jacobian=get('get_jacobians',(1,7,6,12))[0,mapping['jacobian_row']][:,mapping['arm_columns']])
    for name,value in expected.items():
        _require(exact(native._plain(value),sample[name]),'Native sample projection differs: '+name)
    carrier=sample['carrier'];pose=native._pose_xyzw(get('get_transforms',(1,7),'carrier')[0])
    twist=get('get_velocities',(1,6),'carrier')[0];com=get('get_coms',(1,7),'carrier')[0]
    _require(exact(carrier['pose'],pose.tolist()) and exact(carrier['com_local_xyz_xyzw'],com.tolist())
        and exact(carrier['link_velocity_w'],native.com_to_link_twist(twist,pose,com[:3]).tolist()),
        'Carrier sample projection differs from current getters')
    _require(sample['source']=='independent_native_getters' and sample['layout']=='carrier_floating'
        and sample['identity']['body_indices']==bids and sample['identity']['joint_indices']==jids
        and sample['identity']['body_count']==7 and sample['identity']['joint_count']==6
        and sample['identity']['collider_count']==10 and sample['identity']['fixed_base'] is False,
        'Independent floating 7/6/10 native identity differs')
    converted=copy.deepcopy(sample)
    converted.update(expected);converted['clock']=tuple(sample['clock'])
    converted['carrier']['pose']=pose;converted['carrier']['link_velocity_w']=np.asarray(carrier['link_velocity_w'])
    converted['carrier']['com_local_xyz_xyzw']=com
    return converted


def _original_numeric(samples,guards,target,writer_summary,*,readiness_count=1):
    """Re-run the unchanged original spatial/motion guards on copied raw samples."""
    import _cr12_mobile_native as native
    import _cr12_pose_control as pc
    from _cr12_transport_envelope import DEFAULT_URDF
    writer=object.__new__(native.RootMotionWriter)
    writer.provider=SimpleNamespace(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF),layout='carrier_floating')
    writer.check_counts={k:0 for k in ('identity','root_body','fk','jacobian','instantaneous_twist',
        'base_native_speed','base_actual_increment','base_native_acceleration')}
    writer.maxima={};writer.measurement_dt=contract.H;writer.dt=1/120
    target_pose=pc.pose_from_wxyz(target[:3],[target[6],*target[3:6]])
    for sample in samples[:readiness_count]:writer._check_spatial(sample)
    motion_samples=samples[readiness_count-1:]
    for index,(previous,current,raw) in enumerate(zip(motion_samples,motion_samples[1:],guards),2):
        evidence=raw['evidence'];record=evidence['record'];writer.last=previous
        _require(exact(evidence['sample'],native._plain(current)) and record.get('checks_passed') is True
            and record.get('clock')==list(current['clock']) and record.get('write_calls')==1,
            'Original guard record does not bind the current independent sample')
        writer._check_spatial(current);metrics={};writer._check_base_motion_limits(current,metrics)
        average=native.interval_twist(previous['root_pose'],current['root_pose'],contract.H)
        linear=float(np.linalg.norm(current['root_link_velocity_w'][:3]-average[:3]))
        angular=float(np.linalg.norm(current['root_link_velocity_w'][3:]-average[3:]))
        pos,rot=pc.pose_error(current['root_pose'],target_pose)
        for name,value in dict(fd_linear_mps=linear,fd_angular_rps=angular,position_tracking_m=pos,rotation_tracking_rad=rot).items():
            writer._metric(name,value,native.THRESHOLDS[name])
        metrics.update(fd_linear_error_mps=linear,fd_angular_error_rps=angular,position_tracking_m=pos,rotation_tracking_rad=rot)
        _require(all(math.isclose(record[k],v,rel_tol=1e-10,abs_tol=1e-12) for k,v in metrics.items())
            and np.allclose(record['interval_twist_w'],average,atol=1e-12,rtol=0)
            and record['fd_denominator_s']==contract.H,'Saved original FD/speed/acceleration diagnostics differ')
        for key in writer.check_counts:
            _require(evidence['checks'][key]==writer.check_counts[key],'Original numeric guard invocation count differs')
    _require(exact(writer_summary['thresholds'],native.THRESHOLDS) and writer_summary['first_failure'] is None
        and writer_summary['poisoned'] is False and writer_summary['pending_command'] is False
        and writer_summary['observations']==3 and writer_summary['hold_no_write_checks']==2
        and writer_summary['root_write_attempts']==writer_summary['root_write_calls']==0
        and writer_summary['carrier_target_attempts']==writer_summary['carrier_target_calls']==1,
        'Original writer thresholds, one target, no root writes or final state differ')


def scene_checks(entry,attempt,*,require_execution_endpoint=True,require_initialization_endpoint=True):
    from _cr12_fabric_intervention import OUTPUT_SETTINGS,REQUIRED as REQUIRED_EXTENSIONS
    result=dict(complete=False,errors=[])
    try:
        config=entry['carrier_configuration'];raw=config['evidence'];geometry=raw['geometry']
        _require(config['schema']=='cr12_mounted_transfer_scene_readback_v1'
            and exact(config['observed'],contract.scene_contract()) and config['admission_problems']==[],
            'Current mounted physics configuration not admitted')
        admission=scene.validate_mounted_geometry(geometry)
        _require(admission['status']=='PASS' and exact(admission,raw['geometry_admission']),
            'Mounted geometry cannot be reproduced from composed USD evidence')
        settings=raw['raw_settings']
        _require(settings['gpu_override'] in (-1,1) and settings['tensors_enabled'] is True
            and settings['suppress_readback'] is False and settings['output_settings']['/physics/updateToUsd'] is True
            and settings['output_settings']['/physics/updateVelocitiesToUsd'] is False,'Actual backend/readback differs')
        records=[r for r in read_rows(Path(attempt)/'probe_trace.jsonl') if r.get('event')=='carrier_scene_configuration']
        _require(len(records)==1 and exact(records[0]['configuration'],config),'Composed scene projection differs')
        f=entry['fabric_intervention'];snap=f['snapshots'];base=snap['before_intervention'];pre=snap['pre_play']
        _require(f.get('dependencies_isolated') is True and f.get('intervention_applied') is True
            and f.get('required_enabled') is False and f.get('event_capture_errors')==[],'Fabric isolation incomplete')
        ends=('initialization_endpoint','execution_endpoint') if require_execution_endpoint else ('initialization_endpoint',) if require_initialization_endpoint else ()
        for phase in ('after_intervention','after_stage','pre_play')+ends:
            value=snap[phase]
            _require(value['fabric_enabled'] is False and exact(value['critical_extensions'],base['critical_extensions'])
                and all(value['critical_extensions'].get(k) is True for k in REQUIRED_EXTENSIONS),'Fabric/dependencies changed')
        keys=('physxScene:enableGPUDynamics','physxScene:broadphaseType','physxScene:solverType',
            'physxScene:timeStepsPerSecond','physxScene:updateType','physxScene:enableExternalForcesEveryIteration')
        for phase in ends:
            _require(all(k in pre['output_settings'] and exact(pre['output_settings'][k],snap[phase]['output_settings'].get(k))
                for k in OUTPUT_SETTINGS),'Output setting changed after PLAY')
            _require(set(snap[phase]['current_scene_attributes'])==set(keys) and all(exact(
                snap[phase]['current_scene_attributes'][k],geometry['objects'][contract.SCENE_PATH]['attributes'][k]) for k in keys),
                'Scene attributes changed after PLAY')
        result['complete']=True
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:result['errors'].append(repr(exc))
    return result


def raw_checks(entry,attempt,*,shared):
    result=dict(complete=False,errors=[],valid_failure_prefix=False)
    try:
        import _cr12_pose_control as pc
        import _cr12_mobile_native as native
        from _cr12_asset_math import BODY_NAMES,APPROVED_BODIES,checked_physx_body_inertia
        from _cr12_mounted_numpy_adapter import PARAMETERS
        from _cr12_transport_envelope import load_cr12_geometry
        rows=read_rows(Path(attempt)/'probe_trace.jsonl')
        def many(name):return [r for r in rows if r.get('event')==name]
        def one(name):
            found=many(name);_require(len(found)==1,'Expected exactly one '+name);return found[0]
        runtime,sealed=entry['runtime'],entry['sealed_probe']
        _require([r['journal_sequence'] for r in rows]==list(range(1,len(rows)+1)),'Incomplete journal')
        _require(all(r.get('case_id')==contract.CASE and r.get('profile')==contract.CANDIDATE
            and r.get('source_case_id')==contract.CASE for r in rows if 'guard_schema' in r),'Old candidate leaked into mounted raw')
        actuals=many('actual_read');callbacks=[r['actual'] for r in actuals if r.get('phase')=='callback_pre_write']
        immediate=[r for r in actuals if r.get('phase')=='target_immediate'];intervals=many('interval_evidence')
        _require(len(actuals)==5 and len(callbacks)==4 and len(immediate)==1 and len(intervals)==3
            and not many('failure') and len(many('play_armed'))==1,'Four callbacks/one response/two holds not complete')
        create,tensor,view,boundary=(one(n) for n in ('simulation_view_create_attempt','source_tensor_start_return',
            'initialization_view_identity','initialization_boundary'))
        initial=callbacks[0];stage=initial['identity'];v=view['evidence'];target=contract.target_pose(initial['pose_xyzw'])
        _require(create['source_frontend']==create['selected_frontend']=='numpy' and tensor['before_clock']==tensor['after_clock']
            and tensor['source_calls']==dict(create=1,tensor_start=1,target=0) and v['backend_ordinal']==-1
            and v['count']==v['max_shapes']==1 and v['valid'] is True and v['frontend']=='FrontendNumpy'
            and v['prim_paths']==[contract.BODY_PATH] and exact(v['stage_identity'],stage)
            and exact(v,runtime['initialization_view_identity']) and exact(boundary['actual'],initial),
            'Fresh mounted shaped carrier view not independently established')
        for a in callbacks+[immediate[0]['actual']]:
            stamp=a['clock'];minimal.clock_valid(stamp)
            _require(stamp['phase']=='OUTSIDE_STEP' and stamp['pending']==0 and stamp==a['after_clock']
                and exact(a['identity'],stage) and a['source']=='native_rigid_body_view' and a['body_path']==contract.BODY_PATH
                and a['frame']=='world' and a['meters_per_stage_unit']==1.,'Mounted sample phase/source/units/identity differs')
            for field,meta,width in (('pose_xyzw','pose',7),('raw_twist','twist',6)):
                minimal.packet(dict(values=[a[field]],descriptor=a['metadata'][meta]),width)
        for name,values in dict(get_masses=[1.],get_coms=[0.,0.,0.,0.,0.,0.,1.],get_inertias=[.01,0.,0.,0.,.01,0.,0.,0.,.01]).items():
            ps=[r for r in many('native_parameter') if r['getter']==name];_require(len(ps)==1,'Carrier parameter missing')
            p=ps[0];actual=minimal.packet(p['packet'],len(values))
            _require(np.allclose(actual,values,atol=1e-6,rtol=0) and p['before_clock']==p['after_clock']==initial['clock']
                and exact(p['identity'],stage) and exact(p['packet'],runtime['native_parameter_packets'][name]),'Carrier native parameter differs')
        before,returned,source=one('target_before'),one('target_return'),one('source_input')
        for p in (source['packet'],before['source_input'],before['submitted_input']):
            _array(dict(values=p['target'],descriptor=p['metadata']['target']),(1,7))
            _array(dict(values=p['indices'],descriptor=p['metadata']['indices']),(1,),'uint32')
            _require(p['target']==[target] and p['indices']==[0],'Mounted target differs from current B0 + frozen 5um')
        _require(before['callback']==returned['callback']==1 and returned['returned'] is not False
            and before['clock']==returned['before_clock']==returned['after_clock']==initial['clock']
            and exact(before['pre_actual'],initial) and minimal.match_pose(immediate[0]['actual']['pose_xyzw'],initial['pose_xyzw'])
            and boundary['journal_sequence']<before['journal_sequence']<returned['journal_sequence']<immediate[0]['journal_sequence'],
            'Target same-clock return/immediate non-teleport evidence differs')
        for i,(previous,current,interval) in enumerate(zip(callbacks,callbacks[1:],intervals),2):
            _require(interval['callback']==i and interval['previous_clock']==previous['clock'] and interval['observed_clock']==current['clock']
                and interval['observed_pose_xyzw']==current['pose_xyzw'] and interval['submitted_target_xyzw']==target
                and interval['raw_native_twist']==current['raw_twist'] and interval['velocity_phase']=='UNKNOWN'
                and minimal.match_pose(current['pose_xyzw'],target)
                and all(current['clock'][k]==previous['clock'][k]+1 for k in ('pre_count','post_count'))
                and abs(current['clock']['completed_time_s']-previous['clock']['completed_time_s']-contract.H)<=contract.TIME_TOLERANCE_S,
                'Mounted response/hold did not follow one new physical interval')
            reference=initial['pose_xyzw'] if i==2 else target
            for key,value in dict(fd_linear_mps=[(b-a)/contract.H for a,b in zip(previous['pose_xyzw'][:3],current['pose_xyzw'][:3])],
                reference_linear_mps=[(b-a)/contract.H for a,b in zip(reference[:3],target[:3])],
                pose_error_stage_rad=list(minimal.pose_error(current['pose_xyzw'],target))).items():
                _require(np.allclose(interval[key],value,rtol=0,atol=1e-10),'Carrier interval diagnostics differ')
        identity=one('mounted_adapter_identity')['identity'];art=identity['articulation'];geometry=entry['carrier_configuration']['evidence']['geometry']
        _require(identity['frontend']=='FrontendNumpy' and identity['backend_ordinal']==-1 and identity['valid'] is True
            and identity['simulation_view_id']==v['simulation_view_id'] and identity['carrier_view_id']==v['rigid_view_id']
            and identity['carrier_count']==identity['carrier_max_shapes']==1 and identity['carrier_paths']==[contract.BODY_PATH]
            and identity['carrier_frontend_is_sim_frontend'] is True and art['frontend_is_sim_frontend'] is True
            and art['count']==1 and art['homogeneous'] is True and art['fixed_base'] is False
            and art['max_links']==art['link_count']==7 and art['max_dofs']==art['dof_count']==6 and art['max_shapes']==10
            and art['prim_paths']==[geometry['body_paths']['agv']]
            and set(art['link_paths'])==set(geometry['body_paths'].values()) and set(art['dof_paths'])==set(geometry['joint_paths'].values()),
            'Same NumPy simulation and original floating 7/6/10 mapping not established')
        backend=runtime['mounted_backend'];_require(exact(identity,backend['identity']) and backend['initialized'] is True
            and backend['first_failure'] is None and all(backend[k]==0 for k in ('simulation_views_created','physics_steps',
                'root_pose_writes','root_velocity_writes','joint_state_writes','parameter_writes')),'Mounted backend extra writes/views/failure')
        packets={};samples=[];sample_rows=many('mounted_native_sample')
        _require([r['callback'] for r in sample_rows]==[1,2,3,4],'Four raw articulation snapshots required')
        for row in rows:
            if row.get('event')=='mounted_native_getter':
                _require(row['before_clock']==row['after_clock'],'Mounted getter crossed clock')
                packets[row['scope']+'.'+row['api']]=row
            elif row.get('event')=='mounted_native_sample':
                expected_clock=[row['clock']['post_count'],row['clock']['completed_time_s']]
                _require(row['sample']['clock']==expected_clock and all(packets['articulation.'+name]['after_clock']==expected_clock
                    for name in native.GETTERS),'Native sample is stale or crossed its owner clock')
                sample=_native_sample(row['sample'],packets,identity);samples.append(sample)
        _require(exact(backend['getter_packets'],{key:value['packet'] for key,value in packets.items()}),'Final getter projection differs')
        init=one('mounted_initialization')['evidence']
        _require(exact(init,runtime['mounted_initialization']) and exact(init['initial_agv'],native._plain(samples[0]))
            and exact(init['initial_carrier'],initial) and init['target_xyzw']==target
            and np.linalg.norm(samples[0]['root_link_velocity_w'][:3])<=1e-4
            and np.linalg.norm(samples[0]['root_link_velocity_w'][3:])<=1e-4,'Initial mounted speed/actual state not admitted')
        guards=many('mounted_original_guards');_require([r['callback'] for r in guards]==[2,3,4],'Original native guards missing')
        _original_numeric(samples,guards,target,runtime['mounted_writer'])
        georows=many('mounted_geometry');_require([r['callback'] for r in georows]==[1,2,3,4],'Geometry must be checked at all four callbacks')
        context=dict(geometry=geometry,info=dict(colliders=[dict(item,bbox_min=item['local_bbox_min'],bbox_max=item['local_bbox_max'])
            for item in geometry['colliders']]),envelope_geometry=load_cr12_geometry())
        for sample,row in zip(samples,georows):
            actual=scene.validate_current_geometry(context,sample)
            _require(actual['status']=='PASS' and exact(actual,row['evidence']),'Current native geometry/old envelope differs')
        propagation=one('mounted_raw_propagation')['evidence']
        carrier_delta=np.asarray(callbacks[1]['pose_xyzw'][:3])-initial['pose_xyzw'][:3]
        agv_delta=samples[1]['root_pose'][:3,3]-samples[0]['root_pose'][:3,3]
        _require(carrier_delta[0]>1e-6 and agv_delta[0]>1e-6 and exact(propagation,runtime['mounted_raw_propagation'])
            and exact(propagation['carrier_delta_world_m'],carrier_delta.tolist())
            and exact(propagation['agv_delta_world_m'],agv_delta.tolist()) and propagation['strong_propagation']=='NOT_ESTABLISHED',
            'Only bounded positive raw displacement may be claimed')
        holds=many('mounted_hold');_require([r['callback'] for r in holds]==[3,4],'Two distinct no-target holds required')
        for sample,row in zip(samples[2:],holds):
            p,a=pc.pose_error(sample['root_pose'],samples[1]['root_pose'])
            values=dict(position_drift_m=p,rotation_drift_rad=a,linear_speed_mps=float(np.linalg.norm(sample['root_link_velocity_w'][:3])),
                angular_speed_rps=float(np.linalg.norm(sample['root_link_velocity_w'][3:])))
            _require(exact(values,row['evidence']) and p<=1e-6 and a<=1e-6 and max(values['linear_speed_mps'],values['angular_speed_rps'])<=1e-4,
                'Raw agv hold or low native speed not established')
        _parameter_and_contact_checks(rows,samples,identity,backend,geometry)
        seal=one('probe_sealed');disk=read_json(Path(attempt)/'probe_result.json');disk=disk.get('probe',disk)
        _require(exact(seal['probe'],sealed) and exact(disk,sealed),'Durable mounted seal differs')
        for summary in (runtime,sealed):
            _require(summary['status']==contract.PASS and summary['first_failure'] is None
                and exact(summary['last_observed'],callbacks[-1]) and exact(summary['last_accepted'],callbacks[-1])
                and summary['observed_phase']=='OUTSIDE_STEP' and exact(summary['transfer_contract'],contract.protocol_manifest()),'Last native physical projection differs')
        for name,field,phase in (('initialization_endpoint_state','endpoint_state_evidence','initialization_endpoint'),
            ('execution_endpoint_state','execution_endpoint_state_evidence','execution_endpoint')):
            row=one(name)
            _require(exact(row['evidence'],runtime[field]) and exact(row['evidence'],entry['fabric_intervention']['snapshots'][phase]),'Actual endpoint projection differs')
        pre=post=0
        for row in rows:
            if row.get('event')=='physics_pre':_require(pre==post,'Unpaired pre');pre+=1
            elif row.get('event')=='physics_post':_require(pre==post+1,'Unpaired post');post+=1
            else:continue
            _require(row['clock']['pre_count']==pre and row['clock']['post_count']==post
                and row['clock']['pending']==pre-post and abs(row['clock']['dt_s']-contract.H)<=contract.TIME_TOLERANCE_S,'Physics raw clock differs')
        _require(pre==post==runtime['physics']['completed']==runtime['physics']['started'],'Final physics count differs')
        serial=shared.sequential_record_checks(entry,attempt,interval_contract=interval_contract());result['sequential_legacy']=serial
        _require(serial['complete'],'Sequential owner/exit/STOPPED contract incomplete: '+str(serial['errors']))
        result.update(complete=True,callbacks=4,targets=1,responses=1,holds=2,intervals=3,
            original_numeric_guards_recomputed=True,strong_propagation='NOT_ESTABLISHED',journal_physics=dict(started=pre,completed=post,pending=0))
    except (OSError,KeyError,TypeError,ValueError,IndexError,AssertionError,RuntimeError) as exc:result['errors'].append(repr(exc))
    return result


def _contact_getter_index(rows):
    """Index this visible row set once; retain order, duplicates and row identity.

    This is only a selector. All original count, clock, owner, packet and
    numerical checks remain at the consumers; no indexed row is qualified here.
    """
    index=dict(events={},contacts_by_clock={},contacts_by_body={},getters_by_key={},getters_by_api={})
    for row in rows:
        event=row.get('event')
        index['events'].setdefault(event,[]).append(row)
        if event=='mounted_contact_sample':
            index['contacts_by_clock'].setdefault(tuple(row['clock']),[]).append(row)
            index['contacts_by_body'].setdefault(row['body'],[]).append(row)
        elif event=='mounted_native_getter':
            key=(row['scope'],row['api'],tuple(row['before_clock']))
            index['getters_by_key'].setdefault(key,[]).append(row)
            index['getters_by_api'].setdefault((row['scope'],row['api']),[]).append(row)
    return index


def _parameter_and_contact_checks(rows,samples,identity,backend,geometry,*,readiness_profile=False,ready_index=0,expected_holds=3,
        check_joint_transactions=True):
    import _cr12_pose_control as pc
    from _cr12_asset_math import BODY_NAMES,APPROVED_BODIES,checked_physx_body_inertia,JOINT_LIMITS
    from _cr12_mounted_numpy_adapter import PARAMETERS
    contact_index=_contact_getter_index(rows)
    def many(name):return contact_index['events'].get(name,[])
    mapping=pc.resolve_mapping(identity['articulation']['body_names'],identity['articulation']['joint_names'],False,layout='carrier_floating')
    bids,jids=mapping['body_ids'],mapping['joint_ids']
    admissions=many('mounted_parameter_admission');_require(len(admissions)==1,'Original parameter admission missing')
    admission=admissions[0];parameters={r['api']:r for r in many('mounted_native_getter')
        if r['scope']=='articulation' and r['journal_sequence']<admission['journal_sequence']}
    values={key:_array(parameters[key]['packet'],shape)[0] for key,shape in PARAMETERS.items()}
    for index,name in enumerate(BODY_NAMES):
        offset=bids[index];wanted=APPROVED_BODIES[name];com=values['get_coms'][offset]
        tensor=checked_physx_body_inertia(values['get_inertias'][offset].reshape(3,3),com[3:],
            geometry['objects'][geometry['body_paths'][name]]['attributes']['physics:diagonalInertia'])
        expected=np.asarray(wanted.get('inertia3x3',wanted.get('inertia')))
        _require(np.isclose(values['get_masses'][offset],wanted['mass'],rtol=1e-5,atol=1e-6)
            and np.allclose(com[:3],wanted['com'],rtol=0,atol=1e-5) and np.allclose(tensor,expected,rtol=1e-4,atol=1e-6),
            'Original CR12 mass/COM/inertia differs')
        eigen=np.linalg.eigvalsh(tensor);_require(eigen[0]>0 and eigen[0]+eigen[1]>=eigen[2]-1e-6,'Nonphysical original inertia')
        observed=dict(mass=float(values['get_masses'][offset]),com=com.tolist(),inertia=tensor.tolist())
        _require(exact(observed,admission['evidence']['bodies'][name]),'Original parameter durable projection differs')
    pd,config=scene.selected_configuration()
    expected=dict(get_dof_limits=JOINT_LIMITS,get_dof_stiffnesses=pd['stiffness'],get_dof_dampings=pd['damping'],
        get_dof_max_forces=config.EFFORT_LIMITS,get_dof_max_velocities=[config.VELOCITY_LIMIT]*6,
        get_dof_friction_coefficients=[0.]*6,get_dof_armatures=[0.]*6)
    for key,wanted in expected.items():
        actual=values[key][jids]
        _require(np.allclose(actual,wanted,rtol=0 if key in ('get_dof_friction_coefficients','get_dof_armatures') else 1e-4,atol=1e-6)
            and exact(actual.tolist(),admission['evidence']['joints'][key]),'Original joint drive/limits differ')
    _require(exact(admission['evidence'],backend['parameter_admission'])
        and np.isclose(values['get_masses'].sum(),config.EXPECTED_TOTAL_MASS_KG,rtol=1e-5,atol=1e-6),'Parameter summary/total mass differs')
    count=len(samples) if readiness_profile else 4
    contacts=many('mounted_contact_sample');_require(len(contacts)==8*count and len(backend['contacts'])==count,'Complete eight-body contact groups required')
    contact_ids={}
    for index,sample in enumerate(samples):
        clock=list(sample['clock']);group=[r for r in contact_index['contacts_by_clock'].get(tuple(clock),[])
            if r['clock']==clock]
        summary=backend['contacts'][index]
        _require(len(group)==8 and set(r['body'] for r in group)==set(BODY_NAMES)|{'carrier'}
            and summary['clock']==clock and summary['complete'] is True and summary['native_dt_s']==contract.H,
            'Direct contact coverage/clock differs')
        for row in group:
            name=row['body'];e=row['evidence'];meta=e['identity']
            if name=='carrier':path=contract.BODY_PATH;filters=list(geometry['body_paths'].values())+[scene.GROUND]
            else:
                path=geometry['body_paths'][name];bi=BODY_NAMES.index(name)
                filters=[geometry['body_paths'][other] for j,other in enumerate(BODY_NAMES) if abs(bi-j)>1]
                if name!='agv':filters.append(scene.GROUND)
                filters.append(contract.BODY_PATH)
            _require(row['native_dt_s']==contract.H and row['source']=='direct_native_contact_view'
                and row['lab_sensor_timestamp']=='NOT_APPLICABLE' and meta['sensor_paths']==[path]
                and meta['sensor_count']==1 and meta['filter_count']==len(filters) and set(meta['filter_paths'])==set(filters)
                and meta['source']=='same_numpy_simulation_contact_child','Contact sensor/filter/native time identity differs')
            if name in contact_ids:_require(exact(contact_ids[name],meta),'Contact native view changed')
            contact_ids[name]=meta
            force=np.asarray(e['force_matrix'],dtype=float);net=np.asarray(e['net_forces'],dtype=float)
            _require(force.shape==(1,len(filters),3) and net.shape==(1,3) and np.isfinite(force).all() and np.isfinite(net).all(),
                'Contact matrix malformed')
            maximum=float(np.linalg.norm(force[0],axis=-1).max())
            _require(maximum<=.1 and exact(summary['bodies'][name],dict(e,max_forbidden_pair_force_n=maximum)),
                'Original forbidden-pair force exceeded or projection differs')
            for api,value in (('get_contact_force_matrix',force),('get_net_contact_forces',net)):
                raw=[r for r in contact_index['getters_by_key'].get(('contact:'+name,api,tuple(clock)),[])
                    if r['scope']=='contact:'+name and r['api']==api and r['before_clock']==clock]
                _require(len(raw)==1 and np.array_equal(_array(raw[0]['packet'],value.shape),value),'Contact matrix lacks matching copied native packet')
    if not check_joint_transactions:
        # New explicit arm reviewer validates all transactions separately. This
        # option retains the original parameter/contact mathematics only.
        return
    refs=many('mounted_q_ref_frozen');before=many('mounted_joint_hold_before');returns=many('mounted_joint_hold_return')
    if ready_index is None:
        _require(readiness_profile and not refs and not before and not returns and backend['q_ref'] is None
            and backend['hold_submissions']==backend['controller_generation']==0
            and not any(r['api'].startswith('set_') for r in rows if r.get('event') in ('mounted_native_getter','mounted_native_call')),
            'Unready prefix must contain no freeze, commit or native setter')
        return
    _require(len(refs)==1 and len(before)==len(returns)==expected_holds and backend['hold_submissions']==backend['controller_generation']==expected_holds,
        'Current q reference or original hold count differs')
    q=samples[ready_index]['q'];digest=hashlib.sha256(np.asarray(q,dtype='<f8').tobytes()).hexdigest()
    _require(refs[0]['evidence']['actual_q']==backend['q_ref']==q.tolist()
        and refs[0]['evidence']['reference_sha256']==backend['q_ref_sha256']==digest
        and refs[0]['evidence']['submitted'] is False,'q_ref was not frozen from this current actual sample')
    controller=pc.CommandIntegrator(samples[0]['q'],limits=values['get_dof_limits'][jids])
    for index,(sample,begin,end) in enumerate(zip(samples[ready_index:],before,returns)):
        b,e=begin['evidence'],end['evidence'];proposal=controller.propose(sample['q'],sample['dq'],q)
        actual_q,actual_dq=_array(b['q'],(1,6)),_array(b['dq'],(1,6));_array(b['indices'],(1,),'uint32')
        wanted_q,wanted_dq=np.zeros((1,6),np.float32),np.zeros((1,6),np.float32)
        wanted_q[0,jids],wanted_dq[0,jids]=proposal.q,proposal.dq
        _require(b['generation']==index and b['clock']==list(sample['clock']) and e['clock']==end['after_clock']==b['clock']
            and b['actual_q']==sample['q'].tolist() and b['actual_dq']==sample['dq'].tolist() and b['q_ref']==q.tolist()
            and b['indices']['values']==[0] and np.array_equal(actual_q,wanted_q) and np.array_equal(actual_dq,wanted_dq)
            and b['nominal_control_dt_s']==pc.DT and b['native_callback_dt_s']==contract.H,
            'Original controller proposal/current q/clock differs')
        _require(np.array_equal(_array(e['actual_target_readback']['q'],(1,6)),wanted_q)
            and np.array_equal(_array(e['actual_target_readback']['dq'],(1,6)),wanted_dq)
            and all(exact(e[k],v) for k,v in b.items()),'Native joint target readback differs')
        controller.commit(proposal,wanted_q[0,jids],wanted_dq[0,jids])
    calls={}
    for row in rows:
        if row.get('event') in ('mounted_native_getter','mounted_native_call'):
            key=row['scope']+'.'+row['api'];calls[key]=calls.get(key,0)+1
            _require(not row['api'].startswith('set_') or row['api'] in ('set_dof_position_targets','set_dof_velocity_targets','set_kinematic_targets_hook'),
                'Unapproved mounted state/parameter setter')
    _require(exact(calls,backend['calls']) and calls.get('simulation.create_articulation_view')==1
        and calls.get('carrier.set_kinematic_targets_hook')==1 and calls.get('articulation.set_dof_position_targets')==expected_holds
        and calls.get('articulation.set_dof_velocity_targets')==expected_holds,'Native creation/target/hold API count differs')


def failure_prefix_checks(entry,attempt,*,shared):
    result=dict(complete=False,errors=[])
    try:
        runtime=entry.get('runtime') or {};failure=runtime.get('first_failure') or {}
        category=failure.get('category')
        if category not in ('TARGET_POSE_RESPONSE_MISMATCH','TARGET_API_REJECTED',
                'MOUNTED_RAW_PROPAGATION_NOT_OBSERVED','MOUNTED_HOLD_NOT_OBSERVED','MOBILE_NATIVE',
                'MOUNTED_GEOMETRY_FAILURE','MOUNTED_INITIAL_STATE_NOT_ADMITTED','MOUNTED_BACKEND_NOT_ESTABLISHED'):
            return dict(complete=False,reason='NOT_A_PROVEN_MOUNTED_PHYSICAL_FAILURE')
        _require(shared.sequential_record_checks(entry,attempt,require_complete=False,interval_contract=interval_contract())['complete'],
            'Failure has no legal durable owner prefix')
        _require(scene_checks(entry,attempt,require_execution_endpoint=False,
            require_initialization_endpoint=runtime.get('initialization_boundary_reached') is True)['complete'],
            'Failure lacks actual configured mounted scene')
        rows=read_rows(Path(attempt)/'probe_trace.jsonl')
        failures=[r for r in rows if r.get('event')=='mounted_guard_failure']
        _require(bool(failures),'Physical first error raw record missing')
        proof=failures[0];_require(proof.get('category')==category and proof.get('message')==failure.get('message'),
            'Auxiliary error does not bind the first failure')
        samples=[r for r in rows if r.get('event')=='mounted_native_sample']
        _require(bool(samples),'Independent mounted raw sample not established')
        if category=='MOUNTED_BACKEND_NOT_ESTABLISHED':
            contacts=[r for r in rows if r.get('event')=='mounted_contact_sample']
            _require(any(np.asarray(r['evidence']['force_matrix']).shape[-1]==3 and
                float(np.linalg.norm(np.asarray(r['evidence']['force_matrix']),axis=-1).max())>.1 for r in contacts),
                'Backend incompatibility is inconclusive, not a proved contact failure')
        elif category=='MOUNTED_GEOMETRY_FAILURE':
            _require(any(r.get('event')=='mounted_geometry' and r['evidence'].get('status')!='PASS' for r in rows),
                'Geometry failure lacks current raw geometry record')
        elif category=='MOUNTED_INITIAL_STATE_NOT_ADMITTED':
            twist=np.asarray(samples[0]['sample']['root_link_velocity_w'],dtype=float)
            _require(np.isfinite(twist).all() and (np.linalg.norm(twist[:3])>1e-4 or np.linalg.norm(twist[3:])>1e-4),
                'Initial speed failure lacks the actual measured exceedance')
        elif category=='MOBILE_NATIVE':
            _require(proof.get('details',{}).get('metric') is not None,'Original guard failure lacks measured metric')
        else:
            _require(runtime.get('initialization_boundary_reached') is True and runtime.get('target_attempts')==1,
                'Target failure lacks completed initialization and one actual attempt')
        result['complete']=True
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:result['errors'].append(repr(exc))
    return result


def completion_checks(entry,outer,attempt,*,shared):
    frozen=read_json(Path(attempt)/'preflight.json');runtime=entry.get('runtime') or {};p=runtime.get('physics') or {}
    raw=raw_checks(entry,attempt,shared=shared);scene_result=scene_checks(entry,attempt)
    prefix=failure_prefix_checks(entry,attempt,shared=shared);raw.update(failure_prefix=prefix,valid_failure_prefix=prefix['complete'])
    audit=shared.execution_native_audit(entry,outer,frozen)
    try:read_minimal_reference(frozen);reference=True
    except (OSError,KeyError,TypeError,ValueError):reference=False
    fields=('started','completed','pending','initialization_completed','measurement_completed','drain_completed','total_completed')
    counts=(all(type(p.get(k)) is int and p[k]>=0 for k in fields) and p.get('initialization_completed',99)<=4
        and p.get('measurement_completed')==3 and p.get('drain_completed',99)<=4 and p.get('total_completed',99)<=11
        and p.get('pending')==0 and p.get('started')==p.get('completed')==p.get('total_completed')
        and p.get('total_completed')==sum(p.get(k,99) for k in fields[3:6]))
    expected=dict(protocol_callbacks=4,target_attempts=1,target_returns=1,responses=1,holds=2,measured_intervals=3,simulation_view_creations=1)
    bounds=all(type(entry.get(k)) in (int,float) and math.isfinite(entry[k]) and 0<=entry[k]<=limit for k,limit in
        (('stage_outer_updates',120),('playing_outer_updates',60),('stage_elapsed_s',120),('playing_elapsed_s',30)))
    checks=dict(candidate_identity=(entry.get('candidate')==contract.CANDIDATE and entry.get('case_id')==contract.CASE
        and entry.get('run_role')==outer.get('run_role')==contract.CASE and entry.get('mounted_transfer_milestone') is True
        and entry.get('original_r1_qualification') is False and entry.get('original_d1_qualification') is False
        and exact(entry.get('profile'),contract.profile_manifest()) and exact(entry.get('protocol'),contract.protocol_manifest())),
        current_milestone_A_reference=reference,independent_actual_scene=scene_result['complete'],raw_native_protocol=raw['complete'],
        native_uninstrumented_clean=audit['clean'],complete_fresh_initialization=(runtime.get('initialization_boundary_reached') is True
            and runtime.get('native_parameters_complete') is True and runtime.get('source_tensor_start_returned') is True),
        exact_protocol_counts=(all(type(runtime.get(k)) is int and runtime[k]==v for k,v in expected.items())
            and runtime.get('source_calls')==dict(create=1,tensor_start=1,target=1) and runtime.get('target_gate_closed') is True
            and runtime.get('phase_contract_observed') is True and runtime.get('execution_endpoint_checked') is True),
        bounded_physics=counts and bounds,unchanged_scope=(entry.get('lab_reset_calls')==0
            and entry.get('explicit_simulate_fetch_render_calls')==0 and entry.get('business_transitions')==0
            and entry.get('no_cr12') is False and entry.get('no_mount') is False
            and entry.get('strong_propagation')=='NOT_ESTABLISHED'),
        stop_and_recording=(entry.get('simulation_stop_requested') is True and entry.get('simulation_stop_returned') is True
            and entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True
            and runtime.get('secondary_errors')==[] and outer.get('supervisor_errors')==[]),
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result',{}).get('status')=='PASS')
    try:roles=read_rows(Path(attempt)/'process_roles.jsonl')
    except (OSError,ValueError):roles=[]
    facts=closeout.summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=all(checks.values()))
    raw['scene']=scene_result
    return dict(checks=checks,protocol_records=raw,native_capture_audit=audit,role_aware_closeout=facts,
        old_all_process_natural_exit=outer.get('process_exit_pass') is True)


def outcome(entry,outer):
    passed=outer.get('advance_allowed') is True
    raw=outer.get('transfer_validation') or {};physical=raw.get('valid_failure_prefix') is True
    unresolved=outer.get('all_owned_processes_exited') is not True
    failure=(entry.get('runtime') or {}).get('first_failure') or next(iter(entry.get('failures') or []),{})
    engineering=(failure.get('type') in ('KeyError','AttributeError','NameError','UnboundLocalError','TypeError')
        and failure.get('category') in ('OBSERVATION_CONTRACT_NOT_ESTABLISHED','UNCLASSIFIED_EXCEPTION')
        and not physical and not unresolved)
    # An absent observation/backend compatibility is an inconclusive bounded
    # stop. It is never silently converted into permission to try again.
    stop=passed or physical or unresolved or not engineering
    return dict(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING',milestone_stop_required=stop,
        milestone_reason='limited_mounted_raw_pose_observation_complete' if passed else 'valid_mounted_failure' if physical
            else 'owned_remainder_unresolved' if unresolved else 'reviewed_mounted_engineering_repair_only' if engineering
            else 'bounded_mounted_observation_inconclusive',
        mounted_short_pose_observed=passed,strong_propagation='NOT_ESTABLISHED',
        mechanism_qualification=False,cr12_full_transport_qualified=False,parking_qualification=False,
        original_r1_qualified=False,d1_qualified=False,original_r1_qualification=False,original_d1_qualification=False,
        init_qualification=False,target_pose_protocol_qualification=False,minimal_carrier_qualification=False,
        physical_target_failure=physical)

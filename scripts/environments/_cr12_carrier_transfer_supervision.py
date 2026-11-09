"""Carrier-specific admission and durable evidence checks; no simulator imports.

The Windows ownership loop and role-aware closeout remain in the shared runner.
This module never substitutes the old Poisson scene or its qualification gates.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import _cr12_carrier_transfer_contract as contract
import _cr12_carrier_transfer_scene as scene
import _cr12_role_aware_closeout as closeout
from _cr12_policy_startup_recovery import recovery_manifest
from _cr12_fabric_intervention import OUTPUT_SETTINGS, REQUIRED as REQUIRED_EXTENSIONS

ROOT=Path(__file__).resolve().parents[2]
ENTRY='scripts/environments/run_cr12_carrier_transfer.py'
SELF='scripts/environments/supervise_cr12_carrier_transfer.py'
HELPER='scripts/environments/_cr12_carrier_transfer_supervision.py'
REQUIRED={ENTRY,SELF,HELPER}|{'scripts/environments/'+name+'.py' for name in (
    '_cr12_carrier_transfer_contract','_cr12_carrier_transfer_runtime','_cr12_carrier_transfer_scene',
    'supervise_cr12_carrier_poisson_reference','run_cr12_carrier_poisson_reference',
    '_cr12_sequential_legacy_runtime','_cr12_sequential_legacy_contract',
    '_cr12_fabric_off_target_runtime','_cr12_fabric_off_execution_contract',
    '_cr12_fabric_initialization','_cr12_fabric_intervention','_cr12_fabric_intervention_contract',
    '_cr12_carrier_reference_runtime','_cr12_native_time','_cr12_role_aware_closeout',
    '_cr12_owned_process','_cr12_private_user_config','_cr12_policy_startup_recovery',
    '_cr12_mobile_startup_diagnostics','_cr12_mobile_window_observer','_windows_runtime_startup',
    'supervise_cr12_carrier_gc_target_capability','_cr12_carrier_gc_probe',
    '_cr12_carrier_target_probe','run_cr12_carrier_target_capability_probe')}
REQUIRED.add('source/isaaclab/isaaclab/app/app_launcher.py')
NEW_CPU_SOURCES={ENTRY,SELF,HELPER,'scripts/environments/supervise_cr12_carrier_poisson_reference.py'}|{
    'scripts/environments/_cr12_carrier_transfer_'+name+'.py' for name in ('contract','scene','runtime')}
COMMON=('candidate','case_id','run_role','profile','protocol','observation_contract',
    'scene_contract','geometry_contract','backend_contract','limits','startup_recovery',
    'execution_conditions','closeout_policy','helper_images','installed_source_sha256','asset_sha256')


def exact(a,b):
    return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def read_rows(path):
    def reject(value):raise ValueError('Nonfinite JSON '+value)
    return [json.loads(line,parse_constant=reject) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def repository_path(name):
    path=Path(name)
    if path.is_absolute():raise ValueError('Repository evidence must be relative')
    path=(ROOT/path).resolve(strict=True)
    if not path.is_relative_to(ROOT) or 'AgentRead' in path.parts:
        raise ValueError('Evidence escapes the direct repository scope')
    return path


def review_evidence(items):
    if type(items) is not list or not items:raise ValueError('Direct reviewed evidence is required')
    for item in items:
        if not item.get('review') or sha(repository_path(item['path']))!=item.get('sha256'):
            raise ValueError('Source/CPU review evidence changed')


def validate_frozen(frozen,*,index=None):
    """Entry-safe CPU/file gate; the runner additionally checks private config."""
    case=contract.require_case(frozen.get('case_id'))
    actual_index=frozen.get('attempt_index')
    if (frozen.get('candidate')!=contract.CANDIDATE or frozen.get('run_role')!=case
            or type(actual_index) is not int or not 1<=actual_index<=4
            or (index is not None and actual_index!=index) or frozen.get('cpu_checks_passed') is not True):
        raise ValueError('New carrier candidate, role, fresh index or CPU admission differs')
    expected=dict(profile=contract.profile_manifest(),protocol=contract.protocol_manifest(),
        observation_contract=contract.observation_contract(),scene_contract=contract.scene_contract(),
        geometry_contract=contract.geometry_contract(),backend_contract=contract.backend_contract(),
        limits=contract.limits(case),execution_conditions=contract.execution_conditions(),startup_recovery=recovery_manifest())
    for key,value in expected.items():
        if not exact(frozen.get(key),value):raise ValueError('Frozen carrier contract differs: '+key)
    for key in ('capture_plan','native_supplement','diagnostic_contract','r1_attempt','r1_reference',
                'historical_init_reference','initialization_compatibility','init_attempt','init_reference','closeout_recovery'):
        if key in frozen:raise ValueError('Carrier stage A does not accept '+key)
    if frozen.get('diagnostic_environment',{})!={}:raise ValueError('Carrier target is uninstrumented')
    closeout.validate_policy(frozen.get('closeout_policy'),frozen.get('helper_images'))
    for value in frozen['helper_images'].values():
        if sha(value['path'])!=value['sha256']:raise ValueError('Frozen helper image changed')
    reason=frozen.get('recovery_reason') or {}
    if (reason.get('kind') not in ('initial_case','reviewed_engineering_fix')
            or type(reason.get('previous_attempt')) is not int or reason['previous_attempt']!=actual_index-1):
        raise ValueError('Only first A or an evidence-based engineering repair is admitted')
    for key in ('purpose','change','falsifier','semantic_impact'):
        if type(reason.get(key)) is not str or not reason[key].strip():raise ValueError('Missing recovery '+key)
    review_evidence(reason.get('previous_evidence'))
    if not REQUIRED<=set(frozen.get('direct_input_sha256') or {}):raise ValueError('Direct carrier dependencies are not frozen')
    for key in ('direct_input_sha256','installed_source_sha256','cpu_evidence_sha256'):
        values=frozen.get(key)
        if type(values) is not dict or not values:raise ValueError('Missing '+key)
        for name,digest in values.items():
            path=Path(name) if key=='installed_source_sha256' else repository_path(name)
            if key=='installed_source_sha256' and not path.is_absolute():raise ValueError('Installed source requires absolute path')
            if sha(path)!=digest:raise ValueError('Frozen input changed: '+name)
    for name,digest in frozen.get('asset_sha256',{}).items():
        path=Path(name)
        if sha(path if path.is_absolute() else repository_path(name))!=digest:raise ValueError('Asset changed: '+name)
    covered=set()
    for name in frozen['cpu_evidence_sha256']:
        if Path(name).suffix!='.json':continue
        report=read_json(repository_path(name))
        if (report.get('status')!='PASS' or report.get('errors')!=[] or report.get('failures')!=[]
                or report.get('source_hashes_unchanged',report.get('source_bytes_unchanged_during_check')) is not True):
            raise ValueError('CPU report is not a source-stable pass')
        for source,digest in report['source_sha256'].items():
            path=Path(source);path=path if path.is_absolute() else repository_path(source)
            relative=path.resolve().relative_to(ROOT).as_posix()
            if sha(path)!=digest or frozen['direct_input_sha256'].get(relative)!=digest:
                raise ValueError('CPU source ownership differs from direct frozen input: '+relative)
            covered.add(relative)
    if not NEW_CPU_SOURCES<=covered:raise ValueError('New entry/runtime/scene/supervision lacks source-bound CPU coverage')
    return True


def same_execution(left,right):
    return all(exact(left.get(key),right.get(key)) for key in COMMON+('direct_input_sha256',))


def admit_case(index,frozen,state,*,shared):
    if index!=len(state)+1 or any(row['events'][-1]!='completed' for row in state.values()):
        raise ValueError('A fresh contiguous App reservation is required')
    if index>4 or shared.cumulative_tree_seconds(state)>=3600:raise ValueError('Carrier milestone budget exhausted')
    reason=frozen['recovery_reason']
    if not state:
        if reason['kind']!='initial_case':raise ValueError('First carrier App must be stage A')
        return
    prior=shared.attempt_path(index-1)
    previous,outer=read_json(prior/'preflight.json'),read_json(prior/'supervisor_result.json')
    reconciled=shared.reconcile_attempt(index-1)
    if (outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids')!=[]
            or reconciled.get('minimal_carrier_qualification') is True
            or reconciled.get('milestone_stop_required') is not False):
        raise ValueError('Prior closure, a valid mechanism stop, or completed A prohibits another A')
    if reason['kind']!='reviewed_engineering_fix':raise ValueError('No unchanged or statistical retry is admitted')
    if any(not exact(previous.get(key),frozen.get(key)) for key in COMMON):
        raise ValueError('Engineering repair changed the frozen physical or resource contract')
    before,after=previous['direct_input_sha256'],frozen['direct_input_sha256']
    changed=sorted(name for name in before.keys()|after.keys() if before.get(name)!=after.get(name))
    review=reason.get('repair') or {}
    if (not changed or review.get('changed_paths')!=changed
            or review.get('reference_sha256')!={p:before.get(p) for p in changed}
            or review.get('current_sha256')!={p:after.get(p) for p in changed}
            or review.get('physical_contract_unchanged') is not True):
        raise ValueError('Engineering repair must bind its exact source delta and unchanged physics')
    review_evidence(review.get('evidence'))


def vector(value,width):
    if (type(value) is not list or len(value)!=width
            or any(type(v) not in (int,float) or not math.isfinite(v) for v in value)):
        raise ValueError('Invalid finite native vector')
    return value


def packet(value,width,*,dtype='float32'):
    values,meta=value['values'],value['descriptor']
    if (type(values) is not list or len(values)!=1 or meta.get('shape')!=[1,width]
            or meta.get('dtype')!=dtype or meta.get('device')!='cpu' or meta.get('contiguous') is not True):
        raise ValueError('Native packet is not a contiguous CPU NumPy float32 row')
    return vector(values[0],width)


def pose_error(a,b):
    vector(a,7);vector(list(b) if type(b) is tuple else b,7)
    for p in (a,b):
        if abs(sum(x*x for x in p[3:])-1.)>1e-5:raise ValueError('Invalid native quaternion')
    distance=math.sqrt(sum((x-y)**2 for x,y in zip(a[:3],b[:3])))
    dot=abs(sum(x*y for x,y in zip(a[3:],b[3:])))
    return distance,2*math.acos(min(1.,max(-1.,dot)))


def match_pose(a,b):
    distance,angle=pose_error(a,b)
    return distance<=contract.POSITION_TOLERANCE_M and angle<=contract.ROTATION_TOLERANCE_RAD


def clock_valid(stamp):
    if (stamp.get('phase') not in ('OUTSIDE_STEP','BETWEEN_PRE_AND_POST') or stamp.get('play_generation')!=1
            or stamp.get('scene')!=contract.SCENE_PATH or stamp.get('pending')!=(0 if stamp['phase']=='OUTSIDE_STEP' else 1)
            or any(type(stamp.get(key)) is not int or stamp[key]<0 for key in ('pre_count','post_count'))
            or stamp['pre_count']-stamp['post_count']!=stamp['pending']
            or type(stamp.get('dt_s')) not in (int,float) or abs(stamp['dt_s']-contract.H)>contract.TIME_TOLERANCE_S):
        raise ValueError('Carrier clock, phase, generation or interval differs')


def raw_checks(entry,attempt,*,shared):
    result=dict(complete=False,errors=[],valid_failure_prefix=False)
    try:
        rows=read_rows(Path(attempt)/'probe_trace.jsonl')
        if [r.get('journal_sequence') for r in rows]!=list(range(1,len(rows)+1)):raise ValueError('Journal sequence incomplete')
        def many(name):return [r for r in rows if r.get('event')==name]
        def one(name):
            values=many(name)
            if len(values)!=1:raise ValueError('Expected one '+name)
            return values[0]
        runtime,sealed=entry['runtime'],entry['sealed_probe']
        native_rows=[r for r in rows if 'guard_schema' in r]
        if not native_rows or any(r.get('case_id')!=contract.MINIMAL_RIGID or r.get('profile')!=contract.CANDIDATE
                or r.get('source_case_id')!=contract.MINIMAL_RIGID for r in native_rows):
            raise ValueError('Runtime records are not the independent carrier candidate')
        create,tensor,view,identity,boundary=(one(name) for name in ('simulation_view_create_attempt',
            'source_tensor_start_return','view_ready','initialization_view_identity','initialization_boundary'))
        init_endpoint,end_endpoint=(one(name) for name in ('initialization_endpoint_state','execution_endpoint_state'))
        actuals=many('actual_read');callbacks=[r for r in actuals if r.get('phase')=='callback_pre_write']
        immediates=[r for r in actuals if r.get('phase')=='target_immediate']
        before,returns,intervals=many('target_before'),many('target_return'),many('interval_evidence')
        if (len(callbacks)!=6 or len(immediates)!=3 or len(before)!=3 or len(returns)!=3 or len(intervals)!=5
                or len(actuals)!=9 or many('failure') or len(many('play_armed'))!=1):
            raise ValueError('Missing three targets, three responses, two holds or fresh initial read')
        stage=callbacks[0]['actual']['identity'];stamp=callbacks[0]['actual']['clock'];identity=identity['evidence']
        if (create.get('source_frontend')!='numpy' or create.get('selected_frontend')!='numpy'
                or tensor.get('source_calls')!=dict(create=1,tensor_start=1,target=0)
                or tensor.get('before_clock')!=tensor.get('after_clock')
                or any(stage.get(k) is None for k in ('stage','stage_id','scene','generation'))
                or stage.get('scene')!=contract.SCENE_PATH or stage.get('generation')!=1
                or not exact(identity.get('stage_identity'),stage)
                or identity.get('prim_paths')!=[contract.BODY_PATH] or identity.get('frontend')!='FrontendNumpy'
                or identity.get('backend_ordinal')!=-1 or identity.get('count')!=1 or identity.get('max_shapes')!=1
                or identity.get('valid') is not True or not exact(runtime.get('initialization_view_identity'),identity)
                or not exact(runtime.get('view_evidence'),view['evidence']) or not exact(boundary['view_evidence'],view['evidence'])):
            raise ValueError('Fresh independent NumPy carrier view was not established')
        if not (create['journal_sequence']<tensor['journal_sequence']<view['journal_sequence']<callbacks[0]['journal_sequence']
                <init_endpoint['journal_sequence']<boundary['journal_sequence']<before[0]['journal_sequence']):
            raise ValueError('Native initialization did not precede the first target')
        parameters=many('native_parameter')
        expected_parameters=dict(get_masses=[1.],get_coms=list(contract.COM),
            get_inertias=[.01,0.,0.,0.,.01,0.,0.,0.,.01])
        if len(parameters)!=3:raise ValueError('Missing native parameter packets')
        for getter,expected in expected_parameters.items():
            matched=[r for r in parameters if r.get('getter')==getter]
            if len(matched)!=1:raise ValueError('Missing native '+getter)
            row=matched[0];value=packet(row['packet'],len(expected))
            if (any(abs(a-b)>1e-6 for a,b in zip(value,expected)) or row['before_clock']!=stamp or row['after_clock']!=stamp
                    or not exact(row['identity'],stage) or not exact(row['packet'],runtime['native_parameter_packets'][getter])
                    or not exact(row['packet'],sealed['native_parameter_packets'][getter])):
                raise ValueError('Native mass/COM/inertia, clock or durable projection differs')
        for row in actuals:
            sample=row['actual'];clock_valid(sample['clock'])
            if (sample.get('source')!='native_rigid_body_view' or sample.get('body_path')!=contract.BODY_PATH
                    or sample.get('frame')!='world' or sample.get('meters_per_stage_unit')!=1.
                    or sample['clock']!=sample.get('after_clock') or not exact(sample.get('identity'),stage)):
                raise ValueError('Actual getter source, metres, identity or clock differs')
            for field,meta,width in (('pose_xyzw','pose',7),('raw_twist','twist',6)):
                packet(dict(values=[sample[field]],descriptor=sample['metadata'][meta]),width)
        if not match_pose(callbacks[0]['actual']['pose_xyzw'],contract.INITIAL_POSE):raise ValueError('Actual B0 differs')
        if not exact(boundary['actual'],callbacks[0]['actual']):raise ValueError('Initialization boundary projection differs')
        for i,(b,r,im) in enumerate(zip(before,returns,immediates),1):
            target=[contract.target_pose(i)]
            for key in ('source_input','submitted_input'):
                p=b[key];meta=p['metadata']
                if (p['target']!=target or p['indices']!=[0] or meta['target']['shape']!=[1,7]
                        or meta['target']['dtype']!='float32' or meta['indices']['shape']!=[1]
                        or meta['indices']['dtype']!='uint32' or any(meta[k].get('device')!='cpu'
                            or meta[k].get('contiguous') is not True for k in ('target','indices'))):
                    raise ValueError('Source/submitted target buffer or index differs')
            current=callbacks[i-1]
            if (b.get('callback')!=i or r.get('callback')!=i or r.get('returned') is False
                    or not current['journal_sequence']<b['journal_sequence']<r['journal_sequence']<im['journal_sequence']
                    or b['clock']!=r['before_clock'] or r['before_clock']!=r['after_clock']
                    or b['clock']!=current['actual']['clock'] or not exact(b['pre_actual'],current['actual'])
                    or not match_pose(im['actual']['pose_xyzw'],current['actual']['pose_xyzw'])):
                raise ValueError('Target return/clock/order or immediate non-teleport evidence differs')
        for i,(previous,current,row) in enumerate(zip(callbacks,callbacks[1:],intervals),2):
            p,c=previous['actual'],current['actual'];expected=contract.target_pose(min(i-1,3))
            reference=contract.INITIAL_BUFFER_POSE if i==2 else contract.target_pose(min(i-2,3))
            if (row.get('callback')!=i or row.get('velocity_phase')!='UNKNOWN'
                    or row['previous_clock']!=p['clock'] or row['observed_clock']!=c['clock']
                    or row['observed_pose_xyzw']!=c['pose_xyzw'] or row['submitted_target_xyzw']!=expected
                    or row['raw_native_twist']!=c['raw_twist'] or not match_pose(c['pose_xyzw'],expected)
                    or any(c['clock'][k]!=p['clock'][k]+1 for k in ('pre_count','post_count'))
                    or c['clock']['phase']!=p['clock']['phase']
                    or abs(c['clock']['completed_time_s']-p['clock']['completed_time_s']-contract.H)>contract.TIME_TOLERANCE_S):
                raise ValueError('Next-callback response or unchanged hold is not established')
            if i<=4 and match_pose(c['pose_xyzw'],p['pose_xyzw']):raise ValueError('Target response is not distinguishable')
            for key,expected_vector in (('fd_linear_mps',[(b-a)/contract.H for a,b in zip(p['pose_xyzw'][:3],c['pose_xyzw'][:3])]),
                    ('reference_linear_mps',[(b-a)/contract.H for a,b in zip(reference[:3],expected[:3])]),
                    ('pose_error_stage_rad',list(pose_error(c['pose_xyzw'],expected)))):
                if any(abs(a-b)>1e-10 for a,b in zip(vector(row[key],len(expected_vector)),expected_vector)):
                    raise ValueError('Saved physical diagnostic does not reproduce: '+key)
        seal=one('probe_sealed');disk=read_json(Path(attempt)/'probe_result.json');disk=disk.get('probe',disk)
        if not exact(seal['probe'],sealed) or not exact(disk,sealed):raise ValueError('Durable seal projection differs')
        if not callbacks[-1]['journal_sequence']<end_endpoint['journal_sequence']<seal['journal_sequence']:
            raise ValueError('Execution endpoint did not precede the seal')
        for summary in (runtime,sealed):
            if (summary.get('status')!=contract.PASS or summary.get('first_failure') is not None
                    or not exact(summary.get('transfer_contract'),contract.protocol_manifest())
                    or any(not exact(summary.get(key),callbacks[-1]['actual']) for key in ('last_observed','last_accepted'))
                    or summary.get('observed_phase')!=callbacks[-1]['actual']['clock']['phase']):
                raise ValueError('Final physical summary does not match last actual native evidence')
        snapshots=entry['fabric_intervention']['snapshots']
        for row,field,phase in ((init_endpoint,'endpoint_state_evidence','initialization_endpoint'),
                              (end_endpoint,'execution_endpoint_state_evidence','execution_endpoint')):
            if (not exact(row['evidence'],runtime.get(field)) or not exact(row['evidence'],snapshots.get(phase))):
                raise ValueError('Actual endpoint state projection differs')
        pre=post=0
        for row in rows:
            if row.get('event') not in ('physics_pre','physics_post'):continue
            if row['event']=='physics_pre':
                if pre!=post:raise ValueError('Repeated unpaired pre')
                pre+=1
            else:
                if pre!=post+1:raise ValueError('Post without its pre')
                post+=1
            stamp=row['clock']
            if (stamp['pre_count']!=pre or stamp['post_count']!=post or stamp['pending']!=pre-post
                    or stamp['play_generation']!=1 or abs(stamp['dt_s']-contract.H)>contract.TIME_TOLERANCE_S):
                raise ValueError('Physics journal is inconsistent')
        physics=runtime['physics']
        if pre!=physics['started'] or post!=physics['completed']:raise ValueError('Final physics differs from raw')
        serial=shared.sequential_record_checks(entry,attempt,interval_contract=contract.protocol_manifest())
        result['sequential_legacy']=serial
        if not serial['complete']:raise ValueError('Sequential ownership/STOPPED context not established: '+str(serial['errors']))
        result.update(complete=True,callbacks=6,targets=3,responses=3,holds=2,intervals=5,
            legacy_phase=callbacks[0]['actual']['clock']['phase'],native_initialization=True,
            journal_physics=dict(started=pre,completed=post,pending=pre-post),journal_rows=len(rows))
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:result['errors'].append(repr(exc))
    return result


def scene_checks(entry,attempt,*,require_execution_endpoint=True):
    result=dict(complete=False,errors=[])
    try:
        config=entry['carrier_configuration']
        if (config.get('schema')!='cr12_carrier_transfer_scene_readback_v1'
                or not exact(config.get('observed'),contract.scene_contract())
                or config.get('admission_problems')!=[] or not config.get('evidence')):
            raise ValueError('Actual metre/120Hz/GPU/kinematic collision scene not admitted')
        geometry=scene.validate_geometry(config['evidence']['geometry'])
        raw_settings=config['evidence']['raw_settings']
        if (geometry['status']!='PASS' or not exact(geometry,config['evidence']['geometry_admission'])
                or raw_settings.get('gpu_override') not in (-1,1) or raw_settings.get('tensors_enabled') is not True
                or raw_settings.get('suppress_readback') is not False
                or raw_settings['output_settings'].get('/physics/updateToUsd') is not True
                or raw_settings['output_settings'].get('/physics/updateVelocitiesToUsd') is not False):
            raise ValueError('Actual geometry or effective backend/readback admission differs')
        rows=read_rows(Path(attempt)/'probe_trace.jsonl')
        configs=[r for r in rows if r.get('event')=='carrier_scene_configuration']
        if len(configs)!=1 or not exact(configs[0].get('configuration'),config):raise ValueError('Durable actual scene projection differs')
        intervention=entry['fabric_intervention'];snapshots=intervention['snapshots']
        if (intervention.get('required_enabled') is not False or intervention.get('dependencies_isolated') is not True
                or intervention.get('intervention_applied') is not True or intervention.get('event_capture_errors')!=[]):
            raise ValueError('Fabric intervention isolation not established')
        baseline=snapshots['before_intervention'];preplay=snapshots['pre_play']
        endpoints=('initialization_endpoint','execution_endpoint') if require_execution_endpoint else ('initialization_endpoint',)
        for phase in ('after_intervention','after_stage','pre_play')+endpoints:
            value=snapshots[phase]
            if (value.get('fabric_enabled') is not False or not exact(value['critical_extensions'],baseline['critical_extensions'])
                    or any(value['critical_extensions'].get(key) is not True for key in REQUIRED_EXTENSIONS)):
                raise ValueError('Fabric/dependency state changed at '+phase)
        for phase in endpoints:
            for key in OUTPUT_SETTINGS:
                if key not in preplay['output_settings'] or not exact(preplay['output_settings'][key],snapshots[phase]['output_settings'].get(key)):
                    raise ValueError('Physics/output setting changed after PLAY: '+key)
            attributes=config['evidence']['geometry']['objects'][contract.SCENE_PATH]['attributes']
            actual=snapshots[phase]['current_scene_attributes']
            keys=('physxScene:enableGPUDynamics','physxScene:broadphaseType','physxScene:solverType',
                'physxScene:timeStepsPerSecond','physxScene:updateType','physxScene:enableExternalForcesEveryIteration')
            if set(actual)!=set(keys) or any(not exact(actual[key],attributes[key]) for key in keys):
                raise ValueError('Actual scene attributes changed at '+phase)
        result['complete']=True
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:result['errors'].append(repr(exc))
    return result


def failure_prefix_checks(entry,attempt,*,shared):
    """A negative needs a legal, durable owner and an actual carrier observation."""
    result=dict(complete=False,errors=[])
    runtime=entry.get('runtime') or {};failure=runtime.get('first_failure') or {}
    if failure.get('category') not in ('TARGET_POSE_RESPONSE_MISMATCH','TARGET_API_REJECTED'):
        return dict(complete=False,reason='NOT_A_TARGET_MECHANISM_FAILURE')
    try:
        serial=shared.sequential_record_checks(entry,attempt,require_complete=False,interval_contract=contract.protocol_manifest())
        if not serial['complete']:raise ValueError('Invalid paired owner failure prefix')
        if not scene_checks(entry,attempt,require_execution_endpoint=False)['complete']:raise ValueError('Initial scene not established')
        rows=read_rows(Path(attempt)/'probe_trace.jsonl')
        def selected(name):return [r for r in rows if r.get('event')==name]
        boundaries=selected('initialization_boundary');views=selected('initialization_view_identity');creates=selected('simulation_view_create_attempt')
        if len(boundaries)!=1 or len(views)!=1 or len(creates)!=1:raise ValueError('Fresh initial carrier identity is missing')
        boundary=boundaries[0];view=views[0]['evidence'];initial=boundary['actual'];clock_valid(initial['clock'])
        if (creates[0].get('source_frontend')!='numpy' or creates[0].get('selected_frontend')!='numpy'
                or view.get('count')!=1 or view.get('max_shapes')!=1 or view.get('backend_ordinal')!=-1
                or view.get('frontend')!='FrontendNumpy' or view.get('valid') is not True or view.get('prim_paths')!=[contract.BODY_PATH]
                or not exact(view,runtime.get('initialization_view_identity')) or initial['clock']!=initial['after_clock']
                or initial.get('source')!='native_rigid_body_view' or initial.get('body_path')!=contract.BODY_PATH
                or initial.get('meters_per_stage_unit')!=1. or not match_pose(initial['pose_xyzw'],contract.INITIAL_POSE)
                or runtime.get('source_tensor_start_returned') is not True or runtime.get('simulation_view_creations')!=1
                or runtime.get('initialization_boundary_reached') is not True):
            raise ValueError('Failure lacks actual fresh CPU NumPy carrier initialization')
        expected=contract.parameter_contract()
        for getter,key,width in (('get_masses','masses',1),('get_coms','coms',7),('get_inertias','inertias',9)):
            found=[r for r in selected('native_parameter') if r.get('getter')==getter]
            if len(found)!=1:raise ValueError('Failure lacks parameter evidence')
            row=found[0];values=packet(row['packet'],width)
            if (any(abs(a-b)>1e-6 for a,b in zip(values,expected[key][0])) or row['before_clock']!=initial['clock']
                    or row['after_clock']!=initial['clock'] or row['identity']!=initial['identity']
                    or not exact(row['packet'],runtime['native_parameter_packets'][getter])):
                raise ValueError('Failure parameter source, identity or clock is invalid')
        before=selected('target_before')
        if not before or len(before)>3 or runtime.get('target_attempts')!=len(before):raise ValueError('No actual target attempt')
        for index,row in enumerate(before,1):
            for key in ('source_input','submitted_input'):
                p=row[key]
                if (p['target']!=[contract.target_pose(index)] or p['indices']!=[0]
                        or p['metadata']['target']['dtype']!='float32' or p['metadata']['indices']['dtype']!='uint32'
                        or any(p['metadata'][key]['device']!='cpu' for key in ('target','indices'))):
                    raise ValueError('Failure target buffer differs')
            clock_valid(row['clock'])
            if row.get('callback')!=index or not boundary['journal_sequence']<row['journal_sequence']:
                raise ValueError('Failure attempt order differs')
        actuals=selected('actual_read');last=actuals[-1]['actual'];clock_valid(last['clock'])
        if (not exact(last,runtime.get('last_observed')) or last['clock']!=last['after_clock']
                or last.get('source')!='native_rigid_body_view' or last.get('body_path')!=contract.BODY_PATH
                or last.get('meters_per_stage_unit')!=1. or last.get('identity')!=initial['identity']):
            raise ValueError('Failure last actual source/identity is invalid')
        packet(dict(values=[last['pose_xyzw']],descriptor=last['metadata']['pose']),7)
        packet(dict(values=[last['raw_twist']],descriptor=last['metadata']['twist']),6)
        if failure['category']=='TARGET_API_REJECTED':
            rejected=selected('target_exception')+[r for r in selected('target_return') if r.get('returned') is False]
            if len(rejected)!=1 or rejected[0]['callback']!=len(before) or rejected[0]['before_clock']!=rejected[0]['after_clock']:
                raise ValueError('API rejection lacks exact actual target call evidence')
        else:
            intervals=selected('interval_evidence')
            if actuals[-1]['phase']=='target_immediate':
                expected_pose=before[-1]['pre_actual']['pose_xyzw']
            else:
                if not intervals or intervals[-1]['observed_clock']!=last['clock'] or intervals[-1]['observed_pose_xyzw']!=last['pose_xyzw']:
                    raise ValueError('Response failure lacks durable interval sample')
                expected_pose=contract.target_pose(min(intervals[-1]['callback']-1,3))
            if match_pose(last['pose_xyzw'],expected_pose):raise ValueError('Saved sample does not substantiate pose mismatch')
        result.update(complete=True,category=failure['category'],serial=serial)
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:result['errors'].append(repr(exc))
    return result


def completion_checks(entry,outer,attempt,*,shared):
    frozen=read_json(Path(attempt)/'preflight.json');runtime=entry.get('runtime') or {};p=runtime.get('physics') or {}
    raw=raw_checks(entry,attempt,shared=shared);scene=scene_checks(entry,attempt)
    prefix=failure_prefix_checks(entry,attempt,shared=shared)
    raw.update(failure_prefix=prefix,valid_failure_prefix=prefix['complete'])
    native=shared.execution_native_audit(entry,outer,frozen)
    fields=('started','completed','pending','initialization_completed','measurement_completed','drain_completed','total_completed')
    counts=(all(type(p.get(k)) is int and p[k]>=0 for k in fields)
        and p.get('initialization_completed',99)<=4 and p.get('measurement_completed')==5 and p.get('drain_completed',99)<=4
        and p.get('total_completed',99)<=13 and p.get('pending')==0
        and p.get('started')==p.get('completed')==p.get('total_completed')
        and p.get('total_completed')==sum(p.get(k,99) for k in fields[3:6]))
    expected=dict(protocol_callbacks=6,target_attempts=3,target_returns=3,responses=3,holds=2,measured_intervals=5,simulation_view_creations=1)
    bounds=all(type(entry.get(k)) in (int,float) and math.isfinite(entry[k]) and 0<=entry[k]<=limit for k,limit in
        (('stage_outer_updates',120),('playing_outer_updates',60),('stage_elapsed_s',120),('playing_elapsed_s',30)))
    checks=dict(candidate_identity=(entry.get('candidate')==contract.CANDIDATE and entry.get('case_id')==contract.MINIMAL_RIGID
        and entry.get('run_role')==outer.get('run_role')==contract.MINIMAL_RIGID and entry.get('carrier_transfer_milestone') is True
        and entry.get('original_r1_qualification') is False and entry.get('original_d1_qualification') is False
        and exact(entry.get('profile'),contract.profile_manifest()) and exact(entry.get('protocol'),contract.protocol_manifest())),
        independent_actual_scene=scene['complete'],raw_native_protocol=raw['complete'],native_uninstrumented_clean=native['clean'],
        complete_fresh_initialization=(runtime.get('initialization_boundary_reached') is True
            and runtime.get('native_parameters_complete') is True and runtime.get('source_tensor_start_returned') is True),
        exact_protocol_counts=(all(type(runtime.get(k)) is int and runtime[k]==v for k,v in expected.items())
            and runtime.get('source_calls')==dict(create=1,tensor_start=1,target=3) and runtime.get('target_gate_closed') is True
            and runtime.get('phase_contract_observed') is True and runtime.get('execution_endpoint_checked') is True),
        bounded_physics=counts and bounds,
        unchanged_scope=(entry.get('lab_reset_calls')==0 and entry.get('explicit_simulate_fetch_render_calls')==0
            and entry.get('business_transitions')==0 and entry.get('no_cr12') is True),
        stop_and_recording=(entry.get('simulation_stop_requested') is True and entry.get('simulation_stop_returned') is True
            and entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True
            and runtime.get('secondary_errors')==[] and outer.get('supervisor_errors')==[]),
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result',{}).get('status')=='PASS')
    try:roles=read_rows(Path(attempt)/'process_roles.jsonl')
    except (OSError,ValueError):roles=[]
    facts=closeout.summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=all(checks.values()))
    raw['scene']=scene
    return dict(checks=checks,protocol_records=raw,native_capture_audit=native,role_aware_closeout=facts,
        old_all_process_natural_exit=outer.get('process_exit_pass') is True)


def outcome(entry,outer):
    passed=outer.get('advance_allowed') is True
    failure=(entry.get('runtime') or {}).get('first_failure') or {}
    # A valid negative is reviewed from the paired prefix; incomplete engineering
    # records never silently become a scientific claim or authorization to retry.
    valid_failure=(outer.get('transfer_validation') or {}).get('valid_failure_prefix') is True
    physical=valid_failure and failure.get('category') in ('TARGET_POSE_RESPONSE_MISMATCH','TARGET_API_REJECTED')
    unresolved=outer.get('all_owned_processes_exited') is not True
    stop=physical or unresolved
    return dict(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state='A_COMPLETE_B_CONDITIONAL' if passed else 'MILESTONE_STOP' if stop else 'RECOVERY_PENDING',
        milestone_reason='mounted_backend_requires_independent_admission' if passed else
            'valid_carrier_mechanism_failure' if physical else 'owned_remainder_unresolved' if unresolved else 'reviewed_engineering_repair_only',
        milestone_stop_required=stop,init_qualification=False,target_pose_protocol_qualification=passed,
        minimal_carrier_qualification=passed,mounted_backend_admission='NOT_IMPLEMENTED_NOT_ADMITTED',
        conditional_control_status='ONE_INFORMATION_GAIN_CONTROL_REQUIRES_NEW_REVIEWED_ADMISSION' if physical else 'NOT_REQUESTED_NOT_ADMITTED',
        original_r1_qualified=False,d1_qualified=False,original_r1_qualification=False,original_d1_qualification=False,
        physical_target_failure=physical,cr12_full_transport_qualified=False)

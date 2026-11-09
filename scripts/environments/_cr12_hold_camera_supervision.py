"""Independent copied-source, one-request Camera and artifact review.

The existing numerical reviewer hydrates the journal once. This module adds
the explicit dynamic phases, named endpoints and actual Camera evidence; no
simulator methods or control writes are available here.
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
import numpy as np
import _cr12_hold_camera_profile as contract
import _cr12_arm_positioning_supervision as arm
import _cr12_task_station_planar_supervision as planar
from _cr12_single_view_capture import check_arrived_hold,CaptureRequestError

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_hold_camera.py'
SELF='scripts/environments/supervise_cr12_hold_camera.py'
HELPER='scripts/environments/_cr12_hold_camera_supervision.py'
NEW_CPU_SOURCES=set(arm.NEW_CPU_SOURCES)|{ENTRY,SELF,HELPER}
NEW_CPU_SOURCES|={'scripts/environments/'+n+'.py' for n in (
    '_cr12_hold_camera_profile','_cr12_hold_camera_runtime','_cr12_camera_capture','_cr12_camera_mount',
    '_cr12_single_view_capture','_cr12_compact_evidence','_cr12_task_station_planar_contract',
    '_cr12_task_station_planar_supervision','_cr12_role_aware_closeout',
    'supervise_cr12_carrier_poisson_reference','run_cr12_carrier_transfer')}
NEW_CPU_SOURCES|={'source/isaaclab_tasks/test/test_cr12_hold_camera_'+n+'.py'
    for n in ('registration','supervision','runtime','session','capture')}
NEW_CPU_SOURCES|={'source/isaaclab_tasks/test/test_cr12_camera_mount.py',
    'source/isaaclab_tasks/test/test_cr12_camera_capture.py'}
REQUIRED=arm.REQUIRED|NEW_CPU_SOURCES
COMMON=tuple(k for k in arm.COMMON if k not in ('prior_sleep_off_reference','arm_design_reference'))+(
    'prior_arm_reference','prior_arm_offline_review_reference','hold_camera_design_reference')
PRIOR=ROOT/'logs/scan_assignment/20261025_cr12_arm_positioning/attempt_01'
REFERENCE_FILES=frozenset(('preflight.json','result.json','supervisor_result.json'))
OFFLINE_REVIEW=ROOT/'logs/scan_assignment/20261025_cr12_arm_positioning/repro/offline_review_02.json'
DESIGN=ROOT/'logs/scan_assignment/20261025_cr12_hold_camera_plan/repro'
DESIGN_FILES=frozenset(('terminal_cache.json','terminal_hold_cpu.py','terminal_hold_cpu.json',
    'lifecycle_cpu.py','lifecycle_cpu.json','render_schedule_cpu.py','render_schedule_cpu.json',
    'camera_config_cpu.py','camera_config_cpu.json','installed_read_sources.json','repo_read_sources.json'))
FIRST_REASON='bounded_post_positioning_hold_camera'
require,exact,events=arm.require,arm.exact,arm.events


def read_prior(frozen):
    for field,folder,names in (('prior_arm_reference',PRIOR,REFERENCE_FILES),
            ('hold_camera_design_reference',DESIGN,DESIGN_FILES)):
        refs=frozen.get(field) or {}
        require(set(refs)==names,'Exact accepted direct bindings required: '+field)
        for name,digest in refs.items():require(planar.sha(folder/name)==digest,'Accepted evidence changed: '+name)
    reference=frozen.get('prior_arm_offline_review_reference') or {}
    require(reference==dict(path=OFFLINE_REVIEW.relative_to(ROOT).as_posix(),sha256=planar.sha(OFFLINE_REVIEW)),
        'Accepted separate offline positioning review binding differs')
    old=planar.read_json(PRIOR/'supervisor_result.json');accepted=planar.read_json(OFFLINE_REVIEW)
    raw=accepted['review']['protocol_records']
    require(old['candidate']==arm.contract.CANDIDATE and accepted['status']=='REVIEW_COMPLETE'
        and accepted['original_artifacts_unchanged'] is True
        and accepted['apps_created']==accepted['physics_steps']==accepted['native_operations']==0
        and accepted['runtime_reexecuted'] is False and raw['errors']==[]
        and raw['complete'] is True and raw['protocol_complete'] is True
        and raw['arm_positioning']['positioned'] is True
        and raw['arm_positioning']['independently_verified'] is True
        and raw['prefix_verification']['identity']['profile']==arm.contract.CANDIDATE,
        'Accepted actual positioning evidence differs')
    for name in REFERENCE_FILES:
        path=(PRIOR/name).relative_to(ROOT).as_posix()
        require(accepted['original_artifact_sha256'][path]==frozen['prior_arm_reference'][name],
            'Accepted offline review does not bind the preserved original artifact: '+name)
    return True


def validate_frozen(frozen,*,index=None):
    return planar.drive.validate_frozen(frozen,index=index,candidate_contract=contract,
        required_sources=REQUIRED,cpu_sources=NEW_CPU_SOURCES,reference_validator=read_prior,first_reason=FIRST_REASON)
def same_execution(left,right):return planar.drive.same_execution(left,right,common_keys=COMMON)
def admit_case(index,frozen,state,*,shared):
    if index==2 and frozen.get('recovery_reason',{}).get('initialization_scheduler_audit') is not None:
        return admit_initialization_scheduler_repair(index,frozen,state,shared=shared)
    return planar.drive.admit_case(index,frozen,state,shared=shared,candidate_contract=contract,
        common_keys=COMMON,reference_validator=read_prior,first_reason=FIRST_REASON)
def interval_contract(callbacks=None):return planar.interval_contract(callbacks,candidate_contract=contract)
def hydrate(entry,attempt):return planar.hydrate(entry,attempt,candidate_contract=contract)
def completion_checks(entry,outer,attempt,*,shared):
    return planar.completion_checks(entry,outer,attempt,shared=shared,candidate_contract=contract,
        reference_validator=read_prior,raw_reviewer=raw_checks)


def validate_scheduler_diagnosis(diagnosis,entry,outer):
    """Recognize this uninitialized Camera scheduling failure, not a timeout class."""
    d=diagnosis;require(d.get('schema')=='cr12_hold_camera_scheduler_diagnosis_v1'
        and d.get('attempt')==1 and d.get('candidate')==contract.CANDIDATE,
        'Wrong bounded scheduler diagnosis identity')
    runtime=entry['runtime'];camera=runtime['hold_camera'];first=runtime['first_failure'];ev=d['events']
    require(first['where']=='camera_main_invalid_execution' and first['category']=='CAMERA_INITIALIZATION_TIMEOUT'
        and first['type']=='CaptureRequestError' and exact(first,d['first_failure'])
        and exact(runtime['first_execution_failure'],d['first_execution_failure'])
        and runtime['actual_arm_enable'] is False and runtime['camera_requests']==0
        and camera['camera_initialized'] is False and camera['begin_attempted'] is False
        and camera['request'] is None and camera['on'] is None and camera['artifact'] is None,
        'Recovery evidence is not the observed pre-initialization scheduling failure')
    lifecycle=d['camera_lifecycle']
    require(lifecycle['initialize_calls']==lifecycle['begin_calls']==0 and d['camera_request_count']==0
        and d['arm_transferred'] is False,'Camera or active arm authority already used')
    names=('owner120_exit','owner121_entry','main_failure','seal','postseal_guard_failure','owner121_exit')
    seq=[ev[n]['journal_sequence'] for n in names]
    require(seq==sorted(set(seq)) and ev['owner120_exit']['clock']['post_count']==120
        and all(ev[n]['clock']['post_count']==121 for n in ('owner121_entry','main_failure','owner121_exit'))
        and ev['owner121_entry']['owner_token']==ev['owner121_exit']['owner_token']==121
        and ev['owner121_entry']['python_thread_id']==ev['owner121_exit']['python_thread_id']
        and ev['main_failure']['failure']==camera['first_failure'],
        'Actual same-boundary owner/main interleaving is not established')
    guard=ev['postseal_guard_failure']
    require(guard['where']=='sequential_legacy_callback' and guard['category']=='OBSERVATION_CONTRACT_NOT_ESTABLISHED'
        and guard['message']=='Sequential ownership failure has closed the target gate'
        and runtime['sample_coverage']['durable']==runtime['sample_coverage']['complete']==120
        and runtime['sample_coverage']['partial']==0 and runtime['sample_coverage']['last_clock'][0]==120,
        'Failure includes a different native source/physical condition')
    require(outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids']==[]
        and outer['owned_process_identities_complete'] is True and not outer['forced_termination_any']
        and not outer['force_requested_any'] and not outer['native_fault_evidence']
        and d['original_compact_verification']['verified'] is True
        and exact(d['preserved_original_review_errors'],outer['transfer_validation']['errors']),
        'Original integrity or natural owned closeout is unresolved')
    return dict(verified=True,scope='EXACT_ATTEMPT_01_SCHEDULER_REPAIR_ONLY',
        original_milestone_stop_preserved=outer['milestone_stop_required'],
        original_errors_preserved=copy.deepcopy(outer['transfer_validation']['errors']),
        ordinary_initialization_repair=True,physical_qualification=False)


def bind_scheduler_tail(diagnosis,copied,entry,outer):
    """Bind the small causal index to the unchanged bounded original bytes."""
    tail=diagnosis['raw_tail']
    require(len(copied)==tail['bytes'] and hashlib.sha256(copied).hexdigest()==tail['sha256'],
        'Original bounded scheduler tail changed')
    complete=copied if tail['offset']==0 else copied[copied.index(b'\n')+1:]
    rows=[json.loads(line) for line in complete.splitlines()]
    index={r['journal_sequence']:r for r in rows}
    require(len(index)==len(rows) and rows[0]['journal_sequence']==tail['parsed_first_sequence']
        and rows[-1]['journal_sequence']==tail['parsed_last_sequence'],'Bounded tail sequence differs')
    for event in diagnosis['events'].values():
        actual=index[event['journal_sequence']]
        for key,value in event.items():
            observed=(actual['probe']['raw_evidence_ref'] if key=='raw_evidence_ref' else
                actual['probe']['acceleration_diagnostics']['unknown_interval_count']
                if key=='sealed_model_unknown_count' else actual.get(key))
            require(exact(value,observed),'Scheduler index differs from original bounded event: '+key)
    release=events(rows,'hold_camera_release');require(len(release)==1,'Exact Camera closeout evidence required')
    require(exact(diagnosis['camera_lifecycle'],release[0]['backend']['lifecycle'])
        and diagnosis['camera_request_count']==release[0]['backend']['request_count']
        and exact(diagnosis['source_coverage'],entry['runtime']['sample_coverage'])
        and exact(diagnosis['model_summary_difference'],dict(sealed=entry['sealed_probe']['acceleration_diagnostics'],
            final=entry['runtime']['acceleration_diagnostics']))
        and exact(diagnosis['original_compact_verification'],dict(
            verified=outer['transfer_validation']['compact_seal_verified'],
            prefix_verification=outer['transfer_validation']['prefix_verification'])),
        'Scheduler diagnosis differs from preserved source/compact summaries')
    return rows


def review_postseal_model_tail(entry,rows,recomputed):
    """Separate this one closed-gate UNKNOWN increment from the sealed model history."""
    runtime=entry['runtime'];sealed=entry['sealed_probe']['acceleration_diagnostics']
    first=runtime.get('first_failure') or {};seals=events(rows,'probe_sealed')
    require(entry.get('candidate')==contract.CANDIDATE and len(seals)==1
        and exact(sealed,recomputed) and exact(seals[0]['probe']['acceleration_diagnostics'],sealed)
        and first.get('where')=='camera_main_invalid_execution'
        and first.get('category')=='CAMERA_INITIALIZATION_TIMEOUT'
        and runtime['actual_arm_enable'] is False and runtime['camera_requests']==0,
        'Model-summary partition lacks the exact sealed pre-initialization failure')
    seal=seals[0];after=[r for r in rows if r['journal_sequence']>seal['journal_sequence']]
    guards=events(after,'mounted_guard_failure')
    require(len(guards)==1 and guards[0].get('where')=='sequential_legacy_callback'
        and guards[0].get('category')=='OBSERVATION_CONTRACT_NOT_ESTABLISHED'
        and guards[0].get('message')=='Sequential ownership failure has closed the target gate'
        and not any(r['event'] in ('mounted_native_sample','mounted_drive_evidence_sample',
            'task_station_planar_acceleration_interval','arm_positioning_sample') for r in after),
        'Post-seal model delta contains another condition or source observation')
    coverage=runtime['sample_coverage'];guard=guards[0];clock=guard['clock']
    require(coverage['durable']==coverage['complete']==120 and coverage['partial']==0
        and coverage['last_clock'][0]==120 and clock['post_count']==121
        and first['clock']==clock,'Post-seal UNKNOWN boundary differs')
    expected=copy.deepcopy(sealed)
    expected['unknown_interval_count']+=1
    expected['last_unknown']=dict(clock=[clock['post_count'],clock['completed_time_s']],row=119,
        reason='interval_not_evaluable_before_execution_failure')
    require(exact(runtime['acceleration_diagnostics'],expected),
        'Post-seal model change is not exactly the one unobserved closed-gate interval')
    return dict(independently_partitioned=True,sealed_sequence=seal['journal_sequence'],
        postseal_guard_sequence=guard['journal_sequence'],unknown_delta=1,
        postseal_unknown=copy.deepcopy(expected['last_unknown']),
        original_final_summary_preserved=copy.deepcopy(runtime['acceleration_diagnostics']),
        qualification='UNKNOWN; no new native source; not a measured model exceedance')


def admit_initialization_scheduler_repair(index,frozen,state,*,shared):
    """One source-reviewed App 2 without rewriting the historical STOP artifact."""
    require(index==2==len(state)+1 and all(r['events'][-1]=='completed' for r in state.values())
        and shared.cumulative_tree_seconds(state)<contract.LIMITS['cumulative_tree_s'],
        'Independent repair reservation or cumulative budget differs')
    read_prior(frozen);reason=frozen['recovery_reason'];audit=reason['initialization_scheduler_audit']
    require(reason['kind']=='reviewed_engineering_fix','Scheduler recovery requires a concrete reviewed repair')
    path=(ROOT/audit['path']).resolve(strict=True)
    expected=contract.OUTPUT/'repro/attempt_01_scheduler_diagnosis.json'
    require(path==expected.resolve() and planar.sha(path)==audit['sha256'],
        'Scheduler diagnosis must bind this exact separate audit artifact')
    diagnosis=planar.read_json(path);attempt=shared.attempt_path(1)
    old=planar.read_json(attempt/'preflight.json');entry=planar.read_json(attempt/'result.json')
    outer=planar.read_json(attempt/'supervisor_result.json')
    for name in ('preflight.json','result.json','supervisor_result.json'):
        p=attempt/name
        require(diagnosis['original_artifact_sha256'][p.relative_to(ROOT).as_posix()]==planar.sha(p),
            'Original attempt artifact changed: '+name)
    tail=diagnosis['raw_tail'];trace=attempt/'probe_trace.jsonl'
    require(tail['path']==trace.relative_to(ROOT).as_posix() and trace.stat().st_size==tail['file_size']
        and 0<tail['bytes']<=1048576 and tail['offset']+tail['bytes']==tail['file_size'],
        'Bounded original journal tail moved')
    with trace.open('rb') as stream:
        stream.seek(tail['offset']);copied=stream.read(tail['bytes'])
    tail_rows=bind_scheduler_tail(diagnosis,copied,entry,outer)
    reviewed=validate_scheduler_diagnosis(diagnosis,entry,outer)
    reviewed['postseal_model_partition']=review_postseal_model_tail(entry,tail_rows,
        entry['sealed_probe']['acceleration_diagnostics'])
    require(all(exact(old.get(k),frozen.get(k)) for k in COMMON),'Repair altered a frozen physical condition')
    before,after=old['direct_input_sha256'],frozen['direct_input_sha256']
    changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
    repair=reason.get('repair') or {}
    require(changed and repair.get('changed_paths')==changed
        and repair.get('reference_sha256')=={k:before.get(k) for k in changed}
        and repair.get('current_sha256')=={k:after.get(k) for k in changed}
        and repair.get('physical_contract_unchanged') is True,
        'Scheduler repair lacks its exact reviewed source and unchanged contract binding')
    planar.drive.previous.review(repair.get('evidence'))
    require(any(v['path']==audit['path'] and v['sha256']==audit['sha256'] for v in repair['evidence']),
        'The source repair review does not cite its scheduler diagnosis')
    return reviewed


def _fraction(value,prefix='source_time'):
    n,d=value[prefix+'_numerator'],value[prefix+'_denominator']
    require(type(n) is type(d) is int and n>=0 and d>0,'Invalid rational sensor source time')
    return Fraction(n,d)


def phase_checks(rows,transaction_review):
    """Bind phase entry contexts to the actual first position/OFF/final events."""
    positioned=events(rows,'hold_camera_positioned');require(len(positioned)<=1,'Repeated first POSITIONED')
    nP=transaction_review.get('positioned_at')
    require(bool(positioned)==transaction_review['positioned'],'Historical POSITIONED differs from original monitor')
    if positioned:
        e=positioned[0]['evidence']
        require(e['arm_tick']==nP and e['generation']==nP
            and e['controller_id']==transaction_review['controller_id']
            and e['clock'][0]==transaction_review['transfer']['c0']+nP,
            'First positioned boundary/controller differs')
    off=None;final=None;seen_position=None;feedback_by_clock={}
    for row in rows:
        event=row['event']
        if event=='hold_camera_positioned':seen_position=nP
        elif event=='hold_camera_hold_off_started':
            require(off is None,'Repeated business OFF')
            off=row['evidence']['hold_off_started_at']
            require(seen_position is not None and off==row['clock']['post_count']-transaction_review['transfer']['c0'],
                'Hold OFF phase did not start at the actual current boundary')
        elif event=='hold_camera_final_feedback_requested':
            require(final is None,'Repeated final feedback intent')
            pending=row['pending'];final=None if pending is None else pending['command_id']
        elif event in ('arm_positioning_sample','arm_positioning_proposal','arm_positioning_intent',
                       'arm_positioning_commit','arm_positioning_transaction_failure'):
            ev=row['evidence'];ctx=ev.get('phase_context')
            expected=dict(execution_phase='FINAL_FEEDBACK' if final is not None else 'HOLD_OFF' if off is not None
                else 'HOLD_CAPTURE' if seen_position is not None else 'ARM_POSITIONING',
                positioned_at=seen_position,hold_off_started_at=off,final_feedback_command_id=final)
            require(exact(ctx,expected),'Dynamic phase context is not the actual boundary entry state')
            if event=='arm_positioning_sample':
                require(ev['phase']==expected['execution_phase'],'Source phase label differs')
                if ev.get('feedback') is not None:feedback_by_clock[tuple(ev['sample']['clock'])]=ev['feedback']
    if positioned:
        e=positioned[0]['evidence']
        require(exact(e['feedback'],feedback_by_clock.get(tuple(e['clock']))),'POSITIONED lost its actual monitor/hold feedback')
    endpoints=events(rows,'execution_endpoint_state')
    if positioned:
        require(len(endpoints)==2 and endpoints[1]['clock']['post_count']==positioned[0]['evidence']['clock'][0]
            and endpoints[1]['journal_sequence']<positioned[0]['journal_sequence'],
            'Positioned endpoint is not the exact first positioned boundary')
    return dict(independently_verified=True,positioned_at=nP,hold_off_started_at=off,
        final_feedback_command_id=final,positioned_sequence=None if not positioned else positioned[0]['journal_sequence'])


def graphics_checks(graphics,source_by_sequence,configuration,product):
    from _cr12_camera_mount import usd_camera_transform
    ev=graphics;before=ev['before'];after=ev['after']
    require(ev['owner_active'] is False and ev['boundary_current'] is True and exact(before,after)
        and before['pending']==0 and before['phase']=='OUTSIDE_STEP','Graphics query crossed its idle current boundary')
    ref=ev['source_ref'];source=source_by_sequence.get(ref['journal_sequence'])
    require(source is not None and ref['event']==source['event'],'Graphics source reference unavailable')
    sample=source['evidence']['sample'];clock=sample['clock']
    require(ev['source_clock']==clock==[before['post_count'],before['completed_time_s']]
        and source['evidence']['status']=='COMPLETE','Graphics source is not the complete current actual')
    query=ev['query'];pose=query['pose'];local=query['local_mount'];optics=query['optics'];device=query['device']
    expected=np.asarray(sample['body_poses']['link_6'])@np.asarray(configuration['T_EC'])
    actual=np.asarray(pose['actual_world_style_matrix']);ep,er=arm.pc.pose_error(actual,expected)
    require(np.isfinite(actual).all() and exact(pose['expected_native_link_composition'],expected.tolist())
        and math.isclose(pose['position_error_m'],ep,abs_tol=1e-12)
        and math.isclose(pose['orientation_error_rad'],er,abs_tol=1e-12)
        and pose['pass'] is (ep<=1e-4 and er<=1e-4)
        and pose['publication_mode']=='engine_published' and pose['physics_clock']==clock,
        'Independent Camera actual/native expectation mismatch')
    lineage=pose['transform_lineage']
    require(lineage and pose['camera_prim_path']==device['camera_prim_path']
        and lineage[0]['prim']==pose['camera_prim_path']
        and all(r.get('usd_prim_valid') is True and r['source']==('FABRIC_WORLD' if r['fabric_world'] else
            'FABRIC_LOCAL_PARENT' if r['fabric_local'] else 'USD_LOCAL_PARENT') for r in lineage),
        'Camera actual transform lineage/identity differs')
    require(local['reset_xform_stack'] is False and local['pass'] is True
        and np.allclose(local['actual_local_usd_matrix'],usd_camera_transform(configuration['T_EC']),rtol=0,atol=1e-6)
        and np.allclose(local['expected_local_usd_matrix'],usd_camera_transform(configuration['T_EC']),rtol=0,atol=1e-12),
        'Actual Camera mount differs')
    require(optics['resolution']==[640,480] and optics['projection']=='pinhole'
        and np.allclose(optics['intrinsics_px'],configuration['expected_intrinsics_px'],rtol=1e-6,atol=1e-5)
        and np.allclose(optics['clipping_range_m'],[configuration['near_m'],configuration['far_m']],rtol=1e-6,atol=1e-7)
        and device['render_product_path']==product,'Actual optics/product differs')
    goal=np.asarray(source['evidence']['feedback']['reference'])
    # At/after first positioned the original four-second reference is clamped.
    ep,er=arm.pc.pose_error(arm.pc.scanner_from_ee(sample['body_poses']['link_6']),goal)
    hold=True
    try:check_arrived_hold(ep,er,sample['dq'])
    except CaptureRequestError:hold=False
    return dict(clock=clock,source_sequence=ref['journal_sequence'],position_error_m=pose['position_error_m'],
        orientation_error_rad=pose['orientation_error_rad'],lineage=lineage,exposure_pose='UNKNOWN',
        qualified=pose['pass'] and hold,current_hold=hold)


def off_checks(rows,off_row):
    if off_row is None:return dict(verified=True,requested=False,confirmed=False,opportunities=0,quiet=0,rows=[])
    first=off_row['evidence'];baseline=first['global_render_baseline'];offtime=_fraction(first,'off_source_time')
    require(first['requested'] is True and first['updates_enabled'] is False
        and baseline['source_time_numerator']==offtime.numerator and baseline['source_time_denominator']==offtime.denominator,
        'OFF switch/rational baseline differs')
    unique=off_row['backend']['unique_product_event_count'];lastframe=baseline['source_frame'];outer=-1
    opportunities=quiet=0;confirmed=False;table=[];last=None
    for row in events(rows,'hold_camera_off_observation'):
        ev=row['evidence'];r=ev['render_opportunity'];token=r.get('token')
        require(row['journal_sequence']>off_row['journal_sequence'] and r['outer']==row['outer']
            and ev['updates_enabled'] is False,'OFF observation identity/order/readback differs')
        if r.get('duplicate_outer'):
            require(r['outer']==outer and r['consumed'] is False and token is None
                and last is not None and ev['opportunity_count']==opportunities
                and ev['quiet_opportunities']==quiet,'Repeated outer earned quiet/opportunity')
        else:
            require(r['outer']>outer,'OFF outer moved backwards or repeated')
            outer=r['outer']
            if r['consumed']:
                require(token is not None and token['stage_id']==baseline['stage_id']
                    and type(token['source_frame']) is int and token['source_frame']>lastframe
                    and token['source_frame']>baseline['source_frame'] and _fraction(token)>=offtime,
                    'OFF opportunity is not a fresh same-Stage source token')
                lastframe=token['source_frame'];opportunities+=1
                quiet=quiet+1 if r['owned_unique_completions']==unique else 0
                unique=r['owned_unique_completions']
            else:require(token is None,'Nonconsuming OFF observation contains a token')
            require(r['discarded_candidates']==max(0,r['new_highest_tokens']-int(r['consumed']))
                and ev['opportunity_count']==opportunities and ev['quiet_opportunities']==quiet,
                'OFF counting differs from actual new tokens and owned completions')
        if ev['confirmed']:
            require(opportunities>=30 and quiet>=6 and ev['independent_observer_active'] is True,
                'OFF confirmed before real 30/6 evidence')
            require(not row.get('backend_errors'),'OFF confirmation survived sticky observer error')
        confirmed=ev['confirmed'];last=ev
        table.append(dict(sequence=row['journal_sequence'],outer=r['outer'],consumed=r['consumed'],token=token,
            opportunity_count=opportunities,quiet_opportunities=quiet,confirmed=confirmed))
    require(len({r['outer'] for r in table})<=1200 and opportunities<=1200,'OFF opportunity budget exceeded')
    return dict(verified=True,requested=True,confirmed=confirmed,opportunities=opportunities,quiet=quiet,rows=table)


def artifact_checks(attempt,event,data,*,candidate_contract=contract,task_index=None):
    from PIL import Image
    ev=event['evidence'];folder=Path(attempt).resolve()/'capture'
    if getattr(candidate_contract,'TWO_TASK_CONTINUATION',False):
        require(type(task_index) is int and task_index in (0,1),'Explicit artifact task index required')
        folder=folder/('task_'+str(task_index))
    png=folder/'rgba.png';metadata=folder/'metadata.json'
    require(Path(ev['path']).resolve()==png and Path(ev['metadata_path']).resolve()==metadata
        and planar.sha(png)==ev['sha256'] and planar.sha(metadata)==ev['metadata_sha256'],
        'Current attempt artifact path/hash differs')
    with Image.open(png) as image:
        image.load();require(image.mode=='RGBA' and image.size==(640,480),'PNG decode is not 640x480 RGBA')
        pixels=np.asarray(image)
    digest=hashlib.sha256(pixels.tobytes(order='C')).hexdigest();record=planar.read_json(metadata)
    require(digest==event['pixel_sha256']==record['pixel_sha256'],
        'Decoded immutable pixels/metadata/source association differs')
    if getattr(candidate_contract,'LIFECYCLE_RECONNECTION',False):
        require(record['schema']=='cr12_lifecycle_reconnection_custody_v1',
            'Wrong lifecycle artifact metadata schema')
    else:
        require(record['host_receipt'] is None and record['host_C_R']==0,
            'Independent capture artifact contains a lifecycle receipt')
    if data is not None:
        require(digest==data['pixel_sha256'] and exact(record['metadata'],data['metadata']),
            'Saved artifact differs from the accepted immutable data')
    else:require(record['qualified'] is False,'Unaccepted retained data was saved as qualified')
    return dict(verified=True,png_sha256=ev['sha256'],metadata_sha256=ev['metadata_sha256'],
        pixel_sha256=digest,shape=[480,640,4],dtype='uint8',qualified=record['qualified'],
        accepted_data_association=data is not None)


def two_request_reuse_checks(rows):
    """Reconstruct the original proof/bind/ON/retirement prefix without relabeling rows."""
    prepared=events(rows,'hold_camera_prepared');initialized=events(rows,'hold_camera_initialized_off')
    bound=events(rows,'lifecycle_runtime_request_bound');ons=events(rows,'hold_camera_on')
    data=events(rows,'hold_camera_data');retirements=events(rows,'lifecycle_runtime_completion_retirement')
    releases=events(rows,'hold_camera_release')
    require(len(prepared)<=1 and len(initialized)<=1 and len(bound)<=2 and len(ons)<=2
        and len(data)<=2 and len(retirements)<=2 and len(releases)<=1,'Two-request device/request count exceeded')
    require([row['task_index'] for row in bound]==list(range(len(bound))),
        'Request bindings were repeated, reordered or skipped')
    retired={row['task_index']:row for row in retirements}
    require(len(retired)==len(retirements),'Repeated per-task retirement')
    table=[]
    for task,row in enumerate(bound):
        proof=row['readiness'];publication=row['bind'];identity=row['binding']
        require(identity['task_id']==task and proof['candidate_task']['task_id']==task
            and exact(publication['preclaim'],proof) and publication['state']=='READY_OFF'
            and publication['on'] is False and publication['generation']==task
            and publication['evidence_revision']==proof['evidence_revision']+1
            and all(publication['ids'][key]==identity[key] for key in ('goal_id','attempt_id','capture_id')),
            'READY_OFF binding did not consume its exact preclaim proof/version/task')
        if task==0:
            require(proof['generation'] is None and proof['bound_generation'] is None
                and proof['previous_receipt_object_id'] is None and proof['previous_custody_object_id'] is None,
                'Initial request reused a prior generation or custody')
        else:
            prior=retired.get(0)
            require(prior is not None and prior['journal_sequence']<row['journal_sequence']
                and proof['generation']==proof['bound_generation']==0
                and proof['evidence_revision']>bound[0]['bind']['evidence_revision']
                and proof['previous_receipt_object_id']==prior['camera']['receipt_object_id']
                and proof['previous_custody_object_id'] is not None
                and proof['owner_id']==bound[0]['readiness']['owner_id']
                and proof['device_ids']==bound[0]['readiness']['device_ids']
                and identity['attempt_id']==bound[0]['binding']['attempt_id']
                and identity['goal_id']!=bound[0]['binding']['goal_id']
                and identity['capture_id']!=bound[0]['binding']['capture_id'],
                'Second request did not retain the retired first receipt/device and distinct binding')
        table.append(dict(task_id=task,sequence=row['journal_sequence'],proof=copy.deepcopy(proof),
            binding=copy.deepcopy(identity),published_revision=publication['evidence_revision']))
    observed={}
    for row in ons:
        task=row['task_index'];reuse=row['backend']['request_reuse'];window=reuse['windows'][-1]
        require(task in range(len(bound)) and task not in observed and bound[task]['journal_sequence']<row['journal_sequence']
            and reuse['mobile_request_limit']==2 and window['generation']==task
            and reuse['active_generation']==reuse['bound_generation']==task,
            'ON is not the corresponding fresh bound generation')
        observed[task]=row
        if initialized:
            require(exact(row['backend']['device_identity'],initialized[0]['backend']['device_identity']),
                'Camera/product/observer/annotators changed between request windows')
        if task==1:
            old_data=[item for item in data if item['task_index']==0]
            offs=[item for item in events(rows,'hold_camera_off_requested') if item['task_index']==0]
            require(len(old_data)==len(offs)==1 and window['baseline']>=old_data[0]['metadata']['source_frame']
                and Fraction(*window['on_rational'])>_fraction(offs[0]['evidence'],'off_source_time'),
                'Second ON reused the old baseline/source window')
    if releases:
        backend=releases[0]['backend'];counts=backend['lifecycle'];reuse=backend['request_reuse']
        require(counts['prepare_calls']==counts['product_create_calls']==counts['camera_create_calls']==counts['observer_create_calls']==1
            and len(initialized)<=counts['initialize_calls']<=1 and len(ons)<=counts['begin_calls']<=2
            and counts['retire_effective_count']==len(retirements) and counts['release_effective_count']==1
            and reuse['mobile_request_limit']==2 and backend['max_requests']==2,
            'Final device counters differ from the original request prefix')
        require(len(backend['retirements'])==len(retirements),'Final retained retirement history changed')
        for row in retirements:
            task=row['task_index'];saved=backend['retirements'][task]
            require(exact(saved,row['camera']),'Final retirement/custody receipt history changed')
    return dict(verified=True,bindings=len(bound),on_windows=len(ons),retirements=len(retirements),
        initialize_count=len(initialized),release_count=len(releases),proof_chain=table,
        source_attribution='project-visible ingress/source windows; native exposure request identity UNKNOWN')


def camera_checks(entry,rows,attempt,transactions,*,candidate_contract=contract,execution_binding=None,task_index=None):
    lifecycle_profile=getattr(candidate_contract,'LIFECYCLE_RECONNECTION',False)
    two_task=getattr(candidate_contract,'TWO_TASK_CONTINUATION',False)
    all_rows=rows
    summary=entry['runtime'].get('hold_camera') or {}
    local_positioned=transactions.get('positioned_at')
    segment_clock=None
    if two_task:
        require(type(task_index) is int and task_index in (0,1),'Explicit Camera task index required')
        require(execution_binding is not None and execution_binding['task_id']==task_index,
            'Camera task and actual binding differ')
        if summary.get('task_id')!=task_index:
            previous=[item['capture'] for item in summary.get('prior_tasks',[]) if item['task_id']==task_index]
            require(len(previous)==1,'Unique retained per-task Camera summary unavailable')
            summary=previous[0]
        shared={'hold_camera_prepared','hold_camera_initialized_off','hold_camera_release','hold_camera_closeout'}
        rows=[row for row in rows if row['event'] in shared or
            not row['event'].startswith(('hold_camera_','lifecycle_runtime_')) or row.get('task_index')==task_index]
        positioned_map=transactions.get('positioned_by_task',{})
        local_positioned=positioned_map.get(task_index,positioned_map.get(str(task_index)))
        if task_index==1:
            retarget=events(all_rows,'arm_positioning_task_retarget')
            require(len(retarget)<=1,'Repeated task1 arm retarget')
            if retarget:
                segment_clock=retarget[0]['clock']
                if local_positioned is not None:
                    local_positioned-=retarget[0]['phase_context']['segment_start_command_id']
    names=('prepared','initialized_off','request_created','positioned','capture_starting','on','data',
        'off_requested','final_feedback_requested','terminal','artifact','release','closeout','on_attempt')
    selected={name:events(rows,'hold_camera_'+name) for name in names}
    for name,values in selected.items():require(len(values)<=1,'Repeated one-request Camera event: '+name)
    one=lambda name:None if not selected[name] else selected[name][0]
    require(summary.get('physical_stop')=='STOP_UNCONFIRMED'
        and summary.get('host')==('CANONICAL_LIFECYCLE' if lifecycle_profile else 'NOT_RUN')
        and summary.get('mrta')==('DETERMINISTIC_TWO_TASK_SAME_EPISODE' if two_task else
            'DETERMINISTIC_SINGLE_REQUEST' if lifecycle_profile else 'NOT_RUN')
        and summary.get('learning')=='NOT_RUN','Camera scope widened')
    if one('prepared') is None:
        require(one('on') is None and one('data') is None,'Camera business before prepare')
        return dict(verified=True,complete=False,prepared=False,data_received=False,off_confirmed=False)
    prepared=one('prepared');config=prepared['configuration'];product=prepared['backend']['render_product_path']
    from _cr12_camera_mount import resolve_virtual_mount
    from _cr12_transport_envelope import DEFAULT_URDF
    require(exact(config,resolve_virtual_mount(DEFAULT_URDF).record()),'Virtual camera config/model/mesh differs')
    sources={r['journal_sequence']:r for r in events(rows,'arm_positioning_sample')}
    graphics_index={};graphics_table=[];qualified_graphics=set()
    for row in events(rows,'hold_camera_graphics'):
        ev=row['evidence'];key=(row['outer'],row['clock']['post_count'])
        require(key not in graphics_index,'Repeated graphics query in one outer/source context')
        graphics_index[key]=ev
        if ev['boundary_current']:
            if ev.get('read_error') is not None:
                require(ev.get('query') is None and summary.get('first_failure') is not None,
                    'Current-boundary graphics read error was hidden')
                graphics_table.append(dict(sequence=row['journal_sequence'],outer=row['outer'],
                    qualified=False,read_error=copy.deepcopy(ev['read_error']),actual_graphics='NOT_ESTABLISHED'))
            else:
                reviewed=graphics_checks(ev,sources,config,product)
                graphics_table.append(dict(sequence=row['journal_sequence'],outer=row['outer'],**reviewed))
                if reviewed['qualified']:qualified_graphics.add(key)
    require(len(graphics_index)<=1200 and summary['query_count']==len(graphics_index),'Graphics query count exceeded/differs')
    initialized=one('initialized_off')
    if initialized:
        require(prepared['journal_sequence']<initialized['journal_sequence']
            and initialized['before']==initialized['after'] and initialized['before']['post_count']>=1
            and initialized['evidence']['updates_enabled'] is False
            and initialized['evidence']['camera_initialized'] is True,'Current source initialization OFF differs')
        require(all(exact(ev['query']['device'],initialized['backend']['device_identity'])
            for ev in graphics_index.values() if ev['boundary_current'] and ev.get('query') is not None),
            'Graphics camera/product/observer/annotator identity changed since initialization')
    created=one('request_created');starting=one('capture_starting');positioned=one('positioned')
    if lifecycle_profile:
        require(created is None,'Lifecycle request must be constructed at binding, not recreated at transfer')
        bound=events(rows,'lifecycle_runtime_request_bound')
        motions=events(rows,'hold_camera_request_motion_started')
        require(len(bound)<=1 and len(motions)<=1,'Repeated request binding or motion start')
        if bound:
            require(bound[0]['request']['state']=='READY_OFF'
                and bound[0]['request']['completed_physics_steps']==0
                and exact(bound[0]['binding'],execution_binding),'Bound request was seeded or identity differs')
        if motions:
            require(bound and bound[0]['journal_sequence']<motions[0]['journal_sequence'],
                'Request motion preceded the unique READY_OFF binding')
            created=motions[0]
    if created:
        actual_start=created.get('segment_start') if two_task and task_index==1 else created.get('c0')
        expected_start=segment_clock if two_task and task_index==1 else [transactions['transfer']['c0'],transactions['transfer']['t0']]
        require(actual_start==expected_start and actual_start is not None
            and created['request']['completed_physics_steps']==0
            and created['request']['state']=='MOVING_OFF','SingleViewRequest was seeded or started away from c0')
    if starting:
        require(created is not None and positioned is not None and starting['evidence']['boundary']['physics_step']==local_positioned
            and starting['clock']['post_count']==positioned['evidence']['clock'][0]
            and created['journal_sequence']<positioned['journal_sequence']<starting['journal_sequence'],
            'Capture window did not start at this first actual POSITIONED boundary')
    on,data=one('on'),one('data');request=None
    if on:
        require(initialized is not None and one('positioned') is not None and one('capture_starting') is not None
            and one('capture_starting')['journal_sequence']<on['journal_sequence']
            and on['evidence']['actual'] is True and on['evidence']['requested'] is True
            and on['evidence']['render_product_path']==product,'Camera ON preceded current admission')
        require((on['outer'],on['clock']['post_count']) in qualified_graphics
            and exact(on['graphics'],graphics_index.get((on['outer'],on['clock']['post_count']))),
            'ON lacks this outer current graphics')
        request=on['backend']['request']
        if lifecycle_profile:
            require(execution_binding is not None and all(request[k]==execution_binding[k]
                for k in ('goal_id','attempt_id','capture_id')),'Claim-bound Camera request identity changed')
        else:
            require(request['attempt_id']==Path(attempt).name and request['capture_id']==Path(attempt).name+'_capture_1'
                and request['goal_id']==transactions['transfer']['request']['task']['world_goal_sha256'],'Request identity changed')
        require(exact(request['boundary'],starting['evidence']['boundary'])
            and 0<=on['monotonic_seconds']-request['boundary']['wall_time']<60,
            'ON admission escaped the original capture wall window')
        if two_task:
            reuse=on['backend']['request_reuse'];windows=reuse['windows']
            require(reuse['mobile_request_limit']==2 and reuse['active_generation']==task_index
                and reuse['bound_generation']==task_index and len(windows)==task_index+1,
                'ON lost the explicit request generation')
            window=windows[-1]
            require(window['generation']==task_index and window['product']==product
                and all(window['ids'][key]==request[key] for key in ('goal_id','attempt_id','capture_id'))
                and window['baseline']==request['source_frame_baseline']
                and window['on_rational']==[request['on_source_time_numerator'],request['on_source_time_denominator']],
                'ON source window and fresh baseline differ')
    if data:
        require(on is not None and on['journal_sequence']<data['journal_sequence'] and data['writeable'] is False
            and data['shape']==[480,640,4] and data['dtype']=='uint8','Data lacks one ON/immutable actual RGBA custody')
        m=data['metadata'];frame=m['source_frame'];source_time=_fraction(m)
        require(type(frame) is int and frame>0 and frame>request['source_frame_baseline']
            and source_time>_fraction(request,'on_source_time') and m['rendering_frame']==frame
            and m['render_product_path']==product and m['fresh'] is True
            and all(m[k]==request[k] for k in ('goal_id','attempt_id','capture_id'))
            and all(math.isfinite(m[k]) for k in ('rendering_time','received_wall_time','source_time'))
            and m['source_time']==float(source_time),'Data source freshness/frame/identity differs')
        require((data['outer'],data['clock']['post_count']) in qualified_graphics
            and exact(data['graphics'],graphics_index.get((data['outer'],data['clock']['post_count']))),
            'Data acceptance lacks current graphics/hold')
        require('not an exact exposure pose' in m['pose_time_semantics'],'Receive time was relabelled exposure pose')
        require(0<=data['monotonic_seconds']-request['boundary']['wall_time']<60
            and data['request']['completed_physics_steps']<=local_positioned+600,
            'Data acceptance escaped the bounded capture window')
        context=m['received_context'];ref=context['source_ref'];source=sources.get(ref['journal_sequence'])
        require(source is not None and ref['event']==source['event']
            and context['source_clock']==source['evidence']['sample']['clock']
            and exact(context['link6_world'],source['evidence']['sample']['body_poses']['link_6'])
            and exact(context['dq'],source['evidence']['sample']['dq']),
            'Receive-time cached actual context differs from its native source')
        if two_task:
            require(m['project_request_generation']==task_index and type(m['project_ingress_serial']) is int
                and m['project_ingress_serial']>0 and 'not native exposure' in m['source_window_attribution'],
                'Data ingress generation or declared attribution semantics differ')
    off=off_checks(rows,one('off_requested'))
    if off['confirmed']:
        off_row=one('off_requested');close_boundary=off_row['evidence']['boundary']
        confirmed=next(r for r in events(rows,'hold_camera_off_observation') if r['evidence']['confirmed'])
        require(close_boundary is not None and 0<=confirmed['monotonic_seconds']-close_boundary['wall_time']<30
            and confirmed['request_step']-close_boundary['physics_step']<=240,
            'OFF confirmation escaped its independent 240-tick/30-second window')
    artifact=None
    if one('artifact'):
        artifact=artifact_checks(attempt,one('artifact'),data,candidate_contract=candidate_contract,task_index=task_index)
    released=False
    if one('release'):
        release=one('release');backend=release['backend'];lifecycle=backend['lifecycle']
        limit=2 if two_task else 1
        require(lifecycle['initialize_calls']<=1 and lifecycle['begin_calls']<=limit and lifecycle['off_requests']<=limit
            and lifecycle['release_effective_count']==1 and backend['request_count']<=limit
            and all(lifecycle[k]==1 for k in ('prepare_calls','product_create_calls','camera_create_calls','observer_create_calls'))
            and backend['max_requests']==limit and backend['integration_mode'] is True,
            'Camera resource/request budget differs')
        if lifecycle_profile:
            require(len(backend['retirements'])<=limit and (two_task or backend['request_retired']==bool(backend['retirements'])),
                'Camera effective retirement count differs')
        else:
            require(backend['retirements']==[] and backend['request_retired'] is False,
                'Independent Camera profile performed lifecycle retirement')
        released=release['evidence']['complete'] is True
        global_render=backend['global_render']
        expected_opportunities=(sum(row['evidence']['render_opportunity']['consumed'] is True
            for row in events(all_rows,'hold_camera_off_observation')) if two_task else off['opportunities'])
        latest_request=backend.get('request') or {}
        same_request=request is not None and all(latest_request.get(key)==request[key] for key in ('goal_id','attempt_id','capture_id'))
        require(global_render['consumed_opportunities']==expected_opportunities
            and (not off['requested'] or (two_task and not same_request)
                 or global_render['off_baseline']==one('off_requested')['evidence']['global_render_baseline']),
            'Release lost or changed the actual global opportunity accounting')
        if not two_task and (backend['close_evidence_errors'] or backend['event_classification']['new_completions_after_confirmed_off']):
            require(not off['confirmed'],'Late owned output retained an OFF certificate')
    retired=False;reuse_review=None
    if two_task:
        retirement=events(rows,'lifecycle_runtime_completion_retirement')
        require(len(retirement)<=1,'Repeated task Camera retirement')
        if retirement:
            row=retirement[0];evidence=row['camera']
            require(data is not None and all(evidence['request'][key]==execution_binding[key]
                for key in ('goal_id','attempt_id','capture_id')) and evidence['authority_receipt_validated'] is True,
                'Task retirement and exact binding/data differ')
            retired=True
        reuse_review=two_request_reuse_checks(all_rows)
    complete=bool(data and off['confirmed'] and artifact and artifact['qualified'] and (retired if two_task else released)
        and summary['first_failure'] is None and summary['final_feedback_complete']
        and transactions['pending'] is None)
    require(summary['local_capture_complete']==bool(data and off['confirmed'] and artifact
        and summary['first_failure'] is None and summary['final_feedback_complete']),
        'Local capture summary differs from independent data/OFF/artifact facts')
    return dict(verified=True,complete=complete,prepared=True,initialized=initialized is not None,
        camera_on=on is not None,data_received=data is not None,off_confirmed=off['confirmed'],
        raw_data_preserved=artifact is not None,
        artifact=artifact,released=released,graphics=graphics_table,off=off,
        request_retired=retired,task_index=task_index,request_reuse=reuse_review,
        exposure_pose='UNKNOWN',host='CANONICAL_LIFECYCLE' if lifecycle_profile else 'NOT_RUN',
        physical_stop='STOP_UNCONFIRMED')


def terminal_checks(entry,rows,transactions,phases):
    terminals=events(rows,'hold_camera_terminal');seals=events(rows,'probe_sealed')
    require(len(terminals)<=1 and len(seals)==1,'Hold terminal/seal count differs')
    if not terminals:return None
    terminal=terminals[0];seal=seals[0];prefix=entry['sealed_probe']['raw_evidence_ref']
    require(terminal['journal_sequence']<=prefix['last_sequence'] and seal['journal_sequence']==prefix['last_sequence']+1
        and terminal['physical_stop']=='STOP_UNCONFIRMED','Hold terminal not inside actual sealed prefix')
    state=terminal['session'];require(state['pending'] is None and transactions['pending'] is None
        and state['commits']==transactions['commits']==state['controller']['generation']
        and state['feedback_count']==transactions['feedback'],'Final feedback/session truth differs')
    requests=events(rows,'hold_camera_final_feedback_requested')
    require(len(requests)==1 and requests[0]['journal_sequence']<terminal['journal_sequence']
        and 0<=terminal['monotonic_seconds']-requests[0]['monotonic_seconds']<10,
        'Final feedback escaped its one bounded request window')
    endpoints=events(rows,'hold_camera_final_endpoint_state');last=events(rows,'arm_positioning_sample')[-1]
    final=phases['final_feedback_command_id']
    if final is not None:
        require(len(endpoints)==1 and last['evidence']['phase']=='FINAL_FEEDBACK'
            and last['evidence']['feedback']['command_id']==final==transactions['feedback']
            and last['journal_sequence']<endpoints[0]['journal_sequence']<terminal['journal_sequence']
            and endpoints[0]['clock']==last['clock']==terminal['clock'],
            'Final named endpoint is not the single pending feedback boundary')
        ref=dict(event='hold_camera_final_endpoint_state',journal_sequence=endpoints[0]['journal_sequence'])
        require(entry['runtime']['static_event_refs']['hold_camera_final_endpoint_state']==ref
            and exact(entry['runtime']['hold_camera']['final_endpoint'],endpoints[0]['evidence']),
            'Final endpoint reference/payload differs')
    else:require(not endpoints,'No-pending finish fabricated a native endpoint')
    return dict(schema='cr12_hold_camera_terminal_evidence_v1',profile=contract.CANDIDATE,verified=True,
        final_clock=list(last['evidence']['sample']['clock']),sealed_prefix=copy.deepcopy(prefix),
        source_sequence=last['journal_sequence'],terminal_sequence=terminal['journal_sequence'],
        probe_sealed_sequence=seal['journal_sequence'],final_feedback_command_id=final,
        final_sample_duration='NOT_RECORDED',old_last_sample_markers_inferred=False,native_calls=0)


def raw_checks(entry,attempt,*,shared):
    result=dict(complete=False,protocol_complete=False,valid_failure_prefix=False,compact_seal_verified=False,
        physical_decision_obtained=False,errors=[],actual_arm_enable=False,camera_requests=0,host_transactions=0)
    try:
        decoded=hydrate(entry,attempt);rows=decoded['raw_rows'];actual=decoded['entry']
        result.update(compact_seal_verified=True,prefix_verification=decoded['prefix_verification'])
        arm._review_decoded(decoded,attempt,shared=shared,result=result,candidate_contract=contract)
        tx=result['arm_positioning'];phases=phase_checks(rows,tx)
        camera=camera_checks(actual,rows,attempt,tx)
        result.update(hold_phase_review=phases,hold_camera=camera,camera_requests=int(camera.get('camera_on',False)),
            complete=bool(result['complete'] and camera['complete']),
            protocol_complete=bool(tx['positioned'] and camera['complete']),
            valid_failure_prefix=bool(not camera['complete'] and tx.get('transferred')),
            control_authority='FIXTURE_POSITIONING_HOLD_CAMERA_ONLY')
        proof=terminal_checks(actual,rows,tx,phases)
        if proof is not None:result['hold_camera_terminal_evidence']=proof
        result['layers'].update(CURRENT_HOLD='PASS' if not any(f['kind']=='CURRENT_HOLD' for f in tx.get('failures',[])) else 'FAIL',
            CAMERA='ACQUIRED' if camera['data_received'] else 'NOT_ACQUIRED',
            CAMERA_OFF='CONFIRMED' if camera['off_confirmed'] else 'UNCONFIRMED',
            LOCAL_ARTIFACT='SAVED_AND_DECODED' if camera.get('artifact') else 'NOT_SAVED')
    except (OSError,ValueError,KeyError,TypeError,IndexError,AssertionError,RuntimeError) as exc:
        result['errors'].append(repr(exc));result['complete']=False;result['protocol_complete']=False
    return result


def outcome(entry,outer):
    raw=outer.get('transfer_validation') or {};camera=raw.get('hold_camera') or {}
    physical=bool(raw.get('first_physical_failure') or any(f['kind']=='CURRENT_HOLD'
        for f in raw.get('arm_positioning',{}).get('failures',[])))
    semantic_complete=raw.get('complete') is True
    decision=physical or semantic_complete
    policy_entry=copy.deepcopy(entry)
    if not policy_entry.get('runtime',{}).get('first_failure'):
        policy_entry.setdefault('runtime',{})['first_failure']=copy.deepcopy(
            entry.get('runtime',{}).get('hold_camera',{}).get('first_failure'))
    if policy_entry['runtime']['first_failure'] is None:policy_entry['runtime'].pop('first_failure')
    value=planar.outcome(policy_entry,dict(outer,transfer_validation=dict(raw,physical_decision_obtained=decision)))
    verified=camera.get('verified') is True and not raw.get('errors')
    value.update(hold_camera=camera,actual_arm_enable=raw.get('actual_arm_enable',False),
        camera_requests=raw.get('camera_requests',0),host_transactions=0,physical_stop='STOP_UNCONFIRMED',
        scanning='RGBA_INTERFACE_ONLY' if camera.get('data_received') else 'NOT_RUN',learning='NOT_RUN',
        diagnostic_success=verified and (raw.get('complete') or raw.get('physical_decision_obtained')))
    if verified and decision:
        value.update(milestone_stop_required=True,milestone_state='MILESTONE_STOP',
            milestone_reason='bounded_hold_camera_result_obtained',constructor_recovery_eligible=False,
            engineering_recovery_eligible=False)
    return value

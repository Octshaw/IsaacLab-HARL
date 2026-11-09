"""Current-run sleep-off configuration, sparse queries and historical comparison.

Reuse the original source/route reviewer and the single-query evidence checks.
Historical comparison reads only the four accepted compact artifacts, not raw.
"""
import copy
import math
from pathlib import Path
import numpy as np

import _cr12_sleep_off_intervention_profile as contract
import _cr12_sleep_off_observation as observation
import _cr12_root_link_sleep_state as query
import _cr12_root_link_sleep_state_supervision as single
import _cr12_task_station_planar_supervision as planar
import _cr12_task_station_parking_observation_supervision as parking

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_sleep_off_intervention.py'
SELF='scripts/environments/supervise_cr12_sleep_off_intervention.py'
HELPER='scripts/environments/_cr12_sleep_off_intervention_supervision.py'
NEW_CPU_SOURCES={ENTRY,SELF,HELPER,
    'scripts/environments/_cr12_sleep_off_intervention_profile.py',
    'scripts/environments/_cr12_sleep_off_override.py',
    'scripts/environments/_cr12_sleep_off_observation.py',
    'scripts/environments/_cr12_root_link_sleep_state.py',
    'scripts/environments/_cr12_root_link_sleep_state_supervision.py',
    'scripts/environments/_cr12_mounted_numpy_adapter.py',
    'scripts/environments/_cr12_task_station_planar_runtime.py',
    'scripts/environments/_cr12_task_station_planar_contract.py',
    'scripts/environments/_cr12_task_station_planar_handoff.py',
    'scripts/environments/_cr12_task_station_planar_supervision.py',
    'scripts/environments/_cr12_acceleration_diagnostic_contract.py',
    'scripts/environments/_cr12_role_aware_closeout.py',
    'scripts/environments/supervise_cr12_carrier_poisson_reference.py',
    'scripts/environments/run_cr12_mounted_transfer.py',
    'scripts/environments/run_cr12_task_station_planar_motion.py',
    'source/isaaclab_tasks/test/test_cr12_sleep_off_override.py',
    'source/isaaclab_tasks/test/test_cr12_sleep_off_observation_capture.py',
    'source/isaaclab_tasks/test/test_cr12_sleep_off_observation_runtime.py'} | {
    'source/isaaclab_tasks/test/test_cr12_sleep_off_intervention_'+name+'.py'
    for name in ('supervision','registration')}
REQUIRED=parking.REQUIRED|NEW_CPU_SOURCES
COMMON=tuple(k for k in parking.COMMON if k not in (
    'prior_acceleration_reference','parking_design_reference'))+('prior_sleep_reference',)
PRIOR=ROOT/'logs/scan_assignment/20261024_cr12_root_link_sleep_state/attempt_01'
REFERENCE_FILES=frozenset(('preflight.json','result.json','supervisor_result.json','sleep_projection.json'))
FIRST_REASON='bounded_sleep_off_intervention'
require,exact=planar.require,planar.exact


def read_prior(frozen):
    refs=frozen.get('prior_sleep_reference') or {}
    require(set(refs)==REFERENCE_FILES,'Exact accepted compact sleep baseline bindings required')
    for name,digest in refs.items():require(planar.sha(PRIOR/name)==digest,'Historical sleep baseline changed: '+name)
    old=planar.read_json(PRIOR/'supervisor_result.json'); raw=old['transfer_validation']; sleep=raw['root_link_sleep_state']
    require(old['candidate']==single.contract.CANDIDATE and raw['errors']==[]
        and raw['valid_failure_prefix'] is True and sleep['independently_verified'] is True
        and sleep['transaction_status']=='COMPLETE' and sleep['sleep_state']=='API_REPORTED_TRUE'
        and sleep['original_source_status']=='PARTIAL' and old['resource_closeout_pass'] is False
        and old['all_owned_processes_exited'] is True and old['remaining_owned_pids']==[],
        'Accepted historical sleep co-occurrence/source failure/resource failure differs')
    projection=planar.read_json(PRIOR/'sleep_projection.json')
    require(projection['schema']=='cr12_root_link_sleep_state_projection_v1',
        'Historical compact sleep projection identity differs')
    return True


def validate_frozen(frozen,*,index=None):
    return planar.drive.validate_frozen(frozen,index=index,candidate_contract=contract,
        required_sources=REQUIRED,cpu_sources=NEW_CPU_SOURCES,reference_validator=read_prior,first_reason=FIRST_REASON)
def same_execution(left,right):return planar.drive.same_execution(left,right,common_keys=COMMON)
def admit_case(index,frozen,state,*,shared):
    return planar.drive.admit_case(index,frozen,state,shared=shared,candidate_contract=contract,
        common_keys=COMMON,reference_validator=read_prior,first_reason=FIRST_REASON)
def interval_contract(callbacks=None):return planar.interval_contract(callbacks,candidate_contract=contract)
def hydrate(entry,attempt):return planar.hydrate(entry,attempt,candidate_contract=contract)
def raw_checks(entry,attempt,*,shared):return planar.raw_checks(entry,attempt,shared=shared,candidate_contract=contract)
def completion_checks(entry,outer,attempt,*,shared):
    return planar.completion_checks(entry,outer,attempt,shared=shared,candidate_contract=contract,reference_validator=read_prior)


def outcome(entry,outer):
    value=parking.outcome(entry,outer); raw=outer.get('transfer_validation') or {}
    evidence=raw.get('sleep_off_intervention') or {}; verified=evidence.get('independently_verified') is True and not raw.get('errors')
    points=evidence.get('sleep_observations') or []
    false_points=bool(points) and all(p.get('sleep_state')=='API_REPORTED_FALSE' for p in points)
    full=raw.get('protocol_complete') is True
    supported=verified and full and evidence.get('fixed_rows_observed')==[919,1023] and false_points
    value.update(sleep_off_intervention=evidence,intervention_evidence_verified=verified,
        sleep_off_bypass_candidate='SUPPORTED_IN_THIS_BOUNDED_RUN' if supported else 'NOT_ESTABLISHED',
        diagnostic_success=verified and (full or raw.get('valid_failure_prefix') is True),
        original_business_complete=full,actual_arm_enable=False,control_authority='NONE',
        canonical_source='NOT_SELECTED',unique_sleep_cause_confirmed=False)
    if verified and (full or raw.get('valid_failure_prefix') is True):
        value.update(milestone_stop_required=True,milestone_state='MILESTONE_STOP',
            milestone_reason='bounded_sleep_off_intervention_obtained',
            constructor_recovery_eligible=False,engineering_recovery_eligible=False)
    return value


def _stopped_timing(timing):
    require(type(timing.get('identity',{}).get('stage_id')) is int and timing['identity']['stage_id']>0
        and timing['identity'].get('playing') is False and bool(timing['identity'].get('stage'))
        and timing.get('play_armed') is False
        and all(type(timing.get('clock',{}).get(k)) is int and timing['clock'][k]==0
            for k in ('pre_count','post_count','pending'))
        and timing.get('simulation_view_creations')==timing.get('source_tensor_start')==0
        and all(timing.get(k) is True for k in ('runtime_simulation_view_absent','runtime_native_view_absent',
            'source_simulation_view_absent','source_native_view_absent')),
        'Sleep override was not established before first PLAY/native initialization')


def review_override(entry,rows,*,candidate_contract=contract):
    applied=[r for r in rows if r.get('event')=='sleep_off_override_applied']
    verified=[r for r in rows if r.get('event')=='sleep_off_override_verified']
    require(len(applied)==len(verified)==1,'One applied and one pre-PLAY sleep override verification required')
    first,last=applied[0],verified[0]; record=first['override']; current=last['verification']
    path=entry['runtime']['mounted_backend']['identity']['articulation']['prim_paths']
    require(len(path)==1 and record['schema']=='cr12_articulation_sleep_off_override_v1'
        and record['profile']==candidate_contract.CANDIDATE and record['status']=='CONFIGURED'
        and record['prim_path']==path[0] and record['attribute_full_name']=='physxArticulation:sleepThreshold'
        and record['property_path']==path[0]+'.physxArticulation:sleepThreshold'
        and record['binding']['articulation_roots']==path and record['binding']['agv_path']==path[0]
        and record['binding']['prim_path']==path[0]
        and all(s in record['binding']['applied_schemas'] for s in ('PhysicsArticulationRootAPI','PhysxArticulationAPI')),
        'Sleep override object/schema/property differs from actual current articulation')
    before=record['before']; after=record['after']
    require(type(before['value']) in (int,float) and math.isfinite(before['value']) and before['value']>0
        and before['type_name']==after['type_name']=='float' and after['value']==0. and after['authored'] is True
        and record['setter_count']==record['physical_property_write_count']==1
        and record['setter_succeeded'] is True and record['asset_save_calls']==0
        and record['session_layer'].startswith('anon:') and record['session_layer']!=record['stage_root_layer']
        and record['edit_target_restored'] is True and record['edit_target_before']==record['edit_target_after']
        and exact(record['other_articulation_properties_before'],record['other_articulation_properties_after'])
        and record['non_target_articulation_unchanged'] is True,
        'The single effective pre-PLAY configuration difference was not established')
    _stopped_timing(record['timing']); _stopped_timing(current['timing'])
    require(exact(current['timing']['identity'],record['timing']['identity']),
        'Sleep override verification crossed the current stopped Stage')
    for view in (record['applied_readback'],current):
        opinion=view['session_opinion']
        require(view['status']=='VERIFIED' and view['snapshot']['value']==0.
            and view['snapshot']['authored'] is True and exact(view['binding'],record['binding'])
            and opinion['present'] is True and opinion['authored_default'] is True and opinion['value']==0.
            and opinion['layer_identifier']==record['session_layer'] and view['session_is_strongest'] is not False
            and view['edit_target']==record['edit_target_before']
            and view['non_target_articulation_unchanged'] is True
            and exact(view['other_articulation_properties'],record['other_articulation_properties_before']),
            'Session opinion, restored edit target or non-target articulation properties changed')
    play=[r for r in rows if r.get('event')=='play_armed']
    creates=[r for r in rows if r.get('event')=='simulation_view_create_attempt']
    require(len(play)==len(creates)==1
        and first['journal_sequence']<last['journal_sequence']<play[0]['journal_sequence']<creates[0]['journal_sequence']
        and all(exact(play[0]['identity'].get(k),v) for k,v in record['timing']['identity'].items() if k!='playing'),
        'Sleep intervention/verification did not precede the one PLAY and native view creation')
    return dict(independently_verified=True,status='COMPOSED_CONFIGURATION_ESTABLISHED',
        prim_path=path[0],attribute_full_name=record['attribute_full_name'],before=copy.deepcopy(before),
        after=copy.deepcopy(after),session_layer=record['session_layer'],edit_target_restored=True,
        setter_count=1,asset_save_calls=0,pre_play_and_native_creation=True,
        non_target_articulation_unchanged=True,native_parameter_readback='NOT_PERFORMED',
        raw_refs=[dict(event=r['event'],journal_sequence=r['journal_sequence']) for r in (first,last)])


def _comparison_summary(points,*,domain):
    """Independent float64 calculations from authenticated original packets."""
    value=dict(comparison_domain=domain,observed_rows=0,first_row=None,last_row=None,
        first_exact_inequality=None,first_original_threshold_exceeded=None,first_all_links_zero=None,
        exact_inequality_rows=0,original_threshold_exceeded_rows=0,all_links_zero_rows=0,
        max_abs=0.,linear_max_abs_mps=0.,angular_max_abs_rps=0.,max_difference_by_component=[0.]*6)
    for row,sample,reference in points:
        root=np.asarray(sample['root_com_velocity_w'],dtype=np.float64)
        links=np.asarray(sample['body_com_velocity_w'],dtype=np.float64); body=links[0]; difference=root-body
        require(root.shape==(6,) and links.shape==(7,6) and np.isfinite(root).all() and np.isfinite(links).all(),
            'Comparison requires complete finite original root/link packets')
        point=dict(row=row,clock=list(sample['clock']),root=root.tolist(),agv_link=body.tolist(),
            difference=difference.tolist(),native_sample_ref=copy.deepcopy(reference))
        value['observed_rows']+=1;value['last_row']=row
        if value['first_row'] is None:value['first_row']=row
        maximum=float(np.max(np.abs(difference)))
        value['max_abs']=max(value['max_abs'],maximum)
        value['linear_max_abs_mps']=max(value['linear_max_abs_mps'],float(np.max(np.abs(difference[:3]))))
        value['angular_max_abs_rps']=max(value['angular_max_abs_rps'],float(np.max(np.abs(difference[3:]))))
        value['max_difference_by_component']=np.maximum(value['max_difference_by_component'],np.abs(difference)).tolist()
        if np.any(root!=body):
            value['exact_inequality_rows']+=1
            if value['first_exact_inequality'] is None:value['first_exact_inequality']=copy.deepcopy(point)
        if maximum>1e-4:
            value['original_threshold_exceeded_rows']+=1
            if value['first_original_threshold_exceeded'] is None:value['first_original_threshold_exceeded']=copy.deepcopy(point)
        if np.all(links==0.):
            value['all_links_zero_rows']+=1
            if value['first_all_links_zero'] is None:
                value['first_all_links_zero']=dict(point,L0=links.tolist(),root_all_zero=bool(np.all(root==0.)))
    return value


def historical_comparison():
    old=planar.read_json(PRIOR/'supervisor_result.json');raw=old['transfer_validation']; sleep=raw['root_link_sleep_state']
    projection=planar.read_json(PRIOR/'sleep_projection.json')
    result=planar.read_json(PRIOR/'result.json')
    composed=result['carrier_configuration']['evidence']['geometry']['objects']['/World/CR12/agv'][
        'attributes']['physxArticulation:sleepThreshold']
    begin=next(r for r in projection['events'] if r['event']=='root_link_sleep_state_begin')
    return dict(evidence_role='ACCEPTED_HISTORICAL_COMPACT_COMPARISON_NOT_NEW_BASELINE_APP',
        baseline_profile=old['candidate'],sleep_threshold_native_value='UNKNOWN',
        sleep_threshold_preplay_composed_value=composed,
        sleep_threshold_source='result.json carrier_configuration.evidence.geometry.objects[/World/CR12/agv].attributes',
        sleep_threshold_source_role='HISTORICAL_PREPLAY_COMPOSED_USD_NOT_NATIVE_READBACK',
        sleep_threshold_property_stack='UNKNOWN',
        root_link_failure_row=sleep['trigger_row'],clock=sleep['trigger_clock'],R0=begin['R0'],L0=begin['L0'],
        first_comparison=sleep['first_comparison'],sleep_state=sleep['sleep_state'],
        original_source_status=sleep['original_source_status'],resource_closeout_pass=old['resource_closeout_pass'],
        actual_arm_enable=False,observations_are_not_atomic_with_velocity=True,
        new_query_schedule_differs=True,actual_responses_need_not_match_bitwise=True)


def review_intervention(entry,rows,samples,decisions,attempt,*,candidate_contract=contract,historical=True):
    summary=entry['runtime']['sleep_off_observations'];events={};sequence={}
    for fact in rows:
        events.setdefault(fact.get('event'),[]).append(fact)
        require(fact['journal_sequence'] not in sequence,'Duplicate raw journal sequence')
        sequence[fact['journal_sequence']]=fact
    require(not any(r.get('event','').startswith(('root_body_twist_reread_','root_link_sleep_state_')) for r in rows),
        'Sleep-off profile activated an old stop-on-query or velocity reread transaction')
    configuration=review_override(entry,rows,candidate_contract=candidate_contract)
    single._original_getter_order(events,samples)
    admission=events.get('task_station_planar_admission',[])
    require(len(admission)<=1,'Repeated fresh source admission')
    b=admission[0]['clock']['post_count'] if admission else None
    refs={tuple(r['sample']['clock']):dict(event=r['event'],journal_sequence=r['journal_sequence'],
        clock=list(r['sample']['clock'])) for r in events.get('mounted_native_sample',[])}
    all_points=[];hook_points=[]
    for sample,decision in zip(samples,decisions):
        row=0 if b is None or sample['clock'][0]<=b else sample['clock'][0]-b
        point=(row,sample,refs[tuple(sample['clock'])]);all_points.append(point)
        observed=decision['evidence'].get('sleep_off_comparison_observed') is True
        if observed:
            require(b is not None and 903<=row<=1023,'Sleep comparison escaped parking observation domain')
            hook_points.append(point)
        if b is not None and 903<=row<=1023 and decision['evidence']['status']=='COMPLETE':
            require(observed,'Complete parking source skipped its intervention comparison')
    compared=_comparison_summary(hook_points,domain=observation.COMPARISON_DOMAIN)
    require(exact(summary['comparison_summary'],compared),'Sleep-off original packet comparison summary differs')
    require(summary['schema']==observation.SCHEMA and summary['profile']==candidate_contract.CANDIDATE
        and summary['fixed_rows']==[919,1023] and summary['query_limit']==3,
        'Sleep-off query schedule/profile changed')
    expected=[];first_hard=compared['first_original_threshold_exceeded']
    for row,sample,ref in hook_points:
        if row in (919,1023) or first_hard is not None and row==first_hard['row']:
            expected.append(row)
    points=summary['observations'];begins=events.get(observation.EVENT_PREFIX+'begin',[])
    require([p['row'] for p in points]==expected and len(points)==len(begins)<=3
        and len(expected)==len(set(expected)),'Fixed/fault-associated sleep queries were skipped, duplicated or added')
    reviewed=[]
    for ordinal,(point,begin) in enumerate(zip(points,begins),1):
        row=point['row'];index=next(i for i,s in enumerate(samples) if s['clock'][0]==b+row)
        scope,ctx,current,decision,comparison=single._first_read(entry,events,sequence,
            samples[:index+1],decisions[:index+1],begin,attempt,b,candidate_contract=candidate_contract,
            first_validator=lambda first,scope:query.validate_first(first,scope,expected_profile=candidate_contract.CANDIDATE),
            require_first_difference=False)
        applied_identity=events['sleep_off_override_applied'][0]['override']['timing']['identity']
        require(all(exact(ctx['identity'].get(k),v) for k,v in applied_identity.items() if k!='playing'),
            'Sleep query is not on the Stage bearing this configuration intervention')
        reason='FIXED_ROW' if row in (919,1023) else 'ORIGINAL_ROOT_BODY_THRESHOLD_EXCEEDED'
        require(point['ordinal']==scope['observation_ordinal']==ordinal and point['clock']==list(current['clock'])
            and point['observation_reason']==scope['observation_reason']==reason
            and scope['original_threshold_exceeded'] is (comparison['max_abs']>1e-4),
            'Sleep observation reason/ordinal/original threshold comparison differs')
        transaction=[r for r in rows if r.get('event','').startswith(observation.EVENT_PREFIX)
            and r.get('scope',{}).get('observation_ordinal')==ordinal]
        facts=single._review_query_events(point,rows,transaction,begin,scope,ctx,current,decision,
            event_prefix=observation.EVENT_PREFIX,event_schema=observation.SCHEMA)
        require(exact(point['refs'],[dict(event=r['event'],journal_sequence=r['journal_sequence']) for r in transaction])
            and exact(decision['evidence'].get('sleep_off_observation'),point),
            'Per-boundary sleep observation differs from its final source decision')
        source_status=single._guard_review(point,decision['evidence'],comparison)
        reviewed.append(dict(row=row,clock=list(current['clock']),observation_reason=reason,
            original_source_status=source_status,original_guard=copy.deepcopy(point['original_guard']),
            first_comparison=comparison,raw_refs=copy.deepcopy(point['refs']),**facts))
    diagnostics=[r for r in rows if r.get('event','').startswith(observation.EVENT_PREFIX)]
    require(len(diagnostics)==sum(len(p['refs']) for p in points),'Unbound sleep observation events exist')
    totals={key:sum(p['counts'][key] for p in points) for key in ('attempted','returned','exception')}
    native={key:sum(p['native_counts'][key] for p in points) for key in totals}
    require(exact(summary['total_counts'],totals) and exact(summary['total_native_counts'],native)
        and native['attempted']<=3 and all(summary[k]==0 for k in ('extra_velocity_getters','extra_physics','extra_update')),
        'Total sparse query or zero extra-read/physics accounting differs')
    fixed=[row for row in (919,1023) if row in expected];missing=[row for row in (919,1023) if row not in expected]
    require(summary['fixed_rows_observed']==fixed and summary['missing_fixed_rows']==missing,
        'Actual sparse fixed-row coverage was relabelled')
    terminal=None if not samples else query.plain(dict(clock=samples[-1]['clock'],root_pose=samples[-1]['root_pose'],
        root_com_velocity_w=samples[-1]['root_com_velocity_w'],agv_com_velocity_w=samples[-1]['body_com_velocity_w'][0],
        q=samples[-1]['q'],dq=samples[-1]['dq']))
    joints=None if not hook_points else dict(
        observation_domain=observation.COMPARISON_DOMAIN,
        max_abs_q_rad=np.max(np.abs(np.asarray([s['q'] for _,s,_ in hook_points])),axis=0).tolist(),
        max_abs_dq_rad_s=np.max(np.abs(np.asarray([s['dq'] for _,s,_ in hook_points])),axis=0).tolist())
    return dict(independently_verified=True,configuration=configuration,sleep_observations=reviewed,
        total_counts=totals,total_native_counts=native,fixed_rows_observed=fixed,missing_fixed_rows=missing,
        parking_domain_comparison=compared,
        all_source_comparison=_comparison_summary(all_points,domain='ALL_ACQUIRED_ORIGINAL_SOURCE_PACKETS'),
        terminal_original_sample=terminal,parking_native_joint_peaks=joints,
        historical_baseline=historical_comparison() if historical else None,extra_velocity_getters=0,extra_update=0,extra_physics=0,
        original_guard_not_run=bool(reviewed and reviewed[-1]['clock']==list(samples[-1]['clock'])
            and reviewed[-1]['original_guard']['writer_status']=='NOT_RUN'),
        continuous_sleep_absence='NOT_ESTABLISHED',canonical_source='NOT_SELECTED',actual_arm_enable=False)

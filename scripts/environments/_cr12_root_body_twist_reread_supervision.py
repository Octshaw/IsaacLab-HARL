"""Independent original-packet and one-transaction review after owned exit."""
import copy
from pathlib import Path
import numpy as np

import _cr12_root_body_twist_reread_profile as contract
import _cr12_root_body_twist_reread as diagnostic
import _cr12_task_station_planar_supervision as planar
import _cr12_task_station_parking_observation_supervision as parking

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_root_body_twist_reread.py'
SELF = 'scripts/environments/supervise_cr12_root_body_twist_reread.py'
HELPER = 'scripts/environments/_cr12_root_body_twist_reread_supervision.py'
NEW_CPU_SOURCES = parking.NEW_CPU_SOURCES | {ENTRY,SELF,HELPER,
    'scripts/environments/_cr12_root_body_twist_reread.py',
    'scripts/environments/_cr12_root_body_twist_reread_profile.py',
    'scripts/environments/_cr12_mounted_numpy_adapter.py',
    'scripts/environments/_cr12_task_station_planar_runtime.py',
    'scripts/environments/_cr12_task_station_planar_contract.py',
    'scripts/environments/_cr12_task_station_planar_handoff.py',
    'scripts/environments/supervise_cr12_carrier_poisson_reference.py'}
REQUIRED = parking.REQUIRED | NEW_CPU_SOURCES
NEW_CPU_SOURCES |= {'source/isaaclab_tasks/test/test_cr12_root_body_twist_reread_'+name+'.py'
    for name in ('capture','runtime','supervision','registration')}
REQUIRED |= NEW_CPU_SOURCES
COMMON = tuple(k for k in parking.COMMON if k not in (
    'prior_acceleration_reference','parking_design_reference')) + (
    'prior_parking_reference','reread_design_reference')
PRIOR = ROOT/'logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02'
DESIGN = ROOT/'logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro'
REFERENCE_FILES = frozenset(('preflight.json','result.json','supervisor_result.json','parking_analysis.json'))
DESIGN_FILES = frozenset(('twist_probe_candidate.py','check_candidate.py','cpu_results_03.json',
    'twist_evidence.json','original_check_results.json','source_audit.json'))
FIRST_REASON = 'bounded_root_body_twist_reread'
require, exact = planar.require, planar.exact


def read_prior(frozen):
    for field,folder,names in (('prior_parking_reference',PRIOR,REFERENCE_FILES),
            ('reread_design_reference',DESIGN,DESIGN_FILES)):
        refs=frozen.get(field) or {}
        require(set(refs)==names,'Exact direct prerequisite bindings required: '+field)
        for name,digest in refs.items():
            require(planar.sha(folder/name)==digest,'Historical prerequisite changed: '+name)
    outer=planar.read_json(PRIOR/'supervisor_result.json'); old=outer['transfer_validation']
    require(outer['candidate']==parking.contract.CANDIDATE and old['complete'] is False
        and old['valid_failure_prefix'] is True and old['source_samples']==920
        and old['observed_native_samples']==921 and old['first_physical_failure']['row']==919
        and old['counts']['consumed_targets']==903 and old['counts']['no_submission_intervals']==15
        and old['parking']['observed_count']==16 and old['parking']['passed'] is False
        and outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids']==[],
        'Accepted original source failure or resource facts differ')
    cpu=planar.read_json(DESIGN/'cpu_results_03.json')
    require(cpu['status']=='PASS' and cpu['case_count']==39 and cpu['source_unchanged'] is True
        and cpu['source_sha256']=={n:planar.sha(DESIGN/n) for n in ('twist_probe_candidate.py','check_candidate.py')}
        and planar.read_json(DESIGN/'original_check_results.json')['status']=='PASS',
        'Final 03 diagnostic candidate or original arithmetic evidence differs')
    return True


def validate_frozen(frozen, *, index=None):
    return planar.drive.validate_frozen(frozen,index=index,candidate_contract=contract,
        required_sources=REQUIRED,cpu_sources=NEW_CPU_SOURCES,reference_validator=read_prior,first_reason=FIRST_REASON)
def same_execution(left,right):return planar.drive.same_execution(left,right,common_keys=COMMON)
def admit_case(index,frozen,state,*,shared):
    return planar.drive.admit_case(index,frozen,state,shared=shared,candidate_contract=contract,
        common_keys=COMMON,reference_validator=read_prior,first_reason=FIRST_REASON)
def interval_contract(callbacks=None):return planar.interval_contract(callbacks,candidate_contract=contract)
def hydrate(entry,attempt):return planar.hydrate(entry,attempt,candidate_contract=contract)
def raw_checks(entry,attempt,*,shared):
    return planar.raw_checks(entry,attempt,shared=shared,candidate_contract=contract)
def completion_checks(entry,outer,attempt,*,shared):
    return planar.completion_checks(entry,outer,attempt,shared=shared,
        candidate_contract=contract,reference_validator=read_prior)


def outcome(entry,outer):
    value=parking.outcome(entry,outer)
    raw=outer.get('transfer_validation') or {}; evidence=raw.get('root_body_twist_reread') or {}
    verified=evidence.get('independently_verified') is True and not raw.get('errors')
    capture=verified and evidence.get('transaction_status')=='COMPLETE'
    endpoint=verified and evidence.get('trigger_status')=='OBSERVED'
    no_trigger=verified and evidence.get('trigger_status')=='NOT_REPRODUCED'
    value.update(root_body_twist_reread=evidence,diagnostic_success=capture,
        diagnostic_capture_complete=capture,original_business_complete=raw.get('protocol_complete') is True,
        original_source_status=evidence.get('original_source_status','UNKNOWN'),
        canonical_source='NOT_SELECTED',backend_update_generation='UNKNOWN')
    if endpoint or no_trigger:
        value.update(milestone_stop_required=True,milestone_state='MILESTONE_STOP',
            milestone_reason='bounded_root_body_twist_diagnostic_endpoint' if endpoint else 'not_reproduced_in_this_run',
            constructor_recovery_eligible=False,engineering_recovery_eligible=False)
    return value


def _returned_array(packet,kind):
    descriptor=packet['descriptor']; values=np.asarray(packet['values'],dtype=np.float64)
    require(descriptor.get('dtype')=='float32' and descriptor.get('device')=='cpu'
        and descriptor.get('shape')==list(diagnostic.SHAPES[kind])
        and values.shape==diagnostic.SHAPES[kind] and np.isfinite(values).all(),
        'Diagnostic return does not have its required finite native shape/dtype')
    result=values.astype(np.float32)
    require(np.array_equal(result.astype(np.float64),values),'Diagnostic float32 values changed precision')
    return result


def _buffer_checks(evidence,originals):
    require(set(evidence)=={'root','link'},'Buffer observation sides differ')
    for kind,value in evidence.items():
        if value.get('status')=='UNKNOWN':
            require(bool(value.get('reason') or value.get('error')),'Unknown buffer lacks reason')
            continue
        current=_returned_array(value['packet'],kind)
        delta=diagnostic.comparison(current,originals[kind])
        require(exact(value['comparison'],delta) and value['status']==(
            'UNCHANGED' if delta['exact_equal'] else 'CHANGED'),'Buffer stability projection differs')


def review_transaction(entry,rows,samples,decisions,attempt):
    """Additional review after original native packets have been reconstructed.

    This function alone does not authenticate all source guards; the caller
    still runs the unchanged source/route reviewer on the original samples.
    """
    runtime=entry['runtime']; summary=runtime['root_body_twist_reread']
    events={}; sequence={}
    for item in rows:
        events.setdefault(item.get('event'),[]).append(item)
        require(item['journal_sequence'] not in sequence,'Repeated diagnostic journal sequence')
        sequence[item['journal_sequence']]=item
    diagnostics=[r for r in rows if r.get('event','').startswith(diagnostic.EVENT_PREFIX)]
    admissions=events.get('task_station_planar_admission',[])
    require(len(admissions)<=1,'Repeated admission before diagnostic')
    b=admissions[0]['clock']['post_count'] if admissions else None
    begins=events.get(diagnostic.EVENT_PREFIX+'begin',[])
    require(len(begins)<=1,'Diagnostic transaction restarted')
    require(summary['profile']==contract.CANDIDATE and summary['planned_source_limit']==1027
        and summary['planned_legacy_callback_expected']==(None if b is None else b+1023),
        'Diagnostic profile or planned full-window extent differs')
    # These remain the eight original business getters; rereads have their own
    # namespace and cannot overwrite the source packet/cache accounting.
    updates=[r for r in events.get('mounted_native_call',[]) if r.get('scope')=='simulation'
        and r.get('api')=='update_articulations_kinematic']
    require(len(updates)==len(samples),'Diagnostic added or removed a source synchronization')
    all_getters=[r for r in events.get('mounted_native_getter',[]) if r.get('scope')=='articulation'
        and r.get('api') in planar.native.GETTERS]
    # initialize() has one parameter COM acquisition before the first provider
    # synchronization. It remains independently checked by the old parameter
    # reviewer; it is not one of the eight source getters and is not discarded.
    parameters=[r for r in all_getters if r['journal_sequence']<updates[0]['journal_sequence']]
    require(len(parameters)==1 and parameters[0]['api']=='get_coms',
        'Initial parameter COM acquisition changed')
    original_getters=[r for r in all_getters if r['journal_sequence']>updates[0]['journal_sequence']]
    keys=[(tuple(r['before_clock']),r['api']) for r in original_getters]
    require(len(keys)==len(set(keys))==8*len(samples),'Original eight-getter grouping changed')
    groups={}
    for row in original_getters:groups.setdefault(tuple(row['before_clock']),[]).append(row)
    for sample,update in zip(samples,updates):
        group=groups.get(tuple(sample['clock']),[])
        require([r['api'] for r in group]==list(planar.native.GETTERS)
            and update['journal_sequence']<group[0]['journal_sequence'],
            'Original synchronization/eight-getter first-read order changed')
    if not begins:
        require(not diagnostics,'Partial diagnostic events lack their first-read record')
        all_complete=all(d['evidence']['status']=='COMPLETE' for d in decisions)
        full=b is not None and samples[-1]['clock'][0]==b+1023 and all_complete
        for sample,decision in zip(samples,decisions):
            if b is not None and 903<=sample['clock'][0]-b<=1023 and decision['evidence']['status']=='COMPLETE':
                require(np.array_equal(sample['root_com_velocity_w'],sample['body_com_velocity_w'][0]),
                    'Complete source skipped an in-range first exact difference')
        expected='NOT_REPRODUCED' if full else 'NOT_REACHED'
        require(summary['trigger_status']==expected and summary['triggered'] is False
            and summary['transaction_status']=='NOT_RUN','No-trigger coverage was relabelled')
        return dict(independently_verified=True,trigger_status=expected,transaction_status='NOT_RUN',
            diagnostic_conclusion=expected,
            original_source_status=summary['original_source_status'],extra_getters=0,
            extra_physics=0,extra_update=0,canonical_source='NOT_SELECTED')
    begin=begins[0]; scope=begin['scope']; ctx=scope['context']
    diagnostic.validate_context(ctx,ctx)
    clock=[ctx['clock']['post_count'],ctx['clock']['completed_time_s']]
    require(scope['profile']==contract.CANDIDATE and scope['attempt_id']==Path(attempt).name
        and b==scope['baseline_completed'] and scope['relative_row']==clock[0]-b
        and 903<=scope['relative_row']<=1023,'Diagnostic scope/attempt/fresh row differs')
    require(samples[-1]['clock'][0]==clock[0],'Acquisition continued after diagnostic trigger')
    current=samples[-1]; decision=decisions[-1]; ev=decision['evidence']
    require(exact(current['clock'],clock) and exact(ev['sample'],diagnostic.plain(current)),
        'Original sample was replaced after the reread')
    native_ref=scope['native_sample_ref']; native_row=sequence[native_ref['journal_sequence']]
    require(native_ref['event']==native_row['event']=='mounted_native_sample'
        and exact(native_row['sample'],diagnostic.plain(current))
        and native_row['journal_sequence']<begin['journal_sequence']<decision['journal_sequence'],
        'First native sample reference or transaction order differs')
    owners=[r for r in events.get('sequential_legacy_entry',[]) if r['owner_token']==ctx['owner']['owner_token']]
    require(len(owners)==1 and all(exact(owners[0].get(k),v) for k,v in ctx['owner'].items())
        # The admitted owner identity includes the observed `playing` fact;
        # runtime.identity is the static Stage/scene/generation identity.
        and all(exact(owners[0]['identity'].get(k),v) for k,v in ctx['identity'].items())
        and owners[0]['identity'].get('playing') is True
        and exact(owners[0]['view_identity'],ctx['view_identity'])
        and owners[0]['journal_sequence']<begin['journal_sequence'],
        'Diagnostic context is not the actual admitted owner/Stage/view/PLAY boundary')
    mapping=scope['mapping']; identity=current['identity']; body_ids=identity['body_indices']
    require(mapping['body_indices']==body_ids and mapping['root_body_index']==body_ids[0]
        and mapping['body_paths']==identity['body_paths'] and mapping['root_path']==identity['root_paths'][0]
        and mapping['body_paths'][body_ids[0]]==mapping['root_path']
        and mapping['frame']=='world' and mapping['reference_point']=='COM'
        and mapping['linear_unit']=='m/s' and mapping['angular_unit']=='rad/s'
        and mapping['native_view_id']==runtime['mounted_backend']['identity']['articulation']['native_view_id'],
        'Diagnostic reference point/name/path/native body mapping changed')
    first={}; originals={}
    for kind in ('root','link'):
        saved=begin['first'][kind]; ref=saved['raw_ref']; raw=sequence[ref['journal_sequence']]
        require(ref['event']==raw['event']=='mounted_native_getter' and raw['scope']=='articulation'
            and raw['api']==saved['api']==diagnostic.APIS[kind]
            and exact(saved['packet'],raw['packet'])
            and raw['before_clock']==raw['after_clock']==saved['before_clock']==saved['after_clock']==clock
            and raw['journal_sequence']<native_row['journal_sequence']
            and raw['legacy_owner_token']==raw['legacy_accepted_sequence']==ctx['owner']['owner_token'],
            'Diagnostic first read lacks its original getter packet/owner/clock')
        originals[kind]=planar.mounted._array(raw['packet'],diagnostic.SHAPES[kind]).astype(np.float32)
        first[kind]=dict(saved,value=originals[kind])
    diagnostic.validate_first(first,scope)
    require(exact(begin['R0'],originals['root'].tolist()) and exact(begin['L0'],originals['link'].tolist())
        and np.array_equal(originals['root'][0].astype(float),current['root_com_velocity_w'])
        and np.array_equal(originals['link'][0,body_ids].astype(float),current['body_com_velocity_w'])
        and exact(begin['sample_before'],diagnostic.plain(current))
        and begin['sample_sha256']==diagnostic.sample_digest(current)
        and begin['source_state']=='PENDING_ORIGINAL_GUARDS','Original first-read copy or pending state changed')
    comparisons=diagnostic.compare_values(originals['root'],originals['link'],index=body_ids[0])
    require(not comparisons['R0_minus_L0_AGV']['exact_equal']
        and exact(begin['first_comparison'],comparisons['R0_minus_L0_AGV']),
        'Trigger is not the exact original finite numerical difference')
    for sample,d in zip(samples[:-1],decisions[:-1]):
        if 903<=sample['clock'][0]-b<=1023:
            require(np.array_equal(sample['root_com_velocity_w'],sample['body_com_velocity_w'][0]),
                'Diagnostic skipped an earlier in-range numerical difference')
    allowed={'begin','buffer','attempt','returned','context','end','error','native_counts'}
    require(all(r['event'][len(diagnostic.EVENT_PREFIX):] in allowed for r in diagnostics),
        'Unexpected diagnostic native operation/event')
    for fact in diagnostics:
        require(fact['schema']==diagnostic.SCHEMA and exact(fact['scope'],scope)
            and fact['legacy_owner_token']==fact['legacy_accepted_sequence']==ctx['owner']['owner_token']
            and begin['journal_sequence']<=fact['journal_sequence']<decision['journal_sequence'],
            'Diagnostic event escaped its one owner transaction')
    attempts=events.get(diagnostic.EVENT_PREFIX+'attempt',[])
    returned=events.get(diagnostic.EVENT_PREFIX+'returned',[])
    contexts=events.get(diagnostic.EVENT_PREFIX+'context',[])
    endings=events.get(diagnostic.EVENT_PREFIX+'end',[]); errors=events.get(diagnostic.EVENT_PREFIX+'error',[])
    require([r['kind'] for r in attempts] in ([],['link'],['link','root']) and len(endings)<=1 and len(errors)<=1
        and not (endings and errors),'Repeated, reordered or contradictory diagnostic transaction')
    valid={}; counts={kind:dict(attempted=0,returned=0,exception=0) for kind in ('link','root')}
    unavailable_copies=set()
    last_sequence=begin['journal_sequence']; invalid_return=False; invalid_context=False
    for attempt_row in attempts:
        kind=attempt_row['kind']; counts[kind]['attempted']=1
        require(not invalid_return and not invalid_context and attempt_row['journal_sequence']>last_sequence
            and attempt_row['api']==diagnostic.APIS[kind],'Second read followed an invalid first read')
        diagnostic.validate_context(attempt_row['before_context'],ctx)
        ret=[r for r in returned if r['kind']==kind]; after=[r for r in contexts if r['kind']==kind]
        require(len(ret)<=1 and len(after)<=1,'Duplicate diagnostic return/context')
        if not ret:
            require(not after and kind==attempts[-1]['kind'] and not endings,
                'No-return getter was treated as a completed read')
            reported=(errors[0]['counts'][kind] if errors else {})
            if reported.get('returned')==1 and reported.get('exception')==0:
                # A native return can precede a failed CPU copy. It is a
                # counted return without a packet, never a reconstructed value.
                counts[kind]['returned']=1; unavailable_copies.add(kind)
            else: counts[kind]['exception']=1
            last_sequence=attempt_row['journal_sequence']; continue
        ret=ret[0]; counts[kind]['returned']=1
        evidence=ret['evidence']
        require(attempt_row['journal_sequence']<ret['journal_sequence']
            and evidence['api']==diagnostic.APIS[kind] and exact(evidence['before_context'],ctx)
            and evidence['after_context']['status']=='UNKNOWN'
            and evidence['array_validation']==evidence['context_validation']=='NOT_YET_VALIDATED',
            'Returned values were not preserved before their context/array validation')
        last_sequence=ret['journal_sequence']
        if after:
            after=after[0]; require(last_sequence<after['journal_sequence'],'Context preceded returned packet')
            last_sequence=after['journal_sequence']
            try: diagnostic.validate_context(after['after_context'],ctx)
            except diagnostic.RereadEvidenceError: invalid_context=True
        else: invalid_context=True
        try: valid[kind]=_returned_array(evidence['packet'],kind)
        except (ValueError,TypeError,KeyError): invalid_return=True
    require(len(returned)+len(unavailable_copies)==sum(x['returned'] for x in counts.values())
        and len(contexts)<=len(returned),'Unattempted diagnostic return/context')
    native_counts=events.get(diagnostic.EVENT_PREFIX+'native_counts',[])
    require(len(native_counts)==1,'Actual diagnostic getter counters missing or repeated')
    actual=native_counts[0]['native_counts']
    for kind in counts:
        require(set(actual[kind])=={'attempted','returned','exception'}
            and all(type(v) is int and 0<=v<=1 for v in actual[kind].values())
            and actual[kind]['attempted']==actual[kind]['returned']+actual[kind]['exception']
            and actual[kind]['attempted']<=counts[kind]['attempted']
            and actual[kind]['returned']==counts[kind]['returned'],
            'Raw native and diagnostic-port getter accounting differs')
    complete=bool(endings and len(valid)==2 and not invalid_return and not invalid_context)
    if endings:
        end=endings[0]
        require(complete and len(attempts)==2 and end['journal_sequence']>last_sequence
            and exact(actual,counts) and exact(end['counts'],counts),'Incomplete transaction labelled COMPLETE')
        comparisons=diagnostic.compare_values(originals['root'],originals['link'],index=body_ids[0],
            r1=valid['root'],l1=valid['link'])
        require(exact(end['comparisons'],comparisons) and end['original_sample_unchanged'] is True
            and end['sample_after_sha256']==diagnostic.sample_digest(current)
            and end['context_valid'] is True,'Comparison or immutable sample evidence differs')
        _buffer_checks(end['buffers_after'],originals)
    else:
        require(errors and errors[0]['journal_sequence']>=last_sequence
            and exact(errors[0]['counts'],counts),'Partial diagnostic lost its first error/counts')
        error=errors[0]
        comparisons=diagnostic.compare_values(originals['root'],originals['link'],index=body_ids[0],
            r1=valid.get('root'),l1=valid.get('link'))
        require(exact(error['comparisons'],comparisons)
            and error['comparison_domain']=='CPU_RECOMPUTED_FROM_ALREADY_COPIED_VALUES_NO_SOURCE_QUALIFICATION'
            and error['original_guard']=='NOT_RUN_BY_DIAGNOSTIC',
            'Partial copied-return comparison was lost or promoted to source qualification')
        _buffer_checks(error['buffers_after'],originals)
    buffers=events.get(diagnostic.EVENT_PREFIX+'buffer',[])
    require(len(buffers)==1 and buffers[0]['when']=='BEFORE_EXTRA_READS'
        and begin['journal_sequence']<buffers[0]['journal_sequence']
        and (not attempts or buffers[0]['journal_sequence']<attempts[0]['journal_sequence']),
        'Original first-read/buffer record was not saved before extra getters')
    _buffer_checks(buffers[0]['evidence'],originals)
    forbidden={'physics_pre','physics_post','mounted_native_call','mounted_native_getter',
        'simulation_view_create_attempt','task_station_planar_target_before'}
    last_diagnostic=max(r['journal_sequence'] for r in diagnostics)
    require(not any(r.get('event') in forbidden for r in rows
        if begin['journal_sequence']<r['journal_sequence']<=last_diagnostic),
        'Diagnostic inserted physics/update/business getter/control mutation')
    status='COMPLETE' if complete else 'PARTIAL'
    require(summary['trigger_status']=='OBSERVED' and summary['triggered'] is True
        and summary['transaction_status']==status and exact(summary['counts'],counts)
        and exact(summary['native_counts'],actual) and summary['trigger_clock']==clock
        and exact(ev['root_body_twist_reread'],summary),'Runtime diagnostic summary differs from durable facts')
    require(exact(summary['refs'],[dict(event=r['event'],journal_sequence=r['journal_sequence']) for r in diagnostics]),
        'Diagnostic summary references do not bind the durable transaction')
    guard=summary['original_guard']; source=ev.get('source_receipt')
    if not complete:
        require(guard['root_body_status']==guard['writer_status']=='NOT_RUN' and source is None,
            'Invalid diagnostic context granted original runtime source qualification')
    else:
        require(guard['writer_status'] in ('PASSED','FAILED'),'Original writer was skipped after valid diagnostic')
        if guard['writer_status']=='FAILED':
            require(exact(guard['error'],ev.get('error')),'Original writer error differs from durable source failure')
        before,after=guard['writer_checks_before'],guard['writer_checks_after']
        maximum=comparisons['R0_minus_L0_AGV']['max_abs']
        if (guard.get('error') or {}).get('details',{}).get('metric')=='root_body_twist_max_abs':
            err=guard['error']
            require(maximum>1e-4 and guard['root_body_status']==guard['writer_status']=='FAILED'
                and after['root_body']==before['root_body'] and source is None
                and err['category']=='MOBILE_NATIVE' and err['details']==dict(
                    metric='root_body_twist_max_abs',actual=maximum,threshold=1e-4)
                and exact(err,ev.get('error')),'Original consistency failure was replaced or restored by reread')
        elif guard['root_body_status']=='PASSED':
            require(maximum<=1e-4 and after['root_body']==before['root_body']+1,
                'Runtime root/body guard pass lacks counter/numeric evidence')
        else:
            # Position/rotation and identity may fail before the COM comparison.
            # The original raw reviewer independently reproduces that first error.
            require(guard['writer_status']=='FAILED' and guard['root_body_status']=='NOT_RUN'
                and after['root_body']==before['root_body'] and source is None
                and exact(guard['error'],ev.get('error')),
                'Earlier original writer failure was hidden or given source qualification')
        if guard['writer_status']=='PASSED': require(guard['error'] is None,'Passing writer has an original error')
    source_status='COMPLETE' if source is not None else 'PARTIAL'
    require(summary['original_source_status']==source_status,'Original source completeness was relabelled')
    return dict(independently_verified=True,trigger_status='OBSERVED',transaction_status=status,
        diagnostic_conclusion='CAPTURED' if complete else 'INCONCLUSIVE',
        original_source_status=source_status,original_guard=copy.deepcopy(guard),trigger_row=scope['relative_row'],
        trigger_clock=clock,comparisons=comparisons,counts=counts,native_counts=actual,
        diagnostic_endpoint=summary['endpoint_reached'],extra_getters=sum(x['attempted'] for x in actual.values()),
        extra_physics=0,extra_update=0,canonical_source='NOT_SELECTED',backend_update_generation='UNKNOWN',
        first_read_consistency_cpu=dict(max_abs=comparisons['R0_minus_L0_AGV']['max_abs'],limit=1e-4,
            status='PASS' if comparisons['R0_minus_L0_AGV']['max_abs']<=1e-4 else 'FAIL',
            evidence_role='CPU_RECOMPUTED_NOT_RUNTIME_QUALIFICATION'),
        raw_refs=[dict(event=r['event'],journal_sequence=r['journal_sequence']) for r in diagnostics])

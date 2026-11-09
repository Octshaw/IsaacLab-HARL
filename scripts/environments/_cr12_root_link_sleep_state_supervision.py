"""Independent review of original packets and one bound sleep-state query.

The existing source, route and closeout reviewers remain authoritative. This
module authenticates only the new diagnostic transaction from its durable rows.
It imports no native runtime and does not replay historical raw or CPU suites.
"""
import copy
from pathlib import Path
import numpy as np

import _cr12_root_link_sleep_state_profile as contract
import _cr12_root_link_sleep_state as diagnostic
import _cr12_task_station_planar_supervision as planar
import _cr12_task_station_parking_observation_supervision as parking

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_root_link_sleep_state.py'
SELF = 'scripts/environments/supervise_cr12_root_link_sleep_state.py'
HELPER = 'scripts/environments/_cr12_root_link_sleep_state_supervision.py'
NEW_CPU_SOURCES = {ENTRY, SELF, HELPER,
    'scripts/environments/_cr12_root_link_sleep_state.py',
    'scripts/environments/_cr12_root_link_sleep_state_profile.py',
    'scripts/environments/_cr12_mounted_numpy_adapter.py',
    'scripts/environments/_cr12_task_station_planar_runtime.py',
    'scripts/environments/_cr12_task_station_planar_contract.py',
    'scripts/environments/_cr12_task_station_planar_handoff.py',
    'scripts/environments/_cr12_task_station_planar_supervision.py',
    'scripts/environments/_cr12_acceleration_diagnostic_contract.py',
    'scripts/environments/_cr12_role_aware_closeout.py',
    'scripts/environments/supervise_cr12_carrier_poisson_reference.py',
    'scripts/environments/run_cr12_carrier_transfer.py',
    'scripts/environments/run_cr12_task_station_planar_motion.py'} | {
    'source/isaaclab_tasks/test/test_cr12_root_link_sleep_state_'+name+'.py'
    for name in ('capture','runtime','supervision','registration')}
REQUIRED = parking.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in parking.COMMON if k not in (
    'prior_acceleration_reference','parking_design_reference')) + (
    'prior_reread_reference','sleep_design_reference')
PRIOR = ROOT/'logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01'
REFERENCE_FILES = frozenset(('offline_review_01.json',))
DESIGN_FILES = frozenset((
    'logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/contract_evidence.json',
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261023/'
        'CR12_ROOT_LINK_VELOCITY_API_VALIDITY_AND_RECOVERY_PLAN.md'))
FIRST_REASON = 'bounded_root_link_sleep_state'
require, exact = planar.require, planar.exact


def read_prior(frozen):
    for field,folder,names in (('prior_reread_reference',PRIOR,REFERENCE_FILES),
            ('sleep_design_reference',ROOT,DESIGN_FILES)):
        refs=frozen.get(field) or {}
        require(set(refs)==names,'Exact accepted direct prerequisite bindings required: '+field)
        for name,digest in refs.items():
            require(planar.sha(folder/name)==digest,'Accepted prerequisite changed: '+name)
    old=planar.read_json(PRIOR/'offline_review_01.json')
    raw=old['review']['protocol_records']
    require(old['runtime_reexecuted'] is False and old['original_artifacts_unchanged'] is True
        and raw['errors']==[] and raw['valid_failure_prefix'] is True
        and raw['root_body_twist_reread']['independently_verified'] is True
        and raw['root_body_twist_reread']['transaction_status']=='COMPLETE'
        and raw['root_body_twist_reread']['original_source_status']=='PARTIAL'
        and old['outcome']['diagnostic_success'] is True,
        'Accepted reread capture or original source failure differs')
    evidence=planar.read_json(ROOT/next(n for n in DESIGN_FILES if n.endswith('.json')))
    require(evidence['scope']=='STATIC_ONLY_NOT_RUNTIME_OR_REVIEWER_REEXECUTION'
        and evidence['apps']==evidence['native_calls']==0
        and evidence['accepted_evidence']['source_status']=='PARTIAL',
        'Accepted version-matched contract evidence differs')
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
    raw=outer.get('transfer_validation') or {}; evidence=raw.get('root_link_sleep_state') or {}
    verified=evidence.get('independently_verified') is True and not raw.get('errors')
    capture=verified and evidence.get('transaction_status')=='COMPLETE'
    value.update(root_link_sleep_state=evidence,diagnostic_success=capture,
        diagnostic_capture_complete=capture,original_business_complete=raw.get('protocol_complete') is True,
        original_source_status=evidence.get('original_source_status','UNKNOWN'),
        canonical_source='NOT_SELECTED',actual_arm_enable=False,control_authority='NONE',
        constructor_recovery_eligible=False,engineering_recovery_eligible=False,
        milestone_stop_required=True,milestone_state='MILESTONE_STOP')
    if verified and evidence.get('trigger_status') in ('OBSERVED','NOT_REPRODUCED'):
        value['milestone_reason']=('bounded_root_link_sleep_state_endpoint'
            if evidence['trigger_status']=='OBSERVED' else 'not_reproduced_in_this_run')
    return value


def _original_getter_order(events,samples):
    updates=[r for r in events.get('mounted_native_call',[]) if r.get('scope')=='simulation'
        and r.get('api')=='update_articulations_kinematic']
    require(len(updates)==len(samples),'Sleep diagnostic added or removed a source synchronization')
    getters=[r for r in events.get('mounted_native_getter',[]) if r.get('scope')=='articulation'
        and r.get('api') in planar.native.GETTERS]
    parameters=[r for r in getters if r['journal_sequence']<updates[0]['journal_sequence']]
    require(len(parameters)==1 and parameters[0]['api']=='get_coms','Initial parameter COM acquisition changed')
    original=[r for r in getters if r['journal_sequence']>updates[0]['journal_sequence']]
    keys=[(tuple(r['before_clock']),r['api']) for r in original]
    require(len(keys)==len(set(keys))==8*len(samples),'Original eight-getter grouping changed or velocity reread added')
    groups={}
    for row in original:groups.setdefault(tuple(row['before_clock']),[]).append(row)
    for sample,update in zip(samples,updates):
        group=groups.get(tuple(sample['clock']),[])
        require([r['api'] for r in group]==list(planar.native.GETTERS)
            and update['journal_sequence']<group[0]['journal_sequence'],
            'Original synchronization/eight-getter first-read order changed')


def _first_read(entry,events,sequence,samples,decisions,begin,attempt,baseline,*,
        candidate_contract=contract,first_validator=diagnostic.validate_first,require_first_difference=True):
    runtime=entry['runtime']; scope=begin['scope']; ctx=scope['context']
    diagnostic.validate_context(ctx,ctx)
    clock=[ctx['clock']['post_count'],ctx['clock']['completed_time_s']]
    require(scope['profile']==candidate_contract.CANDIDATE and scope['attempt_id']==Path(attempt).name
        and baseline==scope['baseline_completed'] and scope['relative_row']==clock[0]-baseline
        and 903<=scope['relative_row']<=1023,'Diagnostic scope/attempt/fresh row differs')
    current=samples[-1]; decision=decisions[-1]; ev=decision['evidence']
    require(exact(current['clock'],clock) and exact(ev['sample'],diagnostic.plain(current)),
        'Source acquisition continued or original sample was replaced after query')
    ref=scope['native_sample_ref']; native_row=sequence[ref['journal_sequence']]
    require(ref['event']==native_row['event']=='mounted_native_sample'
        and exact(native_row['sample'],diagnostic.plain(current))
        and native_row['journal_sequence']<begin['journal_sequence']<decision['journal_sequence'],
        'First native sample reference or pre-query preservation differs')
    owners=[r for r in events.get('sequential_legacy_entry',[]) if r['owner_token']==ctx['owner']['owner_token']]
    require(len(owners)==1 and all(exact(owners[0].get(k),v) for k,v in ctx['owner'].items())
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
        and mapping['articulation_paths']==runtime['mounted_backend']['identity']['articulation']['prim_paths']
        and mapping['native_view_id']==runtime['mounted_backend']['identity']['articulation']['native_view_id'],
        'Original world-COM body/name/path/native view mapping changed')
    first={}; originals={}
    for kind in ('root','link'):
        saved=begin['first'][kind]; ref=saved['raw_ref']; raw=sequence[ref['journal_sequence']]
        require(ref['event']==raw['event']=='mounted_native_getter' and raw['scope']=='articulation'
            and raw['api']==saved['api']==diagnostic.APIS[kind] and exact(saved['packet'],raw['packet'])
            and raw['before_clock']==raw['after_clock']==saved['before_clock']==saved['after_clock']==clock
            and raw['journal_sequence']<native_row['journal_sequence']
            and raw['legacy_owner_token']==raw['legacy_accepted_sequence']==ctx['owner']['owner_token'],
            'First read lacks its original getter packet/owner/clock')
        originals[kind]=planar.mounted._array(raw['packet'],diagnostic.SHAPES[kind]).astype(np.float32)
        first[kind]=dict(saved,value=originals[kind])
    first_validator(first,scope)
    require(exact(begin['R0'],originals['root'].tolist()) and exact(begin['L0'],originals['link'].tolist())
        and np.array_equal(originals['root'][0].astype(float),current['root_com_velocity_w'])
        and np.array_equal(originals['link'][0,body_ids].astype(float),current['body_com_velocity_w'])
        and exact(begin['sample_before'],diagnostic.plain(current))
        and begin['sample_sha256']==diagnostic.sample_digest(current)
        and begin['source_state']=='PENDING_ORIGINAL_GUARDS','Original packet/copy or pending source state changed')
    comparison=diagnostic.comparison(originals['root'][0],originals['link'][0,body_ids[0]])
    require((not require_first_difference or not comparison['exact_equal'])
        and exact(begin['first_comparison'],comparison),
        'Trigger is not the exact original finite numerical difference')
    for sample in samples[:-1] if require_first_difference else ():
        if 903<=sample['clock'][0]-baseline<=1023:
            require(np.array_equal(sample['root_com_velocity_w'],sample['body_com_velocity_w'][0]),
                'Diagnostic skipped an earlier in-range numerical difference')
    return scope,ctx,current,decision,comparison


def _guard_review(summary,evidence,comparison):
    guard=summary['original_guard']; source=evidence.get('source_receipt')
    if summary['original_guard_allowed'] is not True:
        require(guard['root_body_status']==guard['writer_status']=='NOT_RUN' and source is None,
            'Invalid diagnostic context granted original runtime qualification')
    else:
        require(guard['writer_status'] in ('PASSED','FAILED'),'Optional UNKNOWN skipped the original writer')
        if guard['writer_status']=='FAILED':
            require(exact(guard['error'],evidence.get('error')),'Original writer error was replaced by sleep result')
        before,after=guard['writer_checks_before'],guard['writer_checks_after']
        maximum=comparison['max_abs']; error=guard.get('error') or {}
        if error.get('details',{}).get('metric')=='root_body_twist_max_abs':
            require(maximum>1e-4 and guard['root_body_status']==guard['writer_status']=='FAILED'
                and after['root_body']==before['root_body'] and source is None
                and error['category']=='MOBILE_NATIVE' and error['details']==dict(
                    metric='root_body_twist_max_abs',actual=maximum,threshold=1e-4),
                'Sleep result replaced or restored the original consistency failure')
        elif guard['root_body_status']=='PASSED':
            require(maximum<=1e-4 and after['root_body']==before['root_body']+1,
                'Original root/body pass lacks unchanged numerical and counter evidence')
        else:
            require(guard['writer_status']=='FAILED' and guard['root_body_status']=='NOT_RUN'
                and after['root_body']==before['root_body'] and source is None,
                'Earlier original writer error was hidden')
        if guard['writer_status']=='PASSED':require(guard['error'] is None,'Passing writer has an error')
    source_status='COMPLETE' if source is not None else 'PARTIAL'
    require(summary['original_source_status']==source_status,'Original source completeness was relabelled')
    return source_status


def _binding_review(binding,scope):
    """Check saved encoder provenance; never call the encoder/native API offline."""
    identity=scope['context']['identity']; mapping=scope['mapping']
    require(binding['stage_id']==identity.get('stage_id')
        and binding['body_path']==mapping['root_path']
        and binding['stage_id_source']=='runtime.identity.stage_id'
        and binding['body_path_source']=="info['body_paths']['agv']"
        and binding['encoder']=='PhysicsSchemaTools.sdfPathToInt'
        and binding['api']=='IPhysxSimulation.is_sleeping',
        'Sleep binding parameters or their current Stage/body/encoder provenance differ')
    if binding['valid']:
        encoded=binding['encoded_body_path']; encoding=binding['encoded_return']
        require(type(identity.get('stage_id')) is int and identity['stage_id']>0
            and mapping.get('articulation_paths')==[mapping['root_path']]
            and type(encoded) is int and 0<=encoded<2**64
            and encoding.get('type')=='builtins.int' and type(encoding.get('value')) is int
            and encoding['value']==encoded and binding.get('reason') is None,
            'Valid sleep binding lacks its actual integer Stage/path encoding or native root mapping')
    else:
        require(bool(binding.get('reason')),'Unavailable binding lacks its actual reason')


def review_transaction(entry,rows,samples,decisions,attempt):
    runtime=entry['runtime']; summary=runtime['root_link_sleep_state']; events={}; sequence={}
    for row in rows:
        events.setdefault(row.get('event'),[]).append(row)
        require(row['journal_sequence'] not in sequence,'Repeated journal sequence')
        sequence[row['journal_sequence']]=row
    diagnostics=[r for r in rows if r.get('event','').startswith(diagnostic.EVENT_PREFIX)]
    require(not any(r.get('event','').startswith('root_body_twist_reread_') for r in rows),
        'Sleep profile activated the old velocity reread transaction')
    _original_getter_order(events,samples)
    admissions=events.get('task_station_planar_admission',[])
    require(len(admissions)<=1,'Repeated fresh admission')
    b=admissions[0]['clock']['post_count'] if admissions else None
    require(summary['profile']==contract.CANDIDATE and summary['planned_source_limit']==1027
        and summary['planned_legacy_callback_expected']==(None if b is None else b+1023),
        'Sleep profile or planned original full-window extent differs')
    begins=events.get(diagnostic.EVENT_PREFIX+'begin',[])
    require(len(begins)<=1,'Sleep transaction restarted')
    if not begins:
        require(not diagnostics,'Sleep events lack preserved first reads')
        full=b is not None and samples[-1]['clock'][0]==b+1023 and all(
            d['evidence']['status']=='COMPLETE' for d in decisions)
        for sample,decision in zip(samples,decisions):
            if b is not None and 903<=sample['clock'][0]-b<=1023 and decision['evidence']['status']=='COMPLETE':
                require(np.array_equal(sample['root_com_velocity_w'],sample['body_com_velocity_w'][0]),
                    'Complete source skipped an in-range first exact difference')
        expected='NOT_REPRODUCED' if full else 'NOT_REACHED'
        require(summary['trigger_status']==expected and summary['triggered'] is False
            and summary['transaction_status']=='NOT_RUN' and summary['sleep_query']=='NOT_RUN'
            and summary['sleep_state']=='UNKNOWN'
            and summary.get('counts',dict(attempted=0,returned=0,exception=0))==dict(attempted=0,returned=0,exception=0)
            and summary.get('native_counts',dict(attempted=0,returned=0,exception=0))==dict(attempted=0,returned=0,exception=0),
            'No-trigger observation was relabelled or queried')
        return dict(independently_verified=True,trigger_status=expected,transaction_status='NOT_RUN',
            sleep_query='NOT_RUN',sleep_state='UNKNOWN',diagnostic_conclusion=expected,
            original_source_status=summary['original_source_status'],extra_velocity_getters=0,
            extra_physics=0,extra_update=0,canonical_source='NOT_SELECTED')
    begin=begins[0]
    scope,ctx,current,decision,comparison=_first_read(entry,events,sequence,samples,decisions,begin,attempt,b)
    facts=_review_query_events(summary,rows,diagnostics,begin,scope,ctx,current,decision)
    require(summary['trigger_status']=='OBSERVED' and summary['triggered'] is True
        and summary['trigger_clock']==list(current['clock'])
        and exact(summary['refs'],[dict(event=r['event'],journal_sequence=r['journal_sequence']) for r in diagnostics])
        and exact(decision['evidence']['root_link_sleep_state'],summary),
        'Sleep runtime projection differs from its durable transaction')
    source_status=_guard_review(summary,decision['evidence'],comparison)
    return dict(independently_verified=True,trigger_status='OBSERVED',
        diagnostic_conclusion='CAPTURED' if facts['transaction_status']=='COMPLETE' else 'INCONCLUSIVE',
        original_source_status=source_status,original_guard=copy.deepcopy(summary['original_guard']),
        trigger_row=scope['relative_row'],trigger_clock=list(current['clock']),first_comparison=comparison,
        diagnostic_endpoint=summary['endpoint_reached'],extra_velocity_getters=0,extra_physics=0,extra_update=0,
        canonical_source='NOT_SELECTED',backend_update_generation='UNKNOWN',
        raw_refs=copy.deepcopy(summary['refs']),**facts)


def _review_query_events(summary,rows,diagnostics,begin,scope,ctx,current,decision,*,
        event_prefix=diagnostic.EVENT_PREFIX,event_schema=diagnostic.SCHEMA):
    """Shared raw query/type/context audit; it never decides the trigger or source."""
    events={}
    for fact in diagnostics:events.setdefault(fact.get('event'),[]).append(fact)
    allowed={'begin','binding','attempt','returned','exception','context','end','error','unavailable','native_counts'}
    for fact in diagnostics:
        require(fact['event'][len(event_prefix):] in allowed
            and fact['schema']==event_schema and exact(fact['scope'],scope)
            and fact['legacy_owner_token']==fact['legacy_accepted_sequence']==ctx['owner']['owner_token']
            and begin['journal_sequence']<=fact['journal_sequence']<decision['journal_sequence'],
            'Sleep event escaped its one original owner transaction')
    def one(suffix,required=False):
        values=events.get(event_prefix+suffix,[])
        require(len(values)==1 if required else len(values)<=1,'Repeated or missing sleep '+suffix)
        return values[0] if values else None
    bound=one('binding'); attempt_row=one('attempt'); returned=one('returned')
    exception=one('exception'); context=one('context'); ending=one('end'); error=one('error')
    unavailable=one('unavailable'); counted=one('native_counts',True)
    require(bool(ending)^bool(error),'Sleep transaction lacks one terminal evidence record')
    terminal=ending or error
    require(terminal['journal_sequence']<counted['journal_sequence'], 'Native counts precede terminal sleep facts')
    counts=dict(attempted=int(attempt_row is not None),returned=int(returned is not None),exception=int(exception is not None))
    require(counts['attempted']==counts['returned']+counts['exception'],
        'Sleep call returned/exception accounting differs')
    actual=counted['native_counts']
    require(set(actual)==set(counts) and all(type(v) is int and 0<=v<=1 for v in actual.values())
        and actual['attempted']==actual['returned']+actual['exception']
        and actual['attempted']<=counts['attempted'] and actual['returned']==counts['returned']
        and actual['exception']<=counts['exception'] and exact(summary['native_counts'],actual)
        and exact(summary['counts'],counts) and exact(terminal['counts'],counts),
        'Actual native query count and durable transaction count differ')
    if actual['attempted']!=counts['attempted']:
        require(error and exception and exception['error']['category']=='ROOT_LINK_SLEEP_STATE_CONTEXT_INVALID',
            'Missing native invocation is not explained by an invalid owner port')
    binding=bound['binding'] if bound else None
    if bound:
        _binding_review(binding,scope)
        require(begin['journal_sequence']<bound['journal_sequence']<terminal['journal_sequence']
            and exact(summary['binding'],binding)
            and summary['query_available'] is bound['query_available']
            and summary['binding_valid'] is binding['valid'], 'Binding projection differs')
    raw_return=None
    if attempt_row:
        require(bound is not None and bound['query_available'] is True and binding['valid'] is True
            and exact(attempt_row['binding'],binding) and attempt_row['api']==diagnostic.QUERY_API
            and bound['journal_sequence']<attempt_row['journal_sequence'],
            'Sleep attempted with guessed, unavailable or unbound parameters')
        diagnostic.validate_context(attempt_row['before_context'],ctx)
        response=returned or exception
        require(attempt_row['journal_sequence']<response['journal_sequence']<terminal['journal_sequence']
            and exact(response['counts'],counts),'Raw return/exception was not saved before qualification')
        if returned:
            raw_return=returned['raw_return']
            require(type(raw_return.get('type')) is str and 'value' in raw_return
                and exact(summary['raw_return'],raw_return),'Actual raw return type/value was replaced')
        else:
            require(exception.get('error') and (error or exact(ending['error'],exception['error'])),
                'Native exception was erased or converted into a bool')
    else:
        require(returned is None and exception is None,'Unattempted query has a return')
    context_valid=False
    if context:
        require((returned or exception or unavailable)['journal_sequence']<context['journal_sequence']
            <terminal['journal_sequence'],'After context was read before saving raw result')
        try: diagnostic.validate_context(context['after_context'],ctx)
        except ValueError: pass
        else: context_valid=True
    if unavailable:
        require(bound is not None and attempt_row is None
            and (binding['valid'] is False or bound['query_available'] is False)
            and exact(unavailable['binding'],binding) and unavailable.get('error'),
            'Optional query unavailability was fabricated')
    query='RETURNED' if returned else 'EXCEPTION' if exception else 'NOT_AVAILABLE' if unavailable else 'NOT_RUN'
    actual_bool=raw_return is not None and raw_return.get('type')=='builtins.bool' and type(raw_return.get('value')) is bool
    if raw_return is not None and raw_return.get('type')=='builtins.bool':
        require(type(raw_return.get('value')) is bool,'Non-bool value was relabelled as actual bool')
    guard_allowed=bool(ending and context_valid and terminal.get('original_sample_unchanged') is True)
    state=('API_REPORTED_TRUE' if raw_return['value'] else 'API_REPORTED_FALSE') if (
        guard_allowed and actual_bool and binding and binding['valid']) else 'UNKNOWN'
    status='COMPLETE' if state!='UNKNOWN' else 'INCONCLUSIVE'
    require(summary['sleep_query']==terminal['sleep_query']==query
        and summary['sleep_state']==terminal['sleep_state']==state
        and summary['transaction_status']==status
        and summary['original_guard_allowed'] is guard_allowed
        and terminal['original_guard_allowed'] is guard_allowed
        and terminal['sample_after_sha256']==diagnostic.sample_digest(current)
        and terminal['original_sample_unchanged'] is True and summary['original_sample_unchanged'] is True,
        'Sleep classification, actual bool, context or original sample evidence differs')
    if ending:
        require(context_valid and ending['context_valid'] is True and summary['context_valid'] is True
            and ending['transaction_status']==status and exact(ending['raw_return'],raw_return)
            and exact(ending['binding'],binding),'Completed query context/result differs')
    else:
        require(error.get('error') and exact(summary['error'],error['error']),
            'Inconclusive query lost its original execution error')
        require(summary['context_valid'] is error['context_valid'],
            'Inconclusive context status differs from its durable error')
    forbidden={'physics_pre','physics_post','mounted_native_call','mounted_native_getter',
        'simulation_view_create_attempt','task_station_planar_target_before'}
    require(not any(r.get('event') in forbidden for r in rows
        if begin['journal_sequence']<r['journal_sequence']<=counted['journal_sequence']),
        'Sleep transaction inserted physics/update/velocity getter/control mutation')
    return dict(transaction_status=status,sleep_query=query,sleep_state=state,
        raw_return=copy.deepcopy(raw_return),binding=copy.deepcopy(binding),
        context_valid=summary['context_valid'],captured_context_matches=context_valid,
        original_sample_unchanged=True,original_guard_allowed=guard_allowed,
        counts=counts,native_counts=copy.deepcopy(counted['native_counts']))

"""Raw-first single-request review, sharing one physical/Camera journal decode."""
from __future__ import annotations
import copy
import math
from pathlib import Path
import _cr12_lifecycle_reconnection_profile as contract
import _cr12_hold_camera_supervision as hold
import _cr12_arm_positioning_supervision as arm
import _cr12_task_station_planar_supervision as planar

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_lifecycle_reconnection.py'
SELF='scripts/environments/supervise_cr12_lifecycle_reconnection.py'
HELPER='scripts/environments/_cr12_lifecycle_reconnection_supervision.py'
NEW_CPU_SOURCES=set(hold.NEW_CPU_SOURCES)|{ENTRY,SELF,HELPER}
NEW_CPU_SOURCES|={'scripts/environments/'+name+'.py' for name in (
    '_cr12_lifecycle_reconnection_profile','_cr12_lifecycle_reconnection_runtime',
    '_cr12_lifecycle_reconnection_bridge','_cr12_hold_camera_supervision')}
NEW_CPU_SOURCES|={'source/isaaclab_tasks/test/test_cr12_lifecycle_reconnection_supervision.py'}
REQUIRED=hold.REQUIRED|NEW_CPU_SOURCES
COMMON=tuple(k for k in hold.COMMON if k not in ('prior_arm_reference',
    'prior_arm_offline_review_reference','hold_camera_design_reference'))+(
        'prior_hold_camera_reference','lifecycle_design_reference')
PRIOR=ROOT/'logs/scan_assignment/20261025_cr12_hold_camera'
REFERENCE_FILES=frozenset(('attempt_02/preflight.json','attempt_02/result.json',
    'attempt_02/supervisor_result.json','repro/runtime_budget_closeout_summary.json'))
DESIGN=ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261028/CR12_SINGLE_REQUEST_EXECUTION_LIFECYCLE_RECONNECTION_PLAN.md'
FIRST_REASON='bounded_single_request_lifecycle_reconnection'
require,exact,events=hold.require,hold.exact,hold.events


def read_prior(frozen):
    refs=frozen.get('prior_hold_camera_reference') or {}
    require(set(refs)==REFERENCE_FILES,'Exact accepted hold/Camera direct bindings required')
    for name,digest in refs.items():require(planar.sha(PRIOR/name)==digest,'Accepted hold/Camera input changed: '+name)
    require(frozen.get('lifecycle_design_reference')==dict(path=DESIGN.relative_to(ROOT).as_posix(),
        sha256=planar.sha(DESIGN)),'Accepted lifecycle design binding differs')
    # Only the small accepted summary is decoded; historical raw and old full
    # physical transaction tables are not hydrated by this prerequisite check.
    accepted=planar.read_json(PRIOR/'repro/runtime_budget_closeout_summary.json')
    require(accepted['schema']=='cr12_hold_camera_runtime_budget_closeout_summary_v1',
        'Wrong accepted runtime summary')
    actual=next(a for a in accepted['attempts'] if a['attempt']=='attempt_02')
    require(actual['review']['complete'] is True and actual['review']['protocol_complete'] is True
        and actual['review']['errors']==[] and actual['entry_result_sha256_matches'] is True,
        'Accepted physical hold/Camera result not established')
    for item in accepted['inputs']:
        if item['path'] in refs:
            require(item['sha256']==refs[item['path']],'Accepted summary original identity differs')
    return True


def validate_frozen(frozen,*,index=None):
    return planar.drive.validate_frozen(frozen,index=index,candidate_contract=contract,
        required_sources=REQUIRED,cpu_sources=NEW_CPU_SOURCES,
        reference_validator=read_prior,first_reason=FIRST_REASON)


def same_execution(left,right):return planar.drive.same_execution(left,right,common_keys=COMMON)
def admit_case(index,frozen,state,*,shared):
    return planar.drive.admit_case(index,frozen,state,shared=shared,candidate_contract=contract,
        common_keys=COMMON,reference_validator=read_prior,first_reason=FIRST_REASON)
def interval_contract(callbacks=None):return planar.interval_contract(callbacks,candidate_contract=contract)
def hydrate(entry,attempt):return planar.hydrate(entry,attempt,candidate_contract=contract)
def completion_checks(entry,outer,attempt,*,shared):
    return planar.completion_checks(entry,outer,attempt,shared=shared,candidate_contract=contract,
        reference_validator=read_prior,raw_reviewer=raw_checks)


def phase_checks(rows,transactions):
    """Check actual entry events and retain the continuous phase reference."""
    positioned=events(rows,'hold_camera_positioned');tails=events(rows,'lifecycle_runtime_completion_tail_selected')
    require(len(positioned)<=1 and len(tails)<=1,'Repeated first POSITIONED or completion tail')
    require(bool(positioned)==transactions['positioned'],'Positioned history differs from actual monitor')
    seen_position=off=tail_start=final=None
    for row in rows:
        name=row['event']
        if name=='hold_camera_positioned':
            ev=row['evidence'];seen_position=ev['arm_tick']
            require(seen_position==transactions['positioned_at'] and ev['generation']==seen_position
                and ev['controller_id']==transactions['controller_id'],'First POSITIONED identity differs')
        elif name=='hold_camera_hold_off_started':
            require(off is None,'Repeated OFF phase')
            off=row['evidence']['hold_off_started_at']
            require(off==row['clock']['post_count']-transactions['transfer']['c0'],'OFF phase native origin differs')
        elif name=='lifecycle_runtime_completion_tail_selected':
            tail=row['tail'];tail_start=tail['W']-1023;final=tail['final_arm_tick']
            require(tail['B']==12*math.ceil((tail['W']+tail['p'])/12)
                and tail['p'] in (0,1) and tail['W']<=2823 and tail['B']<=2832
                and tail['intervals']==tail['B']-tail['W']
                and 0<=tail['intervals']<=12 and (tail['p']==0 or tail['intervals']>=1)
                and tail['includes_final_feedback'] is True and tail['extra_FINAL1']==0,
                'Completion tail is not the earliest full D12 including pending feedback')
        elif name in ('arm_positioning_sample','arm_positioning_proposal','arm_positioning_intent',
                'arm_positioning_commit','arm_positioning_transaction_failure'):
            ev=row['evidence'];ctx=ev['phase_context']
            phase='COMPLETION_BLOCK_HOLD' if tail_start is not None else 'HOLD_OFF' if off is not None else (
                'HOLD_CAPTURE' if seen_position is not None else 'ARM_POSITIONING')
            require(ctx['execution_phase']==phase and ctx['positioned_at']==seen_position
                and ctx['hold_off_started_at']==off and ctx.get('final_feedback_command_id') is None
                and ctx.get('completion_hold_started_at')==tail_start
                and ctx.get('completion_feedback_command_id')==final,
                'Lifecycle phase context differs from actual entry events')
            if name=='arm_positioning_sample':require(ev['phase']==phase,'Active source phase differs')
    require(not events(rows,'hold_camera_final_feedback_requested'),'Additional legacy FINAL1 was requested')
    return dict(independently_verified=True,positioned_at=seen_position,hold_off_started_at=off,
        completion_hold_started_at=tail_start,completion_feedback_command_id=final,
        tail=None if not tails else copy.deepcopy(tails[0]['tail']))


def _one(rows,name):
    found=events(rows,name);require(len(found)<=1,'Repeated lifecycle event: '+name)
    return found[0] if found else None


def lifecycle_checks(rows):
    """Reconstruct canonical identities, exact D12 coverage and final ordering.

    This verifies recorded authority inputs/outputs and original source refs;
    it never mutates Store or fabricates an offline receipt.
    """
    names=('claim_bound','origin','completion_consumed','receipt','camera_retired',
        'adapter_retired','rebuild','terminal_ack')
    selected={name:_one(rows,'lifecycle_'+name) for name in names}
    blocks=events(rows,'lifecycle_block_complete');begins=events(rows,'lifecycle_block_begin')
    binding_rows=events(rows,'lifecycle_runtime_request_bound')
    failures=events(rows,'lifecycle_failure')
    rejected=events(rows,'lifecycle_unadmitted_interval')+events(rows,'lifecycle_runtime_unauthorized_interval')
    result=dict(verified=True,complete=False,claim_before_control=False,binding=None,
        business_transition_count=len(blocks),business_intervals=12*len(blocks),
        completion_count=0,completion_evidence_verified=False,receipt_count=int(selected['receipt'] is not None),
        camera_retire_count=int(selected['camera_retired'] is not None),
        adapter_retire_count=int(selected['adapter_retired'] is not None),
        terminal_ack_count=int(selected['terminal_ack'] is not None),
        blocks=[],failures=copy.deepcopy(failures),unadmitted_intervals=copy.deepcopy(rejected))
    require(len(binding_rows)<=1 and len(blocks)<=236,'Request or D12 budget exceeded')
    if selected['claim_bound'] is None:
        require(not blocks and not binding_rows and not events(rows,'lifecycle_runtime_write_admission')
            and not any(selected[n] is not None for n in names),
            'Task execution preceded legal claim/binding')
        return result
    claim=selected['claim_bound'];binding=claim['binding'];result['binding']=copy.deepcopy(binding)
    require(binding_rows and exact(binding_rows[0]['binding'],binding),'Execution request differs from formal binding')
    service=_one(rows,'lifecycle_runtime_claim_service')
    require(service is not None and service['clock']['post_count']==1
        and service['evidence']['initial_off']['updates_enabled'] is False,'Claim did not use legal c1 OFF service')
    writes=events(rows,'lifecycle_runtime_write_admission')
    if writes:
        require(claim['journal_sequence']<service['journal_sequence']<writes[0]['journal_sequence']
            and binding_rows[0]['journal_sequence']<writes[0]['journal_sequence']
            and begins and begins[0]['journal_sequence']<writes[0]['journal_sequence'],
            'First task write preceded claim/binding/Ak')
        result['claim_before_control']=True
    require(all(exact(r['binding'],binding) for r in writes),'Task write binding changed')
    if blocks:
        require(selected['origin'] is not None and len(begins)>=len(blocks),'Completed block lacks origin/admission')
        origin=selected['origin']['step']
        require(2<=origin<=4,'Fresh business origin is outside initialization bounds')
        by_seq={r['journal_sequence']:r for r in rows};previous_end=origin
        completions=0
        for k,block in enumerate(blocks,1):
            begin=begins[k-1];intervals=block['intervals']
            require(block['block_index']==k and block['start_step']==previous_end
                and block['end_step']==origin+12*k and len(intervals)==12
                and [i['step'] for i in intervals]==list(range(previous_end+1,previous_end+13))
                and exact(block['binding'],binding)
                and begin['journal_sequence']<block['journal_sequence'],
                'D12 block identity, continuous coverage or admission order differs')
            require(begin['block_index']==k and begin['start_step']==previous_end
                and begin['end_step']==block['end_step'] and exact(begin['binding'],binding)
                and exact(begin['admitted'],block['admitted']),
                'Block completion changed its admitted publication or binding')
            if k>1:require(blocks[k-2]['journal_sequence']<begin['journal_sequence'],
                'Next Ak began before previous complete block returned')
            for interval in intervals:
                source=by_seq.get(interval['source_ref']['journal_sequence'])
                require(source is not None and source['event']==interval['source_ref']['event']
                    and begin['journal_sequence']<source['journal_sequence']<block['journal_sequence'],
                    'Interval source is absent or follows finalization')
                clock=source.get('sample',source.get('evidence',{}).get('sample',{})).get('clock')
                if clock is None:clock=source.get('clock')
                if isinstance(clock,dict):clock=[clock['post_count'],clock['completed_time_s']]
                require(clock is not None and clock[0]==interval['step']
                    and abs(clock[1]-interval['time'])<=contract.TIME_TOLERANCE_S,
                    'D12 interval differs from its original copied native source')
            outcome=block['outcome'];signals=outcome['completion_signals']
            require(signals in ([[[False]]],[[[True]]]),'Completion signals are not the exact E1/M1/N1 shape')
            count=int(signals[0][0][0])
            require(outcome['released_tasks']==[[False]]
                and outcome['completed_tasks']==[[bool(count)]],
                'Unexpected completion/release outside ordinary single C')
            require(outcome['episode_generation']==block['admitted']['episode_generation']
                and outcome['updated_completion_count']==[[count]],
                'Authority outcome is not tied to the admitted episode or completion count')
            if count:
                require(outcome['updated_task_state']==[[4]] and outcome['updated_ownership']==[[-1]]
                    and block['terminal'] is True and block['completion'] is True,
                    'Normal C did not produce canonical completed/unowned N1 terminal state')
            completions+=count
            require(completions<=1 and (count==0 or k==len(blocks)),'C repeated or execution continued after C')
            result['blocks'].append(copy.deepcopy(block));previous_end=block['end_step']
        result['completion_count']=completions
    delivery_names=('completion_consumed','receipt','camera_retired','adapter_retired','rebuild','terminal_ack')
    delivered=[selected[n] for n in delivery_names if selected[n] is not None]
    if delivered:
        require(all(selected[n] is not None for n in delivery_names[:len(delivered)]),
            'Lifecycle delivery skipped a required predecessor')
        ordered=[row['journal_sequence'] for row in delivered]
        require(ordered==sorted(set(ordered)),'C/receipt/retirement/terminal order differs')
    if selected['completion_consumed'] is not None:
        require(result['completion_count']==1,'Completion consumption lacks actual normal C')
        final=_one(rows,'lifecycle_runtime_final_control_feedback')
        prepared=_one(rows,'lifecycle_runtime_completion_prepared')
        require(final is not None and prepared is not None and final['pending'] is None
            and final['journal_sequence']<prepared['journal_sequence']<ordered[0],
            'Completion consumption preceded final feedback/current qualification')
        consumed=selected['completion_consumed'];outcome=blocks[-1]['outcome'];guard=consumed['evidence']
        qualification=prepared['evidence'];boundary=prepared['boundary']
        require(exact(consumed['outcome'],outcome)
            and consumed['physics_step']==blocks[-1]['end_step']==final['clock']['post_count']
            and guard['evidence_revision']==qualification['expected_revision']
            and guard['active_callbacks']==0 and guard['active_operations']==0
            and all(guard[k] is True for k in ('off_confirmed','holding','resource_healthy',
                'guard_active','fresh_identity_validated','fsm_acquired_accepted'))
            and guard['guard_sequence']==1
            and all(boundary[k] is True for k in ('off_confirmed','holding','resource_healthy','native_valid','continuous_hold'))
            and boundary['no_pending_data'] is False and qualification['pending'] is None,
            'Consumed C lacks the current guarded OFF/hold/source qualification')
        require(all(guard['request'][k]==binding[k]==consumed['custody_metadata'][k]
            for k in ('goal_id','attempt_id','capture_id'))
            and guard['source_frame']==consumed['custody_metadata']['source_frame'],
            'Guard did not consume the exact claim-bound custody/frame')
        if selected['receipt'] is not None:
            receipt=selected['receipt']['receipt']
            require(all(receipt[k]==v for k,v in binding.items()) and receipt['outcome']=='completed'
                and receipt['acquired'] is True
                and all(receipt[k]==outcome[k][0] for k in ('facts_consume_token','authority_receipt_id','transition_generation')),
                'Receipt is not the actual accepted outcome identity')
            require(all(selected[n] is None or exact(selected[n]['receipt'],receipt)
                for n in ('camera_retired','adapter_retired')),'Retirement receipt differs')
        require(not any(r['journal_sequence']>final['journal_sequence'] for r in
            events(rows,'arm_positioning_intent')+events(rows,'lifecycle_runtime_write_admission')),
            'Task writes continued after final control feedback')
        result['completion_evidence_verified']=True
    if selected['terminal_ack'] is not None:
        require(selected['rebuild']['physics_added']==selected['terminal_ack']['physics_added']==0
            and selected['terminal_ack']['history_count']==1 and selected['terminal_ack']['pending_artifacts']==0
            and len(begins)==len(blocks),'Pure logical terminal history/ACK or final admission differs')
        result['complete']=not failures and not rejected
    return result


def terminal_checks(entry,rows,transactions,phases,business):
    terminal=_one(rows,'lifecycle_runtime_terminal')
    if terminal is None:return None
    seal=_one(rows,'probe_sealed');final=_one(rows,'lifecycle_runtime_final_control_feedback')
    require(seal is not None and final is not None and business['complete']
        and transactions['pending'] is None and transactions['commits']==transactions['feedback'],
        'Lifecycle terminal lacks complete business and final feedback')
    prefix=entry['sealed_probe']['raw_evidence_ref'];tail=phases['tail']
    require(terminal['journal_sequence']<=prefix['last_sequence']
        and seal['journal_sequence']==prefix['last_sequence']+1
        and terminal['physical_stop']=='STOP_UNCONFIRMED'
        and final['clock']['post_count']==tail['final_native_step']
        and final['clock']==terminal['clock'],'Terminal/seal/native endpoint differs')
    started=_one(rows,'lifecycle_runtime_completion_tail_selected')
    require(0<=final['monotonic_seconds']-started['monotonic_seconds']<10,
        'Completion tail exceeded its independent wall budget')
    last=events(rows,'arm_positioning_sample')[-1]
    return dict(schema='cr12_hold_camera_terminal_evidence_v1',profile=contract.CANDIDATE,verified=True,
        final_clock=list(last['evidence']['sample']['clock']),sealed_prefix=copy.deepcopy(prefix),
        source_sequence=last['journal_sequence'],terminal_sequence=terminal['journal_sequence'],
        probe_sealed_sequence=seal['journal_sequence'],final_feedback_command_id=phases['completion_feedback_command_id'],
        final_sample_duration='NOT_RECORDED',old_last_sample_markers_inferred=False,native_calls=0)


def raw_checks(entry,attempt,*,shared,decoded=None,review_output_dir=None):
    result=dict(complete=False,protocol_complete=False,valid_failure_prefix=False,compact_seal_verified=False,
        physical_decision_obtained=False,errors=[],actual_arm_enable=False,camera_requests=0,host_transactions=0)
    business=None
    try:
        decoded=hydrate(entry,attempt) if decoded is None else decoded
        rows=decoded['raw_rows'];actual=decoded['entry']
        result.update(compact_seal_verified=True,prefix_verification=decoded['prefix_verification'])
        # Preserve verified authority/receipt facts even if a later independent
        # physical, artifact or resource projection fails after actual C.
        business=lifecycle_checks(rows)
        result.update(lifecycle_reconnection=business,host_transactions=business['business_transition_count'])
        result['layers']=business_layers(business)
        arm._review_decoded(decoded,attempt,shared=shared,result=result,candidate_contract=contract,
            review_output_dir=review_output_dir)
        tx=result['arm_positioning'];phases=phase_checks(rows,tx)
        camera=hold.camera_checks(actual,rows,attempt,tx,candidate_contract=contract,
            execution_binding=business['binding'])
        result.update(hold_phase_review=phases,hold_camera=camera,lifecycle_reconnection=business,
            camera_requests=int(camera.get('camera_on',False)),host_transactions=business['business_transition_count'],
            complete=bool(result['complete'] and camera['complete'] and business['complete']),
            protocol_complete=bool(tx['positioned'] and camera['complete'] and business['complete']),
            valid_failure_prefix=not business['complete'],control_authority='CLAIM_BOUND_BLOCK_CAPABILITY')
        proof=terminal_checks(actual,rows,tx,phases,business)
        if proof is not None:result['hold_camera_terminal_evidence']=proof
        result['layers'].update(physical_capture_layers(tx,camera))
    except (OSError,ValueError,KeyError,TypeError,IndexError,AssertionError,RuntimeError) as exc:
        result['errors'].append(repr(exc));result['complete']=False;result['protocol_complete']=False
    if business is not None:
        result['lifecycle_reconnection']=business
        result['host_transactions']=business['business_transition_count']
        result.setdefault('layers',{}).update(business_layers(business))
    return result


def business_layers(business):
    return dict(CLAIM_BEFORE_CONTROL='PASS' if business['claim_before_control'] else 'NOT_ESTABLISHED',
        SINGLE_BINDING_CONTINUATION='PASS' if business.get('binding') and business['business_transition_count'] else 'NOT_ESTABLISHED',
        D12_EXECUTION_COVERAGE='PASS' if business['business_transition_count'] and not business['unadmitted_intervals'] else 'NOT_ESTABLISHED',
        CURRENT_COMPLETION_EVIDENCE='PASS' if business.get('completion_evidence_verified') else 'NOT_ESTABLISHED',
        AUTHORITY_COMPLETION='ACCEPTED_C' if business['completion_count']==1 else 'NOT_ESTABLISHED',
        RECEIPT_DELIVERY='PASS' if business['receipt_count']==1 else 'NOT_ESTABLISHED',
        CAMERA_RETIREMENT='PASS' if business['camera_retire_count']==1 else 'NOT_ESTABLISHED',
        ADAPTER_RETIREMENT='PASS' if business['adapter_retire_count']==1 else 'NOT_ESTABLISHED',
        TERMINAL_HISTORY_ACK='PASS' if business['terminal_ack_count']==1 else 'NOT_ESTABLISHED')


def physical_capture_layers(transactions,camera):
    artifact=camera.get('artifact')
    return dict(PHYSICAL_EXECUTION_AND_CAPTURE='PASS' if transactions.get('positioned') and camera.get('complete') else 'NOT_ESTABLISHED',
        CAMERA='ACQUIRED' if camera.get('data_received') else 'NOT_ACQUIRED',
        CAMERA_OFF='CONFIRMED' if camera.get('off_confirmed') else 'UNCONFIRMED',
        HOST='CANONICAL_LIFECYCLE',
        LOCAL_ARTIFACT='SAVED_AND_DECODED' if artifact else 'NOT_SAVED',
        ARTIFACT_SAVED='PASS' if artifact and artifact.get('verified') else 'NOT_ESTABLISHED')


def outcome(entry,outer):
    raw=outer.get('transfer_validation') or {};business=raw.get('lifecycle_reconnection') or {}
    physical=bool(raw.get('first_physical_failure') or any(f['kind']=='CURRENT_HOLD'
        for f in raw.get('arm_positioning',{}).get('failures',[])))
    # A real business result cannot be retried merely to improve resources or projection.
    decision=physical or business.get('completion_count')==1 or raw.get('complete') is True
    value=planar.outcome(entry,dict(outer,transfer_validation=dict(raw,physical_decision_obtained=decision)))
    value.update(lifecycle_reconnection=business,hold_camera=raw.get('hold_camera'),
        physical_stop='STOP_UNCONFIRMED',learning='NOT_RUN',scanning='RGBA_INTERFACE_ONLY')
    if decision:
        value.update(milestone_stop_required=True,milestone_state='MILESTONE_STOP',
            milestone_reason='bounded_single_request_result_obtained',constructor_recovery_eligible=False,
            engineering_recovery_eligible=False)
    return value

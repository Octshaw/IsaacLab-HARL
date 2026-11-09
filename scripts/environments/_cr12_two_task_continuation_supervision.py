"""Independent two-request review from one authenticated continuous raw journal."""
from __future__ import annotations
import copy
import math
from pathlib import Path
import numpy as np

import _cr12_two_task_continuation_profile as contract
import _cr12_lifecycle_reconnection_supervision as single
import _cr12_hold_camera_supervision as hold
import _cr12_arm_positioning_supervision as arm
import _cr12_task_station_planar_supervision as planar

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_two_task_continuation.py'
SELF='scripts/environments/supervise_cr12_two_task_continuation.py'
HELPER='scripts/environments/_cr12_two_task_continuation_supervision.py'
NEW_CPU_SOURCES=set(single.NEW_CPU_SOURCES)|{ENTRY,SELF,HELPER}
NEW_CPU_SOURCES|={'scripts/environments/'+name+'.py' for name in (
    '_cr12_two_task_continuation_profile','_cr12_two_task_continuation_runtime',
    '_cr12_two_task_fixture','_cr12_same_boundary_handoff',
    '_cr12_two_task_run_group','_cr12_supervision_persistence')}
NEW_CPU_SOURCES|={'source/isaaclab_tasks/test/'+name+'.py' for name in (
    'test_cr12_two_task_lifecycle_bridge','test_cr12_two_task_continuation_supervision',
    'test_cr12_camera_two_request_rearm','test_cr12_two_task_camera_supervision',
    'test_cr12_two_task_control_continuation','test_cr12_two_task_continuation_runtime',
    'test_cr12_two_task_recovery_entry_integration','test_cr12_failure_safe_supervision',
    'test_cr12_two_task_run_group','test_cr12_recovery_artifact_shapes')}
REQUIRED=single.REQUIRED|NEW_CPU_SOURCES
COMMON=tuple(k for k in single.COMMON if k not in ('prior_hold_camera_reference','lifecycle_design_reference'))+(
    'prior_lifecycle_reference','two_task_design_reference')
PRIOR=ROOT/'logs/scan_assignment/20261028_cr12_lifecycle_reconnection'
REFERENCE_FILES=frozenset(('attempt_01/preflight.json','attempt_01/result.json',
    'attempt_01/supervisor_result.json','repro/runtime_report_facts.json'))
DESIGN=ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261028/CR12_TWO_TASK_SAME_APP_CONTINUATION_PLAN.md'
FIRST_REASON='bounded_two_task_same_app_continuation'
require,exact,events=hold.require,hold.exact,hold.events


def read_prior(frozen):
    refs=frozen.get('prior_lifecycle_reference') or {}
    require(set(refs)==REFERENCE_FILES,'Exact accepted single-request reference bindings required')
    for name,digest in refs.items():require(planar.sha(PRIOR/name)==digest,'Accepted direct input changed: '+name)
    require(frozen.get('two_task_design_reference')==dict(path=DESIGN.relative_to(ROOT).as_posix(),
        sha256=planar.sha(DESIGN)),'Approved two-task design binding differs')
    facts=planar.read_json(PRIOR/'repro/runtime_report_facts.json')
    require(facts['status']['independent_business_verified'] is True
        and facts['status']['independent_business_complete'] is True,
        'Accepted actual single-request lifecycle prerequisite missing')
    return True


def validate_frozen(frozen,*,index=None):
    from _cr12_two_task_run_group import validate_run_group
    validate_run_group(frozen,candidate_contract=contract)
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


def lifecycle_checks(rows):
    """One global D12 sequence; two original request deliveries, one final ACK."""
    claims=events(rows,'lifecycle_claim_bound');bindings=events(rows,'lifecycle_runtime_request_bound')
    blocks=events(rows,'lifecycle_block_complete');begins=events(rows,'lifecycle_block_begin')
    origins=events(rows,'lifecycle_origin');failures=events(rows,'lifecycle_failure')
    committed_claims=events(rows,'lifecycle_claim_committed')
    rejected=events(rows,'lifecycle_unadmitted_interval')+events(rows,'lifecycle_runtime_unauthorized_interval')
    require(len(claims)<=2 and len(bindings)<=2 and len(origins)<=1 and len(blocks)<=462,
        'Two-task binding/origin/D12 budget exceeded')
    by_seq={row['journal_sequence']:row for row in rows}
    result=dict(verified=True,complete=False,claim_before_control=False,bindings=[],requests=[],blocks=[],
        business_transition_count=len(blocks),business_intervals=12*len(blocks),completion_count=0,
        receipt_count=0,camera_retire_count=0,adapter_retire_count=0,terminal_ack_count=0,
        completion_evidence_verified=False,failures=copy.deepcopy(failures),unadmitted_intervals=copy.deepcopy(rejected))
    result['committed_claim_count']=len(committed_claims)
    result['committed_claims']=copy.deepcopy(committed_claims)
    require(len(claims)<=len(committed_claims)<=2 and len(committed_claims)-len(claims)<=1,
        'Committed claims differ from successful bindings and at most one failed bind')
    if not claims:
        require(not blocks and not bindings and not events(rows,'lifecycle_runtime_write_admission'),
            'Task execution preceded actual claim/binding')
        return result
    require(len(bindings)==len(claims),'Canonical claim and runtime binding count differ')
    identity=None;attempt=None;epoch=None
    preclaims=events(rows,'lifecycle_preclaim_validated')
    for k,claim in enumerate(claims):
        binding=claim['binding'];bound=bindings[k]
        require(binding['task_id']==k and exact(bound['binding'],binding),'Task/binding differs from legal order')
        require(committed_claims[k]['task_id']==k and committed_claims[k]['claim_token']==binding['claim_token']
            and committed_claims[k]['journal_sequence']<bound['journal_sequence'], 'Binding lacks its actual committed claim artifact')
        if k==0:identity,attempt,epoch=claim['domain_identity'],binding['attempt_id'],binding['episode_generation']
        require(claim['domain_identity']==identity and binding['attempt_id']==attempt
            and binding['episode_generation']==epoch,'Second task changed domain, attempt or episode')
        proof=claim['preclaim_record'];before=[p for p in preclaims if p['task_id']==k]
        from _cr12_two_task_fixture import GOAL_SHA256
        require(len(before)==1 and before[0]['journal_sequence']<bound['journal_sequence']<claim['journal_sequence']
            and exact(before[0]['preclaim_record'],proof)
            and proof['object_id']==bound['readiness']['proof_object_id']==bound['bind']['preclaim']['proof_object_id']
            and exact(proof['evidence'],bound['readiness']) and exact(bound['readiness'],bound['bind']['preclaim'])
            and proof['evidence']['candidate_task']==dict(task_id=k,goal_sha256=GOAL_SHA256[k])
            and bound['bind']['evidence_revision']==bound['readiness']['evidence_revision']+1,
            'The same exact preclaim version did not cross proposal/claim/bind')
        require(claim['window_identity']==claim['resolution']['source_window_identity']
            and claim['proposal']==[[k]] and claim['effective_assignment']==[[k]],
            'Claim diagnostic differs from its retained actual resolver/window/assignment')
        require(bound['request']['state']=='READY_OFF' and bound['request']['completed_physics_steps']==0,
            'New request must start unseeded and OFF')
        writes=[r for r in events(rows,'lifecycle_runtime_write_admission') if r['binding']['task_id']==k]
        require(all(exact(row['binding'],binding) and row['journal_sequence']>claim['journal_sequence'] for row in writes),
            'Task write preceded its own claim or borrowed another binding')
        if k==0 and writes:result['claim_before_control']=True
        result['bindings'].append(copy.deepcopy(binding))
    if blocks:
        require(len(origins)==1 and 2<=origins[0]['step']<=4 and len(begins)>=len(blocks),'Missing one fresh origin/Ak')
    origin=origins[0]['step'] if origins else None
    completed=[False,False];completion_blocks=[];begun_tasks=set()
    for n,block in enumerate(blocks,1):
        begin=begins[n-1];task=block['binding']['task_id'];intervals=block['intervals']
        require(task<len(claims) and not completed[task] and exact(block['binding'],claims[task]['binding'])
            and task==(1 if completed[0] else 0)
            and block['block_index']==begin['block_index']==n and block['start_step']==origin+12*(n-1)
            and block['end_step']==origin+12*n and len(intervals)==12
            and [i['step'] for i in intervals]==list(range(block['start_step']+1,block['end_step']+1))
            and exact(begin['binding'],block['binding']) and exact(begin['admitted'],block['admitted'])
            and begin['journal_sequence']<block['journal_sequence'], 'Global D12 identity/coverage differs')
        new=task not in begun_tasks
        require(begin['is_new'] is new and begin['effective_assignment']==[[task]],
            'Block claim/continuation assignment differs')
        if new:
            require(begin['route']=='RESOLVED_INITIAL_CLAIM' and begin['proposal']==[[task]]
                and exact(begin['resolution'],claims[task]['resolution'])
                and begin['window_identity']==claims[task]['window_identity'],
                'First task block lost its real resolver/admission window')
        else:
            require(begin['route']=='NO_NEW_CLAIM_CONTINUATION' and begin['proposal'] is None
                and begin['resolution'] is None,'Continuation fabricated a new resolver/claim')
        begun_tasks.add(task)
        if n>1:require(blocks[n-2]['journal_sequence']<begin['journal_sequence'],'Next block began before prior finish')
        for interval in intervals:
            source=by_seq.get(interval['source_ref']['journal_sequence'])
            require(source is not None and source['event']==interval['source_ref']['event']
                and begin['journal_sequence']<source['journal_sequence']<block['journal_sequence'],'D12 source reference unavailable')
            clock=source.get('sample',source.get('evidence',{}).get('sample',{})).get('clock')
            if clock is None:clock=source.get('clock')
            if isinstance(clock,dict):clock=[clock['post_count'],clock['completed_time_s']]
            require(clock and clock[0]==interval['step'] and abs(clock[1]-interval['time'])<=contract.TIME_TOLERANCE_S,
                'D12 source clock differs')
        outcome=block['outcome'];signals=outcome['completion_signals']
        require(len(signals)==1 and len(signals[0])==1 and len(signals[0][0])==2,'Expected E1/M1/N2 completion shape')
        delta=signals[0][0];count=sum(bool(v) for v in delta)
        require(count<=1 and all(not value or k==task for k,value in enumerate(delta))
            and outcome['completed_tasks']==[delta] and outcome['released_tasks']==[[False,False]],
            'Ordinary completion/release attribution differs')
        if count:completed[task]=True;completion_blocks.append(block)
        require(outcome['episode_generation']==[epoch] and outcome['updated_completion_count']==[[sum(completed)]]
            and all(outcome['updated_task_state'][0][k]==4 for k,done in enumerate(completed) if done)
            and block['terminal']==all(completed) and block['completion']==bool(count),
            'C0/C1 terminal or retained completed state differs')
        result['blocks'].append(copy.deepcopy(block))
    result['completion_count']=sum(completed)
    names=('completion_consumed','receipt','camera_retired','adapter_retired')
    for k,block in enumerate(completion_blocks):
        binding=claims[k]['binding'];delivery={name:[row for row in events(rows,'lifecycle_'+name)
            if (row.get('receipt',{}).get('task_id')==k if name!='completion_consumed'
                else row.get('custody_metadata',{}).get('capture_id')==binding['capture_id'])] for name in names}
        require(all(len(value)<=1 for value in delivery.values()),'Duplicate task delivery event')
        available=[delivery[name][0] for name in names if delivery[name]]
        require(all(delivery[name] for name in names[:len(available)]),'Delivery skipped its predecessor')
        require([r['journal_sequence'] for r in available]==sorted(set(r['journal_sequence'] for r in available)),
            'Guard/receipt/retirement order differs')
        record=dict(task_id=k,completion_step=block['end_step'],binding=copy.deepcopy(binding))
        if delivery['completion_consumed']:
            consumed=delivery['completion_consumed'][0];guard=consumed['evidence']
            finals=[r for r in events(rows,'lifecycle_runtime_final_control_feedback') if r['task_index']==k]
            prepared=[r for r in events(rows,'lifecycle_runtime_completion_prepared') if r['task_index']==k]
            require(len(finals)==len(prepared)==1 and finals[0]['journal_sequence']<prepared[0]['journal_sequence']<consumed['journal_sequence']
                and finals[0]['pending'] is None and exact(consumed['outcome'],block['outcome'])
                and consumed['physics_step']==block['end_step']==finals[0]['clock']['post_count'],
                'Completion did not follow this request final actual feedback')
            require(guard['guard_sequence']==k+1 and guard['evidence_revision']==prepared[0]['evidence']['expected_revision']
                and guard['active_callbacks']==guard['active_operations']==0
                and all(guard[key] is True for key in ('off_confirmed','holding','resource_healthy','guard_active',
                    'fresh_identity_validated','fsm_acquired_accepted'))
                and all(guard['request'][key]==binding[key]==consumed['custody_metadata'][key] for key in ('goal_id','attempt_id','capture_id'))
                and guard['source_frame']==consumed['custody_metadata']['source_frame'], 'Current completion guard/custody differs')
            boundary=prepared[0]['boundary']
            require(all(boundary[key] is True for key in ('off_confirmed','holding','resource_healthy','native_valid','continuous_hold'))
                and boundary['no_pending_data'] is False and boundary['joint_pending'] is False,'Completion boundary differs')
            record['guard']=copy.deepcopy(guard)
        if delivery['receipt']:
            receipt=delivery['receipt'][0]['receipt'];outcome=block['outcome']
            require(all(receipt[key]==value for key,value in binding.items()) and receipt['outcome']=='completed'
                and receipt['acquired'] is True and all(receipt[key]==outcome[key][0] for key in
                    ('facts_consume_token','authority_receipt_id','transition_generation')), 'Real receipt attribution differs')
            for name in ('camera_retired','adapter_retired'):
                require(not delivery[name] or exact(delivery[name][0]['receipt'],receipt),'Retirement changed the real receipt')
            record['receipt']=copy.deepcopy(receipt)
        for name in ('receipt','camera_retired','adapter_retired'):
            result[{'receipt':'receipt_count','camera_retired':'camera_retire_count','adapter_retired':'adapter_retire_count'}[name]]+=bool(delivery[name])
        result['requests'].append(record)
        if k==0 and len(claims)>1:
            opened=events(rows,'lifecycle_nonterminal_task_delivered')
            require(len(opened)==1 and all(delivery[name] for name in names)
                and delivery['adapter_retired'][0]['journal_sequence']<opened[0]['journal_sequence']<preclaims[1]['journal_sequence']
                and opened[0]['task_state']==[[4,0]] and opened[0]['awaiting_next_task'] is True,
                'claim1 preceded C0 retirement and next OPEN')
    rebuild=events(rows,'lifecycle_rebuild');ack=events(rows,'lifecycle_terminal_ack')
    require(len(rebuild)<=1 and len(ack)<=1 and (not ack or len(rebuild)==1),'Duplicate or missing terminal rebuild')
    if ack:
        require(completed==[True,True] and result['adapter_retire_count']==2
            and rebuild[0]['journal_sequence']<ack[0]['journal_sequence']
            and rebuild[0]['physics_added']==ack[0]['physics_added']==0
            and ack[0]['history_count']==1 and ack[0]['pending_artifacts']==0
            and ack[0]['current']['episode_generation']==[epoch+1] and len(begins)==len(blocks),
            'Final terminal history/rebuild/ACK differs')
        result['terminal_ack_count']=1
        result['complete']=not failures and not rejected
    result['completion_evidence_verified']=len(result['requests'])==result['completion_count'] and all('guard' in r for r in result['requests'])
    return result


def phase_checks(rows,transactions):
    """Two local request phases retain one native/controller/global D12 clock."""
    task=0;positioned=off=tail_start=final=None;tails={};positions={}
    transfer=transactions.get('transfer');c0=None if transfer is None else transfer['c0']
    for row in rows:
        name=row['event']
        if name=='arm_positioning_transport_handoff':
            require(task==0 and 0 in tails,'Transport started before C0 final control tail')
            task=1;positioned=off=tail_start=final=None
        elif name=='arm_positioning_task_retarget':
            require(task==1,'Retarget preceded second transport')
        elif name=='hold_camera_positioned':
            ev=row['evidence'];require(row['task_index']==task and task not in positions,'Repeated or foreign POSITIONED')
            positioned=ev['arm_tick'];positions[task]=positioned
            wanted=transactions.get('positioned_by_task',{}).get(task)
            require(positioned==wanted and ev['generation']==positioned
                and ev['controller_id']==transactions['controller_id'],'Task POSITIONED controller differs')
        elif name=='hold_camera_hold_off_started':
            require(row['task_index']==task and off is None,'Repeated task OFF phase')
            off=row['evidence']['hold_off_started_at']
            require(off==row['clock']['post_count']-c0,'OFF phase changed the continuous command origin')
        elif name=='lifecycle_runtime_completion_tail_selected':
            tail=row['tail'];require(row['task_index']==task and task not in tails,'Repeated task completion tail')
            require(tail['B']==12*math.ceil((tail['W']+tail['p'])/12)
                and tail['p'] in (0,1) and tail['W']<=(2823 if task==0 else 5544)
                and tail['B']<=(2832 if task==0 else 5544)
                and tail['intervals']==tail['B']-tail['W'] and 0<=tail['intervals']<=12
                and (tail['p']==0 or tail['intervals']>=1)
                and tail['includes_final_feedback'] is True and tail['extra_FINAL1']==0,
                'Task tail is not its earliest global D12 boundary including pending feedback')
            tails[task]=copy.deepcopy(tail);tail_start=tail['W']-1023;final=tail['final_arm_tick']
        elif name in ('arm_positioning_sample','arm_positioning_proposal','arm_positioning_intent',
                'arm_positioning_commit','arm_positioning_transaction_failure'):
            ev=row['evidence'];ctx=ev['phase_context']
            expected='TRANSPORT_JOINT_HOLD' if ctx['segment_kind']=='TRANSPORT' else (
                'COMPLETION_BLOCK_HOLD' if tail_start is not None else 'HOLD_OFF' if off is not None
                else 'HOLD_CAPTURE' if positioned is not None else 'ARM_POSITIONING')
            require(ctx['task_index']==task and ctx['execution_phase']==expected
                and ctx['positioned_at']==positioned and ctx['hold_off_started_at']==off
                and ctx.get('completion_hold_started_at')==tail_start
                and ctx.get('completion_feedback_command_id')==final
                and ctx.get('final_feedback_command_id') is None,'Task phase entry differs from actual events')
            if name=='arm_positioning_sample':require(ev['phase']==expected,'Source phase differs')
    require(not events(rows,'hold_camera_final_feedback_requested'),'Additional legacy FINAL1 requested')
    return dict(independently_verified=True,positioned_by_task=positions,tails=tails,
        completion_feedback_command_id=final,tail=tails.get(1))


def transport_checks(entry,rows,transactions,*,shared):
    """Recompute second route and join original target packets to their consumers."""
    admissions=events(rows,'two_task_transport_admission')
    require(len(events(rows,'task_station_planar_target_before'))<=1806,'Whole-App carrier target budget exceeded')
    require(len(admissions)<=1,'Second transport repeated')
    if not admissions:return dict(verified=True,started=False,complete=False,targets=0,responses=0)
    admission=admissions[0];ev=admission['evidence'];cut=admission['journal_sequence']
    identity=planar.previous._identity(entry,rows)
    samples,_=planar.previous._samples(rows,identity);by_clock={s['clock'][0]:s for s in samples}
    b=ev['clock'][0];base=by_clock[b];plan=planar.contract.compile_trajectory(base,task_id=1,profile=contract.CANDIDATE)
    require(exact(ev['plan'],arm.session.plain(plan)) and ev['sample_sha256']==arm.session.digest(base)
        and ev['extra_native_calls']==ev['extra_source_reads']==0,'Second route changed actual admission or reacquired source')
    before=[r for r in events(rows,'task_station_planar_target_before') if r['journal_sequence']>cut]
    returns=[r for r in events(rows,'task_station_planar_target_return') if r['journal_sequence']>cut]
    exceptions=[r for r in events(rows,'task_station_planar_target_exception') if r['journal_sequence']>cut]
    responses=events(rows,'two_task_transport_response');finished=events(rows,'two_task_transport_complete')
    require(len(before)<=903 and len(finished)<=1 and len(returns)+len(exceptions)==len(before)
        and len(exceptions)<=1 and len(responses)<=len(returns),'Second transport packet prefix differs')
    scopes=shared.same_boundary_owner_intervals(rows,require_complete=bool(finished))
    require(len(scopes)==1,'Second transport lacks its unique separate main control scope')
    decisions={r['evidence']['sample']['clock'][0]:r for r in events(rows,'arm_positioning_sample')}
    commits={r['evidence']['command_id']:r for r in events(rows,'arm_positioning_commit')}
    handoffs=events(rows,'arm_positioning_transport_handoff');require(len(handoffs)==1,'Missing transport controller handoff')
    g=handoffs[0]['controller']['generation'];records=[]
    wanted_ref=dict(event='two_task_transport_admission',journal_sequence=cut,
        baseline_clock=list(base['clock']),targets_sha256=plan['metrics']['target_sha256'])
    for index,fact in enumerate(before):
        packet=fact['submitted_input'];ctx=fact['before_context'];clock=b+index
        require(fact['target_index']==index and fact['clock']['post_count']==clock
            and fact['expected_consumption_clock']==[clock+1,(clock+1)*contract.H]
            and exact(fact['plan_ref'],wanted_ref)
            and fact['stage']==('IDENTITY' if index==0 else 'MOVE' if index<=900 else 'REPEAT_FINAL'),
            'Second target order/plan/clock differs')
        meta=packet['metadata']
        values=planar.mounted._array(dict(values=packet['target'],descriptor=meta['target']),(1,7))
        indices=planar.mounted._array(dict(values=packet['indices'],descriptor=meta['indices']),(1,),dtype='uint32')
        require(np.array_equal(values,plan['targets_xyzw'][index:index+1]) and indices.tolist()==[0.]
            and meta['api']=='RigidBodyView.set_kinematic_targets' and meta['frame']=='world'
            and meta['body_path']==contract.BODY_PATH and meta['target']['type']=='numpy.ndarray'
            and meta['indices']['type']=='numpy.ndarray' and meta['indices']['logical_dtype']=='uint32'
            and meta['indices']['native_descriptor_dtype']=='uint32',
            'Second target differs from frozen float32 plan')
        commit=commits.get(g+index+1)
        require(commit is not None and commit['journal_sequence']<fact['journal_sequence']
            and commit['evidence']['phase_context']['execution_phase']=='TRANSPORT_JOINT_HOLD',
            'Carrier target preceded its original joint transaction commit')
        if index==0:
            owner=ctx['owner'];scope=scopes.get(owner['owner_token'])
            require(scope is not None and scope[0]['journal_sequence']<commit['journal_sequence']
                <fact['journal_sequence']<scope[1]['journal_sequence'],'First writes escaped their new same-boundary owner')
        end=[r for r in returns+exceptions if r['target_index']==index]
        require(len(end)==1 and end[0]['before_sequence']==fact['journal_sequence']
            and end[0]['attempted']==904+index and exact(end[0]['submitted_input'],packet),
            'Second target return/exception differs from its original packet')
        end=end[0]
        if end['event'].endswith('_return'):
            require(end['returned'] is not False and end['return_count']==904+index
                and exact(end['after_context'],ctx),'Carrier setter rejected or changed owner context')
        consumer=decisions.get(clock+1)
        if consumer is not None:
            require(end['event'].endswith('_return') and end['journal_sequence']<consumer['journal_sequence']
                and consumer['evidence']['transport_row']==index+1
                and consumer['evidence']['carrier_consumed_target_index']==index,'Second target consumption differs')
        records.append(dict(local_index=index,global_command_id=g+index+1,before=fact['journal_sequence'],
            end=end['journal_sequence'],consumed=None if consumer is None else consumer['journal_sequence']))
    for index,response in enumerate(responses,1):
        consumer=decisions.get(b+index)
        require(consumer is not None and response['local_row']==index and response['global_command_id']==g+index
            and exact(response['response'],consumer['evidence']['response']), 'Second response source/order differs')
    retarget=events(rows,'arm_positioning_task_retarget')
    if finished:
        state=finished[0]['evidence'];require(len(before)==len(returns)==len(responses)==903 and not exceptions
            and state['consumed']==state['target_attempts']==state['target_returns']==903
            and state['last_global_command']==g+903 and state['end_clock']==list(by_clock[b+903]['clock'])
            and state['parking']['count']==0 and state['complete'] is True
            and len(retarget)==1 and retarget[0]['clock']==state['end_clock']
            and retarget[0]['phase_context']['segment_start_command_id']==g+903,
            'Second transport completion/retarget contains a gap, extra parking or incomplete feedback')
    return dict(verified=True,started=True,complete=bool(finished),targets=len(before),responses=len(responses),
        initial_command_id=g,final_transport_command_id=g+903,baseline_clock=list(base['clock']),
        plan_sha256=plan['metrics']['target_sha256'],separate_owner_scopes=len(scopes),records=records)


def terminal_checks(entry,rows,transactions,phases,business):
    terminal=single._one(rows,'lifecycle_runtime_terminal')
    if terminal is None:return None
    seal=single._one(rows,'probe_sealed');finals=events(rows,'lifecycle_runtime_final_control_feedback')
    require(seal is not None and len(finals)==2 and business['complete']
        and transactions['pending'] is None and transactions['commits']==transactions['feedback'],
        'Final terminal lacks both deliveries and consumed final feedback')
    final=finals[-1];prefix=entry['sealed_probe']['raw_evidence_ref'];tail=phases['tails'][1]
    require(terminal['journal_sequence']<=prefix['last_sequence']
        and seal['journal_sequence']==prefix['last_sequence']+1
        and terminal['physical_stop']=='STOP_UNCONFIRMED'
        and final['clock']['post_count']==tail['final_native_step'] and final['clock']==terminal['clock'],
        'Final terminal/seal/native endpoint differs')
    tails=events(rows,'lifecycle_runtime_completion_tail_selected')
    require(len(tails)==2 and all(0<=finals[k]['monotonic_seconds']-tails[k]['monotonic_seconds']<10 for k in (0,1)),
        'A request completion tail exceeded its independent wall budget')
    last=events(rows,'arm_positioning_sample')[-1]
    return dict(schema='cr12_hold_camera_terminal_evidence_v1',profile=contract.CANDIDATE,verified=True,
        final_clock=list(last['evidence']['sample']['clock']),sealed_prefix=copy.deepcopy(prefix),
        source_sequence=last['journal_sequence'],terminal_sequence=terminal['journal_sequence'],
        probe_sealed_sequence=seal['journal_sequence'],final_feedback_command_id=phases['completion_feedback_command_id'],
        final_sample_duration='NOT_RECORDED',old_last_sample_markers_inferred=False,native_calls=0)


def business_layers(business):
    return dict(CLAIM_BEFORE_CONTROL='PASS' if business['claim_before_control'] else 'NOT_ESTABLISHED',
        SAME_EPISODE_TWO_BINDINGS='PASS' if len(business['bindings'])==2 else 'NOT_ESTABLISHED',
        D12_EXECUTION_COVERAGE='PASS' if business['business_transition_count'] and not business['unadmitted_intervals'] else 'NOT_ESTABLISHED',
        CURRENT_COMPLETION_EVIDENCE='PASS' if business['completion_count'] and business['completion_evidence_verified'] else 'NOT_ESTABLISHED',
        AUTHORITY_COMPLETION=f"ACCEPTED_C_COUNT_{business['completion_count']}",
        RECEIPT_DELIVERY=business['receipt_count'],CAMERA_RETIREMENT=business['camera_retire_count'],
        ADAPTER_RETIREMENT=business['adapter_retire_count'],
        TERMINAL_HISTORY_ACK='PASS' if business['terminal_ack_count']==1 else 'NOT_ESTABLISHED')


def execution_budgets(entry,rows,business):
    paths=entry['runtime'].get('task_path_times',[])
    require(len(paths)<=2 and [p['task_id'] for p in paths]==list(range(len(paths))),
        'Per-task execution path accounting repeated or skipped')
    for k,path in enumerate(paths):
        require(0<=path['end']-path['start']<=path['elapsed']<contract.TASK_EXECUTION_SECONDS[k]
            and (k==0 or path['start']==paths[k-1]['end']),
            'Task wall time exceeded its bound or omitted an inter-task gap')
    if business['complete']:require(len(paths)==2,'Final completion lacks both bounded task paths')
    carriers=len(events(rows,'task_station_planar_target_before'))
    commands=len(events(rows,'arm_positioning_intent'))
    require(carriers<=1806 and commands<=4521 and business['business_transition_count']<=462,
        'Whole-App carrier/joint/business budget exceeded')
    return dict(verified=True,task_paths=copy.deepcopy(paths),carrier_targets=carriers,
        joint_transactions=commands,business_transitions=business['business_transition_count'])


def failure_prefix_checks(entry,rows):
    """Retain actual partial delivery and failure ordering, without completing it."""
    failures=events(rows,'lifecycle_failure')
    require(len(failures)<=1,'Repeated canonical failure delivery record')
    if not failures:return dict(applicable=False,verified=True)
    failure=failures[0];partial=failure.get('partial_intervals',[])
    blocks=events(rows,'lifecycle_block_complete');begins=events(rows,'lifecycle_block_begin')
    origins=events(rows,'lifecycle_origin');by_seq={r['journal_sequence']:r for r in rows}
    require(len(origins)<=1 and len(partial)<=12,'Failure partial interval budget differs')
    start=blocks[-1]['end_step'] if blocks else origins[0]['step'] if origins else None
    if partial:
        require(start is not None and len(begins)==len(blocks)+1,
            'Partial delivery lacks its original current Ak')
        begin=begins[-1]
        require(begin['start_step']==start and begin['block_index']==len(blocks)+1
            and [v['step'] for v in partial]==list(range(start+1,start+len(partial)+1)),
            'Partial failure prefix is not the exact next D12 intervals')
        for interval in partial:
            source=by_seq.get(interval['source_ref']['journal_sequence'])
            require(source is not None and source['event']==interval['source_ref']['event']
                and begin['journal_sequence']<source['journal_sequence']<failure['journal_sequence'],
                'Partial failure interval lacks its original admitted source')
            clock=source.get('sample',source.get('evidence',{}).get('sample',{})).get('clock')
            require(clock==[interval['step'],interval['time']], 'Partial source clock differs')
        require(failure['last_step']==partial[-1]['step'],'Failure last delivery boundary differs')
    source_rows=events(rows,'mounted_native_sample')
    after=[dict(event=s['event'],journal_sequence=s['journal_sequence'],clock=s['sample']['clock'])
        for s in source_rows if failure.get('last_step') is not None and s['sample']['clock'][0]>failure['last_step']]
    selected=[]
    for row in rows:
        name=row['event']
        if name in ('failure','mounted_guard_failure','lifecycle_failure','sequential_stop_requested',
                    'source_STOPPED_cleanup','hold_camera_release'):
            selected.append(copy.deepcopy(row))
        elif name=='sequential_legacy_exit' and row['journal_sequence']>=(source_rows[-1]['journal_sequence'] if source_rows else 0):
            selected.append(copy.deepcopy(row))
        elif name=='probe_sealed':
            selected.append(dict(event=name,journal_sequence=row['journal_sequence'],
                raw_evidence_ref=copy.deepcopy(row['probe']['raw_evidence_ref']),
                first_failure=copy.deepcopy(row['probe']['first_failure']),
                sequential_guard=copy.deepcopy(row['probe']['sequential_guard'])))
    return dict(applicable=True,verified=True,complete_business_blocks=len(blocks),
        complete_business_intervals=12*len(blocks),partial_business_intervals=len(partial),
        business_intervals_total_consumed=12*len(blocks)+len(partial),
        partial_intervals=copy.deepcopy(partial),last_business_step=failure.get('last_step'),
        current_begin=copy.deepcopy(begins[-1]) if len(begins)>len(blocks) else None,
        sources_after_last_business_delivery=after,
        last_source=copy.deepcopy(source_rows[-1]) if source_rows else None,
        first_failure=copy.deepcopy(entry['runtime'].get('first_failure')),
        abnormal_admission_error=copy.deepcopy(failure.get('abnormal_admission')),
        canonical_failure_delivery_status='FAILED' if failure.get('abnormal_admission') else
            'RECORDED_NO_SECONDARY_ERROR_NOT_AN_INDEPENDENT_DOMAIN_READ',
        ordered_tail=selected,physical_stop='STOP_UNCONFIRMED')


def raw_checks(entry,attempt,*,shared,decoded=None,review_output_dir=None):
    result=dict(complete=False,protocol_complete=False,valid_failure_prefix=False,compact_seal_verified=False,
        physical_decision_obtained=False,errors=[],actual_arm_enable=False,camera_requests=0,host_transactions=0)
    business=None
    try:
        if decoded is not None and review_output_dir is not None:
            # Explicit retained-cache CPU review only. The live wrapper reloads
            # this module but keeps its shared readiness dependency resident.
            # Refresh that exact pure reviewer, never the runtime or control math.
            import importlib
            dependency=importlib.reload(planar.readiness)
            source=Path(dependency.__file__).resolve()
            result['offline_review_dependency_refresh']=dict(
                module=dependency.__name__,path=source.relative_to(ROOT).as_posix(),
                sha256=planar.sha(source),scope='EXPLICIT_CACHED_CPU_REVIEW_ONLY',
                raw_decode_added=0)
        decoded=hydrate(entry,attempt) if decoded is None else decoded
        rows=decoded['raw_rows'];actual=decoded['entry']
        result.update(compact_seal_verified=True,prefix_verification=decoded['prefix_verification'])
        business=lifecycle_checks(rows)
        result.update(lifecycle_reconnection=business,host_transactions=business['business_transition_count'],
            layers=business_layers(business))
        result['failure_prefix']=failure_prefix_checks(actual,rows)
        arm._review_decoded(decoded,attempt,shared=shared,result=result,candidate_contract=contract,
            review_output_dir=review_output_dir)
        tx=result['arm_positioning'];phases=phase_checks(rows,tx)
        transport=transport_checks(actual,rows,tx,shared=shared)
        cameras=[hold.camera_checks(actual,rows,attempt,tx,candidate_contract=contract,
            execution_binding=binding,task_index=k) for k,binding in enumerate(business['bindings'])]
        reuse=hold.two_request_reuse_checks(rows)
        budgets=execution_budgets(actual,rows,business)
        camera_complete=len(cameras)==2 and all(camera['complete'] for camera in cameras)
        result.update(hold_phase_review=phases,hold_camera=dict(requests=cameras,reuse=reuse,complete=camera_complete),
            second_transport=transport,execution_budgets=budgets,lifecycle_reconnection=business,
            camera_requests=sum(int(camera.get('camera_on',False)) for camera in cameras),
            host_transactions=business['business_transition_count'],
            complete=bool(result['complete'] and camera_complete and transport['complete'] and business['complete']),
            protocol_complete=bool(tx['positioned'] and camera_complete and transport['complete'] and business['complete']),
            valid_failure_prefix=not business['complete'],control_authority='CLAIM_BOUND_BLOCK_CAPABILITY')
        proof=terminal_checks(actual,rows,tx,phases,business)
        if proof is not None:result['hold_camera_terminal_evidence']=proof
        result['layers'].update(SECOND_TRANSPORT='PASS' if transport['complete'] else 'NOT_ESTABLISHED',
            CAMERA_REUSE='PASS' if reuse['bindings']==reuse['retirements']==2 else 'NOT_ESTABLISHED',
            PHYSICAL_EXECUTION_AND_CAPTURE='PASS' if camera_complete else 'NOT_ESTABLISHED',
            ARTIFACTS_SAVED=sum(bool((camera.get('artifact') or {}).get('verified')) for camera in cameras),
            PHYSICAL_STOP='STOP_UNCONFIRMED',HOST='CANONICAL_LIFECYCLE',LEARNING='NOT_RUN')
    except (OSError,ValueError,KeyError,TypeError,IndexError,AssertionError,RuntimeError) as exc:
        result['errors'].append(repr(exc));result['complete']=False;result['protocol_complete']=False
    if business is not None:
        result['lifecycle_reconnection']=business;result['host_transactions']=business['business_transition_count']
        result.setdefault('layers',{}).update(business_layers(business))
    return result


def outcome(entry,outer):
    raw=outer.get('transfer_validation') or {};business=raw.get('lifecycle_reconnection') or {}
    physical=bool(raw.get('first_physical_failure') or any(f['kind']=='CURRENT_HOLD'
        for f in raw.get('arm_positioning',{}).get('failures',[])))
    decision=physical or business.get('completion_count')==2 or raw.get('complete') is True
    value=planar.outcome(entry,dict(outer,transfer_validation=dict(raw,physical_decision_obtained=decision)))
    value.update(lifecycle_reconnection=business,hold_camera=raw.get('hold_camera'),second_transport=raw.get('second_transport'),
        physical_stop='STOP_UNCONFIRMED',learning='NOT_RUN',scanning='RGBA_INTERFACE_ONLY')
    if decision:value.update(milestone_stop_required=True,milestone_state='MILESTONE_STOP',
        milestone_reason='bounded_two_task_result_obtained',constructor_recovery_eligible=False,engineering_recovery_eligible=False)
    return value

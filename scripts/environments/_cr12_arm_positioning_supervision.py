"""Read-only reconstruction of the prefix and bounded arm transactions.

Only copied journal packets and the original pure numerical controllers are
used here. No simulator, mutable native view, setter or physics owner exists.
"""
from __future__ import annotations
import copy
import math
from bisect import bisect_left
from pathlib import Path
from types import SimpleNamespace
import numpy as np

import _cr12_arm_positioning_profile as contract
import _cr12_arm_positioning_contract as active
import _cr12_arm_positioning_session as session
import _cr12_task_station_planar_supervision as planar
import _cr12_sleep_off_intervention_supervision as sleep
import _cr12_compact_evidence as evidence
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_root_body_twist_reread import validate_context

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_arm_positioning.py'
SELF='scripts/environments/supervise_cr12_arm_positioning.py'
HELPER='scripts/environments/_cr12_arm_positioning_supervision.py'
NEW_CPU_SOURCES=set(sleep.NEW_CPU_SOURCES)|{ENTRY,SELF,HELPER}
NEW_CPU_SOURCES |= {'scripts/environments/_cr12_arm_positioning_'+name+'.py'
    for name in ('profile','contract','runtime','adapter','session')}
NEW_CPU_SOURCES |= {'source/isaaclab_tasks/test/test_cr12_arm_positioning_'+name+'.py'
    for name in ('contract','adapter','session','runtime','supervision','registration')}
NEW_CPU_SOURCES |= {'scripts/environments/'+name+'.py' for name in (
    '_cr12_compact_evidence','_cr12_mounted_transfer_scene','_cr12_mounted_transfer_supervision',
    '_cr12_sleep_off_intervention_supervision')}
REQUIRED=sleep.REQUIRED|NEW_CPU_SOURCES
COMMON=tuple(k for k in sleep.COMMON if k!='prior_sleep_reference')+(
    'prior_sleep_off_reference','arm_design_reference')
PRIOR=ROOT/'logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01'
REFERENCE_FILES=frozenset(('preflight.json','result.json','supervisor_result.json'))
DESIGN=ROOT/'logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro'
DESIGN_FILES=frozenset(('terminal_cache.json','terminal_analysis.json','ports_audit.json',
    'adapter_cpu.json','takeover_cpu.json','positioning_budget_cpu.json'))
FIRST_REASON='bounded_post_arrival_arm_positioning'
require,exact,events=planar.require,planar.exact,planar._events
pc=planar.pc


def read_prior(frozen):
    for field,folder,names in (('prior_sleep_off_reference',PRIOR,REFERENCE_FILES),
            ('arm_design_reference',DESIGN,DESIGN_FILES)):
        refs=frozen.get(field) or {}
        require(set(refs)==names,'Exact accepted direct bindings required: '+field)
        for name,digest in refs.items():require(planar.sha(folder/name)==digest,'Accepted evidence changed: '+name)
    old=planar.read_json(PRIOR/'supervisor_result.json');raw=old['transfer_validation']
    require(old['candidate']==sleep.contract.CANDIDATE and raw['errors']==[] and raw['complete'] is True
        and raw['protocol_complete'] is True and raw['sleep_off_intervention']['independently_verified'] is True
        and old['all_owned_processes_exited'] is True and old['remaining_owned_pids']==[],
        'Accepted sleep-off source/route evidence differs')
    # The historical resource failure is evidence, never a prerequisite PASS.
    require(old['resource_closeout_pass'] is False,'Historical resource failure was rewritten')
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
def completion_checks(entry,outer,attempt,*,shared):
    return planar.completion_checks(entry,outer,attempt,shared=shared,candidate_contract=contract,
        reference_validator=read_prior,raw_reviewer=raw_checks)


def _numeric_state(controller):
    return {k:v for k,v in session.controller_state(controller).items() if k!='object_id'}


def prediction_checks(context,sample,proposal,recorded,*,candidate_contract=None):
    """Recompute the full phase-specific packet from source poses and q_cmd."""
    from _cr12_mounted_transfer_scene import validate_positioning_prediction,validate_current_geometry
    profile=candidate_contract or contract
    phase=proposal.get('phase_context',{}).get('execution_phase','ARM_POSITIONING')
    expected=validate_positioning_prediction(context,sample,proposal['q_cmd'],
        profile=profile.CANDIDATE,execution_phase=phase)
    if getattr(profile,'TWO_TASK_CONTINUATION',False) and phase=='TRANSPORT_JOINT_HOLD':
        # The N2 runtime adds a second, unlabeled envelope packet during joint
        # hold. Rebuild it from its original source, never from saved results.
        envelope_rows=[]
        for name,poses in context['model'].sanity_samples(
                sample['q'],proposal['q_cmd'],np.asarray(sample['body_poses']['agv'])):
            predicted=copy.deepcopy(sample);predicted['body_poses']=poses
            predicted['q']=(np.asarray(sample['q'])+np.asarray(proposal['q_cmd']))*.5 \
                if name=='midpoint' else np.asarray(proposal['q_cmd'])
            envelope_rows.append(validate_current_geometry(context,predicted,
                execution_phase=phase,profile=profile.CANDIDATE))
        if any(row.get('status')!='PASS' for row in envelope_rows):
            expected=dict(status='NOT_ESTABLISHED',transport_envelope_samples=envelope_rows)
        else:
            expected=dict(expected,transport_envelope_samples=envelope_rows,execution_phase=phase)
    require(exact(recorded,expected),'Predicted geometry differs from actual source and proposal: '
        +str(dict(command_id=proposal.get('command_id'),execution_phase=phase,
            expected_keys=sorted(expected),recorded_keys=sorted(recorded))))
    return expected


def _state_matches(saved,controller,controller_id):
    require(saved.get('object_id')==controller_id and exact(
        {k:v for k,v in saved.items() if k!='object_id'},_numeric_state(controller)),
        'Persistent controller identity or inherited/committed numerical state differs')


def _context(ctx,sample,first,*,allow_handoff=False):
    validate_context(ctx,ctx)
    require(exact(ctx['identity'],first['identity']) and exact(ctx['view_identity'],first['view_identity'])
        and [ctx['clock']['post_count'],ctx['clock']['completed_time_s']]==list(sample['clock'])
        and ctx['owner']['accepted_sequence']==sample['clock'][0]
        and (ctx['owner']['owner_token']==sample['clock'][0] or (allow_handoff
            and ctx['owner'].get('scope_kind')=='SAME_BOUNDARY_HANDOFF'
            and ctx['owner'].get('handoff_serial')==1)),
        'Arm transaction crossed Stage/PLAY/view/serial owner or source boundary')


def _source_reference(ref,row,sample,index):
    require(isinstance(ref,dict) and ref.get('event') in ('mounted_native_sample','arm_positioning_sample'),
        'Arm source must refer to an actual durable source event')
    saved=index.get(ref.get('journal_sequence'))
    require(saved is not None and saved['event']==ref['event'] and saved['journal_sequence']<row['journal_sequence'],
        'Arm source reference is unavailable or not durable before use')
    original=saved.get('sample') if saved['event']=='mounted_native_sample' else saved['evidence']['sample']
    require(exact(original,session.plain(sample)),'Arm source reference changed the actual sample')


def recompute_proposal(sample,model,controller,*,segment,local_step,transport_q=None,segment_clock=None):
    """Original pure controller replay from one already authenticated actual source."""
    reference=None if transport_q is not None else segment.reference(local_step*pc.DT)
    if transport_q is not None:
        require(1<=local_step<=903,'Transport command outside its903 interval bound')
        qik=np.asarray(transport_q,dtype=float).copy()
        dls=dict(mode='FIXED_JOINT_REFERENCE',reference_locked_at=segment_clock,world_goal_tracking=False,q_hold=qik)
    else:qik,dls=planar.handoff.numpy_dls_actual(planar._native_preview_sample(sample),reference,model)
    proposal=controller.propose(sample['q'],sample['dq'],qik)
    return dict(reference=reference,q_ik=qik,dls=dls,q_cmd=proposal.q,dq_cmd=proposal.dq,
        raw_delta=proposal.raw_delta),proposal


def review_transactions(rows,samples,model,request,*,initial_state=None,source_admitted=None,candidate_contract=contract):
    """Replay one-way transfer and every observed command from original source.

    This independently calls the original pure integrator. Its CPU commits are
    reconstruction only and cannot authorize or submit any runtime command.
    """
    contract=candidate_contract
    hold_profile=getattr(contract,'HOLD_CAMERA',False)
    two_task=getattr(contract,'TWO_TASK_CONTINUATION',False)
    by_sequence={r['journal_sequence']:r for r in rows}
    sequences=[r['journal_sequence'] for r in rows]
    require(len(by_sequence)==len(rows),'Repeated journal sequence')
    sample_by_clock={tuple(s['clock']):s for s in samples}
    transfers=events(rows,'arm_positioning_transfer')
    require(len(transfers)<=1,'One-way transfer repeated')
    arm_rows=[r for r in rows if r.get('event','').startswith('arm_positioning_')]
    if not transfers:
        require(not any(r['event'] in ('arm_positioning_intent','arm_positioning_commit',
            'arm_positioning_target_attempt') for r in arm_rows),'Arm writes preceded transfer')
        return dict(independently_verified=True,transferred=False,commands=0,commits=0,feedback=0,
            positioned=False,intervals=[],physical_stop='STOP_UNCONFIRMED')
    transfer=transfers[0];t=transfer['evidence'];c0=t['c0'];first=sample_by_clock[tuple(t['clock'])]
    require(t['schema']==session.SCHEMA and t['profile']==contract.CANDIDATE and t['one_way'] is True
        and t['old_use_closed'] is True and t['camera_requests']==t['host_transactions']==0
        and type(t['baseline_completed']) is int and 2<=t['baseline_completed']<=4
        and c0==t['baseline_completed']+1023==first['clock'][0] and t['t0']==first['clock'][1],
        'Transfer boundary/authority differs')
    _source_reference(t['source_ref'],transfer,first,by_sequence)
    require(exact(t['request'],request),'Transferred task/goal differs from current bound request')
    goal=planar.handoff.validate_request(request,model)
    scanner=pc.scanner_from_ee(first['body_poses']['link_6'])
    require(exact(t['initial_scanner'],scanner.tolist()) and exact(t['fixed_world_goal'],goal.tolist()),
        'Initial actual Scanner or immutable world goal differs')
    require(contract.source_receipt_metrics(first,t['source_receipt'])['passed'],
        'Transfer used an unqualified original source receipt')
    old,new=t['old_controller'],t['new_controller']
    require(old['object_id']!=new['object_id'] and all(exact(old[k],new[k]) for k in old if k!='object_id'),
        'Transfer must change controller identity and preserve every numerical field')
    if initial_state is not None:
        require(all(exact(old[k],v) for k,v in initial_state.items()),'Retired ActualOnly anchor/state differs')
    controller=pc.CommandIntegrator(old['initial_q'],limits=old['limits'],dt=old['dt'],
        profile=pc.select_motion_profile(old['profile']))
    _state_matches(old,controller,old['object_id']);_state_matches(new,controller,new['object_id'])
    ctx0=t['context'];_context(ctx0,first,ctx0)
    segment=FrozenPoseSegment(scanner,goal);monitor=pc.PoseMonitor()
    segment_start=0;segment_clock=list(first['clock']);segment_kind='ARM';task_index=0;task_start=0;q_hold=None
    positioned_by_task={};segment_events=events(rows,'arm_positioning_transport_handoff')+events(rows,'arm_positioning_task_retarget')
    segment_events.sort(key=lambda row:row['journal_sequence']);seen_segments=set()
    proposals=events(rows,'arm_positioning_proposal');intents=events(rows,'arm_positioning_intent')
    failures=events(rows,'arm_positioning_transaction_failure');commit_rows=events(rows,'arm_positioning_commit')
    feedback_rows=events(rows,'arm_positioning_feedback')
    require(len(proposals)<=contract.ARM_COMMAND_LIMIT and len(intents)<=len(proposals) and len(feedback_rows)<=contract.ARM_FEEDBACK_LIMIT,
        'Bounded command/proposal/feedback count exceeded')
    require([r['evidence']['command_id'] for r in proposals]==list(range(1,len(proposals)+1)),
        'Command proposals repeated, skipped or continued after a failed proposal')
    commits=0;feedback_count=0;pending=None;last_committed=None;intervals=[];failures_seen=[];positioned_at=None
    setter_counts={k:dict(attempted=0,returned=0,exception=0) for k in ('position','velocity')}
    read_counts={k:dict(attempted=0,returned=0,exception=0) for k in setter_counts}
    consumed=set()
    for pos,proposal_row in enumerate(proposals):
        pe=proposal_row['evidence'];n=pe['command_id'];clock=tuple(pe['clock'])
        require(clock in sample_by_clock,'Command has no original actual source')
        sample=sample_by_clock[clock]
        if two_task:
            for switch in segment_events:
                if switch['journal_sequence']>=proposal_row['journal_sequence'] or switch['journal_sequence'] in seen_segments:continue
                require(switch['clock']==list(clock) and pending is None and commits==n-1,
                    'Segment transition must precede its first command at the same consumed boundary')
                _source_reference(switch['source_ref'],switch,sample,by_sequence)
                _state_matches(switch['controller'],controller,new['object_id'])
                ctx=switch['phase_context']
                require(ctx['task_index']==1 and ctx['segment_start_command_id']==commits
                    and ctx['segment_start_clock']==list(clock),'Segment reset changed global controller history')
                if switch['event']=='arm_positioning_transport_handoff':
                    require(task_index==0 and monitor.reached and segment_kind=='ARM','Transport preceded completed task0 positioning')
                    positioned_by_task[0]=positioned_at
                    q_hold=np.asarray(sample['q'],dtype=float).copy()
                    require(exact(switch['q_hold'],q_hold.tolist()),'Transport reference was not locked from the current actual once')
                    segment_kind='TRANSPORT';task_index=1;task_start=commits;positioned_at=None
                else:
                    require(segment_kind=='TRANSPORT' and commits-segment_start==903,'Retarget preceded903 transport feedbacks')
                    from _cr12_two_task_fixture import world_goal
                    goal=world_goal(1);scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
                    require(exact(switch['initial_scanner'],scanner.tolist()) and exact(switch['fixed_world_goal'],goal.tolist()),
                        'Retarget changed fixed goal or substituted commanded arrival pose')
                    segment=FrozenPoseSegment(scanner,goal);monitor=pc.PoseMonitor();segment_kind='ARM';positioned_at=None
                segment_start=commits;segment_clock=list(clock);seen_segments.add(switch['journal_sequence'])
        require(n==commits+1 and pending is None and clock[0]==c0+n-1
            and abs(clock[1]-t['t0']-(n-1)*contract.H)<=contract.TIME_TOLERANCE_S,
            'Command/feedback order or native elapsed time differs')
        _source_reference(pe['source_ref'],proposal_row,sample,by_sequence)
        _context(pe['context'],sample,ctx0,allow_handoff=two_task)
        local_n=n-segment_start if two_task else n
        require(pe['source_digest']==session.digest(sample) and pe['controller_id']==new['object_id']
            and pe['generation']==controller.generation and pe['reference_time_s']==local_n*pc.DT,
            'Proposal source/controller/generation/time binding differs')
        if two_task:
            require(pe['task_index']==task_index and pe['local_step']==local_n and pe['global_command_id']==n
                and pe['phase_context']['segment_start_command_id']==segment_start
                and pe['phase_context']['task_start_command_id']==task_start
                and n-task_start <= (1809 if task_index==0 else 2712)
                and pe['phase_context']['segment_kind']==segment_kind,'Proposal task/local clock differs from actual segment entry')
        # NativeBaseProvider's selected arm Jacobian is a C-order copy. Restore
        # that original memory layout before exact NumPy DLS replay.
        replay,proposal=recompute_proposal(sample,model,controller,segment=segment,local_step=local_n,
            transport_q=q_hold if segment_kind=='TRANSPORT' else None,segment_clock=segment_clock)
        reference=replay['reference'];qik=replay['q_ik']
        for key,value in replay.items():
            require(exact(pe[key],session.plain(value)),'Recomputed DLS/integrator proposal differs: '+key)
        stop_sequence=proposals[pos+1]['journal_sequence'] if pos+1<len(proposals) else math.inf
        block=rows[bisect_left(sequences,proposal_row['journal_sequence']):bisect_left(sequences,stop_sequence)]
        intent=[r for r in block if r['event']=='arm_positioning_intent']
        require(len(intent)<=1,'Repeated target intent at one command')
        if not intent:
            require(pos==len(proposals)-1 and not any(r['event'] in ('arm_positioning_target_attempt',
                'arm_positioning_commit') for r in block),'Unsubmitted proposal has native writes')
            break
        ir=intent[0];ie=ir['evidence'];consumed.add(ir['journal_sequence'])
        require(transfer['journal_sequence']<ir['journal_sequence'] and ie['command_id']==n
            and ie['clock']==list(clock) and ie['source_digest']==pe['source_digest']
            and exact(ie['source_ref'],pe['source_ref']) and exact(ie['context'],pe['context'])
            and ie['generation_before']==controller.generation and ie['committed'] is False,
            'Target intent is not the freshly admitted proposal')
        _state_matches(ie['controller_before'],controller,new['object_id'])
        ids=ie['joint_ids'];require(sorted(ids)==list(range(6)) and ie['indices']==[0]
            and ie['dtype']=='float32' and ie['indices_dtype']=='uint32','Native six-column/instance mapping differs')
        expected={}
        for kind,p in (('position',proposal.q),('velocity',proposal.dq)):
            value=np.empty((1,6),np.float32);value[0,ids]=p;expected[kind]=value
            require(exact(ie[kind],value.tolist()),'Native intent is not the exact reordered float32 proposal')
        require(exact(ie['model_q'],proposal.q.tolist()) and exact(ie['model_dq'],proposal.dq.tolist()),
            'Model/native target intent differs')
        attempted=[r for r in block if r['event']=='arm_positioning_target_attempt']
        returned=[r for r in block if r['event']=='arm_positioning_target_return']
        require([r['kind'] for r in attempted] in ([],['position'],['position','velocity'])
            and [r['kind'] for r in returned] in ([],['position'],['position','velocity']),
            'Setters repeated, retried or executed outside position-then-velocity order')
        for ar in attempted:
            kind=ar['kind'];setter_counts[kind]['attempted']+=1
            require(ar['command_id']==n and ar['clock']==list(clock) and ar['api']=='set_dof_'+kind+'_targets'
                and ar['journal_sequence']>ir['journal_sequence'],'Setter attempt escaped its intent')
            calls=[r for r in block if r['event']=='mounted_native_call' and r.get('scope')=='articulation'
                and r.get('api')==ar['api']]
            require(len(calls)==1 and calls[0]['before_clock']==list(clock)
                and calls[0]['journal_sequence']>ar['journal_sequence'],'Setter lacks one original native call')
            exception=[r for r in block if r['event']=='mounted_native_exception' and r.get('scope')=='articulation'
                and r.get('api')==ar['api']]
            setter_counts[kind]['exception']+=len(exception)
            require(len(exception)<=1,'Repeated native setter exception')
        for rr in returned:
            kind=rr['kind'];setter_counts[kind]['returned']+=1
            require(rr['command_id']==n and rr['clock']==list(clock)
                and rr['returned_type']=='builtins.NoneType' and rr['returned'] is None,
                'Installed target API normal return must be actual None, never invented True')
            native=[r for r in block if r['event']=='mounted_native_return' and r.get('scope')=='articulation'
                and r.get('api')=='set_dof_'+kind+'_targets']
            require(len(native)==1 and native[0]['journal_sequence']<rr['journal_sequence'],
                'Target return is not backed by original native return')
        rb={};rbrows=events(block,'arm_positioning_readback')
        for kind in ('position','velocity'):
            attempts=[r for r in events(block,'arm_positioning_readback_attempt') if r['kind']==kind]
            records=[r for r in rbrows if r['kind']==kind]
            require(len(attempts)<=1 and len(records)<=len(attempts),'Target readback repeated or lacks attempt')
            read_counts[kind]['attempted']+=len(attempts);read_counts[kind]['returned']+=len(records)
            if attempts and not records:
                read_counts[kind]['exception']+=len([r for r in block if r['event']=='mounted_native_exception'
                    and r.get('api')=='get_dof_'+kind+'_targets' and r['journal_sequence']>attempts[0]['journal_sequence']])
            if not records:continue
            r=records[0];a=attempts[0]
            require(len(returned)==2 and returned[-1]['journal_sequence']<a['journal_sequence']<r['journal_sequence']
                and r['clock']==a['clock']==list(clock) and r['command_id']==a['command_id']==n,
                'Post-submit readback precedes both returns or crossed a boundary')
            native=[x for x in block if x['event']=='mounted_native_getter'
                and x.get('scope')=='articulation' and x.get('api')=='get_dof_'+kind+'_targets'
                and a['journal_sequence']<x['journal_sequence']<r['journal_sequence']]
            require(len(native)==1 and native[0]['before_clock']==native[0]['after_clock']==list(clock)
                and exact(native[0]['packet'],r['packet']),'Post-submit copy lacks its actual native packet')
            packet=r['packet'];require(packet['descriptor']['shape']==[1,6]
                and packet['descriptor']['dtype']=='float32','Target readback native dtype/shape differs')
            rb[kind]=np.asarray(packet['values'],np.float32)
        successful=events(block,'arm_positioning_commit')
        failed=events(block,'arm_positioning_transaction_failure')
        require(len(successful)<=1 and len(failed)<=1,'Transaction has duplicate commit/failure evidence')
        terminal=successful[0] if successful else failed[0] if failed else None
        require(terminal is not None,'Attempted transaction has no durable terminal truth')
        tx=terminal['evidence'];require(tx['command_id']==n and tx['clock']==list(clock),
            'Transaction terminal identity differs')
        if tx['committed']:
            ready=events(block,'arm_positioning_commit_ready')
            require(len(ready)==1 and len(returned)==2 and set(rb)=={'position','velocity'}
                and all(np.array_equal(rb[k],expected[k]) for k in rb)
                and max(r['journal_sequence'] for r in rbrows)<ready[0]['journal_sequence']<terminal['journal_sequence']
                and ready[0]['readbacks_match'] is True and ready[0]['position_and_velocity_returned'] is True
                and ready[0]['generation_before']==controller.generation,
                'Commit lacks durable two-target readback match and original generation')
            controller.commit(proposal,rb['position'][0,ids],rb['velocity'][0,ids]);commits+=1
            require(tx['generation_after']==controller.generation,'Observed commit generation differs')
            if successful:_state_matches(tx['controller_after'],controller,new['object_id'])
            pending=dict(command_id=n,clock=list(clock),q_cmd=proposal.q.tolist(),dq_cmd=proposal.dq.tolist(),
                generation=controller.generation,controller_id=new['object_id'])
            require(exact(tx['pending'],pending),'Committed command/pending truth differs')
            last_committed=copy.deepcopy(pending)
        else:
            require(not successful and tx['generation_after']==controller.generation and tx['pending'] is None
                and pos==len(proposals)-1,'Partial write was committed, retried or erased')
        feedback=[r for r in block if r['event']=='arm_positioning_feedback']
        require(len(feedback)<=1 and (not feedback or tx['committed']),'Feedback has no committed command')
        record=dict(command_id=n,submit_clock=list(clock),source_sequence=pe['source_ref']['journal_sequence'],
            intent_sequence=ir['journal_sequence'],
            readback_sequences={r['kind']:r['journal_sequence'] for r in rbrows},
            commit_or_failure_sequence=terminal['journal_sequence'],
            feedback_sequence=feedback[0]['journal_sequence'] if feedback else None,
            reference=None if reference is None else reference.tolist(),q_ik=qik.tolist(),q_cmd=proposal.q.tolist(),dq_cmd=proposal.dq.tolist(),
            q_actual=np.asarray(sample['q']).tolist(),dq_actual=np.asarray(sample['dq']).tolist(),
            setter_attempts=[r['kind'] for r in attempted],setter_returns=[r['kind'] for r in returned],
            committed=tx['committed'],generation=controller.generation,status=tx['status'],feedback=None)
        if feedback:
            fr=feedback[0];fe=fr['evidence'];actual=sample_by_clock[tuple(fe['clock'])]
            require(fe['command_id']==n and actual['clock'][0]==c0+n and fe['status']=='OBSERVED_AFTER_ONE_PHYSICS_INTERVAL'
                and terminal['journal_sequence']<fr['journal_sequence'] and exact(fe['last_committed'],pending),
                'Feedback is not the next physical interval of this command')
            _source_reference(fe['source_ref'],fr,actual,by_sequence)
            if source_admitted is not None:require(tuple(actual['clock']) in source_admitted,
                'PoseMonitor was run on an unqualified actual source')
            actual_scanner=pc.scanner_from_ee(actual['body_poses']['link_6'])
            for key,value in dict(q=actual['q'],dq=actual['dq'],scanner=actual_scanner,reference=reference,
                    q_change=np.asarray(actual['q'])-sample['q'],dq_change=np.asarray(actual['dq'])-sample['dq']).items():
                require(exact(fe[key],session.plain(value)),'Next-physics actual feedback differs: '+key)
            observed=None
            if segment_kind!='TRANSPORT' and (not hold_profile or not monitor.reached):
                require(local_n<=960,'Original positioning feedback window exceeded')
                try:observed=monitor.observe(local_n,actual['clock'][1]-segment_clock[1],actual_scanner,reference,goal,actual['dq'],guards_passed=True)
                except pc.PoseCheckError as exc:
                    observed=copy.deepcopy(monitor.last_sample);failures_seen.append(dict(
                        kind='ORIGINAL_POSE_MONITOR',command_id=n,category=exc.category))
                if monitor.reached and positioned_at is None:positioned_at=n
            require(exact(fe['monitor'],observed),'Original PoseMonitor result differs')
            if two_task:
                require(fe['task_index']==task_index and fe['global_command_id']==n and fe['local_step']==local_n,
                    'Feedback task/local/global clock changed')
                if segment_kind=='TRANSPORT':
                    require(exact(fe.get('transport_hold'),session.plain(dict(q_hold=q_hold,world_goal_tracking=False,
                        q_error=np.asarray(actual['q'])-q_hold))) and fe.get('hold') is None,
                        'Transport feedback incorrectly tracked the old WORLD goal')
            if hold_profile and positioned_at is not None and segment_kind!='TRANSPORT':
                from _cr12_single_view_capture import check_arrived_hold,CaptureRequestError
                ep,er=pc.pose_error(actual_scanner,goal)
                hold=dict(passed=True,position_error_m=ep,orientation_error_rad=er,
                    max_abs_dq=float(np.max(np.abs(actual['dq']))),clock=list(actual['clock']))
                try:check_arrived_hold(ep,er,actual['dq'])
                except CaptureRequestError as exc:
                    hold.update(passed=False,category=exc.category,message=str(exc),details=copy.deepcopy(exc.details))
                require(exact(fe.get('hold'),hold) and fe.get('historical_positioned') is True
                    and fe.get('positioned_at')==positioned_at,'Current hold or latched first positioning differs')
                import _cr12_acceleration_diagnostic_contract as acceleration
                phase=acceleration.phase_for_row(1023+n,contract.CANDIDATE,phase_context=fe.get('phase_context'))
                require(fe.get('execution_phase')==phase,'Feedback phase differs from its entry context')
                if not hold['passed']:failures_seen.append(dict(kind='CURRENT_HOLD',command_id=n,evidence=hold))
            feedback_count+=1;pending=None;record['feedback']=copy.deepcopy(fe)
        if failed:
            failures_seen.append(dict(copy.deepcopy(failed[0]['evidence']['error']),kind='TARGET_TRANSACTION'))
            require(pos==len(proposals)-1,'Command sequence continued after transaction failure')
        intervals.append(record)
    require(consumed=={r['journal_sequence'] for r in intents} and commits==len(commit_rows)+sum(
        r['evidence'].get('committed') is True for r in failures if not any(
            c['evidence']['command_id']==r['evidence']['command_id'] for c in commit_rows)),
        'Unbound intent/commit or hidden generation change')
    require(feedback_count==len(feedback_rows),'Unbound actual feedback')
    if two_task and positioned_at is not None:positioned_by_task[task_index]=positioned_at
    return dict(independently_verified=True,transferred=True,transfer=copy.deepcopy(t),
        commands=len(intents),proposals=len(proposals),commits=commits,feedback=feedback_count,
        positioned=monitor.reached and segment_kind=='ARM',positioned_at=positioned_at,monitor=copy.deepcopy(monitor.last_sample),pending=pending,
        positioned_by_task=positioned_by_task if two_task else {0:positioned_at},
        segment_transitions=[copy.deepcopy(row) for row in segment_events if row['journal_sequence'] in seen_segments],
        controller=_numeric_state(controller),controller_id=new['object_id'],retired_controller_id=old['object_id'],
        setter_counts=setter_counts,post_submit_readbacks=read_counts,last_committed=last_committed,
        intervals=intervals,failures=failures_seen,physical_stop='STOP_UNCONFIRMED',
        camera_requests=0,host_transactions=0,scanning='NOT_RUN',learning='NOT_RUN')


def terminal_evidence_checks(entry,rows,transaction_review):
    """Bind the actual arm terminal/seal tail to an already verified replay.

    Pure copied facts only. The caller authenticates either the full journal or
    a byte-bounded tail against its independently verified full-journal record.
    This supplements that replay; it does not replace native/numerical review.
    """
    require(entry.get('candidate')==contract.CANDIDATE
        and transaction_review.get('independently_verified') is True
        and transaction_review.get('transferred') is True
        and transaction_review.get('positioned') is True,'Verified positioned arm replay required')
    n=transaction_review['commits']
    require(type(n) is int and 1<=n<=960 and transaction_review['feedback']==n
        and transaction_review['pending'] is None,'Terminal command/feedback/pending differs')
    source_rows=events(rows,'arm_positioning_sample');endpoints=events(rows,'execution_endpoint_state')
    terminals=events(rows,'arm_positioning_terminal');seals=events(rows,'probe_sealed')
    require(source_rows and endpoints and len(terminals)==len(seals)==1,
        'Complete arm source/endpoint/terminal/seal tail required')
    source,endpoint,terminal,seal=source_rows[-1],endpoints[-1],terminals[0],seals[0]
    ev=source['evidence'];clock=list(ev['sample']['clock']);runtime=entry['runtime'];sealed=entry['sealed_probe']
    prefix=sealed['raw_evidence_ref'];stop=runtime['stop_intent']
    require(type(clock[0]) is int and clock[0]==transaction_review['transfer']['c0']+n
        and abs(clock[1]-transaction_review['transfer']['t0']-n*contract.H)<=contract.TIME_TOLERANCE_S,
        'Final actual source is not the reviewed command feedback boundary')
    require(ev['status']=='COMPLETE' and ev['phase']=='ARM_POSITIONING'
        and ev['arm_tick']==n and ev['relative_row']==1023+n and ev['controller']['generation']==n
        and ev['feedback']['command_id']==n and ev['feedback']['clock']==clock
        and exact(ev['feedback']['monitor'],transaction_review['monitor']),
        'Final source does not contain the independently recomputed actual feedback')
    def same_clock(value):
        return (isinstance(value,dict) and value.get('post_count')==clock[0]
            and value.get('completed_time_s')==clock[1] and value.get('pending')==0)
    require(all(same_clock(r['clock']) for r in (source,endpoint,terminal))
        and all(r['legacy_owner_token']==r['legacy_accepted_sequence']==clock[0]
            for r in (source,endpoint,terminal))
        and same_clock(stop['clock']) and stop['target_gate_closed'] is True
        and stop['reason']=='arm_positioning_positioned','Terminal source/owner/stop-intent boundary differs')
    require(terminal['status']=='POSITIONED' and terminal['arm_tick']==n
        and terminal['physical_stop']=='STOP_UNCONFIRMED','Arm terminal status was relabelled')
    state=terminal['session']
    require(state['phase']=='POSITIONED' and state['positioned'] is True
        and state['commits']==state['feedback_count']==state['controller']['generation']==n
        and state['pending'] is None and state['camera_requests']==state['host_transactions']==0
        and state['controller']['object_id']==transaction_review['controller_id']
        and exact({k:v for k,v in state['controller'].items() if k!='object_id'},transaction_review['controller'])
        and exact(state['last_feedback'],ev['feedback']),'Terminal session differs from verified actual transaction replay')
    require(source['journal_sequence']<endpoint['journal_sequence']<terminal['journal_sequence']
        <=prefix['last_sequence'] and seal['journal_sequence']==prefix['last_sequence']+1
        and prefix['schema']=='cr12_raw_prefix_reference_v1'
        and prefix['identity']['profile']==contract.CANDIDATE and prefix['failure'] is None
        and exact(seal['probe'],sealed),'Final source/endpoint/terminal is not inside the actual durable seal')
    for summary in (runtime,sealed):
        require(summary['sample_coverage']['last_clock']==clock
            and summary['static_event_refs']['execution_endpoint_state']==dict(
                event='execution_endpoint_state',journal_sequence=endpoint['journal_sequence'])
            and exact(summary['execution_endpoint_state_evidence'],endpoint['evidence'])
            and summary['arm_positioning']['last_source_ref']==dict(event='arm_positioning_sample',
                journal_sequence=source['journal_sequence'],clock=clock),
            'Final runtime/seal source or endpoint reference differs')
    require(exact(endpoint['evidence'],entry['fabric_intervention']['snapshots']['execution_endpoint']),
        'Final native endpoint differs from the saved Fabric/scene snapshot')
    return dict(schema='cr12_arm_terminal_evidence_v1',profile=contract.CANDIDATE,verified=True,
        scope='SUPPLEMENT_TO_VERIFIED_TRANSACTION_REPLAY',arm_tick=n,final_clock=clock,
        source_sequence=source['journal_sequence'],endpoint_sequence=endpoint['journal_sequence'],
        terminal_sequence=terminal['journal_sequence'],probe_sealed_sequence=seal['journal_sequence'],
        sealed_prefix=copy.deepcopy(prefix),stop_intent_clock=copy.deepcopy(stop['clock']),
        positioning_status='POSITIONED',physical_stop='STOP_UNCONFIRMED',
        final_sample_duration='NOT_RECORDED',old_last_sample_markers_inferred=False,native_calls=0)


def _geometry_context(entry,model):
    from _cr12_transport_envelope import load_cr12_geometry
    geometry=entry['carrier_configuration']['evidence']['geometry']
    return dict(geometry=geometry,model=model,info=dict(colliders=[dict(item,
        bbox_min=item['local_bbox_min'],bbox_max=item['local_bbox_max']) for item in geometry['colliders']]),
        envelope_geometry=load_cr12_geometry())


def _active_sources(entry,rows,samples,decisions,identity,model,plan,model_review,c0,*,candidate_contract=contract):
    """Original spatial/contact/joint guards plus the approved active deltas."""
    contract=candidate_contract
    from _cr12_mounted_transfer_scene import validate_current_geometry
    context=_geometry_context(entry,model);runtime=entry['runtime']
    source_by_clock={tuple(s['clock']):s for s in samples}
    contact_index=planar.mounted._contact_getter_index(rows)
    b=c0-1023;baseline=samples[b-1];stopped=samples[b+903-1]
    writer=object.__new__(planar.native.RootMotionWriter)
    writer.provider=SimpleNamespace(model=model,layout='carrier_floating')
    writer.check_counts={k:0 for k in ('identity','root_body','fk','jacobian','instantaneous_twist',
        'base_native_speed','base_actual_increment','base_native_acceleration')};writer.maxima={}
    writer.measurement_dt=contract.H;writer.dt=pc.DT
    initial=events(rows,'arm_positioning_transfer')[0]['evidence']['old_controller'] if events(rows,'arm_positioning_transfer') else None
    require(initial is not None or not decisions,'Active source precedes a completed transfer')
    controller=None if initial is None else pc.CommandIntegrator(initial['initial_q'],limits=initial['limits'])
    two_task=getattr(contract,'TWO_TASK_CONTINUATION',False)
    transport_admissions=events(rows,'two_task_transport_admission') if two_task else []
    require(len(transport_admissions)<=1,'Second transport admission repeated')
    second_base=second_plan=second_stop=None
    if transport_admissions:
        admission=transport_admissions[0]['evidence'];second_base=source_by_clock[tuple(admission['clock'])]
        second_plan=planar.contract.compile_trajectory(second_base,task_id=1,profile=contract.CANDIDATE)
        require(exact(admission['plan'],session.plain(second_plan))
            and admission['sample_sha256']==session.digest(second_base)
            and exact(admission['residual_budget'],session.plain(planar.contract.residual_budget(second_base,second_plan))),
            'Second trajectory/current residual budget differs from the actual boundary')
        ix=second_base['clock'][0]+903-1
        second_stop=samples[ix] if ix<len(samples) else None
    admitted=set();physical=[];completed=[];details=[]
    for i,decision in enumerate(decisions,1):
        ev=decision['evidence'];sample=source_by_clock[tuple(ev['sample']['clock'])]
        require(sample['clock'][0]==c0+i and ev['arm_tick']==i and ev['relative_row']==1023+i
            and ev['phase'] in (('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD','TRANSPORT_JOINT_HOLD')
                if getattr(contract,'LIFECYCLE_RECONNECTION',False) else
                ('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','FINAL_FEEDBACK')
                if getattr(contract,'HOLD_CAMERA',False) else ('ARM_POSITIONING',))
            and exact(ev['sample'],session.plain(sample)),
            'Active actual source row/phase/clock differs')
        failures=[]
        def numeric(label,operation):
            try:return operation()
            except (RuntimeError,ValueError,KeyError,TypeError,AssertionError) as exc:
                failures.append(dict(gate=label,type=type(exc).__name__,category=getattr(exc,'category',None),message=str(exc)))
                return None
        numeric('original_spatial',lambda:writer._check_spatial(sample))
        numeric('carrier_com',lambda:writer._metric('carrier_com_max_abs_m',np.max(np.abs(sample['carrier']['com_local_xyz_xyzw'][:3])),1e-6))
        numeric('original_joint',lambda:controller.check_actual(sample['q'],sample['dq']))
        geometry=validate_current_geometry(context,sample,execution_phase=ev['phase'],profile=contract.CANDIDATE)
        if geometry['status']!='PASS':failures.append(dict(gate='geometry_collision',result=geometry))
        if ev.get('checks',{}).get('geometry') is not None:
            require(exact(ev['checks']['geometry'],geometry),'Active current geometry differs from original source bounds')
        mp,ma=pc.pose_error(sample['carrier']['pose'],sample['root_pose'])
        if mp>.0005 or ma>.001:failures.append(dict(gate='mount',position_m=mp,rotation_rad=ma))
        contact_failures,contact_errors=planar._partial_contact_failures(entry,rows,sample,decision,
            candidate_contract=contract,contact_index=contact_index)
        require(not contact_errors,'Active contact packets are not independently reconstructable: '+str(contact_errors))
        failures.extend(contact_failures)
        current=tuple(sample['clock']);previous=samples[sample['clock'][0]-2]
        options=model_review['options'][current]
        transporting=two_task and ev['phase']=='TRANSPORT_JOINT_HOLD'
        second=two_task and ev.get('phase_context',{}).get('task_index')==1
        if second:require(second_base is not None and transport_admissions[0]['journal_sequence']<decision['journal_sequence'],
            'Second task source preceded its actual transport admission')
        if transporting:
            local=sample['clock'][0]-second_base['clock'][0]
            require(ev['transport_row']==local and ev['carrier_consumed_target_index']==local-1,
                'Transport source/target consumption index differs')
            response=planar.contract.response_metrics(second_base,previous,sample,row=local,plan=second_plan,
                acceleration_policy=options['acceleration_policy'],acceleration_scope=options['acceleration_scope'])
        else:
            response=active.active_response_metrics(baseline,previous,sample,row=1023+i,
                plan=second_plan if second else plan,stop_baseline=second_stop if second else stopped,
                acceleration_scope=options['acceleration_scope'],motion_baseline=second_base if second else baseline)
        if ev.get('response') is not None:require(exact(ev['response'],session.plain(response)),
            'Active response/station/drift diagnosis differs')
        failures.extend(response['failures'])
        writer.last=previous;metrics={}
        numeric('original_base_motion',lambda:writer._check_base_motion_limits(sample,metrics,
            acceleration_sink=lambda observation:None,**options))
        motion=ev.get('original_motion')
        if motion is not None:
            require(motion['clock']==list(sample['clock']) and motion['previous_clock']==list(previous['clock'])
                and exact(motion['same_point_pair'],response['pair'])
                and all(exact(motion[k],v) if isinstance(v,dict) else math.isclose(motion[k],v,rel_tol=1e-10,abs_tol=1e-12)
                    for k,v in metrics.items())
                and exact(motion['interval_twist_w'],planar.native.interval_twist(previous['root_pose'],sample['root_pose'],contract.H).tolist())
                and motion['fd_denominator_s']==contract.H,'Original active FD/native-motion diagnostics differ')
        if ev['status']=='COMPLETE':
            require(not failures,'Complete active source violates an independently recomputed guard')
            expected_checks=set(active.ACTIVE_SOURCE_CHECKS)
            if transporting:expected_checks=(expected_checks-{'fixed_station'})|{'geometry_envelope','carrier_response'}
            receipt=ev['source_receipt'];require(active.active_source_receipt_metrics(sample,receipt)['passed']
                and set(receipt['checks'])==expected_checks
                and receipt['owner_token']==decision['legacy_owner_token']==sample['clock'][0]
                and receipt['controller_generation']==receipt['last_committed_command_id']==i,
                'Active receipt/generation/owner lacks actual guard coverage')
            require(ev['controller']['generation']==i,'Active source controller generation differs')
            admitted.add(current);completed.append(sample)
        else:
            require(i==len(decisions) and ev.get('source_receipt') is None,
                'Partial active source continued or claimed qualified receipt')
        if failures:physical.append(dict(row=1023+i,clock=list(sample['clock']),failures=failures))
        details.append(dict(row=1023+i,clock=list(sample['clock']),phase=ev['phase'],source_status=ev['status'],
            source_sequence=decision['journal_sequence'],q_actual=np.asarray(sample['q']).tolist(),
            dq_actual=np.asarray(sample['dq']).tolist(),response=response,failures=failures))
    if completed:
        clocks={tuple(s['clock']) for s in completed}
        contact_rows=[r for r in rows if r.get('event')!='mounted_contact_sample' or tuple(r['clock']) in clocks]
        backend=copy.deepcopy(runtime['mounted_backend'])
        backend['contacts']=[c for c in backend['contacts'] if tuple(c['clock']) in clocks]
        planar.mounted._parameter_and_contact_checks(contact_rows,completed,identity,backend,
            context['geometry'],readiness_profile=True,ready_index=None,expected_holds=0,check_joint_transactions=False)
    return dict(admitted=admitted,physical_failures=physical,rows=details,context=context,
        second_plan=second_plan,second_baseline=second_base)


def _active_targets(rows,decisions,transactions):
    """Bind each active pre-command target pair to the last real commit."""
    commits={r['command_id']:r for r in transactions['intervals'] if r['committed']}
    attempts_rows=events(rows,'mounted_drive_target_attempt')
    raw_rows=events(rows,'mounted_drive_target_raw')
    getter_index=planar.mounted._contact_getter_index(rows)['getters_by_api']
    for decision in decisions:
        ev=decision['evidence'];n=ev['arm_tick'];capture=ev.get('drive_targets')
        if capture is None:
            require(ev['status']!='COMPLETE','Complete active source skipped its native target pair')
            continue
        require(n in commits,'Active target source has no preceding committed command')
        transaction=commits[n];clock=ev['sample']['clock']
        for kind,key in (('position','q_cmd'),('velocity','dq_cmd')):
            item=capture.get(kind)
            if item is None:
                require(ev['status']!='COMPLETE','Complete active target pair missing one kind')
                continue
            attempts=[r for r in attempts_rows if r.get('event')=='mounted_drive_target_attempt'
                and r.get('phase')==ev.get('phase','ARM_POSITIONING') and r.get('kind')==kind and r['clock']==clock]
            require(len(attempts)==1,'Active source target getter skipped or repeated')
            raw=[r for r in raw_rows if r.get('event')=='mounted_drive_target_raw' and r.get('kind')==kind
                and r['evidence']['before_clock']==clock]
            require(len(raw)==1 and exact(raw[0]['evidence'],dict(item,valid=False)),
                'Active target original packet/reference differs')
            # Select by API and original sequence window, not clock: a second
            # wrong-clock packet inside that window must still be rejected.
            native=[r for r in getter_index.get(('articulation','get_dof_'+kind+'_targets'),[])
                if r.get('event')=='mounted_native_getter'
                and r.get('scope')=='articulation' and r.get('api')=='get_dof_'+kind+'_targets'
                and attempts[0]['journal_sequence']<r['journal_sequence']<raw[0]['journal_sequence']]
            require(len(native)==1 and exact(native[0]['packet'],item['packet'])
                and native[0]['before_clock']==native[0]['after_clock']==clock,'Active target is not a fresh original getter')
            ids=capture['native_mapping_metadata']['provider_joint_ids']
            actual=np.asarray(item['packet']['values'],np.float32)[0,ids]
            matched=np.array_equal(actual,np.asarray(transaction[key],np.float32))
            if ev['status']=='COMPLETE':require(item['valid'] is True and matched,
                'Complete active source target differs from last committed command')
        if ev['status']=='COMPLETE':
            require(capture['comparison']==dict(status='MATCH_LAST_COMMITTED_COMMAND',command_id=n,
                generation=n,all_comparisons_established=True),'Active target comparison still uses zero/gen0')


def _api_counts(entry,rows,samples,transactions,*,candidate_contract=contract):
    contract=candidate_contract
    getters={};calls={};returns={};exceptions={}
    for r in rows:
        event=r.get('event')
        if event in ('mounted_native_getter','mounted_native_call','mounted_native_return','mounted_native_exception'):
            key=r['scope']+'.'+r['api'];target=(getters if event=='mounted_native_getter' else calls
                if event=='mounted_native_call' else returns if event=='mounted_native_return' else exceptions)
            target[key]=target.get(key,0)+1
    allowed={'carrier.set_kinematic_targets_hook','articulation.set_dof_position_targets','articulation.set_dof_velocity_targets'}
    for key,count in calls.items():
        if any(p in key for p in ('.set_','.write_','.apply_')):require(key in allowed,'Forbidden native write: '+key)
    require(not any(r.get('event') in ('mounted_q_ref_frozen','mounted_joint_hold_before','mounted_joint_hold_return') for r in rows),
        'Old passive hold gained write authority')
    count=len(samples);require(count<=contract.SOURCE_LIMIT,'Native actual source budget exceeded')
    # get_coms has one independently authenticated static parameter read before
    # its once-per-source getter; it is counted separately, never hidden.
    parameter=events(rows,'mounted_parameter_admission');cut=parameter[0]['journal_sequence'] if parameter else -1
    source={}
    for api in planar.native.GETTERS:
        initial=sum(r.get('event')=='mounted_native_getter' and r.get('scope')=='articulation'
            and r.get('api')==api and r['journal_sequence']<cut for r in rows)
        total=getters.get('articulation.'+api,0);acquired=total-initial
        require(count<=acquired<=count+1 and acquired<=contract.SOURCE_LIMIT,'Original actual getter repeated or missing: '+api)
        source[api]=dict(total=total,static_parameter=initial,source=acquired)
    for kind in ('position','velocity'):
        key='articulation.set_dof_'+kind+'_targets'
        require(calls.get(key,0)==transactions.get('setter_counts',{}).get(kind,{}).get('attempted',0)<=contract.ARM_COMMAND_LIMIT,
            'Unbound native target setter or command budget exceeded')
        require(getters.get('articulation.get_dof_'+kind+'_targets',0)<=contract.LIMITS['joint_target_getters_each'],'Native target getter budget exceeded')
    runtime=entry['runtime'];backend=runtime['mounted_backend']
    update='simulation.update_articulations_kinematic'
    require(count<=calls.get(update,0)<=count+1 and calls.get(update,0)<=contract.SOURCE_LIMIT
        and count<=returns.get(update,0)<=calls.get(update,0) and exceptions.get(update,0)<=1,
        'Original update synchronization repeated, missing or exceeded source budget')
    for key,value in source.items():
        require(backend['calls'].get('articulation.'+key)==value['total'],
            'Mounted backend/source raw getter accounting differs: '+key)
    require(backend['calls'].get(update)==calls.get(update,0),
        'Mounted backend/update raw accounting differs')
    require(runtime.get('forbidden_runtime_writes_zero') is True and all(backend.get(k)==0 for k in (
        'simulation_views_created','physics_steps','root_pose_writes','root_velocity_writes','joint_state_writes','parameter_writes'))
        and backend['hold_submissions']==0,'Extra runtime view/physics/state/parameter write occurred')
    return dict(original_source_getters=source,update=dict(attempted=calls.get(update,0),returned=returns.get(update,0),
        exception=exceptions.get(update,0)),native_getters=getters,native_calls=calls,native_returns=returns,
        native_exceptions=exceptions,source_samples=count,command_setter_limit_each=contract.ARM_COMMAND_LIMIT,target_getter_limit_each=contract.LIMITS['joint_target_getters_each'],
        control_authority='FIXTURE_ARM_POSITIONING_ONLY',zero_forbidden_writes=True)


def _review_decoded(decoded,attempt,*,shared,result,candidate_contract=contract,review_output_dir=None):
    contract=candidate_contract
    entry,rows=decoded['entry'],decoded['raw_rows'];runtime=entry['runtime']
    require([r['journal_sequence'] for r in rows]==list(range(1,len(rows)+1)),'Journal sequence differs')
    require(all(r['profile']==contract.CANDIDATE and r['case_id']==contract.CASE for r in rows if 'guard_schema' in r),
        'Arm raw profile/case identity differs')
    prefix=events(rows,'arm_positioning_prefix_complete');require(len(prefix)<=1,'Prefix transfer boundary repeated')
    if not prefix:
        require(not events(rows,'arm_positioning_intent'),'Native command preceded durable prefix')
        planar._review_decoded(decoded,attempt,shared=shared,result=result,candidate_contract=contract.PREFIX_CONTRACT)
        result['arm_positioning']=dict(independently_verified=True,transferred=False,commands=0,commits=0,
            feedback=0,positioned=False,physical_stop='STOP_UNCONFIRMED')
        return
    identity=planar.previous._identity(entry,rows)
    planar.readiness._common_raw(entry,attempt,rows,limits=contract.LIMITS,disk_seal=decoded['sealed_probe'])
    samples,native_rows=planar.previous._samples(rows,identity)
    decisions=[r for r in rows if r.get('event') in ('mounted_drive_evidence_sample','arm_positioning_sample')]
    require(samples and len(samples)==len(decisions)<=contract.SOURCE_LIMIT,'All actual/source decisions must be covered')
    boundary=prefix[0];c0=boundary['boundary'][0]
    require(type(c0) is int and 1025<=c0<=1027 and boundary['boundary']==list(samples[c0-1]['clock'])
        and boundary['source_last_sequence']<boundary['journal_sequence'],'Prefix boundary differs from original c0 source')
    prows=[r for r in rows if r['journal_sequence']<boundary['journal_sequence']]
    pdec=events(prows,'mounted_drive_evidence_sample');require(len(pdec)==c0
        and all(d['evidence']['status']=='COMPLETE' for d in pdec),'Full original prefix is not durable at transfer')
    pentry=dict(entry,runtime=evidence.hydrate_runtime_summary(boundary['runtime'],prows))
    psamples=samples[:c0];presult={}
    request,model=planar._task_request(prows,psamples[0],attempt,candidate_contract=contract.PREFIX_CONTRACT)
    pre_model=planar._acceleration_review(pentry,prows,psamples,pdec,attempt,candidate_contract=contract.PREFIX_CONTRACT)
    receipts,targets=planar._source_checks(pentry,prows,identity,psamples,pdec,candidate_contract=contract.PREFIX_CONTRACT)
    plan=planar._protocol_checks(pentry,prows,psamples,pdec,receipts,presult,request=request,model=model,
        candidate_contract=contract.PREFIX_CONTRACT,model_review=pre_model)
    require(presult['protocol_complete'] and presult['readonly_handoff']['exported'],
        'Arm transfer cannot borrow an incomplete prefix or readonly analysis')
    intervention=sleep.review_intervention(pentry,prows,psamples,pdec,attempt,
        candidate_contract=contract.PREFIX_CONTRACT,historical=False)
    full_model=planar._acceleration_review(entry,rows,samples,decisions,attempt,candidate_contract=contract)
    adec=events(rows,'arm_positioning_sample')
    sources=_active_sources(entry,rows,samples,adec,identity,model,plan,full_model,c0,candidate_contract=contract)
    initial=events(rows,'mounted_readiness_controller_created')[0]['state']
    transactions=review_transactions(rows,samples,model,request,initial_state=initial,source_admitted=sources['admitted'],candidate_contract=contract)
    _active_targets(rows,adec,transactions)
    # Every original predicted collision record is replayed at its actual source
    # and proposal. It remains a two-FK-sample guard, not a swept-volume claim.
    proposals=events(rows,'arm_positioning_proposal');predictions=events(rows,'arm_positioning_prediction')
    proposal_sequences=[p['journal_sequence'] for p in proposals]
    sample_index={tuple(s['clock']):s for s in samples}
    for prediction in predictions:
        ix=bisect_left(proposal_sequences,prediction['journal_sequence'])-1
        require(ix>=0,'Prediction has no current command proposal')
        proposal=proposals[ix]['evidence'];sample=sample_index[tuple(proposal['clock'])]
        prediction_checks(sources['context'],sample,proposal,prediction['evidence'],candidate_contract=contract)
    if transactions['commands']:
        for intent in events(rows,'arm_positioning_intent'):
            n=intent['evidence']['command_id'];proposal=proposals[n-1]
            require(any(proposal['journal_sequence']<p['journal_sequence']<intent['journal_sequence'] for p in predictions),
                'Native intent preceded its required two-point geometry admission')
    counts=_api_counts(entry,rows,samples,transactions,candidate_contract=contract)
    saved=runtime.get('arm_positioning') or {};adapter=saved.get('adapter') or {};ss=saved.get('session')
    require(saved.get('prefix_complete') is True and saved.get('physical_stop')=='STOP_UNCONFIRMED'
        and saved.get('positioned') is transactions['positioned'] and saved.get('attempted_feedback') in (len(adec),len(adec)+1)
        and saved.get('complete_sources')==len(sources['admitted']) and saved.get('durable_samples')==len(adec)
        and saved.get('partial_samples')==sum(r['evidence']['status']!='COMPLETE' for r in adec),
        'Arm runtime summary changed actual source/positioning outcome')
    if saved['attempted_feedback']!=len(adec):require(runtime.get('first_failure') is not None,
        'Unmaterialized source acquisition was not a terminal execution failure')
    if transactions['transferred']:
        require(ss is not None and ss['commits']==transactions['commits'] and ss['feedback_count']==transactions['feedback']
            and ss['controller']['generation']==transactions['commits'] and exact(ss['pending'],transactions['pending'])
            and exact({k:v for k,v in ss['controller'].items() if k!='object_id'},transactions['controller'])
            and ss['camera_requests']==ss['host_transactions']==0,'Persistent session summary differs from raw transactions')
        require(adapter['transactions']==transactions['commands'],'Native transaction summary count differs')
    serial=shared.sequential_record_checks(entry,attempt,require_complete=transactions['positioned'],
        interval_contract=planar.interval_contract(runtime['actual_legacy_callback_expected'],candidate_contract=contract),raw_rows=rows)
    require(serial['complete'],'Sequential owner/closeout evidence differs: '+str(serial['errors']))
    first_physical=sources['physical_failures'][0] if sources['physical_failures'] else next((
        f for f in transactions.get('failures',[]) if f.get('kind')=='ORIGINAL_POSE_MONITOR'),None)
    valid=transactions['positioned'] or runtime.get('first_failure') is not None
    result.update(presult)
    result.update(complete=transactions['positioned'] and runtime.get('first_failure') is None,
        protocol_complete=transactions['positioned'],prefix_protocol_complete=True,
        valid_failure_prefix=bool(valid and not transactions['positioned']),
        physical_decision_obtained=bool(transactions['positioned'] or first_physical),
        source_samples=len(samples),observed_native_samples=len(samples),zero_forbidden_writes=True,
        original_prefix_source_guards='PASS',arm_positioning=transactions,arm_source_review=sources['rows'],
        native_api_accounting=counts,acceleration_diagnostics=full_model['summary'],
        first_model_deviation=full_model['first_model_deviation'],acceleration_policy_independently_recomputed=True,
        sleep_off_intervention=intervention,actual_arm_enable=transactions['transferred'],
        control_authority='FIXTURE_ARM_POSITIONING_ONLY' if transactions['transferred'] else 'NONE',
        first_physical_failure=first_physical,first_execution_failure=copy.deepcopy(runtime.get('first_failure')),
        sequential=serial,native_target_evidence=targets)
    result['layers'].update(ARM_TRANSFER='PASS' if transactions['transferred'] else 'NOT_ESTABLISHED',
        ARM_POSITIONING='POSITIONED' if transactions['positioned'] else 'FAIL' if first_physical else 'NOT_ESTABLISHED',
        PHYSICAL_STOP='STOP_UNCONFIRMED',CAMERA='NOT_RUN',HOST='NOT_RUN',LEARNING='NOT_RUN')
    if transactions['positioned'] and not getattr(contract,'HOLD_CAMERA',False):
        result['arm_terminal_evidence']=terminal_evidence_checks(entry,rows,transactions)
    # Small replay table is emitted once, from this already authenticated decode.
    table=[]
    source_rows={r['row']-1023:r for r in sources['rows']}
    for row in transactions['intervals']:
        feedback=row['feedback'];source=source_rows.get(row['command_id'])
        table.append(dict(arm_tick=row['command_id'],relative_row=1023+row['command_id'],
            submit_clock=row['submit_clock'],actual_clock=(None if source is None else source['clock']) if feedback is None else feedback['clock'],
            q_cmd=row['q_cmd'],dq_cmd=row['dq_cmd'],q_actual=(None if source is None else source['q_actual']) if feedback is None else feedback['q'],
            dq_actual=(None if source is None else source['dq_actual']) if feedback is None else feedback['dq'],reference=row['reference'],
            monitor=None if feedback is None else feedback['monitor'],hold=None if feedback is None else feedback.get('hold'),
            phase=None if source is None else source['phase'],committed=row['committed'],generation=row['generation'],
            source_sequence=row['source_sequence'],source_status=None if source is None else source['source_status'],
            command_raw_refs={key:row[key] for key in ('intent_sequence','readback_sequences',
                'commit_or_failure_sequence','feedback_sequence')},
            source_failures=[] if source is None else source['failures'],status=row['status']))
    table_path=Path(attempt if review_output_dir is None else review_output_dir)/'arm_interval_table.json'
    payload=dict(schema='cr12_arm_positioning_independent_interval_table_v1',candidate=contract.CANDIDATE,
        independently_recomputed=True,native_calls=0,rows=table)
    if table_path.exists():require(exact(planar.read_json(table_path),payload),'Existing independent interval table differs')
    else:shared.owned.exclusive_json(table_path,payload)
    result['arm_interval_table']=dict(path=table_path.name,sha256=planar.sha(table_path),row_count=len(table))
    # Avoid duplicating actual/reference trajectories in result.json.
    transactions.pop('intervals',None)


def raw_checks(entry,attempt,*,shared):
    result=dict(complete=False,protocol_complete=False,valid_failure_prefix=False,compact_seal_verified=False,
        physical_decision_obtained=False,errors=[],actual_arm_enable=False,camera_requests=0,host_transactions=0)
    try:
        decoded=hydrate(entry,attempt)
        result.update(compact_seal_verified=True,prefix_verification=decoded['prefix_verification'])
        _review_decoded(decoded,attempt,shared=shared,result=result)
    except (OSError,ValueError,KeyError,TypeError,IndexError,AssertionError,RuntimeError) as exc:
        result['errors'].append(repr(exc))
    return result


def outcome(entry,outer):
    value=planar.outcome(entry,outer);raw=outer.get('transfer_validation') or {};arm=raw.get('arm_positioning') or {}
    verified=arm.get('independently_verified') is True and not raw.get('errors')
    positioned=verified and arm.get('positioned') is True
    value.update(arm_positioning=arm,positioning_status='POSITIONED' if positioned else 'NOT_ESTABLISHED',
        actual_arm_enable=arm.get('transferred') is True,control_authority='FIXTURE_ARM_POSITIONING_ONLY'
            if arm.get('transferred') else 'NONE',physical_stop='STOP_UNCONFIRMED',
        camera_requests=0,host_transactions=0,scanning='NOT_RUN',learning='NOT_RUN',
        diagnostic_success=verified and (positioned or raw.get('valid_failure_prefix') is True))
    if verified and (positioned or raw.get('physical_decision_obtained')):
        value.update(milestone_stop_required=True,milestone_state='MILESTONE_STOP',
            milestone_reason='bounded_arm_positioning_result_obtained',constructor_recovery_eligible=False,
            engineering_recovery_eligible=False)
    return value

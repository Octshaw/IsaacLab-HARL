"""Independent, bounded-state review of the native/current-boundary handshake.

No execution helper or readiness predicate is imported.  Decisions are derived
from the ordered native, original callback, source, D12 and admission events.
Legacy evidence remains readable unless the caller explicitly requires this
schema; an observed outer marker also activates the checks.
"""
from __future__ import annotations
import copy
import math
from collections import deque
from _cr12_compact_evidence import EvidenceIntegrityError, PREFIX_SCHEMA
from _cr12_failure_closeout_contract import validate_wait_policy, W8_POLICY


def require(value, message):
    if not value:
        raise EvidenceIntegrityError('M2 current-boundary handoff: '+message)


class HandoffReviewSink:
    def __init__(self, *, required=False, closeout_contract=None, expected_administrative_budget=None,
            expected_wait_policy=None,scenario=None,contract=None):
        self.scenario=scenario
        self.contract=contract
        self.robot_ids=range(2 if scenario is None else scenario.robot_count)
        self.required=required;self.enabled=False;self.errors=[];self.verified=False
        self.pre=self.post=0;self.native=None;self.identity=None;self.sequence=0
        self.outer=0;self.active=False;self.returned=False;self.permitted=True
        self.before=None;self.owner=None;self.last_exit=None;self.released=None
        self.last_source=None;self.service=None;self.service_done=False;self.skipped=False
        self.waiting=False;self.failed=False;self.sealed=False;self.terminal=False
        self.blocked=False;self.close_pending=False
        self.Ak=None;self.block_start=None;self.collected=0;self.finalized=0
        self.intervals=0;self.origin=None;self.last_interval=None;self.terminal_acks=0
        self.counts={};self.tail=deque(maxlen=48)
        self.closeout_contract=closeout_contract;self.budget_outer=None;self.last_budget=None
        self.scope_selections={};self.retired_exclusions=0;self.camera_bindings={};self.camera_phases={}
        self.closeout_deadlines=None;self.closeout_end=None;self.snapshot_scope=None
        self.partial_snapshot=False;self.cleanup_events=[];self.wait_elapsed=[]
        self.expected_administrative_budget=copy.deepcopy(expected_administrative_budget)
        if contract is not None and (expected_administrative_budget or {}).get('administrative_budget'):
            from _cr12_failure_closeout_contract import validate_administrative_budget
            administrative=validate_administrative_budget(expected_administrative_budget['administrative_budget'])
            require(bool(contract.LIMITS.get('soft_resource_wall'))==(administrative['deadline_kind']=='RESOURCE_ESTIMATES_ONLY'),
                    'Supervisor and replay selected different resource deadline modes')
            require(administrative['owned_limit_s']==contract.LIMITS['owned_tree_s']
                and administrative['cumulative_limit_s']==contract.LIMITS['cumulative_tree_s'],
                'Owned/cumulative allocation differs from the frozen execution contract')
        if expected_wait_policy is not None and (not isinstance(expected_wait_policy,dict)
                or set(expected_wait_policy)!={'wait_policy','normal_watchdog_s'}):
            raise ValueError('External wait policy must be the exact two-field identity')
        self.expected_wait_policy=validate_wait_policy(**(expected_wait_policy or {}))
        self.wait_policy_cross_bound=expected_wait_policy is not None
        self.observed_wait_configuration=None
        self.failure_at_s=None;self.active_bindings={}
        self.current_interval_phase=None
        self.probe_goal=None;self.probe_collector_commits=0
        self.representative_paused=False
        self.tail_remaining={}
        self.wait_outcomes={};self.ready_over_one_count=0;self.ready_over_one_by_phase={}
        self.w8=self.expected_wait_policy['wait_policy']==W8_POLICY
        self.ready_seconds=[];self.over_five_phases={}
        self.first_callback_entry=None;self.phase_totals={};self.prefix_7089=None;self.outer_ref=None
        self.ready_over_one_examples=deque(maxlen=48)

    def consume(self,row,ref):
        event=row.get('event');self.counts[event]=self.counts.get(event,0)+1
        if event.startswith('m2_outer_') or event.startswith('m2_main_service_') or event in (
                'm2_callback_released','m2_next_update_permitted','m2_next_update_blocked',
                'm2_handoff_wait_begin','m2_handoff_wait_end','m2_handoff_budget',
                'm2_failed_closeout_begin','m2_failed_closeout_end','m2_failed_closeout_partial',
                'm2_camera_release_not_executed','m2_camera_released'):
            keys=('outer_id','clock','reason','outcome','closeout_contract','wait_began_s',
                'deadline_monotonic','actual_timeout_s','budget','waited_seconds','decision_at_s',
                'predicate_snapshot','failure_at_s','observed_at_s','deadlines','owner_released',
                'continuation_allowed','actual_attempted','qualification','consumer_qualification',
                'wait_policy','normal_watchdog_s')
            projected=dict(event=event,sequence=ref['journal_sequence'],
                **{key:copy.deepcopy(row[key]) for key in keys if key in row})
            if isinstance(row.get('exit'),dict):
                projected['release_timing']={key:copy.deepcopy(row['exit'][key]) for key in (
                    'writer_returned_at_s','release_record_started_at_s','release_record_returned_at_s',
                    'release_memory_published_at_s','callback_timing','shared_writer_counters',
                    'release_shared_writer_counters')
                    if key in row['exit']}
            self.tail.append(projected)
        if self.w8 and event=='m2_outer_enter':
            self.outer_ref=ref
        if self.w8 and event=='m2_callback_released':
            timing=row['exit'].get('callback_timing',{})
            if self.first_callback_entry is None:self.first_callback_entry=timing.get('callback_entry_at_s')
            phase=timing.get('interval_phases',{}).get('1','UNKNOWN')
            stats=self.phase_totals.setdefault(phase,dict(callbacks=0,timed=0,source_capture_s=0.,owner_release_s=0.,
                outer_to_release_rows=0,outer_to_release_bytes=0))
            stats['callbacks']+=1
            if self.outer_ref and 'byte_end' in ref:
                stats['outer_to_release_rows']+=ref['journal_sequence']-self.outer_ref['journal_sequence']+1
                stats['outer_to_release_bytes']+=ref['byte_end']-self.outer_ref['byte_begin']
            if all(k in timing for k in ('callback_entry_at_s','source_capture_completed_at_s','owner_released_at_s')):
                stats['timed']+=1
                stats['source_capture_s']+=timing['source_capture_completed_at_s']-timing['callback_entry_at_s']
                stats['owner_release_s']+=timing['owner_released_at_s']-timing['callback_entry_at_s']
        if self.errors:return
        try:
            require(ref['journal_sequence']>self.sequence,'Event sequence did not increase')
            self.sequence=ref['journal_sequence']
            if 'journal_identity' in row:self.identity=copy.deepcopy(row['journal_identity'])
            self._consume(row,ref)
        except Exception as error:
            self.errors.append(dict(event=event,reference=copy.deepcopy(ref),
                type=type(error).__name__,message=str(error)))

    def _stamp(self,stamp):
        require(stamp['pre_count']==self.pre and stamp['post_count']==self.post,
            'Claimed boundary differs from observed native events')
        require(stamp['pending']==self.pre-self.post and stamp['phase']==(
            'OUTSIDE_STEP' if self.pre==self.post else 'BETWEEN_PRE_AND_POST'),'Invalid boundary phase')
        if self.native is not None:require(stamp==self.native,'Native clock fields changed without an event')

    def _epoch(self,row):
        require(self.active and row.get('outer_id')==self.outer,'Missing or foreign active outer epoch')

    @staticmethod
    def _finite(value):
        require(type(value) in (int,float) and math.isfinite(value),'Nonfinite administrative observation')
        return value

    def _same_time(self,left,right):
        require(abs(self._finite(left)-self._finite(right))<=1e-6,'Administrative arithmetic differs')

    def _check_wait_identity(self,value):
        selected=validate_wait_policy(value.get('wait_policy'),value.get('normal_watchdog_s'))
        require(selected==self.expected_wait_policy,'Recorded normal wait policy differs from external selection')
        return selected

    def _record_wait_stats(self,row,ref):
        elapsed=self._finite(row['waited_seconds']);outcome=row['outcome']
        aggregate=self.wait_outcomes.setdefault(outcome,dict(count=0,sum_s=0.,max_s=0.))
        aggregate['count']+=1;aggregate['sum_s']+=elapsed;aggregate['max_s']=max(aggregate['max_s'],elapsed)
        if self.w8 and outcome=='READY':
            self.ready_seconds.append(elapsed)
            if row['target_pre']==7089:
                self.prefix_7089=dict(ref,decision_at_s=row.get('decision_at_s'),phase=self.current_interval_phase)
        if outcome!='READY' or elapsed<=1.:return
        self.ready_over_one_count+=1
        source=self.current_interval_phase
        matched=(source is not None and source['source_step']==row['target_pre']==row['clock']['post_count']
            and type(source['source_time']) in (int,float)
            and abs(source['source_time']-row['clock']['completed_time_s'])<=1e-9)
        phases=source['phases'] if matched else {str(r):'UNKNOWN' for r in self.robot_ids}
        key=';'.join(str(robot)+'='+str(phase) for robot,phase in sorted(phases.items()))
        if key not in self.ready_over_one_by_phase and len(self.ready_over_one_by_phase)>=64:
            key='OTHER_PHASE_COMBINATIONS_AFTER_64_GROUPS'
        if self.w8 and elapsed>5.:self.over_five_phases[key]=self.over_five_phases.get(key,0)+1
        self.ready_over_one_by_phase[key]=self.ready_over_one_by_phase.get(key,0)+1
        self.ready_over_one_examples.append(dict(outer_id=row['outer_id'],elapsed_s=elapsed,
            target_source_step=row['target_pre'],phases=copy.deepcopy(phases),
            phase_source_status='MATCHED_CURRENT_M2_INTERVAL_PHASE' if matched else 'UNKNOWN_NO_MATCHING_SOURCE_PHASE',
            phase_reference=copy.deepcopy(source['reference']) if matched else None,
            wait_end_reference=copy.deepcopy(ref)))

    def _review_budget(self,row):
        self._epoch(row);require(self.returned and self.budget_outer!=self.outer,'Duplicate or premature wait budget')
        require(self.closeout_contract in (None,'failed_closeout_v1'),'Required closeout contract differs')
        require(row.get('closeout_contract')=='failed_closeout_v1','Wrong active-scope contract')
        self.closeout_contract='failed_closeout_v1'
        budget=row['budget'];sample=self._finite(budget['sampled_at_s']);began=self._finite(row['wait_began_s'])
        self._check_wait_identity(row);self._check_wait_identity(budget)
        require(budget.get('schema')=='cr12_active_wait_budget_v1'
            and budget.get('closeout_contract')==self.closeout_contract,'Wrong budget schema/contract')
        require(sample>=began,'Budget sample precedes normal wait origin')
        terms=budget['terms'];require(terms and terms[0]['scope']=='NORMAL_ENGINEERING_WATCHDOG','Missing original watchdog')
        watchdog=self.expected_wait_policy['normal_watchdog_s']
        limits={'NORMAL_ENGINEERING_WATCHDOG':watchdog,'PLAY':12500.,'CAMERA_INITIALIZATION':60.,
            'ACTIVE_TASK':5000.,'COMPLETION_TAIL':10.,'ACTIVE_CAPTURE':60.,'ACTIVE_OFF':30.}
        # Explicit external profile, never infer an administrative limit from raw rows.
        external=(self.expected_administrative_budget or {}).get('administrative_budget',{})
        from _cr12_demo_spec import PROFILE, selected_contract
        if self.contract is not None or external.get('candidate')==PROFILE:
            contract=self.contract if self.contract is not None else selected_contract(PROFILE)
            limits['PLAY']=contract.LIMITS['playing_s']
            task_limits=contract.TASK_EXECUTION_SECONDS
        else:
            task_limits=None
        seen=set();cameras=set();tasks=set()
        for term in terms:
            scope=term['scope'];require(scope in limits,'Unknown active wait scope')
            key=(scope,term.get('robot_id'));require(key not in seen,'Duplicate scope identity');seen.add(key)
            duration=limits[scope]
            if scope=='COMPLETION_TAIL' and getattr(self.contract,'post_off_d12_budget',False):
                duration+=watchdog*self.tail_remaining[term['robot_id']]
            if scope=='ACTIVE_TASK' and task_limits is not None:
                robot=term['robot_id'];camera=self.camera_bindings.get(robot,{})
                binding=self.active_bindings.get(robot,{})
                ordinal=term.get('request_ordinal')
                require(type(ordinal) is int and 1<=ordinal<=len(task_limits)
                    and camera.get('request_ordinal')==ordinal-1
                    and all(camera.get(k)==binding.get(k) for k in
                        ('robot_id','task_id','claim_token','goal_id','attempt_id','capture_id','episode_generation')),
                    'Active task ordinal differs from current Camera/request binding')
                duration=task_limits[ordinal-1]
            self._same_time(term['deadline_s'],self._finite(term['started_at_s'])+duration)
            self._same_time(term['remaining_s'],max(0.,term['deadline_s']-sample))
            if scope=='NORMAL_ENGINEERING_WATCHDOG':self._same_time(term['remaining_s'],watchdog)
            if scope=='PLAY' and self.expected_administrative_budget is not None:
                self._same_time(term['deadline_s'],self.expected_administrative_budget['play_hard_deadline_s'])
            if scope in ('ACTIVE_TASK','COMPLETION_TAIL'):
                robot=term['robot_id'];binding=self.active_bindings.get(robot)
                require(binding is not None and term['binding']=={key:binding[key] for key in
                    ('robot_id','task_id','claim_token','goal_id','attempt_id','capture_id','episode_generation')},
                    'Active task/tail scope has stale or missing current binding')
                if scope=='ACTIVE_TASK':tasks.add(robot)
            if scope in ('ACTIVE_CAPTURE','ACTIVE_OFF'):
                robot=term['robot_id'];cameras.add(robot)
                require(term['binding']==self.camera_bindings.get(robot),'Active Camera scope has stale request identity')
                expected=('CAPTURE_STARTING','WAITING_DATA','DATA_RECEIVED') if scope=='ACTIVE_CAPTURE' else ('CAPTURE_CLOSING','CLOSING_AFTER_FAILURE')
                require(term['state'] in expected and term['retired'] is False,'Inactive Camera scope counted as active')
                require(self.camera_phases.get(robot) in (('CAPTURE',) if scope=='ACTIVE_CAPTURE' else ('CLOSING',)),
                    'Camera scope contradicts actual ON/OFF events')
        if getattr(self.contract,'LIMITS',{}).get('soft_resource_wall'):
            require(not tasks and ('PLAY',None) not in seen,'Resource ETA clipped current handoff')
        else:
            require(tasks==set(self.active_bindings),'Budget omitted a current active task')
        if (self.expected_administrative_budget is not None
                and self.expected_administrative_budget.get('play_hard_deadline_s') is not None):
            require(('PLAY',None) in seen,'Budget omitted the actual PLAY scope')
        timeout=min(term['remaining_s'] for term in terms)
        self._same_time(budget['timeout_s'],timeout);self._same_time(row['actual_timeout_s'],timeout)
        self._same_time(row['deadline_monotonic'],began+timeout)
        selected=[dict(scope=t['scope'],robot_id=t.get('robot_id'),deadline_s=t['deadline_s'])
            for t in terms if t['remaining_s']==timeout]
        require(budget['selected']==selected,'Selected minimum is not the actual active scope minimum')
        for term in selected:self.scope_selections[term['scope']]=self.scope_selections.get(term['scope'],0)+1
        for excluded in budget['excluded']:
            if excluded.get('scope')=='CAMERA_INITIALIZATION':
                require(excluded.get('reason')=='OPERATION_NOT_STARTED'
                    and ('CAMERA_INITIALIZATION',None) not in seen,'Contradictory initialization budget exclusion')
                continue
            robot=excluded['robot_id'];require(robot not in cameras,'Camera scope both active and excluded');cameras.add(robot)
            require(excluded['binding']==self.camera_bindings.get(robot),'Excluded Camera history changed request identity')
            if excluded['reason']=='TERMINAL_OR_RETIRED_CAMERA_STAGE':
                require(excluded['state'] in ('SUCCEEDED_OFF','FAILED_OFF','STOP_UNCONFIRMED'),
                    'Active Camera incorrectly excluded as terminal')
                require(self.camera_phases.get(robot)=='TERMINAL','Terminal exclusion lacks actual OFF completion')
                self.retired_exclusions+=int(excluded['retired'])
            else:
                require(excluded['reason']=='NO_ACTIVE_CAPTURE_OR_OFF'
                    and excluded['state'] in ('READY_OFF','MOVING_OFF','ARRIVED_HOLD_OFF')
                    and self.camera_phases.get(robot)=='INACTIVE','Unjustified inactive Camera exclusion')
        require(cameras==set(self.camera_bindings),'Budget omitted a retained peer Camera request')
        self.budget_outer=self.outer;self.last_budget=copy.deepcopy(row)

    def _review_closeout(self,row):
        require(row.get('closeout_contract')=='failed_closeout_v1' and self.failed,
            'Failure closeout lacks original failure or explicit contract')
        d=row['deadlines'];hard=d['hard_deadlines_s'];reserves=d['reserves_s'];soft=d['soft_terms_s']
        require(d['continuation_allowed'] is False,'Failure deadline restored continuation')
        require(set(hard)==set(reserves)==set(soft),'Deadline scopes differ')
        soft_plan=getattr(self.contract,'LIMITS',{}).get('soft_resource_wall',False)
        require(set(hard)=={'closing'} if soft_plan else set(hard) in ({'closing','owned','cumulative'},{'closing','owned','cumulative','PLAY'}),
            'Unknown or missing failure administrative scope')
        require(reserves==(dict(closing=5.) if soft_plan else dict(closing=5.,owned=10.,cumulative=10.,**({'PLAY':0.} if 'PLAY' in hard else {}))),
            'Original reserves omitted or changed')
        self._same_time(hard['closing'],d['closing_origin_s']+60.)
        require(d['closing_origin_s']<=d['failure_at_s'],'Closing origin moved after failure')
        if self.failure_at_s is not None:self._same_time(d['failure_at_s'],self.failure_at_s)
        if self.expected_administrative_budget is not None:
            expected=self.expected_administrative_budget;administrative=expected['administrative_budget']
            if not soft_plan:
                self._same_time(hard['owned'],administrative['owned_hard_deadline_s'])
                self._same_time(hard['cumulative'],administrative['cumulative_hard_deadline_s'])
            else:
                require(administrative['owned_hard_deadline_s'] is administrative['cumulative_hard_deadline_s'] is None,
                        'Unexpected owned resource deadline')
            require(d['clock_domain']==administrative['clock_domain'] and d['source']==administrative['source'],
                'Failure deadline is not the actual supervisor time domain/source')
            if 'PLAY' in hard:self._same_time(hard['PLAY'],expected['play_hard_deadline_s'])
            earlier=administrative.get('earlier_closing_started_s')
            if earlier is not None:require(d['closing_origin_s']<=earlier,'Earlier closing scope was renewed')
        for key in hard:self._same_time(soft[key],hard[key]-reserves[key])
        self._same_time(d['soft_deadline_s'],min(soft.values()))
        require(d['selected']==[k for k,v in soft.items() if v==min(soft.values())],'Wrong failed-closeout minimum')
        if self.closeout_deadlines is not None:
            require(d['failure_at_s']==self.closeout_deadlines['failure_at_s']
                and d['soft_deadline_s']<=self.closeout_deadlines['soft_deadline_s'],'Failure deadline renewed')
        self.closeout_deadlines=copy.deepcopy(d)

    def _business(self,row,*,continuing=False):
        require(row['collected']==self.collected and row['finalized']==self.finalized,
            'Main service counters do not match actual D12 events')
        require(row['Ak_identity']==self.Ak,'Main service admission does not match original block begin')
        if continuing:
            require(self.Ak is not None and self.collected<12 and not self.terminal,
                'Continuation lacks current legal Ak or crosses a full D12')
            require(row['waiting_main'] is False,'Required main service remains pending')

    def _released_boundary(self):
        require(self.pre==self.post and self.owner is None and self.released is not None,
            'Main service precedes original callback release')
        require(self.released['clock']==self.native and self.last_source==self.post,
            'Main service uses stale release or source')

    def _consume(self,row,ref):
        event=row['event']
        if event=='m2_interval_phase':
            self.current_interval_phase=dict(source_step=row['source_step'],source_time=row['source_time'],
                phases={str(robot):row['robots'].get(str(robot),row['robots'].get(robot,{})).get('phase','UNKNOWN')
                    for robot in self.robot_ids},
                reference=copy.deepcopy(ref))
        if event=='m2_evaluation_configuration':
            if (self.expected_wait_policy['wait_policy'] is not None
                    or any(key in row['configuration'] for key in ('wait_policy','normal_watchdog_s'))):
                require(self.observed_wait_configuration is None,'Duplicate wait policy execution configuration')
            self.observed_wait_configuration=self._check_wait_identity(row['configuration'])
        if event=='m2_binding':self.active_bindings[row['robot_id']]=copy.deepcopy(row['binding'])
        elif event=='m2_adapter_retired':
            self.active_bindings.pop(row['robot_id'],None)
            self.tail_remaining.pop(row['robot_id'],None)
        elif event in ('m2_completion_tail','m2_cancel_tail') and getattr(self.contract,'post_off_d12_budget',False):
            remaining=12-self.collected
            require(row['remaining_intervals']==remaining,'Post-OFF budget differs from the current D12')
            self.tail_remaining[row['robot_id']]=remaining
        if event=='m2_handoff_budget':self._review_budget(row);return
        if event=='m2_failed_closeout_begin':self._review_closeout(row);return
        if event=='m2_failed_closeout_end':
            require(self.closeout_deadlines is not None and row.get('continuation_allowed') is False,
                'Closeout end lacks fixed failure deadline')
            self._same_time(row['deadline_monotonic'],self.closeout_deadlines['soft_deadline_s'])
            self.closeout_end=copy.deepcopy(row);return
        if event=='m2_failed_closeout_partial':self.partial_snapshot=True;return
        if event=='m2_camera_bound':
            self.camera_bindings[row['robot_id']]=copy.deepcopy(row['binding'])
            self.camera_phases[row['robot_id']]='INACTIVE'
        elif event in ('m2_camera_on','m2_camera_data'):self.camera_phases[row['robot_id']]='CAPTURE'
        elif event in ('m2_camera_off_requested','m2_camera_cancel_before_on'):self.camera_phases[row['robot_id']]='CLOSING'
        elif event=='m2_camera_off_observation':
            self.camera_phases[row['robot_id']]=('TERMINAL' if row['request_state'] in
                ('SUCCEEDED_OFF','FAILED_OFF','STOP_UNCONFIRMED') else 'CLOSING')
        elif event=='m2_camera_retired':self.camera_phases[row['robot_id']]='TERMINAL'
        elif event in ('m2_camera_release_not_executed','m2_camera_released'):
            self.cleanup_events.append(dict(event=event,sequence=ref['journal_sequence'],
                actual_attempted=row.get('actual_attempted'),qualification=copy.deepcopy(row.get('qualification')),
                consumer_qualification=copy.deepcopy(row.get('consumer_qualification'))))
            self.cleanup_events=self.cleanup_events[-4:]
        if self.enabled and event in ('m2_handoff_enter','m2_claim_committed','m2_binding',
                'm2_camera_on','m2_camera_data','m2_camera_off_requested','m2_camera_cancel_before_on','m2_camera_off_observation',
                'm2_receipt','m2_camera_retired','m2_adapter_retired'):
            require(self.service is not None,'Authority/Camera/control handoff outside current main service')
        if event=='m2_outer_enter':
            require(not self.failed and not self.terminal and not self.sealed and self.probe_goal is None,'Outer update after stop/failure/terminal')
            require(not self.active and self.permitted,'Next update entered before current-boundary permission')
            require(row['outer_id']==self.outer+1,'Missing, duplicated or reordered outer epoch')
            if not self.enabled:require(self.pre==self.post==0,'Handoff schema begins after native work')
            self.enabled=True;self._stamp(row['pre_clock'])
            self.outer=row['outer_id'];self.before=copy.deepcopy(row['pre_clock'])
            self.active=True;self.returned=False;self.permitted=False
            self.blocked=False
            self.service=None;self.service_done=False;self.skipped=False;self.waiting=False
        elif event in ('physics_pre','physics_post'):
            if event=='physics_pre':
                require(self.pre==self.post,'Unpaired actual pre event');self.pre+=1
            else:
                require(self.pre==self.post+1,'Unpaired actual post event');self.post+=1
            self.native=copy.deepcopy(row['clock']);self._stamp(self.native)
            if self.enabled and not self.sealed:
                require(self.active or (self.blocked and event=='physics_post'),
                    'Native interval lacks an admitted original outer update')
                require(self.pre-self.before['pre_count']<=1 and self.post-self.before['post_count']<=1,
                    'Actual outer advanced multiple intervals before main service')
                require(self.service is None and not self.service_done,'Native advance crossed main service')
                if event=='physics_pre':require(self.collected<12,'Thirteenth interval before D12 finalization')
        elif event=='m2_outer_return':
            self._epoch(row);require(not self.returned,'Duplicate outer return')
            require(row['pre_clock']==self.before,'Outer return changed its starting boundary')
            self._stamp(row['post_clock']);require(row['target_clock']==row['post_clock'],'Outer target is not actual native boundary')
            self.returned=True
        elif event=='sequential_legacy_entry':
            require(self.owner is None,'Overlapping original callbacks');self._stamp(row['clock'])
            require(self.pre==self.post and row['accepted_sequence']==row['owner_token']==self.post,
                'Callback does not own the unique completed boundary')
            if self.enabled:require(self.active or self.blocked,'Callback lacks current outer')
            self.owner=dict(clock=copy.deepcopy(row['clock']),accepted_sequence=row['accepted_sequence'],owner_token=row['owner_token'])
            self.callback_outer=self.outer
        elif event=='m2_source_boundary':
            require(self.owner is not None and row['clock'][0]==self.post,'Source outside current callback')
            require(self.last_source!=self.post,'Duplicate source at current boundary');self.last_source=self.post
        elif event=='sequential_legacy_exit':
            require(self.owner is not None,'Exit without original entry');self._stamp(row['clock'])
            for key in ('clock','accepted_sequence','owner_token'):
                require(row[key]==self.owner[key],'Original callback exit identity differs')
            require(row.get('body_complete') is True and row.get('release_pending') is True,'Durable body exit missing')
            self.last_exit=dict(value=copy.deepcopy(self.owner),reference=copy.deepcopy(ref))
            self.owner=None
        elif event=='m2_callback_released':
            if self.blocked:
                require(not self.permitted and row.get('outer_id')==self.outer,'Closed release names foreign outer')
            else:self._epoch(row)
            self._stamp(row['clock'])
            require(self.last_exit is not None and self.owner is None,'Release before original durable exit')
            value=row['exit'];expected=self.last_exit['value'];exit_ref=self.last_exit['reference']
            require(value['callback_outer_id']==self.callback_outer==self.outer,'Release changed original callback outer epoch')
            for key in ('clock','accepted_sequence','owner_token'):
                require(value[key]==expected[key],'Release does not name the actual original exit')
            require(self.released is None or value['accepted_sequence']>self.released['accepted_sequence'],
                'Duplicate or stale release publication')
            prefix=value['durable_prefix']
            require(prefix.get('schema')==PREFIX_SCHEMA and prefix.get('identity')==self.identity,
                'Exit prefix has wrong schema/writer identity')
            require(prefix.get('last_sequence')==prefix.get('write_count')==exit_ref['journal_sequence']
                and prefix.get('byte_end')==exit_ref['byte_end']
                and prefix.get('prefix_sha256')==exit_ref['prefix_sha256'] and prefix.get('failure') is None,
                'Release prefix is not the authenticated bytes through original exit')
            require(row.get('owner_absent') is True and row.get('lock_locked') is False
                and row.get('legacy_busy') is False,'Release still owns callback state')
            self.released=copy.deepcopy(value)
        elif event=='m2_handoff_wait_begin':
            self._epoch(row);require(self.returned and not self.waiting,'Wait outside returned original update')
            self._stamp(row['clock']);require(row['target_pre']==self.pre,'Wait target is not actual native pre')
            self.waiting=True
        elif event=='m2_handoff_wait_end':
            self._epoch(row);require(self.waiting,'Wait completion without wait entry');self._stamp(row['clock'])
            require(row['target_pre']==self.pre and row['waited_seconds']>=0,'Wait target/time differs')
            if self.closeout_contract=='failed_closeout_v1':
                require(self.budget_outer==self.outer,'Wait lacks its fixed current budget')
                self._same_time(row['wait_began_s'],self.last_budget['wait_began_s'])
                self._same_time(row['deadline_monotonic'],self.last_budget['deadline_monotonic'])
                self._same_time(row['waited_seconds'],row['decision_at_s']-row['wait_began_s'])
                snapshot=row['predicate_snapshot']
                require(snapshot['missing']==[k for k,v in snapshot['checks'].items() if not v],
                    'Missing-predicate projection contradicts its copied checks')
                self.wait_elapsed.append(row['waited_seconds']);self.wait_elapsed=self.wait_elapsed[-48:]
            if row['outcome']=='READY':self._released_boundary()
            elif row['outcome']=='TIMEOUT':self.failed=True
            else:require(row['outcome'] in ('STOP_OR_FAILURE','TERMINAL'),'Unknown wait outcome')
            self._record_wait_stats(row,ref)
            self.waiting=False
        elif event=='m2_main_service_enter':
            self._epoch(row);require(self.returned and self.service is None and not self.service_done
                and not self.waiting,'Main service is duplicate or precedes outer/wait return')
            self._stamp(row['clock']);self._released_boundary();self._business(row)
            for key in ('clock','accepted_sequence','owner_token','callback_outer_id'):
                require(row['exit'][key]==self.released[key],'Main service names foreign released callback')
            require(row['exit']['durable_prefix']==self.released['durable_prefix'],
                'Main service changed the authenticated release prefix')
            self.service=dict(clock=copy.deepcopy(row['clock']),collected=self.collected,finalized=self.finalized)
        elif event=='bounded_business_paused' and getattr(self.contract,'park_after_delivery',None):
            self._epoch(row)
            require(self.service is not None and not self.service_done and self.Ak is None
                and not self.terminal and self.collected==12 and self.finalized==self.service['finalized']+1,
                'Representative pause requires one fully finalized nonterminal D12 and no active admission')
            self._stamp(row['clock'])
            self._released_boundary()
            self._business(row)
            require(row['clock']==self.service['clock'],'Representative pause crossed its source boundary')
            self.service=None
            self.service_done=True
            self.active=False
            self.representative_paused=True
        elif event=='m2_main_service_done':
            self._epoch(row);require(self.service is not None and not self.service_done,'Main service completion lacks entry')
            self._stamp(row['clock']);require(row['clock']==self.service['clock'],'Main service crossed native boundary')
            self._released_boundary();self._business(row,continuing=True)
            if self.service['collected']==12:
                require(self.finalized==self.service['finalized']+1,'Full D12 was not finalized exactly once')
            self.service=None;self.service_done=True
        elif event=='m2_main_service_skip':
            self._epoch(row);require(self.returned and self.service is None and not self.service_done,'Invalid main-service skip')
            self._stamp(row['clock']);require(self.pre==self.post==0
                and row['reason']=='NO_NATIVE_SOURCE_YET','Skipped service with a real native boundary')
            self.skipped=True;self.service_done=True
        elif event=='m2_next_update_permitted':
            self._epoch(row);require(self.returned and self.service_done and not self.waiting
                and not self.failed and not self.terminal and self.probe_goal is None,'Next-update permission precedes required service')
            self._stamp(row['clock'])
            if self.closeout_contract=='failed_closeout_v1':require(self.budget_outer==self.outer,
                'Current next-update permission lacks active-scope budget evidence')
            if not self.skipped:self._released_boundary();self._business(row,continuing=True)
            else:require(self.pre==self.post==0,'Zero-physics skip hid actual native work')
            delta=self.pre-self.before['pre_count']
            require(row['reason']==('ZERO_PHYSICS' if delta==0 else 'CURRENT_BOUNDARY_SERVICED'),
                'Next-update reason differs from actual native events')
            self.permitted=True;self.active=False
        elif event=='m2_next_update_blocked':
            # An idempotent failed close can be revisited by the entry finally.
            if self.blocked and self.failed:
                require(row.get('outer_id')==self.outer and row['reason']=='STOP_OR_FAILURE',
                    'Repeated failure close changed its outer identity')
            else:self._epoch(row)
            if isinstance(row['clock'],dict):self._stamp(row['clock'])
            else:
                require(self.closeout_contract=='failed_closeout_v1' and self.failed
                    and row['clock']=='UNKNOWN_RUNTIME_LOCK_OCCUPIED','Unknown closed clock without explicit partial failure')
                self.partial_snapshot=True
            if row['reason']=='TERMINAL':require(self.terminal and self.terminal_acks==1,'Terminal block lacks real terminal D12/ACK')
            elif row['reason']=='PROBE_GOAL_COMPLETE':
                require(self.probe_goal is not None and self.sealed and not self.failed,
                    'Probe goal block lacks full D12 goal and normal seal')
            else:
                require(row['reason']=='STOP_OR_FAILURE','Unknown closed continuation reason')
                self.close_pending=not (self.failed or self.sealed)
            self.permitted=False;self.active=False;self.waiting=False;self.service=None;self.blocked=True
        elif event=='m2_outer_unadmitted_native':
            require(False,'Recorded unadmitted actual native advance')
        elif event=='m2_business_origin':
            require(self.origin is None and row['physics_step']==self.post,'Business origin changed')
            self.origin=self.last_interval=row['physics_step']
        elif event=='m2_block_begin':
            if self.enabled:require(self.service is not None,'Admission outside main service')
            require(self.Ak is None and row['block_index']==self.finalized+1,'Duplicate/wrong original admission')
            require(row['source_step']==self.post,'Admission uses stale native source')
            self.Ak=row['Ak_identity'];self.block_start=row['source_step'];self.collected=0
        elif event=='m2_interval':
            require(self.Ak is not None and self.owner is not None and self.last_source==self.post,
                'Interval lacks current source/original owner/admission')
            require(self.last_interval is not None and row['physics_step']==self.last_interval+1==self.post
                and self.collected<12,'Missing, duplicated or extra D12 interval')
            self.last_interval=self.post;self.collected+=1;self.intervals+=1
        elif event=='m2_block_complete':
            if self.enabled:require(self.service is not None,'Finalize outside main service')
            require(self.collected==12 and row['block_index']==self.finalized+1 and row['Ak_identity']==self.Ak,
                'Finalize lacks exactly one admitted D12')
            require(row['end_step']==self.post and len(row['intervals'])==12
                and [v['physics_step'] for v in row['intervals']]==list(range(self.post-11,self.post+1)),
                'Finalize substituted/skipped actual intervals')
            self.finalized+=1;self.Ak=None;self.terminal=bool(row['terminal'])
        elif event=='m2_terminal_ack' or (event=='m2_horizon_terminal_ack' and getattr(self.scenario,'probe_only',False)):
            require(self.terminal and row['count']==1,'Terminal ACK lacks terminal original finalize');self.terminal_acks+=1
        elif event=='layout_b_probe_collector_commit':
            require(row['slot']==self.probe_collector_commits and self.finalized==self.probe_collector_commits+1,
                'Probe collector lacks unique preceding complete D12')
            self.probe_collector_commits+=1
        elif event=='m2_probe_goal_complete':
            require(getattr(self.scenario,'probe_completion',None) is not None
                and row['version']==self.scenario.probe_completion and self.probe_goal is None
                and not self.failed and not self.terminal and self.terminal_acks==0
                and self.Ak is None and self.collected==12 and not self.active_bindings
                and row['source_step']==self.post and row['block_index']==self.finalized
                and row['collector_committed']==self.probe_collector_commits==self.finalized,
                'Probe goal lacks original full D12, retirements and collector boundary')
            self.probe_goal=copy.deepcopy(row)
        elif event in ('failure','first_failure','probe_failure','m2_failure','sequential_deferred_failure'):
            self.failed=True
            failure=row.get('primary') or row.get('failure') or {}
            if isinstance(failure,dict) and failure.get('failure_at_s') is not None:
                observed=self._finite(failure['failure_at_s'])
                if self.failure_at_s is None:self.failure_at_s=observed
                else:self._same_time(observed,self.failure_at_s)
        elif event=='probe_sealed':
            self.sealed=True
            packet=row.get('probe') or {};scope=packet.get('failed_closeout')
            if scope is not None:
                self.snapshot_scope=copy.deepcopy(scope)
                if scope.get('partial') is not None:self.partial_snapshot=True
                snapshot=scope.get('snapshot')
                if snapshot is not None:
                    require(self.failed and snapshot.get('continuation_allowed') is False,
                        'Failure snapshot claims business continuation')
                    require(self.owner is None,'Quiescent failure snapshot precedes actual callback exit')

    def finish(self):
        if not self.errors:
            try:
                require(not self.required or self.enabled,'Required handoff event schema is entirely absent')
                if self.enabled:
                    if self.closeout_contract is not None:
                        require(self.closeout_contract=='failed_closeout_v1','Unknown required closeout contract')
                        require(self.counts.get('m2_handoff_budget',0)>0 or self.failed,
                            'Required active-scope budget evidence missing')
                    require(not self.close_pending or self.failed or self.sealed,
                        'Blocked-only prefix lacks subsequent original failure/seal evidence')
                    require(not self.active and self.owner is None and self.service is None and not self.waiting,
                        'Unclosed outer/callback/main-service/wait at end')
                    require(self.pre==self.post,'Incomplete native interval at end')
                    if self.post and not self.failed and not (self.close_pending and self.sealed):
                        require(self.counts.get('m2_callback_released',0)>0
                            and self.counts.get('m2_main_service_enter',0)>0,'Missing callback/main-service evidence class')
            except Exception as error:self.errors.append(dict(type=type(error).__name__,message=str(error)))
        self.verified=not self.errors

    def summary(self):
        w8={}
        if self.w8:
            import numpy as np
            samples=self.ready_seconds
            slow=sum(self.over_five_phases.values())
            w8=dict(ready_count=len(samples),timeout_count=self.wait_outcomes.get('TIMEOUT',{}).get('count',0),
                quantiles_s=dict(zip(('median','p95','p99','max'),map(float,np.percentile(samples,[50,95,99,100])))) if samples else {},
                over_five_count=slow,over_five_fraction=slow/len(samples) if samples else None,
                over_five_by_phase=self.over_five_phases,first_callback_entry_s=self.first_callback_entry,phase_timings=self.phase_totals,prefix_7089_ready=self.prefix_7089)
        return dict(name='m2_current_boundary_handoff',schema='cr12_m2_current_boundary_handoff_review_v1',
            required=self.required,observed=self.enabled,verified=self.verified,errors=self.errors,
            complete=bool(self.enabled and self.verified and not self.failed and
                ((self.terminal and self.terminal_acks==1) or (self.probe_goal is not None and self.sealed and self.blocked)
                 or (self.representative_paused and self.sealed and not self.permitted))),
            probe_goal_complete=self.probe_goal is not None,
            outers=self.outer,physics_pre=self.pre,physics_post=self.post,intervals=self.intervals,
            finalized=self.finalized,event_counts=self.counts,boundary_tail=list(self.tail),
            **({'w8_observations':w8} if self.w8 else {}),
            closeout_contract=self.closeout_contract,active_scope_budgets=self.counts.get('m2_handoff_budget',0),
            selected_scope_counts=self.scope_selections,retired_camera_exclusions=self.retired_exclusions,
            last_budget=self.last_budget,wait_elapsed_tail_s=self.wait_elapsed,
            wait_statistics=dict(scope='SINGLE_PASS_VALIDATED_WAIT_END_EVENTS',outcomes=copy.deepcopy(self.wait_outcomes),
                ready_elapsed_over_one_s_count=self.ready_over_one_count,
                ready_elapsed_over_one_s_by_phase=copy.deepcopy(self.ready_over_one_by_phase),
                ready_elapsed_over_one_s_examples=list(self.ready_over_one_examples),example_capacity=48,
                phase_group_capacity=64,phase_group_overflow_label='OTHER_PHASE_COMBINATIONS_AFTER_64_GROUPS',
                source_phase_retained_boundaries=int(self.current_interval_phase is not None),
                no_new_timing_acceptance_threshold=True),
            failure_closeout_deadlines=self.closeout_deadlines,failure_closeout_end=self.closeout_end,
            failure_snapshot_scope=self.snapshot_scope,partial_snapshot=self.partial_snapshot,
            administrative_budget_cross_bound=self.expected_administrative_budget is not None,
            expected_wait_policy=copy.deepcopy(self.expected_wait_policy),
            wait_policy_cross_bound=self.wait_policy_cross_bound,
            observed_wait_configuration=copy.deepcopy(self.observed_wait_configuration),
            cleanup_tail=self.cleanup_events,
            boundary_tail_capacity=48,retained_source_payloads=0,retained_native_boundaries=1,
            retained_callback_exits=int(self.last_exit is not None),runtime_readiness_predicate_used=False)

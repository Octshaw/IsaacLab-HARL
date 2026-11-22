"""Current native boundary handoff at the sole original outer update call site.

The condition is only a wake mechanism. No native work, camera work, journal
lock or owner lock is held while waiting. The selected finite owner watchdog
is an administrative bound, not a claim about Kit's internal scheduler.
"""
from __future__ import annotations
import copy
import threading
import time
from _cr12_carrier_reference_runtime import ReferenceFailure


class CurrentBoundaryHandoff:
    def __init__(self,runtime):
        self.runtime=runtime
        self.condition=threading.Condition()
        self.outer=0;self.before=None;self.returned=None;self.release=None
        self.permit=True;self.active=False;self.service_done=False
        self.serviced_clock=None
        self.deadline=None;self.main_started=False;self.closeout_owner_released=None
        self._wait_began_s=None;self._wait_timeout_s=None
        self.wait_count=0;self.wait_seconds=0.
        self.failure_closeout_started=False;self.failure_closeout_result=None
        self.last_wait_diagnostic=None

    def _now(self):
        return self.runtime._now() if getattr(self.runtime,'failed_closeout_enabled',False) else time.monotonic()

    def predicate_snapshot(self,target):
        """Copied diagnostic only; the original ready() remains authoritative."""
        r=self.runtime;released=self.release;owner=r._seq_owner
        current=r.failed_closeout_clock_copy()
        checks=dict(pending_zero=target.get('pending')==0,outside_step=target.get('phase')=='OUTSIDE_STEP',
            current_clock=current==target,owner_absent=owner is None,owner_lock_free=not r._seq_lock.locked(),
            legacy_not_busy=not r._legacy_busy,release_present=released is not None,
            release_clock=released is not None and released.get('clock')==target,
            callback_outer=released is not None and (not self.active or target['pre_count']==self.before['pre_count']
                or released.get('callback_outer_id')==self.outer),
            accepted_exit_sequence=released is not None and released.get('accepted_sequence')==r._seq_last_exit==r._seq_exits==r._seq_entries,
            current_source=r._current is not None and r._current['clock']==target)
        return dict(observed_at_s=self._now(),checks=checks,missing=[key for key,value in checks.items() if not value],
            expected=copy.deepcopy(target),current=current,outer_id=self.outer,
            owner=None if owner is None else {key:owner.get(key) for key in ('owner_token','accepted_sequence','python_thread_id')},
            release=copy.deepcopy(released),entries=r._seq_entries,exits=r._seq_exits,last_exit=r._seq_last_exit)

    def wake(self):
        with self.condition:self.condition.notify_all()

    def stopped(self,stop=None):
        r=self.runtime
        return bool(r.first_failure is not None or r._seq_stop.is_set() or r._target_closed
                    or r._complete or (stop is not None and stop.is_set()))

    def record(self,event,**fields):
        self.runtime.event(event,outer_id=self.outer,**fields)

    def begin(self,outer,stop=None):
        r=self.runtime
        if threading.get_ident()!=r._main_thread:raise RuntimeError('Outer update requires original main thread')
        if self.stopped(stop):return False
        if not self.permit or outer<=self.outer:
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Next update lacks prior current-boundary main service')
        if self.serviced_clock is not None and r.clock()!=self.serviced_clock:
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Native work appeared outside the permitted original update')
        self.outer=outer;self.before=r.clock();self.returned=None
        self.active=True;self.permit=False;self.service_done=False
        self.deadline=None;self.main_started=False
        self._wait_began_s=None;self._wait_timeout_s=None
        self.record('m2_outer_enter',pre_clock=self.before)
        return True

    def native_event(self,kind):
        # Called AFTER the original native counter and durable physics event.
        # Even extra/unadmitted native work remains visible and is never reset.
        if self.stopped():return
        if not self.active:
            if self.outer:
                self.record('m2_outer_unadmitted_native',kind=kind,pre_clock=self.serviced_clock,actual_clock=self.runtime.clock())
                raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Native interval outside the active original update')
            return
        stamp=self.runtime.clock()
        if self.main_started:
            self.record('m2_outer_unadmitted_native',kind=kind,pre_clock=self.before,actual_clock=stamp)
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Native interval advanced during current main service')
        if stamp['pre_count']-self.before['pre_count']>1 or stamp['post_count']-self.before['post_count']>1:
            self.record('m2_outer_unadmitted_native',kind=kind,pre_clock=self.before,actual_clock=stamp)
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Multiple native intervals before current-boundary main service')
        self.wake()

    def publish_release(self,exit_record,callback_outer):
        r=self.runtime
        if exit_record is None:return self.wake()
        if r._seq_owner is not None or r._seq_lock.locked() or r._legacy_busy:return self.wake()
        value=copy.deepcopy(exit_record)
        value['callback_outer_id']=callback_outer
        revised=getattr(r,'failed_closeout_enabled',False)
        if revised:
            value['callback_timing']=copy.deepcopy(r._last_callback_timing)
            value['release_record_started_at_s']=self._now()
            release_start={key:r._raw_prefix.get(key) for key in ('write_count','byte_end')}
        # Publication is after super.run_legacy returned, including durable
        # exit, owner release, deferred failures and stop delivery.
        if self.outer:
            self.record('m2_callback_released',exit=value,clock=r.clock(),owner_absent=True,
                        lock_locked=False,legacy_busy=False)
        if revised:
            # These are later observations: retained in the published copy and
            # subsequent main/closeout evidence, never backfilled into its row.
            value['release_record_returned_at_s']=self._now()
            value['release_shared_writer_counters']=r._shared_writer_counters(release_start,r._raw_prefix)
        with self.condition:
            self.release=value
            if revised:value['release_memory_published_at_s']=self._now()
            self.condition.notify_all()

    def ready(self,target):
        r=self.runtime;released=self.release
        return bool(target['pending']==0 and target['phase']=='OUTSIDE_STEP'
            and r.clock()==target and r._seq_owner is None and not r._seq_lock.locked()
            and not r._legacy_busy and released is not None and released['clock']==target
            and (not self.active or target['pre_count']==self.before['pre_count']
                 or released['callback_outer_id']==self.outer)
            and released['accepted_sequence']==r._seq_last_exit==r._seq_exits==r._seq_entries
            and r._current is not None and r._current['clock']==target)

    def finish(self,outer,stop=None):
        r=self.runtime
        if outer!=self.outer:raise RuntimeError('Foreign outer handoff epoch')
        if self.service_done:return self.permit
        if not self.active:raise RuntimeError('Inactive outer handoff epoch')
        revised=getattr(r,'failed_closeout_enabled',False)
        fixed=revised and r.wait_policy is not None
        if fixed and self.deadline is not None:
            began=self._wait_began_s;timeout=self._wait_timeout_s;deadline=self.deadline
        else:
            self.returned=r.clock()
            self.record('m2_outer_return',pre_clock=self.before,post_clock=self.returned,
                        target_clock=self.returned)
            began=self._now();timeout=r._owner_wait_timeout();deadline=began+timeout;self.deadline=deadline
            if fixed:self._wait_began_s=began;self._wait_timeout_s=timeout
            if revised:
                self.last_wait_diagnostic=dict(closeout_contract=r.closeout_contract,wait_began_s=began,
                    deadline_monotonic=deadline,actual_timeout_s=timeout,budget=copy.deepcopy(r.last_normal_wait_budget))
                if r.wait_policy is not None:self.last_wait_diagnostic.update(
                    wait_policy=r.wait_policy,normal_watchdog_s=r.normal_watchdog_s)
                self.record('m2_handoff_budget',**self.last_wait_diagnostic)
        if self.stopped(stop):return self.end_stopped(stop)
        delta=self.returned['pre_count']-self.before['pre_count']
        if delta not in (0,1) or self.returned['post_count']-self.before['post_count'] not in (0,1):
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Outer native interval coverage differs')
        # A started-but-unfinished native interval has a real pre target. Wait
        # for its post and callback; never invent last_sample+1 as a target.
        target_pre=self.returned['pre_count']
        waiting=False
        while True:
            if self.stopped(stop):return self.end_stopped(stop)
            target=r.clock()
            if target_pre==0 and target['pre_count']==1 and self.before['pre_count']==0:
                # Native initiation can appear after the update returned with
                # c0. Bind to that observed pre event, never to last_sample+1.
                target_pre=target['pre_count']
            if target['pre_count']!=target_pre or target['post_count']>target_pre:
                raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Native boundary changed during handoff wait')
            empty=target_pre==0 and target['post_count']==0
            if empty:break
            if self.ready(target):break
            if r._seq_owner is not None and r._seq_owner['python_thread_id']==threading.get_ident():
                raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Main thread cannot wait for its own callback exit')
            if not waiting:
                waiting=True;self.wait_count+=1
                self.record('m2_handoff_wait_begin',target_pre=target_pre,clock=target,
                    owner_active=r._seq_owner is not None,deadline_monotonic=deadline,
                    **(dict(wait_began_s=began,predicate_snapshot=self.predicate_snapshot(target)) if revised else {}))
            remaining=deadline-self._now()
            if remaining<=0:
                decision=self._now()
                if revised:
                    error=ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED',
                        'Current native callback/source/durable release did not arrive within original owner wait')
                    error._cr12_handoff_timeout_observation=dict(
                        schema='cr12_handoff_timeout_observation_v1',origin='CurrentBoundaryHandoff.finish.TIMEOUT',
                        decision_at_s=decision,target_clock=copy.deepcopy(target),outer_id=self.outer,
                        wait_began_s=began,deadline_monotonic=deadline,actual_timeout_s=timeout)
                    # Latch this original error and its observed source time
                    # before clock reads, diagnostic arguments or sync IO.
                    r.fail(error,where='m2_current_boundary_handoff')
                    self.record('m2_handoff_wait_end',outcome='TIMEOUT',target_pre=target_pre,clock=r.clock(),
                        waited_seconds=decision-began,wait_began_s=began,decision_at_s=decision,
                        deadline_monotonic=deadline,actual_timeout_s=timeout,
                        predicate_snapshot=copy.deepcopy(getattr(error,'_cr12_handoff_timeout_predicate_snapshot',None)))
                    return self.close('STOP_OR_FAILURE')
                self.record('m2_handoff_wait_end',outcome='TIMEOUT',target_pre=target_pre,clock=r.clock(),
                    waited_seconds=decision-began,**(dict(wait_began_s=began,decision_at_s=decision,
                        deadline_monotonic=deadline,actual_timeout_s=timeout,
                        predicate_snapshot=self.predicate_snapshot(target)) if revised else {}))
                raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Current native callback/source/durable release did not arrive within original owner wait')
            # Recheck after ANY notification. Short condition intervals also
            # observe external stop, whose OS signal does not notify Python CV.
            with self.condition:self.condition.wait(min(remaining,.05))
        if waiting:
            decision=self._now();elapsed=decision-began;self.wait_seconds+=elapsed
            self.record('m2_handoff_wait_end',outcome='READY',target_pre=target_pre,clock=r.clock(),waited_seconds=elapsed,
                **(dict(wait_began_s=began,decision_at_s=decision,deadline_monotonic=deadline,
                    actual_timeout_s=timeout,predicate_snapshot=self.predicate_snapshot(target)) if revised else {}))
        if r.clock()!=target:
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Native boundary changed before main-service admission')
        self.main_started=True
        if empty:
            self.record('m2_main_service_skip',reason='NO_NATIVE_SOURCE_YET',clock=target)
        else:
            self.record('m2_main_service_enter',clock=target,exit=copy.deepcopy(self.release),**self.business())
            r.after_outer_update(outer)
            if self.stopped(stop):return self.end_stopped(stop)
            if r.clock()!=target or not self.ready(target):
                raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Main service left its released native boundary')
            if getattr(r, 'bounded_parked', False):
                if r.bridge._admission is not None:
                    raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED', 'Bounded pause still owns an active D12')
                self.service_done = True
                self.serviced_clock = copy.deepcopy(target)
                self.active = False
                self.record('bounded_business_paused', clock=target, **self.business())
                return True
            if r._waiting_main or (r.bridge is not None and (r.bridge.block_ready or r.bridge._admission is None)):
                raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Current D12/next Ak main service remains unfinished')
            self.record('m2_main_service_done',clock=target,**self.business())
        if self.stopped(stop):return self.end_stopped(stop)
        if r.clock()!=target:
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Native boundary changed before next-update permission')
        delta=target['pre_count']-self.before['pre_count']
        self.service_done=True;self.permit=True;self.serviced_clock=copy.deepcopy(target)
        self.record('m2_next_update_permitted',clock=target,reason='ZERO_PHYSICS' if delta==0 else 'CURRENT_BOUNDARY_SERVICED',**self.business())
        self.active=False
        return True

    def end_stopped(self,stop=None):
        r=self.runtime
        if stop is not None and stop.is_set() and not r._target_closed:
            r.abort('External stop during current-boundary handoff',category='M2_HANDOFF_STOP_REQUESTED',where='m2_external_stop')
        goal=getattr(r.bridge,'probe_goal_completion',None) if r.bridge is not None else None
        return self.close('PROBE_GOAL_COMPLETE' if r._complete and goal is not None
            else 'TERMINAL' if r._complete else 'STOP_OR_FAILURE')

    def business(self):
        r=self.runtime;b=r.bridge
        return dict(waiting_main=r._waiting_main,collected=0 if b is None else len(b._intervals),
                    finalized=0 if b is None else b.counts['blocks_completed'],
                    Ak_identity=None if b is None or b._admission is None else id(b._admission))

    def close(self,reason):
        r=self.runtime
        if getattr(r,'failed_closeout_enabled',False) and r.first_failure is not None:
            return r.close_failed_handoff(self,reason)
        # A failure notification closes continuation immediately; it is not an
        # owner-release fact. Reuse the SAME deadline for finite closeout wait.
        if self.deadline is None:self.deadline=time.monotonic()+r._owner_wait_timeout()
        began=time.monotonic();waiting=False
        while r._seq_owner is not None or r._seq_lock.locked() or r._legacy_busy:
            if not waiting:
                waiting=True
                self.record('m2_closeout_owner_wait_begin',clock=r.clock(),deadline_monotonic=self.deadline)
            remaining=self.deadline-time.monotonic()
            if remaining<=0:break
            with self.condition:self.condition.wait(min(remaining,.05))
        self.closeout_owner_released=bool(r._seq_owner is None and not r._seq_lock.locked() and not r._legacy_busy)
        if waiting:self.record('m2_closeout_owner_wait_end',clock=r.clock(),
            outcome='RELEASED' if self.closeout_owner_released else 'DEADLINE',waited_seconds=time.monotonic()-began)
        self.permit=False;self.service_done=True
        self.record('m2_next_update_blocked',reason=reason,clock=self.runtime.clock(),**self.business())
        self.active=False;self.wake()
        return False


def advance_original_outer_update(app,runtime,outer,*,stop=None):
    """The actual production call site, also exercised by controlled CPU App IO."""
    gate=runtime.current_boundary_handoff
    try:
        if not gate.begin(outer,stop):
            if stop is not None and stop.is_set() and not runtime._target_closed:
                runtime.abort('External stop before original update',category='M2_HANDOFF_STOP_REQUESTED',where='m2_external_stop')
            return False
        app.update()
        return gate.finish(outer,stop)
    except BaseException as error:
        try:
            runtime.fail(error,where='m2_current_boundary_handoff')
            gate.close('STOP_OR_FAILURE')
        except BaseException as secondary:
            # A poisoned journal cannot certify a new row. Preserve the error
            # in the original compact closeout and still prohibit advancement.
            runtime.secondary_errors.append(dict(where='m2_handoff_failure_closeout',
                type=type(secondary).__name__,message=str(secondary)))
        finally:
            gate.permit=False;gate.active=False;gate.service_done=True;gate.wake()
        return False

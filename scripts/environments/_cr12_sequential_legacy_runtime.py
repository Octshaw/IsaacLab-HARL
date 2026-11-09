"""Explicit sequential legacy ownership over the unchanged Poisson protocol.

Only the new profile uses this adapter. A contending callback never waits for
the owner or journal and never reads a native view. Its immutable rejection is
queued; the current owner closes out that failure in sequence. This is bounded
observation evidence, not a general native thread-safety guarantee.
"""
from __future__ import annotations

import copy
import queue
import threading
import time

from _cr12_carrier_reference_runtime import ReferenceFailure, ReferenceRuntime, NATIVE_DT, TIME_TOLERANCE_S, plain
from _cr12_fabric_off_target_runtime import FabricOffTargetRuntime
from _cr12_sequential_legacy_contract import CANDIDATE, GUARD_SCHEMA, observation_contract


class SequentialLegacyRuntime(FabricOffTargetRuntime):
    def __init__(self, **kwargs):
        self._seq_lock = threading.Lock()
        self._seq_stop_delivery_lock = threading.Lock()
        self._seq_owner = None
        self._seq_control_owner = None
        self._seq_events = queue.SimpleQueue()
        self._seq_cleanup_rejections = []
        self._seq_stop = threading.Event()
        self._seq_entries = self._seq_exits = self._seq_migrations = 0
        self._seq_last_exit = 0
        self._seq_previous_thread = None
        self._seq_previous_native_thread = None
        self._seq_last_view = None
        self._seq_rejections = []
        self._seq_flushing = False
        self._seq_exit_errors = []
        self._seq_stop_reasons = []
        self._seq_stop_queued_ns = self._seq_stop_issued_ns = None
        self._seq_stop_sent = self._seq_stop_returned = False
        self._seq_actual_request_stop = kwargs['request_stop']
        super().__init__(**dict(kwargs, request_stop=self._queue_stop))

    def _queue_stop(self, reason):
        if reason not in self._seq_stop_reasons:
            self._seq_stop_reasons.append(reason)
        if self._seq_stop_queued_ns is None:
            self._seq_stop_queued_ns = time.perf_counter_ns()
        # The original seal prefix is retained. Issue the actual stop only once
        # its owner's exit is durable and ownership has been released.

    def _flush_stop(self):
        if not self._seq_stop_delivery_lock.acquire(blocking=False):
            return
        try:
            if not self._seq_lock.acquire(blocking=False):
                return
            try:
                if self._seq_stop_sent or not self._seq_stop_reasons or self._seq_owner is not None:
                    return
                self._seq_stop_sent = True
                self._seq_stop_issued_ns = time.perf_counter_ns()
                last_exit = self._seq_last_exit
            finally:
                self._seq_lock.release()
            try:
                self._seq_actual_request_stop(self._seq_stop_reasons[0])
                self._seq_stop_returned = True
                self.emit(dict(event='sequential_stop_requested', reasons=list(self._seq_stop_reasons),
                    queued_monotonic_ns=self._seq_stop_queued_ns, issued_monotonic_ns=self._seq_stop_issued_ns,
                    returned_monotonic_ns=time.perf_counter_ns(), monotonic_clock='perf_counter_ns', actual_request_returned=True,
                    active_owner=None, lock_locked=False, last_exit_sequence=last_exit,
                    ownership_snapshot='delivery_claim_released_before_call', issued_after_owner_release=True))
            except BaseException as exc:
                self._seq_exit_errors.append(dict(where='sequential_stop_request', type=type(exc).__name__, message=str(exc)))
                self.fail(exc, where='sequential_stop_request')
        finally:
            self._seq_stop_delivery_lock.release()

    def _is_owner(self):
        tid = threading.get_ident()
        return ((self._seq_owner is not None and self._seq_owner['python_thread_id'] == tid)
                or self._seq_control_owner == tid)

    def _view_ids(self):
        # Pure Python identities: safe even on a contending/late path. No
        # is_valid/count/prim_paths/backend property is evaluated here.
        return dict(simulation_view_id=None if self.sim_view is None else hex(id(self.sim_view)),
                    rigid_view_id=None if self.native is None else hex(id(self.native)))

    def _stamp(self, *, nonblocking=False):
        stamp = None
        acquired = self._lock.acquire(blocking=not nonblocking)
        if acquired:
            try:
                stamp = self.clock()
            finally:
                self._lock.release()
        return dict(python_thread_id=threading.get_ident(), native_thread_id=threading.get_native_id(),
                    monotonic_ns=time.perf_counter_ns(), monotonic_clock='perf_counter_ns', clock=stamp,
                    clock_snapshot_available=stamp is not None,
                    identity=copy.deepcopy(self.identity), view_identity=self._view_ids())

    def emit(self, row):
        owner = self._seq_owner
        packet = dict(row, case_id=self.execution_case, run_role=self.run_role,
                      profile=CANDIDATE, source_case_id='R1', original_r1_qualification=False,
                      original_d1_qualification=False, guard_schema=GUARD_SCHEMA)
        if owner is not None and owner['python_thread_id'] == threading.get_ident():
            packet.update(legacy_owner_token=owner['owner_token'],
                          legacy_accepted_sequence=owner['accepted_sequence'])
        self._journal(plain(packet))
        if row.get('event') in ('target_before', 'target_return'):
            self._guard()

    def _defer(self, kind, packet, exception=None, where=None):
        # No journal, native property, blocking ownership lock, or summary here.
        if exception is not None:
            self._seq_stop.set()
            self._target_closed = True
        self._seq_events.put((kind, plain(packet), exception, where))

    def _flush_deferred(self):
        if self._seq_flushing:
            return
        self._seq_flushing = True
        try:
            while True:
                try:
                    kind, packet, exception, where = self._seq_events.get_nowait()
                except queue.Empty:
                    break
                try:
                    self.emit(dict(packet, event=kind, deferred=True,
                                   flushed_monotonic_ns=time.perf_counter_ns()))
                except BaseException as error:
                    if exception is None:
                        exception, where = error, 'sequential_deferred_recording'
                if kind == 'sequential_legacy_rejected':
                    self._seq_rejections.append(copy.deepcopy(packet))
                    self.legacy_callbacks += 1
                elif kind == 'sequential_legacy_late':
                    self.legacy_callbacks += 1
                    self.drain_legacy_callbacks += 1
                elif kind == 'source_STOPPED_cleanup_not_executed':
                    self._seq_cleanup_rejections.append(copy.deepcopy(packet))
                if exception is not None:
                    ReferenceRuntime.fail(self, exception, where=where or 'sequential_deferred_failure')
        finally:
            self._seq_flushing = False

    def _open(self):
        if self._is_owner():
            self._flush_deferred()
        if self._seq_stop.is_set():
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Sequential ownership failure has closed the target gate')
        return ReferenceRuntime._open(self)

    def _guard(self):
        owner = self._seq_owner
        if (owner is None or owner['python_thread_id'] != threading.get_ident()
                or not self._seq_lock.locked() or not self._legacy_busy):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Native operation lacks the current sequential legacy owner')
        super()._guard()
        if self.clock() != owner['clock'] or not self._identity_matches(plain(self._identity_check())):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Native operation left its legacy entry physics identity')
        # Existing native-parameter packets retain exactly the original Stage
        # identity. Actual timeline state belongs to the new entry/exit witness.
        return copy.deepcopy(self.identity)

    def fail(self, exc, *, where):
        if self._is_owner():
            # A foreign rejection may precede a direct exception from the
            # currently executing native call. Preserve that earlier failure.
            self._flush_deferred()
            return ReferenceRuntime.fail(self, exc, where=where)
        self._defer('sequential_deferred_failure', dict(self._stamp(nonblocking=True),
                    failure=dict(category=getattr(exc, 'category', 'OBSERVATION_CONTRACT_NOT_ESTABLISHED'),
                                 where=where, type=type(exc).__name__, message=str(exc))), exc, where)
        self._drain_idle()

    def seal(self):
        if self._is_owner():
            return FabricOffTargetRuntime.seal(self)
        if self._seq_lock.locked():
            self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                      'External seal overlaps an active legacy owner'), where='sequential_seal')
            return
        if not self._seq_lock.acquire(blocking=False):
            self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                      'External seal could not acquire idle ownership'), where='sequential_seal')
            return
        self._seq_control_owner = threading.get_ident()
        try:
            return FabricOffTargetRuntime.seal(self)
        finally:
            self._seq_control_owner = None
            self._seq_lock.release()
            self._flush_stop()

    def _validate_entry(self, owner):
        observed = plain(self._identity_check())
        owner['observed_identity'] = observed
        if not self._identity_matches(observed):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'PHASE_OR_GENERATION_VIOLATION: Stage or PLAY identity changed')
        stamp = owner['clock']
        if stamp['pending'] not in (0, 1) or stamp['play_generation'] != 1:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'PHASE_OR_GENERATION_VIOLATION: unpaired entry clock')
        if self._current is not None:
            previous = self._current['clock']
            if (stamp['phase'] != previous['phase']
                    or any(stamp[k] != previous[k] + 1 for k in ('pre_count', 'post_count'))
                    or abs(stamp['completed_time_s'] - previous['completed_time_s'] - NATIVE_DT) > TIME_TOLERANCE_S
                    or owner['view_identity'] != self._seq_last_view):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                       'PHASE_OR_GENERATION_VIOLATION: entry is not the next same-phase view interval')
        self._check_dt(owner['callback_dt_s'])
        self._guard()

    def _identity_matches(self, observed):
        return (all(key in self.identity and observed.get(key) == self.identity[key]
                    for key in ('stage', 'stage_id', 'scene', 'generation'))
                and self.identity.get('generation') == 1 and observed.get('playing') is True)

    def run_legacy(self, demo, dt, original_dispatch):
        if not self._seq_lock.acquire(blocking=False):
            closed = self._target_closed or self._seq_stop.is_set()
            packet = self._stamp(nonblocking=True)
            active = self._seq_owner
            packet.update(active_owner_token=None if active is None else active['owner_token'],
                          busy_observed=self._legacy_busy, target_closed_observed=closed,
                          nonblocking_acquire=False)
            if closed:
                self._defer('sequential_legacy_late', packet)
            else:
                packet['classification'] = 'TRUE_REENTRANCY' if active is not None else 'STALE_OR_INCOMPLETE_GUARD'
                self._defer('sequential_legacy_rejected', packet,
                            ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', packet['classification']),
                            'sequential_legacy_entry')
            return

        owner = None
        dispatch_status = 'NOT_STARTED'
        dispatch_error = None
        previous_control_owner = self._seq_control_owner
        self._seq_control_owner = threading.get_ident()
        try:
            self.legacy_callbacks += 1
            # The closing latch may change between callback arrival and this
            # successful acquire. Never admit a seventh owner after sealing.
            if self._target_closed or self._seq_stop.is_set():
                self.drain_legacy_callbacks += 1
                self.emit(dict(event='late_legacy_no_target', **self._stamp(),
                               thread_id=threading.get_ident()))
                return
            if (self._seq_owner is not None or self._legacy_busy or previous_control_owner is not None
                    or self._seq_entries != self._seq_exits or self._seq_last_exit != self._seq_exits):
                self._seq_control_owner = threading.get_ident()
                packet = dict(self._stamp(), classification='STALE_OR_INCOMPLETE_GUARD',
                              busy_observed=self._legacy_busy, accepted_entries=self._seq_entries,
                              completed_exits=self._seq_exits, previous_exit_sequence=self._seq_last_exit,
                              nonblocking_acquire=True)
                self._seq_rejections.append(copy.deepcopy(packet))
                self.emit(dict(event='sequential_legacy_rejected', **packet))
                self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                          'STALE_OR_INCOMPLETE_GUARD'), where='sequential_legacy_entry')
                return
            self._seq_entries += 1
            owner = dict(self._stamp(), owner_token=self._seq_entries,
                         accepted_sequence=self._seq_entries, callback_dt_s=dt,
                         previous_exit_sequence=self._seq_last_exit, nonblocking_acquire=True,
                         previous_owner_released=True)
            previous_tid = self._seq_previous_thread
            same_thread = (previous_tid == owner['python_thread_id']
                           and self._seq_previous_native_thread == owner['native_thread_id'])
            owner['classification'] = ('FIRST_CALLBACK' if previous_tid is None else
                'SAME_THREAD_SERIAL' if same_thread else 'THREAD_MIGRATED_SERIAL')
            self._seq_migrations += int(owner['classification'] == 'THREAD_MIGRATED_SERIAL')
            self._seq_owner = owner
            self._seq_control_owner = None
            self._legacy_busy = True
            self._legacy_thread = owner['python_thread_id']
            if getattr(self,'failed_closeout_enabled',False):
                self._last_callback_timing=dict(accepted_sequence=owner['accepted_sequence'],
                    callback_entry_at_s=self._now(),clock_domain='python.time.monotonic.system_wide')
            owner['observed_identity'] = plain(self._identity_check())
            owner['identity'] = copy.deepcopy(owner['observed_identity'])
            self.emit(dict(event='sequential_legacy_entry', **owner))
            self._validate_entry(owner)
            if not self._armed or self._stopped:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                       'PHASE_OR_GENERATION_VIOLATION: legacy outside active PLAY')
            self.emit(dict(event='legacy_enter', clock=self.clock(), thread_id=owner['python_thread_id'],
                           invocation=self.legacy_callbacks))
            dispatch_status = 'DISPATCHING'
            original_dispatch()
            if getattr(self,'failed_closeout_enabled',False):
                self._last_callback_timing['dispatch_body_returned_at_s']=self._now()
            self._flush_deferred()
            dispatch_status = 'RETURNED' if self.first_failure is None else 'FAILURE_LATCHED'
        except BaseException as exc:
            dispatch_status, dispatch_error = 'RAISED', dict(type=type(exc).__name__, message=str(exc))
            if owner is None:
                self._seq_control_owner = threading.get_ident()
            self.fail(exc, where='sequential_legacy_callback')
        finally:
            try:
                self._flush_deferred()
                if owner is not None:
                    current = self._stamp()
                    valid_owner = self._seq_owner is owner and self._legacy_busy
                    observed_identity = plain(self._identity_check())
                    current['identity'] = copy.deepcopy(observed_identity)
                    view = current['view_identity']
                    first_view = (owner['accepted_sequence'] == 1
                        and all(value is None for value in owner['view_identity'].values())
                        and all(isinstance(value, str) for value in view.values())
                        and self.simulation_view_creations == 1 and self.source_calls['tensor_start'] == 1
                        and self.initialization_view_identity is not None
                        and view == {key: self.initialization_view_identity[key] for key in view})
                    view_consistent = first_view or (owner['accepted_sequence'] > 1
                        and view == owner['view_identity'] == self._seq_last_view)
                    thread_consistent = all(current[key] == owner[key]
                        for key in ('python_thread_id', 'native_thread_id'))
                    consistent = (current['clock'] == owner['clock']
                                  and self._identity_matches(observed_identity)
                                  and view_consistent and thread_consistent)
                    if not valid_owner or not consistent:
                        self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                            'STALE_OR_INCOMPLETE_GUARD' if not valid_owner else 'PHASE_OR_GENERATION_VIOLATION: callback exit'),
                            where='sequential_legacy_exit')
                    timing={}
                    if getattr(self,'failed_closeout_enabled',False):
                        self._last_callback_timing['durable_exit_write_started_at_s']=self._now()
                        timing['callback_timing']=copy.deepcopy(self._last_callback_timing)
                    self.emit(dict(event='sequential_legacy_exit', **current,**timing,
                        owner_token=owner['owner_token'], accepted_sequence=owner['accepted_sequence'],
                        entry_monotonic_ns=owner['monotonic_ns'], dispatch_status=dispatch_status,
                        dispatch_error=dispatch_error, body_complete=True, owner_valid=valid_owner,
                        physics_identity_unchanged=consistent, release_pending=True,
                        observed_identity=observed_identity, thread_identity_unchanged=thread_consistent,
                        view_identity_unchanged=view_consistent, first_view_initialized=first_view))
                    self._seq_exits += 1
                    self._seq_last_exit = owner['accepted_sequence']
                    self._seq_previous_thread = owner['python_thread_id']
                    self._seq_previous_native_thread = owner['native_thread_id']
                    self._seq_last_view = current['view_identity']
                    self._flush_deferred()
            except BaseException as exc:
                self._seq_exit_errors.append(dict(type=type(exc).__name__, message=str(exc)))
                self._seq_control_owner = threading.get_ident()
                ReferenceRuntime.fail(self, exc, where='sequential_exit_recording')
            finally:
                # Only this acquire owns this release; a rejected nested/foreign
                # callback never clears the accepted owner's busy/token.
                if owner is not None and self._seq_owner is owner:
                    self._legacy_busy = False
                    self._seq_owner = None
                self._seq_control_owner = None
                self._seq_lock.release()
                if owner is not None and getattr(self,'failed_closeout_enabled',False):
                    self._last_callback_timing['owner_released_at_s']=self._now()
            self._drain_idle()
            self._flush_stop()

    def observe_stopped(self, original_cleanup=None):
        requested = self._stamp(nonblocking=True)
        # Original Poisson STOPPED cleanup writes USD. Never transfer that
        # callable to a legacy physics callback or any other caller thread.
        if not self._seq_lock.acquire(blocking=False):
            self._defer('source_STOPPED_cleanup_not_executed',
                dict(requested, cleanup_status='NOT_EXECUTED', cleanup_context_retained=True,
                     reason='STOPPED overlaps active sequential ownership', nonblocking_acquire=False),
                ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                 'STOPPED overlaps active sequential ownership; source cleanup NOT_EXECUTED'),
                'source_STOPPED_cleanup_context')
            self._drain_idle()
            return
        previous_control_owner = self._seq_control_owner
        self._seq_control_owner = threading.get_ident()
        try:
            if self._seq_owner is not None or self._legacy_busy or previous_control_owner is not None:
                self._defer('source_STOPPED_cleanup_not_executed',
                    dict(requested, cleanup_status='NOT_EXECUTED', cleanup_context_retained=True,
                         reason='Stale sequential ownership at STOPPED', nonblocking_acquire=True),
                    ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                     'Stale sequential ownership at STOPPED; source cleanup NOT_EXECUTED'),
                    'source_STOPPED_cleanup_context')
                self._flush_deferred()
                return
            self._flush_deferred()
            if not self._target_closed:
                self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                           'STOPPED preceded probe seal'), where='stopped')
            before = self.clock()
            try:
                if original_cleanup is not None:
                    original_cleanup()
                self._stopped = True
                self.emit(dict(event='source_STOPPED_cleanup', before_clock=before,
                    after_clock=self.clock(), probe_already_sealed=self.sealed_probe is not None,
                    sequential_cleanup_request=requested, owner_absent=True,
                    cleanup_python_thread_id=threading.get_ident(), cleanup_native_thread_id=threading.get_native_id(),
                    cleanup_context_retained=True))
            except BaseException as exc:
                self.fail(exc, where='source_STOPPED_cleanup')
        finally:
            self._seq_control_owner = None
            self._seq_lock.release()
            self._flush_stop()

    def _drain_idle(self):
        if self._seq_events.empty():
            return
        if not self._seq_lock.acquire(blocking=False):
            return
        self._seq_control_owner = threading.get_ident()
        try:
            self._flush_deferred()
        finally:
            self._seq_control_owner = None
            self._seq_lock.release()
            self._flush_stop()

    def summary(self):
        result = super().summary()
        active = None if self._seq_owner is None else {
            k: self._seq_owner[k] for k in ('owner_token', 'accepted_sequence', 'python_thread_id', 'native_thread_id')}
        guard = dict(schema=GUARD_SCHEMA, accepted_entries=self._seq_entries,
                     completed_exits=self._seq_exits, last_exit_sequence=self._seq_last_exit,
                     active_owner=active, lock_locked=self._seq_lock.locked(),
                     control_owner=self._seq_control_owner, legacy_busy=self._legacy_busy,
                     thread_migrations=self._seq_migrations, rejections=copy.deepcopy(self._seq_rejections),
                     deferred_failures_pending=self._seq_events.qsize(),
                     deferred_cleanups_pending=0,
                     cleanup_dispatch='ORIGINAL_STOPPED_CALL_CONTEXT_ONLY',
                     cleanup_rejections=copy.deepcopy(self._seq_cleanup_rejections),
                     exit_recording_errors=copy.deepcopy(self._seq_exit_errors),
                     stop_request_pending=bool(self._seq_stop_reasons and not self._seq_stop_sent),
                     stop_requested=self._seq_stop_sent, stop_request_returned=self._seq_stop_returned,
                     stop_reasons=list(self._seq_stop_reasons), stop_queued_monotonic_ns=self._seq_stop_queued_ns,
                     stop_issued_monotonic_ns=self._seq_stop_issued_ns,
                     coverage='accepted callback entry through durable body exit; release observed by next entry/final summary')
        guard['complete'] = bool(self._seq_entries == self._seq_exits == self._seq_last_exit == 6
            and active is None and not guard['lock_locked'] and not self._legacy_busy
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and self._seq_stop_sent and self._seq_stop_returned
            and not guard['rejections'] and not guard['exit_recording_errors'] and self.first_failure is None)
        result.update(profile=CANDIDATE, sequential_contract=observation_contract(), sequential_guard=guard,
                      sequential_contract_complete=guard['complete'],
                      legacy_thread_migration='OBSERVED' if self._seq_migrations else 'NOT_OBSERVED',
                      true_reentrancy='OBSERVED' if any(r.get('classification') == 'TRUE_REENTRANCY'
                          for r in self._seq_rejections) else 'NOT_OBSERVED_IN_TESTED_WINDOW')
        return plain(result)

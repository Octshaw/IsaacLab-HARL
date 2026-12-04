"""One original physics owner, two persistent device slots, one shared D12.

No simulator module is imported until the explicitly owned App entry calls the
source/Camera helpers. Native mutation is restricted to reviewed carrier and
two-target joint transactions, after common candidate geometry admission.
"""
from __future__ import annotations
import copy
from contextlib import contextmanager
from functools import wraps
import hashlib
from pathlib import Path
from collections.abc import Mapping
import threading
import time
import numpy as np
import _cr12_pose_control as pc
import _cr12_multi_robot_profile as profile
import _cr12_multi_robot_fixture as fixture
import _cr12_multi_robot_scene as scene
import _cr12_task_station_planar_contract as planar
import _cr12_identifiable_translation_contract as original
import _cr12_acceleration_diagnostic_contract as acceleration
from _cr12_carrier_reference_runtime import ReferenceRuntime,ReferenceFailure,copied_failure_details
from _cr12_carrier_transfer_runtime import CarrierTransferRuntime
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
from _cr12_identifiable_translation_runtime import TranslationGuardWriter
from _cr12_multi_robot_native import TeamNative
from _cr12_multi_robot_control import make_prediction_guard,validate_slot_source
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_single_view_capture import CaptureRequestError,check_arrived_hold
import _cr12_failure_closeout_contract as closeout
from _cr12_frozen_scenario_reuse import runtime_scope


def plain(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,Mapping):return {str(k):plain(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [plain(v) for v in value]
    if isinstance(value,Path):return str(value)
    return value


class _GenericRow(Exception):
    pass


def _owned_value(value):
    kind=type(value)
    if kind in (str,int,float,bool) or value is None:
        return value
    if kind is dict:
        result={}
        for key,item in value.items():
            if type(key) is not str:
                raise _GenericRow
            result[key]=_owned_value(item)
        return result
    if kind in (list,tuple):
        return [_owned_value(item) for item in value]
    if kind is np.ndarray and value.dtype.kind in 'biuf' and value.dtype.itemsize<=8:
        return value.tolist()
    if isinstance(value,np.generic) and value.dtype.kind in 'biuf' and value.dtype.itemsize<=8:
        return value.item()
    raise _GenericRow


def owned_runtime_packet(packet):
    # The ordinary producer already needs a detached JSON tree. Mark only a
    # tree copied here; other values retain the original normalization path.
    from _cr12_compact_evidence import _OwnedPlainRuntimeRow
    if packet.get('event')!='probe_sealed' and 'journal_sequence' not in packet and 'journal_identity' not in packet:
        try:
            return _OwnedPlainRuntimeRow(_owned_value(packet))
        except _GenericRow:
            pass
    return plain(packet)


def require(value,message,category='M2_INTEGRATION_NOT_ESTABLISHED'):
    if not value:raise ReferenceFailure(category,message)


def slot_failure_context(method):
    """Capture the exact failing slot before exception unwinding changes phase."""
    @wraps(method)
    def call(self,slot,*args,**kwargs):
        selected=self.slots[slot] if type(slot) is int else slot
        entry_phase=dict(slot_phase=selected.phase,execution_phase=selected.phase if selected.session is None else selected.session.phase)
        try:return method(self,slot,*args,**kwargs)
        except BaseException as error:
            self._remember_failure(error,selected,method.__name__,entry_phase=entry_phase)
            raise
    return call


class Slot:
    def __init__(self,robot):
        self.robot=robot;self.adapter=self.writer=None
        self.binding=self.request=None;self.requests_started=0
        self.phase='INITIAL_AUTHORED';self.sample=self.previous=None
        self.source_ref=self.previous_ref=None;self.receipt=self.previous_receipt=None
        self.source_valid=False;self.plan=self.route_baseline=self.stop_baseline=None
        self.route_start=None;self.route_submitted=0;self.route_completed=0
        self.first_route_wait=None
        self.continuation_wait=None
        self.departure_wait_deferred=False
        self.departure_confirmed=None
        self.departure_goal_local=None
        self.departure_stable_start=None
        self.departure_stable_count=0
        self.departure_already_stable=False
        self.route_wait_inputs=None
        self.last_target=None;self.carrier_scope=None
        self.route_ref=None;self.carrier_target_before_ref=None;self.carrier_target_return_ref=None
        self.carrier_target_packet=None
        self.carrier_attempts=self.carrier_returns=0
        self.request_started=None;self.request_arm_started=None
        self.completion_tail_started=None
        self.needs_arm=False;self.request_started_fsm=False
        self.camera_on=False;self.camera_off=False;self.was_positioned=False
        self.graphics=None;self.graphics_queries=0;self.post_outer=0
        self.camera_context=None;self.last_feedback=None;self.delivery=None
        self.first_admission=None;self.acceleration_events=0
        self.acceleration_ref=None;self.source_evidence=None
        self.commands_this_boundary=False;self.phase_intervals={}
        self.task_history=[];self.prediction=None;self.last_transaction=None

    @property
    def session(self):return None if self.adapter is None else self.adapter.arm_session


class MultiRobotRuntime(CarrierTransferRuntime):
    servo_team=None
    lightweight=False
    profile=profile
    scenario=None

    @property
    def observation_vnext(self):
        return bool(getattr(self.profile,'observation_vnext',False))

    def initial_robot_ready(self):
        """The authored, unbound hold was sampled and validated before the first OPEN."""
        return [bool(self.camera_initialized and s.source_valid and s.sample is not None
                     and s.phase=='INITIAL_AUTHORED' and s.session is None and s.binding is None)
                for s in self.slots]
    def __init__(self,*,execution_case,run_role,output_dir,evidence_prefix,stop_intent,lifecycle_mark,candidate_contract=profile,nearest_reward_path=None,**kwargs):
        self.profile=candidate_contract
        self.lightweight=getattr(candidate_contract,'recording_mode','full')=='lightweight'
        self.nearest_reward_path = nearest_reward_path
        self.scenario=self.profile.load_scenario() if getattr(self.profile,"SHARED_TASK_EVALUATION",False) else None
        from _cr12_demo_fd_diagnostic import Summary,for_scenario
        self.root_linear_fd_revision=for_scenario(self.scenario)
        self.root_linear_fd_summary=Summary(self.root_linear_fd_revision)
        self.root_fd_receipt_summary=Summary(self.root_linear_fd_revision)
        self.profile.require_case(execution_case);require(run_role==execution_case,'M2 role differs')
        self.output_dir=Path(output_dir);self.attempt_id=self.output_dir.name
        self.run_instance_id=(self.output_dir.parent.name+"_"+self.attempt_id) if self.scenario is not None else str(self.output_dir)
        self.robot_ids=tuple(range(2 if self.scenario is None else self.scenario.robot_count))
        self.slots=[Slot(r) for r in self.robot_ids];self.team=None;self.context=None;self.camera_team=None;self.servo_team=None
        self.learning=None;self._learning_update_pending=False;self.frozen_policy=None
        self.bounded_episode = None
        self.bounded_parked = False
        self.bridge=None;self.preplay=None;self.camera_config=None;self.camera_installations=None
        self.camera_initialized=False;self.camera_initial_started=None;self.camera_init_returns=0
        self.camera_release_result=None;self.camera_release_attempted=False
        self.camera_release_closeout=None
        self._evidence_prefix=evidence_prefix;self._stop_intent_hook=stop_intent;self.lifecycle_mark=lifecycle_mark
        self._raw_prefix=None;self._stop_intent_evidence=None;self.compact_exit=True
        self._main_thread=threading.get_ident();self._now=time.monotonic
        self._camera_owner_idle=threading.Event();self._camera_owner_idle.set()
        self.camera_owner_wait_count=0;self.camera_owner_wait_seconds=0.
        self._handoff_number=0;self._handoff_active=False;self._last_outer=0
        self._waiting_main=False;self._business_started=False;self._complete=False
        self.common_candidates=0;self.artifacts=[];self.main_failures=[]
        self._copied_failure_evidence={}
        self.tracking_diagnostic=None
        self.failed_closeout_enabled=False;self.closeout_contract=None
        self.wait_policy=None;self.normal_watchdog_s=1.
        self._failure_latch_lock=None;self.failure_at_s=None
        self._failed_closeout_budget=None;self.failed_closeout_deadlines=None
        self.failed_closeout_partial=None;self._failed_closeout_snapshot=None
        self._failed_closeout_callback_depth=0;self._source_stopped_callback_depth=0
        self._failed_closeout_seal_pending=False;self._closeout_stop_lock=threading.Lock()
        self._failure_stop_intent_announced=False
        self._last_callback_timing={};self._last_wrapper_exit_s=None
        self.last_normal_wait_budget=None
        # Only constructor state is reused; the carrier scene/protocol are overridden.
        SequentialLegacyRuntime.__init__(self,execution_case='OFF_NUMPY_TARGET',run_role='OFF_NUMPY_TARGET',**kwargs)
        self.execution_case=self.run_role=execution_case
        self._raw_prefix=plain(self._evidence_prefix())
        from _cr12_multi_robot_handoff import CurrentBoundaryHandoff
        self.current_boundary_handoff=CurrentBoundaryHandoff(self)
        self._last_durable_callback_exit=None
        self._main_service_done_outer=0
        self._main_service_started_outer=0

    def emit(self,row):
        packet=dict(row,profile=self.profile.CANDIDATE,case_id=self.execution_case,run_role=self.run_role,
            source_case_id=self.profile.CASE,original_r1_qualification=False,original_d1_qualification=False)
        owner=self._seq_owner
        if owner is not None and owner['python_thread_id']==threading.get_ident():
            packet.update(legacy_owner_token=owner['owner_token'],legacy_accepted_sequence=owner['accepted_sequence'])
        if self.failed_closeout_enabled and row.get('event')=='sequential_legacy_entry':
            self._callback_shared_writer_start={key:self._raw_prefix.get(key) for key in ('write_count','byte_end')}
        if self.failed_closeout_enabled and row.get('event') in ('m2_source_boundary','m2_interval'):
            key='source_record_started_at_s' if row['event']=='m2_source_boundary' else 'control_interval_record_started_at_s'
            self._last_callback_timing[key]=self._now();packet[key]=self._last_callback_timing[key]
        if self.lightweight:
            evidence=packet
        elif getattr(self.profile,'owned_plain_rows',False):
            evidence=owned_runtime_packet(packet)
        else:
            evidence=plain(packet)
        receipt=self._journal(evidence)
        returned_at=self._now() if self.failed_closeout_enabled else None
        if self.failed_closeout_enabled and row.get('event')=='m2_source_boundary':
            self._last_callback_timing['source_record_returned_at_s']=returned_at
        if self.failed_closeout_enabled and row.get('event')=='m2_interval':
            self._last_callback_timing['control_interval_record_returned_at_s']=returned_at
        self._raw_prefix=plain(self._evidence_prefix())
        if not self.lightweight:
            require(self._raw_prefix.get('failure') is None,'Durable M2 journal incomplete','EVIDENCE_SEAL_INCOMPLETE')
        if row.get('event')=='sequential_legacy_exit':
            self._last_durable_callback_exit=dict(clock=copy.deepcopy(row['clock']),
                accepted_sequence=row['accepted_sequence'],owner_token=row['owner_token'],
                **({'memory_event':receipt,'experiment_prefix':self._raw_prefix} if self.lightweight else
                   {'durable_prefix':copy.deepcopy(receipt if isinstance(receipt,dict) else self._raw_prefix)}))
            if self.failed_closeout_enabled:
                self._last_durable_callback_exit['writer_returned_at_s']=returned_at
                end=receipt if isinstance(receipt,dict) else self._raw_prefix
                start=getattr(self,'_callback_shared_writer_start',None)
                self._last_durable_callback_exit['shared_writer_counters']=self._shared_writer_counters(start,end)
        observer=getattr(self,'demo_event_observer',None)
        if observer is not None:
            try:observer(packet,receipt,self)
            except Exception as exc:self.demo_event_observer_error=str(exc)
        return copy.deepcopy(receipt if isinstance(receipt,dict) else self._raw_prefix)

    @staticmethod
    def _shared_writer_counters(start,end):
        # Existing copied receipts only. Main-thread rows may be interleaved;
        # these counts must never be described as callback-exclusive IO.
        keys=('write_count','byte_end')
        before={key:start.get(key) for key in keys} if isinstance(start,dict) else {}
        after={key:end.get(key) for key in keys} if isinstance(end,dict) else {}
        delta={key:after[key]-before[key] for key in keys
            if type(before.get(key)) is int and type(after.get(key)) is int}
        return dict(scope='SHARED_WRITER_COPIED_RECEIPT_RANGE_NOT_THREAD_EXCLUSIVE',
            start=before,end=after,delta=delta)

    def configure_wait_policy(self,wait_policy=None,normal_watchdog_s=None):
        selected=closeout.validate_wait_policy(wait_policy,normal_watchdog_s)
        if (self.current_boundary_handoff.outer or self.protocol_callbacks or self.first_failure is not None):
            raise ValueError('Normal wait policy must be selected before the first original outer/source')
        if selected['wait_policy'] is not None and not self.failed_closeout_enabled:
            raise ValueError('Explicit fixed wait requires the explicit failed-closeout contract')
        self.wait_policy=selected['wait_policy'];self.normal_watchdog_s=selected['normal_watchdog_s']
        return dict(selected)

    def configure_failed_closeout(self,administrative_budget):
        require(self.profile.CANDIDATE in closeout.PROFILES,'Failure closeout requires the explicit speed-margin profile')
        budget=closeout.validate_administrative_budget(administrative_budget)
        if self.failure_at_s is not None:
            # No new allocation after failure. An earlier externally known
            # closing origin may only tighten the already fixed deadline.
            old=self._failed_closeout_budget
            if any(budget[key]!=old[key] for key in budget if key!='earlier_closing_started_s'):
                raise ValueError('Failure administrative budget cannot be retuned')
        self._failed_closeout_budget=budget
        self.closeout_contract=closeout.CONTRACT;self.failed_closeout_enabled=True
        if self._failure_latch_lock is None:self._failure_latch_lock=threading.RLock()
        if self.failure_at_s is not None:self._refresh_failure_deadlines()
        return copy.deepcopy(budget)

    def set_closeout_play_deadline(self,deadline_s):
        if not self.failed_closeout_enabled:raise RuntimeError('Explicit closeout budget was not configured')
        deadline_s=closeout.finite(deadline_s,'original PLAY deadline')
        old=self._failed_closeout_budget['play_hard_deadline_s']
        if old is not None and old!=deadline_s:raise ValueError('Original PLAY deadline cannot be renewed')
        if self.failure_at_s is not None and old is None:raise ValueError('Cannot add a new PLAY budget after failure')
        self._failed_closeout_budget['play_hard_deadline_s']=deadline_s

    def _refresh_failure_deadlines(self):
        self.failed_closeout_deadlines=closeout.failure_deadlines(self._failed_closeout_budget,self.failure_at_s,
            previous=self.failed_closeout_deadlines,still_playing=not self._stopped)
        return self.failed_closeout_deadlines

    def _before_failure_latch(self,error,*,where):
        if not self.failed_closeout_enabled:return
        observed_at=self._now();observation=getattr(error,'_cr12_handoff_timeout_observation',None)
        observation_error=None;valid_observation=False
        if observation is not None:
            try:
                if (not isinstance(observation,dict)
                        or observation.get('schema')!='cr12_handoff_timeout_observation_v1'
                        or observation.get('origin')!='CurrentBoundaryHandoff.finish.TIMEOUT'
                        or where!='m2_current_boundary_handoff'
                        or observation.get('outer_id')!=self.current_boundary_handoff.outer):
                    raise ValueError('Timeout observation is not from the current original handoff')
                decision=closeout.finite(observation.get('decision_at_s'),'handoff timeout decision')
                deadline=closeout.finite(observation.get('deadline_monotonic'),'handoff timeout deadline')
                if decision<deadline or decision>observed_at:
                    raise ValueError('Timeout observation chronology differs from its actual decision')
                observed_at=decision;valid_observation=True
            except BaseException as secondary:observation_error=secondary
        if self.failure_at_s is None:self.failure_at_s=observed_at
        self._seq_stop.set();self._target_closed=True
        gate=getattr(self,'current_boundary_handoff',None)
        if gate is not None:gate.permit=False
        if observation_error is not None:
            self.secondary_errors.append(dict(where='handoff_timeout_observation',
                type=type(observation_error).__name__,message=str(observation_error)))
        if valid_observation:
            # This is a later, independently timed copied observation, not an
            # assertion that all predicates were sampled at the decision instant.
            snapshot=gate.predicate_snapshot(observation['target_clock'])
            snapshot.update(sampling_scope='AFTER_FAILURE_GATE_CLOSED_BEFORE_FAILURE_IO',
                decision_at_s=observation['decision_at_s'])
            error._cr12_handoff_timeout_predicate_snapshot=snapshot
        self._remember_failure(error,None,where)

    def _after_failure_latch(self,record,*,first):
        if not self.failed_closeout_enabled:return
        record.update(closeout_contract=self.closeout_contract,failure_at_s=self.failure_at_s,
            failure_at_source_s=self.failure_at_s)
        self._refresh_failure_deadlines()
        self._note_failed_stop_intent()
        self.current_boundary_handoff.wake()

    def _note_failed_stop_intent(self):
        with self._closeout_stop_lock:
            if self._failure_stop_intent_announced:return
            self._failure_stop_intent_announced=True
            origin=self.failed_closeout_deadlines['closing_origin_s']
            self._stop_intent_evidence=dict(reason='m2_complete_or_failure',clock=self.failed_closeout_clock_copy(),
                failure_at_source_s=self.failure_at_s,closing_origin_s=origin,closeout_contract=self.closeout_contract)
            self._queue_stop('m2_complete_or_failure')
            try:self._stop_intent_hook('m2_complete_or_failure',clock=self.failed_closeout_clock_copy(),
                target_gate_closed=True,failure_at_source_s=self.failure_at_s,closing_origin_s=origin,
                closeout_contract=self.closeout_contract)
            except BaseException as error:self.secondary_errors.append(dict(where='m2_stop_intent',type=type(error).__name__,message=str(error)))

    def normal_wait_budget(self):
        try:self.last_normal_wait_budget=closeout.active_owner_wait_budget(self)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError) as error:
            raise ReferenceFailure('M2_HANDOFF_NOT_ESTABLISHED','Active wait scope invalid: '+str(error)) from error
        return copy.deepcopy(self.last_normal_wait_budget)

    def failed_closeout_owner_idle(self):
        return (self._seq_owner is None and not self._seq_lock.locked() and not self._legacy_busy
            and self._seq_control_owner is None and self._failed_closeout_callback_depth==0
            and self._source_stopped_callback_depth==0)

    def failed_closeout_clock_copy(self):
        acquired=self._lock.acquire(blocking=False)
        try:return self.clock() if acquired else 'UNKNOWN_RUNTIME_LOCK_OCCUPIED'
        finally:
            if acquired:self._lock.release()

    def _closeout_record(self,event,**fields):
        try:return self.event(event,closeout_contract=self.closeout_contract,**fields)
        except BaseException as error:
            self.secondary_errors.append(dict(where='failed_closeout_recording',type=type(error).__name__,message=str(error)))

    def close_failed_handoff(self,gate,reason):
        gate.permit=False;gate.service_done=True;gate.active=False
        if self.failed_closeout_deadlines is None:self._refresh_failure_deadlines()
        if not getattr(gate,'failure_closeout_started',False):
            gate.failure_closeout_started=True
            self._closeout_record('m2_failed_closeout_begin',normal_deadline=gate.deadline,
                failure_at_s=self.failure_at_s,deadlines=copy.deepcopy(self.failed_closeout_deadlines),
                observed_at_s=self._now(),continuation_allowed=False)
        deadline=self.failed_closeout_deadlines['soft_deadline_s']
        if self._is_owner() or threading.get_ident()!=self._main_thread:
            result=dict(outcome='SELF_OR_FOREIGN_THREAD_DEFERRED_TO_MAIN',owner_released=False,
                deadline_monotonic=deadline,observed_at_s=self._now(),continuation_allowed=False)
            gate.failure_closeout_result=result
            self._closeout_record('m2_failed_closeout_end',**result);gate.wake();return False
        while not self.failed_closeout_owner_idle():
            remaining=deadline-self._now()
            if remaining<=0:break
            with gate.condition:gate.condition.wait(min(remaining,.05))
        released=self.failed_closeout_owner_idle();gate.closeout_owner_released=released
        gate.failure_closeout_result=dict(owner_released=released,
            outcome='PYTHON_OWNER_EXITED' if released else 'ADMINISTRATIVE_SOFT_DEADLINE',
            deadline_monotonic=deadline,observed_at_s=self._now(),continuation_allowed=False)
        self._closeout_record('m2_failed_closeout_end',**gate.failure_closeout_result)
        self._closeout_record('m2_next_update_blocked',outer_id=gate.outer,reason=reason,
            clock=self.failed_closeout_clock_copy(),**gate.business())
        gate.wake();self.finalize_failed_closeout();return False

    def _failed_partial_facts(self,reason):
        b=self.bridge
        slots=[dict(robot_id=s.robot,phase=s.phase,carrier_attempts=s.carrier_attempts,carrier_returns=s.carrier_returns,
            request_ordinal=s.requests_started,route_submitted=s.route_submitted,route_completed=s.route_completed,
            pending=None if s.session is None else copy.deepcopy(s.session.pending),
            last_transaction=copy.deepcopy(s.last_transaction)) for s in self.slots]
        return dict(schema='cr12_failed_closeout_partial_v1',status=self.profile.PARTIAL,reason=reason,
            closeout_contract=self.closeout_contract,observed_at_s=self._now(),failure_at_s=self.failure_at_s,
            clock=self.failed_closeout_clock_copy(),first_failure=copy.deepcopy(self.first_failure),
            deadlines=copy.deepcopy(self.failed_closeout_deadlines),owner_absent=self._seq_owner is None,
            owner_lock_locked=self._seq_lock.locked(),legacy_busy=self._legacy_busy,
            callback_wrapper_depth=self._failed_closeout_callback_depth,
            source_stopped_callback_depth=self._source_stopped_callback_depth,slots=slots,
            business_counts=None if b is None else dict(b.counts),
            continuation_allowed=False,quiescent=False,native_dispatch='UNKNOWN',
            raw_full_seal='NOT_EXECUTED_FAILED_CLOSEOUT_INCOMPLETE',copied_fields_not_atomic_state=True)

    def _save_failed_partial(self,reason):
        if self.failed_closeout_partial is None:
            self.failed_closeout_partial=self._failed_partial_facts(reason)
            if self.lightweight:
                self.failed_closeout_partial['experiment_prefix']=copy.deepcopy(self._raw_prefix)
            from _cr12_compact_closeout_io import atomic_compact_json
            try:atomic_compact_json(self.output_dir/'failed_closeout_partial.json',self.failed_closeout_partial)
            except BaseException as error:self.secondary_errors.append(dict(where='failed_closeout_partial_persistence',
                type=type(error).__name__,message=str(error)))
        return copy.deepcopy(self.failed_closeout_partial)

    def finalize_failed_closeout(self):
        if not self.failed_closeout_enabled or self.first_failure is None:
            raise RuntimeError('Failure closeout requires a configured, latched failure')
        if threading.get_ident()!=self._main_thread:raise RuntimeError('Failure snapshot requires original main thread')
        if self.failed_closeout_partial is not None:return copy.deepcopy(self.failed_closeout_partial)
        if self.failed_closeout_deadlines is None:self._refresh_failure_deadlines()
        deadline=self.failed_closeout_deadlines['soft_deadline_s']
        if self._now()>=deadline:return self._save_failed_partial('ADMINISTRATIVE_SOFT_DEADLINE')
        if not self.failed_closeout_owner_idle():return self._save_failed_partial('OWNER_OR_CALLBACK_STILL_ACTIVE')
        if not self._seq_lock.acquire(blocking=False):return self._save_failed_partial('IDLE_CONTROL_NOT_ACQUIRED')
        state_acquired=False;claimed=False
        try:
            if (self._seq_owner is not None or self._legacy_busy or self._seq_control_owner is not None
                    or self._failed_closeout_callback_depth or self._source_stopped_callback_depth):
                return self._save_failed_partial('IDLE_CONTROL_CHANGED')
            state_acquired=self._lock.acquire(blocking=False)
            if not state_acquired:return self._save_failed_partial('RUNTIME_STATE_LOCK_UNAVAILABLE')
            if self._now()>=deadline:return self._save_failed_partial('ADMINISTRATIVE_SOFT_DEADLINE')
            self._seq_control_owner=threading.get_ident();claimed=True
            self._failed_closeout_snapshot=dict(status='PYTHON_OWNER_QUIESCENT_FAILURE_SNAPSHOT',
                snapshot_at_s=self._now(),failure_at_s=self.failure_at_s,copied_fields_not_atomic_state=True,
                callback_wrapper_depth=0,native_event_dispatch='NOT_CLAIMED',continuation_allowed=False,
                deadlines=copy.deepcopy(self.failed_closeout_deadlines))
            if self.sealed_probe is None and not self._seal_started:ReferenceRuntime.seal(self)
        finally:
            if claimed:self._seq_control_owner=None
            if state_acquired:self._lock.release()
            self._seq_lock.release()
        self._flush_stop()
        return copy.deepcopy(self._failed_closeout_snapshot)

    def failed_closeout_summary_copy(self):
        if not self.failed_closeout_enabled or self.first_failure is None:return self.summary()
        if self.sealed_probe is not None:
            value=copy.deepcopy(self.sealed_probe)
            # A later closeout error cannot rewrite an atomic business
            # snapshot, nor may the final projection hide it behind that PASS.
            if value.get('first_failure') is None:
                value.update(original_snapshot_status=value.get('status'),
                    original_snapshot_probe_evidence_complete=value.get('probe_evidence_complete'),
                    status=self.profile.PARTIAL,probe_evidence_complete=False,
                    first_failure=copy.deepcopy(self.first_failure),
                    post_snapshot_failure=copy.deepcopy(self.first_failure),
                    post_snapshot_failure_closeout=dict(failure_at_s=self.failure_at_s,
                        deadlines=copy.deepcopy(self.failed_closeout_deadlines),continuation_allowed=False))
            value['secondary_errors']=copy.deepcopy(self.secondary_errors)
            return value
        if self.failed_closeout_partial is None:self._save_failed_partial('ENTRY_REQUIRES_FAILURE_SUMMARY_WITHOUT_NEW_FULL_SEAL')
        return dict(status=self.profile.PARTIAL,probe_evidence_complete=False,first_failure=copy.deepcopy(self.first_failure),
            source_calls=dict(self.source_calls),target_attempts=self.target_attempts,stopped_event_observed=self._stopped,
            failed_closeout=copy.deepcopy(self.failed_closeout_partial),secondary_errors=copy.deepcopy(self.secondary_errors))

    def cleanup_context_eligible(self,context):
        reasons=[];now=self._now();context=copy.deepcopy(context)
        if not isinstance(context,dict):reasons.append('ORIGINAL_MAIN_CLEANUP_CONTEXT_MISSING');context={}
        expected=dict(schema='cr12_main_cleanup_context_v1',phase='MAIN_AFTER_TIMELINE_STOP_AND_STOPPED',
            source='original_close_reference_main',timeline_stop_returned=True,stopped_observed=True,
            outside_entry_update=True,stopped_callback_active=False,main_thread_id=self._main_thread,
            stopped_callback_thread_id=self._main_thread)
        reasons.extend('CONTEXT_'+key for key,value in expected.items() if context.get(key)!=value)
        if threading.get_ident()!=self._main_thread:reasons.append('NOT_ORIGINAL_MAIN_THREAD')
        if not self.failed_closeout_owner_idle():reasons.append('OWNER_OR_CALLBACK_ACTIVE')
        if not self._stopped:reasons.append('SOURCE_STOPPED_NOT_OBSERVED')
        for key in ('observed_at_s','stopped_callback_returned_at_s'):
            value=context.get(key)
            if type(value) not in (int,float) or not np.isfinite(value) or value>now:reasons.append('CONTEXT_'+key)
        if (type(context.get('observed_at_s')) in (int,float) and type(context.get('stopped_callback_returned_at_s')) in (int,float)
                and context['stopped_callback_returned_at_s']>context['observed_at_s']):reasons.append('STOPPED_CALLBACK_NOT_RETURNED_AT_CONTEXT')
        if self.failed_closeout_partial is not None:reasons.append('FAILED_CLOSEOUT_PARTIAL')
        if self.failed_closeout_deadlines is not None and now>=self.failed_closeout_deadlines['soft_deadline_s']:
            reasons.append('ADMINISTRATIVE_SOFT_DEADLINE')
        return dict(eligible=not reasons,reasons=reasons,context=context,observed_at_s=now,
            native_global_dispatch_proof='NOT_CLAIMED_OR_REQUIRED_BEYOND_ORIGINAL_CALL_CONTEXT')

    def _request_limit(self,r):
        return 2 if self.scenario is None else self.scenario.request_limit(r)

    def _carrier_limit(self,r):
        return 1945 if self.scenario is None else self.profile.CARRIER_LIMITS[r]

    def _scope(self,s,scope,start):
        if self.scenario is None:return
        if not hasattr(s,'evaluation_scopes'):s.evaluation_scopes={};s.scope_generation=0
        if start:
            if scope in s.evaluation_scopes:return
            s.scope_generation+=1
            binding=s.binding
            if binding is not None:s.last_episode_generation=binding.episode_generation
            identity=dict(robot_id=s.robot,task_id=None if binding is None else binding.task_id,
                claim_token=None if binding is None else plain(binding.claim_token),
                capture_id=None if binding is None else binding.capture_id,run_instance_id=self.run_instance_id,
                episode_generation=getattr(s,'last_episode_generation',0),scope=scope,scope_generation=s.scope_generation)
            s.evaluation_scopes[scope]=identity
        else:
            identity=s.evaluation_scopes.pop(scope,None)
            if identity is None:return
        sample=s.sample
        self.event('m2_local_scope_start' if start else 'm2_local_scope_end',**identity,
            monotonic_s=self._now(),outer_counter=self.current_boundary_handoff.outer,
            source_step=None if sample is None else sample['clock'][0],
            common_sim_time_s=None if sample is None else sample['clock'][1],source_reference=copy.deepcopy(s.source_ref),
            clock_domain=self.run_instance_id+':monotonic')

    def _physics(self,kind,dt):
        super()._physics(kind,dt)
        gate=getattr(self,'current_boundary_handoff',None)
        if gate is not None:
            try:gate.native_event(kind)
            except BaseException as error:self.fail(error,where='m2_native_outer_association')

    def fail(self,exc,*,where):
        if self.failed_closeout_enabled:
            try:return ReferenceRuntime.fail(self,exc,where=where)
            finally:self.current_boundary_handoff.wake()
        self._remember_failure(exc,None,where)
        gate=getattr(self,'current_boundary_handoff',None)
        if gate is not None:gate.wake()
        try:return super().fail(exc,where=where)
        finally:
            if gate is not None:gate.wake()

    def _remember_failure(self,error,slot,operation,*,entry_phase=None):
        """Read only retained Python fields; never sample or synchronize on failure."""
        if not hasattr(self,'_copied_failure_evidence'):self._copied_failure_evidence={}
        records=self._copied_failure_evidence
        known=records.get(id(error))
        if known is not None and known[0] is error:return
        try:
            details,issues=copied_failure_details(getattr(error,'details',None))
            def context(s):
                session=s.session
                return dict(robot_id=s.robot,slot_phase=s.phase,
                    execution_phase=s.phase if session is None else session.phase,
                    source_check_phase=session.phase if session is not None else ('PARK' if s.plan is not None and s.route_completed>=s.plan['metrics']['submissions'] else 'MOVE'),
                    request_ordinal=s.requests_started,
                    binding=None if s.binding is None else s.binding.summary(),
                    source_ref=s.source_ref,previous_source_ref=s.previous_ref,
                    copied_source_clock=None if s.sample is None else s.sample['clock'],
                    copied_previous_clock=None if s.previous is None else s.previous['clock'],
                    route_ref=s.route_ref,route_start=s.route_start,
                    route_submitted=s.route_submitted,route_completed=s.route_completed,
                    route_target_count=None if s.plan is None else s.plan['metrics']['submissions'],
                    carrier_target_before_ref=s.carrier_target_before_ref,
                    carrier_target_return_ref=s.carrier_target_return_ref,
                    carrier_target_packet=s.carrier_target_packet,
                    source_accepted=bool(s.source_valid))
            copied,context_issues=copied_failure_details(dict(operation=operation,
                operation_entry_phase=entry_phase,
                native_capture_failure=None if getattr(self,'team',None) is None else self.team.last_failure,
                association='EXACT_FAILING_SLOT' if slot is not None else 'NO_SINGLE_SLOT_ASSOCIATION',
                slots=[context(s) for s in (self.slots if slot is None else (slot,))]))
            metric=details.get('metric') if isinstance(details,dict) else None
            units={'base_linear_speed_mps':'m/s','base_angular_speed_rps':'rad/s',
                'base_linear_acceleration_mps2':'m/s^2','base_angular_acceleration_rps2':'rad/s^2',
                'base_translation_increment_m':'m','base_rotation_increment_rad':'rad',
                'fd_linear_mps':'m/s','fd_angular_rps':'rad/s'}
            contract=None if metric not in units else dict(metric=metric,unit=units[metric],
                comparison='reject if nonfinite or actual > threshold',
                source='original RootMotionWriter._metric; threshold value copied from exception.details',
                reference_point='articulation root link origin',frame='WORLD')
            records[id(error)]=(error,dict(schema='cr12_m2_failure_details_v1',details=details,
                failure_context=copied,metric_contract=contract),issues+context_issues)
        except BaseException as secondary:
            # The original exception continues to the existing owner/deferred
            # path even if copying details fails before that path latches it.
            records[id(error)]=(error,dict(schema='cr12_m2_failure_details_v1',
                details=dict(status='UNAVAILABLE_COPY_FAILED'),
                failure_context=dict(operation=operation,association='COPY_FAILED'),metric_contract=None),
                [dict(type=type(secondary).__name__,message=str(secondary))])

    def _failure_record_details(self,error,*,where):
        self._remember_failure(error,None,where)
        remembered,payload,issues=self._copied_failure_evidence[id(error)]
        if remembered is not error:raise RuntimeError('Failure evidence object identity differs')
        for issue in issues:
            self.secondary_errors.append(dict(where='failure_details_recording',original_where=where,**copy.deepcopy(issue)))
        result=copy.deepcopy(payload)
        observation=getattr(error,'_cr12_handoff_timeout_observation',None)
        if observation is not None:
            extra,extra_issues=copied_failure_details(dict(handoff_timeout_observation=observation,
                handoff_timeout_predicate_snapshot=getattr(error,'_cr12_handoff_timeout_predicate_snapshot',None)))
            result.update(extra)
            for issue in extra_issues:self.secondary_errors.append(dict(where='failure_details_recording',
                original_where=where,**copy.deepcopy(issue)))
        return result

    def event(self,name,**fields):return self.emit(dict(event=name,**fields))
    def _physics_limits(self):return self.profile.LIMITS
    def native_clock(self):
        self._guard();stamp=self.clock()
        require(stamp['phase']=='OUTSIDE_STEP' and stamp['pending']==0,'M2 native operation inside physics')
        return stamp['post_count'],stamp['completed_time_s']

    def _initialization_view_ready(self,native,sim):
        self._guard();facts=plain(self._source_view_ready(native,sim))
        identity=dict(backend_ordinal=int(sim.device_ordinal),count=int(native.count),max_shapes=int(native.max_shapes),
            valid=bool(sim.is_valid),frontend=type(sim._frontend).__name__,prim_paths=list(native.prim_paths),
            stage_identity=copy.deepcopy(self.identity),simulation_view_id=hex(id(sim)),rigid_view_id=hex(id(native)))
        require(identity['backend_ordinal']==-1 and identity['count']==identity['max_shapes']==1
            and identity['valid'] and identity['frontend']=='FrontendNumpy'
            and identity['prim_paths']==[fixture.paths(0)['carrier']] and self.simulation_view_creations==1
            and self.source_tensor_start_returned,'M2 original NumPy sentinel view not established')
        self.initialization_view_identity=identity
        self.event('initialization_view_identity',evidence=identity,clock=self.clock())
        # Both real child adapters independently capture and check parameters.
        return dict(facts,**identity)

    def _capture_context(self,r):
        self._guard();slot=self.slots[r];a=slot.adapter
        require(a is not None,'Robot adapter not constructed')
        value=dict(owner=copy.deepcopy(self._seq_owner),identity=copy.deepcopy(self.identity),
            view_identity=dict(simulation_view_id=hex(id(self.sim_view)),
                articulation_view_id=hex(id(a.articulation)),rigid_view_id=hex(id(a.raw_carrier))),clock=self.clock())
        if slot.phase in ('RETRACTION_PENDING','RETRACTING'):
            Ak=self.bridge.require_retraction_write(r,slot.delivery)
            value['retraction_scope']=dict(robot_id=r,capture_id=slot.delivery.binding.capture_id,
                task_id=slot.delivery.binding.task_id,Ak_identity=id(Ak))
        if slot.binding is None and slot.session is not None and slot.session.phase=='IDLE_MAINTENANCE':
            Ak=self.bridge.require_idle(r)
            value['maintenance_scope']=dict(robot_id=r,reference_sha256=slot.session.idle_reference_digest,
                view_identity=copy.deepcopy(value['view_identity']),Ak_identity=dict(object_id=id(Ak),
                    domain_identity=id(self.bridge.domain.current_read_port.domain_identity),physics_step=self.native_clock()[0]))
        return value

    @contextmanager
    def same_boundary_owner(self):
        require(threading.get_ident()==self._main_thread,'Handoff is a main-thread operation')
        require(self._seq_owner is None and not self._legacy_busy and not self._seq_lock.locked()
            and self._seq_entries==self._seq_exits==self._seq_last_exit,'Original callback must exit before handoff')
        require(self._seq_lock.acquire(blocking=False),'Cannot acquire same-boundary owner')
        self._handoff_number+=1;stamp=self._stamp()
        owner=dict(stamp,owner_token=1000000+self._handoff_number,accepted_sequence=stamp['clock']['post_count'],
            scope_kind='SAME_BOUNDARY_HANDOFF',original_callback_exited=True,callback_dt_s=self.profile.H,
            previous_exit_sequence=self._seq_last_exit)
        self._seq_owner=owner;self._legacy_busy=True;self._legacy_thread=threading.get_ident();self._handoff_active=True
        try:
            self._guard();require(self._current is not None and self._current['clock']==self.clock(),
                'Handoff requires last actual common boundary')
            self.event('m2_handoff_enter',owner=owner)
            try:
                yield
            except BaseException as error:
                # A failed setter/service still leaves this same-boundary
                # owner through the original finally. Certify its guarded exit
                # before releasing, without replacing the original exception.
                try:
                    self._guard()
                    self.event('m2_handoff_exit',owner=owner,clock=self.clock(),dispatch_status='RAISED',
                        dispatch_error=dict(type=type(error).__name__,message=str(error)))
                except BaseException as secondary:
                    self.secondary_errors.append(dict(where='m2_handoff_exit_recording',
                        type=type(secondary).__name__,message=str(secondary)))
                raise
            else:
                self._guard();self.event('m2_handoff_exit',owner=owner,clock=self.clock(),dispatch_status='RETURNED')
        finally:
            self._handoff_active=False;self._seq_owner=None;self._legacy_busy=False;self._legacy_thread=None
            self._seq_lock.release();self._flush_stop()

    def set_preplay_evidence(self,context,snapshots):
        require(not self._armed and self.preplay is None and len(snapshots)==len(self.slots),'PrePLAY evidence once only')
        self.context=context;self.preplay=copy.deepcopy(snapshots)
        self.event('m2_preplay_composed',evidence=self.preplay,topology=context['topology'],
            scenario=None if self.scenario is None else self.scenario.identity())

    def _initialize_team(self,demo):
        require(self.context is demo.context and self.preplay is not None,'Current Stage/prePLAY evidence missing')
        from _cr12_demo_spec import motion_for
        extras=[dict(source_snapshot=self.preplay[r],capture_context=lambda r=r:self._capture_context(r),execution_scenario=self.scenario,
            motion_profile=motion_for(self.profile.CANDIDATE,scenario=self.scenario)) for r in self.robot_ids]
        self.team=TeamNative(self.context,self.sim_view,demo._carriers,clock=self.native_clock,guard=self._guard,
            record=self.emit,stage_identity=lambda:copy.deepcopy(self.identity),play_identity=lambda:self.clock()['play_generation'],
            setter_hooks=tuple(lambda target,indices,r=r:self._carrier_submit(r,target,indices) for r in self.robot_ids),
            adapter_factory=ArmPositioningNumpyAdapter,adapter_kwargs=extras,scenario=self.scenario)
        for r,s in enumerate(self.slots):s.adapter=self.team.adapters[r]
        self.event('m2_native_context',scenario=None if self.scenario is None else self.scenario.identity(),robots=[dict(info=s.adapter.info if hasattr(s.adapter,'info') else self.context['robots'][r]['info'],
            configuration=vars(self.context['robots'][r]['configuration']),expected=self.context['robots'][r]['expected'],
            selected_pd=self.context['robots'][r]['selected_pd'],geometry=self.context['robots'][r]['geometry'],
            **(dict(restored_collision_refiner=self.context['robots'][r]['_collision_refiner'].identity)
               if '_collision_refiner' in self.context['robots'][r] else {}),
            frames=self.context['robots'][r]['frames'],ground_path=self.context['robots'][r]['ground_path'],
            carrier_path=self.context['robots'][r]['carrier_path']) for r,s in enumerate(self.slots)])
        self.team.initialize();self.native_parameters_complete=True
        if getattr(self.profile,'standard_servo',False):
            from _cr12_formal_servo import FormalServoTeam
            self.servo_team=FormalServoTeam(self,getattr(self.profile,'servo_settings',None))
            if getattr(self.profile,'formal_force',False):
                from _cr12_arm_link_gravity import native_readback
                self.event('formal_arm_link_gravity',usd=self.gravity_usd,native=native_readback(self))

    def _source_ref(self,r,sample):
        receipt=self.event('mounted_native_sample',robot_id=r,sample=sample,clock=self.clock())
        return dict(event='mounted_native_sample',journal_sequence=receipt['last_sequence'],
            clock=list(sample['clock']),physics_step=sample['clock'][0],robot_id=r)

    def _acceleration_scope(self,s):
        if not self._business_started or s.sample['clock'][0]<=self._initial_post:return None
        # A legal initial NO_CLAIM has no route/admission yet. Preserve its
        # original fresh/passive source checks until its first real route.
        if s.session is None and s.plan is None:return None
        phase=s.session.phase if s.session is not None else ('PARK' if s.route_completed>=s.plan['metrics']['submissions'] else 'MOVE')
        context={} if s.session is None else s.session.phase_context()
        context.update(execution_phase=phase,robot_id=s.robot,task_id=None if s.binding is None else s.binding.task_id)
        if getattr(self.scenario,'layout_b_workpiece',False):context['actual_scene']=self.scenario.identity()
        return dict(context,policy_version=acceleration.VERSION,profile=self.profile.CANDIDATE,attempt_id=str(self.output_dir),
            row=s.sample['clock'][0]-self._initial_post,phase=phase,baseline_clock=list(self.business_origin),
            admission_ref=copy.deepcopy(s.first_admission),expected_articulation_identity=s.sample['identity'],
            expected_carrier_identity=s.sample['carrier']['identity'],raw_refs=dict(previous=s.previous_ref,current=s.source_ref))

    @slot_failure_context
    def _source_checks(self,s,contacts):
        sample=s.sample;a=s.adapter;session=s.session;scope=self._acceleration_scope(s)
        phase=session.phase if session else ('PARK' if s.plan is not None and s.route_completed>=s.plan['metrics']['submissions'] else 'MOVE')
        policy=acceleration.STOP_ON_MODEL_BUDGET if scope is None else acceleration.RECORD_MODEL_BUDGET_EVENT
        if s.writer is None:
            from _cr12_speed_integration import work_for
            s.writer=TranslationGuardWriter(a.provider,work=work_for(self.scenario,s.robot));a.start_controller(sample)
            s.last_target=sample['carrier']['pose'].copy()
        else:
            consumed=a.provider.read();require(consumed is sample,'Original provider cache identity changed')
            def record_accel(observation):
                s.acceleration_events+=len(observation['events'])
                receipt=self.event('task_station_planar_acceleration_interval',robot_id=s.robot,observation=observation)
                s.acceleration_ref=dict(event='task_station_planar_acceleration_interval',journal_sequence=receipt['last_sequence'],
                    clock=list(sample['clock']),row=scope['row'])
            s.writer.check_next(sample,s.last_target,no_submission=s.route_submitted==s.route_completed,
                acceleration_policy=policy,acceleration_scope=scope,acceleration_sink=record_accel if scope else None,
                root_linear_fd_revision=self.root_linear_fd_revision)
        effort_feedback=self.servo_team.feedback(s) if self.servo_team is not None else None
        if session is None:
            a.check_passive(sample)
            if getattr(self.profile,'formal_force',False) and effort_feedback is not None:
                targets=effort_feedback
            else:
                targets=a.capture_drive_targets(sample,source_snapshot=self.preplay[s.robot])
        else:
            session.controller.check_actual(sample['q'],sample['dq'])
            if self.servo_team is None:
                targets=a.capture_arm_targets(sample)
            else:
                a._validate_sample(sample)
                targets=effort_feedback
        mount=pc.pose_error(sample['carrier']['pose'],sample['root_pose'])
        require(mount[0]<=.0005 and mount[1]<=.001,'Original authored mount tracking failed','MOUNTED_GEOMETRY_FAILURE')
        route_row=None
        if s.route_start is not None and s.phase in ('ROUTE','OBSERVE'):
            route_row=sample['clock'][0]-s.route_start
            if route_row==0:route_row=None
        checked=validate_slot_source(sample,s.previous,robot_id=s.robot,phase=phase,
            plan=s.plan,route_baseline=s.route_baseline,route_row=route_row,stop_baseline=s.stop_baseline,
            session=session,drive_targets=targets,joint_ids=a.provider.joint_ids,acceleration_scope=scope,scenario=self.scenario,
            mount_error=mount)
        require(checked['passed'],str(checked['failures']),'NATIVE_SOURCE_CONSISTENCY_FAILED')
        task=None if s.binding is None else s.binding.task_id
        self.root_linear_fd_summary.consume(checked['pair'],robot=s.robot,task=task,phase=phase,source=s.source_ref)
        s.source_evidence=dict(clock=list(sample['clock']),source_ref=s.source_ref,phase=phase,route_row=route_row,
            acceleration_scope=scope,checks=checked,mount=list(mount),drive_targets=targets,
            **({} if self.root_linear_fd_revision is None else dict(task_id=task)))

    def _complete_source_receipt(self,s):
        sample=s.sample;session=s.session
        checks=sorted(original.REQUIRED_SOURCE_CHECKS if session is None else __import__('_cr12_arm_positioning_contract').ACTIVE_SOURCE_CHECKS)
        if session is not None and session.phase=='TRANSPORT_JOINT_HOLD':
            checks=sorted((set(checks)-{'fixed_station'})|{'geometry_envelope','carrier_response'})
        s.receipt=dict(clock=list(sample['clock']),identity=copy.deepcopy(sample['identity']),phase='OUTSIDE_STEP',pending=0,
            owner_token=self._seq_owner['owner_token'],checks=checks)
        if session is not None:
            s.receipt.update(session.phase_context(),profile=self.profile.CANDIDATE,relative_row=sample['clock'][0]-self._initial_post,
                last_committed_command_id=session.commits,controller_generation=session.commits if self.servo_team else session.controller.generation,
                acceleration=dict(profile=self.profile.CANDIDATE,policy_version=acceleration.VERSION,
                    policy=acceleration.RECORD_MODEL_BUDGET_EVENT,interval_ref=copy.deepcopy(s.acceleration_ref)))
            if getattr(self.scenario,'layout_b_workpiece',False):s.receipt['actual_scene']=self.scenario.identity()
            if self.servo_team and self.servo_team.pure:
                s.receipt['actuation_mode']='native_position_velocity'
            elif self.servo_team:
                s.receipt['actuation_mode']='effort'
                s.receipt['checks']=sorted((set(s.receipt['checks'])-{'native_targets_committed'})|{'native_effort_committed'})
            checked=__import__('_cr12_arm_positioning_contract').active_source_receipt_metrics(sample,s.receipt)
            require(checked['passed'],str(checked),'ACTIVE_SOURCE_RECEIPT_FAILED')
        s.source_valid=True
        self.event('m2_slot_source',robot_id=s.robot,source_receipt=s.receipt,**s.source_evidence)
        from _cr12_demo_fd_diagnostic import angular_enabled
        if angular_enabled(self.root_linear_fd_revision):
            self.root_fd_receipt_summary.consume(s.source_evidence['checks']['pair'],robot=s.robot,
                task=s.source_evidence['task_id'],phase=s.source_evidence['phase'],source=s.source_ref)

    def _common_geometry(self,commands=None,carriers=None,*,samples=None,kind=None):
        commands=[None]*len(self.slots) if commands is None else commands;carriers=[None]*len(self.slots) if carriers is None else carriers
        phases=[s.session.phase if s.session else 'PASSIVE' for s in self.slots]
        result=scene.validate_team_candidates(self.context,[s.sample for s in self.slots] if samples is None else samples,
            q_commands=commands,carrier_poses=carriers,phases=phases)
        clock=list(self.native_clock())
        measured_sources = ((getattr(self,'previous_team_source',None),getattr(self,'current_team_source',None))
                            if kind == 'r4_measured_geometry' else None)
        if getattr(self,'lightweight',False) and result.get('status')=='PASS':
            self.common_candidates+=1
            return
        fields=(scene.geometry_record(result,phases,clock,measured_sources=measured_sources) if getattr(self.profile,'geometry_evidence',None)=='compact_pass_v1'
                else dict(result=result))
        self.event(kind or 'm2_common_geometry',clock=clock,phases=phases,
            q_commands=commands,carrier_poses=carriers,**fields)
        require(result.get('status')=='PASS','Actual/common predicted geometry failed','MOUNTED_GEOMETRY_FAILURE')
        self.common_candidates+=1

    def callback(self,demo,dt,original_target):
        self._guard();self.protocol_callback_attempts+=1
        interval_phases={s.robot:(s.session.phase if s.session else s.phase) for s in self.slots}
        if self.failed_closeout_enabled:
            self._last_callback_timing['interval_phases']=dict(interval_phases)
        require(not self._waiting_main,'A physics interval advanced before required common main-thread service')
        if self.team is None:self._initialize_team(demo)
        packet=self.team.capture_boundary()
        if self.failed_closeout_enabled:
            self._last_callback_timing['source_capture_completed_at_s']=self._now()
        receipt=self.event('m2_source_boundary',**packet)
        self.previous_team_source=getattr(self,'current_team_source',None)
        self.current_team_source=(dict(sequence=receipt['last_sequence'],clock=list(packet['clock']))
                                  if isinstance(receipt,dict) and 'last_sequence' in receipt else None)
        for r,s in enumerate(self.slots):
            s.previous,s.previous_ref,s.previous_receipt=s.sample,s.source_ref,s.receipt
            s.sample=packet['samples'][r];s.source_ref=self._source_ref(r,s.sample)
            s.source_valid=False;s.commands_this_boundary=False
        self._current=dict(clock=self.clock());self._phase=self.clock()['phase']
        for r,s in enumerate(self.slots):self._source_checks(s,packet['contacts'][r])
        if self.tracking_diagnostic is not None:
            for s in self.slots:self.tracking_diagnostic.observe('SOURCE_AFTER_ORIGINAL_TARGET_READS_BEFORE_FEEDBACK',self,s,packet=packet)
        self._common_geometry()
        if self.servo_team and self.slots[0].previous is not None:
            self._common_geometry([s.sample['q'] for s in self.slots],[s.sample['carrier']['pose'] for s in self.slots],
                                  samples=[s.previous for s in self.slots],kind='r4_measured_geometry')
        for s in self.slots:self._complete_source_receipt(s)
        if not self.initialization_boundary_reached:
            self.endpoint_state_evidence=self._endpoint('initialization_endpoint',self._current)
            self.initialization_boundary_reached=True
            self.event('initialization_boundary',clock=self.clock(),endpoint_state_evidence=self.endpoint_state_evidence)
        for s in self.slots:
            session=s.session
            phase=session.phase if session else s.phase
            s.phase_intervals[phase]=s.phase_intervals.get(phase,0)+1
            if session is not None and session.pending is not None:
                s.last_feedback=s.adapter.observe_arm(s.sample,context=self._capture_context(s.robot),source_ref=s.source_ref)
                self._camera_tick(s)
                if s.phase=='ARM' and getattr(self,'observation_vnext',False):
                    self._observe_delivered_target(s)
                elif s.phase=='RETRACTING' and s.last_feedback['departure_monitor']['status']=='POSE_REACHED':
                    self._finish_retraction(s)
                if s.last_feedback.get('arm_deadline_failure'):
                    self._waiting_main=True
                if s.phase=='DEPARTING' and session.monitor.reached:
                    self._waiting_main=True
                if s.phase=='WAIT_CONTINUATION_ROUTE' and s.departure_wait_deferred:
                    self._waiting_main=True
            if s.phase in ('ROUTE','OBSERVE') and s.route_start is not None:
                s.route_completed=s.sample['clock'][0]-s.route_start
                count=s.plan['metrics']['submissions']
                if s.route_completed==count:
                    s.stop_baseline=copy.deepcopy(s.sample)
                    self.event('m2_route_complete',robot_id=s.robot,task_id=s.binding.task_id,clock=list(s.sample['clock']),
                        metrics=planar.endpoint_metrics(s.route_baseline,s.sample,s.plan))
                    if s.requests_started==1:s.phase='OBSERVE'
                    else:s.needs_arm=True
                if s.requests_started==1 and s.route_completed==count+120:s.needs_arm=True
            self._cache_camera_context(s)
        self.protocol_callbacks+=1;self.last_observed_callback=self.protocol_callbacks
        self.last_accepted=dict(clock=self.clock());self.last_observed=copy.deepcopy(self.last_accepted)
        if self._business_started:
            if self.scenario is not None:
                self.event("m2_interval_phase",source_step=self.native_clock()[0],source_time=self.native_clock()[1],
                    robots={s.robot:dict(phase=interval_phases[s.robot],source_ref=s.source_ref,
                        **({'slot_phase':s.phase} if getattr(self,'lightweight',False) else {})) for s in self.slots})
            self.bridge.observe_interval(*self.native_clock(),{s.robot:s.source_ref for s in self.slots})
            if self.bridge.block_ready:self._waiting_main=True
        if any(s.needs_arm for s in self.slots):self._waiting_main=True
        if self.bridge is not None and not self._business_started and self.native_clock()[0]>=2:
            # First route compilation and its full evidence are CPU/main
            # service work, using THIS same fresh pair and existing Ak. Release
            # the callback before that work; first targets still bind this c2.
            self._waiting_main=True
        if not self._waiting_main and self.bridge is not None:self._dispatch()
        elif self.servo_team and self.bridge is None:
            # The first physical source precedes Authority construction and Claim.
            self._initial_effort_hold()

    def _new_binding(self,r,binding,proof):
        s=self.slots[r]
        require(s.binding is None and (s.session is None or s.session.pending is None),
            'New claim cannot replace own active request/pending feedback')
        self._scope(s,"idle",False)
        s.binding=binding;s.request=fixture.make_request(s.adapter.model,self.run_instance_id,r,binding.task_id,scenario=self.scenario)
        s.requests_started+=1;require(s.requests_started<=self._request_limit(r),'Per-robot scenario request allocation exceeded')
        if getattr(self,'route_admission',None) is not None:
            s.route_allocation_order=(s.sample['clock'][0],self.route_admission.proposal_order[r,binding.task_id])
        s.request_started=self._now();s.phase='CLAIMED';s.needs_arm=False
        self._scope(s,'request',True)
        s.completion_tail_started=None
        s.camera_on=s.camera_off=s.was_positioned=s.request_started_fsm=False
        s.graphics=None;s.post_outer=0;s.last_feedback=None

    def _observe_delivered_target(self,s):
        # Accumulate the original waypoint arrival window against observed poses, even when
        # the scanning posture already coincides with this Pair's departure target.
        if s.departure_goal_local is None:
            return
        sample=s.sample
        goal=sample['body_poses']['agv']@s.departure_goal_local
        p,a=pc.pose_error(pc.scanner_from_ee(sample['body_poses']['link_6']),goal)
        (s.departure_stable_start,s.departure_stable_count,_,s.departure_already_stable)=pc.stable_waypoint_sample(
            s.departure_stable_start,s.departure_stable_count,sample['clock'][1],True,p,a,
            float(np.max(np.abs(sample['dq']))))

    def _departure_record(self,s):
        return dict(task_id=s.delivery.binding.task_id,capture_id=s.delivery.binding.capture_id,
                    clock=list(s.sample['clock']),source_ref=copy.deepcopy(s.source_ref))

    @staticmethod
    def _confirmed_delivered_pair(s):
        record=getattr(s,'departure_confirmed',None)
        return bool(record and s.delivery is not None and record['capture_id']==s.delivery.binding.capture_id)

    def _finish_retraction(self,s):
        # Observe has consumed the prior command on this physics boundary. Transition
        # immediately to measured fixed-reference hold for the rest of this D12.
        check=scene.validate_slot_geometry(self.context['robots'][s.robot],s.sample,phase='TRANSPORT_JOINT_HOLD')
        require(check['status']=='PASS',str(check),'MOUNTED_GEOMETRY_FAILURE')
        record=self._departure_record(s)
        s.session.enter_idle(s.sample,context=self._capture_context(s.robot),source_ref=s.source_ref,
                             retirement_record=s.delivery.summary())
        s.departure_confirmed=record
        s.phase='IDLE_MAINTENANCE'
        self._scope(s,'idle',True)
        self.event('vnext_robot_ready',robot_id=s.robot,**record,feedback=s.last_feedback['departure_monitor'])

    @slot_failure_context
    def _preclaim_validate(self,r,task,sample,facts):
        s=self.slots[r]
        require(s.source_valid and s.sample is sample and (s.session is None or s.session.pending is None),
            'Preclaim must use own current validated sample with clear pending')
        if getattr(self.scenario,'route_planner',None):
            self.event('m2_preclaim_input',robot_id=r,task_id=task,clock=list(sample['clock']),
                       source_ref=s.source_ref,route_scope='current_source_after_binding_and_departure')
            return
        plan=planar.compile_trajectory(sample,profile=self.profile.CANDIDATE,robot_id=r,task_id=task,
            first_route=s.requests_started==0,scenario=self.scenario,**self._planning_arguments())
        require(plan['metrics']['submissions']<=(self.profile.LIMITS["carrier_targets_first_segment"] if s.requests_started==0 else self.profile.LIMITS["carrier_targets_second_segment"]),
            'Known next request carrier budget invalid')
        require(s.carrier_returns+plan['metrics']['submissions']<=self._carrier_limit(r),'Per-robot carrier allocation exhausted')
        self.event('m2_preclaim_input',robot_id=r,task_id=task,clock=list(sample['clock']),
            source_ref=s.source_ref,plan_metrics=plan['metrics'])

    def _begin_block(self):
        facts={}
        ready=None
        if getattr(self,'observation_vnext',False):
            ready=(self.bridge.current().lifecycle_state.robot_ready[0].tolist()
                   if self.bridge.initialized else self.initial_robot_ready())
        for s in self.slots:
            pending=s.session is not None and s.session.pending is not None
            can_offer_hold=s.source_valid and (ready is None or ready[s.robot])
            facts[s.robot]=dict(source_valid=s.source_valid,budget_ready=s.requests_started<self._request_limit(s.robot),
                pending_clear=not pending,motion_ready=can_offer_hold,hold_verified=can_offer_hold,
                boundary=dict(physics_step=s.sample['clock'][0],physics_time=s.sample['clock'][1]))
        try:
            return self.bridge.begin_block([s.sample for s in self.slots],facts)
        finally:
            if getattr(self,'route_admission',None) is not None:
                self.route_admission.clear_open()

    def _planning_arguments(self):
        policy=None if self.scenario is None else self.scenario.planning_policy
        if policy is None:return {}
        require(policy is self.profile.PLANNING_POLICY,'Runtime planning policy differs from explicit profile')
        return dict(planning_policy=policy)

    @staticmethod
    def _positioning_identity(slot):
        identity=getattr(slot.session.monitor,'contract_id',None)
        return {'positioning_contract':identity} if identity else {}

    @slot_failure_context
    def _begin_route(self,s):
        self.bridge.require_task_write(s.robot,s.binding,step=None if not self._business_started else self.native_clock()[0])
        if s.departure_wait_deferred:
            # Only a previously refused departure needs the stationary wait
            # handoff. Keep its live endpoint reference until this source qualifies.
            if not self._check_continuation_route_wait(s,allow_departure_hold=True):
                return
            if s.phase=='DEPARTING' and s.session.last_feedback['departure_monitor']['status']!='POSE_REACHED':
                return
            s.departure_wait_deferred=False
        spatial=getattr(self.bridge,'spatial_allocation',None)
        if s.requests_started==1 and spatial is not None:
            samples=[p.sample for p in self.slots]
            blockers=spatial.occupied_by(samples,s.robot,s.binding.task_id)
            if blockers:
                query=np.zeros(spatial.shape,dtype=bool)
                query[s.robot,s.binding.task_id]=True
                fixed=spatial.parked_base_blockers(samples,query)
                self._wait_first_route(s,blockers,'measured_station_occupancy',fixed.get((s.robot,s.binding.task_id),()))
                return
        routed=getattr(self.scenario,'route_planner',None) is not None
        extra={}
        if routed:
            if s.requests_started>1 and s.phase not in ('DEPARTING','WAIT_CONTINUATION_ROUTE'):
                check=scene.validate_slot_geometry(self.context['robots'][s.robot],s.sample,phase='TRANSPORT_JOINT_HOLD')
                if check['problems']==['original_envelope_not_contained'] and not MultiRobotRuntime._confirmed_delivered_pair(s):
                    require(self._handoff_active and s.delivery is not None,'Departure requires receipt handoff')
                    previous=s.session.task_id
                    s.session.begin_transport_hold(s.sample,request=s.request,context=self._capture_context(s.robot),
                        source_ref=s.source_ref,completion_record=s.delivery.summary(),route_targets=None)
                    waypoint=self.profile.departure_waypoints[f'r{s.robot}_t{previous}']
                    s.session.start_departure(s.sample,waypoint)
                    s.phase='DEPARTING'
                    self.event('m3n4_departure_start',robot_id=s.robot,from_task=previous,task_id=s.binding.task_id,
                        source_ref=s.source_ref,binding=s.binding.summary(),waypoint=waypoint,segment=s.session.segment.record(),
                        **MultiRobotRuntime._positioning_identity(s))
                    return
                require(check['status']=='PASS',str(check),'MOUNTED_GEOMETRY_FAILURE')
            from _cr12_point_to_point import peer_disks
            extra['peer_footprints']=peer_disks([v.sample for v in self.slots],s.robot)
        try:
            plan=planar.compile_trajectory(s.sample,profile=self.profile.CANDIDATE,robot_id=s.robot,task_id=s.binding.task_id,
                first_route=s.requests_started==1,scenario=self.scenario,**self._planning_arguments(),**extra)
        except ValueError as error:
            if not routed or not hasattr(error, 'route'):
                raise
            plan = self._blocked_route_candidate(s, error)
            if plan is None:
                return
        if routed:
            require(s.carrier_returns+plan['target_count']<=self._carrier_limit(s.robot),'Per-robot carrier allocation exhausted')
        if getattr(self,'route_admission',None) is not None:
            conflict=self.route_admission.launch(s,plan)
            if conflict is not None:
                if s.requests_started==1:
                    self._wait_first_route(s,[conflict['blocker']],conflict['reason'],())
                elif not self._wait_continuation_route(s,conflict):
                    return
                s.route_wait_inputs=self.route_admission.waiting_inputs(s)
                return
        if s.requests_started==1:
            require(s.previous is not None,'Fresh motion needs two adjacent original source samples')
            from _cr12_demo_spec import PROFILE as shared_demo_profile
            delayed=self._business_started and self.profile.CANDIDATE==shared_demo_profile
            admission_metadata={}
            if delayed:
                require(s.session is None and s.plan is None,'Delayed first route cannot replace a route/session')
                admission=planar.shared_first_route_admission_metrics(s.previous,s.sample,
                    previous_receipt=s.previous_receipt,current_receipt=s.receipt,plan=plan,team_origin=self.business_origin)
                admission_metadata=dict(admission_kind=planar.SHARED_FIRST_ROUTE_ADMISSION,team_origin=list(self.business_origin))
            else:
                admission=planar.admission_metrics(s.previous,s.sample,previous_receipt=s.previous_receipt,
                    current_receipt=s.receipt,plan=plan,startup_linear_budget=getattr(self.profile,'startup_linear_budget',None))
            require(admission['passed'],str(admission),'PLANAR_MOTION_START_ADMISSION_NOT_ESTABLISHED')
            receipt=self.event('task_station_planar_admission',robot_id=s.robot,evidence=admission,clock=list(s.sample['clock']),
                **admission_metadata)
            s.first_admission=dict(event='task_station_planar_admission',journal_sequence=receipt['last_sequence'])
        else:
            require(self._handoff_active and s.delivery is not None,'Continuation needs real same-boundary receipt handoff')
            departures=getattr(self.profile,'departure_waypoints',None)
            if departures is None:
                s.session.begin_transport_hold(s.sample,request=s.request,context=self._capture_context(s.robot),
                    source_ref=s.source_ref,completion_record=s.delivery.summary(),route_targets=plan['metrics']['submissions'])
            else:
                check=scene.validate_slot_geometry(self.context['robots'][s.robot],s.sample,phase='TRANSPORT_JOINT_HOLD')
                if s.phase=='WAIT_CONTINUATION_ROUTE':
                    self._check_continuation_route_wait(s)
                    s.session.admit_waiting_transport(s.sample,plan['metrics']['submissions'])
                elif s.phase=='DEPARTING':
                    require(check['status']=='PASS',str(check),'MOUNTED_GEOMETRY_FAILURE')
                    s.session.resume_transport(s.sample,plan['metrics']['submissions'])
                else:
                    previous=s.session.task_id
                    s.session.begin_transport_hold(s.sample,request=s.request,context=self._capture_context(s.robot),
                        source_ref=s.source_ref,completion_record=s.delivery.summary(),route_targets=plan['metrics']['submissions'])
                    if check['status']!='PASS':
                        require(not MultiRobotRuntime._confirmed_delivered_pair(s),str(check),'MOUNTED_GEOMETRY_FAILURE')
                        require(check['problems']==['original_envelope_not_contained'],str(check),'MOUNTED_GEOMETRY_FAILURE')
                        waypoint=departures[f'r{s.robot}_t{previous}']
                        s.session.start_departure(s.sample,waypoint)
                        s.phase='DEPARTING'
                        self.event('m3n4_departure_start',robot_id=s.robot,from_task=previous,task_id=s.binding.task_id,
                            source_ref=s.source_ref,binding=s.binding.summary(),waypoint=waypoint,segment=s.session.segment.record(),
                            **MultiRobotRuntime._positioning_identity(s))
                        return
        if 'carrier_input' in plan['metrics']:
            s.admitted_packets = plan['targets_xyzw']
        s.plan=plan;s.route_baseline=copy.deepcopy(s.sample);s.stop_baseline=None
        s.route_start=s.sample['clock'][0];s.route_submitted=s.route_completed=0;s.phase='ROUTE'
        s.first_route_wait=None
        s.continuation_wait=None
        s.route_wait_inputs=None
        receipt=self.event('m2_route_begin',robot_id=s.robot,task_id=s.binding.task_id,first_route=s.requests_started==1,
            clock=list(s.sample['clock']),request=s.request,plan=plan,source_ref=s.source_ref,
            **({'candidate_source':'START_OVERLAP_EGRESS','isolated_start_peer':plan['egress']['isolated_robot']}
               if 'egress' in plan else {}),
            **(admission_metadata if s.requests_started==1 else
               {'transport_admission':'measured_envelope'} if getattr(self.profile,'departure_waypoints',None) else {}))
        s.route_ref=dict(event='m2_route_begin',journal_sequence=receipt['last_sequence'],robot_id=s.robot,
            task_id=s.binding.task_id,clock=list(s.sample['clock']))

    @slot_failure_context
    def _begin_arm(self,s):
        require(self._handoff_active and s.needs_arm and s.source_valid,'Arm admission requires main same-boundary source')
        self.bridge.require_task_write(s.robot,s.binding,step=self.native_clock()[0])
        from _cr12_reselected_control import training_a2
        dynamic = training_a2(self.scenario)
        if not dynamic:
            self.camera_team.start_positioning(s.robot,self._now())
            s.request_started_fsm=True;s.request_arm_started=self._now()
        self._scope(s,"position",True)
        s.prediction=make_prediction_guard(s.adapter,self.context['robots'][s.robot],
            lambda row,r=s.robot:self.emit(dict(row,robot_id=r)))
        if s.session is None:
            s.adapter.begin_arm(s.sample,profile=self.profile.CANDIDATE,request=s.request,context=self._capture_context(s.robot),
                source_receipt=s.receipt,baseline_completed=self._initial_post,predicted_guard=s.prediction,
                source_ref=s.source_ref,first_arm_boundary=s.sample['clock'][0],scenario=self.scenario,standard_servo=self.servo_team is not None)
        else:s.session.retarget_positioning(s.sample,context=self._capture_context(s.robot),source_ref=s.source_ref)
        timing = None
        if dynamic:
            timing = self.camera_team.start_positioning(s.robot,self._now(),session=s.session)
            s.request_started_fsm=True;s.request_arm_started=self._now()
        s.needs_arm=False;s.phase='ARM'
        if self.observation_vnext:
            waypoint=self.profile.departure_waypoints[f'r{s.robot}_t{s.binding.task_id}']
            relative=s.adapter.model.forward(waypoint,np.eye(4))['link_6']
            s.departure_goal_local=pc.scanner_from_ee(relative)
            s.departure_stable_start=None
            s.departure_stable_count=0
            s.departure_already_stable=False
        self.event('m2_arm_started',robot_id=s.robot,task_id=s.binding.task_id,clock=list(s.sample['clock']),
            source_ref=s.source_ref,request=s.request,**({'camera_timing':timing} if dynamic else {}),
            actual_q=plain(s.sample['q']),actual_base=plain(s.sample['body_poses']['agv']),
            task_reference=s.session.segment.record() if hasattr(s.session.segment,'record') else None,
            **MultiRobotRuntime._positioning_identity(s))
        if self.tracking_diagnostic is not None:self.tracking_diagnostic.observe('ACTUAL_ARM_TAKEOVER',self,s)
        drive_switch = getattr(self.profile, 'apply_representative_drive', None)
        if drive_switch is not None:
            drive_switch(self, s)
        if self.servo_team:
            self.servo_team.read_parameters(s,'park_takeover')
        elif hasattr(self.profile, 'observe_c1'):
            self.profile.observe_c1(self, s, 'park_takeover')

    def _effort_geometry(self,proposals,carriers):
        from _cr12_formal_servo import projected_joint
        self._common_geometry([projected_joint(s.sample,getattr(self.profile,'servo_settings',{}).get('max_velocity_rad_s',.2)) for s in self.slots],carriers,kind='r4_predicted_geometry')
        self._common_geometry([p['q_ref'] for p in proposals],carriers,kind='r4_nominal_geometry')

    def _initial_effort_hold(self):
        proposals=[self.servo_team.prepare(s) for s in self.slots]
        self._effort_geometry(proposals,None)
        for s,cmd in zip(self.slots,proposals):
            self.servo_team.commit(s,cmd)
            s.commands_this_boundary=True

    @staticmethod
    def _parked_twist(twist, limits=planar.RESPONSE_LIMITS):
        return (np.linalg.norm(twist[:3]) <= limits['parking_linear_mps']
                and np.linalg.norm(twist[3:]) <= limits['parking_angular_rps'])

    @staticmethod
    def _parked_base_feedback(sample, *, agv_limits=planar.RESPONSE_LIMITS):
        # A stationary blocker used as evidence for a whole-team stop retains
        # the strict default. A waiting vehicle uses its operational AGV limit.
        return (MultiRobotRuntime._parked_twist(sample['carrier']['link_velocity_w'])
                and MultiRobotRuntime._parked_twist(sample['body_link_velocity_w'][0], agv_limits))

    def _check_stationary_route_wait(self,s):
        require(s.source_valid and s.previous is not None and s.session is None and s.plan is None
                and s.route_start is None and s.requests_started==1 and s.carrier_attempts==0,
                'Waiting requires a validated never-moved first transport')
        target=planar.mobile.se2_pose(*self.scenario.initial_station(s.robot))
        position,angle=pc.pose_error(s.sample['body_poses']['agv'],target)
        limits=planar.RESPONSE_LIMITS
        require(position<=limits['station_position_m'] and angle<=limits['station_rotation_rad'],
                'Waiting vehicle has left its admitted initial station')
        require(MultiRobotRuntime._parked_base_feedback(s.sample, agv_limits=planar.OPERATIONAL_AGV_PARKING_LIMITS),
                'First transport cannot wait on moving feedback')

    def _wait_first_route(self,s,blockers,reason,fixed):
        self._check_stationary_route_wait(s)
        previous=s.first_route_wait
        started=s.sample['clock'][0] if previous is None else previous['started']
        persistent=[] if previous is None else sorted(set(fixed).intersection(previous['rigid_blockers']))
        s.phase='WAIT_FIRST_ROUTE'
        s.first_route_wait=dict(started=started,reason=reason,blockers=list(blockers),
                                rigid_blockers=list(fixed),persistent_rigid_blockers=persistent)
        self.event('spatial_first_route_wait',robot_id=s.robot,clock=list(s.sample['clock']),
                   binding=s.binding.summary(),**s.first_route_wait)

    def _blocked_route_candidate(self, slot, error):
        route = error.route
        self.event('m2_route_unavailable', robot_id=slot.robot, task_id=slot.binding.task_id,
                   source_ref=slot.source_ref, binding=slot.binding.summary(), route=route)
        first = slot.requests_started == 1
        admission = getattr(self, 'route_admission', None)
        if (getattr(self.bridge, 'spatial_allocation', None) is None or (not first and admission is None)
                or route['selection'] not in ('start_blocked', 'goal_blocked') or route.get('blockers') != ['peer']):
            raise error
        point = np.asarray(route['start'] if route['selection'] == 'start_blocked' else route['goal'])[:2]
        peers = [peer.robot for peer in self.slots if peer.robot != slot.robot]
        gaps = [(peer, np.linalg.norm(point-disk[:2]), disk[2])
                for peer, disk in zip(peers, route['peer_disks'], strict=True)]
        blockers = [peer for peer, distance, radius in gaps if distance <= route['base_radius_m']+radius]
        if not blockers:
            raise error
        if first:
            fixed = [peer for peer, distance, _ in gaps if distance <= 2*route['base_radius_m']]
            self._wait_first_route(slot, blockers, route['selection'], fixed)
            return None
        first_attempt = (slot.phase=='DEPARTING' or
                         slot.phase=='CLAIMED' and MultiRobotRuntime._confirmed_delivered_pair(slot))
        if not self._wait_continuation_route(slot, dict(reason=route['selection'], blockers=blockers, route=route)):
            return None
        slot.route_wait_inputs = admission.waiting_inputs(slot)
        return admission.egress_candidate(slot, route, blockers, first_attempt=first_attempt)

    def _check_continuation_route_wait(self,s,*,allow_departure_hold=False):
        # The old route has parked. Its last packet and exact station checks
        # remain live in _source_checks until a new route is actually admitted.
        require(s.source_valid and s.session is not None and s.binding is not None
                and s.delivery is not None and s.requests_started>1 and s.plan is not None
                and s.route_submitted==s.plan['target_count'] and not s.camera_on
                and not s.request_started_fsm and s.session.pending is None and s.session.command is None,
                'Bound continuation wait requires completed transport and a clear stationary handoff')
        # Same measured joint-speed limit as check_arrived_hold at parked handoff.
        parked=self._parked_base_feedback(s.sample, agv_limits=planar.OPERATIONAL_AGV_PARKING_LIMITS)
        if allow_departure_hold:
            historical=(MultiRobotRuntime._confirmed_delivered_pair(s)
                        and s.phase in ('CLAIMED','WAIT_CONTINUATION_ROUTE'))
            require((historical or (s.phase=='DEPARTING' and s.session.segment_kind=='DEPARTURE'
                                    and s.session.task_id==s.binding.task_id))
                    and self._handoff_active and s.session.last_feedback['clock']==list(s.sample['clock'])==list(self.native_clock())
                    and s.session.feedback_count==s.session.commits,
                    'Departure hold requires its current settled feedback and binding')
        can_hold=(allow_departure_hold and not parked
                  and (s.session.last_committed or {}).get('mode')=='native_position_velocity'
                  and self._parked_twist(s.sample['carrier']['link_velocity_w'])
                  and np.isfinite(s.sample['body_link_velocity_w'][0]).all())
        require((parked or can_hold) and np.max(np.abs(s.sample['dq']))<=.01,
                'Continuation cannot wait on moving base or joint feedback')
        check=scene.validate_slot_geometry(self.context['robots'][s.robot],s.sample,phase='TRANSPORT_JOINT_HOLD')
        require(check['status']=='PASS',str(check),'MOUNTED_GEOMETRY_FAILURE')
        if s.phase=='WAIT_CONTINUATION_ROUTE':
            require(s.session.segment_kind=='ADMISSION_WAIT' and s.session.task_id==s.binding.task_id
                    and s.carrier_attempts==s.continuation_wait['carrier_attempts'],
                    'Bound stationary wait lost its original request or emitted a carrier command')
        return parked

    def _wait_continuation_route(self,s,witness):
        # A valid Force Drive departure already has a bounded endpoint hold.
        # Its pose monitor and original budgets keep running under _dispatch.
        departed=((s.phase=='DEPARTING' and s.session.monitor.reached)
                  or (s.phase=='CLAIMED' and MultiRobotRuntime._confirmed_delivered_pair(s)))
        allow_hold=(departed
                    and getattr(self.scenario,'departure_contract',None) and s.session.standard_servo
                    and not self._parked_base_feedback(s.sample, agv_limits=planar.OPERATIONAL_AGV_PARKING_LIMITS))
        parked=self._check_continuation_route_wait(s,allow_departure_hold=allow_hold)
        if not parked and s.phase=='DEPARTING':
            s.departure_wait_deferred=True
            return False
        if s.phase!='WAIT_CONTINUATION_ROUTE':
            require(self._handoff_active,'Continuation wait needs actual current-boundary handoff')
            if s.phase=='DEPARTING':
                s.session.resume_transport(s.sample,None)
            else:
                s.session.begin_transport_hold(s.sample,request=s.request,context=self._capture_context(s.robot),
                    source_ref=s.source_ref,completion_record=s.delivery.summary(),route_targets=None)
            s.session.start_transport_wait()
            s.continuation_wait=dict(started=s.sample['clock'][0],carrier_attempts=s.carrier_attempts,after_departure=departed)
            if not parked:
                s.departure_wait_deferred=True
            s.phase='WAIT_CONTINUATION_ROUTE'
        self.event('spatial_continuation_route_wait',robot_id=s.robot,clock=list(s.sample['clock']),
                   binding=s.binding.summary(),witness=witness,**s.continuation_wait)
        return parked

    def _check_wait_progress(self,s):
        # No failure on entry, on a moving peer, or when an idle Actor still
        # has a normal way to move (including a voluntary NO-CLAIM).
        if not self._handoff_active or s.sample['clock'][0]!=self.bridge._block_start:
            return
        if any(p.phase in ('RETRACTION_PENDING','RETRACTING') for p in self.slots):
            return
        # Every bound transport must still have a rigid witness from the
        # previous OPEN. A temporary obstruction in any row can release it.
        waiters=[p for p in self.slots if p.binding is not None]
        if any(p.phase!='WAIT_FIRST_ROUTE' or not p.first_route_wait['persistent_rigid_blockers'] for p in waiters):
            return
        witnesses={r for p in waiters for r in p.first_route_wait['persistent_rigid_blockers']}
        if any(not self.slots[r].source_valid or not MultiRobotRuntime._parked_base_feedback(self.slots[r].sample)
               for r in witnesses):
            return
        rows=self.bridge.decisions[-1]['spatial_allocation']['rows']
        if any(p.binding is None and rows[p.robot]['selectable_count'] for p in self.slots):
            return
        self.event('spatial_clearance_unavailable',clock=list(s.sample['clock']),
                   bound_requests=[dict(robot=p.robot,task=p.binding.task_id,
                                        blocking_robots=p.first_route_wait['persistent_rigid_blockers'])
                                   for p in waiters])
        raise ReferenceFailure('SPATIAL_CLEARANCE_UNAVAILABLE',
                               'First transport blocked by parked peer base without another selectable task or active mover')

    def _dispatch(self):
        self._guard()
        if self.bridge is None or self.bridge.finished:return
        observe_drive = getattr(self.profile, 'observe_representative_drive', None)
        if observe_drive is not None:
            observe_drive(self)
        require(not self.bridge.block_ready,'Full D12 must finalize before next target')
        starts=self.slots
        if getattr(self,'route_admission',None) is not None and any(s.phase in (
                'CLAIMED','WAIT_FIRST_ROUTE','WAIT_CONTINUATION_ROUTE','DEPARTING') for s in self.slots):
            # If previously sampled proposals change at launch, reconsider existing
            # bindings in claim time / original Resolver order, never by robot ID.
            starts=sorted(self.slots,key=lambda s:getattr(s,'route_allocation_order',(float('inf'),0)))
        if not self._business_started:
            if self.native_clock()[0]<2:return
            require(self.native_clock()[0]<=4,'Fresh source pair exceeded initialization budget')
            for s in starts:
                if s.binding is not None:self._begin_route(s)
            self.business_origin=self.native_clock();self._initial_post=self.business_origin[0]
            self.bridge.set_business_origin(*self.business_origin);self._business_started=True
        for s in starts:
            retry=(s.phase in ('WAIT_FIRST_ROUTE','WAIT_CONTINUATION_ROUTE') and self._handoff_active
                   and self.native_clock()[0]==self.bridge._block_start
                   and self.native_clock()[0]!=self._initial_post)
            if retry and getattr(s,'route_wait_inputs',None) is not None:
                retry=s.route_wait_inputs!=self.route_admission.waiting_inputs(s)
            if s.phase=='WAIT_CONTINUATION_ROUTE' and s.departure_wait_deferred and self._handoff_active:
                retry=True
            if s.phase=='CLAIMED' or retry or (s.phase=='DEPARTING' and s.session.monitor.reached):self._begin_route(s)
        for s in self.slots:
            if s.phase=='WAIT_FIRST_ROUTE':
                self._check_stationary_route_wait(s)
                self._check_wait_progress(s)
            elif s.phase=='WAIT_CONTINUATION_ROUTE':
                self._check_continuation_route_wait(s,allow_departure_hold=s.departure_wait_deferred)
        proposals=[None]*len(self.slots);carriers=[None]*len(self.slots);contexts={}
        for s in self.slots:
            r=s.robot
            require(not s.commands_this_boundary,'Team dispatch cannot write a slot twice at one boundary')
            if s.binding is not None:self.bridge.require_task_write(r,s.binding,step=self.native_clock()[0])
            elif s.phase=='RETRACTING':self.bridge.require_retraction_write(r,s.delivery,step=self.native_clock()[0])
            elif s.session is not None:self.bridge.require_idle(r,step=self.native_clock()[0])
            if s.phase=='ROUTE' and s.route_submitted<s.plan['metrics']['submissions']:
                carriers[r]=s.plan['C'][s.route_submitted]
            if self.servo_team:
                proposals[r]=self.servo_team.prepare(s)
            elif s.session is not None and s.session.phase not in ('STOPPED','REQUEST_COMPLETE'):
                contexts[r]=self._capture_context(r)
                proposals[r]=s.adapter.prepare_arm(s.sample,context=contexts[r],source_ref=s.source_ref,
                    predicted_guard=s.prediction)
                if self.tracking_diagnostic is not None:self.tracking_diagnostic.observe('PREPARED_NOT_COMMITTED',self,s,command=proposals[r])
        if self.servo_team:
            self._effort_geometry(proposals,carriers)
        else:
            self._common_geometry([None if p is None else p['proposal'].q for p in proposals],carriers)
        for s in self.slots:
            r=s.robot
            if self.servo_team:
                self.servo_team.commit(s,proposals[r])
            elif proposals[r] is not None:
                if hasattr(self.profile, 'observe_c1') and not s.session.commits:
                    self.profile.observe_c1(self, s, 'before_first_submit')
                s.last_transaction=s.adapter.submit_prepared_arm(proposals[r],s.sample,context=contexts[r],source_ref=s.source_ref)
                if self.tracking_diagnostic is not None:self.tracking_diagnostic.observe('POST_COMMIT_AFTER_ORIGINAL_TARGET_READBACK',self,s,transaction=s.last_transaction)
            if carriers[r] is not None:
                packets = s.plan['targets_xyzw']
                if getattr(s, 'admitted_packets', packets) is not packets:
                    raise ValueError('Carrier plan replaced its admitted packet matrix')
                target=np.array([packets[s.route_submitted]],dtype=np.float32)
                indices=np.array([0],dtype=np.uint32);target.setflags(write=False);indices.setflags(write=False)
                s.carrier_scope=dict(target=target,indices=indices,used=False,clock=self.native_clock(),
                    target_index=s.route_submitted,binding=s.binding,Ak=self.bridge._admission)
                try:s.adapter.submit_carrier_target(target,indices)
                finally:s.carrier_scope=None
                s.last_target=np.array(carriers[r],copy=True);s.route_submitted+=1
            s.commands_this_boundary=True

    @slot_failure_context
    def _carrier_submit(self,r,target,indices):
        self._guard();s=self.slots[r];cap=s.carrier_scope
        require(cap is not None and not cap['used'] and cap['target'] is target and cap['indices'] is indices
            and cap['clock']==self.native_clock() and cap['binding'] is s.binding and cap['Ak'] is self.bridge._admission,
            'Carrier submission lacks exact current task/view/scene capability')
        self.bridge.require_task_write(r,s.binding,step=self.native_clock()[0]);cap['used']=True
        require(s.carrier_attempts<self._carrier_limit(r) and self.target_attempts<self.profile.LIMITS['carrier_targets'],'Carrier budget exhausted')
        s.carrier_attempts+=1;self.target_attempts+=1
        evidence=dict(robot_id=r,task_id=s.binding.task_id,clock=list(self.native_clock()),target_index=cap['target_index'],
            target=target.tolist(),indices=indices.tolist(),source_ref=s.source_ref,binding=s.binding.summary(),
            carrier_view_id=hex(id(s.adapter.raw_carrier)),Ak_identity=id(cap['Ak']))
        s.carrier_target_packet=dict(target_index=cap['target_index'],target=target.tolist(),indices=indices.tolist())
        s.carrier_target_before_ref=s.carrier_target_return_ref=None
        before_receipt=self.event('m2_carrier_target_before',**evidence)
        s.carrier_target_before_ref=dict(event='m2_carrier_target_before',journal_sequence=before_receipt['last_sequence'],
            robot_id=r,task_id=s.binding.task_id,clock=list(evidence['clock']),target_index=cap['target_index'])
        try:
            result=s.adapter.raw_carrier.set_kinematic_targets(target,indices)
            require(result is not False,'Native carrier setter returned False','NATIVE_PHYSICS_ERROR')
            self._guard();s.carrier_returns+=1;self.target_returns+=1
            returned_receipt=self.event('m2_carrier_target_return',**evidence,returned=result)
            s.carrier_target_return_ref=dict(event='m2_carrier_target_return',journal_sequence=returned_receipt['last_sequence'],
                robot_id=r,task_id=s.binding.task_id,clock=list(evidence['clock']),target_index=cap['target_index'])
            return result
        except BaseException as error:
            self.event('m2_carrier_target_exception',**evidence,error=dict(type=type(error).__name__,message=str(error)))
            raise

    @slot_failure_context
    def _camera_tick(self,s):
        session=s.session;feedback=s.last_feedback
        if feedback is None or getattr(session,'segment_kind',None)=='DEPARTURE' or feedback['execution_phase'] in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):return
        if feedback.get('hold',{}).get('passed') is False:
            raise CaptureRequestError('CAPTURE_HOLD_LOST','Original actual positioning hold was lost')
        request=self.camera_team.requests[s.robot]
        # After actual OFF, only the physical session consumes the bounded D12 tail.
        if request.state in ('SUCCEEDED_OFF','FAILED_OFF'):return
        n=feedback['command_id']-session.segment_start_command_id
        position,angle=pc.pose_error(pc.scanner_from_ee(s.sample['body_poses']['link_6']),session.goal)
        monitor=feedback.get('monitor') or {}
        tick=dict(step=n,controlled_time_s=n*pc.DT,physics_time_s=s.sample['clock'][1],dq=s.sample['dq'].tolist(),
            pose_reached=bool(session.positioned and not s.was_positioned),sample=dict(target_position_error_m=position,
                target_orientation_error_rad=angle,stable_samples=monitor.get('stable_count',0),stable_span_s=monitor.get('stable_span_s',0.)))
        self.camera_team.observe_tick(s.robot,tick,updates_enabled=s.camera_on and not s.camera_off,now=self._now())
        if session.positioned and not s.was_positioned:
            if self.servo_team:
                self.servo_team.read_parameters(s,'pose_reached')
            elif hasattr(self.profile, 'observe_c1'):
                self.profile.observe_c1(self, s, 'pose_reached')
            self._scope(s,"position",False);self._scope(s,"capture",True)
            s.was_positioned=True
        self.event('m2_camera_tick',robot_id=s.robot,tick=tick,request_state=request.state,source_ref=s.source_ref)

    def _cache_camera_context(self,s):
        sample=s.sample
        state=dict(source_clock=list(sample['clock']),source_ref=copy.deepcopy(s.source_ref),identity=copy.deepcopy(sample['identity']),
            link6_world=plain(sample['body_poses']['link_6']),scanner_world=plain(pc.scanner_from_ee(sample['body_poses']['link_6'])),
            q=plain(sample['q']),dq=plain(sample['dq']),time_semantics='receive-time cached state; not an exact exposure pose',
            graphical_query=copy.deepcopy(s.graphics),robot_id=s.robot)
        if (getattr(self.scenario,'camera_mount_selection',None) is not None
                or getattr(self.scenario,'camera_optics_representation',None) is not None):
            state['camera_installation']=plain(self.camera_config.record())
            state['scenario_identity']=self.scenario.identity()
        if getattr(self.profile,'frame_pose_guard',None) and s.binding is not None:
            state['capture_id']=s.binding.capture_id
        if s.session is not None:state.update(controller_id=hex(id(s.session.controller)),generation=s.session.commits if self.servo_team else s.session.controller.generation,
            fixed_world_goal=plain(s.session.goal),feedback_command_id=None if s.last_feedback is None else s.last_feedback['command_id'])
        s.camera_context=state

    def prepare_camera(self,stage):
        from _cr12_camera_mount import resolve_scenario_mount,create_camera_only
        from _cr12_transport_envelope import DEFAULT_URDF
        from _cr12_multi_robot_camera import MultiRobotCameraTeam
        require(self.camera_team is None and threading.get_ident()==self._main_thread,'Camera prepare once on main thread')
        self.camera_config=resolve_scenario_mount(DEFAULT_URDF,self.scenario)
        measurement = getattr(self.profile, 'measurement_profile', None)
        if measurement is not None:
            from _cr12_scanner_measurement import configure
            self.camera_config = configure(self.camera_config, measurement)
        self.camera_installations=[create_camera_only(stage,c['info'],self.camera_config) for c in self.context['robots']]
        self.camera_team=MultiRobotCameraTeam.prepare({r:self.camera_installations[r]['camera_prim'] for r in self.robot_ids},
            context_providers={r:lambda r=r:copy.deepcopy(self.slots[r].camera_context or {'status':'NO_CURRENT_SOURCE'}) for r in self.robot_ids},
            emit=self.event,scenario=self.scenario)
        self.camera_team.lightweight=self.lightweight
        self.camera_team.team_graphics_limit=getattr(self.profile,'team_graphics_limit',4800)
        for robot,owner in self.camera_team.owners.items():
            owner.lightweight=self.lightweight
            if getattr(self.profile,'frame_pose_guard',None)=='owned_drawable_physical_hold_v1':
                require(self.profile.rgb_output=='owned_drawable_rgbd_v1' and self.profile.scan_contract=='rgbd_pointcloud_v1',
                    'Frame geometry requires owned drawable RGB-D')
                owner.frame_mount=(robot,self.camera_config.t_ec)
            owner.rgb_output=getattr(self.profile,'rgb_output',None)
            owner.scan_contract=getattr(self.profile,'scan_contract',None)
            owner.measurement_profile=measurement
        self.event('m2_camera_prepared',installations=self.camera_installations,configuration=self.camera_config.record(),
            **({'frame_pose_guard':self.profile.frame_pose_guard} if getattr(self.profile,'frame_pose_guard',None) else {}))

    def _idle_stamp(self):
        require(threading.get_ident()==self._main_thread,'Main-thread Camera service required')
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:return None
        stamp=self.clock()
        if stamp['pending'] or stamp['phase']!='OUTSIDE_STEP' or self._current is None or self._current['clock']!=stamp:return None
        return stamp

    @slot_failure_context
    def _graphics(self,s,stamp):
        from _cr12_camera_mount import actual_camera_pose,read_local_mount,read_optics
        owner=self.camera_team.owners[s.robot]
        require(s.graphics_queries<1200*self._request_limit(s.robot) and sum(v.graphics_queries for v in self.slots)<getattr(self.profile,'team_graphics_limit',4800),'Per-robot/team graphics query budget exhausted')
        s.graphics_queries+=1
        if getattr(self.profile,'publish_current_physics_to_usd',False):
            # Only publish the completed PhysX transforms. Keep mount/pose comparison
            # and the released-boundary clock before any task Camera ON.
            from omni.physx import get_physx_interface
            require(self._idle_stamp()==stamp,'Physics publication requires current idle graphics service')
            get_physx_interface().update_transformations(False,True,False,False)
            require(self._idle_stamp()==stamp,'Physics clock changed while publishing current rigid transforms')
            self.event('m3n4_physics_transforms_published',robot_id=s.robot,source_ref=s.source_ref,clock=stamp)
        query=dict(pose=actual_camera_pose(owner.camera,s.sample['body_poses']['link_6'],self.camera_config,
            clock=s.sample['clock'],phase=s.session.phase,publication_mode='engine_published',
            expected_camera_prim_path=owner.camera_prim_path,require_match=False),
            local_mount=read_local_mount(owner.camera,self.camera_config),optics=read_optics(owner.camera,self.camera_config),
            device=owner.device_identity())
        if getattr(self.scenario,'camera_mount_selection',None) is not None:
            from _cr12_central_camera_check import scene_readback
            if not hasattr(self,'_central_scene_readbacks'):self._central_scene_readbacks={}
            key=s.binding.capture_id
            if key not in self._central_scene_readbacks:
                self._central_scene_readbacks[key]=dict(scene_readback(owner.camera,s.binding.task_id),
                    source_clock=list(s.sample['clock']),capture_id=key,robot_id=s.robot)
            query['central_camera_check']=copy.deepcopy(self._central_scene_readbacks[key])
        after=self._idle_stamp();evidence=dict(before=stamp,after=after,source_ref=s.source_ref,
            source_clock=list(s.sample['clock']),query=query,owner_active=False,boundary_current=stamp==after)
        self.event('m2_camera_graphics',robot_id=s.robot,evidence=evidence)
        if after!=stamp:return False
        require((query['pose'].get('pass') is True or getattr(owner,'frame_mount',None) is not None)
            and query['local_mount'].get('pass') is True,
            'Engine-published Camera pose or mount differs','GRAPHICS_MISMATCH')
        p,a=pc.pose_error(pc.scanner_from_ee(s.sample['body_poses']['link_6']),s.session.goal)
        check_arrived_hold(p,a,s.sample['dq']);s.graphics=evidence;self._cache_camera_context(s)
        return True

    def _physical_boundaries(self):
        result={}
        for s in self.slots:
            session=s.session;hold=None if session is None else session.last_hold
            holding=bool(hold and hold.get('passed') and hold.get('clock')==list(s.sample['clock']))
            # Before arm, stationary/transport continuation is healthy source, not arrival.
            moving_tail=s.phase=='RETRACTING'
            if s.binding is None:holding=bool(s.source_valid and s.phase not in ('RETRACTION_PENDING','RETRACTING'))
            result[s.robot]=dict(physics_step=s.sample['clock'][0],holding=holding,
                hold_basis='cancel_reference' if session is not None and session.phase=='CANCEL_HOLD' else 'scanner_task',
                continuous_hold=bool(holding and (session is None or session.hold_failure is None)
                    and (session is None or session.phase!='CANCEL_HOLD' or hold.get('continuous'))),
                native_valid=s.source_valid,joint_pending=bool(session and session.pending is not None),resource_healthy=s.source_valid)
            if self.observation_vnext:
                # This is the post-C physical fact. The receipt is issued later by the
                # same Authority transaction, before any unowned motion can be admitted.
                completing=s.binding is not None and session is not None and session.phase=='REQUEST_COMPLETE'
                skip=False
                if completing and s.departure_already_stable:
                    geometry=scene.validate_slot_geometry(self.context['robots'][s.robot],s.sample,phase='TRANSPORT_JOINT_HOLD')
                    skip=geometry['status']=='PASS'
                cancelled=(s.binding is not None and session is not None and session.phase=='CANCEL_HOLD'
                           and self.camera_team.requests[s.robot].state=='FAILED_OFF'
                           and result[s.robot]['continuous_hold'])
                pending=(completing and not skip) or moving_tail or s.phase=='RETRACTION_PENDING'
                ready=bool(skip or cancelled or (s.binding is None and not pending and s.source_valid
                           and (session is None or session.phase in ('IDLE_MAINTENANCE','REQUEST_COMPLETE','REQUEST_CANCELLED'))))
                held_after_tail=(s.binding is None and self._confirmed_delivered_pair(s))
                source_ok=bool((moving_tail or held_after_tail) and s.source_valid and session.pending is None
                               and session.command is None and session.commits==session.feedback_count and s.last_feedback
                               and s.last_feedback['clock']==list(s.sample['clock'])
                               and (s.last_feedback.get('departure_monitor') is not None
                                    or held_after_tail and s.last_feedback['execution_phase']=='IDLE_MAINTENANCE'))
                result[s.robot].update(robot_ready=ready,retraction_pending=bool(pending),
                    retraction_feedback_valid=bool(source_ok or skip))
                if moving_tail or held_after_tail:
                    result[s.robot]['control_segment_id']='departure:'+s.delivery.binding.capture_id
                if s.binding is None:
                    result[s.robot]['hold_basis']='retraction' if moving_tail else 'park'
        return result

    @slot_failure_context
    def _save_delivery(self,r,receipt):
        from PIL import Image
        from _cr12_multi_robot_bridge import plain as detached
        from _cr12_compact_closeout_io import atomic_compact_json
        s=self.slots[r];s.delivery=receipt
        if receipt.pending.outcome=='cancelled':
            return
        custody=receipt.pending.custody
        if getattr(self,'lightweight',False):
            from _cr12_rgbd_scan import validate_payload
            rgba=custody.rgba
            require(isinstance(rgba,np.ndarray) and rgba.dtype==np.uint8 and rgba.ndim==3
                    and rgba.shape[2]==4 and rgba.size>0,'Invalid delivered RGBA custody')
            metadata=detached(custody.metadata)
            if getattr(self.profile,'measurement_profile',None) or getattr(custody,'depth',None) is not None:
                validate_payload(dict(rgba=rgba,depth=custody.depth,xyz_world=custody.xyz_world),metadata)
            self.event('m2_scan_delivery',robot_id=r,task_id=receipt.binding.task_id,
                clock=list(s.sample['clock']),camera_ids=self.camera_team.ids[r],metadata=metadata,
                shape=list(rgba.shape),rgba_sha256=hashlib.sha256(rgba.tobytes()).hexdigest(),
                receipt=receipt.summary(),original_exported=False)
            self._check_task_wall(s)
            return
        relative=Path('capture')/self.camera_team.artifact_path(r);path=self.output_dir/relative
        metadata_path=path.with_name('metadata.json')
        rgba=custody.rgba
        try:
            require(not path.exists() and not metadata_path.exists(),'Artifact cannot overwrite prior evidence')
            path.parent.mkdir(parents=True,exist_ok=True)
            Image.fromarray(rgba,mode='RGBA').save(path)
            with Image.open(path) as image:decoded=np.asarray(image.convert('RGBA'))
            require(np.array_equal(decoded,rgba),'Saved RGBA differs from retained acquired pixels')
            if getattr(self.profile,'measurement_profile',None) and getattr(custody,'depth',None) is not None:
                from _cr12_rgbd_scan import export
                export(path.parent,dict(rgba=rgba,depth=custody.depth,xyz_world=custody.xyz_world,
                    metadata=detached(custody.metadata)))
            record=dict(robot_id=r,task_id=receipt.binding.task_id,path=str(path),relative_path=str(relative),
                file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),rgba_sha256=hashlib.sha256(rgba.tobytes()).hexdigest(),
                shape=list(rgba.shape),metadata=detached(custody.metadata),receipt=receipt.summary(),verified=True,
                metadata_path=str(metadata_path))
            atomic_compact_json(metadata_path,record)
            self.artifacts.append(record);self.camera_team.requests[r].record_artifact(str(path))
            self.event('m2_artifact_saved',**record)
            self._check_task_wall(s)
        except BaseException as error:
            self.camera_team.requests[r].record_artifact(error=error)
            self.event('m2_artifact_failure',robot_id=r,receipt=receipt.summary(),path=str(path),error=str(error));raise

    def _start_completion_tail(self,s,remaining):
        s.completion_tail_started=self._now()
        s.completion_tail_limit_s=10.
        if getattr(self.profile,'post_off_d12_budget',False):
            s.completion_tail_limit_s+=remaining*self.normal_watchdog_s

    def _check_task_wall(self,s):
        if s.binding is not None and not getattr(self.profile,'LIMITS',{}).get('soft_resource_wall'):
            require(self._now()-s.request_started<self.profile.TASK_EXECUTION_SECONDS[s.requests_started-1],
                'Per-robot task execution wall budget exhausted','BUDGET_OR_CLOSEOUT_FAILURE')
        if getattr(s,'completion_tail_started',None) is not None:
            require(self._now()-s.completion_tail_started<=getattr(s,'completion_tail_limit_s',10.),'Completion tail wall budget exhausted',
                'BUDGET_OR_CLOSEOUT_FAILURE')

    def _check_delivered_wall(self,started,completed):
        if completed and getattr(self.profile,'post_off_d12_budget',False):
            require(self._now()-started<=10.,'D12 delivery and retirement wall budget exhausted',
                    'BUDGET_OR_CLOSEOUT_FAILURE')
            for r in completed:self._check_task_wall(self.slots[r])

    @runtime_scope
    def run_legacy(self,demo,dt,original_dispatch):
        # The original owner remains the only callback dispatcher. This signal
        # merely lets a returned outer update wait for its durable release.
        self._camera_owner_idle.clear()
        previous=self._seq_last_exit
        callback_outer=self.current_boundary_handoff.outer
        if self.failed_closeout_enabled:
            self._failed_closeout_callback_depth+=1
        try:return super().run_legacy(demo,dt,original_dispatch)
        finally:
            try:
                if self._seq_owner is None and not self._seq_lock.locked() and not self._legacy_busy:
                    self._camera_owner_idle.set()
                if self._seq_last_exit!=previous:
                    self.current_boundary_handoff.publish_release(self._last_durable_callback_exit,callback_outer)
                else:self.current_boundary_handoff.wake()
            finally:
                if self.failed_closeout_enabled:
                    self._failed_closeout_callback_depth-=1;self._last_wrapper_exit_s=self._now()
                    self.current_boundary_handoff.wake()

    def _owner_wait_timeout(self):
        if self.failed_closeout_enabled:return self.normal_wait_budget()['timeout_s']
        before=self._now();stamp=self.clock();timeout=1.
        started=getattr(self,'original_play_started_at',None)
        if started is not None:timeout=min(timeout,max(0.,self.profile.LIMITS['playing_s']-(before-started)))
        if not self.camera_initialized and self.camera_initial_started is not None:
            timeout=min(timeout,max(0.,60.-(before-self.camera_initial_started)))
        for s in self.slots:
            if s.binding is not None and s.request_started is not None:
                timeout=min(timeout,max(0.,self.profile.TASK_EXECUTION_SECONDS[s.requests_started-1]-(before-s.request_started)))
            tail=getattr(s,'completion_tail_started',None)
            if tail is not None:timeout=min(timeout,max(0.,getattr(s,'completion_tail_limit_s',10.)-(before-tail)))
            request=None if self.camera_team is None else self.camera_team.requests.get(s.robot)
            if request is not None:
                boundary=request.close_boundary or request.capture_boundary
                if boundary is not None:
                    limit=30. if request.close_boundary is not None else 60.
                    timeout=min(timeout,max(0.,limit-(before-boundary['wall_time'])))
        return timeout

    def _wait_for_original_owner(self):
        if self._seq_owner is None and not self._seq_lock.locked() and not self._legacy_busy:return
        before=self._now();stamp=self.clock();timeout=self._owner_wait_timeout()
        if getattr(self,'wait_policy',None)==closeout.W8_POLICY:
            deadline=self.current_boundary_handoff.deadline
            timeout=0. if deadline is None else min(timeout,max(0.,deadline-self._now()))
        released=self._camera_owner_idle.wait(timeout)
        elapsed=self._now()-before
        self.camera_owner_wait_count+=1;self.camera_owner_wait_seconds+=elapsed
        self.event('m2_camera_owner_wait',before_clock=stamp,after_clock=self.clock(),waited_seconds=elapsed,
            completion_signal=released,owner_absent=self._seq_owner is None,lock_locked=self._seq_lock.locked(),
            legacy_busy=self._legacy_busy)

    @runtime_scope
    def after_outer_update(self,outer):
        if outer==self._main_service_done_outer:return
        require(type(outer) is int and outer>=self._last_outer,'Original outer return must not go backwards')
        require(outer!=self._main_service_started_outer,'Partial or failed main service cannot be replayed')
        self._last_outer=outer
        if not self.camera_initialized and self.camera_initial_started is None:self.camera_initial_started=self._now()
        self._wait_for_original_owner()
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:return
        if self.first_failure is not None:
            if self.bridge is not None:self.bridge.fail(self.first_failure)
            return
        try:
            stamp=self._idle_stamp()
            if stamp is None:return
            self._main_service_started_outer=outer
            now=self._now()
            if not self.camera_initialized:
                camera_team_seconds=30.*len(self.robot_ids)
                if self.camera_initial_started is None:self.camera_initial_started=now
                self.camera_init_returns+=1
                require(self.camera_init_returns<=240 and now-self.camera_initial_started<camera_team_seconds,'Camera init budget exhausted')
                started=now;off=self.camera_team.initialize_off(self.sim_view,now=self._now,per_camera_seconds=30.)
                require(self._now()-started<camera_team_seconds and self._idle_stamp()==stamp,'Camera initialization crossed source/time boundary')
                self.camera_initialized=True;self.event('m2_camera_initialized_off',evidence=off,isolation=self.camera_team.isolation)
                if hasattr(self.profile,'warmup_natural_cameras'):
                    self.profile.warmup_natural_cameras(self)
                from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge
                model=self.context['robots'][0]['model']
                reach=float(sum(np.linalg.norm(v) for v in model.origins)
                    +np.linalg.norm(pc.scanner_from_ee(np.eye(4))[:3,3]))
                spatial_factory = getattr(self.profile, 'build_spatial_allocation', None)
                self.bridge=MultiRobotLifecycleBridge(run_instance_id=self.run_instance_id,problem_provider=lambda samples:fixture.assignment_problem(samples,scenario=self.scenario),
                    camera_team=self.camera_team,on_new_binding=self._new_binding,camera_config=self.camera_config,
                    spatial_allocation=spatial_factory(self.context) if spatial_factory is not None else None,
                    arm_reach_m=reach,emit=self.event,
                    preclaim_validator=self._preclaim_validate,scenario=self.scenario,
                    proposal_method=getattr(self.profile,"METHOD","nearest"),
                    initial_task_ids=getattr(self.profile,'settings',{}).get('initial_task_ids'),
                    followup_task_ids=getattr(self.profile,'settings',{}).get('followup_task_ids'),solver_seed=getattr(self.profile,"SOLVER_SEED",None),
                    business_interval_limit=self.profile.BUSINESS_INTERVAL_LIMIT if self.scenario is not None else None,
                    learning=self.learning,frozen_policy=self.frozen_policy,
                    episode_horizon=getattr(self.profile, 'training_horizon', None),
                    **({'execution_context':self} if self.observation_vnext else {}),
                    nearest_reward_path=None if getattr(self.profile,'park_after_delivery',None) else self.nearest_reward_path)
                self.bridge.lightweight=self.lightweight
                if self.bridge.spatial_allocation is not None and getattr(self.scenario,'route_planner',None):
                    from _cr12_route_admission import TeamRouteAdmission
                    self.route_admission=TeamRouteAdmission(self)
                    self.bridge.route_proposal_conflict=self.route_admission.proposal
                if getattr(self.profile,'park_after_delivery',None):
                    self.profile.initial_open(self)
                if getattr(self.profile, 'training_horizon', None) is not None:
                    from _cr12_bounded_continuous_training import BoundedTrainingEpisode
                    self.bounded_episode = BoundedTrainingEpisode(
                        self.bridge, capacity=self.profile.training_capacity, taskset_id=getattr(self.profile, "training_taskset_id", self.scenario.file_sha256),
                        samples=[s.sample for s in self.slots])
                    self.event('bounded_initial_state', namespace=self.run_instance_id, stage=self.identity,
                               clock=self.clock(), sources=[s.source_ref for s in self.slots],
                               scenario=self.scenario.identity(), horizon=self.bridge.business_interval_limit)
                    self.bounded_parked = True
                    self._main_service_done_outer = outer
                    return
                if self.scenario is not None:
                    from _cr12_shared_evaluation_provider import VERSION as PROVIDER_VERSION
                    from _cr12_shared_evaluation import SCHEMA as METRIC_SCHEMA
                    execution_identity={} if self.scenario.planning_policy is None else dict(
                        execution_profile=self.profile.CANDIDATE,planning_policy=self.scenario.planning_policy.identity(),
                        metric_schema=METRIC_SCHEMA['schema'])
                    if self.wait_policy is not None:execution_identity.update(
                        wait_policy=self.wait_policy,normal_watchdog_s=self.normal_watchdog_s)
                    self.event("m2_evaluation_configuration",configuration=dict(scenario=self.scenario.identity(),
                        method=self.profile.METHOD,provider_version=('external_initial_assignment_v1' if self.bridge.initial_task_ids is not None else 'layout_b_bounded_probe_v1' if self.bridge.probe_collection is not None else self.frozen_policy.identity()['provider'] if self.frozen_policy is not None else PROVIDER_VERSION if self.learning is None else 'canonical_event_actor_collection'),solver_seed=self.profile.SOLVER_SEED,
                        instance_seed=self.profile.INSTANCE_SEED,physics_dt=self.profile.H,logical_business_dt=1./120.,
                        business_interval_limit=self.profile.BUSINESS_INTERVAL_LIMIT,evaluation_horizon_s=self.profile.EVALUATION_HORIZON_S,
                        run_instance_id=self.run_instance_id,episode_generation=0,
                        source_version=getattr(self,'source_version',None),**execution_identity,
                        **({} if self.frozen_policy is None else self.frozen_policy.identity_record)))
                self._begin_block()
            for s in self.slots:
                self._check_task_wall(s)
                session=s.session
                if session is not None and s.binding is not None and session.phase=='CANCEL_HOLD' and not s.camera_off:
                    self.camera_team.cancel_before_on(s.robot,self._now())
                    s.camera_off=True
                    self._scope(s,'position',False)
                    self._scope(s,'off',True)
                if session is None or s.binding is None or not s.was_positioned:continue
                s.post_outer+=1;require(s.post_outer<=1200,'Per-request post-positioning outer budget exhausted')
                request=self.camera_team.requests[s.robot]
                if not s.camera_off:
                    if not self._graphics(s,stamp):continue
                    now=self._now()
                    if not s.camera_on:
                        self.camera_team.begin_capture(s.robot,now);s.camera_on=True
                    if not request.acquired:
                        custody=self.camera_team.accept_snapshot(s.robot,now=now)
                        if custody is not None:
                            self._scope(s,"capture",False);self._scope(s,"off",True)
                            s.camera_off=True
                            self.camera_team.request_off(s.robot,now,business_off=getattr(self.profile,'off_policy',None)=='accepted_window_v1')
                            session.request_hold_off()
            self.camera_team.observe_outer(outer,self._now())
            for s in self.slots:
                if s.binding is None or s.session is None or not s.camera_off:continue
                request=self.camera_team.requests[s.robot];session=s.session
                if session.phase=='CANCEL_HOLD' and request.failure and request.failure['category']=='CANCELLED':
                    if (request.state=='FAILED_OFF' and session.last_hold and session.last_hold.get('continuous')
                            and s.completion_tail_started is None):
                        self._scope(s,'off',False)
                        self._scope(s,'completion_tail',True)
                        remaining=12-len(self.bridge._intervals)
                        self._start_completion_tail(s,remaining)
                        self.event('m2_cancel_tail',robot_id=s.robot,clock=list(s.sample['clock']),remaining_intervals=remaining)
                    continue
                if request.failure is not None:raise CaptureRequestError(request.failure['category'],request.failure['message'])
                if request.state=='SUCCEEDED_OFF' and session.completion_feedback_command_id is None:
                    self._scope(s,"off",False);self._scope(s,"completion_tail",True)
                    remaining=12-len(self.bridge._intervals)
                    self._start_completion_tail(s,remaining)
                    # At a full block this is zero, not an added FINAL1.
                    session.request_completion_block_hold(session.feedback_count+remaining)
                    self.event('m2_completion_tail',robot_id=s.robot,clock=list(s.sample['clock']),remaining_intervals=remaining,
                        final_command_id=session.completion_feedback_command_id)
            completed=[]
            if self.bridge.block_ready:
                settlement_started=self._now()
                for s in self.slots:self._check_task_wall(s)
                for s in self.slots:
                    if s.binding is not None and s.session is not None and s.session.phase=='STOPPED':
                        s.session.complete_request();completed.append(s.robot)
                physical=self._physical_boundaries()
                cancelled={s.robot:s.session.deadline_failure for s in self.slots
                    if s.binding is not None and s.session is not None and s.session.phase=='CANCEL_HOLD'
                    and self.camera_team.requests[s.robot].state=='FAILED_OFF' and physical[s.robot]['continuous_hold']}
                row=self.bridge.finish_block([s.sample for s in self.slots],physical,complete=completed,
                    cancelled=cancelled,on_delivery=self._save_delivery)
                self._check_delivered_wall(settlement_started,[*completed,*cancelled])
                for r in cancelled:
                    s=self.slots[r]
                    s.task_history.append(dict(task_id=s.binding.task_id,outcome='cancelled',receipt=s.delivery.summary()))
                    s.session.phase=s.phase='REQUEST_CANCELLED'
                    s.binding=None
                    self._scope(s,'completion_tail',False)
                    s.completion_tail_started=None
                    self._scope(s,'request',False)
                for r in completed:
                    s=self.slots[r];s.task_history.append(dict(task_id=s.binding.task_id,completion_clock=list(s.sample['clock']),
                        route_targets=s.route_submitted,commands=s.session.feedback_count-s.session.task_start_command_id))
                    self._scope(s,"completion_tail",False);self._scope(s,"request",False)
                    s.completion_tail_started=None
                    s.binding=None;s.phase='REQUEST_COMPLETE'
                    if self.observation_vnext:
                        s.departure_confirmed=None
                        if physical[r]['retraction_pending']:
                            s.phase='RETRACTION_PENDING'
                        else:
                            s.departure_confirmed=self._departure_record(s)
                            self.event('vnext_robot_ready',robot_id=r,**s.departure_confirmed,
                                stable_samples=s.departure_stable_count,already_at_departure=True)
                self.event('m2_evidence_checkpoint',raw_evidence_ref=copy.deepcopy(self._raw_prefix),block_index=row['block_index'])
                representative = getattr(self.profile, 'park_after_delivery', None)
                if (getattr(self, 'bounded_episode', None) is not None
                        or (representative is not None and representative(self, row))):
                    self.bounded_parked = True
                    self._main_service_done_outer = outer
                    return
                if self.bridge.administrative_horizon is not None:
                    # Completed TIME_LIMIT collection, not task success/failure.
                    # Existing App stop/cleanup owns device teardown; retained
                    # lifecycle bindings are not released by this boundary.
                    if self.learning is not None:
                        self.learning.end_collection()
                        self.learning.state.update(status='HORIZON_COLLECTED_NO_UPDATE',
                            horizon=self.bridge.administrative_horizon)
                        self.learning.persist()
                    self.event('m2_horizon_collection_closed', **self.bridge.administrative_horizon)
                    self.seal()
                    return
                if self.bridge.finished:
                    require(all(s.session is None or (s.session.pending is None and s.session.command is None)
                                for s in self.slots),'Final peer still has pending command')
                    if self.scenario is not None:
                        for s in self.slots:
                            self._scope(s,'idle',False)
                            if s.session is not None:
                                s.session.stop()
                        # Main service has released the callback owner here.
                        # Report its already-copied common source boundary;
                        # this event must not acquire a native-read capability.
                        self.event('m2_team_writes_closed',clock=list(self.slots[0].sample['clock']),
                            robots=[dict(robot_id=s.robot,pending=None if s.session is None else s.session.pending,
                                phase=s.phase if s.session is None else s.session.phase,
                                final_feedback=None if s.session is None else s.session.last_feedback) for s in self.slots])
                    with self.same_boundary_owner():
                        self.execution_endpoint_state_evidence=self._endpoint('execution_endpoint',self._current)
                    self._endpoint_checked=True;self._complete=True
                    if self.learning is None:self.seal()
                    else:self._learning_update_pending=True
                    return
                self._begin_block()
            self._dispatch_waiting()
            self._main_service_done_outer=outer
        except BaseException as error:
            if self.bridge is not None:self.bridge.fail(error)
            self.main_failures.append(dict(type=type(error).__name__,message=str(error),clock=self.clock()))
            self.fail(error,where='m2_main_service')

    def _dispatch_waiting(self):
        if self._waiting_main:
            with self.same_boundary_owner():
                for s in self.slots:
                    if s.phase=='RETRACTION_PENDING':
                        task=s.delivery.binding.task_id
                        self.bridge.require_retraction_write(s.robot,s.delivery,step=s.sample['clock'][0])
                        waypoint=self.profile.departure_waypoints[f'r{s.robot}_t{task}']
                        s.session.start_delivered_departure(s.sample,waypoint,context=self._capture_context(s.robot),
                            source_ref=s.source_ref,receipt=s.delivery)
                        s.phase='RETRACTING'
                        self.event('vnext_retraction_start',robot_id=s.robot,task_id=task,capture_id=s.delivery.binding.capture_id,
                                   source_ref=s.source_ref,clock=list(s.sample['clock']),segment=s.session.segment.record())
                    elif s.binding is None and s.session is not None and s.session.phase in ('REQUEST_COMPLETE','REQUEST_CANCELLED'):
                        s.session.enter_idle(s.sample,context=self._capture_context(s.robot),source_ref=s.source_ref,
                            retirement_record=s.delivery.summary());s.phase='IDLE_MAINTENANCE'
                        self._scope(s,'idle',True)
                    if s.needs_arm:self._begin_arm(s)
                self._waiting_main=False;self._dispatch()

    def _check_unserved_clearance(self, episode):
        bridge = episode.bridge
        spatial = bridge.spatial_allocation
        if spatial is None or not bridge.decisions:
            return
        previous = bridge.decisions[-1].get('spatial_allocation')
        if not previous or not previous['needs_clearance']:
            return
        decision = episode.current.actual_decision
        base = decision.base_eligibility[0]
        if decision.decision_valid_mask.any() or not base.any():
            return
        # Reached a second real OPEN after a complete idle D12. A moving
        # arm, an accepted request or a naturally departing peer can still
        # change occupancy. Only idle carriers with no movement authority
        # can establish this particular missing-capability condition.
        for s in self.slots:
            if (not s.source_valid or s.binding is not None or s.needs_arm or
                    s.phase not in ('INITIAL_AUTHORED', 'IDLE_MAINTENANCE') or
                    not MultiRobotRuntime._parked_base_feedback(s.sample)):
                return
        blockers = spatial.parked_base_blockers([s.sample for s in self.slots], base.cpu().numpy())
        demand = base.nonzero().tolist()
        if not all(blockers.get((r,t)) for r,t in demand):
            return
        requests = [dict(robot=r, task=t, blocking_robots=list(blockers[r,t])) for r,t in demand]
        self.event('spatial_clearance_unavailable', previous_open_step=previous['source_step'],
                   clock=self.native_clock(), unmet_requests=requests)
        raise ReferenceFailure('SPATIAL_CLEARANCE_UNAVAILABLE',
                               'Parked peer bases block all remaining eligible assignments. '
                               'No active transport or independent clearance writer is available.')

    def open_bounded_d12(self, episode):
        gate = self.current_boundary_handoff
        if (episode is not self.bounded_episode or not self.bounded_parked or self.bridge.finished
                or gate.active or gate.permit or gate.stopped() or self._idle_stamp() != gate.serviced_clock):
            raise RuntimeError('Bounded OPEN requires the retained native decision boundary')
        self._check_unserved_clearance(episode)
        self._begin_block()
        self._dispatch_waiting()
        self.bounded_parked = False
        gate.permit = True

    def close_camera(self,*,cleanup_context=None):
        if self.camera_release_attempted:return self.camera_release_result
        if self.failed_closeout_enabled:
            qualification=self.cleanup_context_eligible(cleanup_context)
            consumer=dict(consumer='CAMERA_SDK_RELEASE',
                eligibility_source='UNCHANGED_ORIGINAL_MAIN_CLEANUP_CONTEXT_GATE',
                project_owner_idle=self.failed_closeout_owner_idle(),
                sdk_dispatch_exit='UNKNOWN_BEYOND_ORIGINAL_CALL_CONTEXT',
                local_gate_used_as_sdk_exit_proof=False)
            if not qualification['eligible'] or self.camera_team is None:
                self.camera_release_result=dict(status='NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE',
                    reason='NO_CAMERA_TEAM' if self.camera_team is None else 'ORIGINAL_MAIN_CLEANUP_CONTEXT_REQUIRED',
                    clock=self.failed_closeout_clock_copy())
                self.camera_release_closeout=dict(actual_attempted=False,qualification=qualification,
                    consumer_qualification=consumer,observed_at_s=self._now())
                self._closeout_record('m2_camera_release_not_executed',evidence=self.camera_release_result,
                    **self.camera_release_closeout)
                return copy.deepcopy(self.camera_release_result)
            self.camera_release_attempted=True
            self.camera_release_result=dict(status='ATTEMPT_STARTED_RESULT_UNKNOWN')
            self.camera_release_closeout=dict(actual_attempted=True,qualification=qualification,
                consumer_qualification=consumer,attempted_at_s=self._now())
            try:
                self.camera_release_result=self.camera_team.release()
                self.camera_release_closeout.update(outcome='RETURNED',returned_at_s=self._now())
            except BaseException as error:
                self.camera_release_result=dict(status='RAISED_AFTER_ATTEMPT',error=dict(type=type(error).__name__,message=str(error)))
                self.camera_release_closeout.update(outcome='RAISED_AFTER_ATTEMPT',returned_at_s=self._now())
                self.secondary_errors.append(dict(where='m2_camera_release',type=type(error).__name__,message=str(error)))
            self._closeout_record('m2_camera_released',evidence=self.camera_release_result,**self.camera_release_closeout)
            return copy.deepcopy(self.camera_release_result)
        self.camera_release_attempted=True
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:
            self.camera_release_result=dict(status='NOT_EXECUTED_OWNER_NOT_RELEASED',clock=self.clock())
            self.event('m2_camera_release_not_executed',evidence=self.camera_release_result)
            return self.camera_release_result
        if self.camera_team is not None:
            self.camera_release_result=self.camera_team.release()
            self.event('m2_camera_released',evidence=self.camera_release_result)
        return self.camera_release_result

    def complete_pending_learning(self, *, entry_update_active):
        """Original main-loop boundary, after terminal W5 service/owner release."""
        if not self._learning_update_pending:return
        self._learning_update_pending=False
        before=self._idle_stamp()
        def check():
            require(not entry_update_active and threading.get_ident()==self._main_thread
                and not self.current_boundary_handoff.active and self._complete
                and self.first_failure is None and before is not None and self._idle_stamp()==before,
                'Reviewed shared update must stay outside handoff/physics at the retained terminal boundary')
        try:
            check()
            self.learning.state['update_boundary_before']=copy.deepcopy(before)
            self.learning.update_once(boundary_check=check)
            self.learning.state['update_boundary_after']=copy.deepcopy(self._idle_stamp())
            self.learning.persist()
            self.event('m2_shared_learning_update_complete',counts=self.learning.binding.execution_counts,
                boundary_before=before,boundary_after=self._idle_stamp())
            self.seal()
        except BaseException as exc:
            self.learning.fail(exc)
            self.fail(exc,where='shared_learning_update')

    def seal(self):
        if self.failed_closeout_enabled and self.first_failure is not None:
            self._failed_closeout_seal_pending=True
            if self.failed_closeout_deadlines is None:self._refresh_failure_deadlines()
            self._note_failed_stop_intent()
            return
        if self._stop_intent_evidence is None:
            self._stop_intent_evidence=dict(reason='m2_complete_or_failure',clock=self.clock())
            if self.failed_closeout_enabled:
                origin=self._now();earlier=self._failed_closeout_budget['earlier_closing_started_s']
                origin=min(origin,earlier) if earlier is not None else origin
                self._failed_closeout_budget['earlier_closing_started_s']=origin
                self._stop_intent_evidence.update(closing_origin_s=origin,closeout_contract=self.closeout_contract)
            self._queue_stop('m2_complete_or_failure')
            try:self._stop_intent_hook('m2_complete_or_failure',clock=self.clock(),target_gate_closed=True,
                **({'retain_app':True} if getattr(self,'retaining_app_for_next_episode',False) else {}),
                **(dict(closeout_contract=self.closeout_contract,closing_origin_s=origin) if self.failed_closeout_enabled else {}))
            except BaseException as error:self.secondary_errors.append(dict(where='m2_stop_intent',message=str(error)))
        return SequentialLegacyRuntime.seal(self)

    def summary(self):
        value=SequentialLegacyRuntime.summary(self)
        if self.tracking_diagnostic is not None:value['tracking_diagnostic']=self.tracking_diagnostic.summary()
        if getattr(self,'scenario_reuse',None) is not None:value['frozen_scenario_reuse']=self.scenario_reuse.summary()
        value['root_linear_fd_diagnostics']=self.root_linear_fd_summary.result()
        from _cr12_demo_fd_diagnostic import angular_enabled
        if angular_enabled(self.root_linear_fd_revision):
            value['root_fd_diagnostic_scope']='local source checks passed; may precede team receipt or refusal'
            value['root_fd_final_receipt_diagnostics']=self.root_fd_receipt_summary.result()
        complete=bool(self._complete and self.bridge is not None and self.bridge.finished and self.first_failure is None)
        slots=[]
        for s in self.slots:
            slots.append(dict(robot_id=s.robot,phase=s.phase,requests_started=s.requests_started,
                phase_intervals=dict(s.phase_intervals),carrier_attempts=s.carrier_attempts,carrier_returns=s.carrier_returns,
                route_submitted=s.route_submitted,route_completed=s.route_completed,source_valid=s.source_valid,
                current_clock=None if s.sample is None else list(s.sample['clock']),task_history=s.task_history,
                adapter=None if s.adapter is None else s.adapter.summary(compact=True),
                session=None if s.session is None else s.session.summary(),graphics_queries=s.graphics_queries,
                acceleration_events=s.acceleration_events))
        business=None if self.bridge is None else self.bridge.summary()
        if self.lightweight and business is not None:
            from _cr12_lightweight_recording import business_summary
            business=business_summary(business)
        # The shared entry consumes the legacy flat counter. Keep the M2
        # canonical counters nested and project only its compatibility view.
        lifecycle_business=None if business is None else dict(business,
            blocks_completed=business['counts']['blocks_completed'])
        guard=value['sequential_guard']
        guard['complete']=bool(complete and self._seq_entries==self._seq_exits==self._seq_last_exit==self.protocol_callbacks
            and self._seq_owner is None and not self._seq_lock.locked() and not self._legacy_busy
            and not guard['deferred_failures_pending'] and not guard['rejections'] and not guard['exit_recording_errors']
            and self._seq_stop_sent and self._seq_stop_returned)
        value.update(case_id=self.profile.CASE,profile=self.profile.CANDIDATE,status=self.profile.PASS if complete else self.profile.PARTIAL if self.team else self.profile.NOT_ESTABLISHED,
            probe_evidence_complete=complete,phase_contract_observed=complete,raw_evidence_ref=copy.deepcopy(self._raw_prefix),
            sequential_contract_complete=guard['complete'],
            compact_evidence=True,multi_robot=dict(scenario=None if self.scenario is None else self.scenario.identity(),slots=slots,common_source_boundaries=0 if self.team is None else self.team.boundaries,
                common_scene_updates=0 if self.team is None else self.team.scene_updates,common_candidates=self.common_candidates,
                business=business,artifacts=copy.deepcopy(self.artifacts),camera_release=self.camera_release_result),
            lifecycle_reconnection=dict(business=lifecycle_business),main_failures=self.main_failures,
            stop_intent=self._stop_intent_evidence,physical_stop='STOP_UNCONFIRMED')
        if self.lightweight:
            value.pop('raw_evidence_ref',None)
            value.update(recording_mode='lightweight',probe_evidence_complete=False,
                         experiment_prefix=self._raw_prefix)
        if self.failed_closeout_enabled:
            gate=self.current_boundary_handoff
            released=gate.release
            release_timing=None if released is None else {key:copy.deepcopy(released[key]) for key in
                ('clock','accepted_sequence','owner_token','durable_prefix','memory_event','experiment_prefix','writer_returned_at_s',
                 'callback_outer_id','callback_timing','shared_writer_counters','release_record_started_at_s',
                 'release_record_returned_at_s','release_memory_published_at_s','release_shared_writer_counters')
                if key in released}
            value['closeout_contract']=self.closeout_contract
            if self.wait_policy is not None:value.update(wait_policy=self.wait_policy,normal_watchdog_s=self.normal_watchdog_s)
            value['failed_closeout']=dict(failure_at_s=self.failure_at_s,deadlines=copy.deepcopy(self.failed_closeout_deadlines),
                snapshot=copy.deepcopy(self._failed_closeout_snapshot),partial=copy.deepcopy(self.failed_closeout_partial),
                last_normal_wait_budget=copy.deepcopy(self.last_normal_wait_budget),
                callback_wrapper_depth=self._failed_closeout_callback_depth,
                source_stopped_callback_depth=self._source_stopped_callback_depth,last_wrapper_exit_s=self._last_wrapper_exit_s,
                released_callback=release_timing,last_wait_diagnostic=copy.deepcopy(gate.last_wait_diagnostic),
                last_callback_timing=copy.deepcopy(self._last_callback_timing),continuation_allowed=self.first_failure is None)
        return value


def make_source_class(async_base,runtime=None,*,manager_provider=None):
    class FixedScaleCR12Demo(async_base):
        kit_settings={'/persistent/simulation/minFrameRate':120,'/physics/updateToUsd':True,'/physics/updateVelocitiesToUsd':False}
        def __init__(self):
            super().__init__(enable_tensor_api=True,enable_fabric=True)
            self.sim=self._movingRB=None;self._carriers=()
        def create(self,stage):
            from _cr12_sleep_off_override import capture_timing
            self._stage=stage;self.context=scene.author_mounted_scene(stage,scenario=runtime.scenario)
            records=scene.apply_sleep_off(stage,self.context,timing=capture_timing(runtime,self,phase='SOURCE_CREATE'))
            runtime.event('m2_sleep_off_authored',evidence=records)
        def on_tensor_start(self,tensor_api):
            self.sim=tensor_api.create_simulation_view('numpy');self.sim.set_subspace_roots('/')
            self._carriers=tuple(self.sim.create_rigid_body_view(fixture.paths(r,scenario=runtime.scenario)['carrier']) for r in runtime.robot_ids)
            self._movingRB=self._carriers[0]
        def on_physics_step(self,dt):
            raise RuntimeError('Only the unified M2 dispatcher may submit candidates')
        def on_shutdown(self):
            self._carriers=()
            if getattr(runtime, 'bounded_episode', None) is not None and not runtime.compact_exit:
                # Same-App Stage replacement. The original SDK shutdown restores
                # extension state after the old physics view has lost authority.
                if self.sim is not None and self.sim.is_valid:
                    self.sim.invalidate()
                runtime.native = runtime.sim_view = runtime.team = None
                for slot in runtime.slots:
                    slot.adapter = None
            if getattr(runtime,'compact_exit',False) and runtime._stopped:
                from _cr12_compact_closeout_io import private_source_shutdown
                if manager_provider is None:
                    import omni.kit.app
                    manager=omni.kit.app.get_app().get_extension_manager()
                else:manager=manager_provider()
                self._compact_shutdown_result=private_source_shutdown(self,runtime,manager,runtime.lifecycle_mark)
                return self._compact_shutdown_result
            self._movingRB=self.sim=None
            return super().on_shutdown()
    return FixedScaleCR12Demo


def preplay_hook(stage,demo,runtime):
    from _cr12_mounted_drive_capture import capture_preplay_composed
    from _cr12_sleep_off_override import capture_timing
    context=dict(copy.deepcopy(runtime.identity),phase='STOPPED_PREPLAY',playing=False,play_generation=0)
    overlay = getattr(runtime.profile, 'apply_representative_stiffness', None)
    if hasattr(runtime.profile, 'apply_c1'):
        runtime.event('r4_preplay_standard_servo' if getattr(runtime.profile,'standard_servo',False) else 'm2_b_preplay_c1',
                      evidence=runtime.profile.apply_c1(stage, demo.context, runtime))
    if overlay is not None:
        runtime.event('r7_preplay_stiffness', evidence=overlay(stage, demo.context, runtime))
    snapshots=[capture_preplay_composed(stage,c['info'],context=context) for c in demo.context['robots']]
    runtime.set_preplay_evidence(demo.context,snapshots)
    verified=scene.verify_sleep_off(stage,demo.context,timing=capture_timing(runtime,demo,phase='PREPLAY_AFTER_CONFIGURATION'),
        phase='PREPLAY_AFTER_CONFIGURATION')
    runtime.event('m2_sleep_off_verified',evidence=verified);runtime.prepare_camera(stage)
    return dict(robots=snapshots,sleep_off=verified)


def nearest_reward_output(frozen, output_dir):
    enabled = frozen.get('nearest_reward_ledger', False)
    if type(enabled) is not bool:
        raise ValueError('nearest_reward_ledger must be a boolean')
    if not enabled:
        return None
    manifest = frozen.get('profile', {})
    from _cr12_shared_evaluation_provider import EXTERNAL_INITIAL
    external_surface=('surface_budget' in frozen and manifest.get('method')==EXTERNAL_INITIAL)
    if ('training' in frozen or (manifest.get('method') != 'nearest' and not external_surface) or manifest.get('shared_learning') is not None
            or manifest.get('shared_learned_eval') is not None or manifest.get('probe_only')):
        raise ValueError('nearest_reward_ledger requires an external nearest episode')
    return Path(output_dir) / 'nearest_reward.jsonl'


def run_multi_robot_baseline(args,frozen,recorder,app,resources,*,candidate_contract=profile,observation=None):
    from run_cr12_carrier_transfer import run_candidate, candidate_outer_steps
    retained=[]
    reward_path = nearest_reward_output(frozen, args.output_dir)
    def runtime_type(**kwargs):
        runtime=MultiRobotRuntime(**kwargs,output_dir=args.output_dir,evidence_prefix=resources['journal'].snapshot_prefix,
            stop_intent=recorder.note_stop_intent,lifecycle_mark=recorder.mark,candidate_contract=candidate_contract,
            nearest_reward_path=reward_path)
        from _cr12_lightweight_recording import selected
        runtime.lightweight=selected(frozen,candidate_contract)=='lightweight'
        if getattr(candidate_contract, 'training_horizon', None) is not None or 'representative' in frozen:
            runtime.run_instance_id = '_'.join(Path(args.output_dir).parts[-3:])
        if getattr(runtime.scenario,'layout_b_workpiece',False):
            from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
            from _cr12_shared_task_scenario import scenario_from_identity
            runtime.scenario_reuse=FrozenScenarioReuse.from_frozen(frozen,run_id=runtime.run_instance_id,role='NATIVE')
            with runtime.scenario_reuse.activate():
                static_scenario=scenario_from_identity(runtime.scenario.identity())
                # The physical identity excludes the surface input's monitor selection.
                # Warm and validate the static cache while retaining that execution choice.
                if getattr(runtime.scenario,'positioning_contract',None) is None:
                    runtime.scenario=static_scenario
            runtime.event('m2_static_scenario_reuse_initialized',evidence=runtime.scenario_reuse.summary())
        if getattr(candidate_contract,'SHARED_LEARNING',False):
            from _cr12_shared_learning import SharedLearningSession
            authority=dict(repository_head=frozen['repository_head'],
                dirty_state_classification=frozen['dirty_state_classification'],
                repo_source_hashes=frozen['direct_input_sha256'],
                installed_harl_source_hashes=frozen['installed_model_source_sha256'])
            runtime.learning=SharedLearningSession(contract=candidate_contract,output_dir=args.output_dir,
                source_authority=authority)
        if getattr(candidate_contract,'SHARED_LEARNED_EVAL',False):
            from _cr12_shared_frozen_policy import FrozenW1Provider
            runtime.frozen_policy=FrozenW1Provider(contract=candidate_contract,output_dir=args.output_dir)
        retained.append(runtime)
        from _cr12_tracking_diagnostic import enabled,TrackingDiagnostic
        if not getattr(candidate_contract,'standard_servo',False) and enabled(runtime.scenario):runtime.tracking_diagnostic=TrackingDiagnostic(Path(args.output_dir)/'joint_tracking_diagnostic.jsonl',runtime.run_instance_id)
        runtime.source_version=dict(direct_input_sha256=copy.deepcopy(frozen.get('direct_input_sha256',{})),
            request_sha256=frozen.get('request_sha256'),attempt_index=frozen.get('attempt_index'))
        return runtime
    extra={} if observation is None else dict(main_update_hook=observation.poll_stop)
    if getattr(candidate_contract, 'training_horizon', None) or getattr(candidate_contract, 'park_after_delivery', None):
        return candidate_outer_steps(args,frozen,recorder,app,resources,candidate_contract=candidate_contract,
            candidate_scene=scene,runtime_class=runtime_type,source_class_factory=make_source_class,preplay_hook=preplay_hook)
    try:
        return run_candidate(args,frozen,recorder,app,resources,candidate_contract=candidate_contract,candidate_scene=scene,
            runtime_class=runtime_type,
            source_class_factory=make_source_class if observation is None else observation.source_factory(make_source_class),
            preplay_hook=preplay_hook if observation is None else observation.preplay(preplay_hook),**extra)
    finally:
        for runtime in retained:
            if runtime.tracking_diagnostic is not None:
                diagnostic=runtime.tracking_diagnostic
                diagnostic.close(runtime)
                # The runtime snapshot predates this finally. Persist the actual
                # diagnostic file result separately; it is no SDK stop verdict.
                try:
                    recorder.result['tracking_diagnostic_closeout']=diagnostic.summary()
                    recorder.save()
                except Exception as error:
                    diagnostic._error('close_summary_persistence',error)
                    # The entry's later result save can retain this diagnostic
                    # failure even when this optional save did not return.
                    recorder.result['tracking_diagnostic_closeout']=diagnostic.summary()
            if runtime.frozen_policy is not None:
                runtime.frozen_policy.finish(complete=runtime._complete and runtime.first_failure is None,
                    failure=runtime.first_failure)


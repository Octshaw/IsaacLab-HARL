"""Opt-in bounded evidence projection; the native observation loop is unchanged.

Only this profile replaces trajectory-bearing summaries and sealing. Raw native
events retain their original values and ordering. The inherited serial owner
still delivers the main-thread stop request after its durable exit and release.
"""
from __future__ import annotations

import copy
import hashlib
import threading
import time

import _cr12_compact_closeout_contract as contract
from _cr12_carrier_reference_runtime import ReferenceFailure, ReferenceRuntime, plain
from _cr12_mounted_drive_capture import SCHEMA as CAPTURE_SCHEMA, COMPARISON_POLICY
from _cr12_mounted_drive_runtime import MountedDriveEvidenceRuntime
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime


SCHEMA = 'cr12_compact_runtime_summary_v1'
PREFIX_SCHEMA = 'cr12_raw_prefix_reference_v1'


class CompactMountedDriveRuntime(MountedDriveEvidenceRuntime):
    def __init__(self, *, evidence_prefix, stop_intent, lifecycle_mark,
            candidate_contract=contract, **kwargs):
        if getattr(candidate_contract, 'COMPACT_RUNTIME_EVIDENCE', False) is not True:
            raise ValueError('Compact runtime requires the explicit compact evidence contract')
        if not all(callable(item) for item in (evidence_prefix, stop_intent, lifecycle_mark)):
            raise TypeError('Durable prefix, stop intent and lifecycle timing hooks are required')
        self._evidence_prefix = evidence_prefix
        self._stop_intent_hook = stop_intent
        self.lifecycle_mark = lifecycle_mark
        self.compact_exit = True
        self._raw_prefix = None
        self._static_refs = {}
        self._compact_backend = self._compact_writer = self._compact_initialization = None
        self._durable_samples = self._complete_samples = self._partial_samples = 0
        self._target_complete_samples = self._ready_samples = 0
        self._ready_pair_seen = False
        self._first_sample_clock = self._last_sample_clock = None
        self._stop_intent_evidence = None
        self._evidence_seal_status = 'NOT_SEALED'
        self._acquisition_window_complete = False
        self._summary_builds = 0
        self._summary_build_seconds = 0.0
        self._seal_attempts = 0
        self._transfer_manifest = candidate_contract.protocol_manifest()
        super().__init__(candidate_contract=candidate_contract, **kwargs)
        self._raw_prefix = plain(self._evidence_prefix())

    def _mark(self, event, **fields):
        # The injected timing stream is independent of the potentially failed
        # raw writer. A timing failure cannot prevent the stop queue being set.
        try:
            self.lifecycle_mark(event, **fields)
        except BaseException as exc:
            self._evidence_seal_status = 'EVIDENCE_SEAL_INCOMPLETE'
            self.secondary_errors.append(dict(where='compact_lifecycle_marker', event=event,
                type=type(exc).__name__, message=str(exc)))

    def _latch_stop_intent(self, reason):
        with self._lock:
            self._target_closed = True
            if self._stop_intent_evidence is not None:
                return
            self._stop_intent_evidence = dict(reason=str(reason), clock=self.clock(),
                monotonic_ns=time.perf_counter_ns(), monotonic_clock='perf_counter_ns',
                python_thread_id=threading.get_ident(), native_thread_id=threading.get_native_id(),
                target_gate_closed=True, main_thread_stop_delivered=False)
        # Queue first, so even a failure of the independent intent record cannot
        # strand execution. Delivery remains owned by the inherited release path.
        self._queue_stop(reason)
        try:
            self._stop_intent_hook(reason, clock=copy.deepcopy(self._stop_intent_evidence['clock']),
                target_gate_closed=True)
        except BaseException as exc:
            self._evidence_seal_status = 'EVIDENCE_SEAL_INCOMPLETE'
            self.secondary_errors.append(dict(where='compact_stop_intent_recording',
                type=type(exc).__name__, message=str(exc)))
            if self.first_failure is None:
                self.first_failure = dict(category='EVIDENCE_SEAL_INCOMPLETE',
                    where='compact_stop_intent_recording', type=type(exc).__name__,
                    message=str(exc), clock=self.clock())

    def emit(self, row):
        event = row.get('event')
        evidence = row.get('evidence') or {}
        final_sample = (event == 'mounted_drive_evidence_sample'
            and (evidence.get('sample') or {}).get('clock', [None])[0] == self.sample_limit)
        endpoint_failure = None
        if final_sample:
            # The original endpoint operation includes the same native owner /
            # identity guard, which requires an open gate. Complete that final
            # qualification before declaring the sample legal and closing the
            # gate; never reopen the gate or weaken the guard for persistence.
            if evidence.get('status') == 'COMPLETE' and self.first_failure is None:
                try:
                    self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', self._current)
                    self._endpoint_checked = True
                except BaseException as exc:
                    endpoint_failure = exc
                    evidence = copy.deepcopy(evidence)
                    evidence.update(status='PARTIAL', error=dict(type=type(exc).__name__,
                        message=str(exc), category=getattr(exc, 'category', None),
                        where='compact_execution_endpoint'))
                    evidence['decision'].update(other_admission_pass=None, complete_pass=None, ready=None)
                    row = dict(row, evidence=evidence)
                    self.drive_evidence_samples[-1] = plain(evidence)
                    self.readiness_samples[-1] = plain(evidence)
            self._latch_stop_intent('compact_final_sample_ready')
            self._mark('last_sample_raw_write_begin', clock=self.clock())
        try:
            super().emit(row)
            self._raw_prefix = plain(self._evidence_prefix())
            if self._raw_prefix.get('failure') is not None:
                raise RuntimeError('Durable raw writer reports an incomplete prefix')
        except BaseException as exc:
            self._evidence_seal_status = 'EVIDENCE_SEAL_INCOMPLETE'
            self._mark('raw_write_exception', raw_event=event,
                type=type(exc).__name__, message=str(exc), clock=self.clock())
            raise
        if final_sample:
            self._mark('last_sample_raw_write_return', clock=self.clock(),
                last_sequence=self._raw_prefix['last_sequence'], byte_end=self._raw_prefix['byte_end'])
        if event == 'mounted_drive_target_sample':
            self._target_complete_samples += 1
        if event == 'mounted_drive_evidence_sample':
            self._durable_samples += 1
            self._complete_samples += int(evidence.get('status') == 'COMPLETE')
            self._partial_samples += int(evidence.get('status') != 'COMPLETE')
            decision = evidence['decision']
            eligible = evidence.get('status') == 'COMPLETE'
            self._ready_samples += int(eligible and decision.get('complete_pass') is True)
            self._ready_pair_seen |= eligible and decision.get('ready') is True
            stamp = copy.deepcopy(evidence['sample']['clock'])
            if self._first_sample_clock is None:
                self._first_sample_clock = stamp
            self._last_sample_clock = stamp
            self._compact_backend = plain(evidence['backend'])
            self._compact_writer = plain(evidence['writer'])
        if event == 'initialization_boundary':
            self._compact_initialization = plain(self.mounted_initialization)
        if event in ('mounted_preplay_composed_evidence', 'mounted_parameter_admission',
                'mounted_readiness_controller_created', 'initialization_boundary',
                'initialization_view_identity', 'initialization_endpoint_state',
                'execution_endpoint_state'):
            self._static_refs[event] = dict(event=event,
                journal_sequence=self._raw_prefix['last_sequence'])
        if endpoint_failure is not None:
            raise endpoint_failure

    def _sample_backend_summary(self):
        """Bounded current state only, including a failed contact group's tail.

        No call to the inherited full adapter summary and no target-history
        traversal. All called methods below only copy cached Python/NumPy data.
        """
        backend = self.backend
        if backend is None:
            return None
        reference = backend._reference_bytes
        value = dict(schema=CAPTURE_SCHEMA, evidence_format='compact_backend_state_v1',
            initialized=backend.initialized, identity=copy.deepcopy(backend.identity),
            first_failure=copy.deepcopy(backend.first_failure), calls=dict(backend.calls),
            q_ref=None if backend.q_ref is None else backend.q_ref.tolist(),
            q_ref_sha256=None if reference is None else hashlib.sha256(reference).hexdigest(),
            hold_submissions=backend.hold_submissions,
            controller_generation=None if backend.controller is None else backend.controller.generation,
            readiness_controller=backend.controller_state(),
            readiness_initial_controller=copy.deepcopy(getattr(backend, '_readiness_state', None)),
            readiness_granted_clock=getattr(backend, '_ready_clock', None),
            parameter_admission_ref='mounted_parameter_admission',
            contacts_sample_count=len(backend.contact_samples), contacts_ref='mounted_contact_sample',
            contacts_tail=copy.deepcopy(backend.contact_samples[-1]) if backend.contact_samples else None,
            getter_packets_ref='mounted_native_getter', getter_packet_keys=list(backend.getter_packets),
            provider=None if backend.provider is None else backend.provider.summary(),
            simulation_views_created=0, physics_steps=0, root_pose_writes=0, root_velocity_writes=0,
            joint_state_writes=0, parameter_writes=0, last_hold=copy.deepcopy(backend.last_hold),
            project_cupti_registration=False,
            sensor_time_source='direct_same_boundary_native_contact_getter_no_Lab_timestamp',
            drive_target_capture=dict(schema=CAPTURE_SCHEMA, sample_limit=self.sample_limit,
                sample_count=len(backend.drive_target_samples), complete_samples=self._target_complete_samples,
                attempts=dict(backend.drive_target_attempts), successes=dict(backend.drive_target_successes),
                sealed=backend.drive_target_sealed, source_snapshot_ref='mounted_preplay_composed_evidence',
                comparison_policy_ref=COMPARISON_POLICY['schema'], samples_ref='mounted_drive_target_sample',
                partial_samples_ref='mounted_drive_target_partial'))
        self._compact_backend = plain(value)
        return copy.deepcopy(self._compact_backend)

    def fail(self, exc, *, where):
        # A rejected concurrent callback keeps the existing nonblocking/deferred
        # handling. Its owner will seal the first failure on the original path.
        if not self._is_owner():
            return SequentialLegacyRuntime.fail(self, exc, where=where)
        self._latch_stop_intent('compact_first_failure:' + where)
        try:
            self._compact_backend = self._sample_backend_summary()
            if self.writer is not None:
                self._compact_writer = plain(self.writer.summary())
            self.emit(dict(event='mounted_guard_failure', where=where,
                error_type=type(exc).__name__, category=getattr(exc, 'category', None),
                message=str(exc), details=copy.deepcopy(getattr(exc, 'details', {})),
                backend=self._compact_backend, writer=self._compact_writer, clock=self.clock()))
        except BaseException as secondary:
            self.secondary_errors.append(dict(where='mounted_failure_recording',
                type=type(secondary).__name__, message=str(secondary)))
        finally:
            SequentialLegacyRuntime.fail(self, exc, where=where)

    def observe_stopped(self, original_cleanup=None):
        def timed_cleanup():
            self._mark('source_STOPPED_cleanup_begin', clock=self.clock(),
                original_callback_present=original_cleanup is not None)
            try:
                if original_cleanup is not None:
                    original_cleanup()
            except BaseException as exc:
                self._mark('source_STOPPED_cleanup_exception', clock=self.clock(),
                    type=type(exc).__name__, message=str(exc))
                raise
            self._mark('source_STOPPED_cleanup_return', clock=self.clock(),
                original_callback_present=original_cleanup is not None)
        return SequentialLegacyRuntime.observe_stopped(self, timed_cleanup)

    def seal(self):
        if self._is_owner():
            return self._seal_owned()
        if not self._seq_lock.acquire(blocking=False):
            self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'External seal overlaps an active legacy owner'), where='sequential_seal')
            return
        self._seq_control_owner = threading.get_ident()
        try:
            return self._seal_owned()
        finally:
            self._seq_control_owner = None
            self._seq_lock.release()
            self._flush_stop()

    def _seal_owned(self):
        if self._seal_started:
            return
        self._latch_stop_intent('compact_probe_finished_or_failed')
        self._seal_started = True
        self._seal_attempts += 1
        if self._sealed_post is None:
            self._sealed_post = self._post
        self._mark('compact_seal_begin', clock=self.clock(), attempt=self._seal_attempts)
        try:
            if (self.first_failure is None and self._complete_samples == self.sample_limit
                    and not self._endpoint_checked):
                try:
                    self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', self._current)
                    self._endpoint_checked = True
                except BaseException as exc:
                    ReferenceRuntime.fail(self, exc, where='compact_execution_endpoint')
            self._raw_prefix = plain(self._evidence_prefix())
            if (self._raw_prefix.get('schema') != PREFIX_SCHEMA
                    or self._raw_prefix.get('failure') is not None
                    or not self._raw_prefix.get('last_sequence')
                    or not self._raw_prefix.get('prefix_sha256')):
                raise RuntimeError('No complete durable raw prefix is available for sealing')
            if self._evidence_seal_status == 'EVIDENCE_SEAL_INCOMPLETE':
                raise RuntimeError('Earlier evidence persistence failure prevents complete sealing')
            self._acquisition_window_complete = bool(self._complete_samples == self.sample_limit
                and self._durable_samples == self.sample_limit and self._partial_samples == 0
                and self._endpoint_checked and self.initialization_boundary_reached
                and self.first_failure is None and self._zero_writes())
            # A successfully persisted row is the durable assertion. Do not expose
            # sealed_probe to the caller until the raw + probe-result sink returns.
            self._evidence_seal_status = 'SEALED'
            packet = self.summary()
            self.emit(dict(event='probe_sealed', probe=packet))
            self.sealed_probe = packet
            self._mark('compact_seal_return', clock=self.clock(),
                sealed_prefix_sequence=packet['raw_evidence_ref']['last_sequence'],
                sealed_prefix_bytes=packet['raw_evidence_ref']['byte_end'])
        except BaseException as exc:
            self._evidence_seal_status = 'EVIDENCE_SEAL_INCOMPLETE'
            record = dict(category='EVIDENCE_SEAL_INCOMPLETE', where='compact_probe_seal',
                type=type(exc).__name__, message=str(exc), clock=self.clock())
            if self.first_failure is None:
                self.first_failure = record
            else:
                self.secondary_errors.append(record)
            self._mark('compact_seal_exception', **record)
        finally:
            self._queue_stop('compact_probe_finished_or_failed')

    def summary(self):
        """Pure evidence projection: no native getter or accumulated-history walk."""
        begin = time.perf_counter()
        self._summary_builds += 1
        ordinal = self._summary_builds
        self._mark('summary_build_begin', ordinal=ordinal, schema=SCHEMA)
        value = SequentialLegacyRuntime.summary(self)
        c = self.contract
        complete = bool(self._durable_samples == self._complete_samples == self.sample_limit
            and self._partial_samples == 0 and self._endpoint_checked
            and self.initialization_boundary_reached and self.first_failure is None
            and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE' and self._zero_writes())
        capture_status = c.PASS if complete else c.PARTIAL if self._durable_samples else c.NOT_ESTABLISHED
        guard = value['sequential_guard']
        guard['complete'] = bool(complete
            and guard['accepted_entries'] == guard['completed_exits'] == guard['last_exit_sequence'] == self.sample_limit
            and guard['active_owner'] is None and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned']
            and not guard['rejections'] and not guard['exit_recording_errors'])
        value.update(schema=SCHEMA, profile=c.CANDIDATE, source_case_id=c.CASE,
            transfer_contract=self._transfer_manifest,
            status=c.PASS if complete else self.first_failure['category'] if self.first_failure else 'RUNNING',
            probe_evidence_complete=complete, phase_contract_observed=complete,
            drive_evidence_complete=complete, drive_target_capture_status=capture_status,
            passive_window_capture_status=capture_status,
            drive_evidence_sample_count=self._durable_samples,
            drive_evidence_complete_sample_count=self._complete_samples,
            drive_evidence_partial_sample_count=self._partial_samples,
            readiness_status='MOUNTED_INITIALIZATION_READINESS_PASS' if self._ready_pair_seen
                else c.NOT_READY if self._acquisition_window_complete else 'UNKNOWN',
            readiness_complete=self._ready_pair_seen, readiness_sample_count=len(self.readiness.rows),
            readiness_qualified_sample_count=self._ready_samples,
            acquisition_window_complete=self._acquisition_window_complete,
            readiness_persistence_source='external_reconstruction_of_durable_acquisition_prefix',
            actual_legacy_callback_expected=self.sample_limit,
            evidence_clocks=self.clocks, sequential_contract_complete=guard['complete'],
            mounted_initialization=self._compact_initialization, mounted_observations=[],
            mounted_backend=self._compact_backend, mounted_writer=self._compact_writer,
            zero_runtime_target_writes=self._zero_writes(), strong_propagation='NOT_ESTABLISHED',
            mounted_raw_propagation=None, mechanism_qualification=False, parking_qualification=False,
            cr12_full_transport_qualified=False, motion_authorized=False, motion_qualification=False,
            milestone_stop_required=True, step_zero_native_state='UNKNOWN', q_ref_freeze='NOT_RUN',
            carrier_target='NOT_RUN', motion_and_hold='NOT_RUN', scanning='NOT_RUN', learning='NOT_RUN',
            compact_exit=True, evidence_seal_status=self._evidence_seal_status,
            raw_evidence_ref=self._raw_prefix, static_event_refs=self._static_refs,
            history_refs=dict(drive_evidence_samples='mounted_drive_evidence_sample',
                readiness_samples='mounted_drive_evidence_sample',
                preplay_composed_snapshot='mounted_preplay_composed_evidence',
                readiness_persistence='external_readiness_statistics_from_durable_samples'),
            sample_coverage=dict(expected=self.sample_limit, durable=self._durable_samples,
                complete=self._complete_samples, partial=self._partial_samples,
                first_clock=self._first_sample_clock, last_clock=self._last_sample_clock),
            stop_intent=self._stop_intent_evidence,
            closeout_pending=dict(main_thread_stop=not self._seq_stop_returned,
                stopped_event=not self._stopped, source_shutdown='EXTERNAL_ENTRY_EVIDENCE',
                app_close='UNKNOWN', core_exit='EXTERNAL_SUPERVISOR_EVIDENCE'),
            compact_metrics=dict(summary_build_count=ordinal, full_history_summary_build_count=0,
                seal_attempt_count=self._seal_attempts,
                previous_summary_build_seconds=self._summary_build_seconds))
        value = plain(value)
        duration = time.perf_counter() - begin
        self._summary_build_seconds += duration
        self._mark('summary_build_return', ordinal=ordinal, schema=SCHEMA, duration_s=duration)
        return value

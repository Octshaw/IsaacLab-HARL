"""Read-only Scheme C over the existing mounted and serial-owner machinery."""
from __future__ import annotations

import copy
import math
import threading

import numpy as np

import _cr12_mounted_drive_contract as c
import _cr12_mounted_readiness_contract as readiness_contract
from _cr12_carrier_reference_runtime import ReferenceRuntime
from _cr12_mounted_readiness_runtime import MountedReadinessRuntime, ReadinessCarrierWriter
from _cr12_mounted_transfer_runtime import plain, ReferenceFailure
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime


class ObservedReadinessWindow:
    """Same numeric predicate, but readiness is an observation, never a branch."""
    def __init__(self, *, sample_limit=4, include_other_admission=False):
        if type(sample_limit) is not int or sample_limit not in (4, 60):
            raise ValueError('Only explicit four-sample or sixty-sample windows are supported')
        self.sample_limit = sample_limit
        self.include_other_admission = include_other_admission
        self.rows = []
        self.streak = 0
        self.ready = False

    def add(self, clock, twist):
        step, value = clock
        velocity = np.asarray(twist, dtype=float)
        expected = len(self.rows) + 1
        if (type(step) is not int or step != expected or not 1 <= step <= self.sample_limit
                or velocity.shape != (6,) or not np.isfinite(velocity).all()
                or not math.isfinite(value) or abs(value-step*c.H) > c.TIME_TOLERANCE_S
                or (self.rows and abs(value-self.rows[-1]['clock'][1]-c.H) > c.TIME_TOLERANCE_S)):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Drive evidence requires exact completed indices 1 through ' + str(self.sample_limit) + ' without gaps')
        linear = float(np.linalg.norm(velocity[:3]))
        angular = float(np.linalg.norm(velocity[3:]))
        passed = linear <= 1e-4 and angular <= 1e-4
        self.streak = self.streak + 1 if passed else 0
        current_ready = self.streak >= 2
        self.ready = self.ready or current_ready
        row = dict(clock=list(clock), linear_speed_mps=linear, angular_speed_rps=angular,
            linear_pass=linear <= 1e-4, angular_pass=angular <= 1e-4,
            complete_pass=passed, consecutive_passes=self.streak, ready=current_ready,
            readiness_ever_observed=self.ready, capture_window_complete=step == self.sample_limit,
            motion_authorized=False)
        if self.include_other_admission:
            row['other_admission_pass'] = True
        self.rows.append(row)
        return copy.deepcopy(row)


class MountedDriveEvidenceRuntime(MountedReadinessRuntime):
    """Reuse hard guards and native ports; all motion entry points fail closed."""
    def __init__(self, *, execution_case, run_role, candidate_contract=c, **kwargs):
        candidate_contract.require_case(execution_case)
        self.contract = candidate_contract
        self.sample_limit = candidate_contract.LIMITS['init_physics']
        self.compact_sample_evidence = bool(getattr(candidate_contract, 'COMPACT_SAMPLE_EVIDENCE', False))
        if run_role != execution_case:
            raise ValueError('Drive evidence role differs')
        super().__init__(execution_case=readiness_contract.CASE,
            run_role=readiness_contract.CASE, **kwargs)
        self.execution_case = self.run_role = execution_case
        self.readiness = ObservedReadinessWindow(sample_limit=self.sample_limit,
            include_other_admission=bool(getattr(candidate_contract, 'PERSISTENCE_STATISTICS', False)))
        self.drive_evidence_samples = []
        self.preplay_composed_snapshot = None

    def set_preplay_evidence(self, snapshot):
        if self._armed or self._pre or self._post or self.preplay_composed_snapshot is not None:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Composed evidence must be captured once before the first PLAY')
        self.preplay_composed_snapshot = plain(copy.deepcopy(snapshot))
        self.emit(dict(event='mounted_preplay_composed_evidence',
            evidence=self.preplay_composed_snapshot, clock=self.clock()))

    def emit(self, row):
        contract = self.contract
        owner = self._seq_owner
        packet = dict(row, case_id=self.execution_case, run_role=self.run_role,
            profile=contract.CANDIDATE, source_case_id=contract.CASE,
            original_r1_qualification=False, original_d1_qualification=False,
            guard_schema=contract.GUARD_SCHEMA)
        if owner is not None and owner['python_thread_id'] == threading.get_ident():
            packet.update(legacy_owner_token=owner['owner_token'],
                legacy_accepted_sequence=owner['accepted_sequence'])
        self._journal(plain(packet))

    def _validate_entry(self, owner):
        super()._validate_entry(owner)
        stamp = owner['clock']
        expected = len(self.drive_evidence_samples) + 1
        if (not 1 <= expected <= self.sample_limit or stamp['post_count'] != expected
                or stamp['pre_count'] != expected
                or abs(stamp['completed_time_s']-expected*c.H) > c.TIME_TOLERANCE_S):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Fixed initialization coverage missing: expected completed index ' + str(expected))

    def _physics_limits(self):
        return self.contract.LIMITS

    def _physics(self, kind, dt):
        # One original counter/pairing implementation; explicit per-profile
        # limits leave historical defaults untouched and never fit the clock.
        ReferenceRuntime._physics(self, kind, dt)
        counts = self.physics_counts()
        limits = self.contract.LIMITS
        if (counts['started'] > limits['total_physics'] or counts['completed'] > limits['total_physics']
                or counts['initialization_completed'] > limits['init_physics']
                or counts['measurement_completed'] != 0 or counts['drain_completed'] > limits['drain_physics']):
            self.fail(ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE',
                'Drive evidence physics budget exceeded'), where='physics_' + kind)
        if kind == 'post' and self._sealed_post is not None and self._post > self._sealed_post:
            self.clocks['drain_end_clock'] = copy.deepcopy(self.clock())

    def _capture_context(self):
        return dict(owner=copy.deepcopy(self._seq_owner), identity=copy.deepcopy(self.identity),
            view_identity=self._view_ids(), clock=self.clock())

    def _zero_writes(self):
        backend = self.backend
        return bool(self.target_attempts == self.target_returns == self.source_calls['target'] == 0
            and self.measured_intervals == self.responses == self.holds == 0
            and (self.writer is None or self.writer.write_attempts == self.writer.write_calls == 0)
            and (backend is None or (backend.q_ref is None and backend.hold_submissions == 0
                and (backend.controller is None or backend.controller.generation == 0)
                and not any('.set_' in key for key in backend.calls))))

    def _sample_backend_summary(self):
        return (self.backend.summary(compact=True) if self.compact_sample_evidence
            else self.backend.summary())

    def callback(self, demo, dt, original_target):
        self._guard()
        if self.preplay_composed_snapshot is None:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Current Stage pre-PLAY composed snapshot is missing')
        self.initialization_callback_attempts += 1
        self.protocol_callback_attempts += 1
        index = self.initialization_callback_attempts
        current = self._read('drive_evidence_pre_write')
        self._phase = current['clock']['phase']
        self._current = copy.deepcopy(current)
        self.last_observed_callback = index
        if self.backend is None:
            self.backend = self.backend_factory(self)
            if getattr(self.backend, 'sample_limit', 4) != self.sample_limit:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                    'Runtime and capture adapter sample limits differ')
            self.backend.source_snapshot = copy.deepcopy(self.preplay_composed_snapshot)
            self.backend.capture_context = self._capture_context
            self.readiness_admission = self.backend.initialize()
            self.writer = ReadinessCarrierWriter(self.backend.provider)
            sample = self.writer.initial
            self.backend.start_controller(sample)
            self.initial_carrier = copy.deepcopy(current)
            self.initial_agv = copy.deepcopy(sample)
        else:
            sample = self.backend.provider.read()
        self.clocks['last_legitimate_actual_clock'] = copy.deepcopy(self.clock())
        checks = self._mounted_checks(sample, index)
        if index > 1:
            self.writer._check_spatial(sample)
        state = self.backend.check_passive(sample)
        if not self._zero_writes():
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Drive evidence performed a forbidden runtime write')
        decision = self.readiness.add(tuple(sample['clock']), sample['root_link_velocity_w'])
        if decision['complete_pass']:
            self.clocks['last_valid_readiness_clock'] = copy.deepcopy(self.clock())
        evidence = plain(dict(status='PARTIAL', decision=decision, sample=sample,
            carrier_actual=current, checks=checks, controller=state,
            physics=self.physics_counts(), carrier_target_attempts=self.target_attempts,
            q_ref_freezes=0, controller_commits=0))
        try:
            evidence['drive_targets'] = self.backend.capture_drive_targets(sample,
                source_snapshot=self.preplay_composed_snapshot)
            self.backend.check_passive(sample)
            self._guard()
            if not self._zero_writes() or evidence['drive_targets'].get('status') != 'COMPLETE':
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                    'Drive evidence is partial or zero-write protection changed')
            evidence['status'] = 'COMPLETE'
        except BaseException as exc:
            if getattr(self.contract, 'PERSISTENCE_STATISTICS', False):
                evidence['decision'].update(other_admission_pass=None, complete_pass=None,
                    ready=None, readiness_ever_observed=any(
                        row['status'] == 'COMPLETE' and row['decision'].get('ready') is True
                        for row in self.drive_evidence_samples))
            evidence['error'] = dict(type=type(exc).__name__, message=str(exc),
                category=getattr(exc, 'category', None))
            evidence.update(writer=self.writer.summary(), backend=self._sample_backend_summary())
            self.drive_evidence_samples.append(plain(evidence))
            self.readiness_samples.append(plain(evidence))
            self.emit(dict(event='mounted_drive_evidence_sample', evidence=evidence, clock=self.clock()))
            raise
        evidence.update(writer=self.writer.summary(), backend=self._sample_backend_summary())
        self.drive_evidence_samples.append(plain(evidence))
        self.readiness_samples.append(plain(evidence))
        self.protocol_callbacks = index
        self.last_accepted = copy.deepcopy(current)
        self.emit(dict(event='mounted_drive_evidence_sample', evidence=evidence, clock=self.clock()))
        if index == 1:
            self.endpoint_state_evidence = self._endpoint('initialization_endpoint', current)
            self.initialization_boundary_reached = True
            self.mounted_initialization = plain(dict(admission={key: value for key, value
                in self.readiness_admission.items() if key not in ('provider', 'first_sample')},
                initial_carrier=current, initial_agv=sample, checks=checks,
                target_xyzw=None, q_ref=None, writer=self.writer.summary()))
            self.emit(dict(event='initialization_boundary', actual=current, clock=current['clock'],
                endpoint_state_evidence=self.endpoint_state_evidence, view_evidence=self.view_evidence))
        if index == self.sample_limit:
            self.seal()

    def perform_target(self):
        raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
            'Drive evidence profile never authorizes a carrier target')

    def submit(self, target, indices, invoke=None):
        raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
            'Drive evidence profile forbids every carrier target submission')

    def seal(self):
        if (self._is_owner() and not self._seal_started and self.first_failure is None
                and len(self.drive_evidence_samples) == self.sample_limit):
            self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', self._current)
            self._endpoint_checked = True
        return SequentialLegacyRuntime.seal(self)

    def summary(self):
        contract = self.contract
        value = SequentialLegacyRuntime.summary(self)
        complete = bool(len(self.drive_evidence_samples) == self.sample_limit
            and all(row['status'] == 'COMPLETE' for row in self.drive_evidence_samples)
            and self._endpoint_checked and self.initialization_boundary_reached
            and self.first_failure is None and self._zero_writes())
        status = contract.PASS if complete else contract.PARTIAL if self.drive_evidence_samples else contract.NOT_ESTABLISHED
        guard = value['sequential_guard']
        guard['complete'] = bool(complete
            and guard['accepted_entries'] == guard['completed_exits'] == guard['last_exit_sequence'] == self.sample_limit
            and guard['active_owner'] is None and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned']
            and not guard['rejections'] and not guard['exit_recording_errors'])
        value.update(profile=contract.CANDIDATE, source_case_id=contract.CASE, transfer_contract=contract.protocol_manifest(),
            status=contract.PASS if complete else self.first_failure['category'] if self.first_failure else 'RUNNING',
            probe_evidence_complete=complete, phase_contract_observed=complete,
            drive_evidence_complete=complete, drive_target_capture_status=status,
            drive_evidence_samples=copy.deepcopy(self.drive_evidence_samples),
            preplay_composed_snapshot=copy.deepcopy(self.preplay_composed_snapshot),
            readiness_status='MOUNTED_INITIALIZATION_READINESS_PASS' if self.readiness.ready else contract.NOT_READY,
            readiness_complete=self.readiness.ready, readiness_samples=copy.deepcopy(self.readiness_samples),
            readiness_sample_count=len(self.readiness.rows), actual_legacy_callback_expected=self.sample_limit,
            evidence_clocks=copy.deepcopy(self.clocks), sequential_contract_complete=guard['complete'],
            mounted_initialization=copy.deepcopy(self.mounted_initialization), mounted_observations=[],
            mounted_backend=None if self.backend is None else self.backend.summary(),
            mounted_writer=None if self.writer is None else self.writer.summary(),
            zero_runtime_target_writes=self._zero_writes(),
            strong_propagation='NOT_ESTABLISHED', mounted_raw_propagation=None,
            mechanism_qualification=False, parking_qualification=False, cr12_full_transport_qualified=False,
            motion_authorized=False, motion_qualification=False, milestone_stop_required=True,
            step_zero_native_state='UNKNOWN',
            q_ref_freeze='NOT_RUN', carrier_target='NOT_RUN', motion_and_hold='NOT_RUN',
            scanning='NOT_RUN', learning='NOT_RUN')
        if getattr(contract, 'PERSISTENCE_STATISTICS', False):
            from _cr12_mounted_settling_statistics import readiness_statistics
            decisions = []
            for row in self.drive_evidence_samples:
                decision = copy.deepcopy(row['decision'])
                if row['status'] != 'COMPLETE':
                    decision['other_admission_pass'] = None
                decisions.append(decision)
            value['readiness_persistence'] = readiness_statistics(decisions,
                expected_samples=self.sample_limit, h=contract.H, time_tolerance_s=contract.TIME_TOLERANCE_S,
                window_complete=complete, truncation_reason=copy.deepcopy(self.first_failure))
            # A later drain/closing failure fails the overall diagnostic, while
            # the already sealed acquisition statistics remain factual. Never
            # use this path for a failed owner/identity check at sample60 itself.
            sealed_statistics = (self.sealed_probe or {}).get('readiness_persistence')
            failure = self.first_failure or {}
            failure_after_window = ((failure.get('clock') or {}).get('post_count', 0) > self.sample_limit
                or failure.get('where') in ('sequential_stop_request', 'source_STOPPED_cleanup',
                    'source_STOPPED_cleanup_context', 'app_close', 'native_teardown'))
            if sealed_statistics and sealed_statistics.get('window_complete') and failure_after_window:
                value['readiness_persistence'] = copy.deepcopy(sealed_statistics)
                value['readiness_persistence_source'] = 'sealed_acquisition_window_before_later_failure'
            else:
                value['readiness_persistence_source'] = 'current_legal_acquisition_prefix'
            persistence = value['readiness_persistence']
            value['acquisition_window_complete'] = persistence['window_complete']
            value['readiness_complete'] = persistence['first_pair'] is not None
            value['readiness_status'] = ('MOUNTED_INITIALIZATION_READINESS_PASS'
                if value['readiness_complete'] else contract.NOT_READY
                if persistence['window_complete'] else 'UNKNOWN')
            value['passive_window_capture_status'] = status
        return plain(value)

"""One opt-in 83-target/91-interval protocol on the original serial callback owner.

No physics loop, joint command, alternate native view or actual-state writer is
introduced. Complete history belongs to the durable journal, not summaries.
"""
from __future__ import annotations

import copy
import hashlib
import json
import time
import numpy as np

import _cr12_identifiable_translation_contract as c
import _cr12_pose_control as pc
import _cr12_acceleration_diagnostic_contract as acceleration_contract
from _cr12_carrier_reference_runtime import ReferenceRuntime, ReferenceFailure, input_snapshot
from _cr12_compact_closeout_runtime import CompactMountedDriveRuntime, SCHEMA, PREFIX_SCHEMA
from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter
from _cr12_mobile_native import RootMotionWriter, THRESHOLDS, interval_twist
from _cr12_mounted_drive_runtime import MountedDriveEvidenceRuntime
from _cr12_mounted_transfer_runtime import MountedTransferRuntime, plain
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime


def require(result, category, description):
    if not result.get('passed'):
        error = ReferenceFailure(category, description)
        error.details = copy.deepcopy(result)
        raise error


class TranslationGuardWriter(RootMotionWriter):
    """Original numerical methods separated from the old three-tick write protocol."""
    def __init__(self, provider, *, work=None):
        self.angular_speed_limit = (work or {}).get('actual_yaw_guard_rad_s', THRESHOLDS['base_angular_speed_rps'])
        self.linear_speed_limit = THRESHOLDS['base_linear_speed_mps'] if work is None else work['carrier_actual_guard_m_s']
        self._reference = None
        super().__init__(provider)
        self.measurement_dt = c.H
        if work and work.get('schema') == 'cr12_carrier_direct_v1':
            self.increment_dt = self.measurement_dt

    def _check_spatial(self, sample):
        RootMotionWriter._check_spatial(self, sample)
        carrier = sample['carrier']
        self._metric('carrier_com_max_abs_m', np.max(np.abs(carrier['com_local_xyz_xyzw'][:3])), 1e-6)
        reference = self.initial['root_pose'] if self._reference is None else self._reference
        p, a = pc.pose_error(carrier['pose'], reference)
        self._metric('carrier_position_error_m', p, THRESHOLDS['position_tracking_m'])
        self._metric('carrier_rotation_error_rad', a, THRESHOLDS['rotation_tracking_rad'])
        self.check_counts['carrier_tracking'] = self.check_counts.get('carrier_tracking', 0) + 1

    def check_next(self, sample, reference, *, no_submission=False,
            acceleration_policy=acceleration_contract.STOP_ON_MODEL_BUDGET,
            acceleration_scope=None, acceleration_sink=None,root_linear_fd_revision=None):
        from _cr12_demo_fd_diagnostic import validate_revision,observation,angular_enabled
        validate_revision(root_linear_fd_revision)
        self._reference = np.array(reference, dtype=float, copy=True)
        row = dict(clock=list(sample['clock']), previous_clock=list(self.last['clock']),
            reference_pose=self._reference.tolist(), checks_passed=False)
        self.last_record = row
        try:
            before, after = self.last['clock'], sample['clock']
            if (after[0] != before[0]+1 or abs(after[1]-before[1]-c.H) > c.TIME_TOLERANCE_S
                    or sample['identity'] != self.last['identity']):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Original motion pair clock/identity differs')
            self.check_counts['clock'] += 1
            self._check_spatial(sample)
            self._check_base_motion_limits(sample, row, acceleration_policy=acceleration_policy,
                acceleration_scope=acceleration_scope, acceleration_sink=acceleration_sink)
            p, a = pc.pose_error(sample['root_pose'], self._reference)
            self._metric('position_tracking_m', p, THRESHOLDS['position_tracking_m'])
            self._metric('rotation_tracking_rad', a, THRESHOLDS['rotation_tracking_rad'])
            self.check_counts['root_tracking'] += 1
            fd = interval_twist(self.last['root_pose'], sample['root_pose'], self.measurement_dt)
            linear = float(np.linalg.norm(sample['root_link_velocity_w'][:3]-fd[:3]))
            angular = float(np.linalg.norm(sample['root_link_velocity_w'][3:]-fd[3:]))
            row.update(interval_twist_w=fd.tolist(), fd_denominator_s=self.measurement_dt,
                fd_linear_error_mps=linear, fd_angular_error_rps=angular,
                position_tracking_m=p, rotation_tracking_rad=a)
            if root_linear_fd_revision is None:
                self._metric('fd_linear_mps', linear, THRESHOLDS['fd_linear_mps'])
            else:
                row['root_linear_fd_diagnostic']=observation(sample['root_link_velocity_w'][:3],fd[:3],THRESHOLDS['fd_linear_mps'],revision=root_linear_fd_revision)
                self.maxima['fd_linear_mps']=max(linear,self.maxima.get('fd_linear_mps',0.))
            if angular_enabled(root_linear_fd_revision):
                row['root_angular_fd_diagnostic']=observation(sample['root_link_velocity_w'][3:],fd[3:],THRESHOLDS['fd_angular_rps'],revision=root_linear_fd_revision,angular=True)
                self.maxima['fd_angular_rps']=max(angular,self.maxima.get('fd_angular_rps',0.))
            else:
                self._metric('fd_angular_rps', angular, THRESHOLDS['fd_angular_rps'])
            self.check_counts['root_interval_velocity'] += 1
            self.observations += 1
            self.hold_observations += int(no_submission)
            self.last = sample
            row['checks_passed'] = True
            return copy.deepcopy(row)
        except BaseException as exc:
            self.poisoned = True
            row.update(error=str(exc), details=plain(getattr(exc, 'details', {})))
            self.first_failure = copy.deepcopy(row)
            raise

    def prepare(self, *args, **kwargs):
        raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Guard-only writer cannot prepare targets')

    def submit(self, *args, **kwargs):
        raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Guard-only writer cannot submit targets')


class IdentifiableTranslationRuntime(CompactMountedDriveRuntime):
    def __init__(self, *, candidate_contract=c, **kwargs):
        if candidate_contract is not c:
            raise ValueError('Identifiable translation requires its one explicit private contract')
        self.baseline = self.plan = self.stop_baseline = None
        self._previous_valid = self._previous_receipt = None
        self._admission = self._plan_ref = None
        self._submission_scope = self._pending_target = None
        self._last_target = None
        self._ready_streak = 0
        self.measurement_rows_attempted = self.measurement_rows_complete = 0
        self.consumption_observations = self.central_rows_passed = 0
        self.target_exceptions = 0
        self.no_submission_qualified_observations = self.no_submission_qualified_pairs = 0
        self._previous_stop_ready = False
        self.endpoint_metrics = {}
        self._last_response = None
        self._source_valid_count = self._original_pair_count = 0
        self._terminal_raw_recorded = False
        super().__init__(candidate_contract=candidate_contract, **kwargs)
        self.sample_limit = c.SAMPLE_LIMIT

    def _validate_entry(self, owner):
        # Mounted validation uses actual 120 Hz; do not inherit passive 4/60 cap.
        MountedTransferRuntime._validate_entry(self, owner)
        stamp = owner['clock']
        expected = self.protocol_callback_attempts + 1
        if (stamp['post_count'] != expected or stamp['pre_count'] != expected
                or expected > self.sample_limit
                or abs(stamp['completed_time_s']-expected*c.H) > c.TIME_TOLERANCE_S):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Acquisition callback is not the next exact completed clock')

    def _physics(self, kind, dt):
        ReferenceRuntime._physics(self, kind, dt)
        counts = self.physics_counts()
        if counts['measurement_completed'] > c.LIMITS['measurement_intervals']:
            self.fail(ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE', 'Translation measurement budget exceeded'), where='physics_'+kind)
        if kind == 'post' and self._sealed_post is not None and self._post > self._sealed_post:
            self.clocks['drain_end_clock'] = copy.deepcopy(self.clock())

    def emit(self, row):
        # Preserve original per-event schema and prefix hashing, replacing only
        # the passive final-clock detection and accumulated-history ownership.
        if row.get('event') == 'failure' and hasattr(self, '_failure_details'):
            row['failure'].update(copy.deepcopy(self._failure_details))
        terminal_guard_record = row.get('event') == 'mounted_guard_failure' and not self._terminal_raw_recorded
        if terminal_guard_record:
            self._mark('last_sample_raw_write_begin', clock=self.clock(), raw_event='mounted_guard_failure', failure_prefix=True)
        try:
            MountedDriveEvidenceRuntime.emit(self, row)
            self._raw_prefix = plain(self._evidence_prefix())
            if self._raw_prefix.get('failure') is not None:
                raise RuntimeError('Durable journal prefix is incomplete')
        except BaseException as exc:
            self._evidence_seal_status = 'EVIDENCE_SEAL_INCOMPLETE'
            self._mark('raw_write_exception', raw_event=row.get('event'), type=type(exc).__name__, message=str(exc), clock=self.clock())
            raise
        if terminal_guard_record:
            self._terminal_raw_recorded = True
            self._mark('last_sample_raw_write_return', clock=self.clock(), raw_event='mounted_guard_failure',
                failure_prefix=True, last_sequence=self._raw_prefix['last_sequence'])
        event = row.get('event')
        if event == 'mounted_drive_target_sample':
            self._target_complete_samples += 1
        if event == 'mounted_drive_evidence_sample':
            evidence = row['evidence']
            self._durable_samples += 1
            self._complete_samples += int(evidence['status'] == 'COMPLETE')
            self._partial_samples += int(evidence['status'] != 'COMPLETE')
            decision = evidence['decision']
            self._ready_samples += int(evidence['status'] == 'COMPLETE' and decision.get('complete_pass') is True)
            self._ready_pair_seen |= evidence['status'] == 'COMPLETE' and decision.get('ready') is True
            stamp = copy.deepcopy(evidence['sample']['clock'])
            if self._first_sample_clock is None:
                self._first_sample_clock = stamp
            self._last_sample_clock = stamp
            self._compact_backend = plain(evidence['backend'])
            self._compact_writer = plain(evidence['writer'])
        if event in ('mounted_preplay_composed_evidence', 'mounted_parameter_admission',
                'mounted_readiness_controller_created', 'initialization_boundary',
                'initialization_view_identity', 'initialization_endpoint_state', 'execution_endpoint_state',
                'identifiable_translation_arm_targets_frozen', 'identifiable_translation_admission'):
            self._static_refs[event] = dict(event=event, journal_sequence=self._raw_prefix['last_sequence'])

    def _forbidden_writes_zero(self):
        backend = self.backend
        return bool(self.source_calls['target'] == 0
            and (self.writer is None or self.writer.write_attempts == self.writer.write_calls == 0)
            and (backend is None or (backend.q_ref is None and backend.hold_submissions == 0
                and backend._reference_bytes is None
                and (backend.controller is None or (backend.controller.generation == 0
                    and backend.controller_state() == backend._readiness_state))
                and not any(('.set_' in key or '.write_' in key or '.apply_' in key)
                    and key != 'carrier.set_kinematic_targets_hook' for key in backend.calls))))

    def _sample_backend_summary(self):
        value = super()._sample_backend_summary()
        if value is not None:
            value.update(carrier_submit_attempts=self.backend.carrier_submit_attempts,
                carrier_submit_returns=self.backend.carrier_submit_returns,
                frozen_targets_ref='identifiable_translation_arm_targets_frozen')
            self._compact_backend = copy.deepcopy(value)
        return value

    def fail(self, exc, *, where):
        if self._is_owner():
            self._failure_details = dict(details=plain(getattr(exc, 'details', {})),
                relative_row=0 if self._initial_post is None else self._post-self._initial_post)
        return super().fail(exc, where=where)

    def _decision(self, sample):
        twist = np.asarray(sample['root_link_velocity_w'], dtype=float)
        linear, angular = float(np.linalg.norm(twist[:3])), float(np.linalg.norm(twist[3:]))
        passed = linear <= 1e-4 and angular <= 1e-4
        streak = self._ready_streak + 1 if passed else 0
        return dict(clock=list(sample['clock']), linear_speed_mps=linear, angular_speed_rps=angular,
            linear_pass=linear <= 1e-4, angular_pass=angular <= 1e-4, complete_pass=passed,
            other_admission_pass=True, consecutive_passes=streak, ready=streak >= 2,
            motion_authorized=False, readiness_ever_observed=self._ready_pair_seen or streak >= 2)

    def _receipt(self, sample):
        self._guard()
        owner = self._seq_owner
        return dict(clock=list(sample['clock']), identity=copy.deepcopy(sample['identity']),
            owner_token=owner['owner_token'], phase=owner['clock']['phase'], pending=owner['clock']['pending'],
            checks=list(c.REQUIRED_SOURCE_CHECKS))

    def _sample_record(self, evidence):
        evidence.update(writer=plain(self.writer.summary()) if self.writer else None,
            backend=self._sample_backend_summary(), physics=self.physics_counts(),
            carrier_target_attempts=self.target_attempts, q_ref_freezes=0, controller_commits=0)
        self.emit(dict(event='mounted_drive_evidence_sample', evidence=plain(evidence), clock=self.clock()))

    def callback(self, demo, dt, original_target):
        self._guard()
        if self.preplay_composed_snapshot is None:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Fresh pre-PLAY source evidence missing')
        self.protocol_callback_attempts += 1
        index = self.protocol_callback_attempts
        row = 0 if self._initial_post is None else index-self._initial_post
        if row:
            self.measurement_rows_attempted += 1
        else:
            self.initialization_callback_attempts += 1
        evidence = None
        saved = False
        try:
            current = self._read('translation_pre_write')
            self._phase = current['clock']['phase']
            self._current = copy.deepcopy(current)
            self.last_observed_callback = index
            if self.backend is None:
                self.backend = self.backend_factory(self)
                if not isinstance(self.backend, IdentifiableTranslationNumpyAdapter) or self.backend.sample_limit != self.sample_limit:
                    raise ReferenceFailure('MOUNTED_BACKEND_NOT_ESTABLISHED', 'Explicit carrier-only translation adapter required')
                self.backend.source_snapshot = copy.deepcopy(self.preplay_composed_snapshot)
                self.backend.capture_context = self._capture_context
                self.readiness_admission = self.backend.initialize()
                sample = self.readiness_admission['first_sample']
                # Raw getter and initial-native-state events are already durable.
                self.writer = TranslationGuardWriter(self.backend.provider)
                self.backend.start_controller(sample)
            else:
                sample = self.backend.provider.read()
            evidence = dict(status='PARTIAL', phase='MEASUREMENT' if row else 'INITIALIZATION',
                relative_row=row, sample=sample, carrier_actual=current, decision=self._decision(sample),
                controller=self.backend.controller_state(), checks={}, drive_targets=None,
                source_receipt=None, original_motion=None, response=None)
            evidence['checks'] = self._mounted_checks(sample, index)
            evidence['controller'] = self.backend.check_passive(sample)
            evidence['drive_targets'] = self.backend.capture_drive_targets(sample, self.preplay_composed_snapshot)
            if self._previous_valid is not None:
                reference = (self.writer.initial['root_pose'] if not row else
                    pc.pose_from_wxyz(self.plan['targets_xyzw'][min(row-1, 82), :3],
                        self.plan['targets_xyzw'][min(row-1, 82), [6, 3, 4, 5]]))
                evidence['original_motion'] = self.writer.check_next(sample, reference, no_submission=row >= 84)
                pair = c.pair_metrics(self._previous_valid, sample)
                evidence['original_motion']['same_point_pair'] = plain(pair)
                require(pair, 'ORIGINAL_MOTION_GUARD_FAILURE', 'Original same-point pair checks failed')
                self._original_pair_count += 1
            if not self._forbidden_writes_zero():
                raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Joint/controller/state mutation detected')
            evidence['source_receipt'] = self._receipt(sample)
            self._source_valid_count += 1
            if row:
                if row <= 83:
                    if self._pending_target != row-1:
                        raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Target consumption mapping differs')
                    self.consumption_observations += 1
                result = c.response_metrics(self.baseline, self._previous_valid, sample,
                    row=row, plan=self.plan, stop_baseline=self.stop_baseline)
                evidence['response'] = plain(result)
                self._last_response = plain(result)
                self.emit(dict(event='identifiable_translation_response', row=row,
                    target_index=row-1 if row <= 83 else None, evidence=plain(result), clock=self.clock()))
                require(result, 'TRANSLATION_RESPONSE_FAILED', 'Translation response predicate failed')
                if row <= 83:
                    self.responses += 1
                    self._pending_target = None
                if 40 <= row <= 43:
                    self.central_rows_passed += 1
                if row in (81, 83, 91):
                    endpoint = c.endpoint_metrics(self.baseline, sample, plan=self.plan)
                    self.endpoint_metrics[str(row)] = plain(endpoint)
                    self.emit(dict(event='identifiable_translation_endpoint', row=row, evidence=plain(endpoint), clock=self.clock()))
                    if row == 83:
                        require(endpoint, 'TRANSLATION_ENDPOINT_FAILED', 'Frozen protocol endpoint failed')
                        self.stop_baseline = copy.deepcopy(sample)
                if row >= 84:
                    self.holds += 1
                    ready = evidence['decision']['complete_pass']
                    self.no_submission_qualified_observations += int(ready)
                    self.no_submission_qualified_pairs += int(ready and self._previous_stop_ready)
                    self._previous_stop_ready = ready
                if row == 91:
                    self._guard()
                    self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', current)
                    self._guard()
                    self._endpoint_checked = True
            else:
                admission = c.admission_metrics(self._previous_valid, sample,
                    previous_receipt=self._previous_receipt, current_receipt=evidence['source_receipt'])
                evidence['admission'] = plain(admission)
                if admission['passed']:
                    plan = c.compile_trajectory(np.asarray(sample['carrier']['pose_xyzw']),
                        sample['body_poses']['agv'])
                    for array in plan.values():
                        if isinstance(array, np.ndarray):
                            array.flags.writeable = False
                    self._guard()
                    self.endpoint_state_evidence = self._endpoint('initialization_endpoint', current)
                    self._guard()
                    self.plan = plan
                    self.baseline = copy.deepcopy(sample)
                    self.initial_carrier, self.initial_agv = copy.deepcopy(current), copy.deepcopy(sample)
                    self._initial_post = index
                    self._admission = plain(admission)
                    self.initialization_boundary_reached = True
                    self._plan_ref = dict(event='identifiable_translation_admission',
                        targets_sha256=hashlib.sha256(plan['targets_xyzw'].tobytes()).hexdigest(),
                        baseline_clock=list(sample['clock']))
                    self._compact_initialization = dict(admission=plain(admission), plan_ref=copy.deepcopy(self._plan_ref),
                        initial_clock=list(sample['clock']), q_ref=None)
                    self.emit(dict(event='identifiable_translation_admission', evidence=dict(
                        baseline=plain(sample), previous=plain(self._previous_valid),
                        previous_receipt=plain(self._previous_receipt), current_receipt=evidence['source_receipt'],
                        admission=plain(admission), plan=plain(plan), plan_ref=copy.deepcopy(self._plan_ref)), clock=self.clock()))
                    self.emit(dict(event='initialization_boundary', actual=current, clock=current['clock'],
                        endpoint_state_evidence=self.endpoint_state_evidence, view_evidence=self.view_evidence))
                    self._guard()
            evidence['status'] = 'COMPLETE'
            self._ready_streak = evidence['decision']['consecutive_passes']
            self._previous_valid = copy.deepcopy(sample)
            self._previous_receipt = copy.deepcopy(evidence['source_receipt'])
            self.protocol_callbacks = index
            self.last_accepted = copy.deepcopy(current)
            if row:
                self.measurement_rows_complete += 1
                self.measured_intervals += 1
                self.clocks['last_accepted_motion_clock'] = copy.deepcopy(self.clock())
            exhausted = not row and index == c.LIMITS['init_physics'] and self.plan is None
            if row == 91 or exhausted:
                self._latch_stop_intent('identifiable_translation_final_sample')
                self._mark('last_sample_raw_write_begin', clock=self.clock())
            self._sample_record(evidence)
            saved = True
            if row == 91 or exhausted:
                self._terminal_raw_recorded = True
                self._mark('last_sample_raw_write_return', clock=self.clock(), last_sequence=self._raw_prefix['last_sequence'])
            if row == 91:
                self.seal()
            elif self.plan is not None and row < 83:
                self._submit_index(0 if row == 0 else row)
            elif not row and index == c.LIMITS['init_physics']:
                raise ReferenceFailure('MOTION_START_ADMISSION_NOT_ESTABLISHED', 'No admissible fresh pair within four initialization intervals')
        except BaseException as exc:
            self._latch_stop_intent('identifiable_translation_first_failure')
            if evidence is not None and not saved and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE':
                # An independently validated source state is still a complete
                # acquisition when a physical response predicate rejects it.
                evidence['status'] = 'COMPLETE' if evidence.get('source_receipt') is not None else 'PARTIAL'
                evidence['protocol_status'] = 'FAIL'
                evidence['error'] = dict(type=type(exc).__name__, message=str(exc), category=getattr(exc, 'category', None),
                    details=plain(getattr(exc, 'details', {})))
                if evidence['status'] != 'COMPLETE':
                    evidence['decision'].update(other_admission_pass=None, complete_pass=None, ready=None)
                try:
                    self._mark('last_sample_raw_write_begin', clock=self.clock(), failure_prefix=True)
                    self._sample_record(evidence)
                    self._terminal_raw_recorded = True
                    self._mark('last_sample_raw_write_return', clock=self.clock(), failure_prefix=True,
                        last_sequence=self._raw_prefix['last_sequence'])
                except BaseException as secondary:
                    self.secondary_errors.append(dict(where='translation_partial_recording', type=type(secondary).__name__, message=str(secondary)))
            raise

    def _submit_index(self, index):
        self._guard()
        if (self.plan is None or self._pending_target is not None or index != self.target_attempts
                or not 0 <= index < 83 or self._submission_scope is not None):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Target submission is not the one scheduled index')
        target = np.array(self.plan['targets_xyzw'][index:index+1], dtype=np.float32, copy=True, order='C')
        indices = np.array([0], dtype=np.uint32)
        self._submission_scope = dict(index=index, target=target, indices=indices, used=False)
        try:
            self.backend.submit_carrier_target(target, indices)
        finally:
            self._submission_scope = None

    def submit(self, target, indices, invoke=None):
        self._guard()
        scope = self._submission_scope
        if (scope is None or scope['used'] or target is not scope['target'] or indices is not scope['indices']
                or invoke is not None or self.backend._carrier_scope is None):
            raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Native carrier setter lacks its exact one-use runtime scope')
        scope['used'] = True
        index = scope['index']
        packet = plain(input_snapshot(target, indices))
        packet['metadata']['body_path'] = self.backend.carrier_path
        if packet['target'] != self.plan['targets_xyzw'][index:index+1].tolist() or packet['indices'] != [0]:
            raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Carrier setter arguments differ from the frozen float32 plan')
        before = self._capture_context()
        origin = getattr(self, '_carrier_segment_origin', self._initial_post)
        expected = [origin+index+1, (origin+index+1)*c.H]
        record = dict(target_index=index, stage='IDENTITY' if index == 0 else 'MOVE' if index <= 80 else 'REPEAT_FINAL',
            submitted_input=packet, before_context=before, expected_consumption_clock=expected,
            plan_ref=copy.deepcopy(self._plan_ref))
        self.emit(dict(event='identifiable_translation_target_before', **record, clock=self.clock()))
        record['before_sequence'] = self._raw_prefix['last_sequence']
        self._guard()  # A durable before record can itself uncover a changed identity.
        self.target_attempts += 1
        self._last_target = dict(target_index=index, attempted=True, returned=False, exception=None,
            expected_consumption_clock=expected, before_context=before)
        try:
            returned = self.native.set_kinematic_targets(target, indices)
        except BaseException as exc:
            self.target_exceptions += 1
            self._last_target['exception'] = dict(type=type(exc).__name__, message=str(exc))
            self._latch_stop_intent('identifiable_translation_target_exception')
            self.emit(dict(event='identifiable_translation_target_exception', **record,
                after_context=self._capture_context(), error=copy.deepcopy(self._last_target['exception']),
                attempted=self.target_attempts, returned=self.target_returns, clock=self.clock()))
            raise ReferenceFailure('TARGET_API_REJECTED', str(exc)) from exc
        self.target_returns += 1
        self._last_target['returned'] = True
        self.emit(dict(event='identifiable_translation_target_return', **record, after_context=self._capture_context(),
            returned=returned, attempted=self.target_attempts, return_count=self.target_returns, clock=self.clock()))
        self._guard()
        self._native_error_check()
        if returned is False or self._capture_context() != before:
            raise ReferenceFailure('TARGET_API_REJECTED', 'Carrier target rejected or crossed its native owner identity')
        self._pending_target = index
        self.clocks['target_submitted_clock'] = copy.deepcopy(self.clock())
        return returned

    def perform_target(self):
        raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Source target callback is disabled for this explicit protocol')

    def _complete(self):
        return bool(self.baseline is not None and 2 <= self._initial_post <= 4
            and self.measurement_rows_complete == self.measured_intervals == 91
            and self.target_attempts == self.target_returns == self.responses == self.consumption_observations == 83
            and self.holds == 8 and self.central_rows_passed == 4 and self.target_exceptions == 0
            and self._pending_target is None and self._endpoint_checked and self.initialization_boundary_reached
            and self._durable_samples == self._complete_samples == self._initial_post+91
            and self._partial_samples == 0 and self._forbidden_writes_zero() and self.first_failure is None
            and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE')

    def _seal_owned(self):
        if self._seal_started:
            return
        self._latch_stop_intent('identifiable_translation_finished_or_failed')
        self._seal_started = True
        self._seal_attempts += 1
        self._sealed_post = self._post
        self._mark('compact_seal_begin', clock=self.clock(), attempt=self._seal_attempts)
        try:
            self._raw_prefix = plain(self._evidence_prefix())
            if (self._raw_prefix.get('schema') != PREFIX_SCHEMA or self._raw_prefix.get('failure') is not None
                    or not self._raw_prefix.get('last_sequence') or not self._raw_prefix.get('prefix_sha256')
                    or self._evidence_seal_status == 'EVIDENCE_SEAL_INCOMPLETE'):
                raise RuntimeError('Translation durable raw prefix is incomplete')
            self._acquisition_window_complete = self._complete()
            self._evidence_seal_status = 'SEALED'
            packet = self.summary()
            self.emit(dict(event='probe_sealed', probe=packet))
            self.sealed_probe = packet
            self._mark('compact_seal_return', clock=self.clock(),
                sealed_prefix_sequence=packet['raw_evidence_ref']['last_sequence'],
                sealed_prefix_bytes=packet['raw_evidence_ref']['byte_end'])
        except BaseException as exc:
            self._evidence_seal_status = 'EVIDENCE_SEAL_INCOMPLETE'
            record = dict(category='EVIDENCE_SEAL_INCOMPLETE', where='translation_probe_seal',
                type=type(exc).__name__, message=str(exc), clock=self.clock())
            if self.first_failure is None:
                self.first_failure = record
            else:
                self.secondary_errors.append(record)
            self._mark('compact_seal_exception', **record)
        finally:
            self._queue_stop('identifiable_translation_finished_or_failed')

    def summary(self):
        begin = time.perf_counter()
        self._summary_builds += 1
        ordinal = self._summary_builds
        self._mark('summary_build_begin', ordinal=ordinal, schema=SCHEMA)
        value = SequentialLegacyRuntime.summary(self)
        complete = self._complete()
        expected = self._initial_post+91 if self._initial_post is not None else 4
        guard = value['sequential_guard']
        guard['complete'] = bool(complete and guard['accepted_entries'] == guard['completed_exits'] == guard['last_exit_sequence'] == expected
            and guard['active_owner'] is None and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned']
            and not guard['rejections'] and not guard['exit_recording_errors'])
        value.update(schema=SCHEMA, profile=c.CANDIDATE, source_case_id=c.CASE,
            transfer_contract=self._transfer_manifest, status=c.PASS if complete else
                self.first_failure['category'] if self.first_failure else 'RUNNING',
            probe_evidence_complete=complete, phase_contract_observed=complete,
            drive_evidence_complete=complete, drive_target_capture_status=c.PASS if complete else c.PARTIAL,
            drive_evidence_sample_count=self._durable_samples, drive_evidence_complete_sample_count=self._complete_samples,
            drive_evidence_partial_sample_count=self._partial_samples, readiness_sample_count=self._durable_samples,
            readiness_qualified_sample_count=self._ready_samples, readiness_complete=self._ready_pair_seen,
            readiness_status='OBSERVED_PAIR' if self._ready_pair_seen else 'NOT_OBSERVED',
            acquisition_window_complete=self._acquisition_window_complete,
            actual_legacy_callback_expected=expected, sequential_contract_complete=guard['complete'],
            evidence_clocks=self.clocks, mounted_initialization=self._compact_initialization,
            mounted_observations=[], mounted_backend=self._compact_backend, mounted_writer=self._compact_writer,
            zero_runtime_target_writes=self.target_attempts == 0 and self._forbidden_writes_zero(),
            forbidden_runtime_writes_zero=self._forbidden_writes_zero(),
            mechanism_qualification=False, parking_qualification=False, cr12_full_transport_qualified=False,
            motion_qualification=False, limited_translation_protocol_pass=complete,
            motion_authorized=self.baseline is not None, compact_exit=True,
            q_ref_freeze='NOT_RUN', scanning='NOT_RUN', learning='NOT_RUN',
            evidence_seal_status=self._evidence_seal_status, raw_evidence_ref=self._raw_prefix,
            static_event_refs=self._static_refs,
            history_refs=dict(drive_evidence_samples='mounted_drive_evidence_sample',
                readiness_samples='mounted_drive_evidence_sample', preplay_composed_snapshot='mounted_preplay_composed_evidence',
                readiness_persistence='external_readiness_statistics_from_durable_samples'),
            identifiable_translation=dict(schema='cr12_identifiable_translation_execution_v1',
                admission_completed=self._initial_post, admission=self._admission, plan_ref=self._plan_ref,
                source_valid_samples=self._source_valid_count, original_pair_checks=self._original_pair_count,
                measurement_rows_attempted=self.measurement_rows_attempted, measurement_rows_complete=self.measurement_rows_complete,
                target_attempts=self.target_attempts, target_returns=self.target_returns, target_exceptions=self.target_exceptions,
                consumption_observations=self.consumption_observations, consumed_targets=self.responses,
                no_submission_intervals=self.holds, central_rows_passed=self.central_rows_passed,
                no_submission_readiness_qualified_observations=self.no_submission_qualified_observations,
                no_submission_readiness_consecutive_pairs=self.no_submission_qualified_pairs,
                pending_target=self._pending_target, last_target=self._last_target,
                endpoint_metrics=self.endpoint_metrics, last_response=self._last_response,
                raw_refs=dict(admission='identifiable_translation_admission', target_before='identifiable_translation_target_before',
                    target_return='identifiable_translation_target_return', target_exception='identifiable_translation_target_exception',
                    response='identifiable_translation_response')),
            sample_coverage=dict(expected=expected, durable=self._durable_samples, complete=self._complete_samples,
                partial=self._partial_samples, first_clock=self._first_sample_clock, last_clock=self._last_sample_clock),
            stop_intent=self._stop_intent_evidence,
            closeout_pending=dict(main_thread_stop=not self._seq_stop_returned, stopped_event=not self._stopped,
                source_shutdown='EXTERNAL_ENTRY_EVIDENCE', app_close='UNKNOWN', core_exit='EXTERNAL_SUPERVISOR_EVIDENCE'),
            compact_metrics=dict(summary_build_count=ordinal, full_history_summary_build_count=0,
                seal_attempt_count=self._seal_attempts, previous_summary_build_seconds=self._summary_build_seconds))
        value = plain(value)
        duration = time.perf_counter()-begin
        self._summary_build_seconds += duration
        self._mark('summary_build_return', ordinal=ordinal, schema=SCHEMA, duration_s=duration)
        return value

"""Task-derived planar route and fixed parking, on the existing serial owner.

All simulation scheduling, actual native reads and original hard guards remain
the inherited ports. This profile schedules 903 carrier targets, independently
records motion completion, and preserves the original fixed parking default.
The explicit observation profile records speed nonqualification until the same
fixed endpoint; it does not grant arm or Camera authority.
"""
from __future__ import annotations

import copy
import hashlib
import time
import numpy as np

import _cr12_task_station_planar_contract as c
import _cr12_task_station_acceleration_diagnostic_profile as diagnostic_profile
import _cr12_task_station_parking_observation_profile as observation_profile
import _cr12_root_body_twist_reread_profile as reread_profile
import _cr12_root_link_sleep_state_profile as sleep_profile
import _cr12_sleep_off_intervention_profile as sleep_off_profile
import _cr12_arm_positioning_profile as arm_profile
import _cr12_hold_camera_profile as hold_profile
import _cr12_lifecycle_reconnection_profile as lifecycle_profile
import _cr12_two_task_continuation_profile as two_task_profile
import _cr12_parking_observation_contract as parking_policy
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_pose_control as pc
from _cr12_carrier_reference_runtime import ReferenceRuntime, ReferenceFailure
from _cr12_compact_closeout_runtime import CompactMountedDriveRuntime, SCHEMA
from _cr12_identifiable_translation_runtime import (
    IdentifiableTranslationRuntime, TranslationGuardWriter, require,
)
from _cr12_mounted_transfer_runtime import plain
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
from _cr12_task_station_planar_adapter import TaskStationPlanarNumpyAdapter


class TaskStationPlanarRuntime(IdentifiableTranslationRuntime):
    """One profile, no additional view, physics loop, arm or authority port."""
    def __init__(self, *, candidate_contract=c, fixture_attempt_id,
                 readonly_handoff=None, sleep_state_query=None, sleep_body_path_encoder=None, **kwargs):
        if candidate_contract not in (c, diagnostic_profile, observation_profile, reread_profile, sleep_profile, sleep_off_profile, arm_profile,hold_profile,lifecycle_profile,two_task_profile) or not isinstance(fixture_attempt_id, str) or not fixture_attempt_id:
            raise ValueError('Explicit task station contract and fixture attempt identity required')
        self.fixture_attempt_id = fixture_attempt_id
        self._reread_profile = candidate_contract is reread_profile
        self._sleep_profile = candidate_contract is sleep_profile
        self._arm_positioning_profile = candidate_contract in (arm_profile,hold_profile,lifecycle_profile,two_task_profile)
        self._sleep_off_profile = candidate_contract in (sleep_off_profile, arm_profile,hold_profile,lifecycle_profile,two_task_profile)
        self._parking_observation_profile = candidate_contract in (observation_profile, reread_profile, sleep_profile, sleep_off_profile, arm_profile,hold_profile,lifecycle_profile,two_task_profile)
        self._diagnostic_profile = candidate_contract in (diagnostic_profile, observation_profile, reread_profile, sleep_profile, sleep_off_profile, arm_profile,hold_profile,lifecycle_profile,two_task_profile)
        self.validated_source_tail = []
        self._sleep_state_query = sleep_state_query
        self._sleep_body_path_encoder = sleep_body_path_encoder
        self._sleep_cache = self._sleep_trigger_clock = self._sleep_last_row = None
        self._sleep_endpoint = False
        self._sleep_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
        self._sleep_source_status = 'NOT_RUN'
        self._sleep_execution_error = None
        self._sleep_off_cache = self._sleep_off_current_row = None
        self._sleep_off_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
        self._reread_cache = None
        self._reread_trigger_clock = None
        self._reread_endpoint = False
        self._reread_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
        self._reread_source_status = 'NOT_RUN'
        self._reread_last_row = None
        self._reread_execution_error = None
        self._acceleration_accumulator = (acceleration.AccelerationAccumulator(fixture_attempt_id,
            profile=candidate_contract.CANDIDATE)
            if self._diagnostic_profile else None)
        self._active_acceleration_scope = self._last_acceleration_result = None
        self._acceleration_interval_ref = self._first_model_deviation = None
        self._acceleration_first_ref = None
        self._acceleration_durable_intervals = 0
        self._current_native_ref = self._previous_native_ref = None
        self.readonly_handoff = readonly_handoff
        self.request = self._request_frozen = None
        self.baseline = self.plan = self.stop_baseline = None
        self._previous_valid = self._previous_receipt = None
        self._admission = self._plan_ref = None
        self._submission_scope = self._pending_target = self._last_target = None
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
        self.motion_completed_fact = None
        self.parking = dict(passed=False, count=0, attempted_count=0,
            first_clock=None, last_clock=None, first_failure=None, status='NOT_ESTABLISHED')
        if self._parking_observation_profile:
            self.parking = parking_policy.initial_state()
        self.first_analysis_error = None
        self.handoff = dict(status='NOT_ESTABLISHED', snapshot_ref=None, preview_status='NOT_RUN')
        CompactMountedDriveRuntime.__init__(self, candidate_contract=candidate_contract, **kwargs)
        self.sample_limit = candidate_contract.SOURCE_LIMIT if self._arm_positioning_profile else c.SOURCE_LIMIT

    def _measurement_limit(self):
        return self.contract.MEASUREMENT_COUNT if getattr(self, '_arm_positioning_profile', False) else c.MEASUREMENT_COUNT

    def _remember_validated_source(self, sample, receipt, source_ref, record_ref, drive_targets):
        """Current run's last two complete source tuples; no external cache route."""
        if not getattr(self.contract,'TWO_TASK_CONTINUATION',False): return
        if not isinstance(receipt,dict) or receipt.get('clock')!=list(sample['clock']):
            raise ReferenceFailure('SOURCE_TAIL_INVALID','Complete current source receipt required')
        if not isinstance(source_ref,dict) or source_ref.get('clock')!=list(sample['clock']):
            raise ReferenceFailure('SOURCE_TAIL_INVALID','Original current source reference required')
        if self.validated_source_tail:
            previous=self.validated_source_tail[-1]['sample']
            if (sample['clock'][0]!=previous['clock'][0]+1
                or abs(sample['clock'][1]-previous['clock'][1]-c.H)>c.TIME_TOLERANCE_S
                or plain(sample['identity'])!=plain(previous['identity'])
                or plain(sample['carrier']['identity'])!=plain(previous['carrier']['identity'])):
                raise ReferenceFailure('SOURCE_TAIL_INVALID','Validated source history is not adjacent in the same views')
        self.validated_source_tail.append(copy.deepcopy(dict(sample=sample,source_receipt=receipt,
            source_ref=source_ref,record_ref=record_ref,drive_targets=drive_targets)))
        self.validated_source_tail=self.validated_source_tail[-2:]

    def _sample_record(self, evidence):
        super()._sample_record(evidence)
        if evidence.get('status')=='COMPLETE':
            self._remember_validated_source(evidence['sample'],evidence['source_receipt'],self._current_native_ref,
                dict(event='mounted_drive_evidence_sample',journal_sequence=self._raw_prefix['last_sequence'],
                    clock=list(evidence['sample']['clock'])),evidence.get('drive_targets'))

    def _continues_after_prefix(self):
        """Only the explicit positioning subclass owns a continuous phase switch."""
        return False

    def _prefix_complete(self, sample, evidence):
        raise ReferenceFailure('ARM_TRANSFER_NOT_ESTABLISHED', 'No active continuation is installed')

    def _guard(self):
        identity = super()._guard()
        if self._request_frozen is not None and self.request != self._request_frozen:
            raise ReferenceFailure('TASK_SOURCE_AND_REQUEST_BINDING_FAILED', 'Frozen fixture request changed')
        return identity

    def _physics(self, kind, dt):
        ReferenceRuntime._physics(self, kind, dt)
        counts = self.physics_counts()
        if counts['measurement_completed'] > self._measurement_limit():
            self.fail(ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE',
                'Task station measurement budget exceeded'), where='physics_'+kind)
        if kind == 'post' and self._sealed_post is not None and self._post > self._sealed_post:
            self.clocks['drain_end_clock'] = copy.deepcopy(self.clock())

    def emit(self, row):
        # Inherited one-use setter writes exactly the old before/return packet.
        # Project its event name and stage only for this explicitly selected case.
        event = row.get('event', '')
        if event.startswith('identifiable_translation_'):
            row = dict(row, event=event.replace('identifiable_translation_', 'task_station_planar_', 1))
        if row.get('event') in ('task_station_planar_target_before',
                'task_station_planar_target_return', 'task_station_planar_target_exception'):
            index = row['target_index']
            row['stage'] = 'IDENTITY' if index == 0 else 'MOVE' if index <= c.N else 'REPEAT_FINAL'
        super().emit(row)
        if self._diagnostic_profile and row.get('event') == 'mounted_native_sample':
            self._current_native_ref = dict(event='mounted_native_sample',
                journal_sequence=self._raw_prefix['last_sequence'], clock=list(row['sample']['clock']))
        if row.get('event') in ('task_station_planar_request', 'task_station_planar_admission',
                'task_station_planar_arm_targets_frozen', 'task_station_planar_motion_complete',
                'task_station_planar_handoff', 'task_station_planar_analysis_failure'):
            self._static_refs[row['event']] = dict(event=row['event'],
                journal_sequence=self._raw_prefix['last_sequence'])

    def _acceleration_scope(self, sample, row):
        """Only the already admitted next boundary can select diagnostic disposition."""
        if not self._diagnostic_profile or row == 0:
            return None
        if (self.baseline is None or self._initial_post is None or self._admission is None
                or self._admission.get('passed') is not True or not 1 <= row <= self._measurement_limit()
                or self._previous_native_ref is None or self._current_native_ref is None):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Acceleration diagnostics require the admitted source interval')
        phase_context=(copy.deepcopy(self._feedback_phase_context)
            if getattr(self.contract,'HOLD_CAMERA',False) and row>1023 else {})
        return dict(policy_version=acceleration.VERSION, profile=self.contract.CANDIDATE,
            attempt_id=self.fixture_attempt_id, row=row,
            phase=acceleration.phase_for_row(row, profile=self.contract.CANDIDATE,**(
                {'phase_context':phase_context} if phase_context else {})),
            baseline_clock=list(self.baseline['clock']),
            admission_ref=copy.deepcopy(self._static_refs['task_station_planar_admission']),
            expected_articulation_identity=copy.deepcopy(self.baseline['identity']),
            expected_carrier_identity=copy.deepcopy(self.baseline['carrier']['identity']),
            raw_refs=dict(previous=copy.deepcopy(self._previous_native_ref),
                current=copy.deepcopy(self._current_native_ref)),**phase_context)

    def _record_acceleration(self, result):
        """One durable fact per interval; repeated numerical consumers only refer to it."""
        result = plain(result)
        if result == self._last_acceleration_result:
            return copy.deepcopy(self._acceleration_interval_ref)
        self._guard()
        new_events = self._acceleration_accumulator.observe(result)
        first_event = bool(new_events and self._first_model_deviation is None)
        if first_event:
            self._first_model_deviation = dict(evidence=copy.deepcopy(new_events[0]), raw_ref=None)
        self.emit(dict(event='task_station_planar_acceleration_interval',
            observation=result, clock=self.clock()))
        reference = dict(event='task_station_planar_acceleration_interval',
            journal_sequence=self._raw_prefix['last_sequence'],
            row=self._active_acceleration_scope['row'],
            clock=list(self._current_native_ref['clock']))
        self._last_acceleration_result = result
        self._acceleration_interval_ref = reference
        self._acceleration_durable_intervals += 1
        if self._acceleration_first_ref is None:
            self._acceleration_first_ref = copy.deepcopy(reference)
        if first_event:
            self._first_model_deviation['raw_ref'] = copy.deepcopy(reference)
        return copy.deepcopy(reference)

    def _acceleration_summary(self):
        if not self._diagnostic_profile:
            return None
        return dict(self._acceleration_accumulator.summary(),
            policy_version=acceleration.VERSION, profile=self.contract.CANDIDATE,
            attempt_id=self.fixture_attempt_id,
            durable_interval_count=self._acceleration_durable_intervals,
            first_interval_ref=copy.deepcopy(self._acceleration_first_ref),
            last_interval_ref=copy.deepcopy(self._acceleration_interval_ref),
            first_model_deviation_ref=(copy.deepcopy(self._first_model_deviation['raw_ref'])
                if self._first_model_deviation else None),
            history_event='task_station_planar_acceleration_interval',
            qualification_scope='evaluated native intervals; not a source/consumption or safety certificate')

    def _receipt(self, sample):
        receipt = super()._receipt(sample)
        if self._diagnostic_profile:
            measured = self._active_acceleration_scope is not None
            receipt['acceleration'] = dict(policy_version=acceleration.VERSION,
                profile=self.contract.CANDIDATE,
                policy=acceleration.RECORD_MODEL_BUDGET_EVENT if measured else acceleration.STOP_ON_MODEL_BUDGET,
                disposition='MEASURED_AND_DURABLY_RECORDED_NOT_ASSERTED_WITHIN_BUDGET' if measured
                    else 'ORIGINAL_FRESH_CHECKS; FIRST_SAMPLE_HAS_NO_PREVIOUS_PAIR',
                interval_ref=copy.deepcopy(self._acceleration_interval_ref) if measured else None)
            if measured and (self._acceleration_interval_ref is None
                    or self._acceleration_interval_ref['clock'] != list(sample['clock'])):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                    'No durable acceleration interval for source receipt')
        return receipt

    def _sample_backend_summary(self):
        result = super()._sample_backend_summary()
        if result is not None:
            result['frozen_targets_ref'] = 'task_station_planar_arm_targets_frozen'
            self._compact_backend = copy.deepcopy(result)
        return result

    def _reread_summary(self):
        """Cached diagnostic evidence only; never revisit native buffers here."""
        value = copy.deepcopy(self._reread_cache or {})
        triggered = self._reread_trigger_clock is not None
        value.update(profile=self.contract.CANDIDATE,
            trigger_status='OBSERVED' if triggered else 'NOT_REPRODUCED'
                if self._reread_last_row == c.MEASUREMENT_COUNT and self._reread_source_status == 'COMPLETE'
                and self.measurement_rows_complete == c.MEASUREMENT_COUNT else 'NOT_REACHED',
            trigger_clock=copy.deepcopy(self._reread_trigger_clock),
            original_guard=copy.deepcopy(self._reread_original_guard),
            original_source_status=self._reread_source_status,
            original_execution_error=copy.deepcopy(self._reread_execution_error),
            endpoint_reached=self._reread_endpoint,
            observation_range_entered=self._reread_last_row is not None,
            planned_source_limit=c.SOURCE_LIMIT,
            planned_legacy_callback_expected=(self._initial_post+c.MEASUREMENT_COUNT
                if self._initial_post is not None else None))
        value.setdefault('transaction_status', 'NOT_RUN')
        value.setdefault('triggered', triggered)
        value['stop_reason'] = ('DIAGNOSTIC_ENDPOINT' if self._reread_endpoint else
            'DIAGNOSTIC_INCONCLUSIVE' if value['transaction_status'] == 'PARTIAL' else
            'ORIGINAL_EXECUTION_FAILURE' if self.first_failure is not None or self._reread_execution_error is not None else
            'NOT_REPRODUCED_IN_THIS_RUN' if value['trigger_status'] == 'NOT_REPRODUCED' else None)
        return value

    def _observe_reread(self, sample, row, evidence):
        if not self._reread_profile or not c.TARGET_COUNT <= row <= c.MEASUREMENT_COUNT:
            return False
        self._reread_last_row = row
        self._reread_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
        self._reread_source_status = 'NOT_RUN'
        result = self.backend.observe_root_body_reread(sample, relative_row=row,
            baseline_completed=self._initial_post, native_sample_ref=self._current_native_ref)
        self._reread_cache = plain(self.backend.root_body_reread_summary())
        if result.get('triggered'):
            self._reread_trigger_clock = list(sample['clock'])
        evidence['root_body_twist_reread'] = self._reread_summary()
        if result.get('triggered') and (result.get('transaction_status') != 'COMPLETE'
                or result.get('original_sample_unchanged') is not True or result.get('context_valid') is not True):
            error = ReferenceFailure('ROOT_BODY_TWIST_REREAD_INCONCLUSIVE',
                'Fixed diagnostic reread was partial; original writer was not executed')
            error.details = plain(result.get('error') or result)
            raise error
        return bool(result.get('triggered'))

    def _reread_writer_check(self, sample, reference, writer_kwargs):
        return self._recorded_writer_check(sample, reference, writer_kwargs, '_reread_original_guard')

    def _sleep_writer_check(self, sample, reference, writer_kwargs):
        return self._recorded_writer_check(sample, reference, writer_kwargs, '_sleep_original_guard')

    def _sleep_off_writer_check(self, sample, reference, writer_kwargs):
        return self._recorded_writer_check(sample, reference, writer_kwargs, '_sleep_off_original_guard')

    def _recorded_writer_check(self, sample, reference, writer_kwargs, guard_attribute):
        """Observe real original counters; no CPU comparison stands in for a guard."""
        before = copy.deepcopy(self.writer.check_counts)
        try:
            result = self.writer.check_next(sample, reference, **writer_kwargs)
        except BaseException as exc:
            after = copy.deepcopy(self.writer.check_counts)
            details = plain(getattr(exc, 'details', {}))
            setattr(self, guard_attribute, dict(
                root_body_status='PASSED' if after.get('root_body', 0) > before.get('root_body', 0)
                    else 'FAILED' if details.get('metric') == 'root_body_twist_max_abs' else 'NOT_RUN',
                writer_status='FAILED', writer_checks_before=before, writer_checks_after=after,
                error=dict(type=type(exc).__name__, message=str(exc), category=getattr(exc, 'category', None), details=details)))
            raise
        setattr(self, guard_attribute, dict(root_body_status='PASSED', writer_status='PASSED',
            writer_checks_before=before, writer_checks_after=copy.deepcopy(self.writer.check_counts), error=None))
        return result

    def _sleep_summary(self):
        """Cached query facts and original source disposition; no native calls."""
        value = copy.deepcopy(self._sleep_cache or {})
        triggered = self._sleep_trigger_clock is not None
        value.update(profile=self.contract.CANDIDATE,
            trigger_status='OBSERVED' if triggered else 'NOT_REPRODUCED'
                if self._sleep_last_row == c.MEASUREMENT_COUNT and self._sleep_source_status == 'COMPLETE'
                and self.measurement_rows_complete == c.MEASUREMENT_COUNT else 'NOT_REACHED',
            trigger_clock=copy.deepcopy(self._sleep_trigger_clock),
            original_guard=copy.deepcopy(self._sleep_original_guard),
            original_source_status=self._sleep_source_status,
            original_execution_error=copy.deepcopy(self._sleep_execution_error),
            endpoint_reached=self._sleep_endpoint,
            observation_range_entered=self._sleep_last_row is not None,
            planned_source_limit=c.SOURCE_LIMIT,
            planned_legacy_callback_expected=(self._initial_post+c.MEASUREMENT_COUNT
                if self._initial_post is not None else None))
        value.setdefault('transaction_status', 'NOT_RUN')
        value.setdefault('sleep_query', 'NOT_RUN')
        value.setdefault('sleep_state', 'UNKNOWN')
        value.setdefault('triggered', triggered)
        value['stop_reason'] = ('DIAGNOSTIC_ENDPOINT' if self._sleep_endpoint else
            'CONTEXT_OR_NATIVE_FAILURE' if triggered and value.get('original_guard_allowed') is False else
            'ORIGINAL_EXECUTION_FAILURE' if self.first_failure is not None or self._sleep_execution_error is not None else
            'NOT_REPRODUCED_IN_THIS_RUN' if value['trigger_status'] == 'NOT_REPRODUCED' else None)
        return value

    def _observe_sleep(self, sample, row, evidence):
        if not getattr(self, '_sleep_profile', False) or not c.TARGET_COUNT <= row <= c.MEASUREMENT_COUNT:
            return False
        self._sleep_last_row = row
        self._sleep_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
        self._sleep_source_status = 'NOT_RUN'
        result = self.backend.observe_sleep_state(sample, relative_row=row,
            baseline_completed=self._initial_post, native_sample_ref=self._current_native_ref)
        self._sleep_cache = plain(self.backend.sleep_state_summary())
        if result.get('triggered'):
            self._sleep_trigger_clock = list(sample['clock'])
        evidence['root_link_sleep_state'] = self._sleep_summary()
        # UNKNOWN is optional diagnostic information. Only an actually invalid
        # context/native failure or sample mutation prevents the original guard.
        if result.get('triggered') and (result.get('original_guard_allowed') is not True
                or result.get('original_sample_unchanged') is not True):
            error = ReferenceFailure('ROOT_LINK_SLEEP_STATE_CONTEXT_INVALID',
                'Diagnostic context or native state invalid; original writer was not executed')
            error.details = plain(result.get('error') or result)
            raise error
        return bool(result.get('triggered'))

    def _submit_index(self, index):
        self._guard()
        if (self.plan is None or self._pending_target is not None or index != self.target_attempts
                or not 0 <= index < c.TARGET_COUNT or self._submission_scope is not None):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                'Task station target is not the one scheduled index')
        target = np.array(self.plan['targets_xyzw'][index:index+1], dtype=np.float32, copy=True, order='C')
        indices = np.array([0], dtype=np.uint32)
        self._submission_scope = dict(index=index, target=target, indices=indices, used=False)
        try:
            self.backend.submit_carrier_target(target, indices)
        finally:
            self._submission_scope = None

    def _sleep_off_summary(self):
        from _cr12_sleep_off_observation import SleepOffObservations
        value = copy.deepcopy(self._sleep_off_cache) if self._sleep_off_cache is not None else SleepOffObservations().summary()
        value.update(profile=self.contract.CANDIDATE, original_execution_complete=self._complete(),
            early_diagnostic_endpoint=False, control_authority='NONE', actual_arm_enable=False)
        return value

    def _observe_sleep_off(self, sample, row, evidence):
        if not getattr(self, '_sleep_off_profile', False) or not c.TARGET_COUNT <= row <= c.MEASUREMENT_COUNT:
            return False
        result = self.backend.observe_sleep_off(sample, relative_row=row,
            baseline_completed=self._initial_post, native_sample_ref=self._current_native_ref)
        self._sleep_off_cache = plain(self.backend.sleep_off_observations_summary())
        evidence['sleep_off_comparison_observed'] = result.get('comparison_observed') is True
        if result.get('triggered'):
            self._sleep_off_current_row = row
            evidence['sleep_off_observation'] = plain(result)
            if (result.get('original_guard_allowed') is not True
                    or result.get('original_sample_unchanged') is not True):
                error = ReferenceFailure('ROOT_LINK_SLEEP_STATE_CONTEXT_INVALID',
                    'Scheduled sleep observation context or native state invalid; original writer was not executed')
                error.details = plain(result.get('error') or result)
                raise error
        # A selected query is metadata, never an execution endpoint. The caller
        # only uses this flag to attach actual original guard/source evidence.
        return bool(result.get('triggered'))

    def _record_sleep_off_outcome(self, row, evidence, error=None):
        if (not getattr(self, '_sleep_off_profile', False)
                or self._sleep_off_current_row != row or evidence is None):
            return
        failure = None if error is None else dict(type=type(error).__name__, message=str(error),
            category=getattr(error, 'category', None), details=plain(getattr(error, 'details', {})))
        point = self.backend.record_sleep_off_original(row, guard=self._sleep_off_original_guard,
            source_status='COMPLETE' if evidence.get('source_receipt') is not None else 'PARTIAL', error=failure)
        self._sleep_off_cache = plain(self.backend.sleep_off_observations_summary())
        evidence['sleep_off_observation'] = plain(point)

    def _create_request(self):
        from _cr12_task_station_planar_handoff import make_fixture_request
        self.request = make_fixture_request(self.backend.model, self.fixture_attempt_id,
            profile=self.contract.CANDIDATE)
        self._request_frozen = copy.deepcopy(self.request)
        self.emit(dict(event='task_station_planar_request', request=plain(self.request), clock=self.clock()))

    def _record_parking(self, sample, evidence, row):
        if getattr(self, '_parking_observation_profile', False):
            return self._record_parking_observation(sample, evidence, row)
        if (self._pending_target is not None or self.target_attempts != c.TARGET_COUNT
                or self.responses != c.TARGET_COUNT or self._last_target.get('consumed') is not True
                or self.parking['first_failure'] is not None or self.parking['count'] != row-c.TARGET_COUNT):
            raise ReferenceFailure('FIXED_WINDOW_PARK_NOT_ESTABLISHED',
                'Fixed parking requires consumed final target and its uninterrupted prefix')
        result = c.parking_metrics(sample, row=row, baseline_clock=self.baseline['clock'],
            previous_parking_clock=self.parking['last_clock'])
        evidence['parking'] = plain(result)
        self.parking['attempted_count'] += 1
        if self.parking['first_clock'] is None:
            self.parking['first_clock'] = list(sample['clock'])
        if result['passed']:
            self.parking['count'] += 1
            self.parking['last_clock'] = list(sample['clock'])
            self.parking['passed'] = self.parking['count'] == c.PARK_COUNT
            self.parking['status'] = 'PASS' if self.parking['passed'] else 'PREFIX_ONLY'
        else:
            self.parking['status'] = 'NOT_ESTABLISHED'
            self.parking['first_failure'] = dict(row=row, clock=list(sample['clock']), evidence=plain(result))
        self.emit(dict(event='task_station_planar_parking', row=row, evidence=plain(result),
            window=copy.deepcopy(self.parking), clock=self.clock()))
        require(result, 'FIXED_WINDOW_PARK_NOT_ESTABLISHED', 'Fixed parking sample rejected; no sliding window')

    def _record_parking_observation(self, sample, evidence, row):
        if (self._pending_target is not None or self.target_attempts != c.TARGET_COUNT
                or self.responses != c.TARGET_COUNT or self._last_target.get('consumed') is not True
                or self.parking['first_hard_failure'] is not None
                or self.parking['observed_count'] != row-c.TARGET_COUNT):
            raise ReferenceFailure('FIXED_WINDOW_PARK_NOT_ESTABLISHED',
                'Fixed observation requires consumed final target and its uninterrupted observed prefix')
        result = c.parking_metrics(sample, row=row, baseline_clock=self.baseline['clock'],
            previous_parking_clock=self.parking['last_observed_clock'], parking_policy=parking_policy.VERSION)
        evidence['parking'] = plain(result)
        self.parking = parking_policy.advance(self.parking, result)
        self.emit(dict(event='task_station_planar_parking', row=row, evidence=plain(result),
            window=copy.deepcopy(self.parking), clock=self.clock()))
        # Only the exact four speed predicates receive observational disposition.
        require(result, 'FIXED_WINDOW_PARK_NOT_ESTABLISHED', 'Fixed parking observation hard predicate failed')

    def _readonly_export(self, sample, evidence):
        if getattr(self, '_parking_observation_profile', False):
            return self._readonly_analysis(sample, evidence)
        from _cr12_task_station_planar_handoff import export_readonly_handoff
        self._guard()
        before_context = self._capture_context()
        before_controller = copy.deepcopy(self.backend.controller_state())
        if not (self.parking['passed'] and self.parking['count'] == c.PARK_COUNT
                and self.motion_completed_fact is not None and self._pending_target is None
                and self._last_target['target_index'] == c.TARGET_COUNT-1
                and self._last_target.get('consumed') is True):
            raise ReferenceFailure('READONLY_HANDOFF_NOT_ESTABLISHED', 'Handoff lacks current fixed-window facts')
        operation = self.readonly_handoff or export_readonly_handoff
        diagnostic_inputs = (dict(acceleration_diagnostics=self._acceleration_summary())
            if self._diagnostic_profile else {})
        result = operation(copy.deepcopy(sample), model=self.backend.model, request=copy.deepcopy(self.request),
            controller=copy.deepcopy(before_controller),
            initial_controller=copy.deepcopy(self.backend._readiness_state),
            drive_targets=copy.deepcopy(evidence['drive_targets']),
            frozen_targets=copy.deepcopy(self.backend.frozen_targets),
            baseline_completed=self._initial_post, last_target=copy.deepcopy(self._last_target),
            pending_target=self._pending_target, parking=copy.deepcopy(self.parking),
            source_receipt=copy.deepcopy(evidence['source_receipt']), context=copy.deepcopy(before_context),
            joint_limits=copy.deepcopy(self.backend.parameter_admission['joints']['get_dof_limits']),
            **diagnostic_inputs)
        self._guard()
        if self._capture_context() != before_context or self.backend.controller_state() != before_controller:
            raise ReferenceFailure('READONLY_HANDOFF_NOT_ESTABLISHED', 'Read-only preview changed owner or runtime controller')
        self.emit(dict(event='task_station_planar_handoff', evidence=plain(result), clock=self.clock()))
        self.handoff = dict(status=result['status'], snapshot_ref=dict(event='task_station_planar_handoff',
            journal_sequence=self._raw_prefix['last_sequence']),
            preview_status=result['preview']['status'])
        evidence['handoff'] = copy.deepcopy(self.handoff)

    def _readonly_analysis(self, sample, evidence):
        from _cr12_task_station_planar_handoff import export_readonly_analysis
        self._guard()
        before_context = self._capture_context()
        before_controller = copy.deepcopy(self.backend.controller_state())
        if not (self.parking['observed_complete'] and self.parking['observed_count'] == c.PARK_COUNT
                and self.parking['first_hard_failure'] is None and self.motion_completed_fact is not None
                and self._pending_target is None and self._last_target['target_index'] == c.TARGET_COUNT-1
                and self._last_target.get('consumed') is True):
            raise ReferenceFailure('READONLY_ANALYSIS_SOURCE_INVALID',
                'Analysis lacks current complete observation and final consumption facts')
        operation = self.readonly_handoff or export_readonly_analysis
        result = error = None
        try:
            result = operation(copy.deepcopy(sample), model=self.backend.model, request=copy.deepcopy(self.request),
                controller=copy.deepcopy(before_controller),
                initial_controller=copy.deepcopy(self.backend._readiness_state),
                drive_targets=copy.deepcopy(evidence['drive_targets']),
                frozen_targets=copy.deepcopy(self.backend.frozen_targets),
                baseline_completed=self._initial_post, last_target=copy.deepcopy(self._last_target),
                pending_target=self._pending_target, parking=copy.deepcopy(self.parking),
                source_receipt=copy.deepcopy(evidence['source_receipt']), context=copy.deepcopy(before_context),
                joint_limits=copy.deepcopy(self.backend.parameter_admission['joints']['get_dof_limits']),
                acceleration_diagnostics=self._acceleration_summary())
            if (not isinstance(result, dict) or not isinstance(result.get('status'), str)
                    or 'snapshot' not in result or not isinstance(result.get('preview'), dict)
                    or not isinstance(result['preview'].get('status'), str)):
                raise ValueError('Read-only analysis returned an invalid result schema')
        except Exception as exc:
            if getattr(exc, 'category', None) == 'READONLY_ANALYSIS_SOURCE_INVALID':
                raise
            error = dict(type=type(exc).__name__, message=str(exc), category=getattr(exc, 'category', None))
        self._guard()
        if self._capture_context() != before_context or self.backend.controller_state() != before_controller:
            raise ReferenceFailure('READONLY_ANALYSIS_SOURCE_INVALID', 'Read-only analysis changed owner or runtime controller')
        if error is not None:
            self.emit(dict(event='task_station_planar_analysis_failure', error=error, clock=self.clock()))
            reference = dict(event='task_station_planar_analysis_failure',
                journal_sequence=self._raw_prefix['last_sequence'])
            self.first_analysis_error = dict(error=copy.deepcopy(error), raw_ref=copy.deepcopy(reference))
            self.handoff = dict(status='READONLY_ANALYSIS_ERROR', snapshot_ref=None,
                analysis_ref=None, preview_status='NOT_RUN', error_ref=reference)
        else:
            self.emit(dict(event='task_station_planar_handoff', evidence=plain(result), clock=self.clock()))
            reference = dict(event='task_station_planar_handoff', journal_sequence=self._raw_prefix['last_sequence'])
            self.handoff = dict(status=result['status'], analysis_ref=reference,
                snapshot_ref=copy.deepcopy(reference) if result['snapshot'] is not None else None,
                preview_status=result['preview']['status'], error_ref=None)
            if result['status'] == 'READONLY_ANALYSIS_ERROR' or result['preview']['status'] == 'CPU_PREVIEW_ERROR':
                self.first_analysis_error = dict(error=plain(result.get('error') or result['preview']['error']),
                    raw_ref=copy.deepcopy(reference))
        evidence['handoff'] = copy.deepcopy(self.handoff)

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
        evidence, saved, reread_triggered, sleep_triggered = None, False, False, False
        sleep_off_queried = False
        if getattr(self, '_sleep_off_profile', False):
            self._sleep_off_current_row = None
            self._sleep_off_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
        if self._reread_profile and row >= c.TARGET_COUNT:
            self._reread_last_row = row
            self._reread_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
            self._reread_source_status = 'NOT_RUN'
        if getattr(self, '_sleep_profile', False) and row >= c.TARGET_COUNT:
            self._sleep_last_row = row
            self._sleep_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
            self._sleep_source_status = 'NOT_RUN'
        self._active_acceleration_scope = None
        if self._diagnostic_profile:
            self._current_native_ref = None
        try:
            current = self._read('task_station_planar_pre_write')
            self._phase = current['clock']['phase']
            self._current = copy.deepcopy(current)
            self.last_observed_callback = index
            if self.backend is None:
                self.backend = self.backend_factory(self)
                if not isinstance(self.backend, TaskStationPlanarNumpyAdapter) or self.backend.sample_limit != self.sample_limit:
                    raise ReferenceFailure('MOUNTED_BACKEND_NOT_ESTABLISHED', 'Explicit task station adapter required')
                self.backend.source_snapshot = copy.deepcopy(self.preplay_composed_snapshot)
                self.backend.capture_context = self._capture_context
                if self._reread_profile:
                    self.backend.enable_root_body_reread(profile=self.contract.CANDIDATE,
                        attempt_id=self.fixture_attempt_id, context_now=self._capture_context,
                        event_ref=lambda event: dict(event=event,
                            journal_sequence=self._raw_prefix['last_sequence']))
                if self._sleep_profile:
                    self.backend.enable_sleep_state_diagnostic(profile=self.contract.CANDIDATE,
                        attempt_id=self.fixture_attempt_id, context_now=self._capture_context,
                        event_ref=lambda event: dict(event=event,
                            journal_sequence=self._raw_prefix['last_sequence']),
                        query_sleep=self._sleep_state_query, encode_body_path=self._sleep_body_path_encoder,
                        severe_error=self._native_error_check)
                if self._sleep_off_profile:
                    self.backend.enable_sleep_off_observations(profile=self.contract.CANDIDATE,
                        attempt_id=self.fixture_attempt_id, context_now=self._capture_context,
                        event_ref=lambda event: dict(event=event,
                            journal_sequence=self._raw_prefix['last_sequence']),
                        query_sleep=self._sleep_state_query, encode_body_path=self._sleep_body_path_encoder,
                        severe_error=self._native_error_check)
                self.readiness_admission = self.backend.initialize()
                sample = self.readiness_admission['first_sample']
                self.writer = TranslationGuardWriter(self.backend.provider)
                self.backend.start_controller(sample)
                self._create_request()
            else:
                sample = self.backend.provider.read()
            evidence = dict(status='PARTIAL', phase='MEASUREMENT' if row else 'INITIALIZATION',
                relative_row=row, sample=sample, carrier_actual=current, decision=self._decision(sample),
                controller=self.backend.controller_state(), checks={}, drive_targets=None,
                source_receipt=None, original_motion=None, response=None, parking=None, handoff=None)
            if self.request != self._request_frozen:
                raise ReferenceFailure('TASK_SOURCE_AND_REQUEST_BINDING_FAILED', 'Frozen fixture request changed')
            evidence['checks'] = self._mounted_checks(sample, index)
            evidence['controller'] = self.backend.check_passive(sample)
            evidence['drive_targets'] = self.backend.capture_drive_targets(sample, self.preplay_composed_snapshot)
            # The first full source read and every already-executed independent
            # hard guard precede the opt-in diagnostic. Its values never replace
            # the copied business sample passed to the original writer below.
            reread_triggered = self._observe_reread(sample, row, evidence)
            sleep_triggered = self._observe_sleep(sample, row, evidence)
            sleep_off_queried = self._observe_sleep_off(sample, row, evidence)
            diagnostic_triggered = reread_triggered or sleep_triggered
            if self._previous_valid is not None:
                self._active_acceleration_scope = self._acceleration_scope(sample, row)
                diagnostic_kwargs = (dict(acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
                    acceleration_scope=self._active_acceleration_scope)
                    if self._active_acceleration_scope is not None else {})
                target = None if not row else self.plan['targets_xyzw'][min(row-1, c.TARGET_COUNT-1)]
                reference = self.writer.initial['root_pose'] if target is None else pc.pose_from_wxyz(
                    target[:3], target[[6, 3, 4, 5]])
                writer_kwargs = dict(no_submission=row > c.TARGET_COUNT)
                if diagnostic_kwargs:
                    writer_kwargs.update(diagnostic_kwargs, acceleration_sink=self._record_acceleration)
                evidence['original_motion'] = (self._sleep_off_writer_check(sample, reference, writer_kwargs)
                    if sleep_off_queried else self._sleep_writer_check(sample, reference, writer_kwargs)
                    if getattr(self, '_sleep_profile', False) and row >= c.TARGET_COUNT else
                    self._reread_writer_check(sample, reference, writer_kwargs)
                    if self._reread_profile and row >= c.TARGET_COUNT else
                    self.writer.check_next(sample, reference, **writer_kwargs))
                pair = c.pair_metrics(self._previous_valid, sample, **diagnostic_kwargs)
                evidence['original_motion']['same_point_pair'] = plain(pair)
                require(pair, 'ORIGINAL_MOTION_GUARD_FAILURE', 'Original same-point pair checks failed')
                self._original_pair_count += 1
            if not self._forbidden_writes_zero():
                raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Joint/controller/state mutation detected')
            evidence['source_receipt'] = self._receipt(sample)
            if self._reread_profile and row >= c.TARGET_COUNT:
                self._reread_source_status = 'COMPLETE'
            if getattr(self, '_sleep_profile', False) and row >= c.TARGET_COUNT:
                self._sleep_source_status = 'COMPLETE'
            if self._active_acceleration_scope is not None:
                evidence['acceleration_interval_ref'] = copy.deepcopy(self._acceleration_interval_ref)
            self._source_valid_count += 1
            if row:
                if row <= c.TARGET_COUNT:
                    if self._pending_target != row-1:
                        raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Target consumption mapping differs')
                    self.consumption_observations += 1
                result = c.response_metrics(self.baseline, self._previous_valid, sample,
                    row=row, plan=self.plan, stop_baseline=self.stop_baseline, **diagnostic_kwargs)
                evidence['response'] = self._last_response = plain(result)
                response_event = dict(event='task_station_planar_response', row=row,
                    target_index=row-1 if row <= c.TARGET_COUNT else None,
                    evidence=plain(result), clock=self.clock())
                if self._diagnostic_profile:
                    response_event.update(source_receipt=copy.deepcopy(evidence['source_receipt']),
                        acceleration_interval_ref=copy.deepcopy(self._acceleration_interval_ref))
                self.emit(response_event)
                require(result, 'TASK_STATION_PLANAR_RESPONSE_FAILED', 'Planar task response predicate failed')
                if row <= c.TARGET_COUNT:
                    self.responses += 1
                    self._pending_target = None
                    self._last_target.update(consumed=True, consumed_clock=list(sample['clock']))
                if row in c.CENTRAL_ROWS:
                    self.central_rows_passed += 1
                if row in c.ENDPOINT_ROWS:
                    endpoint = c.endpoint_metrics(self.baseline, sample, plan=self.plan)
                    self.endpoint_metrics[str(row)] = plain(endpoint)
                    self.emit(dict(event='task_station_planar_endpoint', row=row,
                        evidence=plain(endpoint), clock=self.clock()))
                    if row == c.TARGET_COUNT:
                        require(endpoint, 'TASK_STATION_ENDPOINT_FAILED', 'Actual fixed task station failed')
                        if (self.target_attempts != c.TARGET_COUNT or self.target_returns != c.TARGET_COUNT
                                or self.responses != c.TARGET_COUNT or self.central_rows_passed != len(c.CENTRAL_ROWS)
                                or self.measurement_rows_complete != c.TARGET_COUNT-1
                                or self._pending_target is not None):
                            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                'Motion completion lacks exact target/response/witness coverage')
                        self.stop_baseline = copy.deepcopy(sample)
                        self.motion_completed_fact = dict(status='PASS', row=row, clock=list(sample['clock']),
                            target_attempts=self.target_attempts, target_returns=self.target_returns,
                            consumed_targets=self.responses, central_rows_passed=self.central_rows_passed,
                            endpoint=plain(endpoint))
                        self.emit(dict(event='task_station_planar_motion_complete',
                            evidence=copy.deepcopy(self.motion_completed_fact), clock=self.clock()))
                        evidence['motion_complete'] = copy.deepcopy(self.motion_completed_fact)
                if row > c.TARGET_COUNT:
                    self.holds += 1
                    ready = evidence['decision']['complete_pass']
                    self.no_submission_qualified_observations += int(ready)
                    self.no_submission_qualified_pairs += int(ready and self._previous_stop_ready)
                    self._previous_stop_ready = ready
                # Acquisition and measured response are independent of PARK.
                self.measurement_rows_complete += 1
                self.measured_intervals += 1
                self.protocol_callbacks = index
                self.last_accepted = copy.deepcopy(current)
                self.clocks['last_accepted_motion_clock'] = copy.deepcopy(self.clock())
                if row >= c.TARGET_COUNT:
                    self._record_parking(sample, evidence, row)
                if row == c.MEASUREMENT_COUNT or diagnostic_triggered:
                    if not diagnostic_triggered:
                        self._readonly_export(sample, evidence)
                    self._guard()
                    self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', current)
                    self._guard()
                    self._endpoint_checked = True
                    if reread_triggered:
                        self._reread_endpoint = True
                    if sleep_triggered:
                        self._sleep_endpoint = True
            else:
                plan = None
                if self._previous_valid is not None:
                    try:
                        plan = c.compile_trajectory(sample)
                    except ValueError:
                        # The formal admission predicate records a numeric
                        # fresh-domain rejection, including its original error.
                        # It is not a reason to relabel valid source as partial
                        # or retry the same physical outcome in a new App.
                        pass
                admission = c.admission_metrics(self._previous_valid, sample,
                    previous_receipt=self._previous_receipt, current_receipt=evidence['source_receipt'], plan=plan)
                evidence['admission'] = plain(admission)
                if admission['passed']:
                    for array in plan.values():
                        if isinstance(array, np.ndarray):
                            array.flags.writeable = False
                    self._guard()
                    self.endpoint_state_evidence = self._endpoint('initialization_endpoint', current)
                    self._guard()
                    self.plan, self.baseline = plan, copy.deepcopy(sample)
                    self.initial_carrier, self.initial_agv = copy.deepcopy(current), copy.deepcopy(sample)
                    self._initial_post, self._admission = index, plain(admission)
                    self.initialization_boundary_reached = True
                    self._plan_ref = dict(event='task_station_planar_admission',
                        targets_sha256=hashlib.sha256(plan['targets_xyzw'].tobytes()).hexdigest(),
                        baseline_clock=list(sample['clock']))
                    self._compact_initialization = dict(admission=plain(admission),
                        plan_ref=copy.deepcopy(self._plan_ref), initial_clock=list(sample['clock']), q_ref=None)
                    self.emit(dict(event='task_station_planar_admission', evidence=dict(
                        baseline=plain(sample), previous=plain(self._previous_valid),
                        previous_receipt=plain(self._previous_receipt), current_receipt=evidence['source_receipt'],
                        admission=plain(admission), plan=plain(plan), plan_ref=copy.deepcopy(self._plan_ref),
                        request_ref='task_station_planar_request'), clock=self.clock()))
                    self.emit(dict(event='initialization_boundary', actual=current, clock=current['clock'],
                        endpoint_state_evidence=self.endpoint_state_evidence, view_evidence=self.view_evidence))
                    self._guard()
            evidence['status'] = 'COMPLETE'
            self._ready_streak = evidence['decision']['consecutive_passes']
            self._previous_valid, self._previous_receipt = copy.deepcopy(sample), copy.deepcopy(evidence['source_receipt'])
            self.protocol_callbacks, self.last_accepted = index, copy.deepcopy(current)
            exhausted = not row and index == c.INITIALIZATION_LIMIT and self.plan is None
            continue_prefix = row == c.MEASUREMENT_COUNT and self._continues_after_prefix()
            terminal = (row == c.MEASUREMENT_COUNT and not continue_prefix) or exhausted or diagnostic_triggered
            if self._reread_profile and row >= c.TARGET_COUNT:
                evidence['root_body_twist_reread'] = self._reread_summary()
            if getattr(self, '_sleep_profile', False) and row >= c.TARGET_COUNT:
                evidence['root_link_sleep_state'] = self._sleep_summary()
            self._record_sleep_off_outcome(row, evidence)
            if terminal:
                self._latch_stop_intent('root_link_sleep_state_diagnostic_endpoint' if sleep_triggered else
                    'root_body_twist_diagnostic_endpoint' if reread_triggered else 'task_station_planar_final_sample')
                self._mark('last_sample_raw_write_begin', clock=self.clock())
            self._sample_record(evidence)
            saved = True
            if self._diagnostic_profile:
                self._previous_native_ref = copy.deepcopy(self._current_native_ref)
            if terminal:
                self._terminal_raw_recorded = True
                self._mark('last_sample_raw_write_return', clock=self.clock(),
                    last_sequence=self._raw_prefix['last_sequence'])
            if continue_prefix:
                # The already-durable passive sample remains precommit evidence.
                # A separate event/transaction owns the same-boundary transition.
                self._prefix_complete(copy.deepcopy(sample), copy.deepcopy(evidence))
            elif row == c.MEASUREMENT_COUNT or diagnostic_triggered:
                self.seal()
            elif self.plan is not None and row < c.TARGET_COUNT:
                self._submit_index(0 if row == 0 else row)
            elif exhausted:
                raise ReferenceFailure('MOTION_START_ADMISSION_NOT_ESTABLISHED',
                    'No admissible fresh pair within four initialization intervals')
        except BaseException as exc:
            self._record_sleep_off_outcome(row, evidence, error=exc)
            if self._reread_profile and row >= c.TARGET_COUNT:
                self._reread_execution_error = dict(type=type(exc).__name__, message=str(exc),
                    category=getattr(exc, 'category', None), details=plain(getattr(exc, 'details', {})))
                self._reread_source_status = 'COMPLETE' if evidence is not None and evidence.get('source_receipt') is not None else 'PARTIAL'
                if evidence is not None:
                    evidence['root_body_twist_reread'] = self._reread_summary()
            if getattr(self, '_sleep_profile', False) and row >= c.TARGET_COUNT:
                self._sleep_execution_error = dict(type=type(exc).__name__, message=str(exc),
                    category=getattr(exc, 'category', None), details=plain(getattr(exc, 'details', {})))
                self._sleep_source_status = 'COMPLETE' if evidence is not None and evidence.get('source_receipt') is not None else 'PARTIAL'
                if evidence is not None:
                    evidence['root_link_sleep_state'] = self._sleep_summary()
            self._latch_stop_intent('task_station_planar_first_failure')
            if self._diagnostic_profile and row and (self._acceleration_interval_ref is None
                    or self._acceleration_interval_ref.get('row') != row):
                self._acceleration_accumulator.mark_unknown(clock=[index, index*c.H], row=row,
                    reason='interval_not_evaluable_before_execution_failure')
            if evidence is not None and not saved and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE':
                if self._diagnostic_profile:
                    evidence['acceleration_interval_ref'] = (copy.deepcopy(self._acceleration_interval_ref)
                        if self._acceleration_interval_ref is not None
                        and self._acceleration_interval_ref['row'] == row else None)
                evidence['status'] = 'COMPLETE' if evidence.get('source_receipt') is not None else 'PARTIAL'
                evidence['protocol_status'] = 'FAIL'
                evidence['error'] = dict(type=type(exc).__name__, message=str(exc),
                    category=getattr(exc, 'category', None), details=plain(getattr(exc, 'details', {})))
                if evidence['status'] != 'COMPLETE':
                    evidence['decision'].update(other_admission_pass=None, complete_pass=None, ready=None)
                try:
                    self._mark('last_sample_raw_write_begin', clock=self.clock(), failure_prefix=True)
                    self._sample_record(evidence)
                    self._terminal_raw_recorded = True
                    self._mark('last_sample_raw_write_return', clock=self.clock(), failure_prefix=True,
                        last_sequence=self._raw_prefix['last_sequence'])
                except BaseException as secondary:
                    self.secondary_errors.append(dict(where='task_station_planar_partial_recording',
                        type=type(secondary).__name__, message=str(secondary)))
            raise
        finally:
            if self._reread_profile and self.backend is not None:
                self.backend.release_root_body_reread_buffers()

    def _complete(self):
        observation = getattr(self, '_parking_observation_profile', False)
        terminal_qualification = (self.parking['observed_complete']
            and self.parking['observed_count'] == c.PARK_COUNT and self.parking['first_hard_failure'] is None
            if observation else self.parking['passed'] and self.parking['count'] == c.PARK_COUNT
            and self.parking['first_failure'] is None and self.handoff['snapshot_ref'] is not None)
        return bool(self.baseline is not None and 2 <= self._initial_post <= c.INITIALIZATION_LIMIT
            and self.measurement_rows_complete == self.measured_intervals == c.MEASUREMENT_COUNT
            and self.target_attempts == self.target_returns == self.responses == self.consumption_observations == c.TARGET_COUNT
            and self.holds == c.OBSERVE and self.central_rows_passed == len(c.CENTRAL_ROWS)
            and self.target_exceptions == 0 and self._pending_target is None
            and self.motion_completed_fact is not None and terminal_qualification and self._endpoint_checked
            and self.initialization_boundary_reached
            and self._durable_samples == self._complete_samples == self._initial_post+c.MEASUREMENT_COUNT
            and self._partial_samples == 0 and self._forbidden_writes_zero() and self.first_failure is None
            and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE')

    def summary(self):
        begin = time.perf_counter()
        self._summary_builds += 1
        ordinal = self._summary_builds
        self._mark('summary_build_begin', ordinal=ordinal, schema=SCHEMA)
        value = SequentialLegacyRuntime.summary(self)
        complete = self._complete()
        all_stages_pass = complete and (self._parking_observation_profile
            or self.handoff['preview_status'] == 'ARM_CPU_PREVIEW_ACCEPTED')
        completed_status = self.contract.PASS if all_stages_pass else self.handoff['preview_status']
        expected = self._initial_post+c.MEASUREMENT_COUNT if self._initial_post is not None else c.INITIALIZATION_LIMIT
        if self._reread_profile and self._reread_trigger_clock is not None:
            expected = self._reread_trigger_clock[0]
        if getattr(self, '_sleep_profile', False) and self._sleep_trigger_clock is not None:
            expected = self._sleep_trigger_clock[0]
        guard = value['sequential_guard']
        guard['complete'] = bool(complete and guard['accepted_entries'] == guard['completed_exits']
            == guard['last_exit_sequence'] == expected and guard['active_owner'] is None
            and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned'] and not guard['rejections']
            and not guard['exit_recording_errors'])
        value.update(schema=SCHEMA, profile=self.contract.CANDIDATE, source_case_id=self.contract.CASE,
            transfer_contract=self._transfer_manifest,
            status=completed_status if complete else self.first_failure['category'] if self.first_failure else 'RUNNING',
            probe_evidence_complete=complete, phase_contract_observed=complete, drive_evidence_complete=complete,
            drive_target_capture_status=self.contract.PASS if complete else self.contract.PARTIAL,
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
            mechanism_qualification=False, parking_qualification=self.parking['passed'],
            cr12_full_transport_qualified=False, motion_qualification=False,
            limited_task_station_planar_protocol_pass=all_stages_pass,
            motion_authorized=self.baseline is not None, compact_exit=True,
            q_ref_freeze='NOT_RUN', scanning='NOT_RUN', learning='NOT_RUN',
            actual_arm_enable=False, scanner_camera='NOT_RUN', host_authority='NOT_RUN',
            evidence_seal_status=self._evidence_seal_status, raw_evidence_ref=self._raw_prefix,
            static_event_refs=self._static_refs,
            history_refs=dict(drive_evidence_samples='mounted_drive_evidence_sample',
                readiness_samples='mounted_drive_evidence_sample', preplay_composed_snapshot='mounted_preplay_composed_evidence',
                readiness_persistence='external_readiness_statistics_from_durable_samples'),
            task_station_planar=dict(schema='cr12_task_station_planar_execution_v1',
                request_ref='task_station_planar_request', admission_completed=self._initial_post,
                admission=self._admission, plan_ref=self._plan_ref,
                source_valid_samples=self._source_valid_count, original_pair_checks=self._original_pair_count,
                measurement_rows_attempted=self.measurement_rows_attempted,
                measurement_rows_complete=self.measurement_rows_complete,
                target_attempts=self.target_attempts, target_returns=self.target_returns,
                target_exceptions=self.target_exceptions, consumption_observations=self.consumption_observations,
                consumed_targets=self.responses, no_submission_intervals=self.holds,
                central_rows_passed=self.central_rows_passed,
                pending_target=self._pending_target, last_target=self._last_target,
                endpoint_metrics=self.endpoint_metrics, last_response=self._last_response,
                motion_complete=copy.deepcopy(self.motion_completed_fact),
                parking=copy.deepcopy(self.parking), handoff=copy.deepcopy(self.handoff),
                raw_refs=dict(admission='task_station_planar_admission',
                    target_before='task_station_planar_target_before', target_return='task_station_planar_target_return',
                    target_exception='task_station_planar_target_exception', response='task_station_planar_response',
                    parking='task_station_planar_parking', handoff='task_station_planar_handoff')),
            sample_coverage=dict(expected=expected, durable=self._durable_samples, complete=self._complete_samples,
                partial=self._partial_samples, first_clock=self._first_sample_clock, last_clock=self._last_sample_clock),
            stop_intent=self._stop_intent_evidence,
            closeout_pending=dict(main_thread_stop=not self._seq_stop_returned, stopped_event=not self._stopped,
                source_shutdown='EXTERNAL_ENTRY_EVIDENCE', app_close='UNKNOWN', core_exit='EXTERNAL_SUPERVISOR_EVIDENCE'),
            compact_metrics=dict(summary_build_count=ordinal, full_history_summary_build_count=0,
                seal_attempt_count=self._seal_attempts, previous_summary_build_seconds=self._summary_build_seconds))
        if self._diagnostic_profile:
            value.update(acceleration_diagnostics=self._acceleration_summary(),
                first_model_deviation=copy.deepcopy(self._first_model_deviation),
                first_execution_failure=copy.deepcopy(self.first_failure))
        if self._parking_observation_profile:
            value.update(parking_policy=parking_policy.VERSION,
                parking_observation_complete=self.parking['observed_complete'],
                first_speed_failure=copy.deepcopy(self.parking['first_speed_failure']),
                readonly_analysis_status=self.handoff['status'],
                first_analysis_error=copy.deepcopy(self.first_analysis_error),
                limited_parking_observation_protocol_complete=complete,
                control_authority='NONE', analysis_use='READONLY_ANALYSIS')
        if self._reread_profile:
            value['root_body_twist_reread'] = self._reread_summary()
            value['reread_diagnostic_complete'] = bool(self._reread_cache
                and self._reread_cache.get('transaction_status') == 'COMPLETE')
            if self._reread_endpoint and self.first_failure is None:
                value['status'] = 'ROOT_BODY_TWIST_DIAGNOSTIC_ENDPOINT'
        if getattr(self, '_sleep_profile', False):
            value['root_link_sleep_state'] = self._sleep_summary()
            value['sleep_state_diagnostic_complete'] = bool(self._sleep_cache
                and self._sleep_cache.get('transaction_status') == 'COMPLETE')
            if self._sleep_endpoint and self.first_failure is None:
                value['status'] = 'ROOT_LINK_SLEEP_STATE_DIAGNOSTIC_ENDPOINT'
        if getattr(self, '_sleep_off_profile', False):
            value['sleep_off_observations'] = self._sleep_off_summary()
        value = plain(value)
        duration = time.perf_counter()-begin
        self._summary_build_seconds += duration
        self._mark('summary_build_return', ordinal=ordinal, schema=SCHEMA, duration_s=duration)
        return value

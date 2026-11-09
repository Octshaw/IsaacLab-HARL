"""Same-owner continuation from the durable planar prefix into positioning.

The inherited legacy dispatcher is the only physics owner. This module adds
one finite callback phase; it neither schedules physics nor creates views.
"""
from __future__ import annotations

import copy
import numpy as np

import _cr12_arm_positioning_profile as profile
import _cr12_hold_camera_profile as hold_profile
import _cr12_lifecycle_reconnection_profile as lifecycle_profile
import _cr12_two_task_continuation_profile as two_task_profile
import _cr12_arm_positioning_contract as active
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_task_station_planar_contract as planar
import _cr12_pose_control as pc
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_identifiable_translation_runtime import require
from _cr12_mounted_transfer_runtime import plain
from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime
from _cr12_task_station_planar_handoff import digest, validate_request
from _cr12_arm_positioning_session import controller_state


class ArmPositioningRuntime(TaskStationPlanarRuntime):
    """One explicitly selected arm authority; legacy profiles remain passive."""
    def __init__(self, *, candidate_contract=profile, predicted_geometry_check, **kwargs):
        if candidate_contract not in (profile, hold_profile, lifecycle_profile,two_task_profile) or not callable(predicted_geometry_check):
            raise ValueError('Explicit arm profile and current two-point geometry check required')
        self.arm_profile = candidate_contract
        self.arm_phase = 'PASSIVE_PREFIX'
        self.predicted_geometry_check = predicted_geometry_check
        self.arm_baseline = None
        self.arm_attempted = self.arm_complete = self.arm_durable = self.arm_partial = 0
        self.arm_prefix_runtime = self.arm_prefix_ref = self.arm_transfer = None
        self.arm_last_feedback = self.arm_last_transaction = self.arm_last_source_ref = None
        self.arm_last_error = None
        self.arm_positioned = False
        self.second_transport = None
        self._motion_baseline = None
        super().__init__(candidate_contract=candidate_contract, **kwargs)

    def _continues_after_prefix(self):
        return self.arm_phase == 'PASSIVE_PREFIX'

    def _prefix_complete(self, sample, evidence):
        """Called only after the original c0 sample is already durable."""
        self._guard()
        if (self.arm_phase != 'PASSIVE_PREFIX' or self._sealed_post is not None
                or self._stop_intent_evidence is not None
                or sample['clock'][0] != self._initial_post + planar.MEASUREMENT_COUNT
                or evidence.get('status') != 'COMPLETE'
                or not TaskStationPlanarRuntime._complete(self)
                or self.handoff['status'] != 'READONLY_ANALYSIS_EXPORTED'):
            raise ReferenceFailure('ARM_TRANSFER_NOT_ESTABLISHED', 'Fresh complete unsealed prefix required')
        # Snapshot before any transfer/target write; later commits never rewrite
        # the prefix decision, controller generation, targets or authority.
        self.arm_prefix_runtime = TaskStationPlanarRuntime.summary(self)
        self.arm_prefix_runtime['status'] = 'PREFIX_COMPLETE_ARM_NOT_RUN'
        self.emit(dict(event='arm_positioning_prefix_complete', runtime=copy.deepcopy(self.arm_prefix_runtime),
            source_last_sequence=self._raw_prefix['last_sequence'], boundary=list(sample['clock'])))
        self.arm_prefix_ref = dict(event='arm_positioning_prefix_complete',
            journal_sequence=self._raw_prefix['last_sequence'], clock=list(sample['clock']))
        self.arm_baseline = list(sample['clock'])
        self.arm_phase = 'ARM_ADMISSION'
        transfer = self.backend.begin_arm(sample, profile=self.arm_profile.CANDIDATE,
            request=copy.deepcopy(self.request), context=self._capture_context(),
            source_receipt=copy.deepcopy(evidence['source_receipt']), baseline_completed=self._initial_post,
            predicted_guard=self._prediction, source_ref=copy.deepcopy(self._current_native_ref))
        self.arm_transfer = copy.deepcopy(transfer)
        self.arm_phase = 'ARM_POSITIONING'
        self.emit(dict(event='arm_positioning_transfer_complete', evidence=plain(transfer),
            prefix_ref=copy.deepcopy(self.arm_prefix_ref), clock=self.clock()))
        self.arm_last_source_ref = copy.deepcopy(self._current_native_ref)
        self.arm_last_transaction = self.backend.submit_arm(sample, context=self._capture_context(),
            source_ref=copy.deepcopy(self.arm_last_source_ref), predicted_guard=self._prediction)

    def _prediction(self, sample, q_command):
        self._guard()
        result = self.predicted_geometry_check(sample, q_command)
        if self.arm_phase=='TRANSPORT_JOINT_HOLD' and getattr(self.arm_profile,'TWO_TASK_CONTINUATION',False):
            rows=[]
            for name,poses in self.backend.model.sanity_samples(sample['q'],q_command,np.asarray(sample['body_poses']['agv'])):
                predicted=copy.deepcopy(sample);predicted['body_poses']=poses
                predicted['q']=(np.asarray(sample['q'])+np.asarray(q_command))*.5 if name=='midpoint' else np.asarray(q_command)
                rows.append(self.geometry_check(predicted,execution_phase='TRANSPORT_JOINT_HOLD',profile=self.arm_profile.CANDIDATE))
            if any(r.get('status')!='PASS' for r in rows):
                result=dict(status='NOT_ESTABLISHED',transport_envelope_samples=rows)
            elif isinstance(result,dict):
                result=dict(result,transport_envelope_samples=rows,execution_phase='TRANSPORT_JOINT_HOLD')
        if not isinstance(result, dict) or result.get('status') != 'PASS':
            error = ReferenceFailure('ARM_PREDICTED_GEOMETRY_FAILURE', 'Original two-point prediction failed')
            error.details = plain(result)
            raise error
        self.emit(dict(event='arm_positioning_prediction', evidence=plain(result),
            clock=self.clock()))
        return result

    def _active_mounted_checks(self, sample, index):
        # Same original data/contact path, with the explicitly approved geometry
        # phase. The passive compound geometry function remains unchanged.
        self.emit(dict(event='mounted_native_sample', callback=index, sample=sample,
            provider_summary=self.backend.provider.summary(), clock=self.clock()))
        contacts = self.backend.read_contacts()
        geometry = self.geometry_check(sample, execution_phase=self.arm_phase, profile=self.arm_profile.CANDIDATE)
        self.emit(dict(event='mounted_geometry', callback=index, evidence=geometry,
            execution_phase=self.arm_phase, clock=self.clock()))
        if geometry.get('status') != 'PASS':
            raise ReferenceFailure('MOUNTED_GEOMETRY_FAILURE', 'Active collision/carrier geometry failed')
        self.backend.arm_session.controller.check_actual(sample['q'], sample['dq'])
        position, angle = pc.pose_error(sample['carrier']['pose'], sample['root_pose'])
        self.writer._metric('readiness_mount_position_m', position, .0005)
        self.writer._metric('readiness_mount_rotation_rad', angle, .001)
        mount = dict(position_error_m=position, rotation_error_rad=angle,
            position_limit_m=.0005, rotation_limit_rad=.001)
        self.emit(dict(event='mounted_readiness_mount_guard', evidence=mount, clock=self.clock()))
        return dict(contacts=contacts, geometry=geometry, mount=mount)

    def _active_receipt(self, sample, n):
        self._guard()
        owner = self._seq_owner
        receipt = dict(schema='cr12_arm_positioning_source_receipt_v1', profile=self.arm_profile.CANDIDATE,
            execution_phase=self.arm_phase, clock=list(sample['clock']),
            identity=copy.deepcopy(sample['identity']), owner_token=owner['owner_token'],
            phase=owner['clock']['phase'], pending=owner['clock']['pending'],
            checks=sorted(active.ACTIVE_SOURCE_CHECKS), controller_generation=self.backend.arm_session.controller.generation,
            last_committed_command_id=n, arm_tick=n, relative_row=planar.MEASUREMENT_COUNT+n,
            acceleration=dict(policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
                policy_version=acceleration.VERSION, profile=self.arm_profile.CANDIDATE,
                disposition='MEASURED_AND_DURABLY_RECORDED_NOT_ASSERTED_WITHIN_BUDGET',
                interval_ref=copy.deepcopy(self._acceleration_interval_ref)))
        if getattr(self.arm_profile,'HOLD_CAMERA',False):
            receipt.update(self._feedback_phase_context)
        if self.arm_phase=='TRANSPORT_JOINT_HOLD':
            receipt['checks']=sorted((active.ACTIVE_SOURCE_CHECKS-{'fixed_station'})|{'geometry_envelope','carrier_response'})
        require(active.active_source_receipt_metrics(sample, receipt),
            'ARM_SOURCE_INVALID', 'Active source receipt is incomplete')
        return receipt

    def _record_active(self, evidence):
        evidence = copy.deepcopy(evidence)
        evidence.update(writer=plain(self.writer.summary()),
            backend=self._sample_backend_summary(), physics=self.physics_counts())
        self.emit(dict(event='arm_positioning_sample', evidence=plain(evidence), clock=self.clock()))
        self.arm_durable += 1
        self.arm_partial += int(evidence['status'] != 'COMPLETE')
        self._durable_samples += 1
        self._complete_samples += int(evidence['status'] == 'COMPLETE')
        self._partial_samples += int(evidence['status'] != 'COMPLETE')
        self._last_sample_clock = copy.deepcopy(evidence['sample']['clock'])
        self._compact_writer = plain(self.writer.summary())
        self.arm_last_source_ref = dict(event='arm_positioning_sample',
            journal_sequence=self._raw_prefix['last_sequence'], clock=list(evidence['sample']['clock']))
        if evidence.get('status')=='COMPLETE':
            self._remember_validated_source(evidence['sample'],evidence['source_receipt'],self._current_native_ref,
                self.arm_last_source_ref,evidence.get('drive_targets'))

    def prepare_second_transport(self, sample, source_receipt, source_ref, request):
        """Pure preclaim admission over this run's copied complete source pair."""
        if not getattr(self.arm_profile,'TWO_TASK_CONTINUATION',False) or self.second_transport is not None:
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Second transport is unavailable or already started')
        session=self.backend.arm_session
        if (session.phase!='REQUEST_COMPLETE' or session.failure is not None or session.pending is not None
            or session.command is not None or self._pending_target is not None or self.first_failure is not None
            or controller_state(session.controller)!=session.expected_controller or len(self.validated_source_tail)!=2):
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Completed request, unchanged controller and two complete sources required')
        previous,current=self.validated_source_tail
        if (digest(current['sample'])!=digest(sample) or current['source_receipt']!=source_receipt
            or current['source_ref']!=source_ref or list(sample['clock'])!=[self.clock()['post_count'],self.clock()['completed_time_s']]):
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Current source/receipt/ref or physical clock changed')
        for row in (previous,current):
            require(active.active_source_receipt_metrics(row['sample'],row['source_receipt']),
                'SECOND_TRANSPORT_ADMISSION','Historical source tuple is not fully qualified')
        if sample['clock'][0]!=previous['sample']['clock'][0]+1:
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Source pair not adjacent')
        target=current['drive_targets']
        if (not isinstance(target,dict) or target.get('status')!='COMPLETE'
            or target.get('clock')!=list(sample['clock']) or target.get('expected_command')!=session.last_committed
            or session.last_committed is None or session.last_committed['generation']!=session.controller.generation):
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Current native target evidence differs from last commit')
        for kind,key in (('position','q_cmd'),('velocity','dq_cmd')):
            packet=target[kind]['packet'];values=np.asarray(packet['values'],dtype=np.float32)[0,self.backend.provider.joint_ids]
            if target[kind].get('valid') is not True or not np.array_equal(values,np.asarray(session.last_committed[key],dtype=np.float32)):
                raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Native target pair not current/matching')
        if not np.array_equal(session.controller.previous,np.asarray(session.last_committed['q_cmd'],dtype=np.float32)):
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Inherited previous differs from native target')
        validate_request(request,self.backend.model)
        if request.get('profile')!=self.arm_profile.CANDIDATE or request.get('task_id')!=1:
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Second fixed request required')
        session.controller.check_actual(sample['q'],sample['dq'])
        session.controller.propose(sample['q'],sample['dq'],np.asarray(sample['q']))
        geometry=self.geometry_check(sample,execution_phase='TRANSPORT_JOINT_HOLD',profile=self.arm_profile.CANDIDATE)
        if geometry.get('status')!='PASS':
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','Current transport envelope/collision/mount rejected')
        plan=planar.compile_trajectory(sample,task_id=1,profile=self.arm_profile.CANDIDATE)
        residual=planar.residual_budget(sample,plan)
        require(residual,'SECOND_TRANSPORT_ADMISSION','Current second-route residual acceleration budget rejected')
        return dict(schema='cr12_second_transport_preclaim_v1',sample_sha256=digest(sample),
            source_ref=copy.deepcopy(source_ref),source_receipt=copy.deepcopy(source_receipt),
            previous_ref=copy.deepcopy(previous['source_ref']),clock=list(sample['clock']),
            controller=controller_state(session.controller),request_sha256=digest(request),
            plan=plan,geometry=geometry,residual_budget=residual,extra_source_reads=0,extra_native_calls=0)

    def begin_second_transport(self,sample,source_receipt,source_ref,request,completion_record):
        """Called inside the new serial same-boundary owner after real claim/bind."""
        self._guard()
        context=self._capture_context()
        if context['owner'].get('scope_kind')!='SAME_BOUNDARY_HANDOFF':
            raise ReferenceFailure('SECOND_TRANSPORT_ADMISSION','First transport writes require their new handoff owner')
        candidate=self.prepare_second_transport(sample,source_receipt,source_ref,request)
        session=self.backend.arm_session
        session.begin_transport_hold(sample,request=request,context=context,source_ref=source_ref,completion_record=completion_record)
        self.request=copy.deepcopy(request);self._request_frozen=copy.deepcopy(request)
        self._motion_baseline=copy.deepcopy(sample)
        self.plan=candidate['plan']
        for value in self.plan.values():
            if isinstance(value,np.ndarray):value.setflags(write=False)
        self._carrier_segment_origin=sample['clock'][0]
        self.second_transport=dict(start_clock=list(sample['clock']),start_generation=session.controller.generation,
            initial_target_attempts=self.target_attempts,initial_target_returns=self.target_returns,
            initial_consumptions=self.responses,target_attempts=0,target_returns=0,consumed=0,central_rows_passed=0,
            complete=False,parking=dict(status='NOT_APPLICABLE',count=0),
            admission=dict(sample_sha256=candidate['sample_sha256'],request_sha256=candidate['request_sha256'],
                source_ref=copy.deepcopy(source_ref),previous_ref=copy.deepcopy(candidate['previous_ref']),
                extra_source_reads=0,extra_native_calls=0))
        self.arm_phase='TRANSPORT_JOINT_HOLD';self.arm_positioned=False
        self.emit(dict(event='two_task_transport_admission',evidence=plain(candidate),completion_record=completion_record,clock=self.clock()))
        self._plan_ref=dict(event='two_task_transport_admission',journal_sequence=self._raw_prefix['last_sequence'],
            baseline_clock=list(sample['clock']),targets_sha256=self.plan['metrics']['target_sha256'])
        # Joint transaction first; a later carrier failure must retain that commit.
        self.arm_last_transaction=self.backend.submit_arm(sample,context=self._capture_context(),source_ref=source_ref,predicted_guard=self._prediction)
        self._submit_second_index(0)
        return plain(dict(start_clock=list(sample['clock']),phase_context=session.phase_context(),
            first_joint=self.arm_last_transaction,first_carrier=self._last_target))

    def _submit_second_index(self,index):
        self._guard();state=self.second_transport
        if (state is None or state['complete'] or self._pending_target is not None
            or index!=state['target_attempts'] or not 0<=index<903 or self._submission_scope is not None):
            raise ReferenceFailure('SECOND_TRANSPORT_SEQUENCE','Carrier next local index differs')
        target=np.array(self.plan['targets_xyzw'][index:index+1],dtype=np.float32,copy=True,order='C')
        indices=np.array([0],dtype=np.uint32)
        self._submission_scope=dict(index=index,target=target,indices=indices,used=False)
        try:self.backend.submit_carrier_target(target,indices)
        finally:
            self._submission_scope=None
            state['target_attempts']=self.target_attempts-state['initial_target_attempts']
            state['target_returns']=self.target_returns-state['initial_target_returns']

    def _after_transport_feedback(self,sample,current,evidence,n):
        session=self.backend.arm_session;local=n-session.segment_start_command_id
        if hasattr(self,'_cache_source'):
            self._cache_source(sample,source_ref=self.arm_last_source_ref,feedback=evidence['feedback'])
        if local<903:
            self.arm_last_transaction=self.backend.submit_arm(sample,context=self._capture_context(),
                source_ref=copy.deepcopy(self.arm_last_source_ref),predicted_guard=self._prediction)
            self._submit_second_index(local)
            return
        state=self.second_transport
        if (local!=903 or state['consumed']!=903 or state['target_attempts']!=903 or state['target_returns']!=903
            or state['central_rows_passed']!=4 or self._pending_target is not None or session.pending is not None):
            raise ReferenceFailure('SECOND_TRANSPORT_SEQUENCE','Second transport endpoint lacks exact complete consumption')
        state.update(complete=True,end_clock=list(sample['clock']),last_global_command=n,
            endpoint=copy.deepcopy(evidence['response']['endpoint']))
        self.stop_baseline=copy.deepcopy(sample)
        self.emit(dict(event='two_task_transport_complete',evidence=copy.deepcopy(state),clock=self.clock()))
        session.retarget_positioning(sample,context=self._capture_context(),source_ref=self.arm_last_source_ref)
        self.arm_phase='ARM_POSITIONING'
        hook=getattr(self,'_second_transport_arrived',None)
        if callable(hook):hook(sample,evidence)
        self.arm_last_transaction=self.backend.submit_arm(sample,context=self._capture_context(),
            source_ref=copy.deepcopy(self.arm_last_source_ref),predicted_guard=self._prediction)

    def _sample_backend_summary(self):
        value = super()._sample_backend_summary()
        if self.backend is not None and getattr(self.backend, 'arm_session', None) is not None:
            value['arm_positioning'] = plain(self.backend.arm_summary())
            self._compact_backend = copy.deepcopy(value)
        return value

    def callback(self, demo, dt, original_target):
        if self.arm_phase == 'PASSIVE_PREFIX':
            return super().callback(demo, dt, original_target)
        if self.arm_phase not in self._feedback_phases():
            raise ReferenceFailure('ARM_POSITIONING_CLOSED', 'No callbacks may resume a terminal arm phase')
        return self._arm_callback()

    def _feedback_phases(self):
        return ('ARM_POSITIONING',)

    def _arm_callback(self):
        self._guard()
        self.protocol_callback_attempts += 1
        index = self.protocol_callback_attempts
        n = index - self.arm_baseline[0]
        if not 1 <= n <= self.arm_profile.ARM_FEEDBACK_LIMIT:
            raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE', 'Arm feedback exceeds profile boundaries')
        if getattr(self.arm_profile,'HOLD_CAMERA',False):
            self._feedback_phase_context=copy.deepcopy(self.backend.arm_session.phase_context())
        self.arm_attempted += 1
        self.measurement_rows_attempted += 1
        row = planar.MEASUREMENT_COUNT + n
        self._active_acceleration_scope = None
        self._current_native_ref = None
        evidence = None
        saved = False
        try:
            current = self._read('arm_positioning_pre_write')
            self._phase = current['clock']['phase']
            self._current = copy.deepcopy(current)
            self.last_observed_callback = index
            sample = self.backend.provider.read()
            if sample['clock'][0] != self.arm_baseline[0] + n:
                raise ReferenceFailure('ARM_SOURCE_INVALID', 'Arm feedback clock differs from command boundary')
            evidence = dict(status='PARTIAL', phase=self.arm_phase, arm_tick=n,
                relative_row=row, sample=copy.deepcopy(sample), carrier_actual=copy.deepcopy(current),
                checks={}, controller=None, drive_targets=None, original_motion=None,
                source_receipt=None, response=None, feedback=None)
            if getattr(self.arm_profile,'HOLD_CAMERA',False):
                evidence['phase_context']=copy.deepcopy(self._feedback_phase_context)
            evidence['checks'] = self._active_mounted_checks(sample, index)
            evidence['controller'] = self.backend.check_arm(sample, context=self._capture_context())
            evidence['drive_targets'] = self.backend.capture_arm_targets(sample)
            self._active_acceleration_scope = self._acceleration_scope(sample, row)
            transporting=self.arm_phase=='TRANSPORT_JOINT_HOLD'
            transport_row=n-self.backend.arm_session.segment_start_command_id if transporting else None
            target = self.plan['targets_xyzw'][transport_row-1 if transporting else -1]
            reference = pc.pose_from_wxyz(target[:3], target[[6, 3, 4, 5]])
            evidence['original_motion'] = self.writer.check_next(sample, reference, no_submission=False,
                acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
                acceleration_scope=self._active_acceleration_scope,
                acceleration_sink=self._record_acceleration)
            if transporting:
                if self._pending_target!=transport_row-1:
                    raise ReferenceFailure('SECOND_TRANSPORT_SEQUENCE','Transport carrier pending target differs')
                response=planar.response_metrics(self._motion_baseline,self._previous_valid,sample,
                    row=transport_row,plan=self.plan,acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
                    acceleration_scope=self._active_acceleration_scope)
            else:
                response = active.active_response_metrics(self.baseline, self._previous_valid, sample,
                    row=row, plan=self.plan, stop_baseline=self.stop_baseline,
                    acceleration_scope=self._active_acceleration_scope,motion_baseline=getattr(self,'_motion_baseline',None))
            evidence['response'] = plain(response)
            evidence['original_motion']['same_point_pair'] = plain(response['pair'])
            require(response, 'ARM_ACTIVE_GUARD_FAILURE', 'Active station/source/motion checks failed')
            if transporting:
                self.responses+=1;self.consumption_observations+=1
                self.second_transport['consumed']+=1
                self.second_transport['central_rows_passed']+=int(transport_row in planar.CENTRAL_ROWS)
                self._pending_target=None
                self._last_target.update(consumed=True,consumed_clock=list(sample['clock']))
                evidence.update(task_index=1,transport_row=transport_row,carrier_consumed_target_index=transport_row-1)
                self.emit(dict(event='two_task_transport_response',global_command_id=n,local_row=transport_row,
                    source_ref=copy.deepcopy(self._current_native_ref),response=plain(response),clock=self.clock()))
            if not self._forbidden_writes_zero():
                raise ReferenceFailure('FORBIDDEN_RUNTIME_WRITE', 'Write outside the approved arm transaction')
            evidence['source_receipt'] = self._active_receipt(sample, n)
            evidence['acceleration_interval_ref'] = copy.deepcopy(self._acceleration_interval_ref)
            evidence['status'] = 'COMPLETE'
            self.arm_complete += 1
            self._source_valid_count += 1
            self._original_pair_count += 1
            self.measurement_rows_complete += 1
            self.measured_intervals += 1
            self.protocol_callbacks = index
            self.last_accepted = copy.deepcopy(current)
            self._previous_valid = copy.deepcopy(sample)
            self._previous_receipt = copy.deepcopy(evidence['source_receipt'])
            self._previous_native_ref = copy.deepcopy(self._current_native_ref)
            self.clocks['last_accepted_motion_clock'] = copy.deepcopy(self.clock())
            evidence['feedback'] = self.backend.observe_arm(sample, context=self._capture_context(),
                source_ref=copy.deepcopy(self._current_native_ref))
            self.arm_last_feedback = copy.deepcopy(evidence['feedback'])
            # This is the pre-next-command source. Persist it before any later
            # commit changes targets/generation at the same physical boundary.
            self._record_active(evidence)
            saved = True
            if transporting:self._after_transport_feedback(sample,current,evidence,n)
            else:self._after_arm_feedback(sample,current,evidence,n)
        except BaseException as exc:
            self.arm_last_error = dict(type=type(exc).__name__, category=getattr(exc, 'category', None),
                message=str(exc), arm_tick=n, clock=self.clock())
            session = self.backend.arm_session
            feedback = session.last_feedback
            if evidence is not None and feedback is not None and feedback.get('command_id') == n:
                evidence['feedback'] = copy.deepcopy(feedback)
                self.arm_last_feedback = copy.deepcopy(feedback)
            session.stop(exc)
            self.arm_phase = 'FAILED'
            interval_ref = self._acceleration_interval_ref
            current_interval = interval_ref is not None and interval_ref.get('row') == row
            if not current_interval:
                self._acceleration_accumulator.mark_unknown(clock=[index, index*planar.H], row=row,
                    reason='interval_not_evaluable_before_execution_failure')
            if evidence is not None and not saved and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE':
                evidence['acceleration_interval_ref'] = copy.deepcopy(interval_ref) if current_interval else None
                evidence['error'] = copy.deepcopy(self.arm_last_error)
                evidence['protocol_status'] = 'FAIL'
                try:
                    self._record_active(evidence)
                    self._terminal_raw_recorded = True
                except BaseException as secondary:
                    self.secondary_errors.append(dict(where='arm_positioning_partial_recording',
                        type=type(secondary).__name__, message=str(secondary)))
            raise

    def _after_arm_feedback(self,sample,current,evidence,n):
        if self.backend.arm_session.positioned:
            self.arm_positioned = True
            self.arm_phase = 'POSITIONED'
            self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', current)
            self._endpoint_checked = True
            self._terminal_raw_recorded = True
            self.backend.arm_session.stop(None)
            self.emit(dict(event='arm_positioning_terminal', status='POSITIONED',
                arm_tick=n, clock=self.clock(), physical_stop='STOP_UNCONFIRMED',
                session=self.backend.arm_session.summary()))
            self._latch_stop_intent('arm_positioning_positioned')
            self.seal()
        elif n == pc.MAX_STEPS:
            raise ReferenceFailure('TIMEOUT', 'No positioning result in 960 feedback boundaries')
        else:
            self.arm_last_transaction = self.backend.submit_arm(sample, context=self._capture_context(),
                source_ref=copy.deepcopy(self.arm_last_source_ref), predicted_guard=self._prediction)

    def _forbidden_writes_zero(self):
        if self.arm_phase == 'PASSIVE_PREFIX' or self.backend is None or getattr(self.backend, 'arm_session', None) is None:
            return super()._forbidden_writes_zero()
        return bool(self.source_calls['target'] == 0 and self.writer.write_attempts == self.writer.write_calls == 0
            and self.backend.arm_writes_valid())

    def _complete(self):
        if self.arm_phase == 'PASSIVE_PREFIX':
            return super()._complete()
        session = None if self.backend is None else getattr(self.backend, 'arm_session', None)
        return bool(self.arm_positioned and self.arm_phase == 'POSITIONED' and session is not None
            and session.positioned and session.pending is None and self.arm_partial == 0
            and self.arm_complete == self.arm_attempted == self.arm_durable
            and self._durable_samples == self._complete_samples == self.arm_baseline[0] + self.arm_complete
            and self._partial_samples == 0 and self.first_failure is None and self._forbidden_writes_zero()
            and self._evidence_seal_status != 'EVIDENCE_SEAL_INCOMPLETE')

    def fail(self, exc, *, where):
        session = None if self.backend is None else getattr(self.backend, 'arm_session', None)
        if session is not None:
            session.stop(exc)
        if session is not None or self.arm_prefix_ref is not None:
            self.arm_phase = 'FAILED'
        return super().fail(exc, where=where)

    def summary(self):
        value = super().summary()
        if getattr(self.arm_profile,'TWO_TASK_CONTINUATION',False):
            value['second_transport']=plain(copy.deepcopy(self.second_transport))
            value['validated_source_tail_refs']=[dict(source_ref=copy.deepcopy(v['source_ref']),
                record_ref=copy.deepcopy(v['record_ref']),clock=list(v['sample']['clock'])) for v in self.validated_source_tail]
        if self.arm_phase == 'PASSIVE_PREFIX':
            return value
        session = None if self.backend is None else getattr(self.backend, 'arm_session', None)
        expected = self.protocol_callback_attempts
        guard = value['sequential_guard']
        guard['complete'] = bool(self._complete() and guard['accepted_entries'] == guard['completed_exits']
            == guard['last_exit_sequence'] == expected and guard['active_owner'] is None
            and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned'] and not guard['rejections']
            and not guard['exit_recording_errors'])
        value.update(actual_legacy_callback_expected=expected, sequential_contract_complete=guard['complete'],
            actual_arm_enable=self.arm_transfer is not None, control_authority='FIXTURE_ARM_POSITIONING_ONLY',
            analysis_use='POSITIONING_ONLY', limited_parking_observation_protocol_complete=self.arm_prefix_ref is not None,
            limited_task_station_planar_protocol_pass=self.arm_prefix_ref is not None,
            active_history_refs=dict(arm_sources='arm_positioning_sample',
                transactions=['arm_positioning_intent', 'arm_positioning_commit',
                    'arm_positioning_transaction_failure']),
            arm_positioning=dict(schema='cr12_arm_positioning_runtime_v1', phase=self.arm_phase,
                prefix_complete=self.arm_prefix_ref is not None, prefix_ref=copy.deepcopy(self.arm_prefix_ref),
                baseline=copy.deepcopy(self.arm_baseline), transfer=copy.deepcopy(self.arm_transfer),
                attempted_feedback=self.arm_attempted, complete_sources=self.arm_complete,
                durable_samples=self.arm_durable, partial_samples=self.arm_partial,
                last_source_ref=copy.deepcopy(self.arm_last_source_ref), last_error=copy.deepcopy(self.arm_last_error),
                last_feedback=copy.deepcopy(self.arm_last_feedback),
                last_transaction=copy.deepcopy(self.arm_last_transaction),
                adapter=None if self.backend is None else self.backend.arm_summary(),
                positioned=self.arm_positioned, positioning_status='POSITIONED' if self.arm_positioned else self.arm_phase,
                physical_stop='STOP_UNCONFIRMED', camera='NOT_RUN', host='NOT_RUN', learning='NOT_RUN',
                session=None if session is None else session.summary()))
        value['sample_coverage']['expected'] = expected
        return plain(value)

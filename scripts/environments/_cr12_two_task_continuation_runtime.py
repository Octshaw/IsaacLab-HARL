"""Two admitted requests on one physical owner, controller, Camera and episode."""
from __future__ import annotations
import copy
import hashlib
import numpy as np
import _cr12_two_task_continuation_profile as profile
import _cr12_pose_control as pc
from _cr12_lifecycle_reconnection_runtime import LifecycleReconnectionRuntime, completion_endpoint
from _cr12_arm_positioning_runtime import ArmPositioningRuntime
from _cr12_hold_camera_runtime import HoldCameraRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_single_view_capture import SingleViewRequest
from _cr12_mounted_transfer_runtime import plain
from _cr12_same_boundary_handoff import same_boundary_handoff

class TwoTaskContinuationRuntime(LifecycleReconnectionRuntime):
    def __init__(self,*,candidate_contract=profile,**kwargs):
        if candidate_contract is not profile:raise ValueError('Explicit N2 profile required')
        self.task_index=0
        self.task_records=[]
        self.task_path_started=None
        self.task_path_times=[]
        self._binding_readiness=None
        self._next_motion=None
        self._next_request=None
        self._handoff_scope_count=0
        super().__init__(candidate_contract=candidate_contract,**kwargs)

    def _lifecycle_event(self,name,**fields):
        return super()._lifecycle_event(name,task_index=self.task_index,**fields)

    def _camera_event(self,name,**fields):
        return super()._camera_event(name,task_index=self.task_index,**fields)

    def prepare_camera(self,stage,context):
        from _cr12_camera_mount import resolve_virtual_mount,create_camera_only
        from _cr12_camera_capture import OwnedCameraCapture
        from _cr12_transport_envelope import DEFAULT_URDF
        if self.camera_capture is not None or self.camera_prepared_at is not None:
            raise ValueError('Camera preparation cannot be repeated')
        self.camera_prepared_at=self._now()
        self.camera_config=resolve_virtual_mount(DEFAULT_URDF)
        self.camera_installation=create_camera_only(stage,context['info'],self.camera_config)
        self.camera_capture=OwnedCameraCapture.prepare(self.camera_installation['camera_prim'],
            self.camera_config.resolution,self._receive_context,integration_mode=True,
            max_requests=2,mobile_request_limit=2,track_global_render_opportunities=True,
            completion_evidence_guard_enabled=True)
        self._camera_event('prepared',installation=self.camera_installation,
            configuration=self.camera_config.record(),backend=self.camera_capture.summary())

    def _proof_boundary(self,stamp):
        return dict(physics_step=int(stamp['post_count']),physics_time=float(stamp['completed_time_s']),
            source_ref=copy.deepcopy(self._current_native_ref),identity=copy.deepcopy(self.identity),
            view_identity=self._view_ids(),source_clock=list(self._previous_valid['clock']))

    def _candidate_task(self):
        from _cr12_two_task_fixture import GOAL_SHA256
        return dict(task_id=self.task_index,goal_sha256=GOAL_SHA256[self.task_index])

    def _validate_preclaim(self,proof):
        stamp=self._idle_stamp()
        if stamp is None:raise ReferenceFailure('PRECLAIM_BOUNDARY','Current owner/source boundary unavailable')
        return self.camera_capture.validate_preclaim_readiness(proof,
            boundary=self._proof_boundary(stamp),candidate_task=self._candidate_task())

    def _bind_request(self,binding,preclaim_record):
        if preclaim_record is not self._binding_readiness or self.capture_request is not None:
            raise ReferenceFailure('PRECLAIM_TO_BIND_FENCE','Exact preclaim proof and empty request slot required')
        stamp=self._idle_stamp()
        if stamp is None:raise ReferenceFailure('PRECLAIM_BOUNDARY','Claim crossed current boundary')
        previous=None if not self.task_records else self.task_records[-1]
        ids=binding.summary()
        bound=self.camera_capture.bind_request(ids,readiness=preclaim_record,
            boundary=self._proof_boundary(stamp),candidate_task=self._candidate_task(),
            previous_receipt=None if previous is None else previous['receipt'],
            previous_custody=None if previous is None else previous['custody'])
        self.capture_request=SingleViewRequest(binding.goal_id,binding.attempt_id,
            self.camera_capture.product_path,binding.capture_id,delivery_policy='raw-held-with-custody')
        self._lifecycle_event('request_bound',binding=binding.summary(),request=self.capture_request.summary(),
            geometry_sha256=self._candidate_task()['goal_sha256'],readiness=preclaim_record.summary(),bind=bound)

    def _start_business(self,stamp):
        from _cr12_lifecycle_reconnection_bridge import Cr12LifecycleReconnectionBridge
        source=copy.deepcopy(self._previous_valid)
        if source['clock'][0]!=1 or stamp['post_count']!=1 or self.plan is not None:
            raise ReferenceFailure('CLAIM_SERVICE_MISSED','Initial legal c1 service boundary crossed')
        if not self.camera_initialized or self.camera_initial_off.get('updates_enabled') is not False:
            raise ReferenceFailure('CLAIM_PRECONDITION','Camera must initialize OFF before claim0')
        if self.original_play_started_at is None:
            raise ReferenceFailure('CLAIM_PRECONDITION','Original PLAY origin unavailable')
        self.task_path_started=self.original_play_started_at
        reach=float(sum(np.linalg.norm(v) for v in self.backend.model.origins)
            +np.linalg.norm(pc.scanner_from_ee(np.eye(4))[:3,3]))
        self.lifecycle_bridge=Cr12LifecycleReconnectionBridge(run_instance_id=str(self.output_dir.resolve()),
            on_new_binding=self._bind_request,emit=lambda event,**payload:self.emit(dict(event=event,**plain(payload))),
            camera_config=self.camera_config,arm_reach_m=reach,two_task=True,validate_preclaim=self._validate_preclaim)
        remaining=self._remaining_budget(stamp,initial=True)
        evidence=dict(clock=stamp,initial_off=copy.deepcopy(self.camera_initial_off),
            source_ref=copy.deepcopy(self._current_native_ref),profile=profile.CANDIDATE,
            geometry_sha256=self.request['task']['world_goal_sha256'],request_quota=2,
            current_owner_absent=True,camera_ready=True,initialize_off=True,
            resource_identity_valid=True,budget_ready=True,**remaining)
        self._binding_readiness=self.camera_capture.preclaim_readiness(hold_verified=True,
            boundary=self._proof_boundary(stamp),candidate_task=self._candidate_task())
        self.lifecycle_bridge.start(source,np.asarray(self.request['task']['world_goal']),evidence,
            preclaim_record=self._binding_readiness)
        self._lifecycle_event('claim_service',evidence=evidence,business=self.lifecycle_bridge.summary())

    def _remaining_budget(self,stamp,*,initial=False):
        initialization=max(0,4-int(stamp['post_count'])) if initial else 0
        need=profile.MEASUREMENT_COUNT if initial else 2712
        counts=self.physics_counts()
        source=profile.SOURCE_LIMIT-self._source_valid_count
        physics=profile.TOTAL_PHYSICS_LIMIT-int(counts['started'])
        outer=profile.LIMITS['playing_updates']-self.camera_last_outer
        wall=profile.LIMITS['playing_s']-(self._now()-self.original_play_started_at)
        if source-initialization<need or physics-initialization-4<need or outer<need or wall<=0:
            raise ReferenceFailure('CLAIM_PRECONDITION','Remaining original counters cannot admit next fixed task')
        return dict(remaining_business_intervals=need,remaining_source_intervals=source,
            remaining_physics_intervals=physics,remaining_play_outer=outer,
            remaining_play_wall_seconds=wall,initialization_remaining_bound=initialization,drain_reserved=4)

    def _submit_second_index(self,index):
        step=int(self.clock()['post_count']);self._require_task_write(step)
        self._lifecycle_event('write_admission',kind='carrier',target_index=index,
            current_step=step,binding=self.lifecycle_bridge.binding.summary())
        return super()._submit_second_index(index)

    def _feedback_phases(self):
        return (*super()._feedback_phases(),'TRANSPORT_JOINT_HOLD')

    def _begin_final(self,reason):
        if self.camera_final_requested_at is not None:return
        if reason!='off_confirmed' or not self._capture_valid():
            self.lifecycle_write_closed=True
            raise ReferenceFailure('CURRENT_COMPLETION_REJECTED','Current OFF/capture qualification failed: '+reason)
        session=self.backend.arm_session
        W=int(self._previous_valid['clock'][0]-self._initial_post)
        end=completion_endpoint(W,session.pending is not None)
        limit=2832 if self.task_index==0 else profile.MEASUREMENT_COUNT
        request_n=session.feedback_count-getattr(session,'segment_start_command_id',0)
        if W!=1023+session.feedback_count or request_n>1800 or end>limit:
            raise ReferenceFailure('COMPLETION_TAIL_BUDGET','Global/local completion tail exceeded approved bounds')
        self.camera_final_requested_at=self._now()
        self.lifecycle_tail=dict(W=W,p=int(session.pending is not None),B=end,intervals=end-W,
            start_clock=list(self._previous_valid['clock']),final_native_step=self._initial_post+end,
            final_arm_tick=end-1023,includes_final_feedback=True,extra_FINAL1=0,
            task_index=self.task_index,request_local_tick=request_n)
        session.request_completion_block_hold(end-1023);self.arm_phase=session.phase
        self._lifecycle_event('completion_tail_selected',reason=reason,tail=self.lifecycle_tail,
            pending=copy.deepcopy(session.pending),request=self.capture_request.summary())
        if end==W:self.camera_final_done=True;self._finish_control(None)

    def _finish_control(self,current):
        self.lifecycle_write_closed=True
        if current is not None:
            self.camera_final_endpoint=self._endpoint('hold_camera_final_endpoint',current)
            self._static_refs['hold_camera_final_endpoint_state']=dict(event='hold_camera_final_endpoint_state',
                journal_sequence=self._raw_prefix['last_sequence'])
        if self.task_index==0:self.backend.arm_session.complete_request()
        else:self.backend.arm_session.stop(None)
        self.arm_phase='COMPLETION_READY'
        self._lifecycle_event('final_control_feedback',pending=copy.deepcopy(self.backend.arm_session.pending),
            last_commit=copy.deepcopy(self.backend.arm_session.last_committed),
            last_feedback=copy.deepcopy(self.backend.arm_session.last_feedback),tail=self.lifecycle_tail)

    def _check_preposition_budget(self,outer,now):
        self._check_task_path_budget(now)

    def _check_task_path_budget(self,now=None):
        if self.task_path_started is None:return
        now=self._now() if now is None else now
        if now-self.task_path_started>=profile.TASK_EXECUTION_SECONDS[self.task_index]:
            raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Current task execution wall limit')

    def after_outer_update(self,outer):
        HoldCameraRuntime.after_outer_update(self,outer)
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:return
        try:
            if self.first_failure is not None:
                if self.lifecycle_bridge is not None:self.lifecycle_bridge.fail(self.first_failure)
                return
            self._check_task_path_budget()
            stamp=self._idle_stamp()
            if stamp is None:return
            if self.lifecycle_bridge is None:
                if self.camera_initialized:self._start_business(stamp)
                return
            if not self.lifecycle_bridge.block_ready:return
            boundary=self._boundary(stamp);completion=guard=None
            if self.camera_final_done:
                if self.lifecycle_completion_attempted:raise ReferenceFailure('DUPLICATE_COMPLETION','Request completion submitted twice')
                self.lifecycle_completion_attempted=True
                if not self._capture_valid() or self.backend.arm_session.pending is not None:
                    raise ReferenceFailure('CURRENT_COMPLETION_REJECTED','Final actual/request/pending qualification failed')
                eligible=self.camera_capture.eligible_to_retire(self.capture_request.ids,hold_verified=True)
                if not eligible['eligible'] or self._idle_stamp()!=stamp:
                    raise ReferenceFailure('CURRENT_COMPLETION_REJECTED','Current qualification or native clock changed')
                boundary=self._boundary(stamp)
                boundary.update(off_confirmed=eligible['off']['confirmed'] is True,
                    resource_healthy=eligible['resource_healthy'] is True)
                self.lifecycle_guard=dict(expected_revision=eligible['evidence_revision'],eligibility=eligible,
                    source_ref=copy.deepcopy(self.arm_last_source_ref),current_clock=stamp,
                    last_commit=copy.deepcopy(self.backend.arm_session.last_committed),pending=None)
                completion=dict(custody=self.capture_request.peek_custody(),physics_step=stamp['post_count'],
                    metadata=dict(geometry_sha256=self.request['task']['world_goal_sha256'],
                        qualification=copy.deepcopy(self.lifecycle_guard),request=self.capture_request.summary()))
                guard=lambda:self.camera_capture.completion_evidence_guard(self.capture_request.ids,
                    expected_revision=eligible['evidence_revision'],hold_verified=True)
                self._lifecycle_event('completion_prepared',evidence=self.lifecycle_guard,
                    boundary=boundary,pixel_sha256=self.camera_data_digest)
            terminal=self.lifecycle_bridge.finish_block(copy.deepcopy(self._previous_valid),boundary,
                completion=completion,completion_guard=guard,retire_camera=self._retire_camera)
            if completion is None:return
            self.lifecycle_terminal=bool(terminal)
            self._save_lifecycle_artifact()
            if self.camera_failure is not None or self.camera_artifact is None:
                raise ReferenceFailure('ARTIFACT_SAVE_FAILURE','Committed C retained; no subsequent task after save failure')
            record=self.lifecycle_bridge.request_records[-1]
            self.task_records.append(dict(task_id=self.task_index,binding=record.binding,receipt=record.receipt,
                custody=record.custody,request=self.capture_request,
                capture=copy.deepcopy(self.capture_summary()),tail=copy.deepcopy(self.lifecycle_tail),
                guard=copy.deepcopy(self.lifecycle_guard),retirement=copy.deepcopy(self.lifecycle_retirement),
                artifact=copy.deepcopy(self.camera_artifact),completion_clock=copy.deepcopy(stamp)))
            self.task_path_times.append(dict(task_id=self.task_index,start=self.task_path_started,
                end=self._now(),elapsed=self._now()-self.task_path_started))
            self._check_task_path_budget()
            if terminal:
                self.arm_phase='CAPTURE_COMPLETE';self._terminal_raw_recorded=True
                self._lifecycle_event('terminal',business=self.lifecycle_bridge.summary(),
                    capture=self.capture_summary(),physical_stop='STOP_UNCONFIRMED')
                self._latch_stop_intent('lifecycle_two_task_terminal');self.seal()
            else:self._continue_second_task(stamp)
        except Exception as exc:
            self.lifecycle_write_closed=True
            if self.lifecycle_bridge is not None:self.lifecycle_bridge.fail(exc)
            self._camera_fault(exc,where='two_task_lifecycle_main');self._abort_main(exc)

    def _continue_second_task(self,stamp):
        from _cr12_task_station_planar_handoff import make_fixture_request
        # Include every preclaim/geometry/serialization service in task1's path;
        # task0's saved end is the adjacent wall origin, with no free gap.
        next_path_start=self.task_path_times[-1]['end']
        if self.task_index!=0 or not self.lifecycle_bridge.awaiting_next_task or self._idle_stamp()!=stamp:
            raise ReferenceFailure('NONTERMINAL_CONTINUATION','C0 delivery or same native boundary missing')
        previous=self.task_records[-1]
        self._next_request=make_fixture_request(self.backend.model,self.fixture_attempt_id,
            profile=profile.CANDIDATE,task_id=1)
        sample=copy.deepcopy(self._previous_valid)
        receipt=copy.deepcopy(self._previous_receipt);source_ref=copy.deepcopy(self._current_native_ref)
        self._next_motion=self.prepare_second_transport(sample,receipt,source_ref,self._next_request)
        motion_summary={key:copy.deepcopy(value) for key,value in self._next_motion.items() if key!='plan'}
        motion_summary['plan_metrics']=copy.deepcopy(self._next_motion['plan']['metrics'])
        remaining=self._remaining_budget(stamp)
        self._lifecycle_event('continuation_ready',business=self.lifecycle_bridge.summary(),
            motion_admission=motion_summary,clock_before=stamp,clock_after=self._idle_stamp(),
            controller_generation=self.backend.arm_session.controller.generation)
        self.task_index=1;self.task_path_started=next_path_start
        self._reset_request_state()
        self._binding_readiness=self.camera_capture.preclaim_readiness(hold_verified=True,
            boundary=self._proof_boundary(stamp),candidate_task=self._candidate_task(),
            previous_receipt=previous['receipt'],previous_custody=previous['custody'])
        evidence=dict(clock=stamp,source_ref=source_ref,profile=profile.CANDIDATE,
            geometry_sha256=self._next_request['task']['world_goal_sha256'],camera_ready=True,
            resource_identity_valid=True,budget_ready=True,source_valid=True,pending_clear=True,
            motion_ready=True,motion_admission=motion_summary,**remaining)
        binding=self.lifecycle_bridge.begin_next_task(sample,evidence,self._binding_readiness)
        self.lifecycle_write_closed=False
        self._lifecycle_event('next_claim_service',evidence=evidence,business=self.lifecycle_bridge.summary())
        with same_boundary_handoff(self,stamp=stamp,binding=binding):
            self.begin_second_transport(sample,receipt,source_ref,self._next_request,
                self.lifecycle_bridge.request_summaries()[0])
        if self._idle_stamp()!=stamp:
            raise ReferenceFailure('HANDOFF_BOUNDARY_CHANGED','Task switch crossed original native boundary')
        self._lifecycle_event('continuation_submitted',binding=binding.summary(),
            current_clock=stamp,controller_generation=self.backend.arm_session.controller.generation,
            source_ref=source_ref)

    def _second_transport_arrived(self,sample,evidence):
        if self.capture_request.state!='READY_OFF':
            raise ReferenceFailure('BINDING_REQUEST','Request1 must stay READY_OFF throughout transport')
        self.capture_request.start_motion(copy.deepcopy(self.task_records[0]['capture']['off']),self._now())
        self._cache_source(sample,source_ref=self.arm_last_source_ref)
        self._camera_event('request_motion_started',request=self.capture_request.summary(),
            source_ref=copy.deepcopy(self.arm_last_source_ref),segment_start=list(sample['clock']),
            first_request_off=self.task_records[0]['capture']['off'])

    def _reset_request_state(self):
        if self.camera_failure is not None or self.camera_source_failed:
            raise ReferenceFailure('CAMERA_DEVICE_UNHEALTHY','Cannot reset a failed device for next request')
        self.capture_request=None
        self.arm_positioned=False
        self.camera_off_intent=self.camera_business_off=self.camera_begin_attempted=False
        self.camera_last_off=self.camera_on=self.camera_artifact=None
        self.camera_current_graphics=None;self.camera_graphics_queries=0
        self.camera_post_outer=0;self.camera_positioned_record=None;self.camera_final_endpoint=None
        self.camera_final_requested_at=None;self.camera_final_done=False
        self.camera_data_digest=None;self.camera_last_hold=None
        self.lifecycle_tail=self.lifecycle_guard=self.lifecycle_retirement=None
        self.lifecycle_completion_attempted=self.lifecycle_artifact_attempted=False

    def _artifact_folder(self):
        return self.output_dir/'capture'/('task_'+str(self.task_index))

    def capture_summary(self):
        v=super().capture_summary()
        v.update(mrta='DETERMINISTIC_TWO_TASK_SAME_EPISODE',task_id=self.task_index,
            prior_tasks=[dict(task_id=r['task_id'],capture=r['capture'],artifact=r['artifact']) for r in self.task_records],
            total_graphics_queries=self.camera_graphics_queries+sum(r['capture']['query_count'] for r in self.task_records
                if r['task_id']!=self.task_index))
        return v

    def summary(self):
        v=super().summary()
        v.update(analysis_use='TWO_TASK_SAME_APP_CONTINUATION',task_index=self.task_index,
            task_path_times=copy.deepcopy(self.task_path_times),same_boundary_scopes=self._handoff_scope_count,
            camera_requests=int(self.camera_begin_attempted)+sum(int(r['capture']['begin_attempted']) for r in self.task_records
                if r['task_id']!=self.task_index))
        return plain(v)

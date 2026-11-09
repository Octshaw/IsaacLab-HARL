"""One legal business claim over the existing serial CR12 execution owner.

Only after_outer_update enters lifecycle authority. Physics callbacks consume
an admitted block capability and copied sources; no new simulation loop exists.
"""
from __future__ import annotations
import copy
import hashlib
import json
import math
import numpy as np

import _cr12_lifecycle_reconnection_profile as profile
import _cr12_pose_control as pc
from _cr12_arm_positioning_runtime import ArmPositioningRuntime
from _cr12_hold_camera_runtime import HoldCameraRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_mounted_transfer_runtime import plain
from _cr12_single_view_capture import SingleViewRequest, CaptureRequestError


def completion_endpoint(completed, pending):
    if type(completed) is not int or completed < 0 or type(pending) is not bool:
        raise ValueError('Actual completed interval count and pending bool required')
    return 12*((completed+int(pending)+11)//12)


class LifecycleReconnectionRuntime(HoldCameraRuntime):
    def __init__(self, *, output_dir, candidate_contract=profile, now=None, **kwargs):
        if candidate_contract is not profile and not getattr(candidate_contract,'TWO_TASK_CONTINUATION',False):
            raise ValueError('Explicit lifecycle reconnection profile required')
        self._initialize_camera_state(output_dir,now=now)
        self.lifecycle_bridge=None
        self.lifecycle_tail=None
        self.lifecycle_guard=None
        self.lifecycle_retirement=None
        self.lifecycle_write_closed=False
        self.lifecycle_unauthorized=[]
        self.lifecycle_completion_attempted=False
        self.lifecycle_artifact_attempted=False
        self.lifecycle_terminal=False
        self.original_play_started_at=None
        ArmPositioningRuntime.__init__(self,candidate_contract=candidate_contract,**kwargs)

    def _lifecycle_event(self,name,**fields):
        self.emit(dict(event='lifecycle_runtime_'+name,clock=self.clock(),
            outer=self.camera_last_outer,phase=self.arm_phase,monotonic_seconds=self._now(),**plain(fields)))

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
            max_requests=1,mobile_single_request=True,track_global_render_opportunities=True,
            completion_evidence_guard_enabled=True)
        self._camera_event('prepared',installation=self.camera_installation,
            configuration=self.camera_config.record(),backend=self.camera_capture.summary())

    def _bind_request(self,binding):
        if self.capture_request is not None:
            raise ValueError('SingleViewRequest cannot be recreated')
        self.capture_request=SingleViewRequest(binding.goal_id,binding.attempt_id,
            self.camera_capture.product_path,binding.capture_id,delivery_policy='raw-held-with-custody')
        self._lifecycle_event('request_bound',binding=binding.summary(),
            request=self.capture_request.summary(),geometry_sha256=self.request['task']['world_goal_sha256'])

    def _start_business(self,stamp):
        from _cr12_lifecycle_reconnection_bridge import Cr12LifecycleReconnectionBridge
        source=copy.deepcopy(self._previous_valid)
        if source['clock'][0]!=1 or stamp['post_count']!=1 or self.plan is not None:
            raise ReferenceFailure('CLAIM_SERVICE_MISSED','First legal c1 service point was crossed before claim')
        if (not self.camera_initialized or self.camera_initial_off.get('updates_enabled') is not False
                or self.camera_capture.peek_retained_snapshot()['errors'] or self.capture_request is not None):
            raise ReferenceFailure('CLAIM_PRECONDITION','Prepared Camera must initialize OFF before the proposal')
        reach=float(sum(np.linalg.norm(v) for v in self.backend.model.origins)
            +np.linalg.norm(pc.scanner_from_ee(np.eye(4))[:3,3]))
        counts=self.physics_counts()
        initialization_remaining=4-int(stamp['post_count'])
        remaining_source=profile.SOURCE_LIMIT-self._source_valid_count
        remaining_physics=profile.TOTAL_PHYSICS_LIMIT-int(counts['started'])
        remaining_outer=profile.LIMITS['playing_updates']-self.camera_last_outer
        play_start=self.original_play_started_at
        if play_start is None:
            raise ReferenceFailure('CLAIM_PRECONDITION','Original PLAY wall origin is unavailable')
        remaining_wall=profile.LIMITS['playing_s']-(self._now()-play_start)
        budget_ready=(remaining_source-initialization_remaining>=profile.MEASUREMENT_COUNT
            and remaining_physics-initialization_remaining-4>=profile.MEASUREMENT_COUNT
            and remaining_outer>=profile.MEASUREMENT_COUNT+initialization_remaining
            and remaining_wall>0)
        if not budget_ready:
            raise ReferenceFailure('CLAIM_PRECONDITION','Existing source/physics/outer/PLAY budget cannot admit this request')
        # Runtime geometry is preconfigured; no actual pose is promoted to a goal.
        self.lifecycle_bridge=Cr12LifecycleReconnectionBridge(run_instance_id=str(self.output_dir.resolve()),
            on_new_binding=self._bind_request,emit=lambda event,**payload:self.emit(dict(event=event,**plain(payload))),
            camera_config=self.camera_config,arm_reach_m=reach)
        evidence=dict(clock=stamp,initial_off=copy.deepcopy(self.camera_initial_off),
            source_ref=copy.deepcopy(self._current_native_ref),profile=profile.CANDIDATE,
            geometry_sha256=self.request['task']['world_goal_sha256'],request_quota=1,
            remaining_business_intervals=profile.MEASUREMENT_COUNT,
            remaining_source_intervals=remaining_source,
            remaining_physics_intervals=remaining_physics,
            remaining_play_outer=remaining_outer,remaining_play_wall_seconds=remaining_wall,
            initialization_remaining_bound=initialization_remaining,drain_reserved=4,
            wall_scope='actual remaining original PLAY cap; completion within it remains a runtime result',
            current_owner_absent=True,camera_ready=True,initialize_off=True,
            resource_identity_valid=True,budget_ready=budget_ready)
        self.lifecycle_bridge.start(source,np.asarray(self.request['task']['world_goal']),evidence)
        self._lifecycle_event('claim_service',evidence=evidence,business=self.lifecycle_bridge.summary())

    def _require_task_write(self,step):
        if self.lifecycle_bridge is None or self.lifecycle_write_closed:
            raise ReferenceFailure('CLAIM_BEFORE_CONTROL','Task write has no live claim/binding/Ak')
        self.lifecycle_bridge.require_task_write(step)

    def _submit_index(self,index):
        step=int(self.clock()['post_count'])
        if index==0:
            if self.lifecycle_bridge is None or self.lifecycle_write_closed:
                raise ReferenceFailure('CLAIM_BEFORE_CONTROL','First carrier target has no claimed admission')
            self.lifecycle_bridge.set_business_origin(step,float(self.clock()['completed_time_s']))
        self._require_task_write(step)
        self._lifecycle_event('write_admission',kind='carrier',target_index=index,
            current_step=step,binding=self.lifecycle_bridge.binding.summary())
        return super()._submit_index(index)

    def _prediction(self,sample,q_command):
        self._require_task_write(int(sample['clock'][0]))
        return super()._prediction(sample,q_command)

    def callback(self,demo,dt,original_target):
        step=int(self.clock()['post_count'])
        observed_phase=self.arm_phase
        if self.lifecycle_bridge is not None and self._initial_post is not None and step>self._initial_post:
            try:self.lifecycle_bridge.require_completed_boundary(step)
            except Exception as exc:
                self.lifecycle_write_closed=True
                entry=dict(step=step,time=self.clock()['completed_time_s'],reason=str(exc))
                self.lifecycle_unauthorized.append(entry)
                self._lifecycle_event('unauthorized_interval',evidence=entry)
                raise
        result=super().callback(demo,dt,original_target)
        if self.lifecycle_bridge is not None and self._initial_post is not None and step>self._initial_post:
            source=self._previous_valid
            self.lifecycle_bridge.observe_completed(step,float(source['clock'][1]),
                copy.deepcopy(self._current_native_ref),observed_phase)
        return result

    def _prefix_complete(self,sample,evidence):
        if self.capture_request is None or self.capture_request.state!='READY_OFF':
            raise ReferenceFailure('BINDING_REQUEST','The claim-bound request must remain READY_OFF through prefix')
        ArmPositioningRuntime._prefix_complete(self,sample,evidence)
        self.capture_request.start_motion(copy.deepcopy(self.camera_initial_off),self._now())
        self._cache_source(sample,source_ref=self.arm_last_source_ref)
        self._camera_event('request_motion_started',request=self.capture_request.summary(),
            c0=list(self.arm_baseline),initial_off=copy.deepcopy(self.camera_initial_off))

    def _feedback_phases(self):
        return ('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD')

    def _after_arm_feedback(self,sample,current,evidence,n):
        if evidence['phase']!='COMPLETION_BLOCK_HOLD':
            return super()._after_arm_feedback(sample,current,evidence,n)
        session=self.backend.arm_session
        self._cache_source(sample,source_ref=self.arm_last_source_ref,feedback=evidence['feedback'])
        self.camera_last_hold=copy.deepcopy(evidence['feedback']['hold'])
        if self.camera_last_hold.get('passed') is not True:
            raise CaptureRequestError('CAPTURE_HOLD_LOST','Current completion-tail actual hold failed')
        if self._now()-self.camera_final_requested_at>=10:
            raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Completion tail wall limit')
        if n==session.completion_feedback_command_id:
            if session.pending is not None:
                raise ReferenceFailure('FINAL_CONTROL_PENDING','Final actual did not consume the pending command')
            self.camera_final_done=True
            self._finish_control(current)
            return
        self.arm_phase=session.phase
        self.arm_last_transaction=self.backend.submit_arm(sample,context=self._capture_context(),
            source_ref=copy.deepcopy(self.arm_last_source_ref),predicted_guard=self._prediction)

    def _begin_final(self,reason):
        if self.camera_final_requested_at is not None:return
        if reason!='off_confirmed' or not self._capture_valid():
            self.lifecycle_write_closed=True
            raise ReferenceFailure('CURRENT_COMPLETION_REJECTED','No valid OFF/capture candidate: '+reason)
        session=self.backend.arm_session
        W=int(self._previous_valid['clock'][0]-self._initial_post)
        pending=session.pending is not None
        end=completion_endpoint(W,pending)
        if W!=1023+session.feedback_count or W>2823 or end>2832:
            raise ReferenceFailure('COMPLETION_TAIL_BUDGET','Current OFF boundary differs from the request budget')
        self.camera_final_requested_at=self._now()
        self.lifecycle_tail=dict(W=W,p=int(pending),B=end,intervals=end-W,
            start_clock=list(self._previous_valid['clock']),final_native_step=self._initial_post+end,
            final_arm_tick=end-1023,includes_final_feedback=True,extra_FINAL1=0)
        session.request_completion_block_hold(end-1023)
        self.arm_phase=session.phase
        self._lifecycle_event('completion_tail_selected',reason=reason,tail=self.lifecycle_tail,
            pending=copy.deepcopy(session.pending),request=self.capture_request.summary())
        if end==W:
            self.camera_final_done=True
            self._finish_control(None)

    def _finish_control(self,current):
        # Physical feedback closes the write capability. Authority runs later on
        # the main thread, after owner exit, with no intervening physics.
        self.lifecycle_write_closed=True
        if current is not None:
            self.camera_final_endpoint=self._endpoint('hold_camera_final_endpoint',current)
            self._static_refs['hold_camera_final_endpoint_state']=dict(event='hold_camera_final_endpoint_state',
                journal_sequence=self._raw_prefix['last_sequence'])
        self.backend.arm_session.stop(None)
        self.arm_phase='COMPLETION_READY'
        self._lifecycle_event('final_control_feedback',pending=copy.deepcopy(self.backend.arm_session.pending),
            last_commit=copy.deepcopy(self.backend.arm_session.last_committed),
            last_feedback=copy.deepcopy(self.backend.arm_session.last_feedback),tail=self.lifecycle_tail)

    def _boundary(self,stamp):
        request=self.capture_request
        held=bool(self.camera_last_hold and self.camera_last_hold.get('passed') is True)
        errors=self.camera_capture.peek_retained_snapshot()['errors']
        off=self.camera_last_off if self.camera_business_off else self.camera_initial_off
        return dict(physics_step=int(stamp['post_count']),goal_id=request.ids['goal_id'],
            capture_id=request.ids['capture_id'],off_confirmed=bool(off and
                (off.get('confirmed') if self.camera_business_off else off.get('updates_enabled') is False)),
            holding=held,continuous_hold=held and self.camera_failure is None,
            native_valid=self._idle_stamp()==stamp and not self.camera_source_failed,
            resource_healthy=not errors and self.camera_failure is None,
            no_pending_data=not request.acquired,
            joint_pending=bool(getattr(self.backend,'arm_session',None) is not None
                and self.backend.arm_session.pending is not None))

    def _retire_camera(self,receipt):
        bridge=self.lifecycle_bridge
        result=self.camera_capture.retire_request(self.capture_request.ids,authority_receipt=receipt,
            receipt_validator=lambda supplied,ids: supplied is receipt and supplied.binding is bridge.binding
                and all(getattr(supplied.binding,key)==value for key,value in ids.items()),
            hold_verified=self.camera_last_hold is not None and self.camera_last_hold.get('passed') is True)
        self.lifecycle_retirement=result
        self._lifecycle_event('completion_retirement',receipt=receipt.summary(),camera=result)
        return result

    def after_outer_update(self,outer):
        super().after_outer_update(outer)
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:return
        try:
            if self.first_failure is not None:
                if self.lifecycle_bridge is not None:self.lifecycle_bridge.fail(self.first_failure)
                return
            stamp=self._idle_stamp()
            if stamp is None:return
            if self.lifecycle_bridge is None:
                if self.camera_initialized:self._start_business(stamp)
                return
            if not self.lifecycle_bridge.block_ready:return
            boundary=self._boundary(stamp)
            completion=guard=None
            if self.camera_final_done:
                if self.lifecycle_completion_attempted:
                    raise ReferenceFailure('DUPLICATE_COMPLETION','Final block cannot be submitted twice')
                self.lifecycle_completion_attempted=True
                if not self._capture_valid() or self.backend.arm_session.pending is not None:
                    raise ReferenceFailure('CURRENT_COMPLETION_REJECTED','Final source/capture/pending qualification failed')
                eligible=self.camera_capture.eligible_to_retire(self.capture_request.ids,
                    hold_verified=bool(self.camera_last_hold and self.camera_last_hold.get('passed')))
                if not eligible['eligible'] or self._idle_stamp()!=stamp:
                    raise ReferenceFailure('CURRENT_COMPLETION_REJECTED','Current eligibility or native boundary changed')
                boundary=self._boundary(stamp)
                boundary['off_confirmed']=eligible['off']['confirmed'] is True
                boundary['resource_healthy']=eligible['resource_healthy'] is True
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
            if terminal:
                self.lifecycle_terminal=True
                self.arm_phase='CAPTURE_COMPLETE'
                self._save_lifecycle_artifact()
                self._terminal_raw_recorded=True
                self._lifecycle_event('terminal',business=self.lifecycle_bridge.summary(),
                    capture=self.capture_summary(),physical_stop='STOP_UNCONFIRMED')
                self._latch_stop_intent('lifecycle_single_request_terminal')
                self.seal()
        except Exception as exc:
            self.lifecycle_write_closed=True
            if self.lifecycle_bridge is not None:self.lifecycle_bridge.fail(exc)
            self._camera_fault(exc,where='lifecycle_main')
            self._abort_main(exc)

    def _save_lifecycle_artifact(self):
        if self.lifecycle_artifact_attempted:return
        custody=None if self.capture_request is None else self.capture_request.peek_custody()
        retained=self.camera_capture.peek_retained_snapshot()
        if custody is None:custody=retained.get('snapshot')
        if custody is None:return
        self.lifecycle_artifact_attempted=True
        try:
            from _cr12_camera_capture import save_rgba_png
            folder=self._artifact_folder();folder.mkdir(exist_ok=True,parents=True)
            artifact=save_rgba_png(folder/'rgba.png',custody['rgba'])
            business={} if self.lifecycle_bridge is None else self.lifecycle_bridge.summary()
            metadata=dict(schema='cr12_lifecycle_reconnection_custody_v1',metadata=custody['metadata'],
                geometry_sha256=self.request['task']['world_goal_sha256'],
                pixel_sha256=hashlib.sha256(custody['rgba'].tobytes(order='C')).hexdigest(),
                artifact=artifact,qualified=self._capture_valid() and not retained['errors'],
                backend_errors=retained['errors'],
                request=None if self.capture_request is None else self.capture_request.summary(),
                positioned_history=self.camera_positioned_record,off=self.camera_last_off,
                current_completion=self.lifecycle_guard,camera_retirement=self.lifecycle_retirement,
                lifecycle=business,physical_stop='STOP_UNCONFIRMED')
            with (folder/'metadata.json').open('x',encoding='utf-8') as f:
                json.dump(plain(metadata),f,ensure_ascii=False,indent=2,allow_nan=False)
            artifact['metadata_path']=str((folder/'metadata.json').resolve())
            artifact['metadata_sha256']=hashlib.sha256((folder/'metadata.json').read_bytes()).hexdigest()
            self.camera_artifact=artifact
            if self.capture_request is not None and self.capture_request.acquired:
                self.capture_request.record_artifact(artifact['path'])
            self._camera_event('artifact',evidence=artifact,pixel_sha256=metadata['pixel_sha256'],
                qualified=metadata['qualified'])
            self._lifecycle_event('artifact',evidence=artifact,after_terminal_ack=self.lifecycle_terminal)
        except Exception as exc:
            if self.capture_request is not None and self.capture_request.acquired:
                self.capture_request.record_artifact(error=exc)
            self._camera_fault(exc,where='local_save_after_authority')

    def close_camera(self):
        if self.camera_closed or self.camera_capture is None:return
        self.camera_closed=True
        try:
            if not self.camera_business_off:self._request_off_main()
            self._save_lifecycle_artifact()
        except Exception as exc:self._camera_fault(exc,where='camera_closeout')
        finally:
            try:
                self.camera_release=self.camera_capture.release()
                self._camera_event('release',evidence=self.camera_release,backend=self.camera_capture.summary())
            except Exception as exc:self._camera_fault(exc,where='camera_release')
            self._camera_event('closeout',capture=self.capture_summary())

    def _artifact_folder(self):
        return self.output_dir/'capture'

    def _complete(self):
        if self.arm_phase=='PASSIVE_PREFIX':return super()._complete()
        return bool(super()._complete() and self.lifecycle_terminal)

    def capture_summary(self):
        result=super().capture_summary()
        result.update(host='CANONICAL_LIFECYCLE',mrta='DETERMINISTIC_SINGLE_REQUEST',learning='NOT_RUN')
        return result

    def summary(self):
        result=super().summary()
        result.update(analysis_use='SINGLE_REQUEST_EXECUTION_TO_LIFECYCLE',
            control_authority='CLAIM_BOUND_BLOCK_CAPABILITY',lifecycle_reconnection=dict(
                business=None if self.lifecycle_bridge is None else self.lifecycle_bridge.summary(),
                tail=self.lifecycle_tail,guard=self.lifecycle_guard,camera_retirement=self.lifecycle_retirement,
                write_closed=self.lifecycle_write_closed,unauthorized_intervals=self.lifecycle_unauthorized,
                terminal=self.lifecycle_terminal,completion_attempted=self.lifecycle_completion_attempted))
        return plain(result)

"""One fixed-world controller and one Camera request on the existing owner.

No physics or render advance is defined here. Physics callbacks publish copied
context; Camera APIs run only after the original main-thread update returns.
"""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import threading
import time
import numpy as np

import _cr12_hold_camera_profile as profile
import _cr12_pose_control as pc
from _cr12_arm_positioning_runtime import ArmPositioningRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_mounted_transfer_runtime import plain
from _cr12_single_view_capture import SingleViewRequest, CaptureRequestError, check_arrived_hold


class HoldCameraRuntime(ArmPositioningRuntime):
    def __init__(self, *, output_dir, candidate_contract=profile, now=None, **kwargs):
        if candidate_contract is not profile:
            raise ValueError('Explicit hold/Camera profile required')
        self._initialize_camera_state(output_dir,now=now)
        super().__init__(candidate_contract=candidate_contract,**kwargs)

    def _initialize_camera_state(self,output_dir,*,now=None):
        self.output_dir=Path(output_dir)
        self._now=time.monotonic if now is None else now
        self.camera_capture=self.camera_config=self.capture_request=None
        self.camera_installation=self.camera_initial_off=self.camera_initial_configuration=None
        self.camera_initialized=False
        self.camera_prepared_at=self.camera_initialization_started=None
        self.camera_initialization_seconds=0.
        self.camera_initialization_returns=0
        self.camera_failure=None;self.camera_secondary_errors=[]
        self.camera_off_intent=False;self.camera_business_off=False
        self.camera_begin_attempted=False
        self.camera_last_off=self.camera_on=self.camera_artifact=self.camera_release=None
        self.camera_current_graphics=self.camera_last_context=None
        self.camera_graphics_queries=0;self.camera_last_outer=0
        self.camera_post_outer=0;self.camera_first_outer_time=None
        self.camera_positioned_record=None;self.camera_final_endpoint=None
        self.camera_final_requested_at=None;self.camera_final_done=False
        self.camera_closed=False;self.camera_data_digest=None
        self.camera_last_hold=None;self.camera_source_failed=False
        self.camera_graphics_reader=None
        self._camera_owner_idle=threading.Event();self._camera_owner_idle.set()
        self._camera_pending_main_failure=None
        self.camera_owner_wait_count=0;self.camera_owner_wait_seconds=0.
        self._camera_main_thread=threading.get_ident()

    def run_legacy(self,demo,dt,original_dispatch):
        # The existing owner still performs the sole dispatch. Publish only a
        # Python completion signal after its durable exit and lock release.
        self._camera_owner_idle.clear()
        try:return super().run_legacy(demo,dt,original_dispatch)
        finally:
            if self._seq_owner is None and not self._seq_lock.locked() and not self._legacy_busy:
                pending=self._camera_pending_main_failure
                self._camera_pending_main_failure=None
                if pending is not None:self.fail(pending,where='camera_main_invalid_execution')
                self._camera_owner_idle.set()

    def _wait_for_original_owner(self):
        if self._seq_owner is None and not self._seq_lock.locked() and not self._legacy_busy:return
        before=self._now();stamp=self.clock()
        source=None if self._previous_valid is None else list(self._previous_valid['clock'])
        # Scheduling wait only; this never acquires control ownership or advances
        # physics. A short return is not a new failure threshold. Existing phase
        # wall clocks include every wait and are checked immediately afterwards.
        timeout=1.
        if not self.camera_initialized and self.camera_initialization_started is not None:
            timeout=min(timeout,max(0.,30.-(before-self.camera_initialization_started)))
        request=self.capture_request
        if request is not None:
            boundary=request.close_boundary or request.capture_boundary
            limit=30. if request.close_boundary is not None else 60.
            if boundary is not None:timeout=min(timeout,max(0.,limit-(before-boundary['wall_time'])))
        if self.camera_final_requested_at is not None:
            timeout=min(timeout,max(0.,10.-(before-self.camera_final_requested_at)))
        released=self._camera_owner_idle.wait(timeout)
        elapsed=self._now()-before
        self.camera_owner_wait_count+=1;self.camera_owner_wait_seconds+=elapsed
        self._camera_event('owner_wait',before_clock=stamp,after_clock=self.clock(),
            before_source_clock=source,after_source_clock=None if self._previous_valid is None
                else list(self._previous_valid['clock']),waited_seconds=elapsed,completion_signal=released,
            owner_absent=self._seq_owner is None,lock_locked=self._seq_lock.locked(),legacy_busy=self._legacy_busy)

    def _abort_main(self,exc):
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:
            # Let the in-flight valid transaction/record finish. No external
            # sealing or closed-gate mutation is performed inside that owner.
            self._camera_pending_main_failure=exc
            return
        self.fail(exc,where='camera_main_invalid_execution')

    def _camera_event(self,name,**fields):
        self.emit(dict(event='hold_camera_'+name,clock=self.clock(),
            outer=self.camera_last_outer,phase=self.arm_phase,monotonic_seconds=self._now(),**plain(fields)))

    def prepare_camera(self,stage,context):
        """Main thread, stopped Stage, once. Never author a world pose/plate."""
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
            max_requests=1,mobile_single_request=True,track_global_render_opportunities=True)
        self._camera_event('prepared',installation=self.camera_installation,
            configuration=self.camera_config.record(),backend=self.camera_capture.summary())

    def _receive_context(self):
        # Sensor callback: Python copies only, never query native state here.
        return copy.deepcopy(self.camera_last_context or {'status':'NO_CURRENT_SOURCE',
            'time_semantics':'receive-time cached state; not an exact exposure pose'})

    def _cache_source(self,sample,*,source_ref=None,feedback=None):
        scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
        state=dict(source_clock=list(sample['clock']),source_ref=copy.deepcopy(source_ref),
            identity=copy.deepcopy(sample['identity']),link6_world=plain(sample['body_poses']['link_6']),
            scanner_world=plain(scanner),q=plain(sample['q']),dq=plain(sample['dq']),
            time_semantics='receive-time cached state; not an exact exposure pose',
            graphical_query=copy.deepcopy(self.camera_current_graphics))
        session=getattr(self.backend,'arm_session',None) if self.backend is not None else None
        if session is not None:
            state.update(controller_id=hex(id(session.controller)),generation=session.controller.generation,
                fixed_world_goal=plain(session.goal),feedback_command_id=None if feedback is None else feedback['command_id'])
        self.camera_last_context=state

    def _prefix_complete(self,sample,evidence):
        if not self.camera_initialized or self.camera_initial_off is None:
            raise ReferenceFailure('CAMERA_INITIALIZATION_FAILED','Camera OFF initialization missing at c0')
        super()._prefix_complete(sample,evidence)
        self.capture_request=SingleViewRequest(self.request['task']['world_goal_sha256'],self.fixture_attempt_id,
            self.camera_capture.product_path,self.fixture_attempt_id+'_capture_1',delivery_policy='raw-held-with-custody')
        self.capture_request.start_motion(copy.deepcopy(self.camera_initial_off),self._now())
        self._cache_source(sample,source_ref=self.arm_last_source_ref)
        self._camera_event('request_created',request=self.capture_request.summary(),
            c0=list(self.arm_baseline),initial_off=copy.deepcopy(self.camera_initial_off))

    def _feedback_phases(self):
        return ('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','FINAL_FEEDBACK')

    def _tick(self,sample,feedback,n):
        session=self.backend.arm_session
        local_n=n-getattr(session,'segment_start_command_id',0)
        position,orientation=pc.pose_error(pc.scanner_from_ee(sample['body_poses']['link_6']),session.goal)
        monitor=feedback.get('monitor') or {}
        return dict(step=local_n,controlled_time_s=local_n*pc.DT,physics_time_s=float(sample['clock'][1]),
            dq=plain(sample['dq']),pose_reached=bool(session.positioned and not self.arm_positioned),
            sample=dict(target_position_error_m=position,target_orientation_error_rad=orientation,
                stable_samples=monitor.get('stable_count',0),stable_span_s=monitor.get('stable_span_s',0.)))

    def _after_arm_feedback(self,sample,current,evidence,n):
        session=self.backend.arm_session
        self._cache_source(sample,source_ref=self.arm_last_source_ref,feedback=evidence['feedback'])
        self.camera_last_hold=copy.deepcopy(evidence['feedback'].get('hold'))
        if evidence['phase']=='FINAL_FEEDBACK':
            if self.camera_last_hold is not None and self.camera_last_hold.get('passed') is False:
                self._camera_fault(CaptureRequestError('CAPTURE_HOLD_LOST',
                    self.camera_last_hold.get('message','Final actual hold is invalid')),where='final_actual_hold')
            self.camera_final_done=True
            self._finish_control(current)
            return
        tick=self._tick(sample,evidence['feedback'],n)
        try:
            self.capture_request.observe_tick(tick,self.camera_on is not None and not self.camera_business_off,self._now())
        except CaptureRequestError as exc:
            self._camera_fault(exc,where='current_hold_or_request_budget')
        if session.positioned and not self.arm_positioned:
            self.arm_positioned=True
            self.execution_endpoint_state_evidence=self._endpoint('execution_endpoint',current)
            self._endpoint_checked=True
            self.camera_positioned_record=dict(arm_tick=n,clock=list(sample['clock']),
                controller_id=hex(id(session.controller)),generation=session.controller.generation,
                source_ref=copy.deepcopy(self.arm_last_source_ref),feedback=copy.deepcopy(evidence['feedback']))
            self._camera_event('positioned',evidence=self.camera_positioned_record)
            if self.capture_request.failure is None:
                starting=self.capture_request.capture_starting(self._now())
                self._camera_event('capture_starting',evidence=starting)
        self.arm_phase=session.phase
        # A failure of current hold invalidates acquisition but does not invent
        # a source/control failure. Its OFF intent is served on the main thread.
        if self.camera_off_intent and session.positioned:
            self._enter_hold_off()
        request_n=n-getattr(session,'segment_start_command_id',0)
        if request_n>=self.arm_profile.REQUEST_LIMIT:
            # One pending next command is allowed only as the explicitly bounded
            # tail. The main return will terminate/confirm the ordinary request.
            if request_n>self.arm_profile.REQUEST_LIMIT:
                raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Ordinary request exceeded1800')
        self.arm_last_transaction=self.backend.submit_arm(sample,context=self._capture_context(),
            source_ref=copy.deepcopy(self.arm_last_source_ref),predicted_guard=self._prediction)

    def _camera_fault(self,exc,*,where):
        error=dict(where=where,type=type(exc).__name__,category=getattr(exc,'category','CAMERA_FAILURE'),message=str(exc))
        if self.camera_failure is None:
            self.camera_failure=error
            self._camera_event('failure',failure=error,source_failed=self.camera_source_failed)
        elif error!=self.camera_failure and len(self.camera_secondary_errors)<8:
            self.camera_secondary_errors.append(error)
        if self.capture_request is not None:
            self.capture_request.fail(error['category'],error['message'])
            if self.capture_request.close_boundary is None and self.capture_request.state!='STOP_UNCONFIRMED':
                self.capture_request.request_close(self._now())
        self.camera_off_intent=True

    def _idle_stamp(self):
        if threading.get_ident()!=self._camera_main_thread:
            raise RuntimeError('Camera service must remain on its preparing main thread')
        if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:
            return None
        stamp=copy.deepcopy(self.clock())
        if stamp.get('pending') or stamp.get('phase')!='OUTSIDE_STEP':return None
        source=self._previous_valid
        if source is None or list(source['clock'])!=[stamp['post_count'],stamp['completed_time_s']]:return None
        return stamp

    def _read_graphics(self,source,stamp):
        from _cr12_camera_mount import actual_camera_pose,read_local_mount,read_optics
        if self.camera_graphics_reader is not None:
            return self.camera_graphics_reader(source,stamp)
        capture=self.camera_capture
        return dict(pose=actual_camera_pose(capture.camera,source['body_poses']['link_6'],self.camera_config,
            clock=source['clock'],phase=self.arm_phase,publication_mode='engine_published',
            expected_camera_prim_path=capture.camera_prim_path,require_match=False),
            local_mount=read_local_mount(capture.camera,self.camera_config),
            optics=read_optics(capture.camera,self.camera_config),device=capture.device_identity())

    def _graphics(self,stamp):
        source=copy.deepcopy(self._previous_valid)
        self.camera_graphics_queries+=1
        if self.camera_graphics_queries>profile.POST_POSITIONING_OUTER_LIMIT:
            raise CaptureRequestError('GRAPHICS_BUDGET','Camera query limit exhausted')
        result=None;read_error=None
        try:result=self._read_graphics(source,stamp)
        except Exception as exc:read_error=exc
        after=self._idle_stamp()
        evidence=dict(before=stamp,after=after,source_ref=copy.deepcopy(self.arm_last_source_ref),
            source_clock=list(source['clock']),query=result,owner_active=False,
            boundary_current=after==stamp,read_error=None if read_error is None else dict(
                type=type(read_error).__name__,message=str(read_error)))
        self._camera_event('graphics',evidence=evidence)
        if after!=stamp:return False
        if read_error is not None:raise read_error
        if result['pose'].get('pass') is not True or result['local_mount'].get('pass') is not True:
            raise CaptureRequestError('GRAPHICS_MISMATCH','Independent Camera readback/config differs')
        position,angle=pc.pose_error(pc.scanner_from_ee(source['body_poses']['link_6']),self.backend.arm_session.goal)
        check_arrived_hold(position,angle,source['dq'])
        self.camera_current_graphics=evidence
        self._cache_source(source,source_ref=self.arm_last_source_ref,feedback=self.arm_last_feedback)
        return True

    def _request_off_main(self):
        if self.camera_business_off:return
        boundary=None
        if self.capture_request is not None:
            boundary=self.capture_request.request_close(self._now())
        self.camera_business_off=True # a fallible attempt must never be retried
        self.camera_last_off=self.camera_capture.request_off(boundary)
        self._camera_event('off_requested',evidence=self.camera_last_off,
            request=None if self.capture_request is None else self.capture_request.summary(),
            backend=self.camera_capture.summary())
        session=getattr(self.backend,'arm_session',None) if self.backend is not None else None
        if session is not None and session.positioned and not self.camera_source_failed:
            self._enter_hold_off()

    def _enter_hold_off(self):
        session=self.backend.arm_session
        before=session.phase
        phase_context=session.request_hold_off();self.arm_phase=session.phase
        if before!=session.phase:
            self._camera_event('hold_off_started',evidence=phase_context)

    def _begin_final(self,reason):
        if self.camera_final_requested_at is not None:return
        self.camera_final_requested_at=self._now()
        session=getattr(self.backend,'arm_session',None)
        if session is None or self.camera_source_failed:return
        session.request_final_feedback();self.arm_phase=session.phase
        self._camera_event('final_feedback_requested',reason=reason,pending=copy.deepcopy(session.pending),
            request=self.capture_request.summary())
        if session.pending is None:
            self.camera_final_done=True
            self._finish_control(None)

    def _finish_control(self,current):
        if current is not None:
            self.camera_final_endpoint=self._endpoint('hold_camera_final_endpoint',current)
            self._static_refs['hold_camera_final_endpoint_state']=dict(event='hold_camera_final_endpoint_state',
                journal_sequence=self._raw_prefix['last_sequence'])
        self.backend.arm_session.stop(None)
        self.arm_phase='CAPTURE_COMPLETE' if self._capture_valid() else 'CAPTURE_FAILED'
        self._terminal_raw_recorded=True
        self._camera_event('terminal',status=self.arm_phase,capture=self.capture_summary(),
            session=self.backend.arm_session.summary(),physical_stop='STOP_UNCONFIRMED')
        self._latch_stop_intent('hold_camera_finite_result')
        self.seal()

    def after_outer_update(self,outer):
        """Called once after the existing app.update returns; never advances it."""
        if type(outer) is not int or outer<=self.camera_last_outer:
            raise ValueError('Main outer return must be new and increasing')
        self.camera_last_outer=outer
        now=self._now()
        if self.camera_first_outer_time is None:self.camera_first_outer_time=now
        if self.camera_capture is None:return
        try:
            if not self.camera_initialized and self.camera_initialization_started is None:
                self.camera_initialization_started=now
            self._wait_for_original_owner()
            now=self._now()
            if self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy:
                if not self.camera_initialized:
                    self.camera_initialization_returns=min(self.camera_initialization_returns+1,
                        profile.CAMERA_INITIALIZATION_OUTER_LIMIT)
                    exhausted=(self.camera_initialization_returns>=profile.CAMERA_INITIALIZATION_OUTER_LIMIT
                        or now-self.camera_initialization_started>=profile.CAMERA_INITIALIZATION_SECONDS)
                    if exhausted:
                        error=CaptureRequestError('CAMERA_INITIALIZATION_TIMEOUT','Original owner did not release within initialization budget')
                        self._camera_fault(error,where='main_camera_service')
                        self._abort_main(error)
                # The executing callback retains all FSM/phase mutations. Its
                # real observe_tick also checks the existing wall/tick budgets.
                return
            if self.camera_source_failed or self.first_failure is not None:
                self.camera_off_intent=True
                self._request_off_main()
                return
            stamp=self._idle_stamp()
            if not self.camera_initialized:
                if (self.camera_initialization_returns>=profile.CAMERA_INITIALIZATION_OUTER_LIMIT
                        or now-self.camera_initialization_started>=profile.CAMERA_INITIALIZATION_SECONDS):
                    raise CaptureRequestError('CAMERA_INITIALIZATION_TIMEOUT','No legal Camera initialization boundary')
                self.camera_initialization_returns+=1
                if stamp is None:
                    if self.camera_initialization_returns==profile.CAMERA_INITIALIZATION_OUTER_LIMIT:
                        raise CaptureRequestError('CAMERA_INITIALIZATION_TIMEOUT','No legal Camera initialization boundary')
                    return
                before=self._now()
                self.camera_initial_off=self.camera_capture.initialize_off(physics_sim_view=self.sim_view)
                self.camera_initialized=True
                self.camera_initialization_seconds=self._now()-before
                if (self._idle_stamp()!=stamp
                        or self._now()-self.camera_initialization_started>=profile.CAMERA_INITIALIZATION_SECONDS):
                    raise CaptureRequestError('CAMERA_INITIALIZATION_BOUNDARY','Initialization crossed source or time cap')
                self._camera_event('initialized_off',evidence=self.camera_initial_off,
                    before=stamp,after=self._idle_stamp(),backend=self.camera_capture.summary())
            if not self.arm_positioned:
                self._check_preposition_budget(outer,now)
                return
            self._check_request_budget()
            self.camera_post_outer+=1
            if self.camera_post_outer>=profile.POST_POSITIONING_OUTER_LIMIT and not self.camera_final_done:
                raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Post-positioning outer budget exhausted; pending feedback unconfirmed')
            if self.camera_final_requested_at is not None:
                if self._now()-self.camera_final_requested_at>=profile.FINAL_FEEDBACK_SECONDS and not self.camera_final_done:
                    raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Last pending feedback wall limit')
                if self.camera_business_off:self._observe_off_main(outer,terminal=True)
                return
            request=self.capture_request
            if self.camera_off_intent:
                self._request_off_main()
            elif stamp is not None and self._graphics(stamp):
                if self.camera_on is None:
                    request.check_before_tick(self._now())
                    if self.camera_begin_attempted:raise CaptureRequestError('ON_RETRY','A second begin is forbidden')
                    self.camera_begin_attempted=True
                    self._camera_event('on_attempt',ids=request.ids,boundary=request.capture_boundary)
                    self.camera_on=self.camera_capture.begin_capture(request.ids,request.capture_boundary)
                    request.capture_started(self.camera_on)
                    self._camera_event('on',evidence=self.camera_on,request=request.summary(),
                        graphics=copy.deepcopy(self.camera_current_graphics),backend=self.camera_capture.summary())
                snapshot=self.camera_capture.poll_snapshot()
                if snapshot is not None and not request.acquired:
                    request.retain_custody(snapshot);request.accept_frame(snapshot['metadata'],self._now())
                    self.camera_capture.mark_snapshot_accepted(request.ids)
                    custody=request.peek_custody()
                    self.camera_data_digest=hashlib.sha256(custody['rgba'].tobytes(order='C')).hexdigest()
                    self._camera_event('data',metadata=custody['metadata'],shape=list(custody['rgba'].shape),
                        dtype=str(custody['rgba'].dtype),pixel_sha256=self.camera_data_digest,
                        writeable=bool(custody['rgba'].flags.writeable),request=request.summary(),
                        graphics=copy.deepcopy(self.camera_current_graphics))
                    self.camera_off_intent=True
                    self._request_off_main()
            if self.camera_business_off:self._observe_off_main(outer)
        except Exception as exc:
            self._camera_fault(exc,where='main_camera_service')
            if not self.arm_positioned or self.camera_source_failed or isinstance(exc,ReferenceFailure):
                self._abort_main(exc)
            else:
                try:
                    self._request_off_main()
                    # An OFF API/observer failure cannot be retried indefinitely.
                    if self.camera_business_off and self.camera_last_off is None:self._begin_final('off_call_failure')
                except Exception as secondary:
                    self._camera_fault(secondary,where='secondary_off')
                    self._begin_final('off_failure')
        finally:
            self._check_request_budget()

    def _check_preposition_budget(self,outer,now):
        if outer-self.camera_initialization_returns>2400 or now-self.camera_first_outer_time-self.camera_initialization_seconds>=720:
            raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Original prefix/positioning budget exhausted')

    def _check_request_budget(self):
        request=self.capture_request
        if (request is None or not self.arm_positioned or self.camera_source_failed
                or self.camera_final_requested_at is not None or self.first_failure is not None
                or self._seq_owner is not None or self._seq_lock.locked() or self._legacy_busy):return
        try:request.check_before_tick(self._now())
        except CaptureRequestError as exc:
            self._camera_fault(exc,where='before_next_tick')
            if request.close_boundary is not None and (request.state=='STOP_UNCONFIRMED'
                    or request.step-request.close_boundary['physics_step']>=240
                    or self._now()-request.close_boundary['wall_time']>=30):
                self._begin_final('off_or_total_budget')
            else:
                try:self._request_off_main()
                except Exception as secondary:
                    self._camera_fault(secondary,where='secondary_off')
                    self._begin_final('off_call_failure')

    def _observe_off_main(self,outer,*,terminal=False):
        evidence=self.camera_capture.observe_close_at_outer(outer)
        self.camera_last_off=copy.deepcopy(evidence)
        backend_errors=self.camera_capture.peek_retained_snapshot()['errors']
        self._camera_event('off_observation',evidence=evidence,
            request_step=None if self.capture_request is None else self.capture_request.step,
            backend_errors=backend_errors)
        if backend_errors:
            first=backend_errors[0]
            self._camera_fault(CaptureRequestError(first.get('category','CAMERA_BACKEND_ERROR'),
                first.get('message',str(first))),where='camera_backend_off')
        request=self.capture_request
        if terminal:
            if request is not None and request.off_confirmed and not evidence.get('confirmed'):
                request.off_confirmed=False
                request.stop_unconfirmed('OFF_REVOKED','New output or invalid evidence after OFF confirmation')
                self._camera_fault(CaptureRequestError('OFF_REVOKED','OFF invalidated before release'),where='late_off')
            return
        if request is not None:
            try:request.observe_close(evidence,self._now())
            except CaptureRequestError as exc:
                self._camera_fault(exc,where='off_observation')
                if request.state=='STOP_UNCONFIRMED':self._begin_final('off_budget')
            if request.off_confirmed:self._begin_final('off_confirmed')

    def fail(self,exc,*,where):
        if where!='camera_main_invalid_execution':self.camera_source_failed=True
        self.camera_off_intent=True
        if self.capture_request is not None:
            self.capture_request.stop_unconfirmed(getattr(exc,'category','SOURCE_INVALID'),str(exc))
        return super().fail(exc,where=where)

    def _capture_valid(self):
        q=self.capture_request
        return bool(q is not None and q.acquired and q.off_confirmed and q.failure is None
            and self.camera_failure is None and self.camera_current_graphics is not None
            and self.camera_last_off is not None and self.camera_last_off.get('confirmed') is True)

    def _complete(self):
        if self.arm_phase=='PASSIVE_PREFIX':return super()._complete()
        session=getattr(self.backend,'arm_session',None)
        return bool(self.arm_positioned and self.camera_final_done and self._capture_valid()
            and session is not None and session.pending is None and self.arm_partial==0
            and self.arm_complete==self.arm_attempted==self.arm_durable
            and self._durable_samples==self._complete_samples==self.arm_baseline[0]+self.arm_complete
            and self.first_failure is None and self._forbidden_writes_zero())

    def close_camera(self):
        """Main thread after the finite physics loop, including failed prefixes."""
        if self.camera_closed or self.camera_capture is None:return
        self.camera_closed=True
        try:
            if not self.camera_business_off:self._request_off_main()
            if self.camera_initialized and self.camera_business_off:
                # Same outer cannot earn a second opportunity/readback.
                self._observe_off_main(self.camera_last_outer,terminal=True)
        except Exception as exc:
            if self.capture_request is not None:
                self.capture_request.off_confirmed=False
                self.capture_request.stop_unconfirmed('OFF_UNCONFIRMED',str(exc))
            self._camera_fault(exc,where='final_off_check')
        try:
            request=self.capture_request
            custody=None if request is None else request.peek_custody()
            if custody is None:
                retained=self.camera_capture.peek_retained_snapshot()
                custody=retained.get('snapshot')
            if custody is not None:
                from _cr12_camera_capture import save_rgba_png
                folder=self.output_dir/'capture';folder.mkdir(exist_ok=True)
                artifact=save_rgba_png(folder/'rgba.png',custody['rgba'])
                metadata=dict(schema='cr12_hold_camera_local_custody_v1',metadata=custody['metadata'],
                    pixel_sha256=hashlib.sha256(custody['rgba'].tobytes(order='C')).hexdigest(),
                    artifact=artifact,qualified=self._capture_valid(),request=None if request is None else request.summary(),
                    positioned_history=copy.deepcopy(self.camera_positioned_record),off=copy.deepcopy(self.camera_last_off),
                    physical_stop='STOP_UNCONFIRMED',host_receipt=None,host_C_R=0)
                with (folder/'metadata.json').open('x',encoding='utf-8') as handle:
                    json.dump(plain(metadata),handle,ensure_ascii=False,indent=2,allow_nan=False)
                artifact['metadata_path']=str((folder/'metadata.json').resolve())
                artifact['metadata_sha256']=hashlib.sha256((folder/'metadata.json').read_bytes()).hexdigest()
                self.camera_artifact=artifact
                if request is not None and request.acquired:request.record_artifact(artifact['path'])
                self._camera_event('artifact',evidence=artifact,pixel_sha256=metadata['pixel_sha256'],
                    qualified=metadata['qualified'])
        except Exception as exc:
            if self.capture_request is not None and self.capture_request.acquired:
                self.capture_request.record_artifact(error=exc)
            self._camera_fault(exc,where='local_save_or_close')
        finally:
            try:
                self.camera_release=self.camera_capture.release()
                self._camera_event('release',evidence=self.camera_release,backend=self.camera_capture.summary())
            except Exception as exc:self._camera_fault(exc,where='camera_release')
            self._camera_event('closeout',capture=self.capture_summary())

    def capture_summary(self):
        return plain(dict(schema='cr12_hold_camera_runtime_v1',positioned_history=self.camera_positioned_record,
            current_hold=self.camera_last_hold,graphics=self.camera_current_graphics,
            request=None if self.capture_request is None else self.capture_request.summary(),
            on=self.camera_on,off=self.camera_last_off,artifact=self.camera_artifact,release=self.camera_release,
            pixel_sha256=self.camera_data_digest,first_failure=self.camera_failure,
            secondary_errors=self.camera_secondary_errors,source_failed=self.camera_source_failed,
            camera_initialized=self.camera_initialized,initial_off=self.camera_initial_off,
            query_count=self.camera_graphics_queries,post_positioning_outer=self.camera_post_outer,
            initialization_returns=self.camera_initialization_returns,
            initialization_seconds=self.camera_initialization_seconds,last_outer=self.camera_last_outer,
            owner_wait_count=self.camera_owner_wait_count,owner_wait_seconds=self.camera_owner_wait_seconds,
            begin_attempted=self.camera_begin_attempted,business_off_attempted=self.camera_business_off,
            final_feedback_requested=self.camera_final_requested_at,final_feedback_complete=self.camera_final_done,
            final_endpoint=self.camera_final_endpoint,control_and_data_complete=self._capture_valid() and self.camera_final_done,
            local_capture_complete=self._capture_valid() and self.camera_final_done and self.camera_artifact is not None,
            physical_stop='STOP_UNCONFIRMED',host='NOT_RUN',mrta='NOT_RUN',learning='NOT_RUN'))

    def summary(self):
        value=super().summary()
        value.update(hold_camera=self.capture_summary(),analysis_use='SINGLE_RGBA_LOCAL_CUSTODY',
            control_authority='FIXTURE_POSITIONING_HOLD_CAMERA_ONLY',camera_requests=int(self.camera_begin_attempted))
        if 'arm_positioning' in value:value['arm_positioning']['camera']='OWNED_SINGLE_REQUEST'
        return plain(value)

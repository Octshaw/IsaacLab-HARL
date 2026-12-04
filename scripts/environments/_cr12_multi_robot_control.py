"""M2 slot-local clocks/reference phases over the original numerical controller.

No native writes, task authority, physics loop or dated repro dependencies.
The caller admits actual source/contact/common geometry and live write scopes.
"""
from __future__ import annotations
import copy
import numpy as np
from _cr12_arm_positioning_session import (ArmPositioningSession,require,controller_state,
    plain,digest,pc,FrozenPoseSegment,numpy_dls_actual,NATIVE_DT,check_arrived_hold,CaptureRequestError,
    MULTI_ROBOT_PROFILES)
from _cr12_acceleration_diagnostic_contract import MULTI_ROBOT_PROFILE
from _cr12_multi_robot_fixture import validate_request

from _cr12_demo_spec import positioning_limit,request_limit
from _cr12_demo_reference import feedback_reference, make_reference, make_monitor, observe_positioning
from _cr12_reselected_control import ActualStartReference,propose as controlled_propose
MAX_COMMANDS=4653


def make_prediction_guard(adapter,geometry_context,record):
    """Bind one adapter lexically; the already-created session owns the phase."""
    require(callable(record),'Prediction requires a durable record callback')
    def prediction(sample,q_command):
        from _cr12_mounted_transfer_scene import validate_positioning_prediction
        require(adapter.arm_session is not None,'Prediction requires this slot initialized session')
        phase=adapter.arm_session.phase
        checked=validate_positioning_prediction(geometry_context,sample,q_command,
            profile=adapter.arm_session.profile,execution_phase=phase)
        require(checked.get('status')=='PASS','M2 original two-point prediction failed: '+str(checked))
        value=dict(checked,execution_phase=phase,robot_id=adapter.arm_session.robot_id)
        record(dict(event='arm_positioning_prediction',evidence=plain(value),clock=list(sample['clock'])))
        return value
    return prediction


def validate_slot_source(sample,previous,*,robot_id,phase,plan=None,route_baseline=None,route_row=None,
        stop_baseline=None,session=None,drive_targets=None,joint_ids=None,acceleration_scope=None,scenario=None,
        mount_error=None):
    """Original consecutive-source mathematics, with explicit local route clocks.

    Native provenance, joint/J/FK checks and contact/geometry are checked by the
    adapter/writer and scene owner. This reducer does not assert they ran.
    mount_error is the runtime's raw pose error from this same sample and call;
    it is still compared with the original thresholds, not treated as a PASS.
    """
    import _cr12_identifiable_translation_contract as original
    import _cr12_task_station_planar_contract as planar
    import _cr12_acceleration_diagnostic_contract as acceleration
    require(robot_id in range(2 if scenario is None else scenario.robot_count) and phase in acceleration.MULTI_ROBOT_PHASES,'M2 source robot/phase invalid')
    pose=original.source_pose_metrics(sample,mount_error=mount_error)
    failures=copy.deepcopy(pose['failures'])
    pair=None
    if previous is not None:
        policy=acceleration.STOP_ON_MODEL_BUDGET if acceleration_scope is None else acceleration.RECORD_MODEL_BUDGET_EVENT
        from _cr12_demo_fd_diagnostic import for_scenario
        from _cr12_speed_integration import work_for
        pair=original.pair_metrics(previous,sample,acceleration_policy=policy,acceleration_scope=acceleration_scope,
            root_linear_fd_revision=for_scenario(scenario),work=work_for(scenario,robot_id))
        failures.extend(pair['failures'])
    route=None;station=None
    if route_row is not None:
        require(plan is not None and route_baseline is not None and previous is not None,'Route response needs frozen baseline/plan/adjacent source')
        route=planar._response_metrics(route_baseline,previous,sample,row=route_row,plan=plan,
            stop_baseline=stop_baseline,acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT if acceleration_scope else acceleration.STOP_ON_MODEL_BUDGET,
            acceleration_scope=acceleration_scope,source_pose=pose,source_pair=pair)
        failures.extend(route['failures'])
    elif plan is not None:
        station=planar.station_metrics(sample['body_poses']['agv'],plan['station'],
            profile=MULTI_ROBOT_PROFILE if scenario is None else scenario.profile,
            **({} if scenario is None else {'scenario':scenario,'robot_id':robot_id,'task_id':plan['task_id']}));failures.extend(station['failures'])
        for name,pose_value in (('carrier',sample['carrier']['pose']),('root',sample['root_pose'])):
            pe,ae=pc.pose_error(pose_value,plan['C'][-1])
            if pe>.0005 or ae>.001:failures.append(dict(gate=name+'_station_target_tracking',position_m=pe,rotation_rad=ae))
    targets=None
    if session is not None:
        require(session.robot_id==robot_id and controller_state(session.controller)==session.expected_controller,
            'M2 source controller ownership/state changed')
        session.controller.check_actual(sample['q'],sample['dq'])
        if getattr(session,'standard_servo',False) and session.last_committed is not None:
            last=session.last_committed
            if last.get('mode')=='native_position_velocity':
                calls=drive_targets['target_calls']
                require([item['suffix'] for item in calls]==['position_targets','velocity_targets']
                    and all(np.array_equal(item['getter'],last[key]) for item,key in zip(calls,('q_ref','dq_ref')))
                    and drive_targets['owner']==last['owner'] and drive_targets['command_id']==last['native_command_id'],
                    'Native target pair differs from the session commit')
            else:
                require(np.array_equal(drive_targets['getter'],last['getter']),'Effort getter differs from commit')
            require(drive_targets['step']==sample['clock'][0]-1 and last['clock'][0]==drive_targets['step']
                and session.commits==last['command_id'],'Effort source differs from the committed interval')
            targets=dict(command_id=session.commits,mode=last.get('mode','effort'),passed=True)
        elif session.last_committed is not None:
            require(isinstance(drive_targets,dict) and drive_targets.get('status')=='COMPLETE'
                and drive_targets.get('clock')==list(sample['clock']) and drive_targets.get('expected_command')==session.last_committed,
                'M2 source target evidence must bind current sample and last command')
            require(sorted(joint_ids)==list(range(6)),'M2 target columns must cover six local named joints')
            for kind,key in (('position','q_cmd'),('velocity','dq_cmd')):
                values=np.asarray(drive_targets[kind]['packet']['values'],dtype=np.float32)
                require(values.shape==(1,6) and drive_targets[kind].get('valid') is True
                    and np.array_equal(values[0,joint_ids],np.asarray(session.last_committed[key],dtype=np.float32)),
                    'M2 current native targets differ from exact committed command')
            require(session.controller.generation==session.commits==session.last_committed['command_id']
                and np.array_equal(session.controller.previous,np.asarray(session.last_committed['q_cmd'],dtype=np.float32)),
                'M2 generation/previous/last-target continuity differs')
            targets=dict(command_id=session.commits,generation=session.controller.generation,passed=True)
    return dict(passed=not failures,failures=failures,robot_id=robot_id,phase=phase,clock=list(sample['clock']),
        pose=pose,pair=pair,route=route,station=station,targets=targets,
        external_checks_required=['native_source_joint_J_FK','mount','contacts','current_geometry','cross_robot_geometry'])


class MultiRobotArmSession(ArmPositioningSession):
    standard_servo=False
    def __init__(self,*args,**kwargs):
        require(kwargs.get('profile') in MULTI_ROBOT_PROFILES,'M2 session profile required')
        super().__init__(*args,**kwargs)
        self.robot_id=self.request['robot_id'];self.task_id=self.request['task_id']
        self.request_limit=2 if self.scenario is None else self.scenario.request_limit(self.robot_id)
        self.command_limit=MAX_COMMANDS if self.scenario is None else self.scenario.execution_contract()['joint_limits'][self.robot_id]
        self.continuation_route_cap=903 if self.scenario is None else self.scenario.continuation_route_cap
        self.deadline_failure=None
        self.fixed_reference_feedbacks=0
        self.used_task_ids={self.task_id}
        self.request_index=0;self.request_arm_start_command_id=0
        self.transport_target_count=None;self.idle_q_reference=None;self.idle_reference_digest=None
        self.retraction_capture_id=None
        self.maintenance_commits=0;self.maintenance_feedback=0

    def phase_context(self):
        value=super().phase_context()
        value.update(robot_id=getattr(self,'robot_id',self.request['robot_id']),task_id=self.request['task_id'],
            request_index=getattr(self,'request_index',0),segment_kind=self.segment_kind,
            segment_start_command_id=self.segment_start_command_id,segment_start_clock=list(self.segment_start_clock),
            task_start_command_id=self.task_start_command_id,command_id=self.commits,
            request_arm_start_command_id=getattr(self,'request_arm_start_command_id',0),
            transport_target_count=getattr(self,'transport_target_count',None),
            completion_hold_started_at=self.completion_hold_started_at,
            completion_feedback_command_id=self.completion_feedback_command_id,
            scenario=None if getattr(self,'scenario',None) is None else self.scenario.identity(),
            idle_reference_sha256=getattr(self,'idle_reference_digest',None))
        return value

    def _current_boundary(self,sample,context,*,handoff=False):
        self._check_live(sample,context,completed_handoff=handoff)
        if self.last_feedback is not None:
            require(sample['clock'][0]>=self.last_feedback['clock'][0], 'M2 source cannot move backwards')
        if self.pending is not None:
            require(sample['clock'][0] in (self.pending['clock'][0],self.pending['clock'][0]+1),
                'M2 pending cannot skip its next actual boundary')

    def prepare(self,sample,*,context,source_ref):
        self._current_boundary(sample,context)
        require(self.pending is None,'Previous M2 command lacks its own next actual feedback')
        if self.retraction_capture_id is not None:
            self._check_retraction_scope(context,self.retraction_capture_id)
        n=self.commits+1;local_n=n-self.segment_start_command_id
        require(n<=self.command_limit,'M2 per-controller command budget exhausted')
        if self.last_committed is not None:
            require(sample['clock'][0]>self.last_committed['clock'][0], 'M2 cannot write twice at one global boundary')
        if self.phase=='ARM_POSITIONING':require(local_n<=positioning_limit(self.profile,segment=self.segment),'Positioning feedback budget exhausted')
        elif self.phase=='CANCEL_HOLD':
            require(self.deadline_failure is not None,'Cancel hold requires the consumed deadline')
        elif self.phase=='TRANSPORT_JOINT_HOLD':
            if self.segment_kind=='ADMISSION_WAIT':
                require(self.transport_target_count is None and local_n>=1,'Stationary admission wait has a route counter')
            else:
                require(1<=local_n<=self.transport_target_count,'Transport joint hold exceeds actual route')
        elif self.phase=='HOLD_CAPTURE':require(n<=self.positioned_at+601,'Capture endpoint exhausted')
        elif self.phase=='HOLD_OFF':require(n<=self.hold_off_started_at+241,'OFF endpoint exhausted')
        elif self.phase=='COMPLETION_BLOCK_HOLD':require(n<=self.completion_feedback_command_id,'D12 tail exhausted')
        elif self.phase=='IDLE_MAINTENANCE':
            scope=context.get('maintenance_scope')
            require(isinstance(scope,dict) and scope.get('robot_id')==self.robot_id
                and scope.get('reference_sha256')==self.idle_reference_digest
                and scope.get('view_identity')==context['view_identity']
                and isinstance(scope.get('Ak_identity'),dict) and bool(scope['Ak_identity']),
                'Current robot/reference/view/Ak maintenance scope required')
        else:require(False,'M2 phase cannot submit')
        if self.phase not in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
            limit=request_limit(self.profile,self.phase in ('COMPLETION_BLOCK_HOLD','CANCEL_HOLD'),segment=self.segment)
            require(n-self.request_arm_start_command_id<=limit,'Request ordinary/terminal-tail budget exhausted')
        if self.standard_servo:
            if self.phase=='CANCEL_HOLD':
                return self.cancel_reference,np.zeros(6)
            if self.phase=='TRANSPORT_JOINT_HOLD':
                return self.transport_q_hold,np.zeros(6)
            if self.phase=='IDLE_MAINTENANCE':
                return self.idle_q_reference,np.zeros(6)
            from _cr12_standard_joint_servo import reference as joint_reference
            reference=joint_reference(self.segment,local_n)
            if (self.phase=='ARM_POSITIONING' and self.segment_kind=='ARM'
                    and getattr(self.scenario,'fixed_entry_reference_pair',None)==(self.robot_id,self.task_id)):
                self.nominal_arm_reference=reference
                return self.segment.q0,np.zeros(6)
            return reference
        if self.command is not None:
            self.validate_command(self.command,sample,context);return self.command
        if self.phase in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
            q_ik=(self.transport_q_hold if self.phase=='TRANSPORT_JOINT_HOLD' else self.idle_q_reference).copy()
            reference=None;dls=dict(mode='FIXED_JOINT_REFERENCE',world_goal_tracking=False,q_hold=q_ik,
                reference_locked_at=self.segment_start_clock,kind=self.phase)
        else:
            reference=self.segment.reference(local_n*pc.DT)
            if isinstance(self.segment,ActualStartReference):
                proposal,q_ik,dls=controlled_propose(self.controller,sample,self.segment,local_n)
            else:q_ik,dls=numpy_dls_actual(sample,reference,self.model)
        if self.phase in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE') or not isinstance(self.segment,ActualStartReference):
            proposal=self.controller.propose(sample['q'],sample['dq'],q_ik)
        evidence=plain(dict(command_id=n,clock=sample['clock'],context=context,source_ref=source_ref,
            source_digest=digest(sample),controller_id=hex(id(self.controller)),generation=self.controller.generation,
            reference_time_s=local_n*pc.DT,reference=reference,q_ik=q_ik,dls=dls,q_cmd=proposal.q,
            dq_cmd=proposal.dq,raw_delta=proposal.raw_delta,phase_context=self.phase_context(),
            robot_id=self.robot_id,task_id=self.task_id,request_index=self.request_index,
            local_step=local_n,global_command_id=n))
        self.command=dict(proposal=proposal,evidence=evidence,used=False);self.proposals+=1
        self._emit('proposal',evidence=evidence);return self.command

    def committed(self,command,sample,context,q_readback,dq_readback):
        phase=self.phase
        result=super().committed(command,sample,context,q_readback,dq_readback)
        if phase=='IDLE_MAINTENANCE':self.maintenance_commits+=1
        return result

    def observe(self,sample,*,context,source_ref):
        self._current_boundary(sample,context)
        require(self.pending is not None,'M2 feedback requires this robot pending command')
        n=self.pending['command_id'];clock=self.pending['clock']
        require(n==self.feedback_count+1 and sample['clock'][0]==clock[0]+1
            and abs(sample['clock'][1]-clock[1]-NATIVE_DT)<=1e-12,'M2 feedback must be the next actual global interval')
        phase=self.phase;local_n=n-self.segment_start_command_id;context_before=self.phase_context()
        scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
        reference=(self.segment.fk(self.cancel_reference) if phase=='CANCEL_HOLD' else
                   feedback_reference(phase,self.segment,local_n,self.standard_servo))
        row=plain(dict(command_id=n,clock=sample['clock'],source_ref=source_ref,
            status='OBSERVED_AFTER_ONE_PHYSICS_INTERVAL',q=sample['q'],dq=sample['dq'],scanner=scanner,
            reference=reference,q_change=np.asarray(sample['q'])-self._last_actual['q'],
            dq_change=np.asarray(sample['dq'])-self._last_actual['dq'],last_committed=self.last_committed,
            monitor=None,phase_context=context_before,execution_phase=phase,local_step=local_n,
            robot_id=self.robot_id,task_id=self.task_id,request_index=self.request_index))
        self.feedback_count+=1;self.pending=None
        try:
            if phase in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
                reference_q=self.transport_q_hold if phase=='TRANSPORT_JOINT_HOLD' else self.idle_q_reference
                row['joint_reference_hold']=plain(dict(reference=reference_q,q_error=np.asarray(sample['q'])-reference_q,
                    world_goal_tracking=False))
                if phase=='IDLE_MAINTENANCE':self.maintenance_feedback+=1
            elif self.segment_kind=='DEPARTURE':
                row['departure_monitor']=observe_positioning(self.monitor,local_n,sample,self.segment_start_clock,
                    scanner,reference,self.segment.goal)
            elif phase=='CANCEL_HOLD':
                target=self.segment.fk(self.cancel_reference)
                p,a=pc.pose_error(scanner,target)
                passed=p<=pc.POSITION_TOLERANCE and a<=pc.ANGLE_TOLERANCE and np.max(np.abs(sample['dq']))<=.01
                previous=self._last_actual
                previous_p,previous_a=pc.pose_error(pc.scanner_from_ee(previous['body_poses']['link_6']),target)
                continuous=bool(passed and previous_p<=pc.POSITION_TOLERANCE and previous_a<=pc.ANGLE_TOLERANCE
                                and np.max(np.abs(previous['dq']))<=.01)
                self.last_hold=dict(passed=bool(passed),continuous=continuous,clock=list(sample['clock']),position_error_m=p,
                    orientation_error_rad=a,max_abs_dq=float(np.max(np.abs(sample['dq']))))
                row['cancel_hold']=dict(self.last_hold)
            elif not self.historical_positioned:
                if (getattr(self.scenario,'execution_recovery',None) and self.last_committed.get('mode')=='native_position_velocity'
                        and np.array_equal(self.last_committed['q_ref'],np.float32(self.segment.q0))
                        and np.all(np.asarray(self.last_committed['dq_ref'])==0)):
                    self.fixed_reference_feedbacks+=1
                row['monitor']=observe_positioning(self.monitor,local_n,sample,self.segment_start_clock,
                    scanner,reference,self.goal)
                self.positioned=self.monitor.reached
                if self.positioned:
                    self.historical_positioned=True;self.positioned_at=n;self.phase='HOLD_CAPTURE'
            if phase not in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE') and self.historical_positioned:
                position,angle=pc.pose_error(scanner,self.goal)
                hold=dict(passed=True,position_error_m=position,orientation_error_rad=angle,
                    max_abs_dq=float(np.max(np.abs(sample['dq']))),clock=list(sample['clock']))
                try:check_arrived_hold(position,angle,sample['dq'])
                except CaptureRequestError as exc:
                    hold.update(passed=False,category=exc.category,message=str(exc),details=plain(exc.details))
                    if self.hold_failure is None:self.hold_failure=copy.deepcopy(hold)
                self.last_hold=copy.deepcopy(hold);row.update(hold=hold,historical_positioned=True,positioned_at=self.positioned_at)
                if n==self.positioned_at:self.positioned_feedback=copy.deepcopy(row)
                if phase=='COMPLETION_BLOCK_HOLD' and n==self.completion_feedback_command_id:self.phase='STOPPED'
        except Exception as exc:
            if getattr(self.scenario,'departure_contract',None) and self.monitor.failure is exc:
                row['positioning_failure']=dict(self.monitor.last_sample)
            if (getattr(self.scenario,'execution_recovery',None)=='arm_deadline_v1'
                    and phase=='ARM_POSITIONING' and self.segment_kind=='ARM'
                    and isinstance(exc,pc.PoseCheckError) and exc is self.monitor.failure and exc.category=='TIMEOUT'
                    and exc.details.get('reason')=='arrival_window_exhausted'
                    and local_n==self.segment.total_steps and self.last_committed.get('mode')=='native_position_velocity'):
                self.cancel_reference=np.array(self.last_committed['q_ref'] if self.fixed_reference_feedbacks==local_n
                                               else sample['q'],dtype=float,copy=True)
                self.deadline_failure=dict(start_step=self.segment_start_clock[0],step=sample['clock'][0],
                    deadline=local_n,fixed_feedbacks=self.fixed_reference_feedbacks,
                    entry_q=self.segment.q0.tolist(),endpoint_q=self.segment.q1.tolist(),
                    target_error_ratio=self.monitor.last_sample['rho'],capture_id=self.last_committed['owner'][2])
                row['arm_deadline_failure']=dict(self.deadline_failure)
                self.phase='CANCEL_HOLD'
            else:
                self.last_feedback=copy.deepcopy(row);self.stop(exc);self._emit('feedback',evidence=row);raise
        self.last_feedback=copy.deepcopy(row)
        try:self._emit('feedback',evidence=row)
        except Exception as exc:self.stop(exc);raise
        return copy.deepcopy(row)

    def request_completion_block_hold(self,final_command_id):
        require(self.failure is None and self.phase=='HOLD_OFF' and self.historical_positioned and self.command is None
            and self.completion_feedback_command_id is None,'M2 completion requires live OFF and fixed endpoint')
        n=self.feedback_count
        require(type(final_command_id) is int and n+int(self.pending is not None)<=final_command_id<=min(n+12,self.command_limit,
            self.request_arm_start_command_id+request_limit(self.profile,True,segment=self.segment)),'M2 tail exceeds nearest D12 allocation')
        self.completion_hold_started_at=n;self.completion_feedback_command_id=final_command_id
        self.phase='COMPLETION_BLOCK_HOLD' if final_command_id>n else 'STOPPED'
        self._emit('completion_scope',clock=self.last_feedback['clock'],phase_context=self.phase_context())
        return self.phase_context()

    def request_hold_off(self):
        before=self.hold_off_started_at
        result=super().request_hold_off()
        if before is None:self._emit('hold_off_scope',clock=self.last_feedback['clock'],phase_context=result)
        return result

    def complete_request(self):
        require(self.phase=='STOPPED' and self.pending is None and self.command is None and self.failure is None
            and self.historical_positioned and self.hold_failure is None
            and self.completion_feedback_command_id==self.feedback_count,'M2 request requires its exact final feedback')
        self.phase='REQUEST_COMPLETE';self._emit('request_complete',clock=self.last_feedback['clock'],phase_context=self.phase_context())
        return self.phase_context()

    def enter_idle(self,sample,*,context,source_ref,retirement_record):
        self._current_boundary(sample,context,handoff=True)
        departed=(self.segment_kind=='DEPARTURE' and self.phase=='ARM_POSITIONING'
                  and self.monitor.reached and self.last_feedback.get('departure_monitor',{}).get('status')=='POSE_REACHED')
        require((departed or self.phase in ('REQUEST_COMPLETE','REQUEST_CANCELLED')) and self.pending is None and self.command is None
            and self.last_feedback['clock']==list(sample['clock']) and isinstance(retirement_record,dict)
            and retirement_record,'Idle needs current final feedback and actual receipt/retirement record')
        reference=sample['q'] if departed else self.last_committed['q_ref' if self.standard_servo else 'q_cmd']
        self.idle_q_reference=np.array(reference,dtype=np.float64,copy=True)
        self.idle_q_reference.setflags(write=False)
        self.idle_reference_digest=digest(dict(robot_id=self.robot_id,q_ref=self.idle_q_reference,
            last_committed=self.last_committed,last_feedback_clock=self.last_feedback['clock']))
        self.segment_kind='IDLE';self.segment_start_command_id=self.commits;self.segment_start_clock=list(sample['clock'])
        self.retraction_capture_id=None
        self.phase='IDLE_MAINTENANCE'
        self._emit('idle_reference',clock=sample['clock'],source_ref=source_ref,q_ref_idle=self.idle_q_reference,
            reference_sha256=self.idle_reference_digest,last_committed=self.last_committed,
            retirement_record=retirement_record,controller=controller_state(self.controller),context=context)
        return self.phase_context()

    def begin_transport_hold(self,sample,*,request,context,source_ref,completion_record,route_targets=903):
        self._current_boundary(sample,context,handoff=True)
        require(self.phase in ('REQUEST_COMPLETE','REQUEST_CANCELLED','IDLE_MAINTENANCE') and self.pending is None and self.command is None
            and self.request_index+1<self.request_limit and self.last_feedback['clock']==list(sample['clock']),
            'M2 new request requires current own feedback and completed prior request')
        require(((route_targets is None and getattr(self.scenario,"route_planner",None))
                 or (type(route_targets) is int and 1<=route_targets<=self.continuation_route_cap))
            and isinstance(completion_record,dict) and completion_record,'M2 continuation route/receipt required')
        goal=validate_request(request,self.model,scenario=self.scenario) if self.scenario is not None else validate_request(request,self.model)
        require(request['robot_id']==self.robot_id and request['task_id'] not in self.used_task_ids,'M2 request must belong to same robot and a new unconsumed task')
        self.completed_task_contexts.append(plain(dict(request=self.request,last_feedback=self.last_feedback,
            completion_record=completion_record,controller=controller_state(self.controller))))
        self.request=copy.deepcopy(request);self.request_digest=digest(request);self.goal=goal
        self.task_id=request['task_id'];self.request_index+=1;self.task_start_command_id=self.commits
        self.used_task_ids.add(self.task_id)
        self.deadline_failure=None
        self.fixed_reference_feedbacks=0
        self.segment_kind='TRANSPORT';self.segment_start_command_id=self.commits;self.segment_start_clock=list(sample['clock'])
        self.transport_target_count=route_targets
        self.transport_q_hold=np.array(sample['q'],dtype=float,copy=True);self.transport_q_hold.setflags(write=False)
        self.positioned=self.historical_positioned=False
        self.positioned_at=self.hold_off_started_at=self.final_feedback_command_id=None
        self.positioned_feedback=self.last_hold=self.hold_failure=None
        self.completion_hold_started_at=self.completion_feedback_command_id=None
        self.phase='TRANSPORT_JOINT_HOLD';self._emit('transport_handoff',clock=sample['clock'],source_ref=source_ref,
            q_hold=self.transport_q_hold,phase_context=self.phase_context(),completion_record=completion_record,
            request=self.request,context=context)
        return self.phase_context()

    def retarget_positioning(self,sample,*,context,source_ref):
        self._current_boundary(sample,context)
        require(self.phase=='TRANSPORT_JOINT_HOLD' and self.pending is None and self.command is None
            and self.feedback_count-self.segment_start_command_id==self.transport_target_count
            and self.last_feedback['clock']==list(sample['clock']),'Retarget requires all route targets and own last feedback')
        self.segment_kind='ARM';self.segment_start_command_id=self.commits;self.segment_start_clock=list(sample['clock'])
        self.request_arm_start_command_id=self.commits
        self.initial_scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
        self.segment=make_reference(self.profile,sample,self.goal,self.model,scenario=self.scenario,request=self.request,controller=self.controller)
        self.monitor=make_monitor(self.segment,self.controller,
            positioning_contract=getattr(self.scenario,'positioning_contract',None) if self.standard_servo else None)
        self.phase='ARM_POSITIONING'
        self._emit('task_retarget',clock=sample['clock'],source_ref=source_ref,initial_scanner=self.initial_scanner,
            fixed_world_goal=self.goal,controller=controller_state(self.controller),phase_context=self.phase_context())
        return self.phase_context()

    def start_departure(self,sample,waypoint):
        """The new request already owns this controller. Keep its task goal and camera pending."""
        require(self.phase=='TRANSPORT_JOINT_HOLD' and self.segment_start_command_id==self.commits
                and self.pending is None and self.command is None,'Departure must precede the first transport target')
        self._departure_reference(sample,waypoint)

    def start_delivered_departure(self,sample,waypoint,*,context,source_ref,receipt):
        """Use the delivered Pair's target without creating the succeeding request."""
        self._current_boundary(sample,context,handoff=True)
        require(self.phase=='REQUEST_COMPLETE' and self.pending is None and self.command is None
                and self.feedback_count==self.commits and self.last_feedback['clock']==list(sample['clock'])
                and self.task_id==receipt.binding.task_id and self.robot_id==receipt.binding.robot_id
                and receipt.pending.outcome=='completed','Departure must retain the delivered task and its exact feedback')
        self._check_retraction_scope(context,receipt.binding.capture_id)
        self._departure_reference(sample,waypoint)
        self.retraction_capture_id=receipt.binding.capture_id
        self._emit('delivered_departure',clock=sample['clock'],source_ref=source_ref,receipt=receipt.summary(),
            phase_context=self.phase_context(),waypoint=waypoint,segment=self.segment.record())

    def _check_retraction_scope(self,context,capture_id):
        scope=context.get('retraction_scope') or {}
        require(scope.get('robot_id')==self.robot_id and scope.get('task_id')==self.task_id
                and scope.get('capture_id')==capture_id and scope.get('Ak_identity'),
                'Unowned departure requires the current admitted execution scope for the delivered Pair')

    def _departure_reference(self,sample,waypoint):
        fk=self.model.forward(waypoint,sample['body_poses']['agv'])
        self.segment=ActualStartReference(sample,pc.scanner_from_ee(fk['link_6']),self.model,self.controller.limits,waypoint,scenario=self.scenario,robot=self.robot_id)
        self.monitor=make_monitor(self.segment,self.controller,
            positioning_contract=getattr(self.scenario,'departure_contract',None) if getattr(self,'standard_servo',False) else None)
        self.segment_kind='DEPARTURE'
        self.segment_start_command_id=self.commits
        self.segment_start_clock=list(sample['clock'])
        self.request_arm_start_command_id=self.commits
        self.positioned=self.historical_positioned=False
        self.last_hold=None
        self.phase='ARM_POSITIONING'

    def resume_transport(self,sample,count):
        require(self.segment_kind=='DEPARTURE' and self.monitor.reached and self.pending is None
                and self.command is None and self.last_feedback['clock']==list(sample['clock']),
                'Transport requires the measured departure endpoint at this boundary')
        self.segment_kind='TRANSPORT'
        self.segment_start_command_id=self.commits
        self.segment_start_clock=list(sample['clock'])
        self.transport_target_count=count
        self.transport_q_hold=np.array(sample['q'],dtype=float,copy=True)
        self.transport_q_hold.setflags(write=False)
        self.phase='TRANSPORT_JOINT_HOLD'

    def start_transport_wait(self):
        require(self.phase=='TRANSPORT_JOINT_HOLD' and self.segment_kind=='TRANSPORT'
                and self.transport_target_count is None and self.segment_start_command_id==self.commits
                and self.pending is None and self.command is None,
                'Stationary wait must start before the first transport command')
        self.segment_kind='ADMISSION_WAIT'

    def admit_waiting_transport(self,sample,count):
        require(self.phase=='TRANSPORT_JOINT_HOLD' and self.segment_kind=='ADMISSION_WAIT'
                and self.transport_target_count is None and type(count) is int and 1<=count<=self.continuation_route_cap
                and self.pending is None and self.command is None and self.feedback_count==self.commits
                and self.last_feedback['clock']==list(sample['clock']),
                'Waiting transport needs fresh confirmed feedback and the admitted actual route')
        self.segment_kind='TRANSPORT'
        self.segment_start_command_id=self.commits
        self.segment_start_clock=list(sample['clock'])
        self.transport_target_count=count

    def summary(self):
        result=super().summary();result.update(robot_id=self.robot_id,task_id=self.task_id,request_index=self.request_index,
            request_limit=self.request_limit,command_limit=self.command_limit,used_task_ids=sorted(self.used_task_ids),
            scenario=None if self.scenario is None else self.scenario.identity(),
            maintenance_commits=self.maintenance_commits,maintenance_feedback=self.maintenance_feedback,
            idle_q_reference=None if self.idle_q_reference is None else self.idle_q_reference.tolist(),
            completed_task_contexts=copy.deepcopy(self.completed_task_contexts))
        return result

"""Persistent pure NumPy arm session for one explicitly authorized fresh run.

No native object, simulator, submission port or physics loop is created here.
The runtime owns source/contact/geometry admission; this session owns the one
inherited integrator, immutable Scanner goal and original PoseMonitor.
"""
from __future__ import annotations

import copy
import numpy as np

import _cr12_pose_control as pc
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_task_station_planar_handoff import digest, plain, validate_request, numpy_dls_actual
from _cr12_identifiable_translation_contract import source_receipt_metrics
from _cr12_native_time import NATIVE_DT
from _cr12_root_body_twist_reread import validate_context
from _cr12_acceleration_diagnostic_contract import (HOLD_PROFILE, HOLD_PHASES, LIFECYCLE_PROFILE,
    LIFECYCLE_PHASES, TWO_TASK_PROFILE, TWO_TASK_PHASES)
from _cr12_acceleration_diagnostic_contract import MULTI_ROBOT_PROFILE,MULTI_ROBOT_PHASES,SHARED_PROFILES
from _cr12_single_view_capture import check_arrived_hold, CaptureRequestError
from _cr12_carrier_reference_runtime import copied_failure_details

PROFILE = 'cr12_task_station_arm_positioning_v1'
SCHEMA = 'cr12_arm_positioning_session_v1'
MAX_COMMANDS = 960
HOLD_MAX_COMMANDS = 1801
LIFECYCLE_MAX_COMMANDS = 1809
TWO_TASK_MAX_COMMANDS = 4521
SHARED_MULTI_ROBOT_PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_v1'
SHARED_MULTI_ROBOT_PROFILES = SHARED_PROFILES
MULTI_ROBOT_PROFILES = (MULTI_ROBOT_PROFILE, *SHARED_MULTI_ROBOT_PROFILES)
EVENT_PREFIX = 'arm_positioning_'


class ArmPositioningError(RuntimeError):
    category = 'ARM_POSITIONING_NOT_ESTABLISHED'


def require(condition, message):
    if not condition:
        raise ArmPositioningError(message)


def controller_state(controller):
    value=plain(dict(object_id=hex(id(controller)), initial_q=controller.initial_q,
        previous=controller.previous, trust_radians=controller.trust_radians,
        generation=controller.generation, limits=controller.limits, dt=controller.dt,
        profile=controller.profile.name))
    if controller.profile.trust_policy==pc.NO_INITIAL_ANCHOR_BOX:value['trust_policy']=controller.profile.trust_policy
    return value


def numeric_state(controller):
    return {k:v for k,v in controller_state(controller).items() if k != 'object_id'}


class ArmPositioningSession:
    def __init__(self, sample, *, profile, model, request, old_controller,
                 context, source_receipt, baseline_completed, source_ref, record, first_arm_boundary=None, scenario=None, standard_servo=False):
        require(profile in (PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES), 'Arm session requires an explicitly authorized profile')
        require((scenario is None and profile not in SHARED_MULTI_ROBOT_PROFILES)
            or (scenario is not None and profile in SHARED_MULTI_ROBOT_PROFILES and scenario.profile == profile),
            'Shared arm profile requires its explicit immutable scenario; old profiles retain their original inputs')
        self.standard_servo = standard_servo
        self.scenario = scenario
        self.profile = profile
        self.continue_after_positioned = profile in (HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES)
        require(type(baseline_completed) is int and 2 <= baseline_completed <= 4,
                'Arm session requires the fresh initialization baseline')
        require(callable(record), 'Durable arm record callback required')
        if profile in MULTI_ROBOT_PROFILES:
            require(type(first_arm_boundary) is int and first_arm_boundary==sample['clock'][0]
                and baseline_completed<first_arm_boundary<=(scenario.execution_contract()['source_limit'] if scenario is not None else 5680), 'M2 first arm requires its actual route/observation boundary')
        else:
            require(first_arm_boundary is None and sample['clock'][0] == baseline_completed+1023, 'Transfer must use c0=b+1023')
        require(source_receipt_metrics(sample, source_receipt)['passed'], 'Transfer source receipt incomplete')
        require(request.get('profile') == profile, 'Arm request profile differs')
        self.model, self.record = model, record
        self.request = copy.deepcopy(request)
        self.request_digest = digest(self.request)
        if profile in MULTI_ROBOT_PROFILES:
            from _cr12_multi_robot_fixture import validate_request as validate_m2_request
            self.goal=validate_m2_request(self.request,model,scenario=scenario) if scenario is not None else validate_m2_request(self.request,model)
        else:self.goal = validate_request(self.request, model)
        self.old_controller = old_controller
        self.old_state = controller_state(old_controller)
        require(type(old_controller).__name__ == 'ActualOnlyController', 'Transfer requires original ActualOnly instance')
        self.controller = copy.copy(old_controller) if standard_servo else pc.CommandIntegrator(old_controller.initial_q, limits=old_controller.limits,
            dt=old_controller.dt, profile=old_controller.profile)
        from _cr12_reselected_control import enabled, training_a2
        if not standard_servo and (enabled(scenario) or training_a2(scenario)):
            self.controller._previous=old_controller.previous.copy()
            self.controller.generation=old_controller.generation
        require(self.controller is not old_controller and numeric_state(self.controller) == numeric_state(old_controller),
                'Controller transfer must preserve initial/previous/trust/generation/limits/DT exactly')
        self.expected_controller = controller_state(self.controller)
        self.c0, self.t0 = int(sample['clock'][0]), float(sample['clock'][1])
        self.task_index = 0
        self.task_start_command_id = 0
        self.segment_kind = 'ARM'
        self.segment_start_command_id = 0
        self.segment_start_clock = list(sample['clock'])
        self.transport_q_hold = None
        self.completed_task_contexts = []
        self.identity = copy.deepcopy(sample['identity'])
        self.context_identity = copy.deepcopy(context['identity'])
        self.view_identity = copy.deepcopy(context['view_identity'])
        self.initial_scanner = pc.scanner_from_ee(sample['body_poses']['link_6'])
        from _cr12_demo_reference import make_reference,make_monitor
        self.segment = make_reference(self.profile,sample,self.goal,self.model,scenario=scenario,request=self.request,controller=self.controller)
        self.monitor = make_monitor(self.segment,self.controller,
            positioning_contract=getattr(scenario,'positioning_contract',None) if standard_servo else None)
        self.phase = 'ARM_POSITIONING'
        self.failure = None
        self.positioned = False
        self.historical_positioned = False
        self.positioned_at = self.hold_off_started_at = self.final_feedback_command_id = None
        self.positioned_feedback = self.hold_failure = self.last_hold = None
        self.completion_hold_started_at = self.completion_feedback_command_id = None
        self.command = None
        self.pending = None
        self.last_committed = None
        self.last_feedback = None
        self.commits = self.feedback_count = self.proposals = 0
        self._last_actual = copy.deepcopy(sample)
        self._source_ref = copy.deepcopy(source_ref)
        self._check_live(sample, context)
        self.transfer = plain(dict(schema=SCHEMA, profile=profile, clock=sample['clock'],
            context=context, source_ref=source_ref, source_receipt=source_receipt,
            request=self.request, old_controller=self.old_state, new_controller=self.expected_controller,
            initial_scanner=self.initial_scanner, fixed_world_goal=self.goal,
            baseline_completed=baseline_completed, c0=self.c0, t0=self.t0,
            one_way=True, old_use_closed=True, camera_requests=0, host_transactions=0))

    def _emit(self, suffix, **fields):
        self.record(plain(dict(event=EVENT_PREFIX+suffix, schema=SCHEMA, **fields)))

    def _check_live(self, sample, context, *, completed_handoff=False):
        allowed = MULTI_ROBOT_PHASES if self.profile in MULTI_ROBOT_PROFILES else TWO_TASK_PHASES if self.profile==TWO_TASK_PROFILE else LIFECYCLE_PHASES if self.profile == LIFECYCLE_PROFILE else HOLD_PHASES if self.continue_after_positioned else {'ARM_POSITIONING'}
        if completed_handoff and self.profile in (TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES):
            allowed=allowed|{'STOPPED','REQUEST_COMPLETE','REQUEST_CANCELLED'}
        require(self.failure is None and self.phase in allowed, 'Arm session is closed')
        validate_context(context, context)
        clock = context['clock']
        require(context['identity'] == self.context_identity and context['view_identity'] == self.view_identity,
                'Arm Stage/PLAY/view identity changed')
        require(sample['identity'] == self.identity and sample.get('source') == 'independent_native_getters',
                'Arm actual source identity changed')
        require(list(sample['clock']) == [clock['post_count'], clock['completed_time_s']],
                'Arm sample is not this current completed boundary')
        owner=context['owner']
        handoff=(self.profile in (TWO_TASK_PROFILE,*MULTI_ROBOT_PROFILES) and owner.get('scope_kind')=='SAME_BOUNDARY_HANDOFF'
            and owner.get('original_callback_exited') is True
            and type(owner.get('owner_token')) is int and owner['owner_token']>0
            and owner['owner_token']!=owner.get('accepted_sequence')
            and owner.get('accepted_sequence')==clock['post_count'])
        callback=((not owner.get('scope_kind') or self.profile in MULTI_ROBOT_PROFILES and owner.get('scope_kind')=='IDLE_MAINTENANCE')
            and owner['owner_token']==owner['accepted_sequence']==clock['post_count'])
        require(handoff or callback,
                'Arm serial owner does not own current completed boundary')
        require(digest(self.request) == self.request_digest, 'Arm immutable request/goal changed')
        require(controller_state(self.old_controller) == self.old_state, 'Retired controller state changed')
        require(controller_state(self.controller) == self.expected_controller, 'Active controller state changed outside commit')
        self.controller.check_actual(sample['q'], sample['dq'])

    def check_sample(self, sample, context):
        self._check_live(sample, context)
        return controller_state(self.controller)

    def complete_request(self):
        """Request-local completion intent, with no global stop or state reset."""
        require(self.profile==TWO_TASK_PROFILE and self.task_index==0 and self.failure is None
            and self.phase=='STOPPED' and self.pending is None and self.command is None
            and self.historical_positioned and self.hold_failure is None
            and self.completion_feedback_command_id==self.feedback_count,
            'Request completion requires its exact consumed final feedback')
        self.phase='REQUEST_COMPLETE'
        self._emit('request_complete',clock=self.last_feedback['clock'],
            phase_context=self.phase_context(),controller=controller_state(self.controller))
        return self.phase_context()

    def begin_transport_hold(self, sample, *, request, context, source_ref, completion_record):
        """One task0->task1 reference change; caller owns real claim/write admission."""
        require(self.profile==TWO_TASK_PROFILE and self.task_index==0 and self.phase=='REQUEST_COMPLETE',
            'Only completed task0 may enter the second transport')
        require(context.get('owner',{}).get('scope_kind')=='SAME_BOUNDARY_HANDOFF',
            'Second transport requires its new same-boundary owner')
        self._check_live(sample,context,completed_handoff=True)
        require(self.historical_positioned and self.hold_failure is None and self.pending is None
            and self.command is None and self.completion_feedback_command_id==self.feedback_count,
            'Completed request requires qualified last feedback and empty pending')
        require(sample['clock'][0]==self.c0+self.feedback_count
            and self.last_feedback is not None and self.last_feedback['clock']==list(sample['clock']),
            'Transport must use the exact completed request actual boundary')
        require(isinstance(completion_record,dict) and bool(completion_record), 'Actual completion handoff record required')
        require(request.get('profile')==self.profile and request.get('task_id')==1,
            'Second transport requires the second fixed request')
        goal=validate_request(request,self.model)
        record=plain(dict(task_index=0,request=self.request,positioned_at=self.positioned_at,
            last_feedback=self.last_feedback,completion_record=completion_record,
            controller=controller_state(self.controller),source_ref=source_ref))
        self.completed_task_contexts.append(copy.deepcopy(record))
        self.request=copy.deepcopy(request);self.request_digest=digest(self.request);self.goal=goal
        self.task_index=1;self.task_start_command_id=self.commits
        self.segment_kind='TRANSPORT';self.segment_start_command_id=self.commits
        self.segment_start_clock=list(sample['clock'])
        self.transport_q_hold=np.array(sample['q'],dtype=float,copy=True);self.transport_q_hold.setflags(write=False)
        self.positioned=self.historical_positioned=False
        self.positioned_at=self.hold_off_started_at=self.final_feedback_command_id=None
        self.positioned_feedback=self.last_hold=None
        self.completion_hold_started_at=self.completion_feedback_command_id=None
        self.phase='TRANSPORT_JOINT_HOLD'
        self._emit('transport_handoff',clock=sample['clock'],source_ref=source_ref,
            q_hold=self.transport_q_hold,controller=controller_state(self.controller),
            phase_context=self.phase_context(),completion_record=completion_record)
        return self.phase_context()

    def retarget_positioning(self, sample, *, context, source_ref):
        """After exactly903 transport feedbacks, retain global control and retarget."""
        self._check_live(sample,context)
        require(self.profile==TWO_TASK_PROFILE and self.task_index==1 and self.phase=='TRANSPORT_JOINT_HOLD'
            and self.pending is None and self.command is None and self.feedback_count-self.segment_start_command_id==903,
            'Retarget requires all903 transport feedbacks and empty pending')
        require(self.last_feedback['clock']==list(sample['clock']), 'Retarget requires the latest actual')
        self.segment_start_command_id=self.commits;self.segment_start_clock=list(sample['clock']);self.segment_kind='ARM'
        self.initial_scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
        self.segment=FrozenPoseSegment(self.initial_scanner,self.goal);self.monitor=pc.PoseMonitor()
        self.phase='ARM_POSITIONING'
        self._emit('task_retarget',clock=sample['clock'],source_ref=source_ref,
            initial_scanner=self.initial_scanner,fixed_world_goal=self.goal,
            controller=controller_state(self.controller),phase_context=self.phase_context())
        return self.phase_context()

    def prepare(self, sample, *, context, source_ref):
        self._check_live(sample, context)
        require(self.phase != 'FINAL_FEEDBACK', 'Final feedback cannot submit another command')
        require(self.pending is None, 'Previous command has no qualified next-boundary actual')
        n = self.commits+1
        limit = TWO_TASK_MAX_COMMANDS if self.profile==TWO_TASK_PROFILE else LIFECYCLE_MAX_COMMANDS if self.profile==LIFECYCLE_PROFILE else HOLD_MAX_COMMANDS if self.continue_after_positioned else MAX_COMMANDS
        local_n=n-self.segment_start_command_id if self.profile==TWO_TASK_PROFILE else n
        if self.profile==TWO_TASK_PROFILE:
            require(n-self.task_start_command_id <= (1809 if self.task_index==0 else 2712),
                'Task-local approved command allocation exhausted')
        require(n <= limit and sample['clock'][0] == self.c0+n-1,
                'Arm proposal must be the next bounded command at its exact boundary')
        if self.phase == 'ARM_POSITIONING':
            require(local_n <= MAX_COMMANDS, 'Positioning cannot issue command 961 before success')
        elif self.phase=='TRANSPORT_JOINT_HOLD':
            require(self.profile==TWO_TASK_PROFILE and 1<=local_n<=903, 'Second transport cannot issue command904')
        elif self.phase == 'HOLD_CAPTURE':
            require(n <= self.positioned_at+601, 'Capture hold cannot submit beyond its last endpoint')
        elif self.phase == 'HOLD_OFF':
            require(n <= self.hold_off_started_at+241, 'OFF hold cannot submit beyond its last endpoint')
        if self.phase == 'COMPLETION_BLOCK_HOLD':
            require(n <= self.completion_feedback_command_id, 'Completion block cannot issue beyond final feedback')
        require(abs(sample['clock'][1]-self.t0-(n-1)*NATIVE_DT) <= 1e-12,
                'Arm proposal native elapsed time differs')
        if self.command is not None:
            self.validate_command(self.command, sample, context)
            return self.command
        if self.phase=='TRANSPORT_JOINT_HOLD':
            reference=None;q_ik=self.transport_q_hold.copy()
            dls=dict(mode='FIXED_JOINT_REFERENCE',reference_locked_at=self.segment_start_clock,
                world_goal_tracking=False,q_hold=q_ik)
        else:
            reference = self.segment.reference(local_n*pc.DT)
            q_ik, dls = numpy_dls_actual(sample, reference, self.model)
        proposal = self.controller.propose(sample['q'], sample['dq'], q_ik)
        evidence = plain(dict(command_id=n, clock=sample['clock'], context=context,
            source_ref=source_ref, source_digest=digest(sample), controller_id=hex(id(self.controller)),
            generation=self.controller.generation, reference_time_s=local_n*pc.DT, reference=reference,
            q_ik=q_ik, dls=dls, q_cmd=proposal.q, dq_cmd=proposal.dq, raw_delta=proposal.raw_delta))
        if self.continue_after_positioned:
            evidence['phase_context'] = self.phase_context()
        if self.profile==TWO_TASK_PROFILE:
            evidence.update(task_index=self.task_index,local_step=local_n,global_command_id=n)
        self.command = dict(proposal=proposal, evidence=evidence, used=False)
        self.proposals += 1
        self._emit('proposal', evidence=evidence)
        return self.command

    def phase_context(self):
        """Copied boundary context; callers freeze it before current feedback."""
        result = dict(execution_phase=self.phase, positioned_at=self.positioned_at,
                    hold_off_started_at=self.hold_off_started_at,
                    final_feedback_command_id=self.final_feedback_command_id)
        if self.profile in (LIFECYCLE_PROFILE,TWO_TASK_PROFILE):
            result.update(completion_hold_started_at=self.completion_hold_started_at,
                completion_feedback_command_id=self.completion_feedback_command_id)
        if self.profile==TWO_TASK_PROFILE:
            result.update(task_index=self.task_index,segment_kind=self.segment_kind,
                task_start_command_id=self.task_start_command_id,
                segment_start_command_id=self.segment_start_command_id,
                segment_start_clock=list(self.segment_start_clock))
        return result

    def request_hold_off(self):
        """Main-thread intent between owners; no native write or controller reset."""
        require(self.continue_after_positioned and self.historical_positioned and self.failure is None,
                'OFF hold requires a live positioned continuation')
        require(self.phase in ('HOLD_CAPTURE', 'HOLD_OFF'), 'Cannot enter OFF from this phase')
        if self.hold_off_started_at is None:
            require(self.feedback_count <= self.positioned_at+600, 'Capture hold budget already exceeded')
            self.hold_off_started_at = self.feedback_count
            self.phase = 'HOLD_OFF'
        return self.phase_context()

    def request_completion_block_hold(self, final_command_id):
        """Fix the approved D12 endpoint once; the last feedback issues nothing."""
        require(self.profile in (LIFECYCLE_PROFILE,TWO_TASK_PROFILE) and self.historical_positioned
            and self.failure is None and self.phase == 'HOLD_OFF',
            'Completion hold requires the live lifecycle OFF phase')
        require(self.command is None and self.completion_feedback_command_id is None,
            'Completion endpoint cannot be replaced')
        n = self.feedback_count
        limit=4521 if self.profile==TWO_TASK_PROFILE else 1809
        if self.profile==TWO_TASK_PROFILE:
            limit=min(limit,self.task_start_command_id+(1809 if self.task_index==0 else 2712))
        require(type(final_command_id) is int and n <= final_command_id <= min(n+12,limit),
            'Completion tail exceeds its independent limit')
        require(final_command_id >= n + int(self.pending is not None),
            'An existing pending command needs final feedback')
        self.completion_hold_started_at = n
        self.completion_feedback_command_id = final_command_id
        self.phase = 'COMPLETION_BLOCK_HOLD' if final_command_id > n else 'STOPPED'
        return self.phase_context()

    def request_final_feedback(self):
        """Close command admission; consume only an existing pending interval."""
        require(self.continue_after_positioned and self.historical_positioned and self.failure is None,
                'Final feedback requires a live positioned continuation')
        require(self.phase in ('HOLD_OFF', 'FINAL_FEEDBACK'), 'Final feedback must follow bounded OFF hold')
        require(self.command is None, 'An unsubmitted proposal cannot become final feedback')
        if self.pending is None:
            self.phase = 'STOPPED'
        else:
            self.final_feedback_command_id = self.pending['command_id']
            self.phase = 'FINAL_FEEDBACK'
        return self.phase_context()

    def validate_command(self, command, sample, context):
        self._check_live(sample, context)
        require(command is self.command and not command['used'], 'Foreign, stale or already used command')
        p, e = command['proposal'], command['evidence']
        require(p._owner is self.controller and p.generation == self.controller.generation,
                'Proposal controller/generation changed')
        require(e['source_digest'] == digest(sample) and e['context'] == plain(context),
                'Proposal source or serial ownership changed')
        if self.continue_after_positioned:
            require(e.get('phase_context') == self.phase_context(), 'Proposal execution phase changed')
        require(np.array_equal(p.q,e['q_cmd']) and np.array_equal(p.dq,e['dq_cmd'])
                and np.array_equal(p.raw_delta,e['raw_delta']), 'Admitted proposal buffers changed')
        require(self.pending is None and e['command_id'] == self.commits+1, 'Command sequencing differs')

    def committed(self, command, sample, context, q_readback, dq_readback):
        """Called only after both native targets and mandatory evidence are durable."""
        self.validate_command(command, sample, context)
        p, e = command['proposal'], command['evidence']
        self.controller.commit(p, q_readback, dq_readback)
        # Truthful state is established before the fallible durable ack.
        command['used'] = True
        self.commits += 1
        self.expected_controller = controller_state(self.controller)
        self.last_committed = plain(dict(command_id=e['command_id'], clock=e['clock'],
            q_cmd=p.q, dq_cmd=p.dq, generation=self.controller.generation,
            controller_id=hex(id(self.controller))))
        self.pending = copy.deepcopy(self.last_committed)
        self._last_actual = copy.deepcopy(sample)
        self.command = None
        return copy.deepcopy(self.last_committed)

    def observe(self, sample, *, context, source_ref):
        self._check_live(sample, context)
        require(self.pending is not None, 'No pending arm command for feedback')
        n = self.pending['command_id']
        require(n == self.feedback_count+1 and sample['clock'][0] == self.c0+n,
                'Feedback must be the next physical interval of the pending command')
        require(abs(sample['clock'][1]-self.t0-n*NATIVE_DT) <= 1e-12, 'Feedback native elapsed time differs')
        phase_before = self.phase
        phase_context_before = self.phase_context()
        if self.continue_after_positioned:
            from _cr12_acceleration_diagnostic_contract import phase_for_row
            phase_for_row(1023+n, self.profile, phase_context=self.phase_context())
        scanner = pc.scanner_from_ee(sample['body_poses']['link_6'])
        local_n=n-self.segment_start_command_id if self.profile==TWO_TASK_PROFILE else n
        reference = None if phase_before=='TRANSPORT_JOINT_HOLD' else self.segment.reference(local_n*pc.DT)
        row = plain(dict(command_id=n, clock=sample['clock'], source_ref=source_ref,
            status='OBSERVED_AFTER_ONE_PHYSICS_INTERVAL', q=sample['q'], dq=sample['dq'],
            scanner=scanner, reference=reference, q_change=np.asarray(sample['q'])-self._last_actual['q'],
            dq_change=np.asarray(sample['dq'])-self._last_actual['dq'],
            last_committed=self.last_committed, monitor=None))
        if self.profile==TWO_TASK_PROFILE:
            row.update(task_index=self.task_index,local_step=local_n,global_command_id=n,
                phase_context=phase_context_before,execution_phase=phase_before)
        # Source was admitted by the runtime before this operation. A monitor
        # failure is still an observed feedback, never a fabricated source pass.
        self.feedback_count += 1
        self.pending = None
        try:
            if phase_before=='TRANSPORT_JOINT_HOLD':
                require(1<=local_n<=903,'Transport feedback outside903')
                row['transport_hold']=dict(q_hold=self.transport_q_hold.copy(),world_goal_tracking=False,
                    q_error=np.asarray(sample['q'])-self.transport_q_hold)
            elif not self.historical_positioned:
                row['monitor'] = self.monitor.observe(local_n, sample['clock'][1]-(self.segment_start_clock[1] if self.profile==TWO_TASK_PROFILE else self.t0),
                    scanner, reference, self.goal, sample['dq'], guards_passed=True)
                self.positioned = self.monitor.reached
                if self.positioned:
                    self.historical_positioned = True
                    self.positioned_at = n
                    self.positioned_feedback = copy.deepcopy(row)
                    self.phase = 'HOLD_CAPTURE' if self.continue_after_positioned else 'POSITIONED'
            if self.continue_after_positioned and self.historical_positioned:
                position, angle = pc.pose_error(scanner, self.goal)
                hold = dict(passed=True, position_error_m=position, orientation_error_rad=angle,
                    max_abs_dq=float(np.max(np.abs(sample['dq']))), clock=list(sample['clock']))
                try:
                    check_arrived_hold(position, angle, sample['dq'])
                except CaptureRequestError as exc:
                    hold.update(passed=False, category=exc.category, message=str(exc), details=plain(exc.details))
                    if self.hold_failure is None:
                        self.hold_failure = copy.deepcopy(hold)
                self.last_hold = copy.deepcopy(hold)
                row.update(hold=hold, execution_phase=phase_before, historical_positioned=True,
                    positioned_at=self.positioned_at, phase_context=phase_context_before)
                if n == self.positioned_at:
                    self.positioned_feedback = copy.deepcopy(row)
                if (phase_before == 'FINAL_FEEDBACK' or (phase_before == 'COMPLETION_BLOCK_HOLD'
                        and n == self.completion_feedback_command_id)):
                    self.phase = 'STOPPED'
        except Exception as exc:
            row['monitor'] = copy.deepcopy(self.monitor.last_sample)
            self.last_feedback = copy.deepcopy(row)
            self.stop(exc)
            self._emit('feedback', evidence=row)
            raise
        self.last_feedback = copy.deepcopy(row)
        try:
            self._emit('feedback', evidence=row)
        except Exception as exc:
            self.stop(exc)
            raise
        return copy.deepcopy(row)

    def stop(self, error=None):
        if error is not None and self.failure is None:
            self.failure = dict(type=type(error).__name__, category=getattr(error,'category','ARM_POSITIONING'),
                message=str(error))
            try:
                details,issues=copied_failure_details(getattr(error,'details',{}))
                self.failure.update(details=details,detail_recording_secondary=issues)
            except BaseException as secondary:
                self.failure.update(details=dict(status='UNAVAILABLE_COPY_FAILED'),
                    detail_recording_secondary=[dict(type=type(secondary).__name__,message=str(secondary))])
        if error is not None and not self.continue_after_positioned:
            self.positioned = False
        if not self.positioned or self.continue_after_positioned:
            self.phase = 'STOPPED'

    def summary(self):
        result = plain(dict(schema=SCHEMA, phase=self.phase, c0=self.c0, t0=self.t0,
            controller=controller_state(self.controller), old_controller=self.old_state,
            proposals=self.proposals, commits=self.commits, feedback_count=self.feedback_count,
            pending=self.pending, last_committed=self.last_committed, last_feedback=self.last_feedback,
            positioned=self.positioned, first_failure=self.failure,
            stopping_confirmation='STOP_UNCONFIRMED', camera_requests=0, host_transactions=0))
        if self.continue_after_positioned:
            result.update(profile=self.profile, historical_positioned=self.historical_positioned,
                positioned_at=self.positioned_at, positioned_feedback=copy.deepcopy(self.positioned_feedback),
                hold_failure=copy.deepcopy(self.hold_failure), last_hold=copy.deepcopy(self.last_hold),
                phase_context=self.phase_context())
        if self.profile==TWO_TASK_PROFILE:
            result.update(task_index=self.task_index,segment_kind=self.segment_kind,
                segment_start_command_id=self.segment_start_command_id,
                completed_task_contexts=copy.deepcopy(self.completed_task_contexts),
                transport_q_hold=None if self.transport_q_hold is None else self.transport_q_hold.tolist())
        return result

"""Explicit CPU-model feedback into the existing lifecycle authority.

Only execution feedback is modeled. Claim provenance, admission, authority
transaction, receipts and retirement use the production lifecycle machinery.
No Camera/native validity or image custody is manufactured by this adapter.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import math
from collections.abc import Mapping

import torch

from .assignment_cr12_execution_adapter import (
    Cr12ExecutionAdapter, ExecutionBinding, PendingExecutionResult,
    _StagedPreResetExecutionReport, _freeze, _require,
)
from .assignment_lifecycle_transition_contract import TaskLifecycleState

MODEL_EXECUTION_CONTRACT = 'lifecycle_h2_cpu_model_execution_v1'


@dataclass(frozen=True, slots=True)
class ModelFeedback:
    binding: ExecutionBinding | None
    step: int
    time_s: float
    phase: str
    remaining_work: float
    progress_expected: bool
    actuator_enabled: bool
    inflight_operations: int
    acquisition_off: bool
    stall_confirmed: bool = False

    def __post_init__(self):
        _require(type(self.step) is int and self.step >= 0 and math.isfinite(self.time_s)
            and self.time_s >= 0, 'model_clock', 'Finite nonnegative model clock required')
        _require(self.phase in ('IDLE','NAVIGATING','WORKING','STOPPING','READY'),
            'model_phase', 'Unknown model execution phase')
        _require(math.isfinite(self.remaining_work) and self.remaining_work >= 0,
            'model_work', 'Finite nonnegative model work required')
        for key in ('progress_expected','actuator_enabled','acquisition_off','stall_confirmed'):
            _require(type(getattr(self,key)) is bool, 'model_bool', key)
        _require(type(self.inflight_operations) is int and self.inflight_operations >= 0,
            'model_operations', 'Model operation count must be a nonnegative integer')
        _require(self.binding is None or type(self.binding) is ExecutionBinding,
            'model_binding', 'Use the exact formal execution binding')

    @property
    def handoff_ready(self):
        return (self.phase == 'READY' and not self.actuator_enabled
            and self.inflight_operations == 0 and self.acquisition_off)

    @property
    def physics_step(self):
        # Existing receipt sequencing calls this field physics_step. Here it
        # denotes only a model tick; no PhysX/source validity is asserted.
        return self.step

    def summary(self):
        return dict(evidence_level='EXPLICIT_CPU_EXECUTION_MODEL', step=self.step,
            time_s=self.time_s, phase=self.phase, remaining_work=self.remaining_work,
            progress_expected=self.progress_expected, actuator_enabled=self.actuator_enabled,
            inflight_operations=self.inflight_operations, acquisition_off=self.acquisition_off,
            stall_confirmed=self.stall_confirmed, handoff_ready=self.handoff_ready,
            attempt_id=None if self.binding is None else self.binding.attempt_id,
            claim_token=None if self.binding is None else self.binding.claim_token)


class _StagedPreResetModelExecutionReport(_StagedPreResetExecutionReport):
    """Opt-in model report; the CR12 report's exact-adapter check is unchanged."""
    def _validate_for_domain(self, domain_identity, publication, snapshot):
        _require(type(self._adapter) is ModelExecutionAdapter,
            'model_report_adapter', 'Exact model adapter required')
        return self._adapter._validate_report(self, domain_identity, publication, snapshot)


class ModelExecutionAdapter(Cr12ExecutionAdapter):
    """Reuse formal binding/admission/delivery; replace only execution facts."""
    def __init__(self, *, current_read_port, run_instance_id, model_dt_s):
        _require(math.isfinite(model_dt_s) and model_dt_s > 0,
            'model_dt', 'Positive finite model time step required')
        super().__init__(current_read_port=current_read_port,
            run_instance_id=run_instance_id, execution_profile='dual_m2n4')
        self.execution_profile=MODEL_EXECUTION_CONTRACT
        self.model_dt_s=float(model_dt_s)

    def bind_effective_assignments(self, assignment):
        choices=super().bind_effective_assignments(assignment)
        result=[]
        for robot,(binding,new) in enumerate(choices):
            if new:
                # This changes only the execution-attempt identifier after a
                # real Claim, retaining its exact authority birth artifact.
                binding=replace(binding,attempt_id=(f'{self.run_instance_id}:e'
                    f'{binding.episode_generation}:r{robot}:t{binding.task_id}:claim{binding.claim_token}'))
                self._bindings[robot]=binding
                self._active_matches(self._admitted,binding)
            result.append((binding,new))
        return tuple(result)

    def record_model_result(self, feedback, *, outcome):
        _require(type(feedback) is ModelFeedback and feedback.binding is not None,
            'model_result', 'A bound model feedback is required')
        binding=feedback.binding;robot=binding.robot_id
        self._require_admission(self._admitted)
        _require(binding is self._bindings[robot], 'model_attempt', 'Old or foreign attempt feedback')
        self._active_matches(self._admitted,binding)
        _require(outcome in ('completed','cancelled'), 'model_outcome', 'Unsupported model outcome')
        self._check_terminal_feedback(feedback,outcome)
        _require(self._pendings[robot] is None, 'model_pending', 'One terminal result per model attempt')
        self._pendings[robot]=PendingExecutionResult(binding,outcome,False,None,feedback.step,
            _freeze(dict(execution_contract=MODEL_EXECUTION_CONTRACT,feedback=feedback.summary())))
        return self._pendings[robot]

    @staticmethod
    def _check_terminal_feedback(feedback,outcome):
        _require(feedback.handoff_ready, 'model_teardown',
            'Model actuator stop, operation drain and OFF must precede terminal delivery')
        if outcome=='completed':
            _require(feedback.remaining_work == 0, 'model_completion', 'Model work is not complete')
        else:
            _require(feedback.stall_confirmed and feedback.remaining_work > 0,
                'model_release', 'Release requires confirmed unfinished model work')

    def build_model_report(self, *, feedbacks_by_robot, coverage_before_transition,
            pre_reset_critic_physical_snapshot):
        from .assignment_event_profile_runtime_domain import _StagedPreResetPhysicalReport
        _require(self._admitted is not None and self._report is None and not any(self._deliveries),
            'model_report_sequence', 'One model report per active admitted step')
        _require(isinstance(feedbacks_by_robot,Mapping) and set(feedbacks_by_robot)=={0,1}
            and all(type(v) is ModelFeedback for v in feedbacks_by_robot.values()),
            'model_feedbacks', 'Both typed current model feedbacks required')
        self._require_admission(self._admitted)
        device=self._admitted.env_id.device
        physical=_StagedPreResetPhysicalReport(device=device,
            coverage_before_transition=coverage_before_transition,
            raw_new_candidate=torch.zeros((1,2,4),dtype=torch.bool,device=device),
            physical_truncated=torch.zeros(1,dtype=torch.bool,device=device),
            time_limit_reached=torch.zeros(1,dtype=torch.bool,device=device),
            pre_reset_critic_physical_snapshot=pre_reset_critic_physical_snapshot)
        report=_StagedPreResetModelExecutionReport._create(self,physical,feedbacks_by_robot)
        self._report=report
        try:self._validate_report(report,self.domain_identity,self._admitted,self._admitted.lifecycle_state)
        except BaseException:
            self._report=None
            raise
        return report

    def _validate_report(self,report,domain_identity,publication,snapshot):
        # Runs again under the existing authority operation lock. Never emit,
        # advance the model or read a simulator/device in this critical path.
        _require(report is self._report and self._committed is None and not any(self._deliveries),
            'model_report_once', 'Stale or already committed model report')
        _require(domain_identity is self.domain_identity and publication is self._admitted
            and publication is report._publication and self._port.read_current() is publication,
            'model_publication', 'Model report must bind current admitted authority publication')
        _require(all(a is b for a,b in zip(report._bindings,self._bindings))
            and all(a is b for a,b in zip(report._pendings,self._pendings)),
            'model_report_identity', 'Model bindings or pending identities changed')
        _require(snapshot.store_version==publication.store_version
            and torch.equal(snapshot.ownership,publication.lifecycle_state.ownership)
            and torch.equal(snapshot.task_state,publication.lifecycle_state.task_state)
            and torch.equal(snapshot.robot_state,publication.lifecycle_state.robot_state),
            'model_prestate', 'Model report authority prestate differs')
        _require(torch.equal(report._physical_report._coverage_before_transition,
            publication.lifecycle_state.task_state==int(TaskLifecycleState.COMPLETED)),
            'model_coverage', 'Coverage must come from authoritative completed tasks')
        feedbacks=report.boundaries_by_robot
        steps={v.step for v in feedbacks.values()}
        _require(len(steps)==1 and next(iter(steps))>self._last_boundary_step,
            'model_current_step', 'Current common model boundary required')
        completion=torch.zeros_like(report._physical_report._raw_new_candidate)
        release=torch.zeros_like(completion)
        unavailable=torch.zeros((1,2),dtype=torch.bool,device=completion.device)
        for robot in self.robot_ids:
            f=feedbacks[robot];binding=self._bindings[robot];pending=self._pendings[robot]
            _require(abs(f.time_s-f.step*self.model_dt_s)<=1e-9,
                'model_time', 'Feedback must use the fixed model clock')
            _require(f.binding is binding,'model_attempt','Old or foreign attempt feedback')
            if binding is None:
                self._idle_matches(publication,robot)
                _require(f.phase=='IDLE' and not f.actuator_enabled and f.inflight_operations==0
                    and f.acquisition_off and pending is None,
                    'model_idle', 'Idle model slot cannot hide active operations or a result')
            else:
                self._active_matches(publication,binding)
                if pending is not None:
                    _require(pending.binding is binding and pending.physics_step==f.step,
                        'model_result_boundary','Terminal model result is not this current attempt/boundary')
                    self._check_terminal_feedback(f,pending.outcome)
                    target=completion if pending.outcome=='completed' else release
                    target[0,robot,binding.task_id]=True
        return completion,release,unavailable

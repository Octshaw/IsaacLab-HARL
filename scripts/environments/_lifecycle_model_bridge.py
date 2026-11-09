"""Fixed E1/M2/N4 model executor using the production lifecycle/nearest route.

This bridge does not simulate execution or decide stall. It consumes explicit
model feedback and sends qualified terminal facts to the existing authority.
"""
from __future__ import annotations

import copy
from collections.abc import Mapping

import numpy as np
import torch

from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_model_execution_adapter as A
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_profile_runtime_domain as D
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_profile_contract as P
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_profile_synchronous_runtime as S
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_runtime_facade as F
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_lifecycle_transition_contract as C
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_profile_schema_contract_v2 as SC
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_terminal_critic_sidecar as TS
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_policy_evidence as PE
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_policy_decision as PD
from _cr12_shared_evaluation_provider import ProposalProvider

ModelFeedback=A.ModelFeedback


def plain(value):
    if isinstance(value,torch.Tensor):return value.detach().cpu().tolist()
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,Mapping):return {str(k):plain(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [plain(v) for v in value]
    return value


def _i(value):return torch.tensor(value,dtype=torch.int64,device='cpu')


class ModelLifecycleBridge:
    def __init__(self,*,run_instance_id,model_dt_s,horizon_steps,
            problem_provider,on_new_binding,emit=None):
        if not callable(problem_provider) or not callable(on_new_binding):
            raise TypeError('Model problem and binding consumer must be callable')
        self.problem_provider=problem_provider;self.on_new_binding=on_new_binding;self.emit=emit
        self.model_dt_s=float(model_dt_s);self.horizon_steps=int(horizon_steps)
        self.profile=P.resolve_assignment_profile('event_gated_local_mrta',
            P.AssignmentProfileResolutionOrigin.FORMAL_ENTRYPOINT)
        self.domain=D._EventProfileLifecycleRuntimeDomain(D._EventProfileLifecycleDomainSpec(
            self.profile,device=torch.device('cpu'),env_ids=_i([0]),num_robots=2,num_tasks=4))
        self.adapter=A.ModelExecutionAdapter(current_read_port=self.domain.current_read_port,
            run_instance_id=run_instance_id,model_dt_s=self.model_dt_s)
        self.validation=self.domain.environment_admission_validation_port
        self.port=self.domain.environment_port
        self.runtime=S.EventProfileSynchronousRuntimeCoordinator(environment=self,
            current_read_port=self.domain.current_read_port,production_claim_port=self.domain.production_claim_port,
            physical_step_admission_port=self.domain.physical_step_admission_port,
            standalone_reset_admission_port=self.domain.standalone_reset_admission_port,
            terminal_consumer_port=self.domain.terminal_consumer_port,
            fence_read_port=self.domain.interstep_fence_read_port)
        self.facade=F._compose_event_assignment_runtime_facade(resolved_assignment_profile=self.profile,
            runtime_domain=self.domain,synchronous_runtime=self.runtime)
        self.scale=SC.build_event_policy_scale_contract_v2(M=2,N=4,
            ordered_agent_names=('cr12_0','cr12_1'),ordered_task_ids=(0,1,2,3),scene_env_spacing=4.,
            sim_dt_seconds=self.model_dt_s,control_decimation=1,
            episode_time_limit_seconds=self.horizon_steps*self.model_dt_s)
        self.solver=ProposalProvider('nearest')
        self.completed_steps=0;self.initialized=False;self.finished=False
        self._pending=None;self.last_outcome=None;self.last_result=None

    def _emit(self,event,**fields):
        if self.emit is not None:
            self.emit(event,execution_contract=A.MODEL_EXECUTION_CONTRACT,
                evidence_level='FORMAL_LIFECYCLE_WITH_EXPLICIT_CPU_EXECUTION_MODEL',**plain(fields))

    def assignment_problem(self):
        values=self.problem_provider();problem={}
        for key,value in values.items():
            if isinstance(value,torch.Tensor):problem[key]=value.detach().clone().to(device='cpu')
            elif isinstance(value,(np.ndarray,list,tuple)) and key not in ('agent_names','viewpoint_ids'):
                problem[key]=torch.tensor(value,dtype=torch.bool if key=='feasible_mask' else torch.float32)
            else:problem[key]=copy.deepcopy(value)
        problem.update(num_envs=1,num_agents=2,num_viewpoints=4,
            agent_names=('cr12_0','cr12_1'),viewpoint_ids=(0,1,2,3))
        return problem

    def observation(self):
        p=self.assignment_problem()
        return {f'cr12_{r}':torch.cat((p['scanner_pos'][:,r],p['scanner_quat'][:,r]),dim=-1) for r in (0,1)}

    def reset(self):
        self.validation.validate_reset_entry_for_active_call()
        if any(self.adapter.binding_for(r) is not None or self.adapter.pending_result(r) is not None for r in (0,1)):
            raise RuntimeError('A model episode cannot reset live attempts')
        with self.port.episode_rebuild(selected_env_ids=_i([0]),
                initial_task_state=_i([[int(C.TaskLifecycleState.AVAILABLE)]*4]),
                initial_robot_state=_i([[int(C.RobotLifecycleState.NEEDS_ASSIGNMENT)]*2]),
                initial_ownership=_i([[-1]*4])) as reset:
            reset.commit_physical_reset_complete()
        self.adapter.observe_episode_reset()
        return self.observation(),{'execution_model_only':True}

    def step(self,actions):
        raise RuntimeError('The driver advances its model between open_step and finish_step')

    def _builder(self,environment,assignment):
        if environment is not self:raise RuntimeError('Wrong model environment')
        choices=self.adapter.bind_effective_assignments(assignment)
        for binding,new in choices:
            if new:
                self._emit('model_claim',step=self.completed_steps,time_s=self.completed_steps*self.model_dt_s,
                    binding=binding.summary(),authority_ref=dict(claim_token=binding.claim_token,
                        source_store_version=binding.birth_artifact.source_store_version,
                        committed_store_version=binding.birth_artifact.committed_store_version,
                        episode_generation=binding.episode_generation))
                self.on_new_binding(binding)
        return tuple(binding for binding,_ in choices)

    def open_step(self,eligible_pairs):
        if self._pending is not None or self.finished:raise RuntimeError('No legal model OPEN')
        if not self.initialized:
            self.facade.reset();self.initialized=True
        problem=self.assignment_problem()
        physical=PE.capture_event_policy_physical_problem_evidence_v2(assignment_problem=problem,
            episode_progress_steps=_i([self.completed_steps]),scale_contract=self.scale,
            physical_problem_source='explicit CPU execution model; no native physical observation')
        publication=self.facade.read_current();fence=self.domain.interstep_fence_read_port.read()
        evidence=PE.capture_current_event_policy_evidence_snapshot_v2(current_publication=publication,
            current_open_window_view=fence,physical_evidence=physical,scale_contract=self.scale)
        bundle=PD.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=evidence)
        eligible=torch.as_tensor(eligible_pairs,dtype=torch.bool,device='cpu')
        if tuple(eligible.shape)==(2,4):eligible=eligible.unsqueeze(0)
        if tuple(eligible.shape)!=(1,2,4):raise ValueError('Expected E1/M2/N4 model retry eligibility')
        available=bundle.available_actions_bool[...,:4]&eligible
        rows=bundle.decision_valid_mask[...,0]&available.any(dim=-1)
        available=available&rows.unsqueeze(-1)
        proposal=self.solver.solve(dict(problem,available_mask=available)) if bool(rows.any()) else _i([[-1,-1]])
        forced=bundle.forced_action_id[...,0]
        # Retry eligibility may temporarily remove a nominal decision row.
        # Its bundle has no forced task (-1); use the original NOOP action N.
        raw=torch.where(rows,torch.where(proposal<0,4,proposal),torch.where(forced<0,4,forced))
        decoded=torch.where(raw==4,-1,raw)
        decision=self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
            cost_matrix=problem['cost_matrix'],available_mask=available)
        if (decision.proposal_source_publication_identity is not evidence.identity.p2_publication_identity
                or decision.proposal_source_window_identity is not evidence.identity.open_window_identity):
            raise RuntimeError('Model nearest and resolver no longer share one OPEN/publication')
        resolution=None
        if bool(rows.any()):
            resolution=self.facade.resolve_proposals(raw_action_ids=raw,decoded_proposal=decoded,decision=decision)
            self._pending=self.facade.begin_resolved_proposals(resolution=resolution,action_builder=self._builder)
        else:self._pending=self.facade.begin_without_new_claim(action_builder=self._builder)
        self.validation.validate_physical_step_entry_for_active_call()
        self._emit('model_decision',step=self.completed_steps,time_s=self.completed_steps*self.model_dt_s,
            nominal_feasible=problem['feasible_mask'],retry_eligible=eligible,available=available,
            cost_matrix=problem['cost_matrix'],decision_valid=rows,proposal=proposal,
            requested=None if resolution is None else resolution.requested_task_by_robot,
            winner_mask=None if resolution is None else resolution.conflict_winner_mask,
            effective=self._pending.runtime_pending.assignment)
        return tuple(self.adapter.binding_for(r) for r in (0,1))

    def finish_step(self,feedbacks_by_robot,outcomes_by_robot):
        if self._pending is None:raise RuntimeError('No admitted model step')
        try:return self._finish_step(feedbacks_by_robot,outcomes_by_robot)
        except BaseException as error:
            if self._pending is not None:
                self.facade.fail_pending_step(self._pending,error);self._pending=None
            raise

    def _finish_step(self,feedbacks,outcomes):
        step=self.completed_steps+1
        if set(feedbacks)!={0,1} or any(f.step!=step for f in feedbacks.values()):
            raise ValueError('Model feedback must advance both slots by exactly one declared tick')
        for robot,outcome in outcomes.items():
            if robot not in (0,1):raise ValueError('Unknown model outcome robot')
            if outcome is not None:self.adapter.record_model_result(feedbacks[robot],outcome=outcome)
        physical=TS.capture_pre_reset_critic_physical_snapshot_v2(assignment_problem=self.assignment_problem(),
            episode_progress_steps=_i([step]),scale_contract=self.scale,
            physical_problem_source='explicit current CPU model before authority mutation')
        publication=self._pending.runtime_pending.admission.admitted_publication
        report=self.adapter.build_model_report(feedbacks_by_robot=feedbacks,
            coverage_before_transition=publication.lifecycle_state.task_state==int(C.TaskLifecycleState.COMPLETED),
            pre_reset_critic_physical_snapshot=physical)
        self.validation.validate_physical_finalization_for_active_call()
        outcome=self.port.finalize_execution_transition(report);self.last_outcome=outcome
        self.completed_steps=step
        receipts=self.adapter.ack_authority_deliveries(outcome)
        result=outcome.result
        self._emit('model_authority_transition',step=step,time_s=step*self.model_dt_s,
            **{key:plain(getattr(result,key)) for key in ('episode_generation','transition_generation',
                'facts_consume_token','authority_receipt_id','completed_tasks','released_tasks',
                'updated_ownership','updated_task_state','updated_failed_pairs')},
            completion_count=outcome.published_view.lifecycle_state.completion_count)
        for receipt in receipts:
            self._emit('model_delivery',step=step,time_s=step*self.model_dt_s,receipt=receipt.summary())
            self.adapter.retire_request(receipt.binding,receipt)
            self._emit('model_request_retired',step=step,time_s=step*self.model_dt_s,receipt=receipt.summary())
        terminal=bool(outcome.terminated.any())
        if terminal:self.reset()
        returned=(self.observation(),None,{f'cr12_{r}':outcome.terminated for r in (0,1)},
            {f'cr12_{r}':outcome.truncated for r in (0,1)},{'model_only':True,'reward_semantics':'not_applicable'})
        self.last_result=self.facade.finish_pending_step(self._pending,environment_result=returned)
        self._pending=None;self.finished=terminal
        if terminal:self._emit('model_terminal_ack',step=step,time_s=step*self.model_dt_s,
            count=len(self.last_result.terminal_historical_payload))
        return dict(result=outcome.result,receipts=receipts,terminated=terminal)

    def current_state(self):
        state=(self.last_outcome.published_view.lifecycle_state if self.finished
            else self.facade.read_current().lifecycle_state)
        return dict(projection='terminal_pre_reset_authority' if self.finished else 'current_P2',
            step=self.completed_steps,time_s=self.completed_steps*self.model_dt_s,
            **{key:plain(getattr(state,key)) for key in
                ('ownership','task_state','robot_state','cumulative_failed_pairs','completion_count')})

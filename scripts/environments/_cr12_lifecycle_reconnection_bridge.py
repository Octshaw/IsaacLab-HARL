"""One or two fixed CR12 requests over one retained lifecycle domain.

The owner callback supplies copied actual samples and twelve real completed
intervals. All claim/admission/finalize/receipt operations stay in the caller's
main-thread ContextVar context. This bridge owns no task-state authority.
"""
from __future__ import annotations

from contextlib import nullcontext
from collections.abc import Mapping
import copy
from dataclasses import dataclass
import math
import threading

import numpy as np
import torch

import _cr12_pose_control as pc
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import (
    Cr12ExecutionAdapter, ExecutionBoundaryEvidence, RawCaptureCustody,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_runtime_domain import (
    _EventProfileLifecycleRuntimeDomain, _EventProfileLifecycleDomainSpec,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_synchronous_runtime import (
    EventProfileSynchronousRuntimeCoordinator,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_runtime_facade import (
    _compose_event_assignment_runtime_facade,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_profile_contract import (
    resolve_assignment_profile, AssignmentProfileResolutionOrigin,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_lifecycle_transition_contract import (
    TaskLifecycleState, RobotLifecycleState,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_schema_contract_v2 import (
    build_event_policy_scale_contract_v2,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_terminal_critic_sidecar import (
    capture_pre_reset_critic_physical_snapshot_v2,
)


def _i(value): return torch.tensor(value, dtype=torch.int64, device='cpu')
def _f(value): return torch.tensor(value, dtype=torch.float32, device='cpu')
def _b(value): return torch.tensor(value, dtype=torch.bool, device='cpu')
def _plain(value):
    if isinstance(value, torch.Tensor): return value.detach().cpu().tolist()
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, Mapping): return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)): return [_plain(v) for v in value]
    return value


class LifecycleReconnectionError(RuntimeError):
    pass


class RecordedRuntimeFailure(LifecycleReconnectionError):
    """Exception transport for a retained runtime record, not its original object."""
    def __init__(self, record):
        self.runtime_failure = copy.deepcopy(_plain(record))
        self.category = self.runtime_failure.get('category')
        super().__init__(str(self.runtime_failure.get('message', self.runtime_failure)))


@dataclass
class LifecycleRequestRecord:
    """Retained real objects; retirement never overwrites a previous request."""
    binding: object
    claim: object
    start_step: int
    preclaim_record: object = None
    custody: object = None
    outcome: object = None
    receipt: object = None
    camera_retired: bool = False
    adapter_retired: bool = False
    finish_delivered: bool = False
    end_step: int | None = None
    end_source_ref: object = None


class Cr12LifecycleReconnectionBridge:
    """Canonical E1/M1/N1 default, or the explicit fixed E1/M1/N2 route."""

    def __init__(self, *, run_instance_id, on_new_binding, emit=None,
                 camera_config, arm_reach_m, two_task=False, validate_preclaim=None):
        if not callable(on_new_binding): raise TypeError('on_new_binding must be callable')
        if not math.isfinite(float(arm_reach_m)) or arm_reach_m <= 0:
            raise ValueError('arm_reach_m requires the current URDF geometric bound')
        self.run_instance_id = run_instance_id
        if type(two_task) is not bool: raise TypeError('two_task must be explicit bool')
        self.two_task, self.num_tasks = two_task, 2 if two_task else 1
        self.validate_preclaim = validate_preclaim
        self._goals = None
        if two_task:
            from _cr12_two_task_fixture import world_goal
            self._goals = tuple(world_goal(k) for k in range(2))
        self.on_new_binding, self.emit = on_new_binding, emit
        self.config, self.arm_reach_m = camera_config, float(arm_reach_m)
        profile = resolve_assignment_profile('event_gated_local_mrta', AssignmentProfileResolutionOrigin.FORMAL_ENTRYPOINT)
        self.domain = _EventProfileLifecycleRuntimeDomain(_EventProfileLifecycleDomainSpec(
            profile, device=torch.device('cpu'), env_ids=_i([0]), num_robots=1, num_tasks=self.num_tasks))
        self.validation = self.domain.environment_admission_validation_port
        self.lifecycle = self.domain.environment_port
        self.adapter = Cr12ExecutionAdapter(current_read_port=self.domain.current_read_port,
            run_instance_id=run_instance_id, execution_profile='single_m1n2' if two_task else 'mobile_m1n1')
        self.runtime = EventProfileSynchronousRuntimeCoordinator(environment=self,
            current_read_port=self.domain.current_read_port, production_claim_port=self.domain.production_claim_port,
            physical_step_admission_port=self.domain.physical_step_admission_port,
            standalone_reset_admission_port=self.domain.standalone_reset_admission_port,
            terminal_consumer_port=self.domain.terminal_consumer_port,
            fence_read_port=self.domain.interstep_fence_read_port, stage_observer=self._observe_stage)
        self.facade = _compose_event_assignment_runtime_facade(resolved_assignment_profile=profile,
            runtime_domain=self.domain, synchronous_runtime=self.runtime)
        self.scale = build_event_policy_scale_contract_v2(M=1, N=self.num_tasks, ordered_agent_names=('cr12',),
            ordered_task_ids=tuple(range(self.num_tasks)), scene_env_spacing=1., sim_dt_seconds=1/120,
            control_decimation=12, episode_time_limit_seconds=(5544 if two_task else 2832)/120)
        self._lock = threading.RLock()
        self._pending = self.binding = self.receipt = self.custody = None
        self._sample = self._goal = None
        self._origin = self._block_start = self._last_step = self._last_time = None
        self._intervals, self.blocks, self.unadmitted_intervals = [], [], []
        self._admitted = None
        self.finished = self.writes_closed = False
        self.failure = self.last_outcome = self.last_result = None
        self._active_outcome = None
        self.submission = None
        self.last_claim = None
        self.request_records = []
        self._claim_preclaim_record = None
        self._claim_task = None
        self.counts = dict(claim_count=0, bind_count=0, continuation_count=0, blocks_completed=0,
            business_intervals=0, finalize_count=0, intermediate_ack_count=0, completion_count=0,
            receipt_count=0, camera_retire_count=0, adapter_retire_count=0,
            terminal_history_count=0, terminal_ack_count=0, logical_rebuild_count=0)

    def _emit(self, event, **payload):
        if self.emit is not None: self.emit(event, **_plain(payload))

    def _observe_stage(self, stage, detail):
        if stage == 'S5_PROPOSAL_M1_CLAIM_COMMITTED':
            self.last_claim = detail
            self.counts['claim_count'] += 1
            if self.two_task:
                self._emit('lifecycle_claim_committed', task_id=self._claim_task, claim_token=detail.token,
                    domain_identity=id(self.domain.current_read_port.domain_identity),
                    preclaim_record=self._preclaim_summary(self._claim_preclaim_record))

    def assignment_problem(self, sample=None):
        sample = self._sample if sample is None else sample
        base = np.asarray(sample['body_poses']['agv'], dtype=float)
        position, quaternion = pc.pose_to_wxyz(pc.scanner_from_ee(sample['body_poses']['link_6']))
        targets = [pc.pose_to_wxyz(goal) for goal in (self._goals if self.two_task else (self._goal,))]
        return dict(num_envs=1, num_agents=1, agent_names=('cr12',), num_viewpoints=self.num_tasks,
            viewpoint_ids=tuple(range(self.num_tasks)),
            base_pos=_f([[base[:3, 3].tolist()]]), base_yaw=_f([[math.atan2(base[1, 0], base[0, 0])]]),
            scanner_pos=_f([[position.tolist()]]), scanner_quat=_f([[quaternion.tolist()]]),
            viewpoint_pos=_f([[position.tolist() for position, _ in targets]]),
            viewpoint_quat=_f([[quaternion.tolist() for _, quaternion in targets]]),
            arm_reach=_f([self.arm_reach_m]), scanner_min_range=_f([self.config.near_m]),
            scanner_max_range=_f([self.config.far_m]), scanner_fov_deg=_f([self.config.horizontal_fov_deg]),
            feasible_mask=_b([[[True]*self.num_tasks]]),  # Explicit fixture inputs, not an IK/collision claim.
            cost_matrix=_f([[[float(np.linalg.norm(position-target)) for target, _ in targets]]]))

    def observation(self):
        problem = self.assignment_problem()
        return {'cr12': torch.cat((problem['scanner_pos'][:, 0], problem['scanner_quat'][:, 0]), dim=-1)}

    def reset(self):
        """Logical rebuild only; never reset a simulator or advance its clock."""
        self.validation.validate_reset_entry_for_active_call()
        if self.request_records and (self.last_outcome is None or not bool(
                (self.last_outcome.terminated | self.last_outcome.truncated).any())
                or self.counts['logical_rebuild_count']):
            raise LifecycleReconnectionError('logical rebuild belongs only to the one final terminal delivery')
        with self.lifecycle.episode_rebuild(selected_env_ids=_i([0]),
            initial_task_state=_i([[int(TaskLifecycleState.AVAILABLE)]*self.num_tasks]),
            initial_robot_state=_i([[int(RobotLifecycleState.NEEDS_ASSIGNMENT)]]),
            initial_ownership=_i([[-1]*self.num_tasks])) as reset:
            reset.commit_physical_reset_complete()
        self.adapter.observe_episode_reset()
        return self.observation(), {'logical_only': True}

    def step(self, actions):
        raise LifecycleReconnectionError('bridge cannot advance physics; use split completed intervals')

    def _publication(self, publication):
        return dict(episode_generation=_plain(publication.episode_generation),
            transition_generation=_plain(publication.transition_generation), store_version=publication.store_version)

    @staticmethod
    def _resolution_summary(resolution):
        if resolution is None: return None
        names = ('raw_action_ids', 'decoded_proposal', 'selected_env_ids', 'requested_task_by_robot',
            'structural_rejection_mask', 'feasibility_rejection_mask', 'conflict_winner_mask',
            'conflict_loser_mask', 'episode_generations', 'transition_generations')
        return {**{name: _plain(getattr(resolution, name)) for name in names},
            'interpretations': [[item.value for item in row] for row in resolution.interpretations],
            'source_window_identity': id(resolution.proposal_source_window_identity)}

    def _builder(self, environment, assignment):
        if environment is not self: raise LifecycleReconnectionError('wrong bridge environment')
        binding, new = self.adapter.bind_effective_assignment(assignment)
        if new:
            if self.binding is not None and (not self.two_task or len(self.request_records) != 1
                    or not self.request_records[-1].finish_delivered):
                raise LifecycleReconnectionError('new binding before previous request delivery')
            if binding.task_id != self._claim_task:
                raise LifecycleReconnectionError('binding differs from the admitted candidate task')
            self.binding = binding
            self.receipt = self.custody = None
            self.request_records.append(LifecycleRequestRecord(binding, self.last_claim,
                int(self._sample['clock'][0]), self._claim_preclaim_record))
            self.counts['bind_count'] += 1
            if self.two_task:
                self.on_new_binding(binding, self._claim_preclaim_record)
            else:
                self.on_new_binding(binding)
        else:
            if binding is not self.binding: raise LifecycleReconnectionError('continuation changed binding')
            self.counts['continuation_count'] += 1
        self._admitted = self.domain.current_read_port.read_current()
        self.validation.validate_physical_step_entry_for_active_call()
        if new: self.writes_closed = False  # Only the actual new binding/entry grants this permission.
        return binding

    @staticmethod
    def _preclaim_summary(record):
        if record is None: return None
        summary = getattr(record, 'summary', None)
        return dict(object_id=id(record), evidence=_plain(summary()) if callable(summary) else None)

    def _begin_claim(self, task_id, preclaim_evidence, preclaim_record):
        self._claim_task, self._claim_preclaim_record = task_id, preclaim_record
        physical = self.assignment_problem()
        try:
            if preclaim_record is not None:
                if self.two_task:
                    from _cr12_two_task_fixture import GOAL_SHA256
                    candidate, boundary = preclaim_record.candidate_task, preclaim_record.boundary
                    if (candidate.get('task_id') != task_id or candidate.get('goal_sha256') != GOAL_SHA256[task_id]
                            or boundary.get('physics_step') != int(self._sample['clock'][0])
                            or boundary.get('physics_time') != float(self._sample['clock'][1])
                            or boundary.get('source_ref') is None):
                        raise LifecycleReconnectionError('preclaim proof does not describe this task/source boundary')
                    old = self.request_records[-1] if self.request_records else None
                    if (preclaim_record.previous_receipt is not (None if old is None else old.receipt)
                            or preclaim_record.previous_custody is not (None if old is None else old.custody)):
                        raise LifecycleReconnectionError('preclaim proof changed the retained prior delivery objects')
                if not callable(self.validate_preclaim):
                    raise LifecycleReconnectionError('preclaim record requires its current source validator')
                if self.validate_preclaim(preclaim_record) is False:
                    raise LifecycleReconnectionError('preclaim source validator refused the exact record')
                self._emit('lifecycle_preclaim_validated', task_id=task_id,
                    source_clock=list(self._sample['clock']), preclaim_record=self._preclaim_summary(preclaim_record),
                    domain_identity=id(self.domain.current_read_port.domain_identity))
            decision = self.facade.capture_proposal_decision(feasible_mask=physical['feasible_mask'],
                cost_matrix=physical['cost_matrix'])
            resolution = self.facade.resolve_proposals(raw_action_ids=_i([[task_id]]),
                decoded_proposal=_i([[task_id]]), decision=decision)
            if resolution.selected_env_ids.numel() != 1 or resolution.requested_task_by_robot.tolist() != [[task_id]]:
                raise LifecycleReconnectionError('candidate task was not admitted by the original resolver')
            self._pending = self.facade.begin_resolved_proposals(resolution=resolution, action_builder=self._builder)
        except BaseException as exc:
            self.fail(exc)
            raise
        self._emit('lifecycle_claim_bound', source_step=int(self._sample['clock'][0]), binding=self.binding.summary(),
            admitted=self._publication(self._admitted), domain_identity=id(self.domain.current_read_port.domain_identity),
            window_identity=id(self._pending.runtime_pending.admission.source_window),
            admission_identity=id(self._pending.runtime_pending.admission),
            proposal=_plain(resolution.decoded_proposal), resolution=self._resolution_summary(resolution),
            effective_assignment=_plain(self._pending.runtime_pending.assignment),
            geometric_cost=_plain(physical['cost_matrix']), preclaim_evidence=preclaim_evidence,
            preclaim_record=self._preclaim_summary(preclaim_record))
        return self.binding

    def start(self, sample, goal, preclaim_evidence, *, preclaim_record=None):
        if self._sample is not None or self.finished: raise LifecycleReconnectionError('single start only')
        if int(sample['clock'][0]) != 1: raise LifecycleReconnectionError('claim requires original c1 service point')
        for name in ('camera_ready', 'initialize_off', 'resource_identity_valid', 'budget_ready'):
            if preclaim_evidence.get(name) is not True: raise LifecycleReconnectionError('preclaim '+name)
        if self.two_task and preclaim_record is None:
            raise LifecycleReconnectionError('two-task initial claim requires current Camera preclaim record')
        self._sample = sample
        self._goal = np.array(goal, dtype=float, copy=True)
        pc.pose_to_wxyz(self._goal)
        if self.two_task and not np.array_equal(self._goal, self._goals[0]):
            raise LifecycleReconnectionError('task0 differs from the approved fixed WORLD input')
        self.facade.reset()
        return self._begin_claim(0, preclaim_evidence, preclaim_record)

    @property
    def awaiting_next_task(self):
        return (self.two_task and not self.finished and not self.failure and self._pending is None
                and len(self.request_records) == 1 and self.request_records[0].finish_delivered
                and self.request_records[0].camera_retired and self.request_records[0].adapter_retired)

    @property
    def task_complete(self):
        return bool(self.request_records and self.request_records[-1].finish_delivered
                    and self.request_records[-1].receipt is not None)

    def begin_next_task(self, sample, preclaim_evidence, preclaim_record):
        """Same-boundary new claim; does not read native state or advance physics."""
        if not self.awaiting_next_task: raise LifecycleReconnectionError('next claim requires delivered nonterminal C0')
        old = self.request_records[0]; receipt = old.receipt
        if (receipt is None or old.outcome is None or receipt.binding is not old.binding
                or receipt.pending.custody is not old.custody or receipt.result is not old.outcome.result
                or not any(prior is receipt for prior in self.adapter.history)
                or self.adapter.binding is not None or self.adapter.pending_result() is not None):
            raise LifecycleReconnectionError('previous exact receipt/custody/adapter retirement was not retained')
        if preclaim_record is None: raise LifecycleReconnectionError('task1 requires the retained preclaim version record')
        if int(sample['clock'][0]) != self._last_step or float(sample['clock'][1]) != self._last_time:
            raise LifecycleReconnectionError('task switch cannot relabel an advanced or stale native boundary')
        for name in ('camera_ready', 'resource_identity_valid', 'budget_ready', 'source_valid', 'pending_clear', 'motion_ready'):
            if preclaim_evidence.get(name) is not True: raise LifecycleReconnectionError('preclaim '+name)
        self._sample = sample
        self._goal = self._goals[1].copy()
        binding = self._begin_claim(1, preclaim_evidence, preclaim_record)
        self._emit_begin()
        return binding

    def set_business_origin(self, step, time_s):
        with self._lock:
            if self._pending is None or self.binding is None or self._origin is not None:
                raise LifecycleReconnectionError('origin requires the first claimed admission')
            if type(step) is not int or not 2 <= step <= 4: raise LifecycleReconnectionError('fresh origin outside b2..4')
            self._origin = self._block_start = self._last_step = step
            self._last_time = float(time_s)
        self._emit('lifecycle_origin', step=step, time=float(time_s), binding=self.binding.summary())
        self._emit_begin()

    set_origin = set_business_origin

    def _emit_begin(self):
        admission = self._pending.runtime_pending.admission
        resolution = self._pending.resolution
        self._emit('lifecycle_block_begin', block_index=len(self.blocks)+1, start_step=self._block_start,
            end_step=self._block_start+12, binding=self.binding.summary(), admitted=self._publication(self._admitted),
            is_new=self._pending.claim_artifact is not None,
            route='RESOLVED_INITIAL_CLAIM' if resolution is not None else 'NO_NEW_CLAIM_CONTINUATION',
            proposal=None if resolution is None else _plain(resolution.decoded_proposal),
            resolution=self._resolution_summary(resolution),
            effective_assignment=_plain(self._pending.runtime_pending.assignment),
            window_identity=id(admission.source_window), window_serial=admission.source_window.serial,
            admission_identity=id(admission), admission_serial=admission.identity.serial)

    def require_completed_boundary(self, step):
        with self._lock:
            if self.failure or self.finished or self._pending is None or self.binding is None:
                raise LifecycleReconnectionError('completed source has no current claim admission')
            if self._origin is None: return  # initialization before fresh admission b is not business
            if step != self._last_step+1 or step > self._block_start+12:
                row = dict(step=step, block_start=self._block_start, last_step=self._last_step)
                self.unadmitted_intervals.append(row)
                self._emit('lifecycle_unadmitted_interval', **row)
                raise LifecycleReconnectionError('duplicate/gap/unadmitted completed interval')

    def require_task_write(self, step, binding=None):
        with self._lock:
            if self.failure or self.finished or self.writes_closed or self._pending is None or self.binding is None:
                raise LifecycleReconnectionError('task write has no live claim binding admission')
            if binding is not None and binding is not self.binding:
                raise LifecycleReconnectionError('retired or foreign binding has no task write permission')
            if self._origin is None or not self._block_start <= step <= self._block_start+12:
                raise LifecycleReconnectionError('task write outside current block')

    def observe_completed(self, step, time_s, source_ref, phase):
        with self._lock:
            if self._origin is None or step == self._origin: return
            self.require_completed_boundary(step)
            if not math.isfinite(float(time_s)) or float(time_s) <= self._last_time or source_ref is None:
                raise LifecycleReconnectionError('completed interval requires monotonic time and source reference')
            self._intervals.append(dict(step=step, time=float(time_s), source_ref=source_ref, phase=str(phase)))
            self._last_step, self._last_time = step, float(time_s)
            self.counts['business_intervals'] += 1

    @property
    def block_ready(self):
        return self._pending is not None and len(self._intervals) == 12 and not self.failure

    def prepare_completion(self, custody, physics_step, metadata):
        if self.custody is not None: raise LifecycleReconnectionError('completion custody already prepared')
        self.custody = RawCaptureCustody(rgba=custody['rgba'], metadata=custody['metadata'])
        self.request_records[-1].custody = self.custody
        return dict(custody=self.custody, physics_step=physics_step, metadata=metadata)

    def _outcome_summary(self, outcome):
        result = outcome.result
        names = ('episode_generation', 'transition_generation', 'facts_consume_token', 'authority_receipt_id',
            'completed_tasks', 'released_tasks', 'updated_ownership', 'updated_task_state')
        values = {name: _plain(getattr(result, name)) for name in names}
        values['completion_signals'] = _plain(outcome.completion_signals)
        values['updated_completion_count'] = _plain(outcome.published_view.lifecycle_state.completion_count)
        return values

    def finish_block(self, sample, boundary, completion=None, completion_guard=None, retire_camera=None):
        """Report exactly one D12 block, then continue or deliver terminal history."""
        self._active_outcome = None
        self.submission = dict(record_pending_attempted=False, report_built=False,
            finalize_attempted=False, finalize_returned=False)
        try:
            return self._finish_block(sample, boundary, completion, completion_guard, retire_camera)
        except BaseException as exc:
            if self._active_outcome is not None:
                try:
                    self.lifecycle.report_post_authority_bookkeeping_failure(self._active_outcome, exc)
                except BaseException as bookkeeping_error:
                    # Preserve the actual outcome even when the poison reporter
                    # itself rejects a later stage or propagates its failure.
                    self._post_authority_error = str(bookkeeping_error)
            self.fail(exc)
            raise

    def _finish_block(self, sample, boundary, completion, completion_guard, retire_camera):
        if not self.block_ready: raise LifecycleReconnectionError('partial block cannot finalize')
        if int(sample['clock'][0]) != self._last_step: raise LifecycleReconnectionError('block end actual is stale')
        self._sample = sample
        joint_pending = boundary.get('joint_pending') if isinstance(boundary, dict) else None
        if isinstance(boundary, dict):
            keys = ExecutionBoundaryEvidence.__dataclass_fields__
            values = {k: v for k, v in boundary.items() if k in keys}
            values.update(goal_id=self.binding.goal_id, capture_id=self.binding.capture_id)
            boundary = ExecutionBoundaryEvidence(**values)
        if boundary.physics_step != self._last_step: raise LifecycleReconnectionError('boundary is not this block end')
        if completion is not None:
            if joint_pending is not False:
                raise LifecycleReconnectionError('completion requires explicit final joint feedback with no pending command')
            if completion_guard is None or not callable(retire_camera):
                raise LifecycleReconnectionError('normal C requires live guard and receipt retirement callback')
            if isinstance(completion['custody'], dict):
                completion = self.prepare_completion(**completion)
            if completion['custody'] is not self.custody: raise LifecycleReconnectionError('completion custody changed')
            if isinstance(boundary, ExecutionBoundaryEvidence) and boundary.no_pending_data:
                raise LifecycleReconnectionError('acquired custody cannot mean no_pending_data')
            self.writes_closed = True
        physical = capture_pre_reset_critic_physical_snapshot_v2(assignment_problem=self.assignment_problem(),
            episode_progress_steps=_i([len(self.blocks)+1]), scale_contract=self.scale,
            physical_problem_source='CR12 copied actual at current native D12 boundary')
        coverage = self._admitted.lifecycle_state.task_state == int(TaskLifecycleState.COMPLETED)
        guard = nullcontext() if completion is None else (
            completion_guard if hasattr(completion_guard, '__enter__') else completion_guard())
        # No Camera/native API, physics, IO or diagnostic callbacks in this guard.
        with guard as evidence:
            if completion is not None:
                self.submission['record_pending_attempted'] = True
                self.adapter.record_pending(self.binding, outcome='completed', acquired=True, **completion)
            self.validation.validate_physical_finalization_for_active_call()
            report = self.adapter.build_report(boundary=boundary, coverage_before_transition=coverage,
                physical_truncated=_b([False]), time_limit_reached=_b([False]),
                pre_reset_critic_physical_snapshot=physical)
            self.submission['report_built'] = True
            self.submission['finalize_attempted'] = True
            outcome = self.lifecycle.finalize_execution_transition(report)
            self.last_outcome = outcome
            self._active_outcome = outcome
            if completion is not None:
                record = self.request_records[-1]
                record.outcome = outcome
                record.end_step = self._last_step
                record.end_source_ref = self._intervals[-1]['source_ref']
            self.submission['finalize_returned'] = True
            self.counts['finalize_count'] += 1
            self.counts['completion_count'] += int(outcome.completion_signals.sum().item())
        outcome_summary = self._outcome_summary(outcome)
        terminal = bool((outcome.terminated | outcome.truncated).any())
        block = dict(block_index=len(self.blocks)+1, start_step=self._block_start, end_step=self._last_step,
            intervals=list(self._intervals), binding=self.binding.summary(), admitted=self._publication(self._admitted),
            outcome=outcome_summary, terminal=terminal, completion=completion is not None,
            report_identity=id(report), submission=dict(self.submission))
        self.blocks.append(block)
        self.counts['blocks_completed'] += 1
        self._emit('lifecycle_block_complete', **block)
        if completion is not None:
            self._emit('lifecycle_completion_consumed', physics_step=self._last_step,
                custody_metadata=dict(self.custody.metadata), evidence=evidence, outcome=outcome_summary)
        try:
            receipt = self.adapter.ack_authority_delivery(outcome)
            if receipt is None:
                self.counts['intermediate_ack_count'] += 1
            else:
                self.receipt = receipt
                self.request_records[-1].receipt = receipt
                self.counts['receipt_count'] += 1
                self._emit('lifecycle_receipt', receipt=receipt.summary())
                retire_camera(receipt)
                self.request_records[-1].camera_retired = True
                self.counts['camera_retire_count'] += 1
                self._emit('lifecycle_camera_retired', receipt=receipt.summary())
                self.adapter.retire_request(self.binding, receipt)
                self.request_records[-1].adapter_retired = True
                self.counts['adapter_retire_count'] += 1
                self._emit('lifecycle_adapter_retired', receipt=receipt.summary())
            if terminal:
                if receipt is None: raise LifecycleReconnectionError('normal terminal lacks completion receipt')
                self.reset()
                self.counts['logical_rebuild_count'] += 1
                self._emit('lifecycle_rebuild', current=self._publication(self.facade.read_current()), physics_added=0)
        except BaseException:
            raise
        result = (self.observation(), {'cr12': _f([0.])}, {'cr12': outcome.terminated},
            {'cr12': outcome.truncated}, {'reward_semantics': 'unused interface placeholder; no learner'})
        pending = self._pending
        self.last_result = self.facade.finish_pending_step(pending, environment_result=result)
        self._pending = None
        if receipt is not None:
            self.request_records[-1].finish_delivered = True
        if terminal:
            history = self.last_result.terminal_historical_payload
            self.counts['terminal_history_count'] = len(history)
            self.counts['terminal_ack_count'] = len(history)
            self.finished = True
            self._emit('lifecycle_terminal_ack', history_count=len(history), pending_artifacts=len(
                self.runtime.capture_pending_terminal_artifacts()), current=self._publication(self.facade.read_current()),
                physics_added=0)
        else:
            self._block_start = self._last_step
            self._intervals = []
            if receipt is None:
                self._pending = self.facade.begin_without_new_claim(action_builder=self._builder)
                self._emit_begin()
            else:
                self._emit('lifecycle_nonterminal_task_delivered', binding=self.binding.summary(),
                    receipt=receipt.summary(), current=self._publication(self.facade.read_current()),
                    task_state=_plain(self.facade.read_current().lifecycle_state.task_state),
                    next_task_id=1, awaiting_next_task=self.awaiting_next_task,
                    completed_step=self._last_step, physics_added=0)
        return terminal

    def fail(self, error):
        if self.failure is not None: return
        # Callback failures are durably retained as structured records. The
        # original authority's abnormal-admission port requires an exception.
        # Preserve that record separately; never pass a dict as the cause.
        if isinstance(error, Mapping): error = RecordedRuntimeFailure(error)
        self.failure = dict(type=type(error).__name__, message=str(error),
            last_step=self._last_step, partial_intervals=list(self._intervals),
            submission=self.submission,
            last_outcome=None if self.last_outcome is None else self._outcome_summary(self.last_outcome))
        if isinstance(error, RecordedRuntimeFailure):
            self.failure['runtime_failure'] = copy.deepcopy(error.runtime_failure)
        self.writes_closed = True
        pending, self._pending = self._pending, None
        if pending is not None:
            try: self.facade.fail_pending_step(pending, error)
            except BaseException as poison_error:
                self.failure['abnormal_admission'] = dict(type=type(poison_error).__name__, message=str(poison_error))
        try: self._emit('lifecycle_failure', **self.failure)
        except BaseException as diagnostic_error:
            self.failure['diagnostic_error'] = str(diagnostic_error)

    abort = fail

    def request_summaries(self):
        return [dict(binding=record.binding.summary(), start_step=record.start_step,
            end_step=record.end_step, end_source_ref=record.end_source_ref,
            preclaim_record=self._preclaim_summary(record.preclaim_record),
            custody_held=record.custody is not None,
            custody_metadata=None if record.custody is None else _plain(record.custody.metadata),
            outcome=None if record.outcome is None else self._outcome_summary(record.outcome),
            receipt=None if record.receipt is None else record.receipt.summary(),
            camera_retired=record.camera_retired, adapter_retired=record.adapter_retired,
            finish_delivered=record.finish_delivered) for record in self.request_records]

    def summary(self):
        return dict(schema='cr12_two_task_lifecycle_reconnection_v1' if self.two_task else
            'cr12_single_request_lifecycle_reconnection_v1', run_instance_id=self.run_instance_id,
            **self.counts, finished=self.finished, writes_closed=self.writes_closed, failure=self.failure,
            num_tasks=self.num_tasks, task_complete=self.task_complete,
            awaiting_next_task=self.awaiting_next_task, requests=self.request_summaries(),
            domain_identity=id(self.domain.current_read_port.domain_identity),
            business_origin=self._origin, last_step=self._last_step, business_dt_seconds=12/120,
            binding=None if self.binding is None else self.binding.summary(),
            receipt=None if self.receipt is None else self.receipt.summary(),
            blocks=self.blocks, partial_intervals=[] if self.finished else list(self._intervals),
            unadmitted_intervals=self.unadmitted_intervals, custody_held=self.custody is not None,
            submission=self.submission,
            physics_calls=0, native_calls=0, camera_calls=0)

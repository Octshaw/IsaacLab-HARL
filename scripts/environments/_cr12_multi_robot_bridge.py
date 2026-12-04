"""One canonical E1/M2/N4 domain, nearest proposal and shared D12 delivery.

This bridge consumes copied native samples and completed intervals. It cannot
advance physics. Main-thread begin/finalize/finish preserve the formal ContextVar
admission; callback write checks use the same retained binding and Ak.
"""
from __future__ import annotations

from collections.abc import Mapping
import copy
import math
import threading
from time import perf_counter
import weakref

import numpy as np
import torch

from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_cr12_execution_adapter as A
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_profile_runtime_domain as D
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_profile_contract as P
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_profile_synchronous_runtime as S
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_runtime_facade as F
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_lifecycle_transition_contract as C
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_profile_schema_contract_v2 as SC
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_terminal_critic_sidecar as TS
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_policy_evidence as PE
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_policy_decision as PD
from isaaclab_tasks.direct.scan_mobile_manipulator.solvers.nearest_solver import NearestAssignmentSolver
from _cr12_shared_evaluation_provider import EXTERNAL_INITIAL, ProposalProvider


def _i(value): return torch.tensor(value, dtype=torch.int64, device='cpu')
def _b(value): return torch.tensor(value, dtype=torch.bool, device='cpu')
def _f(value): return torch.tensor(value, dtype=torch.float32, device='cpu')
def plain(value):
    if isinstance(value, torch.Tensor): return value.detach().cpu().tolist()
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, Mapping): return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [plain(v) for v in value]
    return value


class _OpenRouteCheck:
    """Evaluate sampled proposals before Claim, and retain only compact OPEN evidence."""

    def __init__(self, bridge, clock):
        self.bridge = weakref.ref(bridge)
        self.clock = tuple(clock)
        self.rejections = {}
        self.checked = 0
        self.elapsed_s = 0.

    def __call__(self, env_row, robot, task, accepted):
        bridge = self.bridge()
        if (env_row != 0 or bridge is None or bridge._route_open is not self
                or bridge._pending is not None
                or any(tuple(s['clock']) != self.clock for s in bridge._samples)):
            raise RuntimeError('Route arbitration requires the original common pre-Claim OPEN')
        started = perf_counter()
        reason = bridge.route_proposal_conflict(robot, task, accepted, source_clock=self.clock)
        self.checked += 1
        self.elapsed_s += perf_counter() - started
        if reason is None:
            return False
        self.rejections[robot] = dict(task=task, evidence=plain(reason))
        return True


class RecordedTeamFailure(RuntimeError):
    def __init__(self, record):
        self.record = copy.deepcopy(plain(record))
        super().__init__(str(self.record.get('message', self.record)))


class AdministrativeHorizonReached(RuntimeError):
    """A confirmed incomplete time limit; no completion/release is manufactured."""


class MultiRobotLifecycleBridge:
    def __init__(self, *, run_instance_id, problem_provider, camera_team,
                 on_new_binding, camera_config, arm_reach_m, emit=None, preclaim_validator=None,
                 scenario=None, proposal_method='nearest', solver_seed=None, business_interval_limit=None, learning=None,
                 frozen_policy=None, episode_horizon=None, nearest_reward_path=None, initial_task_ids=None, followup_task_ids=None,
                 spatial_allocation=None, route_proposal_conflict=None, execution_context=None):
        if not callable(problem_provider) or not callable(on_new_binding):
            raise TypeError('Actual problem provider and binding consumer are required')
        if not math.isfinite(float(arm_reach_m)) or arm_reach_m <= 0:
            raise ValueError('Current URDF geometric reach bound required')
        self.run_instance_id, self.learning = run_instance_id, learning
        self.frozen_policy = frozen_policy
        self.problem_provider, self.camera_team = problem_provider, camera_team
        self.on_new_binding, self.emit = on_new_binding, emit
        self.camera_config, self.arm_reach_m = camera_config, float(arm_reach_m)
        self.preclaim_validator = preclaim_validator
        self.route_proposal_conflict = route_proposal_conflict
        self._route_open = None
        self.spatial_allocation = spatial_allocation
        self.execution_context = execution_context
        self._retraction_receipts = {}
        self.vnext_open = None
        self._observation_geometry = None
        self._execution_features = None
        self._use_vnext_features = execution_context is not None and getattr(
            execution_context.profile, 'vnext_features', True)
        self._spatial_open = None
        self.scenario = scenario
        self.M,self.N=(2,4) if scenario is None else (scenario.robot_count,scenario.task_count)
        self.robot_ids=tuple(range(self.M))
        if scenario is None and (proposal_method != 'nearest' or solver_seed is not None or business_interval_limit not in (None,5676)):
            raise ValueError('Nondefault evaluation parameters require the explicit shared scenario')
        self.business_interval_limit = (5676 if scenario is None else scenario.business_interval_limit)
        if business_interval_limit is not None and business_interval_limit != self.business_interval_limit:
            raise ValueError('Business interval limit must match the immutable scenario')
        if episode_horizon is not None:
            if (scenario is None or type(episode_horizon) is not int or episode_horizon % 12
                    or not 0 < episode_horizon <= self.business_interval_limit):
                raise ValueError('Episode horizon must contain whole D12s within the scene budget')
            self.business_interval_limit = episode_horizon
        self.logical_business_dt = 1/120
        self.profile = P.resolve_assignment_profile('event_gated_local_mrta',
            P.AssignmentProfileResolutionOrigin.FORMAL_ENTRYPOINT)
        self.domain = D._EventProfileLifecycleRuntimeDomain(D._EventProfileLifecycleDomainSpec(
            self.profile, device=torch.device('cpu'), env_ids=_i([0]), num_robots=self.M, num_tasks=self.N))
        profiles={(2,4):'dual_m2n4',(3,4):'shared_m3n4',(3,50):'shared_m3n50'}
        prepared = getattr(scenario, '_document', {}).get('instance')
        if prepared is not None and proposal_method == 'bounded_happo':
            execution = dict(execution_profile='prepared_surface_team', prepared_team_shape=(self.M,self.N))
        else:
            execution = dict(execution_profile=profiles[self.M,self.N])
        self.adapter = A.Cr12ExecutionAdapter(current_read_port=self.domain.current_read_port,
            run_instance_id=run_instance_id, **execution)
        self.validation, self.port = self.domain.environment_admission_validation_port, self.domain.environment_port
        self.runtime = S.EventProfileSynchronousRuntimeCoordinator(environment=self,
            current_read_port=self.domain.current_read_port, production_claim_port=self.domain.production_claim_port,
            physical_step_admission_port=self.domain.physical_step_admission_port,
            standalone_reset_admission_port=self.domain.standalone_reset_admission_port,
            terminal_consumer_port=self.domain.terminal_consumer_port,
            fence_read_port=self.domain.interstep_fence_read_port, stage_observer=self._stage)
        self.facade = F._compose_event_assignment_runtime_facade(resolved_assignment_profile=self.profile,
            runtime_domain=self.domain, synchronous_runtime=self.runtime)
        self.scale = SC.build_event_policy_scale_contract_v2(M=self.M, N=self.N,
            ordered_agent_names=tuple(f'cr12_{r}' for r in self.robot_ids), ordered_task_ids=tuple(range(self.N)),
            scene_env_spacing=4., sim_dt_seconds=1/120, control_decimation=12,
            episode_time_limit_seconds=self.business_interval_limit*self.logical_business_dt)
        if (learning is not None) != (proposal_method == 'happo'):
            raise ValueError('Learned proposals require the explicit shared session')
        if (frozen_policy is not None) != (proposal_method == 'frozen_W1') or (learning is not None and frozen_policy is not None):
            raise ValueError('Frozen W1 evaluation and training/baseline modes are exclusive')
        self.probe_collection=None
        if getattr(scenario,'probe_only',False):
            from _cr12_layout_b_collection import LayoutBProbeCollection
            if learning is not None or frozen_policy is not None:raise ValueError('Probe is separate from formal learning/evaluation')
            self.probe_collection=LayoutBProbeCollection(self)
        self.initial_task_ids=None
        self.followup_task_ids=None
        if proposal_method==EXTERNAL_INITIAL:
            if (scenario is None or self.probe_collection is not None or learning is not None or frozen_policy is not None
                    or solver_seed is not None or not isinstance(initial_task_ids,(list,tuple))
                    or len(initial_task_ids)!=self.M or len(set(initial_task_ids))!=self.M
                    or any(type(t) is not int or not 0<=t<self.N for t in initial_task_ids)):
                raise ValueError('External initial assignments require distinct actual tasks for this integration run')
            self.initial_task_ids=tuple(initial_task_ids)
            if followup_task_ids is not None:
                if len(followup_task_ids)!=self.M or any(t is not None and (type(t) is not int or not 0<=t<self.N) for t in followup_task_ids):
                    raise ValueError('Invalid external follow-up task IDs')
                self.followup_task_ids=tuple(followup_task_ids)
        elif initial_task_ids is not None or followup_task_ids is not None:
            raise ValueError('Initial tasks supplied outside external integration mode')
        self.solver = self.probe_collection
        if self.solver is None and learning is None and frozen_policy is None and proposal_method != 'bounded_happo':
            self.solver = NearestAssignmentSolver() if scenario is None else ProposalProvider('nearest' if self.initial_task_ids is not None else proposal_method, solver_seed)
        self.collection = self.probe_collection
        self.nearest_reward = None
        if nearest_reward_path is not None:
            if proposal_method != 'nearest' or self.collection is not None or learning is not None or frozen_policy is not None:
                raise ValueError('Business reward observation belongs to external nearest only')
            from _cr12_nearest_reward import NearestRewardObservation
            self.nearest_reward = NearestRewardObservation(self, nearest_reward_path)
        self._lock = threading.RLock()
        self._samples = self._pending = self._admission = self._last_publication = None
        self._origin = self._last_step = self._last_time = self._block_start = None
        self._intervals, self.blocks, self.decisions, self.births = [], [], [], []
        self._proofs = {}
        self.receipts = ()
        self.last_outcome = self.last_result = self.failure = None
        self._active_outcome = None
        self.initialized = self.finished = self.writes_closed = False
        self.administrative_horizon = None
        self.probe_goal_completion = None
        self._probe_retired_receipts = []
        self._closed_robot_writes = set()
        self.counts = dict(blocks_completed=0, business_intervals=0, finalize_count=0,
            claim_batches=0, bind_count=0, baseline_calls=0, completion_count=0, receipt_count=0,
            camera_retire_count=0, adapter_retire_count=0, logical_rebuild_count=0, terminal_ack_count=0)
        if learning is not None: learning.attach(self)

    lightweight = False

    def _emit(self, event, **payload):
        if self.emit is not None:
            self.emit(event, **(payload if self.lightweight else plain(payload)))

    def _stage(self, stage, detail):
        if stage == 'S5_PROPOSAL_M1_CLAIM_COMMITTED':
            self.counts['claim_batches'] += 1
            self._emit('m2_claim_committed', token=detail.token,
                proofs={r: p.summary() for r, p in self._proofs.items()},
                domain_identity=id(self.domain.current_read_port.domain_identity))

    def _common_clock(self,samples):
        if isinstance(samples, Mapping):
            if set(samples) != set(self.robot_ids): raise ValueError('Both robot samples required')
            samples = tuple(samples[r] for r in self.robot_ids)
        if len(samples) != self.M: raise ValueError('Exactly two samples required')
        clocks = [sample['clock'] for sample in samples]
        steps, times = [int(c[0]) for c in clocks], [float(c[1]) for c in clocks]
        if any(s != steps[0] for s in steps) or not all(math.isfinite(t) for t in times) or any(abs(t-times[0]) > 1e-10 for t in times):
            raise ValueError('Two sources must have the same global boundary')
        return tuple(samples), steps[0], times[0]

    def assignment_problem(self, samples=None):
        source = self.problem_provider(self._samples if samples is None else samples)
        problem = {}
        for key, value in source.items():
            if isinstance(value, torch.Tensor): problem[key] = value.detach().clone().to(device='cpu')
            elif isinstance(value, np.ndarray): problem[key] = _b(value) if key == 'feasible_mask' else _f(value)
            else: problem[key] = copy.deepcopy(value)
        config = self.camera_config
        problem.update(num_envs=1, num_agents=self.M, num_viewpoints=self.N,
            agent_names=tuple(f'cr12_{r}' for r in self.robot_ids), viewpoint_ids=tuple(range(self.N)),
            arm_reach=_f([self.arm_reach_m]*self.M), scanner_min_range=_f([config.near_m]*self.M),
            scanner_max_range=_f([config.far_m]*self.M), scanner_fov_deg=_f([config.horizontal_fov_deg]*self.M))
        return problem

    def observation(self):
        problem = self.assignment_problem()
        return {f'cr12_{r}': torch.cat((problem['scanner_pos'][:, r], problem['scanner_quat'][:, r]), dim=-1)
            for r in self.robot_ids}

    def reset(self):
        """Formal logical rebuild; no physics reset or next physical episode."""
        self.validation.validate_reset_entry_for_active_call()
        if any(self.adapter.binding_for(r) is not None or self.adapter.pending_result(r) is not None for r in self.robot_ids):
            raise RuntimeError('Logical rebuild refuses live binding or pending result')
        if self.initialized and (self.last_outcome is None or not bool(self.last_outcome.terminated.any())
                or self.counts['logical_rebuild_count']):
            raise RuntimeError('Only the final team terminal may rebuild')
        initial = {}
        if self.execution_context is not None:
            ready = [False] * self.M if self.initialized else self.execution_context.initial_robot_ready()
            initial['initial_robot_ready'] = _b([ready])
        with self.port.episode_rebuild(selected_env_ids=_i([0]), **initial,
                initial_task_state=_i([[int(C.TaskLifecycleState.AVAILABLE)]*self.N]),
                initial_robot_state=_i([[int(C.RobotLifecycleState.NEEDS_ASSIGNMENT)]*self.M]),
                initial_ownership=_i([[-1]*self.N])) as reset:
            reset.commit_physical_reset_complete()
        self.adapter.observe_episode_reset()
        return self.observation(), {'logical_only': True}

    def step(self, actions):
        raise RuntimeError('Bridge observes completed D12; it cannot advance physics')

    def current(self):
        self._last_publication = self.facade.read_current()
        return self._last_publication

    def _builder(self, environment, assignment):
        if environment is not self: raise RuntimeError('Wrong bridge environment')
        choices = self.adapter.bind_effective_assignments(assignment)
        for robot, (binding, new) in enumerate(choices):
            if new:
                # The Store claim/binding already exists. Any failure is retained;
                # no rollback or control before the subsequent real Ak admission.
                self.births.append(binding)
                self.counts['bind_count'] += 1
                proof = self._proofs[robot]
                self.camera_team.bind(robot, binding, proof)
                self.on_new_binding(robot, binding, proof)
                self._emit('m2_binding', robot_id=robot, binding=binding.summary(), proof=proof.summary())
        return tuple(binding for binding, _ in choices)

    def _feature_geometry(self, owned):
        key = (tuple(self._samples[0]['clock']), tuple(owned))
        if self._observation_geometry is None or self._observation_geometry[0] != key:
            spatial = self.spatial_allocation.snapshot(self._samples, owned, observation=True)
            self._observation_geometry = key, spatial
        return self._observation_geometry[1]

    def _vnext_features(self, spatial, owned, ready, pending, legal=None):
        from _cr12_observation_features import ExecutionFeatures
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_observation_vnext import capture_features
        ctx = self.execution_context
        if self._execution_features is None:
            self._execution_features = ExecutionFeatures(self.scenario, ctx.profile.departure_waypoints)
        values = self._execution_features.capture(ctx.slots, owned_tasks=owned, robot_ready=ready,
            retraction_pending=pending, remaining_block_intervals=0)
        bounds = self.scenario._document['workpiece']['expected_world_bounds']
        values.update(center=np.asarray(bounds, dtype=np.float64).mean(axis=0),
                      spatial_blocked=spatial.blocked, station_xy=spatial.station_xy,
                      reserved_station=spatial.reserved_station, start_disk=spatial.start_disk)
        if legal is not None:
            values['nominal'], values['nominal_valid'] = self._execution_features.candidates(ctx.slots, legal)
            values['target_gaps'] = spatial.target_gaps(legal)
        return capture_features({k: np.asarray(v)[None] for k, v in values.items()}, device='cpu')

    def capture_learning_bundle(self):
        problem = self.assignment_problem()
        publication = self.current()
        if self.spatial_allocation is not None:
            tasks = [self.adapter.binding_for(r) for r in self.robot_ids]
            owned = [None if b is None else b.task_id for b in tasks]
            spatial = (self._feature_geometry(owned) if self._use_vnext_features else
                       self.spatial_allocation.snapshot(self._samples, owned))
            problem.update(spatial_blocked=_b(spatial.blocked).unsqueeze(0),
                           spatial_conflicts=self.spatial_allocation.conflicts)
            if self.route_proposal_conflict is not None:
                self._route_open = _OpenRouteCheck(self, self._samples[0]['clock'])
                problem['route_conflicts'] = self._route_open
        physical = PE.capture_event_policy_physical_problem_evidence_v2(assignment_problem=problem,
            episode_progress_steps=_i([0 if self.counts['logical_rebuild_count'] else len(self.blocks)]),
            scale_contract=self.scale, physical_problem_source='copied current two-robot native boundary')
        evidence = PE.capture_current_event_policy_evidence_snapshot_v2(current_publication=publication,
            current_open_window_view=self.domain.interstep_fence_read_port.read(), physical_evidence=physical,
            scale_contract=self.scale)
        bundle = PD.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=evidence)
        if self._use_vnext_features:
            legal = (bundle.available_actions_bool[..., :self.N] & bundle.decision_valid_mask)[0].numpy()
            state = publication.lifecycle_state
            self.vnext_open = bundle, self._vnext_features(spatial, owned, state.robot_ready[0].tolist(),
                state.retraction_pending[0].tolist(), legal)
        if self.spatial_allocation is not None:
            self._spatial_open = (bundle, self._samples[0]['clock'][0], spatial.reasons, owned)
        return bundle

    def _spatial_record(self, bundle, available, raw):
        _, step, reasons, owned = self._spatial_open
        base = bundle.base_eligibility[0]
        legal = available[0]
        rows = []
        for r, task in enumerate(owned):
            blocked = (base[r] & ~legal[r]).nonzero().flatten().tolist()
            losses = {str(t): list(reasons[r,t]) for t in blocked}
            if task is not None:
                kind = 'FORCED_CONTINUE'
            elif not base[r].any():
                kind = 'NO_BASE_TASK'
            elif not legal[r].any():
                kind = 'SPATIALLY_BLOCKED'
            elif int(raw[0,r]) == self.N:
                kind = 'ACTIVE_NO_CLAIM'
            else:
                kind = 'PROPOSED'
            rows.append(dict(robot=r, kind=kind, current_task=task, base_count=int(base[r].sum()),
                             selectable_count=int(legal[r].sum()), blocked=losses))
        # All movers idle and no robot can choose any base task. This is an unmet
        # execution demand, including when there is no waiting task binding.
        needs_clearance = not any(t is not None for t in owned) and bool(base.any()) and not bool(legal.any())
        return dict(source_step=step, rows=rows, needs_clearance=needs_clearance)

    def _prepare_open(self, samples, step, time_s):
        self._samples = samples
        if not self.initialized:
            if self.learning is None: self.facade.reset()
            else: self.learning.initialize()
            self.initialized = True
            self._last_step, self._last_time = step, time_s

    def initial_learning_bundle(self, samples_by_robot):
        """Initialize one fresh episode before its first bounded policy decision."""
        if self.nearest_reward is not None:
            raise ValueError('Bounded training cannot attach to an external nearest reward owner')
        if self.initialized:
            raise RuntimeError("Expected a fresh execution episode")
        self._prepare_open(*self._common_clock(samples_by_robot))
        return self.capture_learning_bundle()

    def begin_block(self, samples_by_robot, preclaim_facts_by_robot=None):
        if self._pending is not None or self.finished or self.failure:
            raise RuntimeError('No legal new OPEN block')
        if self.scenario is not None and self.counts['business_intervals'] >= self.business_interval_limit:
            raise AdministrativeHorizonReached('No OPEN beyond the fixed shared evaluation horizon')
        samples, step, time_s = self._common_clock(samples_by_robot)
        if self._last_step is not None and step != self._last_step:
            raise RuntimeError('OPEN must reuse the current completed boundary')
        self._prepare_open(samples, step, time_s)
        try:
            problem = self.assignment_problem()
            if self.collection is not None and self.collection.current is not None:
                bundle = self.collection.current.actual_decision
            else:
                bundle = self.capture_learning_bundle() if self.learning is None else self.learning.route.current_decision_bundle
            evidence = bundle.evidence_snapshot
            spatial_args = {}
            if self.spatial_allocation is not None:
                if self._spatial_open[0] is not bundle or self._spatial_open[1] != step:
                    raise RuntimeError('Spatial admission must use the sampled OPEN boundary')
                spatial_args = dict(spatial_blocked=evidence.physical_evidence.spatial_blocked,
                                    spatial_conflicts=evidence.physical_evidence.spatial_conflicts,
                                    route_conflicts=evidence.physical_evidence.route_conflicts)
            if self.nearest_reward is not None:
                self.nearest_reward.observe_open(bundle, len(self.blocks) + 1)
            rows = bundle.decision_valid_mask[..., 0]
            available = bundle.available_actions_bool[..., :self.N] & rows.unsqueeze(-1)
            envelope = None
            frozen_logprob = policy_state = None
            collection_resolution = None
            if self.collection is not None:
                raw, decoded, collection_resolution = self.collection.select(bundle)
                proposal=torch.where(rows,decoded,-1)
                decision=self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
                    cost_matrix=problem['cost_matrix'],available_mask=available, **spatial_args)
            elif self.learning is not None:
                envelope, decision = self.learning.journal.begin_collect_step()
                raw = envelope.action_ids[..., 0]
                decoded = torch.where(raw == self.N, -1, raw)
                proposal = torch.where(rows, decoded, -1)
            elif self.frozen_policy is not None:
                state = self.current().lifecycle_state
                policy_state = {k: plain(getattr(state, k)) for k in ('task_state','robot_state','ownership')}
                raw, frozen_logprob = self.frozen_policy.select(bundle)
                decoded = torch.where(raw == self.N, -1, raw)
                proposal = torch.where(rows, decoded, -1)
                decision = self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
                    cost_matrix=problem['cost_matrix'], available_mask=available, **spatial_args)
            else:
                external_first=self.initial_task_ids is not None and not self.blocks
                if external_first:
                    proposal=_i([self.initial_task_ids])
                    if not bool(rows.all()) or not bool(available.gather(2,proposal.unsqueeze(-1)).all()):
                        raise ValueError('Specified initial task unavailable in the actual OPEN mask')
                elif self.followup_task_ids is not None:
                    proposal=_i([[t if t is not None and available[0,r,t] else -1
                                  for r,t in enumerate(self.followup_task_ids)]])
                else:
                    proposal = self.solver.solve(dict(problem, available_mask=available)) if bool(rows.any()) else _i([[-1]*self.M])
                    self.counts['baseline_calls'] += int(bool(rows.any()))
                raw = torch.where(rows, torch.where(proposal < 0, self.N, proposal), bundle.forced_action_id[..., 0])
                decoded = torch.where(raw == self.N, -1, raw)
                decision = self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
                    cost_matrix=problem['cost_matrix'], available_mask=available, **spatial_args)
            if (decision.proposal_source_publication_identity is not evidence.identity.p2_publication_identity
                    or decision.proposal_source_window_identity is not evidence.identity.open_window_identity):
                raise RuntimeError('Proposal and resolver no longer share one OPEN/P2')
            resolution = None
            self._proofs = {}
            # Learned forced-only slots still need the canonical proposal result.
            # The original resolver's K=0 path preserves P2 and creates no Claim.
            if bool(rows.any()) or self.learning is not None or self.frozen_policy is not None or self.collection is not None:
                resolution = collection_resolution if collection_resolution is not None else self.facade.resolve_proposals(raw_action_ids=raw, decoded_proposal=decoded, decision=decision)
                for robot in self.robot_ids:
                    if bool(resolution.conflict_winner_mask[0, robot]):
                        facts = (preclaim_facts_by_robot or {}).get(robot)
                        if not isinstance(facts, Mapping) or any(facts.get(k) is not True for k in
                                ('source_valid', 'budget_ready', 'pending_clear', 'motion_ready', 'hold_verified')):
                            raise RuntimeError('Preclaim needs current source, input/budget, pending and hold facts')
                        if int(facts['boundary']['physics_step']) != step:
                            raise RuntimeError('Preclaim boundary is not the proposal source')
                        task = int(decoded[0, robot])
                        if self.preclaim_validator is not None:
                            self.preclaim_validator(robot, task, samples[robot], facts)
                        self._proofs[robot] = self.camera_team.preclaim(robot, task,
                            boundary=facts['boundary'], hold_verified=facts['hold_verified'],
                            candidate_task=facts.get('candidate_task'))
                for robot, proof in self._proofs.items(): self.camera_team.validate_preclaim(robot, proof)
                self._pending = self.facade.begin_resolved_proposals(resolution=resolution, action_builder=self._builder)
            else:
                self._pending = self.facade.begin_without_new_claim(action_builder=self._builder)
            self.validation.validate_physical_step_entry_for_active_call()
            self._admission = self._pending.runtime_pending.admission
            self._block_start, self._intervals = step, []
            if self.nearest_reward is not None and self._origin is not None:
                self.nearest_reward.begin(self._admission.admitted_publication, step)
            if self.learning is not None and self._origin is not None: self.learning.begin_reward(step)
            if self.collection is not None and self._origin is not None:self.collection.begin_reward(step)
            self._closed_robot_writes.clear()
            row = dict(block_index=len(self.blocks)+1, source_step=step, source_time=time_s,
                problem=plain(problem), decision_valid=plain(bundle.decision_valid_mask),
                legal_mask=plain(bundle.available_actions_bool), nearest=plain(proposal), raw=plain(raw), decoded=plain(decoded),
                resolution=None if resolution is None else dict(
                    interpretations=[[item.name for item in row] for row in resolution.interpretations],
                    requested_task_by_robot=plain(resolution.requested_task_by_robot),
                    winner_mask=plain(resolution.conflict_winner_mask)),
                effective=plain(self._pending.runtime_pending.assignment),
                domain_identity=id(self.domain.current_read_port.domain_identity),
                window_identity=id(decision.proposal_source_window_identity), Ak_identity=id(self._admission),
                store_version=self.current().store_version,
                bindings=[None if self.adapter.binding_for(r) is None else self.adapter.binding_for(r).summary() for r in self.robot_ids],
                proofs={r: proof.summary() for r, proof in self._proofs.items()})
            if self.spatial_allocation is not None:
                row['spatial_allocation'] = self._spatial_record(bundle, available, raw)
                if self._route_open is not None:
                    check = self._route_open
                    row['route_arbitration'] = dict(source_clock=list(check.clock), proposals_checked=check.checked,
                        elapsed_s=check.elapsed_s, rejections=plain(check.rejections),
                        mask_scope='station_mask_then_sampled_proposal_route_check')
                winners = [
                    (peer, int(decoded[0,peer])) for peer in self.robot_ids
                    if bool(resolution.conflict_winner_mask[0,peer])
                ] if resolution is not None else []
                for robot, entry in enumerate(row['spatial_allocation']['rows']):
                    if resolution is not None and resolution.interpretations[0][robot].name == 'SPATIAL_CONFLICT_LOSER':
                        entry['conflicting_winners'] = [
                            dict(robot=peer, task=task) for peer, task in winners
                            if self.spatial_allocation.conflicts(robot, int(decoded[0,robot]), peer, task)
                        ]
            if self.lightweight or getattr(self.scenario,'execution_recovery',None):
                # Source publication belongs to the OPEN captured before this block's claims.
                state=evidence.source_publication.lifecycle_state
                row['open_lifecycle']={name:plain(getattr(state,name)) for name in
                    ('ownership','robot_state','task_state','cumulative_failed_pairs')}
                if self.execution_context is not None:
                    row['open_lifecycle'].update(robot_ready=plain(state.robot_ready),
                                                 retraction_pending=plain(state.retraction_pending))
            if self.scenario is not None:
                row.pop('nearest')
                row.update(scenario=self.scenario.identity(), solver_proposal=plain(proposal),
                    raw_action_ids=plain(raw), decoded_proposal=plain(decoded),
                    forced_action_ids=plain(bundle.forced_action_id),
                    **(self.frozen_policy.identity() if self.frozen_policy is not None else self.solver.identity() if self.learning is None else dict(method='happo', solver_seed=None,
                        provider='canonical_event_actor_collection', policy_seed=20261114)),
                    solver_measurement=copy.deepcopy(self.solver.last_call) if self.solver is not None and bool(rows.any()) else None)
                if self.initial_task_ids is not None:
                    row.update(method=EXTERNAL_INITIAL,proposal_source='external_task_ids' if external_first
                        else 'forced' if not bool(rows.any()) else 'external_followup' if self.followup_task_ids is not None else 'nearest',on_policy=False)
                    if row['proposal_source']!='nearest':
                        row.update(provider_version='external_task_ids_v1',solver_measurement=None)
                if envelope is not None:
                    row.update(behavior_logprob=plain(envelope.action_logprobs),actor_selection='stochastic')
                    if not self.lightweight:
                        row['actor_observation']=plain(bundle.evidence_snapshot.actor_obs)
                if self.frozen_policy is not None:
                    identity = evidence.identity
                    row.update(behavior_logprob=plain(frozen_logprob),
                        actor_selection='deterministic', policy_state=policy_state,
                        policy_observation_identity=dict(p2_publication_identity=id(identity.p2_publication_identity),
                            open_window_identity=id(identity.open_window_identity),
                            episode_generations=plain(identity.episode_generations),
                            transition_generations=plain(identity.transition_generations)),
                        frozen_inference=copy.deepcopy(self.frozen_policy.last_call))
                    if not self.lightweight:
                        row['actor_observation']=plain(evidence.actor_obs)
                        self.frozen_policy.record(row)
            if self.lightweight:
                row['on_policy']=self.learning is not None or row.get('method')=='bounded_happo'
                if row.get('method')=='bounded_happo':
                    observation=self.collection.current.observation
                    row.update(mask_scope='capacity',robot_valid=plain(observation.robot_valid),
                               task_valid=plain(observation.task_valid))
                else:
                    row.update(mask_scope='actual_ordered_entities',robot_valid=[True for _ in problem['agent_names']],
                               task_valid=[True for _ in problem['viewpoint_ids']])
            self.decisions.append(row)
            self._emit('m2_block_begin', **row)
            return row
        except BaseException as error:
            self.fail(error)
            raise

    def set_business_origin(self, step, time_s):
        if self._origin is not None or self._pending is None or self._intervals:
            raise RuntimeError('Business origin is established exactly once under the first Ak')
        if step < self._last_step or not math.isfinite(float(time_s)):
            raise RuntimeError('Business origin predates the first claim source')
        self._origin = (int(step), float(time_s))
        self._last_step = self._block_start = int(step)
        self._last_time = float(time_s)
        if self.nearest_reward is not None:
            self.nearest_reward.begin(self._admission.admitted_publication, self._block_start)
        if self.learning is not None: self.learning.begin_reward(int(step))
        if self.collection is not None:self.collection.begin_reward(int(step))
        self._emit('m2_business_origin', physics_step=step, physics_time=time_s, Ak_identity=id(self._admission))

    def _require_active(self):
        if self._pending is None or self.failure or self.finished or self.writes_closed:
            raise RuntimeError('No live team admission')
        self.adapter._require_admission(self._admission.admitted_publication)
        if self.domain.interstep_fence_read_port.read().active_step is not self._admission:
            raise RuntimeError('Different active Ak')

    def require_task_write(self, robot, binding, step=None):
        self._require_active()
        if (robot not in self.robot_ids or robot in self._closed_robot_writes or binding is None
                or self.adapter.binding_for(robot) is not binding):
            raise RuntimeError('Retired, foreign, completed or idle binding cannot write task')
        if step is not None and step != self._last_step: raise RuntimeError('Write requires this boundary')
        self.adapter._active_matches(self.current(), binding)
        return True

    def require_idle(self, robot, step=None):
        self._require_active()
        if robot not in self.robot_ids or self.adapter.binding_for(robot) is not None or self.adapter.pending_result(robot) is not None:
            raise RuntimeError('Device maintenance cannot replace live task or undelivered result')
        if step is not None and step != self._last_step: raise RuntimeError('Idle requires this boundary')
        self.adapter._idle_matches(self.current(), robot)
        return self._admission

    def require_retraction_write(self, robot, receipt, step=None):
        """Authorize only this old Pair's tail under the current unowned D12 admission."""
        admission = self.require_idle(robot, step)
        if (receipt is None or self._retraction_receipts.get(robot) is not receipt
                or not bool(admission.admitted_publication.lifecycle_state.retraction_pending[0, robot])):
            raise RuntimeError('Retraction requires the pending delivered Pair of this robot')
        return admission

    def close_task_writes(self, robots):
        if any(r not in self.robot_ids for r in robots): raise ValueError('Unknown robot')
        self._closed_robot_writes.update(robots)

    def observe_interval(self, step, time_s, source_refs_by_robot):
        self._require_active()
        if self._origin is None or len(self._intervals) >= 12 or step != self._last_step+1:
            raise RuntimeError('Missing, extra, duplicate or pre-origin business interval')
        if self.scenario is not None and self.counts['business_intervals'] >= self.business_interval_limit:
            raise AdministrativeHorizonReached('No native interval beyond the fixed shared horizon')
        if set(source_refs_by_robot) != set(self.robot_ids):
            raise RuntimeError('Every interval requires both robot source references')
        if not math.isfinite(float(time_s)) or abs(float(time_s)-self._last_time-1/120) > 1e-6:
            raise RuntimeError('Business interval time discontinuity')
        if any(int(ref['physics_step']) != step for ref in source_refs_by_robot.values()):
            raise RuntimeError('Mixed source clocks')
        row = dict(physics_step=int(step), physics_time=float(time_s), source_refs=plain(source_refs_by_robot))
        self._last_step, self._last_time = int(step), float(time_s)
        self._intervals.append(row)
        self.counts['business_intervals'] += 1
        self._emit('m2_interval', **row)

    @property
    def block_ready(self): return self._pending is not None and len(self._intervals) == 12

    def receipt_validator(self, robot, receipt, ids):
        live = self.adapter.binding_for(robot)
        exact = next((x for x in self.receipts if x.binding.robot_id == robot), None)
        return (type(receipt) is A.ExecutionDeliveryReceipt and receipt is exact and receipt.binding is live
            and receipt.pending is self.adapter.pending_result(robot) and receipt.result is self.last_outcome.result
            and all(ids.get(k) == getattr(live, k) for k in ('goal_id', 'capture_id', 'attempt_id')))

    @staticmethod
    def outcome_summary(outcome):
        names = ('episode_generation', 'transition_generation', 'facts_consume_token', 'authority_receipt_id',
            'completed_tasks', 'released_tasks', 'updated_ownership', 'updated_task_state', 'new_failed_pairs', 'updated_failed_pairs')
        return dict(**{name: plain(getattr(outcome.result, name)) for name in names},
            completion_signals=plain(outcome.completion_signals), terminated=plain(outcome.terminated),
            truncated=plain(outcome.truncated), completion_count=plain(outcome.published_view.lifecycle_state.completion_count))

    def finish_block(self, samples_by_robot, physical_boundaries_by_robot, *, complete=(), cancelled=None, on_delivery=None):
        self._active_outcome = None
        try:
            return self._finish_block(samples_by_robot, physical_boundaries_by_robot, complete, cancelled or {}, on_delivery)
        except BaseException as error:
            if self._active_outcome is not None:
                try: self.port.report_post_authority_bookkeeping_failure(self._active_outcome, error)
                except BaseException as secondary: self._post_authority_error = str(secondary)
            self.fail(error)
            raise

    def _finish_block(self, samples, physical_boundaries, complete, cancelled, on_delivery):
        self._require_active()
        samples, step, time_s = self._common_clock(samples)
        if not self.block_ready or step != self._last_step or step != self._block_start+12:
            raise RuntimeError('Only a full current common D12 can finalize')
        if set(physical_boundaries) != set(self.robot_ids): raise ValueError('Both physical boundaries required')
        self._samples = samples
        complete = tuple(sorted(complete))
        if len(set(complete)) != len(complete) or any(r not in self.robot_ids for r in complete):
            raise ValueError('Invalid completion collection')
        if set(complete)&set(cancelled) or set(cancelled)-set(self.robot_ids):
            raise ValueError('Invalid or overlapping cancellation collection')
        self.close_task_writes((*complete,*cancelled))
        prepared = self.camera_team.prepare_completion(complete, physical_boundaries)
        for robot in cancelled:
            request=self.camera_team.requests[robot]
            owner=self.camera_team.owners[robot]
            physical=physical_boundaries[robot]
            if (request.state!='FAILED_OFF' or request.failure['category']!='CANCELLED' or request.acquired
                    or request.peek_custody() is not None or physical['joint_pending'] or not physical['continuous_hold']):
                raise ValueError('Cancellation lacks current OFF, no data or final physical hold')
            ids=self.camera_team.ids[robot]
            proof=owner.eligible_to_cancel(ids,hold_verified=physical['holding'])
            prepared[robot]=dict(ids=ids,revision=proof['evidence_revision'],holding=True,cancelled=True)
        will_finish = self.counts['completion_count'] + len(complete) == self.N
        if self.execution_context is not None:
            will_finish = will_finish and not any(
                physical_boundaries[r]['retraction_pending'] for r in self.robot_ids)
        if will_finish and any(physical_boundaries[r].get('joint_pending') is not False for r in self.robot_ids):
            raise RuntimeError('Final team completion requires both final actual feedbacks')
        boundaries, data, camera_facts = {}, {}, {}
        for robot in self.robot_ids:
            binding = self.adapter.binding_for(robot)
            values = {k: v for k, v in physical_boundaries[robot].items() if k in A.ExecutionBoundaryEvidence.__dataclass_fields__}
            if values.get('physics_step') != step: raise RuntimeError('Physical boundary clock mismatch')
            camera_facts[robot] = self.camera_team.boundary_facts(robot, binding)
            values.update({k: camera_facts[robot][k] for k in ('off_confirmed', 'no_pending_data', 'resource_healthy')})
            if physical_boundaries[robot].get('resource_healthy') is False:
                values['resource_healthy'] = False
            values.update(goal_id=None if binding is None else binding.goal_id,
                capture_id=None if binding is None else binding.capture_id)
            boundaries[robot] = A.ExecutionBoundaryEvidence(**values)
            if robot in complete:
                if binding is None: raise RuntimeError('Completion without claim')
                custody = prepared[robot]['custody']
                data[robot] = A.RawCaptureCustody(rgba=custody['rgba'], metadata=custody['metadata'],
                    depth=custody.get('depth'), xyz_world=custody.get('xyz_world'))
        terminal_inputs = None
        if self._use_vnext_features:
            # Physical data are still in the old Stage. Remove commitments consumed by this transaction.
            binding = [self.adapter.binding_for(r) for r in self.robot_ids]
            owned = [None if b is None or r in complete or r in cancelled else b.task_id
                     for r, b in enumerate(binding)]
            terminal_inputs = self._vnext_features(self._feature_geometry(owned), owned,
                [physical_boundaries[r]['robot_ready'] for r in self.robot_ids],
                [physical_boundaries[r]['retraction_pending'] for r in self.robot_ids])
        physical = TS.capture_pre_reset_critic_physical_snapshot_v2(assignment_problem=self.assignment_problem(),
            vnext_features=terminal_inputs,
            episode_progress_steps=_i([len(self.blocks)+1]), scale_contract=self.scale,
            physical_problem_source='copied current two-robot D12 native boundary')
        coverage = self._admission.admitted_publication.lifecycle_state.task_state == int(C.TaskLifecycleState.COMPLETED)
        # No emit callback, native/Camera service, IO or physical advance here.
        with self.camera_team.completion_guard(prepared) as guarded:
            for robot in complete:
                self.adapter.record_pending(self.adapter.binding_for(robot), outcome='completed', acquired=True,
                    custody=data[robot], physics_step=step, metadata={'artifact_saved': False})
            for robot,evidence in cancelled.items():
                self.adapter.record_pending(self.adapter.binding_for(robot),outcome='cancelled',acquired=False,
                    custody=None,physics_step=step,metadata={'reason':'arrival_window_exhausted'},
                    deadline=A.ArmDeadlineEvidence(**evidence))
            horizon = self.scenario is not None and self.counts['business_intervals'] == self.business_interval_limit
            report = self.adapter.build_report(boundaries_by_robot=boundaries,
                coverage_before_transition=coverage, physical_truncated=_b([horizon and not will_finish]), time_limit_reached=_b([horizon and not will_finish]),
                pre_reset_critic_physical_snapshot=physical)
            self.validation.validate_physical_finalization_for_active_call()
            outcome = self.port.finalize_execution_transition(report)
            self.last_outcome = self._active_outcome = outcome
        if self.nearest_reward is not None:
            self.nearest_reward.settle(outcome, step, len(self.blocks) + 1)
        reward = None if self.learning is None else self.learning.complete_reward(outcome, step)
        if self.collection is not None:reward=self.collection.complete_reward(outcome,step)
        self.counts['finalize_count'] += 1
        self.counts['completion_count'] += int(outcome.completion_signals.sum())
        if prepared:
            self._emit('m2_completion_guard_consumed', robots=sorted(prepared), evidence=guarded,
                expected_revisions={r: item['revision'] for r, item in prepared.items()})
        terminal = bool((outcome.terminated | outcome.truncated).any())
        if terminal:
            self.writes_closed = True
        self.receipts = self.adapter.ack_authority_deliveries(outcome)
        self.counts['receipt_count'] += len(self.receipts)
        row = dict(block_index=len(self.blocks)+1, start_step=self._block_start, end_step=step,
            end_time=time_s, intervals=list(self._intervals), Ak_identity=id(self._admission),
            complete=list(complete), cancelled=dict(cancelled), camera_boundary_facts=camera_facts,
            boundaries={r: vars(b) if hasattr(b, '__dict__') else
                {k: getattr(b, k) for k in b.__dataclass_fields__} for r, b in boundaries.items()},
            outcome=self.outcome_summary(outcome), receipts=[r.summary() for r in self.receipts], terminal=terminal)
        for robot in cancelled:
            row['boundaries'][robot]['joint_pending']=physical_boundaries[robot]['joint_pending']
        self.blocks.append(row)
        if self.execution_context is not None:
            state = outcome.published_view.lifecycle_state
            row['vnext_cycle'] = dict(robot_ready=plain(state.robot_ready),
                retraction_pending=plain(state.retraction_pending), termination_reason=plain(state.termination_reason),
                physical=[{k: physical_boundaries[r].get(k) for k in
                    ('robot_ready', 'retraction_pending', 'retraction_feedback_valid', 'hold_basis',
                     'control_segment_id', 'joint_pending', 'holding')} for r in self.robot_ids])
        self.counts['blocks_completed'] += 1
        self._emit('m2_block_complete', **row)
        # Save/callbacks are outside guards. Failure preserves C/receipt/custody.
        for receipt in self.receipts:
            robot = receipt.binding.robot_id
            self._emit('m2_receipt', robot_id=robot, receipt=receipt.summary(), metadata=None if receipt.pending.custody is None else dict(receipt.pending.custody.metadata))
            if on_delivery is not None: on_delivery(robot, receipt)
            self.camera_team.retire(robot, receipt,
                lambda supplied, ids, robot=robot: self.receipt_validator(robot, supplied, ids),
                hold_verified=physical_boundaries[robot]['holding'])
            self.counts['camera_retire_count'] += 1
            self.adapter.retire_request(receipt.binding, receipt)
            if self.execution_context is not None and physical_boundaries[robot]['retraction_pending']:
                self._retraction_receipts[robot] = receipt
            self.counts['adapter_retire_count'] += 1
            self._emit('m2_adapter_retired', robot_id=robot, receipt=receipt.summary())
            if getattr(self.scenario,'probe_completion',None) is not None:
                self._probe_retired_receipts.append(receipt.summary())
        if self.execution_context is not None:
            for robot in tuple(self._retraction_receipts):
                if not physical_boundaries[robot]['retraction_pending']:
                    del self._retraction_receipts[robot]
        stopped_horizon = terminal and bool(outcome.truncated.any())
        if terminal and not stopped_horizon:
            self.reset()
            self.counts['logical_rebuild_count'] += 1
            self._emit('m2_logical_rebuild', physics_added=0)
        # The synchronous facade only requires terminal tensors. There is no
        # learner reward here and no fabricated zero reward used as evidence.
        rewards = None if reward is None else {f'cr12_{r}': reward.rewards[:, r, 0] for r in self.robot_ids}
        result = (self.observation(), rewards, {f'cr12_{r}': outcome.terminated for r in self.robot_ids},
            {f'cr12_{r}': outcome.truncated for r in self.robot_ids},
            {'reward_semantics': 'not_applicable_baseline_execution' if reward is None else 'DeltaC - 0.004 * DeltaTau_seconds'})
        self.last_result = self.facade.finish_pending_step(self._pending, environment_result=result,
            terminal_without_reset=stopped_horizon)
        self._pending = self._admission = None
        if self.learning is not None: self.learning.complete(self.last_result)
        if self.collection is not None:self.collection.complete(self.last_result)
        if not terminal and getattr(self.scenario,'probe_completion',None) is not None:
            expected={tuple(v) for v in self.scenario._document['probe_requests']}
            retired={(v['robot_id'],v['task_id']) for v in self._probe_retired_receipts}
            if retired==expected and len(self._probe_retired_receipts)==len(expected):
                self.probe_goal_completion=dict(version=self.scenario.probe_completion,
                    source_step=step,source_time=time_s,block_index=len(self.blocks),
                    collector_committed=self.probe_collection.collector.next_slot,
                    receipts=copy.deepcopy(self._probe_retired_receipts),
                    episode_task_count=self.N,episode_completed_tasks=self.counts['completion_count'],
                    terminated=False,truncated=False,terminal_ack_count=0,reset_count=0)
                self.finished=self.writes_closed=True
                self._emit('m2_probe_goal_complete',**self.probe_goal_completion)
        if terminal:
            self.counts['terminal_ack_count'] = len(self.last_result.terminal_historical_payload)
            self.finished = True
            self._emit('m2_horizon_terminal_ack' if stopped_horizon else 'm2_terminal_ack',
                count=self.counts['terminal_ack_count'], physics_added=0)
            if self.nearest_reward is not None:
                self.nearest_reward.terminal(self.last_result.terminal_historical_payload, self.counts['logical_rebuild_count'])
        if stopped_horizon:
            self.administrative_horizon = dict(source_step=step, source_time=time_s,
                business_intervals=self.counts['business_intervals'], outcome=self.outcome_summary(outcome),
                terminal_history_ack='ACKNOWLEDGED_WITHOUT_RESET_BINDINGS_RETAINED',
                collector_committed=(self.probe_collection.collector.next_slot if self.probe_collection is not None
                    else None if self.learning is None else self.learning.route.collector.consumption_count))
            self._emit('m2_administrative_horizon', **self.administrative_horizon)
        return row

    def fail(self, error):
        if self.failure is not None: return
        if isinstance(error, Mapping): error = RecordedTeamFailure(error)
        if not isinstance(error, BaseException): raise TypeError('Failure cause must be BaseException')
        self.failure = dict(type=type(error).__name__, message=str(error), last_step=self._last_step,
            partial_intervals=list(self._intervals), counts=dict(self.counts),
            last_outcome=None if self.last_outcome is None else self.outcome_summary(self.last_outcome),
            bindings=[None if self.adapter.binding_for(r) is None else self.adapter.binding_for(r).summary() for r in self.robot_ids],
            pending=[None if self.adapter.pending_result(r) is None else dict(
                binding=self.adapter.pending_result(r).binding.summary(),
                outcome=self.adapter.pending_result(r).outcome,
                acquired=self.adapter.pending_result(r).acquired,
                physics_step=self.adapter.pending_result(r).physics_step,
                custody_retained=self.adapter.pending_result(r).custody is not None) for r in self.robot_ids])
        if isinstance(error, RecordedTeamFailure): self.failure['runtime_failure'] = error.record
        if self.nearest_reward is not None:
            self.nearest_reward.abort(self._last_step, str(error) or type(error).__name__)
        if self.learning is not None: self.learning.fail(error)
        self.writes_closed = True
        pending, self._pending = self._pending, None
        if pending is not None:
            try: self.facade.fail_pending_step(pending, error)
            except BaseException as secondary:
                self.failure['abnormal_admission'] = dict(type=type(secondary).__name__, message=str(secondary))
        try: self._emit('m2_failure', **self.failure)
        except BaseException as secondary: self.failure['diagnostic_error'] = str(secondary)

    abort = fail

    def summary(self):
        return dict(domain_identity=id(self.domain.current_read_port.domain_identity),
            **({} if self.nearest_reward is None else {'nearest_reward': self.nearest_reward.summary()}),
            origin=self._origin, last_step=self._last_step, finished=self.finished,
            counts=dict(self.counts), failure=self.failure, decisions=self.decisions,
            scenario=None if self.scenario is None else self.scenario.identity(),
            time_contract=dict(physics_dt=None if self.scenario is None else self.scenario.physics_dt,
                logical_business_dt=self.logical_business_dt,business_interval_limit=self.business_interval_limit,
                evaluation_horizon_s=None if self.scenario is None else self.business_interval_limit*self.scenario.physics_dt),
            administrative_horizon=self.administrative_horizon,
            probe_goal_completion=self.probe_goal_completion,
            probe_collection=(None if self.probe_collection is None else dict(self.probe_collection.identity(),
                committed_slots=0 if self.probe_collection.collector is None else self.probe_collection.collector.next_slot,
                reward_receipts=len(self.probe_collection.ledger.receipts))),
            blocks=self.blocks, bindings=[b.summary() for b in self.births],
            history=[receipt.summary() for receipt in self.adapter.history],
            last_outcome=None if self.last_outcome is None else self.outcome_summary(self.last_outcome))

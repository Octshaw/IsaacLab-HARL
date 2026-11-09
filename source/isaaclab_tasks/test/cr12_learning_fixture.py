"""L1 CPU-only fixture: real canonical authority/route, explicit fake physics.

No historical qualification suite executes. Only physical ticks, small camera
custody and healthy resource observations are synthetic. Canonical validators,
receipt delivery, terminal projection/history/ACK and collector are unmodified.
"""
from __future__ import annotations

from contextlib import ExitStack
from dataclasses import replace
import copy
from pathlib import Path
import sys
from unittest.mock import patch

import torch
import numpy as np
import gymnasium as gym
from harl.common.valuenorm import ValueNorm

from test_cr12_lifecycle_execution_adapter import (
    A, D, P, S, F, C, SC, TS, DEVICE, custody, i, module,
)
from test_cr12_dual_execution_adapter import physical_problem

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
I1 = module("assignment_event_policy_evidence")
I2 = module("assignment_event_policy_decision")
ROUTE = module("assignment_event_learned_route")
CB = module("assignment_event_critic_buffer")


def forbidden_operation(*args, **kwargs):
    raise AssertionError("L1 forbids optimizer/backward/returns/rollover/checkpoint operations")


class NoLearningOperations(ExitStack):
    """Test-only fatal traps, never patches validators or sampling semantics."""

    def __enter__(self):
        super().__enter__()
        for owner, name in (
            (torch.Tensor, "backward"), (torch.autograd, "backward"),
            (torch.optim.Adam, "step"), (ValueNorm, "update"),
            (CB.EventOnPolicyCriticBufferEPV2, "compute_event_returns"),
            (CB.EventOnPolicyCriticBufferEPV2, "after_update"),
            (torch, "save"), (torch, "load"),
        ):
            self.enter_context(patch.object(owner, name, forbidden_operation))
        return self


class ScriptedActor:
    """Synthetic actor for exact slot cases; real HARL tested separately."""

    def __init__(self, actions=()):
        self.actions = list(actions)
        self.calls = []

    def get_actions(self, obs, rnn, masks, available_actions, deterministic=False):
        if deterministic:
            raise AssertionError("I3 must request stochastic sampling")
        action = self.actions.pop(0) if self.actions else int(available_actions[0, :4].nonzero()[0])
        self.calls.append((obs.clone(), available_actions.clone(), action))
        return (torch.tensor([[action]], dtype=torch.int64),
                torch.tensor([[-0.71 - len(self.calls) * .01]], dtype=torch.float32), rnn.clone() + .125)


class RecordingCritic(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.anchor = torch.nn.Parameter(torch.ones(1))
        self.calls = []

    def get_values(self, obs, rnn, masks):
        self.calls.append((obs.clone(), rnn.clone(), masks.clone()))
        return obs[:, -1:].clone() + .5, rnn.clone() + .25


class FakeLearningHost:
    """12 synthetic ticks per admitted step; real CR12 execution adapter."""

    def __init__(self, *, capacity, completion_delay=2, timeout_at=None):
        contracts = module("assignment_cr12_learning_contract")
        self.run_instance_id = "cr12_l1_cpu_synthetic"
        self.profile = P.resolve_assignment_profile("event_gated_local_mrta", P.AssignmentProfileResolutionOrigin.FORMAL_ENTRYPOINT)
        self.domain = D._EventProfileLifecycleRuntimeDomain(D._EventProfileLifecycleDomainSpec(
            self.profile, device=DEVICE, env_ids=i([0]), num_robots=2, num_tasks=4))
        self.adapter = A.Cr12ExecutionAdapter(current_read_port=self.domain.current_read_port,
            run_instance_id=self.run_instance_id, execution_profile="dual_m2n4")
        self.validation = self.domain.environment_admission_validation_port
        self.port = self.domain.environment_port
        self.scale = SC.build_event_policy_scale_contract_v2(M=2, N=4,
            ordered_agent_names=("cr12_0", "cr12_1"), ordered_task_ids=(0, 1, 2, 3),
            scene_env_spacing=1., sim_dt_seconds=1 / 120, control_decimation=12,
            episode_time_limit_seconds=42.)
        self.problem = physical_problem()
        self.step_count = self.episode_steps = self.admitted_resets = self.logical_rebuilds = 0
        self.complete_transitions = 0
        self.completion_delay, self.timeout_at = completion_delay, timeout_at
        self.binding_birth = {}
        self.latest = self.report = self.latest_reward_receipt = None
        self.receipts = ()
        self.outcomes, self.reward_receipts = [], []
        self.partial_abort = False
        self.cameras_off = (True, True)
        self.resources_healthy = (True, True)
        self.reward_ledger = contracts.Cr12TeamRewardLedgerV1(run_instance_id=self.run_instance_id,
            current_read_port=self.domain.current_read_port, physics_dt_seconds=1 / 120,
            control_decimation=12, max_transitions=capacity)
        runtime = S.EventProfileSynchronousRuntimeCoordinator(environment=self,
            current_read_port=self.domain.current_read_port, production_claim_port=self.domain.production_claim_port,
            physical_step_admission_port=self.domain.physical_step_admission_port,
            standalone_reset_admission_port=self.domain.standalone_reset_admission_port,
            terminal_consumer_port=self.domain.terminal_consumer_port, fence_read_port=self.domain.interstep_fence_read_port)
        self.facade = F._compose_event_assignment_runtime_facade(resolved_assignment_profile=self.profile,
            runtime_domain=self.domain, synchronous_runtime=runtime)

    def rebuild(self):
        self.validation.validate_reset_entry_for_active_call()
        if any(self.adapter.binding_for(robot) is not None or self.adapter.pending_result(robot) is not None for robot in (0, 1)):
            raise RuntimeError("CPU synthetic rebuild refused with a live binding")
        with self.port.episode_rebuild(selected_env_ids=i([0]),
                initial_task_state=i([[int(C.TaskLifecycleState.AVAILABLE)] * 4]),
                initial_robot_state=i([[int(C.RobotLifecycleState.NEEDS_ASSIGNMENT)] * 2]),
                initial_ownership=i([[-1] * 4])) as reset:
            reset.commit_physical_reset_complete()
        self.adapter.observe_episode_reset()
        self.episode_steps = 0

    def reset(self):
        self.rebuild()
        self.admitted_resets += 1
        return ({name: torch.zeros((1, 1)) for name in ("cr12_0", "cr12_1")}, {"physics": "CPU_SYNTHETIC"})

    def builder(self, environment, assignment):
        if environment is not self:
            raise AssertionError("Wrong physical host")
        choices = self.adapter.bind_effective_assignments(assignment)
        for binding, is_new in choices:
            if is_new:
                self.binding_birth[binding.goal_id] = self.complete_transitions
        return tuple(binding for binding, _ in choices)

    def step(self, bindings):
        self.validation.validate_physical_step_entry_for_active_call()
        admitted = self.domain.current_read_port.read_current()
        admission = self.reward_ledger.begin_transition(admitted_publication=admitted, physics_step_before=self.step_count)
        if self.partial_abort:
            self.step_count += 5
            raise RuntimeError("CPU_SYNTHETIC unsafe partial block")
        self.step_count += 12
        self.episode_steps += 1
        boundaries = {}
        for robot, binding in enumerate(bindings):
            age = 0 if binding is None else self.complete_transitions + 1 - self.binding_birth[binding.goal_id]
            if binding is not None and age >= self.completion_delay:
                self.adapter.record_pending(binding, outcome="completed", acquired=True,
                    custody=custody(binding), physics_step=self.step_count - 2,
                    metadata={"cpu_synthetic": True, "artifact_saved": False})
            boundaries[robot] = A.ExecutionBoundaryEvidence(self.step_count,
                None if binding is None else binding.goal_id, None if binding is None else binding.capture_id,
                True, True, True, True, True, True)
        snapshot = TS.capture_pre_reset_critic_physical_snapshot_v2(assignment_problem=self.problem,
            episode_progress_steps=i([self.episode_steps]), scale_contract=self.scale,
            physical_problem_source="CR12 L1 CPU_SYNTHETIC physical ticks")
        timeout = self.timeout_at is not None and self.episode_steps >= self.timeout_at
        self.report = self.adapter.build_report(boundaries_by_robot=boundaries,
            coverage_before_transition=admitted.lifecycle_state.task_state == int(C.TaskLifecycleState.COMPLETED),
            physical_truncated=torch.tensor([timeout]), time_limit_reached=torch.tensor([timeout]),
            pre_reset_critic_physical_snapshot=snapshot)
        self.validation.validate_physical_finalization_for_active_call()
        self.latest = self.port.finalize_execution_transition(self.report)
        self.latest_reward_receipt = self.reward_ledger.complete_transition(admission=admission,
            outcome=self.latest, physics_step_after=self.step_count, status="complete")
        self.outcomes.append(self.latest)
        self.reward_receipts.append(self.latest_reward_receipt)
        self.receipts = self.adapter.ack_authority_deliveries(self.latest)
        for receipt in self.receipts:
            self.adapter.retire_request(receipt.binding, receipt)
        self.complete_transitions += 1
        terminated, truncated = self.latest.terminated, self.latest.truncated
        if bool((terminated | truncated).any()):
            self.rebuild()
            self.logical_rebuilds += 1
        names = ("cr12_0", "cr12_1")
        return ({name: torch.zeros((1, 1)) for name in names},
                {name: self.latest_reward_receipt.rewards[:, robot, 0] for robot, name in enumerate(names)},
                {name: terminated for name in names}, {name: truncated for name in names}, {"physics": "CPU_SYNTHETIC"})


class LearningFixture:
    def __init__(self, capacity=8, episode_count=2, *, fresh_models=False, completion_delay=2,
                 timeout_at=None, actions=None, initialize=True, enable_prefix_transfer=True):
        profiles = module("assignment_cr12_learning_profile")
        seals = module("assignment_cr12_rollout_seal")
        self.capacity = capacity
        self.profile = profiles.build_cr12_learning_profile_v1(collector_capacity=capacity, episode_count=episode_count)
        self.host = FakeLearningHost(capacity=capacity, completion_delay=completion_delay, timeout_at=timeout_at)
        self.domain, self.facade, self.reward_ledger = self.host.domain, self.host.facade, self.host.reward_ledger
        self.backend = seals.Cr12LearningBackendV1(profile=self.profile, reward_ledger=self.reward_ledger)
        self.scale = self.host.scale
        self.value_normalizer = ValueNorm(1, device=DEVICE)
        self.value_normalizer.eval()
        self.models = None
        if fresh_models:
            from harl.algorithms.actors.happo import HAPPO
            from harl.algorithms.critics.v_critic import VCritic
            torch.random.default_generator.manual_seed(12345)
            args = self.profile.model_args()
            self.actors = tuple(HAPPO(copy.deepcopy(args),
                gym.spaces.Box(-np.inf, np.inf, shape=(145,), dtype=np.float32),
                gym.spaces.Discrete(5), device=DEVICE) for _ in range(2))
            self.critic = VCritic(copy.deepcopy(args),
                gym.spaces.Box(-np.inf, np.inf, shape=(143,), dtype=np.float32), device=DEVICE)
            for actor in self.actors:
                actor.prep_rollout()
            self.critic.prep_rollout()
        else:
            self.actors = tuple(ScriptedActor(sequence) for sequence in (actions or ((), ())))
            self.critic = RecordingCritic()
            self.critic.eval()
        args = dict(episode_length=capacity, n_rollout_threads=1, hidden_sizes=[256, 256],
                    recurrent_n=1, gamma=.999, gae_lambda=1., use_gae=True, use_proper_time_limits=True)
        self.critic_buffer = CB.EventOnPolicyCriticBufferEPV2(args,
            gym.spaces.Box(-np.inf, np.inf, shape=(143,), dtype=np.float32), device=DEVICE)
        self.events = []
        self.fail_observer_at = None
        self.boundary_overrides, self.counter_overrides = {}, {}
        optional_route_ports = ({"enable_prefix_transfer": True,
                                 "harl_step_validator": self.backend.validate_harl_step}
                                if enable_prefix_transfer else {})
        self.route = ROUTE._compose_dormant_event_learned_policy_route_v2(
            episode_length=capacity, actors=self.actors, critic=self.critic, critic_buffer=self.critic_buffer,
            admitted_reset=self.facade.reset, current_decision_supplier=self.current_bundle,
            current_decision_validator=self.validate_current,
            capture_i42_decision=self.facade.capture_proposal_decision, step_i42_proposals=self.step_i42,
            action_builder=self.host.builder, actor_trainer=forbidden_operation, critic_trainer=forbidden_operation,
            actor_rnn_shape=(1, 256), value_normalizer=self.value_normalizer,
            call_observer=self.observe,
            **optional_route_ports)
        self.journal = seals.Cr12CommittedPrefixJournalV1(route=self.route, backend=self.backend,
            boundary_supplier=self.boundary, counters_supplier=self.counters)
        if initialize:
            self.route.reset()

    @property
    def latest_reward_receipt(self):
        return self.host.latest_reward_receipt

    def observe(self, stage, value):
        self.events.append((stage, value))
        if self.fail_observer_at == stage:
            raise RuntimeError("CPU_SYNTHETIC observer failure at " + stage)

    def current_bundle(self):
        physical = I1.capture_event_policy_physical_problem_evidence_v2(assignment_problem=self.host.problem,
            episode_progress_steps=i([self.host.episode_steps]), scale_contract=self.scale)
        evidence = I1.capture_current_event_policy_evidence_snapshot_v2(
            current_publication=self.domain.current_read_port.read_current(),
            current_open_window_view=self.domain.interstep_fence_read_port.read(),
            physical_evidence=physical, scale_contract=self.scale)
        return I2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=evidence)

    def validate_current(self, bundle):
        bundle.evidence_snapshot.validate_current(current_publication=self.domain.current_read_port.read_current(),
            current_open_window_view=self.domain.interstep_fence_read_port.read())

    def step_i42(self, discrete_actions, *, decision, layout=None, action_builder=None):
        if layout != "env_agent_action":
            raise AssertionError("Expected route tensor layout")
        raw = discrete_actions[..., 0].to(torch.int64)
        decoded = torch.where(raw == 4, torch.full_like(raw, -1), raw)
        return self.facade.resolve_and_step_proposals(raw_action_ids=raw, decoded_proposal=decoded,
            decision=decision, action_builder=action_builder)

    def validate_harl_step(self, step):
        rewards = step[2]
        if tuple(rewards.shape) != (1, 2, 1) or rewards.dtype != torch.float32 or rewards.device.type != "cpu":
            raise AssertionError("CPU synthetic team reward tensor contract")
        if not bool(torch.isfinite(rewards).all()) or not torch.equal(rewards, rewards[:, :1].expand_as(rewards)):
            raise AssertionError("CPU synthetic team rewards must be finite and exactly equal")

    def counters(self):
        profiles = module("assignment_cr12_learning_profile")
        evidence = profiles.Cr12LearningCounterEvidenceV1(admitted_resets=self.host.admitted_resets,
            logical_rebuilds=self.host.logical_rebuilds, business_transitions=self.host.complete_transitions,
            business_physics_ticks=self.host.step_count, setup_physics_ticks=0,
            collector_consumptions=self.route.collector.consumption_count, storage_imports=0)
        return replace(evidence, **self.counter_overrides)

    def boundary(self):
        seals = module("assignment_cr12_rollout_seal")
        evidence = seals.Cr12SealBoundaryEvidenceV1(source_kind="cpu_synthetic",
            run_instance_id=self.reward_ledger.run_instance_id, domain_identity=self.reward_ledger.domain_identity,
            current_publication_identity=self.domain.current_read_port.read_current().publication_identity,
            active_requests=sum(self.host.adapter.binding_for(r) is not None for r in (0, 1)),
            live_bindings=sum(self.host.adapter.binding_for(r) is not None for r in (0, 1)),
            pending_receipts=sum(self.host.adapter.pending_result(r) is not None for r in (0, 1)),
            pending_terminal_artifacts=len(self.domain.terminal_consumer_port.capture_pending_terminal_artifacts()),
            cameras_off=self.host.cameras_off, resources_healthy=self.host.resources_healthy,
            poisoned=self.route.poisoned or self.host.partial_abort)
        return replace(evidence, **self.boundary_overrides)

    def collect_episode(self, *, limit=None):
        initial = self.host.logical_rebuilds
        for _ in range(limit or self.capacity):
            receipt = self.journal.collect_step()
            if self.host.logical_rebuilds > initial:
                return receipt
        raise AssertionError("CPU bounded episode did not finish")

    def reviewed_algo_args(self, length):
        return {"train": {**self.profile.train_args(), "episode_length": length},
                "algo": self.profile.algo_args()}

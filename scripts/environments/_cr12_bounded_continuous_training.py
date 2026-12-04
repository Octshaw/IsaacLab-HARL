"""Continuous fixed-K bounded HAPPO over complete CR12 business transitions.

The caller owns physical stepping and safe episode replacement. A fresh
execution domain identifies each episode. A rollout cut keeps that domain.
"""
from contextlib import nullcontext
from time import perf_counter

from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_bounded_policy_actions as actions
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_history import (
    BoundedHistoryCollector, capture_bounded_reward_evidence,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import (
    ActualPolicyIdentity, EntitySlot, project_bounded_policy_observation,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import (
    REWARD_CONTRACT_VERSION, Cr12TeamRewardLedgerV1,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_proposal_adapter import EventProposalAdapter


class BoundedTrainingEpisode:
    """Bind one fresh bridge to the capacity policy and its own authority ledger."""

    def __init__(self, bridge, *, capacity, taskset_id, samples):
        if any(owner is not None for owner in (bridge.collection, bridge.learning, bridge.frozen_policy)):
            raise ValueError("Bridge already has a policy collection or frozen evaluation owner")
        self.bridge = bridge
        self.capacity = capacity
        self.namespace = bridge.run_instance_id
        self.taskset_id = taskset_id
        self.current = self.lift(bridge.initial_learning_bundle(samples))
        self.adapter = EventProposalAdapter(bridge.profile)
        self.ledger = Cr12TeamRewardLedgerV1(
            run_instance_id=self.namespace, current_read_port=bridge.domain.current_read_port,
            max_transitions=bridge.business_interval_limit // 12,
        )
        self.models = self.resolved = self.reward = self.completed = None
        self.last_call = None
        bridge.collection = bridge.solver = self

    def lift(self, bundle):
        snapshot = bundle.evidence_snapshot
        scale = snapshot.scale_contract
        actual = ActualPolicyIdentity(
            self.namespace, self.taskset_id,
            tuple(EntitySlot(key, i, i) for i, key in enumerate(scale["ordered_agent_names"])),
            tuple(EntitySlot(f"{self.taskset_id}/{key}", i, i) for i, key in enumerate(scale["ordered_task_ids"])),
            snapshot.identity,
        )
        observation = project_bounded_policy_observation(snapshot=snapshot, actual=actual, capacity=self.capacity,
            vnext_inputs=self.bridge.vnext_open if self.capacity.observation_vnext else None)
        return actions.lift_bounded_policy_decision(observation=observation, decision=bundle)

    def identity(self):
        return dict(method="bounded_happo", inference_mode="stochastic")

    def select(self, bundle):
        if self.models is None or bundle is not self.current.actual_decision or self.resolved is not None:
            raise RuntimeError("Expected one current decision per scheduled D12")
        obs = self.current.observation.actor_obs
        batch = obs.shape[:2]
        sample = actions.sample_bounded_policy_actions(
            models=self.models, decision=self.current,
            rnn_states=obs.new_zeros((*batch, *self.models.rnn_shape)), masks=obs.new_ones((*batch, 1)),
        )
        mapped = actions.map_bounded_policy_actions(sample=sample, observation=self.current.observation)
        self.resolved = actions.resolve_bounded_policy_proposals(
            receipt=mapped, adapter=self.adapter, current_publication=self.bridge.current(),
            current_open_window_view=self.bridge.domain.interstep_fence_read_port.read(),
        )
        return mapped.resolver_raw_actual, mapped.decoded_actual, self.resolved.resolution

    def begin_reward(self, step):
        self.admission = self.ledger.begin_transition(
            admitted_publication=self.bridge._admission.admitted_publication, physics_step_before=step)

    def complete_reward(self, outcome, step):
        self.reward = self.ledger.complete_transition(
            admission=self.admission, outcome=outcome, physics_step_after=step)
        self.admission = None
        return self.reward

    def complete(self, result):
        effective = actions.bind_bounded_effective_result(resolver_result=self.resolved, authoritative_result=result)
        evidence = capture_bounded_reward_evidence(effective=effective, ledger=self.ledger, ledger_receipt=self.reward)
        self.completed = (effective, evidence)

    def advance(self, models, advance_d12):
        self.models = models
        try:
            advance_d12(self)
            if self.completed is None or self.bridge.failure is not None:
                raise RuntimeError("Scheduled D12 did not finish successfully")
            return self.completed
        finally:
            self.models = self.resolved = self.completed = self.reward = None


class BoundedContinuousTrainingDriver:
    """One process and optimizer, successive fixed-K updates over fresh episode domains."""

    def __init__(self, state, episode, *, repository_head):
        if state.semantic_config["reward_contract"] != REWARD_CONTRACT_VERSION:
            raise ValueError("Checkpoint reward contract differs from the CR12 ledger")
        self.state = state
        self.episode = episode
        self.repository_head = repository_head
        self._used_namespaces = {episode.namespace}

    def run_update(self, *, advance_d12, next_episode, on_append=None, before_review=None):
        """Advance exactly K complete D12s; return at the R3-C checkpoint boundary.

        advance_d12 services one bridge from OPEN through finish_block.
        next_episode(ended) is a context manager. It yields a freshly initialized
        episode and retains the old evidence until append returns. On normal exit
        the host can retire the old domain before the next action is sampled.
        """
        state = self.state
        if state.last_update is not None:
            last = state.last_update.rollout.history.records[-1]
            if last.next_decision is not self.episode.current:
                raise ValueError("Next rollout must start at the preceding update's final decision")
        if state.needs_restart and state.metadata["final_source"]["instance_id"] == self.episode.namespace:
            raise ValueError("Optimization restart requires a fresh episode namespace")
        index = state.progression.state.next_update_index
        version = f"bounded-happo-before-update-{index}"
        history = BoundedHistoryCollector(
            buffer_args=state.buffer_args, initial=self.episode.current,
            source_namespace=self.episode.namespace, behavior_policy_version=version,
        )
        owner = state.begin_rollout(history, restart=state.needs_restart)
        try:
            while not history.full:
                episode = self.episode
                effective, reward = episode.advance(state.models, advance_d12)
                terminal = bool(effective.authoritative_result.terminal_historical_payload)
                boundary = next_episode(episode) if terminal else nullcontext(episode)
                with boundary as successor:
                    if terminal:
                        if successor.namespace in self._used_namespaces:
                            raise ValueError("A fresh execution domain requires a distinct source namespace")
                        generations = successor.current.observation.actual.canonical_identity.transition_generations
                        if any(generation != -1 for generation in generations):
                            raise ValueError("Episode replacement requires an unstepped initial decision")
                        self._used_namespaces.add(successor.namespace)
                    else:
                        successor.current = episode.lift(episode.bridge.capture_learning_bundle())
                    committed = owner.append(effective=effective, reward=reward, next_decision=successor.current,
                                             next_source_namespace=successor.namespace)
                    self.episode = successor
                    if on_append is not None:
                        on_append(committed)
        except BaseException:
            state.guard.mark_update_failed()
            raise
        if before_review is not None:
            before_review()
        started = perf_counter()
        transaction = state.update(repository_head=self.repository_head, update_id=version)
        self.reviewed_update_seconds = perf_counter() - started
        return transaction

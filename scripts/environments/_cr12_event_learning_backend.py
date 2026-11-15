"""Private CR12 L2 composition of the original on-policy route and L1 seal.

Imports are inert. Only the admitted caller constructs a fresh model set and
one route; terminal transport, sampling, collectors and transfer remain owned
by their canonical implementations. JSON is diagnostic, never a restore format.
"""
from __future__ import annotations

from collections import Counter
from contextlib import ExitStack
from dataclasses import asdict, dataclass
import copy
import hashlib
import json
import random

from _cr12_event_policy_bridge import _plain, _identity, _publication, _history
from _cr12_learning_l2_profile import PROFILE_NAME, FORMAL_SEED, T_MAX


@dataclass(frozen=True)
class FreshLearningModelsV1:
    actors: tuple
    critic: object
    value_normalizer: object
    manifest: dict


def build_readonly_valuenorm(*, device):
    """Preserve installed HARL parameter registration across an actual copy.

    HARL constructs ``nn.Parameter(...).to(device)``. A device-changing
    Tensor.to returns a Tensor, so assigning it never registers that parameter.
    Construct on CPU (no copy), then move the registered module and its explicit
    input-conversion descriptor together. No statistic or algorithm is changed.
    """
    import torch
    from harl.common.valuenorm import ValueNorm
    target = torch.device(device)
    value_normalizer = ValueNorm(1, device=torch.device('cpu'))
    value_normalizer.to(device=target, dtype=torch.float32)
    value_normalizer.tpdv = dict(dtype=torch.float32, device=target)
    value_normalizer.eval()
    return value_normalizer


def build_fresh_learning_models(*, profile, scale_contract, device, purpose='formal', profile_name=PROFILE_NAME):
    import gymnasium as gym
    import numpy as np
    import torch
    from harl.algorithms.actors.happo import HAPPO
    from harl.algorithms.critics.v_critic import VCritic
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_schema_contract_v2 import (
        build_assignment_event_profile_schema_v2_descriptor)
    target = torch.device(device)
    if purpose == 'formal':
        if target != torch.device('cuda:0'):
            raise ValueError('Formal L2 collection requires the admitted cuda:0 runtime')
        seed = FORMAL_SEED
    elif purpose == 'shared_native' and target == torch.device('cpu'):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12SharedLearningProfileV1, SHARED_SEED
        if type(profile) is not Cr12SharedLearningProfileV1:
            raise ValueError('CPU native learning requires the explicit shared profile')
        seed = SHARED_SEED
    elif purpose == 'cpu_test' and target == torch.device('cpu'):
        seed = 12345
    else:
        raise ValueError('Only fixed formal or explicit CPU-test construction is permitted')
    schema = build_assignment_event_profile_schema_v2_descriptor(scale_contract=scale_contract)
    profile.validate_schema(schema)
    random.seed(seed)
    np.random.seed(seed)
    torch.random.default_generator.manual_seed(seed)
    if target.type == 'cuda':
        torch.cuda.manual_seed_all(seed)
    args = profile.model_args()
    actors = tuple(HAPPO(copy.deepcopy(args),
        gym.spaces.Box(-np.inf, np.inf, shape=(145,), dtype=np.float32),
        gym.spaces.Discrete(5), device=target) for _ in range(2))
    critic = VCritic(copy.deepcopy(args),
        gym.spaces.Box(-np.inf, np.inf, shape=(143,), dtype=np.float32), device=target)
    value_normalizer = build_readonly_valuenorm(device=target)
    for actor in actors:
        actor.prep_rollout()
    critic.prep_rollout()
    value_normalizer.eval()
    actual = profile.validate_live_models(actors=actors, critic=critic,
        live_value_normalizer=value_normalizer)
    manifest = dict(profile=profile_name, purpose=purpose, seed=seed, seedings=1, rng_seedings=1,
        model_initializations=1, device=str(target), schema=_plain(schema),
        model_args=args, actual=actual, actors=[dict(
            parameter_count=int(sum(p.numel() for p in actor.actor.parameters())),
            linear_layers=[[int(m.in_features), int(m.out_features)] for m in actor.actor.modules()
                           if isinstance(m, torch.nn.Linear)]) for actor in actors],
        critic=dict(parameter_count=int(sum(p.numel() for p in critic.critic.parameters())),
            linear_layers=[[int(m.in_features), int(m.out_features)] for m in critic.critic.modules()
                           if isinstance(m, torch.nn.Linear)]),
        value_normalizer=dict(type='ValueNorm(1)', read_only=True,
            construction='registered CPU module moved to target; tpdv follows target',
            state_keys=sorted(value_normalizer.state_dict())), checkpoint=None)
    return FreshLearningModelsV1(actors, critic, value_normalizer, manifest)


class LearningOperationGuard(ExitStack):
    """Fatal scoped traps, plus actual model-forward counters; no math changes."""
    def __init__(self, models):
        super().__init__()
        self.models = models
        self.counts = Counter()
        self.forwards = [0, 0, 0]

    def forbidden(self, name):
        def fail(*args, **kwargs):
            self.counts[name] += 1
            raise RuntimeError('L2 forbidden operation: ' + name)
        return fail

    def __enter__(self):
        super().__enter__()
        from unittest.mock import patch
        import torch
        from harl.common.valuenorm import ValueNorm
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_learned_route import EventDormantLearnedPolicyRouteV2
        for owner, name in (
            (torch.Tensor, 'backward'), (torch.autograd, 'backward'),
            (torch.optim.Adam, 'step'), (ValueNorm, 'update'),
            (EventOnPolicyCriticBufferEPV2, 'compute_event_returns'),
            (EventOnPolicyCriticBufferEPV2, 'compute_returns'),
            (EventOnPolicyCriticBufferEPV2, 'after_update'),
            (EventDormantLearnedPolicyRouteV2, 'finish_rollout'),
            (EventDormantLearnedPolicyRouteV2, 'acquire_reviewed_update_permit_v1'),
            (torch, 'save'), (torch, 'load')):
            label = getattr(owner, '__name__', type(owner).__name__) + '.' + name
            self.counts[label] = 0
            self.enter_context(patch.object(owner, name, self.forbidden(label)))
        modules = [a.actor for a in self.models.actors] + [self.models.critic.critic]
        for index, module in enumerate(modules):
            def observed(_module, _args, _output, i=index):
                self.forwards[i] += 1
            handle = module.register_forward_hook(observed)
            self.callback(handle.remove)
        return self

    def snapshot(self):
        return dict(forbidden_operation_counts=dict(self.counts),
            actual_actor_forward_calls=self.forwards[:2], actual_critic_forward_calls=self.forwards[2],
            no_forbidden_operations=not any(self.counts.values()),
            backward_calls=sum(n for k, n in self.counts.items() if k.endswith('.backward')),
            optimizer_steps=self.counts['Adam.step'], valuenorm_updates=self.counts['ValueNorm.update'],
            returns_calls=sum(n for k, n in self.counts.items() if k.endswith(('compute_event_returns', 'compute_returns'))),
            finish_rollout_calls=self.counts['EventDormantLearnedPolicyRouteV2.finish_rollout'],
            checkpoint_calls=self.counts['torch.save'] + self.counts['torch.load'],
            execution_permit_calls=self.counts['EventDormantLearnedPolicyRouteV2.acquire_reviewed_update_permit_v1'])


class Cr12LearningCollectionV1:
    """One Host/domain, one fresh policy, two episodes, one exact transfer."""
    profile_name = PROFILE_NAME
    max_transitions = T_MAX
    required_episodes = 2
    phase_label = 'L2'

    def __init__(self, *, host, facade, trace_sink=None, recorder=None, purpose='formal'):
        import gymnasium as gym
        import numpy as np
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_rollout_seal import (
            Cr12LearningBackendV1, Cr12CommittedPrefixJournalV1)
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_learned_route import (
            _compose_dormant_event_learned_policy_route_v2)
        if host.case != self.profile_name or host.learning_profile is None:
            raise ValueError(self.phase_label + ' requires its explicit learning-only Host profile')
        if facade.domain_identity is not host.domain.current_read_port.domain_identity:
            raise ValueError('Host and facade must share the original retained domain')
        profile = host.learning_profile
        if (profile.collector_capacity, profile.process_transition_limit, profile.episode_count) != (
                self.max_transitions, self.max_transitions, self.required_episodes):
            raise ValueError(self.phase_label + ' capacity/process bound/episode count differs')
        if trace_sink is not None and not callable(trace_sink):
            raise TypeError('trace_sink must be callable')
        self.host, self.facade, self.profile = host, facade, profile
        self.trace_sink, self.recorder, self.purpose = trace_sink, recorder, purpose
        self.source_kind = 'cr12_runtime' if purpose == 'formal' else 'cpu_synthetic'
        self.models = build_fresh_learning_models(profile=profile, scale_contract=host.scale,
            device=host.device, purpose=purpose, profile_name=self.profile_name)
        self.guard = LearningOperationGuard(self.models)
        self.counts = Counter()
        self.terminal_history = []
        self.resource_snapshots = []
        self.certificate = self.preflight = None
        self.backend = Cr12LearningBackendV1(profile=profile, reward_ledger=host.reward_ledger)
        args = dict(profile.model_args(), **profile.train_args(self.max_transitions), **profile.algo_args())
        buffer = EventOnPolicyCriticBufferEPV2(args,
            gym.spaces.Box(-np.inf, np.inf, shape=(143,), dtype=np.float32), device=host.device)
        self.route = _compose_dormant_event_learned_policy_route_v2(
            episode_length=self.max_transitions, actors=self.models.actors, critic=self.models.critic,
            critic_buffer=buffer, admitted_reset=facade.reset,
            current_decision_supplier=self.capture_current, current_decision_validator=self.validate_current,
            capture_i42_decision=facade.capture_proposal_decision,
            step_i42_proposals=self.step_proposals, action_builder=host.bind_effective_assignment,
            actor_trainer=self.guard.forbidden('actor_trainer'),
            critic_trainer=self.guard.forbidden('critic_trainer'), actor_rnn_shape=(1, 256),
            value_normalizer=self.models.value_normalizer, call_observer=self.observe,
            enable_prefix_transfer=True, harl_step_validator=self.backend.validate_harl_step)
        self.journal = Cr12CommittedPrefixJournalV1(route=self.route, backend=self.backend,
            boundary_supplier=self.boundary, counters_supplier=self.counters)

    def emit(self, event):
        if self.trace_sink is not None:
            self.trace_sink(_plain(event))

    def capture_current(self):
        import torch
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_policy_evidence import (
            capture_event_policy_physical_problem_evidence_v2, capture_current_event_policy_evidence_snapshot_v2)
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_policy_decision import seal_current_event_policy_decision_bundle_v2
        # Also legal after the second terminal: this is the retained T+1 state,
        # not permission to sample again. Host validates OPEN and prior ACK.
        self.host.validate_learning_decision_boundary()
        physical = capture_event_policy_physical_problem_evidence_v2(
            assignment_problem=self.host.assignment_problem(),
            episode_progress_steps=torch.tensor([self.host.episode_steps], dtype=torch.int64, device=self.host.device),
            scale_contract=self.host.scale,
            physical_problem_source='CR12 ' + self.phase_label + ' Host actual continuous guarded physical state')
        evidence = capture_current_event_policy_evidence_snapshot_v2(
            current_publication=self.host.domain.current_read_port.read_current(),
            current_open_window_view=self.host.domain.interstep_fence_read_port.read(),
            physical_evidence=physical, scale_contract=self.host.scale)
        return seal_current_event_policy_decision_bundle_v2(evidence_snapshot=evidence)

    def validate_current(self, bundle):
        self.host.validate_learning_decision_boundary()
        bundle.evidence_snapshot.validate_current(
            current_publication=self.host.domain.current_read_port.read_current(),
            current_open_window_view=self.host.domain.interstep_fence_read_port.read())
        bundle.validate_evidence_snapshot(bundle.evidence_snapshot)

    def step_proposals(self, discrete_actions, *, decision, layout=None, action_builder=None):
        import torch
        if (layout != 'env_agent_action' or type(discrete_actions) is not torch.Tensor
                or tuple(discrete_actions.shape) != (1, 2, 1)
                or discrete_actions.dtype != torch.float32
                or discrete_actions.device != torch.device(self.host.device)
                or not bool(torch.isfinite(discrete_actions).all())
                or not bool((discrete_actions == discrete_actions.round()).all())
                or not bool(((discrete_actions >= 0) & (discrete_actions <= 4)).all())):
            raise ValueError('Canonical CR12 learning callback requires runner [E,M,1] raw actions')
        raw = discrete_actions[..., 0].to(torch.int64)
        decoded = torch.where(raw == 4, torch.full_like(raw, -1), raw)
        return self.facade.resolve_and_step_proposals(raw_action_ids=raw, decoded_proposal=decoded,
            decision=decision, action_builder=action_builder)

    def observe(self, stage, value):
        self.counts[stage] += 1
        if stage != 'I3a_actor_collection':
            return
        bundle = value.decision_bundle
        dvm = bundle.decision_valid_mask[..., 0]
        self.counts['policy_rows'] += int(dvm.sum())
        self.counts['forced_rows'] += int(dvm.numel() - dvm.sum())
        self.counts['no_claim_policy_rows'] += int(((value.action_ids[..., 0] == 4) & dvm.bool()).sum())
        obs = bundle.evidence_snapshot.actor_obs
        self.emit(dict(event='proposal_before_physics', slot=len(self.journal.entries),
            identity=_identity(bundle), publication=_publication(self.facade.read_current()),
            raw_action=value.action_ids, behavior_logprob=value.action_logprobs,
            available_actions=bundle.available_actions_bool, dvm=bundle.decision_valid_mask,
            row_kind=bundle.row_kind, proposal_present=value.policy_proposal_present_mask,
            actor_input_digest=hashlib.sha256(json.dumps(_plain(obs), separators=(',', ':')).encode()).hexdigest(),
            policy_row_inputs=[dict(robot_id=r, observation=obs[0, r]) for r in (0, 1) if bool(dvm[0, r])],
            execution_before=self.host.policy_execution_snapshot()))

    def boundary(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_rollout_seal import Cr12SealBoundaryEvidenceV1
        actual = self.host.learning_resource_snapshot()
        names = ('run_instance_id', 'domain_identity', 'current_publication_identity',
            'active_requests', 'live_bindings', 'pending_receipts', 'pending_terminal_artifacts',
            'cameras_off', 'resources_healthy')
        evidence = Cr12SealBoundaryEvidenceV1(source_kind=self.source_kind,
            **{key: actual[key] for key in names},
            poisoned=actual['poisoned'] or self.route.poisoned or self.route.collector._poisoned
                     or self.host.reward_ledger.poisoned)
        diagnostic = dict(actual)
        diagnostic.update(route_poisoned=self.route.poisoned,
                          collector_poisoned=self.route.collector._poisoned)
        for key in ('domain_identity', 'current_publication_identity'):
            diagnostic[key] = hex(id(actual[key]))
        self.resource_snapshots.append(_plain(diagnostic))
        return evidence

    def counters(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningCounterEvidenceV1
        actual = self.host.learning_counters()
        return Cr12LearningCounterEvidenceV1(**{key: actual[key] for key in (
            'admitted_resets', 'logical_rebuilds', 'business_transitions',
            'business_physics_ticks', 'setup_physics_ticks')},
            collector_consumptions=self.route.collector.consumption_count,
            storage_imports=self.route.collector.imported_slot_count)

    def record_commit(self, receipt):
        entry = self.journal.entries[-1]
        reward, batch, slot = entry.reward_receipt, entry.event_batch, receipt.transition_slot
        histories = [_history(row) for row in receipt.facade_result.terminal_historical_payload]
        self.terminal_history.extend(histories)
        record = dict(event='canonical_slot_committed', slot=slot, tensor_digest=entry.tensor_digest,
            run_instance_id=reward.run_instance_id, domain_identity=hex(id(self.host.domain.current_read_port.domain_identity)),
            current=_identity(receipt.decision_bundle), next=_identity(receipt.next_decision_bundle),
            raw_action=receipt.proposal_envelope.action_ids,
            behavior_logprob=receipt.proposal_envelope.action_logprobs,
            dvm=receipt.proposal_envelope.decision_valid_mask,
            active=[s.active_masks[slot] for s in self.route.actor_storages],
            effective=receipt.facade_result.admitted_effective_assignment,
            reward=dict(transition_key=reward.transition_key, delta_completion=reward.delta_completion,
                owners=reward.completed_task_owners, team=reward.rewards,
                physics_step_before=reward.physics_step_before, physics_step_after=reward.physics_step_after,
                delta_seconds=reward.delta_seconds, facts_consume_token=reward.facts_consume_token,
                authority_receipt_id=reward.authority_receipt_id),
            critic_value=self.route.critic_buffer.value_preds[slot], done=receipt.harl_step_result[3],
            termination_reason=batch.termination_reason, terminal_history=histories,
            collector_consumptions=self.route.collector.consumption_count,
            execution_after=self.host.policy_execution_snapshot())
        self.emit(record)
        for row in histories:
            if (not row['terminated'] or row['truncated'] or row['completion_count'] != [2, 2]
                    or row['coverage_after_transition'] != [True] * 4):
                raise RuntimeError(self.phase_label + '_BUSINESS_INCOMPLETE: legal terminal lacks four real completions; no outcome retry')

    def run(self):
        with self.guard:
            try:
                self.route.reset()
                self.emit(dict(event='learning_initialized', models=self.models.manifest,
                    profile=self.profile.to_metadata(), initial_identity=_identity(self.route.current_decision_bundle)))
                while not self.host.finished:
                    if len(self.journal.entries) >= self.max_transitions:
                        raise RuntimeError(self.phase_label + ' process transition budget reached before declared episodes completed')
                    self.record_commit(self.journal.collect_step())
                if (len(self.terminal_history) != self.required_episodes
                        or self.host.completed_episode_count != self.required_episodes):
                    raise RuntimeError(self.phase_label + ' requires all declared terminal history/ACK boundaries')
                before = self.host.learning_counters()
                forward_before = tuple(self.guard.forwards)
                self.certificate = self.journal.seal_completed_prefix()
                self.preflight = self.certificate.preflight_reviewed_update(
                    actors=self.models.actors, critic=self.models.critic,
                    live_value_normalizer=self.models.value_normalizer,
                    algo_args=dict(train=self.profile.train_args(self.certificate.effective_length),
                                   algo=self.profile.algo_args()))
                if self.host.learning_counters() != before or tuple(self.guard.forwards) != forward_before:
                    raise RuntimeError('Read-only seal/preflight advanced physical state or model forwards')
                result = self.result()
                self.emit(dict(event='exact_prefix_sealed_readonly_preflight', result=result))
                return result
            except Exception as exc:
                failure = dict(error=str(exc), committed_slots=len(self.journal.entries),
                    collector_consumptions=self.route.collector.consumption_count,
                    reward_receipts=len(self.host.reward_ledger.receipts), route_poisoned=self.route.poisoned,
                    journal_state=self.journal.state, guard=self.guard.snapshot(),
                    terminal_history=self.terminal_history)
                self.emit(dict(event='learning_failed_closed', **failure))
                if self.recorder is not None:
                    self.recorder.result['learning_failure'] = failure
                    self.recorder.save()
                raise

    def result(self):
        cert, preflight = self.certificate, self.preflight
        return dict(terminal_history=self.terminal_history, models=self.models.manifest,
            collection_stats=dict(effective_length=cert.effective_length,
                completed_episodes=cert.completed_episodes,
                collector_consumptions=self.route.collector.consumption_count,
                storage_imports=cert.target_route.collector.imported_slot_count,
                target_collector_consumptions=cert.target_route.collector.consumption_count,
                actual_i3_calls=self.counts['I3a_actor_collection'], stages=dict(self.counts),
                terminal_keys=_plain(self.route.collector.consumed_terminal_keys),
                target_terminal_keys=_plain(cert.target_route.collector.consumed_terminal_keys),
                critic_state_slots=int(cert.target_route.critic_buffer.share_obs.shape[0]),
                actor_state_slots=[int(s.obs.shape[0]) for s in cert.target_route.actor_storages]),
            seal=dict(status='SEALED_READY', source_kind=cert.source_kind,
                effective_length=cert.effective_length, completed_episodes=cert.completed_episodes,
                source_state=cert.source_route.prefix_ownership_state,
                target_state=cert.target_route.prefix_ownership_state,
                numeric_equivalence_pass=True,
                profile_fingerprint=cert.profile_fingerprint, learning_state_digest=cert.learning_state_digest,
                slots=[dict(slot=e.receipt.transition_slot, tensor_digest=e.tensor_digest,
                            reward_transition_key=e.reward_receipt.transition_key) for e in cert.entries],
                resource_snapshots=copy.deepcopy(self.resource_snapshots),
                disk_rehydration_supported=False, in_memory_identity_expires_on_process_exit=True),
            preflight=dict(status='PASS', checks=list(preflight.checks),
                deferred=list(preflight.deferred_checks), terminal_keys=preflight.terminal_keys,
                actor_partition_count=preflight.actor_partition_count,
                critic_partition_count=preflight.critic_partition_count,
                execution_permit_requested=False, execution_permit_granted=False),
            counters=dict(asdict(cert.counter_evidence), host=self.host.learning_counters()),
            guard=dict(self.guard.snapshot(), formal_returns_computed=False,
                weights_unchanged=True, optimizer_unchanged=True, valuenorm_unchanged=True,
                frozen_state_evidence='L1 precollection digest equals seal and live read-only preflight digest',
                source_returns_flag=self.route.critic_buffer._event_returns_computed,
                target_returns_flag=cert.target_route.critic_buffer._event_returns_computed,
                learning_quality='NOT_EVALUATED', optimization='NOT_RUN'))


def collect_learning_episodes(*, host, facade, trace_sink=None, recorder=None):
    return Cr12LearningCollectionV1(host=host, facade=facade,
        trace_sink=trace_sink, recorder=recorder).run()

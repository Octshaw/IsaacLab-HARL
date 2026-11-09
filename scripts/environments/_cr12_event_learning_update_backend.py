"""Private CR12 L3 composition and observation of one canonical update.

No learner mathematics lives here. Collection is the L2 implementation with
the explicit L3 bounds; returns, plans, mutations and rollover are owned by the
reviewed real adapter. All added wrappers delegate once and observe outputs.
"""
from __future__ import annotations

from collections import Counter
from contextlib import ExitStack
from dataclasses import asdict, fields, is_dataclass
from collections.abc import Mapping
from enum import Enum
import copy
import hashlib
import math
from pathlib import Path

from _cr12_event_learning_backend import Cr12LearningCollectionV1
from _cr12_event_policy_bridge import _plain as _policy_plain

PROFILE_NAME = 'cr12_partitioned_m2n4_learning_l3_v1'
ROOT = Path(__file__).resolve().parents[2]


def _plain(value):
    """Reviewed evidence adds dataclasses/enums to the older policy trace DTOs."""
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: _plain(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Enum):
        return _plain(value.value)
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    return _policy_plain(value)


def _failure_plain(value):
    """Keep nonfinite failure facts readable in strict JSON; never admit them."""
    value = _plain(value)
    if isinstance(value, dict):
        return {key: _failure_plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_failure_plain(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {'nonfinite': 'NaN' if math.isnan(value) else ('+Infinity' if value > 0 else '-Infinity')}
    return value


class Cr12LearningUpdateError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Cr12LearningUpdateError(message)


def tensor_statistics(value):
    import torch
    data = value.detach().to(dtype=torch.float64).reshape(-1)
    finite = bool(torch.isfinite(data).all())
    return dict(count=data.numel(), finite=finite,
        minimum=float(data.min()) if data.numel() and finite else None,
        maximum=float(data.max()) if data.numel() and finite else None,
        mean=float(data.mean()) if data.numel() and finite else None,
        variance=float(data.var(unbiased=False)) if data.numel() and finite else None,
        l2=float(torch.linalg.vector_norm(data)) if finite else None,
        nonzero=int(torch.count_nonzero(data)))


class Cr12L3CollectionV1(Cr12LearningCollectionV1):
    profile_name = PROFILE_NAME
    max_transitions = 2048
    required_episodes = 8
    phase_label = 'L3'


def validate_training_data(certificate):
    """Read the actual sealed tensors/receipts; never reconstruct a rollout."""
    import torch
    cert = certificate
    route, entries, profile = cert.target_route, cert.entries, cert.profile
    T = cert.effective_length
    require((profile.episode_count, profile.collector_capacity, profile.process_transition_limit)
            == (8, 2048, 2048), 'L3_DATA_PROFILE: explicit K8/T2048 required')
    require(cert.completed_episodes == 8 and 0 < T <= 2048 and len(entries) == T,
            'L3_DATA_EPISODES: all K8 complete slots required; no extra episodes')
    require(cert.source_route.prefix_ownership_state == 'SEALED_TRANSFERRED'
            and route.prefix_ownership_state == 'SEALED_READY', 'L3_DATA_OWNER: fresh exact target required')
    require(not route.poisoned and not route.collector._poisoned, 'L3_DATA_POISON')
    buffer = route.critic_buffer
    require(buffer.share_obs.shape[0] == T + 1 and bool(buffer._event_slot_written.all())
            and not buffer._event_returns_computed, 'L3_DATA_CRITIC_SLOTS')
    for name in ('rewards', 'value_preds', 'share_obs', 'timeout_bootstrap_value_preds'):
        require(bool(torch.isfinite(getattr(buffer, name)).all()), 'L3_DATA_NONFINITE: ' + name)
    require(not bool(buffer.timeout_bootstrap_masks.any()), 'L3_DATA_TERMINAL: no timeout bootstrap in complete K8')
    require(cert.counter_evidence.business_transitions == T
            and cert.counter_evidence.business_physics_ticks == 12 * T
            and cert.counter_evidence.admitted_resets == 1
            and cert.counter_evidence.logical_rebuilds == 8
            and cert.counter_evidence.collector_consumptions == T
            and cert.counter_evidence.storage_imports == T,
            'L3_DATA_COUNTS: real physics/consume/import must remain distinct')
    episodes = {i: dict(episode_generation=i, transitions=0, completions=0,
        physics_ticks=0, reward_sum=0., exact_reward_sum=0., terminal_count=0,
        released_tasks=0, new_failed_pairs=0, robot_unavailable_events=0) for i in range(8)}
    completion_keys = set()
    terminal_keys = []
    for slot, entry in enumerate(entries):
        receipt, reward = entry.receipt, entry.reward_receipt
        require(receipt.transition_slot == slot, 'L3_DATA_SLOT: missing/duplicate/noncontiguous slot')
        if slot:
            require(entries[slot-1].receipt.next_decision_bundle is receipt.decision_bundle,
                    'L3_DATA_IDENTITY: current/next chain')
        ep = reward.episode_generation
        require(ep in episodes, 'L3_DATA_EPISODE_IDENTITY')
        row = episodes[ep]
        row['transitions'] += 1
        row['completions'] += reward.delta_completion
        row['physics_ticks'] += reward.physics_step_after - reward.physics_step_before
        row['reward_sum'] += float(reward.rewards[0, 0, 0])
        row['exact_reward_sum'] += reward.delta_completion - .004 * reward.delta_seconds
        row['released_tasks'] += int(reward.result.released_tasks.sum())
        row['new_failed_pairs'] += int(reward.result.new_failed_pairs.sum())
        row['robot_unavailable_events'] += sum(
            event.event_type.value == 'robot_became_unavailable' for event in reward.result.lifecycle_events)
        require(torch.equal(reward.rewards[:, 0], reward.rewards[:, 1])
                and torch.equal(buffer.rewards[slot], reward.rewards[:, 0]), 'L3_DATA_TEAM_REWARD')
        expected = torch.full_like(reward.rewards, reward.delta_completion - .004 * reward.delta_seconds)
        require(torch.equal(expected, reward.rewards) and reward.delta_seconds == .1,
                'L3_DATA_REWARD_FORMULA')
        for task, owner in reward.completed_task_owners:
            key = (ep, task)
            require(key not in completion_keys and task // 2 == owner,
                    'L3_DATA_COMPLETION: duplicate or wrong owner')
            completion_keys.add(key)
        history = receipt.facade_result.terminal_historical_payload
        if history:
            require(len(history) == 1 and history[0].termination_reason == 1
                    and history[0].completion_count.tolist() == [2, 2]
                    and bool(history[0].coverage_after_transition.all()), 'L3_DATA_TERMINAL')
            row['terminal_count'] += 1
            terminal_keys.append(reward.transition_key)
    require(len(completion_keys) == 32 and all(r['completions'] == 4 and r['terminal_count'] == 1
            and r['transitions'] <= 420 for r in episodes.values()), 'L3_DATA_K8_COMPLETIONS')
    require(tuple(terminal_keys) == tuple(route.collector.consumed_terminal_keys), 'L3_DATA_TERMINAL_KEYS')
    actor_rows = []
    policy_rows = []
    for actor_id, storage in enumerate(route.actor_storages):
        require(storage.next_action_slot == T and storage.obs.shape[0] == T+1, 'L3_DATA_ACTOR_SLOTS')
        dvm = storage.decision_valid_masks[:-1].reshape(T).bool()
        active = storage.active_masks[:-1].reshape(T).bool()
        valid = dvm & active
        raw = storage.action_ids.reshape(T).long()
        available = storage.available_actions[:-1].reshape(T, 5).bool()
        logprob = storage.action_logprobs.reshape(T)
        require(bool(torch.isfinite(logprob[valid]).all()) and bool((logprob[valid] <= 0).all()),
                'L3_DATA_LOGPROB: actual behavior must be finite on policy rows')
        require(bool(((raw[valid] >= 0) & (raw[valid] < 5)).all())
                and bool(available[valid].gather(1, raw[valid, None]).all()), 'L3_DATA_ACTION_MASK')
        task = valid & (raw < 4)
        multiple = valid & (available[:, :4].sum(1) >= 2)
        counts = dict(actor_id=actor_id, active_dvm_rows=int(valid.sum()),
            task_proposals=int(task.sum()), multiple_task_candidates=int(multiple.sum()),
            no_claim=int((valid & (raw == 4)).sum()), forced_rows=int((~dvm).sum()),
            raw_support={str(a): int((valid & (raw == a)).sum()) for a in range(5)},
            behavior_logprob=tensor_statistics(logprob[valid]),
            sampled_action_probability=tensor_statistics(logprob[valid].exp()))
        require(counts['active_dvm_rows'] >= 16 and counts['task_proposals'] >= 8
                and counts['multiple_task_candidates'] >= 4,
                'L3_DATA_MINIMUM: insufficient engineering sample counts; no resampling')
        actor_rows.append(counts)
        for slot in valid.nonzero().flatten().tolist():
            env = entries[slot].receipt.proposal_envelope
            require(int(env.action_ids[0, actor_id, 0]) == int(raw[slot])
                    and torch.equal(env.action_logprobs[0, actor_id, 0], logprob[slot]),
                    'L3_DATA_BEHAVIOR: original envelope/storage disagreement')
            policy_rows.append(dict(actor_id=actor_id, slot=slot,
                episode_generation=entries[slot].reward_receipt.episode_generation,
                raw_action=int(raw[slot]), behavior_logprob=float(logprob[slot]),
                probability=float(logprob[slot].exp()), available_mask=available[slot].tolist(),
                effective_assignment=int(entries[slot].receipt.facade_result.admitted_effective_assignment[0, actor_id])))
    return dict(status='PASS', effective_length=T, completed_episodes=8, per_actor=actor_rows,
        episodes=list(episodes.values()), policy_rows=policy_rows,
        source_state=cert.source_route.prefix_ownership_state, target_state_before_update=route.prefix_ownership_state,
        frozen_collection_digest=cert.learning_state_digest, real_permit_count=0, real_permit_consumed=False,
        checks=dict(k8_complete=True, actor_and_critic_slots=True, original_behavior=True,
            active_dvm_minimum=True, real_task_minimum=True, multiple_candidate_minimum=True,
            reward_completion_once=True, team_reward_equal=True, terminal_alignment=True,
            contiguous_identity=True, real_counts=True, finite_reward_value=True))


def verify_source_authority(authority):
    for key in ('repo_source_hashes', 'installed_harl_source_hashes'):
        require(bool(authority.get(key)), 'L3 source authority missing ' + key)
        for name, expected in authority[key].items():
            path = Path(name)
            if not path.is_absolute():
                path = ROOT / path
            require(hashlib.sha256(path.read_bytes()).hexdigest() == expected.lower(),
                    'L3 frozen source changed: ' + name)


def optimizer_summary(module, optimizer):
    import torch
    params = list(module.parameters())
    owned = [p for group in optimizer.param_groups for p in group['params']]
    require(len(owned) == len(params) and len({id(p) for p in owned}) == len(params)
            and {id(p) for p in owned} == {id(p) for p in params}, 'L3 optimizer parameter ownership')
    states = []
    for index, parameter in enumerate(params):
        state = optimizer.state.get(parameter, {})
        states.append(dict(parameter_index=index, populated=bool(state),
            step=float(state['step']) if 'step' in state else 0.,
            moments={key: tensor_statistics(value) for key, value in state.items()
                     if isinstance(value, torch.Tensor) and key != 'step'}))
    return dict(parameter_count=len(params), state_count=len(optimizer.state),
        param_groups=[{k: _plain(v) for k, v in g.items() if k != 'params'} for g in optimizer.param_groups],
        states=states)


class UpdateNumericalAudit(ExitStack):
    """Observes the original calls; persists mutation boundaries and scalar audits."""
    def __init__(self, collection, state, persist, authority):
        super().__init__()
        self.collection, self.state, self.persist, self.authority = collection, state, persist, authority
        self.models = collection.models
        self.storages = tuple(collection.certificate.target_route.actor_storages)
        self.modules = [a.actor for a in self.models.actors] + [self.models.critic.critic]
        self.optimizers = [a.actor_optimizer for a in self.models.actors] + [self.models.critic.critic_optimizer]
        self.parameters_before = [[p.detach().clone() for p in m.parameters()] for m in self.modules]
        self.adam_before = [optimizer_summary(m, o) for m, o in zip(self.modules, self.optimizers)]
        self.counts = Counter(backward=0, actor0_steps=0, actor1_steps=0, critic_steps=0,
            valuenorm_updates=0, event_returns=0, critic_rollover=0, checkpoint=0, finish_rollout=0, stock_returns=0)
        self.evaluations, self.factors, self.vn_updates = [], [], []
        self.factor_calls = Counter()
        self.plan = None
        self.pre_mutation_statistics = None

    def failure_snapshot(self):
        """Compact partial state, without restoring, serializing weights or retrying."""
        import torch
        components = []
        for index, (module, optimizer) in enumerate(zip(self.modules, self.optimizers)):
            delta = torch.cat([(p.detach()-old).reshape(-1)
                              for p, old in zip(module.parameters(), self.parameters_before[index])])
            gradients = [p.grad.detach().reshape(-1) for p in module.parameters() if p.grad is not None]
            components.append(dict(component=('actor0', 'actor1', 'critic')[index],
                parameter_delta=tensor_statistics(delta),
                parameters=tensor_statistics(torch.cat([p.detach().reshape(-1) for p in module.parameters()])),
                gradients=tensor_statistics(torch.cat(gradients)) if gradients else None,
                adam=optimizer_summary(module, optimizer)))
        return dict(components=components, actual_counts=dict(self.counts),
            valuenorm_state=_plain(self.models.value_normalizer.state_dict()),
            valuenorm_updates=self.vn_updates, actor_evaluations=self.evaluations,
            factor_statistics=self.factors, immutable_plan=_plain(self.plan))

    def forbid(self, label):
        def rejected(*args, **kwargs):
            self.counts[label] += 1
            raise Cr12LearningUpdateError('L3 forbidden operation: ' + label)
        return rejected

    def __enter__(self):
        super().__enter__()
        import torch
        from unittest.mock import patch
        from harl.common.valuenorm import ValueNorm
        from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_training_actor_mutation as actor_math
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_learned_route import EventDormantLearnedPolicyRouteV2
        for owner, name, label in ((torch, 'save', 'checkpoint'), (torch, 'load', 'checkpoint'),
                (EventDormantLearnedPolicyRouteV2, 'finish_rollout', 'finish_rollout'),
                (EventOnPolicyCriticBufferEPV2, 'compute_returns', 'stock_returns')):
            self.enter_context(patch.object(owner, name, self.forbid(label)))
        original_backward = torch.autograd.backward
        def backward(*args, **kwargs):
            require(self.plan is not None, 'L3 backward before immutable pre-mutation plan')
            result = original_backward(*args, **kwargs)
            self.counts['backward'] += 1
            return result
        self.enter_context(patch.object(torch.autograd, 'backward', backward))
        original_acquire = EventDormantLearnedPolicyRouteV2.acquire_reviewed_update_permit_v1
        def acquire(route, **kwargs):
            require(route is self.collection.certificate.target_route and kwargs.get('dry_run') is False
                    and self.state['update']['real_permit_count'] == 0, 'L3 duplicate/foreign/mock real permit')
            result = original_acquire(route, **kwargs)
            self.state['update']['real_permit_count'] = 1
            self.state['admission']['real_permit_count'] = 1
            self.persist('l3_real_permit_acquired', {})
            return result
        self.enter_context(patch.object(EventDormantLearnedPolicyRouteV2, 'acquire_reviewed_update_permit_v1', acquire))
        original_consume = EventDormantLearnedPolicyRouteV2.consume_reviewed_update_permit_v1
        def consume(route, permit):
            require(route is self.collection.certificate.target_route
                    and self.state['update']['transaction_count'] == 0, 'L3 duplicate transaction entry')
            result = original_consume(route, permit)
            self.state['update']['transaction_count'] = 1
            self.state['admission']['real_permit_consumed'] = True
            self.persist('l3_real_permit_consumed', {})
            return result
        self.enter_context(patch.object(EventDormantLearnedPolicyRouteV2, 'consume_reviewed_update_permit_v1', consume))
        original_step = torch.optim.Adam.step
        def step(optimizer, *args, **kwargs):
            require(self.plan is not None and any(optimizer is o for o in self.optimizers),
                    'L3 unauthorized optimizer')
            index = next(i for i, o in enumerate(self.optimizers) if o is optimizer)
            label = ('actor0_steps', 'actor1_steps', 'critic_steps')[index]
            expected = (dict(self.plan['expected_actor_optimizer_step'])[index] if index < 2
                        else self.plan['expected_critic_optimizer_step'])
            require(self.counts[label] < expected, 'L3 optimizer exceeded immutable plan')
            self.state['update'].update(mutation_started=True, failure_stage=label)
            self.persist('before_optimizer_step', dict(component=index, count=self.counts[label]))
            result = original_step(optimizer, *args, **kwargs)
            self.counts[label] += 1
            return result
        self.enter_context(patch.object(torch.optim.Adam, 'step', step))
        original_vn = ValueNorm.update
        def vn_update(normalizer, value):
            require(normalizer is self.models.value_normalizer and self.plan is not None
                    and self.counts['valuenorm_updates'] < self.plan['expected_live_valuenorm_update'],
                    'L3 ValueNorm call outside immutable plan')
            before = {k: v.detach().clone() for k, v in normalizer.state_dict().items()}
            vector = torch.as_tensor(value, **normalizer.tpdv)
            dims = tuple(range(normalizer.norm_axes))
            weight = normalizer.beta ** math.prod(vector.shape[:normalizer.norm_axes]) if normalizer.per_element_update else normalizer.beta
            expected = {k: v.clone() for k, v in before.items()}
            expected['running_mean'].mul_(weight).add_(vector.mean(dim=dims) * (1.-weight))
            expected['running_mean_sq'].mul_(weight).add_((vector**2).mean(dim=dims) * (1.-weight))
            expected['debiasing_term'].mul_(weight).add_(1.-weight)
            self.state['update'].update(mutation_started=True, failure_stage='valuenorm_update')
            self.persist('before_valuenorm_update', {})
            result = original_vn(normalizer, value)
            self.counts['valuenorm_updates'] += 1
            after = normalizer.state_dict()
            exact = all(torch.equal(after[k], expected[k]) for k in expected)
            record = dict(before=_plain(before), after=_plain(after), expected=_plain(expected),
                recurrence_exact=exact, raw_target=tensor_statistics(vector))
            self.vn_updates.append(record)
            require(exact and all(bool(torch.isfinite(v).all()) for v in after.values()),
                    'L3 ValueNorm source recurrence mismatch')
            return result
        self.enter_context(patch.object(ValueNorm, 'update', vn_update))
        original_evaluate = actor_math._actor_evaluate_v1
        def evaluate(**kwargs):
            result = original_evaluate(**kwargs)
            index = next(i for i, a in enumerate(self.models.actors) if kwargs['actor'] is a)
            if kwargs['active_masks'] is None:
                phase = 'factor_pre' if self.factor_calls[index] == 0 else 'factor_post'
                self.factor_calls[index] += 1
            else:
                phase = 'loss_current'
            logprob, entropy = result
            selected = kwargs['indices']
            behavior = self.storages[index].action_logprobs.reshape(-1, 1)[list(selected)]
            self.evaluations.append(dict(actor_id=index, phase=phase, indices=selected,
                logprob=_plain(logprob.detach()), logprob_statistics=tensor_statistics(logprob),
                behavior_ratio=tensor_statistics(torch.exp(logprob.detach()-behavior)),
                entropy=float(entropy.detach())))
            return result
        self.enter_context(patch.object(actor_math, '_actor_evaluate_v1', evaluate))
        original_factor = actor_math.compute_full_index_factor_transition_v1
        def factor(**kwargs):
            result = original_factor(**kwargs)
            dvm = kwargs['decision_valid_mask']
            ratio = torch.where(dvm, (kwargs['factor_post_logprob']-kwargs['factor_pre_logprob']).exp(),
                                torch.ones_like(kwargs['factor_before']))
            after = result.factor_after
            self.factors.append(dict(actor_id=kwargs['actor_id'], ratio=tensor_statistics(ratio),
                valid_ratio=tensor_statistics(ratio[dvm]), before=tensor_statistics(kwargs['factor_before']),
                after=tensor_statistics(after), off_dvm_exact_one=bool(torch.equal(ratio[~dvm], torch.ones_like(ratio[~dvm]))),
                off_dvm_prior_factor_preserved=bool(torch.equal(after[~dvm], kwargs['factor_before'][~dvm]))))
            return result
        self.enter_context(patch.object(actor_math, 'compute_full_index_factor_transition_v1', factor))
        for name, label in (('compute_event_returns', 'event_returns'), ('after_update', 'critic_rollover')):
            original = getattr(EventOnPolicyCriticBufferEPV2, name)
            def observed(buffer, *args, _original=original, _label=label, **kwargs):
                require(buffer is self.collection.certificate.target_route.critic_buffer
                        and self.counts[_label] == 0, 'L3 duplicate or foreign ' + _label)
                result = _original(buffer, *args, **kwargs)
                self.counts[_label] += 1
                return result
            self.enter_context(patch.object(EventOnPolicyCriticBufferEPV2, name, observed))
        return self

    def pre_mutation(self, payload):
        import torch
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_happo_policy_math import normalize_event_policy_advantages_v2
        require(self.plan is None and not any(self.counts[k] for k in
            ('backward', 'actor0_steps', 'actor1_steps', 'critic_steps', 'valuenorm_updates')),
            'L3 mutation preceded immutable plan or duplicate pre-mutation callback')
        verify_source_authority(self.authority)
        self.collection.certificate.validate_execution_boundary_v1()
        self.plan = payload
        require(all(n > 0 for _, n in payload['expected_actor_optimizer_step'])
                and payload['expected_critic_optimizer_step'] > 0, 'L3 empty immutable optimizer plan')
        for i, (module, optimizer) in enumerate(zip(self.modules, self.optimizers)):
            require(optimizer_summary(module, optimizer) == self.adam_before[i], 'L3 Adam changed before mutation')
            require(all(torch.equal(a, b) for a, b in zip(module.parameters(), self.parameters_before[i])),
                    'L3 weights changed before mutation')
        buffer = self.collection.certificate.target_route.critic_buffer
        with torch.no_grad():
            baseline = self.models.value_normalizer.denormalize(buffer.value_preds[:-1])
            advantages = buffer.returns[:-1] - baseline
        statistics = dict(returns=tensor_statistics(buffer.returns[:-1]),
            normalized_critic_values=tensor_statistics(buffer.value_preds[:-1]),
            denormalized_baseline=tensor_statistics(baseline), per_actor=[])
        require(statistics['returns']['finite'] and bool(torch.isfinite(advantages).all()), 'L3 nonfinite returns/advantages')
        for actor_id, storage in enumerate(self.storages):
            mask = storage.decision_valid_masks[:-1] & storage.active_masks[:-1].bool()
            norm = normalize_event_policy_advantages_v2(advantages=advantages, policy_loss_mask=mask)
            selected = mask.reshape(-1).nonzero().flatten()
            statistics['per_actor'].append(dict(actor_id=actor_id, valid_count=norm.valid_count,
                raw=tensor_statistics(advantages[mask]), normalized=tensor_statistics(norm.normalized_advantages[mask]),
                normalization_rule=norm.rule, mean=norm.mean, std=norm.std,
                slots=selected.tolist(), returns=_plain(buffer.returns[:-1][mask]),
                raw_advantages=_plain(advantages[mask]), normalized_advantages=_plain(norm.normalized_advantages[mask])))
        self.pre_mutation_statistics = statistics
        self.state['update']['immutable_plan'] = _plain(payload)
        self.state['update']['returns_advantages'] = statistics
        self.persist('reviewed_pre_mutation_plan', dict(plan=payload, statistics=statistics))

    def post_update(self, transaction):
        import torch
        r5 = transaction.r5_transaction
        require(r5.transaction_success and r5.frozen_inputs_unchanged, 'L3 canonical transaction audit failed')
        require(self.plan is not None, 'L3 missing immutable plan')
        counts = dict(transaction.exact_execution_counts)
        actor_steps = dict(self.plan['expected_actor_optimizer_step'])
        actor_backward = dict(self.plan['expected_actor_backward'])
        require(tuple(counts['actor_optimizer_step_by_actor']) == tuple(actor_steps[i] for i in range(2))
                and tuple(counts['actor_backward_by_actor']) == tuple(actor_backward[i] for i in range(2))
                and counts['critic_optimizer_step'] == self.plan['expected_critic_optimizer_step']
                and counts['critic_backward'] == self.plan['expected_critic_backward']
                and counts['live_valuenorm_update'] == self.plan['expected_live_valuenorm_update'],
                'L3 observed canonical counts differ from actual immutable plan')
        require(self.counts['backward'] == sum(actor_backward.values()) + self.plan['expected_critic_backward']
                and self.counts['actor0_steps'] == actor_steps[0] and self.counts['actor1_steps'] == actor_steps[1]
                and self.counts['critic_steps'] == counts['critic_optimizer_step']
                and self.counts['valuenorm_updates'] == counts['live_valuenorm_update']
                and self.counts['event_returns'] == 1 and self.counts['critic_rollover'] == 1,
                'L3 independent hook counts differ from canonical plan')
        require(not any(self.counts[k] for k in ('checkpoint', 'finish_rollout', 'stock_returns')),
                'L3 forbidden operation observed')
        for segment in r5.actor_sequence_receipt.actor_segments:
            require(not segment.skipped and segment.step_receipts and segment.factor_transition.off_dvm_exact_one
                    and segment.prior_accumulation_preserved, 'L3 actor/factor incomplete')
            for step in segment.step_receipts:
                require(math.isfinite(step.loss_value) and math.isfinite(step.aggregate_gradient_norm)
                        and step.aggregate_gradient_norm > 0 and step.target_parameter_mutated
                        and step.target_optimizer_mutated and step.foreign_components_unchanged
                        and step.gradients_clean_after, 'L3 actor lacks finite effective update')
        for step in r5.critic_sequence_receipt.step_receipts:
            require(math.isfinite(step.loss_value) and math.isfinite(step.aggregate_gradient_norm)
                    and step.aggregate_gradient_norm > 0 and step.critic_parameter_mutated
                    and step.critic_optimizer_mutated and step.valuenorm_receipt is not None,
                    'L3 critic lacks finite nonzero update')
        deltas, adam_after = [], []
        for i, (module, optimizer) in enumerate(zip(self.modules, self.optimizers)):
            delta = torch.cat([(p.detach()-old).reshape(-1) for p, old in zip(module.parameters(), self.parameters_before[i])])
            stats = tensor_statistics(delta)
            require(stats['finite'] and stats['l2'] > 0, 'L3 missing actual parameter change')
            require(all(bool(torch.isfinite(p).all()) for p in module.parameters()), 'L3 nonfinite parameters')
            deltas.append(dict(component=('actor0', 'actor1', 'critic')[i], **stats))
            after = optimizer_summary(module, optimizer)
            expected = actor_steps[i] if i < 2 else self.plan['expected_critic_optimizer_step']
            require(after['state_count'] == after['parameter_count'], 'L3 incomplete Adam state')
            for old, new in zip(self.adam_before[i]['states'], after['states']):
                require(new['step'] == old['step'] + expected and new['populated']
                        and all(m['finite'] for m in new['moments'].values()), 'L3 Adam steps/moments mismatch')
            require(any(row['moments']['exp_avg_sq']['l2'] > 0 for row in after['states']),
                    'L3 optimizer has no nonzero second moments')
            adam_after.append(after)
        require(len(self.vn_updates) == self.plan['expected_live_valuenorm_update']
                and all(v['recurrence_exact'] for v in self.vn_updates), 'L3 incomplete ValueNorm audit')
        result = dict(status='PASS', expected_counts=dict(actor_backward=actor_backward, actor_step=actor_steps,
            critic_backward=self.plan['expected_critic_backward'], critic_step=self.plan['expected_critic_optimizer_step'],
            valuenorm=self.plan['expected_live_valuenorm_update']), actual_counts=dict(self.counts),
            parameter_delta=deltas, adam=dict(before=self.adam_before, after=adam_after),
            valuenorm=self.vn_updates, actor_evaluations=self.evaluations, factor_statistics=self.factors,
            returns_advantages=self.pre_mutation_statistics)
        self.state['update'].update(result)
        self.persist('post_update_numeric_audit', result)
        return result


def run_cr12_learning_update_backend(*, host, facade, trace_sink=None, recorder=None):
    """New real collection, one reviewed transaction, no checkpoint or next run."""
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_event_training_adapter import Cr12ReviewedUpdateBindingV1
    require(recorder is not None, 'L3 requires durable recorder/source authority')
    authority = recorder.result['learning_update_source_authority']
    verify_source_authority(authority)
    state = dict(collection=None, admission=dict(status='NOT_RUN'),
        update=dict(status='NOT_RUN', mutation_started=False, mutation_completed=False,
            transaction_count=0, real_permit_count=0, partial_update=False, failure_stage='collection', checkpoint_calls=0),
        strategy_quality='NOT_EVALUATED')
    recorder.result['learning_update'] = state
    def persist(event, payload):
        if trace_sink is not None:
            trace_sink(_plain(dict(event=event, **payload)))
        recorder.result['learning_update'] = _plain(state)
        recorder.save()
    collection = binding = audit = None
    try:
        persist('l3_collection_started', {})
        collection = Cr12L3CollectionV1(host=host, facade=facade, trace_sink=trace_sink, recorder=recorder)
        state['collection'] = collection.run()
        state['update']['failure_stage'] = 'data_admission'
        state['admission'] = validate_training_data(collection.certificate)
        state['update']['physical_counters_before'] = copy.deepcopy(host.learning_counters())
        persist('l3_data_admitted', dict(admission=state['admission']))
        audit = UpdateNumericalAudit(collection, state, persist, authority)
        def event_observer(kind):
            def observe(payload):
                if kind == 'reviewed_failure':
                    state['update']['canonical_failure'] = _plain(payload)
                    state['update']['partial_update'] = bool(payload.get('partial_update'))
                persist(kind, dict(evidence=payload))
            return observe
        binding = Cr12ReviewedUpdateBindingV1(certificate=collection.certificate,
            actors=collection.models.actors, critic=collection.models.critic,
            live_value_normalizer=collection.models.value_normalizer,
            **authority, update_id=host.reward_ledger.run_instance_id + '-cr12-l3-update-0001', order_seed=20261009,
            data_admission_validator=validate_training_data, pre_mutation_observer=audit.pre_mutation,
            post_update_validator=audit.post_update, factor_segment_observer=event_observer('reviewed_factor'),
            critic_progress_observer=event_observer('reviewed_critic'), post_failure_observer=event_observer('reviewed_failure'))
        state['update']['failure_stage'] = 'reviewed_admission'
        # Binding is single-use; a failed call never loops or reacquires a permit.
        with audit:
            outcome = binding.execute_once()
        transaction = outcome.transaction
        execution_counts = binding.execution_counts
        require(all(value == 1 for value in execution_counts.values()),
                'L3 binding call/return counts must each equal one')
        state['admission'].update(real_permit_count=1, real_permit_consumed=True)
        require(host.learning_counters() == state['update']['physical_counters_before'],
                'L3 physics changed during reviewed update')
        resources = host.learning_resource_snapshot()
        resources = dict(resources, domain_identity=hex(id(resources['domain_identity'])),
                         current_publication_identity=hex(id(resources['current_publication_identity'])))
        canonical = asdict(transaction)
        canonical['exact_execution_counts'] = dict(transaction.exact_execution_counts)
        state['update'].update(status='PASS', mutation_completed=True, transaction_count=1,
            real_permit_count=1, partial_update=False, failure_stage=None, canonical=_plain(canonical),
            progression=dict(before=outcome.progression_before.to_mapping(), after=outcome.progression_after.to_mapping(),
                completed_updates_before=outcome.progression_before.completed_update_index,
                completed_updates_after=outcome.progression_after.completed_update_index,
                record_completed_update_calls=execution_counts['progression_record_completed_update_calls'],
                mark_update_complete_calls=execution_counts['guard_mark_update_complete_calls']),
            binding_execution_counts=execution_counts,
            physical_counters_after=host.learning_counters(), resources_after=_plain(resources),
            runtime_guard=_plain(outcome.runtime_guard), source_state=outcome.source_state,
            target_state=outcome.target_state, resource_boundary_unchanged=outcome.resource_boundary_unchanged,
            binding_digest=outcome.binding_digest, checkpoint_calls=audit.counts['checkpoint'])
        persist('l3_reviewed_update_completed', dict(summary=state))
        return _plain(state)
    except BaseException as exc:
        state['update'].update(status='FAIL', error_type=type(exc).__name__, error=str(exc))
        if audit is not None:
            state['update'].update(actual_counts=dict(audit.counts), parameter_mutation_attempted=state['update']['mutation_started'],
                partial_update=state['update']['mutation_started'], valuenorm=audit.vn_updates)
            try:
                state['update']['partial_state_audit'] = _plain(audit.failure_snapshot())
            except BaseException as diagnostic_error:
                state['update']['partial_state_audit_error'] = dict(
                    type=type(diagnostic_error).__name__, message=str(diagnostic_error))
        if binding is not None:
            state['update'].update(binding_state=binding.state, binding_failure=binding.failure,
                binding_execution_counts=binding.execution_counts,
                progression_failure_state=binding.progression_state.to_mapping())
        state = _failure_plain(state)
        persist('l3_failed_closed', dict(error=str(exc), update=state['update']))
        raise

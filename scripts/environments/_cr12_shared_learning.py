"""Thin asynchronous shared CR12 composition of the existing canonical learner."""
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
import json
from pathlib import Path

import torch

from _cr12_shared_learning_profile import NAME, SEED, ORDER_SEED, build_learning_profile
from _cr12_event_learning_backend import build_fresh_learning_models, LearningOperationGuard
from _cr12_shared_actor_snapshot import actor_outputs, save_snapshot


def plain(value):
    if isinstance(value, torch.Tensor): return value.detach().cpu().tolist()
    if is_dataclass(value): return plain(asdict(value))
    if isinstance(value, Mapping): return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)): return [plain(v) for v in value]
    if isinstance(value, Path): return str(value)
    if hasattr(value, 'value'): return value.value
    return value


class SharedLearningSession:
    def __init__(self, *, contract, output_dir, source_authority, source_kind='cr12_runtime'):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_schema_contract_v2 import build_event_policy_scale_contract_v2
        self.profile = build_learning_profile(contract)
        self.source_kind, self.authority = source_kind, source_authority
        self.output = Path(output_dir)/'shared_learning'
        self.output.mkdir(parents=True, exist_ok=True)
        self.scale = build_event_policy_scale_contract_v2(M=2, N=4,
            ordered_agent_names=('cr12_0', 'cr12_1'), ordered_task_ids=(0, 1, 2, 3),
            scene_env_spacing=4., sim_dt_seconds=1/120, control_decimation=12,
            episode_time_limit_seconds=contract.BUSINESS_INTERVAL_LIMIT/120)
        # CPU is the explicit shared learner/domain device; source provenance is separate.
        self.models = build_fresh_learning_models(profile=self.profile, scale_contract=self.scale,
            device='cpu', purpose='shared_native', profile_name=NAME)
        self.semantics = dict(profile=self.profile.to_metadata(), source_authority=source_authority,
            run_id=str(Path(output_dir).resolve()), source_kind=source_kind,
            initialization_seed=SEED, sampling_rng='CPU torch default generator continued after initialization',
            sampling_rng_state_before_collection=torch.get_rng_state().tolist(), order_seed=ORDER_SEED)
        save_snapshot(self.output, 'W0', self.models, dict(self.semantics, update_state='BEFORE_COLLECTION'))
        self.probes, self.w0_outputs = [], []
        self.counts = Counter()
        self.bridge = self.route = self.journal = self.certificate = self.binding = None
        self.guard = LearningOperationGuard(self.models)
        self.guard_active = False
        self.state = dict(status='W0_EXPORTED', profile=self.profile.to_metadata(), models=self.models.manifest,
            source_kind=source_kind, update_count=0)
        self.persist()

    def persist(self):
        (self.output/'learning_result.json').write_text(json.dumps(plain(self.state), indent=2, allow_nan=False), encoding='utf-8')

    def attach(self, bridge):
        import gymnasium as gym
        import numpy as np
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import Cr12TeamRewardLedgerV1
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_rollout_seal import Cr12LearningBackendV1, Cr12CommittedPrefixJournalV1
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_critic_buffer import EventOnPolicyCriticBufferEPV2
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_learned_route import _compose_dormant_event_learned_policy_route_v2
        if self.bridge is not None: raise RuntimeError('One retained shared bridge only')
        self.bridge = bridge
        self.ledger = Cr12TeamRewardLedgerV1(run_instance_id=bridge.run_instance_id,
            current_read_port=bridge.domain.current_read_port, max_transitions=self.profile.collector_capacity)
        self.reward_admission = None
        self.backend = Cr12LearningBackendV1(profile=self.profile, reward_ledger=self.ledger)
        args = dict(self.profile.algo_args(), **self.profile.train_args())
        buffer = EventOnPolicyCriticBufferEPV2(args,
            gym.spaces.Box(-np.inf, np.inf, shape=(143,), dtype=np.float32), device=torch.device('cpu'))
        self.route = _compose_dormant_event_learned_policy_route_v2(
            episode_length=self.profile.collector_capacity, actors=self.models.actors, critic=self.models.critic,
            critic_buffer=buffer, admitted_reset=bridge.facade.reset,
            current_decision_supplier=bridge.capture_learning_bundle, current_decision_validator=self.validate_current,
            capture_i42_decision=bridge.facade.capture_proposal_decision,
            step_i42_proposals=self.guard.forbidden('synchronous_physics'), action_builder=bridge._builder,
            actor_trainer=self.guard.forbidden('actor_trainer'), critic_trainer=self.guard.forbidden('critic_trainer'),
            actor_rnn_shape=(1, 256), value_normalizer=self.models.value_normalizer,
            call_observer=self.observe, enable_prefix_transfer=True, harl_step_validator=self.backend.validate_harl_step)
        self.journal = Cr12CommittedPrefixJournalV1(route=self.route, backend=self.backend,
            boundary_supplier=self.boundary, counters_supplier=self.counters)
        self.guard.__enter__()
        self.guard_active = True

    def initialize(self):
        self.route.reset()
        self.state['status'] = 'COLLECTING'

    def validate_current(self, bundle):
        b = self.bridge
        bundle.evidence_snapshot.validate_current(current_publication=b.current(),
            current_open_window_view=b.domain.interstep_fence_read_port.read())
        bundle.validate_evidence_snapshot(bundle.evidence_snapshot)

    def observe(self, stage, value):
        self.counts[stage] += 1
        if stage != 'I3a_actor_collection': return
        bundle = value.decision_bundle
        probes = [dict(slot=len(self.journal.entries), actor_id=r,
            observation=bundle.evidence_snapshot.actor_obs[0, r].tolist(),
            available=bundle.available_actions_bool[0, r].tolist(),
            raw_action=int(value.action_ids[0, r, 0]), behavior_logprob=float(value.action_logprobs[0, r, 0]))
            for r in (0, 1) if bool(bundle.decision_valid_mask[0, r, 0])]
        self.probes.extend(probes)
        self.w0_outputs.extend(actor_outputs(self.models.actors, probes))
        if probes:
            self.write_probes()

    def write_probes(self, w1=None):
        (self.output/'actual_dvm_probes.json').write_text(json.dumps(dict(source_kind=self.source_kind,
            probes=self.probes, W0=self.w0_outputs, W1=w1), indent=2, allow_nan=False), encoding='utf-8')

    def begin_reward(self, step):
        self.reward_admission = self.ledger.begin_transition(
            admitted_publication=self.bridge._admission.admitted_publication, physics_step_before=step)

    def complete_reward(self, outcome, step):
        receipt = self.ledger.complete_transition(admission=self.reward_admission, outcome=outcome, physics_step_after=step)
        self.reward_admission = None
        return receipt

    def complete(self, result):
        receipt = self.journal.complete_collect_step(result)
        reward = self.ledger.receipts[-1]
        row = dict(slot=receipt.transition_slot, transition_key=reward.transition_key,
            reward=reward.team_reward, completions=reward.completed_task_owners,
            seconds=reward.delta_seconds, raw=receipt.proposal_envelope.action_ids,
            behavior_logprob=receipt.proposal_envelope.action_logprobs,
            effective=receipt.facade_result.admitted_effective_assignment,
            terminal=bool(receipt.harl_step_result[3].all()))
        if row['terminal']:
            record = self.journal.entries[-1].event_batch.correlation.records[0]
            row['terminal_source'] = dict(transition_key=record.correlation_key.value,
                termination_reason=record.termination_reason, terminated=record.terminated, truncated=record.truncated,
                authority_receipt_id=reward.authority_receipt_id, facts_consume_token=reward.facts_consume_token,
                published_store_version=record.published_store_version,
                pre_reset_critic_obs=record.bootstrap_critic_obs,
                physical_provenance=dict(record.physical_provenance),
                next_decision_present=receipt.next_decision_bundle is not None)
        with (self.output/'committed_slots.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(plain(row), allow_nan=False)+'\n')
        return receipt

    def counters(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningCounterEvidenceV1
        b = self.bridge
        return Cr12LearningCounterEvidenceV1(admitted_resets=int(b.initialized),
            logical_rebuilds=b.counts['logical_rebuild_count'], business_transitions=b.counts['blocks_completed'],
            business_physics_ticks=b.counts['business_intervals'], setup_physics_ticks=b._origin[0],
            collector_consumptions=self.route.collector.consumption_count, storage_imports=self.route.collector.imported_slot_count)

    def boundary(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_rollout_seal import Cr12SealBoundaryEvidenceV1
        b = self.bridge
        facts = [b.camera_team.boundary_facts(r, b.adapter.binding_for(r)) for r in (0, 1)]
        return Cr12SealBoundaryEvidenceV1(source_kind=self.source_kind, run_instance_id=b.run_instance_id,
            domain_identity=b.domain.current_read_port.domain_identity, current_publication_identity=b.current().publication_identity,
            active_requests=sum(not f['retained_request_retired'] and f['request_state'] is not None for f in facts),
            live_bindings=sum(b.adapter.binding_for(r) is not None for r in (0, 1)),
            pending_receipts=sum(b.adapter.pending_result(r) is not None for r in (0, 1)),
            pending_terminal_artifacts=len(b.domain.terminal_consumer_port.capture_pending_terminal_artifacts()),
            cameras_off=tuple(f['off_confirmed'] for f in facts), resources_healthy=tuple(f['resource_healthy'] for f in facts),
            poisoned=b.failure is not None or self.route.poisoned or self.ledger.poisoned)

    def end_collection(self):
        if self.guard_active:
            self.guard.__exit__(None, None, None)
            self.guard_active = False
        self.state.update(collection_guard=self.guard.snapshot(), counts=dict(self.counts),
            committed_slots=len(self.journal.entries) if self.journal else 0,
            actual_dvm_rows=len(self.probes))

    def seal(self):
        self.end_collection()
        self.certificate = self.journal.seal_completed_prefix()
        self.state.update(status='SEALED', effective_length=self.certificate.effective_length,
            counters=asdict(self.certificate.counter_evidence),
            reward_sum=sum(r.team_reward for r in self.ledger.receipts))
        self.persist()
        return self.certificate

    def data_admission(self, certificate):
        # Journal already checks source identities, exact rewards and terminal transport.
        rows = []
        for actor_id, storage in enumerate(certificate.target_route.actor_storages):
            valid = storage.decision_valid_masks[:-1].bool() & storage.active_masks[:-1].bool()
            raw = storage.action_ids.long()
            legal = storage.available_actions[:-1].bool().gather(-1, raw)
            if not bool(legal.all()) or not bool(torch.isfinite(storage.action_logprobs[valid]).all()):
                raise ValueError('Historical action mask/behavior mismatch')
            rows.append(dict(actor_id=actor_id, active_dvm_rows=int(valid.sum()),
                no_claim=int(((raw == 4) & valid).sum()), forced_rows=int((~storage.decision_valid_masks[:-1].bool()).sum())))
        result = dict(status='PASS', per_actor=rows, effective_length=certificate.effective_length,
            no_minimum_sample_gate=True, raw_proposals_preserved=True)
        self.state['data_admission'] = result
        return result

    def update_once(self, *, boundary_check):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_event_training_adapter import Cr12ReviewedUpdateBindingV1
        if self.binding is not None: raise RuntimeError('Shared update already attempted')
        boundary_check()
        cert = self.seal()
        before = [[p.detach().clone() for p in m.parameters()] for m in
            [a.actor for a in self.models.actors]+[self.models.critic.critic]]
        def pre(payload):
            boundary_check()
            self.state.update(status='REVIEWED_PLAN', immutable_plan=plain(payload))
            from _cr12_event_learning_update_backend import tensor_statistics
            from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_happo_policy_math import normalize_event_policy_advantages_v2
            buffer = cert.target_route.critic_buffer
            with torch.no_grad():
                advantages = buffer.returns[:-1] - self.models.value_normalizer.denormalize(buffer.value_preds[:-1])
            stats = []
            for actor_id, storage in enumerate(cert.target_route.actor_storages):
                mask = storage.decision_valid_masks[:-1] & storage.active_masks[:-1].bool()
                normalized = normalize_event_policy_advantages_v2(advantages=advantages, policy_loss_mask=mask)
                stats.append(dict(actor_id=actor_id, valid_count=normalized.valid_count,
                    rule=normalized.rule, raw=tensor_statistics(advantages[mask]),
                    normalized=tensor_statistics(normalized.normalized_advantages[mask])))
            self.state['returns_advantages'] = dict(returns=tensor_statistics(buffer.returns[:-1]), per_actor=stats)
            self.persist()
        def post(transaction):
            boundary_check()
            modules = [a.actor for a in self.models.actors]+[self.models.critic.critic]
            deltas = []
            for module, old in zip(modules, before):
                delta = torch.cat([(p.detach()-q).flatten() for p, q in zip(module.parameters(), old)])
                if not bool(torch.isfinite(delta).all()): raise ValueError('Nonfinite learner parameters')
                deltas.append(dict(l2=float(delta.norm()), max_abs=float(delta.abs().max())))
            r5 = transaction.r5_transaction
            actors = [dict(actor_id=s.actor_id, order=s.actor_order_position, skipped=s.skipped,
                steps=[dict(loss=x.loss_value, gradient_norm=x.aggregate_gradient_norm,
                    parameter_changed=x.target_parameter_mutated, optimizer_changed=x.target_optimizer_mutated,
                    optimizer_step_before=x.optimizer_step_vector_before, optimizer_step_after=x.optimizer_step_vector_after)
                    for x in s.step_receipts], factor=plain(s.factor_transition),
                prior_factor_preserved=s.prior_accumulation_preserved) for s in r5.actor_sequence_receipt.actor_segments]
            critic = [dict(loss=x.loss_value, gradient_norm=x.aggregate_gradient_norm,
                gradient_classification=x.gradient_classification, parameter_changed=x.critic_parameter_mutated,
                optimizer_changed=x.critic_optimizer_mutated, valuenorm=plain(x.valuenorm_receipt),
                optimizer_step_before=x.optimizer_step_vector_before, optimizer_step_after=x.optimizer_step_vector_after)
                for x in r5.critic_sequence_receipt.step_receipts]
            return dict(parameter_deltas=deltas, exact_execution_counts=plain(transaction.exact_execution_counts),
                actors=actors, critic=critic, quiescence=plain(r5.quiescence_evidence),
                event_return_compute_count=transaction.real_audit.event_return_compute_count,
                finite=True, nonzero_change_required=False)
        self.binding = Cr12ReviewedUpdateBindingV1(certificate=cert, actors=self.models.actors,
            critic=self.models.critic, live_value_normalizer=self.models.value_normalizer,
            update_id=self.bridge.run_instance_id+':shared-update-1', order_seed=ORDER_SEED,
            data_admission_validator=self.data_admission, pre_mutation_observer=pre,
            post_update_validator=post, **self.authority)
        result = self.binding.execute_once()
        boundary_check()
        self.state.update(status='UPDATE_COMPLETE', update_count=1, binding_state=self.binding.state,
            execution_counts=self.binding.execution_counts, post_update_audit=plain(result.post_update_audit),
            progression_before=plain(result.progression_before), progression_after=plain(result.progression_after),
            source_state=result.source_state, target_state=result.target_state)
        self.persist()
        save_snapshot(self.output, 'W1', self.models, dict(self.semantics, update_state='S10_COMPLETE',
            binding_digest=result.binding_digest, progression=plain(result.progression_after)))
        self.write_probes(actor_outputs(self.models.actors, self.probes))
        self.state.update(status='W1_EXPORTED', snapshots=['W0', 'W1'])
        self.persist()

    def fail(self, error):
        self.end_collection()
        if self.route is not None:
            self.route.freeze_prefix_transfer_v1('Shared run failed; retained prefix cannot resume')
        if self.bridge is not None and self.reward_admission is not None:
            self.ledger.abort_transition(admission=self.reward_admission,
                physics_step_after=self.bridge._last_step, reason=str(error))
            self.reward_admission = None
        self.state.update(status='FAILED_PREFIX_PRESERVED', failure=dict(type=type(error).__name__, message=str(error)),
            binding_state=None if self.binding is None else self.binding.state)
        self.persist()

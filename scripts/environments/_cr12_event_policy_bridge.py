"""Narrow canonical event-policy composition for one CR12 evaluation episode.

No simulator, model, collector, training buffer or runtime is created at import.
The supplied Host remains the only execution clock and the retained domain is
the only lifecycle authority. Trace rows are evaluation evidence, not a rollout.
"""
from __future__ import annotations

import copy
from collections import Counter
from collections.abc import Mapping
import hashlib
import json


def _plain(value):
    if hasattr(value, 'detach'):
        return value.detach().cpu().tolist()
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if hasattr(value, 'item'):
        return value.item()
    raise TypeError(f'Unsupported policy trace value: {type(value).__name__}')


def _identity(bundle):
    identity = bundle.evidence_identity
    return dict(episode_generations=list(identity.episode_generations),
        transition_generations=list(identity.transition_generations),
        publication_identity=hex(id(identity.p2_publication_identity)),
        open_window_identity=hex(id(identity.open_window_identity)))


def _publication(publication):
    state = publication.lifecycle_state
    return dict(store_version=publication.store_version,
        episode_generation=_plain(publication.episode_generation),
        transition_generation=_plain(publication.transition_generation),
        task_state=_plain(state.task_state), robot_state=_plain(state.robot_state),
        ownership=_plain(state.ownership), completion_count=_plain(state.completion_count),
        failed_pairs=_plain(state.cumulative_failed_pairs),
        termination_reason=_plain(state.termination_reason))


def _history(row):
    sidecar = row.optional_sidecar
    if sidecar is None or sidecar.critic_dimension != 143:
        raise RuntimeError('CR12 policy terminal requires its canonical 143D old-episode sidecar')
    return dict(env_id=row.env_id, episode_generation=row.episode_generation,
        transition_generation=row.transition_generation, termination_reason=row.termination_reason,
        terminated=row.terminated, truncated=row.truncated, facts_consume_token=row.facts_consume_token,
        authority_receipt_id=row.authority_receipt_id,
        coverage_after_transition=_plain(row.coverage_after_transition),
        completed_tasks=_plain(row.completed_tasks), completion_count=_plain(row.completion_count),
        updated_task_state=_plain(row.updated_task_state), updated_ownership=_plain(row.updated_ownership),
        updated_failed_pairs=_plain(row.updated_failed_pairs),
        sidecar_critic_dimension=sidecar.critic_dimension,
        sidecar_audit_dimension=sidecar.terminal_audit_projection.semantic_evidence.numel(),
        sidecar_terminal_audit_projection=_plain(sidecar.terminal_audit_projection.semantic_evidence),
        sidecar_bootstrap_present=sidecar.bootstrap_critic_obs is not None,
        sidecar_bootstrap_projection_valid=sidecar.bootstrap_projection_valid)


class Cr12EventPolicyBridgeV1:
    """Submit canonical actor envelopes to the existing CR12 facade, once per tick."""

    def __init__(self, *, host, facade, actors, critic, policy_manifest=None, trace_sink=None):
        import torch
        from _cr12_policy_profile import PROFILE_NAME
        if host.case != PROFILE_NAME:
            raise ValueError('The policy bridge requires the explicitly selected private policy profile')
        if host.num_robots != 2 or host.num_tasks != 4 or len(actors) != 2:
            raise ValueError('The policy bridge is fixed to E1/M2/N4')
        if len({id(actor) for actor in actors}) != 2:
            raise ValueError('The policy bridge requires independent actors')
        if facade.domain_identity is not host.domain.current_read_port.domain_identity:
            raise ValueError('Host and facade must retain the same lifecycle domain')
        if trace_sink is not None and not callable(trace_sink):
            raise TypeError('trace_sink must be callable')
        self.host, self.facade, self.actors, self.critic = host, facade, tuple(actors), critic
        self.profile_name = PROFILE_NAME
        self.policy_manifest = copy.deepcopy(policy_manifest)
        self.trace_sink = trace_sink
        self.trace_records, self.terminal_history = [], []
        self._actor_rnn = torch.zeros((1, 2, 1, 256), dtype=torch.float32, device=host.device)
        self._actor_masks = torch.ones((1, 2, 1), dtype=torch.float32, device=host.device)
        self._critic_rnn = torch.zeros((1, 1, 256), dtype=torch.float32, device=host.device)
        self._critic_masks = torch.ones((1, 1), dtype=torch.float32, device=host.device)
        self._stopped = self._poisoned = False
        self._counts = Counter()
        self._counts_by_robot = [Counter(), Counter()]
        self._last_envelope = self._last_bundle = None

    def _require_live(self):
        if self._stopped or self._poisoned or self.host.finished:
            raise RuntimeError('One-episode policy bridge is terminal or aborted; no further sampling')

    def _emit(self, event):
        detached = _plain(event)
        if self.trace_sink is not None:
            self.trace_sink(copy.deepcopy(detached))

    def _execution(self):
        snapshot = getattr(self.host, 'policy_execution_snapshot', None)
        if callable(snapshot):
            return _plain(snapshot())
        # Small explicitly diagnostic fallback for canonical CPU fake hosts.
        return dict(episode_steps=self.host.episode_steps,
            total_transitions=getattr(self.host, 'total_transitions', None),
            partial_block_ticks=getattr(self.host, 'partial_block_ticks', 0),
            claims=copy.deepcopy(getattr(self.host, 'claims', [])),
            request_count=len(getattr(self.host, 'requests', [])),
            delivery_count=len(getattr(self.host, 'deliveries', [])))

    def capture_current_decision(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_policy_evidence import (
            capture_event_policy_physical_problem_evidence_v2, capture_current_event_policy_evidence_snapshot_v2)
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_policy_decision import (
            seal_current_event_policy_decision_bundle_v2)
        import torch
        self._require_live()
        physical = capture_event_policy_physical_problem_evidence_v2(
            assignment_problem=self.host.assignment_problem(),
            episode_progress_steps=torch.tensor([self.host.episode_steps], dtype=torch.int64, device=self.host.device),
            scale_contract=self.host.scale, physical_problem_source='CR12IntegrationHost.assignment_problem actual guarded state')
        evidence = capture_current_event_policy_evidence_snapshot_v2(
            current_publication=self.host.domain.current_read_port.read_current(),
            current_open_window_view=self.host.domain.interstep_fence_read_port.read(),
            physical_evidence=physical, scale_contract=self.host.scale)
        bundle = seal_current_event_policy_decision_bundle_v2(evidence_snapshot=evidence)
        if tuple(evidence.actor_obs.shape) != (1, 2, 145) or tuple(evidence.runner_share_obs.shape) != (1, 2, 143):
            raise RuntimeError('Canonical CR12 policy observation dimensions differ')
        return bundle

    def validate_current_decision(self, bundle):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_policy_decision import EventPolicyDecisionBundle
        self._require_live()
        if type(bundle) is not EventPolicyDecisionBundle:
            raise TypeError('A canonical EventPolicyDecisionBundle is required')
        bundle.evidence_snapshot.validate_current(
            current_publication=self.host.domain.current_read_port.read_current(),
            current_open_window_view=self.host.domain.interstep_fence_read_port.read())
        bundle.validate_evidence_snapshot(bundle.evidence_snapshot)

    def step_policy_proposals(self, envelope, *, bundle=None, critic_value=None):
        """Preserve sampled evidence before any claim/binding/physical side effect."""
        import torch
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_actor_collection import EventPolicyProposalEnvelope
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_learned_route import (
            _validate_adapter_binding, _validate_resolution_routing)
        if type(envelope) is not EventPolicyProposalEnvelope:
            raise TypeError('A canonical sampled EventPolicyProposalEnvelope is required')
        bundle = envelope.decision_bundle if bundle is None else bundle
        self.validate_current_decision(bundle)
        envelope.validate_decision_bundle(bundle)
        physical = bundle.evidence_snapshot.physical_evidence
        decision = self.facade.capture_proposal_decision(
            feasible_mask=physical.explicit_physical_feasibility,
            cost_matrix=physical.geometric_pair_ranking_cost,
            available_mask=(bundle.available_actions_bool[..., :4]
                            & bundle.policy_row_mask.expand(-1, -1, 4)).contiguous())
        _validate_adapter_binding(bundle=bundle, decision=decision)
        raw = envelope.action_ids[..., 0]
        decoded = torch.where(raw == 4, torch.full_like(raw, -1), raw)
        resolution = self.facade.resolve_proposals(raw_action_ids=raw,
            decoded_proposal=decoded, decision=decision)
        record = dict(trace_index=len(self.trace_records), status='proposal_captured',
            source_identity=_identity(bundle), source_publication=_publication(self.facade.read_current()),
            raw_action=_plain(raw), decoded_action=_plain(decoded), behavior_logprob=_plain(envelope.action_logprobs),
            available_actions=_plain(bundle.available_actions_bool), dvm=_plain(bundle.decision_valid_mask),
            active=[[[1.], [1.]]], row_kind=_plain(bundle.row_kind),
            policy_proposal_present=_plain(envelope.policy_proposal_present_mask),
            resolution_interpretations=[[item.name for item in row] for row in resolution.interpretations],
            requested_task_by_robot=_plain(resolution.requested_task_by_robot),
            selected_env_ids=_plain(resolution.selected_env_ids),
            execution_before=self._execution())
        if critic_value is not None:
            record['fresh_critic_value_interface_only'] = _plain(critic_value)
            record['critic_input'] = _plain(bundle.evidence_snapshot.runner_share_obs[:, 0])
        obs = bundle.evidence_snapshot.actor_obs
        selected = bundle.decision_valid_mask[..., 0]
        record['actor_input_on_policy_rows'] = [dict(robot_id=r, observation=_plain(obs[0, r]))
            for r in (0, 1) if bool(selected[0, r].item())]
        record['physical_evidence'] = dict(feasible=_plain(physical.explicit_physical_feasibility),
            ranking_cost=_plain(physical.geometric_pair_ranking_cost))
        record['actor_input_digest'] = hashlib.sha256(json.dumps(_plain(obs), separators=(',', ':')).encode()).hexdigest()
        self.trace_records.append(record)
        self._last_envelope, self._last_bundle = envelope, bundle
        for r in (0, 1):
            if bool(selected[0, r].item()):
                self._counts_by_robot[r]['valid_decisions'] += 1
                self._counts_by_robot[r]['multiple_task_decisions'] += int(bundle.available_actions_bool[0, r, :4].sum().item() >= 2)
                self._counts_by_robot[r]['no_claim' if int(raw[0, r].item()) == 4 else 'task_proposals'] += 1
                self._counts_by_robot[r][f'raw_action_{int(raw[0, r].item())}'] += 1
            else:
                self._counts_by_robot[r]['forced_rows'] += 1
        self._emit(dict(event='proposal_start', **record))
        try:
            result = self.facade.step_resolved_proposals(resolution=resolution,
                action_builder=self.host.bind_effective_assignment)
            _validate_resolution_routing(bundle=bundle, envelope=envelope, result=result)
        except BaseException as exc:
            self._poisoned = True
            record.update(status='aborted_no_completed_transition', error_type=type(exc).__name__,
                error=str(exc), failure_code=getattr(exc, 'failure_code', getattr(exc, 'category', None)),
                execution_after=self._execution())
            # A poisoned current port must not be read to manufacture a clean P2.
            record['post_failure_current_publication_read'] = False
            self._emit(dict(event='proposal_abort', **record))
            raise
        record.update(status='completed_transition', resolution_interpretations=[
            [item.name for item in row] for row in result.resolution.interpretations],
            effective_assignment=_plain(result.admitted_effective_assignment),
            post_claim_publication=_publication(result.post_claim_publication),
            current_publication=_publication(result.current_publication),
            execution_after=self._execution())
        self._counts['complete_transitions'] += 1
        history = result.terminal_historical_payload
        if history:
            self.terminal_history.extend(history)
            record['terminal_history'] = [_history(row) for row in history]
            pending = self.host.domain.terminal_consumer_port.capture_pending_terminal_artifacts()
            if len(history) != 1 or pending or not self.host.finished:
                self._poisoned = True
                raise RuntimeError('One-episode terminal/history/ACK boundary differs')
            self._stopped = True
            record['terminal_ack_completed'] = True
        self._emit(dict(event='transition_complete', **record))
        return result

    def collect_evaluation_transition(self):
        import torch
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_actor_collection import (
            collect_event_policy_proposals_v2)
        bundle = self.capture_current_decision()
        self.validate_current_decision(bundle)
        with torch.inference_mode():
            values, next_critic_rnn = self.critic.get_values(bundle.evidence_snapshot.runner_share_obs[:, 0],
                self._critic_rnn, self._critic_masks)
        if (tuple(values.shape) != (1, 1) or values.dtype != torch.float32
                or values.device != self._critic_rnn.device or values.requires_grad
                or not bool(torch.isfinite(values).all().item())):
            raise RuntimeError('Fresh critic interface output violates the canonical value contract')
        envelope = collect_event_policy_proposals_v2(decision_bundle=bundle, actors=self.actors,
            rnn_states=self._actor_rnn, masks=self._actor_masks)
        result = self.step_policy_proposals(envelope, bundle=bundle, critic_value=values)
        self._actor_rnn = envelope.next_rnn_states
        self._critic_rnn = next_critic_rnn.detach().clone().contiguous()
        return result

    def metrics(self):
        history = [_history(row) for row in self.terminal_history]
        keys = ('valid_decisions', 'multiple_task_decisions', 'no_claim', 'task_proposals', 'forced_rows')
        return dict(profile=self.profile_name, complete_transitions=self._counts['complete_transitions'],
            attempted_proposal_steps=len(self.trace_records), by_robot=[
                dict(**{key: c[key] for key in keys},
                     raw_action_frequencies={str(i): c[f'raw_action_{i}'] for i in range(5)})
                for c in self._counts_by_robot],
            terminal_history=history, stopped_after_terminal=self._stopped, aborted=self._poisoned,
            reward_used_for_learning=False, training_buffer_created=False,
            value_predictions='fresh network interface output only; not a quality estimate')

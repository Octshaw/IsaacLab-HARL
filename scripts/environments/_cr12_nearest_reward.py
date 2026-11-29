"""Optional business receipts for external nearest execution in one retained domain."""
import json
from pathlib import Path

from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import (
    Cr12TeamRewardLedgerV1, Cr12LearningContractError,
)


class NearestRewardObservation:
    def __init__(self, bridge, path):
        self.path = Path(path)
        self.ledger = Cr12TeamRewardLedgerV1(
            run_instance_id=bridge.run_instance_id, current_read_port=bridge.domain.current_read_port,
            max_transitions=bridge.business_interval_limit // 12,
        )
        self.admission = None
        self.pending_open = None
        self.error = None
        self.export_error = None
        self.settled = 0
        from _cr12_shared_evaluation_provider import EXTERNAL_INITIAL
        self._write('source', dict(policy_source=EXTERNAL_INITIAL if getattr(bridge,'initial_task_ids',None) is not None else 'EXTERNAL_NEAREST', on_policy=False, attempt=self.path.parent.name,
            scenario=bridge.scenario.identity() if bridge.scenario is not None else None,
            actual_robot_ids=list(bridge.robot_ids), actual_task_ids=list(range(bridge.N))))

    def _write(self, event, fields):
        if self.export_error is not None:
            return
        # A missing diagnostic file must not change delivery, retire or the next decision.
        try:
            row = dict(event=event, run_instance_id=self.ledger.run_instance_id, **fields)
            with self.path.open('x' if event == 'source' else 'a', encoding='utf-8') as stream:
                stream.write(json.dumps(row, allow_nan=False, separators=(',', ':')) + '\n')
        except (OSError, TypeError, ValueError) as exc:
            self.export_error = dict(event=event, type=type(exc).__name__, message=str(exc))

    def _record_error(self, phase, exc):
        self.error = dict(phase=phase, type=type(exc).__name__, message=str(exc))
        self._write('observation_error', self.error)

    def begin(self, publication, step):
        if self.error is None:
            try:
                self.admission = self.ledger.begin_transition(
                    admitted_publication=publication, physics_step_before=step)
            except Cr12LearningContractError as exc:
                self._record_error('admission', exc)

    def settle(self, outcome, step, block):
        if self.error is not None:
            return
        try:
            receipt = self.ledger.complete_transition(
                admission=self.admission, outcome=outcome, physics_step_after=step)
        except Cr12LearningContractError as exc:
            self._record_error('settlement', exc)
            return
        self.admission = None
        self.settled += 1
        publication = receipt.admitted_publication
        self._write('reward', dict(block_index=block, transition_key=receipt.transition_key,
            authority_receipt_id=receipt.authority_receipt_id, facts_consume_token=receipt.facts_consume_token,
            admitted_store_version=publication.store_version,
            admitted_transition_generation=publication.transition_generation.item(),
            contract_version=receipt.contract_version, completed_task_owners=receipt.completed_task_owners,
            physics_step_before=receipt.physics_step_before, physics_step_after=receipt.physics_step_after,
            delta_seconds=receipt.delta_seconds, delta_completion=receipt.delta_completion, team_reward=receipt.team_reward,
            terminated=outcome.terminated.item(), truncated=outcome.truncated.item()))
        if receipt.delta_completion and not (outcome.terminated.item() or outcome.truncated.item()):
            self.pending_open = receipt

    def observe_open(self, bundle, block):
        receipt = self.pending_open
        if receipt is None:
            return
        publication = bundle.evidence_snapshot.source_publication
        state = publication.lifecycle_state
        self._write('next_open', dict(block_index=block, completed_transition_key=receipt.transition_key,
            authority_receipt_id=receipt.authority_receipt_id, facts_consume_token=receipt.facts_consume_token,
            completed_task_owners=receipt.completed_task_owners, store_version=publication.store_version,
            env_id=publication.env_id.item(), episode_generation=publication.episode_generation.item(),
            transition_generation=publication.transition_generation.item(), task_state=state.task_state.tolist(),
            ownership=state.ownership.tolist(), decision_valid_mask=bundle.decision_valid_mask.tolist(),
            available_actions=bundle.available_actions_bool.tolist()))
        self.pending_open = None

    def abort(self, step, reason):
        if self.admission is not None and self.error is None:
            try:
                self.ledger.abort_transition(admission=self.admission, physics_step_after=step, reason=reason)
                self._write('aborted_admission', dict(physics_step_before=self.admission.physics_step_before,
                    physics_step_after=step, reason=reason))
                self.admission = None
            except Cr12LearningContractError as exc:
                self._record_error('abort', exc)

    def terminal(self, history, rebuilt):
        for row in history:
            self._write('terminal_ack', dict(transition_key=(row.env_id, row.episode_generation, row.transition_generation),
                authority_receipt_id=row.authority_receipt_id, facts_consume_token=row.facts_consume_token,
                termination_reason=row.termination_reason, published_store_version=row.published_store_version,
                task_state=row.updated_task_state.tolist(), ownership=row.updated_ownership.tolist(),
                logical_rebuild_count=rebuilt))

    def summary(self):
        return dict(path=self.path.name, settled=self.settled, error=self.error, export_error=self.export_error)

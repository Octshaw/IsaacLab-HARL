"""CPU_SYNTHETIC_PHYSICAL_FEEDBACK: production Camera FSM, Authority, ledger and learner."""
from dataclasses import replace
import subprocess

import pytest
import torch

import test_cr12_shared_requests_camera as camera
from test_cr12_unified_capacity_training import CPUHost, PILOT, PolicyCapacity, TrainingConfig, optimize
from _cr12_bounded_continuous_training import BoundedContinuousTrainingDriver
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import (
    Cr12LearningContractError, Cr12TeamRewardLedgerV1,
)
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_lifecycle_transition_contract import TaskLifecycleState


def test_nearest_first_delivery_with_business_ledger_only():
    """The nonterminal first delivery can be audited before the next OPEN."""
    fixture = camera.SharedCameraFixture(scenario=TrainingConfig.read(PILOT).contract().load_scenario())
    bridge = fixture.bridge
    ledger = Cr12TeamRewardLedgerV1(run_instance_id=bridge.run_instance_id, current_read_port=bridge.domain.current_read_port)
    try:
        decision = fixture.begin()
        assert decision['method'] == 'nearest' and bridge.collection is None
        assert 'behavior_logprob' not in decision and decision['effective'] == [[1, 2]]
        admission = ledger.begin_transition(admitted_publication=bridge.current(), physics_step_before=bridge._last_step)
        fixture.start_capture((1,))
        fixture.data_off((1,))
        assert fixture.team.requests[1].state == 'SUCCEEDED_OFF'
        fixture.intervals()
        row = fixture.finish((1,))
        assert not row['terminal']
        receipt = ledger.complete_transition(admission=admission, outcome=bridge.last_outcome, physics_step_after=row['end_step'])
        assert receipt.result is fixture.team.deliveries[1].result
        assert receipt.completed_task_owners == ((2, 1),)
        assert receipt.team_reward == pytest.approx(0.9996)
        assert bridge.last_result.environment_result[1] is None
        with pytest.raises(Cr12LearningContractError, match='already consumed'):
            ledger.complete_transition(admission=admission, outcome=bridge.last_outcome, physics_step_after=row['end_step'])
        assert ledger.receipts == (receipt,)
    finally:
        fixture.close()


class CompletionHost(CPUHost):
    """Stagger feedback across D12s for a binding chosen by the real Actors."""
    def block(self, episode):
        fixture = self.fixture
        bridge = fixture.bridge
        decision = fixture.begin()
        assert decision['method'] == 'bounded_happo' and bridge.solver is bridge.collection is episode
        sample = episode.resolved.receipt.sample
        for r in bridge.robot_ids:
            if sample.decision.decision_valid_mask[0, r, 0]:
                obs = sample.decision.observation.actor_obs[:, r]
                with torch.no_grad():
                    logprob, _, _ = episode.models.actors[r].evaluate_actions(
                        obs, obs.new_zeros((1, *episode.models.rnn_shape)), sample.policy_raw_capacity[:, r],
                        obs.new_ones((1, 1)), sample.historical_capacity_mask[:, r], obs.new_ones((1, 1)))
                torch.testing.assert_close(logprob, sample.behavior_logprob[:, r])
        block = len(bridge.blocks)
        if block == 0:
            binding = next(bridge.adapter.binding_for(r) for r in bridge.robot_ids if bridge.adapter.binding_for(r) is not None)
            self.scanning = binding
            assert bridge.current().lifecycle_state.ownership[0, binding.task_id].item() == binding.robot_id
            fixture.start_capture((binding.robot_id,))
        elif block == 1:
            binding = self.scanning
            assert bridge.adapter.binding_for(binding.robot_id) is binding
            assert fixture.team.requests[binding.robot_id].state == 'WAITING_DATA'
            fixture.data_off((binding.robot_id,))
        fixture.intervals()
        complete = tuple(r for r in bridge.robot_ids if bridge.adapter.binding_for(r) is not None
                         and fixture.team.requests[r].state == 'SUCCEEDED_OFF')
        fixture.finish(complete)
        if complete:
            binding = self.scanning
            archive, = fixture.team.archives
            delivery = archive['receipt']
            assert delivery.binding is binding and archive['custody'] is delivery.pending.custody
            assert archive['ids']['capture_id'] == binding.capture_id and archive['ids']['task_id'] == binding.task_id
            assert delivery.pending.acquired and delivery.pending.custody.rgba.shape == (480, 640, 4)
            assert not delivery.pending.custody.rgba.flags.writeable
            assert delivery.result is episode.reward.result and delivery.authority_receipt_id == episode.reward.authority_receipt_id
            assert bridge.adapter.binding_for(binding.robot_id) is None
            assert bridge.counts['adapter_retire_count'] == bridge.counts['camera_retire_count'] == 1


def test_on_policy_completion_reward_reaches_reviewed_critic(tmp_path, monkeypatch):
    cfg = replace(TrainingConfig.read(PILOT), capacity=[10, 300], horizon=120, rollout=3, updates=1, checkpoint_output=None)
    contract = cfg.contract()
    contract.training_capacity = PolicyCapacity(*cfg.capacity)
    host = CompletionHost(None, tmp_path, contract, {})
    run = BoundedContinuousTrainingDriver.run_update

    def inspect_update(driver, **kwargs):
        tx = run(driver, **kwargs)
        rollout = driver.state.last_update.rollout
        history = rollout.history
        assert rollout.event_result.trace_continue_masks.flatten().tolist() == [1., 1., 1.]
        task = host.scanning.task_id
        receipts = driver.episode.ledger.receipts
        assert [r.delta_completion for r in receipts] == [0, 1, 0]
        assert receipts[1].completed_task_owners == ((task, host.scanning.robot_id),)
        assert [r.team_reward for r in receipts] == pytest.approx([-.0004, .9996, -.0004])
        for i, (row, receipt) in enumerate(zip(history.records, receipts, strict=True)):
            assert row.reward.ledger_receipt is receipt
            assert row.transition_keys[0] == (driver.episode.namespace, *receipt.transition_key)
            torch.testing.assert_close(history.critic_buffer.rewards[i], receipt.rewards[:, 0])
            torch.testing.assert_close(receipt.rewards[:, 0], receipt.rewards[:, 1])
            sample = row.effective.resolver_result.receipt.sample
            for slot, storage in enumerate(history.actor_storages):
                assert storage.sample_present[i].item() == sample.decision.decision_valid_mask[0, slot, 0].item()
            assert not any(s.sample_present[i].item() for s in history.actor_storages[2:])
            assert row.bootstrap_source(0)[0] == 'NEXT_CURRENT'
        next_decision = history.records[1].next_decision
        assert next_decision is history.records[2].effective.resolver_result.receipt.sample.decision
        obs = next_decision.observation
        field = next(b for b in obs.critic_block_layout if b.name == 'task_lifecycle_state')
        status = obs.semantic_share_obs[:, field.start:field.stop].reshape(1, *field.shape)
        assert status[0, task, int(TaskLifecycleState.COMPLETED)].item() == 1
        assert not next_decision.policy_action_mask[:, :, task].any()
        assert tx.transaction_success and driver.state.metadata['last_transaction']['s10']
        return tx

    monkeypatch.setattr(BoundedContinuousTrainingDriver, 'run_update', inspect_update)
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=camera.ROOT, text=True).strip()
    original_threads = torch.get_num_threads()
    try:
        with torch.random.fork_rng(devices=[]):
            optimize(host, None, head, cfg)
        update, = host.updates
        assert update['s10'] and update['critic_slots'] == update['consumed_d12'] == 3
        assert len(set(map(tuple, host.collected_keys))) == 3
        assert update['historical_digest'] == [s['behavior_digest'] for s in host.slots]
        assert [s['intervals'] for s in host.slots] == [12, 12, 12]
        assert host.fixture.bridge.counts['baseline_calls'] == 0
        print('CPU_SYNTHETIC_PHYSICAL_FEEDBACK', 'robot/task', host.scanning.robot_id, host.scanning.task_id,
              'reward', [s['reward'] for s in host.slots], 'actor_samples', update['cumulative_actor_samples'],
              'critic_steps', update['critic_steps'], 'S10', update['s10'])
        for s in host.slots:
            print('D12', s['receipt'], (s['start'], s['end']), 'authority', s['authority_receipt'],
                  'raw', s['behavior']['raw_capacity'][:2], 'logprob', s['behavior']['logprob'][:2],
                  'effective', s['behavior']['effective'], 'delta', s['completions'])
    finally:
        if hasattr(host, 'fixture'):
            host.fixture.close()
        torch.set_num_threads(original_threads)

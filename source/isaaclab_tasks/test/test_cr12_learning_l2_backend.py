"""L2 callback/collector integration with explicitly synthetic CPU physics.

Uses actual canonical authority, HARL models, I1/I2/I3/I4-2, terminal transport,
collector and L1 seal. No Isaac App, CUDA, historical suite or optimization.
"""
from dataclasses import replace
import unittest
from unittest.mock import patch

import torch
from cr12_learning_fixture import FakeLearningHost, module
from _cr12_event_learning_backend import Cr12LearningCollectionV1, build_readonly_valuenorm
from _cr12_learning_l2_profile import PROFILE_NAME

PROFILES = module('assignment_cr12_learning_profile')


class CpuL2Host(FakeLearningHost):
    def __init__(self):
        super().__init__(capacity=840)
        self.case, self.device = PROFILE_NAME, torch.device('cpu')
        self.learning_profile = PROFILES.build_cr12_learning_profile_v1(
            collector_capacity=840, process_transition_limit=840, episode_count=2)
        self.boundary_reads = 0
        self.resource_override = {}

    @property
    def finished(self):
        return self.logical_rebuilds == 2

    @property
    def completed_episode_count(self):
        return self.logical_rebuilds

    def assignment_problem(self):
        return self.problem

    def bind_effective_assignment(self, environment, assignment):
        return self.builder(environment, assignment)

    def validate_learning_decision_boundary(self):
        self.boundary_reads += 1
        if self.domain.terminal_consumer_port.capture_pending_terminal_artifacts():
            raise AssertionError('Old terminal is not ACKed before new I1')

    def learning_counters(self):
        return dict(admitted_resets=self.admitted_resets, logical_rebuilds=self.logical_rebuilds,
            business_transitions=self.complete_transitions, business_physics_ticks=self.step_count,
            setup_physics_ticks=0, completed_episode_count=self.logical_rebuilds)

    def learning_resource_snapshot(self):
        return dict(run_instance_id=self.run_instance_id,
            domain_identity=self.domain.current_read_port.domain_identity,
            current_publication_identity=self.domain.current_read_port.read_current().publication_identity,
            active_requests=sum(self.adapter.binding_for(r) is not None for r in (0, 1)),
            live_bindings=sum(self.adapter.binding_for(r) is not None for r in (0, 1)),
            pending_receipts=sum(self.adapter.pending_result(r) is not None for r in (0, 1)),
            pending_terminal_artifacts=len(self.domain.terminal_consumer_port.capture_pending_terminal_artifacts()),
            cameras_off=self.cameras_off, resources_healthy=self.resources_healthy,
            poisoned=self.partial_abort, **self.resource_override)

    def policy_execution_snapshot(self):
        return dict(evidence='CPU_SYNTHETIC', complete_transitions=self.complete_transitions,
            physics_step=self.step_count, episode_steps=self.episode_steps,
            logical_rebuilds=self.logical_rebuilds)


class TestL2Backend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host = CpuL2Host()
        cls.trace = []
        with patch.object(torch.cuda, 'manual_seed_all', side_effect=AssertionError('CPU must not seed CUDA')):
            cls.backend = Cr12LearningCollectionV1(host=cls.host, facade=cls.host.facade,
                purpose='cpu_test', trace_sink=cls.trace.append)
            cls.result = cls.backend.run()

    def test_one_canonical_route_two_episodes_exact_prefix(self):
        result = self.result
        stats = result['collection_stats']
        length = stats['effective_length']
        self.assertLess(length, 840)
        self.assertEqual(length, 19)
        self.assertEqual(stats['collector_consumptions'], length)
        self.assertEqual(stats['storage_imports'], length)
        self.assertEqual(stats['target_collector_consumptions'], 0)
        self.assertEqual(stats['actor_state_slots'], [length+1, length+1])
        self.assertEqual(result['counters']['admitted_resets'], 1)
        self.assertEqual(result['counters']['logical_rebuilds'], 2)
        self.assertEqual(result['counters']['business_physics_ticks'], length*12)
        self.assertEqual(result['seal']['source_state'], 'SEALED_TRANSFERRED')
        self.assertEqual(result['seal']['target_state'], 'SEALED_READY')
        self.assertEqual(result['seal']['source_kind'], 'cpu_synthetic')

    def test_old_terminal_history_ack_reward_not_new_p2(self):
        histories = self.result['terminal_history']
        self.assertEqual([h['episode_generation'] for h in histories], [0, 1])
        for row in histories:
            self.assertEqual(row['completion_count'], [2, 2])
            self.assertEqual(row['sidecar_critic_dimension'], 143)
            self.assertFalse(row['sidecar_bootstrap_present'])
        self.assertEqual(sum(r.delta_completion for r in self.host.reward_ledger.receipts), 8)
        self.assertEqual(len({(r.episode_generation, task) for r in self.host.reward_ledger.receipts
                             for task, _owner in r.completed_task_owners}), 8)
        self.assertEqual(len(self.backend.route.collector.consumed_terminal_keys), 2)
        self.assertFalse(self.host.domain.terminal_consumer_port.capture_pending_terminal_artifacts())
        for entry in self.backend.journal.entries:
            if entry.receipt.facade_result.terminal_historical_payload:
                self.assertEqual(entry.receipt.next_decision_bundle.evidence_identity.episode_generations,
                                 (entry.reward_receipt.episode_generation+1,))
                self.assertEqual(entry.reward_receipt.admitted_publication.episode_generation.item(),
                                 entry.reward_receipt.episode_generation)

    def test_original_raw_logprob_forced_rows_and_reward_all_retained(self):
        rows = [r for r in self.trace if r['event'] == 'canonical_slot_committed']
        self.assertEqual(len(rows), self.result['collection_stats']['effective_length'])
        self.assertGreater(self.result['collection_stats']['stages']['forced_rows'], 0)
        for row, entry in zip(rows, self.backend.journal.entries):
            self.assertEqual(row['raw_action'], entry.receipt.proposal_envelope.action_ids.tolist())
            self.assertEqual(row['behavior_logprob'], entry.receipt.proposal_envelope.action_logprobs.tolist())
            self.assertAlmostEqual(row['reward']['team'][0][0][0],
                                   row['reward']['delta_completion']-.0004, places=6)
            self.assertEqual(row['reward']['team'][0][0], row['reward']['team'][0][1])
            self.assertEqual(row['reward']['physics_step_after']-row['reward']['physics_step_before'], 12)
        entries = self.backend.journal.entries
        for old, new in zip(entries, entries[1:]):
            self.assertIs(old.receipt.next_decision_bundle, new.receipt.decision_bundle)

    def test_readonly_preflight_no_permit_returns_update_or_extra_forward(self):
        guard = self.result['guard']
        self.assertTrue(guard['no_forbidden_operations'])
        self.assertFalse(guard['formal_returns_computed'])
        self.assertFalse(guard['source_returns_flag'])
        self.assertFalse(guard['target_returns_flag'])
        self.assertEqual(guard['actual_critic_forward_calls'], 19)
        self.assertEqual(sum(guard['actual_actor_forward_calls']),
                         self.result['collection_stats']['stages']['policy_rows'])
        self.assertEqual(self.result['preflight']['status'], 'PASS')
        self.assertFalse(self.result['preflight']['execution_permit_requested'])
        self.assertEqual(len(self.result['preflight']['checks']), 10)

    def test_bad_callback_layout_is_rejected_before_physics(self):
        before = self.host.step_count
        with self.assertRaisesRegex(ValueError, 'runner'):
            self.backend.step_proposals(torch.zeros(1, 2, 1), decision=None, layout='agent_env_action')
        self.assertEqual(self.host.step_count, before)

    def test_raw_callback_rejects_cast_loss_nonfinite_and_range(self):
        for value in (float('nan'), float('inf'), .5, -1., 5.):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.backend.step_proposals(torch.full((1, 2, 1), value),
                    decision=None, layout='env_agent_action')
        with self.assertRaises(ValueError):
            self.backend.step_proposals(torch.zeros((1, 2, 1), dtype=torch.int64),
                decision=None, layout='env_agent_action')

    def test_actual_resource_supplier_rechecked_after_seal(self):
        self.host.cameras_off = (False, True)
        try:
            with self.assertRaisesRegex(Exception, 'cameras_off'):
                self.backend.certificate.preflight_reviewed_update(
                    actors=self.backend.models.actors, critic=self.backend.models.critic,
                    live_value_normalizer=self.backend.models.value_normalizer,
                    algo_args=dict(train=self.backend.profile.train_args(19), algo=self.backend.profile.algo_args()))
        finally:
            self.host.cameras_off = (True, True)

    def test_formal_cpu_and_wrong_capacity_rejected_before_reset(self):
        host = CpuL2Host()
        with self.assertRaisesRegex(ValueError, 'cuda:0'):
            Cr12LearningCollectionV1(host=host, facade=host.facade)
        self.assertEqual(host.admitted_resets, 0)
        host.learning_profile = replace(host.learning_profile, collector_capacity=839)
        with self.assertRaisesRegex(ValueError, 'capacity'):
            Cr12LearningCollectionV1(host=host, facade=host.facade, purpose='cpu_test')

    def test_device_copy_registration_regression_without_cuda(self):
        from harl.common.valuenorm import ValueNorm
        # meta forces a device-changing Tensor.to on CPU-only CI. It is not a
        # CUDA execution claim, but reproduces the installed constructor defect.
        broken = ValueNorm(1, device=torch.device('meta'))
        self.assertEqual(broken.state_dict(), {})
        self.assertIs(type(broken.running_mean), torch.Tensor)
        repaired = build_readonly_valuenorm(device='meta')
        self.assertIs(type(repaired), ValueNorm)
        self.assertEqual(set(repaired.state_dict()), {'running_mean', 'running_mean_sq', 'debiasing_term'})
        for name, shape in (('running_mean', (1,)), ('running_mean_sq', (1,)), ('debiasing_term', ())):
            with self.subTest(name=name):
                tensor = getattr(repaired, name)
                self.assertIs(type(tensor), torch.nn.Parameter)
                self.assertEqual(tuple(tensor.shape), shape)
                self.assertEqual(tensor.device.type, 'meta')
                self.assertEqual(tensor.dtype, torch.float32)
                self.assertFalse(tensor.requires_grad)
        self.assertEqual(repaired.tpdv, dict(dtype=torch.float32, device=torch.device('meta')))

    def test_cpu_valuenorm_values_and_readonly_interfaces_unchanged(self):
        value = build_readonly_valuenorm(device='cpu')
        self.assertFalse(value.training)
        self.assertTrue(all(not bool(t.any()) for t in value.state_dict().values()))
        original = {k: t.clone() for k, t in value.state_dict().items()}
        with patch.object(value, 'update', side_effect=AssertionError('No ValueNorm update')):
            probe = torch.tensor([[0.], [1.]], dtype=torch.float32)
            self.assertTrue(torch.allclose(value.denormalize(value.normalize(probe)), probe))
        self.assertTrue(all(torch.equal(original[k], t) for k, t in value.state_dict().items()))


if __name__ == '__main__':
    unittest.main(verbosity=2)

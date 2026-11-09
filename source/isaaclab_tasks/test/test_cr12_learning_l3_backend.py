"""Actual canonical CPU collection/data gates with explicitly fake physics.

No App, CUDA, formal seed, optimizer or full CPU learning transaction. Reuses
the real host-facing collection implementation and installed fresh CPU models.
"""
from dataclasses import replace
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from cr12_learning_fixture import FakeLearningHost, module
from test_cr12_learning_l2_backend import CpuL2Host
from _cr12_event_learning_backend import Cr12LearningCollectionV1
from _cr12_event_learning_update_backend import (
    Cr12L3CollectionV1, UpdateNumericalAudit, validate_training_data,
    tensor_statistics, _plain, verify_source_authority, optimizer_summary,
    run_cr12_learning_update_backend, _failure_plain)
from _cr12_learning_l3_profile import build_learning_profile, PROFILE_NAME


class CpuL3Host(CpuL2Host):
    def __init__(self):
        FakeLearningHost.__init__(self, capacity=2048)
        self.case, self.device = PROFILE_NAME, torch.device('cpu')
        self.learning_profile = build_learning_profile()
        self.boundary_reads = 0
        self.resource_override = {}

    @property
    def finished(self):
        return self.logical_rebuilds == 8


class TestL3Backend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.host = CpuL3Host()
        cls.trace = []
        with patch.object(torch.cuda, 'manual_seed_all', side_effect=AssertionError('CPU seed must stay CPU')):
            cls.collection = Cr12L3CollectionV1(host=cls.host, facade=cls.host.facade,
                purpose='cpu_test', trace_sink=cls.trace.append)
            cls.result = cls.collection.run()
        cls.cert = cls.collection.certificate

    def test_k8_canonical_fresh_models_gate_and_complete_actor_rows(self):
        result = validate_training_data(self.cert)
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(len(result['episodes']), 8)
        self.assertEqual(sum(row['completions'] for row in result['episodes']), 32)
        self.assertEqual(sum(row['robot_unavailable_events'] for row in result['episodes']), 0)
        for row in result['per_actor']:
            self.assertGreaterEqual(row['active_dvm_rows'], 16)
            self.assertEqual(row['task_proposals'], 16)
            self.assertGreaterEqual(row['multiple_task_candidates'], 8)
            self.assertGreater(row['forced_rows'], 0)
        self.assertEqual(self.result['models']['profile'], PROFILE_NAME)
        self.assertEqual(self.result['models']['seed'], 12345)
        self.assertEqual(self.result['guard']['optimizer_steps'], 0)
        self.assertFalse(self.result['guard']['formal_returns_computed'])

    def test_declared_k_capacity_and_real_counters_reject(self):
        for certificate in (
            replace(self.cert, completed_episodes=7),
            replace(self.cert, effective_length=self.cert.effective_length+1),
            replace(self.cert, counter_evidence=replace(self.cert.counter_evidence, admitted_resets=8)),
            replace(self.cert, counter_evidence=replace(self.cert.counter_evidence, collector_consumptions=0)),
        ):
            with self.subTest(certificate=certificate.effective_length), self.assertRaises(Exception):
                validate_training_data(certificate)

    def test_missing_duplicate_and_wrong_slot_reject(self):
        for entries in (self.cert.entries[:-1], (self.cert.entries[1],)+self.cert.entries[1:]):
            with self.subTest(length=len(entries)), self.assertRaises(Exception):
                validate_training_data(replace(self.cert, entries=entries))

    def test_finite_reward_value_and_original_team_reward_required(self):
        buffer = self.cert.target_route.critic_buffer
        for name, bad in (('rewards', float('nan')), ('value_preds', float('inf')), ('rewards', 8.)):
            value = getattr(buffer, name)
            original = value[0].clone()
            try:
                value[0].fill_(bad)
                with self.subTest(name=name, bad=bad), self.assertRaises(Exception):
                    validate_training_data(self.cert)
            finally:
                value[0].copy_(original)

    def test_active_dvm_minimum_and_real_task_gate_reject_before_permit(self):
        storage = self.cert.target_route.actor_storages[0]
        original = storage._active_masks.clone()
        try:
            # Deliberate fault injection must reach storage; public reads clone.
            storage._active_masks.zero_()
            with self.assertRaisesRegex(Exception, 'L3_DATA_MINIMUM'):
                validate_training_data(self.cert)
            self.assertEqual(self.cert.target_route.prefix_ownership_state, 'SEALED_READY')
        finally:
            storage._active_masks.copy_(original)

    def test_raw_mask_and_behavior_identity_reject(self):
        storage = self.cert.target_route.actor_storages[0]
        slot = int(storage.decision_valid_masks[:-1].reshape(-1).nonzero()[0])
        original_mask = storage._available_actions[slot].clone()
        original_logprob = storage._action_logprobs[slot].clone()
        try:
            storage._available_actions[slot].zero_()
            with self.assertRaisesRegex(Exception, 'L3_DATA_ACTION_MASK'):
                validate_training_data(self.cert)
            storage._available_actions[slot].copy_(original_mask)
            storage._action_logprobs[slot].sub_(.25)
            with self.assertRaisesRegex(Exception, 'L3_DATA_BEHAVIOR'):
                validate_training_data(self.cert)
        finally:
            storage._available_actions[slot].copy_(original_mask)
            storage._action_logprobs[slot].copy_(original_logprob)

    def test_forced_rows_kept_in_critic_and_reward_timeline(self):
        data = validate_training_data(self.cert)
        total = sum(r['active_dvm_rows']+r['forced_rows'] for r in data['per_actor'])
        self.assertEqual(total, 2*self.cert.effective_length)
        for entry in self.cert.entries:
            self.assertEqual(entry.reward_receipt.physics_step_after-entry.reward_receipt.physics_step_before, 12)
        self.assertEqual(self.cert.target_route.critic_buffer.rewards.shape[0], self.cert.effective_length)

    def test_l2_defaults_remain_separate(self):
        self.assertEqual(Cr12LearningCollectionV1.required_episodes, 2)
        self.assertEqual(Cr12LearningCollectionV1.max_transitions, 840)
        self.assertNotEqual(Cr12LearningCollectionV1.profile_name, Cr12L3CollectionV1.profile_name)
        with self.assertRaisesRegex(ValueError, 'explicit learning-only'):
            Cr12LearningCollectionV1(host=self.host, facade=self.host.facade, purpose='cpu_test')

    def test_reviewed_dataclasses_and_enums_serialize_without_tensor_inventory(self):
        control = module('assignment_event_training_control')
        config = self.collection.preflight.config
        payload = dict(config=config, state=control.B2RUpdateStageV1.S3_UPDATE_PLAN_FROZEN,
            tensor=torch.tensor([1., 2.]), scalar=torch.tensor(.2))
        result = _plain(payload)
        json.dumps(result, allow_nan=False)
        self.assertEqual(result['config']['resolved_T'], self.cert.effective_length)
        self.assertEqual(result['tensor'], [1., 2.])

    def test_optimizer_exact_ownership_and_empty_fresh_state(self):
        models = self.collection.models
        for actor in models.actors:
            summary = optimizer_summary(actor.actor, actor.actor_optimizer)
            self.assertEqual(summary['state_count'], 0)
            with self.assertRaisesRegex(Exception, 'ownership'):
                optimizer_summary(actor.actor, models.critic.critic_optimizer)

    def test_orchestration_uses_reward_ledger_run_identity_before_real_permit(self):
        adapter = module('assignment_cr12_event_training_adapter')
        host = SimpleNamespace(reward_ledger=self.host.reward_ledger,
                               learning_counters=self.host.learning_counters)
        recorder = SimpleNamespace(result={'learning_update_source_authority': {}}, save=lambda: None)
        collection = SimpleNamespace(certificate=self.cert, models=self.collection.models,
                                     run=lambda: self.result)
        with patch('_cr12_event_learning_update_backend.verify_source_authority'), \
                patch('_cr12_event_learning_update_backend.Cr12L3CollectionV1', return_value=collection), \
                patch.object(adapter, 'Cr12ReviewedUpdateBindingV1', side_effect=RuntimeError('stop before permit')) as constructor:
            with self.assertRaisesRegex(RuntimeError, 'stop before permit'):
                run_cr12_learning_update_backend(host=host, facade=self.host.facade, recorder=recorder)
        self.assertEqual(constructor.call_args.kwargs['update_id'],
                         self.host.reward_ledger.run_instance_id + '-cr12-l3-update-0001')
        state = recorder.result['learning_update']['update']
        self.assertFalse(state['mutation_started'])
        self.assertEqual(state['real_permit_count'], 0)
        self.assertIn('partial_state_audit', state)
        self.assertEqual(self.cert.target_route.prefix_ownership_state, 'SEALED_READY')

    def test_source_hash_failure_and_tensor_statistics(self):
        with self.assertRaisesRegex(Exception, 'source authority'):
            verify_source_authority({})
        self.assertFalse(tensor_statistics(torch.tensor([float('nan')]))['finite'])
        self.assertEqual(tensor_statistics(torch.tensor([1., -1.]))['variance'], 1.)
        evidence = _failure_plain({'state': torch.tensor([float('nan'), float('inf'), -float('inf'), 1.])})
        json.dumps(evidence, allow_nan=False)
        self.assertEqual(evidence['state'], [{'nonfinite': 'NaN'}, {'nonfinite': '+Infinity'},
                                            {'nonfinite': '-Infinity'}, 1.])
        with self.assertRaises(ValueError):
            json.dumps(_plain(torch.tensor(float('nan'))), allow_nan=False)

    def test_update_wrappers_reject_unplanned_mutation_and_io_without_executing_it(self):
        state = dict(admission={}, update=dict(real_permit_count=0, transaction_count=0, mutation_started=False))
        audit = UpdateNumericalAudit(self.collection, state, lambda *args: None, {})
        with audit:
            for operation in (lambda: torch.save({}, 'never-created-checkpoint.pt'),
                    lambda: self.collection.models.value_normalizer.update(torch.zeros(2, 1)),
                    lambda: self.collection.models.actors[0].actor_optimizer.step(),
                    lambda: torch.tensor(1., requires_grad=True).backward(),
                    self.cert.target_route.finish_rollout):
                with self.subTest(operation=operation), self.assertRaises(Exception):
                    operation()
        self.assertFalse(state['update']['mutation_started'])
        self.assertEqual(audit.counts['backward'], 0)
        self.assertEqual(audit.counts['actor0_steps'], 0)
        self.assertEqual(audit.counts['valuenorm_updates'], 0)
        snapshot = audit.failure_snapshot()
        json.dumps(_plain(snapshot), allow_nan=False)
        self.assertTrue(all(row['parameter_delta']['l2'] == 0 for row in snapshot['components']))
        self.assertTrue(all(row['adam']['state_count'] == 0 for row in snapshot['components']))


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""C1: real shared bridge/authority/collector; physical samples are SYNTHETIC."""
import copy
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[3]/'scripts/environments'), str(Path(__file__).parent)]
import test_cr12_shared_requests_camera as shared
import torch
from _cr12_demo_spec import current_contract
from _cr12_shared_learning import SharedLearningSession
from _cr12_shared_learning_profile import SharedLearningExecutionContract
from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge
from _cr12_shared_task_scenario import SharedTaskScenario
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_lifecycle_transition_contract import TerminationReason
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_terminal_learner_transport import (
    attach_event_terminal_infos_to_harl_step_v2, capture_event_learner_transition_expectation_v2)


class HorizonLastSlotTests(unittest.TestCase):
    def setUp(self):
        self.contexts = ExitStack()
        self.addCleanup(self.contexts.close)

    def enterContext(self, context):
        return self.contexts.enter_context(context)

    def fixture(self, horizon=24):
        original = SharedTaskScenario.execution_contract
        def short(scenario):
            return dict(original(scenario), business_interval_limit=horizon,
                        business_transition_limit=horizon//12, evaluation_horizon_s=horizon/120)
        self.enterContext(patch.object(SharedTaskScenario, 'execution_contract', short))
        base = current_contract('staggered-multidirection-demo')
        class TestContract:
            BUSINESS_INTERVAL_LIMIT = horizon
            def __getattr__(self, name): return getattr(base, name)
        contract = SharedLearningExecutionContract(TestContract())
        self.contract = contract
        directory = self.enterContext(tempfile.TemporaryDirectory(prefix='cr12-c1-cpu-'))
        f = shared.SharedCameraFixture(scenario=contract.load_scenario(), build_bridge=False)
        session = SharedLearningSession(contract=contract, output_dir=directory,
            source_authority={}, source_kind='cpu_synthetic')
        self.addCleanup(f.close)
        self.addCleanup(session.end_collection)
        f.bridge = MultiRobotLifecycleBridge(run_instance_id='SYNTHETIC_C1',
            problem_provider=f.scenario.assignment_problem, camera_team=f.team,
            on_new_binding=lambda *args: None,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.,
            scenario=f.scenario, proposal_method='happo', learning=session,
            emit=lambda event, **payload: f.events.append((event, payload)))
        # Deterministic legal fixture choices with actual installed Actor logprob.
        # This is a boundary test, not a learned-policy performance claim.
        for robot, actor in enumerate(session.models.actors):
            def select(obs, rnn, masks, available, deterministic=False, actor=actor, robot=robot):
                priority = torch.arange(1, 5, device=available.device)
                if robot == 0: priority = priority.flip(0)
                action = (available[:, :-1].to(torch.int64)*priority).argmax(dim=1, keepdim=True)
                with torch.inference_mode():
                    logprob, _, _ = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
                return action, logprob, rnn.clone()
            self.enterContext(patch.object(actor, 'get_actions', select))
        return f, session

    def test_horizon_after_complete_d12_no_dvm_and_exact_source(self):
        f, s = self.fixture()
        f.begin(); f.intervals(); f.finish()
        self.assertEqual((len(s.ledger.receipts), s.route.collector.consumption_count), (1, 1))
        self.assertFalse(f.bridge.finished)
        bindings = [f.bridge.adapter.binding_for(r) for r in (0, 1)]
        row = f.begin()
        self.assertFalse(any(x[0] for x in row['decision_valid'][0]))
        f.intervals(); last = f.finish()
        self.assertEqual(last['outcome']['terminated'], [False])
        self.assertEqual(last['outcome']['truncated'], [True])
        self.assertEqual((len(s.ledger.receipts), len(s.journal.entries), s.route.collector.consumption_count), (2, 2, 2))
        entry = s.journal.entries[-1]
        record = entry.event_batch.correlation.records[0]
        self.assertEqual(record.termination_reason, int(TerminationReason.TIME_LIMIT))
        self.assertEqual(record.correlation_key.value, s.ledger.receipts[-1].transition_key)
        self.assertEqual(entry.receipt.facade_result.terminal_historical_payload[0].authority_receipt_id,
                         s.ledger.receipts[-1].authority_receipt_id)
        self.assertEqual(entry.receipt.facade_result.terminal_historical_payload[0].facts_consume_token,
                         s.ledger.receipts[-1].facts_consume_token)
        self.assertAlmostEqual(s.ledger.receipts[-1].team_reward, -.0004)
        self.assertIsNone(entry.receipt.next_decision_bundle)
        self.assertEqual(f.bridge.counts['logical_rebuild_count'], 0)
        self.assertEqual(f.bridge.counts['terminal_ack_count'], 1)
        self.assertIsNone(f.bridge.failure)
        self.assertFalse(s.route.poisoned)
        self.assertFalse(s.ledger.poisoned)
        self.assertEqual(len(s.probes), 2)
        for r in (0, 1):
            self.assertIs(f.bridge.adapter.binding_for(r), bindings[r])
            storage = s.route.actor_storages[r]
            self.assertFalse(bool(storage.decision_valid_masks[1].any()))
            self.assertIsNone(storage.decision_bundle_refs[2])
        self.assertFalse(bool(f.bridge.last_outcome.result.completed_tasks.any()))
        self.assertFalse(bool(f.bridge.last_outcome.result.released_tasks.any()))
        self.assertFalse(bool(f.bridge.last_outcome.result.new_failed_pairs.any()))
        self.assertEqual(f.bridge.administrative_horizon['collector_committed'], 2)
        self.assertTrue(torch.equal(s.route.critic_buffer.share_obs[2], record.bootstrap_critic_obs.unsqueeze(0)))
        old = record.bootstrap_critic_obs.clone()
        returned_copy = record.bootstrap_critic_obs
        returned_copy.zero_()
        self.assertTrue(torch.equal(old, record.bootstrap_critic_obs))
        with self.assertRaises(Exception): s.journal.complete_collect_step(f.bridge.last_result)
        with self.assertRaises(Exception): f.finish()
        self.assertEqual((len(s.ledger.receipts), len(s.journal.entries), s.route.collector.consumption_count), (2, 2, 2))

    def test_terminal_first_slot_preserves_actual_actor_actions(self):
        f, s = self.fixture(12)
        f.begin(); f.intervals(); f.finish()
        self.assertEqual(s.route.collector.consumption_count, 1)
        self.assertEqual(len(s.probes), 2)
        for r, storage in enumerate(s.route.actor_storages):
            self.assertTrue(bool(storage.decision_valid_masks[0].all()))
            self.assertTrue(torch.equal(storage.action_ids[0], s.journal.entries[0].receipt.proposal_envelope.action_ids[:, r]))

    def test_success_at_horizon_keeps_original_reset_path(self):
        f, s = self.fixture(24)
        for _ in range(2):
            f.begin(); f.start_capture((0, 1)); f.data_off((0, 1)); f.intervals(); f.finish((0, 1))
        self.assertEqual(f.bridge.counts['completion_count'], 4)
        self.assertEqual(f.bridge.last_outcome.terminated.tolist(), [True])
        self.assertEqual(f.bridge.last_outcome.truncated.tolist(), [False])
        self.assertIsNone(f.bridge.administrative_horizon)
        self.assertEqual(f.bridge.counts['terminal_ack_count'], 1)
        self.assertEqual(f.bridge.counts['logical_rebuild_count'], 1)
        self.assertEqual(s.route.collector.consumption_count, 2)
        self.assertIsNotNone(s.journal.entries[-1].receipt.next_decision_bundle)

    def test_rollout_window_is_not_episode_horizon(self):
        f, s = self.fixture(36)
        for _ in range(2): f.begin(); f.intervals(); f.finish()
        # K=2 is only this observation window; no training loop is added.
        entry = s.journal.entries[-1]
        self.assertFalse(bool(entry.receipt.harl_step_result[3].any()))
        self.assertFalse(f.bridge.finished)
        self.assertEqual(f.bridge.counts['logical_rebuild_count'], 0)
        self.assertEqual(entry.receipt.facade_result.terminal_historical_payload, ())
        self.assertIsNotNone(entry.receipt.next_decision_bundle)
        self.assertTrue(all(f.bridge.adapter.binding_for(r) is not None for r in (0, 1)))

    def test_wrong_source_and_terminal_identity_rejected(self):
        f, s = self.fixture(12)
        f.begin(); f.intervals(); f.finish()
        rec = s.journal.entries[0].receipt
        expected = capture_event_learner_transition_expectation_v2(rec.decision_bundle)
        base = (rec.harl_step_result[0], rec.harl_step_result[1], rec.harl_step_result[2],
                rec.harl_step_result[3], [[{}, {}]], rec.harl_step_result[5])
        for field, value in (('episode_generations', (99,)),
                             ('p2_publication_identity', object()),
                             ('expected_transition_generations', (99,))):
            bad = copy.copy(expected)
            object.__setattr__(bad, field, value)
            with self.assertRaises(Exception):
                attach_event_terminal_infos_to_harl_step_v2(harl_step_result=base,
                    facade_result=rec.facade_result, expectation=bad)

    def test_original_runtime_closes_only_after_canonical_commit(self):
        # Reuse the existing common-clock controller/bridge fixture, not a
        # fake Collector. Native IO and plant remain explicitly synthetic.
        import test_cr12_shared_runtime_integration as native
        from _cr12_multi_robot_business_review import BusinessCameraSink
        unused, original_session = self.fixture(24)
        original_session.end_collection()
        with patch.object(native, 'SharedCameraFixture',
                lambda **kw: shared.SharedCameraFixture(scenario=self.contract.load_scenario(), **kw)), \
             patch.object(native, 'CpuProfile', lambda scenario: self.contract), \
             patch.object(native, 'BusinessCameraSink', lambda **kw: BusinessCameraSink(scenario=kw['scenario'], method='happo')):
            f = native.SharedRuntimeFixture()
        self.addCleanup(f.close)
        r = f.runtime
        session = SharedLearningSession(contract=self.contract, output_dir=f.root,
            source_authority={}, source_kind='cpu_synthetic')
        self.addCleanup(session.end_collection)
        r.learning = session
        for _ in range(30):
            f.advance()
            if r.bridge is not None and r.bridge.finished: break
        self.assertIsNone(r.first_failure)
        self.assertEqual(r.bridge.counts['business_intervals'], 24)
        self.assertEqual(session.route.collector.consumption_count, 2)
        self.assertEqual(session.state['status'], 'HORIZON_COLLECTED_NO_UPDATE')
        self.assertFalse(r._complete)
        self.assertIsNone(r.bridge.failure)
        self.assertEqual(f.cpu_journal.event_counts.get('m2_horizon_collection_closed'), 1)
        self.assertEqual(len(session.ledger.receipts), 2)


if __name__ == '__main__': unittest.main(verbosity=2)

"""Targeted A integration; all physical samples/Camera frames here are SYNTHETIC."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_cr12_shared_requests_camera as shared
import torch
from _cr12_demo_spec import current_contract
from _cr12_shared_learning_profile import SharedLearningExecutionContract, build_learning_profile
from _cr12_shared_learning import SharedLearningSession
from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge


class SharedLearningTests(unittest.TestCase):
    def assert_committed_timeline(self, session):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_runtime_facade import EventFacadeProposalStepResult
        entries = session.journal.entries
        self.assertEqual(session.route.collector.consumption_count, len(entries))
        self.assertEqual(session.route.critic_buffer.step, len(entries))
        self.assertEqual(len(session.ledger.receipts), len(entries))
        for index, entry in enumerate(entries):
            rec, reward = entry.receipt, entry.reward_receipt
            self.assertEqual(rec.transition_slot, index)
            self.assertIs(type(rec.facade_result), EventFacadeProposalStepResult)
            self.assertIs(reward, session.ledger.receipts[index])
            self.assertEqual(reward.delta_seconds, .1)
            self.assertAlmostEqual(reward.team_reward, reward.delta_completion-.0004)
            if index:
                self.assertIs(entries[index-1].receipt.next_decision_bundle, rec.decision_bundle)
            for robot, storage in enumerate(session.route.actor_storages):
                self.assertEqual(storage.next_action_slot, len(entries))
                self.assertIs(storage.decision_bundle_refs[index], rec.decision_bundle)
                self.assertIs(storage.decision_bundle_refs[index+1], rec.next_decision_bundle)
                self.assertTrue(torch.equal(storage.action_ids[index], rec.proposal_envelope.action_ids[:, robot]))
                self.assertTrue(torch.equal(storage.action_logprobs[index], rec.proposal_envelope.action_logprobs[:, robot]))
                self.assertTrue(torch.equal(storage.decision_valid_masks[index].bool(), rec.decision_bundle.decision_valid_mask[:, robot]))
                self.assertTrue(torch.equal(storage.available_actions[index].bool(), rec.decision_bundle.available_actions_bool[:, robot]))

    def test_no_claim_then_legal_first_claim(self):
        """Real authority/resolver/runtime, synthetic ports; no native action override."""
        import test_cr12_shared_runtime_integration as native
        from _cr12_multi_robot_business_review import BusinessCameraSink
        contract = SharedLearningExecutionContract(current_contract('staggered-multidirection-demo'))
        with patch.object(native, 'SharedCameraFixture',
                lambda **kw: shared.SharedCameraFixture(scenario=contract.load_scenario(), **kw)), \
             patch.object(native, 'CpuProfile', lambda scenario: contract), \
             patch.object(native, 'BusinessCameraSink', lambda **kw: BusinessCameraSink(scenario=kw['scenario'], method='happo')):
            f = native.SharedRuntimeFixture()
        self.addCleanup(f.close)
        r = f.runtime
        learner = SharedLearningSession(contract=contract, output_dir=f.root,
            source_authority={}, source_kind='cpu_synthetic')
        r.learning = learner
        self.addCleanup(learner.end_collection)
        selected = [1, 4]
        stochastic_calls = [0, 0]
        def fixed(robot):
            actor = learner.models.actors[robot]
            def act(obs, rnn, masks, available, deterministic=False):
                stochastic_calls[robot] += int(not deterministic)
                action = torch.full((len(obs), 1), selected[robot], dtype=torch.int64)
                with torch.inference_mode():
                    logprob, _, _ = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
                return action, logprob, rnn.clone()
            return act
        with patch.object(learner.models.actors[0], 'get_actions', fixed(0)), \
             patch.object(learner.models.actors[1], 'get_actions', fixed(1)):
            for _ in range(13):
                self.assertTrue(f.advance(), r.first_failure)
            idle = r.slots[1]
            self.assertIsNone(idle.binding)
            self.assertIsNone(idle.plan)
            self.assertIsNone(idle.session)
            self.assertIsNone(idle.source_evidence['acceleration_scope'])
            self.assertEqual(idle.carrier_returns, 0)
            selected[1] = 3
            advanced = f.advance()
            self.assertEqual(r.bridge.counts['blocks_completed'], 1)
            self.assertEqual(r.bridge.counts['business_intervals'], 12)
            self.assertEqual(learner.route.collector.consumption_count, 1)
            self.assertEqual(len(learner.ledger.receipts), 1)
            self.assertAlmostEqual(learner.ledger.receipts[0].team_reward, -.0004)
            decision = r.bridge.decisions[-1]
            self.assertTrue(decision['decision_valid'][0][1][0])
            self.assertEqual(decision['raw'][0][1], 3)
            self.assertEqual(decision['effective'][0][1], 3)
            self.assertEqual(idle.binding.task_id, 3)
            self.assertEqual(stochastic_calls, [1, 2])
            self.assertEqual(r.bridge.counts['claim_batches'], 2)
            self.assertEqual(r.bridge.counts['bind_count'], 2)
            self.assertEqual(r.bridge.counts['completion_count'], 0)
            self.assertEqual(r.bridge.counts['terminal_ack_count'], 0)
            self.assertTrue(advanced, r.first_failure)
            self.assertEqual(idle.binding.task_id, 3)
            self.assertEqual(idle.phase, 'ROUTE')
            self.assertIsNotNone(idle.plan)
            self.assertIsNotNone(idle.first_admission)
            self.assertEqual(idle.requests_started, 1)
            binding = idle.binding
            from test_cr12_delayed_first_route import check_delayed_negatives
            check_delayed_negatives(self, r, idle)
            import numpy as np
            np.testing.assert_array_equal(idle.plan['B0_xyzw'], idle.sample['carrier']['pose_xyzw'])
            np.testing.assert_array_equal(idle.plan['A0_pose'], idle.sample['body_poses']['agv'])
            self.assertEqual(idle.route_start, 14)
            self.assertIsNone(idle.session)  # Arm transfer is later than route admission.
            self.assertTrue(f.advance(), r.first_failure)
            self.assertIs(idle.binding, binding)
            self.assertIsNotNone(idle.source_evidence['acceleration_scope'])
            self.assertEqual(idle.requests_started, 1)
            self.assertGreater(idle.carrier_returns, 0)
            self.assertEqual(idle.route_completed, 1)
            self.assertEqual(f.numeric.carrier_counts[1]['consumed'], 1)
            self.assertIsNone(f.numeric.failure)
            self.assertFalse(f.business_review.errors)
            # Both robots now execute: retain full forced-Continue critic slots
            # through the native failure boundary without another Claim/sample.
            begin = r.bridge.facade.begin_resolved_proposals
            zero_claim_begins = []
            def checked_begin(**kwargs):
                before = r.bridge.current()
                version = before.store_version
                bindings = tuple(s.binding for s in r.slots)
                self.assertEqual(kwargs['resolution'].selected_env_ids.numel(), 0)
                result = begin(**kwargs)
                self.assertIs(r.bridge.current(), before)
                self.assertEqual(r.bridge.current().store_version, version)
                self.assertTrue(all(s.binding is b for s,b in zip(r.slots, bindings)))
                self.assertEqual(stochastic_calls, [1, 2])
                zero_claim_begins.append(r.slots[0].sample['clock'][0])
                return result
            with patch.object(type(r.bridge.facade), 'begin_resolved_proposals',
                    new=lambda facade, **kwargs: checked_begin(**kwargs)):
                for _ in range(35):
                    self.assertTrue(f.advance(), r.first_failure)
            self.assertEqual(zero_claim_begins, [26, 38, 50])
            self.assertEqual(stochastic_calls, [1, 2])
            self.assertIs(idle.binding, binding)
            self.assertEqual(len(learner.probes), 3)
            self.assertFalse(any(x[0] for x in r.bridge.decisions[2]['decision_valid'][0]))
            self.assertIsNone(f.numeric.failure)
            self.assertFalse(f.business_review.errors)
            self.assertFalse(f.metrics.errors)
            # IDLE is a phase statistic, not stability/completion evidence.
            self.assertEqual(f.metrics.actual[1]['subtotals']['IDLE']['segments'], 12)
            from _cr12_shared_evaluation_stream import SharedEvaluationSink
            invalid = SharedEvaluationSink(r.scenario)
            invalid.origin = {}; invalid.active[0] = {'task_id': 1}
            invalid.consume(dict(event='m2_interval_phase',source_step=3,source_time=3/120,
                robots={0:dict(phase='INITIAL_AUTHORED')}),dict(journal_sequence=1))
            self.assertTrue(invalid.errors)
        self.assertIsNone(r.first_failure)
        self.assertEqual(r.bridge.counts['blocks_completed'], 4)
        self.assertEqual(learner.route.collector.consumption_count, 4)
        self.assertEqual(len(learner.ledger.receipts), 4)
        self.assert_committed_timeline(learner)
        for entry in learner.journal.entries[2:]:
            self.assertIsNone(entry.receipt.facade_result.claim_artifact)
            self.assertIs(entry.receipt.facade_result.source_publication, entry.receipt.facade_result.post_claim_publication)
            self.assertFalse(bool(entry.receipt.decision_bundle.decision_valid_mask.any()))
        self.assertEqual(r.bridge.counts['claim_batches'], 2)
        self.assertEqual(r.bridge.counts['bind_count'], 2)
        self.assertEqual(r.bridge.counts['completion_count'], 0)
        self.assertEqual(r.bridge.counts['terminal_ack_count'], 0)
        r.bridge.fail(RuntimeError('SYNTHETIC bounded reclaim regression end'))

    def test_initial_no_claim_survives_next_source_and_complete_d12(self):
        """Regression for the sole native attempt's missing initial route scope."""
        import test_cr12_shared_runtime_integration as native
        from _cr12_multi_robot_business_review import BusinessCameraSink
        contract = SharedLearningExecutionContract(current_contract('staggered-multidirection-demo'))
        with patch.object(native, 'SharedCameraFixture',
                lambda **kw: shared.SharedCameraFixture(scenario=contract.load_scenario(), **kw)), \
             patch.object(native, 'CpuProfile', lambda scenario: contract), \
             patch.object(native, 'BusinessCameraSink', lambda **kw: BusinessCameraSink(scenario=kw['scenario'], method='happo')):
            f = native.SharedRuntimeFixture()
        self.addCleanup(f.close)
        r = f.runtime
        learner = SharedLearningSession(contract=contract, output_dir=f.root,
            source_authority={}, source_kind='cpu_synthetic')
        r.learning = learner
        self.addCleanup(learner.end_collection)
        def fixed(actor, task):
            def act(obs, rnn, masks, available, deterministic=False):
                action = torch.full((len(obs), 1), task, dtype=torch.int64)
                with torch.inference_mode():
                    logprob, _, _ = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
                return action, logprob, rnn.clone()
            return act
        with patch.object(learner.models.actors[0], 'get_actions', fixed(learner.models.actors[0], 1)), \
             patch.object(learner.models.actors[1], 'get_actions', fixed(learner.models.actors[1], 4)):
            for _ in range(14):
                self.assertTrue(f.advance(), r.first_failure)
                self.assertIsNone(r.first_failure)
        self.assertEqual(r.bridge.counts['blocks_completed'], 1)
        self.assertEqual(learner.route.collector.consumption_count, 1)
        self.assertEqual(r.bridge.counts['business_intervals'], 12)
        self.assertIsNone(r.slots[1].binding)
        self.assertIsNone(r.slots[1].plan)
        self.assertEqual(r.slots[1].carrier_returns, 0)
        self.assertIsNone(r.slots[1].source_evidence['acceleration_scope'])
        r.bridge.fail(RuntimeError('SYNTHETIC bounded regression end'))

    def test_initial_no_claim_dispatch_and_update_boundary(self):
        from _cr12_multi_robot_runtime import MultiRobotRuntime
        events = []
        runtime = SimpleNamespace(_guard=lambda: None, _business_started=False,
            native_clock=lambda: (2, 2/120), _begin_route=lambda s: events.append('route'),
            _common_geometry=lambda *args: events.append('geometry'),
            bridge=SimpleNamespace(finished=False, block_ready=False,
                set_business_origin=lambda *args: events.append('origin')),
            slots=[SimpleNamespace(robot=r, binding=None, session=None,
                phase='INITIAL_AUTHORED', commands_this_boundary=False) for r in (0, 1)])
        MultiRobotRuntime._dispatch(runtime)
        self.assertEqual(events, ['origin', 'geometry'])
        self.assertTrue(runtime._business_started)
        events.clear()
        def update(*, boundary_check):
            boundary_check(); events.append('update'); boundary_check()
        learner = SimpleNamespace(state={}, update_once=update, persist=lambda: events.append('persist'),
            binding=SimpleNamespace(execution_counts={'reviewed_transaction_returns':1}),
            fail=lambda e: events.append('failure'))
        runtime = SimpleNamespace(_learning_update_pending=True, learning=learner,
            _main_thread=threading.get_ident(), _complete=True, first_failure=None,
            current_boundary_handoff=SimpleNamespace(active=False), _idle_stamp=lambda: {'step':17},
            event=lambda *args, **kwargs: events.append('event'), seal=lambda: events.append('seal'),
            fail=lambda *args, **kwargs: events.append('runtime_failure'))
        MultiRobotRuntime.complete_pending_learning(runtime, entry_update_active=False)
        self.assertEqual(events, ['update', 'persist', 'event', 'seal'])
        MultiRobotRuntime.complete_pending_learning(runtime, entry_update_active=False)
        self.assertEqual(events.count('update'), 1)
        runtime._learning_update_pending=True; runtime.current_boundary_handoff.active=True
        MultiRobotRuntime.complete_pending_learning(runtime, entry_update_active=True)
        self.assertEqual(events.count('update'), 1)
        self.assertEqual(events[-2:], ['failure', 'runtime_failure'])

    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        contract = SharedLearningExecutionContract(current_contract('staggered-multidirection-demo'))
        f = shared.SharedCameraFixture(scenario=contract.load_scenario(), build_bridge=False)
        session = SharedLearningSession(contract=contract, output_dir=temp.name,
            source_authority={}, source_kind='cpu_synthetic')
        self.addCleanup(f.close)
        self.addCleanup(session.end_collection)
        f.bridge = MultiRobotLifecycleBridge(run_instance_id='SYNTHETIC_SHARED_LEARNING',
            problem_provider=f.scenario.assignment_problem, camera_team=f.team,
            on_new_binding=lambda *args: None,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.,
            scenario=f.scenario, proposal_method='happo', learning=session,
            emit=lambda event, **payload: f.events.append((event, payload)))
        return f, session

    def test_current_profile_and_full_async_episode_seal(self):
        f, session = self.fixture()
        self.assertEqual((session.profile.collector_capacity, f.bridge.business_interval_limit), (1715, 20580))
        self.assertEqual(session.profile.camera_lifetime_requests_per_robot, (2, 3))
        # Actual stochastic HAPPO at the fixed seed, synthetic completed D12s.
        # No selection, resampling or alternate-seed search.
        for _ in range(20):
            row = f.begin()
            live = tuple(r for r in (0, 1) if f.bridge.adapter.binding_for(r) is not None)
            if not f.bridge.blocks:
                # Retain a full forced Continue block before synthetic completion.
                f.intervals(); f.finish()
                f.begin()
            if live:
                f.start_capture(live)
                f.data_off(live)
            f.intervals()
            f.finish(live)
            if f.bridge.finished: break
        self.assertTrue(f.bridge.finished)
        self.assert_committed_timeline(session)
        # Inspect every intermediate reallocation, not only final terminal.
        claims = [payload['binding'] for event,payload in f.events if event=='m2_binding']
        self.assertEqual(len(claims), 4)
        self.assertEqual(len({b['claim_token'] for b in claims}), 4)
        self.assertEqual(len({b['capture_id'] for b in claims}), 4)
        self.assertEqual({b['task_id'] for b in claims}, {0,1,2,3})
        self.assertTrue(any(sum(b['robot_id']==r for b in claims)>1 for r in (0,1)))
        completed = set()
        for event,payload in f.events:
            if event=='m2_block_complete':
                tasks = payload['outcome']['completed_tasks'][0]
                for task, value in enumerate(tasks):
                    if value:
                        self.assertNotIn(task, completed)
                        completed.add(task)
            if event=='m2_block_begin':
                for robot in (0,1):
                    for task in completed:self.assertFalse(payload['legal_mask'][0][robot][task])
        self.assertEqual(completed, {0,1,2,3})
        self.assertEqual(f.bridge.counts['camera_retire_count'], 4)
        self.assertEqual(f.bridge.counts['adapter_retire_count'], 4)
        self.assertEqual(sum(bool(e.receipt.harl_step_result[3].all()) for e in session.journal.entries), 1)
        self.assertEqual(f.bridge.counts['terminal_ack_count'], 1)
        self.assertEqual(session.route.collector.consumption_count, len(f.bridge.blocks))
        self.assertEqual(sum(r.delta_completion for r in session.ledger.receipts), 4)
        self.assertTrue(all(r.delta_seconds == .1 for r in session.ledger.receipts))
        from _cr12_multi_robot_business_review import BusinessCameraSink
        from _cr12_multi_robot_bridge import plain
        review = BusinessCameraSink(require_complete=True, scenario=f.scenario, method='happo')
        for i, (event, payload) in enumerate(f.events):
            review.consume(dict(event=event, **plain(payload)), dict(journal_sequence=i))
        review.finish()
        self.assertEqual(review.errors, [])
        cert = session.seal()
        session.data_admission(cert)
        self.assertEqual(cert.effective_length, len(f.bridge.blocks))
        self.assertEqual(cert.source_kind, 'cpu_synthetic')
        self.assertEqual(cert.completed_episodes, 1)
        self.assertIs(cert.source_route, session.route)
        self.assertIsNot(cert.target_route, cert.source_route)
        self.assertEqual(cert.target_route.critic_buffer.episode_length, cert.effective_length)
        self.assertIs(cert.target_route.current_decision_bundle, cert.source_route.current_decision_bundle)
        self.assertAlmostEqual(session.state['reward_sum'], 4-.0004*cert.effective_length)
        # CPU evidence can preflight, never authorize a native update.
        cert.preflight_reviewed_update(actors=session.models.actors, critic=session.models.critic,
            live_value_normalizer=session.models.value_normalizer,
            algo_args=dict(train=session.profile.train_args(cert.effective_length), algo=session.profile.algo_args()))
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_event_training_adapter import Cr12ReviewedUpdateBindingV1
        binding = Cr12ReviewedUpdateBindingV1(certificate=cert, actors=session.models.actors,
            critic=session.models.critic, live_value_normalizer=session.models.value_normalizer,
            repository_head='a'*40, dirty_state_classification='SYNTHETIC_CPU_ONLY',
            repo_source_hashes={'synthetic.py':'b'*64}, installed_harl_source_hashes={'synthetic_harl.py':'c'*64},
            update_id='SYNTHETIC_MOCK_ONLY', order_seed=20261114,
            data_admission_validator=session.data_admission, pre_mutation_observer=lambda x: None,
            post_update_validator=lambda x: None)
        kwargs = []
        binding.acquire_mock_permit_v1(kwargs.append)
        self.assertEqual(kwargs[0]['profile_name'], 'cr12_shared_happo_learning_ab_v1')
        self.assertEqual(binding.progression_state.completed_update_index, 0)
        with self.assertRaises(Exception): binding.execute_once()
        from _cr12_shared_actor_snapshot import save_snapshot, actor_outputs
        save_snapshot(session.output, 'W1', session.models, dict(session.semantics,
            update_state='SYNTHETIC_LOADER_TEST_NO_UPDATE'))
        session.write_probes(actor_outputs(session.models.actors, session.probes))
        command = [sys.executable, '-B', '-X', 'utf8',
            str(shared.ROOT/'scripts/environments/_cr12_shared_actor_snapshot.py'), str(session.output)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        loaded = json.loads((session.output/'independent_cpu_reload_result.json').read_text())
        self.assertEqual(loaded['status'], 'PASS')
        self.assertEqual(loaded['actual_dvm_count'], len(session.probes))

    def test_conflicting_raw_proposals_and_no_claim_retained(self):
        f, session = self.fixture()
        def fixed(actor, action_id):
            def act(obs, rnn, masks, available, deterministic=False):
                action = torch.full((len(obs), 1), action_id, dtype=torch.int64)
                with torch.inference_mode():
                    logprob, _, _ = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
                return action, logprob, rnn.clone()
            return act
        with patch.object(session.models.actors[0], 'get_actions', fixed(session.models.actors[0], 4)), \
             patch.object(session.models.actors[1], 'get_actions', fixed(session.models.actors[1], 4)):
            row = f.begin()
        self.assertEqual(row['raw'], [[4, 4]])
        self.assertEqual(row['effective'], [[-1, -1]])
        f.intervals(); f.finish()
        with patch.object(session.models.actors[0], 'get_actions', fixed(session.models.actors[0], 0)), \
             patch.object(session.models.actors[1], 'get_actions', fixed(session.models.actors[1], 0)):
            row = f.begin()
        self.assertEqual(row['raw'], [[0, 0]])
        self.assertEqual(sum(row['resolution']['winner_mask'][0]), 1)
        self.assertEqual(sorted(row['effective'][0]), [-1, 0])
        f.intervals(); f.finish()
        self.assertEqual([int(s.action_ids[1, 0, 0]) for s in session.route.actor_storages], [0, 0])
        self.assertEqual(len(session.journal.entries), 2)
        self.assert_committed_timeline(session)
        f.bridge.fail(RuntimeError('SYNTHETIC fixture end with retained binding'))
        different, learner = self.fixture()
        with patch.object(learner.models.actors[0], 'get_actions', fixed(learner.models.actors[0], 1)), \
             patch.object(learner.models.actors[1], 'get_actions', fixed(learner.models.actors[1], 3)):
            row = different.begin()
        self.assertEqual(row['decision_valid'], [[[True], [True]]])
        self.assertEqual(row['raw'], [[1, 3]])
        self.assertEqual(row['effective'], [[1, 3]])
        different.intervals(); different.finish()
        self.assert_committed_timeline(learner)
        self.assertEqual(different.bridge.counts['bind_count'], 2)
        different.bridge.fail(RuntimeError('SYNTHETIC distinct initial claims end'))

    def test_pending_once_and_partial_does_not_commit(self):
        f, session = self.fixture()
        f.begin()
        with self.assertRaises(Exception): session.route.begin_collect_step()
        f.intervals(3)
        f.bridge.fail(RuntimeError('SYNTHETIC partial interruption'))
        self.assertEqual(session.route.collector.consumption_count, 0)
        self.assertEqual(len(session.ledger.receipts), 0)
        self.assertTrue(session.ledger.poisoned)
        self.assertFalse((session.output/'W1_actors.pt').exists())


if __name__ == '__main__': unittest.main()

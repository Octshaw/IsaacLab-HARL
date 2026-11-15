"""Targeted C deployment checks. Synthetic IO/forced branch probes are not native proof."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import torch
from _cr12_demo_spec import current_contract
from _cr12_shared_frozen_policy import FrozenW1ExecutionContract, FrozenW1Provider, SOURCE
from _cr12_shared_actor_snapshot import actor_outputs
from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge, plain
import test_cr12_shared_requests_camera as shared

EVIDENCE = {}


class FrozenPolicyTests(unittest.TestCase):
    def provider(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        contract = FrozenW1ExecutionContract(current_contract('staggered-multidirection-demo'))
        provider = FrozenW1Provider(contract=contract, output_dir=temp.name, source_kind='cpu_synthetic')
        self.addCleanup(lambda: provider.finish(complete=False, failure='CPU bounded fixture end'))
        return contract, provider

    def test_real_B_W1_seven_probes_and_mode_isolation(self):
        contract, provider = self.provider()
        reference = json.loads((SOURCE/'actual_dvm_probes.json').read_text())
        prior = json.loads((SOURCE/'independent_cpu_reload_result.json').read_text())
        outputs = actor_outputs(provider.actors, reference['probes'])
        self.assertEqual(len(outputs), 7)
        self.assertEqual(provider.before, prior['snapshots']['W1']['actor_state_sha256'])
        self.assertEqual(provider.before, [
            'ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8',
            '1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848'])
        maximum = 0.
        for probe, expected, actual in zip(reference['probes'], reference['W1'], outputs):
            maximum = max(maximum, max(abs(a-b) for a,b in zip(expected['probabilities'], actual['probabilities'])))
            self.assertEqual(expected['deterministic_action'], actual['deterministic_action'])
            self.assertTrue(probe['available'][actual['deterministic_action']])
            self.assertTrue(all(p == 0. for legal,p in zip(probe['available'],actual['probabilities']) if not legal))
        self.assertLessEqual(maximum, 1e-7)
        self.assertTrue(all(not a.actor.training and not hasattr(a, 'actor_optimizer')
            and not any(p.requires_grad for p in a.actor.parameters()) for a in provider.actors))
        self.assertFalse(any(provider.guard.counts.values()))
        from _cr12_shared_learning_profile import SharedLearningExecutionContract
        self.assertEqual(current_contract('staggered-multidirection-demo').METHOD, 'nearest')
        self.assertEqual(SharedLearningExecutionContract(contract.base).METHOD, 'happo')
        self.assertEqual((contract.METHOD, contract.SHARED_LEARNING), ('frozen_W1', False))
        provider.finish(complete=False)
        self.assertTrue(provider.state['weights_unchanged'])
        EVIDENCE['real_B_reload'] = dict(actual_dvm_count=7, max_probability_error=maximum,
            outputs=outputs, original_source=str(SOURCE), actor_state_sha256=provider.before,
            forbidden_operation_counts=provider.guard.counts, original_B_written=False)

    def test_actual_W1_common_clock_forced_continue_and_reviewer(self):
        import test_cr12_shared_runtime_integration as native
        from _cr12_multi_robot_business_review import BusinessCameraSink
        contract, provider = self.provider()
        with patch.object(native, 'SharedCameraFixture',
                lambda **kw: shared.SharedCameraFixture(scenario=contract.load_scenario(), **kw)), \
             patch.object(native, 'CpuProfile', lambda scenario: contract), \
             patch.object(native, 'BusinessCameraSink',
                lambda **kw: BusinessCameraSink(scenario=kw['scenario'], method='frozen_W1', require_complete=False)):
            f = native.SharedRuntimeFixture()
        self.addCleanup(f.close)
        f.runtime.frozen_policy = provider
        for _ in range(38):
            self.assertTrue(f.advance(), f.runtime.first_failure)
            self.assertIsNone(f.runtime.first_failure)
        self.assertEqual(provider.calls, [1, 1])
        self.assertGreaterEqual(f.runtime.bridge.counts['blocks_completed'], 3)
        self.assertEqual(f.runtime.bridge.counts['bind_count'], 2)
        self.assertIsNone(f.runtime.learning)
        self.assertEqual(f.business_review.errors, [])
        self.assertIsNone(f.numeric.failure)
        self.assertFalse(any(provider.guard.counts.values()))
        EVIDENCE['common_clock'] = dict(actor_calls=provider.calls,
            bridge_counts=dict(f.runtime.bridge.counts), review_errors=f.business_review.errors,
            scope='SYNTHETIC_PLANT_IO_38_STEPS_ORIGINAL_RUNTIME_ACTUAL_W1')
        f.runtime.bridge.fail(RuntimeError('SYNTHETIC bounded test end'))

    def test_synthetic_no_claim_and_conflict_original_resolver(self):
        contract, provider = self.provider()
        f = shared.SharedCameraFixture(scenario=contract.load_scenario(), build_bridge=False)
        self.addCleanup(f.close)
        kwargs = dict(run_instance_id='SYNTHETIC_FROZEN_BRANCHES',
            problem_provider=f.scenario.assignment_problem, camera_team=f.team,
            on_new_binding=lambda *args: None,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.,
            scenario=f.scenario, proposal_method='frozen_W1', frozen_policy=provider,
            emit=lambda event, **payload: f.events.append((event, payload)))
        with self.assertRaises(ValueError): MultiRobotLifecycleBridge(**dict(kwargs, learning=object()))
        f.bridge = MultiRobotLifecycleBridge(**kwargs)
        def forced_branch(actor, action_id):
            # Explicit CPU-only intervention to exercise legal rare branches; no native use.
            def act(obs, rnn, masks, available, deterministic=True):
                self.assertIs(deterministic, True)
                action = torch.full((len(obs), 1), action_id, dtype=torch.int64)
                lp, _, _ = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
                return action, lp, rnn.clone()
            return act
        with patch.object(provider.actors[0], 'get_actions', forced_branch(provider.actors[0], 4)), \
             patch.object(provider.actors[1], 'get_actions', forced_branch(provider.actors[1], 4)):
            no_claim = f.begin()
        self.assertEqual(no_claim['raw'], [[4, 4]])
        self.assertEqual(no_claim['effective'], [[-1, -1]])
        self.assertEqual(f.bridge.counts['bind_count'], 0)
        f.intervals(); f.finish()
        with patch.object(provider.actors[0], 'get_actions', forced_branch(provider.actors[0], 0)), \
             patch.object(provider.actors[1], 'get_actions', forced_branch(provider.actors[1], 0)):
            conflict = f.begin()
        self.assertEqual(conflict['raw'], [[0, 0]])
        self.assertEqual(sum(conflict['resolution']['winner_mask'][0]), 1)
        self.assertEqual(sorted(conflict['effective'][0]), [-1, 0])
        self.assertEqual(f.bridge.counts['bind_count'], 1)
        EVIDENCE['synthetic_branch_interventions'] = dict(no_claim=plain(no_claim), conflict=plain(conflict),
            scope='CPU_ONLY_SCRIPTED_ACTION_BRANCH_TEST_NOT_ACTUAL_W1_BEHAVIOR')
        f.intervals(); f.finish()
        f.bridge.fail(RuntimeError('SYNTHETIC bounded branch test end'))


if __name__ == '__main__': unittest.main()

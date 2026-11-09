"""L2 Host CPU contracts: real authority/reward/Camera FSM, FAKE physics/events.

These tests never establish PhysX path, native sensor, or CUDA qualification.
"""
from __future__ import annotations

from contextlib import ExitStack
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch
import test_cr12_dual_lifecycle_integration as physical
import test_cr12_camera_capture as events
import _cr12_camera_capture as camera
import _cr12_capture_runner as runners
import _cr12_lifecycle_host as hosts
import run_cr12_single_view_capture as entry
from _cr12_policy_profile import PROFILE_NAME as EVAL_CASE

canonical = physical.contracts
Profile = canonical.module('assignment_cr12_learning_profile').Cr12LearningProfileV1


class FakeLearningSession(physical.FakeDualSession):
    """Retained fake controller fields are explicit, not physical evidence."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.controller = SimpleNamespace(_command=torch.zeros(1, 7),
            ee_pos_des=torch.zeros(1, 3), ee_quat_des=torch.zeros(1, 4))
        self.controller_ref = SimpleNamespace(generation=0, previous=np.zeros(6), initial_q=np.zeros(6))


class LearningHostFixture:
    def __init__(self, directory, *, learning=True, quota=None, profile=None, admitted_reset=True):
        self.recorder, self.resources = physical.single.QuietRecorder(), {}
        self.sim, stream = physical.SharedSim(), events.Stream()
        case = hosts.LEARNING_L2_CASE if learning else EVAL_CASE
        self.args = SimpleNamespace(device='cpu', output_dir=Path(directory), integration_case=case)
        self.profile = profile or Profile(collector_capacity=840, episode_count=2, process_transition_limit=840)
        self.runs = []
        for robot in (0, 1):
            rt = events.runtime_fixture()
            rt.stream, rt.source_now = stream, Fraction(2, 120)
            rt.context = SimpleNamespace(get_rendering_event_stream=lambda: stream, get_stage_id=lambda: 7)
            rt.product.path = f'/Render/L2_CPU_R{robot}'
            rt.product_path_for_name = lambda name, p=rt.product.path: p
            rt.prim_exists = lambda path: False
            rt.product_camera_targets = lambda path, r=robot: [f'/World/CR12_{r}/Camera']
            receive = {}
            capture = camera.OwnedCameraCapture.prepare(f'/World/CR12_{robot}/Camera', (4, 3),
                lambda receive=receive: receive, runtime=rt, max_requests=quota if quota is not None else (4 if learning else 2),
                integration_mode=True, product_name=f'L2_CPU_R{robot}', camera_name=f'camera{robot}', observer_name=f'obs{robot}')
            capture.initialize_off()
            self.sim.captures.append(capture)
            self.sim.runtimes.append(rt)
            rec = physical.single.QuietRecorder()
            rec.result['initialization'] = {'before_reset_clock': [0, 0.]}
            self.runs.append(dict(robot_id=robot, recorder=rec, resources={'capture': capture},
                scene={'sim': self.sim, 'robot': object(), 'robot_id': robot, 'root_path': f'/World/CR12_{robot}'},
                initial={'baseline': (2, 2/120)}, receive_context=receive,
                mount_aggregate={'count': 0, 'maximum_position_error_m': 0., 'maximum_orientation_error_rad': 0.},
                initial_camera={}, initial_parameters={}))
        self.host = hosts.CR12IntegrationHost(self.args, None, self.recorder, self.resources, {},
            SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), setup=lambda: self.runs,
            session_factory=FakeLearningSession, instance_specs=physical.entry.instance_specs(),
            cross_checker=lambda *args: dict(logical_pairs=100, coarse_tests=1, coarse_separated=True,
                fine_pairs_checked=0, minimum_axis_gap_m=1., gap_basis='CPU FAKE'),
            learning_profile=self.profile if learning else None)
        d = self.host.domain
        runtime = canonical.S.EventProfileSynchronousRuntimeCoordinator(environment=self.host,
            current_read_port=d.current_read_port, production_claim_port=d.production_claim_port,
            physical_step_admission_port=d.physical_step_admission_port,
            standalone_reset_admission_port=d.standalone_reset_admission_port,
            terminal_consumer_port=d.terminal_consumer_port, fence_read_port=d.interstep_fence_read_port)
        self.facade = canonical.F._compose_event_assignment_runtime_facade(
            resolved_assignment_profile=self.host.profile, runtime_domain=d, synchronous_runtime=runtime)
        if admitted_reset: self.facade.reset()
        self.history = []

    def step(self, *, wait=False):
        h = self.host
        if h.learning: h.validate_learning_decision_boundary()
        state = self.facade.read_current().lifecycle_state
        raw, any_new = [4, 4], False
        for r in (0, 1):
            binding = h.adapter.binding_for(r)
            if binding is not None:
                raw[r] = binding.task_id
            elif not wait:
                available = [t for t in (2*r, 2*r+1) if int(state.task_state[0, t]) == int(canonical.C.TaskLifecycleState.AVAILABLE)]
                if available: raw[r], any_new = available[0], True
        if any_new or wait:
            p = h.assignment_problem()
            decision = self.facade.capture_proposal_decision(feasible_mask=p['feasible_mask'], cost_matrix=p['cost_matrix'])
            result = self.facade.resolve_and_step_proposals(raw_action_ids=h.i([raw]),
                decoded_proposal=h.i([[t if t != 4 else -1 for t in raw]]), decision=decision,
                action_builder=h.bind_effective_assignment)
        else:
            result = self.facade.step_without_new_claim(action_builder=h.bind_effective_assignment)
        self.history.extend(result.terminal_historical_payload)
        return result

    def complete(self):
        for _ in range(840):
            result = self.step()
            if self.host.finished: return result
        raise AssertionError('Bounded fake fixture did not finish')


class LearningL2HostTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.object(entry, 'native_validity', lambda *args: {'CPU_FAKE': True}))
        self.stack.enter_context(patch.object(runners, 'actual_camera_pose',
            lambda *args, **kwargs: {'position_error_m': 0., 'orientation_error_rad': 0.}))

    def tearDown(self):
        self.stack.close()

    def test_two_complete_episodes_keep_control_camera_clock_and_reward_owners(self):
        f = LearningHostFixture(self.directory)
        h = f.host
        identities = [(id(c.session), id(c.capture), id(c.session.controller), id(c.session.controller_ref)) for c in h._ordered()]
        final = f.complete()
        h.validate_learning_decision_boundary()
        self.assertEqual(len(f.history), 2)
        self.assertEqual(len({row.episode_generation for row in f.history}), 2)
        self.assertEqual(h.completed_episode_count, 2)
        self.assertEqual(identities, [(id(c.session), id(c.capture), id(c.session.controller), id(c.session.controller_ref)) for c in h._ordered()])
        counts = h.learning_counters()
        self.assertEqual((counts['admitted_resets'], counts['logical_rebuilds']), (1, 2))
        self.assertEqual(counts['requests_per_robot'], (4, 4))
        self.assertEqual(counts['episode_requests_per_robot'], (0, 0))
        self.assertEqual(counts['business_physics_ticks'], 12*counts['business_transitions'])
        self.assertEqual(counts['warm_physics_ticks'], 2)
        self.assertEqual((counts['setup_physics_ticks'], counts['partial_block_ticks']), (0, 0))
        self.assertEqual(len(h.identities), 10)
        self.assertEqual(len(h.requests), 8)
        receipts = h.reward_ledger.receipts
        self.assertEqual(len(receipts), counts['business_transitions'])
        self.assertEqual(sum(r.delta_completion for r in receipts), 8)
        self.assertAlmostEqual(sum(r.team_reward for r in receipts), 8-.004*counts['business_physics_ticks']/120)
        self.assertGreater(receipts[-1].delta_completion, 0)
        self.assertEqual(receipts[-1].episode_generation, f.history[-1].episode_generation)
        rewards = final.environment_result[1]
        self.assertTrue(torch.equal(rewards['cr12_0'], rewards['cr12_1']))
        for rebuild in h.rebuilds[1:]:
            self.assertEqual(rebuild['continuity_before'], rebuild['continuity_after'])
        for c in h._ordered():
            s = c.capture.summary()
            self.assertEqual(s['request_count'], 4)
            self.assertEqual(len(s['retirements']), 4)
            frames = [row['snapshot_metadata']['source_frame'] for row in s['request_history']]
            self.assertEqual(frames, sorted(set(frames)))
            self.assertFalse(s['released'])
        witness = h.learning_resource_snapshot()
        self.assertEqual(witness['phase'], 'open')
        self.assertEqual(witness['pending_terminal_artifacts'], 0)
        self.assertEqual(witness['cameras_off'], (True, True))
        self.assertEqual(witness['resources_healthy'], (True, True))
        self.assertIs(witness['domain_identity'], h.reward_ledger.domain_identity)
        self.assertFalse(witness['poisoned'])
        before = f.sim.steps
        with self.assertRaises(Exception): f.step()
        self.assertEqual(f.sim.steps, before)

    def test_old_eval_remains_zero_reward_and_one_episode(self):
        f = LearningHostFixture(self.directory, learning=False)
        final = f.complete()
        self.assertIsNone(f.host.reward_ledger)
        self.assertEqual(len(f.history), 1)
        self.assertEqual(len(f.host.claims), 4)
        self.assertTrue(all(float(v[0]) == 0. for v in final.environment_result[1].values()))

    def test_no_claim_is_real_time_cost_without_begin_capture(self):
        f = LearningHostFixture(self.directory)
        result = f.step(wait=True)
        self.assertEqual(len(f.host.claims), 0)
        self.assertEqual(f.host.reward_ledger.receipts[-1].delta_completion, 0)
        self.assertAlmostEqual(float(result.environment_result[1]['cr12_0'][0]), -.0004, places=8)
        self.assertEqual(f.host.learning_counters()['business_physics_ticks'], 12)

    def test_partial_sim_step_exception_counts_actual_ticks_and_poisons_reward(self):
        f = LearningHostFixture(self.directory)
        original = f.sim.step
        def failing_step(render=False):
            original(render=render)
            if f.sim.steps == 3: raise RuntimeError('explicit fake physics failure after native clock advanced')
        f.sim.step = failing_step
        with self.assertRaises(Exception): f.step()
        self.assertEqual(f.host.learning_counters()['business_physics_ticks'], 3)
        self.assertEqual(f.host.partial_block_ticks, 3)
        self.assertEqual(f.host.summary()['global_physics_ticks'], 3)
        self.assertEqual(f.recorder.result['completed_physics_steps'], 3)
        self.assertEqual(len(f.host.reward_ledger.receipts), 0)
        self.assertTrue(f.host.reward_ledger.poisoned)
        self.assertEqual(f.host.reward_ledger.abort_evidence[:2], (2, 5))

    def test_first_rebuild_waits_for_real_open_and_ack_before_continuation(self):
        f = LearningHostFixture(self.directory)
        h = f.host
        seen = []
        original = h._logical_rebuild
        def observed_rebuild(outcome):
            original(outcome)
            seen.append(h.domain.interstep_fence_read_port.read().phase.value)
            with self.assertRaises(Exception): h.validate_learning_decision_boundary()
        h._logical_rebuild = observed_rebuild
        while h.completed_episode_count == 0: f.step()
        self.assertEqual(seen, ['step_in_flight'])
        self.assertFalse(h.finished)
        self.assertTrue(h._learning_continuation_pending)
        self.assertEqual(len(f.history), 1)
        self.assertEqual(h.domain.terminal_consumer_port.capture_pending_terminal_artifacts(), ())
        before = f.sim.steps
        h.validate_learning_decision_boundary()
        self.assertFalse(h._learning_continuation_pending)
        self.assertEqual(f.sim.steps, before)
        self.assertEqual(h.domain.interstep_fence_read_port.read().phase.value, 'open')
        f.step()
        self.assertEqual([c.episode_requests_started for c in h._ordered()], [1, 1])
        self.assertEqual([c.requests_started for c in h._ordered()], [3, 3])

    def test_post_authority_failure_keeps_receipt_but_blocks_normal_slot(self):
        f = LearningHostFixture(self.directory)
        with patch.object(f.host, '_deliver', side_effect=RuntimeError('explicit CPU bookkeeping failure')):
            with self.assertRaises(Exception): f.step(wait=True)
        self.assertEqual(len(f.host.reward_ledger.receipts), 1)
        self.assertIsNotNone(f.host._learning_abort)
        self.assertEqual(len(f.history), 0)
        with self.assertRaises(Exception): f.host.learning_resource_snapshot()
        with self.assertRaises(Exception): f.host.validate_learning_decision_boundary()

    def test_actual_host_backend_fresh_cpu_models_collect_and_exact_seal(self):
        from _cr12_event_learning_backend import Cr12LearningCollectionV1
        f = LearningHostFixture(self.directory, admitted_reset=False)
        trace = []
        with patch.object(torch.cuda, 'manual_seed_all', side_effect=AssertionError('CPU fixture cannot seed CUDA')):
            backend = Cr12LearningCollectionV1(host=f.host, facade=f.facade, purpose='cpu_test', trace_sink=trace.append)
            result = backend.run()
        stats = result['collection_stats']
        length = stats['effective_length']
        self.assertEqual(stats['completed_episodes'], 2)
        self.assertEqual(stats['collector_consumptions'], length)
        self.assertEqual(stats['storage_imports'], length)
        self.assertEqual(stats['target_collector_consumptions'], 0)
        self.assertEqual(stats['actor_state_slots'], [length+1, length+1])
        self.assertEqual(stats['critic_state_slots'], length+1)
        self.assertEqual(result['counters']['admitted_resets'], 1)
        self.assertEqual(result['counters']['logical_rebuilds'], 2)
        self.assertEqual(result['counters']['business_physics_ticks'], length*12)
        self.assertEqual(sum(r.delta_completion for r in f.host.reward_ledger.receipts), 8)
        self.assertEqual(len(backend.route.collector.consumed_terminal_keys), 2)
        self.assertEqual(len(f.host.deliveries), 8)
        self.assertEqual(result['seal']['source_kind'], 'cpu_synthetic')
        self.assertEqual(result['seal']['source_state'], 'SEALED_TRANSFERRED')
        self.assertEqual(result['seal']['target_state'], 'SEALED_READY')
        self.assertEqual(result['preflight']['status'], 'PASS')
        self.assertFalse(result['preflight']['execution_permit_requested'])
        self.assertTrue(result['guard']['no_forbidden_operations'])
        self.assertTrue(result['guard']['weights_unchanged'])
        self.assertTrue(result['guard']['valuenorm_unchanged'])
        self.assertGreater(stats['stages']['forced_rows'], 0)
        slots = [r for r in trace if r['event'] == 'canonical_slot_committed']
        self.assertEqual(len(slots), length)
        self.assertEqual(len(result['terminal_history']), 2)
        for previous, current in zip(backend.journal.entries, backend.journal.entries[1:]):
            self.assertIs(previous.receipt.next_decision_bundle, current.receipt.decision_bundle)

    def test_episode_and_process_reserve_are_independently_enforced(self):
        for limit in ('episode', 'process'):
            with self.subTest(limit=limit), tempfile.TemporaryDirectory() as directory:
                f = LearningHostFixture(directory)
                if limit == 'episode': f.host.episode_steps = 270  # 1800 < required 1812.
                else:
                    f.sim.current_time_step_index += 840*12-1800
                    f.sim.current_time = f.sim.current_time_step_index/120
                with self.assertRaises(Exception): f.step()
                self.assertEqual(f.sim.steps, 0)
                self.assertEqual(len(f.host.reward_ledger.receipts), 0)
                self.assertIsNotNone(f.host._learning_abort)
                self.assertFalse(f.host.finished)

    def test_episode_and_lifetime_request_quotas_are_independent(self):
        for counter, limit in (('episode_requests_started', 2), ('requests_started', 4)):
            with self.subTest(counter=counter), tempfile.TemporaryDirectory() as directory:
                f = LearningHostFixture(directory)
                setattr(f.host.contexts[0], counter, limit)
                with self.assertRaises(Exception): f.step()
                self.assertEqual(f.sim.steps, 0)
                self.assertFalse(f.host.finished)

    def test_busy_deadline_is_abort_not_terminal_or_reward_slot(self):
        f = LearningHostFixture(self.directory)
        f.step()
        f.host.episode_steps = 419
        with self.assertRaises(Exception): f.step()
        self.assertEqual(len(f.host.reward_ledger.receipts), 1)
        self.assertTrue(f.host.reward_ledger.poisoned)
        self.assertEqual(f.host.completed_episode_count, 0)
        self.assertEqual(len(f.history), 0)
        self.assertFalse(f.host.finished)

    def test_resource_supplier_rejects_live_binding(self):
        f = LearningHostFixture(self.directory)
        f.step()
        with self.assertRaises(Exception): f.host.learning_resource_snapshot()

    def test_resource_supplier_reads_off_and_hold_guards(self):
        for corruption in ('camera_on', 'hold_velocity', 'pending_receipt'):
            with self.subTest(corruption=corruption), tempfile.TemporaryDirectory() as directory:
                f = LearningHostFixture(directory)
                if corruption == 'camera_on': f.sim.runtimes[0].product.hydra_texture.updates_enabled = True
                elif corruption == 'hold_velocity': f.host.contexts[0].session.state['dq'][0] = 1.
                else: f.host.adapter._deliveries[0] = object()
                with self.assertRaises(Exception): f.host.learning_resource_snapshot()

    def test_initial_reset_cannot_be_repeated(self):
        f = LearningHostFixture(self.directory)
        with self.assertRaises(Exception): f.facade.reset()
        self.assertEqual(f.host.admitted_reset_count, 1)
        self.assertEqual(f.sim.steps, 0)

    def test_l2_requires_explicit_bounded_profile_and_camera_quota(self):
        with self.assertRaises(Exception): LearningHostFixture(self.directory, profile=Profile())
        with self.assertRaises(Exception): LearningHostFixture(self.directory, quota=2)


if __name__ == '__main__':
    unittest.main()

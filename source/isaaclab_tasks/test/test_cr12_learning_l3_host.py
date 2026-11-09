"""L3 Host contracts: real CPU authority/reward/Camera FSM, explicitly FAKE physics.

No model inference, optimizer, native Camera, PhysX, Kit or CUDA runs here.
"""
from __future__ import annotations

from contextlib import ExitStack
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_cr12_learning_l2_host as previous
import _cr12_learning_l3_profile as profile
import _cr12_runtime_support as support

physical, events = previous.physical, previous.events
hosts, camera, entry = previous.hosts, previous.camera, previous.entry
canonical = previous.canonical
ROOT = Path(__file__).resolve().parents[3]


class LearningL3HostFixture(previous.LearningHostFixture):
    def __init__(self, directory, *, quota=16, case=profile.PROFILE_NAME, learning_profile=None,
                 admitted_reset=True):
        self.recorder, self.resources = physical.single.QuietRecorder(), {}
        self.sim, stream = physical.SharedSim(), events.Stream()
        self.args = SimpleNamespace(device='cpu', output_dir=Path(directory), integration_case=case)
        self.profile = learning_profile if learning_profile is not None else profile.build_learning_profile()
        self.runs = []
        for robot in (0, 1):
            rt = events.runtime_fixture()
            rt.stream, rt.source_now = stream, Fraction(2, 120)
            rt.context = SimpleNamespace(get_rendering_event_stream=lambda: stream, get_stage_id=lambda: 7)
            rt.product.path = f'/Render/L3_CPU_R{robot}'
            rt.product_path_for_name = lambda name, p=rt.product.path: p
            rt.prim_exists = lambda path: False
            rt.product_camera_targets = lambda path, r=robot: [f'/World/CR12_{r}/Camera']
            receive = {}
            capture = camera.OwnedCameraCapture.prepare(f'/World/CR12_{robot}/Camera', (4, 3),
                lambda receive=receive: receive, runtime=rt, max_requests=quota, integration_mode=True,
                product_name=f'L3_CPU_R{robot}', camera_name=f'camera{robot}', observer_name=f'obs{robot}')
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
            session_factory=previous.FakeLearningSession, instance_specs=physical.entry.instance_specs(),
            cross_checker=lambda *args: dict(logical_pairs=100, coarse_tests=1, coarse_separated=True,
                fine_pairs_checked=0, minimum_axis_gap_m=1., gap_basis='L3 CPU FAKE'),
            learning_profile=self.profile)
        domain = self.host.domain
        runtime = canonical.S.EventProfileSynchronousRuntimeCoordinator(environment=self.host,
            current_read_port=domain.current_read_port, production_claim_port=domain.production_claim_port,
            physical_step_admission_port=domain.physical_step_admission_port,
            standalone_reset_admission_port=domain.standalone_reset_admission_port,
            terminal_consumer_port=domain.terminal_consumer_port, fence_read_port=domain.interstep_fence_read_port)
        self.facade = canonical.F._compose_event_assignment_runtime_facade(
            resolved_assignment_profile=self.host.profile, runtime_domain=domain, synchronous_runtime=runtime)
        if admitted_reset:
            self.facade.reset()
        self.history = []

    def complete(self):
        for _ in range(profile.T_MAX):
            result = self.step()
            if self.host.finished:
                return result
        raise AssertionError('Bounded fake K8 fixture did not finish')


class LearningL3HostTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.object(entry, 'native_validity', lambda *args: {'CPU_FAKE': True}))
        self.stack.enter_context(patch.object(previous.runners, 'actual_camera_pose',
            lambda *args, **kwargs: {'position_error_m': 0., 'orientation_error_rad': 0.}))

    def tearDown(self):
        self.stack.close()

    def test_profile_factory_exact_limits_and_inert_import(self):
        config, manifest = profile.build_learning_profile(), profile.profile_manifest()
        self.assertEqual((config.episode_count, config.collector_capacity, config.process_transition_limit), (8, 2048, 2048))
        self.assertEqual((config.episode_transition_limit, config.control_decimation, config.camera_lifetime_requests_per_robot), (420, 12, 16))
        self.assertEqual((manifest['max_business_physics_ticks'], manifest['request_reserve_ticks']), (24576, 1812))
        self.assertEqual((manifest['minimum_effective_actor_rows_per_robot'], manifest['minimum_task_proposals_per_robot'],
                          manifest['minimum_two_task_choices_per_robot']), (16, 8, 4))
        self.assertEqual(manifest['maximum_reviewed_updates'], 1)
        self.assertFalse(manifest['checkpoint_allowed'])
        command = "import sys; sys.path.insert(0,sys.argv[1]); import _cr12_learning_l3_profile as p; assert p.T_MAX==2048; assert not any(k.split('.')[0] in ('torch','isaaclab','omni','isaacsim') for k in sys.modules)"
        result = subprocess.run([sys.executable, '-I', '-B', '-c', command, str(ROOT/'scripts/environments')],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_host_exact_profile_gate_rejects_l2_l3_or_eval_cross_selection(self):
        wrong = [(hosts.LEARNING_L2_CASE, profile.build_learning_profile()),
                 (hosts.LEARNING_L3_CASE, previous.Profile(collector_capacity=840, episode_count=2, process_transition_limit=840)),
                 (previous.EVAL_CASE, profile.build_learning_profile()),
                 (hosts.LEARNING_L3_CASE, previous.Profile(collector_capacity=2047, episode_count=8, process_transition_limit=2048))]
        for case, selected in wrong:
            with self.subTest(case=case, capacity=selected.collector_capacity), self.assertRaises(support.DriveCheckError):
                LearningL3HostFixture(self.directory, case=case, learning_profile=selected, admitted_reset=False)

    def test_l2_and_old_eval_budgets_and_reward_defaults_stay_separate(self):
        l2 = previous.LearningHostFixture(self.directory, admitted_reset=False).host
        legacy = previous.LearningHostFixture(self.directory, learning=False, admitted_reset=False).host
        self.assertEqual((l2.horizon, l2.request_limit, l2.process_transition_limit, l2.lifetime_request_limit), (420, 2, 840, 4))
        self.assertEqual(l2.reward_ledger.max_transitions, 840)
        self.assertEqual((legacy.horizon, legacy.request_limit, legacy.process_transition_limit, legacy.lifetime_request_limit), (420, 2, 420, 2))
        self.assertIsNone(legacy.reward_ledger)

    def test_actual_host_fresh_cpu_k8_collection_seal_and_data_admission(self):
        from _cr12_event_learning_update_backend import Cr12L3CollectionV1, validate_training_data
        import torch
        fixture = LearningL3HostFixture(self.directory, admitted_reset=False)
        trace = []
        with patch.object(torch.cuda, 'manual_seed_all', side_effect=AssertionError('CPU fixture cannot seed CUDA')):
            backend = Cr12L3CollectionV1(host=fixture.host, facade=fixture.facade,
                purpose='cpu_test', trace_sink=trace.append)
            result = backend.run()
            admission = validate_training_data(backend.certificate)
        stats, host = result['collection_stats'], fixture.host
        length = stats['effective_length']
        self.assertEqual(result['models']['seed'], 12345)
        self.assertEqual(result['models']['purpose'], 'cpu_test')
        self.assertEqual(stats['completed_episodes'], 8)
        self.assertEqual((stats['collector_consumptions'], stats['storage_imports'],
                          stats['target_collector_consumptions']), (length, length, 0))
        self.assertEqual(stats['actor_state_slots'], [length+1, length+1])
        self.assertEqual(stats['critic_state_slots'], length+1)
        self.assertEqual((result['counters']['admitted_resets'], result['counters']['logical_rebuilds']), (1, 8))
        self.assertEqual(result['counters']['business_physics_ticks'], length*12)
        self.assertEqual(sum(row.delta_completion for row in host.reward_ledger.receipts), 32)
        self.assertEqual(len(host.deliveries), 32)
        self.assertEqual(len(backend.route.collector.consumed_terminal_keys), 8)
        self.assertEqual(result['seal']['source_kind'], 'cpu_synthetic')
        self.assertEqual(result['seal']['source_state'], 'SEALED_TRANSFERRED')
        self.assertEqual(result['seal']['target_state'], 'SEALED_READY')
        self.assertEqual(result['preflight']['status'], 'PASS')
        self.assertFalse(result['preflight']['execution_permit_requested'])
        self.assertTrue(result['guard']['no_forbidden_operations'])
        self.assertTrue(result['guard']['weights_unchanged'])
        self.assertTrue(result['guard']['valuenorm_unchanged'])
        self.assertEqual(admission['status'], 'PASS')
        self.assertEqual(admission['effective_length'], length)
        self.assertTrue(all(admission['checks'].values()))
        self.assertEqual(host.reward_ledger.run_instance_id, host.args.output_dir.name)
        for row in admission['per_actor']:
            self.assertGreaterEqual(row['active_dvm_rows'], 16)
            self.assertGreaterEqual(row['task_proposals'], 8)
            self.assertGreaterEqual(row['multiple_task_candidates'], 4)
        self.assertEqual(len([row for row in trace if row['event'] == 'canonical_slot_committed']), length)
        for old, new in zip(backend.journal.entries, backend.journal.entries[1:]):
            self.assertIs(old.receipt.next_decision_bundle, new.receipt.decision_bundle)

    def test_eight_fake_episodes_keep_same_resources_exact_reward_and_final_open_ack(self):
        fixture = LearningL3HostFixture(self.directory)
        host = fixture.host
        identities = [(id(c.session), id(c.capture), id(c.session.controller), id(c.session.controller_ref)) for c in host._ordered()]
        fixture.complete()
        host.validate_learning_decision_boundary()
        self.assertEqual(len(fixture.history), 8)
        self.assertEqual(len({row.episode_generation for row in fixture.history}), 8)
        self.assertEqual(identities, [(id(c.session), id(c.capture), id(c.session.controller), id(c.session.controller_ref)) for c in host._ordered()])
        counters = host.learning_counters()
        self.assertEqual((counters['admitted_resets'], counters['logical_rebuilds']), (1, 8))
        self.assertEqual(counters['requests_per_robot'], (16, 16))
        self.assertEqual(counters['episode_requests_per_robot'], (0, 0))
        self.assertEqual(counters['business_physics_ticks'], 12*counters['business_transitions'])
        self.assertLess(counters['business_transitions'], 2048)
        self.assertEqual(counters['partial_block_ticks'], 0)
        self.assertEqual(len(host.identities), 34)
        self.assertEqual(len(host.requests), 32)
        self.assertEqual(host.reward_ledger.max_transitions, 2048)
        self.assertEqual(sum(row.delta_completion for row in host.reward_ledger.receipts), 32)
        self.assertAlmostEqual(sum(row.team_reward for row in host.reward_ledger.receipts),
                               32-.004*counters['business_physics_ticks']/120)
        for rebuild in host.rebuilds[1:]:
            self.assertEqual(rebuild['continuity_before'], rebuild['continuity_after'])
        witness = host.learning_resource_snapshot()
        self.assertEqual(witness['phase'], 'open')
        self.assertEqual(witness['pending_terminal_artifacts'], 0)
        self.assertEqual(witness['cameras_off'], (True, True))
        self.assertEqual(witness['resources_healthy'], (True, True))
        for context in host._ordered():
            summary = context.capture.summary()
            self.assertEqual(summary['request_count'], 16)
            self.assertEqual(len(summary['retirements']), 16)
            frames = [row['snapshot_metadata']['source_frame'] for row in summary['request_history']]
            self.assertEqual(frames, sorted(set(frames)))
            context.capture.release()
            lifecycle = context.capture.summary()['lifecycle']
            for key, expected in (('prepare_calls', 1), ('initialize_calls', 1), ('begin_calls', 16),
                                 ('off_confirmed_count', 16), ('retire_effective_count', 16), ('release_effective_count', 1)):
                self.assertEqual(lifecycle[key], expected)
        before = fixture.sim.steps
        with self.assertRaises(Exception):
            fixture.step()
        self.assertEqual(fixture.sim.steps, before)

    def test_wrong_actual_camera_quota_rejects_the_only_reset(self):
        fixture = LearningL3HostFixture(self.directory, quota=4, admitted_reset=False)
        with self.assertRaises(support.DriveCheckError) as failed:
            fixture.facade.reset()
        self.assertEqual(failed.exception.category, 'learning_camera_budget')
        self.assertEqual(fixture.host.admitted_reset_count, 1)
        self.assertEqual(fixture.sim.steps, 0)

    def test_episode_and_process_reserves_refuse_claim_without_hiding_abort(self):
        for budget in ('episode', 'process'):
            fixture = LearningL3HostFixture(self.directory)
            if budget == 'episode':
                fixture.host.episode_steps = 270  # Only 1800 ticks remain, below unchanged reserve 1812.
            else:
                fixture.sim.current_time_step_index = 2+24576-1800
                fixture.sim.current_time = fixture.sim.current_time_step_index/120
            with self.subTest(budget=budget), self.assertRaises(support.DriveCheckError) as failed:
                fixture.step()
            self.assertEqual(failed.exception.category, 'case_budget' if budget == 'episode' else 'process_budget')
            self.assertEqual(fixture.sim.steps, 0)
            self.assertEqual(len(fixture.host.requests), 0)
            self.assertIsNotNone(fixture.host._learning_abort)
            self.assertFalse(fixture.host.finished)

    def test_camera_sixteen_is_integration_only_and_seventeenth_is_rejected(self):
        runtime = events.runtime_fixture()
        capture = camera.OwnedCameraCapture.prepare('/Camera', (4, 3), runtime=runtime,
            max_requests=16, integration_mode=True)
        capture.initialize_off()
        for number in range(16):
            ids = dict(goal_id=f'g{number}', attempt_id='l3_cpu_fixture', capture_id=f'c{number}')
            capture.begin_capture(ids, {})
            runtime.stream.emit(events.event(frame=100+number, source_time=runtime.source_now+Fraction(1, 10)))
            self.assertIsNotNone(capture.poll_snapshot())
            capture.mark_snapshot_accepted(ids)
            runtime.source_now += 1
            capture.request_off()
            for _ in range(30):
                capture.observe_close()
            receipt = object()
            capture.retire_request(ids, authority_receipt=receipt,
                receipt_validator=lambda value, unused: value is receipt, hold_verified=True)
        with self.assertRaises(camera.CameraCaptureError):
            capture.begin_capture(dict(goal_id='g16', attempt_id='l3_cpu_fixture', capture_id='c16'), {})
        for quota, integration in ((16, False), (15, True), (17, True), (True, True)):
            with self.subTest(quota=quota, integration=integration), self.assertRaises(ValueError):
                camera.OwnedCameraCapture.prepare('/Camera', runtime=runtime, max_requests=quota,
                                                  integration_mode=integration)
        capture.release()

    def test_shared_initializer_extended_quota_requires_exact_named_case(self):
        sentinel = RuntimeError('CPU boundary before native world creation')
        for quota, case, accepted in ((2, previous.EVAL_CASE, True), (4, hosts.LEARNING_L2_CASE, True),
                (16, hosts.LEARNING_L3_CASE, True), (16, hosts.LEARNING_L2_CASE, False),
                (4, hosts.LEARNING_L3_CASE, False), (16, previous.EVAL_CASE, False), (True, profile.PROFILE_NAME, False)):
            with self.subTest(quota=quota, case=case):
                with patch.object(support, 'create_fixed_cr12_world', side_effect=sentinel) as world:
                    with self.assertRaises(RuntimeError) as failed:
                        entry.initialize_dual_capture_runs(SimpleNamespace(integration_case=case), None,
                            physical.single.QuietRecorder(), {}, {}, None, physical.entry.instance_specs(),
                            camera_request_limit=quota)
                    if accepted:
                        self.assertIs(failed.exception, sentinel)
                        world.assert_called_once()
                    else:
                        self.assertIsInstance(failed.exception, support.DriveCheckError)
                        world.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""Actual M2 bridge/Camera chain; native, frames and physical samples SYNTHETIC."""
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

import numpy as np

# Namespace isolation imports actual formal leaf modules, never Kit registration.
import test_cr12_lifecycle_reconnection_bridge as canonical_bootstrap
import test_cr12_camera_capture as camera_q
import _cr12_multi_robot_bridge as B
import _cr12_multi_robot_camera as CM
import _cr12_multi_robot_fixture as fixed
import _cr12_multi_robot_business_review as review
import _cr12_pose_control as pc


class TeamFixture:
    def __init__(self, *, on_binding=None, initialize_camera=True, execution_context=None):
        self.stream = camera_q.Stream()
        self.products, self.targets, self.runtimes = {}, {}, {}
        for robot in (0, 1):
            runtime = camera_q.runtime_fixture()
            runtime.pixels = np.zeros((480, 640, 4), dtype=np.uint8)
            runtime.stream = self.stream
            runtime.context = SimpleNamespace(get_rendering_event_stream=lambda: self.stream, get_stage_id=lambda: 7)
            runtime.product_path_for_name = lambda name: '/Render/'+name
            runtime.prim_exists = lambda path: path in self.products
            runtime.product_camera_targets = lambda path: self.targets.get(path, [])
            runtime.product.path = runtime.product_path_for_name(f'CR12_R{robot}_Capture')
            original = runtime.create_product
            def create(path, resolution, force_new, name, original=original):
                product = original(path, resolution, force_new, name)
                self.products[product.path] = product
                self.targets[product.path] = [path]
                return product
            runtime.create_product = create
            self.runtimes[robot] = runtime
        self.events = []
        self.sample_cache = {}
        self.team = CM.MultiRobotCameraTeam.prepare({r: fixed.paths(r)['camera'] for r in (0, 1)},
            context_providers={r: lambda r=r: dict(robot_id=r, evidence='SYNTHETIC_NATIVE_IMAGE_BOUNDARY') for r in (0, 1)},
            runtimes=self.runtimes, emit=lambda event, **payload: self.events.append((event, payload)))
        if initialize_camera:self.team.initialize_off()
        self.proof_visits = []
        def bind(robot, binding, proof):
            self.proof_visits.append((robot, binding, proof))
            if on_binding is not None: on_binding(robot, binding, proof)
        self.bridge = B.MultiRobotLifecycleBridge(run_instance_id='SYNTHETIC_M2_PRODUCTION_CHAIN',
            problem_provider=fixed.assignment_problem, camera_team=self.team, on_new_binding=bind,
            execution_context=execution_context,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.,
            emit=lambda event, **payload: self.events.append((event, payload)))
        self.frame, self.source, self.wall, self.outer = 100, Fraction(5), 0., 0

    def samples(self, step):
        if step in self.sample_cache: return self.sample_cache[step]
        result = []
        for robot in (0, 1):
            base = np.eye(4); base[:3, 3] = fixed.initial_station(robot)[:3]
            # Explicit synthetic Scanner next to its near goal. No actual FK claim.
            scanner = fixed.world_goal(2*robot).copy(); scanner[0, 3] -= .1
            link = scanner @ np.linalg.inv(pc.scanner_from_ee(np.eye(4)))
            result.append(dict(clock=[step, step/120], source='independent_native_getters',
                evidence='SYNTHETIC_NATIVE_SAMPLE', body_poses={'agv': base, 'link_6': link},
                carrier=dict(identity=dict(prim_paths=[fixed.paths(robot)['carrier']])),
                identity=dict(root_paths=[fixed.paths(robot)['articulation']],
                    carrier_paths=[fixed.paths(robot)['carrier']], source='SYNTHETIC_NATIVE_SAMPLE')))
        self.sample_cache[step] = result
        self.events.append(('m2_source_boundary', dict(samples=result)))
        return result

    def facts(self, step):
        return {r: dict(source_valid=True, budget_ready=True, pending_clear=True, motion_ready=True,
            hold_verified=True, boundary=dict(physics_step=step, physics_time=step/120,
                source_ref=f'SYNTHETIC_{r}_{step}')) for r in (0, 1)}

    def begin(self):
        step = 1 if self.bridge._last_step is None else self.bridge._last_step
        value = self.bridge.begin_block(self.samples(step), self.facts(step))
        if self.bridge._origin is None: self.bridge.set_business_origin(3, 3/120)
        return value

    def intervals(self, count=12):
        for _ in range(count):
            step = self.bridge._last_step+1
            self.bridge.observe_interval(step, step/120, {r: dict(physics_step=step,
                robot_id=r, source_ref=f'SYNTHETIC_{r}_{step}') for r in (0, 1)})

    def start_capture(self, robots):
        self.source += 1; self.wall += .1
        for runtime in self.runtimes.values(): runtime.source_now = self.source
        for robot in robots:
            self.team.start_positioning(robot, self.wall)
            self.team.observe_tick(robot, dict(step=1, controlled_time_s=1/120,
                physics_time_s=self.bridge._last_step/120, pose_reached=True, dq=[0.]*6,
                sample=dict(stable_samples=121, stable_span_s=1., target_position_error_m=0.,
                    target_orientation_error_rad=0.)), updates_enabled=False, now=self.wall)
            self.team.begin_capture(robot, self.wall)

    def data_off(self, robots):
        self.frame += 1; self.source += Fraction(1, 10)
        for robot in robots:
            self.stream.emit(camera_q.event(self.team.owners[robot].product_path, self.frame, self.source))
        for robot in robots:
            self.team.accept_snapshot(robot, now=self.wall)
            self.runtimes[robot].source_now = self.source
            self.team.request_off(robot, self.wall)
        for _ in range(30):
            self.frame += 1; self.source += Fraction(1, 30); self.outer += 1; self.wall += .01
            self.stream.emit(camera_q.event('/Render/SYNTHETIC_VIEWPORT', self.frame, self.source))
            self.stream.emit(camera_q.event('/Render/SYNTHETIC_OTHER_PRODUCT', self.frame, self.source))
            self.team.observe_outer(self.outer, self.wall)

    def finish(self, complete=(), *, boundary_fields=None, **kwargs):
        step = self.bridge._last_step
        boundaries = {r: dict(physics_step=step, holding=True, native_valid=True,
            continuous_hold=True, joint_pending=False) for r in (0, 1)}
        for robot, fields in (boundary_fields or {}).items():
            boundaries[robot].update(fields)
        return self.bridge.finish_block(self.samples(step), boundaries, complete=complete, **kwargs)

    def close(self):
        if not self.bridge.finished and self.bridge.failure is None:
            self.bridge.fail(RuntimeError('SYNTHETIC bounded fixture end'))
        self.team.release()


class MultiRobotBridgeTests(unittest.TestCase):
    def fixture(self, **kwargs):
        fixture = TeamFixture(**kwargs)
        self.addCleanup(fixture.close)
        return fixture

    def test_vnext_unowned_departure_requires_this_receipt_and_each_real_admission(self):
        context=SimpleNamespace(initial_robot_ready=lambda:[True,True],profile=SimpleNamespace(vnext_features=False))
        x=self.fixture(execution_context=context)
        x.begin()
        first_binding=x.bridge.adapter.binding_for(0)
        x.start_capture((0,1)); x.data_off((0,)); x.intervals()
        busy=dict(robot_ready=False,retraction_pending=False)
        pending=dict(robot_ready=False,retraction_pending=True)
        x.finish((0,),boundary_fields={0:pending,1:busy})
        first_receipt=x.bridge.receipts[0]
        with self.assertRaises(RuntimeError):
            x.bridge.require_retraction_write(0,first_receipt)

        decision=x.begin()
        self.assertEqual(decision['effective'],[[-1,2]])
        self.assertIsNone(x.bridge.adapter.binding_for(0))
        first_ak=x.bridge.require_retraction_write(0,first_receipt,step=x.bridge._last_step)
        self.assertIs(first_ak,x.bridge._admission)
        for robot,receipt,step in [(1,first_receipt,x.bridge._last_step),(0,None,x.bridge._last_step),
                                   (0,first_receipt,x.bridge._last_step-1)]:
            with self.assertRaises(RuntimeError):
                x.bridge.require_retraction_write(robot,receipt,step=step)
        with self.assertRaises(RuntimeError):
            x.bridge.require_task_write(0,first_binding)
        x.intervals()
        moving=dict(pending,holding=False,continuous_hold=False,hold_basis='retraction',
                    retraction_feedback_valid=True,control_segment_id='departure:'+first_binding.capture_id)
        x.finish(boundary_fields={0:moving,1:busy})
        x.begin()
        self.assertIsNot(x.bridge.require_retraction_write(0,first_receipt),first_ak)
        x.intervals()
        ready=dict(robot_ready=True,retraction_pending=False,retraction_feedback_valid=True,
                   control_segment_id=moving['control_segment_id'])
        x.finish(boundary_fields={0:ready,1:busy})
        self.assertNotIn(0,x.bridge._retraction_receipts)

        decision=x.begin()
        self.assertEqual(decision['effective'],[[1,2]])
        with self.assertRaises(RuntimeError):
            x.bridge.require_retraction_write(0,first_receipt)
        x.start_capture((0,)); x.data_off((0,)); x.intervals()
        x.finish((0,),boundary_fields={0:pending,1:busy})
        second_receipt=x.bridge.receipts[0]
        self.assertNotEqual(first_receipt.binding.claim_token,second_receipt.binding.claim_token)
        x.begin()
        with self.assertRaises(RuntimeError):
            x.bridge.require_retraction_write(0,first_receipt)
        self.assertIs(x.bridge.require_retraction_write(0,second_receipt),x.bridge._admission)
        x.data_off((1,)); x.intervals()
        reached=dict(robot_ready=True,retraction_pending=False,retraction_feedback_valid=True)
        x.finish((1,),boundary_fields={0:reached,1:reached})
        decision=x.begin()
        self.assertEqual(decision['effective'],[[-1,3]])
        x.start_capture((1,)); x.data_off((1,)); x.intervals()
        final=x.finish((1,),boundary_fields={0:reached,1:reached})
        self.assertTrue(final['terminal'])
        self.assertEqual(x.bridge.counts['logical_rebuild_count'],1)
        self.assertEqual(x.bridge.counts['terminal_ack_count'],1)
        for receipt in (first_receipt,second_receipt):
            with self.assertRaises(RuntimeError):
                x.bridge.require_retraction_write(0,receipt)

    def test_actual_short_async_chain_shared_dual_completion_and_terminal(self):
        x = self.fixture(); first = x.begin()
        self.assertEqual(first['nearest'], [[0, 2]])
        self.assertEqual(first['effective'], [[0, 2]])
        peer = x.bridge.adapter.binding_for(1)
        for robot, binding, proof in x.proof_visits:
            self.assertIs(proof, x.team.proofs[robot])
            self.assertEqual(binding.task_id, proof.candidate_task['task_id'])
        x.start_capture((0, 1)); x.data_off((0,)); x.intervals()
        one = x.finish((0,))
        self.assertEqual(x.team.requests[1].state, 'WAITING_DATA')
        self.assertFalse(one['camera_boundary_facts'][1]['off_confirmed'])
        self.assertTrue(one['camera_boundary_facts'][1]['no_pending_data'])
        x.begin(); self.assertIs(peer, x.bridge.adapter.binding_for(1))
        self.assertEqual(x.bridge.decisions[-1]['effective'], [[1, 2]])
        x.start_capture((0,)); x.data_off((0, 1)); x.intervals()
        dual = x.finish((0, 1))
        self.assertEqual(len(dual['receipts']), 2)
        self.assertIs(x.bridge.receipts[0].result, x.bridge.receipts[1].result)
        x.begin(); self.assertIsNone(x.bridge.adapter.binding_for(0)); x.bridge.require_idle(0)
        x.start_capture((1,)); x.data_off((1,)); x.intervals(); final = x.finish((1,))
        self.assertTrue(final['terminal']); self.assertTrue(x.bridge.finished)
        self.assertEqual(x.bridge.counts['completion_count'], 4)
        self.assertEqual(x.bridge.counts['finalize_count'], 3)
        self.assertEqual(x.bridge.counts['business_intervals'], 36)
        self.assertEqual(x.bridge.counts['terminal_ack_count'], 1)
        self.assertEqual(x.bridge.counts['logical_rebuild_count'], 1)
        self.assertEqual(len(x.team.archives), 4)
        self.assertEqual(len({a['ids']['capture_id'] for a in x.team.archives}), 4)
        self.assertIsNone(x.bridge.last_result.environment_result[1])
        with self.assertRaises(RuntimeError): x.bridge.require_idle(0)

    def test_busy_continuation_and_partial_clock_rejection(self):
        x = self.fixture(); x.begin(); bindings = [x.bridge.adapter.binding_for(r) for r in (0, 1)]
        with self.assertRaises(RuntimeError): x.bridge.observe_interval(4, 4/120, {0: {'physics_step': 4}, 1: {'physics_step': 5}})
        x.intervals(); x.finish(); x.begin()
        self.assertEqual(x.bridge.decisions[-1]['decision_valid'], [[[False], [False]]])
        self.assertEqual(x.bridge.counts['bind_count'], 2)
        for r in (0, 1): self.assertIs(x.bridge.adapter.binding_for(r), bindings[r])
        with self.assertRaises(RuntimeError): x.bridge.require_task_write(0, bindings[1])
        with self.assertRaises(RuntimeError): x.bridge.require_idle(0)

    def test_same_frame_two_products_cross_buffer_rejected(self):
        x = self.fixture(); x.begin(); x.start_capture((0, 1))
        x.frame += 1; x.source += 1
        for r in (0, 1): x.stream.emit(camera_q.event(x.team.owners[r].product_path, x.frame, x.source))
        wrong = x.team.owners[0].poll_snapshot()
        with self.assertRaises(ValueError): x.team.accept_snapshot(1, now=x.wall, snapshot=wrong)
        for r in (0, 1): self.assertIsNotNone(x.team.accept_snapshot(r, now=x.wall))
        self.assertEqual(x.team.requests[0].frame['source_frame'], x.team.requests[1].frame['source_frame'])

    def test_save_failure_after_C_preserves_receipt_and_custody(self):
        x = self.fixture(); x.begin(); x.start_capture((0, 1)); x.data_off((0, 1)); x.intervals()
        def save(robot, receipt): raise OSError('SYNTHETIC disk failure after C')
        with self.assertRaises(OSError): x.finish((0, 1), on_delivery=save)
        self.assertEqual(x.bridge.counts['completion_count'], 2)
        self.assertEqual(len(x.bridge.receipts), 2)
        self.assertEqual(x.bridge.counts['adapter_retire_count'], 0)
        self.assertIsNotNone(x.bridge.adapter.pending_result(0).custody)
        self.assertIsNotNone(x.bridge.failure)

    def test_late_callback_after_C_rejects_retire_without_rollback(self):
        x = self.fixture(); x.begin(); x.start_capture((0, 1)); x.data_off((0, 1)); x.intervals()
        def late(robot, receipt):
            # Actual rendering ingress sees a post-OFF event for the retired-intent
            # product. No authority state or legality function is replaced.
            x.frame += 1; x.source += 1
            x.stream.emit(camera_q.event(x.team.owners[robot].product_path, x.frame, x.source))
        with self.assertRaises(Exception): x.finish((0, 1), on_delivery=late)
        self.assertEqual(x.bridge.counts['completion_count'], 2)
        self.assertEqual(x.bridge.counts['adapter_retire_count'], 0)
        self.assertIsNotNone(x.bridge.receipts[0].pending.custody)

    def test_claim_then_binding_consumer_failure_preserves_claim(self):
        def broken(robot, binding, proof):
            if robot == 1: raise TypeError('SYNTHETIC post-claim slot binding error')
        x = self.fixture(on_binding=broken)
        with self.assertRaises(TypeError): x.begin()
        self.assertEqual(len(x.bridge.births), 2)
        self.assertIsNotNone(x.bridge.adapter.binding_for(0))
        self.assertIsNotNone(x.bridge.adapter.binding_for(1))
        self.assertTrue(x.bridge.writes_closed)
        self.assertEqual(x.bridge.counts['completion_count'], 0)

    def test_preclaim_rejects_known_admission_before_claim(self):
        x = self.fixture(); facts = x.facts(1); facts[1]['budget_ready'] = False
        with self.assertRaises(RuntimeError): x.bridge.begin_block(x.samples(1), facts)
        self.assertEqual(x.bridge.counts['claim_batches'], 0)
        self.assertFalse(x.bridge.births)

    def test_second_guard_revision_change_releases_first_without_C(self):
        x = self.fixture(); x.begin(); x.start_capture((0, 1)); x.data_off((0, 1))
        physical = {r: dict(holding=True, continuous_hold=True, native_valid=True, joint_pending=False) for r in (0, 1)}
        prepared = x.team.prepare_completion((0, 1), physical)
        x.team.owners[1].assert_off('SYNTHETIC intervening owner service')
        with self.assertRaises(Exception):
            with x.team.completion_guard(prepared): self.fail('stale second guard entered')
        self.assertEqual(x.team.owners[0]._completion_guard_entries, x.team.owners[0]._completion_guard_exits)
        self.assertEqual(x.bridge.counts['completion_count'], 0)

    def test_single_C_allows_peer_own_command_pending(self):
        x = self.fixture(); x.begin(); x.start_capture((0, 1)); x.data_off((0,)); x.intervals()
        step = x.bridge._last_step
        boundaries = {r: dict(physics_step=step, holding=True, native_valid=True,
            continuous_hold=True, joint_pending=r == 1) for r in (0, 1)}
        row = x.bridge.finish_block(x.samples(step), boundaries, complete=(0,))
        self.assertEqual(row['complete'], [0])
        self.assertIsNotNone(x.bridge.adapter.binding_for(1))

    def test_original_nearest_dedup_differs_from_independent_conflict_resolution(self):
        # Standalone SYNTHETIC shared-candidate solver case; never injected into
        # the physical partition or actual bridge claim stream.
        cost = B._f([[[.3, .5, 2., 3.], [.2, .6, 2., 3.]]])
        problem = dict(num_envs=1, num_agents=2, num_viewpoints=4, cost_matrix=cost, feasible_mask=B._b([[[True]*4]*2]),
            available_mask=B._b([[[True]*4]*2]))
        self.assertEqual(B.NearestAssignmentSolver().solve(problem).tolist(), [[0, 1]])
        # The formal resolver gets its own legitimate domain/OPEN. Only its
        # captured physical candidate inputs are synthetic, not its authority.
        x = self.fixture()
        x.bridge._samples = x.samples(1)
        x.bridge.facade.reset(); x.bridge.initialized = True
        decision = x.bridge.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
            cost_matrix=cost, available_mask=problem['available_mask'])
        resolution = x.bridge.facade.resolve_proposals(raw_action_ids=B._i([[0, 0]]),
            decoded_proposal=B._i([[0, 0]]), decision=decision)
        self.assertEqual(resolution.conflict_winner_mask.tolist(), [[False, True]])
        self.assertFalse(x.bridge.births)

    def complete_chain(self):
        x = self.fixture(); x.begin(); x.start_capture((0, 1)); x.data_off((0,)); x.intervals(); x.finish((0,))
        x.begin(); x.start_capture((0,)); x.data_off((0, 1)); x.intervals(); x.finish((0, 1))
        x.begin(); x.start_capture((1,)); x.data_off((1,)); x.intervals(); x.finish((1,))
        return x

    def test_incremental_business_camera_actual_chain_recomputes(self):
        x = self.complete_chain(); sink = review.BusinessCameraSink()
        for sequence, (event, payload) in enumerate(x.events, 1):
            sink.consume(dict(event=event, **B.plain(payload)), {'sequence': sequence})
        sink.finish()
        self.assertTrue(sink.summary()['verified'])
        self.assertEqual(sink.summary()['retained_full_source_payloads'], 0)
        self.assertEqual(sink.summary()['retained_request_states'], 2)
        self.evidence = dict(production_chain=x.bridge.counts, independent_sink=sink.summary())

    def test_incremental_reviewer_rejects_wrong_cost_clock_data_and_receipt(self):
        import copy
        x = self.complete_chain()
        for changed in ('cost', 'clock', 'data', 'receipt', 'ownership', 'signals'):
            with self.subTest(changed=changed):
                sink = review.BusinessCameraSink(); mutated = False
                with self.assertRaises(Exception):
                    for sequence, (event, payload) in enumerate(x.events, 1):
                        row = dict(event=event, **copy.deepcopy(B.plain(payload)))
                        if not mutated and changed == 'cost' and event == 'm2_block_begin':
                            row['problem']['cost_matrix'][0][0][0] += .1; mutated = True
                        elif not mutated and changed == 'clock' and event == 'm2_interval':
                            row['source_refs']['1']['physics_step'] += 1; mutated = True
                        elif not mutated and changed == 'data' and event == 'm2_camera_data':
                            row['metadata']['robot_id'] = 1-row['robot_id']; mutated = True
                        elif not mutated and changed == 'receipt' and event == 'm2_receipt':
                            row['receipt']['claim_token'] += 1; mutated = True
                        elif not mutated and changed == 'ownership' and event == 'm2_block_complete':
                            row['outcome']['updated_ownership'][0][0] = 0; mutated = True
                        elif not mutated and changed == 'signals' and event == 'm2_block_complete':
                            row['outcome']['completion_signals'][0][0][0] = False; mutated = True
                        sink.consume(row, {'sequence': sequence})
                    sink.finish()
                self.assertTrue(mutated)


if __name__ == '__main__': unittest.main()

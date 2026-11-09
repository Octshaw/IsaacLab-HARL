"""Production split/bridge CPU checks. Physical intervals and pixels are SYNTHETIC."""
from contextlib import contextmanager
from contextvars import Context
import importlib
from pathlib import Path
import sys
import threading
from types import ModuleType, SimpleNamespace
import unittest

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'source/isaaclab_tasks/isaaclab_tasks'
PREFIX = 'isaaclab_tasks.direct.scan_mobile_manipulator'
for name, path in (('isaaclab_tasks', SOURCE), ('isaaclab_tasks.direct', SOURCE/'direct'),
                   (PREFIX, SOURCE/'direct/scan_mobile_manipulator')):
    if name not in sys.modules:
        package = ModuleType(name); package.__package__ = name; package.__path__ = [str(path)]
        sys.modules[name] = package
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_lifecycle_reconnection_bridge as B


def sample(step):
    base = np.eye(4); ee = np.eye(4); ee[2, 3] = 1.; ee[0, 3] = .1-step/10000
    return dict(clock=[step, step/120], body_poses={'agv': base, 'link_6': ee},
        identity={'source': 'SYNTHETIC_CPU_ONLY'})


def make_bridge(bind=None, emit=None):
    bridge = B.Cr12LifecycleReconnectionBridge(run_instance_id='SYNTHETIC_CPU_ONLY_20261028_FORMAL_SPLIT',
        on_new_binding=bind or (lambda binding: None), emit=emit,
        camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=1.5)
    goal = np.eye(4); goal[2, 3] = 1.
    bridge.start(sample(1), goal, dict(camera_ready=True, initialize_off=True,
        resource_identity_valid=True, budget_ready=True))
    bridge.set_business_origin(3, 3/120)
    return bridge


def intervals(bridge, count=12):
    for step in range(bridge._last_step+1, bridge._last_step+count+1):
        bridge.require_completed_boundary(step)
        bridge.require_task_write(step)
        bridge.observe_completed(step, step/120, f'SYNTHETIC_SOURCE_{step}', 'SYNTHETIC_MOVE')


def boundary(bridge, completed=False):
    return dict(physics_step=bridge._last_step, off_confirmed=True, holding=completed,
        resource_healthy=True, native_valid=True, no_pending_data=not completed, continuous_hold=completed,
        joint_pending=False)


def completion(bridge):
    binding = bridge.binding
    raw = dict(rgba=np.full((3, 4, 4), 31, np.uint8), metadata=dict(fresh=True,
        goal_id=binding.goal_id, capture_id=binding.capture_id, attempt_id=binding.attempt_id,
        rendering_frame=73, source_frame=73, source_time_numerator=73, source_time_denominator=30,
        render_product_path='/SYNTHETIC_ONLY/Product'))
    return bridge.prepare_completion(raw, bridge._last_step, dict(synthetic_cpu_only=True))


@contextmanager
def synthetic_guard():
    """Narrow unit substitute; actual production Camera guard covered separately."""
    yield {'synthetic_guard': True}


class BridgeTests(unittest.TestCase):
    def test_claim_diagnostic_window_is_retained_admission_not_closed_fence(self):
        events = []
        bridge = make_bridge(emit=lambda event, **row: events.append((event, row)))
        claim = next(row for event, row in events if event == 'lifecycle_claim_bound')
        begin = next(row for event, row in events if event == 'lifecycle_block_begin')
        admission = bridge._pending.runtime_pending.admission
        self.assertIsNone(bridge.runtime.read_interstep_fence().window)
        self.assertEqual(claim['window_identity'], id(admission.source_window))
        self.assertEqual(claim['window_identity'], claim['resolution']['source_window_identity'])
        self.assertEqual(claim['window_identity'], begin['window_identity'])
        self.assertEqual(claim['admission_identity'], begin['admission_identity'])
        self.assertNotEqual(claim['window_identity'], id(None))
        self.assertEqual(claim['domain_identity'], id(bridge.domain.current_read_port.domain_identity))
        bridge.fail(RuntimeError('SYNTHETIC diagnostic-only fixture close'))

    def test_integrated_real_camera_guard_and_original_authority(self):
        import test_cr12_completion_evidence_guard as camera_q
        owners = []
        def bind(binding):
            ids = {name: getattr(binding, name) for name in ('goal_id', 'attempt_id', 'capture_id')}
            owners.append((ids, *camera_q.ready_capture(ids)))
        bridge = make_bridge(bind)
        ids, owner, runtime = owners[0]
        self.addCleanup(owner.release)
        intervals(bridge)
        middle = boundary(bridge); middle['no_pending_data'] = False
        self.assertFalse(bridge.finish_block(sample(bridge._last_step), middle))
        self.assertIsNone(bridge.adapter.pending_result())
        intervals(bridge)
        prepared = bridge.prepare_completion(owner.poll_snapshot(), bridge._last_step,
            {'scope': 'SYNTHETIC_CPU actual guard and real authority'})
        eligible = owner.eligible_to_retire(ids, hold_verified=True)
        retired = []
        def retire(receipt):
            retired.append(owner.retire_request(ids, authority_receipt=receipt,
                receipt_validator=lambda received, request: received is bridge.receipt
                    and request == ids and received.binding is bridge.binding,
                hold_verified=True))
        before_log = list(runtime.log)
        self.assertTrue(bridge.finish_block(sample(bridge._last_step), boundary(bridge, True), prepared,
            owner.completion_evidence_guard(ids, expected_revision=eligible['evidence_revision'], hold_verified=True),
            retire))
        self.assertEqual(bridge.counts['completion_count'], 1)
        self.assertEqual(bridge.counts['terminal_ack_count'], 1)
        self.assertEqual(owner.summary()['lifecycle']['retire_effective_count'], 1)
        self.assertEqual(len(retired), 1)
        # Camera retirement uses readback outside guard; pure domain transaction
        # itself cannot call this fixture's Camera/native methods.
        self.assertTrue(runtime.log[:len(before_log)] == before_log)
        self.assertFalse(np.any(bridge.custody.rgba))

    def test_actual_guard_rejects_revision_change_before_C(self):
        import test_cr12_completion_evidence_guard as camera_q
        bridge = make_bridge(); intervals(bridge)
        ids = {name: getattr(bridge.binding, name) for name in ('goal_id', 'attempt_id', 'capture_id')}
        owner, runtime = camera_q.ready_capture(ids); self.addCleanup(owner.release)
        prepared = bridge.prepare_completion(owner.poll_snapshot(), bridge._last_step, {'synthetic': True})
        eligible = owner.eligible_to_retire(ids, hold_verified=True)
        runtime.stream.emit(camera_q.fixture.event(frame=102, source_time=camera_q.Fraction(61, 10)))
        with self.assertRaises(Exception): bridge.finish_block(sample(bridge._last_step), boundary(bridge, True),
            prepared, owner.completion_evidence_guard(ids, expected_revision=eligible['evidence_revision'], hold_verified=True),
            lambda receipt: self.fail('invalid revision must not retire'))
        self.assertEqual(bridge.counts['completion_count'], 0)
        self.assertIsNone(bridge.adapter.pending_result())

    def test_three_blocks_real_authority_receipt_terminal(self):
        bindings, events, retired = [], [], []
        bridge = make_bridge(bindings.append, lambda event, **row: events.append((event, row)))
        original = bridge.binding
        for _ in range(2):
            intervals(bridge)
            self.assertFalse(bridge.finish_block(sample(bridge._last_step), boundary(bridge)))
            self.assertIs(bridge.binding, original)
        intervals(bridge)
        ready = completion(bridge)
        self.assertFalse(ready['custody'].rgba.flags.writeable)
        self.assertTrue(bridge.finish_block(sample(bridge._last_step), boundary(bridge, True),
            ready, synthetic_guard, retired.append))
        self.assertEqual(len(bindings), 1)
        self.assertIs(retired[0], bridge.receipt)
        self.assertIs(bridge.receipt.binding, original)
        self.assertEqual(bridge.counts['completion_count'], 1)
        self.assertEqual(bridge.counts['terminal_ack_count'], 1)
        self.assertEqual(bridge.counts['intermediate_ack_count'], 2)
        self.assertEqual(bridge.counts['continuation_count'], 2)
        self.assertEqual(bridge.counts['business_intervals'], 36)
        begins = [row for event, row in events if event == 'lifecycle_block_begin']
        self.assertEqual([row['is_new'] for row in begins], [True, False, False])
        self.assertEqual(begins[0]['resolution']['requested_task_by_robot'], [[0]])
        self.assertEqual(begins[0]['proposal'], [[0]])
        for row in begins[1:]:
            self.assertEqual(row['route'], 'NO_NEW_CLAIM_CONTINUATION')
            self.assertIsNone(row['proposal']); self.assertIsNone(row['resolution'])
            self.assertEqual(row['effective_assignment'], [[0]])
        self.assertEqual(len({row['admission_serial'] for row in begins}), 3)
        self.assertEqual(len({row['window_serial'] for row in begins}), 3)
        self.assertEqual(bridge.runtime.capture_pending_terminal_artifacts(), ())
        self.assertEqual(bridge.last_outcome.result.episode_generation.tolist(), [0])
        self.assertEqual(bridge.facade.read_current().episode_generation.tolist(), [1])
        self.assertTrue(bool(bridge.receipt.result.completed_tasks[0, 0]))
        self.assertEqual(bridge.receipt.result.updated_ownership.tolist(), [[-1]])
        with self.assertRaises(B.LifecycleReconnectionError): bridge.require_task_write(bridge._last_step)
        self.assertIs(bridge.adapter.ack_authority_delivery(bridge.last_outcome), bridge.receipt)
        with self.assertRaises(Exception): bridge.adapter.retire_request(original, bridge.receipt)

    def test_geometry_cost_uses_actual_not_fixed_zero(self):
        bridge = make_bridge()
        self.assertGreater(float(bridge.assignment_problem()['cost_matrix'][0, 0, 0]), .09)
        bridge.fail(RuntimeError('fixture close'))

    def test_partial_and_duplicate_never_finalize(self):
        for kind in ('partial', 'duplicate', 'gap', 'overflow'):
            with self.subTest(kind=kind):
                bridge = make_bridge(); intervals(bridge, 2 if kind != 'overflow' else 12)
                if kind == 'partial':
                    with self.assertRaises(Exception): bridge.finish_block(sample(bridge._last_step), boundary(bridge))
                else:
                    step = bridge._last_step if kind == 'duplicate' else bridge._last_step+2 if kind == 'gap' else bridge._last_step+1
                    with self.assertRaises(Exception): bridge.require_completed_boundary(step)
                    bridge.fail(RuntimeError('invalid interval'))
                self.assertEqual(bridge.counts['finalize_count'], 0)
                with self.assertRaises(Exception): bridge.facade.read_current()

    def test_pending_at_block_end_needs_next_admission(self):
        bridge = make_bridge(); intervals(bridge)
        bridge.require_task_write(bridge._last_step)
        with self.assertRaises(Exception): bridge.require_completed_boundary(bridge._last_step+1)
        # The rejected actual callback is a fatal outer overflow; a separate valid
        # fixture demonstrates the ordinary prepared-target continuation.
        bridge.fail(RuntimeError('overflow'))
        valid = make_bridge(); intervals(valid)
        valid.require_task_write(valid._last_step)
        valid.finish_block(sample(valid._last_step), boundary(valid))
        valid.require_completed_boundary(valid._last_step+1)
        valid.fail(RuntimeError('fixture close'))

    def test_entry_latch_once_and_wrong_context_poison(self):
        for mode in ('duplicate_entry', 'worker', 'context'):
            with self.subTest(mode=mode):
                bridge = make_bridge(); intervals(bridge)
                errors = []
                def consume():
                    try:
                        if mode == 'duplicate_entry': bridge.validation.validate_physical_step_entry_for_active_call()
                        else: bridge.finish_block(sample(bridge._last_step), boundary(bridge))
                    except BaseException as exc: errors.append(exc)
                if mode == 'worker':
                    worker = threading.Thread(target=consume); worker.start(); worker.join(5)
                    self.assertFalse(worker.is_alive())
                elif mode == 'context': Context().run(consume)
                else: consume()
                self.assertTrue(errors)
                with self.assertRaises(Exception): bridge.facade.read_current()
                bridge.fail(errors[0])

    def test_missing_live_guard_or_false_current_hold_no_C(self):
        for mode in ('guard', 'hold', 'no_pending_data', 'wrong_id', 'joint_pending'):
            with self.subTest(mode=mode):
                bridge = make_bridge(); intervals(bridge); ready = completion(bridge); end = boundary(bridge, True)
                if mode == 'hold': end['holding'] = False
                if mode == 'no_pending_data': end['no_pending_data'] = True
                if mode == 'joint_pending': end['joint_pending'] = True
                if mode == 'wrong_id':
                    raw = dict(rgba=ready['custody'].rgba, metadata={**dict(ready['custody'].metadata), 'goal_id': 'wrong'})
                    bridge.custody = B.RawCaptureCustody(**raw); ready['custody'] = bridge.custody
                with self.assertRaises(Exception): bridge.finish_block(sample(bridge._last_step), end, ready,
                    None if mode == 'guard' else synthetic_guard, lambda receipt: None)
                self.assertEqual(bridge.counts['completion_count'], 0)
                self.assertIsNone(bridge.receipt)

    def test_late_retire_failure_preserves_real_C(self):
        bridge = make_bridge(); intervals(bridge)
        def failed_retire(receipt): raise RuntimeError('SYNTHETIC late Camera error')
        with self.assertRaises(Exception): bridge.finish_block(sample(bridge._last_step), boundary(bridge, True),
            completion(bridge), synthetic_guard, failed_retire)
        self.assertEqual(bridge.counts['completion_count'], 1)
        self.assertIsNotNone(bridge.receipt)
        self.assertEqual(bridge.counts['adapter_retire_count'], 0)
        self.assertEqual(bridge.counts['terminal_ack_count'], 0)
        self.assertTrue(bridge.custody.rgba.size > 0)

    def test_old_sync_default_real_source_fixture(self):
        # The existing direct test host is CPU-only and owns entry/finalize exactly
        # as before. It uses the production synchronous facade entrypoint.
        import test_cr12_lifecycle_execution_adapter as legacy
        host = legacy.FakePhysicsHost()
        decision = host.facade.capture_proposal_decision(feasible_mask=legacy.physical_problem()['feasible_mask'],
            cost_matrix=legacy.physical_problem()['cost_matrix'])
        result = host.facade.resolve_and_step_proposals(raw_action_ids=legacy.i([[0]]),
            decoded_proposal=legacy.i([[0]]), decision=decision, action_builder=host.builder)
        self.assertEqual(host.step_count, 12)
        self.assertEqual(result.admitted_effective_assignment.tolist(), [[0]])
        self.assertIsNone(host.facade._pending_step)

    def test_old_sync_terminal_result_semantics(self):
        import test_cr12_lifecycle_execution_adapter as legacy
        host = legacy.FakePhysicsHost()
        host.claim(0, 'completed')
        result = host.claim(1, 'completed')
        self.assertEqual(len(result.terminal_historical_payload), 1)
        self.assertEqual(host.facade.read_current().episode_generation.tolist(), [1])
        self.assertEqual(host.domain.terminal_consumer_port.capture_pending_terminal_artifacts(), ())

    def test_post_authority_journal_failure_preserves_commit_and_poisons(self):
        def journal(event, **row):
            if event == 'lifecycle_block_complete': raise OSError('SYNTHETIC journal write failure')
        bridge = make_bridge(emit=journal); intervals(bridge)
        with self.assertRaises(OSError): bridge.finish_block(sample(bridge._last_step), boundary(bridge, True),
            completion(bridge), synthetic_guard, lambda receipt: None)
        self.assertEqual(bridge.counts['completion_count'], 1)
        self.assertTrue(bridge.submission['finalize_returned'])
        self.assertIsNotNone(bridge.last_outcome)
        self.assertIsNone(bridge.receipt)
        with self.assertRaises(Exception): bridge.facade.read_current()

    def test_before_claim_and_after_bind_failure_never_authorize_write(self):
        bridge = B.Cr12LifecycleReconnectionBridge(run_instance_id='SYNTHETIC_START_FAILURE',
            on_new_binding=lambda binding: (_ for _ in ()).throw(RuntimeError('SYNTHETIC request constructor failure')),
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=1.5)
        with self.assertRaises(Exception): bridge.require_task_write(2)
        goal = np.eye(4); goal[2, 3] = 1.
        with self.assertRaises(Exception): bridge.start(sample(1), goal, dict(camera_ready=True,
            initialize_off=True, resource_identity_valid=True, budget_ready=True))
        self.assertEqual(bridge.counts['claim_count'], 1)
        self.assertIsNotNone(bridge.last_claim)
        with self.assertRaises(Exception): bridge.require_task_write(2)
        with self.assertRaises(Exception): bridge.facade.read_current()


if __name__ == '__main__': unittest.main(verbosity=2)

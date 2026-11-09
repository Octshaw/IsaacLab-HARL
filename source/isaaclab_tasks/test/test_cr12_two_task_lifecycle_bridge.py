"""Actual N2 bridge and Camera interfaces; physical samples/events are SYNTHETIC."""
from fractions import Fraction
import hashlib
from types import SimpleNamespace
import unittest

import numpy as np

import test_cr12_lifecycle_reconnection_bridge as one
import test_cr12_camera_capture as camera_q
import _cr12_two_task_fixture as fixed

B = one.B


class TwoTaskFixture:
    """Reusable short integration input; canonical authority is never replaced."""
    def __init__(self, *, emit=None):
        self.runtime = camera_q.runtime_fixture()
        self.owner = camera_q.capture.OwnedCameraCapture.prepare('/World/SYNTHETIC_N2/Camera', (4, 3),
            runtime=self.runtime, integration_mode=True, max_requests=2, mobile_request_limit=2,
            track_global_render_opportunities=True, completion_evidence_guard_enabled=True)
        self.owner.initialize_off()
        self.proof_visits = []; self.before_bind = None; self.outer = 0
        self.bridge = B.Cr12LifecycleReconnectionBridge(run_instance_id='SYNTHETIC_FORMAL_TWO_TASK_20261028',
            on_new_binding=self.bind, emit=emit, two_task=True, validate_preclaim=self.validate,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.)

    def proof(self, task_id, sample):
        prior = self.bridge.request_records[-1] if self.bridge.request_records else None
        return self.owner.preclaim_readiness(hold_verified=True,
            boundary=dict(physics_step=int(sample['clock'][0]), physics_time=float(sample['clock'][1]),
                          source_ref=f'SYNTHETIC_N2_SOURCE_{sample["clock"][0]}', Stage='SYNTHETIC_STAGE'),
            candidate_task=dict(task_id=task_id, goal_sha256=fixed.GOAL_SHA256[task_id]),
            previous_receipt=None if prior is None else prior.receipt,
            previous_custody=None if prior is None else prior.custody)

    def validate(self, proof):
        self.proof_visits.append(('before_proposal', proof))
        return self.owner.validate_preclaim_readiness(proof, boundary=proof.boundary, candidate_task=proof.candidate_task)

    def bind(self, binding, proof):
        if self.before_bind is not None: self.before_bind(binding, proof)
        self.proof_visits.append(('after_claim_bind', proof))
        self.owner.bind_request(binding.summary(),
            readiness=proof, boundary=proof.boundary, candidate_task=proof.candidate_task,
            previous_receipt=proof.previous_receipt, previous_custody=proof.previous_custody)

    def start(self):
        sample = one.sample(1); proof = self.proof(0, sample)
        self.bridge.start(sample, fixed.world_goal(0), dict(camera_ready=True, initialize_off=True,
            resource_identity_valid=True, budget_ready=True), preclaim_record=proof)
        self.bridge.set_business_origin(2, 2/120)
        return proof

    def next_task(self, proof=None):
        sample = one.sample(self.bridge._last_step)
        proof = self.proof(1, sample) if proof is None else proof
        self.bridge.begin_next_task(sample, dict(camera_ready=True, resource_identity_valid=True,
            budget_ready=True, source_valid=True, pending_clear=True, motion_ready=True), proof)
        return proof

    def capture(self):
        binding = self.bridge.binding; task = binding.task_id
        ids = {key: getattr(binding, key) for key in ('goal_id', 'attempt_id', 'capture_id')}
        self.runtime.source_now = Fraction(5+5*task)
        self.owner.begin_capture(ids, {'kind': 'SYNTHETIC_POSITIONED_HOLD', 'task': task})
        frame = 101+100*task
        self.runtime.stream.emit(camera_q.event(frame=frame, source_time=self.runtime.source_now+Fraction(1, 10)))
        raw = self.owner.poll_snapshot()
        self.owner.mark_snapshot_accepted(ids)
        self.runtime.source_now += 1
        self.owner.request_off({'kind': 'SYNTHETIC_REQUEST_OFF'})
        for k in range(30):
            self.outer += 1
            self.runtime.stream.emit(camera_q.event('/Viewport/SYNTHETIC', frame=frame+k+1,
                source_time=self.runtime.source_now+Fraction(k+1, 30)))
            self.owner.observe_close_at_outer(self.outer)
        return ids, raw

    def complete(self, *, fail_retire=False):
        bridge = self.bridge
        one.intervals(bridge)
        ids, raw = self.capture()
        prepared = bridge.prepare_completion(raw, bridge._last_step, {'SYNTHETIC_CPU': True})
        eligible = self.owner.eligible_to_retire(ids, hold_verified=True)
        binding = bridge.binding
        def retire(receipt):
            if fail_retire: raise OSError('SYNTHETIC retirement service failure after C')
            return self.owner.retire_request(ids, authority_receipt=receipt, hold_verified=True,
                receipt_validator=lambda received, request: received is bridge.receipt
                    and received.binding is binding and received.pending.custody is bridge.custody and request == ids)
        return bridge.finish_block(one.sample(bridge._last_step), one.boundary(bridge, True), prepared,
            self.owner.completion_evidence_guard(ids, expected_revision=eligible['evidence_revision'], hold_verified=True),
            retire)


class TwoTaskBridgeTests(unittest.TestCase):
    def fixture(self, **kwargs):
        session = TwoTaskFixture(**kwargs); self.addCleanup(session.owner.release)
        return session

    def test_fixed_world_bytes_and_independent_inputs(self):
        expected = ('086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b',
                    '600488100a2c9f58254dfb17abf5acd1a14a1a6b6968a914af8c4d727feb0591')
        for task_id in range(2):
            value = fixed.world_goal(task_id)
            self.assertEqual(hashlib.sha256(value.astype('<f8').tobytes()).hexdigest(), expected[task_id])
            value[:] = 0
            self.assertNotEqual(fixed.world_goal(task_id).sum(), 0)
        self.assertEqual(fixed.station(1)[:3], (.45, .1, .053))

    def test_two_tasks_actual_authority_camera_same_proof_and_final_ack(self):
        events = []
        session = self.fixture(emit=lambda event, **row: events.append((event, row)))
        first_proof = session.start(); bridge = session.bridge
        domain = bridge.domain.current_read_port.domain_identity
        self.assertEqual(bridge.adapter.execution_profile, 'single_m1n2')
        self.assertEqual(bridge.assignment_problem()['feasible_mask'].tolist(), [[[True, True]]])
        one.intervals(bridge)
        self.assertFalse(bridge.finish_block(one.sample(bridge._last_step), one.boundary(bridge)))
        binding0 = bridge.binding
        self.assertFalse(session.complete())
        old = bridge.request_records[0]
        self.assertTrue(bridge.awaiting_next_task); self.assertTrue(bridge.writes_closed)
        self.assertIsNone(bridge._pending)
        self.assertEqual(bridge.facade.read_current().lifecycle_state.task_state.tolist(), [[4, 0]])
        self.assertEqual(bridge.facade.read_current().episode_generation.tolist(), [0])
        self.assertEqual(bridge.counts['logical_rebuild_count'], 0)
        self.assertEqual(bridge.counts['terminal_ack_count'], 0)
        self.assertIs(session.owner.retired_captures()[0].receipt, old.receipt)
        old_bytes = old.custody.rgba.tobytes()
        second_proof = session.next_task()
        self.assertIsNot(bridge.binding, binding0); self.assertFalse(bridge.writes_closed)
        with self.assertRaises(B.LifecycleReconnectionError): bridge.require_task_write(bridge._last_step, binding0)
        self.assertIs(second_proof.previous_receipt, old.receipt)
        self.assertIs(second_proof.previous_custody, old.custody)
        self.assertTrue(session.complete())
        self.assertIs(bridge.domain.current_read_port.domain_identity, domain)
        self.assertEqual(old.custody.rgba.tobytes(), old_bytes)
        self.assertEqual([r.binding.task_id for r in bridge.request_records], [0, 1])
        self.assertEqual(bridge.counts['logical_rebuild_count'], 1)
        self.assertEqual(bridge.counts['terminal_ack_count'], 1)
        self.assertEqual(bridge.counts['completion_count'], 2)
        self.assertEqual(bridge.counts['business_intervals'], 36)
        history = bridge.last_result.terminal_historical_payload[0]
        self.assertEqual(history.updated_task_state.tolist(), [4, 4])
        self.assertEqual(history.completion_count.tolist(), [2])
        self.assertEqual(history.completed_tasks.tolist(), [False, True])
        self.assertEqual(bridge.runtime.capture_pending_terminal_artifacts(), ())
        for offset, proof in ((0, first_proof), (2, second_proof)):
            self.assertIs(session.proof_visits[offset][1], proof)
            self.assertIs(session.proof_visits[offset+1][1], proof)
        claims = [row for event, row in events if event == 'lifecycle_claim_bound']
        self.assertEqual([r['domain_identity'] for r in claims], [id(domain)]*2)
        self.assertEqual([r['preclaim_record']['object_id'] for r in claims], [id(first_proof), id(second_proof)])
        self.assertEqual([r['binding']['episode_generation'] for r in claims], [0, 0])
        self.assertTrue(session.owner.release()['complete'])
        self.assertEqual(session.owner.summary()['lifecycle']['initialize_calls'], 1)
        self.assertEqual(session.owner.summary()['lifecycle']['release_effective_count'], 1)

    def test_stale_before_claim_preserves_C0_and_no_second_claim(self):
        session = self.fixture(); session.start(); session.complete(); bridge = session.bridge
        proof = session.proof(1, one.sample(bridge._last_step))
        session.owner.device_identity()  # A real evidence operation changes the revision.
        with self.assertRaises(Exception): session.next_task(proof)
        self.assertEqual(bridge.counts['claim_count'], 1)
        self.assertEqual(bridge.request_records[0].outcome.published_view.lifecycle_state.task_state.tolist(), [[4, 0]])
        with self.assertRaises(Exception): bridge.require_task_write(bridge._last_step)

    def test_stale_after_claim_rejects_bind_but_retains_claim_and_C0(self):
        session = self.fixture(); session.start(); session.complete(); bridge = session.bridge
        old = bridge.request_records[0]
        session.before_bind = lambda binding, proof: session.owner.device_identity()
        with self.assertRaises(Exception): session.next_task()
        self.assertEqual(bridge.counts['claim_count'], 2)
        self.assertEqual(bridge.last_claim.token, bridge.request_records[1].binding.claim_token)
        self.assertIs(bridge.request_records[0].receipt, old.receipt)
        self.assertEqual(old.outcome.published_view.lifecycle_state.task_state.tolist(), [[4, 0]])
        self.assertEqual(len(session.owner.request_reuse_state()['bindings']), 1)
        with self.assertRaises(Exception): bridge.require_task_write(bridge._last_step)
        with self.assertRaises(Exception): bridge.facade.read_current()

    def test_retirement_failure_after_C1_keeps_both_outcomes(self):
        session = self.fixture(); session.start(); session.complete(); session.next_task(); bridge = session.bridge
        with self.assertRaises(OSError): session.complete(fail_retire=True)
        self.assertEqual(bridge.counts['completion_count'], 2)
        self.assertEqual(bridge.counts['receipt_count'], 2)
        self.assertEqual(bridge.request_records[1].outcome.published_view.lifecycle_state.task_state.tolist(), [[4, 4]])
        self.assertIsNotNone(bridge.request_records[0].receipt)
        self.assertFalse(bridge.request_records[1].camera_retired)
        self.assertEqual(bridge.counts['terminal_ack_count'], 0)

    def test_C0_does_not_allow_old_write_or_repeated_task(self):
        session = self.fixture(); session.start(); session.complete(); bridge = session.bridge
        with self.assertRaises(Exception): bridge.require_task_write(bridge._last_step)
        physical = bridge.assignment_problem()
        decision = bridge.facade.capture_proposal_decision(feasible_mask=physical['feasible_mask'], cost_matrix=physical['cost_matrix'])
        resolution = bridge.facade.resolve_proposals(raw_action_ids=B._i([[0]]), decoded_proposal=B._i([[0]]), decision=decision)
        self.assertEqual(resolution.selected_env_ids.numel(), 0)
        self.assertEqual(resolution.interpretations[0][0].value, 'task_not_available')
        self.assertEqual(bridge.counts['claim_count'], 1)

    def test_C0_cannot_rebuild_or_erase_its_completion(self):
        session = self.fixture(); session.start(); session.complete(); bridge = session.bridge
        with self.assertRaises(B.LifecycleReconnectionError): bridge.facade.reset()
        self.assertEqual(bridge.counts['logical_rebuild_count'], 0)
        self.assertEqual(bridge.request_records[0].outcome.published_view.lifecycle_state.task_state.tolist(), [[4, 0]])


if __name__ == '__main__': unittest.main(verbosity=2)

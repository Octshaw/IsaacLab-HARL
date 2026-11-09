"""Production two-request owner, synthetic Camera/events, no App/native evidence.

Receipt objects in this file are validation seams; canonical bridge integration
uses the same production owner with the real authority's receipts separately.
"""
from fractions import Fraction
import importlib.util
from pathlib import Path
import threading
from types import SimpleNamespace
import unittest


_spec = importlib.util.spec_from_file_location('cr12_two_request_camera_fixture',
    Path(__file__).with_name('test_cr12_camera_capture.py'))
fixture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fixture)
capture = fixture.capture


class SyntheticTwoRequestCamera:
    """Small production-owner fixture reusable by real canonical CPU tests."""
    def __init__(self):
        self.runtime = fixture.runtime_fixture()
        self.owner = capture.OwnedCameraCapture.prepare('/World/SYNTHETIC/Camera', (4, 3),
            runtime=self.runtime, integration_mode=True, max_requests=2, mobile_request_limit=2,
            track_global_render_opportunities=True, completion_evidence_guard_enabled=True)
        self.owner.initialize_off()
        self.outer = 0

    @staticmethod
    def ids(task):
        return dict(goal_id='goal-'+str(task), attempt_id='same-attempt',
                    capture_id='capture-'+str(task), task_id=task)

    @staticmethod
    def candidate(task):
        return dict(task_id=task, goal_sha256='synthetic-fixed-goal-'+str(task))

    @staticmethod
    def boundary(task):
        return dict(completed_step=12+24*task, source_ref='synthetic-source-'+str(task))

    def preclaim(self, task, *, receipt=None, custody=None):
        return self.owner.preclaim_readiness(hold_verified=True, boundary=self.boundary(task),
            candidate_task=self.candidate(task), previous_receipt=receipt, previous_custody=custody)

    def bind(self, task, *, proof=None, receipt=None, custody=None, ids=None):
        proof = proof if proof is not None else self.preclaim(task, receipt=receipt, custody=custody)
        self.owner.validate_preclaim_readiness(proof, boundary=self.boundary(task), candidate_task=self.candidate(task))
        result = self.owner.bind_request(ids or self.ids(task), readiness=proof, boundary=self.boundary(task),
            candidate_task=self.candidate(task), previous_receipt=receipt, previous_custody=custody)
        return proof, result

    def begin(self, task, ids=None):
        self.runtime.source_now = Fraction(5+5*task)
        return self.owner.begin_capture(ids or self.ids(task), self.boundary(task))

    def acquire(self, task, ids=None):
        ids = ids or self.ids(task)
        self.begin(task, ids)
        self.runtime.stream.emit(fixture.event(frame=101+100*task,
            source_time=Fraction(51+50*task, 10)))
        snapshot = self.owner.poll_snapshot()
        if snapshot is None:
            raise AssertionError('Synthetic event was not accepted')
        self.owner.mark_snapshot_accepted(ids)
        self.runtime.source_now += 1
        self.owner.request_off(self.boundary(task))
        for index in range(30):
            self.outer += 1
            self.runtime.stream.emit(fixture.event(product='/Render/SYNTHETIC_VIEWPORT',
                frame=102+100*task+index, source_time=self.runtime.source_now+Fraction(index+1, 30)))
            self.owner.observe_close_at_outer(self.outer)
        eligible = self.owner.eligible_to_retire(ids, hold_verified=True)
        if not eligible['eligible']:
            raise AssertionError(eligible)
        return snapshot, self.owner.completion_evidence_guard(ids,
            expected_revision=eligible['evidence_revision'], hold_verified=True)

    def retire(self, task, receipt=None, ids=None, validator=None):
        ids = ids or self.ids(task)
        receipt = object() if receipt is None else receipt
        validator = validator or (lambda value, request: value is receipt and
            request == {key: ids[key] for key in ('goal_id', 'attempt_id', 'capture_id')})
        self.owner.retire_request(ids, authority_receipt=receipt, receipt_validator=validator, hold_verified=True)
        archive = self.owner.retired_captures()[-1]
        return receipt, SimpleNamespace(rgba=archive.rgba, metadata=archive.metadata)

    def completed_zero(self):
        self.bind(0)
        snapshot, guard = self.acquire(0)
        with guard as consumed:
            assert consumed['request'] == {key: self.ids(0)[key] for key in ('goal_id', 'attempt_id', 'capture_id')}
        return self.retire(0)


class CameraTwoRequestTests(unittest.TestCase):
    def make(self):
        item = SyntheticTwoRequestCamera()
        self.addCleanup(item.owner.release)
        return item

    def test_single_defaults_and_explicit_contract(self):
        for kwargs in (dict(integration_mode=True, max_requests=2, mobile_single_request=True),
                dict(integration_mode=True, max_requests=2, mobile_request_limit=2),
                dict(integration_mode=True, max_requests=2, mobile_request_limit=True)):
            with self.assertRaises(ValueError):
                capture.OwnedCameraCapture.prepare('/World/camera', runtime=fixture.runtime_fixture(), **kwargs)
        owner = capture.OwnedCameraCapture.prepare('/World/camera', runtime=fixture.runtime_fixture(),
            integration_mode=True, mobile_single_request=True, completion_evidence_guard_enabled=True)
        self.addCleanup(owner.release)
        self.assertEqual(owner.summary()['max_requests'], 1)
        self.assertIsNone(owner.request_reuse_state()['mobile_request_limit'])

    def test_same_device_two_requests_exact_proof_and_immutable_archives(self):
        item = self.make()
        device = item.owner.device_identity()
        receipt0, custody0 = item.completed_zero()
        archive0 = item.owner.retired_captures()[0]
        proof = item.preclaim(1, receipt=receipt0, custody=custody0)
        revision = item.owner.completion_evidence_state()['evidence_revision']
        no_api_log = list(item.runtime.log)
        item.owner.validate_preclaim_readiness(proof, boundary=item.boundary(1), candidate_task=item.candidate(1))
        self.assertEqual(revision, item.owner.completion_evidence_state()['evidence_revision'])
        with self.assertRaises(TypeError): proof.boundary['completed_step'] = 999
        same, bound = item.bind(1, proof=proof, receipt=receipt0, custody=custody0)
        self.assertIs(same, proof)
        self.assertEqual(item.runtime.log, no_api_log)
        self.assertEqual(bound['preclaim']['proof_object_id'], id(proof))
        self.assertFalse(bound['on'])
        snapshot1, guard = item.acquire(1)
        with guard as consumed: self.assertEqual(consumed['source_frame'], 201)
        receipt1, custody1 = item.retire(1)
        self.assertNotEqual(id(receipt0), id(receipt1))
        self.assertEqual(item.owner.device_identity(), device)
        self.assertIs(item.owner.retired_captures()[0], archive0)
        self.assertEqual([a.generation for a in item.owner.retired_captures()], [0, 1])
        with self.assertRaises(ValueError): archive0.rgba.setflags(write=True)
        with self.assertRaises(TypeError): archive0.metadata['goal_id'] = 'wrong'
        self.assertEqual(snapshot1['metadata']['project_request_generation'], 1)
        windows = item.owner.request_reuse_state()['windows']
        self.assertEqual([w['baseline'] for w in windows], [0, 101])
        self.assertEqual(windows[1]['on_rational'], [10, 1])
        summary = item.owner.summary()
        self.assertEqual(summary['global_render']['consumed_opportunities'], 60)
        self.assertEqual(summary['lifecycle']['initialize_calls'], 1)
        self.assertEqual(summary['lifecycle']['retire_effective_count'], 2)
        item.owner.release(); item.owner.release()
        self.assertEqual(item.owner.summary()['lifecycle']['release_effective_count'], 1)

    def test_proof_object_boundary_candidate_and_revision_cannot_be_replaced(self):
        item = self.make()
        proof = item.preclaim(0)
        for supplied, boundary, candidate in (
                (proof._replace(), item.boundary(0), item.candidate(0)),
                (proof, item.boundary(1), item.candidate(0)),
                (proof, item.boundary(0), item.candidate(1))):
            with self.assertRaises(capture.CameraCaptureError):
                item.owner.validate_preclaim_readiness(supplied, boundary=boundary, candidate_task=candidate)
        item.owner.assert_off('external_readback_changes_revision')
        with self.assertRaises(capture.CameraCaptureError): item.bind(0, proof=proof)
        self.assertEqual(item.owner.request_reuse_state()['bindings'], [])

    def test_claim_then_changed_revision_refuses_bind_without_resetting_old_completion(self):
        item = self.make()
        receipt, custody = item.completed_zero()
        proof = item.preclaim(1, receipt=receipt, custody=custody)
        claim_already_committed = {'task_id': 1, 'synthetic_claim_marker': object()}
        item.owner.assert_off('publication_after_claim')
        with self.assertRaises(capture.CameraCaptureError): item.bind(1, proof=proof, receipt=receipt, custody=custody)
        self.assertEqual(claim_already_committed['task_id'], 1)
        self.assertIs(item.owner.retired_captures()[0].receipt, receipt)
        self.assertEqual(item.owner.request_reuse_state()['bound_generation'], 0)

    def test_wrong_previous_receipt_data_binding_and_missing_retirement(self):
        item = self.make()
        item.bind(0)
        with self.assertRaises(capture.CameraCaptureError): item.preclaim(1)
        item.acquire(0)
        with self.assertRaises(capture.CameraCaptureError): item.preclaim(1)
        receipt, custody = item.retire(0)
        with self.assertRaises(capture.CameraCaptureError): item.preclaim(1, receipt=object(), custody=custody)
        wrong = SimpleNamespace(rgba=custody.rgba.copy(), metadata=custody.metadata)
        wrong.rgba[0, 0, 0] = 1
        with self.assertRaises(capture.CameraCaptureError): item.preclaim(1, receipt=receipt, custody=wrong)
        for ids in ({**item.ids(1), 'attempt_id': 'wrong'}, {**item.ids(1), 'goal_id': 'goal-0'},
                    {**item.ids(1), 'capture_id': 'capture-0'}, {**item.ids(1), 'task_id': 0}):
            with self.assertRaises(capture.CameraCaptureError): item.bind(1, receipt=receipt, custody=custody, ids=ids)

    def test_old_envelope_and_old_guard_revision_do_not_cross_generation(self):
        item = self.make()
        receipt, custody = item.completed_zero()
        old_envelope = item.owner._last_ingress
        old_revision = item.owner.completion_evidence_state()['evidence_revision']
        item.bind(1, receipt=receipt, custody=custody)
        item.begin(1)
        with self.assertRaises(capture.CameraCaptureError): item.owner.recheck_ingress_envelope(old_envelope)
        with self.assertRaises(capture.CameraCaptureError):
            with item.owner.completion_evidence_guard(item.ids(1), expected_revision=old_revision, hold_verified=True):
                self.fail('old proof consumed')

    def test_first_arrival_old_source_or_off_gap_is_sticky_and_preserves_c0(self):
        for source in (Fraction(58, 10), Fraction(75, 10)):
            with self.subTest(source=source):
                item = self.make()
                receipt, custody = item.completed_zero()
                item.bind(1, receipt=receipt, custody=custody)
                item.begin(1)
                item.runtime.stream.emit(fixture.event(frame=151, source_time=source))
                self.assertTrue(item.owner.peek_retained_snapshot()['errors'])
                self.assertIsNone(item.owner.peek_retained_snapshot()['snapshot'])
                self.assertIs(item.owner.retired_captures()[0].receipt, receipt)
                with self.assertRaises(capture.CameraCaptureError): item.owner.eligible_to_retire(item.ids(1), hold_verified=True)

    def test_known_duplicate_is_old_and_does_not_add_off_opportunity(self):
        item = self.make()
        receipt, custody = item.completed_zero()
        item.bind(1, receipt=receipt, custody=custody)
        item.begin(1)
        opportunities = item.owner.global_render_summary()['consumed_opportunities']
        item.runtime.stream.emit(fixture.event(frame=101, source_time=Fraction(51, 10)))
        self.assertFalse(item.owner.peek_retained_snapshot()['errors'])
        self.assertIsNone(item.owner.poll_snapshot())
        self.assertGreater(item.owner.request_reuse_state()['old_duplicate_ingress_count'], 0)
        self.assertEqual(opportunities, item.owner.global_render_summary()['consumed_opportunities'])
        item.runtime.stream.emit(fixture.event(frame=201, source_time=Fraction(101, 10)))
        self.assertEqual(item.owner.poll_snapshot()['metadata']['project_request_generation'], 1)

    def test_wrong_product_is_only_global_and_contradictory_owned_time_fails(self):
        item = self.make()
        item.bind(0); item.begin(0)
        item.runtime.stream.emit(fixture.event(product='/Render/OTHER', frame=101))
        self.assertIsNone(item.owner.poll_snapshot())
        item.runtime.stream.emit(fixture.event(frame=101))
        item.runtime.stream.emit(fixture.event(frame=101, source_time=Fraction(52, 10)))
        self.assertTrue(item.owner.peek_retained_snapshot()['errors'])

    def test_active_callback_blocks_preclaim_and_exception_exits_sticky(self):
        item = self.make()
        receipt, custody = item.completed_zero()
        entered, proceed = threading.Event(), threading.Event()
        def parser(*args):
            entered.set()
            if not proceed.wait(3): raise RuntimeError('CPU coordination timeout')
            raise ValueError('SYNTHETIC parser failure')
        item.owner.camera._sdg_interface.parse_rendered_simulation_event = parser
        worker = threading.Thread(target=lambda: item.runtime.stream.emit(fixture.event(frame=151)))
        worker.start()
        try:
            self.assertTrue(entered.wait(3))
            self.assertEqual(item.owner.completion_evidence_state()['active_callbacks'], 1)
            with self.assertRaises(capture.CameraCaptureError): item.preclaim(1, receipt=receipt, custody=custody)
        finally:
            proceed.set(); worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(item.owner.completion_evidence_state()['active_callbacks'], 0)
        with self.assertRaises(capture.CameraCaptureError): item.preclaim(1, receipt=receipt, custody=custody)
        self.assertIs(item.owner.retired_captures()[0].receipt, receipt)

    def test_late_error_after_c0_preserves_receipt_and_forbids_next_claim(self):
        item = self.make()
        receipt, custody = item.completed_zero()
        item.runtime.stream.emit(fixture.event(frame=151, source_time=Fraction(75, 10)))
        with self.assertRaises(capture.CameraCaptureError): item.preclaim(1, receipt=receipt, custody=custody)
        self.assertIs(item.owner.retired_captures()[0].receipt, receipt)
        with self.assertRaises(capture.CameraCaptureError): item.retire(0, receipt=receipt)


if __name__ == '__main__':
    unittest.main(verbosity=2)

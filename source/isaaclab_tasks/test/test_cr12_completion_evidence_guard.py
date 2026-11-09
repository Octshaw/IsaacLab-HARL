"""Real Camera guard with synthetic Camera/events and controlled CPU threads.

No Kit/PhysX/App, native camera evidence, or authority claim is supplied here.
The short integration Q uses this fixture with the original business authority.
"""
from fractions import Fraction
import importlib.util
from pathlib import Path
import threading
import unittest


_fixture_spec = importlib.util.spec_from_file_location(
    'cr12_completion_camera_fixture', Path(__file__).with_name('test_cr12_camera_capture.py'))
fixture = importlib.util.module_from_spec(_fixture_spec)
_fixture_spec.loader.exec_module(fixture)
capture = fixture.capture


def ready_capture(ids=None):
    """Return (capture, runtime) after real methods consume synthetic RGBA/OFF."""
    ids = ids or {'goal_id': 'guard-goal', 'attempt_id': 'guard-attempt', 'capture_id': 'guard-capture'}
    runtime = fixture.runtime_fixture()
    owner = capture.OwnedCameraCapture.prepare('/World/CR12/scanner/camera', (4, 3),
        runtime=runtime, integration_mode=True, mobile_single_request=True,
        completion_evidence_guard_enabled=True)
    owner.initialize_off()
    owner.begin_capture(ids, {'kind': 'SYNTHETIC_CPU', 'physics_step': 12})
    runtime.stream.emit(fixture.event())
    owner.mark_snapshot_accepted(ids)
    runtime.source_now = Fraction(6)
    owner.request_off({'kind': 'SYNTHETIC_CPU', 'physics_step': 24})
    for _ in range(30):
        owner.observe_close()
    return owner, runtime


class CompletionEvidenceGuardTests(unittest.TestCase):
    def setUp(self):
        self.ids = {'goal_id': 'g', 'attempt_id': 'a', 'capture_id': 'c'}
        self.owner, self.runtime = ready_capture(self.ids)
        self.addCleanup(self.owner.release)

    def eligibility(self):
        result = self.owner.eligible_to_retire(self.ids, hold_verified=True)
        self.assertTrue(result['eligible'])
        return result

    def guard(self, eligibility, **kwargs):
        return self.owner.completion_evidence_guard(self.ids,
            expected_revision=eligibility['evidence_revision'], hold_verified=kwargs.get('hold_verified', True))

    def late_event(self):
        self.runtime.stream.emit(fixture.event(frame=102, source_time=Fraction(61, 10)))

    def assert_idle(self):
        state = self.owner.completion_evidence_state()
        self.assertEqual(state['active_callbacks'], 0)
        self.assertEqual(state['active_operations'], 0)
        self.assertFalse(state['guard_active'])

    def test_actual_guard_consumes_accepted_snapshot_and_preserves_retire_idempotence(self):
        snapshot = self.owner.poll_snapshot()
        eligible = self.eligibility()
        log = list(self.runtime.log)
        with self.guard(eligible) as consumed:
            self.assertEqual(consumed['request'], self.ids)
            self.assertEqual(consumed['rgba_object_id'], id(snapshot['rgba']))
            self.assertTrue(consumed['guard_active'])
        self.assertEqual(self.runtime.log, log)  # No runtime calls from the guard itself.
        receipt = object()  # Receipt validation seam only, not an authority result.
        validate = lambda value, ids: value is receipt and ids == self.ids
        first = self.owner.retire_request(self.ids, authority_receipt=receipt,
            receipt_validator=validate, hold_verified=True)
        again = self.owner.retire_request(self.ids, authority_receipt=receipt,
            receipt_validator=validate, hold_verified=True)
        self.assertEqual(first, again)
        self.assertEqual(self.owner.summary()['lifecycle']['retire_effective_count'], 1)
        self.assertIs(self.owner.peek_retained_snapshot()['snapshot']['rgba'], snapshot['rgba'])
        with self.assertRaises(capture.CameraCaptureError):
            self.owner.retire_request(self.ids, authority_receipt=object(),
                receipt_validator=lambda value, ids: True, hold_verified=True)
        self.assert_idle()

    def test_guard_does_not_supply_missing_ids_hold_acceptance_or_receipt(self):
        eligible = self.eligibility()
        with self.assertRaises(capture.CameraCaptureError):
            with self.owner.completion_evidence_guard({**self.ids, 'capture_id': 'foreign'},
                    expected_revision=eligible['evidence_revision'], hold_verified=True):
                self.fail('foreign identity consumed')
        with self.assertRaises(capture.CameraCaptureError):
            with self.guard(eligible, hold_verified=False):
                self.fail('missing hold consumed')
        with self.assertRaises(capture.CameraCaptureError):
            self.owner.retire_request(self.ids, authority_receipt=None,
                receipt_validator=lambda *args: True, hold_verified=True)
        runtime = fixture.runtime_fixture()
        owner = capture.OwnedCameraCapture.prepare('/World/other', (4, 3), runtime=runtime,
            integration_mode=True, mobile_single_request=True, completion_evidence_guard_enabled=True)
        self.addCleanup(owner.release)
        owner.initialize_off(); owner.begin_capture(self.ids, {})
        runtime.stream.emit(fixture.event())
        runtime.source_now = Fraction(6); owner.request_off()
        for _ in range(30): owner.observe_close()
        eligible = owner.eligible_to_retire(self.ids, hold_verified=True)
        self.assertFalse(eligible['eligible'])
        with self.assertRaises(capture.CameraCaptureError):
            with owner.completion_evidence_guard(self.ids, expected_revision=eligible['evidence_revision'],
                    hold_verified=True):
                self.fail('unaccepted snapshot consumed')

    def test_published_invalidation_after_old_ready_rejects_and_is_sticky(self):
        eligible = self.eligibility()
        self.late_event()
        with self.assertRaises(capture.CameraCaptureError) as error:
            with self.guard(eligible): self.fail('old ready consumed')
        self.assertEqual(error.exception.category, 'camera_completion_evidence_changed')
        retained = self.owner.peek_retained_snapshot()
        self.assertEqual(retained['errors'][0]['category'], 'camera_output_after_confirmed_off')
        for _ in range(2):
            with self.assertRaises(capture.CameraCaptureError): self.eligibility()
        self.assertEqual(self.owner.peek_retained_snapshot()['errors'], retained['errors'])
        self.assert_idle()

    def test_revision_change_even_without_error_rejects_old_token(self):
        eligible = self.eligibility()
        self.owner.observe_close(render_opportunity=False)
        self.assertFalse(self.owner.peek_retained_snapshot()['errors'])
        with self.assertRaises(capture.CameraCaptureError):
            with self.guard(eligible): self.fail('changed revision consumed')

    def test_active_observer_and_exception_exit_are_accounted(self):
        eligible = self.eligibility()
        entered, proceed = threading.Event(), threading.Event()
        def parser(*args):
            entered.set()
            if not proceed.wait(3): raise RuntimeError('test synchronization timeout')
            raise ValueError('SYNTHETIC parser failure')
        self.owner.camera._sdg_interface.parse_rendered_simulation_event = parser
        thread = threading.Thread(target=self.late_event)
        thread.start()
        try:
            self.assertTrue(entered.wait(3))
            self.assertEqual(self.owner.completion_evidence_state()['active_callbacks'], 1)
            with self.assertRaises(capture.CameraCaptureError):
                with self.guard(eligible): self.fail('active callback consumed')
        finally:
            proceed.set(); thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(self.owner.peek_retained_snapshot()['errors'][0]['type'], 'ValueError')
        self.assert_idle()

    def test_receiver_exception_finishes_activity_and_keeps_raw_copy(self):
        runtime = fixture.runtime_fixture()
        runtime.buffer_frame_override = 99
        owner = capture.OwnedCameraCapture.prepare('/World/receiver', (4, 3), runtime=runtime,
            integration_mode=True, mobile_single_request=True, completion_evidence_guard_enabled=True)
        self.addCleanup(owner.release)
        owner.initialize_off(); owner.begin_capture(self.ids, {})
        runtime.stream.emit(fixture.event())
        state = owner.completion_evidence_state()
        self.assertEqual((state['active_callbacks'], state['active_operations']), (0, 0))
        retained = owner.peek_retained_snapshot()
        self.assertTrue(retained['raw_copy_present'])
        self.assertFalse(retained['fresh_identity_validated'])
        self.assertTrue(retained['errors'])

    def test_guard_serializes_concurrent_publication_then_late_error_blocks_retire(self):
        eligible = self.eligibility()
        consumer_entered, release_consumer = threading.Event(), threading.Event()
        callback_invoked, callback_finished = threading.Event(), threading.Event()
        consumed, failures = [], []
        def consumer():
            try:
                with self.guard(eligible):
                    consumed.append('SYNTHETIC_PURE_BUSINESS_CONSUMED')
                    consumer_entered.set()
                    # Test harness suspension ONLY, to expose concurrent entry.
                    # Production finalize never waits for a callback or physics.
                    if not release_consumer.wait(3): raise RuntimeError('test synchronization timeout')
            except Exception as exc: failures.append(exc)
        def publisher():
            callback_invoked.set()
            self.late_event()
            callback_finished.set()
        consumer_thread = threading.Thread(target=consumer)
        consumer_thread.start()
        self.assertTrue(consumer_entered.wait(3))
        callback_thread = threading.Thread(target=publisher)
        callback_thread.start()
        try:
            self.assertTrue(callback_invoked.wait(3))
            self.assertFalse(callback_finished.wait(0.05))
        finally:
            release_consumer.set(); consumer_thread.join(3); callback_thread.join(3)
        self.assertFalse(consumer_thread.is_alive() or callback_thread.is_alive())
        self.assertFalse(failures)
        self.assertEqual(consumed, ['SYNTHETIC_PURE_BUSINESS_CONSUMED'])
        self.assertTrue(callback_finished.is_set())
        with self.assertRaises(capture.CameraCaptureError):
            self.owner.retire_request(self.ids, authority_receipt=object(),
                receipt_validator=lambda *args: True, hold_verified=True)
        self.assertEqual(consumed, ['SYNTHETIC_PURE_BUSINESS_CONSUMED'])
        self.assertEqual(self.owner.summary()['lifecycle']['retire_effective_count'], 0)
        self.assert_idle()

    def test_receipt_validator_runs_outside_camera_lock_and_rechecks_late_error(self):
        validator_entered, release_validator = threading.Event(), threading.Event()
        failures = []
        def validate(receipt, ids):
            self.assertFalse(self.owner.completion_evidence_state()['guard_active'])
            validator_entered.set()
            if not release_validator.wait(3): raise RuntimeError('test synchronization timeout')
            return True
        def retire():
            try:
                self.owner.retire_request(self.ids, authority_receipt=object(),
                    receipt_validator=validate, hold_verified=True)
            except Exception as exc: failures.append(exc)
        thread = threading.Thread(target=retire); thread.start()
        try:
            self.assertTrue(validator_entered.wait(3))
            self.late_event()  # Must finish while the validator is still waiting.
        finally:
            release_validator.set(); thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], capture.CameraCaptureError)
        self.assertEqual(self.owner.summary()['lifecycle']['retire_effective_count'], 0)
        self.assert_idle()

    def test_camera_api_and_publication_are_rejected_inside_business_guard(self):
        eligible = self.eligibility()
        calls = [self.owner.read_updates_enabled, self.owner.device_identity,
            lambda: self.owner.eligible_to_retire(self.ids, hold_verified=True),
            lambda: self.owner.observe_close(False), self.owner.request_off, self.owner.release,
            self.owner.summary, lambda: self.owner.camera,
            lambda: self.owner.mark_snapshot_accepted(self.ids),
            lambda: self.owner._record_error('test', RuntimeError('must not publish'))]
        log = list(self.runtime.log)
        with self.guard(eligible):
            for call in calls:
                with self.subTest(call=repr(call)):
                    with self.assertRaises(capture.CameraCaptureError) as error: call()
                    self.assertEqual(error.exception.category, 'camera_completion_guard')
        self.assertEqual(self.runtime.log, log)
        self.assertFalse(self.owner.peek_retained_snapshot()['errors'])
        self.assert_idle()

    def test_consumer_exception_releases_lock_without_manufacturing_success(self):
        eligible = self.eligibility()
        with self.assertRaisesRegex(RuntimeError, 'business failure'):
            with self.guard(eligible): raise RuntimeError('business failure')
        self.assert_idle()
        self.late_event()
        self.assertTrue(self.owner.peek_retained_snapshot()['errors'])
        self.assertEqual(self.owner.summary()['lifecycle']['retire_effective_count'], 0)

    def test_guard_is_opt_in_and_legacy_default_stays_usable(self):
        runtime = fixture.runtime_fixture()
        owner = capture.OwnedCameraCapture.prepare('/World/legacy', (4, 3), runtime=runtime)
        self.addCleanup(owner.release)
        owner.initialize_off(); owner.begin_capture(self.ids, {})
        runtime.stream.emit(fixture.event())
        self.assertIsNotNone(owner.poll_snapshot())
        self.assertFalse(owner.completion_evidence_state()['enabled'])
        with self.assertRaises(capture.CameraCaptureError):
            with owner.completion_evidence_guard(self.ids, expected_revision=0, hold_verified=True):
                self.fail('legacy guard unexpectedly enabled')


if __name__ == '__main__':
    unittest.main(verbosity=2)

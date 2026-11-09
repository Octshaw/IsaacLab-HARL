"""Mobile Camera contract on fake events; no renderer, App or physical Camera."""
from fractions import Fraction
import unittest

import test_cr12_camera_capture as fixtures


class TestMobileSingleRequestCamera(unittest.TestCase):
    def prepare(self, **overrides):
        runtime = fixtures.runtime_fixture()
        options = dict(max_requests=1, integration_mode=True, mobile_single_request=True)
        options.update(overrides)
        owner = fixtures.capture.OwnedCameraCapture.prepare('/Camera', (4, 3),
            runtime=runtime, **options)
        self.addCleanup(owner.release)
        return runtime, owner

    def test_mobile_quota_one_requires_explicit_strict_boolean_flags(self):
        invalid = (
            dict(integration_mode=False), dict(integration_mode=1),
            dict(integration_mode='true'), dict(integration_mode=None),
            dict(mobile_single_request=1), dict(mobile_single_request=0),
            dict(mobile_single_request=None), dict(mobile_single_request='true'),
            dict(mobile_single_request=False), dict(max_requests=True),
            dict(max_requests=1.0), dict(max_requests=2),
        )
        for options in invalid:
            with self.subTest(invalid=options):
                with self.assertRaises(ValueError):
                    self.prepare(**options)
        _, owner = self.prepare()
        self.assertEqual(owner.summary()['max_requests'], 1)
        self.assertTrue(owner.summary()['integration_mode'])
        # Explicit legacy defaults still admit their existing one-shot path.
        _, legacy = self.prepare(integration_mode=False, mobile_single_request=False)
        self.assertEqual(legacy.summary()['max_requests'], 1)
        self.assertFalse(legacy.summary()['integration_mode'])

    def test_equal_on_source_is_rejected_and_later_source_has_immutable_custody(self):
        runtime, owner = self.prepare()
        owner.initialize_off()
        ids = {'goal_id': 'g1', 'attempt_id': 'mobile', 'capture_id': 'c1'}
        owner.begin_capture(ids, {'physics_step': 840})
        runtime.stream.emit(fixtures.event(frame=101, source_time=Fraction(5)))
        self.assertIsNone(owner.poll_snapshot())
        self.assertEqual(owner.summary()['frame_rejections'], {'source_time_not_after_on': 1})
        runtime.stream.emit(fixtures.event(frame=102, source_time=Fraction(51, 10)))
        snapshot = owner.poll_snapshot()
        self.assertTrue(snapshot['metadata']['fresh'])
        self.assertEqual(snapshot['metadata']['rendering_frame'], 102)
        self.assertGreater(snapshot['metadata']['source_time'], 5.)
        for name, value in ids.items():
            self.assertEqual(snapshot['metadata'][name], value)
        self.assertFalse(snapshot['rgba'].flags.writeable)
        runtime.pixels.fill(255)
        self.assertTrue((snapshot['rgba'] == 0).all())

    def test_confirmed_off_and_receipt_retirement_do_not_enable_second_request(self):
        runtime, owner = self.prepare()
        owner.initialize_off()
        ids = {'goal_id': 'g1', 'attempt_id': 'mobile', 'capture_id': 'c1'}
        owner.begin_capture(ids, {'physics_step': 840})
        runtime.stream.emit(fixtures.event(frame=101, source_time=Fraction(51, 10)))
        self.assertIsNotNone(owner.poll_snapshot())
        owner.mark_snapshot_accepted(ids)
        runtime.source_now = Fraction(52, 10)
        owner.request_off()
        for _ in range(29):
            self.assertFalse(owner.observe_close()['confirmed'])
        self.assertTrue(owner.observe_close()['confirmed'])
        # This tests the Camera's supplied validation seam, not canonical
        # receipt authority, physical hold, or an actual render OFF interval.
        receipt = object()
        owner.retire_request(ids, authority_receipt=receipt,
            receipt_validator=lambda value, got_ids: value is receipt and got_ids == ids,
            hold_verified=True)
        self.assertEqual(owner.summary()['lifecycle']['retire_effective_count'], 1)
        with self.assertRaises(fixtures.capture.CameraCaptureError):
            owner.begin_capture({'goal_id': 'g2', 'attempt_id': 'mobile', 'capture_id': 'c2'}, {})
        self.assertEqual(owner.summary()['request_count'], 1)
        self.assertEqual(owner.summary()['max_requests'], 1)
        self.assertFalse(owner.read_updates_enabled())


if __name__ == '__main__':
    unittest.main()

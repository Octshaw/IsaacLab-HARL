"""Retained runtime failure -> real canonical poison, with SYNTHETIC inputs."""
import copy
import threading
import unittest
from unittest.mock import patch

import test_cr12_lifecycle_reconnection_bridge as one
from test_cr12_two_task_lifecycle_bridge import TwoTaskFixture
from _cr12_lifecycle_reconnection_runtime import LifecycleReconnectionRuntime
from _cr12_two_task_continuation_runtime import TwoTaskContinuationRuntime
from _cr12_hold_camera_runtime import HoldCameraRuntime


def retained_failure():
    return dict(category='ARM_PREDICTED_GEOMETRY_FAILURE',where='sequential_legacy_callback',
        type='ReferenceFailure',message='SYNTHETIC retained prediction refusal',
        clock=dict(pre_count=1025,post_count=1025,pending=0),
        details=dict(samples=[dict(label='midpoint',status='NOT_ESTABLISHED')]))


def serve_failure(runtime_type,bridge,record):
    # No constructor, App or physical prefix. The actual main-thread failure
    # branch runs after a no-op Camera-service seam against the real bridge.
    runtime=object.__new__(runtime_type)
    runtime._seq_owner=None;runtime._seq_lock=threading.Lock();runtime._legacy_busy=False
    runtime.first_failure=record;runtime.lifecycle_bridge=bridge
    with patch.object(HoldCameraRuntime,'after_outer_update',return_value=None):
        runtime_type.after_outer_update(runtime,1)
    return runtime


class RuntimeFailureWiringTests(unittest.TestCase):
    def test_N1_record_reaches_original_poison_without_type_error(self):
        bridge=one.make_bridge();binding=bridge.binding
        one.intervals(bridge,2)
        counts=copy.deepcopy(bridge.counts)
        record=retained_failure();before=copy.deepcopy(record)
        runtime=serve_failure(LifecycleReconnectionRuntime,bridge,record)
        self.assertIs(runtime.first_failure,record);self.assertEqual(record,before)
        self.assertEqual(bridge.failure['type'],'RecordedRuntimeFailure')
        self.assertEqual(bridge.failure['runtime_failure'],before)
        self.assertNotIn('abnormal_admission',bridge.failure)
        self.assertEqual(bridge.counts,counts)
        self.assertEqual(len(bridge.failure['partial_intervals']),2)
        self.assertIs(bridge.binding,binding);self.assertTrue(bridge.writes_closed)
        self.assertIsNone(bridge._pending)
        with self.assertRaises(Exception):bridge.facade.read_current()
        record['details']['samples'][0]['status']='LATER_TEST_MUTATION'
        self.assertEqual(bridge.failure['runtime_failure'],before)
        saved=copy.deepcopy(bridge.failure);bridge.fail(RuntimeError('second failure'))
        self.assertEqual(bridge.failure,saved)

    def test_N2_record_keeps_C0_and_claim1_when_original_pending_is_poisoned(self):
        fixture=TwoTaskFixture();self.addCleanup(fixture.owner.release)
        fixture.start();self.assertFalse(fixture.complete());bridge=fixture.bridge
        old=bridge.request_records[0];receipt=old.receipt;custody=old.custody
        pixels=custody.rgba.tobytes();outcome=old.outcome
        fixture.next_task();binding1=bridge.binding
        one.intervals(bridge,2)
        counts=copy.deepcopy(bridge.counts)
        record=retained_failure();before=copy.deepcopy(record)
        runtime=serve_failure(TwoTaskContinuationRuntime,bridge,record)
        self.assertIs(runtime.first_failure,record);self.assertEqual(record,before)
        self.assertNotIn('abnormal_admission',bridge.failure)
        self.assertEqual(bridge.failure['runtime_failure'],before)
        self.assertEqual(bridge.counts,counts)
        self.assertEqual(bridge.counts['claim_count'],2)
        self.assertEqual(bridge.counts['completion_count'],1)
        self.assertEqual(bridge.counts['terminal_ack_count'],0)
        self.assertEqual(bridge.counts['logical_rebuild_count'],0)
        self.assertIs(bridge.binding,binding1);self.assertIs(old.receipt,receipt)
        self.assertIs(old.custody,custody);self.assertIs(old.outcome,outcome)
        self.assertEqual(custody.rgba.tobytes(),pixels)
        self.assertEqual(outcome.published_view.lifecycle_state.task_state.tolist(),[[4,0]])
        self.assertTrue(old.camera_retired);self.assertTrue(old.adapter_retired)
        self.assertTrue(bridge.writes_closed)
        with self.assertRaises(Exception):bridge.facade.read_current()

    def test_existing_exception_cause_keeps_original_semantics(self):
        bridge=one.make_bridge();cause=RuntimeError('SYNTHETIC original exception')
        with patch.object(type(bridge.facade),'fail_pending_step',autospec=True,
                side_effect=type(bridge.facade).fail_pending_step) as port:
            bridge.fail(cause)
            self.assertIs(port.call_args.args[-1],cause)
            self.assertEqual(port.call_count,1)
        self.assertEqual(bridge.failure['type'],'RuntimeError')
        self.assertEqual(bridge.failure['message'],str(cause))
        self.assertNotIn('runtime_failure',bridge.failure)
        self.assertNotIn('abnormal_admission',bridge.failure)
        with self.assertRaises(Exception):bridge.facade.read_current()

    def test_abnormal_delivery_error_is_secondary_and_never_retried(self):
        bridge=one.make_bridge();one.intervals(bridge,2)
        record=retained_failure();before=copy.deepcopy(record);counts=copy.deepcopy(bridge.counts)
        with patch.object(type(bridge.facade),'fail_pending_step',autospec=True,
                side_effect=OSError('SYNTHETIC poison-port delivery failure')) as port:
            runtime=serve_failure(LifecycleReconnectionRuntime,bridge,record)
            bridge.fail(RuntimeError('SYNTHETIC later error must not retry'))
        self.assertEqual(port.call_count,1)
        self.assertIsInstance(port.call_args.args[-1],BaseException)
        self.assertEqual(type(port.call_args.args[-1]).__name__,'RecordedRuntimeFailure')
        self.assertIs(runtime.first_failure,record);self.assertEqual(record,before)
        self.assertEqual(bridge.failure['runtime_failure'],before)
        self.assertEqual(bridge.failure['abnormal_admission'],dict(type='OSError',
            message='SYNTHETIC poison-port delivery failure'))
        self.assertEqual(bridge.counts,counts)
        self.assertTrue(bridge.writes_closed);self.assertIsNone(bridge._pending)
        self.assertEqual(bridge.counts['completion_count'],0)
        self.assertEqual(bridge.counts['terminal_ack_count'],0)


if __name__=='__main__':unittest.main(verbosity=2)

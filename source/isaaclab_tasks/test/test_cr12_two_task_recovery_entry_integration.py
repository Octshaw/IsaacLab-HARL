"""Actual N2 entry/feedback and canonical delivery; SYNTHETIC CPU endpoints.

The 1023 physical prefix is an explicit fixture assumption. Its contiguous
business facts are consumed by the real authority. No Camera acquisition,
native physics, native setters or earlier route qualification is claimed.
"""
import copy
import tempfile
import unittest
from unittest.mock import patch

import test_cr12_lifecycle_reconnection_bridge as canonical_q
import test_cr12_arm_positioning_runtime as short_q
from test_cr12_arm_positioning_adapter import adapter_fixture
from test_cr12_two_task_prediction_phase import actual_launch_closure
from test_cr12_two_task_lifecycle_bridge import TwoTaskFixture
from _cr12_two_task_continuation_runtime import TwoTaskContinuationRuntime
from _cr12_hold_camera_runtime import HoldCameraRuntime
from _cr12_single_view_capture import SingleViewRequest
from _cr12_native_time import NATIVE_DT
import _cr12_two_task_continuation_profile as profile
from _cr12_acceleration_diagnostic_contract import AccelerationAccumulator


class RecoveryEntryIntegrationTests(unittest.TestCase):
    def test_actual_entry_first_transaction_next_callback_and_D12_delivery(self):
        with patch.object(short_q,'adapter_fixture',side_effect=lambda:adapter_fixture(profile=profile.CANDIDATE)):
            item=short_q.IntegratedFixture()
        r=item.runtime
        r.__class__=TwoTaskContinuationRuntime
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        HoldCameraRuntime._initialize_camera_state(r,temp.name,now=lambda:0.)
        r.contract=r.arm_profile=profile
        r._acceleration_accumulator=AccelerationAccumulator('SYNTHETIC_ONLY',profile=profile.CANDIDATE)
        r.task_index=0;r.second_transport=None;r._motion_baseline=None
        r.validated_source_tail=[];r.lifecycle_write_closed=False;r.lifecycle_unauthorized=[]
        r.lifecycle_tail=None;r.lifecycle_guard=None;r.lifecycle_retirement=None
        r.lifecycle_completion_attempted=r.lifecycle_artifact_attempted=r.lifecycle_terminal=False
        canonical=TwoTaskFixture(emit=lambda event,**row:r.emit(dict(event=event,**row)))
        self.addCleanup(canonical.owner.release)
        canonical.start();r.lifecycle_bridge=bridge=canonical.bridge
        binding=bridge.binding
        r.camera_capture=canonical.owner;r.camera_initialized=True
        r.camera_initial_off=dict(updates_enabled=False,evidence='SYNTHETIC_CPU_OFF_ENDPOINT')
        r.capture_request=SingleViewRequest(binding.goal_id,binding.attempt_id,
            canonical.owner.product_path,binding.capture_id,delivery_policy='raw-held-with-custody')
        # The current physical/source prefix is supplied by the existing short
        # fixture. Feed only explicitly synthetic skipped facts to authority.
        for step in range(3,1025):
            bridge.observe_completed(step,step*NATIVE_DT,
                dict(event='SYNTHETIC_SKIPPED_PREFIX_SOURCE',clock=[step,step*NATIVE_DT]),'SYNTHETIC_PREFIX')
            if bridge.block_ready:
                s=copy.deepcopy(r.sample);s['clock']=[step,step*NATIVE_DT]
                self.assertFalse(bridge.finish_block(s,canonical_q.boundary(bridge)))
        self.assertEqual(len(bridge.summary()['blocks']),85)
        self.assertEqual(bridge._last_step,1024)
        actual_launch_closure(item.f,profile,runtime_phase='PASSIVE_PREFIX',runtime=r)
        phases=[];real_prediction=r.predicted_geometry_check
        def observed_prediction(sample,qcmd):
            phases.append((r.arm_phase,r.backend.arm_session.phase))
            return real_prediction(sample,qcmd)
        r.predicted_geometry_check=observed_prediction
        # This invokes the actual N2 callback, inherited _prefix_complete,
        # begin_arm, source geometry, restricted setters, readback and commit.
        item.c0()
        self.assertEqual(phases[0],('ARM_ADMISSION','ARM_POSITIONING'))
        self.assertEqual(r.backend.arm_session.controller.generation,1)
        self.assertTrue(r.arm_last_transaction['committed'])
        self.assertEqual(r.arm_last_transaction['setter_returns'],['position','velocity'])
        self.assertEqual(set(r.arm_last_transaction['readbacks']),{'position','velocity'})
        self.assertEqual(r.arm_last_transaction['status'],'TARGETS_READBACK_MATCHED_AND_COMMITTED')
        self.assertEqual(bridge._last_step,1025)
        self.assertEqual(r.capture_request.state,'MOVING_OFF')
        controller=r.backend.arm_session.controller
        item.advance()
        self.assertIs(r.backend.arm_session.controller,controller)
        self.assertEqual(controller.generation,2)
        self.assertEqual(r.arm_last_feedback['command_id'],1)
        self.assertEqual(bridge._last_step,1026)
        # Eight more active callbacks complete the same real D12 block; no
        # filler, replacement finalize or synthetic completion is introduced.
        for _ in range(8):item.advance()
        self.assertTrue(bridge.block_ready)
        self.assertEqual(bridge._last_step,1034)
        self.assertFalse(bridge.finish_block(r._previous_valid,canonical_q.boundary(bridge)))
        self.assertEqual(len(bridge.summary()['blocks']),86)
        self.assertEqual(bridge.counts['completion_count'],0)
        self.assertEqual(bridge.counts['claim_count'],1)
        self.assertEqual(bridge.counts['terminal_ack_count'],0)
        self.assertEqual(r.backend.arm_session.feedback_count,9)
        self.assertEqual(r.backend.arm_transactions,10)
        self.assertIsNone(r.first_failure)
        evidence=[row['evidence'] for row in r.rows if row['event']=='arm_positioning_prediction']
        self.assertTrue(evidence)
        self.assertTrue(all(v['status']=='PASS' and len(v['samples'])==2 for v in evidence))
        self.assertTrue(all(not v['contact_proven'] and v['physics_operations']==0 for v in evidence))
        bridge.fail(RuntimeError('SYNTHETIC finite CPU prefix ends with retained pending command'))


if __name__=='__main__':unittest.main(verbosity=2)

"""Actual pure geometry/runtime prediction with SYNTHETIC CPU source states."""
from __future__ import annotations
import copy
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import test_cr12_lifecycle_reconnection_bridge as canonical_q
from test_cr12_two_task_prediction_phase import actual_launch_closure,geometry_context
from test_cr12_two_task_control_continuation import completed_session_fixture,start_transport
from test_cr12_arm_positioning_adapter import adapter_fixture
from _cr12_arm_positioning_runtime import ArmPositioningRuntime
import _cr12_arm_positioning_supervision as review
import _cr12_two_task_continuation_profile as n2
import _cr12_lifecycle_reconnection_profile as n1


class RecoveryPredictionReviewTests(unittest.TestCase):
    def transport(self):
        value=completed_session_fixture();start_transport(value)
        runtime=actual_launch_closure(value.f,n2,runtime_phase='TRANSPORT_JOINT_HOLD')
        sample=value.sample
        recorded=ArmPositioningRuntime._prediction(runtime,sample,sample['q'].copy())
        proposal=dict(command_id=value.session.controller.generation+1,q_cmd=sample['q'].copy(),
            phase_context=value.session.phase_context())
        return geometry_context(value.f.adapter.model),sample,proposal,recorded

    def test_actual_transport_packet_recomputes_both_envelope_samples(self):
        ctx,sample,proposal,recorded=self.transport()
        expected=review.prediction_checks(ctx,sample,proposal,recorded,candidate_contract=n2)
        self.assertEqual(expected['status'],'PASS')
        self.assertEqual(expected['execution_phase'],'TRANSPORT_JOINT_HOLD')
        self.assertEqual(len(expected['samples']),2)
        self.assertEqual(len(expected['transport_envelope_samples']),2)
        self.assertTrue(all(row['evidence']['original_envelope']['contained']
            for row in expected['transport_envelope_samples']))
        self.assertEqual(expected['physics_operations'],0)
        self.assertFalse(expected['contact_proven'])

    def test_transport_missing_or_tampered_packets_and_phase_reject(self):
        ctx,sample,proposal,recorded=self.transport()
        for damage in ('missing_envelope','missing_phase','envelope_value','recorded_phase','proposal_phase'):
            with self.subTest(damage=damage):
                altered=copy.deepcopy(recorded);command=copy.deepcopy(proposal)
                if damage=='missing_envelope':altered.pop('transport_envelope_samples')
                elif damage=='missing_phase':altered.pop('execution_phase')
                elif damage=='envelope_value':
                    altered['transport_envelope_samples'][0]['evidence']['original_envelope']['contained']=False
                elif damage=='recorded_phase':altered['execution_phase']='ARM_POSITIONING'
                else:command['phase_context']['execution_phase']='ARM_POSITIONING'
                with self.assertRaisesRegex(ValueError,'Predicted geometry differs.*command_id'):
                    review.prediction_checks(ctx,sample,command,altered,candidate_contract=n2)

    def test_n1_and_n2_positioning_packets_keep_original_form(self):
        for profile in (n1,n2):
            with self.subTest(profile=profile.CANDIDATE):
                f,sample,kwargs=adapter_fixture(profile=profile.CANDIDATE)
                runtime=actual_launch_closure(f,profile,runtime_phase='ARM_ADMISSION')
                f.adapter.begin_arm(sample,**kwargs)
                recorded=ArmPositioningRuntime._prediction(runtime,sample,sample['q'].copy())
                proposal=dict(command_id=1,q_cmd=sample['q'].copy(),
                    phase_context={'execution_phase':'ARM_POSITIONING'})
                expected=review.prediction_checks(geometry_context(f.adapter.model),sample,
                    proposal,recorded,candidate_contract=profile)
                self.assertNotIn('transport_envelope_samples',expected)
                self.assertNotIn('execution_phase',expected)


if __name__=='__main__':unittest.main(verbosity=2)

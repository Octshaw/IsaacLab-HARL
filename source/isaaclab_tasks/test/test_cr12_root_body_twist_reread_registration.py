"""Short direct checks for the new profile's inherited policy and exit budgets."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).resolve().parent)]
import _cr12_root_body_twist_reread_profile as profile
import _cr12_task_station_parking_observation_profile as parking
import _cr12_task_station_planar_contract as base
import _cr12_task_station_planar_handoff as handoff
import _cr12_acceleration_diagnostic_contract as acceleration
import supervise_cr12_carrier_poisson_reference as shared
from test_cr12_task_station_parking_observation_handoff import fixture


class RereadRegistrationTests(unittest.TestCase):
    def test_independent_two_app_budget_and_dispatch(self):
        shared.configure_root_body_twist_reread()
        try:
            self.assertEqual(shared.app_limit(),2)
            self.assertEqual(shared.cumulative_tree_limit(),1800)
            self.assertEqual(shared.CANDIDATE,profile.CANDIDATE)
            self.assertEqual(shared.OUTPUT,profile.OUTPUT)
            self.assertEqual(shared.transfer_helpers().__name__,'_cr12_root_body_twist_reread_supervision')
            self.assertEqual(shared.role_limits({'run_role':profile.CASE}),
                dict(constructor_s=180,owned_tree_s=900,closing_s=60))
        finally:
            shared.configure_task_station_parking_observation()

    def test_original_geometry_motion_and_backend_inherited(self):
        for name in ('scene_contract','geometry_contract','backend_contract','observation_contract'):
            if hasattr(profile,name):
                self.assertEqual(getattr(profile,name)(),getattr(parking,name)())
        self.assertFalse(getattr(base,'ROOT_BODY_TWIST_REREAD',False))
        self.assertFalse(getattr(parking,'ROOT_BODY_TWIST_REREAD',False))
        self.assertTrue(profile.ROOT_BODY_TWIST_REREAD)
        self.assertIn(profile.CANDIDATE,acceleration.PROFILES)

    def test_no_trigger_endpoint_retains_readonly_analysis_with_original_policy(self):
        # A single endpoint fixture exercises the shared analysis port. No route loop.
        for candidate in (parking.CANDIDATE,profile.CANDIDATE):
            with self.subTest(profile=candidate):
                sample,kw,original=fixture()
                kw['request']=handoff.make_fixture_request(kw['model'],'CPU_ONLY',profile=candidate)
                kw['source_receipt']['acceleration']['profile']=candidate
                kw['acceleration_diagnostics']['profile']=candidate
                result=handoff.export_readonly_analysis(sample,**kw)
                self.assertEqual(result['status'],'READONLY_ANALYSIS_EXPORTED')
                self.assertFalse(result['snapshot']['parking']['passed'])
                self.assertEqual(result['snapshot']['acceleration_diagnostics']['model_consistency'],'DEVIATION')
                self.assertEqual(result['control_authority'],'NONE')
                self.assertFalse(result['actual_arm_enable'])
                self.assertEqual(original.generation,0)
                accepted=handoff.validate_analysis_consumption(result['snapshot'],sample=sample,
                    request=kw['request'],controller=kw['controller'],source_receipt=kw['source_receipt'],context=kw['context'])
                self.assertEqual(accepted['status'],'SAME_BOUNDARY_READONLY_ANALYSIS_ACCEPTED')


if __name__=='__main__':unittest.main()

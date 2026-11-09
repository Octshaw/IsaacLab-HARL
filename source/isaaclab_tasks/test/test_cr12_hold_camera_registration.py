"""Short CPU registration checks; no App or native imports."""
from pathlib import Path
import copy
import json
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_arm_positioning_registration import NativeBarrier
import _cr12_hold_camera_profile as profile
import _cr12_arm_positioning_profile as previous
import _cr12_task_station_planar_contract as base
import _cr12_hold_camera_supervision as review
import run_cr12_hold_camera as entry
import supervise_cr12_hold_camera as wrapper
import supervise_cr12_carrier_poisson_reference as shared


class HoldCameraRegistrationTests(unittest.TestCase):
    def test_observed_scheduler_repair_rejects_other_failure_shapes(self):
        folder=ROOT/'logs/scan_assignment/20261025_cr12_hold_camera'
        read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
        diagnosis=read(folder/'repro/attempt_01_scheduler_diagnosis.json')
        entry=read(folder/'attempt_01/result.json');outer=read(folder/'attempt_01/supervisor_result.json')
        original=copy.deepcopy((diagnosis,entry,outer))
        self.assertTrue(review.validate_scheduler_diagnosis(diagnosis,entry,outer)['verified'])
        self.assertEqual((diagnosis,entry,outer),original)
        for mode in ('next_boundary','different_owner','initialize_used','arm_used','force','other_failure','other_profile'):
            with self.subTest(mode=mode):
                d,e,o=copy.deepcopy(original)
                if mode=='next_boundary':d['events']['owner121_entry']['clock']['post_count']=122
                elif mode=='different_owner':d['events']['owner121_exit']['owner_token']=122
                elif mode=='initialize_used':d['camera_lifecycle']['initialize_calls']=1
                elif mode=='arm_used':e['runtime']['actual_arm_enable']=True
                elif mode=='force':o['forced_termination_any']=True
                elif mode=='other_failure':e['runtime']['first_failure']['category']='PHYSICAL_FAILURE'
                else:d['candidate']=previous.CANDIDATE
                with self.assertRaises(ValueError):review.validate_scheduler_diagnosis(d,e,o)

    def test_postseal_unknown_is_separate_and_preserves_original_summary(self):
        folder=ROOT/'logs/scan_assignment/20261025_cr12_hold_camera'
        d=json.loads((folder/'repro/attempt_01_scheduler_diagnosis.json').read_text(encoding='utf-8-sig'))
        entry=json.loads((folder/'attempt_01/result.json').read_text(encoding='utf-8-sig'))
        sealed=entry['sealed_probe']['acceleration_diagnostics']
        rows=[dict(d['events']['seal'],probe={'acceleration_diagnostics':copy.deepcopy(sealed)}),
            copy.deepcopy(d['events']['postseal_guard_failure'])]
        original=copy.deepcopy(entry)
        result=review.review_postseal_model_tail(entry,rows,sealed)
        self.assertEqual(result['unknown_delta'],1);self.assertEqual(entry,original)
        for mode in ('extra_delta','wrong_boundary','different_guard','new_source','unbound_seal'):
            with self.subTest(mode=mode):
                e,r,s=copy.deepcopy((entry,rows,sealed))
                if mode=='extra_delta':e['runtime']['acceleration_diagnostics']['unknown_interval_count']=2
                elif mode=='wrong_boundary':r[-1]['clock']['post_count']=122
                elif mode=='different_guard':r[-1]['message']='Different native failure'
                elif mode=='new_source':r.append(dict(event='mounted_native_sample',journal_sequence=9999))
                else:s['unknown_interval_count']=1
                with self.assertRaises(ValueError):review.review_postseal_model_tail(e,r,s)

    def test_accepted_offline_review_preserves_original_failed_projection(self):
        frozen=dict(prior_arm_reference={name:'BOUND' for name in review.REFERENCE_FILES},
            hold_camera_design_reference={name:'BOUND' for name in review.DESIGN_FILES},
            prior_arm_offline_review_reference=dict(path=review.OFFLINE_REVIEW.relative_to(ROOT).as_posix(),sha256='BOUND'))
        original=dict(candidate=previous.CANDIDATE,transfer_validation={'errors':['PRESERVED_ORIGINAL_PROJECTION_ERROR']})
        accepted=dict(status='REVIEW_COMPLETE',original_artifacts_unchanged=True,runtime_reexecuted=False,
            apps_created=0,physics_steps=0,native_operations=0,
            original_artifact_sha256={(review.PRIOR/name).relative_to(ROOT).as_posix():'BOUND' for name in review.REFERENCE_FILES},
            review=dict(protocol_records=dict(errors=[],complete=True,protocol_complete=True,
                arm_positioning=dict(positioned=True,independently_verified=True),
                prefix_verification={'identity':{'profile':previous.CANDIDATE}})))
        def check(binding,report):
            with (patch.object(review.planar,'sha',return_value='BOUND'),
                  patch.object(review.planar,'read_json',side_effect=lambda p:report if p==review.OFFLINE_REVIEW else original)):
                return review.read_prior(binding)
        self.assertTrue(check(frozen,accepted))
        self.assertEqual(original['transfer_validation']['errors'],['PRESERVED_ORIGINAL_PROJECTION_ERROR'])
        for mode in ('missing_binding','wrong_status','unverified','reexecuted','changed_original','old_error'):
            with self.subTest(mode=mode):
                f,a=copy.deepcopy((frozen,accepted))
                if mode=='missing_binding':f.pop('prior_arm_offline_review_reference')
                elif mode=='wrong_status':a['status']='NOT_REVIEWED'
                elif mode=='unverified':a['review']['protocol_records']['arm_positioning']['independently_verified']=False
                elif mode=='reexecuted':a['runtime_reexecuted']=True
                elif mode=='changed_original':a['original_artifact_sha256'][(review.PRIOR/'result.json').relative_to(ROOT).as_posix()]='OTHER'
                else:a['review']['protocol_records']['errors']=['NOT_FIXED']
                with self.assertRaises(ValueError):check(f,a)

    def test_explicit_profile_budgets_and_old_defaults(self):
        old=previous.profile_manifest()
        self.assertEqual(profile.CANDIDATE,'cr12_task_station_hold_camera_v1')
        self.assertTrue(profile.HOLD_CAMERA)
        self.assertFalse(getattr(previous,'HOLD_CAMERA',False))
        self.assertEqual((profile.TARGET_COUNT,profile.PREFIX_MEASUREMENT_COUNT,profile.ARM_COMMAND_LIMIT,
            profile.MEASUREMENT_COUNT,profile.SOURCE_LIMIT,profile.TOTAL_PHYSICS_LIMIT),(903,1023,1801,2824,2828,2832))
        for key,value in dict(apps=2,cumulative_tree_s=2500,owned_tree_s=1250,playing_s=850,
                playing_updates=3720,joint_target_getters_each=4629,camera_products=1,
                hold_capture_ticks=600,hold_off_ticks=240,final_feedback_ticks=1).items():
            with self.subTest(key=key):self.assertEqual(profile.LIMITS[key],value)
        self.assertEqual(base.profile_manifest(profile.CANDIDATE),profile.profile_manifest())
        self.assertEqual(previous.profile_manifest(),old)
        self.assertEqual(previous.ARM_COMMAND_LIMIT,960)

    def test_thin_entry_and_owned_dispatch(self):
        try:
            self.assertIs(wrapper.configure(),shared)
            self.assertIs(shared.transfer_helpers(),review)
            self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(2,2500))
            self.assertEqual(shared.role_limits(dict(run_role=profile.CASE)),
                dict(constructor_s=180,owned_tree_s=1250,closing_s=60))
            with self.assertRaises(ValueError):shared.attempt_path(3)
        finally:shared.configure_arm_positioning()
        with patch.object(entry.mounted,'main',return_value=0) as main:
            self.assertEqual(entry.main(['CPU_ONLY']),0)
            self.assertIs(main.call_args.kwargs['candidate_contract'],profile)
            self.assertIs(main.call_args.kwargs['validator'],review.validate_frozen)
        values=[object() for _ in range(5)]
        with patch.object(entry,'run_planar',return_value=42) as run:
            self.assertEqual(entry.run_hold_camera(*values),42)
            run.assert_called_once_with(*values,candidate_contract=profile)

if __name__=='__main__':unittest.main()

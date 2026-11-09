"""Strict profile and inert-import checks, separate from NumPy geometry tests."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_mobile_base_profile as profile


class MobileBaseProfileTests(unittest.TestCase):
    def test_budget_counts_original_arm_once(self):
        manifest=profile.profile_manifest()
        profile.validate_profile_manifest(manifest)
        self.assertEqual(manifest['admission_reserve_ticks'],1200+120+1800+12)
        self.assertEqual(manifest['admission_reserve_ticks'],3132)
        self.assertTrue(manifest['arm_budget_included_in_scanner_reserve'])
        self.assertLessEqual(3132,manifest['max_business_physics_ticks'])
        self.assertEqual(manifest['max_total_physics_ticks'],4322)
        self.assertEqual(manifest['max_business_transitions']*manifest['control_decimation'],4320)

    def test_manifest_is_fresh_json_and_fixed_m1n1(self):
        first=profile.profile_manifest();other=profile.profile_manifest()
        self.assertEqual((first['num_envs'],first['num_robots'],first['num_tasks']),(1,1,1))
        first['end_base_xyzyaw'][0]=100.
        self.assertEqual(other['end_base_xyzyaw'][0],.3)
        json.dumps(other,allow_nan=False)
        self.assertFalse(other['root_velocity_writes'])
        self.assertFalse(other['training_allowed'])

    def test_manifest_rejects_bool_numbers_missing_extra_changed_and_nonfinite(self):
        original=profile.profile_manifest()
        variants=[]
        for key,value in [('num_robots',True),('version',1.),('dt_seconds',1),('navigation_seconds',float('nan')),
                          ('root_velocity_writes',True),('transport_q_error_rad',.1),('profile','legacy')]:
            changed=copy.deepcopy(original);changed[key]=value;variants.append(changed)
        changed=copy.deepcopy(original);del changed['dt_seconds'];variants.append(changed)
        changed=copy.deepcopy(original);changed['extra']=None;variants.append(changed)
        for changed in variants:
            with self.subTest(changed=changed),self.assertRaises(profile.MobileProfileError):
                profile.validate_profile_manifest(changed)

    def test_two_endpoint_fd_budget_excludes_tracking_tolerance(self):
        linear=2*profile.FLOAT_POSITION_RESOLUTION_M/profile.DT+.5*profile.LINEAR_ACCELERATION_LIMIT*profile.DT
        angular=2*profile.FLOAT_ANGLE_RESOLUTION_RAD/profile.DT+.5*profile.YAW_ACCELERATION_LIMIT*profile.DT
        self.assertLessEqual(linear,profile.NATIVE_FD_LINEAR_TOLERANCE_M_S)
        self.assertLessEqual(angular,profile.NATIVE_FD_ANGULAR_TOLERANCE_RAD_S)
        self.assertLess(profile.NATIVE_FD_LINEAR_TOLERANCE_M_S,profile.BASE_POSITION_ERROR_M/profile.DT)
        self.assertEqual(profile.NATIVE_FD_LINEAR_TOLERANCE_M_S,.0017)
        self.assertEqual(profile.NATIVE_FD_ANGULAR_TOLERANCE_RAD_S,.0025)

    def test_import_has_no_torch_isaac_or_runtime_side_effects(self):
        command=[sys.executable,'-X','utf8','-B','-c',
            "import sys;sys.path.insert(0,'scripts/environments');import _cr12_mobile_base,_cr12_mobile_base_profile;"
            "assert not any(n=='torch' or n=='isaacsim' or n.startswith(('omni.','isaaclab.','pxr')) for n in sys.modules)"]
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,check=False)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':
    unittest.main()

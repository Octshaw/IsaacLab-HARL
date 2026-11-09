"""New bounded NumPy contracts; no App, Torch, PhysX or historical test suite."""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_mobile_base as mobile
import _cr12_mobile_base_profile as profile
from _cr12_collision_refinement import load_accepted_inputs


class MobileBaseMathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry = load_accepted_inputs(mobile.DEFAULT_URDF)
        cls.model = mobile.pc.KinematicModel.from_derived_urdf(mobile.DEFAULT_URDF)
        cls.plan = mobile.MobileBasePlan(cls.model)
        cls.guard = mobile.MobileSweptGuard(cls.model, cls.geometry['colliders'])

    def test_frozen_endpoints_and_hold_have_zero_derivatives(self):
        for tick, pose in ((0, profile.START_POSE), (720, profile.END_POSE), (840, profile.END_POSE)):
            with self.subTest(tick=tick):
                sample = self.plan.sample(tick)
                np.testing.assert_array_equal(sample['root_pose'], mobile.se2_pose(*pose))
                for field in ('link_linear_velocity_world', 'angular_velocity_world',
                              'link_linear_acceleration_world', 'angular_acceleration_world'):
                    np.testing.assert_allclose(sample[field], 0, atol=1e-14)

    def test_trajectory_finite_difference_speed_acceleration_and_arclength(self):
        samples = [self.plan.sample(t) for t in range(721)]
        positions = np.array([s['root_pose'][:3, 3] for s in samples])
        yaws = np.array([math.atan2(s['root_pose'][1, 0], s['root_pose'][0, 0]) for s in samples])
        v = np.diff(positions, axis=0)/profile.DT
        omega = np.diff(yaws)/profile.DT
        self.assertLessEqual(np.linalg.norm(v,axis=1).max(), profile.LINEAR_SPEED_LIMIT)
        self.assertLessEqual(np.linalg.norm(np.diff(v,axis=0)/profile.DT,axis=1).max(), profile.LINEAR_ACCELERATION_LIMIT)
        self.assertLessEqual(np.abs(omega).max(), profile.YAW_SPEED_LIMIT)
        self.assertLessEqual(np.abs(np.diff(omega)/profile.DT).max(), profile.YAW_ACCELERATION_LIMIT)
        self.assertAlmostEqual(float(np.linalg.norm(np.diff(positions,axis=0),axis=1).sum()), .3, places=12)
        midpoint = self.plan.sample(360)
        np.testing.assert_allclose(midpoint['link_linear_velocity_world'], [.09375,0,0], atol=1e-14)

    def test_quaternion_order_sign_yaw_wrap_and_invalid_inputs(self):
        q = np.array([math.cos(.3), 0., 0., math.sin(.3)])
        np.testing.assert_array_equal(mobile.xyzw_to_wxyz(mobile.wxyz_to_xyzw(q)), q)
        np.testing.assert_allclose(mobile.pc.pose_from_wxyz([0,0,0],q),
                                   mobile.pc.pose_from_wxyz([0,0,0],-q),atol=1e-14)
        self.assertAlmostEqual(mobile.wrap_yaw(math.radians(-358)),math.radians(2))
        for invalid in ([2,0,0,0], [float('nan'),0,0,1], [1,0,0]):
            with self.subTest(invalid=invalid), self.assertRaises(mobile.MobileBaseError):
                mobile.wxyz_to_xyzw(invalid)
        for tick in (-1, .5, True, float('nan')):
            with self.subTest(tick=tick), self.assertRaises(mobile.MobileBaseError):
                self.plan.sample(tick)

    def test_goal_is_immutable_and_relative_goal_changes(self):
        digest = self.plan.world_goal_sha256
        target = self.plan.world_goal
        target[:] = 0
        self.assertEqual(self.plan.world_goal_sha256, digest)
        self.assertEqual(self.plan.world_goal[3,3],1)
        with self.assertRaises(AttributeError):
            self.plan._target_bytes = b'bad'
        first = self.plan.sample(0)['root_pose']; last = self.plan.sample(720)['root_pose']
        self.assertFalse(np.allclose(self.plan.base_relative_goal(first),self.plan.base_relative_goal(last)))
        for root in (first,last):
            np.testing.assert_allclose(root @ self.plan.base_relative_goal(root),self.plan.world_goal,atol=1e-12)
        expected = mobile.pc.scanner_from_ee(self.model.forward(np.radians(profile.GOAL_Q_DEG),last)['link_6'])
        np.testing.assert_array_equal(self.plan.world_goal,expected)

    def test_fk_scanner_transports_with_base_and_preserves_joint_state(self):
        q = np.radians(profile.GOAL_Q_DEG)
        local = mobile.pc.scanner_from_ee(self.model.forward(q,np.eye(4))['link_6'])
        for tick in (0,120,360,720):
            with self.subTest(tick=tick):
                root = self.plan.sample(tick)['root_pose']
                actual = mobile.pc.scanner_from_ee(self.model.forward(q,root)['link_6'])
                np.testing.assert_allclose(actual,root@local,atol=1e-12)

    def test_com_link_velocity_reference_point_roundtrip(self):
        rotation = mobile.se2_pose(0,0,0,math.pi/2)[:3,:3]
        link = np.array([.05,.02,0.]); angular = np.array([0.,0.,.1]); com = np.array([.2,0.,0.])
        expected = np.array([.03,.02,0.])
        np.testing.assert_allclose(mobile.link_to_com_velocity(link,angular,rotation,com),expected,atol=1e-14)
        np.testing.assert_allclose(mobile.com_to_link_velocity(expected,angular,rotation,com),link,atol=1e-14)
        # The COM finite difference is a different velocity than the link one.
        before=self.plan.sample(359)['root_pose'];after=self.plan.sample(360)['root_pose']
        v,w=mobile.interval_velocity(before,after)
        com_fd=((after[:3,:3]@com+after[:3,3])-(before[:3,:3]@com+before[:3,3]))/profile.DT
        self.assertGreater(np.linalg.norm(com_fd-v),.01)
        self.assertLess(abs(w[2]-self.plan.sample(360)['angular_velocity_world'][2]),profile.NATIVE_FD_ANGULAR_TOLERANCE_RAD_S)

    def test_reference_velocity_is_not_interval_average(self):
        before=self.plan.sample(119)['root_pose'];after=self.plan.sample(120)['root_pose']
        v,w=mobile.interval_velocity(before,after)
        instantaneous=self.plan.sample(120)
        self.assertGreater(np.linalg.norm(v-instantaneous['link_linear_velocity_world']),0)
        self.assertLess(np.linalg.norm(v-instantaneous['link_linear_velocity_world']),.5*profile.LINEAR_ACCELERATION_LIMIT*profile.DT)
        self.assertLess(np.linalg.norm(w-instantaneous['angular_velocity_world']),.5*profile.YAW_ACCELERATION_LIMIT*profile.DT)

    def test_first_second_window_requires_actual_resolvable_motion(self):
        window=mobile.MechanismWindow(self.plan)
        for tick in range(121):
            result=window.observe(tick,self.plan.sample(tick)['root_pose'],np.zeros(6))
            self.assertEqual(result['passed'],tick==120)
        self.assertGreater(result['required_translation_m'],.009)
        self.assertGreater(result['required_angle_rad'],.007)
        zero=mobile.MechanismWindow(self.plan)
        with self.assertRaises(mobile.MobileBaseError):
            for tick in range(121):
                zero.observe(tick,self.plan.sample(0)['root_pose'],np.zeros(6))
        self.assertFalse(zero.passed)
        self.assertLess(zero._last_tick,120)

    def test_window_rejects_missing_duplicate_and_late_samples(self):
        for first in (1,120):
            with self.subTest(first=first), self.assertRaises(mobile.MobileBaseError):
                mobile.MechanismWindow(self.plan).observe(first,self.plan.sample(first)['root_pose'],np.zeros(6))
        window=mobile.MechanismWindow(self.plan)
        window.observe(0,self.plan.sample(0)['root_pose'],np.zeros(6))
        with self.assertRaises(mobile.MobileBaseError):
            window.observe(0,self.plan.sample(0)['root_pose'],np.zeros(6))

    def test_base_hold_requires_real_120_tick_span_and_stationary_readback(self):
        hold=mobile.BaseHoldMonitor(self.plan);root=self.plan.sample(720)['root_pose']
        for tick in range(720,841):
            result=hold.observe(tick,root,np.zeros(6),np.zeros(3),np.zeros(3))
            self.assertEqual(result['reached'],tick==840)
        self.assertEqual(result['samples'],121);self.assertEqual(result['stable_span_s'],1.)
        with self.assertRaises(mobile.MobileBaseError):
            mobile.BaseHoldMonitor(self.plan).observe(720,root,np.zeros(6),[.001,0,0],[0,0,0])
        with self.assertRaises(mobile.MobileBaseError):
            mobile.BaseHoldMonitor(self.plan).observe(720,self.plan.sample(0)['root_pose'],np.zeros(6),[0,0,0],[0,0,0])

    def test_tracking_rejects_position_orientation_and_transport_q_outside_bounds(self):
        root=self.plan.sample(120)['root_pose']
        shifted=root.copy();shifted[0,3]+=profile.BASE_POSITION_ERROR_M*1.01
        tilted=root.copy();tilted[:3,:3]=mobile.pc.rotation_axis_angle([1,0,0],profile.BASE_ORIENTATION_ERROR_RAD*1.01)@tilted[:3,:3]
        q=np.zeros(6);q[2]=profile.TRANSPORT_Q_ERROR_RAD*1.01
        for pose,joints in ((shifted,np.zeros(6)),(tilted,np.zeros(6)),(root,q)):
            with self.subTest(pose=pose.tolist(),q=joints.tolist()),self.assertRaises(mobile.MobileBaseError):
                self.plan.validate_tracking(pose,120,joints)

    def test_interval_rotation_enclosure_contains_interior_extrema(self):
        # Arc bulges outside both endpoints in Y; endpoint-only boxes miss it.
        points=np.array([[2.,0.,1.]])
        before=mobile.se2_pose(0,0,0,math.radians(10))
        after=mobile.se2_pose(0,0,0,math.radians(170))
        lower,upper,padding=mobile.swept_aabb_between_roots(points,before,after)
        interior=np.array([0.,2.,1.])
        endpoint_y=max((points@before[:3,:3].T)[0,1],(points@after[:3,:3].T)[0,1])
        self.assertLess(endpoint_y,interior[1])
        self.assertTrue(np.all(interior>=lower));self.assertTrue(np.all(interior<=upper));self.assertGreater(padding,0)

    def test_thin_wall_rejected_even_when_both_endpoints_are_clear(self):
        point=np.array([[0.,0.,1.]])
        a=mobile.se2_pose(0,0,0,0);b=mobile.se2_pose(.002,0,0,0)
        wall=(np.array([.00099,-.01,.99]),np.array([.00101,.01,1.01]))
        for pose in (a,b):
            p=point[0]+pose[:3,3]
            self.assertFalse(mobile._overlap((p,p),wall))
        lower,upper,_=mobile.swept_aabb_between_roots(point,a,b)
        self.assertTrue(mobile._overlap((lower,upper),wall))

    def test_remote_obstacle_admitted_and_intersecting_obstacle_rejected(self):
        remote=mobile.MobileSweptGuard(self.model,self.geometry['colliders'],
            [dict(name='remote',lower=[4.,4.,0.],upper=[4.2,4.2,4.])])
        self.assertEqual(remote.check_interval(360)['obstacle_shape_checks'],10)
        blocked=mobile.MobileSweptGuard(self.model,self.geometry['colliders'],
            [dict(name='blocked',lower=[.1,-.1,1.3],upper=[.2,.1,1.5])])
        with self.assertRaises(mobile.MobileBaseError):
            blocked.check_interval(360)

    def test_margin_encloses_bounded_joint_base_pose_and_rotation_perturbations(self):
        # Finite corner probes validate implementation of the analytic bounds;
        # the bound itself, not these samples, covers the continuous interval.
        for tick in (1,120,360,720):
            envelope=self.guard.check_interval(tick)
            lower=np.array(envelope['lower']);upper=np.array(envelope['upper'])
            for sign in (-1.,1.):
                root=self.plan.sample(tick)['root_pose']
                root[:3,3]+=sign*profile.BASE_POSITION_ERROR_M*np.ones(3)/math.sqrt(3)
                root[:3,:3]=mobile.pc.rotation_axis_angle([1,1,1],sign*profile.BASE_ORIENTATION_ERROR_RAD)@root[:3,:3]
                for signs in itertools.product((-1.,1.),repeat=6):
                    q=np.array(signs)*profile.TRANSPORT_Q_ERROR_RAD
                    poses=self.model.forward(q,root)
                    for c in self.geometry['colliders']:
                        corners=mobile._corners(c['local_bbox_min'],c['local_bbox_max'])
                        world=corners@poses[c['body']][:3,:3].T+poses[c['body']][:3,3]
                        self.assertTrue(np.all(world>=lower-1e-12));self.assertTrue(np.all(world<=upper+1e-12))

    def test_same_adjacent_exemptions_and_agv_ground_are_separate(self):
        evidence=self.guard.check_interval(360)
        self.assertEqual(self.guard.self_evidence['forbidden_pairs'],32)
        self.assertEqual(self.guard.self_evidence['exempt_pairs'],13)
        self.assertGreater(self.guard.self_evidence['minimum_separation_m'],0)
        self.assertEqual(evidence['agv_ground_exempt_shapes'],3)
        self.assertGreater(evidence['minimum_arm_ground_m'],1.)
        self.assertLess(evidence['lower'][2],0)  # Whole robot is NOT a ground-clearance proof.

    def test_full_preflight_preserves_original_geometry_and_reaches_one_nominal_goal(self):
        result=mobile.run_mobile_preflight()
        self.assertEqual(result['status'],profile.PREFLIGHT_PASS)
        self.assertEqual(result['original_navigation_AABB_checks'],721)
        self.assertEqual(result['interval_count'],720)
        self.assertEqual(result['docking_candidates'],1)
        arm=result['nominal_post_parking_arm']
        self.assertGreaterEqual(arm['stable_samples'],121)
        self.assertLessEqual(arm['ticks_to_arrival'],960)
        self.assertEqual(arm['original_AABB_checks'],3*arm['ticks_to_arrival'])
        self.assertEqual(arm['trust_anchor_q_rad'],[0.]*6)
        self.assertFalse(result['physics_runtime_performed']);self.assertFalse(result['native_motion_established'])
        json.dumps(result,allow_nan=False)


if __name__ == '__main__':
    unittest.main()

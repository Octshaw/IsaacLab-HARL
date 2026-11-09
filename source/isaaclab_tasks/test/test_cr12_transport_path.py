"""Analytic toy scenes for continuous capsule admission, never runtime evidence."""
from pathlib import Path
import dataclasses
import json
import math
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
from _cr12_transport_path import CircleFootprint, NavigationMargins, ObstacleBox, ObstacleMap, check_path

ZERO=NavigationMargins(0.,0.,0.,0.,0.)

class PathTests(unittest.TestCase):
    def setUp(self):
        self.footprint=CircleFootprint((-.3,-.4,0.),(.3,.4,2.),'synthetic radius .5 box',ZERO)
        self.route=[(-2.,0.,0.),(2.,0.,0.)]

    def obstacle(self, lower, upper, name='toy'):
        return ObstacleBox(name,lower,upper,'analytic toy geometry','SYNTHETIC_TEST')

    def map(self, obstacles=(), **changes):
        values=dict(obstacles=obstacles,source='synthetic CPU scene',revision='toy-v1',
            scope='only declared toy obstacles; support plane excluded',state='CURRENT_OFFLINE_SNAPSHOT',
            explicit_empty_scene=not obstacles)
        values.update(changes);return ObstacleMap(**values)

    def check(self, obstacles=(), route=None, footprint=None, **kwargs):
        return check_path(self.route if route is None else route, footprint=footprint or self.footprint,
            obstacle_map=self.map(obstacles),expected_map_revision='toy-v1',source='synthetic planned line',**kwargs)

    def test_thin_middle_wall_blocks_despite_safe_endpoints(self):
        wall=self.obstacle((0.,-.05,0.),(0.,.05,2.))
        result=self.check((wall,));self.assertEqual(result['status'],'PATH_BLOCKED')
        self.assertEqual(result['blockers'][0]['remaining_clearance_m'],-.5)
        for endpoint in (-2.,2.):
            with self.subTest(endpoint=endpoint):
                self.assertTrue(self.check((wall,),route=[(endpoint,0.,0.)]*2)['path_admitted'])

    def test_capsule_corner_distance_and_boundary_contact(self):
        # A point obstacle sqrt(.3^2+.4^2)=.5 from endpoint touches capsule.
        obstacle=self.obstacle((1.3,.4,1.),(1.3,.4,1.))
        self.assertFalse(self.check((obstacle,),route=[(0.,0.,0.),(1.,0.,0.)])['path_admitted'])
        farther=self.obstacle((1.3001,.4001,1.),(1.3001,.4001,1.))
        self.assertTrue(self.check((farther,),route=[(0.,0.,0.),(1.,0.,0.)])['path_admitted'])

    def test_offset_B_origin_uses_farthest_corner_and_covers_turn(self):
        fp=CircleFootprint((-.2,-.1,0.),(1.,.1,2.),'offset toy body',ZERO)
        self.assertAlmostEqual(fp.radius_m,math.hypot(1.,.1))
        self.assertGreater(fp.radius_m,math.hypot(.6,.1))
        obstacle=self.obstacle((-.02,.8,1.),(.02,.82,1.1))
        result=self.check((obstacle,),route=[(0.,0.,0.),(0.,0.,math.pi)],footprint=fp)
        self.assertFalse(result['path_admitted'])  # Middle yaw pi/2 is covered.

    def test_polyline_checks_second_leg_and_shared_turn(self):
        obstacle=self.obstacle((1.98,1.,1.),(2.02,1.,1.2))
        result=self.check((obstacle,),route=[(-2.,0.,0.),(2.,0.,0.),(2.,2.,math.pi/2)])
        self.assertFalse(result['path_admitted']);self.assertEqual(result['blockers'][0]['segment'],1)

    def test_overhead_beam_is_projected_even_without_ground_contact(self):
        beam=self.obstacle((-.01,-.1,1.5),(.01,.1,1.6),'suspended beam')
        result=self.check((beam,))
        self.assertEqual(result['status'],'PATH_BLOCKED')
        above=self.obstacle((-.01,-.1,20.),(.01,.1,21.),'higher than robot')
        self.assertFalse(self.check((above,))['path_admitted'])  # Deliberately conservative, no slicing.

    def test_explicit_empty_is_distinct_from_unknown_or_stale_map(self):
        self.assertTrue(self.check()['path_admitted'])
        self.assertIsNone(self.check()['minimum_clearance_m'])
        cases=[None,self.map(state='UNKNOWN'),self.map(state='STALE'),
               self.map(explicit_empty_scene=False),self.map(revision='wrong-version')]
        for index,value in enumerate(cases):
            with self.subTest(index=index):
                result=check_path(self.route,footprint=self.footprint,obstacle_map=value,
                    expected_map_revision='toy-v1',source='toy')
                self.assertFalse(result['path_admitted'])
                self.assertIn(result['status'],('INPUT_INVALID','MAP_UNKNOWN'))

    def test_units_frame_nonfinite_shape_fail_closed(self):
        for changes in ({'frame':'COM'},{'units':'mm_deg'},{'route':[(0.,0.),(1.,0.)]},
                        {'route':[(float('nan'),0.,0.),(1.,0.,0.)]}):
            with self.subTest(changes=str(changes)):
                self.assertEqual(self.check(**changes)['status'],'INPUT_INVALID')
        with self.assertRaises(ValueError):self.obstacle((0.,0.,0.),(float('inf'),1.,1.))
        with self.assertRaises(ValueError):self.map((self.obstacle((0.,0.,0.),(1.,1.,1.)),)*2)

    def test_numerical_overflow_cannot_produce_pass(self):
        result=self.check(route=[(-1e308,0.,0.),(1e308,0.,0.)])
        self.assertEqual(result['status'],'INPUT_INVALID')

    def test_margin_layers_preserve_contacts_and_do_not_readd_inner_margin(self):
        fp=CircleFootprint((-.3,-.4,0.),(.3,.4,2.),'toy envelope')
        info=fp.diagnostics()
        self.assertAlmostEqual(info['navigation_radius_m'],.5+.0005+.004+.01+2*math.sqrt(4.25)*math.sin(.001/2))
        self.assertFalse(info['internal_arm_margin_added_again'])
        self.assertEqual(info['margins_m']['robot_contact'],.002)
        obstacle=self.obstacle((0.,.51,1.),(0.,.51,1.))
        self.assertTrue(self.check((obstacle,))['path_admitted'])
        self.assertFalse(self.check((obstacle,),footprint=fp)['path_admitted'])

    def test_rigid_scene_translation_and_frozen_input_identity(self):
        obstacle=self.obstacle((0.,1.,0.),(.1,1.1,1.))
        original=self.check((obstacle,))
        moved=self.obstacle((13.,-6.,0.),(13.1,-5.9,1.))
        shifted=self.check((moved,),route=[(11.,-7.,.8),(15.,-7.,-.2)])
        self.assertEqual(original['status'],shifted['status'])
        self.assertAlmostEqual(original['minimum_clearance_m'],shifted['minimum_clearance_m'])
        with self.assertRaises(dataclasses.FrozenInstanceError):self.footprint.bounds_upper_B_m=(99.,99.,99.)
        json.dumps(shifted,allow_nan=False)

if __name__=='__main__':unittest.main()

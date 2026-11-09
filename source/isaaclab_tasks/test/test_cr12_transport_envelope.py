"""CPU geometry only: real source assets, explicit saved poses, and labeled toys."""
from __future__ import annotations

import ast
import copy
from dataclasses import replace
import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_transport_envelope as e
import _cr12_transport_envelope_contract as c


class EnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry=e.load_cr12_geometry()

    def real(self,q=None,**kwargs):
        return e.check_envelope([0.]*6 if q is None else q,geometry=self.geometry,**kwargs)

    @staticmethod
    def toy(name='elbow',lower=(-.1,-.1,.1),upper=(.1,.1,.3),fixed=False):
        return dict(part=name,body='synthetic_body',fixed=fixed,lower=list(lower),upper=list(upper))

    def test_real_assets_cover_fixed_links_and_scanner_visual_union_collision(self):
        parts={p.name:p for p in self.geometry.parts}
        self.assertEqual(tuple(parts),e.PART_NAMES)
        self.assertEqual(len(self.geometry.collision_parts),10)
        self.assertEqual({p.name for p in parts.values() if p.fixed},{'agv','elevate','base_link'})
        self.assertEqual(parts['scanner'].body,'link_6')
        self.assertEqual(parts['agv'].lower[0],-.527)
        self.assertAlmostEqual(parts['agv'].lower[2],-.052999939,places=12)
        self.assertTrue(all({item[0] for item in p.geometry_sources}=={'visual','collision'} for p in parts.values()))
        r=self.real(source={'kind':'nominal_asset_zero'})
        self.assertTrue(r['contained']);self.assertEqual(r['evidence_kind'],'source_asset_geometry')
        self.assertEqual(r['minimum_fixed_margin_m'],0.)
        self.assertGreater(r['minimum_moving_margin_m'],0.)
        self.assertFalse(r['geometry']['camera_is_extra_solid'])
        json.dumps(r,allow_nan=False)

    def test_world_translation_yaw_and_explicit_quaternion_orders(self):
        q=np.radians([.5,-.25,.3,0.,.4,-.2])
        yaw=.7;quat=[math.cos(yaw/2),0.,0.,math.sin(yaw/2)]
        initial=self.real(q)
        translated=self.real(q,root_pose_wxyz=[12.,-7.,.053,*quat])
        self.assertEqual(initial['contained'],translated['contained'])
        for a,b in zip(initial['parts_bounds_B'],translated['parts_bounds_B']):
            np.testing.assert_allclose(a['lower'],b['lower'],atol=1e-12,rtol=0)
            np.testing.assert_allclose(a['upper'],b['upper'],atol=1e-12,rtol=0)
        xyz=[0.,0.,math.sin(yaw/2),math.cos(yaw/2)]
        np.testing.assert_allclose(e.pose_matrix([1,2,3],quat,order='wxyz'),
            e.pose_matrix([1,2,3],xyz,order='xyzw'),atol=1e-15,rtol=0)
        with self.assertRaises(ValueError):e.pose_matrix([0,0,0],quat,order='guess')
        wrong=e.pose_matrix([0,0,0],xyz,order='wxyz')
        self.assertFalse(np.allclose(wrong,e.pose_matrix([0,0,0],xyz,order='xyzw')))

    def test_scanner_point_inside_does_not_cover_elbow_or_bracket(self):
        for outside_name in ('elbow','scanner_bracket'):
            with self.subTest(part=outside_name):
                shapes=[self.toy('scanner_near_origin'),self.toy(outside_name,upper=(.55,.1,.3))]
                result=e.check_part_bounds(shapes)
                self.assertFalse(result['contained']);self.assertEqual(result['evidence_kind'],'synthetic_geometry')
                self.assertIn((outside_name,'x'),[(v['part'],v['axis']) for v in result['violations']])

    def test_transport_height_and_fixed_attachment_are_checked(self):
        for shape in (self.toy('high_tool',upper=(.1,.1,3.31)),
                      self.toy('fixed_overhang',upper=(.6,.1,.3),fixed=True)):
            with self.subTest(part=shape['part']):
                result=e.check_part_bounds([shape])
                self.assertFalse(result['contained'])
                self.assertTrue(result['violations'][0]['proxy_outside_not_collision_proof'])

    def test_nonzero_poses_and_actual_c0_above_old_point_one_degree(self):
        nominal=[.5,-.25,.3,0.,.4,-.2]
        result=self.real(np.radians(nominal),source={'kind':'synthetic_nonzero_q_on_real_asset'})
        self.assertTrue(result['contained']);self.assertFalse(result['zero_point_one_degree_guard_applied'])
        path=ROOT/'logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/transport_hold_ticks.jsonl'
        row=json.loads(path.read_text().splitlines()[-1])
        self.assertGreater(max(abs(v) for v in row['q']),math.radians(.1))
        actual=self.real(row['q'],source={'kind':'saved_actual','path':str(path),'clock':row['clock']})
        self.assertTrue(actual['contained']);self.assertEqual(actual['pose_source']['kind'],'saved_actual')
        self.assertEqual(actual['dynamic_transport_status'],'NOT_ESTABLISHED')

    def test_hard_limit_and_independent_self_collision_failure_are_not_overridden(self):
        r=self.real([2*math.pi,0.,0.,0.,0.,0.])
        self.assertTrue(r['contained']);self.assertEqual(r['joint_hard_limits']['status'],'FAIL')
        self.assertEqual(r['static_eligibility'],'BLOCKED')
        for guard in ('self_collision','ground_collision','native_fk_frame','freshness','command_velocity_torque'):
            with self.subTest(guard=guard):
                r=self.real(guards={guard:'FAIL'})
                self.assertTrue(r['contained']);self.assertTrue(r['known_guard_failure'])
                self.assertEqual(r['static_eligibility'],'BLOCKED');self.assertFalse(r['production_admission'])
        normal=self.real()
        self.assertTrue(all(v=='UNKNOWN' for v in normal['independent_guards'].values()))
        self.assertIn('no contact/native proof',normal['nominal_collision_guard']['scope'])

    def test_invalid_numeric_shape_units_frame_identity_and_unknown_geometry(self):
        cases=[dict(q=[float('nan')]*6),dict(q=[0.]*5),dict(units='mm'),dict(frame='COM'),
               dict(identity='another_robot'),dict(root_pose_wxyz=[0.]*7),
               dict(root_pose_wxyz=[0.,0.,float('inf'),1.,0.,0.,0.]),
               dict(source={'value':float('nan')}),dict(guards={'self_collision':True})]
        for kwargs in cases:
            with self.subTest(input=list(kwargs)):
                q=kwargs.pop('q',[0.]*6);result=self.real(q,**kwargs)
                self.assertEqual(result['input_status'],'INVALID');self.assertIsNone(result['contained'])
        for geometry in (None,replace(self.geometry,parts=self.geometry.parts[:-1]),replace(self.geometry,identity='unknown')):
            with self.subTest(geometry=type(geometry).__name__):
                self.assertEqual(e.check_envelope([0.]*6,geometry=geometry)['input_status'],'INVALID')

    def test_fixed_boundary_and_moving_reserve_are_separate(self):
        contract=c.candidate_manifest();lo=contract['bounds_B_m']['lower'];hi=contract['bounds_B_m']['upper']
        fixed=e.check_part_bounds([self.toy('fixed_body',lo,hi,True)])
        self.assertTrue(fixed['contained']);self.assertEqual(fixed['minimum_margin_m'],0.)
        inside_lo=np.asarray(lo)+.020;inside_hi=np.asarray(hi)-.020
        moving=e.check_part_bounds([self.toy('moving',inside_lo,inside_hi)])
        self.assertTrue(moving['contained'])
        outside_hi=inside_hi.copy();outside_hi[0]+=.00005
        rejected=e.check_part_bounds([self.toy('moving',inside_lo,outside_hi)])
        self.assertFalse(rejected['contained']);self.assertAlmostEqual(rejected['minimum_margin_m'],-.00005)

    def test_candidate_never_expands_with_q_or_accepts_modified_dimensions(self):
        frozen=c.candidate_manifest();before=copy.deepcopy(frozen)
        self.real([0.,1.5,-.5,0.,0.,0.],candidate=frozen)
        self.assertEqual(frozen,before);self.assertEqual(c.candidate_manifest(),before)
        changed=copy.deepcopy(frozen);changed['bounds_B_m']['upper'][0]+=1.
        self.assertEqual(self.real(candidate=changed)['input_status'],'INVALID')
        with self.assertRaises(ValueError):c.candidate_manifest('adaptive')

    def test_invalid_synthetic_geometry_is_unknown_not_empty_space(self):
        for shapes in ([],[self.toy(lower=(float('nan'),0,0))],
                       [self.toy(lower=(0,0,0),upper=(0,0,0))],[self.toy(),self.toy()]):
            with self.subTest(shapes=len(shapes)):
                r=e.check_part_bounds(shapes)
                self.assertEqual(r['input_status'],'INVALID');self.assertIsNone(r['contained'])

    def test_tampered_geometry_cannot_reuse_asset_identity_or_claim_source_provenance(self):
        modified=replace(self.geometry.parts[0],lower=(-.1,-.1,0.),upper=(.1,.1,.1))
        for geometry in (replace(self.geometry,parts=(modified,*self.geometry.parts[1:])),
                         replace(self.geometry,source_sha256=()),
                         replace(self.geometry,derived_path='unknown.urdf'),
                         replace(self.geometry,_load_origin=None)):
            with self.subTest(geometry=geometry.snapshot_sha256):
                self.assertEqual(e.check_envelope([0.]*6,geometry=geometry)['input_status'],'INVALID')
        r=e.check_part_bounds([self.toy()],evidence_kind='source_asset_geometry')
        self.assertEqual(r['input_status'],'INVALID')

    def test_module_has_no_runtime_setter_camera_or_authority_side_effects(self):
        forbidden={'step','reset','set_root_transforms','write_root_pose_to_sim','write_joint_state_to_sim',
                   'begin_request','request_off','ack','backward'}
        for module in (e,c):
            tree=ast.parse(Path(module.__file__).read_text())
            for node in ast.walk(tree):
                if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute):
                    self.assertNotIn(node.func.attr,forbidden)
        self.assertNotIn('torch',sys.modules);self.assertNotIn('isaacsim',sys.modules)
        self.assertNotIn('omni.kit.app',sys.modules)


if __name__=='__main__':unittest.main()

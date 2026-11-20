"""CPU-only authored interface and unchanged fast-path contracts."""
import copy
from dataclasses import replace
import itertools
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_authored_collision_refinement as fine
from _cr12_asset_math import rpy_matrix
from _cr12_collision_refinement import box_from_bounds,pair_separation,SHAPE_BODIES,BODY_NAMES
from _cr12_runtime_support import _check_geometry,DriveCheckError

PROFILE='cpu_interface_fixture'
def shape(name,body,vertices=None):
    points=np.array(list(itertools.product([-.0001,.0001],repeat=3))) if vertices is None else vertices
    item=dict(path='/World/Test/'+body+'/collisions/'+name+'/mesh',body=body,local_bbox_min=[-1.]*3,local_bbox_max=[1.]*3)
    return fine.CollisionSnapshot.from_mesh_points(item,points,np.eye(4),body_path='/World/Test/'+body,
        scene_path='/World/physicsScene',approximation='convexHull',provenance='SYNTHETIC_CPU_INTERFACE_FIXTURE',profile=PROFILE)

def invoke(a,b,poses,**kw):
    original=pair_separation(box_from_bounds(a.lower,a.upper,poses[a.body]),box_from_bounds(b.lower,b.upper,poses[b.body]))
    return fine.refine_pair(a,b,poses,kw.pop('original',original),expected_ids=kw.pop('expected_ids',(a.identity,b.identity)),**kw)

class AuthoredSnapshotTests(unittest.TestCase):
    def test_nontrivial_transform_exact_roundtrip_no_double_transform(self):
        raw=np.array([[1,2,3],[-2,1,2],[0,3,-1],[2,-2,1]],np.float32)
        local=np.eye(4);local[:3,:3]=rpy_matrix([.3,-.2,.7])@np.diag([.001,.002,.003]);local[:3,3]=[.2,-.3,.4]
        item=dict(path='/World/Test/link_2/collisions/x/mesh',body='link_2',local_bbox_min=[-1.]*3,local_bbox_max=[1.]*3)
        obj=fine.CollisionSnapshot.from_mesh_points(item,raw,local,body_path='/World/Test/link_2',scene_path='/World/physicsScene',
            approximation='convexHull',provenance='SYNTHETIC_CPU_INTERFACE_FIXTURE',profile=PROFILE)
        restored=fine.CollisionSnapshot.from_record(json.loads(json.dumps(obj.record())))
        self.assertEqual(restored,obj)
        np.testing.assert_array_equal(restored.vertices,raw.astype(float)@local[:3,:3].T+local[:3,3])
        self.assertFalse(restored.vertices.flags.writeable)
        changed=copy.deepcopy(obj.record());changed['metadata']['body_path']='/World/Other/link_2'
        with self.assertRaises(ValueError):fine.CollisionSnapshot.from_record(changed)

    def test_current_identity_pose_cache_and_original_result(self):
        a,b=shape('a','A'),shape('b','B');poses=dict(A=np.eye(4),B=np.eye(4));poses['B'][0,3]=.01
        valid=invoke(a,b,poses);self.assertTrue(valid['separated'])
        self.assertFalse(invoke(a,b,poses,expected_ids=('old',b.identity))['separated'])
        broken=replace(a,vertices_bytes=(a.vertices+1).astype('<f8').tobytes())
        self.assertFalse(invoke(broken,b,poses)['separated'])
        hints=(fine.DirectionHint((1,0,0),None,'stale hint',('old','old')),)
        poses['B'][0,3]=0
        result=invoke(a,b,poses,directions=hints)
        self.assertFalse(result['separated']);self.assertIn('DIRECTION_GEOMETRY_IDENTITY_MISMATCH',result['fine']['ignored_hints'])
        stale=dict(valid['original'],separated=True)
        self.assertFalse(invoke(a,b,poses,original=stale)['separated'])
        stale=dict(valid['original'],gap_m=float('nan'))
        self.assertFalse(invoke(a,b,poses,original=stale)['separated'])
        malformed=dict(poses);malformed['B']=np.full((4,4),np.nan)
        self.assertFalse(fine.refine_pair(a,b,malformed,valid['original'],expected_ids=(a.identity,b.identity))['separated'])

    def test_world_cube_and_original_tolerance(self):
        a,b=shape('a','A'),shape('b','B');poses=dict(A=np.eye(4),B=np.eye(4))
        diag=np.ones(3)/np.sqrt(3)
        for distance,expected in ((.0054,False),(.008,True)):
            poses['B'][:3,3]=diag*distance
            self.assertEqual(invoke(a,b,poses)['separated'],expected)
        for excess,expected in ((.5e-6,False),(2e-6,True)):
            poses['B'][:3,3]=[.004+.0002+excess,0,0]
            self.assertEqual(invoke(a,b,poses)['separated'],expected)
        self.assertFalse(invoke(a,b,poses,margin=.001)['separated'])

    def test_runtime_fast_path_touch_and_tiny_overlap_not_offline_guard(self):
        shapes=[dict(path=f'/World/Test/{b}/collisions/{n}/mesh',body=b,local_bbox_min=[-.5]*3,local_bbox_max=[.5]*3) for n,b in SHAPE_BODIES.items()]
        poses={b:np.eye(4) for b in BODY_NAMES}
        for i,b in enumerate(BODY_NAMES):poses[b][:3,3]=[i*20.,0,5]
        # Only link_2/link_4 are near each other; retain exact old AABB boundary.
        poses['link_4']=poses['link_2'].copy();poses['link_4'][0,3]+=1.004
        # Use power-of-two bounds and zero offset to make exact touching arithmetic.
        poses['link_4'][0,3]=poses['link_2'][0,3]+1.
        rejector=Mock();rejector.check.side_effect=AssertionError('Fast path invoked fine geometry')
        _check_geometry(shapes,poses,0.,refine=True,vertex_refiner=rejector)
        rejector.check.assert_not_called()
        poses['link_4'][0,3]-=1e-8
        with self.assertRaises(DriveCheckError) as caught:_check_geometry(shapes,poses,0.,refine=True)
        self.assertEqual(caught.exception.category,'geometry_guard')

    def test_missing_and_invalid_new_data_do_not_break_independent_fast_path(self):
        context=dict(geometry={},info={});fine.restore_context(context)
        self.assertNotIn('_collision_refiner',context)
        context['geometry']['collision_refinement']={}
        fine.restore_context(context);self.assertIsNotNone(context['_collision_refiner'].error)
        shapes=[dict(path=f'/World/Test/{b}/collisions/{n}/mesh',body=b,local_bbox_min=[-.5]*3,local_bbox_max=[.5]*3) for n,b in SHAPE_BODIES.items()]
        poses={b:np.eye(4) for b in BODY_NAMES}
        for i,b in enumerate(BODY_NAMES):poses[b][:3,3]=[i*20.,0,5]
        _check_geometry(shapes,poses,.002,refine=True,vertex_refiner=context['_collision_refiner'])
        poses['link_4']=poses['link_2'].copy()
        records=[]
        with self.assertRaises(DriveCheckError):_check_geometry(shapes,poses,.002,refine=True,vertex_refiner=context['_collision_refiner'],refinement_records=records)
        self.assertFalse(records[0]['separated'])

if __name__=='__main__':unittest.main()

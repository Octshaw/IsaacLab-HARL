"""N14 CPU contracts: authored Cube fallback and explicit original-task mapping."""
import copy,itertools,json,math
from pathlib import Path
import sys,unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'scripts/environments'))
from _cr12_gui_preparation import cpu_context
cpu_context()
import _cr12_carrier_box_refinement as fine
from _cr12_asset_math import rpy_matrix

def fixture():
    carrier=np.eye(4);shape=np.eye(4);shape[:3,3]=[.5,-.5,2.]
    paths=dict(shape='/World/RCarrier/Collision',carrier='/World/RCarrier')
    raw=dict(instance_paths=paths,physics_scenes=['/World/physicsScene'],objects={paths['carrier']:dict(pose_w=carrier.tolist()),
        paths['shape']:dict(type='Cube',pose_w=shape.tolist(),attributes={'size':.02,'physics:collisionEnabled':True,'physxCollision:contactOffset':.002,'physxCollision:restOffset':0.})})
    raw['carrier_box_refinement']=fine.snapshot(raw)
    body=np.eye(4);body[:3,:3]=rpy_matrix([0,0,math.pi/4]);body[2,3]=2.
    item=dict(path='/World/R/link_2/collisions/link_2_collision/mesh',body='link_2',local_bbox_min=[-1.,-.05,-.05],local_bbox_max=[1.,.05,.05])
    return raw,item,body,carrier

class CarrierAndReselectionTests(unittest.TestCase):
    def test_oriented_enclosure_separates_original_aabb_false_positive(self):
        raw,item,body,carrier=fixture()
        corners=np.array(list(itertools.product(*zip(item['local_bbox_min'],item['local_bbox_max']))))@body[:3,:3].T+body[:3,3]
        shape=np.array(raw['objects'][raw['instance_paths']['shape']]['pose_w'])[:3,3]
        gap=float(max(np.maximum(corners.min(0)-(shape+.01),(shape-.01)-corners.max(0))))
        self.assertLess(gap,.004)
        result=fine.refine(raw,item,body,carrier,dict(geometric_axis_gap_m=gap))
        self.assertTrue(result['separated']);self.assertGreater(result['obb']['gap_m'],.6)
        self.assertEqual(result['original']['geometric_axis_gap_m'],gap)
        restored=json.loads(json.dumps(raw));self.assertEqual(fine.snapshot(restored),raw['carrier_box_refinement'])

    def test_current_overlap_and_changed_record_cannot_inherit_pass(self):
        raw,item,body,carrier=fixture();moved=carrier.copy();moved[:2,3]=[-.5,.5]
        self.assertFalse(fine.refine(raw,item,body,moved,{})['separated'])
        changed=copy.deepcopy(raw);changed['carrier_box_refinement']['size_m']=.001
        self.assertFalse(fine.refine(changed,item,body,carrier,{})['separated'])
        del changed['carrier_box_refinement']
        self.assertFalse(fine.refine(changed,item,body,carrier,{})['separated'])

    def test_explicit_revision_keeps_old_tasks_goals_and_profile_scope(self):
        from _cr12_layout_b_scenario import load_scenario,FIRST_REQUEST_PATH,RESELECTED_PATH
        from _cr12_shared_task_scenario import scenario_from_identity
        from _cr12_demo_spec import current_contract,contract_from_frozen
        from _cr12_authored_collision_refinement import configuration,LAYOUT_B_IDS
        from _cr12_multi_robot_scene import geometry_contract
        old,new=load_scenario(FIRST_REQUEST_PATH),load_scenario(RESELECTED_PATH)
        self.assertEqual(new._goals,old._goals);self.assertEqual(new._initial,old._initial)
        self.assertEqual(new._document['tasks'],old._document['tasks']);self.assertEqual(new._document['pair_evidence'],old._document['pair_evidence'])
        self.assertEqual(new._document['probe_requests'],[[0,0],[1,29],[2,2]])
        self.assertFalse(new.legal_pair(1,1));self.assertTrue(old.legal_pair(1,1));self.assertTrue(new.legal_pair(1,29))
        self.assertEqual(len(new._goals),50);self.assertEqual(scenario_from_identity(new.identity()).identity(),new.identity())
        selection='layout-b-m3n50-reselected-first-requests';contract=current_contract(selection)
        self.assertEqual(contract_from_frozen(dict(observation_selection=selection,profile=contract.profile_manifest())).contract_sha256(),contract.contract_sha256())
        self.assertNotIn('carrier_geometry_mode',configuration(old.profile,old.scenario_id))
        self.assertEqual(configuration(new.profile,new.scenario_id)['carrier_geometry_mode'],fine.MODE)
        self.assertIn(new.scenario_id,LAYOUT_B_IDS)
        self.assertEqual(geometry_contract(scenario=new)['collision_refinement'],configuration(new.profile,new.scenario_id))
        from _cr12_integrated_demo_supervision import required_cpu_inputs
        from _cr12_failure_closeout_contract import CONTRACT,FIXED_WAIT_POLICY
        from _cr12_gui_observation import manifest
        registered=required_cpu_inputs(dict(observation_selection=selection,candidate=new.profile,closeout_contract=CONTRACT,wait_policy=FIXED_WAIT_POLICY,gui_observation=manifest(new.profile)))
        self.assertIn('scripts/environments/_cr12_carrier_box_refinement.py',registered)
        self.assertIn('source/isaaclab_tasks/test/test_cr12_layout_b_reselection.py',registered)

if __name__=='__main__':unittest.main()

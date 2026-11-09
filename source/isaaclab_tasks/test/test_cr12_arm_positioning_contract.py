"""Short SYNTHETIC phase contracts; never native source certification."""
import copy
import importlib.abc
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
class Barrier(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'omni','carb','pxr','torch','isaacsim','isaaclab','warp','cupy','cuda','usdrt'}:
            raise ImportError('CPU_ONLY '+fullname)
sys.meta_path.insert(0,Barrier())
import numpy as np
import _cr12_pose_control as pc
import _cr12_arm_positioning_contract as c
import _cr12_acceleration_diagnostic_contract as a
import _cr12_mounted_transfer_scene as scene
import _cr12_task_station_planar_contract as planar

def sample(completed,pose):
    return dict(clock=[completed,completed*a.H],source='independent_native_getters',
        identity={'fixture':'SYNTHETIC_ONLY'},root_pose=pose.copy(),root_link_velocity_w=np.zeros(6),
        body_poses={'agv':pose.copy()},body_link_velocity_w=np.zeros((7,6)),
        carrier=dict(identity={'fixture':'SYNTHETIC_CARRIER'},pose=pose.copy(),link_velocity_w=np.zeros(6)))

def fixture(row=1024,b=2):
    origin=planar.mobile.se2_pose(0.,0.,.053,0.)
    target=np.asarray([.3,0,.053,0,0,np.sin(np.pi/24),np.cos(np.pi/24)],np.float32)
    pose=planar._xyzw(target)
    baseline=sample(b,origin);previous=sample(b+row-1,pose);current=sample(b+row,pose)
    stop=sample(b+903,pose);plan={'M0':np.eye(4),'targets_xyzw':np.array([target])}
    scope=dict(policy_version=a.VERSION,profile=c.ARM_PROFILE,attempt_id='SYNTHETIC',row=row,
        phase='ARM_POSITIONING',baseline_clock=baseline['clock'],
        expected_articulation_identity=current['identity'],expected_carrier_identity=current['carrier']['identity'],
        admission_ref={'event':'task_station_planar_admission','journal_sequence':1},
        raw_refs={k:dict(event='mounted_native_sample',journal_sequence=v) for k,v in [('previous',2),('current',3)]})
    return baseline,previous,current,plan,stop,scope

class ActiveContractTests(unittest.TestCase):
    def test_production_prediction_with_source_mesh_bounds_and_real_contact_guard(self):
        from _cr12_transport_envelope import load_cr12_geometry
        from _cr12_mobile_base import DEFAULT_URDF
        from test_cr12_arm_positioning_adapter import adapter_fixture
        from _cr12_mounted_numpy_adapter import MountedAdapterError
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
        geometry=load_cr12_geometry()
        colliders=[dict(body=p.body,path='/SYNTHETIC/'+str(i)+'/'+p.name,
            local_bbox_min=list(p.lower),local_bbox_max=list(p.upper))
            for i,p in enumerate(geometry.collision_parts)]
        base=planar.mobile.se2_pose(.3,0.,.053,np.pi/12)
        poses=model.forward(np.zeros(6),base)
        current=dict(root_pose=base.copy(),body_poses=poses,q=np.zeros(6),dq=np.zeros(6),carrier={'pose':base.copy()})
        context=dict(model=model,geometry={'colliders':colliders},info={'colliders':colliders},envelope_geometry=geometry)
        before=copy.deepcopy(current)
        checked=scene.validate_positioning_prediction(context,current,np.full(6,1e-5),profile=c.ARM_PROFILE)
        self.assertEqual(checked['status'],'PASS',checked)
        self.assertEqual([r['label'] for r in checked['samples']],['midpoint','endpoint'])
        self.assertFalse(checked['contact_proven'])
        self.assertEqual(checked['physics_operations'],0)
        np.testing.assert_array_equal(current['q'],before['q'])
        for change in ('ground','nonadjacent_overlap','carrier_overlap'):
            with self.subTest(synthetic_pose_change=change):
                invalid=copy.deepcopy(current)
                if change=='ground':invalid['body_poses']['link_6'][2,3]=-1.
                elif change=='nonadjacent_overlap':invalid['body_poses']['link_6']=invalid['body_poses']['link_1'].copy()
                else:
                    invalid['body_poses']['link_6'][:3,3]=(base@np.r_[scene.SHAPE_CENTER,1.])[:3]
                self.assertEqual(scene.validate_current_geometry(context,invalid,
                    execution_phase='ARM_POSITIONING',profile=c.ARM_PROFILE)['status'],'NOT_ESTABLISHED')
        fixture=adapter_fixture()[0];fixture.adapter.read_contacts()
        fixture=adapter_fixture()[0];fixture.contact_views[0].forces[0,0,0]=.11
        with self.assertRaises(MountedAdapterError):fixture.adapter.read_contacts()

    def evaluate(self,data):
        baseline,previous,current,plan,stop,scope=data
        return c.active_response_metrics(baseline,previous,current,row=scope['row'],plan=plan,
            stop_baseline=stop,acceleration_scope=scope)
    def test_first_and_last_active_scope_and_old_default(self):
        for row in (1024,1983):
            with self.subTest(row=row):
                data=fixture(row);self.assertTrue(self.evaluate(data)['passed'])
                result=a.evaluate_acceleration(data[1],data[2],policy=a.RECORD_MODEL_BUDGET_EVENT,scope=data[-1])
                acc=a.AccelerationAccumulator('SYNTHETIC',profile=c.ARM_PROFILE);acc.observe(result)
                self.assertEqual(result['phase'],'ARM_POSITIONING')
                with self.assertRaises(ValueError):a.phase_for_row(row)
        for row in (1984,0,True):
            with self.subTest(invalid=row),self.assertRaises(ValueError):a.phase_for_row(row,c.ARM_PROFILE)
        with self.assertRaises(ValueError):a.phase_for_row(1024,'unknown')
    def test_acceleration_only_diagnostic_source_identity_still_rejects(self):
        data=fixture();data[2]['root_link_velocity_w'][0]=.0009
        checked=self.evaluate(data)
        self.assertTrue(checked['passed'])
        self.assertEqual(checked['pair']['acceleration']['events'][0]['event'],'MODEL_BUDGET_EXCEEDED')
        data[2]['identity']={'changed':True}
        with self.assertRaises(ValueError):self.evaluate(data)
    def test_active_drift_is_diagnostic_without_resetting_reference(self):
        data=fixture()
        for row in data[1:3]:
            for matrix in (row['root_pose'],row['body_poses']['agv'],row['carrier']['pose']):matrix[0,3]+=.00006
        result=self.evaluate(data)
        self.assertTrue(result['passed'])
        self.assertTrue(result['active_diagnostics']['agv_no_submission_drift_m']['exceeded'])
        self.assertEqual(result['active_diagnostics']['agv_no_submission_drift_m']['disposition'],'ACTIVE_DIAGNOSTIC')
        self.assertEqual(data[4]['root_pose'][0,3],np.float32(.3))
    def test_station_and_mount_failure_not_swallowed(self):
        for part in ('station','mount'):
            data=fixture()
            for row in data[1:3]:
                matrices=[row['carrier']['pose']] if part=='mount' else [row['root_pose'],row['body_poses']['agv'],row['carrier']['pose']]
                for matrix in matrices:matrix[0,3]+=.0006
            with self.subTest(part=part):self.assertFalse(self.evaluate(data)['passed'])
    def test_active_receipt_records_actual_phase_generation_and_required_checks(self):
        data=fixture();sample_=data[2]
        receipt=dict(clock=sample_['clock'],identity=sample_['identity'],phase='OUTSIDE_STEP',pending=0,
            owner_token=sample_['clock'][0],profile=c.ARM_PROFILE,execution_phase='ARM_POSITIONING',
            checks=sorted(c.ACTIVE_SOURCE_CHECKS),controller_generation=1,last_committed_command_id=1,
            acceleration=dict(profile=c.ARM_PROFILE,policy_version=a.VERSION,policy=a.RECORD_MODEL_BUDGET_EVENT,
                interval_ref=dict(event='task_station_planar_acceleration_interval',journal_sequence=5,
                    clock=sample_['clock'],row=1024)))
        self.assertTrue(c.active_source_receipt_metrics(sample_,receipt)['passed'])
        for key,value in [('controller_generation',0),('last_committed_command_id',2),('profile','old'),('pending',1),('clock',[999,0])]:
            bad=copy.deepcopy(receipt);bad[key]=value
            with self.subTest(key=key):self.assertFalse(c.active_source_receipt_metrics(sample_,bad)['passed'])
        for name in ('contacts','geometry_collision','native_targets_committed'):
            bad=copy.deepcopy(receipt);bad['checks'].remove(name)
            with self.subTest(missing=name):self.assertFalse(c.active_source_receipt_metrics(sample_,bad)['passed'])
        bad=copy.deepcopy(receipt);bad['checks'].append('controller_unchanged')
        self.assertFalse(c.active_source_receipt_metrics(sample_,bad)['passed'])
    def test_geometry_only_containment_disposition_changes(self):
        poses={name:np.eye(4) for name in pc.BODY_NAMES}
        native=dict(body_poses=poses,root_pose=np.eye(4),q=np.zeros(6),dq=np.zeros(6),carrier={'pose':np.eye(4)})
        class Geometry:
            parts=[]
            def metadata(self):return {'fixture':'SYNTHETIC'}
        context=dict(geometry={},info={'colliders':[]},envelope_geometry=Geometry())
        with patch.object(scene,'check_native_geometry',return_value={'status':'PASS','problems':[]}), \
                patch('_cr12_runtime_support._check_geometry',return_value=.2), \
                patch('_cr12_transport_envelope.check_part_bounds',return_value={'contained':False,'minimum_margin':-.01}):
            self.assertEqual(scene.validate_current_geometry(context,native)['status'],'NOT_ESTABLISHED')
            result=scene.validate_current_geometry(context,native,execution_phase='ARM_POSITIONING',profile=c.ARM_PROFILE)
            self.assertEqual(result['status'],'PASS');self.assertFalse(result['evidence']['original_envelope']['contained'])
            self.assertEqual(scene.validate_current_geometry(context,native,execution_phase='ARM_POSITIONING',profile='wrong')['status'],'NOT_ESTABLISHED')
            with patch('_cr12_runtime_support._check_geometry',side_effect=ValueError('SYNTHETIC collision failure')):
                self.assertEqual(scene.validate_current_geometry(context,native,execution_phase='ARM_POSITIONING',profile=c.ARM_PROFILE)['status'],'NOT_ESTABLISHED')

if __name__=='__main__':unittest.main()

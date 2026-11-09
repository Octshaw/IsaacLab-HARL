"""Actual core USD composition; native-pose port negatives are explicit CPU fixtures."""
import copy
import json
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import numpy as np
import _cr12_mounted_transfer_scene as scene
import _cr12_mounted_transfer_contract as contract


class MountedTransferSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pxr import Gf,Sdf,Usd,UsdGeom,UsdPhysics
        cls.Gf,cls.Sdf,cls.Usd,cls.UsdGeom,cls.UsdPhysics=Gf,Sdf,Usd,UsdGeom,UsdPhysics

    def stage(self):
        stage=self.Usd.Stage.CreateInMemory();context=scene.author_mounted_scene(stage)
        return stage,context

    def reject(self,stage,context):
        raw=scene.geometry_snapshot(stage,context['info'])
        self.assertEqual(scene.validate_mounted_geometry(raw)['status'],'NOT_ESTABLISHED')

    def test_actual_reference_topology_parameters_drive_frames_and_gap(self):
        stage,context=self.stage();raw=context['geometry'];proof=context['geometry_admission']
        self.assertEqual(proof['status'],'PASS');self.assertEqual(len(raw['rigid_bodies']),8)
        self.assertEqual(len(raw['joints']),7);self.assertEqual(len(raw['collision_paths']),12)
        self.assertEqual(len(raw['colliders']),10);self.assertEqual(raw['articulation_roots'],['/World/CR12/agv'])
        self.assertFalse(raw['old_world_joint_active']);self.assertFalse(raw['filtered_pairs'])
        self.assertEqual(raw['original_body_contract_sha256'],raw['expected_body_contract_sha256'])
        self.assertEqual(stage.GetRootLayer().customLayerData,{})
        self.assertEqual(context['carrier_path'],contract.BODY_PATH)
        self.assertEqual(context['ground_path'],'/World/Ground/CollisionPlane')
        expected=context['model'].forward(np.zeros(6),np.asarray(raw['objects'][context['info']['body_paths']['agv']]['pose_w']))
        for name,path in context['info']['body_paths'].items():
            with self.subTest(body=name):
                actual=context['info']['bodies'][name];wanted=context['expected']['bodies'][name]
                self.assertAlmostEqual(actual['mass'],wanted['mass'],places=5)
                np.testing.assert_allclose(actual['com'],wanted['com'],rtol=0,atol=1e-5)
                np.testing.assert_allclose(actual['inertia3x3'],wanted['inertia3x3'],rtol=1e-4,atol=1e-6)
                np.testing.assert_allclose(raw['objects'][path]['pose_w'],expected[name],rtol=0,atol=1e-6)
        for i,name in enumerate(scene.am.JOINT_NAMES):
            with self.subTest(joint=name):
                attrs=raw['objects'][context['info']['joint_paths'][name]]['attributes']
                pd=context['selected_pd']
                self.assertAlmostEqual(attrs['drive:angular:physics:stiffness'],pd['stiffness'][i]*np.pi/180,places=4)
                self.assertAlmostEqual(attrs['drive:angular:physics:damping'],pd['damping'][i]*np.pi/180,places=5)
                self.assertEqual(attrs['drive:angular:physics:maxForce'],pd['effort_limits'][i])
                self.assertAlmostEqual(attrs['physxJoint:maxJointVelocity'],pd['velocity_limit']*180/np.pi,places=5)
        self.assertGreater(proof['geometry_proof']['minimum_envelope_margin_m'],.119)
        self.assertGreater(min(row['clearance_after_contact_offsets_m'] for row in proof['geometry_proof']['pairs']),.3)
        self.assertGreater(proof['geometry_proof']['ground_clearance_m'],2.)
        self.assertEqual(set(context['frames']),{'elevate','base_link','tool','scanner'})
        self.assertIs(context['geometry_admission']['native_initialization_required'],True)
        type(self).actual_context=context;type(self).actual_raw=raw

    def test_actual_configuration_projection_is_canonical_exact(self):
        stage,context=self.stage()
        settings={'/physics/suppressReadback':False,'/physics/updateToUsd':True,'/physics/updateVelocitiesToUsd':False,
            '/physics/cudaDevice':0,'/renderer/activeGpu':0,'/app/vulkan':False}
        physx=SimpleNamespace(get_overwrite_gpu_setting=lambda:-1)
        extensions=SimpleNamespace(is_extension_enabled=lambda name:name=='omni.physx.tensors')
        observed=scene.configuration_snapshot(stage,settings,physx,extensions,contract.scene_contract(),context=context)
        self.assertEqual(observed['admission_problems'],[])
        self.assertEqual(json.dumps(observed['observed'],sort_keys=True),json.dumps(contract.scene_contract(),sort_keys=True))
        with self.assertRaises(ValueError):scene.configuration_snapshot(stage,settings,physx,extensions,contract.scene_contract())
        type(self).actual_configuration=observed

    def test_actual_old_defaults_assets_and_second_author_preserved(self):
        before=scene._sha(scene.ASSET);stage,context=self.stage()
        with self.assertRaises(ValueError):scene.author_mounted_scene(stage)
        # The unchanged old profile still rejects a shaped carrier.
        with self.assertRaises(scene.pc.PoseCheckError):scene.old.validate_carrier_composition(stage,context['info'])
        self.assertEqual(scene._sha(scene.ASSET),before)

    def test_actual_topology_mount_and_original_physics_mutations_rejected(self):
        changes=('wrong_mount','agv_mass','joint_drive','body_kinematic','extra_body','extra_collider','extra_root','filter')
        for change in changes:
            with self.subTest(change=change):
                stage,context=self.stage();info=context['info']
                with self.Usd.EditContext(stage,self.Sdf.Layer.Find(info['carrier_author_layer'])):
                    if change=='wrong_mount':self.UsdPhysics.FixedJoint.Get(stage,scene.MOUNT).GetBody1Rel().SetTargets([info['body_paths']['link_1']])
                    elif change=='agv_mass':self.UsdPhysics.MassAPI(stage.GetPrimAtPath(info['body_paths']['agv'])).GetMassAttr().Set(1.)
                    elif change=='joint_drive':self.UsdPhysics.DriveAPI(stage.GetPrimAtPath(info['joint_paths']['joint_1']),'angular').GetStiffnessAttr().Set(1.)
                    elif change=='body_kinematic':self.UsdPhysics.RigidBodyAPI(stage.GetPrimAtPath(info['body_paths']['link_1'])).GetKinematicEnabledAttr().Set(True)
                    elif change=='extra_body':self.UsdPhysics.RigidBodyAPI.Apply(self.UsdGeom.Xform.Define(stage,'/World/Extra').GetPrim())
                    elif change=='extra_collider':self.UsdPhysics.CollisionAPI.Apply(self.UsdGeom.Cube.Define(stage,scene.CARRIER+'/Other').GetPrim())
                    elif change=='extra_root':self.UsdPhysics.ArticulationRootAPI.Apply(stage.GetPrimAtPath(scene.CARRIER))
                    else:self.UsdPhysics.FilteredPairsAPI.Apply(stage.GetPrimAtPath(scene.CARRIER)).GetFilteredPairsRel().SetTargets([info['body_paths']['link_2']])
                self.reject(stage,context)

    def test_actual_shape_offset_mass_and_ground_mutations_rejected(self):
        for change in ('shape_size','shape_position','shape_mass','shape_nan','shape_scale',
                       'ground_axis','ground_offset','ground_disabled','carrier_mass','carrier_mass_api'):
            with self.subTest(change=change):
                stage,context=self.stage();shape=stage.GetPrimAtPath(scene.SHAPE)
                if change=='shape_size':shape.GetAttribute('size').Set(.04)
                elif change=='shape_position':shape.GetAttribute('xformOp:translate').Set(self.Gf.Vec3d(0))
                elif change=='shape_mass':self.UsdPhysics.MassAPI.Apply(shape).CreateMassAttr().Set(1.)
                elif change=='shape_nan':shape.GetAttribute('physxCollision:contactOffset').Set(float('nan'))
                elif change=='shape_scale':self.UsdGeom.Xformable(shape).AddScaleOp().Set(self.Gf.Vec3f(.5))
                elif change=='ground_axis':stage.GetPrimAtPath(scene.GROUND).GetAttribute('axis').Set('X')
                elif change=='ground_offset':stage.GetPrimAtPath(scene.GROUND).GetAttribute('physxCollision:restOffset').Set(.1)
                elif change=='ground_disabled':self.UsdPhysics.CollisionAPI(stage.GetPrimAtPath(scene.GROUND)).GetCollisionEnabledAttr().Set(False)
                else:
                    with self.Usd.EditContext(stage,self.Sdf.Layer.Find(context['info']['carrier_author_layer'])):
                        if change=='carrier_mass_api':stage.GetPrimAtPath(scene.CARRIER).RemoveAPI(self.UsdPhysics.MassAPI)
                        else:self.UsdPhysics.MassAPI(stage.GetPrimAtPath(scene.CARRIER)).GetMassAttr().Set(2.)
                self.reject(stage,context)

    def test_current_pose_recheck_rejects_overlap_ground_outside_missing_nonfinite(self):
        _,context=self.stage();raw=context['geometry']
        poses={name:np.asarray(raw['objects'][path]['pose_w']) for name,path in raw['body_paths'].items()}
        carrier=np.asarray(raw['objects'][scene.CARRIER]['pose_w'])
        self.assertEqual(scene.check_native_geometry(raw,poses,carrier)['status'],'PASS')
        for change in ('overlap','ground','outside','missing','nan'):
            with self.subTest(change=change):
                supplied=copy.deepcopy(poses);cp=carrier.copy()
                if change=='overlap':supplied['link_2'][:3,3]=[-.35,.15,2.]
                elif change=='ground':cp[2,3]=-2.
                elif change=='outside':cp[0,3]=1.
                elif change=='missing':del supplied['link_6']
                else:supplied['link_1'][0,0]=float('nan')
                if change in ('missing','nan'):
                    with self.assertRaises(ValueError):scene.check_native_geometry(raw,supplied,cp)
                else:self.assertEqual(scene.check_native_geometry(raw,supplied,cp)['status'],'NOT_ESTABLISHED')

    def test_current_sample_hook_retains_original_collision_and_envelope_guards(self):
        _,context=self.stage();raw=context['geometry']
        poses={name:np.asarray(raw['objects'][path]['pose_w']) for name,path in raw['body_paths'].items()}
        sample=dict(root_pose=poses['agv'].copy(),body_poses=poses,q=np.zeros(6),dq=np.zeros(6),
            carrier={'pose':np.asarray(raw['objects'][scene.CARRIER]['pose_w'])})
        observed=scene.validate_current_geometry(context,sample)
        self.assertEqual(observed['status'],'PASS',observed)
        self.assertEqual(observed['evidence']['original_collision']['status'],'PASS')
        self.assertTrue(observed['evidence']['original_envelope']['contained'])
        for change in ('self_collision','outside_envelope','nonfinite_q','root_mismatch','missing_carrier'):
            with self.subTest(change=change):
                actual=copy.deepcopy(sample)
                if change=='self_collision':actual['body_poses']['link_6']=actual['body_poses']['link_1'].copy()
                elif change=='outside_envelope':actual['body_poses']['link_6'][0,3]+=1.
                elif change=='nonfinite_q':actual['q'][0]=float('nan')
                elif change=='root_mismatch':actual['root_pose'][0,3]+=.01
                else:del actual['carrier']
                self.assertEqual(scene.validate_current_geometry(context,actual)['status'],'NOT_ESTABLISHED')

    def test_sealed_actual_sample_uses_agv_body_frame_without_requalifying_initial_speed(self):
        from _cr12_transport_envelope import check_envelope
        path=ROOT/'logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_02/probe_trace.jsonl'
        rows=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
        sample=next(row['sample'] for row in rows if row['event']=='mounted_native_sample')
        original=next(row['evidence'] for row in rows if row['event']=='mounted_geometry')
        _,context=self.stage()
        result=scene.validate_current_geometry(context,sample)
        envelope=result['evidence']['original_envelope']
        with self.subTest(case='historical_failure_preserved'):
            self.assertEqual(original['status'],'NOT_ESTABLISHED')
            self.assertEqual(original['evidence']['original_envelope']['violations'][0]['remaining_margin_m'],
                -9.313225746154785e-10)
        with self.subTest(case='independent_getter_discrepancy_uses_existing_guard'):
            self.assertEqual(result['status'],'PASS',result)
            self.assertEqual(envelope['frame_source'],'native_sample.body_poses.agv')
            self.assertAlmostEqual(envelope['root_agv_position_error_m'],9.331397911231848e-10,places=20)
            self.assertEqual(envelope['root_agv_rotation_error_rad'],0.)
            self.assertEqual(envelope['minimum_fixed_margin_m'],0.)
            self.assertEqual(envelope['violations'],[])
        with self.subTest(case='old_q_path_unchanged'):
            old=check_envelope(sample['q'],geometry=context['envelope_geometry'],
                root_pose_wxyz=np.concatenate(scene.pc.pose_to_wxyz(np.asarray(sample['root_pose']))).tolist())
            self.assertTrue(old['contained'])
        with self.subTest(case='independent_initial_speed_still_not_admitted'):
            twist=np.asarray(sample['root_link_velocity_w'])
            self.assertGreater(np.linalg.norm(twist[:3]),contract.INITIAL_ROOT_LINEAR_SPEED_MPS)
            self.assertGreater(np.linalg.norm(twist[3:]),contract.INITIAL_ROOT_ANGULAR_SPEED_RPS)

    def test_body_frame_fix_retains_root_guard_moving_geometry_and_exact_tolerance(self):
        from _cr12_transport_envelope import check_part_bounds
        from _cr12_transport_envelope_contract import candidate_manifest
        _,context=self.stage();raw=context['geometry']
        poses={name:np.asarray(raw['objects'][path]['pose_w']) for name,path in raw['body_paths'].items()}
        base=dict(root_pose=poses['agv'].copy(),body_poses=poses,q=np.zeros(6),dq=np.zeros(6),
            carrier={'pose':np.asarray(raw['objects'][scene.CARRIER]['pose_w'])})
        threshold=scene.old.THRESHOLDS['root_body_position_m']
        for factor,expected in ((.99,'PASS'),(1.01,'NOT_ESTABLISHED')):
            with self.subTest(root_guard_factor=factor):
                sample=copy.deepcopy(base);sample['root_pose'][0,3]+=threshold*factor
                result=scene.validate_current_geometry(context,sample)
                self.assertEqual(result['status'],expected,result)
        with self.subTest(case='actual_moving_link_not_replaced_by_fk'):
            sample=copy.deepcopy(base);sample['body_poses']['link_6'][2,3]+=.2
            result=scene.validate_current_geometry(context,sample)
            self.assertEqual(result['status'],'NOT_ESTABLISHED')
            self.assertIn('original_envelope_not_contained',result['problems'])
            self.assertTrue(any(v['part']=='scanner' for v in result['evidence']['original_envelope']['violations']))
        manifest=candidate_manifest();self.assertEqual(manifest['numerical_tolerance_m'],1e-10)
        for factor,contained in ((.9,True),(1.1,False)):
            with self.subTest(numerical_tolerance_factor=factor):
                row=dict(part='agv',body='agv',fixed=True,lower=list(manifest['bounds_B_m']['lower']),
                    upper=list(manifest['bounds_B_m']['upper']))
                row['lower'][0]-=factor*manifest['numerical_tolerance_m']
                self.assertEqual(check_part_bounds([row])['contained'],contained)

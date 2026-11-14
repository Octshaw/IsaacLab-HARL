"""Accepted mount/scene/stop wiring, CPU and fake graphics ports only."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from dataclasses import replace
import _cr12_camera_mount as mount
import _cr12_central_camera_check as check
import _cr12_pose_control as pc
from _cr12_demo_spec import selected_contract
from _cr12_transport_envelope import DEFAULT_URDF


class CentralCameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract=selected_contract(check.SELECTION);cls.scene=cls.contract.load_scenario()
        cls.config=mount.resolve_scenario_mount(DEFAULT_URDF,cls.scene)

    def test_transform_and_historical_default(self):
        old=mount.resolve_virtual_mount(DEFAULT_URDF)
        self.assertEqual(old.record(),mount.resolve_scenario_mount(DEFAULT_URDF).record())
        integrated=mount.resolve_scenario_mount(DEFAULT_URDF,selected_contract('integrated-demo').load_scenario())
        self.assertEqual(old.record(),replace(integrated,optics_representation=mount.LEGACY_OPTICS).record())
        self.assertEqual(integrated.optics_representation,mount.RTX_OPTICS)
        np.testing.assert_array_equal(self.config.t_sc,check.T_SC)
        np.testing.assert_allclose(self.config.t_ec,pc.scanner_from_ee(np.eye(4))@check.T_SC,atol=1e-15)
        usd=mount.usd_camera_transform(self.config.t_ec)
        np.testing.assert_allclose(usd[:3,:3]@mount.WORLD_TO_USD_AXES.T,self.config.t_ec[:3,:3],atol=1e-15)
        self.assertEqual(self.config.near_m,old.near_m)
        self.assertEqual(self.config.record()['expected_intrinsics_px'],old.record()['expected_intrinsics_px'])

    def test_scene_is_fixed_motion_unchanged_and_recorded_identity_roundtrip(self):
        from _cr12_shared_task_scenario import scenario_from_identity
        original=selected_contract('integrated-demo').load_scenario()
        old=json.loads(original.raw);new=json.loads(self.scene.raw)
        for key in ('robots','tasks','pairs','feasible_mask','reference','request_limits_each_robot'):
            self.assertEqual(old[key],new[key])
        self.assertEqual(original.execution_contract(),self.scene.execution_contract())
        self.assertEqual(scenario_from_identity(self.scene.identity()).identity(),self.scene.identity())
        self.assertEqual(scenario_from_identity(original.identity()).identity(),original.identity())
        for t in range(4):
            camera=self.scene.world_goal(t)@check.T_SC
            relative=np.linalg.inv(camera)@np.array(new['surfaces'][t]['world_transform'])
            expected=np.eye(4);expected[0,3]=1.2
            np.testing.assert_allclose(relative,expected,atol=1e-14)
            np.testing.assert_allclose(new['surfaces'][t]['front_normal_world'],-camera[:3,0],atol=1e-15)
        self.assertEqual(self.contract.profile_manifest()['scenario'],self.scene.identity())
        self.assertEqual(self.contract.lifecycle_contract()['scenario'],self.scene.identity())

    def test_real_author_for_both_robot_paths_with_fake_usd_ports(self):
        authored=[]
        prim=SimpleNamespace(HasAPI=lambda schema:False)
        class Camera:
            def GetPrim(self):return prim
            def GetHorizontalApertureOffsetAttr(self):return SimpleNamespace(Get=lambda:0.)
            def GetVerticalApertureOffsetAttr(self):return SimpleNamespace(Get=lambda:0.)
            def __getattr__(self,name):return lambda *a:None
        def define(stage,path):authored.append(path);return Camera()
        pxr=SimpleNamespace(Gf=SimpleNamespace(Vec2f=lambda *x:x),
            UsdGeom=SimpleNamespace(GetStageMetersPerUnit=lambda stage:1.,Camera=SimpleNamespace(Define=define)),
            UsdPhysics=SimpleNamespace(MassAPI=1,RigidBodyAPI=2,CollisionAPI=3))
        stage=SimpleNamespace(GetPrimAtPath=lambda path:SimpleNamespace(IsValid=lambda:False))
        matrices=[]
        with patch.dict(sys.modules,pxr=pxr),patch.object(mount,'_author_transform',side_effect=lambda p,m:matrices.append(m)):
            for r in (0,1):mount.create_camera_only(stage,{'body_paths':{'link_6':f'/World/CR12_{r}/link_6'}},self.config)
        self.assertEqual(authored,[f'/World/CR12_{r}/link_6/SingleViewCamera' for r in (0,1)])
        for matrix in matrices:np.testing.assert_allclose(matrix,mount.usd_camera_transform(self.config.t_ec),atol=0)

    def test_optics_legacy_identity_and_two_explicit_selections(self):
        from _cr12_shared_task_scenario import scenario_from_identity
        baseline=mount.resolve_scenario_mount(DEFAULT_URDF,selected_contract('baseline').load_scenario())
        self.assertEqual(baseline.record(),mount.resolve_virtual_mount(DEFAULT_URDF).record())
        self.assertNotIn('optics_representation',baseline.record())
        for selection in ('integrated-demo','central-camera-check'):
            scene=selected_contract(selection).load_scenario();current=mount.resolve_scenario_mount(DEFAULT_URDF,scene)
            old_identity=dict(scene.identity());old_identity.pop('camera_optics_representation')
            old_scene=scenario_from_identity(old_identity)
            self.assertEqual(old_scene.identity(),old_identity)
            old=mount.resolve_scenario_mount(DEFAULT_URDF,old_scene)
            self.assertEqual(old.optics_representation,mount.LEGACY_OPTICS)
            self.assertEqual(current.optics_representation,mount.RTX_OPTICS)
            self.assertEqual(current.record()['nominal_optics']['fx_fy_px'],[old.record()['expected_intrinsics_px'][0][0]]*2)
            np.testing.assert_array_equal(current.t_ec,old.t_ec)
            self.assertEqual(scene.raw,old_scene.raw)
            for t in range(4):np.testing.assert_array_equal(scene.world_goal(t),old_scene.world_goal(t))
            self.assertEqual(scene.execution_contract(),old_scene.execution_contract())

    def test_optics_author_readback_and_nonzero_offsets_on_formal_helpers(self):
        # Fake USD only, real production author/read_optics; no App or image claim.
        for representation in (mount.LEGACY_OPTICS,mount.RTX_OPTICS):
            config=replace(self.config,optics_representation=representation)
            for robot in (0,1):
                values={'horizontalApertureOffset':.02,'verticalApertureOffset':-.01};calls=[]
                prim=SimpleNamespace(HasAPI=lambda schema:False,GetAttribute=lambda key:SimpleNamespace(Get=lambda:values[key]))
                class Camera:
                    def GetPrim(self):return prim
                    def __getattr__(self,name):
                        key=name.removeprefix('Create').removeprefix('Get').removesuffix('Attr');key=key[0].lower()+key[1:]
                        if name.startswith('Get'):return lambda:SimpleNamespace(Get=lambda:values[key])
                        def create(value):calls.append(name);values[key]=value
                        return create
                def define(stage,path):calls.append('Define:'+path);return Camera()
                pxr=SimpleNamespace(Gf=SimpleNamespace(Vec2f=lambda *x:x),
                    UsdGeom=SimpleNamespace(GetStageMetersPerUnit=lambda stage:1.,Camera=SimpleNamespace(Define=define)),
                    UsdPhysics=SimpleNamespace(MassAPI=1,RigidBodyAPI=2,CollisionAPI=3))
                stage=SimpleNamespace(GetPrimAtPath=lambda path:SimpleNamespace(IsValid=lambda:False))
                with patch.dict(sys.modules,pxr=pxr),patch.object(mount,'_author_transform'):
                    authored=mount.create_camera_only(stage,{'body_paths':{'link_6':f'/World/CR12_{robot}/link_6'}},config)
                raw=config.usd_optics((.02,-.01))
                for key,value in raw.items():self.assertEqual(values[key],value)
                self.assertEqual(values['clippingRange'],(.01,10.));self.assertEqual(values['fStop'],0.)
                self.assertEqual(calls[1:4],['CreateProjectionAttr','CreateHorizontalApertureAttr','CreateVerticalApertureAttr'])
                np.testing.assert_allclose([values['horizontalApertureOffset']/values['horizontalAperture'],
                    values['verticalApertureOffset']/values['verticalAperture']],[.02/.36,-.01/.27],atol=1e-15)
                k=np.array([[640*values['focalLength']/values['horizontalAperture'],0,320.],
                            [0,480*values['focalLength']/values['verticalAperture'],240.],[0,0,1.]])
                camera=SimpleNamespace(prim=prim,get_intrinsics_matrix=lambda:k,get_resolution=lambda:(640,480),
                    get_projection_type=lambda:'pinhole',get_focal_length=lambda:values['focalLength']/10,
                    get_horizontal_aperture=lambda:values['horizontalAperture']/10,
                    get_vertical_aperture=lambda:values['verticalAperture']/10,get_clipping_range=lambda:(.01,10.))
                readback=mount.read_optics(camera,config)
                np.testing.assert_allclose(k,config.record()['expected_intrinsics_px'],atol=1e-12)
                if representation==mount.RTX_OPTICS:
                    self.assertEqual(authored['usd_authored_optics'],raw)
                    self.assertEqual(readback['focal_length_m'],config.focal_length_m)
                    self.assertAlmostEqual(readback['api_stage_length_values']['focal_length_m'],100*config.focal_length_m)
                    self.assertEqual(readback['rendered_projection_status'],'NOT_MEASURED_BY_ATTRIBUTE_GETTERS')
                else:
                    self.assertNotIn('optics_representation',authored)
                    self.assertNotIn('optics_representation',readback)
                    self.assertNotIn('CreateHorizontalApertureOffsetAttr',calls)
        # The existing formal sequence authors BOTH cameras before it creates their products.
        import inspect
        from _cr12_multi_robot_runtime import MultiRobotRuntime
        source=inspect.getsource(MultiRobotRuntime.prepare_camera)
        self.assertLess(source.index('self.camera_installations='),source.index('MultiRobotCameraTeam.prepare('))

    def test_runtime_expected_metadata_and_independent_review_same_selection(self):
        from scipy.spatial.transform import Rotation
        from _cr12_multi_robot_business_review import BusinessCameraSink
        from _cr12_multi_robot_runtime import MultiRobotRuntime,plain
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import RawCaptureCustody
        sink=BusinessCameraSink(scenario=self.scene,require_complete=False)
        for r in (0,1):
            e=np.eye(4);e[0,3]=r*2.;c=e@self.config.t_ec;clock=[3,.025]
            camera=SimpleNamespace(prim_path=f'/World/CR12_{r}/link_6/SingleViewCamera',
                get_world_pose=lambda **kw: (c[:3,3],Rotation.from_matrix(c[:3,:3]).as_quat()[[3,0,1,2]]))
            with patch.object(mount,'_camera_transform_lineage',return_value=[{'source':'USD_LOCAL_PARENT'}]):
                pose=mount.actual_camera_pose(camera,e,self.config,clock=clock,phase='HOLD',
                    publication_mode='engine_published',expected_camera_prim_path=camera.prim_path)
            graphics=dict(source_clock=clock,query={'pose':pose,'local_mount':{'actual_local_usd_matrix':mount.usd_camera_transform(self.config.t_ec).tolist()}})
            sink.sources[r]=dict(link6_world=e,clock=clock)
            sink._selected_camera_graphics(dict(robot_id=r,evidence=graphics))
            sample=dict(clock=clock,identity={},body_poses={'link_6':e},q=np.zeros(6),dq=np.zeros(6))
            slot=SimpleNamespace(sample=sample,source_ref={},graphics=graphics,robot=r,session=None)
            runtime=SimpleNamespace(scenario=self.scene,camera_config=self.config)
            MultiRobotRuntime._cache_camera_context(runtime,slot)
            self.assertEqual(slot.camera_context['camera_installation'],plain(self.config.record()))
            metadata=dict(fresh=True,goal_id='g',capture_id='c',attempt_id='a',
                          rendering_frame=7,source_frame=7,received_context=slot.camera_context)
            custody=RawCaptureCustody(rgba=np.zeros((2,2,4),dtype=np.uint8),metadata=metadata)
            self.assertEqual(custody.metadata['received_context']['camera_installation']['name'],self.config.name)
            bad=copy.deepcopy(graphics);bad['query']['local_mount']['actual_local_usd_matrix']=mount.usd_camera_transform(mount.resolve_virtual_mount(DEFAULT_URDF).t_ec).tolist()
            with self.assertRaises(Exception):sink._selected_camera_graphics(dict(robot_id=r,evidence=bad))

    def test_original_numpy_metadata_rejected_but_existing_plain_preserves_values(self):
        from _cr12_multi_robot_runtime import plain
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import RawCaptureCustody,Cr12ExecutionAdapterError
        metadata=dict(fresh=True,goal_id='g',capture_id='c',attempt_id='a',rendering_frame=7,
                      source_frame=7,received_context={'camera_installation':self.config.record()})
        rgba=np.zeros((2,2,4),dtype=np.uint8)  # Synthetic pixels; verifies only the real custody consumer.
        with self.assertRaisesRegex(Cr12ExecutionAdapterError,'metadata_type'):
            RawCaptureCustody(rgba=rgba,metadata=metadata)
        normalized=plain(metadata);custody=RawCaptureCustody(rgba=rgba,metadata=normalized)
        np.testing.assert_array_equal(custody.metadata['received_context']['camera_installation']['T_EC'],self.config.t_ec)
        self.assertFalse(custody.rgba.flags.writeable)

    def test_stop_waits_for_saved_delivery_and_both_retirements_not_pixels(self):
        monitor=check.FirstRetiredCapture()
        receipt=dict(robot_id=1,task_id=2,capture_id='c',outcome='completed',acquired=True)
        def event(name):return dict(event=name,clock={'completed_time_s':30.},
            original_event=dict(receipt=receipt,path='black_camera_rgba.png',verified=True))
        for name in ('m2_artifact_saved','m2_receipt','m2_camera_retired'):
            self.assertIsNone(monitor.consume(event(name)))
        trigger=monitor.consume(event('m2_adapter_retired'))
        self.assertEqual(trigger['task_id'],2)
        self.assertIsNone(monitor.consume(event('m2_adapter_retired')))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'events.jsonl';watch=check.FirstRetiredCapture()
            rows=[event(n) for n in ('m2_artifact_saved','m2_receipt','m2_camera_retired','m2_adapter_retired')]
            text=''.join(json.dumps(x)+'\n' for x in rows)
            path.write_text(text[:-1]);self.assertIsNone(watch.poll(path))
            with path.open('a') as f:f.write('\n')
            self.assertIsNotNone(watch.poll(path));self.assertIsNone(watch.poll(path))

    def test_production_cache_custody_and_save_roundtrip_synthetic_pixels(self):
        from PIL import Image
        from _cr12_multi_robot_runtime import MultiRobotRuntime,plain
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import RawCaptureCustody
        slot=SimpleNamespace(sample=dict(clock=[3,.025],identity={},body_poses={'link_6':np.eye(4)},
            q=np.zeros(6),dq=np.zeros(6)),source_ref={},graphics={},robot=1,session=None,phase='TEST_ONLY')
        runtime=SimpleNamespace(scenario=self.scene,camera_config=self.config)
        MultiRobotRuntime._cache_camera_context(runtime,slot)
        pixels=np.arange(24,dtype=np.uint8).reshape(2,3,4)  # CPU synthetic, never native capture evidence.
        custody=RawCaptureCustody(rgba=pixels,metadata=dict(fresh=True,goal_id='synthetic-g',
            capture_id='synthetic-c',attempt_id='synthetic-a',rendering_frame=7,source_frame=7,
            received_context=slot.camera_context))
        summary=dict(robot_id=1,task_id=2,capture_id='synthetic-c',outcome='completed',acquired=True)
        receipt=SimpleNamespace(pending=SimpleNamespace(custody=custody),binding=SimpleNamespace(task_id=2),summary=lambda:summary)
        events=[];saved=[]
        with tempfile.TemporaryDirectory(prefix='cr12_synthetic_save_') as directory:
            runtime.output_dir=Path(directory);runtime.slots={1:slot};runtime.artifacts=[]
            runtime.camera_team=SimpleNamespace(artifact_path=lambda r:'synthetic/camera_rgba.png',
                requests={1:SimpleNamespace(record_artifact=lambda *a,**kw:saved.append((a,kw)))})
            runtime.event=lambda name,**data:events.append((name,data))
            runtime._check_task_wall=lambda s:None  # No clock or business execution in this serialization test.
            runtime._remember_failure=lambda *a,**kw:None
            MultiRobotRuntime._save_delivery(runtime,1,receipt)
            record=json.loads((Path(directory)/'capture/synthetic/metadata.json').read_text())
            with Image.open(record['path']) as image:np.testing.assert_array_equal(np.asarray(image),pixels)
            self.assertEqual(record['metadata']['received_context']['camera_installation'],plain(self.config.record()))
            self.assertEqual(events[0][0],'m2_artifact_saved');self.assertTrue(record['verified'])
            self.assertEqual(len(saved),1);self.assertFalse(custody.rgba.flags.writeable)

if __name__=='__main__':unittest.main()

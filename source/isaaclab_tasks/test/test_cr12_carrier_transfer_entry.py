"""New carrier scene core-USD and entry fake tests; never create an App."""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_carrier_transfer_contract as contract
import _cr12_carrier_transfer_scene as scene


class CarrierTransferSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Only the dedicated core-USD runner installs pxr's isolated search path.
        from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics
        cls.Gf, cls.Sdf, cls.Usd, cls.UsdGeom, cls.UsdPhysics = Gf, Sdf, Usd, UsdGeom, UsdPhysics

    def stage(self):
        stage = self.Usd.Stage.CreateInMemory()
        authored = scene.author_minimal_scene(stage)
        self.assertFalse(authored['robot_assets_loaded'])
        self.assertFalse(authored['softbody_or_attachments_created'])
        return stage

    def snapshot(self, stage):
        value = scene.geometry_snapshot(stage)
        # Persistability is part of the raw-readback port: no opaque USD objects.
        json.dumps(value, allow_nan=False)
        return value

    def require_rejected(self, stage, expected=None):
        value = scene.geometry_snapshot(stage)
        observed = scene.validate_geometry(value)
        self.assertEqual(observed['status'], 'NOT_ESTABLISHED', value)
        if expected is not None:
            self.assertIn(expected, observed['problems'])

    def attr(self, stage, path, name, value):
        stage.GetPrimAtPath(path).GetAttribute(name).Set(value)

    def test_actual_author_exact_shape_mass_owner_and_ground_gap(self):
        stage = self.stage()
        value = self.snapshot(stage)
        self.assertEqual(scene.validate_geometry(value)['status'], 'PASS')
        self.assertEqual(value['rigid_bodies'], [scene.BODY_PATH])
        self.assertEqual(set(value['colliders']), {scene.BODY_PATH, scene.GROUND_PATH})
        self.assertEqual(value['physics_scenes'], [scene.SCENE_PATH])
        for field in ('joints', 'articulation_roots', 'softbody_or_attachments'):
            self.assertEqual(value[field], [])
        self.assertEqual(value['meters_per_unit'], 1.)
        self.assertEqual(value['time_codes_per_second'], 120.)
        carrier = value['objects'][scene.BODY_PATH]
        self.assertEqual(carrier['type'], 'Cube')
        self.assertEqual(carrier['attributes']['size'], .02)
        self.assertEqual(carrier['attributes']['physics:mass'], 1.)
        self.assertEqual(carrier['attributes']['physics:centerOfMass'], [0.,0.,0.])
        self.assertEqual(carrier['relationships']['physics:simulationOwner'], [scene.SCENE_PATH])
        self.assertAlmostEqual(carrier['world_aabb_m'][0][2], .043, places=8)
        self.assertAlmostEqual(value['objects'][scene.GROUND_PATH]['world_aabb_m'][1][2], 0., places=8)
        self.assertGreater(.043, .002+.002)
        self.assertEqual(value['source'], 'composed_USD_before_PLAY_not_native_state')

    def test_author_rejects_an_existing_scene_or_rigid_body(self):
        for kind in ('scene', 'body', 'reauthor'):
            with self.subTest(kind=kind):
                stage = self.Usd.Stage.CreateInMemory()
                if kind == 'scene': self.UsdPhysics.Scene.Define(stage, '/UnexpectedScene')
                elif kind == 'body':
                    body = self.UsdGeom.Cube.Define(stage, '/UnexpectedBody')
                    self.UsdPhysics.RigidBodyAPI.Apply(body.GetPrim())
                else: scene.author_minimal_scene(stage)
                with self.assertRaises(ValueError): scene.author_minimal_scene(stage)

    def test_actual_required_apis_and_collision_shape_cannot_be_removed(self):
        for api in (self.UsdPhysics.RigidBodyAPI, self.UsdPhysics.CollisionAPI, self.UsdPhysics.MassAPI):
            with self.subTest(api=api.__name__):
                stage = self.stage()
                stage.GetPrimAtPath(scene.BODY_PATH).RemoveAPI(api)
                self.require_rejected(stage)
        for kind in ('Sphere', 'Xform'):
            with self.subTest(type=kind):
                stage = self.stage()
                stage.GetPrimAtPath(scene.BODY_PATH).SetTypeName(kind)
                self.require_rejected(stage, 'shape_or_explicit_scene_owner')

    def test_actual_body_mass_inertia_kinematic_and_owner_mutations_rejected(self):
        changes = (
            ('physics:mass', 0., 'carrier_configuration'),
            ('physics:rigidBodyEnabled', False, 'carrier_configuration'),
            ('physics:kinematicEnabled', False, 'carrier_configuration'),
            ('physics:collisionEnabled', False, 'carrier_configuration'),
            ('physics:centerOfMass', self.Gf.Vec3f(.001,0.,0.), 'carrier_configuration'),
            ('physics:diagonalInertia', self.Gf.Vec3f(0.), 'explicit_positive_inertia'),
            ('size', .04, 'carrier_configuration'),
        )
        for name,value,expected in changes:
            with self.subTest(attribute=name):
                stage = self.stage(); self.attr(stage, scene.BODY_PATH, name, value)
                self.require_rejected(stage, expected)
        stage = self.stage()
        stage.GetPrimAtPath(scene.BODY_PATH).GetRelationship('physics:simulationOwner').SetTargets(['/OtherScene'])
        self.require_rejected(stage, 'shape_or_explicit_scene_owner')

    def test_extra_body_scene_joint_articulation_and_deformable_are_rejected(self):
        for kind in ('body', 'scene', 'joint', 'articulation', 'soft'):
            with self.subTest(kind=kind):
                stage = self.stage()
                if kind == 'body':
                    self.UsdPhysics.RigidBodyAPI.Apply(self.UsdGeom.Cube.Define(stage, '/World/Extra').GetPrim())
                elif kind == 'scene': self.UsdPhysics.Scene.Define(stage, '/World/ExtraScene')
                elif kind == 'joint': self.UsdPhysics.FixedJoint.Define(stage, '/World/ExtraJoint')
                elif kind == 'articulation':
                    self.UsdPhysics.ArticulationRootAPI.Apply(stage.GetPrimAtPath(scene.BODY_PATH))
                else: stage.GetPrimAtPath(scene.BODY_PATH).AddAppliedSchema('PhysxDeformableBodyAPI')
                self.require_rejected(stage)

    def test_actual_physics_units_rate_solver_and_pipeline_are_independent(self):
        changes = (('physxScene:enableGPUDynamics', False), ('physxScene:broadphaseType', 'MBP'),
            ('physxScene:solverType', 'PGS'), ('physxScene:timeStepsPerSecond', 60),
            ('physxScene:updateType', 'Synchronous'), ('physxScene:enableExternalForcesEveryIteration', False))
        for key,value in changes:
            with self.subTest(setting=key):
                stage = self.stage(); self.attr(stage, scene.SCENE_PATH, key, value)
                self.require_rejected(stage, 'scene_physics')
        for name,value in (('units', .01), ('axis', 'Y'), ('timecodes', 60.)):
            with self.subTest(stage=name):
                stage = self.stage()
                if name == 'units': self.UsdGeom.SetStageMetersPerUnit(stage,value)
                elif name == 'axis': self.UsdGeom.SetStageUpAxis(stage,value)
                else: stage.SetTimeCodesPerSecond(value)
                self.require_rejected(stage)

    def test_actual_penetration_extent_and_filtering_rejected(self):
        mutations = (
            ('carrier_low', lambda s:self.attr(s,scene.BODY_PATH,'xformOp:translate',self.Gf.Vec3d(0.,0.,.005))),
            ('ground_high', lambda s:self.attr(s,scene.GROUND_PATH,'xformOp:translate',self.Gf.Vec3d(0.,0.,.04))),
            ('ground_narrow', lambda s:self.attr(s,scene.GROUND_PATH,'xformOp:scale',self.Gf.Vec3f(.005,.005,.02))),
            ('oversized', lambda s:self.attr(s,scene.BODY_PATH,'size',.2)),
            ('filtered', lambda s:self.UsdPhysics.FilteredPairsAPI.Apply(s.GetPrimAtPath(scene.BODY_PATH)).GetFilteredPairsRel().SetTargets([scene.GROUND_PATH])),
        )
        for name,mutate in mutations:
            with self.subTest(mutation=name):
                stage=self.stage();mutate(stage);self.require_rejected(stage)

    def test_readback_malformed_and_nonfinite_geometry_rejects(self):
        original=self.snapshot(self.stage())
        for name in ('missing_shape', 'missing_ground_scale', 'nonfinite_contact', 'nonfinite_aabb',
                     'short_aabb', 'short_ground_scale'):
            with self.subTest(mutation=name):
                value=copy.deepcopy(original)
                body=value['objects'][scene.BODY_PATH]
                ground=value['objects'][scene.GROUND_PATH]
                if name=='missing_shape':del body['attributes']['size']
                elif name=='missing_ground_scale':del ground['attributes']['xformOp:scale']
                elif name=='nonfinite_contact':body['attributes']['physxCollision:contactOffset']=float('nan')
                elif name=='nonfinite_aabb':body['world_aabb_m'][0][2]=float('nan')
                elif name=='short_aabb':body['world_aabb_m'][0]=[0.]
                else:ground['attributes']['xformOp:scale']=[2.,2.]
                self.assertEqual(scene.validate_geometry(value)['status'],'NOT_ESTABLISHED')

    def test_configuration_reads_actual_backend_settings_and_compares_contract(self):
        settings={'/physics/suppressReadback':False,'/physics/updateToUsd':True,
            '/physics/updateVelocitiesToUsd':False,'/physics/cudaDevice':0,
            '/renderer/activeGpu':0,'/app/vulkan':False}
        enabled={'omni.physx.fabric':False,'omni.physx.tensors':True}
        extension=SimpleNamespace(is_extension_enabled=lambda key:enabled.get(key,False))
        physx=SimpleNamespace(get_overwrite_gpu_setting=lambda:-1)
        stage=self.stage()
        actual=scene.configuration_snapshot(stage,settings,physx,extension,contract.scene_contract())
        self.assertEqual(actual['admission_problems'],[])
        self.assertEqual(actual['observed'],contract.scene_contract())
        # The independent supervisor compares canonical JSON, where 120 and
        # 120.0 differ even though Python dict equality considers them equal.
        self.assertEqual(json.dumps(actual['observed'],sort_keys=True,allow_nan=False),
                         json.dumps(contract.scene_contract(),sort_keys=True,allow_nan=False))
        self.assertIs(type(actual['observed']['time_codes_per_second']),float)
        self.assertIs(type(contract.scene_contract()['time_codes_per_second']),float)
        type(self).actual_fixture=copy.deepcopy(actual)
        # An unchanged GPU-dynamics USD value never excuses an incompatible channel.
        for key,bad in (('/physics/suppressReadback',True),('/physics/updateToUsd',False),
                        ('/physics/updateVelocitiesToUsd',True)):
            with self.subTest(setting=key):
                altered=dict(settings);altered[key]=bad
                observed=scene.configuration_snapshot(stage,altered,physx,extension,contract.scene_contract())
                self.assertTrue(observed['admission_problems'])
        for key,bad in (('omni.physx.fabric',True),('omni.physx.tensors',False)):
            with self.subTest(extension=key):
                previous=enabled[key];enabled[key]=bad
                try:self.assertTrue(scene.configuration_snapshot(stage,settings,physx,extension,contract.scene_contract())['admission_problems'])
                finally:enabled[key]=previous


class CarrierTransferEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import run_cr12_carrier_transfer
        cls.entry=run_cr12_carrier_transfer

    def recorder(self):
        class Recorder:
            def __init__(self,*args):
                self.result={'native_errors':[], 'failures':[]}
                self.saved=0;self.rows=[];self.lock=threading.RLock()
            def save(self):self.saved+=1
            def emit(self,event,**values):self.rows.append(dict(event=event,**values))
        return Recorder()

    def nested(self,name,**namespace):
        tree=ast.parse(Path(self.entry.__file__).read_text(encoding='utf-8'))
        owner=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_candidate')
        node=next(n for n in owner.body if isinstance(n,ast.FunctionDef) and n.name==name)
        scope=dict(vars(self.entry));scope.update(namespace)
        exec(compile(ast.Module(body=[node],type_ignores=[]),str(self.entry.__file__),'exec'),scope)
        return scope[name]

    def arguments(self,root):
        output=root/'attempt_01';output.mkdir()
        private=output/'private_config/user.config.json';private.parent.mkdir();private.write_text('{}')
        frozen={'case_id':contract.MINIMAL_RIGID}
        from _cr12_policy_startup_recovery import recovery_manifest
        frozen['startup_recovery']=recovery_manifest()
        preflight=output/'preflight.json';preflight.write_text(json.dumps(frozen))
        tokens=[f'--/app/userConfigPath={private.as_posix()}',self.entry.shared.VIEWPORT_DEFER_TOKEN,
                *frozen['startup_recovery']['kit_tokens']]
        args=SimpleNamespace(case_id=contract.MINIMAL_RIGID,run_role=contract.MINIMAL_RIGID,
            device='cpu',headless=False,enable_cameras=True,livestream=-1,xr=False,distributed=False,
            output_dir=output,preflight=preflight,kit_args=' '.join(tokens),mobile_startup_diagnostics=True)
        return args,frozen

    def test_only_a_is_currently_admitted_and_protocol_uses_metre_120hz(self):
        self.assertEqual(contract.ACTIVE_CASES,{contract.MINIMAL_RIGID})
        with self.assertRaises(ValueError):contract.require_case(contract.CONDITIONAL_MOUNTED)
        self.assertEqual(contract.RATE_HZ,120)
        self.assertNotEqual(contract.H,.01666666753590107)
        self.assertEqual(contract.METERS_PER_UNIT,1.)
        self.assertEqual(contract.target_pose(1)[0],contract.TARGET_X[0])
        self.assertNotEqual(contract.target_pose(1)[0],115.02741241455078)
        for bad in (0,4,True,1.0):
            with self.subTest(index=bad),self.assertRaises(ValueError):contract.target_pose(bad)
        self.assertFalse(contract.profile_manifest()['original_r1_qualification'])
        self.assertFalse(contract.profile_manifest()['original_d1_qualification'])

    def test_actual_argument_gate_rejects_backend_roles_and_private_startup_drift(self):
        with tempfile.TemporaryDirectory(prefix='cr12_entry_cpu_') as temp,patch.dict(os.environ,{},clear=True):
            root=Path(temp).resolve();args,frozen=self.arguments(root)
            with patch.object(contract,'OUTPUT',root):
                self.entry.validate_arguments(copy.copy(args),frozen)
                changes={'case_id':contract.CONDITIONAL_MOUNTED,'run_role':'R1','device':'cuda:0',
                    'headless':True,'enable_cameras':False,'livestream':1,'xr':True,
                    'distributed':True,'mobile_startup_diagnostics':False}
                for key,value in changes.items():
                    with self.subTest(field=key):
                        bad=copy.copy(args);setattr(bad,key,value)
                        with self.assertRaises(ValueError):self.entry.validate_arguments(bad,frozen)
                for mode in ('missing_viewport','repeat_viewport','conflict_viewport','repeat_config','conflict_geometry'):
                    with self.subTest(tokens=mode):
                        bad=copy.copy(args)
                        token=self.entry.shared.VIEWPORT_DEFER_TOKEN
                        if mode=='missing_viewport':bad.kit_args=bad.kit_args.replace(token,'')
                        elif mode=='repeat_viewport':bad.kit_args+=' '+token
                        elif mode=='conflict_viewport':bad.kit_args+=' '+token.replace('=true','=false')
                        elif mode=='repeat_config':bad.kit_args+=' '+bad.kit_args.split()[0]
                        else:bad.kit_args+=' --/app/window/x=65'
                        with self.assertRaises(ValueError):self.entry.validate_arguments(bad,frozen)
                for key,value in (('HEADLESS','1'),('LIVESTREAM','1'),('XR','1'),('ENABLE_CAMERAS','0')):
                    with self.subTest(env=key),patch.dict(os.environ,{key:value}):
                        with self.assertRaises(ValueError):self.entry.validate_arguments(copy.copy(args),frozen)

    def test_actual_early_preflight_calls_frozen_validator_and_checks_tool_absence(self):
        calls=[];fake=ModuleType('_cr12_carrier_transfer_supervision')
        fake.validate_frozen=lambda value:calls.append(copy.deepcopy(value))
        with tempfile.TemporaryDirectory(prefix='cr12_entry_cpu_') as temp,patch.dict(os.environ,{},clear=True):
            root=Path(temp).resolve();args,frozen=self.arguments(root)
            frozen.update(profile=contract.profile_manifest(),protocol=contract.protocol_manifest(),
                execution_conditions=contract.execution_conditions(),closeout_policy={'fixture':'no_process_operations'})
            args.preflight.write_text(json.dumps(frozen))
            values=['--case-id',args.case_id,'--run-role',args.run_role,'--preflight',str(args.preflight)]
            with patch.object(contract,'OUTPUT',root),patch.dict(sys.modules,{fake.__name__:fake}):
                recorder=self.recorder();returned=self.entry.early_preflight(values,args.output_dir,recorder,{})
                self.assertEqual(calls,[frozen]);self.assertEqual(returned,frozen)
                for key in ('original_r1_qualification','original_d1_qualification',
                            'historical_initialization_is_current_app','project_native_capture_adapter_loaded',
                            'project_native_capture_resource_present','project_cupti_registration'):
                    self.assertIs(recorder.result[key],False,key)
                self.assertTrue(recorder.result['current_fresh_initialization_required'])
                self.assertEqual(recorder.result['source_case_id'],contract.MINIMAL_RIGID)
                for key in contract.DIAGNOSTIC_ENV_KEYS:
                    with self.subTest(env=key),patch.dict(os.environ,{key:''}):
                        with self.assertRaises(ValueError):self.entry.early_preflight(values,args.output_dir,self.recorder(),{})
                for key in ('capture_plan','native_supplement','diagnostic_environment','r1_reference'):
                    with self.subTest(frozen=key):
                        args.preflight.write_text(json.dumps(dict(frozen,**{key:{}})))
                        with self.assertRaises(ValueError):self.entry.early_preflight(values,args.output_dir,self.recorder(),{})
                args.preflight.write_text(json.dumps(frozen))
                with patch.dict(sys.modules,{'_cr12_cupti_callback_capture':ModuleType('forbidden_capture')}):
                    with self.assertRaises(self.entry.shared.ReferenceConfigurationError):
                        self.entry.early_preflight(values,args.output_dir,self.recorder(),{})
                with self.assertRaises(self.entry.shared.ReferenceConfigurationError):
                    self.entry.early_preflight(values,args.output_dir,self.recorder(),{'native_supplement':object()})

    def test_actual_main_preflight_failure_precedes_app_import_and_still_closes(self):
        events=[];recorder=self.recorder();fake=ModuleType('_cr12_mobile_startup_diagnostics')
        fake.StartupDiagnostics=lambda path:lambda event,*a:events.append(event)
        def reject(*args):events.append('preflight_rejected');raise ValueError('fake frozen rejection')
        with tempfile.TemporaryDirectory(prefix='cr12_entry_cpu_') as temp,patch.dict(sys.modules,{fake.__name__:fake}),\
                patch.object(self.entry.shared,'Recorder',return_value=recorder),\
                patch.object(self.entry,'early_preflight',side_effect=reject),\
                patch.object(self.entry.shared,'close_reference',side_effect=lambda *a:events.append('close')):
            self.assertEqual(self.entry.main(['--output-dir',temp,'--case-id',contract.MINIMAL_RIGID]),1)
        self.assertNotIn('app_launcher_import_before',events)
        self.assertEqual(events[-2:],['close','exit'])
        self.assertEqual(recorder.result['entry_exit_code'],1)
        self.assertEqual(recorder.result['failures'][0]['message'],'fake frozen rejection')
        tree=ast.parse(Path(self.entry.__file__).read_text(encoding='utf-8'))
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        launch=next(n for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='AppLauncher')
        self.assertEqual({k.arg:ast.literal_eval(k.value) for k in launch.keywords},{'fast_shutdown':True})

    def test_actual_source_class_preserves_base_subscription_and_clears_views(self):
        calls=[];fake=ModuleType('_cr12_carrier_transfer_runtime')
        fake.carrier_on_tensor_start=lambda self:calls.append('tensor')
        fake.carrier_on_physics_step=lambda self,dt:calls.append(('step',dt))
        class Base:
            def __init__(self,**kwargs):calls.append(('base_init',kwargs))
            def on_shutdown(self):calls.append(('base_shutdown',self.sim,self._movingRB))
        stage=object()
        with patch.dict(sys.modules,{fake.__name__:fake}),patch.object(scene,'author_minimal_scene',return_value={'actual_fixture':True}) as author:
            cls=self.entry.make_source_class(Base);demo=cls();demo.create(stage)
            author.assert_called_once_with(stage)
            self.assertIs(demo._stage,stage);self.assertEqual(demo._carrier_target_index,0)
            self.assertEqual(calls[0],('base_init',{'enable_tensor_api':True,'enable_fabric':True}))
            self.assertIs(cls.on_tensor_start,fake.carrier_on_tensor_start)
            self.assertIs(cls.on_physics_step,fake.carrier_on_physics_step)
            demo.sim=demo._movingRB=object();demo.on_shutdown()
            self.assertEqual(calls[-1],('base_shutdown',None,None))
            self.assertEqual(cls.kit_settings['/persistent/simulation/minFrameRate'],120)

    def test_actual_native_view_metadata_gate_does_not_read_native_arrays(self):
        recorder=self.recorder();check=self.nested('view_ready',recorder=recorder)
        FrontendNumpy=type('FrontendNumpy',(),{})
        native=SimpleNamespace(count=1,max_shapes=1,prim_paths=[scene.BODY_PATH])
        sim=SimpleNamespace(device_ordinal=-1,_frontend=FrontendNumpy(),is_valid=True)
        facts=check(native,sim);self.assertEqual(facts['backend_ordinal'],-1)
        self.assertEqual(facts['rigid_view_id'],hex(id(native)))
        for owner,key,bad in ((native,'count',2),(native,'max_shapes',0),(native,'prim_paths',['/MovingBoxes']),
                (sim,'device_ordinal',0),(sim,'_frontend',object()),(sim,'is_valid',False)):
            with self.subTest(field=key):
                old=getattr(owner,key);setattr(owner,key,bad)
                try:
                    with self.assertRaises(self.entry.CarrierConfigurationError):check(native,sim)
                    self.assertGreater(recorder.saved,0)
                finally:setattr(owner,key,old)

    def test_actual_stop_first_timestamp_and_native_error_latches(self):
        recorder=self.recorder();stop=threading.Event();resources={}
        request=self.nested('request_stop',recorder=recorder,stop=stop)
        check=self.nested('native_check',recorder=recorder,stop=stop,resources=resources)
        check();request('first');before=copy.deepcopy(recorder.result);request('later')
        self.assertEqual(recorder.result,before)
        self.assertEqual([r['reason'] for r in recorder.rows],['first'])
        self.assertGreater(recorder.rows[0]['monotonic_seconds'],0.)
        with self.assertRaises(self.entry.CarrierConfigurationError):check()
        stop.clear()
        for key in ('physics_relevant','graphics_relevant'):
            with self.subTest(error=key):
                recorder.result['native_errors']=[{key:True,'message':'first error'}]
                with self.assertRaisesRegex(self.entry.CarrierConfigurationError,'first error'):check()
        recorder.result['native_errors']=[]
        with patch.dict(sys.modules,{'_cr12_cupti_callback_capture':ModuleType('forbidden_capture')}):
            with self.assertRaises(self.entry.shared.ReferenceConfigurationError):check()
        with self.assertRaises(self.entry.shared.ReferenceConfigurationError):check()

    def test_actual_endpoint_checks_current_scene_attributes_against_admission(self):
        recorder=self.recorder();phase=[]
        attrs={'physxScene:enableGPUDynamics':True,'physxScene:broadphaseType':'GPU',
            'physxScene:solverType':'TGS','physxScene:timeStepsPerSecond':120,
            'physxScene:updateType':'Asynchronous','physxScene:enableExternalForcesEveryIteration':True}
        recorder.result['carrier_configuration']={'evidence':{'geometry':{'objects':{scene.SCENE_PATH:{'attributes':dict(attrs)}}}}}
        prim=SimpleNamespace(GetAttribute=lambda key:SimpleNamespace(Get=lambda:attrs[key]))
        stage=SimpleNamespace(GetPrimAtPath=lambda path:prim)
        omni=SimpleNamespace(usd=SimpleNamespace(get_context=lambda:SimpleNamespace(get_stage=lambda:stage)))
        evidence={'snapshots':{}};snapshot_rows=[]
        def snapshot(name):
            # Match FabricIntervention: record one detached packet, persist a
            # separate copy, and return another copy to the entry hook.
            phase.append(name);row={'fabric_enabled':False}
            snapshot_rows.append(copy.deepcopy(row))
            evidence['snapshots'][name]=copy.deepcopy(row)
            return copy.deepcopy(row)
        observer=SimpleNamespace(snapshot=snapshot,evidence=evidence)
        recorder.result['fabric_intervention']=observer.evidence
        endpoint=self.nested('endpoint',recorder=recorder,resources={'fabric_observer':observer},omni=omni)
        initial=endpoint();execution=endpoint('execution_endpoint')
        self.assertEqual(initial['current_scene_attributes'],attrs)
        self.assertEqual(execution['fabric_enabled'],False)
        for name,returned in (('initialization_endpoint',initial),('execution_endpoint',execution)):
            self.assertEqual(evidence['snapshots'][name],returned)
            self.assertEqual(recorder.result['fabric_intervention']['snapshots'][name],returned)
            self.assertIsNot(evidence['snapshots'][name],returned)
            self.assertIsNot(evidence['snapshots'][name]['current_scene_attributes'],returned['current_scene_attributes'])
        initial['current_scene_attributes']['physxScene:solverType']='caller mutation'
        self.assertEqual(evidence['snapshots']['initialization_endpoint']['current_scene_attributes'],attrs)
        self.assertTrue(all('current_scene_attributes' not in row for row in snapshot_rows))
        self.assertEqual(phase,['initialization_endpoint','execution_endpoint'])
        for key,bad in (('physxScene:enableGPUDynamics',False),('physxScene:solverType','PGS'),
                        ('physxScene:timeStepsPerSecond',60),('physxScene:enableExternalForcesEveryIteration',False)):
            with self.subTest(attribute=key):
                old=attrs[key];attrs[key]=bad
                try:
                    with self.assertRaises(self.entry.CarrierConfigurationError):endpoint()
                finally:attrs[key]=old

    def test_actual_fabric_observer_new_identity_and_old_default_dispatch(self):
        observer=self.entry.make_fabric_observer(contract.MINIMAL_RIGID,manager=object(),settings={},
            timeline=object(),stage_getter=lambda:None,record=lambda row:None)
        self.assertFalse(observer.expected)
        self.assertEqual(observer.role,contract.MINIMAL_RIGID)
        self.assertEqual(observer.execution_case,contract.MINIMAL_RIGID)
        self.assertEqual(observer.evidence['profile'],contract.CANDIDATE)
        with self.assertRaises(ValueError):self.entry.make_fabric_observer(contract.CONDITIONAL_MOUNTED,
            manager=object(),settings={},timeline=object(),stage_getter=lambda:None,record=lambda row:None)
        self.assertFalse(self.entry.shared.execution_enabled(SimpleNamespace()))
        self.assertEqual(self.entry.shared.execution_contract(SimpleNamespace()).CANDIDATE,'cr12_fabric_off_reference_exec_v1')
        self.assertEqual(self.entry.shared.active_limits(self.recorder()),self.entry.shared.LIMITS)


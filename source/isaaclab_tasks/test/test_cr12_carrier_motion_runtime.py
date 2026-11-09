"""Real carrier/control composition on analytical CPU devices, never PhysX."""
from __future__ import annotations
import ast
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
import numpy as np

import test_cr12_transport_envelope_runtime as old
import test_cr12_mobile_native as old_native
import _cr12_carrier_motion_profile as profile
import _cr12_carrier_motion_runtime as runtime
import _cr12_kinematic_carrier as carrier
import _cr12_mobile_native as native
from _cr12_native_time import NATIVE_DT

pc = old.pc
_DLL_HANDLES = []


def cpu_usd():
    """Independent shipped USD library only; never initialize Kit or plugins."""
    directory = Path(sys.executable).parent/'Lib/site-packages/isaacsim/extscache/omni.usd.libs-1.0.1+d02c707b.wx64.r.cp310'
    if not directory.is_dir(): raise RuntimeError('Declared installed core USD library missing')
    if str(directory) not in sys.path: sys.path.insert(0,str(directory))
    if not _DLL_HANDLES:
        _DLL_HANDLES.extend(os.add_dll_directory(str(p)) for p in (directory/'bin',directory/'bin/deps') if p.is_dir())
    from pxr import Gf,Sdf,Usd,UsdGeom,UsdPhysics
    return Gf,Sdf,Usd,UsdGeom,UsdPhysics


def composed_cpu_scene(info, root_pose):
    """Synthetic source stage, actual author/validator; no parser qualification.

    Numerical geometry remains the original CPU geometry loaded by the fixture.
    Stage cubes are placeholders to exercise ownership/composition, not collision.
    """
    Gf,Sdf,Usd,UsdGeom,Physics = cpu_usd()
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.Xform.Define(stage,'/World')
    UsdGeom.Xform.Define(stage,'/World/CR12')
    for name,path in info['body_paths'].items():
        prim = UsdGeom.Xform.Define(stage,path).GetPrim()
        rb = Physics.RigidBodyAPI.Apply(prim)
        rb.CreateRigidBodyEnabledAttr().Set(True);rb.CreateKinematicEnabledAttr().Set(False)
        Physics.MassAPI.Apply(prim).CreateMassAttr().Set(1.)
    for i,name in enumerate(pc.JOINT_NAMES):
        joint = Physics.RevoluteJoint.Define(stage,info['joint_paths'][name])
        joint.CreateBody0Rel().SetTargets([info['body_paths'][pc.BODY_NAMES[i]]])
        joint.CreateBody1Rel().SetTargets([info['body_paths'][pc.BODY_NAMES[i+1]]])
    root = Physics.FixedJoint.Define(stage,info['fixed_joint'])
    root.CreateBody1Rel().SetTargets([info['body_paths']['agv']])
    Physics.ArticulationRootAPI.Apply(root.GetPrim())
    root.GetPrim().AddAppliedSchema('PhysxArticulationAPI')
    root.GetPrim().CreateAttribute('physxArticulation:solverPositionIterationCount',Sdf.ValueTypeNames.Int).Set(8)
    root.GetPrim().CreateAttribute('physxArticulation:solverVelocityIterationCount',Sdf.ValueTypeNames.Int).Set(2)
    for item in info['colliders']:
        prim = UsdGeom.Cube.Define(stage,item['path']).GetPrim()
        Physics.CollisionAPI.Apply(prim).CreateCollisionEnabledAttr().Set(True)
    ground = UsdGeom.Cube.Define(stage,'/World/Ground/CollisionPlane').GetPrim()
    Physics.CollisionAPI.Apply(ground).CreateCollisionEnabledAttr().Set(True)
    changed,evidence = carrier.author_carrier_topology(stage,info,root_pose)
    return stage,Physics,changed,evidence


class CarrierView:
    count,max_shapes = 1,0
    prim_paths = ['/World/CR12Carrier']
    def __init__(self,plant):
        self.plant=plant;self.target=None;self.writes=0;self.throw_after_target=False
    def get_transforms(self):
        p,q=pc.pose_to_wxyz(self.plant.carrier_root)
        return np.asarray([np.r_[p,q[1:],q[0]]],dtype=np.float32)
    def get_velocities(self):return np.asarray([self.plant.carrier_twist],dtype=np.float32)
    def get_coms(self):return np.array([[0.,0.,0.,0.,0.,0.,1.]],dtype=np.float32)
    def set_kinematic_targets(self,value,indices):
        assert value.shape==(1,7) and value.dtype==np.float32 and value.flags.c_contiguous
        assert indices.dtype==np.uint32 and indices.tolist()==[0]
        self.target=pc.pose_from_wxyz(value[0,:3],np.r_[value[0,6],value[0,3:6]])
        self.writes+=1


class FloatingPlant(old_native.Fixture):
    def __init__(self):
        super().__init__()
        self.robot.is_fixed_base=False
        self.robot.root_physx_view.prim_paths=['/World/CR12/agv']
        self.robot.device='cpu';self.robot.target_pairs=[]
        self.robot._root_physx_view=self.robot.root_physx_view
        self.robot.root_physx_view.check=lambda:True
        self.robot._physics_sim_view=SimpleNamespace(update_articulations_kinematic=self.sync)
        self.carrier_root=self.root.copy();self.carrier_twist=np.zeros(6)
        self.carrier_view=CarrierView(self)
        self.time=2*NATIVE_DT
        self.robot.write_root_link_pose_to_sim=lambda *a,**k: (_ for _ in ()).throw(AssertionError('Forbidden CR12 root setter'))
    def state(self,root,link_twist):
        super().state(root,link_twist)
        oldj=self.robot.root_physx_view.values['get_jacobians']
        floating=np.zeros((1,7,6,12),dtype=np.float32)
        floating[0,6,:,6:]=oldj[0,5]
        self.robot.root_physx_view.values['get_jacobians']=floating
    def provider(self):
        return native.NativeBaseProvider(self.robot,self.info,self.model,clock=self.clock,
            synchronize=self.sync,physics_in_progress=lambda:self.inside,expected_device='cpu',
            layout='carrier_floating',carrier_provider=self.carrier_provider)


class CarrierSim(old.FakeSim):
    def __init__(self,plant):
        super().__init__(plant)
        self.mode='consistent';self.native_callback=None
        self.carrier_offset=self.agv_offset=0.
    def step(self,render=False):
        assert render is False
        self.steps+=1;p=self.plant;previous=p.root.copy()
        target=p.carrier_view.target
        root=p.root.copy() if target is None else target.copy()
        root[0,3]+=self.carrier_offset
        p.carrier_root=root.copy();p.carrier_twist=np.zeros(6) # legal sampled carrier phase hypothesis
        root[0,3]+=self.agv_offset
        linear,angular=runtime.interval_velocity(previous,root,NATIVE_DT)
        twist=np.r_[linear,angular]
        if self.mode=='zero_agv_twist':twist[:]=0.
        p.tick=2+self.steps;p.time=p.tick*NATIVE_DT
        if self.step_callback:self.step_callback(self.steps,p)
        p.state(root,twist)
        if self.native_callback:self.native_callback(self.steps,p)
        self.current_time_step_index,self.current_time=p.clock()


class CarrierSession(old.FakeSession):
    def _snapshot(self):
        value=super()._snapshot()
        value.update(physics_time_s=self.baseline[1]+self.index*NATIVE_DT,
                     controlled_time_s=self.index*NATIVE_DT,local_time_s=self.index*NATIVE_DT)
        return value
    def _guard(self,name,operation):
        if name=='joint':self.mobile_control.capture_post_physics()
        return super()._guard(name,operation)


class RuntimeFixture(old.RuntimeFixture):
    def __init__(self,directory,*,bind=True,make_control=True):
        super().__init__(directory,bind=False,make_control=False)
        original=self.plant
        self.plant=FloatingPlant();p=self.plant
        p.info=copy.deepcopy(original.info);p.q=original.q.copy();p.dq=original.dq.copy()
        p.state(p.root,np.zeros(6))
        stage,physics,p.info,topology=composed_cpu_scene(p.info,p.root)
        p.carrier_provider=carrier.CarrierNativeProvider(p.carrier_view,path='/World/CR12Carrier',
            clock=p.clock,expected_device='cpu',composition=topology,
            initialization={'calls':1,'hidden_physics_steps':0,'source':'explicit CPU initialization fixture'})
        self.sim=CarrierSim(p)
        self.scene.update(sim=self.sim,robot=p.robot,info=p.info,plant=p,stage=stage,usd_physics=physics,
            prim_path='/World/CR12',carrier_provider=p.carrier_provider,carrier_topology=topology)
        self.scene['world']={'ground_path':'/World/Ground/CollisionPlane','_instances':[self.scene],'stage':stage}
        self.initial=dict(baseline=p.clock(),initial_root=p.root.copy())
        self.args.integration_case=profile.PROFILE_NAME
        self.recorder.result['initialization']['baseline_clock']=list(p.clock())
        self.session=CarrierSession(self.args,None,self.recorder,{}, {},scene=self.scene,initial=self.initial,integration=True)
        self.context.session=self.session;self.context.scene=self.scene
        scope,path=runtime.admit_carrier_scene(self.scene)
        self.context.run.update(carrier_scene_scope=scope,carrier_path_admission=path)
        if not make_control:return
        self.control=runtime.CarrierMotionControl(self.context,old.mobile.profile_manifest(),profile.profile_manifest(),
            provider=p.provider(),camera_pose_reader=old.fake_camera_pose_reader)
        self.session.mobile_control=self.control
        self.binding=SimpleNamespace(robot_id=0,task_id=0,goal_id='cpu_goal',capture_id='cpu_capture',
            summary=lambda:dict(robot_id=0,task_id=0,goal_id='cpu_goal',kind='explicit_cpu_binding'))
        if bind:self.control.begin(self.binding,self.control.plan.world_goal)
    def rows(self):return [json.loads(s) for s in self.control.raw_path.read_text(encoding='utf-8').splitlines()]


class CarrierRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def fixture(self,**kwargs):return RuntimeFixture(self.temp.name,**kwargs)
    def test_profile_short_plan_clock_and_total_tracking_contract(self):
        manifest=profile.profile_manifest();profile.validate_profile_manifest(manifest)
        for key,value in [('max_business_ticks',True),('navigation_ticks',121),('base_position_error_m',.001)]:
            with self.subTest(key=key):
                bad=copy.deepcopy(manifest);bad[key]=value
                with self.assertRaises(ValueError):profile.validate_profile_manifest(bad)
        self.assertEqual(manifest['clock_contract']['route_progress'],'integer navigation tick / 120')
        self.assertEqual(manifest['clock_contract']['maximum_business_ticks'],240)
        f=self.fixture();plan=f.control.plan
        np.testing.assert_allclose(plan.sample(120)['root_pose'][:3,3],[.01,0,.053])
        self.assertEqual(plan.world_goal_sha256,runtime.MobileBasePlan(f.plant.model).world_goal_sha256)
        self.assertGreater(f.control.transport_q[4],np.deg2rad(.1))
        f.sim.carrier_offset=.0003;f.sim.agv_offset=.0003
        with self.assertRaises(Exception):f.step()
        metrics=f.control.writer.carrier_metrics
        self.assertLess(metrics['carrier_position_error_m'],.0005)
        self.assertLess(metrics['mount_position_error_m'],.0005)
        self.assertGreater(metrics['agv_total_position_error_m'],.0005)
    def test_first_proposal_original_integrator_and_no_actual_update_at_submit(self):
        f=self.fixture();s,c=f.session,f.control
        controller=s.controller_ref;anchor=controller.initial_q.copy();previous=controller.previous.copy()
        actual=f.plant.root.copy();token=s.prepare_tick();s.submit_prepared(token)
        np.testing.assert_array_equal(actual,f.plant.root)
        np.testing.assert_array_equal(s.submitted_q,previous);np.testing.assert_array_equal(s.submitted_dq,np.zeros(6))
        self.assertEqual(controller.generation,1);self.assertIs(controller,s.controller_ref)
        np.testing.assert_array_equal(controller.initial_q,anchor)
        self.assertEqual(c.q_ref_freezes,1);self.assertEqual(f.plant.carrier_view.writes,1)
        self.assertEqual(f.sim.steps,0)
        with self.assertRaises(Exception):c.begin(f.binding,c.target)
        with self.assertRaises(Exception):c.writer.observe()
    def test_dynamic_agv_zero_twist_rejected_even_if_carrier_pose_consumed(self):
        f=self.fixture();f.sim.mode='zero_agv_twist'
        with self.assertRaises(Exception):
            for _ in range(40):f.step()
        self.assertGreater(f.sim.steps,0);self.assertLess(f.sim.steps,120)
        self.assertGreater(f.plant.root[0,3],0)
        row=f.rows()[-1]
        self.assertTrue(row['native_sample_current'])
        self.assertTrue(f.control.writer.poisoned)
    def test_scene_unknown_roles_and_carrier_collider_rejected(self):
        f=self.fixture(bind=False)
        _,_,_,Geom,Physics=cpu_usd()
        prim=Geom.Cube.Define(f.scene['stage'],'/World/CR12Carrier/bad').GetPrim()
        Physics.CollisionAPI.Apply(prim).CreateCollisionEnabledAttr().Set(False)
        with self.assertRaises(Exception):runtime.admit_carrier_scene(f.scene)
    def test_capture_precedes_contact_and_is_consumed_without_second_sync(self):
        f=self.fixture();before=f.plant.sync_calls
        f.step();self.assertEqual(f.plant.sync_calls,before+1)
        self.assertEqual(f.control.writer.observations,1)
        self.assertEqual(f.plant.carrier_provider.reads_by_phase['S2a'],1)
        self.assertEqual(f.plant.carrier_provider.reads_by_phase['S4a'],1)
        tree=ast.parse((old.ROOT/'scripts/environments/_cr12_scan_executor.py').read_text(encoding='utf-8'))
        method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='observe_physics')
        calls=[(n.lineno,ast.unparse(n)) for n in ast.walk(method) if isinstance(n,ast.Call)]
        raw=min(n for n,t in calls if 'capture_post_physics' in t)
        joint=min(n for n,t in calls if 'check_actual' in t)
        contact=min(n for n,t in calls if '_check_contacts(' in t)
        self.assertLess(raw,joint);self.assertLess(raw,contact)
    def test_parking_gate_never_slides_and_requires_actual_zero_twist(self):
        clock=runtime.NativeClockContract((2,2*NATIVE_DT),max_business_ticks=240)
        f=self.fixture(bind=False);monitor=runtime.AgvParkingMonitor(f.control.plan,clock)
        sample=copy.deepcopy(f.control.actual)
        sample['clock']=(122,122*NATIVE_DT);sample['root_pose']=f.control.plan.sample(120)['root_pose']
        sample['root_link_velocity_w']=np.array([.001,0,0,0,0,0])
        with self.assertRaises(old.DriveCheckError):monitor.observe(120,sample)
        self.assertEqual(monitor.samples,0)
        with self.assertRaises(old.DriveCheckError):monitor.observe(121,sample)

    def test_initial_native_rejection_preserves_cached_packet_without_reread(self):
        for failure in ('nonfinite_partial_getter', 'complete_sample_numeric_guard'):
            with self.subTest(failure=failure):
                with tempfile.TemporaryDirectory() as directory:
                    f=RuntimeFixture(directory,make_control=False)
                    provider=f.plant.provider()
                    if failure=='nonfinite_partial_getter':
                        f.plant.robot.root_physx_view.values['get_root_velocities'][0,0]=np.nan
                    else:
                        f.plant.carrier_root[0,3]+=.001
                    with self.assertRaises(pc.PoseCheckError) as caught:
                        runtime.CarrierMotionControl(f.context,old.mobile.profile_manifest(),profile.profile_manifest(),
                            provider=provider,camera_pose_reader=old.fake_camera_pose_reader)
                    evidence=f.recorder.result['carrier_control_initialization_failure']
                    self.assertEqual(evidence['error'],str(caught.exception))
                    self.assertEqual(evidence['category'],caught.exception.category)
                    self.assertEqual(provider.read_attempts,1)
                    self.assertEqual(provider.synchronization_calls,1)
                    self.assertEqual(provider.getter_counts['get_root_transforms'],1)
                    self.assertEqual(provider.getter_counts['get_root_velocities'],1)
                    self.assertEqual(f.sim.steps,0);self.assertEqual(f.plant.carrier_view.writes,0)
                    saved=json.dumps(evidence,sort_keys=True,allow_nan=False)
                    partial=evidence['provider_summary']['partial_raw_read']
                    if failure=='nonfinite_partial_getter':
                        self.assertFalse(partial['complete']);self.assertIsNone(evidence['last_sample'])
                        self.assertEqual(partial['getters']['get_root_velocities']['values'][0][0],
                                         {'nonfinite_observation':'nan'})
                        self.assertEqual(sum(provider.getter_counts.values()),2)
                        self.assertEqual(provider.read_count,0)
                    else:
                        self.assertTrue(partial['complete']);self.assertIsNotNone(evidence['last_sample'])
                        self.assertEqual(evidence['last_sample']['clock'],[2,2*NATIVE_DT])
                        self.assertEqual(provider.read_count,1)
                    provider.partial_raw_read['getters'].clear()
                    if provider.last_sample is not None:provider.last_sample['q'][:]=99.
                    self.assertEqual(saved,json.dumps(evidence,sort_keys=True,allow_nan=False))


if __name__=='__main__':unittest.main()

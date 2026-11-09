"""CPU protocol tests: analytical native-shaped motion, never PhysX evidence.

Production control/native/geometry guards run on explicit fake devices.  The
plant follows submitted poses analytically; it does not simulate actuator or
fixed-root dynamics.  The old accepted test modules are imported as fixtures,
not rerun as qualification suites.
"""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
import test_cr12_transport_envelope_runtime as old
import _cr12_mobile_native as native
import _cr12_mobile_base as base
import _cr12_native_time as clock
import _cr12_transport_envelope_motion_profile as profile
import _cr12_transport_envelope_motion_runtime as runtime

pc=old.pc


class FakePrim:
    def __init__(self,path,collision=False):self.path=path;self.collision=collision
    def GetPath(self):return self.path
    def GetTypeName(self):return 'Mesh' if self.collision else 'Xform'
    def HasAPI(self,api):return self.collision
    def IsValid(self):return True


class FakeCollisionAPI:
    def __init__(self,prim):self.prim=prim
    def GetCollisionEnabledAttr(self):return SimpleNamespace(Get=lambda:True)


class FakeStage:
    """Read-only stage-query double, never a loaded USD scene."""
    def __init__(self,collider_paths,extra_collision=False):
        self.prims=[FakePrim('/World/CR12'),*[FakePrim(path,True) for path in collider_paths],
            FakePrim('/World/Ground/CollisionPlane',True),FakePrim('/World/CR12/link_6/SingleViewCamera')]
        if extra_collision:self.prims.append(FakePrim('/World/unknown_obstacle',True))
    def Traverse(self):return iter(self.prims)
    def GetPrimAtPath(self,path):
        return next((p for p in self.prims if p.path==str(path)),FakePrim(str(path)))


def fake_scene_scope(scene,*,extra_collision=False):
    from _cr12_transport_envelope_motion_scene import admit_motion_scene
    scene.update(stage=FakeStage([v['path'] for v in scene['info']['colliders']],extra_collision),usd_physics=SimpleNamespace(CollisionAPI=FakeCollisionAPI),
        prim_path='/World/CR12')
    scene['world']={'ground_path':'/World/Ground/CollisionPlane','_instances':[scene],'stage':scene['stage']}
    return admit_motion_scene(scene)


class MovingSim(old.FakeSim):
    """An explicit pose-following fake with independent native arrays.

The submitted native pose is the plant input.  Merely changing a command/cache
does not alter a getter until step() runs.  Faults can deliberately keep the
plant at its old pose, erase twist, or corrupt a native array after the step.
"""
    def __init__(self,plant):
        super().__init__(plant)
        self.motion_mode='consistent'
        self.native_callback=None
        self.events=[]
    def step(self,render=False):
        assert render is False
        self.steps+=1
        self.events.append(('physics',self.steps,self.plant.robot.writes))
        p=self.plant
        if self.step_callback is not None:self.step_callback(self.steps,p)
        commanded=p.robot.command
        root=p.root.copy() if commanded is None or self.motion_mode=='anchor_pullback' else commanded.copy()
        _,twist=old.native_fixture.reference(min(self.steps,720))
        if self.steps>720 or self.motion_mode in ('zero_native_twist','anchor_pullback'):
            twist=np.zeros(6)
        p.tick=2+self.steps
        p.time=2*clock.NATIVE_DT+self.steps*clock.NATIVE_DT
        p.state(root,twist)
        if self.native_callback is not None:self.native_callback(self.steps,p)
        self.current_time_step_index,self.current_time=p.clock()


class MovingSession(old.FakeSession):
    """Fake dispatcher around the unchanged production CommandIntegrator."""
    def _snapshot(self):
        value=super()._snapshot()
        value.update(physics_time_s=self.baseline[1]+self.index*clock.NATIVE_DT,
                     controlled_time_s=self.index*clock.NATIVE_DT,
                     local_time_s=self.index*clock.NATIVE_DT)
        return value


class MotionFixture(old.RuntimeFixture):
    def __init__(self,directory,*,q=None,bind=True,make_control=True):
        super().__init__(directory,q=q,bind=False,make_control=False)
        self.plant.time=2*clock.NATIVE_DT
        self.sim=MovingSim(self.plant)
        self.scene['sim']=self.sim
        self.initial['baseline']=self.plant.clock()
        self.recorder.result['initialization']['baseline_clock']=list(self.plant.clock())
        self.session=MovingSession(self.args,None,self.recorder,{}, {},scene=self.scene,
            initial=self.initial,integration=True)
        self.context.session=self.session
        scope,path=fake_scene_scope(self.scene)
        self.context.run.update(envelope_motion_scene_scope=scope,envelope_motion_path_admission=path)
        if not make_control:return
        self.control=runtime.EnvelopeMotionControl(self.context,old.mobile.profile_manifest(),
            profile.profile_manifest(),provider=self.plant.provider(),camera_pose_reader=old.fake_camera_pose_reader)
        self.session.mobile_control=self.control
        self.binding=SimpleNamespace(robot_id=0,task_id=0,goal_id='cpu_goal',capture_id='cpu_capture',
            summary=lambda:dict(robot_id=0,task_id=0,goal_id='cpu_goal',kind='explicit_cpu_binding'))
        if bind:self.control.begin(self.binding,self.control.plan.world_goal)
    def rows(self):
        return [json.loads(row) for row in self.control.raw_path.read_text(encoding='utf-8').splitlines()]


class MotionRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def fixture(self,**kwargs):return MotionFixture(self.temp.name,**kwargs)

    def test_nonzero_reference_once_first_command_and_pose_submission_order(self):
        f=self.fixture();s=f.session;c=f.control
        controller=s.controller_ref;anchor=controller.initial_q.copy();previous=controller.previous.copy()
        self.assertGreater(abs(c.transport_q[4]),np.deg2rad(.1))
        self.assertEqual(controller.generation,0)
        before=f.plant.root.copy();f.step()
        self.assertIs(s.controller_ref,controller);self.assertEqual(controller.generation,1)
        np.testing.assert_array_equal(s.submitted_q,previous)
        np.testing.assert_array_equal(s.submitted_dq,np.zeros(6))
        np.testing.assert_array_equal(controller.initial_q,anchor)
        self.assertEqual(f.sim.events,[('physics',1,1)])
        self.assertEqual(f.plant.robot.writes,1)
        self.assertGreater(np.linalg.norm(f.plant.root[:3,3]-before[:3,3]),0)
        frozen=c.transport_q.copy();c.transport_q[:]=9
        np.testing.assert_array_equal(c.transport_q,frozen)
        f.step();np.testing.assert_array_equal(c.transport_q,frozen)
        self.assertEqual(c.q_ref_freezes,1)
        with self.assertRaises(Exception):c.begin(f.binding,c.plan.world_goal)

    def test_zero_native_twist_stops_first_original_fd_failure_and_retains_current_packet(self):
        f=self.fixture();f.sim.motion_mode='zero_native_twist'
        error=None
        for _ in range(120):
            try:f.step()
            except Exception as exc:error=exc;break
        self.assertIsNotNone(error);self.assertLess(f.sim.steps,120)
        rows=f.rows();failed=rows[-1]
        self.assertFalse(failed['fully_guarded']);self.assertEqual(failed['business_step'],f.sim.steps)
        self.assertTrue(failed['native_sample_current'])
        self.assertGreater(abs(failed['interval_twist_w'][0]),native.THRESHOLDS['fd_linear_mps'])
        np.testing.assert_array_equal(failed['root_link_velocity_w'],np.zeros(6))
        self.assertEqual(f.control.provider.last_sample['clock'][0],2+f.sim.steps)
        reads=f.control.provider.read_count;steps=f.sim.steps
        with self.assertRaises(Exception):f.step()
        self.assertEqual((f.sim.steps,f.control.provider.read_count),(steps,reads))

    def test_anchor_pullback_cannot_pass_by_command_cache(self):
        f=self.fixture();f.sim.motion_mode='anchor_pullback'
        with self.assertRaises(Exception):
            for _ in range(120):f.step()
        self.assertLess(f.sim.steps,120)
        self.assertFalse(f.rows()[-1]['fully_guarded'])
        self.assertGreater(np.linalg.norm(f.plant.robot.command[:3,3]-f.plant.root[:3,3]),0)
        self.assertIsNone(f.control.writer.mechanism_window)

    def test_pre_interval_covers_declared_pose_displacement_and_native_dt(self):
        f=self.fixture();f.session.prepare_tick()
        evidence=f.control.pre_interval;root=evidence['root_motion_enclosure']
        self.assertTrue(root['commanded_pose_present'])
        self.assertGreater(root['root_command_translation_m'],0)
        self.assertGreaterEqual(root['root_command_rotation_rad'],0)
        np.testing.assert_allclose(root['actual_root_pose_matrix'],f.control.actual['root_pose'],rtol=0,atol=0)
        np.testing.assert_allclose(root['commanded_root_pose_matrix'],f.control.plan.sample(1)['root_pose'],rtol=0,atol=0)
        self.assertEqual(evidence['interval_seconds'],clock.NATIVE_DT)
        self.assertEqual(evidence['joint_halfwidth_rad'],.25*clock.NATIVE_DT)
        self.assertFalse(evidence['intersample_dynamics_proved'])
        self.assertEqual((f.sim.steps,f.plant.robot.writes),(0,0))
        explicit=f.control.geometry.interval(f.control.actual['q'],f.control.actual['root_pose'],
            root_command=f.control.plan.sample(360)['root_pose'],native_motion=True)
        self.assertGreater(explicit['root_motion_enclosure']['root_command_rotation_rad'],.1)
        self.assertGreater(explicit['root_motion_enclosure']['root_command_translation_m'],.1)

    def test_incomplete_mechanism_verdict_refuses_continuation_before_other_operations(self):
        # Deliberately incomplete verdict object: only the admission branch is
        # exercised, never represented as an executed 120-tick physical prefix.
        for window,native_window in ((False,{'completed':True}),(True,None),(True,{'completed':False})):
            with self.subTest(window=window,native_window=native_window):
                control=object.__new__(runtime.EnvelopeMotionControl)
                control.phase='NAVIGATING';control.navigation_ticks=120
                control.window=SimpleNamespace(passed=window)
                control.writer=SimpleNamespace(mechanism_window=native_window)
                with self.assertRaises(old.DriveCheckError) as caught:control.prepare_tick()
                self.assertEqual(caught.exception.category,'mobile_mechanism')

    def test_post_native_fk_and_com_faults_fail_without_replacing_native_values(self):
        for fault in ('body_pose','com_velocity'):
            with self.subTest(fault=fault):
                with tempfile.TemporaryDirectory() as directory:
                    f=MotionFixture(directory)
                    def corrupt(tick,p):
                        key='get_link_transforms' if fault=='body_pose' else 'get_link_velocities'
                        p.robot.root_physx_view.values[key][0,6,0]+=.01
                    f.sim.native_callback=corrupt
                    with self.assertRaises(Exception):f.step()
                    self.assertEqual(f.sim.steps,1)
                    self.assertTrue(f.rows()[-1]['native_sample_current'])
                    self.assertEqual(f.control.writer.observations,0)

    def test_original_control_contact_and_source_failures_remain_first(self):
        for fault in ('actual_speed','contact','getter_dtype'):
            with self.subTest(fault=fault):
                with tempfile.TemporaryDirectory() as directory:
                    f=MotionFixture(directory)
                    if fault=='actual_speed':f.sim.step_callback=lambda tick,p:setattr(p,'dq',np.full(6,.251))
                    elif fault=='contact':f.session.contact_sensor.matrix.array[0,0,0,0]=.10001
                    else:
                        def corrupt(tick,p):
                            p.robot.root_physx_view.values['get_jacobians']=p.robot.root_physx_view.values['get_jacobians'].astype(np.float64)
                        f.sim.native_callback=corrupt
                    with self.assertRaises(Exception):f.step()
                    row=f.rows()[-1]
                    self.assertEqual(f.sim.steps,1);self.assertFalse(row['fully_guarded'])
                    self.assertEqual(row['guard_status']['guard_geometry'],'NOT_RUN')
                    if fault!='getter_dtype':
                        name='guard_joint' if fault=='actual_speed' else 'guard_contact'
                        self.assertEqual(row['guard_status'][name],'FAIL')
                    self.assertFalse(row['native_sample_current'])

    def test_existing_zero_gate_and_static_opt_in_default_stay_distinct(self):
        plan=base.MobileBasePlan(old.native_fixture.Fixture().model)
        with self.assertRaises(Exception):plan.validate_tracking(old.native_fixture.root_pose(),0,[0,0,0,0,.0025,0])
        with tempfile.TemporaryDirectory() as directory:
            stationary=old.RuntimeFixture(directory)
            stationary.step()
            self.assertEqual(stationary.plant.robot.writes,0)
            self.assertEqual(stationary.control.hold_ticks,1)
            self.assertFalse(stationary.control.ready_for_arm)

    def test_executor_original_write_and_guard_order_is_retained(self):
        tree=ast.parse((old.ROOT/'scripts/environments/_cr12_scan_executor.py').read_text(encoding='utf-8'))
        functions={node.name:node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef)}
        submit=ast.unparse(functions['submit_prepared']);observe=ast.unparse(functions['observe_physics'])
        self.assertLess(submit.index('set_joint_position_target'),submit.index('controller_ref.commit'))
        self.assertLess(submit.index('controller_ref.commit'),submit.index('mobile_control.submit_root'))
        self.assertLess(observe.index("'contact'"),observe.index('mobile_control.observe_physics'))
        self.assertLess(observe.index('mobile_control.observe_physics'),observe.index("'geometry'"))


class NativeClockTests(unittest.TestCase):
    def test_frozen_float32_time_and_120_720_840_warm2_boundaries(self):
        contract=clock.NativeClockContract((2,2*clock.NATIVE_DT),max_business_ticks=840)
        self.assertNotEqual(clock.NATIVE_DT,pc.DT)
        for k in (0,1,120,720,840):
            with self.subTest(business_tick=k):
                value=contract.evidence((2+k,2*clock.NATIVE_DT+k*clock.NATIVE_DT),k)
                json.dumps(value,allow_nan=False)
        self.assertEqual(2+840,842)

    def test_wrong_initial_missing_duplicate_rollback_dt_and_tamper_rejected(self):
        for initial in ((0,0.),(2,2*pc.DT),(True,2*clock.NATIVE_DT)):
            with self.subTest(initial=initial):
                with self.assertRaises(Exception):clock.NativeClockContract(initial,max_business_ticks=840)
        contract=clock.NativeClockContract((2,2*clock.NATIVE_DT),max_business_ticks=840)
        for actual,k in (((721,722*clock.NATIVE_DT),720),((723,722*clock.NATIVE_DT),720),
                         ((2,2*clock.NATIVE_DT),1),((1,clock.NATIVE_DT),1),
                         ((842,2*clock.NATIVE_DT+840*pc.DT),840),
                         ((842,842*clock.NATIVE_DT+1e-8),840),
                         ((843,843*clock.NATIVE_DT),841)):
            with self.subTest(actual=actual,business_tick=k):
                with self.assertRaises(Exception):contract.evidence(actual,k)


if __name__=='__main__':unittest.main()

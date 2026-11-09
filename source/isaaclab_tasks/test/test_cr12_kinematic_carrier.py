"""Actual carrier provider/writer with explicit analytical CPU native doubles.

These tests do not run Kit, CUDA, PhysX or prove the carrier/mount dynamics.
Real USD composition is independently exercised by the bounded author check.
"""
from __future__ import annotations
import ast
import copy
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
from test_cr12_mobile_native import Fixture, root_pose
import _cr12_mobile_native as native
import _cr12_pose_control as pc
import _cr12_kinematic_carrier as carrier
from _cr12_native_time import NATIVE_DT, NativeClockContract


def short_reference(k):
    u = min(k,120)/120
    s = 10*u**3-15*u**4+6*u**5
    ds = (30*u**2-60*u**3+30*u**4)/(120*NATIVE_DT)
    return root_pose(.01*s, math.radians(s)), np.array([.01*ds,0,0,0,0,math.radians(1)*ds])


class FakeCarrierView:
    """Only explicit target changes are consumed by fixture.step, never submit."""
    count, max_shapes = 1, 0
    prim_paths = ['/World/CR12Carrier']
    def __init__(self, fixture):
        self.fx = fixture
        self.command = None
        self.calls = 0
        self.velocity = np.zeros(6)
        self.fail_getter = None

    def get_transforms(self):
        if self.fail_getter == 'get_transforms': raise RuntimeError('synthetic carrier getter failure')
        p,q=pc.pose_to_wxyz(self.fx.carrier_pose)
        return np.array([np.r_[p,q[1:],q[0]]],dtype=np.float32)

    def get_velocities(self):
        if self.fail_getter == 'get_velocities': raise RuntimeError('synthetic carrier getter failure')
        return self.velocity[None,:].astype(np.float32)

    def get_coms(self): return np.array([[0,0,0,0,0,0,1]],dtype=np.float32)
    def get_masses(self): return np.array([[1]],dtype=np.float32)
    def get_inertias(self): return (np.eye(3)*.01).reshape(1,9).astype(np.float32)

    def set_kinematic_targets(self, values, indices):
        if values.shape != (1,7) or values.dtype != np.float32 or indices.dtype != np.uint32 or indices.tolist() != [0]:
            raise AssertionError('CPU target ABI differs from explicit float32/uint32')
        self.calls += 1
        self.command = native._pose_xyzw(values[0])


class CarrierFixture(Fixture):
    """Real provider + original FK/J/COM propagation, hypothetical floating plant."""
    def __init__(self):
        super().__init__()
        self.time = 2*NATIVE_DT
        self.robot.is_fixed_base = False
        self.robot.root_physx_view.prim_paths = ['/World/CR12/agv']
        self.info.update(layout='carrier_floating', articulation_roots=['/World/CR12/agv'], fixed_bindings=[],
                         carrier_paths=carrier.carrier_paths('/World/CR12'))
        self.carrier_pose = self.root.copy()
        self.carrier_view = FakeCarrierView(self)
        self.carrier = carrier.CarrierNativeProvider(self.carrier_view, path='/World/CR12Carrier',
            clock=self.clock, expected_device='cpu', composition={'source':'EXPLICIT_CPU_FAKE_NOT_USD'})
        self.carrier.admit_parameters()

    def state(self, root, link_twist):
        super().state(root,link_twist)
        values=self.robot.root_physx_view.values
        fixed=values['get_jacobians']
        floating=np.full((1,7,6,12),1234,dtype=np.float32)
        floating[0,6,:,6:]=fixed[0,5]
        values['get_jacobians']=floating

    def provider(self):
        return native.NativeBaseProvider(self.robot,self.info,self.model,clock=self.clock,
            synchronize=self.sync,physics_in_progress=lambda:self.inside,expected_device='cpu',
            layout='carrier_floating',carrier_provider=self.carrier)

    def writer(self):
        return carrier.CarrierMotionWriter(self.provider(),clock_contract=NativeClockContract(self.clock(),240))

    def step(self, root=None, twist=None, carrier_pose=None):
        before=self.root.copy()
        target=self.carrier_view.command if self.carrier_view.command is not None else self.carrier_pose
        self.carrier_pose=np.array(target if carrier_pose is None else carrier_pose,copy=True)
        actual=self.carrier_pose if root is None else root
        velocity=native.interval_twist(before,actual,NATIVE_DT) if twist is None else twist
        self.tick += 1
        self.time += NATIVE_DT
        self.state(actual,velocity)


class TestCr12KinematicCarrier(unittest.TestCase):
    def test_floating_named_layout_excludes_base_columns_and_rejects_changes(self):
        fx=CarrierFixture(); mapping=pc.resolve_mapping(fx.robot.body_names,fx.robot.joint_names,False,layout='carrier_floating')
        raw=fx.robot.root_physx_view.values['get_jacobians']
        _,expected=fx.model.jacobians(fx.q,fx.root,fx.coms[-1])
        np.testing.assert_allclose(pc.extract_jacobian(raw,mapping),expected,atol=1e-7)
        for case in ('fixed','carrier_body','duplicate_joint','shape','mapping'):
            with self.subTest(case=case),self.assertRaises(pc.PoseCheckError):
                if case=='fixed': pc.resolve_mapping(fx.robot.body_names,fx.robot.joint_names,True,layout='carrier_floating')
                elif case=='carrier_body': pc.resolve_mapping(fx.robot.body_names+['carrier'],fx.robot.joint_names,False,layout='carrier_floating')
                elif case=='duplicate_joint': pc.resolve_mapping(fx.robot.body_names,['joint_1']*6,False,layout='carrier_floating')
                elif case=='shape': pc.extract_jacobian(raw[:,:,:,:6],mapping)
                else:
                    bad=copy.deepcopy(mapping);bad['arm_columns'][0]=0;pc.extract_jacobian(raw,bad)

    def test_target_consumption_raw_capture_and_single_sync(self):
        fx=CarrierFixture(); w=fx.writer(); prior=fx.root.copy(); pose,twist=short_reference(1)
        token=w.prepare(pose,reference_twist_w=twist,navigation_tick=1);w.submit(token)
        np.testing.assert_array_equal(fx.root,prior)
        self.assertEqual(fx.robot.writes,0)
        self.assertEqual(fx.carrier_view.calls,1)
        fx.step(); w.capture_post_physics(); reads=w.provider.read_count;sync=fx.sync_calls
        self.assertEqual(w.observations,0)
        self.assertEqual(w.last_record['native_numeric_guards'],'NOT_RUN')
        self.assertEqual(w.last_record['native_packet']['clock'],list(fx.clock()))
        result=w.observe()
        self.assertTrue(result['record']['checks_passed'])
        self.assertEqual((w.provider.read_count,fx.sync_calls),(reads,sync))
        self.assertEqual(w.summary()['root_write_calls'],0)
        self.assertEqual(w.summary()['carrier_target_calls'],1)
        self.assertEqual(w.carrier.reads_by_phase,{'S4':2,'S2a':1,'S4a':1})
        self.assertEqual(w.summary()['floating_jacobian_adapter']['reference_point'],'com')

    def test_observation_without_capture_and_reused_target_rejected(self):
        fx=CarrierFixture();w=fx.writer();p,v=short_reference(1)
        token=w.prepare(p,reference_twist_w=v,navigation_tick=1);w.submit(token)
        with self.assertRaises(pc.PoseCheckError):w.submit(token)
        fx.step()
        with self.assertRaises(pc.PoseCheckError):w.observe()
        self.assertEqual(w.observations,0)

    def test_zero_carrier_post_velocity_does_not_replace_agv_native(self):
        fx=CarrierFixture();w=fx.writer()
        for k in range(1,28):
            p,v=short_reference(k);w.submit(w.prepare(p,reference_twist_w=v,navigation_tick=k));fx.step()
            w.capture_post_physics();w.observe()
        self.assertTrue(np.array_equal(w.last['carrier']['com_velocity_w'],np.zeros(6)))
        self.assertGreater(np.linalg.norm(w.last['root_link_velocity_w']),.0017)
        p,v=short_reference(28);w.submit(w.prepare(p,reference_twist_w=v,navigation_tick=28));fx.step(twist=np.zeros(6))
        w.capture_post_physics()
        with self.assertRaises(pc.PoseCheckError):w.observe()
        self.assertEqual(w.observations,27)
        self.assertEqual(w.first_failure['native_packet']['clock'],list(fx.clock()))

    def test_total_agv_tracking_budget_is_not_sum_of_component_allowances(self):
        fx=CarrierFixture();w=fx.writer();p,v=short_reference(1)
        w.submit(w.prepare(p,reference_twist_w=v,navigation_tick=1))
        cp=p.copy();cp[0,3]+=.0004;bp=p.copy();bp[0,3]+=.0008
        fx.step(root=bp,twist=np.zeros(6),carrier_pose=cp);w.capture_post_physics()
        with self.assertRaises(pc.PoseCheckError) as error:w.observe()
        self.assertEqual(error.exception.details['metric'],'position_tracking_m')
        m=w.first_failure['carrier_metrics']
        self.assertLess(m['carrier_position_error_m'],.0005)
        self.assertLess(m['mount_position_error_m'],.0005)
        self.assertGreater(m['agv_total_position_error_m'],.0005)

    def test_partial_getter_packet_and_no_post_failure_recovery_read(self):
        fx=CarrierFixture();w=fx.writer();p,v=short_reference(1)
        w.submit(w.prepare(p,reference_twist_w=v,navigation_tick=1));fx.step()
        fx.robot.root_physx_view.values['get_jacobians']=np.zeros((1,6,6,6),dtype=np.float32)
        with self.assertRaises(pc.PoseCheckError):w.capture_post_physics()
        raw=w.first_failure['partial_native']
        self.assertEqual(raw['clock'],list(fx.clock()))
        self.assertIn('get_root_transforms',raw['getters'])
        self.assertIn('get_jacobians',raw['getters'])
        self.assertFalse(raw['complete'])
        count=w.provider.read_attempts
        with self.assertRaises(pc.PoseCheckError):w.capture_post_physics()
        self.assertEqual(w.provider.read_attempts,count)

    def test_carrier_parking_failure_does_not_advance_last_good(self):
        fx=CarrierFixture();w=fx.writer()
        for k in range(1,121):
            p,v=short_reference(k);w.submit(w.prepare(p,reference_twist_w=v,navigation_tick=k));fx.step()
            if k==120:fx.carrier_view.velocity[0]=.00011
            w.capture_post_physics()
            if k<120:w.observe()
            else:
                with self.assertRaises(pc.PoseCheckError) as error:w.observe()
                self.assertEqual(error.exception.details['metric'],'carrier_parking_linear_speed_mps')
        self.assertEqual(w.observations,119)
        self.assertEqual(w.last['clock'][0],121)
        self.assertEqual(w.carrier_parking_samples,0)
        self.assertEqual(w.first_failure['clock'],list(fx.clock()))

    def test_fixed_default_and_author_setup_order_source(self):
        old=Fixture();reader=old.provider();sample=reader.read()
        self.assertNotIn('carrier',sample)
        self.assertEqual(reader.mapping['jacobian_row'],5)
        tree=ast.parse((ROOT/'scripts/environments/_cr12_runtime_support.py').read_text(encoding='utf-8'))
        spawn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='spawn_fixed_cr12_instance')
        calls=[(n.lineno,ast.unparse(n.func)) for n in ast.walk(spawn) if isinstance(n,ast.Call)]
        line=lambda name:min(l for l,f in calls if f==name)
        self.assertLess(line('Articulation'),line('author_carrier_topology'))
        reset=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='reset_fixed_cr12_world')
        text=ast.unparse(reset)
        self.assertLess(text.index('validate_carrier_composition'),text.index('sim.reset()'))
        initialize=ast.unparse(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='initialize_fixed_cr12_state'))
        self.assertNotIn('write_root',initialize)
        for bad_mass in (False, True):
            with self.subTest(native_setup_parameter_failure=bad_mass):
                fx=CarrierFixture();calls=[]
                if bad_mass:
                    fx.carrier_view.get_masses=lambda:np.array([[2.]],dtype=np.float32)
                shared=SimpleNamespace(initialize_kinematic_bodies=lambda:calls.append('initialize'),
                    create_rigid_body_view=lambda path:fx.carrier_view)
                recorder=SimpleNamespace(result={})
                scene=dict(carrier_profile=carrier.PROFILE_NAME, after_reset=fx.clock(),
                    carrier_topology={'source':'EXPLICIT_CPU_COMPOSITION_DOUBLE'},info=fx.info,
                    sim=SimpleNamespace(current_time_step_index=fx.tick,current_time=fx.time),
                    robot=SimpleNamespace(_physics_sim_view=shared,device='cpu'),recorder=recorder)
                if bad_mass:
                    with self.assertRaises(pc.PoseCheckError):carrier.initialize_carrier_view(scene)
                else:
                    carrier.initialize_carrier_view(scene)
                self.assertEqual(calls,['initialize'])
                actual=recorder.result['carrier_native_setup']
                self.assertEqual(actual['parameter_readback']['mass_kg'],2. if bad_mass else 1.)
                self.assertEqual(set(actual['partial_raw_read']['getters']),{'get_masses','get_coms','get_inertias'})
                self.assertEqual(recorder.result['carrier_initialization']['before_clock'],recorder.result['carrier_initialization']['after_clock'])
                with self.assertRaises(pc.PoseCheckError):carrier.initialize_carrier_view(scene)


if __name__=='__main__':unittest.main()

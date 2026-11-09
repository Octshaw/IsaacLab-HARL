"""Bounded CPU transport wiring, with original math and explicitly fake physics.

The fake plant supplies analytical native-shaped state. It is not a dynamics
model or evidence about PhysX, CUDA, a physical camera, or real transportation.
No production guard is monkeypatched; original controller/contact/native/FK
and the new runtime composition are exercised on these declared doubles.
"""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
import test_cr12_mobile_native as native_fixture
import test_cr12_contact_runtime as contact_fixture

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_pose_control as pc
import _cr12_mobile_base_profile as mobile
import _cr12_transport_envelope_runtime as runtime
import _cr12_transport_envelope_hold_profile as hold_profile
from _cr12_transport_envelope import load_cr12_geometry
from _cr12_runtime_support import Recorder,_check_geometry,_check_contacts,DriveCheckError


class QuietRecorder(Recorder):
    def emit(self,*args,**kwargs):pass
    def save(self):pass


class FakeSim:
    def __init__(self,plant):
        self.plant=plant
        self.steps=self.renders=0
        self.current_time_step_index,self.current_time=plant.clock()
        self.physics_sim_view=SimpleNamespace(is_valid=True,check=lambda:True)
        self.step_callback=None
        self.capture=None
    def is_playing(self):return True
    def step(self,render=False):
        assert render is False
        self.steps+=1
        if self.step_callback is not None:self.step_callback(self.steps,self.plant)
        self.plant.step(root=self.plant.root)
        self.current_time_step_index,self.current_time=self.plant.clock()
    def render(self):self.renders+=1


class FakeCapture:
    """Only a disabled, owned CPU Camera protocol; no physical device claim."""
    def __init__(self):self.requests=0;self.camera=object()
    def device_identity(self):return {'cpu_fake_camera_identity':id(self)}
    def assert_off(self,*args):
        assert self.requests==0
        return {'updates_enabled':False,'source':'explicit_cpu_disabled_readback'}
    def read_updates_enabled(self):return False
    def summary(self):
        return dict(initialized=True,request=None,request_count=0,
            unique_product_event_count=0,product_event_count=0,errors=[],
            lifecycle=dict(begin_calls=0,request_resume_calls=0),
            device_identity=self.device_identity(),device_identity_valid=True,released=False,
            retained_snapshot_state={'raw_copy_present':False})
    def peek_retained_snapshot(self):return {'errors':[],'raw_copy_present':False}


def fake_camera_pose_reader(camera,actual_link_pose,config,*,clock,phase,**kwargs):
    return dict(position_error_m=0.,orientation_error_rad=0.,physics_clock=list(clock),
        phase=phase,source='explicit CPU analytic camera double; not Fabric/native evidence',
        expected_native_link_composition=np.asarray(actual_link_pose).tolist(),pass_=True)


class FakeSession:
    """Dispatcher double; real propose/commit, contact guard and geometry math."""
    def __init__(self,args,app,recorder,resources,expected,*,scene,initial,integration,**kwargs):
        self.args,self.recorder,self.scene=args,recorder,scene
        self.sim,self.robot,self.model=scene['sim'],scene['robot'],scene['plant'].model
        self.plant=scene['plant'];self.info=scene['info'];self.initial=initial
        self.baseline=initial['baseline'];self.index=0
        self.q,self.dq=self.plant.q.astype(np.float32),self.plant.dq.astype(np.float32)
        self.poses=self.model.forward(self.q,self.plant.root)
        self.initial_root=self.plant.root.copy()
        self.controller_ref=pc.CommandIntegrator(np.zeros(6))
        self.controller=object()
        self.submitted_q=self.controller_ref.previous.tolist();self.submitted_dq=[0.]*6
        self.actual_scanner=pc.scanner_from_ee(self.poses['link_6'])
        self.target=SimpleNamespace(target=self.actual_scanner.copy())
        self.mobile_control=None;self.failure=None;self.aborted=False
        self.submissions=0;self.goal_id=None;self.stage='ready';self.sample={}
        self.stats=dict(submitted_target_checks=0,sanity_checks=0,render_calls=0,
            guard_pass_counts={k:0 for k in ('clock','joint','contact','geometry','frame','render_clock')})
        self.counts=self.stats['guard_pass_counts'];recorder.result['pose_summary']=self.stats
        self.contacts,self.contact_sensor=contact_fixture.prepared()
        self.config=SimpleNamespace(CONTACT_OFFSET=.002)
        self.state=self._snapshot()
    def _snapshot(self):
        return dict(step=self.index,physics_time_s=self.baseline[1]+self.index*pc.DT,
            controlled_time_s=self.index*pc.DT,q=self.q.copy(),dq=self.dq.copy(),
            q_cmd=list(self.submitted_q),dq_cmd=list(self.submitted_dq),
            poses={k:v.copy() for k,v in self.poses.items()},scanner=self.actual_scanner.copy(),
            target=self.target.target.copy(),render_count=self.stats['render_calls'],
            pose_reached=False,goal_id=None,local_step=self.index,local_time_s=self.index*pc.DT)
    def current_state(self):return copy.deepcopy(self.state)
    def submit_goal(self,*args,**kwargs):
        self.submissions+=1
        raise AssertionError('Stationary diagnostic may never start Scanner')
    def prepare_tick(self):
        if self.stage!='ready':raise DriveCheckError('fixture_protocol','not ready')
        self.mobile_control.prepare_tick()
        self.proposal=self.controller_ref.propose(self.q,self.dq,self.mobile_control.transport_q)
        for _,poses in self.model.sanity_samples(self.q,self.proposal.q,self.poses['agv']):
            _check_geometry(self.info['colliders'],poses,.002);self.stats['sanity_checks']+=1
        self.stage='prepared';return self.proposal
    def submit_prepared(self,proposal):
        assert self.stage=='prepared' and proposal is self.proposal
        self.submitted_q=proposal.q.tolist();self.submitted_dq=proposal.dq.tolist()
        self.robot.target_pairs.append((list(self.submitted_q),list(self.submitted_dq)))
        self.controller_ref.commit(proposal,self.submitted_q,self.submitted_dq)
        self.stats['submitted_target_checks']+=1
        self.mobile_control.submit_root();self.stage='submitted'
    def _guard(self,name,operation):
        try:value=operation()
        except BaseException:
            self.sample['guard_'+name]='FAIL';raise
        self.sample['guard_'+name]='PASS';self.counts[name]+=1;return value
    def observe_physics(self,before,after):
        assert self.stage=='submitted'
        self.recorder.result['completed_physics_steps']=self.sim.steps
        self.sample={('guard_'+k):'NOT_RUN' for k in self.counts}
        self.sample.update(step=self.sim.steps,physics_time_s=after[1])
        self._guard('clock',lambda: self._clock_check(before,after))
        self.q,self.dq=self.plant.q.astype(np.float32),self.plant.dq.astype(np.float32)
        self.sample.update(q=self.q.copy(),dq=self.dq.copy())
        self._guard('joint',lambda:self.controller_ref.check_actual(self.q,self.dq))
        self.force=self._guard('contact',lambda:_check_contacts(self.contacts,pc.DT,
            context={'global_physics_step':self.sim.steps,'phase':'explicit_cpu_hold'}))
        self.poses=self.model.forward(self.q,self.plant.root)
        self.actual_scanner=pc.scanner_from_ee(self.poses['link_6'])
        self.mobile_control.observe_physics()
        self.minimum_z=self._guard('geometry',lambda:_check_geometry(self.info['colliders'],self.poses,.002))
        self._guard('frame',lambda:self.mobile_control.frame_guard(self.poses['agv']))
        self.render_due=self.sim.steps%2==0;self.stage='observed'
        return dict(step=self.sim.steps,physics_time_s=after[1],controlled_time_s=self.sim.steps*pc.DT,
            q=self.q.copy(),dq=self.dq.copy(),poses=self.poses,scanner=self.actual_scanner,
            link_6=self.poses['link_6'],native_dq_rad_s=self.dq.tolist())
    @staticmethod
    def _clock_check(before,after):
        if after[0]!=before[0]+1 or abs(after[1]-before[1]-pc.DT)>1e-7:
            raise DriveCheckError('clock','fake dispatcher clock mismatch')
    def finish_tick(self,rendered):
        assert self.stage=='observed' and rendered==self.render_due
        self._guard('render_clock',lambda:None)
        self.stats['render_calls']+=int(rendered);self.index=self.sim.steps
        self.state=self._snapshot();self.state.update(rendered=rendered,sample=copy.deepcopy(self.sample))
        self.stage='ready';return self.current_state()
    def abort(self,exc):
        self.aborted=True;self.stage='failed'
        if self.failure is None:self.failure=exc


class RuntimeFixture:
    def __init__(self,directory,*,q=None,root=None,bind=True,make_control=True):
        self.plant=native_fixture.Fixture()
        self.plant.q=np.asarray([0,0,0,0,.0025,0] if q is None else q,dtype=np.float64)
        if root is not None:self.plant.root=np.asarray(root).copy()
        self.plant.state(self.plant.root,np.zeros(6))
        self.sim=FakeSim(self.plant);self.recorder=QuietRecorder()
        self.capture=FakeCapture();self.geometry=load_cr12_geometry()
        colliders=[dict(body=p.body,path=f'/World/CR12/{p.body}/collisions/{p.name}',
            local_bbox_min=p.lower,local_bbox_max=p.upper) for p in self.geometry.collision_parts]
        self.plant.info['colliders']=colliders
        self.plant.robot._root_physx_view=self.plant.robot.root_physx_view
        self.plant.robot.root_physx_view.check=lambda:True
        self.plant.robot.target_pairs=[]
        self.plant.robot.device='cpu'
        self.plant.robot._physics_sim_view=SimpleNamespace(update_articulations_kinematic=self.plant.sync)
        self.scene=dict(sim=self.sim,robot=self.plant.robot,info=self.plant.info,plant=self.plant,
            mobile_physics_in_progress=False)
        self.initial=dict(baseline=self.plant.clock(),initial_root=self.plant.root.copy())
        self.args=SimpleNamespace(output_dir=Path(directory),device='cpu')
        self.recorder.result.update(initialization={'reset_calls':1,'baseline_clock':list(self.plant.clock()),
            'before_reset_clock':[0,0.]},physx_readback={'source':'explicit_cpu_analytical_native_double'})
        self.session=FakeSession(self.args,None,self.recorder,{}, {},scene=self.scene,
            initial=self.initial,integration=True)
        self.context=SimpleNamespace(session=self.session,scene=self.scene,capture=self.capture,
            recorder=self.recorder,requests_started=0,
            run={'initial_camera':{'source':'explicit_CPU_fake'},'mount_aggregate':
                {'count':0,'maximum_position_error_m':0.,'maximum_orientation_error_rad':0.},
                'mobile_camera_config':SimpleNamespace(t_ec=np.eye(4))})
        if not make_control:return
        self.control=runtime.EnvelopeHoldControl(self.context,mobile.profile_manifest(),
            hold_profile.profile_manifest(),provider=self.plant.provider(),camera_pose_reader=fake_camera_pose_reader)
        self.session.mobile_control=self.control
        self.binding=SimpleNamespace(robot_id=0,task_id=0,goal_id='cpu_goal',capture_id='cpu_capture',
            summary=lambda:dict(robot_id=0,task_id=0,goal_id='cpu_goal',kind='explicit_cpu_binding'))
        if bind:self.control.begin(self.binding,self.control.plan.world_goal)
    def step(self):
        s=self.session
        try:
            s.submit_prepared(s.prepare_tick());before=self.plant.clock();self.sim.step(False)
            s.observe_physics(before,self.plant.clock())
            if s.render_due:self.sim.render()
            tick=s.finish_tick(s.render_due);self.control.after_tick(tick)
            return tick
        except BaseException as exc:
            s.abort(exc);self.control.abort(exc);raise


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def fixture(self,**kwargs):return RuntimeFixture(self.temp.name,**kwargs)

    def test_nonzero_actual_one_freeze_original_first_proposal_and_generation(self):
        f=self.fixture();s,c=f.session,f.control
        self.assertGreater(float(np.max(np.abs(s.q))),np.deg2rad(.1))
        original_ref=c.transport_q.copy();previous=s.controller_ref.previous.copy()
        integrator=s.controller_ref;anchor=integrator.initial_q.copy()
        f.step()
        np.testing.assert_array_equal(s.submitted_q,previous)
        np.testing.assert_array_equal(s.submitted_dq,np.zeros(6))
        self.assertIs(s.controller_ref,integrator);self.assertEqual(integrator.generation,1)
        np.testing.assert_array_equal(integrator.initial_q,anchor)
        f.plant.q[4]+=.0001;f.step()
        np.testing.assert_array_equal(c.transport_q,original_ref)
        returned=c.transport_q;returned[4]+=1.
        np.testing.assert_array_equal(c.transport_q,original_ref)
        self.assertEqual(integrator.generation,2)
        self.assertEqual(len(f.plant.robot.target_pairs),2)
        with self.assertRaises(Exception):c.begin(f.binding,c.plan.world_goal)

    def test_no_legacy_zero_gate_and_no_root_or_scanner_work_for_120_ticks(self):
        f=self.fixture()
        for _ in range(120):f.step()
        self.assertTrue(f.control.window_complete);self.assertFalse(f.control.ready_for_arm)
        self.assertEqual(f.plant.robot.writes,0)
        self.assertEqual(f.control.writer.write_calls,0)
        self.assertEqual(f.control.writer.hold_observations,120)
        self.assertEqual(f.session.controller_ref.generation,120)
        self.assertEqual(f.session.submissions,0)
        self.assertEqual(f.sim.steps,120);self.assertEqual(f.plant.tick,122)
        self.assertEqual(f.capture.summary()['request_count'],0)
        self.assertEqual(len([r for r in f.control.raw_path.read_text().splitlines() if r]),120)
        with self.assertRaises(Exception):f.step()
        self.assertEqual(f.sim.steps,120)

    def test_postphysics_actual_speed_failure_stops_before_mobile_native(self):
        f=self.fixture();f.sim.step_callback=lambda tick,p:setattr(p,'dq',np.full(6,.251))
        with self.assertRaises(pc.PoseCheckError):f.step()
        self.assertEqual(f.sim.steps,1);self.assertEqual(f.session.sample['guard_joint'],'FAIL')
        self.assertEqual(f.control.writer.observations,0)
        self.assertEqual(f.session.sample['guard_contact'],'NOT_RUN')
        self.assertTrue(f.session.aborted)

    def test_original_contact_failure_not_hidden_by_containment(self):
        f=self.fixture();f.session.contact_sensor.matrix.array[0,0,0,0]=.10001
        with self.assertRaises(DriveCheckError) as caught:f.step()
        self.assertEqual(caught.exception.category,'forbidden_contact')
        self.assertEqual(f.sim.steps,1);self.assertEqual(f.session.sample['guard_contact'],'FAIL')
        self.assertEqual(f.session.sample['guard_geometry'],'NOT_RUN')
        self.assertEqual(f.control.writer.observations,0)
        rows=[json.loads(v) for v in f.control.raw_path.read_text().splitlines()]
        self.assertEqual(rows[-1]['business_step'],1)
        self.assertFalse(rows[-1]['fully_guarded'])

    def test_original_control_trust_and_command_limits_remain_independent(self):
        for q in ([.09,0,0,0,0,0],[0,0,0,0,np.pi/2,0]):
            with self.subTest(q=q),tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(Exception):RuntimeFixture(directory,q=q)

    def test_stale_native_clock_refuses_pre_step_without_writes(self):
        f=self.fixture();f.plant.tick+=1;f.plant.time+=pc.DT
        f.sim.current_time_step_index,f.sim.current_time=f.plant.clock()
        with self.assertRaises(Exception):f.session.prepare_tick()
        self.assertEqual(f.sim.steps,0);self.assertEqual(f.session.controller_ref.generation,0)
        self.assertEqual(f.plant.robot.target_pairs,[])

    def test_original_ground_guard_not_hidden_by_body_fixed_envelope(self):
        low=native_fixture.root_pose();low[2,3]=-1.2
        with self.assertRaises(Exception):self.fixture(root=low)

    def test_contained_actual_without_one_step_reserve_refuses_binding(self):
        # Analytically chosen shoulder angle moves the tall scanner proxy
        # toward +B.x while retaining the 20 mm static inner margin.
        f=self.fixture(q=[0,.060,0,0,0,0],bind=False)
        self.assertTrue(f.control.initial_envelope['contained'])
        with self.assertRaises(DriveCheckError) as caught:
            f.control.begin(f.binding,f.control.plan.world_goal)
        self.assertEqual(caught.exception.category,'envelope_pre_step')
        self.assertIs(f.control.binding,f.binding)
        self.assertEqual(f.control.q_ref_freezes,0)
        self.assertEqual(f.sim.steps,0);self.assertEqual(f.plant.robot.target_pairs,[])

    def test_postphysics_full_actual_envelope_not_frozen_reference(self):
        f=self.fixture();reference=f.control.transport_q.copy()
        # Deliberately discontinuous CPU state: not a simulated dynamics claim.
        f.sim.step_callback=lambda tick,p:setattr(p,'q',np.full(6,.085))
        with self.assertRaises(Exception) as caught:f.step()
        self.assertEqual(f.sim.steps,1)
        np.testing.assert_array_equal(f.control.transport_q,reference)
        self.assertEqual(f.session.sample['guard_joint'],'PASS')
        self.assertIn(getattr(caught.exception,'category',''),('envelope_containment','geometry_guard'))

    def test_cached_geometry_interval_binds_current_q_root_and_source(self):
        from _cr12_transport_envelope_interval import CachedEnvelopeGeometry
        f=self.fixture();g=f.control.geometry;q=f.session.q;root=f.plant.root
        current=g.check(q,root);interval=g.interval(q,root,current)
        self.assertEqual((interval['forbidden_pairs'],interval['exempt_pairs']),(32,13))
        self.assertFalse(interval['old_zero_neighbourhood_certificate_used'])
        self.assertFalse(interval['intersample_dynamics_proved'])
        for fault in ('q','root','source','margin'):
            old=copy.deepcopy(current)
            if fault=='q':old['q_rad'][0]+=.001
            elif fault=='root':old['root_pose_matrix'][0][3]+=.001
            elif fault=='source':old['geometry_snapshot_sha256']='0'*64
            else:old['parts_bounds_B'][3]['remaining_lower_m'][0]+=1.
            with self.subTest(fault=fault):
                if fault=='margin':
                    # current is diagnostic only: cached FK is recomputed.
                    self.assertEqual(g.interval(q,root,old),interval)
                else:
                    with self.assertRaises(Exception):g.interval(q,root,old)

    def test_original_self_guard_refuses_real_mesh_bad_relative_pose(self):
        f=self.fixture();poses=f.session.model.forward(f.session.q,f.plant.root)
        # Corrupt just the measured relative transform: full real collision
        # set and original nonadjacent-pair exemptions remain unchanged.
        poses['link_6']=poses['link_3'].copy()
        with self.assertRaises(DriveCheckError) as caught:
            _check_geometry(f.session.info['colliders'],poses,.002)
        self.assertEqual(caught.exception.category,'geometry_guard')

    def test_old_default_zero_gate_and_executor_contact_order_preserved(self):
        import _cr12_mobile_base as old
        plan=old.MobileBasePlan(native_fixture.Fixture().model)
        with self.assertRaises(Exception):plan.validate_tracking(native_fixture.root_pose(),0,[0,0,0,0,.0025,0])
        source=(ROOT/'scripts/environments/_cr12_scan_executor.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        methods={n.name:n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef)}
        observe=ast.get_source_segment(source,methods['observe_physics'])
        self.assertLess(observe.index("'contact'"),observe.index('self.mobile_control.observe_physics()'))
        self.assertLess(observe.index('self.mobile_control.observe_physics()'),observe.index("'geometry'"))
        self.assertIn('self.controller_ref.propose(self.q, self.dq, self.q_ik)',
            ast.get_source_segment(source,methods['prepare_tick']))
        self.assertIn('self.mobile_control = None',ast.get_source_segment(source,methods['__init__']))


if __name__=='__main__':unittest.main()

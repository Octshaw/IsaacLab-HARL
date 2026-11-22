"""Formal shared Camera/FSM/authority chain; plant, frames and time SYNTHETIC."""
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
import copy
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import test_cr12_multi_robot_bridge as old
from _cr12_shared_task_scenario import load_scenario
from _cr12_native_time import NATIVE_DT
from _cr12_mobile_base import se2_pose


class SharedCameraFixture(old.TeamFixture):
    """Original device test doubles; actual mobile owner, FSM and authority."""
    def __init__(self,*,on_binding=None,proposal_method='nearest',solver_seed=None,
                 initialize_camera=True,build_bridge=True,scenario=None,nearest_reward_path=None):
        self.scenario=load_scenario() if scenario is None else scenario
        self.model=old.pc.KinematicModel.from_derived_urdf(ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf')
        self.stream=old.camera_q.Stream();self.products={};self.targets={};self.runtimes={}
        for robot in (0,1):
            runtime=old.camera_q.runtime_fixture();runtime.pixels=np.zeros((480,640,4),np.uint8)
            runtime.stream=self.stream
            runtime.context=SimpleNamespace(get_rendering_event_stream=lambda:self.stream,get_stage_id=lambda:7)
            runtime.product_path_for_name=lambda name:'/Render/'+name
            runtime.prim_exists=lambda path:path in self.products
            runtime.product_camera_targets=lambda path:self.targets.get(path,[])
            runtime.product.path=runtime.product_path_for_name(f'CR12_R{robot}_Capture')
            original=runtime.create_product
            def create(path,resolution,force_new,name,original=original):
                product=original(path,resolution,force_new,name)
                self.products[product.path]=product;self.targets[product.path]=[path];return product
            runtime.create_product=create;self.runtimes[robot]=runtime
        self.events=[];self.sample_cache={};self.proof_visits=[]
        self.team=old.CM.MultiRobotCameraTeam.prepare({r:old.fixed.paths(r)['camera'] for r in (0,1)},
            context_providers={r:lambda r=r:dict(robot_id=r,evidence='SYNTHETIC_NATIVE_IMAGE_BOUNDARY') for r in (0,1)},
            runtimes=self.runtimes,scenario=self.scenario,
            emit=lambda event,**payload:self.events.append((event,payload)))
        if initialize_camera:self.team.initialize_off()
        self.frame,self.source,self.wall,self.outer=100,Fraction(5),0.,0
        self.bridge=None
        if not build_bridge:return
        def bind(robot,binding,proof):
            self.proof_visits.append((robot,binding,proof))
            if on_binding is not None:on_binding(robot,binding,proof)
        reach=float(sum(np.linalg.norm(v) for v in self.model.origins)+np.linalg.norm(old.pc.scanner_from_ee(np.eye(4))[:3,3]))
        self.bridge=old.B.MultiRobotLifecycleBridge(run_instance_id='SYNTHETIC_SHARED_PRODUCTION_REQUESTS',
            problem_provider=self.scenario.assignment_problem,camera_team=self.team,on_new_binding=bind,
            camera_config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.),arm_reach_m=reach,
            scenario=self.scenario,proposal_method=proposal_method,solver_seed=solver_seed,
            nearest_reward_path=nearest_reward_path,
            emit=lambda event,**payload:self.events.append((event,payload)))

    def close(self):
        if self.bridge is None:self.team.release()
        else:super().close()

    def samples(self,step):
        if step in self.sample_cache:return self.sample_cache[step]
        result=[]
        for r in (0,1):
            # Explicit synthetic stationary actuals. This is not a transport test.
            base=se2_pose(*self.scenario.initial_station(r))
            poses=self.model.forward(np.zeros(6),base)
            result.append(dict(clock=[step,step*NATIVE_DT],source='independent_native_getters',
                evidence='SYNTHETIC_NATIVE_SAMPLE',body_poses=poses,
                carrier=dict(identity=dict(prim_paths=[old.fixed.paths(r)['carrier']])),
                identity=dict(root_paths=[old.fixed.paths(r)['articulation']],
                    carrier_paths=[old.fixed.paths(r)['carrier']],source='SYNTHETIC_NATIVE_SAMPLE')))
        self.sample_cache[step]=result;self.events.append(('m2_source_boundary',dict(samples=result)))
        return result

    def facts(self,step):
        return {r:dict(source_valid=True,budget_ready=True,pending_clear=True,motion_ready=True,
            hold_verified=True,boundary=dict(physics_step=step,physics_time=step*NATIVE_DT,
                source_ref=f'SYNTHETIC_{r}_{step}')) for r in (0,1)}

    def begin(self):
        step=1 if self.bridge._last_step is None else self.bridge._last_step
        value=self.bridge.begin_block(self.samples(step),self.facts(step))
        if self.bridge._origin is None:self.bridge.set_business_origin(3,3*NATIVE_DT)
        return value

    def intervals(self,count=12):
        for _ in range(count):
            step=self.bridge._last_step+1
            self.bridge.observe_interval(step,step*NATIVE_DT,{r:dict(physics_step=step,
                robot_id=r,source_ref=f'SYNTHETIC_{r}_{step}') for r in (0,1)})

    def complete_uneven(self):
        self.begin();self.start_capture((0,1));self.data_off((1,));self.intervals();self.finish((1,))
        self.begin();self.start_capture((1,));self.data_off((1,));self.intervals();self.finish((1,))
        self.begin();self.start_capture((1,));self.data_off((0,1));self.intervals();self.finish((0,1))
        return self


class SharedCameraRequestTests(unittest.TestCase):
    def fixture(self,**kwargs):
        f=SharedCameraFixture(**kwargs);self.addCleanup(f.close);return f

    def test_production_three_request_custody_guard_and_canonical_uneven_chain(self):
        f=self.fixture();devices={r:o.device_identity() for r,o in f.team.owners.items()}
        first=f.begin();self.assertEqual(first['solver_proposal'],[[1,2]])
        peer=f.bridge.adapter.binding_for(0)
        f.start_capture((0,1));f.data_off((1,));f.intervals();f.finish((1,))
        archive0=f.team.owners[1].retired_captures()[0]
        f.begin();self.assertIs(f.bridge.adapter.binding_for(0),peer)
        self.assertEqual(f.team.requests[0].state,'WAITING_DATA')
        f.start_capture((1,));f.data_off((1,));f.intervals();f.finish((1,))
        f.begin();self.assertEqual(f.bridge.adapter.binding_for(1).task_id,0)
        self.assertEqual(f.team.ids[1]['request_ordinal'],2)
        f.start_capture((1,));f.data_off((0,1));f.intervals();last=f.finish((0,1))
        self.assertTrue(last['terminal']);self.assertTrue(f.bridge.finished)
        self.assertEqual(f.bridge.counts['completion_count'],4)
        self.assertEqual(f.bridge.counts['terminal_ack_count'],1)
        self.assertEqual(f.bridge.counts['adapter_retire_count'],4)
        self.assertEqual(len(f.team.archives),4)
        self.assertEqual([sum(a['robot_id']==r for a in f.team.archives) for r in (0,1)],[1,3])
        owner=f.team.owners[1];archives=owner.retired_captures();reuse=owner.request_reuse_state()
        self.assertEqual([a.generation for a in archives],[0,1,2]);self.assertIs(archives[0],archive0)
        self.assertEqual(len({id(a.rgba) for a in archives}),3)
        self.assertEqual([row['generation'] for row in reuse['bindings']],[0,1,2])
        self.assertTrue(all(b['evidence_revision']<a['evidence_revision'] for b,a in zip(reuse['bindings'],reuse['bindings'][1:])))
        for r,o in f.team.owners.items():self.assertEqual(o.device_identity(),devices[r])
        with self.assertRaises(Exception):f.team.preclaim(1,2,boundary={},hold_verified=True)
        with self.assertRaises(ValueError):archive0.rgba.setflags(write=True)
        f.team.release();self.assertEqual(owner.summary()['lifecycle']['release_effective_count'],1)
        self.evidence=dict(label='CPU_CANONICAL_AND_FORMAL_MOBILE_SOFTWARE_SYNTHETIC_PHYSICS_FRAMES',
            completions=4,distribution=[1,3],requests=[a['ids'] for a in f.team.archives],
            bound_generations=[0,1,2],same_devices=True,held_custodies=3,
            owner_guard=owner.completion_evidence_state(),owner_lifecycle=owner.summary()['lifecycle'])

    def test_two_each_and_long_idle_peer_final_terminal(self):
        f=self.fixture();f.begin();f.start_capture((0,1));f.data_off((0,));f.intervals();f.finish((0,))
        f.begin();self.assertEqual(f.bridge.adapter.binding_for(0).task_id,0)
        f.start_capture((0,));f.data_off((0,));f.intervals();f.finish((0,))
        f.begin();f.bridge.require_idle(0)
        # Only business/FSM time is synthetic; no extra authority claims.
        for _ in range(3):f.intervals();f.finish();f.begin();f.bridge.require_idle(0)
        f.data_off((1,));f.intervals();f.finish((1,));f.begin()
        f.start_capture((1,));f.data_off((1,));f.intervals();f.finish((1,))
        self.assertTrue(f.bridge.finished)
        self.assertEqual([sum(a['robot_id']==r for a in f.team.archives) for r in (0,1)],[2,2])
        self.assertEqual(f.bridge.counts['completion_count'],4)
        self.assertEqual(len(f.team.owners[0].retired_captures()),2)

    def test_third_preclaim_prior_receipt_stale_proof_callback_sticky_and_old_ingress_rejected(self):
        f=self.fixture();f.begin();f.start_capture((0,1));f.data_off((1,));f.intervals();f.finish((1,))
        f.begin();f.start_capture((1,));f.data_off((1,));f.intervals();f.finish((1,))
        o=f.team.owners[1];receipt=f.team.deliveries[1];custody=f.team.custodies[1]
        boundary={'physics_step':f.bridge._last_step};candidate={'task_id':0}
        for bad in (None,object()):
            with self.subTest(kind='wrong_receipt'),self.assertRaises(Exception):
                o.preclaim_readiness(hold_verified=True,boundary=boundary,candidate_task=candidate,previous_receipt=bad,previous_custody=custody)
        with o._evidence_activity_scope(callback=True):
            with self.assertRaises(Exception):o.preclaim_readiness(hold_verified=True,boundary=boundary,candidate_task=candidate,previous_receipt=receipt,previous_custody=custody)
        old=o._last_ingress
        proof=o.preclaim_readiness(hold_verified=True,boundary=boundary,candidate_task=candidate,previous_receipt=receipt,previous_custody=custody)
        o.assert_off('SYNTHETIC intervening observation')
        with self.assertRaises(Exception):o.validate_preclaim_readiness(proof,boundary=boundary,candidate_task=candidate)
        f.begin();f.start_capture((1,))
        with self.assertRaises(Exception):o.recheck_ingress_envelope(old)
        # Late data has its original source window; it is never relabelled as request 2.
        f.frame+=1;f.stream.emit(old_camera_event(o.product_path,f.frame,Fraction(5)))
        self.assertTrue(o.peek_retained_snapshot()['errors'])
        self.assertEqual(len(o.retired_captures()),2)
        with self.assertRaises(Exception):o.eligible_to_retire(f.team.ids[1],hold_verified=True)

    def test_old_mode_rejects_three_and_shared_r0_quota_cannot_be_three(self):
        for kwargs in (dict(),dict(mobile_scenario=load_scenario(),mobile_robot_id=0)):
            with self.subTest(shared=bool(kwargs)),self.assertRaises(ValueError):
                old.CM.OwnedCameraCapture.prepare('/World/camera',runtime=old.camera_q.runtime_fixture(),
                    max_requests=3,integration_mode=True,mobile_request_limit=3,
                    track_global_render_opportunities=True,completion_evidence_guard_enabled=True,**kwargs)


def old_camera_event(product,frame,source):return old.camera_q.event(product,frame,source)


if __name__=='__main__':unittest.main(verbosity=2)

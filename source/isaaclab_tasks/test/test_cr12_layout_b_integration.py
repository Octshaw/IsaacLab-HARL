"""Layout-B production contracts; synthetic device/physics inputs, no Native App."""
import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import test_cr12_shared_requests_camera as old
from _cr12_layout_b_scenario import load_scenario,LayoutBScenario
from _cr12_shared_task_scenario import scenario_from_identity
from _cr12_multi_robot_fixture import paths
from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge
from _cr12_multi_robot_camera import MultiRobotCameraTeam
from _cr12_mobile_base import se2_pose
from _cr12_native_time import NATIVE_DT
import _cr12_task_station_planar_contract as transport

class Fixture:
    def __init__(self,*,initialize_camera=True,scenario=None,build_bridge=True):
        self.scenario=load_scenario() if scenario is None else scenario;self.events=[];self.products={};self.targets={};self.runtimes={}
        stream=old.old.camera_q.Stream()
        self.stream=stream
        for r in range(3):
            runtime=old.old.camera_q.runtime_fixture();runtime.pixels=np.zeros((480,640,4),np.uint8)
            runtime.stream=stream;runtime.context=SimpleNamespace(get_rendering_event_stream=lambda:stream,get_stage_id=lambda:7)
            runtime.product_path_for_name=lambda name:'/Render/'+name
            runtime.prim_exists=lambda path:path in self.products
            runtime.product_camera_targets=lambda path:self.targets.get(path,[])
            runtime.product.path=f'/Render/CR12_R{r}_Capture'
            original=runtime.create_product
            def create(path,resolution,force_new,name,original=original):
                product=original(path,resolution,force_new,name)
                self.products[product.path]=product;self.targets[product.path]=[path];return product
            runtime.create_product=create;self.runtimes[r]=runtime
        self.team=MultiRobotCameraTeam.prepare({r:paths(r,scenario=self.scenario)['camera'] for r in range(3)},
            context_providers={r:lambda r=r:dict(robot_id=r,evidence='SYNTHETIC') for r in range(3)},runtimes=self.runtimes,scenario=self.scenario)
        self.team.emit=lambda event,**p:self.events.append((event,p))
        if initialize_camera:self.team.initialize_off()
        self.model=old.old.pc.KinematicModel.from_derived_urdf(ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf')
        self.bridge=None
        if not build_bridge:return
        self.bridge=MultiRobotLifecycleBridge(run_instance_id='CPU_LAYOUT_B_SYNTHETIC',
            problem_provider=self.scenario.assignment_problem,camera_team=self.team,on_new_binding=lambda *a:None,
            camera_config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.),arm_reach_m=3.,scenario=self.scenario,
            emit=lambda event,**p:self.events.append((event,p)))

    def close(self):self.team.release()

    def samples(self,step):
        rows=[]
        for r in range(3):
            p=paths(r,scenario=self.scenario);base=se2_pose(*self.scenario.initial_station(r))
            rows.append(dict(clock=[step,step*NATIVE_DT],source='independent_native_getters',evidence='SYNTHETIC',
                body_poses=self.model.forward(np.zeros(6),base),identity=dict(root_paths=[p['articulation']]),
                carrier=dict(identity=dict(prim_paths=[p['carrier']]))))
        return rows

    def block(self):
        b=self.bridge;step=1 if b._last_step is None else b._last_step
        facts={r:dict(source_valid=True,budget_ready=True,pending_clear=True,motion_ready=True,hold_verified=True,
            boundary=dict(physics_step=step,physics_time=step*NATIVE_DT,source_ref=f'SYNTHETIC_{r}_{step}')) for r in range(3)}
        b.begin_block(self.samples(step),facts)
        if b._origin is None:b.set_business_origin(3,3*NATIVE_DT)
        for _ in range(12):
            step=b._last_step+1
            b.observe_interval(step,step*NATIVE_DT,{r:dict(physics_step=step,robot_id=r,source_ref=f'SYNTHETIC_{r}_{step}') for r in range(3)})
        boundaries={r:dict(physics_step=step,holding=True,native_valid=True,continuous_hold=True,joint_pending=False) for r in range(3)}
        return b.finish_block(self.samples(step),boundaries)

class LayoutBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)

    def test_identity_registration_and_tri_state_scope(self):
        s=load_scenario();self.assertEqual(scenario_from_identity(s.identity()).identity(),s.identity())
        self.assertEqual((s.robot_count,s.task_count),(3,50))
        self.assertEqual([sum(p['status']==name for p in s._document['pair_evidence']) for name in
            ('SUPPORTED_CANDIDATE','UNDETERMINED','EVIDENCED_INFEASIBLE')],[49,101,0])
        self.assertIsNone(s.fixture_manifest()['formal_static_feasibility'])
        self.assertEqual(sum(s.legal_pair(r,t) for r in range(3) for t in range(50)),3)
        from _cr12_layout_b_workpiece import geometry
        _,_,world=geometry(s)
        np.testing.assert_allclose([world.min(0),world.max(0)],s._document['workpiece']['expected_world_bounds'],atol=1e-10)
        for row in s._imaging['tasks']:
            np.testing.assert_allclose(np.array(row['execution_scanner_world'])@s._imaging['mount']['T_SC'],row['desired_camera_world'],atol=1e-12)
        self.assertEqual(len({paths(r,scenario=s)['camera'] for r in range(3)}),3)
        with self.assertRaises(ValueError):s.require_pair(0,1)
        with self.assertRaises(ValueError):s.world_goal(50)

    def test_explicit_profile_and_three_native_adapter_children(self):
        from _cr12_demo_spec import current_contract,contract_from_frozen
        from _cr12_layout_b_profile import SELECTION
        p=current_contract(SELECTION);s=p.load_scenario()
        self.assertEqual(contract_from_frozen(dict(observation_selection=SELECTION,profile=p.profile_manifest())).contract_sha256(),p.contract_sha256())
        self.assertEqual(p.backend_contract()['request_limits'],[1,1,1])
        self.assertEqual(p.protocol_manifest()['callback_limit'],28)
        self.assertEqual(p.motion_contract()['planning_policy'],s.planning_policy.manifest())
        import test_cr12_multi_robot_native as native
        from _cr12_multi_robot_native import TeamNative
        from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
        from _cr12_demo_spec import motion_for
        fs=[native.Fixture() for _ in range(3)];sim=native.CommonSim(fs);contexts=[];events=[]
        def namespaced(value,r):
            if isinstance(value,str):return value.replace('/World/CR12',paths(r,scenario=s)['robot'])
            if isinstance(value,dict):return {k:namespaced(v,r) for k,v in value.items()}
            if isinstance(value,list):return [namespaced(v,r) for v in value]
            return value
        sim.create_articulation_view=lambda path:fs[[paths(r,scenario=s)['articulation'] for r in range(3)].index(path)].art
        def contact(path,filters):
            r=next(r for r in range(3) if path.startswith(paths(r,scenario=s)['robot']))
            return native.Contact(fs[r],path,filters)
        sim.create_rigid_contact_view=contact
        for r,f in enumerate(fs):
            f.frontend=sim._frontend;f.art._frontend=f.frontend;f.carrier._frontend=f.frontend
            for name in ('prim_paths','link_paths','dof_paths'):setattr(f.art,name,namespaced(getattr(f.art,name),r))
            f.carrier.prim_paths=[paths(r,scenario=s)['carrier']];f.fx.info=namespaced(f.fx.info,r)
            f.fx.info['bodies']=copy.deepcopy(f.usd_bodies)
            f.fx.root=se2_pose(*s.initial_station(r));f.fx.carrier_pose=f.fx.root.copy()
            f.fx.state(f.fx.root,np.zeros(6));f.refresh_parameters();f.configuration.CONTACT_OFFSET=.002
            contexts.append(dict(info=f.fx.info,expected=dict(bodies=native.APPROVED_BODIES),model=f.fx.model,
                configuration=f.configuration,selected_pd=f.adapter.selected_pd,ground_path='/World/Ground/CollisionPlane',
                carrier_path=paths(r,scenario=s)['carrier']))
        obstacle='/World/Workpieces/AircraftSkinWithFrame/Mesh'
        context=dict(robots=contexts,scenario=s.identity(),workpiece=dict(collision_path=obstacle))
        team=TeamNative(context,sim,[f.carrier for f in fs],clock=lambda:(1,NATIVE_DT),guard=lambda:None,
            record=events.append,stage_identity=lambda:'SYNTHETIC',play_identity=lambda:1,scenario=s,
            adapter_factory=ArmPositioningNumpyAdapter,adapter_kwargs=dict(execution_scenario=s,motion_profile=motion_for(s.profile,scenario=s)))
        team.initialize();packet=team.capture_boundary()
        self.assertEqual(team._consumed,{0,1,2})
        self.assertEqual(len({id(a.articulation) for a in team.adapters}),3)
        self.assertEqual(len({id(a) for a in team.adapters}),3)
        for r,a in enumerate(team.adapters):
            self.assertEqual(a.sample_limit,28)
            self.assertEqual(packet['samples'][r]['identity']['root_paths'],[paths(r,scenario=s)['articulation']])
            self.assertTrue(all(obstacle in row['targets'] for row in a.contacts.values()))
        with self.assertRaises(ValueError):team.consume_sync(2)

    def test_real_route_compiler_same_yaw_short_and_stationary(self):
        s=load_scenario()
        for r,t in s._document['probe_requests']:
            for stationary in (False,True):
                station=s.station(r,t) if stationary else s.initial_station(r)
                T=se2_pose(*station);xyz,q=old.old.pc.pose_to_wxyz(T)
                packet=np.array([*xyz,*q[1:],q[0]],dtype=np.float32).astype(float)
                plan=transport.compile_trajectory(packet,T,profile=s.profile,robot_id=r,task_id=t,
                    first_route=not stationary,scenario=s,planning_policy=s.planning_policy)
                self.assertEqual(plan['delta_yaw_rad'],0.)
                self.assertLessEqual(plan['target_count'],s.first_route_cap)
                self.assertIn('<8m',plan['quantization']['domain'])
                self.assertEqual(transport.validate_plan_execution_identity(plan).identity(),s.identity())
                def endpoint(i):
                    return dict(carrier=dict(pose=plan['C'][i],link_velocity_w=np.zeros(6)),
                        body_poses=dict(agv=plan['A'][i]),body_link_velocity_w=np.zeros((7,6)),
                        root_pose=plan['A'][i],root_link_velocity_w=np.zeros(6))
                result=transport.endpoint_metrics(endpoint(0),endpoint(-1),plan)
                self.assertEqual(result['failures'],[])
                self.assertIsNone(result['points']['agv']['yaw_gain'])
        self.assertLess(s.planning_policy.planning_v_max,.1)

    def test_three_robot_authority_reward_collector_and_horizon(self):
        f=Fixture();self.addCleanup(f.team.release)
        self.assertEqual(len(f.team.isolation['identities']),3)
        f.block();last=f.block();b=f.bridge;c=b.probe_collection
        self.assertEqual((len(c.ledger.receipts),c.collector.next_slot),(2,2))
        self.assertEqual(tuple(c.ledger.receipts[-1].rewards.shape),(1,3,1))
        self.assertEqual(b.counts['completion_count'],0)
        self.assertEqual(last['outcome']['truncated'],[True])
        self.assertEqual(b.counts['logical_rebuild_count'],0)
        self.assertEqual(b.counts['terminal_ack_count'],1)
        self.assertEqual(b.scale['N'],50)
        self.assertIsNone(c.collector.records[-1].next_decision)
        with self.assertRaises(Exception):
            c.ledger.complete_transition(admission=c.admission,outcome=b.last_outcome,physics_step_after=27)
        wrong=f.samples(27);wrong[2]['identity']['root_paths']=wrong[0]['identity']['root_paths']
        with self.assertRaises(ValueError):f.scenario.assignment_problem(wrong)

if __name__=='__main__':unittest.main(verbosity=2)

"""Actual M2 constructors/math with analytical NumPy ports, never native physics."""
from __future__ import annotations
import ast
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_multi_robot_fixture as fixture
import _cr12_multi_robot_scene as scene
from _cr12_multi_robot_native import TeamNative
import _cr12_pose_control as pc
from _cr12_asset_math import BODY_NAMES,JOINT_NAMES,APPROVED_BODIES
from _cr12_native_time import NATIVE_DT
from _cr12_transport_envelope import load_cr12_geometry
from _cr12_kinematic_carrier import CarrierMotionWriter
from test_cr12_mounted_numpy_adapter import Fixture,Contact

def namespaced(value,r,scenario=None):
    if isinstance(value,str):return value.replace('/World/CR12',fixture.paths(r,scenario=scenario)['robot'])
    if isinstance(value,dict):return {k:namespaced(v,r,scenario) for k,v in value.items()}
    if isinstance(value,list):return [namespaced(v,r,scenario) for v in value]
    if isinstance(value,tuple):return tuple(namespaced(v,r,scenario) for v in value)
    return value

class CommonSim:
    def __init__(self,fixtures,scenario=None):
        self.scenario=scenario
        self.fixtures=fixtures;self._frontend=fixtures[0].frontend
        self.device_ordinal=-1;self.is_valid=True;self.sync_calls=0;self.factories=[];self.on_sync=None
    def create_articulation_view(self,path):
        self.factories.append(('articulation',path))
        return self.fixtures[[fixture.paths(r,scenario=self.scenario)['articulation'] for r in range(len(self.fixtures))].index(path)].art
    def create_rigid_contact_view(self,path,filters):
        r=next(r for r in range(len(self.fixtures)) if path.startswith(fixture.paths(r,scenario=self.scenario)['robot']))
        self.factories.append(('contact',path,list(filters)))
        view=Contact(self.fixtures[r],path,filters);self.fixtures[r].contact_views.append(view)
        return view
    def update_articulations_kinematic(self):
        self.sync_calls+=1
        if self.on_sync:self.on_sync()
        return None

class TeamFixture:
    def __init__(self,*,adapter_factory=None,adapter_kwargs=None,scenario=None):
        self.fixtures=[Fixture() for _ in range(2 if scenario is None else scenario.robot_count)];self.tick=1;self.rows=[];self.stage='SYNTHETIC_STAGE';self.play=1
        self.sim=CommonSim(self.fixtures,scenario);contexts=[];geometry=load_cr12_geometry()
        for r,f in enumerate(self.fixtures):
            f.frontend=self.sim._frontend;f.art._frontend=f.frontend;f.carrier._frontend=f.frontend
            f.art.prim_paths=namespaced(f.art.prim_paths,r,scenario)
            f.art.link_paths=namespaced(f.art.link_paths,r,scenario);f.art.dof_paths=namespaced(f.art.dof_paths,r,scenario)
            f.carrier.prim_paths=[fixture.paths(r,scenario=scenario)['carrier']]
            f.fx.info=namespaced(f.fx.info,r,scenario)
            f.fx.info['bodies']=copy.deepcopy(f.usd_bodies)
            f.fx.info['colliders']=[dict(path=fixture.paths(r,scenario=scenario)['robot']+'/'+p.body+'/collisions/'+p.name,
                body=p.body,local_bbox_min=list(p.lower),local_bbox_max=list(p.upper)) for p in geometry.collision_parts]
            if scenario is None:f.fx.root[1,3]=2.*r
            else:f.fx.root=__import__('_cr12_mobile_base').se2_pose(*scenario.initial_station(r))
            f.fx.carrier_pose=f.fx.root.copy()
            f.fx.state(f.fx.root,np.zeros(6));f.refresh_parameters()
            f.configuration.CONTACT_OFFSET=.002
            contexts.append(dict(info=f.fx.info,expected=dict(bodies=APPROVED_BODIES),model=f.fx.model,
                configuration=f.configuration,selected_pd=f.adapter.selected_pd,ground_path='/World/Ground/CollisionPlane',
                carrier_path=fixture.paths(r,scenario=scenario)['carrier'],geometry=dict(colliders=f.fx.info['colliders']),
                envelope_geometry=geometry))
        self.context=dict(robots=contexts)
        if scenario is not None:
            self.context['scenario']=scenario.identity()
            if getattr(scenario,'layout_b_workpiece',False) or getattr(scenario,'probe_only',False):
                self.context['workpiece']=dict(collision_path=scenario.fixture_manifest()['workpiece']['prim_path']+'/Mesh')
        options={} if adapter_factory is None else dict(adapter_factory=adapter_factory)
        self.team=TeamNative(self.context,self.sim,[f.carrier for f in self.fixtures],clock=self.clock,
            guard=lambda:None,record=self.rows.append,stage_identity=lambda:self.stage,
            play_identity=lambda:self.play,adapter_kwargs=adapter_kwargs,scenario=scenario,**options)
    def clock(self):return self.tick,self.tick*NATIVE_DT
    def initialize(self):self.team.initialize();return self.team.capture_boundary()
    def consume(self):return [a.provider.read() for a in self.team.adapters]
    def next(self):self.tick+=1;return self.team.capture_boundary()

class MultiRobotNativeTests(unittest.TestCase):
    def test_fixed_four_goals_and_physical_cost_from_each_actual(self):
        f=TeamFixture();packet=f.initialize();samples=packet['samples']
        problem=fixture.assignment_problem(samples)
        self.assertEqual(problem['cost_matrix'].shape,(1,2,4))
        for t in range(4):
            request=fixture.make_request(f.context['robots'][0]['model'],'CPU_ATTEMPT',t//2,t)
            np.testing.assert_array_equal(fixture.validate_request(request,f.context['robots'][0]['model']),fixture.world_goal(t))
            self.assertEqual(request['task']['world_goal_sha256'],fixture.GOAL_SHA256[t])
            altered=copy.deepcopy(request);altered['robot_id']=1-t//2
            with self.assertRaises(ValueError):fixture.validate_request(altered,f.context['robots'][0]['model'])
        np.testing.assert_array_equal(fixture.world_goal(2)[:3,3]-fixture.world_goal(0)[:3,3],[0,2,0])
        moved=copy.deepcopy(samples)
        moved[0]['body_poses']['link_6'][:3,3]+=[.01,0,0]
        second=fixture.assignment_problem(moved)
        self.assertFalse(np.array_equal(problem['cost_matrix'][0,0],second['cost_matrix'][0,0]))
        np.testing.assert_array_equal(problem['cost_matrix'][0,1],second['cost_matrix'][0,1])
        self.evidence=dict(goal_hashes=list(fixture.GOAL_SHA256),cost_source=problem['cost_source'],native_operations=0)

    def test_one_common_update_two_exact_row_zero_and_original_writer_consumption(self):
        f=TeamFixture();f.team.initialize()
        self.assertEqual(f.sim.sync_calls,0)
        packet=f.team.capture_boundary();self.assertEqual(f.sim.sync_calls,1)
        writers=[CarrierMotionWriter(a.provider) for a in f.team.adapters]
        self.assertEqual(f.sim.sync_calls,1)
        for r,(a,w) in enumerate(zip(f.team.adapters,writers)):
            self.assertIs(w.initial,packet['samples'][r])
            self.assertEqual(a.provider.identity['root_paths'],[fixture.paths(r)['articulation']])
            self.assertEqual(a.provider.mapping['arm_columns'],list(range(6,12)))
            self.assertEqual(packet['samples'][r]['common_sync']['local_instance_row'],0)
            self.assertEqual(a.provider.getter_counts['get_jacobians'],1)
        f.next();self.assertEqual(f.sim.sync_calls,2)
        self.assertEqual(f.team._consumed,{0,1});self.assertEqual(f.team.boundaries,2)
        self.evidence=dict(scene_updates=2,robot_source_rows=4,exact_child_count=[1,1],instance_rows=[0,0],
            native_contact_sensor_count=16,peer_directed_filters=128,native_operations=0)

    def test_receipt_duplicate_missing_and_clock_stage_play_rejection(self):
        f=TeamFixture();f.team.initialize()
        with self.assertRaises(ValueError):f.team.consume_sync(0)
        f.team.capture_boundary()
        with self.assertRaises(ValueError):f.team.consume_sync(0)
        with self.assertRaises(ValueError):f.team.capture_boundary()
        f.consume()
        for mode in ('stage','play','double_clock','time'):
            with self.subTest(mode=mode):
                g=TeamFixture();g.initialize();g.consume()
                if mode=='stage':g.stage='OTHER'
                elif mode=='play':g.play=2
                elif mode=='double_clock':g.tick+=2
                else:g.team.clock=lambda:(2,NATIVE_DT)
                with self.assertRaises(ValueError):g.team.capture_boundary()
                self.assertEqual(g.sim.sync_calls,1)

    def test_wrong_view_joint_carrier_and_com_rejected_by_actual_constructor_path(self):
        for mode in ('wrong_view_row0','joint_name','jacobian_columns','carrier','com'):
            with self.subTest(mode=mode):
                f=TeamFixture()
                if mode=='wrong_view_row0':f.fixtures[1].art.prim_paths=[fixture.paths(0)['articulation']]
                elif mode=='joint_name':f.fixtures[1].art.shared_metatype.dof_names[0]='wrong'
                elif mode=='jacobian_columns':f.fixtures[1].art.values['get_jacobians']=np.zeros((1,7,6,6),np.float32)
                elif mode=='carrier':f.fixtures[1].carrier.prim_paths=[fixture.paths(0)['carrier']]
                else:f.fixtures[1].art.values['get_coms'][0,0,0]+=.1
                with self.assertRaises((ValueError,RuntimeError,pc.PoseCheckError)):
                    f.initialize()

    def test_peer_filter_body_mapping_and_force_rejection(self):
        f=TeamFixture();f.initialize()
        for r,a in enumerate(f.team.adapters):
            peer=fixture.paths(1-r)
            expected={*(peer['robot']+'/'+n for n in BODY_NAMES),peer['carrier']}
            for name,row in a.contacts.items():
                self.assertTrue(expected.issubset(row['targets']))
                self.assertNotIn(row['path'],row['targets'])
                if name=='agv':self.assertNotIn('/World/Ground/CollisionPlane',row['targets'])
        f.consume();a=f.team.adapters[1];view=a.contacts['carrier']['view']
        view.forces[0,view.filter_paths.index(fixture.paths(0)['carrier']),0]=.2
        with self.assertRaises(RuntimeError):f.next()
        self.assertEqual(f.team._consumed,{0,1})
        self.assertIsNotNone(f.team.adapters[0].provider._captured_sample)
        self.assertIsNotNone(f.team.last_failure)

    def test_changed_arm_columns_contact_mapping_and_inflight_clock_are_rejected(self):
        for mode in ('arm_columns','contact_filter','sync_clock','getter_clock'):
            with self.subTest(mode=mode):
                f=TeamFixture();f.team.initialize()
                if mode=='arm_columns':f.team.adapters[1].provider.mapping['arm_columns'][0]=0
                elif mode=='contact_filter':f.team.adapters[1].contacts['carrier']['view'].filter_paths[-1]='/World/Foreign'
                elif mode=='sync_clock':f.sim.on_sync=lambda:setattr(f,'tick',f.tick+1)
                else:f.fixtures[1].getter_mutation=lambda name,unused:setattr(f,'tick',f.tick+1) if name=='get_root_transforms' else None
                with self.assertRaises((ValueError,RuntimeError,pc.PoseCheckError)):
                    f.team.capture_boundary()
                self.assertEqual(f.sim.sync_calls,1)
                self.assertIsNotNone(f.team.last_failure)
                self.assertEqual(f.team.boundaries,0)

    def test_raw_and_copied_arrays_are_independent_and_fault_keeps_first_share(self):
        f=TeamFixture();packet=f.initialize();samples=packet['samples']
        for field in ('q','dq','jacobian','root_pose','com_local'):
            self.assertFalse(np.shares_memory(samples[0][field],samples[1][field]))
        before=samples[1]['q'].copy();f.fixtures[0].art.values['get_dof_positions'][0,0]=.001
        np.testing.assert_array_equal(samples[1]['q'],before)
        f.consume();f.fixtures[1].fail_getter='get_link_transforms'
        with self.assertRaises(RuntimeError):f.next()
        self.assertEqual(f.sim.sync_calls,2)
        self.assertIsNotNone(f.team.adapters[0].provider._captured_sample)
        self.assertIsNone(f.team.adapters[1].provider._captured_sample)

    def test_common_geometry_mixed_phases_and_cross_carrier_failure_zero_write(self):
        f=TeamFixture();packet=f.initialize();samples=packet['samples']
        q=[pc.CommandIntegrator(s['q']).propose(s['q'],s['dq'],
            s['q']+np.deg2rad([0,.05,-.05,0,.05,0])).q for s in samples]
        result=scene.validate_team_candidates(f.context,samples,q,phases=('ARM_POSITIONING','IDLE_MAINTENANCE'))
        self.assertEqual(result['configurations_checked'],9)
        self.assertEqual(result['shape_pairs_each'],121)
        bad=[None,samples[0]['carrier']['pose']]
        with self.assertRaises((ValueError,RuntimeError)):
            scene.validate_team_candidates(f.context,samples,q,bad,('ARM_POSITIONING','ARM_POSITIONING'))
        self.assertEqual([x.carrier.calls for x in f.fixtures],[0,0])
        self.assertTrue(all(not any('set_' in x for x in v.art.calls) for v in f.fixtures))
        with self.assertRaises(ValueError):scene.validate_team_candidates(f.context,samples,q,phases=('ARM_ADMISSION','ARM_POSITIONING'))
        self.evidence=dict(configurations=9,original_mesh_pairs_each=100,carrier_pairs_each=21,setters=0)

    def test_actual_arm_adapter_factory_preserves_two_readonly_children_and_deferred_capture(self):
        from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
        f=TeamFixture(adapter_factory=ArmPositioningNumpyAdapter,adapter_kwargs=dict(sample_limit=5680))
        packet=f.initialize()
        self.assertEqual(f.sim.sync_calls,1)
        self.assertEqual(len(packet['samples']),2)
        for r,a in enumerate(f.team.adapters):
            self.assertEqual(a.arm_profile,fixture.PROFILE)
            self.assertEqual(a.robot_id,r)
            self.assertEqual(a.sample_limit,5680)
            self.assertEqual(a.robot.root_physx_view._setters,())
            self.assertIsNone(a.arm_session)
            self.assertIsNone(a.controller)
        self.evidence=dict(actual_factory='ArmPositioningNumpyAdapter',source_boundaries=1,scene_updates=1,
            controllers_created=0,arm_sessions_created=0,native_operations=0)

    def test_scene_author_once_and_per_instance_sleep_registration_source(self):
        source=(ROOT/'scripts/environments/_cr12_multi_robot_scene.py').read_text(encoding='utf-8')
        module=ast.parse(source);author=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='author_mounted_scene')
        calls=[n.func.attr for n in ast.walk(author) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        self.assertEqual(calls.count('author_mounted_world'),1)
        self.assertEqual(calls.count('author_mounted_instance'),1)
        self.assertFalse(any(n.func.attr in ('Save','Export','simulate','fetch_results') for n in ast.walk(module) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)))
        import _cr12_sleep_off_override as sleep
        self.assertEqual(sleep.MULTI_ROBOT_PROFILE,fixture.PROFILE)
        self.assertIn('MULTI_ROBOT_PROFILE',ast.unparse(ast.parse((ROOT/'scripts/environments/_cr12_sleep_off_override.py').read_text())))
        self.assertEqual(scene.scene_contract()['solver'],'TGS')
        self.evidence=dict(scene_author='AST source wiring only; no Stage or native claim',world_call=1,instance_loop_size=2)

if __name__=='__main__':unittest.main()

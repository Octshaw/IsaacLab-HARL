"""Explicit long wall wiring and original clock semantics; no Native or long allocation."""
import copy
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_demo_spec import current_contract,contract_from_frozen
from _cr12_shared_task_scenario import scenario_from_identity
from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
from _cr12_failure_closeout_contract import active_owner_wait_budget
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure

LONG='layout-b-m3n50-controlled-long27000'

class ControlledLongWallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.contract=current_contract(LONG)

    def test_long_consumers_identity_and_unchanged_physics(self):
        c=self.contract;s=c.load_scenario();b=s.execution_contract()
        old=current_contract('layout-b-m3n50-controlled-first-requests');o=old.load_scenario()
        self.assertEqual((c.BUSINESS_INTERVAL_LIMIT,c.BUSINESS_TRANSITION_LIMIT),(24708,2059))
        self.assertNotIn('observation_window',s.identity());self.assertIn('wall_contract',s.identity())
        self.assertEqual(c.TASK_EXECUTION_SECONDS,(27000.,)*3)
        for key,v in [('playing_s',27900),('owned_tree_s',28800),('cumulative_tree_s',28800)]+[(f'task{i}_execution_s',27000) for i in range(3)]:
            self.assertEqual(c.limits()[key],v)
            self.assertEqual(c.protocol_manifest()['limits'][key],v)
        for key in ('request_limits','joint_limits','carrier_limits','target_getter_limits','business_interval_limit','business_transition_limit','source_limit','physics_limit','camera_query_limits'):
            self.assertEqual(b[key],o.execution_contract()[key])
        self.assertEqual(s._document,o._document);self.assertEqual(s._imaging,o._imaging);self.assertEqual(s._goals,o._goals)
        self.assertEqual(s._document['probe_requests'],[[0,0],[1,29],[2,2]])
        self.assertEqual(contract_from_frozen(dict(observation_selection=LONG,profile=c.profile_manifest())).contract_sha256(),c.contract_sha256())
        cache=FrozenScenarioReuse(run_id='long',role='CPU',frozen_sources={'current':'fixture'})
        with cache.activate():
            scenario_from_identity(s.identity());scenario_from_identity(s.identity())
            bad=dict(s.identity(),wall_contract='unknown')
            with self.assertRaises(ValueError):scenario_from_identity(bad)
            mixed=dict(s.identity(),observation_window='controlled_transport_120_v1')
            with self.assertRaises(ValueError):scenario_from_identity(mixed)
        self.assertEqual(cache.summary()['constructions'],1);self.assertEqual(cache.summary()['hits'],1)

    def test_original_wait_minimum_deadlines_ordinals_and_error_boundary(self):
        c=self.contract
        slots=[NS(robot=r,binding=NS(robot_id=r,task_id=t,claim_token=str(r),goal_id='g',attempt_id='a',capture_id='c',episode_generation=1),requests_started=1,request_started=200.+r,completion_tail_started=None) for r,t in [(0,0),(1,29),(2,2)]]
        clock=[1000.]
        runtime=NS(profile=c,_now=lambda:clock[0],wait_policy='fixed_5s_active_scope_v1',normal_watchdog_s=5.,original_play_started_at=100.,camera_initialized=True,camera_team=None,slots=slots)
        normal=active_owner_wait_budget(runtime);self.assertEqual(normal['timeout_s'],5.)
        self.assertEqual([v['deadline_s'] for v in normal['terms'] if v['scope']=='ACTIVE_TASK'],[27200.,27201.,27202.])
        clock[0]=27198.;self.assertEqual(active_owner_wait_budget(runtime)['timeout_s'],2.)
        MultiRobotRuntime._check_task_wall(runtime,slots[0])
        clock[0]=27200.;self.assertEqual(active_owner_wait_budget(runtime)['timeout_s'],0.)
        with self.assertRaises(ReferenceFailure) as caught:MultiRobotRuntime._check_task_wall(runtime,slots[0])
        self.assertIn('wall budget exhausted',str(caught.exception))
        for slot in slots:slot.request_started=2000.
        clock[0]=27999.;result=active_owner_wait_budget(runtime)
        self.assertEqual((result['timeout_s'],result['selected'][0]['scope']),(1.,'PLAY'))
        # Distinct fixture tuple proves ordinal indexing, independently of equal production values.
        runtime.original_play_started_at=None;runtime.profile=NS(TASK_EXECUTION_SECONDS=(11.,22.,33.),LIMITS={})
        clock[0]=2005.
        for slot,ordinal in zip(slots,(3,1,2)):slot.requests_started=ordinal
        terms=active_owner_wait_budget(runtime)['terms'][1:]
        self.assertEqual([v['deadline_s'] for v in terms],[2033.,2011.,2022.])
        slots[0].request_started=2006.
        with self.assertRaises(ValueError):active_owner_wait_budget(runtime)

    def test_old_versions_remain_isolated(self):
        for selection in ('integrated-demo','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120'):
            c=current_contract(selection)
            self.assertEqual(c.TASK_EXECUTION_SECONDS,(7298.,)*3)
            self.assertEqual([c.LIMITS[k] for k in ('playing_s','owned_tree_s','cumulative_tree_s')],[18245,18975,18975])
            self.assertNotIn('wall_contract',c.load_scenario().identity())
        short=current_contract('layout-b-m3n50-controlled-short120')
        self.assertEqual((short.BUSINESS_INTERVAL_LIMIT,short.BUSINESS_TRANSITION_LIMIT),(120,10))

    def test_inherited_array_fields_and_alias_count_without_copy(self):
        from _cr12_layout_b_collection import array_metadata
        class Parent:__slots__=('_obs',)
        class Child(Parent):__slots__=('availability','__dict__')
        obj=Child();obj._obs=torch.zeros(3,1,7);obj.availability=np.zeros((3,1,4),dtype=np.float32);obj.alias=obj._obs
        before=obj._obs.data_ptr();rows=array_metadata([('actor',obj)])
        self.assertEqual({v['field'] for v in rows},{'_obs','availability','alias'})
        self.assertEqual(sum(v['counted_bytes'] for v in rows),84+48)
        self.assertEqual(obj._obs.data_ptr(),before)
        self.assertEqual(next(v for v in rows if v['field']=='alias')['alias_of'],'actor._obs')

    def test_supervisor_actual_administrative_handoff(self):
        import supervise_cr12_carrier_poisson_reference as supervisor
        from _cr12_failure_closeout_contract import validate_administrative_budget,failure_deadlines
        for selection,limit in [(LONG,28800),('layout-b-m3n50-controlled-short120',18975),('integrated-demo',18975)]:
            c=current_contract(selection);relative='logs/scan_assignment/20261119_cr12_fixed5s_handoff_cpu_only'
            frozen=dict(observation_selection=selection,profile=c.profile_manifest(),candidate=c.CANDIDATE,
                limits=c.limits(),closeout_contract='failed_closeout_v1',attempt_index=1,
                run_group=dict(output_relative_path=relative))
            result=supervisor.build_failed_closeout_administrative_budget(frozen,started=100.,prior_cumulative_s=7.,
                cumulative_limit_s=limit,issued_at_s=101.,attempt=ROOT/relative/'attempt_01')
            budget=validate_administrative_budget(result)
            self.assertEqual(budget['owned_hard_deadline_s'],100.+limit)
            self.assertEqual(budget['cumulative_hard_deadline_s'],93.+limit)
            deadlines=failure_deadlines(budget,150.)
            self.assertEqual(deadlines['soft_deadline_s'],205.)
            bad=copy.deepcopy(frozen);bad['limits']['owned_tree_s']=limit+1
            with self.assertRaises(ValueError):supervisor.build_failed_closeout_administrative_budget(bad,started=100.,prior_cumulative_s=0.,cumulative_limit_s=limit,issued_at_s=101.,attempt=ROOT/relative/'attempt_01')

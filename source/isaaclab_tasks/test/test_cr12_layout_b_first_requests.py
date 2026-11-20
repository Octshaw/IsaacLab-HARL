"""N5 finite first-request contract; original production chain, synthetic ports."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import unittest
import torch
import test_cr12_layout_b_integration as old
from _cr12_layout_b_scenario import load_scenario,FIRST_REQUEST_PATH
from _cr12_layout_b_profile import LayoutBExecutionContract
from _cr12_demo_spec import contract_from_frozen
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_native_time import NATIVE_DT
from _cr12_task_station_planar_handoff import plain

class Fixture(old.Fixture):
    start_capture=old.old.old.TeamFixture.start_capture
    data_off=old.old.old.TeamFixture.data_off
    def __init__(self):
        super().__init__(scenario=load_scenario(FIRST_REQUEST_PATH))
        self.frame,self.source,self.wall,self.outer=100,Fraction(5),0.,0
    def begin(self):
        step=self.bridge._last_step or 1
        self.events.append(('m2_source_boundary',dict(samples=self.samples(step))))
        facts={r:dict(source_valid=True,budget_ready=self.bridge.adapter.binding_for(r) is not None or not self.team.owners[r]._request_bindings,
            pending_clear=True,motion_ready=True,hold_verified=True,boundary=dict(physics_step=step,physics_time=step*NATIVE_DT)) for r in range(3)}
        row=self.bridge.begin_block(self.samples(step),facts)
        if self.bridge._origin is None:self.bridge.set_business_origin(3,3*NATIVE_DT)
        return row
    def finish(self,complete=()):
        b=self.bridge
        for _ in range(12):
            step=b._last_step+1
            b.observe_interval(step,step*NATIVE_DT,{r:dict(physics_step=step,robot_id=r,source_ref=f'SYNTHETIC_{r}_{step}') for r in range(3)})
        bounds={r:dict(physics_step=step,holding=True,native_valid=True,continuous_hold=True,joint_pending=False) for r in range(3)}
        return b.finish_block(self.samples(step),bounds,complete=complete)

class FirstRequestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):torch.set_num_threads(2)
    def test_config_identity_budget_and_old_identity(self):
        s=load_scenario(FIRST_REQUEST_PATH);b=s.execution_contract();c=LayoutBExecutionContract(s)
        self.assertEqual((c.BUSINESS_INTERVAL_LIMIT,c.BUSINESS_TRANSITION_LIMIT,c.SOURCE_LIMIT,c.TOTAL_PHYSICS_LIMIT),(9972,831,9976,9980))
        self.assertEqual(b['source_robot_rows'],3*c.SOURCE_LIMIT)
        self.assertEqual(b['request_limits'],[1,1,1]);self.assertEqual(s.task_count,50)
        n4=load_scenario();self.assertEqual(n4.business_interval_limit,24)
        a=copy.deepcopy(s._document);a['scenario_id']=n4.scenario_id;a['probe_business_intervals']=24
        self.assertEqual(a,n4._document)
        from _cr12_shared_task_scenario import scenario_from_identity
        self.assertEqual(scenario_from_identity(s.identity()).identity(),s.identity())
        # Reconstruct frozen manifests without requiring ignored historical files.
        for scenario in (n4,s):
            contract=LayoutBExecutionContract(scenario)
            selection='layout-b-m3n50-probe' if scenario is n4 else 'layout-b-m3n50-first-requests'
            frozen=dict(observation_selection=selection,profile=contract.profile_manifest())
            self.assertEqual(contract_from_frozen(frozen).profile_manifest(),frozen['profile'])

    def test_full_capacity_retirement_idle_reward_and_last_slot(self):
        f=Fixture();self.addCleanup(f.close);b=f.bridge
        first=f.begin();self.assertEqual(first['effective'],[[0,1,2]])
        # Production Camera FSM/data/off, completion guard, receipt, retirement.
        for robot in (2,0,1):
            f.start_capture((robot,));f.data_off((robot,));row=f.finish((robot,))
            self.assertFalse(row['terminal'])
            self.assertAlmostEqual(b.probe_collection.ledger.receipts[-1].team_reward,.9996)
            decision=f.begin();self.assertEqual(decision['effective'][0][robot],-1)
            self.assertIsNone(b.adapter.binding_for(robot));b.require_idle(robot)
        self.assertEqual(b.counts['completion_count'],3);self.assertFalse(b.finished)
        self.assertEqual(b.counts['terminal_ack_count'],0)
        self.assertEqual(len(f.team.archives),3)
        self.assertEqual([len(o._request_bindings) for o in f.team.owners.values()],[1,1,1])
        # Third and later slots really commit; no new claim or fake N50 SUCCESS.
        while b.counts['blocks_completed']<831:
            f.finish()
            if not b.finished:f.begin()
        c=b.probe_collection
        self.assertEqual((c.collector.K,c.collector.next_slot,len(c.ledger.receipts)),(831,831,831))
        self.assertEqual(b.counts['completion_count'],3)
        self.assertEqual(b.counts['bind_count'],3)
        self.assertEqual(b.counts['adapter_retire_count'],3)
        self.assertEqual(b.counts['camera_retire_count'],3)
        self.assertEqual(b.counts['logical_rebuild_count'],0)
        self.assertEqual(b.counts['terminal_ack_count'],1)
        self.assertEqual(b.last_outcome.terminated.tolist(),[False])
        self.assertEqual(b.last_outcome.truncated.tolist(),[True])
        self.assertAlmostEqual(sum(r.team_reward for r in c.ledger.receipts),3-.0004*831)
        self.assertEqual(len({r.transition_key for r in c.ledger.receipts}),831)
        self.assertIsNone(c.collector.records[-1].next_decision)
        self.assertTrue(all(e['update_count']==0 for event,e in f.events if event=='layout_b_probe_collector_commit'))
        # Original reviewer consumes this actual M3/N50 fixture stream.
        sink=BusinessCameraSink(scenario=f.scenario,method='bounded_probe',require_complete=True)
        for event,payload in f.events:sink.consume(plain(dict(event=event,**payload)),{})
        sink.finish();result=sink.summary()
        self.assertTrue(result['verified'],result['errors'])
        self.assertEqual(result['collector_commits'],831)
        self.assertEqual(result['completed_tasks_by_robot'],[[0],[1],[2]])

if __name__=='__main__':unittest.main(verbosity=2)

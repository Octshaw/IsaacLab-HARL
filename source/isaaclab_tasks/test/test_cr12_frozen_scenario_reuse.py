"""Run-local static reuse and explicit short prefix; no Native operations."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
from _cr12_shared_task_scenario import scenario_from_identity
from _cr12_demo_spec import current_contract,contract_from_frozen

SHORT='layout-b-m3n50-controlled-short120'
LONG='layout-b-m3n50-controlled-first-requests'

def context(name='test',sources=None):
    return FrozenScenarioReuse(run_id=name,role='CPU_TEST',frozen_sources=sources or {'fixture':'current sources'})


class FrozenScenarioReuseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.long=current_contract(LONG);cls.short=current_contract(SHORT)

    def test_same_identity_hits_and_mutable_results_are_isolated(self):
        identity=self.long.load_scenario().identity();c=context()
        original=scenario_from_identity(identity)
        with c.activate():
            a=scenario_from_identity(identity);b=scenario_from_identity(identity)
            self.assertEqual(a.identity(),original.identity());self.assertIsNot(a,b)
            for t in range(50):np.testing.assert_array_equal(a.world_goal(t),original.world_goal(t))
            self.assertEqual(a._imaging,original._imaging)
            a._document['tasks'][0]['station_xyzyaw'][0]=999
            a._imaging['tasks'][0]['execution_scanner_world'][0][0]=999
            a.world_goal(0)[:]=999
            z=scenario_from_identity(identity)
            self.assertEqual(z._document,original._document);self.assertEqual(z._imaging,original._imaging)
        self.assertEqual((c.summary()['queries'],c.summary()['constructions'],c.summary()['hits'],c.summary()['obj_parses']),(3,1,2,1))

    def test_identity_failure_and_context_isolation(self):
        identity=self.long.load_scenario().identity();c=context()
        with c.activate():
            scenario_from_identity(identity)
            for key,value in [('file_sha256','0'*64),('task_goal_sha256',['0'*64]*50),('execution_contract_sha256','0'*64)]:
                bad=dict(identity,**{key:value})
                with self.assertRaises(ValueError):scenario_from_identity(bad)
            scenario_from_identity(identity)
            short=scenario_from_identity(self.short.load_scenario().identity())
            self.assertEqual(short.business_interval_limit,120)
        self.assertEqual(c.summary()['constructions'],2)
        self.assertEqual(len(c.summary()['identities']),2)
        other=context('new_run',{'asset_sha256':{'same/path':'new_content'}})
        with other.activate():scenario_from_identity(identity)
        self.assertEqual(other.summary()['hits'],0);self.assertEqual(other.summary()['constructions'],1)
        self.assertNotEqual(other.summary()['source_identity'],c.summary()['source_identity'])

    def test_fresh_context_preserves_source_validation_after_failed_build(self):
        import _cr12_scan_task_input as source
        identity=self.long.load_scenario().identity();c=context('changed_source')
        original=self.long.load_scenario()._document['task_source']['path']
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/original;target.parent.mkdir(parents=True,exist_ok=True)
            # Same relative path but different valid CSV content must hit the old hash check.
            raw=(source.TASK_SOURCE/original).read_bytes();target.write_bytes(raw+b'\n')
            with c.activate(),patch.object(source,'TASK_SOURCE',Path(folder)):
                with self.assertRaises(ValueError):scenario_from_identity(identity)
        self.assertEqual(c.summary()['constructions'],0);self.assertEqual(c.summary()['identities'],[])
        with c.activate():self.assertEqual(scenario_from_identity(identity).identity(),identity)
        self.assertEqual(c.summary()['constructions'],1)

    def test_short_contract_full_request_capabilities_and_canonical_terminal(self):
        long,short=self.long,self.short;s=short.load_scenario()
        self.assertEqual((short.BUSINESS_INTERVAL_LIMIT,short.BUSINESS_TRANSITION_LIMIT),(120,10))
        for name in ('CARRIER_LIMITS','JOINT_LIMITS','TARGET_GETTER_LIMITS','TASK_EXECUTION_SECONDS'):
            self.assertEqual(getattr(short,name),getattr(long,name))
        for name in ('playing_s','owned_tree_s','cumulative_tree_s'):
            self.assertEqual(short.LIMITS[name],long.LIMITS[name])
        self.assertEqual(s._goals,long.load_scenario()._goals)
        self.assertEqual(s._document,long.load_scenario()._document)
        self.assertEqual(contract_from_frozen(dict(observation_selection=SHORT,profile=short.profile_manifest())).contract_sha256(),short.contract_sha256())
        from test_cr12_layout_b_integration import Fixture
        f=Fixture(scenario=s);self.addCleanup(f.team.release)
        with context('short_business').activate():
            for i in range(10):last=f.block()
        b=f.bridge;c=b.probe_collection
        self.assertEqual([(r,b.adapter.binding_for(r).task_id) for r in range(3)],[(0,0),(1,29),(2,2)])
        self.assertEqual((len(c.ledger.receipts),c.collector.next_slot),(10,10))
        self.assertEqual(last['outcome']['truncated'],[True]);self.assertEqual(last['outcome']['terminated'],[False])
        self.assertEqual(b.counts['completion_count'],0);self.assertIsNone(c.current)
        self.assertIsNotNone(b.administrative_horizon);self.assertEqual(b.administrative_horizon['collector_committed'],10)
        self.assertTrue(any(e[0]=='m2_horizon_terminal_ack' for e in f.events))
        alloc=next(e[1] for e in f.events if e[0]=='layout_b_probe_collector_allocation')
        self.assertEqual(alloc['K'],10);self.assertGreater(alloc['logical_array_bytes'],0)
        self.assertEqual(c.collector.actor_storages[0]._obs.shape[0],11)

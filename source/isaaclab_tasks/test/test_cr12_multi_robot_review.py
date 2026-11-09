"""Integrated streaming review of the actual runtime's synthetic failure trace."""
from __future__ import annotations
import copy,json
from pathlib import Path
import tempfile
import unittest
from test_cr12_multi_robot_handoff import HandoffFixture
from _cr12_multi_robot_review import review_attempt_raw,PhysicalOwnerSink


class MultiRobotReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f=HandoffFixture();f=cls.f
        if not f.advance():raise AssertionError(f.runtime.first_failure)
        def fail(*a):raise OSError('SYNTHETIC peer target failure')
        f.native.fixtures[1].carrier.set_kinematic_targets=fail
        if f.advance() or f.runtime.first_failure is None:
            raise AssertionError('Expected injected engineering failure from original main dispatch')
        f.runtime.bridge.fail(f.runtime.first_failure)
        f.demo.on_simulation_event('STOPPED')
        cls.identity={'test':'M2_SYNTHETIC_RUNTIME'}
    @classmethod
    def tearDownClass(cls):cls.f.close()

    def test_single_pass_all_semantics_preserve_failed_physical_prefix(self):
        result=review_attempt_raw(self.f.root/'probe_trace.jsonl',identity=self.identity)
        self.assertTrue(result['verified'],result)
        self.assertFalse(result['complete'])
        self.assertEqual(result['transport']['decode_passes'],1)
        self.assertEqual(result['physics']['carrier_counts'],[1,1])
        self.assertEqual(result['native']['numeric']['source_boundaries'],2)
        self.assertEqual(result['native']['provenance']['exact_contact_views'],16)
        self.evidence=result

    def test_owner_counter_and_claim_order_tampering_rejected(self):
        for mode in ('physics','owner','claim','geometry','handoff_exit'):
            with self.subTest(mode=mode):
                rows=copy.deepcopy(self.f.rows)
                if mode=='physics':next(r for r in rows if r['event']=='physics_post')['clock']['post_count']+=1
                elif mode=='owner':next(r for r in rows if r['event']=='sequential_legacy_exit')['owner_token']+=1
                elif mode=='claim':rows=[r for r in rows if r['event']!='m2_binding']
                elif mode=='handoff_exit':rows=[r for r in rows if r['event']!='m2_handoff_exit']
                else:
                    for r in rows:
                        if r['event']=='m2_common_geometry':r['clock']=[0,0.]
                sink=PhysicalOwnerSink()
                for i,row in enumerate(rows,1):sink.consume(row,{'journal_sequence':i})
                sink.finish();self.assertFalse(sink.summary()['verified'])

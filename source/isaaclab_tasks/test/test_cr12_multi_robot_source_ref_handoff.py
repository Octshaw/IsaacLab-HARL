"""Exact source-reference receipt across actual worker/main journal ordering.

The production outer helper, callback, source capture and formal main service
are unchanged. Only the NumPy plant and explicit thread scheduling are synthetic.
"""
from __future__ import annotations
import threading
import unittest
from test_cr12_multi_robot_handoff import HandoffFixture


class MultiRobotSourceReferenceHandoffTests(unittest.TestCase):
    def test_sample_reference_survives_main_markers_before_emit_returns(self):
        f=HandoffFixture();self.addCleanup(f.close);r=f.runtime
        sample_written=threading.Event();allow_return=threading.Event()
        exact_samples={};main_markers=[];callback_threads=[]
        def observe(row):
            event=row['event']
            if event=='mounted_native_sample':
                # The real writer has durably appended this sample, but the
                # real emit call has not yet received its atomic receipt.
                exact_samples[row['robot_id']]=f.journal.snapshot_prefix()['last_sequence']
                if row['robot_id']==0:
                    self.assertNotEqual(threading.get_ident(),r._main_thread)
                    sample_written.set()
                    if not allow_return.wait(4):raise AssertionError('Sample emit return barrier expired')
            if event in ('m2_outer_return','m2_handoff_wait_begin'):
                self.assertEqual(threading.get_ident(),r._main_thread)
                main_markers.append((event,f.journal.snapshot_prefix()['last_sequence']))
                self.assertIsNone(r.slots[0].source_ref)
                if event=='m2_handoff_wait_begin':allow_return.set()
        f.observer=observe
        def update():
            f.native_boundary()
            def callback():
                callback_threads.append(threading.get_ident());f.callback()
            f.worker(callback)
            self.assertTrue(sample_written.wait(4))
        try:self.assertTrue(f.advance(update),r.first_failure)
        finally:allow_return.set();f.observer=None;f.join()
        self.assertEqual(set(exact_samples),{0,1})
        self.assertEqual([name for name,_ in main_markers],['m2_outer_return','m2_handoff_wait_begin'])
        self.assertTrue(all(sequence>exact_samples[0] for _,sequence in main_markers))
        for robot,slot in enumerate(r.slots):
            self.assertEqual(slot.source_ref['event'],'mounted_native_sample')
            self.assertEqual(slot.source_ref['journal_sequence'],exact_samples[robot])
            self.assertNotIn(slot.source_ref['journal_sequence'],[sequence for _,sequence in main_markers])
            actual_row=f.rows[exact_samples[robot]-1]
            self.assertEqual(actual_row['event'],'mounted_native_sample')
            self.assertEqual(actual_row['robot_id'],robot)
        self.assertEqual(r._post,1);self.assertEqual(r.protocol_callbacks,1)
        self.assertEqual(r.bridge.counts['bind_count'],2)
        self.assertEqual([s.carrier_returns for s in r.slots],[0,0])
        self.assertTrue(r.current_boundary_handoff.permit)
        self.evidence=dict(scope='ACTUAL_ONE_BOUNDARY_SOURCE_AND_MAIN_WITH_SYNTHETIC_PLANT_AND_THREADS',
            source_event_sequences=exact_samples,interposed_main_markers=main_markers,
            callback_thread=callback_threads[0],main_thread=r._main_thread,
            actual_atomic_receipts_preserved=True,source_references_point_to_exact_samples=True,
            physical_boundaries=0,synthetic_native_boundaries=1,formal_claims=2,physical_success=False)

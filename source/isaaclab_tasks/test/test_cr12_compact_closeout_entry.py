"""CPU-only checks for opt-in persistence, real call boundaries and cleanup scope."""
from pathlib import Path
import json
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_compact_closeout_io as io
import run_cr12_mounted_transfer as mounted
import run_cr12_carrier_poisson_reference as shared
import run_cr12_compact_closeout as entry
import _cr12_compact_closeout_contract as contract


class Manager:
    def __init__(self):self.calls=[];self.fabric=False;self.fail=False
    def is_extension_enabled(self,name):return self.fabric if name.endswith('fabric') else True
    def set_extension_enabled_immediate(self,name,value):
        self.calls.append((name,value))
        if self.fail:raise RuntimeError('native cleanup failure')


class CompactEntryTests(unittest.TestCase):
    def fixture(self):
        runtime=SimpleNamespace(compact_exit=True,sealed_probe={},_stopped=True,_target_closed=True,
            _seq_owner=None,_seq_lock=threading.Lock(),_legacy_busy=False)
        demo=SimpleNamespace(_movingRB=object(),sim=object(),_timeline_sub=object(),_physics_update_sub=object(),
            _simulation_event_subscription=object(),_tensor_api=object(),_tensorapi_was_enabled=True,_fabric_was_enabled=True)
        return runtime,demo,Manager(),[]

    def test_private_cleanup_keeps_unsubscribe_and_tensor_disposal_but_skips_only_fabric_restore(self):
        runtime,demo,manager,marks=self.fixture()
        result=io.private_source_shutdown(demo,runtime,manager,lambda event,**kw:marks.append((event,kw)))
        self.assertEqual(manager.calls,[('omni.physx.tensors',True)])
        self.assertTrue(all(getattr(demo,k) is None for k in ('_movingRB','sim','_timeline_sub',
            '_physics_update_sub','_simulation_event_subscription','_tensor_api')))
        self.assertEqual(result['status'],'RETURNED');self.assertFalse(result['original_on_shutdown_called'])
        self.assertEqual(marks[-1][0],'fabric_restore_skipped')
        with self.assertRaisesRegex(RuntimeError,'Duplicate'):io.private_source_shutdown(demo,runtime,manager,lambda *a,**k:None)

    def test_cleanup_preconditions_and_exceptions_are_not_success(self):
        for field,value in (('_stopped',False),('_seq_owner',{}),('_legacy_busy',True),('_target_closed',False)):
            with self.subTest(field=field):
                runtime,demo,manager,marks=self.fixture();setattr(runtime,field,value)
                with self.assertRaises(RuntimeError):io.private_source_shutdown(demo,runtime,manager,lambda *a,**k:None)
                self.assertEqual(manager.calls,[])
        runtime,demo,manager,marks=self.fixture();manager.fail=True
        with self.assertRaisesRegex(RuntimeError,'native cleanup failure'):
            io.private_source_shutdown(demo,runtime,manager,lambda event,**kw:marks.append(event))
        self.assertNotIn('tensor_restore_return',marks);self.assertNotIn('fabric_restore_skipped',marks)
        runtime,demo,manager,marks=self.fixture();runtime.sealed_probe=None
        result=io.private_source_shutdown(demo,runtime,manager,lambda *a,**k:None)
        self.assertEqual(result['status'],'RETURNED')
        self.assertEqual(result['evidence_seal_status'],'EVIDENCE_SEAL_INCOMPLETE')

    def test_compact_recorder_persists_stop_intent_once_without_physics_or_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder=io.CompactRecorder(directory,contract.CASE)
            with patch.object(recorder,'emit') as emit:
                recorder.note_stop_intent('complete',clock={'completed':4})
                first=recorder.result['first_stop_request_monotonic_seconds']
                recorder.note_stop_intent('duplicate')
                self.assertEqual(recorder.result['first_stop_request_monotonic_seconds'],first)
                self.assertEqual(emit.call_count,1)
            recorder.save();recorder.trace.close()
            self.assertLess((Path(directory)/'result.json').stat().st_size,1048576)
            rows=[json.loads(v) for v in (Path(directory)/'entry_trace.jsonl').read_text().splitlines()]
            self.assertEqual(sum(v.get('phase')=='stop_intent' for v in rows),1)
            self.assertTrue(all(v['pid']>0 and v['native_thread_id']>0 for v in rows))

    def test_shared_close_projects_once_and_marks_actual_call_return(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder=io.CompactRecorder(directory,contract.CASE)
            calls=[]
            runtime=SimpleNamespace(sealed_probe={'probe_evidence_complete':True},first_failure=None,
                source_calls={'create':1,'tensor_start':1},target_attempts=0,native=object(),sim_view=object(),
                clock=lambda:{'post':5},simulation_view_creations=1)
            runtime.summary=lambda:(calls.append('summary') or {'status':'CAPTURED','stopped_event_observed':True})
            demo=SimpleNamespace()
            def shutdown():
                calls.append('source');demo._compact_shutdown_result={'schema':'test_only','status':'RETURNED'}
            demo.on_shutdown=shutdown
            timeline=SimpleNamespace(stop=lambda:calls.append('stop'))
            app=SimpleNamespace(close=lambda:calls.append('app_close'))
            try:
                shared.close_reference(recorder,{'runtime':runtime,'timeline':timeline,'demo':demo,'played':False},app,lambda *a:None)
            finally:recorder.trace.close()
            self.assertEqual(calls,['stop','summary','source','app_close'])
            self.assertEqual(recorder.result['source_on_shutdown_returned'],'NOT_CALLED_PRIVATE_EXIT')
            recorder.trace.close()
            marks=[json.loads(v)['phase'] for v in (Path(directory)/'entry_trace.jsonl').read_text().splitlines()]
            for before,after in [('timeline_stop_begin','timeline_stop_return'),('source_on_shutdown_begin','source_on_shutdown_return'),('app_close_call_begin','app_close_call_return')]:
                self.assertLess(marks.index(before),marks.index(after))

    def test_new_entry_uses_opt_in_and_old_entry_default_stays_original(self):
        import inspect
        self.assertIs(inspect.signature(mounted.main).parameters['recorder_type'].default,shared.Recorder)
        with patch.object(mounted,'main',return_value=7) as main:
            self.assertEqual(entry.main([]),7)
            self.assertIs(main.call_args.kwargs['recorder_type'],io.CompactRecorder)
            self.assertIs(main.call_args.kwargs['runner'],entry.run_compact)
        self.assertEqual(contract.SAMPLE_LIMIT,4)

    def test_recording_failure_does_not_block_real_stop_and_close(self):
        with tempfile.TemporaryDirectory() as directory:
            recorder=io.CompactRecorder(directory,contract.CASE);calls=[]
            try:
                with patch.object(recorder,'row',side_effect=OSError('timing sink failed')):
                    self.assertFalse(recorder.mark('test_failure'))
                self.assertEqual(recorder.result['compact_recording_failures'][0]['status'],'EVIDENCE_SEAL_INCOMPLETE')
                with patch.object(recorder,'save',side_effect=OSError('result sink failed')):
                    shared.close_reference(recorder,{'timeline':SimpleNamespace(stop=lambda:calls.append('stop'))},
                        SimpleNamespace(close=lambda:calls.append('close')),lambda *a:None)
                self.assertEqual(calls,['stop','close'])
                self.assertTrue(recorder.result['secondary_failures'])
                self.assertTrue(all(v['status']=='EVIDENCE_SEAL_INCOMPLETE' for v in recorder.result['secondary_failures']))
            finally:recorder.trace.close()

if __name__=='__main__':unittest.main()

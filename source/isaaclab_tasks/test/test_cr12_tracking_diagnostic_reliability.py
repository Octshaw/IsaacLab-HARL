"""N22: actual diagnostic close/call site and production sequential scopes, CPU only."""
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[3]/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_tracking_diagnostic import TrackingDiagnostic,WINDOW
from _cr12_multi_robot_runtime import MultiRobotRuntime,run_multi_robot_baseline
from test_cr12_multi_robot_source_dispatch import RuntimeFixture

class DiagnosticReliabilityTests(unittest.TestCase):
    def test_real_callback_handoff_and_missing_owner_close(self):
        f=RuntimeFixture();self.addCleanup(f.close);runtime=f.runtime
        d=TrackingDiagnostic(f.root/'diagnostic.jsonl','CPU_REAL_SCOPES')
        self.addCleanup(d.close,runtime)
        seen=[];original=runtime._journal
        def journal(row):
            result=original(row)
            if row['event']=='m2_source_boundary':
                seen.append((d.owner_scope(runtime),runtime._capture_context(0)['owner']))
            return result
        runtime._journal=journal
        self.assertIsNone(f.step())
        self.assertEqual(len(seen),1)
        scope,owner=seen[0];self.assertEqual(scope['kind'],'CALLBACK_OWNER')
        self.assertEqual(scope['evidence']['owner_token'],owner['owner_token'])
        with runtime.same_boundary_owner():
            scope=d.owner_scope(runtime);context=runtime._capture_context(0)
            self.assertEqual(scope['kind'],'SAME_BOUNDARY_HANDOFF')
            self.assertEqual(scope['evidence']['scope_kind'],context['owner']['scope_kind'])
            self.assertEqual(scope['evidence']['clock'],context['owner']['clock'])
            # Real observer obtains the last clock from a saved source sample.
            slot=runtime.slots[0]
            sample=slot.sample
            proxy=NS(robot=0,binding=None,requests_started=0,adapter=slot.adapter,sample=sample,
                source_ref=slot.source_ref,session=NS(phase='ARM_POSITIONING',controller=NS(generation=0),
                    segment_start_command_id=0,last_committed=None))
            d.observe('PREPARED_NOT_COMMITTED',runtime,proxy)
            self.assertEqual(d.last_observed_clock['value'],list(runtime.native_clock()))
        self.assertEqual(d.owner_scope(runtime)['kind'],'UNKNOWN')
        with self.assertRaisesRegex(Exception,'lacks the current sequential legacy owner'):runtime.native_clock()
        self.assertFalse(d.file.closed)
        d.close(runtime);self.assertTrue(d.closed);self.assertTrue(d.file.closed)
        data=d.path.read_bytes();rows=[json.loads(line) for line in data.splitlines()]
        self.assertEqual([r['phase'] for r in rows],['CONFIGURATION','PREPARED_NOT_COMMITTED','CLOSE'])
        self.assertEqual(rows[-1]['close_call']['last_observed_clock']['value'],list(sample['clock']))
        self.assertEqual(rows[-1]['closure_result'],'PENDING_FILE_CLOSE_SEE_POST_CLOSE_SUMMARY')
        self.assertEqual(d.errors,[]);self.assertTrue(d.summary()['close_state']['file_close_returned'])
        self.assertGreaterEqual(d.close_state['completion_observed_at_s'],d.close_state['called_at_s'])
        d.close(runtime);self.assertEqual(d.path.read_bytes(),data)
        entries=[x for x in f.rows if x['event']=='m2_handoff_enter'];exits=[x for x in f.rows if x['event']=='m2_handoff_exit']
        self.assertEqual(len(entries),1);self.assertEqual(len(exits),1)

    def test_close_in_valid_owner_does_not_read_native_clock(self):
        f=RuntimeFixture();self.addCleanup(f.close);self.assertIsNone(f.step())
        d=TrackingDiagnostic(f.root/'diagnostic.jsonl','CPU')
        with f.runtime.same_boundary_owner():
            self.assertEqual(d.owner_scope(f.runtime)['kind'],'SAME_BOUNDARY_HANDOFF')
            with patch.object(f.runtime,'native_clock',side_effect=AssertionError('close must not query Native')) as clock:
                d.close(f.runtime);clock.assert_not_called()
        self.assertTrue(d.file.closed);self.assertEqual(d.errors,[])
        self.assertIsNone(d.last_observed_clock)

    def test_unknown_scope_is_not_guessed_from_owner_presence(self):
        with tempfile.TemporaryDirectory() as temp:
            d=TrackingDiagnostic(Path(temp)/'d.jsonl','CPU');runtime=NS(_guard=lambda:None,first_failure=None)
            for owner in (None,object(),{},dict(scope_kind='UNSUPPORTED'),dict(classification='FIRST_CALLBACK')):
                runtime._seq_owner=owner;self.assertEqual(d.owner_scope(runtime)['kind'],'UNKNOWN')
            runtime._seq_owner=dict(scope_kind='SAME_BOUNDARY_HANDOFF',original_callback_exited=True)
            runtime._guard=lambda:(_ for _ in ()).throw(ValueError('invalid owner'))
            self.assertEqual(d.owner_scope(runtime)['kind'],'UNKNOWN');d.close(runtime)

    def test_optional_metadata_failure_preserves_buffer_and_closes(self):
        class BadMetadata:
            @property
            def first_failure(self):raise ValueError('optional metadata failed')
            def native_clock(self):raise AssertionError('no owner')
        with tempfile.TemporaryDirectory() as temp:
            d=TrackingDiagnostic(Path(temp)/'d.jsonl','CPU')
            for i in range(8):d._write(dict(phase='BUFFERED',index=i))
            self.assertEqual(d.path.stat().st_size,0)
            d.close(BadMetadata())
            self.assertTrue(d.file.closed);self.assertTrue(d.closed)
            rows=[json.loads(s) for s in d.path.read_text().splitlines()]
            self.assertEqual([r['index'] for r in rows if r['phase']=='BUFFERED'],list(range(8)))
            self.assertEqual(rows[-1]['first_failure'],'UNKNOWN')
            self.assertEqual(d.errors[0]['operation'],'close_metadata')
            self.assertEqual(len(rows),d.sequence)

    def test_serialization_flush_and_close_failure_are_honest(self):
        for mode in ('serialize','flush','close'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as temp:
                d=TrackingDiagnostic(Path(temp)/'d.jsonl','CPU');real=d.file
                d._write(dict(phase='BUFFERED'))
                class FileProxy:
                    def __init__(self):self.close_calls=0
                    def write(self,line):return real.write(line)
                    def flush(self):
                        if mode=='flush':raise OSError('synthetic flush failed')
                        return real.flush()
                    def close(self):
                        self.close_calls+=1
                        if mode=='close':raise OSError('synthetic close failed')
                        return real.close()
                    @property
                    def closed(self):return real.closed
                proxy=FileProxy();d.file=proxy
                if mode=='close':d.errors=[dict(operation='earlier_optional_error') for _ in range(16)]
                try:
                    d.close(NS(first_failure=object() if mode=='serialize' else None))
                    self.assertEqual(d.closed,real.closed)
                    self.assertEqual(d.closed,mode!='close')
                    d.close(NS());self.assertEqual(proxy.close_calls,1)
                    self.assertEqual(d.close_state['errors'][0]['operation'],{'serialize':'close_record','flush':'flush','close':'file_close'}[mode])
                    if mode!='close':self.assertIn('BUFFERED',d.path.read_text())
                finally:real.close() # fixture cleanup, never changes diagnostic's reported failure

    def test_actual_run_finally_persists_close_and_preserves_execution_error(self):
        import _cr12_multi_robot_runtime as module
        import run_cr12_carrier_transfer as entry
        for raises,save_failure in ((False,False),(True,False),(True,True)):
            with self.subTest(raises=raises,save_failure=save_failure),tempfile.TemporaryDirectory() as temp:
                runtime=NS(scenario=NS(observation_window=WINDOW),run_instance_id='CPU',frozen_policy=None,first_failure=None)
                saved=[];recorder=NS(result={},note_stop_intent=lambda:None,mark=lambda:None)
                def save():
                    if save_failure:raise OSError('optional diagnostic result save failed')
                    saved.append(copy.deepcopy(recorder.result))
                recorder.save=save
                def candidate(*args,runtime_class,**kwargs):
                    created=runtime_class();created.tracking_diagnostic._write(dict(phase='BUFFERED'))
                    if raises:raise ValueError('original execution error')
                    return 'ORIGINAL_RETURN'
                with patch.object(module,'MultiRobotRuntime',return_value=runtime),patch.object(entry,'run_candidate',side_effect=candidate):
                    args=(NS(output_dir=temp),{},recorder,None,dict(journal=NS(snapshot_prefix=lambda:{})))
                    if raises:
                        with self.assertRaisesRegex(ValueError,'original execution error'):
                            run_multi_robot_baseline(*args,candidate_contract=NS())
                    else:self.assertEqual(run_multi_robot_baseline(*args,candidate_contract=NS()),'ORIGINAL_RETURN')
                self.assertTrue(runtime.tracking_diagnostic.file.closed)
                if save_failure:
                    closeout=recorder.result['tracking_diagnostic_closeout']
                    self.assertTrue(closeout['closed'])
                    self.assertEqual(closeout['close_state']['errors'][0]['operation'],'close_summary_persistence')
                else:
                    self.assertEqual(len(saved),1);self.assertTrue(saved[0]['tracking_diagnostic_closeout']['closed'])
                    self.assertEqual(saved[0]['tracking_diagnostic_closeout']['errors'],[])

if __name__=='__main__':unittest.main(verbosity=2)

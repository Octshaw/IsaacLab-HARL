"""Actual entry/Recorder path with saved JSON and explicit query/I/O fault injection.

The Host and query ports are CPU doubles, not restored canonical/PhysX objects.
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import run_cr12_transport_hold as E
from _cr12_runtime_support import Recorder, DriveCheckError

ACTUAL = ROOT/'logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04'
EVIDENCE_OUTPUT = None


class RecordingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name); self.output = self.directory/'cpu_case'; self.output.mkdir()
        self.actual = json.loads((ACTUAL/'result.json').read_text(encoding='utf-8-sig'))
        self.frozen = json.loads((ACTUAL/'preflight.json').read_text(encoding='utf-8-sig'))
        self.raw = self.output/'transport_hold_ticks.jsonl'
        self.raw.write_bytes((ACTUAL/'transport_hold_ticks.jsonl').read_bytes())
        self.recorder = Recorder(); self.recorder.path = self.output/'result.json'
        self.recorder.output_dir = self.output
        self.recorder.result = copy.deepcopy(self.actual)
        self.recorder.result['secondary_failures'] = []
        self.recorder.result['transport_diagnostic']['raw_path'] = str(self.raw)
        self.recorder.save()
        self.primary = DriveCheckError('mobile_transport', 'Transport q deviation exceeds the frozen enclosure')
        self.mobile = copy.deepcopy(self.actual['mobile_execution'])
        self.host_summary = copy.deepcopy(self.actual['host_summary'])
        self.control = SimpleNamespace(initial_snapshot=copy.deepcopy(self.actual['transport_diagnostic']['initial_snapshot']),
            failure=copy.deepcopy(self.mobile['failure']), raw_path=self.raw,
            diagnostic=copy.deepcopy(self.frozen['transport_diagnostic']),
            session=SimpleNamespace(stats={'submitted_target_checks': 11},
                                    controller_ref=SimpleNamespace(generation=11)),
            abort=Mock(side_effect=AssertionError('Original physical failure already aborted')),
            diagnostic_summary=Mock(side_effect=AssertionError('Combined Camera query must not gate physical recording')))
        self.terminal = Mock(return_value=())
        self.current = Mock(return_value={'current': True})
        self.camera = SimpleNamespace(summary=Mock(return_value=copy.deepcopy(self.actual['camera_backend'])))
        self.host = SimpleNamespace(mobile_control=self.control, contexts={0: SimpleNamespace(requests_started=0)},
            requests=[], claims=copy.deepcopy(self.actual['authority_claims']), deliveries=[], total_transitions=0,
            adapter=SimpleNamespace(binding=object(), history=[]), capture=self.camera,
            args=SimpleNamespace(output_dir=self.output),
            mobile_execution_summary=lambda: copy.deepcopy(self.mobile), summary=lambda: copy.deepcopy(self.host_summary),
            domain=SimpleNamespace(poisoned=True,
                terminal_consumer_port=SimpleNamespace(capture_pending_terminal_artifacts=self.terminal),
                current_read_port=SimpleNamespace(read_current=self.current)))
        self.forbidden = []
        for owner in (self.host, self.control, self.camera, self.host.domain):
            for name in ('step','reset','render','set_root_pose','set_root_velocity','write_joint_state',
                         'request_off','begin_request','release','ack','clear_poison'):
                value=Mock(side_effect=AssertionError('Forbidden recording side effect: '+name))
                setattr(owner,name,value); self.forbidden.append(value)
        self.addCleanup(lambda: [value.assert_not_called() for value in self.forbidden])
        modules = {'_cr12_lifecycle_host': SimpleNamespace(publication_summary=lambda value: value),
            '_cr12_transport_hold_analysis': SimpleNamespace(case_from_records=lambda *a,**k: {},
                compare_aligned_cases=lambda *a: {'available_observations_match': True,'aligned_ticks': []})}
        patched=patch.dict(sys.modules,modules);patched.start();self.addCleanup(patched.stop)
        old=self.directory/'attempt_02';old.mkdir()
        (old/'result.json').write_text('{}');(old/'mobile_native_ticks.jsonl').write_text('')
        self.original_primary=copy.deepcopy(self.recorder.result['failures'])

    def preserve(self, **kwargs):
        E.preserve_diagnostic(self.host,self.recorder,self.frozen,**kwargs)
        self.assertEqual(self.recorder.result['failures'], self.original_primary)
        self.assertTrue(self.host.domain.poisoned)
        self.control.diagnostic_summary.assert_not_called()
        return self.recorder.result['transport_diagnostic']

    def test_actual_tick11_saved_before_poisoned_optional_query(self):
        def poison():
            saved=json.loads(self.recorder.path.read_text())
            self.assertEqual(saved['transport_diagnostic']['completed_business_ticks'],11)
            self.assertEqual(saved['transport_diagnostic']['first_failure']['category'],'mobile_transport')
            raise RuntimeError('injected coordinator_poisoned at terminal_capture')
        self.terminal.side_effect=poison
        raw_before=self.raw.read_bytes()
        d=self.preserve(primary_error=self.primary)
        self.assertEqual((d['last_fully_guarded_tick'],d['last_observed_physics_tick']),(10,11))
        self.assertEqual(d['initial_snapshot']['clock'][0],2)
        self.assertEqual(d['physical_evidence']['last_fully_guarded']['sample']['clock'][0],12)
        self.assertEqual(d['physical_evidence']['last_observed']['native_clock'][0],13)
        self.assertIsNone(d['lifecycle']['pending_terminal_slots'])
        self.assertIsNone(self.recorder.result['terminal_transport']['ack_completed'])
        self.assertEqual(d['optional_diagnostics']['pending_terminal_slots']['status'],'UNKNOWN')
        self.assertFalse(d['transport_constraint_pass']);self.assertTrue(d['diagnostic_evidence_complete'])
        self.assertEqual(d['counters']['command_submissions'],11)
        self.assertEqual(self.raw.read_bytes(),raw_before);self.current.assert_not_called()
        self.control.abort.assert_not_called()
        if EVIDENCE_OUTPUT is not None:
            with (EVIDENCE_OUTPUT/'actual_attempt04_cpu_recording.json').open('x',encoding='utf-8') as stream:
                json.dump(dict(evidence_kind='saved attempt04 JSON + fake poisoned query; not new runtime',
                    fixture_provenance=dict(
                        historical_inputs=['attempt_04/result.json', 'attempt_04/preflight.json',
                                           'attempt_04/transport_hold_ticks.jsonl'],
                        historical_observations=['original t0 snapshot and clock 2',
                            'saved native sample clock 13 / business tick 11',
                            'saved fully_guarded raw row clock 12 / business tick 10',
                            'mobile_execution and host_summary cached counters',
                            'pose_summary.submitted_target_checks=11'],
                        synthetic_fields=['fake Host and query ports; not reconstructed canonical objects',
                            'fake integrator.generation=11 supplied for recording-path exercise; not serialized by attempt04',
                            'fake session.stats.submitted_target_checks=11 copied from saved pose_summary',
                            'fake retained-binding sentinel and contexts request count',
                            'injected terminal query RuntimeError and stubbed comparison helper'],
                        recovered_runtime_final_state=False),
                    result=self.recorder.result),stream,allow_nan=False,indent=2)

    def test_normal_complete_query_semantics_and_current_read(self):
        self.recorder.result.update(status='RUNNING',failures=[])
        self.recorder.result['completed_physics_steps']=120
        self.mobile.update(failure=None,last_fully_guarded_tick=120,business_physics_ticks=120)
        self.control.failure=None
        self.host_summary.update(total_transitions=10,global_physics_ticks=120,last_completed_guarded_tick=120)
        rows=[json.loads(line) for line in self.raw.read_text().splitlines()]
        row=rows[9];row.update(business_step=120,clock=[122,122/120],fully_guarded=True,first_failure=None)
        self.raw.write_text(json.dumps(row)+'\n')
        self.mobile['native']['last_record']=copy.deepcopy(row)
        self.host.domain.poisoned=False
        E.preserve_diagnostic(self.host,self.recorder,self.frozen,window_complete=True)
        d=self.recorder.result['transport_diagnostic']
        self.assertEqual(d['stop_reason'],'WINDOW_COMPLETE')
        self.assertEqual(d['lifecycle']['pending_terminal_slots'],0)
        self.assertEqual(self.recorder.result['terminal_transport'],dict(historical_rows=0,ack_completed=False))
        self.assertEqual(self.recorder.result['current_at_diagnostic_stop'],{'current':True})
        self.current.assert_called_once();self.assertFalse(self.recorder.result['case_work_pass'])
        self.assertEqual(d['optional_diagnostics']['terminal_transport']['source'],
            'successful bounded loop forbids terminal receipts; legal pending query')

    def test_missing_objects_are_unknown_and_do_not_block_physical_snapshot(self):
        for case in ('camera','domain','control'):
            with self.subTest(case=case):
                if case=='camera': self.host.capture=None
                elif case=='domain': self.host.domain=SimpleNamespace(poisoned=True)
                else:self.host.mobile_control=None;self.host.contexts={}
                d=self.preserve(primary_error=self.primary)
                self.assertEqual(d['completed_business_ticks'],11)
                self.assertIsNone(self.recorder.result['camera_backend_final'])
                if case!='camera':self.assertIsNone(d['lifecycle']['pending_terminal_slots'])

    def test_native_sample_older_than_failed_tick_retains_original_clock(self):
        self.mobile['native']['last_record']['clock']=[12,12/120]
        # There is no prior tick11 native sample in this deliberately stale-source
        # fixture. The separate repeat test proves such a sample cannot regress.
        self.recorder.result['mobile_execution']=copy.deepcopy(self.mobile)
        d=self.preserve(primary_error=self.primary)
        sample=d['physical_evidence']['last_observed']
        self.assertEqual(sample['tick'],11);self.assertEqual(sample['native_sample_tick'],10)
        self.assertEqual(sample['native_clock'][0],12);self.assertTrue(sample['native_stale'])

    def test_missing_full_native_sample_does_not_borrow_root_snapshot_freshness(self):
        self.mobile['native']['last_record']=None
        self.mobile['native']['current_native_snapshot_clock']=[13,13/120]
        self.recorder.result['mobile_execution']=copy.deepcopy(self.mobile)
        d=self.preserve(primary_error=self.primary)
        sample=d['physical_evidence']['last_observed']
        self.assertFalse(sample['native_sample_available'])
        self.assertIsNone(sample['native_sample']);self.assertIsNone(sample['native_sample_tick'])
        self.assertIsNone(sample['native_clock']);self.assertIsNone(sample['native_stale'])
        self.assertEqual(sample['native_clock_source'],'UNKNOWN')
        self.assertEqual(sample['native_snapshot_clock'],[13,13/120])
        self.assertEqual(sample['native_snapshot_clock_source'],
            'mobile_execution.native.current_native_snapshot_clock')

    def test_saved_raw_prefix_older_than_observed_is_explicitly_stale(self):
        rows=self.raw.read_text().splitlines()
        self.raw.write_text('\n'.join(rows[:10])+'\n')
        d=self.preserve(primary_error=self.primary)
        sample=d['physical_evidence']['last_observed']
        self.assertEqual(sample['tick'],11)
        self.assertTrue(sample['saved_raw_sample_available'])
        self.assertEqual(sample['saved_raw_sample_tick'],10);self.assertTrue(sample['raw_stale'])
        self.assertEqual(sample['native_sample_tick'],11);self.assertFalse(sample['native_stale'])
        self.assertFalse(d['diagnostic_evidence_complete'])

    def test_injected_geometry_guard_is_recorded_as_physical_failure(self):
        self.mobile['failure']['category']='geometry_guard'
        self.mobile['failure']['message']='injected geometry guard'
        d=self.preserve(primary_error=DriveCheckError('geometry_guard','injected geometry guard'))
        self.assertEqual(d['stop_reason'],'OTHER_PHYSICAL_GUARD')
        self.assertEqual(d['first_failure']['category'],'geometry_guard')
        self.assertIsNone(d['transport_constraint_pass']);self.assertFalse(d['diagnostic_evidence_complete'])

    def test_setup_not_constructed_does_not_invent_native_or_camera_zero_counts(self):
        self.recorder.result=dict(status='FAILED',failures=copy.deepcopy(self.original_primary),
            secondary_failures=[],completed_physics_steps=0)
        self.host.mobile_control=None;self.host.contexts={};self.host.capture=None
        self.host.claims=[];self.host.adapter.binding=None
        self.host.domain=SimpleNamespace(poisoned=True)
        d=self.preserve(primary_error=self.primary)
        self.assertIsNone(d['initial_snapshot']);self.assertIsNone(d['native'])
        for name in ('warm_ticks','root_pose_writes','root_velocity_writes','joint_state_writes','camera_begin_calls'):
            with self.subTest(counter=name):self.assertIsNone(d['counters'][name])
        self.assertIsNone(d['lifecycle']['pending_terminal_slots'])
        self.assertIsNone(d['physical_evidence']['last_observed']['native_stale'])

    def test_repeat_preserves_later_failure_t0_and_does_not_duplicate_primary(self):
        self.terminal.side_effect=RuntimeError('injected poisoned query')
        first=copy.deepcopy(self.preserve(primary_error=self.primary))
        count=len(self.recorder.result['secondary_failures'])
        self.preserve(primary_error=self.primary)
        self.assertEqual(len(self.recorder.result['secondary_failures']),count)
        self.recorder.result['completed_physics_steps']=0
        old_mobile=copy.deepcopy(self.recorder.result['mobile_execution'])
        old_host=copy.deepcopy(self.recorder.result['host_summary'])
        self.mobile.update(business_physics_ticks=0,last_fully_guarded_tick=0,failure=None)
        self.host_summary.update(global_physics_ticks=0,last_completed_guarded_tick=0)
        self.mobile['native']['last_record']=None
        d=self.preserve(primary_error=ValueError('later secondary must not replace primary'))
        self.assertEqual(d['last_observed_physics_tick'],11)
        self.assertEqual(d['physical_evidence'],first['physical_evidence'])
        self.assertEqual(d['initial_snapshot'],first['initial_snapshot'])
        self.assertEqual(self.recorder.result['mobile_execution'],old_mobile)
        self.assertEqual(self.recorder.result['host_summary'],old_host)
        self.assertEqual(self.recorder.result['transport_primary_failure']['category'],'mobile_transport')

    def test_nonfinite_numeric_evidence_is_null_plus_invalid_label_not_zero(self):
        self.mobile['native']['last_record']['q'][4]=float('nan')
        d=self.preserve(primary_error=self.primary)
        self.assertIsNone(d['native']['last_record']['q'][4])
        self.assertFalse(d['numeric_evidence_valid']);self.assertFalse(d['diagnostic_evidence_complete'])
        self.assertTrue(any(row['value']=='nan' for row in d['nonfinite_diagnostic_values']))
        self.assertEqual(self.recorder.result['status'],'FAILED')
        json.loads(self.recorder.path.read_text())

    def test_unsupported_serialization_keeps_prior_durable_file_and_primary(self):
        before=self.recorder.path.read_bytes()
        self.mobile['native']['unsupported']=object()
        self.preserve(primary_error=self.primary)
        self.assertEqual(self.recorder.path.read_bytes(),before)
        self.assertEqual(self.recorder.result['transport_recording_incomplete']['phase'],'transport_physical_serialization')
        self.assertEqual(self.recorder.result['transport_primary_failure']['category'],'mobile_transport')
        self.terminal.assert_not_called()

    def test_write_error_does_not_replace_primary_or_attempt_optional_queries(self):
        before=self.recorder.path.read_bytes();original_open=Path.open
        def injected_open(path,*args,**kwargs):
            if path==self.recorder.path and args and args[0]=='w':raise OSError('injected disk write failure')
            return original_open(path,*args,**kwargs)
        with patch.object(Path,'open',injected_open):d=self.preserve(primary_error=self.primary)
        self.assertEqual(d['completed_business_ticks'],11)
        self.assertEqual(self.recorder.path.read_bytes(),before)
        self.assertEqual(self.recorder.result['transport_recording_incomplete']['durable_output'],'UNKNOWN')
        self.terminal.assert_not_called()


if __name__=='__main__':unittest.main()

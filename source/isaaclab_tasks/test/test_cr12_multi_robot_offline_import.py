"""Standalone offline imports; no test-created isaaclab_tasks namespace."""
from __future__ import annotations
import copy
import inspect
import json
from pathlib import Path
import sys
import tempfile
import unittest
import torch
import _cr12_multi_robot_review as whole
import _cr12_multi_robot_business_review as business
import _cr12_multi_robot_supervision as supervision
import _cr12_multi_robot_provenance_review as provenance
import _cr12_role_aware_closeout as closeout
from _cr12_compact_evidence import TrackedDurableJournal

ROOT=Path(__file__).resolve().parents[3]


class OfflineImportTests(unittest.TestCase):
    def test_whole_review_and_all_three_sinks_without_task_package_registration(self):
        self.assertNotIn('cpu_support',sys.modules)
        self.assertFalse(any(n=='isaaclab_tasks' or n.startswith('isaaclab_tasks.') for n in sys.modules))
        sinks=(whole.PhysicalOwnerSink(),whole.NativeAndNumericSink(),business.BusinessCameraSink(require_complete=False))
        # Explicit synthetic schema prefix reaches both real lazy numeric and
        # provenance constructors; no simulator/native object is supplied.
        sinks[1].consume(dict(event='m2_native_context',robots=[{'configuration':{}},{'configuration':{}}]),
            dict(journal_sequence=1))
        self.assertEqual(sinks[1].errors,[])
        self.assertIsInstance(sinks[1].provenance,provenance.NativeProvenanceSink)
        self.assertIsNotNone(sinks[1].numeric)
        for sink in sinks:sink.finish();self.assertIsInstance(sink.summary(),dict)
        self.assertFalse(torch.cuda.is_initialized())

    def test_original_nearest_leaf_source_and_real_cpu_math(self):
        solver=business.NearestAssignmentSolver()
        directory=ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/solvers'
        self.assertEqual(Path(inspect.getfile(type(solver))).resolve(),directory/'nearest_solver.py')
        self.assertEqual(Path(inspect.getfile(type(solver).__bases__[0])).resolve(),directory/'base_solver.py')
        problem=dict(num_envs=1,num_agents=2,num_viewpoints=4,
            available_mask=torch.tensor([[[True,True,False,False],[False,False,True,True]]]),
            cost_matrix=torch.tensor([[[2.,1.,3.,4.],[4.,3.,1.,2.]]]))
        self.assertEqual(solver.solve(problem).tolist(),[[1,2]])
        problem['available_mask'][0,1,:]=False
        self.assertEqual(solver.solve(problem).tolist(),[[1,-1]])
        self.assertIs(business._original_nearest_solver(),type(solver))

    def test_current_small_failure_facts_allow_only_import_before_first_decode(self):
        attempt=supervision.contract.OUTPUT/'attempt_02'
        if not (attempt/'review_error.json').is_file():self.skipTest('Current actual small failure files unavailable')
        read=lambda name:json.loads((attempt/name).read_text(encoding='utf-8'))
        entry,outer,error,started,end=(read(n) for n in ('result.json','supervisor_result.json','review_error.json',
            'm2_independent_review_started.json','attempt_end.json'))
        binding=started['binding'];identity=binding['prefixes'][0]['identity']
        # This CPU test supplies the saved stat declaration; it never stats,
        # opens, or decodes the actual raw. Production admission performs stat.
        kwargs=dict(entry_sha256=supervision.sha(attempt/'result.json'),
            raw_stat=dict(bytes=binding['raw_bytes'],mtime_ns=binding['raw_mtime_ns']),identity=identity)
        checks=supervision.import_failure_review_checks(entry,outer,error,started,end,**kwargs)
        self.assertTrue(all(checks.values()),checks)
        for mode in ('entered_stream','different_error','decoded','raw_stat','remaining_pid','app_slot'):
            with self.subTest(mode=mode):
                e,s,d,k=copy.deepcopy(error),copy.deepcopy(started),copy.deepcopy(end),copy.deepcopy(kwargs)
                if mode=='entered_stream':e['traceback']+='\n  in review_stream\n'
                elif mode=='different_error':e['message']='Other import or runtime failure'
                elif mode=='decoded':s['decoded_rows']=10
                elif mode=='raw_stat':k['raw_stat']['bytes']+=1
                elif mode=='remaining_pid':d['known_facts']['remaining_owned_pids']=[99]
                else:d['remaining_app_slots']=1
                self.assertFalse(all(supervision.import_failure_review_checks(entry,outer,e,s,d,**k).values()))

    def test_complete_stream_call_on_explicit_synthetic_two_row_prefix(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'synthetic_trace.jsonl';identity={'scope':'CPU_SYNTHETIC_IMPORT_ONLY'}
            journal=TrackedDurableJournal(path,identity=identity)
            journal.write({'event':'offline_import_cpu_marker'})
            journal.write({'event':'probe_sealed','probe':{'raw_evidence_ref':journal.snapshot_prefix()}})
            journal.close()
            result=whole.review_attempt_raw(path,identity=identity)
            self.assertEqual(result['transport']['rows'],2)
            self.assertEqual(result['transport']['decode_passes'],1)
            self.assertFalse(result['complete'])
            self.assertIn('physics',result);self.assertIn('native',result);self.assertIn('business',result)

    def test_private_exit_candidate_support_preserves_old_contract_and_missing_core_timing(self):
        attempt=supervision.contract.OUTPUT/'attempt_02'
        if not (attempt/'result.json').is_file():self.skipTest('Actual current small files unavailable')
        read=lambda name:json.loads((attempt/name).read_text(encoding='utf-8'))
        entry=read('result.json');outer=read('supervisor_result.json');frozen=read('preflight.json')
        end=read('attempt_end.json');roles=supervision.read_rows(attempt/'process_roles.jsonl')
        records=end['known_facts']['owned_process_exit_records']
        self.assertTrue(closeout.source_cleanup_returned(entry))
        for candidate in ('cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1'):
            self.assertTrue(closeout.source_cleanup_returned(dict(entry,candidate=candidate)))
        self.assertTrue(closeout.source_cleanup_returned({'candidate':'ORIGINAL_ORDINARY_EXIT','source_on_shutdown_returned':True}))
        self.assertFalse(closeout.source_cleanup_returned(dict(entry,candidate='UNREGISTERED_PRIVATE_EXIT')))
        for field in ('subscriptions_released','source_views_released','tensor_restore_returned','tensor_api_released'):
            with self.subTest(field=field):
                changed=copy.deepcopy(entry);changed['source_exit_cleanup'][field]=False
                self.assertFalse(closeout.source_cleanup_returned(changed))
        self.assertTrue(all(r['actual_exit_code']==0 for r in records))
        self.assertFalse(any(r.get('event')=='core_normal_exit_observed' for r in roles))
        summarized=closeout.summarize_closeout(entry,outer,records,roles,
            policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=False)
        self.assertEqual(summarized['owned_remainder_status'],'OWNED_REMAINDER_ZERO')
        self.assertFalse(summarized['resource_closeout_pass'])
        self.assertFalse(summarized['advance_allowed'])


if __name__=='__main__':unittest.main()

"""Production M2 supervisor selector and real outer with SYNTHETIC process seams."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import supervise_cr12_carrier_poisson_reference as shared
import supervise_cr12_multi_robot_baseline as wrapper
import run_cr12_multi_robot_baseline as entry
import _cr12_multi_robot_supervision as review
import _cr12_multi_robot_profile as profile
import _cr12_multi_robot_scene as scene
from _cr12_two_task_run_group import validate_run_group,validate_multi_robot_output
import test_cr12_failure_safe_supervision as outer_fixture
read=outer_fixture.read

class MultiRobotSupervisionTests(unittest.TestCase):
    def test_explicit_selector_budget_group_and_old_defaults(self):
        names=('CANDIDATE','OUTPUT','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES','RECOVERY_MODE','NATIVE_MODE',
            'FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE','MOUNTED_MODE')
        old={n:getattr(shared,n) for n in names}
        try:
            wrapper.configure()
            self.assertIs(shared.transfer_helpers(),review)
            self.assertEqual(shared.app_limit(),2);self.assertEqual(shared.cumulative_tree_limit(),9000)
            self.assertEqual(shared.LIMITS['owned_tree_s'],4500)
            self.assertEqual(shared.LIMITS['total_physics'],5684)
            self.assertTrue(shared.EXEC_MODE and shared.TRANSFER_MODE)
            self.assertFalse(shared.SEQ_MODE)  # Original mounted selector; runtime itself uses SequentialLegacy.
            self.assertEqual(scene.geometry_contract()['rigid_body_count'],16)
            with self.assertRaises(ValueError):validate_multi_robot_output(ROOT/'logs/scan_assignment/20261028_cr12_two_task_recovery')
        finally:
            for n,v in old.items():setattr(shared,n,v)

    def test_current_authorization_exact_group_no_old_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            auth=Path(temp)/'request.txt';auth.write_text('SYNTHETIC_AUTHORIZATION',encoding='utf-8')
            digest=hashlib.sha256(auth.read_bytes()).hexdigest()
            group=dict(schema='cr12_multi_robot_run_group_v1',group_id=profile.OUTPUT.name,
                output_relative_path=profile.OUTPUT.relative_to(ROOT).as_posix(),authorization=dict(path=str(auth),sha256=digest))
            value=dict(run_group=group,request_sha256=digest)
            self.assertEqual(validate_run_group(value,candidate_contract=profile),profile.OUTPUT)
            for mode in ('schema','auth','path','absent'):
                with self.subTest(mode=mode):
                    bad=copy.deepcopy(value)
                    if mode=='schema':bad['run_group']['schema']='cr12_two_task_run_group_v1'
                    elif mode=='auth':bad['request_sha256']='0'*64
                    elif mode=='path':bad['run_group']['output_relative_path']='logs/scan_assignment/20261028_cr12_two_task_recovery'
                    else:bad.pop('run_group')
                    with self.assertRaises(ValueError):validate_run_group(bad,candidate_contract=profile)

    def test_missing_prefix_never_imports_raw_reviewer_or_claims_success(self):
        with tempfile.TemporaryDirectory() as temp:
            result=review.raw_checks(dict(runtime={},sealed_probe={}),temp,shared=shared)
            self.assertFalse(result['complete']);self.assertFalse(result['compact_seal_verified'])
            self.assertEqual(result['raw_decodes'],0)

    def test_actual_m2_outer_reviewer_exception_keeps_exit_cost_and_completed_ledger(self):
        attempt,result,first=outer_fixture.FailureSafeSupervisorTests.run_outer(self,'review_error',candidate=profile.CANDIDATE)
        self.assertEqual(result['review_status'],'ERROR')
        self.assertEqual(result['original_runtime_first_failure'],first)
        self.assertEqual(result['owned_process_exit_records'][2]['actual_exit_code'],7)
        self.assertEqual(result['remaining_app_slots'],1)
        self.assertEqual(read(attempt/'attempt_end.json')['remaining_cumulative_tree_s'],9000-result['elapsed_seconds'])
        self.assertFalse(result['passed'])
        self.evidence=dict(actual_outer=True,synthetic_process_seams=True,actual_apps=0,
            resource_exit7_preserved=True,review_error_preserved=True,completed_ledger=True)

    def test_actual_m2_outer_normal_return_and_summary_serialization_failure(self):
        for mode in ('normal','summary_serialization_error'):
            with self.subTest(mode=mode):
                attempt,result,_=outer_fixture.FailureSafeSupervisorTests.run_outer(self,mode,candidate=profile.CANDIDATE)
                self.assertEqual(read(attempt/'review_result.json')['status'],'COMPLETE')
                self.assertFalse(result['passed'])
                if mode=='summary_serialization_error':self.assertEqual(result['classification'],'SUPERVISOR_PERSISTENCE_ERROR')

    def test_recovery_rejects_physical_failure_and_empty_artifact_is_not_completion(self):
        outer=dict(advance_allowed=False,all_owned_processes_exited=True,remaining_owned_pids=[],
            stage_names=['app_constructor_begin','app_ready'],transfer_validation=dict(complete=False),native_fault_evidence=[])
        entry_value=dict(runtime={'first_failure':dict(type='ValueError',category='MOUNTED_GEOMETRY_FAILURE')})
        result=review.outcome(entry_value,outer)
        self.assertTrue(result['milestone_stop_required'])
        self.assertFalse(result['engineering_recovery_eligible'])
        self.assertFalse(result['constructor_recovery_eligible'])
        self.assertEqual(result['physical_stop'],'STOP_UNCONFIRMED')

    def _raw_fixture(self,root):
        attempt=Path(root)/'attempt_01';attempt.mkdir()
        identity=dict(attempt=str(attempt.resolve()),attempt_index=1,profile=profile.CANDIDATE,case_id=profile.CASE)
        reference=dict(identity=identity,last_sequence=1)
        entry_value=dict(runtime={'raw_evidence_ref':reference},sealed_probe={'raw_evidence_ref':reference})
        (attempt/'result.json').write_text(json.dumps(entry_value),encoding='utf-8')
        (attempt/'probe_trace.jsonl').write_text('{"SYNTHETIC_CACHE_TEST_ONLY":true}\n',encoding='utf-8')
        return attempt,entry_value

    def test_review_cache_reuse_binds_immutable_entry_raw_and_original_single_pass(self):
        module=ModuleType('_cr12_multi_robot_review');calls=[]
        def synthetic_review(*args,**kwargs):
            calls.append((args,kwargs));return dict(verified=False,complete=False,transport=dict(
                integrity_verified=True,decode_passes=1),errors=['SYNTHETIC_INCOMPLETE_REVIEW'])
        module.review_attempt_raw=synthetic_review
        with tempfile.TemporaryDirectory() as temp,patch.dict(sys.modules,{'_cr12_multi_robot_review':module}):
            attempt,value=self._raw_fixture(temp)
            first=review.raw_checks(value,attempt,shared=shared)
            second=review.raw_checks(value,attempt,shared=shared)
            self.assertEqual(len(calls),1);self.assertEqual(first['raw_decodes_this_call'],1)
            self.assertEqual(second['raw_decodes_this_call'],0);self.assertFalse(second['complete'])
            (attempt/'result.json').write_text('{"changed":true}',encoding='utf-8')
            with self.assertRaises(ValueError):review.raw_checks(value,attempt,shared=shared)
            self.assertEqual(len(calls),1)

    def test_interrupted_review_keeps_started_record_and_refuses_automatic_second_decode(self):
        module=ModuleType('_cr12_multi_robot_review');calls=[]
        def broken(*args,**kwargs):calls.append(1);raise TypeError('SYNTHETIC_OFFLINE_REVIEW_FAILURE')
        module.review_attempt_raw=broken
        with tempfile.TemporaryDirectory() as temp,patch.dict(sys.modules,{'_cr12_multi_robot_review':module}):
            attempt,value=self._raw_fixture(temp)
            with self.assertRaises(TypeError):review.raw_checks(value,attempt,shared=shared)
            self.assertTrue((attempt/'m2_independent_review_started.json').exists())
            self.assertFalse((attempt/'m2_independent_review.json').exists())
            with self.assertRaises(ValueError):review.raw_checks(value,attempt,shared=shared)
            self.assertEqual(len(calls),1)

    def test_actual_saved_entry_failure_is_narrow_engineering_reclassification_and_slot_stays_charged(self):
        attempt=profile.OUTPUT/'attempt_01'
        if not (attempt/'attempt_end.json').is_file():
            self.skipTest('Current actual entry-failure artifacts are unavailable')
        if len(review.read_rows(profile.OUTPUT/'repro/app_ledger.jsonl'))!=3:
            self.skipTest('The first-only recovery opportunity is already consumed; prior final02 preserves its check')
        entry_value=review.read_json(attempt/'result.json');outer=review.read_json(attempt/'supervisor_result.json')
        before={name:review.sha(attempt/name) for name in ('result.json','supervisor_result.json','attempt_end.json')}
        classification=review.reclassify_entry_preflight(attempt)
        self.assertTrue(classification['engineering_recovery_eligible'],classification['checks'])
        self.assertEqual(classification['owned_attempts_consumed'],1)
        self.assertEqual(classification['remaining_app_slots'],1)
        self.assertEqual(classification['owned_tree_seconds_charged'],outer['elapsed_seconds'])
        self.assertFalse(classification['historical_results_rewritten'])
        self.assertTrue(classification['original_verdict']['milestone_stop_required'])
        current=review.outcome(entry_value,outer)
        self.assertTrue(current['entry_preflight_declaration_review_required'])
        self.assertFalse(current['engineering_recovery_eligible']);self.assertTrue(current['milestone_stop_required'])
        self.assertFalse(current['constructor_recovery_eligible'])
        with tempfile.TemporaryDirectory(dir=profile.OUTPUT/'repro') as temp:
            record=Path(temp)/'offline.json';record.write_text(json.dumps(classification),encoding='utf-8')
            previous=review.read_json(attempt/'preflight.json');candidate=copy.deepcopy(previous)
            candidate['attempt_index']=2;candidate.pop('diagnostic_environment')
            source=review.HELPER;candidate['direct_input_sha256'][source]=review.sha(ROOT/source)
            delta=dict(changed_paths=[source],reference_sha256={source:previous['direct_input_sha256'][source]},
                current_sha256={source:candidate['direct_input_sha256'][source]},physical_contract_unchanged=True,
                evidence=[dict(path=record.relative_to(ROOT).as_posix(),sha256=review.sha(record),review='Actual small saved facts only')])
            candidate['recovery_reason']=dict(kind='reviewed_engineering_fix',previous_attempt=1,repair=delta,
                entry_preflight_reclassification=dict(path=record.relative_to(ROOT).as_posix(),sha256=review.sha(record)))
            # Only shared path/time lookup is a CPU seam; admission reads the
            # actual immutable prior result, preflight, owned facts and ledger.
            lookup=SimpleNamespace(attempt_path=lambda i:attempt,cumulative_tree_seconds=lambda s:outer['elapsed_seconds'])
            state={1:dict(events=['reserved','process_created','completed'])}
            review.admit_case(2,candidate,state,shared=lookup)
            candidate['diagnostic_environment']={}
            with self.assertRaises(ValueError):review.admit_case(2,candidate,state,shared=lookup)
            candidate.pop('diagnostic_environment');candidate['recovery_reason'].pop('entry_preflight_reclassification')
            with self.assertRaises(ValueError):review.admit_case(2,candidate,state,shared=lookup)
        for mode in ('message','physical_category','native_error','constructor','physics','remaining_pid','missing_stage','module_trace'):
            with self.subTest(mode=mode):
                e,o=copy.deepcopy(entry_value),copy.deepcopy(outer)
                if mode=='message':e['failures'][0]['message']='Other ValueError, including any physical rejection'
                elif mode=='physical_category':e['failures'][0]['category']='MOUNTED_GEOMETRY_FAILURE'
                elif mode=='native_error':e['native_errors']=[{'message':'actual native error'}]
                elif mode=='constructor':o['stage_names'].append('app_constructor_begin')
                elif mode=='physics':o['total_physics']=1
                elif mode=='remaining_pid':o['remaining_owned_pids']=[123]
                elif mode=='missing_stage':o['stage_names']=[]
                else:e['failures'][0]['traceback']='ValueError without exact preflight/guard stack'
                self.assertFalse(review.entry_preflight_declaration_failure(e,o))
                self.assertFalse(review.outcome(e,o)['engineering_recovery_eligible'])
        self.assertEqual(before,{name:review.sha(attempt/name) for name in before})
        self.evidence=dict(scope='CURRENT_SAVED_ENTRY_AND_OWNED_FACTS_OFFLINE_ONLY',actual_attempt=1,
            constructor_observed=False,owned_slot_consumed=1,new_apps=0,old_results_preserved=True)

if __name__=='__main__':unittest.main()

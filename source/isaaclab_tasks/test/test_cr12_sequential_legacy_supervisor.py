"""New serial contract reconciliation using actual adapter/fake physics ports."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import supervise_cr12_carrier_poisson_reference as s
import _cr12_sequential_legacy_contract as seq
import _cr12_fabric_off_execution_contract as old
import test_cr12_fabric_off_execution_supervisor as scaffolding
import test_cr12_sequential_legacy_runtime as runtime_ports
from test_cr12_carrier_poisson_supervisor import write


class SequentialSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.base=scaffolding.ExecutionSupervisorTests()
        self.base.setUp();self.addCleanup(self.base.doCleanups)
        self.root=self.base.f.root
        for owner,key,value in ((s,'SEQ_MODE',True),(s,'CANDIDATE',seq.CANDIDATE),
                (s,'RECOVERY_ROLES',set(seq.CASES)),(s,'LEDGER_SCHEMA',s.SEQ_LEDGER_SCHEMA),
                (seq,'ROOT',self.root)):
            p=patch.object(owner,key,value);p.start();self.addCleanup(p.stop)
        self.old_frozen=self.base.frozen
        previous=self.old_frozen(case=old.INIT);previous['candidate']=old.CANDIDATE
        asset=self.root/'asset.usda';asset.write_text('# SYNTHETIC CPU asset')
        previous['asset_sha256']={'asset.usda':s.owned.sha(asset)}
        for name in seq.UNCHANGED_INITIALIZATION_SOURCES:
            path=self.root/name
            if not path.exists():path.write_text('# SYNTHETIC unchanged input')
            previous['direct_input_sha256'][name]=s.owned.sha(path)
        self.previous=copy.deepcopy(previous)
        old_result=dict(candidate=old.CANDIDATE,case_id=old.INIT,run_role=old.INIT,target_attempts=0,
            project_native_capture='NOT_APPLICABLE',project_cupti_registration=False,
            project_native_capture_adapter_loaded=False,project_native_capture_resource_present=False,
            effective_app_fast_shutdown=True,runtime=dict(initialization_boundary_reached=True,
                native_parameters_complete=True,source_calls=dict(create=1,tensor_start=1,target=0),
                first_failure=None,observed_phase='OUTSIDE_STEP'))
        old_outer=dict(candidate=old.CANDIDATE,case_id=old.INIT,advance_allowed=True,init_qualification=True,
            experiment_evidence_status='PASS',simulation_stop_status='PASS',core_exit_status='CORE_NATURAL_EXIT_PASS',
            owned_remainder_status='OWNED_REMAINDER_ZERO',all_owned_processes_exited=True,remaining_owned_pids=[])
        directory=self.root/seq.HISTORICAL_INIT
        for name,value in (('preflight.json',previous),('result.json',old_result),
                           ('supervisor_result.json',old_outer),('probe_trace.jsonl',{'SYNTHETIC':True})):
            write(directory/name,value)
        self.history=dict(attempt_path=seq.HISTORICAL_INIT,
            **{key:s.owned.sha(directory/name) for key,name in seq.HISTORICAL_FILES.items()})
        for name in (s.ENTRY,s.SELF,'scripts/environments/_cr12_sequential_legacy_contract.py',
                     'scripts/environments/_cr12_sequential_legacy_runtime.py'):
            (self.root/name).write_text('# SYNTHETIC reviewed sequential wiring: '+name)
        self.base.frozen=self.frozen

    def frozen(self,index=1,case=old.TARGET,kind='initial_case'):
        from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
        value=self.old_frozen(index,case,kind)
        value.update(candidate=seq.CANDIDATE,profile=seq.profile_manifest(),limits=seq.limits(case),
            execution_conditions=seq.execution_conditions(RECOVERY_EXECUTION_CONDITIONS),
            sequential_contract=seq.observation_contract(),historical_init_reference=copy.deepcopy(self.history),
            asset_sha256=copy.deepcopy(self.previous['asset_sha256']))
        names=set(self.previous['direct_input_sha256'])|{'scripts/environments/_cr12_sequential_legacy_contract.py',
            'scripts/environments/_cr12_sequential_legacy_runtime.py'}
        value['direct_input_sha256']={name:s.owned.sha(self.root/name) for name in names}
        before,after=self.previous['direct_input_sha256'],value['direct_input_sha256']
        changed=sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p))
        value['initialization_compatibility']=dict(classification='sequential_guard_and_profile_wiring_only',
            initialization_semantics_unchanged=True,changed_paths=changed,
            reference_sha256={p:before.get(p) for p in changed},current_sha256={p:after.get(p) for p in changed},
            evidence=[dict(path='cpu.json',sha256=s.owned.sha(self.root/'cpu.json'))])
        return value

    def records(self,*,migrate=False,no_response=False):
        frozen,entry,outer=self.base.records(case=old.TARGET)
        fixture=runtime_ports.Fixture()
        fixture.runtime._endpoint_state_check=lambda phase=None:copy.deepcopy(entry['fabric_intervention']['snapshots'][phase])
        fixture.no_response=no_response
        workers=[runtime_ports.Worker(),runtime_ports.Worker()] if migrate else []
        try:
            for index in range(2 if no_response else 6):
                if workers:workers[index%2].call(fixture.step)
                else:fixture.step()
        finally:
            for worker in workers:worker.close()
        fixture.demo.on_simulation_event('STOPPED')
        entry.update(candidate=seq.CANDIDATE,runtime=fixture.runtime.summary(),sealed_probe=fixture.runtime.sealed_probe,
            historical_init_reference=copy.deepcopy(self.history),historical_initialization_is_current_app=False,
            current_fresh_initialization_required=True,sequential_contract=seq.observation_contract())
        outer['candidate']=seq.CANDIDATE
        attempt=s.attempt_path(1)
        self.save_trace(fixture.rows)
        write(attempt/'result.json',entry);write(attempt/'probe_result.json',{'probe':entry['sealed_probe']})
        outer['entry_result_sha256']=s.owned.sha(attempt/'result.json')
        write(attempt/'supervisor_result.json',outer)
        return frozen,entry,outer,fixture

    def save_trace(self,rows):
        (s.attempt_path(1)/'probe_trace.jsonl').write_text('\n'.join(json.dumps(dict(row,journal_sequence=i))
            for i,row in enumerate(rows,1))+'\n',encoding='utf-8')

    def test_profile_prepare_no_app_independent_budget_and_uninstrumented_environment(self):
        frozen=self.frozen();s._validate_common(frozen,1)
        with patch.object(s.subprocess,'Popen') as launch:s.prepare_attempt(1,frozen)
        launch.assert_not_called()
        command=s.build_command(s.attempt_path(1),s.check_frozen(1))
        self.assertIn('--sequential-legacy-milestone',command)
        self.assertNotIn('--fabric-off-execution-milestone',command)
        self.assertEqual(s.read_ledger(),{})
        self.assertEqual((s.app_limit(),s.cumulative_tree_limit()),(4,3600))
        self.assertFalse(s.capture_supported())
        env,_,_=s.build_child_environment(frozen,{'CUDA_LOG_FILE':'fake','CUDA_LAUNCH_BLOCKING':'1'})
        self.assertNotIn('CUDA_LOG_FILE',env);self.assertNotIn('CUDA_LAUNCH_BLOCKING',env)
        for index in (0,5):
            with self.subTest(index=index),self.assertRaises(ValueError):s.attempt_path(index)
        with self.assertRaises(ValueError):s.ledger_state([dict(schema=s.EXEC_LEDGER_SCHEMA,attempt_index=1,case_id=old.TARGET,event='reserved')])

    def test_actual_runtime_same_and_migrated_raw_pass_all_physical_and_closeout_gates(self):
        for migrated in (False,True):
            with self.subTest(migrated=migrated):
                _,entry,outer,_=self.records(migrate=migrated)
                result=s.execution_completion_checks(entry,outer,s.attempt_path(1))
                self.assertTrue(result['role_aware_closeout']['advance_allowed'],result)
                serial=result['protocol_records']['sequential_legacy']
                self.assertTrue(serial['complete'],serial)
                self.assertEqual(serial['thread_migrations'],5 if migrated else 0)
                self.assertTrue(result['protocol_records']['initialization_prefix']['complete'])
                self.assertEqual((entry['runtime']['responses'],entry['runtime']['holds']),(3,2))
                self.assertFalse(s.execution_outcome(entry,dict(outer,**result['role_aware_closeout']))['original_r1_qualification'])

    def test_missing_exit_owner_phase_identity_and_fake_seal_release_reject(self):
        _,entry,outer,fixture=self.records(migrate=True)
        for problem in ('missing_exit','bad_owner','bad_phase','generation','native_unowned','overlap',
                        'fake_seal_release','final_owner','stop_not_returned','missing_stop','early_stop'):
            with self.subTest(problem=problem):
                rows=copy.deepcopy(fixture.rows);bad=copy.deepcopy(entry)
                if problem=='missing_exit':rows.pop(next(i for i,r in enumerate(rows) if r['event']=='sequential_legacy_exit'))
                elif problem=='bad_owner':next(r for r in rows if r['event']=='target_return')['legacy_owner_token']=5
                elif problem=='bad_phase':next(r for r in rows if r['event']=='sequential_legacy_entry')['clock']['phase']='UNKNOWN'
                elif problem=='generation':next(r for r in rows if r['event']=='sequential_legacy_entry')['identity']['generation']=2
                elif problem=='native_unowned':next(r for r in rows if r['event']=='actual_read').pop('legacy_accepted_sequence')
                elif problem=='overlap':
                    ends=[r for r in rows if r['event']=='sequential_legacy_exit'];starts=[r for r in rows if r['event']=='sequential_legacy_entry']
                    starts[1]['monotonic_ns']=ends[0]['monotonic_ns']-1
                elif problem=='fake_seal_release':bad['sealed_probe']['sequential_guard']['completed_exits']=6
                elif problem=='final_owner':bad['runtime']['sequential_guard']['active_owner']={'owner_token':6}
                elif problem=='missing_stop':rows.pop(next(i for i,r in enumerate(rows) if r['event']=='sequential_stop_requested'))
                elif problem=='early_stop':next(r for r in rows if r['event']=='sequential_stop_requested')['issued_monotonic_ns']=1
                else:bad['runtime']['sequential_guard']['stop_request_returned']=False
                self.save_trace(rows)
                self.assertFalse(s.execution_completion_checks(bad,outer,s.attempt_path(1))['role_aware_closeout']['advance_allowed'])

    def test_migration_alone_cannot_replace_target_hold_native_or_resource_checks(self):
        _,entry,outer,fixture=self.records(migrate=True)
        for problem in ('target_return','hold','last_clock','native','core','remaining','shutdown'):
            with self.subTest(problem=problem):
                rows=copy.deepcopy(fixture.rows);bad=copy.deepcopy(entry);process=copy.deepcopy(outer)
                if problem=='target_return':rows.pop(next(i for i,r in enumerate(rows) if r['event']=='target_return'))
                elif problem=='hold':rows.pop(max(i for i,r in enumerate(rows) if r['event']=='interval_evidence'))
                elif problem=='last_clock':bad['runtime']['last_observed']['clock']['post_count']+=1
                elif problem=='native':bad['native_errors']=[{'physics_relevant':True}]
                elif problem=='core':process['owned_process_exit_records'][1]['actual_exit_code']=124
                elif problem=='remaining':process['remaining_owned_pids']=[22]
                else:bad['source_on_shutdown_returned']=False
                self.save_trace(rows)
                self.assertFalse(s.execution_completion_checks(bad,process,s.attempt_path(1))['role_aware_closeout']['advance_allowed'])

    def test_original_stopped_cleanup_context_cannot_move_to_legacy_owner(self):
        _,entry,outer,fixture=self.records(migrate=True)
        for problem in ('python_thread','native_thread','context','owner','missing','rejected','dispatch','summary_rejected','early'):
            with self.subTest(problem=problem):
                rows=copy.deepcopy(fixture.rows);bad=copy.deepcopy(entry)
                cleanup=next(row for row in rows if row['event']=='source_STOPPED_cleanup')
                if problem in ('python_thread','native_thread'):cleanup['cleanup_'+problem+'_id']+=1
                elif problem=='context':cleanup['cleanup_context_retained']=False
                elif problem=='owner':cleanup['owner_absent']=False
                elif problem=='missing':rows.remove(cleanup)
                elif problem=='rejected':rows.append(dict(cleanup,event='source_STOPPED_cleanup_not_executed'))
                elif problem=='dispatch':bad['runtime']['sequential_guard']['cleanup_dispatch']='DEFERRED_TO_OWNER'
                elif problem=='summary_rejected':bad['runtime']['sequential_guard']['cleanup_rejections']=[{'reason':'SYNTHETIC'}]
                else:
                    rows.remove(cleanup);rows.insert(next(i for i,r in enumerate(rows) if r['event']=='sequential_legacy_exit'),cleanup)
                self.save_trace(rows)
                self.assertFalse(s.execution_completion_checks(bad,outer,s.attempt_path(1))['role_aware_closeout']['advance_allowed'])

    def test_historical_binding_contract_and_capture_changes_reject(self):
        frozen=self.frozen();s.validate_sequential_contract(frozen,1)
        for field,value in (('sequential_contract',{}),('capture_plan',{}),('init_attempt',2),
                ('historical_init_reference',{}),('initialization_compatibility',{}),('execution_conditions',{})):
            with self.subTest(field=field),self.assertRaises((ValueError,KeyError)):
                bad=copy.deepcopy(frozen);bad[field]=value;s.validate_sequential_contract(bad,1)

    def test_credible_response_failure_requires_legal_complete_owner_exit_prefix(self):
        _,entry,outer,fixture=self.records(no_response=True)
        failure=entry['runtime']['first_failure']
        self.assertEqual(failure['category'],'REFERENCE_RESPONSE_NOT_OBSERVED',failure)
        prefix=s.sequential_record_checks(entry,s.attempt_path(1),require_complete=False)
        self.assertTrue(prefix['complete'],prefix)
        outer['sequential_failure_prefix']=prefix
        outcome=s.execution_outcome(entry,outer)
        self.assertTrue(outcome['physical_target_failure']);self.assertTrue(outcome['milestone_stop_required'])
        rows=[r for r in fixture.rows if r['event']!='sequential_legacy_exit'];self.save_trace(rows)
        outer['sequential_failure_prefix']=s.sequential_record_checks(entry,s.attempt_path(1),require_complete=False)
        self.assertFalse(s.execution_outcome(entry,outer)['physical_target_failure'])

    def test_readonly_reconcile_and_valid_pass_stop_cannot_be_restarted(self):
        frozen,entry,outer,_=self.records(migrate=True)
        self.base.complete(1,frozen,outer)
        before={name:s.owned.sha(s.attempt_path(1)/name) for name in
                ('preflight.json','result.json','supervisor_result.json','probe_trace.jsonl')}
        result=s.reconcile_attempt(1)
        self.assertTrue(result['advance_allowed'],result)
        self.assertTrue(result['target_pose_protocol_qualification']);self.assertFalse(result['qualified'])
        self.assertTrue(result['milestone_stop_required']);self.assertFalse(result['original_r1_qualification'])
        self.assertEqual(before,{name:s.owned.sha(s.attempt_path(1)/name) for name in before})
        following=self.frozen(2,kind='reviewed_engineering_fix')
        with self.assertRaisesRegex(ValueError,'ended this sequential milestone'):s.admit_case(2,following)

    def test_recording_repair_requires_actual_frozen_change_and_known_closed_tree(self):
        frozen,entry,outer,fixture=self.records(migrate=True)
        self.save_trace([r for r in fixture.rows if r['event']!='sequential_legacy_exit'])
        self.base.complete(1,frozen,outer)
        result=s.reconcile_attempt(1)
        self.assertFalse(result['advance_allowed']);self.assertFalse(result['milestone_stop_required'])
        following=self.frozen(2,kind='reviewed_engineering_fix')
        with self.assertRaisesRegex(ValueError,'concrete reviewed engineering change'):s.admit_case(2,following)
        (self.root/s.SELF).write_text('# SYNTHETIC targeted recording repair with source review')
        repaired=self.frozen(2,kind='reviewed_engineering_fix');s.admit_case(2,repaired)
        state=s.read_ledger();state[1]['elapsed_seconds']=3600.
        with self.assertRaisesRegex(ValueError,'budget exhausted'):s.admit_sequential_case(2,repaired,state)
        bad=copy.deepcopy(repaired);bad['closeout_policy']['schema']='weakened'
        with self.assertRaises(ValueError):s.admit_case(2,bad)

    def test_single_no_data_constructor_retry_uses_only_new_ledger(self):
        frozen=self.frozen();outer=dict(elapsed_seconds=2.,all_owned_processes_exited=True,remaining_owned_pids=[],
            app_ready_event=None,total_physics=0,target_attempts=0,milestone_stop_required=False)
        self.base.complete(1,frozen,outer)
        following=self.frozen(2,kind='same_condition_retry');s.admit_case(2,following)
        state=s.read_ledger();state[1]['recovery_kind']='same_condition_retry'
        with self.assertRaisesRegex(ValueError,'Only one unchanged'):s.admit_sequential_case(2,following,state)
        for key,value in (('capture_plan',{}),('execution_conditions',{})):
            with self.subTest(key=key),self.assertRaises(ValueError):
                bad=copy.deepcopy(following);bad[key]=value;s.admit_case(2,bad)


if __name__=='__main__':unittest.main(verbosity=2)

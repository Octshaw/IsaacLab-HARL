"""Offline appended authorization and observation admission; never creates a process."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import supervise_cr12_mobile_base_scan as S
from _cr12_policy_startup_recovery import recovery_manifest


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, allow_nan=False), encoding='utf-8')


class StartupBudgetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve(); self.output = self.root/'task'
        self.output.mkdir(); (self.output/'app_budget').mkdir()
        for key,value in (('ROOT', self.root), ('OUTPUT', self.output)):
            mock = patch.object(S, key, value); mock.start(); self.addCleanup(mock.stop)
        mock = patch.object(S.subprocess, 'Popen', side_effect=AssertionError('No process in CPU tests'))
        mock.start(); self.addCleanup(mock.stop)
        self.core = ['scripts/environments/'+name for name in (
            '_cr12_mobile_base_profile.py','_cr12_mobile_base.py','_cr12_mobile_native.py','_cr12_mobile_execution.py')]
        for name in self.core:
            p = self.root/name; p.parent.mkdir(parents=True,exist_ok=True);p.write_text('unchanged')
        self.changed = 'scripts/environments/new_observer.py'
        (self.root/self.changed).write_text('observation version 1')
        self.original = dict(profile=S.profile_manifest(), path_preflight={'frozen':'same'},
            direct_input_sha256={name:S.sha(self.root/name) for name in self.core})
        self.failure(1, self.original)
        self.reservation(1, maximum=2)
        S.record_process_creation(1, pid=101)
        self.refresh_amendment()

    def failure(self, index, frozen):
        folder = self.output/f'attempt_{index:02d}'
        write(folder/'preflight.json', frozen)
        write(folder/'result.json', dict(completed_physics_steps=0,controlled_step_attempted=False,
            authority_claims=[],authority_deliveries=[]))
        write(folder/'supervisor_result.json',dict(all_owned_processes_exited=True,remaining_owned_pids=[],
            console_drain_complete=True,supervisor_errors=[],timed_out=False,termination_requested=False,
            stage_names=['process_started','app_constructor_begin'],native_fault_evidence=[{'text':'access violation'}],
            integration_runtime_pass=False,classification='CR12_NATIVE_ROOT_MOVE_AND_SCAN_FAIL'))
        (folder/'console.log').write_text('native constructor failed',encoding='utf-8')

    def reservation(self, index, maximum=3):
        folder=self.output/f'attempt_{index:02d}'
        row=dict(task=S.TASK,maximum_apps=maximum,attempt_index=index,attempt=str(folder),
                 preflight_sha256=S.sha(folder/'preflight.json'))
        if index>=2:row['authorization_amendment_sha256']=S.sha(self.output/S.AMENDMENT_NAME)
        S.exclusive_json(S.budget_file(index,'reserved'),row)

    def refresh_amendment(self):
        files=['app_budget/attempt_01_reserved.json','app_budget/attempt_01_process_created.json',
            'attempt_01/preflight.json','attempt_01/supervisor_result.json','attempt_01/result.json']
        value=dict(version=1,task=S.TASK,amendment_id=S.AMENDMENT_ID,authorized_on='2026-10-11',
            historical_maximum_apps=2,historical_actual_processes_created=1,retained_original_balance=1,
            newly_added_apps=1,maximum_new_apps=2,effective_maximum_apps=3,allowed_new_attempts=[2,3],
            user_request_sha256=S.AUTHORIZATION_REQUEST_SHA256,
            purpose='instrumented_startup_diagnosis_then_original_move_scan',
            historical_evidence_sha256={(self.output/p).relative_to(self.root).as_posix():S.sha(self.output/p) for p in files})
        write(self.output/S.AMENDMENT_NAME,value)

    def frozen(self, index=2):
        prior=self.output/f'attempt_{index-1:02d}'
        value=copy.deepcopy(self.original)
        value['direct_input_sha256'][self.changed]=S.sha(self.root/self.changed)
        value.update(authorization_amendment_sha256=S.sha(self.output/S.AMENDMENT_NAME),
            startup_diagnostics=copy.deepcopy(S.STARTUP_DIAGNOSTICS),cpu_checks_passed=True)
        value['attempt_intent']=dict(kind='instrumented_diagnostic',previous_attempt=index-1,
            new_evidence_objectives=['Observe owned native client rectangle before constructor returns'],
            unresolved_explanations=['Native creation size differs from later settings'],
            distinguishability=['PID-matched window sample separates settings from actual client rectangle'],
            observation_ids=['owned_window_geometry_v1'],changed_input_paths=[self.changed],
            continue_original_business=True,prior_evidence_sha256={
                (prior/name).relative_to(self.root).as_posix():S.sha(prior/name)
                for name in ('result.json','supervisor_result.json','console.log')})
        return value

    def third(self):
        second=self.frozen();self.failure(2,second);self.reservation(2);S.record_process_creation(2,pid=202)
        (self.root/self.changed).write_text('observation version 2')
        third=self.frozen(3)
        third['attempt_intent'].update(observation_ids=['owned_window_geometry_v1','specific_creation_event_v2'],
            newly_identified_missing_observations=['First observation preceded the zero-height change'])
        return third

    def test_original_fact_preserved_and_appended_effective_budget(self):
        report=self.root/'historical_report.md';report.write_text('preserved report')
        amendment=S.read_json(self.output/S.AMENDMENT_NAME)
        amendment['historical_evidence_sha256'][report.relative_to(self.root).as_posix()]=S.sha(report)
        write(self.output/S.AMENDMENT_NAME,amendment)
        path=self.output/'app_budget/attempt_01_reserved.json'; before=path.read_bytes()
        status=S.retry_admission(2,self.frozen())
        self.assertEqual((status['maximum_apps'],status['actual_processes_created'],status['actual_new_processes_created']),(3,1,0))
        self.assertEqual(S.read_json(path)['maximum_apps'],2);self.assertEqual(path.read_bytes(),before)
        self.assertEqual(S.attempt_path(3),self.output/'attempt_03')
        with self.assertRaises(ValueError):S.attempt_path(4)

    def test_actual_creation_count_duplicate_unknown_and_exhaustion(self):
        frozen=self.frozen(); self.failure(2,frozen);S.reserve_attempt(2,frozen)
        self.assertEqual(S.budget_status()['unknown_creation_attempts'],1)
        with self.assertRaises(RuntimeError):S.retry_admission(3,{})
        S.record_process_creation(2,pid=202)
        with self.assertRaises(FileExistsError):S.record_process_creation(2,pid=202)
        (self.root/self.changed).write_text('version 2');third=self.frozen(3)
        third['attempt_intent'].update(observation_ids=['another_readonly_observation'],newly_identified_missing_observations=['missing sample'])
        self.failure(3,third);S.reserve_attempt(3,third);S.record_process_creation(3,pid=303)
        status=S.budget_status();self.assertEqual(status['actual_processes_created'],3)
        self.assertEqual(status['actual_new_processes_created'],2)
        with self.assertRaises(RuntimeError):S.retry_admission(3,third)

    def test_no_process_fact_does_not_claim_an_app_creation(self):
        frozen=self.frozen();self.failure(2,frozen);S.reserve_attempt(2,frozen)
        S.record_process_creation(2,error='Popen failed before a process existed')
        status=S.budget_status();self.assertEqual(status['actual_processes_created'],1)
        self.assertEqual(status['actual_new_processes_created'],0)
        with self.assertRaises(ValueError):S.record_process_creation(2,pid=202)

    def test_amendment_schema_and_historical_drift_rejected(self):
        path=self.output/S.AMENDMENT_NAME;original=S.read_json(path)
        for key,value in [('effective_maximum_apps',4),('maximum_new_apps',3),('historical_actual_processes_created',True),
            ('authorized_on','2026-10-12'),('user_request_sha256','0'*64),('task','other')]:
            bad=copy.deepcopy(original);bad[key]=value;write(path,bad)
            with self.subTest(field=key),self.assertRaises(ValueError):S.budget_status()
        write(path,original)
        (self.output/'attempt_01/result.json').write_text('{}')
        with self.assertRaises(ValueError):S.budget_status()

    def test_same_diagnostic_repeat_and_fake_changed_input_rejected(self):
        third=self.third();self.assertEqual(S.retry_admission(3,third)['actual_processes_created'],2)
        for kind in ('same_ids','no_missing','unchanged_source','wrong_prior_hash'):
            bad=copy.deepcopy(third)
            if kind=='same_ids':bad['attempt_intent']['observation_ids']=['owned_window_geometry_v1']
            elif kind=='no_missing':bad['attempt_intent']['newly_identified_missing_observations']=[]
            elif kind=='unchanged_source':bad['attempt_intent']['changed_input_paths']=[self.core[0]]
            else:bad['attempt_intent']['prior_evidence_sha256'][next(iter(bad['attempt_intent']['prior_evidence_sha256']))]='0'*64
            with self.subTest(case=kind),self.assertRaises(ValueError):S.retry_admission(3,bad)

    def test_concrete_third_fix_accepted_but_empty_claim_rejected(self):
        third=self.third();third['attempt_intent'].update(kind='local_engineering_fix',local_fix_evidence='Specific input propagation line from previous raw trace')
        self.assertEqual(S.retry_admission(3,third)['maximum_apps'],3)
        third['attempt_intent']['local_fix_evidence']=' '
        with self.assertRaises(ValueError):S.retry_admission(3,third)

    def test_physical_success_guard_or_unclean_tree_never_becomes_diagnostic(self):
        third=self.third();folder=self.output/'attempt_02'
        original_entry=S.read_json(folder/'result.json');original_result=S.read_json(folder/'supervisor_result.json')
        for case in ('completed_C','business_pass','physics','app_ready','kill','timeout','owned','drain'):
            entry,result=copy.deepcopy(original_entry),copy.deepcopy(original_result)
            if case=='completed_C':entry['authority_deliveries']=[{'outcome':'completed'}]
            elif case=='business_pass':entry['case_work_pass']=True
            elif case=='physics':entry.update(completed_physics_steps=1,controlled_step_attempted=True)
            elif case=='app_ready':result['stage_names'].append('app_ready')
            elif case=='kill':result['termination_requested']=True
            elif case=='timeout':result['timed_out']=True
            elif case=='owned':result['remaining_owned_pids']=[202]
            else:result['console_drain_complete']=False
            write(folder/'result.json',entry);write(folder/'supervisor_result.json',result)
            bad=self.frozen(3);bad['attempt_intent'].update(third['attempt_intent'])
            bad['attempt_intent']['prior_evidence_sha256']={
                (folder/name).relative_to(self.root).as_posix():S.sha(folder/name)
                for name in ('result.json','supervisor_result.json','console.log')}
            with self.subTest(case=case),self.assertRaises(RuntimeError):S.retry_admission(3,bad)

    def test_core_profile_path_and_byte_changes_refused(self):
        for case in ('profile','path','core','unqualified'):
            frozen=self.frozen()
            if case=='profile':frozen['profile']={}
            elif case=='path':frozen['path_preflight']={}
            elif case=='core':frozen['direct_input_sha256'][self.core[0]]='0'*64
            else:frozen['cpu_checks_passed']=False
            with self.subTest(case=case),self.assertRaises(RuntimeError):S.retry_admission(2,frozen)

    def test_opt_in_command_retains_original_tokens(self):
        frozen=dict(startup_recovery=recovery_manifest())
        original=S.build_command(self.output,frozen)
        self.assertNotIn('--mobile-startup-diagnostics',original)
        frozen['startup_diagnostics']=copy.deepcopy(S.STARTUP_DIAGNOSTICS)
        amended=S.build_command(self.output,frozen)
        self.assertEqual(amended.count('--mobile-startup-diagnostics'),1)
        self.assertEqual([x for x in amended if x!='--mobile-startup-diagnostics'],original)

    def test_observer_receives_only_given_owned_pids_and_is_read_only(self):
        class Observer:
            def __init__(self):self.calls=[]
            def collect(self,pids,stage,**kwargs):self.calls.append((pids,stage,kwargs))
            def summary(self):return {'read_only':True}
        observer=Observer();result=dict(stage_names=[],target_pid=None)
        S.observe_owned_windows(observer,[101,202],result)
        self.assertEqual(observer.calls[0],([101,202],'constructor_pending',dict(target_pid=None,force=False)))
        result.update(stage_names=['app_ready'],target_pid=202)
        S.observe_owned_windows(observer,[202],result,force=True)
        self.assertEqual(observer.calls[-1],([202],'app_ready',dict(target_pid=202,force=True)))
        self.assertTrue(result['window_observer']['read_only'])

    def test_actual_observer_constructor_contract_without_winapi(self):
        from _cr12_mobile_window_observer import OwnedWindowObserver
        from test_cr12_mobile_window_observer import FakeAPI
        observer=OwnedWindowObserver(self.output/'windows.jsonl',attempt_id='attempt_02',api=FakeAPI())
        observer.collect([], 'supervisor_before_process', force=True)
        self.assertEqual(observer.summary()['record_count'],1)
        self.assertTrue(observer.summary()['read_only'])

    def test_startup_milestones_do_not_conflate_business_or_exit(self):
        folder=self.output/'attempt_02';folder.mkdir()
        result=dict(target_pid=202,stage_names=['app_ready'],kit_log={'actual_graphics_api':'D3D12'},
            native_fault_evidence=[],conda_exit_code=1,target_exit_code=1)
        console=folder/'console.log'
        ready=S.base.PREFIX.decode('ascii')+json.dumps(dict(stage='app_ready',pid=202))+'\n'
        console.write_text(ready,encoding='utf-8')
        rows=[dict(schema=S.STARTUP_DIAGNOSTICS['schema'],pid=202,sequence=i,event='milestone',stage=stage,
                   monotonic_seconds=float(i)) for i,stage in enumerate(('constructor_begin','constructor_return','app_ready'))]
        path=folder/'startup_diagnostics.jsonl'
        def save(value):path.write_text(''.join(json.dumps(row)+'\n' for row in value),encoding='utf-8')
        save(rows);self.assertEqual(S.startup_diagnostic_checks(result,folder)['status'],'PASS')
        self.assertFalse(S.natural_exit_pass(result))
        for case in ('missing_return','foreign_pid','duplicate','graphics','fault'):
            changed=copy.deepcopy(rows);bad=copy.deepcopy(result)
            if case=='missing_return':changed[1]['stage']='unrelated'
            elif case=='foreign_pid':changed[1]['pid']=303
            elif case=='duplicate':changed[1]['sequence']=0
            elif case=='graphics':bad['kit_log']['actual_graphics_api']='UNKNOWN'
            else:
                console.write_text('Windows fatal exception: access violation\n'+ready,encoding='utf-8')
                bad['native_fault_evidence']=[{'text':'Windows fatal exception: access violation'}]
            save(changed)
            with self.subTest(case=case):self.assertEqual(S.startup_diagnostic_checks(bad,folder)['status'],'FAIL')
        save(rows)
        console.write_text(ready+'Windows fatal exception: access violation\n',encoding='utf-8')
        result['native_fault_evidence']=[{'text':'Windows fatal exception: access violation'}]
        self.assertEqual(S.startup_diagnostic_checks(result,folder)['status'],'PASS')
        result['native_fault_evidence'].append({'text':'GPU crash not in console'})
        self.assertEqual(S.startup_diagnostic_checks(result,folder)['status'],'UNKNOWN')


if __name__=='__main__':unittest.main()

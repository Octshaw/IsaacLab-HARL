"""New execution admission and raw reconciliation; synthetic CPU evidence only."""
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import supervise_cr12_carrier_poisson_reference as s
import _cr12_fabric_off_execution_contract as contract
import _cr12_role_aware_closeout as closeout
from test_cr12_carrier_poisson_supervisor import AdmissionFixture,write
import test_cr12_fabric_intervention_supervisor as old_fixture
from test_cr12_fabric_off_runtime import Fixture
from test_cr12_role_aware_closeout import process_rows


class ExecutionSupervisorTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        self.f=AdmissionFixture(directory.name)
        for owner,name,value in ((s,'ROOT',self.f.root),(s,'OUTPUT',self.f.output),(s,'RECOVERY_MODE',True),
            (s,'NATIVE_MODE',False),(s,'FABRIC_MODE',False),(s,'EXEC_MODE',True),(s,'RECOVERY_ROLES',contract.CASES),
            (s,'LEDGER_SCHEMA',s.EXEC_LEDGER_SCHEMA),(s,'CANDIDATE',contract.CANDIDATE),
            (s,'LIMITS',copy.deepcopy(contract.LIMITS)),(s.owned,'SOURCE_CONFIG',self.f.source)):
            change=patch.object(owner,name,value);change.start();self.addCleanup(change.stop)
        self.extra=['scripts/environments/'+name for name in ('_cr12_fabric_off_execution_contract.py',
            '_cr12_role_aware_closeout.py','_cr12_fabric_intervention.py','_cr12_fabric_initialization.py',
            '_cr12_fabric_off_target_runtime.py')]
        for name in self.extra:(self.f.root/name).write_text('# SYNTHETIC CPU dependency')
        self.historical='logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
        self.settings={'/physics/updateToUsd':dict(before=True,requested=True,observed=True)}
        self.original_scene=dict(admission_problems=[],fabric_enabled=True,gpu=True,rate=60,source='SYNTHETIC_COMPLETE_SCENE')
        write(self.f.root/self.historical,dict(reference_configuration=self.original_scene,source_kit_settings=self.settings))
        self.helpers={key:dict(path=path,sha256=s.owned.sha(path),purpose=closeout.HELPER_PURPOSES[key])
            for key,path in closeout.HELPER_PATHS.items()}

    def frozen(self,index=1,case=contract.INIT,kind='initial_case'):
        from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
        f=self.f.frozen(index,case,kind)
        f.update(run_role=case,limits=contract.limits(case),profile=contract.profile_manifest(),
            fabric_contract=contract.fabric_contract(case),closeout_policy=closeout.closeout_policy(),helper_images=self.helpers,
            execution_conditions=contract.execution_conditions(RECOVERY_EXECUTION_CONDITIONS),diagnostic_environment={},
            historical_fabric_on=dict(result_path=self.historical,result_sha256=s.owned.sha(self.f.root/self.historical)))
        f['direct_input_sha256'].update({name:s.owned.sha(self.f.root/name) for name in self.extra})
        f['recovery_reason'].update(purpose='SYNTHETIC new execution gate',change='New task uninstrumented role-aware closeout',
            falsifier='Missing original raw or core natural exit blocks progression',semantic_impact='No old R1 or D1 qualification',
            previous_evidence=[dict(path='cpu.json',sha256=s.owned.sha(self.f.root/'cpu.json'),review='SYNTHETIC CPU ONLY')])
        return f

    def records(self,index=1,case=contract.INIT):
        attempt=s.attempt_path(index);attempt.mkdir(parents=True,exist_ok=True);frozen=self.frozen(index,case)
        state=old_fixture.FabricSupervisorTests.state(self,s.fabric.OFF_CAPTURE);state['role']=case
        if case==contract.TARGET:state['snapshots']['execution_endpoint']=copy.deepcopy(state['snapshots']['initialization_endpoint'])
        fixture=Fixture(case)
        fixture.runtime._endpoint_state_check=lambda phase=None:copy.deepcopy(state['snapshots'][phase or 'initialization_endpoint'])
        for _ in range(1 if case==contract.INIT else 6):fixture.physics()
        fixture.demo.on_simulation_event('STOPPED')
        trace=[dict(row,journal_sequence=i) for i,row in enumerate(fixture.rows,1)]
        (attempt/'probe_trace.jsonl').write_text('\n'.join(json.dumps(row) for row in trace)+'\n')
        entry=dict(candidate=contract.CANDIDATE,case_id=case,run_role=case,runtime=fixture.runtime.summary(),
            sealed_probe=fixture.runtime.sealed_probe,fabric_intervention=state,
            reference_configuration=dict(self.original_scene,fabric_enabled=False),source_kit_settings=self.settings,
            native_view=dict(backend_ordinal=-1,count=1,valid=True,frontend='FrontendNumpy'),
            stage_outer_updates=2,playing_outer_updates=1,stage_elapsed_s=.02,playing_elapsed_s=.01,
            native_errors=[],secondary_failures=[],lab_reset_calls=0,explicit_simulate_fetch_render_calls=0,business_transitions=0,
            no_cr12=True,simulation_stop_requested=True,simulation_stop_returned=True,simulation_stopped_event_observed=True,
            source_on_shutdown_returned=True,project_native_capture='NOT_APPLICABLE',project_cupti_registration=False,
            project_native_capture_adapter_loaded=False,project_native_capture_resource_present=False,
            effective_app_fast_shutdown=True,original_r1_qualification=False,original_d1_qualification=False,
            initialization_reference_matched=case==contract.TARGET)
        rows=process_rows()[:2];roles=[]
        tracker=closeout.RoleTracker(policy=frozen['closeout_policy'],helper_images=self.helpers,launch_pid=21,target_pid=22,record=roles.append)
        for row in rows:tracker.observe(row,1.)
        tracker.reclaim_decision(rows,now=12.,closing_at=10.,sealed_stop=True)
        outer=dict(candidate=contract.CANDIDATE,case_id=case,run_role=case,conda_pid=21,target_pid=22,
            conda_exit_code=0,target_exit_code=0,job_assigned=True,process_resumed=True,all_owned_processes_exited=True,
            remaining_owned_pids=[],console_drain_complete=True,timed_out=False,termination_requested=False,
            supervisor_errors=[],stage_names=['process_started','app_constructor_begin','app_ready','app_close_begin'],
            owned_process_exit_records=rows,owned_process_identities_complete=True,process_exit_pass=True,
            source_config_unchanged=True,frozen_inputs_unchanged=True,target_image_matches_expected=True,native_fault_evidence=[],
            startup_diagnostics_result={'status':'PASS'},elapsed_seconds=20.,milestone_stop_required=False,
            cuda_launch_blocking_effective='UNSET',cuda_log_file_effective='UNSET',closeout_started_elapsed_s=10.,
            forced_termination_any=False,force_record_complete=True,force_events=[])
        write(attempt/'preflight.json',frozen);write(attempt/'result.json',entry)
        write(attempt/'probe_result.json',dict(probe=fixture.runtime.sealed_probe))
        outer['entry_result_sha256']=s.owned.sha(attempt/'result.json')
        write(attempt/'supervisor_result.json',outer)
        (attempt/'force_events.jsonl').write_text('')
        (attempt/'process_roles.jsonl').write_text('\n'.join(json.dumps(row) for row in roles)+'\n')
        return frozen,entry,outer

    def complete(self,index,frozen,outer):
        attempt=s.attempt_path(index);write(attempt/'preflight.json',frozen);write(attempt/'supervisor_result.json',outer)
        common=dict(attempt_index=index,case_id=frozen['case_id'],run_role=frozen['run_role'],preflight_sha256=s.owned.sha(attempt/'preflight.json'))
        s.append_ledger(dict(common,event='reserved',recovery_kind=frozen['recovery_reason']['kind']))
        s.append_ledger(dict(common,event='process_created',pid=21,app_budget_consumed=1))
        s.append_ledger(dict(common,event='completed',elapsed_seconds=outer['elapsed_seconds'],supervisor_sha256=s.owned.sha(attempt/'supervisor_result.json')))

    def test_new_case_caps_environment_and_no_launcher_during_prepare(self):
        frozen=self.frozen();s._validate_common(frozen,1)
        with patch.object(s.subprocess,'Popen') as launch:s.prepare_attempt(1,frozen)
        launch.assert_not_called()
        command=s.build_command(s.attempt_path(1),s.check_frozen(1))
        self.assertIn('--fabric-off-execution-milestone',command);self.assertNotIn('--full-extension-shutdown',command)
        self.assertFalse(s.capture_supported())
        env,overrides,removed=s.build_child_environment(frozen,{'CUDA_LOG_FILE':'external','CUDA_LAUNCH_BLOCKING':'1'},attempt=s.attempt_path(1))
        self.assertNotIn('CUDA_LOG_FILE',env);self.assertNotIn('CUDA_LAUNCH_BLOCKING',env)
        self.assertNotIn('CUDA_LOG_FILE',overrides);self.assertNotIn('CUDA_LAUNCH_BLOCKING',overrides)
        self.assertEqual((contract.limits(contract.INIT)['total_physics'],contract.limits(contract.TARGET)['total_physics']),(8,13))
        self.assertEqual(s.role_limits(frozen),dict(constructor_s=180,owned_tree_s=900,closing_s=60))
        budget=s.RecoveryStageBudget(100.,3600.,role_bounds=s.role_limits(frozen));budget.observe('closing_begin',110.)
        self.assertEqual(budget.stop_reason(165.),'closing');self.assertEqual(budget.hard_deadline(),170.)
        for field,value in [('capture_plan',{}),('closeout_recovery',s.fabric.closeout_contract()),('case_id','R1')]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                bad=self.frozen();bad[field]=value;s._validate_common(bad,1)

    def test_current_init_raw_qualifies_and_only_it_unlocks_target(self):
        frozen,entry,outer=self.records();self.complete(1,frozen,outer)
        result=s.reconcile_attempt(1)
        self.assertTrue(result['advance_allowed'],result);self.assertTrue(result['init_qualification'])
        self.assertFalse(result['qualified']);self.assertFalse(result['original_r1_qualification'])
        target=self.frozen(2,contract.TARGET,'conditional_target')
        target.update(init_attempt=1,init_reference=result['init_reference']);s.admit_case(2,target)
        for field,value in [('init_attempt',True),('init_reference',{}),('execution_conditions',{}),('direct_input_sha256',{})]:
            with self.subTest(field=field),self.assertRaises((ValueError,KeyError)):
                bad=copy.deepcopy(target);bad[field]=value;s.admit_case(2,bad)
        for field,value in [('simulation_stop_returned',False),('source_on_shutdown_returned',False),
            ('project_native_capture','ACTIVE'),('project_native_capture_adapter_loaded',True)]:
            with self.subTest(entry=field):
                bad=copy.deepcopy(entry);bad[field]=value
                self.assertFalse(s.execution_completion_checks(bad,outer,s.attempt_path(1))['role_aware_closeout']['advance_allowed'])

    def test_real_target_adapter_raw_initialization_and_original_protocol(self):
        frozen,entry,outer=self.records(case=contract.TARGET)
        result=s.execution_completion_checks(entry,outer,s.attempt_path(1))
        self.assertTrue(result['role_aware_closeout']['advance_allowed'],result)
        self.assertTrue(result['protocol_records']['complete'])
        self.assertTrue(result['protocol_records']['initialization_prefix']['complete'])
        for problem in ('initial_packet','initial_identity','no_init_ref','endpoint','first_failure','last_clock'):
            with self.subTest(problem=problem):
                bad=copy.deepcopy(entry)
                if problem=='initial_packet':bad['runtime']['native_parameter_packets']['get_masses']['descriptor']['dtype']='float64'
                elif problem=='initial_identity':bad['runtime']['initialization_view_identity']['backend_ordinal']=0
                elif problem=='no_init_ref':bad['initialization_reference_matched']=False
                elif problem=='endpoint':bad['runtime']['execution_endpoint_checked']=False
                elif problem=='last_clock':bad['runtime']['last_observed']['clock']['post_count']+=1
                else:bad['runtime']['first_failure']={'category':'REFERENCE_RESPONSE_NOT_OBSERVED'}
                self.assertFalse(s.execution_completion_checks(bad,outer,s.attempt_path(1))['role_aware_closeout']['advance_allowed'])
        outer.update(advance_allowed=True)
        self.assertTrue(s.execution_outcome(entry,outer)['target_pose_protocol_qualification'])
        self.assertFalse(s.execution_outcome(entry,outer)['original_r1_qualified'])

    def test_old_capture_exit_zero_or_unclosed_prior_does_not_qualify(self):
        with self.assertRaises(ValueError):s.admit_case(1,self.frozen(1,contract.TARGET,'conditional_target'))
        frozen,entry,outer=self.records();outer['all_owned_processes_exited']=False
        self.complete(1,frozen,outer)
        target=self.frozen(2,contract.TARGET,'conditional_target');target.update(init_attempt=1,init_reference={})
        with self.assertRaises(ValueError):s.admit_case(2,target)
        self.assertFalse(s.reconcile_attempt(1)['advance_allowed'])
        for index in (0,5):
            with self.subTest(index=index),self.assertRaises(ValueError):s.attempt_path(index)

    def test_actual_stop_timestamp_and_asynchronous_helper_exit_reserve(self):
        budget=s.RecoveryStageBudget(100.,3600.,role_bounds=s.role_limits(self.frozen()))
        item=dict(stage='execution_stop_requested',monotonic_seconds=110.)
        budget.observe('closing_begin',s.execution_stop_stamp(item,115.,100.))
        self.assertEqual(budget.hard_deadline(),170.)
        for value in (None,True,99.,116.,float('nan')):
            with self.subTest(timestamp=value),self.assertRaises(RuntimeError):
                s.execution_stop_stamp(dict(item,monotonic_seconds=value),115.,100.)
        registry=SimpleNamespace(auxiliary_reclaim_requested={23},
            roles=SimpleNamespace(identities={22:dict(role='CORE'),23:dict(role='AUXILIARY'),24:dict(role='UNKNOWN')}))
        self.assertEqual(s.execution_cleanup_targets(registry,[22,23,24]),[22,24])
        self.assertEqual(s.execution_cleanup_targets(registry,[23]),[])
        registry.auxiliary_reclaim_requested.add(22)
        self.assertEqual(s.execution_cleanup_targets(registry,[22,23]),[22])


if __name__=='__main__':unittest.main(verbosity=2)

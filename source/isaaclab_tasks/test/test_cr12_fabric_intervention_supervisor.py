"""Only new Fabric admission/initial-state reconciliation; fake physics, no App."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import supervise_cr12_carrier_poisson_reference as s
import _cr12_fabric_intervention_contract as contract
from test_cr12_carrier_poisson_supervisor import AdmissionFixture,write
from test_cr12_fabric_initialization import Fixture


class FabricSupervisorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver_sha=s.owned.sha('C:/Windows/System32/nvcuda.dll')
        cls.cupti_sha=s.owned.sha(s.CUPTI_LIBRARY)

    def setUp(self):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        self.f=AdmissionFixture(directory.name)
        for owner,name,value in ((s,'ROOT',self.f.root),(s,'OUTPUT',self.f.output),(s,'RECOVERY_MODE',True),
            (s,'NATIVE_MODE',False),(s,'FABRIC_MODE',True),(s,'RECOVERY_ROLES',set(contract.ROLES)),
            (s,'LEDGER_SCHEMA',s.FABRIC_LEDGER_SCHEMA),(s,'CANDIDATE',contract.CANDIDATE),
            (s,'LIMITS',copy.deepcopy(contract.LIMITS)),(s.owned,'SOURCE_CONFIG',self.f.source)):
            change=patch.object(owner,name,value);change.start();self.addCleanup(change.stop)
        self.extra=['scripts/environments/'+name for name in ('_cr12_fabric_intervention_contract.py',
            '_cr12_fabric_initialization.py','_cr12_fabric_intervention.py','_cr12_cupti_callback_capture.py')]
        for name in self.extra:
            path=self.f.root/name;path.write_text('# CPU synthetic dependency',encoding='utf-8')
        self.historical='logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
        self.settings={name:dict(before=value,requested=value,observed=value) for name,value in (
            ('persistent/app/viewport/displayOptions',9217),('/persistent/simulation/minFrameRate',60),
            ('/physics/updateVelocitiesToUsd',False),('/physics/updateToUsd',True))}
        self.original_scene=dict(admission_problems=[],fabric_enabled=True,tensors_enabled=True,
            source_objects=['SYNTHETIC_COMPLETE_TWO_CUBES_BEAM_ATTACHMENTS'],gpu=True,rate=60)
        write(self.f.root/self.historical,dict(reference_configuration=self.original_scene,source_kit_settings=self.settings))
        write(self.f.root/'capture_plan.json',dict(evidence_kind='SYNTHETIC_CPU_CAPTURE_PLAN'))

    def frozen(self,index=1,role=contract.OFF_CAPTURE,kind='diagnostic'):
        from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
        frozen=self.f.frozen(index,'R1',kind)
        frozen.update(run_role=role,profile=contract.profile_manifest(),fabric_contract=contract.fabric_contract(role),
            execution_conditions=contract.execution_conditions(RECOVERY_EXECUTION_CONDITIONS,role),diagnostic_environment={},
            historical_fabric_on=dict(result_path=self.historical,result_sha256=s.owned.sha(self.f.root/self.historical)))
        frozen['direct_input_sha256'].update({name:s.owned.sha(self.f.root/name) for name in self.extra})
        frozen['recovery_reason'].update(purpose='CPU independent initialization admission',change='One declared Fabric output intervention',
            falsifier='Missing original native boundary or error prevents confirmation',semantic_impact='No target or formal qualification',
            previous_evidence=[dict(path='cpu.json',sha256=s.owned.sha(self.f.root/'cpu.json'),review='Synthetic CPU only')])
        if contract.is_capture_role(role):
            frozen['capture_plan']=dict(tool='cuda_driver_error_log',output='capture/cuda_driver.log',
                driver_path='C:/Windows/System32/nvcuda.dll',driver_sha256=self.driver_sha,driver_version='32.0.16.1060',
                plan_path='capture_plan.json',plan_sha256=s.owned.sha(self.f.root/'capture_plan.json'),external_tool_process=False,
                automatic_replay=False,cuda_launch_blocking=False,supplement=dict(tool=s.NATIVE_SUPPLEMENT,
                    library_path=s.CUPTI_LIBRARY,library_sha256=self.cupti_sha,file_version='2023.1.1.0',expected_api_version=18,
                    output='capture/cupti_driver.jsonl',max_bytes=134217728,stack_frames=48,ring_events=256))
        if role==contract.ON_MATCH:
            frozen['on_match_justification']=dict(common_condition_changes=['new zero-target boundary wrapper'],
                distinguishing_question='Does the same wrapper change on initialization?',
                evidence=frozen['recovery_reason']['previous_evidence'])
        return frozen

    def state(self,role):
        expected=contract.expected_fabric_enabled(role)
        critical={name:True for name in ('omni.physx','omni.physx.tensors','omni.physics.tensors','omni.physx.demos','omni.physx.commands')}
        def snapshot(enabled,present,playing=False):
            return dict(fabric_enabled=enabled,critical_extensions=critical,stage_present=present,
                timeline_playing=playing,changes_from_baseline=dict(enabled=[],disabled=[] if enabled else [contract.EXTENSION],version_changed=[]),
                enabled_extension_ids={'SYNTHETIC':'CPU'},output_settings={name:False for name in s.FABRIC_OUTPUT_SETTINGS})
        return dict(schema='cr12_fabric_intervention_state_v1',role=role,extension=contract.EXTENSION,
            required_enabled=expected,intervention_applied=not expected,dependencies_isolated=True,
            intervention_count=0 if expected else 1,event_capture_errors=[],
            call_result='NOT_REQUESTED_ON_MATCH' if expected else True,snapshots=dict(
                before_intervention=snapshot(True,False),after_intervention=snapshot(expected,False),
                after_stage=snapshot(expected,True),pre_play=snapshot(expected,True),
                initialization_endpoint=snapshot(expected,True,True)))

    def capture(self,attempt,frozen,*,error=None):
        (attempt/'capture').mkdir(exist_ok=True)
        spec=frozen['capture_plan']['supplement']
        summary=dict(closed=True,tool_error=None,capture_truncated=False,callback_counts={'callbacks':2},
            unpersisted_events_evicted=0,first_error=None,first_fatal=None)
        rows=[dict(event='capture_start',pid=22,phase='target_before_app_launcher',spec=spec),
            dict(event='cupti_loaded_library',path=s.CUPTI_LIBRARY),
            dict(event='cupti_get_version',result=0,api_version=18),dict(event='cupti_subscribe',result=0),
            dict(event='cupti_enable_driver_domain',result=0,domain=1),dict(event='callback_coverage_begin',pid=22),
            dict(event='driver_api',seq=1,pid=22,site='exit',function='cuInit',result=0)]
        if error:rows.append(dict(event='driver_api',seq=2,pid=22,site='exit',**error))
        rows += [dict(event='callback_coverage_end'),dict(event='capture_stop',summary=summary,subscription_close_errors=[])]
        (attempt/spec['output']).write_text('\n'.join(json.dumps(row) for row in rows)+'\n',encoding='utf-8')
        (attempt/'capture/cuda_driver.log').write_text('',encoding='utf-8')

    def records(self,index=1,role=contract.OFF_CAPTURE,*,error=None):
        attempt=s.attempt_path(index);attempt.mkdir(parents=True,exist_ok=True)
        frozen=self.frozen(index,role);write(attempt/'preflight.json',frozen)
        lifecycle=self.state(role);fixture=Fixture(role)
        fixture.runtime._endpoint_state_check=lambda:copy.deepcopy(lifecycle['snapshots']['initialization_endpoint'])
        fixture.physics();fixture.demo.on_simulation_event('STOPPED')
        trace=[dict(row,journal_sequence=i) for i,row in enumerate(fixture.rows,1)]
        (attempt/'probe_trace.jsonl').write_text('\n'.join(json.dumps(row) for row in trace)+'\n',encoding='utf-8')
        entry=dict(case_id='R1',run_role=role,runtime=fixture.runtime.summary(),sealed_probe=fixture.runtime.sealed_probe,
            fabric_intervention=lifecycle,reference_configuration=dict(self.original_scene,fabric_enabled=contract.expected_fabric_enabled(role)),
            source_kit_settings=self.settings,stage_outer_updates=2,playing_outer_updates=1,stage_elapsed_s=.02,playing_elapsed_s=.01,
            native_errors=[],secondary_failures=[],lab_reset_calls=0,explicit_simulate_fetch_render_calls=0,business_transitions=0,
            no_cr12=True,simulation_stop_requested=True,simulation_stopped_event_observed=True)
        outer=dict(case_id='R1',run_role=role,conda_pid=21,target_pid=22,conda_exit_code=0,target_exit_code=0,
            job_assigned=True,process_resumed=True,all_owned_processes_exited=True,remaining_owned_pids=[],
            console_drain_complete=True,timed_out=False,termination_requested=False,supervisor_errors=[],
            stage_names=['process_started','app_constructor_begin','app_ready','app_close_begin'],
            owned_process_exit_records=[dict(pid=21,creation_filetime=101,actual_exit_code=0),
                                        dict(pid=22,creation_filetime=102,actual_exit_code=0)],
            owned_process_identities_complete=True,process_exit_pass=True,source_config_unchanged=True,frozen_inputs_unchanged=True,
            target_image_matches_expected=True,native_fault_evidence=[],startup_diagnostics_result={'status':'PASS'},
            elapsed_seconds=20.,milestone_stop_required=False,cuda_launch_blocking_effective='UNSET',
            cuda_log_file_effective='UNSET' if role==contract.OFF_CONFIRM else str(attempt/'capture/cuda_driver.log'),
            capture_summary=dict(capture_validity='NOT_RUN' if role==contract.OFF_CONFIRM else 'NOT_CONFIRMED',
                capture_truncated=False,read_error=None,first_native_failure=None,external_stop_request=None))
        write(attempt/'result.json',entry);write(attempt/'supervisor_result.json',outer)
        (attempt/'force_events.jsonl').write_text('',encoding='utf-8')
        if contract.is_capture_role(role):self.capture(attempt,frozen,error=error)
        return frozen,entry,outer

    def complete(self,index,frozen,outer):
        attempt=s.attempt_path(index);write(attempt/'preflight.json',frozen);write(attempt/'supervisor_result.json',outer)
        common=dict(attempt_index=index,case_id='R1',run_role=frozen['run_role'],preflight_sha256=s.owned.sha(attempt/'preflight.json'))
        s.append_ledger(dict(common,event='reserved',recovery_kind=frozen['recovery_reason']['kind']))
        s.append_ledger(dict(common,event='process_created',pid=21,app_budget_consumed=1))
        s.append_ledger(dict(common,event='completed',elapsed_seconds=outer['elapsed_seconds'],
            supervisor_sha256=s.owned.sha(attempt/'supervisor_result.json')))

    def test_prepare_profile_budget_and_capture_conditions_are_independent(self):
        frozen=self.frozen();s._validate_common(frozen,1)
        self.assertEqual(s.app_limit(),4);self.assertEqual(s.cumulative_tree_limit(),3600)
        self.assertEqual(s.role_limits(frozen),dict(constructor_s=180,owned_tree_s=900,closing_s=60))
        b=s.RecoveryStageBudget(100.,3600.,role_bounds=s.role_limits(frozen));b.observe('app_constructor_begin',101.)
        self.assertEqual(b.hard_deadline(),281.);b.observe('app_ready',102.);self.assertEqual(b.hard_deadline(),1000.)
        b.observe('closing_begin',110.);self.assertEqual(b.hard_deadline(),170.)
        with patch.object(s.subprocess,'Popen') as launch:s.prepare_attempt(1,frozen)
        launch.assert_not_called();self.assertEqual(s.read_ledger(),{})
        command=s.build_command(s.attempt_path(1),s.check_frozen(1))
        self.assertIn('--fabric-intervention-milestone',command);self.assertNotIn('--native-recovery-milestone',command)
        for role in contract.ROLES:
            with self.subTest(role=role):
                f=self.frozen(role=role,kind='matched_on_comparison' if role==contract.ON_MATCH else 'diagnostic')
                env,_,removed=s.build_child_environment(f,{'CUDA_LOG_FILE':'foreign','CUDA_LAUNCH_BLOCKING':'1'},attempt=s.attempt_path(1))
                self.assertNotIn('CUDA_LAUNCH_BLOCKING',env)
                self.assertEqual('CUDA_LOG_FILE' in env,contract.is_capture_role(role))

    def test_first_role_contract_and_old_formal_qualification_are_not_interchangeable(self):
        for role in (contract.OFF_CONFIRM,contract.ON_MATCH):
            with self.subTest(first=role),self.assertRaises(ValueError):s.admit_case(1,self.frozen(role=role))
        for field,value in [('case_id','D1'),('profile',s.protocol_manifest()),('fabric_contract',{}),('r1_attempt',1)]:
            with self.subTest(contract=field),self.assertRaises(ValueError):
                bad=self.frozen();bad[field]=value;s._validate_common(bad,1)
        for role in (contract.OFF_CAPTURE,contract.ON_MATCH):
            with self.subTest(missing_tool=role),self.assertRaises(ValueError):
                bad=self.frozen(role=role);del bad['capture_plan']['supplement'];s.validate_recovery_contract(bad,1)
        with self.assertRaises(ValueError):
            bad=self.frozen(role=contract.OFF_CONFIRM);bad['capture_plan']=self.frozen()['capture_plan'];s.validate_recovery_contract(bad,1)

    def test_real_initialization_fixture_reconciles_and_confirm_removes_only_tools(self):
        frozen,entry,outer=self.records();self.complete(1,frozen,outer)
        result=s.reconcile_attempt(1)
        self.assertTrue(result['diagnostic_initialization_pass'],result)
        self.assertFalse(result['qualified']);self.assertEqual(len(result['checks']),7)
        confirm=self.frozen(2,contract.OFF_CONFIRM,'conditional_confirmation')
        confirm.update(capture_attempt=1,capture_reference=result['capture_reference']);s.admit_case(2,confirm)
        for field in ('capture_reference','capture_attempt','direct_input_sha256','historical_fabric_on'):
            with self.subTest(changed=field),self.assertRaises((ValueError,KeyError)):
                bad=copy.deepcopy(confirm);bad[field]={} if field!='capture_attempt' else True;s.admit_case(2,bad)
        _,e2,o2=self.records(2,contract.OFF_CONFIRM)
        checks=s.fabric_completion_checks(e2,o2,s.attempt_path(2));self.assertTrue(all(checks['checks'].values()),checks)
        o2.update(diagnostic_initialization_pass=True,completion_checks=checks['checks'])
        outcome=s.fabric_outcome(e2,o2,run_role=contract.OFF_CONFIRM)
        self.assertTrue(outcome['milestone_stop_required']);self.assertFalse(outcome['original_r1_qualified'])

    def test_missing_boundary_fabric_cascade_source_change_and_bad_actual_fail_closed(self):
        frozen,entry,outer=self.records()
        routing=copy.deepcopy(entry);routing['source_kit_settings']['/physics/updateToUsd']['before']=False
        self.assertTrue(all(s.fabric_completion_checks(routing,outer,s.attempt_path(1))['checks'].values()))
        for label in ('not_reached','enabled','cascade','endpoint_setting_changed','endpoint_setting_missing',
                'scene','kit_requested','kit_observed','target','bad_actual','bad_dtype','physics9','no_exit'):
            with self.subTest(label=label):
                changed=copy.deepcopy(entry);o=copy.deepcopy(outer)
                if label=='not_reached':changed['runtime']['initialization_boundary_reached']=False
                elif label=='enabled':changed['fabric_intervention']['snapshots']['pre_play']['fabric_enabled']=True
                elif label=='cascade':changed['fabric_intervention']['snapshots']['pre_play']['critical_extensions']['omni.physx.tensors']=False
                elif label=='endpoint_setting_changed':changed['fabric_intervention']['snapshots']['initialization_endpoint']['output_settings'][s.FABRIC_OUTPUT_SETTINGS[0]]=True
                elif label=='endpoint_setting_missing':del changed['fabric_intervention']['snapshots']['initialization_endpoint']['output_settings'][s.FABRIC_OUTPUT_SETTINGS[-1]]
                elif label=='scene':changed['reference_configuration']['gpu']=False
                elif label=='kit_requested':changed['source_kit_settings']['/physics/updateToUsd']['requested']=False
                elif label=='kit_observed':changed['source_kit_settings']['/physics/updateToUsd']['observed']=False
                elif label=='target':changed['runtime']['target_attempts']=1
                elif label=='bad_actual':changed['runtime']['last_observed']['pose_xyzw'][0]=float('nan')
                elif label=='bad_dtype':changed['runtime']['native_parameter_packets']['get_masses']['descriptor']['dtype']='float64'
                elif label=='physics9':changed['runtime']['physics'].update(started=9,completed=9,total_completed=9,drain_completed=9)
                else:o['process_exit_pass']=False
                result=s.fabric_completion_checks(changed,o,s.attempt_path(1))
                self.assertFalse(all(result['checks'].values()),result)

    def test_nonfatal_original_free_error_blocks_confirm_without_becoming_fatal(self):
        frozen,entry,outer=self.records(error=dict(function='cuMemFreeHost',result=1))
        self.complete(1,frozen,outer);result=s.reconcile_attempt(1)
        self.assertFalse(result['diagnostic_initialization_pass'])
        audit=s.fabric_native_audit(entry,outer,s.attempt_path(1))
        self.assertFalse(audit['clean']);self.assertEqual(audit['blocking_returns'][0]['result'],1)
        self.assertIsNone(outer['capture_summary']['first_native_failure'])
        confirm=self.frozen(2,contract.OFF_CONFIRM,'conditional_confirmation')
        confirm.update(capture_attempt=1,capture_reference={})
        with self.assertRaises(ValueError):s.admit_case(2,confirm)
        # Known normal async query status has distinct semantics and does not fail F.
        self.capture(s.attempt_path(1),frozen,error=dict(function='cuStreamQuery',result=600))
        self.assertTrue(s.fabric_native_audit(entry,outer,s.attempt_path(1))['clean'])

    def test_capture_coverage_tool_failure_and_control_return_do_not_imply_success(self):
        frozen,entry,outer=self.records();attempt=s.attempt_path(1)
        path=attempt/'capture/cupti_driver.jsonl';original=path.read_text()
        for case in ('missing_close','tool_error','pid_mismatch','truncated','lost_first_error'):
            with self.subTest(case=case):
                rows=[json.loads(line) for line in original.splitlines()]
                if case=='missing_close':rows=rows[:-1]
                elif case=='tool_error':rows[-1]['summary']['tool_error']='SYNTHETIC_TOOL_FAILURE'
                elif case=='pid_mismatch':rows[0]['pid']=999
                elif case=='truncated':rows[-1]['summary']['capture_truncated']=True
                else:rows[-1]['summary']['first_error']={'function':'cuMemFreeHost','result':1}
                path.write_text('\n'.join(json.dumps(row) for row in rows)+'\n')
                self.assertFalse(s.fabric_native_audit(entry,outer,attempt)['clean'])
        path.write_text(original)
        data=s.fabric_completion_checks(entry,outer,attempt);outer['completion_checks']=data['checks']
        outer['diagnostic_initialization_pass']=True
        self.assertFalse(s.fabric_outcome(entry,outer,run_role=contract.OFF_CAPTURE)['milestone_stop_required'])

    def test_matched_on_requires_one_distinct_question_and_cannot_substitute_capture(self):
        frozen,entry,outer=self.records();self.complete(1,frozen,outer)
        matched=self.frozen(2,contract.ON_MATCH,'matched_on_comparison');s.admit_case(2,matched)
        for value in ({},{'common_condition_changes':[],'distinguishing_question':'same failure'}):
            with self.subTest(justification=value),self.assertRaises(ValueError):
                bad=copy.deepcopy(matched);bad['on_match_justification']=value;s.admit_case(2,bad)
        _,e2,o2=self.records(2,contract.ON_MATCH);self.complete(2,matched,o2)
        with self.assertRaises(ValueError):s.admit_case(3,self.frozen(3,contract.ON_MATCH,'matched_on_comparison'))
        confirm=self.frozen(3,contract.OFF_CONFIRM,'conditional_confirmation')
        confirm.update(capture_attempt=2,capture_reference={})
        with self.assertRaises(ValueError):s.admit_case(3,confirm)

    def test_four_apps_unresolved_reservation_and_single_constructor_retry(self):
        frozen=self.frozen();outer=dict(all_owned_processes_exited=True,elapsed_seconds=20.,
            milestone_stop_required=False,app_ready_event=None,total_physics=0,run_role=contract.OFF_CAPTURE)
        self.complete(1,frozen,outer)
        two=self.frozen(2,kind='same_condition_retry');s.admit_case(2,two);self.complete(2,two,outer)
        with self.assertRaises(ValueError):s.admit_case(3,self.frozen(3,kind='same_condition_retry'))
        for index in (3,4):self.complete(index,self.frozen(index),outer)
        self.assertEqual(len(s.read_ledger()),4)
        with self.assertRaises(ValueError):s.attempt_path(5)
        rows=s._jsonl(s.OUTPUT/'repro/app_ledger.jsonl')
        with self.assertRaises(ValueError):s.ledger_state(rows+[dict(rows[0],attempt_index=5)])
        state=s.read_ledger();state[4]['events']=['reserved']
        with patch.object(s,'read_ledger',return_value=state),self.assertRaises(ValueError):s.admit_case(5,self.frozen(5))
        limited=s.RecoveryStageBudget(100.,15.,role_bounds=s.role_limits(frozen))
        self.assertEqual(limited.stop_reason(105.),'milestone_cumulative')

    def test_reviewed_full_extension_closeout_keeps_natural_exit_gate_and_confirmation_binding(self):
        from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
        frozen,entry,outer=self.records()
        self.assertNotIn('--full-extension-shutdown',s.build_command(s.attempt_path(1),frozen))
        outer.update(termination_requested=True,forced_termination_any=True,process_exit_pass=False)
        outer['owned_process_exit_records'].append(dict(pid=23,creation_filetime=103,actual_exit_code=124))
        force=dict(schema='cr12_gc_force_v1',request_id='synthetic-sidecar',actor='supervisor',api='TerminateProcess',
            pid=23,creation_filetime=103,ownership='verified_same_attempt_job',exit_code_requested=124)
        (s.attempt_path(1)/'force_events.jsonl').write_text('\n'.join(json.dumps(row) for row in (
            dict(force,event='request'),dict(force,event='return',returned=True,actual_exit_code=124)))+'\n',encoding='utf-8')
        self.complete(1,frozen,outer)
        prior=s.reconcile_attempt(1)
        self.assertFalse(prior['diagnostic_initialization_pass']);self.assertFalse(prior['checks']['G_zero_target_counts_stop_and_exit'])
        fixed=self.frozen(2,kind='reviewed_engineering_fix')
        fixed['closeout_recovery']=contract.closeout_contract()
        fixed['execution_conditions']=contract.execution_conditions(RECOVERY_EXECUTION_CONDITIONS,
            contract.OFF_CAPTURE,full_extension_shutdown=True)
        s._validate_common(fixed,2);s.admit_case(2,fixed)
        self.assertFalse(s.same_execution(frozen,fixed))
        self.assertIn('--full-extension-shutdown',s.build_command(s.attempt_path(2),fixed))
        for problem in ('manifest','condition','missing_manifest','old_kind','same_condition'):
            with self.subTest(rejected=problem),self.assertRaises(ValueError):
                bad=copy.deepcopy(fixed)
                if problem=='manifest':bad['closeout_recovery']['value']=True
                elif problem=='condition':bad['execution_conditions']['app_fast_shutdown']=True
                elif problem=='missing_manifest':del bad['closeout_recovery']
                elif problem=='old_kind':bad['recovery_reason']['kind']='engineering_repair'
                else:bad['recovery_reason']['kind']='same_condition_retry'
                s.admit_case(2,bad)
        with patch.object(s,'FABRIC_MODE',False),self.assertRaisesRegex(ValueError,'restricted'):
            s._validate_common(fixed,2)
        _,e2,o2=self.records(2)
        write(s.attempt_path(2)/'preflight.json',fixed)
        e2.update(closeout_recovery=contract.closeout_contract(),effective_app_fast_shutdown=False)
        for observation in (True,'NOT_OBSERVED'):
            with self.subTest(effective=observation):
                changed=copy.deepcopy(e2);changed['effective_app_fast_shutdown']=observation
                self.assertFalse(s.fabric_completion_checks(changed,o2,s.attempt_path(2))['checks']['G_zero_target_counts_stop_and_exit'])
        still_forced=copy.deepcopy(o2);still_forced['process_exit_pass']=False
        self.assertFalse(s.fabric_completion_checks(e2,still_forced,s.attempt_path(2))['checks']['G_zero_target_counts_stop_and_exit'])
        write(s.attempt_path(2)/'result.json',e2);self.complete(2,fixed,o2)
        captured=s.reconcile_attempt(2);self.assertTrue(captured['diagnostic_initialization_pass'],captured)
        confirm=self.frozen(3,contract.OFF_CONFIRM,'conditional_confirmation')
        confirm.update(closeout_recovery=contract.closeout_contract(),capture_attempt=2,capture_reference=captured['capture_reference'])
        confirm['execution_conditions']=contract.execution_conditions(RECOVERY_EXECUTION_CONDITIONS,
            contract.OFF_CONFIRM,full_extension_shutdown=True)
        s.admit_case(3,confirm)
        del confirm['closeout_recovery'];del confirm['execution_conditions']['app_fast_shutdown']
        with self.assertRaises(ValueError):s.admit_case(3,confirm)


if __name__=='__main__':unittest.main(verbosity=2)

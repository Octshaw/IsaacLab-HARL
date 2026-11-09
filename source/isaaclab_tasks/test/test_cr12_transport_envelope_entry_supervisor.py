"""New entry/recording and pure supervisor tests; canonical CPU doubles are not runtime qualification."""
from __future__ import annotations
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import run_cr12_transport_envelope_hold as entry
import supervise_cr12_transport_envelope_hold as supervisor
import _cr12_transport_envelope_hold_profile as profile
import test_cr12_transport_envelope_host as canonical


def completed_fixture(directory):
    f=canonical.HostFixture(directory)
    trace=[]
    for _ in range(10):
        receipt=f.step()
        assert receipt.terminal_historical_payload==()
        trace.append(dict(ordinary_nonterminal_transition=f.host.total_transitions,
            physics_ticks=f.recorder.result['completed_physics_steps'],
            after=canonical.canonical.host_module.publication_summary(f.facade.read_current()),
            terminal_historical_rows=0,terminal_ack_completed=False,claims=len(f.host.claims),deliveries=0))
    (Path(directory)/'envelope_lifecycle_trace.jsonl').write_text(
        ''.join(json.dumps(row)+'\n' for row in trace),encoding='utf-8')
    entry.preserve_envelope_diagnostic(f.host,f.recorder,{'profile':profile.profile_manifest()},window_complete=True)
    return f


class EntryEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.f=completed_fixture(cls.temp.name)
        cls.evidence=copy.deepcopy(cls.f.recorder.result)
        cls.rows=[json.loads(line) for line in cls.f.host.mobile_control.raw_path.read_text().splitlines()]
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_actual_preserve_success_retains_cpu_provenance_and_live_canonical_claim(self):
        e=self.evidence;d=e['transport_diagnostic'];rt=d['envelope_runtime']
        self.assertEqual((d['last_observed_physics_tick'],d['last_fully_guarded_tick']),(120,120))
        self.assertTrue(d['diagnostic_evidence_complete']);self.assertTrue(d['numeric_evidence_valid'])
        self.assertEqual(e['secondary_failures'],[])
        self.assertEqual(e['current_at_diagnostic_stop']['ownership'],[[0]])
        self.assertEqual(e['current_at_diagnostic_stop']['completion_count'],[[0]])
        self.assertTrue(d['lifecycle']['authority_claim_committed'])
        self.assertEqual(d['lifecycle']['claims'],1);self.assertEqual(d['lifecycle']['pending_terminal_slots'],0)
        self.assertEqual(e['terminal_transport'],{'historical_rows':0,'ack_completed':False})
        self.assertEqual(d['native']['provider']['device'],'cpu')
        self.assertEqual(rt['q_ref_freeze_count'],1);self.assertGreater(abs(rt['q_ref'][4]),.1*3.141592653589793/180)
        self.assertFalse(e['business_execution_pass']);self.assertFalse(e['original_move_scan_pass'])
        self.assertEqual(d['counters']['root_pose_writes'],0)
        entry.require_complete_recording(SimpleNamespace(result=e))

    def test_real_row_identity_geometry_and_controller_chain_pass(self):
        self.assertTrue(supervisor.validate_hold_rows(self.rows,self.evidence['transport_diagnostic'],
            self.evidence['mobile_execution']['adapter_binding']))

    def test_actual_cpu_native_counts_include_same_clock_admission_read(self):
        d=self.evidence['transport_diagnostic'];n=d['native'];p=n['provider'];ec=d['envelope_runtime']['check_counts']
        self.assertEqual(p['device'],'cpu');self.assertEqual(p['native_reads'],122)
        self.assertEqual(p['read_attempts'],122);self.assertEqual(p['synchronization_calls'],122)
        self.assertTrue(all(v==122 for v in p['getter_calls'].values()))
        self.assertEqual(n['hold_no_write_checks'],120);self.assertEqual(n['observations'],120)
        for key in ('identity','root_body','fk','jacobian','instantaneous_twist'):
            self.assertEqual(n['check_counts'][key],121)
        for key in ('clock','root_tracking','root_interval_velocity','base_native_speed','base_actual_increment','base_native_acceleration'):
            self.assertEqual(n['check_counts'][key],120)
        for key in ('pre_envelope','pre_interval','post_envelope','pre_actual_control','command_commit','fully_guarded'):
            self.assertEqual(ec[key],120)
        self.assertEqual(ec['binding_admission'],1);self.assertEqual(ec['initial_envelope'],1)
        self.assertTrue(all(v==120 for v in self.evidence['pose_summary']['guard_pass_counts'].values()))

    def test_row_tampering_fails_closed_without_reproducing_control_formula(self):
        cases=[('fully_guarded',False),('business_step',119),('q_ref_sha256','0'*64),('integrator_generation',121)]
        for key,value in cases:
            with self.subTest(key=key):
                rows=copy.deepcopy(self.rows);rows[-1][key]=value
                self.assertFalse(supervisor.validate_hold_rows(rows,self.evidence['transport_diagnostic'],
                    self.evidence['mobile_execution']['adapter_binding']))
        for side in ('pre_envelope','post_envelope'):
            with self.subTest(side=side):
                rows=copy.deepcopy(self.rows);rows[-1][side]['parts_bounds_B'][0]['upper'][0]=.6
                self.assertFalse(supervisor.validate_hold_rows(rows,self.evidence['transport_diagnostic'],
                    self.evidence['mobile_execution']['adapter_binding']))
        for key,value in [('minimum_self_separation_m',0.),('minimum_arm_ground_m',-.1),('intersample_dynamics_proved',True)]:
            with self.subTest(interval=key):
                rows=copy.deepcopy(self.rows);rows[-1]['pre_interval'][key]=value
                self.assertFalse(supervisor.validate_hold_rows(rows,self.evidence['transport_diagnostic'],
                    self.evidence['mobile_execution']['adapter_binding']))
        for key,value in [('actual_q',[.01]*6),('clock',[3,42.])]:
            with self.subTest(command=key):
                rows=copy.deepcopy(self.rows);rows[1]['command_input'][key]=value
                if key=='actual_q':rows[1]['command_input']['q']=value
                self.assertFalse(supervisor.validate_hold_rows(rows,self.evidence['transport_diagnostic'],
                    self.evidence['mobile_execution']['adapter_binding']))

    def test_actual_contact_failure_physical_first_poison_is_optional_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            f=canonical.HostFixture(directory)
            def fault(tick,plant):
                if tick==5:f.host.session.contact_sensor.matrix.array[0,0,0,0]=.10001
            f.sim.step_callback=fault
            with self.assertRaises(canonical.fixtures.DriveCheckError) as caught:f.step()
            saved=[];f.recorder.save=lambda:saved.append(copy.deepcopy(f.recorder.result))
            entry.preserve_envelope_diagnostic(f.host,f.recorder,{},primary_error=caught.exception)
            e=f.recorder.result;d=e['transport_diagnostic']
            self.assertEqual(d['stop_reason'],'OTHER_PHYSICAL_GUARD')
            self.assertEqual(d['first_failure']['category'],'forbidden_contact')
            self.assertEqual((d['last_observed_physics_tick'],d['last_fully_guarded_tick']),(5,4))
            self.assertTrue(d['physical_evidence']['last_observed']['native_stale'])
            self.assertTrue(d['lifecycle']['authority_claim_committed'])
            self.assertIsNone(d['lifecycle']['pending_terminal_slots'])
            self.assertEqual(d['optional_diagnostics']['pending_terminal_slots']['status'],'UNKNOWN')
            self.assertEqual(e['failures'],[])  # outer Recorder.fail remains sole primary-list owner
            self.assertEqual(saved[0]['transport_diagnostic']['last_observed_physics_tick'],5)
            entry.preserve_envelope_diagnostic(f.host,f.recorder,{},primary_error=caught.exception)
            self.assertEqual(e['transport_diagnostic']['last_observed_physics_tick'],5)
            self.assertEqual(e['transport_primary_failure']['category'],'forbidden_contact')

    def test_recording_failure_preserves_primary_and_never_claims_complete_disk(self):
        f=self.f;prior=copy.deepcopy(f.recorder.result)
        def failed_save():raise OSError('explicit CPU disk fault injection')
        try:
            with patch.object(f.recorder,'save',failed_save):
                entry.preserve_envelope_diagnostic(f.host,f.recorder,{},window_complete=True)
            self.assertIn('transport_recording_incomplete',f.recorder.result)
            self.assertEqual(f.recorder.result['transport_diagnostic']['last_observed_physics_tick'],120)
            self.assertTrue(issubclass(entry.EnvelopeRecordingError,RuntimeError))
            self.assertEqual(entry.EnvelopeRecordingError.category,'envelope_recording')
            with self.assertRaises(entry.EnvelopeRecordingError):entry.require_complete_recording(f.recorder)
        finally:f.recorder.result=prior

    def test_completion_projection_preserves_real_cpu_device_rejection(self):
        f=self.f;e=copy.deepcopy(self.evidence);e['status']='WORK_COMPLETED_PENDING_PROCESS_EXIT';e['classification']=profile.PASS
        geometry=e['transport_diagnostic']['envelope_runtime']['geometry']
        inputs={Path(p).resolve().relative_to(ROOT).as_posix():h for p,h in geometry['source_sha256'].items()}
        path=Path(self.temp.name);(path/'preflight.json').write_text(json.dumps({'profile':profile.profile_manifest(),
            'direct_input_sha256':inputs}),encoding='utf-8')
        checks=supervisor.completion_checks(e,{},path)
        for key in ('profile_and_recording_v2','initialization','q_ref_admission','bounded_120_window',
                    'actual_pre_post_envelope','claim_retained_no_task_completion'):
            with self.subTest(group=key):self.assertTrue(checks[key],checks)
        self.assertFalse(checks['original_control_and_native_guards']) # CPU != cuda:0
        self.assertFalse(checks['configuration']);self.assertFalse(checks['resource_release']);self.assertFalse(checks['E_natural_exit'])

    def test_camera_gate_actual_shared_ast_and_owned_prepare(self):
        tree=ast.parse((ROOT/'scripts/environments/run_cr12_single_view_capture.py').read_text(encoding='utf-8-sig'))
        call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
            and isinstance(n.func.value,ast.Name) and n.func.value.id=='OwnedCameraCapture' and n.func.attr=='prepare')
        expr=next(k.value for k in call.keywords if k.arg is None and 'mobile_single_request' in ast.unparse(k.value))
        kwargs=eval(compile(ast.Expression(expr),'<actual camera opt-in kwargs>','eval'),
            {'getattr':getattr},{'args':SimpleNamespace(integration_case=profile.PROFILE_NAME),
             'camera_request_limit':1,'camera_integration':True})
        self.assertEqual(kwargs,{'max_requests':1,'integration_mode':True,'mobile_single_request':True})
        runtime=canonical.canonical.events.runtime_fixture()
        camera=canonical.canonical.camera.OwnedCameraCapture.prepare('/World/CPUCamera',(4,3),
            context_provider=lambda:{},runtime=runtime,**kwargs)
        camera.initialize_off();self.assertEqual(camera.summary()['request_count'],0)
        self.assertFalse(camera.read_updates_enabled())


class OfflineClockCorrectionTests(unittest.TestCase):
    """Only preserved attempt01 JSON. No fixture simulation or new native/model calls."""
    @classmethod
    def setUpClass(cls):
        cls.attempt=ROOT/'logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01'
        cls.evidence=json.loads((cls.attempt/'result.json').read_text(encoding='utf-8'))
        cls.supervised=json.loads((cls.attempt/'supervisor_result.json').read_text(encoding='utf-8'))
        cls.rows=[json.loads(v) for v in (cls.attempt/profile.RAW_NAME).read_text().splitlines()]
        cls.d=cls.evidence['transport_diagnostic'];cls.binding=cls.evidence['mobile_execution']['adapter_binding']
    def test_preserved_actual_120_rows_match_original_cumulative_clock_bound(self):
        initial=self.d['envelope_runtime']['binding_snapshot']['clock']
        residual=[abs(r['clock'][1]-initial[1]-i/120) for i,r in enumerate(self.rows,1)]
        self.assertGreater(residual[23],1e-8);self.assertLess(max(residual),1e-7)
        self.assertTrue(supervisor.validate_hold_rows(self.rows,self.d,self.binding))
        self.assertFalse(self.supervised['completion_checks']['actual_pre_post_envelope'])
        self.assertEqual(self.supervised['classification'],'CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_FAIL')
    def test_greater_than_existing_runtime_clock_bound_and_invalid_clock_rejected(self):
        initial=self.d['envelope_runtime']['binding_snapshot']['clock']
        for pre in (False,True):
            with self.subTest(pre=pre):
                rows=copy.deepcopy(self.rows)
                target=rows[-1]['command_input'] if pre else rows[-1]
                target['clock'][1]=initial[1]+(119 if pre else 120)/120+1.1e-7
                self.assertFalse(supervisor.validate_hold_rows(rows,self.d,self.binding))
        for field,value in [(0,123),(1,float('nan')),(1,float('inf'))]:
            with self.subTest(field=field,value=str(value)):
                rows=copy.deepcopy(self.rows);rows[-1]['clock'][field]=value
                self.assertFalse(supervisor.validate_hold_rows(rows,self.d,self.binding))
    def test_unchanged_remaining_physical_predicates_still_reject_corruption(self):
        for field,value in [('fully_guarded',False),('write_calls',1),('integrator_generation',121)]:
            with self.subTest(field=field):
                rows=copy.deepcopy(self.rows);rows[-1][field]=value
                self.assertFalse(supervisor.validate_hold_rows(rows,self.d,self.binding))
        for section,key,value in [('pre_envelope','contained',False),('post_envelope','contained',False),
            ('pre_interval','minimum_self_separation_m',0.),('pre_interval','minimum_arm_ground_m',-.01)]:
            with self.subTest(section=section,key=key):
                rows=copy.deepcopy(self.rows);rows[-1][section][key]=value
                self.assertFalse(supervisor.validate_hold_rows(rows,self.d,self.binding))
    def test_offline_thirteen_groups_true_without_rewriting_original_supervisor(self):
        checks=supervisor.completion_checks(self.evidence,self.supervised,self.attempt)
        checks['S_instrumented_startup']=supervisor.legacy.startup_diagnostic_checks(self.supervised,self.attempt)['status']=='PASS'
        self.assertEqual(len(checks),13);self.assertTrue(all(checks.values()),checks)
        self.assertEqual(sum(v is True for v in self.supervised['completion_checks'].values()),12)


class ProfileAndBudgetTests(unittest.TestCase):
    def test_profile_exact_types_and_immutable_old_geometry_candidate(self):
        profile.validate_profile_manifest(profile.profile_manifest())
        for key,value in [('max_business_ticks',121),('max_apps',True),('original_horizon',120),('camera_requests',1)]:
            with self.subTest(key=key):
                manifest=profile.profile_manifest();manifest[key]=value
                with self.assertRaises(ValueError):profile.validate_profile_manifest(manifest)
        self.assertEqual(profile.profile_manifest()['cpu_envelope_contract_sha256'],
            hashlib.sha256((ROOT/'scripts/environments/_cr12_transport_envelope_contract.py').read_bytes()).hexdigest())

    def test_command_preserves_qualified_startup_and_independent_paths(self):
        from _cr12_policy_startup_recovery import recovery_manifest
        path=supervisor.OUTPUT/'attempt_01';recovery=recovery_manifest()
        argv=supervisor.build_command(path,{'startup_recovery':recovery})
        self.assertEqual(argv.count('--mobile-startup-diagnostics'),1)
        self.assertIn(profile.PROFILE_NAME,argv);self.assertEqual(argv[argv.index('--device')+1],'cuda:0')
        kit=next(v for v in argv if v.startswith('--kit_args='))
        for token in recovery['kit_tokens']:
            with self.subTest(token=token):self.assertEqual(kit.count(token),1)
        self.assertNotIn('--headless',argv)

    def test_budget_unknown_and_two_created_are_conservatively_consumed(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(supervisor,'OUTPUT',Path(directory)),patch.object(supervisor,'authorization',return_value={}):
            budget=Path(directory)/'app_budget';budget.mkdir()
            self.assertEqual(supervisor.budget_status()['remaining'],2)
            for i in (1,2):
                reserved=supervisor.budget_file(i,'reserved');reserved.write_text(json.dumps(
                    dict(task=profile.TASK,maximum_apps=2,attempt_index=i)),encoding='utf-8')
                self.assertIn(i,supervisor.budget_status()['creation_unknown_attempts'])
                supervisor.budget_file(i,'process_created').write_text(json.dumps(dict(attempt_index=i,
                    reservation_sha256=supervisor.sha(reserved),process_created=True)),encoding='utf-8')
            self.assertEqual(supervisor.budget_status()['actual_processes_created'],2)
            self.assertEqual(supervisor.budget_status()['remaining'],0)
            with self.assertRaises(ValueError):supervisor.attempt_path(3)

    def test_constructor_failure_and_owned_timeout_allow_same_config_only(self):
        e=dict(completed_physics_steps=0,controlled_step_attempted=False)
        r=dict(all_owned_processes_exited=True,remaining_owned_pids=[],timed_out=False,termination_requested=False,
            source_config_unchanged=True,input_code_unchanged=True,stage_names=['app_constructor_begin'])
        reason={'kind':'constructor_same_configuration'}
        self.assertEqual(supervisor.retry_conditions(e,r,reason,same_configuration=True),reason['kind'])
        r.update(timed_out=True,termination_requested=True,timeout_phase='app_creation')
        self.assertEqual(supervisor.retry_conditions(e,r,reason,same_configuration=True),reason['kind'])
        for changed in ({'remaining_owned_pids':[3]},{'timeout_phase':'total_including_cleanup'},
                        {'stage_names':['app_constructor_begin','app_ready']}):
            with self.subTest(change=changed),self.assertRaises(ValueError):
                supervisor.retry_conditions(e,{**r,**changed},reason,same_configuration=True)
        with self.assertRaises(ValueError):supervisor.retry_conditions(e,r,reason,same_configuration=False)

    def test_physical_success_guard_and_record_only_never_retry(self):
        r=dict(all_owned_processes_exited=True,remaining_owned_pids=[],timed_out=False,termination_requested=False,
            source_config_unchanged=True,input_code_unchanged=True,stage_names=['app_ready'])
        reason=dict(kind='local_engineering_fix',engineering_fix_evidence_sha256={'cpu':'x'},physical_contract_unchanged=True)
        for ticks,category,error in [(120,None,'TypeError'),(5,'forbidden_contact','DriveCheckError'),(5,'envelope_containment','DriveCheckError'),
                                      (5,'envelope_recording','TypeError')]:
            with self.subTest(ticks=ticks,category=category),self.assertRaises(ValueError):
                supervisor.retry_conditions(dict(completed_physics_steps=ticks,failures=[{'type':error}],
                    transport_diagnostic={'first_failure':{'category':category}}),r,reason,same_configuration=False)

    def test_concrete_partial_execution_type_wiring_only(self):
        r=dict(all_owned_processes_exited=True,remaining_owned_pids=[],timed_out=False,termination_requested=False,
            source_config_unchanged=True,input_code_unchanged=True)
        reason=dict(kind='local_engineering_fix',engineering_fix_evidence_sha256={'cpu':'x'},physical_contract_unchanged=True,
            failure_scope='execution_api_wiring',cpu_checks_passed=True,physical_guard_conclusion_present=False,
            recording_or_supervision_only=False)
        e=dict(completed_physics_steps=3,failures=[{'type':'TypeError'}],transport_diagnostic={
            'stop_reason':'ENGINEERING_ERROR','first_failure':{'category':'TypeError'}})
        self.assertEqual(supervisor.retry_conditions(e,r,reason,same_configuration=False),'local_engineering_fix')
        e['secondary_failures']=[{'type':'TypeError'}]
        with self.assertRaises(ValueError):supervisor.retry_conditions(e,r,reason,same_configuration=False)

    def test_missing_completion_and_foreign_paths_fail_closed(self):
        checks=supervisor.completion_checks({}, {}, Path('not_an_attempt'))
        self.assertTrue(checks);self.assertFalse(any(checks.values()))
        with self.assertRaises(ValueError):supervisor.attempt_path(True)
        with self.assertRaises(ValueError):supervisor.budget_file(1,'other')


if __name__=='__main__':unittest.main()

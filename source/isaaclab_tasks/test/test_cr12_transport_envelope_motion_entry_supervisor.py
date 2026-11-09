"""CPU-only entry/supervision checks on the saved canonical fake-840 projection."""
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
import _cr12_transport_envelope_motion_profile as profile
import run_cr12_transport_envelope_motion as entry
import supervise_cr12_transport_envelope_motion as supervisor
import _cr12_transport_recording as recording
SOURCE=ROOT/'logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/cpu_motion_01/fake_complete840'


class SavedMotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=json.loads((SOURCE/'result.json').read_text(encoding='utf-8'))
        cls.rows=[json.loads(line) for line in (SOURCE/profile.RAW_NAME).read_text(encoding='utf-8').splitlines()]
        cls.d=cls.e['transport_diagnostic'];cls.binding=cls.e['mobile_execution']['adapter_binding']
    def valid(self,rows):return supervisor.validate_motion_rows(rows,self.d,self.binding,expected_length=len(rows))
    def test_saved_actual_entry_recording_preserves_cpu_provenance_and_complete_840(self):
        self.assertEqual(self.d['last_observed_physics_tick'],840)
        self.assertEqual(self.d['last_fully_guarded_tick'],840)
        self.assertEqual(self.d['native']['provider']['device'],'cpu')
        self.assertEqual(self.e['current_at_diagnostic_stop']['ownership'],[[0]])
        self.assertEqual(self.e['terminal_transport'],{'historical_rows':0,'ack_completed':False})
        self.assertEqual(self.d['counters']['root_pose_writes'],720)
        self.assertEqual(self.e['secondary_failures'],[])
        entry.require_complete_recording(SimpleNamespace(result=self.e))
        self.assertTrue(self.valid(self.rows))
    def test_root_interval_missing_static_forged_pose_and_bounds_rejected(self):
        for kind in ('missing','static','wrong_pre_pose','wrong_command','zero_jump','zero_tracking','nan_bound'):
            with self.subTest(kind=kind):
                rows=copy.deepcopy(self.rows[:2]);value=rows[1]['pre_interval']
                v=value['root_motion_enclosure']
                if kind=='missing':del value['root_motion_enclosure']
                elif kind=='static':v.update(commanded_pose_present=False,commanded_root_pose_matrix=None)
                elif kind=='wrong_pre_pose':v['actual_root_pose_matrix'][0][3]+=.001
                elif kind=='wrong_command':v['commanded_root_pose_matrix'][0][3]+=.001
                elif kind=='zero_jump':v['root_command_translation_m']=0.
                elif kind=='zero_tracking':v['parts'][0]['tracking_bound_m']=0.
                else:v['parts'][0]['conditional_root_motion_m']=float('nan')
                self.assertFalse(self.valid(rows))
    def test_native_packet_and_cross_row_prestate_are_bound_to_same_clock(self):
        for kind in ('clock','root','q','dq','velocity','missing','previous_q','scene_hash'):
            with self.subTest(kind=kind):
                rows=copy.deepcopy(self.rows[:2]);r=rows[1];p=r['native_packet']
                if kind=='clock':p['clock'][0]-=1
                elif kind=='root':p['root_pose_wxyz'][0]+=.01
                elif kind in ('q','dq'):p[kind][0]+=.01
                elif kind=='velocity':p['root_link_velocity_w'][0]+=.01
                elif kind=='missing':del r['native_packet']
                elif kind=='previous_q':r['command_input']['actual_q'][0]+=.01;r['command_input']['q'][0]+=.01
                else:r['scene_identity_sha256']='0'*64
                self.assertFalse(self.valid(rows))
    def test_frozen_clock_evidence_binding_and_parking_no_write(self):
        for kind in ('dt','expected','fd','double_time','repeated'):
            with self.subTest(kind=kind):
                rows=copy.deepcopy(self.rows[:2]);r=rows[1]
                if kind=='dt':r['clock_evidence']['native_dt_s']=1/120
                elif kind=='expected':r['clock_evidence']['expected_native_clock'][0]=100
                elif kind=='fd':r['fd_denominator_s']=1/120
                elif kind=='double_time':r['clock'][1]=4/120
                else:r['clock']=rows[0]['clock']
                self.assertFalse(self.valid(rows))
        row=self.rows[720];moving=[p['part'] for p in row['pre_envelope']['parts_bounds_B'] if not p['fixed']]
        previous=self.rows[719]['actual_root_pose_wxyz'];reference=supervisor.legacy._reference_pose(721)
        self.assertTrue(supervisor.root_enclosure_valid(row['pre_interval'],previous,reference,navigation=False,moving_parts=moving))
        for field,value in [('commanded_pose_present',True),('conditional_root_motion_m',0.)]:
            with self.subTest(park=field):
                interval=copy.deepcopy(row['pre_interval']);v=interval['root_motion_enclosure']
                if field=='commanded_pose_present':v[field]=value
                else:v['parts'][0][field]=value
                self.assertFalse(supervisor.root_enclosure_valid(interval,previous,reference,navigation=False,moving_parts=moving))
    def projection(self,path):
        e=copy.deepcopy(self.e);e['transport_diagnostic']['raw_path']=str(path/profile.RAW_NAME)
        e['status']='WORK_COMPLETED_PENDING_PROCESS_EXIT';e['classification']=profile.PASS
        (path/profile.RAW_NAME).write_bytes((SOURCE/profile.RAW_NAME).read_bytes())
        (path/'envelope_lifecycle_trace.jsonl').write_bytes((SOURCE/'envelope_lifecycle_trace.jsonl').read_bytes())
        geo=e['transport_diagnostic']['envelope_runtime']['geometry']
        inputs={Path(p).resolve().relative_to(ROOT).as_posix():h for p,h in geo['source_sha256'].items()}
        (path/'preflight.json').write_text(json.dumps({'profile':profile.profile_manifest(),'direct_input_sha256':inputs}),encoding='utf-8')
        return e
    def test_real_projection_physical_groups_pass_cpu_native_and_exit_remain_unqualified(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);e=self.projection(path);checks=supervisor.completion_checks(e,{},path)
            for key in ('A_frozen_admission','B_initialization_claim_qref','C_mechanism_120','D_navigation_720',
                        'E_parking_121','actual_envelope_interval','authority_live_no_completion'):
                with self.subTest(group=key):self.assertTrue(checks[key],checks)
            self.assertFalse(checks['original_control_native_guards'])
            self.assertFalse(checks['configuration']);self.assertFalse(checks['F_natural_exit'])
            self.assertFalse(checks['F_recording_resources']) # saved CPU fixture has not performed App close
            prefix=supervisor.prefix_evidence(e,path)
            self.assertEqual(prefix['status'],'SAVED_PREFIX',prefix)
            self.assertEqual(prefix['last_good_tick'],840)
    def test_earlier_mechanism_window_survives_later_failure_and_not_run_layers(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);e=self.projection(path)
            (path/profile.RAW_NAME).write_text(''.join(json.dumps(v)+'\n' for v in self.rows[:120]),encoding='utf-8')
            e['transport_diagnostic']['motion'].update(navigation_ticks=120,parking_new_ticks=0,parking_samples=0)
            checks=supervisor.completion_checks(e,{},path)
            self.assertTrue(checks['C_mechanism_120'],checks)
            self.assertFalse(checks['D_navigation_720']);self.assertFalse(checks['E_parking_121'])
        layers=supervisor.layered_results({'completed_physics_steps':0},{'stage_names':[],'completion_checks':{}},{'status':'NOT_RUN'})
        self.assertIn('NOT_RUN',json.dumps(layers))


class ProfileBudgetRecordingTests(unittest.TestCase):
    def test_profile_exact_limits_and_original_candidate(self):
        value=profile.profile_manifest();profile.validate_profile_manifest(value)
        for key,bad in [('max_business_ticks',841),('parking_new_ticks',121),('max_apps',True),('original_horizon',840)]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                changed=copy.deepcopy(value);changed[key]=bad;profile.validate_profile_manifest(changed)
        self.assertEqual(value['cpu_envelope_contract_sha256'],hashlib.sha256((ROOT/'scripts/environments/_cr12_transport_envelope_contract.py').read_bytes()).hexdigest())
    def test_actual_entry_camera_optin_and_clock_helper_source(self):
        tree=ast.parse((ROOT/'scripts/environments/run_cr12_single_view_capture.py').read_text(encoding='utf-8-sig'))
        call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
            and isinstance(n.func.value,ast.Name) and n.func.value.id=='OwnedCameraCapture' and n.func.attr=='prepare')
        expr=next(k.value for k in call.keywords if k.arg is None and 'mobile_single_request' in ast.unparse(k.value))
        kwargs=eval(compile(ast.Expression(expr),'<actual camera kwargs>','eval'),{'getattr':getattr},
            {'args':SimpleNamespace(integration_case=profile.PROFILE_NAME),'camera_request_limit':1,'camera_integration':True})
        self.assertEqual(kwargs,{'max_requests':1,'integration_mode':True,'mobile_single_request':True})
        tree=ast.parse(Path(supervisor.__file__).read_text(encoding='utf-8-sig'))
        self.assertTrue(any(isinstance(n,ast.ImportFrom) and n.module=='_cr12_native_time' for n in ast.walk(tree)))
    def test_recording_keyword_840_and_legacy_default120_are_distinct(self):
        for limit in (120,840):
            with tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/'raw.jsonl';path.write_text(json.dumps({'business_step':limit,'fully_guarded':True})+'\n',encoding='utf-8')
                control=SimpleNamespace(raw_path=path,initial_snapshot={'clock':[2,2/120]},session=SimpleNamespace(stats={},controller_ref=None))
                host=SimpleNamespace(mobile_control=control);recorder=SimpleNamespace(result={'completed_physics_steps':limit,
                    'mobile_execution':{'last_fully_guarded_tick':limit},'host_summary':{}})
                kwargs={} if limit==120 else {'diagnostic_tick_limit':840}
                result=recording.physical_diagnostic(host,recorder,{},**kwargs)
                self.assertEqual(result['stop_reason'],'WINDOW_COMPLETE')
                if limit==840:self.assertEqual(recording.physical_diagnostic(host,recorder,{})['stop_reason'],'RUNNING')
        for value in (True,0,121,840.,841):
            with self.subTest(limit=value),self.assertRaises(ValueError):recording.physical_diagnostic(None,None,{},diagnostic_tick_limit=value)
    def test_command_uses_independent_entry_private_config_and_accepted_startup(self):
        from _cr12_policy_startup_recovery import recovery_manifest
        p=supervisor.OUTPUT/'attempt_01';recovery=recovery_manifest();argv=supervisor.build_command(p,{'startup_recovery':recovery})
        self.assertEqual(argv.count('--mobile-startup-diagnostics'),1);self.assertIn(entry.ENTRY,argv)
        self.assertEqual(argv[argv.index('--device')+1],'cuda:0');self.assertNotIn('--headless',argv)
        kit=next(v for v in argv if v.startswith('--kit_args='))
        for token in recovery['kit_tokens']:
            with self.subTest(token=token):self.assertEqual(kit.count(token),1)
    def test_budget_unknown_consumes_and_two_attempts_are_strict(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(supervisor,'OUTPUT',Path(directory)),patch.object(supervisor,'authorization',return_value={}):
            (Path(directory)/'app_budget').mkdir();self.assertEqual(supervisor.budget_status()['remaining'],2)
            for i in (1,2):
                reserved=supervisor.budget_file(i,'reserved');reserved.write_text(json.dumps(dict(task=profile.TASK,maximum_apps=2,attempt_index=i)),encoding='utf-8')
                self.assertIn(i,supervisor.budget_status()['creation_unknown_attempts'])
                supervisor.budget_file(i,'process_created').write_text(json.dumps(dict(attempt_index=i,reservation_sha256=supervisor.sha(reserved),process_created=True)),encoding='utf-8')
            self.assertEqual(supervisor.budget_status()['remaining'],0)
            with self.assertRaises(ValueError):supervisor.attempt_path(3)
    def test_constructor_only_retry_and_closed_owned_timeout(self):
        e={'completed_physics_steps':0,'controlled_step_attempted':False}
        r=dict(all_owned_processes_exited=True,remaining_owned_pids=[],source_config_unchanged=True,input_code_unchanged=True,
            timed_out=False,termination_requested=False,stage_names=['app_constructor_begin'])
        reason={'kind':'constructor_same_configuration'}
        self.assertEqual(supervisor.retry_conditions(e,r,reason,same_configuration=True),reason['kind'])
        self.assertEqual(supervisor.retry_conditions(e,{**r,'timed_out':True,'termination_requested':True,'timeout_phase':'app_creation'},reason,same_configuration=True),reason['kind'])
        for change in ({'remaining_owned_pids':[1]},{'stage_names':['app_ready']},{'timed_out':True,'timeout_phase':'total_including_cleanup'}):
            with self.subTest(change=change),self.assertRaises(ValueError):supervisor.retry_conditions(e,{**r,**change},reason,same_configuration=True)
        with self.assertRaises(ValueError):supervisor.retry_conditions(e,r,reason,same_configuration=False)
    def test_physical_or_recording_outcome_stops_and_concrete_type_wiring_is_narrow(self):
        r=dict(all_owned_processes_exited=True,remaining_owned_pids=[],source_config_unchanged=True,input_code_unchanged=True,timed_out=False,termination_requested=False)
        reason=dict(kind='local_engineering_fix',engineering_fix_evidence_sha256={'cpu':'test-evidence'},physical_contract_unchanged=True,
            failure_scope='execution_api_wiring',cpu_checks_passed=True,physical_guard_conclusion_present=False,recording_or_supervision_only=False)
        e=dict(completed_physics_steps=3,failures=[{'type':'TypeError'}],transport_diagnostic={'stop_reason':'ENGINEERING_ERROR','first_failure':{'category':'TypeError'}})
        self.assertEqual(supervisor.retry_conditions(e,r,reason,same_configuration=False),'local_engineering_fix')
        for ticks,category in ((840,'TypeError'),(3,'mobile_velocity'),(3,'forbidden_contact'),(3,'envelope_containment'),(3,'envelope_recording')):
            with self.subTest(ticks=ticks,category=category),self.assertRaises(ValueError):
                bad=copy.deepcopy(e);bad['completed_physics_steps']=ticks;bad['transport_diagnostic']['first_failure']['category']=category
                supervisor.retry_conditions(bad,r,reason,same_configuration=False)
    def test_missing_completion_fails_closed(self):
        self.assertFalse(any(supervisor.completion_checks({}, {},Path('absent-motion-attempt')).values()))


if __name__=='__main__':unittest.main()

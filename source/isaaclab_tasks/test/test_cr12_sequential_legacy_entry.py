"""Actual entry/contract functions with temporary evidence and fake App ports."""
import ast
import copy
import json
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from test_cr12_fabric_off_execution_entry import ExecutionEntryTests, FakeRecorder
import run_cr12_carrier_poisson_reference as entry
import _cr12_fabric_off_execution_contract as old
import _cr12_sequential_legacy_contract as seq


class SequentialEntryTests(ExecutionEntryTests):
    def setUp(self):
        super().setUp()
        for item in (patch.object(seq, 'ROOT', self.root), patch.object(seq, 'OUTPUT', self.output_root)):
            item.start(); self.addCleanup(item.stop)

    def sequential_fixture(self):
        args, frozen, recorder = super().fixture(old.INIT)
        args.case_id = args.run_role = seq.TARGET
        args.fabric_off_execution_milestone = False
        args.sequential_legacy_milestone = True
        recorder.result.update(case_id=seq.TARGET, fabric_off_execution_milestone=False,
                               sequential_legacy_milestone=True)
        frozen['asset_sha256'] = {'CPU_FAKE_ASSET': 'unchanged'}
        frozen['startup_recovery'] = {'CPU_FAKE_STARTUP': 'unchanged'}
        for name in seq.UNCHANGED_INITIALIZATION_SOURCES:
            if name not in frozen['direct_input_sha256']:
                frozen['direct_input_sha256'][name] = self.digest(self.put(name, {'fake': name}))
        prior = copy.deepcopy(frozen)
        # The old primary entry exists, but the new opt-in wiring is a reviewed delta.
        name = 'scripts/environments/run_cr12_carrier_poisson_reference.py'
        frozen['direct_input_sha256'][name] = self.digest(self.put(name, {'fake_new_entry': True}))
        for name in ('_cr12_sequential_legacy_contract.py', '_cr12_sequential_legacy_runtime.py'):
            relative = 'scripts/environments/'+name
            frozen['direct_input_sha256'][relative] = self.digest(self.put(relative, {'fake_new': name}))
        result = dict(candidate=old.CANDIDATE, case_id=old.INIT, run_role=old.INIT,
            target_attempts=0, project_native_capture='NOT_APPLICABLE', project_cupti_registration=False,
            project_native_capture_adapter_loaded=False, project_native_capture_resource_present=False,
            effective_app_fast_shutdown=True, runtime=dict(initialization_boundary_reached=True,
                native_parameters_complete=True, source_calls=dict(create=1,tensor_start=1,target=0),
                first_failure=None, observed_phase='OUTSIDE_STEP'),
            reference_configuration={'actual_same_scene': True}, source_kit_settings={
                '/physics/fake': {'requested': True, 'observed': True}})
        outer = dict(candidate=old.CANDIDATE, case_id=old.INIT, advance_allowed=True, init_qualification=True,
            experiment_evidence_status='PASS', simulation_stop_status='PASS',
            core_exit_status='CORE_NATURAL_EXIT_PASS', owned_remainder_status='OWNED_REMAINDER_ZERO',
            all_owned_processes_exited=True, remaining_owned_pids=[])
        directory = self.root/seq.HISTORICAL_INIT
        for name, value in (('preflight.json',prior), ('result.json',result),
                            ('supervisor_result.json',outer), ('probe_trace.jsonl',{'CPU_FAKE':True})):
            self.put((directory/name).relative_to(self.root), value)
        before, after = prior['direct_input_sha256'], frozen['direct_input_sha256']
        changed = sorted(p for p in before.keys()|after.keys() if before.get(p) != after.get(p))
        review = self.put('repro/review.json', {'CPU_FAKE_REVIEW':True})
        frozen.update(candidate=seq.CANDIDATE, case_id=seq.TARGET, run_role=seq.TARGET,
            profile=seq.profile_manifest(), limits=seq.limits(seq.TARGET),
            fabric_contract=seq.fabric_contract(seq.TARGET), sequential_contract=seq.observation_contract(),
            execution_conditions=seq.execution_conditions(entry.RECOVERY_EXECUTION_CONDITIONS),
            historical_init_reference=dict(attempt_path=seq.HISTORICAL_INIT,
                **{key:self.digest(directory/name) for key,name in seq.HISTORICAL_FILES.items()}),
            initialization_compatibility=dict(classification='sequential_guard_and_profile_wiring_only',
                initialization_semantics_unchanged=True, changed_paths=changed,
                reference_sha256={p:before.get(p) for p in changed},
                current_sha256={p:after.get(p) for p in changed},
                evidence=[dict(path='repro/review.json',sha256=self.digest(review))]))
        self.rewrite(args,frozen)
        return args,frozen,recorder

    def test_sequential_explicit_flag_cases_bounds_and_prior_defaults(self):
        args,frozen,recorder=self.sequential_fixture()
        entry.validate_arguments(args)
        self.assertEqual(seq.CASES,{old.TARGET})
        self.assertEqual(entry.active_limits(recorder),old.limits(old.TARGET))
        self.assertIs(entry.execution_contract(args),seq)
        self.assertIs(entry.execution_contract(SimpleNamespace()),old)
        for key,value in [('case_id',old.INIT),('run_role','R1'),('fabric_off_execution_milestone',True),
                ('native_recovery_milestone',True),('full_extension_shutdown',True)]:
            bad=copy.deepcopy(args);bad.recovery_milestone=False;setattr(bad,key,value)
            with self.subTest(key=key),self.assertRaises(ValueError):entry.validate_arguments(bad)
        with self.assertRaises(ValueError):seq.limits(old.INIT)

    def test_sequential_early_tools_absent_and_capture_latch(self):
        args,frozen,recorder=self.sequential_fixture()
        values=['--sequential-legacy-milestone','--case-id',seq.TARGET,'--run-role',seq.TARGET,
                '--preflight',str(args.preflight)]
        entry.start_native_supplement(values,args.output_dir,recorder,{})
        self.assertEqual(recorder.result['candidate'],seq.CANDIDATE)
        self.assertIs(recorder.result['fabric_off_execution_milestone'],False)
        entry.native_capture_check(recorder,{})
        entry.native_capture_witness(recorder,'CPU_FAKE')
        self.assertEqual(recorder.rows,[])
        for flag in ('--fabric-off-execution-milestone','--native-recovery-milestone','--recovery-milestone',
                     '--fabric-intervention-milestone','--full-extension-shutdown'):
            with self.subTest(flag=flag),self.assertRaises(ValueError):
                entry.start_native_supplement(values+[flag],args.output_dir,recorder,{})
        for key in seq.DIAGNOSTIC_ENV_KEYS:
            with self.subTest(env=key),patch.dict(os.environ,{key:''}),self.assertRaises(ValueError):
                entry.start_native_supplement(values,args.output_dir,recorder,{})
        with patch.dict(sys.modules,{'_cr12_cupti_callback_capture':ModuleType('CPU_FAKE')}):
            with self.assertRaises(entry.ReferenceConfigurationError):entry.native_capture_check(recorder,{})
        with self.assertRaises(entry.ReferenceConfigurationError):entry.native_capture_check(recorder,{})

    def test_sequential_full_frozen_gate_and_four_historical_digests(self):
        args,frozen,_=self.sequential_fixture()
        self.assertEqual(entry.validate_frozen(args),frozen)
        for key in seq.HISTORICAL_FILES:
            bad=copy.deepcopy(frozen);bad['historical_init_reference'][key]='0'*64
            with self.subTest(hash=key),self.assertRaises(ValueError):entry.validate_execution_frozen(args,bad)
        for change in ({'init_attempt':2},{'init_reference':{}},{'sequential_contract':{}},
                       {'closeout_recovery_audit':{}},{'profile':old.profile_manifest()}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                entry.validate_execution_frozen(args,dict(frozen,**change))
        bad=copy.deepcopy(frozen);bad['historical_init_reference']['attempt_path']=seq.HISTORICAL_INIT.replace('02','03')
        with self.assertRaises(ValueError):entry.validate_execution_frozen(args,bad)
        for name in ('_cr12_sequential_legacy_contract.py','_cr12_sequential_legacy_runtime.py'):
            bad=copy.deepcopy(frozen);bad['direct_input_sha256'].pop('scripts/environments/'+name)
            self.rewrite(args,bad)
            with self.subTest(dependency=name),self.assertRaises(ValueError):entry.validate_frozen(args)

    def test_sequential_historical_qualification_cannot_be_replaced_by_labels(self):
        _,frozen,_=self.sequential_fixture()
        directory=self.root/seq.HISTORICAL_INIT
        mutations=[('result.json','target_attempts',1),('result.json','project_cupti_registration',True),
            ('result.json','project_native_capture_adapter_loaded',True),('result.json','runtime',{}),
            ('supervisor_result.json','init_qualification',False),('supervisor_result.json','advance_allowed',False),
            ('supervisor_result.json','core_exit_status','FAIL'),('supervisor_result.json','remaining_owned_pids',[99])]
        for name,key,value in mutations:
            path=directory/name;original=path.read_text();data=json.loads(original);data[key]=value
            path.write_text(json.dumps(data),encoding='utf-8')
            bad=copy.deepcopy(frozen);hashkey=next(k for k,n in seq.HISTORICAL_FILES.items() if n==name)
            bad['historical_init_reference'][hashkey]=self.digest(path)
            with self.subTest(file=name,key=key),self.assertRaises(ValueError):seq.read_historical_initialization(bad)
            path.write_text(original,encoding='utf-8')

    def test_sequential_exact_common_inputs_and_reviewed_source_differences(self):
        _,frozen,_=self.sequential_fixture()
        seq.validate_initialization_compatibility(frozen)
        for key in ('installed_source_sha256','asset_sha256','comparison','startup_recovery',
                    'closeout_policy','helper_images','historical_fabric_on'):
            bad=copy.deepcopy(frozen);bad[key]={'different':True}
            with self.subTest(common=key),self.assertRaises(ValueError):seq.validate_initialization_compatibility(bad)
        for path in seq.UNCHANGED_INITIALIZATION_SOURCES:
            bad=copy.deepcopy(frozen);bad['direct_input_sha256'][path]='changed'
            with self.subTest(source=path),self.assertRaises(ValueError):seq.validate_initialization_compatibility(bad)
        for key,value in [('classification','any_change'),('initialization_semantics_unchanged',False),
                ('changed_paths',[]),('current_sha256',{}),('reference_sha256',{}),('evidence',[])]:
            bad=copy.deepcopy(frozen);bad['initialization_compatibility'][key]=value
            with self.subTest(review=key),self.assertRaises(ValueError):seq.validate_initialization_compatibility(bad)
        bad=copy.deepcopy(frozen);bad['execution_conditions']['public_observer_order']=1
        with self.assertRaises(ValueError):seq.validate_initialization_compatibility(bad)

    def test_sequential_actual_runtime_selection_and_original_default(self):
        args,frozen,_=self.sequential_fixture()
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_reference')
        block=next(n for n in run.body if isinstance(n,ast.If) and ast.unparse(n.test)=='execution_mode'
                   and any(isinstance(x,ast.ImportFrom) and x.module=='_cr12_sequential_legacy_runtime' for x in ast.walk(n)))
        calls=[];module=ModuleType('_cr12_sequential_legacy_runtime')
        module.SequentialLegacyRuntime=lambda **kw:calls.append(('NEW',kw))
        ns=dict(entry.__dict__,execution_mode=True,args=args,frozen=frozen,resources={},fabric_mode=True,
            runtime_kwargs={'journal':'CPU_FAKE'},current_identity=lambda:None,endpoint_state_check=lambda:None)
        with patch.dict(sys.modules,{'_cr12_sequential_legacy_runtime':module}):
            exec(compile(ast.Module(body=[block],type_ignores=[]),'<actual runtime selection>','exec'),ns)
        self.assertEqual(calls[-1][0],'NEW')
        self.assertEqual(calls[-1][1]['expected_phase'],'OUTSIDE_STEP')
        self.assertEqual(calls[-1][1]['execution_case'],old.TARGET)
        ns.update(execution_mode=False,fabric_mode=False,args=SimpleNamespace(case_id='R1'),frozen={},
                  ReferenceRuntime=lambda **kw:calls.append(('ORIGINAL',kw)))
        exec(compile(ast.Module(body=[block],type_ignores=[]),'<actual original selection>','exec'),ns)
        self.assertEqual(calls[-1][0],'ORIGINAL')
        self.assertEqual(calls[-1][1]['case_id'],'R1')

    def test_sequential_actual_fresh_scene_match_and_playing_identity(self):
        args,frozen,recorder=self.sequential_fixture()
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_reference')
        identity=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='current_identity')
        context=SimpleNamespace(get_stage=lambda:SimpleNamespace(GetRootLayer=lambda:SimpleNamespace(identifier='CPU_STAGE')),
                                get_stage_id=lambda:51)
        ns=dict(entry.__dict__,args=args,omni=SimpleNamespace(usd=SimpleNamespace(get_context=lambda:context)),
                timeline=SimpleNamespace(is_playing=lambda:True))
        exec(compile(ast.Module(body=[identity],type_ignores=[]),'<actual identity>','exec'),ns)
        self.assertIs(ns['current_identity']()['playing'],True)
        args.sequential_legacy_milestone=False
        self.assertNotIn('playing',ns['current_identity']())
        args.sequential_legacy_milestone=True
        block=next(n for n in ast.walk(run) if isinstance(n,ast.If)
            and ast.unparse(n.test)=='execution_mode and args.case_id == off_execution.TARGET')
        initial=seq.read_historical_initialization(frozen)['result']
        recorder.result['source_kit_settings']=copy.deepcopy(initial['source_kit_settings'])
        ns.update(execution_mode=True,args=args,init_result=initial,recorder=recorder,
                  config=copy.deepcopy(initial['reference_configuration']))
        code=compile(ast.Module(body=[block],type_ignores=[]),'<actual fresh comparison>','exec')
        exec(code,ns);self.assertIs(recorder.result['initialization_reference_matched'],True)
        ns['config']={'actual_same_scene':False}
        with self.assertRaises(entry.ReferenceConfigurationError):exec(code,ns)

    def test_sequential_actual_fast_shutdown_gate_and_early_bootstrap_order(self):
        args,_,recorder=self.sequential_fixture()
        calls=[];entry.launch_reference_app(lambda args,**kw:calls.append(kw),args)
        self.assertEqual(calls,[{'fast_shutdown':True}])
        for previous,expected in ((SimpleNamespace(),{}),
                (SimpleNamespace(full_extension_shutdown=True),{'fast_shutdown':False}),
                (SimpleNamespace(fabric_off_execution_milestone=True),{'fast_shutdown':True})):
            with self.subTest(old_launcher=expected):
                entry.launch_reference_app(lambda args,**kw:calls.append(kw),previous)
                self.assertEqual(calls[-1],expected)
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        block=next(n for n in ast.walk(main) if isinstance(n,ast.If) and ast.unparse(n.test)=='execution_enabled(args)'
            and any(isinstance(x,ast.Constant) and x.value=='/app/fastShutdown' for x in ast.walk(n)))
        code=compile(ast.Module(body=[block],type_ignores=[]),'<actual fast shutdown>','exec')
        for value in (True,False,None,1):
            ns=dict(entry.__dict__,args=args,recorder=recorder,settings=SimpleNamespace(get=lambda key:value))
            with self.subTest(value=value):
                if value is True:exec(code,ns)
                else:
                    with self.assertRaises(entry.ReferenceConfigurationError):exec(code,ns)
        bootstrap=next(n for n in ast.walk(main) if isinstance(n,ast.Call) and ast.unparse(n.func)=='start_native_supplement')
        app_import=next(n for n in ast.walk(main) if isinstance(n,ast.ImportFrom) and n.module=='isaaclab.app')
        self.assertLess(bootstrap.lineno,app_import.lineno)


if __name__=='__main__':
    suite=unittest.TestSuite(SequentialEntryTests(name) for name in SequentialEntryTests.__dict__ if name.startswith('test_sequential_'))
    unittest.TextTestRunner(verbosity=2).run(suite)

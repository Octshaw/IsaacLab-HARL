"""CPU-only checks of actual independent entry gates and adapter wiring."""
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_fabric_off_execution_contract as contract
import _cr12_fabric_intervention_contract as old_contract
import _cr12_policy_startup_recovery as recovery
import run_cr12_carrier_poisson_reference as entry


class FakeRecorder:
    def __init__(self, output, case=contract.INIT):
        self.output = output
        self.result = dict(case_id=case, fabric_off_execution_milestone=True)
        self.rows = []
        self.lock = threading.RLock()
    def save(self): pass
    def row(self, row): self.rows.append(copy.deepcopy(row))
    def emit(self, event, **kwargs): self.row(dict(event=event, **kwargs))


class ExecutionEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output_root = self.root/'outputs'
        self.patches = [patch.object(entry, 'ROOT', self.root),
            patch.object(contract, 'OUTPUT', self.output_root), patch.dict(os.environ, {}, clear=True),
            patch.object(recovery, 'validate_manifest', lambda value: None),
            patch.object(recovery, 'validate_entry_tokens', lambda args, frozen: None)]
        for p in self.patches:
            p.start(); self.addCleanup(p.stop)
        self.policy_module = ModuleType('_cr12_role_aware_closeout')
        self.policy_module.validate_policy = lambda policy, images: self.assertEqual((policy, images), ({'fake_policy': 1}, {'fake_identity': 1}))
        p = patch.dict(sys.modules, {'_cr12_role_aware_closeout': self.policy_module})
        p.start(); self.addCleanup(p.stop)

    @staticmethod
    def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

    def put(self, name, value):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')
        return path

    def fixture(self, case=contract.INIT):
        output = self.output_root/('attempt_01' if case == contract.INIT else 'attempt_02')
        output.mkdir(parents=True, exist_ok=True)
        private = output/'private_config/user.config.json'
        private.parent.mkdir(exist_ok=True); private.write_text('{}', encoding='utf-8')
        args = SimpleNamespace(case_id=case, run_role=case, device='cpu', headless=False,
            enable_cameras=True, livestream=0, xr=False, distributed=False,
            output_dir=output, preflight=output/'preflight.json', mobile_startup_diagnostics=True,
            fabric_off_execution_milestone=True, fabric_intervention_milestone=False,
            native_recovery_milestone=False, recovery_milestone=False, full_extension_shutdown=False,
            kit_args='--/app/userConfigPath='+str(private)+' '+entry.VIEWPORT_DEFER_TOKEN)
        historical_name='logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
        historical=self.put(historical_name, {'synthetic_old_scene_only': True})
        frozen=dict(candidate=contract.CANDIDATE, case_id=case, run_role=case,
            attempt_index=1 if case == contract.INIT else 2, profile=contract.profile_manifest(),
            fabric_contract=contract.fabric_contract(case), limits=contract.limits(case),
            comparison=entry.COMPARISON, cpu_checks_passed=True, startup_recovery={},
            execution_conditions=contract.execution_conditions(entry.RECOVERY_EXECUTION_CONDITIONS),
            closeout_policy={'fake_policy': 1}, helper_images={'fake_identity': 1},
            historical_fabric_on=dict(result_path=historical_name,result_sha256=self.digest(historical)))
        required=['run_cr12_carrier_poisson_reference.py','_cr12_carrier_reference_runtime.py',
            'supervise_cr12_carrier_poisson_reference.py','run_cr12_carrier_target_capability_probe.py',
            '_cr12_mobile_startup_diagnostics.py','_cr12_policy_startup_recovery.py','_windows_runtime_startup.py',
            '_cr12_fabric_off_execution_contract.py','_cr12_role_aware_closeout.py',
            '_cr12_fabric_intervention_contract.py','_cr12_fabric_intervention.py',
            '_cr12_fabric_initialization.py','_cr12_fabric_off_target_runtime.py']
        frozen['direct_input_sha256']={}
        for name in required:
            relative='scripts/environments/'+name; path=self.put(relative, {'cpu_fake_source': name})
            frozen['direct_input_sha256'][relative]=self.digest(path)
        installed=self.root/'installed'; poisson=installed/'poisson.py'
        source_paths=[poisson,installed/'extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py',
            installed/'extsPhysics/omni.physx.demos/omni/physxdemos/__init__.py',
            installed/'extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda']
        for path in source_paths:
            path.parent.mkdir(parents=True,exist_ok=True);path.write_text('CPU_FAKE_ONLY',encoding='utf-8')
        for p in (patch.object(entry,'I',installed),patch.object(entry,'POISSON',poisson)):
            p.start();self.addCleanup(p.stop)
        frozen['installed_source_sha256']={str(p):self.digest(p) for p in source_paths}
        cpu=self.put('cpu_fake.json', {'PASS': 'CPU_ONLY'})
        frozen['cpu_evidence_sha256']={str(cpu):self.digest(cpu)}
        if case == contract.TARGET:
            directory=self.output_root/'attempt_01';directory.mkdir(exist_ok=True)
            result=dict(candidate=contract.CANDIDATE,case_id=contract.INIT,run_role=contract.INIT,
                target_attempts=0,
                project_native_capture='NOT_APPLICABLE',project_cupti_registration=False,
                runtime=dict(observed_phase='OUTSIDE_STEP',initialization_boundary_reached=True,
                             source_calls=dict(create=1,tensor_start=1,target=0)))
            for name,value in [('result.json',result),('supervisor_result.json',dict(advance_allowed=True,
                    init_qualification=True,candidate=contract.CANDIDATE,case_id=contract.INIT)),
                               ('probe_trace.jsonl',{'fake':'not runtime'})]:
                (directory/name).write_text(json.dumps(value),encoding='utf-8')
            frozen.update(init_attempt=1,init_reference={key:self.digest(directory/name) for key,name in
                [('result_sha256','result.json'),('supervisor_result_sha256','supervisor_result.json'),
                 ('probe_trace_sha256','probe_trace.jsonl')]})
        args.preflight.write_text(json.dumps(frozen),encoding='utf-8')
        return args,frozen,FakeRecorder(output,case)

    def rewrite(self,args,frozen): args.preflight.write_text(json.dumps(frozen),encoding='utf-8')

    def test_distinct_case_limits_and_old_defaults(self):
        for case,total,targets,callbacks in [(contract.INIT,8,0,0),(contract.TARGET,13,3,6)]:
            with self.subTest(case=case):
                limits=entry.active_limits(FakeRecorder(self.root,case))
                self.assertEqual((limits['total_physics'],limits['target_calls'],limits['protocol_callbacks']),
                                 (total,targets,callbacks))
                self.assertIs(contract.fabric_contract(case)['required_enabled'],False)
                self.assertIs(contract.profile_manifest()['original_r1_qualification'],False)
        for result,expected in [({},entry.LIMITS),({'fabric_intervention_milestone':True},old_contract.LIMITS)]:
            with self.subTest(old=result): self.assertEqual(entry.active_limits(SimpleNamespace(result=result)),expected)
        with self.assertRaises(ValueError):contract.limits('R1')
        self.assertIs(entry.scene_snapshot.__kwdefaults__['expected_fabric_enabled'],True)

    def test_arguments_do_not_mix_profiles_or_roles(self):
        for case in contract.CASES:
            args,_,_=self.fixture(case)
            with self.subTest(valid=case):entry.validate_arguments(args)
            for key,value in [('case_id','R1'),('run_role','R1'),('run_role','OFF_CONFIRM'),
                ('fabric_intervention_milestone',True),('native_recovery_milestone',True),
                ('full_extension_shutdown',True),('headless',True)]:
                candidate=copy.deepcopy(args);candidate.recovery_milestone=False;setattr(candidate,key,value)
                with self.subTest(case=case,invalid=key,value=value),self.assertRaises(ValueError):
                    entry.validate_arguments(candidate)

    def test_early_bootstrap_never_registers_or_reads_capture_and_rejects_pollution(self):
        for case in contract.CASES:
            args,frozen,recorder=self.fixture(case)
            values=['--fabric-off-execution-milestone','--case-id',case,'--run-role',case,
                    '--preflight',str(args.preflight)]
            resources={}
            with self.subTest(case=case):
                entry.start_native_supplement(values,args.output_dir,recorder,resources)
                self.assertEqual(resources,{})
                self.assertIs(recorder.result['project_cupti_registration'],False)
                self.assertEqual(recorder.result['project_native_capture'],'NOT_APPLICABLE')
                (args.output_dir/'capture_stop_request.json').write_text('invalid prior diagnostic',encoding='utf-8')
                entry.native_capture_check(recorder,resources)
                entry.native_capture_witness(recorder,'fake_phase')
                self.assertEqual(recorder.rows,[])
            for flag in ('--native-recovery-milestone','--recovery-milestone',
                         '--fabric-intervention-milestone','--full-extension-shutdown'):
                with self.subTest(flag=flag),self.assertRaises(ValueError):
                    entry.start_native_supplement(values+[flag],args.output_dir,recorder,{})
            for key in ('capture_plan','native_supplement','diagnostic_environment','diagnostic_contract','closeout_recovery'):
                bad=dict(frozen,**{key:None});self.rewrite(args,bad)
                with self.subTest(forbidden=key),self.assertRaises(ValueError):
                    entry.start_native_supplement(values,args.output_dir,recorder,{})
            self.rewrite(args,frozen)
            for key in contract.DIAGNOSTIC_ENV_KEYS:
                for value in ('','0','1','fake_capture.log'):
                    with self.subTest(env=key,value=value),patch.dict(os.environ,{key:value}),self.assertRaises(ValueError):
                        entry.start_native_supplement(values,args.output_dir,recorder,{})
        with self.assertRaises(entry.ReferenceConfigurationError):
            entry.native_capture_check(recorder,{'native_supplement':object()})
        resources={};entry.start_native_supplement(['--case-id','R1'],self.root,recorder,resources)
        self.assertEqual(resources,{})

    def test_actual_frozen_gate_checks_case_conditions_bounds_and_direct_inputs(self):
        for case in contract.CASES:
            args,frozen,_=self.fixture(case)
            with self.subTest(valid=case):self.assertEqual(entry.validate_frozen(args),frozen)
            changes=[('candidate','old'),('case_id','R1'),('profile',{}),('fabric_contract',{}),
                ('limits',dict(frozen['limits'],total_physics=99)),('execution_conditions',{}),
                ('direct_input_sha256',{}),('historical_fabric_on',{})]
            for key,value in changes:
                bad=copy.deepcopy(frozen);bad[key]=value;self.rewrite(args,bad)
                with self.subTest(case=case,field=key),self.assertRaises((ValueError,AssertionError)):
                    entry.validate_frozen(args)
            self.rewrite(args,frozen)
            for token in ('--/app/fastShutdown=false','--/app/fastShutdown=true','--profiler','--cupti=1'):
                args.kit_args+=' '+token
                with self.subTest(token=token),self.assertRaises(ValueError):entry.validate_frozen(args)
                args.kit_args=args.kit_args.rsplit(' ',1)[0]

    def test_actual_project_module_membership_is_checked_early_during_native_and_at_endpoint(self):
        args,_,recorder=self.fixture()
        values=['--fabric-off-execution-milestone','--case-id',contract.INIT,'--run-role',contract.INIT,
                '--preflight',str(args.preflight)]
        entry.start_native_supplement(values,args.output_dir,recorder,{})
        self.assertIs(recorder.result['project_native_capture_adapter_loaded'],False)
        self.assertIs(recorder.result['project_native_capture_resource_present'],False)
        saved=[];recorder.save=lambda:saved.append('save')
        for _ in range(3):entry.native_capture_check(recorder,{})
        self.assertEqual(saved,[], 'Stable module checks must not add I/O inside getter windows')
        module=ModuleType('_cr12_cupti_callback_capture')
        with patch.dict(sys.modules,{'_cr12_cupti_callback_capture':module}):
            with self.subTest(boundary='pre_app'),self.assertRaises(entry.ReferenceConfigurationError):
                entry.start_native_supplement(values,args.output_dir,recorder,{})
            with self.subTest(boundary='native'),self.assertRaises(entry.ReferenceConfigurationError):
                entry.native_capture_check(recorder,{})
            self.assertIs(recorder.result['project_native_capture_adapter_loaded'],True)
            self.assertEqual(recorder.result['project_cupti_registration'],'UNKNOWN_PROJECT_CAPTURE_PRESENT')
            tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
            run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_reference')
            function=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='endpoint_state_check')
            called=[]
            ns=dict(entry.__dict__,execution_mode=True,recorder=recorder,
                resources={'fabric_observer':SimpleNamespace(snapshot=lambda phase:called.append(phase))})
            exec(compile(ast.Module(body=[function],type_ignores=[]),'<actual endpoint module gate>','exec'),ns)
            for phase in ('initialization_endpoint','execution_endpoint'):
                with self.subTest(boundary=phase),self.assertRaises(entry.ReferenceConfigurationError):
                    ns['endpoint_state_check'](phase)
            self.assertEqual(called,[])
        first=copy.deepcopy(recorder.result['project_capture_violation_observed'])
        with self.assertRaises(entry.ReferenceConfigurationError):entry.native_capture_check(recorder,{})
        self.assertIs(recorder.result['project_native_capture_adapter_loaded'],False)
        self.assertEqual(recorder.result['project_capture_violation_observed'],first)
        recorder=FakeRecorder(args.output_dir)
        entry.start_native_supplement(values,args.output_dir,recorder,{})
        with patch.dict(sys.modules,{'external_cupti_injection_unknown':ModuleType('external_cupti_injection_unknown')}):
            entry.native_capture_check(recorder,{})
            self.assertEqual(recorder.result['external_native_injection'],'UNKNOWN_NOT_AUDITED')

    def test_target_requires_current_uninstrumented_qualified_initialization(self):
        args,frozen,_=self.fixture(contract.TARGET)
        entry.validate_execution_frozen(args,frozen)
        directory=self.output_root/'attempt_01'
        for name,key,value in [('result.json','candidate','historical_capture'),
                ('result.json','case_id','R1'),('result.json','project_cupti_registration',True),
                ('result.json','target_attempts',1),('result.json','runtime',{}),
                ('result.json','project_native_capture','PASS'),('supervisor_result.json','advance_allowed',False)]:
            path=directory/name;old=path.read_text(encoding='utf-8');packet=json.loads(old);packet[key]=value
            path.write_text(json.dumps(packet),encoding='utf-8')
            modified=copy.deepcopy(frozen)
            modified['init_reference']['result_sha256' if name=='result.json' else 'supervisor_result_sha256']=self.digest(path)
            with self.subTest(name=name,key=key),self.assertRaises(ValueError):entry.validate_execution_frozen(args,modified)
            path.write_text(old,encoding='utf-8')
        for change in ({'init_attempt':True},{'init_attempt':2},{'init_reference':{}},{'capture_reference':{}}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                entry.validate_execution_frozen(args,dict(frozen,**change))
        init_args,init_frozen,_=self.fixture()
        with self.assertRaises(ValueError):entry.validate_execution_frozen(init_args,dict(init_frozen,init_attempt=1))

    def test_fast_shutdown_true_is_explicit_and_old_launcher_kwargs_unchanged(self):
        calls=[]
        launcher=lambda args,**kwargs:calls.append(kwargs)
        for args,expected in [(SimpleNamespace(fabric_off_execution_milestone=True),{'fast_shutdown':True}),
            (SimpleNamespace(full_extension_shutdown=True),{'fast_shutdown':False}),
            (SimpleNamespace(),{})]:
            with self.subTest(expected=expected):
                entry.launch_reference_app(launcher,args);self.assertEqual(calls[-1],expected)
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        block=next(n for n in ast.walk(main) if isinstance(n,ast.If)
                   and 'args.fabric_off_execution_milestone'==ast.unparse(n.test)
                   and any(isinstance(x,ast.Constant) and x.value=='/app/fastShutdown' for x in ast.walk(n)))
        code=compile(ast.Module(body=[block],type_ignores=[]),'<actual shutdown setting gate>','exec')
        for value in (True,False,None,1):
            args=SimpleNamespace(fabric_intervention_milestone=False,fabric_off_execution_milestone=True,
                                 full_extension_shutdown=False)
            recorder=FakeRecorder(self.root)
            ns=dict(args=args,recorder=recorder,settings=SimpleNamespace(get=lambda key:value),
                    ReferenceConfigurationError=entry.ReferenceConfigurationError)
            with self.subTest(effective=value):
                if value is True:exec(code,ns)
                else:
                    with self.assertRaises(entry.ReferenceConfigurationError):exec(code,ns)
                self.assertIs(recorder.result['effective_app_fast_shutdown'],value)

    def test_actual_adapter_branch_uses_new_case_with_original_numpy_phase(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_reference')
        block=next(n for n in run.body if isinstance(n,ast.If) and ast.unparse(n.test)=='execution_mode'
                   and any(isinstance(x,ast.ImportFrom) and x.module=='_cr12_fabric_off_target_runtime' for x in ast.walk(n)))
        code=compile(ast.Module(body=[block],type_ignores=[]),'<actual runtime selection>','exec')
        modules={name:ModuleType(name) for name in ('_cr12_fabric_initialization','_cr12_fabric_off_target_runtime')}
        calls=[]
        modules['_cr12_fabric_initialization'].InitializationRuntime=lambda **kw:calls.append(('INIT',kw))
        modules['_cr12_fabric_off_target_runtime'].FabricOffTargetRuntime=lambda **kw:calls.append(('TARGET',kw))
        for case in contract.CASES:
            args,frozen,_=self.fixture(case)
            ns=dict(entry.__dict__,execution_mode=True,args=args,frozen=frozen,resources={},
                    runtime_kwargs={'journal':'CPU_FAKE_JOURNAL'},current_identity=lambda:None,
                    endpoint_state_check=lambda phase=None:None)
            with self.subTest(case=case),patch.dict(sys.modules,modules):
                exec(code,ns)
                self.assertEqual(calls[-1][1]['execution_case'],case)
                self.assertEqual(calls[-1][1]['run_role'],case)
                if case==contract.TARGET:self.assertEqual(calls[-1][1]['expected_phase'],'OUTSIDE_STEP')
                else:self.assertNotIn('expected_phase',calls[-1][1])
        view=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='view_ready')
        ns=dict(entry.__dict__,source_case='R1',args=SimpleNamespace(case_id=contract.TARGET),fabric_mode=True,
                recorder=FakeRecorder(self.root),write=lambda row:None)
        exec(compile(ast.Module(body=[view],type_ignores=[]),'<actual view_ready>','exec'),ns)
        sim=SimpleNamespace(device_ordinal=-1,is_valid=True,_frontend=type('FrontendNumpy',(),{})())
        native=SimpleNamespace(count=1)
        self.assertEqual(ns['view_ready'](native,sim)['native_parameters'],{})
        sim._frontend=type('FrontendTorch',(),{})()
        with self.assertRaises(entry.ReferenceConfigurationError):ns['view_ready'](native,sim)
        observer_block=next(n for n in run.body if isinstance(n,ast.If) and any(
            isinstance(x,ast.ImportFrom) and x.module=='_cr12_fabric_intervention' for x in ast.walk(n)))
        observer_code=compile(ast.Module(body=[observer_block],type_ignores=[]),'<actual observer selection>','exec')
        observer_module=ModuleType('_cr12_fabric_intervention');observer_calls=[]
        def factory(**kw):
            observer_calls.append(kw);return SimpleNamespace(evidence={},register_events=lambda:None)
        observer_module.FabricIntervention=factory
        for case in contract.CASES:
            ns=dict(entry.__dict__,fabric_mode=True,execution_mode=True,args=SimpleNamespace(case_id=case,run_role=case),
                resources={},extensions=object(),settings=object(),timeline=object(),
                recorder=FakeRecorder(self.root),write=lambda row:None)
            with self.subTest(observer_case=case),patch.dict(sys.modules,{'_cr12_fabric_intervention':observer_module}):
                exec(observer_code,ns)
                self.assertEqual(observer_calls[-1]['execution_case'],case)
                self.assertEqual(observer_calls[-1]['run_role'],case)

    def test_stop_request_timestamp_latches_once_before_work_done_and_old_path_unchanged(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_reference')
        function=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='request_stop')
        code=compile(ast.Module(body=[function],type_ignores=[]),'<actual stop hook>','exec')
        for enabled in (True,False):
            recorder=FakeRecorder(self.root);stop=threading.Event()
            ns=dict(entry.__dict__,execution_mode=enabled,recorder=recorder,stop_request=stop)
            exec(code,ns);ns['request_stop']('first');ns['request_stop']('later')
            with self.subTest(execution=enabled):
                self.assertTrue(stop.is_set())
                self.assertEqual(len(recorder.rows),int(enabled))
                if enabled:
                    self.assertEqual(recorder.rows[0]['event'],'execution_stop_requested')
                    self.assertEqual(recorder.rows[0]['reason'],'first')
                    self.assertGreater(recorder.rows[0]['monotonic_seconds'],0)
                    self.assertEqual(recorder.rows[0]['monotonic_seconds'],
                                     recorder.result['first_stop_request_monotonic_seconds'])
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        calls=[n for n in ast.walk(main) if isinstance(n,ast.Call) and ast.unparse(n.func)=='start_native_supplement']
        app_import=next(n for n in ast.walk(main) if isinstance(n,ast.ImportFrom) and n.module=='isaaclab.app')
        self.assertLess(calls[0].lineno,app_import.lineno)

    def test_historical_comparison_labels_new_target_and_confirmation_scope(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_reference')
        node=next(n for n in ast.walk(run) if isinstance(n,ast.Assign)
                  and any(ast.unparse(t)=="recorder.result['fabric_historical_comparison']" for t in n.targets))
        code=compile(ast.Module(body=[node],type_ignores=[]),'<actual comparison provenance>','exec')
        for case,enabled,expected in [(contract.INIT,True,'initial native state confirmation'),
                (contract.TARGET,True,'three-target and two-hold protocol'),
                ('R1',False,'New diagnostic reads original initial state')]:
            recorder=FakeRecorder(self.root)
            ns=dict(entry.__dict__,recorder=recorder,comparison={'CPU_FAKE':True},execution_mode=enabled,
                    args=SimpleNamespace(case_id=case,run_role=old_contract.OFF_CAPTURE))
            with self.subTest(case=case):
                exec(code,ns)
                self.assertIn(expected,recorder.result['fabric_historical_comparison']['endpoint_difference'])


if __name__=='__main__':unittest.main()

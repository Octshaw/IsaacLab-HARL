"""Native capture entry admission and stop wiring, using CPU/fake ports only."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cr12_reference_recovery_entry import RecoveryEntryTests, entry, execute_nodes, run_node
from _cr12_carrier_reference_runtime import build_reference_demo


class NativeEntryTests(unittest.TestCase):
    temporary = RecoveryEntryTests.temporary
    arguments = RecoveryEntryTests.arguments
    frozen_fixture = RecoveryEntryTests.frozen_fixture
    readiness = RecoveryEntryTests.readiness

    def recorder(self, role='DIAG_NATIVE', native=True):
        output = self.temporary()
        rows, saves = [], []
        result = dict(native_recovery_milestone=native, run_role=role, native_errors=[])
        recorder = SimpleNamespace(output=output, result=result, row=rows.append,
            save=lambda:saves.append(copy.deepcopy(result)))
        return recorder, rows, saves

    def test_native_role_paths_and_default_limits_are_separate(self):
        root = self.temporary(); task, args = self.arguments(root)
        args.native_recovery_milestone = True
        args.recovery_milestone = False
        with patch.object(entry, 'NATIVE_OUTPUT', task), patch.dict(os.environ,
                dict(HEADLESS='0', LIVESTREAM='0', XR='0', ENABLE_CAMERAS='1')):
            for case, role in (('R1','DIAG_NATIVE'), ('R1','R1'), ('D1','D1')):
                with self.subTest(valid_role=role):
                    current = copy.deepcopy(args); current.case_id=case; current.run_role=role
                    entry.validate_arguments(current)
                    self.assertTrue(current.recovery_milestone)
            for case, role, native in (('R1','DIAG',True), ('D1','DIAG_NATIVE',True),
                                      ('R1','D1',True), ('R1','DIAG_NATIVE',False)):
                with self.subTest(invalid_role=(case,role,native)):
                    current = copy.deepcopy(args)
                    current.case_id=case; current.run_role=role; current.native_recovery_milestone=native
                    with self.assertRaises(ValueError): entry.validate_arguments(current)
        changes = dict(constructor_s=600, owned_tree_s=1800, closing_s=120, stage_s=600, playing_s=300)
        for native, role in ((False,'R1'), (False,'DIAG'), (True,'R1'), (True,'D1'), (True,'DIAG_NATIVE')):
            with self.subTest(limit_role=(native,role)):
                recorder = SimpleNamespace(result=dict(native_recovery_milestone=native,run_role=role))
                expected = dict(entry.LIMITS, **changes) if native and role=='DIAG_NATIVE' else entry.LIMITS
                self.assertEqual(entry.active_limits(recorder), expected)
                self.assertEqual(entry.active_limits(recorder)['stage_updates'], 120)
                self.assertEqual(entry.active_limits(recorder)['playing_updates'], 60)
                self.assertEqual(entry.active_limits(recorder)['target_calls'], 3)

    def native_frozen(self):
        root,args,installed,source,frozen = self.frozen_fixture()
        args.native_recovery_milestone=True; args.run_role='DIAG_NATIVE'
        driver=root/'nvcuda.dll'; driver.write_bytes(b'FAKE DRIVER FILE, NEVER LOADED')
        plan=root/'capture_plan.json'; plan.write_text('{"fake":true}',encoding='utf-8')
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        frozen.update(candidate=entry.NATIVE_CANDIDATE,run_role='DIAG_NATIVE',
            limits=copy.deepcopy(entry.NATIVE_LIMITS), diagnostic_environment={},
            diagnostic_contract=dict(endpoint='first_play',play=True,physics_cap=5,target_calls=0),
            capture_plan=dict(tool='cuda_driver_error_log',output='capture/cuda_driver.log',
                external_tool_process=False,automatic_replay=False,cuda_launch_blocking=False,
                driver_path=str(driver),driver_sha256=digest(driver),plan_path=str(plan),plan_sha256=digest(plan)))
        frozen['execution_conditions']['native_capture']='cuda_driver_error_log'
        return root,args,installed,source,frozen

    def test_frozen_capture_plan_env_and_formal_cleanup_are_strict(self):
        root,args,installed,source,frozen = self.native_frozen()
        log=str(args.output_dir/'capture/cuda_driver.log')
        def validate(value,arguments):
            args.preflight.write_text(json.dumps(value),encoding='utf-8')
            return entry.validate_frozen(arguments)
        with patch.object(entry,'ROOT',root), patch.object(entry,'I',installed), \
             patch.object(entry,'POISSON',source), patch.dict(os.environ,{'CUDA_LOG_FILE':log,'CUDA_LAUNCH_BLOCKING':'0'}):
            self.assertEqual(validate(frozen,args),frozen)
            modes=('missing_plan','wrong_tool','wrong_output','external','replay','declared_blocking',
                   'driver_hash','plan_hash','wrong_env','missing_env','ambient_blocking','diagnostic_env',
                   'target_nonzero','physics_cap','endpoint','conditions','legacy_candidate','legacy_limits')
            for mode in modes:
                with self.subTest(rejected=mode):
                    value=copy.deepcopy(frozen); env={'CUDA_LOG_FILE':log,'CUDA_LAUNCH_BLOCKING':'0'}
                    capture=value['capture_plan']
                    if mode=='missing_plan': del value['capture_plan']
                    elif mode=='wrong_tool': capture['tool']='python_stack'
                    elif mode=='wrong_output': capture['output']='elsewhere.log'
                    elif mode=='external': capture['external_tool_process']=True
                    elif mode=='replay': capture['automatic_replay']=True
                    elif mode=='declared_blocking': capture['cuda_launch_blocking']=True
                    elif mode=='driver_hash': capture['driver_sha256']='0'*64
                    elif mode=='plan_hash': capture['plan_sha256']='0'*64
                    elif mode=='wrong_env': env['CUDA_LOG_FILE']=str(root/'another_attempt.log')
                    elif mode=='missing_env': env['CUDA_LOG_FILE']=''
                    elif mode=='ambient_blocking': env['CUDA_LAUNCH_BLOCKING']='1'
                    elif mode=='diagnostic_env': value['diagnostic_environment']={'CUDA_LAUNCH_BLOCKING':'1'}
                    elif mode=='target_nonzero': value['diagnostic_contract']['target_calls']=1
                    elif mode=='physics_cap': value['diagnostic_contract']['physics_cap']=16
                    elif mode=='endpoint': value['diagnostic_contract']['endpoint']='source_create'
                    elif mode=='conditions': value['execution_conditions']['native_capture']='none'
                    elif mode=='legacy_candidate': value['candidate']=entry.RECOVERY_CANDIDATE
                    elif mode=='legacy_limits': value['limits']=copy.deepcopy(entry.RECOVERY_LIMITS)
                    with patch.dict(os.environ,env), self.assertRaises(ValueError): validate(value,args)
            for case in ('R1','D1'):
                for contamination in ('none','capture_plan','cuda_log_file','blocking','missing_r1'):
                    if contamination=='missing_r1' and case=='R1': continue
                    with self.subTest(formal=(case,contamination)):
                        value=copy.deepcopy(frozen); current=copy.deepcopy(args)
                        value['case_id']=value['run_role']=current.case_id=current.run_role=case
                        value['execution_conditions']['native_capture']='none'
                        value.pop('capture_plan'); value.pop('diagnostic_contract')
                        if case=='D1': value['r1_reference']={'synthetic_frozen_reference':True}
                        env={'CUDA_LOG_FILE':'','CUDA_LAUNCH_BLOCKING':'0'}
                        if contamination=='capture_plan': value['capture_plan']=frozen['capture_plan']
                        elif contamination=='cuda_log_file': env['CUDA_LOG_FILE']=log
                        elif contamination=='blocking': env['CUDA_LAUNCH_BLOCKING']='1'
                        elif contamination=='missing_r1': del value['r1_reference']
                        with patch.dict(os.environ,env):
                            if contamination=='none': self.assertEqual(validate(value,current),value)
                            else:
                                with self.assertRaises(ValueError): validate(value,current)

    def test_native_readiness_uses_longer_wall_time_without_more_updates(self):
        for role, now, initial_updates, expected_updates in (
                ('DIAG_NATIVE',120.1,0,2), ('DIAG_NATIVE',600.,0,0),
                ('DIAG_NATIVE',0.,120,0), ('R1',120.1,0,0)):
            with self.subTest(role=role,now=now,cap=initial_updates):
                ports,state,rows=self.readiness([(0,('',0,0),False)],
                    initial_time=now,initial_updates=initial_updates)
                ports[4].result.update(native_recovery_milestone=True,run_role=role)
                with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']), \
                     patch.object(entry.time,'sleep',side_effect=state['sleep']):
                    if expected_updates: entry.wait_stopped_readiness(*ports)
                    else:
                        with self.assertRaises(entry.ReferenceBudgetError): entry.wait_stopped_readiness(*ports)
                self.assertEqual(state['updates'],expected_updates)
                if expected_updates: self.assertEqual(ports[4].result['stopped_readiness']['physics_warmup'],0)

    def test_capture_fatal_return_is_permanent_and_preserves_first(self):
        for code in (700,710,719):
            with self.subTest(fatal_code=code):
                recorder,rows,saves=self.recorder(); resources={'construction_phase':'source_create_before'}
                path=recorder.output/'capture/cuda_driver.log'; path.parent.mkdir()
                path.write_text('cuProbe Returning 3 (CUDA_ERROR_NOT_INITIALIZED)\ncuWait Returning '+str(code),encoding='utf-8')
                entry.native_capture_check(recorder,resources)
                self.assertNotIn('first_driver_fatal_observed',recorder.result)
                with path.open('a',encoding='utf-8') as stream: stream.write(' (CUDA_ERROR_FATAL)\n')
                with self.assertRaises(entry.ReferenceConfigurationError): entry.native_capture_check(recorder,resources)
                first=copy.deepcopy(recorder.result['first_driver_fatal_observed'])
                self.assertIn('Returning '+str(code),first['line'])
                self.assertEqual(first['phase'],'source_create_before')
                self.assertEqual(recorder.result['native_errors'],[])
                self.assertTrue(saves)
                with self.assertRaises(entry.ReferenceConfigurationError): entry.native_capture_check(recorder,resources)
                with path.open('a',encoding='utf-8') as stream: stream.write('cleanup Returning 719 (CUDA_ERROR_LAUNCH_FAILED)\n')
                resources['construction_phase']='cleanup'
                with self.assertRaises(entry.ReferenceConfigurationError): entry.native_capture_check(recorder,resources)
                self.assertEqual(recorder.result['first_driver_fatal_observed'],first)

    def test_capture_stop_request_and_nonfatal_api_return_do_not_become_scene_faults(self):
        recorder,rows,saves=self.recorder(); resources={}
        entry.native_capture_check(recorder,resources)
        path=recorder.output/'capture/cuda_driver.log'; path.parent.mkdir()
        path.write_text('cuInit Returning 3 (CUDA_ERROR_NOT_INITIALIZED)\ncuCheck Returning 801 (CUDA_ERROR_NOT_SUPPORTED)\n',encoding='utf-8')
        entry.native_capture_check(recorder,resources)
        self.assertNotIn('first_driver_fatal_observed',recorder.result)
        self.assertEqual(recorder.result['native_errors'],[])
        stop=recorder.output/'capture_stop_request.json'
        first={'reason':'CAPTURE_TRUNCATED','bytes':536870912}
        stop.write_text(json.dumps(first),encoding='utf-8')
        with self.assertRaises(entry.ReferenceConfigurationError): entry.native_capture_check(recorder,resources)
        stop.write_text(json.dumps({'reason':'secondary cleanup'}),encoding='utf-8')
        with self.assertRaises(entry.ReferenceConfigurationError): entry.native_capture_check(recorder,resources)
        self.assertEqual(recorder.result['native_capture_stop'],first)
        self.assertNotIn('first_driver_fatal_observed',recorder.result)
        for native,role in ((False,'DIAG'),(True,'R1'),(True,'D1')):
            with self.subTest(ignored_capture=(native,role)):
                recorder.result.update(native_recovery_milestone=native,run_role=role)
                entry.native_capture_check(recorder,resources)

    def test_module_witness_uses_only_already_loaded_handles(self):
        recorder,rows,saves=self.recorder(); calls=[]
        class Function:
            def __init__(self, fn): self.fn=fn
            def __call__(self,*args): return self.fn(*args)
        class Buffer:
            value=''
            def __len__(self): return 32768
        def handle(name):
            calls.append(('handle',name))
            return {'nvcuda.dll':1,'PhysXGpu_64.dll':2,'PhysX_64.dll':3}.get(name,0)
        def filename(value,buffer,size):
            calls.append(('filename',value,size))
            if value==2: return 0
            buffer.value='C:/Windows/System32/nvcuda.dll' if value==1 else 'C:/fake/PhysX_64.dll'
            return len(buffer.value)
        kernel=SimpleNamespace(GetModuleHandleW=Function(handle),GetModuleFileNameW=Function(filename))
        def windll(name,**kwargs):
            self.assertEqual(name,'kernel32'); self.assertEqual(kwargs,{'use_last_error':True})
            calls.append(('WinDLL',name)); return kernel
        fake=SimpleNamespace(WinDLL=windll,create_unicode_buffer=lambda size:Buffer(),
            wintypes=SimpleNamespace(LPCWSTR=object,HMODULE=object,LPWSTR=object,DWORD=object))
        with patch.dict(sys.modules,{'ctypes':fake}),patch.object(entry.os,'name','nt'), \
             patch.dict(os.environ,{'CUDA_LOG_FILE':'child/capture/cuda_driver.log','CUDA_LAUNCH_BLOCKING':''}):
            entry.native_capture_witness(recorder,'entry_before_app_launcher_import')
            self.assertEqual(rows[0]['modules']['nvcuda.dll'],'C:/Windows/System32/nvcuda.dll')
            self.assertEqual(rows[0]['modules']['PhysXGpu_64.dll'],'PATH_UNKNOWN')
            self.assertEqual(rows[0]['modules']['omni.physx.plugin.dll'],'NOT_LOADED_AT_SAMPLE')
            self.assertEqual(rows[0]['pid'],os.getpid()); self.assertEqual(rows[0]['executable'],sys.executable)
            self.assertEqual(rows[0]['cuda_log_file'],'child/capture/cuda_driver.log')
            before=list(calls); recorder.result['native_recovery_milestone']=False
            entry.native_capture_witness(recorder,'old_profile')
            self.assertEqual(calls,before); self.assertEqual(len(rows),1)
        self.assertEqual([v for v in calls if v[0]=='WinDLL'],[('WinDLL','kernel32')])
        self.assertEqual(saves,[])

    def test_early_witness_precedes_launcher_import_and_constructor_check_precedes_native_work(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8-sig'))
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        nodes=list(ast.walk(main))
        witness=[n for n in nodes if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='native_capture_witness']
        first=next(n for n in witness if isinstance(n.args[1],ast.Constant) and n.args[1].value=='entry_before_app_launcher_import')
        imported=next(n for n in nodes if isinstance(n,ast.ImportFrom) and n.module=='isaaclab.app')
        constructor=next(n for n in nodes if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='AppLauncher')
        check=next(n for n in nodes if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='native_capture_check')
        carb=next(n for n in nodes if isinstance(n,ast.Import) and any(a.name=='carb' for a in n.names))
        self.assertLess(first.lineno,imported.lineno)
        self.assertLess(imported.lineno,constructor.lineno)
        self.assertLess(constructor.lineno,check.lineno)
        self.assertLess(check.lineno,carb.lineno)

    def test_playing_update_stops_on_driver_fatal_before_next_active_update(self):
        recorder,rows,saves=self.recorder(); recorder.result['playing_outer_updates']=0
        resources={'construction_phase':'first_play'}; stop=threading.Event()
        path=recorder.output/'capture/cuda_driver.log'; path.parent.mkdir()
        count=[]
        def update():
            count.append('update')
            path.write_text('cuStreamSynchronize Returning 700 (CUDA_ERROR_ILLEGAL_ADDRESS)\n',encoding='utf-8')
        run=run_node()
        check=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='native_check')
        loop=next(n for n in run.body if isinstance(n,ast.While) and ast.unparse(n.test)=='not stop_request.is_set()')
        namespace=dict(entry.__dict__,recorder=recorder,resources=resources,stop_request=stop,
            app=SimpleNamespace(update=update),limits=entry.active_limits(recorder),started=entry.time.monotonic(),
            runtime=SimpleNamespace(abort=lambda *a,**kw:self.fail('Unexpected budget abort')))
        execute_nodes([check],namespace)
        with self.assertRaises(entry.ReferenceConfigurationError): execute_nodes([loop],namespace)
        self.assertEqual(count,['update']); self.assertEqual(recorder.result['playing_outer_updates'],1)
        with self.assertRaises(entry.ReferenceConfigurationError): namespace['native_check']()
        self.assertEqual(recorder.result['native_errors'],[])
        recorder.result.pop('first_driver_fatal_observed')
        recorder.result['native_errors'].append(dict(physics_relevant=True,message='independent PhysX fault'))
        with self.assertRaisesRegex(entry.ReferenceConfigurationError,'Native initialization error'): namespace['native_check']()
        recorder.result['native_errors']=[]; stop.set()
        with self.assertRaisesRegex(entry.ReferenceConfigurationError,'Latched'): namespace['native_check']()

    def test_native_diagnostic_legacy_gate_prevents_original_targets(self):
        calls=[]
        class Original:
            def on_physics_step(self,dt): calls.append(('source_target',dt))
        runtime=SimpleNamespace(callback=lambda demo,dt,original:original(),clock=lambda:{'pre_count':1},
                                seal=lambda:calls.append(('seal',)))
        formal=build_reference_demo(Original,runtime)
        diagnostic_class=build_reference_demo(Original,runtime)
        run=run_node()
        choose=next(n for n in run.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='diagnostic' for t in n.targets))
        gate=next(n for n in run.body if isinstance(n,ast.If) and ast.unparse(n.test)=='diagnostic')
        rows=[]; recorder=SimpleNamespace(result={})
        namespace=dict(args=SimpleNamespace(run_role='DIAG_NATIVE'),frozen={'diagnostic_contract':{'endpoint':'first_play'}},
            Wrapped=diagnostic_class,runtime=runtime,write=rows.append,recorder=recorder)
        execute_nodes([choose,gate],namespace)
        diagnostic_class().on_physics_step(.01)
        self.assertEqual(calls,[('seal',)])
        self.assertEqual(recorder.result['diagnostic_endpoint_observed'],'first_play')
        formal().on_physics_step(.01)
        self.assertEqual(calls[-1],('source_target',.01))

    def supplement_fixture(self):
        root,args,installed,source,frozen=self.native_frozen()
        helper='scripts/environments/_cr12_cupti_callback_capture.py'
        helper_path=root/helper
        helper_path.write_text('# Synthetic helper input, never imported from disk\n',encoding='utf-8')
        library=root/'fake_cupti.dll'; library.write_bytes(b'FAKE CUPTI, NEVER LOADED')
        digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
        frozen['direct_input_sha256'][helper]=digest(helper_path)
        frozen['capture_plan']['supplement']=dict(tool='cupti_driver_callbacks_v1',
            library_path=str(library),library_sha256=digest(library))
        frozen['execution_conditions']['native_supplement']='cupti_driver_callbacks_v1'
        values=['--native-recovery-milestone','--run-role','DIAG_NATIVE','--preflight',str(args.preflight)]
        return root,args,installed,source,frozen,values

    def test_supplement_bootstrap_rejects_drift_before_loading_helper(self):
        root,args,installed,source,frozen,values=self.supplement_fixture()
        recorder,rows,saves=self.recorder(); calls=[]; phases=[]
        capture=SimpleNamespace(phase=phases.append)
        def start(output,supplement): calls.append((output,copy.deepcopy(supplement))); return capture
        helper=SimpleNamespace(start_capture=start)
        log=str(args.output_dir/'capture/cuda_driver.log')
        with patch.object(entry,'ROOT',root),patch.object(entry,'NATIVE_OUTPUT',args.output_dir.parent), \
             patch.dict(sys.modules,{'_cr12_cupti_callback_capture':helper}), \
             patch.dict(os.environ,{'CUDA_LOG_FILE':log,'CUDA_LAUNCH_BLOCKING':'0'}):
            args.preflight.write_text(json.dumps(frozen),encoding='utf-8'); resources={}
            entry.start_native_supplement(values,args.output_dir,recorder,resources)
            self.assertIs(resources['native_supplement'],capture)
            self.assertEqual(calls,[(args.output_dir,frozen['capture_plan']['supplement'])])
            self.assertEqual(phases,['entry_before_app_launcher_import'])
            self.assertEqual(rows[-1]['event'],'native_supplement_started')
            self.assertTrue(saves)
            for mode in ('candidate','frozen_role','argument_role','wrong_preflight','output_parent','limits',
                         'condition','blocking','wrong_log','helper_hash','plan_hash'):
                with self.subTest(bootstrap_rejected=mode):
                    changed=copy.deepcopy(frozen); current=list(values); env={}; output=args.output_dir
                    if mode=='candidate': changed['candidate']=entry.RECOVERY_CANDIDATE
                    elif mode=='frozen_role': changed['run_role']='R1'
                    elif mode=='argument_role': current[current.index('--run-role')+1]='R1'
                    elif mode=='wrong_preflight': current[current.index('--preflight')+1]=str(root/'other.json')
                    elif mode=='output_parent':
                        output=root/'other'/'attempt_01'; output.mkdir(parents=True)
                        current[current.index('--preflight')+1]=str(output/'preflight.json')
                    elif mode=='limits': changed['limits']['diag_constructor_s']=601
                    elif mode=='condition': changed['execution_conditions']['native_supplement']='none'
                    elif mode=='blocking': env['CUDA_LAUNCH_BLOCKING']='1'
                    elif mode=='wrong_log': env['CUDA_LOG_FILE']=str(root/'other.log')
                    elif mode=='helper_hash': changed['direct_input_sha256']['scripts/environments/_cr12_cupti_callback_capture.py']='0'*64
                    elif mode=='plan_hash': changed['capture_plan']['plan_sha256']='0'*64
                    (output/'preflight.json').write_text(json.dumps(changed),encoding='utf-8')
                    with patch.dict(os.environ,env),self.assertRaises(ValueError):
                        entry.start_native_supplement(current,output,recorder,{})
                    self.assertEqual(len(calls),1)
            for mode in ('old_non_native','native_driver_only','formal_without_capture'):
                with self.subTest(no_supplement=mode):
                    changed=copy.deepcopy(frozen); current=list(values)
                    if mode=='old_non_native': current.remove('--native-recovery-milestone')
                    elif mode=='native_driver_only': changed['capture_plan'].pop('supplement')
                    else: changed.pop('capture_plan'); changed['run_role']='R1'
                    args.preflight.write_text(json.dumps(changed),encoding='utf-8')
                    entry.start_native_supplement(current,args.output_dir,recorder,{})
                    self.assertEqual(len(calls),1)

    def test_frozen_supplement_hash_condition_and_formal_isolation(self):
        root,args,installed,source,frozen,values=self.supplement_fixture()
        log=str(args.output_dir/'capture/cuda_driver.log')
        def validate(value,current):
            args.preflight.write_text(json.dumps(value),encoding='utf-8')
            return entry.validate_frozen(current)
        with patch.object(entry,'ROOT',root),patch.object(entry,'I',installed),patch.object(entry,'POISSON',source), \
             patch.dict(os.environ,{'CUDA_LOG_FILE':log,'CUDA_LAUNCH_BLOCKING':'0'}):
            self.assertEqual(validate(frozen,args),frozen)
            for mode in ('wrong_tool','wrong_hash','missing_condition','formal_r1','formal_d1'):
                with self.subTest(supplement_rejected=mode):
                    changed=copy.deepcopy(frozen); current=copy.deepcopy(args)
                    if mode=='wrong_tool': changed['capture_plan']['supplement']['tool']='other'
                    elif mode=='wrong_hash': changed['capture_plan']['supplement']['library_sha256']='0'*64
                    elif mode=='missing_condition': changed['execution_conditions'].pop('native_supplement')
                    else:
                        case='R1' if mode=='formal_r1' else 'D1'
                        current.case_id=current.run_role=changed['case_id']=changed['run_role']=case
                        changed['r1_reference']={'fake':True}
                    with self.assertRaises(ValueError): validate(changed,current)

    def test_supplement_phase_and_failure_check_are_forwarded_without_overwriting_first(self):
        recorder,rows,saves=self.recorder(); recorder.result['recovery_milestone']=True
        phases=[]; checks=[]
        def check(): checks.append('check'); raise RuntimeError('latched CUPTI callback failure')
        resources={'native_supplement':SimpleNamespace(phase=phases.append,check=check)}
        with patch.object(entry,'native_capture_witness',lambda *a:None):
            entry.stage_marker(recorder,resources,'source_create_before')
        self.assertEqual(phases,['source_create_before'])
        self.assertEqual(resources['construction_phase'],'source_create_before')
        with self.assertRaisesRegex(RuntimeError,'latched CUPTI'): entry.native_capture_check(recorder,resources)
        self.assertEqual(checks,['check'])
        first={'line':'original driver fatal'}
        recorder.result['first_driver_fatal_observed']=first
        with self.assertRaises(entry.ReferenceConfigurationError): entry.native_capture_check(recorder,resources)
        self.assertEqual(checks,['check']); self.assertIs(recorder.result['first_driver_fatal_observed'],first)
        recorder.result['run_role']='R1'; entry.native_capture_check(recorder,resources)
        self.assertEqual(checks,['check'])

    def test_supplement_close_after_source_cleanup_before_app_even_on_failure(self):
        for mode in ('success','close_failure','no_app','no_supplement'):
            with self.subTest(close_path=mode):
                recorder,rows,saves=self.recorder(); calls=[]
                first={'line':'first native fatal, must remain unchanged'}
                recorder.result.update(first_driver_fatal_observed=first,secondary_failures=[],
                    simulation_stopped_event_observed=True,closing_outer_updates=0)
                recorder.emit=lambda name,**kwargs:calls.append(name)
                def close():
                    calls.append('supplement.close')
                    if mode=='close_failure': raise RuntimeError('unsubscribe failed')
                resources=dict(timeline=SimpleNamespace(stop=lambda:calls.append('timeline.stop')),
                    demo=SimpleNamespace(on_shutdown=lambda:calls.append('source.on_shutdown')),played=False)
                if mode!='no_supplement': resources['native_supplement']=SimpleNamespace(close=close)
                app=None if mode=='no_app' else SimpleNamespace(close=lambda:calls.append('app.close'))
                entry.close_reference(recorder,resources,app,lambda *a:None)
                if mode!='no_supplement':
                    self.assertLess(calls.index('source.on_shutdown'),calls.index('supplement.close'))
                    expected='FAILED_BEFORE_APP_CLOSE' if mode=='close_failure' else 'RETURNED_BEFORE_APP_CLOSE'
                    self.assertEqual(recorder.result['native_supplement_close'],expected)
                    if mode!='no_app': self.assertLess(calls.index('supplement.close'),calls.index('app.close'))
                if mode!='no_app': self.assertTrue(recorder.result['app_close_returned'])
                self.assertIs(recorder.result['first_driver_fatal_observed'],first)
                self.assertEqual(len(recorder.result['secondary_failures']),1 if mode=='close_failure' else 0)
                if mode=='close_failure': self.assertEqual(recorder.result['secondary_failures'][0]['phase'],'native_supplement_close')

    def test_main_bootstrap_failure_is_inside_finally_and_precedes_launcher_import(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8-sig'))
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        guarded=next(n for n in main.body if isinstance(n,ast.Try))
        bootstrap=next(n for n in ast.walk(guarded) if isinstance(n,ast.Call)
            and isinstance(n.func,ast.Name) and n.func.id=='start_native_supplement')
        imported=next(n for n in ast.walk(guarded) if isinstance(n,ast.ImportFrom) and n.module=='isaaclab.app')
        self.assertLess(bootstrap.lineno,imported.lineno)
        recorder,rows,saves=self.recorder(); recorder.result['failures']=[]
        recorder.emit=lambda *a,**kw:None
        events=[]; capture=object()
        def bootstrap_failure(values,output,current,resources):
            resources['native_supplement']=capture
            raise ValueError('synthetic early bootstrap phase failure')
        def close(current,resources,app,observer):
            self.assertIs(resources['native_supplement'],capture); self.assertIsNone(app)
            events.append('closed')
        fake_diagnostics=SimpleNamespace(StartupDiagnostics=lambda *a:lambda *a,**kw:None)
        with patch.dict(sys.modules,{'_cr12_mobile_startup_diagnostics':fake_diagnostics}), \
             patch.object(entry,'Recorder',lambda *a:recorder), \
             patch.object(entry,'native_capture_witness',lambda *a:None), \
             patch.object(entry,'start_native_supplement',bootstrap_failure),patch.object(entry,'close_reference',close):
            code=entry.main(['--output-dir',str(recorder.output),'--case-id','R1','--native-recovery-milestone'])
        self.assertEqual(code,1); self.assertEqual(events,['closed'])
        self.assertIn('synthetic early bootstrap',recorder.result['failures'][0]['message'])
        self.assertNotIn('isaaclab.app',sys.modules)


if __name__=='__main__': unittest.main()

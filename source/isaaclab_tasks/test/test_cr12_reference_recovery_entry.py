"""Focused recovery entry checks with CPU ports; no Kit/App/native physics."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import run_cr12_carrier_poisson_reference as entry
from _cr12_carrier_reference_runtime import build_reference_demo
from _cr12_policy_startup_recovery import recovery_manifest


def run_node():
    tree = ast.parse(Path(entry.__file__).read_text(encoding='utf-8-sig'))
    return next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'run_reference')


def execute_nodes(nodes, namespace):
    code = ast.fix_missing_locations(ast.Module(body=copy.deepcopy(nodes), type_ignores=[]))
    exec(compile(code, entry.__file__, 'exec'), namespace)


class RecoveryEntryTests(unittest.TestCase):
    def temporary(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name)

    def readiness(self, samples, *, initial_updates=0, initial_time=0., update_hook=None,
                  initially_playing=False, native_hook=None):
        state = dict(now=initial_time, updates=0, playing=initially_playing, checks=0, sleeps=[])
        rows = []
        recorder = SimpleNamespace(result={'stage_outer_updates':initial_updates}, row=rows.append, save=lambda:None)
        def update():
            state['updates'] += 1
            state['now'] += .1
            if update_hook: update_hook(state)
        def sample(): return samples[min(max(state['updates']-1, 0), len(samples)-1)]
        def check():
            state['checks'] += 1
            if native_hook: native_hook(state)
        def sleep(seconds):
            state['sleeps'].append(seconds)
            state['now'] += seconds
        state['sleep'] = sleep
        ports = (SimpleNamespace(update=update), SimpleNamespace(is_playing=lambda:state['playing']),
                 SimpleNamespace(get_num_collision_tasks=lambda:sample()[0]),
                 SimpleNamespace(get_stage_loading_status=lambda:sample()[1],
                                 get_stage_streaming_status=lambda:sample()[2]), recorder, check, 0.)
        return ports, state, rows

    def test_stopped_poll_rechecks_zero_after_back_to_back_work(self):
        samples = [(0, ('',0,0), False), (2, ('load',1,2), True),
                   (0, ('',0,0), False), (0, ('',0,0), False)]
        ports, state, rows = self.readiness(samples)
        with patch.object(entry.time, 'monotonic', side_effect=lambda:state['now']), \
             patch.object(entry.time, 'sleep', side_effect=state['sleep']):
            entry.wait_stopped_readiness(*ports)
        self.assertEqual(state['updates'], 4)
        self.assertEqual(state['checks'], 11)
        self.assertEqual(state['sleeps'], [.25,.25,.25])
        self.assertEqual([r['consecutive_ready'] for r in rows], [1,0,1,2])
        self.assertEqual([r['collision_tasks'] for r in rows], [0,2,0,0])
        self.assertEqual(ports[4].result['stopped_readiness'], dict(ready=True, samples=rows, physics_warmup=0))

    def test_readiness_bounds_state_and_native_failure_prohibit_more_updates(self):
        def error(state):
            if state['checks'] == 2: raise RuntimeError('injected native error')
        modes = [
            ('update_limit',dict(initial_updates=120),entry.ReferenceBudgetError,0),
            ('time_limit',dict(initial_time=120.),entry.ReferenceBudgetError,0),
            ('single_update_overrun',dict(update_hook=lambda s:s.update(now=121.)),entry.ReferenceBudgetError,1),
            ('already_playing',dict(initially_playing=True),entry.ReferenceConfigurationError,0),
            ('update_started_playing',dict(update_hook=lambda s:s.update(playing=True)),entry.ReferenceBudgetError,1),
            ('native_post_update',dict(native_hook=error),RuntimeError,1),
        ]
        for name, changes, exception, updates in modes:
            with self.subTest(mode=name):
                ports, state, _ = self.readiness([(0, ('',0,0), False)], **changes)
                with patch.object(entry.time, 'monotonic', side_effect=lambda:state['now']), \
                     patch.object(entry.time, 'sleep', side_effect=state['sleep']), self.assertRaises(exception):
                    entry.wait_stopped_readiness(*ports)
                self.assertEqual(state['updates'], updates)
                self.assertNotIn('stopped_readiness', ports[4].result)

    def test_readiness_rejects_malformed_native_observation(self):
        for packet in ((-1, ('',0,0), False), (True, ('',0,0), False),
                       (0, ('',0), False), (0, ('',0,0), 0)):
            with self.subTest(packet=packet):
                ports, state, _ = self.readiness([packet])
                with patch.object(entry.time, 'monotonic', side_effect=lambda:state['now']), \
                     patch.object(entry.time, 'sleep', side_effect=state['sleep']), \
                     self.assertRaises(entry.ReferenceConfigurationError):
                    entry.wait_stopped_readiness(*ports)
                self.assertEqual(state['updates'], 1)

    def test_stopped_pacing_services_background_load_and_checks_sleep_boundaries(self):
        ports,state,rows=self.readiness([(0,('',0,0),False)])
        ports=list(ports)
        def pending(): return sum(state['sleeps']) < .5
        ports[2]=SimpleNamespace(get_num_collision_tasks=lambda:0)
        ports[3]=SimpleNamespace(get_stage_loading_status=lambda:('MDL',0,8) if pending() else ('',0,0),
                                 get_stage_streaming_status=pending)
        with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']), \
             patch.object(entry.time,'sleep',side_effect=state['sleep']):
            entry.wait_stopped_readiness(*ports)
        self.assertEqual(state['sleeps'],[.25,.25,.25])
        self.assertEqual(state['updates'],4)
        self.assertEqual([r['consecutive_ready'] for r in rows],[0,0,1,2])
        self.assertEqual(ports[4].result['stopped_readiness']['physics_warmup'],0)

        for mode in ('native_during_sleep','playing_during_sleep','wall_during_sleep',
                     'cap_reached_before_sleep','cap_already_full'):
            with self.subTest(pacing_boundary=mode):
                def native_check(current):
                    if current.get('native_failed'): raise RuntimeError('native error while background work runs')
                options=dict(native_hook=native_check)
                if mode=='wall_during_sleep': options['initial_time']=119.7
                elif mode=='cap_reached_before_sleep': options['initial_updates']=119
                elif mode=='cap_already_full': options['initial_updates']=120
                ports,state,rows=self.readiness([(0,('MDL',0,8),True)],**options)
                def sleep(seconds):
                    state['sleep'](seconds)
                    if mode=='native_during_sleep': state['native_failed']=True
                    elif mode=='playing_during_sleep': state['playing']=True
                error=(RuntimeError if mode=='native_during_sleep' else entry.ReferenceConfigurationError
                       if mode=='playing_during_sleep' else entry.ReferenceBudgetError)
                with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']), \
                     patch.object(entry.time,'sleep',side_effect=sleep),self.assertRaises(error):
                    entry.wait_stopped_readiness(*ports)
                self.assertEqual(state['updates'],0 if mode=='cap_already_full' else 1)
                if mode.startswith('cap_'): self.assertEqual(state['sleeps'],[])
                else:
                    self.assertEqual(len(state['sleeps']),1)
                    self.assertLessEqual(state['sleeps'][0],.25)
                if mode=='wall_during_sleep':
                    self.assertAlmostEqual(state['sleeps'][0],.2)
                    self.assertEqual(state['now'],120.)
                self.assertNotIn('stopped_readiness',ports[4].result)

    def arguments(self, root, attempt_name='attempt_06'):
        task = root/'task'
        attempt = task/attempt_name
        private = attempt/'private_config/user.config.json'
        private.parent.mkdir(parents=True)
        private.write_text('{}', encoding='utf-8')
        preflight = attempt/'preflight.json'
        preflight.write_text('{}', encoding='utf-8')
        return task, SimpleNamespace(case_id='R1', device='cpu', headless=False,
            enable_cameras=True, livestream=0, xr=False, distributed=False,
            output_dir=attempt, preflight=preflight, mobile_startup_diagnostics=True,
            recovery_milestone=True, run_role='R1',
            kit_args=' '.join(['--/app/userConfigPath='+private.as_posix(), *recovery_manifest()['kit_tokens']]))

    def test_new_six_attempt_paths_and_diagnostic_roles_are_explicit(self):
        root = self.temporary(); task, good = self.arguments(root)
        clean = dict(HEADLESS='0', LIVESTREAM='0', XR='0', ENABLE_CAMERAS='1')
        with patch.object(entry, 'RECOVERY_OUTPUT', task), patch.dict(os.environ, clean):
            entry.validate_arguments(copy.deepcopy(good))
            for case_id, role in (('R1','DIAG'), ('R1','R1'), ('D1','D1')):
                with self.subTest(valid_role=role):
                    args=copy.deepcopy(good); args.case_id=case_id; args.run_role=role
                    entry.validate_arguments(args)
                    self.assertEqual(args.run_role,role)
            _, seventh=self.arguments(root,'attempt_07')
            for name,value in (('seventh',seventh),('non_milestone',dict(recovery_milestone=False)),
                ('diag_d1',dict(case_id='D1',run_role='DIAG')),('role_mismatch',dict(run_role='D1'))):
                with self.subTest(invalid=name):
                    args=copy.deepcopy(good)
                    if isinstance(value,dict): vars(args).update(value)
                    else: args=value
                    with self.assertRaises(ValueError): entry.validate_arguments(args)

    def frozen_fixture(self):
        root=self.temporary(); _,args=self.arguments(root)
        args.kit_args += ' '+entry.VIEWPORT_DEFER_TOKEN
        required=['scripts/environments/'+n for n in (
            'run_cr12_carrier_poisson_reference.py','_cr12_carrier_reference_runtime.py',
            'supervise_cr12_carrier_poisson_reference.py','run_cr12_carrier_target_capability_probe.py',
            '_cr12_mobile_startup_diagnostics.py','_cr12_policy_startup_recovery.py','_windows_runtime_startup.py')]
        files=[]
        for name in required:
            path=root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(name,encoding='utf-8'); files.append(path)
        installed=root/'installed'; source=installed/'source.py'
        originals=[source,installed/'extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py',
            installed/'extsPhysics/omni.physx.demos/omni/physxdemos/__init__.py',
            installed/'extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda']
        for path in originals:
            path.parent.mkdir(parents=True,exist_ok=True); path.write_text(path.name,encoding='utf-8')
        cpu=root/'cpu.json'; cpu.write_text('{"synthetic":true}',encoding='utf-8')
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        frozen=dict(candidate=entry.RECOVERY_CANDIDATE,case_id='R1',run_role='R1',cpu_checks_passed=True,
            execution_conditions=copy.deepcopy(entry.RECOVERY_EXECUTION_CONDITIONS),limits=copy.deepcopy(entry.RECOVERY_LIMITS),
            comparison=copy.deepcopy(entry.COMPARISON),startup_recovery=recovery_manifest(),
            direct_input_sha256={p.relative_to(root).as_posix():digest(p) for p in files},
            installed_source_sha256={p.as_posix():digest(p) for p in originals},cpu_evidence_sha256={cpu.as_posix():digest(cpu)})
        return root,args,installed,source,frozen

    def test_frozen_conditions_and_diagnostic_limits_cannot_drift(self):
        root,args,installed,source,frozen=self.frozen_fixture()
        def validate(value,arguments):
            args.preflight.write_text(json.dumps(value),encoding='utf-8')
            return entry.validate_frozen(arguments)
        with patch.object(entry,'ROOT',root),patch.object(entry,'I',installed),patch.object(entry,'POISSON',source), \
             patch.dict(os.environ,{'CUDA_LAUNCH_BLOCKING':'0'}):
            self.assertEqual(validate(frozen,args),frozen)
            for mode in ('old_candidate','old_limits','missing_role','conditions','missing_d1','diag_target',
                         'diag_no_endpoint','diag_bad_play','diag_cap_zero','diag_cap_large','diag_cap_bool',
                         'source_create_physics','viewport_token_missing','viewport_token_repeated','viewport_token_conflict'):
                with self.subTest(mode=mode):
                    value=copy.deepcopy(frozen); changed=copy.deepcopy(args)
                    if mode=='old_candidate': value['candidate']=entry.CANDIDATE
                    elif mode=='old_limits': value['limits']=copy.deepcopy(entry.LIMITS)
                    elif mode=='missing_role': del value['run_role']
                    elif mode=='conditions': value['execution_conditions']['cuda_launch_blocking']=True
                    elif mode=='missing_d1': value['case_id']=value['run_role']=changed.case_id=changed.run_role='D1'
                    elif mode=='viewport_token_missing': changed.kit_args=changed.kit_args.replace(entry.VIEWPORT_DEFER_TOKEN,'')
                    elif mode=='viewport_token_repeated': changed.kit_args+=' '+entry.VIEWPORT_DEFER_TOKEN
                    elif mode=='viewport_token_conflict': changed.kit_args+=' --'+entry.VIEWPORT_DEFER_KEY+'=false'
                    else:
                        value['run_role']=changed.run_role='DIAG'
                        value['diagnostic_contract']=dict(endpoint='first_play',play=True,physics_cap=8,target_calls=0)
                        if mode=='diag_target': value['diagnostic_contract']['target_calls']=1
                        elif mode=='diag_no_endpoint': value['diagnostic_contract']['endpoint']='constructor'
                        elif mode=='diag_bad_play': value['diagnostic_contract']['play']=False
                        elif mode=='diag_cap_zero': value['diagnostic_contract']['physics_cap']=0
                        elif mode=='diag_cap_large': value['diagnostic_contract']['physics_cap']=17
                        elif mode=='diag_cap_bool': value['diagnostic_contract']['physics_cap']=True
                        else: value['diagnostic_contract'].update(endpoint='source_create',play=False,physics_cap=1)
                    with self.assertRaises(ValueError): validate(value,changed)
            for endpoint in ('source_create','first_play'):
                with self.subTest(valid_diagnostic=endpoint):
                    value=copy.deepcopy(frozen); value['run_role']=args.run_role='DIAG'
                    value['diagnostic_contract']=dict(endpoint=endpoint,play=endpoint=='first_play',
                        physics_cap=8 if endpoint=='first_play' else 0,target_calls=0)
                    self.assertEqual(validate(value,args),value)
            for mode in ('diag_exact_one','formal_declared','formal_ambient','diag_actual_zero',
                         'diag_actual_missing','diag_numeric','diag_extra_key','diag_condition_mismatch'):
                with self.subTest(cuda_environment=mode):
                    value=copy.deepcopy(frozen); changed=copy.deepcopy(args)
                    changed.run_role=value['run_role']='DIAG'
                    value['diagnostic_contract']=dict(endpoint='first_play',play=True,physics_cap=8,target_calls=0)
                    value['diagnostic_environment']={'CUDA_LAUNCH_BLOCKING':'1'}
                    value['execution_conditions']['cuda_launch_blocking']=True
                    actual='1'
                    if mode=='formal_declared': changed.run_role=value['run_role']='R1'
                    elif mode=='formal_ambient':
                        changed.run_role=value['run_role']='R1'
                        del value['diagnostic_environment']; value['execution_conditions']['cuda_launch_blocking']=False
                    elif mode=='diag_actual_zero': actual='0'
                    elif mode=='diag_actual_missing': actual=None
                    elif mode=='diag_numeric': value['diagnostic_environment']['CUDA_LAUNCH_BLOCKING']=1
                    elif mode=='diag_extra_key': value['diagnostic_environment']['CUDA_VISIBLE_DEVICES']='0'
                    elif mode=='diag_condition_mismatch': value['execution_conditions']['cuda_launch_blocking']=False
                    with patch.dict(os.environ,{'CUDA_LAUNCH_BLOCKING':actual or ''}):
                        if actual is None: os.environ.pop('CUDA_LAUNCH_BLOCKING',None)
                        if mode=='diag_exact_one': self.assertEqual(validate(value,changed),value)
                        else:
                            with self.assertRaises(ValueError): validate(value,changed)

    def test_diagnostic_wrapper_never_calls_original_target_or_changes_formal_class(self):
        calls=[]
        class Original:
            def on_physics_step(self,dt): calls.append(('source_target',dt))
        runtime=SimpleNamespace(callback=lambda demo,dt,original:original(),clock=lambda:{'pre_count':1},
                                seal=lambda:calls.append(('seal',)))
        formal=build_reference_demo(Original,runtime)
        diagnostic_class=build_reference_demo(Original,runtime)
        run=run_node()
        diag=next(n for n in run.body if isinstance(n,ast.If) and ast.unparse(n.test)=='diagnostic')
        rows=[]; recorder=SimpleNamespace(result={})
        namespace=dict(diagnostic={'endpoint':'first_play'},Wrapped=diagnostic_class,runtime=runtime,
                       write=rows.append,recorder=recorder)
        execute_nodes([diag],namespace)
        diagnostic_class().on_physics_step(.01)
        self.assertEqual(calls,[('seal',)])
        self.assertEqual(rows[0]['event'],'diagnostic_first_legacy')
        self.assertEqual(recorder.result['diagnostic_endpoint_observed'],'first_play')
        formal().on_physics_step(.01)
        self.assertEqual(calls[-1],('source_target',.01))
        self.assertIsNot(diagnostic_class.on_physics_step,formal.on_physics_step)

    def test_early_native_hooks_precede_extensions_and_error_only_stream_latches(self):
        run=run_node(); text=ast.unparse(run)
        self.assertLess(text.index('log.add_logger(logger)'),text.index('extensions.set_extension_enabled_immediate'))
        self.assertLess(text.index('get_error_event_stream()'),text.index('extensions.set_extension_enabled_immediate'))
        self.assertLess(text.index('wait_stopped_readiness('),text.index('runtime.arm_play('))
        self.assertLess(text.index('runtime.arm_play('),text.index('timeline.play()'))
        error_function=next(n for n in ast.walk(run) if isinstance(n,ast.FunctionDef) and n.name=='physics_error')
        check_function=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='native_check')
        rows=[]; aborts=[]; stop_request=threading.Event()
        def abort(*args,**kwargs): aborts.append((args,kwargs)); stop_request.set()
        runtime=SimpleNamespace(clock=lambda:{'pre_count':0,'post_count':0},abort=abort,
            first_failure=None,target_gate_closed=False)
        recorder=SimpleNamespace(result={'native_errors':[]})
        namespace=dict(recording=entry.recording,time=entry.time,resources={'construction_phase':'source_create_before'},
            runtime=runtime,write=rows.append,recorder=recorder,stop_request=stop_request,
            ReferenceConfigurationError=entry.ReferenceConfigurationError,error_event_packet=entry.error_event_packet)
        execute_nodes([error_function,check_function],namespace)
        namespace['physics_error'](SimpleNamespace(type=7,payload={'error':'synthetic native event'}))
        self.assertTrue(stop_request.is_set())
        self.assertEqual(rows[0]['event'],'physx_error_event')
        self.assertEqual(aborts[0][1]['where'],'physx_error_event')
        with self.assertRaises(entry.ReferenceConfigurationError): namespace['native_check']()
        loading_loop=next(n for n in run.body if isinstance(n,ast.While) and 'loading' in ast.unparse(n.test))
        self.assertEqual(ast.unparse(loading_loop.body[0]),'native_check()')

    def test_carb_error_item_string_key_and_callback_seal_survive_optional_payload(self):
        class CarbItem:
            def __init__(self,value): self.value=value; self.keys=[]
            def __getitem__(self,key):
                if type(key) is not str: raise TypeError('Carb Item accepts only a string key')
                self.keys.append(key)
                if isinstance(self.value,BaseException): raise self.value
                return self.value
        cases=('source native message',KeyError('errorString'),TypeError('no string'),IndexError('missing'),
               AttributeError('missing'),RuntimeError('Carb field unavailable'),None)
        for value in cases:
            with self.subTest(payload=type(value).__name__):
                item=CarbItem(value)
                event=SimpleNamespace(type=2,payload=item)
                packet=entry.error_event_packet(event,'first_play',{'pre_count':1,'post_count':0})
                self.assertEqual(item.keys,['errorString'])
                self.assertEqual(packet['type'],2)
                self.assertEqual(packet['construction_phase'],'first_play')
                self.assertEqual(packet['payload_type'],'CarbItem')
                self.assertEqual(packet['error_string'],'UNKNOWN' if value is None or isinstance(value,BaseException) else str(value))
        from _cr12_carrier_reference_runtime import ReferenceRuntime
        function=next(n for n in ast.walk(run_node()) if isinstance(n,ast.FunctionDef) and n.name=='physics_error')
        for write_fails in (False,True):
            with self.subTest(write_fails=write_fails):
                rows=[]; stopped=threading.Event()
                runtime=ReferenceRuntime(case_id='R1',journal=rows.append,request_stop=lambda _:stopped.set(),identity={})
                runtime.abort('original native failure',category='REFERENCE_CONFIGURATION_NOT_ESTABLISHED',where='native_logger')
                first=copy.deepcopy(runtime.summary()['first_failure']); sealed=copy.deepcopy(runtime.sealed_probe)
                def write(packet):
                    rows.append(packet)
                    if write_fails: raise OSError('injected journal failure')
                namespace=dict(error_event_packet=entry.error_event_packet,resources={'construction_phase':'first_play'},
                               runtime=runtime,write=write)
                execute_nodes([function],namespace)
                event=SimpleNamespace(type=3,payload=CarbItem(KeyError('no errorString')))
                if write_fails:
                    with self.assertRaises(OSError): namespace['physics_error'](event)
                else: namespace['physics_error'](event)
                self.assertTrue(stopped.is_set())
                self.assertEqual(runtime.summary()['first_failure'],first)
                self.assertEqual(runtime.sealed_probe,sealed)
                self.assertTrue(any(r.get('event')=='physx_error_event' for r in rows))
                self.assertTrue(runtime.summary()['secondary_errors'])

    def test_diagnostic_witness_records_real_over_cap_events_and_keeps_formal_ports(self):
        run=run_node(); callbacks=[]; aborts=[]; counters={'started':0,'completed':0}
        def pre(dt): callbacks.append(('pre',dt)); counters['started']+=1
        def post(dt): callbacks.append(('post',dt)); counters['completed']+=1
        runtime=SimpleNamespace(on_pre=pre,on_post=post,physics_counts=lambda:dict(counters),
                                abort=lambda *a,**kw:aborts.append((a,kw)))
        witness=next(n for n in run.body if isinstance(n,ast.FunctionDef) and n.name=='diagnostic_witness')
        namespace=dict(runtime=runtime,diagnostic={'physics_cap':1})
        execute_nodes([witness],namespace)
        namespace['diagnostic_witness']('pre',.01)
        namespace['diagnostic_witness']('post',.01)
        self.assertEqual(aborts,[])
        namespace['diagnostic_witness']('pre',.01)
        namespace['diagnostic_witness']('post',.01)
        self.assertEqual(counters,{'started':2,'completed':2})
        self.assertEqual(len(callbacks),4)
        self.assertEqual(len(aborts),2)
        self.assertEqual(aborts[0][1]['category'],'BUDGET_OR_CLOSEOUT_FAILURE')
        subscription_nodes=[n for n in run.body if isinstance(n,ast.Assign) and any(
            ast.unparse(t) in ("resources['pre']","resources['post']") for t in n.targets)]
        seen=[]
        ports=SimpleNamespace(subscribe_physics_on_step_events=lambda callback,*args:seen.append((callback,args)))
        execute_nodes(subscription_nodes,dict(physx=ports,resources={},diagnostic=None,runtime=runtime))
        self.assertIs(seen[0][0],pre); self.assertIs(seen[1][0],post)
        self.assertEqual([v[1] for v in seen],[(True,0),(False,0)])

    def test_construction_marker_is_readonly_and_old_role_unchanged(self):
        rows=[]; resources={}; recorder=SimpleNamespace(result={},row=rows.append)
        settings=SimpleNamespace(get=lambda key:0)
        entry.stage_marker(recorder,resources,'old',settings)
        self.assertEqual(rows,[]); self.assertEqual(resources,{})
        recorder.result['recovery_milestone']=True
        entry.stage_marker(recorder,resources,'source_create_before',settings)
        self.assertEqual(resources['construction_phase'],'source_create_before')
        self.assertEqual(rows[0]['event'],'construction_boundary')
        self.assertIn('/physics/cudaDevice',rows[0]['settings'])
        self.assertFalse([n for n in sys.modules if n.split('.')[0] in ('omni','carb','pxr','isaacsim','isaaclab','torch')])

    def viewport_fixture(self, *, initial_updates=0, initial_time=0., initially_playing=False,
                         update_hook=None, check_hook=None, settings_changes=None, window_changes=None,
                         api_changes=None, missing_window=False, existing_window=False):
        state=dict(now=initial_time,updates=0,playing=initially_playing,checks=0,shown=False)
        rows=[]; calls=[]
        setting_values={entry.VIEWPORT_DEFER_KEY:True,
            '/exts/omni.kit.viewport.window/startup/windowName':'Viewport',
            '/exts/omni.kit.viewport.window/startup/windowNames':[],
            '/exts/omni.kit.viewport.window/startup/singleTabGroup':False,
            '/exts/omni.kit.viewport.window/windowMenu/entryCount':2}
        setting_values.update(settings_changes or {})
        api=SimpleNamespace(resolution=(1280,720),updates_enabled=True,usd_context_name='')
        vars(api).update(api_changes or {})
        window=SimpleNamespace(visible=True,width=1440.,height=900.,docked=True,viewport_api=api)
        vars(window).update(window_changes or {})
        def show(name):
            calls.append(('show',name)); state['shown']=True
        def get_window(name):
            calls.append(('get',name))
            return object() if existing_window or (state['shown'] and not missing_window) else None
        def get_viewport(**kwargs):
            calls.append(('viewport_getter',kwargs))
            return (None,None) if missing_window else (api,window)
        def update():
            state['updates']+=1; state['now']+=.1
            calls.append(('update',state['updates']))
            if update_hook: update_hook(state)
        def check():
            state['checks']+=1
            if check_hook: check_hook(state)
        recorder=SimpleNamespace(result={'stage_outer_updates':initial_updates},row=rows.append,save=lambda:None)
        ports=(SimpleNamespace(update=update),SimpleNamespace(is_playing=lambda:state['playing']),
            SimpleNamespace(get=setting_values.get),SimpleNamespace(show_window=show,get_window=get_window),
            get_viewport,recorder,check,0.)
        return ports,state,rows,calls

    def test_deferred_viewport_uses_installed_show_route_and_four_existing_stage_updates(self):
        ports,state,rows,calls=self.viewport_fixture(initial_updates=7)
        with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']):
            entry.restore_deferred_viewport(*ports)
        self.assertEqual([c for c in calls if c[0]=='show'],[('show','Viewport')])
        self.assertEqual(state['updates'],4)
        self.assertEqual(ports[5].result['stage_outer_updates'],11)
        packet=ports[5].result['viewport_restoration']
        self.assertEqual(packet['event'],'viewport_restore_observed')
        self.assertEqual(packet['resolution'],[1280,720])
        self.assertEqual(packet['usd_context_name'],'')
        self.assertEqual([c for c in calls if c[0]=='viewport_getter'],[
            ('viewport_getter',dict(usd_context_name='',window_name='Viewport',wrap_legacy=False))])
        self.assertEqual([r['event'] for r in rows],['viewport_restore_begin','viewport_restore_observed'])
        run=ast.unparse(run_node())
        self.assertLess(run.index('restore_deferred_viewport('),run.index('extensions.set_extension_enabled_immediate'))

    def test_deferred_viewport_bounds_and_latch_stop_before_more_native_work(self):
        def immediate_error(state): raise RuntimeError('synthetic native latch')
        def after_update_error(state):
            if state['updates']==1: raise RuntimeError('synthetic update native error')
        modes=[
            ('entry_native_latch',dict(check_hook=immediate_error),RuntimeError,0,False),
            ('update_cap_full',dict(initial_updates=120),entry.ReferenceBudgetError,0,False),
            ('time_cap_full',dict(initial_time=120.),entry.ReferenceBudgetError,0,False),
            ('only_one_update_left',dict(initial_updates=119),entry.ReferenceBudgetError,1,True),
            ('single_update_overrun',dict(update_hook=lambda s:s.update(now=121.)),entry.ReferenceBudgetError,1,True),
            ('already_playing',dict(initially_playing=True),entry.ReferenceConfigurationError,0,False),
            ('update_started_playing',dict(update_hook=lambda s:s.update(playing=True)),entry.ReferenceConfigurationError,1,True),
            ('native_during_update',dict(check_hook=after_update_error),RuntimeError,1,True),
        ]
        for name,changes,error,updates,shown in modes:
            with self.subTest(mode=name):
                ports,state,_,_=self.viewport_fixture(**changes)
                with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']),self.assertRaises(error):
                    entry.restore_deferred_viewport(*ports)
                self.assertEqual(state['updates'],updates)
                self.assertEqual(state['shown'],shown)
                self.assertNotIn('viewport_restoration',ports[5].result)

    def test_deferred_viewport_rejects_wrong_settings_and_bad_readback(self):
        settings=[(entry.VIEWPORT_DEFER_KEY,False),
            ('/exts/omni.kit.viewport.window/startup/windowName','Viewport2'),
            ('/exts/omni.kit.viewport.window/startup/windowNames',['alias']),
            ('/exts/omni.kit.viewport.window/startup/singleTabGroup',True),
            ('/exts/omni.kit.viewport.window/windowMenu/entryCount',1)]
        for key,value in settings:
            with self.subTest(setting=key):
                ports,state,_,_=self.viewport_fixture(settings_changes={key:value})
                with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']), \
                     self.assertRaises(entry.ReferenceConfigurationError): entry.restore_deferred_viewport(*ports)
                self.assertFalse(state['shown']); self.assertEqual(state['updates'],0)
        for name,changes in [
            ('already_created',dict(existing_window=True)),('missing_window',dict(missing_window=True)),
            ('hidden',dict(window_changes={'visible':False})),('zero_height',dict(window_changes={'height':0})),
            ('nan_width',dict(window_changes={'width':float('nan')})),
            ('updates_off',dict(api_changes={'updates_enabled':False})),
            ('foreign_context',dict(api_changes={'usd_context_name':'shadow'})),
            ('empty_resolution',dict(api_changes={'resolution':[]})),
            ('zero_resolution',dict(api_changes={'resolution':[1280,0]})),
        ]:
            with self.subTest(readback=name):
                ports,state,_,_=self.viewport_fixture(**changes)
                with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']), \
                     self.assertRaises(entry.ReferenceConfigurationError): entry.restore_deferred_viewport(*ports)
                self.assertEqual(state['updates'],0 if name=='already_created' else 4)

    def native_logger_ports(self, milestone=True):
        from _cr12_carrier_reference_runtime import ReferenceRuntime
        journal=[]; entries=[]; stopped=threading.Event()
        recorder=SimpleNamespace(result={'native_errors':[]},row=entries.append,save=lambda:None,lock=threading.RLock())
        runtime=ReferenceRuntime(case_id='R1',journal=journal.append,request_stop=lambda _:stopped.set(),identity={})
        run=run_node()
        funcs=[n for n in run.body if isinstance(n,ast.FunctionDef) and n.name in ('logger','native_check')]
        namespace=dict(carb=SimpleNamespace(logging=SimpleNamespace(LEVEL_ERROR=1)),args=SimpleNamespace(recovery_milestone=milestone),
            time=entry.time,resources={'construction_phase':'viewport_restore_before'},recorder=recorder,
            runtime=runtime,stop_request=stopped,ReferenceConfigurationError=entry.ReferenceConfigurationError)
        execute_nodes(funcs,namespace)
        return namespace,recorder,runtime,stopped,journal

    def test_graphics_error_latches_only_milestone_error_sources_and_preserves_first(self):
        sources=('carb.graphics-direct3d.plugin','carb.graphics.plugin','omni.kit.renderer.plugin')
        for source in sources:
            for mode in ('recovery_error','warning','old_profile'):
                with self.subTest(source=source,mode=mode):
                    scope,recorder,runtime,stopped,journal=self.native_logger_ports(mode!='old_profile')
                    logger=scope['logger']; check=scope['native_check']
                    logger(source,0 if mode=='warning' else 1,'native.cpp',15,'createSwapchain failed: 120x0')
                    if mode=='recovery_error':
                        row=recorder.result['native_errors'][0]
                        self.assertFalse(row['physics_relevant']); self.assertTrue(row['graphics_relevant'])
                        self.assertTrue(stopped.is_set())
                        first=copy.deepcopy(runtime.summary()['first_failure']); sealed=copy.deepcopy(runtime.sealed_probe)
                        logger(source,1,'native.cpp',16,'subsequent graphics failure')
                        self.assertEqual(runtime.summary()['first_failure'],first)
                        self.assertEqual(runtime.sealed_probe,sealed)
                        self.assertEqual(len([r for r in journal if r['event']=='probe_sealed']),1)
                        with self.assertRaises(entry.ReferenceConfigurationError): check()
                        # Independently exercise stored native-error rejection without relying on the latch.
                        stopped.clear()
                        with self.assertRaises(entry.ReferenceConfigurationError): check()
                    else:
                        self.assertFalse(stopped.is_set()); self.assertIsNone(runtime.sealed_probe)
                        check()
                        if mode=='warning': self.assertEqual(recorder.result['native_errors'],[])
                        else:
                            self.assertFalse(recorder.result['native_errors'][0]['physics_relevant'])
                            self.assertFalse(recorder.result['native_errors'][0]['graphics_relevant'])
        with self.subTest(original_physics_error=True):
            scope,recorder,runtime,stopped,_=self.native_logger_ports(False)
            scope['logger']('omni.physx.plugin',1,'native.cpp',1,'original physics error')
            self.assertTrue(stopped.is_set())
            self.assertTrue(recorder.result['native_errors'][0]['physics_relevant'])
            self.assertFalse(recorder.result['native_errors'][0]['graphics_relevant'])

    def test_graphics_error_returning_to_python_prevents_next_viewport_update(self):
        scope,recorder,runtime,stopped,_=self.native_logger_ports()
        def fail_update(state):
            scope['logger']('carb.graphics-direct3d.plugin',1,'native.cpp',15,'Invalid desc parameters.')
        ports,state,rows,calls=self.viewport_fixture(update_hook=fail_update)
        # Inject the actual production native-check callback into the production restoration helper.
        ports=list(ports); ports[-2]=scope['native_check']
        with patch.object(entry.time,'monotonic',side_effect=lambda:state['now']), \
             self.assertRaises(entry.ReferenceConfigurationError): entry.restore_deferred_viewport(*ports)
        self.assertEqual(state['updates'],1)
        self.assertEqual(ports[5].result['stage_outer_updates'],1)
        self.assertTrue(stopped.is_set()); self.assertTrue(runtime.summary()['target_gate_closed'])
        self.assertFalse([c for c in calls if c[0]=='viewport_getter'])
        self.assertNotIn('viewport_restoration',ports[5].result)


if __name__=='__main__':
    unittest.main(verbosity=2)

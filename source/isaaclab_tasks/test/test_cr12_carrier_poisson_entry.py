"""Actual Poisson entry gates with CPU-only injected ports; no native imports."""
from __future__ import annotations

import ast
import copy
import hashlib
import inspect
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
import _cr12_carrier_reference_runtime as runtime_module
from _cr12_policy_startup_recovery import recovery_manifest


class PoissonEntryTests(unittest.TestCase):
    def temporary(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)

    def arguments(self, root):
        task = root/'task'
        attempt = task/'attempt_01'
        private = attempt/'private_config/user.config.json'
        private.parent.mkdir(parents=True)
        private.write_text('{}', encoding='utf-8')
        preflight = attempt/'preflight.json'
        preflight.write_text('{}', encoding='utf-8')
        return task, SimpleNamespace(case_id='R1', device='cpu', headless=False,
            enable_cameras=True, livestream=0, xr=False, distributed=False,
            output_dir=attempt, preflight=preflight, mobile_startup_diagnostics=True,
            kit_args=' '.join(['--/app/userConfigPath='+private.as_posix(),
                               *recovery_manifest()['kit_tokens']]))

    def test_source_settings_are_written_and_read_back_with_exact_types(self):
        source = SimpleNamespace(kit_settings={'/physics/minFrameRate':60,
            '/physics/updateToUsd':True, '/physics/updateVelocitiesToUsd':False})
        data = {'/physics/minFrameRate':30}
        calls = []
        def setter(key, value):
            calls.append((key, value))
            data[key] = value
        settings = SimpleNamespace(get=data.get, set=setter)
        observed = entry.apply_source_settings(source, settings)
        self.assertEqual(calls, list(source.kit_settings.items()))
        self.assertEqual(observed['/physics/minFrameRate'], dict(before=30, requested=60, observed=60))
        for bad in (59, '60', True):
            with self.subTest(readback=bad):
                broken = SimpleNamespace(get=lambda key:bad, set=lambda key,value:None)
                with self.assertRaises(entry.ReferenceConfigurationError):
                    entry.apply_source_settings(SimpleNamespace(kit_settings={'rate':60}), broken)

    def test_arguments_require_prepared_private_gui_cpu_reference_case(self):
        task, good = self.arguments(self.temporary())
        clean = dict(HEADLESS='0', LIVESTREAM='0', XR='0', ENABLE_CAMERAS='1')
        with patch.object(entry, 'OUTPUT', task), patch.dict(os.environ, clean):
            entry.validate_arguments(copy.deepcopy(good))
            for name, value in (('case_id','C'), ('device','cuda:0'), ('headless',True),
                ('enable_cameras',False), ('livestream',1), ('xr',True), ('distributed',True),
                ('mobile_startup_diagnostics',False), ('preflight',Path(__file__)),
                ('kit_args',good.kit_args+' '+good.kit_args.split()[0])):
                with self.subTest(argument=name):
                    bad=copy.deepcopy(good); setattr(bad,name,value)
                    with self.assertRaises(ValueError): entry.validate_arguments(bad)
            with self.subTest(environment_override=True), patch.dict(os.environ, {'HEADLESS':'1'}):
                with self.assertRaises(ValueError): entry.validate_arguments(copy.deepcopy(good))

    def test_frozen_hashes_case_contract_tokens_and_d1_evidence(self):
        root=self.temporary()
        _, args=self.arguments(root)
        # These are isolated byte fixtures, not a real preflight or App attempt.
        required = ['scripts/environments/'+name for name in (
            'run_cr12_carrier_poisson_reference.py','_cr12_carrier_reference_runtime.py',
            'supervise_cr12_carrier_poisson_reference.py','run_cr12_carrier_target_capability_probe.py',
            '_cr12_mobile_startup_diagnostics.py','_cr12_policy_startup_recovery.py','_windows_runtime_startup.py')]
        direct={}
        for name in required:
            path=root/name; path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('isolated source hash fixture: '+name,encoding='utf-8')
            direct[name]=hashlib.sha256(path.read_bytes()).hexdigest()
        install_root=root/'installed'
        installed=install_root/'source.py'
        installed_files=[installed,
            install_root/'extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py',
            install_root/'extsPhysics/omni.physx.demos/omni/physxdemos/__init__.py',
            install_root/'extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda']
        for path in installed_files:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('source fixture '+path.name,encoding='utf-8')
        cpu=root/'cpu.json'; cpu.write_text('{"fixture":true}',encoding='utf-8')
        frozen=dict(candidate=entry.CANDIDATE, case_id='R1', cpu_checks_passed=True,
            limits=copy.deepcopy(entry.LIMITS),comparison=copy.deepcopy(entry.COMPARISON),
            direct_input_sha256=direct,
            installed_source_sha256={p.as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in installed_files},
            cpu_evidence_sha256={cpu.as_posix():hashlib.sha256(cpu.read_bytes()).hexdigest()},
            startup_recovery=recovery_manifest())
        def save(value): args.preflight.write_text(json.dumps(value),encoding='utf-8')
        with patch.object(entry,'ROOT',root), patch.object(entry,'POISSON',installed), patch.object(entry,'I',install_root):
            save(frozen)
            self.assertEqual(entry.validate_frozen(args),frozen)
            for mode in ('case','cpu','limits','comparison','missing_dependency','hash_drift','missing_d1','tokens',
                         'missing_original_source','empty_cpu_evidence'):
                with self.subTest(frozen_failure=mode):
                    value=copy.deepcopy(frozen); changed_args=copy.deepcopy(args)
                    if mode=='case': value['case_id']='D1'
                    elif mode=='cpu': value['cpu_checks_passed']=False
                    elif mode=='limits': value['limits']['target_calls']=4
                    elif mode=='comparison': value['comparison']['clock_abs_s']=1e-5
                    elif mode=='missing_dependency': value['direct_input_sha256'].pop(required[1])
                    elif mode=='hash_drift': value['direct_input_sha256'][required[0]]='0'*64
                    elif mode=='missing_d1': value['case_id']=changed_args.case_id='D1'
                    elif mode=='missing_original_source': value['installed_source_sha256'].pop(installed.as_posix())
                    elif mode=='empty_cpu_evidence': value['cpu_evidence_sha256']={}
                    else: changed_args.kit_args += ' '+recovery_manifest()['kit_tokens'][0]
                    save(value)
                    with self.assertRaises(ValueError): entry.validate_frozen(changed_args)

    def test_semantic_comparison_uses_frozen_tolerance_and_keeps_types(self):
        expected=dict(scene={'gpu':True,'rate':60},parameters=[[1.,2.],[3.]])
        actual=copy.deepcopy(expected); actual['parameters'][0][0]+=5e-7
        entry.check_semantic_match(expected,actual)
        for mode in ('missing','extra','bool','shape','nonfinite','beyond_tolerance'):
            with self.subTest(semantic_failure=mode):
                bad=copy.deepcopy(expected)
                if mode=='missing': del bad['scene']['rate']
                elif mode=='extra': bad['scene']['new_setting']=False
                elif mode=='bool': bad['scene']['gpu']=1
                elif mode=='shape': bad['parameters'][1].append(0.)
                elif mode=='nonfinite': bad['parameters'][0][0]=float('nan')
                else: bad['parameters'][0][0]+=.01
                with self.assertRaises(entry.ReferenceConfigurationError):
                    entry.check_semantic_match(expected,bad)

    def test_loader_preserves_original_file_and_uses_real_frontend_names(self):
        events=[]
        source_class=type('SourceClass',(),{})
        module=SimpleNamespace(DeformableBodyPoissonDemo=source_class)
        loader=SimpleNamespace(exec_module=lambda value:events.append(('exec',value)))
        spec=SimpleNamespace(name='_cr12_installed_poisson_source',loader=loader)
        def make_spec(name,path):
            events.append(('spec',name,path)); return spec
        with patch.object(entry.importlib.util,'spec_from_file_location',side_effect=make_spec), \
             patch.object(entry.importlib.util,'module_from_spec',return_value=module), patch.dict(sys.modules):
            self.assertIs(entry.load_source_class(),source_class)
        self.assertEqual(events,[('spec',spec.name,entry.POISSON),('exec',module)])
        base=entry.I/'extsPhysics/omni.physics.tensors/omni/physics/tensors/impl'
        for filename,name in (('frontend_np.py','FrontendNumpy'),('frontend_torch.py','FrontendTorch')):
            with self.subTest(installed_frontend=name):
                tree=ast.parse((base/filename).read_text(encoding='utf-8-sig'))
                self.assertIn(name,[node.name for node in tree.body if isinstance(node,ast.ClassDef)])
        usd_stub=entry.I/'extscache/omni.usd-1.12.4+d02c707b.wx64.r.cp310/omni/usd/_usd.pyi'
        tree=ast.parse(usd_stub.read_text(encoding='utf-8-sig'))
        stage_id=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef)
                      and node.name=='get_stage_id')
        self.assertEqual(ast.unparse(stage_id.returns),'int')
        self.assertEqual([arg.arg for arg in stage_id.args.args],['self'])

    def test_actual_entry_core_call_signatures_and_no_alternate_physics(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8-sig'))
        calls=[node for node in ast.walk(tree) if isinstance(node,ast.Call)]
        plays=[node for node in calls if ast.unparse(node.func)=='timeline.play']
        self.assertEqual(len(plays),1)
        started=[node for node in calls if ast.unparse(node.func)=='recorder.emit' and node.args
                 and isinstance(node.args[0],ast.Constant) and node.args[0].value=='process_started']
        self.assertEqual(len(started),1)
        markers=[]
        exec(compile(ast.fix_missing_locations(ast.Module(body=[ast.Expr(value=copy.deepcopy(started[0]))],
                    type_ignores=[])),entry.__file__,'exec'),
             dict(recorder=SimpleNamespace(emit=lambda *a,**kw:markers.append((a,kw))),case_id='R1'))
        self.assertEqual(markers,[(('process_started',),{'case_id':'R1'})])
        for method in ('arm_play','abort'):
            selected=[node for node in calls if ast.unparse(node.func)=='runtime.'+method]
            self.assertTrue(selected)
            for node in selected:
                with self.subTest(actual_core_call=method,line=node.lineno):
                    inspect.signature(getattr(runtime_module.ReferenceRuntime,method)).bind(
                        object(),*[object() for _ in node.args],**{kw.arg:object() for kw in node.keywords})
        forbidden={'simulate','fetch_results','render','reset','initialize_kinematic_bodies'}
        self.assertFalse([ast.unparse(node.func) for node in calls
            if isinstance(node.func,ast.Attribute) and node.func.attr in forbidden])
        imports=[node for node in ast.walk(tree) if isinstance(node,ast.ImportFrom)]
        self.assertEqual([node.module for node in imports if (node.module or '').startswith('isaaclab')],['isaaclab.app'])
        run=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='run_reference')
        text=ast.unparse(run)
        self.assertIn('demo.on_startup()',text)
        self.assertIn('demos.Manager.open_new_stage(demo, stage_opened)',text)
        self.assertIn('stage.SetTimeCodesPerSecond(60)',text)
        self.assertIn('demo.create(stage)',text)
        self.assertIn('apply_source_settings(demo, settings)',text)
        self.assertIn('demo.update(',text)
        self.assertNotIn('execute_scene(',text)
        wrapped=[node for node in ast.walk(run) if isinstance(node,ast.Call)
                 and ast.unparse(node.func)=='build_reference_demo']
        self.assertEqual(len(wrapped),1)
        self.assertIn('is_stopped_event',[kw.arg for kw in wrapped[0].keywords])
        # Execute only the actual nested journal adapter with injected CPU ports.
        writer=next(node for node in run.body if isinstance(node,ast.FunctionDef) and node.name=='write')
        rows=[]; saved=[]
        namespace=dict(args=SimpleNamespace(case_id='D1',output_dir=Path('synthetic-output')),
            journal=SimpleNamespace(write=rows.append),atomic_json=lambda path,value:saved.append((path,value)))
        exec(compile(ast.fix_missing_locations(ast.Module(body=[copy.deepcopy(writer)],type_ignores=[])),
                     entry.__file__,'exec'),namespace)
        original={'event':'native_parameter','packet':{'values':[1.]}}
        namespace['write'](original)
        self.assertEqual(rows[-1]['case_id'],'D1')
        self.assertNotIn('case_id',original)
        namespace['write']({'event':'probe_sealed','probe':{'case_id':'D1','status':'SYNTHETIC'}})
        self.assertEqual(saved[-1][1],{'case_id':'D1','status':'SYNTHETIC'})
        identity_nodes=[node for node in run.body if (
            isinstance(node,ast.Assign) and any(ast.unparse(target) in
                ('stage_identity',"recorder.result['stage_identity']") for target in node.targets)) or
            (isinstance(node,ast.Expr) and isinstance(node.value,ast.Call)
             and ast.unparse(node.value.func)=='runtime.identity.update')]
        self.assertEqual(len(identity_nodes),3)
        self.assertLess(max(node.lineno for node in identity_nodes),plays[0].lineno)
        identity_namespace=dict(loading={'stage':SimpleNamespace(GetRootLayer=lambda:
            SimpleNamespace(identifier='anon:synthetic-fresh-stage'))},
            omni=SimpleNamespace(usd=SimpleNamespace(get_context=lambda:
                SimpleNamespace(get_stage_id=lambda:73))),runtime=SimpleNamespace(identity={}),
            recorder=SimpleNamespace(result={}))
        exec(compile(ast.fix_missing_locations(ast.Module(body=copy.deepcopy(identity_nodes),type_ignores=[])),
                     entry.__file__,'exec'),identity_namespace)
        expected=dict(stage='anon:synthetic-fresh-stage',stage_id=73,scene='/World/physicsScene',generation=1)
        self.assertEqual(identity_namespace['runtime'].identity,expected)
        self.assertEqual(identity_namespace['recorder'].result['stage_identity'],expected)
        self.assertFalse([name for name in sys.modules if name.split('.')[0] in
                          {'omni','carb','pxr','isaacsim','isaaclab','torch'}])

    def test_play_update_overrun_with_stop_request_still_aborts_budget(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8-sig'))
        run=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='run_reference')
        index=next(i for i,node in enumerate(run.body) if isinstance(node,ast.While)
                   and ast.unparse(node.test)=='not stop_request.is_set()')
        # Execute the production start-clock, loop, elapsed write and final guard only.
        nodes=run.body[index-1:index+3]
        self.assertEqual(ast.unparse(nodes[0]),'started = time.monotonic()')
        self.assertEqual(ast.unparse(nodes[2].targets[0]),"recorder.result['playing_elapsed_s']")
        self.assertIsInstance(nodes[3],ast.If)
        now=[100.]; updates=[]; aborts=[]; stop_request=threading.Event()
        def update():
            updates.append('update'); now[0]+=31.; stop_request.set()
        recorder=SimpleNamespace(result={'playing_outer_updates':0})
        namespace=dict(time=SimpleNamespace(monotonic=lambda:now[0]),stop_request=stop_request,
            app=SimpleNamespace(update=update),recorder=recorder,LIMITS=entry.LIMITS,
            runtime=SimpleNamespace(abort=lambda *a,**kw:aborts.append((a,kw))))
        exec(compile(ast.fix_missing_locations(ast.Module(body=copy.deepcopy(nodes),type_ignores=[])),
                     entry.__file__,'exec'),namespace)
        self.assertEqual(updates,['update'])
        self.assertTrue(stop_request.is_set())
        self.assertEqual(recorder.result,{'playing_outer_updates':1,'playing_elapsed_s':31.})
        self.assertEqual(aborts,[(('PLAY update returned after the wall-clock limit',),
                                 {'category':'BUDGET_OR_CLOSEOUT_FAILURE'})])
        stage=next(node for node in run.body if isinstance(node,ast.Assign) and any(
            ast.unparse(target)=="recorder.result['stage_elapsed_s']" for target in node.targets))
        self.assertEqual(ast.unparse(stage.value),'time.monotonic() - stage_started')
        stage_guard=next(node for node in run.body if isinstance(node,ast.If)
            and ast.unparse(node.test)=="recorder.result['stage_elapsed_s'] > LIMITS['stage_s']")
        self.assertTrue(any(isinstance(node,ast.Raise) and isinstance(node.exc,ast.Call)
            and ast.unparse(node.exc.func)=='ReferenceBudgetError' for node in ast.walk(stage_guard)))
        play=next(node for node in ast.walk(run) if isinstance(node,ast.Call)
                  and ast.unparse(node.func)=='timeline.play')
        self.assertLess(stage.lineno,stage_guard.lineno)
        self.assertLess(stage_guard.lineno,play.lineno)

    def test_close_seals_before_native_shutdown_without_inventing_return(self):
        output=self.temporary(); rows=[]; events=[]
        sealed=dict(status='REFERENCE_TARGET_POSE_RESPONSE_OBSERVED',clock={'post_count':6},
                    stopped_event_observed=True,probe_evidence_complete=True)
        runtime=SimpleNamespace(sealed_probe=copy.deepcopy(sealed),summary=lambda:copy.deepcopy(sealed),
            target_attempts=3,source_calls={'create':1,'tensor_start':1},simulation_view_creations=1,
            native=object(),sim_view=object())
        result=dict(classification=sealed['status'],secondary_failures=[],closing_outer_updates=0,
                    app_close_returned='NOT_OBSERVED',post_close_clock_evidence='UNKNOWN',
                    simulation_stopped_event_observed=False)
        recorder=SimpleNamespace(output=output,result=result,save=lambda:events.append('save'),
            emit=lambda event,**kw:events.append(event),row=rows.append)
        stopped=threading.Event()
        def stop():
            events.append('timeline.stop'); stopped.set()
            result['simulation_stopped_event_observed']=True
        def close():
            self.assertEqual(json.loads((output/'probe_result.json').read_text(encoding='utf-8')),sealed)
            self.assertTrue(result['simulation_stop_returned'])
            self.assertIsNone(runtime.native)
            self.assertIsNone(runtime.sim_view)
            self.assertIs(resources['pre'],pre_subscription)
            self.assertIs(resources['post'],post_subscription)
            events.append('app.close'); raise SystemExit(0)  # Explicit close-not-returned fault injection.
        pre_subscription,post_subscription=object(),object()
        resources=dict(runtime=runtime,timeline=SimpleNamespace(stop=stop),played=True,stopped=stopped,
                       pre=pre_subscription,post=post_subscription,
                       demo=SimpleNamespace(on_shutdown=lambda:events.append('source.on_shutdown')))
        app=SimpleNamespace(close=close,update=lambda:self.fail('STOPPED was already observed'))
        with self.assertRaises(SystemExit):
            entry.close_reference(recorder,resources,app,lambda *args:None)
        self.assertLess(events.index('timeline.stop'),events.index('app.close'))
        self.assertLess(events.index('timeline.stop'),events.index('source.on_shutdown'))
        self.assertLess(events.index('source.on_shutdown'),events.index('app.close'))
        self.assertTrue(result['app_close_started'])
        self.assertEqual(result['app_close_returned'],'NOT_OBSERVED')
        self.assertEqual(result['post_close_clock_evidence'],'UNKNOWN')
        self.assertEqual(result['sealed_probe'],sealed)


if __name__=='__main__':
    unittest.main(verbosity=2)

"""Mounted entry ports and explicit contract selection; no App construction."""
import ast
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import patch

from test_cr12_carrier_transfer_entry import CarrierTransferEntryTests,ROOT
import run_cr12_mounted_transfer as entry
import _cr12_mounted_transfer_contract as contract


class MountedTransferEntryTests(unittest.TestCase):
    def setUp(self):
        CarrierTransferEntryTests.setUpClass()
        self.helper=CarrierTransferEntryTests()

    def fixture(self,root):
        args,frozen=self.helper.arguments(root)
        args.case_id=args.run_role=contract.CASE
        frozen.update(case_id=contract.CASE,profile=contract.profile_manifest(),protocol=contract.protocol_manifest(),
            execution_conditions=contract.execution_conditions(),closeout_policy={'fixture':'no process operations'})
        args.preflight.write_text(json.dumps(frozen))
        values=['--output-dir',str(args.output_dir),'--case-id',contract.CASE,
                '--run-role',contract.CASE,'--preflight',str(args.preflight)]
        return args,frozen,values

    def test_explicit_mounted_args_and_early_validator_no_a_fallback(self):
        with tempfile.TemporaryDirectory(prefix='cr12_mounted_entry_') as temp,patch.dict(os.environ,{},clear=True):
            root=Path(temp).resolve();args,frozen,values=self.fixture(root);calls=[]
            def validate(value):calls.append(value);self.assertEqual(value,frozen)
            with patch.object(contract,'OUTPUT',root):
                recorder=self.helper.recorder()
                actual=entry.minimal.early_preflight(values,args.output_dir,recorder,{},candidate_contract=contract,validator=validate)
                self.assertEqual(actual,frozen);self.assertEqual(calls,[frozen])
                self.assertEqual(recorder.result['candidate'],contract.CANDIDATE)
                self.assertEqual(recorder.result['source_case_id'],contract.CASE)
                entry.minimal.validate_arguments(copy.copy(args),frozen,candidate_contract=contract)
                with self.assertRaises(ValueError):entry.minimal.validate_arguments(copy.copy(args),frozen)
                for field,value in (('case_id','MINIMAL_RIGID'),('run_role','R1'),('device','cuda:0'),('headless',True)):
                    with self.subTest(field=field):
                        changed=copy.copy(args);setattr(changed,field,value)
                        with self.assertRaises(ValueError):entry.minimal.validate_arguments(changed,frozen,candidate_contract=contract)
                for key in contract.DIAGNOSTIC_ENV_KEYS:
                    with self.subTest(env=key),patch.dict(os.environ,{key:'1'}):
                        with self.assertRaises(ValueError):entry.minimal.early_preflight(values,args.output_dir,self.helper.recorder(),{},candidate_contract=contract,validator=validate)

    def test_source_class_calls_original_base_one_numpy_view_and_guarded_runtime_target(self):
        calls=[];context={'author':'explicit fake only'};sim=SimpleNamespace(create_rigid_body_view=lambda path:calls.append(('rigid',path)) or 'view')
        api=SimpleNamespace(create_simulation_view=lambda frontend:calls.append(('simulation',frontend)) or sim)
        runtime=SimpleNamespace(perform_target=lambda:calls.append('runtime_target'))
        fake=ModuleType('_cr12_mounted_transfer_scene')
        fake.author_mounted_scene=lambda stage:calls.append(('author',stage)) or context
        class Base:
            def __init__(self,**kwargs):calls.append(('base_init',kwargs))
            def on_shutdown(self):calls.append(('base_shutdown',self.sim,self._movingRB))
        with patch.dict(sys.modules,{fake.__name__:fake}),patch.object(entry.minimal,'make_source_class',return_value=SimpleNamespace(kit_settings={'frozen':120})):
            cls=entry.make_source_class(Base,runtime);demo=cls();demo.create('stage');demo.on_tensor_start(api)
            self.assertIs(demo.context,context);self.assertIs(demo.sim,sim);self.assertEqual(demo._movingRB,'view')
            self.assertEqual(calls,[('base_init',{'enable_tensor_api':True,'enable_fabric':True}),('author','stage'),('simulation','numpy'),('rigid',contract.BODY_PATH)])
            demo.on_physics_step(contract.H);self.assertEqual(calls[-1],'runtime_target')
            demo.on_shutdown();self.assertEqual(calls[-1],('base_shutdown',None,None))

    def test_actual_run_mounted_wires_runtime_adapter_and_current_geometry_context(self):
        calls={};scene=ModuleType('_cr12_mounted_transfer_scene')
        runtime_module=ModuleType('_cr12_mounted_transfer_runtime');adapter_module=ModuleType('_cr12_mounted_numpy_adapter')
        context=dict(info={'bodies':{'agv':{'diagonalInertia':[1,2,3]}}},expected={'bodies':{'agv':'expected'}},
            model=object(),configuration=object(),selected_pd={'selection':'bound'},ground_path='/World/Ground/CollisionPlane')
        resources={'demo':SimpleNamespace(context=context)}
        def geometry(ctx,sample):calls['geometry']=(ctx,sample);return {'status':'PASS','fixture':True}
        scene.validate_current_geometry=geometry
        class Runtime:
            def __init__(self,**kwargs):
                calls['runtime_kwargs']=kwargs;self.sim_view=object();self.native=object()
                self.native_clock=lambda:None;self._guard=lambda:None;self.emit=lambda row:None;self.submit=lambda *a:None
        runtime_module.MountedTransferRuntime=Runtime
        def adapter(*args,**kwargs):calls['adapter']=(args,kwargs);return 'fake adapter'
        adapter_module.MountedNumpyAdapter=adapter
        def candidate(*args,**kwargs):
            calls['candidate']=kwargs
            self.assertIs(kwargs['candidate_contract'],contract);self.assertIs(kwargs['candidate_scene'],scene)
            self.assertIs(kwargs['source_class_factory'],entry.make_source_class)
            runtime=kwargs['runtime_class'](execution_case=contract.CASE,run_role=contract.CASE,journal='fake journal')
            calls['runtime']=runtime
            self.assertEqual(calls['runtime_kwargs']['backend_factory'](runtime),'fake adapter')
            self.assertEqual(calls['runtime_kwargs']['geometry_check']('current sample')['status'],'PASS')
        with patch.dict(sys.modules,{m.__name__:m for m in (scene,runtime_module,adapter_module)}),patch.object(entry.minimal,'run_candidate',side_effect=candidate):
            entry.run_mounted('args','frozen','recorder','fake app',resources)
        runtime=calls['runtime'];args,kwargs=calls['adapter']
        self.assertEqual(args,(runtime.sim_view,runtime.native))
        expected=dict(info=context['info'],model=context['model'],expected_bodies=context['expected']['bodies'],
            usd_bodies=context['info']['bodies'],configuration=context['configuration'],selected_pd=context['selected_pd'],
            ground_path=context['ground_path'],clock=runtime.native_clock,guard=runtime._guard,record=runtime.emit,
            carrier_path=contract.BODY_PATH,setter_hook=runtime.submit)
        for key,value in expected.items():
            with self.subTest(port=key):self.assertIs(kwargs[key],value) if not isinstance(value,str) else self.assertEqual(kwargs[key],value)
        self.assertEqual(set(kwargs),set(expected));self.assertEqual(calls['geometry'],(context,'current sample'))

    def test_actual_main_frozen_failure_stays_before_app_import_and_closes_once(self):
        events=[];recorder=self.helper.recorder();startup=ModuleType('_cr12_mobile_startup_diagnostics')
        startup.StartupDiagnostics=lambda path:lambda event,*args:events.append(event)
        supervisor=ModuleType('_cr12_mounted_transfer_supervision')
        def reject(value):events.append('frozen_rejected');raise ValueError('fake frozen gate rejects')
        supervisor.validate_frozen=reject
        with tempfile.TemporaryDirectory(prefix='cr12_mounted_entry_') as temp,patch.dict(os.environ,{},clear=True):
            root=Path(temp).resolve();args,frozen,values=self.fixture(root)
            with patch.object(contract,'OUTPUT',root),patch.dict(sys.modules,{startup.__name__:startup,supervisor.__name__:supervisor}),\
                    patch.object(entry.shared,'Recorder',return_value=recorder),\
                    patch.object(entry.shared,'close_reference',side_effect=lambda *a:events.append(('close',a[2]))):
                self.assertEqual(entry.main(values),1)
        self.assertNotIn('app_launcher_import_before',events);self.assertIn('frozen_rejected',events)
        self.assertEqual([v for v in events if isinstance(v,tuple)],[('close',None)])
        self.assertEqual(recorder.result['entry_exit_code'],1)
        self.assertEqual(recorder.result['failures'][0]['message'],'fake frozen gate rejects')

    def test_context_projection_executes_actual_a_or_b_assignments_without_stage_import(self):
        tree=ast.parse(Path(entry.minimal.__file__).read_text(encoding='utf-8'))
        function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run_candidate')
        nodes=[n for n in function.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('config_kwargs','config') for t in n.targets)]
        self.assertEqual(len(nodes),2)
        for mounted in (False,True):
            with self.subTest(mounted=mounted):
                calls=[];demo=SimpleNamespace(context={'info':'current'}) if mounted else SimpleNamespace()
                scene=SimpleNamespace(configuration_snapshot=lambda *a,**k:calls.append((a,k)) or {'observed':'actual'})
                scope=dict(demo=demo,scene=scene,loading={'stage':'current stage'},settings='settings',physx='physx',extensions='extensions',contract=contract)
                exec(compile(ast.Module(body=nodes,type_ignores=[]),str(entry.minimal.__file__),'exec'),scope)
                self.assertEqual(calls[0][1],{'context':demo.context} if mounted else {})
                self.assertEqual(scope['config'],{'observed':'actual'})

    def test_main_uses_fast_shutdown_and_close_finally_with_limited_qualifications(self):
        tree=ast.parse(Path(entry.__file__).read_text(encoding='utf-8'))
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        launch=next(n for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='AppLauncher')
        self.assertEqual({k.arg:ast.literal_eval(k.value) for k in launch.keywords},{'fast_shutdown':True})
        outer=next(n for n in main.body if isinstance(n,ast.Try))
        calls=[n for n in ast.walk(ast.Module(body=outer.finalbody,type_ignores=[])) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        self.assertEqual(sum(n.func.attr=='close_reference' for n in calls),1)
        updates=[n for n in ast.walk(main) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='update']
        flags={k.arg:ast.literal_eval(k.value) for call in updates for k in call.keywords if k.arg in ('mechanism_qualification','parking_qualification','cr12_full_transport_qualified','strong_propagation')}
        self.assertEqual(flags,dict(mechanism_qualification=False,parking_qualification=False,cr12_full_transport_qualified=False,strong_propagation='NOT_ESTABLISHED'))

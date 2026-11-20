"""N26 real USD authoring and original supervisor tail, without any Native App."""
import ast,copy,inspect,json,sys,tempfile,unittest,os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
R=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(R/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_isolated_drive_probe as c
import run_cr12_isolated_drive_probe as entry
import supervise_cr12_isolated_drive_probe as supervisor
import _cr12_isolated_drive_supervision as review
import test_cr12_isolated_drive_probe as base

class ZeroGravityTests(unittest.TestCase):
    def test_real_usd_only_gravity_magnitude_changes(self):
        # Core USD only, with the installed DLL search path; no Kit/App import.
        usd=next((Path(sys.prefix)/'Lib/site-packages/isaacsim/extscache').glob('omni.usd.libs-*'))
        sys.path.insert(0,str(usd));dll=os.add_dll_directory(str(usd/'bin'))
        from pxr import Usd
        import _cr12_mounted_transfer_scene as scene
        observations=[]
        for mode in (c.BASELINE,c.ZERO_GRAVITY):
            stage=Usd.Stage.CreateInMemory();scene.author_mounted_world(stage)
            entry.apply_scene_condition(stage,c.select_contract(mode))
            context=scene.author_mounted_instance(stage,initial_position=(-4.72893981915084,-.08516060375725922,.053))
            raw=scene.geometry_snapshot(stage,context['info'])
            evidence=entry.scene_condition_evidence(stage,context)
            self.assertEqual(evidence['physics_scenes'],[c.SCENE_PATH])
            self.assertEqual(evidence['carrier_simulation_owner'],[c.SCENE_PATH])
            self.assertEqual(evidence['gravity_direction'],[0.,0.,-1.])
            self.assertEqual(set(evidence['disable_gravity'].values()),{False})
            self.assertEqual(scene.validate_mounted_geometry(raw)['status'],'PASS')
            observations.append(raw)
        before,after=observations
        self.assertEqual(before['objects'][c.SCENE_PATH]['attributes']['physics:gravityMagnitude'],9.8100004196167)
        self.assertEqual(after['objects'][c.SCENE_PATH]['attributes']['physics:gravityMagnitude'],0.)
        before['objects'][c.SCENE_PATH]['attributes']['physics:gravityMagnitude']=0.
        self.assertEqual(before,after)
        self.assertEqual(c.scene_contract()['gravity'],9.8100004196167)
        self.assertEqual(c.select_contract().CANDIDATE,c.CANDIDATE)
    def test_zero_runtime_reuses_owner_sequence_and_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            selected=c.select_contract(c.ZERO_GRAVITY)
            f=base.Fixture(Path(tmp)/'diag.jsonl')
            # Select the same contract port used by the actual entry factory.
            f.runtime.contract=selected;f.runtime.diagnostic.selected=selected
            for _ in range(4):f.step()
            self.assertIsNone(f.runtime.first_failure)
            self.assertEqual(f.runtime.controller.generation,4)
            self.assertEqual(f.ports.sim.sync_calls,4)
            self.assertEqual(f.runtime.summary()['profile'],c.ZERO_CANDIDATE)
            self.assertFalse(f.runtime.summary()['MRTA'])
            f.runtime.diagnostic.close(f.runtime)
            self.assertTrue(f.runtime.diagnostic.summary()['closed'])
            self.assertTrue(all(r['profile']==c.ZERO_CANDIDATE for r in f.rows if r['event']=='isolated_boundary'))
    def test_real_supervisor_result_and_completed_ledger_tail(self):
        # Compile unchanged actual consumer statements. No process/Kit code is
        # in this function: starts at the final supervisor exit-code assignment.
        with tempfile.TemporaryDirectory() as tmp:
            group=Path(tmp);s=supervisor.configure(group,c.ZERO_GRAVITY)
            attempt=group/'attempt_01';attempt.mkdir();(group/'repro').mkdir()
            (attempt/'preflight.json').write_text('{}',encoding='utf-8')
            common=dict(attempt_index=1,case_id=c.CASE,run_role=c.CASE,preflight_sha256=s.owned.sha(attempt/'preflight.json'))
            s.append_ledger(dict(common,event='reserved',recovery_kind='fixture'))
            s.append_ledger(dict(common,event='process_created',pid=123,app_budget_consumed=1))
            result=dict(s.transfer_helpers().outcome({},dict(advance_allowed=True)),passed=True,process_created=True,
                advance_allowed=True,qualified_case=False,elapsed_seconds=1.,cumulative_tree_s=1.,remaining_app_slots=0,
                case_id=c.CASE,classification=c.PASS,entry_classification=c.PASS,total_physics=722,
                process_exit_pass=True,candidate_stop_required=True,forced_termination_any=False)
            tree=ast.parse(inspect.getsource(s._supervise));fn=tree.body[0]
            start=next(i for i,n in enumerate(fn.body) if isinstance(n,ast.Assign) and
                any(isinstance(t,ast.Subscript) and isinstance(t.value,ast.Name) and t.value.id=='result' and
                    isinstance(t.slice,ast.Constant) and t.slice.value=='supervisor_exit_code' for t in n.targets))
            fn.body=fn.body[start:];fn.name='actual_completion_tail'
            fn.args=ast.arguments(posonlyargs=[],args=[ast.arg(arg=n) for n in ('result','attempt','ledger_common')],
                kwonlyargs=[],kw_defaults=[],defaults=[])
            env=dict(vars(s),persistence=None);exec(compile(ast.fix_missing_locations(tree),s.__file__,'exec'),env)
            self.assertEqual(env['actual_completion_tail'](result,attempt,common),0)
            saved=json.loads((attempt/'supervisor_result.json').read_text())
            self.assertIs(saved['init_qualification'],False)
            self.assertIs(saved['target_pose_protocol_qualification'],False)
            self.assertEqual(s.read_ledger()[1]['events'],['reserved','process_created','completed'])
            self.assertEqual(s.read_ledger()[1]['supervisor_exit_code'],0)
    def test_selector_reaches_entry_and_frozen_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'attempt_01';output.mkdir()
            with patch.object(entry.mounted,'main',return_value=0) as main:
                self.assertEqual(entry.main(['--output-dir',str(output),'--experiment',c.ZERO_GRAVITY]),0)
                selected=main.call_args.kwargs['candidate_contract']
                self.assertEqual(selected.CANDIDATE,c.ZERO_CANDIDATE)
                self.assertEqual(selected.scene_contract()['gravity'],0.)
                self.assertNotIn('--experiment',main.call_args.args[0])
            with patch.object(entry.mounted,'main',return_value=0) as main:
                entry.main(['--output-dir',str(output)])
                self.assertEqual(main.call_args.kwargs['candidate_contract'].scene_contract()['gravity'],9.8100004196167)
            s=supervisor.configure(Path(tmp),c.ZERO_GRAVITY)
            frozen=dict(startup_recovery=dict(kit_tokens=[]),execution_conditions={},case_id=c.CASE,run_role=c.CASE,candidate=c.ZERO_CANDIDATE)
            command=s.build_command(output,frozen)
            self.assertEqual(command[-2:],['--experiment',c.ZERO_GRAVITY])
            with self.assertRaises(AssertionError):review.validate_frozen(dict(experiment=c.ZERO_GRAVITY),experiment=c.BASELINE)

if __name__=='__main__':unittest.main()

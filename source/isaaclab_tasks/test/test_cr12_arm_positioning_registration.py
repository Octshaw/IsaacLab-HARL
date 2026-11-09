"""CPU-only checks of the real private entry/owned-loop registration."""
from __future__ import annotations
import importlib.abc
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
class NativeBarrier(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'omni','carb','isaacsim','isaaclab','torch','pxr','warp','cuda','cupy','usdrt'}:
            raise ImportError('CPU registration forbids '+fullname)
sys.meta_path.insert(0,NativeBarrier())

import _cr12_arm_positioning_profile as profile
import _cr12_sleep_off_intervention_profile as prior
import _cr12_task_station_planar_contract as base
import _cr12_arm_positioning_runtime as arm_runtime
import _cr12_task_station_planar_runtime as prior_runtime
import _cr12_arm_positioning_adapter as arm_adapter
import _cr12_task_station_planar_adapter as prior_adapter
import _cr12_arm_positioning_supervision as reviewer
import _cr12_mounted_transfer_scene as scene
import run_cr12_arm_positioning as entry
import run_cr12_task_station_planar_motion as planar_entry
import run_cr12_mounted_transfer as mounted_entry
import supervise_cr12_arm_positioning as supervisor_entry
import supervise_cr12_carrier_poisson_reference as shared


class ArmPositioningRegistrationTests(unittest.TestCase):
    def test_explicit_profile_and_nested_budgets_leave_prior_defaults(self):
        old_manifest=prior.profile_manifest()
        self.assertFalse(getattr(prior,'ARM_POSITIONING',False))
        self.assertFalse(getattr(base,'ARM_POSITIONING',False))
        self.assertTrue(profile.ARM_POSITIONING)
        self.assertTrue(profile.SLEEP_OFF_INTERVENTION)
        self.assertFalse(profile.ROOT_LINK_SLEEP_STATE or profile.ROOT_BODY_TWIST_REREAD)
        self.assertEqual((profile.N,profile.TARGET_COUNT,profile.PREFIX_MEASUREMENT_COUNT,
            profile.ARM_COMMAND_LIMIT,profile.MEASUREMENT_COUNT,profile.SOURCE_LIMIT,
            profile.TOTAL_PHYSICS_LIMIT),(900,903,1023,960,1983,1987,1991))
        expected=dict(apps=2,cumulative_tree_s=2400,owned_tree_s=1200,playing_s=720,
            measurement_intervals=1983,total_physics=1991,source_acquisition=1987,
            joint_position_setters=960,joint_velocity_setters=960,
            joint_target_getters_each=2947,controller_commits=960)
        for key,value in expected.items():
            with self.subTest(limit=key):self.assertEqual(profile.limits()[key],value)
        manifest=profile.profile_manifest();protocol=manifest['protocol']
        self.assertEqual((protocol['measurement_interval_limit'],protocol['callback_limit'],
            protocol['total_physics_limit']),(1983,1987,1991))
        self.assertEqual(manifest['backend']['sample_limit'],1987)
        self.assertEqual(manifest['joint_target_writes'],1920)
        self.assertEqual(manifest['backend']['joint_target_setters_each'],960)
        self.assertEqual(manifest['strongest_pass'],profile.PASS)
        self.assertEqual(profile.PREFIX_CONTRACT.MEASUREMENT_COUNT,1023)
        self.assertEqual(profile.PREFIX_CONTRACT.SOURCE_LIMIT,1027)
        self.assertEqual((prior.MEASUREMENT_COUNT,prior.SOURCE_LIMIT,prior.TOTAL_PHYSICS_LIMIT),(1023,1027,1031))
        self.assertEqual(prior.profile_manifest(),old_manifest)

    def test_owned_registration_is_bounded_and_dispatches_new_reviewer(self):
        try:
            self.assertIs(supervisor_entry.configure(),shared)
            self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(2,2400))
            self.assertEqual((shared.CANDIDATE,shared.OUTPUT),(profile.CANDIDATE,profile.OUTPUT))
            self.assertIs(shared.transfer_helpers(),reviewer)
            self.assertEqual(shared.role_limits(dict(run_role=profile.CASE)),
                dict(constructor_s=180,owned_tree_s=1200,closing_s=60))
            self.assertEqual(shared.attempt_path(2),profile.OUTPUT/'attempt_02')
            with self.assertRaises(ValueError):shared.attempt_path(3)
        finally:shared.configure_sleep_off_intervention()
        self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(2,1800))
        self.assertEqual(shared.LIMITS['owned_tree_s'],900)

    def test_required_sources_are_real_and_include_the_actual_math_and_ports(self):
        expected={'scripts/environments/_cr12_arm_positioning_'+name+'.py'
            for name in ('profile','contract','runtime','adapter','session','supervision')}
        expected|={'scripts/environments/'+name+'.py' for name in (
            'run_cr12_arm_positioning','supervise_cr12_arm_positioning','_cr12_mounted_numpy_adapter',
            '_cr12_mounted_transfer_scene','run_cr12_mounted_transfer','run_cr12_task_station_planar_motion')}
        self.assertTrue(expected<=reviewer.REQUIRED)
        self.assertIn('source/isaaclab_tasks/test/test_cr12_arm_positioning_registration.py',reviewer.NEW_CPU_SOURCES)
        for relative in expected:
            with self.subTest(source=relative):self.assertTrue((ROOT/relative).is_file())
        self.assertEqual(set(reviewer.DESIGN_FILES),{'terminal_cache.json','terminal_analysis.json',
            'ports_audit.json','adapter_cpu.json','takeover_cpu.json','positioning_budget_cpu.json'})

    def test_thin_entry_preserves_owned_main_and_compact_recorder(self):
        values=[object() for _ in range(5)];result=object()
        with patch.object(entry,'run_planar',return_value=result) as runner:
            self.assertIs(entry.run_arm_positioning(*values),result)
        runner.assert_called_once_with(*values,candidate_contract=profile)
        with patch.object(entry.mounted,'main',return_value=0) as main:
            self.assertEqual(entry.main(['CPU_UNEXECUTED']),0)
        self.assertEqual(main.call_args.args,(['CPU_UNEXECUTED'],))
        self.assertIs(main.call_args.kwargs['candidate_contract'],profile)
        self.assertIs(main.call_args.kwargs['runner'],entry.run_arm_positioning)
        self.assertIs(main.call_args.kwargs['validator'],reviewer.validate_frozen)
        self.assertEqual(main.call_args.kwargs['recorder_type'].__name__,'CompactRecorder')

    def test_planar_factory_selects_only_new_adapter_runtime_and_same_attempt(self):
        omni=ModuleType('omni');omni.__path__=[];physx=ModuleType('omni.physx');pxr=ModuleType('pxr')
        query=lambda stage,body:False;encoder=lambda path:123
        physx.get_physx_simulation_interface=lambda:SimpleNamespace(is_sleeping=query)
        omni.physx=physx;pxr.PhysicsSchemaTools=SimpleNamespace(sdfPathToInt=encoder)
        recorder=SimpleNamespace(mark=lambda *a,**kw:None,note_stop_intent=lambda *a,**kw:None)
        args=SimpleNamespace(output_dir=Path('SYNTHETIC_attempt_01'))
        prefix=lambda:{};resources=dict(journal=SimpleNamespace(snapshot_prefix=prefix))
        captured=[];prediction=object()
        def runner(*args,**kw):
            captured.append(kw)
            return kw['runtime_type'](predicted_geometry_check=prediction)
        with (patch.dict(sys.modules,{'omni':omni,'omni.physx':physx,'pxr':pxr}),
              patch.object(arm_runtime,'ArmPositioningRuntime',side_effect=lambda **kw:kw),
              patch.object(prior_runtime,'TaskStationPlanarRuntime',side_effect=lambda **kw:kw),
              patch.object(planar_entry.mounted,'run_mounted',side_effect=runner)):
            value=planar_entry.run_planar(args,{},recorder,object(),resources,candidate_contract=profile)
            self.assertIs(captured[-1]['adapter_type'],arm_adapter.ArmPositioningNumpyAdapter)
            self.assertIs(value['candidate_contract'],profile)
            self.assertIs(value['predicted_geometry_check'],prediction)
            self.assertIs(value['evidence_prefix'],prefix)
            self.assertIs(value['sleep_state_query'],query)
            self.assertIs(value['sleep_body_path_encoder'],encoder)
            self.assertEqual(value['fixture_attempt_id'],'SYNTHETIC_attempt_01')
            old=planar_entry.run_planar(args,{},recorder,object(),resources,candidate_contract=prior)
            self.assertIs(captured[-1]['adapter_type'],prior_adapter.TaskStationPlanarNumpyAdapter)
            self.assertIs(old['candidate_contract'],prior)

    def test_mounted_factory_binds_current_and_prediction_geometry_with_old_default(self):
        context={'SYNTHETIC_CURRENT_SCENE':True};resources={'demo':SimpleNamespace(context=context)}
        args=SimpleNamespace();current=object();qcommand=object();seen=[]
        def runtime_type(**kwargs):seen.append(kwargs);return kwargs
        def candidate(*args,**kwargs):return kwargs['runtime_class'](cpu_only=True)
        with (patch.object(mounted_entry.minimal,'run_candidate',side_effect=candidate),
              patch.object(scene,'validate_current_geometry',return_value={'status':'PASS'}) as actual,
              patch.object(scene,'validate_positioning_prediction',return_value={'status':'PASS'}) as predicted):
            mounted_entry.run_mounted(args,{},object(),object(),resources,candidate_contract=profile,
                runtime_type=runtime_type,adapter_type=arm_adapter.ArmPositioningNumpyAdapter)
            self.assertIn('backend_factory',seen[-1])
            seen[-1]['predicted_geometry_check'](current,qcommand)
            predicted.assert_called_once_with(context,current,qcommand,profile=profile.CANDIDATE)
            seen[-1]['geometry_check'](current,execution_phase='ARM_POSITIONING',profile=profile.CANDIDATE)
            actual.assert_called_once_with(context,current,execution_phase='ARM_POSITIONING',profile=profile.CANDIDATE)
            mounted_entry.run_mounted(args,{},object(),object(),resources,candidate_contract=prior,
                runtime_type=runtime_type,adapter_type=prior_adapter.TaskStationPlanarNumpyAdapter)
            self.assertNotIn('predicted_geometry_check',seen[-1])


if __name__=='__main__':unittest.main(verbosity=2)

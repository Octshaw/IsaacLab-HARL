"""Explicit opt-in, bounded registration and existing readonly authority ports."""
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_sleep_off_intervention_profile as profile
import _cr12_root_link_sleep_state_profile as previous
import _cr12_root_body_twist_reread_profile as reread
import _cr12_task_station_parking_observation_profile as parking
import _cr12_task_station_planar_contract as base
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_task_station_planar_handoff as handoff
import supervise_cr12_carrier_poisson_reference as shared
import run_cr12_sleep_off_intervention as entry
import run_cr12_task_station_planar_motion as planar_entry
import _cr12_task_station_planar_runtime as runtime_module
from test_cr12_task_station_parking_observation_handoff import fixture


class SleepOffRegistrationTests(unittest.TestCase):
    def test_independent_budget_and_supervisor_dispatch(self):
        shared.configure_sleep_off_intervention()
        try:
            self.assertEqual(shared.app_limit(),2)
            self.assertEqual(shared.cumulative_tree_limit(),1800)
            self.assertEqual(shared.CANDIDATE,profile.CANDIDATE)
            self.assertEqual(shared.OUTPUT,profile.OUTPUT)
            self.assertEqual(shared.transfer_helpers().__name__,'_cr12_sleep_off_intervention_supervision')
            self.assertEqual(shared.role_limits(dict(run_role=profile.CASE)),
                dict(constructor_s=180,owned_tree_s=900,closing_s=60))
        finally:shared.configure_task_station_parking_observation()

    def test_only_explicit_profile_enables_intervention_with_original_route(self):
        self.assertTrue(profile.SLEEP_OFF_INTERVENTION)
        self.assertFalse(profile.ROOT_LINK_SLEEP_STATE)
        self.assertFalse(profile.ROOT_BODY_TWIST_REREAD)
        for ordinary in (base,parking,previous,reread):
            self.assertFalse(getattr(ordinary,'SLEEP_OFF_INTERVENTION',False))
        self.assertTrue(previous.ROOT_LINK_SLEEP_STATE)
        self.assertTrue(reread.ROOT_BODY_TWIST_REREAD)
        for name in ('scene_contract','geometry_contract','backend_contract','observation_contract'):
            if hasattr(profile,name):self.assertEqual(getattr(profile,name)(),getattr(parking,name)())
        self.assertIn(profile.CANDIDATE,acceleration.PROFILES)
        self.assertEqual((profile.N,profile.TARGET_COUNT,profile.MEASUREMENT_COUNT,profile.SOURCE_LIMIT,
            profile.TOTAL_PHYSICS_LIMIT),(900,903,1023,1027,1031))
        self.assertEqual(profile.OUTPUT.name,'20261024_cr12_sleep_off_intervention')

    def test_thin_entry_forwards_original_runner(self):
        values=[object() for _ in range(5)];sentinel=object()
        with patch.object(entry,'run_planar',return_value=sentinel) as runner:
            self.assertIs(entry.run_sleep_off(*values),sentinel)
        runner.assert_called_once_with(*values,candidate_contract=profile)
        with patch.object(entry.mounted,'main',return_value=0) as main:
            self.assertEqual(entry.main(['--cpu-unexecuted-arguments']),0)
        self.assertEqual(main.call_args.args,(['--cpu-unexecuted-arguments'],))
        self.assertIs(main.call_args.kwargs['candidate_contract'],profile)
        self.assertIs(main.call_args.kwargs['runner'],entry.run_sleep_off)
        self.assertEqual(main.call_args.kwargs['validator'].__module__,'_cr12_sleep_off_intervention_supervision')
        self.assertEqual(main.call_args.kwargs['recorder_type'].__name__,'CompactRecorder')

    def test_factory_injects_query_ports_only_for_explicit_new_profile(self):
        omni=ModuleType('omni');omni.__path__=[];physx=ModuleType('omni.physx');pxr=ModuleType('pxr')
        calls=[];query=lambda stage,body:False;encoder=lambda path:123
        def interface():
            calls.append('interface_handle');return SimpleNamespace(is_sleeping=query)
        physx.get_physx_simulation_interface=interface;omni.physx=physx
        pxr.PhysicsSchemaTools=SimpleNamespace(sdfPathToInt=encoder)
        recorder=SimpleNamespace(mark=lambda *a,**kw:None,note_stop_intent=lambda *a,**kw:None)
        args=SimpleNamespace(output_dir=Path('cpu_attempt_01'))
        resources=dict(journal=SimpleNamespace(snapshot_prefix=lambda:{}))
        def runner(*args,**kwargs):return kwargs['runtime_type'](source='EXISTING_RUNNER_PORT')
        with (patch.dict(sys.modules,{'omni':omni,'omni.physx':physx,'pxr':pxr}),
              patch.object(runtime_module,'TaskStationPlanarRuntime',side_effect=lambda **kw:kw),
              patch.object(planar_entry.mounted,'run_mounted',side_effect=runner)):
            current=planar_entry.run_planar(args,{},recorder,object(),resources,candidate_contract=profile)
            self.assertIs(current['sleep_state_query'],query);self.assertIs(current['sleep_body_path_encoder'],encoder)
            self.assertEqual(current['fixture_attempt_id'],'cpu_attempt_01')
            for ordinary in (parking,reread):
                value=planar_entry.run_planar(args,{},recorder,object(),resources,candidate_contract=ordinary)
                self.assertNotIn('sleep_state_query',value);self.assertNotIn('sleep_body_path_encoder',value)
            self.assertEqual(calls,['interface_handle'])

    def test_existing_readonly_analysis_still_has_no_arm_authority(self):
        sample,kwargs,controller=fixture()
        kwargs['request']=handoff.make_fixture_request(kwargs['model'],'CPU_ONLY',profile=profile.CANDIDATE)
        kwargs['source_receipt']['acceleration']['profile']=profile.CANDIDATE
        kwargs['acceleration_diagnostics']['profile']=profile.CANDIDATE
        result=handoff.export_readonly_analysis(sample,**kwargs)
        self.assertEqual(result['status'],'READONLY_ANALYSIS_EXPORTED')
        self.assertFalse(result['snapshot']['parking']['passed'])
        self.assertEqual(result['snapshot']['acceleration_diagnostics']['model_consistency'],'DEVIATION')
        self.assertEqual(result['control_authority'],'NONE');self.assertFalse(result['actual_arm_enable'])
        self.assertEqual(controller.generation,0)
        accepted=handoff.validate_analysis_consumption(result['snapshot'],sample=sample,
            request=kwargs['request'],controller=kwargs['controller'],source_receipt=kwargs['source_receipt'],
            context=kwargs['context'])
        self.assertEqual(accepted['status'],'SAME_BOUNDARY_READONLY_ANALYSIS_ACCEPTED')


if __name__=='__main__':unittest.main(verbosity=2)

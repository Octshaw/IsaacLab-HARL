"""CPU checks of the actual new entry factories and owned-supervisor routing."""
import copy
import inspect
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import run_cr12_task_station_planar_motion as entry
import supervise_cr12_task_station_planar_motion as supervisor
import run_cr12_mounted_transfer as mounted
import run_cr12_mounted_identifiable_translation as old_entry
import run_cr12_carrier_poisson_reference as original
import _cr12_task_station_planar_contract as contract
import _cr12_task_station_planar_adapter as adapter
import _cr12_task_station_planar_runtime as runtime
import _cr12_task_station_planar_supervision as reviewer
import _cr12_identifiable_translation_contract as old_contract
import _cr12_identifiable_translation_adapter as old_adapter
import _cr12_compact_closeout_io as compact_io
import _cr12_mounted_drive_capture as capture


class TaskStationPlanarEntryTests(unittest.TestCase):
    def test_main_selects_real_new_profile_validator_and_compact_recorder(self):
        with patch.object(mounted, 'main', return_value=13) as runner:
            self.assertEqual(entry.main(['CPU_PORT_ONLY']), 13)
        self.assertEqual(runner.call_args.args, (['CPU_PORT_ONLY'],))
        kwargs = runner.call_args.kwargs
        self.assertIs(kwargs['candidate_contract'], contract)
        self.assertIs(kwargs['validator'], reviewer.validate_frozen)
        self.assertIs(kwargs['runner'], entry.run_planar)
        self.assertIs(kwargs['recorder_type'], compact_io.CompactRecorder)
        self.assertIs(inspect.signature(mounted.main).parameters['recorder_type'].default, original.Recorder)
        with patch.object(mounted, 'main', return_value=14) as runner:
            self.assertEqual(old_entry.main([]), 14)
        self.assertIs(runner.call_args.kwargs['candidate_contract'], old_contract)
        self.assertEqual((old_contract.TARGET_COUNT, old_contract.SAMPLE_LIMIT, old_contract.TOTAL_PHYSICS_LIMIT),
            (83, 95, 99))

    def test_real_runner_injects_attempt_runtime_adapter_and_durable_ports(self):
        args = SimpleNamespace(output_dir=Path('CPU_ONLY')/'attempt_02')
        frozen = {'evidence_domain': 'CPU_PORT_ONLY'}
        marker = lambda *a, **k: None
        recorder = SimpleNamespace(note_stop_intent=marker, mark=marker)
        prefix = lambda: {'sequence': 0, 'evidence_domain': 'CPU_PORT_ONLY'}
        resources = {'journal': SimpleNamespace(snapshot_prefix=prefix)}
        observed = {}
        def mounted_runner(*positional, **kwargs):
            observed.update(positional=positional, kwargs=kwargs)
            return kwargs['runtime_type'](execution_case=contract.CASE, run_role=contract.CASE)
        with patch.object(mounted, 'run_mounted', side_effect=mounted_runner), \
                patch.object(runtime, 'TaskStationPlanarRuntime', return_value='CPU_RUNTIME') as factory:
            self.assertEqual(entry.run_planar(args, frozen, recorder, 'UNCREATED_APP', resources), 'CPU_RUNTIME')
        self.assertEqual(observed['positional'], (args, frozen, recorder, 'UNCREATED_APP', resources))
        self.assertIs(observed['kwargs']['candidate_contract'], contract)
        self.assertIs(observed['kwargs']['adapter_type'], adapter.TaskStationPlanarNumpyAdapter)
        self.assertIs(observed['kwargs']['preplay_hook'], entry.preplay_evidence)
        runtime_kwargs = factory.call_args.kwargs
        self.assertEqual(runtime_kwargs['fixture_attempt_id'], 'attempt_02')
        self.assertIs(runtime_kwargs['candidate_contract'], contract)
        self.assertIs(runtime_kwargs['evidence_prefix'], prefix)
        self.assertIs(runtime_kwargs['stop_intent'], marker)
        self.assertIs(runtime_kwargs['lifecycle_mark'], marker)
        self.assertEqual(runtime_kwargs['execution_case'], contract.CASE)
        self.assertEqual(runtime_kwargs['run_role'], contract.CASE)

    def test_preplay_hook_uses_current_stage_info_and_installs_once(self):
        stage = object(); info = {'evidence_domain': 'CPU_ONLY'}
        demo = SimpleNamespace(context={'info': info})
        snapshots = []
        current = SimpleNamespace(identity={'stage_id': 73, 'scene': '/World/physicsScene'},
            set_preplay_evidence=snapshots.append)
        packet = {'evidence_domain': 'CPU_COMPOSED_READER_PORT'}
        with patch.object(capture, 'capture_preplay_composed', return_value=packet) as reader:
            self.assertIs(entry.preplay_evidence(stage, demo, current), packet)
        self.assertEqual(snapshots, [packet])
        self.assertEqual(reader.call_args.args, (stage, info))
        self.assertEqual(reader.call_args.kwargs['context'],
            dict(stage_id=73, scene='/World/physicsScene', phase='STOPPED_PREPLAY', playing=False, play_generation=0))
        self.assertEqual(current.identity, {'stage_id': 73, 'scene': '/World/physicsScene'})

    def test_new_adapter_limit_is_explicit_and_old_default_rejects_it(self):
        with patch.object(old_adapter.IdentifiableTranslationNumpyAdapter, '__init__', return_value=None) as base:
            value = adapter.TaskStationPlanarNumpyAdapter('CPU_FACTORY_ARGUMENT')
        self.assertEqual(value.sample_limit, 1027)
        self.assertEqual(base.call_args.args, ('CPU_FACTORY_ARGUMENT',))
        self.assertEqual(base.call_args.kwargs, {'sample_limit': 95, 'compact_evidence': True})
        for bad in (4, 60, 95, 99, 1023, 1031):
            with self.subTest(limit=bad):
                with self.assertRaises(ValueError):
                    adapter.TaskStationPlanarNumpyAdapter(sample_limit=bad)
        with self.assertRaises(ValueError):
            adapter.TaskStationPlanarNumpyAdapter(compact_evidence=False)
        with self.assertRaises(ValueError):
            old_adapter.IdentifiableTranslationNumpyAdapter(sample_limit=1027)
        self.assertEqual(inspect.signature(old_adapter.IdentifiableTranslationNumpyAdapter).parameters['sample_limit'].default, 95)

    def test_supervisor_selects_independent_long_budget_and_new_raw_reviewer(self):
        shared = supervisor.shared
        names = ('RECOVERY_MODE', 'NATIVE_MODE', 'FABRIC_MODE', 'EXEC_MODE', 'SEQ_MODE',
            'TRANSFER_MODE', 'MOUNTED_MODE', 'OUTPUT', 'CANDIDATE', 'LIMITS', 'LEDGER_SCHEMA', 'RECOVERY_ROLES')
        before = {name: copy.deepcopy(getattr(shared, name)) for name in names}
        with patch.multiple(shared, **before):
            shared.configure_identifiable_translation()
            self.assertEqual(shared.LIMITS['total_physics'], 99)
            self.assertIs(supervisor.configure(), shared)
            self.assertEqual(shared.CANDIDATE, contract.CANDIDATE)
            self.assertIs(shared.LIMITS, contract.LIMITS)
            self.assertEqual(shared.OUTPUT, contract.OUTPUT)
            self.assertEqual(shared.RECOVERY_ROLES, {contract.CASE})
            self.assertEqual(shared.LEDGER_SCHEMA, 'cr12_task_station_planar_three_app_ledger_v1')
            self.assertTrue(shared.RECOVERY_MODE and shared.EXEC_MODE and shared.TRANSFER_MODE and shared.MOUNTED_MODE)
            self.assertFalse(shared.NATIVE_MODE or shared.FABRIC_MODE or shared.SEQ_MODE)
            self.assertIs(shared.transfer_helpers(), reviewer)
            self.assertIs(shared.transfer_helpers(old_contract.CANDIDATE).contract, old_contract)
            for key, expected in dict(init_physics=4, measurement_intervals=1023,
                    drain_physics=4, total_physics=1031, target_calls=903,
                    protocol_callbacks=1027, legacy_callbacks=1027,
                    playing_updates=2400, playing_s=360, parking_samples=121,
                    source_acquisition=1027).items():
                self.assertEqual(shared.LIMITS[key], expected, key)
            self.assertEqual((shared.app_limit(), shared.cumulative_tree_limit()), (3, 2700))
            self.assertEqual(shared.role_limits({'run_role': contract.CASE}),
                dict(constructor_s=180, owned_tree_s=900, closing_s=60))
            self.assertEqual(shared.attempt_path(3), contract.OUTPUT/'attempt_03')
            with self.assertRaises(ValueError): shared.attempt_path(4)
        self.assertEqual(old_contract.LIMITS['target_calls'], 83)

    def test_supervisor_main_delegates_only_to_existing_owned_loop(self):
        with patch.object(supervisor, 'mounted_main', return_value=19) as loop:
            self.assertEqual(supervisor.main(), 19)
        self.assertEqual(loop.call_args.args, ())
        self.assertIs(loop.call_args.kwargs['configure_callback'], supervisor.configure)


if __name__ == '__main__':
    unittest.main(verbosity=2)

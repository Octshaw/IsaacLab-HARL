"""CPU port checks: one existing loop, explicit profile, no hidden native start."""
from pathlib import Path
import inspect
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import run_cr12_mounted_identifiable_translation as entry
import run_cr12_mounted_transfer as mounted
import run_cr12_compact_closeout as old_entry
import _cr12_identifiable_translation_contract as contract
import _cr12_compact_closeout_contract as old_contract
import _cr12_compact_closeout_io as io
import run_cr12_carrier_poisson_reference as original


class IdentifiableTranslationEntryTests(unittest.TestCase):
    def test_main_selects_only_new_contract_and_existing_compact_recorder(self):
        with patch.object(mounted, 'main', return_value=11) as run:
            self.assertEqual(entry.main(['CPU_PORT']), 11)
        self.assertIs(run.call_args.kwargs['candidate_contract'], contract)
        self.assertIs(run.call_args.kwargs['recorder_type'], io.CompactRecorder)
        self.assertIs(run.call_args.kwargs['runner'], entry.run_translation)
        self.assertIs(inspect.signature(mounted.main).parameters['recorder_type'].default, original.Recorder)
        with patch.object(mounted, 'main', return_value=12) as run:
            self.assertEqual(old_entry.main([]), 12)
        self.assertIs(run.call_args.kwargs['candidate_contract'], old_contract)
        self.assertEqual((old_contract.SAMPLE_LIMIT, old_contract.LIMITS['total_physics']), (4, 8))

    def test_runner_injects_runtime_adapter_and_existing_journal_without_a_loop(self):
        import _cr12_identifiable_translation_runtime as runtime
        import _cr12_identifiable_translation_adapter as adapter
        calls = []
        prefix = lambda: {'evidence_kind': 'CPU_PORT'}
        recorder = SimpleNamespace(note_stop_intent=lambda *a, **k: None, mark=lambda *a, **k: None)
        resources = dict(journal=SimpleNamespace(snapshot_prefix=prefix))
        def run(*args, **kwargs):
            calls.append(kwargs)
            return kwargs['runtime_type'](execution_case=contract.CASE, run_role=contract.CASE)
        with patch.object(mounted, 'run_mounted', side_effect=run), \
                patch.object(runtime, 'IdentifiableTranslationRuntime', return_value='CPU_RUNTIME') as factory:
            self.assertEqual(entry.run_translation('args', 'frozen', recorder, 'app', resources), 'CPU_RUNTIME')
        self.assertEqual(len(calls), 1)
        self.assertIs(calls[0]['adapter_type'], adapter.IdentifiableTranslationNumpyAdapter)
        self.assertIs(calls[0]['candidate_contract'], contract)
        self.assertIs(calls[0]['preplay_hook'], entry.preplay_evidence)
        self.assertIs(factory.call_args.kwargs['evidence_prefix'], prefix)
        self.assertIs(factory.call_args.kwargs['stop_intent'], recorder.note_stop_intent)
        self.assertIs(factory.call_args.kwargs['lifecycle_mark'], recorder.mark)


if __name__ == '__main__':
    unittest.main()

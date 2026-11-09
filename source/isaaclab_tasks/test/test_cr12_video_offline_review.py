"""Only the new offline classification exception; no old suite or runtime."""
import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
path = ROOT/'logs/scan_assignment/20261009_cr12_shared_handover_video/repro/review_video_supervision.py'
spec = importlib.util.spec_from_file_location('_test_video_offline_review', path)
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
TEXT = '2026-10-09 07:32:13 [1,136,924ms] [Info] [carb.audio.notify] audio device notification DEVICE_REMOVED {device = 0xc57bd221, direction = playback, context = 0000029DA6708E00}'


class OfflineReviewTests(unittest.TestCase):
    def test_exact_information_audio_notification_only(self):
        rows = [{'path': 'console', 'line': 7200, 'text': TEXT}]
        before = copy.deepcopy(rows)
        excluded, remaining = r.exclude_exact_audio_info(rows)
        self.assertEqual(excluded, rows); self.assertEqual(remaining, [])
        self.assertEqual(rows, before)
        excluded[0]['text'] = 'different'
        self.assertEqual(rows, before)

    def test_severity_logger_device_lost_and_extra_fault_remain(self):
        variants = [TEXT.replace('[Info]', severity) for severity in ('[Warning]', '[Error]', '[Fatal]')]
        variants += [TEXT.replace('[carb.audio.notify]', '[carb.graphics]'),
            TEXT.replace('DEVICE_REMOVED', 'DEVICE_LOST'), TEXT+' CUDA error',
            TEXT.replace('direction = playback', 'direction = unknown'), 'DEVICE_REMOVED',
            '[Error] [carb.graphics] device removed', 'cudaErrorIllegalAddress',
            '0xc0000005 access violation', '[Info] [carb.audio.notify] unknown device removed']
        rows = [{'text': value} for value in variants]
        excluded, remaining = r.exclude_exact_audio_info(rows)
        self.assertEqual(excluded, []); self.assertEqual(remaining, rows)

    def test_original_generic_regex_caused_this_match(self):
        self.assertIsNotNone(r.s.base.NATIVE_FAULT.search(TEXT))
        self.assertEqual(r.s.base.NATIVE_FAULT.search(TEXT).group(0), 'DEVICE_REMOVED')

    def original(self):
        return dict(process_exit_pass=True, target_exit_code=0, conda_exit_code=0,
            all_owned_processes_exited=True, remaining_owned_pids=[], console_drain_complete=True,
            timed_out=False, termination_requested=False, supervisor_errors=[], input_code_unchanged=True,
            layer_checks={'level_0_config_isolation': True}, gui_startup_diagnostics_pass=True)

    def compute(self, original, rows, checks=None, contact=True, recording=True):
        with patch.object(r.s.old, 'completion_checks', return_value=checks or {'work_and_exit': True}), \
             patch.object(r.s.contact, 'contact_runtime_checks', return_value={'complete': contact}), \
             patch.object(r.s, 'recording_checks', return_value={'recorded': recording}):
            return r.reclassify({}, original, Path('fixture'), rows)

    def test_unrelated_native_fault_still_blocks(self):
        original = self.original(); snapshot = copy.deepcopy(original)
        result = self.compute(original, [{'text': TEXT}, {'text': 'CUDA error: real fault'}])
        self.assertFalse(result['video_runtime_pass'])
        self.assertEqual(result['remaining_native_fault_evidence'], [{'text': 'CUDA error: real fault'}])
        self.assertEqual(original, snapshot)

    def test_nonzero_unknown_exit_safety_and_business_never_washed(self):
        for key, value in (('target_exit_code', 1), ('target_exit_code', None), ('target_exit_code', False),
                           ('conda_exit_code', 1), ('all_owned_processes_exited', False),
                           ('timed_out', True), ('termination_requested', True)):
            original = self.original(); original[key] = value
            self.assertFalse(self.compute(original, [{'text': TEXT}])['video_runtime_pass'], key)
        for overrides in ({'checks': {'work_and_exit': True, 'physics': False}},
                          {'contact': False}, {'recording': False}):
            self.assertFalse(self.compute(self.original(), [{'text': TEXT}], **overrides)['video_runtime_pass'])

    def test_only_removed_audio_can_restore_complete_conjunction(self):
        result = self.compute(self.original(), [{'text': TEXT}])
        self.assertTrue(result['video_runtime_pass'])
        self.assertTrue(result['process_exit_pass'])
        self.assertEqual(result['remaining_native_fault_evidence'], [])


if __name__ == '__main__':
    unittest.main()

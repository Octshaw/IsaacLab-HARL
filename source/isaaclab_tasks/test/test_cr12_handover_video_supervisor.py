"""Focused CPU-only observation admission/completion tests; no process or App."""
import ast
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO/'logs/scan_assignment/20261009_cr12_shared_handover_video/repro/supervise_cr12_handover_video.py'
spec = importlib.util.spec_from_file_location('_handover_video_supervisor_test', SCRIPT)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class VideoSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.attempt = self.root/'attempt_01'
        self.video = self.attempt/'video'
        self.video.mkdir(parents=True)
        for name in ('shared_handover_raw.mp4', 'viewport_frames.jsonl', 'setup_preview.png'):
            (self.video/name).write_bytes(b'actual-fixture-not-runtime')
        self.entry = dict(completed_physics_steps=9353, visual_recording_ready_at_first_claim=True,
            visual_recording=dict(enabled=True, status='RECORDED', complete=True, errors=[], encoder_exit_code=0,
                first_frame_ready=True, width=1280, height=720, fps=30, sample_stride=4,
                requested_frames=2338, completed_frames=2338, encoded_frames=2338,
                repeated_hold_frames=0, missing_frames=0, leading_unavailable_frames=0,
                max_consecutive_missing=0, first_global_step=4, last_global_step=9352,
                first_simulation_time=4/120, last_simulation_time=9352/120,
                video_duration_s=2338/30, raw_path=str(self.video/'shared_handover_raw.mp4'),
                frame_log_path=str(self.video/'viewport_frames.jsonl'),
                setup_preview_path=str(self.video/'setup_preview.png')))

    def tearDown(self):
        self.tmp.cleanup()

    def test_command_keeps_gui_camera_dpi_and_adds_only_recording_options(self):
        before = s._original_build(self.attempt, s.CASE)
        after = s.build_command(self.attempt, s.CASE)
        self.assertEqual(after, before[:-1]+['--record-handover-video', '--recording-ffmpeg', str(s.FFMPEG)]+before[-1:])
        self.assertIn('--enable_cameras', after)
        self.assertIn('--no-capture-output', after)
        self.assertEqual(s.old.MODE_OVERRIDES['ENABLE_CAMERAS'], '1')
        self.assertEqual(s.old.APP_LIMIT_SECONDS, 180)
        self.assertEqual(s.old.CASE_LIMITS[s.CASE]['total_seconds'], 2400)

    def test_original_business_job_and_drain_are_reused(self):
        original = ast.parse(s.contact.OLD_PATH.read_text(encoding='utf-8'))
        target = {n.name: ast.dump(n, include_attributes=False) for n in original.body if isinstance(n, ast.FunctionDef)}
        import inspect
        for name in ('completion_checks', 'supervise'):
            self.assertEqual(ast.dump(ast.parse(inspect.getsource(getattr(s.old, name))).body[0], include_attributes=False), target[name])
        self.assertIs(s.old.WindowsJob, s.base.WindowsJob)
        self.assertIs(s.old.drain_output, s.base.drain_output)

    def test_success_and_float_native_clock_residual(self):
        self.entry['visual_recording']['last_simulation_time'] += 4e-6
        self.assertTrue(all(s.recording_checks(self.entry, self.attempt).values()))

    def test_explicit_leading_unavailable_and_hold_keep_grid(self):
        v = self.entry['visual_recording']
        v.update(completed_frames=2336, encoded_frames=2337, leading_unavailable_frames=1,
                 repeated_hold_frames=1, missing_frames=2, max_consecutive_missing=1,
                 first_global_step=8, first_simulation_time=8/120, video_duration_s=2337/30)
        self.assertTrue(all(s.recording_checks(self.entry, self.attempt).values()))
        v['encoded_frames'] -= 1
        self.assertFalse(s.recording_checks(self.entry, self.attempt)['frame_accounting'])

    def test_recording_missing_or_incomplete_never_passes(self):
        for key, value in (('complete', False), ('errors', ['encoder']), ('encoder_exit_code', 1),
                           ('status', 'RECORDING'), ('encoder_exit_code', False)):
            item = copy.deepcopy(self.entry)
            item['visual_recording'][key] = value
            self.assertFalse(all(s.recording_checks(item, self.attempt).values()), key)
        self.assertFalse(all(s.recording_checks({}, self.attempt).values()))

    def test_format_black_ready_and_claim_gate(self):
        for key, value in (('width', 640), ('fps', 60), ('sample_stride', 2), ('first_frame_ready', False)):
            item = copy.deepcopy(self.entry); item['visual_recording'][key] = value
            self.assertFalse(all(s.recording_checks(item, self.attempt).values()), key)
        self.entry['visual_recording_ready_at_first_claim'] = False
        self.assertFalse(s.recording_checks(self.entry, self.attempt)['ready_at_first_claim'])

    def test_missing_limits_and_timeline_compression_rejected(self):
        for key, value in (('missing_frames', 4), ('max_consecutive_missing', 3), ('encoded_frames', True),
                           ('last_global_step', 9300), ('video_duration_s', float('nan'))):
            item = copy.deepcopy(self.entry); item['visual_recording'][key] = value
            self.assertFalse(all(s.recording_checks(item, self.attempt).values()), key)

    def test_missing_or_foreign_artifact_rejected(self):
        self.entry['visual_recording']['raw_path'] = str(self.root/'elsewhere.mp4')
        self.assertFalse(s.recording_checks(self.entry, self.attempt)['artifacts'])
        self.entry['visual_recording']['raw_path'] = str(self.video/'shared_handover_raw.mp4')
        (self.video/'setup_preview.png').unlink()
        self.assertFalse(s.recording_checks(self.entry, self.attempt)['artifacts'])

    def test_auxiliary_failure_does_not_rewrite_business_pass(self):
        result = dict(integration_runtime_pass=True, stage_names=[], budget_before={})
        with patch.object(s.contact, 'contact_runtime_checks', return_value={'complete': True}):
            s.extend_result({}, result, self.attempt)
        self.assertTrue(result['business_runtime_pass'])
        self.assertTrue(result['integration_runtime_pass'])
        self.assertFalse(result['video_runtime_pass'])
        self.assertEqual(result['classification'], 'RECORDING_FAILED_BUSINESS_PASS')

    def test_exit_or_business_or_contact_fail_cannot_be_video_pass(self):
        for business, contact in ((False, True), (True, False)):
            result = dict(integration_runtime_pass=business, stage_names=[], budget_before={})
            with patch.object(s.contact, 'contact_runtime_checks', return_value={'complete': contact}):
                s.extend_result(self.entry, result, self.attempt)
            self.assertTrue(result['recording_runtime_pass'])
            self.assertFalse(result['video_runtime_pass'])

    def safe_retry(self):
        entry = dict(failures=[{'category': 'recording_preclaim'}], secondary_failures=[],
                     authority_claims=[], completed_physics_steps=132)
        result = dict(all_owned_processes_exited=True, remaining_owned_pids=[], native_fault_evidence=[],
            timed_out=False, termination_requested=False, process_exit_pass=True, supervisor_errors=[],
            video_runtime_pass=False, input_code_unchanged=True,
            layer_checks={'level_0_config_isolation': True})
        return entry, result

    def test_retry_only_known_video_local_failure(self):
        entry, result = self.safe_retry()
        self.assertTrue(s.retry_safety(entry, result))
        for category in ('geometry', 'contact', 'tracking', 'CAPTURE_HOLD_LOST', 'runtime_exception', 'native', 'authority'):
            entry['failures'][0]['category'] = category
            self.assertFalse(s.retry_safety(entry, result), category)
        entry['failures'][0]['category'] = 'recording_preparation'
        self.assertTrue(s.retry_safety(entry, result))

    def test_native_exit_timeout_or_source_change_forbids_retry(self):
        for key, value in (('native_fault_evidence', [{'fault': '0xc0000005'}]), ('timed_out', True),
                           ('termination_requested', True), ('all_owned_processes_exited', False),
                           ('process_exit_pass', False), ('video_runtime_pass', True)):
            entry, result = self.safe_retry(); result[key] = value
            self.assertFalse(s.retry_safety(entry, result), key)
        entry, result = self.safe_retry()
        entry['visual_recording'] = {'errors': ['CUDA runtime error while copying viewport']}
        self.assertFalse(s.retry_safety(entry, result))

    def test_fresh_attempt_only_two_slots_no_process(self):
        with patch.object(s, 'OUTPUT_ROOT', self.root):
            with self.assertRaises(FileExistsError): s.budget_for_attempt(self.attempt, s.CASE)
            with self.assertRaises(ValueError): s.budget_for_attempt(self.root/'attempt_03', s.CASE)
            with self.assertRaises(ValueError): s.budget_for_attempt(self.root/'attempt_02', 'other')
        empty = self.root/'fresh'; empty.mkdir()
        with patch.object(s, 'OUTPUT_ROOT', empty):
            value = s.budget_for_attempt(empty/'attempt_01', s.CASE)
            self.assertEqual(value['max_apps'], 2)
            self.assertFalse(value['automatic_retry'])
            self.assertFalse((empty/'attempt_01').exists())
            with self.assertRaises(ValueError): s.budget_for_attempt(empty/'attempt_02', s.CASE)

    def test_strict_json_duplicate_and_nonfinite(self):
        path = self.root/'strict.json'
        for value in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'):
            path.write_text(value, encoding='utf-8')
            with self.assertRaises(ValueError): s.strict_json(path)

    def test_small_preflight_does_not_accept_boolean_as_success(self):
        prepare_path = SCRIPT.with_name('prepare_video_preflight.py')
        loader = importlib.util.spec_from_file_location('_video_prepare_test', prepare_path)
        prep = importlib.util.module_from_spec(loader); loader.loader.exec_module(prep)
        target = self.root/'topic'; (target/'repro').mkdir(parents=True)
        evidence = target/'repro/cpu.json'
        evidence.write_text(json.dumps({'all_passed': True, 'checks': {'video_helper_cpu': True}}), encoding='utf-8')
        with patch.object(prep.supervisor, 'OUTPUT_ROOT', target):
            with self.assertRaises(ValueError): prep.prepare('attempt_01', evidence)
            self.assertFalse((target/'attempt_01').exists())

    def test_offline_repairable_video_cannot_consume_second_app(self):
        repro = self.root/'repro'; repro.mkdir()
        repair = repro/'repair_attempt_02.json'
        value = dict(previous_attempt='attempt_01', requires_new_app=True,
            offline_repair_possible=True, usable_complete_motion_footage=False,
            within_authorized_scope=True, unresolved_safety_or_semantic_issue=False,
            failure_kind='recording_encoder', cause='local container fix',
            fix={'restores_existing_contract': True, 'symbols': ['finish'], 'changed_files': [str(SCRIPT)]},
            cpu_validation={'passed': True, 'command': 'CPU fixture only'})
        repair.write_text(json.dumps(value), encoding='utf-8')
        with patch.object(s, 'OUTPUT_ROOT', self.root):
            with self.assertRaisesRegex(ValueError, 'offline repair'):
                s.validate_repair(repair, self.attempt, {})

    def test_targeted_preflight_writes_only_new_repro_evidence(self):
        loader = importlib.util.spec_from_file_location('_video_prepare_success_test', SCRIPT.with_name('prepare_video_preflight.py'))
        prep = importlib.util.module_from_spec(loader); loader.loader.exec_module(prep)
        target = self.root/'topic'; (target/'repro').mkdir(parents=True)
        evidence = target/'repro/cpu.json'
        evidence.write_text(json.dumps({'all_passed': True, 'checks': {k: True for k in s.REQUIRED_CHECKS}}), encoding='utf-8')
        with patch.object(prep.supervisor, 'OUTPUT_ROOT', target), patch.object(prep.supervisor, 'REPO_ROOT', self.root), \
             patch.object(prep.supervisor, 'current_head', return_value=s.ACCEPTED_HEAD), \
             patch.object(prep.supervisor, 'required_code_paths', return_value={s.PROFILE_PATH}), \
             patch.object(prep.supervisor, 'sha256', return_value='a'*64):
            path = prep.prepare('attempt_01', evidence)
            self.assertTrue(path.is_file())
            self.assertFalse((target/'attempt_01').exists())
            with self.assertRaises(FileExistsError): prep.prepare('attempt_01', evidence)


if __name__ == '__main__':
    unittest.main()

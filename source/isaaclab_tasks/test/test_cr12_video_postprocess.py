"""Standard-library tests of offline captions; no real encoder or App is run."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "logs/scan_assignment/20261009_cr12_shared_handover_video/repro/render_handover_review.py"
spec = importlib.util.spec_from_file_location("cr12_video_postprocess_tested", SCRIPT)
post = importlib.util.module_from_spec(spec)
spec.loader.exec_module(post)


def result_fixture():
    request = {'robot_id': 0, 'events': [{'event': 'request_terminal', 'global_step': 407, 'state': 'FAILED_OFF'}],
        'execution_phases': [{'phase': 'RETREATING_BOUND', 'global_step': 407},
                             {'phase': 'CLEAR_HOLD_READY', 'global_step': 710}],
        'request': {'off_confirmed': True}, 'off_confirmation': {'confirmed': True},
        'retired_after_receipt': True, 'receipt_then_retire_step': 713,
        'authority_receipt': {'robot_id': 0, 'outcome': 'cancelled', 'acquired': False}}
    return {'shared_handover': {'setup': {'ticks': 133, 'status': 'SETUP_HOLD_READY'}},
        'authority_claims': [{'robot_id': 0, 'global_start_step': 133}, {'robot_id': 1, 'global_start_step': 713}],
        'requests': [request], 'host_summary': {'terminal_finished': True, 'global_physics_ticks': 1105},
        'terminal_transport': {'ack_completed': True, 'pending_slots_after_facade': 0}}


def frame_fixture():
    dt = struct.unpack('f', struct.pack('f', 1/120))[0]
    return [{'encoded': True, 'frame_index': i, 'pts_seconds': i/30,
             'request_context': {'global_step': 8+4*i, 'simulation_time': (10+4*i)*dt}}
            for i in range(5)]


class VideoPostprocessTests(unittest.TestCase):
    def test_same_tick_release_precedes_new_claim(self):
        events = post.events_from_result(result_fixture())
        same = [e['event'] for e in events if e['global_step'] == 713]
        self.assertEqual(same, ['A任务释放R／receipt后退役', 'B认领同一任务并开始接近'])
        phases = [e['event'] for e in events if e['global_step'] == 407]
        self.assertEqual(phases, ['A相机OFF确认', 'A保留claim开始实际退出'])

    def test_failed_setup_unknown_off_and_missing_ack_are_not_success(self):
        result = result_fixture()
        result['shared_handover']['setup']['status'] = 'SETUP_HOLD_FAIL'
        result['requests'][0]['events'][0]['state'] = 'STOP_UNCONFIRMED'
        result['requests'][0]['request']['off_confirmed'] = False
        result['requests'][0]['off_confirmation']['confirmed'] = False
        result['requests'][0]['retired_after_receipt'] = False
        result['terminal_transport']['ack_completed'] = False
        names = [e['event'] for e in post.events_from_result(result)]
        self.assertIn('初始化保持失败', names)
        self.assertIn('A请求结束，OFF未证实', names)
        self.assertNotIn('初始化保持完成', names)
        self.assertNotIn('A相机OFF确认', names)
        self.assertNotIn('facade ACK完成', names)
        self.assertNotIn('A任务释放R／receipt后退役', names)

    def test_off_needs_both_actual_confirmation_records(self):
        for key in ('request', 'off_confirmation'):
            result = result_fixture()
            result['requests'][0][key] = {}
            self.assertNotIn('A相机OFF确认', [e['event'] for e in post.events_from_result(result)])
        result = result_fixture()
        result['requests'][0]['authority_receipt']['outcome'] = 'completed'
        self.assertNotIn('A任务释放R／receipt后退役', [e['event'] for e in post.events_from_result(result)])

    def test_float32_native_clock_and_explicit_hold_keep_all_slots(self):
        rows = frame_fixture()
        rows[2]['gap_policy'] = 'repeat_previous_hold'
        frames, first, last, dt, duration = post.frame_timeline(rows)
        self.assertEqual(len(frames), 5)
        self.assertEqual(last['global_step']-first['global_step'], 16)
        self.assertAlmostEqual(dt, 1/120, places=8)
        self.assertEqual(duration, 5/30)

    def test_missing_reordered_or_bad_pts_frames_are_rejected(self):
        original = frame_fixture()
        candidates = [original[:2]+original[3:], [original[1], original[0]]+original[2:]]
        changed = copy.deepcopy(original); changed[2]['pts_seconds'] = .2; candidates.append(changed)
        changed = copy.deepcopy(original); changed[2]['request_context']['simulation_time'] += .01; candidates.append(changed)
        changed = copy.deepcopy(original); changed[2]['request_context']['global_step'] += 1; candidates.append(changed)
        for rows in candidates:
            with self.subTest(rows=rows), self.assertRaises(ValueError): post.frame_timeline(rows)

    def test_subtitles_never_lead_events_and_tail_events_are_identified(self):
        first = {'global_step': 8, 'simulation_time': 10/120}
        events = [{'global_step': step, 'event': str(step)} for step in (4, 8, 9, 10, 11, 12, 713)]
        aligned = post.align_events(events, first, 1/120, .2)
        for event in aligned:
            relative = (event['global_step']-8)/120
            self.assertGreaterEqual(event['subtitle_start_seconds']+1e-12, max(0, relative))
            hours, minutes, seconds = post.ass_time(event['subtitle_start_seconds']).split(':')
            ass_seconds = int(hours)*3600+int(minutes)*60+float(seconds)
            self.assertGreaterEqual(ass_seconds+1e-12, event['subtitle_start_seconds'])
        self.assertTrue(aligned[0]['before_first_recorded_sample'])
        self.assertTrue(aligned[-1]['after_recorded_video'])

    def test_natural_exit_requires_complete_actual_supervisor_facts(self):
        source = dict(all_owned_processes_exited=True, remaining_owned_pids=[], target_exit_code=0,
            conda_exit_code=0, timed_out=False, termination_requested=False, process_exit_pass=True,
            completion_checks={'work_and_exit': True})
        self.assertTrue(post.exit_evidence(source)['confirmed_natural_exit'])
        for key in source:
            changed = copy.deepcopy(source); del changed[key]
            with self.subTest(missing=key):
                self.assertFalse(post.exit_evidence(changed)['confirmed_natural_exit'])
        source['target_exit_code'] = 1
        self.assertFalse(post.exit_evidence(source)['confirmed_natural_exit'])

    def test_recent_notes_wrap_without_losing_event_identity(self):
        events = [{'event': name, 'global_step': 713} for name in
            ('A相机OFF确认', 'A实际fixed clear成立', 'A任务释放R／receipt后退役', 'B认领同一任务并开始接近')]
        text = post.recent_caption(events)
        self.assertLessEqual(text.count('\\N'), 1)
        reconstructed = text.replace('\\N', '')
        for event in events: self.assertIn(event['event'], reconstructed)
        self.assertEqual(text.count('[step 713]'), 4)

    def test_metadata_comes_from_actual_input_stream(self):
        log = ('Duration: 00:01:18.10, start: 0.000000, bitrate: 2048 kb/s\n'
               '  Stream #0:0(und): Video: h264 (High) (avc1 / 0x31637661), yuv420p, '
               '1280x720 [SAR 1:1 DAR 16:9], 1950 kb/s, 30 fps, 30 tbr\n')
        value = post.decoded_metadata(log)
        self.assertEqual(value['codec'], 'h264')
        self.assertEqual(value['size'], [1280, 720])
        self.assertEqual(value['fps'], 30.)
        self.assertEqual(value['duration'], 78.1)
        with self.assertRaises(ValueError): post.decoded_metadata('No actual stream')

    def test_every_encoder_call_is_bounded_and_failure_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            with mock.patch.object(post.subprocess, 'run', return_value=SimpleNamespace(
                    returncode=0, stdout='frame=5', stderr='actual probe text')) as fake:
                output, elapsed = post.run(['synthetic-encoder'], cwd=cwd, log_name='probe.log')
                self.assertEqual(fake.call_args.kwargs['timeout'], 600)
                self.assertEqual(output, 'frame=5')
                self.assertGreaterEqual(elapsed, 0)
                self.assertIn('actual probe text', (cwd/'probe.log').read_text())
            with mock.patch.object(post.subprocess, 'run', return_value=SimpleNamespace(
                    returncode=2, stdout='', stderr='decode failed')):
                with self.assertRaises(RuntimeError): post.run(['synthetic-encoder'], cwd=cwd, log_name='fail.log')


def review_fixture(directory):
    topic = Path(directory)
    attempt = topic/'attempt_01'
    (attempt/'video').mkdir(parents=True)
    (topic/'repro').mkdir()
    script = topic/'repro/review_video_supervision.py'
    script.write_text('# Synthetic review implementation, never executed.\n')
    original = dict(classification='CR12_SHARED_HANDOVER_VIDEO_ATTEMPT_FAILED',
        business_runtime_pass=False, recording_runtime_pass=True, video_runtime_pass=False,
        completion_checks={'work_and_exit': False, 'setup_mapping': True},
        all_owned_processes_exited=True, remaining_owned_pids=[], target_exit_code=0,
        conda_exit_code=0, timed_out=False, termination_requested=False, process_exit_pass=False)
    (attempt/'supervisor_result.json').write_text(json.dumps(original))
    audio = '2026-10-09 [Info] [carb.audio.notify] audio device notification DEVICE_REMOVED {direction = playback}'
    for relative in ('result.json', 'preflight.json', 'video/shared_handover_raw.mp4', 'video/viewport_frames.jsonl'):
        (attempt/relative).write_bytes(b'Synthetic binding fixture; no video decoding')
    for name in ('console.log', 'kit_fixture.log'):
        (attempt/name).write_text(audio+'\n')
    hashes = {p.relative_to(attempt).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in attempt.rglob('*') if p.is_file()}
    review = {**original, 'task': 'cr12_shared_handover_video', 'attempt': 'attempt_01',
        'classification': 'CR12_SHARED_HANDOVER_VIDEO_OFFLINE_REVIEW_PASS',
        'original_evidence_unchanged': True, 'no_app_started': True, 'frozen_runtime_code_verified': True,
        'business_runtime_pass': True, 'recording_runtime_pass': True, 'video_runtime_pass': True,
        'process_exit_pass': True, 'remaining_native_fault_evidence': [], 'raw_inputs_sha256': hashes,
        'review_script_sha256': hashlib.sha256(script.read_bytes()).hexdigest(),
        'original_classification': original['classification'], 'original_video_runtime_pass': False,
        'original_completion_checks': original['completion_checks'],
        'completion_checks': {'work_and_exit': True, 'setup_mapping': True},
        'changed_completion_checks': {'work_and_exit': {'before': False, 'after': True}},
        'original_supervisor_exit_code': 1,
        'excluded_audio_notifications': [{'path': str(attempt/name), 'line': 1, 'text': audio}
                                         for name in ('console.log', 'kit_fixture.log')]}
    path = attempt/'supervisor_offline_review.json'
    path.write_text(json.dumps(review))
    return attempt, original, path, review


class SupervisionReviewTests(unittest.TestCase):
    def test_default_never_loads_review_or_changes_original(self):
        original = {'business_runtime_pass': False}
        effective, source = post.supervision_for_captions(Path('nonexistent'), original)
        self.assertIs(effective, original)
        self.assertFalse(source['review_enabled'])

    def test_bound_review_changes_caption_conclusion_without_rewriting_raw(self):
        with tempfile.TemporaryDirectory() as directory:
            attempt, original, path, _ = review_fixture(directory)
            before = (attempt/'supervisor_result.json').read_bytes()
            effective, source = post.supervision_for_captions(attempt, original, path)
            self.assertTrue(effective['business_runtime_pass'])
            self.assertTrue(post.exit_evidence(effective)['confirmed_natural_exit'])
            self.assertFalse(original['business_runtime_pass'])
            self.assertEqual((attempt/'supervisor_result.json').read_bytes(), before)
            self.assertEqual(source['original_supervisor_exit_code'], 1)
            self.assertIn('原监督exit1', source['note'])

    def test_review_rejects_changed_source_script_or_escaping_binding(self):
        for change in ('result', 'script', 'escape', 'missing'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                attempt, original, path, review = review_fixture(directory)
                if change == 'result': (attempt/'result.json').write_text('changed')
                elif change == 'script': (attempt.parent/'repro/review_video_supervision.py').write_text('changed')
                elif change == 'escape':
                    outside = attempt.parent/'outside.json'; outside.write_text('outside')
                    review['raw_inputs_sha256']['../outside.json'] = hashlib.sha256(outside.read_bytes()).hexdigest()
                else: del review['raw_inputs_sha256']['result.json']
                path.write_text(json.dumps(review))
                with self.assertRaises(ValueError): post.supervision_for_captions(attempt, original, path)

    def test_review_rejects_changed_exit_extra_reclassification_and_wrong_log_line(self):
        for change in ('exit', 'extra_check', 'line'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                attempt, original, path, review = review_fixture(directory)
                if change == 'exit': review['target_exit_code'] = 1
                elif change == 'extra_check': review['completion_checks']['setup_mapping'] = False
                else: review['excluded_audio_notifications'][0]['text'] = '[Error] [gpu] DEVICE_REMOVED'
                path.write_text(json.dumps(review))
                with self.assertRaises(ValueError): post.supervision_for_captions(attempt, original, path)

    def test_terminal_after_last_sample_is_not_a_new_render(self):
        first = {'global_step': 4, 'simulation_time': 6/120}
        last = {'global_step': 9352, 'simulation_time': 9354/120}
        events = [{'global_step': 9352, 'event': 'last sample'}, {'global_step': 9353, 'event': 'terminal'}]
        aligned = post.align_events(events, first, 1/120, 2338/30, last=last)
        self.assertFalse(aligned[0]['after_last_recorded_sample'])
        self.assertTrue(aligned[1]['after_last_recorded_sample'])
        self.assertFalse(aligned[1]['after_recorded_video'])


if __name__ == '__main__':
    unittest.main()

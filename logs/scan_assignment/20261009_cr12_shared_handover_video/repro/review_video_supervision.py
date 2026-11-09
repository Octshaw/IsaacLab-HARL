"""CPU-only review of this run's exact INFO audio-notification false positive.

Never changes the original supervisor, result or logs and never starts an App.
Only the complete carb.audio.notify playback DEVICE_REMOVED information line
is excluded. Every other old native-fault match remains a blocking condition.
"""
from __future__ import annotations
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import re

SCRIPT = Path(__file__).with_name('supervise_cr12_handover_video.py')
spec = importlib.util.spec_from_file_location('_offline_video_predicates', SCRIPT)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
EXACT_AUDIO_INFO = re.compile(
    r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \[[\d,]+ms\] '
    r'\[Info\] \[carb\.audio\.notify\] audio device notification DEVICE_REMOVED '
    r'\{device = 0x[0-9a-fA-F]+, direction = playback, context = [0-9a-fA-F]+\}')


def exclude_exact_audio_info(rows):
    excluded, remaining = [], []
    for row in rows:
        text = row.get('text') if isinstance(row, dict) else None
        destination = excluded if isinstance(text, str) and EXACT_AUDIO_INFO.fullmatch(text) else remaining
        destination.append(copy.deepcopy(row))
    return excluded, remaining


def reclassify(entry, original, attempt, native_rows):
    excluded, remaining = exclude_exact_audio_info(native_rows)
    reviewed = copy.deepcopy(original)
    reviewed['native_fault_evidence'] = remaining
    checks = s.old.completion_checks(entry, reviewed, attempt)
    contact = s.contact.contact_runtime_checks(entry)
    recording = s.recording_checks(entry, attempt)
    process = bool(original.get('process_exit_pass') is True
        and type(original.get('target_exit_code')) is int and original['target_exit_code'] == 0
        and type(original.get('conda_exit_code')) is int and original['conda_exit_code'] == 0
        and original.get('all_owned_processes_exited') is True
        and not original.get('remaining_owned_pids', [])
        and original.get('console_drain_complete') is True
        and original.get('timed_out') is False and original.get('termination_requested') is False
        and original.get('supervisor_errors') == [])
    business = bool(all(checks.values()) and contact['complete'] is True and process
        and not remaining and original.get('input_code_unchanged') is True
        and original.get('layer_checks', {}).get('level_0_config_isolation') is True
        and original.get('gui_startup_diagnostics_pass') is True)
    record = all(recording.values())
    return dict(completion_checks=checks, contact_runtime_checks=contact, recording_checks=recording,
        process_exit_pass=process, business_runtime_pass=business, recording_runtime_pass=record,
        video_runtime_pass=business and record,
        excluded_audio_notifications=excluded, remaining_native_fault_evidence=remaining,
        classification='CR12_SHARED_HANDOVER_VIDEO_OFFLINE_REVIEW_PASS' if business and record else
                       'CR12_SHARED_HANDOVER_VIDEO_OFFLINE_REVIEW_FAIL')


def review(attempt, original_supervisor_exit_code):
    attempt = Path(attempt).resolve()
    if attempt != (s.OUTPUT_ROOT/'attempt_01').resolve():
        raise ValueError('Only this completed observation attempt is in scope')
    output = attempt/'supervisor_offline_review.json'
    if output.exists(): raise FileExistsError('An existing offline review cannot be overwritten')
    entry, original = s.strict_json(attempt/'result.json'), s.strict_json(attempt/'supervisor_result.json')
    kit = Path(original['kit_log']['destination']).resolve()
    if kit.parent != attempt or not kit.is_file(): raise ValueError('Missing same-run owned Kit copy')
    logs = [attempt/'console.log', kit]
    native = s.base.native_fault_evidence(logs)
    if native != original.get('native_fault_evidence'):
        raise ValueError('Rescanned native evidence differs from the saved original evidence')
    before_checks = s.old.completion_checks(entry, original, attempt)
    if before_checks != original.get('completion_checks'):
        raise ValueError('Original frozen completion predicate no longer reproduces original checks')
    preflight = s.strict_json(attempt/'preflight.json')
    for name, digest in preflight['code_sha256'].items():
        s.checked_evidence(dict(path=name, sha256=digest))
    files = {attempt/name for name in ('result.json', 'supervisor_result.json', 'command.json',
        'preflight.json', 'config_runtime_summary.json', 'source_private_config_summary.json')}
    files.update(logs)
    for row in entry['requests']:
        directory = s.base.request_directory(attempt, row)
        files.add(directory/'capture_metadata.json')
        if row.get('artifact_saved') is True: files.add(directory/'camera_rgba.png')
    files.update(Path(entry['visual_recording'][key]).resolve()
                 for key in ('raw_path', 'frame_log_path', 'setup_preview_path'))
    if not all(path.is_file() and path.resolve().is_relative_to(attempt) for path in files):
        raise ValueError('Review input is missing or outside this attempt')
    hashes = {path.relative_to(attempt).as_posix(): s.sha256(path) for path in sorted(files)}
    result = reclassify(entry, original, attempt, native)
    changes = {key: {'before': before_checks[key], 'after': result['completion_checks'][key]}
               for key in before_checks if before_checks[key] != result['completion_checks'][key]}
    if result['video_runtime_pass'] and (changes != {'work_and_exit': {'before': False, 'after': True}}
            or len(result['excluded_audio_notifications']) != 2
            or len({row['text'] for row in result['excluded_audio_notifications']}) != 1):
        raise ValueError('This review is limited to the one duplicated audio notification false positive')
    if type(original_supervisor_exit_code) is not int or original_supervisor_exit_code != 1:
        raise ValueError('Preserve the parent-observed original supervisor exit1')
    result.update(task=s.TASK, attempt=attempt.name, reviewed_at=s.now(), no_app_started=True,
        original_supervisor_exit_code=original_supervisor_exit_code,
        original_supervisor_exit_code_source='Parent observed completed supervisor tool exit1; its unchanged main also returns1 when video_runtime_pass=false',
        original_classification=original['classification'],
        original_video_runtime_pass=original['video_runtime_pass'], original_completion_checks=before_checks,
        changed_completion_checks=changes, original_evidence_unchanged=True, raw_inputs_sha256=hashes,
        review_script_sha256=s.sha256(Path(__file__)), frozen_runtime_code_verified=True,
        scope='Only exact complete INFO carb.audio.notify playback DEVICE_REMOVED notification excluded; all business/contact/recording predicates reused',
        raw_runtime_budget=copy.deepcopy(original.get('budget_after')),
        target_exit_code=original['target_exit_code'], conda_exit_code=original['conda_exit_code'],
        all_owned_processes_exited=original['all_owned_processes_exited'],
        timed_out=original['timed_out'], termination_requested=original['termination_requested'],
        review_video_status='Separate offline postprocessing; this review neither creates nor qualifies the review MP4')
    if any(s.sha256(attempt/name) != digest for name, digest in hashes.items()):
        raise RuntimeError('Original input changed during offline review')
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False); stream.write('\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt-dir', type=Path, required=True)
    parser.add_argument('--original-supervisor-exit-code', type=int, choices=(1,), required=True)
    args = parser.parse_args()
    result = review(args.attempt_dir, args.original_supervisor_exit_code)
    print(json.dumps({key: result[key] for key in ('classification', 'video_runtime_pass',
        'original_supervisor_exit_code', 'changed_completion_checks', 'no_app_started')}))
    return 0 if result['video_runtime_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

"""One explicitly selected video observation; two Apps maximum, no retry loop.

Reuse the committed owned Job, byte drain, private-config preparation and full
shared-handover completion predicate. Importing creates no process or handle.
The recording outcome is separate from the unchanged business outcome.
"""
from __future__ import annotations

import argparse
import copy
import ctypes
from ctypes import wintypes
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]
CONTACT_PATH = REPO_ROOT/'logs/scan_assignment/20261009_cr12_contact_precision_retest/repro/supervise_cr12_contact_retest.py'
spec = importlib.util.spec_from_file_location('_video_committed_contact_tools', CONTACT_PATH)
contact = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contact)
old, base, profile = contact.old, contact.base, contact.profile
OUTPUT_ROOT = REPO_ROOT/'logs/scan_assignment/20261009_cr12_shared_handover_video'
TASK = 'cr12_shared_handover_video'
ACCEPTED_HEAD = 'b8c04d87db4eb720e845b4ebe794761f44d59ea5'
CASE, ENTRY = old.CASE, old.ENTRY
CONDA, ENV_PREFIX = old.CONDA, old.ENV_PREFIX
FFMPEG = Path(ENV_PREFIX)/'Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
PASS_LABEL = 'CR12_SHARED_HANDOVER_VIDEO_RUNTIME_PASS'
REQUIRED_CHECKS = frozenset(('video_helper_cpu', 'video_hooks_cpu', 'video_supervisor_cpu',
                             'encoder_cpu', 'syntax_checks', 'no_runtime_started'))
PROFILE_PATH = 'scripts/environments/_cr12_shared_task_profile.py'
sha256, write_json, now = old.sha256, old.write_json, old.now
_original_finish = contact._old_finish
_original_verify = contact._old_verify_pre_popen
_original_build = base.build_command
_ACTIVE_PREFLIGHT = _ACTIVE_ATTEMPT = None


def strict_json(path):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result: raise ValueError('Duplicate JSON key: '+key)
            result[key] = value
        return result
    def nonfinite(value): raise ValueError('Nonfinite JSON: '+value)
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=pairs,
                      parse_constant=nonfinite)


def current_head():
    return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO_ROOT,
        check=True, capture_output=True, text=True, timeout=10).stdout.strip()


def required_code_paths():
    return {ENTRY, 'scripts/environments/run_cr12_single_view_capture.py',
        'scripts/environments/_cr12_lifecycle_host.py',
        'scripts/environments/_cr12_visual_recording.py', PROFILE_PATH,
        Path(__file__).relative_to(REPO_ROOT).as_posix(),
        (OUTPUT_ROOT/'repro/prepare_video_preflight.py').relative_to(REPO_ROOT).as_posix(),
        CONTACT_PATH.relative_to(REPO_ROOT).as_posix(),
        contact.OLD_PATH.relative_to(REPO_ROOT).as_posix(),
        old.BASE_PATH.relative_to(REPO_ROOT).as_posix(),
        base.PREPARE_HELPER.relative_to(REPO_ROOT).as_posix()}


def checked_evidence(item):
    return contact.checked_evidence(item)


def shared_preflight():
    if _ACTIVE_PREFLIGHT is None or _ACTIVE_ATTEMPT is None:
        raise ValueError('Select this task attempt and its CPU preflight')
    path = Path(_ACTIVE_PREFLIGHT).resolve()
    expected = OUTPUT_ROOT/'repro'/('preflight_'+_ACTIVE_ATTEMPT.name+'.json')
    if path != expected.resolve(): raise ValueError('Wrong attempt preflight')
    value = strict_json(path)
    checks, code = value.get('checks'), value.get('code_sha256')
    if (value.get('task') != TASK or value.get('attempt') != _ACTIVE_ATTEMPT.name
            or value.get('accepted_head') != ACCEPTED_HEAD or current_head() != ACCEPTED_HEAD
            or value.get('all_passed') is not True or not isinstance(checks, dict)
            or not REQUIRED_CHECKS <= checks.keys() or any(v is not True for v in checks.values())
            or not isinstance(code, dict) or not required_code_paths() <= code.keys()):
        raise ValueError('Missing passing observation CPU evidence or changed accepted HEAD')
    for path_name, digest in code.items(): checked_evidence(dict(path=path_name, sha256=digest))
    cpu = strict_json(checked_evidence(value['cpu_evidence']))
    if cpu.get('all_passed') is not True or cpu.get('checks') != checks:
        raise ValueError('CPU evidence disagrees with preflight')
    encoder = value.get('encoder', {})
    if (Path(encoder.get('path', '')).resolve() != FFMPEG.resolve()
            or not FFMPEG.is_file() or sha256(FFMPEG) != encoder.get('sha256')):
        raise ValueError('The existing approved encoder input changed')
    if value.get('frozen_contract_sha256') != code[PROFILE_PATH]:
        raise ValueError('Missing fixed business/physics profile identity')
    if _ACTIVE_ATTEMPT.name == 'attempt_02':
        previous = strict_json(OUTPUT_ROOT/'attempt_01/preflight.json')
        if previous.get('frozen_contract_sha256') != value['frozen_contract_sha256']:
            raise ValueError('A recording repair cannot change the physical profile')
    return path, value


def build_command(attempt, case):
    if case != CASE: raise ValueError('Only shared_cancel_clear_handover is authorized')
    command = _original_build(attempt, case)
    command[-1:-1] = ['--record-handover-video', '--recording-ffmpeg', str(FFMPEG)]
    return command


def verify_ready_attempt(attempt):
    if (attempt.parent != OUTPUT_ROOT.resolve() or attempt.name not in ('attempt_01', 'attempt_02')
            or not attempt.is_dir()): raise ValueError('Wrong observation attempt')
    if any((attempt/name).exists() for name in base.RESERVED_OUTPUTS):
        raise FileExistsError('Existing runtime evidence cannot be overwritten')
    for name in ('preflight.json', base.SUMMARY_NAME, 'private_config/user.config.json'):
        if not (attempt/name).is_file(): raise ValueError('Missing prepared input: '+name)
    if (attempt/'private_config/user.config.json').resolve().parent != attempt/'private_config':
        raise ValueError('Private config escaped this attempt')


def verify_pre_popen(attempt):
    if attempt.name == 'attempt_02':
        previous = strict_json(OUTPUT_ROOT/'attempt_01/supervisor_result.json')
        if (previous.get('all_owned_processes_exited') is not True
                or previous.get('remaining_owned_pids', []) or previous.get('video_runtime_pass') is True):
            raise ValueError('Previous attempt is active or already complete')
        for pid in previous.get('seen_owned_pids', []):
            if not contact.owned_pid_exited(pid): raise ValueError('Previous owned PID still alive')
    return _original_verify(attempt)


def integer(value, low=0, high=None):
    return type(value) is int and value >= low and (high is None or value <= high)


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def recording_checks(entry, attempt):
    checks = dict(recorded=False, ready_at_first_claim=False, fixed_format=False,
                  frame_accounting=False, timeline=False, artifacts=False)
    try:
        video = entry['visual_recording']
        checks['recorded'] = bool(video.get('enabled') is True and video.get('status') == 'RECORDED'
            and video.get('complete') is True and video.get('errors') == []
            and video.get('encoder_exit_code') == 0 and type(video.get('encoder_exit_code')) is int
            and not video.get('hook_failure'))
        checks['ready_at_first_claim'] = bool(entry.get('visual_recording_ready_at_first_claim') is True
            and video.get('first_frame_ready') is True)
        checks['fixed_format'] = all(type(video.get(k)) is int and video[k] == v
            for k, v in (('width', 1280), ('height', 720), ('fps', 30), ('sample_stride', 4)))
        requested, completed, encoded = (video[k] for k in ('requested_frames', 'completed_frames', 'encoded_frames'))
        repeats, missing, leading = (video[k] for k in
            ('repeated_hold_frames', 'missing_frames', 'leading_unavailable_frames'))
        checks['frame_accounting'] = bool(all(integer(v) for v in (requested, completed, encoded, repeats, missing, leading))
            and requested > 0 and encoded > 0 and encoded+leading == requested
            and encoded-repeats <= completed <= requested and missing == repeats+leading
            and missing <= 3 and integer(video.get('max_consecutive_missing'), 0, 2))
        first, last, total = video['first_global_step'], video['last_global_step'], entry['completed_physics_steps']
        begin, end, duration = (video[k] for k in ('first_simulation_time', 'last_simulation_time', 'video_duration_s'))
        checks['timeline'] = bool(integer(total, 1, profile.TOTAL_CONTROLLED_MAX_STEPS)
            and integer(first, 0, total) and integer(last, first, total)
            and first == 4*(leading+1) and first <= profile.SETUP_MAX_STEPS
            and requested == total//4 and 0 <= total-last < 4 and last-first == (encoded-1)*4
            and all(finite(v) for v in (begin, end, duration)) and end >= begin
            and abs(end-begin-(last-first)/120) <= 1e-4
            and abs(duration-encoded/30) <= 1e-8)
        expected = dict(raw_path='shared_handover_raw.mp4', frame_log_path='viewport_frames.jsonl',
                        setup_preview_path='setup_preview.png')
        paths = {key: Path(video[key]).resolve() for key in expected}
        checks['artifacts'] = bool(all(path.parent == (attempt/'video').resolve()
            and path.name == expected[key] and path.is_file() and path.stat().st_size > 0
            for key, path in paths.items()))
    except (KeyError, TypeError, ValueError, OSError, AttributeError): pass
    return checks


def extend_result(entry, result, attempt):
    result['contact_runtime_checks'] = contact.contact_runtime_checks(entry)
    result['business_runtime_pass'] = bool(result.get('integration_runtime_pass') is True
                                         and result['contact_runtime_checks']['complete'] is True)
    # This field retains business/exit meaning even when an auxiliary video fails.
    result['integration_runtime_pass'] = result['business_runtime_pass']
    result['recording_checks'] = recording_checks(entry, attempt)
    result['recording_runtime_pass'] = all(result['recording_checks'].values())
    result['video_runtime_pass'] = bool(result['business_runtime_pass'] and result['recording_runtime_pass'])
    result['classification'] = (PASS_LABEL if result['video_runtime_pass'] else
        'RECORDING_FAILED_BUSINESS_PASS' if result['business_runtime_pass'] else
        'CR12_SHARED_HANDOVER_VIDEO_ATTEMPT_FAILED')
    result['review_video_status'] = 'OFFLINE_POSTPROCESSING_PENDING'
    result.setdefault('validation_layers', {}).update(
        CONTACT_RUNTIME_FRESHNESS='PASS' if result['contact_runtime_checks']['complete'] else 'FAIL',
        OBSERVATION_RECORDING='PASS' if result['recording_runtime_pass'] else 'FAIL')
    result['app_attempt_counted'] = contact.app_counted(result)
    before = result.get('budget_before', {})
    result['budget_after'] = {**before, 'automatic_apps': before.get('automatic_apps', 0)+int(result['app_attempt_counted'])}
    return result


def finish_result(entry, result, attempt, config_pre, source_tree, private_tree):
    writer = old.write_json
    def defer(path, value):
        if Path(path) != attempt/'supervisor_result.json': writer(path, value)
    try:
        old.write_json = defer
        _original_finish(entry, result, attempt, config_pre, source_tree, private_tree)
    except BaseException as exc:
        result.setdefault('supervisor_errors', []).append('final classification: '+repr(exc))
        result['integration_runtime_pass'] = False
    finally:
        old.write_json = writer
    extend_result(entry if isinstance(entry, dict) else {}, result, attempt)
    write_json(attempt/'supervisor_result.json', result)


def retry_safety(entry, result):
    """Only an evidenced observation-local fault; never safety/native failure."""
    if (result.get('all_owned_processes_exited') is not True or result.get('remaining_owned_pids', [])
            or result.get('native_fault_evidence') != [] or result.get('timed_out') is not False
            or result.get('termination_requested') is not False or result.get('process_exit_pass') is not True
            or result.get('supervisor_errors') != [] or result.get('video_runtime_pass') is True
            or result.get('input_code_unchanged') is not True
            or result.get('layer_checks', {}).get('level_0_config_isolation') is not True):
        return False
    failures = entry.get('failures')
    if not isinstance(failures, list) or entry.get('secondary_failures') != []: return False
    observation_errors = json.dumps(entry.get('visual_recording', {}), ensure_ascii=False)
    if re.search(r'(?i)(0xc0000005|access violation|device (?:removed|lost)|gpu (?:fault|crash)|'
                 r'cuda[^\n]*(?:error|fail)|native[^\n]*(?:invalid|fault|crash))', observation_errors):
        return False
    if result.get('business_runtime_pass') is True:
        return failures == [] and result.get('recording_runtime_pass') is False
    if not failures or entry.get('authority_claims') not in ([], None): return False
    return bool(all(isinstance(row, dict) and row.get('category') in
        ('recording_preclaim', 'recording_preparation') for row in failures)
        and integer(entry.get('completed_physics_steps'), 0, profile.SETUP_MAX_STEPS))


def validate_repair(path, previous, preflight):
    if path is None: raise ValueError('A second App requires explicit local video repair evidence')
    path = Path(path).resolve()
    if path != (OUTPUT_ROOT/'repro/repair_attempt_02.json').resolve(): raise ValueError('Wrong repair evidence path')
    value = strict_json(path)
    fix, cpu = value.get('fix', {}), value.get('cpu_validation', {})
    if (value.get('previous_attempt') != 'attempt_01' or value.get('requires_new_app') is not True
            or value.get('offline_repair_possible') is not False
            or value.get('usable_complete_motion_footage') is not False
            or value.get('within_authorized_scope') is not True
            or value.get('unresolved_safety_or_semantic_issue') is not False
            or value.get('failure_kind') not in ('recording_view', 'recording_capture', 'recording_encoder', 'recording_wiring')
            or not isinstance(value.get('cause'), str) or not value['cause'].strip()
            or fix.get('restores_existing_contract') is not True or not fix.get('symbols')
            or not fix.get('changed_files') or cpu.get('passed') is not True or not cpu.get('command')):
        raise ValueError('Missing scoped repair proof or an offline repair remains available')
    evidence = value.get('direct_evidence')
    if not isinstance(evidence, list): raise ValueError('Direct evidence required')
    checked = {checked_evidence(item) for item in evidence}
    if not {(previous/name).resolve() for name in ('result.json', 'supervisor_result.json')} <= checked:
        raise ValueError('Repair must bind both exact previous result files')
    checked_evidence(cpu)
    prior = strict_json(previous/'preflight.json')['code_sha256']
    current = preflight['code_sha256']
    changed = {key for key in prior.keys() | current.keys() if prior.get(key) != current.get(key)}
    allowed = {ENTRY, 'scripts/environments/run_cr12_single_view_capture.py',
        'scripts/environments/_cr12_lifecycle_host.py', 'scripts/environments/_cr12_visual_recording.py',
        Path(__file__).relative_to(REPO_ROOT).as_posix(),
        (OUTPUT_ROOT/'repro/prepare_video_preflight.py').relative_to(REPO_ROOT).as_posix()}
    if not changed or not changed <= allowed or not changed <= set(fix['changed_files']):
        raise ValueError('Unchanged rerun or non-observation input changes are forbidden')
    return {**value, 'evidence_sha256': sha256(path), 'changed_direct_inputs': sorted(changed)}


def budget_for_attempt(attempt, case, *, preflight=None, repair=None, pid_exited=contact.owned_pid_exited):
    attempt = Path(attempt).resolve()
    if (case != CASE or attempt.parent != OUTPUT_ROOT.resolve()
            or attempt.name not in ('attempt_01', 'attempt_02')):
        raise ValueError('Only this task attempt_01/02 is authorized')
    if attempt.exists(): raise FileExistsError('Fresh output and private config required')
    index = int(attempt.name[-2:])
    dirs = sorted(p.name for p in OUTPUT_ROOT.glob('attempt_*') if p.is_dir())
    if dirs != [f'attempt_{i:02d}' for i in range(1, index)]: raise ValueError('Attempts must be sequential')
    counted, fix = 0, None
    if index == 2:
        previous = OUTPUT_ROOT/'attempt_01'
        result, entry = strict_json(previous/'supervisor_result.json'), strict_json(previous/'result.json')
        if not retry_safety(entry, result): raise ValueError('Previous result forbids another App')
        if not result.get('ended_at') or not result.get('seen_owned_pids'): raise ValueError('Owned exit evidence missing')
        for pid in result['seen_owned_pids']:
            if not pid_exited(pid): raise ValueError('Previous owned PID remains alive')
        counted = int(contact.app_counted(result))
        fix = validate_repair(repair, previous, preflight)
    elif repair is not None: raise ValueError('Primary App is not a repair')
    return dict(task=TASK, max_apps=2, automatic_apps=counted, explicit_attempt=index,
        max_repair_retries=1, automatic_retry=False, retry_evidence=fix,
        app_limit_seconds=180, total_limit_seconds=2400)


def acquire_run_lock():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]; kernel.CloseHandle.restype = wintypes.BOOL
    ctypes.set_last_error(0)
    handle = kernel.CreateMutexW(None, False, 'Local\\IsaacLabHARL_CR12_20261009_SharedVideo_Runtime')
    error = ctypes.get_last_error()
    if not handle: raise ctypes.WinError(error)
    if error == 183:
        kernel.CloseHandle(handle)
        raise RuntimeError('Another supervisor owns this observation task')
    return kernel, handle


# Only references in privately loaded tool modules change; old source/evidence
# and the original completion/Job/drain implementations remain untouched.
old.OUTPUT_ROOT, old.TASK = OUTPUT_ROOT, TASK
old.shared_preflight, old.finish_result = shared_preflight, finish_result
old.verify_pre_popen, old.build_command = verify_pre_popen, build_command
base.OUTPUT_ROOT, base.shared_preflight = OUTPUT_ROOT, shared_preflight
base.verify_ready_attempt = verify_ready_attempt


def main():
    global _ACTIVE_PREFLIGHT, _ACTIVE_ATTEMPT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt-dir', type=Path, required=True)
    parser.add_argument('--integration-case', choices=(CASE,), default=CASE)
    parser.add_argument('--preflight', type=Path, required=True)
    parser.add_argument('--repair-evidence', type=Path)
    args = parser.parse_args()
    if (os.name != 'nt' or Path.cwd().resolve() != REPO_ROOT
            or Path(sys.executable).resolve() != (Path(ENV_PREFIX)/'python.exe').resolve()
            or sys.flags.utf8_mode != 1): parser.error('Use repository, harl Python, Windows and UTF8')
    _ACTIVE_ATTEMPT, _ACTIVE_PREFLIGHT = args.attempt_dir.resolve(), args.preflight
    kernel, lock = acquire_run_lock()
    try:
        _, preflight = shared_preflight()
        budget = budget_for_attempt(_ACTIVE_ATTEMPT, args.integration_case, preflight=preflight, repair=args.repair_evidence)
        base.prepare_attempt(_ACTIVE_ATTEMPT)
        verify_pre_popen(_ACTIVE_ATTEMPT)
        old.supervise(_ACTIVE_ATTEMPT, args.integration_case,
            'Explicit bounded spectator video observation; no automatic retry', budget)
        result = strict_json(_ACTIVE_ATTEMPT/'supervisor_result.json')
        print(json.dumps({key: result[key] for key in
            ('classification', 'business_runtime_pass', 'recording_runtime_pass', 'video_runtime_pass')}))
        return 0 if result['video_runtime_pass'] else 1
    finally:
        kernel.CloseHandle(lock)


if __name__ == '__main__':
    raise SystemExit(main())

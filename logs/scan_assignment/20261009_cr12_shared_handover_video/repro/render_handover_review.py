"""Offline captions/decoding for this attempt only. Never imports or starts Isaac."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import time
import unicodedata


def run(command, *, cwd, log_name):
    started = time.monotonic()
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=600)
    (cwd / log_name).write_text(result.stdout + '\n' + result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'{log_name}: FFmpeg exit {result.returncode}')
    return result.stdout, time.monotonic()-started


def ass_time(seconds):
    centis = max(0, int(math.ceil(seconds*100-1e-7)))
    return f'{centis//360000}:{centis//6000%60:02d}:{centis//100%60:02d}.{centis%100:02d}'


def events_from_result(result):
    """Read actual event/claim records; no expected tick constants."""
    events = []
    def add(step, name, rank):
        if type(step) is not int or step < 0:
            raise ValueError('Event needs a real nonnegative integer global step')
        events.append({'global_step': step, 'event': name, 'causal_rank': rank})
    setup = result.get('shared_handover', {}).get('setup') or {}
    if setup.get('status') == 'SETUP_HOLD_READY':
        add(setup['ticks'], '初始化保持完成', 10)
    elif setup.get('status') == 'SETUP_HOLD_FAIL' and 'ticks' in setup:
        add(setup['ticks'], '初始化保持失败', 10)
    for claim in result.get('authority_claims', []):
        role = 'A' if claim['robot_id'] == 0 else 'B'
        add(claim['global_start_step'], f'{role}认领同一任务并开始接近', 20 if role == 'A' else 60)
    for request in result.get('requests', []):
        role = 'A' if request['robot_id'] == 0 else 'B'
        base_rank = 20 if role == 'A' else 60
        labels = {'pose_reached': '到位', 'capture_on': '开启本次扫描采集',
                  'cancel_requested': '无数据取消', 'request_off': '请求关闭相机',
                  'data_acquired': '实际取得本次RGBA'}
        ranks = {'pose_reached': 1, 'capture_on': 2, 'cancel_requested': 3,
                 'data_acquired': 4, 'request_off': 5}
        for event in request['events']:
            if event['event'] in labels:
                add(event['global_step'], role + labels[event['event']], base_rank+ranks[event['event']])
            if event['event'] == 'request_terminal':
                confirmed = (event.get('state') in ('FAILED_OFF', 'SUCCEEDED_OFF')
                    and (request.get('request') or {}).get('off_confirmed') is True
                    and (request.get('off_confirmation') or {}).get('confirmed') is True)
                add(event['global_step'], role + ('相机OFF确认' if confirmed else '请求结束，OFF未证实'), base_rank+6)
        for phase in request.get('execution_phases', []):
            label = {'RETREATING_BOUND': 'A保留claim开始实际退出',
                     'CLEAR_HOLD_READY': 'A实际fixed clear成立'}.get(phase['phase'])
            if label and role == 'A':
                add(phase['global_step'], label, 30 if phase['phase'] == 'RETREATING_BOUND' else 40)
        if request.get('retired_after_receipt'):
            receipt = request.get('authority_receipt') or {}
            valid = (receipt.get('robot_id') == request['robot_id'] and
                receipt.get('outcome') == ('cancelled' if role == 'A' else 'completed') and
                receipt.get('acquired') is (role == 'B'))
            if valid:
                add(request['receipt_then_retire_step'],
                    'A任务释放R／receipt后退役' if role == 'A' else 'B完成C／receipt后退役',
                    50 if role == 'A' else 70)
    host = result.get('host_summary') or {}
    if host.get('terminal_finished') is True:
        add(host['global_physics_ticks'], '共同terminal／逻辑rebuild完成', 80)
        transport = result.get('terminal_transport') or {}
        if transport.get('ack_completed') is True and transport.get('pending_slots_after_facade') == 0:
            add(host['global_physics_ticks'], 'facade ACK完成', 81)
    # Same-clock control boundaries still have an actual causal order: R/retire
    # precedes B claim. Grouped result arrays alone do not preserve that order.
    return sorted(events, key=lambda e: (e['global_step'], e['causal_rank']))


def frame_timeline(rows):
    frames = [row for row in rows if row.get('encoded') is True]
    if len(frames) < 2:
        raise ValueError('Need at least two actual encoded simulation slots')
    first, last = frames[0]['request_context'], frames[-1]['request_context']
    t0, step0 = first['simulation_time'], first['global_step']
    if type(step0) is not int or not math.isfinite(t0):
        raise ValueError('Invalid first recording context')
    for index, row in enumerate(frames):
        context = row['request_context']
        if (row.get('frame_index') != index or row.get('pts_seconds') != index/30
                or type(context['global_step']) is not int or context['global_step'] != step0+4*index
                or not math.isfinite(context['simulation_time'])):
            raise ValueError('Recorded frame order/PTS/slots would compress or reorder time')
        if index and not math.isclose(context['simulation_time']-frames[index-1]['request_context']['simulation_time'],
                                      4/120, rel_tol=0., abs_tol=1e-8):
            raise ValueError('Nonuniform recorded physics time')
    dt = (last['simulation_time']-t0)/(last['global_step']-step0)
    return frames, first, last, dt, len(frames)/30


def align_events(events, first, dt, duration, *, last=None):
    aligned = []
    for source in events:
        event = dict(source)
        relative = (event['global_step']-first['global_step'])*dt
        event.update(simulation_time=first['simulation_time']+relative, video_time_seconds=max(0, relative),
            subtitle_start_seconds=max(0, math.ceil(relative*30-1e-7)/30),
            before_first_recorded_sample=relative < 0, after_recorded_video=relative >= duration,
            after_last_recorded_sample=None if last is None else event['global_step'] > last['global_step'],
            precision_note='Aligned no earlier than event on the 30 fps request timeline; exposure tick not exposed')
        aligned.append(event)
    return aligned


def exit_evidence(supervisor):
    checks = {'owned_exit': supervisor.get('all_owned_processes_exited') is True,
              'no_remaining_pids': supervisor.get('remaining_owned_pids') == [],
              'target_exit_zero': type(supervisor.get('target_exit_code')) is int and supervisor['target_exit_code'] == 0,
              'conda_exit_zero': type(supervisor.get('conda_exit_code')) is int and supervisor['conda_exit_code'] == 0,
              'not_timed_out': supervisor.get('timed_out') is False,
              'not_terminated': supervisor.get('termination_requested') is False,
              'process_exit_pass': supervisor.get('process_exit_pass') is True,
              'work_and_exit': (supervisor.get('completion_checks') or {}).get('work_and_exit') is True}
    return {'confirmed_natural_exit': all(checks.values()), 'checks': checks,
            'target_exit_code': supervisor.get('target_exit_code'), 'conda_exit_code': supervisor.get('conda_exit_code')}


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def supervision_for_captions(attempt, original, review_path=None):
    """Explicit, source-bound offline correction; never rewrites raw supervision."""
    if review_path is None:
        return original, {'source': 'original_supervisor_result', 'review_enabled': False}
    attempt, review_path = Path(attempt).resolve(strict=True), Path(review_path).resolve(strict=True)
    if review_path.parent != attempt or review_path.name != 'supervisor_offline_review.json':
        raise ValueError('Offline review must be the explicit review of this same attempt')
    review = json.loads(review_path.read_text(encoding='utf-8'))
    required = {'result.json', 'supervisor_result.json', 'console.log', 'preflight.json',
                'video/shared_handover_raw.mp4', 'video/viewport_frames.jsonl'}
    inputs = review.get('raw_inputs_sha256')
    if (review.get('task') != 'cr12_shared_handover_video' or review.get('attempt') != attempt.name
            or review.get('classification') != 'CR12_SHARED_HANDOVER_VIDEO_OFFLINE_REVIEW_PASS'
            or any(review.get(key) is not True for key in ('original_evidence_unchanged', 'no_app_started',
                'frozen_runtime_code_verified', 'business_runtime_pass', 'recording_runtime_pass',
                'video_runtime_pass', 'process_exit_pass'))
            or review.get('remaining_native_fault_evidence') != []
            or not isinstance(inputs, dict) or not required <= inputs.keys()
            or not any(Path(key).name.startswith('kit_') and key.endswith('.log') for key in inputs)):
        raise ValueError('Incomplete or incompatible offline review')
    for relative, digest in inputs.items():
        path = (attempt/relative).resolve(strict=True)
        if (Path(relative).is_absolute() or not path.is_relative_to(attempt)
                or not isinstance(digest, str) or re.fullmatch('[0-9a-f]{64}', digest) is None
                or file_sha256(path) != digest):
            raise ValueError('Offline review source binding differs: '+str(relative))
    raw_original = json.loads((attempt/'supervisor_result.json').read_text(encoding='utf-8'))
    if raw_original != original:
        raise ValueError('Supplied original supervision is not the bound raw file')
    script = attempt.parent/'repro/review_video_supervision.py'
    if file_sha256(script) != review.get('review_script_sha256'):
        raise ValueError('Offline review implementation changed after review')
    original_checks = original.get('completion_checks') or {}
    expected_checks = {**original_checks, 'work_and_exit': True}
    if (review.get('original_classification') != original.get('classification')
            or review.get('original_video_runtime_pass') is not original.get('video_runtime_pass')
            or review.get('original_completion_checks') != original_checks
            or review.get('completion_checks') != expected_checks
            or any(value is not True for value in expected_checks.values())
            or review.get('changed_completion_checks') != {'work_and_exit': {'before': False, 'after': True}}
            or original_checks.get('work_and_exit') is not False
            or review.get('original_supervisor_exit_code') != 1):
        raise ValueError('Offline review changes more than the documented audio false positive')
    for key in ('target_exit_code', 'conda_exit_code', 'all_owned_processes_exited', 'timed_out', 'termination_requested'):
        if type(review.get(key)) is not type(original.get(key)) or review.get(key) != original.get(key):
            raise ValueError('Review exit facts differ from original supervision: '+key)
    exclusions = review.get('excluded_audio_notifications')
    if not isinstance(exclusions, list) or not exclusions:
        raise ValueError('Missing the exact excluded audio notification evidence')
    for row in exclusions:
        path = Path(row['path']).resolve(strict=True)
        if not path.is_relative_to(attempt) or path.relative_to(attempt).as_posix() not in inputs:
            raise ValueError('Unbound audio notification log')
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
        number = row.get('line')
        if (type(number) is not int or not 1 <= number <= len(lines) or lines[number-1] != row.get('text')
                or re.search(r'\[Info\]\s+\[carb\.audio\.notify\].*audio device notification DEVICE_REMOVED', row['text']) is None):
            raise ValueError('Excluded audio notification does not match its bound log line')
    effective = dict(original)
    for key in ('business_runtime_pass', 'recording_runtime_pass', 'video_runtime_pass',
                'process_exit_pass', 'completion_checks'):
        effective[key] = review[key]
    note = '原监督exit1：音频通知误匹配GPU故障；离线复核修正，原记录保留'
    return effective, {'source': 'explicit_supervision_offline_review', 'review_enabled': True,
        'review_path': str(review_path), 'review_sha256': file_sha256(review_path),
        'review_script_path': str(script), 'bound_input_count': len(inputs),
        'original_classification': original.get('classification'), 'original_supervisor_exit_code': 1,
        'review_classification': review['classification'], 'note': note}


def recent_caption(events):
    text = '刚发生（日志，无额外停顿）：'+'；'.join(f"{e['event']} [step {e['global_step']}]" for e in events)
    units = lambda s: sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in s)
    if units(text) <= 116:
        return text
    halfway, total = units(text)/2, 0
    split = 0
    for split, character in enumerate(text, 1):
        total += units(character)
        if total >= halfway:
            break
    separators = [index+1 for index, character in enumerate(text) if character == '；']
    if separators:
        split = min(separators, key=lambda at: abs(units(text[:at])-halfway))
    left, right = text[:split], text[split:]
    font = min(18, max(8, int(18*116/max(units(left), units(right)))))
    return '{\\fs'+str(font)+'}'+left+'\\N'+right


def decoded_metadata(log):
    """Parse the input stream announced by the already bounded full decode."""
    lines = [line for line in log.splitlines() if re.search(r'Stream #0:\d+.*Video:', line)]
    if not lines:
        raise ValueError('FFmpeg did not identify an input video stream')
    line = lines[0]
    codec = re.search(r'Video:\s*([^ ,]+)', line)
    size = re.search(r'\b(\d{2,5})x(\d{2,5})\b', line)
    fps = re.search(r'([\d.]+)\s+fps\b', line)
    duration = re.search(r'Duration:\s*(\d+):(\d+):([\d.]+)', log)
    if not all((codec, size, fps, duration)):
        raise ValueError('Missing actual codec/size/fps/duration in FFmpeg input metadata')
    return {'codec': codec.group(1), 'size': [int(size.group(1)), int(size.group(2))],
            'fps': float(fps.group(1)), 'duration': int(duration.group(1))*3600+int(duration.group(2))*60+float(duration.group(3))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--attempt-dir', type=Path, required=True)
    parser.add_argument('--ffmpeg', type=Path, required=True)
    parser.add_argument('--supervision-review', type=Path, default=None,
                        help='Explicit immutable source-bound offline supervision correction for captions only')
    args = parser.parse_args()
    attempt, exe = args.attempt_dir.resolve(strict=True), args.ffmpeg.resolve(strict=True)
    video = attempt / 'video'
    raw, review = video/'shared_handover_raw.mp4', video/'shared_handover_review.mp4'
    if review.exists():
        raise FileExistsError(review)
    result = json.loads((attempt/'result.json').read_text(encoding='utf-8'))
    supervisor = json.loads((attempt/'supervisor_result.json').read_text(encoding='utf-8'))
    supervisor, supervision_source = supervision_for_captions(attempt, supervisor, args.supervision_review)
    rows = [json.loads(line) for line in (video/'viewport_frames.jsonl').read_text(encoding='utf-8').splitlines()]
    frames, first, last, dt, duration = frame_timeline(rows)
    t0 = first['simulation_time']
    events = align_events(events_from_result(result), first, dt, duration, last=last)
    (video/'event_time_index.json').write_text(json.dumps(events, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    lines = ['[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 1280', 'PlayResY: 720',
             'WrapStyle: 2', '', '[V4+ Styles]',
             'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding',
             'Style: Header,Microsoft YaHei,20,&H00FFFFFF,&H00FFFFFF,&H00202020,&H80000000,0,0,0,0,100,100,0,0,1,2,0,7,16,16,10,1',
             'Style: Phase,Microsoft YaHei,24,&H00FFFFFF,&H00FFFFFF,&H00202020,&H80000000,0,0,0,0,100,100,0,0,1,2,0,1,16,16,14,1',
              'Style: Recent,Microsoft YaHei,18,&H0070EFFF,&H0070EFFF,&H00202020,&H80000000,0,0,0,0,100,100,0,0,1,2,0,1,16,16,48,1',
             'Style: End,Microsoft YaHei,28,&H00FFFFFF,&H00FFFFFF,&H00101010,&HA0000000,0,0,0,0,100,100,0,0,3,6,0,5,40,40,30,1',
             '', '[Events]', 'Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text']
    def caption(start, stop, text, style='Phase'):
        if stop > start:
            lines.append(f'Dialogue: 0,{ass_time(start)},{ass_time(stop)},{style},,0,0,0,,{text}')
    caption(0, duration, 'CR12 共享任务转交  |  仿真时间1×；实际计算耗时另列\\N左侧 A / Robot0    右侧 B / Robot1  |  30fps 观察画面，非扫描相机数据', 'Header')
    checkpoints = [(0., '初始化保持')]
    phases = {'A认领同一任务并开始接近': 'A 接近共享视点，B 保持等待',
              'A无数据取消': 'A 无数据取消；相机关闭处理中',
              'A保留claim开始实际退出': 'A 保留任务占有并实际退出，B 等待',
              'A实际fixed clear成立': 'A 实际让行完成；等待任务释放回执',
              'A任务释放R／receipt后退役': 'A 的任务释放 R 已获回执并退役',
              'B认领同一任务并开始接近': 'B 新 claim 认领同一任务并接近，A 保持',
              'B开启本次扫描采集': 'B 到位，开始本次按需采集',
              'B实际取得本次RGBA': 'B 已取得本次真实数据；相机关闭处理中',
              'B相机OFF确认': 'B 相机 OFF 已确认；最终保持与生命周期收尾'}
    for event in events:
        if event['event'] in phases and event['subtitle_start_seconds'] < duration:
            checkpoints.append((event['subtitle_start_seconds'], phases[event['event']]))
    checkpoints.sort(key=lambda item: item[0])
    for index, (start, label) in enumerate(checkpoints):
        stop = checkpoints[index+1][0] if index+1 < len(checkpoints) else duration
        caption(start, stop, label)
    # Short-lived notes are explicitly retrospective; they add no simulation hold.
    brief = [e for e in events if any(k in e['event'] for k in ('取消','OFF','fixed clear','释放R','认领','取得'))]
    bounds = sorted({0., duration, *(min(duration, e['subtitle_start_seconds']) for e in brief),
                     *(min(duration, e['subtitle_start_seconds']+1.) for e in brief)})
    for start, stop in zip(bounds, bounds[1:]):
        current = [e for e in brief if e['subtitle_start_seconds'] <= start < e['subtitle_start_seconds']+1.]
        if current:
            caption(start, stop, recent_caption(current), 'Recent')
    business = supervisor.get('business_runtime_pass') is True
    exit_status = exit_evidence(supervisor)
    exit_label = '所属进程自然退出已确认' if exit_status['confirmed_natural_exit'] else '所属进程自然退出未确认'
    review_note = '\\N'+supervision_source['note'] if supervision_source['review_enabled'] else ''
    caption(duration, duration+2.,
            f'后期尾卡：冻结最后真实画面，不计入仿真时长\\N日志结果：业务{"完成" if business else "失败或未完成"}；{exit_label}\\Ntarget exit={exit_status["target_exit_code"]}，conda exit={exit_status["conda_exit_code"]}；人工观感待用户反馈{review_note}', 'End')
    (video/'review_captions.ass').write_text('\n'.join(lines)+'\n', encoding='utf-8-sig')
    _, encode_seconds = run([str(exe), '-hide_banner', '-nostdin', '-i', raw.name,
        '-vf', 'tpad=stop_mode=clone:stop_duration=2,ass=review_captions.ass',
        '-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart', review.name], cwd=video, log_name='review_encode.log')
    validation = {}
    for path in (raw, review):
        output, wall = run([str(exe), '-hide_banner', '-nostdin', '-nostats', '-v', 'info', '-i', path.name,
            '-map', '0:v:0', '-progress', 'pipe:1', '-f', 'null', '-'], cwd=video,
            log_name=path.stem+'_decode.log')
        meta = decoded_metadata((video/(path.stem+'_decode.log')).read_text(encoding='utf-8'))
        counts = [int(row.split('=',1)[1]) for row in output.splitlines() if row.startswith('frame=')]
        if not counts or counts[-1] <= 1 or tuple(meta['size']) != (1280,720) or abs(meta['fps']-30)>1e-6:
            raise ValueError(f'Video metadata/decode check failed: {path}')
        validation[path.name] = dict(metadata=meta, decoded_frames=counts[-1], decode_seconds=wall)
    if validation[raw.name]['decoded_frames'] != len(frames):
        raise ValueError('Decoded raw frame count differs from the recorded time slots')
    if validation[review.name]['decoded_frames'] != len(frames)+60:
        raise ValueError('Review does not contain exactly the source frames and two-second tail card')
    # Four images from this source only, for human-readable framing checks.
    key_indices = [0, int(len(frames)*.30), int(len(frames)*.60), len(frames)-1]
    select = '+'.join(f'eq(n\\,{value})' for value in key_indices)
    run([str(exe), '-hide_banner', '-nostdin', '-i', raw.name, '-vf', f'select={select}',
         '-vsync', '0', 'review_check_%02d.png'], cwd=video, log_name='keyframes_decode.log')
    summary = dict(raw_video=str(raw), review_video=str(review), raw_frames=len(frames),
        raw_duration_seconds=duration, simulation_sample_span=last['simulation_time']-t0,
        first_context=first, last_context=last, measured_dt=dt, tail_card_seconds=2.,
        source_time_note='Request simulation grid at 1x; source render frame and latency intervals retained in viewport_frames.jsonl',
        event_count=len(events), encode_seconds=encode_seconds, validation=validation,
        keyframe_indices=key_indices, business_pass=business, exit_evidence=exit_status,
        supervision_source=supervision_source, visual_review='PENDING_USER')
    (video/'video_delivery.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()

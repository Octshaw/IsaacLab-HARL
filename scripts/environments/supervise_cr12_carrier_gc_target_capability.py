"""Owned, bounded supervision of the one GC carrier target candidate."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import math
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import traceback
import uuid

import _cr12_owned_process as owned
import _cr12_private_user_config as private
from _cr12_policy_startup_recovery import recovery_manifest
from _cr12_carrier_gc_probe import profile_manifest
from _cr12_carrier_gc_probe import PASS, NATIVE_DT, pose_error

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'logs/scan_assignment/20261012_cr12_carrier_gc_target_capability'
ENTRY = 'scripts/environments/run_cr12_carrier_gc_target_capability_probe.py'
SELF = 'scripts/environments/supervise_cr12_carrier_gc_target_capability.py'
CANDIDATE = 'gpu_dynamics_cpu_tensor_kinematic_target_v1'
LIMITS = dict(apps=2, constructor_s=180, owned_tree_s=600, closing_s=60,
              init_physics=4, probe_physics=5, total_physics=9, target_calls=3, reset_calls=1)
REQUIRED = {ENTRY, SELF, 'scripts/environments/_cr12_carrier_gc_probe.py',
    'scripts/environments/run_cr12_carrier_target_capability_probe.py',
    'scripts/environments/_cr12_carrier_target_probe.py',
    'scripts/environments/_cr12_native_time.py',
    'scripts/environments/_cr12_owned_process.py',
    'scripts/environments/_cr12_private_user_config.py',
    'scripts/environments/_cr12_mobile_startup_diagnostics.py',
    'scripts/environments/_cr12_mobile_window_observer.py',
    'scripts/environments/_cr12_policy_startup_recovery.py',
    'scripts/environments/_windows_runtime_startup.py'}
FORCE_SCHEMA = 'cr12_gc_force_v1'
FORCE_APIS = {'TerminateProcess', 'TerminateJobObject', 'CloseHandle(KILL_ON_JOB_CLOSE)', 'Popen.terminate'}


def exact(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def attempt_path(index):
    if type(index) is not int or index not in (1, 2):
        raise ValueError('This independent candidate permits at most two Apps')
    return OUTPUT / f'attempt_{index:02d}'


def candidate_stop_required(entry, read_error, native_faults):
    """Three states: mechanism evidence stops; incomplete evidence is unknown."""
    if (entry.get('pose_protocol_pass') is True or entry.get('target_attempts') or
            entry.get('probe_physics') or entry.get('native_errors') or native_faults):
        return True
    known_zero = (type(entry.get('target_attempts')) is int and entry['target_attempts'] == 0
        and type(entry.get('probe_physics')) is int and entry['probe_physics'] == 0
        and entry.get('native_errors') == [] and entry.get('status') == 'FAILED')
    return False if not read_error and known_zero else None


def check_frozen(index):
    attempt = attempt_path(index)
    f = owned.read_json(attempt/'preflight.json')
    if (f['candidate'] != CANDIDATE or f['cpu_checks_passed'] is not True
            or not exact(f['profile'], profile_manifest()) or not exact(f['limits'], LIMITS)
            or not exact(f['startup_recovery'], recovery_manifest())):
        raise ValueError('Only the frozen GC candidate, exact limits and CPU admission are allowed')
    if not REQUIRED <= set(f['direct_input_sha256']):
        raise ValueError('Missing direct GC/startup/recording inputs')
    if not f['installed_source_sha256'] or not f['cpu_evidence_sha256']:
        raise ValueError('Installed-source and CPU evidence must be nonempty')
    for name, digest in f['direct_input_sha256'].items():
        path = (ROOT/name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or 'AgentRead' in path.parts or owned.sha(path) != digest:
            raise ValueError('Direct source changed or includes navigation: '+name)
    for name, digest in f['installed_source_sha256'].items():
        if owned.sha(name) != digest:
            raise ValueError('Installed source changed: '+name)
    for name, digest in f['cpu_evidence_sha256'].items():
        path = (ROOT/name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or owned.sha(path) != digest:
            raise ValueError('CPU evidence changed or outside repository: '+name)
    source, _ = private.snapshot(owned.SOURCE_CONFIG)
    prepared, _ = private.snapshot(attempt/'private_config/user.config.json')
    if source != f['private_config']['source_before'] or prepared != f['private_config']['private_pre_app']:
        raise ValueError('Source or private config changed before App')
    if index == 2:
        prior = owned.read_json(attempt_path(1)/'supervisor_result.json')
        previous = owned.read_json(attempt_path(1)/'preflight.json')
        reason = f['retry_reason']
        if prior.get('all_owned_processes_exited') is not True or prior.get('pose_protocol_pass') is True:
            raise ValueError('Prior tree must be closed and capability must not already be observed')
        if reason['kind'] == 'constructor_same_configuration':
            if (prior.get('app_ready_event') is not None or prior.get('probe_physics', 0) != 0
                    or prior.get('target_attempts', 0) != 0
                    or prior.get('stage_names', []).count('app_constructor_begin') != 1):
                raise ValueError('Same-configuration retry requires one failed constructor without probe data')
            for key in ('direct_input_sha256', 'installed_source_sha256', 'profile', 'startup_recovery', 'limits'):
                if not exact(previous[key], f[key]):
                    raise ValueError('Constructor retry changed configuration: '+key)
            if previous['private_config']['private_pre_app']['sha256'] != prepared['sha256']:
                raise ValueError('Constructor retry changed private config bytes')
        elif reason['kind'] in ('reviewed_engineering_fix', 'reviewed_gc_configuration_fix'):
            if prior.get('candidate_stop_required') is not False or not reason.get('evidence'):
                raise ValueError('Mechanism failure or unknown evidence cannot authorize another App')
            if reason['kind'] == 'reviewed_gc_configuration_fix' and (
                    prior.get('gc_configuration_observed') is not False
                    or prior.get('entry_classification') != 'CONFIGURATION_MISMATCH'):
                raise ValueError('Configuration retry requires a recorded GC mismatch before target/probe')
            if not exact(previous['installed_source_sha256'], f['installed_source_sha256']):
                raise ValueError('Engineering repair must retain the installed candidate environment')
        else:
            raise ValueError('No authorized retry reason')
    return f


def build_command(attempt, frozen):
    tokens = ['--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix(),
              '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0']
    tokens += frozen['startup_recovery']['kit_tokens']
    return [owned.CONDA, 'run', '--no-capture-output', '-p', str(owned.ENV_PREFIX),
        'python', '-u', '-X', 'utf8', '-B', ENTRY, '--output-dir', str(attempt),
        '--preflight', str(attempt/'preflight.json'), '--device', 'cpu', '--enable_cameras',
        '--info', '--mobile-startup-diagnostics', '--kit_args='+' '.join(tokens)]


class StageBudget:
    """Monotonic deadlines; cleanup reserve is inside each hard deadline."""
    def __init__(self, started):
        self.started = started
        self.constructor = self.ready = self.closing = None
        self.closing_stage = None

    def observe(self, stage, stamp):
        if not math.isfinite(stamp) or stamp < self.started:
            raise ValueError('Invalid monotonic event time')
        if stage == 'app_constructor_begin':
            if self.constructor is not None:
                raise ValueError('Second constructor in one App attempt')
            self.constructor = stamp
        if stage == 'app_ready':
            if self.constructor is None or self.ready is not None:
                raise ValueError('App ready event has no unique preceding constructor')
            self.ready = stamp
        if stage in ('work_done', 'work_failed', 'closing_begin') and (self.closing is None or stamp < self.closing):
            self.closing, self.closing_stage = stamp, stage

    def deadlines(self):
        values = [(self.started+600, self.started+590, 'owned_tree')]
        if self.constructor is not None and (self.ready is None or self.ready-self.constructor > 180):
            values.append((self.constructor+180, self.constructor+175, 'constructor'))
        if self.closing is not None:
            values.append((self.closing+60, self.closing+55, 'closing'))
        return values

    def stop_reason(self, now):
        due = [v for v in self.deadlines() if now >= v[1]]
        return min(due)[2] if due else None

    def hard_deadline(self):
        return min(v[0] for v in self.deadlines())

    def evidence(self, ended):
        return dict(closing_event=self.closing_stage,
            closing_started_elapsed_s=None if self.closing is None else self.closing-self.started,
            closing_elapsed_s=None if self.closing is None else ended-self.closing,
            constructor_s=None if self.ready is None else self.ready-self.constructor,
            constructor_limit_exceeded=self.ready is not None and self.ready-self.constructor > 180,
            hard_deadline_elapsed_s=self.hard_deadline()-self.started,
            hard_deadline_exceeded=ended > self.hard_deadline(), closing_force_reserve_s=5,
            tree_force_reserve_s=10)


def append_force(path, row):
    with Path(path).open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(row, allow_nan=False)+'\n')
        stream.flush()
        os.fsync(stream.fileno())


def summarize_force(path, identities):
    """Merge supervisor and root actions; incomplete or foreign evidence is unknown."""
    rows, errors, requests, returns = [], [], {}, {}
    try:
        lines = Path(path).read_text(encoding='utf-8').splitlines()
        for line in lines:
            row = json.loads(line)
            key = (row['pid'], row['creation_filetime'])
            if (row['schema'] != FORCE_SCHEMA or row['api'] not in FORCE_APIS or key not in identities
                    or row['actor'] not in ('supervisor', 'root')
                    or type(row['pid']) is not int or type(row['creation_filetime']) is not int
                    or row.get('ownership') not in ('verified_same_attempt_job', 'created_suspended_by_supervisor')):
                raise ValueError('Force event lacks this attempt identity or documented actor/API')
            rid = row['request_id']
            if not isinstance(rid, str) or not rid or row['event'] not in ('request', 'return'):
                raise ValueError('Invalid force request identifier or phase')
            destination = requests if row['event'] == 'request' else returns
            if rid in destination:
                raise ValueError('Duplicate force event')
            if row['event'] == 'return' and type(row.get('returned')) is not bool:
                raise ValueError('Force return must preserve an actual boolean')
            destination[rid] = row
            rows.append(row)
        for rid, returned in returns.items():
            requested = requests.get(rid)
            if requested is None or any(returned[k] != requested[k] for k in (
                    'actor', 'api', 'pid', 'creation_filetime', 'ownership', 'exit_code_requested')):
                raise ValueError('Force return does not bind its request')
    except Exception as exc:
        errors.append(repr(exc))
    incomplete = errors or set(requests) != set(returns)
    any_success = any(v.get('returned') is True for v in returns.values())
    return dict(forced_termination_any=True if any_success else (None if incomplete else False),
        force_requested_any=bool(requests), force_record_complete=not bool(incomplete),
        force_events=rows, force_record_errors=errors)


def creation_time(kernel, handle):
    values = [wintypes.FILETIME() for _ in range(4)]
    if not kernel.GetProcessTimes(handle, *(ctypes.byref(v) for v in values)):
        raise ctypes.WinError(ctypes.get_last_error())
    return int(values[0].dwHighDateTime << 32 | values[0].dwLowDateTime)


class ProcessRegistry:
    """Hold handles and creation identities; no name-based process discovery."""
    def __init__(self, job):
        self.job, self.kernel, self.records = job, job.kernel, {}
        self.kernel.GetProcessTimes.argtypes = [wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
        self.kernel.GetProcessTimes.restype = wintypes.BOOL
        self.kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.kernel.TerminateProcess.restype = wintypes.BOOL

    def add(self, pid, *, suspended_handle=None):
        if pid in self.records:
            return self.records[pid]
        handle = suspended_handle or self.kernel.OpenProcess(0x00101001, False, pid)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            belongs = wintypes.BOOL()
            if suspended_handle is None and (
                    not self.kernel.IsProcessInJob(handle, self.job.handle, ctypes.byref(belongs)) or not belongs.value):
                raise RuntimeError('PID does not belong to this attempt Job')
            value = dict(pid=pid, handle=handle, creation_filetime=creation_time(self.kernel, handle),
                ownership='created_suspended_by_supervisor' if suspended_handle is not None else 'verified_same_attempt_job',
                borrowed_handle=suspended_handle is not None)
            self.records[pid] = value
            return value
        except BaseException:
            if suspended_handle is None:
                self.kernel.CloseHandle(handle)
            raise

    def observe(self, pids):
        for pid in pids:
            try:
                value = self.add(pid)
                # A successfully assigned suspended child now has real Job ownership.
                belongs = wintypes.BOOL()
                if self.kernel.IsProcessInJob(value['handle'], self.job.handle, ctypes.byref(belongs)) and belongs.value:
                    value['ownership'] = 'verified_same_attempt_job'
            except OSError:
                if pid in self.job.pids():
                    raise

    def snapshot(self):
        return [dict(pid=v['pid'], creation_filetime=v['creation_filetime'], ownership=v['ownership'],
                     actual_exit_code=self.job.exit_code(v['handle'])) for v in self.records.values()]

    def force(self, pids, path, started, reason, *, api='TerminateProcess'):
        for pid in pids:
            value = self.records[pid]
            handle = value['handle']
            if creation_time(self.kernel, handle) != value['creation_filetime']:
                raise RuntimeError('Owned handle creation identity changed')
            if self.job.exit_code(handle) != 259:
                continue
            if value['ownership'] == 'verified_same_attempt_job':
                belongs = wintypes.BOOL()
                if not self.kernel.IsProcessInJob(handle, self.job.handle, ctypes.byref(belongs)) or not belongs.value:
                    raise RuntimeError('Termination requires current Job membership')
            row = dict(schema=FORCE_SCHEMA, event='request', request_id=uuid.uuid4().hex,
                actor='supervisor', api=api, reason=reason, pid=pid,
                creation_filetime=value['creation_filetime'], ownership=value['ownership'],
                exit_code_requested=124, wall_time_s=time.time(), elapsed_seconds=time.monotonic()-started)
            append_force(path, row)
            ctypes.set_last_error(0)
            returned = bool(self.kernel.TerminateProcess(handle, 124))
            error = ctypes.get_last_error() if not returned else 0
            append_force(path, dict(row, event='return', returned=returned, winerror=error,
                wall_time_s=time.time(), elapsed_seconds=time.monotonic()-started,
                actual_exit_code=self.job.exit_code(handle)))

    def close(self):
        for value in self.records.values():
            if not value['borrowed_handle']:
                self.kernel.CloseHandle(value['handle'])


def job_force(registry, pids, journal, started, reason, *, close=False):
    """Account for group/final-close fallback before invoking its actual API."""
    registry.observe(pids)
    requests = []
    for pid in pids:
        value = registry.records[pid]
        if creation_time(registry.kernel, value['handle']) != value['creation_filetime']:
            raise RuntimeError('Fallback Job force identity changed')
        row = dict(schema=FORCE_SCHEMA, event='request', request_id=uuid.uuid4().hex,
            actor='supervisor', api='CloseHandle(KILL_ON_JOB_CLOSE)' if close else 'TerminateJobObject',
            reason=reason, pid=pid, creation_filetime=value['creation_filetime'],
            ownership='verified_same_attempt_job', exit_code_requested=1 if close else 124,
            wall_time_s=time.time(), elapsed_seconds=time.monotonic()-started)
        append_force(journal, row)
        requests.append(row)
    ctypes.set_last_error(0)
    if close:
        returned = bool(registry.kernel.CloseHandle(registry.job.handle))
        if returned:
            registry.job.handle = None
    else:
        returned = bool(registry.kernel.TerminateJobObject(registry.job.handle, 124))
    error = ctypes.get_last_error() if not returned else 0
    for row in requests:
        append_force(journal, dict(row, event='return', returned=returned, winerror=error,
            wall_time_s=time.time(), elapsed_seconds=time.monotonic()-started,
            actual_exit_code=registry.job.exit_code(registry.records[row['pid']]['handle'])))
    if not returned:
        raise ctypes.WinError(error)


def protocol_record_checks(entry, attempt):
    """Bind the summary to persisted input, CPU native, and five-step receipts."""
    result = dict(complete=False, raw_rows=0, error=None)
    try:
        def reject_constant(value):
            raise ValueError('Nonfinite raw JSON: '+value)
        rows = [json.loads(line, parse_constant=reject_constant) for line in
                (attempt/'probe_trace.jsonl').read_text(encoding='utf-8').splitlines()]
        result['raw_rows'] = len(rows)
        protocol = [row for row in rows if 'sequence' in row]
        if [r['sequence'] for r in protocol] != list(range(len(protocol))):
            raise ValueError('Missing/duplicate protocol sequence')
        inputs = [r for r in rows if r['event'] == 'target_before']
        assesses = [r for r in rows if r['event'] == 'target_assessment']
        holds = [r for r in rows if r['event'] == 'hold_assessment']
        steps = [r for r in rows if r['event'] == 'physics_return']
        actuals = [r for r in rows if r['event'] == 'actual_read']
        if ([r['target_index'] for r in inputs] != [0, 1, 2]
                or [r['target_index'] for r in assesses] != [0, 1, 2]
                or len(holds) != 2 or len(steps) != 5 or len(actuals) != 14):
            raise ValueError('Incomplete three-target/five-step/two-hold evidence')
        initial = entry['initialization_physics']
        manifest = profile_manifest()
        for i, row in enumerate(inputs):
            packet, meta = row['input'], row['input']['metadata']
            if (not exact(packet['target'], [manifest['targets'][i]['submitted_pose_xyzw']])
                    or packet['indices'] != [0] or meta['api'] != 'RigidBodyView.set_kinematic_targets'
                    or meta['frame'] != 'world' or meta['body_path'] != '/World/Carrier'):
                raise ValueError('Saved actual target input differs from the candidate')
            for key, dtype, shape in (('target', 'torch.float32', [1, 7]), ('indices', 'torch.int32', [1])):
                if any(meta[key].get(k) != v for k, v in dict(dtype=dtype, device='cpu', shape=shape, contiguous=True).items()):
                    raise ValueError('Target/index CPU descriptor differs')
            if row['clock']['step'] != initial+i or row['pre_actual']['clock'] != row['clock']:
                raise ValueError('Target input does not bind its actual pre-clock')
        identity = None
        for row in actuals:
            sample, meta = row['actual'], row['actual']['metadata']
            if (sample['source'] != 'native_rigid_body_view' or sample['view_path'] != '/World/Carrier'
                    or type(meta['backend_ordinal']) is not int or meta['backend_ordinal'] != -1
                    or meta['cpu_copy_from_cuda'] is not False):
                raise ValueError('Actual native CPU identity is missing')
            for key, shape in (('pose_descriptor', [1, 7]), ('twist_descriptor', [1, 6])):
                if any(meta[key].get(k) != v for k, v in dict(dtype='torch.float32', device='cpu', shape=shape, contiguous=True).items()):
                    raise ValueError('Raw actual is not from CPU getters')
            if identity is None:
                identity = meta
            elif meta != identity:
                raise ValueError('Native view metadata changed')
            if any(type(v) not in (int, float) or not math.isfinite(v)
                   for v in sample['pose_xyzw']+sample['raw_twist_w']):
                raise ValueError('Invalid raw native values')
        for i, step in enumerate(steps):
            a, b = step['before'], step['after']
            if (a['step'] != initial+i or b['step'] != initial+i+1
                    or a['callback_count'] != a['step'] or b['callback_count'] != b['step']
                    or abs(b['time_s']-a['time_s']-NATIVE_DT) > 1e-12):
                raise ValueError('Five fresh single callback intervals are required')
        phases = lambda phase: [r['actual'] for r in actuals if r['phase'] == phase]
        pre, immediate, post = (phases(p) for p in ('target_pre', 'target_immediate', 'target_post'))
        if any(len(v) != 3 for v in (pre, immediate, post)):
            raise ValueError('Missing native target phase')
        for i in range(3):
            if (pre[i]['clock'] != immediate[i]['clock']
                    or pre[i]['clock']['step'] != initial+i or post[i]['clock']['step'] != initial+i+1
                    or any(v > 1e-6 for v in pose_error(pre[i]['pose_xyzw'], immediate[i]['pose_xyzw']).values())
                    or any(v > 1e-6 for v in pose_error(post[i]['pose_xyzw'], inputs[i]['submitted_pose_xyzw']).values())
                    or assesses[i]['physics_coupled_pose_response'] is not True):
                raise ValueError('Independent immediate/post pose response is incomplete')
        if any(h['no_target_call'] is not True or h['stable'] is not True
               or h['new_clock']['step'] != initial+4+i for i, h in enumerate(holds)):
            raise ValueError('No-submission hold is incomplete')
        result['complete'] = True
    except Exception as exc:
        result['error'] = repr(exc)
    return result


def final_exit_facts(records, *, identities_complete):
    """A partial identity registry cannot prove whole-tree exit."""
    alive = [row['pid'] for row in records if row['actual_exit_code'] == 259]
    return dict(remaining_owned_pids=alive, owned_process_identities_complete=identities_complete,
        all_owned_processes_exited=(not alive) if identities_complete else None)


def completion_checks(entry, result, attempt):
    init, total = entry.get('initialization_physics'), entry.get('total_physics')
    counts = (type(init) is int and 0 <= init <= 4 and type(total) is int and total == init+5 <= 9
        and type(entry.get('probe_physics')) is int and entry['probe_physics'] == 5
        and type(entry.get('target_attempts')) is int and type(entry.get('actual_api_returns')) is int
        and entry['target_attempts'] == entry['actual_api_returns'] == 3
        and type(entry.get('reset_calls')) is int and entry['reset_calls'] == 1)
    raw = protocol_record_checks(entry, attempt)
    result['protocol_record_checks'] = raw
    return dict(gc_configuration=entry.get('gc_configuration_observed') is True,
        target_pose_protocol=(entry.get('classification') == PASS and entry.get('pose_protocol_pass') is True
            and entry.get('repeated_target_and_hold_observed') is True and counts and raw['complete']),
        independent_velocity_layer=entry.get('velocity_phase_status') == 'VELOCITY_PHASE_NOT_ESTABLISHED',
        no_native_errors=entry.get('native_errors') == [] and result.get('native_fault_evidence') == [],
        complete_close=(entry.get('cleanup_physics_unchanged') is True and entry.get('app_close_returned') is True
            and entry.get('output_complete') is True and entry.get('secondary_failures') == []),
        natural_exit=result.get('process_exit_pass') is True,
        frozen_source=result.get('source_config_unchanged') is True and result.get('frozen_inputs_unchanged') is True,
        startup=result.get('startup_diagnostics_result', {}).get('status') == 'PASS')


def supervise(index):
    attempt = attempt_path(index)
    frozen = check_frozen(index)
    if not owned.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop')
    command = build_command(attempt, frozen)
    env = os.environ.copy()
    env.update(owned.OVERRIDES)
    started, epoch = time.monotonic(), time.time()
    budget = StageBudget(started)
    journal = attempt/'force_events.jsonl'
    record = dict(task='cr12_carrier_gc_target_capability', attempt=index, recorded_at=owned.now(),
        cwd=str(ROOT), argv=command, windows_command_line=subprocess.list2cmdline(command),
        child_environment_overrides=owned.OVERRIDES, limits=frozen['limits'],
        preflight_sha256=owned.sha(attempt/'preflight.json'), tensor_device='cpu',
        rendering_gpu='0 requested separately; same-run native graphics evidence required')
    result = dict(record, conda_pid=None, target_pid=None, conda_exit_code=None, target_exit_code=None,
        timed_out=False, termination_requested=False, forced_termination_any=False,
        job_assigned=False, process_resumed=False, all_owned_processes_exited=False,
        remaining_owned_pids=[], console_drain_complete=False, supervisor_errors=[],
        stage_names=[], stage_events=[], app_ready_event=None, process_created=False,
        app_attempts_consumed=0, budget_stop_reason=None)
    events, seen = queue.Queue(), set()
    job = process = reader = target = observer = registry = None

    def consume():
        nonlocal target
        while True:
            try:
                kind, item, received, stamp = events.get_nowait()
            except queue.Empty:
                return
            if kind == 'eof':
                result['console_drain_complete'] = True
            elif kind == 'error':
                result['supervisor_errors'].append(item)
            else:
                if target is None:
                    target = job.open_owned_process(item['pid'])
                    result['target_pid'] = item['pid']
                if item['pid'] != result['target_pid']:
                    raise RuntimeError('Foreign runtime event')
                budget.observe(item['stage'], stamp)
                result['stage_names'].append(item['stage'])
                result['stage_events'].append(dict(stage=item['stage'], pid=item['pid'], elapsed_seconds=stamp-started))
                if item['stage'] == 'app_ready':
                    result['app_ready_event'] = item
                    result['app_creation_seconds'] = stamp-budget.constructor
                print('[GC_TARGET_SUPERVISOR] '+item['stage']+f' {stamp-started:.3f}s', flush=True)

    try:
        job = owned.WindowsJob()
        registry = ProcessRegistry(job)
        from _cr12_mobile_window_observer import OwnedWindowObserver
        observer = OwnedWindowObserver(attempt/'startup_windows.jsonl', attempt_id=attempt.name)
        observer.collect([], 'supervisor_before_process', force=True)
        check_frozen(index)
        owned.exclusive_json(OUTPUT/f'repro/attempt_{index:02d}_reserved.json', record)
        owned.exclusive_json(attempt/'command.json', record)
        with journal.open('x', encoding='utf-8'):
            pass
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, creationflags=0x00000004)
        result.update(conda_pid=process.pid, process_created=True, app_attempts_consumed=1)
        registry.add(process.pid, suspended_handle=wintypes.HANDLE(int(process._handle)))
        owned.exclusive_json(OUTPUT/f'repro/attempt_{index:02d}_process_created.json',
            dict(pid=process.pid, recorded_at=owned.now(), app_budget_consumed=1))
        job.assign(process)
        result['job_assigned'] = True
        registry.observe([process.pid])
        reader = threading.Thread(target=owned.drain_output,
            args=(process.stdout, attempt/'console.log', events), daemon=True)
        reader.start()
        job.resume(process)
        result['process_resumed'] = True
        while True:
            consume()
            active = job.pids()
            seen.update(active)
            registry.observe(active)
            owned.observe_owned_windows(observer, active, result)
            now = time.monotonic()
            reason = budget.stop_reason(now)
            if reason is not None:
                result['budget_stop_reason'] = reason+'_cleanup_reserve'
                result['budget_stop_requested_elapsed_s'] = now-started
            if reason or result['supervisor_errors'] or (process.poll() is not None and not active):
                break
            time.sleep(.1)
    except BaseException as exc:
        result['supervisor_errors'].append(repr(exc))
        result['supervisor_traceback'] = traceback.format_exc()
    finally:
        try:
            consume()
            if process is not None:
                if result['job_assigned']:
                    active = job.pids()
                    registry.observe(active)
                else:
                    active = [process.pid] if process.poll() is None else []
                if active:
                    result['termination_requested'] = True
                    registry.force(active, journal, started, result['budget_stop_reason'] or 'supervisor_exception_cleanup')
                while time.monotonic() < budget.hard_deadline()-1:
                    active = job.pids() if result['job_assigned'] else ([process.pid] if process.poll() is None else [])
                    if not active:
                        break
                    if result['job_assigned']:
                        registry.observe(active)
                    time.sleep(.05)
                if active and result['job_assigned']:
                    job_force(registry, active, journal, started, 'bounded_group_fallback')
                    while job.pids() and time.monotonic() < budget.hard_deadline():
                        time.sleep(.01)
                    active = job.pids()
                result['remaining_owned_pids'] = active
                result['all_owned_processes_exited'] = not active
                result['conda_exit_code'] = process.poll()
            else:
                result['all_owned_processes_exited'] = True
            if reader is not None:
                reader.join(timeout=max(0, min(1, budget.hard_deadline()-time.monotonic())))
                consume()
            if target is not None:
                result['target_exit_code'] = job.exit_code(target)
            owned.observe_owned_windows(observer, result['remaining_owned_pids'], result, force=True)
        except BaseException as exc:
            result['supervisor_errors'].append('cleanup: '+repr(exc))
        finally:
            if job is not None:
                try:
                    active = job.pids()
                    if active:
                        result['termination_requested'] = True
                        job_force(registry, active, journal, started, 'final_job_close_fallback', close=True)
                    else:
                        job.close()
                except BaseException as exc:
                    result['supervisor_errors'].append('job_close: '+repr(exc))
                    # Job handle still bounds ownership even if PID identity recording failed.
                    # Preserve this incomplete force source instead of silently relying on OS exit.
                    result['unidentified_job_close'] = dict(actor='supervisor',
                        api='CloseHandle(KILL_ON_JOB_CLOSE)', reason=repr(exc), targets='UNKNOWN',
                        request_wall_time_s=time.time(), returned=None, record_complete=False)
                    if job.handle:
                        result['unidentified_job_close']['returned'] = bool(job.kernel.CloseHandle(job.handle))
                        if result['unidentified_job_close']['returned']:
                            job.handle = None
                if registry is not None:
                    try:
                        result['owned_process_exit_records'] = registry.snapshot()
                        result.update(final_exit_facts(result['owned_process_exit_records'],
                            identities_complete=not bool(result.get('unidentified_job_close'))))
                        result.update(summarize_force(journal, {(r['pid'], r['creation_filetime'])
                            for r in result['owned_process_exit_records']}))
                        if result.get('unidentified_job_close'):
                            result.update(forced_termination_any=None, force_record_complete=False)
                        final_codes = {r['pid']: r['actual_exit_code'] for r in result['owned_process_exit_records']}
                        result['conda_exit_code'] = final_codes.get(result['conda_pid'], result['conda_exit_code'])
                        result['target_exit_code'] = final_codes.get(result['target_pid'], result['target_exit_code'])
                    except BaseException as exc:
                        result['supervisor_errors'].append('force_accounting: '+repr(exc))
                        result.update(forced_termination_any=None, force_record_complete=False)
                    registry.close()
                if target is not None:
                    job.kernel.CloseHandle(target)
    ended = time.monotonic()
    result.update(ended_at=owned.now(), elapsed_seconds=ended-started, seen_owned_pids=sorted(seen),
        deadline_evidence=budget.evidence(ended))
    result['timed_out'] = result['deadline_evidence']['hard_deadline_exceeded']
    result['process_exit_pass'] = bool(owned.natural_exit_pass(result)
        and result.get('forced_termination_any') is False and result.get('force_record_complete') is True
        and not result.get('force_requested_any'))
    result['console_evidence'] = owned.console_evidence(attempt)
    result['kit_log'] = owned.copy_same_run_kit_log(result, attempt, epoch)
    paths = [attempt/'console.log']
    if result['kit_log'].get('destination'):
        paths.append(Path(result['kit_log']['destination']))
    result['excluded_audio_notifications'], result['native_fault_evidence'] = owned.scan_native_faults(paths)
    entry, result['entry_read_error'] = owned.read_entry_result(attempt)
    entry = entry or {}
    result.update(entry_classification=entry.get('classification', 'NOT_OBSERVED'),
        probe_physics=entry.get('probe_physics'), target_attempts=entry.get('target_attempts'),
        gc_configuration_observed=entry.get('gc_configuration_observed'),
        pose_protocol_pass=entry.get('pose_protocol_pass') is True,
        velocity_phase_status=entry.get('velocity_phase_status', 'NOT_RUN'))
    result['candidate_stop_required'] = candidate_stop_required(entry, result['entry_read_error'], result['native_fault_evidence'])
    after, _ = private.snapshot(owned.SOURCE_CONFIG)
    result['source_config_unchanged'] = after == frozen['private_config']['source_before']
    result['frozen_inputs_unchanged'] = all(owned.sha(ROOT/n) == h for n, h in frozen['direct_input_sha256'].items()) and all(
        owned.sha(n) == h for n, h in frozen['installed_source_sha256'].items())
    result['startup_diagnostics_result'] = owned.startup_diagnostic_checks(result, attempt)
    result['completion_checks'] = completion_checks(entry, result, attempt)
    result['passed'] = all(result['completion_checks'].values()) and not result['supervisor_errors']
    result['classification'] = PASS if result['passed'] else 'GC_CAPABILITY_PROBE_STOP'
    result['mounted_motion'] = 'NOT_RUN'
    owned.exclusive_json(attempt/'supervisor_result.json', result)
    print(json.dumps({k: result[k] for k in ('classification', 'entry_classification', 'probe_physics',
        'elapsed_seconds', 'process_exit_pass', 'candidate_stop_required', 'forced_termination_any')}), flush=True)
    return 0 if result['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    if (os.name != 'nt' or Path.cwd().resolve() != ROOT
            or Path(sys.executable).resolve() != (owned.ENV_PREFIX/'python.exe').resolve() or sys.flags.utf8_mode != 1):
        raise RuntimeError('Fixed Windows environment, cwd and UTF8 required')
    return supervise(args.attempt)


if __name__ == '__main__':
    raise SystemExit(main())

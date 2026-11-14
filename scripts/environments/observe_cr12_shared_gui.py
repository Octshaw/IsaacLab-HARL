"""One manually requested nearest GUI observation. Never retries or loops Apps."""
from __future__ import annotations
import argparse
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from datetime import datetime
import ctypes
import hashlib
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import traceback
import uuid

ROOT = Path(__file__).resolve().parents[2]
PYTHON = Path('C:/isaacenvs/isaac45_harl/python.exe')
SUPERVISOR = 'scripts/environments/supervise_cr12_shared_speed_margin.py'


def save(path, value):
    with Path(path).open('x',encoding='utf-8') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2,allow_nan=False)


def fresh_group(parent=None):
    parent=Path(parent) if parent is not None else ROOT/'logs/scan_assignment'
    name=datetime.now().strftime('%Y%m%d')+'_cr12_fixed5s_handoff_gui_'+uuid.uuid4().hex[:8]
    group=parent/name
    group.mkdir(parents=False,exist_ok=False)
    (group/'repro').mkdir()
    return group.resolve()


class Tee:
    def __init__(self, console, log): self.console,self.log=console,log
    def write(self,text):
        self.log.write(text); self.log.flush()
        if self.console is not None:
            try: self.console.write(text); self.console.flush()
            except (OSError,ValueError): pass  # File remains authoritative if console disappears.
        return len(text)
    def flush(self):
        self.log.flush()
        if self.console is not None:
            try: self.console.flush()
            except (OSError,ValueError): pass


@contextmanager
def one_manual_observation():
    """OS lifetime lock only; no stale ledger reset or retry allowance."""
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    kernel.CreateMutexW.restype=wintypes.HANDLE
    kernel.ReleaseMutex.argtypes=[wintypes.HANDLE]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    name='Local\\CR12SharedGUI_'+hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:16]
    handle=kernel.CreateMutexW(None,True,name)
    if not handle: raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error()==183:
        kernel.CloseHandle(handle)
        raise RuntimeError('Previous observation is still preparing/running/closing/reviewing; no new App started.')
    try: yield
    finally:
        kernel.ReleaseMutex(handle);kernel.CloseHandle(handle)


def existing_formal_processes():
    """Also notice an older/direct formal launch if the wrapper is no longer alive."""
    command=("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python|pythonw|conda)\\.exe$' "
        "-and $_.CommandLine -match '(supervise_cr12_shared_speed_margin|run_cr12_shared_speed_margin|run_cr12_integrated_demo)\\.py' } | "
        "Select-Object ProcessId,CreationDate,CommandLine | ConvertTo-Json -Compress")
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace')
    if result.returncode:
        print('Process query unavailable: '+result.stderr.strip());return []
    value=json.loads(result.stdout) if result.stdout.strip() else []
    return value if isinstance(value,list) else [value]


def request_stop(group, reason='ENTER_IN_LAUNCHER'):
    attempt=Path(group)/'attempt_01'
    path=attempt/'operator_stop_request.json'
    if path.exists(): return False
    value=dict(schema='cr12_gui_operator_stop_v1',attempt_path=str(attempt.resolve()),
        requested_at=datetime.now().astimezone().isoformat(),requested_by_pid=os.getpid(),reason=reason)
    temporary=attempt/('operator_stop_'+uuid.uuid4().hex+'.tmp')
    save(temporary,value)
    # Windows rename refuses an existing destination. Never replaces an earlier request.
    try: temporary.rename(path)
    except FileExistsError: return False
    print('Operator stop requested. Waiting for original closeout and result processing; no restart.',flush=True)
    return True


def run_command(command, group, *, phase, operator=False, popen=None, stop_after_capture=False):
    save(group/(phase+'_command.json'),dict(argv=command,cwd=str(ROOT),
        recorded_at=datetime.now().astimezone().isoformat()))
    print('PHASE '+phase+'\n'+subprocess.list2cmdline(command),flush=True)
    process=(popen or subprocess.Popen)(command,cwd=ROOT,stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',
        bufsize=1,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
    output=queue.Queue()
    def drain():
        try:
            for line in process.stdout: output.put(line)
        finally: process.stdout.close()
    reader=threading.Thread(target=drain,daemon=True);reader.start()
    capture_stop=None
    if stop_after_capture:
        from _cr12_central_camera_check import FirstRetiredCapture
        capture_stop=FirstRetiredCapture()
    if operator:
        print('GUI observation: return to THIS terminal and press Enter to end. Do not use timeline Stop.',flush=True)
    while reader.is_alive() or process.poll() is None or not output.empty():
        try:
            try: print(output.get(timeout=.2),end='',flush=True)
            except queue.Empty: pass
            if capture_stop is not None:
                trigger=capture_stop.poll(group/'attempt_01/demo_events.jsonl')
                if trigger is not None:
                    save(group/'planned_capture_stop.json',trigger)
                    request_stop(group,trigger['reason'])
            if operator and os.name=='nt':
                import msvcrt
                if msvcrt.kbhit() and msvcrt.getwch()=='\r': request_stop(group)
        except KeyboardInterrupt:
            if not operator: raise
            request_stop(group,'LAUNCHER_KEYBOARD_INTERRUPT')
    code=process.wait()
    save(group/(phase+'_exit.json'),dict(exit_code=code,ended_at=datetime.now().astimezone().isoformat()))
    return code


def supervisor_command(group, *, prepare, scenario="baseline"):
    command=[str(PYTHON),'-u','-X','utf8','-B',SUPERVISOR,'--run-group',str(group),
        '--closeout-contract','failed_closeout_v1','--wait-policy','fixed_5s_active_scope_v1',
        '--normal-watchdog-s','5.0','--attempt','1']
    if scenario!='baseline': command+=['--scenario',scenario]
    if prepare:
        command+=['--prepare','--preflight-input',str(group/'repro/preflight_input.json')]
    return command


def snapshot_config(group):
    """Preserve immutable startup bytes separately from Kit's writable config."""
    from _cr12_private_user_config import snapshot
    source=group/'attempt_01/private_config/user.config.json'
    target=group/'repro/private_config_before_app.json'
    with target.open('xb') as stream: stream.write(source.read_bytes())
    return snapshot(source)[0]


def summarize(group):
    from _cr12_private_user_config import snapshot, semantic_diff
    from _cr12_gui_observation import STOP_CATEGORY
    def optional(path): return json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    attempt=group/'attempt_01'
    entry=optional(attempt/'result.json'); outer=optional(attempt/'supervisor_result.json')
    runtime=entry.get('runtime') or {}; first=runtime.get('first_failure')
    request=optional(attempt/'operator_stop_request.json')
    observed=entry.get('operator_stop')
    supervision_error=optional(attempt/'review_error.json')
    value=dict(operator_request=request or None,operator_stop_observed=observed,
        operator_was_primary=bool(observed and first and first.get('category')==STOP_CATEGORY
                                  and first.get('where')=='gui_operator_stop'),
        original_first_failure=first,secondary_errors=runtime.get('secondary_errors'),
        entry_failures=entry.get('failures'),native_errors=entry.get('native_errors'),
        business_counts=((runtime.get('multi_robot') or {}).get('business') or {}).get('counts'),
        business_complete=outer.get('advance_allowed'),resource_closeout_pass=outer.get('resource_closeout_pass'),
        forced_termination_any=outer.get('forced_termination_any'),remaining_owned_pids=outer.get('remaining_owned_pids'),
        supervisor_exit_code=outer.get('supervisor_exit_code'),result_path=str(attempt/'result.json'))
    value['supervision_error']=supervision_error or None
    before=optional(group/'repro/private_config_before_app.json')
    if before and (attempt/'private_config/user.config.json').is_file():
        metadata,after=snapshot(attempt/'private_config/user.config.json')
        value['private_config_after']=metadata
        value['private_config_semantic_diff']=semantic_diff(before,after)
    # Keep successful/partial/cancelled/forced outcomes distinct; never normalize exit to 0.
    save(group/'observation_summary.json',value)
    if supervision_error:
        print(supervision_error.get('traceback') or str(supervision_error),flush=True)
    brief=None if not first else {k:first.get(k) for k in ('category','where','type','message')}
    print(json.dumps(dict(business_counts=value['business_counts'],first_failure=brief,
        resource_closeout_pass=value['resource_closeout_pass'],
        operator_was_primary=value['operator_was_primary']),ensure_ascii=False),flush=True)
    print('Observation summary: '+str(group/'observation_summary.json'),flush=True)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=('baseline','integrated-demo','central-camera-check','staggered-multidirection-demo'),default='baseline')
    parser.add_argument('--prepare-only',action='store_true',help='CPU preparation only; never create Isaac App')
    parser.add_argument('--cpu-input',type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if args.cpu_input is not None:
        from _cr12_gui_preparation import prepare_input
        prepare_input(args.cpu_input,selection=args.scenario);return 0
    group=fresh_group()
    with (group/'launcher.log').open('x',encoding='utf-8',buffering=1) as log:
        with redirect_stdout(Tee(sys.stdout,log)),redirect_stderr(Tee(sys.stderr,log)):
            print('Observation directory: '+str(group),flush=True)
            status=dict(group=str(group),started_at=datetime.now().astimezone().isoformat(),
                scenario=args.scenario,prepare_only=args.prepare_only,apps_launched_by_wrapper=0)
            code=1
            try:
                if os.name!='nt' or Path(sys.executable).resolve()!=PYTHON.resolve() or sys.flags.utf8_mode!=1:
                    raise RuntimeError('Use the fixed Windows Isaac45 Python with -X utf8')
                save(group/'invocation.json',dict(schema='cr12_manual_gui_invocation_v1',argv=sys.argv,
                    pid=os.getpid(),recorded_at=status['started_at'],prepare_only=args.prepare_only,
                    authorization='One explicitly requested observation; agent App execution additionally requires current user authorization. No automatic retry.',
                    automatic_retry=False,scenario=args.scenario,run_group=str(group)))
                with one_manual_observation():
                    active=existing_formal_processes()
                    if active:
                        raise RuntimeError('Existing formal observation still running/closing: '+json.dumps(active,ensure_ascii=False))
                    code=run_command([str(PYTHON),'-u','-X','utf8','-B',str(Path(__file__).resolve()),
                        '--cpu-input',str(group),'--scenario',args.scenario],group,phase='input')
                    if code: return code
                    code=run_command(supervisor_command(group,prepare=True,scenario=args.scenario),group,phase='prepare')
                    if code: return code
                    status['startup_config']=snapshot_config(group)
                    if args.prepare_only:
                        print('PREPARED ONLY. No Isaac App created.',flush=True);return 0
                    status['supervisor_invocations']=1
                    code=run_command(supervisor_command(group,prepare=False,scenario=args.scenario),group,phase='run',operator=True,
                        stop_after_capture=args.scenario=='central-camera-check')
                    summarize(group)
                    return code
            except BaseException as exc:
                status['error']=dict(type=type(exc).__name__,message=str(exc))
                traceback.print_exc();code=1;return code
            finally:
                status.update(exit_code=code,ended_at=datetime.now().astimezone().isoformat())
                # This is wrapper status, not a fabricated native result or ledger.
                status.pop('apps_launched_by_wrapper',None)
                save(group/'launcher_exit.json',status)
                print('Logs: '+str(group/'launcher.log')+'; exit='+str(code),flush=True)


if __name__=='__main__':
    raise SystemExit(main())

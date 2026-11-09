"""Actual supervisor outer; SYNTHETIC native process seams, never a native App."""
from contextlib import ExitStack
import copy
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import supervise_cr12_carrier_poisson_reference as s
import _cr12_supervision_persistence as persistence

def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf-8')

class FakeNativeProcess:
    pid=41001;_handle=41001;stdout=None
    def poll(self):return 0

class FakeNativeJob:
    def __init__(self):self.handle=1;self.kernel=SimpleNamespace(CloseHandle=lambda _:True)
    def pids(self):return []
    def assign(self,process):pass
    def resume(self,process):pass
    def open_owned_process(self,pid):return pid
    def exit_code(self,handle):return 0
    def close(self):self.handle=None

class FakeNativeRegistry:
    exit_code=0
    def __init__(self,job,**kwargs):self.job=job;self.roles=SimpleNamespace(launch_pid=None)
    def add(self,pid,**kwargs):return dict(native_identity=dict(image_path=str(s.owned.ENV_PREFIX/'python.exe')))
    def bind_target(self,pid):pass
    def observe(self,pids):pass
    def reclaim_helpers(self,**kwargs):pass
    def snapshot(self):
        return [dict(pid=pid,creation_filetime=100000+pid,actual_exit_code=self.exit_code if pid==41003 else 0,
            ownership='verified_same_attempt_job',image_path='SYNTHETIC_CPU_PROCESS') for pid in (41001,41002,41003)]
    def close(self):pass
    def force(self,*a,**kw):raise AssertionError('Synthetic completed process must not be terminated')

class SynchronousReader:
    def __init__(self,*,target,args,**kwargs):self.target=target;self.args=args
    def start(self):self.target(*self.args)
    def join(self,**kwargs):pass

def synthetic_console(_,path,events):
    path.write_text('SYNTHETIC CPU process seams\n',encoding='utf-8')
    for stage in ('process_started','app_constructor_begin','app_ready','app_close_begin'):
        events.put(('stage',dict(pid=41002,stage=stage),None,time.monotonic()))
    events.put(('eof',None,None,time.monotonic()))

class FailureSafeSupervisorTests(unittest.TestCase):
    def run_outer(self,mode,*,candidate='cr12_task_station_lifecycle_m1n2_v1'):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        output=Path(temporary.name)/'run';(output/'repro').mkdir(parents=True)
        attempt=output/'attempt_01';attempt.mkdir()
        frozen=dict(candidate=candidate,case_id='TASK_STATION_PLANAR_MOTION',
            run_role='TASK_STATION_PLANAR_MOTION',attempt_index=1,limits=copy.deepcopy(s.LIMITS),
            recovery_reason={'kind':'SYNTHETIC_CPU'},execution_conditions={},closeout_policy={},helper_images={},
            profile={},protocol={},observation_contract={},scene_contract={},backend_contract={},
            private_config={'source_before':'SYNTHETIC_UNCHANGED'})
        write(attempt/'preflight.json',frozen)
        first=dict(category='SYNTHETIC_ORIGINAL_FAILURE',clock={'post_count':11},source_ref={'journal_sequence':42})
        entry=dict(classification='SYNTHETIC_RUNTIME_PREFIX',runtime=dict(first_failure=first,target_attempts=3,
            physics={'total_completed':11}),failures=[],app_close_returned='NOT_OBSERVED')
        write(attempt/'result.json',entry)
        observed=[]
        def review(entry,result,path):
            checkpoint=read(path/'attempt_end.json')
            self.assertEqual(checkpoint['review_status'],'NOT_STARTED')
            self.assertEqual(checkpoint['known_facts']['owned_process_exit_records'],result['owned_process_exit_records'])
            self.assertEqual(checkpoint['known_facts']['elapsed_seconds'],result['elapsed_seconds'])
            observed.append('actual completion_checks boundary reached')
            if mode=='review_error':raise RuntimeError('SYNTHETIC_REVIEWER_EXCEPTION')
            synthetic_success=mode=='success'
            outcome=dict(checks={'synthetic_review_complete':True},protocol_records={'complete':synthetic_success,'errors':[]},
                role_aware_closeout=dict(advance_allowed=synthetic_success,init_qualification=synthetic_success,
                    target_pose_protocol_qualification=synthetic_success),
                native_capture_audit={})
            return outcome
        # Patches isolate only process/OS, graphics/log collection and explicit
        # reviewer/outcome test inputs. The actual reservation, loop, finally,
        # attempt checkpoint, final result, ledger parser/writer are executed.
        globals_to_restore={k:getattr(s,k) for k in ('CANDIDATE','OUTPUT','RECOVERY_MODE','EXEC_MODE','TRANSFER_MODE',
            'FABRIC_MODE','SEQ_MODE','NATIVE_MODE','MOUNTED_MODE','RECOVERY_ROLES','LEDGER_SCHEMA')}
        with ExitStack() as stack:
            for name,value in dict(CANDIDATE=frozen['candidate'],OUTPUT=output,RECOVERY_MODE=True,EXEC_MODE=True,
                    TRANSFER_MODE=True,FABRIC_MODE=False,SEQ_MODE=False,NATIVE_MODE=False,MOUNTED_MODE=True,
                    RECOVERY_ROLES={frozen['run_role']},LEDGER_SCHEMA='SYNTHETIC_N2_CPU_LEDGER').items():
                stack.enter_context(patch.object(s,name,value))
            for owner,name,value in (
                (s,'check_frozen',lambda index:frozen),(s,'build_command',lambda *a:['SYNTHETIC_PROCESS']),
                (s,'build_child_environment',lambda *a,**k:({}, {}, {})),(s,'capture_supported',lambda:False),
                (s.owned,'check_input_desktop',lambda:{'input_desktop_opened':True}),
                (s.owned,'WindowsJob',FakeNativeJob),(s,'RoleProcessRegistry',FakeNativeRegistry),
                (s.subprocess,'Popen',lambda *a,**k:FakeNativeProcess()),(s.threading,'Thread',SynchronousReader),
                (s.owned,'drain_output',synthetic_console),(s.owned,'observe_owned_windows',lambda *a,**k:None),
                (s.owned,'console_evidence',lambda *a:{}),(s.owned,'copy_same_run_kit_log',lambda *a:{}),
                (s.owned,'scan_native_faults',lambda *a:([],[])),(s.private,'snapshot',lambda *a:('SYNTHETIC_UNCHANGED',None)),
                (s,'validate_hashes',lambda *a:None),(s.owned,'startup_diagnostic_checks',lambda *a:{'status':'PASS'}),
                (s,'completion_checks',review),(s,'recovery_outcome',lambda *a,**k:dict(milestone_state='MILESTONE_STOP',
                    milestone_stop_required=True,advance_allowed=mode=='success',milestone_reason='SYNTHETIC_CPU_PREFIX'))):
                stack.enter_context(patch.object(owner,name,value))
            import _cr12_mobile_window_observer as window
            stack.enter_context(patch.object(window,'OwnedWindowObserver',lambda *a,**k:SimpleNamespace(collect=lambda *a,**k:None)))
            if mode=='summary_serialization_error':
                original=persistence.AttemptPersistence.final_summary
                def broken(instance,result):
                    result['SYNTHETIC_NON_JSON_FIELD']={object()};return original(instance,result)
                stack.enter_context(patch.object(persistence.AttemptPersistence,'final_summary',broken))
            if mode=='final_write_error':
                original=persistence.exclusive
                def unavailable(path,value):
                    if path.name=='supervisor_result.json':raise OSError('SYNTHETIC final summary storage error')
                    return original(path,value)
                stack.enter_context(patch.object(persistence,'exclusive',unavailable))
            with patch.object(FakeNativeRegistry,'exit_code',7 if mode=='review_error' else 0):code=s.supervise(1)
            self.assertEqual(len(observed),1)
            ledger=s.read_ledger()
            if mode=='final_write_error':
                self.assertEqual(ledger[1]['events'],['reserved','process_created'])
                incomplete=read(attempt/'supervisor_incomplete.json')
                self.assertEqual(incomplete['elapsed_seconds'],read(attempt/'attempt_end.json')['known_facts']['elapsed_seconds'])
                self.assertFalse((attempt/'supervisor_result.json').exists())
                self.assertEqual(code,1)
                return attempt,incomplete,first
            self.assertEqual(ledger[1]['events'],['reserved','process_created','completed'])
            self.assertEqual(ledger[1]['elapsed_seconds'],read(attempt/'attempt_end.json')['known_facts']['elapsed_seconds'])
            self.assertEqual(s.cumulative_tree_seconds(ledger),ledger[1]['elapsed_seconds'])
            result=read(attempt/'supervisor_result.json')
        self.assertEqual(code,0 if mode=='success' else 1)
        self.assertEqual(result['owned_process_exit_records'][2]['actual_exit_code'],7 if mode=='review_error' else 0)
        return attempt,result,first

    def test_actual_supervisor_reviewer_exception_preserves_exits_cost_and_first_failure(self):
        attempt,result,first=self.run_outer('review_error')
        self.assertEqual(result['review_status'],'ERROR')
        self.assertEqual(result['original_runtime_first_failure'],first)
        self.assertIn('SYNTHETIC_REVIEWER_EXCEPTION',read(attempt/'review_error.json')['traceback'])
        self.assertFalse(result['passed']);self.assertFalse((attempt/'review_result.json').exists())

    def test_actual_supervisor_normal_review_still_finishes_failure_prefix_ledger(self):
        attempt,result,_=self.run_outer('normal')
        self.assertEqual(read(attempt/'review_result.json')['status'],'COMPLETE')
        self.assertFalse((attempt/'review_error.json').exists())
        self.assertEqual(result['entry_classification'],'SYNTHETIC_RUNTIME_PREFIX')

    def test_actual_supervisor_normal_success_return_and_ledger_are_preserved(self):
        attempt,result,_=self.run_outer('success')
        self.assertTrue(result['passed']);self.assertEqual(result['supervisor_exit_code'],0)
        self.assertEqual(read(attempt/'review_result.json')['status'],'COMPLETE')
        self.assertFalse((attempt/'review_error.json').exists())

    def test_actual_supervisor_unwritable_final_summary_keeps_explicit_incomplete_and_charge(self):
        attempt,result,_=self.run_outer('final_write_error')
        self.assertEqual(result['status'],'INCOMPLETE')
        self.assertTrue(result['completed_ledger_not_assumed'])
        self.assertEqual(read(attempt/'attempt_end.json')['remaining_app_slots'],1)

    def test_actual_supervisor_summary_type_error_uses_small_failure_result(self):
        attempt,result,first=self.run_outer('summary_serialization_error')
        self.assertEqual(result['review_status'],'COMPLETE')
        self.assertEqual(result['classification'],'SUPERVISOR_PERSISTENCE_ERROR')
        self.assertEqual(result['original_runtime_first_failure'],first)
        self.assertEqual(read(attempt/'review_error.json')['type'],'TypeError')
        self.assertEqual(read(attempt/'review_error.json')['phase'],'FINAL_SUMMARY_SERIALIZATION')
        self.assertEqual(read(attempt/'review_result.json')['status'],'COMPLETE')

    def test_real_role_snapshot_persists_each_observed_exit_before_handle_loss(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        registry=object.__new__(s.RoleProcessRegistry)
        registry.persist_all_observed_exits=True;registry.durable_exit_identities=set();registry.started=time.monotonic()
        registry.identity_path=Path(temporary.name)/'process_identity_observations.jsonl'
        registry.identity_path.write_text('',encoding='utf-8')
        registry.roles=SimpleNamespace(identities={1:{'role':'CORE'},2:{'role':'AUXILIARY'}})
        registry.records={1:{'pid':1},2:{'pid':2}}
        samples=[dict(pid=1,creation_filetime=101,ownership='verified_same_attempt_job',actual_exit_code=0),
            dict(pid=2,creation_filetime=102,ownership='verified_same_attempt_job',actual_exit_code=259)]
        verified=[]
        with patch.object(s.NativeProcessRegistry,'snapshot',side_effect=lambda:copy.deepcopy(samples)), \
                patch.object(registry,'verify_held_identity',side_effect=lambda row:verified.append(row['pid'])):
            registry.snapshot();registry.snapshot();samples[1]['actual_exit_code']=7;registry.snapshot()
        saved=[json.loads(line) for line in registry.identity_path.read_text(encoding='utf-8').splitlines()]
        self.assertEqual([(r['pid'],r['creation_filetime'],r['actual_exit_code']) for r in saved],[(1,101,0),(2,102,7)])
        self.assertEqual(verified,[1,2]);self.assertTrue(all(r['event']=='HELD_IDENTITY_EXIT_OBSERVED' for r in saved))

if __name__=='__main__':unittest.main(verbosity=2)

"""CPU fake ports for held identity and closeout reader races; no OS calls."""
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
sys.path.insert(0,str(Path(__file__).parent))
import supervise_cr12_carrier_poisson_reference as s
import _cr12_role_aware_closeout as c
from test_cr12_role_aware_closeout import helpers, process_rows, scenario, sealed_entry, summarize


def fake_registry():
    registry=object.__new__(s.RoleProcessRegistry)
    registry.started=0.;registry.exited_listed_observed=set();registry.auxiliary_reclaim_requested=set()
    observations=[];registry.record_identity=observations.append
    rows=process_rows();codes={row['pid']:0 for row in rows}
    def belongs(handle,job,output):output._obj.value=True;return True
    kernel=SimpleNamespace(GetProcessId=lambda handle:handle,IsProcessInJob=belongs)
    registry.kernel=kernel
    registry.job=SimpleNamespace(kernel=kernel,handle=777,exit_code=lambda handle:codes[handle])
    registry.records={row['pid']:dict(pid=row['pid'],handle=row['pid'],creation_filetime=row['creation_filetime'],
        ownership=row['ownership'],borrowed_handle=False,
        native_identity={key:row[key] for key in ('image_path','parent_pid')},
        execution_metadata={key:row[key] for key in ('image_sha256','command_line')}) for row in rows}
    events=[]
    registry.roles=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22,record=events.append)
    return registry,codes,observations,events


class FabricOffCloseoutRaceTests(unittest.TestCase):
    def test_exited_held_identity_still_listed_preserves_registry_and_role(self):
        registry,codes,observations,events=fake_registry()
        with patch.object(s,'creation_time',side_effect=lambda kernel,handle:registry.records[handle]['creation_filetime']):
            registry.observe([21,22,23,24])
            registry.observe([21,22,23,24])
        self.assertEqual(len(observations),4)
        self.assertTrue(all(row['event']=='EXITED_HELD_IDENTITY_STILL_LISTED' for row in observations))
        self.assertEqual(set(registry.records),{21,22,23,24})
        self.assertEqual(registry.roles.identities[22]['role'],c.CORE)
        self.assertEqual(registry.roles.identities[23]['role'],c.AUXILIARY)
        self.assertEqual(len([row for row in events if row['event']=='role_discovered']),4)
        self.assertEqual([r['actual_exit_code'] for r in registry.snapshot()],[0,0,0,0])

    def test_actual_held_pid_or_creation_change_is_rejected_before_role_observation(self):
        for kind in ('pid','creation'):
            with self.subTest(kind=kind):
                registry,codes,observations,events=fake_registry()
                if kind=='pid':registry.kernel.GetProcessId=lambda handle:999
                with patch.object(s,'creation_time',return_value=999 if kind=='creation' else 101):
                    with self.assertRaises(RuntimeError):registry.observe([21])
                self.assertEqual(observations[-1]['event'],'HELD_IDENTITY_MISMATCH')
                self.assertEqual(events,[])
                self.assertEqual(registry.records[21]['creation_filetime'],101)

    def test_core_or_unknown_writer_alive_never_opens_result_file(self):
        for kind in ('core','unknown','unregistered','missing_target'):
            with self.subTest(kind=kind):
                registry,codes,observations,events=fake_registry()
                for row in registry.snapshot():registry.roles.observe(row,1.)
                if kind=='core':codes[22]=259
                elif kind=='unknown':
                    registry.roles.identities[23]['role']=c.UNKNOWN;codes[23]=259
                elif kind=='unregistered':registry.roles.identities.pop(24)
                else:registry.roles.target_pid=999
                with patch.object(s.owned,'read_entry_result',side_effect=AssertionError('Must not open live writer output')) as read:
                    registry.reclaim_helpers(attempt=Path('CPU_ONLY'),budget=SimpleNamespace(closing=20.),
                        journal=Path('CPU_ONLY/force.jsonl'),result={})
                read.assert_not_called()
        registry,codes,_,_=fake_registry()
        for row in registry.snapshot():registry.roles.observe(row,1.)
        codes[23]=codes[24]=259
        with patch.object(s.owned,'read_entry_result',return_value=(sealed_entry(),None)) as read, \
             patch.object(s.time,'monotonic',return_value=21.):
            registry.reclaim_helpers(attempt=Path('CPU_ONLY'),budget=SimpleNamespace(closing=20.),
                journal=Path('CPU_ONLY/force.jsonl'),result={})
        read.assert_called_once()

    def test_emergency_group_has_all_requests_before_action_and_returns_after(self):
        for close in (False,True):
            with self.subTest(close=close):
                registry,codes,_,_=fake_registry();codes[21]=codes[22]=259
                trace=[];result={}
                def action(*args):
                    self.assertEqual(len([x for x in trace if x[0]=='force' and x[1]['event']=='request']),2)
                    trace.append(('action',args))
                    codes[21]=codes[22]=1 if close else 124
                    return True
                registry.kernel.TerminateJobObject=action;registry.kernel.CloseHandle=action
                registry.observe=lambda pids:(_ for _ in ()).throw(AssertionError('No recursive role observation'))
                def record(path,row):trace.append(('force' if Path(path).name=='force.jsonl' else 'action_record',copy.deepcopy(row)))
                with patch.object(s,'creation_time',side_effect=lambda kernel,handle:registry.records[handle]['creation_filetime']), \
                     patch.object(s,'append_force',side_effect=record), \
                     patch.object(s.ctypes,'set_last_error'),patch.object(s.ctypes,'get_last_error',return_value=0):
                    s.execution_job_force(registry,[21,22],Path('CPU_ONLY/force.jsonl'),0.,'synthetic_emergency',close=close,result=result)
                force=[x[1] for x in trace if x[0]=='force']
                self.assertEqual([x['event'] for x in force],['request','request','return','return'])
                self.assertEqual({x['pid'] for x in force},{21,22})
                self.assertTrue(all(x['ownership']=='verified_same_attempt_job' for x in force))
                self.assertTrue(all(x['returned'] for x in force if x['event']=='return'))
                self.assertEqual([x['event'] for t,x in trace if t=='action_record'],['request','return'])
                self.assertNotIn('unidentified_job_close',result)
                self.assertEqual(registry.job.handle,None if close else 777)

    def test_unknown_or_foreign_emergency_identity_remains_incomplete_and_cannot_advance(self):
        for kind in ('missing','foreign'):
            with self.subTest(kind=kind):
                registry,codes,_,_=fake_registry();codes[23]=259;written=[];result={}
                registry.add=lambda pid:(_ for _ in ()).throw(OSError('SYNTHETIC identity query failure'))
                if kind=='foreign':
                    def no_member(handle,job,output):output._obj.value=False;return True
                    registry.kernel.IsProcessInJob=no_member
                registry.kernel.TerminateJobObject=lambda *args:True
                with patch.object(s,'creation_time',side_effect=lambda kernel,handle:registry.records[handle]['creation_filetime']), \
                     patch.object(s,'append_force',side_effect=lambda path,row:written.append((Path(path).name,copy.deepcopy(row)))), \
                     patch.object(s.ctypes,'set_last_error'),patch.object(s.ctypes,'get_last_error',return_value=0):
                    s.execution_job_force(registry,[999 if kind=='missing' else 23],Path('CPU_ONLY/force.jsonl'),0.,
                        'synthetic_unknown_emergency',result=result)
                self.assertFalse(result['unidentified_job_close']['record_complete'])
                self.assertEqual(result['unidentified_job_close']['targets'],'PARTIALLY_UNKNOWN')
                self.assertTrue(result['unidentified_job_close']['unknown_identities'])
                self.assertFalse(any(path=='force.jsonl' for path,row in written))
                rows,events,outer=scenario();outer.update(result)
                self.assertFalse(summarize(rows,events,outer)['advance_allowed'])

    def test_unsuccessful_emergency_api_records_return_before_raising(self):
        registry,codes,_,_=fake_registry();codes[22]=259;written=[];result={}
        registry.kernel.TerminateJobObject=lambda *args:False
        with patch.object(s,'creation_time',side_effect=lambda kernel,handle:registry.records[handle]['creation_filetime']), \
             patch.object(s,'append_force',side_effect=lambda path,row:written.append((Path(path).name,copy.deepcopy(row)))), \
             patch.object(s.ctypes,'set_last_error'),patch.object(s.ctypes,'get_last_error',return_value=5):
            with self.assertRaises(OSError):
                s.execution_job_force(registry,[22],Path('CPU_ONLY/force.jsonl'),0.,'synthetic_api_failure',result=result)
        force=[row for path,row in written if path=='force.jsonl']
        self.assertEqual([row['event'] for row in force],['request','return'])
        self.assertFalse(force[-1]['returned']);self.assertEqual(force[-1]['winerror'],5)
        self.assertEqual(force[-1]['actual_exit_code'],259)
        self.assertFalse(result['emergency_job_actions'][0]['returned'])


if __name__=='__main__':unittest.main(verbosity=2)

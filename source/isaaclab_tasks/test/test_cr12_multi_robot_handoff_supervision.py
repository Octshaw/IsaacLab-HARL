"""M2 handoff group and future closeout observer; CPU processes, never a Kit App."""
from __future__ import annotations

from contextlib import contextmanager
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import ModuleType,SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_multi_robot_profile as profile
import _cr12_multi_robot_supervision as admission
import _cr12_role_aware_closeout as closeout
from _cr12_two_task_run_group import validate_run_group,is_multi_robot_handoff_group
import supervise_cr12_multi_robot_baseline as selector
import supervise_cr12_carrier_poisson_reference as shared
from test_cr12_role_aware_closeout import helpers


def private_sealed_entry():
    return dict(candidate=profile.CANDIDATE,sealed_probe={'last_observed':{}},
        runtime={'stopped_event_observed':True},simulation_stop_requested=True,
        simulation_stop_returned=True,simulation_stopped_event_observed=True,
        source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',source_exit_cleanup=dict(
            schema='cr12_private_source_exit_v1',mode='IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF',
            status='RETURNED',original_on_shutdown_called=False,
            fabric_restore='NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT',subscriptions_released=True,
            source_views_released=True,tensor_restore_returned=True,tensor_api_released=True,
            preconditions=dict(fabric_enabled=False,simulation_stopped=True,owner_absent=True,
                target_gate_closed=True,immediate_app_exit=True)))


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines()]


@contextmanager
def held_cpu_processes(attempt,codes):
    """Use the production Job and registry against short, suspended CPU children."""
    started=time.monotonic();job=shared.owned.WindowsJob();registry=None;children=[]
    try:
        registry=shared.RoleProcessRegistry(job,attempt=attempt,started=started,
            frozen=dict(candidate=profile.CANDIDATE,closeout_policy=closeout.closeout_policy(),helper_images=helpers()))
        for code in codes:
            child=subprocess.Popen([sys.executable,'-I','-S','-B','-c','import sys;sys.exit('+str(code)+')'],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW|0x00000004)
            children.append(child)
            try:job.assign(child)
            except BaseException:
                child.kill();child.wait(timeout=10);raise
            registry.add(child.pid,suspended_handle=shared.wintypes.HANDLE(int(child._handle)))
        registry.roles.launch_pid=children[0].pid
        registry.bind_target(children[1].pid)
        registry.observe([child.pid for child in children])
        yield registry,job,children,started
    finally:
        # Only this context's Job can be closed; no name-based cleanup.
        job.close()
        for child in children:child.wait(timeout=10)
        if registry is not None:registry.close()


class HandoffSupervisionTests(unittest.TestCase):
    def test_new_group_authorization_keeps_profile_budget_and_independent_ledger(self):
        with tempfile.TemporaryDirectory() as temp:
            auth=Path(temp)/'request.txt';auth.write_text('CPU_SYNTHETIC_AUTHORIZATION',encoding='utf-8')
            digest=hashlib.sha256(auth.read_bytes()).hexdigest()
            output=ROOT/'logs/scan_assignment/20261030_cr12_m2_handoff_recovery'
            group=dict(schema='cr12_multi_robot_run_group_v1',group_id=output.name,
                output_relative_path=output.relative_to(ROOT).as_posix(),authorization=dict(path=str(auth),sha256=digest))
            frozen=dict(run_group=group,request_sha256=digest)
            self.assertTrue(is_multi_robot_handoff_group(frozen))
            self.assertEqual(validate_run_group(frozen,candidate_contract=profile),output)
            self.assertEqual(admission.required_cpu_inputs(frozen),
                admission.NEW_CPU_SOURCES|admission.HANDOFF_CPU_SOURCES|admission.HANDOFF_CPU_TESTS)
            self.assertEqual(admission.required_cpu_inputs({}),admission.NEW_CPU_SOURCES|admission.NEW_CPU_TESTS)
            saved={k:v for k,v in vars(shared).items() if k.isupper()}
            try:
                selector.configure(output)
                self.assertEqual(shared.OUTPUT,output)
                self.assertEqual(shared.CANDIDATE,profile.CANDIDATE)
                self.assertEqual(shared.app_limit(),2);self.assertEqual(shared.cumulative_tree_limit(),9000)
                self.assertEqual(shared.LIMITS,profile.LIMITS)
                self.assertEqual(shared.attempt_path(1),output/'attempt_01')
            finally:
                for key,value in saved.items():setattr(shared,key,value)
            for mode in ('authorization','group_id','outside_root','old_two_task'):
                with self.subTest(mode=mode):
                    bad=copy.deepcopy(frozen)
                    if mode=='authorization':bad['request_sha256']='0'*64
                    elif mode=='group_id':bad['run_group']['group_id']='20261029_cr12_multi_robot_baseline'
                    elif mode=='outside_root':bad['run_group']['output_relative_path']='../20261030_cr12_m2_handoff_recovery'
                    else:bad['run_group']['output_relative_path']='logs/scan_assignment/20261028_cr12_two_task_recovery'
                    with self.assertRaises(ValueError):validate_run_group(bad,candidate_contract=profile)

    def test_handoff_reads_only_exact_small_cached_references(self):
        frozen=dict(run_group={'group_id':'20261030_cr12_m2_handoff_recovery'},
            multi_robot_references={name:'cpu-digest' for name in admission.REFERENCES},
            handoff_references={name:'cpu-digest' for name in admission.HANDOFF_REFERENCES})
        paths=[]
        with patch.object(admission,'sha',side_effect=lambda path:(paths.append(Path(path)) or 'cpu-digest')):
            self.assertTrue(admission.read_prior(frozen))
            self.assertEqual({p.relative_to(ROOT).as_posix() for p in paths},
                set(admission.REFERENCES)|set(admission.HANDOFF_REFERENCES))
            self.assertFalse(any(p.suffix=='.jsonl' or p.name=='probe_trace.jsonl' for p in paths))
            bad=copy.deepcopy(frozen);bad['handoff_references'].pop(admission.HANDOFF_REFERENCES[0])
            with self.assertRaisesRegex(ValueError,'failure-prefix'):admission.read_prior(bad)
            old=copy.deepcopy(frozen);old['run_group']['group_id']='20261029_cr12_multi_robot_baseline'
            old.pop('handoff_references');self.assertTrue(admission.read_prior(old))

    def test_new_group_automatic_review_requires_handoff_and_cache_binds_requirement(self):
        with tempfile.TemporaryDirectory() as temp:
            attempt=Path(temp)/'20261030_cr12_m2_handoff_recovery'/'attempt_01';attempt.mkdir(parents=True)
            identity=dict(attempt=str(attempt.resolve()),attempt_index=1,profile=profile.CANDIDATE,case_id=profile.CASE)
            reference=dict(identity=identity,last_sequence=1)
            entry=dict(runtime={'raw_evidence_ref':reference},sealed_probe={'raw_evidence_ref':reference})
            (attempt/'result.json').write_text(json.dumps(entry),encoding='utf-8')
            (attempt/'probe_trace.jsonl').write_text('{"CPU_SYNTHETIC_REQUIREMENT_CHECK":true}\n',encoding='utf-8')
            calls=[];module=ModuleType('_cr12_multi_robot_review')
            def review(*args,**kwargs):
                calls.append(kwargs)
                return dict(verified=False,complete=False,errors=['SYNTHETIC_INCOMPLETE_PREFIX'],
                    transport=dict(integrity_verified=True,decode_passes=1))
            module.review_attempt_raw=review
            with patch.dict(sys.modules,{'_cr12_multi_robot_review':module}):
                first=admission.raw_checks(entry,attempt,shared=shared)
                second=admission.raw_checks(entry,attempt,shared=shared)
            self.assertEqual(len(calls),1);self.assertIs(calls[0]['require_handoff'],True)
            self.assertEqual(first['raw_decodes_this_call'],1);self.assertEqual(second['raw_decodes_this_call'],0)
            self.assertFalse(second['complete'])
            saved=json.loads((attempt/'m2_independent_review.json').read_text(encoding='utf-8'))
            self.assertIs(saved['binding']['require_handoff'],True)

    @unittest.skipUnless(os.name=='nt','Actual held-handle observer is Windows-specific')
    def test_future_m2_core_event_uses_actual_cpu_handles_current_clock_and_private_seal(self):
        with tempfile.TemporaryDirectory() as temp:
            attempt=Path(temp)
            with held_cpu_processes(attempt,[0,0]) as (registry,job,children,started):
                closing=time.monotonic();budget=SimpleNamespace(closing=closing)
                arguments=dict(attempt=attempt,budget=budget,journal=attempt/'force.jsonl',result={})
                with patch.object(shared.owned,'read_entry_result',side_effect=AssertionError('Live core must not read writer output')):
                    registry.reclaim_helpers(**arguments)
                for child in children:job.resume(child)
                for child in children:self.assertEqual(child.wait(timeout=10),0)
                # Same empty-active observation as the last real supervisor loop.
                registry.observe([])
                entry=private_sealed_entry();unsealed=copy.deepcopy(entry)
                unsealed['source_exit_cleanup']['status']='NOT_RETURNED'
                (attempt/'result.json').write_text(json.dumps(unsealed),encoding='utf-8')
                registry.reclaim_helpers(**arguments)
                self.assertFalse(any(row['event']=='core_normal_exit_observed' for row in read_rows(registry.role_path)))
                (attempt/'result.json').write_text(json.dumps(entry),encoding='utf-8')
                before=time.monotonic()-started
                registry.reclaim_helpers(**arguments)
                after=time.monotonic()-started
                registry.reclaim_helpers(**arguments)
                records=registry.snapshot();events=read_rows(registry.role_path)
                core=[row for row in events if row['event']=='core_normal_exit_observed']
                self.assertEqual(len(core),1)
                self.assertLessEqual(before,core[0]['observed_at']);self.assertLessEqual(core[0]['observed_at'],after)
                self.assertEqual(core[0]['pids'],sorted(child.pid for child in children))
                identities=read_rows(registry.identity_path)
                held=[row for row in identities if row['event']=='HELD_IDENTITY_EXIT_OBSERVED']
                self.assertEqual(len(held),2)
                self.assertEqual({(r['pid'],r['creation_filetime'],r['actual_exit_code']) for r in held},
                    {(r['pid'],r['creation_filetime'],0) for r in records})
                outer=dict(conda_pid=children[0].pid,target_pid=children[1].pid,
                    closeout_started_elapsed_s=closing-started,all_owned_processes_exited=True,
                    remaining_owned_pids=[],forced_termination_any=False,force_events=[],force_record_complete=True,
                    owned_process_identities_complete=True,supervisor_errors=[],timed_out=False)
                result=closeout.summarize_closeout(entry,outer,records,events,
                    policy=closeout.closeout_policy(),helper_images=helpers(),experiment_pass=False)
                self.assertEqual(result['core_exit_status'],'CORE_NATURAL_EXIT_PASS')
                self.assertTrue(result['resource_closeout_pass']);self.assertFalse(result['advance_allowed'])
                self.assertFalse((attempt/'force.jsonl').exists())
                self.evidence=dict(scope='ACTUAL_WINDOWS_HELD_CPU_PROCESSES_SYNTHETIC_PRIVATE_SEAL',
                    processes_created=2,apps_created=0,core_event=core[0],held_exit_records=held,
                    core_producer_changed=False,historical_timestamps_written=False,
                    resource_closeout_pass=result['resource_closeout_pass'],experiment_pass=False)

    @unittest.skipUnless(os.name=='nt','Actual held-handle observer is Windows-specific')
    def test_actual_nonzero_cpu_core_exit_is_durable_but_never_normal_core_event(self):
        with tempfile.TemporaryDirectory() as temp:
            attempt=Path(temp)
            with held_cpu_processes(attempt,[0,7]) as (registry,job,children,started):
                budget=SimpleNamespace(closing=time.monotonic())
                (attempt/'result.json').write_text(json.dumps(private_sealed_entry()),encoding='utf-8')
                for child in children:job.resume(child)
                self.assertEqual([child.wait(timeout=10) for child in children],[0,7])
                registry.observe([])
                with patch.object(shared.owned,'read_entry_result',side_effect=AssertionError('Nonzero core must not claim normal seal')):
                    registry.reclaim_helpers(attempt=attempt,budget=budget,journal=attempt/'force.jsonl',result={})
                events=read_rows(registry.role_path);held=read_rows(registry.identity_path)
                self.assertFalse(any(row['event']=='core_normal_exit_observed' for row in events))
                self.assertEqual(sorted(row['actual_exit_code'] for row in held if row['event']=='HELD_IDENTITY_EXIT_OBSERVED'),[0,7])
                self.assertFalse((attempt/'force.jsonl').exists())
                self.evidence=dict(scope='ACTUAL_WINDOWS_HELD_CPU_PROCESSES',processes_created=2,
                    apps_created=0,actual_exit_codes=[0,7],normal_core_event=False,nonzero_preserved=True)


if __name__=='__main__':unittest.main(verbosity=2)

"""Supplemental absence audit allows new engineering INIT, never old qualification."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import supervise_cr12_carrier_poisson_reference as s
import _cr12_fabric_off_execution_contract as contract
import test_cr12_fabric_off_execution_supervisor as fixture_module
from test_cr12_carrier_poisson_supervisor import write


class RecoveryAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixture_module.ExecutionSupervisorTests(methodName='runTest');self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        frozen,entry,outer=self.fixture.records()
        guard="RuntimeError('Active Job PID reused after held identity exited; conservative emergency closeout required')"
        outer.update(supervisor_errors=[guard,'cleanup: '+guard,'job_close: '+guard],
            all_owned_processes_exited=None,owned_process_identities_complete=False,force_record_complete=False,
            forced_termination_any=None,advance_allowed=False,init_qualification=False,milestone_stop_required=True,
            milestone_reason='owned_remainder_unresolved',unidentified_job_close=dict(api='CloseHandle(KILL_ON_JOB_CLOSE)',
                returned=True,targets='UNKNOWN',record_complete=False,request_wall_time_s=100.))
        entry['secondary_failures']=[dict(phase='stop',message='[WinError 5] result.json.tmp -> result.json')]
        write(s.attempt_path(1)/'result.json',entry);self.fixture.complete(1,frozen,outer)
        (self.fixture.f.root/s.SELF).write_text('# SYNTHETIC repaired identity/closeout observer')
        self.fixed=self.fixture.frozen(2,kind='reviewed_engineering_fix')
        extra='source/isaaclab_tasks/test/test_cr12_fabric_off_closeout_races.py'
        path=self.fixture.f.root/extra;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# SYNTHETIC CPU repair coverage')
        self.fixed['direct_input_sha256'][extra]=s.owned.sha(path)
        source='scripts/environments/_cr12_owned_process.py'
        self.audit=dict(schema='cr12_execution_supplemental_closeout_v1',candidate=contract.CANDIDATE,attempt_index=1,
            outcome='PRIOR_ATTEMPT_CLOSED_FOR_ENGINEERING_RECOVERY_ONLY',original_qualification_unchanged=True,
            init_qualification=False,read_only_audit=True,no_process_created=True,observed_at_unix_seconds=200.,
            all_queried_identities_absent=True,
            bindings={name:s.owned.sha(s.attempt_path(1)/name) for name in
                ('preflight.json','result.json','supervisor_result.json','force_events.jsonl','process_roles.jsonl')},
            identities=[dict(pid=r['pid'],creation_filetime=r['creation_filetime'],original_actual_exit_code=0,
                status='ABSENT',open_process_winerror=87) for r in outer['owned_process_exit_records']],
            job_close=dict(returned=True,targets='UNKNOWN',kill_on_job_close=True,breakaway_allowed=False,
                source_path=source,source_sha256=frozen['direct_input_sha256'][source]),
            repair_source_sha256={path:self.fixed['direct_input_sha256'][path] for path in (s.SELF,extra)})
        self.auditpath=s.OUTPUT/'repro/closeout_audit.json'
        self.bind_audit(self.fixed,self.audit)

    def bind_audit(self,frozen,audit):
        write(self.auditpath,audit)
        frozen['closeout_recovery_audit']=dict(path=self.auditpath.relative_to(s.ROOT).as_posix(),sha256=s.owned.sha(self.auditpath))

    def test_exact_closed_audit_admits_new_init_but_keeps_failed_original_immutable(self):
        hashes=dict(self.audit['bindings'])
        s._validate_common(self.fixed,2);s.admit_case(2,self.fixed)
        prior=s.reconcile_attempt(1)
        self.assertFalse(prior['advance_allowed']);self.assertFalse(prior['init_qualification'])
        self.assertTrue(prior['milestone_stop_required'])
        self.assertEqual(hashes,{name:s.owned.sha(s.attempt_path(1)/name) for name in hashes})
        with patch.object(s,'cumulative_tree_seconds',return_value=3600.),self.assertRaises(ValueError):s.admit_case(2,self.fixed)

    def test_missing_stale_partial_or_unqualified_absence_does_not_override_stop(self):
        bad=copy.deepcopy(self.fixed);del bad['closeout_recovery_audit']
        with self.assertRaises(ValueError):s.admit_case(2,bad)
        for problem in ('hash','binding','missing_identity','duplicate','live','access_denied','birth',
                'qualify_old','not_readonly','old_timestamp','breakaway','unbound_repair'):
            with self.subTest(problem=problem),self.assertRaises(ValueError):
                f=copy.deepcopy(self.fixed);audit=copy.deepcopy(self.audit)
                if problem=='hash':f['closeout_recovery_audit']['sha256']='0'*64
                elif problem=='binding':audit['bindings']['supervisor_result.json']='0'*64
                elif problem=='missing_identity':audit['identities'].pop()
                elif problem=='duplicate':audit['identities'][1]=copy.deepcopy(audit['identities'][0])
                elif problem=='live':audit['identities'][0]['status']='ALIVE'
                elif problem=='access_denied':audit['identities'][0]['open_process_winerror']=5
                elif problem=='birth':audit['identities'][0]['creation_filetime']+=1
                elif problem=='qualify_old':audit['init_qualification']=True
                elif problem=='not_readonly':audit['read_only_audit']=False
                elif problem=='old_timestamp':audit['observed_at_unix_seconds']=99.
                elif problem=='breakaway':audit['job_close']['breakaway_allowed']=True
                else:audit['repair_source_sha256'][s.SELF]='0'*64
                if problem!='hash':self.bind_audit(f,audit)
                s.admit_case(2,f)

    def test_supplemental_audit_cannot_admit_target_or_ordinary_same_configuration_retry(self):
        for case,kind in ((contract.TARGET,'conditional_target'),(contract.INIT,'same_condition_retry'),
                (contract.INIT,'initial_case')):
            with self.subTest(case=case,kind=kind),self.assertRaises(ValueError):
                bad=copy.deepcopy(self.fixed);bad['case_id']=bad['run_role']=case
                bad['fabric_contract']=contract.fabric_contract(case);bad['limits']=contract.limits(case)
                bad['recovery_reason']['kind']=kind;s._validate_common(bad,2)
        outer=s.owned.read_json(s.attempt_path(1)/'supervisor_result.json')
        for field,value in [('supervisor_errors',['unrelated failure']),('native_fault_evidence',[{'fatal':700}]),
                ('advance_allowed',True),('case_id',contract.TARGET)]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                changed=copy.deepcopy(outer);changed[field]=value
                s.validate_execution_closeout_recovery(self.fixed,1,changed)


if __name__=='__main__':unittest.main(verbosity=2)

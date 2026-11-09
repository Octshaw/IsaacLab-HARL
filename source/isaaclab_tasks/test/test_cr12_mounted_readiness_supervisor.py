"""Readiness raw reviewer over actual runtime ports and explicit CPU USD fixture."""
import copy
import unittest
from unittest.mock import patch
import test_cr12_mounted_transfer_supervisor as old
from test_cr12_mounted_readiness import Fixture
import _cr12_mounted_readiness_supervision as h
import _cr12_mounted_readiness_contract as c

class ReadinessSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.helper=old.MountedTransferSupervisorTests();self.helper.setUp();self.addCleanup(self.helper.doCleanups)

    def records(self,n=2,unready=False):
        class Inputs(Fixture):
            def __init__(self):super().__init__();self.count=0
            def step(self):
                self.count+=1
                twist=[.0002,0,0,0,0,0] if self.count<= (4 if unready else n-2) else None
                return super().step(twist)
        return self.helper.records(fixture_factory=Inputs,callback_count=4 if unready else n+3,candidate_contract=c)

    def test_raw_complete_variable_owner_count_and_exhausted_prefix(self):
        for n,unready in ((2,False),(3,False),(4,False),(4,True)):
            with self.subTest(n=n,unready=unready):
                _,entry,outer,fixture=self.records(n,unready)
                checked=h.raw_checks(entry,old.s.attempt_path(2),shared=old.s)
                self.assertEqual(checked['errors'],[])
                self.assertEqual(checked['complete'],not unready)
                self.assertEqual(checked['valid_failure_prefix'],unready)

    def test_raw_tampered_readiness_freeze_clock_physics_or_carrier_rejected(self):
        _,entry,outer,fixture=self.records()
        for kind in ('decision','controller','freeze','carrier','physics','target','clock','hold'):
            with self.subTest(kind=kind):
                rows=copy.deepcopy(fixture.rows);bad=copy.deepcopy(entry)
                def one(name):return next(r for r in rows if r.get('event')==name)
                if kind=='decision':one('mounted_readiness_sample')['evidence']['decision']['linear_speed_mps']=9.
                elif kind=='controller':one('mounted_readiness_sample')['evidence']['controller']['generation']=1
                elif kind=='freeze':one('mounted_q_ref_frozen')['evidence']['actual_q'][0]=3.
                elif kind=='carrier':one('mounted_readiness_sample')['evidence']['carrier_actual']['pose_xyzw'][0]=4.
                elif kind=='physics':one('physics_post')['callback_dt_s']*=2
                elif kind=='target':one('target_before')['submitted_input']['target'][0][0]+=.1
                elif kind=='clock':bad['runtime']['evidence_clocks']['last_accepted_motion_clock']=None
                else:rows.remove(one('mounted_hold'))
                self.helper.a.save(old.s.attempt_path(2),bad,outer,rows)
                self.assertFalse(h.raw_checks(bad,old.s.attempt_path(2),shared=old.s)['complete'])

    def test_actual_native_acceleration_failure_is_replayed_without_full_motion(self):
        class BadResponse(Fixture):
            def __init__(self):super().__init__();self.count=0
            def step(self):
                self.count+=1
                return super().step([.02,0,0,0,0,0] if self.count==3 else None)
        _,entry,outer,f=self.helper.records(fixture_factory=BadResponse,callback_count=3,candidate_contract=c)
        self.assertEqual(entry['runtime']['first_failure']['category'],'MOBILE_NATIVE')
        checked=h.failure_prefix_checks(entry,old.s.attempt_path(2),shared=old.s)
        self.assertTrue(checked['complete'],checked)
        self.assertEqual(checked['reproduced']['details']['metric'],'base_linear_acceleration_mps2')

    def test_distinct_new_ledger_admission_and_no_retry_after_valid_stop(self):
        frozen=dict(attempt_index=1,recovery_reason=dict(kind='bounded_readiness'))
        with patch.object(h,'read_prior',return_value=True):
            h.admit_case(1,frozen,{},shared=old.s)
            for index,state in ((2,{}),(5,{}),(1,{1:{'events':['reserved']}})):
                with self.subTest(index=index),self.assertRaises(ValueError):h.admit_case(index,frozen,state,shared=old.s)
        old_frozen=dict(direct_input_sha256={'x':'old'})
        revised=dict(direct_input_sha256={'x':'new'},recovery_reason=dict(kind='reviewed_engineering_fix',
            repair=dict(changed_paths=['x'],reference_sha256={'x':'old'},current_sha256={'x':'new'},physical_contract_unchanged=True,evidence=[])))
        ledger={1:dict(events=['completed'])}
        def read(path):return dict(all_owned_processes_exited=True,remaining_owned_pids=[]) if path.name=='supervisor_result.json' else old_frozen
        with patch.object(h,'read_prior',return_value=True),patch.object(h,'read_json',side_effect=read),\
             patch.object(h.previous,'review'),patch.object(old.s,'cumulative_tree_seconds',return_value=30),\
             patch.object(old.s,'reconcile_attempt',return_value=dict(owned_remainder_status='OWNED_REMAINDER_ZERO',resource_closeout_pass=True,milestone_stop_required=False)):
            h.admit_case(2,revised,ledger,shared=old.s)

if __name__=='__main__':unittest.main()

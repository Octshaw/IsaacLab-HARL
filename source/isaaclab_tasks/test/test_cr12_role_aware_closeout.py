"""Role/closeout policy against synthetic held identities; no OS process calls."""
import copy
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_role_aware_closeout as c


def helpers():
    return {key:dict(path=path,sha256=('a' if key=='ngx_update' else 'b')*64,purpose=c.HELPER_PURPOSES[key])
        for key,path in c.HELPER_PATHS.items()}


def process_rows():
    specs=helpers()
    def row(pid,parent,path,sha='0'*64):
        return dict(pid=pid,parent_pid=parent,creation_filetime=pid+80,image_path=path,image_sha256=sha,
            command_line='"'+path+'"',ownership='verified_same_attempt_job',actual_exit_code=0)
    return [row(21,1,'D:/miniconda3/Scripts/conda.exe'),row(22,21,'C:/isaacenvs/isaac45_harl/python.exe'),
        row(23,22,specs['ngx_update']['path'],specs['ngx_update']['sha256']),
        row(24,23,specs['conhost']['path'],specs['conhost']['sha256'])]


def sealed_entry():
    return dict(sealed_probe={'last_observed':{}},runtime={'stopped_event_observed':True},
        simulation_stop_requested=True,simulation_stop_returned=True,
        simulation_stopped_event_observed=True,source_on_shutdown_returned=True)


def scenario(*,controlled=False,core_time=21.,closing=20.):
    rows=process_rows();events=[]
    tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22,record=events.append)
    for row in rows:tracker.observe(row,1.)
    outer=dict(conda_pid=21,target_pid=22,all_owned_processes_exited=True,remaining_owned_pids=[],
        forced_termination_any=controlled,force_record_complete=True,owned_process_identities_complete=True,
        supervisor_errors=[],force_events=[],entry_result_sha256='e'*64,closeout_started_elapsed_s=closing,timed_out=False)
    if controlled:
        for row in rows[2:]:row['actual_exit_code']=259
    tracker.reclaim_decision(rows,now=core_time,closing_at=closing,sealed_stop=True)
    if controlled:
        force_time=min(core_time+10,closing+55)+.05
        decision=tracker.reclaim_decision(rows,now=force_time,closing_at=closing,sealed_stop=True)
        tracker._emit(dict(decision,event='helper_reclaim_decision',observed_at=force_time,closing_at=closing,
            sealed_stop_evidence=True,entry_result_sha256=outer['entry_result_sha256'],
            core_exit_records=[copy.deepcopy(row) for row in rows[:2]]))
        for row in rows[2:]:
            row['actual_exit_code']=124
            outer['force_events'].append(dict(event='request',pid=row['pid'],reason='role_aware_auxiliary_reclaim',elapsed_seconds=force_time+.01))
    return rows,events,outer


def summarize(rows,events,outer,entry=None,passed=True):
    return c.summarize_closeout(entry or sealed_entry(),outer,rows,events,
        policy=c.closeout_policy(),helper_images=helpers(),experiment_pass=passed)


class RoleAwareCloseoutTests(unittest.TestCase):
    def test_exact_owned_helper_identity_and_conservative_negatives(self):
        rows,events,outer=scenario();result=summarize(rows,events,outer)
        self.assertTrue(result['advance_allowed'],result)
        self.assertEqual(result['role_counts'],dict(CORE=2,AUXILIARY=2,UNKNOWN=0))
        for field,value in [('image_path','C:/Other/nvngx_update.exe'),('image_sha256','c'*64),
            ('command_line','UNKNOWN'),('parent_pid',21),('ownership','UNKNOWN'),('creation_filetime',1)]:
            with self.subTest(field=field):
                tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22)
                for row in rows[:2]:tracker.observe(row,1.)
                row=dict(rows[2]);row[field]=value;tracker.observe(row,2.)
                self.assertEqual(tracker.identities[23]['role'],c.UNKNOWN)

    def test_late_parent_revision_and_pid_reuse_preserve_discovery(self):
        rows=process_rows();events=[]
        tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22,record=events.append)
        tracker.observe(rows[3],1.);self.assertEqual(tracker.identities[24]['role'],c.UNKNOWN)
        for row in rows[:3]:tracker.observe(row,2.)
        self.assertEqual(tracker.identities[24]['role'],c.AUXILIARY)
        self.assertEqual(events[0]['identity']['role'],c.UNKNOWN)
        self.assertTrue(any(row['event']=='role_evidence_update' for row in events))
        changed=dict(rows[2],creation_filetime=999)
        with self.assertRaises(ValueError):tracker.observe(changed,3.)
        self.assertEqual(tracker.identities[23]['creation_filetime'],103)

    def test_helper_grace_and_late_core_deadline_cap_are_exact(self):
        for core,deadline in [(21.,31.),(70.,75.)]:
            with self.subTest(core=core):
                rows=process_rows();tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22)
                for row in rows:tracker.observe(row,1.)
                for row in rows[2:]:row['actual_exit_code']=259
                self.assertFalse(tracker.reclaim_decision(rows,now=core,closing_at=20.,sealed_stop=True)['eligible'])
                before=tracker.reclaim_decision(rows,now=deadline-.01,closing_at=20.,sealed_stop=True)
                self.assertFalse(before['eligible']);self.assertEqual(before['helper_deadline'],deadline)
                self.assertTrue(tracker.reclaim_decision(rows,now=deadline+.05,closing_at=20.,sealed_stop=True)['eligible'])
        rows,events,outer=scenario(controlled=True,core_time=70.)
        self.assertTrue(summarize(rows,events,outer)['advance_allowed'])

    def test_controlled_helpers_preserve_force_and_old_natural_failure(self):
        rows,events,outer=scenario(controlled=True);result=summarize(rows,events,outer)
        self.assertTrue(result['advance_allowed'],result);self.assertTrue(result['forced_termination_any'])
        self.assertFalse(result['all_processes_natural_exit'])
        self.assertEqual(result['auxiliary_reclaim_status'],'AUXILIARY_RECLAIMED_CONTROLLED')
        self.assertEqual([row['actual_exit_code'] for row in rows],[0,0,124,124])

    def test_forced_core_unknown_incomplete_seal_and_experiment_never_advance(self):
        for problem in ('core_force','missing_core_records','remaining','missing_identity','unsealed','physics_fail','core_late','timeout'):
            with self.subTest(problem=problem):
                rows,events,outer=scenario(controlled=True);entry=sealed_entry();passed=True
                if problem=='core_force':outer['force_events'].append(dict(event='request',pid=22));rows[1]['actual_exit_code']=124
                elif problem=='missing_core_records':events[-1]['core_exit_records']=[]
                elif problem=='remaining':outer['remaining_owned_pids']=[23]
                elif problem=='missing_identity':events=events[1:]
                elif problem=='unsealed':entry['simulation_stop_returned']=False
                elif problem=='physics_fail':passed=False
                elif problem=='core_late':next(e for e in events if e['event']=='core_normal_exit_observed')['observed_at']=76.
                else:outer['timed_out']=True
                self.assertFalse(summarize(rows,events,outer,entry,passed)['advance_allowed'])

    def test_force_decision_binds_core_seal_time_and_actual_identity(self):
        for problem in ('early','future_core','shifted_close','seal_hash','core_exit','generic_force'):
            with self.subTest(problem=problem):
                rows,events,outer=scenario(controlled=True);decision=events[-1]
                if problem=='early':outer['force_events'][0]['elapsed_seconds']=30.
                elif problem=='future_core':
                    decision['core_zero_observed_at']=77.;decision['helper_deadline']=75.
                    next(e for e in events if e['event']=='core_normal_exit_observed')['observed_at']=77.
                elif problem=='shifted_close':decision['closing_at']=19.
                elif problem=='seal_hash':decision['entry_result_sha256']='x'*64
                elif problem=='core_exit':decision['core_exit_records'][0]['actual_exit_code']=259
                else:outer['force_events'][0]['reason']='closing_cleanup_reserve'
                self.assertFalse(summarize(rows,events,outer)['advance_allowed'])

    def test_genuine_unknown_natural_zero_only_and_live_unknown_blocks_reclaim(self):
        for code,forced in ((0,False),(259,False),(124,True),(0,True),(1,False)):
            with self.subTest(code=code,forced=forced):
                rows=process_rows();events=[]
                # An owned arbitrary worker is intentionally not reclassified as a helper.
                unknown=dict(rows[2],pid=25,parent_pid=22,creation_filetime=105,
                    image_path='C:/Synthetic/custom_worker.exe',command_line='custom_worker.exe',
                    image_sha256='d'*64,actual_exit_code=code)
                rows.append(unknown)
                tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),
                    launch_pid=21,target_pid=22,record=events.append)
                for row in rows:tracker.observe(row,1.)
                self.assertEqual(tracker.identities[25]['role'],c.UNKNOWN)
                decision=tracker.reclaim_decision(rows,now=21.,closing_at=20.,sealed_stop=True)
                if code!=0:
                    self.assertFalse(decision['eligible']);self.assertIn(25,decision['blockers'])
                _,_,outer=scenario()
                if forced:
                    outer['forced_termination_any']=True
                    outer['force_events']=[dict(event='request',pid=25,elapsed_seconds=21.,reason='synthetic_force')]
                if code==259:
                    outer.update(all_owned_processes_exited=False,remaining_owned_pids=[25])
                result=summarize(rows,events,outer)
                self.assertEqual(result['advance_allowed'],code==0 and not forced,result)
                self.assertEqual(result['role_counts'][c.UNKNOWN],1)
                self.assertEqual(result['unknown_processes_natural_exit'],code==0 and not forced)
                self.assertEqual(tracker.identities[25]['role'],c.UNKNOWN)

    def test_no_helper_completes_at_core_observation_without_grace_wait(self):
        rows=process_rows()[:2];events=[]
        tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),
            launch_pid=21,target_pid=22,record=events.append)
        for row in rows:tracker.observe(row,1.)
        decision=tracker.reclaim_decision(rows,now=20.25,closing_at=20.,sealed_stop=True)
        self.assertEqual(decision['pids'],[])
        self.assertFalse(decision['eligible'])
        _,_,outer=scenario();result=summarize(rows,events,outer)
        self.assertTrue(result['advance_allowed'],result)
        self.assertTrue(result['all_processes_natural_exit'])
        self.assertEqual(result['role_counts'][c.AUXILIARY],0)
        self.assertEqual(events[-1]['event'],'core_normal_exit_observed')
        self.assertEqual(events[-1]['observed_at'],20.25)
        self.assertFalse(any(e['event']=='helper_reclaim_decision' for e in events))

    def test_live_or_exited_core_never_demoted_and_frozen_identity_change_rejected(self):
        rows=process_rows();events=[]
        tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),
            launch_pid=21,target_pid=22,record=events.append)
        for row in rows:tracker.observe(row,1.)
        for code in (259,124,0):
            with self.subTest(code=code):
                tracker.observe(dict(rows[1],actual_exit_code=code),2.)
                tracker.refresh(2.)
                self.assertEqual(tracker.identities[22]['role'],c.CORE)
        self.assertEqual(sum(e['event']=='role_discovered' and e['identity']['pid']==22 for e in events),1)
        with self.assertRaises(ValueError):tracker.refresh(3.,target_pid=999)
        changed=dict(rows[1],image_path=helpers()['ngx_update']['path'])
        with self.assertRaises(ValueError):tracker.observe(changed,3.)
        self.assertEqual(tracker.identities[22]['role'],c.CORE)
        self.assertEqual(set(tracker.identities),{21,22,23,24})

    def test_established_auxiliary_cannot_be_demoted_to_unknown(self):
        rows=process_rows()
        tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22)
        for row in rows:tracker.observe(row,1.)
        self.assertEqual(tracker.identities[23]['role'],c.AUXILIARY)
        # Simulate an erroneous caller altering the frozen rule; refresh must fail.
        tracker.helper_images['ngx_update']['sha256']='f'*64
        with self.assertRaises(ValueError):tracker.refresh(2.)
        self.assertEqual(tracker.identities[23]['role'],c.AUXILIARY)

    def test_no_reclaim_before_core_stop_or_grace_and_no_registry_member_removal(self):
        for problem in ('core_live','no_stop','no_closing','before_grace'):
            with self.subTest(problem=problem):
                rows=process_rows();tracker=c.RoleTracker(policy=c.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22)
                for row in rows:tracker.observe(row,1.)
                for row in rows[2:]:row['actual_exit_code']=259
                if problem=='core_live':rows[1]['actual_exit_code']=259
                decision=tracker.reclaim_decision(rows,now=21.,
                    closing_at=None if problem=='no_closing' else 20.,sealed_stop=problem!='no_stop')
                self.assertFalse(decision['eligible'])
                self.assertEqual(set(tracker.identities),{21,22,23,24})
        for mutation in ('registry_omit_helper','journal_omit_helper','unowned_helper','conhost_wrong_parent'):
            with self.subTest(mutation=mutation):
                rows,events,outer=scenario(controlled=True)
                if mutation=='registry_omit_helper':rows.pop()
                elif mutation=='journal_omit_helper':events=[e for e in events if e.get('identity',{}).get('pid')!=24]
                elif mutation=='unowned_helper':rows[-1]['ownership']='UNKNOWN'
                else:rows[-1]['parent_pid']=22
                self.assertFalse(summarize(rows,events,outer)['advance_allowed'])


if __name__=='__main__':unittest.main(verbosity=2)

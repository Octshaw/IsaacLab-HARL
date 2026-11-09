"""Formal CORE and cleanup consumers; all handles/devices are copied CPU ports."""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import _cr12_role_aware_closeout as role
import supervise_cr12_carrier_poisson_reference as supervision
import run_cr12_carrier_poisson_reference as entry
from _cr12_carrier_reference_runtime import ReferenceFailure
from test_cr12_failed_closeout_fixture import cleanup_through_original_entry
from test_cr12_fixed5s_fixture import fixed5s_fixture,POLICY

RUN=dict(run_group='SYNTHETIC_CPU_GROUP',attempt_path='SYNTHETIC_CPU_ATTEMPT',attempt_index=1,
    candidate='cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2')
def helpers():
    return {key:dict(path=path,sha256=('a' if key=='ngx_update' else 'b')*64,purpose=role.HELPER_PURPOSES[key])
        for key,path in role.HELPER_PATHS.items()}
def rows():
    def row(pid,parent,path,sha='0'*64):
        return dict(pid=pid,parent_pid=parent,creation_filetime=pid+80,image_path=path,image_sha256=sha,
            command_line='"'+path+'"',ownership='verified_same_attempt_job',actual_exit_code=0)
    h=helpers()
    return [row(21,1,'D:/miniconda3/Scripts/conda.exe'),row(22,21,'C:/isaacenvs/isaac45_harl/python.exe'),
        row(23,22,h['ngx_update']['path'],h['ngx_update']['sha256'])]
def tracker(values):
    events=[]
    value=role.RoleTracker(policy=role.closeout_policy(),helper_images=helpers(),launch_pid=21,target_pid=22,
        record=events.append,require_core_observation=True)
    for row in values:value.observe(row,1.)
    return value,events
def observe(tracker,values,*,now=21.,closing=20.,forced=()):
    snapshot=role.core_snapshot_records(values,tracker.identities)
    tracker.synthetic_snapshot_sequence=getattr(tracker,'synthetic_snapshot_sequence',0)+1
    identity=dict(sequence=tracker.synthetic_snapshot_sequence,source='held_process_handles',returned_at=now,
        sha256=role.core_snapshot_sha256(snapshot))
    return tracker.observe_core_exit(values,now=now,closing_at=closing,run_identity=RUN,
        snapshot_identity=identity,forced_pids=forced)
def outer():
    return dict(conda_pid=21,target_pid=22,all_owned_processes_exited=True,remaining_owned_pids=[],
        forced_termination_any=False,force_record_complete=True,owned_process_identities_complete=True,
        supervisor_errors=[],force_events=[],entry_result_sha256='e'*64,closeout_started_elapsed_s=20.,timed_out=False,
        wait_policy=POLICY,normal_watchdog_s=5.,core_observation_run_identity=copy.deepcopy(RUN))
def entry_result():
    return dict(sealed_probe={'last_observed':{}},runtime={'stopped_event_observed':False},
        simulation_stop_requested=True,simulation_stop_returned=True,simulation_stopped_event_observed=False,
        source_exit_cleanup={'status':'NOT_EXECUTED'})
def summarize(values,events,*,o=None,expected=RUN):
    return role.summarize_closeout(entry_result(),o or outer(),values,events,
        policy=role.closeout_policy(),helper_images=helpers(),experiment_pass=False,expected_run_identity=expected)


class Fixed5sCoreTests(unittest.TestCase):
    def test_core_observation_independent_of_sealed_stop_and_later_review(self):
        values=rows();t,events=tracker(values)
        self.assertFalse(t.reclaim_decision(values,now=21.,closing_at=20.,sealed_stop=False)['eligible'])
        self.assertFalse(any(x['event']=='core_normal_exit_observed' for x in events))
        self.assertTrue(observe(t,values)['observed'])
        self.assertFalse(t.reclaim_decision(values,now=21.,closing_at=20.,sealed_stop=False)['eligible'])
        facts=summarize(values,events)
        self.assertTrue(facts['resource_closeout_pass'],facts)
        self.assertEqual(facts['simulation_stop_status'],'FAIL');self.assertFalse(facts['advance_allowed'])
        saved=copy.deepcopy(events);charges=dict(owned_seconds=33.,exit_codes=[0,0,0])
        try:raise ValueError('SYNTHETIC subsequent reviewer failure')
        except ValueError:pass
        self.assertEqual(events,saved);self.assertEqual(charges,dict(owned_seconds=33.,exit_codes=[0,0,0]))
        self.evidence=dict(scope='ACTUAL_ROLE_OBSERVATION_SUMMARY_SYNTHETIC_HELD_FACTS',
            core=events[-1],summary=facts,copy_preserved_after_reviewer_error=True)

    def test_nonzero_live_forced_late_and_missing_closing(self):
        for code,forced,at,closing in ((1,False,21.,20.),(259,False,21.,20.),
                (0,True,21.,20.),(0,False,75.001,20.),(0,False,21.,None)):
            with self.subTest(code=code,forced=forced,at=at,closing=closing):
                values=rows();values[1]['actual_exit_code']=code;t,events=tracker(values)
                observed=observe(t,values,now=at,closing=closing,forced=[22] if forced else [])
                if at>75:
                    self.assertTrue(observed['observed']);self.assertEqual(events[-1]['observed_at'],at)
                    self.assertFalse(events[-1]['observed_in_window'])
                else:self.assertFalse(observed['observed'])
                self.assertFalse(summarize(values,events)['resource_closeout_pass'])

    def test_exact_snapshot_run_and_external_summary_binding(self):
        for issue in ('birth_changed','snapshot_missing','closing_shifted','event_birth_changed',
                'event_missing','expected_missing','external_run_changed'):
            with self.subTest(issue=issue):
                values=rows();t,events=tracker(values)
                if issue=='birth_changed':
                    values[1]['creation_filetime']+=1;self.assertFalse(observe(t,values)['observed'])
                elif issue=='snapshot_missing':self.assertFalse(observe(t,values[:-1])['observed'])
                else:
                    self.assertTrue(observe(t,values)['observed']);expected=RUN
                    if issue=='closing_shifted':events[-1]['closing_at']=20.5
                    if issue=='event_birth_changed':events[-1]['core_exit_records'][0]['creation_filetime']+=1
                    if issue=='event_missing':events.pop()
                    if issue=='expected_missing':expected=None
                    if issue=='external_run_changed':expected=dict(RUN,attempt_index=2)
                    self.assertFalse(summarize(values,events,expected=expected)['resource_closeout_pass'])

    def test_helper_still_requires_all_nonaux_exit_sealed_stop_and_grace(self):
        evidence=[]
        for case,start in (('UNKNOWN_LATE',32.),('SEALED_STOP_LATE',32.),
                ('NORMAL_HELPER',21.),('CLOSING_55_CLIP',74.)):
            with self.subTest(case=case):
                values=rows();values[2]['actual_exit_code']=259
                if case=='UNKNOWN_LATE':
                    values.append(dict(values[1],pid=25,parent_pid=22,creation_filetime=105,
                        image_path='C:/Synthetic/worker.exe',command_line='worker.exe',actual_exit_code=259))
                t,events=tracker(values);observe(t,values,now=21.)
                # The real legacy branch is the literal old joint gate oracle;
                # it has no independent CORE-observation service.
                legacy=role.RoleTracker(policy=role.closeout_policy(),helper_images=helpers(),
                    launch_pid=21,target_pid=22,require_core_observation=False)
                for value in values:legacy.observe(value,1.)
                calls=[];observations=[]
                def decide(at,sealed):
                    def origin():
                        calls.append(at);return dict(entry_result_sha256='e'*64,observed_at=at)
                    modern=t.reclaim_decision(values,now=at,closing_at=20.,sealed_stop=sealed,
                        helper_grace_source=origin)
                    old=legacy.reclaim_decision(values,now=at,closing_at=20.,sealed_stop=sealed)
                    self.assertEqual(modern['eligible'],old['eligible'])
                    self.assertEqual(modern['pids'],old['pids'])
                    self.assertEqual(modern.get('helper_deadline'),old.get('helper_deadline'))
                    observations.append(dict(at=at,sealed=sealed,modern=copy.deepcopy(modern),legacy=old))
                    return modern
                if case!='NORMAL_HELPER':
                    sealed=case=='UNKNOWN_LATE'
                    self.assertFalse(decide(21.,sealed)['eligible'])
                    self.assertFalse(decide(start-.001,sealed)['eligible']);self.assertEqual(calls,[])
                if case=='UNKNOWN_LATE':values[-1]['actual_exit_code']=0
                first=decide(start,True);self.assertFalse(first['eligible'])
                self.assertEqual(first['helper_eligible_since'],start)
                deadline=min(start+10.,75.)
                self.assertFalse(decide(deadline-.001,True)['eligible'])
                accepted=decide(deadline,True);self.assertTrue(accepted['eligible'])
                self.assertEqual(accepted['pids'],[23]);self.assertEqual(accepted['helper_deadline'],deadline)
                self.assertEqual(calls,[start]);self.assertEqual(t.core_zero_at,21.)
                values[2]['actual_exit_code']=0
                self.assertFalse(decide(deadline+.001,True)['eligible'])
                observe(t,values,now=deadline+.001)
                self.assertEqual(sum(x['event']=='core_normal_exit_observed' for x in events),1)
                evidence.append(dict(case=case,core_observed_at=21.,helper_grace_start=start,
                    deadline=deadline,observations=observations,events=copy.deepcopy(events)))
        self.evidence=dict(scope='REAL_LEGACY_AND_EXPLICIT_ROLE_TRACKERS_COPIED_PROCESS_FACTS',
            cases=evidence,no_OS_or_process_operations=True)

    def test_new_core_set_cannot_inherit_old_observation(self):
        values=rows();t,events=tracker(values);observe(t,values)
        later=dict(values[1],pid=26,parent_pid=22,creation_filetime=106,actual_exit_code=259)
        values.append(later);t.observe(later,22.)
        self.assertFalse(observe(t,values,now=22.)['observed']);self.assertIsNone(t.core_zero_at)
        later['actual_exit_code']=0;observe(t,values,now=23.)
        self.assertEqual(events[-1]['observed_at'],23.);self.assertEqual(events[-1]['pids'],[21,22,26])
        facts=summarize(values,events);self.assertTrue(facts['resource_closeout_pass'],facts)

    def test_actual_helper_grace_source_clock_and_summary_binding(self):
        values=rows();values[2]['actual_exit_code']=259
        values.append(dict(values[1],pid=25,parent_pid=22,creation_filetime=105,
            image_path='C:/Synthetic/worker.exe',command_line='worker.exe',actual_exit_code=0))
        t,events=tracker(values);observe(t,values,now=21.)
        saved_entry=dict(entry_result(),candidate=RUN['candidate'],
            runtime={'stopped_event_observed':True},simulation_stopped_event_observed=True,
            source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',source_exit_cleanup=dict(
                schema='cr12_private_source_exit_v1',mode='IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF',
                status='RETURNED',original_on_shutdown_called=False,
                fabric_restore='NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT',subscriptions_released=True,
                source_views_released=True,tensor_restore_returned=True,tensor_api_released=True,
                preconditions=dict(fabric_enabled=False,simulation_stopped=True,owner_absent=True,
                    target_gate_closed=True,immediate_app_exit=True)))
        self.assertTrue(role.sealed_stop_evidence(saved_entry))
        now=[132.];calls=[];forced=[];result={}
        def read_entry(attempt):
            calls.append('read_entry');return copy.deepcopy(saved_entry),None
        def digest(path):
            calls.append('hash_entry');now[0]+=.25;return 'e'*64
        def clock():calls.append('clock_after_current_port');return now[0]
        def force(pids,journal,started,reason):
            forced.append(dict(pids=list(pids),reason=reason,elapsed_seconds=now[0]-started))
        registry=SimpleNamespace(started=100.,roles=t,auxiliary_reclaim_requested=set(),force=force)
        def service():
            supervision.RoleProcessRegistry.reclaim_helpers(registry,attempt='SYNTHETIC_CPU_ATTEMPT',
                budget=SimpleNamespace(closing=120.),journal=None,result=result,
                observed_snapshot={'records':values,'observed_at':21.})
        with patch.object(supervision.owned,'read_entry_result',side_effect=read_entry), \
                patch.object(supervision.owned,'sha',side_effect=digest), \
                patch.object(supervision,'time',SimpleNamespace(monotonic=clock)):
            service();self.assertEqual(forced,[])
            self.assertEqual(t.helper_eligible_since,32.25);self.assertEqual(t.core_zero_at,21.)
            self.assertEqual(calls[:4],['read_entry','clock_after_current_port','hash_entry','clock_after_current_port'])
            now[0]=142.249;service();self.assertEqual(forced,[])
            now[0]=142.25;service();self.assertEqual(len(forced),1)
            # A further service does not repeat a requested helper action.
            now[0]=142.5;service();self.assertEqual(len(forced),1)
        self.assertEqual(calls.count('hash_entry'),1)
        self.assertEqual(forced[0]['pids'],[23]);self.assertEqual(forced[0]['elapsed_seconds'],42.25)
        final_values=copy.deepcopy(values);final_values[2]['actual_exit_code']=99
        out=outer();out.update(forced_termination_any=True,force_events=[dict(event='request',pid=23,
            reason='role_aware_auxiliary_reclaim',elapsed_seconds=42.25)])
        positive=summarize(final_values,events,o=out)
        self.assertTrue(positive['resource_closeout_pass'],positive)
        self.assertEqual(positive['auxiliary_reclaim_status'],'AUXILIARY_RECLAIMED_CONTROLLED')
        rejected=[]
        for issue in ('grace_start_earlier','grace_hash_changed','grace_reference_changed',
                'nonaux_missing','nonaux_nonzero','decision_origin_changed','deadline_early','source_hash_absent'):
            with self.subTest(issue=issue):
                altered=copy.deepcopy(events)
                origin=next(row for row in altered if row['event']=='helper_grace_started')
                decision=next(row for row in altered if row['event']=='helper_reclaim_decision')
                if issue=='grace_start_earlier':origin['helper_eligible_since']=21.
                if issue=='grace_hash_changed':origin['entry_result_sha256']='f'*64
                if issue=='grace_reference_changed':decision['helper_grace_start_role_sequence']-=1
                if issue=='nonaux_missing':origin['nonaux_exit_records'].pop()
                if issue=='nonaux_nonzero':origin['nonaux_exit_records'][-1]['actual_exit_code']=259
                if issue=='decision_origin_changed':decision['helper_eligible_since']=21.
                if issue=='deadline_early':decision['helper_deadline']=31.
                if issue=='source_hash_absent':
                    origin['entry_result_sha256']=None
                    decision['helper_grace_entry_result_sha256']=None
                verdict=summarize(final_values,altered,o=out)
                self.assertFalse(verdict['resource_closeout_pass'],(issue,verdict));rejected.append(issue)
        self.evidence=dict(scope='ACTUAL_RECLAIM_SERVICE_AND_SUMMARY_SYNTHETIC_READ_HASH_CLOCK_FORCE_PORTS',
            calls=calls,core_observed_at=21.,joint_gate_call_at=32.,entry_hash_finished_at=32.25,
            grace_deadline=42.25,force_port_calls=forced,events=events,summary=positive,
            tampering_rejected=rejected,real_OS_process_or_force_operations=False,
            native_runtime_revalidated=False)

    def test_actual_registry_service_samples_clock_after_snapshot_before_loop_break(self):
        values=rows();t,events=tracker(values);order=[];now=[120.]
        registry=SimpleNamespace(started=100.,roles=t,held_snapshot_sequence=0,
            core_observation_run_identity=RUN,force_request_pids=set())
        def snapshot():
            order.append('held_snapshot');registry.held_snapshot_sequence+=1;now[0]=121.;return copy.deepcopy(values)
        registry.snapshot=snapshot
        def clock():order.append('clock_after_snapshot');return now[0]
        result={}
        with patch.object(supervision,'time',SimpleNamespace(monotonic=clock)):
            observed=supervision.RoleProcessRegistry.observe_core_after_snapshot(registry,
                budget=SimpleNamespace(closing=120.),result=result)
        order.append('caller_can_break_after_return')
        self.assertEqual(order,['held_snapshot','clock_after_snapshot','caller_can_break_after_return'])
        self.assertEqual(observed['observed_at'],21.);self.assertTrue(observed['observation']['observed'])
        self.assertEqual(events[-1]['snapshot_identity']['returned_at'],21.)
        self.assertEqual(events[-1]['closing_at'],20.)
        self.evidence=dict(scope='ACTUAL_REGISTRY_SERVICE_SYNTHETIC_SNAPSHOT_NO_OS_QUERIES',
            order=order,event=events[-1],full_supervisor_OS_loop_executed=False)


class Fixed5sCleanupTests(unittest.TestCase):
    def fixture(self):
        fixture,clock=fixed5s_fixture();self.addCleanup(fixture.close)
        fixture.runtime.fail(ReferenceFailure('SYNTHETIC_FIRST','CPU cleanup'),where='fixed5s_cleanup')
        return fixture,clock

    def test_actual_main_close_keeps_consumers_separate_without_sdk_permission(self):
        f,clock=self.fixture();calls=[]
        f.runtime.camera_team.release=lambda:calls.append('camera')
        result=cleanup_through_original_entry(f,clock,observe_stopped=False)
        self.assertFalse(f.runtime.camera_release_attempted);self.assertEqual(calls,[])
        consumers=result['result']['cleanup_consumers']
        self.assertEqual(set(consumers),{'camera_device_release','private_source_cleanup','stopped_callback','app_close'})
        self.assertFalse(consumers['camera_device_release']['actual_attempt'])
        self.assertFalse(consumers['private_source_cleanup']['actual_attempt'])
        self.assertFalse(consumers['stopped_callback']['stopped_observed'])
        self.assertTrue(consumers['app_close']['actual_attempt']);self.assertTrue(consumers['app_close']['returned'])
        self.assertFalse(consumers['camera_device_release']['grants_sdk_permission'])
        self.assertNotIn('app.update',result['calls'])
        # A later observation is only a new fact; it cannot rewrite that saved
        # earlier service point into an actual Camera/private call.
        prior=copy.deepcopy(consumers);f.runtime.observe_stopped()
        self.assertEqual(consumers,prior);self.assertFalse(f.runtime.camera_release_attempted)
        self.evidence=dict(scope='ORIGINAL_CLOSE_REFERENCE_SYNTHETIC_TIMELINE_APP_NO_SDK',
            consumers=consumers,calls=result['calls'],late_STOPPED_does_not_backdate=True)

    def test_not_executed_keeps_attempt_available_actual_exception_never_retries(self):
        f,clock=self.fixture();r=f.runtime;calls=[]
        r.close_camera();self.assertFalse(r.camera_release_attempted)
        original_release=r.camera_team.release
        self.addCleanup(setattr,r.camera_team,'release',original_release)
        def release():calls.append('entered');raise OSError('SYNTHETIC device release error')
        r.camera_team.release=release
        result=cleanup_through_original_entry(f,clock,observe_stopped=True)
        self.assertTrue(r.camera_release_attempted);self.assertEqual(calls,['entered'])
        r.close_camera(cleanup_context=result['resources']['main_cleanup_context'])
        self.assertEqual(calls,['entered'])
        unknown=entry.cleanup_operation_projection(consumer='APP_CLOSE',actual_attempt=True,started_at_s=100.)
        self.assertEqual(unknown['status'],'RETURN_NOT_OBSERVED');self.assertFalse(unknown['retry_allowed'])
        self.assertFalse(unknown['grants_sdk_permission'])
        denied=entry.cleanup_operation_projection(consumer='CAMERA_DEVICE_RELEASE',qualification={'local_python_idle':True})
        self.assertEqual(denied['status'],'NOT_EXECUTED');self.assertFalse(denied['actual_attempt'])
        self.assertFalse(denied['grants_sdk_permission'])
        self.evidence=dict(scope='ACTUAL_CAMERA_ATTEMPT_LEDGER_SYNTHETIC_DEVICE_EXCEPTION',calls=calls,
            consumers=result['result']['cleanup_consumers'],unknown=unknown,local_idle_projection=denied)


if __name__=='__main__':unittest.main(verbosity=2)

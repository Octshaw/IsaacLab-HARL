"""Fixed-5s formal software regression; devices and stage inputs SYNTHETIC."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import threading
import unittest
from types import SimpleNamespace,MethodType
import numpy as np

from test_cr12_failed_closeout_fixture import (FormalHandoffFixture,SharedCompletionPorts,
    configure_fixture,install_wait_port,ARTIFACT_ROOT)
from test_cr12_failed_closeout_runtime import VirtualClock
from _cr12_multi_robot_handoff_review import HandoffReviewSink
from _cr12_multi_robot_stream import review_stream
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_multi_robot_control import make_prediction_guard,controller_state
from _cr12_mobile_base import se2_pose
import _cr12_pose_control as pc
from test_cr12_fixed5s_fixture import fixed5s_fixture,strict_review,WAIT,POLICY,WATCHDOG_SECONDS
from _cr12_failure_closeout_contract import active_owner_wait_budget
from _cr12_multi_robot_handoff import CurrentBoundaryHandoff


class Fixed5sHandoffTests(unittest.TestCase):
    def fixture(self):
        f,clock=fixed5s_fixture();self.addCleanup(f.close)
        for _ in range(2):self.assertTrue(f.advance(),f.runtime.first_failure)
        return f,clock

    def delayed_boundary(self,f,clock,*,ready_at,timeout=False,notify_count=0,write_error=False):
        r=f.runtime;gate=r.current_boundary_handoff
        blocked=threading.Event();release=threading.Event();done=threading.Event()
        at=r._post+1;waits=[];before=[];write=r._journal;first_io=[]
        def observer(row):
            if row['event']=='sequential_legacy_exit' and row['clock']['post_count']==at:
                blocked.set()
                if not release.wait(5):raise AssertionError('Synthetic exit barrier')
            if row['event']=='m2_handoff_wait_begin':
                before.append(gate.predicate_snapshot(r.clock()))
        f.observer=observer
        def wait(seconds):
            waits.append(dict(clock=clock(),remaining=seconds,deadline=gate.deadline))
            if r.first_failure is not None:
                release.set()
                if not done.wait(5):raise AssertionError('Synthetic late release missing')
                return
            if len(waits)<=notify_count:
                clock.advance(.125);gate.wake();return
            clock.advance(max(0.,ready_at-clock()))
            if not timeout:
                release.set()
                if not done.wait(5):raise AssertionError('Synthetic current release missing')
        install_wait_port(gate,wait)
        def io(row):
            if row['event']=='m2_handoff_wait_end' and row.get('outcome')=='TIMEOUT':
                first_io.append(dict(first=copy.deepcopy(r.first_failure),deadline=copy.deepcopy(r.failed_closeout_deadlines),
                    permit=gate.permit,at=clock()))
                clock.advance(.328)
                if write_error:raise OSError('SYNTHETIC candidate wait diagnostic IO')
            return write(row)
        r._journal=io
        def update():
            f.native_boundary()
            def callback():
                try:f.callback()
                finally:done.set()
            f.worker(callback);self.assertTrue(blocked.wait(5))
        try:result=f.advance(update)
        finally:release.set();f.observer=None;f.join();r._journal=write
        return dict(result=result,waits=waits,before=before,first_io=first_io,
            after=r.current_boundary_handoff.predicate_snapshot(r.clock()))

    def test_current_release_ready_before_timeout_at_controlled_boundaries(self):
        results=[];f,clock=self.fixture()
        for elapsed in (.9,1.1,4.999,5.,5.125):
            with self.subTest(ready_elapsed_s=elapsed):
                origin=clock()
                facts=self.delayed_boundary(f,clock,ready_at=origin+elapsed)
                self.assertTrue(facts['result'],f.runtime.first_failure)
                self.assertIn('owner_absent',facts['before'][0]['missing'])
                self.assertIn('release_clock',facts['before'][0]['missing'])
                self.assertEqual(f.runtime.current_boundary_handoff.deadline,origin+5.)
                self.assertTrue(f.runtime.current_boundary_handoff.ready(f.runtime.clock()))
                results.append(dict(elapsed=elapsed,deadline=origin+5.,result=True,
                    original_ready_before_timeout=True,first_missing=facts['before'][0]['missing']))
        prefix_review=strict_review(f)
        sink=prefix_review['sinks'][0];self.assertEqual(sink['errors'],[])
        stats=sink['wait_statistics']
        self.assertEqual(stats['outcomes']['READY']['count'],5)
        self.assertEqual(stats['ready_elapsed_over_one_s_count'],4)
        self.assertAlmostEqual(stats['outcomes']['READY']['max_s'],5.125)
        self.assertAlmostEqual(stats['outcomes']['READY']['sum_s'],17.124)
        self.assertTrue(all(row['phase_source_status']=='MATCHED_CURRENT_M2_INTERVAL_PHASE'
            for row in stats['ready_elapsed_over_one_s_examples']))
        # Same real fixture: extra intervals are visible and rejected even W5.
        source_before=f.runtime._post;writes=[s.carrier_returns for s in f.runtime.slots]
        self.assertFalse(f.advance(lambda:(f.native_boundary(),f.native_boundary())))
        self.assertEqual(f.runtime._post,source_before+2)
        self.assertEqual([s.carrier_returns for s in f.runtime.slots],writes)
        self.assertTrue(any(row['event']=='m2_outer_unadmitted_native' for row in f.rows))
        updates=[];self.assertFalse(f.advance(lambda:updates.append(1)));self.assertEqual(updates,[])
        self.evidence=dict(scope='SYNTHETIC_RELEASE_INTERLEAVING_REAL_HANDOFF',cases=results,
            no_new_strict_arrival_certificate=True,independent_wait_statistics=stats,
            open_journal_seal_not_yet_expected=True,extra_intervals_retained=2,
            extra_interval_setters=0,post_rejection_updates=0)

    def test_active_OFF_and_fixed_deadline_notifications_and_timeout_IO(self):
        # Pure copied-FSM inputs use the official selector, retaining its
        # identity/start checks. A live team/retirement chain is separate below.
        f,clock=self.fixture();r=f.runtime;origin=clock()
        facts=self.delayed_boundary(f,clock,ready_at=origin+5.,timeout=True,notify_count=3,write_error=True)
        self.assertFalse(facts['result']);self.assertEqual(len({x['deadline'] for x in facts['waits']}),1)
        self.assertEqual(r.failure_at_s,origin+5.);self.assertFalse(r.current_boundary_handoff.permit)
        self.assertEqual(facts['first_io'][0]['first']['category'],'M2_HANDOFF_NOT_ESTABLISHED')
        self.assertFalse(facts['first_io'][0]['permit'])
        self.assertEqual(r.failed_closeout_deadlines,facts['first_io'][0]['deadline'])
        self.assertTrue(any(x.get('message')=='SYNTHETIC candidate wait diagnostic IO' for x in r.secondary_errors))
        self.evidence=dict(scope='SYNTHETIC_FIXED_TOTAL_WAIT_REAL_FAIL_AND_LATE_RELEASE',facts=facts,
            first_failure=r.first_failure,deadlines=r.failed_closeout_deadlines,continued=False)

    def test_scope_minimum_retired_history_and_later_budget_sample(self):
        ids=dict(robot_id=0,task_id=0,claim_token='synthetic',goal_id='g',attempt_id='a',capture_id='c',episode_generation=1)
        binding=SimpleNamespace(**ids)
        snapshot=dict(state='CAPTURE_CLOSING',binding=dict(ids,request_ordinal=0),
            request_ids={key:ids[key] for key in ('goal_id','attempt_id','capture_id')},
            capture_boundary={'wall_time':70.},close_boundary={'wall_time':72.},retired=False,
            evidence_revision=1,bound_generation=1,active_generation=1,historical_backend_retired=False)
        slots=[SimpleNamespace(robot=0,binding=binding,request_started=0.,requests_started=1,completion_tail_started=None),
            SimpleNamespace(robot=1,binding=None,request_started=None,requests_started=0,completion_tail_started=None)]
        state=SimpleNamespace(wait_policy=POLICY,normal_watchdog_s=5.,_now=lambda:100.,original_play_started_at=None,camera_initialized=True,
            camera_initial_started=None,slots=slots,profile=SimpleNamespace(LIMITS={'playing_s':12500.},TASK_EXECUTION_SECONDS=[5000.]),
            camera_team=SimpleNamespace(wait_scope_snapshot=lambda robot:copy.deepcopy(snapshot) if robot==0 else None))
        active=active_owner_wait_budget(state);self.assertEqual(active['timeout_s'],2.)
        self.assertEqual(active['selected'][0]['scope'],'ACTIVE_OFF')
        snapshot['close_boundary']['wall_time']=70.
        self.assertEqual(active_owner_wait_budget(state)['timeout_s'],0.)
        snapshot.update(state='SUCCEEDED_OFF',retired=True)
        saved=copy.deepcopy(snapshot);retired=active_owner_wait_budget(state)
        self.assertEqual(retired['timeout_s'],5.);self.assertEqual(snapshot,saved)
        slots[0].completion_tail_started=91.
        self.assertEqual(active_owner_wait_budget(state)['timeout_s'],1.)
        slots[0].completion_tail_started=None
        state._now=lambda:20000.;slots[0].request_started=15002.
        request_budget=active_owner_wait_budget(state)
        self.assertEqual((request_budget['timeout_s'],request_budget['selected'][0]['scope']),(2.,'ACTIVE_TASK'))
        slots[0].request_started=16000.;state.original_play_started_at=7502.
        play_budget=active_owner_wait_budget(state)
        self.assertEqual((play_budget['timeout_s'],play_budget['selected'][0]['scope']),(2.,'PLAY'))
        state.original_play_started_at=None;state._now=lambda:100.;slots[0].request_started=0.
        state.camera_initialized=False;state.camera_initial_started=42.
        init_budget=active_owner_wait_budget(state)
        self.assertEqual((init_budget['timeout_s'],init_budget['selected'][0]['scope']),(2.,'CAMERA_INITIALIZATION'))
        state.camera_initial_started=None;state.camera_init_returns=1
        with self.assertRaisesRegex(ValueError,'initialization lacks'):active_owner_wait_budget(state)
        state.camera_initialized=True
        snapshot.update(state='WAITING_DATA',retired=False,capture_boundary={'wall_time':42.},close_boundary=None)
        capture_budget=active_owner_wait_budget(state)
        self.assertEqual((capture_budget['timeout_s'],capture_budget['selected'][0]['scope']),(2.,'ACTIVE_CAPTURE'))
        snapshot['capture_boundary']=None
        with self.assertRaisesRegex(ValueError,'capture lacks'):active_owner_wait_budget(state)
        f,clock=self.fixture();r=f.runtime;gate=r.current_boundary_handoff
        real_budget=r.normal_wait_budget;calls=[]
        def sampled_later():
            calls.append(clock());clock.advance(.25);return real_budget()
        r.normal_wait_budget=sampled_later
        origin=clock();self.assertTrue(f.advance(lambda:None),r.first_failure)
        self.assertEqual(len(calls),1)  # main idle wait must not issue a second W
        self.assertEqual(gate.deadline,origin+5.)
        self.assertEqual(r.last_normal_wait_budget['sampled_at_s'],origin+.25)
        self.assertLess(gate.deadline,r.last_normal_wait_budget['terms'][0]['deadline_s'])
        self.evidence=dict(scope='FORMAL_SCOPE_CONTRACT_COPIED_FSM_AND_REAL_ZERO_BOUNDARY',
            active_OFF=active,retired=retired,history_unchanged=True,
            other_active_scope_budgets=[request_budget,play_budget,init_budget,capture_budget],
            budget_call_count=1,zero_physics=True,began=origin,sampled=origin+.25,
            original_conservative_delta=.25,deadline=gate.deadline)

    def test_real_ready_predicates_reject_stale_release_and_source(self):
        f,clock=self.fixture();r=f.runtime;gate=r.current_boundary_handoff;stamp=r.clock()
        self.assertTrue(gate.ready(stamp));gate.active=True
        old=copy.deepcopy(gate.release);source=copy.deepcopy(r._current)
        results=[]
        for field,value in (('clock',dict(stamp,post_count=stamp['post_count']-1)),
                ('callback_outer_id',gate.outer-1),('accepted_sequence',r._seq_entries-1)):
            with self.subTest(field=field):
                gate.release=copy.deepcopy(old);gate.release[field]=value;gate.wake()
                self.assertFalse(gate.ready(stamp));results.append(field)
        gate.release=old;r._current=dict(clock=dict(stamp,post_count=stamp['post_count']-1))
        self.assertFalse(gate.ready(stamp));r._current=source;gate.active=False
        self.assertTrue(gate.ready(stamp));self.assertIsNone(r.first_failure)
        self.evidence=dict(scope='REAL_READY_PREDICATE_NEGATIVE_COPIED_INPUTS',rejected=results+['current_source'],
            wake_does_not_authorize=True,correct_current_release_restored=True)

    def test_normal_four_C_candidate_journal_and_legacy_reviewer_rejection(self):
        f,clock=self.fixture();r=f.runtime;ports=SharedCompletionPorts(f)
        self.assertEqual(ports.three_completions(),3)
        self.assertEqual(ports.block((0,),lambda:(f.business.start_capture((0,)),f.business.data_off((0,)))),4)
        self.assertEqual(r.bridge.counts['terminal_ack_count'],1);self.assertTrue(r._complete)
        reviewed=strict_review(f)
        self.assertTrue(reviewed['integrity_verified'],reviewed['errors'])
        self.assertTrue(reviewed['semantic_verified'],reviewed['sinks'])
        self.assertTrue(reviewed['sinks'][0]['complete'])
        old=HandoffReviewSink(required=True,closeout_contract='failed_closeout_v1',
            expected_administrative_budget=dict(administrative_budget=f.administrative_packet,play_hard_deadline_s=None))
        rejected=review_stream(f.journal.path,identity=f.journal.identity,sinks=[old])
        self.assertFalse(rejected['semantic_verified']);self.assertTrue(old.errors)
        self.evidence=dict(scope='SOFTWARE_AUTHORITY_CAMERA_HANDOFF_SYNTHETIC_COMPLETION_PORTS',
            C=4,ACK=1,review=reviewed,legacy_reviewer_rejection=old.errors,
            journal=str(f.journal.path),formal_reviewer_no_source_copy=True)

    def test_three_C_real_HOLD_OFF_IDLE_routes_then_bounded_failure(self):
        f,clock=self.fixture();r=f.runtime;ports=SharedCompletionPorts(f)
        self.assertEqual(ports.three_completions(),3)
        counts=copy.deepcopy(r.bridge.counts);receipts=tuple(r.bridge.receipts)
        archived=list(r.camera_team.archives)
        # Existing short completion ports emitted 30 Camera outer opportunities
        # per capture. Catch up with recorded real zero-physics outer updates
        # before starting the new active Camera scope; never rewrite its history
        # or jump the handoff outer counter.
        initial_outer=f.apps;initial_source=r._post
        while f.apps<f.business.outer:self.assertTrue(f.advance(lambda:None),r.first_failure)
        catchup_outers=f.apps-initial_outer
        self.assertEqual(r._post,initial_source);self.assertEqual(r.bridge.counts,counts)
        # Explicit synthetic stage INITIAL STATE, not a replay of transport or
        # 600 positioning feedbacks. Actual handoff/controller/FSM transitions
        # below are production methods, and all later callbacks/dispatch are real.
        f.observer=None
        r._dispatch=MethodType(MultiRobotRuntime._dispatch,r)
        r.callback=MethodType(MultiRobotRuntime.callback,r)
        tasks=(0,3)
        for robot,device in enumerate(f.native.fixtures):
            drive={key:device.art.values[key].copy() for key in ('get_dof_position_targets','get_dof_velocity_targets')}
            pose=se2_pose(*r.scenario.station(robot,tasks[robot]))
            device.fx.carrier_pose=pose.copy();device.fx.state(pose,np.zeros(6));device.refresh_parameters()
            device.art.values.update(drive)
            device.carrier.command=pose.copy()
        # Mathematical prior boundary copied from the saved same-clock sample.
        # No extra capture, source receipt, getter or callback occurs here.
        prior_clock=list(r.slots[0].sample['clock'])
        r.team.last_boundary=dict(clock=prior_clock,scope='SYNTHETIC_STAGE_INITIAL_STATE')
        for robot,slot in enumerate(r.slots):
            adapter=slot.adapter;adapter.arm_session=None
            sample=copy.deepcopy(slot.sample);pose=se2_pose(*r.scenario.station(robot,tasks[robot]))
            delta=pose@pc.inverse_pose(sample['root_pose'])
            sample['body_poses']={key:delta@value for key,value in sample['body_poses'].items()}
            sample['root_pose']=pose.copy();sample['body_poses']['agv']=pose.copy()
            sample['carrier']['pose']=pose.copy()
            p,q=pc.pose_to_wxyz(pose);sample['carrier']['pose_xyzw']=np.r_[p,q[[1,2,3,0]]]
            sample['declared_input_scope']='SYNTHETIC_COPIED_STAGE_INITIAL_STATE_NOT_NEW_NATIVE_READ'
            slot.sample=sample;slot.previous=copy.deepcopy(sample)
            slot.source_ref=r._source_ref(robot,sample)
            slot.writer.last=sample;slot.last_target=pose.copy();slot.stop_baseline=copy.deepcopy(sample)
            # Station-only initial plan input; the omitted route is not replayed.
            slot.plan=copy.deepcopy(slot.plan);slot.plan.update(task_id=tasks[robot],
                station=r.scenario.station(robot,tasks[robot]),scope='SYNTHETIC_STATION_INITIAL_INPUT_NOT_ROUTE_REVIEW')
            slot.plan['C'][-1]=pose.copy();slot.plan['A'][-1]=pose.copy()
            slot.route_completed=slot.route_submitted=slot.plan['metrics']['submissions']
            slot.phase='ARM' if robot==0 else 'IDLE_MAINTENANCE'
            slot.needs_arm=False;slot.commands_this_boundary=False
            adapter.contact_samples.append(dict(clock=prior_clock,complete=False,
                scope='SYNTHETIC_STAGE_INITIAL_STATE_NOT_OBSERVED_CONTACT'))
            adapter.drive_target_samples.count=r._post
        r.event('synthetic_stage_initial_state',scope='DECLARED_ARRIVAL_POSITIONING_ONLY_NOT_PRIOR_PHYSICS',
            source_clock=prior_clock,retained_C=3,retained_ACK=0,monitor_history_executed=False,
            extra_same_clock_capture=False,prior_contact_and_target_history='DECLARED_NOT_REPLAYED')
        def seed_stage_in_original_main(row):
            if row['event']!='m2_main_service_enter':return
            f.observer=None
            with r.same_boundary_owner():
                for robot,slot in enumerate(r.slots):
                    adapter=slot.adapter;sample=slot.sample
                    slot.prediction=make_prediction_guard(adapter,r.context['robots'][robot],
                        lambda row,robot=robot:r.emit(dict(row,robot_id=robot)))
                    adapter.begin_arm(sample,profile=r.profile.CANDIDATE,request=slot.request,
                        context=r._capture_context(robot),source_receipt=slot.receipt,
                        baseline_completed=2,predicted_guard=slot.prediction,source_ref=slot.source_ref,
                        first_arm_boundary=sample['clock'][0],scenario=r.scenario)
                    session=slot.session
                    # Declared completed-positioning input is deliberately explicit.
                    # It does not claim the monitor ran or forge an authority C.
                    session.command=None;session.historical_positioned=session.positioned=True
                    # A declared prior positioned feedback #1 matches the actual
                    # Camera fixture's initial tick #1. These are initial counters,
                    # not new commits/feedbacks credited to this short execution.
                    prior=session.controller.propose(sample['q'],sample['dq'],sample['q'])
                    session.controller.commit(prior,prior.q,prior.dq)
                    session.expected_controller=controller_state(session.controller)
                    session.commits=session.feedback_count=1
                    session.last_committed=dict(command_id=1,clock=[sample['clock'][0]-1,sample['clock'][1]-r.profile.H],
                        q_cmd=session.controller.previous.tolist(),dq_cmd=[0.]*6,
                        declared_input_scope='SYNTHETIC_PRIOR_COMMAND_NOT_EXECUTED_IN_THIS_TEST')
                    session.phase='HOLD_CAPTURE';session.positioned_at=1
                    session.last_feedback=dict(clock=list(sample['clock']),scope='SYNTHETIC_POSITIONED_INITIAL_INPUT')
                    session.request_hold_off()
                    slot.was_positioned=True;slot.camera_on=False;slot.camera_off=True
                    if robot==1:
                        session.request_completion_block_hold(1);session.complete_request()
                        session.enter_idle(sample,context=r._capture_context(1),source_ref=slot.source_ref,
                            retirement_record=dict(authority_receipt_index=len(receipts)-1,
                                actual_retirement_count=counts['camera_retire_count'],
                                scope='EXISTING_THREE_C_HISTORY_NOT_NEW_COMPLETION'))
                for slot in r.slots:slot.commands_this_boundary=False
                r._dispatch()
            # Real Camera FSM reaches CAPTURE_CLOSING but does not receive enough
            # rendered OFF opportunities. It remains an actual active scope.
            x=f.business;x.start_capture((0,))
            x.frame+=1;x.source+=1
            from test_cr12_multi_robot_bridge import camera_q
            x.stream.emit(camera_q.event(r.camera_team.owners[0].product_path,x.frame,x.source))
            r.camera_team.accept_snapshot(0,now=clock());r.camera_team.request_off(0,clock())
            self.assertEqual(r.camera_team.requests[0].state,'CAPTURE_CLOSING')
        f.observer=seed_stage_in_original_main
        self.assertTrue(f.advance(),r.first_failure)
        for _ in range(2):self.assertTrue(f.advance(),r.first_failure)
        self.assertEqual([s.session.phase for s in r.slots],['HOLD_OFF','IDLE_MAINTENANCE'])
        self.assertEqual(r.slots[0].last_feedback['execution_phase'],'HOLD_OFF')
        self.assertEqual(r.slots[1].last_feedback['execution_phase'],'IDLE_MAINTENANCE')
        phase_counts=[copy.deepcopy(s.phase_intervals) for s in r.slots]
        commands=[s.session.commits for s in r.slots];feedback=[s.session.feedback_count for s in r.slots]
        history=copy.deepcopy(r.camera_team.requests[1].close_boundary)
        budget=r.normal_wait_budget()
        self.assertTrue(any(x['scope']=='ACTIVE_OFF' and x['robot_id']==0 for x in budget['terms']))
        self.assertTrue(any(x['robot_id']==1 and x['retired'] for x in budget['excluded']))
        clock.advance(28.)
        clipped=r.normal_wait_budget()
        self.assertAlmostEqual(clipped['timeout_s'],2.)
        self.assertEqual(clipped['selected'][0]['scope'],'ACTIVE_OFF')
        result=self.delayed_boundary(f,clock,ready_at=clock()+clipped['timeout_s'],timeout=True)
        self.assertFalse(result['result']);self.assertEqual(r.bridge.counts['completion_count'],3)
        self.assertEqual(r.bridge.counts['terminal_ack_count'],0);self.assertEqual(r.bridge.receipts,receipts)
        self.assertEqual(r.camera_team.archives,archived);self.assertEqual(r.camera_team.requests[1].close_boundary,history)
        reviewed=strict_review(f)
        self.assertTrue(reviewed['integrity_verified'],reviewed['errors'])
        self.assertTrue(reviewed['semantic_verified'],reviewed['sinks'])
        self.assertFalse(reviewed['sinks'][0]['complete'])
        self.evidence=dict(scope='REAL_CALLBACK_DISPATCH_SESSION_CAMERA_AUTHORITY_SYNTHETIC_STAGE_INITIAL_STATE',
            prior_transport_and_600_feedback_replayed=False,retained_C=3,ACK=0,
            phases_before_failure=['HOLD_OFF','IDLE_MAINTENANCE'],phase_counts=phase_counts,
            session_commits_before_failure=commands,session_feedback_before_failure=feedback,
            declared_initial_commits_and_feedback_each=1,
            initial_camera_outer_catchup=dict(recorded_zero_physics_updates=catchup_outers,
                source_unchanged=initial_source,history_counters_not_rewritten=True),
            actual_short_session_commit_increments=[n-1 for n in commands],
            actual_short_session_feedback_increments=[n-1 for n in feedback],
            budget=budget,active_OFF_clipped_budget=clipped,review=reviewed,journal=str(f.journal.path),source_initialization_caveat=
                'Copied synthetic arrival/positioning initial state; next new boundary uses original capture/receipt; no native or full numeric history assertion')



    def test_permanent_owner_reaches_fixed_soft_partial_without_continuation(self):
        f,clock=self.fixture();r=f.runtime;gate=r.current_boundary_handoff
        blocked=threading.Event();release=threading.Event();done=threading.Event();waits=[]
        origin=clock();target=r._post+1
        def observer(row):
            if row['event']=='sequential_legacy_exit' and row['clock']['post_count']==target:
                blocked.set()
                if not release.wait(10):raise AssertionError('Synthetic teardown barrier expired')
        f.observer=observer
        def wait(seconds):
            waits.append(dict(at=clock(),seconds=seconds,normal_deadline=gate.deadline,
                failed=r.first_failure is not None))
            clock.advance(max(seconds,1e-9));gate.wake()
        install_wait_port(gate,wait)
        def update():
            f.native_boundary()
            def body():
                try:f.callback()
                finally:done.set()
            f.worker(body);self.assertTrue(blocked.wait(5))
        try:
            self.assertFalse(f.advance(update))
            partial=copy.deepcopy(r.failed_closeout_partial)
            self.assertFalse(partial['quiescent']);self.assertIsNone(r.sealed_probe)
            self.assertIsNotNone(r._seq_owner);self.assertTrue(r._seq_lock.locked())
            self.assertAlmostEqual(r.failure_at_s,origin+5.)
            self.assertAlmostEqual(clock(),r.failed_closeout_deadlines['soft_deadline_s'])
            self.assertAlmostEqual(r.failed_closeout_deadlines['closing_origin_s'],origin+5.)
            self.assertFalse(gate.permit);self.assertFalse(r.camera_release_attempted)
            self.assertEqual(len({x['normal_deadline'] for x in waits}),1)
        finally:release.set();f.observer=None;f.join()
        updates=[];self.assertFalse(f.advance(lambda:updates.append(1)));self.assertEqual(updates,[])
        self.assertIsNone(r.sealed_probe)
        self.evidence=dict(scope='REAL_OWNER_OCCUPANCY_SYNTHETIC_CLOCK_FIXED_NORMAL_AND_FAILURE_DEADLINES',
            origin=origin,failure_at_s=r.failure_at_s,soft=r.failed_closeout_deadlines['soft_deadline_s'],
            partial=partial,wait_count=len(waits),virtual_normal_elapsed=5.,virtual_closing_elapsed=55.,
            actual_55_second_sleep=False,forced_unlock=False,no_new_summary_at_expiry=True,
            late_teardown_release_never_permits=True,synchronous_IO_preemption='NOT_PROVIDED')

    def test_incomplete_same_outer_finish_reuses_fixed_origin(self):
        clock=VirtualClock();stamp=dict(pre_count=0,post_count=0,pending=0,phase='OUTSIDE_STEP')
        rows=[];paused=[False]
        class PauseAfterBudget(Exception):pass
        def event(name,**fields):
            rows.append(dict(event=name,**fields))
            if name=='m2_handoff_budget' and not paused[0]:
                paused[0]=True;raise PauseAfterBudget('SYNTHETIC_DIRECT_FINISH_UNIT_INTERRUPTION')
        r=SimpleNamespace(_now=clock,clock=lambda:dict(stamp),first_failure=None,_seq_stop=threading.Event(),
            _target_closed=False,_complete=False,_main_thread=threading.get_ident(),event=event,
            failed_closeout_enabled=True,closeout_contract='failed_closeout_v1',wait_policy=POLICY,
            normal_watchdog_s=5.,camera_initialized=True,slots=[],camera_team=None,
            bridge=None,_waiting_main=False)
        r.normal_wait_budget=MethodType(MultiRobotRuntime.normal_wait_budget,r)
        r._owner_wait_timeout=MethodType(MultiRobotRuntime._owner_wait_timeout,r)
        gate=CurrentBoundaryHandoff(r);self.assertTrue(gate.begin(1))
        with self.assertRaises(PauseAfterBudget):gate.finish(1)
        deadline=gate.deadline;clock.advance(2.)
        self.assertTrue(gate.finish(1));self.assertEqual(gate.deadline,deadline)
        self.assertEqual(sum(row['event']=='m2_outer_return' for row in rows),1)
        self.assertEqual(sum(row['event']=='m2_handoff_budget' for row in rows),1)
        self.assertEqual(deadline,105.)
        self.assertTrue(gate.finish(1));self.assertEqual(gate.deadline,deadline)
        # The actual reducer only labels a phase when source step AND time match.
        sink=HandoffReviewSink(expected_wait_policy=WAIT)
        sink.consume(dict(event='m2_interval_phase',source_step=3,source_time=.025,
            robots={0:{'phase':'HOLD_OFF'},1:{'phase':'IDLE_MAINTENANCE'}}),{'journal_sequence':1})
        row=dict(outcome='READY',waited_seconds=1.5,target_pre=3,outer_id=1,
            clock=dict(post_count=3,completed_time_s=.025))
        sink._record_wait_stats(row,{'journal_sequence':2})
        row['clock']['completed_time_s']=.03
        sink._record_wait_stats(row,{'journal_sequence':3})
        examples=list(sink.ready_over_one_examples)
        self.assertEqual(examples[0]['phases'],{'0':'HOLD_OFF','1':'IDLE_MAINTENANCE'})
        self.assertEqual(examples[1]['phases'],{'0':'UNKNOWN','1':'UNKNOWN'})
        self.evidence=dict(scope='DIRECT_FORMAL_FINISH_UNIT_CONTROLLED_INTERRUPTION_ZERO_SOURCE',
            fixed_deadline=deadline,budget_records=1,elapsed_before_reentry=2.,
            normal_production_exception_recovery_not_claimed=True,
            copied_stats_reducer_examples=examples,stats_inputs_do_not_claim_handoff_validation=True)

    def test_current_epoch_and_foreign_finish_rejected(self):
        stamp=dict(pre_count=3,post_count=3,pending=0,phase='OUTSIDE_STEP',play_generation=1)
        runtime=SimpleNamespace(clock=lambda:copy.deepcopy(stamp),_seq_owner=None,
            _seq_lock=threading.Lock(),_legacy_busy=False,_seq_entries=3,_seq_exits=3,
            _seq_last_exit=3,_current=dict(clock=copy.deepcopy(stamp)))
        gate=CurrentBoundaryHandoff(runtime);gate.active=True;gate.outer=7
        gate.before=dict(stamp,pre_count=2,post_count=2)
        gate.release=dict(clock=copy.deepcopy(stamp),callback_outer_id=7,accepted_sequence=3)
        self.assertTrue(gate.ready(stamp))
        gate.release['clock']['play_generation']=0;gate.wake()
        self.assertFalse(gate.ready(stamp))
        gate.release['clock']=copy.deepcopy(stamp)
        runtime._current['clock']['play_generation']=0;gate.wake()
        self.assertFalse(gate.ready(stamp))
        runtime._current['clock']=copy.deepcopy(stamp)
        with self.assertRaisesRegex(RuntimeError,'Foreign outer handoff epoch'):gate.finish(6)
        self.assertTrue(gate.ready(stamp))
        self.evidence=dict(scope='COPIED_CLOCK_INPUT_REAL_READY_AND_FINISH_NO_NATIVE',
            rejected=['release_play_generation','source_play_generation','foreign_finish_outer'],
            actual_ready_predicate_used=True,notification_not_authorization=True)


if __name__=='__main__':unittest.main(verbosity=2)

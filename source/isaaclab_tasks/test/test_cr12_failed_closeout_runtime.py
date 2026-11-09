"""Formal production closeout tests with explicitly synthetic device/time ports."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import tempfile
import threading
import shutil
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]

import _cr12_multi_robot_handoff as original_handoff
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_multi_robot_stream import review_stream
from _cr12_multi_robot_handoff_review import HandoffReviewSink
from _cr12_single_view_capture import SingleViewRequest,CaptureRequestError
from test_cr12_shared_requests_control import shared_arm_fixture
from test_cr12_arm_positioning_adapter import context as arm_context,RawArt
import _cr12_shared_speed_margin_profile as speed_profile
from _cr12_failure_closeout_contract import active_owner_wait_budget
from test_cr12_failed_closeout_fixture import (FormalHandoffFixture,SharedHandoffFixture,
    SharedCompletionPorts,ARTIFACT_ROOT,configure_fixture,cleanup_through_original_entry,install_wait_port)


class VirtualClock:
    def __init__(self,value=100.):self.value=float(value);self.business=None
    def __call__(self):return self.value if self.business is None else self.business.wall
    def advance(self,amount):
        if self.business is None:self.value+=float(amount)
        else:self.business.wall+=float(amount)
    def bind(self,business):business.wall=self();self.business=business


class FailedCloseoutRuntimeTests(unittest.TestCase):
    def retain(self,f,label):
        destination=Path(tempfile.mkdtemp(prefix=label+'_',dir=ARTIFACT_ROOT))
        shutil.copyfile(f.journal.path,destination/f.journal.path.name)
        for name in ('probe_result.json','failed_closeout_partial.json'):
            if (f.runtime.output_dir/name).exists():shutil.copyfile(f.runtime.output_dir/name,destination/name)
        return str(destination)

    def fixture(self):
        f=FormalHandoffFixture();self.addCleanup(f.close)
        clock=VirtualClock();r=f.runtime
        configure_fixture(f,clock)
        return f,clock

    def start(self,f,count=2):
        for _ in range(count):self.assertTrue(f.advance(),f.runtime.first_failure)

    def strict_review(self,f):
        sink=HandoffReviewSink(required=True,closeout_contract='failed_closeout_v1',
            expected_administrative_budget=dict(administrative_budget=copy.deepcopy(f.administrative_packet),
                play_hard_deadline_s=f.administrative_packet.get('play_hard_deadline_s')))
        return review_stream(f.journal.path,identity=f.journal.identity,sinks=[sink])

    def test_active_scope_minima_and_retained_terminal_counterexample(self):
        # Copied FSM inputs exercise the real pure contract. The shared 3C test
        # separately obtains this snapshot from the real Camera team/authority.
        identity=dict(robot_id=1,task_id=2,claim_token='c',goal_id='g',attempt_id='a',
            capture_id='i',episode_generation=1)
        binding=SimpleNamespace(**identity)
        snapshot=dict(state='SUCCEEDED_OFF',binding=dict(identity,request_ordinal=0),
            request_ids={k:identity[k] for k in ('goal_id','attempt_id','capture_id')},
            capture_boundary={'wall_time':0.},close_boundary={'wall_time':70.265,'physics_step':0},
            retired=True,evidence_revision=1,bound_generation=1,active_generation=1,
            historical_backend_retired=True)
        slot=lambda robot:SimpleNamespace(robot=robot,binding=None,request_started=None,
            requests_started=0 if robot==0 else 1,completion_tail_started=None)
        r=SimpleNamespace(_now=lambda:100.,original_play_started_at=None,
            profile=SimpleNamespace(LIMITS={'playing_s':200.},TASK_EXECUTION_SECONDS=[200.,200.,200.]),
            camera_initialized=True,camera_initial_started=None,slots=[slot(0),slot(1)],
            camera_team=SimpleNamespace(wait_scope_snapshot=lambda robot:copy.deepcopy(snapshot) if robot==1 else None))
        # Historical unconditional arithmetic only, explicitly synthetic; no
        # old dated implementation is imported or presented as current code.
        old=max(0.,snapshot['close_boundary']['wall_time']+30.-100.)
        current=active_owner_wait_budget(r)
        self.assertAlmostEqual(old,.265);self.assertEqual(current['timeout_s'],1.)
        snapshot['close_boundary']['wall_time']=69.
        self.assertEqual(max(0.,69.+30.-100.),0.)
        self.assertEqual(active_owner_wait_budget(r)['timeout_s'],1.)
        outcomes=[]
        for state in ('SUCCEEDED_OFF','FAILED_OFF','STOP_UNCONFIRMED'):
            with self.subTest(state=state):
                snapshot['state']=state
                value=active_owner_wait_budget(r);self.assertEqual(value['timeout_s'],1.)
                self.assertEqual(value['excluded'][0]['reason'],'TERMINAL_OR_RETIRED_CAMERA_STAGE')
        r.slots[1].binding=binding;r.slots[1].request_started=0.;snapshot['retired']=False
        for state in ('CAPTURE_STARTING','WAITING_DATA','DATA_RECEIVED'):
            with self.subTest(state=state):
                snapshot.update(state=state,close_boundary=None,capture_boundary={'wall_time':40.125})
                value=active_owner_wait_budget(r);self.assertEqual(value['timeout_s'],.125);outcomes.append(value)
        for state in ('CAPTURE_CLOSING','CLOSING_AFTER_FAILURE'):
            with self.subTest(state=state):
                snapshot.update(state=state,close_boundary={'wall_time':70.25,'physics_step':0})
                self.assertEqual(active_owner_wait_budget(r)['timeout_s'],.25)
                snapshot['close_boundary']['wall_time']=70.
                self.assertEqual(active_owner_wait_budget(r)['timeout_s'],0.)
                req=SingleViewRequest('g','a','/Render/SYNTHETIC','i');req.state=state
                req.capture_boundary=copy.deepcopy(snapshot['capture_boundary']);req.close_boundary=copy.deepcopy(snapshot['close_boundary'])
                with self.assertRaises(CaptureRequestError):req._check_elapsed(100.,before_tick=False)
        for state,key in (('WAITING_DATA','capture_boundary'),('CAPTURE_CLOSING','close_boundary')):
            snapshot.update(state=state,capture_boundary={'wall_time':40.},close_boundary=None)
            snapshot[key]=None
            with self.assertRaises(ValueError):active_owner_wait_budget(r)
        snapshot['state']='UNKNOWN_STATE'
        with self.assertRaises(ValueError):active_owner_wait_budget(r)
        snapshot.update(state='SUCCEEDED_OFF',retired=False)
        r.slots[1].completion_tail_started=90.625
        self.assertEqual(active_owner_wait_budget(r)['timeout_s'],.625)
        r.slots[1].completion_tail_started=None
        minima=[]
        for name,apply,reset,expected in (
            ('PLAY',lambda:setattr(r,'original_play_started_at',-99.75),lambda:setattr(r,'original_play_started_at',None),.25),
            ('INIT',lambda:(setattr(r,'camera_initialized',False),setattr(r,'camera_initial_started',40.375)),lambda:setattr(r,'camera_initialized',True),.375),
            ('TASK',lambda:setattr(r.slots[1],'request_started',-99.5),lambda:setattr(r.slots[1],'request_started',0.),.5)):
            apply();value=active_owner_wait_budget(r);self.assertEqual(value['timeout_s'],expected);minima.append((name,value));reset()
        # A new request must match current generation and its original start.
        snapshot.update(state='WAITING_DATA',capture_boundary={'wall_time':99.5},close_boundary=None)
        snapshot['binding']['request_ordinal']=1;r.slots[1].requests_started=2
        r.slots[1].request_started=99.
        self.assertEqual(active_owner_wait_budget(r)['timeout_s'],1.)
        snapshot['request_ids']['capture_id']='old-request'
        with self.assertRaises(ValueError):active_owner_wait_budget(r)
        snapshot['request_ids']['capture_id']='i';snapshot['capture_boundary']=None
        with self.assertRaises(ValueError):active_owner_wait_budget(r)
        snapshot.update(state='SUCCEEDED_OFF',capture_boundary=None)
        r.camera_initialized=False;r.camera_initial_started=None;r.camera_init_returns=1
        with self.assertRaises(ValueError):active_owner_wait_budget(r)
        self.evidence=dict(scope='SYNTHETIC_COPIED_TIMER_INPUTS_REAL_FORMAL_CONTRACT',
            old_formula_terminal_remainder=old,current_terminal=current,capture_cases=outcomes,
            active_minima=minima,old_elapsed_0265_not_reconstructed_timeout=True,
            missing_active_start_and_wrong_request_identity_rejected=True)
    def test_normal_zero_same_thread_wrong_epoch_and_full_vs_partial_D12(self):
        f,clock=self.fixture();r=f.runtime
        self.assertTrue(f.advance(lambda:None));self.assertEqual(r._post,0)
        self.start(f);before=copy.deepcopy(r.bridge.counts)
        self.assertTrue(f.advance(lambda:None));self.assertEqual(r.bridge.counts,before)
        allowed=threading.Event();observations=[]
        def observer(row):
            if row['event']=='m2_handoff_wait_begin':
                stale=copy.deepcopy(r.current_boundary_handoff.release)
                stale['callback_outer_id']=f.apps-1
                r.current_boundary_handoff.release=stale;r.current_boundary_handoff.wake()
                observations.append(r.current_boundary_handoff.ready(r.clock()))
                allowed.set()
        f.observer=observer
        def update():
            f.native_boundary()
            f.worker(lambda:(allowed.wait(5) or (_ for _ in ()).throw(AssertionError('barrier')),f.callback()))
        try:self.assertTrue(f.advance(update),r.first_failure)
        finally:allowed.set();f.observer=None;f.join()
        self.assertEqual(observations,[False]);self.assertEqual(len(r.bridge._intervals),1)
        for _ in range(11):self.assertTrue(f.advance(),r.first_failure)
        self.assertEqual(r.bridge.counts['blocks_completed'],1);self.assertEqual(len(r.bridge._intervals),0)
        count=copy.deepcopy(r.bridge.counts);self.assertTrue(f.advance(lambda:None));self.assertEqual(r.bridge.counts,count)
        review=self.strict_review(f)
        # An open, healthy episode is transport-valid without a terminal seal.
        self.assertFalse(review['integrity_verified']);self.assertEqual(review['errors'][0]['message'],'Missing terminal probe seal')
        self.assertEqual(review['sinks'][0]['errors'],[])
        self.evidence=dict(scope='REAL_NORMAL_HANDOFF_D12_SYNTHETIC_PLANT',normal_watchdog=1.,
            source_steps=r._post,finalized=1,partial_block_preserved=True,old_epoch_rejected=True,
            continued=True,terminal=False,review_requires_seal=True)

    def test_late_exit_after_timeout_real_chain_seal_review_and_cleanup(self):
        f,clock=self.fixture();r=f.runtime;self.start(f)
        blocked=threading.Event();release=threading.Event();worker_done=threading.Event();cleanup=[]
        def close_wait(remaining):
            gate=r.current_boundary_handoff
            self.assertIsNotNone(r.first_failure);self.assertFalse(gate.permit)
            release.set();self.assertTrue(worker_done.wait(5));clock.advance(.1)
        install_wait_port(r.current_boundary_handoff,close_wait)
        r.camera_team.release=lambda:cleanup.append('SYNTHETIC_CAMERA_DEVICE_RELEASE')
        def observer(row):
            if row['event']=='sequential_legacy_exit' and row['clock']['post_count']==3:
                blocked.set()
                if not release.wait(5):raise AssertionError('owner barrier')
            if row['event']=='m2_handoff_wait_begin':clock.advance(1.1)
        f.observer=observer
        def update():
            f.native_boundary()
            def body():
                try:f.callback()
                finally:worker_done.set()
            f.worker(body);self.assertTrue(blocked.wait(5))
        try:
            with patch.object(original_handoff,'time',SimpleNamespace(monotonic=clock)):
                self.assertFalse(f.advance(update))
        finally:release.set();f.observer=None;f.join()
        first=copy.deepcopy(r.first_failure)
        self.assertEqual(first['where'],'m2_current_boundary_handoff')
        self.assertEqual(first['category'],'M2_HANDOFF_NOT_ESTABLISHED')
        self.assertTrue(r.failed_closeout_owner_idle());self.assertFalse(r.current_boundary_handoff.permit)
        self.assertFalse(r.camera_release_attempted)
        close=cleanup_through_original_entry(f,clock)
        self.assertNotIn('app.update',close['calls'])
        self.assertEqual(cleanup,['SYNTHETIC_CAMERA_DEVICE_RELEASE'])
        self.assertTrue(r.camera_release_attempted)
        self.assertIsNotNone(r.sealed_probe);self.assertFalse(r.sealed_probe['probe_evidence_complete'])
        self.assertTrue(r._failed_closeout_snapshot['copied_fields_not_atomic_state'])
        self.assertEqual(r._failed_closeout_snapshot['native_event_dispatch'],'NOT_CLAIMED')
        compact=json.loads((r.output_dir/'probe_result.json').read_text(encoding='utf-8'))
        self.assertEqual(compact,r.sealed_probe)
        review=self.strict_review(f)
        self.assertTrue(review['integrity_verified'],review['errors'])
        self.assertTrue(review['semantic_verified'],review['sinks'])
        self.assertFalse(review['sinks'][0]['complete'])
        updates=[];self.assertFalse(f.advance(lambda:updates.append(True)));self.assertEqual(updates,[])
        r.finalize_failed_closeout();self.assertEqual(cleanup,['SYNTHETIC_CAMERA_DEVICE_RELEASE'])
        self.assertEqual(r.first_failure,first)
        self.evidence=dict(scope='REAL_WAIT_FAIL_LATE_OWNER_MAIN_SEAL_REVIEW_ORIGINAL_CLOSE_ENTRY_SYNTHETIC_DEVICES',
            first_failure=first,state=f.observed_state(),review=review,
            normal_deadline=r.current_boundary_handoff.deadline,
            failure_closeout=r.current_boundary_handoff.failure_closeout_result,
            no_late_continuation=True,cleanup_calls=cleanup,compact_memory_equal=True,
            retained_synthetic_artifacts=self.retain(f,'late_exit'))

    def test_timeout_decision_latches_before_diagnostic_IO_without_deadline_renewal(self):
        cases=[]
        for write_error in (False,True):
            with self.subTest(wait_end_write_error=write_error):
                f,clock=self.fixture();r=f.runtime;self.start(f)
                gate=r.current_boundary_handoff
                blocked=threading.Event();release=threading.Event();worker_done=threading.Event()
                observed=[];failure_rows=[];write=r._journal
                def observer(row):
                    if row['event']=='sequential_legacy_exit' and row['clock']['post_count']==3:
                        blocked.set()
                        if not release.wait(5):raise AssertionError('Synthetic owner barrier')
                    if row['event']=='m2_handoff_wait_begin':clock.advance(1.)
                f.observer=observer
                def captured(stage,row):
                    return dict(stage=stage,at_s=clock(),first=copy.deepcopy(r.first_failure),
                        failure_at_s=r.failure_at_s,deadlines=copy.deepcopy(r.failed_closeout_deadlines),
                        stop_intent=copy.deepcopy(r._stop_intent_evidence),permit=gate.permit,
                        target_closed=r._target_closed,stop_set=r._seq_stop.is_set(),
                        row=copy.deepcopy(row))
                def delayed_write(row):
                    if row['event']=='failure':
                        failure_rows.append(copy.deepcopy(row))
                        if len(failure_rows)==1:
                            observed.append(captured('BEFORE_FAILURE_DIAGNOSTIC_IO',row))
                            # Synthetic delay chosen to expose the historical gap;
                            # it is not replay of the native scheduler or filesystem.
                            clock.advance(.328)
                    if row['event']=='m2_handoff_wait_end' and row.get('outcome')=='TIMEOUT':
                        observed.append(captured('BEFORE_TIMEOUT_DIAGNOSTIC_IO',row))
                        clock.advance(2.)
                        release.set()
                        if not worker_done.wait(5):raise AssertionError('Late owner did not return')
                        observed.append(captured('AFTER_LATE_RELEASE_BEFORE_DIAGNOSTIC_RETURN',row))
                        if write_error:raise OSError('SYNTHETIC TIMEOUT diagnostic write failure')
                    return write(row)
                r._journal=delayed_write
                def update():
                    f.native_boundary()
                    def body():
                        try:f.callback()
                        finally:worker_done.set()
                    f.worker(body);self.assertTrue(blocked.wait(5))
                try:self.assertFalse(f.advance(update))
                finally:
                    release.set();f.observer=None;f.join();r._journal=write
                self.assertEqual([item['stage'] for item in observed],[
                    'BEFORE_FAILURE_DIAGNOSTIC_IO','BEFORE_TIMEOUT_DIAGNOSTIC_IO',
                    'AFTER_LATE_RELEASE_BEFORE_DIAGNOSTIC_RETURN'])
                first=copy.deepcopy(r.first_failure)
                self.assertEqual(first['category'],'M2_HANDOFF_NOT_ESTABLISHED')
                self.assertEqual(first['where'],'m2_current_boundary_handoff')
                decision=first['handoff_timeout_observation']['decision_at_s']
                self.assertEqual(decision,101.);self.assertEqual(decision,gate.deadline)
                self.assertEqual(first['failure_at_source_s'],decision)
                original_deadlines=observed[0]['deadlines']
                self.assertEqual(original_deadlines['closing_origin_s'],decision)
                self.assertEqual(original_deadlines['soft_deadline_s'],decision+55.)
                for item in observed:
                    self.assertEqual(item['first']['category'],'M2_HANDOFF_NOT_ESTABLISHED')
                    self.assertEqual(item['failure_at_s'],decision)
                    self.assertEqual(item['stop_intent']['failure_at_source_s'],decision)
                    self.assertEqual(item['deadlines'],original_deadlines)
                    self.assertFalse(item['permit']);self.assertTrue(item['target_closed']);self.assertTrue(item['stop_set'])
                self.assertAlmostEqual(observed[1]['at_s']-decision,.328)
                self.assertAlmostEqual(observed[2]['at_s']-decision,2.328)
                snapshot=first['handoff_timeout_predicate_snapshot']
                self.assertEqual(snapshot['sampling_scope'],'AFTER_FAILURE_GATE_CLOSED_BEFORE_FAILURE_IO')
                self.assertEqual(snapshot['decision_at_s'],decision)
                self.assertEqual(snapshot['observed_at_s'],decision)
                self.assertIn('owner_absent',snapshot['missing'])
                self.assertIn('accepted_exit_sequence',snapshot['missing'])
                self.assertEqual(observed[1]['row']['predicate_snapshot'],snapshot)
                self.assertTrue(r.failed_closeout_owner_idle())
                self.assertFalse(gate.permit);self.assertEqual(r.failed_closeout_deadlines,original_deadlines)
                self.assertEqual(len(failure_rows),2 if write_error else 1)
                self.assertEqual(sum(row['failure']['category']=='M2_HANDOFF_NOT_ESTABLISHED'
                    for row in failure_rows),1)
                secondary=[item for item in r.secondary_errors if
                    item.get('message')=='SYNTHETIC TIMEOUT diagnostic write failure']
                self.assertEqual(len(secondary),int(write_error))
                if write_error:self.assertEqual(secondary[0]['type'],'OSError')
                updates=[];self.assertFalse(f.advance(lambda:updates.append(True)));self.assertEqual(updates,[])
                self.assertEqual(r.first_failure,first)
                cases.append(dict(write_error=write_error,observations=observed,first_failure=first,
                    secondary_errors=copy.deepcopy(r.secondary_errors),late_release_never_permits=True,
                    retained_synthetic_artifacts=self.retain(f,'timeout_decision')))
        self.evidence=dict(scope='POST_OWNED_REAL_TIMEOUT_FAIL_GATES_SYNTHETIC_TIME_AND_IO_NOT_NATIVE',
            cases=cases,real_failure_latch_not_mocked=True,normal_watchdog_s=1.,
            synchronous_IO_preemption='NOT_PROVIDED_OUTER_SUPERVISION_BOUNDARY',
            native_revalidation='NOT_PERFORMED_SINGLE_APP_ALREADY_CONSUMED')

    def test_permanent_owner_and_runtime_lock_return_bounded_partial(self):
        f,clock=self.fixture();r=f.runtime;self.start(f)
        configure_fixture(f,clock,earlier_closing=47.)
        # Real failure latch occurs before another synthetic worker holds both
        # locks; this test cannot claim to preempt a blocked fail/fsync call.
        r.fail(ReferenceFailure('SYNTHETIC_FAILURE','bounded partial'),where='synthetic_before_lock')
        acquired=threading.Event();release=threading.Event()
        def hold():
            with r._seq_lock:
                with r._lock:
                    acquired.set()
                    if not release.wait(5):raise AssertionError('lock fixture teardown barrier')
        f.worker(hold);self.assertTrue(acquired.wait(5))
        try:
            self.assertFalse(r.current_boundary_handoff.close('STOP_OR_FAILURE'))
            partial=r.failed_closeout_partial
            self.assertEqual(partial['clock'],'UNKNOWN_RUNTIME_LOCK_OCCUPIED')
            self.assertFalse(partial['quiescent']);self.assertIsNone(r.sealed_probe)
            self.assertFalse(r.camera_release_attempted)
            self.assertAlmostEqual(clock(),102.)
            self.assertTrue((r.output_dir/'failed_closeout_partial.json').is_file())
            self.assertTrue(r._seq_lock.locked());self.assertFalse(r.current_boundary_handoff.permit)
        finally:release.set();f.join()
        self.assertEqual(r.finalize_failed_closeout(),partial);self.assertIsNone(r.sealed_probe)
        self.evidence=dict(scope='SYNTHETIC_LOCK_OCCUPANCY_PARTIAL_NOT_SEALED',partial=partial,
            failure_budget_used=2.,no_force_unlock=True,no_Camera_release=True,
            synchronous_fail_and_fsync_preemption='NOT_PROVIDED_OUTER_SUPERVISION_BOUNDARY')

    def test_partial_peer_write_and_unknown_dispatch_cleanup(self):
        f,clock=self.fixture();r=f.runtime;self.start(f,1)
        def fail(*args):raise OSError('SYNTHETIC second carrier write failure')
        f.native.fixtures[1].carrier.set_kinematic_targets=fail
        self.assertFalse(f.advance());self.assertIsNotNone(r.first_failure)
        self.assertEqual([s.carrier_attempts for s in r.slots],[1,1])
        self.assertEqual([s.carrier_returns for s in r.slots],[1,0])
        self.assertFalse(r.camera_release_attempted)
        skipped=r.close_camera()
        self.assertEqual(skipped['status'],'NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE')
        self.assertFalse(r.camera_release_attempted)
        first=copy.deepcopy(r.first_failure)
        calls=[]
        def cleanup_error():raise OSError('SYNTHETIC subscription cleanup failure')
        def device_release():calls.append(True);cleanup_error()
        original_release=r.camera_team.release
        self.addCleanup(lambda:setattr(r.camera_team,'release',original_release))
        r.camera_team.release=device_release
        close=cleanup_through_original_entry(f,clock)
        r.close_camera(cleanup_context=close['resources']['main_cleanup_context'])
        self.assertEqual(r.first_failure,first)
        self.assertEqual(sum(x['where']=='m2_camera_release' for x in r.secondary_errors),1)
        self.assertEqual(len(calls),1)
        self.assertTrue(r.camera_release_attempted)
        self.evidence=dict(scope='REAL_PARTIAL_CARRIER_DISPATCH_SYNTHETIC_SECOND_SETTER_FAILURE',
            state=f.observed_state(),first_failure=first,cleanup_secondary_once=True,
            original_phase_write_not_rolled_back=True)

    def test_shared_three_C_route_idle_retired_timer_then_failure_preserves_facts(self):
        directory=Path(tempfile.mkdtemp(prefix='shared_three_',dir=ARTIFACT_ROOT))
        f=SharedHandoffFixture(directory,runtime_class=MultiRobotRuntime);self.addCleanup(f.close)
        r=f.runtime;clock=VirtualClock()
        configure_fixture(f,clock)
        self.start(f)
        ports=SharedCompletionPorts(f)
        self.assertEqual(ports.three_completions(),3)
        self.assertEqual([s.phase for s in r.slots],['ROUTE','IDLE_MAINTENANCE'])
        self.assertEqual([s.session.phase for s in r.slots],['TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'])
        self.assertEqual([x['task_id'] for x in r.slots[0].task_history],[1])
        self.assertEqual([x['task_id'] for x in r.slots[1].task_history],[2,3])
        self.assertEqual(r.slots[0].binding.task_id,0);self.assertIsNone(r.slots[1].binding)
        retired=r.camera_team.requests[1]
        self.assertEqual(retired.state,'SUCCEEDED_OFF');self.assertTrue(r.camera_team.owners[1]._request_retired)
        old_boundary=copy.deepcopy(retired.close_boundary)
        f.business.wall=old_boundary['wall_time']+29.735
        self.assertAlmostEqual(max(0.,old_boundary['wall_time']+30.-r._now()),.265)
        self.assertEqual(r._owner_wait_timeout(),1.)
        f.business.wall+=.3
        self.assertEqual(max(0.,old_boundary['wall_time']+30.-r._now()),0.)
        self.assertEqual(r._owner_wait_timeout(),1.);self.assertEqual(retired.close_boundary,old_boundary)
        facts=copy.deepcopy(r.bridge.counts);receipts=tuple(r.bridge.receipts);archives=list(r.camera_team.archives)
        # Seven real D12-authority intervals in a partial block; timeout is on
        # the eighth source callback, whose owner exit is deliberately late.
        for _ in range(7):self.assertTrue(f.advance(),r.first_failure)
        self.assertEqual(len(r.bridge._intervals),7)
        blocked=threading.Event();release=threading.Event();done=threading.Event()
        delayed_step=r._post+1
        def late(row):
            if row['event']=='sequential_legacy_exit' and row['clock']['post_count']==delayed_step:
                blocked.set()
                if not release.wait(5):raise AssertionError('shared owner barrier')
            if row['event']=='m2_handoff_wait_begin':clock.advance(1.1)
        ports.after_event=late
        def wait(remaining):release.set();self.assertTrue(done.wait(5));clock.advance(.1)
        install_wait_port(r.current_boundary_handoff,wait)
        def update():
            f.native_boundary()
            def callback():
                try:f.callback()
                finally:done.set()
            f.worker(callback);self.assertTrue(blocked.wait(5))
        try:
            with patch.object(original_handoff,'time',SimpleNamespace(monotonic=clock)):
                self.assertFalse(f.advance(update))
        finally:release.set();ports.after_event=None;f.join()
        self.assertEqual(r.bridge.counts['completion_count'],3);self.assertEqual(r.bridge.counts['terminal_ack_count'],0)
        self.assertEqual(r.bridge.counts['adapter_retire_count'],3);self.assertEqual(len(r.artifacts),3)
        self.assertEqual(r.bridge.receipts,receipts);self.assertEqual(r.camera_team.archives,archives)
        self.assertEqual(r.bridge.counts['blocks_completed'],facts['blocks_completed'])
        review=self.strict_review(f)
        self.assertTrue(review['integrity_verified'],review['errors']);self.assertTrue(review['semantic_verified'],review['sinks'])
        self.assertFalse(review['sinks'][0]['complete'])
        self.evidence=dict(scope='SHARED_AUTHORITY_CAMERA_CUSTODY_REAL_SYNTHETIC_COMPLETION_CONTROL_PORTS',
            native_numeric_rollout=False,completions=3,receipts=3,artifacts=3,terminal_ack=0,
            old_formula_retired_remainder=.265,current_remainder=1.,old_formula_expired_zero=True,
            old_boundary_unchanged=True,partial_intervals=len(r.bridge._intervals),
            state=f.observed_state(),review=review,retained_synthetic_artifacts=str(directory))

    def test_shared_normal_terminal_control(self):
        directory=Path(tempfile.mkdtemp(prefix='shared_terminal_',dir=ARTIFACT_ROOT))
        f=SharedHandoffFixture(directory,runtime_class=MultiRobotRuntime);self.addCleanup(f.close)
        r=f.runtime;clock=VirtualClock();configure_fixture(f,clock)
        self.start(f);ports=SharedCompletionPorts(f);self.assertEqual(ports.three_completions(),3)
        x=f.business;self.assertEqual(ports.block((0,),lambda:(x.start_capture((0,)),x.data_off((0,)))),4)
        self.assertTrue(r._complete);self.assertIsNone(r.first_failure)
        self.assertEqual(r.bridge.counts['terminal_ack_count'],1);self.assertEqual(len(r.artifacts),4)
        self.assertIsNotNone(r.sealed_probe);self.assertTrue(r.sealed_probe['probe_evidence_complete'])
        updates=[];self.assertFalse(f.advance(lambda:updates.append(True)));self.assertEqual(updates,[])
        review=self.strict_review(f)
        self.assertTrue(review['integrity_verified'],review['errors']);self.assertTrue(review['semantic_verified'],review['sinks'])
        self.assertTrue(review['sinks'][0]['complete'])
        with self.subTest(case='OMITTED_CURRENT_TASK_SCOPE_REJECTED_BY_REAL_REVIEWER'):
            actual_sink=HandoffReviewSink(required=True,closeout_contract='failed_closeout_v1',
                expected_administrative_budget=dict(administrative_budget=f.administrative_packet,
                    play_hard_deadline_s=None))
            altered=[]
            class OmissionPort:
                def consume(self,row,ref):
                    if row.get('event')=='m2_handoff_budget' and not altered:
                        terms=row['budget']['terms']
                        victim=next((x for x in terms if x['scope']=='ACTIVE_TASK'),None)
                        if victim is not None:
                            row=copy.deepcopy(row)
                            row['budget']['terms'].remove(victim);altered.append(ref['journal_sequence'])
                    actual_sink.consume(row,ref)
                def finish(self):return actual_sink.finish()
                def summary(self):return actual_sink.summary()
            omission=review_stream(f.journal.path,identity=f.journal.identity,sinks=[OmissionPort()])
            self.assertEqual(len(altered),1);self.assertTrue(omission['integrity_verified'])
            self.assertFalse(omission['semantic_verified'])
            self.assertTrue(any('omitted a current active task' in x['message'] for x in actual_sink.errors),actual_sink.errors)
        normal_state=f.observed_state();normal_probe=copy.deepcopy(r.sealed_probe)
        normal_artifacts=self.retain(f,'normal_before_late_failure')
        with self.subTest(case='SEALED_SUCCESS_THEN_LATE_FAILURE'):
            clock.advance(1.)
            r.fail(ReferenceFailure('SYNTHETIC_LATE_CLOSE_ERROR','after saved four-C snapshot'),where='late_close_test')
            projection=r.failed_closeout_summary_copy()
            self.assertEqual(r.sealed_probe,normal_probe)
            self.assertEqual(projection['first_failure'],r.first_failure)
            self.assertEqual(projection['post_snapshot_failure'],r.first_failure)
            self.assertFalse(projection['probe_evidence_complete'])
            self.assertTrue(projection['original_snapshot_probe_evidence_complete'])
            self.assertEqual(projection['status'],r.profile.PARTIAL)
            self.assertEqual(r.bridge.counts['completion_count'],4)
            self.assertEqual(r.bridge.counts['terminal_ack_count'],1)
            self.assertFalse(r.current_boundary_handoff.permit)
        self.evidence=dict(scope='NORMAL_CONTROL_REAL_HANDOFF_MAIN_D12_CAMERA_AUTHORITY_SYNTHETIC_COMPLETION_CONTROL',
            native_numeric_rollout=False,completions=4,terminal_ack=1,state=normal_state,
            review=review,retained_normal_prefix=normal_artifacts,retained_synthetic_artifacts=str(directory),
            omitted_task_scope_rejected=actual_sink.errors,
            late_failure_projection=dict(first_failure=projection['first_failure'],status=projection['status'],
                probe_evidence_complete=False,original_snapshot_unchanged=True,counts=copy.deepcopy(r.bridge.counts)))

    def test_real_joint_partial_transaction_keeps_peer_commit_and_pending(self):
        scenario=speed_profile.load_scenario()
        def fail(*args):raise OSError('SYNTHETIC peer joint-position target failure')
        first_fixture=shared_arm_fixture(robot=0,task=1,scenario=scenario)
        # The adapter captures native setter callables at initialization. Bind
        # the failing DEVICE port then, without replacing any later capability
        # validation, adapter submit method, or session commit/pending rule.
        with patch.object(RawArt,'set_dof_position_targets',fail):
            second_fixture=shared_arm_fixture(robot=1,task=2,scenario=scenario)
        fixtures=[first_fixture,second_fixture]
        prepared=[]
        for f,s,kw in fixtures:
            prepared.append(f.adapter.prepare_arm(s,context=arm_context(f),source_ref=kw['source_ref'],
                predicted_guard=kw['predicted_guard']))
        first,s0,kw0=fixtures[0];second,s1,kw1=fixtures[1]
        committed=first.adapter.submit_prepared_arm(prepared[0],s0,context=arm_context(first),source_ref=kw0['source_ref'])
        with self.assertRaises(OSError):
            second.adapter.submit_prepared_arm(prepared[1],s1,context=arm_context(second),source_ref=kw1['source_ref'])
        a,b=first.adapter.arm_session,second.adapter.arm_session
        self.assertTrue(committed['committed']);self.assertIsNotNone(a.pending)
        self.assertFalse(second.adapter.arm_last_transaction['committed']);self.assertIsNone(b.pending)
        self.assertEqual([a.controller.generation,b.controller.generation],[1,0])
        self.assertEqual(first.adapter.arm_last_transaction['setter_returns'],['position','velocity'])
        self.assertEqual(second.adapter.arm_last_transaction['setter_attempts'],['position'])
        self.assertEqual(second.adapter.arm_last_transaction['setter_returns'],[])
        self.evidence=dict(scope='REAL_TWO_ADAPTER_PREPARE_SUBMIT_COMMIT_SYNTHETIC_DEVICE_INPUTS',
            common_source_clock=list(s0['clock']),first=dict(committed=True,pending=copy.deepcopy(a.pending),
                transaction=first.adapter.arm_last_transaction),second=dict(committed=False,pending=b.pending,
                transaction=second.adapter.arm_last_transaction),no_extra_feedback_or_rollback=True,
            runtime_handoff_integration='COVERED_SEPARATELY_NOT_CLAIMED_BY_THIS_ADAPTER_SEAM')

    def test_atomic_prefix_with_inflight_summary_is_not_quiescent_terminal(self):
        f,clock=self.fixture();r=f.runtime;self.start(f)
        captured=[];blocked=threading.Event();release=threading.Event()
        def observer(row):
            if row['event']=='sequential_legacy_exit' and row['clock']['post_count']==3:
                # Explicit negative control: ask the real writer to seal a real
                # in-flight snapshot. The production safe finalizer is NOT
                # invoked here and never claims this as a quiescent snapshot.
                snapshot=r.summary()
                receipt=f.journal.write_probe_seal(dict(event='probe_sealed',probe=snapshot))
                captured.append(receipt['sealed_probe']);blocked.set()
                if not release.wait(5):raise AssertionError('negative snapshot barrier')
            if row['event']=='m2_handoff_wait_begin':release.set()
        f.observer=observer
        def update():
            f.native_boundary();f.worker(f.callback);self.assertTrue(blocked.wait(5))
        try:self.assertTrue(f.advance(update),r.first_failure)
        finally:release.set();f.observer=None;f.join()
        snapshot=captured[0]
        self.assertIsNotNone(snapshot['sequential_guard']['active_owner'])
        self.assertTrue(snapshot['sequential_guard']['lock_locked'])
        self.assertFalse(snapshot['probe_evidence_complete'])
        review=self.strict_review(f)
        self.assertTrue(review['integrity_verified'],review['errors'])
        self.assertFalse(review['sinks'][0]['complete'])
        self.evidence=dict(scope='EXPLICIT_NONQUIESCENT_SNAPSHOT_NEGATIVE_CONTROL_REAL_ATOMIC_WRITER',
            snapshot_scope=dict(active_owner=snapshot['sequential_guard']['active_owner'],
                owner_lock_locked=True,probe_complete=False),review=review,
            transport_integrity_does_not_establish_terminal=True)

    def test_same_thread_failure_close_never_waits_for_itself(self):
        f,clock=self.fixture();r=f.runtime;self.start(f,1);waits=[];seen=[]
        r.current_boundary_handoff.condition.wait=lambda *args:waits.append(True)
        def observer(row):
            if row['event']=='sequential_legacy_entry' and row['accepted_sequence']==2:
                r.fail(ReferenceFailure('SYNTHETIC_SELF_OWNER_FAILURE','self-owner close'),where='synthetic_self_owner')
                self.assertFalse(r.current_boundary_handoff.close('STOP_OR_FAILURE'))
                seen.append(r.current_boundary_handoff.failure_closeout_result['outcome'])
        f.observer=observer
        try:self.assertFalse(f.advance())
        finally:f.observer=None
        self.assertEqual(waits,[]);self.assertEqual(seen,['SELF_OR_FOREIGN_THREAD_DEFERRED_TO_MAIN'])
        self.assertTrue(r.failed_closeout_owner_idle());self.assertFalse(r.current_boundary_handoff.permit)
        self.assertFalse(r.camera_release_attempted);self.assertIsNone(r.sealed_probe)
        self.evidence=dict(scope='REAL_SAME_THREAD_OWNER_FAILURE_SYNTHETIC_CALLSITE',
            self_wait_calls=0,forced_unlock=False,partial=r.failed_closeout_partial,
            later_owner_exit=True,no_continuation=True)

    def test_idle_seal_lease_runtime_lock_soft_deadline_and_first_error_race(self):
        evidence=[]
        with self.subTest(case='EXPLICIT_SEAL_IO_FAILURE_ENTERS_REAL_FAILURE_HOOKS'):
            f,clock=self.fixture();r=f.runtime;write=r._journal
            def poisoned_seal(row):
                if row['event']=='probe_sealed':raise OSError('SYNTHETIC explicit seal IO failure')
                return write(row)
            r._journal=poisoned_seal
            r.seal()
            self.assertEqual(r.first_failure['where'],'probe_seal_recording')
            self.assertEqual(r.first_failure['type'],'OSError')
            self.assertIsNotNone(r.failure_at_s);self.assertIsNotNone(r.failed_closeout_deadlines)
            self.assertFalse(r.current_boundary_handoff.permit)
            self.assertIsNone(r.sealed_probe)
            evidence.append(dict(case='EXPLICIT_SEAL_IO_FAILURE_ENTERS_REAL_FAILURE_HOOKS',
                first=r.first_failure,deadlines=r.failed_closeout_deadlines))
        with self.subTest(case='RUNTIME_LOCK_ONLY'):
            f,clock=self.fixture();r=f.runtime
            r.fail(ReferenceFailure('ORIGINAL','keep first'),where='before_lock')
            acquired=threading.Event();release=threading.Event()
            def hold():
                with r._lock:
                    acquired.set()
                    if not release.wait(5):raise AssertionError('state-lock teardown barrier')
            f.worker(hold);self.assertTrue(acquired.wait(5))
            try:
                self.assertTrue(r.failed_closeout_owner_idle())
                self.assertFalse(r.current_boundary_handoff.close('STOP_OR_FAILURE'))
                self.assertEqual(r.failed_closeout_partial['reason'],'RUNTIME_STATE_LOCK_UNAVAILABLE')
                self.assertIsNone(r.sealed_probe);self.assertFalse(r.camera_release_attempted)
            finally:release.set();f.join()
            evidence.append(dict(case='RUNTIME_LOCK_ONLY',partial=r.failed_closeout_partial))
        with self.subTest(case='EXPIRED_SOFT_DEADLINE'):
            f,clock=self.fixture();r=f.runtime
            configure_fixture(f,clock,earlier_closing=45.)
            r.fail(ReferenceFailure('ORIGINAL','expired original soft deadline'),where='before_close')
            self.assertFalse(r.current_boundary_handoff.close('STOP_OR_FAILURE'))
            self.assertIsNone(r.sealed_probe);self.assertFalse(r.camera_release_attempted)
            self.assertEqual(r.failed_closeout_partial['reason'],'ADMINISTRATIVE_SOFT_DEADLINE')
            evidence.append(dict(case='EXPIRED_SOFT_DEADLINE',partial=r.failed_closeout_partial))
        with self.subTest(case='REAL_IDLE_LEASE_EXCLUDES_LATE_CALLBACK'):
            f,clock=self.fixture();r=f.runtime;observed=[]
            r.fail(ReferenceFailure('ORIGINAL','idle final seal'),where='before_close')
            def observer(row):
                if row['event']=='probe_sealed':
                    self.assertTrue(r._seq_lock.locked())
                    self.assertEqual(r._seq_control_owner,threading.get_ident())
                    thread=f.worker(f.callback);thread.join(5);self.assertFalse(thread.is_alive())
                    self.assertIsNone(r._seq_owner)
                    observed.append(dict(control_owner=threading.get_ident(),queued_late=r._seq_events.qsize()))
            f.observer=observer
            try:self.assertFalse(r.current_boundary_handoff.close('STOP_OR_FAILURE'))
            finally:f.observer=None;f.join()
            self.assertEqual(len(observed),1);self.assertIsNotNone(r.sealed_probe)
            self.assertEqual(r.first_failure['category'],'ORIGINAL')
            self.assertFalse(r._seq_lock.locked());self.assertIsNone(r._seq_control_owner)
            evidence.append(dict(case='REAL_IDLE_LEASE_EXCLUDES_LATE_CALLBACK',observed=observed,
                sealed_once=True,late_event_pending_not_relabelled_as_quiescent_native=True))
        with self.subTest(case='SERIAL_FIRST_ERROR_LATCH'):
            f,clock=self.fixture();r=f.runtime;entered=threading.Event();competing=threading.Event()
            original=ReferenceFailure('ORIGINAL_FOREIGN_ERROR','first original failure')
            remember=r._remember_failure
            def barrier(error,*a,**k):
                if error is original:
                    entered.set()
                    if not competing.wait(5):raise AssertionError('competing error not scheduled')
                return remember(error,*a,**k)
            r._remember_failure=barrier
            f.worker(lambda:r.fail(original,where='original_foreign'))
            self.assertTrue(entered.wait(5));self.assertTrue(r._target_closed)
            def secondary():
                competing.set();r.fail(ReferenceFailure('LATER_GATE_ERROR','later gate rejection'),where='later_gate')
            f.worker(secondary);f.join();r._remember_failure=remember
            self.assertEqual(r.first_failure['category'],'ORIGINAL_FOREIGN_ERROR')
            self.assertTrue(any(row.get('category')=='LATER_GATE_ERROR' for row in r.secondary_errors))
            evidence.append(dict(case='SERIAL_FIRST_ERROR_LATCH',first=r.first_failure,
                secondary=r.secondary_errors,first_failure_at=r.failure_at_s))
        self.evidence=dict(scope='TARGETED_SYNTHETIC_LOCK_AND_LATCH_INTERLEAVINGS',cases=evidence,
            initial_fail_runtime_lock_or_fsync_preemption='NOT_PROVIDED_OR_CLAIMED')


if __name__=='__main__':unittest.main(verbosity=2)

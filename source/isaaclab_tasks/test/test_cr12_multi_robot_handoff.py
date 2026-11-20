"""Actual production outer handoff with explicitly SYNTHETIC native/data IO.

No App/Kit/PhysX is created. The formal runtime callback, sequential owner,
source readers, controllers, bridge, authority and main service are unchanged.
Thread ordering uses Events and durable journal boundaries, never timed sleeps.
"""
from __future__ import annotations
import copy
import importlib.util
from pathlib import Path
import threading
import unittest
from types import SimpleNamespace,MethodType

import numpy as np
from test_cr12_multi_robot_source_dispatch import RuntimeFixture
import test_cr12_multi_robot_bridge as business_q
from _cr12_multi_robot_handoff import advance_original_outer_update
from _cr12_multi_robot_profile import H
from _cr12_mobile_native import interval_twist


class HandoffFixture(RuntimeFixture):
    """Actual production service initializes the real Camera team and bridge."""
    def __init__(self, *, runtime_class=None, candidate_contract=None, business_factory=None):
        super().__init__(candidate_contract=candidate_contract,**({} if runtime_class is None else dict(runtime_class=runtime_class)))
        self.business=(business_q.TeamFixture(initialize_camera=False) if business_factory is None else business_factory())
        self.runtime.camera_team=self.business.team
        self.runtime.camera_config=self.business.bridge.camera_config
        if candidate_contract is not None:
            from _cr12_camera_mount import resolve_scenario_mount
            from _cr12_transport_envelope import DEFAULT_URDF
            self.runtime.camera_config=resolve_scenario_mount(DEFAULT_URDF,self.runtime.scenario)
        self.business.team.emit=self.runtime.event
        self.observer=None;self.threads=[];self.worker_errors=[];self.apps=0
        original=self.runtime._journal
        def journal(row):
            receipt=original(row)
            if self.observer is not None:self.observer(row)
            return receipt
        self.runtime._journal=journal

    def native_boundary(self):
        # The analytical plant consumes the PREVIOUS actual native setter.
        # No controller, source getter or submission is replaced.
        for f in self.native.fixtures:
            drive_targets={key:f.art.values[key].copy() for key in
                ('get_dof_position_targets','get_dof_velocity_targets')}
            target=f.carrier.command
            before=f.fx.root.copy()
            actual=f.fx.carrier_pose.copy() if target is None else target.copy()
            twist=interval_twist(before,actual,H)
            f.fx.carrier_pose=actual.copy();f.carrier.velocity=twist.copy()
            f.fx.state(actual,twist);f.refresh_parameters()
            f.art.values.update(drive_targets)
        self.native.tick=self.runtime._post+1
        self.runtime.on_pre(H);self.runtime.on_post(H)

    def callback(self):
        self.demo._on_physics_step(H)

    def worker(self,call):
        def invoke():
            try:call()
            except BaseException as error:self.worker_errors.append(error)
        thread=threading.Thread(target=invoke,name='SYNTHETIC_original_callback')
        self.threads.append(thread);thread.start();return thread

    def advance(self,update=None,*,stop=None):
        self.apps+=1
        def normal():self.native_boundary();self.callback()
        result=advance_original_outer_update(SimpleNamespace(update=normal if update is None else update),
            self.runtime,self.apps,stop=stop)
        if self.runtime.bridge is not None:self.business.bridge=self.runtime.bridge
        return result

    def join(self):
        for thread in self.threads:
            thread.join(4)
            if thread.is_alive():raise AssertionError('SYNTHETIC callback did not exit')
        if self.worker_errors:raise AssertionError(repr(self.worker_errors))

    def close(self):
        self.join();super().close()


class MultiRobotHandoffTests(unittest.TestCase):
    def fixture(self):
        fixture=HandoffFixture();self.addCleanup(fixture.close);return fixture

    def require_pass(self,f):
        self.assertTrue(f.advance(),f.runtime.first_failure)
        self.assertIsNone(f.runtime.first_failure)

    def test_first_route_compilation_follows_c2_release_on_original_main(self):
        from unittest.mock import patch
        import _cr12_multi_robot_runtime as runtime_module
        f=self.fixture();r=f.runtime;self.require_pass(f)
        self.assertEqual([s.carrier_returns for s in r.slots],[0,0])
        first_Ak=id(r.bridge._admission)
        original=runtime_module.planar.compile_trajectory
        calls=[];callback_threads=[];allowed=threading.Event()
        def compile_observed(sample,**kwargs):
            # This wrapper records the unchanged real compiler's context and
            # returns its actual plan. It supplies no candidate or completion.
            self.assertEqual(threading.get_ident(),r._main_thread)
            self.assertNotEqual(threading.get_ident(),callback_threads[0])
            self.assertEqual(sample['clock'][0],2)
            self.assertEqual(r._seq_exits,2)
            self.assertEqual(r.current_boundary_handoff.release['clock'],r.clock())
            self.assertEqual(r._seq_owner['scope_kind'],'SAME_BOUNDARY_HANDOFF')
            self.assertTrue(r._handoff_active)
            self.assertEqual(id(r.bridge._admission),first_Ak)
            self.assertTrue(kwargs['first_route'])
            calls.append(dict(robot_id=kwargs['robot_id'],thread_id=threading.get_ident(),
                scope_kind=r._seq_owner['scope_kind'],clock=copy.deepcopy(r.clock()),
                callback_exit_sequence=r._seq_exits,Ak_identity=id(r.bridge._admission)))
            return original(sample,**kwargs)
        def observe(row):
            if row['event']=='m2_handoff_wait_begin':allowed.set()
        f.observer=observe
        def update():
            f.native_boundary()
            def callback():
                callback_threads.append(threading.get_ident())
                if not allowed.wait(4):raise AssertionError('First dispatch callback barrier expired')
                f.callback()
            f.worker(callback)
        try:
            with patch.object(runtime_module.planar,'compile_trajectory',compile_observed):
                self.assertTrue(f.advance(update),r.first_failure)
        finally:allowed.set();f.observer=None;f.join()
        self.assertEqual([call['robot_id'] for call in calls],[0,1])
        self.assertEqual([s.carrier_returns for s in r.slots],[1,1])
        self.assertEqual(r.bridge._origin[0],2)
        exits=[i for i,row in enumerate(f.rows) if row['event']=='m2_callback_released' and row['clock']['post_count']==2]
        routes=[i for i,row in enumerate(f.rows) if row['event']=='m2_route_begin']
        targets=[row for row in f.rows if row['event']=='m2_carrier_target_before']
        self.assertEqual(len(exits),1);self.assertEqual(len(routes),2)
        self.assertTrue(all(index>exits[0] for index in routes))
        self.assertEqual(len(targets),2)
        self.assertTrue(all(row['clock'][0]==2 for row in targets))
        self.require_pass(f)
        self.assertEqual(r._post,3)
        self.assertEqual(r.bridge.counts['business_intervals'],1)
        self.assertEqual([s.route_completed for s in r.slots],[1,1])
        self.assertEqual([s.carrier_returns for s in r.slots],[2,2])
        self.evidence=dict(scope='ACTUAL_FIRST_DISPATCH_OUTER_CALLBACK_MAIN_COMPILER_SOURCE_CONTROLLER_AUTHORITY_SYNTHETIC_PLANT',
            first_route_compilation=calls,original_compiler_results_returned_unchanged=True,
            callback_thread=callback_threads[0],first_target_boundary=2,feedback_boundary=3,
            unchanged_first_Ak=True,first_targets=[1,1],next_feedback_and_targets=[2,2],
            callback_wait_watchdog_changed=False,physical_success=False)

    def test_actual_three_D12_delayed_callback_exit_and_release(self):
        f=self.fixture();r=f.runtime;gate=r.current_boundary_handoff
        delays={14:'LATE_CALLBACK',26:'DURABLE_EXIT',38:'RELEASE_PUBLICATION'}
        observed=[]
        for boundary in range(1,39):
            if boundary not in delays:
                self.require_pass(f);continue
            mode=delays[boundary];allowed=threading.Event();blocked=threading.Event()
            previous_release=copy.deepcopy(gate.release)
            before_finalized=r.bridge.counts['blocks_completed']
            wait_rows=[];exact_exit_prefix=[]
            def observe(row):
                name=row['event']
                if mode=='DURABLE_EXIT' and name=='sequential_legacy_exit':
                    exact_exit_prefix.append(copy.deepcopy(f.journal.snapshot_prefix()))
                    blocked.set()
                    if not allowed.wait(4):raise AssertionError('Durable exit barrier expired')
                if mode=='RELEASE_PUBLICATION' and name=='m2_callback_released':
                    # Current clock and sequence are valid; only this callback
                    # epoch is wrong. A notification alone must not admit it.
                    gate.release=copy.deepcopy(row['exit'])
                    gate.release['callback_outer_id']=f.apps-1
                    blocked.set()
                    if not allowed.wait(4):raise AssertionError('Release publication barrier expired')
                if name=='m2_handoff_wait_begin':
                    wait_rows.append(copy.deepcopy(row))
                    self.assertFalse(gate.permit)
                    self.assertEqual(r.bridge.counts['blocks_completed'],before_finalized)
                    # The prior Event and old-epoch release do not establish
                    # the current source/exit association. Wake is not proof.
                    r._camera_owner_idle.set()
                    if mode!='RELEASE_PUBLICATION':gate.release=copy.deepcopy(previous_release)
                    gate.wake();gate.wake()
                    self.assertFalse(gate.ready(r.clock()))
                    allowed.set()
            f.observer=observe
            def update():
                f.native_boundary()
                if mode=='LATE_CALLBACK':
                    self.assertTrue(r._camera_owner_idle.is_set())
                    self.assertIsNone(r._seq_owner)
                    def late():
                        blocked.set()
                        if not allowed.wait(4):raise AssertionError('Late callback barrier expired')
                        f.callback()
                    f.worker(late)
                else:f.worker(f.callback)
                self.assertTrue(blocked.wait(4))
            try:self.assertTrue(f.advance(update),r.first_failure)
            finally:allowed.set();f.observer=None;f.join()
            self.assertEqual(len(wait_rows),1)
            self.assertEqual(r.bridge.counts['blocks_completed'],before_finalized+1)
            self.assertFalse(r._waiting_main);self.assertIsNotNone(r.bridge._admission)
            self.assertTrue(gate.permit);observed.append(dict(boundary=boundary,mode=mode))
            if mode=='DURABLE_EXIT':
                self.assertEqual(gate.release['durable_prefix'],exact_exit_prefix[0])
                self.assertGreater(f.journal.snapshot_prefix()['last_sequence'],exact_exit_prefix[0]['last_sequence'])
        self.assertEqual(r._post,38);self.assertEqual(r.protocol_callbacks,38)
        self.assertEqual(r.bridge.counts['blocks_completed'],3)
        self.assertEqual(r.bridge.counts['business_intervals'],36)
        self.assertEqual(r.bridge.counts['bind_count'],2)
        self.assertEqual(r.bridge.counts['completion_count'],0)
        self.assertEqual([s.carrier_returns for s in r.slots],[37,37])
        self.assertEqual(r._seq_entries,r._seq_exits)
        events=[row['event'] for row in f.rows]
        self.assertEqual(events.count('m2_next_update_permitted'),38)
        self.assertEqual(events.count('m2_main_service_done'),38)
        for boundary in delays:
            selected=[row for row in f.rows if row.get('outer_id')==boundary]
            names=[row['event'] for row in selected]
            self.assertLess(names.index('m2_handoff_wait_end'),names.index('m2_main_service_enter'))
            self.assertLess(names.index('m2_main_service_done'),names.index('m2_next_update_permitted'))
        self.evidence=dict(scope='ACTUAL_OUTER_CALLBACK_SOURCE_CONTROL_AUTHORITY_MAIN_SYNTHETIC_PLANT',
            boundaries=38,finalized_D12=3,delays=observed,carrier_submissions=[37,37],
            stale_event_and_wrong_epoch_rechecked=True,completion_count=0,physical_success=False)

    def test_zero_physics_then_same_thread_and_repeat_service(self):
        f=self.fixture();r=f.runtime;gate=r.current_boundary_handoff
        self.assertTrue(f.advance(lambda:None));self.assertEqual(r._post,0)
        self.assertEqual(gate.wait_count,0);self.assertIsNone(r.bridge)
        self.require_pass(f)
        counts=copy.deepcopy(r.bridge.counts);claims=len(r.bridge.births)
        r.after_outer_update(f.apps);r.after_outer_update(f.apps)
        self.assertTrue(gate.finish(f.apps));self.assertTrue(gate.finish(f.apps))
        self.assertEqual(r.bridge.counts,counts);self.assertEqual(len(r.bridge.births),claims)
        self.assertTrue(f.advance(lambda:None));self.assertEqual(r._post,1)
        self.assertEqual(gate.wait_count,0)
        self.require_pass(f);self.assertEqual(r._post,2)
        self.assertEqual([s.carrier_returns for s in r.slots],[1,1])
        self.evidence=dict(zero_physics_outer=2,same_thread_no_wait=True,duplicate_main_side_effects=0)

    def test_actual_archived_old_entry_can_skip_current_block_service(self):
        archived=Path(__file__).resolve().parents[3]/'logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/runtime_at_attempt02.py'
        spec=importlib.util.spec_from_file_location('_cr12_m2_archived_entry_failure_model',archived)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        f=HandoffFixture(runtime_class=module.MultiRobotRuntime);self.addCleanup(f.close);r=f.runtime
        def old_outer(update):
            # Exact historical PLAY ordering: one actual update, then original
            # after_outer_update. Only native/data IO and scheduling are fake.
            f.apps+=1;update();r.after_outer_update(f.apps)
            if r.bridge is not None:f.business.bridge=r.bridge
        def normal():f.native_boundary();f.callback()
        for _ in range(13):old_outer(normal);self.assertIsNone(r.first_failure)
        self.assertEqual(len(r.bridge._intervals),11)
        released=threading.Event();arrived=threading.Event()
        def late_update():
            f.native_boundary()
            self.assertTrue(r._camera_owner_idle.is_set());self.assertIsNone(r._seq_owner)
            def callback():
                arrived.set()
                if not released.wait(4):raise AssertionError('Old-entry model release expired')
                f.callback()
            f.worker(callback);self.assertTrue(arrived.wait(4))
        try:
            old_outer(late_update)
            self.assertEqual(len(r.bridge._intervals),11)
            self.assertEqual(r.bridge.counts['blocks_completed'],0)
        finally:released.set();f.join()
        self.assertTrue(r.bridge.block_ready);self.assertTrue(r._waiting_main)
        submissions=[s.carrier_returns for s in r.slots]
        old_outer(normal)
        self.assertIn('before required common main-thread service',r.first_failure['message'])
        self.assertEqual(r.bridge.counts['blocks_completed'],0)
        self.assertEqual([s.carrier_returns for s in r.slots],submissions)
        self.evidence=dict(scope='SYNTHETIC_PLAUSIBLE_OLD_ENTRY_MODEL_NOT_UNIQUE_HISTORICAL_RECONSTRUCTION',
            archived_runtime=str(archived),current_dependencies=True,block_intervals=12,
            failure_boundary=15,formal_main_service_skipped=True,submissions_after_failure=0)

    def test_main_temporarily_unserviceable_then_original_same_outer_retries(self):
        f=self.fixture();r=f.runtime;self.require_pass(f)
        original_current=r._current
        # Delayed data publication is a source boundary port; do not replace
        # _idle_stamp, after_outer_update, or a service-completion predicate.
        r._current=None
        r.after_outer_update(f.apps+1)
        self.assertNotEqual(r._main_service_done_outer,f.apps+1)
        r._current=original_current
        counts=copy.deepcopy(r.bridge.counts)
        self.assertTrue(f.advance(lambda:None),r.first_failure)
        self.assertEqual(r._main_service_done_outer,f.apps)
        self.assertEqual(r.bridge.counts,counts)
        self.assertTrue(r.current_boundary_handoff.permit)

    def test_real_camera_waiting_future_frame_and_OFF_opportunities_allow_progress(self):
        f=self.fixture();r=f.runtime;r._now=lambda:f.business.wall
        self.require_pass(f);self.require_pass(f)
        x=f.business;x.start_capture((0,))
        self.assertEqual(x.team.requests[0].state,'WAITING_DATA')
        self.assertEqual(x.team.requests[1].state,'READY_OFF')
        for _ in range(12):self.require_pass(f)
        self.assertEqual(r.bridge.counts['blocks_completed'],1)
        self.assertEqual(x.team.requests[0].state,'WAITING_DATA')
        # Real retained image and OFF request, still requiring future render
        # opportunities. These are not a current-boundary deadlock predicate.
        x.frame+=1;x.source+=1
        x.stream.emit(business_q.camera_q.event(x.team.owners[0].product_path,x.frame,x.source))
        self.assertIsNotNone(x.team.accept_snapshot(0,now=x.wall))
        x.runtimes[0].source_now=x.source;x.team.request_off(0,x.wall)
        self.assertEqual(x.team.requests[0].state,'CAPTURE_CLOSING')
        for _ in range(2):self.require_pass(f)
        self.assertEqual(x.team.requests[0].state,'CAPTURE_CLOSING')
        self.assertEqual(r.bridge.counts['completion_count'],0)
        self.assertEqual([s.carrier_returns for s in r.slots],[15,15])
        self.evidence=dict(scope='REAL_CAMERA_AUTHORITY_WITH_SYNTHETIC_POSITIONED_IMAGE_PORTS',
            waiting_data_advances=12,waiting_OFF_advances=2,peer_continues=True,false_completion=0)

    def test_finalized_current_block_without_next_Ak_cannot_advance(self):
        f=self.fixture();r=f.runtime
        for _ in range(13):self.require_pass(f)
        before=[s.carrier_returns for s in r.slots]
        def disk_error(row):
            if row['event']=='m2_evidence_checkpoint':
                self.assertEqual(r.bridge.counts['blocks_completed'],1)
                self.assertIsNone(r.bridge._admission)
                self.assertFalse(r.current_boundary_handoff.permit)
                raise OSError('SYNTHETIC checkpoint sink failure before next Ak')
        f.observer=disk_error
        self.assertFalse(f.advance());f.observer=None
        self.assertEqual(r.bridge.counts['blocks_completed'],1)
        self.assertIsNone(r.bridge._admission)
        self.assertEqual([s.carrier_returns for s in r.slots],before)
        first=copy.deepcopy(r.first_failure);calls=[]
        self.assertFalse(f.advance(lambda:calls.append(True)))
        self.assertEqual(calls,[]);self.assertEqual(r.first_failure,first)
        self.assertEqual(r.bridge.counts['completion_count'],0)
        self.evidence=dict(formal_finalize_count=1,next_Ak_missing=True,post_failure_update=0,
            post_finalize_same_boundary_setters=0,first_failure_preserved=True)

    def test_partial_camera_initialization_failure_cannot_replay_service(self):
        f=self.fixture();r=f.runtime
        owner=f.business.team.owners[1]
        # The camera's native initialization is the failure port; original
        # main service and Camera lifecycle checks remain in force.
        camera=owner.camera;original=camera.initialize
        calls=[]
        def fail(*args,**kwargs):calls.append(True);raise OSError('SYNTHETIC Camera initialization IO failure')
        camera.initialize=fail
        self.assertFalse(f.advance());camera.initialize=original
        self.assertEqual(calls,[True]);self.assertIsNotNone(r.first_failure)
        self.assertTrue(f.business.team.owners[0]._initialized)
        first=copy.deepcopy(r.first_failure)
        with self.assertRaises(Exception):r.after_outer_update(f.apps)
        self.assertEqual(calls,[True]);self.assertEqual(r.first_failure,first)
        updates=[];self.assertFalse(f.advance(lambda:updates.append(True)));self.assertEqual(updates,[])
        self.assertEqual([s.carrier_returns for s in r.slots],[0,0])

    def test_wrong_robot_source_clock_fails_without_partial_dispatch(self):
        f=self.fixture();r=f.runtime;self.require_pass(f);self.require_pass(f)
        before=[s.carrier_returns for s in r.slots]
        r.slots[1].adapter.provider.clock=lambda:(r._post-1,(r._post-1)*H)
        self.assertFalse(f.advance());self.assertIsNotNone(r.first_failure)
        self.assertEqual([s.carrier_returns for s in r.slots],before)
        self.assertEqual(r.bridge.counts['business_intervals'],0)
        self.assertFalse(r.current_boundary_handoff.permit)

    def test_poisoned_actual_durable_writer_blocks_and_cannot_certify_success(self):
        f=self.fixture();r=f.runtime;self.require_pass(f)
        prefix=f.journal.snapshot_prefix();calls=[]
        def append_failure(payload):
            calls.append(len(payload));raise OSError('SYNTHETIC native file append failure')
        f.journal._append_bytes=append_failure
        advanced=[]
        self.assertFalse(f.advance(lambda:advanced.append(True)))
        self.assertEqual(advanced,[])
        failed=f.journal.snapshot_prefix()
        self.assertIsNotNone(failed['failure']);self.assertEqual(failed['last_sequence'],prefix['last_sequence'])
        self.assertEqual(failed['failure']['status'],'EVIDENCE_SEAL_INCOMPLETE')
        self.assertFalse(r.current_boundary_handoff.permit)
        self.assertFalse(r.current_boundary_handoff.active)
        self.assertEqual(len(calls),1)
        self.assertFalse(f.advance(lambda:advanced.append(True)));self.assertEqual(advanced,[])
        self.assertFalse(r._complete)
        self.assertFalse(r.summary()['probe_evidence_complete'])
        self.assertTrue(r.secondary_errors)
        # Fixture cleanup must not request fresh evidence from the poisoned
        # journal. Original business fail has already closed its authority.
        f.business.team.emit=None
        f.business.bridge.emit=None
        self.evidence=dict(actual_writer_poison=True,last_durable_sequence_preserved=True,
            next_update_calls=0,false_seal_pass=False)

    def test_supplemental_actual_outer_dual_C_and_terminal_no_next_update(self):
        """Business supplement: synthetic completion/control ports declared.

        The 38-boundary test above is the unchanged-source/control proof. This
        supplement retains the real outer gate, sequential owner, main service,
        D12 authority, Camera acquisition/custody, delivery and terminal logic.
        """
        from test_cr12_multi_robot_dispatcher import SyntheticCompletedSession
        import _cr12_multi_robot_fixture as fixed
        import _cr12_pose_control as pc
        f=self.fixture();r=f.runtime;r._now=lambda:f.business.wall
        self.require_pass(f);self.require_pass(f);x=f.business;dispatch=[]
        def declared_control(owner):
            for slot in owner.slots:
                if slot.binding is None:owner.bridge.require_idle(slot.robot,owner._post)
                else:owner.bridge.require_task_write(slot.robot,slot.binding,owner._post)
            dispatch.append(owner._post)
        r._dispatch=MethodType(declared_control,r)
        def declared_completion_boundary(owner,demo,dt,unused):
            owner._guard();owner._current=dict(clock=owner.clock())
            for slot in owner.slots:
                slot.sample=copy.deepcopy(slot.sample);slot.sample['clock']=list(owner.native_clock())
                slot.sample['carrier']['clock']=list(owner.native_clock())
                slot.source_ref=dict(event='SYNTHETIC_COMPLETION_BOUNDARY',robot_id=slot.robot,
                    physics_step=owner._post,clock=list(owner.native_clock()))
                slot.source_valid=True
                if slot.session is not None:slot.session.last_hold=dict(passed=True,clock=list(owner.native_clock()))
            owner.bridge.observe_interval(*owner.native_clock(),{s.robot:s.source_ref for s in owner.slots})
            owner._waiting_main=owner.bridge.block_ready
        r.callback=MethodType(declared_completion_boundary,r)
        def block(completed):
            def complete_on_exit(row):
                if row['event']!='m2_callback_released' or not r.bridge.block_ready:return
                for robot in completed:
                    slot=r.slots[robot];slot.adapter.arm_session=SyntheticCompletedSession(slot.sample['clock'])
                    slot.camera_off=True;slot.was_positioned=False
                    goal=pc.pose_from_wxyz(fixed.station(slot.binding.task_id)[:3],
                        [np.cos(fixed.station(slot.binding.task_id)[3]/2),0,0,np.sin(fixed.station(slot.binding.task_id)[3]/2)])
                    slot.sample['body_poses']['agv']=goal;slot.sample['carrier']['pose']=goal.copy()
                    slot.sample['carrier']['pose_xyzw']=np.r_[goal[:3,3],
                        [0,0,np.sin(fixed.station(slot.binding.task_id)[3]/2),np.cos(fixed.station(slot.binding.task_id)[3]/2)]].astype(np.float32).astype(float)
            f.observer=complete_on_exit
            target=r.bridge.counts['blocks_completed']+1
            for _ in range(12):
                result=f.advance()
                self.assertIsNone(r.first_failure,r.first_failure)
                if r._complete:self.assertFalse(result)
                else:self.assertTrue(result)
            f.observer=None
            self.assertEqual(r.bridge.counts['blocks_completed'],target)
        x.start_capture((0,1));x.data_off((0,));block((0,))
        self.assertEqual(r.bridge.counts['completion_count'],1)
        self.assertEqual(x.team.requests[1].state,'WAITING_DATA')
        x.start_capture((0,));x.data_off((0,1));block((0,1))
        self.assertEqual(r.bridge.counts['completion_count'],3)
        self.assertEqual(len(r.slots[0].session.idle_entries),1)
        x.start_capture((1,));x.data_off((1,));block((1,))
        self.assertTrue(r._complete);self.assertTrue(r.bridge.finished)
        self.assertEqual(r.bridge.counts['completion_count'],4)
        self.assertEqual(r.bridge.counts['terminal_ack_count'],1)
        self.assertEqual(r.bridge.counts['logical_rebuild_count'],1)
        self.assertEqual(len(r.artifacts),4)
        before=len(dispatch);updates=[]
        self.assertFalse(f.advance(lambda:updates.append(True)))
        self.assertEqual(updates,[]);self.assertEqual(len(dispatch),before)
        self.assertFalse(r.current_boundary_handoff.permit)
        self.evidence=dict(scope='SUPPLEMENT_ACTUAL_OUTER_MAIN_AUTHORITY_CAMERA_WITH_SYNTHETIC_COMPLETION_AND_CONTROL_PORTS',
            completion_batches=[1,2,1],finalized_D12=3,artifacts=4,terminal_ack=1,
            post_terminal_updates=0,physical_success=False)

    def test_extra_native_interval_rejected_without_counter_rollback(self):
        f=self.fixture();r=f.runtime
        self.require_pass(f);self.require_pass(f)
        counts=copy.deepcopy(r.bridge.counts);submissions=[s.carrier_returns for s in r.slots]
        def extra():f.native_boundary();f.native_boundary()
        self.assertFalse(f.advance(extra));self.assertIsNotNone(r.first_failure)
        self.assertEqual(r._pre,4);self.assertEqual(r._post,4)
        self.assertEqual([s.carrier_returns for s in r.slots],submissions)
        self.assertEqual(r.bridge.counts['completion_count'],counts['completion_count'])
        self.assertTrue(any(row['event']=='m2_outer_unadmitted_native' for row in f.rows))
        called=[];self.assertFalse(f.advance(lambda:called.append(True)))
        self.assertEqual(called,[])
        self.evidence=dict(extra_native_retained=True,post_failure_updates=0,post_failure_setters=0)

    def test_current_callback_exception_wakes_and_blocks_next_update(self):
        f=self.fixture();r=f.runtime
        self.require_pass(f);self.require_pass(f)
        before=[s.carrier_returns for s in r.slots]
        f.native.fixtures[1].fail_getter='get_dof_positions'
        allowed=threading.Event()
        def observe(row):
            if row['event']=='m2_handoff_wait_begin':allowed.set()
        f.observer=observe
        def update():
            f.native_boundary()
            def callback():
                if not allowed.wait(4):raise AssertionError('Failure callback barrier expired')
                f.callback()
            f.worker(callback)
        try:self.assertFalse(f.advance(update))
        finally:allowed.set();f.observer=None;f.join()
        self.assertIsNotNone(r.first_failure)
        self.assertEqual([s.carrier_returns for s in r.slots],before)
        calls=[];self.assertFalse(f.advance(lambda:calls.append(True)))
        self.assertEqual(calls,[])

    def test_missing_callback_timeout_and_external_stop_are_bounded(self):
        for mode in ('TIMEOUT','SUPERVISOR_STOP'):
            with self.subTest(mode=mode):
                f=self.fixture();r=f.runtime;stop=threading.Event()
                if mode=='TIMEOUT':
                    # A remaining inherited PLAY budget makes the original
                    # watchdog small; the monotonic predicate remains real.
                    import _cr12_multi_robot_profile as profile
                    r.original_play_started_at=r._now()-profile.LIMITS['playing_s']+.04
                else:
                    def observe(row):
                        if row['event']=='m2_handoff_wait_begin':stop.set()
                    f.observer=observe
                self.assertFalse(f.advance(f.native_boundary,stop=stop))
                self.assertFalse(r.current_boundary_handoff.permit)
                self.assertEqual(r.protocol_callbacks,0)
                calls=[];self.assertFalse(f.advance(lambda:calls.append(True),stop=stop))
                self.assertEqual(calls,[])
                if mode=='TIMEOUT':self.assertIsNotNone(r.first_failure)
                else:
                    self.assertEqual(r.first_failure['category'],'M2_HANDOFF_STOP_REQUESTED')
                    self.assertEqual(r.first_failure['where'],'m2_external_stop')

    def test_zero_native_return_late_native_boundary_requires_current_callback(self):
        f=self.fixture();r=f.runtime;allowed=threading.Event();injected=[]
        def observe(row):
            if row['event']=='m2_outer_return' and not injected:
                self.assertEqual(row['post_clock']['post_count'],0)
                injected.append(True);f.native_boundary()
                def callback():
                    if not allowed.wait(4):raise AssertionError('Late initial callback barrier expired')
                    f.callback()
                f.worker(callback)
            if row['event']=='m2_handoff_wait_begin':
                self.assertEqual(row['target_pre'],1)
                self.assertFalse(r.current_boundary_handoff.permit)
                allowed.set()
        f.observer=observe
        try:self.assertTrue(f.advance(lambda:None),r.first_failure)
        finally:allowed.set();f.observer=None;f.join()
        self.assertEqual(r._post,1);self.assertEqual(r.protocol_callbacks,1)
        self.assertEqual(r.current_boundary_handoff.wait_count,1)
        self.assertEqual(r.current_boundary_handoff.release['clock'],r.clock())
        self.assertEqual(r.bridge.counts['bind_count'],2)
        self.assertFalse(any(row['event']=='m2_main_service_skip' for row in f.rows))
        permit=[row for row in f.rows if row['event']=='m2_next_update_permitted']
        self.assertEqual(len(permit),1);self.assertEqual(permit[0]['reason'],'CURRENT_BOUNDARY_SERVICED')
        self.evidence=dict(returned_native=0,observed_late_native=1,required_callback=1,
            skipped_real_source=False,bindings_after_actual_main=2,physical_success=False)

    def test_failure_wakeup_waits_owner_release_or_skips_unsafe_camera_close(self):
        evidence=[]
        for mode in ('RELEASED','DEADLINE'):
            with self.subTest(mode=mode):
                f=self.fixture();r=f.runtime;self.require_pass(f)
                # Fail an actual original getter, then hold its real owner at
                # durable-exit return. Failure notification is already visible.
                f.native.fixtures[1].fail_getter='get_dof_positions'
                allowed=threading.Event();blocked=threading.Event();release_calls=[];first=[]
                team=r.camera_team;original_release=team.release
                def checked_release():
                    self.assertIsNone(r._seq_owner);self.assertFalse(r._seq_lock.locked())
                    self.assertFalse(r._legacy_busy);release_calls.append(True)
                    return original_release()
                team.release=checked_release
                def observe(row):
                    if row['event']=='sequential_legacy_exit':
                        self.assertIsNotNone(r.first_failure);first.append(copy.deepcopy(r.first_failure))
                        blocked.set()
                        if not allowed.wait(4):raise AssertionError('Failure owner barrier expired')
                    if row['event']=='m2_closeout_owner_wait_begin':
                        self.assertIsNotNone(r._seq_owner);self.assertEqual(release_calls,[])
                        if mode=='RELEASED':allowed.set()
                f.observer=observe
                def update():
                    f.native_boundary();f.worker(f.callback)
                    self.assertTrue(blocked.wait(4))
                    if mode=='DEADLINE':
                        import _cr12_multi_robot_profile as profile
                        r.original_play_started_at=r._now()-profile.LIMITS['playing_s']+.025
                try:
                    self.assertFalse(f.advance(update))
                    deadline=r.current_boundary_handoff.deadline
                    self.assertEqual(r.first_failure,first[0])
                    result=r.close_camera()
                    self.assertEqual(r.current_boundary_handoff.deadline,deadline)
                    if mode=='RELEASED':
                        self.assertTrue(r.current_boundary_handoff.closeout_owner_released)
                        self.assertEqual(release_calls,[True])
                    else:
                        self.assertFalse(r.current_boundary_handoff.closeout_owner_released)
                        self.assertEqual(result['status'],'NOT_EXECUTED_OWNER_NOT_RELEASED')
                        self.assertEqual(release_calls,[])
                    ends=[row for row in f.rows if row['event']=='m2_closeout_owner_wait_end']
                    self.assertEqual(ends[-1]['outcome'],mode)
                    updates=[];self.assertFalse(f.advance(lambda:updates.append(True)))
                    self.assertEqual(updates,[])
                    evidence.append(dict(outcome=mode,camera_release_calls=len(release_calls),
                        first_failure_preserved=True,same_deadline_reused=True))
                finally:
                    allowed.set();f.observer=None;f.join();team.release=original_release
        self.evidence=dict(scope='REAL_FAILURE_OWNER_EXIT_AND_CAMERA_RELEASE_WITH_SYNTHETIC_GETTER_FAILURE',cases=evidence)

"""Production callbacks plus injected SYNTHETIC Camera; no Kit/native/render.

Only the unexecuted prefix and pre-positioning monitor history are seeded in
this Q fixture. Production runtime/session never import or receive a seed API.
"""
from __future__ import annotations
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import queue
import tempfile
import threading
import unittest
from unittest.mock import patch
import numpy as np

import test_cr12_arm_positioning_runtime as old_q
from test_cr12_arm_positioning_adapter import adapter_fixture, context
from test_cr12_camera_capture import runtime_fixture, event
import _cr12_hold_camera_profile as profile
from _cr12_hold_camera_runtime import HoldCameraRuntime
from _cr12_camera_capture import OwnedCameraCapture
from _cr12_camera_mount import resolve_virtual_mount
from _cr12_mobile_base import DEFAULT_URDF
from _cr12_acceleration_diagnostic_contract import AccelerationAccumulator
import _cr12_pose_control as pc


class HoldFixture(old_q.IntegratedFixture):
    def __init__(self, output):
        # Select the real new adapter constructor within the existing short Q.
        with patch.object(old_q,'adapter_fixture',side_effect=lambda:adapter_fixture(profile=profile.CANDIDATE)):
            super().__init__()
        r=self.runtime
        r.__class__=HoldCameraRuntime  # Q construction only; all existing closures retain this object.
        r._initialize_camera_state(output,now=lambda:10.)
        r.contract=r.arm_profile=profile;r.sample_limit=profile.SOURCE_LIMIT
        r._acceleration_accumulator=AccelerationAccumulator('SYNTHETIC_ONLY',profile=profile.CANDIDATE)
        r._seq_lock=threading.Lock();r._legacy_busy=False;r.sim_view=self.f.sim
        self.camera=runtime_fixture()
        self.camera.pixels=np.zeros((480,640,4),dtype=np.uint8)
        r.camera_config=resolve_virtual_mount(DEFAULT_URDF)
        r.camera_capture=OwnedCameraCapture.prepare('/World/CR12/link_6/SingleViewCamera',
            r.camera_config.resolution,r._receive_context,runtime=self.camera,
            integration_mode=True,max_requests=1,mobile_single_request=True,
            track_global_render_opportunities=True)
        r.camera_prepared_at=10.
        r.camera_graphics_reader=lambda sample,stamp:dict(
            pose={'pass':True,'evidence':'SYNTHETIC_INDEPENDENT_CAMERA_API_VALUE',
                  'lineage':'ENGINE_PUBLISHED_USD','expected_composition_is_actual':False},
            local_mount={'pass':True,'evidence':'SYNTHETIC_MOUNT_READ'},
            optics={'evidence':'SYNTHETIC_OPTICS_READ'},device={'evidence':'SYNTHETIC_DEVICE'})

    def initialize_before_c0(self):
        r=self.runtime
        old_q.ArmPositioningRuntimeTests.filler_clock(self,1024)
        r._seq_owner=None
        r.after_outer_update(1)
        assert r.camera_initialized and r.camera_failure is None
        old_q.ArmPositioningRuntimeTests.filler_clock(self,1025)
        r._seq_owner=copy.deepcopy(context(self.f)['owner'])

    def position(self,n=600):
        self.initialize_before_c0();self.c0();r=self.runtime;session=r.backend.arm_session
        old_q.ArmPositioningRuntimeTests.fast_forward(self,n)
        self.f.fx.q=np.radians(old_q.planar.GOAL_Q_DEG)
        session.monitor.stable_count=120;session.monitor.stable_start=(n-120)*old_q.planar.H
        request=r.capture_request
        request.step=n-1;request.controlled_time_s=(n-1)*pc.DT
        request.simulation_time=(session.c0+n-1)*old_q.planar.H
        self.advance()
        self.runtime._seq_owner=None

    def outer(self,n):
        self.runtime._seq_owner=None
        self.runtime.after_outer_update(n)


class HoldCameraRuntimeTests(unittest.TestCase):
    def test_same_controller_position_hold_fresh_data_off_and_final_feedback_save(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_hold_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position()
            session=r.backend.arm_session;controller=session.controller
            self.assertTrue(session.historical_positioned);self.assertEqual(session.positioned_at,600)
            self.assertEqual(r.arm_phase,'HOLD_CAPTURE');self.assertEqual(controller.generation,601)
            self.assertEqual(r.capture_request.state,'CAPTURE_STARTING')
            self.assertNotIn('seal',r.trace);self.assertNotIn('stop',r.trace)
            f.outer(2)
            self.assertIsNone(r.camera_failure,r.camera_failure)
            self.assertEqual(r.capture_request.state,'WAITING_DATA')
            f.camera.stream.emit(event(frame=102,source_time=Fraction(51,10)))
            self.assertEqual(controller.generation,601)  # Frame event never commands joints.
            f.camera.source_now=Fraction(52,10)
            f.outer(3)
            self.assertIsNone(r.camera_failure,r.camera_failure)
            self.assertTrue(r.capture_request.acquired);self.assertTrue(r.camera_business_off)
            retained=r.capture_request.peek_custody();pixel_sha=hashlib.sha256(retained['rgba'].tobytes()).hexdigest()
            f.camera.pixels[:]=255
            self.assertEqual(hashlib.sha256(retained['rgba'].tobytes()).hexdigest(),pixel_sha)
            for index in range(1,31):
                f.advance()
                f.camera.stream.emit(event('/ExistingViewport',1000+index,Fraction(52,10)))
                f.outer(3+index)
                if index<30:self.assertFalse(r.capture_request.off_confirmed)
            self.assertIsNone(r.camera_failure,r.camera_failure)
            self.assertTrue(r.capture_request.off_confirmed)
            self.assertEqual(r.camera_last_off['opportunity_count'],30)
            self.assertEqual(r.arm_phase,'FINAL_FEEDBACK')
            self.assertIs(r.backend.arm_session.controller,controller)
            generation=controller.generation;calls=r.backend.arm_counts['position']['attempted']
            f.advance()
            self.assertEqual(r.arm_phase,'CAPTURE_COMPLETE')
            self.assertTrue(r.camera_final_done);self.assertIsNone(session.pending)
            self.assertEqual(controller.generation,generation)
            self.assertEqual(r.backend.arm_counts['position']['attempted'],calls)
            self.assertEqual(r.trace[-2:],['stop','seal'])
            f.outer(34)
            r.close_camera()
            self.assertIsNone(r.camera_failure,r.camera_failure)
            self.assertTrue(r.capture_summary()['local_capture_complete'])
            self.assertIsNotNone(r.camera_release)
            path=Path(folder)/'capture/rgba.png';metadata=Path(folder)/'capture/metadata.json'
            self.assertTrue(path.exists());saved=json.loads(metadata.read_text('utf-8'))
            self.assertEqual(saved['pixel_sha256'],pixel_sha)
            self.assertIsNone(saved['host_receipt']);self.assertEqual(saved['host_C_R'],0)
            self.assertEqual(saved['physical_stop'],'STOP_UNCONFIRMED')
            self.assertEqual(r.camera_capture.summary()['request_count'],1)

    def test_graphical_failure_requests_off_and_preserves_positioned_history(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_hold_fail_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position(777)
            r.camera_graphics_reader=lambda sample,stamp:dict(pose={'pass':False},local_mount={'pass':True})
            f.outer(2)
            self.assertEqual(r.camera_failure['category'],'GRAPHICS_MISMATCH')
            self.assertIsNone(r.camera_on);self.assertTrue(r.camera_business_off)
            self.assertTrue(r.backend.arm_session.historical_positioned)
            self.assertEqual(r.arm_phase,'HOLD_OFF')
            self.assertFalse(r.camera_source_failed)
            # A real legal-boundary mismatch is sticky, not a request to wait
            # until another graphical query happens to pass.
            r.camera_graphics_reader=lambda *args:self.fail('real mismatch was retried')
            f.outer(3)
            self.assertIsNone(r.camera_on)
            self.assertEqual(r.camera_failure['category'],'GRAPHICS_MISMATCH')
            previous=r.backend.arm_session.controller.generation
            f.advance()
            self.assertEqual(r.backend.arm_session.controller.generation,previous+1)
            r.close_camera()
            self.assertIsNotNone(r.camera_release)


class HoldCameraServiceRegressionTests(unittest.TestCase):
    @staticmethod
    def owner_thread_fixture(f,*,publish_current):
        """Real existing owner protocol; its prior prefix/next source are synthetic."""
        r=f.runtime
        r._seq_owner=None;r._legacy_busy=False;r._seq_control_owner=None
        r._seq_stop_delivery_lock=threading.Lock();r._lock=threading.RLock()
        r._seq_events=queue.SimpleQueue();r._seq_stop=threading.Event()
        r._seq_cleanup_rejections=[];r._seq_rejections=[];r._seq_exit_errors=[]
        r._seq_flushing=False;r._seq_entries=r._seq_exits=r._seq_last_exit=1
        r._seq_migrations=0;r._seq_previous_thread=r._seq_previous_native_thread=None
        r._seq_stop_reasons=[];r._seq_stop_queued_ns=r._seq_stop_issued_ns=None
        r._seq_stop_sent=r._seq_stop_returned=False
        r._seq_actual_request_stop=lambda reason:r.trace.append('unexpected_stop')
        r._target_closed=False;r._armed=True;r._stopped=False
        r.legacy_callbacks=r.drain_legacy_callbacks=0
        r.identity=dict(stage='SYNTHETIC_ARM_STAGE',stage_id=1,scene='/SYNTHETIC',generation=1)
        r._identity_check=lambda:dict(r.identity,playing=True)
        r.native=f.f.carrier;r._seq_last_view=r._view_ids();r._current=None
        entered,release=threading.Event(),threading.Event()
        def dispatch():
            entered.set()
            if not release.wait(3):raise AssertionError('SYNTHETIC owner was not released')
            if publish_current:
                # Copy the pre-existing next-source fixture after its declared
                # completion. Main never reads another native source or edits it.
                r._previous_valid=copy.deepcopy(r.sample)
                r._previous_valid['clock']=[r.clock()['post_count'],r.clock()['completed_time_s']]
        worker=threading.Thread(target=lambda:r.run_legacy(None,old_q.planar.H,dispatch))
        worker.start()
        if not entered.wait(3):raise AssertionError('SYNTHETIC owner did not enter')
        return worker,release

    def test_existing_owner_release_publishes_current_source_then_initializes_same_outer(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_owner_init_') as folder:
            f=HoldFixture(folder);r=f.runtime
            self.assertEqual(r.clock()['post_count']-r._previous_valid['clock'][0],1)
            worker,release=self.owner_thread_fixture(f,publish_current=True)
            calls=len(f.f.art.calls);commands=copy.deepcopy(r.backend.arm_counts)
            original_wait=r._camera_owner_idle.wait
            def release_and_wait(timeout):
                self.assertIsNotNone(r._seq_owner);self.assertIsNone(r._idle_stamp())
                release.set();return original_wait(timeout)
            try:
                with patch.object(r._camera_owner_idle,'wait',side_effect=release_and_wait):
                    r.after_outer_update(1)
            finally:
                release.set();worker.join(3)
            self.assertFalse(worker.is_alive());self.assertIsNone(r.first_failure)
            self.assertTrue(r.camera_initialized);self.assertIsNotNone(r._idle_stamp())
            self.assertEqual(r.camera_owner_wait_count,1)
            self.assertEqual(r.camera_capture.summary()['lifecycle']['initialize_calls'],1)
            self.assertEqual((len(f.f.art.calls),r.backend.arm_counts),(calls,commands))
            events=[row['event'] for row in r.rows]
            self.assertLess(events.index('sequential_legacy_exit'),events.index('hold_camera_initialized_off'))
            self.assertEqual((r._seq_entries,r._seq_exits),(2,2))
            self.assertNotIn('seal',r.trace);self.assertIsNone(r.camera_on)
            r.close_camera()

    def test_owner_wait_timeout_never_queries_or_mutates_source_commands_or_active_phase(self):
        for positioned in (False,True):
            with self.subTest(positioned=positioned), tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_owner_busy_') as folder:
                f=HoldFixture(folder);r=f.runtime
                if positioned:
                    f.position()
                    # The pending original callback owns the NEXT completion;
                    # the preceding source still belongs to the positioned tick.
                    old_q.ArmPositioningRuntimeTests.filler_clock(f,r.clock()['post_count']+1)
                worker,release=self.owner_thread_fixture(f,publish_current=False)
                source=copy.deepcopy(r._previous_valid['clock']);commands=copy.deepcopy(r.backend.arm_counts)
                calls=len(f.f.art.calls);phase=r.arm_phase
                # Expired capture budget while an existing transaction is still
                # owned must not mutate its phase/FSM from this main thread.
                if positioned:r._now=lambda:70.001
                try:
                    with patch.object(r._camera_owner_idle,'wait',return_value=False), \
                            patch.object(r,'_read_graphics',side_effect=AssertionError('busy graphics query')), \
                            patch.object(r,'_request_off_main',side_effect=AssertionError('busy OFF mutation')), \
                            patch.object(r,'_begin_final',side_effect=AssertionError('busy FINAL mutation')):
                        r.after_outer_update(2 if positioned else 1)
                    self.assertIsNotNone(r._seq_owner);self.assertIsNone(r._idle_stamp())
                    self.assertEqual(r._previous_valid['clock'],source)
                    self.assertEqual((len(f.f.art.calls),r.backend.arm_counts),(calls,commands))
                    self.assertEqual(r.arm_phase,phase);self.assertIsNone(r.camera_on)
                    self.assertEqual(r.camera_graphics_queries,0)
                    self.assertIsNone(r.camera_final_requested_at);self.assertFalse(r.camera_business_off)
                    self.assertNotIn('seal',r.trace);self.assertIsNone(r.first_failure)
                    if not positioned:self.assertFalse(r.camera_initialized)
                finally:
                    release.set();worker.join(3)
                self.assertFalse(worker.is_alive());self.assertIsNone(r.first_failure)
                r.close_camera()

    def test_final_actual_hold_loss_revokes_capture_without_request_tick_or_new_command(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_final_hold_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position();f.outer(2)
            f.camera.stream.emit(event(frame=102,source_time=Fraction(51,10)))
            f.camera.source_now=Fraction(52,10);f.outer(3)
            for index in range(1,31):
                f.advance()
                f.camera.stream.emit(event('/ExistingViewport',1000+index,Fraction(52,10)))
                f.outer(3+index)
            self.assertEqual(r.arm_phase,'FINAL_FEEDBACK')
            self.assertTrue(r.capture_request.off_confirmed)
            self.assertTrue(r.capture_request.acquired)
            session=r.backend.arm_session;generation=session.controller.generation
            calls=r.backend.arm_counts['position']['attempted'];step=r.capture_request.step
            # Analytical fake native plant propagates this joint velocity to
            # every link COM twist; original source consistency stays active.
            # It is below the .25 control guard and above the .01 hold limit.
            f.f.fx.dq=np.full(6,.011)
            with patch.object(r.capture_request,'observe_tick',
                              side_effect=AssertionError('FINAL_FEEDBACK cannot tick the request')):
                f.advance()
            self.assertTrue(r.camera_final_done)
            self.assertFalse(r.camera_last_hold['passed'])
            self.assertEqual(r.camera_failure['category'],'CAPTURE_HOLD_LOST')
            self.assertEqual(r.capture_request.failure['category'],'CAPTURE_HOLD_LOST')
            self.assertFalse(r.camera_source_failed)
            self.assertTrue(session.historical_positioned);self.assertIsNone(session.pending)
            self.assertEqual(session.controller.generation,generation)
            self.assertEqual(r.backend.arm_counts['position']['attempted'],calls)
            self.assertEqual(r.capture_request.step,step)
            self.assertFalse(r.capture_summary()['local_capture_complete'])
            r.close_camera()
            saved=json.loads((Path(folder)/'capture/metadata.json').read_text('utf-8'))
            self.assertFalse(saved['qualified'])
            self.assertTrue(r.capture_request.acquired)
            self.assertIsNotNone(r.camera_release)

    def test_cross_clock_graphics_exception_is_uncertain_without_on_or_sticky_mismatch(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_clock_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position()
            original_reader=r.camera_graphics_reader
            stamp=r._idle_stamp()
            changed=copy.deepcopy(stamp);changed['post_count']+=1
            def uncertain(*args):raise ValueError('SYNTHETIC pose changed during query')
            r.camera_graphics_reader=uncertain
            with patch.object(r,'_idle_stamp',side_effect=[stamp,changed]):
                f.outer(2)
            self.assertIsNone(r.camera_failure)
            self.assertIsNone(r.camera_on)
            self.assertEqual(r.camera_capture.summary()['lifecycle']['begin_calls'],0)
            row=next(row for row in r.rows if row['event']=='hold_camera_graphics')
            self.assertFalse(row['evidence']['boundary_current'])
            self.assertIn('changed during query',row['evidence']['read_error']['message'])
            r.camera_graphics_reader=original_reader
            f.outer(3)
            self.assertIsNotNone(r.camera_on)
            self.assertIsNone(r.camera_failure)
            r.close_camera()

    def test_graphics_query_crossing_capture_wall_limit_never_turns_camera_on(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_capture_wall_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position()
            wall=[10.];r._now=lambda:wall[0]
            original_reader=r.camera_graphics_reader
            def slow_graphics(*args):
                result=original_reader(*args);wall[0]=70.001;return result
            r.camera_graphics_reader=slow_graphics
            f.outer(2)
            self.assertEqual(r.camera_capture.summary()['lifecycle']['begin_calls'],0)
            self.assertFalse(r.camera_begin_attempted)
            self.assertIsNone(r.camera_on)
            self.assertTrue(r.camera_business_off)
            self.assertEqual(r.camera_failure['category'],'CAPTURE_TIMEOUT')
            self.assertFalse(r.camera_source_failed)
            r.close_camera()

    def test_acquired_custody_is_saved_even_when_final_off_readback_raises(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_save_failure_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position();f.outer(2)
            f.camera.stream.emit(event(frame=102,source_time=Fraction(51,10)))
            f.camera.source_now=Fraction(52,10);f.outer(3)
            self.assertTrue(r.capture_request.acquired)
            expected=hashlib.sha256(r.capture_request.peek_custody()['rgba'].tobytes()).hexdigest()
            with patch.object(r.camera_capture,'observe_close_at_outer',
                              side_effect=RuntimeError('SYNTHETIC OFF readback unavailable')):
                r.close_camera()
            self.assertTrue((Path(folder)/'capture/rgba.png').exists())
            saved=json.loads((Path(folder)/'capture/metadata.json').read_text('utf-8'))
            self.assertEqual(saved['pixel_sha256'],expected)
            self.assertFalse(saved['qualified'])
            self.assertTrue(r.capture_request.acquired)
            self.assertFalse(r.capture_request.off_confirmed)
            self.assertIsNotNone(r.camera_artifact)
            self.assertIsNotNone(r.camera_release)
            self.assertIn('OFF readback unavailable',r.camera_failure['message'])

    def test_sticky_off_source_error_precedes_later_timeout_and_preserves_data(self):
        with tempfile.TemporaryDirectory(prefix='SYNTHETIC_cr12_off_source_') as folder:
            f=HoldFixture(folder);r=f.runtime;f.position();f.outer(2)
            f.camera.stream.emit(event(frame=102,source_time=Fraction(51,10)))
            f.camera.source_now=Fraction(52,10);f.outer(3)
            f.camera.stream.emit(event(frame=103,source_time=Fraction(53,10)))
            f.outer(4)
            self.assertIsNotNone(r.camera_failure)
            self.assertEqual(r.camera_failure['category'],'camera_output_after_off')
            self.assertEqual(r.capture_request.failure['category'],'camera_output_after_off')
            self.assertTrue(r.capture_request.acquired)
            self.assertFalse(r.capture_request.off_confirmed)
            # Later elapsed failure cannot replace the earlier native-shaped
            # product/source error, even though both remain in the evidence.
            r._now=lambda:40.001
            f.outer(5)
            self.assertEqual(r.camera_failure['category'],'camera_output_after_off')
            self.assertEqual(r.capture_request.failure['category'],'camera_output_after_off')
            r.close_camera()
            self.assertIsNotNone(r.camera_artifact)


if __name__=='__main__':unittest.main()

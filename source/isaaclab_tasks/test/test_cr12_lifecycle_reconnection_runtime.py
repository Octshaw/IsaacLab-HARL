"""Short SYNTHETIC physics and Camera doubles through the real new constructor."""
import copy
import unittest
from unittest.mock import patch
import numpy as np

import test_cr12_task_station_planar_runtime as planar_q
from test_cr12_camera_capture import runtime_fixture
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_lifecycle_reconnection_runtime import LifecycleReconnectionRuntime,completion_endpoint
from _cr12_camera_capture import OwnedCameraCapture
from _cr12_camera_mount import resolve_virtual_mount
from _cr12_mobile_base import DEFAULT_URDF
import _cr12_lifecycle_reconnection_profile as profile
import _cr12_acceleration_diagnostic_contract as acceleration


class LifecycleFixture(planar_q.Fixture):
    def __init__(self):
        def factory(**kwargs):
            kwargs.update(candidate_contract=profile,output_dir=self.temp.name,
                predicted_geometry_check=lambda *args:dict(status='PASS',evidence='SYNTHETIC_CPU_GEOMETRY'))
            return LifecycleReconnectionRuntime(**kwargs)
        with patch.object(planar_q,'TaskStationPlanarRuntime',side_effect=factory):
            super().__init__()
        r=self.runtime
        self.camera=runtime_fixture()
        self.camera.pixels=np.zeros((480,640,4),dtype=np.uint8)
        r.camera_config=resolve_virtual_mount(DEFAULT_URDF)
        r.camera_capture=OwnedCameraCapture.prepare('/World/CR12/link_6/SingleViewCamera',
            r.camera_config.resolution,r._receive_context,runtime=self.camera,
            integration_mode=True,max_requests=1,mobile_single_request=True,
            track_global_render_opportunities=True,completion_evidence_guard_enabled=True)
        r.camera_prepared_at=r._now()
        r.original_play_started_at=r._now()  # Declared SYNTHETIC original-loop wall origin.

    def backend(self,runtime):
        def adapter(*a,**kw):return ArmPositioningNumpyAdapter(*a,candidate_profile=profile.CANDIDATE,**kw)
        with patch.object(planar_q.previous.legacy,'MountedNumpyAdapter',side_effect=adapter):
            return planar_q.previous.legacy.Fixture.backend(self,runtime)

    def outer(self,n):self.runtime.after_outer_update(n)


class LifecycleRuntimeTests(unittest.TestCase):
    def fixture(self):
        f=LifecycleFixture();self.addCleanup(f.close);return f

    def test_real_constructor_c1_claim_before_first_write_and_two_blocks_one_request(self):
        f=self.fixture();r=f.runtime
        f.step();f.outer(1)
        self.assertIsNone(r.first_failure,r.first_failure)
        self.assertIsNotNone(r.lifecycle_bridge,r.camera_failure)
        self.assertEqual(r.capture_request.state,'READY_OFF')
        request=r.capture_request;binding=r.lifecycle_bridge.binding
        for step in range(2,27):
            f.step();f.outer(step)
            self.assertIsNone(r.first_failure,r.first_failure)
        self.assertIs(r.capture_request,request);self.assertIs(r.lifecycle_bridge.binding,binding)
        self.assertEqual(r.capture_request.state,'READY_OFF')
        rows=f.rows;events=[row['event'] for row in rows]
        self.assertLess(events.index('lifecycle_runtime_claim_service'),events.index('task_station_planar_target_before'))
        self.assertEqual(len([row for row in rows if row['event']=='lifecycle_runtime_request_bound']),1)
        self.assertEqual(len(r.lifecycle_bridge.summary()['blocks']),2)
        r.lifecycle_bridge.fail(RuntimeError('SYNTHETIC finite CPU fixture ended with real partial admission'))

    def test_outer_crossing_c1_refuses_first_carrier_write_without_claim(self):
        f=self.fixture();r=f.runtime
        f.step();f.step()
        self.assertIsNotNone(r.first_failure)
        self.assertIsNone(r.lifecycle_bridge)
        self.assertFalse(any(x['event']=='task_station_planar_target_before' for x in f.rows))

    def test_outer_overrun_block_is_not_backfilled(self):
        f=self.fixture();r=f.runtime;f.step();f.outer(1)
        for _ in range(13):f.step()
        self.assertTrue(r.lifecycle_bridge.block_ready)
        before=len([x for x in f.rows if x['event']=='task_station_planar_target_before'])
        f.step()
        self.assertIsNotNone(r.first_failure)
        self.assertEqual(r.lifecycle_unauthorized[0]['step'],15)
        self.assertEqual(len([x for x in f.rows if x['event']=='task_station_planar_target_before']),before)
        self.assertEqual(r.lifecycle_bridge.summary()['blocks'],[])
        r.lifecycle_bridge.fail(RuntimeError('SYNTHETIC overrun is poisoned'))

    def test_completion_endpoint_four_cases_and_all_residues(self):
        for W,p,expected in ((24,False,24),(24,True,36),(25,False,36),(25,True,36)):
            with self.subTest(W=W,p=p):self.assertEqual(completion_endpoint(W,p),expected)
        for W in range(1023,2824):
            for pending in (False,True):
                end=completion_endpoint(W,pending)
                self.assertEqual(end%12,0)
                self.assertTrue(int(pending)<=end-W<=11+int(pending))
                self.assertLessEqual(end,2832)

    def test_profile_tail_domain_and_old_limit_are_separate(self):
        context=dict(execution_phase='COMPLETION_BLOCK_HOLD',positioned_at=960,
            hold_off_started_at=1560,final_feedback_command_id=None,
            completion_hold_started_at=1800,completion_feedback_command_id=1809)
        for n in range(1801,1810):
            self.assertEqual(acceleration.phase_for_row(1023+n,profile.CANDIDATE,phase_context=context),
                'COMPLETION_BLOCK_HOLD')
        with self.assertRaises(ValueError):acceleration.phase_for_row(2833,profile.CANDIDATE,phase_context=context)
        with self.assertRaises(ValueError):acceleration.phase_for_row(2825,acceleration.HOLD_PROFILE,phase_context=context)
        bad=dict(context,completion_feedback_command_id=1810)
        with self.assertRaises(ValueError):acceleration.phase_for_row(2824,profile.CANDIDATE,phase_context=bad)

    def test_real_session_tail_includes_last_actual_and_closes_next_write(self):
        from test_cr12_arm_positioning_session import session_fixture,context
        from _cr12_arm_positioning_session import controller_state,ArmPositioningError
        from _cr12_native_time import NATIVE_DT
        f,s,session,kw=session_fixture(goal_state=True,profile=profile.CANDIDATE)
        # Explicit SYNTHETIC prehistory, not a replay or a physics claim.
        session.commits=session.feedback_count=session.proposals=1800
        session.controller.generation=1800
        session.controller._previous=np.asarray(s['q'],np.float32)
        session.expected_controller=controller_state(session.controller)
        session.historical_positioned=session.positioned=True
        session.positioned_at=960;session.hold_off_started_at=1560;session.phase='HOLD_OFF'
        f.fx.tick=session.c0+1800;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
        command=session.prepare(s,context=context(f),source_ref=kw['source_ref']);p=command['proposal']
        session.committed(command,s,context(f),p.q,p.dq)
        controller=session.controller
        session.request_completion_block_hold(1809)
        for n in range(1801,1810):
            f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
            actual=session.observe(s,context=context(f),source_ref=kw['source_ref'])
            self.assertTrue(actual['hold']['passed']);self.assertEqual(actual['command_id'],n)
            if n<1809:
                command=session.prepare(s,context=context(f),source_ref=kw['source_ref']);p=command['proposal']
                session.committed(command,s,context(f),p.q,p.dq)
        self.assertIs(session.controller,controller);self.assertEqual(controller.generation,1809)
        self.assertIsNone(session.pending);self.assertEqual(session.phase,'STOPPED')
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=context(f),source_ref=kw['source_ref'])


if __name__=='__main__':unittest.main()

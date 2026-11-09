"""Actual M2 main service with explicit synthetic physical/Camera IO ports.

The first two source callbacks use the real native-shaped entry fixture. Later
physical completion states are declared test inputs: these tests verify main
dispatch, the real shared authority/Camera transaction, and persistence, not
arrival dynamics or a successful physical rollout.
"""
from __future__ import annotations
import copy
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace,MethodType
import tempfile
import threading
import unittest
from unittest.mock import patch
import numpy as np
import test_cr12_multi_robot_bridge as business_q
from test_cr12_multi_robot_source_dispatch import RuntimeFixture
import _cr12_multi_robot_runtime as runtime_module
from _cr12_multi_robot_runtime import MultiRobotRuntime,make_source_class
import _cr12_multi_robot_fixture as fixed
import _cr12_multi_robot_profile as profile
from _cr12_compact_evidence import TrackedDurableJournal
import _cr12_camera_mount as mount
import _cr12_pose_control as pc


class SyntheticCompletedSession:
    """Explicit completion-boundary input; not a numerical controller double."""
    def __init__(self,clock):
        self.phase='STOPPED';self.pending=None;self.command=None;self.feedback_count=121
        self.task_start_command_id=0;self.completion_feedback_command_id=121
        self.hold_failure=None;self.last_hold=dict(passed=True,clock=list(clock))
        self.idle_entries=[];self.controller=SimpleNamespace(generation=121)
        self.goal=np.eye(4)
    def complete_request(self):
        if self.phase!='STOPPED' or self.pending is not None:raise AssertionError('Synthetic completion input malformed')
        self.phase='REQUEST_COMPLETE'
    def enter_idle(self,sample,*,context,source_ref,retirement_record):
        if self.phase!='REQUEST_COMPLETE' or self.pending is not None:raise AssertionError('Synthetic idle transition malformed')
        if context['owner'].get('scope_kind')!='SAME_BOUNDARY_HANDOFF':raise AssertionError('Actual main owner missing')
        self.idle_entries.append(dict(context=copy.deepcopy(context),source_ref=copy.deepcopy(source_ref),
            retirement_record=copy.deepcopy(retirement_record)))
        self.phase='IDLE_MAINTENANCE'
    def summary(self):return dict(evidence='SYNTHETIC_PHYSICAL_COMPLETION_INPUT',phase=self.phase,pending=self.pending)


class LightRuntime:
    """Normal runtime constructor; no source/physics initialization is claimed."""
    def __init__(self):
        self.temp=tempfile.TemporaryDirectory();self.rows=[];self.stops=[]
        self.journal=TrackedDurableJournal(Path(self.temp.name)/'trace.jsonl',identity={'scope':'SYNTHETIC_MAIN_PORTS'})
        identity=dict(stage='SYNTHETIC_STAGE',stage_id=7,scene='/World/physicsScene',generation=1)
        def emit(row):self.rows.append(copy.deepcopy(row));self.journal.write(row)
        self.r=MultiRobotRuntime(execution_case=profile.CASE,run_role=profile.CASE,output_dir=self.temp.name,
            evidence_prefix=self.journal.snapshot_prefix,stop_intent=lambda *a,**kw:None,lifecycle_mark=lambda *a,**kw:None,
            journal=emit,request_stop=self.stops.append,identity=identity,native_error_check=lambda:None,
            view_ready=lambda *a:{'scope':'SYNTHETIC_VIEW'},identity_check=lambda:dict(identity,playing=True),
            endpoint_state_check=lambda **kw:{'scope':'SYNTHETIC_ENDPOINT'},expected_phase='OUTSIDE_STEP')
    def close(self):self.journal.close();self.temp.cleanup()


class MultiRobotDispatcherTests(unittest.TestCase):
    def test_summary_projects_actual_bridge_count_to_original_entry_consumer(self):
        from run_cr12_carrier_transfer import project_lifecycle_business_transitions
        f=LightRuntime();self.addCleanup(f.close);r=f.r
        result=dict(runtime=r.summary())
        project_lifecycle_business_transitions(result,profile)
        self.assertEqual(result['business_transitions'],0)
        x=business_q.TeamFixture();self.addCleanup(x.close)
        x.begin();x.intervals();x.finish()
        r.bridge=x.bridge
        first=dict(category='SYNTHETIC_PRESERVED_FAILURE',message='original callback failure')
        r.first_failure=copy.deepcopy(first)
        result=dict(runtime=r.summary())
        self.assertEqual(result['runtime']['multi_robot']['business']['counts']['blocks_completed'],1)
        self.assertNotIn('blocks_completed',result['runtime']['multi_robot']['business'])
        project_lifecycle_business_transitions(result,profile)
        self.assertEqual(result['business_transitions'],1)
        self.assertEqual(result['runtime']['first_failure'],first)
        self.assertFalse(result['runtime']['probe_evidence_complete'])
        self.evidence=dict(actual_shared_entry_projection=True,actual_bridge_finalization=True,
            completed_d12_blocks=1,physical_native_operations=0,apps_created=0,
            first_failure_preserved=True,missing_bridge_projects_zero=True)

    def test_actual_main_async_C_delivery_reclaim_idle_and_one_terminal(self):
        f=RuntimeFixture()
        try:
            r=f.runtime;r._now=lambda:0.
            self.assertIsNone(f.step(),r.first_failure);f.bind();self.assertIsNone(f.step(),r.first_failure)
            # First route compilation now belongs to the real current-boundary
            # main service. This isolated service test must consume it before
            # supplying its explicitly synthetic later completion boundaries.
            r.after_outer_update(1)
            self.assertIsNone(r.first_failure,r.first_failure)
            self.assertEqual([s.carrier_returns for s in r.slots],[1,1])
            x=f.business;r._now=lambda:x.wall
            dispatch=[]
            def no_plant_dispatch(owner):
                # The real Ak/binding gate is retained. This test deliberately
                # makes no subsequent numerical/physical command claim.
                for slot in owner.slots:
                    if slot.binding is None:owner.bridge.require_idle(slot.robot,owner._post)
                    else:owner.bridge.require_task_write(slot.robot,slot.binding,owner._post)
                dispatch.append((owner._post,[None if s.binding is None else s.binding.task_id for s in owner.slots]))
            r._dispatch=MethodType(no_plant_dispatch,r)
            entered=threading.Event();released=threading.Event();pause_once=[True]
            def synthetic_boundary(owner,demo,dt,unused):
                owner._guard();owner._current=dict(clock=owner.clock())
                if pause_once[0]:
                    pause_once[0]=False;entered.set()
                    if not released.wait(3):raise AssertionError('Synthetic owner scheduling pause expired')
                for slot in owner.slots:
                    slot.sample=copy.deepcopy(slot.sample);slot.sample['clock']=list(owner.native_clock())
                    slot.sample['carrier']['clock']=list(owner.native_clock())
                    slot.source_ref=dict(event='SYNTHETIC_COMPLETION_BOUNDARY',robot_id=slot.robot,
                        physics_step=owner._post,clock=list(owner.native_clock()))
                    slot.source_valid=True
                    if slot.session is not None:slot.session.last_hold=dict(passed=True,clock=list(owner.native_clock()))
                owner.bridge.observe_interval(*owner.native_clock(),{s.robot:s.source_ref for s in owner.slots})
                owner._waiting_main=owner.bridge.block_ready
            r.callback=MethodType(synthetic_boundary,r)
            worker=threading.Thread(target=f.step);worker.start()
            self.assertTrue(entered.wait(3))
            timer=threading.Timer(.02,released.set);timer.start()
            try:r.after_outer_update(2)
            finally:released.set();worker.join(3);timer.join(3)
            self.assertFalse(worker.is_alive());self.assertEqual(r.camera_owner_wait_count,1)
            self.assertIsNone(r.first_failure,r.first_failure)
            def block(completed):
                for _ in range(12-len(r.bridge._intervals)):self.assertIsNone(f.step(),r.first_failure)
                for robot in completed:
                    slot=r.slots[robot]
                    # A physical completion is a declared CPU input. The
                    # actual original Camera/authority path consumes it below.
                    slot.adapter.arm_session=SyntheticCompletedSession(slot.sample['clock'])
                    slot.camera_off=True;slot.was_positioned=False
                    goal=pc.pose_from_wxyz(fixed.station(slot.binding.task_id)[:3],
                        [np.cos(fixed.station(slot.binding.task_id)[3]/2),0,0,np.sin(fixed.station(slot.binding.task_id)[3]/2)])
                    slot.sample['body_poses']['agv']=goal
                    slot.sample['carrier']['pose']=goal.copy();slot.sample['carrier']['pose_xyzw']=np.r_[goal[:3,3],
                        [0,0,np.sin(fixed.station(slot.binding.task_id)[3]/2),np.cos(fixed.station(slot.binding.task_id)[3]/2)]].astype(np.float32).astype(float)
                r.after_outer_update(r._last_outer+1)
                self.assertIsNone(r.first_failure,r.first_failure)
            x.start_capture((0,1));x.data_off((0,));block((0,))
            self.assertEqual(r.bridge.counts['completion_count'],1)
            self.assertEqual(r.camera_team.requests[1].state,'WAITING_DATA')
            self.assertEqual(len(r.artifacts),1);self.assertEqual(len(dispatch),1)
            x.start_capture((0,));x.data_off((0,1));block((0,1))
            self.assertEqual(r.bridge.counts['completion_count'],3)
            self.assertEqual(r.slots[0].session.phase,'IDLE_MAINTENANCE')
            self.assertEqual(len(r.slots[0].session.idle_entries),1)
            self.assertEqual(r.slots[0].completion_tail_started,None)
            self.assertEqual(len(dispatch),2)
            x.start_capture((1,));x.data_off((1,));block((1,))
            self.assertTrue(r.bridge.finished);self.assertTrue(r._complete)
            self.assertEqual(len(dispatch),2,'Final idle peer must receive no extra dispatch')
            self.assertEqual(r.bridge.counts['terminal_ack_count'],1)
            self.assertEqual(r.bridge.counts['logical_rebuild_count'],1)
            self.assertEqual(r.bridge.counts['completion_count'],4)
            self.assertEqual(len(r.artifacts),4)
            self.assertEqual(len({v['path'] for v in r.artifacts}),4)
            for record in r.artifacts:
                self.assertTrue(Path(record['path']).is_file())
                self.assertTrue(Path(record['metadata_path']).is_file())
                self.assertEqual(record['shape'],[480,640,4])
            self.assertTrue(r._target_closed);self.assertIsNotNone(r.sealed_probe)
            self.assertEqual(r._seq_entries,r._seq_exits)
            self.evidence=dict(scope='REAL_MAIN_BRIDGE_CAMERA_DELIVERY_WITH_SYNTHETIC_COMPLETION_INPUTS',
                source_prefix_boundaries=2,common_D12=3,completion_batches=[1,2,1],artifacts=4,
                real_nearest_claim_and_receipts=True,terminal_ack=1,post_terminal_dispatches=0,
                positioning_and_idle_math='SEPARATE_NUMERIC_TESTS',physical_success=False)
        finally:f.close()

    def test_graphics_uses_independent_camera_pose_and_current_boundary(self):
        f=LightRuntime();self.addCleanup(f.close);r=f.r;s=r.slots[0]
        from _cr12_transport_envelope import DEFAULT_URDF
        config=mount.resolve_virtual_mount(DEFAULT_URDF);r.camera_config=config
        link=np.eye(4);link[2,3]=1.;actual=link@config.t_ec
        pose=[actual.copy()]
        camera=SimpleNamespace(prim_path=fixed.paths(0)['camera'],get_world_pose=lambda **kw:pc.pose_to_wxyz(pose[0]))
        owner=SimpleNamespace(camera=camera,camera_prim_path=camera.prim_path,device_identity=lambda:{'scope':'SYNTHETIC_CAMERA'})
        r.camera_team=SimpleNamespace(owners={0:owner})
        session=SimpleNamespace(phase='HOLD_CAPTURE',goal=pc.scanner_from_ee(link),controller=SimpleNamespace(generation=121))
        s.adapter=SimpleNamespace(arm_session=session);s.sample=dict(clock=[0,0.],body_poses={'link_6':link},q=np.zeros(6),dq=np.zeros(6),identity={})
        s.source_ref=dict(event='SYNTHETIC_GRAPHICS_BOUNDARY');r._current=dict(clock=r.clock())
        with patch.object(mount,'_camera_transform_lineage',return_value=[{'source':'USD_LOCAL_PARENT'}]), \
             patch.object(mount,'read_local_mount',return_value={'pass':True,'scope':'SYNTHETIC_LOCAL_MOUNT'}), \
             patch.object(mount,'read_optics',return_value={'scope':'SYNTHETIC_OPTICS'}):
            self.assertTrue(r._graphics(s,r.clock()))
            pose[0][0,3]+=.001
            with self.assertRaisesRegex(Exception,'Camera pose or mount differs'):r._graphics(s,r.clock())
        self.assertEqual(s.graphics_queries,2)
        self.assertLessEqual(s.graphics['query']['pose']['position_error_m'],1e-12)

    def test_runtime_artifact_error_preserves_actual_C_and_custody(self):
        from PIL import Image
        f=LightRuntime();self.addCleanup(f.close);r=f.r
        x=business_q.TeamFixture();self.addCleanup(x.close)
        x.begin();r.camera_team=x.team;r._now=lambda:x.wall
        x.start_capture((0,));x.data_off((0,));x.intervals()
        with patch.object(Image.Image,'save',side_effect=OSError('SYNTHETIC artifact disk failure')):
            with self.assertRaisesRegex(OSError,'artifact disk failure'):
                x.finish((0,),on_delivery=r._save_delivery)
        self.assertEqual(x.bridge.counts['completion_count'],1)
        self.assertEqual(x.bridge.counts['camera_retire_count'],0)
        self.assertEqual(x.bridge.counts['adapter_retire_count'],0)
        self.assertIsNotNone(r.slots[0].delivery.pending.custody)
        self.assertEqual(r.artifacts,[])
        self.assertFalse(x.team.requests[0].artifact_saved)
        self.assertTrue(any(row['event']=='m2_artifact_failure' for row in f.rows))

    def test_actual_tick_main_ON_fresh_data_and_OFF_request(self):
        f=LightRuntime();self.addCleanup(f.close);r=f.r
        x=business_q.TeamFixture();self.addCleanup(x.close);x.begin()
        r.camera_team=x.team;r.bridge=x.bridge;r.camera_initialized=True
        x.team.emit=r.event;r._now=lambda:x.wall
        r.arm_play(scene_identity='/World/physicsScene')
        for _ in range(3):r.on_pre(profile.H);r.on_post(profile.H)
        r._current=dict(clock=r.clock())
        for robot,slot in enumerate(r.slots):
            slot.binding=x.bridge.adapter.binding_for(robot);slot.requests_started=1;slot.request_started=x.wall
        s=r.slots[0];link=np.eye(4);link[2,3]=1.
        session=SimpleNamespace(phase='HOLD_CAPTURE',positioned=True,segment_start_command_id=0,
            goal=pc.scanner_from_ee(link),controller=SimpleNamespace(generation=1),hold_failure=None,
            feedback_count=1,completion_feedback_command_id=None,pending={'scope':'SYNTHETIC_PENDING_COMMAND'})
        off_calls=[]
        def hold_off():off_calls.append(session.phase);session.phase='HOLD_OFF'
        session.request_hold_off=hold_off;s.adapter=SimpleNamespace(arm_session=session)
        s.sample=dict(clock=[3,3*profile.H],body_poses={'link_6':link},q=np.zeros(6),dq=np.zeros(6),identity={})
        s.source_ref=dict(event='SYNTHETIC_POSITIONED_FEEDBACK',physics_step=3)
        s.last_feedback=dict(command_id=1,execution_phase='ARM_POSITIONING',hold={'passed':True},
            monitor=dict(stable_count=121,stable_span_s=1.))
        x.team.start_positioning(0,x.wall)
        r._camera_tick(s)
        self.assertEqual(x.team.requests[0].state,'ARRIVED_HOLD_OFF');self.assertTrue(s.was_positioned)
        graphics=[]
        def synthetic_graphics(slot,stamp):
            self.assertEqual(stamp,r._idle_stamp());graphics.append(slot.robot)
            return True
        # Independent pose mismatch is tested separately with the actual
        # Camera pose function; here only the graphics IO port is synthetic.
        r._graphics=synthetic_graphics
        r.after_outer_update(1)
        self.assertIsNone(r.first_failure,r.first_failure)
        self.assertTrue(s.camera_on);self.assertEqual(x.team.requests[0].state,'WAITING_DATA')
        x.frame+=1;x.source+=Fraction(1,10);x.wall+=.01
        x.stream.emit(business_q.camera_q.event(x.team.owners[0].product_path,x.frame,x.source))
        x.runtimes[0].source_now=x.source
        r.after_outer_update(2)
        self.assertIsNone(r.first_failure,r.first_failure)
        self.assertTrue(x.team.requests[0].acquired);self.assertTrue(s.camera_off)
        self.assertEqual(x.team.requests[0].state,'CAPTURE_CLOSING')
        self.assertEqual(off_calls,['HOLD_CAPTURE']);self.assertEqual(session.phase,'HOLD_OFF')
        self.assertEqual(x.team.requests[0].peek_custody()['rgba'].shape,(480,640,4))
        self.assertEqual(graphics,[0,0]);self.assertEqual(x.team.requests[1].state,'READY_OFF')
        names=[row['event'] for row in f.rows]
        self.assertLess(names.index('m2_camera_tick'),names.index('m2_camera_on'))
        self.assertLess(names.index('m2_camera_on'),names.index('m2_camera_data'))
        self.assertLess(names.index('m2_camera_data'),names.index('m2_camera_off_requested'))
        self.evidence=dict(scope='ACTUAL_RUNTIME_CAMERA_TICK_MAIN_ON_DATA_OFF_SYNTHETIC_FEEDBACK_GRAPHICS_AND_IMAGE_IO',
            products=2,acquired=1,peer_state='READY_OFF',physical_success=False)

    def test_unchanged_private_shutdown_releases_both_carriers_once(self):
        f=LightRuntime();self.addCleanup(f.close);r=f.r
        class Base:
            def __init__(self,**kw):
                self.arguments=kw;self._tensorapi_was_enabled=False;self._fabric_was_enabled=True
                self._tensor_api=object();self._timeline_sub=object();self._physics_update_sub=object()
                self._simulation_event_subscription=object();self.original_shutdowns=0
            def on_shutdown(self):self.original_shutdowns+=1
        class Manager:
            def __init__(self):self.enabled={'omni.physx.fabric':False,'omni.physx.tensors':True};self.calls=[]
            def is_extension_enabled(self,name):return self.enabled[name]
            def set_extension_enabled_immediate(self,name,value):self.calls.append((name,value));self.enabled[name]=value;return True
        manager=Manager();demo=make_source_class(Base,r,manager_provider=lambda:manager)()
        demo.sim=object();demo._movingRB=object();demo._carriers=(object(),object())
        r.seal();r.observe_stopped()
        result=demo.on_shutdown()
        self.assertEqual(result['status'],'RETURNED');self.assertEqual(demo._carriers,())
        self.assertIsNone(demo.sim);self.assertIsNone(demo._movingRB);self.assertIsNone(demo._tensor_api)
        self.assertEqual(demo.original_shutdowns,0);self.assertEqual(manager.calls,[('omni.physx.tensors',False)])
        with self.assertRaisesRegex(RuntimeError,'Duplicate source shutdown'):demo.on_shutdown()


if __name__=='__main__':unittest.main()

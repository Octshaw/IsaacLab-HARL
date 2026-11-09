"""Short shared terminal regression, with declared synthetic completion ports.

The long CPU03 rollout remains a failed historical run. This supplement keeps
the original outer owner/main service, shared authority, mobile Camera and live
business/metric projections. After two ordinary source boundaries it supplies
synthetic completion/control inputs, and makes no numeric rollout claim.
"""
import copy
from fractions import Fraction
from pathlib import Path
import tempfile
from types import MethodType
import unittest

import numpy as np
import test_cr12_shared_runtime_integration as integration
from test_cr12_multi_robot_dispatcher import SyntheticCompletedSession
from _cr12_arm_positioning_session import ArmPositioningSession
from _cr12_mobile_base import se2_pose


class DeclaredCompletedSession(SyntheticCompletedSession):
    stop=ArmPositioningSession.stop
    def __init__(self,clock,robot):
        super().__init__(clock)
        self.positioned=True;self.continue_after_positioned=True
        self.command_limit=integration.profile.JOINT_LIMITS[robot]
        self.last_feedback=dict(clock=list(clock),evidence='SYNTHETIC_COMPLETED_FEEDBACK_INPUT')


class SharedTerminalSeamTests(unittest.TestCase):
    def test_released_owner_idle_peer_terminal_and_metrics(self):
        directory=Path(tempfile.mkdtemp(prefix='terminal_seam_',dir=integration.ROOT/'logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro'))
        previous=integration.ARTIFACT_DIRECTORY;integration.ARTIFACT_DIRECTORY=directory
        try:f=integration.SharedRuntimeFixture()
        finally:integration.ARTIFACT_DIRECTORY=previous
        self.addCleanup(f.close);r=f.runtime
        # Numerical replay of synthetic jumps would make a false motion claim.
        # Preserve full business and metric consumption instead.
        f.cpu_journal.sinks=[f.business_review,f.metrics]
        rows=[];journal=r._journal
        def record(row):
            rows.append(copy.deepcopy(row));return journal(row)
        r._journal=record
        self.assertTrue(f.advance());self.assertTrue(f.advance())
        self.assertIsNone(r.first_failure,r.first_failure)
        x=f.business;r._now=lambda:x.wall
        x.frame=f.frame;x.source=Fraction(1000+f.apps,120);x.wall=f.apps*integration.profile.H
        from _cr12_multi_robot_handoff import advance_original_outer_update
        from types import SimpleNamespace
        from test_cr12_shared_requests_camera import old_camera_event
        def data_off(robots):
            x.frame+=1;x.source+=Fraction(1,10)
            for robot in robots:x.stream.emit(old_camera_event(x.team.owners[robot].product_path,x.frame,x.source))
            for robot in robots:
                self.assertIsNotNone(x.team.accept_snapshot(robot,now=x.wall))
                x.runtimes[robot].source_now=x.source;x.team.request_off(robot,x.wall)
            # Each Camera OFF opportunity is serviced by the original outer
            # entry with no physics callback, not a second outer counter.
            for _ in range(30):
                x.frame+=1;x.source+=Fraction(1,30);x.wall+=.01;f.apps+=1
                def render_only():x.stream.emit(old_camera_event('/Render/SYNTHETIC_VIEWPORT',x.frame,x.source))
                self.assertTrue(advance_original_outer_update(SimpleNamespace(update=render_only),r,f.apps),r.first_failure)
        def physics_only():
            f.native.tick=r._post+1;r.on_pre(integration.profile.H);r.on_post(integration.profile.H)
            f.demo._on_physics_step(integration.profile.H)
        f.update=physics_only
        dispatch=[];complete_at_end=set()
        def declared_dispatch(owner):
            owner._guard()
            for slot in owner.slots:
                if slot.binding is None:owner.bridge.require_idle(slot.robot,owner._post)
                else:owner.bridge.require_task_write(slot.robot,slot.binding,owner._post)
            dispatch.append(owner._post)
        r._dispatch=MethodType(declared_dispatch,r)
        def declared_boundary(owner,demo,dt,unused):
            owner._guard();owner._current=dict(clock=owner.clock())
            end=len(owner.bridge._intervals)==11
            for slot in owner.slots:
                slot.sample=copy.deepcopy(slot.sample)
                slot.sample['clock']=list(owner.native_clock())
                slot.sample['carrier']['clock']=list(owner.native_clock())
                if end and slot.robot in complete_at_end:
                    base=se2_pose(*f.scenario.station(slot.robot,slot.binding.task_id))
                    slot.sample['root_pose']=base.copy()
                    slot.sample['body_poses']=slot.adapter.model.forward(slot.sample['q'],base)
                    slot.sample['carrier']['pose']=base.copy()
                    p,q=integration.pc.pose_to_wxyz(base)
                    slot.sample['carrier']['pose_xyzw']=np.r_[p,q[1:],q[0]].astype(np.float32).astype(float)
                    slot.adapter.arm_session=DeclaredCompletedSession(slot.sample['clock'],slot.robot)
                    slot.camera_off=True;slot.was_positioned=False
                if slot.session is not None:slot.session.last_hold=dict(passed=True,clock=list(owner.native_clock()))
                slot.source_valid=True
            owner.event('m2_source_boundary',samples=[s.sample for s in owner.slots],
                evidence='SYNTHETIC_COMPLETION_BOUNDARY_NOT_NUMERIC_SOURCE_PROOF')
            for slot in owner.slots:slot.source_ref=owner._source_ref(slot.robot,slot.sample)
            owner.event('m2_interval_phase',source_step=owner._post,source_time=owner.native_clock()[1],
                robots={s.robot:dict(phase='IDLE_MAINTENANCE' if s.binding is None else 'COMPLETION_BLOCK_HOLD',source_ref=s.source_ref) for s in owner.slots})
            owner.bridge.observe_interval(*owner.native_clock(),{s.robot:s.source_ref for s in owner.slots})
            owner._waiting_main=owner.bridge.block_ready
        r.callback=MethodType(declared_boundary,r)
        def block(complete):
            complete_at_end.clear();complete_at_end.update(complete)
            for _ in range(12):
                advanced=f.advance()
                self.assertIsNone(r.first_failure,r.first_failure)
                self.assertEqual(advanced,not r._complete)
        x.start_capture((0,1));data_off((0,));block((0,))
        self.assertEqual(r.bridge.counts['completion_count'],1)
        self.assertEqual(r.slots[0].session.phase,'IDLE_MAINTENANCE')
        self.assertEqual(x.team.requests[1].state,'WAITING_DATA')
        data_off((1,));block((1,))
        x.start_capture((1,));data_off((1,));block((1,))
        x.start_capture((1,));data_off((1,));block((1,))
        self.assertTrue(r._complete);self.assertTrue(r.bridge.finished)
        self.assertEqual([s.requests_started for s in r.slots],[1,3])
        self.assertEqual(r.bridge.counts['completion_count'],4)
        self.assertEqual(r.bridge.counts['terminal_ack_count'],1)
        self.assertEqual(r.bridge.counts['logical_rebuild_count'],1)
        self.assertTrue(all(s.session.phase=='STOPPED' and s.session.pending is None and s.session.command is None for s in r.slots))
        closed=[v for v in rows if v['event']=='m2_team_writes_closed']
        self.assertEqual(len(closed),1)
        self.assertNotIn('legacy_owner_token',closed[0])
        self.assertEqual(closed[0]['clock'],r.slots[0].sample['clock'])
        before=(r._post,len(dispatch));updates=[]
        self.assertFalse(advance_original_outer_update(SimpleNamespace(update=lambda:updates.append(True)),r,f.apps+1))
        self.assertEqual(updates,[]);self.assertEqual(before,(r._post,len(dispatch)))
        f.business_review.finish();f.metrics.finish()
        self.assertTrue(f.business_review.verified,f.business_review.summary())
        self.assertTrue(f.metrics.verified,f.metrics.summary())
        self.assertEqual(f.metrics.result['completion']['per_robot_tasks'],[1,3])
        self.assertEqual(f.metrics.result['completion']['per_binding_delivery_count'],4)
        self.assertEqual(len(r.artifacts),4)
        self.assertTrue(all(Path(a['path']).is_file() for a in r.artifacts))
        f.metrics.save(directory)
        self.evidence=dict(scope='SHORT_MAIN_CAMERA_AUTHORITY_TERMINAL_WITH_SYNTHETIC_COMPLETION_AND_CONTROL_PORTS',
            full_numeric_rollout=False,full_raw_authenticated_review=False,App=0,physics=0,
            separate_long_run='runtime_integration_cpu_03.json remains FAIL; no results rewritten',
            business=f.business_review.summary(),metrics=f.metrics.summary(),source_boundaries=r._post,
            counters=r.bridge.counts,closed_event=closed[0],post_terminal_updates=len(updates),
            artifacts=r.artifacts,artifact_directory=str(directory),
            nested_metric_evidence_label='static production default; not CPU input authentication')
        r.close_camera()

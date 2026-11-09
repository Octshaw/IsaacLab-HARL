"""Actual N2 runtime entry with declared SYNTHETIC native/Camera ports."""
import copy
from fractions import Fraction
import hashlib
import unittest
from unittest.mock import patch
import numpy as np

import test_cr12_lifecycle_reconnection_bridge as canonical_q  # CPU-only canonical import stubs.
import test_cr12_task_station_planar_runtime as planar_q
from test_cr12_camera_capture import runtime_fixture, event
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_two_task_continuation_runtime import TwoTaskContinuationRuntime
from _cr12_camera_capture import OwnedCameraCapture
from _cr12_camera_mount import resolve_virtual_mount
from _cr12_mobile_base import DEFAULT_URDF
import _cr12_two_task_continuation_profile as profile
from _cr12_native_time import NATIVE_DT


class TwoTaskRuntimeFixture(planar_q.Fixture):
    def __init__(self):
        def factory(**kwargs):
            kwargs.update(candidate_contract=profile, output_dir=self.temp.name,
                predicted_geometry_check=lambda *args: dict(status='PASS', evidence='SYNTHETIC_CPU_GEOMETRY'))
            return TwoTaskContinuationRuntime(**kwargs)
        with patch.object(planar_q, 'TaskStationPlanarRuntime', side_effect=factory):
            super().__init__()
        r = self.runtime
        self.camera = runtime_fixture()
        self.camera.pixels = np.zeros((480, 640, 4), dtype=np.uint8)
        r.camera_config = resolve_virtual_mount(DEFAULT_URDF)
        r.camera_capture = OwnedCameraCapture.prepare('/World/CR12/link_6/SingleViewCamera',
            r.camera_config.resolution, r._receive_context, runtime=self.camera,
            integration_mode=True, max_requests=2, mobile_request_limit=2,
            track_global_render_opportunities=True, completion_evidence_guard_enabled=True)
        r.camera_prepared_at = r._now()
        r.original_play_started_at = r._now()

    def backend(self, runtime):
        def adapter(*args, **kwargs):
            return ArmPositioningNumpyAdapter(*args, candidate_profile=profile.CANDIDATE, **kwargs)
        with patch.object(planar_q.previous.legacy, 'MountedNumpyAdapter', side_effect=adapter):
            return planar_q.previous.legacy.Fixture.backend(self, runtime)

    def outer(self, n): self.runtime.after_outer_update(n)


class TwoTaskRuntimeTests(unittest.TestCase):
    def fixture(self):
        item = TwoTaskRuntimeFixture()
        self.addCleanup(item.close)
        self.addCleanup(item.runtime.camera_capture.release)
        return item

    def test_actual_constructor_first_claim_same_proof_and_two_global_blocks(self):
        item = self.fixture(); r = item.runtime
        item.step(); item.outer(1)
        self.assertIsNone(r.first_failure, r.first_failure)
        self.assertIsNotNone(r.lifecycle_bridge, r.camera_failure)
        proof = r._binding_readiness
        reused = r.camera_capture.request_reuse_state()
        self.assertEqual(reused['bindings'][0]['preclaim']['proof_object_id'], id(proof))
        self.assertEqual(r.lifecycle_bridge.binding.task_id, 0)
        self.assertEqual(r.capture_request.state, 'READY_OFF')
        self.assertEqual(r.lifecycle_bridge.adapter.execution_profile, 'single_m1n2')
        request, binding = r.capture_request, r.lifecycle_bridge.binding
        for n in range(2, 27):
            item.step(); item.outer(n)
            self.assertIsNone(r.first_failure, r.first_failure)
        self.assertIs(r.capture_request, request)
        self.assertIs(r.lifecycle_bridge.binding, binding)
        self.assertEqual(len(r.lifecycle_bridge.summary()['blocks']), 2)
        self.assertEqual(r.camera_capture.summary()['lifecycle']['begin_calls'], 0)
        events = [row['event'] for row in item.rows]
        self.assertLess(events.index('lifecycle_runtime_claim_service'), events.index('task_station_planar_target_before'))
        r.lifecycle_bridge.fail(RuntimeError('SYNTHETIC finite prefix; current partial admission retained'))

    def test_actual_runtime_claim_after_revision_change_preserves_claim_but_blocks_write(self):
        item = self.fixture(); r = item.runtime
        original = r._bind_request
        def changed(binding, proof):
            r.camera_capture.assert_off('SYNTHETIC publication after resolver claim')
            return original(binding, proof)
        r._bind_request = changed
        item.step(); item.outer(1)
        self.assertIsNotNone(r.first_failure)
        self.assertIsNotNone(r.lifecycle_bridge)
        self.assertEqual(r.camera_capture.request_reuse_state()['bindings'], [])
        self.assertFalse(any(row['event'] == 'task_station_planar_target_before' for row in item.rows))
        self.assertEqual(r.lifecycle_bridge.counts['claim_count'], 1)

    def _c0_handoff_fixture(self, *, pending_final=False):
        """Skipped physical prefix is SYNTHETIC; authority/owner/ports are real code."""
        from test_cr12_two_task_control_continuation import attach_runtime_handoff_fixture
        item = self.fixture(); r = item.runtime
        item.step(); item.outer(1)
        self.assertIsNone(r.first_failure, r.first_failure)
        bridge = r.lifecycle_bridge
        bridge.set_business_origin(2, 2*NATIVE_DT)
        current = attach_runtime_handoff_fixture(item,pending_final=pending_final)
        r.emit(dict(event='SYNTHETIC_CPU_PREFIX_SETUP',
            skipped_business_prefix_intervals=int(current.sample['clock'][0])-2,
            native_origin_step2_synthetic=True,actual_runtime_constructor=True,seeded_controller_commands=599,
            real_short_session_feedbacks=list(range(600,609 if pending_final else 610))))
        # Formal authority consumes explicitly synthetic contiguous prefix facts;
        # no claim/C/receipt is substituted. Leave the actual C0 block unfinalized.
        prefix_end=int(current.sample['clock'][0])
        for step in range(3, prefix_end+1):
            bridge.observe_completed(step, step*NATIVE_DT,
                dict(event='SYNTHETIC_PREFIX_SOURCE', clock=[step, step*NATIVE_DT]), 'SYNTHETIC_PREFIX')
            if bridge.block_ready and step < 1634:
                sample = copy.deepcopy(current.sample); sample['clock'] = [step, step*NATIVE_DT]
                bridge.finish_block(sample, canonical_q.boundary(bridge))
        self.assertEqual(bridge.block_ready,not pending_final)
        request = r.capture_request
        request.start_motion(r.camera_initial_off, r._now())
        for n in range(1, 609 if pending_final else 610):
            request.observe_tick(dict(step=n, controlled_time_s=n/120,
                physics_time_s=(1025+n)*NATIVE_DT, dq=[0.]*6, pose_reached=n==600,
                sample=dict(target_position_error_m=0., target_orientation_error_rad=0.,
                            stable_samples=121 if n>=600 else 0, stable_span_s=1. if n>=600 else 0.)),
                False, r._now())
        request.capture_starting(r._now())
        r._cache_source(current.sample, source_ref=r.arm_last_source_ref, feedback=current.session.last_feedback)
        item.camera.source_now = Fraction(5)
        r.camera_on = r.camera_capture.begin_capture(request.ids, request.capture_boundary)
        request.capture_started(r.camera_on); r.camera_begin_attempted = True
        item.camera.stream.emit(event(frame=101, source_time=Fraction(51,10)))
        raw = r.camera_capture.poll_snapshot()
        request.retain_custody(raw); request.accept_frame(raw['metadata'], r._now())
        r.camera_capture.mark_snapshot_accepted(request.ids)
        r.camera_data_digest = hashlib.sha256(raw['rgba'].tobytes()).hexdigest()
        item.camera.source_now = Fraction(6)
        r.camera_last_off = r.camera_capture.request_off(request.request_close(r._now()))
        r.camera_business_off = r.camera_off_intent = True
        for outer in range(2,32):
            item.camera.stream.emit(event(product='/Render/SYNTHETIC_VIEWPORT', frame=outer+100,
                source_time=Fraction(6)+Fraction(outer-1,30)))
            r.camera_last_off = r.camera_capture.observe_close_at_outer(outer)
            request.observe_close(r.camera_last_off, r._now())
        r.camera_last_hold = copy.deepcopy(current.session.last_feedback['hold'])
        r.camera_current_graphics = {'SYNTHETIC_CPU_GRAPHICS_ADMISSION': True}
        r.arm_positioned = True
        r.camera_final_requested_at = r._now(); r.camera_final_done = not pending_final
        r.lifecycle_tail = dict(SYNTHETIC_SETUP=True, W=1632, B=1632, final_arm_tick=609)
        if pending_final:
            command=r.backend.arm_session.last_committed
            item.native_targets={api:item.ports.art.values[api].copy()
                for api in ('get_dof_position_targets','get_dof_velocity_targets')}
            item.ports.fx.q=np.asarray(command['q_cmd']).copy()
            item.ports.fx.dq=np.asarray(command['dq_cmd']).copy()
            item.step()  # The actual last C0 callback produces its real durable exit.
            self.assertIsNone(r.first_failure,r.first_failure)
            self.assertTrue(r.camera_final_done)
            self.assertEqual(r.backend.arm_session.phase,'REQUEST_COMPLETE')
        item.outer(32)  # Actual new main service: C0 → retire → save → proof/claim1 → new owner writes.
        self.assertIsNone(r.first_failure, (r.first_failure,r.camera_failure,r.camera_secondary_errors))
        self.assertEqual(bridge.counts['completion_count'], 1)
        self.assertEqual(bridge.counts['claim_count'], 2)
        self.assertEqual(bridge.counts['logical_rebuild_count'], 0)
        self.assertEqual(bridge.counts['terminal_ack_count'], 0)
        self.assertEqual(bridge.binding.task_id, 1)
        self.assertEqual(r._handoff_scope_count, 1)
        self.assertEqual(r.backend.arm_session.controller.generation, 610)
        self.assertEqual(r.second_transport['target_attempts'], 1)
        self.assertEqual(r.capture_request.state, 'READY_OFF')
        self.assertIs(r.task_records[0]['custody'], bridge.request_records[0].custody)
        self.assertTrue((r.output_dir/'capture/task_0/rgba.png').is_file())
        self.assertTrue((r.output_dir/'capture/task_0/metadata.json').is_file())
        self.assertEqual(r.clock()['post_count'], 1634)
        self.assertEqual(len(r.camera_capture.retired_captures()), 1)
        events = [row['event'] for row in item.rows]
        self.assertLess(events.index('lifecycle_nonterminal_task_delivered'), events.index('lifecycle_runtime_same_boundary_owner_enter'))
        self.assertLess(events.index('lifecycle_runtime_same_boundary_owner_enter'), events.index('lifecycle_runtime_same_boundary_owner_exit'))
        # The fake native port applies precisely the submitted target pair once;
        # this is NOMINAL response, not a real rigid-body dynamics assertion.
        item.native_targets = {api:item.ports.art.values[api].copy()
            for api in ('get_dof_position_targets','get_dof_velocity_targets')}
        item.ports.fx.q = np.asarray(r.backend.arm_session.last_committed['q_cmd']).copy()
        item.step(); item.outer(33)
        self.assertIsNone(r.first_failure, r.first_failure)
        self.assertEqual(r.second_transport['consumed'], 1)
        self.assertEqual(r.backend.arm_session.feedback_count, 610)
        self.assertEqual(r.backend.arm_session.controller.generation, 611)
        return item,current

    def test_real_last_feedback_C0_to_claim1_owner_and_independent_local_artifact(self):
        item,current=self._c0_handoff_fixture(pending_final=True)
        r=item.runtime;bridge=r.lifecycle_bridge
        import supervise_cr12_carrier_poisson_reference as shared
        import _cr12_hold_camera_supervision as camera_review
        scopes=shared.same_boundary_owner_intervals(item.rows,require_complete=True)
        self.assertEqual(list(scopes),[1000000001])
        record=bridge.request_records[0]
        artifact=next(row for row in item.rows if row['event']=='hold_camera_artifact' and row['task_index']==0)
        local_data=dict(metadata=canonical_q.B._plain(record.custody.metadata),
            pixel_sha256=hashlib.sha256(record.custody.rgba.tobytes()).hexdigest())
        checked=camera_review.artifact_checks(r.output_dir,artifact,local_data,
            candidate_contract=profile,task_index=0)
        self.assertTrue(checked['verified'])
        bridge.fail(RuntimeError('SYNTHETIC short integration ended after first transport feedback; pending retained'))

    def test_full_nominal_two_tasks_C0_handoff903_retarget_C1_and_two_artifacts(self):
        item,current=self._c0_handoff_fixture()
        r=item.runtime;bridge=r.lifecycle_bridge
        # Continue the actual callback route with NOMINAL target-following CPU
        # responses. All903 transport consumers run; no production gate shrinks.
        def nominal_step(outer):
            command = r.backend.arm_session.last_committed
            item.native_targets = {api:item.ports.art.values[api].copy()
                for api in ('get_dof_position_targets','get_dof_velocity_targets')}
            item.ports.fx.q = np.asarray(command['q_cmd']).copy()
            item.ports.fx.dq = np.asarray(command['dq_cmd']).copy()
            item.step(); item.outer(outer)
            self.assertIsNone(r.first_failure, (r.first_failure,r.camera_failure))
        for local in range(2,904): nominal_step(32+local)
        self.assertTrue(r.second_transport['complete'])
        self.assertEqual(r.second_transport['consumed'],903)
        self.assertEqual(r.backend.arm_session.segment_start_command_id,1512)
        self.assertEqual(r.backend.arm_session.controller.generation,1513)
        self.assertEqual(r.capture_request.state,'MOVING_OFF')
        self.assertEqual(r.camera_capture.summary()['lifecycle']['begin_calls'],1)
        # Explicit graphical CPU port; no native render or exposure claim.
        def graphics(source,stamp):
            from _cr12_camera_mount import usd_camera_transform
            config=r.camera_config.record();expected=np.asarray(source['body_poses']['link_6'])@r.camera_config.t_ec
            local=usd_camera_transform(r.camera_config.t_ec).tolist()
            return dict(pose=dict(pass_=True,**{'pass':True},physics_clock=list(source['clock']),
                actual_world_style_matrix=expected.tolist(),expected_native_link_composition=expected.tolist(),
                position_error_m=0.,orientation_error_rad=0.,publication_mode='engine_published',
                camera_prim_path=r.camera_capture.camera_prim_path,
                transform_lineage=[dict(prim=r.camera_capture.camera_prim_path,usd_prim_valid=True,
                    source='USD_LOCAL_PARENT',fabric_world=False,fabric_local=False)],
                evidence_kind='SYNTHETIC_CPU_GRAPHICS'),local_mount=dict(reset_xform_stack=False,
                    actual_local_usd_matrix=local,expected_local_usd_matrix=local,**{'pass':True}),
                optics=dict(resolution=[640,480],projection='pinhole',intrinsics_px=config['expected_intrinsics_px'],
                    clipping_range_m=[config['near_m'],config['far_m']]),device=r.camera_capture.device_identity())
        r.camera_graphics_reader=graphics;item.camera.source_now=Fraction(10)
        emitted=False;off_events=0
        for local in range(1,1000):
            if r.camera_on is not None and not emitted:
                item.camera.stream.emit(event(frame=201,source_time=Fraction(101,10)))
                item.camera.source_now=Fraction(11);emitted=True
            if r.camera_business_off:
                off_events+=1
                item.camera.stream.emit(event(product='/Render/SYNTHETIC_VIEWPORT',frame=201+off_events,
                    source_time=Fraction(11)+Fraction(off_events,30)))
            nominal_step(935+local)
            if bridge.finished:break
        self.assertTrue(bridge.finished,(r.first_failure,r.camera_failure,r.arm_phase))
        self.assertEqual(bridge.counts['completion_count'],2)
        self.assertEqual(bridge.counts['receipt_count'],2)
        self.assertEqual(bridge.counts['logical_rebuild_count'],1)
        self.assertEqual(bridge.counts['terminal_ack_count'],1)
        self.assertEqual(len(r.camera_capture.retired_captures()),2)
        self.assertIs(r.backend.arm_session,current.session)
        self.assertTrue((r.output_dir/'capture/task_1/rgba.png').is_file())
        self.assertTrue((r.output_dir/'capture/task_1/metadata.json').is_file())


if __name__ == '__main__': unittest.main(verbosity=2)

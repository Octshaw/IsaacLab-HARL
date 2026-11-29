"""A fixed optical fixture in the original three-robot scene. No robot task binding."""
import json
import numpy as np

from _cr12_camera_capture import OwnedCameraCapture
from _cr12_camera_mount import author_camera, read_optics
from _cr12_compact_closeout_io import atomic_compact_json
from _cr12_rgbd_scan import export
from _cr12_single_view_capture import SingleViewRequest
from run_cr12_isolated_camera import CameraRuntime, plain, pc

CLASSIFICATION = 'SCANNER_MEASUREMENT_MODEL_DIAGNOSTIC'


class FixedReferenceRequest(SingleViewRequest):
    def begin_fixed(self, owner, bound_ids, expected, physics_time, now):
        self._require('READY_OFF')
        self._off(owner.assert_off('fixed_reference'))
        actual = pc.pose_from_wxyz(*owner.camera.get_world_pose(camera_axes='world'))
        np.testing.assert_allclose(actual,expected,atol=1e-6,rtol=0)
        self.simulation_time = physics_time
        self.capture_boundary = dict(physics_step=self.step,simulation_time=physics_time,wall_time=self._now(now))
        self._transition('CAPTURE_STARTING')
        self.capture_started(owner.begin_capture(bound_ids,self.capture_boundary))
        return actual.tolist()


class ReferenceRuntime(CameraRuntime):
    ref_owner = None
    fixed_request = None

    def prepare_camera(self,stage):
        super().prepare_camera(stage)
        audit = json.loads((self.folder.parent.parent/'geometry.json').read_bytes())
        if audit['summary']['distance_too_far'] != 50:
            raise ValueError('Manual reference selection requires the completed N50 audit')
        self.ref_pose = np.asarray(audit['manual_reference_world'])
        path = '/World/R5MeasurementReference'
        installation = author_camera(stage,path,self.ref_pose,self.camera_config)
        self.ref_owner = OwnedCameraCapture.prepare(path,self.camera_config.resolution,
            context_provider=lambda:dict(classification=CLASSIFICATION,source_refs=[s.source_ref for s in self.slots]),
            max_requests=2,integration_mode=True,mobile_request_limit=2,track_global_render_opportunities=True,
            completion_evidence_guard_enabled=True,product_name='R5FixedReference',camera_name='r5_reference_camera',
            observer_name='r5.reference.completion')
        self.ref_owner.measurement_profile = self.profile.measurement_profile
        self.ref_owner.rgb_output = self.profile.rgb_output
        self.ref_owner.scan_contract = self.profile.scan_contract
        self.reference_record = dict(classification=CLASSIFICATION,installation=installation,
            world_pose=self.ref_pose.tolist(),mounted_camera_paths=[i['camera_prim'] for i in self.camera_installations])

    def close_camera(self,*,cleanup_context=None):
        # The existing owner cleanup gate also governs the diagnostic product.
        if self.ref_owner is None:
            return super().close_camera(cleanup_context=cleanup_context)
        self.camera_team.owners[3] = self.ref_owner
        try:
            return super().close_camera(cleanup_context=cleanup_context)
        finally:
            self.camera_team.owners.pop(3)

    def persist(self):
        super().persist()
        if self.ref_owner is not None:
            reader = getattr(self.ref_owner,'_drawable_scan',None)
            if reader is not None:
                with reader.lock:
                    self.reference_record['drawable_readback'] = plain(reader.diagnostics)
            self.reference_record.update(owner=self.ref_owner.summary(),
                request=None if self.fixed_request is None else self.fixed_request.summary())
            atomic_compact_json(self.folder/'measurement_reference.json',plain(self.reference_record))

    def callback(self,demo,dt,original_target):
        super().callback(demo,dt,original_target)
        req = self.fixed_request
        if req and not self.finished_camera:
            step,t = self.slots[1].sample['clock']
            n = step-self.start_clock[0]
            req.observe_tick(dict(step=n,controlled_time_s=n*pc.DT,physics_time_s=t),
                             updates_enabled=req.state=='WAITING_DATA',now=self._now())

    def after_outer_update(self,outer):
        stamp = self._idle_stamp()
        if stamp is None or self._main_service_done_outer==outer:
            return
        self._wait_for_original_owner()
        if not self.current_boundary_handoff.ready(stamp):
            return
        self._last_outer = outer
        owner = self.ref_owner
        if not self.camera_initialized:
            self.camera_initial_started = self._now()
            self.camera_team.initialize_off(self.sim_view,now=self._now,per_camera_seconds=30.)
            owner.initialize_off(self.sim_view)
            self.camera_initialized = True
            self.camera_init_returns = 1
            self.warmup_before_binding(owner)
            self.start_clock = list(self.slots[1].sample['clock'])
            self.begin_hold_measurement(stamp)
            self.reference_record.update(optics=read_optics(owner.camera,self.camera_config),
                product=owner.product_path,start_clock=self.start_clock)
            self.ref_ids = dict(goal_id='fixed_reference_skin',attempt_id=self.run_instance_id,
                capture_id=self.run_instance_id+'_reference',task_id='manual_reference',request_ordinal=0)
            candidate = dict(task_id='manual_reference')
            actual = pc.pose_from_wxyz(*owner.camera.get_world_pose(camera_axes='world'))
            proof = owner.preclaim_readiness(hold_verified=bool(np.allclose(actual,self.ref_pose,atol=1e-6,rtol=0)),
                                            boundary=stamp,candidate_task=candidate)
            owner.bind_request(self.ref_ids,readiness=proof,boundary=stamp,candidate_task=candidate)
            self.fixed_request = FixedReferenceRequest(self.ref_ids['goal_id'],self.ref_ids['attempt_id'],
                owner.product_path,self.ref_ids['capture_id'],delivery_policy='raw-held-with-custody',
                scan_contract=owner.scan_contract)
            self.reference_record['measured_world_pose'] = self.fixed_request.begin_fixed(owner,self.ref_ids,self.ref_pose,
                self.start_clock[1],self._now())
            self.persist()
        else:
            req = self.fixed_request
            if req.state=='WAITING_DATA':
                snapshot = owner.poll_snapshot()
                if snapshot is not None:
                    req.retain_custody(snapshot)
                    req.accept_frame(snapshot['metadata'],self._now())
                    owner.mark_snapshot_accepted(self.ref_ids)
                    custody = req.peek_custody()
                    self.reference_record['independent_readonly_buffers'] = all(
                        not np.shares_memory(custody[k],snapshot[k]) and not custody[k].flags.writeable
                        for k in ('rgba','depth','xyz_world'))
                    owner.request_off(req.request_close(self._now()),business_off=True)
            if req.state=='CAPTURE_CLOSING':
                req.observe_close(owner.observe_close_at_outer(outer),self._now())
            if req.state=='SUCCEEDED_OFF':
                export(self.folder,req.peek_custody())
                req.record_artifact(str(self.folder/'capture.png'))
                self.finished_camera = True
                self.reference_record['end_clock'] = list(self.slots[1].sample['clock'])
                self.persist()
                self.seal()
        self._main_service_done_outer = outer

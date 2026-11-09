"""Production canonical Host on explicit analytical CPU motion/native doubles."""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
import test_cr12_transport_envelope_motion_runtime as fixtures
import test_cr12_lifecycle_host as canonical
from _cr12_runtime_support import _json_safe as _plain


class HostFixture:
    def __init__(self,directory,*,runtime_manifest=None,case=None,missing_factory=False,
                 extra_collision=False,transport_hold_profile=None,envelope_hold_profile=None):
        self.base=fixtures.MotionFixture(directory,make_control=False)
        b=self.base;self.sim,self.recorder=b.sim,b.recorder
        if extra_collision:
            path='/World/CR12/unmodeled_attachment' if extra_collision=='robot_attachment' else '/World/unknown_obstacle'
            b.scene['stage'].prims.append(fixtures.FakePrim(path,True))
        self.args=SimpleNamespace(device='cpu',output_dir=Path(directory),
            integration_case=fixtures.profile.PROFILE_NAME if case is None else case)
        self.config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.,t_ec=np.eye(4))
        self.resources,self.receive_context={},{}
        self.events=canonical.events.runtime_fixture()
        def setup():
            capture=canonical.camera.OwnedCameraCapture.prepare('/World/FakeEnvelopeMotionCamera',(4,3),
                context_provider=lambda:self.receive_context,runtime=self.events,max_requests=1,
                integration_mode=True,mobile_single_request=True)
            capture.initialize_off();self.resources['capture']=capture;self.sim.capture=capture
            return dict(scene=b.scene,initial=b.initial,receive_context=self.receive_context,
                mount_aggregate={'count':0,'maximum_position_error_m':0.,'maximum_orientation_error_rad':0.},
                initial_camera={'source':'explicit_fake_camera'},initial_parameters={})
        def control(context,mobile_manifest):
            return fixtures.runtime.EnvelopeMotionControl(context,mobile_manifest,
                fixtures.profile.profile_manifest(),provider=b.plant.provider(),
                camera_pose_reader=fixtures.old.fake_camera_pose_reader)
        self.host=canonical.host_module.CR12IntegrationHost(self.args,None,self.recorder,self.resources,{},
            self.config,setup=setup,session_factory=lambda *a,**k:b.session,
            mobile_profile=fixtures.old.mobile.profile_manifest(),
            mobile_control_factory=None if missing_factory else control,
            envelope_motion_profile=fixtures.profile.profile_manifest() if runtime_manifest is None else runtime_manifest,
            transport_hold_profile=transport_hold_profile,envelope_hold_profile=envelope_hold_profile)
        domain=self.host.domain;contracts=canonical.contracts
        coordinator=contracts.S.EventProfileSynchronousRuntimeCoordinator(environment=self.host,
            current_read_port=domain.current_read_port,production_claim_port=domain.production_claim_port,
            physical_step_admission_port=domain.physical_step_admission_port,
            standalone_reset_admission_port=domain.standalone_reset_admission_port,
            terminal_consumer_port=domain.terminal_consumer_port,fence_read_port=domain.interstep_fence_read_port)
        self.facade=contracts.F._compose_event_assignment_runtime_facade(
            resolved_assignment_profile=self.host.profile,runtime_domain=domain,synchronous_runtime=coordinator)
        self.facade.reset()
    def step(self):
        h=self.host
        if not h.claims:
            problem=h.assignment_problem()
            decision=self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],cost_matrix=problem['cost_matrix'])
            return self.facade.resolve_and_step_proposals(raw_action_ids=h.i([[0]]),decoded_proposal=h.i([[0]]),
                decision=decision,action_builder=h.bind_effective_assignment)
        return self.facade.step_without_new_claim(action_builder=h.bind_effective_assignment)


class MotionHostTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def fixture(self,**kwargs):return HostFixture(self.temp.name,**kwargs)
    def assert_no_task_completion(self,h):
        self.assertIsNone(h.runner);self.assertEqual(h.requests,[]);self.assertEqual(h.deliveries,[])
        self.assertEqual(h.contexts[0].requests_started,0);self.assertEqual(h.session.submissions,0)
        self.assertEqual(h.adapter.history,());self.assertIsNone(h.adapter.pending_result())
        self.assertEqual(h.capture.summary()['lifecycle']['begin_calls'],0)
        self.assertEqual(h.capture.summary()['request_count'],0);self.assertFalse(h.capture.read_updates_enabled())
        self.assertFalse(h.finished);self.assertFalse(h.mobile_control.ready_for_arm)

    def test_one_real_canonical_840_tick_70_block_motion_and_parking_prefix(self):
        f=self.fixture();h=f.host;c=h.mobile_control
        controller=h.session.controller_ref;anchor=controller.initial_q.copy()
        target=h.targets[0].copy();camera=h.capture.device_identity();rows=[]
        for block in range(1,71):
            receipt=f.step()
            self.assertEqual(h.total_transitions,block);self.assertEqual(f.sim.steps,12*block)
            self.assertEqual(receipt.terminal_historical_payload,());self.assert_no_task_completion(h)
            self.assertEqual(f.base.plant.robot.writes,min(12*block,720))
            if block==10:
                self.assertIsNotNone(c.writer.mechanism_window)
                self.assertEqual(c.navigation_ticks,120)
                self.assertEqual(c.hold_ticks,0)
            if block==60:
                self.assertEqual(c.navigation_ticks,720);self.assertEqual(c.hold_ticks,0)
                self.assertEqual(c.hold.samples,1);self.assertFalse(c.hold.reached)
            if block==69:self.assertFalse(c.window_complete)
            rows.append(dict(ordinary_nonterminal_transition=block,physics_ticks=f.sim.steps,
                after=canonical.host_module.publication_summary(h.domain.current_read_port.read_current()),
                terminal_historical_rows=0,terminal_ack_completed=False,claims=len(h.claims),deliveries=len(h.deliveries)))
        self.assertEqual((h.horizon,h.process_transition_limit,h.num_robots,h.num_tasks),(360,360,1,1))
        self.assertTrue(c.window_complete);self.assertEqual(c.navigation_ticks,720)
        self.assertEqual((c.hold_ticks,c.hold.samples),(120,121));self.assertTrue(c.hold.reached)
        self.assertEqual(c.q_ref_freezes,1);self.assertEqual(f.base.plant.tick,842)
        self.assertIs(h.session.controller_ref,controller);self.assertEqual(controller.generation,840)
        np.testing.assert_array_equal(controller.initial_q,anchor);np.testing.assert_array_equal(h.targets[0],target)
        self.assertEqual(h.capture.device_identity(),camera);self.assertEqual(len(h.claims),1)
        self.assertIs(c.binding,h.adapter.binding);self.assertEqual(h.partial_block_ticks,0)
        state=h.domain.current_read_port.read_current().lifecycle_state
        self.assertEqual(state.ownership.tolist(),[[0]]);self.assertEqual(state.completion_count.tolist(),[[0]])
        self.assertFalse(bool(state.cumulative_failed_pairs.any()))
        self.assertEqual(int(state.task_state[0,0]),int(canonical.contracts.C.TaskLifecycleState.CLAIMED))
        self.assertEqual(int(state.robot_state[0,0]),int(canonical.contracts.C.RobotLifecycleState.EXECUTING))
        self.assertEqual(h.domain.terminal_consumer_port.capture_pending_terminal_artifacts(),())
        from run_cr12_transport_envelope_motion import preserve_motion_diagnostic
        preserve_motion_diagnostic(h,f.recorder,{'profile':fixtures.profile.profile_manifest(),
            'mobile_profile':fixtures.old.mobile.profile_manifest()},window_complete=True)
        self.assertNotIn('transport_recording_incomplete',f.recorder.result)
        json.dumps(_plain(f.recorder.result),allow_nan=False)
        output=os.environ.get('CR12_MOTION_CPU_EVIDENCE_DIR')
        if output:
            directory=Path(output)/'fake_complete840';directory.mkdir(exist_ok=False)
            (directory/'result.json').write_text(json.dumps(_plain(f.recorder.result),allow_nan=False,indent=2),encoding='utf-8')
            (directory/'envelope_lifecycle_trace.jsonl').write_text(''.join(json.dumps(_plain(r),allow_nan=False)+'\n' for r in rows),encoding='utf-8')
            shutil.copyfile(c.raw_path,directory/c.raw_path.name)
            (directory/'evidence_kind.json').write_text(json.dumps(dict(evidence_kind='CPU analytical plant, fake native arrays and Camera; real canonical/control/entry protocol',
                physics_runtime=False,cuda=False,app_creations=0,formal_runtime_qualification=False)),encoding='utf-8')
        writes=f.base.plant.robot.writes
        with self.assertRaises(Exception):f.step()
        self.assertEqual((f.sim.steps,f.base.plant.robot.writes),(840,writes))
        self.assert_no_task_completion(h)

    def test_first_contact_failure_keeps_partial_claim_and_skips_native_post(self):
        f=self.fixture();h=f.host
        def corrupt(tick,p):
            if tick==5:h.session.contact_sensor.matrix.array[0,0,0,0]=.10001
        f.sim.step_callback=corrupt
        with self.assertRaises(fixtures.old.DriveCheckError) as caught:f.step()
        self.assertEqual(caught.exception.category,'forbidden_contact')
        self.assertEqual((f.sim.steps,h.total_transitions,h.partial_block_ticks),(5,0,5))
        self.assertEqual(h.summary()['last_completed_guarded_tick'],4)
        self.assertEqual(h.summary()['global_physics_ticks'],5)
        self.assertEqual(h.mobile_control.writer.observations,4)
        self.assertEqual(f.base.plant.robot.writes,5);self.assertIsNotNone(h.adapter.binding)
        self.assert_no_task_completion(h)
        raw=[json.loads(r) for r in h.mobile_control.raw_path.read_text().splitlines()]
        self.assertEqual(len(raw),5);self.assertEqual(raw[-1]['guard_status']['guard_contact'],'FAIL')
        self.assertEqual(raw[-1]['guard_status']['guard_geometry'],'NOT_RUN')
        self.assertFalse(raw[-1]['native_sample_current'])
        with self.assertRaises(Exception):h.domain.current_read_port.read_current()
        reads=h.mobile_control.provider.read_count
        from run_cr12_transport_envelope_motion import preserve_motion_diagnostic
        preserve_motion_diagnostic(h,f.recorder,{},primary_error=caught.exception)
        self.assertEqual(h.mobile_control.provider.read_count,reads)
        self.assertNotIn('transport_recording_incomplete',f.recorder.result)
        with self.assertRaises(Exception):f.step()
        self.assertEqual(f.sim.steps,5)

    def test_explicit_case_factory_and_mutually_exclusive_profiles_required(self):
        for kwargs in (dict(case=canonical.host_module.MOBILE_CASE),dict(missing_factory=True),
                dict(envelope_hold_profile=fixtures.old.hold_profile.profile_manifest()),
                dict(transport_hold_profile={})):
            with self.subTest(kwargs=list(kwargs)):
                with self.assertRaises(Exception):self.fixture(**kwargs)
        for key,value in (('max_business_ticks',841),('max_business_ticks',True),('original_horizon',70)):
            manifest=fixtures.profile.profile_manifest();manifest[key]=value
            with self.subTest(key=key,value=value):
                with self.assertRaises(ValueError):self.fixture(runtime_manifest=manifest)

    def test_unknown_external_collider_refuses_scene_before_physics(self):
        for extra in (True,'robot_attachment'):
            with self.subTest(extra=extra):
                with self.assertRaises(Exception):self.fixture(extra_collision=extra)


if __name__=='__main__':unittest.main()

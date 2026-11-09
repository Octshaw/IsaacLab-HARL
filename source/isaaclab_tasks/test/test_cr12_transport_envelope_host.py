"""Real canonical Host/facade/Camera protocol with explicitly fake CPU physics.

These tests use production authority and original controller/guards. The native
arrays and sensor responses are synthetic and do not qualify physical runtime.
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np
import test_cr12_transport_envelope_runtime as fixtures
import test_cr12_lifecycle_host as canonical

pc=fixtures.pc


class HostFixture:
    def __init__(self,directory,*,runtime_manifest=None):
        self.base=fixtures.RuntimeFixture(directory,make_control=False)
        b=self.base
        self.sim,self.recorder=b.sim,b.recorder
        self.args=SimpleNamespace(device='cpu',output_dir=Path(directory),
            integration_case=fixtures.hold_profile.PROFILE_NAME)
        self.config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.,t_ec=np.eye(4))
        self.resources,self.receive_context={},{}
        self.events=canonical.events.runtime_fixture()
        def setup():
            capture=canonical.camera.OwnedCameraCapture.prepare('/World/FakeEnvelopeCamera',(4,3),
                context_provider=lambda:self.receive_context,runtime=self.events,max_requests=1,
                integration_mode=True,mobile_single_request=True)
            capture.initialize_off();self.resources['capture']=capture;self.sim.capture=capture
            return dict(scene=b.scene,initial=b.initial,receive_context=self.receive_context,
                mount_aggregate={'count':0,'maximum_position_error_m':0.,'maximum_orientation_error_rad':0.},
                initial_camera={'source':'explicit_fake_camera'},initial_parameters={})
        def control(context,mobile_manifest):
            return fixtures.runtime.EnvelopeHoldControl(context,mobile_manifest,
                fixtures.hold_profile.profile_manifest(),provider=b.plant.provider(),
                camera_pose_reader=fixtures.fake_camera_pose_reader)
        self.host=canonical.host_module.CR12IntegrationHost(self.args,None,self.recorder,
            self.resources,{},self.config,setup=setup,session_factory=lambda *a,**k:b.session,
            mobile_profile=fixtures.mobile.profile_manifest(),mobile_control_factory=control,
            envelope_hold_profile=(fixtures.hold_profile.profile_manifest() if runtime_manifest is None else runtime_manifest))
        domain=self.host.domain;contracts=canonical.contracts
        runtime=contracts.S.EventProfileSynchronousRuntimeCoordinator(environment=self.host,
            current_read_port=domain.current_read_port,production_claim_port=domain.production_claim_port,
            physical_step_admission_port=domain.physical_step_admission_port,
            standalone_reset_admission_port=domain.standalone_reset_admission_port,
            terminal_consumer_port=domain.terminal_consumer_port,fence_read_port=domain.interstep_fence_read_port)
        self.facade=contracts.F._compose_event_assignment_runtime_facade(
            resolved_assignment_profile=self.host.profile,runtime_domain=domain,synchronous_runtime=runtime)
        self.facade.reset()
    def step(self):
        h=self.host
        if not h.claims:
            problem=h.assignment_problem()
            decision=self.facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
                cost_matrix=problem['cost_matrix'])
            return self.facade.resolve_and_step_proposals(raw_action_ids=h.i([[0]]),decoded_proposal=h.i([[0]]),
                decision=decision,action_builder=h.bind_effective_assignment)
        return self.facade.step_without_new_claim(action_builder=h.bind_effective_assignment)


class EnvelopeHostTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def fixture(self,**kwargs):return HostFixture(self.temp.name,**kwargs)
    def no_scan(self,h):
        self.assertIsNone(h.runner);self.assertEqual(h.requests,[]);self.assertEqual(h.deliveries,[])
        self.assertEqual(h.contexts[0].requests_started,0)
        self.assertEqual(h.session.submissions,0)
        self.assertEqual(h.adapter.history,());self.assertIsNone(h.adapter.pending_result())
        self.assertEqual(h.capture.summary()['lifecycle']['begin_calls'],0)
        self.assertEqual(h.capture.summary()['request_count'],0)
        self.assertFalse(h.capture.read_updates_enabled());self.assertFalse(h.finished)

    def test_real_canonical_ten_D12_live_claim_and_no_false_completion(self):
        f=self.fixture();h=f.host
        controller,anchor=h.session.controller_ref,h.session.controller_ref.initial_q.copy()
        target=h.targets[0].copy();camera=h.capture.device_identity()
        for block in range(1,11):
            receipt=f.step()
            self.assertEqual(h.total_transitions,block);self.assertEqual(f.sim.steps,12*block)
            self.assertEqual(receipt.terminal_historical_payload,())
            self.no_scan(h)
        self.assertEqual((h.horizon,h.num_robots,h.num_tasks),(360,1,1))
        self.assertTrue(h.mobile_control.window_complete);self.assertFalse(h.mobile_control.ready_for_arm)
        self.assertEqual(len(h.claims),1);self.assertIsNotNone(h.adapter.binding)
        self.assertIs(h.mobile_control.binding,h.adapter.binding)
        state=h.domain.current_read_port.read_current().lifecycle_state
        self.assertEqual(state.ownership.tolist(),[[0]])
        self.assertEqual(state.completion_count.tolist(),[[0]])
        self.assertFalse(bool(state.cumulative_failed_pairs.any()))
        self.assertEqual(int(state.task_state[0,0]),int(canonical.contracts.C.TaskLifecycleState.CLAIMED))
        self.assertEqual(int(state.robot_state[0,0]),int(canonical.contracts.C.RobotLifecycleState.EXECUTING))
        self.assertEqual(h.domain.terminal_consumer_port.capture_pending_terminal_artifacts(),())
        self.assertEqual(len(h.rebuilds),1);self.assertEqual(h.partial_block_ticks,0)
        self.assertEqual(h.summary()['global_physics_ticks'],120)
        self.assertEqual(f.base.plant.tick,122);self.assertEqual(f.base.plant.robot.writes,0)
        self.assertIs(h.session.controller_ref,controller);self.assertEqual(controller.generation,120)
        np.testing.assert_array_equal(controller.initial_q,anchor)
        np.testing.assert_array_equal(h.targets[0],target);self.assertEqual(h.capture.device_identity(),camera)
        self.assertIsNone(h.reward_ledger)
        with self.assertRaises(Exception):f.step()
        self.assertEqual(f.sim.steps,120);self.no_scan(h)

    def test_contact_first_error_partial_tick_five_preserves_binding_and_raw_scope(self):
        f=self.fixture();h=f.host
        def inject(tick,plant):
            if tick==5:h.session.contact_sensor.matrix.array[0,0,0,0]=.10001
        f.sim.step_callback=inject
        with self.assertRaises(fixtures.DriveCheckError) as caught:f.step()
        self.assertEqual(caught.exception.category,'forbidden_contact')
        self.assertEqual((f.sim.steps,h.total_transitions,h.partial_block_ticks),(5,0,5))
        self.assertEqual(h.summary()['last_completed_guarded_tick'],4)
        self.assertEqual(h.summary()['global_physics_ticks'],5)
        self.no_scan(h);self.assertIsNotNone(h.adapter.binding)
        self.assertEqual(h.mobile_control.writer.observations,4)
        rows=[json.loads(v) for v in h.mobile_control.raw_path.read_text().splitlines()]
        self.assertEqual([r['business_step'] for r in rows],list(range(1,6)))
        self.assertFalse(rows[-1]['fully_guarded'])
        self.assertEqual(rows[-1]['guard_status']['guard_contact'],'FAIL')
        self.assertEqual(rows[-1]['guard_status']['guard_geometry'],'NOT_RUN')
        with self.assertRaises(Exception):h.domain.current_read_port.read_current()
        with self.assertRaises(Exception):f.step()
        self.assertEqual(f.sim.steps,5)

    def test_profile_bool_as_integer_and_extended_cap_refused_before_reset(self):
        for field,value in [('max_business_ticks',121),('max_business_ticks',True),('original_horizon',120)]:
            manifest=fixtures.hold_profile.profile_manifest();manifest[field]=value
            with self.subTest(field=field,value=value):
                with self.assertRaises(ValueError):self.fixture(runtime_manifest=manifest)


if __name__=='__main__':unittest.main()

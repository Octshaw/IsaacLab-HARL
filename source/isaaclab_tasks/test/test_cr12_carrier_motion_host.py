"""Real canonical lifecycle and controller; explicit analytical CPU devices."""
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
import test_cr12_carrier_motion_runtime as fx
import test_cr12_lifecycle_host as canonical
from _cr12_runtime_support import _json_safe


class HostFixture:
    def __init__(self,directory,*,case=None,missing_factory=False,manifest=None,envelope_motion_profile=None):
        self.base=fx.RuntimeFixture(directory,bind=False,make_control=False)
        b=self.base;self.sim,self.recorder=b.sim,b.recorder
        self.args=SimpleNamespace(device='cpu',output_dir=Path(directory),
            integration_case=fx.profile.PROFILE_NAME if case is None else case)
        self.config=SimpleNamespace(near_m=.01,far_m=10.,horizontal_fov_deg=60.,t_ec=np.eye(4))
        self.resources,self.receive_context={},{}
        self.events=canonical.events.runtime_fixture()
        def setup():
            capture=canonical.camera.OwnedCameraCapture.prepare('/World/FakeCarrierCamera',(4,3),
                context_provider=lambda:self.receive_context,runtime=self.events,max_requests=1,
                integration_mode=True,mobile_single_request=True)
            capture.initialize_off();self.resources['capture']=capture;self.sim.capture=capture
            return dict(scene=b.scene,initial=b.initial,receive_context=self.receive_context,
                mount_aggregate={'count':0,'maximum_position_error_m':0.,'maximum_orientation_error_rad':0.},
                initial_camera={'source':'explicit_CPU_fake_camera'},initial_parameters={})
        def control(context,mobile_manifest):
            return fx.runtime.CarrierMotionControl(context,mobile_manifest,fx.profile.profile_manifest(),
                provider=b.plant.provider(),camera_pose_reader=fx.old.fake_camera_pose_reader)
        self.host=canonical.host_module.CR12IntegrationHost(self.args,None,self.recorder,self.resources,{},self.config,
            setup=setup,session_factory=lambda *a,**k:b.session,mobile_profile=fx.old.mobile.profile_manifest(),
            mobile_control_factory=None if missing_factory else control,
            carrier_motion_profile=fx.profile.profile_manifest() if manifest is None else manifest,
            envelope_motion_profile=envelope_motion_profile)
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


class CarrierHostTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
    def fixture(self,**kwargs):return HostFixture(self.temp.name,**kwargs)
    def assert_live_diagnostic(self,h):
        self.assertIsNone(h.runner);self.assertEqual(h.requests,[]);self.assertEqual(h.deliveries,[])
        self.assertEqual(h.contexts[0].requests_started,0);self.assertEqual(h.session.submissions,0)
        self.assertEqual(h.adapter.history,());self.assertIsNone(h.adapter.pending_result())
        self.assertEqual(h.capture.summary()['lifecycle']['begin_calls'],0)
        self.assertEqual(h.capture.summary()['request_count'],0);self.assertFalse(h.capture.read_updates_enabled())
        self.assertFalse(h.finished);self.assertFalse(h.mobile_control.ready_for_arm)
    def test_one_real_canonical_240_tick_20_block_live_motion_park_prefix(self):
        f=self.fixture();h=f.host;c=h.mobile_control
        controller=h.session.controller_ref;anchor=controller.initial_q.copy();target=h.targets[0].copy()
        rows=[]
        for block in range(1,21):
            receipt=f.step();self.assertEqual(h.total_transitions,block)
            self.assertEqual(receipt.terminal_historical_payload,());self.assert_live_diagnostic(h)
            self.assertEqual(f.base.plant.carrier_view.writes,min(12*block,120))
            if block==10:
                self.assertEqual((c.navigation_ticks,c.hold_ticks,c.hold.samples),(120,0,1))
                self.assertFalse(c.hold.reached)
            if block==19:self.assertFalse(c.window_complete)
            rows.append(dict(ordinary_nonterminal_transition=block,physics_ticks=f.sim.steps,
                after=canonical.host_module.publication_summary(h.domain.current_read_port.read_current()),
                terminal_historical_rows=0,terminal_ack_completed=False,claims=len(h.claims),deliveries=len(h.deliveries)))
        self.assertTrue(c.window_complete);self.assertEqual((c.navigation_ticks,c.hold_ticks,c.hold.samples),(120,120,121))
        self.assertEqual(c.writer.carrier_parking_samples,121)
        self.assertEqual((h.horizon,h.process_transition_limit,h.num_robots,h.num_tasks),(360,360,1,1))
        self.assertEqual((f.sim.steps,f.base.plant.tick,h.partial_block_ticks),(240,242,0))
        self.assertEqual(c.q_ref_freezes,1);self.assertIs(controller,h.session.controller_ref)
        self.assertEqual(controller.generation,240);np.testing.assert_array_equal(controller.initial_q,anchor)
        np.testing.assert_array_equal(h.targets[0],target)
        self.assertIs(c.binding,h.adapter.binding);self.assertEqual(len(h.claims),1)
        state=h.domain.current_read_port.read_current().lifecycle_state
        self.assertEqual(state.ownership.tolist(),[[0]]);self.assertEqual(state.completion_count.tolist(),[[0]])
        self.assertFalse(bool(state.cumulative_failed_pairs.any()))
        self.assertEqual(h.domain.terminal_consumer_port.capture_pending_terminal_artifacts(),())
        from run_cr12_carrier_move_park import preserve_carrier_diagnostic
        preserve_carrier_diagnostic(h,f.recorder,{'profile':fx.profile.profile_manifest(),
            'mobile_profile':fx.old.mobile.profile_manifest()},window_complete=True)
        json.dumps(_json_safe(f.recorder.result),allow_nan=False)
        output=os.environ.get('CR12_CARRIER_CPU_EVIDENCE_DIR')
        if output:
            directory=Path(output)/'fake_complete240';directory.mkdir(exist_ok=False)
            (directory/'result.json').write_text(json.dumps(_json_safe(f.recorder.result),allow_nan=False,indent=2),encoding='utf-8')
            (directory/'carrier_lifecycle_trace.jsonl').write_text(''.join(json.dumps(_json_safe(r),allow_nan=False)+'\n' for r in rows),encoding='utf-8')
            shutil.copyfile(c.raw_path,directory/c.raw_path.name)
            (directory/'evidence_kind.json').write_text(json.dumps(dict(evidence_kind='CPU analytical plant/native arrays and fake Camera; actual canonical/author/control/provider/writer/entry protocol',
                composition='synthetic in-memory core USD; no parser',physics_runtime=False,cuda=False,app_creations=0,
                formal_runtime_qualification=False)),encoding='utf-8')
        with self.assertRaises(Exception):f.step()
        self.assertEqual((f.sim.steps,f.base.plant.carrier_view.writes),(240,120))
    def test_contact_first_failure_has_current_raw_and_no_native_numeric_consumption(self):
        f=self.fixture();h=f.host
        def fault(tick,p):
            if tick==5:h.session.contact_sensor.matrix.array[0,0,0,0]=.10001
        f.sim.step_callback=fault
        with self.assertRaises(fx.old.DriveCheckError) as caught:f.step()
        self.assertEqual(caught.exception.category,'forbidden_contact')
        c=h.mobile_control
        self.assertEqual((f.sim.steps,h.total_transitions,h.partial_block_ticks),(5,0,5))
        self.assertEqual(c.last_fully_guarded_tick,4);self.assertEqual(c.writer.observations,4)
        self.assertEqual(c.actual['clock'][0],7);self.assertIsNotNone(c.actual['carrier'])
        raw=[json.loads(r) for r in c.raw_path.read_text().splitlines()]
        self.assertEqual(len(raw),5);self.assertTrue(raw[-1]['native_sample_current'])
        self.assertEqual(raw[-1]['guard_status']['guard_contact'],'FAIL')
        self.assertEqual(raw[-1]['guard_status']['guard_geometry'],'NOT_RUN')
        reads=c.provider.read_count
        from run_cr12_carrier_move_park import preserve_carrier_diagnostic
        preserve_carrier_diagnostic(h,f.recorder,{},primary_error=caught.exception)
        self.assertEqual(c.provider.read_count,reads);self.assert_live_diagnostic(h)
        self.assertEqual(h.summary()['global_physics_ticks'],5)
    def test_pre_step_failure_is_distinct_unadvanced_attempt(self):
        f=self.fixture();f.step();h=f.host;c=h.mobile_control
        h.run['carrier_path_admission']['source']='explicit test-only corrupt identity'
        with self.assertRaises(Exception):f.step()
        rows=[json.loads(r) for r in c.raw_path.read_text().splitlines()]
        self.assertEqual((f.sim.steps,len(rows)),(12,13))
        self.assertEqual(rows[-1]['record_kind'],'failed_unadvanced_attempt')
        self.assertEqual(rows[-1]['attempted_business_tick'],13)
        self.assertFalse(rows[-1]['physics_occurred']);self.assertFalse(rows[-1]['target_submitted_this_tick'])
    def test_target_submission_failure_before_physics_retains_actual_target_count(self):
        f=self.fixture();h=f.host;c=h.mobile_control
        original=f.base.plant.carrier_view.get_transforms
        def getter():
            if f.base.plant.carrier_view.writes:raise RuntimeError('explicit CPU S2a read failure')
            return original()
        f.base.plant.carrier_view.get_transforms=getter
        with self.assertRaises(Exception):f.step()
        self.assertEqual(f.sim.steps,0);self.assertEqual(c.writer.write_calls,1)
        rows=[json.loads(r) for r in c.raw_path.read_text().splitlines()]
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['record_kind'],'failed_unadvanced_attempt')
        self.assertFalse(rows[0]['physics_occurred']);self.assertTrue(rows[0]['target_submitted_this_tick'])
        self.assertIsNotNone(h.adapter.binding)
    def test_explicit_profile_factory_case_and_mutual_exclusion(self):
        import _cr12_transport_envelope_motion_profile as oldmotion
        for kwargs in ({'case':'normal'},{'missing_factory':True},
                       {'envelope_motion_profile':oldmotion.profile_manifest()}):
            with self.subTest(kwargs=str(kwargs)):
                with tempfile.TemporaryDirectory() as directory:
                    with self.assertRaises(Exception):HostFixture(directory,**kwargs)


if __name__=='__main__':unittest.main()

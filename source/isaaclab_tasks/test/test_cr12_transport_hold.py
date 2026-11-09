"""CPU contracts using the real native writer/controller and synthetic physics.

No Isaac App, torch, CUDA, optimizer or real physics is imported or launched.
"""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np
import test_cr12_mobile_native as nf
import test_cr12_scan_executor as sf

import _cr12_mobile_base as mb
import _cr12_mobile_base_profile as mp
import _cr12_transport_hold as hold
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_runtime_support import DriveCheckError

pc, ex = sf.pc, sf.ex


class Buffer(sf.ArrayTensor):
    def __getitem__(self, key):
        return Buffer(self.value[key])

    def tolist(self):
        return self.value.tolist()


class TestTransportHold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geometry = load_accepted_inputs(nf.URDF)

    def make_control(self, directory, case=hold.C0, initial_q=None):
        fixture = nf.Fixture()
        if initial_q is not None:
            fixture.q = np.asarray(initial_q, dtype=np.float64)
            fixture.state(nf.root_pose(), np.zeros(6))
        session = sf.SessionTests.fixture(self)
        session.args.output_dir = Path(directory)
        session.q = fixture.q.astype(np.float32)
        session.dq = fixture.dq.astype(np.float32)
        session.controller_ref = pc.CommandIntegrator(session.q)
        session.submitted_q = session.controller_ref.previous.tolist()
        session.submitted_dq = [0.] * 6
        fixture.info['colliders'] = copy.deepcopy(self.geometry['colliders'])
        fixture.robot.device = 'cpu'
        fixture.robot._physics_sim_view = SimpleNamespace(update_articulations_kinematic=fixture.sync)
        fixture.robot.data = SimpleNamespace(joint_pos_target=Buffer([session.q]),
                                            joint_vel_target=Buffer([session.dq]))
        for name in ('set_joint_position_target', 'set_joint_velocity_target',
                     'write_data_to_sim', 'update'):
            setattr(fixture.robot, name, mock.Mock())
        session.sim.current_time_step_index, session.sim.current_time = fixture.clock()
        session.robot = fixture.robot
        session.model, session.info = fixture.model, fixture.info
        session.poses = fixture.model.forward(fixture.q, fixture.root)
        session.actual_scanner = pc.scanner_from_ee(session.poses['link_6'])
        session.scene = dict(robot=fixture.robot, info=fixture.info, sim=session.sim)
        session.recorder.result.update(completed_physics_steps=0,
            initialization={'reset_calls': 1, 'baseline_clock': list(fixture.clock())},
            physx_readback={'source': 'synthetic_parameters'})
        session.sample = {}
        state = dict(initialized=True, unique_product_event_count=0, request=None,
            request_count=0, lifecycle={'begin_calls': 0, 'request_resume_calls': 0})
        identity = {'camera': 'synthetic_owned_camera'}
        capture = SimpleNamespace(summary=lambda: copy.deepcopy(state),
            device_identity=lambda: dict(identity), assert_off=mock.Mock(),
            peek_retained_snapshot=lambda: {'errors': []})
        context = SimpleNamespace(session=session, scene=session.scene, capture=capture,
            recorder=session.recorder, requests_started=0,
            run={'initial_camera': {'source': 'synthetic'}, 'mount_aggregate': {'count': 1}})
        manifest = hold.profile_manifest(case, {'kind': 'frozen_cpu_fixture'})
        control = hold.TransportHoldControl(context, mp.profile_manifest(), manifest)
        session.mobile_control = control
        binding = SimpleNamespace(robot_id=0, task_id=0, goal_id='cpu_goal', capture_id='cpu_capture',
                                  summary=lambda: {'kind': 'synthetic_claim'})
        control.begin(binding, control.target)
        return fixture, session, control

    @staticmethod
    def synthetic_step(fixture, session, root=None):
        fixture.step(root=nf.root_pose() if root is None else root)
        session.sim.clock = fixture.clock()
        session.sim.current_time_step_index, session.sim.current_time = fixture.clock()
        session.q, session.dq = fixture.q.astype(np.float32), fixture.dq.astype(np.float32)
        session.poses = fixture.model.forward(fixture.q, fixture.root)

    def test_stationary_writer_full_120_c0_and_c1_preserve_native_guards(self):
        for case in (hold.C0, hold.C1):
            with self.subTest(case=case):
                fixture = nf.Fixture()
                original = nf.native.RootMotionWriter(fixture.provider())
                writer = hold.StationaryWriter(original, nf.root_pose(), case)
                for tick in range(1, 121):
                    if case == hold.C1:
                        token = writer.prepare(nf.root_pose(), reference_twist_w=np.zeros(6),
                                               navigation_tick=tick)
                        writer.submit(token)
                    fixture.step(root=nf.root_pose())
                    result = writer.observe()
                    self.assertEqual(result['record']['mode'], case)
                    self.assertTrue(result['record']['checks_passed'])
                summary = writer.summary()
                self.assertEqual(fixture.tick, 122)
                self.assertEqual(fixture.robot.writes, 0 if case == hold.C0 else 120)
                self.assertEqual(summary['root_write_calls'], fixture.robot.writes)
                self.assertEqual(summary['stationary_diagnostic_observations'], 120)
                self.assertNotIn('hold_no_write_checks', summary)
                self.assertIsNone(summary['mechanism_window'])
                self.assertEqual(summary['provider']['native_reads'], 121)
                for key in ('clock', 'root_tracking', 'root_interval_velocity',
                            'base_native_speed', 'base_actual_increment', 'base_native_acceleration'):
                    self.assertEqual(summary['check_counts'][key], 120)
                for key in ('fk', 'jacobian', 'instantaneous_twist'):
                    self.assertEqual(summary['check_counts'][key], 121)
                self.assertFalse(summary['pending_command'])

    def test_writer_rejects_wrong_intervention_reference_and_missing_submission(self):
        for violation in ('c0_prepare', 'c0_submit', 'c1_moving_reference', 'c1_missing_submit'):
            with self.subTest(violation=violation):
                fixture = nf.Fixture()
                case = hold.C0 if violation.startswith('c0') else hold.C1
                writer = hold.StationaryWriter(nf.native.RootMotionWriter(fixture.provider()), nf.root_pose(), case)
                with self.assertRaises(DriveCheckError):
                    if violation == 'c0_submit':
                        writer.submit(object())
                    elif violation == 'c1_missing_submit':
                        writer.observe()
                    else:
                        writer.prepare(nf.root_pose(.01 if case == hold.C1 else 0),
                                       reference_twist_w=np.zeros(6), navigation_tick=1)
                self.assertEqual(fixture.tick, 2)
                self.assertEqual(fixture.robot.writes, 0)

    def test_writer_native_failure_is_sticky_and_labeled_even_on_c1(self):
        for case in (hold.C0, hold.C1):
            with self.subTest(case=case):
                fixture = nf.Fixture()
                writer = hold.StationaryWriter(nf.native.RootMotionWriter(fixture.provider()), nf.root_pose(), case)
                if case == hold.C1:
                    writer.submit(writer.prepare(nf.root_pose(), reference_twist_w=np.zeros(6), navigation_tick=1))
                fixture.step(root=nf.root_pose(.001))
                with self.assertRaises(pc.PoseCheckError):
                    writer.observe()
                summary = writer.summary()
                self.assertTrue(summary['poisoned'])
                self.assertEqual(summary['first_failure']['mode'], case)
                self.assertFalse(summary['first_failure']['checks_passed'])
                with self.assertRaises(pc.PoseCheckError):
                    writer.observe()
                self.assertEqual(fixture.tick, 3)
                self.assertEqual(summary['provider']['native_reads'], 2)

    def test_stationary_sweep_keeps_original_enclosure_and_frozen_world_goal(self):
        model = pc.KinematicModel.from_derived_urdf(nf.URDF)
        original = mb.MobileBasePlan(model)
        plan = hold.StationaryPlan(original)
        guard = mb.MobileSweptGuard(model, self.geometry['colliders'])
        guard.plan = plan
        reference = original.sample(0)['root_pose']
        np.testing.assert_array_equal(plan.world_goal, original.world_goal)
        records = [guard.check_interval(tick, reference, np.zeros(6)) for tick in (1, 60, 120)]
        for row in records:
            self.assertEqual(row['lower'], records[0]['lower'])
            self.assertEqual(row['upper'], records[0]['upper'])
            self.assertGreater(row['minimum_arm_ground_m'], 1.2)
        self.assertEqual(guard.self_evidence['forbidden_pairs'], 32)
        for violation in ('joint', 'translation', 'rotation'):
            with self.subTest(violation=violation):
                root, q = reference.copy(), np.zeros(6)
                if violation == 'joint': q[4] = mp.TRANSPORT_Q_ERROR_RAD + 1e-6
                elif violation == 'translation': root[0, 3] += .0006
                else: root[:3, :3] = pc.rotation_axis_angle([0, 0, 1], .0011)
                with self.assertRaises(mb.MobileBaseError):
                    guard.check_interval(100, root, q)

    def test_control_constructor_copies_complete_t0_without_extra_native_read(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture, session, control = self.make_control(directory)
            snapshot = copy.deepcopy(control.initial_snapshot)
            self.assertEqual(control.provider.read_count, 1)
            self.assertEqual(fixture.robot.writes, 0)
            self.assertEqual(snapshot['clock'], [2, 2/120])
            self.assertEqual(snapshot['integrator_generation'], 0)
            self.assertEqual(len(snapshot['native_q']), 6)
            self.assertEqual(len(snapshot['root_com_velocity_w']), 6)
            self.assertEqual(len(snapshot['body_link_poses']), 7)
            self.assertEqual(len(snapshot['collider_paths']), 10)
            self.assertIn('cached target', snapshot['target_buffer_provenance'])
            json.dumps(control.diagnostic_summary(), allow_nan=False)
            session.controller_ref._previous[:] = 1
            fixture.robot.data.joint_pos_target.value[:] = 1
            control.actual['q'][:] = 1
            self.assertEqual(control.initial_snapshot, snapshot)

    def test_real_session_transport_reuses_same_integrator_and_submission_order(self):
        for case in (hold.C0, hold.C1):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                fixture, session, control = self.make_control(directory, case, [0, .0005, 0, 0, 0, 0])
                integrator = session.controller_ref
                anchor = integrator.initial_q.copy()
                order = []
                session.robot.set_joint_position_target.side_effect = lambda *a, **k: order.append('position')
                session.robot.set_joint_velocity_target.side_effect = lambda *a, **k: order.append('velocity')
                session.robot.write_data_to_sim.side_effect = lambda: order.append('write_data')
                commit = integrator.commit
                def record_commit(*a):
                    result = commit(*a); order.append('commit'); return result
                submit = control.submit_root
                def record_root():
                    result = submit(); order.append('root_boundary'); return result
                with mock.patch.object(integrator, 'commit', side_effect=record_commit), \
                        mock.patch.object(control, 'submit_root', side_effect=record_root), \
                        mock.patch.object(session.controller, 'compute', side_effect=AssertionError('No transport DLS')):
                    token = session.prepare_tick()
                    self.assertIs(session.controller_ref, integrator)
                    self.assertLess(float(token.dq[1]), 0.)
                    np.testing.assert_array_equal(control.command_input['previous_cmd'], integrator.previous)
                    session.submit_prepared(token)
                self.assertEqual(order, ['position', 'velocity', 'write_data', 'commit', 'root_boundary'])
                np.testing.assert_array_equal(integrator.initial_q, anchor)
                self.assertEqual(integrator.generation, 1)
                self.assertEqual(fixture.robot.writes, int(case == hold.C1))
                session.controller.set_command.assert_not_called()
                before = session.sim.clock
                self.synthetic_step(fixture, session)
                def frames(*args, **kwargs):
                    kwargs['mobile_guard'](session.poses['agv'])
                    return 0., 0., {}
                with mock.patch.object(ex, '_check_frames', side_effect=frames):
                    session.observe_physics(before, session.sim.clock)
                tick = session.finish_tick(False)
                control.after_tick(tick)
                row = json.loads(control.raw_path.read_text().strip())
                self.assertTrue(row['fully_guarded'])
                self.assertTrue(row['native_snapshot_matches_business_tick'])
                self.assertEqual(set(row['guard_status'].values()), {'PASS'})
                self.assertEqual(row['binding'], {'kind': 'synthetic_claim'})
                self.assertEqual(control.diagnostic_summary()['counters']['camera_begin_calls'], 0)
                self.assertFalse(control.ready_for_arm)
                with self.assertRaises(DriveCheckError): control.activate_arm({})

    def test_transport_failure_keeps_failed_tick_once_and_stops_without_next_step(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture, session, control = self.make_control(directory)
            session.submit_prepared(session.prepare_tick())
            before = session.sim.clock
            fixture.q[4] = np.deg2rad(.101)
            self.synthetic_step(fixture, session)
            with self.assertRaises(mb.MobileBaseError) as caught:
                session.observe_physics(before, session.sim.clock)
            control.abort(caught.exception)
            control.abort(caught.exception)
            rows = [json.loads(x) for x in control.raw_path.read_text().splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['business_step'], 1)
            self.assertFalse(rows[0]['transport_constraint_pass'])
            self.assertFalse(rows[0]['fully_guarded'])
            self.assertEqual(rows[0]['guard_status']['guard_geometry'], 'NOT_RUN')
            self.assertEqual(control.diagnostic_summary()['stop_reason'], 'TRANSPORT_GUARD')
            self.assertTrue(control.diagnostic_summary()['diagnostic_evidence_complete'])
            self.assertIsNotNone(control.binding)
            with self.assertRaises(DriveCheckError): control.prepare_tick()
            self.assertEqual(fixture.tick, 3)
            self.assertEqual(fixture.robot.writes, 0)

    def test_contact_failure_does_not_present_previous_native_sample_as_current(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture, session, control = self.make_control(directory)
            session.submit_prepared(session.prepare_tick())
            before = session.sim.clock
            self.synthetic_step(fixture, session)
            session.force = .031  # A prior cached value must not be called a current sample.
            primary = DriveCheckError('contact', 'synthetic current contact failure')
            with mock.patch.object(ex, '_check_contacts', side_effect=primary):
                with self.assertRaises(DriveCheckError) as caught:
                    session.observe_physics(before, session.sim.clock)
            self.assertIs(caught.exception, primary)
            control.abort(primary)
            row = json.loads(control.raw_path.read_text().strip())
            self.assertEqual(row['native_snapshot_clock'][0], 2)
            self.assertFalse(row['native_snapshot_matches_business_tick'])
            self.assertEqual(row['guard_status']['guard_contact'], 'FAIL')
            self.assertIsNone(row['contact_max_force_n'])
            self.assertEqual(control.provider.read_count, 1)
            self.assertEqual(fixture.tick, 3)

    def test_manifest_rejects_numeric_aliases_extra_fields_and_wrong_intervention(self):
        mutations = (
            lambda x: x.update(maximum_business_ticks=120.),
            lambda x: x.update(warm_ticks=True),
            lambda x: x.update(unreviewed=True),
            lambda x: x.update(intervention_id='MOVING'),
            lambda x: x['stationary_root_pose_wxyz'].__setitem__(0, False),
            lambda x: x.update(comparison_contract={}),
        )
        for index, mutate in enumerate(mutations):
            with self.subTest(mutation=index):
                value = hold.profile_manifest(hold.C0, {'frozen': True})
                mutate(value)
                with self.assertRaises(ValueError): hold.validate_manifest(value)

    @staticmethod
    def entry_functions(*names):
        """Compile exact production bodies; replace only their runtime imports."""
        path = nf.ROOT/'scripts/environments/run_cr12_transport_hold.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        namespace = dict(json=json, Path=Path, PROFILE=hold.PROFILE,
            ENTRY='scripts/environments/run_cr12_transport_hold.py', __file__=str(path),
            _startup_observer=None)
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
        return namespace

    def test_entry_keeps_ten_original_d12_blocks_and_no_terminal_or_retry(self):
        for variant in ('complete', 'physical_failure', 'unexpected_terminal', 'cap_overrun', 'setup_engineering_error'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                frozen = {'transport_diagnostic': hold.profile_manifest(hold.C0, {'frozen': True})}
                preflight = output/'preflight.json'
                preflight.write_text(json.dumps(frozen))
                args = SimpleNamespace(output_dir=output, policy_preflight=preflight)
                recorder = SimpleNamespace(result={'completed_physics_steps': 0}, secondary=mock.Mock())
                ports = {key: object() for key in ('current_read_port', 'production_claim_port',
                    'physical_step_admission_port', 'standalone_reset_admission_port',
                    'terminal_consumer_port', 'interstep_fence_read_port')}
                host = SimpleNamespace(domain=SimpleNamespace(**ports), profile=object(), claims=[object()],
                    deliveries=[], finished=False, total_transitions=0,
                    mobile_control=None if variant == 'setup_engineering_error' else object())
                facade = SimpleNamespace(reset=mock.Mock(), read_current=mock.Mock(return_value='ordinary'))
                primary = DriveCheckError('mobile_transport', 'synthetic failure')
                if variant == 'setup_engineering_error':
                    primary = TypeError('synthetic constructor wiring error')
                    facade.reset.side_effect = primary
                def step(*unused):
                    if variant == 'physical_failure':
                        recorder.result['completed_physics_steps'] = 11
                        raise primary
                    host.total_transitions += 1
                    recorder.result['completed_physics_steps'] += 121 if variant == 'cap_overrun' else 12
                    return SimpleNamespace(terminal_historical_payload=(object(),) if variant == 'unexpected_terminal' else ())
                advance = mock.Mock(side_effect=step)
                preserved = mock.Mock()
                modules = {
                    '_cr12_policy_startup_recovery': SimpleNamespace(record_post_app=mock.Mock()),
                    'run_cr12_mobile_base_scan': SimpleNamespace(next_facade_step=advance,
                        preserve_mobile_failure=mock.Mock()),
                    '_cr12_lifecycle_host': SimpleNamespace(CR12IntegrationHost=mock.Mock(return_value=host),
                        EventProfileSynchronousRuntimeCoordinator=mock.Mock(),
                        _compose_event_assignment_runtime_facade=mock.Mock(return_value=facade),
                        publication_summary=lambda value: {'kind': value}),
                }
                namespace = self.entry_functions('run_diagnostic')
                namespace['preserve_diagnostic'] = preserved
                with mock.patch.dict(sys.modules, modules):
                    if variant == 'complete':
                        namespace['run_diagnostic'](args, object(), recorder, {}, {}, {})
                    else:
                        with self.assertRaises((DriveCheckError, RuntimeError, TypeError)) as caught:
                            namespace['run_diagnostic'](args, object(), recorder, {}, {}, {})
                        if variant in ('physical_failure', 'setup_engineering_error'):
                            self.assertIs(caught.exception, primary)
                facade.reset.assert_called_once()
                self.assertEqual(advance.call_count, 10 if variant == 'complete' else 0 if variant == 'setup_engineering_error' else 1)
                if variant == 'complete':
                    self.assertEqual(host.total_transitions, 10)
                    self.assertEqual(recorder.result['completed_physics_steps'], 120)
                    self.assertTrue(preserved.call_args.kwargs['window_complete'])
                    rows = [json.loads(x) for x in (output/'transport_hold_lifecycle_trace.jsonl').read_text().splitlines()]
                    self.assertEqual([r['physics_ticks'] for r in rows], list(range(12, 121, 12)))
                    self.assertTrue(all(r['terminal_historical_rows'] == 0 and not r['terminal_ack_completed'] for r in rows))
                else:
                    self.assertEqual(recorder.result['mobile_stop_reason'], 'STOP_UNCONFIRMED')
                if variant == 'setup_engineering_error':
                    self.assertEqual(recorder.result['transport_diagnostic']['stop_reason'], 'ENGINEERING_ERROR')
                    self.assertFalse(recorder.result['transport_diagnostic']['diagnostic_evidence_complete'])
                self.assertFalse(recorder.result['original_move_scan_pass'])
                self.assertFalse(host.finished)

    def test_entry_preservation_keeps_claim_and_reads_current_only_at_complete_open_boundary(self):
        for complete in (False, True):
            with self.subTest(complete=complete), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                old, output = root/'attempt_02', root/'attempt_03'
                old.mkdir(); output.mkdir()
                (old/'result.json').write_text('{}')
                (old/'mobile_native_ticks.jsonl').write_text('')
                raw = output/'transport_hold_ticks.jsonl'; raw.write_text('')
                value = dict(counters={}, raw_path=str(raw), intervention_id=hold.C0)
                recorder = SimpleNamespace(output_dir=output, result={}, save=mock.Mock())
                reader = mock.Mock(return_value='current_open')
                if not complete: reader.side_effect = AssertionError('No post-failure authority read')
                binding = object()
                host = SimpleNamespace(args=SimpleNamespace(output_dir=output),
                    mobile_control=SimpleNamespace(diagnostic_summary=lambda: copy.deepcopy(value)),
                    total_transitions=10 if complete else 0, claims=[object()], requests=[], deliveries=[],
                    contexts={0: SimpleNamespace(requests_started=0)}, adapter=SimpleNamespace(binding=binding),
                    capture=SimpleNamespace(summary=lambda: {'request_count': 0}),
                    domain=SimpleNamespace(current_read_port=SimpleNamespace(read_current=reader),
                        terminal_consumer_port=SimpleNamespace(capture_pending_terminal_artifacts=lambda: ())))
                namespace = self.entry_functions('preserve_diagnostic')
                modules = {'run_cr12_mobile_base_scan': SimpleNamespace(preserve_mobile_failure=mock.Mock()),
                    '_cr12_lifecycle_host': SimpleNamespace(publication_summary=lambda x: {'kind': x}),
                    '_cr12_transport_hold_analysis': SimpleNamespace(case_from_records=lambda *a, **k: {},
                        compare_aligned_cases=lambda *a: {'status': 'LIMITED', 'aligned_ticks': []})}
                with mock.patch.dict(sys.modules, modules):
                    namespace['preserve_diagnostic'](host, recorder, {}, window_complete=complete)
                self.assertEqual(reader.call_count, int(complete))
                self.assertIs(host.adapter.binding, binding)
                lifecycle = recorder.result['transport_diagnostic']['lifecycle']
                self.assertTrue(lifecycle['retained_binding'])
                self.assertEqual(lifecycle['deliveries'], 0)
                self.assertEqual(lifecycle['capture_requests'], 0)
                self.assertFalse(lifecycle['terminal_ack_completed'])
                self.assertFalse(recorder.result['case_work_pass'])
                self.assertNotIn('aligned_ticks', recorder.result['transport_diagnostic']['initial_comparability'])

    def test_entry_validation_delegates_original_freeze_and_rejects_scope_changes(self):
        for variant in ('valid', 'manual', 'wrong_case', 'wrong_intervention', 'missing_entry', 'diagnostics_off', 'original_rejection'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                path = output/'preflight.json'
                frozen = dict(transport_diagnostic=hold.profile_manifest(hold.C0, {'frozen': True}),
                    direct_input_sha256={'scripts/environments/run_cr12_transport_hold.py': 'bound'},
                    startup_diagnostics={'enabled': True})
                args = SimpleNamespace(integration_case=hold.PROFILE, manual_check=False, policy_preflight=path,
                    output_dir=output, intervention_id=hold.C0, mobile_startup_diagnostics=True)
                if variant == 'manual': args.manual_check = True
                elif variant == 'wrong_case': args.integration_case = mp.PROFILE_NAME
                elif variant == 'wrong_intervention': args.intervention_id = hold.C1
                elif variant == 'missing_entry': frozen['direct_input_sha256'] = {}
                elif variant == 'diagnostics_off': args.mobile_startup_diagnostics = False
                path.write_text(json.dumps(frozen))
                validate = mock.Mock(side_effect=ValueError('original freeze rejected') if variant == 'original_rejection' else None)
                tokens = mock.Mock()
                modules = {'run_cr12_mobile_base_scan': SimpleNamespace(validate_frozen_inputs=validate),
                    '_cr12_policy_startup_recovery': SimpleNamespace(validate_entry_tokens=tokens)}
                namespace = self.entry_functions('validate_case')
                with mock.patch.dict(sys.modules, modules):
                    if variant == 'valid': namespace['validate_case'](args)
                    else:
                        with self.assertRaises(ValueError): namespace['validate_case'](args)
                if variant == 'valid':
                    validate.assert_called_once()
                    tokens.assert_called_once_with(args, frozen)
                else: tokens.assert_not_called()

    def test_shared_capture_actual_options_admit_diagnostic_single_camera_only_explicitly(self):
        import test_cr12_camera_capture as camera_fixture
        path = nf.ROOT/'scripts/environments/run_cr12_single_view_capture.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                        and node.name == '_make_camera_pre_physics')
        expression = next(node for node in ast.walk(function) if isinstance(node, ast.Call)
                          and isinstance(node.func, ast.Attribute) and node.func.attr == 'prepare'
                          and isinstance(node.func.value, ast.Name) and node.func.value.id == 'OwnedCameraCapture')
        code = compile(ast.Expression(body=expression), str(path), 'eval')
        for case, integration, accepted in ((hold.PROFILE, True, True), (mp.PROFILE_NAME, True, True),
                                           ('unknown_case', True, False), ('legacy', False, True)):
            with self.subTest(camera_case=case):
                runtime = camera_fixture.runtime_fixture()
                def prepare(*args, **kwargs):
                    return camera_fixture.capture.OwnedCameraCapture.prepare(*args, runtime=runtime, **kwargs)
                namespace = dict(OwnedCameraCapture=SimpleNamespace(prepare=prepare), copy=copy,
                    args=SimpleNamespace(integration_case=case), camera_integration=integration,
                    camera_request_limit=1, resource_names=None, receive_context={},
                    camera_config=SimpleNamespace(resolution=(4, 3)),
                    recorder=SimpleNamespace(result={'camera_mount': {'camera_prim': '/Camera'}}))
                if not accepted:
                    with self.assertRaises(ValueError): eval(code, namespace)
                else:
                    camera = eval(code, namespace)
                    self.addCleanup(camera.release)
                    summary = camera.summary()
                    self.assertEqual(summary['max_requests'], 1)
                    self.assertEqual(summary['integration_mode'], integration)
                    self.assertEqual(summary['lifecycle']['begin_calls'], 0)
                    self.assertEqual(summary['request_count'], 0)

    def test_stationary_diagnostic_does_not_change_original_moving_plan_or_host_default(self):
        original = mb.MobileBasePlan(nf.Fixture().model)
        self.assertGreater(original.sample(120)['root_pose'][0, 3], .01)
        self.assertEqual(mp.MAX_BUSINESS_TRANSITIONS, 360)
        self.assertEqual(mp.ADMISSION_RESERVE_TICKS, 3132)
        tree = ast.parse((nf.ROOT/'scripts/environments/_cr12_lifecycle_host.py').read_text(encoding='utf-8'))
        host = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'CR12IntegrationHost')
        init = next(node for node in host.body if isinstance(node, ast.FunctionDef) and node.name == '__init__')
        defaults = dict(zip((x.arg for x in init.args.kwonlyargs), init.args.kw_defaults))
        self.assertIsNone(ast.literal_eval(defaults['transport_hold_profile']))
        self.assertIsNone(ast.literal_eval(defaults['mobile_control_factory']))
        path = nf.ROOT/'scripts/environments/_cr12_mobile_startup_diagnostics.py'
        source = ast.parse(path.read_text(encoding='utf-8'))
        bootstrap = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'bootstrap')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observer = mock.Mock()
            factory = mock.Mock(return_value=observer)
            namespace = dict(Path=Path, sys=sys, __file__=str(root/'scripts/environments/diagnostic.py'),
                             StartupDiagnostics=factory)
            exec(compile(ast.Module(body=[bootstrap], type_ignores=[]), str(path), 'exec'), namespace)
            self.assertIsNone(namespace['bootstrap']([]))
            factory.assert_not_called()
            for attempt in ('attempt_01', 'attempt_02', 'attempt_03', 'attempt_04', 'attempt_05'):
                with self.subTest(startup_attempt=attempt):
                    output = root/'logs/scan_assignment/20261010_cr12_native_root_move_scan'/attempt
                    output.mkdir(parents=True)
                    args = ['--mobile-startup-diagnostics', '--output-dir', str(output)]
                    if attempt in ('attempt_01', 'attempt_05'):
                        with self.assertRaises(ValueError): namespace['bootstrap'](args)
                    else:
                        self.assertIs(namespace['bootstrap'](args), observer)
            self.assertEqual(factory.call_count, 3)
        self.assertNotIn('torch', sys.modules)
        self.assertNotIn('omni.kit.app', sys.modules)


if __name__ == '__main__':
    unittest.main()

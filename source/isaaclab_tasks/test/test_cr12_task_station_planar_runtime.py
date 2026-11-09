"""Project owner and native-shaped ports; physics is a declared CPU model only."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))
import test_cr12_mounted_drive_runtime as previous
import _cr12_task_station_planar_contract as c
import _cr12_identifiable_translation_contract as old_contract
from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime
from _cr12_task_station_planar_adapter import TaskStationPlanarNumpyAdapter
from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter
from _cr12_compact_evidence import TrackedDurableJournal, verify_prefix, hydrate_runtime_summary
from _cr12_mounted_drive_capture import COMPARISON_POLICY
from _cr12_mobile_native import interval_twist
import _cr12_pose_control as pc


class Fixture(previous.RealCaptureFixture):
    """One real callback chain and adapter, with analytical synthetic dynamics."""
    def __init__(self, *, phase_model='interval', readonly_handoff=None):
        self.temp = tempfile.TemporaryDirectory(prefix='cr12_task_station_cpu_')
        self.raw_path = Path(self.temp.name)/'probe_trace.jsonl'
        self.journal = TrackedDurableJournal(self.raw_path,
            identity=dict(attempt_index=1, profile=c.CANDIDATE, case_id=c.CASE))
        self.markers, self.intents = [], []
        self.phase_model = phase_model
        self.journal_mutation = None
        self.zero_velocities = False
        self.root_offset = np.zeros(3)
        self.stop_offset = np.zeros(3)
        self.parking_twist_row = None
        self.parking_twist = np.array([.0002, 0., 0., 0., 0., 0.])
        def factory(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE, candidate_contract=c,
                fixture_attempt_id='cpu_attempt_01', readonly_handoff=readonly_handoff,
                evidence_prefix=self.journal.snapshot_prefix,
                stop_intent=lambda reason, **fields: self.intents.append(dict(reason=reason, **copy.deepcopy(fields))),
                lifecycle_mark=lambda event, **fields: self.markers.append(dict(event=event, **copy.deepcopy(fields))))
            runtime = TaskStationPlanarRuntime(**kwargs)
            original = runtime.set_preplay_evidence
            def preplay(snapshot):
                snapshot = copy.deepcopy(snapshot)
                snapshot['context'].update(playing=False)
                snapshot.update(comparison_policy=copy.deepcopy(COMPARISON_POLICY),
                    edit_target_before='CPU_COMPOSITION', edit_target_after='CPU_COMPOSITION',
                    property_setters=0, scene_edits=0)
                return original(snapshot)
            runtime.set_preplay_evidence = preplay
            return runtime
        with patch.object(previous.rt, 'MountedDriveEvidenceRuntime', factory):
            super().__init__()

    def backend(self, runtime):
        with patch.object(previous.legacy, 'MountedNumpyAdapter', TaskStationPlanarNumpyAdapter):
            return previous.legacy.Fixture.backend(self, runtime)

    def sink(self, row):
        sequence = self.journal.write(row)
        self.rows.append(dict(copy.deepcopy(row), journal_sequence=sequence))
        if self.journal_mutation is not None:
            self.journal_mutation(row, self)

    def step(self, twist=None, *, inside=False):
        r, p = self.runtime, self.ports
        r.on_pre(c.H)
        if inside:
            self.demo._on_physics_step(c.H)
        old_root, old_carrier = p.fx.root.copy(), p.fx.carrier_pose.copy()
        if p.carrier.command is not None and not self.no_response:
            p.fx.carrier_pose = p.carrier.command.copy()
        current = old_root if self.no_agv else p.fx.carrier_pose.copy()
        current[:3, 3] += self.root_offset
        relative = 0 if r._initial_post is None else r._post+1-r._initial_post
        if relative > c.TARGET_COUNT:
            p.fx.carrier_pose[:3, 3] += self.stop_offset
            current[:3, 3] += self.stop_offset
        carrier_v = interval_twist(old_carrier, p.fx.carrier_pose, c.H)
        root_v = interval_twist(old_root, current, c.H)
        if self.phase_model == 'endpoint' and relative and r.plan is not None:
            u = min(relative-1, c.N)/c.N
            rate = 30*u*u*(1-u)*(1-u)/(c.N*c.H)
            av = np.r_[np.asarray(r.plan['displacement_vector_agv_world'])*rate,
                0., 0., r.plan['delta_yaw_rad']*rate]
            root_v = av
            carrier_v = np.r_[av[:3]+np.cross(av[3:], p.fx.carrier_pose[:3,3]-current[:3,3]), av[3:]]
        if twist is not None:
            root_v = np.asarray(twist, dtype=float)
        if relative == self.parking_twist_row:
            root_v = self.parking_twist.copy()
        if self.zero_velocities:
            carrier_v = root_v = np.zeros(6)
        p.carrier.velocity = carrier_v
        p.fx.tick += 1
        p.fx.time += c.H
        p.fx.state(current, root_v)
        p.refresh_parameters()
        r.on_post(c.H)
        if not inside:
            self.demo._on_physics_step(c.H)

    def finish(self, *, limit=c.SOURCE_LIMIT):
        while not self.runtime._target_closed and self.runtime._post < limit:
            self.step()
        return self.runtime.summary()

    def close(self):
        self.journal.close()
        self.temp.cleanup()


class TaskStationRuntimeTests(unittest.TestCase):
    def fixture(self, **kwargs):
        value = Fixture(**kwargs)
        self.addCleanup(value.close)
        return value

    def test_new_profile_first_pair_first_p0_and_old_defaults_isolated(self):
        f = self.fixture()
        f.step()
        parameters = [row for row in f.rows if row['event'] == 'native_parameter']
        self.assertEqual({row['getter'] for row in parameters}, {'get_masses', 'get_coms', 'get_inertias'})
        for row in parameters:
            self.assertEqual(row['identity'], f.identity)
            self.assertEqual(row['before_clock'], row['after_clock'])
            self.assertEqual(row['packet']['descriptor']['dtype'], 'float32')
        original = f.runtime.backend.controller
        self.assertEqual(f.runtime.target_attempts, 0)
        f.step()
        self.assertEqual(f.runtime._initial_post, 2)
        self.assertEqual(f.runtime.target_attempts, 1)
        self.assertEqual(f.runtime.plan['targets_xyzw'].shape, (903, 7))
        self.assertEqual(old_contract.SAMPLE_LIMIT, 95)
        self.assertEqual(old_contract.TARGET_COUNT, 83)
        self.assertIs(original, f.runtime.backend.controller)
        for _ in range(6): f.step()
        self.assertIsNone(f.runtime.first_failure, f.runtime.first_failure)
        self.assertEqual(f.runtime._original_pair_count, 7)
        first = next(row for row in f.rows if row['event'] == 'task_station_planar_target_before')
        self.assertEqual(first['stage'], 'IDENTITY')
        self.assertEqual(first['target_index'], 0)
        self.assertEqual(first['expected_consumption_clock'], [3, 3*c.H])
        self.assertFalse(any(key in sys.modules for key in ('torch', 'omni.kit', 'isaacsim')))
        for args in (dict(sample_limit=95), dict(compact_evidence=False)):
            with self.assertRaises(ValueError):
                TaskStationPlanarNumpyAdapter(**args)
        with self.assertRaises(ValueError):
            IdentifiableTranslationNumpyAdapter(sample_limit=1027)

    def assert_complete(self, f, b):
        r = f.runtime
        s = r.summary()
        self.assertIsNone(s['first_failure'], s['first_failure'])
        self.assertEqual(s['status'], c.PASS)
        self.assertEqual(s['target_attempts'], 903)
        self.assertEqual(s['target_returns'], 903)
        self.assertEqual(s['responses'], 903)
        self.assertEqual(s['holds'], 120)
        self.assertEqual(s['physics']['measurement_completed'], 1023)
        self.assertEqual(s['drive_evidence_sample_count'], b+1023)
        self.assertEqual(s['task_station_planar']['original_pair_checks'], b+1022)
        self.assertEqual(s['task_station_planar']['parking']['count'], 121)
        self.assertTrue(s['task_station_planar']['parking']['passed'])
        self.assertEqual(s['task_station_planar']['motion_complete']['row'], 903)
        self.assertEqual(s['task_station_planar']['handoff']['status'], 'READONLY_HANDOFF_EXPORTED')
        self.assertTrue(s['forbidden_runtime_writes_zero'])
        self.assertTrue(s['sequential_contract_complete'])
        self.assertFalse(s['actual_arm_enable'])
        self.assertEqual(r.backend.controller.generation, 0)
        self.assertIsNone(r.backend.q_ref)
        self.assertFalse(any(name.startswith('set_') for name in f.ports.art.calls))
        self.assertEqual(len(r.backend.drive_target_samples), b+1023)
        self.assertLess(len(json.dumps(s)), 1024*1024)
        self.assertNotIn('targets_xyzw', json.dumps(s))
        return s

    def test_fourth_admission_complete_1027_sources_1031_clocks_and_compact_seal(self):
        f = self.fixture()
        for _ in range(3):
            f.step([.0007, 0., 0., 0., 0., 0.])
            self.assertEqual(f.runtime.target_attempts, 0)
        f.step([.0004, 0., 0., 0., 0., 0.])
        self.assertEqual(f.runtime._initial_post, 4, f.runtime.first_failure)
        controller = f.runtime.backend.controller_state()
        f.finish()
        self.assert_complete(f, 4)
        self.assertEqual(f.runtime.backend.controller_state(), controller)
        before = [r for r in f.rows if r['event'] == 'task_station_planar_target_before']
        self.assertEqual([r['target_index'] for r in before], list(range(903)))
        self.assertEqual([r['expected_consumption_clock'][0] for r in before], list(range(5, 908)))
        # Independently allocated invocation buffers need identical argument
        # values; their recorded storage addresses are intentionally not equal.
        for key in ('target', 'indices'):
            self.assertEqual(before[900]['submitted_input'][key], before[901]['submitted_input'][key])
            self.assertEqual(before[901]['submitted_input'][key], before[902]['submitted_input'][key])
        samples = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample']
        self.assertEqual([s['relative_row'] for s in samples[4:]], list(range(1, 1024)))
        events = [r['event'] for r in f.rows]
        self.assertLess(events.index('task_station_planar_motion_complete'), events.index('task_station_planar_parking'))
        self.assertLess(events.index('task_station_planar_handoff'), events.index('probe_sealed'))
        prefix = verify_prefix(f.raw_path, f.runtime.sealed_probe['raw_evidence_ref'])
        hydrated = hydrate_runtime_summary(f.runtime.sealed_probe, prefix['rows'])
        self.assertEqual(len(hydrated['drive_evidence_samples']), 1027)
        for expected in range(1028, 1032):
            f.step()
            self.assertEqual(f.runtime._post, expected)
        self.assertEqual(f.runtime.physics_counts()['drain_completed'], 4)
        self.assertEqual(f.runtime._durable_samples, 1027)
        f.step()
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertTrue(f.runtime.summary()['acquisition_window_complete'])

    def test_analytic_endpoint_velocity_positive_model_and_readonly_preview(self):
        f = self.fixture(phase_model='endpoint')
        f.finish()
        self.assert_complete(f, 2)
        handoff = next(r['evidence'] for r in f.rows if r['event'] == 'task_station_planar_handoff')
        self.assertIn(handoff['preview']['status'], ('ARM_CPU_PREVIEW_ACCEPTED', 'ARM_PREVIEW_REJECTED'))
        self.assertEqual(f.runtime.backend.hold_submissions, 0)

    def test_row903_parking_failure_preserves_motion_and_closes_immediately(self):
        f = self.fixture()
        f.parking_twist_row = 903
        f.finish()
        s = f.runtime.summary()
        self.assertEqual(s['first_failure']['category'], 'FIXED_WINDOW_PARK_NOT_ESTABLISHED', s['first_failure'])
        self.assertEqual(s['task_station_planar']['motion_complete']['status'], 'PASS')
        self.assertEqual(s['task_station_planar']['measurement_rows_complete'], 903)
        self.assertEqual(s['task_station_planar']['parking']['attempted_count'], 1)
        self.assertEqual(s['task_station_planar']['parking']['count'], 0)
        self.assertEqual(s['task_station_planar']['handoff']['status'], 'NOT_ESTABLISHED')
        self.assertEqual(f.runtime._post, 905)
        self.assertEqual(f.runtime.target_attempts, 903)
        last = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample'][-1]
        self.assertEqual(last['status'], 'COMPLETE')
        self.assertFalse(last['parking']['passed'])
        saved = f.runtime._durable_samples
        f.step()
        self.assertEqual(f.runtime._durable_samples, saved)
        self.assertEqual(f.runtime.responses, 903)

    def test_unmet_admission_no_targets_and_native_target_mutation_fail_closed(self):
        f = self.fixture()
        for _ in range(4): f.step([.0007, 0., 0., 0., 0., 0.])
        self.assertEqual(f.runtime.first_failure['category'], 'MOTION_START_ADMISSION_NOT_ESTABLISHED')
        self.assertEqual(f.runtime.target_attempts, 0)
        g = self.fixture()
        g.step()
        g.native_targets['get_dof_position_targets'][0, 0] = .001
        g.step()
        self.assertIsNotNone(g.runtime.first_failure)
        self.assertEqual(g.runtime.target_attempts, 0)

    def test_runtime_actualonly_and_unowned_carrier_ports_reject(self):
        f = self.fixture()
        f.step()
        backend = f.runtime.backend
        for operation in (
                lambda: backend.controller.propose(np.zeros(6), np.zeros(6), np.zeros(6)),
                lambda: backend.controller.commit(None),
                lambda: f.runtime._submit_index(0),
                lambda: backend.submit_carrier_target(np.zeros((1, 7), np.float32), np.array([0], np.uint32))):
            with self.assertRaises(Exception):
                operation()
        self.assertEqual(f.runtime.target_attempts, 0)

    def test_partial_setter_and_durable_sample_failure_keep_prefix_and_release_owner(self):
        for mode in ('setter', 'journal', 'getter'):
            with self.subTest(mode=mode):
                f = self.fixture()
                f.step()
                if mode == 'setter':
                    original = f.ports.carrier.set_kinematic_targets
                    def broken(values, indices):
                        original(values, indices)
                        raise RuntimeError('CPU exception after native-shaped side effect')
                    f.ports.carrier.set_kinematic_targets = broken
                elif mode == 'journal':
                    original = f.runtime._journal
                    def broken(row):
                        if row['event'] == 'mounted_drive_evidence_sample':
                            raise OSError('CPU durable sample write failure')
                        original(row)
                    f.runtime._journal = broken
                else:
                    f.ports.fail_getter = 'get_dof_velocity_targets'
                f.step()
                s = f.runtime.summary()
                self.assertIsNotNone(s['first_failure'])
                self.assertFalse(s['limited_task_station_planar_protocol_pass'])
                self.assertIsNone(f.runtime._seq_owner)
                self.assertFalse(f.runtime._seq_lock.locked())
                self.assertEqual(len(f.stops), 1)
                if mode == 'setter':
                    self.assertEqual((s['target_attempts'], s['target_returns']), (1, 0))
                    self.assertEqual(s['task_station_planar']['target_exceptions'], 1)
                    before = next(r for r in f.rows if r['event'] == 'task_station_planar_target_before')
                    error = next(r for r in f.rows if r['event'] == 'task_station_planar_target_exception')
                    self.assertEqual(error['before_sequence'], before['journal_sequence'])
                    self.assertIsNotNone(f.ports.carrier.command)
                elif mode == 'journal':
                    self.assertEqual(s['evidence_seal_status'], 'EVIDENCE_SEAL_INCOMPLETE')
                    self.assertIsNone(f.runtime.sealed_probe)
                else:
                    partial = next(r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_target_partial')
                    self.assertIsNotNone(partial['position'])
                    self.assertIsNone(partial['velocity'])

    def test_original_source_guards_clock_request_and_controller_are_not_replaced(self):
        for mode in ('time_1ns', 'geometry', 'contact', 'q', 'jacobian', 'request', 'before_request', 'controller'):
            with self.subTest(mode=mode):
                f = self.fixture()
                f.step()
                if mode == 'time_1ns': f.runtime._post_time += 1e-9
                elif mode == 'geometry': f.bad_geometry = True
                elif mode == 'contact': f.ports.contact_views[0].forces[:] = 1.
                elif mode == 'q': f.ports.fx.dq[:] = .3
                elif mode == 'request': f.runtime.request['task_id'] = 1
                elif mode == 'before_request':
                    def changed_request(row, fixture):
                        if row['event'] == 'task_station_planar_target_before':
                            fixture.runtime.request['task_id'] = 1
                    f.journal_mutation = changed_request
                elif mode == 'controller': f.runtime.backend.controller.generation = 1
                else:
                    def corrupt(api, ports):
                        if api == 'get_jacobians': ports.art.values[api][0, 6, 0, 6] += .01
                    f.ports.getter_mutation = corrupt
                f.step()
                self.assertIsNotNone(f.runtime.first_failure, mode)
                self.assertEqual(f.runtime.target_attempts, 0)
                self.assertTrue(f.runtime._target_closed)

    def test_summary_cannot_revisit_native_history_or_prefix(self):
        f = self.fixture()
        f.step(); f.step()
        with (patch.object(f.runtime.backend, 'summary', side_effect=AssertionError('backend revisit')),
              patch.object(f.runtime.backend.provider, 'summary', side_effect=AssertionError('provider revisit')),
              patch.object(f.runtime, '_evidence_prefix', side_effect=AssertionError('prefix revisit'))):
            value = f.runtime.summary()
        self.assertNotIn('drive_evidence_samples', value)
        self.assertNotIn('samples', value['mounted_backend']['drive_target_capture'])
        self.assertEqual(value['compact_metrics']['full_history_summary_build_count'], 0)

    def test_fresh_start_domain_rejection_is_recorded_admission_not_engineering_exception(self):
        f = self.fixture()
        f.ports.fx.carrier_pose[0, 3] = .0006
        f.ports.fx.root[0, 3] = .0006
        for _ in range(4):
            f.step()
        self.assertEqual(f.runtime.target_attempts, 0)
        self.assertEqual(f.runtime.first_failure['category'], 'MOTION_START_ADMISSION_NOT_ESTABLISHED',
            f.runtime.first_failure)
        samples = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample']
        self.assertEqual(len(samples), 4)
        self.assertTrue(all(s['status'] == 'COMPLETE' for s in samples))
        self.assertTrue(all(not s['admission']['passed'] for s in samples))
        self.assertIn('fresh_trajectory_compile', [e['gate'] for e in samples[-1]['admission']['failures']])

    def test_fixed_parking_prefix_first_middle_last_failure_cannot_slide(self):
        # Exercise only the new bounded prefix consumer here; the full native-
        # shaped source/owner chain is covered by the long tests above.
        for failed_row in (903, 963, 1023):
            r = object.__new__(TaskStationPlanarRuntime)
            r._pending_target = None
            r.target_attempts = r.responses = 903
            r._last_target = dict(consumed=True)
            r.baseline = dict(clock=[2, 2*c.H])
            r.parking = dict(passed=False, count=0, attempted_count=0,
                first_clock=None, last_clock=None, first_failure=None, status='NOT_ESTABLISHED')
            r.emit = lambda row: None
            r.clock = lambda: {}
            pose = c.mobile.se2_pose(*c.END_POSE)
            for row in range(903, failed_row+1):
                twist = np.zeros(6)
                if row == failed_row: twist[0] = .0002
                sample = dict(clock=[2+row, (2+row)*c.H],
                    root_pose=pose, root_link_velocity_w=twist,
                    body_poses=dict(agv=pose), body_link_velocity_w=np.zeros((7, 6)),
                    carrier=dict(pose=pose, link_velocity_w=np.zeros(6)))
                if row == failed_row:
                    with self.assertRaisesRegex(Exception, 'Fixed parking sample'):
                        r._record_parking(sample, {}, row)
                else:
                    r._record_parking(sample, {}, row)
            self.assertEqual(r.parking['count'], failed_row-903)
            self.assertFalse(r.parking['passed'])
            with self.assertRaisesRegex(Exception, 'uninterrupted prefix'):
                r._record_parking(sample, {}, failed_row)


if __name__ == '__main__':
    unittest.main(verbosity=2)

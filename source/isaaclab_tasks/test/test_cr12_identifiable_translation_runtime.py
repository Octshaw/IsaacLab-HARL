"""Actual new owner/native ports with explicitly synthetic CPU dynamics only."""
from __future__ import annotations

import copy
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
import _cr12_identifiable_translation_contract as c
from _cr12_identifiable_translation_runtime import IdentifiableTranslationRuntime
from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter
from _cr12_compact_evidence import TrackedDurableJournal, verify_prefix, hydrate_runtime_summary
from _cr12_mounted_drive_capture import COMPARISON_POLICY
from _cr12_mobile_native import interval_twist


class Fixture(previous.RealCaptureFixture):
    def __init__(self, *, phase_model='interval'):
        self.temp = tempfile.TemporaryDirectory(prefix='cr12_translation_cpu_')
        self.raw_path = Path(self.temp.name)/'probe_trace.jsonl'
        self.journal = TrackedDurableJournal(self.raw_path,
            identity=dict(attempt_index=1, profile=c.CANDIDATE, case_id=c.CASE))
        self.markers, self.intents = [], []
        self.phase_model = phase_model
        self.journal_mutation = None
        self.zero_velocities = False
        self.root_offset = np.zeros(3)
        self.stop_offset = np.zeros(3)
        def factory(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE, candidate_contract=c,
                evidence_prefix=self.journal.snapshot_prefix,
                stop_intent=lambda reason, **fields:self.intents.append(dict(reason=reason, **copy.deepcopy(fields))),
                lifecycle_mark=lambda event, **fields:self.markers.append(dict(event=event, **copy.deepcopy(fields))))
            runtime = IdentifiableTranslationRuntime(**kwargs)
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
        with patch.object(previous.legacy, 'MountedNumpyAdapter', IdentifiableTranslationNumpyAdapter):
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
        if relative >= 84:
            p.fx.carrier_pose[:3, 3] += self.stop_offset
            current[:3, 3] += self.stop_offset
        carrier_v = interval_twist(old_carrier, p.fx.carrier_pose, c.H)
        root_v = interval_twist(old_root, current, c.H)
        if self.phase_model == 'endpoint' and relative:
            u = min(relative-1, 80)/80
            carrier_v = root_v = np.array([30*c.D/(c.N*c.H)*u*u*(1-u)*(1-u), 0., 0., 0., 0., 0.])
        if twist is not None:
            root_v = np.asarray(twist, dtype=float)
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

    def finish(self, *, limit=95):
        while not self.runtime._target_closed and self.runtime._post < limit:
            self.step()
        return self.runtime.summary()

    def close(self):
        self.journal.close()
        self.temp.cleanup()


class TranslationRuntimeTests(unittest.TestCase):
    def fixture(self, **kwargs):
        value = Fixture(**kwargs)
        self.addCleanup(value.close)
        return value

    def assert_pass(self, f, baseline=2):
        s = f.runtime.summary()
        self.assertIsNone(s['first_failure'], s['first_failure'])
        self.assertEqual(s['status'], c.PASS)
        self.assertTrue(s['limited_translation_protocol_pass'])
        self.assertEqual(s['physics']['initialization_completed'], baseline)
        self.assertEqual(s['physics']['measurement_completed'], 91)
        self.assertEqual(s['target_attempts'], 83)
        self.assertEqual(s['target_returns'], 83)
        self.assertEqual(s['responses'], 83)
        self.assertEqual(s['holds'], 8)
        self.assertEqual(s['identifiable_translation']['central_rows_passed'], 4)
        self.assertTrue(s['forbidden_runtime_writes_zero'])
        self.assertFalse(s['zero_runtime_target_writes'])
        self.assertFalse(s['parking_qualification'])
        self.assertFalse(s['mechanism_qualification'])
        self.assertTrue(s['sequential_contract_complete'])
        self.assertEqual(f.ports.carrier.calls, 83)
        self.assertFalse(any(name.startswith('set_') for name in f.ports.art.calls))
        self.assertEqual(f.runtime.backend.controller.generation, 0)
        self.assertIsNone(f.runtime.backend.q_ref)
        return s

    def test_real_ports_full_absolute_mapping_exact_repeats_and_compact_prefix(self):
        f = self.fixture()
        f.step()
        controller = f.runtime.backend.controller
        self.assertEqual(f.runtime.target_attempts, 0)
        f.finish()
        s = self.assert_pass(f)
        self.assertIs(controller, f.runtime.backend.controller)
        before = [r for r in f.rows if r['event'] == 'identifiable_translation_target_before']
        self.assertEqual([r['target_index'] for r in before], list(range(83)))
        self.assertEqual([r['expected_consumption_clock'][0] for r in before], list(range(3,86)))
        self.assertEqual(before[80]['submitted_input']['target'], before[81]['submitted_input']['target'])
        self.assertEqual(before[81]['submitted_input']['target'], before[82]['submitted_input']['target'])
        samples = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample']
        self.assertEqual([r['relative_row'] for r in samples[2:]], list(range(1,92)))
        self.assertEqual(s['identifiable_translation']['no_submission_readiness_qualified_observations'], 8)
        self.assertEqual(s['identifiable_translation']['no_submission_readiness_consecutive_pairs'], 7)
        prefix = verify_prefix(f.raw_path, f.runtime.sealed_probe['raw_evidence_ref'])
        self.assertFalse(any(r['event'] == 'probe_sealed' for r in prefix['rows']))
        hydrated = hydrate_runtime_summary(f.runtime.sealed_probe, prefix['rows'])
        self.assertEqual(len(hydrated['drive_evidence_samples']), 93)
        self.assertLess(len(__import__('json').dumps(s)), 1024*1024)
        events = [r['event'] for r in f.rows]
        self.assertLess(events.index('execution_endpoint_state'), events.index('probe_sealed'))
        self.assertLess(events.index('probe_sealed'), events.index('sequential_stop_requested'))
        self.assertEqual(len(f.stops), 1)

    def test_analytic_endpoint_velocity_model_uses_same_real_ports(self):
        f = self.fixture(phase_model='endpoint')
        f.finish()
        self.assert_pass(f)

    def test_fourth_admission_then_95_acquisition_and_99_total_limit(self):
        f = self.fixture()
        for _ in range(3):
            f.step([.0007, 0., 0., 0., 0., 0.])
            self.assertEqual(f.runtime.target_attempts, 0)
        controller = f.runtime.backend.controller
        f.step([.00055, 0., 0., 0., 0., 0.])
        self.assertEqual(f.runtime._initial_post, 4)
        f.finish()
        self.assert_pass(f, 4)
        for expected in range(96,100):
            f.step()
            self.assertEqual(f.runtime._post, expected)
        self.assertIs(controller, f.runtime.backend.controller)
        self.assertEqual(f.runtime.physics_counts()['drain_completed'], 4)
        self.assertTrue(f.runtime.summary()['acquisition_window_complete'])
        f.step()
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertFalse(f.runtime.summary()['limited_translation_protocol_pass'])
        self.assertTrue(f.runtime.summary()['acquisition_window_complete'])

    def test_unmet_budget_stops_at_four_without_any_carrier_call(self):
        f = self.fixture()
        for _ in range(4): f.step([.0007, 0., 0., 0., 0., 0.])
        s = f.runtime.summary()
        self.assertEqual(s['first_failure']['category'], 'MOTION_START_ADMISSION_NOT_ESTABLISHED')
        self.assertEqual(s['target_attempts'], 0)
        self.assertEqual(s['physics']['measurement_completed'], 0)
        f.step()
        self.assertEqual(s['drive_evidence_sample_count'], 4)
        self.assertEqual(f.runtime._durable_samples, 4)

    def test_native_target_or_controller_change_refuses_before_first_target(self):
        for change in ('target', 'controller', 'source'):
            with self.subTest(change=change):
                f = self.fixture(); f.step()
                if change == 'target': f.native_targets['get_dof_position_targets'][0,0] = .001
                elif change == 'controller': f.runtime.backend.controller.generation = 1
                else: f.runtime.preplay_composed_snapshot['joints'][0]['properties']['position_target']['value'] = 1.
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.runtime.target_attempts, 0)
                self.assertTrue(f.runtime._target_closed)

    def test_original_motion_guard_active_before_admission_and_current_raw_saved(self):
        f = self.fixture(); f.step(); f.step([.001, 0., 0., 0., 0., 0.])
        self.assertEqual(f.runtime.target_attempts, 0)
        failure = f.runtime.first_failure
        self.assertEqual(failure['details']['metric'], 'base_linear_acceleration_mps2')
        samples = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample']
        self.assertEqual(samples[-1]['sample']['clock'][0], 2)
        self.assertEqual(samples[-1]['status'], 'PARTIAL')

    def test_one_use_ports_reject_joint_root_and_unscoped_carrier(self):
        f = self.fixture(); f.step(); backend=f.runtime.backend
        for call in (lambda:backend.freeze_q_ref(backend.provider.last_sample),
                lambda:backend.submit_hold(backend.provider.last_sample),
                lambda:backend.controller.propose(np.zeros(6),np.zeros(6),np.zeros(6)),
                lambda:backend.controller.commit(None),
                lambda:backend.robot.root_physx_view.set_root_transforms(None,None),
                lambda:backend.robot.root_physx_view.set_dof_position_targets(None,None),
                lambda:f.runtime.submit(None,None), f.runtime.perform_target):
            with self.assertRaises(Exception): call()
        self.assertEqual(f.ports.carrier.calls, 0)

    def test_carrier_moves_without_agv_and_zero_native_velocity_stop_prefix(self):
        for kind in ('no_agv', 'zero_velocities'):
            with self.subTest(kind=kind):
                f=self.fixture(); f.step(); f.step(); setattr(f,kind,True); f.finish()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertLess(f.runtime.target_attempts,83)
                count=f.ports.carrier.calls; f.step(); self.assertEqual(f.ports.carrier.calls,count)
                self.assertFalse(f.runtime.summary()['limited_translation_protocol_pass'])

    def test_setter_exception_after_side_effect_preserves_attempt_and_before(self):
        f=self.fixture(); f.step()
        raw=f.ports.carrier.set_kinematic_targets
        def broken(values,indices):
            raw(values,indices)
            raise RuntimeError('CPU setter exception after possible native side effect')
        f.ports.carrier.set_kinematic_targets=broken
        f.step(); s=f.runtime.summary()
        self.assertEqual(s['target_attempts'],1); self.assertEqual(s['target_returns'],0)
        self.assertEqual(f.ports.carrier.calls,1)
        self.assertIsNotNone(f.ports.carrier.command)
        self.assertEqual(s['identifiable_translation']['target_exceptions'],1)
        error=next(r for r in f.rows if r['event']=='identifiable_translation_target_exception')
        before=next(r for r in f.rows if r['event']=='identifiable_translation_target_before')
        self.assertEqual(error['before_sequence'],before['journal_sequence'])
        self.assertIsNone(f.runtime._seq_owner); self.assertFalse(f.runtime._seq_lock.locked())
        self.assertEqual(len(f.stops),1)

    def test_persistence_identity_change_before_setter_never_calls_native(self):
        f=self.fixture(); f.step()
        def mutate(row, fixture):
            if row['event']=='identifiable_translation_target_before': fixture.identity['stage_id']+=1
        f.journal_mutation=mutate
        f.step()
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.target_attempts,0)
        self.assertEqual(f.ports.carrier.calls,0)

    def test_unconsumed_last_target_or_missing_stop_interval_never_complete(self):
        for last in (84,92):
            with self.subTest(last_completed=last):
                f=self.fixture()
                for _ in range(last): f.step()
                self.assertFalse(f.runtime.summary()['limited_translation_protocol_pass'])
                f.runtime.abort(category='CPU_BOUNDED_PREFIX_STOP')
                self.assertFalse(f.runtime.summary()['acquisition_window_complete'])

    def test_stop_drift_preserves_pose_prefix_but_protocol_fails(self):
        f=self.fixture()
        for _ in range(85): f.step()
        f.stop_offset[:]=[60e-6,0.,0.]
        f.step()
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.target_attempts,83)
        self.assertFalse(f.runtime.summary()['limited_translation_protocol_pass'])

    def test_serial_thread_migration_true_reentry_and_old_default_isolation(self):
        f=self.fixture(); workers=[previous.legacy.Worker(),previous.legacy.Worker()]
        try:
            workers[0].call(f.step); workers[1].call(f.step)
        finally:
            for worker in workers: worker.close()
        self.assertEqual(f.runtime.target_attempts,1)
        self.assertGreater(f.runtime._seq_migrations,0)
        original=f.runtime._journal
        def nested(row):
            original(row)
            if row['event']=='mounted_drive_target_raw': f.demo._on_physics_step(c.H)
        f.runtime._journal=nested; f.step()
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertFalse(f.runtime.summary()['limited_translation_protocol_pass'])
        old=previous.RealCaptureFixture()
        for _ in range(4): old.step()
        self.assertEqual(old.runtime.summary()['status'],previous.c.PASS)
        self.assertEqual(old.runtime.target_attempts,0)

    def test_summary_does_not_read_native_rehash_or_expand_history(self):
        f=self.fixture(); f.step(); f.step()
        with (patch.object(f.runtime.backend,'summary',side_effect=AssertionError('adapter summary')),
                patch.object(f.runtime.backend.provider,'summary',side_effect=AssertionError('provider reread')),
                patch.object(f.runtime,'_evidence_prefix',side_effect=AssertionError('prefix revisit'))):
            s=f.runtime.summary()
        self.assertNotIn('drive_evidence_samples',s)
        self.assertNotIn('samples',s['mounted_backend']['drive_target_capture'])
        self.assertEqual(s['compact_metrics']['full_history_summary_build_count'],0)

    def test_final_endpoint_failure_preserves_source_without_complete_protocol(self):
        f=self.fixture()
        for _ in range(92): f.step()
        original=f.runtime._endpoint_state_check
        def endpoint(*,phase):
            if phase=='execution_endpoint': f.identity['stage_id']+=1
            return original(phase=phase)
        f.runtime._endpoint_state_check=endpoint
        f.step(); s=f.runtime.summary()
        self.assertIsNotNone(s['first_failure'])
        self.assertFalse(s['execution_endpoint_checked'])
        self.assertFalse(s['acquisition_window_complete'])
        last=[r['evidence'] for r in f.rows if r['event']=='mounted_drive_evidence_sample'][-1]
        self.assertEqual(last['relative_row'],91)
        self.assertEqual(last['status'],'COMPLETE')
        self.assertEqual(last['protocol_status'],'FAIL')
        self.assertEqual(s['identifiable_translation']['measurement_rows_complete'],90)
        self.assertEqual(len(f.stops),1)

    def test_partial_getter_and_journal_failure_are_not_false_response_passes(self):
        for mode in ('getter','journal'):
            with self.subTest(mode=mode):
                f=self.fixture(); f.step()
                if mode=='getter': f.ports.fail_getter='get_dof_velocity_targets'
                else:
                    original=f.runtime._journal
                    def broken(row):
                        if row['event']=='mounted_drive_evidence_sample':
                            raise OSError('CPU failed durable sample write')
                        original(row)
                    f.runtime._journal=broken
                f.step(); s=f.runtime.summary()
                self.assertIsNotNone(s['first_failure'])
                self.assertFalse(s['limited_translation_protocol_pass'])
                self.assertEqual(s['target_attempts'],0)
                self.assertEqual(len(f.stops),1)
                if mode=='journal':
                    self.assertEqual(s['evidence_seal_status'],'EVIDENCE_SEAL_INCOMPLETE')
                    self.assertIsNone(f.runtime.sealed_probe)
                else:
                    partial=next(r for r in f.rows if r['event']=='mounted_drive_target_partial')
                    self.assertIsNotNone(partial['evidence']['position'])
                    self.assertIsNone(partial['evidence']['velocity'])

    def test_no_inferred_step_zero_or_relaxed_clock_and_source_guards(self):
        for mode in ('first2','time_1ns','geometry','contact','q','jacobian'):
            with self.subTest(mode=mode):
                f=self.fixture()
                if mode=='first2': f.runtime.on_pre(c.H); f.runtime.on_post(c.H)
                elif mode=='geometry': f.bad_geometry=True
                elif mode=='q': f.ports.fx.dq[:]=.3
                elif mode in ('time_1ns','contact','jacobian'):
                    f.step()
                    if mode=='time_1ns': f.runtime._post_time+=1e-9
                    elif mode=='contact': f.ports.contact_views[0].forces[:]=1.
                    else:
                        def corrupt(api,ports):
                            if api=='get_jacobians': ports.art.values[api][0,6,0,6]+=.01
                        f.ports.getter_mutation=corrupt
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.runtime.target_attempts,0)

    def test_terminal_failure_markers_are_actual_paired_record_operations(self):
        f=self.fixture(); f.step()
        def failure(values,indices): raise RuntimeError('CPU setter failure')
        f.ports.carrier.set_kinematic_targets=failure
        f.step()
        events=[r['event'] for r in f.markers]
        self.assertEqual(events.count('last_sample_raw_write_begin'),1)
        self.assertEqual(events.count('last_sample_raw_write_return'),1)
        self.assertLess(events.index('last_sample_raw_write_return'),events.index('compact_seal_begin'))


if __name__=='__main__': unittest.main()

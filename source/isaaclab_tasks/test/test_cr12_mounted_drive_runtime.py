"""New diagnostic state machine over actual old ports; synthetic CPU physics only."""
import copy
import unittest
from unittest.mock import patch

import numpy as np

import test_cr12_mounted_transfer_runtime as legacy
import test_cr12_mounted_readiness as previous
import _cr12_mounted_drive_contract as c
import _cr12_mounted_drive_runtime as rt
from _cr12_mounted_readiness_adapter import ReadinessNumpyAdapter


class EvidenceBackendDouble(ReadinessNumpyAdapter):
    """Only the new getter capture is doubled; adapter capture has separate tests."""
    def capture_drive_targets(self, sample, source_snapshot=None):
        self.capture_calls = getattr(self, 'capture_calls', 0) + 1
        if getattr(self, 'partial_failure', False):
            self._emit(dict(event='mounted_drive_target_capture', evidence={
                'status': 'PARTIAL', 'position': {'values': [[1.] * 6]}, 'velocity': None}))
            raise RuntimeError('CPU injected second getter failure')
        return dict(status='COMPLETE', clock=list(sample['clock']),
            position={'values': [[0.] * 6]}, velocity={'values': [[0.] * 6]},
            comparison={'status': getattr(self, 'comparison_status', 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE')})


class Fixture(previous.Fixture):
    def __init__(self, *, real_capture=False):
        self.real_capture = real_capture
        # Patch the original fixture once rather than call its readiness wrapper.
        def factory(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE)
            runtime = rt.MountedDriveEvidenceRuntime(**kwargs)
            snapshot = {'schema': 'CPU_SOURCE_DOUBLE', 'targets': [0.] * 6}
            if self.real_capture:
                from test_cr12_mounted_drive_capture import source_fixture
                from _cr12_mobile_native import _paths
                snapshot = source_fixture()
                snapshot['context'] = dict(phase='STOPPED_PREPLAY', evidence_kind='CPU_SOURCE_DOUBLE')
                self.ports.art.shared_metatype.dof_types = [0] * 6
                paths = _paths(self.ports.art.dof_paths)
                for joint, path in zip(snapshot['joints'], paths):
                    joint['prim_path'] = path
                    for prop in joint['properties'].values(): prop['value'] = 0.0
                self.native_targets = {api: np.zeros((1, 6), dtype=np.float32)
                    for api in ('get_dof_position_targets', 'get_dof_velocity_targets')}
                original_refresh = self.ports.refresh_parameters
                def refresh():
                    original_refresh()
                    self.ports.art.values.update(self.native_targets)
                self.ports.refresh_parameters = refresh
                refresh()
            runtime.set_preplay_evidence(snapshot)
            return runtime
        with patch.object(legacy.rt, 'MountedTransferRuntime', factory):
            legacy.Fixture.__init__(self)

    def backend(self, runtime):
        from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter
        backend_type = DriveEvidenceNumpyAdapter if self.real_capture else EvidenceBackendDouble
        with patch.object(legacy, 'MountedNumpyAdapter', backend_type):
            return legacy.Fixture.backend(self, runtime)


class RealCaptureFixture(Fixture):
    def __init__(self): super().__init__(real_capture=True)


def complete_fixture(*, twist=None, drain=1, stopped=True):
    fixture = Fixture()
    for _ in range(4):
        fixture.step(twist)
    for _ in range(drain):
        fixture.step(twist)
    if stopped:
        fixture.demo.on_simulation_event('STOPPED')
    return fixture


class MountedDriveRuntimeTests(unittest.TestCase):
    def test_actual_adapter_getters_and_runtime_four_sample_integration(self):
        fixture = RealCaptureFixture()
        for _ in range(4): fixture.step([.0002, 0, 0, 0, .0002, 0])
        fixture.step(); fixture.demo.on_simulation_event('STOPPED')
        summary = fixture.runtime.summary()
        self.assertEqual(summary['status'], c.PASS)
        capture = summary['mounted_backend']['drive_target_capture']
        self.assertEqual(capture['attempts'], dict(position=4, velocity=4))
        self.assertEqual(capture['successes'], dict(position=4, velocity=4))
        self.assertEqual([row['clock'][0] for row in capture['samples']], [1, 2, 3, 4])
        self.assertTrue(all(row['comparison']['status'] == 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE'
            for row in capture['samples']))
        self.assertEqual(len([row for row in fixture.rows if row['event'] == 'mounted_drive_target_raw']), 8)
        self.assertFalse(any(name.startswith('set_') for name in fixture.ports.art.calls))
        self.assertTrue(summary['sequential_contract_complete'])

    def test_actual_second_getter_failure_retains_position_prefix(self):
        fixture = RealCaptureFixture(); fixture.step()
        fixture.ports.fail_getter = 'get_dof_velocity_targets'
        fixture.step(); summary = fixture.runtime.summary()
        self.assertIsNotNone(summary['first_failure'])
        self.assertEqual(summary['drive_target_capture_status'], c.PARTIAL)
        capture = summary['mounted_backend']['drive_target_capture']
        self.assertEqual(capture['attempts'], dict(position=2, velocity=2))
        self.assertEqual(capture['successes'], dict(position=2, velocity=1))
        self.assertEqual(capture['samples'][1]['status'], 'PARTIAL')
        self.assertTrue(capture['samples'][1]['position']['valid'])
        self.assertIsNone(capture['samples'][1]['velocity'])
        fixture.step()
        self.assertEqual(len(fixture.runtime.backend.drive_target_samples), 2)

    def test_all_velocity_failures_complete_four_captures_without_writes(self):
        fixture = complete_fixture(twist=[.0002, 0, 0, 0, .0002, 0])
        summary = fixture.runtime.summary()
        self.assertEqual(summary['status'], c.PASS)
        self.assertIsNone(summary['first_failure'])
        self.assertTrue(summary['drive_evidence_complete'])
        self.assertTrue(summary['sequential_guard']['complete'])
        self.assertFalse(summary['readiness_complete'])
        self.assertEqual(summary['readiness_status'], c.NOT_READY)
        self.assertEqual([row['decision']['clock'][0] for row in summary['drive_evidence_samples']], [1, 2, 3, 4])
        self.assertEqual(fixture.runtime.backend.capture_calls, 4)
        self.assertEqual(summary['physics'], dict(started=5, completed=5, pending=0,
            initialization_completed=4, measurement_completed=0, drain_completed=1, total_completed=5))
        self.assertTrue(summary['zero_runtime_target_writes'])
        self.assertIsNone(summary['mounted_backend']['q_ref'])
        self.assertEqual(summary['mounted_backend']['controller_generation'], 0)
        self.assertEqual(summary['target_attempts'], 0)
        self.assertEqual(fixture.ports.carrier.calls, 0)
        self.assertEqual(fixture.ports.fx.robot.writes, 0)

    def test_early_readiness_remains_observation_and_controller_is_unchanged(self):
        fixture = Fixture()
        fixture.step()
        controller = fixture.runtime.backend.controller
        before = copy.deepcopy(fixture.runtime.backend.controller_state())
        fixture.step()
        self.assertTrue(fixture.runtime.readiness.ready)
        self.assertFalse(fixture.runtime.summary()['drive_evidence_complete'])
        fixture.step(); fixture.step()
        summary = fixture.runtime.summary()
        self.assertEqual(summary['status'], c.PASS)
        self.assertEqual(summary['readiness_sample_count'], 4)
        self.assertIs(fixture.runtime.backend.controller, controller)
        self.assertEqual(fixture.runtime.backend.controller_state(), before)
        self.assertFalse(summary['motion_authorized'])
        for name in ('q_ref_frozen_clock', 'target_submitted_clock', 'last_accepted_motion_clock'):
            self.assertIsNone(summary['evidence_clocks'][name])
        for call in (fixture.runtime.perform_target, lambda: fixture.runtime.submit(None, None)):
            with self.assertRaises(rt.ReferenceFailure): call()
        self.assertEqual(fixture.runtime.target_attempts, 0)

    def test_finite_target_difference_does_not_fail_or_rewrite_capture(self):
        fixture = Fixture(); fixture.step()
        fixture.runtime.backend.comparison_status = 'SAMPLED_NATIVE_DRIVE_TARGET_DIFFERENCE_OBSERVED'
        for _ in range(3): fixture.step()
        summary = fixture.runtime.summary()
        self.assertEqual(summary['status'], c.PASS)
        self.assertEqual(summary['drive_evidence_samples'][1]['drive_targets']['comparison']['status'],
            'SAMPLED_NATIVE_DRIVE_TARGET_DIFFERENCE_OBSERVED')

    def test_partial_getter_failure_is_preserved_before_seal_and_no_next_capture(self):
        fixture = Fixture(); fixture.step()
        fixture.runtime.backend.partial_failure = True
        fixture.step()
        summary = fixture.runtime.summary()
        self.assertEqual(summary['drive_target_capture_status'], c.PARTIAL)
        self.assertEqual(summary['drive_evidence_samples'][1]['status'], 'PARTIAL')
        self.assertIn('second getter', summary['drive_evidence_samples'][1]['error']['message'])
        self.assertIsNotNone(summary['first_failure'])
        self.assertTrue(summary['target_gate_closed'])
        fixture.step()
        self.assertEqual(fixture.runtime.backend.capture_calls, 2)
        self.assertEqual(len(fixture.runtime.drive_evidence_samples), 2)
        events = [row['event'] for row in fixture.rows]
        self.assertLess(events.index('mounted_drive_target_capture'), events.index('probe_sealed'))

    def test_first_boundary_must_be_one_and_duplicate_skip_generation_reentry_fail(self):
        for kind in ('first2', 'repeat', 'skip', 'generation', 'reentry'):
            with self.subTest(kind=kind):
                fixture = Fixture()
                if kind == 'first2':
                    fixture.runtime.on_pre(c.H); fixture.runtime.on_post(c.H)
                else:
                    fixture.step()
                if kind == 'repeat':
                    fixture.demo._on_physics_step(c.H)
                else:
                    if kind == 'skip':
                        fixture.runtime.on_pre(c.H); fixture.runtime.on_post(c.H)
                    if kind == 'generation': fixture.identity['generation'] = 2
                    if kind == 'reentry':
                        original = fixture.runtime.geometry_check
                        def reenter(sample):
                            fixture.demo._on_physics_step(c.H)
                            return original(sample)
                        fixture.runtime.geometry_check = reenter
                    fixture.step()
                self.assertIsNotNone(fixture.runtime.first_failure)
                self.assertEqual(fixture.runtime.target_attempts, 0)
                if kind == 'first2': self.assertIsNone(fixture.runtime.backend)

    def test_hard_guards_stop_without_readiness_or_target_promotion(self):
        for kind in ('geometry', 'joint', 'contact', 'jacobian'):
            with self.subTest(kind=kind):
                fixture = Fixture()
                if kind == 'geometry': fixture.bad_geometry = True
                if kind == 'joint': fixture.ports.fx.dq[:] = .3
                if kind == 'contact':
                    original = fixture.runtime.backend_factory
                    def factory(runtime):
                        backend = original(runtime); initialize = backend.initialize
                        def init():
                            result = initialize(); fixture.ports.contact_views[0].forces[:] = 1.; return result
                        backend.initialize = init
                        return backend
                    fixture.runtime.backend_factory = factory
                if kind == 'jacobian':
                    fixture.ports.getter_mutation = lambda name, ports: ports.art.values[name].fill(7) if name == 'get_jacobians' else None
                fixture.step()
                self.assertIsNotNone(fixture.runtime.first_failure)
                self.assertFalse(fixture.runtime.summary()['drive_evidence_complete'])
                self.assertEqual(fixture.runtime.target_attempts, 0)

    def test_drain_up_to_four_never_captures_fifth_and_excess_is_failure(self):
        fixture = complete_fixture(drain=4, stopped=False)
        summary = fixture.runtime.summary()
        self.assertEqual(summary['physics']['drain_completed'], 4)
        self.assertEqual(summary['physics']['total_completed'], 8)
        self.assertEqual(fixture.runtime.backend.capture_calls, 4)
        self.assertEqual(summary['status'], c.PASS)
        fixture.step()
        self.assertIsNotNone(fixture.runtime.first_failure)
        self.assertEqual(fixture.runtime.backend.capture_calls, 4)
        self.assertEqual(fixture.runtime.summary()['physics']['total_completed'], 9)

    def test_serial_thread_migration_and_seal_before_stop_and_cleanup(self):
        fixture = Fixture(); workers = [legacy.Worker(), legacy.Worker()]
        try:
            for index in range(4): workers[index % 2].call(fixture.step)
        finally:
            for worker in workers: worker.close()
        fixture.step(); fixture.demo.on_simulation_event('STOPPED')
        summary = fixture.runtime.summary()
        self.assertTrue(summary['sequential_guard']['complete'])
        self.assertGreater(summary['sequential_guard']['thread_migrations'], 0)
        events = [row['event'] for row in fixture.rows]
        self.assertLess(events.index('probe_sealed'), events.index('sequential_stop_requested'))
        self.assertLess(events.index('sequential_stop_requested'), events.index('source_STOPPED_cleanup'))
        sealed = next(row['probe'] for row in fixture.rows if row['event'] == 'probe_sealed')
        self.assertTrue(sealed['drive_evidence_complete'])
        self.assertFalse(sealed['sequential_contract_complete'])

    def test_original_profile_keeps_fourth_unready_failure_and_early_motion_branch(self):
        fixture = previous.Fixture()
        for _ in range(4): fixture.step([.0002, 0, 0, 0, 0, 0])
        self.assertEqual(fixture.runtime.first_failure['category'], previous.c.NOT_READY)
        fixture = previous.Fixture(); fixture.step(); fixture.step()
        self.assertEqual(fixture.runtime.target_attempts, 1)
        self.assertIsNotNone(fixture.runtime.backend.q_ref)

    def test_window_norms_and_exact_h_are_not_relaxed(self):
        for twist in ([.00008, .00008, 0, 0, 0, 0], [0, 0, 0, .00008, .00008, 0]):
            self.assertFalse(rt.ObservedReadinessWindow().add((1, c.H), twist)['complete_pass'])
        for clock in ((2, 2*c.H), (1, c.H+1e-8), (1, float('nan'))):
            with self.assertRaises(rt.ReferenceFailure): rt.ObservedReadinessWindow().add(clock, np.zeros(6))
        window = rt.ObservedReadinessWindow()
        for index in range(1, 5): window.add((index, index*c.H), np.zeros(6))
        with self.assertRaises(rt.ReferenceFailure): window.add((5, 5*c.H), np.zeros(6))


if __name__ == '__main__': unittest.main()

"""Sixty-sample explicit profile over actual narrow ports and synthetic physics."""
from functools import partial
import unittest
from unittest.mock import patch

import test_cr12_mounted_drive_runtime as previous
import _cr12_mounted_settling_contract as c
from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter
from _cr12_carrier_reference_runtime import ReferenceRuntime


class Fixture(previous.RealCaptureFixture):
    def __init__(self):
        runtime_type = previous.rt.MountedDriveEvidenceRuntime
        def runtime_factory(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE, candidate_contract=c)
            return runtime_type(**kwargs)
        with patch.object(previous.rt, 'MountedDriveEvidenceRuntime', runtime_factory):
            super().__init__()

    def backend(self, runtime):
        adapter = partial(DriveEvidenceNumpyAdapter, sample_limit=60, compact_evidence=True)
        with patch.object(previous.legacy, 'MountedNumpyAdapter', adapter):
            return previous.legacy.Fixture.backend(self, runtime)


def step_ready(fixture, ready):
    fixture.step([0., 0., 0., 0., 0., 0.] if ready else [.0002, 0., 0., 0., .0002, 0.])


class SettlingRuntimeTests(unittest.TestCase):
    def test_sixty_unready_complete_plus_four_drain_then_budget_failure(self):
        fixture = Fixture()
        for _ in range(60): step_ready(fixture, False)
        summary = fixture.runtime.summary()
        self.assertEqual(summary['status'], c.PASS)
        self.assertFalse(summary['readiness_complete'])
        self.assertEqual(summary['readiness_persistence']['ready_sample_count'], 0)
        self.assertEqual(summary['readiness_persistence']['readiness_pair_status'], 'NOT_OBSERVED')
        self.assertTrue(summary['zero_runtime_target_writes'])
        self.assertEqual(summary['physics']['initialization_completed'], 60)
        self.assertEqual(summary['physics']['measurement_completed'], 0)
        for index in range(61, 65):
            fixture.step()
            clock = fixture.runtime.clock()
            self.assertEqual((clock['post_count'], clock['completed_time_s']), (index, index*c.H))
        summary = fixture.runtime.summary()
        self.assertEqual(summary['physics'], dict(started=64, completed=64, pending=0,
            initialization_completed=60, measurement_completed=0, drain_completed=4, total_completed=64))
        self.assertEqual(len(fixture.runtime.drive_evidence_samples), 60)
        self.assertEqual(summary['mounted_backend']['drive_target_capture']['successes'], dict(position=60, velocity=60))
        self.assertTrue(summary['sequential_contract_complete'])
        sealed_statistics = summary['readiness_persistence']
        fixture.runtime.on_pre(c.H)
        self.assertIsNotNone(fixture.runtime.first_failure)
        self.assertEqual(fixture.runtime.physics_counts()['pending'], 1)
        fixture.runtime.on_post(c.H)
        self.assertEqual(fixture.runtime.physics_counts()['total_completed'], 65)
        self.assertEqual(len(fixture.runtime.drive_evidence_samples), 60)
        failed = fixture.runtime.summary()
        self.assertFalse(failed['drive_evidence_complete'])
        self.assertTrue(failed['acquisition_window_complete'])
        self.assertEqual(failed['readiness_persistence'], sealed_statistics)
        self.assertEqual(failed['readiness_persistence_source'], 'sealed_acquisition_window_before_later_failure')

    def test_early_ready_relapse_recovery_and_target_difference_never_promote(self):
        fixture = Fixture(); controller = initial = None
        for index in range(1, 61):
            if index == 20:
                fixture.native_targets['get_dof_position_targets'][0, 3] = .001
            step_ready(fixture, index != 3)
            if index == 1:
                controller = fixture.runtime.backend.controller
                initial = fixture.runtime.backend.controller_state()
            if index == 2:
                self.assertFalse(fixture.runtime.summary()['drive_evidence_complete'])
                self.assertIsNone(fixture.runtime.backend.q_ref)
        summary = fixture.runtime.summary(); statistics = summary['readiness_persistence']
        self.assertEqual(summary['status'], c.PASS)
        self.assertEqual(statistics['first_pair']['pair_confirmed'], 2)
        self.assertEqual(statistics['relapse_after_first_pair']['first_relapse']['index'], 3)
        self.assertEqual(statistics['trailing_ready_run']['sample_count'], 57)
        self.assertEqual(statistics['continuity_to_window_end'], 'FALSE')
        self.assertIs(fixture.runtime.backend.controller, controller)
        self.assertEqual(fixture.runtime.backend.controller_state(), initial)
        self.assertEqual(summary['target_attempts'], 0)
        self.assertFalse(summary['motion_qualification'])
        self.assertTrue(summary['milestone_stop_required'])
        self.assertEqual(summary['mounted_backend']['drive_target_capture']['samples'][19]['comparison']['status'], 'DIFFERENCE_OBSERVED')
        self.assertEqual(fixture.ports.carrier.calls, 0)
        for row in summary['drive_evidence_samples']:
            self.assertNotIn('contacts', row['backend'])
            self.assertNotIn('samples', row['backend']['drive_target_capture'])
            self.assertNotIn('source_snapshot', row['backend']['drive_target_capture'])
        with self.assertRaises(Exception): fixture.runtime.perform_target()
        with self.assertRaises(Exception): fixture.runtime.submit(None, None)

    def test_partial_second_getter_does_not_create_complete_ready_pair(self):
        fixture = Fixture(); fixture.step()
        fixture.ports.fail_getter = 'get_dof_velocity_targets'; fixture.step()
        summary = fixture.runtime.summary(); statistics = summary['readiness_persistence']
        self.assertEqual(statistics['valid_prefix_sample_count'], 1)
        self.assertIsNone(statistics['first_pair'])
        self.assertEqual(statistics['readiness_pair_status'], 'UNKNOWN')
        self.assertFalse(summary['readiness_complete'])
        self.assertIsNone(summary['drive_evidence_samples'][1]['decision']['complete_pass'])
        capture = summary['mounted_backend']['drive_target_capture']
        self.assertEqual(capture['successes'], dict(position=2, velocity=1))
        self.assertTrue(capture['samples'][1]['position']['valid'])
        self.assertIsNone(statistics['trailing_ready_run'])
        self.assertEqual(statistics['continuity_to_window_end'], 'UNKNOWN')

    def test_late_hard_failure_keeps_actual_raw_and_valid_prefix(self):
        fixture = Fixture()
        for _ in range(8): fixture.step()
        fixture.bad_geometry = True; fixture.step()
        summary = fixture.runtime.summary()
        self.assertIsNotNone(summary['first_failure'])
        self.assertEqual(summary['readiness_persistence']['valid_prefix_sample_count'], 8)
        self.assertEqual(summary['readiness_persistence']['continuity_to_window_end'], 'UNKNOWN')
        actual = [row for row in fixture.rows if row['event'] == 'mounted_native_sample'][-1]
        self.assertEqual(actual['sample']['clock'][0], 9)
        failure = next(row for row in fixture.rows if row['event'] == 'mounted_guard_failure')
        self.assertLess(actual['journal_sequence'], failure['journal_sequence'])
        fixture.step()
        self.assertEqual(len(fixture.runtime.drive_evidence_samples), 8)

    def test_serial_migration_sixty_and_reentry_skip_generation_still_rejected(self):
        fixture = Fixture(); workers = [previous.legacy.Worker(), previous.legacy.Worker()]
        try:
            for index in range(60): workers[index % 2].call(fixture.step)
        finally:
            for worker in workers: worker.close()
        fixture.step(); fixture.demo.on_simulation_event('STOPPED')
        summary = fixture.runtime.summary()
        self.assertTrue(summary['sequential_contract_complete'])
        self.assertGreater(summary['sequential_guard']['thread_migrations'], 0)
        self.assertEqual(summary['readiness_persistence']['trailing_ready_run']['span_s'], 59*c.H)
        for kind in ('reentry', 'skip', 'generation'):
            with self.subTest(kind=kind):
                fixture = Fixture()
                for _ in range(5): fixture.step()
                if kind == 'reentry':
                    original = fixture.runtime.geometry_check
                    def reenter(sample): fixture.demo._on_physics_step(c.H); return original(sample)
                    fixture.runtime.geometry_check = reenter
                elif kind == 'skip':
                    fixture.runtime.on_pre(c.H); fixture.runtime.on_post(c.H)
                else: fixture.identity['generation'] = 2
                fixture.step()
                self.assertIsNotNone(fixture.runtime.first_failure)
                self.assertEqual(fixture.runtime.target_attempts, 0)

    def test_old_defaults_remain_four_and_old_readiness_still_controls_its_own_motion(self):
        fixture = previous.RealCaptureFixture()
        for _ in range(4): step_ready(fixture, False)
        self.assertEqual(fixture.runtime.summary()['status'], previous.c.PASS)
        self.assertEqual(fixture.runtime.sample_limit, 4)
        self.assertEqual(fixture.runtime.backend.sample_limit, 4)
        self.assertEqual(fixture.runtime._physics_limits()['total_physics'], 8)
        self.assertEqual(ReferenceRuntime._physics_limits(None), dict(total_physics=13, drain_physics=4, init_physics=4))
        old = previous.previous.Fixture(); old.step(); old.step()
        self.assertEqual(old.runtime.target_attempts, 1)
        self.assertIsNotNone(old.runtime.backend.q_ref)
        self.assertEqual((c.LIMITS['playing_updates'], c.LIMITS['playing_s']), (240, 120))


if __name__ == '__main__': unittest.main()

"""Actual passive runtime/adapter raw review with explicit synthetic physics ports."""
import copy
import unittest
from unittest.mock import patch

import test_cr12_mounted_transfer_supervisor as old
import test_cr12_mounted_drive_runtime as ports
import _cr12_mounted_drive_capture as capture
import _cr12_mounted_drive_supervision as drive
import _cr12_mounted_settling_contract as c
import _cr12_mounted_settling_supervision as h


class SettlingFixture(ports.RealCaptureFixture):
    def __init__(self):
        actual = ports.rt.MountedDriveEvidenceRuntime
        def runtime(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE, candidate_contract=c)
            return actual(**kwargs)
        with patch.object(ports.rt, 'MountedDriveEvidenceRuntime', runtime):
            super().__init__()
        snapshot = self.runtime.preplay_composed_snapshot
        snapshot['context']['playing'] = False
        snapshot.update(edit_target_before='CPU_LAYER', edit_target_after='CPU_LAYER',
            property_setters=0, scene_edits=0, comparison_policy=copy.deepcopy(capture.COMPARISON_POLICY))
        for joint in snapshot['joints']:
            joint.update(state_api_valid=True, drive_api_valid=True)
            for name, prop in joint['properties'].items():
                prop.update(valid=True, name='CPU_SCHEMA_' + name, type_name='float')
        next(row for row in self.rows if row['event'] == 'mounted_preplay_composed_evidence')['evidence'] = copy.deepcopy(snapshot)
        self.index = 0

    def backend(self, runtime):
        actual = capture.DriveEvidenceNumpyAdapter
        def adapter(*args, **kwargs):
            return actual(*args, sample_limit=60, compact_evidence=True, **kwargs)
        with patch.object(capture, 'DriveEvidenceNumpyAdapter', adapter):
            return super().backend(runtime)

    def step(self):
        self.index += 1
        ready = 9 <= self.index <= 15 or self.index >= 31
        if self.index >= 20:
            self.native_targets['get_dof_position_targets'][0, 2] = .25
        return super().step(None if ready else [.0002, 0, 0, 0, 0, 0])


class SettlingSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.helper = old.MountedTransferSupervisorTests()
        self.helper.setUp()
        self.addCleanup(self.helper.doCleanups)

    def records(self, factory=SettlingFixture, count=60):
        return self.helper.records(fixture_factory=factory, callback_count=count, candidate_contract=c)

    def test_sixty_raw_samples_recompute_relapse_tail_and_target_change_without_motion(self):
        _, entry, outer, fixture = self.records()
        checked = h.raw_checks(entry, old.s.attempt_path(2), shared=old.s)
        self.assertTrue(checked['complete'], checked)
        stats = checked['readiness_persistence']
        self.assertEqual(stats['first_pair']['pair_start'], 9)
        self.assertEqual(stats['first_pair']['pair_confirmed'], 10)
        self.assertEqual(stats['relapse_after_first_pair']['first_relapse']['index'], 16)
        self.assertEqual(stats['longest_ready_sample_count'], 30)
        self.assertEqual(stats['trailing_ready_run']['start_index'], 31)
        self.assertAlmostEqual(stats['trailing_ready_run']['span_s'], 29*c.H, places=12)
        self.assertEqual(stats['continuity_to_window_end'], 'FALSE')
        targets = checked['native_target_constancy']
        self.assertFalse(targets['constant_sampled_targets'])
        self.assertEqual(targets['first_target_change']['clock'][0], 20)
        self.assertEqual(targets['scalar_comparison_count'], 720)
        self.assertEqual(checked['target_evidence']['successes'], dict(position=60, velocity=60))
        self.assertEqual(checked['target_evidence']['comparison_status'], 'DIFFERENCE_OBSERVED')
        self.assertFalse(checked['motion_qualification'])
        self.assertTrue(checked['milestone_stop_required'])
        self.assertEqual(entry['runtime']['physics']['initialization_completed'], 60)
        self.assertEqual(entry['runtime']['physics']['measurement_completed'], 0)
        self.assertEqual(entry['runtime']['physics']['drain_completed'], 1)
        with patch.object(h, 'read_prior', return_value=True), patch.object(h, 'raw_checks', return_value=checked):
            completed = h.completion_checks(entry, outer, old.s.attempt_path(2), shared=old.s)
        self.assertTrue(all(completed['checks'].values()), completed['checks'])
        self.assertTrue(completed['role_aware_closeout']['advance_allowed'])
        # A missing final sample cannot be replaced by the drain callback.
        rows = copy.deepcopy(fixture.rows)
        rows.remove(next(r for r in rows if r['event'] == 'mounted_drive_evidence_sample' and r['clock']['post_count'] == 60))
        self.helper.a.save(old.s.attempt_path(2), entry, outer, rows)
        self.assertFalse(h.raw_checks(entry, old.s.attempt_path(2), shared=old.s)['complete'])
        # A later close failure must not erase the already sealed sixty samples.
        fixture.runtime.fail(ports.rt.ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE',
            'CPU injected post-capture close failure'), where='app_close')
        failed = dict(entry, runtime=fixture.runtime.summary())
        self.helper.a.save(old.s.attempt_path(2), failed, outer, fixture.rows)
        after = h.raw_checks(failed, old.s.attempt_path(2), shared=old.s)
        self.assertFalse(after['complete'])
        self.assertTrue(after.get('acquisition_window_complete'), after)
        self.assertTrue(after['readiness_persistence']['window_complete'])
        self.assertEqual(after['readiness_persistence']['valid_prefix_sample_count'], 60)

    def test_partial_second_getter_retains_legal_prefix_and_unknown_future(self):
        class Partial(SettlingFixture):
            def step(self):
                if self.index == 3:
                    self.ports.fail_getter = 'get_dof_velocity_targets'
                return super().step()
        _, entry, _, _ = self.records(Partial, 4)
        checked = h.raw_checks(entry, old.s.attempt_path(2), shared=old.s)
        self.assertFalse(checked['complete'])
        self.assertTrue(checked['valid_failure_prefix'], checked)
        self.assertTrue(checked['zero_runtime_target_writes'])
        stats = checked['readiness_persistence']
        self.assertEqual(stats['valid_prefix_sample_count'], 3)
        self.assertEqual(stats['first_invalid_sample']['clock'][0], 4)
        self.assertIsNone(stats['trailing_ready_run'])
        self.assertEqual(stats['continuity_to_window_end'], 'UNKNOWN')

    def test_default_four_contract_and_new_limits_are_separate(self):
        self.assertEqual(drive.interval_contract()['callback_limit'], 4)
        self.assertEqual(h.interval_contract()['callback_limit'], 60)
        self.assertEqual(c.LIMITS['total_physics'], 64)
        self.assertEqual(c.LIMITS['drain_physics'], 4)
        self.assertEqual((c.LIMITS['playing_updates'], c.LIMITS['playing_s']), (240, 120))
        samples = [dict(clock=(i, i*c.H), root_link_velocity_w=[0]*6) for i in range(1, 61)]
        rows, ready = drive._readiness_rows(samples, candidate_contract=c)
        self.assertTrue(ready)
        self.assertTrue(rows[-1]['capture_window_complete'])
        self.assertFalse(rows[3]['capture_window_complete'])
        self.assertTrue(all(row['other_admission_pass'] for row in rows))
        for stamp in range(1, 65):
            self.assertLessEqual(abs(stamp*c.H-(stamp-1)*c.H-c.H), c.TIME_TOLERANCE_S)
        value = h.outcome({}, dict(advance_allowed=True, all_owned_processes_exited=True,
            transfer_validation=dict(complete=True, readiness_complete=False)))
        self.assertTrue(value['milestone_stop_required'])
        self.assertFalse(value['motion_qualification'])


if __name__ == '__main__':
    unittest.main()

"""Targeted raw-review, evidence/physics separation and new ledger CPU checks."""
import copy
import unittest
from unittest.mock import patch

import test_cr12_mounted_transfer_supervisor as old
import _cr12_mounted_drive_supervision as h
import _cr12_mounted_drive_contract as c


class DriveEvidenceSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.helper = old.MountedTransferSupervisorTests()
        self.helper.setUp()
        self.addCleanup(self.helper.doCleanups)

    def records(self, *, unready=False, difference=False, source_unknown=False):
        from test_cr12_mounted_drive_runtime import RealCaptureFixture
        class Inputs(RealCaptureFixture):
            def __init__(self):
                super().__init__()
                from _cr12_mounted_drive_capture import COMPARISON_POLICY
                snapshot = self.runtime.preplay_composed_snapshot
                snapshot['context']['playing'] = False
                snapshot.update(edit_target_before='CPU_LAYER', edit_target_after='CPU_LAYER',
                    property_setters=0, scene_edits=0, comparison_policy=copy.deepcopy(COMPARISON_POLICY))
                for joint in snapshot['joints']:
                    joint.update(state_api_valid=True, drive_api_valid=True)
                    for name, prop in joint['properties'].items():
                        prop.update(valid=True, name='CPU_SCHEMA_' + name, type_name='float')
                if source_unknown:
                    snapshot['joints'][0]['properties']['state_position'].update(value=None, classification='MISSING_VALUE')
                next(row for row in self.rows if row['event'] == 'mounted_preplay_composed_evidence')['evidence'] = copy.deepcopy(snapshot)
            def step(self):
                if difference:
                    self.ports.art.values['get_dof_position_targets'][0, 2] = .25
                return super().step([.0002, 0, 0, 0, 0, 0] if unready else None)
        return self.helper.records(fixture_factory=Inputs, callback_count=4, candidate_contract=c)

    def test_readiness_false_and_difference_are_both_valid_capture(self):
        for unready, difference in ((True, False), (False, False), (True, True)):
            with self.subTest(unready=unready, difference=difference):
                _, entry, _, _ = self.records(unready=unready, difference=difference)
                checked = h.raw_checks(entry, old.s.attempt_path(2), shared=old.s)
                self.assertTrue(checked['complete'], checked)
                self.assertEqual(checked['readiness_complete'], not unready)
                self.assertEqual(checked['target_evidence']['comparison_status'],
                    'DIFFERENCE_OBSERVED' if difference else 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE')
                self.assertTrue(checked['zero_runtime_target_writes'])
                self.assertEqual(entry['runtime']['physics']['measurement_completed'], 0)
                self.assertIsNone(entry['runtime']['mounted_backend']['q_ref'])

    def test_unknown_composed_state_is_not_declared_complete_source(self):
        _, entry, _, _ = self.records(source_unknown=True)
        checked = h.raw_checks(entry, old.s.attempt_path(2), shared=old.s)
        self.assertTrue(checked['complete'], checked)
        self.assertFalse(checked['target_evidence']['preplay_source_complete'])

    def test_raw_tampering_cannot_be_hidden_by_success_summaries(self):
        _, entry, outer, fixture = self.records()
        for kind in ('target', 'mapping', 'dtype', 'clock', 'attempt', 'controller', 'readiness', 'write', 'drain'):
            with self.subTest(kind=kind):
                rows, bad = copy.deepcopy(fixture.rows), copy.deepcopy(entry)
                def one(event): return next(r for r in rows if r.get('event') == event)
                if kind == 'target':
                    one('mounted_drive_target_sample')['evidence']['position']['packet']['values'][0][0] = .3
                elif kind == 'mapping':
                    one('mounted_drive_target_sample')['evidence']['native_mapping_metadata']['native_types'][0] = 1
                elif kind == 'dtype':
                    one('mounted_drive_target_raw')['evidence']['packet']['descriptor']['dtype'] = 'float64'
                elif kind == 'clock':
                    one('mounted_drive_target_success')['clock'][0] = 2
                elif kind == 'attempt':
                    rows.remove(one('mounted_drive_target_attempt'))
                elif kind == 'controller':
                    one('mounted_drive_evidence_sample')['evidence']['controller']['generation'] = 1
                elif kind == 'readiness':
                    one('mounted_drive_evidence_sample')['evidence']['decision']['angular_speed_rps'] = 9.
                elif kind == 'write':
                    bad['runtime']['mounted_backend']['calls']['articulation.set_dof_position_targets'] = 1
                else:
                    bad['runtime']['physics']['initialization_completed'] = 3
                    bad['runtime']['physics']['drain_completed'] = 2
                self.helper.a.save(old.s.attempt_path(2), bad, outer, rows)
                checked = h.raw_checks(bad, old.s.attempt_path(2), shared=old.s)
                self.assertFalse(checked['complete'], checked)
                self.assertTrue(checked['errors'])

    def test_completion_uses_capture_not_readiness_or_match_and_keeps_closeout_separate(self):
        _, entry, outer, _ = self.records(unready=True, difference=True)
        with patch.object(h, 'read_prior', return_value=True):
            checked = h.completion_checks(entry, outer, old.s.attempt_path(2), shared=old.s)
        self.assertTrue(all(checked['checks'].values()), checked)
        self.assertTrue(checked['role_aware_closeout']['advance_allowed'], checked)
        broken = dict(outer, all_owned_processes_exited=False, remaining_owned_pids=[12345])
        with patch.object(h, 'read_prior', return_value=True):
            checked = h.completion_checks(entry, broken, old.s.attempt_path(2), shared=old.s)
        self.assertTrue(checked['protocol_records']['complete'])
        self.assertFalse(checked['role_aware_closeout']['advance_allowed'])

    def test_independent_three_app_budget_and_complete_capture_stop(self):
        frozen = dict(recovery_reason=dict(kind='bounded_drive_evidence'))
        with patch.object(h, 'read_prior', return_value=True):
            h.admit_case(1, frozen, {}, shared=old.s)
            for index, state in ((2, {}), (4, {}), (1, {1: dict(events=['reserved'])})):
                with self.subTest(index=index), self.assertRaises(ValueError):
                    h.admit_case(index, frozen, state, shared=old.s)
        for ready in (False, True):
            for comparison in ('SAMPLED_NATIVE_TARGETS_MATCH_SOURCE', 'DIFFERENCE_OBSERVED'):
                closed = dict(advance_allowed=True, all_owned_processes_exited=True,
                    transfer_validation=dict(complete=True, readiness_complete=ready,
                        target_evidence=dict(comparison_status=comparison)))
                value = h.outcome({}, closed)
                self.assertTrue(value['milestone_stop_required'])
                self.assertTrue(value['diagnostic_success'])
                self.assertFalse(value['motion_qualification'])
                self.assertFalse(value['mounted_short_pose_observed'])

    def test_hard_or_unsupported_failure_is_not_success_or_recovery_permission(self):
        for category in ('MOBILE_NATIVE', 'PHYSICS_GUARD', 'MOUNTED_BACKEND_NOT_ESTABLISHED',
                'NATIVE_DRIVE_TARGET_API_UNSUPPORTED'):
            value = h.outcome(dict(runtime=dict(first_failure=dict(category=category, type='RuntimeError'))),
                dict(advance_allowed=False, all_owned_processes_exited=True))
            self.assertFalse(value['diagnostic_success'])
            self.assertTrue(value['milestone_stop_required'])
        value = h.outcome(dict(runtime=dict(first_failure=dict(category='UNCLASSIFIED_EXCEPTION', type='KeyError'))),
            dict(advance_allowed=False, all_owned_processes_exited=True))
        self.assertFalse(value['milestone_stop_required'])
        value = h.outcome({}, dict(all_owned_processes_exited=True, stage_names=['app_constructor_begin'],
            app_ready_event=None, advance_allowed=False))
        self.assertTrue(value['constructor_recovery_eligible'])
        self.assertFalse(value['milestone_stop_required'])


if __name__ == '__main__':
    unittest.main()

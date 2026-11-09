"""New-profile ownership, recovery and raw tamper rejection; CPU only."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'scripts/environments'), str(Path(__file__).parent)]
import _cr12_identifiable_translation_contract as c
import _cr12_identifiable_translation_supervision as h
import _cr12_role_aware_closeout as roles
import supervise_cr12_mounted_identifiable_translation as entry
import supervise_cr12_carrier_poisson_reference as shared
import _cr12_compact_closeout_contract as old
from test_cr12_compact_closeout_supervision import private_cleanup
import test_cr12_compact_closeout_supervision as compact_ports
import test_cr12_mounted_transfer_supervisor as ports
import test_cr12_identifiable_translation_runtime as live
import _cr12_mounted_drive_capture as capture


def actual_records(test, *, mode='complete'):
    helper = ports.MountedTransferSupervisorTests()
    helper.setUp(); test.addCleanup(helper.doCleanups)
    configuration = json.loads((ports.R / 'mounted_transfer_scene_fixture_02.json').read_text(
        encoding='utf-8'))['configuration']
    original_writer = live.TrackedDurableJournal
    original_preplay = live.IdentifiableTranslationRuntime.set_preplay_evidence
    def writer(path, *, identity):
        return original_writer(path, identity=dict(identity, attempt=str(Path(path).parent.resolve())))
    def preplay(runtime, snapshot):
        snapshot = copy.deepcopy(snapshot)
        for joint in snapshot['joints']:
            joint.update(state_api_valid=True, drive_api_valid=True)
            for name, prop in joint['properties'].items():
                prop.update(valid=True, name='CPU_SCHEMA_' + name, type_name='float')
        return original_preplay(runtime, snapshot)
    class Live(live.Fixture):
        def sink(self, row):
            if self.journal.snapshot_prefix()['last_sequence'] == 0:
                self.journal.write(dict(event='carrier_scene_configuration', configuration=configuration))
            super().sink(row)
            if row['event'] == 'probe_sealed':
                (self.raw_path.parent / 'probe_result.json').write_text(json.dumps(row['probe']), encoding='utf-8')
        def step(self):
            if mode == 'original_guard' and self.runtime._post == 1:
                return super().step([.001, 0, 0, 0, 0, 0])
            if mode == 'unadmitted':
                return super().step([.0007, 0, 0, 0, 0, 0])
            relative = 0 if self.runtime._initial_post is None else self.runtime._post+1-self.runtime._initial_post
            if mode == 'central' and 37 <= relative <= 40:
                self.root_offset[0] -= .00056*(relative-36)*c.H
            if mode == 'tail' and relative >= 84:
                self.stop_offset[0] = 7e-6*(relative-83)
            return super().step()
    with patch.object(live, 'TrackedDurableJournal', writer), patch.object(
            live.IdentifiableTranslationRuntime, 'set_preplay_evidence', preplay):
        frozen, result, outer, fixture = helper.records(fixture_factory=Live,
            callback_count=93 if mode in ('complete', 'tail') else 42 if mode == 'central' else 2 if mode == 'original_guard' else 4,
            candidate_contract=c)
    test.addCleanup(fixture.close)
    return fixture.raw_path.parent, result, outer, fixture


class IdentifiableTranslationSupervisionTests(unittest.TestCase):
    def test_failure_timing_option_keeps_old_default_and_every_present_call_pair(self):
        old_test = compact_ports.CompactCloseoutSupervisorTests()
        old_test.setUp(); self.addCleanup(old_test.doCleanups)
        attempt, result, outer = old_test.records()
        self.assertTrue(h.compact.timing_checks(result, outer, attempt)['complete'])
        trace = attempt / 'entry_trace.jsonl'
        rows = [json.loads(line) for line in trace.read_text(encoding='utf-8').splitlines()]
        pruned = [r for r in rows if r['phase'] not in
            ('last_sample_raw_write_begin', 'last_sample_raw_write_return')]
        trace.write_text(''.join(json.dumps(r)+'\n' for r in pruned), encoding='utf-8')
        self.assertFalse(h.compact.timing_checks(result, outer, attempt)['complete'])
        self.assertTrue(h.compact.timing_checks(result, outer, attempt, require_final_sample=False)['complete'])
        one_sided = [r for r in rows if r['phase'] != 'last_sample_raw_write_return']
        trace.write_text(''.join(json.dumps(r)+'\n' for r in one_sided), encoding='utf-8')
        self.assertFalse(h.compact.timing_checks(result, outer, attempt, require_final_sample=False)['complete'])
        missing_stop = [r for r in pruned if r['phase'] != 'timeline_stop_return']
        trace.write_text(''.join(json.dumps(r)+'\n' for r in missing_stop), encoding='utf-8')
        self.assertFalse(h.compact.timing_checks(result, outer, attempt, require_final_sample=False)['complete'])

    def test_actual_full_runtime_rehydrates_packets_targets_and_all_91_responses(self):
        attempt, result, outer, fixture = actual_records(self)
        reviewed = h.raw_checks(result, attempt, shared=shared)
        self.assertTrue(reviewed['complete'], reviewed)
        self.assertEqual(reviewed['admission_completed'], 2)
        self.assertEqual(reviewed['counts']['target_attempts'], 83)
        self.assertEqual(reviewed['counts']['consumed_targets'], 83)
        self.assertEqual(len(reviewed['rows']), 91)
        self.assertEqual(reviewed['old_readiness_stop_observations'], 8)
        self.assertEqual(reviewed['old_readiness_stop_consecutive_pairs'], 7)
        self.assertTrue(reviewed['zero_forbidden_writes'])
        self.assertEqual(reviewed['fixed_window_native_velocity_compatibility_status'], 'PASS')
        self.assertLess(len(json.dumps(result['runtime'])), 1048576)
        decoded = h.hydrate(result, attempt)
        before = next(r for r in decoded['raw_rows'] if r.get('event') == 'identifiable_translation_target_before')
        before['submitted_input']['target'][0][0] += .001
        with self.assertRaises(ValueError):
            h._submission_checks(decoded['raw_rows'],
                c.compile_trajectory(reviewed['compiled_plan']['B0_xyzw'], reviewed['compiled_plan']['A0_pose']),
                2, [r for r in decoded['raw_rows'] if r.get('event') == 'mounted_drive_evidence_sample'])
        wrong = copy.deepcopy(result)
        wrong['runtime']['identifiable_translation']['consumed_targets'] = 82
        self.assertFalse(h.raw_checks(wrong, attempt, shared=shared)['complete'])
        raw = fixture.raw_path.read_bytes()
        fixture.raw_path.write_bytes(raw.replace(b'FrontendNumpy', b'FrontendWrong', 1))
        self.assertFalse(h.raw_checks(result, attempt, shared=shared)['complete'])

    def test_original_guard_failure_keeps_native_sample_and_recomputes_physical_stop(self):
        attempt, result, outer, fixture = actual_records(self, mode='original_guard')
        reviewed = h.raw_checks(result, attempt, shared=shared)
        self.assertFalse(reviewed['complete'])
        self.assertTrue(reviewed['compact_seal_verified'], reviewed)
        self.assertTrue(reviewed['valid_failure_prefix'], reviewed)
        self.assertTrue(reviewed['physical_decision_obtained'], reviewed)
        self.assertEqual(reviewed['partial_source_clock'][0], 2)
        self.assertEqual(reviewed['last_good_clock'][0], 1)
        self.assertEqual(reviewed['observed_target_attempts'], 0)
        self.assertTrue(any(f['gate'] == 'original_base_motion' for f in reviewed['first_physical_failure']['failures']))
        outcome = h.outcome(result, dict(outer, transfer_validation=reviewed,
            advance_allowed=False, all_owned_processes_exited=True, remaining_owned_pids=[]))
        self.assertTrue(outcome['milestone_stop_required'])
        self.assertFalse(outcome['engineering_recovery_eligible'])

    def test_four_unadmitted_samples_stop_without_any_submission(self):
        attempt, result, outer, fixture = actual_records(self, mode='unadmitted')
        reviewed = h.raw_checks(result, attempt, shared=shared)
        self.assertFalse(reviewed['complete'])
        self.assertTrue(reviewed['valid_failure_prefix'], reviewed)
        self.assertTrue(reviewed['physical_decision_obtained'], reviewed)
        self.assertEqual(reviewed['counts']['target_attempts'], 0)
        self.assertEqual(reviewed['motion_start_admission_status'], 'NOT_ESTABLISHED')

    def test_measured_central_and_last_tail_failures_preserve_separate_prefixes(self):
        for mode, row, status in (('central', 40, 'fixed_window_native_velocity_compatibility_status'),
                                  ('tail', 91, 'no_submission_observation_status')):
            with self.subTest(mode=mode):
                attempt, result, outer, fixture = actual_records(self, mode=mode)
                reviewed = h.raw_checks(result, attempt, shared=shared)
                self.assertFalse(reviewed['complete'])
                self.assertTrue(reviewed['valid_failure_prefix'], reviewed)
                self.assertTrue(reviewed['physical_decision_obtained'], reviewed)
                self.assertEqual(reviewed['first_physical_failure']['row'], row)
                self.assertEqual(reviewed[status], 'FAIL')
                self.assertEqual(reviewed['counts']['measurement_rows_complete'], row-1)
                self.assertEqual(reviewed['counts']['target_attempts'], min(row, 83))
                if mode == 'tail':
                    self.assertEqual(reviewed['carrier_target_consumption_status'], 'PASS')
                    self.assertEqual(reviewed['fixed_window_native_velocity_compatibility_status'], 'PASS')

    def test_explicit_profile_uses_independent_budget_and_old_defaults_stay(self):
        keys = ('RECOVERY_MODE', 'NATIVE_MODE', 'FABRIC_MODE', 'EXEC_MODE', 'SEQ_MODE',
            'TRANSFER_MODE', 'MOUNTED_MODE', 'OUTPUT', 'CANDIDATE', 'LIMITS', 'LEDGER_SCHEMA', 'RECOVERY_ROLES')
        saved = {key: getattr(shared, key) for key in keys}
        try:
            self.assertIs(entry.configure(), shared)
            self.assertIs(shared.transfer_helpers(), h)
            self.assertEqual((shared.app_limit(), shared.cumulative_tree_limit()), (3, 2700))
            self.assertEqual((shared.LIMITS['init_physics'], shared.LIMITS['measurement_intervals'],
                shared.LIMITS['drain_physics'], shared.LIMITS['total_physics']), (4, 91, 4, 99))
            self.assertEqual((shared.LIMITS['playing_updates'], shared.LIMITS['playing_s']), (240, 120))
            self.assertEqual(shared.RECOVERY_ROLES, {c.CASE})
            self.assertFalse(shared.capture_supported())
            shared.configure_compact_closeout()
            self.assertEqual((shared.LIMITS['init_physics'], shared.LIMITS['measurement_intervals'],
                shared.LIMITS['total_physics']), (4, 0, 8))
            self.assertIs(shared.transfer_helpers().contract, old)
        finally:
            for key, value in saved.items():
                setattr(shared, key, value)

    def test_only_explicit_new_candidate_can_use_private_cleanup(self):
        value = dict(candidate=c.CANDIDATE, source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',
            source_exit_cleanup=private_cleanup())
        self.assertTrue(roles.source_cleanup_returned(value))
        self.assertFalse(roles.source_cleanup_returned(dict(value, candidate='unreviewed_motion')))
        missing = copy.deepcopy(value)
        del missing['source_exit_cleanup']['preconditions']['owner_absent']
        self.assertFalse(roles.source_cleanup_returned(missing))

    def test_physical_decision_stops_while_engineering_and_constructor_recovery_are_explicit(self):
        outer = dict(advance_allowed=False, all_owned_processes_exited=True, remaining_owned_pids=[],
            transfer_validation=dict(complete=False, source_samples=2, physical_decision_obtained=True))
        self.assertTrue(h.outcome({}, outer)['milestone_stop_required'])
        self.assertFalse(h.outcome({}, outer)['engineering_recovery_eligible'])
        broken = dict(runtime=dict(first_failure=dict(type='KeyError', category='UNCLASSIFIED_EXCEPTION')))
        repairable = dict(outer, transfer_validation={})
        self.assertFalse(h.outcome(broken, repairable)['milestone_stop_required'])
        self.assertTrue(h.outcome(broken, repairable)['engineering_recovery_eligible'])
        core_left = dict(repairable, all_owned_processes_exited=False, remaining_owned_pids=[1])
        self.assertTrue(h.outcome(broken, core_left)['milestone_stop_required'])
        constructor = dict(repairable, stage_names=['app_constructor_begin'], app_ready_event=None)
        self.assertTrue(h.outcome({}, constructor)['constructor_recovery_eligible'])
        self.assertTrue(h.outcome({}, dict(outer, advance_allowed=True))['milestone_stop_required'])

    def test_new_outcome_projects_independent_target_comparison_without_changing_readiness(self):
        outer = dict(advance_allowed=True, all_owned_processes_exited=True, remaining_owned_pids=[],
            transfer_validation=dict(complete=True, native_target_evidence=dict(
                comparison_status='SAMPLED_NATIVE_TARGETS_MATCH_SOURCE'),
                old_readiness_stop_observations=2, old_readiness_stop_consecutive_pairs=0))
        projected = h.outcome({}, outer)
        self.assertEqual(projected['comparison_status'], 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE')
        self.assertFalse(projected['readiness_established'])
        self.assertFalse(projected['parking_qualification'])
        self.assertEqual(h.drive.outcome({}, outer)['comparison_status'], 'COMPARISON_UNKNOWN')
        for status in ('SAMPLED_NATIVE_TARGETS_DIFFER_FROM_SOURCE', 'COMPARISON_UNKNOWN'):
            with self.subTest(status=status):
                other = copy.deepcopy(outer)
                other['transfer_validation']['native_target_evidence']['comparison_status'] = status
                self.assertEqual(h.outcome({}, other)['comparison_status'], status)
        missing = copy.deepcopy(outer)
        del missing['transfer_validation']['native_target_evidence']
        self.assertEqual(h.outcome({}, missing)['comparison_status'], 'COMPARISON_UNKNOWN')

    def test_new_carrier_allowance_never_allows_joint_or_state_writes(self):
        backend = dict(q_ref=None, controller_generation=0, hold_submissions=0,
            simulation_views_created=0, physics_steps=0, root_pose_writes=0,
            root_velocity_writes=0, joint_state_writes=0, parameter_writes=0,
            calls={'carrier.set_kinematic_targets_hook': 83})
        runtime = dict(mounted_backend=backend, source_calls=dict(create=1, tensor_start=1, target=0))
        self.assertTrue(h.forbidden_write_checks(runtime, []))
        for field in ('root_pose_writes', 'root_velocity_writes', 'joint_state_writes', 'parameter_writes',
                      'controller_generation', 'hold_submissions'):
            with self.subTest(field=field):
                bad = copy.deepcopy(runtime); bad['mounted_backend'][field] = 1
                with self.assertRaises(ValueError): h.forbidden_write_checks(bad, [])
        for api in ('articulation.set_dof_position_targets', 'articulation.set_dof_velocity_targets',
                    'carrier.apply_forces', 'carrier.set_transforms'):
            with self.subTest(api=api):
                bad = copy.deepcopy(runtime); bad['mounted_backend']['calls'][api] = 1
                with self.assertRaises(ValueError): h.forbidden_write_checks(bad, [])
        with self.assertRaises(ValueError):
            h.forbidden_write_checks(runtime, [dict(event='mounted_q_ref_frozen')])


if __name__ == '__main__':
    unittest.main()

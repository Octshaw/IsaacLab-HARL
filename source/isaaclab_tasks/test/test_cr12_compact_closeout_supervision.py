"""Compact integrity, unchanged native guards, and strict owned-closeout projection."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'scripts/environments'), str(Path(__file__).parent)]
import test_cr12_mounted_transfer_supervisor as ports
import test_cr12_mounted_drive_runtime as runtime_ports
import _cr12_mounted_drive_capture as capture
import _cr12_compact_closeout_contract as c
import _cr12_compact_closeout_supervision as h
import _cr12_compact_evidence as compact
import _cr12_role_aware_closeout as roles
import _cr12_mounted_settling_supervision as settling
import supervise_cr12_compact_closeout as wrapper


def private_cleanup():
    return dict(schema='cr12_private_source_exit_v1', mode=c.SOURCE_EXIT_MODE,
        status='RETURNED', subscriptions_released=True, source_views_released=True,
        tensor_restore_returned=True, tensor_api_released=True,
        fabric_restore='NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT', original_on_shutdown_called=False,
        preconditions=dict(simulation_stopped=True, owner_absent=True, target_gate_closed=True,
            immediate_app_exit=True, fabric_enabled=False))


class Fixture(runtime_ports.RealCaptureFixture):
    def __init__(self):
        actual = runtime_ports.rt.MountedDriveEvidenceRuntime
        def factory(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE, candidate_contract=c)
            return actual(**kwargs)
        with patch.object(runtime_ports.rt, 'MountedDriveEvidenceRuntime', factory):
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

    def backend(self, runtime):
        actual = capture.DriveEvidenceNumpyAdapter
        def factory(*args, **kwargs):
            return actual(*args, sample_limit=4, compact_evidence=True, **kwargs)
        with patch.object(capture, 'DriveEvidenceNumpyAdapter', factory):
            return super().backend(runtime)

    def step(self):
        self.native_targets['get_dof_position_targets'][0, 2] = .25
        return super().step([.0002, 0, 0, 0, 0, 0])


class CompactCloseoutSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.helper = ports.MountedTransferSupervisorTests()
        self.helper.setUp()
        self.addCleanup(self.helper.doCleanups)

    def records(self):
        frozen, entry, outer, fixture = self.helper.records(fixture_factory=Fixture,
            callback_count=4, candidate_contract=c)
        old_attempt = ports.s.attempt_path(2)
        attempt = self.helper.root / 'compact_derived'
        attempt.mkdir()
        writer = compact.TrackedDurableJournal(attempt / 'probe_trace.jsonl',
            identity=dict(attempt=str(attempt.resolve()), profile=c.CANDIDATE))
        sealed = None
        for original in fixture.rows:
            row = copy.deepcopy(original)
            row.pop('journal_sequence', None)
            if row['event'] == 'probe_sealed':
                sealed = compact.project_runtime_summary(row['probe'], writer.snapshot_prefix())
                row['probe'] = sealed
            writer.write(row)
        entry = dict(entry, runtime=compact.project_runtime_summary(entry['runtime'], writer.snapshot_prefix()),
            sealed_probe=sealed, source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',
            source_exit_cleanup=private_cleanup(), app_close_started=True,
            first_stop_request_monotonic_seconds=1., compact_recording_failures=[])
        writer.close()
        outer['stage_names'] = [*(outer.get('stage_names') or []), 'app_close_begin']
        for name in ('preflight.json', 'process_roles.jsonl', 'force_events.jsonl'):
            if (old_attempt / name).exists():
                (attempt / name).write_bytes((old_attempt / name).read_bytes())
        for name, value in (('result.json', entry), ('probe_result.json', sealed)):
            (attempt / name).write_text(json.dumps(value), encoding='utf-8')
        phases = ('stop_intent', 'last_sample_raw_write_begin', 'last_sample_raw_write_return',
            'compact_seal_begin', 'probe_write_begin', 'probe_write_return', 'compact_seal_return',
            'main_stop_received', 'timeline_stop_begin', 'timeline_stop_return',
            'source_STOPPED_cleanup_begin', 'source_STOPPED_cleanup_return', 'STOPPED_observed',
            'closing_summary_begin', 'closing_summary_return', 'source_on_shutdown_begin',
            'source_views_release_begin', 'source_views_release_return', 'tensor_restore_begin',
            'tensor_restore_return', 'fabric_restore_skipped', 'source_on_shutdown_return', 'app_close_call_begin')
        # Explicit CPU lifecycle ports; these do not claim native App coverage.
        (attempt / 'entry_trace.jsonl').write_text(''.join(json.dumps(dict(event='closeout_timing',
            phase=phase, monotonic_seconds=float(index+2), pid=outer['target_pid'], python_thread_id=1,
            native_thread_id=1, owner_active=False, evidence_kind='CPU_LIFECYCLE_PORT')) + '\n'
            for index, phase in enumerate(phases)), encoding='utf-8')
        return attempt, entry, outer

    def test_compact_reconstruction_replays_raw_guards_and_rejects_tampering(self):
        attempt, entry, outer = self.records()
        checked = h.raw_checks(entry, attempt, shared=ports.s)
        self.assertTrue(checked['complete'], checked)
        self.assertFalse(checked['readiness_complete'])
        self.assertEqual(checked['target_evidence']['comparison_status'], 'DIFFERENCE_OBSERVED')
        self.assertEqual(checked['native_target_constancy']['scalar_comparison_count'], 48)
        self.assertTrue(checked['zero_runtime_target_writes'])
        with patch.object(h, 'read_prior', return_value=True):
            final = h.completion_checks(entry, outer, attempt, shared=ports.s)
        self.assertTrue(all(final['checks'].values()), final['checks'])
        self.assertTrue(final['role_aware_closeout']['advance_allowed'], final['role_aware_closeout'])
        bad_mark = dict(entry, compact_recording_failures=[dict(phase='app_close_call_begin', status='EVIDENCE_SEAL_INCOMPLETE')])
        with patch.object(h, 'read_prior', return_value=True):
            bad_final = h.completion_checks(bad_mark, outer, attempt, shared=ports.s)
        self.assertFalse(bad_final['checks']['compact_recording_clean'])
        self.assertFalse(bad_final['role_aware_closeout']['advance_allowed'])
        timings = attempt / 'entry_trace.jsonl'
        original_timings = timings.read_text(encoding='utf-8')
        timings.write_text('\n'.join(line for line in original_timings.splitlines()
            if 'timeline_stop_return' not in line) + '\n', encoding='utf-8')
        self.assertFalse(h.timing_checks(entry, outer, attempt)['complete'])
        timings.write_text(original_timings, encoding='utf-8')
        self.assertLess((attempt / 'result.json').stat().st_size, 1048576)
        self.assertLess((attempt / 'probe_result.json').stat().st_size, 1048576)
        for corruption in ('wrong_attempt', 'broken_reference', 'missing_field'):
            with self.subTest(corruption=corruption):
                bad = copy.deepcopy(entry)
                if corruption == 'wrong_attempt':
                    bad['runtime']['raw_evidence_ref']['identity']['attempt'] += '_foreign'
                elif corruption == 'broken_reference':
                    bad['runtime']['raw_evidence_ref']['byte_end'] -= 1
                else:
                    del bad['runtime']['physics']
                self.assertFalse(h.raw_checks(bad, attempt, shared=ports.s)['complete'])
        path = attempt / 'probe_trace.jsonl'
        original = path.read_bytes()
        path.write_bytes(original.replace(b'FrontendNumpy', b'FrontendWrong', 1))
        self.assertFalse(h.raw_checks(entry, attempt, shared=ports.s)['complete'])

    def test_actual_compact_runtime_writer_reconstructs_original_numeric_contract(self):
        import test_cr12_compact_closeout_runtime as live
        configuration = json.loads((ports.R / 'mounted_transfer_scene_fixture_02.json').read_text(
            encoding='utf-8'))['configuration']
        original_writer = live.TrackedDurableJournal
        original_preplay = live.CompactMountedDriveRuntime.set_preplay_evidence
        def writer(path, *, identity):
            return original_writer(path, identity=dict(identity, attempt=str(Path(path).parent.resolve())))
        def preplay(runtime, snapshot):
            snapshot = copy.deepcopy(snapshot)
            snapshot['context']['playing'] = False
            snapshot.update(edit_target_before='CPU_LAYER', edit_target_after='CPU_LAYER',
                property_setters=0, scene_edits=0, comparison_policy=copy.deepcopy(capture.COMPARISON_POLICY))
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
        with patch.object(live, 'TrackedDurableJournal', writer), patch.object(
                live.CompactMountedDriveRuntime, 'set_preplay_evidence', preplay):
            _, entry, _, fixture = self.helper.records(fixture_factory=Live,
                callback_count=4, candidate_contract=c)
        self.addCleanup(fixture.close)
        checked = h.raw_checks(entry, fixture.raw_path.parent, shared=ports.s)
        self.assertTrue(checked['complete'], checked)
        self.assertTrue(checked['compact_seal_verified'])
        self.assertEqual(checked['target_evidence']['successes'], dict(position=4, velocity=4))
        self.assertEqual(entry['runtime']['compact_metrics']['full_history_summary_build_count'], 0)
        self.assertNotIn('drive_evidence_samples', entry['runtime'])
        self.assertLess(len(json.dumps(entry['runtime'])), 1048576)

    def test_private_cleanup_is_explicit_and_old_core_force_never_passes(self):
        entry = dict(candidate=c.CANDIDATE, source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',
            source_exit_cleanup=private_cleanup(), simulation_stop_requested=True,
            simulation_stop_returned=True, simulation_stopped_event_observed=True,
            runtime=dict(stopped_event_observed=True), sealed_probe=dict(last_observed={}))
        self.assertTrue(roles.sealed_stop_evidence(entry))
        for field in ('subscriptions_released', 'source_views_released', 'tensor_restore_returned', 'tensor_api_released'):
            with self.subTest(field=field):
                bad = copy.deepcopy(entry)
                del bad['source_exit_cleanup'][field]
                self.assertFalse(roles.sealed_stop_evidence(bad))
        self.assertFalse(roles.sealed_stop_evidence(dict(entry, candidate='old_profile')))
        self.assertTrue(roles.sealed_stop_evidence(dict(entry, candidate='old_profile', source_on_shutdown_returned=True)))
        prior = h.PRIOR
        outer = h.read_json(prior / 'supervisor_result.json')
        frozen = h.read_json(prior / 'preflight.json')
        facts = roles.summarize_closeout(entry, outer, outer['owned_process_exit_records'],
            h.read_rows(prior / 'process_roles.jsonl'), policy=frozen['closeout_policy'],
            helper_images=frozen['helper_images'], experiment_pass=True)
        self.assertEqual(facts['core_exit_status'], 'FAIL')
        self.assertTrue(facts['forced_termination_any'])
        self.assertFalse(facts['advance_allowed'])

    def test_new_repair_scope_and_budget_do_not_reopen_old_sixty_window(self):
        outer = dict(advance_allowed=False, all_owned_processes_exited=True, remaining_owned_pids=[],
            transfer_validation=dict(complete=True, readiness_samples=4, readiness_complete=False))
        value = h.outcome({}, outer)
        self.assertFalse(value['milestone_stop_required'])
        self.assertTrue(value['engineering_recovery_eligible'])
        self.assertFalse(value['motion_qualification'])
        self.assertTrue(h.outcome({}, dict(outer, advance_allowed=True))['milestone_stop_required'])
        self.assertTrue(settling.outcome({}, outer)['milestone_stop_required'])
        self.assertTrue(h.outcome(dict(runtime=dict(first_failure=dict(category='MOBILE_NATIVE'))), outer)['milestone_stop_required'])
        names = ('RECOVERY_MODE', 'NATIVE_MODE', 'FABRIC_MODE', 'EXEC_MODE', 'SEQ_MODE', 'TRANSFER_MODE',
            'MOUNTED_MODE', 'OUTPUT', 'CANDIDATE', 'LIMITS', 'LEDGER_SCHEMA', 'RECOVERY_ROLES')
        saved = {key: getattr(ports.s, key) for key in names}
        try:
            wrapper.configure()
            self.assertEqual((ports.s.app_limit(), ports.s.cumulative_tree_limit()), (3, 2700))
            self.assertEqual((ports.s.LIMITS['init_physics'], ports.s.LIMITS['total_physics']), (4, 8))
            self.assertEqual((ports.s.LIMITS['playing_updates'], ports.s.LIMITS['playing_s']), (60, 30))
            self.assertIs(ports.s.transfer_helpers(), h)
            self.assertFalse(ports.s.capture_supported())
            ports.s.configure_mounted_settling()
            self.assertEqual((ports.s.LIMITS['init_physics'], ports.s.LIMITS['total_physics']), (60, 64))
        finally:
            for key, value in saved.items():
                setattr(ports.s, key, value)

    def test_live_owned_remainder_skips_heavy_postprocessing_and_preserves_actual_exits(self):
        attempt = self.helper.root / 'live_remainder'
        attempt.mkdir()
        result = dict(case_id=c.CASE, candidate=c.CANDIDATE, elapsed_seconds=57.5,
            all_owned_processes_exited=False, remaining_owned_pids=[77], process_created=True,
            owned_process_exit_records=[dict(pid=77, creation_filetime=123456, actual_exit_code=259),
                dict(pid=78, creation_filetime=123457, actual_exit_code=124)],
            forced_termination_any=True, force_events=[dict(event='request', pid=78,
                creation_filetime=123457, exit_code_requested=124)], supervisor_errors=[])
        original_records = copy.deepcopy(result['owned_process_exit_records'])
        original_force = copy.deepcopy(result['force_events'])
        frozen = dict(candidate=c.CANDIDATE, limits=c.LIMITS)
        ledger = dict(attempt_index=2, case_id=c.CASE, run_role=c.CASE, preflight_sha256='CPU_ONLY')
        hashes = []
        actual_sha = ports.s.owned.sha
        def small_hash(path):
            hashes.append(Path(path))
            self.assertEqual(Path(path), attempt / 'supervisor_result.json')
            return actual_sha(path)
        with patch.object(ports.s, 'append_ledger') as append, patch.object(ports.s.owned, 'sha', small_hash), \
                patch.object(ports.s, 'completion_checks', side_effect=AssertionError('heavy raw reconstruction')), \
                patch.object(ports.s, 'validate_hashes', side_effect=AssertionError('heavy frozen hashes')), \
                patch.object(ports.s.owned, 'read_entry_result', side_effect=AssertionError('entry read')):
            code = ports.s.compact_remainder_closeout(attempt, 2, frozen, result,
                elapsed_prior=20., ledger_common=ledger)
        self.assertEqual(code, 1)
        self.assertEqual(result['owned_process_exit_records'], original_records)
        self.assertEqual(result['force_events'], original_force)
        self.assertEqual(result['remaining_owned_pids'], [77])
        self.assertEqual(result['postprocess_status'], 'NOT_RUN_OWNED_REMAINDER')
        self.assertEqual(result['core_exit_status'], 'FAIL')
        self.assertEqual(result['cumulative_tree_s'], 77.5)
        self.assertEqual(result['remaining_app_slots'], 1)
        self.assertFalse(result['advance_allowed'])
        self.assertEqual(len(hashes), 1)
        self.assertEqual(append.call_args.args[0]['supervisor_exit_code'], 1)
        self.assertEqual(h.read_json(attempt / 'supervisor_result.json')['remaining_owned_pids'], [77])
        for candidate, closed in (('cr12_mounted_passive_settling_v1', False), (c.CANDIDATE, True)):
            with self.subTest(candidate=candidate, closed=closed):
                untouched = dict(all_owned_processes_exited=closed, remaining_owned_pids=[] if closed else [77])
                before = copy.deepcopy(untouched)
                self.assertIsNone(ports.s.compact_remainder_closeout(attempt, 2,
                    dict(frozen, candidate=candidate), untouched, elapsed_prior=20., ledger_common=ledger))
                self.assertEqual(untouched, before)


if __name__ == '__main__':
    unittest.main()

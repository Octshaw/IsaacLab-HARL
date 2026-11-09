"""CPU native-port doubles with the actual synchronous durable journal."""
import copy
from functools import partial
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_cr12_mounted_drive_runtime as previous
import _cr12_compact_closeout_contract as c
from _cr12_compact_closeout_runtime import CompactMountedDriveRuntime, SCHEMA
from _cr12_compact_evidence import TrackedDurableJournal, verify_prefix
from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter


class Fixture(previous.RealCaptureFixture):
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix='cr12_compact_cpu_')
        self.raw_path = Path(self.temp.name) / 'probe_trace.jsonl'
        self.journal = TrackedDurableJournal(self.raw_path,
            identity=dict(attempt_index=1, profile=c.CANDIDATE, case_id=c.CASE))
        self.markers, self.intent_records, self.order = [], [], []
        self.inject_write_event = None
        self.inject_write_index = None
        self.inject_after_seal_write = False
        def factory(**kwargs):
            kwargs.update(execution_case=c.CASE, run_role=c.CASE, candidate_contract=c,
                evidence_prefix=self.journal.snapshot_prefix,
                stop_intent=self.intent, lifecycle_mark=self.marker)
            return CompactMountedDriveRuntime(**kwargs)
        with patch.object(previous.rt, 'MountedDriveEvidenceRuntime', factory):
            super().__init__()

    def intent(self, reason, **fields):
        self.order.append(('stop_intent', fields['clock']['post_count']))
        self.intent_records.append(dict(reason=reason, **copy.deepcopy(fields)))

    def marker(self, event, **fields):
        self.markers.append(dict(event=event, **copy.deepcopy(fields)))

    def sink(self, row):
        event = row['event']
        index = ((row.get('evidence') or {}).get('sample') or {}).get('clock', [None])[0]
        self.order.append(('write_begin:' + event, index))
        if event == self.inject_write_event and (self.inject_write_index is None or index == self.inject_write_index):
            with patch.object(self.journal, '_append_bytes', side_effect=OSError('CPU injected durable append failure')):
                self.journal.write(row)
        else:
            sequence = self.journal.write(row)
        self.rows.append(dict(copy.deepcopy(row), journal_sequence=sequence))
        self.order.append(('write_return:' + event, index))
        if event == 'probe_sealed' and self.inject_after_seal_write:
            raise OSError('CPU injected probe_result write failure after durable raw seal')

    def backend(self, runtime):
        adapter = partial(DriveEvidenceNumpyAdapter, sample_limit=4, compact_evidence=True)
        with patch.object(previous.legacy, 'MountedNumpyAdapter', adapter):
            return previous.legacy.Fixture.backend(self, runtime)

    def close(self):
        self.journal.close()
        self.temp.cleanup()


class CompactRuntimeTests(unittest.TestCase):
    def fixture(self):
        value = Fixture()
        self.addCleanup(value.close)
        return value

    def test_four_samples_durable_prefix_stop_owner_release_and_four_drain(self):
        f = self.fixture()
        for _ in range(4):
            f.step([.0002, 0., 0., 0., .0002, 0.])
        s = f.runtime.summary()
        self.assertEqual(s['schema'], SCHEMA)
        self.assertEqual(s['status'], c.PASS)
        self.assertEqual(s['drive_evidence_sample_count'], 4)
        self.assertEqual(s['drive_evidence_complete_sample_count'], 4)
        self.assertEqual(s['evidence_seal_status'], 'SEALED')
        self.assertTrue(s['acquisition_window_complete'])
        self.assertFalse(s['readiness_complete'])
        self.assertTrue(s['sequential_contract_complete'])
        self.assertEqual(len(f.intent_records), 1)
        self.assertEqual(len(f.stops), 1)
        intent = f.order.index(('stop_intent', 4))
        last_begin = f.order.index(('write_begin:mounted_drive_evidence_sample', 4))
        last_return = f.order.index(('write_return:mounted_drive_evidence_sample', 4))
        seal_begin = f.order.index(('write_begin:probe_sealed', None))
        exit_end = len(f.order) - 1 - f.order[::-1].index(('write_return:sequential_legacy_exit', None))
        delivered = f.order.index(('write_begin:sequential_stop_requested', None))
        self.assertLess(intent, last_begin)
        self.assertLess(last_return, seal_begin)
        self.assertLess(seal_begin, exit_end)
        self.assertLess(exit_end, delivered)
        sealed = f.runtime.sealed_probe
        prefix = verify_prefix(f.raw_path, sealed['raw_evidence_ref'], expected_identity=f.journal.identity)
        self.assertFalse(any(row['event'] == 'probe_sealed' for row in prefix['rows']))
        self.assertEqual(sum(row['event'] == 'mounted_drive_evidence_sample' for row in prefix['rows']), 4)
        for clock in range(5, 9):
            f.step()
            self.assertEqual(f.runtime.clock()['post_count'], clock)
        f.demo.on_simulation_event('STOPPED')
        s = f.runtime.summary()
        self.assertEqual(s['physics']['total_completed'], 8)
        self.assertEqual(s['physics']['drain_completed'], 4)
        self.assertTrue(s['stopped_event_observed'])
        self.assertEqual(s['mounted_backend']['drive_target_capture']['successes'], dict(position=4, velocity=4))
        self.assertTrue(s['zero_runtime_target_writes'])
        self.assertFalse(s['motion_qualification'])
        self.assertLess(sealed['raw_evidence_ref']['last_sequence'], s['raw_evidence_ref']['last_sequence'])
        self.assertEqual(verify_prefix(f.raw_path, sealed['raw_evidence_ref'])['rows'], prefix['rows'])

    def test_summary_does_not_read_native_or_traverse_histories_or_mutate_evidence(self):
        f = self.fixture()
        for _ in range(4): f.step()
        old_seal = copy.deepcopy(f.runtime.sealed_probe)
        old_bytes = f.raw_path.read_bytes()
        class NoIteration(list):
            def __iter__(self): raise AssertionError('Summary iterated accumulated sample history')
        f.runtime.drive_evidence_samples = NoIteration(f.runtime.drive_evidence_samples)
        f.runtime.readiness_samples = NoIteration(f.runtime.readiness_samples)
        f.runtime.backend.drive_target_samples = NoIteration(f.runtime.backend.drive_target_samples)
        f.runtime.backend.contact_samples = NoIteration(f.runtime.backend.contact_samples)
        with patch.object(f.runtime.backend, 'summary', side_effect=AssertionError('Full backend summary called')), \
                patch.object(f.runtime.backend.provider, 'summary', side_effect=AssertionError('Provider reread in summary')), \
                patch.object(f.runtime, '_evidence_prefix', side_effect=AssertionError('Summary revisited writer')):
            s = f.runtime.summary()
            f.runtime.summary()
        self.assertEqual(s['schema'], SCHEMA)
        self.assertNotIn('drive_evidence_samples', s)
        self.assertNotIn('readiness_samples', s)
        self.assertNotIn('preplay_composed_snapshot', s)
        self.assertNotIn('readiness_persistence', s)
        self.assertNotIn('samples', s['mounted_backend']['drive_target_capture'])
        self.assertLess(len(json.dumps(s).encode('utf-8')), 1024 * 1024)
        self.assertLess(len(json.dumps(old_seal).encode('utf-8')), 1024 * 1024)
        s['mounted_backend']['identity']['cpu_mutation'] = True
        self.assertNotIn('cpu_mutation', f.runtime._compact_backend['identity'])
        self.assertEqual(f.runtime.sealed_probe, old_seal)
        self.assertEqual(f.raw_path.read_bytes(), old_bytes)
        self.assertEqual(s['compact_metrics']['full_history_summary_build_count'], 0)

    def test_partial_target_getter_preserves_raw_and_never_creates_pair(self):
        f = self.fixture(); f.step()
        f.ports.fail_getter = 'get_dof_velocity_targets'
        f.step()
        s = f.runtime.summary()
        self.assertIsNotNone(s['first_failure'])
        self.assertEqual(s['drive_evidence_sample_count'], 2)
        self.assertEqual(s['drive_evidence_complete_sample_count'], 1)
        self.assertEqual(s['drive_evidence_partial_sample_count'], 1)
        self.assertFalse(s['readiness_complete'])
        self.assertFalse(s['acquisition_window_complete'])
        self.assertEqual(s['evidence_seal_status'], 'SEALED')
        self.assertEqual(s['mounted_backend']['drive_target_capture']['successes'], dict(position=2, velocity=1))
        partial = next(row for row in f.rows if row['event'] == 'mounted_drive_target_partial')
        self.assertTrue(partial['evidence']['position']['valid'])
        self.assertIsNone(partial['evidence']['velocity'])
        f.step()
        self.assertEqual(len(f.runtime.drive_evidence_samples), 2)
        self.assertEqual(len(f.stops), 1)

    def test_last_raw_write_failure_seals_incomplete_but_releases_and_stops(self):
        f = self.fixture()
        for _ in range(3): f.step()
        f.inject_write_event = 'mounted_drive_evidence_sample'; f.inject_write_index = 4
        f.step()
        s = f.runtime.summary()
        self.assertEqual(s['evidence_seal_status'], 'EVIDENCE_SEAL_INCOMPLETE')
        self.assertIsNone(f.runtime.sealed_probe)
        self.assertEqual(s['drive_evidence_sample_count'], 3)
        self.assertFalse(s['drive_evidence_complete'])
        self.assertTrue(s['target_gate_closed'])
        self.assertIsNone(f.runtime._seq_owner)
        self.assertFalse(f.runtime._seq_lock.locked())
        self.assertFalse(f.runtime._legacy_busy)
        self.assertEqual(len(f.stops), 1)
        self.assertIsNotNone(f.journal.snapshot_prefix()['failure'])
        self.assertTrue(any(row['event'] == 'compact_seal_exception' for row in f.markers))

    def test_probe_result_failure_never_claims_sealed_and_duplicate_seal_is_noop(self):
        for broken in (False, True):
            with self.subTest(probe_result_failure=broken):
                f = self.fixture(); f.inject_after_seal_write = broken
                for _ in range(4): f.step()
                count = sum(row['event'] == 'probe_sealed' for row in f.rows)
                f.runtime.seal(); f.runtime.seal()
                self.assertEqual(count, 1)
                self.assertEqual(sum(row['event'] == 'probe_sealed' for row in f.rows), 1)
                self.assertEqual(f.runtime._seal_attempts, 1)
                self.assertEqual(len(f.stops), 1)
                if broken:
                    self.assertIsNone(f.runtime.sealed_probe)
                    self.assertEqual(f.runtime.summary()['evidence_seal_status'], 'EVIDENCE_SEAL_INCOMPLETE')
                else:
                    self.assertIsNotNone(f.runtime.sealed_probe)

    def test_early_hard_failure_preserves_contact_tail_and_original_guard(self):
        f = self.fixture(); f.step()
        f.ports.contact_views[0].forces[:] = 1.
        f.step(); s = f.runtime.summary()
        self.assertIsNotNone(s['first_failure'])
        self.assertEqual(s['drive_evidence_sample_count'], 1)
        self.assertEqual(s['mounted_backend']['contacts_sample_count'], 2)
        tail = s['mounted_backend']['contacts_tail']
        self.assertEqual(tail['clock'][0], 2)
        self.assertFalse(tail['complete'])
        self.assertFalse(s['readiness_complete'])
        self.assertTrue(s['zero_runtime_target_writes'])
        self.assertTrue(any(row['event'] == 'mounted_contact_sample' and row['clock'][0] == 2 for row in f.rows))

    def test_final_endpoint_guard_is_required_and_failure_retains_last_facts(self):
        f = self.fixture()
        for _ in range(3): f.step()
        original = f.runtime._endpoint_state_check
        def endpoint(*, phase):
            if phase == 'execution_endpoint':
                f.identity['stage_id'] += 1
            return original(phase=phase)
        f.runtime._endpoint_state_check = endpoint
        f.step(); s = f.runtime.summary()
        self.assertIsNotNone(s['first_failure'])
        self.assertIn('Stage', s['first_failure']['message'])
        self.assertFalse(s['execution_endpoint_checked'])
        self.assertFalse(s['acquisition_window_complete'])
        self.assertEqual(s['drive_evidence_complete_sample_count'], 3)
        self.assertEqual(s['drive_evidence_partial_sample_count'], 1)
        final = [row['evidence'] for row in f.rows if row['event'] == 'mounted_drive_evidence_sample'][-1]
        self.assertEqual(final['sample']['clock'][0], 4)
        self.assertEqual(final['status'], 'PARTIAL')
        self.assertEqual(final['drive_targets']['status'], 'COMPLETE')
        self.assertIsNone(final['decision']['complete_pass'])
        self.assertTrue(s['target_gate_closed'])
        self.assertEqual(len(f.stops), 1)

    def test_stopped_cleanup_pair_wraps_actual_callback_and_preserves_exception(self):
        for failure in (False, True):
            with self.subTest(cleanup_failure=failure):
                f = self.fixture()
                for _ in range(4): f.step()
                def cleanup():
                    f.marker('CPU_original_cleanup_called')
                    if failure:
                        raise RuntimeError('CPU original STOPPED cleanup failure')
                f.runtime.observe_stopped(cleanup)
                events = [row['event'] for row in f.markers]
                self.assertLess(events.index('source_STOPPED_cleanup_begin'),
                    events.index('CPU_original_cleanup_called'))
                if failure:
                    self.assertNotIn('source_STOPPED_cleanup_return', events)
                    self.assertIn('source_STOPPED_cleanup_exception', events)
                    self.assertEqual(f.runtime.first_failure['where'], 'source_STOPPED_cleanup')
                    self.assertFalse(f.runtime._stopped)
                else:
                    self.assertLess(events.index('CPU_original_cleanup_called'),
                        events.index('source_STOPPED_cleanup_return'))
                    self.assertTrue(f.runtime._stopped)
                self.assertIsNone(f.runtime._seq_owner)
                self.assertFalse(f.runtime._seq_lock.locked())

    def test_thread_migration_and_old_default_are_preserved(self):
        f = self.fixture(); workers = [previous.legacy.Worker(), previous.legacy.Worker()]
        try:
            for index in range(4): workers[index % 2].call(f.step)
        finally:
            for worker in workers: worker.close()
        self.assertTrue(f.runtime.summary()['sequential_contract_complete'])
        self.assertGreater(f.runtime.summary()['sequential_guard']['thread_migrations'], 0)
        old = previous.RealCaptureFixture()
        for _ in range(4): old.step()
        self.assertEqual(old.runtime.summary()['status'], previous.c.PASS)
        self.assertIn('drive_evidence_samples', old.runtime.summary())
        self.assertNotEqual(old.runtime.summary().get('schema'), SCHEMA)


if __name__ == '__main__': unittest.main()

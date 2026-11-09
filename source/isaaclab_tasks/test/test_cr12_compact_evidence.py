"""CPU-only durable-prefix and lossless representation counterexamples."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from _cr12_compact_evidence import (EvidenceIntegrityError, TrackedDurableJournal,
    build_seal, hydrate_entry, hydrate_runtime_summary, project_runtime_summary, verify_prefix)


def fixture(directory, *, samples=2):
    identity = dict(attempt=str(Path(directory).resolve()), profile='cpu_fixture')
    journal = TrackedDurableJournal(Path(directory) / 'probe_trace.jsonl', identity=identity)
    source = dict(comparison_policy={'schema': 'fixture_rule'}, joints=[{'value': -0.0}])
    journal.write(dict(event='mounted_preplay_composed_evidence', evidence=source))
    admission = dict(joints={'get_dof_limits': [[-1.0, 1.0]]})
    journal.write(dict(event='mounted_parameter_admission', evidence=admission))
    decisions, targets, contacts, packets = [], [], [], {}
    for index in range(1, samples+1):
        clock = [index, index * .01]
        packet = dict(dtype='float32', shape=[1, 1], device='cpu', values=[[index/123]])
        packets['articulation.get_dof_positions'] = packet
        journal.write(dict(event='mounted_native_getter', scope='articulation', api='get_dof_positions', packet=packet))
        contact = dict(clock=clock, complete=True, bodies={'body': {'force_matrix': [[[0.0, -0.0, 0.0]]]}})
        target = dict(clock=clock, status='COMPLETE', q=[index/123], unit='radian')
        decision = dict(status='COMPLETE', sample={'clock': clock, 'q': [index/123]},
            checks={'contacts': contact}, drive_targets=target, decision={'clock': clock, 'ready': False})
        journal.write(dict(event='mounted_drive_target_sample', evidence=target))
        journal.write(dict(event='mounted_drive_evidence_sample', evidence=decision))
        decisions.append(decision)
        contacts.append(contact)
        targets.append(target)
    backend = dict(identity={'fixed_base': False}, contacts=contacts, getter_packets=packets,
        parameter_admission=admission, provider={'native_reads': samples}, q_ref=None,
        drive_target_capture=dict(samples=targets, source_snapshot=source,
            comparison_policy=source['comparison_policy'], attempts={'position': samples, 'velocity': samples},
            successes={'position': samples, 'velocity': samples}, sealed=True))
    full = dict(status='CAPTURE_COMPLETE', first_failure=None, readiness_complete=False,
        readiness_sample_count=samples, drive_evidence_samples=decisions, readiness_samples=copy.deepcopy(decisions),
        preplay_composed_snapshot=source, mounted_backend=backend,
        closeout={'core_exit': 124, 'forced': True, 'overall': 'FAIL'})
    compact = build_seal(full, journal.snapshot_prefix())
    journal.write(dict(event='probe_sealed', probe=compact))
    (Path(directory) / 'probe_result.json').write_text(json.dumps(compact), encoding='utf-8')
    journal.write(dict(event='drain', clock=[samples+1, .01*(samples+1)]))
    entry = dict(runtime=project_runtime_summary(full, journal.snapshot_prefix()), sealed_probe=compact)
    return journal, identity, full, entry


class CompactEvidenceTests(unittest.TestCase):
    def test_hydrate_streams_once_without_raw_bytes_or_second_decoder(self):
        import _cr12_compact_evidence as evidence
        with tempfile.TemporaryDirectory() as directory:
            _, identity, full, entry = fixture(directory)
            streamed = evidence._stream_rows
            calls=[]
            def counted(path, checkpoints):
                value=streamed(path,checkpoints);calls.append(value)
                return value
            with (patch.object(Path,'read_bytes',side_effect=AssertionError('No full raw byte mirror')),
                 patch.object(evidence,'_rows',side_effect=AssertionError('No second JSON decoder')),
                 patch.object(evidence,'_stream_rows',side_effect=counted)):
                result=hydrate_entry(entry,directory,identity['attempt'],identity['profile'])
            self.assertEqual(result['entry']['runtime'],full)
            self.assertEqual(len(calls),1)
            for key in ('runtime','sealed_probe'):
                ref=entry[key]['raw_evidence_ref'];cache=calls[0]
                self.assertEqual(cache['ends'][ref['last_sequence']-1],ref['byte_end'])
                self.assertEqual(cache['checkpoints'][ref['last_sequence']],ref['prefix_sha256'])

    def test_live_compact_runtime_references_hydrate_without_defaults(self):
        from test_cr12_compact_closeout_runtime import Fixture
        import test_cr12_mounted_drive_capture as source_double
        from _cr12_mounted_drive_capture import COMPARISON_POLICY
        original_source = source_double.source_fixture
        def source():
            return dict(original_source(), comparison_policy=copy.deepcopy(COMPARISON_POLICY))
        with patch.object(source_double, 'source_fixture', side_effect=source):
            f = Fixture()
        self.addCleanup(f.close)
        for _ in range(4):
            f.step([.0002, 0., 0., 0., .0002, 0.])
        summary = f.runtime.summary()
        rows = verify_prefix(f.raw_path, summary['raw_evidence_ref'])['rows']
        hydrated = hydrate_runtime_summary(summary, rows)
        self.assertEqual(len(hydrated['drive_evidence_samples']), 4)
        self.assertEqual(len(hydrated['mounted_backend']['contacts']), 4)
        self.assertEqual(len(hydrated['mounted_backend']['drive_target_capture']['samples']), 4)
        self.assertEqual(hydrated['readiness_persistence']['ready_sample_count'], 0)
        self.assertTrue(hydrated['readiness_persistence']['window_complete'])
        self.assertFalse(hydrated['motion_qualification'])
        broken = copy.deepcopy(summary)
        broken['history_refs']['drive_evidence_samples'] = 'wrong_event'
        with self.assertRaises(EvidenceIntegrityError):
            hydrate_runtime_summary(broken, rows)

    def test_lossless_hydration_and_historical_core_force_remains_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, identity, full, entry = fixture(directory)
            result = hydrate_entry(entry, directory, identity['attempt'], identity['profile'])
            self.assertEqual(result['entry']['runtime'], full)
            self.assertEqual(result['sealed_probe'], full)
            self.assertEqual(result['sealed_probe']['closeout'], {'core_exit': 124, 'forced': True, 'overall': 'FAIL'})
            self.assertGreater(result['prefix_verification']['sealed_prefix']['appended_bytes'], 0)
            journal.close()
            with self.assertRaises(EvidenceIntegrityError):
                journal.write({'event': 'late'})

    def test_wrong_attempt_mutated_raw_and_broken_reference_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            _, identity, _, entry = fixture(directory)
            with self.assertRaises(EvidenceIntegrityError):
                hydrate_entry(entry, directory, identity['attempt']+'-wrong', identity['profile'])
            broken = copy.deepcopy(entry)
            broken['runtime']['static_event_refs'] = {'mounted_parameter_admission':
                {'event': 'mounted_parameter_admission', 'journal_sequence': 999}}
            with self.assertRaises(EvidenceIntegrityError):
                hydrate_entry(broken, directory, identity['attempt'], identity['profile'])
            path = Path(directory) / 'probe_trace.jsonl'
            data = path.read_bytes()
            path.write_bytes(data.replace(b'float32', b'float64', 1))
            with self.assertRaises(EvidenceIntegrityError):
                hydrate_entry(entry, directory, identity['attempt'], identity['profile'])

    def test_partial_tail_and_missing_sample_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            _, identity, _, entry = fixture(directory)
            path = Path(directory) / 'probe_trace.jsonl'
            data = path.read_bytes()
            path.write_bytes(data+b'{"event":')
            with self.assertRaises(EvidenceIntegrityError):
                hydrate_entry(entry, directory, identity['attempt'], identity['profile'])
            path.write_bytes(data)
            rows = verify_prefix(path, entry['runtime']['raw_evidence_ref'])['rows']
            changed = [copy.deepcopy(row) for row in rows]
            next(row for row in changed if row['event'] == 'mounted_drive_evidence_sample')['event'] = 'missing'
            with self.assertRaises(EvidenceIntegrityError):
                hydrate_runtime_summary(entry['runtime'], changed)

    def test_failed_fsync_keeps_last_durable_prefix_and_poisoned_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'probe_trace.jsonl'
            journal = TrackedDurableJournal(path, identity={'attempt': directory, 'profile': 'fixture'})
            journal.write({'event': 'saved', 'value': 1.23456789012345})
            before = journal.snapshot_prefix()
            with patch('_cr12_compact_evidence.os.fsync', side_effect=OSError('injected disk error')):
                with self.assertRaises(OSError):
                    journal.write({'event': 'unconfirmed'})
            after = journal.snapshot_prefix()
            for key in ('byte_end', 'last_sequence', 'prefix_sha256'):
                self.assertEqual(after[key], before[key])
            self.assertEqual(after['failure']['status'], 'EVIDENCE_SEAL_INCOMPLETE')
            self.assertTrue(verify_prefix(path, after, allow_incomplete=True)['valid'])
            with self.assertRaises(EvidenceIntegrityError):
                build_seal({}, after)
            with self.assertRaises(EvidenceIntegrityError):
                journal.write({'event': 'cannot_resume'})

    def test_partial_write_duplicate_seal_and_no_file_read_on_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'probe_trace.jsonl'
            journal = TrackedDurableJournal(path, identity={'attempt': directory, 'profile': 'fixture'})
            journal.write({'event': 'before'})
            with patch.object(Path, 'open', side_effect=AssertionError('snapshot must be O(1)')):
                self.assertEqual(journal.snapshot_prefix()['last_sequence'], 1)
            def partial(payload):
                with path.open('ab') as stream:
                    stream.write(payload[:7])
                raise OSError('partial write')
            journal._append_bytes = partial
            with self.assertRaises(OSError):
                journal.write({'event': 'bad'})
            self.assertEqual(journal.snapshot_prefix()['last_sequence'], 1)
        with tempfile.TemporaryDirectory() as directory:
            journal = TrackedDurableJournal(Path(directory)/'raw.jsonl', identity={'profile': 'fixture'})
            journal.write({'event': 'probe_sealed', 'probe': {'status': 'partial'}})
            with self.assertRaises(EvidenceIntegrityError):
                journal.write({'event': 'probe_sealed', 'probe': {'status': 'partial'}})

    def test_partial_target_and_contact_tail_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            journal, _, full, _ = fixture(directory)
            partial_target = dict(status='PARTIAL', clock=[3, .03], position={'dtype': 'float32', 'values': [[.125]]},
                velocity=None, error={'type': 'RuntimeError', 'message': 'getter failed'})
            journal.write({'event': 'mounted_drive_target_partial', 'evidence': partial_target})
            partial_contact = dict(clock=[3, .03], complete=False, bodies={'one_body': {'raw': [0.25]}})
            full['mounted_backend']['contacts'].append(partial_contact)
            full['mounted_backend']['drive_target_capture']['samples'].append(partial_target)
            full['first_failure'] = {'type': 'RuntimeError', 'message': 'getter failed'}
            full['status'] = 'PARTIAL'
            projected = project_runtime_summary(full, journal.snapshot_prefix())
            rows = verify_prefix(journal.path, journal.snapshot_prefix())['rows']
            hydrated = hydrate_runtime_summary(projected, rows)
            self.assertEqual(hydrated, full)
            self.assertIsNone(hydrated['mounted_backend']['drive_target_capture']['samples'][-1]['velocity'])


if __name__ == '__main__':
    unittest.main()

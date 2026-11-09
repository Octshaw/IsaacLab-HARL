"""Post-owned CPU seal races, using only fresh synthetic tiny journals.

No App, old/current attempt raw, physics, or altered reviewer is used.
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_carrier_reference_runtime import ReferenceRuntime,DurableJournal
from _cr12_compact_evidence import TrackedDurableJournal,EvidenceIntegrityError
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_multi_robot_stream import review_stream
from run_cr12_carrier_transfer import _write_runtime_evidence
import _cr12_compact_closeout_io as closeout_io


IDENTITY=dict(attempt='SYNTHETIC_CPU_ATOMIC_SEAL',profile='SYNTHETIC')
FIRST=dict(category='ORIGINAL_HANDOFF_TIMEOUT',where='original_handoff',
    type='RuntimeError',message='synthetic prior first failure',clock={'completed':7})


class SealFixture(ReferenceRuntime):
    """Real base seal + M2 emit + production entry persistence; no plant."""
    def __init__(self,journal,output):
        self.failed_closeout_enabled=False
        self.prefix=journal.snapshot_prefix();self._evidence_prefix=journal.snapshot_prefix
        self._raw_prefix=copy.deepcopy(self.prefix);self._seq_owner=None
        self.profile=SimpleNamespace(CANDIDATE='SYNTHETIC',CASE='SYNTHETIC')
        self.execution_case=self.run_role='SYNTHETIC'
        self.stops=[];self.marks=[];self.before_emit=None
        recorder=SimpleNamespace(mark=lambda *a,**k:self.marks.append((a,k)))
        def write(row):
            return _write_runtime_evidence(row,journal=journal,compact=True,multi_robot=True,
                output_dir=output,recorder=recorder)
        super().__init__(case_id='R1',journal=write,request_stop=self.stops.append,identity=IDENTITY)
        self.first_failure=copy.deepcopy(FIRST)
    def summary(self):
        return dict(super().summary(),raw_evidence_ref=copy.deepcopy(self.prefix))
    def emit(self,row):
        if self.before_emit is not None and row.get('event')=='probe_sealed':self.before_emit()
        return MultiRobotRuntime.emit(self,row)


class AtomicProbeSealTests(unittest.TestCase):
    def fresh(self,kind=TrackedDurableJournal):
        temporary=tempfile.TemporaryDirectory(prefix='cr12_atomic_seal_cpu_')
        self.addCleanup(temporary.cleanup)
        output=Path(temporary.name)
        journal=kind(output/'synthetic.jsonl',identity=IDENTITY)
        journal.write(dict(event='begin'))
        return journal,output

    def test_stale_snapshot_interleaving_and_three_copy_identity(self):
        journal,output=self.fresh();runtime=SealFixture(journal,output)
        stale=copy.deepcopy(runtime.prefix)
        ready=threading.Event();done=threading.Event();errors=[]
        def foreign():
            try:
                if not ready.wait(5):raise TimeoutError('Synthetic schedule not reached')
                journal.write(dict(event='foreign_after_summary'))
            except BaseException as exc:errors.append(exc)
            finally:done.set()
        thread=threading.Thread(target=foreign);thread.start()
        def between_summary_and_emit():
            ready.set()
            if not done.wait(5):raise TimeoutError('Synthetic writer did not finish')
        runtime.before_emit=between_summary_and_emit
        runtime.seal();thread.join(5)
        self.assertFalse(thread.is_alive());self.assertEqual(errors,[])
        rows=[json.loads(line) for line in journal.path.read_text(encoding='utf-8').splitlines()]
        sealed=rows[-1]['probe'];compact=json.loads((output/'probe_result.json').read_text(encoding='utf-8'))
        self.assertEqual(sealed,compact);self.assertEqual(sealed,runtime.sealed_probe)
        self.assertEqual(sealed['first_failure'],FIRST);self.assertEqual(runtime.first_failure,FIRST)
        self.assertEqual(sealed['raw_evidence_ref']['last_sequence'],2)
        self.assertEqual(stale['last_sequence'],1)
        review=review_stream(journal.path,identity=IDENTITY,sinks=[])
        self.assertTrue(review['integrity_verified']);self.assertFalse(review['semantic_verified'])
        runtime.seal();self.assertEqual(len(runtime.stops),1)
        # The unchanged strict reviewer still rejects the old stale-prefix form.
        old,unused=self.fresh();old_prefix=old.snapshot_prefix()
        old.write(dict(event='foreign_after_summary'))
        old.write(dict(event='probe_sealed',probe=dict(raw_evidence_ref=old_prefix)))
        rejected=review_stream(old.path,identity=IDENTITY,sinks=[])
        self.assertFalse(rejected['integrity_verified'])
        self.assertEqual(rejected['errors'][0]['message'],'Wrong raw prefix sequence')
        self.evidence=dict(scope='FRESH_SYNTHETIC_CPU_ONLY',fixed_review=review,
            unchanged_reviewer_rejects_stale=rejected,first_failure_preserved=True,
            raw_compact_memory_probe_equal=True,duplicate_runtime_seal_noop=True)

    def test_foreign_writer_cannot_enter_between_prefix_and_append(self):
        ready=threading.Event();attempting=threading.Event();done=threading.Event();errors=[]
        class PausedJournal(TrackedDurableJournal):
            arm=False;blocked_at_append=None
            def _snapshot_prefix_unlocked(self):
                prefix=super()._snapshot_prefix_unlocked()
                if self.arm:
                    self.arm=False;ready.set()
                    if not attempting.wait(5):raise TimeoutError('Foreign writer not scheduled')
                return prefix
            def _append_bytes(self,payload):
                if b'"event": "probe_sealed"' in payload:self.blocked_at_append=not done.is_set()
                return super()._append_bytes(payload)
        journal,output=self.fresh(PausedJournal);prefix=journal.snapshot_prefix()
        def foreign():
            try:
                if not ready.wait(5):raise TimeoutError('Atomic snapshot not reached')
                attempting.set();journal.write(dict(event='foreign_blocked_writer'))
            except BaseException as exc:errors.append(exc)
            finally:done.set()
        thread=threading.Thread(target=foreign);thread.start();journal.arm=True
        receipt=journal.write_probe_seal(dict(event='probe_sealed',probe=dict(raw_evidence_ref=prefix)))
        thread.join(5)
        self.assertFalse(thread.is_alive());self.assertEqual(errors,[]);self.assertTrue(journal.blocked_at_append)
        self.assertEqual(receipt['durable_prefix']['last_sequence'],2)
        self.assertEqual(receipt['sealed_probe']['raw_evidence_ref']['last_sequence'],1)
        review=review_stream(journal.path,identity=IDENTITY,sinks=[])
        self.assertTrue(review['integrity_verified']);self.assertEqual(review['rows'],3)
        self.evidence=dict(scope='FRESH_SYNTHETIC_CPU_ONLY',foreign_append_blocked=True,review=review)

    def test_append_and_compact_failures_preserve_first_error_and_stop(self):
        outcomes=[]
        for stage in ('raw_append','compact_file'):
            with self.subTest(stage=stage):
                journal,output=self.fresh();runtime=SealFixture(journal,output)
                target=(patch.object(journal,'_append_bytes',side_effect=OSError('synthetic seal append failure'))
                    if stage=='raw_append' else patch.object(closeout_io,'atomic_compact_json',side_effect=OSError('synthetic compact failure')))
                with target:runtime.seal()
                self.assertEqual(runtime.first_failure,FIRST);self.assertIsNone(runtime.sealed_probe)
                self.assertEqual(len(runtime.stops),1);self.assertFalse((output/'probe_result.json').exists())
                self.assertEqual(runtime.secondary_errors[-1]['where'],'probe_seal_recording')
                prefix=journal.snapshot_prefix()
                if stage=='raw_append':
                    self.assertEqual(prefix['last_sequence'],1);self.assertIsNotNone(prefix['failure'])
                    with self.assertRaisesRegex(EvidenceIntegrityError,'poisoned'):journal.write(dict(event='forbidden_retry'))
                else:
                    self.assertEqual(prefix['last_sequence'],2);self.assertIsNone(prefix['failure'])
                    self.assertTrue(review_stream(journal.path,identity=IDENTITY,sinks=[])['integrity_verified'])
                runtime.seal();self.assertEqual(len(runtime.stops),1)
                outcomes.append(dict(stage=stage,first_failure=runtime.first_failure,
                    secondary=runtime.secondary_errors,stop_calls=len(runtime.stops),prefix=prefix))
        self.evidence=dict(scope='SYNTHETIC_IO_FAILURES_ONLY',outcomes=outcomes)

    def test_legacy_writer_default_and_wrong_identity_rejection(self):
        journal,output=self.fresh();wrong=journal.snapshot_prefix();wrong['identity']={'wrong':True}
        with self.assertRaisesRegex(EvidenceIntegrityError,'identity differs'):
            journal.write_probe_seal(dict(event='probe_sealed',probe=dict(raw_evidence_ref=wrong)))
        self.assertEqual(journal.snapshot_prefix()['last_sequence'],1)
        legacy=DurableJournal(output/'legacy_synthetic.jsonl');stops=[]
        recorder=SimpleNamespace(mark=lambda *a,**k:None)
        def write(row):
            return _write_runtime_evidence(row,journal=legacy,compact=False,multi_robot=False,
                output_dir=output,recorder=recorder)
        runtime=ReferenceRuntime(case_id='R1',journal=write,request_stop=stops.append,identity=IDENTITY)
        runtime.seal();runtime.seal()
        rows=[json.loads(x) for x in legacy.path.read_text(encoding='utf-8').splitlines()]
        self.assertEqual(len(rows),1);self.assertEqual(len(stops),1)
        self.assertNotIn('raw_evidence_ref',runtime.sealed_probe)
        self.assertEqual(runtime.sealed_probe,rows[0]['probe'])
        self.assertEqual(runtime.sealed_probe,json.loads((output/'probe_result.json').read_text(encoding='utf-8')))
        self.evidence=dict(legacy_default_preserved=True,wrong_identity_rejected=True)


if __name__=='__main__':unittest.main()

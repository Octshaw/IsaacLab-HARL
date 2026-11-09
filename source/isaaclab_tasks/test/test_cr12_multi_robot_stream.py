"""Actual writer/one-pass decoder checks with explicit synthetic payloads."""
from pathlib import Path
import hashlib,json,tempfile,unittest
from _cr12_compact_evidence import TrackedDurableJournal,_stream_rows
from _cr12_multi_robot_stream import review_stream

class CountingSink:
    def __init__(self):self.count=0;self.last=None
    def consume(self,row,ref):
        self.count+=1;self.last=(row['event'],ref['journal_sequence'])
    def finish(self):pass
    def summary(self):return dict(verified=True,scope='SYNTHETIC_TRANSPORT_ONLY',rows=self.count,retained_payloads=0)

class MultiRobotStreamTests(unittest.TestCase):
    def make(self,folder,count=3):
        path=Path(folder)/'probe_trace.jsonl';identity=dict(profile='SYNTHETIC_M2',attempt='CPU')
        journal=TrackedDurableJournal(path,identity=identity)
        for n in range(count):
            journal.write(dict(event='synthetic_data',robot_id=n%2,clock=n//2,payload=[n]*256))
            if n==1:journal.write(dict(event='m2_evidence_checkpoint',raw_evidence_ref=journal.snapshot_prefix()))
        before=journal.snapshot_prefix();journal.write(dict(event='probe_sealed',probe=dict(raw_evidence_ref=before)))
        return path,identity,before
    def test_actual_writer_multiple_prefix_and_short_full_decoder_equivalence(self):
        with tempfile.TemporaryDirectory() as folder:
            path,identity,prefix=self.make(folder)
            sink=CountingSink();r=review_stream(path,identity=identity,sinks=[sink],expected_prefixes=[prefix])
            old=_stream_rows(path,[prefix['last_sequence']])
            self.assertEqual(r['status'],'PASS');self.assertEqual(r['rows'],len(old['rows']))
            self.assertEqual(r['file_sha256'],old['file_sha256'])
            self.assertEqual(r['bytes_read'],old['bytes_read']);self.assertEqual(len(r['checkpoints']),3)
    def test_missing_seal_truncated_line_duplicate_sequence_and_hash_fail(self):
        for mode in ('missing_seal','truncated','duplicate','hash'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as folder:
                path,identity,prefix=self.make(folder);lines=path.read_bytes().splitlines(keepends=True)
                if mode=='missing_seal':lines=lines[:-1]
                if mode=='truncated':lines[-1]=lines[-1][:-1]
                if mode=='duplicate':
                    value=json.loads(lines[1]);value['journal_sequence']=1;lines[1]=(json.dumps(value)+'\n').encode()
                if mode=='hash':
                    value=json.loads(lines[-1]);value['probe']['raw_evidence_ref']['prefix_sha256']='0'*64
                    lines[-1]=(json.dumps(value)+'\n').encode()
                path.write_bytes(b''.join(lines))
                r=review_stream(path,identity=identity,sinks=[CountingSink()])
                self.assertEqual(r['status'],'INCOMPLETE');self.assertTrue(r['errors'])
    def test_long_synthetic_stream_retains_one_payload_not_all_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path,identity,prefix=self.make(folder,4096)
            r=review_stream(path,identity=identity,sinks=[CountingSink()])
            self.assertEqual(r['status'],'PASS');self.assertGreater(r['bytes_read'],4_000_000)
            self.assertEqual(r['memory']['transport_max_live_rows'],1)
            self.assertEqual(r['sinks'][0]['retained_payloads'],0)
            # Growth is measured, never translated into a formal constant-space proof.
            self.assertFalse(r['memory']['strict_constant_memory_claim'])
            self.assertEqual(r['decode_passes'],1)
            self.evidence=r

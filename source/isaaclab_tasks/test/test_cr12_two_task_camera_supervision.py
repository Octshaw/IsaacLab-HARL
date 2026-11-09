"""Independent N2 Camera projection tests on production synthetic event facts."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import test_cr12_hold_camera_supervision as old
import test_cr12_camera_two_request_rearm as rearm
import _cr12_two_task_continuation_profile as profile

review = old.review


def reuse_rows():
    item = rearm.SyntheticTwoRequestCamera()
    owner = item.owner
    rows = []
    def add(event, task=0, **fields):
        row = dict(event=event, task_index=task, journal_sequence=len(rows)+1, **fields)
        rows.append(row)
        return row
    add('hold_camera_prepared', backend=owner.summary())
    add('hold_camera_initialized_off', backend=owner.summary())
    prior_receipt = prior_custody = None
    for task in (0, 1):
        proof = item.preclaim(task, receipt=prior_receipt, custody=prior_custody)
        _, publication = item.bind(task, proof=proof, receipt=prior_receipt, custody=prior_custody)
        add('lifecycle_runtime_request_bound', task, binding=item.ids(task), readiness=proof.summary(), bind=publication)
        item.begin(task)
        add('hold_camera_on', task, backend=owner.summary())
        item.runtime.stream.emit(rearm.fixture.event(frame=101+100*task,
            source_time=rearm.Fraction(51+50*task, 10)))
        add('hold_camera_data', task, metadata=copy.deepcopy(owner.poll_snapshot()['metadata']))
        owner.mark_snapshot_accepted(item.ids(task)); item.runtime.source_now += 1
        off = owner.request_off(item.boundary(task))
        add('hold_camera_off_requested', task, evidence=off)
        for index in range(30):
            item.outer += 1
            item.runtime.stream.emit(rearm.fixture.event(product='/Render/SYNTHETIC_VIEWPORT', frame=102+100*task+index,
                source_time=item.runtime.source_now+rearm.Fraction(index+1, 30)))
            owner.observe_close_at_outer(item.outer)
        prior_receipt, prior_custody = item.retire(task)
        add('lifecycle_runtime_completion_retirement', task, camera=owner.summary()['retirements'][-1])
    owner.release()
    add('hold_camera_release', 1, backend=owner.summary())
    return rows


class TwoTaskCameraSupervisionTests(unittest.TestCase):
    def test_actual_two_request_proof_window_retirement_projection(self):
        rows = reuse_rows()
        result = review.two_request_reuse_checks(rows)
        self.assertTrue(result['verified'])
        self.assertEqual((result['bindings'], result['on_windows'], result['retirements']), (2, 2, 2))
        self.assertEqual((result['initialize_count'], result['release_count']), (1, 1))
        c0_end = next(row['journal_sequence'] for row in rows if row['event'] == 'lifecycle_runtime_completion_retirement')
        prefix = [row for row in rows if row['journal_sequence'] <= c0_end]
        c0 = review.two_request_reuse_checks(prefix)
        self.assertEqual(c0['retirements'], 1)
        self.assertEqual(c0['release_count'], 0)  # Request retirement is not device release.

    def test_proof_alias_revision_old_baseline_receipt_and_device_corruption_rejected(self):
        original = reuse_rows()
        for mode in ('proof', 'revision', 'baseline', 'receipt', 'device', 'task', 'retirement'):
            with self.subTest(mode=mode):
                rows = copy.deepcopy(original)
                binds = review.events(rows, 'lifecycle_runtime_request_bound')
                on = review.events(rows, 'hold_camera_on')
                if mode == 'proof': binds[1]['bind']['preclaim']['proof_object_id'] += 1
                elif mode == 'revision': binds[1]['bind']['evidence_revision'] += 1
                elif mode == 'baseline': on[1]['backend']['request_reuse']['windows'][-1]['baseline'] = 0
                elif mode == 'receipt':
                    binds[1]['readiness']['previous_receipt_object_id'] += 1
                    binds[1]['bind']['preclaim']['previous_receipt_object_id'] += 1
                elif mode == 'device': on[1]['backend']['device_identity']['camera_id'] += 1
                elif mode == 'task': binds[1]['binding']['task_id'] = 0
                else: review.events(rows, 'hold_camera_release')[0]['backend']['retirements'][0]['receipt_object_id'] += 1
                with self.assertRaises(ValueError): review.two_request_reuse_checks(rows)

    def test_task_specific_artifact_path_and_same_pixels_allowed(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            pixels = old.np.zeros((480, 640, 4), dtype=old.np.uint8)
            digest = hashlib.sha256(pixels.tobytes()).hexdigest()
            hashes = []
            for task in (0, 1):
                folder = root/'capture'/('task_'+str(task)); folder.mkdir(parents=True)
                artifact = old.save_rgba_png(folder/'rgba.png', pixels)
                data = dict(pixel_sha256=digest, metadata=dict(task_id=task, source_frame=101+100*task))
                record = dict(schema='cr12_lifecycle_reconnection_custody_v1', metadata=data['metadata'],
                    pixel_sha256=digest, qualified=True)
                path = folder/'metadata.json'; path.write_text(json.dumps(record), encoding='utf-8')
                artifact.update(metadata_path=str(path.resolve()), metadata_sha256=review.planar.sha(path))
                event = dict(evidence=artifact, pixel_sha256=digest)
                value = review.artifact_checks(root, event, data, candidate_contract=profile, task_index=task)
                hashes.append(value['pixel_sha256'])
                with self.assertRaises(ValueError):
                    review.artifact_checks(root, event, data, candidate_contract=profile, task_index=1-task)
            self.assertEqual(hashes[0], hashes[1])


if __name__ == '__main__': unittest.main(verbosity=2)

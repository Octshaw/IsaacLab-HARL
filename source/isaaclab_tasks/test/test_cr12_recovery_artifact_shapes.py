"""Four artifact shapes through the actual N2 reviewer reduction.

Canonical C/receipt rows and PNG verification use their real producers/checks.
The unrelated physical, geometry and Camera admission reviews are explicitly
SYNTHETIC seams: these cases prove failure-safe reduction, not native capture.
"""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

from test_cr12_two_task_continuation_supervision import actual_canonical_rows
import _cr12_two_task_continuation_supervision as review
import supervise_cr12_carrier_poisson_reference as shared
from _cr12_camera_capture import save_rgba_png


class RecoveryArtifactShapeTests(unittest.TestCase):
    def test_actual_reducer_none_data0_unsaved_and_two_saved_artifacts(self):
        all_rows=actual_canonical_rows()
        cases=(('no_camera',0,0,0),('data0_only',1,1,1),
               ('data_present_unsaved',2,0,2),('two_saved',2,2,2))
        for name,data_count,saved_count,completed in cases:
            with self.subTest(shape=name),tempfile.TemporaryDirectory() as directory:
                attempt=Path(directory)
                rows=copy.deepcopy(all_rows)
                if name=='no_camera':
                    end=review.events(rows,'lifecycle_block_begin')[0]['journal_sequence']
                    rows=[r for r in rows if r['journal_sequence']<=end]
                elif name=='data0_only':
                    end=review.events(rows,'lifecycle_block_begin')[1]['journal_sequence']
                    rows=[r for r in rows if r['journal_sequence']<=end]
                bindings=[r['binding'] for r in review.events(rows,'lifecycle_runtime_request_bound')]
                cameras=[]
                for task,binding in enumerate(bindings):
                    summary=dict(task_id=task,physical_stop='STOP_UNCONFIRMED',host='CANONICAL_LIFECYCLE',
                        mrta='DETERMINISTIC_TWO_TASK_SAME_EPISODE',learning='NOT_RUN')
                    if name=='no_camera':
                        # No Camera events: exercise the real early return,
                        # whose result intentionally has no artifact key.
                        camera=review.hold.camera_checks({'runtime':{'hold_camera':summary}},[],attempt,{},
                            candidate_contract=review.contract,execution_binding=binding,task_index=task)
                    else:
                        artifact=None
                        if task<saved_count:
                            pixels=np.zeros((480,640,4),dtype=np.uint8)
                            digest=hashlib.sha256(pixels.tobytes()).hexdigest()
                            metadata=dict(task_id=task,source_frame=101+100*task,
                                goal_id=binding['goal_id'],capture_id=binding['capture_id'],attempt_id=binding['attempt_id'])
                            folder=attempt/'capture'/('task_'+str(task));folder.mkdir(parents=True)
                            evidence=save_rgba_png(folder/'rgba.png',pixels)
                            path=folder/'metadata.json'
                            path.write_text(json.dumps(dict(schema='cr12_lifecycle_reconnection_custody_v1',
                                metadata=metadata,pixel_sha256=digest,qualified=True)),encoding='utf-8')
                            evidence.update(metadata_path=str(path.resolve()),metadata_sha256=review.planar.sha(path))
                            artifact=review.hold.artifact_checks(attempt,dict(evidence=evidence,pixel_sha256=digest),
                                dict(metadata=metadata,pixel_sha256=digest),candidate_contract=review.contract,task_index=task)
                        camera=dict(verified=True,complete=task<data_count and artifact is not None,
                            camera_on=task<data_count,data_received=task<data_count,artifact=artifact,
                            evidence_scope='SYNTHETIC_PHYSICAL_ADMISSION_WITH_ACTUAL_PNG_VERIFICATION')
                    cameras.append(camera)
                primary=dict(category='SYNTHETIC_FIRST_FAILURE',clock={'post_count':1025},source_ref={'journal_sequence':7})
                entry={'runtime':{'first_failure':copy.deepcopy(primary)}}
                decoded=dict(raw_rows=rows,entry=entry,prefix_verification={'SYNTHETIC':True})
                def physical_seam(*args,**kwargs):
                    kwargs['result'].update(arm_positioning={'positioned':True},complete=False)
                with patch.object(review.arm,'_review_decoded',side_effect=physical_seam), \
                        patch.object(review,'phase_checks',return_value={'SYNTHETIC':True}), \
                        patch.object(review,'transport_checks',return_value={'complete':False}), \
                        patch.object(review.hold,'camera_checks',side_effect=cameras), \
                        patch.object(review.hold,'two_request_reuse_checks',return_value=dict(bindings=len(bindings),retirements=completed)), \
                        patch.object(review,'execution_budgets',return_value={'SYNTHETIC':True}), \
                        patch.object(review,'terminal_checks',return_value=None):
                    value=review.raw_checks(entry,attempt,shared=shared,decoded=decoded)
                self.assertEqual(value['errors'],[])
                self.assertEqual(value['layers']['ARTIFACTS_SAVED'],saved_count)
                self.assertEqual(value['lifecycle_reconnection']['completion_count'],completed)
                self.assertEqual(entry['runtime']['first_failure'],primary)
                self.assertFalse(value['complete'])  # Physical review is deliberately not supplied.
                self.assertEqual(value['hold_camera']['complete'],name=='two_saved')
                self.assertEqual(sum(c.get('data_received',False) for c in cameras),data_count)
                if name=='data0_only':
                    self.assertTrue(cameras[0]['artifact']['verified']);self.assertIsNone(cameras[1]['artifact'])
                if name=='data_present_unsaved':self.assertTrue(all(c['artifact'] is None for c in cameras))


if __name__=='__main__':unittest.main(verbosity=2)

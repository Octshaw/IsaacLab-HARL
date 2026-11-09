"""Actual call-site marker survives a final result save gap; devices SYNTHETIC."""
import copy,json,os,tempfile,unittest
from pathlib import Path
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_multi_robot_supervision import actual_app_close_marker
from test_cr12_failed_closeout_fixture import cleanup_through_original_entry
from test_cr12_fixed5s_fixture import ARTIFACT_ROOT,fixed5s_fixture


class Fixed5sAppCloseMarkerTests(unittest.TestCase):
    def test_actual_close_reference_call_marker_without_final_result_field(self):
        fixture,clock=fixed5s_fixture();self.addCleanup(fixture.close)
        fixture.runtime.fail(ReferenceFailure('SYNTHETIC_FIRST','marker close'),where='marker_cpu')
        result=cleanup_through_original_entry(fixture,clock,observe_stopped=False)
        observed=actual_app_close_marker(fixture.runtime.output_dir,{'target_pid':os.getpid()})
        self.assertTrue(observed['observed'],observed)
        self.assertEqual(observed['marker']['operation']['status'],'RETURN_NOT_OBSERVED')
        self.assertTrue(observed['marker']['operation']['actual_attempt'])
        self.assertEqual(result['calls'].count('app.close'),1)
        self.assertFalse(result['result']['cleanup_consumers']['camera_device_release']['actual_attempt'])
        self.assertNotIn('app.update',result['calls'])
        self.evidence=dict(scope='ORIGINAL_MAIN_CALL_MARKER_SYNTHETIC_APP_CLOSE',marker=observed,
            final_entry_app_close_started_not_required=True,native_close_return_not_claimed=True)

    def test_missing_intent_duplicate_identity_and_noncall_rows_rejected(self):
        directory=Path(tempfile.mkdtemp(prefix='fixed5s_marker_negative_',dir=ARTIFACT_ROOT))
        outer={'target_pid':123}
        self.assertFalse(actual_app_close_marker(directory,outer)['observed'])
        original=dict(event='closeout_timing',phase='app_close_call_begin',pid=123,monotonic_seconds=100.,
            operation=dict(consumer='APP_CLOSE',actual_attempt=True,status='RETURN_NOT_OBSERVED',started_at_s=99.))
        cases={
            'only_stage_intent':dict(original,event='app_close_begin'),
            'wrong_pid':dict(original,pid=124),
            'returned_in_begin':dict(original,operation=dict(original['operation'],status='RETURNED')),
            'wrong_consumer':dict(original,operation=dict(original['operation'],consumer='PRIVATE_SOURCE_CLEANUP')),
            'not_attempted':dict(original,operation=dict(original['operation'],actual_attempt=False)),
            'future_operation':dict(original,operation=dict(original['operation'],started_at_s=101.)),
            'duplicate':original,
        }
        for name,row in cases.items():
            with self.subTest(case=name):
                child=directory/name;child.mkdir()
                content=[row,row] if name=='duplicate' else [row]
                (child/'entry_trace.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in content),encoding='utf-8')
                self.assertFalse(actual_app_close_marker(child,outer)['observed'])
        self.evidence=dict(scope='COPIED_SMALL_MARKER_NEGATIVES_NO_OS_OR_SDK',rejected=['missing']+list(cases))


if __name__=='__main__':unittest.main(verbosity=2)

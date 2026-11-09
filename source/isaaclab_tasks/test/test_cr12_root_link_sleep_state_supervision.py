"""Short real adapter event transactions, SYNTHETIC source/owner boundaries.

The caller-authenticated source prefix is an explicit local test input. These
tests do not replay a full route, historical raw, or any native runtime.
"""
from collections import defaultdict
import copy
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
# Install the existing forbidden-native-import barrier, then use its short port.
import test_cr12_root_body_twist_reread_capture as capture
import test_cr12_root_link_sleep_state_runtime as runtime_tests
import _cr12_root_link_sleep_state_supervision as h
from _cr12_mobile_native import RootMotionWriter


def records(value=True, *, mode='source_fail', row=919):
    f=capture.Fixture(); completed=2+row
    f.fx.tick=completed; f.fx.time=completed*capture.NATIVE_DT
    f.art.values['get_root_velocities'][:]=0.
    if mode!='equal':
        f.art.values['get_root_velocities'][0,4]=np.float32(-1e-7 if mode=='source_pass' else -.00015)
    f.art.values['get_link_velocities'][:]=0.
    ctx=capture.context(completed); ctx['identity']['stage_id']=123
    ctx['owner'].update(identity=dict(ctx['identity'],playing=True),view_identity=copy.deepcopy(ctx['view_identity']))
    rows=[]
    def emit(fact):
        fact=copy.deepcopy(fact)
        fact.update(journal_sequence=len(rows)+1,legacy_owner_token=completed,legacy_accepted_sequence=completed)
        rows.append(fact)
    emit(dict(event='task_station_planar_admission',clock=dict(post_count=2,completed_time_s=2*capture.NATIVE_DT)))
    emit(dict(event='sequential_legacy_entry',**copy.deepcopy(ctx['owner'])))
    original=f.adapter
    adapter=capture.TaskStationPlanarNumpyAdapter(f.sim,f.carrier,info=f.fx.info,model=f.fx.model,
        expected_bodies=capture.APPROVED_BODIES,usd_bodies=f.usd_bodies,configuration=f.configuration,
        selected_pd=capture.PD,ground_path=original.ground_path,clock=f.fx.clock,guard=f.guard,record=emit)
    def query(stage_id,encoded):
        if mode=='exception':raise RuntimeError('SYNTHETIC ordinary query exception')
        if mode=='context_invalid':ctx['view_identity']['simulation_view_id']='CHANGED'
        return value
    adapter.enable_sleep_state_diagnostic(profile=h.contract.CANDIDATE,attempt_id='SYNTHETIC_ONLY',
        query_sleep=None if mode=='missing' else query,encode_body_path=lambda path:456,
        context_now=lambda:copy.deepcopy(ctx),
        event_ref=lambda event:dict(event=event,journal_sequence=len(rows)))
    sample=adapter.initialize()['first_sample']
    emit(dict(event='mounted_native_sample',sample=capture.probe.plain(sample),clock=copy.deepcopy(ctx['clock'])))
    native_ref=dict(event='mounted_native_sample',journal_sequence=len(rows),clock=list(sample['clock']))
    if mode=='invalid_binding':adapter.identity['articulation']['prim_paths']=['/SYNTHETIC_WRONG_BODY']
    transaction=adapter.observe_sleep_state(sample,relative_row=row,baseline_completed=2,native_sample_ref=native_ref)
    guard=dict(root_body_status='NOT_RUN',writer_status='NOT_RUN',error=None)
    error=source=None
    if transaction.get('original_guard_allowed',True):
        writer=RootMotionWriter.__new__(RootMotionWriter)
        writer.check_counts=defaultdict(int,identity=0,root_body=0); writer.maxima={};writer.provider=adapter.provider
        before=dict(writer.check_counts)
        try:RootMotionWriter._check_spatial(writer,sample)
        except Exception as exc:
            error=dict(type=type(exc).__name__,message=str(exc),category=exc.category,details=copy.deepcopy(exc.details))
            guard=dict(root_body_status='FAILED',writer_status='FAILED',writer_checks_before=before,
                writer_checks_after=dict(writer.check_counts),error=copy.deepcopy(error))
        else:
            guard=dict(root_body_status='PASSED',writer_status='PASSED',writer_checks_before=before,
                writer_checks_after=dict(writer.check_counts),error=None)
            source=dict(clock=list(sample['clock']),fixture='SYNTHETIC_OUTER_SOURCE_PREVALIDATED')
    else:
        error=dict(type='ReferenceFailure',category='ROOT_LINK_SLEEP_STATE_CONTEXT_INVALID',
            message='Synthetic context invalid; original writer NOT_RUN',details=copy.deepcopy(transaction['error']))
    rt=runtime_tests.fragment()
    rt._sleep_cache=adapter.sleep_state_summary()
    rt._sleep_trigger_clock=list(sample['clock']) if transaction['triggered'] else None
    rt._sleep_last_row=row; rt._sleep_original_guard=guard
    rt._sleep_source_status='COMPLETE' if source is not None else 'PARTIAL'
    rt._sleep_endpoint=transaction['triggered'] and source is not None
    rt._sleep_execution_error=error;rt.first_failure=error
    rt._initial_post=2
    rt.measurement_rows_complete=row if source is not None else row-1
    summary=rt._sleep_summary()
    evidence=dict(status='COMPLETE' if source is not None else 'PARTIAL',sample=capture.probe.plain(sample),
        source_receipt=source,error=error,root_link_sleep_state=copy.deepcopy(summary))
    emit(dict(event='mounted_drive_evidence_sample',evidence=evidence,clock=copy.deepcopy(ctx['clock'])))
    entry=dict(runtime=dict(root_link_sleep_state=summary,mounted_backend=dict(identity=copy.deepcopy(adapter.identity))))
    return entry,rows,[sample],[rows[-1]],Path('SYNTHETIC_ONLY')


def event(bundle,suffix):return next(r for r in bundle[1] if r['event']==h.diagnostic.EVENT_PREFIX+suffix)
def review(bundle):return h.review_transaction(*bundle)


class SleepSupervisionTests(unittest.TestCase):
    def test_both_actual_bool_values_complete_capture_keep_original_source_failure(self):
        for value in (True,False):
            with self.subTest(value=value):
                result=review(records(value))
                self.assertEqual(result['transaction_status'],'COMPLETE')
                self.assertEqual(result['sleep_state'],'API_REPORTED_TRUE' if value else 'API_REPORTED_FALSE')
                self.assertIs(result['raw_return']['value'],value)
                self.assertEqual(result['original_source_status'],'PARTIAL')
                self.assertEqual(result['original_guard']['root_body_status'],'FAILED')
                self.assertEqual(result['native_counts'],dict(attempted=1,returned=1,exception=0))
                self.assertEqual(result['extra_velocity_getters'],0)

    def test_optional_unknown_preserves_original_guard_and_return_type(self):
        for value,mode in ((None,'source_fail'),(1,'source_fail'),(np.bool_(True),'source_fail'),
                (True,'exception'),(True,'missing'),(True,'invalid_binding')):
            with self.subTest(value=value,mode=mode):
                result=review(records(value,mode=mode))
                self.assertEqual(result['transaction_status'],'INCONCLUSIVE')
                self.assertEqual(result['sleep_state'],'UNKNOWN')
                self.assertEqual(result['original_guard']['writer_status'],'FAILED')
                self.assertTrue(result['original_guard_allowed'])
                if mode in ('missing','invalid_binding'):self.assertEqual(result['native_counts']['attempted'],0)
                if mode=='exception':self.assertEqual(result['sleep_query'],'EXCEPTION')

    def test_context_loss_stops_guard_but_preserves_actual_bool_return(self):
        result=review(records(True,mode='context_invalid'))
        self.assertIs(result['raw_return']['value'],True)
        self.assertEqual(result['sleep_state'],'UNKNOWN')
        self.assertFalse(result['original_guard_allowed'])
        self.assertEqual(result['original_guard']['writer_status'],'NOT_RUN')
        self.assertEqual(result['original_source_status'],'PARTIAL')

    def test_original_small_difference_pass_ends_without_full_protocol_claim(self):
        result=review(records(False,mode='source_pass'))
        self.assertEqual(result['original_source_status'],'COMPLETE')
        self.assertTrue(result['diagnostic_endpoint'])
        self.assertNotIn('protocol_complete',result)
        self.assertEqual(result['sleep_state'],'API_REPORTED_FALSE')

    def test_no_trigger_uses_original_fixed_window_or_actual_prefix(self):
        for row,status in ((903,'NOT_REACHED'),(1023,'NOT_REPRODUCED')):
            with self.subTest(row=row):
                bundle=records(mode='equal',row=row);result=review(bundle)
                self.assertEqual(result['trigger_status'],status)
                self.assertEqual(result['sleep_query'],'NOT_RUN')
                self.assertFalse(any(r['event'].startswith(h.diagnostic.EVENT_PREFIX) for r in bundle[1]))

    def test_raw_stage_body_type_context_sample_and_query_count_tampering_rejected(self):
        original=records()
        for mode in ('stage','body','encoding','raw_type','owner_play','static_schema','sample',
                'native_count','second_query','velocity_reread','source_upgrade'):
            with self.subTest(mode=mode):
                bundle=copy.deepcopy(original)
                if mode in ('stage','body','encoding'):
                    bound=event(bundle,'binding')['binding']
                    bound[{'stage':'stage_id','body':'body_path','encoding':'encoded_body_path'}[mode]]=999
                elif mode=='raw_type':event(bundle,'returned')['raw_return']['type']='builtins.int'
                elif mode=='owner_play':
                    next(r for r in bundle[1] if r['event']=='sequential_legacy_entry')['identity']['playing']=False
                elif mode=='static_schema':event(bundle,'begin')['scope']['context']['identity']['stage_id']=321
                elif mode=='sample':bundle[3][0]['evidence']['sample']['root_com_velocity_w'][0]=1.
                elif mode=='native_count':event(bundle,'native_counts')['native_counts']['attempted']=0
                elif mode=='second_query':
                    extra=copy.deepcopy(event(bundle,'attempt'));extra['journal_sequence']=len(bundle[1])+1;bundle[1].append(extra)
                elif mode=='velocity_reread':
                    event(bundle,'binding').update(event='root_body_twist_reread_attempt')
                else:bundle[3][0]['evidence']['source_receipt']={'fake':'not_authorized'}
                with self.assertRaises((ValueError,KeyError,TypeError)):review(bundle)

    def test_first_difference_cannot_skip_prior_legal_row(self):
        import test_cr12_root_body_twist_reread_supervision as old
        bundle=records()
        # Reuse only the short helper that inserts one declared authenticated
        # earlier source packet group; no old tests or historical raw execute.
        entry,rows,samples,decisions,attempt=bundle
        entry['runtime']['root_body_twist_reread']=copy.deepcopy(entry['runtime']['root_link_sleep_state'])
        decisions[0]['evidence']['root_body_twist_reread']=copy.deepcopy(decisions[0]['evidence']['root_link_sleep_state'])
        old.add_earlier_difference(bundle)
        entry['runtime']['root_link_sleep_state']=copy.deepcopy(decisions[-1]['evidence']['root_link_sleep_state'])
        with self.assertRaisesRegex(ValueError,'earlier in-range'):review(bundle)

    def test_accepted_small_references_one_app_and_no_arm_from_bool(self):
        frozen=dict(prior_reread_reference={n:h.planar.sha(h.PRIOR/n) for n in h.REFERENCE_FILES},
            sleep_design_reference={n:h.planar.sha(h.ROOT/n) for n in h.DESIGN_FILES})
        self.assertTrue(h.read_prior(frozen))
        self.assertEqual((h.contract.LIMITS['apps'],h.contract.LIMITS['cumulative_tree_s']),(1,900))
        raw=dict(root_link_sleep_state=review(records()),protocol_complete=False,errors=[])
        result=h.outcome({'runtime':{}},dict(transfer_validation=raw,advance_allowed=False,
            all_owned_processes_exited=True,remaining_owned_pids=[]))
        self.assertTrue(result['diagnostic_success'])
        self.assertFalse(result['original_business_complete'])
        self.assertFalse(result['actual_arm_enable'])
        self.assertFalse(result['constructor_recovery_eligible'])
        self.assertFalse(result['engineering_recovery_eligible'])


if __name__=='__main__':unittest.main(verbosity=2)

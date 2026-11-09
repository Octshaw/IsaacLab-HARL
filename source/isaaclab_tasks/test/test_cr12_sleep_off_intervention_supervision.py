"""Short actual adapter/query events and injected USD configuration evidence.

Source prefixes are declared inputs to this narrow reviewer test. No complete
route, historical raw, native module or App is replayed.
"""
from collections import defaultdict
import copy
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import test_cr12_root_body_twist_reread_capture as capture
import test_cr12_sleep_off_override as overlay
import _cr12_sleep_off_intervention_supervision as h
from _cr12_mobile_native import RootMotionWriter


def records(points=((919,0.,False),(1023,0.,False))):
    f=capture.Fixture();rows=[];samples=[];decisions=[]
    ctx=capture.context();ctx['identity']['stage_id']=123
    def emit(event):
        event=copy.deepcopy(event);event.update(journal_sequence=len(rows)+1,
            legacy_owner_token=ctx['owner']['owner_token'],legacy_accepted_sequence=ctx['owner']['accepted_sequence'])
        rows.append(event)
    timing=copy.deepcopy(overlay.TIMING);timing['identity']=dict(ctx['identity'],playing=False)
    stage=overlay.Stage();record=overlay.apply(stage,timing=timing)
    verify=overlay.override.verify_sleep_off(stage,overlay.INFO,record,phase='PREPLAY',timing=timing,**overlay.MODULES)
    emit(dict(event='sleep_off_override_applied',override=record))
    emit(dict(event='sleep_off_override_verified',verification=verify))
    emit(dict(event='play_armed',identity=copy.deepcopy(ctx['identity'])))
    emit(dict(event='simulation_view_create_attempt'))
    emit(dict(event='task_station_planar_admission',clock=dict(post_count=2,completed_time_s=2*capture.NATIVE_DT)))
    old=f.adapter
    adapter=capture.TaskStationPlanarNumpyAdapter(f.sim,f.carrier,info=f.fx.info,model=f.fx.model,
        expected_bodies=capture.APPROVED_BODIES,usd_bodies=f.usd_bodies,configuration=f.configuration,
        selected_pd=capture.PD,ground_path=old.ground_path,clock=f.fx.clock,guard=f.guard,record=emit)
    answer=[False]
    def query(*args):
        if isinstance(answer[0],Exception):raise answer[0]
        return answer[0]
    adapter.enable_sleep_off_observations(profile=h.contract.CANDIDATE,attempt_id='SYNTHETIC_ONLY',
        query_sleep=query,encode_body_path=lambda path:456,context_now=lambda:copy.deepcopy(ctx),
        event_ref=lambda event:dict(event=event,journal_sequence=len(rows)))
    for row,difference,value in points:
        completed=row+2;ctx=capture.context(completed);ctx['identity']['stage_id']=123
        ctx['owner'].update(identity=dict(ctx['identity'],playing=True),view_identity=copy.deepcopy(ctx['view_identity']))
        f.fx.tick=completed;f.fx.time=completed*capture.NATIVE_DT
        f.art.values['get_root_velocities'][:]=0.;f.art.values['get_root_velocities'][0,4]=np.float32(difference)
        f.art.values['get_link_velocities'][:]=0.;answer[0]=value
        emit(dict(event='sequential_legacy_entry',**copy.deepcopy(ctx['owner'])))
        if not samples:
            sample=adapter.initialize()['first_sample']
            assert adapter.provider.read() is sample  # Original writer consumes initialization capture.
        else:
            sample=adapter.provider.read()
        emit(dict(event='mounted_native_sample',sample=capture.probe.plain(sample),clock=copy.deepcopy(ctx['clock'])))
        ref=dict(event='mounted_native_sample',journal_sequence=len(rows),clock=list(sample['clock']))
        transaction=adapter.observe_sleep_off(sample,relative_row=row,baseline_completed=2,native_sample_ref=ref)
        writer=RootMotionWriter.__new__(RootMotionWriter);writer.check_counts=defaultdict(int,identity=0,root_body=0)
        writer.maxima={};writer.provider=adapter.provider;before=dict(writer.check_counts)
        source=error=None
        try:RootMotionWriter._check_spatial(writer,sample)
        except Exception as exc:
            error=dict(type=type(exc).__name__,message=str(exc),category=exc.category,details=copy.deepcopy(exc.details))
            guard=dict(root_body_status='FAILED',writer_status='FAILED',writer_checks_before=before,
                writer_checks_after=dict(writer.check_counts),error=copy.deepcopy(error))
        else:
            guard=dict(root_body_status='PASSED',writer_status='PASSED',writer_checks_before=before,
                writer_checks_after=dict(writer.check_counts),error=None)
            source=dict(clock=list(sample['clock']),fixture='SYNTHETIC_OUTER_SOURCE_PREVALIDATED')
        point=adapter.record_sleep_off_original(row,guard=guard,source_status='COMPLETE' if source else 'PARTIAL',error=error)
        evidence=dict(status='COMPLETE' if source else 'PARTIAL',sample=capture.probe.plain(sample),
            source_receipt=source,error=error,sleep_off_comparison_observed=transaction['comparison_observed'])
        if point is not None:evidence['sleep_off_observation']=copy.deepcopy(point)
        emit(dict(event='mounted_drive_evidence_sample',evidence=evidence,clock=copy.deepcopy(ctx['clock'])))
        samples.append(sample);decisions.append(rows[-1])
    summary=adapter.sleep_off_observations_summary()
    entry=dict(runtime=dict(sleep_off_observations=summary,mounted_backend=dict(identity=copy.deepcopy(adapter.identity))))
    return entry,rows,samples,decisions,Path('SYNTHETIC_ONLY')


def review(bundle):return h.review_intervention(*bundle)
def event(bundle,name):return next(r for r in bundle[1] if r['event']==name)


class SleepOffSupervisionTests(unittest.TestCase):
    def test_two_fixed_equal_queries_complete_without_early_endpoint_or_park_claim(self):
        result=review(records())
        self.assertTrue(result['independently_verified'])
        self.assertEqual(result['fixed_rows_observed'],[919,1023])
        self.assertEqual([p['sleep_state'] for p in result['sleep_observations']],['API_REPORTED_FALSE']*2)
        self.assertEqual(result['parking_domain_comparison']['exact_inequality_rows'],0)
        self.assertEqual(result['total_native_counts'],dict(attempted=2,returned=2,exception=0))
        self.assertNotIn('protocol_complete',result)
        self.assertFalse(result['historical_baseline']['resource_closeout_pass'])

    def test_exact_difference_threshold_and_full_zero_are_separate(self):
        result=review(records(((918,1e-7,False),(919,1e-7,False),(950,.0002,False))))
        comparison=result['parking_domain_comparison']
        self.assertEqual(comparison['first_exact_inequality']['row'],918)
        self.assertEqual(comparison['first_original_threshold_exceeded']['row'],950)
        self.assertEqual(comparison['first_all_links_zero']['row'],918)
        self.assertFalse(comparison['first_all_links_zero']['root_all_zero'])
        self.assertEqual([p['row'] for p in result['sleep_observations']],[919,950])
        self.assertEqual(result['sleep_observations'][-1]['original_source_status'],'PARTIAL')
        self.assertEqual(result['sleep_observations'][-1]['original_guard']['writer_status'],'FAILED')

    def test_query_true_unknown_and_exception_keep_original_source_qualification(self):
        for answer,state in ((True,'API_REPORTED_TRUE'),(None,'UNKNOWN'),(1,'UNKNOWN'),(RuntimeError('query'),'UNKNOWN')):
            with self.subTest(answer=str(answer)):
                result=review(records(((919,0.,answer),)))
                point=result['sleep_observations'][0]
                self.assertEqual(point['sleep_state'],state)
                self.assertEqual(point['original_source_status'],'COMPLETE')
                self.assertEqual(point['original_guard']['writer_status'],'PASSED')

    def test_wrong_override_value_object_timing_and_second_property_rejected(self):
        original=records()
        for mode in ('zero_before','wrong_body','wrong_layer','late_apply','unrestored','other_property','extra_write','wrong_stage'):
            with self.subTest(mode=mode):
                bundle=copy.deepcopy(original);record=event(bundle,'sleep_off_override_applied')['override']
                if mode=='zero_before':record['before']['value']=0.
                elif mode=='wrong_body':record['prim_path']='/World/CR12Carrier'
                elif mode=='wrong_layer':record['session_layer']='asset.usd'
                elif mode=='late_apply':record['timing']['identity']['playing']=True
                elif mode=='unrestored':record['edit_target_restored']=False
                elif mode=='other_property':record['other_articulation_properties_after']['physxArticulation:stabilizationThreshold']=0.
                elif mode=='extra_write':record['physical_property_write_count']=2
                else:event(bundle,'play_armed')['identity']['stage_id']=321
                with self.assertRaises(ValueError):review(bundle)

    def test_query_schedule_type_context_packets_and_comparison_tampering_rejected(self):
        original=records()
        for mode in ('missing_fixed','extra_query','first_comparison','changed_sample','raw_type','wrong_stage','extra_velocity','summary_max'):
            with self.subTest(mode=mode):
                bundle=copy.deepcopy(original);summary=bundle[0]['runtime']['sleep_off_observations']
                if mode=='missing_fixed':summary['observations'].pop()
                elif mode=='extra_query':summary['observations'].append(copy.deepcopy(summary['observations'][0]))
                elif mode=='first_comparison':event(bundle,h.observation.EVENT_PREFIX+'begin')['first_comparison']['max_abs']=1.
                elif mode=='changed_sample':bundle[3][0]['evidence']['sample']['root_com_velocity_w'][0]=1.
                elif mode=='raw_type':event(bundle,h.observation.EVENT_PREFIX+'returned')['raw_return']['type']='builtins.int'
                elif mode=='wrong_stage':event(bundle,h.observation.EVENT_PREFIX+'binding')['binding']['stage_id']=321
                elif mode=='extra_velocity':event(bundle,h.observation.EVENT_PREFIX+'binding')['event']='root_body_twist_reread_attempt'
                else:summary['comparison_summary']['max_abs']=1.
                with self.assertRaises((ValueError,KeyError)):review(bundle)

    def test_physical_result_stops_even_when_resource_contract_failed(self):
        evidence=review(records())
        outer=dict(transfer_validation=dict(sleep_off_intervention=evidence,protocol_complete=True,errors=[]),
            advance_allowed=False,resource_closeout_pass=False,all_owned_processes_exited=True,remaining_owned_pids=[])
        outcome=h.outcome({'runtime':{}},outer)
        self.assertEqual(outcome['sleep_off_bypass_candidate'],'SUPPORTED_IN_THIS_BOUNDED_RUN')
        self.assertTrue(outcome['milestone_stop_required']);self.assertFalse(outcome['engineering_recovery_eligible'])
        self.assertFalse(outcome['actual_arm_enable'])
        self.assertFalse(evidence['historical_baseline']['resource_closeout_pass'])
        frozen=dict(prior_sleep_reference={name:h.planar.sha(h.PRIOR/name) for name in h.REFERENCE_FILES})
        self.assertTrue(h.read_prior(frozen))


if __name__=='__main__':unittest.main(verbosity=2)

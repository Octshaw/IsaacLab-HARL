"""Actual shared endpoint reducer and resolver; synthetic records, no simulator."""
import copy
import unittest
from unittest.mock import patch
from _cr12_mounted_readiness_supervision import _endpoint_state_checks


def fixture(profile='cr12_task_station_lifecycle_m1n2_v1',tasks=2):
    event='execution_endpoint_state'
    rows=[dict(event=event,journal_sequence=1,clock=dict(post_count=1025,completed_time_s=1025/120),evidence={'source':'SYNTHETIC_PREFIX'})]
    rows.append(dict(event='arm_positioning_prefix_complete',journal_sequence=2,boundary=[1025,1025/120],
        runtime=dict(static_event_refs={event:dict(event=event,journal_sequence=1)},
            execution_endpoint_state_evidence=copy.deepcopy(rows[0]['evidence']))))
    for task in range(tasks):
        clock=1625+1500*task
        rows.append(dict(event=event,journal_sequence=3+task,clock=dict(post_count=clock,completed_time_s=clock/120),
            evidence=dict(source='SYNTHETIC_TASK',task=task)))
    last=rows[-1]
    entry=dict(runtime=dict(profile=profile,static_event_refs={event:dict(event=event,journal_sequence=last['journal_sequence'])},
        execution_endpoint_state_evidence=copy.deepcopy(last['evidence'])),
        fabric_intervention=dict(snapshots=dict(execution_endpoint=copy.deepcopy(last['evidence']))))
    return entry,rows


class EndpointReviewTests(unittest.TestCase):
    def test_exact_dependency_refresh_only_for_explicit_cached_offline_review(self):
        import importlib
        import _cr12_two_task_continuation_supervision as n2
        decoded=dict(entry={'runtime':{}},raw_rows=[],prefix_verification={'kind':'SYNTHETIC_CPU'})
        for supplied,output,expected in ((True,'SYNTHETIC_CPU_OUTPUT',1),(True,None,0),(False,'SYNTHETIC_CPU_OUTPUT',0)):
            with self.subTest(supplied_cache=supplied,output=output):
                with patch.object(importlib,'reload',wraps=importlib.reload) as reload_call, \
                     patch.object(n2,'hydrate',return_value=decoded), \
                     patch.object(n2.arm,'_review_decoded',side_effect=ValueError('SYNTHETIC stop after dependency check')):
                    result=n2.raw_checks({},'.',shared=None,decoded=decoded if supplied else None,review_output_dir=output)
                self.assertEqual(reload_call.call_count,expected)
                self.assertFalse(result['complete'])
                if expected:
                    self.assertIs(reload_call.call_args.args[0],n2.planar.readiness)
                    record=result['offline_review_dependency_refresh']
                    self.assertEqual(record['module'],'_cr12_mounted_readiness_supervision')
                    self.assertEqual(record['sha256'],n2.planar.sha(n2.planar.readiness.__file__))
                    self.assertEqual(record['raw_decode_added'],0)
                else:self.assertNotIn('offline_review_dependency_refresh',result)

    def test_current_N2_exact_endpoint_route_and_negative_provenance(self):
        entry,rows=fixture()
        _endpoint_state_checks(entry,rows)
        for mode in ('stale_reference','bad_snapshot','prefix_changed','clock_repeated','extra_endpoint'):
            with self.subTest(mode=mode):
                e,r=copy.deepcopy(entry),copy.deepcopy(rows)
                if mode=='stale_reference':e['runtime']['static_event_refs']['execution_endpoint_state']['journal_sequence']=3
                elif mode=='bad_snapshot':e['fabric_intervention']['snapshots']['execution_endpoint']={}
                elif mode=='prefix_changed':r[1]['runtime']['execution_endpoint_state_evidence']={}
                elif mode=='clock_repeated':r[-1]['clock']=copy.deepcopy(r[-2]['clock'])
                else:r.append(dict(r[-1],journal_sequence=5,clock=dict(post_count=4000,completed_time_s=4000/120)))
                with self.assertRaises(ValueError):_endpoint_state_checks(e,r)

    def test_old_N1_and_singleton_contracts_remain(self):
        entry,rows=fixture('cr12_task_station_lifecycle_m1n1_v1',tasks=1)
        _endpoint_state_checks(entry,rows)
        entry['runtime']['profile']='LEGACY_SINGLETON'
        with self.assertRaises(ValueError):_endpoint_state_checks(entry,rows)
        _endpoint_state_checks(entry,[rows[-1]])


if __name__=='__main__':unittest.main()

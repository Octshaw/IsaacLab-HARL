"""Real team construction emits analytical native seams; never native physics."""
from __future__ import annotations
import copy
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_multi_robot_native import TeamFixture
from _cr12_multi_robot_provenance_review import NativeProvenanceSink,plain


def prefix():
    f=TeamFixture();first=f.initialize();f.rows.append(dict(event='m2_source_boundary',**first));f.consume()
    second=f.next();f.rows.append(dict(event='m2_source_boundary',**second));f.consume()
    return f.context,plain(f.rows)


def replay(context,rows):
    sink=NativeProvenanceSink(context)
    for i,row in enumerate(rows,1):sink.consume(row,dict(journal_sequence=i))
    return sink.finish()


class MultiRobotProvenanceReviewTests(unittest.TestCase):
    def test_actual_team_events_recompute_two_parameters_and_two_common_shares(self):
        context,rows=prefix();result=replay(context,rows)
        self.assertTrue(result['verified'],result);self.assertTrue(result['complete'],result)
        self.assertEqual(result['initial_parameters_checked'],[0,1]);self.assertEqual(result['exact_contact_views'],16)
        self.assertEqual(result['common_source_boundaries'],2);self.assertEqual(result['retained_source_payloads'],0)
        self.evidence=dict(result,ports='SYNTHETIC_NUMPY_NATIVE_PORTS',apps=0)

    def test_parameter_identity_sync_and_contact_mutations_rejected(self):
        context,rows=prefix()
        for mode in ('mass','declared_parameter','shared_child','missing_share','wrong_share','wrong_receipt',
                'duplicate_sync','contact_alias','contact_filter_changed','missing_capture'):
            with self.subTest(mode=mode):
                changed=copy.deepcopy(rows)
                def first(event,robot=None):return next(row for row in changed if row['event']==event
                    and (robot is None or row.get('robot_id')==robot))
                if mode=='mass':
                    next(row for row in changed if row['event']=='mounted_native_getter' and row['robot_id']==0
                        and row['scope']=='articulation' and row['api']=='get_masses')['packet']['values'][0][0]+=1.
                elif mode=='declared_parameter':first('mounted_parameter_admission',0)['evidence']['joints']['get_dof_stiffnesses'][0]+=1.
                elif mode=='shared_child':first('mounted_adapter_identity',1)['identity']['carrier_view_id']=first('mounted_adapter_identity',0)['identity']['carrier_view_id']
                elif mode=='missing_share':changed.remove(first('multi_robot_sync_share_consumed',1))
                elif mode=='wrong_share':first('multi_robot_sync_share_consumed',1)['articulation_view_id']+=1
                elif mode=='wrong_receipt':first('m2_source_boundary')['sync_receipt']['simulation_view_id']+=1
                elif mode=='duplicate_sync':
                    row=first('multi_robot_scene_sync_attempt');changed.insert(changed.index(row)+1,copy.deepcopy(row))
                elif mode=='contact_alias':
                    contacts=first('multi_robot_native_initialized')['contact_filters']
                    contacts[1]['agv']['native_view_id']=contacts[0]['agv']['native_view_id']
                elif mode=='contact_filter_changed':first('m2_source_boundary')['contacts'][0]['bodies']['agv']['identity']['filter_paths'].pop()
                else:changed.remove(first('multi_robot_boundary_capture'))
                result=replay(context,changed)
                self.assertFalse(result['verified'],(mode,result));self.assertFalse(result['complete'])

    def test_partial_sync_and_native_exception_do_not_claim_complete(self):
        context,rows=prefix();end=next(i for i,row in enumerate(rows) if row['event']=='multi_robot_sync_share_consumed')
        result=replay(context,rows[:end+1]+[dict(event='multi_robot_boundary_failure',type='RuntimeError',message='SYNTHETIC_FAILURE')])
        self.assertTrue(result['verified'],result);self.assertFalse(result['complete'])
        self.assertEqual(result['pending_sync'],1);self.assertEqual(result['common_source_boundaries'],0)


if __name__=='__main__':unittest.main()

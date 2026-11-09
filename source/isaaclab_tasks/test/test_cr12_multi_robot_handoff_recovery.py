"""Exact saved engineering-prefix reclassification; no raw, App, or replay."""
import copy
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_multi_robot_supervision as supervision

GROUP=ROOT/'logs/scan_assignment/20261030_cr12_m2_handoff_recovery'


class HandoffRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        attempt=GROUP/'attempt_01'
        cls.saved=[supervision.read_json(attempt/name) for name in
            ('result.json','supervisor_result.json','attempt_end.json','preflight.json','m2_independent_review.json')]
        cls.saved += [supervision.read_json(GROUP/'repro/attempt01_targeted_dispatch_window.json'),
            supervision.read_rows(GROUP/'repro/app_ledger.jsonl'),supervision.read_rows(attempt/'process_roles.jsonl')]

    def test_exact_saved_prefix_allows_only_the_named_supplement_and_preserves_STOP(self):
        before={name:supervision.sha(GROUP/'attempt_01'/name) for name in ('result.json','supervisor_result.json','attempt_end.json')}
        result=supervision.reclassify_handoff_timeout(GROUP/'attempt_01')
        self.assertTrue(result['engineering_recovery_eligible'],result['checks'])
        self.assertEqual(result['schema'],supervision.HANDOFF_REPAIR_SCHEMA)
        self.assertEqual(result['repair_action'],supervision.HANDOFF_REPAIR_ACTION)
        self.assertEqual(result['allowed_next_attempt'],2)
        self.assertTrue(result['original_verdict']['milestone_stop_required'])
        self.assertFalse(result['original_verdict']['engineering_recovery_eligible'])
        self.assertFalse(result['native_clean_claimed']);self.assertEqual(len(result['secondary_native_errors']),1)
        self.assertEqual(result['raw_reads'],0);self.assertFalse(result['historical_results_rewritten'])
        self.assertEqual(before,{name:supervision.sha(GROUP/'attempt_01'/name) for name in before})
        with self.assertRaises(ValueError):supervision.reclassify_handoff_timeout(GROUP/'attempt_02')
        self.evidence=dict(exact_current_saved_failure=True,original_STOP_preserved=True,
            exact_secondary_native_error_preserved=True,raw_reads=0,apps_created=0)

    def test_changed_primary_physics_targets_window_budget_or_resource_never_qualifies(self):
        for kind in ('primary','physics','setter','completion','permission','raw_binding','route_order',
                'resource','core_time','third_attempt','secondary_native'):
            with self.subTest(kind=kind):
                entry,outer,end,frozen,cache,window,ledger,roles=copy.deepcopy(self.saved)
                if kind=='primary':entry['runtime']['first_failure']['category']='PHYSICS_GUARD'
                elif kind=='physics':entry['runtime']['physics']['started']=3
                elif kind=='setter':entry['runtime']['multi_robot']['slots'][0]['adapter']['calls']['articulation.set_dof_position_targets']=1
                elif kind=='completion':entry['runtime']['multi_robot']['business']['counts']['completion_count']=1
                elif kind=='permission':cache['result']['transport']['event_counts']['m2_next_update_permitted']=2
                elif kind=='raw_binding':window['cached_raw_sha256']='0'*64
                elif kind=='route_order':next(row for row in window['rows'] if row['journal_sequence']==331)['event']='unexpected_route'
                elif kind=='resource':outer['resource_closeout_pass']=False
                elif kind=='core_time':next(row for row in roles if row['event']=='core_normal_exit_observed')['observed_at']=999.
                elif kind=='third_attempt':ledger.append(dict(event='process_created',attempt_index=2))
                else:entry['native_errors'][0]['message']='CUDA driver failure'
                checks=supervision.handoff_timeout_recovery_checks(entry,outer,end,frozen,cache,window,ledger,roles)
                self.assertFalse(all(checks.values()),checks)


if __name__=='__main__':unittest.main(verbosity=2)

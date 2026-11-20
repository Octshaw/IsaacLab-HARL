"""Shared formal business and independent metrics; native inputs SYNTHETIC."""
from pathlib import Path
import copy
import json
import subprocess
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_shared_requests_camera import SharedCameraFixture
from _cr12_multi_robot_bridge import AdministrativeHorizonReached,plain
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_shared_evaluation_stream import SharedEvaluationSink
from _cr12_shared_evaluation_provider import VERSION
from _cr12_compact_evidence import EvidenceIntegrityError


def configuration(scenario,method='nearest',seed=None):
    return dict(scenario=scenario.identity(),method=method,provider_version=VERSION,solver_seed=seed,
        instance_seed=None,source_version='SYNTHETIC_Q_BOUND_SOURCE',physics_dt=scenario.physics_dt,
        logical_business_dt=1/120,business_interval_limit=12696,evaluation_horizon_s=scenario.evaluation_horizon_s,
        run_instance_id='SYNTHETIC_SHARED_PRODUCTION_REQUESTS',episode_generation=0)


class SharedEvaluationBridgeTests(unittest.TestCase):
    def fixture(self,**kwargs):
        f=SharedCameraFixture(**kwargs);self.addCleanup(f.close);return f

    def test_real_three_request_business_projection_and_independent_solver_review(self):
        f=self.fixture();f.complete_uneven()
        metric=SharedEvaluationSink(f.scenario)
        metric.consume(dict(event='m2_evaluation_configuration',configuration=configuration(f.scenario)),dict(journal_sequence=1))
        business=BusinessCameraSink(require_complete=True,scenario=f.scenario)
        for number,(event,payload) in enumerate(f.events,2):
            row=dict(event=event,**plain(payload));ref=dict(journal_sequence=number)
            business.consume(row,ref);metric.consume(row,ref)
        business.finish();metric.finish()
        self.assertEqual(business.errors,[])
        self.assertEqual(metric.errors,[])
        # This CPU chain intentionally saves no PNGs. The independent full
        # event schema must retain C4 yet reject the missing-artifact chain.
        self.assertFalse(metric.verified)
        result=metric.result
        self.assertEqual(result['consistency']['errors'],['TERMINAL_ACK_CHAIN_OR_COUNT'])
        self.assertEqual(result['completion']['per_robot_tasks'],[1,3])
        self.assertEqual(result['completion']['per_binding_delivery_count'],4)
        self.assertEqual(result['completion']['distinct_completion_receipt_ids'],[1,2,3])
        self.assertEqual(result['completion']['camera_retirements'],4)
        self.assertEqual(result['completion']['adapter_retirements'],4)
        self.assertAlmostEqual(result['timing']['time_to_all_complete_s'],36*f.scenario.physics_dt)
        self.assertIsNone(result['cost']['actual_AGV'][0]['total_translation_m'])
        self.assertFalse(result['completion']['lifecycle_chain_complete']) # no saved PNG produced by this CPU chain
        self.assertIsNone(result['completion']['episode_success'])
        self.assertTrue(result['progress']['normalized_auc_H']>0.)
        self.assertEqual(result['lifecycle_counts']['decision_valid_rows'],4)
        self.evidence=dict(scope='CPU_CANONICAL_FORMAL_CAMERA_GUARD_AND_INDEPENDENT_METRICS_SYNTHETIC_PHYSICS',
            metrics=result,business=business.summary())

    def test_random_original_provider_and_shared_business_review_same_entry(self):
        f=self.fixture(proposal_method='seeded_random',solver_seed=17)
        f.complete_uneven()
        reviewer=BusinessCameraSink(require_complete=True,scenario=f.scenario,method='seeded_random',solver_seed=17)
        for index,(name,payload) in enumerate(f.events,1):reviewer.consume(dict(event=name,**plain(payload)),dict(journal_sequence=index))
        reviewer.finish();self.assertEqual(reviewer.errors,[])
        self.assertEqual(f.bridge.counts['completion_count'],4)
        self.assertTrue(all('nearest' not in row for row in f.bridge.decisions))
        self.evidence=dict(scope='CPU_RANDOM_ONLY',decisions=f.bridge.decisions,review=reviewer.summary())

    def test_recycled_python_ids_across_completed_blocks_preserve_lifetime_guards(self):
        f=self.fixture();f.complete_uneven()
        rows=[dict(event=name,**plain(payload)) for name,payload in f.events]
        # Python may recycle released objects' addresses. The journal's block
        # ordinal and begin/end lifetime, not address uniqueness, distinguish
        # successive original software blocks.
        for row in rows:
            if 'Ak_identity' in row:row['Ak_identity']=101
            if row['event']=='m2_block_begin':row['window_identity']=102
        def project(items):
            sink=BusinessCameraSink(require_complete=True,scenario=f.scenario)
            for number,row in enumerate(items,1):sink.consume(row,dict(journal_sequence=number))
            sink.finish();return sink
        accepted=project(rows)
        self.assertEqual(accepted.errors,[])
        self.assertEqual(accepted.block_count,3)
        self.assertEqual(accepted.completed,{0,1,2,3})
        mutations=(('m2_block_begin','block_index',99,'block ordinal discontinuity'),
            ('m2_block_begin','domain_identity',999,'multiple business domains'),
            ('m2_block_complete','Ak_identity',999,'block Ak/start mismatch'))
        for event,key,value,message in mutations:
            with self.subTest(field=key):
                changed=copy.deepcopy(rows)
                matches=[row for row in changed if row['event']==event]
                matches[1][key]=value
                with self.assertRaisesRegex(EvidenceIntegrityError,message):project(changed)
        self.evidence=dict(scope='CPU_ORIGINAL_BUSINESS_EVENTS_WITH_ID_ADDRESS_REUSE',
            accepted_blocks=accepted.block_count,negative_mutations=[item[1] for item in mutations],
            reviewer=accepted.summary())

    def test_last_legal_D12_four_C_has_success_precedence(self):
        f=self.fixture();f.begin();f.start_capture((0,1));f.data_off((0,1));f.intervals();f.finish((0,1))
        f.begin();f.start_capture((0,1));f.data_off((0,1))
        # Real original software advances all common D12 blocks; no counter edit.
        for _ in range(1056):f.intervals();f.finish();f.begin()
        f.intervals();last=f.finish((0,1))
        self.assertEqual(f.bridge.counts['business_intervals'],12696)
        self.assertTrue(f.bridge.finished)
        self.assertEqual(last['outcome']['terminated'],[True]);self.assertEqual(last['outcome']['truncated'],[False])
        self.assertEqual(f.bridge.counts['terminal_ack_count'],1)
        self.evidence=dict(scope='CPU_ORIGINAL_1058_D12_SYNTHETIC_BOUNDARIES',intervals=12696,counts=f.bridge.counts)

    def test_incomplete_exact_horizon_preserves_authority_and_live_binding(self):
        f=self.fixture();f.begin();original=[f.bridge.adapter.binding_for(r) for r in (0,1)]
        for _ in range(1057):f.intervals();f.finish();f.begin()
        f.intervals()
        f.finish()
        outcome=f.bridge.last_outcome
        self.assertEqual(f.bridge.counts['business_intervals'],12696)
        self.assertEqual(outcome.terminated.tolist(),[False]);self.assertEqual(outcome.truncated.tolist(),[True])
        self.assertFalse(bool(outcome.result.completed_tasks.any()));self.assertFalse(bool(outcome.result.released_tasks.any()))
        self.assertEqual(f.bridge.counts['terminal_ack_count'],1)
        self.assertEqual(f.bridge.counts['logical_rebuild_count'],0)
        for r in (0,1):self.assertIs(f.bridge.adapter.binding_for(r),original[r])
        self.assertTrue(f.bridge.writes_closed)
        self.assertIsNotNone(f.bridge.administrative_horizon)
        self.assertIsNone(f.bridge.failure)
        self.assertTrue(f.bridge.finished)
        with self.assertRaises(RuntimeError):f.begin()
        self.evidence=dict(scope='CPU_ORIGINAL_TIME_LIMIT_NO_FAKE_C_RELEASE_OR_ACK',counts=f.bridge.counts,
            administrative_horizon=f.bridge.administrative_horizon)

    def test_fresh_standalone_review_import_and_missing_raw_structured(self):
        with tempfile.TemporaryDirectory(prefix='cr12_shared_review_cpu_') as directory:
            code="import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from _cr12_multi_robot_review import review_attempt_raw;v=review_attempt_raw(Path(sys.argv[2])/'missing.jsonl',identity={'profile':'cr12_task_station_lifecycle_m2n4_shared_eval_v1'});print(json.dumps({'verified':v['verified'],'errors':v['errors'],'native_imports':[k for k in sys.modules if k.split('.')[0] in ('omni','carb','isaacsim','isaaclab','pxr')]}))"
            p=subprocess.run([sys.executable,'-X','utf8','-B','-c',code,str(ROOT/'scripts/environments'),directory],capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(p.returncode,0,p.stderr)
            value=json.loads(p.stdout);self.assertFalse(value['verified']);self.assertEqual(value['native_imports'],[])
            saved=json.loads((Path(directory)/'evaluation_metrics.json').read_text(encoding='utf-8'))
            self.assertFalse(saved['verified']);self.assertTrue(saved['errors'])
            self.evidence=dict(scope='FRESH_CPU_PROCESS_NO_NAMESPACE_PRELOAD',result=value)


if __name__=='__main__':unittest.main(verbosity=2)

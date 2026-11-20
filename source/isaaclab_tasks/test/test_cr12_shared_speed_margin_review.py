"""Versioned review/evaluation boundaries; all devices and poses SYNTHETIC."""
from pathlib import Path
import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_shared_speed_margin_profile as profile
from _cr12_shared_task_scenario import load_scenario
from _cr12_shared_evaluation_stream import SharedEvaluationSink
from _cr12_shared_evaluation import reduce_trace
from _cr12_multi_robot_numeric_review import RouteMotionDiagnostics,NumericSourceSink
from _cr12_multi_robot_bridge import AdministrativeHorizonReached,plain
from test_cr12_shared_requests_camera import SharedCameraFixture
from test_cr12_shared_evaluation_metrics import _meta,_complete_trace
import test_cr12_shared_evaluation_stream as stream_q


def configuration(scenario):
    value=dict(scenario=scenario.identity(),method='nearest',solver_seed=None,instance_seed=None,
        source_version='SYNTHETIC_FORMAL_Q',physics_dt=scenario.physics_dt,logical_business_dt=1/120,
        business_interval_limit=scenario.business_interval_limit,evaluation_horizon_s=scenario.evaluation_horizon_s)
    if scenario.planning_policy is not None:
        value.update(execution_profile=scenario.profile,planning_policy=scenario.planning_policy.identity(),
            metric_schema='cr12_shared_task_evaluation_metrics_v1')
    return value


class SpeedMarginEvaluationTests(unittest.TestCase):
    def test_exact_configuration_rejects_mixed_profile_policy_H(self):
        scenario=profile.load_scenario();original=configuration(scenario)
        for key,value in (('execution_profile',load_scenario().profile),('planning_policy',None),
                ('evaluation_horizon_s',load_scenario().evaluation_horizon_s),('business_interval_limit',12696),
                ('logical_business_dt',scenario.physics_dt),('scenario',load_scenario().identity()),
                ('metric_schema','WRONG_METRIC_VERSION'),('metric_schema',None)):
            with self.subTest(field=key):
                c=copy.deepcopy(original);c[key]=value;sink=SharedEvaluationSink(scenario)
                sink.consume(dict(event='m2_evaluation_configuration',configuration=c),dict(journal_sequence=1))
                self.assertTrue(sink.errors,key)
        sink=SharedEvaluationSink(scenario)
        sink.consume(dict(event='m2_evaluation_configuration',configuration=original),dict(journal_sequence=1))
        sink.finish();self.assertEqual(sink.errors,[])
        self.assertEqual(sink.result['identity']['planning_policy'],profile.PLANNING_POLICY.identity())
        self.assertEqual(sink.result['identity']['metric_schema'],'cr12_shared_task_evaluation_metrics_v1')
        self.assertEqual(sink.result['progress']['evaluation_horizon_s'],14100*scenario.physics_dt)
        legacy=SharedEvaluationSink(load_scenario())
        legacy.consume(dict(event='m2_evaluation_configuration',configuration=configuration(load_scenario())),dict(journal_sequence=1))
        legacy.finish();self.assertEqual(legacy.errors,[])
        self.assertNotIn('planning_policy',legacy.result['identity'])

    def test_new_H_early_success_partial_failure_and_post_C_failure(self):
        H=profile.EVALUATION_HORIZON_S
        identity=dict(execution_profile=profile.CANDIDATE,planning_policy=profile.PLANNING_POLICY.identity())
        full=_complete_trace()
        early=reduce_trace(_meta(evaluation_horizon_s=H,observed_until_s=6.1,**identity),full)
        self.assertEqual(early['timing']['time_to_all_complete_s'],6.)
        self.assertAlmostEqual(early['progress']['normalized_auc_H'],(.5*4+H-6)/H)
        self.assertEqual(early['progress']['horizon_status'],'ALL_C_ABSORBING_STATISTICAL_TAIL_NO_EXTRA_PHYSICS')
        partial=reduce_trace(_meta(evaluation_horizon_s=H,observed_until_s=4.,observed_end_reason='EXECUTION_FAILURE',**identity),
            [r for r in full if r['t_s']<=4])
        self.assertIsNone(partial['progress']['normalized_auc_H']);self.assertIsNone(partial['timing']['time_to_all_complete_s'])
        self.assertEqual(partial['completion']['unique_tasks'],[0,1])
        after=reduce_trace(_meta(evaluation_horizon_s=H,observed_until_s=6.1,resource_closeout_status='FAIL',**identity),full)
        self.assertEqual(after['completion']['unique_tasks'],[0,1,2,3]);self.assertFalse(after['completion']['episode_success'])

    def test_unaccepted_final_copied_source_does_not_complete_actual_path(self):
        scenario=profile.load_scenario();sink=SharedEvaluationSink(scenario)
        poses=stream_q.SharedEvaluationStreamTests().poses
        rows=[dict(event='m2_evaluation_configuration',configuration=configuration(scenario)),
            dict(event='m2_source_boundary',samples=poses(2,0,0)),
            dict(event='m2_business_origin',physics_step=2,physics_time=2*scenario.physics_dt),
            dict(event='m2_source_boundary',samples=poses(3,.0005,0)),
            dict(event='m2_interval_phase',source_step=3,source_time=3*scenario.physics_dt,
                robots={r:dict(phase='ROUTE',source_ref=dict(physics_step=3)) for r in (0,1)}),
            dict(event='m2_interval',physics_step=3,physics_time=3*scenario.physics_dt),
            dict(event='m2_source_boundary',samples=poses(4,.001,0)),
            dict(event='failure',message='SYNTHETIC writer rejected last source')]
        for i,row in enumerate(rows,1):sink.consume(row,dict(journal_sequence=i))
        sink.finish();self.assertEqual(sink.errors,[])
        actual=sink.result['cost']['actual_AGV'][0]
        self.assertEqual(actual['total_translation_m'],.0005)
        self.assertEqual(actual['accepted_source_prefix_end_step'],3)
        self.assertEqual(actual['last_acquired_source_step'],4)
        self.assertIsNone(actual['full_attempt_translation_m'])
        self.assertEqual(actual['full_attempt_path_status'],'UNKNOWN')

    def fixture(self):
        f=SharedCameraFixture(scenario=profile.load_scenario());self.addCleanup(f.close);return f

    def test_last_legal_1175_D12_C_success_precedes_horizon(self):
        f=self.fixture();f.begin();f.start_capture((0,1));f.data_off((0,1));f.intervals();f.finish((0,1))
        f.begin();f.start_capture((0,1));f.data_off((0,1))
        for _ in range(1173):f.intervals();f.finish();f.begin()
        f.intervals();last=f.finish((0,1))
        self.assertEqual(f.bridge.counts['business_intervals'],14100)
        self.assertEqual(last['outcome']['terminated'],[True]);self.assertEqual(last['outcome']['truncated'],[False])
        self.assertEqual(f.bridge.counts['terminal_ack_count'],1)
        self.evidence=dict(scope='ORIGINAL_BUSINESS_1175_D12_SYNTHETIC_BOUNDARIES',counts=f.bridge.counts)

    def test_incomplete_exact_v2_horizon_does_not_fake_release_or_ACK(self):
        # Incomplete TASKS, but 1175 complete D12 blocks: C1 commits TIME_LIMIT.
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_lifecycle_transition_contract import TerminationReason
        f=self.fixture();f.begin();bindings=[f.bridge.adapter.binding_for(r) for r in (0,1)]
        for _ in range(1174):f.intervals();f.finish();f.begin()
        f.intervals()
        self.assertTrue(f.bridge.block_ready)
        before=f.bridge.current().lifecycle_state
        ownership=before.ownership.clone();episode=bindings[0].episode_generation
        last=f.finish()
        self.assertEqual(f.bridge.counts['business_intervals'],14100)
        self.assertEqual(f.bridge.counts['blocks_completed'],1175)
        self.assertEqual(last['end_step']-last['start_step'],12)
        self.assertEqual(len(last['intervals']),12)
        self.assertEqual(f.bridge.last_outcome.terminated.tolist(),[False])
        self.assertEqual(f.bridge.last_outcome.truncated.tolist(),[True])
        self.assertEqual(f.bridge.counts['terminal_ack_count'],1)
        self.assertEqual(f.bridge.counts['logical_rebuild_count'],0)
        self.assertFalse(bool(f.bridge.last_outcome.result.completed_tasks.any()))
        self.assertFalse(bool(f.bridge.last_outcome.result.released_tasks.any()))
        for r in (0,1):self.assertIs(f.bridge.adapter.binding_for(r),bindings[r])
        terminal,=f.bridge.last_result.terminal_historical_payload
        self.assertEqual(terminal.termination_reason,int(TerminationReason.TIME_LIMIT))
        self.assertEqual(terminal.episode_generation,episode)
        self.assertEqual(terminal.transition_generation,int(f.bridge.last_outcome.result.transition_generation.item()))
        self.assertEqual(terminal.authority_receipt_id,int(f.bridge.last_outcome.result.authority_receipt_id.item()))
        self.assertEqual(terminal.facts_consume_token,int(f.bridge.last_outcome.result.facts_consume_token.item()))
        self.assertEqual(terminal.updated_ownership.tolist(),ownership[0].tolist())
        sidecar=terminal.optional_sidecar
        self.assertIsNotNone(sidecar)
        self.assertFalse(sidecar.physical_provenance['post_reset_reconstruction'])
        self.assertEqual(sidecar.physical_provenance['physical_source']['physical_problem_source'],
            'copied current two-robot D12 native boundary')
        self.assertTrue(f.bridge.finished);self.assertTrue(f.bridge.writes_closed)
        self.assertIsNone(f.bridge.failure)
        self.assertIsNone(f.bridge.administrative_horizon['collector_committed']) # This fixture has no learner.
        with self.assertRaises(RuntimeError):f.begin()
        self.evidence=dict(scope='ORIGINAL_AUTHORITY_V2_HORIZON_NOT_NATIVE',counts=f.bridge.counts)

    def test_fresh_actual_entry_review_import_without_test_namespace(self):
        with tempfile.TemporaryDirectory(prefix='cr12_v2_review_cpu_') as directory:
            code="import sys,json;from pathlib import Path;sys.path.insert(0,sys.argv[1]);import run_cr12_shared_speed_margin as entry;from _cr12_multi_robot_review import review_attempt_raw;v=review_attempt_raw(Path(sys.argv[2])/'missing.jsonl',identity={'profile':entry.contract.CANDIDATE});print(json.dumps({'verified':v['verified'],'errors':v['errors'],'native_imports':[k for k in sys.modules if k.split('.')[0] in ('omni','carb','isaacsim','isaaclab','pxr')],'test_imports':[k for k in sys.modules if k.startswith('test_') or 'cpu_support' in k],'profile':entry.contract.CANDIDATE}))"
            p=subprocess.run([sys.executable,'-X','utf8','-B','-c',code,str(ROOT/'scripts/environments'),directory],capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(p.returncode,0,p.stderr)
            result=json.loads(p.stdout);self.assertFalse(result['verified'])
            self.assertEqual(result['native_imports'],[]);self.assertEqual(result['test_imports'],[])
            self.assertEqual(result['profile'],profile.CANDIDATE)
            saved=json.loads((Path(directory)/'evaluation_metrics.json').read_text(encoding='utf-8'))
            self.assertFalse(saved['verified']);self.assertTrue(saved['errors'])

    def test_formal_entry_short_source_prefix_and_independent_review(self):
        from test_cr12_shared_speed_margin_runtime import export_entry_prefix
        from _cr12_multi_robot_review import review_attempt_raw
        with tempfile.TemporaryDirectory(prefix='cr12_v2_formal_entry_') as directory:
            exported=export_entry_prefix(Path(directory))
            result=review_attempt_raw(exported['raw_path'],identity=exported['identity'],
                expected_prefixes=[exported['prefix']])
            self.assertFalse(result['complete'])
            numeric=result['native']['numeric']
            self.assertIsNotNone(numeric)
            self.assertTrue(numeric['prefix_verified'],numeric['first_failure'])
            self.assertEqual(result['errors'],[])
            self.assertEqual(numeric['scenario'],profile.load_scenario().identity())
            self.assertEqual([len(h) for h in numeric['route_history']],[1,1])
            motion=result['native']['route_motion_diagnostics']
            self.assertEqual(motion['errors'],0,motion)
            self.assertEqual(len(motion['routes']),2)
            self.assertTrue(any(r['observed_speed_peak']['actual_margin_mps']<0 for r in motion['routes']))
            self.assertTrue(any(r['observed_sources']>r['accepted_sources'] for r in motion['routes']))
            self.assertEqual(result['evaluation']['result']['identity']['execution_profile'],profile.CANDIDATE)
            self.assertIsNone(result['evaluation']['result']['timing']['time_to_all_complete_s'])
            failure=exported['summary']['first_failure']
            self.assertEqual(failure['details']['metric'],'base_linear_speed_mps')
            self.assertEqual(failure['details']['threshold'],.1+5e-6)
            self.assertFalse(failure['failure_context']['slots'][0]['source_accepted'])
            self.evidence=dict(scope=exported['scope'],numeric=numeric,motion=motion,
                failure=exported['summary'].get('first_failure'),review_errors=result['errors'])


class SpeedMarginDiagnosticTests(unittest.TestCase):
    def test_same_N900_old_policy_cannot_pass_v2_independent_rebuild(self):
        import _cr12_task_station_planar_contract as planar
        from _cr12_mobile_base import se2_pose
        scenario=profile.load_scenario();pose=se2_pose(*scenario.initial_station(1))
        p,q=planar.pc.pose_to_wxyz(pose)
        sample=dict(clock=[2,2*scenario.physics_dt],body_poses={'agv':pose},
            carrier=dict(pose=pose,pose_xyzw=np.r_[p,q[1:],q[0]].astype(np.float32).astype(float)))
        args=dict(robot_id=1,task_id=2,first_route=True)
        current=planar.compile_trajectory(sample,profile=scenario.profile,scenario=scenario,
            planning_policy=scenario.planning_policy,**args)
        old=load_scenario()
        legacy=planar.compile_trajectory(sample,profile=old.profile,scenario=old,**args)
        self.assertEqual(current['route_steps'],legacy['route_steps'])
        self.assertEqual(current['route_steps'],900)
        context=dict(robots=[{'model':None},{'model':None}],scenario=scenario.identity())
        for label,plan in (('correct',current),('old_policy',legacy),('missing_policy',{k:v for k,v in current.items() if k!='planning_policy'})):
            with self.subTest(case=label):
                sink=NumericSourceSink(context,scenario=scenario);sink.sources[1]=sample
                accepted=sink.consume(dict(event='m2_route_begin',robot_id=1,task_id=2,first_route=True,
                    clock=sample['clock'],plan=plain(plan)),dict(journal_sequence=1))
                self.assertEqual(accepted,label=='correct')
                if label!='correct':self.assertIn('Independent compiled route differs',sink.failure['message'])

    def test_copied_rejected_source_offline_premises_never_becomes_receipt(self):
        scenario=profile.load_scenario();sink=RouteMotionDiagnostics(scenario);H=scenario.physics_dt
        def sample(step,x,velocity):
            pose=np.eye(4);pose[0,3]=x
            return dict(clock=[step,step*H],identity={'root':'SYNTHETIC_R0'},root_pose=pose,
                body_poses={'agv':pose},root_link_velocity_w=np.array([velocity,0,0,0,0,0]),
                carrier=dict(identity={'carrier':'SYNTHETIC_C0'},pose=pose))
        targets=np.asarray([[0.,0,0,0,0,0,1],[.0005,0,0,0,0,0,1],[.001,0,0,0,0,0,1]],dtype=np.float32)
        plan=dict(metrics={'measurements':4},route_steps=0,target_count=3,targets_xyzw=targets,M0=np.eye(4),
            planning_policy=profile.PLANNING_POLICY.manifest(),route_cap=3630)
        rows=[dict(event='m2_source_boundary',samples=[sample(2,0,0)]),
            dict(event='m2_route_begin',robot_id=0,task_id=1,clock=[2,2*H],plan=plan)]
        for local in range(1,4):
            rows.extend([dict(event='m2_carrier_target_before',robot_id=0,target_index=local-1,clock=[local+1,(local+1)*H],target=targets[local-1][None]),
                dict(event='m2_carrier_target_return',robot_id=0,target_index=local-1,clock=[local+1,(local+1)*H],returned=True),
                dict(event='m2_source_boundary',samples=[sample(local+2,float(targets[local-1,0]),0. if local==1 else .100045108213852 if local==3 else float(targets[1,0])/H)])])
            if local<3:rows.append(dict(event='m2_slot_source',robot_id=0,clock=[local+2,(local+2)*H],phase='MOVE'))
        for i,row in enumerate(rows,1):sink.consume(row,dict(journal_sequence=i))
        report=sink.summary();self.assertEqual(report['errors'],0)
        route=report['routes'][0]
        self.assertEqual((route['observed_sources'],route['accepted_sources'],route['accepted_consumptions']),(3,2,2))
        self.assertLess(route['observed_speed_peak']['actual_margin_mps'],0)
        self.assertFalse(route['observed_speed_peak']['runtime_source_accepted'])
        self.assertEqual(route['last_observed']['runtime_later_checks_executed'],'UNKNOWN')
        self.assertEqual(route['premises_fail'],1)
        sink.consume(dict(event='m2_source_boundary',samples=[sample(6,.001,0.)]),dict(journal_sequence=99))
        self.assertEqual(sink.summary()['routes'][0]['last_observed']['premises_status'],
            'NOT_APPLICABLE_OUTSIDE_ACTIVE_TARGET_CONSUMPTION')
        self.assertEqual(sink.summary()['native_operations'],0)


if __name__=='__main__':unittest.main(verbosity=2)

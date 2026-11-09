"""One-pass projection/partial closeout tests; all physical poses SYNTHETIC."""
from pathlib import Path
import math
import sys
import tempfile
import unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_shared_task_scenario import load_scenario
from _cr12_shared_evaluation_stream import SharedEvaluationSink
from _cr12_multi_robot_stream import review_stream
from _cr12_compact_evidence import TrackedDurableJournal
from test_cr12_shared_evaluation_bridge import configuration
from test_cr12_shared_requests_camera import SharedCameraFixture
from _cr12_multi_robot_bridge import plain


class SharedEvaluationStreamTests(unittest.TestCase):
    def test_declared_native_getter_and_camera_coupled_counts(self):
        from _cr12_multi_robot_provenance_review import NativeProvenanceSink
        from _cr12_multi_robot_business_review import BusinessCameraSink
        native=NativeProvenanceSink(source_limit=12700,target_getter_limits=(23703,24377),target_getter_total=96160)
        # Boundary arithmetic over original getter events; no native call.
        getter=dict(event='mounted_native_getter',robot_id=0,scope='articulation',api='get_dof_position_targets',
            before_clock=[1,.01],after_clock=[1,.01],packet=dict(descriptor=dict(type='numpy.ndarray',device='cpu',dtype='float32',
                contiguous=True,shape=[1,6]),values=[[0.]*6]))
        for i in range(23703):self.assertTrue(native.consume(getter,dict(journal_sequence=i+1)))
        self.assertFalse(native.consume(getter,dict(journal_sequence=23704)))
        self.assertEqual(native.target_getter_counts[0]['position'],23704)
        self.assertIn('cap exceeded',native.failure['message'])
        business=BusinessCameraSink(require_complete=False,scenario=load_scenario())
        for r in (0,1):
            for _ in range(2400):business._camera_count('graphics_queries',r)
        with self.assertRaises(Exception):business._camera_count('graphics_queries',1)
        self.assertEqual(business.camera_counts['graphics_queries'],[2400,2401])

    def poses(self,step,x,y,yaw=0.):
        pose=np.eye(4);c,s=math.cos(yaw),math.sin(yaw)
        pose[:2,:2]=[[c,-s],[s,c]];pose[:2,3]=[x,y]
        return [dict(clock=[step,step*load_scenario().physics_dt],body_poses={'agv':pose.tolist()}) for _ in (0,1)]

    def stream(self,missing=False):
        scenario=load_scenario();sink=SharedEvaluationSink(scenario);self.seq=0
        def emit(event,**fields):
            self.seq+=1;sink.consume(dict(event=event,**fields),dict(journal_sequence=self.seq))
        emit('m2_evaluation_configuration',configuration=configuration(scenario))
        emit('m2_source_boundary',samples=self.poses(10,0,0))
        emit('m2_business_origin',physics_step=10,physics_time=10*scenario.physics_dt)
        for i,(x,y,yaw) in enumerate(((1,0,.1),(1,1,.2),(1.1,1,.21)),11):
            if missing and i==12:continue
            emit('m2_source_boundary',samples=self.poses(i,x,y,yaw))
            emit('m2_interval_phase',source_step=i,source_time=i*scenario.physics_dt,
                robots={r:dict(phase='IDLE_MAINTENANCE' if i==13 else 'ROUTE',source_ref=dict(physics_step=i)) for r in (0,1)})
            emit('m2_interval',physics_step=i,physics_time=i*scenario.physics_dt)
        sink.finish();return sink

    def test_original_interval_phase_and_adjacent_pose_cost_are_separate_axes(self):
        sink=self.stream();self.assertTrue(sink.verified,sink.errors)
        r=sink.result;a=r['cost']['actual_AGV'][0]
        self.assertAlmostEqual(a['total_translation_m'],2.1)
        self.assertAlmostEqual(a['total_abs_yaw_rad'],.21)
        self.assertAlmostEqual(a['observed_segment_subtotals']['IDLE']['translation_m'],.1)
        self.assertAlmostEqual(r['workload']['phase_seconds_by_robot'][0]['MOVE'],2*load_scenario().physics_dt)
        self.assertEqual(sink.summary()['retained_full_source_payloads'],0)
        self.assertLessEqual(sink.summary()['retained_adjacent_AGV_poses'],4)
        self.evidence=r

    def test_missing_source_is_unknown_with_observed_adjacent_subtotal(self):
        sink=self.stream(missing=True);self.assertTrue(sink.verified,sink.errors)
        a=sink.result['cost']['actual_AGV'][0]
        self.assertIsNone(a['total_translation_m'])
        self.assertEqual(a['missing_adjacent_pairs'],1)
        self.assertEqual(a['observed_segment_subtotals']['MOVE']['translation_m'],1.)

    def test_partial_raw_and_other_sink_exception_preserve_canonical_C_metrics(self):
        class FailingSink:
            def consume(self,row,ref):pass
            def finish(self):raise RuntimeError('SYNTHETIC independent reviewer finish error')
            def summary(self):return dict(verified=False,name='SYNTHETIC failing reviewer')
        f=SharedCameraFixture();self.addCleanup(f.close);f.complete_uneven()
        with tempfile.TemporaryDirectory(prefix='cr12_shared_projection_') as directory:
            path=Path(directory)/'probe_trace.jsonl';identity=dict(profile=f.scenario.profile,scope='CPU_SYNTHETIC')
            journal=TrackedDurableJournal(path,identity=identity)
            journal.write(dict(event='m2_evaluation_configuration',configuration=configuration(f.scenario)))
            for event,payload in f.events:journal.write(dict(event=event,**plain(payload)))
            sink=SharedEvaluationSink(f.scenario)
            result=review_stream(path,identity=identity,sinks=[FailingSink(),sink])
            self.assertFalse(result['integrity_verified']) # no fabricated seal
            self.assertEqual(result['decode_passes'],1)
            self.assertIsNotNone(sink.result)
            self.assertEqual(sink.result['completion']['unique_tasks'],[0,1,2,3])
            self.assertEqual(sink.result['completion']['per_binding_delivery_count'],4)
            self.assertTrue(any(x.get('stage')=='SINK_FINISH' for x in result['errors']))
            self.assertFalse(sink.verified) # PNGs intentionally absent in CPU fixture
            self.evidence=dict(transport={k:result[k] for k in ('rows','bytes_read','decode_passes','errors')},
                metrics=sink.result,scope='CANONICAL_C_PREFIX_RETAINED_NOT_FULL_RUNTIME_SUCCESS')


if __name__=='__main__':unittest.main(verbosity=2)

"""Real diagnostic JSONL, SYNTHETIC CPU device/Physics ports; never starts Kit."""
from pathlib import Path
from types import SimpleNamespace
import copy,json,os,shutil,sys,tempfile,unittest
import numpy as np
R=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(R/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_high_configuration_probe import Fixture,c

def save(name,path,summary):
    destination=os.environ.get('CR12_SIDECAR_CPU_EVIDENCE_DIR')
    if destination:
        d=Path(destination);d.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,d/(name+'.jsonl'))
        (d/(name+'.json')).write_text(json.dumps(c.plain(dict(summary,SYNTHETIC=True,App=0,Native_Physics=0)),indent=2),encoding='utf-8')

class SidecarTests(unittest.TestCase):
    def test_actual_high_configuration_boundary_writer(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'sidecar.jsonl';f=Fixture(path)
            try:f.run_until(4)
            finally:f.runtime.diagnostic.close(f.runtime)
            summary=f.runtime.diagnostic.summary();rows=[json.loads(x) for x in path.read_text().splitlines()]
            save('actual_entry',path,summary)
            self.assertEqual(summary['errors'],[])
            boundaries=[r for r in rows if r.get('event')=='n28_diagnostic']
            self.assertEqual(len(boundaries),4)
            self.assertEqual([r['clock'][0] for r in boundaries],[1,2,3,4])
            self.assertEqual([r['sequence'] for r in rows],list(range(1,7)))
            self.assertEqual([r['phase'] for r in rows if 'event' not in r],['CONFIGURATION','CLOSE'])
            for r in boundaries:
                self.assertEqual(np.shape(r['q']),(6,));self.assertEqual(np.shape(r['dq']),(6,))
                self.assertEqual(r['source_ref']['clock'],r['clock'])
                self.assertEqual(r['owner_scope']['kind'],'CALLBACK_OWNER')
                self.assertEqual(r['owner_scope']['evidence']['owner_token'],r['clock'][0])
            np.testing.assert_array_equal(boundaries[-1]['q'],f.runtime.last_sample['q'])
            np.testing.assert_array_equal(boundaries[-1]['dq'],f.runtime.last_sample['dq'])
            self.assertEqual(f.ports.sim.sync_calls,4)
            self.assertTrue(summary['close_state']['flush_returned'])
            self.assertTrue(summary['close_state']['file_close_returned'])

    def test_nested_numpy_roundtrip_and_joint_command_math(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'nested.jsonl'
            runtime=SimpleNamespace(_guard=lambda:None,first_failure=None,_seq_owner=dict(
                classification='SAME_THREAD_SERIAL',owner_token=3950,accepted_sequence=3950,
                nonblocking_acquire=True,previous_owner_released=True))
            diagnostic=c.isolated.ProbeDiagnostic(path,'SYNTHETIC_CPU',selected=c)
            initial=np.array([.001,.22,.436,-.02,-.68,-.18],np.float32)
            velocity=np.array([.0001,.021,.0417,-.002,-.065,-.017],np.float64)
            commands=[]
            try:
                for enabled in [False,True]:
                    seq=c.Deceleration(initial,velocity);controller=c.pc.CommandIntegrator(initial,profile=c.pc.select_motion_profile(c.pc.DEMO_NO_ANCHOR))
                    observed=[]
                    for k in range(1,4):
                        q,v=seq.target(k);actual=controller.previous.astype(np.float64)
                        row=dict(event='n28_diagnostic',phase='DECEL',clock=[3950+k,c.H*(3950+k)],
                            source_ref=dict(event='mounted_native_sample',journal_sequence=np.int64(700+k),clock=[3950+k,c.H*(3950+k)],robot_id=1,task_id=29),
                            q=actual,dq=v.astype(np.float64),position_target=q.reshape(1,6),velocity_target=v.reshape(1,6),
                            identity=dict(stage='SYNTHETIC_STAGE',generation=np.int32(1),boundary=np.int64(3950+k)),
                            optional=dict(array=np.array([[1.25,2.5]],np.float64),scalar=np.float32(.125),truth=True,missing=None,label='SYNTHETIC'))
                        before=copy.deepcopy(row)
                        if enabled:
                            runtime._seq_owner.update(owner_token=3950+k,accepted_sequence=3950+k)
                            diagnostic.observe_boundary(runtime,c.plain(row))
                        self.assertEqual(c.plain(row),c.plain(before))
                        self.assertIsInstance(row['q'],np.ndarray)
                        controller.check_actual(actual,np.zeros(6));controller._proposal_limits(q.astype(float),actual)
                        proposal=c.pc.CommandProposal(controller,controller.generation,q,v,q.astype(float)-actual)
                        controller.commit(proposal,q,v);observed.append((q.tolist(),v.tolist(),controller.generation))
                    commands.append(observed)
            finally:diagnostic.close(runtime)
            rows=[json.loads(x) for x in path.read_text().splitlines()];boundaries=[r for r in rows if r.get('event')=='n28_diagnostic']
            self.assertEqual(commands[0],commands[1]);self.assertEqual(len(boundaries),3)
            self.assertEqual(diagnostic.errors,[]);self.assertTrue(diagnostic.closed)
            self.assertEqual(boundaries[-1]['optional'],dict(array=[[1.25,2.5]],scalar=.125,truth=True,missing=None,label='SYNTHETIC'))
            self.assertEqual(boundaries[-1]['source_ref']['journal_sequence'],703)
            self.assertEqual(boundaries[-1]['owner_scope']['evidence']['owner_token'],3953)
            self.assertEqual(boundaries[-1]['identity'],dict(stage='SYNTHETIC_STAGE',generation=1,boundary=3953))
            self.assertEqual(np.shape(boundaries[-1]['position_target']),(1,6))
            np.testing.assert_array_equal(boundaries[-1]['position_target'][0],commands[1][-1][0])
            np.testing.assert_array_equal(boundaries[-1]['velocity_target'][0],commands[1][-1][1])
            save('nested_numpy',path,dict(summary=diagnostic.summary(),commands_equal=True,commands=commands[0],extra_sync=0))

    def test_disabled_enabled_and_io_failure_keep_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            fs=[Fixture(),Fixture(Path(directory)/'enabled.jsonl'),Fixture(Path(directory)/'failed.jsonl')]
            diag=fs[2].runtime.diagnostic
            class OneFailure:
                def __init__(self,file):self.file=file;self.failed=False
                def write(self,line):
                    if not self.failed:self.failed=True;raise OSError('SYNTHETIC sidecar write failure')
                    return self.file.write(line)
                def __getattr__(self,name):return getattr(self.file,name)
            diag.file=OneFailure(diag.file)
            try:
                for f in fs:f.run_until(4)
            finally:
                for f in fs[1:]:f.runtime.diagnostic.close(f.runtime)
            for f in fs:
                self.assertIsNone(f.runtime.first_failure)
                self.assertEqual(f.ports.sim.sync_calls,4)
                self.assertEqual(f.runtime.sync_count,4)
                self.assertEqual(f.runtime.target_returns,fs[0].runtime.target_returns)
                np.testing.assert_array_equal(f.ports.carrier.command,fs[0].ports.carrier.command)
                self.assertEqual(f.runtime.protocol_callbacks,fs[0].runtime.protocol_callbacks)
            self.assertEqual(len(diag.errors),1);self.assertEqual(diag.errors[0]['type'],'OSError')
            self.assertTrue(diag.summary()['close_state']['file_close_returned'])
            save('optional_failure',Path(directory)/'failed.jsonl',dict(summary=diag.summary(),commands_unchanged=True,sync_calls=[f.ports.sim.sync_calls for f in fs]))

if __name__=='__main__':unittest.main(verbosity=2)

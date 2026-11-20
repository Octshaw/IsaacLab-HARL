"""Real production journal/writer, explicitly SYNTHETIC device and geometry ports.

No App/Kit/Native Physics. The bounded continuation fixture seeds only CPU session
counters; it is not evidence that a physical high configuration was reached.
"""
from pathlib import Path
from types import SimpleNamespace
import copy,inspect,json,os,shutil,sys,tempfile,unittest
from unittest.mock import patch
import numpy as np
R=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(R/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_high_configuration_probe import Fixture,c
from _cr12_carrier_reference_runtime import DurableJournal
from _cr12_compact_evidence import TrackedDurableJournal
from _cr12_arm_positioning_session import controller_state
import run_cr12_high_configuration_probe as entry
from run_cr12_carrier_transfer import _write_runtime_evidence


def save_cpu_evidence(name,value,journal=None):
    destination=os.environ.get('CR12_JOURNAL_CPU_EVIDENCE_DIR')
    if destination:
        directory=Path(destination);directory.mkdir(parents=True,exist_ok=True)
        (directory/(name+'.json')).write_text(json.dumps(c.plain(dict(value,SYNTHETIC=True,App=0,Native_Physics=0)),indent=2),encoding='utf-8')
        if journal is not None:shutil.copy2(journal.path,directory/(name+'.jsonl'))


def entry_carrier_submit(scenario,directory):
    """Capture the exact entry closure without invoking its App runner or scene."""
    captured={};old=c.OUTPUT
    try:
        with patch.object(entry.minimal,'run_candidate',side_effect=lambda *a,**kw:captured.update(kw)):
            entry.run_probe(SimpleNamespace(output_dir=directory),dict(scenario_identity=scenario.identity()),None,None,{})
        with patch.object(c,'HighConfigurationRuntime',side_effect=lambda **kw:kw):
            kwargs=captured['runtime_class']()
        return inspect.getclosurevars(kwargs['backend_factory']).nonlocals['carrier_submit']
    finally:c.OUTPUT=old


class RealWriterFixture(Fixture):
    def __init__(self,directory):
        self.directory=Path(directory);self.journal=DurableJournal(self.directory/'probe_trace.jsonl')
        self.receipts=[];self.writing_event=None
        super().__init__()
        self.carrier_submit=entry_carrier_submit(self.scenario,self.directory)
    def sink(self,row):
        self.writing_event=row['event']
        sequence=_write_runtime_evidence(row,journal=self.journal,compact=False,multi_robot=False,
            output_dir=self.directory,recorder=SimpleNamespace(result={},mark=lambda *a,**k:None))
        assert type(sequence) is int
        self.receipts.append((sequence,row['event']))
        self.writing_event=None
        return sequence
    def backend(self,runtime):
        a=super().backend(runtime)
        a.setter_hook=lambda target,ids:self.carrier_submit(runtime,target,ids)
        def prediction(sample,q):
            value=dict(status='PASS',scope='SYNTHETIC_GEOMETRY_NOT_NATIVE')
            runtime.emit(dict(event='n28_prediction',clock=list(sample['clock']),evidence=value))
            return value
        runtime.prediction_check=prediction
        return a
    def events(self):
        with self.journal.path.open(encoding='utf-8') as stream:
            for line in stream:yield json.loads(line)


class JournalTests(unittest.TestCase):
    def test_source_admission_first_target_real_entry_writer(self):
        with tempfile.TemporaryDirectory() as d:
            f=RealWriterFixture(d);f.run_until(3);r=f.runtime;rows=list(f.events())
            self.assertEqual([x['journal_sequence'] for x in rows],list(range(1,len(rows)+1)))
            byseq={x['journal_sequence']:x for x in rows}
            self.assertEqual(f.receipts,[(x['journal_sequence'],x['event']) for x in rows])
            for row in rows:
                if row['event']=='n28_boundary':
                    ref=row['source_ref'];source=byseq[ref['journal_sequence']]
                    self.assertEqual(source['event'],ref['event']);self.assertTrue(source['n28_source'])
                    self.assertEqual(source['sample']['clock'],ref['clock']);self.assertEqual((ref['robot_id'],ref['task_id']),(1,29))
                    self.assertLess(ref['journal_sequence'],row['journal_sequence'])
            admission=byseq[r.first_admission['journal_sequence']]
            self.assertEqual(admission['event'],'task_station_planar_admission')
            self.assertEqual(admission['clock'][0],2)
            begin=next(x for x in rows if x['event']=='n28_route_begin')
            attempts=[x for x in rows if x['event']=='n28_carrier_attempt']
            commits=[x for x in rows if x['event']=='n28_carrier_commit']
            self.assertLess(admission['journal_sequence'],begin['journal_sequence'])
            self.assertLess(begin['journal_sequence'],attempts[0]['journal_sequence'])
            self.assertLess(attempts[0]['journal_sequence'],commits[0]['journal_sequence'])
            self.assertEqual(commits[0]['target_index'],0);self.assertEqual(commits[0]['clock'][0],2)
            np.testing.assert_array_equal(commits[0]['target'][0],np.asarray(r.plan['targets_xyzw'][0],np.float32))
            self.assertEqual((r.route_submitted,r.target_returns),(2,2))
            self.assertEqual((r.plan['metrics']['submissions'],r.plan['metrics']['no_submission']),(903,120))
            self.assertFalse(getattr(c,'MULTI_ROBOT_BASELINE',False))
            save_cpu_evidence('source_admission_target',dict(receipts=f.receipts,source_ref=r.source_ref,
                admission_ref=r.first_admission,first_target=commits[0],route_targets=903,arrival_observations=120,
                actual_cpu_target_returns=r.target_returns),f.journal)

    def test_real_fsync_failure_stops_before_submission(self):
        for event,steps in [('mounted_native_sample',1),('task_station_planar_admission',2),('n28_carrier_attempt',2)]:
            with self.subTest(event=event),tempfile.TemporaryDirectory() as d:
                f=RealWriterFixture(d);original=os.fsync;failed=[]
                def fsync(fd):
                    if f.writing_event==event and not failed:
                        failed.append(event);raise OSError('SYNTHETIC injected fsync failure')
                    return original(fd)
                with patch('os.fsync',side_effect=fsync):
                    for _ in range(steps):f.step()
                self.assertEqual(f.runtime.first_failure['type'],'OSError')
                self.assertIn('fsync failure',f.runtime.first_failure['message'])
                self.assertEqual(f.runtime.target_returns,0);self.assertEqual(f.runtime.route_submitted,0)
                self.assertEqual(failed,[event]);rows=list(f.events())
                failed_row=next(x for x in rows if x['event']==event)
                self.assertNotIn((failed_row['journal_sequence'],event),f.receipts)
                self.assertFalse(any(x['event']=='n28_carrier_commit' for x in rows))
                save_cpu_evidence('failure_'+event,dict(failure=f.runtime.first_failure,
                    failed_sequence=failed_row['journal_sequence'],acknowledged=f.receipts,target_returns=f.runtime.target_returns))

    def test_distinct_team_writer_contract_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            single=DurableJournal(p/'single.jsonl')
            team=TrackedDurableJournal(p/'team.jsonl',identity=dict(scope='SYNTHETIC_TEAM_WRITER_CONTRACT_ONLY'))
            a=_write_runtime_evidence(dict(event='contract'),journal=single,compact=False,multi_robot=False,output_dir=p,recorder=None)
            b=_write_runtime_evidence(dict(event='contract'),journal=team,compact=True,multi_robot=True,output_dir=p,recorder=None)
            self.assertIs(type(a),int);self.assertIs(type(b),dict)
            self.assertEqual(a,1);self.assertEqual(b['last_sequence'],1)
            save_cpu_evidence('writer_contracts',dict(single_return=a,team_return=b))

    def test_bounded_takeover_review_and_synthetic_deceleration_hold(self):
        with tempfile.TemporaryDirectory() as d:
            f=RealWriterFixture(d);f.run_until(1027);r=f.runtime;s=r.session
            self.assertEqual(s.c0,1025);self.assertEqual(s.commits,3);self.assertEqual(s.feedback_count,2)
            self.assertEqual(s.segment.record()['kind'],'actual_start_ff_previous_reference_dls_v1')
            self.assertEqual(r.route_submitted,903);self.assertTrue(r.route_complete)
            self.assertEqual(f.ports.fx.robot.writes,0)
            # Independent current reviewer on a NEW, explicitly synthetic journal.
            import _cr12_high_configuration_supervision as review
            scenario=f.scenario;p=Path(d)
            frozen=dict(scenario_identity=scenario.identity(),scanner_goal=scenario.world_goal(29).tolist())
            (p/'preflight.json').write_text(json.dumps(frozen),encoding='utf-8')
            result=dict(runtime=r.summary(),stage_identity='SYNTHETIC_CPU_NOT_NATIVE',preplay_drive_evidence=dict(
                condition=dict(gravity_magnitude=9.8100004196167,gravity_direction=[0.,0.,-1.],physics_scenes=[c.SCENE_PATH],disable_gravity={b:False for b in f.ports.fx.model.forward(np.zeros(6),np.eye(4))}),
                scenario_input_only=scenario.identity(),task29_goal=frozen['scanner_goal']))
            (p/'result.json').write_text(json.dumps(c.plain(result)),encoding='utf-8')
            # This test concerns event consumption. No claim of Native asset admission.
            with patch.object(review,'validate_frozen',return_value=True):checked=review.numerical_review(p)
            self.assertTrue(checked['verified'],checked['errors']);self.assertFalse(checked['complete'])
            self.assertEqual((checked['carrier_targets'],checked['commits']),(903,3))
            self.assertEqual(len(checked['derived']),1027)
            save_cpu_evidence('bounded_review',dict(verified=checked['verified'],complete=checked['complete'],
                derived_count=len(checked['derived']),carrier_targets=checked['carrier_targets'],commits=checked['commits'],
                errors=checked['errors'],frozen_validation_mocked=True,scope='synthetic event consumption only',
                reference=checked['takeover']['reference']))
            # Bounded CPU checkpoint: skips the unneeded 2925-step positioning run.
            # Do not pass this discontinuous fixture suffix to the Native reviewer.
            r.emit(dict(event='CPU_SYNTHETIC_SESSION_CHECKPOINT',skipped_positioning=True,Native=False))
            s.commits=s.feedback_count=s.controller.generation=2925
            s.last_committed.update(command_id=2925,generation=2925)
            s.pending=None;s.command=None;s.expected_controller=controller_state(s.controller)
            # The switching method itself rejects an unfinished local prefix.
            sample=r.last_sample;context=copy.deepcopy(r.backend.arm_last_transaction['context'])
            s.feedback_count=2924
            with self.assertRaisesRegex(c.require.__globals__['ArmPositioningError'],'completed local prefix'):
                s.begin_deceleration(sample,context)
            s.feedback_count=2925
            f.run_until(361)
            self.assertEqual((r.prefix_feedback,r.decel_feedback,r.hold_feedback),(2925,120,240))
            self.assertEqual(s.switch_record['local_feedback'],2925)
            self.assertEqual(r.summary()['status'],c.PASS)
            sync=f.ports.sim.sync_calls;f.step();self.assertEqual(f.ports.sim.sync_calls,sync)
            self.assertEqual(r.summary()['physics']['drain_completed'],1)
            rows=list(f.events());self.assertTrue(any(x['event']=='probe_sealed' for x in rows))
            self.assertFalse(any(x['event'].startswith(('authority_','camera_capture_','collector_')) for x in rows))
            transactions=[x['evidence'] for x in rows if x['event']=='arm_positioning_commit']
            self.assertEqual(len(transactions),363)
            for tx in transactions:
                self.assertEqual(tx['setter_returns'],['position','velocity'])
                for kind in ['position','velocity']:self.assertEqual(tx['readbacks'][kind]['values'],tx[kind])
            for tx in transactions[-240:]:self.assertEqual(tx['model_dq'],[0.]*6)
            save_cpu_evidence('bounded_continuation',dict(synthetic_checkpoint_skips_positioning=True,
                local_feedback_switch=s.switch_record['local_feedback'],switch_clock=s.switch_record['clock'],
                prefix_feedback=r.prefix_feedback,deceleration_feedback=r.decel_feedback,hold_feedback=r.hold_feedback,
                actual_cpu_joint_transactions=len(transactions),drain_completed=r.summary()['physics']['drain_completed'],
                first_deceleration=transactions[3],first_hold=transactions[123],last_hold=transactions[-1],
                probe_sealed=True,Native='NOT_VERIFIED'))


if __name__=='__main__':unittest.main(verbosity=2)

"""N21 CPU contracts. Physics, getter values and prefix counters are synthetic."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
sys.path[:0]=[str(Path(__file__).resolve().parents[3]/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_tracking_diagnostic import TrackingDiagnostic,SELECTION,WINDOW
from _cr12_demo_spec import current_contract,contract_from_frozen
from test_cr12_probe_closeout import GoalFixture,budget_consume,WAIT
_finders=list(sys.meta_path)
from test_cr12_arm_positioning_adapter import adapter_fixture,context,next_sample
# The adapter fixture installs an old NumPy-only barrier. This combined CPU
# test also needs the real Torch collector; retain the enclosing Native ban.
sys.meta_path[:]=_finders

class TrackingDiagnosticTests(unittest.TestCase):
    def test_profile_and_real_reviewer_consumer(self):
        c=current_contract(SELECTION);old=current_contract('layout-b-m3n50-controlled-goal-complete')
        self.assertEqual((c.BUSINESS_INTERVAL_LIMIT,c.BUSINESS_TRANSITION_LIMIT),(4320,360))
        s=c.load_scenario();e=s.execution_contract()
        self.assertEqual(s.observation_window,WINDOW)
        for k in ('request_step_limits','request_limits','target_write_limits'):
            if k in e:self.assertEqual(e[k],old.load_scenario().execution_contract()[k])
        self.assertEqual(c.TASK_EXECUTION_SECONDS,old.TASK_EXECUTION_SECONDS)
        for k in ('playing_s','owned_tree_s','cumulative_tree_s'):
            self.assertEqual(c.LIMITS[k],old.LIMITS[k])
        self.assertEqual(contract_from_frozen(dict(observation_selection=SELECTION,profile=c.profile_manifest())).contract_sha256(),c.contract_sha256())
        sink,_=budget_consume(c,ordinals=(1,1,1));self.assertEqual(sink.errors,[])
        import _cr12_multi_robot_review as review
        class StreamBoundary(Exception):pass
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'preflight.json').write_text(json.dumps(dict(observation_selection=SELECTION,
                profile=c.profile_manifest(),closeout_contract='failed_closeout_v1',**WAIT)),encoding='utf8')
            def stream(path,*,sinks,**kw):
                self.assertEqual(sinks[3].contract.contract_sha256(),c.contract_sha256());raise StreamBoundary()
            with patch.object(review,'review_stream',stream):
                with self.assertRaises(StreamBoundary):review._review_attempt_raw(p/'fake.jsonl',identity=dict(profile=c.CANDIDATE),expected_wait_policy=WAIT,
                    expected_administrative_budget=dict(play_hard_deadline_s=None))

    def test_actual_adapter_observation_does_not_change_commands(self):
        from test_cr12_multi_robot_control import goal_fixture
        outputs=[]
        for enabled in (False,True):
            f,s,kw=goal_fixture(begin=False);a=f.adapter
            # goal_fixture moves the synthetic source to the multi-robot arm
            # boundary; retain the matching acquisition prefix for the next read.
            a.drive_target_samples.count=s['clock'][0]
            callback_owner=dict(classification='FIRST_CALLBACK',nonblocking_acquire=True,previous_owner_released=True)
            runtime=NS(_seq_owner=callback_owner,_guard=lambda:None,_raw_prefix={},native_clock=f.fx.clock,first_failure=None)
            def scoped_context():
                value=context(f);value['owner'].update(runtime._seq_owner or {});return value
            a.capture_context=scoped_context
            kw['context']=scoped_context();a.begin_arm(s,**kw)
            slot=NS(robot=1,binding=NS(task_id=29,summary=lambda:dict(robot_id=1,task_id=29)),
                requests_started=1,adapter=a,session=a.arm_session,sample=s,source_ref=kw['source_ref'],source_evidence={})
            with tempfile.TemporaryDirectory() as tmp:
                observer=TrackingDiagnostic(Path(tmp)/'diagnostic.jsonl','CPU_SYNTHETIC') if enabled else None
                for owner in (callback_owner,
                              dict(scope_kind='SAME_BOUNDARY_HANDOFF',original_callback_exited=True,owner_token=1000001)):
                    runtime._seq_owner=owner
                    before=copy.deepcopy(slot.sample)
                    if a.arm_session.last_committed is not None:slot.source_evidence['drive_targets']=a.capture_arm_targets(slot.sample)
                    if observer:observer.observe('SOURCE_AFTER_ORIGINAL_TARGET_READS_BEFORE_FEEDBACK',runtime,slot)
                    if a.arm_session.pending is not None:a.observe_arm(slot.sample,context=scoped_context(),source_ref=kw['source_ref'])
                    command=a.prepare_arm(slot.sample,context=scoped_context(),source_ref=kw['source_ref'],predicted_guard=kw['predicted_guard'])
                    if observer:observer.observe('PREPARED_NOT_COMMITTED',runtime,slot,command=command)
                    tx=a.submit_prepared_arm(command,slot.sample,context=scoped_context(),source_ref=kw['source_ref'])
                    if observer:observer.observe('POST_COMMIT_AFTER_ORIGINAL_TARGET_READBACK',runtime,slot,transaction=tx)
                    np.testing.assert_array_equal(before['q'],slot.sample['q']);np.testing.assert_array_equal(before['dq'],slot.sample['dq'])
                    slot.sample=next_sample(f)
                outputs.append((tx['model_q'],tx['model_dq'],a.arm_session.controller.generation,a.arm_transactions,copy.deepcopy(a.arm_counts)))
                if observer:
                    observer.close(runtime);self.assertEqual(observer.errors,[])
                    rows=[json.loads(x) for x in (Path(tmp)/'diagnostic.jsonl').read_text().splitlines()]
                    candidates=[r for r in rows if 'candidate' in r];commits=[r for r in rows if 'transaction' in r]
                    self.assertEqual(len(commits),2)
                    self.assertEqual({r['owner_context'] for r in commits},{'CALLBACK_OWNER','SAME_BOUNDARY_HANDOFF'})
                    for candidate,commit in zip(candidates,commits):
                        self.assertFalse(candidate['candidate']['committed']);self.assertTrue(commit['transaction']['committed'])
                        self.assertEqual(candidate['candidate']['command_id'],commit['transaction']['command_id'])
                        self.assertEqual(commit['transaction']['generation_after'],commit['controller_generation'])
                        owner=commit['transaction']['owner']
                        self.assertEqual(commit['owner_context'],owner.get('scope_kind','CALLBACK_OWNER'))
        self.assertEqual(outputs[0],outputs[1])

    def test_optional_getter_failure_is_local_and_no_clock_advance(self):
        f,s,kw=adapter_fixture();f.adapter.begin_arm(s,**kw)
        slot=NS(robot=0,adapter=f.adapter,session=f.adapter.arm_session)
        slot.adapter.articulation=NS(get_dof_positions=lambda:np.zeros((1,6)),get_dof_velocities=lambda:np.ones((1,6)))
        before=f.fx.clock();runtime=NS(native_clock=f.fx.clock,first_failure=None)
        with tempfile.TemporaryDirectory() as tmp:
            d=TrackingDiagnostic(Path(tmp)/'diag.jsonl','CPU');one=d._optional(runtime,slot);two=d._optional(runtime,slot)
            self.assertEqual(one['get_dof_actuation_forces']['status'],'NOT_AVAILABLE')
            self.assertEqual(two['get_dof_actuation_forces']['status'],'DISABLED_AFTER_ERROR')
            self.assertEqual(two['get_dof_positions']['status'],'AVAILABLE')
            self.assertEqual(before,f.fx.clock());self.assertIsNone(runtime.first_failure);d.close(runtime)

    def test_real_dispatch_rejected_peer_does_not_commit_candidate(self):
        from _cr12_multi_robot_runtime import MultiRobotRuntime
        records=[];commits=[]
        def fail(*args,**kwargs):raise ValueError('SYNTHETIC original propose failure')
        command=dict(proposal=NS(q=np.zeros(6)))
        slots=[NS(robot=r,binding=None,session=NS(phase='ARM_POSITIONING'),phase='ARM',commands_this_boundary=False,
            sample={},source_ref={},prediction=lambda *a:None,
            adapter=NS(prepare_arm=(lambda *a,**k:command) if r==0 else fail,
                submit_prepared_arm=lambda *a,**k:commits.append(1))) for r in range(2)]
        runtime=NS(_guard=lambda:None,bridge=NS(finished=False,block_ready=False,require_idle=lambda *a,**k:None),
            _business_started=True,slots=slots,_capture_context=lambda r:{},native_clock=lambda:(3800,3800/120),
            tracking_diagnostic=NS(observe=lambda phase,rt,slot,**kw:records.append((phase,slot.robot))),
            _common_geometry=lambda *args:None)
        with self.assertRaisesRegex(ValueError,'original propose failure'):MultiRobotRuntime._dispatch(runtime)
        self.assertEqual(records,[('PREPARED_NOT_COMMITTED',0)]);self.assertEqual(commits,[])

    def test_h4320_last_real_d12_retains_ownership_without_goal(self):
        f=GoalFixture(current_contract(SELECTION).load_scenario());self.addCleanup(f.close)
        f.bridge.probe_collection.slots=1 # this fixture allocates only the final transaction
        f.begin();b=f.bridge;bindings=[b.adapter.binding_for(r) for r in range(3)]
        # Synthetic prefix count only: no replay or claim of 359 prior collected slots.
        # One real production D12 / Authority / reward / Collector transaction follows.
        b.counts['business_intervals']=4308
        f.intervals(11);self.assertFalse(b.block_ready);self.assertFalse(b.finished)
        f.intervals(1);row=f.finish()
        self.assertEqual(b.counts['business_intervals'],4320)
        self.assertEqual(row['outcome']['truncated'],[True]);self.assertEqual(row['outcome']['terminated'],[False])
        self.assertTrue(b.finished);self.assertIsNone(b.probe_goal_completion)
        self.assertEqual((b.counts['completion_count'],b.counts['receipt_count'],b.counts['adapter_retire_count']),(0,0,0))
        self.assertEqual((b.counts['terminal_ack_count'],b.counts['logical_rebuild_count']),(1,0))
        self.assertEqual(b.probe_collection.collector.next_slot,1)
        self.assertEqual(b.administrative_horizon['collector_committed'],1)
        for r in range(3):self.assertIs(b.adapter.binding_for(r),bindings[r])
        self.assertFalse(bool(b.last_outcome.result.completed_tasks.any()))
        self.assertFalse(bool(b.last_outcome.result.released_tasks.any()))
        self.assertIsNone(b.probe_collection.collector.records[0].next_decision)
        with self.assertRaises(Exception):f.finish()

    def test_new_horizon_does_not_satisfy_business_goal_aggregation(self):
        import test_cr12_probe_closeout as old
        with patch.object(old,'GOAL',SELECTION):
            old.ProbeCloseoutTests().test_aggregate_distinguishes_horizon_from_selected_goal()

if __name__=='__main__':unittest.main(verbosity=2)

"""N20 short CPU fixtures: real reviewer, Authority, Camera FSM and collector.

All physics/images/clocks are SYNTHETIC. Collector capacity is reduced only on
the fixture instance before allocation; production H/K and goals are unchanged.
"""
import copy
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
from contextlib import nullcontext
import threading
import tempfile
import json
import torch
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_demo_spec import current_contract,contract_from_frozen
from _cr12_failure_closeout_contract import active_owner_wait_budget
from _cr12_multi_robot_handoff_review import HandoffReviewSink
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_shared_task_scenario import scenario_from_identity
from _cr12_multi_robot_bridge import plain
from test_cr12_layout_b_integration import Fixture
from test_cr12_shared_requests_camera import SharedCameraFixture
from test_cr12_multi_robot_bridge import TeamFixture
GOAL='layout-b-m3n50-controlled-goal-complete'
WAIT=dict(wait_policy='fixed_5s_active_scope_v1',normal_watchdog_s=5.)

def budget_consume(contract,*,ordinals=(3,1,2),limits=None,corrupt=None,active=True):
    selected=contract if limits is None else NS(LIMITS=contract.LIMITS,TASK_EXECUTION_SECONDS=limits)
    slots=[];bindings={}
    for robot,ordinal in enumerate(ordinals if active else ()):
        ids=dict(robot_id=robot,task_id=robot,claim_token=str(robot),goal_id='g'+str(robot),attempt_id='a',capture_id='c'+str(robot),episode_generation=1)
        bindings[robot]=dict(ids,request_ordinal=ordinal-1)
        slots.append(NS(robot=robot,binding=NS(**ids),requests_started=ordinal,request_started=90.,completion_tail_started=None))
    runtime=NS(profile=selected,_now=lambda:100.,original_play_started_at=10.,camera_initialized=True,camera_team=None,slots=slots,**WAIT)
    budget=active_owner_wait_budget(runtime)
    # Real retained Camera identity contributes an inactive exclusion.
    budget['excluded']=[dict(robot_id=r,binding=b,state='MOVING_OFF',reason='NO_ACTIVE_CAPTURE_OR_OFF') for r,b in bindings.items()]
    sink=HandoffReviewSink(scenario=contract.load_scenario(),contract=selected,expected_wait_policy=WAIT,
        expected_administrative_budget=dict(play_hard_deadline_s=10.+selected.LIMITS['playing_s']))
    seq=0
    def emit(row):
        nonlocal seq
        seq+=1;sink.consume(row,dict(journal_sequence=seq))
    for r,b in bindings.items():
        emit(dict(event='m2_camera_bound',robot_id=r,binding=b))
        emit(dict(event='m2_binding',robot_id=r,binding={k:v for k,v in b.items() if k!='request_ordinal'}))
    clock=dict(pre_count=0,post_count=0,pending=0,phase='OUTSIDE_STEP')
    emit(dict(event='m2_outer_enter',outer_id=1,pre_clock=clock))
    emit(dict(event='m2_outer_return',outer_id=1,pre_clock=clock,post_clock=clock,target_clock=clock))
    row=dict(event='m2_handoff_budget',outer_id=1,closeout_contract='failed_closeout_v1',budget=budget,
        wait_began_s=100.,deadline_monotonic=100.+budget['timeout_s'],actual_timeout_s=budget['timeout_s'],**WAIT)
    if corrupt:corrupt(row)
    emit(row)
    return sink,row

class GoalFixture(Fixture):
    def __init__(self,scenario):
        super().__init__(scenario=scenario)
        self.bridge.probe_collection.slots=3 # CPU fixture storage only, never production contract
        self.frame=100;self.source=Fraction(5);self.wall=0.;self.outer=0
        self.sample_cache={}
    def samples(self,step):
        rows=super().samples(step)
        self.events.append(('m2_source_boundary',dict(samples=rows)))
        return rows
    facts=lambda self,step:{r:dict(source_valid=True,budget_ready=True,pending_clear=True,motion_ready=True,hold_verified=True,
        boundary=dict(physics_step=step,physics_time=step/120,source_ref=f'SYNTHETIC_{r}_{step}')) for r in range(3)}
    begin=SharedCameraFixture.begin
    start_capture=TeamFixture.start_capture
    data_off=TeamFixture.data_off
    def intervals(self,count=12):
        for _ in range(count):
            step=self.bridge._last_step+1
            self.bridge.observe_interval(step,step/120,{r:dict(physics_step=step,robot_id=r,source_ref=f'SYNTHETIC_{r}_{step}') for r in range(3)})
    def finish(self,complete=(),on_delivery=None):
        step=self.bridge._last_step
        return self.bridge.finish_block(self.samples(step),{r:dict(physics_step=step,holding=True,native_valid=True,
            continuous_hold=True,joint_pending=False) for r in range(3)},complete=complete,on_delivery=on_delivery)

def business_review(f,events=None):
    sink=BusinessCameraSink(require_complete=False,require_source=False,scenario=f.scenario,method='bounded_probe')
    for seq,(event,payload) in enumerate(f.events if events is None else events,1):
        # Source fixture carries real matrices but deliberately no native stream.
        if event=='m2_source_boundary':
            for r,sample in enumerate(payload['samples']):sink.observe_source(r,plain(sample),dict(journal_sequence=seq))
        else:sink.consume(dict(event=event,**plain(payload)),dict(journal_sequence=seq))
    sink.finish();return sink

class ProbeCloseoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2);cls.contract=current_contract(GOAL);cls.scenario=cls.contract.load_scenario()
    def fixture(self,scenario=None):
        f=GoalFixture(self.scenario if scenario is None else scenario);self.addCleanup(f.close);return f
    def test_frozen_version_and_old_isolation(self):
        c=self.contract;s=self.scenario;old=current_contract('layout-b-m3n50-controlled-long27000')
        self.assertEqual((c.BUSINESS_INTERVAL_LIMIT,c.BUSINESS_TRANSITION_LIMIT),(24708,2059))
        self.assertEqual(c.LIMITS,old.LIMITS);self.assertEqual(s._goals,old.load_scenario()._goals)
        self.assertNotIn('probe_completion',old.load_scenario().identity())
        self.assertEqual(scenario_from_identity(s.identity()).identity(),s.identity())
        self.assertEqual(contract_from_frozen(dict(observation_selection=GOAL,profile=c.profile_manifest())).contract_sha256(),c.contract_sha256())
    def test_reviewer_actual_consumer_versions_and_ordinals(self):
        for selection in ('baseline','integrated-demo','layout-b-m3n50-controlled-first-requests',
                'layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000',GOAL):
            c=current_contract(selection)
            sink,_=budget_consume(c,active=False);self.assertEqual(sink.errors,[],selection)
            sink,_=budget_consume(c,ordinals=(1,)*c.load_scenario().robot_count);self.assertEqual(sink.errors,[],selection)
        sink,row=budget_consume(self.contract,limits=(11.,22.,33.))
        self.assertEqual(sink.errors,[])
        self.assertEqual([v['deadline_s'] for v in row['budget']['terms'][2:]],[123.,101.,112.])
        def wrong_deadline(row):row['budget']['terms'][2]['deadline_s']+=1
        def wrong_ordinal(row):row['budget']['terms'][2]['request_ordinal']=1
        for corrupt in (wrong_deadline,wrong_ordinal):
            sink,_=budget_consume(self.contract,limits=(11.,22.,33.),corrupt=corrupt)
            self.assertTrue(sink.errors)

    def test_actual_review_caller_uses_frozen_contract_before_stream(self):
        import _cr12_multi_robot_review as review
        class StreamBoundary(Exception):pass
        for selection in ('layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-short120',GOAL):
            c=current_contract(selection)
            with tempfile.TemporaryDirectory(prefix='cr12_n20_cpu_') as tmp:
                p=Path(tmp);(p/'preflight.json').write_text(json.dumps(dict(observation_selection=selection,
                    profile=c.profile_manifest(),closeout_contract='failed_closeout_v1',**WAIT)),encoding='utf8')
                def stream(path,*,sinks,**kwargs):
                    h=sinks[3]
                    self.assertEqual(h.contract.contract_sha256(),c.contract_sha256())
                    self.assertEqual(h.scenario.identity(),c.load_scenario().identity())
                    # Real consumer is tested above; here assert the actual caller's binding.
                    raise StreamBoundary()
                with patch.object(review,'review_stream',stream):
                    with self.assertRaises(StreamBoundary):review._review_attempt_raw(p/'fixture.jsonl',
                        identity=dict(profile=c.CANDIDATE),expected_wait_policy=WAIT,
                        expected_administrative_budget=dict(play_hard_deadline_s=None))

    def test_reviewer_owned_cumulative_origins_limits_and_reserves(self):
        import supervise_cr12_carrier_poisson_reference as supervisor
        from _cr12_failure_closeout_contract import failure_deadlines
        c=self.contract;relative='logs/scan_assignment/20261120_cr12_fixed5s_handoff_cpu_only'
        frozen=dict(observation_selection=GOAL,profile=c.profile_manifest(),candidate=c.CANDIDATE,
            limits=c.limits(),closeout_contract='failed_closeout_v1',attempt_index=1,
            run_group=dict(output_relative_path=relative))
        packet=supervisor.build_failed_closeout_administrative_budget(frozen,started=100.,prior_cumulative_s=7.,
            cumulative_limit_s=28800.,issued_at_s=101.,attempt=ROOT/relative/'attempt_01')
        def sink(p):return HandoffReviewSink(contract=c,scenario=self.scenario,
            expected_administrative_budget=dict(administrative_budget=p,play_hard_deadline_s=None))
        h=sink(packet);h.failed=True
        deadlines=failure_deadlines(packet,150.)
        h.consume(dict(event='m2_failed_closeout_begin',closeout_contract='failed_closeout_v1',deadlines=deadlines),dict(journal_sequence=1))
        self.assertEqual(h.errors,[]);self.assertEqual(deadlines['soft_deadline_s'],205.)
        for field in ('owned_hard_deadline_s','cumulative_hard_deadline_s'):
            bad=copy.deepcopy(packet);bad[field]+=1
            with self.assertRaises(Exception):sink(bad)
        bad=copy.deepcopy(packet);bad['owned_limit_s']-=1;bad['owned_hard_deadline_s']-=1
        with self.assertRaises(Exception):sink(bad)
        h=sink(packet);h.failed=True;bad=copy.deepcopy(deadlines);bad['reserves_s']['owned']=0.
        h.consume(dict(event='m2_failed_closeout_begin',closeout_contract='failed_closeout_v1',deadlines=bad),dict(journal_sequence=1))
        self.assertTrue(h.errors)

    def test_aggregate_distinguishes_horizon_from_selected_goal(self):
        import _cr12_multi_robot_review as review
        # Only aggregation ports are synthetic here; full business consumption
        # and the new handoff stop reason are tested separately above/below.
        for selected in (GOAL,'layout-b-m3n50-controlled-long27000'):
            c=current_contract(selected)
            with tempfile.TemporaryDirectory(prefix='cr12_n20_aggregate_') as tmp:
                p=Path(tmp);(p/'preflight.json').write_text(json.dumps(dict(observation_selection=selected,
                    profile=c.profile_manifest())),encoding='utf8')
                for goal,horizon in ((False,0),(False,1),(True,0)):
                    if goal and selected!=GOAL:continue
                    def stream(path,*,sinks,**kwargs):
                        physics=sinks[0].summary();physics.update(verified=True,complete=True,scene_verified=True)
                        numeric=sinks[1].summary();numeric.update(verified=True,complete=True,provenance=dict(complete=True),numeric=None)
                        business=sinks[2].summary();business.update(verified=True,blocks=1,collector_commits=1,
                            camera_initialized=3,tasks=[0,2,29] if goal else [],retirements=3 if goal else 0,
                            completed_tasks_by_robot=[[0],[29],[2]] if goal else [[],[],[]],
                            horizon_acks=horizon,probe_goal_complete=goal)
                        handoff=sinks[3].summary();handoff.update(verified=True,complete=bool(goal or horizon),observed=True)
                        return dict(sinks=[physics,numeric,business,handoff],semantic_verified=True,integrity_verified=True,errors=[])
                    with patch.object(review,'review_stream',stream):
                        result=review._review_attempt_raw(p/'fixture.jsonl',identity=dict(profile=c.CANDIDATE))
                    self.assertEqual(result['complete'],goal if selected==GOAL else bool(horizon))
                    self.assertEqual(result['layers']['N50_EPISODE'],'INCOMPLETE')
    def test_goal_inside_slot_and_at_boundary(self):
        for before in (5,12):
            with self.subTest(completion_observed_after_intervals=before):
                f=self.fixture();f.begin();f.start_capture((0,1,2));f.intervals(before);f.data_off((0,1,2))
                self.assertFalse(f.bridge.finished)
                if before<12:f.intervals(12-before)
                row=f.finish((0,1,2));b=f.bridge
                self.assertTrue(b.finished);self.assertEqual(row['outcome']['terminated'],[False]);self.assertEqual(row['outcome']['truncated'],[False])
                self.assertEqual(b.counts['completion_count'],3);self.assertEqual(b.N,50)
                self.assertEqual((b.counts['terminal_ack_count'],b.counts['logical_rebuild_count']),(0,0))
                self.assertEqual(b.probe_collection.collector.next_slot,1)
                self.assertIsNotNone(b.probe_collection.collector.records[0].next_decision)
                names=[n for n,_ in f.events]
                self.assertLess(names.index('m2_block_complete'),names.index('m2_adapter_retired'))
                self.assertLess(max(i for i,n in enumerate(names) if n=='m2_adapter_retired'),names.index('layout_b_probe_collector_commit'))
                self.assertLess(names.index('layout_b_probe_collector_commit'),names.index('m2_probe_goal_complete'))
                with self.assertRaises(Exception):f.finish((0,1,2))
                self.assertEqual(b.probe_collection.collector.next_slot,1)
                f.events.append(('probe_sealed',dict(evidence='CPU_SYNTHETIC_SEAL')))
                sink=business_review(f);self.assertEqual(sink.errors,[]);self.assertTrue(sink.summary()['probe_goal_complete'])
    def test_missing_request_prefix_and_delivery_failure(self):
        f=self.fixture();f.begin();f.start_capture((0,1,2));f.data_off((0,2));f.intervals();f.finish((0,2))
        self.assertFalse(f.bridge.finished);self.assertIsNone(f.bridge.probe_goal_completion)
        sink=business_review(f);self.assertFalse(sink.summary()['probe_goal_complete'])
        f.begin();f.data_off((1,));f.intervals();f.finish((1,));self.assertTrue(f.bridge.finished)
        g=self.fixture();g.begin();g.start_capture((0,1,2));g.data_off((0,1,2));g.intervals()
        def fail_delivery(*args):raise RuntimeError('SYNTHETIC_DELIVERY_FAILURE')
        with self.assertRaisesRegex(RuntimeError,'SYNTHETIC_DELIVERY_FAILURE'):g.finish((0,1,2),on_delivery=fail_delivery)
        self.assertIsNone(g.bridge.probe_goal_completion);self.assertFalse(g.bridge.finished)
        self.assertEqual(g.bridge.probe_collection.collector.next_slot,0)
    def test_partial_and_old_completion_do_not_seal_as_goal(self):
        f=self.fixture();f.begin();f.intervals(8);f.bridge.fail(RuntimeError('SYNTHETIC_PARTIAL'))
        self.assertEqual(len(f.bridge.failure['partial_intervals']),8);self.assertEqual(f.bridge.probe_collection.collector.next_slot,0)
        self.assertIsNone(f.bridge.probe_goal_completion)
        old=current_contract('layout-b-m3n50-controlled-long27000').load_scenario();g=self.fixture(old)
        g.begin();g.start_capture((0,1,2));g.data_off((0,1,2));g.intervals();g.finish((0,1,2))
        self.assertFalse(g.bridge.finished);self.assertIsNone(g.bridge.probe_goal_completion)

    def test_real_runtime_normal_branch_and_handoff_reason(self):
        from _cr12_multi_robot_runtime import MultiRobotRuntime
        from _cr12_multi_robot_handoff import CurrentBoundaryHandoff,advance_original_outer_update
        f=self.fixture();f.begin();f.start_capture((0,1,2));f.data_off((0,1,2));f.intervals()
        calls=[];slots=[];step=f.bridge._last_step
        for robot in range(3):
            session=NS(phase='STOPPED',completion_feedback_command_id=12,pending=None,command=None,
                feedback_count=12,task_start_command_id=0,last_feedback=dict(evidence='SYNTHETIC_FINAL_FEEDBACK'))
            session.complete_request=lambda session=session:setattr(session,'phase','REQUEST_COMPLETE')
            session.stop=lambda session=session:setattr(session,'phase','STOPPED')
            slots.append(NS(robot=robot,binding=f.bridge.adapter.binding_for(robot),session=session,
                was_positioned=False,camera_off=True,sample=f.samples(step)[robot],task_history=[],route_submitted=0,
                completion_tail_started=0.,phase='SYNTHETIC'))
        clock=dict(pre_count=step,post_count=step,pending=0,phase='OUTSIDE_STEP')
        r=NS(_main_service_done_outer=0,_last_outer=0,_main_service_started_outer=0,camera_initialized=True,
            _now=lambda:100.,_wait_for_original_owner=lambda:None,_seq_owner=None,_seq_lock=threading.Lock(),
            _legacy_busy=False,first_failure=None,_idle_stamp=lambda:clock,bridge=f.bridge,slots=slots,
            camera_team=f.team,_check_task_wall=lambda slot:None,_physical_boundaries=lambda:{i:dict(
                physics_step=step,holding=True,native_valid=True,continuous_hold=True,joint_pending=False) for i in range(3)},
            _save_delivery=lambda *a:calls.append('delivery'),_scope=lambda *a:None,event=lambda e,**kw:f.events.append((e,kw)),
            _raw_prefix={},scenario=self.scenario,same_boundary_owner=nullcontext,_endpoint=lambda *a:dict(evidence='SYNTHETIC_ENDPOINT'),
            _current={},learning=None,main_failures=[],_complete=False,failed_closeout_enabled=False,
            _stop_intent_evidence=None,_queue_stop=lambda reason:calls.append(('queue_stop',reason)),
            _stop_intent_hook=lambda *a,**kw:calls.append('stop_hook'),clock=lambda:clock,
            fail=lambda error,**kw:self.fail(str(error)))
        r._is_owner=lambda:False;r._flush_stop=lambda:calls.append('flush_stop')
        r._lock=threading.RLock();r._sealed_post=None;r._post=step;r._seal_started=False;r.sealed_probe=None
        r.protocol_callbacks=step;r._target_closed=False;r._seq_stop=threading.Event()
        r._request_stop=lambda reason:(calls.append(('request_stop',reason)),r._seq_stop.set())
        r.secondary_errors=[]
        r._main_thread=threading.get_ident();r._waiting_main=True;r._owner_wait_timeout=lambda:1.
        r.summary=lambda:dict(evidence='CPU_SYNTHETIC_PORTS',probe_goal=f.bridge.probe_goal_completion)
        def emit(row):
            calls.append('normal_seal');f.events.append((row['event'],{k:v for k,v in row.items() if k!='event'}))
        r.emit=emit;r.seal=lambda:MultiRobotRuntime.seal(r)
        MultiRobotRuntime.after_outer_update(r,1)
        self.assertEqual(r.main_failures,[]);self.assertTrue(r._complete);self.assertTrue(r._endpoint_checked)
        self.assertEqual(calls.count('normal_seal'),1);self.assertEqual(f.bridge.probe_collection.collector.next_slot,1)
        self.assertTrue(r._target_closed);self.assertIsNotNone(r.sealed_probe)
        r.seal();self.assertEqual(calls.count('normal_seal'),1)
        self.assertEqual([s.phase for s in slots],['REQUEST_COMPLETE']*3)
        gate=CurrentBoundaryHandoff(r);r.current_boundary_handoff=gate;gate.outer=1
        self.assertFalse(gate.end_stopped())
        self.assertEqual(next(p['reason'] for n,p in f.events if n=='m2_next_update_blocked'),'PROBE_GOAL_COMPLETE')
        updates=[];self.assertFalse(advance_original_outer_update(NS(update=lambda:updates.append(1)),r,2))
        self.assertEqual(updates,[])
        business=business_review(f);self.assertEqual(business.errors,[]);self.assertTrue(business.summary()['probe_goal_complete'])
        # Consume the new handoff branch using a synthetic preceding full-D12 state.
        h=HandoffReviewSink(scenario=self.scenario);h.enabled=True;h.active=True;h.outer=1
        h.pre=h.post=step;h.collected=12;h.finalized=h.probe_collector_commits=1
        goal=f.bridge.probe_goal_completion
        for seq,row in enumerate((dict(event='m2_probe_goal_complete',**goal),dict(event='probe_sealed'),
                dict(event='m2_next_update_blocked',outer_id=1,reason='PROBE_GOAL_COMPLETE',clock=clock)),1):
            h.consume(row,dict(journal_sequence=seq))
        # Native callback/service evidence are synthetic ports, explicitly recorded here.
        h.counts.update(m2_callback_released=1,m2_main_service_enter=1)
        h.finish();self.assertEqual(h.errors,[]);self.assertTrue(h.summary()['complete'])

    def test_reviewer_rejects_goal_without_retirement_commit_or_exact_receipt(self):
        f=self.fixture();f.begin();f.start_capture((0,1,2));f.data_off((0,1,2));f.intervals();f.finish((0,1,2))
        for missing in ('m2_adapter_retired','layout_b_probe_collector_commit'):
            events=copy.deepcopy(f.events)
            events.pop(next(i for i,(n,p) in enumerate(events) if n==missing))
            with self.assertRaises(Exception):business_review(f,events)
        events=copy.deepcopy(f.events)
        goal=next(p for n,p in events if n=='m2_probe_goal_complete');goal['receipts'][1]['task_id']=1
        with self.assertRaises(Exception):business_review(f,events)

if __name__=='__main__':unittest.main(verbosity=2)

"""N3: production Runtime/reviewer paths with synthetic CPU ports; zero App."""
import copy
from pathlib import Path
import sys
import unittest
import numpy as np
import torch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_layout_b_integration import Fixture
from test_cr12_multi_robot_handoff import HandoffFixture
from _cr12_layout_b_profile import LayoutBExecutionContract
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_task_station_planar_handoff import plain
import _cr12_acceleration_diagnostic_contract as diagnostic


class RuntimeIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        f=HandoffFixture(candidate_contract=LayoutBExecutionContract(),business_factory=lambda:Fixture(initialize_camera=False))
        try:
            for _ in range(3):
                if not f.advance():raise AssertionError(f.runtime.first_failure)
            cls.rows=plain(f.rows)
            cls.context=f.context;cls.preplay=f.runtime.preplay
            cls.scenario=f.runtime.scenario
            cls.observed=[]
            for slot in f.runtime.slots:
                cls.observed.append(dict(previous=copy.deepcopy(slot.previous),sample=copy.deepcopy(slot.sample),
                    scope=f.runtime._acceleration_scope(slot),checks=copy.deepcopy(slot.source_evidence),
                    writer=copy.deepcopy(slot.writer.check_counts),accepted=slot.source_valid))
        finally:f.close()

    def test_real_runtime_source_writer_pair_and_three_actual_move_slots(self):
        self.assertEqual([r['scope']['robot_id'] for r in self.observed],[0,1,2])
        for row in self.observed:
            self.assertTrue(row['accepted']);self.assertEqual(row['checks']['phase'],'MOVE')
            self.assertTrue(row['checks']['checks']['passed'])
            self.assertGreater(row['writer']['base_native_acceleration'],0)
            self.assertEqual(row['scope']['actual_scene'],self.scenario.identity())
        accel=[r for r in self.rows if r['event']=='task_station_planar_acceleration_interval']
        self.assertEqual([r['robot_id'] for r in accel],[0,1,2])
        self.assertTrue(all(r['observation']['phase']=='MOVE' for r in accel))
        self.assertTrue(any(r['event']=='m2_slot_source' and r['robot_id']==2 and r['clock'][0]==3 for r in self.rows))

    def test_legacy_m2_actual_m3_and_illegal_identity_phase_row(self):
        for r in (0,1):
            self.assertEqual(diagnostic.phase_for_row(1,diagnostic.MULTI_ROBOT_PROFILE,
                phase_context=dict(robot_id=r,execution_phase='MOVE')),'MOVE')
        valid=self.observed[2]['scope']
        for r in (0,1,2):
            self.assertEqual(diagnostic.phase_for_row(1,valid['profile'],phase_context=dict(valid,robot_id=r)),'MOVE')
        for key,value in [('robot_id',3),('robot_id',9),('robot_id',-1),('robot_id',True),('execution_phase','WRONG')]:
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                diagnostic.phase_for_row(1,valid['profile'],phase_context=dict(valid,**{key:value}))
        for n in (0,25,-1,True):
            with self.subTest(row=n),self.assertRaises(ValueError):diagnostic.phase_for_row(n,valid['profile'],phase_context=valid)
        with self.assertRaises(ValueError):
            diagnostic.phase_for_row(1,valid['profile'],phase_context={k:v for k,v in valid.items() if k!='actual_scene'})
        altered=copy.deepcopy(valid);altered['actual_scene']['task_goal_sha256'][0]='wrong'
        with self.assertRaises(ValueError):diagnostic.phase_for_row(1,valid['profile'],phase_context=altered)

    def test_actual_source_clock_row_and_numerical_validation_preserved(self):
        saved=self.observed[2]
        for mode in ('source','identity','stale','skip','time','row','raw_ref','nan','inf'):
            old,after,scope=copy.deepcopy((saved['previous'],saved['sample'],saved['scope']))
            after['clock']=list(after['clock'])
            if mode=='source':after['source']='command_cache'
            elif mode=='identity':after['identity']['root_paths']=['/World/CR12_0/agv']
            elif mode=='stale':after['clock']=old['clock'][:]
            elif mode=='skip':after['clock'][0]+=1
            elif mode=='time':after['clock'][1]+=.01
            elif mode=='row':scope['row']=2
            elif mode=='raw_ref':scope['raw_refs']['current']['event']='command_cache'
            else:after['root_link_velocity_w'][0]=np.nan if mode=='nan' else np.inf
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                diagnostic.evaluate_acceleration(old,after,policy=diagnostic.RECORD_MODEL_BUDGET_EVENT,scope=scope)
        old,after,scope=copy.deepcopy((saved['previous'],saved['sample'],saved['scope']))
        after['root_link_velocity_w']=old['root_link_velocity_w']+np.array([.18*diagnostic.H,0,0,0,0,0])
        recorded=diagnostic.evaluate_acceleration(old,after,policy=diagnostic.RECORD_MODEL_BUDGET_EVENT,scope=scope)
        stopped=diagnostic.evaluate_acceleration(old,after)
        self.assertEqual(len(recorded['events']),1);self.assertEqual(len(stopped['hard_failures']),1)
        self.assertAlmostEqual(recorded['events'][0]['value'],.18)
        self.assertEqual(recorded['events'][0]['limit'],.1+.0012)

    def test_m3_original_numeric_replay_and_source_tamper(self):
        # Same getter packets and controls from the real Runtime path above.
        for corrupt in (False,True):
            rows=copy.deepcopy(self.rows)
            if corrupt:next(r for r in rows if r['event']=='m2_source_boundary')['samples'][2]['identity']['root_paths']=['/World/CR12_0/agv']
            context=copy.copy(self.context);context['robots']=[dict(c,static_obstacle_paths=(self.context['workpiece']['collision_path'],)) for c in context['robots']]
            sink=NumericSourceSink(context,scenario=self.scenario,preplay=self.preplay)
            for i,row in enumerate(rows,1):sink.consume(row,dict(journal_sequence=i))
            result=sink.finish()
            self.assertEqual(result['verified'],not corrupt,result.get('first_failure'))


def business_replay(rows,scenario,*,require_complete=False):
    sink=BusinessCameraSink(require_complete=require_complete,scenario=scenario,method='bounded_probe')
    for i,row in enumerate(rows,1):
        try:sink.consume(row,dict(journal_sequence=i))
        except Exception:break
    sink.finish()
    return sink.summary()


class BoundedReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2);f=Fixture()
        try:
            f.events.insert(0,('m2_source_boundary',dict(samples=f.samples(1))))
            f.block();f.events.append(('m2_source_boundary',dict(samples=f.samples(15))));f.block()
            cls.rows=[plain(dict(event=event,**payload)) for event,payload in f.events]
            cls.scenario=f.scenario
        finally:f.close()

    def test_original_authority_reward_collector_two_d12_horizon_without_50_completions(self):
        result=business_replay(self.rows,self.scenario,require_complete=True)
        self.assertTrue(result['verified'],result['errors'])
        self.assertEqual((result['blocks'],result['intervals'],result['collector_commits'],result['horizon_acks']),(2,24,2,1))
        self.assertEqual(result['tasks'],[]);self.assertEqual(result['camera_initialized'],3)
        first,last=result['bounded_proposals']
        self.assertEqual(first['actual_resolver_raw'],[[0,1,2]])
        self.assertEqual(first['effective_assignment'],[[0,1,2]])
        self.assertEqual(first['policy_raw_capacity'][0][:3],[[0],[1],[2]])
        self.assertIsNone(last['policy_raw_capacity'])
        self.assertEqual(last['capacity_observation'],'NOT_RECORDED_FORCED_ONLY')
        self.assertEqual(result['formal_static_feasibility'],'NOT_APPLICABLE_PROBE_AUTHORIZATION')
        self.assertTrue(all(r['update_count']==0 for r in self.rows if r['event']=='layout_b_probe_collector_commit'))

    def test_capacity_no_claim_300_maps_to_actual_50_without_effective_replacement(self):
        sink=BusinessCameraSink(require_complete=False,scenario=self.scenario,method='bounded_probe')
        row=copy.deepcopy(next(r for r in self.rows if r['event']=='m2_block_begin'))
        row['solver_measurement']['raw_capacity'][0][2][0]=300
        row['raw'][0][2]=row['raw_action_ids'][0][2]=row['solver_measurement']['raw_actual'][0][2]=50
        original=copy.deepcopy(row)
        sink._bounded_raw(row,np.array(row['raw']),np.array(row['decision_valid']))
        self.assertEqual(row,original)
        for mode in ('capacity50','capacity_padding_task','actual300','padding_actor','forced_sample'):
            bad=copy.deepcopy(row)
            if mode=='capacity50':bad['solver_measurement']['raw_capacity'][0][2][0]=50
            elif mode=='capacity_padding_task':bad['solver_measurement']['raw_capacity'][0][2][0]=299
            elif mode=='actual300':bad['raw'][0][2]=300
            elif mode=='padding_actor':bad['solver_measurement']['decision_valid_mask'][0][3][0]=True
            else:bad['solver_measurement']['raw_capacity'][0][3][0]=0
            with self.subTest(mode=mode),self.assertRaises(Exception):
                sink._bounded_raw(bad,np.array(bad['raw']),np.array(bad['decision_valid']))

    def test_reward_collector_source_effective_camera_terminal_tampering_rejected(self):
        for mode in ('reward','key','duplicate','missing_commit','source','source_ref','effective','camera','terminal','missing_ack'):
            rows=copy.deepcopy(self.rows)
            commit=next(r for r in rows if r['event']=='layout_b_probe_collector_commit')
            if mode=='reward':commit['reward']+=.1
            elif mode=='key':commit['transition_key'][2]+=1
            elif mode=='duplicate':rows.insert(rows.index(commit)+1,copy.deepcopy(commit))
            elif mode=='missing_commit':rows.remove(commit)
            elif mode=='source':next(r for r in rows if r['event']=='m2_source_boundary')['samples'][2]['identity']['root_paths']=['/World/CR12_0/agv']
            elif mode=='source_ref':next(r for r in rows if r['event']=='m2_interval')['source_refs']['2']['robot_id']=0
            elif mode=='effective':next(r for r in rows if r['event']=='m2_block_begin')['effective'][0][2]=0
            elif mode=='camera':next(r for r in rows if r['event']=='m2_camera_initialized_one')['evidence']['updates_enabled']=True
            elif mode=='terminal':next(r for r in reversed(rows) if r['event']=='m2_block_complete')['outcome']['truncated']=[False]
            else:rows=[r for r in rows if r['event']!='m2_horizon_terminal_ack']
            result=business_replay(rows,self.scenario)
            with self.subTest(mode=mode):self.assertFalse(result['verified'],result)

    def test_partial_prefix_does_not_create_d12_or_erase_runtime_failure(self):
        stop=next(i for i,r in enumerate(self.rows) if r['event']=='m2_interval')
        rows=copy.deepcopy(self.rows[:stop])+[dict(event='failure',failure=dict(message='N2 preserved failure'))]
        result=business_replay(rows,self.scenario)
        self.assertTrue(result['verified'],result['errors']);self.assertTrue(result['failed_runtime'])
        self.assertEqual((result['blocks'],result['collector_commits'],result['tasks']),(0,0,[]))
        rows.append(copy.deepcopy(next(r for r in self.rows if r['event']=='layout_b_probe_collector_commit')))
        self.assertFalse(business_replay(rows,self.scenario)['verified'])

    def test_existing_handoff_reviewer_accepts_probe_horizon_ack_only_in_probe_scope(self):
        from unittest.mock import patch
        import test_cr12_multi_robot_handoff_review as existing
        from _cr12_multi_robot_handoff_review import HandoffReviewSink
        rows=existing.stream_rows(blocks=2)
        next(r for r in rows if r['event']=='m2_terminal_ack')['event']='m2_horizon_terminal_ack'
        with patch.object(existing,'HandoffReviewSink',lambda **kw:HandoffReviewSink(scenario=self.scenario,**kw)):
            _,result=existing.check_rows(rows)
        self.assertTrue(result['complete'],result['errors'])
        self.assertEqual((result['finalized'],result['intervals']),(2,24))
        _,legacy=existing.check_rows(rows)
        self.assertFalse(legacy['complete'])


if __name__=='__main__':unittest.main(verbosity=2)

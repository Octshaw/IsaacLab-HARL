"""Fixed-observation replay: pure counter negatives and one CPU native-port route."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'scripts/environments'), str(Path(__file__).parent)]
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_parking_observation_contract as parking
import _cr12_task_station_parking_observation_profile as c
import _cr12_task_station_parking_observation_supervision as h
import _cr12_task_station_planar_supervision as base
import supervise_cr12_carrier_poisson_reference as shared
import test_cr12_task_station_planar_runtime as live
import test_cr12_task_station_parking_observation_runtime as observation_runtime
import test_cr12_mounted_transfer_supervisor as ports
import test_cr12_task_station_planar_supervision as legacy_tests
import test_cr12_task_station_parking_observation_handoff as analysis_tests
import supervise_cr12_task_station_parking_observation as supervisor


def numeric_sample(row, *, speed=.0002):
    """SYNTHETIC exact station, sufficient only for the isolated parking predicate."""
    pose = base.previous.pc.pose_from_wxyz([.3, 0., .053],
        [np.cos(np.pi/24), 0., 0., np.sin(np.pi/24)])
    return dict(clock=[2+row, (2+row)*c.H], root_pose=pose.copy(),
        root_link_velocity_w=np.array([speed,0.,0.,0.,0.,speed]),
        body_poses={'agv':pose.copy()}, body_link_velocity_w=np.zeros((7,6)),
        carrier=dict(pose=pose.copy(), link_velocity_w=np.zeros(6)))


def parking_records(state, sample, row):
    measured = c.parking_metrics(sample, row=row, baseline_clock=[2,2*c.H],
        previous_parking_clock=state['last_observed_clock'], parking_policy=parking.VERSION)
    after = parking.advance(state, measured)
    clock = dict(post_count=sample['clock'][0], completed_time_s=sample['clock'][1])
    decision = dict(evidence={'parking':copy.deepcopy(measured)}, journal_sequence=30,
        legacy_owner_token=row, clock=clock)
    fact = dict(evidence=copy.deepcopy(measured), window=copy.deepcopy(after), journal_sequence=20,
        legacy_owner_token=row, legacy_accepted_sequence=row, clock=copy.deepcopy(clock))
    return measured, after, decision, fact, dict(journal_sequence=10)


def actual_records(test, *, mode='hard_fd'):
    """Real project callback/adapter/journal; declared synthetic dynamics, no App."""
    helper = ports.MountedTransferSupervisorTests()
    helper.setUp(); test.addCleanup(helper.doCleanups)
    configuration = json.loads((ports.R/'mounted_transfer_scene_fixture_02.json').read_text(
        encoding='utf-8'))['configuration']
    original_writer = live.TrackedDurableJournal
    original_preplay = live.TaskStationPlanarRuntime.set_preplay_evidence
    def writer(path, *, identity):
        return original_writer(path, identity=dict(identity, attempt=str(Path(path).parent.resolve())))
    def preplay(runtime, snapshot):
        snapshot = copy.deepcopy(snapshot)
        for joint in snapshot['joints']:
            joint.update(state_api_valid=True, drive_api_valid=True)
            for name, prop in joint['properties'].items():
                prop.update(valid=True, name='CPU_SCHEMA_'+name, type_name='float')
        return original_preplay(runtime, snapshot)
    class Fixture(observation_runtime.Fixture):
        def __init__(self):
            super().__init__()
            self.runtime.fixture_attempt_id = self.raw_path.parent.name
            self.runtime._acceleration_accumulator = acceleration.AccelerationAccumulator(
                self.raw_path.parent.name, profile=c.CANDIDATE)
            if mode == 'complete':
                self.disturbances.update({row:np.array([.0002,0.,0.,0.,0.,.0002])
                    for row in range(903,1024)})
                self.disturbances.update({2:np.array([-.0006,0.,0.,0.,0.,0.]),
                    3:np.array([.0006,0.,0.,0.,0.,0.])})
            else:
                self.disturbances[1] = np.array([.002,0.,0.,0.,0.,0.])
        def sink(self, row):
            if self.journal.snapshot_prefix()['last_sequence'] == 0:
                self.journal.write(dict(event='carrier_scene_configuration', configuration=configuration))
            super().sink(row)
            if row['event'] == 'probe_sealed':
                (self.raw_path.parent/'probe_result.json').write_text(json.dumps(row['probe']), encoding='utf-8')
    with patch.object(live, 'TrackedDurableJournal', writer), patch.object(
            live.TaskStationPlanarRuntime, 'set_preplay_evidence', preplay):
        _, result, outer, fixture = helper.records(fixture_factory=Fixture,
            callback_count=1025 if mode == 'complete' else 3, candidate_contract=c)
    test.addCleanup(fixture.close)
    return fixture.raw_path.parent, result, outer, fixture


class ParkingObservationSupervisionTests(unittest.TestCase):
    def test_parking_replay_keeps_speed_failure_and_two_counter_sequences(self):
        for mode in ('first_failure','all_failure','relapse'):
            state=parking.initial_state()
            with self.subTest(mode=mode):
                for row in range(903,1024):
                    bad = mode=='all_failure' or row==903 or mode=='relapse' and row==910
                    sample=numeric_sample(row,speed=.0002 if bad else 0.)
                    measured,expected,decision,fact,response=parking_records(state,sample,row)
                    result,state=base._parking_step_checks(state,sample,row=row,baseline_clock=[2,2*c.H],
                        decision=decision,fact=fact,response_fact=response,candidate_contract=c)
                    self.assertEqual(state,expected)
                    self.assertTrue(result['passed'])
                    self.assertEqual(result['sample_qualified'],not bad)
                self.assertEqual(state['observed_count'],121)
                self.assertTrue(state['observed_complete'])
                self.assertFalse(state['passed'])
                self.assertFalse(state['all_samples_pass'])
                self.assertEqual(state['qualified_count'],{'first_failure':120,'all_failure':0,'relapse':119}[mode])
                self.assertEqual(state['first_speed_failure']['row'],903)
                self.assertEqual(state['last_observed_clock'],[1025,1025*c.H])
                self.assertIsNone(state['first_hard_failure'])
        old=c.parking_metrics(numeric_sample(903),row=903,baseline_clock=[2,2*c.H])
        self.assertFalse(old['passed'])
        self.assertNotIn('speed_failures',old)

    def test_parking_replay_rejects_numeric_summary_clock_owner_and_scope_tampering(self):
        initial=parking.initial_state(); sample=numeric_sample(903)
        measured,after,decision,fact,response=parking_records(initial,sample,903)
        for change in ('value','qualified','progress','erase_first','clock','owner','order','policy','duplicate'):
            with self.subTest(change=change):
                state=copy.deepcopy(initial); f=copy.deepcopy(fact); d=copy.deepcopy(decision)
                if change=='value': f['evidence']['metrics']['root_parking_linear_mps']['value']=0.
                elif change=='qualified': f['window']['qualified_count']=1
                elif change=='progress': f['window']['observed_count']=0
                elif change=='erase_first': f['window']['first_speed_failure']=None
                elif change=='clock': f['clock']['post_count']+=1
                elif change=='owner': f['legacy_owner_token']+=1
                elif change=='order': f['journal_sequence']=31
                elif change=='policy': f['evidence']['policy_version']='UNKNOWN'
                else: state=copy.deepcopy(after)
                with self.assertRaises(ValueError):
                    base._parking_step_checks(state,sample,row=903,baseline_clock=[2,2*c.H],
                        decision=d,fact=f,response_fact=response,candidate_contract=c)
        shifted=numeric_sample(903); shifted['body_poses']['agv'][0,3]+=.001
        measured,expected,decision,fact,response=parking_records(initial,shifted,903)
        result,state=base._parking_step_checks(initial,shifted,row=903,baseline_clock=[2,2*c.H],
            decision=decision,fact=fact,response_fact=response,candidate_contract=c)
        self.assertFalse(result['passed'])
        self.assertEqual(state['observed_count'],0)
        self.assertIsNotNone(state['first_speed_failure'])
        self.assertIsNotNone(state['first_hard_failure'])
        with self.assertRaises(ValueError):
            base._parking_step_checks(initial,sample,row=903,baseline_clock=[2,2*c.H],
                decision=decision,fact=fact,response_fact=response,candidate_contract=base.contract)

    def test_new_profile_partial_keeps_deviation_and_hard_fd_failure(self):
        attempt,result,outer,fixture=actual_records(self)
        reviewed=h.raw_checks(result,attempt,shared=shared)
        self.assertEqual(reviewed['errors'],[],reviewed)
        self.assertFalse(reviewed['complete'])
        self.assertTrue(reviewed['physical_decision_obtained'])
        self.assertEqual(reviewed['parking']['observed_count'],0)
        self.assertEqual(reviewed['counts']['consumed_targets'],0)
        self.assertEqual(reviewed['acceleration_diagnostics']['acceleration_model_consistency'],'DEVIATION')
        self.assertIsNotNone(reviewed['first_model_deviation'])
        self.assertTrue(any('fd_' in v['gate'] for v in reviewed['first_physical_failure']['failures']))
        self.assertIsNotNone(reviewed['first_execution_failure'])

    def test_direct_references_and_outcome_do_not_require_old_park_or_preview_acceptance(self):
        frozen=dict(prior_acceleration_reference={n:base.sha(h.PRIOR/n) for n in h.REFERENCE_FILES},
            parking_design_reference={n:base.sha(h.DESIGN/n) for n in h.DESIGN_FILES})
        self.assertTrue(h.read_prior(frozen))
        self.assertEqual((c.LIMITS['apps'],c.LIMITS['cumulative_tree_s']),(2,1800))
        raw=dict(complete=True,physical_decision_obtained=True,planar_motion_status='PASS',
            parking=dict(observation_status='PARKING_OBSERVATION_COMPLETE',passed=False,
                first_speed_failure={'row':903}),first_execution_failure=None,
            acceleration_diagnostics={'acceleration_model_consistency':'DEVIATION'},
            readonly_handoff=dict(exported=True,preview_status='CPU_PREVIEW_REJECTED'))
        outcome=h.outcome({'runtime':{}},dict(advance_allowed=True,transfer_validation=raw,
            all_owned_processes_exited=True,remaining_owned_pids=[]))
        self.assertEqual(outcome['execution_completion_status'],'COMPLETE')
        self.assertEqual(outcome['original_fixed_park_status'],'NOT_ESTABLISHED')
        self.assertEqual(outcome['acceleration_model_consistency'],'DEVIATION')
        self.assertFalse(outcome['actual_arm_enable'])
        self.assertFalse(outcome['engineering_recovery_eligible'])
        self.assertTrue(outcome['milestone_stop_required'])

    def test_analysis_error_record_keeps_observation_and_rejects_hard_source_downgrade(self):
        clock={'post_count':1025,'completed_time_s':1025*c.H}
        error=dict(type='ValueError',message='SYNTHETIC analysis-only implementation error',category=None)
        fact=dict(event=base.PREFIX+'_analysis_failure',journal_sequence=20,error=error,
            clock=clock,legacy_owner_token=1025,legacy_accepted_sequence=1025)
        reference={'event':fact['event'],'journal_sequence':20}
        handoff=dict(status='READONLY_ANALYSIS_ERROR',analysis_ref=None,snapshot_ref=None,
            preview_status='NOT_RUN',error_ref=reference)
        decision=dict(evidence={'handoff':copy.deepcopy(handoff)},journal_sequence=30,
            clock=copy.deepcopy(clock),legacy_owner_token=1025)
        entry={'runtime':{'first_analysis_error':dict(error=error,raw_ref=reference)}}
        rows=[dict(event=base.PREFIX+'_parking',journal_sequence=10),fact]
        kwargs=dict(entry=entry,rows=rows,samples=[None]*1025,decisions=[decision],receipts=[],
            request=None,model=None,summary={'handoff':handoff},parking={'observed_complete':True},
            motion={'status':'PASS'},fact=None,b=2,candidate_contract=c)
        checked=base._handoff_checks(**kwargs)
        self.assertFalse(checked['exported'])
        self.assertEqual(checked['status'],'READONLY_ANALYSIS_ERROR')
        for change in ('source','clock','owner','order','missing'):
            with self.subTest(change=change):
                values=copy.deepcopy({key:value for key,value in kwargs.items() if key!='candidate_contract'})
                values['candidate_contract']=c
                failure=values['rows'][-1]
                if change=='source':
                    failure['error']['category']='READONLY_ANALYSIS_SOURCE_INVALID'
                    values['entry']['runtime']['first_analysis_error']['error']['category']='READONLY_ANALYSIS_SOURCE_INVALID'
                elif change=='clock':failure['clock']['post_count']-=1
                elif change=='owner':failure['legacy_owner_token']-=1
                elif change=='order':failure['journal_sequence']=31
                else:values['rows'].pop()
                with self.assertRaises(ValueError):base._handoff_checks(**values)

    def test_terminal_analysis_exact_replay_uses_new_schema_without_park_permission(self):
        # Isolated terminal SYNTHETIC fixture; upstream source/sequence proof is
        # covered by the single full route, not inferred from these inputs.
        sample,kw,_=analysis_tests.fixture()
        kw['last_target']=dict(target_index=902,attempted=True,returned=True,exception=None,
            expected_consumption_clock=[905,905*c.H],before_context=copy.deepcopy(kw['context']),
            consumed=True,consumed_clock=[905,905*c.H])
        calculated=base.handoff.export_readonly_analysis(sample,**kw)
        reference=dict(event=base.PREFIX+'_handoff',journal_sequence=20)
        projection=dict(status=calculated['status'],analysis_ref=reference,
            snapshot_ref=reference,preview_status=calculated['preview']['status'],error_ref=None)
        ev=dict(controller=kw['controller'],drive_targets=kw['drive_targets'],
            source_receipt=kw['source_receipt'],handoff=projection)
        fact=dict(event=reference['event'],journal_sequence=20,evidence=calculated,
            legacy_owner_token=sample['clock'][0])
        rows=[dict(event=base.PREFIX+'_target_before',before_context=kw['last_target']['before_context']),
            dict(event='mounted_readiness_controller_created',state=kw['initial_controller']),fact]
        entry={'runtime':dict(first_analysis_error=None,mounted_backend={
            'parameter_admission':{'joints':{'get_dof_limits':kw['joint_limits']}}})}
        arguments=dict(entry=entry,rows=rows,samples=[None]*1024+[sample],
            decisions=[dict(evidence=ev,legacy_owner_token=sample['clock'][0])],receipts=[],
            request=kw['request'],model=kw['model'],summary=dict(handoff=projection,
                last_target=kw['last_target'],pending_target=None),parking=kw['parking'],
            motion={'status':'PASS'},fact=fact,b=2,candidate_contract=c,
            model_summary=kw['acceleration_diagnostics'])
        result=base._handoff_checks(**arguments)
        self.assertTrue(result['exported'])
        self.assertEqual(result['control_authority'],'NONE')
        self.assertFalse(kw['parking']['passed'])
        self.assertEqual(result['snapshot_sha256'],calculated['snapshot']['snapshot_sha256'])
        fact['evidence']['snapshot']['snapshot_sha256']='tampered'
        with self.assertRaises(ValueError):base._handoff_checks(**arguments)

    def test_new_constructor_missing_trace_preserves_failure_and_single_recovery(self):
        keys=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE',
            'MOUNTED_MODE','OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={key:getattr(shared,key) for key in keys}
        try:
            supervisor.configure()
            self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(2,1800))
            with tempfile.TemporaryDirectory(prefix='cr12_observation_constructor_cpu_') as directory:
                shared.OUTPUT=Path(directory);attempt=shared.OUTPUT/'attempt_01'
                with patch.object(legacy_tests,'c',c):
                    _,_,frozen,_,completion=legacy_tests.constructor_records(attempt)
                with patch.object(shared,'completion_checks',side_effect=lambda *args:copy.deepcopy(completion)):
                    checked=shared.reconcile_attempt(1)
                    self.assertTrue(checked['constructor_recovery_eligible'])
                    self.assertFalse(checked['resource_closeout_pass'])
                    self.assertEqual(checked['core_exit_status'],'FAIL')
                    self.assertIsNone(checked['trace_sha256'])
                    frozen['recovery_reason']['constructor_fresh_recovery_ordinal']=1
                    (attempt/'preflight.json').write_text(json.dumps(frozen),encoding='utf-8')
                    self.assertFalse(shared.reconcile_attempt(1)['constructor_recovery_eligible'])
                self.assertFalse((attempt/'probe_trace.jsonl').exists())
        finally:
            for key,value in saved.items():setattr(shared,key,value)

    def test_full_native_replay_complete_observation_with_failed_certificate_and_no_authority_analysis(self):
        # The parent selects this one full path once; no historical route replay.
        attempt,result,outer,fixture=actual_records(self,mode='complete')
        reviewed=h.raw_checks(result,attempt,shared=shared)
        self.assertEqual(reviewed['errors'],[],reviewed)
        self.assertTrue(reviewed['complete'],reviewed)
        self.assertEqual(reviewed['counts']['consumed_targets'],903)
        self.assertEqual(reviewed['counts']['measurement_rows_complete'],1023)
        self.assertEqual(reviewed['counts']['no_submission_intervals'],120)
        state=reviewed['parking']
        self.assertTrue(state['observed_complete'])
        self.assertEqual(state['observed_count'],121)
        self.assertEqual(state['qualified_count'],0)
        self.assertFalse(state['passed'])
        self.assertEqual(state['first_speed_failure']['row'],903)
        self.assertEqual(state['last_observed_clock'],[1025,1025*c.H])
        self.assertIsNone(reviewed['first_execution_failure'])
        self.assertEqual(reviewed['acceleration_diagnostics']['acceleration_model_consistency'],'DEVIATION')
        self.assertEqual(reviewed['acceleration_diagnostics']['durable_interval_count'],1023)
        self.assertTrue(reviewed['readonly_handoff']['exported'])
        self.assertEqual(reviewed['readonly_handoff']['control_authority'],'NONE')
        initial=base._one(fixture.rows,'mounted_readiness_controller_created')['state']
        self.assertEqual(fixture.runtime.backend.controller_state(),initial)
        self.assertIsNone(result['runtime']['mounted_backend']['q_ref'])
        self.assertFalse(result['runtime']['actual_arm_enable'])
        outer.update(transfer_validation=reviewed,advance_allowed=True)
        projected=h.outcome(result,outer)
        self.assertEqual(projected['parking_observation_status'],'PARKING_OBSERVATION_COMPLETE')
        self.assertEqual(projected['original_fixed_park_status'],'NOT_ESTABLISHED')
        self.assertEqual(projected['execution_completion_status'],'COMPLETE')
        self.assertFalse(projected['actual_arm_enable'])
        self.assertLess(len(json.dumps(reviewed).encode()),1024*1024)


if __name__ == '__main__':
    unittest.main()

"""Versioned raw replay and unchanged owned lifecycle; all ports are CPU doubles."""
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
import _cr12_acceleration_diagnostic_contract as a
import _cr12_task_station_acceleration_diagnostic_profile as c
import _cr12_task_station_acceleration_diagnostic_supervision as h
import _cr12_task_station_planar_supervision as base
import run_cr12_task_station_acceleration_diagnostic as run
import run_cr12_task_station_planar_motion as old_run
import supervise_cr12_task_station_acceleration_diagnostic as supervisor
import supervise_cr12_task_station_planar_motion as old_supervisor
import supervise_cr12_carrier_poisson_reference as shared
import test_cr12_task_station_planar_supervision as old_tests
import test_cr12_task_station_planar_runtime as live
import test_cr12_mounted_transfer_supervisor as ports


def actual_records(test, *, mode='hard_fd'):
    """Use actual project callbacks/adapter/journal; dynamics are a declared CPU model."""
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
    class Fixture(live.Fixture):
        def __init__(self):
            with patch.object(live, 'c', c):
                super().__init__()
            self.runtime.fixture_attempt_id = self.raw_path.parent.name
            self.runtime._acceleration_accumulator = a.AccelerationAccumulator(self.raw_path.parent.name)
        def sink(self, row):
            if self.journal.snapshot_prefix()['last_sequence'] == 0:
                self.journal.write(dict(event='carrier_scene_configuration', configuration=configuration))
            super().sink(row)
            if row['event'] == 'probe_sealed':
                (self.raw_path.parent/'probe_result.json').write_text(json.dumps(row['probe']), encoding='utf-8')
        def step(self):
            next_row = None if self.runtime._initial_post is None else self.runtime._post+1-self.runtime._initial_post
            if mode == 'hard_fd' and next_row == 1:
                return super().step([.002,0,0,0,0,0])
            if mode == 'contact_unknown' and next_row == 1:
                return super().step([.0012,0,0,0,0,0])
            if mode == 'contact_unknown' and next_row == 2:
                self.ports.contact_views[0].forces[0,0,0] = .1001
            if mode == 'complete' and next_row in (2,3):
                return super().step([-.0006 if next_row == 2 else .0006,0,0,0,0,0])
            return super().step()
    count = dict(hard_fd=3, contact_unknown=4, complete=1025)[mode]
    with patch.object(live, 'TrackedDurableJournal', writer), patch.object(
            live.TaskStationPlanarRuntime, 'set_preplay_evidence', preplay):
        _, result, outer, fixture = helper.records(fixture_factory=Fixture,
            callback_count=count, candidate_contract=c)
    test.addCleanup(fixture.close)
    return fixture.raw_path.parent, result, outer, fixture


class AccelerationDiagnosticSupervisionTests(unittest.TestCase):
    def test_entry_profile_and_owned_budget_are_explicit_with_old_defaults(self):
        sentinel = object()
        with patch.object(run, 'run_planar', return_value=sentinel) as invoked:
            self.assertIs(run.run_diagnostic(1,2,3,4,5), sentinel)
            invoked.assert_called_once_with(1,2,3,4,5,candidate_contract=c)
        with patch.object(run.mounted, 'main', return_value=17) as invoked:
            self.assertEqual(run.main(['--cpu-port']), 17)
            self.assertIs(invoked.call_args.kwargs['candidate_contract'], c)
            self.assertIs(invoked.call_args.kwargs['validator'], h.validate_frozen)
        keys=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE',
            'MOUNTED_MODE','OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={k:getattr(shared,k) for k in keys}
        try:
            supervisor.configure()
            self.assertIs(shared.transfer_helpers(), h)
            self.assertEqual(shared.CANDIDATE, a.PROFILE)
            self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()), (3,2700))
            self.assertEqual([shared.LIMITS[k] for k in ('total_physics','source_acquisition',
                'target_calls','measurement_intervals','parking_samples')], [1031,1027,903,1023,121])
            old_supervisor.configure()
            self.assertIs(shared.transfer_helpers(), base)
            self.assertEqual(shared.CANDIDATE, base.contract.CANDIDATE)
            self.assertIs(old_run.run_planar.__kwdefaults__['candidate_contract'], base.contract)
        finally:
            for key,value in saved.items(): setattr(shared,key,value)

    def test_new_constructor_missing_trace_keeps_core_failure_and_one_fresh_recovery(self):
        keys=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE',
            'MOUNTED_MODE','OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={k:getattr(shared,k) for k in keys}
        try:
            supervisor.configure()
            with tempfile.TemporaryDirectory(prefix='cr12_diagnostic_constructor_cpu_') as directory:
                shared.OUTPUT = Path(directory); attempt=shared.OUTPUT/'attempt_01'
                with patch.object(old_tests, 'c', c):
                    _,_,frozen,_,completion = old_tests.constructor_records(attempt)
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
            for key,value in saved.items(): setattr(shared,key,value)

    def test_actual_partial_retains_deviation_and_independent_fd_hard_failure(self):
        attempt,result,outer,fixture=actual_records(self)
        reviewed=h.raw_checks(result,attempt,shared=shared)
        self.assertEqual(reviewed['errors'],[],reviewed)
        self.assertFalse(reviewed['complete'])
        self.assertTrue(reviewed['physical_decision_obtained'])
        self.assertEqual(reviewed['counts']['consumed_targets'],0)
        self.assertEqual(reviewed['acceleration_diagnostics']['acceleration_model_consistency'],'DEVIATION')
        self.assertEqual(reviewed['acceleration_diagnostics']['event_count'],1)
        self.assertIsNotNone(reviewed['first_model_deviation'])
        self.assertTrue(any('fd_' in f['gate'] for f in reviewed['first_physical_failure']['failures']))
        self.assertNotEqual(reviewed['first_model_deviation'],reviewed['first_execution_failure'])
        self.assertTrue(result['runtime']['mounted_writer']['poisoned'])
        decoded=h.hydrate(result,attempt)
        rows=decoded['raw_rows']; identity=base.previous._identity(decoded['entry'],rows)
        samples,_=base.previous._samples(rows,identity)
        decisions=base._events(rows,'mounted_drive_evidence_sample')
        original=next(r for r in rows if r.get('event')=='task_station_planar_acceleration_interval')
        for change in ('value','phase','reference','duplicate','policy','summary'):
            with self.subTest(change=change):
                altered=copy.deepcopy(rows); entry_value=copy.deepcopy(decoded['entry'])
                fact=next(r for r in altered if r.get('event')==original['event'])
                if change=='value': fact['observation']['metrics'][a.ACCELERATION_GATES[0]]['value'] += .001
                elif change=='phase': fact['observation']['phase']='PARK'
                elif change=='reference': fact['observation']['raw_refs']['current']['journal_sequence'] -= 1
                elif change=='duplicate': altered.append(copy.deepcopy(fact))
                elif change=='policy': fact['observation']['policy_version']='unknown'
                else: entry_value['runtime']['acceleration_diagnostics']['event_count']=0
                with self.assertRaises(ValueError):
                    base._acceleration_review(entry_value,altered,samples,decisions,attempt,candidate_contract=c)

    def test_contact_before_diagnostic_record_is_unknown_and_does_not_erase_prior_event(self):
        attempt,result,outer,fixture=actual_records(self,mode='contact_unknown')
        reviewed=h.raw_checks(result,attempt,shared=shared)
        self.assertEqual(reviewed['errors'],[],reviewed)
        self.assertTrue(reviewed['physical_decision_obtained'])
        self.assertEqual(reviewed['acceleration_diagnostics']['event_count'],1)
        self.assertEqual(reviewed['acceleration_diagnostics']['unknown_interval_count'],1)
        self.assertEqual(reviewed['counts']['consumed_targets'],1)
        self.assertTrue(any(f['gate']=='original_forbidden_pair_contact'
            for f in reviewed['first_physical_failure']['failures']))
        decoded=h.hydrate(result,attempt)
        decision=next(r for r in decoded['raw_rows'] if r.get('event')=='mounted_drive_evidence_sample'
            and r['evidence']['relative_row']==1)
        fact=next(r for r in decoded['raw_rows'] if r.get('event')=='task_station_planar_response')
        receipt={k:copy.deepcopy(v) for k,v in decision['evidence']['source_receipt'].items()
            if k!='acceleration'}
        base._response_receipt_check(fact,decision,receipt)
        for change in ('receipt_clock','missing_receipt','stale_interval','order','owner'):
            with self.subTest(response_tamper=change):
                altered=copy.deepcopy(fact)
                if change=='receipt_clock': altered['source_receipt']['clock'][0]-=1
                elif change=='missing_receipt': altered.pop('source_receipt')
                elif change=='stale_interval': altered['acceleration_interval_ref']['row']+=1
                elif change=='order': altered['journal_sequence']=decision['journal_sequence']+1
                else: altered['legacy_owner_token']+=1
                with self.assertRaises(ValueError): base._response_receipt_check(altered,decision,receipt)

    def test_full_native_replay_allows_deviation_with_fixed_park_and_readonly_handoff(self):
        attempt,result,outer,fixture=actual_records(self,mode='complete')
        reviewed=h.raw_checks(result,attempt,shared=shared)
        self.assertEqual(reviewed['errors'],[],reviewed)
        self.assertTrue(reviewed['complete'],reviewed)
        self.assertEqual(reviewed['counts']['consumed_targets'],903)
        self.assertEqual(reviewed['counts']['measurement_rows_complete'],1023)
        self.assertEqual(reviewed['parking']['count'],121)
        self.assertTrue(reviewed['parking']['passed'])
        self.assertEqual(reviewed['acceleration_diagnostics']['acceleration_model_consistency'],'DEVIATION')
        self.assertGreater(reviewed['acceleration_diagnostics']['event_count'],0)
        self.assertEqual(reviewed['acceleration_diagnostics']['durable_interval_count'],1023)
        self.assertTrue(reviewed['readonly_handoff']['exported'])
        self.assertIsNone(reviewed['first_execution_failure'])
        initial=base._one(fixture.rows,'mounted_readiness_controller_created')['state']
        self.assertEqual(fixture.runtime.backend.controller_state(),initial)
        self.assertIsNone(result['runtime']['mounted_backend']['q_ref'])
        self.assertFalse(result['runtime']['actual_arm_enable'])
        outer.update(transfer_validation=reviewed,advance_allowed=True)
        projected=h.outcome(result,outer)
        self.assertEqual(projected['execution_completion_status'],'COMPLETE')
        self.assertEqual(projected['acceleration_model_consistency'],'DEVIATION')
        self.assertTrue(projected['milestone_stop_required'])
        self.assertFalse(projected['actual_arm_enable'])
        self.assertLess(len(json.dumps(reviewed).encode()),1024*1024)


if __name__ == '__main__':
    unittest.main()

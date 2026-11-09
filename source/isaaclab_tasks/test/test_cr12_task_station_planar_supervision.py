"""Independent journal replay and physical-prefix layering; no native imports."""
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
import _cr12_task_station_planar_contract as c
import _cr12_task_station_planar_supervision as h
import supervise_cr12_task_station_planar_motion as entry
import supervise_cr12_carrier_poisson_reference as shared
import test_cr12_task_station_planar_runtime as live
import test_cr12_task_station_planar_handoff as handoff_ports
import test_cr12_mounted_transfer_supervisor as ports
from test_cr12_compact_closeout_supervision import private_cleanup


def actual_records(test, *, mode='complete'):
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
    class Live(live.Fixture):
        def __init__(self):
            super().__init__()
            self.runtime.fixture_attempt_id = self.raw_path.parent.name
            if mode == 'parking': self.parking_twist_row = 903
            if mode == 'start_domain':
                self.ports.fx.carrier_pose[0,3] = .0006
                self.ports.fx.root[0,3] = .0006
        def backend(self,runtime):
            backend=super().backend(runtime)
            if mode=='contact_first':
                initialize=backend.initialize
                def with_force():
                    result=initialize()
                    self.ports.contact_views[0].forces[0,0,0]=.1001
                    return result
                backend.initialize=with_force
            return backend
        def sink(self, row):
            if self.journal.snapshot_prefix()['last_sequence'] == 0:
                self.journal.write(dict(event='carrier_scene_configuration', configuration=configuration))
            super().sink(row)
            if row['event'] == 'probe_sealed':
                (self.raw_path.parent/'probe_result.json').write_text(json.dumps(row['probe']), encoding='utf-8')
        def step(self):
            if mode=='contact' and self.runtime._post==1:
                self.ports.contact_views[0].forces[0,0,0]=.1001
            if mode == 'source' and self.runtime._post == 1:
                return super().step([.001,0,0,0,0,0])
            if mode == 'unadmitted':
                return super().step([.0007,0,0,0,0,0])
            return super().step()
    count = dict(complete=1025, parking=905, source=2, unadmitted=4, start_domain=4,
        contact=2,contact_first=1)[mode]
    with patch.object(live,'TrackedDurableJournal',writer), patch.object(
            live.TaskStationPlanarRuntime,'set_preplay_evidence',preplay):
        _, result, outer, fixture = helper.records(fixture_factory=Live, callback_count=count, candidate_contract=c)
    test.addCleanup(fixture.close)
    return fixture.raw_path.parent, result, outer, fixture


def constructor_records(attempt):
    """Small persisted CPU fixture, explicitly no App or physical capture."""
    attempt.mkdir()
    identity = dict(candidate=c.CANDIDATE, case_id=c.CASE, run_role=c.CASE)
    result = dict(identity, target_attempts=0, playing_outer_updates=0,
        probe_evidence_complete=False)
    frozen = dict(identity, recovery_reason=dict(kind='bounded_task_station_planar_motion'))
    outer = dict(identity, target_pid=77, conda_pid=77, total_physics=None,
        owned_process_exit_records=[dict(pid=77,creation_filetime=123456,actual_exit_code=3221225477)],
        owned_process_identities_complete=True, all_owned_processes_exited=True,
        remaining_owned_pids=[], stage_names=['process_started','app_constructor_begin'],
        app_ready_event=None, constructor_recovery_eligible=True)
    for name,value in [('result.json',result),('preflight.json',frozen),('supervisor_result.json',outer)]:
        (attempt/name).write_text(json.dumps(value),encoding='utf-8')
    startup=[dict(sequence=0,event='milestone',stage='entry_begin',pid=77),
        dict(sequence=1,event='milestone',stage='constructor_begin',pid=77)]
    (attempt/'startup_diagnostics.jsonl').write_text(
        ''.join(json.dumps(v)+'\n' for v in startup),encoding='utf-8')
    (attempt/'force_events.jsonl').write_text('',encoding='utf-8')
    completion=dict(checks=dict(physical_protocol=False), protocol_records=dict(
        complete=False,physical_decision_obtained=False,source_samples=0),
        role_aware_closeout=dict(advance_allowed=False,core_exit_status='FAIL',
            resource_closeout_pass=False,owned_remainder_status='OWNED_REMAINDER_ZERO'))
    return result,outer,frozen,startup,completion


class TaskStationPlanarSupervisionTests(unittest.TestCase):
    def test_constructor_missing_trace_reconcile_preserves_core_failure_and_old_strictness(self):
        keys=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE',
            'MOUNTED_MODE','OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={k:getattr(shared,k) for k in keys}
        try:
            entry.configure()
            with tempfile.TemporaryDirectory(prefix='cr12_constructor_cpu_') as directory:
                shared.OUTPUT=Path(directory)
                attempt=shared.OUTPUT/'attempt_01'
                _,_,frozen,_,completion=constructor_records(attempt)
                before={p.name:h.sha(p) for p in attempt.iterdir()}
                with patch.object(shared,'completion_checks',side_effect=lambda *a:copy.deepcopy(completion)):
                    checked=shared.reconcile_attempt(1)
                    self.assertIsNone(checked['trace_sha256'])
                    self.assertEqual(checked['trace_status'],'MISSING')
                    self.assertTrue(checked['constructor_no_trace_review']['evidence_qualified'])
                    self.assertTrue(checked['constructor_recovery_eligible'])
                    self.assertFalse(checked['qualified'])
                    self.assertFalse(checked['advance_allowed'])
                    self.assertEqual(checked['core_exit_status'],'FAIL')
                    self.assertFalse(checked['resource_closeout_pass'])
                    self.assertFalse(checked['milestone_stop_required'])
                    self.assertEqual(before,{p.name:h.sha(p) for p in attempt.iterdir()})
                    frozen['recovery_reason']=dict(kind='reviewed_engineering_fix',constructor_fresh_recovery_ordinal=1)
                    (attempt/'preflight.json').write_text(json.dumps(frozen),encoding='utf-8')
                    consumed=shared.reconcile_attempt(1)
                    self.assertFalse(consumed['constructor_recovery_eligible'])
                    self.assertTrue(consumed['constructor_no_trace_review']['constructor_fresh_recovery_consumed'])
                    self.assertFalse(consumed['milestone_stop_required'])
                    self.assertEqual(consumed['core_exit_status'],'FAIL')
                    shared.configure_identifiable_translation()
                    shared.OUTPUT=Path(directory)
                    with self.assertRaises(FileNotFoundError):shared.reconcile_attempt(1)
                self.assertFalse((attempt/'probe_trace.jsonl').exists())
                self.assertFalse((attempt/'probe_result.json').exists())
        finally:
            for k,v in saved.items():setattr(shared,k,v)

    def test_constructor_missing_trace_needs_raw_startup_and_no_physical_or_owned_remainder(self):
        with tempfile.TemporaryDirectory(prefix='cr12_constructor_gate_cpu_') as directory:
            attempt=Path(directory)/'attempt_01'
            result,outer,frozen,startup,_=constructor_records(attempt)
            outer.update(forced_termination_any=False,force_requested_any=False,force_record_complete=True)
            self.assertTrue(shared._planar_constructor_no_trace_review(result,outer,frozen,attempt)['evidence_qualified'])
            for name,change in {
                'actual_runtime':lambda r,o:r.update(runtime={'physics':{'completed':1}}),
                'physics_count':lambda r,o:o.update(total_physics=1),
                'target_attempt':lambda r,o:r.update(target_attempts=1),
                'ready_return':lambda r,o:o.update(app_ready_event={'stage':'app_ready'}),
                'owned_remainder':lambda r,o:o.update(all_owned_processes_exited=False,remaining_owned_pids=[77]),
                'active_exit':lambda r,o:o['owned_process_exit_records'][0].update(actual_exit_code=259),
                'forced':lambda r,o:o.update(forced_termination_any=True),
                'force_missing':lambda r,o:o.update(force_record_complete=False),
                'wrong_target_identity':lambda r,o:o.update(target_pid=78),
            }.items():
                with self.subTest(name=name):
                    r,o=copy.deepcopy(result),copy.deepcopy(outer)
                    change(r,o)
                    self.assertFalse(shared._planar_constructor_no_trace_review(r,o,frozen,attempt)['constructor_recovery_eligible'])
            for mode in ('returned','missing'):
                with self.subTest(startup=mode):
                    path=attempt/'startup_diagnostics.jsonl'
                    if mode=='returned':
                        path.write_text(''.join(json.dumps(v)+'\n' for v in startup+[
                            dict(sequence=2,event='milestone',stage='constructor_return',pid=77)]),encoding='utf-8')
                    else:path.unlink()
                    checked=shared._planar_constructor_no_trace_review(result,outer,frozen,attempt)
                    self.assertFalse(checked['constructor_recovery_eligible'])
            self.assertFalse((attempt/'probe_trace.jsonl').exists())

    def test_handoff_replay_preserves_native_c_layout_and_rejects_numeric_tamper(self):
        sample, kwargs, controller = handoff_ports.fixture()
        native = dict(sample, jacobian=np.array(sample['jacobian'], order='C', copy=True))
        decoded = dict(sample, jacobian=np.array(sample['jacobian'], order='F', copy=True))
        self.assertTrue(native['jacobian'].flags.c_contiguous)
        self.assertTrue(decoded['jacobian'].flags.f_contiguous)
        self.assertFalse(decoded['jacobian'].flags.c_contiguous)
        before = h.handoff.digest(dict(sample=decoded, controller=kwargs['controller']))
        expected = h.handoff.export_readonly_handoff(native, **kwargs)
        copied = h._native_preview_sample(decoded)
        self.assertTrue(copied['jacobian'].flags.c_contiguous)
        self.assertFalse(np.shares_memory(copied['jacobian'], decoded['jacobian']))
        np.testing.assert_array_equal(copied['jacobian'], decoded['jacobian'])
        actual = h.handoff.export_readonly_handoff(copied, **kwargs)
        self.assertTrue(h.exact(actual, expected))
        self.assertEqual(actual['snapshot']['snapshot_sha256'], expected['snapshot']['snapshot_sha256'])
        self.assertEqual(before, h.handoff.digest(dict(sample=decoded, controller=kwargs['controller'])))
        self.assertTrue(decoded['jacobian'].flags.f_contiguous)
        self.assertEqual(controller.generation, 0)
        changed = copy.deepcopy(decoded)
        changed['jacobian'][0, 0] += .01
        rejected = h.handoff.export_readonly_handoff(h._native_preview_sample(changed), **kwargs)
        self.assertFalse(h.exact(rejected, expected))
        self.assertNotEqual(rejected['snapshot']['snapshot_sha256'], expected['snapshot']['snapshot_sha256'])
        self.assertEqual(rejected['preview']['status'], 'ARM_PREVIEW_REJECTED')

    def test_actual_contact_failure_is_independent_physical_proof_even_at_first_source(self):
        for mode,prefix in (('contact_first',0),('contact',1)):
            with self.subTest(mode=mode):
                attempt,result,outer,fixture=actual_records(self,mode=mode)
                reviewed=h.raw_checks(result,attempt,shared=shared)
                self.assertEqual(reviewed['errors'],[],reviewed)
                self.assertEqual(reviewed['source_samples'],prefix)
                self.assertTrue(reviewed['physical_decision_obtained'])
                self.assertFalse(reviewed['complete'])
                self.assertTrue(any(f['gate']=='original_forbidden_pair_contact'
                    for f in reviewed['first_physical_failure']['failures']))
                decoded=h.hydrate(result,attempt)
                rows=decoded['raw_rows']; identity=h.previous._identity(decoded['entry'],rows)
                samples,_=h.previous._samples(rows,identity)
                decision=h._events(rows,'mounted_drive_evidence_sample')[-1]
                truncated=[r for r in rows if not (r.get('event')=='mounted_native_getter'
                    and r.get('scope')=='contact:agv' and r.get('api')=='get_contact_force_matrix'
                    and r.get('before_clock')==list(samples[-1]['clock']))]
                failures,errors=h._partial_contact_failures(decoded['entry'],truncated,samples[-1],decision)
                self.assertEqual(failures,[])
                self.assertTrue(errors)

    def test_target_event_index_matches_legacy_scan_and_rejects_same_packet_tamper(self):
        attempt,result,outer,fixture=actual_records(self,mode='unadmitted')
        decoded=h.hydrate(result,attempt)
        rows=decoded['raw_rows']; entry_value=decoded['entry']
        identity=h.previous._identity(entry_value,rows)
        decisions=h._events(rows,'mounted_drive_evidence_sample')
        index={}
        for row in rows: index.setdefault(row.get('event'),[]).append(row)
        scanned=h.drive._target_checks(entry_value,rows,decisions,identity,
            candidate_contract=c,prefix=True)
        indexed=h.drive._target_checks(entry_value,rows,decisions,identity,
            candidate_contract=c,prefix=True,event_index=index)
        self.assertEqual(scanned,indexed)
        packet=next(row for row in index['mounted_native_getter']
            if row['scope']=='articulation' and row['api']=='get_dof_position_targets')
        packet['packet']['values'][0][0] += .01
        for kwargs in ({},{'event_index':index}):
            with self.subTest(indexed=bool(kwargs)):
                with self.assertRaises(ValueError):
                    h.drive._target_checks(entry_value,rows,decisions,identity,
                        candidate_contract=c,prefix=True,**kwargs)

    def test_owned_remainder_prevents_large_raw_review(self):
        with tempfile.TemporaryDirectory(prefix='cr12_planar_closeout_cpu_') as directory:
            attempt=Path(directory)
            records=[dict(pid=77,creation_filetime=123456,actual_exit_code=259)]
            result=dict(case_id=c.CASE,candidate=c.CANDIDATE,elapsed_seconds=57.5,
                all_owned_processes_exited=False,remaining_owned_pids=[77],process_created=True,
                owned_process_exit_records=copy.deepcopy(records),forced_termination_any=True,
                force_events=[],supervisor_errors=[])
            with patch.object(shared,'append_ledger') as ledger, patch.object(shared,'completion_checks',
                    side_effect=AssertionError('heavy raw while live')), patch.object(shared,'validate_hashes',
                    side_effect=AssertionError('large hash while live')), patch.object(shared.owned,'read_entry_result',
                    side_effect=AssertionError('entry read while live')):
                code=shared.compact_remainder_closeout(attempt,1,dict(candidate=c.CANDIDATE,limits=c.LIMITS),
                    result,elapsed_prior=0.,ledger_common=dict(attempt_index=1))
            self.assertEqual(code,1)
            self.assertEqual(result['owned_process_exit_records'],records)
            self.assertEqual(result['postprocess_status'],'NOT_RUN_OWNED_REMAINDER')
            self.assertEqual(result['postprocess_s'],0.)
            self.assertTrue(result['milestone_stop_required'])
            self.assertFalse(result['advance_allowed'])
            self.assertEqual(result['remaining_app_slots'],2)
            self.assertEqual(ledger.call_args.args[0]['supervisor_exit_code'],1)

    def test_full_native_packet_replay_and_exact_903_target_chain(self):
        attempt, result, outer, fixture = actual_records(self)
        reviewed = h.raw_checks(result, attempt, shared=shared)
        self.assertTrue(reviewed['complete'], reviewed)
        self.assertEqual(reviewed['counts']['consumed_targets'],903)
        self.assertEqual(reviewed['counts']['measurement_rows_complete'],1023)
        self.assertEqual(reviewed['counts']['source_valid_samples'],1025)
        self.assertEqual(reviewed['parking']['count'],121)
        self.assertTrue(reviewed['readonly_handoff']['exported'])
        self.assertEqual(reviewed['layers']['FIXED_LINEAR_VELOCITY_WITNESS'],'PASS')
        self.assertEqual(reviewed['layers']['FIXED_ANGULAR_VELOCITY_WITNESS'],'PASS')
        self.assertFalse(reviewed['actual_arm_enable'])
        self.assertLess(len(json.dumps(reviewed)),1048576)
        decoded = h.hydrate(result,attempt)
        rows = decoded['raw_rows']
        admission = h._one(rows,'task_station_planar_admission')['evidence']
        plan = c.compile_trajectory(admission['baseline'])
        decisions = h._events(rows,'mounted_drive_evidence_sample')
        before = h._events(rows,'task_station_planar_target_before')[-1]
        original = before['submitted_input']['target'][0][0]
        before['submitted_input']['target'][0][0] += .001
        with self.assertRaises(ValueError):
            h._submission_checks(rows,plan,2,decisions)
        before['submitted_input']['target'][0][0] = original
        before['expected_consumption_clock'][0] += 1
        with self.assertRaises(ValueError):
            h._submission_checks(rows,plan,2,decisions)
        with fixture.raw_path.open('r+b') as stream:
            stream.seek(32); old = stream.read(1); stream.seek(32)
            stream.write(b'X' if old != b'X' else b'Y')
        self.assertFalse(h.raw_checks(result,attempt,shared=shared)['compact_seal_verified'])

    def test_row903_parking_failure_keeps_motion_and_forbids_retry(self):
        attempt, result, outer, fixture = actual_records(self,mode='parking')
        reviewed = h.raw_checks(result,attempt,shared=shared)
        self.assertFalse(reviewed['complete'])
        self.assertEqual(reviewed['errors'],[],reviewed)
        self.assertTrue(reviewed['valid_failure_prefix'])
        self.assertTrue(reviewed['physical_decision_obtained'])
        self.assertEqual(reviewed['planar_motion_status'],'PASS')
        self.assertEqual(reviewed['layers']['BASE_AT_TASK_STATION'],'PASS')
        self.assertEqual(reviewed['parking']['count'],0)
        self.assertEqual(reviewed['parking']['attempted_count'],1)
        self.assertEqual(reviewed['counts']['consumed_targets'],903)
        self.assertEqual(reviewed['counts']['measurement_rows_complete'],903)
        self.assertEqual(reviewed['first_physical_failure']['row'],903)
        self.assertFalse(reviewed['readonly_handoff']['exported'])
        projected = h.outcome(result,dict(outer,transfer_validation=reviewed,advance_allowed=False,
            all_owned_processes_exited=True,remaining_owned_pids=[]))
        self.assertTrue(projected['milestone_stop_required'])
        self.assertFalse(projected['engineering_recovery_eligible'])
        self.assertEqual(projected['stage_results']['BASE_AT_TASK_STATION'],'PASS')

    def test_partial_original_guard_and_unadmitted_prefix_are_real_physical_stops(self):
        for mode in ('source','unadmitted','start_domain'):
            with self.subTest(mode=mode):
                attempt,result,outer,fixture = actual_records(self,mode=mode)
                reviewed=h.raw_checks(result,attempt,shared=shared)
                self.assertEqual(reviewed['errors'],[],reviewed)
                self.assertFalse(reviewed['complete'])
                self.assertTrue(reviewed['valid_failure_prefix'])
                self.assertTrue(reviewed['physical_decision_obtained'])
                self.assertEqual(reviewed['observed_target_attempts'],0)
                if mode=='source':
                    self.assertEqual(reviewed['last_good_clock'][0],1)
                    self.assertEqual(reviewed['last_observed_clock'][0],2)
                    self.assertTrue(any(f['gate']=='original_base_motion' for f in
                        reviewed['first_physical_failure']['failures']))

    def test_explicit_budget_and_previous_profile_defaults(self):
        keys=('RECOVERY_MODE','NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE',
            'MOUNTED_MODE','OUTPUT','CANDIDATE','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES')
        saved={k:getattr(shared,k) for k in keys}
        try:
            self.assertIs(entry.configure(),shared)
            self.assertIs(shared.transfer_helpers(),h)
            self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(3,2700))
            self.assertEqual((shared.LIMITS['protocol_callbacks'],shared.LIMITS['measurement_intervals'],
                shared.LIMITS['target_calls'],shared.LIMITS['total_physics']),(1027,1023,903,1031))
            self.assertEqual((shared.LIMITS['playing_updates'],shared.LIMITS['playing_s']),(2400,360))
            shared.configure_identifiable_translation()
            self.assertEqual((shared.LIMITS['target_calls'],shared.LIMITS['total_physics']),(83,99))
            self.assertIs(shared.transfer_helpers(),h.previous)
        finally:
            for k,v in saved.items(): setattr(shared,k,v)

    def test_resource_and_physical_layers_never_authorize_arm_or_retry(self):
        private=dict(candidate=c.CANDIDATE,source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',
            source_exit_cleanup=private_cleanup())
        self.assertTrue(h.closeout.source_cleanup_returned(private))
        self.assertFalse(h.closeout.source_cleanup_returned(dict(private,candidate='unknown')))
        raw=dict(physical_decision_obtained=True,planar_motion_status='PASS',
            parking_qualification=False,layers={'BASE_AT_TASK_STATION':'PASS','FIXED_WINDOW_PARK':'NOT_ESTABLISHED'})
        outer=dict(advance_allowed=False,all_owned_processes_exited=True,remaining_owned_pids=[],transfer_validation=raw)
        result=h.outcome({},outer)
        self.assertTrue(result['milestone_stop_required'])
        self.assertFalse(result['engineering_recovery_eligible'])
        self.assertFalse(result['parking_qualification'])
        self.assertFalse(result['actual_arm_enable'])
        self.assertEqual(result['camera_requests'],0)
        broken=dict(runtime=dict(first_failure=dict(type='KeyError',category='UNCLASSIFIED_EXCEPTION')))
        clean=dict(outer,transfer_validation={})
        self.assertTrue(h.outcome(broken,clean)['engineering_recovery_eligible'])
        remaining=dict(clean,all_owned_processes_exited=False,remaining_owned_pids=[1])
        self.assertFalse(h.outcome(broken,remaining)['engineering_recovery_eligible'])
        self.assertTrue(h.outcome(broken,remaining)['milestone_stop_required'])
        self.assertFalse(any(name in sys.modules for name in ('torch','omni.kit','isaacsim')))


if __name__=='__main__':
    unittest.main()

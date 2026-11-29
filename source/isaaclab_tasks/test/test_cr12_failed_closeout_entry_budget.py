"""Real supervisor/entry/marker contracts; synthetic monotonic and device IO only."""
import copy,json,sys,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_failed_closeout_fixture import (administrative_packet,FormalHandoffFixture,
    configure_fixture,cleanup_through_original_entry,ARTIFACT_ROOT)
from test_cr12_failed_closeout_runtime import VirtualClock
import supervise_cr12_carrier_poisson_reference as supervision
import run_cr12_carrier_transfer as entry
import _cr12_compact_closeout_io as compact
import _cr12_failure_closeout_contract as contract
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_multi_robot_supervision import expected_closeout_administrative_budget
from _cr12_multi_robot_handoff_review import HandoffReviewSink


class EntryBudgetTests(unittest.TestCase):
    def fixture(self):
        f=FormalHandoffFixture();self.addCleanup(f.close)
        clock=VirtualClock();configure_fixture(f,clock)
        return f,clock

    def test_actual_supervisor_package_entry_and_nonrenewing_deadlines(self):
        frozen,packet=administrative_packet(started=0.,issued=100.,prior=50.)
        env,overrides,removed=supervision.build_child_environment(frozen,inherited={},
            attempt=Path(packet['attempt_path']),administrative_budget=packet)
        f,clock=self.fixture();r=f.runtime
        rec=SimpleNamespace(result={});resources={}
        fake_time=SimpleNamespace(monotonic=clock,get_clock_info=time.get_clock_info)
        with patch.object(entry,'time',fake_time):
            entry.configure_failed_closeout_from_entry(r,frozen,rec,resources,environ=env)
            self.assertEqual(entry.read_failed_closeout_entry_budget(frozen,environ=env,
                values=['--closeout-contract','failed_closeout_v1']),packet)
            with self.assertRaises(ValueError):entry.read_failed_closeout_entry_budget(frozen,environ=env,values=[])
        r.set_closeout_play_deadline(154.)
        r.fail(ReferenceFailure('SYNTHETIC_FIRST','failure at shared origin'),where='entry_budget_test')
        original=copy.deepcopy(r.failed_closeout_deadlines)
        self.assertEqual(original['soft_terms_s'],dict(closing=155.,owned=12990.,cumulative=12940.,PLAY=154.))
        self.assertEqual(original['soft_deadline_s'],154.)
        clock.advance(20.)
        r._refresh_failure_deadlines();self.assertEqual(r.failed_closeout_deadlines,original)
        earlier=copy.deepcopy(r._failed_closeout_budget);earlier['earlier_closing_started_s']=90.
        r.configure_failed_closeout(earlier)
        self.assertEqual(r.failed_closeout_deadlines['soft_deadline_s'],145.)
        later=copy.deepcopy(earlier);later['earlier_closing_started_s']=99.
        r.configure_failed_closeout(later)
        self.assertEqual(r.failed_closeout_deadlines['soft_deadline_s'],145.)
        with self.assertRaises(ValueError):r.set_closeout_play_deadline(160.)
        invalid=copy.deepcopy(earlier);invalid['owned_hard_deadline_s']-=10.
        with self.assertRaises(ValueError):contract.validate_administrative_budget(invalid)
        invalid=copy.deepcopy(earlier);invalid['clock_domain']='SYNTHETIC_OTHER_DOMAIN'
        with self.assertRaises(ValueError):contract.validate_administrative_budget(invalid)
        invalid_env=dict(env);invalid_packet=dict(packet,attempt_path=str(Path(packet['attempt_path']).parent/'attempt_02'))
        invalid_env['CR12_FAILED_CLOSEOUT_BUDGET_JSON']=json.dumps(invalid_packet)
        with patch.object(entry,'time',fake_time):
            with self.assertRaises(ValueError):entry.read_failed_closeout_entry_budget(frozen,environ=invalid_env)
        old=copy.deepcopy(frozen);old.pop('closeout_contract')
        old_env,_,old_removed=supervision.build_child_environment(old,inherited=env,attempt=Path(packet['attempt_path']))
        self.assertNotIn('CR12_FAILED_CLOSEOUT_BUDGET_JSON',old_env)
        self.assertIn('CR12_FAILED_CLOSEOUT_BUDGET_JSON',old_removed)
        with self.subTest(case='ACTUAL_COMMAND_ENTRY_OUTER_BINDING_AND_REVIEW_DRIFT'):
            directory=Path(tempfile.mkdtemp(prefix='synthetic_admin_binding_',dir=ARTIFACT_ROOT))
            # These are small synthetic file-port records under CPU artifacts,
            # not the real group's attempt directory and no App reservation.
            attempt=directory/'attempt_01';attempt.mkdir()
            copied=copy.deepcopy(packet)
            copied.update(run_group=str(directory),attempt_path=str(attempt))
            def save(name,value):(attempt/name).write_text(json.dumps(value),encoding='utf-8')
            small=dict(candidate=copied['candidate'],closeout_contract=contract.CONTRACT,failed_closeout_administrative_budget=copied,
                failed_closeout_play_hard_deadline_s=154.)
            save('preflight.json',dict(candidate=copied['candidate'],closeout_contract=contract.CONTRACT))
            save('command.json',small);save('supervisor_result.json',small)
            expected,source_binding=expected_closeout_administrative_budget(small,attempt)
            save('supervisor_result.json',dict(small,offline_postprocess='SYNTHETIC_ADDED_LATER'))
            self.assertEqual(expected_closeout_administrative_budget(small,attempt),(expected,source_binding))
            for name in ('command.json','supervisor_result.json'):
                bad=copy.deepcopy(small);bad['failed_closeout_administrative_budget']['owned_hard_deadline_s']+=1.
                save(name,bad)
                with self.assertRaises(ValueError):expected_closeout_administrative_budget(small,attempt)
                save(name,small)
            effective=copy.deepcopy(copied);effective['play_hard_deadline_s']=154.
            deadlines=contract.failure_deadlines(effective,100.)
            def review_deadlines(value):
                sink=HandoffReviewSink(required=True,closeout_contract=contract.CONTRACT,
                    expected_administrative_budget=expected)
                sink.consume(dict(event='failure',failure={'failure_at_s':100.}),{'journal_sequence':1})
                sink.consume(dict(event='m2_failed_closeout_begin',closeout_contract=contract.CONTRACT,
                    deadlines=value),{'journal_sequence':2})
                return sink
            accepted=review_deadlines(deadlines);self.assertEqual(accepted.errors,[])
            shifted=copy.deepcopy(deadlines)
            for key in ('owned','cumulative'):
                shifted['hard_deadlines_s'][key]+=100.;shifted['soft_terms_s'][key]+=100.
            rejected=review_deadlines(shifted);self.assertTrue(rejected.errors)
        self.evidence=dict(scope='ACTUAL_BUILDER_ENV_ENTRY_CORE_SYNTHETIC_SHARED_MONOTONIC',
            original=original,tightened=r.failed_closeout_deadlines,
            raw_hard_reserves_subtracted_once=True,entry_recorded=rec.result,
            no_supervisor_or_real_attempt_created=True,actual_expected_binding=source_binding,
            self_consistent_but_shifted_raw_deadlines_rejected=rejected.errors,
            synthetic_small_record_directory=str(directory))

    def test_actual_compact_marker_preserves_source_origin_despite_delivery_latency(self):
        output=Path(tempfile.mkdtemp(prefix='marker_',dir=ARTIFACT_ROOT))
        recorder=compact.CompactRecorder(output,'SYNTHETIC_CPU_ONLY')
        recorder.result['failed_closeout_administrative_budget']={'supervisor_started_s':90.}
        clock=VirtualClock(105.)
        fake_time=SimpleNamespace(monotonic=clock,time=time.time)
        with patch.object(compact,'time',fake_time):
            recorder.note_stop_intent('synthetic failure',failure_at_source_s=100.,closeout_contract=contract.CONTRACT)
            first=copy.deepcopy(recorder.result['failed_closeout_stop_intent'])
            clock.advance(6.)
            recorder.note_stop_intent('later',failure_at_source_s=109.,closeout_contract=contract.CONTRACT)
            self.assertEqual(recorder.result['failed_closeout_stop_intent'],first)
            recorder.note_stop_intent('earlier known',failure_at_source_s=98.,closeout_contract=contract.CONTRACT)
            self.assertEqual(recorder.result['first_stop_request_monotonic_seconds'],98.)
        item=dict(stage='execution_stop_requested',monotonic_seconds=100.,closeout_contract=contract.CONTRACT,
            failure_at_source_s=100.,marker_at_s=105.)
        observed=supervision.execution_stop_stamp(item,112.,90.,closeout_contract=contract.CONTRACT)
        self.assertEqual(observed,100.)
        budget=supervision.RecoveryStageBudget(90.,13000.,role_bounds={'owned_tree_s':13000,'closing_s':60,'constructor_s':600})
        budget.observe('closing_begin',observed)
        budget.observe('closing_begin',110.)
        self.assertEqual(budget.closing,100.)
        budget.observe('closing_begin',98.)
        self.assertEqual(budget.closing,98.)
        self.assertIn((158.,153.,'closing'),budget.deadlines())
        with self.assertRaises(RuntimeError):supervision.execution_stop_stamp(dict(item,marker_at_s=99.),112.,90.,closeout_contract=contract.CONTRACT)
        with self.assertRaises(RuntimeError):supervision.execution_stop_stamp(item,112.,90.)
        with self.subTest(case='NORMAL_STOP_THEN_LATE_FIRST_FAILURE_MARKER'):
            late_dir=Path(tempfile.mkdtemp(prefix='normal_then_failure_marker_',dir=ARTIFACT_ROOT))
            late=compact.CompactRecorder(late_dir,'SYNTHETIC_CPU_ONLY')
            late.result['failed_closeout_administrative_budget']={'supervisor_started_s':90.}
            late_clock=VirtualClock(100.)
            with patch.object(compact,'time',SimpleNamespace(monotonic=late_clock,time=time.time)):
                late.note_stop_intent('normal completion',closeout_contract=contract.CONTRACT)
                late_clock.advance(10.)
                late.note_stop_intent('first later failure',failure_at_source_s=105.,closeout_contract=contract.CONTRACT)
            promoted=late.result['failed_closeout_stop_intent']
            self.assertEqual(late.result['first_stop_request_monotonic_seconds'],100.)
            self.assertEqual(promoted['failure_at_source_s'],105.)
            self.assertEqual(promoted['marker_at_s'],110.)
            self.assertEqual(promoted['closing_origin_s'],100.)
        self.evidence=dict(scope='ACTUAL_COMPACT_STOP_MARKER_SUPERVISOR_STAGE_BUDGET',first=first,
            source_to_marker_s=5.,source_to_supervisor_receive_s=12.,
            original_failure_time_preserved=True,earlier_only_closing=budget.closing,
            synthetic_clock=True,output=str(output),normal_to_failure_promoted=promoted)

    def test_original_close_entry_unknown_stopped_skips_camera_without_spending_attempt(self):
        f,clock=self.fixture();r=f.runtime
        r.fail(ReferenceFailure('SYNTHETIC_FIRST','no STOPPED event'),where='cleanup_test')
        calls=[];r.camera_team.release=lambda:calls.append('camera_release')
        missing=cleanup_through_original_entry(f,clock,observe_stopped=False)
        self.assertNotIn('app.update',missing['calls'])
        self.assertEqual(missing['calls'].count('timeline.stop'),1)
        self.assertFalse(r.camera_release_attempted);self.assertEqual(calls,[])
        self.assertEqual(r.camera_release_result['status'],'NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE')
        # Independent control starts with a denied cleanup and then invokes
        # the actual close entry once; there is no second timeline.stop retry.
        f2,clock2=self.fixture();r2=f2.runtime
        r2.fail(ReferenceFailure('SYNTHETIC_FIRST','later original main context'),where='cleanup_control')
        r2.camera_team.release=lambda:calls.append('camera_release')
        r2.close_camera();self.assertFalse(r2.camera_release_attempted)
        qualified=cleanup_through_original_entry(f2,clock2,observe_stopped=True)
        self.assertTrue(r2.camera_release_attempted);self.assertEqual(calls,['camera_release'])
        context=qualified['resources']['main_cleanup_context']
        r2.close_camera(cleanup_context=context);self.assertEqual(calls,['camera_release'])
        self.assertNotIn('app.update',qualified['calls'])
        self.evidence=dict(scope='ACTUAL_ORIGINAL_CLOSE_ENTRY_SYNTHETIC_TIMELINE_STOPPED_APP_DEVICES',
            first_calls=missing['calls'],second_calls=qualified['calls'],
            skipped_attempt_not_spent=True,actual_camera_calls=1,context=context,
            no_native_dispatch_global_join_claim=True)


if __name__=='__main__':unittest.main(verbosity=2)

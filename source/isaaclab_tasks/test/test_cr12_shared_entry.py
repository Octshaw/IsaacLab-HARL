"""Shared profile, original owned entry and interval-event wiring; no App."""
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
import _cr12_shared_eval_profile as profile
import _cr12_shared_eval_supervision as review
import _cr12_multi_robot_profile as old
import _cr12_two_task_run_group as groups
import supervise_cr12_shared_evaluation as supervisor
import run_cr12_shared_evaluation as entry
from _cr12_multi_robot_runtime import MultiRobotRuntime,Slot
from _cr12_compact_evidence import TrackedDurableJournal

ROOT=Path(__file__).resolve().parents[3]

class SharedEntryTests(unittest.TestCase):
    def test_standalone_cpu_record_preserves_merged_failure_semantics(self):
        record=dict(status='PASS',tests=1,failures=[],source_sha256_before={'a':'v'},
            source_sha256_after={'a':'v','b':'w'},source_hashes_unchanged=True)
        self.assertEqual(review.cpu_source_map(record),{'a':'v','b':'w'})
        for changes in (dict(status='FAIL'),dict(failures=['failure']),dict(errors=['error']),
                        dict(source_hashes_unchanged=False),dict(apps_created=1)):
            with self.subTest(changes=changes),self.assertRaises(Exception):
                review.cpu_source_map(dict(record,**changes))

    def test_explicit_profile_and_owned_registration_preserve_partition(self):
        original=copy.deepcopy(old.profile_manifest())
        configured=supervisor.configure(profile.OUTPUT)
        self.addCleanup(configured.configure_multi_robot_baseline)
        self.assertEqual(configured.CANDIDATE,profile.CANDIDATE)
        self.assertIs(configured.transfer_helpers(),review)
        self.assertEqual((configured.app_limit(),configured.cumulative_tree_limit()),(2,23000))
        self.assertEqual(profile.LIMITS['owned_tree_s'],11500)
        self.assertEqual(profile.LIMITS['playing_s'],11000)
        self.assertEqual(profile.LIMITS['source_robot_rows'],25400)
        self.assertEqual(profile.REQUEST_LIMITS,(2,3))
        self.assertEqual(profile.JOINT_LIMITS,(10999,11673))
        self.assertEqual(profile.CARRIER_LIMITS,(5887,7157))
        self.assertEqual(profile.LIMITS['carrier_targets'],8737)
        self.assertEqual(profile.TASK_EXECUTION_SECONDS,(4500.,)*3)
        self.assertEqual(profile.profile_manifest()['scenario'],profile.load_scenario().identity())
        self.assertEqual(profile.EVALUATION_HORIZON_S,12696*profile.H)
        self.assertEqual(review.interval_contract()['callback_limit'],12700)
        self.assertEqual(old.profile_manifest(),original)
        with self.assertRaises(ValueError):groups.validate_multi_robot_output(profile.OUTPUT)
        with self.assertRaises(ValueError):groups.validate_shared_output(old.OUTPUT)
        self.assertIs(entry.contract,profile)

    def test_actual_runtime_constructor_and_scope_clock_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            rows=[]; journal=TrackedDurableJournal(Path(folder)/'synthetic.jsonl',identity={'scope':'SYNTHETIC_CPU'})
            self.addCleanup(journal.close)
            identity=dict(stage='SYNTHETIC_STAGE',scene='/World/physicsScene',generation=1)
            def write(row):rows.append(copy.deepcopy(row));return journal.write(row,return_prefix=True)
            r=MultiRobotRuntime(execution_case=profile.CASE,run_role=profile.CASE,output_dir=folder,
                candidate_contract=profile,evidence_prefix=journal.snapshot_prefix,stop_intent=lambda *a,**kw:None,
                lifecycle_mark=lambda *a,**kw:None,journal=write,request_stop=lambda *a:None,identity=identity,
                native_error_check=lambda:None,view_ready=lambda *a:{},identity_check=lambda:dict(identity,playing=True),
                endpoint_state_check=lambda **kw:{},expected_phase='OUTSIDE_STEP')
            self.assertIs(r.profile,profile);self.assertEqual(r._physics_limits()['total_physics'],12704)
            self.assertEqual([r._request_limit(i) for i in (0,1)],[2,3])
            self.assertEqual([r._carrier_limit(i) for i in (0,1)],[5887,7157])
            slot=r.slots[1];slot.binding=SimpleNamespace(task_id=0,claim_token=9,capture_id='new-capture',episode_generation=0)
            slot.sample=dict(clock=[100,100*profile.H]);slot.source_ref=dict(event='SYNTHETIC_SOURCE',journal_sequence=3)
            r.current_boundary_handoff.outer=10;r._now=lambda:10.
            r._scope(slot,'capture',True)
            slot.sample=dict(clock=[130,130*profile.H]);slot.source_ref=dict(event='SYNTHETIC_SOURCE',journal_sequence=8)
            r.current_boundary_handoff.outer=43;r._now=lambda:12.7
            r._scope(slot,'capture',False)
            events=[x for x in rows if x.get('event','').startswith('m2_local_scope_')]
            self.assertEqual(len(events),2)
            a,b=events
            self.assertEqual(b['source_step']-a['source_step'],30)
            self.assertEqual(b['outer_counter']-a['outer_counter'],33)
            self.assertAlmostEqual(b['monotonic_s']-a['monotonic_s'],2.7)
            self.assertEqual(a['scope_generation'],b['scope_generation'])
            self.assertEqual((b['task_id'],b['claim_token'],b['capture_id']),(0,9,'new-capture'))
            self.assertEqual(b['source_reference']['journal_sequence'],8)
            self.evidence=dict(scope='SYNTHETIC_CLOCK_INPUT_REAL_RUNTIME_EVENT_PORT',ticks=30,outer=33,wall_s=2.7,
                apps_created=0,native_operations=0)

    def test_failure_classification_keeps_real_failures_and_allows_ordinary_repair(self):
        outer=dict(all_owned_processes_exited=True,remaining_owned_pids=[],stage_names=['app_ready'],
                   transfer_validation={'physical_decision_obtained':True},advance_allowed=False)
        x=review.outcome(dict(runtime={'first_failure':dict(type='IndexError',category='M2_INTEGRATION_NOT_ESTABLISHED')}),outer)
        self.assertTrue(x['engineering_recovery_eligible']);self.assertFalse(x['milestone_stop_required'])
        x=review.outcome(dict(runtime={'first_failure':dict(type='ReferenceFailure',category='MOUNTED_GEOMETRY_FAILURE')}),outer)
        self.assertFalse(x['engineering_recovery_eligible']);self.assertTrue(x['milestone_stop_required'])
        x=review.outcome(dict(runtime=None),outer)
        self.assertEqual(x['physical_stop'],'STOP_UNCONFIRMED')

    def test_fresh_independent_import_has_no_native_or_namespace_preload(self):
        code="""import sys
sys.path.insert(0,'scripts/environments')
import _cr12_shared_eval_supervision
import _cr12_multi_robot_review
import _cr12_shared_evaluation
import run_cr12_shared_evaluation
import supervise_cr12_shared_evaluation
bad=[n for n in sys.modules if n.split('.')[0] in ('omni','pxr','carb','isaacsim','isaaclab')]
assert not bad,bad
print('FRESH_STANDALONE_IMPORT_PASS')
"""
        p=subprocess.run([sys.executable,'-X','utf8','-B','-c',code],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertIn('FRESH_STANDALONE_IMPORT_PASS',p.stdout)

if __name__=='__main__':unittest.main()

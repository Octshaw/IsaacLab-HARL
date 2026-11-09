"""Private policy entry predicates on CPU fixtures, plus explicit AST boundaries."""
import argparse
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
import run_cr12_policy_evaluation as entry
from _cr12_runtime_support import DriveCheckError
from _cr12_policy_path_preflight import PROFILE as PATH_PROFILE


def business_fixture():
    requests = [dict(task_id=t, robot_id=t//2, request={"acquired": True, "off_confirmed": True},
                     retired_after_receipt=True, artifact_saved=True, metadata_saved=True) for t in range(4)]
    host = SimpleNamespace(requests=requests, claims=[{} for _ in range(4)],
                           deliveries=[dict(outcome="completed", acquired=True) for _ in range(4)])
    history = dict(completion_count=[2, 2], coverage_after_transition=[True]*4,
                   updated_failed_pairs=[[False]*4 for _ in range(2)],
                   sidecar_critic_dimension=143, sidecar_audit_dimension=143,
                   terminated=True, truncated=False)
    return host, history


class EntryPredicateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.args = SimpleNamespace(integration_case=entry.PROFILE_NAME, policy_seed=entry.FORMAL_SEED,
                                    manual_check=False, output_dir=self.directory,
                                    policy_preflight=self.directory / "preflight.json")
        source = "scripts/environments/run_cr12_policy_evaluation.py"
        self.frozen = dict(profile=entry.profile_manifest(), cpu_checks_passed=True,
            path_preflight={"profile": PATH_PROFILE, "passed": True,
                            "status": "NOMINAL_PATH_PREFLIGHT_PASS", "physics_runtime_performed": False},
            direct_input_sha256={source: hashlib.sha256((ROOT/source).read_bytes()).hexdigest()})

    def validate(self):
        self.args.policy_preflight.write_text(json.dumps(self.frozen), encoding="utf-8")
        entry.validate_case(self.args)

    def test_passing_current_path_schema_and_fixed_seed_are_admitted(self):
        self.assertEqual(PATH_PROFILE, entry.PROFILE_NAME)
        self.validate()

    def test_old_all_passed_key_is_not_passing_current_path_evidence(self):
        self.frozen["path_preflight"].pop("passed")
        self.frozen["path_preflight"]["all_passed"] = True
        with self.assertRaises(ValueError):
            self.validate()

    def test_failed_cpu_or_path_or_fabricated_runtime_evidence_is_rejected(self):
        original = copy.deepcopy(self.frozen)
        for field, value in (("passed", False), ("status", "PASS"), ("physics_runtime_performed", True)):
            self.frozen = copy.deepcopy(original)
            self.frozen["path_preflight"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.validate()
        self.frozen = original
        self.frozen["cpu_checks_passed"] = False
        with self.assertRaises(ValueError):
            self.validate()

    def test_seed_and_profile_cannot_be_selected_from_results(self):
        for attribute, value in (("policy_seed", entry.FORMAL_SEED+1),
                                 ("integration_case", "dual_normal_staggered"), ("manual_check", True)):
            original = getattr(self.args, attribute)
            setattr(self.args, attribute, value)
            with self.subTest(attribute=attribute), self.assertRaises(ValueError):
                self.validate()
            setattr(self.args, attribute, original)

    def test_changed_direct_input_or_profile_is_rejected(self):
        key = next(iter(self.frozen["direct_input_sha256"]))
        actual = self.frozen["direct_input_sha256"][key]
        self.frozen["direct_input_sha256"][key] = "0"*64
        with self.assertRaises(ValueError):
            self.validate()
        self.frozen["direct_input_sha256"][key] = actual
        self.frozen["profile"]["max_host_transitions"] = 421
        with self.assertRaises(ValueError):
            self.validate()

    def test_full_old_terminal_fixture_passes(self):
        host, history = business_fixture()
        entry.verify_business(host, history, ())

    def test_reset_state_or_truncated_terminal_cannot_replace_old_results(self):
        for change in ({"completion_count": [0, 0]}, {"coverage_after_transition": [False]*4},
                       {"terminated": False, "truncated": True}, {"sidecar_audit_dimension": 145}):
            host, history = business_fixture()
            history.update(change)
            with self.subTest(change=change), self.assertRaises(DriveCheckError):
                entry.verify_business(host, history, ())

    def test_pending_ack_duplicate_task_or_missing_capture_rejected(self):
        host, history = business_fixture()
        with self.assertRaises(DriveCheckError):
            entry.verify_business(host, history, (object(),))
        host.requests[3]["task_id"] = 2
        with self.assertRaises(DriveCheckError):
            entry.verify_business(host, history, ())
        for field in ("acquired", "off_confirmed"):
            host, history = business_fixture()
            host.requests[0]["request"][field] = False
            with self.subTest(field=field), self.assertRaises(DriveCheckError):
                entry.verify_business(host, history, ())

    def test_retirement_attribution_and_artifact_failure_stay_distinct(self):
        host, history = business_fixture()
        host.requests[0]["retired_after_receipt"] = False
        with self.assertRaises(DriveCheckError) as caught:
            entry.verify_business(host, history, ())
        self.assertEqual(caught.exception.category, "policy_attribution")
        host, history = business_fixture()
        host.requests[0]["artifact_saved"] = False
        with self.assertRaises(DriveCheckError) as caught:
            entry.verify_business(host, history, ())
        self.assertEqual(caught.exception.category, "artifact_delivery")
        self.assertTrue(host.requests[0]["request"]["acquired"])

    def test_cause_chain_preserves_budget_vs_unsafe_deadline_abort(self):
        for category, expected in (("case_budget", "EXECUTION_BUDGET_ADMISSION_ABORT"),
                                   ("case_deadline", "UNSAFE_DEADLINE_ABORT"),
                                   ("geometry_guard", "POLICY_EXECUTION_ABORT")):
            cause = DriveCheckError(category, "CPU fixture")
            outer = RuntimeError("fence poison fixture")
            outer.__cause__ = cause
            self.assertEqual(entry.classify_failure(outer), expected)

    def test_preserve_failure_uses_no_step_reset_or_release(self):
        own_recorder = SimpleNamespace(result={}, save=mock.Mock())
        recorder = SimpleNamespace(result={}, secondary=mock.Mock())
        capture = SimpleNamespace(peek_retained_snapshot=lambda: {"snapshot": None, "raw_copy_present": False})
        c = SimpleNamespace(robot_id=0, capture=capture, runner=None, recorder=own_recorder)
        host = SimpleNamespace(requests=[], claims=[{"task_id": 0}], deliveries=[], contexts={0: c},
            adapter=SimpleNamespace(history=[]), policy_execution_snapshot=lambda: {"claim_committed": True})
        entry.preserve_failure(host, self.args, recorder)
        self.assertEqual(recorder.result["authority_claims"], [{"task_id": 0}])
        self.assertTrue(recorder.result["execution_at_failure"]["claim_committed"])
        own_recorder.save.assert_called_once()
        recorder.secondary.assert_not_called()


class EntrySourceBoundaryTests(unittest.TestCase):
    """AST checks only; these are not claims of executed native behavior."""
    def test_entry_has_no_training_returns_checkpoint_or_script_proposal_calls(self):
        tree = ast.parse(Path(entry.__file__).read_text(encoding="utf-8"))
        called = {node.func.id if isinstance(node.func, ast.Name) else node.func.attr
                  for node in ast.walk(tree) if isinstance(node, ast.Call)
                  and isinstance(node.func, (ast.Name, ast.Attribute))}
        self.assertFalse(called & {"finish_rollout", "compute_returns", "backward", "train", "next_proposals",
                                    "execute_full_learner_transaction_v1", "save_checkpoint", "load_checkpoint"})
        self.assertIn("collect_evaluation_transition", called)
        self.assertIn("capture_pending_terminal_artifacts", called)

    def test_entry_loop_stops_at_host_finished_and_reuses_owned_cleanup(self):
        tree = ast.parse(Path(entry.__file__).read_text(encoding="utf-8"))
        run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_policy")
        loops = [node for node in ast.walk(run) if isinstance(node, ast.While)]
        self.assertEqual(len(loops), 1)
        self.assertEqual(ast.unparse(loops[0].test), "not host.finished")
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        self.assertIn("capture_main", ast.unparse(function))
        self.assertIn("pre_app_validator=validate_case", ast.unparse(function))
        source = ast.unparse(run)
        self.assertLess(source.index("verify_final_capture_scene(c.scene"), source.index("release_capture_with_record(c.capture"))

    def test_host_reserve_and_old_video_hooks_remain(self):
        tree = ast.parse((ROOT/"scripts/environments/_cr12_lifecycle_host.py").read_text(encoding="utf-8"))
        host = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "CR12IntegrationHost")
        functions = {n.name: n for n in host.body if isinstance(n, ast.FunctionDef)}
        binding = ast.unparse(functions["bind_effective_assignment"])
        self.assertIn("required_ticks = 1800", binding)
        self.assertIn("required_ticks + DECIMATION", binding)
        self.assertLess(binding.index("bind_effective_assignments"), binding.index("required_ticks = 1800"))
        self.assertIn("_video_boundary", functions)
        advance = ast.unparse(functions["_advance_physics"])
        self.assertIn("self._video_boundary('before_render'", advance)
        self.assertIn("self._video_boundary('after_render'", advance)
        reset = ast.unparse(functions["reset"])
        self.assertIn("self.shared and getattr(self.args, 'record_handover_video', False)", reset)


if __name__ == "__main__":
    unittest.main()

"""Pure CPU policy supervisor admission/predicates; never start a process/App."""
from __future__ import annotations

import ast
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py"
spec = importlib.util.spec_from_file_location("_cr12_policy_supervisor_cpu_test", SCRIPT)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def frozen(root):
    entry = root / S.ENTRY
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("# CPU fixture, never executable\n", encoding="utf-8")
    return dict(cpu_checks_passed=True, path_preflight=dict(passed=True,
        status="NOMINAL_PATH_PREFLIGHT_PASS", physics_runtime_performed=False),
        profile=S.profile.profile_manifest(), direct_input_sha256={S.ENTRY: S.sha(entry)})


class PolicySupervisorTests(unittest.TestCase):
    def test_only_exact_audio_info_is_excluded_and_gpu_faults_survive(self):
        harmless = ("2026-10-09 13:20:00 [12,345ms] [Info] [carb.audio.notify] "
            "audio device notification DEVICE_REMOVED {device = 0x1a2B, direction = playback, context = 0Ab2}")
        texts = [harmless, harmless.replace("[Info]", "[Error]"),
            harmless.replace("[carb.audio.notify]", "[gpu.foundation]"),
            "2026-10-09 13:20:00 [12,345ms] [Error] [gpu.foundation] DEVICE_REMOVED DXGI_ERROR_DEVICE_REMOVED",
            harmless + " GPU device lost", "DEVICE_REMOVED"]
        rows = [dict(path="fixture.log", line=i+1, text=t) for i, t in enumerate(texts)]
        excluded, faults = S.split_native_faults(rows)
        self.assertEqual(excluded, [rows[0]])
        self.assertEqual(faults, rows[1:])

    def test_command_and_root_are_this_task_without_video_or_old_case(self):
        self.assertEqual(S.ROOT, ROOT)
        command = S.build_command()
        self.assertEqual(command[command.index("--integration-case")+1], S.profile.PROFILE_NAME)
        self.assertEqual(command[command.index("--policy-seed")+1], "20261009")
        self.assertEqual(command[command.index("--device")+1], "cuda:0")
        self.assertIn(S.ENTRY, command)
        self.assertIn("--enable_cameras", command)
        self.assertNotIn("--headless", command)
        self.assertNotIn("--record-handover-video", command)
        kit = next(s for s in command if s.startswith("--kit_args="))
        self.assertIn("--/app/window/scaleToMonitor=false", kit)
        self.assertIn("--/app/window/dpiScaleOverride=1.0", kit)
        self.assertIn((S.ATTEMPT / "private_config/user.config.json").as_posix(), kit)

    def test_audio_before_fault_cap_never_hides_later_gpu_fault(self):
        audio = ("2026-10-09 13:20:00 [12,345ms] [Info] [carb.audio.notify] "
            "audio device notification DEVICE_REMOVED {device = 0x1a2B, direction = playback, context = 0Ab2}")
        gpu = "2026-10-09 13:20:00 [12,345ms] [Error] [gpu.foundation] DXGI_ERROR_DEVICE_REMOVED"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.log"
            path.write_text("\n".join([audio]*25 + [gpu] + [audio]*5), encoding="utf-8")
            excluded, faults = S.scan_native_faults([path])
            self.assertEqual(excluded["count"], 30)
            self.assertEqual(len(excluded["examples"]), 20)
            self.assertEqual(len(faults), 1)
            self.assertEqual(faults[0]["line"], 26)
            self.assertEqual(faults[0]["text"], gpu)
            path.write_text("\n".join([gpu]*25 + [audio]*7), encoding="utf-8")
            excluded, faults = S.scan_native_faults([path])
            self.assertEqual(len(faults), 20)
            self.assertEqual(excluded["count"], 7)

    def test_frozen_cpu_path_profile_and_current_direct_bytes_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            good = frozen(root)
            with patch.object(S, "ROOT", root):
                S.check_frozen(good)
                for key, value in (("cpu_checks_passed", False), ("profile", {}), ("direct_input_sha256", {})):
                    broken = copy.deepcopy(good)
                    broken[key] = value
                    with self.subTest(field=key), self.assertRaises(ValueError):
                        S.check_frozen(broken)
                for key, value in (("passed", False), ("status", "FAIL"), ("physics_runtime_performed", True)):
                    broken = copy.deepcopy(good)
                    broken["path_preflight"][key] = value
                    with self.subTest(path_field=key), self.assertRaises(ValueError):
                        S.check_frozen(broken)
                broken = copy.deepcopy(good)
                broken["profile"]["seed"] = 12345
                with self.assertRaises(ValueError):
                    S.check_frozen(broken)
                (root / S.ENTRY).write_text("# changed\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "changed"):
                    S.check_frozen(good)

    def test_prepare_refuses_existing_attempt_without_source_config_or_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            output = root / "output"
            (output / "repro").mkdir(parents=True)
            attempt = output / "attempt_01"
            attempt.mkdir()
            (output / "repro/preflight.json").write_text(json.dumps(frozen(root)), encoding="utf-8")
            with patch.object(S, "ROOT", root), patch.object(S, "OUTPUT", output), patch.object(S, "ATTEMPT", attempt):
                with self.assertRaises(FileExistsError):
                    S.prepare_attempt()
            self.assertFalse((output / "app_budget_consumed.json").exists())
            self.assertFalse((attempt / "command.json").exists())

    def test_consumed_app_token_refuses_before_preflight_desktop_or_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp).resolve()
            (output / "app_budget_consumed.json").write_text("{}", encoding="utf-8")
            with patch.object(S, "OUTPUT", output), patch.object(S, "ATTEMPT", output / "attempt_01"):
                with self.assertRaises(FileExistsError):
                    S.supervise()
            self.assertFalse((output / "attempt_01/command.json").exists())

    def test_missing_and_malformed_completion_never_produces_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            attempt = Path(tmp)
            for entry in ({}, {"host_summary": {}}, {"host_summary": {}, "terminal_history": []},
                    {"host_summary": None, "terminal_history": [None]}):
                checks = S.completion_checks(entry, {"process_exit_pass": True}, attempt)
                self.assertFalse(all(v is True for v in checks.values()))
                self.assertFalse(checks["business"])
                self.assertFalse(checks["authority_terminal"])
            entry = dict(host_summary={}, terminal_history=[{}], requests=[], authority_deliveries=[],
                authority_claims=[], classification=S.PASS, case_work_pass=True, business_execution_pass=True,
                work_completed=True, failures=[], secondary_failures=[])
            checks = S.completion_checks(entry, {"process_exit_pass": True}, attempt)
            self.assertTrue(checks["business"])
            self.assertFalse(all(v is True for v in checks.values()))
            self.assertFalse(checks["authority_terminal"])

    def test_no_historical_supervisor_mutation_and_budget_is_exclusive(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                        self.assertNotEqual(target.value.id, "base", "New task must not mutate historical module")
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "supervise")
        calls = [n for n in ast.walk(function) if isinstance(n, ast.Call)]
        self.assertEqual(sum(isinstance(n.func, ast.Attribute) and n.func.attr == "Popen" for n in calls), 1)
        exclusive = [n for n in calls if isinstance(n.func, ast.Attribute) and n.func.attr == "open"
                     and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "x"]
        self.assertTrue(exclusive)


class PolicyTraceSupervisorTests(unittest.TestCase):
    """Real bridge/domain lineage; physical trajectories and actors are test fakes."""

    @classmethod
    def setUpClass(cls):
        from contextlib import ExitStack
        import test_cr12_event_policy_bridge as bridge_test
        cls.stack = ExitStack()
        cls.directory = cls.stack.enter_context(tempfile.TemporaryDirectory())
        cls.stack.enter_context(patch.object(bridge_test.capture_entry, "native_validity",
            lambda *args: {"CPU_FAKE": True}))
        cls.stack.enter_context(patch.object(bridge_test.capture_runner, "actual_camera_pose",
            lambda *args, **kwargs: {"position_error_m": 0., "orientation_error_rad": 0.}))
        fixture = bridge_test.PolicyFixture(cls.directory,
            (bridge_test.TestActor([1, 0]), bridge_test.TestActor([3, 2])))
        cls.trace = []

        def append(row):
            json.dumps(row, allow_nan=False)
            cls.trace.append(copy.deepcopy(row))

        fixture.bridge.trace_sink = append
        for _ in range(160):
            if fixture.host.finished:
                break
            fixture.bridge.collect_evaluation_transition()
        if not fixture.host.finished:
            raise AssertionError("CPU fixture did not reach its real authority terminal")
        cls.entry = dict(host_summary=fixture.host.summary(), policy_metrics=fixture.bridge.metrics(),
            authority_claims=fixture.host.claims, authority_deliveries=fixture.host.deliveries,
            requests=fixture.host.requests,
            terminal_transport=dict(historical_rows=1, pending_slots_after_facade=0, ack_completed=True))

    @classmethod
    def tearDownClass(cls):
        cls.stack.close()

    def test_real_canonical_trace_passes_without_fixed_order_or_stagger(self):
        self.assertEqual([r["task_id"] for r in self.entry["authority_claims"]], [1, 3, 0, 2])
        self.assertTrue(S.validate_policy_trace(self.trace, self.entry))

    def test_empty_missing_probability_identity_or_completion_fails_closed(self):
        self.assertFalse(S.validate_policy_trace([], self.entry))
        self.assertFalse(S.validate_policy_trace([{"event": "transition_complete"}], self.entry))
        self.assertFalse(S.validate_policy_trace(self.trace[:-1], self.entry))
        for field in ("behavior_logprob", "source_identity", "raw_action", "decoded_action", "dvm"):
            broken = copy.deepcopy(self.trace)
            del broken[0][field]
            with self.subTest(field=field):
                self.assertFalse(S.validate_policy_trace(broken, self.entry))

    def test_changed_logprob_domain_identity_or_terminal_ack_fails_closed(self):
        broken = copy.deepcopy(self.trace)
        broken[1]["behavior_logprob"][0][0][0] -= 1.
        self.assertFalse(S.validate_policy_trace(broken, self.entry))
        broken = copy.deepcopy(self.trace)
        broken[1]["source_identity"]["open_window_identity"] = "foreign-window"
        self.assertFalse(S.validate_policy_trace(broken, self.entry))
        broken = copy.deepcopy(self.trace)
        broken[-1]["terminal_ack_completed"] = False
        self.assertFalse(S.validate_policy_trace(broken, self.entry))

    def test_missing_claim_receipt_or_actual_completion_fails_closed(self):
        for field in ("authority_claims", "authority_deliveries", "requests"):
            broken = copy.deepcopy(self.entry)
            broken[field] = broken[field][:-1]
            with self.subTest(field=field):
                self.assertFalse(S.validate_policy_trace(self.trace, broken))
        broken = copy.deepcopy(self.trace)
        for row in broken:
            if row["event"] == "transition_complete":
                row["execution_after"]["last_authority_result"]["completed_tasks"] = [[False]*4]
        self.assertFalse(S.validate_policy_trace(broken, self.entry))

    def test_summary_cannot_override_trace_counts(self):
        broken = copy.deepcopy(self.entry)
        broken["host_summary"]["total_transitions"] += 1
        self.assertFalse(S.validate_policy_trace(self.trace, broken))
        broken = copy.deepcopy(self.entry)
        broken["policy_metrics"]["by_robot"][0]["valid_decisions"] += 1
        self.assertFalse(S.validate_policy_trace(self.trace, broken))


if __name__ == "__main__":
    unittest.main(verbosity=2)

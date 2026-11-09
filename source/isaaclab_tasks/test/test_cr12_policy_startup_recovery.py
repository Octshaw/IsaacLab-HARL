"""CPU startup-candidate checks; never import Kit, create an App or touch CUDA."""
from __future__ import annotations

import ast
import builtins
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
HELPER = ROOT / "scripts/environments/_cr12_policy_startup_recovery.py"
ENTRY = ROOT / "scripts/environments/run_cr12_policy_evaluation.py"
SHARED = ROOT / "scripts/environments/run_cr12_single_view_capture.py"
spec = importlib.util.spec_from_file_location("tested_policy_startup_recovery", HELPER)
recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)


def arguments():
    return SimpleNamespace(kit_args="--/app/userConfigPath=private/user.config.json "
        "--/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 "
        + " ".join(recovery.recovery_manifest()["kit_tokens"]))


class ReadOnlySettings:
    def __init__(self, values=None):
        self.values = dict(recovery.SETTINGS if values is None else values)
        self.calls = []

    def get(self, key):
        self.calls.append(key)
        return self.values.get(key)


class ReadOnlyWindow:
    def __init__(self, width=1440, height=900, maximized=False):
        self.width, self.height, self.maximized = width, height, maximized
        self.calls = []

    def get_width(self):
        self.calls.append("width")
        return self.width

    def get_height(self):
        self.calls.append("height")
        return self.height

    def is_maximized(self):
        self.calls.append("maximized")
        return self.maximized


class CandidateTests(unittest.TestCase):
    def test_manifest_roundtrips_strict_json_and_is_independent(self):
        expected = recovery.recovery_manifest()
        recovery.validate_manifest(json.loads(json.dumps(expected, allow_nan=False)))
        changed = recovery.recovery_manifest()
        changed["expected_settings"]["/app/window/x"] = 100
        changed["kit_tokens"].clear()
        self.assertEqual(recovery.recovery_manifest(), expected)
        self.assertEqual(expected["root_cause_status"], "UNKNOWN")
        self.assertEqual(expected["expected_native_size"], [1440, 900])

    def test_manifest_rejects_numeric_bool_float_null_and_nonfinite_substitutions(self):
        for key, value in (("/app/window/maximized", 0), ("/app/window/x", True),
                           ("/app/window/x", 64.0), ("/persistent/app/window/width", "1440"),
                           ("/persistent/app/window/height", None), ("/app/window/y", float("nan"))):
            manifest = recovery.recovery_manifest()
            manifest["expected_settings"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                recovery.validate_manifest(manifest)
        for value in (None, {}, {**recovery.recovery_manifest(), "candidate": "other"}):
            with self.subTest(manifest=value), self.assertRaises(ValueError):
                recovery.validate_manifest(value)

    def test_exact_tokens_preserve_existing_private_and_dpi_arguments(self):
        args = arguments()
        before = args.kit_args
        recovery.validate_entry_tokens(args, {"startup_recovery": recovery.recovery_manifest()})
        self.assertEqual(args.kit_args, before)
        self.assertIn("--/app/window/scaleToMonitor=false", args.kit_args)
        self.assertIn("--/app/window/dpiScaleOverride=1.0", args.kit_args)

    def test_missing_duplicate_and_conflicting_tokens_are_rejected_for_every_key(self):
        manifest = recovery.recovery_manifest()
        for token in manifest["kit_tokens"]:
            for changed in (arguments().kit_args.replace(token, ""),
                            arguments().kit_args + " " + token,
                            arguments().kit_args + " " + token.split("=", 1)[0] + "=other"):
                with self.subTest(token=token, changed=changed), self.assertRaises(ValueError):
                    recovery.validate_entry_tokens(SimpleNamespace(kit_args=changed),
                                                   {"startup_recovery": manifest})

    def test_absent_candidate_preserves_old_arguments_but_explicit_null_is_rejected(self):
        # Old preflights need not even expose kit_args for this optional feature.
        recovery.validate_entry_tokens(SimpleNamespace(), {})
        with self.assertRaises(ValueError):
            recovery.validate_entry_tokens(arguments(), {"startup_recovery": None})


class PostAppTests(unittest.TestCase):
    def test_exact_candidate_uses_only_getters_and_passes(self):
        settings, window = ReadOnlySettings(), ReadOnlyWindow()
        before = dict(settings.values)
        record = recovery.sample_post_app(settings, window)
        self.assertTrue(record["passed"])
        self.assertTrue(record["read_only"])
        self.assertEqual(record["root_cause_status"], "UNKNOWN")
        self.assertIn("not creation-time", record["sample_boundary"])
        self.assertEqual(settings.calls, list(recovery.SETTINGS))
        self.assertEqual(window.calls, ["width", "height", "maximized"])
        self.assertEqual(settings.values, before)
        json.dumps(record, allow_nan=False)

    def test_composed_settings_require_exact_values_and_types(self):
        for key, expected in recovery.SETTINGS.items():
            wrong = 0 if expected is False else float(expected)
            for value in (None, wrong):
                settings = ReadOnlySettings()
                settings.values[key] = value
                record = recovery.sample_post_app(settings, ReadOnlyWindow())
                with self.subTest(key=key, value=value):
                    self.assertFalse(record["passed"])
                    self.assertFalse(record["checks"][key])
                    self.assertEqual(record["composed_settings"][key], value)

    def test_native_120_by_zero_float_sizes_and_nonbool_maximized_cannot_pass(self):
        for window in (ReadOnlyWindow(120, 0), ReadOnlyWindow(1440.0, 900),
                       ReadOnlyWindow(True, 900), ReadOnlyWindow(maximized=0),
                       ReadOnlyWindow(maximized=True)):
            with self.subTest(window=vars(window)):
                self.assertFalse(recovery.sample_post_app(ReadOnlySettings(), window)["passed"])

    def test_getter_failure_propagates_without_synthesizing_valid_dimensions(self):
        window = ReadOnlyWindow()
        window.get_height = mock.Mock(side_effect=RuntimeError("native getter unavailable"))
        with self.assertRaisesRegex(RuntimeError, "getter unavailable"):
            recovery.sample_post_app(ReadOnlySettings(), window)


class RecordingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.args = arguments()
        self.args.policy_preflight = Path(temporary.name) / "preflight.json"
        self.events = []
        self.recorder = SimpleNamespace(result={}, save=lambda: self.events.append("save"),
            emit=lambda event, **facts: self.events.append((event, facts)))

    def write(self, frozen):
        self.args.policy_preflight.write_text(json.dumps(frozen), encoding="utf-8")

    def fake_modules(self, window):
        carb, omni, appwindow = ModuleType("carb"), ModuleType("omni"), ModuleType("omni.appwindow")
        carb.settings = SimpleNamespace(get_settings=lambda: ReadOnlySettings())
        appwindow.get_default_app_window = lambda: window
        omni.appwindow = appwindow
        return {"carb": carb, "omni": omni, "omni.appwindow": appwindow}

    def test_old_preflight_returns_before_any_kit_import_or_recording(self):
        self.write({})
        real_import = builtins.__import__

        def guarded(name, *args, **kwargs):
            if name.startswith(("carb", "omni", "isaac", "torch")):
                raise AssertionError("Native dependency imported: " + name)
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=guarded):
            recovery.record_post_app(self.args, self.recorder)
        self.assertEqual(self.events, [])
        self.assertEqual(self.recorder.result, {})

    def test_passing_readback_is_saved_and_emitted(self):
        self.write({"startup_recovery": recovery.recovery_manifest()})
        with mock.patch.dict(sys.modules, self.fake_modules(ReadOnlyWindow())):
            recovery.record_post_app(self.args, self.recorder)
        self.assertTrue(self.recorder.result["policy_startup_recovery"]["passed"])
        self.assertEqual(self.events[0], "save")
        self.assertEqual(self.events[1], ("policy_startup_recovery_verified",
            {"passed": True, "candidate": recovery.CANDIDATE}))

    def test_failed_native_readback_is_saved_before_rejection(self):
        self.write({"startup_recovery": recovery.recovery_manifest()})
        with mock.patch.dict(sys.modules, self.fake_modules(ReadOnlyWindow(120, 0))):
            with self.assertRaisesRegex(RuntimeError, "post-App boundary"):
                recovery.record_post_app(self.args, self.recorder)
        self.assertFalse(self.recorder.result["policy_startup_recovery"]["passed"])
        self.assertEqual(self.recorder.result["policy_startup_recovery"]["native_size"], [120, 0])
        self.assertEqual(self.events[0], "save")
        self.assertFalse(self.events[1][1]["passed"])


class SourceBoundaryTests(unittest.TestCase):
    def test_helper_import_and_calls_cannot_initialize_or_mutate_native_runtime(self):
        tree = ast.parse(HELPER.read_text(encoding="utf-8"))
        modules = {n.module for n in tree.body if isinstance(n, ast.ImportFrom)}
        modules.update(alias.name for n in tree.body if isinstance(n, ast.Import) for alias in n.names)
        self.assertEqual(modules, {"__future__", "json"})
        calls = {ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        forbidden = {"resize", "set", "set_int", "set_bool", "set_float", "update", "render",
                     "step", "set_dpi_scale_override", "AppLauncher", "SimulationApp"}
        self.assertFalse({name.rsplit(".", 1)[-1] for name in calls} & forbidden)

    def test_post_check_precedes_host_import_and_construction(self):
        tree = ast.parse(ENTRY.read_text(encoding="utf-8"))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_policy")
        self.assertIsInstance(fn.body[0], ast.ImportFrom)
        self.assertEqual(fn.body[0].module, "_cr12_policy_startup_recovery")
        self.assertEqual(ast.unparse(fn.body[1]), "record_post_app(args, recorder)")
        host_import = next(i for i, n in enumerate(fn.body)
                           if isinstance(n, ast.ImportFrom) and n.module == "_cr12_lifecycle_host")
        self.assertGreater(host_import, 1)
        # Execute only the real first two statements with a failing CPU dependency.
        prefix = ast.Module(body=copy.deepcopy(fn.body[:2]), type_ignores=[])
        fake = SimpleNamespace(record_post_app=mock.Mock(side_effect=RuntimeError("reject before Host")))
        with mock.patch.dict(sys.modules, {"_cr12_policy_startup_recovery": fake}):
            with self.assertRaisesRegex(RuntimeError, "before Host"):
                exec(compile(ast.fix_missing_locations(prefix), str(ENTRY), "exec"),
                     {"args": object(), "recorder": object()})
        fake.record_post_app.assert_called_once()

    def test_preflight_validation_remains_before_cuda_and_post_check_after_launcher(self):
        entry_tree = ast.parse(ENTRY.read_text(encoding="utf-8"))
        validate = next(n for n in entry_tree.body if isinstance(n, ast.FunctionDef) and n.name == "validate_case")
        self.assertEqual(ast.unparse(validate.body[-1]), "validate_entry_tokens(args, frozen)")
        for n in ast.walk(validate):
            if isinstance(n, ast.Import):
                self.assertFalse(any(a.name.startswith(("carb", "omni", "isaac", "torch")) for a in n.names))
        tree = ast.parse(SHARED.read_text(encoding="utf-8"))
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        text = ast.unparse(main)
        self.assertLess(text.index("pre_app_validator(args)"), text.index("_prepare_cuda_before_app(args.device)"))
        self.assertLess(text.index("_prepare_cuda_before_app(args.device)"), text.index("AppLauncher(args)"))
        launcher = next(n for n in ast.walk(main) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Name) and n.func.id == "AppLauncher")
        runner = next(n for n in ast.walk(main) if isinstance(n, ast.Call)
                      and isinstance(n.func, ast.IfExp)
                      and isinstance(n.func.orelse, ast.Name) and n.func.orelse.id == "capture_runner")
        self.assertLess(launcher.lineno, runner.lineno)
        self.assertNotIn("_cr12_policy_startup_recovery", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)

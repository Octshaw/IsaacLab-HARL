"""Focused fake-only Fabric lifecycle/profile checks; no Kit, DLL, or CUDA work."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
import _cr12_fabric_intervention as intervention
import _cr12_fabric_intervention_contract as contract
import run_cr12_carrier_poisson_reference as entry


class FakeManager:
    def __init__(self):
        self.enabled = {name: name + "-1.0.0" for name in intervention.CRITICAL}
        self.enabled[contract.EXTENSION] = contract.EXTENSION + "-106.5.7"
        self.enabled["omni.fabric.peer"] = "omni.fabric.peer-1.0.0"
        self.calls = []
        self.callbacks = None
        self.mutation = None
        self.result = True
        self.call_exception = None
        self.no_effect = False

    def is_extension_enabled(self, name):
        return name in self.enabled

    def get_extensions(self):
        return [dict(name=name, id=identity, enabled=True)
                for name, identity in self.enabled.items()]

    def subscribe_to_extension_enable(self, on, off, *, ext_name, hook_name):
        self.calls.append(("subscribe", ext_name, hook_name))
        self.callbacks = on, off
        for identity in tuple(self.enabled.values()):
            on(identity)
        return (object(), object())

    def set_extension_enabled_immediate(self, name, enabled):
        self.calls.append(("set_extension_enabled_immediate", name, enabled))
        if not self.no_effect:
            self.enabled.pop(name, None)
            if self.callbacks:
                self.callbacks[1](name + "-106.5.7")
        if self.mutation:
            self.mutation(self)
        if self.call_exception:
            raise self.call_exception
        return self.result


class FabricEntryTests(unittest.TestCase):
    def fixture(self, role=contract.OFF_CAPTURE, *, record_failure=False):
        manager = FakeManager()
        state = dict(stage=None, playing=False)
        settings = {key: [index] for index, key in enumerate(intervention.OUTPUT_SETTINGS)}
        rows = []

        def record(row):
            rows.append(copy.deepcopy(row))
            if record_failure and row["event"] == "fabric_related_extension_event":
                raise OSError("injected event journal failure")

        helper = intervention.FabricIntervention(
            manager=manager, settings=SimpleNamespace(get=settings.get),
            timeline=SimpleNamespace(is_playing=lambda: state["playing"]),
            stage_getter=lambda: state["stage"], record=record, run_role=role)
        helper.register_events()
        return helper, manager, state, settings, rows

    def test_single_exact_disable_and_all_effective_state_phases(self):
        for role in (contract.OFF_CAPTURE, contract.OFF_CONFIRM):
            with self.subTest(role=role):
                helper, manager, state, settings, rows = self.fixture(role)
                helper.apply_before_stage()
                state["stage"] = object()
                helper.snapshot("after_stage_create")
                helper.snapshot("before_play")
                state["playing"] = True
                helper.snapshot("initial_native_readback")
                self.assertEqual([call for call in manager.calls if call[0].startswith("set_")],
                                 [("set_extension_enabled_immediate", "omni.physx.fabric", False)])
                evidence = helper.evidence
                self.assertEqual(evidence["intervention_count"], 1)
                self.assertTrue(evidence["intervention_applied"])
                self.assertTrue(evidence["dependencies_isolated"])
                self.assertIs(evidence["snapshots"]["before_intervention"]["fabric_enabled"], True)
                for phase in ("after_intervention", "after_stage_create", "before_play", "initial_native_readback"):
                    self.assertIs(evidence["snapshots"][phase]["fabric_enabled"], False)
                self.assertEqual(evidence["snapshots"]["after_intervention"]["changes_from_baseline"]["disabled"],
                                 [contract.EXTENSION])
                events = evidence["events"]
                self.assertTrue(any(row["phase"] == "observer_registration" and row["enabled"] for row in events))
                self.assertTrue(any(row["phase"] == "intervention_call" and not row["enabled"] for row in events))
                self.assertTrue(rows)
                before = copy.deepcopy(evidence)
                with self.assertRaises(intervention.InterventionError):
                    helper.apply_before_stage()
                self.assertEqual(evidence, before)
                self.assertEqual(len([x for x in manager.calls if x[0].startswith("set_")]), 1)

    def test_invalid_pre_stage_timing_and_constructor_baseline_reject_without_disable(self):
        for mode in ("stage_exists", "playing", "fabric_not_enabled", "required_missing", "wrong_module"):
            with self.subTest(mode=mode):
                helper, manager, state, _, _ = self.fixture()
                if mode == "stage_exists":
                    state["stage"] = object()
                elif mode == "playing":
                    state["playing"] = True
                elif mode == "fabric_not_enabled":
                    manager.enabled.pop(contract.EXTENSION)
                elif mode == "required_missing":
                    manager.enabled.pop("omni.physics.tensors")
                elif mode == "wrong_module":
                    manager.enabled.pop(contract.EXTENSION)
                    manager.enabled["omni.physics.fabric"] = "omni.physics.fabric-1.0"
                with self.assertRaises(intervention.InterventionError):
                    helper.apply_before_stage()
                self.assertFalse(any(x[0].startswith("set_") for x in manager.calls))

    def test_reenabled_fabric_dependency_cascade_and_version_changes_reject_with_raw(self):
        for mode in ("reenabled", "critical_disabled", "related_disabled", "version_changed"):
            with self.subTest(mode=mode):
                helper, manager, _, _, rows = self.fixture()
                helper.apply_before_stage()
                if mode == "reenabled":
                    manager.enabled[contract.EXTENSION] = contract.EXTENSION + "-106.5.7"
                elif mode == "critical_disabled":
                    manager.enabled.pop("omni.physics.tensors")
                elif mode == "related_disabled":
                    manager.enabled.pop("omni.fabric.peer")
                else:
                    manager.enabled["omni.physx"] = "omni.physx-CHANGED"
                with self.assertRaises(intervention.InterventionError):
                    helper.snapshot("before_play")
                self.assertIn("before_play", helper.evidence["snapshots"])
                self.assertEqual(rows[-1]["phase"], "before_play")
                self.assertFalse(helper.evidence["dependencies_isolated"])
                self.assertEqual(helper.evidence["problems"][-1]["phase"], "before_play")

    def test_disable_result_no_effect_exception_and_event_record_failure_do_not_pass(self):
        for mode in ("false", "none", "no_effect", "exception", "cascade_during_disable", "event_record"):
            with self.subTest(mode=mode):
                helper, manager, _, _, _ = self.fixture(record_failure=mode == "event_record")
                if mode == "false":
                    manager.result = False
                elif mode == "none":
                    manager.result = None
                elif mode == "no_effect":
                    manager.no_effect = True
                elif mode == "exception":
                    manager.call_exception = OSError("injected extension failure")
                elif mode == "cascade_during_disable":
                    manager.mutation = lambda m: m.enabled.pop("omni.physx.tensors")
                with self.assertRaises((intervention.InterventionError, OSError)):
                    helper.apply_before_stage()
                self.assertIn("after_intervention", helper.evidence["snapshots"])
                self.assertEqual(helper.evidence["intervention_count"], 1)
                if mode == "exception":
                    self.assertEqual(helper.evidence["call_exception"]["type"], "OSError")
                if mode == "event_record":
                    self.assertTrue(helper.evidence["event_capture_errors"])

    def test_output_settings_are_detached_readonly_witnesses_and_changes_remain_visible(self):
        helper, manager, _, settings, _ = self.fixture()
        helper.apply_before_stage()
        original = copy.deepcopy(helper.evidence["snapshots"]["after_intervention"]["output_settings"])
        settings["/physics/updateToUsd"].append("changed_by_output_route")
        observed = helper.snapshot("before_play")
        self.assertEqual(helper.evidence["snapshots"]["after_intervention"]["output_settings"], original)
        self.assertNotEqual(observed["output_settings"], original)
        observed["output_settings"]["/physics/updateToUsd"].append("caller_mutation")
        self.assertNotIn("caller_mutation", helper.evidence["snapshots"]["before_play"]["output_settings"]["/physics/updateToUsd"])
        self.assertEqual(set(observed["output_settings"]), set(intervention.OUTPUT_SETTINGS))

    def test_on_match_keeps_original_fabric_enabled_and_never_calls_setter(self):
        helper, manager, _, _, _ = self.fixture(contract.ON_MATCH)
        observed = helper.apply_before_stage()
        self.assertIs(observed["fabric_enabled"], True)
        self.assertEqual(helper.evidence["intervention_count"], 0)
        self.assertEqual(helper.evidence["call_result"], "NOT_REQUESTED_ON_MATCH")
        self.assertFalse(any(x[0].startswith("set_") for x in manager.calls))

    def test_endpoint_requires_pre_play_and_preserves_all_admitted_output_settings(self):
        helper, _, _, settings, _ = self.fixture()
        helper.apply_before_stage()
        settings["/physics/updateToUsd"].append("normal_output_route_change_before_play")
        helper.snapshot("pre_play")
        helper.snapshot("initialization_endpoint")
        self.assertTrue(helper.evidence["dependencies_isolated"])
        for key in (None, *intervention.OUTPUT_SETTINGS):
            with self.subTest(changed_after_admission=key):
                helper, _, _, settings, _ = self.fixture()
                helper.apply_before_stage()
                if key is not None:
                    helper.snapshot("pre_play")
                    settings[key].append("changed_after_admission")
                with self.assertRaises(intervention.InterventionError):
                    helper.snapshot("initialization_endpoint")
                self.assertFalse(helper.evidence["dependencies_isolated"])
                self.assertIn("initialization_endpoint", helper.evidence["snapshots"])
                self.assertIn("after pre-PLAY", helper.evidence["problems"][-1]["problems"][-1])

    def test_shared_roles_profiles_and_bounds_do_not_grant_formal_qualification(self):
        for role in (contract.OFF_CAPTURE, contract.OFF_CONFIRM, contract.ON_MATCH):
            with self.subTest(role=role):
                profile = contract.fabric_contract(role)
                self.assertEqual(profile["extension"], "omni.physx.fabric")
                self.assertIs(profile["required_enabled"], role == contract.ON_MATCH)
                self.assertEqual(profile["tensor_start_calls"], 1)
                self.assertEqual(profile["target_calls"], 0)
        for role in ("R1", "D1", "DIAG", "DIAG_NATIVE", "", None):
            with self.subTest(rejected_role=role), self.assertRaises(ValueError):
                contract.fabric_contract(role)
        profile = contract.profile_manifest()
        self.assertFalse(profile["formal_r1_qualification"])
        self.assertFalse(profile["d1_qualification"])
        self.assertEqual(profile["target_limit"], 0)
        self.assertEqual((profile["initialization_completed_limit"], profile["drain_completed_limit"],
                          profile["total_started_limit"], profile["total_completed_limit"]), (4, 4, 8, 8))
        self.assertEqual((contract.LIMITS["apps"], contract.LIMITS["cumulative_tree_s"],
                          contract.LIMITS["constructor_s"], contract.LIMITS["owned_tree_s"],
                          contract.LIMITS["closing_s"]), (4, 3600, 180, 900, 60))

    def test_confirm_execution_conditions_cannot_inherit_capture_supplement(self):
        base = {"native_capture": "cuda_driver_error_log", "native_supplement": "cupti_driver_callbacks_v1",
                "physics_contract": "original", "cuda_launch_blocking": False}
        before = copy.deepcopy(base)
        for role in (contract.OFF_CAPTURE, contract.OFF_CONFIRM, contract.ON_MATCH):
            with self.subTest(role=role):
                observed = contract.execution_conditions(base, role)
                self.assertEqual(base, before)
                self.assertEqual(observed["physics_contract"], "original")
                if role == contract.OFF_CONFIRM:
                    self.assertEqual(observed["native_capture"], "none")
                    self.assertNotIn("native_supplement", observed)
                else:
                    self.assertEqual(observed["native_capture"], "cuda_driver_error_log")
                    self.assertEqual(observed["native_supplement"], "cupti_driver_callbacks_v1")

    def argument_fixture(self, base, role=contract.OFF_CAPTURE, attempt="attempt_01"):
        output = (base / attempt).resolve()
        output.mkdir(parents=True, exist_ok=True)
        preflight = output / "preflight.json"
        preflight.write_text("{}", encoding="utf-8")
        private = output / "private_config/user.config.json"
        private.parent.mkdir(exist_ok=True)
        private.write_text("{}", encoding="utf-8")
        return SimpleNamespace(case_id="R1", device="cpu", headless=False, enable_cameras=True,
            livestream=0, xr=False, distributed=False, output_dir=output, preflight=preflight,
            kit_args="--/app/userConfigPath=" + str(private), mobile_startup_diagnostics=True,
            fabric_intervention_milestone=True, native_recovery_milestone=False,
            recovery_milestone=False, run_role=role)

    def test_argument_profile_roles_output_and_independent_flags(self):
        with tempfile.TemporaryDirectory(prefix="cr12_fabric_cpu_") as temporary:
            base = Path(temporary).resolve()
            with patch.object(contract, "OUTPUT", base), patch.dict(os.environ, {}, clear=True):
                for role in contract.ROLES:
                    with self.subTest(accepted_role=role):
                        args = self.argument_fixture(base, role, "attempt_04")
                        entry.validate_arguments(args)
                        self.assertEqual(args.run_role, role)
                        self.assertTrue(args.recovery_milestone)
                        self.assertEqual(entry.active_limits(SimpleNamespace(result={
                            "fabric_intervention_milestone": True, "run_role": role})), contract.LIMITS)
                bad = [dict(native_recovery_milestone=True), dict(recovery_milestone=True),
                       dict(case_id="D1"), dict(run_role="R1"), dict(run_role="DIAG_NATIVE"),
                       dict(mobile_startup_diagnostics=False), dict(headless=True), dict(device="cuda:0")]
                for changes in bad:
                    with self.subTest(rejected=changes):
                        args = self.argument_fixture(base)
                        vars(args).update(changes)
                        with self.assertRaises(ValueError):
                            entry.validate_arguments(args)
                for attempt in ("attempt_00", "attempt_05", "attempt_1"):
                    with self.subTest(rejected_attempt=attempt), self.assertRaises(ValueError):
                        entry.validate_arguments(self.argument_fixture(base, attempt=attempt))
                args = self.argument_fixture(base / "wrong_root")
                with self.assertRaises(ValueError):
                    entry.validate_arguments(args)
                self.assertEqual(entry.active_limits(SimpleNamespace(result={})), entry.LIMITS)

    def test_confirm_frozen_profile_rejects_tool_environment_and_nonzero_contract(self):
        with tempfile.TemporaryDirectory(prefix="cr12_fabric_cpu_") as temporary:
            base = Path(temporary).resolve()
            historical = "logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json"
            path = base / historical
            path.parent.mkdir(parents=True)
            path.write_text("CPU fake historical witness", encoding="utf-8")
            args = self.argument_fixture(base / "current", contract.OFF_CONFIRM)
            frozen = dict(profile=contract.profile_manifest(), fabric_contract=contract.fabric_contract(args.run_role),
                historical_fabric_on=dict(result_path=historical, result_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            with patch.object(entry, "ROOT", base), patch.dict(os.environ, {}, clear=True):
                entry.validate_fabric_frozen(args, frozen)
                cases = [dict(capture_plan={"tool": "cupti_driver_callbacks_v1"}),
                         dict(diagnostic_contract={"physics_cap": 5}), dict(diagnostic_environment={"CUDA_LAUNCH_BLOCKING": "1"}),
                         dict(r1_reference={"qualified": True}), dict(r1_attempt="attempt_01"),
                         dict(profile=dict(contract.profile_manifest(), target_limit=1)),
                         dict(fabric_contract=dict(contract.fabric_contract(args.run_role), required_enabled=True)),
                         dict(historical_fabric_on=dict(result_path=historical, result_sha256="changed"))]
                for changes in cases:
                    with self.subTest(rejected=changes), self.assertRaises(ValueError):
                        entry.validate_fabric_frozen(args, dict(frozen, **changes))
                with patch.dict(os.environ, {"CUDA_LOG_FILE": str(args.output_dir / "unexpected.log")}), self.assertRaises(ValueError):
                    entry.validate_fabric_frozen(args, frozen)

    def test_capture_frozen_preserves_exact_observation_contract_and_independent_limits(self):
        with tempfile.TemporaryDirectory(prefix="cr12_fabric_cpu_") as temporary:
            base = Path(temporary).resolve()
            args = self.argument_fixture(base / "current", contract.OFF_CAPTURE)
            historical = "logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json"
            paths = {name: base / name for name in (historical, "driver.dll", "plan.json")}
            for name, path in paths.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("CPU fake bytes: " + name, encoding="utf-8")
            supplement = dict(tool="cupti_driver_callbacks_v1",
                library_path="C:/isaacenvs/isaac45_harl/Lib/site-packages/torch/lib/cupti64_2023.1.1.dll",
                library_sha256="26fcbaa723970aaa75a0a48b1f4707af405c2558015ea29009ee96bd54661e2f",
                file_version="2023.1.1.0", expected_api_version=18, output="capture/cupti_driver.jsonl",
                max_bytes=134217728, stack_frames=48, ring_events=256)
            capture = dict(tool="cuda_driver_error_log", output="capture/cuda_driver.log",
                external_tool_process=False, automatic_replay=False, cuda_launch_blocking=False,
                supplement=supplement, driver_path="driver.dll", plan_path="plan.json",
                driver_sha256=hashlib.sha256(paths["driver.dll"].read_bytes()).hexdigest(),
                plan_sha256=hashlib.sha256(paths["plan.json"].read_bytes()).hexdigest())
            frozen = dict(profile=contract.profile_manifest(), fabric_contract=contract.fabric_contract(args.run_role),
                historical_fabric_on=dict(result_path=historical,
                    result_sha256=hashlib.sha256(paths[historical].read_bytes()).hexdigest()), capture_plan=capture)
            # Match a frozen installed-library digest using fake bytes, never reading/loading that DLL.
            original_read, original_sha = Path.read_bytes, hashlib.sha256
            library_bytes = b"CPU_FAKE_CUPTI_BYTES"
            library = Path(supplement["library_path"])

            def fake_read(path):
                return library_bytes if path == library else original_read(path)

            def fake_sha(data):
                return SimpleNamespace(hexdigest=lambda: supplement["library_sha256"]) if data == library_bytes else original_sha(data)

            with patch.object(entry, "ROOT", base), patch.object(Path, "read_bytes", fake_read), \
                    patch.object(hashlib, "sha256", fake_sha), \
                    patch.dict(os.environ, {"CUDA_LOG_FILE": str(args.output_dir / "capture/cuda_driver.log")}, clear=True):
                entry.validate_fabric_frozen(args, frozen)
                changes = {"tool": "another_tool", "output": "another.log", "external_tool_process": True,
                           "automatic_replay": True, "cuda_launch_blocking": True, "driver_sha256": "changed",
                           "plan_sha256": "changed"}
                for key, value in changes.items():
                    with self.subTest(capture_field=key), self.assertRaises(ValueError):
                        entry.validate_fabric_frozen(args, dict(frozen, capture_plan=dict(capture, **{key: value})))
                for key in supplement:
                    with self.subTest(supplement_field=key), self.assertRaises(ValueError):
                        entry.validate_fabric_frozen(args, dict(frozen, capture_plan=dict(capture,
                            supplement=dict(supplement, **{key: "CHANGED"}))))
                with patch.dict(os.environ, {"CUDA_LOG_FILE": str(base / "wrong_driver.log")}), self.assertRaises(ValueError):
                    entry.validate_fabric_frozen(args, frozen)
                # These mutations must fail the entry's first frozen identity/budget gate,
                # before any installed-source or startup validation is attempted.
                envelope = dict(frozen, candidate=contract.CANDIDATE, case_id="R1", cpu_checks_passed=True,
                    limits=contract.LIMITS, comparison=entry.COMPARISON)
                for key, value in (("apps", 5), ("total_physics", 9), ("target_calls", 1),
                                   ("cumulative_tree_s", 3601), ("measurement_intervals", 1)):
                    with self.subTest(limit=key):
                        changed = dict(envelope, limits=dict(contract.LIMITS, **{key: value}))
                        args.preflight.write_text(json.dumps(changed), encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, "identity, CPU or frozen contracts differ"):
                            entry.validate_frozen(args)

    def test_supplement_bootstrap_capture_and_confirm_never_loads_tool(self):
        with tempfile.TemporaryDirectory(prefix="cr12_fabric_cpu_") as temporary:
            base = Path(temporary).resolve()
            args = self.argument_fixture(base, contract.OFF_CAPTURE)
            helper_name = "scripts/environments/_cr12_cupti_callback_capture.py"
            helper = base / helper_name
            helper.parent.mkdir(parents=True)
            helper.write_text("# CPU placeholder, never imported", encoding="utf-8")
            plan = base / "plan.json"
            plan.write_text("{}", encoding="utf-8")
            calls = []
            capture = SimpleNamespace(phase=lambda phase: calls.append(("phase", phase)),
                                      check=lambda: calls.append(("check",)))
            module = ModuleType("_cr12_cupti_callback_capture")
            module.start_capture = lambda output, supplement: (calls.append(("start", output, supplement)) or capture)
            recorder = SimpleNamespace(result={}, save=lambda: None, row=lambda row: calls.append(("row", row)))
            supplement = dict(tool="cupti_driver_callbacks_v1")
            frozen = dict(candidate=contract.CANDIDATE, run_role=contract.OFF_CAPTURE,
                limits=contract.LIMITS, execution_conditions={"native_supplement": supplement["tool"]},
                direct_input_sha256={helper_name: hashlib.sha256(helper.read_bytes()).hexdigest()},
                capture_plan=dict(supplement=supplement, plan_path="plan.json", plan_sha256=hashlib.sha256(plan.read_bytes()).hexdigest()))
            values = ["--fabric-intervention-milestone", "--run-role", contract.OFF_CAPTURE,
                      "--preflight", str(args.preflight)]
            with patch.object(entry, "ROOT", base), patch.object(contract, "OUTPUT", base), \
                    patch.dict(sys.modules, {module.__name__: module}), \
                    patch.dict(os.environ, {"CUDA_LOG_FILE": str(args.output_dir / "capture/cuda_driver.log")}, clear=True):
                args.preflight.write_text(json.dumps(frozen), encoding="utf-8")
                resources = {}
                entry.start_native_supplement(values, args.output_dir, recorder, resources)
                self.assertIs(resources["native_supplement"], capture)
                self.assertEqual(calls[0], ("start", args.output_dir, supplement))
                self.assertEqual(calls[1], ("phase", "entry_before_app_launcher_import"))
                self.assertEqual(recorder.result["candidate"], contract.CANDIDATE)
                for flag in ("--recovery-milestone", "--native-recovery-milestone"):
                    with self.subTest(stacked_flag=flag), self.assertRaises(ValueError):
                        entry.start_native_supplement(values + [flag], args.output_dir, recorder, {})
                calls.clear()
                frozen["run_role"] = contract.OFF_CONFIRM
                values[2] = contract.OFF_CONFIRM
                args.preflight.write_text(json.dumps(frozen), encoding="utf-8")
                with self.assertRaises(ValueError):
                    entry.start_native_supplement(values, args.output_dir, recorder, {})
                self.assertEqual(calls, [])
                frozen["capture_plan"] = None
                args.preflight.write_text(json.dumps(frozen), encoding="utf-8")
                os.environ.pop("CUDA_LOG_FILE")
                resources = {"native_supplement": capture}
                entry.start_native_supplement(values, args.output_dir, recorder, {})
                entry.native_capture_check(SimpleNamespace(result={"fabric_intervention_milestone": True,
                    "run_role": contract.OFF_CONFIRM}), resources)
                self.assertEqual(calls, [])

    def test_scene_default_preserved_and_fabric_off_changes_only_exact_admission_boolean(self):
        class Attr:
            def __init__(self, value): self.value = value
            def Get(self): return self.value
            def HasAuthoredValueOpinion(self): return True

        class Prim:
            def __init__(self, path): self.path = path
            def GetPath(self): return self.path
            def IsA(self, schema): return self.path == "/World/physicsScene"
            def GetTypeName(self): return "PhysicsScene"
            def GetAppliedSchemas(self): return ["PhysxSceneAPI"]
            def HasAttribute(self, name): return False
            def GetRelationships(self): return []

        api_values = dict(EnableGPUDynamics=True, BroadphaseType="GPU", SolverType="TGS",
            TimeStepsPerSecond=60, UpdateType="asynchronous", EnableExternalForcesEveryIteration=False)
        api = SimpleNamespace(**{"Get" + name + "Attr": (lambda value=value: Attr(value)) for name, value in api_values.items()})
        pxr = ModuleType("pxr")
        pxr.UsdGeom = SimpleNamespace(GetStageMetersPerUnit=lambda stage: .01, GetStageUpAxis=lambda stage: "Z")
        pxr.UsdPhysics = SimpleNamespace(Scene=lambda prim: SimpleNamespace(GetGravityMagnitudeAttr=lambda: Attr(0.0)))
        pxr.PhysxSchema = SimpleNamespace(PhysxSceneAPI=lambda prim: api, Tokens=SimpleNamespace(asynchronous="asynchronous"))
        stage = SimpleNamespace(Traverse=lambda: [Prim("/World/physicsScene")], GetTimeCodesPerSecond=lambda: 60,
                                GetDefaultPrim=lambda: Prim("/World"))
        settings = SimpleNamespace(get=lambda key: False)
        physx = SimpleNamespace(get_overwrite_gpu_setting=lambda: -1)
        manager = FakeManager()
        with patch.dict(sys.modules, {"pxr": pxr}):
            original = entry.scene_snapshot(stage, settings, physx, manager)
            self.assertEqual(original["admission_problems"], [])
            manager.enabled.pop(contract.EXTENSION)
            formal = entry.scene_snapshot(stage, settings, physx, manager)
            self.assertIn("stage/backend/settings", formal["admission_problems"])
            off = entry.scene_snapshot(stage, settings, physx, manager, expected_fabric_enabled=False)
            self.assertEqual(off["admission_problems"], [])
            self.assertEqual(dict(original, fabric_enabled=False), off)
            for ambiguous in (0, 1, None, "false"):
                with self.subTest(rejected_boolean=ambiguous), self.assertRaises(ValueError):
                    entry.scene_snapshot(stage, settings, physx, manager, expected_fabric_enabled=ambiguous)
            manager.enabled.pop("omni.physx.tensors")
            self.assertIn("stage/backend/settings", entry.scene_snapshot(stage, settings, physx, manager,
                expected_fabric_enabled=False)["admission_problems"])

    def test_actual_entry_constructor_intervention_stage_order_and_legacy_callback_role_guard(self):
        tree = ast.parse(Path(entry.__file__).read_text(encoding="utf-8-sig"))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "run_reference")
        selected = next(node for node in function.body if isinstance(node, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == "diagnostic" for target in node.targets))
        begin = next(index for index, node in enumerate(function.body) if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == "P" for target in node.targets))
        end = next(index for index, node in enumerate(function.body) if isinstance(node, ast.Expr)
                   and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute)
                   and node.value.func.attr == "open_new_stage")
        code = compile(ast.Module(body=[selected] + function.body[begin:end + 1], type_ignores=[]), entry.__file__, "exec")
        for role in (*sorted(contract.ROLES), "DIAG", "DIAG_NATIVE"):
            with self.subTest(role=role):
                fabric_mode = role in contract.ROLES
                order, rows, resources = [], [], {}
                manager = FakeManager()
                manager.enabled.pop(contract.EXTENSION)
                manager.mutation = lambda m: order.append("disable")
                state = dict(stage=None)
                expected_enabled = role == contract.ON_MATCH or not fabric_mode
                original_callback = lambda self, dt: "adapter.callback"

                class Wrapped:
                    on_physics_step = original_callback

                    def __init__(self):
                        order.append("original_constructor")
                        manager.enabled[contract.EXTENSION] = contract.EXTENSION + "-106.5.7"

                    def on_startup(self): order.append("on_startup")

                    def create(self, stage):
                        order.append("source_create")
                        self_test.assertIs(manager.is_extension_enabled(contract.EXTENSION), expected_enabled)

                self_test = self
                context = SimpleNamespace(get_stage=lambda: state["stage"], close_stage=lambda: order.append("close_stage"))

                def open_stage(demo, callback):
                    order.append("open_new_stage")
                    state["stage"] = SimpleNamespace(SetTimeCodesPerSecond=lambda value: order.append(("rate", value)))
                    callback(True, None)

                namespace = dict(args=SimpleNamespace(run_role=role), fabric_mode=fabric_mode,
                    frozen={"diagnostic_contract": {"physics_cap": 5}}, resources=resources,
                    load_source_class=lambda: object(), build_reference_demo=lambda *a, **kw: Wrapped,
                    runtime=SimpleNamespace(), SimulationEvent=SimpleNamespace(STOPPED=2),
                    omni=SimpleNamespace(usd=SimpleNamespace(get_context=lambda: context)),
                    extensions=manager, settings=SimpleNamespace(get=lambda key: False),
                    timeline=SimpleNamespace(is_playing=lambda: False), write=rows.append,
                    recorder=SimpleNamespace(result={}, save=lambda: None),
                    stage_marker=lambda recorder, resources, phase, settings: order.append(phase),
                    native_check=lambda: order.append("native_check"), stage_started=0,
                    demos=SimpleNamespace(Manager=SimpleNamespace(open_new_stage=open_stage)),
                    ReferenceConfigurationError=entry.ReferenceConfigurationError)
                exec(code, namespace)
                self.assertIsNone(namespace["loading"]["error"])
                self.assertLess(order.index("original_constructor"), order.index("on_startup"))
                if fabric_mode:
                    self.assertIs(Wrapped.on_physics_step, original_callback)
                    self.assertIsNone(namespace["diagnostic"])
                    snapshots = resources["fabric_observer"].evidence["snapshots"]
                    self.assertIs(snapshots["before_intervention"]["fabric_enabled"], True)
                    self.assertIs(snapshots["after_stage"]["fabric_enabled"], expected_enabled)
                    if role != contract.ON_MATCH:
                        self.assertLess(order.index("on_startup"), order.index("disable"))
                        self.assertLess(order.index("disable"), order.index("open_new_stage"))
                    else:
                        self.assertNotIn("disable", order)
                else:
                    self.assertIsNot(Wrapped.on_physics_step, original_callback)
                    self.assertNotIn("fabric_observer", resources)
                    self.assertNotIn("disable", order)

    def test_capture_error_latch_preserves_first_relevant_return_and_confirm_ignores_files(self):
        with tempfile.TemporaryDirectory(prefix="cr12_fabric_cpu_") as temporary:
            output = Path(temporary)
            (output / "capture").mkdir()
            path = output / "capture/cuda_driver.log"
            for api, code in (("cuMemFreeHost", 1), ("cuMemcpyDtoH_v2", 1), ("cuStreamSynchronize", 700)):
                with self.subTest(api=api, return_code=code):
                    path.write_text("[time][tid] Returning 600 (CUDA_ERROR_NOT_READY) from cuEventQuery\n"
                        f"[time][tid] Returning {code} (CUDA_ERROR_EXAMPLE) from {api}\n", encoding="utf-8")
                    recorder = SimpleNamespace(output=output, result={"fabric_intervention_milestone": True,
                        "run_role": contract.OFF_CAPTURE}, save=lambda: None)
                    resources = {"construction_phase": "first_play"}
                    with self.assertRaises(entry.ReferenceConfigurationError):
                        entry.native_capture_check(recorder, resources)
                    key = "first_driver_fatal_observed" if code == 700 else "first_driver_error_observed"
                    first = copy.deepcopy(recorder.result[key])
                    self.assertIn(api, first["line"])
                    with self.assertRaises(entry.ReferenceConfigurationError):
                        entry.native_capture_check(recorder, resources)
                    self.assertEqual(first, recorder.result[key])
            path.write_text("Returning 1 (CUDA_ERROR_INVALID_VALUE) from cuMemFreeHost\n", encoding="utf-8")
            historical = SimpleNamespace(output=output, result={"native_recovery_milestone": True,
                "run_role": "DIAG_NATIVE"}, save=lambda: None)
            entry.native_capture_check(historical, {})
            self.assertNotIn("first_driver_error_observed", historical.result)

    def test_full_shutdown_conditions_preserve_science_capture_and_default_contract(self):
        base = copy.deepcopy(entry.RECOVERY_EXECUTION_CONDITIONS)
        before = copy.deepcopy(base)
        profile, limits = contract.profile_manifest(), copy.deepcopy(contract.LIMITS)
        for role in contract.ROLES:
            with self.subTest(role=role):
                default = contract.execution_conditions(base, role)
                explicit_default = contract.execution_conditions(base, role, full_extension_shutdown=False)
                full = contract.execution_conditions(base, role, full_extension_shutdown=True)
                self.assertEqual(default, explicit_default)
                self.assertNotIn("app_fast_shutdown", default)
                self.assertEqual(full, dict(default, app_fast_shutdown=False))
                self.assertIs(full["app_fast_shutdown"], False)
        self.assertEqual(base, before)
        self.assertEqual(profile, contract.profile_manifest())
        self.assertEqual(limits, contract.LIMITS)
        for invalid in (0, 1, None, "false"):
            with self.subTest(nonboolean=invalid), self.assertRaises(TypeError):
                contract.execution_conditions(base, contract.OFF_CAPTURE, full_extension_shutdown=invalid)
        closeout = contract.closeout_contract()
        self.assertEqual((closeout["setting"], closeout["phase"], closeout["scope"]),
                         ("/app/fastShutdown", "app_constructor", "current_task_process_only"))
        self.assertIs(closeout["value"], False)
        self.assertIn("not guaranteed", closeout["hypothesis"])

    def test_full_shutdown_flag_is_task_only_and_requires_matching_frozen_manifest(self):
        with tempfile.TemporaryDirectory(prefix="cr12_fabric_cpu_") as temporary:
            base = Path(temporary).resolve()
            historical = "logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json"
            path = base / historical
            path.parent.mkdir(parents=True)
            path.write_text("CPU fake historical witness", encoding="utf-8")
            with patch.object(entry, "ROOT", base), patch.object(contract, "OUTPUT", base), patch.dict(os.environ, {}, clear=True):
                for role in contract.ROLES:
                    with self.subTest(fabric_role=role):
                        args = self.argument_fixture(base, role)
                        args.full_extension_shutdown = True
                        entry.validate_arguments(args)
                for mode in ({}, {"recovery_milestone": True}, {"native_recovery_milestone": True}):
                    with self.subTest(historical_mode=mode):
                        args = self.argument_fixture(base)
                        vars(args).update(fabric_intervention_milestone=False, full_extension_shutdown=True, **mode)
                        with self.assertRaisesRegex(ValueError, "Fabric task only"):
                            entry.validate_arguments(args)
                args = self.argument_fixture(base, contract.OFF_CONFIRM)
                args.full_extension_shutdown = True
                frozen = dict(profile=contract.profile_manifest(), fabric_contract=contract.fabric_contract(args.run_role),
                    closeout_recovery=contract.closeout_contract(), historical_fabric_on=dict(result_path=historical,
                        result_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
                entry.validate_fabric_frozen(args, frozen)
                for recovery in (None, {}, dict(contract.closeout_contract(), value=True),
                                 dict(contract.closeout_contract(), setting="/another/setting")):
                    with self.subTest(recovery=recovery), self.assertRaisesRegex(ValueError, "shutdown variant"):
                        entry.validate_fabric_frozen(args, dict(frozen, closeout_recovery=recovery))
                args.full_extension_shutdown = False
                with self.assertRaisesRegex(ValueError, "shutdown variant"):
                    entry.validate_fabric_frozen(args, frozen)
                entry.validate_fabric_frozen(args, dict(frozen, closeout_recovery=None))

    def test_full_shutdown_public_launcher_kwargs_and_effective_false_gate(self):
        calls = []
        returned = object()

        def launcher(args, **kwargs):
            calls.append((args, kwargs))
            return returned

        for flag in (None, False, True):
            with self.subTest(launcher_flag=flag):
                args = SimpleNamespace() if flag is None else SimpleNamespace(full_extension_shutdown=flag)
                before = dict(vars(args))
                self.assertIs(entry.launch_reference_app(launcher, args), returned)
                self.assertEqual(vars(args), before)
                self.assertEqual(calls[-1], (args, {"fast_shutdown": False} if flag is True else {}))
        tree = ast.parse(Path(entry.__file__).read_text(encoding="utf-8-sig"))
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
        calls_in_main = [node for node in ast.walk(main) if isinstance(node, ast.Call)
                         and isinstance(node.func, ast.Name) and node.func.id == "launch_reference_app"]
        self.assertEqual(len(calls_in_main), 1)
        gate = next(node for node in ast.walk(main) if isinstance(node, ast.If)
                    and isinstance(node.test, ast.Attribute) and node.test.attr == "fabric_intervention_milestone")
        code = compile(ast.Module(body=[gate], type_ignores=[]), entry.__file__, "exec")
        for effective in (False, True, None, 0, "false"):
            with self.subTest(effective_setting=effective):
                recorder = SimpleNamespace(result={}, save=lambda: None)
                namespace = dict(args=SimpleNamespace(fabric_intervention_milestone=True, full_extension_shutdown=True),
                    settings=SimpleNamespace(get=lambda key: effective), recorder=recorder,
                    ReferenceConfigurationError=entry.ReferenceConfigurationError)
                if effective is False:
                    exec(code, namespace)
                else:
                    with self.assertRaises(entry.ReferenceConfigurationError):
                        exec(code, namespace)
                self.assertIs(recorder.result["effective_app_fast_shutdown"], effective)


if __name__ == "__main__":
    unittest.main(verbosity=2)

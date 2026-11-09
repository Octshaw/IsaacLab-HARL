"""CPU/source checks for optional viewport recording; no simulator imports.

The five AST fingerprints describe the accepted b8c04d87 default execution.
Tests remove only the explicit optional recording additions before comparison.
Fake observers exercise the actual extracted hook/cleanup statements, not Kit.
"""
import argparse
import ast
import copy
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[3]
ENV = ROOT / "scripts/environments"
HOST = ENV / "_cr12_lifecycle_host.py"
COMMON = ENV / "run_cr12_single_view_capture.py"
ENTRY = ENV / "run_cr12_shared_task_handover.py"
CASE = "shared_cancel_clear_handover"


def function(path, name, class_name=None):
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    body = tree.body
    if class_name:
        body = next(n.body for n in body if isinstance(n, ast.ClassDef) and n.name == class_name)
    return copy.deepcopy(next(n for n in body if isinstance(n, ast.FunctionDef) and n.name == name))


def extracted(node, globals_=None):
    namespace = {} if globals_ is None else dict(globals_)
    node = copy.deepcopy(node)
    node.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, "<extracted recording wiring>", "exec"), namespace)
    return namespace[node.name]


def attr_calls(node, name):
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and n.func.attr == name]


class RemoveOptionalRecording(ast.NodeTransformer):
    """Remove narrowly identified optional statements; retain every business node."""
    def visit_If(self, node):
        rendered = ast.unparse(node.test)
        if "record_handover_video" in rendered:
            return [self.visit(n) for n in node.orelse]
        if rendered == "video is not None":
            return None
        return self.generic_visit(node)

    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "video":
            if ast.unparse(node.value) == "resources.get('visual_recording')":
                return None
        return self.generic_visit(node)

    def visit_Expr(self, node):
        if (isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute)
                and node.value.func.attr == "_video_boundary"):
            return None
        return self.generic_visit(node)


class FakeRecorder:
    def __init__(self, *, emit_error=False, save_error=False):
        self.result = {"business_execution_pass": True, "case_work_pass": True,
                       "classification": "BUSINESS_PASS", "work_completed": True,
                       "failures": [], "secondary_failures": []}
        self.events = []
        self.emit_error, self.save_error = emit_error, save_error

    def emit(self, event, **facts):
        if self.emit_error:
            raise OSError("diagnostic output unavailable")
        self.events.append((event, facts))

    def save(self):
        if self.save_error:
            raise OSError("diagnostic result unavailable")


class FakeVideo:
    def __init__(self, *, fail_boundary=False, fail_finish=False, ready=True):
        self.contexts = []
        self.fail_boundary, self.fail_finish, self.ready = fail_boundary, fail_finish, ready
        self.finish_timeout = None

    def before_render(self, context):
        self.contexts.append(context)
        if self.fail_boundary:
            raise RuntimeError("viewport recording error")

    after_render = before_render

    def ready_for_claim(self):
        return self.ready

    def finish(self, *, timeout_s):
        self.finish_timeout = timeout_s
        if self.fail_finish:
            raise RuntimeError("encoder error")

    def summary(self):
        return {"enabled": True, "complete": True, "status": "RECORDING_COMPLETE"}


def host_stub(video=None, *, emit_error=False):
    return SimpleNamespace(resources={} if video is None else {"visual_recording": video},
        initial={"baseline": (2, 1 / 60)}, recorder=FakeRecorder(emit_error=emit_error),
        _ordered=lambda: (SimpleNamespace(runner=SimpleNamespace(execution_phase="RETREATING_BOUND")),
                          SimpleNamespace(runner=None)), claims=[object()], deliveries=[])


def run_finally(video=None, *, save_error=False, primary=None):
    main = function(COMMON, "main")
    body = next(n.finalbody for n in main.body if isinstance(n, ast.Try) and n.finalbody)
    wrapper = ast.parse("def close(resources, recorder, app, failure):\n    pass").body[0]
    wrapper.body = copy.deepcopy(body) + [ast.Return(value=ast.Name(id="failure", ctx=ast.Load()))]
    events = []
    recorder = FakeRecorder(save_error=save_error)
    if primary is not None:
        recorder.result.update(classification="BUSINESS_FAIL", business_execution_pass=False)
    sim = SimpleNamespace(stop=lambda: events.append("stop"))
    app = SimpleNamespace(close=lambda: events.append("close"))
    resources = {"sim": sim}
    if video is not None:
        resources["visual_recording"] = video

    def cleanup(rec, exc, phase, original):
        rec.result["secondary_failures"].append({"phase": phase, "message": str(exc)})
        return original if original is not None else exc

    close = extracted(wrapper, {"phase_saved": lambda rec, event, **kw: events.append(event),
                                "cleanup_failure": cleanup})
    result = close(resources, recorder, app, primary)
    return result, recorder, events


def spectator_fixture(focal=50., horizontal=20.955, vertical=15.2908):
    calls, paths = [], []
    camera = SimpleNamespace(
        GetFocalLengthAttr=lambda: SimpleNamespace(Get=lambda: focal),
        GetHorizontalApertureAttr=lambda: SimpleNamespace(Get=lambda: horizontal),
        GetVerticalApertureAttr=lambda: SimpleNamespace(Get=lambda: vertical))
    world = {"sim": SimpleNamespace(set_camera_view=lambda **kw: calls.append(kw)),
             "stage": SimpleNamespace(GetPrimAtPath=lambda path: paths.append(path) or object())}
    pxr = SimpleNamespace(UsdGeom=SimpleNamespace(Camera=lambda prim: camera))
    return world, pxr, calls, paths


class VideoWiringTests(unittest.TestCase):
    def test_default_execution_ast_matches_accepted_business(self):
        checks = ((HOST, "CR12IntegrationHost", "reset", "aeb415881ce203a3789f495af9135d4cfd699f58932cfb34f3ec36c2fafeb002"),
                  (HOST, "CR12IntegrationHost", "_advance_physics", "6fc81d965f621e9bda08f5e8380d07f316df69530a71c79cea902fe1aeea2b86"),
                  (COMMON, None, "initialize_dual_capture_runs", "6db30ac7888b68c88169f55f8d807c85dedb65a122e19517775aebb32b10f5fd"),
                  (COMMON, None, "main", "607c36c6ce7e941415bbdda3ec875386980eee210842d1b307a5d354c6384880"),
                  (ENTRY, None, "run_shared", "72be32469df71bb5eeec74926ff53ae5c7cd0c72f78f3856a51c491cd5967b37"))
        for path, cls, name, expected in checks:
            with self.subTest(function=name):
                tree = RemoveOptionalRecording().visit(function(path, name, cls))
                actual = hashlib.sha256(ast.dump(tree, include_attributes=False).encode()).hexdigest()
                self.assertEqual(actual, expected)

    def test_cli_recording_is_off_by_default(self):
        parser = argparse.ArgumentParser()
        extracted(function(ENTRY, "configure_parser"), {"CASE": CASE})(parser)
        args = parser.parse_args(["--integration-case", CASE])
        self.assertIs(args.record_handover_video, False)
        self.assertIsNone(args.recording_ffmpeg)

    def test_cli_requires_explicit_local_encoder_only_when_enabled(self):
        validate = extracted(function(ENTRY, "validate_case"), {"CASE": CASE,
            "shared": SimpleNamespace(PROFILE_NAME="shared_m2n1", TOTAL_CONTROLLED_MAX_STEPS=13800)})
        args = SimpleNamespace(integration_case=CASE, manual_check=False,
                               record_handover_video=False, recording_ffmpeg=None)
        validate(args)
        self.assertEqual((args.motion_profile, args.physics_steps), ("shared_m2n1", 13800))
        args.recording_ffmpeg = "unexpected"
        with self.assertRaises(ValueError): validate(args)
        args.record_handover_video, args.recording_ffmpeg = True, None
        with self.assertRaises(ValueError): validate(args)
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory) / "synthetic-encoder-not-executed"
            local.write_bytes(b"CPU fixture; never executed")
            args.recording_ffmpeg = str(local)
            validate(args)
            self.assertEqual(args.recording_ffmpeg, str(local.resolve()))

    def test_hook_without_recorder_does_nothing(self):
        hook = extracted(function(HOST, "_video_boundary", "CR12IntegrationHost"))
        host = host_stub()
        hook(host, "before_render", [], setup=False)
        self.assertEqual(host.resources, {})
        self.assertEqual(host.recorder.events, [])

    def test_hook_copies_existing_clocks_and_phases(self):
        hook = extracted(function(HOST, "_video_boundary", "CR12IntegrationHost"))
        video = FakeVideo()
        host = host_stub(video)
        tick = {"step": 12, "physics_time_s": 14 / 120}
        hook(host, "before_render", [tick], setup=False)
        tick["step"] = 999
        row = video.contexts[0]
        self.assertEqual((row["global_step"], row["physics_step"], row["render_index"]), (12, 14, 6))
        self.assertEqual(row["simulation_time"], 14 / 120)
        self.assertEqual(row["robot_phases"], ["RETREATING_BOUND", "IDLE_HOLD"])
        self.assertEqual((row["claim_count"], row["delivery_count"]), (1, 0))

    def test_setup_hook_uses_setup_phase_without_claim(self):
        hook = extracted(function(HOST, "_video_boundary", "CR12IntegrationHost"))
        video = FakeVideo()
        host = host_stub(video)
        host.claims = []
        hook(host, "after_render", [{"step": 4, "physics_time_s": .05}], setup=True)
        self.assertEqual(video.contexts[0]["robot_phases"], ["SETUP_HOLD", "SETUP_HOLD"])
        self.assertEqual(video.contexts[0]["claim_count"], 0)

    def test_observer_failure_is_sticky_and_preserves_business(self):
        hook = extracted(function(HOST, "_video_boundary", "CR12IntegrationHost"))
        video, tick = FakeVideo(fail_boundary=True), [{"step": 4, "physics_time_s": .05}]
        host = host_stub(video)
        hook(host, "before_render", tick, setup=False)
        hook(host, "after_render", tick, setup=False)
        self.assertEqual(len(video.contexts), 1)
        self.assertIn("visual_recording_hook_failure", host.resources)
        self.assertTrue(host.recorder.result["business_execution_pass"])
        self.assertEqual(host.recorder.result["failures"], [])

    def test_observer_diagnostic_emit_failure_does_not_escape(self):
        hook = extracted(function(HOST, "_video_boundary", "CR12IntegrationHost"))
        host = host_stub(FakeVideo(fail_boundary=True), emit_error=True)
        hook(host, "before_render", [{"step": 4, "physics_time_s": .05}], setup=False)
        self.assertIn("visual_recording_hook_failure", host.resources)
        self.assertEqual(host.recorder.result["classification"], "BUSINESS_PASS")

    def test_hooks_bracket_only_original_render(self):
        method = function(HOST, "_advance_physics", "CR12IntegrationHost")
        self.assertEqual(len(attr_calls(method, "step")), 1)
        self.assertEqual(len(attr_calls(method, "render")), 1)
        self.assertFalse(attr_calls(method, "update"))
        render_branch = next(n for n in ast.walk(method) if isinstance(n, ast.If)
                             and ast.unparse(n.test) == "rendered")
        statements = [ast.unparse(n) for n in render_branch.body]
        at = next(i for i, text in enumerate(statements) if text == "self.scene['sim'].render()")
        self.assertIn("_video_boundary('before_render'", statements[at - 1])
        self.assertIn("_video_boundary('after_render'", statements[at + 1])
        hook = function(HOST, "_video_boundary", "CR12IntegrationHost")
        for forbidden in ("step", "render", "update", "poll_snapshot", "begin_capture", "request_off"):
            self.assertFalse(attr_calls(hook, forbidden))

    def test_first_claim_requires_setup_frame_without_waiting(self):
        node = function(ENTRY, "run_shared")
        outer = next(n for n in node.body if isinstance(n, ast.Try))
        gate = next(n for n in outer.body if isinstance(n, ast.If)
                    and "record_handover_video" in ast.unparse(n.test))
        reset = next(n for n in outer.body if isinstance(n, ast.Expr)
                     and ast.unparse(n) == "facade.reset()")
        loop = next(n for n in outer.body if isinstance(n, ast.While))
        self.assertLess(outer.body.index(reset), outer.body.index(gate))
        self.assertLess(outer.body.index(gate), outer.body.index(loop))
        self.assertFalse(any(isinstance(n, (ast.While, ast.For, ast.AsyncFor)) for n in ast.walk(gate)))
        wrapper = ast.parse("def preclaim(args, resources, recorder, host):\n    pass").body[0]
        wrapper.body = [gate]

        class CheckError(RuntimeError):
            def __init__(self, category, message):
                super().__init__(message)
                self.category = category

        check = extracted(wrapper, {"DriveCheckError": CheckError})
        for video, failure in ((None, None), (FakeVideo(ready=False), None), (FakeVideo(), {"error": "broken"})):
            resources = {"visual_recording": video}
            if failure: resources["visual_recording_hook_failure"] = failure
            with self.subTest(video=video, failure=failure):
                rec = FakeRecorder()
                with self.assertRaises(CheckError) as caught:
                    check(SimpleNamespace(record_handover_video=True), resources, rec, SimpleNamespace(setup_ticks=221))
                self.assertEqual(caught.exception.category, "recording_preclaim")
                self.assertFalse(rec.result["visual_recording_ready_at_first_claim"])
        rec = FakeRecorder()
        check(SimpleNamespace(record_handover_video=True), {"visual_recording": FakeVideo()}, rec,
              SimpleNamespace(setup_ticks=221))
        self.assertTrue(rec.result["visual_recording_ready_at_first_claim"])

    def test_fixed_spectator_padded_bounds_fit_narrow_existing_fov(self):
        import itertools
        import numpy as np
        world, pxr, calls, paths = spectator_fixture()
        rec = FakeRecorder()
        with mock.patch.dict(sys.modules, {"pxr": pxr}):
            extracted(function(COMMON, "_set_recording_view"))(world, rec)
        self.assertEqual(set(paths), {"/OmniverseKit_Persp"})
        self.assertEqual(len(calls), 2)  # Both are initialization-only; no update/render/physics API exists.
        record = rec.result["visual_recording_view"]
        self.assertTrue(record["fixed_for_entire_task"])
        eye, target = np.asarray(record["eye"]), np.asarray(record["target"])
        self.assertGreater(np.linalg.norm(target-eye), np.linalg.norm(np.asarray(calls[0]["target"])-calls[0]["eye"]))
        forward = (target-eye)/np.linalg.norm(target-eye)
        right = np.cross(forward, [0., 0., 1.]); right /= np.linalg.norm(right)
        up = np.cross(right, forward)
        points = np.asarray(list(itertools.product(*record["padded_visual_bounds"]))) - eye
        depth = points @ forward
        self.assertTrue(np.all(depth > 0))
        tan_h = record["horizontal_aperture"] / (2*record["focal_length"])
        tan_v = min(record["vertical_aperture"], record["horizontal_aperture"]*720/1280) / (2*record["focal_length"])
        self.assertTrue(np.all(np.abs(points @ right) < depth*tan_h))
        self.assertTrue(np.all(np.abs(points @ up) < depth*tan_v))

    def test_invalid_spectator_optics_fail_closed(self):
        apply_view = extracted(function(COMMON, "_set_recording_view"))
        for key in ("focal", "horizontal", "vertical"):
            for bad in (0., -1., float("nan"), float("inf")):
                with self.subTest(field=key, value=bad):
                    world, pxr, calls, _ = spectator_fixture(**{key: bad})
                    with mock.patch.dict(sys.modules, {"pxr": pxr}):
                        with self.assertRaises(ValueError): apply_view(world, FakeRecorder())
                    self.assertLessEqual(len(calls), 1)

    def test_finally_disabled_keeps_stop_close(self):
        failure, rec, events = run_finally()
        self.assertIsNone(failure)
        self.assertNotIn("visual_recording", rec.result)
        self.assertLess(events.index("stop"), events.index("close"))

    def test_encoder_close_failure_preserves_business_and_shutdown(self):
        video = FakeVideo(fail_finish=True)
        failure, rec, events = run_finally(video)
        self.assertIsNone(failure)
        self.assertEqual(video.finish_timeout, 10.)
        self.assertEqual(rec.result["visual_recording"]["status"], "RECORDING_FAILED")
        self.assertTrue(rec.result["business_execution_pass"])
        self.assertLess(events.index("stop"), events.index("close"))

    def test_video_result_save_failure_cannot_skip_shutdown(self):
        primary = RuntimeError("original business failure")
        failure, rec, events = run_finally(FakeVideo(), save_error=True, primary=primary)
        self.assertIs(failure, primary)
        self.assertIn("stop", events)
        self.assertIn("close", events)
        self.assertEqual(rec.result["classification"], "BUSINESS_FAIL")


if __name__ == "__main__":
    unittest.main()

"""SYNTHETIC CPU checks of the real narrow Camera ports; no Kit or rendering."""
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import _cr12_camera_mount as mount
import _cr12_pose_control as pc
from test_cr12_camera_capture import capture, runtime_fixture, event


class HoldCameraCaptureTests(unittest.TestCase):
    def make_capture(self):
        runtime = runtime_fixture()
        owner = capture.OwnedCameraCapture.prepare('/World/CR12/link_6/SingleViewCamera', (4, 3),
            runtime=runtime, integration_mode=True, max_requests=1, mobile_single_request=True,
            track_global_render_opportunities=True)
        owner.initialize_off()
        owner.begin_capture(dict(goal_id='g', attempt_id='a', capture_id='c'), {})
        runtime.stream.emit(event())
        owner.mark_snapshot_accepted(dict(goal_id='g', attempt_id='a', capture_id='c'))
        runtime.source_now = Fraction(52, 10)
        owner.request_off()
        return runtime, owner

    def test_one_outer_cannot_replay_many_global_notifications(self):
        runtime, owner = self.make_capture()
        for n in range(1, 31):
            runtime.stream.emit(event('/Viewport', 1000+n, Fraction(52, 10)))
        first = owner.observe_close_at_outer(1)
        self.assertEqual(first['opportunity_count'], 1)
        self.assertEqual(first['render_opportunity']['discarded_candidates'], 29)
        self.assertEqual(owner.observe_close_at_outer(1)['opportunity_count'], 1)
        self.assertFalse(owner.observe_close_at_outer(1)['render_opportunity']['consumed'])
        self.assertEqual(owner.observe_close_at_outer(2)['opportunity_count'], 1)
        self.assertFalse(owner.observe_close_at_outer(2)['render_opportunity']['consumed'])
        with self.assertRaises(capture.CameraCaptureError):
            owner.observe_close(True)
        with self.assertRaises(capture.CameraCaptureError):
            owner.observe_close_at_outer(0)
        self.assertEqual(len([ref() for ref in runtime.stream.subscriptions if ref() is not None]), 1)
        owner.release()

    def test_off_quiet_uses_real_tokens_and_late_owned_output_revokes_it(self):
        runtime, owner = self.make_capture()
        raw = owner.peek_retained_snapshot()['snapshot']['rgba'].copy()
        for n in range(1, 36):
            runtime.stream.emit(event('/Viewport', 1000+n, Fraction(52, 10)))
            runtime.stream.emit(event('/AnotherExistingProduct', 1000+n, Fraction(52, 10)))
            if n == 29:
                runtime.stream.emit(event(frame=104, source_time=Fraction(51, 10)))
            close = owner.observe_close_at_outer(n)
            if n == 30:
                self.assertFalse(close['confirmed'])
                self.assertEqual(close['quiet_opportunities'], 1)
        self.assertTrue(close['confirmed'])
        self.assertEqual((close['opportunity_count'], close['quiet_opportunities']), (35, 6))
        self.assertEqual(owner.global_render_summary()['duplicate_highest_notifications'], 35)
        runtime.stream.emit(event(frame=105, source_time=Fraction(51, 10)))
        self.assertFalse(owner.observe_close_at_outer(35)['confirmed'])
        np.testing.assert_array_equal(owner.peek_retained_snapshot()['snapshot']['rgba'], raw)
        self.assertEqual(owner.summary()['errors'][0]['category'], 'camera_output_after_confirmed_off')
        owner.release()

    def test_pre_off_baseline_old_time_and_late_frames_never_count(self):
        runtime, owner = self.make_capture()
        baseline = owner.summary()['off']['global_render_baseline']
        self.assertEqual((baseline['stage_id'], baseline['source_frame']), (7, 101))
        runtime.stream.emit(event('/Viewport', 102, Fraction(51, 10)))
        self.assertEqual(owner.observe_close_at_outer(1)['opportunity_count'], 0)
        runtime.stream.emit(event('/Viewport', 101, Fraction(52, 10)))
        self.assertEqual(owner.observe_close_at_outer(2)['opportunity_count'], 0)
        runtime.stream.emit(event('/Viewport', 103, Fraction(52, 10)))
        self.assertEqual(owner.observe_close_at_outer(3)['opportunity_count'], 1)
        self.assertEqual(owner.observe_close_at_outer(4)['opportunity_count'], 1)
        owner.release()

    def test_stage_and_highest_frame_clock_failures_are_sticky(self):
        for wrong_stage in (False, True):
            with self.subTest(wrong_stage=wrong_stage):
                runtime, owner = self.make_capture()
                runtime.stream.emit(event('/Viewport', 200, Fraction(52, 10)))
                if wrong_stage:
                    runtime.context.get_stage_id = lambda: 8
                runtime.stream.emit(event('/Viewport', 200, Fraction(53, 10)))
                self.assertTrue(owner.summary()['close_evidence_errors'])
                self.assertFalse(owner.summary()['off']['confirmed'])
                if wrong_stage:
                    with self.assertRaises(capture.CameraCaptureError):
                        owner.observe_close_at_outer(1)
                else:
                    self.assertFalse(owner.observe_close_at_outer(1)['confirmed'])
                owner.release()

    def test_mode_is_explicit_and_old_boolean_opportunities_unchanged(self):
        runtime = runtime_fixture()
        with self.assertRaises(ValueError):
            capture.OwnedCameraCapture.prepare('/Camera', runtime=runtime,
                track_global_render_opportunities=True)
        owner = capture.OwnedCameraCapture.prepare('/Camera', (4, 3), runtime=runtime)
        owner.initialize_off()
        owner.request_off()
        for _ in range(30):
            close = owner.observe_close(True)
        self.assertTrue(close['confirmed'])
        self.assertIsNone(owner.global_render_summary())
        owner.release()


class HoldCameraMountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = mount.resolve_virtual_mount(ROOT / 'source/isaaclab_tasks/isaaclab_tasks/direct/'
            'scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf')

    def test_camera_only_authors_original_mount_and_optics_without_fixture(self):
        calls = []
        prim = SimpleNamespace(HasAPI=lambda schema: False)
        class Camera:
            def GetPrim(self): return prim
            def __getattr__(self, name):
                if name.startswith('Create'):
                    return lambda value: calls.append((name, value))
                raise AttributeError(name)
        def define(stage, path):
            calls.append(('Camera.Define', path))
            return Camera()
        pxr = SimpleNamespace(Gf=SimpleNamespace(Vec2f=lambda *x: x),
            UsdGeom=SimpleNamespace(GetStageMetersPerUnit=lambda stage: 1.,
                                    Camera=SimpleNamespace(Define=define)),
            UsdPhysics=SimpleNamespace(MassAPI=object(), RigidBodyAPI=object(), CollisionAPI=object()))
        stage = SimpleNamespace(GetPrimAtPath=lambda path: SimpleNamespace(IsValid=lambda: False))
        with (patch.dict(sys.modules, {'pxr': pxr}), patch.object(mount, '_author_transform') as author,
                patch.object(mount, '_create_fixture', side_effect=AssertionError('fixture forbidden'))):
            result = mount.create_camera_only(stage, {'body_paths': {'link_6': '/World/R/link_6'}}, self.config)
        self.assertEqual(result['camera_prim'], '/World/R/link_6/SingleViewCamera')
        self.assertNotIn('fixture_prim', result)
        self.assertEqual(len([x for x in calls if x[0] == 'Camera.Define']), 1)
        np.testing.assert_array_equal(author.call_args.args[1], mount.usd_camera_transform(self.config.t_ec))
        self.assertEqual(dict(calls)['CreateProjectionAttr'], 'perspective')
        self.assertAlmostEqual(dict(calls)['CreateHorizontalApertureAttr'], .36)
        self.assertEqual(dict(calls)['CreateClippingRangeAttr'], (.01, 10.))

    def test_engine_lineage_keeps_independent_actual_and_old_fabric_default(self):
        link = np.eye(4)
        actual = self.config.t_ec.copy()
        camera = SimpleNamespace(prim_path='/World/R/link_6/SingleViewCamera',
            get_world_pose=lambda **kwargs: pc.pose_to_wxyz(actual))
        lineage = [dict(prim=camera.prim_path, fabric_world=False, fabric_local=False,
                        source='USD_LOCAL_PARENT', usd_prim_valid=True, parent='/World/R/link_6')]
        with patch.object(mount, '_camera_transform_lineage', return_value=lineage):
            with self.assertRaisesRegex(ValueError, 'Fabric world'):
                mount.actual_camera_pose(camera, link, self.config, clock=(1, .01), phase='SYNTHETIC')
            result = mount.actual_camera_pose(camera, link, self.config, clock=(1, .01), phase='SYNTHETIC',
                publication_mode='engine_published', expected_camera_prim_path=camera.prim_path)
            self.assertTrue(result['pass'])
            self.assertEqual(result['transform_lineage'][0]['source'], 'USD_LOCAL_PARENT')
            actual[0, 3] += .01
            with self.assertRaisesRegex(ValueError, 'mount mismatch'):
                mount.actual_camera_pose(camera, link, self.config, clock=(1, .01), phase='SYNTHETIC',
                    publication_mode='engine_published', expected_camera_prim_path=camera.prim_path)
            with self.assertRaisesRegex(ValueError, 'identity'):
                mount.actual_camera_pose(camera, link, self.config, clock=(1, .01), phase='SYNTHETIC',
                    publication_mode='engine_published', expected_camera_prim_path='/Other')

    def test_actual_lineage_reader_traces_installed_branch_order_without_publication(self):
        path = '/World/R/link_6/SingleViewCamera'
        class Prim:
            def __init__(self, value): self.path = value
            def IsValid(self): return bool(self.path)
            def GetPath(self): return self.path
            def GetParent(self): return Prim(self.path.rsplit('/', 1)[0] or '/')
        calls = []
        def get_prim(value, fabric):
            calls.append((value, fabric))
            return Prim(value)
        def xform(prim):
            return SimpleNamespace(HasWorldXform=lambda: prim.path == '/World',
                                   HasLocalXform=lambda: prim.path == '/World/R/link_6')
        injected = {'usdrt': SimpleNamespace(Rt=SimpleNamespace(Xformable=xform)),
                    'isaacsim.core.utils.prims': SimpleNamespace(get_prim_at_path=get_prim)}
        camera = SimpleNamespace(prim_path=path, prim=Prim(path))
        with patch.dict(sys.modules, injected):
            lineage = mount._camera_transform_lineage(camera, engine_published=True)
        self.assertEqual([row['source'] for row in lineage],
            ['USD_LOCAL_PARENT', 'FABRIC_LOCAL_PARENT', 'USD_LOCAL_PARENT', 'FABRIC_WORLD'])
        self.assertEqual([row['prim'] for row in lineage],
            [path, '/World/R/link_6', '/World/R', '/World'])
        self.assertEqual(len(calls), 8)


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""No App/native operations: real config/stop/entry code with explicit fake ports."""
import copy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import observe_cr12_shared_gui as launch
import _cr12_gui_observation as gui
import _cr12_private_user_config as private
import run_cr12_shared_speed_margin as entry
import run_cr12_carrier_transfer as platform
from test_cr12_fixed5s_fixture import fixed5s_fixture


class Recorder:
    def __init__(self): self.result={};self.saves=0
    def save(self): self.saves+=1


class GuiObservationTests(unittest.TestCase):
    def test_camera_light_uses_installed_mode_and_records_readback(self):
        values={'/rtx/useViewLightingMode':False,'stage_mode':'stage'};calls=[]
        def apply(mode):
            calls.append(mode);values.update({'/rtx/useViewLightingMode':True,'stage_mode':mode})
            return True,mode,'stage'
        result=gui.set_camera_light(SimpleNamespace(get=values.get),apply=apply,mode_key='stage_mode')
        self.assertEqual(calls,['camera'])
        self.assertTrue(result['actual_useViewLightingMode'])
        self.assertEqual(result['actual_stage_mode'],'camera')
        self.assertFalse(result['previous_useViewLightingMode'])

    def test_media_real_cpu_encoder_and_explicit_sampled_time(self):
        from _cr12_gui_media import ViewportMedia,WIDTH,HEIGHT,FFMPEG
        import subprocess
        with tempfile.TemporaryDirectory() as directory:
            media=ViewportMedia(directory);media.start_encoder()
            for i in range(4):
                data=bytes((20+i*40,90,160,255))*(WIDTH*HEIGHT)
                media.queue.put((data,{'request':{'wall_unix_s':100+i*2,'clock':{'post_count':i}}}))
            result=media.finish()
            self.assertEqual(result['encoder_exit_code'],0)
            self.assertEqual(result['encoded'],4);self.assertEqual(result['duration_s'],.4)
            rows=[json.loads(line) for line in (media.output/'frames.jsonl').read_text().splitlines()]
            self.assertEqual([r['video_pts_s'] for r in rows],[0,.1,.2,.3])
            self.assertEqual(rows[-1]['request']['wall_unix_s'],106)
            self.assertTrue((media.output/'startup.png').is_file())
            decoded=subprocess.run([str(FFMPEG),'-v','error','-i',str(media.output/'viewport_sampled.mp4'),
                '-f','null','-'],capture_output=True)
            self.assertEqual(decoded.returncode,0,decoded.stderr)

    def test_media_schedules_existing_viewport_only_and_throttles(self):
        import _cr12_gui_media as media_module
        with tempfile.TemporaryDirectory() as directory:
            media=media_module.ViewportMedia(directory)
            media.worker=SimpleNamespace(is_alive=lambda:True)
            media.viewport=SimpleNamespace(camera_path='/OmniverseKit_Persp')
            media.runtime=SimpleNamespace(clock=lambda:{'post_count':2},_business_started=True,
                bridge=SimpleNamespace(counts={'completion_count':0}),slots=[])
            scheduled=[]
            with patch.object(media_module,'_kit_scheduler',side_effect=lambda *args:scheduled.append(args)), \
                 patch.object(media_module.time,'monotonic',return_value=100):
                media.tick();media.tick()
                self.assertEqual(len(scheduled),1)
                scheduled[0][3](RuntimeError('CPU fake unavailable frame'))
                media.tick() # same wall instant, no extra request or update
                self.assertEqual(len(scheduled),1)
            self.assertEqual(media.state['dropped'],1)
            self.assertEqual(media.state['encoded'],0)

    def test_spectator_camera_api_changes_only_default_view_once(self):
        calls=[];viewport=SimpleNamespace(camera_path='initial')
        class CameraState:
            def __init__(self, *, camera_path, viewport):
                self.position_world=self.target_world=[]
                calls.append(('camera',camera_path))
            def set_position_world(self,value,rotate):
                self.position_world=value;calls.append(('eye',list(value),rotate))
            def set_target_world(self,value,rotate):
                self.target_world=value;calls.append(('target',list(value),rotate))
        fake_modules={'pxr':SimpleNamespace(Gf=SimpleNamespace(Vec3d=lambda *v:v),
                UsdGeom=SimpleNamespace(Camera='FAKE_CAMERA_TYPE')),
            'omni.kit.viewport.utility':SimpleNamespace(get_active_viewport=lambda:viewport),
            'omni.kit.viewport.utility.camera_state':SimpleNamespace(ViewportCameraState=CameraState)}
        stage=SimpleNamespace(GetPrimAtPath=lambda path:SimpleNamespace(IsA=lambda kind:True))
        with patch.dict(sys.modules,fake_modules):
            result=gui.set_initial_view(stage,SimpleNamespace(get=lambda key:True))
        self.assertEqual(viewport.camera_path,'/OmniverseKit_Persp')
        self.assertEqual(len(calls),3);self.assertEqual(result['status'],'SET_ONCE')
        self.assertFalse(result['lighting_changed'])
        self.assertNotIn('SingleViewCamera',str(calls))

    def test_operator_request_is_invocation_bound_and_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            group=launch.fresh_group(Path(directory));(group/'attempt_01').mkdir()
            with redirect_stdout(io.StringIO()):
                self.assertTrue(launch.request_stop(group))
                before=(group/'attempt_01'/gui.STOP_FILE).read_bytes()
                self.assertFalse(launch.request_stop(group))
            self.assertEqual(before,(group/'attempt_01'/gui.STOP_FILE).read_bytes())
            self.assertEqual(json.loads(before)['attempt_path'],str((group/'attempt_01').resolve()))

    def test_fresh_groups_and_private_writeback_never_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory);source=parent/'source.json'
            launch.save(source,dict(persistent=dict(app=dict(window=dict(width=-1,height=-1,maximized=True)),
                simulation=dict(minFrameRate=60))))
            before=source.read_bytes()
            first=launch.fresh_group(parent);second=launch.fresh_group(parent)
            a=first/'attempt_01/private_config/user.config.json'
            b=second/'attempt_01/private_config/user.config.json'
            private.prepare(source,a)
            a.write_text('{"user_changed":true}',encoding='utf-8')
            old=a.read_bytes()
            meta,_,tree=private.prepare(source,b)
            self.assertNotEqual(first,second)
            self.assertEqual(a.read_bytes(),old);self.assertEqual(source.read_bytes(),before)
            self.assertEqual(tree['persistent']['simulation']['minFrameRate'],60)
            self.assertTrue(meta['source_unchanged'])
            with self.assertRaises(FileExistsError): private.prepare(source,a)

    def test_prepare_and_run_commands_use_same_new_frozen_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            group=launch.fresh_group(Path(directory))
            prepare=launch.supervisor_command(group,prepare=True)
            run=launch.supervisor_command(group,prepare=False)
            self.assertEqual(prepare[:len(run)],run)
            self.assertIn('--prepare',prepare);self.assertNotIn('--prepare',run)
            self.assertIn(str(group/'repro/preflight_input.json'),prepare)
            self.assertEqual(run[run.index('--attempt')+1],'1')
            self.assertIn(launch.SUPERVISOR,run)

    def test_pre_app_failure_output_and_exit_saved_without_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            group=launch.fresh_group(Path(directory));calls=[]
            def fake_popen(command,**kwargs):
                calls.append((command,kwargs))
                return SimpleNamespace(stdout=io.StringIO('Traceback: configuration failure\n'),
                    poll=lambda:7,wait=lambda:7)
            output=io.StringIO()
            with redirect_stdout(output):
                code=launch.run_command(['fake_no_process'],group,phase='prepare',popen=fake_popen)
            self.assertEqual(code,7);self.assertEqual(len(calls),1)
            self.assertIn('Traceback: configuration failure',output.getvalue())
            self.assertEqual(json.loads((group/'prepare_exit.json').read_text())['exit_code'],7)
            self.assertEqual(calls[0][1]['stderr'],launch.subprocess.STDOUT)

    def test_real_stop_latch_retains_prior_error_and_never_completes_tasks(self):
        for prior in (False,True):
            with self.subTest(prior_error=prior):
                fixture,_=fixed5s_fixture()
                try:
                    runtime=fixture.runtime
                    if prior: runtime.abort('existing physical error',category='PHYSICS_GUARD')
                    old=copy.deepcopy(runtime.first_failure)
                    group=runtime.output_dir.parent
                    # Fixture outputs are isolated CPU directories, not an owned run.
                    launch.save(runtime.output_dir/gui.STOP_FILE,dict(attempt_path=str(runtime.output_dir.resolve()),
                        reason='CPU_OPERATOR_REQUEST'))
                    recorder=Recorder();observer=gui.Observation(runtime.output_dir,recorder)
                    self.assertFalse(observer.poll_stop(runtime));self.assertTrue(observer.poll_stop(runtime))
                    self.assertTrue(runtime._target_closed)
                    self.assertTrue(runtime.failed_closeout_enabled)
                    self.assertTrue(runtime._failure_stop_intent_announced)
                    self.assertFalse(runtime._complete)
                    self.assertEqual(runtime.first_failure['category'],'PHYSICS_GUARD' if prior else gui.STOP_CATEGORY)
                    if prior: self.assertEqual(runtime.first_failure,old)
                    self.assertEqual(recorder.result['operator_stop']['prior_first_failure'],old)
                finally: fixture.close()

    def test_two_roots_apply_seal_before_views_without_touching_carrier(self):
        order=[]
        class Overlay:
            def __init__(self,stage,mapping): self.root=mapping['root']
            def apply(self,**kwargs):
                self.assert_before=kwargs['before_first_physics_initialization'];order.append(('apply',self.root))
            def seal_before_physics_initialization(self):
                order.append(('seal',self.root))
                return dict(pass_=True,collision_leaves_invisible=10,visuals_visible=10)
        helper=SimpleNamespace(inspect_preinit_mapping=lambda stage,root,urdf:dict(root=root),
            CollisionVisualOverride=Overlay,physical_snapshot=lambda stage,root:dict(root=root,physics='unchanged'))
        runtime=SimpleNamespace(_identity_check=lambda:dict(playing=False,stage_id=1,stage='FAKE_STAGE'),
            clock=lambda:dict(pre_count=0,post_count=0,pending=0),_armed=False,
            simulation_view_creations=0,source_calls={'tensor_start':0},sim_view=None,native=None)
        demo=SimpleNamespace(sim=None,_movingRB=None)
        result=gui.apply_display(None,demo,runtime,helper=helper)
        self.assertEqual(order,[(action,root) for root in gui.ROOTS for action in ('apply','seal')])
        self.assertEqual(len(demo._gui_visual_overrides),2)
        self.assertTrue(all(row['physical_snapshot_equal'] for row in result['robots']))
        self.assertNotIn('Carrier',str(order))
        runtime._armed=True
        with self.assertRaises(ValueError): gui.apply_display(None,demo,runtime,helper=helper)
        self.assertEqual(len(order),4)

    def test_real_entry_opt_in_and_original_default_wiring(self):
        args=SimpleNamespace(output_dir=Path('CPU_ONLY'))
        for selected in (False,True):
            frozen={'gui_observation':gui.manifest()} if selected else {}
            captured=[]
            def fake_platform(*args,**kwargs): captured.append(kwargs)
            with patch.object(platform,'run_candidate',side_effect=fake_platform):
                entry.run_shared(args,frozen,Recorder(),None,{})
            self.assertEqual(len(captured),1)
            self.assertEqual('main_update_hook' in captured[0],selected)
            if selected:
                self.assertIsInstance(captured[0]['main_update_hook'].__self__,gui.Observation)
            else:
                from _cr12_multi_robot_runtime import make_source_class,preplay_hook
                self.assertIs(captured[0]['source_class_factory'],make_source_class)
                self.assertIs(captured[0]['preplay_hook'],preplay_hook)

    def test_summary_separates_requested_stop_real_error_and_closeout(self):
        with tempfile.TemporaryDirectory() as directory:
            group=launch.fresh_group(Path(directory));attempt=group/'attempt_01';attempt.mkdir()
            launch.save(attempt/gui.STOP_FILE,dict(attempt_path=str(attempt.resolve())))
            launch.save(attempt/'result.json',dict(operator_stop={'observed':True},runtime=dict(
                first_failure={'category':'PHYSICS_GUARD','message':'earlier'},
                multi_robot={'business':{'counts':{'completion_count':1,'terminal_ack_count':0}}})))
            launch.save(attempt/'supervisor_result.json',dict(advance_allowed=False,resource_closeout_pass=True,
                supervisor_exit_code=1,forced_termination_any=False))
            with redirect_stdout(io.StringIO()): launch.summarize(group)
            result=json.loads((group/'observation_summary.json').read_text())
            self.assertFalse(result['operator_was_primary']);self.assertFalse(result['business_complete'])
            self.assertEqual(result['original_first_failure']['category'],'PHYSICS_GUARD')
            self.assertTrue(result['resource_closeout_pass']);self.assertEqual(result['supervisor_exit_code'],1)


if __name__=='__main__': unittest.main()

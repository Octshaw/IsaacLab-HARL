"""Opt-in shared CR12 display and operator-stop ports; no native imports on load."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import time

ROOTS = ('/World/CR12_0', '/World/CR12_1')
STOP_FILE = 'operator_stop_request.json'
STOP_CATEGORY = 'OPERATOR_STOP_REQUESTED'
SOURCES = {'scripts/environments/' + name for name in (
    'observe_cr12_shared_gui.py', '_cr12_gui_observation.py', '_cr12_gui_preparation.py',
    '_cr12_visual_geometry.py', '_cr12_visual_source.py', '_cr12_gui_media.py', '_cr12_visual_recording.py')}
TEST = 'source/isaaclab_tasks/test/test_cr12_gui_observation.py'


def manifest(profile=None):
    value=dict(schema='cr12_shared_gui_observation_v1', robot_roots=list(ROOTS),
        collision_display='accepted_preinit_apply_seal_once',
        spectator_camera='/OmniverseKit_Persp', eye=[5., -6., 4.6], target=[.4, 0., 1.5],
        lighting='CAMERA_LIGHT_ONCE_VIA_INSTALLED_UI_API',
        media='EXISTING_VIEWPORT_1280x720_MAX_2HZ_WALL_ENCODED_10FPS', operator_stop_file=STOP_FILE,
        operator_stop_category=STOP_CATEGORY, automatic_retry=False)
    from _cr12_demo_spec import PROFILE
    if profile==PROFILE:
        value.update(scenario=profile,eye=[5.5,-6.5,5.],target=[.25,.2,1.75])
    return value


def apply_display(stage, demo, runtime, *, helper=None):
    """Reuse accepted metadata/leaf selection, before either native view exists."""
    from _cr12_sleep_off_override import capture_timing, _timing
    from _cr12_transport_envelope import DEFAULT_URDF
    if helper is None:
        import _cr12_visual_geometry as helper
    timing = capture_timing(runtime, demo, phase='SOURCE_CREATE_GUI_DISPLAY')
    _timing(timing)  # Same pre-init contract already used by this source's sleep override.
    mappings = [helper.inspect_preinit_mapping(stage, root, DEFAULT_URDF) for root in ROOTS]
    overrides = [helper.CollisionVisualOverride(stage, mapping) for mapping in mappings]
    demo._gui_visual_overrides = overrides
    rows = []
    for root, overlay in zip(ROOTS, overrides):
        before = helper.physical_snapshot(stage, root)
        overlay.apply(before_first_physics_initialization=True)
        after = helper.physical_snapshot(stage, root)
        if before != after:
            overlay.revoke()  # Still pre-init/unsealed; retain original physics.
            raise ValueError('Visual helper changed composed physics')
        rows.append(dict(root=root, physical_snapshot_equal=True,
            **overlay.seal_before_physics_initialization()))
    # Strong references last for the whole scene; no live revoke/reapply/cleanup.
    return dict(status='APPLIED_PREINIT', timing=timing, robots=rows,
        carrier_visibility='UNCHANGED_SEPARATE_GEOMETRY',
        rendering_scope='Stage visibility affects viewport AND scan-camera rendering')


def set_initial_view(stage, settings, configuration=None):
    """One spectator-only update. Does not create camera/render products or lights."""
    from pxr import Gf, UsdGeom
    from omni.kit.viewport.utility import get_active_viewport
    from omni.kit.viewport.utility.camera_state import ViewportCameraState
    viewport = get_active_viewport()
    configuration=configuration or manifest()
    path = configuration['spectator_camera']
    if viewport is None or not stage.GetPrimAtPath(path).IsA(UsdGeom.Camera):
        return dict(status='UNAVAILABLE_USE_MANUAL_PERSPECTIVE')
    viewport.camera_path = path
    state = ViewportCameraState(camera_path=path, viewport=viewport)
    state.set_position_world(Gf.Vec3d(*configuration['eye']), True)
    state.set_target_world(Gf.Vec3d(*configuration['target']), True)
    return dict(status='SET_ONCE', camera=path, eye=list(state.position_world),
        target=list(state.target_world), lighting_changed=False,
        guide_display=settings.get('/persistent/app/hydra/displayPurpose/guide'))


def stage_display_readback(stage):
    """Small actual Stage readback; never guesses geometry identity from a screenshot."""
    from _cr12_visual_geometry import display_state
    records=[]
    for root in ROOTS:
        for suffix in ('/agv/visuals/agv_visual/mesh','/agv/collisions/agv_collision/mesh',
                       '/link_6/visuals/scanner_visual/mesh','/link_6/collisions/scanner_collision/mesh',
                       'Carrier/Collision'):
            path=root+suffix; prim=stage.GetPrimAtPath(path)
            row=dict(path=path,exists=bool(prim))
            if prim:
                row.update(type=prim.GetTypeName(),**display_state(prim))
                if prim.GetTypeName()=='Cube': row['size']=prim.GetAttribute('size').Get()
            records.append(row)
    return records


def set_camera_light(settings, *, apply=None, mode_key=None):
    """Exactly the installed Camera Light action, once; no new rig or material."""
    if apply is None:
        from omni.kit.viewport.utility import get_active_viewport
        from omni.kit.viewport.menubar.lighting.actions import _set_lighting_mode
        from omni.kit.viewport.menubar.lighting.utility import _make_light_mode_setting_key
        viewport=get_active_viewport()
        mode_key=_make_light_mode_setting_key(viewport.usd_context)
        apply=lambda mode:_set_lighting_mode(mode,viewport=viewport)
    previous=settings.get('/rtx/useViewLightingMode')
    result=apply('camera')
    return dict(requested='camera',api_result=list(result),previous_useViewLightingMode=previous,
        actual_useViewLightingMode=settings.get('/rtx/useViewLightingMode'),
        stage_mode_key=mode_key,actual_stage_mode=settings.get(mode_key),
        scope='Renderer lighting including scan images; not viewport-only',applied_once=True)


class Observation:
    def __init__(self, output, recorder, configuration=None):
        self.configuration=configuration or manifest()
        self.output, self.recorder = Path(output), recorder
        self.stop_seen = False
        self.media = None

    def source_factory(self, original):
        observation = self
        def factory(base, runtime):
            original_class = original(base, runtime)
            class ObservedDemo(original_class):
                def create(self, stage):
                    super().create(stage)
                    try:
                        record = apply_display(stage, self, runtime)
                    except Exception as exc:
                        # Optional display identity problems do not become a new
                        # physics admission gate. Original helper rolls back failed apply.
                        record = dict(status='DISPLAY_NOT_ESTABLISHED', type=type(exc).__name__, message=str(exc))
                    try: record['stage_readback']=stage_display_readback(stage)
                    except Exception as exc: record['stage_readback_error']=str(exc)
                    observation.recorder.result['gui_display'] = record
                    observation.recorder.save()
            return ObservedDemo
        return factory

    def preplay(self, original):
        def hook(stage, demo, runtime):
            if self.configuration.get("scenario"):
                from _cr12_demo_media import EventProjection
                self.demo_events=EventProjection(self.output)
                runtime.demo_event_observer=self.demo_events.record
            result = original(stage, demo, runtime)
            try:
                import carb
                settings=carb.settings.get_settings()
                lighting=set_camera_light(settings)
                view = set_initial_view(stage, settings,self.configuration)
                view['lighting']=lighting
                view['lighting_readback']={key:settings.get(key) for key in (
                    '/rtx/useViewLightingMode','/persistent/app/viewport/displayOptions')}
            except Exception as exc:
                view = dict(status='VIEW_NOT_SET_USE_MANUAL_PERSPECTIVE', message=str(exc))
            self.recorder.result['gui_initial_view'] = view
            self.recorder.save()
            try:
                from _cr12_gui_media import ViewportMedia
                self.media=ViewportMedia(self.output,demo=bool(self.configuration.get("scenario")))
                self.media.start(runtime)
            except Exception as exc:
                self.recorder.result['gui_media_error']=str(exc)
                self.recorder.save()
            return result
        return hook

    def finish(self):
        if self.media is not None:
            try:self.recorder.result['gui_media']=self.media.finish()
            except Exception as exc:self.recorder.result['gui_media_error']=str(exc)
            self.recorder.save()

    def poll_stop(self, runtime):
        path = self.output / STOP_FILE
        if self.stop_seen or not path.is_file():
            return True
        try:
            request = json.loads(path.read_text(encoding='utf-8'))
            if request.get('attempt_path') != str(self.output.resolve()):
                raise ValueError('Operator request belongs to another invocation')
        except (ValueError, OSError) as exc:
            self.recorder.result['operator_stop_read_error'] = str(exc)
            return True
        self.stop_seen = True
        prior = copy.deepcopy(runtime.first_failure)
        evidence = dict(request=request, observed_at_s=time.monotonic(),
            prior_first_failure=prior, handling='ORIGINAL_ABORT_AND_FAILED_CLOSEOUT')
        self.recorder.result['operator_stop'] = evidence
        # Existing first-failure latch preserves any racing/earlier real error.
        # No owner/Complete/Release/ACK is synthesized.
        runtime.abort('User requested end of GUI observation',
            category=STOP_CATEGORY, where='gui_operator_stop')
        self.recorder.save()
        return False

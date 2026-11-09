"""One GPU-dynamics/CPU-tensor carrier probe; no robot, mount or camera object.

The old USD entry remains unchanged. Only its stdlib recording/latch/clock-check
utilities are reused. Importing this module neither imports torch nor starts Kit.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import threading
import time
import traceback

import run_cr12_carrier_target_capability_probe as recording
from _cr12_carrier_gc_probe import CarrierGCProbe, DT, NATIVE_DT, PASS, profile_manifest

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'logs/scan_assignment/20261012_cr12_carrier_gc_target_capability'
CANDIDATE = 'gpu_dynamics_cpu_tensor_kinematic_target_v1'
CARRIER_PATH = '/World/Carrier'
LIMITS = dict(apps=2, constructor_s=180, owned_tree_s=600, closing_s=60,
              init_physics=4, probe_physics=5, total_physics=9, target_calls=3, reset_calls=1)


class ConfigurationMismatch(RuntimeError):
    category = 'CONFIGURATION_MISMATCH'


class Recorder(recording.Recorder):
    def __init__(self, output):
        self.output = Path(output)
        self.path = self.output / 'result.json'
        if self.path.exists():
            raise FileExistsError(self.path)
        self.trace = (self.output / 'probe_trace.jsonl').open('x', encoding='utf-8')
        self.lock = threading.RLock()
        self.result = dict(status='RUNNING', classification='NOT_RUN', candidate=CANDIDATE,
            profile=profile_manifest(), failures=[], secondary_failures=[], native_errors=[],
            initialization_physics=0, probe_physics=0, closing_physics=0, total_physics=0,
            reset_calls=0, target_attempts=0, actual_api_returns=0, wrapper_attempts=0,
            gc_configuration_observed=False, pose_protocol_pass=False,
            repeated_target_and_hold_observed=False, velocity_phase_status='NOT_RUN',
            native_call_records=[], configuration_snapshots=[], camera_objects=0, render_products=0,
            no_cr12=True, no_mount=True, mounted_motion='NOT_RUN', business_transitions=0,
            pre_app_cuda_numeric_warmup='OMITTED', output_complete=False)
        self.save()


class PhysicsClock:
    def __init__(self, recorder):
        self.recorder = recorder
        self.count = 0
        self.time_s = 0.0
        self.last_dt = None
        self.initial_count = None
        self.closing_start = None
        self.phase = 'initialization'
        self.invalid = None
        self.callbacks = []

    def callback(self, step_size):
        dt = float(step_size)
        self.count += 1
        self.time_s += dt
        self.last_dt = dt
        row = dict(callback_count=self.count, step_size_s=dt, accumulated_time_s=self.time_s, phase=self.phase)
        self.callbacks.append(row)
        if not math.isfinite(dt) or abs(dt-NATIVE_DT) > 1e-12:
            self.invalid = 'Callback dt differs from the predeclared float32 native dt'
        if self.count > 9 or (self.phase == 'initialization' and self.count > 4):
            self.invalid = 'Initialization/total physics budget exceeded'
        if self.phase == 'probe' and self.initial_count is not None and self.count-self.initial_count > 5:
            self.invalid = 'Diagnostic physics budget exceeded'
        if self.phase == 'closing':
            self.invalid = 'Unexpected physics during closing'
        initial = self.count if self.initial_count is None else self.initial_count
        probe_end = self.count if self.closing_start is None else self.closing_start
        self.recorder.result.update(initialization_physics=initial,
            probe_physics=0 if self.initial_count is None else probe_end-initial,
            closing_physics=0 if self.closing_start is None else self.count-self.closing_start,
            total_physics=self.count, physics_callbacks=copy.deepcopy(self.callbacks))
        try:
            self.recorder.row(dict(event='actual_physics_callback', **row))
            self.recorder.save()
        except BaseException as exc:
            self.invalid = 'Callback evidence persistence failed: ' + repr(exc)

    def read(self):
        return dict(step=self.count, time_s=self.time_s, callback_count=self.count,
                    last_callback_dt_s=self.last_dt)

    def check(self):
        if self.invalid:
            raise RuntimeError(self.invalid)

    def begin_probe(self):
        self.check()
        if self.initial_count is not None or self.count > 4:
            raise RuntimeError('Repeated or over-budget initialization')
        self.initial_count = self.count
        self.phase = 'probe'

    def before_step(self):
        self.check()
        if (self.phase != 'probe' or self.initial_count is None
                or self.count-self.initial_count >= 5 or self.count >= 9):
            raise RuntimeError('No remaining diagnostic physics step')

    def begin_closing(self):
        if self.closing_start is None:
            if self.initial_count is None:
                self.initial_count = self.count
            self.closing_start = self.count
            self.phase = 'closing'


def apply_gc_configuration(pc, settings, *, clock, view_supplier, playing_supplier):
    """Public scene/settings writes only, before first PLAY/physics/backend."""
    def uninitialized():
        if clock.read()['step'] != 0 or view_supplier() is not None or playing_supplier():
            raise ConfigurationMismatch('GC configuration must precede physics/PLAY/SimulationView')
    uninitialized()
    pc.set_broadphase_type('GPU')
    pc.enable_gpu_dynamics(True)
    pc.enable_fabric(True)
    settings.set_int('/physics/cudaDevice', 0)
    settings.set_bool('/physics/suppressReadback', False)
    uninitialized()


def validate_gc_configuration(value, *, require_view):
    """Scene GPU dynamics and CPU data pipeline are distinct evidence layers."""
    scene, public, channel = value['scene'], value['public'], value['channel']
    checks = dict(scene_gpu_dynamics=scene['gpu_dynamics'] is True,
        scene_gpu_broadphase=scene['broadphase'] == 'GPU', scene_tgs=scene['solver'] == 'TGS',
        public_gpu_dynamics=public['gpu_dynamics'] is True,
        public_gpu_broadphase=public['broadphase'] == 'GPU', public_tgs=public['solver'] == 'TGS',
        cpu_pipeline=public['physics_device'] == 'cpu' and channel['suppress_readback'] is False,
        cuda_device_zero=type(channel['cuda_device']) is int and channel['cuda_device'] == 0,
        fabric_enabled=channel['fabric_enabled'] is True,
        world_velocity_frame=channel['output_velocities_local_space'] is False,
        external_forces=scene['external_forces_every_iteration'] is True,
        dt=abs(public['physics_dt_s']-NATIVE_DT) <= 1e-8)
    if require_view:
        checks['cpu_backend'] = type(channel['backend_ordinal']) is int and channel['backend_ordinal'] == -1
        checks['backend_objects'] = all(type(channel.get(k)) is str and channel[k]
            for k in ('simulation_backend_type', 'simulation_frontend_type'))
        checks['torch_frontend'] = str(channel.get('simulation_frontend_type', '')).endswith('.FrontendTorch')
    if not all(checks.values()):
        raise ConfigurationMismatch('GC readback mismatch: ' + ','.join(k for k, v in checks.items() if not v))
    return checks


def tensor_descriptor(tensor):
    return dict(dtype=str(tensor.dtype), device=str(tensor.device), shape=list(tensor.shape),
                contiguous=bool(tensor.is_contiguous()))


def cpu_tensor_snapshot(tensor, shape, *, dtype='torch.float32'):
    descriptor = tensor_descriptor(tensor)
    if descriptor != dict(dtype=dtype, device='cpu', shape=list(shape), contiguous=True):
        raise ConfigurationMismatch('Original tensor is not the required contiguous CPU buffer: ' + repr(descriptor))
    # The original descriptor is checked before any copy. There is no CUDA .cpu() path.
    return dict(values=tensor.detach().clone().tolist(), descriptor=descriptor)


def make_target_buffers(requested_pose, torch_module):
    return (torch_module.tensor([requested_pose], dtype=torch_module.float32, device='cpu').contiguous(),
            torch_module.tensor([0], dtype=torch_module.int32, device='cpu').contiguous())


def serialize_target_buffers(buffers):
    target = cpu_tensor_snapshot(buffers[0], (1, 7))
    indices = cpu_tensor_snapshot(buffers[1], (1,), dtype='torch.int32')
    return dict(target=target['values'], indices=indices['values'], metadata=dict(
        api='RigidBodyView.set_kinematic_targets', frame='world', body_path=CARRIER_PATH,
        target=target['descriptor'], indices=dict(indices['descriptor'], logical_dtype='uint32',
                                                descriptor_dtype='int32')))


def read_native_actual(native, sim_view, clock, recorder, latch):
    partial = dict(clock=clock.read(), source='native_rigid_body_view', view_path=CARRIER_PATH, complete=False)
    recorder.result['last_native_read_attempt'] = copy.deepcopy(partial)
    try:
        for field, getter, shape in (('pose', native.get_transforms, (1, 7)),
                                     ('twist', native.get_velocities, (1, 6))):
            tensor = getter()
            # Persist original-device metadata even when CPU qualification fails.
            partial[field+'_original_descriptor'] = tensor_descriptor(tensor)
            recorder.result['last_native_read_attempt'] = copy.deepcopy(partial)
            recorder.save()
            partial[field] = cpu_tensor_snapshot(tensor, shape)
            recorder.result['last_native_read_attempt'] = copy.deepcopy(partial)
            recorder.row(dict(event='native_getter_return', getter=field, **partial))
            recorder.save()
        partial.update(complete=True, after_clock=clock.read())
        sample = dict(clock=partial['clock'], pose_xyzw=partial['pose']['values'][0],
            raw_twist_w=partial['twist']['values'][0], source='native_rigid_body_view', view_path=CARRIER_PATH,
            metadata=dict(pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
                pose_descriptor=partial['pose']['descriptor'], twist_descriptor=partial['twist']['descriptor'],
                backend_ordinal=int(sim_view.device_ordinal), cpu_copy_from_cuda=False,
                view_id=hex(id(native)), simulation_view_id=hex(id(sim_view)),
                reference_point='COM at body origin; world linear/angular twist', quaternion_order='XYZW'))
        recorder.result.update(last_native_read_attempt=copy.deepcopy(partial),
                               last_complete_native_actual=copy.deepcopy(sample))
        recorder.save()
        if partial['clock'] != clock.read():
            raise RuntimeError('Getter crossed a physics boundary')
        latch.check()
        return sample
    except BaseException as exc:
        partial['exception'] = dict(type=type(exc).__name__, message=str(exc))
        recorder.result['last_native_read_attempt'] = copy.deepcopy(partial)
        try:
            recorder.row(dict(event='native_getter_failure', **partial))
            recorder.save()
        except BaseException as secondary:
            recorder.secondary(secondary, 'native_getter_failure_recording')
        raise


def validate_arguments(args):
    if (args.device != 'cpu' or args.headless or not args.enable_cameras or args.livestream not in (-1, 0)
            or getattr(args, 'xr', False) or getattr(args, 'distributed', False)):
        raise ValueError('GC requires --device cpu, GUI/enable_cameras extensions, no XR/livestream/distributed')
    if sys.flags.utf8_mode != 1:
        raise ValueError('Python UTF8 mode is required')
    if any(os.environ.get(k) not in (None, '', '0') for k in ('HEADLESS', 'LIVESTREAM', 'XR')):
        raise ValueError('Environment changes GUI startup mode')
    if os.environ.get('ENABLE_CAMERAS') not in (None, '', '1'):
        raise ValueError('ENABLE_CAMERAS changes startup extension mode')
    args.output_dir = args.output_dir.resolve(strict=True)
    if args.output_dir.parent != OUTPUT or args.output_dir.name not in ('attempt_01', 'attempt_02'):
        raise ValueError('Expected a supervisor-prepared GC attempt')
    args.preflight = args.preflight.resolve(strict=True)
    if args.preflight != args.output_dir/'preflight.json':
        raise ValueError('Preflight is not local to this attempt')
    expected = args.output_dir/'private_config/user.config.json'
    tokens = [v for v in args.kit_args.split() if v.startswith('--/app/userConfigPath=')]
    if len(tokens) != 1 or Path(tokens[0].split('=', 1)[1]).resolve(strict=True) != expected:
        raise ValueError('Exactly one prepared private user config is required')
    args.private_user_config = str(expected)
    window = json.loads(expected.read_text(encoding='utf-8-sig'))['persistent']['app']['window']
    if any(type(window[k]) is not type(v) or window[k] != v
           for k, v in dict(width=1440, height=900, maximized=False).items()):
        raise ValueError('Private window config differs')
    if not args.mobile_startup_diagnostics:
        raise ValueError('Startup diagnostics are required')


def validate_frozen(args):
    from _cr12_policy_startup_recovery import validate_manifest, validate_entry_tokens
    frozen = json.loads(args.preflight.read_text(encoding='utf-8-sig'))
    if (frozen['candidate'] != CANDIDATE or frozen['cpu_checks_passed'] is not True
            or json.dumps(frozen['profile'], sort_keys=True) != json.dumps(profile_manifest(), sort_keys=True)
            or json.dumps(frozen['limits'], sort_keys=True) != json.dumps(LIMITS, sort_keys=True)):
        raise ValueError('Frozen GC candidate/profile/limits mismatch')
    required = {'scripts/environments/run_cr12_carrier_gc_target_capability_probe.py',
        'scripts/environments/_cr12_carrier_gc_probe.py',
        'scripts/environments/_cr12_native_time.py',
        'scripts/environments/run_cr12_carrier_target_capability_probe.py',
        'scripts/environments/_cr12_carrier_target_probe.py',
        'scripts/environments/_cr12_mobile_startup_diagnostics.py',
        'scripts/environments/_cr12_policy_startup_recovery.py', 'scripts/environments/_windows_runtime_startup.py'}
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing direct GC entry dependencies')
    for name, digest in frozen['direct_input_sha256'].items():
        path = (ROOT/name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Changed direct input: '+name)
    for key, absolute in (('installed_source_sha256', True), ('cpu_evidence_sha256', False)):
        for name, digest in frozen[key].items():
            path = Path(name) if absolute else ROOT/name
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError('Changed '+key+': '+name)
    validate_manifest(frozen['startup_recovery'])
    validate_entry_tokens(args, frozen)
    return frozen


def run_probe(args, recorder, resources):
    import carb
    import carb.logging
    import omni.physx
    import omni.kit.app
    import torch
    from pxr import Gf, UsdGeom, UsdPhysics, PhysxSchema
    from isaaclab.sim import SimulationContext, SimulationCfg, PhysxCfg
    from isaacsim.core.simulation_manager import SimulationManager

    clock = resources['clock'] = PhysicsClock(recorder)
    latch = resources['latch'] = recording.NativeErrorLatch(recorder, carb.logging.LEVEL_ERROR)
    logging = resources['logging'] = carb.logging.acquire_logging()
    resources['logger_handle'] = logging.add_logger(latch.callback)
    resources['physics_subscription'] = omni.physx.acquire_physx_interface().subscribe_physics_step_events(clock.callback)
    settings = carb.settings.get_settings()
    cfg = SimulationCfg(device='cpu', dt=DT, render_interval=2, use_fabric=True, physx=PhysxCfg(solver_type=1))
    sim = resources['sim'] = SimulationContext(cfg)
    stage, pc = sim.stage, sim.get_physics_context()
    scene = PhysxSchema.PhysxSceneAPI(stage.GetPrimAtPath(cfg.physics_prim_path))
    extensions = omni.kit.app.get_app().get_extension_manager()

    def configuration(phase):
        view = sim.physics_sim_view
        value = dict(phase=phase, callback_clock=clock.read(),
            context_clock=dict(step=int(sim.current_time_step_index), time_s=float(sim.current_time)),
            timeline_playing=bool(sim.is_playing()), view_present=view is not None,
            requested=dict(gpu_dynamics=True, broadphase='GPU', solver='TGS', cuda_device=0,
                tensor_pipeline='cpu', frontend='torch', use_fabric=True, dt=DT, render_interval=2),
            scene=dict(gpu_dynamics=scene.GetEnableGPUDynamicsAttr().Get(),
                broadphase=scene.GetBroadphaseTypeAttr().Get(), solver=scene.GetSolverTypeAttr().Get(),
                external_forces_every_iteration=scene.GetEnableExternalForcesEveryIterationAttr().Get()),
            public=dict(gpu_dynamics=SimulationManager.is_gpu_dynamics_enabled(pc.prim_path),
                broadphase=SimulationManager.get_broadphase_type(pc.prim_path), solver=pc.get_solver_type(),
                physics_device=SimulationManager.get_physics_sim_device(), physics_dt_s=pc.get_physics_dt(),
                context_use_gpu_sim=pc.use_gpu_sim, context_use_gpu_pipeline=pc.use_gpu_pipeline,
                context_flag_meaning='Both context flags derive from data-channel device, not independent dynamics flags'),
            channel=dict(suppress_readback=settings.get('/physics/suppressReadback'),
                cuda_device=settings.get('/physics/cudaDevice'),
                output_velocities_local_space=settings.get('/physics/outputVelocitiesLocalSpace'),
                fabric_enabled=extensions.is_extension_enabled('omni.physx.fabric'),
                backend_ordinal=None if view is None else int(view.device_ordinal),
                simulation_backend_type=None if view is None else type(view._backend).__module__+'.'+type(view._backend).__name__,
                simulation_frontend_type=None if view is None else type(view._frontend).__module__+'.'+type(view._frontend).__name__),
            cached_context=dict(use_gpu=getattr(pc, '_use_gpu', 'UNKNOWN'),
                use_gpu_pipeline=getattr(pc, '_use_gpu_pipeline', 'UNKNOWN'), not_authoritative=True),
            graphics=dict(active_gpu_setting=settings.get('/renderer/activeGpu'),
                api_setting='D3D12' if settings.get('/app/vulkan') is False else 'UNKNOWN',
                actual_adapter_identity='same-run Kit log; not inferred from tensor device'),
            independent_native_gpu_dynamics_flag='UNKNOWN; scene and public manager are schema readbacks')
        recorder.result['configuration_snapshots'].append(copy.deepcopy(value))
        recorder.save()
        return value

    configuration('after_context_constructor_before_gc')
    apply_gc_configuration(pc, settings, clock=clock, view_supplier=lambda: sim.physics_sim_view,
                           playing_supplier=sim.is_playing)
    if scene.GetEnableExternalForcesEveryIterationAttr().Set(True) is False:
        raise ConfigurationMismatch('Could not retain original external-forces request')
    validate_gc_configuration(configuration('after_gc_configuration'), require_view=False)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    world = UsdGeom.Xform.Define(stage, '/World')
    matrix = world.GetLocalTransformation()
    world_rows = [[float(matrix[i][j]) for j in range(4)] for i in range(4)]
    if world_rows != [[float(i == j) for j in range(4)] for i in range(4)]:
        raise ConfigurationMismatch('/World transform is not identity')
    body_prim = UsdGeom.Xform.Define(stage, CARRIER_PATH)
    initial_matrix = Gf.Matrix4d(1.)
    initial_matrix.SetTranslate(Gf.Vec3d(0., 0., .053))
    body_prim.AddTransformOp(UsdGeom.XformOp.PrecisionDouble).Set(initial_matrix)
    body = UsdPhysics.RigidBodyAPI.Apply(body_prim.GetPrim())
    body.CreateRigidBodyEnabledAttr(True)
    body.CreateKinematicEnabledAttr(True)
    mass = UsdPhysics.MassAPI.Apply(body_prim.GetPrim())
    mass.CreateMassAttr(1.)
    mass.CreateCenterOfMassAttr(Gf.Vec3f(0.))
    mass.CreatePrincipalAxesAttr(Gf.Quatf(1.))
    mass.CreateDiagonalInertiaAttr(Gf.Vec3f(.01))
    composition = dict(source='authored_USD_not_native_flags',
        bodies=[str(p.GetPath()) for p in stage.Traverse() if p.HasAPI(UsdPhysics.RigidBodyAPI)],
        colliders=[str(p.GetPath()) for p in stage.Traverse() if p.HasAPI(UsdPhysics.CollisionAPI)],
        articulation_roots=[str(p.GetPath()) for p in stage.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)],
        meshes=[str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)],
        physics_scenes=[str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)],
        gui_camera_prims=[str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdGeom.Camera)],
        camera_objects_created_by_probe=0, kinematic_enabled=body.GetKinematicEnabledAttr().Get(),
        mass_kg=mass.GetMassAttr().Get(), com_xyz=list(mass.GetCenterOfMassAttr().Get()),
        inertia_diagonal=list(mass.GetDiagonalInertiaAttr().Get()), world_parent_transform=world_rows,
        principal_axes_wxyz=[float(mass.GetPrincipalAxesAttr().Get().GetReal()),
                            *list(mass.GetPrincipalAxesAttr().Get().GetImaginary())])
    recorder.result['scene_composition'] = composition
    recorder.save()
    if (composition['bodies'] != [CARRIER_PATH] or composition['colliders'] or composition['meshes']
            or composition['articulation_roots'] or len(composition['physics_scenes']) != 1):
        raise ConfigurationMismatch('Scene is not the single bare carrier fixture')
    before = configuration('before_first_reset')
    validate_gc_configuration(before, require_view=False)
    if clock.count or sim.physics_sim_view is not None or sim.is_playing() or recorder.result['reset_calls']:
        raise ConfigurationMismatch('First reset would follow prior physics/view/PLAY/reset')
    latch.check()
    recorder.result['reset_calls'] += 1
    recorder.result['kinematic_initialization'] = dict(
        source='inherited Lab SimulationContext.reset internal backend.initialize_kinematic_bodies',
        explicit_extra_calls=0, internal_call_count='NOT_INSTRUMENTED')
    recorder.save()
    sim.reset()
    clock.check()
    latch.check()
    after = configuration('after_first_reset')
    recording.validate_context_clock(clock.read(), after['context_clock'])
    validate_gc_configuration(after, require_view=True)
    view = sim.physics_sim_view
    if view is None or not view.is_valid or not view.check():
        raise ConfigurationMismatch('Shared native SimulationView unavailable')
    native = resources['native'] = view.create_rigid_body_view(CARRIER_PATH)
    if native.count != 1 or list(native.prim_paths) != [CARRIER_PATH] or native.max_shapes != 0 or not native.check():
        raise ConfigurationMismatch('Dedicated native carrier view identity differs')
    current = configuration('after_native_view_creation')
    validate_gc_configuration(current, require_view=True)
    recorder.result['native_view'] = dict(path=CARRIER_PATH, count=int(native.count), max_shapes=int(native.max_shapes),
        device_ordinal=int(view.device_ordinal), rigid_backend_type=type(native._backend).__module__+'.'+type(native._backend).__name__,
        rigid_frontend_type=type(native._frontend).__module__+'.'+type(native._frontend).__name__)
    parameters = {}
    for key, getter, shape in (('mass', native.get_masses, (1, 1)), ('com', native.get_coms, (1, 7)),
                               ('inertia', native.get_inertias, (1, 9))):
        parameters[key] = cpu_tensor_snapshot(getter(), shape)
        recorder.result['native_parameter_readback'] = copy.deepcopy(parameters)
        recorder.save()
        latch.check()
    expected = dict(mass=[1.], com=[0., 0., 0., 0., 0., 0., 1.], inertia=[.01, 0., 0., 0., .01, 0., 0., 0., .01])
    for key, values in expected.items():
        if any(not math.isfinite(a) or abs(a-b) > 1e-7 for a, b in zip(parameters[key]['values'][0], values)):
            raise ConfigurationMismatch('Native carrier parameter mismatch: '+key)

    def actual_reader():
        return read_native_actual(native, view, clock, recorder, latch)

    initial = actual_reader()  # Original CPU native descriptors qualify GC before any target.
    recorder.result.update(gc_configuration_observed=True, initial_native_actual=copy.deepcopy(initial))
    recorder.save()

    def target_setter(buffers):
        latch.check()
        clock.check()
        if clock.phase != 'probe' or recorder.result['target_attempts'] >= 3:
            raise RuntimeError('No admitted target call remains')
        record = dict(attempt=recorder.result['target_attempts']+1, api='RigidBodyView.set_kinematic_targets',
                      before_clock=clock.read(), returned=False)
        recorder.result['native_call_records'].append(record)
        recorder.result['target_attempts'] += 1
        recorder.save()
        latch.phase = 'target_set'
        try:
            value = native.set_kinematic_targets(buffers[0], buffers[1])
            record.update(returned=True, return_value=value, after_clock=clock.read())
            recorder.result['actual_api_returns'] += 1
            recorder.row(dict(event='actual_tensor_set_return', **record))
            recorder.save()
            return value
        except BaseException as exc:
            record.update(exception_type=type(exc).__name__, message=str(exc), after_clock=clock.read())
            try:
                recorder.row(dict(event='actual_tensor_set_exception', **record))
                recorder.save()
            except BaseException as secondary:
                recorder.secondary(secondary, 'setter_failure_recording')
            raise

    def step_once():
        latch.check()
        clock.before_step()
        if not sim.is_playing():
            raise RuntimeError('Timeline is not playing; no hidden restart/update allowed')
        before = clock.read()
        latch.phase = 'probe_physics'
        try:
            sim.step(render=False)
        except BaseException:
            if clock.count > before['step']:
                try:
                    actual_reader()
                except BaseException as secondary:
                    recorder.secondary(secondary, 'post_failed_step_read')
            raise
        recorder.result['last_context_clock'] = dict(step=int(sim.current_time_step_index), time_s=float(sim.current_time))
        recorder.save()
        recording.validate_context_clock(clock.read(), recorder.result['last_context_clock'])
        clock.check()
        if latch.errors:
            try:
                actual_reader()
            except BaseException as secondary:
                recorder.secondary(secondary, 'post_native_error_actual_read')
            latch.check()

    clock.begin_probe()
    probe = resources['probe'] = CarrierGCProbe(actual_reader=actual_reader, target_setter=target_setter,
        step_once=step_once, clock_reader=clock.read, evidence_sink=recorder.row,
        target_factory=lambda pose: make_target_buffers(pose, torch),
        target_serializer=serialize_target_buffers, after_target_return=latch.check)
    result = probe.run()
    recorder.result['probe'] = result
    recorder.result.update(classification=result['status'], wrapper_attempts=result['target_call_attempts'],
        pose_protocol_pass=result['status'] == PASS,
        repeated_target_and_hold_observed=result['status'] == PASS,
        velocity_phase_status=result.get('velocity_phase_status', 'UNKNOWN'))
    recorder.save()
    if result['status'] != PASS:
        raise RuntimeError('GC probe stopped: '+json.dumps(result['failure'], ensure_ascii=False))
    latch.check()
    clock.check()
    return result


def close_resources(recorder, resources, app, observer, exit_code):
    """Physical-first closing record precedes STOP; no getter or new target here."""
    clock = resources.get('clock')
    if clock is not None:
        clock.begin_closing()
        recorder.result['clock_before_stop'] = clock.read()
    recorder.result['closing_begin'] = dict(unix_seconds=time.time(), last_clock=None if clock is None else clock.read())
    try:
        recorder.save()
        recorder.emit('closing_begin', last_clock=recorder.result['closing_begin']['last_clock'])
        observer('closing_begin', recorder.result['closing_begin'])
    except BaseException as exc:
        recorder.secondary(exc, 'closing_begin_recording')
        exit_code = 1
    sim = resources.get('sim')
    if sim is not None:
        try:
            sim._disable_app_control_on_stop_handle = True
            sim.stop()
            recorder.result['simulation_stopped'] = True
        except BaseException as exc:
            recorder.secondary(exc, 'simulation_stop')
            exit_code = 1
    try:
        recorder.save()
    except BaseException as exc:
        recorder.secondary(exc, 'before_app_close_recording')
        exit_code = 1
    if app is not None:
        try:
            recorder.emit('app_close_begin')
            observer('app_close_begin')
            app.close()
            recorder.result['app_close_returned'] = True
        except BaseException as exc:
            recorder.secondary(exc, 'app_close')
            exit_code = 1
    if clock is not None:
        recorder.result['clock_after_close'] = clock.read()
        recorder.result['cleanup_physics_unchanged'] = recorder.result['clock_before_stop'] == clock.read()
        if not recorder.result['cleanup_physics_unchanged']:
            recorder.secondary(RuntimeError('Unexpected physics during closing'), 'unexpected_cleanup_physics')
            exit_code = 1
    try:
        if resources.get('logging') is not None:
            resources['logging'].remove_logger(resources['logger_handle'])
        resources.pop('physics_subscription', None)
    except BaseException as exc:
        recorder.secondary(exc, 'unsubscribe')
        exit_code = 1
    return exit_code


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    indices = [i for i, value in enumerate(values) if value == '--output-dir']
    if len(indices) != 1 or indices[0]+1 >= len(values):
        raise ValueError('Exactly one --output-dir is required')
    output = Path(values[indices[0]+1]).resolve(strict=True)
    if output.parent != OUTPUT or output.name not in ('attempt_01', 'attempt_02'):
        raise ValueError('Expected supervisor-prepared GC attempt')
    from _cr12_mobile_startup_diagnostics import StartupDiagnostics
    observer = StartupDiagnostics(output/'startup_diagnostics.jsonl')
    observer('entry_begin', dict(argv=[sys.argv[0], *values], executable=sys.executable))
    recorder, resources, app, exit_code = Recorder(output), {}, None, 1
    recorder.emit('process_started', python=sys.executable, argv=[sys.argv[0], *values], cwd=str(ROOT))
    try:
        observer('app_launcher_import_before')
        from isaaclab.app import AppLauncher
        observer('app_launcher_import_after')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--output-dir', type=Path, required=True)
        parser.add_argument('--preflight', type=Path, required=True)
        parser.add_argument('--mobile-startup-diagnostics', action='store_true')
        AppLauncher.add_app_launcher_args(parser)
        args = parser.parse_args(values)
        validate_arguments(args)
        observer('args_parsed', dict(args=args))
        validate_frozen(args)
        recorder.result['preflight_sha256'] = hashlib.sha256(args.preflight.read_bytes()).hexdigest()
        from _windows_runtime_startup import prepare_windows_runtime_args
        startup = prepare_windows_runtime_args(args, [sys.argv[0], *values])
        if startup['requested_backend'] != 'D3D12':
            raise ValueError('Only D3D12 is allowed')
        recorder.result['startup'] = startup
        recorder.save()
        observer('pre_app_validation_complete', dict(args=args))
        recorder.emit('app_constructor_begin')
        observer('constructor_begin', dict(args=args))
        launcher = AppLauncher(args)
        app = launcher.app
        observer('constructor_return', dict(args=args))
        import carb
        import omni.appwindow
        settings = carb.settings.get_settings()
        effective = dict(experience=launcher._sim_experience_file, kit_log_file=settings.get('/log/file'),
            vulkan_setting=settings.get('/app/vulkan'), headless=launcher._headless,
            enable_cameras=launcher._enable_cameras, livestream=launcher._livestream, xr=launcher._xr,
            tensor_device_cli=args.device, launcher_gpu_device_id=launcher.device_id,
            renderer_active_gpu=settings.get('/renderer/activeGpu'), cuda_device=settings.get('/physics/cudaDevice'),
            user_config_path=settings.get('/app/userConfigPath'),
            render_device_source='AppLauncher active_gpu=0 plus runtime setting; adapter identity from Kit log')
        recorder.result['effective_startup'] = effective
        recorder.save()
        recorder.emit('app_ready', **effective)
        observer('app_ready', dict(args=args, **effective))
        if (effective['headless'] or not effective['enable_cameras'] or effective['livestream'] != 0
                or effective['xr'] or effective['vulkan_setting'] is not False
                or effective['launcher_gpu_device_id'] != 0 or effective['renderer_active_gpu'] != 0
                or Path(effective['user_config_path']).resolve() != Path(args.private_user_config)):
            raise ConfigurationMismatch('GUI/render device differs from frozen startup mode')
        from _cr12_policy_startup_recovery import sample_post_app
        recovery = sample_post_app(settings, omni.appwindow.get_default_app_window())
        recorder.result['policy_startup_recovery'] = recovery
        recorder.save()
        if recovery['passed'] is not True:
            raise ConfigurationMismatch('Fixed startup window candidate differs')
        run_probe(args, recorder, resources)
        recorder.result.update(status='WORK_COMPLETED_PENDING_PROCESS_EXIT', classification=PASS, output_complete=True)
        recorder.save()
        recorder.emit('work_done', classification=PASS, probe_physics=recorder.result['probe_physics'])
        exit_code = 0
    except BaseException as exc:
        category = getattr(exc, 'category', 'UNCLASSIFIED_EXCEPTION')
        failure = dict(type=type(exc).__name__, category=category, message=str(exc), traceback=traceback.format_exc())
        recorder.result['failures'].append(failure)
        recorder.result['status'] = 'FAILED'
        if recorder.result['classification'] == 'NOT_RUN':
            recorder.result['classification'] = category
        try:
            recorder.save()
            recorder.emit('work_failed', failure=failure, probe_physics=recorder.result['probe_physics'])
            observer('exception', failure)
        except BaseException as secondary:
            recorder.secondary(secondary, 'primary_failure_recording')
    finally:
        exit_code = close_resources(recorder, resources, app, observer, exit_code)
        recorder.result['entry_exit_code'] = exit_code
        try:
            recorder.save()
            recorder.trace.close()
        except BaseException as exc:
            recorder.secondary(exc, 'final_recording')
            exit_code = 1
        observer('exit', dict(exit_code=exit_code))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())

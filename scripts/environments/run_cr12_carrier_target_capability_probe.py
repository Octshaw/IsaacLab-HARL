"""One isolated GPU carrier: default-time USD transform targets and native reads.

No CR12, mount, camera object, Host or learning stack is imported by this entry.
Only the root-owned supervisor may launch it. Importing this module is CPU-safe.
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

from _cr12_carrier_target_probe import CarrierTargetProbe, DT, PASS, profile_manifest

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'logs/scan_assignment/20261012_cr12_carrier_target_capability'
CANDIDATE = 'usd_kinematic_single_transform_op_v1'
LIMITS = dict(apps=2, constructor_s=180, owned_tree_s=600, init_physics=4,
              probe_physics=12, total_physics=16, target_calls=4)
CARRIER_PATH = '/World/Carrier'


def detached(value):
    """Diagnostic-only conversion; nonfinite values remain explicitly invalid."""
    if isinstance(value, float) and not math.isfinite(value):
        return {'status': 'NONFINITE', 'representation': repr(value)}
    if type(value) in (str, int, float, bool, type(None)):
        return value
    if isinstance(value, (list, tuple)):
        return [detached(item) for item in value]
    if isinstance(value, dict):
        return {str(key): detached(item) for key, item in value.items()}
    return str(value)


class Recorder:
    def __init__(self, output):
        self.output = Path(output)
        self.path = self.output / 'result.json'
        if self.path.exists():
            raise FileExistsError(self.path)
        self.trace = (self.output / 'probe_trace.jsonl').open('x', encoding='utf-8')
        self.lock = threading.RLock()
        self.result = dict(status='RUNNING', classification='NOT_RUN', candidate=CANDIDATE,
            profile=profile_manifest(), failures=[], secondary_failures=[], native_errors=[],
            probe_physics=0, initialization_physics=0, total_physics=0, target_attempts=0,
            actual_api_returns=0, target_consumption_observed=False,
            repeated_target_and_hold_observed=False, native_call_records=[],
            no_cr12=True, no_mount=True, camera_objects=0, render_products=0,
            pre_app_cuda_numeric_warmup='OMITTED: no extra matrix kernel in this probe')
        self.save()

    def save(self):
        with self.lock:
            data = json.dumps(detached(self.result), ensure_ascii=False, indent=2, allow_nan=False)
            temporary = self.path.with_suffix('.json.tmp')
            with temporary.open('w', encoding='utf-8') as stream:
                stream.write(data + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)

    def row(self, value):
        with self.lock:
            text = json.dumps(detached(value), ensure_ascii=False, allow_nan=False)
            self.trace.write(text + '\n')
            self.trace.flush()
            os.fsync(self.trace.fileno())

    def emit(self, stage, **fields):
        print('[RUNTIME_CHECK] ' + json.dumps(detached(dict(stage=stage, pid=os.getpid(),
              wall_time_s=time.time(), **fields)), ensure_ascii=False, allow_nan=False), flush=True)

    def secondary(self, exc, phase):
        self.result['secondary_failures'].append(dict(phase=phase, type=type(exc).__name__, message=str(exc)))
        self.result['output_complete'] = False
        self.result['status'] = 'FAILED'


class PhysicsClock:
    """Count the actual PhysX callbacks, including reset's internal warm steps."""
    def __init__(self, recorder):
        self.recorder = recorder
        self.phase = 'initialization'
        self.count = 0
        self.time_s = 0.0
        self.last_dt = None
        self.initial_count = None
        self.invalid = None
        self.callbacks = []

    def callback(self, step_size):
        dt = float(step_size)
        self.count += 1
        self.last_dt = dt
        self.time_s += dt
        item = dict(callback_count=self.count, step_size_s=dt, accumulated_time_s=self.time_s, phase=self.phase)
        self.callbacks.append(item)
        if not math.isfinite(dt) or dt <= 0 or abs(dt-DT) > 1e-8:
            self.invalid = 'Nonfinite/nonpositive or unexpected callback dt'
        if self.count > 16 or (self.phase == 'initialization' and self.count > 4):
            self.invalid = 'Actual initialization/total physics callback budget exceeded'
        # Persist the actual count before any later getter or guard can fail.
        self.recorder.result.update(total_physics=self.count,
            initialization_physics=self.count if self.initial_count is None else self.initial_count,
            probe_physics=0 if self.initial_count is None else self.count-self.initial_count)
        self.recorder.result['physics_callbacks'] = copy.deepcopy(self.callbacks)
        try:
            self.recorder.row(dict(event='actual_physics_callback', **item))
            self.recorder.save()
        except BaseException as exc:
            self.invalid = 'Physics callback evidence persistence failed: ' + repr(exc)

    def read(self):
        return dict(step=self.count, time_s=self.time_s, callback_count=self.count,
                    last_callback_dt_s=self.last_dt)

    def check(self):
        if self.invalid is not None:
            raise RuntimeError(self.invalid)

    def begin_probe(self):
        self.check()
        if not 0 <= self.count <= 4 or self.initial_count is not None:
            raise RuntimeError('Initialization phase cannot be admitted')
        self.initial_count = self.count
        self.phase = 'probe'

    def before_step(self):
        self.check()
        if self.initial_count is None or self.count >= 16 or self.count-self.initial_count >= 12:
            raise RuntimeError('Physics budget exhausted before dispatch')


class NativeErrorLatch:
    """Read-only carb logger; a synchronous native error prohibits further steps."""
    def __init__(self, recorder, error_level):
        self.recorder, self.error_level = recorder, error_level
        self.phase = 'setup'
        self.errors = []

    def callback(self, source, level, filename, line_number, message):
        if int(level) < int(self.error_level):
            return
        row = dict(source=str(source), level=int(level), filename=str(filename),
                   line_number=int(line_number), message=str(message), phase=self.phase,
                   unix_seconds=time.time())
        self.errors.append(row)
        self.recorder.result['native_errors'] = copy.deepcopy(self.errors)
        try:
            self.recorder.row(dict(event='native_error', **row))
            self.recorder.save()
        except BaseException as exc:
            self.recorder.secondary(exc, 'native_error_recording')

    def check(self):
        if self.errors:
            raise RuntimeError('Native error observed; further physics prohibited (see native_errors)')


def validate_context_clock(callback_clock, context_clock):
    """Corroborate two actual clocks, without fitting dt or changing simulation."""
    if (type(context_clock.get('step')) is not int
            or context_clock['step'] != callback_clock['step']
            or type(context_clock.get('time_s')) not in (int, float)
            or not math.isfinite(context_clock['time_s'])
            or abs(context_clock['time_s']-callback_clock['time_s']) > 1e-12):
        raise RuntimeError('PhysicsContext clock differs from actual physics callback count/time')


def validate_arguments(args):
    if (args.device != 'cuda:0' or args.headless or not args.enable_cameras
            or args.livestream not in (-1, 0) or getattr(args, 'xr', False)):
        raise ValueError('Probe requires original GUI/cuda:0/enable_cameras extension mode without XR/livestream')
    if sys.flags.utf8_mode != 1:
        raise ValueError('Python UTF8 mode must be enabled before startup')
    if any(os.environ.get(key) not in (None, '', '0') for key in ('HEADLESS', 'LIVESTREAM', 'XR')):
        raise ValueError('Environment changes the frozen GUI mode')
    if os.environ.get('ENABLE_CAMERAS') not in (None, '', '1'):
        raise ValueError('Environment suppresses the accepted extension mode')
    args.output_dir = args.output_dir.resolve(strict=True)
    if args.output_dir.parent != OUTPUT or args.output_dir.name not in ('attempt_01', 'attempt_02'):
        raise ValueError('Output must be a supervisor-prepared probe attempt')
    args.preflight = args.preflight.resolve(strict=True)
    if args.preflight != args.output_dir / 'preflight.json':
        raise ValueError('Preflight must belong to the current attempt')
    prefix = '--/app/userConfigPath='
    matches = [token for token in args.kit_args.split() if token.startswith(prefix)]
    expected = args.output_dir / 'private_config/user.config.json'
    if len(matches) != 1 or Path(matches[0][len(prefix):]).resolve(strict=True) != expected:
        raise ValueError('Exactly one current-attempt private config is required')
    args.private_user_config = str(expected)
    tree = json.loads(expected.read_text(encoding='utf-8-sig'))
    window = tree['persistent']['app']['window']
    if any(type(window[k]) is not type(v) or window[k] != v
           for k, v in dict(width=1440, height=900, maximized=False).items()):
        raise ValueError('Private window config differs')
    if not args.mobile_startup_diagnostics:
        raise ValueError('Explicit read-only startup diagnostics are required')


def validate_frozen(args):
    from _cr12_policy_startup_recovery import validate_manifest, validate_entry_tokens
    frozen = json.loads(args.preflight.read_text(encoding='utf-8-sig'))
    if (frozen['candidate'] != CANDIDATE or frozen['cpu_checks_passed'] is not True
            or json.dumps(frozen['limits'], sort_keys=True) != json.dumps(LIMITS, sort_keys=True)
            or json.dumps(frozen['profile'], sort_keys=True) != json.dumps(profile_manifest(), sort_keys=True)):
        raise ValueError('Frozen probe candidate/profile/limits differ')
    required = {'scripts/environments/run_cr12_carrier_target_capability_probe.py',
        'scripts/environments/_cr12_carrier_target_probe.py',
        'scripts/environments/_cr12_mobile_startup_diagnostics.py',
        'scripts/environments/_windows_runtime_startup.py',
        'scripts/environments/_cr12_policy_startup_recovery.py'}
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing direct entry dependencies')
    for name, digest in frozen['direct_input_sha256'].items():
        path = (ROOT / name).resolve(strict=True)
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Direct input changed: ' + name)
    for name, digest in frozen['installed_source_sha256'].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError('Installed source changed: ' + name)
    for name, digest in frozen['cpu_evidence_sha256'].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError('CPU evidence changed: ' + name)
    validate_manifest(frozen['startup_recovery'])
    validate_entry_tokens(args, frozen)
    return frozen


def _tensor_copy(tensor):
    return dict(values=tensor.detach().cpu().tolist(), metadata=dict(
        shape=list(tensor.shape), dtype=str(tensor.dtype), device=str(tensor.device)))


def run_probe(args, recorder, resources):
    """App-only path. No module in this function is imported by CPU entry tests."""
    import carb
    import carb.logging
    import omni.physx
    import omni.kit.app
    from pxr import Gf, UsdGeom, UsdPhysics, PhysxSchema
    from isaaclab.sim import SimulationContext, SimulationCfg, PhysxCfg

    clock = PhysicsClock(recorder)
    resources['clock'] = clock
    latch = NativeErrorLatch(recorder, carb.logging.LEVEL_ERROR)
    resources['latch'] = latch
    logging = carb.logging.acquire_logging()
    resources['logging'] = logging
    resources['logger_handle'] = logging.add_logger(latch.callback)
    # This subscription predates context construction and reset warm-start calls.
    resources['physics_subscription'] = omni.physx.acquire_physx_interface().subscribe_physics_step_events(clock.callback)
    cfg = SimulationCfg(dt=DT, render_interval=2, device='cuda:0', use_fabric=True,
                        physx=PhysxCfg(solver_type=1))
    sim = SimulationContext(cfg)
    resources['sim'] = sim
    stage = sim.stage
    if clock.count != 0 or sim.is_playing():
        raise RuntimeError('Physics advanced before the single carrier was authored')
    scene_api = PhysxSchema.PhysxSceneAPI(stage.GetPrimAtPath(cfg.physics_prim_path))
    external_forces = scene_api.GetEnableExternalForcesEveryIterationAttr()
    if not external_forces or external_forces.Set(True) is False or external_forces.Get() is not True:
        raise RuntimeError('Original external-forces-every-iteration scene request could not be retained')
    recorder.result['external_forces'] = dict(requested=True, composed_before_reset=external_forces.Get(),
        property=str(external_forces.GetPath()), native_solver_flag='UNKNOWN',
        meaning='composed USD/schema readback; not measurement of solver application schedule')
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    world = UsdGeom.Xform.Define(stage, '/World')
    world_matrix = world.GetLocalTransformation()
    world_rows = [[float(world_matrix[i][j]) for j in range(4)] for i in range(4)]
    if world_rows != [[float(i == j) for j in range(4)] for i in range(4)]:
        raise RuntimeError('Carrier parent /World must have an identity local transform')
    carrier = UsdGeom.Xform.Define(stage, CARRIER_PATH)
    op = carrier.AddTransformOp(UsdGeom.XformOp.PrecisionDouble)
    initial_matrix = Gf.Matrix4d(1.0)
    initial_matrix.SetTranslate(Gf.Vec3d(0.0, 0.0, .053))
    if op.Set(initial_matrix) is False:
        raise RuntimeError('Initial carrier transform authoring failed')
    body = UsdPhysics.RigidBodyAPI.Apply(carrier.GetPrim())
    body.CreateRigidBodyEnabledAttr(True)
    body.CreateKinematicEnabledAttr(True)
    mass = UsdPhysics.MassAPI.Apply(carrier.GetPrim())
    mass.CreateMassAttr(1.0)
    mass.CreateCenterOfMassAttr(Gf.Vec3f(0.0))
    mass.CreatePrincipalAxesAttr(Gf.Quatf(1.0))
    mass.CreateDiagonalInertiaAttr(Gf.Vec3f(.01))
    bodies = [str(p.GetPath()) for p in stage.Traverse() if p.HasAPI(UsdPhysics.RigidBodyAPI)]
    colliders = [str(p.GetPath()) for p in stage.Traverse() if p.HasAPI(UsdPhysics.CollisionAPI)]
    roots = [str(p.GetPath()) for p in stage.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    meshes = [str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdGeom.Mesh)]
    cameras = [str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdGeom.Camera)]
    scenes = [str(p.GetPath()) for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)]
    composed = dict(source='authored_USD_not_native_consumption', bodies=bodies, colliders=colliders,
        articulation_roots=roots, meshes=meshes, camera_prims_in_app_stage=cameras,
        camera_objects_created_by_probe=0, physics_scenes=scenes, carrier_path=CARRIER_PATH,
        world_parent_local_transform=world_rows, target_frame='world; identity /World parent',
        rigid_body_enabled=body.GetRigidBodyEnabledAttr().Get(),
        kinematic_enabled=body.GetKinematicEnabledAttr().Get(), mass_kg=mass.GetMassAttr().Get(),
        com_xyz=list(mass.GetCenterOfMassAttr().Get()),
        principal_axes_wxyz=[float(mass.GetPrincipalAxesAttr().Get().GetReal()),
                             *list(mass.GetPrincipalAxesAttr().Get().GetImaginary())],
        diagonal_inertia=list(mass.GetDiagonalInertiaAttr().Get()),
        xform_op_order=list(carrier.GetXformOpOrderAttr().Get()),
        initial_transform=[[float(initial_matrix[i][j]) for j in range(4)] for i in range(4)])
    recorder.result['scene_composition'] = composed
    recorder.save()
    if bodies != [CARRIER_PATH] or colliders or roots or meshes or len(scenes) != 1:
        raise RuntimeError('Probe scene is not a single bare carrier and single physics scene')
    latch.check()
    recorder.result['initialization'] = dict(reset_calls=1, explicit_probe_kinematic_initialization_calls=0,
        inherited_kinematic_initialization='Lab SimulationContext.reset internal backend call; no second explicit call',
        before_clock=clock.read(), actual_internal_call_count='NOT_INSTRUMENTED',
        extra_explicit_warm_steps=0)
    recorder.save()
    sim.reset()
    clock.check()
    recorder.result['initialization']['after_clock'] = clock.read()
    context_clock = dict(step=int(sim.current_time_step_index), time_s=float(sim.current_time))
    recorder.result['initialization']['after_context_clock'] = context_clock
    recorder.result['external_forces']['composed_after_reset'] = external_forces.Get()
    recorder.save()
    validate_context_clock(clock.read(), context_clock)
    latch.check()
    view = sim.physics_sim_view
    if view is None or not view.is_valid or not view.check():
        raise RuntimeError('Simulation tensor view is unavailable')
    native = view.create_rigid_body_view(CARRIER_PATH)
    if native.count != 1 or list(native.prim_paths) != [CARRIER_PATH] or native.max_shapes != 0 or not native.check():
        raise RuntimeError('Native carrier view identity or no-collider layout differs')
    resources['native'] = native
    context = sim.get_physics_context()
    scene_api = PhysxSchema.PhysxSceneAPI(stage.GetPrimAtPath(cfg.physics_prim_path))
    settings = carb.settings.get_settings()
    extensions = omni.kit.app.get_app().get_extension_manager()
    config = dict(requested=dict(device=cfg.device, nominal_dt_s=cfg.dt, use_fabric=cfg.use_fabric,
                                render_interval=cfg.render_interval, solver_type=cfg.physx.solver_type),
        authored_scene=dict(path=cfg.physics_prim_path, gpu_dynamics=scene_api.GetEnableGPUDynamicsAttr().Get(),
            broadphase=scene_api.GetBroadphaseTypeAttr().Get(), time_steps_per_second=scene_api.GetTimeStepsPerSecondAttr().Get()),
        physics_context=dict(device=context.device, use_gpu_sim=context.use_gpu_sim,
            use_gpu_pipeline=context.use_gpu_pipeline, physics_dt_s=context.get_physics_dt(),
            broadphase=context.get_broadphase_type(), solver_type=context.get_solver_type(),
            cached_use_gpu=getattr(context, '_use_gpu', 'UNKNOWN'),
            cached_use_gpu_pipeline=getattr(context, '_use_gpu_pipeline', 'UNKNOWN')),
        settings={key: settings.get(key) for key in ('/physics/suppressReadback', '/physics/updateToUsd',
            '/physics/updateVelocitiesToUsd', '/physics/updateParticlesToUsd',
            '/physics/outputVelocitiesLocalSpace')},
        fabric_extension_enabled=extensions.is_extension_enabled('omni.physx.fabric'),
        fabric_interface_present=getattr(sim, '_fabric_iface', None) is not None,
        simulation_view_device_ordinal=int(view.device_ordinal),
        backend_objects=dict(simulation_view=type(view).__module__+'.'+type(view).__name__,
            native_backend=type(view._backend).__module__+'.'+type(view._backend).__name__,
            frontend=type(view._frontend).__module__+'.'+type(view._frontend).__name__,
            rigid_body_view=type(native).__module__+'.'+type(native).__name__),
        direct_gpu_api_flag=dict(status='UNKNOWN', reason='No verified public native flag getter used'),
        physics_context_clock=dict(step=int(sim.current_time_step_index), time_s=float(sim.current_time)),
        callback_clock=clock.read())
    recorder.result['runtime_configuration'] = config
    recorder.result['native_view'] = dict(path=CARRIER_PATH, count=int(native.count), max_shapes=int(native.max_shapes),
        view_id=hex(id(native)), simulation_view_id=hex(id(view)), device_ordinal=int(view.device_ordinal))
    recorder.save()
    if not (config['authored_scene']['gpu_dynamics'] is True and config['authored_scene']['broadphase'] == 'GPU'
            and context.use_gpu_sim and context.use_gpu_pipeline and int(view.device_ordinal) == 0
            and config['settings']['/physics/suppressReadback'] is True
            and config['fabric_extension_enabled'] and config['fabric_interface_present']
            and config['physics_context']['solver_type'] == 'TGS' and external_forces.Get() is True):
        raise RuntimeError('Actual GPU pipeline/dynamics/Fabric scene does not match the frozen request')
    parameters = {}
    for name, getter in (('mass', native.get_masses), ('com', native.get_coms), ('inertia', native.get_inertias)):
        parameters[name] = _tensor_copy(getter())
        recorder.result['native_parameter_readback'] = copy.deepcopy(parameters)
        recorder.save()
        latch.check()
    expected_parameters = dict(mass=[[1.]], com=[[0., 0., 0., 0., 0., 0., 1.]],
                               inertia=[[.01, 0., 0., 0., .01, 0., 0., 0., .01]])
    for name, expected in expected_parameters.items():
        actual = parameters[name]['values']
        if (len(actual) != 1 or len(actual[0]) != len(expected[0])
                or any(not math.isfinite(float(a)) or abs(a-b) > 1e-7 for a, b in zip(actual[0], expected[0]))):
            raise RuntimeError('Native carrier parameter mismatch: ' + name)

    def actual_reader():
        before = clock.read()
        partial = dict(clock=before, complete=False, source='native_rigid_body_view', view_path=CARRIER_PATH)
        recorder.result['last_native_read_attempt'] = partial
        try:
            pose = _tensor_copy(native.get_transforms())
            partial['pose'] = pose
            recorder.result['last_native_read_attempt'] = copy.deepcopy(partial)
            recorder.row(dict(event='native_getter_return', getter='get_transforms', **partial))
            recorder.save()
            twist = _tensor_copy(native.get_velocities())
            partial['twist'] = twist
            partial['complete'] = True
            partial['after_clock'] = clock.read()
            recorder.result['last_native_read_attempt'] = copy.deepcopy(partial)
            recorder.row(dict(event='native_getter_return', getter='get_velocities', **partial))
            recorder.save()
            if (pose['metadata'] != dict(shape=[1, 7], dtype='torch.float32', device='cuda:0')
                    or twist['metadata'] != dict(shape=[1, 6], dtype='torch.float32', device='cuda:0')):
                raise RuntimeError('Native pose/twist tensor metadata differs from the GPU view contract')
            sample = dict(clock=before, pose_xyzw=pose['values'][0], raw_twist_w=twist['values'][0],
                source='native_rigid_body_view', view_path=CARRIER_PATH,
                metadata=dict(pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
                    count=1, pose_tensor=pose['metadata'], twist_tensor=twist['metadata'],
                    view_id=hex(id(native)), simulation_view_id=hex(id(view)),
                    pose_convention='world_position_quaternion_XYZW',
                    twist_convention='world_COM_linear_angular; COM0, axes_identity'))
            recorder.result['last_complete_native_actual'] = copy.deepcopy(sample)
            recorder.save()
            if before != clock.read():
                raise RuntimeError('Native getter crossed a physics boundary')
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

    def target_setter(buffer):
        latch.check()
        clock.check()
        if recorder.result['target_attempts'] >= 4:
            raise RuntimeError('Target call budget exhausted')
        record = dict(attempt=recorder.result['target_attempts']+1, api='UsdGeom.XformOp.Set',
                      time_code='default', before_clock=clock.read(), returned=False)
        recorder.result['native_call_records'].append(record)
        recorder.result['target_attempts'] += 1
        recorder.save()
        latch.phase = 'target_set'
        try:
            value = op.Set(buffer)
            record.update(returned=True, return_value=value, after_clock=clock.read())
            recorder.result['actual_api_returns'] += 1
            recorder.row(dict(event='actual_usd_set_return', **record))
            recorder.save()
            return value
        except BaseException as exc:
            record.update(exception_type=type(exc).__name__, message=str(exc), after_clock=clock.read())
            try:
                recorder.row(dict(event='actual_usd_set_exception', **record))
                recorder.save()
            except BaseException as secondary:
                recorder.secondary(secondary, 'set_exception_recording')
            raise

    def step_once():
        latch.check()
        clock.before_step()
        if not sim.is_playing():
            raise RuntimeError('Timeline not playing; refusing hidden update/restart steps')
        before = clock.read()
        latch.phase = 'probe_physics'
        try:
            sim.step(render=False)
        except BaseException:
            # One diagnostic native read, only after an observed physical step.
            if clock.count > before['step']:
                try:
                    actual_reader()
                except BaseException as secondary:
                    recorder.secondary(secondary, 'post_failed_step_actual_read')
            raise
        clock.check()
        recorder.result['last_context_clock'] = dict(step=int(sim.current_time_step_index), time_s=float(sim.current_time))
        recorder.save()
        validate_context_clock(clock.read(), recorder.result['last_context_clock'])
        if latch.errors:
            try:
                actual_reader()
            except BaseException as secondary:
                recorder.secondary(secondary, 'post_native_error_actual_read')
            latch.check()

    clock.begin_probe()
    probe = CarrierTargetProbe(actual_reader=actual_reader, target_setter=target_setter,
        step_once=step_once, clock_reader=clock.read, evidence_sink=recorder.row,
        target_factory=lambda rows: Gf.Matrix4d(*[v for row in rows for v in row]),
        target_serializer=lambda matrix: dict(matrix4x4=[[float(matrix[i][j]) for j in range(4)] for i in range(4)],
            metadata=dict(api='UsdGeom.XformOp.Set', op_type='transform', time_code='default',
                          dtype='float64', device='cpu', shape=[4, 4], buffer_type='pxr.Gf.Matrix4d',
                          frame='world; identity /World parent', prim_path=CARRIER_PATH,
                          indices='NOT_APPLICABLE (single USD prim)')),
        after_target_return=latch.check)
    resources['probe'] = probe
    result = probe.run()
    recorder.result['probe'] = result
    recorder.result.update(classification=result['status'], wrapper_attempts=result['target_call_attempts'],
        target_consumption_observed=result['target_consumption_observations'] > 0,
        repeated_target_and_hold_observed=result['status'] == PASS,
        wrapper_returns=result['target_call_returns'], probe_physics=clock.count-clock.initial_count,
        initialization_physics=clock.initial_count, total_physics=clock.count)
    recorder.save()
    if result['status'] != PASS:
        raise RuntimeError('Probe stopped: ' + json.dumps(result['failure'], ensure_ascii=False))
    latch.check()
    clock.check()
    return result


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    # Earliest observer is pure stdlib and cannot create an attempt or launch Kit.
    positions = [i for i, value in enumerate(values) if value == '--output-dir']
    if len(positions) != 1 or positions[0]+1 >= len(values):
        raise ValueError('Exactly one explicit --output-dir is required')
    output = Path(values[positions[0]+1]).resolve(strict=True)
    if output.parent != OUTPUT or output.name not in ('attempt_01', 'attempt_02'):
        raise ValueError('Output must be an owned supervisor-prepared attempt')
    from _cr12_mobile_startup_diagnostics import StartupDiagnostics
    observer = StartupDiagnostics(output / 'startup_diagnostics.jsonl')
    observer('entry_begin', dict(argv=[sys.argv[0], *values], executable=sys.executable))
    recorder = Recorder(output)
    resources = {}
    app = None
    exit_code = 1
    recorder.emit('process_started', python=sys.executable, argv=[sys.argv[0], *values], cwd=str(ROOT))
    try:
        observer('app_launcher_import_before')
        from isaaclab.app import AppLauncher
        observer('app_launcher_import_after')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--output-dir', required=True, type=Path)
        parser.add_argument('--preflight', required=True, type=Path)
        parser.add_argument('--mobile-startup-diagnostics', action='store_true')
        AppLauncher.add_app_launcher_args(parser)
        args = parser.parse_args(values)
        validate_arguments(args)
        observer('args_parsed', dict(args=args))
        frozen = validate_frozen(args)
        recorder.result['preflight_sha256'] = hashlib.sha256(args.preflight.read_bytes()).hexdigest()
        from _windows_runtime_startup import prepare_windows_runtime_args
        startup = prepare_windows_runtime_args(args, [sys.argv[0], *values])
        if startup['requested_backend'] != 'D3D12':
            raise ValueError('Only the existing D3D12 startup mode is admitted')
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
        effective = dict(experience=launcher._sim_experience_file,
            kit_log_file=settings.get('/log/file'), vulkan_setting=settings.get('/app/vulkan'),
            headless=launcher._headless, enable_cameras=launcher._enable_cameras,
            livestream=launcher._livestream, xr=launcher._xr, device=args.device,
            user_config_path=settings.get('/app/userConfigPath'))
        recorder.result['effective_startup'] = effective
        recorder.save()
        recorder.emit('app_ready', **effective)
        observer('app_ready', dict(args=args, **effective))
        if (effective['headless'] or not effective['enable_cameras'] or effective['livestream'] != 0
                or effective['xr'] or effective['vulkan_setting'] is not False
                or Path(effective['user_config_path']).resolve() != Path(args.private_user_config)):
            raise RuntimeError('Effective App mode differs from the approved GUI/private configuration')
        from _cr12_policy_startup_recovery import sample_post_app
        recovered = sample_post_app(settings, omni.appwindow.get_default_app_window())
        recorder.result['policy_startup_recovery'] = recovered
        recorder.save()
        if recovered['passed'] is not True:
            raise RuntimeError('Post-App native window differs from the fixed startup candidate')
        run_probe(args, recorder, resources)
        recorder.result.update(status='WORK_COMPLETED_PENDING_PROCESS_EXIT', classification=PASS,
                               output_complete=True)
        recorder.save()
        recorder.emit('probe_completed', classification=PASS, probe_physics=recorder.result['probe_physics'])
        exit_code = 0
    except BaseException as exc:
        failure = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc(),
                       category=getattr(exc, 'category', 'UNCLASSIFIED_EXCEPTION'))
        recorder.result['failures'].append(failure)
        recorder.result['status'] = 'FAILED'
        if recorder.result['classification'] == 'NOT_RUN':
            recorder.result['classification'] = 'UNCLASSIFIED_EXCEPTION'
        try:
            recorder.save()
            recorder.emit('work_failed', failure=failure, probe_physics=recorder.result['probe_physics'])
            observer('exception', failure)
        except BaseException as secondary:
            recorder.secondary(secondary, 'primary_failure_recording')
    finally:
        sim = resources.get('sim')
        if sim is not None:
            try:
                if resources.get('clock') is not None:
                    recorder.result['clock_before_stop'] = resources['clock'].read()
                # Match the accepted entry: STOP must return, not enter Lab's GUI render loop.
                sim._disable_app_control_on_stop_handle = True
                sim.stop()
                recorder.result['simulation_stopped'] = True
            except BaseException as exc:
                recorder.secondary(exc, 'simulation_stop')
                exit_code = 1
        try:
            recorder.save()
        except BaseException as exc:
            recorder.secondary(exc, 'before_close_save')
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
        clock = resources.get('clock')
        if clock is not None:
            recorder.result['clock_after_close'] = clock.read()
            before_stop = recorder.result.get('clock_before_stop')
            recorder.result['cleanup_physics_unchanged'] = before_stop == clock.read()
            if before_stop != clock.read():
                recorder.secondary(RuntimeError('Unexpected physics callback during stop/close'),
                                   'unexpected_cleanup_physics')
                exit_code = 1
        # Do not call a native getter after stop/close or manufacture final actuals.
        try:
            if resources.get('logging') is not None:
                resources['logging'].remove_logger(resources['logger_handle'])
            resources.pop('physics_subscription', None)
        except BaseException as exc:
            recorder.secondary(exc, 'unsubscribe')
            exit_code = 1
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

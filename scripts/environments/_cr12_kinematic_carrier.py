"""Explicit external carrier authoring and native target I/O.

Imports at module scope are CPU-only. USD authoring imports pxr locally, never
creates an App, never edits a referenced asset, and precedes the first reset.
The carrier is outside the floating CR12 articulation. No robot root state
setter is used. Synthetic CPU views are not PhysX/GPU qualifications.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

import numpy as np

import _cr12_pose_control as pc
from _cr12_asset_math import BODY_NAMES, JOINT_NAMES
from _cr12_mobile_native import (RootMotionWriter, THRESHOLDS, _clock, _paths,
                                 _plain, _pose_xyzw, _pose_vector, com_to_link_twist)

PROFILE_NAME = 'cr12_kinematic_carrier_short_move_m1n1_v1'
LAYOUT = 'carrier_floating'
TARGET_API = 'RigidBodyView.set_kinematic_targets'


def _fail(message, **details):
    raise pc.PoseCheckError('CARRIER_NATIVE', message, **details)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=True).encode()).hexdigest()


def carrier_paths(robot_root):
    if (not isinstance(robot_root, str) or not robot_root.startswith('/World/')
            or robot_root.count('/') != 2 or any(c in robot_root for c in '*?[]')):
        _fail('Carrier requires one explicit direct /World robot namespace')
    return dict(robot_root=robot_root, carrier=robot_root+'Carrier', mount=robot_root+'CarrierMount')


def _apis(prim):
    # Raw list-op retains unregistered Physx API names in independent core USD.
    op = prim.GetMetadata('apiSchemas')
    return list(op.ApplyOperations([])) if op is not None else []


def _body_contract(stage, info):
    """Original physical parameters and fixed geometry, never live body poses.

    Camera/visual opinions and physics writeback transforms are separate evidence.
    Collision local transforms/meshes and original fixed frame locals remain bound.
    """
    body_paths = set(info['body_paths'].values())
    joint_paths = set(info['joint_paths'].values())
    paths = body_paths | joint_paths | set(info.get('frame_paths', {}).values())
    for item in info['colliders']:
        path = item['path']
        body = info['body_paths'][item['body']]
        while path != body:
            paths.add(path)
            path = path.rsplit('/', 1)[0]
    values = {}
    for path in sorted(paths):
        prim = stage.GetPrimAtPath(path)
        attrs = {}
        for attr in prim.GetAttributes():
            name = attr.GetName()
            if name.startswith('physxArticulation:'):
                continue
            physical = name.startswith(('physics:', 'physx', 'drive:', 'state:'))
            local_geometry = path not in body_paths and path not in joint_paths and (
                name.startswith('xformOp') or name in ('points', 'extent', 'faceVertexCounts',
                                                      'faceVertexIndices', 'subdivisionScheme', 'orientation'))
            if (physical or local_geometry) and attr.HasAuthoredValueOpinion():
                attrs[name] = str(attr.Get())
        values[str(prim.GetPath())] = dict(type=prim.GetTypeName(), attrs=attrs,
            apis=sorted(a for a in _apis(prim) if a not in ('PhysicsArticulationRootAPI', 'PhysxArticulationAPI')),
            relationships={rel.GetName(): list(map(str, rel.GetTargets())) for rel in prim.GetRelationships()
                           if rel.GetName().startswith(('physics:', 'physx'))})
    return _digest(values)


def author_carrier_topology(stage, info, root_pose):
    """Author one stronger anonymous layer after cfg spawn, before any reset.

    ``info`` is the original accepted fixed-asset inspection. Return the copied
    floating inspection plus an actual composed readback; referenced layers are
    never saved. The author layer may later be exported alone for reproduction.
    """
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics
    if info.get('layout') is not None:
        _fail('Carrier topology may be authored only once from the fixed inspection')
    root = info['body_paths']['agv'].rsplit('/', 1)[0]
    paths = carrier_paths(root)
    pose = pc._transform(root_pose)
    original = stage.GetPrimAtPath(info['fixed_joint'])
    if (not original.IsActive() or info['articulation_roots'] != [info['fixed_joint']]
            or not original.HasAPI(UsdPhysics.ArticulationRootAPI)
            or any(stage.GetPrimAtPath(paths[k]).IsValid() for k in ('carrier', 'mount'))):
        _fail('Unexpected original root or preexisting carrier/mount')
    before = _body_contract(stage, info)
    attrs = [(a.GetName(), a.GetTypeName(), a.Get()) for a in original.GetAttributes()
             if a.GetName().startswith('physxArticulation:') and a.Get() is not None]
    if not attrs or 'PhysxArticulationAPI' not in _apis(original):
        _fail('Original articulation parameters/API missing before authoring')
    layer = Sdf.Layer.CreateAnonymous('cr12_kinematic_carrier.usda')
    stage.GetSessionLayer().subLayerPaths.insert(0, layer.identifier)
    with Usd.EditContext(stage, layer):
        original.SetActive(False)
        agv = stage.GetPrimAtPath(info['body_paths']['agv'])
        UsdPhysics.ArticulationRootAPI.Apply(agv)
        agv.AddAppliedSchema('PhysxArticulationAPI')
        for name, kind, value in attrs:
            agv.CreateAttribute(name, kind).Set(value)
        UsdPhysics.RigidBodyAPI(agv).CreateKinematicEnabledAttr().Set(False)
        carrier = UsdGeom.Xform.Define(stage, paths['carrier'])
        p, q = pc.pose_to_wxyz(pose)
        carrier.AddTranslateOp().Set(Gf.Vec3d(*p))
        carrier.AddOrientOp().Set(Gf.Quatf(float(q[0]), Gf.Vec3f(*q[1:])))
        body = UsdPhysics.RigidBodyAPI.Apply(carrier.GetPrim())
        body.CreateRigidBodyEnabledAttr().Set(True)
        body.CreateKinematicEnabledAttr().Set(True)
        mass = UsdPhysics.MassAPI.Apply(carrier.GetPrim())
        mass.CreateMassAttr().Set(1.)
        mass.CreateCenterOfMassAttr().Set(Gf.Vec3f(0.))
        mass.CreatePrincipalAxesAttr().Set(Gf.Quatf(1., Gf.Vec3f(0.)))
        mass.CreateDiagonalInertiaAttr().Set(Gf.Vec3f(.01))
        joint = UsdPhysics.FixedJoint.Define(stage, paths['mount'])
        joint.CreateBody0Rel().SetTargets([paths['carrier']])
        joint.CreateBody1Rel().SetTargets([info['body_paths']['agv']])
        joint.CreateLocalPos0Attr().Set(Gf.Vec3f(0.))
        joint.CreateLocalPos1Attr().Set(Gf.Vec3f(0.))
        joint.CreateLocalRot0Attr().Set(Gf.Quatf(1., Gf.Vec3f(0.)))
        joint.CreateLocalRot1Attr().Set(Gf.Quatf(1., Gf.Vec3f(0.)))
        joint.CreateJointEnabledAttr().Set(True)
        joint.CreateExcludeFromArticulationAttr().Set(True)
        joint.CreateCollisionEnabledAttr().Set(False)
    changed = copy.deepcopy(info)
    changed.update(layout=LAYOUT, carrier_paths=paths, articulation_roots=[info['body_paths']['agv']],
                   fixed_bindings=[], carrier_author_layer=layer.identifier,
                   carrier_original_body_contract_sha256=before,
                   carrier_articulation_attributes={name: str(value) for name, _, value in attrs},
                   carrier_initial_pose=pose.tolist())
    evidence = validate_carrier_composition(stage, changed)
    return changed, evidence


def validate_carrier_composition(stage, info):
    """Read final composition, including exact roles and preserved original data."""
    from pxr import Usd, UsdGeom, UsdPhysics
    if info.get('layout') != LAYOUT:
        _fail('Explicit carrier layout missing')
    paths = carrier_paths(info['body_paths']['agv'].rsplit('/', 1)[0])
    if info.get('carrier_paths') != paths:
        _fail('Carrier paths are not derived from the single robot root')
    root = stage.GetPrimAtPath(paths['robot_root'])
    old = stage.GetPrimAtPath(info['fixed_joint'])
    prims = list(Usd.PrimRange(root))
    bodies = [p for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)]
    roots = [str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    joints = [p for p in prims if p.IsA(UsdPhysics.Joint)]
    colliders = [str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)]
    if (old.IsActive() or roots != [info['body_paths']['agv']]
            or sorted(str(p.GetPath()) for p in bodies) != sorted(info['body_paths'].values())
            or sorted(str(p.GetPath()) for p in joints) != sorted(info['joint_paths'].values())
            or sorted(colliders) != sorted(c['path'] for c in info['colliders'])):
        _fail('Composed floating topology does not preserve exact 7/6/10 and unique root',
              roots=roots, bodies=[str(p.GetPath()) for p in bodies], joints=[str(p.GetPath()) for p in joints], colliders=colliders)
    if any(UsdPhysics.RigidBodyAPI(p).GetKinematicEnabledAttr().Get()
           or not UsdPhysics.RigidBodyAPI(p).GetRigidBodyEnabledAttr().Get() for p in bodies):
        _fail('CR12 body became kinematic or disabled')
    agv = stage.GetPrimAtPath(info['body_paths']['agv'])
    if ('PhysxArticulationAPI' not in _apis(agv)
            or any(str(agv.GetAttribute(k).Get()) != v for k, v in info['carrier_articulation_attributes'].items())
            or _body_contract(stage, info) != info['carrier_original_body_contract_sha256']):
        _fail('Original CR12 body/joint/collider or articulation parameters changed')
    cp = stage.GetPrimAtPath(paths['carrier'])
    mp = stage.GetPrimAtPath(paths['mount'])
    if (not cp.IsValid() or cp.GetTypeName() != 'Xform' or not cp.HasAPI(UsdPhysics.RigidBodyAPI)
            or cp.HasAPI(UsdPhysics.ArticulationRootAPI) or not mp.IsA(UsdPhysics.FixedJoint)
            or mp.HasAPI(UsdPhysics.ArticulationRootAPI)
            or any(p.HasAPI(UsdPhysics.CollisionAPI) or p.IsA(UsdGeom.Mesh) for p in Usd.PrimRange(cp))):
        _fail('Carrier/mount type, root API or collision-free composition invalid')
    body = UsdPhysics.RigidBodyAPI(cp)
    mass = UsdPhysics.MassAPI(cp)
    joint = UsdPhysics.FixedJoint(mp)
    if (not body.GetRigidBodyEnabledAttr().Get() or not body.GetKinematicEnabledAttr().Get()
            or not joint.GetJointEnabledAttr().Get() or not joint.GetExcludeFromArticulationAttr().Get()
            or joint.GetCollisionEnabledAttr().Get()
            or list(map(str, joint.GetBody0Rel().GetTargets())) != [paths['carrier']]
            or list(map(str, joint.GetBody1Rel().GetTargets())) != [info['body_paths']['agv']]):
        _fail('Carrier enablement or excluded mount binding changed')
    for p in (cp, mp):
        if any(a.startswith('PhysicsDriveAPI') for a in _apis(p)):
            _fail('Carrier/mount cannot introduce a drive')
    for attr in (joint.GetBreakForceAttr(), joint.GetBreakTorqueAttr()):
        if attr.HasAuthoredValueOpinion():
            _fail('Carrier mount cannot author finite/default break overrides')
    for getter in (joint.GetLocalPos0Attr, joint.GetLocalPos1Attr):
        if not np.array_equal(np.asarray(getter().Get()), np.zeros(3)):
            _fail('Mount positions must remain the frozen identity transform')
    for getter in (joint.GetLocalRot0Attr, joint.GetLocalRot1Attr, mass.GetPrincipalAxesAttr):
        q = getter().Get()
        if float(q.GetReal()) != 1. or not np.array_equal(np.asarray(q.GetImaginary()), np.zeros(3)):
            _fail('Mount/principal orientation must remain identity')
    if (float(mass.GetMassAttr().Get()) != 1.
            or not np.array_equal(np.asarray(mass.GetCenterOfMassAttr().Get()), np.zeros(3))
            or not np.allclose(np.asarray(mass.GetDiagonalInertiaAttr().Get()), [.01]*3, atol=1e-9, rtol=0)):
        _fail('Carrier engineering mass properties changed')
    world = np.asarray(UsdGeom.Xformable(cp).ComputeLocalToWorldTransform(Usd.TimeCode.Default())).T
    p, a = pc.pose_error(world, info['carrier_initial_pose'])
    if p > 1e-7 or a > 1e-7:
        _fail('Carrier initial composed pose differs from frozen B0', position_m=p, rotation_rad=a)
    result = dict(source='final_composed_USD_not_native_parser', layout=LAYOUT, paths=paths,
        old_root_active=bool(old.IsActive()), articulation_roots=roots,
        cr12_body_paths=[str(p.GetPath()) for p in bodies], cr12_joint_paths=[str(p.GetPath()) for p in joints],
        collider_paths=colliders, carrier_kinematic_composed=bool(body.GetKinematicEnabledAttr().Get()),
        carrier_collision_paths=[], mount_body0=[paths['carrier']], mount_body1=[info['body_paths']['agv']],
        mount_excluded=bool(joint.GetExcludeFromArticulationAttr().Get()),
        carrier_mass_kg=float(mass.GetMassAttr().Get()), carrier_com_m=list(mass.GetCenterOfMassAttr().Get()),
        carrier_diagonal_inertia=list(mass.GetDiagonalInertiaAttr().Get()),
        carrier_initial_pose=world.tolist(), original_body_contract_sha256=info['carrier_original_body_contract_sha256'],
        articulation_attributes=copy.deepcopy(info['carrier_articulation_attributes']),
        author_layer=info['carrier_author_layer'], native_kinematic_flag='NOT_AVAILABLE_IN_INSTALLED_VIEW_API')
    result['composition_sha256'] = _digest({k:v for k,v in result.items() if k != 'author_layer'})
    return result


class CarrierNativeProvider:
    """Dedicated one-body native view; composed flags never masquerade as getters."""
    def __init__(self, view, *, path, clock, expected_device='cuda:0', initialization=None, composition=None):
        if expected_device not in ('cpu', 'cuda:0'):
            _fail('Explicit carrier device required')
        self.view, self.path, self.clock, self.expected_device = view, path, clock, expected_device
        self.initialization, self.composition = copy.deepcopy(initialization), copy.deepcopy(composition)
        self.reads = self.target_attempts = self.target_calls = 0
        self.getter_counts, self.getter_metadata, self.reads_by_phase = {}, {}, {}
        self.last_sample = self.partial_raw_read = self._template = None
        self.identity = self._identity()

    def _identity(self):
        if self.view.count != 1 or _paths(self.view.prim_paths) != [self.path] or self.view.max_shapes != 0:
            _fail('Dedicated carrier view count/path/shape identity invalid')
        return dict(view_object_id=id(self.view), count=int(self.view.count), prim_paths=_paths(self.view.prim_paths),
                    max_shapes=int(self.view.max_shapes), device=self.expected_device,
                    kinematic_native_flag='NOT_AVAILABLE_IN_INSTALLED_VIEW_API')

    def _get(self, name, shape, device):
        raw = getattr(self.view, name)()
        self.getter_counts[name] = self.getter_counts.get(name, 0)+1
        copied = raw.clone() if hasattr(raw, 'clone') else raw.copy()
        if hasattr(copied, 'detach'):
            copied = copied.detach().cpu().numpy()
        values = np.asarray(copied)
        meta = dict(shape=list(raw.shape), dtype=str(raw.dtype), device=str(getattr(raw, 'device', 'cpu')))
        self.partial_raw_read['getters'][name] = dict(values=values.tolist(), **meta)
        self.getter_metadata[name] = meta
        if tuple(raw.shape) != shape or str(raw.dtype) not in ('float32', 'torch.float32') or meta['device'] != device or not np.isfinite(values).all():
            _fail('Carrier native getter shape/dtype/device/finite mismatch', getter=name, metadata=meta)
        if name == 'get_transforms':
            self._template = raw.clone() if hasattr(raw, 'clone') else raw.copy()
        return np.array(values, dtype=np.float64, copy=True)

    def read(self, *, phase='S4'):
        before = _clock(self.clock())
        self.partial_raw_read = dict(clock=list(before), phase=phase, getters={}, complete=False)
        if self._identity() != self.identity:
            _fail('Carrier native view identity changed')
        pose = self._get('get_transforms', (1, 7), self.expected_device)[0]
        twist = self._get('get_velocities', (1, 6), self.expected_device)[0]
        com = self._get('get_coms', (1, 7), 'cpu')[0]
        if _clock(self.clock()) != before:
            _fail('Carrier getters crossed physics clock')
        world = _pose_xyzw(pose)
        result = dict(clock=list(before), phase=phase, pose=world,
            pose_xyzw=pose, com_local_xyz_xyzw=com, com_velocity_w=twist,
            link_velocity_w=com_to_link_twist(twist, world, com[:3]),
            source='dedicated_carrier_native_getters', identity=copy.deepcopy(self.identity))
        self.last_sample = result
        self.partial_raw_read['complete'] = True
        self.reads += 1
        self.reads_by_phase[phase] = self.reads_by_phase.get(phase, 0)+1
        return result

    def submit_target(self, pose):
        if self._template is None or self._identity() != self.identity:
            _fail('Carrier target requires the admitted native view/template')
        before = _clock(self.clock())
        p, q = pc.pose_to_wxyz(pose)
        vector = np.r_[p, q[1:], q[0]][None, :].astype(np.float32)
        value = (self._template.new_tensor(vector) if hasattr(self._template, 'new_tensor') else vector.copy())
        # Installed torch frontend represents API uint32 indices as int32,
        # and calls tensor.to(torch.int32): a NumPy input is not accepted there.
        if hasattr(self._template, 'new_tensor'):
            import torch
            indices = self._template.new_tensor([0], dtype=torch.int32)
        else:
            indices = np.array([0], dtype=np.uint32)
        self.index_metadata = dict(api_dtype='uint32', storage_dtype=str(indices.dtype),
                                   device=str(getattr(indices, 'device', 'cpu')), values=[0])
        self.target_attempts += 1
        self.view.set_kinematic_targets(value, indices)
        self.target_calls += 1
        if _clock(self.clock()) != before:
            _fail('Carrier target setter advanced physics')
        return vector[0].tolist()

    def admit_parameters(self):
        before = _clock(self.clock())
        self.partial_raw_read = dict(clock=list(before), phase='INITIAL_PARAMETERS', getters={}, complete=False)
        mass = self._get('get_masses', (1, 1), 'cpu')[0, 0]
        com = self._get('get_coms', (1, 7), 'cpu')[0]
        inertia = self._get('get_inertias', (1, 9), 'cpu')[0].reshape(3, 3)
        self.parameter_readback = dict(clock=list(before), mass_kg=float(mass), com_xyz_xyzw=com.tolist(),
                                      inertia_about_com_body_axes=inertia.tolist(), source='native_rigid_body_getters')
        if (float(mass) != 1. or not np.allclose(com, [0,0,0,0,0,0,1], atol=1e-6, rtol=0)
                or not np.allclose(inertia, np.eye(3)*.01, atol=1e-6, rtol=0)
                or _clock(self.clock()) != before):
            _fail('Carrier native parameters differ from its frozen engineering values', actual=self.parameter_readback)
        self.partial_raw_read['complete'] = True
        return copy.deepcopy(self.parameter_readback)

    def summary(self):
        return dict(identity=copy.deepcopy(self.identity), initialization=copy.deepcopy(self.initialization),
            composition=copy.deepcopy(self.composition), native_reads=self.reads, reads_by_phase=dict(self.reads_by_phase),
            getter_calls=dict(self.getter_counts), getter_metadata=copy.deepcopy(self.getter_metadata),
            target_attempts=self.target_attempts, target_calls=self.target_calls,
            index_metadata=copy.deepcopy(getattr(self, 'index_metadata', None)),
            partial_raw_read=copy.deepcopy(self.partial_raw_read),
            parameter_readback=copy.deepcopy(getattr(self, 'parameter_readback', None)),
            kinematic_flag_source='composed USD only; native view exposes no kinematic flag getter')


def initialize_carrier_view(scene):
    """Once, after warm reset, no physics. Reuse the robot's shared simulation view."""
    from _cr12_runtime_support import _clock as sim_clock
    if scene.get('carrier_profile') != PROFILE_NAME or 'carrier_provider' in scene or 'after_reset' not in scene:
        _fail('Carrier native initialization requires the explicit profile and one completed reset')
    # Full composition was checked immediately before reset. Physics may now
    # write body transforms; those actual values are checked through native I/O.
    composition = copy.deepcopy(scene['carrier_topology'])
    sim, robot = scene['sim'], scene['robot']
    before = sim_clock(sim)
    shared = robot._physics_sim_view
    result = shared.initialize_kinematic_bodies()
    after = sim_clock(sim)
    record = dict(api='SimulationView.initialize_kinematic_bodies', calls=1,
        before_clock=list(before), after_clock=list(after), returned_false=result is False,
        shared_view_object_id=id(shared), hidden_physics_steps=after[0]-before[0])
    scene['recorder'].result['carrier_initialization'] = record
    if result is False or after != before:
        _fail('Carrier initialization failed or advanced physics', initialization=record)
    path = scene['info']['carrier_paths']['carrier']
    view = shared.create_rigid_body_view(path)
    provider = CarrierNativeProvider(view, path=path, clock=lambda:sim_clock(sim),
        expected_device=str(robot.device), initialization=record, composition=composition)
    scene['carrier_provider'] = provider
    scene['carrier_topology'] = composition
    scene['recorder'].result['carrier_topology'] = copy.deepcopy(composition)
    try:
        scene['recorder'].result['carrier_native_parameters'] = provider.admit_parameters()
    finally:
        # Even a setup numerical rejection must retain successfully returned
        # native getters. No extra reads or optional save may replace the error.
        scene['recorder'].result['carrier_native_setup'] = provider.summary()
    return provider


class CarrierMotionWriter(RootMotionWriter):
    """Original agv guards, carrier-only targets, frozen short NAV and no-write PARK."""
    def __init__(self, provider, **kwargs):
        if provider.layout != LAYOUT or provider.carrier_provider is None:
            _fail('Carrier writer requires the explicit floating native provider')
        self.carrier = provider.carrier_provider
        self.carrier_parking_samples = 0
        self.carrier_parking_first_clock = self.carrier_parking_last_clock = None
        self.carrier_metrics = None
        self._captured_clock = None
        self._parking_candidate_clock = None
        super().__init__(provider, **kwargs)

    def prepare(self, pose, *, reference_twist_w, navigation_tick):
        if type(navigation_tick) is not int or not 1 <= navigation_tick <= 120:
            _fail('Short carrier NAV allows exactly the bounded 120 target indices')
        return super().prepare(pose, reference_twist_w=reference_twist_w, navigation_tick=navigation_tick)

    def submit(self, prepared):
        self._ready()
        if prepared is not self._prepared_token or self.pending is None or self.pending['submitted']:
            _fail('Carrier submit requires its one owned unused token')
        command = self.pending
        if _clock(self.provider.clock()) != command['before_clock']:
            _fail('Clock advanced before carrier target submission')
        self.poisoned = True
        self.write_attempts += 1
        try:
            target = self.carrier.submit_target(command['pose'])
            command['submitted'] = True
            self.write_calls += 1
            self.last_navigation_tick = command['navigation_tick']
            immediate = self.provider.diagnostic_snapshot('S2a')
            self.poisoned = False
            return dict(api=TARGET_API, clock=list(command['before_clock']), navigation_tick=self.last_navigation_tick,
                        carrier_target_xyzw=target, root_pose_writes=0, root_velocity_writes=0,
                        immediate_native=immediate)
        except BaseException as exc:
            self.first_failure = dict(mode='CARRIER_TARGET', clock=list(_clock(self.provider.clock())),
                error=str(exc), checks_passed=False, target_submitted=command['submitted'],
                partial_carrier=copy.deepcopy(self.carrier.partial_raw_read),
                diagnostic_packets=copy.deepcopy(self.provider.diagnostic_packets))
            self.last_record = copy.deepcopy(self.first_failure)
            raise

    def _check_spatial(self, sample):
        # Independent carrier packet is already copied by provider.read().
        carrier = sample['carrier']
        if np.max(np.abs(carrier['com_local_xyz_xyzw'][:3])) > 1e-6:
            _fail('Carrier native COM differs from frozen zero COM')
        reference = self.initial['root_pose'] if self.pending is None and self.observations == 0 else (
            self.pending['pose'] if self.pending is not None else self._hold_reference)
        cp, ca = pc.pose_error(carrier['pose'], reference)
        mp, ma = pc.pose_error(carrier['pose'], sample['root_pose'])  # frozen T_CB = I
        ap, aa = pc.pose_error(sample['root_pose'], reference)
        self.carrier_metrics = dict(carrier_position_error_m=cp, carrier_rotation_error_rad=ca,
            mount_position_error_m=mp, mount_rotation_error_rad=ma,
            mount_error_pose_wxyz=_pose_vector(np.linalg.inv(carrier['pose']) @ sample['root_pose']).tolist(),
            agv_total_position_error_m=ap, agv_total_rotation_error_rad=aa,
            budget='agv total retains .0005 m/.001 rad; component diagnostics do not add budget')
        if self.last_record is not None:
            self.last_record.update(carrier_native=_plain(carrier), carrier_metrics=copy.deepcopy(self.carrier_metrics),
                carrier_target_calls=self.carrier.target_calls,
                diagnostic_packets=copy.deepcopy(self.provider.diagnostic_packets))
        super()._check_spatial(sample)
        self._metric('carrier_position_error_m', cp, THRESHOLDS['position_tracking_m'])
        self._metric('carrier_rotation_error_rad', ca, THRESHOLDS['rotation_tracking_rad'])
        self.check_counts['carrier_tracking'] = self.check_counts.get('carrier_tracking', 0)+1
        if self.last_navigation_tick == 120:
            twist = carrier['link_velocity_w']
            self._metric('carrier_parking_linear_speed_mps', np.linalg.norm(twist[:3]), 1e-4)
            self._metric('carrier_parking_angular_speed_rps', np.linalg.norm(twist[3:]), 1e-4)
            clock = sample['clock']
            if self.carrier_parking_last_clock is not None and clock[0] != self.carrier_parking_last_clock[0]+1:
                _fail('Carrier parking samples must be consecutive')
            self._parking_candidate_clock = clock

    def capture_post_physics(self):
        """Run before joint/contact checks; copy once and defer numeric guards."""
        self._ready()
        clock = _clock(self.provider.clock())
        if self._captured_clock is not None or clock[0] != self.last['clock'][0]+1:
            _fail('Raw carrier capture requires one new unconsumed physics step')
        self.last_record = dict(clock=list(clock), mode='RAW_CAPTURE_BEFORE_NUMERIC_GUARDS',
            checks_passed=False, native_numeric_guards='NOT_RUN', physics_occurred=True,
            carrier_target_calls=self.carrier.target_calls)
        try:
            self.provider.diagnostic_snapshot('S4a')
            sample = self.provider.capture_post_physics()
            self._captured_clock = clock
            return sample
        except BaseException as exc:
            self.poisoned = True
            self.last_record.update(error=str(exc), first_capture_error=True)
            raise
        finally:
            sample = self.provider.last_sample
            if sample is not None and sample['clock'] == clock:
                self.last_record.update(actual_root_pose_wxyz=_pose_vector(sample['root_pose']).tolist(),
                    q=sample['q'].tolist(), dq=sample['dq'].tolist(),
                    native_packet=dict(clock=list(clock), source=sample['source'],
                        root_pose_wxyz=_pose_vector(sample['root_pose']).tolist(),
                        body_poses_wxyz={n:_pose_vector(p).tolist() for n,p in sample['body_poses'].items()},
                        root_com_velocity_w=sample['root_com_velocity_w'].tolist(),
                        root_link_velocity_w=sample['root_link_velocity_w'].tolist(),
                        body_com_velocity_w=sample['body_com_velocity_w'].tolist(),
                        body_link_velocity_w=sample['body_link_velocity_w'].tolist(),
                        com_local=sample['com_local'].tolist(), q=sample['q'].tolist(), dq=sample['dq'].tolist()),
                    carrier_native=_plain(sample['carrier']))
            self.last_record.update(partial_native=copy.deepcopy(self.provider.partial_raw_read),
                partial_carrier=copy.deepcopy(self.carrier.partial_raw_read),
                diagnostic_packets=copy.deepcopy(self.provider.diagnostic_packets))
            if self.poisoned:
                self.first_failure = copy.deepcopy(self.last_record)

    def _observe(self, reference_pose, reference_twist, *, moving):
        self._hold_reference = pc._transform(reference_pose)
        try:
            if self._captured_clock != _clock(self.provider.clock()):
                _fail('Carrier observation must consume its pre-guard raw capture')
            result = super()._observe(reference_pose, reference_twist, moving=moving)
            self._captured_clock = None
            if self._parking_candidate_clock is not None:
                clock = self._parking_candidate_clock
                if self.carrier_parking_first_clock is None:
                    self.carrier_parking_first_clock = clock
                self.carrier_parking_last_clock = clock
                self.carrier_parking_samples += 1
                self.check_counts['carrier_parking'] = self.carrier_parking_samples
                self._parking_candidate_clock = None
            self.last_record['carrier_parking_samples'] = self.carrier_parking_samples
            result['record'] = copy.deepcopy(self.last_record)
            result['checks'] = copy.deepcopy(self.check_counts)
            return result
        except BaseException as exc:
            self.poisoned = True
            if self.last_record is None or self.last_record.get('clock') != list(_clock(self.provider.clock())):
                self.last_record = dict(clock=list(_clock(self.provider.clock())), mode='CARRIER_OBSERVE', checks_passed=False)
            self.last_record.update(error=str(exc), checks_passed=False,
                partial_native=copy.deepcopy(self.provider.partial_raw_read), partial_carrier=copy.deepcopy(self.carrier.partial_raw_read),
                diagnostic_packets=copy.deepcopy(self.provider.diagnostic_packets))
            self.first_failure = copy.deepcopy(self.last_record)
            raise

    def summary(self, **kwargs):
        result = super().summary(**kwargs)
        result.update(write_api=TARGET_API, root_write_attempts=0, root_write_calls=0,
            carrier_target_attempts=self.carrier.target_attempts, carrier_target_calls=self.carrier.target_calls,
            carrier_metrics=copy.deepcopy(self.carrier_metrics),
            floating_jacobian_adapter=copy.deepcopy(self.floating_jacobian_adapter),
            carrier_parking=dict(samples=self.carrier_parking_samples,
                first_clock=_plain(self.carrier_parking_first_clock), last_clock=_plain(self.carrier_parking_last_clock),
                span_s=(0. if self.carrier_parking_first_clock is None else
                        self.carrier_parking_last_clock[1]-self.carrier_parking_first_clock[1])),
            evidence_limit='Native carrier targets; current floating CR12/mount GPU qualification requires real evidence')
        if self.clock_contract is not None:
            from _cr12_carrier_motion_profile import candidate_clock_manifest
            result['clock_contract'] = dict(candidate_clock_manifest(), initial_clock=list(self.clock_contract.initial_clock),
                                            admitted_business_ticks=self.clock_contract.max_business_ticks)
        return result

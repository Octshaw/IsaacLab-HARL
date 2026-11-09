"""New-only m/120 Hz rigid candidate; USD imports are local, no App creation.

The carrier collision proxy does not define its mass distribution. Explicit
engineering mass/COM/inertia retain the prior carrier values, not robot data.
"""
from __future__ import annotations

import copy
import math

BODY_PATH = '/World/Carrier'
GROUND_PATH = '/World/Ground'
SCENE_PATH = '/World/physicsScene'


def _attr(prim, name, kind, value):
    prim.CreateAttribute(name, kind, custom=False).Set(value)


def author_minimal_scene(stage):
    from pxr import Gf, Sdf, UsdGeom, UsdPhysics
    if any(p.HasAPI(UsdPhysics.RigidBodyAPI) or p.IsA(UsdPhysics.Scene) for p in stage.Traverse()):
        raise ValueError('Carrier scene requires a fresh empty simulation Stage')
    world = UsdGeom.Xform.Define(stage, '/World')
    stage.SetDefaultPrim(world.GetPrim())
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    stage.SetTimeCodesPerSecond(120.)
    scene = UsdPhysics.Scene.Define(stage, SCENE_PATH)
    scene.CreateGravityDirectionAttr().Set(Gf.Vec3f(0., 0., -1.))
    scene.CreateGravityMagnitudeAttr().Set(9.81)
    prim = scene.GetPrim()
    prim.AddAppliedSchema('PhysxSceneAPI')
    for name, kind, value in (
        ('enableGPUDynamics', Sdf.ValueTypeNames.Bool, True),
        ('broadphaseType', Sdf.ValueTypeNames.Token, 'GPU'),
        ('solverType', Sdf.ValueTypeNames.Token, 'TGS'),
        ('timeStepsPerSecond', Sdf.ValueTypeNames.UInt, 120),
        ('updateType', Sdf.ValueTypeNames.Token, 'Asynchronous'),
        ('enableExternalForcesEveryIteration', Sdf.ValueTypeNames.Bool, True),
    ):
        _attr(prim, 'physxScene:'+name, kind, value)
    carrier = UsdGeom.Cube.Define(stage, BODY_PATH)
    carrier.CreateSizeAttr().Set(.02)
    carrier.AddTranslateOp().Set(Gf.Vec3d(0., 0., .053))
    carrier.AddOrientOp().Set(Gf.Quatf(1., Gf.Vec3f(0.)))
    carrier.CreateDisplayColorAttr().Set([Gf.Vec3f(.1, .5, .9)])
    body = UsdPhysics.RigidBodyAPI.Apply(carrier.GetPrim())
    body.CreateRigidBodyEnabledAttr().Set(True)
    body.CreateKinematicEnabledAttr().Set(True)
    body.CreateSimulationOwnerRel().SetTargets([SCENE_PATH])
    mass = UsdPhysics.MassAPI.Apply(carrier.GetPrim())
    mass.CreateMassAttr().Set(1.)
    mass.CreateCenterOfMassAttr().Set(Gf.Vec3f(0.))
    mass.CreatePrincipalAxesAttr().Set(Gf.Quatf(1., Gf.Vec3f(0.)))
    mass.CreateDiagonalInertiaAttr().Set(Gf.Vec3f(.01))
    ground = UsdGeom.Cube.Define(stage, GROUND_PATH)
    ground.CreateSizeAttr().Set(1.)
    ground.AddTranslateOp().Set(Gf.Vec3d(0., 0., -.01))
    ground.AddScaleOp().Set(Gf.Vec3f(2., 2., .02))
    ground.CreateDisplayColorAttr().Set([Gf.Vec3f(.3)])
    for geom in (carrier, ground):
        UsdPhysics.CollisionAPI.Apply(geom.GetPrim()).CreateCollisionEnabledAttr().Set(True)
        geom.GetPrim().AddAppliedSchema('PhysxCollisionAPI')
        _attr(geom.GetPrim(), 'physxCollision:contactOffset', Sdf.ValueTypeNames.Float, .002)
        _attr(geom.GetPrim(), 'physxCollision:restOffset', Sdf.ValueTypeNames.Float, 0.)
    return {'body_path': BODY_PATH, 'ground_path': GROUND_PATH, 'scene_path': SCENE_PATH,
            'source': 'repo_local_procedural_usd_authoring_before_single_play',
            'robot_assets_loaded': False, 'softbody_or_attachments_created': False}


def _schemas(prim):
    op = prim.GetMetadata('apiSchemas')
    return list(op.ApplyOperations([])) if op else []


def geometry_snapshot(stage):
    """Actual composed static configuration, before PLAY; never native actual."""
    from pxr import Usd, UsdGeom, UsdPhysics
    prims = list(stage.Traverse())
    bodies = [str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)]
    collisions = [str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)]
    scenes = [str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.Scene)]
    joints = [str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.Joint)]
    roots = [str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    soft = [str(p.GetPath()) for p in prims if 'Deformable' in str(_schemas(p))
            or 'Attachment' in p.GetTypeName()]
    result = dict(meters_per_unit=float(UsdGeom.GetStageMetersPerUnit(stage)),
        up_axis=str(UsdGeom.GetStageUpAxis(stage)), time_codes_per_second=stage.GetTimeCodesPerSecond(),
        default_prim=str(stage.GetDefaultPrim().GetPath()), rigid_bodies=bodies, colliders=collisions,
        physics_scenes=scenes, joints=joints, articulation_roots=roots, softbody_or_attachments=soft,
        objects={}, source='composed_USD_before_PLAY_not_native_state')
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_], useExtentsHint=False)
    for name in (BODY_PATH, GROUND_PATH, SCENE_PATH):
        prim = stage.GetPrimAtPath(name)
        if not prim: raise ValueError('Required candidate prim absent: '+name)
        values = {}
        for a in prim.GetAttributes():
            n = a.GetName()
            if a.HasAuthoredValueOpinion() and (n.startswith(('physics:', 'physx', 'xformOp')) or n == 'size'):
                value = a.Get()
                if isinstance(value, (bool, str, int, float)): values[n] = value
                elif hasattr(value, 'GetReal'):
                    values[n] = [float(value.GetReal()), *map(float, value.GetImaginary())]
                else: values[n] = [float(v) for v in value] if n != 'xformOpOrder' else list(value)
        row = dict(path=name, type=prim.GetTypeName(), apis=_schemas(prim), attributes=values,
                   relationships={r.GetName():list(map(str,r.GetTargets())) for r in prim.GetRelationships()})
        if name != SCENE_PATH:
            box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
            row['world_aabb_m'] = [list(map(float, box.GetMin())), list(map(float, box.GetMax()))]
        result['objects'][name] = row
    return result


def validate_geometry(value):
    """No native assumptions: exact topology and declared swept gap admission."""
    problems = []
    def finite(value):
        return type(value) in (int, float) and math.isfinite(value)
    def vector(value, length):
        return isinstance(value, (list, tuple)) and len(value) == length and all(finite(x) for x in value)
    expected = dict(meters_per_unit=1., up_axis='Z', time_codes_per_second=120., default_prim='/World',
        rigid_bodies=[BODY_PATH], physics_scenes=[SCENE_PATH], joints=[], articulation_roots=[],
        softbody_or_attachments=[])
    for key, wanted in expected.items():
        if value.get(key) != wanted: problems.append(key)
    if sorted(value.get('colliders', [])) != sorted([BODY_PATH, GROUND_PATH]): problems.append('colliders')
    try:
        carrier, ground, scene = (value['objects'][p] for p in (BODY_PATH, GROUND_PATH, SCENE_PATH))
        a, g, s = carrier['attributes'], ground['attributes'], scene['attributes']
        required = {'physics:rigidBodyEnabled':True,'physics:kinematicEnabled':True,'physics:collisionEnabled':True,
                    'physics:mass':1., 'physics:centerOfMass':[0.,0.,0.], 'physics:principalAxes':[1.,0.,0.,0.],
                    'xformOp:translate':[0.,0.,.053], 'xformOp:orient':[1.,0.,0.,0.], 'size':.02}
        if any(a.get(k) != v for k,v in required.items()): problems.append('carrier_configuration')
        if set(carrier['apis']) != {'PhysicsRigidBodyAPI','PhysicsCollisionAPI','PhysicsMassAPI','PhysxCollisionAPI'}:
            problems.append('carrier_apis')
        if (carrier['type'] != 'Cube' or ground['type'] != 'Cube'
                or carrier['relationships'].get('physics:simulationOwner') != [SCENE_PATH]):
            problems.append('shape_or_explicit_scene_owner')
        if (len(a.get('physics:diagonalInertia', [])) != 3 or any(abs(x-.01)>1e-8 for x in a['physics:diagonalInertia'])
                or any(x <= 0 or not math.isfinite(x) for x in a['physics:diagonalInertia'])):
            problems.append('explicit_positive_inertia')
        if any(not finite(a.get(k)) or not finite(g.get(k))
               or abs(a[k]-v)>1e-8 or abs(g[k]-v)>1e-8
               for k,v in [('physxCollision:contactOffset',.002),('physxCollision:restOffset',0.)]):
            problems.append('collision_offsets')
        if (g.get('size') != 1. or g.get('xformOp:translate') != [0.,0.,-.01]
                or not vector(g.get('xformOp:scale'), 3)
                or any(abs(x-y)>1e-8 for x,y in zip(g.get('xformOp:scale',[]),[2.,2.,.02]))
                or g.get('physics:collisionEnabled') is not True): problems.append('ground')
        required_scene = {'physxScene:enableGPUDynamics':True,'physxScene:broadphaseType':'GPU',
            'physxScene:solverType':'TGS','physxScene:timeStepsPerSecond':120,
            'physxScene:updateType':'Asynchronous','physxScene:enableExternalForcesEveryIteration':True,
            'physics:gravityDirection':[0.,0.,-1.]}
        if (any(s.get(k) != v for k,v in required_scene.items())
                or not finite(s.get('physics:gravityMagnitude'))
                or abs(s['physics:gravityMagnitude']-9.81)>1e-6):
            problems.append('scene_physics')
        lo, hi = carrier['world_aabb_m']; glo, ghi = ground['world_aabb_m']
        if not all(vector(row, 3) for row in (lo, hi, glo, ghi)):
            raise ValueError('AABB requires four finite three-vectors')
        if (any(abs((hi[i]-lo[i])-.02)>1e-8 for i in range(3))
                or abs(lo[2]-.043)>1e-8 or abs(ghi[2])>1e-8 or lo[2]-ghi[2] <= .004):
            problems.append('initial_or_swept_ground_separation')
        # All frozen A targets translate only X by at most .0003 m; Z gap is unchanged.
        if any(not (glo[i] < lo[i]-.0003 and hi[i]+.0003 < ghi[i]) for i in (0,1)):
            problems.append('ground_extent_for_frozen_targets')
        if any(r for o in (carrier,ground) for name,r in o['relationships'].items() if 'filtered' in name.lower()):
            problems.append('unexpected_collision_filter')
    except (KeyError, TypeError, ValueError) as exc:
        problems.append('malformed_geometry:'+type(exc).__name__)
    return dict(status='PASS' if not problems else 'NOT_ESTABLISHED', problems=problems,
                geometry_source='composed_USD_exact_cube_bounds',
                contract_expectations=dict(minimum_geometric_gap_m=.043,
                    collision_offset_sum_m=.004, frozen_target_translation_preserves_z=True),
                applicable_to_current_geometry=not problems)


def configuration_snapshot(stage, settings, physx, extensions, scene_contract):
    geometry = geometry_snapshot(stage)
    admission = validate_geometry(geometry)
    api = geometry['objects'][SCENE_PATH]['attributes']
    raw = dict(gpu_dynamics=api['physxScene:enableGPUDynamics'],
        broadphase=api['physxScene:broadphaseType'],solver=api['physxScene:solverType'],
        frequency_hz=api['physxScene:timeStepsPerSecond'],update_type=api['physxScene:updateType'],
        external_forces_every_iteration=api['physxScene:enableExternalForcesEveryIteration'],
        gravity_m_s2=api['physics:gravityMagnitude'],gpu_override=int(physx.get_overwrite_gpu_setting()),
        fabric_enabled=bool(extensions.is_extension_enabled('omni.physx.fabric')),
        tensors_enabled=bool(extensions.is_extension_enabled('omni.physx.tensors')),
        suppress_readback=settings.get('/physics/suppressReadback'),
        output_settings={k:settings.get(k) for k in ('/physics/updateToUsd','/physics/updateVelocitiesToUsd',
            '/physics/cudaDevice','/renderer/activeGpu','/app/vulkan')})
    # Contract projection is filled from explicit getters, never by copying a PASS template.
    observed = dict(scene_path=geometry['physics_scenes'][0], meters_per_unit=geometry['meters_per_unit'],
        up_axis=geometry['up_axis'], time_codes_per_second=geometry['time_codes_per_second'],
        rate=raw['frequency_hz'], update_type=raw['update_type'], gpu=raw['gpu_dynamics'],
        broadphase=raw['broadphase'], solver=raw['solver'], fabric_enabled=raw['fabric_enabled'],
        gravity=raw['gravity_m_s2'],external_forces_every_iteration=raw['external_forces_every_iteration'],
        suppress_readback=raw['suppress_readback'])
    problems = list(admission['problems'])
    if observed != scene_contract:
        problems.append('current_scene_differs_from_frozen_contract')
    if raw['gpu_override'] not in (-1,1) or raw['suppress_readback'] is not False or not raw['tensors_enabled']:
        problems.append('effective_backend_or_readback')
    if raw['output_settings']['/physics/updateToUsd'] is not True or raw['output_settings']['/physics/updateVelocitiesToUsd'] is not False:
        problems.append('output_settings')
    return dict(schema='cr12_carrier_transfer_scene_readback_v1', observed=observed,
                admission_problems=problems,evidence=dict(geometry=geometry,raw_settings=raw,geometry_admission=admission))

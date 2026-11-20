"""Independent mounted carrier composition and conservative geometry admission.

USD is imported only by author/readback functions. Asset files are referenced,
never saved. Static USD and caller-supplied native poses remain distinct evidence.
"""
from __future__ import annotations
import ast
import copy
import hashlib
import itertools
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import _cr12_asset_math as am
import _cr12_pose_control as pc
import _cr12_kinematic_carrier as old
from _cr12_transport_envelope import DEFAULT_URDF, load_cr12_geometry
from _cr12_transport_envelope_contract import candidate_manifest
from _cr12_carrier_transfer_scene import _attr
from _cr12_acceleration_diagnostic_contract import SHARED_SPEED_MARGIN_PROFILE
from _cr12_demo_spec import PROFILE as DEMO_PROFILE

ROOT=Path(__file__).resolve().parents[2]
ASSET=DEFAULT_URDF.parent/'usd/cr12_fixed_lift0.usd'
ROBOT='/World/CR12'
CARRIER=ROBOT+'Carrier'
MOUNT=ROBOT+'CarrierMount'
SHAPE=CARRIER+'/Collision'
GROUND='/World/Ground/CollisionPlane'
SCENE='/World/physicsScene'
BODY_PATH=CARRIER
SCENE_PATH=SCENE
SHAPE_CENTER=(-.35,.30,2.)
SIZE=.02
OFFSET=.002
CONFIG=ROOT/'source/isaaclab_assets/isaaclab_assets/robots/rokea_cr12.py'
PRIOR=ROOT/'logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02'


def _sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _plain(value):
    if isinstance(value,(str,bool,int,float)) or value is None:return value
    if hasattr(value,'GetReal'):return [float(value.GetReal()),*map(float,value.GetImaginary())]
    if hasattr(value,'tolist'):return value.tolist()
    if isinstance(value,dict):return {str(k):_plain(v) for k,v in value.items()}
    return [_plain(v) for v in value]


def selected_configuration():
    """Bind the previous actual selection to the unchanged approved config source."""
    values={}
    for node in ast.parse(CONFIG.read_text(encoding='utf-8')).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            try:values[node.targets[0].id]=ast.literal_eval(node.value)
            except (ValueError,TypeError):pass
    result=json.loads((PRIOR/'result.json').read_text(encoding='utf-8'))
    selected=copy.deepcopy(result['pd_selection'])
    if (selected['name']!='baseline' or selected.get('changed_joints')!=[]
            or selected['stiffness']!=list(values['STIFFNESS']) or selected['damping']!=list(values['DAMPING'])
            or selected['effort_limits']!=list(values['EFFORT_LIMITS']) or selected['velocity_limit']!=values['VELOCITY_LIMIT']):
        raise ValueError('Previous actual carrier PD and original configuration disagree')
    prior=json.loads((PRIOR/'preflight.json').read_text(encoding='utf-8'))
    path=CONFIG.relative_to(ROOT).as_posix()
    bindings=[mapping[path] for mapping in prior.values() if isinstance(mapping,dict) and path in mapping]
    if not bindings or any(value!=_sha(CONFIG) for value in bindings):
        raise ValueError('Previous carrier preflight does not bind current config source')
    config=SimpleNamespace(**{key:values[key] for key in ('ASSET_MODEL_ID','EXPECTED_TOTAL_MASS_KG',
        'STIFFNESS','DAMPING','EFFORT_LIMITS','VELOCITY_LIMIT','CONTACT_OFFSET','REST_OFFSET')})
    config.PHYSICS_DT=1./120.
    return selected,config


def geometry_manifest():
    return dict(schema='cr12_mounted_transfer_geometry_v1',robot=ROBOT,carrier=CARRIER,mount=MOUNT,
        shape=SHAPE,shape_type='Cube',size_m=SIZE,shape_center_carrier_m=list(SHAPE_CENTER),
        shape_orientation_wxyz=[1.,0.,0.,0.],carrier_mass_kg=1.,carrier_com=[0.,0.,0.],
        carrier_diagonal_inertia=[.01,.01,.01],mass_distribution_is_engineering_property=True,
        cr12_bodies=7,cr12_dofs=6,cr12_colliders=10,total_bodies=8,total_joints=7,total_colliders=12,
        ground=GROUND,ground_type='Plane',ground_axis='Z',ground_z_world_m=0.,
        contact_offset_each_m=OFFSET,additional_filtered_pairs=[],mount_collision_enabled=False,
        envelope=candidate_manifest(),native_geometry_recheck_required=True)


geometry_contract=geometry_manifest


def _matrix(prim):
    from pxr import Usd,UsdGeom
    return np.asarray(UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default()),dtype=float).T


def _inspect(stage, robot_root=ROBOT):
    """Read the actual referenced 7/6/10 without loading PhysxSchema/Kit."""
    from pxr import Usd,UsdGeom,UsdPhysics
    prims=list(Usd.PrimRange(stage.GetPrimAtPath(robot_root)))
    bodies={p.GetName():str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)}
    joints={p.GetName():str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.RevoluteJoint)}
    fixed=[str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.FixedJoint)]
    roots=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    if set(bodies)!=set(am.BODY_NAMES) or set(joints)!=set(am.JOINT_NAMES) or len(fixed)!=1 or roots!=fixed:
        raise ValueError('Original fixed robot topology differs')
    colliders=[];values={}
    for name,path in bodies.items():
        mass=UsdPhysics.MassAPI(stage.GetPrimAtPath(path));q=mass.GetPrincipalAxesAttr().Get()
        diagonal=np.asarray(mass.GetDiagonalInertiaAttr().Get(),dtype=float)
        rotation=am.quaternion_matrix(_plain(q),order='wxyz')
        values[name]=dict(mass=float(mass.GetMassAttr().Get()),com=_plain(mass.GetCenterOfMassAttr().Get()),
            diagonalInertia=diagonal.tolist(),principalAxes_wxyz=_plain(q),inertia3x3=(rotation@np.diag(diagonal)@rotation.T).tolist(),path=path)
    for prim in prims:
        if not prim.HasAPI(UsdPhysics.CollisionAPI):continue
        owner=prim
        while owner and str(owner.GetPath()) not in bodies.values():owner=owner.GetParent()
        if not owner or not prim.IsA(UsdGeom.Mesh):raise ValueError('Original collider type or owner differs')
        points=np.asarray(UsdGeom.Mesh(prim).GetPointsAttr().Get(),dtype=float)
        transform=np.linalg.inv(_matrix(owner))@_matrix(prim)
        points=points@transform[:3,:3].T+transform[:3,3]
        if len(points)<4 or not np.isfinite(points).all():raise ValueError('Invalid original mesh geometry')
        colliders.append(dict(path=str(prim.GetPath()),body=owner.GetName(),local_bbox_min=points.min(0).tolist(),
            local_bbox_max=points.max(0).tolist(),point_count=len(points),
            approximation=str(UsdPhysics.MeshCollisionAPI(prim).GetApproximationAttr().Get()),
            contact_offset=float(prim.GetAttribute('physxCollision:contactOffset').Get()),
            rest_offset=float(prim.GetAttribute('physxCollision:restOffset').Get())))
    if len(colliders)!=10:raise ValueError('Original ten collision shapes required')
    frames=dict(elevate=bodies['agv']+'/elevate',base_link=bodies['agv']+'/base_link',
        tool=bodies['link_6']+'/tool',scanner=bodies['link_6']+'/tool/scanner')
    return dict(body_paths=bodies,joint_paths=joints,fixed_joint=fixed[0],articulation_roots=roots,
        frame_paths=frames,colliders=colliders,bodies=values,fixed_bindings=[[],[bodies['agv']]])


def author_mounted_world(stage):
    """Single fresh world author shared by the legacy and plural composition."""
    from pxr import Gf,Sdf,UsdGeom,UsdPhysics
    if any(p.HasAPI(UsdPhysics.RigidBodyAPI) or p.IsA(UsdPhysics.Scene) for p in stage.Traverse()):
        raise ValueError('Fresh empty Stage required')
    world=UsdGeom.Xform.Define(stage,'/World');stage.SetDefaultPrim(world.GetPrim())
    UsdGeom.SetStageMetersPerUnit(stage,1.);UsdGeom.SetStageUpAxis(stage,'Z');stage.SetTimeCodesPerSecond(120.)
    physics=UsdPhysics.Scene.Define(stage,SCENE)
    physics.CreateGravityDirectionAttr().Set(Gf.Vec3f(0,0,-1));physics.CreateGravityMagnitudeAttr().Set(9.81)
    physics.GetPrim().AddAppliedSchema('PhysxSceneAPI')
    for key,kind,value in (('enableGPUDynamics',Sdf.ValueTypeNames.Bool,True),
        ('broadphaseType',Sdf.ValueTypeNames.Token,'GPU'),('solverType',Sdf.ValueTypeNames.Token,'TGS'),
        ('timeStepsPerSecond',Sdf.ValueTypeNames.UInt,120),('updateType',Sdf.ValueTypeNames.Token,'Asynchronous'),
        ('enableExternalForcesEveryIteration',Sdf.ValueTypeNames.Bool,True)):_attr(physics.GetPrim(),'physxScene:'+key,kind,value)
    # Exact original ground collision semantics, from installed add_ground_plane.
    ground=UsdGeom.Xform.Define(stage,'/World/Ground')
    ground.AddTranslateOp().Set(Gf.Vec3f(0));ground.AddOrientOp().Set(Gf.Quatf(1));ground.AddScaleOp().Set(Gf.Vec3f(1))
    visual=UsdGeom.Mesh.Define(stage,'/World/Ground/CollisionMesh')
    visual.CreatePointsAttr().Set([Gf.Vec3f(-5,-5,0),Gf.Vec3f(5,-5,0),Gf.Vec3f(5,5,0),Gf.Vec3f(-5,5,0)])
    visual.CreateFaceVertexCountsAttr().Set([4]);visual.CreateFaceVertexIndicesAttr().Set([0,1,2,3])
    plane=UsdGeom.Plane.Define(stage,GROUND);plane.CreateAxisAttr().Set('Z');plane.CreatePurposeAttr().Set('guide')
    UsdPhysics.CollisionAPI.Apply(plane.GetPrim()).CreateCollisionEnabledAttr().Set(True)
    plane.GetPrim().AddAppliedSchema('PhysxCollisionAPI')
    _attr(plane.GetPrim(),'physxCollision:contactOffset',Sdf.ValueTypeNames.Float,OFFSET)
    _attr(plane.GetPrim(),'physxCollision:restOffset',Sdf.ValueTypeNames.Float,0.)


def author_mounted_instance(stage, *, robot_root=ROBOT, initial_position=(0.,0.,.053), initial_yaw=0., plural_instance=False, collision_refinement_config=None):
    """One explicit namespace; requires the already-authored shared world."""
    from pxr import Gf,Sdf,UsdGeom,UsdPhysics
    if not stage.GetPrimAtPath(SCENE).IsValid() or stage.GetPrimAtPath(robot_root).IsValid():
        raise ValueError('Existing common world and new unique robot namespace required')
    paths=old.carrier_paths(robot_root);carrier_path=paths['carrier'];shape_path=carrier_path+'/Collision'
    selected,config=selected_configuration();expected=am.validate_derived(DEFAULT_URDF)
    robot=UsdGeom.Xform.Define(stage,robot_root);robot.GetPrim().GetReferences().AddReference(str(ASSET))
    robot.ClearXformOpOrder();robot.AddTranslateOp().Set(Gf.Vec3d(*initial_position))
    if initial_yaw:
        robot.AddOrientOp(precision=UsdGeom.XformOp.PrecisionDouble).Set(Gf.Quatd(math.cos(initial_yaw/2),Gf.Vec3d(0,0,math.sin(initial_yaw/2))))
    info=_inspect(stage,robot_root)
    # The requested pose belongs to the AGV link, not the asset root. Resolve
    # its composed offset before authoring the carrier or fixed-joint frames.
    from _cr12_mobile_base import se2_pose
    desired_agv=se2_pose(*initial_position,initial_yaw)
    authored_root=_matrix(robot.GetPrim())
    root_to_agv=np.linalg.inv(authored_root)@_matrix(stage.GetPrimAtPath(info['body_paths']['agv']))
    resolved_root=desired_agv@np.linalg.inv(root_to_agv)
    if not np.allclose(resolved_root,authored_root,atol=1e-12,rtol=0):
        robot.ClearXformOpOrder()
        robot.AddTransformOp().Set(Gf.Matrix4d(*resolved_root.T.reshape(-1).tolist()))
    # Same cfg and contact-report opinions as the accepted carrier scene. No
    # root/joint state setters and no asset Save are involved.
    for path in info['body_paths'].values():
        prim=stage.GetPrimAtPath(path);UsdPhysics.RigidBodyAPI(prim).CreateKinematicEnabledAttr().Set(False)
        prim.AddAppliedSchema('PhysxRigidBodyAPI');prim.AddAppliedSchema('PhysxContactReportAPI')
        _attr(prim,'physxRigidBody:disableGravity',Sdf.ValueTypeNames.Bool,False)
        _attr(prim,'physxContactReport:threshold',Sdf.ValueTypeNames.Float,0.)
    _attr(robot.GetPrim(),'physxRigidBody:sleepThreshold',Sdf.ValueTypeNames.Float,0.)
    root=stage.GetPrimAtPath(info['fixed_joint'])
    for key,kind,value in (('enabledSelfCollisions',Sdf.ValueTypeNames.Bool,True),
        ('solverPositionIterationCount',Sdf.ValueTypeNames.Int,8),('solverVelocityIterationCount',Sdf.ValueTypeNames.Int,2)):
        _attr(root,'physxArticulation:'+key,kind,value)
    for i,name in enumerate(am.JOINT_NAMES):
        prim=stage.GetPrimAtPath(info['joint_paths'][name]);drive=UsdPhysics.DriveAPI(prim,'angular')
        drive.CreateTypeAttr().Set('force');drive.CreateStiffnessAttr().Set(selected['stiffness'][i]*math.pi/180.)
        drive.CreateDampingAttr().Set(selected['damping'][i]*math.pi/180.);drive.CreateMaxForceAttr().Set(selected['effort_limits'][i])
        prim.AddAppliedSchema('PhysxJointAPI')
        _attr(prim,'physxJoint:maxJointVelocity',Sdf.ValueTypeNames.Float,selected['velocity_limit']*180./math.pi)
    # Read the composed AGV origin, rather than applying the root coordinates to a COM/carrier.
    root_pose=_matrix(stage.GetPrimAtPath(info['body_paths']['agv']))
    info,original_overlay=old.author_carrier_topology(stage,info,root_pose)
    carrier=stage.GetPrimAtPath(carrier_path)
    UsdPhysics.RigidBodyAPI(carrier).CreateSimulationOwnerRel().SetTargets([SCENE])
    carrier.AddAppliedSchema('PhysxContactReportAPI');_attr(carrier,'physxContactReport:threshold',Sdf.ValueTypeNames.Float,0.)
    shape=UsdGeom.Cube.Define(stage,shape_path);shape.CreateSizeAttr().Set(SIZE)
    shape.AddTranslateOp().Set(Gf.Vec3d(*SHAPE_CENTER));shape.AddOrientOp().Set(Gf.Quatf(1))
    UsdPhysics.CollisionAPI.Apply(shape.GetPrim()).CreateCollisionEnabledAttr().Set(True)
    shape.GetPrim().AddAppliedSchema('PhysxCollisionAPI')
    _attr(shape.GetPrim(),'physxCollision:contactOffset',Sdf.ValueTypeNames.Float,OFFSET)
    _attr(shape.GetPrim(),'physxCollision:restOffset',Sdf.ValueTypeNames.Float,0.)
    info['mounted_transfer_manifest']=geometry_manifest()
    info['plural_instance']=bool(plural_instance)
    if collision_refinement_config is not None:
        info['collision_refinement_config']=copy.deepcopy(collision_refinement_config)
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    geometry=geometry_snapshot(stage,info);validation=validate_mounted_geometry(geometry)
    if validation['status']!='PASS':raise ValueError('Mounted geometry not admitted: '+str(validation))
    frames={name:np.linalg.inv(_matrix(stage.GetPrimAtPath(info['body_paths']['agv' if name in ('elevate','base_link') else 'link_6'])))
        @_matrix(stage.GetPrimAtPath(path)) for name,path in info['frame_paths'].items()}
    context=dict(info=info,expected=expected,model=model,configuration=config,selected_pd=selected,
        geometry=geometry,geometry_admission=validation,frames=frames,ground_path=GROUND,carrier_path=carrier_path,
        initial_frame_mapping=dict(desired_agv_world=desired_agv.tolist(),root_world=_matrix(robot.GetPrim()).tolist(),
            root_to_agv=root_to_agv.tolist(),actual_agv_world=root_pose.tolist()),
        envelope_geometry=load_cr12_geometry(),original_overlay=original_overlay,source_sha256={str(ASSET):_sha(ASSET),str(CONFIG):_sha(CONFIG),
            str(PRIOR/'result.json'):_sha(PRIOR/'result.json'),str(PRIOR/'preflight.json'):_sha(PRIOR/'preflight.json')})
    from _cr12_authored_collision_refinement import restore_context
    restore_context(context)
    return context



def author_mounted_scene(stage):
    author_mounted_world(stage)
    return author_mounted_instance(stage)


def geometry_snapshot(stage,info):
    from pxr import Usd,UsdGeom,UsdPhysics
    prims=list(stage.Traverse());bodypaths=info['body_paths']
    paths=old.carrier_paths(bodypaths['agv'].rsplit('/',1)[0]);carrier_path=paths['carrier'];mount_path=paths['mount'];shape_path=carrier_path+'/Collision'
    if info.get('plural_instance'):
        prims=[p for p in prims if str(p.GetPath()).startswith(paths['robot_root']+'/') or str(p.GetPath()) in (paths['robot_root'],carrier_path,mount_path,shape_path,GROUND,SCENE)]
    def record(path):
        prim=stage.GetPrimAtPath(path)
        if not prim:raise ValueError('Required prim missing: '+path)
        return dict(path=path,type=prim.GetTypeName(),apis=old._apis(prim),active=prim.IsActive(),
            attributes={a.GetName():_plain(a.Get()) for a in prim.GetAttributes() if a.HasAuthoredValueOpinion()
                and (a.GetName().startswith(('physics:','physx','xformOp','drive:')) or a.GetName() in ('size','axis'))},
            relationships={r.GetName():list(map(str,r.GetTargets())) for r in prim.GetRelationships()},
            pose_w=_matrix(prim).tolist() if prim.IsA(UsdGeom.Xformable) else None)
    # Re-read actual mesh points; stored pre-author info cannot substitute them.
    colliders=[];snapshots=[]
    refinement_config=info.get('collision_refinement_config')
    for item in info['colliders']:
        prim=stage.GetPrimAtPath(item['path']);mesh=UsdGeom.Mesh(prim)
        mesh_points=np.asarray(mesh.GetPointsAttr().Get())
        points=np.asarray(mesh_points,dtype=float)
        local=np.linalg.inv(_matrix(stage.GetPrimAtPath(bodypaths[item['body']])))@_matrix(prim)
        points=points@local[:3,:3].T+local[:3,3]
        colliders.append(dict(path=item['path'],body=item['body'],local_bbox_min=points.min(0).tolist(),
            local_bbox_max=points.max(0).tolist(),point_count=len(points),
            points_local_sha256=hashlib.sha256(points.astype('<f8').tobytes()).hexdigest(),
            collision_enabled=UsdPhysics.CollisionAPI(prim).GetCollisionEnabledAttr().Get(),
            approximation=UsdPhysics.MeshCollisionAPI(prim).GetApproximationAttr().Get(),
            contact_offset=prim.GetAttribute('physxCollision:contactOffset').Get(),rest_offset=prim.GetAttribute('physxCollision:restOffset').Get()))
        if refinement_config is not None:
            from _cr12_authored_collision_refinement import CollisionSnapshot
            snapshots.append(CollisionSnapshot.from_mesh_points(item,mesh_points,local,
                body_path=bodypaths[item['body']],scene_path=SCENE,
                approximation=colliders[-1]['approximation'],provenance='ACTUAL_COMPOSED_USD_BEFORE_PLAY',
                profile=refinement_config['profile']))
    paths=[carrier_path,shape_path,mount_path,GROUND,SCENE,*bodypaths.values(),*info['joint_paths'].values(),*info['frame_paths'].values()]
    result=dict(schema='cr12_mounted_transfer_composed_v1',source='actual_composed_USD_before_PLAY_not_native',
        meters_per_unit=float(UsdGeom.GetStageMetersPerUnit(stage)),up_axis=str(UsdGeom.GetStageUpAxis(stage)),
        time_codes_per_second=stage.GetTimeCodesPerSecond(),instance_paths=dict(carrier=carrier_path,mount=mount_path,shape=shape_path),body_paths=bodypaths,joint_paths=info['joint_paths'],
        frame_paths=info['frame_paths'],colliders=colliders,
        original_body_contract_sha256=old._body_contract(stage,info),expected_body_contract_sha256=info['carrier_original_body_contract_sha256'],
        old_world_joint_active=stage.GetPrimAtPath(info['fixed_joint']).IsActive(),
        rigid_bodies=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)],
        joints=[str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.Joint)],
        collision_paths=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)],
        articulation_roots=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.ArticulationRootAPI)],
        physics_scenes=[str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.Scene)],
        filtered_pairs={str(p.GetPath()):list(map(str,UsdPhysics.FilteredPairsAPI(p).GetFilteredPairsRel().GetTargets()))
            for p in prims if p.HasAPI(UsdPhysics.FilteredPairsAPI)},objects={path:record(path) for path in paths})
    if refinement_config is not None:
        from _cr12_authored_collision_refinement import pack_snapshots
        result['collision_refinement']=pack_snapshots(snapshots,refinement_config)
        if refinement_config.get('carrier_geometry_mode')=='carrier_authored_cube_obb_v1':
            from _cr12_carrier_box_refinement import snapshot
            result['carrier_box_refinement']=snapshot(result)
    return result


def _pose(value):
    value=np.asarray(value,dtype=float)
    if value.shape!=(4,4) or not np.isfinite(value).all() or not np.allclose(value[3],[0,0,0,1],atol=1e-10,rtol=0):
        raise ValueError('Finite homogeneous pose required')
    if not np.allclose(value[:3,:3].T@value[:3,:3],np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(value[:3,:3])<=0:
        raise ValueError('Rigid proper rotation required')
    return value


def _bounds(lo,hi,pose):
    lo,hi=np.asarray(lo,dtype=float),np.asarray(hi,dtype=float)
    if lo.shape!=(3,) or hi.shape!=(3,) or not np.isfinite([lo,hi]).all() or np.any(lo>=hi):raise ValueError('Invalid finite local bounds')
    points=np.asarray(list(itertools.product(*zip(lo,hi))))@pose[:3,:3].T+pose[:3,3]
    return points.min(0),points.max(0)


def check_native_geometry(raw,body_poses_w,carrier_pose_w):
    """No native calls: independently check supplied current poses against raw meshes."""
    if set(body_poses_w)!=set(am.BODY_NAMES):raise ValueError('All seven actual body poses required')
    poses={name:_pose(value) for name,value in body_poses_w.items()};carrier=_pose(carrier_pose_w)
    center=np.eye(4);center[:3,3]=SHAPE_CENTER
    shape_w=carrier@center;lo,hi=_bounds([-SIZE/2]*3,[SIZE/2]*3,shape_w)
    inverse=np.linalg.inv(poses['agv']);blo,bhi=_bounds([-SIZE/2]*3,[SIZE/2]*3,inverse@shape_w)
    envelope=candidate_manifest()['bounds_B_m'];remaining=np.concatenate((blo-envelope['lower'],np.asarray(envelope['upper'])-bhi))
    pair_proofs=[];problems=[]
    if remaining.min() < -1e-10:problems.append('carrier_shape_outside_original_envelope')
    if lo[2]<=2*OFFSET:problems.append('carrier_shape_ground_clearance')
    if len(raw['colliders'])!=10:raise ValueError('Original ten collider enclosures required')
    for item in raw['colliders']:
        rlo,rhi=_bounds(item['local_bbox_min'],item['local_bbox_max'],poses[item['body']])
        gaps=np.maximum(rlo-hi,lo-rhi);axis=int(gaps.argmax());gap=float(gaps[axis])
        pair_proofs.append(dict(path=item['path'],separation_axis='xyz'[axis],geometric_axis_gap_m=gap,
            clearance_after_contact_offsets_m=gap-2*OFFSET))
        if gap<=2*OFFSET:
            if 'carrier_box_refinement' in raw:
                from _cr12_carrier_box_refinement import refine
                proof=refine(raw,item,poses[item['body']],carrier,dict(pair_proofs[-1]))
                pair_proofs[-1]['refinement']=proof
                if proof['separated']:continue
            problems.append('carrier_shape_overlap_or_contact_reserve:'+item['path'])
    return dict(status='PASS' if not problems else 'NOT_ESTABLISHED',problems=problems,
        source='supplied_current_body_poses_and_composed_mesh_enclosures_not_native_getters_here',
        shape_world_aabb=[lo.tolist(),hi.tolist()],shape_B_aabb=[blo.tolist(),bhi.tolist()],
        minimum_envelope_margin_m=float(remaining.min()),ground_clearance_m=float(lo[2]),pairs=pair_proofs,
        additional_filtered_pairs=[],native_contact_qualification=False)


def validate_mounted_geometry(raw):
    problems=[];proof=None
    try:
        bodies=raw['body_paths'];objects=raw['objects']
        paths=raw.get('instance_paths',dict(carrier=CARRIER,shape=SHAPE,mount=MOUNT))
        carrier_path,shape_path,mount_path=(paths[k] for k in ('carrier','shape','mount'))
        carrier=objects[carrier_path];shape=objects[shape_path];mount=objects[mount_path]
        if (set(bodies)!=set(am.BODY_NAMES) or set(raw['joint_paths'])!=set(am.JOINT_NAMES)
                or set(raw['rigid_bodies'])!={*bodies.values(),carrier_path}
                or set(raw['joints'])!={*raw['joint_paths'].values(),mount_path}
                or set(raw['collision_paths'])!={*(r['path'] for r in raw['colliders']),GROUND,shape_path}
                or len(raw['colliders'])!=10 or raw['articulation_roots']!=[bodies['agv']]
                or raw['physics_scenes']!=[SCENE] or raw['old_world_joint_active'] is not False):problems.append('exact_floating_topology')
        if raw['original_body_contract_sha256']!=raw['expected_body_contract_sha256']:problems.append('original_physical_contract_changed')
        if (raw['meters_per_unit']!=1. or raw['up_axis']!='Z' or raw['time_codes_per_second']!=120.
                or any(raw['filtered_pairs'].values())):problems.append('units_or_filtering')
        a=carrier['attributes'];s=shape['attributes'];m=mount['attributes']
        if (carrier['type']!='Xform' or a.get('physics:rigidBodyEnabled') is not True or a.get('physics:kinematicEnabled') is not True
                or not {'PhysicsRigidBodyAPI','PhysicsMassAPI','PhysxContactReportAPI'}<=set(carrier['apis'])
                or a.get('physics:mass')!=1. or a.get('physics:centerOfMass')!=[0.,0.,0.]
                or a.get('physics:principalAxes')!=[1.,0.,0.,0.]
                or np.asarray(a['physics:diagonalInertia']).shape!=(3,)
                or not np.allclose(a['physics:diagonalInertia'],[.01]*3,rtol=0,atol=1e-9)
                or carrier['relationships'].get('physics:simulationOwner')!=[SCENE]):problems.append('carrier_mass_or_role')
        local=np.eye(4);local[:3,3]=SHAPE_CENTER
        if (shape['type']!='Cube' or s.get('size')!=SIZE or s.get('xformOp:translate')!=list(SHAPE_CENTER)
                or s.get('xformOp:orient')!=[1.,0.,0.,0.] or s.get('physics:collisionEnabled') is not True
                or not np.allclose(_pose(shape['pose_w']),_pose(carrier['pose_w'])@local,atol=1e-10,rtol=0)
                or any('RigidBody' in api or 'MassAPI' in api for api in shape['apis'])):problems.append('new_shape')
        if (mount['type']!='PhysicsFixedJoint' or m.get('physics:jointEnabled') is not True
                or m.get('physics:excludeFromArticulation') is not True or m.get('physics:collisionEnabled') is not False
                or mount['relationships'].get('physics:body0')!=[carrier_path] or mount['relationships'].get('physics:body1')!=[bodies['agv']]
                or any(m.get(k)!=[0.,0.,0.] for k in ('physics:localPos0','physics:localPos1'))
                or any(m.get(k)!=[1.,0.,0.,0.] for k in ('physics:localRot0','physics:localRot1'))
                or any('DriveAPI' in api for api in carrier['apis']+mount['apis'])
                or any(k in m for k in ('physics:breakForce','physics:breakTorque'))):problems.append('excluded_mount')
        ground=objects[GROUND]
        if (ground['type']!='Plane' or ground['attributes'].get('axis')!='Z'
                or ground['attributes'].get('physics:collisionEnabled') is not True
                or not np.allclose(_pose(ground['pose_w']),np.eye(4),atol=1e-10,rtol=0)):problems.append('original_ground')
        for row in (shape,ground):
            for key,wanted in (('physxCollision:contactOffset',OFFSET),('physxCollision:restOffset',0.)):
                actual=row['attributes'].get(key)
                if type(actual) not in (float,int) or not math.isfinite(actual) or abs(actual-wanted)>1e-8:problems.append('collision_offsets')
        for item in raw['colliders']:
            if (item['collision_enabled'] is not True or item['approximation']!='convexHull'
                    or not math.isclose(item['contact_offset'],OFFSET,abs_tol=1e-8) or item['rest_offset']!=0.):problems.append('original_collision')
        for path in bodies.values():
            values=objects[path]['attributes']
            if values.get('physics:kinematicEnabled') is not False or values.get('physxContactReport:threshold')!=0.:problems.append('original_body_role_or_contact')
        proof=check_native_geometry(raw,{name:objects[path]['pose_w'] for name,path in bodies.items()},carrier['pose_w'])
        proof['source']='actual_composed_USD_pose_with_mesh_point_enclosures_not_native_state'
        problems.extend(proof['problems'])
    except (ValueError,KeyError,TypeError,IndexError,np.linalg.LinAlgError) as exc:problems.append('malformed:'+repr(exc))
    return dict(status='PASS' if not problems else 'NOT_ESTABLISHED',problems=problems,geometry_proof=proof,
        original_native_guards_unchanged=True,native_initialization_required=True,additional_filtered_pairs=[])


def configuration_snapshot(stage,settings,physx,extensions,scene_contract,*,context=None):
    if not isinstance(context,dict) or 'info' not in context:raise ValueError('Explicit mounted author context required')
    info=context['info']
    geometry=geometry_snapshot(stage,info);admission=validate_mounted_geometry(geometry)
    attrs=geometry['objects'][SCENE]['attributes']
    raw=dict(gpu_dynamics=attrs['physxScene:enableGPUDynamics'],broadphase=attrs['physxScene:broadphaseType'],
        solver=attrs['physxScene:solverType'],frequency_hz=attrs['physxScene:timeStepsPerSecond'],
        update_type=attrs['physxScene:updateType'],external_forces_every_iteration=attrs['physxScene:enableExternalForcesEveryIteration'],
        gravity_m_s2=attrs['physics:gravityMagnitude'],gpu_override=int(physx.get_overwrite_gpu_setting()),
        fabric_enabled=bool(extensions.is_extension_enabled('omni.physx.fabric')),
        tensors_enabled=bool(extensions.is_extension_enabled('omni.physx.tensors')),
        suppress_readback=settings.get('/physics/suppressReadback'),
        output_settings={key:settings.get(key) for key in ('/physics/updateToUsd','/physics/updateVelocitiesToUsd',
            '/physics/cudaDevice','/renderer/activeGpu','/app/vulkan')})
    observed=dict(scene_path=geometry['physics_scenes'][0],meters_per_unit=geometry['meters_per_unit'],
        up_axis=geometry['up_axis'],time_codes_per_second=geometry['time_codes_per_second'],rate=raw['frequency_hz'],
        update_type=raw['update_type'],gpu=raw['gpu_dynamics'],broadphase=raw['broadphase'],solver=raw['solver'],
        fabric_enabled=raw['fabric_enabled'],gravity=raw['gravity_m_s2'],
        external_forces_every_iteration=raw['external_forces_every_iteration'],suppress_readback=raw['suppress_readback'])
    problems=list(admission['problems'])
    if json.dumps(observed,sort_keys=True,allow_nan=False)!=json.dumps(scene_contract,sort_keys=True,allow_nan=False):
        problems.append('current_scene_differs_from_frozen_contract')
    if raw['gpu_override'] not in (-1,1) or raw['suppress_readback'] is not False or not raw['tensors_enabled']:
        problems.append('effective_backend_or_readback')
    if raw['output_settings']['/physics/updateToUsd'] is not True or raw['output_settings']['/physics/updateVelocitiesToUsd'] is not False:
        problems.append('output_settings')
    return dict(schema='cr12_mounted_transfer_scene_readback_v1',observed=observed,admission_problems=problems,
        evidence=dict(geometry=geometry,geometry_admission=admission,raw_settings=raw))


def validate_current_geometry(context,native_sample,*,execution_phase='PASSIVE',profile=None):
    """Pure current-pose checks; caller owns native capture, freshness and clock guards."""
    from _cr12_runtime_support import _check_geometry,DriveCheckError
    from _cr12_transport_envelope import check_part_bounds
    evidence={};problems=[]
    try:
        active = execution_phase in ('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','FINAL_FEEDBACK','COMPLETION_BLOCK_HOLD') or (
            profile in ('cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1',SHARED_SPEED_MARGIN_PROFILE,DEMO_PROFILE) and execution_phase=='IDLE_MAINTENANCE')
        allowed_active=(profile=='cr12_task_station_arm_positioning_v1' and execution_phase=='ARM_POSITIONING') or (
            profile in ('cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1',SHARED_SPEED_MARGIN_PROFILE,DEMO_PROFILE) and active)
        transport=profile in ('cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1',SHARED_SPEED_MARGIN_PROFILE,DEMO_PROFILE) and execution_phase=='TRANSPORT_JOINT_HOLD'
        if execution_phase!='PASSIVE' and not allowed_active and not transport:
            raise ValueError('Geometry phase requires the explicit positioning profile')
        poses={name:_pose(value) for name,value in native_sample['body_poses'].items()}
        if set(poses)!=set(am.BODY_NAMES):raise ValueError('Current native seven-body packet required')
        q,dq=np.asarray(native_sample['q']),np.asarray(native_sample['dq'])
        if q.shape!=(6,) or dq.shape!=(6,) or not np.isfinite([q,dq]).all():raise ValueError('Current finite q/dq required')
        root=_pose(native_sample['root_pose'])
        position,rotation=pc.pose_error(root,poses['agv'])
        if position>old.THRESHOLDS['root_body_position_m'] or rotation>old.THRESHOLDS['root_body_rotation_rad']:
            raise ValueError('Current root/agv identity exceeds unchanged native guard')
        carrier=_pose(native_sample['carrier']['pose'])
        evidence['carrier_geometry']=check_native_geometry(context['geometry'],poses,carrier)
        if evidence['carrier_geometry']['status']!='PASS':problems.extend(evidence['carrier_geometry']['problems'])
        fine_records=[]
        if (profile==DEMO_PROFILE and 'collision_refinement' in context['geometry']
                and '_collision_refiner' not in context):
            from _cr12_authored_collision_refinement import restore_context
            restore_context(context)
        refiner=context.get('_collision_refiner') if profile==DEMO_PROFILE else None
        # Old contexts keep exactly the old result shape. No snapshot is needed
        # for an independently successful original AABB/OBB fast path.
        if profile==DEMO_PROFILE and 'collision_refinement' in context['geometry']:
            evidence['collision_refinement']=dict(version=context['geometry']['collision_refinement'].get('config',{}).get('version'),
                identity=context['geometry']['collision_refinement'].get('identity'),records=fine_records)
        evidence['original_collision']=dict(status='PASS',minimum_arm_z_world_m=float(
            _check_geometry(context['info']['colliders'],poses,OFFSET,refine=profile==DEMO_PROFILE,
                vertex_refiner=refiner,refinement_records=fine_records)),contact_proven=False)
        if fine_records:
            evidence['original_collision']['status']='OBB_UNRESOLVED_REFINED'
        # The frozen envelope frame is the agv body itself. Root and link
        # getters remain independently checked above; their admitted numerical
        # discrepancy must not translate fixed agv geometry in its own frame.
        inverse=np.linalg.inv(poses['agv']);bounds=[];geometry=context['envelope_geometry']
        for part in geometry.parts:
            lo,hi=_bounds(part.lower,part.upper,inverse@poses[part.body])
            bounds.append(dict(part=part.name,body=part.body,fixed=part.fixed,lower=lo.tolist(),upper=hi.tolist()))
        envelope=check_part_bounds(bounds,candidate=candidate_manifest('integrated_demo' if profile==DEMO_PROFILE else 'strict_body_xy'))
        envelope.update(evidence_kind='source_asset_bounds_transformed_by_current_native_body_poses',
            frame_source='native_sample.body_poses.agv',root_agv_position_error_m=position,
            root_agv_rotation_error_rad=rotation,
            geometry=geometry.metadata(),dynamic_transport_status='NOT_ESTABLISHED')
        evidence['original_envelope']=envelope
        if active:
            envelope['disposition']='ACTIVE_DIAGNOSTIC'
        elif envelope.get('contained') is not True:
            problems.append('original_envelope_not_contained')
    except (ValueError,KeyError,TypeError,np.linalg.LinAlgError,pc.PoseCheckError,DriveCheckError) as exc:
        problems.append(str(exc));evidence['exception']=dict(type=type(exc).__name__,category=getattr(exc,'category','GEOMETRY_NOT_ESTABLISHED'))
    return dict(status='PASS' if not problems else 'NOT_ESTABLISHED',problems=problems,evidence=evidence,
        physics_operations=0,original_numeric_guards_relaxed=False)


def validate_positioning_prediction(context,native_sample,q_cmd,*,profile,execution_phase='ARM_POSITIONING'):
    """Original two FK sanity poses; no native calls or swept-volume claim."""
    if profile not in ('cr12_task_station_arm_positioning_v1','cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1',SHARED_SPEED_MARGIN_PROFILE,DEMO_PROFILE):
        raise ValueError('Prediction requires the explicit positioning profile')
    rows=[]
    for label,poses in context['model'].sanity_samples(native_sample['q'],q_cmd,
            np.asarray(native_sample['body_poses']['agv'])):
        predicted=copy.deepcopy(native_sample)
        predicted['body_poses']=poses
        predicted['q']=(np.asarray(native_sample['q'])+np.asarray(q_cmd))*.5 if label=='midpoint' else np.asarray(q_cmd)
        checked=validate_current_geometry(context,predicted,execution_phase=execution_phase,profile=profile)
        rows.append(dict(label=label,**checked))
    return dict(status='PASS' if all(r['status']=='PASS' for r in rows) else 'NOT_ESTABLISHED',
        evidence_kind='NOMINAL_TWO_FK_SAMPLES_NOT_SWEPT_VOLUME',samples=rows,
        contact_proven=False,physics_operations=0)

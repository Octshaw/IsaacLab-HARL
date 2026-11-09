"""One read-only collision-scene admission and fixed-circle path, no simulator imports."""
from __future__ import annotations
import hashlib
import json
from _cr12_mobile_base_profile import START_POSE, END_POSE
from _cr12_runtime_support import DriveCheckError, _clock
from _cr12_transport_envelope_contract import candidate_manifest
from _cr12_transport_path import CircleFootprint, ObstacleMap, check_path


def admit_motion_scene(scene):
    """Bind the original single-robot scene to its observed collision scope.

    Ground remains separately checked by the original contact/arm-ground guards.
    This inspects loaded colliders, not an unknown real-world obstacle map.
    CPU callers must supply explicit fake stage/scene objects and label evidence.
    """
    before=_clock(scene['sim'])
    world=scene['world'];stage=scene['stage'];physics=scene['usd_physics']
    root=scene['prim_path'];ground=world['ground_path']
    if (root!='/World/CR12' or ground!='/World/Ground/CollisionPlane' or
            len(world['_instances'])!=1 or world['_instances'][0] is not scene or
            world['stage'] is not stage):
        raise DriveCheckError('envelope_motion_scene','Original single CR12/support-ground identity required')
    robot_colliders=[];ground_colliders=[];unexpected=[];top_level=[]
    for prim in stage.Traverse():
        path=str(prim.GetPath())
        if path.startswith('/World/') and path.count('/')==2:
            top_level.append(dict(path=path,type=str(prim.GetTypeName())))
        if not prim.HasAPI(physics.CollisionAPI):continue
        enabled=physics.CollisionAPI(prim).GetCollisionEnabledAttr().Get()
        if enabled is False:continue
        if path.startswith(root+'/'):robot_colliders.append(path)
        elif path==ground:ground_colliders.append(path)
        else:unexpected.append(path)
    expected_colliders={item['path'] for item in scene['info']['colliders']}
    if (not expected_colliders or set(robot_colliders)!=expected_colliders or
            ground_colliders!=[ground] or unexpected):
        raise DriveCheckError('envelope_motion_scene','Loaded collision scene differs from the declared free scene',
            robot_collider_count=len(robot_colliders),ground_colliders=ground_colliders,
            unmodeled_external_colliders=unexpected,
            unexpected_robot_colliders=sorted(set(robot_colliders)-expected_colliders),
            missing_robot_colliders=sorted(expected_colliders-set(robot_colliders)))
    if _clock(scene['sim'])!=before:
        raise DriveCheckError('envelope_motion_scene','Scene inspection crossed a physics boundary')
    scope=dict(status='SCENE_SCOPE_CONFIRMED',clock=list(before),robot_root=root,robot_count=1,
        robot_colliders=sorted(robot_colliders),support_ground=ground,external_obstacle_colliders=[],
        loaded_world_objects=sorted(top_level,key=lambda x:x['path']),
        source='current composed stage CollisionAPI traversal and original world instance registry',
        coverage='loaded collision scene only; original support plane separate; unknown physical maps excluded',
        robot_collider_set_matches_original_inspection=True,
        source_scene_constructor='_cr12_runtime_support.create_fixed_cr12_world/spawn_fixed_cr12_instance',
        scene_mutation_performed=False,physics_steps=0,unknown_real_world_map='NOT_ASSESSED')
    revision=hashlib.sha256(json.dumps(scope,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    scope['scene_identity_sha256']=revision
    bounds=candidate_manifest()['bounds_B_m']
    footprint=CircleFootprint(tuple(bounds['lower']),tuple(bounds['upper']),
        source='frozen strict_body_xy visual union collision; agv origin circle')
    obstacle_map=ObstacleMap((),source=scope['source'],revision=revision,scope=scope['coverage'],
        state='CURRENT_OFFLINE_SNAPSHOT',explicit_empty_scene=True)
    path=check_path(((START_POSE[0],START_POSE[1],START_POSE[3]),
                     (END_POSE[0],END_POSE[1],END_POSE[3])),footprint=footprint,
        obstacle_map=obstacle_map,expected_map_revision=revision,
        source='frozen original B0-to-B1 XY segment and quintic yaw; 720 integer ticks')
    if not path['path_admitted']:
        raise DriveCheckError('envelope_motion_path','Original route failed fixed-circle path admission',result=path)
    return scope,path

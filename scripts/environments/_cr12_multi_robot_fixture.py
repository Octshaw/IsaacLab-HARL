"""Frozen E1/M2/N4 partition inputs and copied actual Scanner distance problem.

The partition is the approved experimental scope, not an IK/reachability claim.
No task order, runtime authority identity or joint command is encoded here.
"""
from __future__ import annotations
import copy
import hashlib
import math
import numpy as np
import _cr12_pose_control as pc
import _cr12_two_task_fixture as original
from _cr12_task_station_planar_handoff import digest

PROFILE = 'cr12_task_station_lifecycle_m2n4_baseline_v1'
GOAL_ENCODING = original.GOAL_ENCODING
GOAL_SHA256 = (*original.GOAL_SHA256,
    '9baa3b7e353785aec1bd8cbffa9cd666d46c17e051c836ed34fd1a11314ccce3',
    'b355b5186ae78b2c20b1b72c55703f3ef88e08f3377a20f2b839a043e8641cca')
FEASIBLE = ((True, True, False, False), (False, False, True, True))

def robot_id(value):
    if type(value) is not int or value not in (0, 1):
        raise ValueError('Explicit robot0 or robot1 required')
    return value

def task_id(value):
    if type(value) is not int or value not in range(4):
        raise ValueError('Explicit task0 through task3 required')
    return value

def require_pair(robot, task, *, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).require_pair(robot,task)
    robot_id(robot); task_id(task)
    if not FEASIBLE[robot][task]:
        raise ValueError('Pair is outside the approved experiment partition')

def paths(robot, *, scenario=None, robot_count=2):
    count=robot_count if scenario is None else scenario.robot_count
    if count not in (2,3) or type(robot) is not int or not 0<=robot<count:raise ValueError('Invalid bounded team robot identity')
    root = '/World/CR12_' + str(robot)
    return dict(robot=root, articulation=root+'/agv', carrier=root+'Carrier',
        mount=root+'CarrierMount', shape=root+'Carrier/Collision',
        camera=root+'/link_6/SingleViewCamera', render_product_name=f'CR12_R{robot}_Capture')

def world_goal(task, *, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).world_goal(task)
    task_id(task)
    goal = original.world_goal(task % 2)
    if task >= 2:
        transform = np.eye(4); transform[1, 3] = 2.
        goal = transform @ goal
    if hashlib.sha256(goal.astype('<f8').tobytes()).hexdigest() != GOAL_SHA256[task]:
        raise ValueError('Frozen Scanner WORLD goal bytes differ')
    return goal.copy()

def station(task, *, robot_id=None, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).station(robot_id,task)
    task_id(task)
    x, y, z, yaw = original.station(task % 2)
    return (x, y+2.*(task//2), z, yaw)

def initial_station(robot, *, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).initial_station(robot)
    return (0., 2.*robot_id(robot), .053, 0.)

def task_input(task, *, robot_id=None, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).task_input(robot_id,task)
    task_id(task)
    value = copy.deepcopy(original.task_input(task % 2))
    goal = world_goal(task)
    value.update(world_goal=goal.tolist(), world_goal_sha256=GOAL_SHA256[task],
        world_goal_bytes_hex=goal.astype('<f8').tobytes().hex(), base_goal_xyzyaw=list(station(task)))
    if task >= 2:
        value.update(source='Frozen original task rigid transform WORLD Y+2m', source_task=task % 2,
            source_goal_sha256=original.GOAL_SHA256[task % 2], world_translation_m=[0., 2., 0.])
    return value

def make_request(model, attempt_id, robot_id, task_id, *, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).make_request(model,attempt_id,robot_id,task_id)
    require_pair(robot_id, task_id)
    if not isinstance(attempt_id, str) or not attempt_id or model is None:
        raise ValueError('Existing model and attempt identity required')
    value = dict(schema='cr12_multi_robot_fixture_request_v1', scope='FIXTURE_ONLY',
        profile=PROFILE, case_id='MULTI_ROBOT_TASK_STATION', attempt_id=attempt_id,
        robot_id=robot_id, task_id=task_id, task=task_input(task_id),
        claim_created=False, production_binding_created=False, authority_transaction=False,
        arm_enable=False, camera_requests=0)
    value['request_sha256'] = digest(value)
    return value

def validate_request(request, model, *, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).validate_request(request,model)
    if not isinstance(request, dict) or request != make_request(model, request.get('attempt_id'),
            request.get('robot_id'), request.get('task_id')):
        raise ValueError('M2 immutable task request changed')
    return world_goal(request['task_id'])

def fixture_manifest(*, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        return require_scenario(scenario).fixture_manifest()
    return dict(schema='cr12_multi_robot_fixed_inputs_v1', E=1, M=2, N=4,
        profile=PROFILE, fixed_before_episode=True, goal_encoding=GOAL_ENCODING,
        derived_urdf_sha256=original.DERIVED_URDF_SHA256, feasible_mask=[list(r) for r in FEASIBLE],
        robots=[dict(robot_id=r, initial_station=list(initial_station(r)), **paths(r)) for r in range(2)],
        tasks=[dict(task_id=t, legal_robot_ids=[t//2], task=task_input(t)) for t in range(4)],
        task_sequence=None, shared_physical_candidates=False, collision_filtering_added=False)

def assignment_problem(samples, *, scenario=None):
    """Physical fields from two copied same-boundary native packets; no FK actual."""
    m,n=(2,4) if scenario is None else (scenario.robot_count,scenario.task_count)
    if len(samples) != m or any(tuple(s['clock']) != tuple(samples[0]['clock']) for s in samples):
        raise ValueError('Two same-boundary copied samples required')
    bases, scanners = [], []
    for r, sample in enumerate(samples):
        expected = paths(r,scenario=scenario)
        if (sample.get('source') != 'independent_native_getters'
                or sample['identity']['root_paths'] != [expected['articulation']]
                or sample['carrier']['identity']['prim_paths'] != [expected['carrier']]):
            raise ValueError('Actual sample robot/view identity differs')
        bases.append(pc._transform(sample['body_poses']['agv']).copy())
        scanners.append(pc.scanner_from_ee(pc._transform(sample['body_poses']['link_6'])))
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        require_scenario(scenario)
    goals = [world_goal(t,scenario=scenario) for t in range(n)]
    xyz = np.asarray([s[:3,3] for s in scanners]); goal_xyz = np.asarray([s[:3,3] for s in goals])
    return dict(base_pos=np.asarray([[b[:3,3] for b in bases]]),
        base_yaw=np.asarray([[math.atan2(b[1,0], b[0,0]) for b in bases]]),
        scanner_pos=xyz[None].copy(), scanner_quat=np.asarray([[pc.pose_to_wxyz(s)[1] for s in scanners]]),
        viewpoint_pos=goal_xyz[None].copy(), viewpoint_quat=np.asarray([[pc.pose_to_wxyz(g)[1] for g in goals]]),
        feasible_mask=np.asarray([FEASIBLE if scenario is None else
            [[scenario.legal_pair(r,t) for t in range(n)] for r in range(m)]], dtype=bool),
        cost_matrix=np.linalg.norm(xyz[:,None,:]-goal_xyz[None,:,:], axis=-1)[None],
        cost_units='m', cost_source='copied actual Scanner WORLD Euclidean distance',
        source_clock=list(samples[0]['clock']),
        **({} if scenario is None else dict(scenario=scenario.identity(),
            feasible_mask_semantics=('PROBE_ONLY_REQUEST_AUTHORIZATION_NOT_CAPABILITY' if scenario.probe_only else
                getattr(scenario, 'feasibility_source', 'approved_workcell_scope')))))

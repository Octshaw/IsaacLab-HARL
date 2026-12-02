"""One authored world, two mounted namespaces, and joint candidate geometry.

USD imports occur only in explicit scene operations. Numeric candidate checks
use original mesh and envelope functions; finite FK poses are not swept safety.
"""
from __future__ import annotations
import copy
import itertools
import numpy as np
import _cr12_pose_control as pc
import _cr12_mounted_transfer_scene as mounted
import _cr12_multi_robot_fixture as fixture
from _cr12_asset_math import BODY_NAMES
from _cr12_carrier_transfer_contract import scene_contract as _carrier_scene_contract
from _cr12_runtime_support import check_cross_geometry, DriveCheckError

SCENE_PATH = mounted.SCENE_PATH
BODY_PATH = fixture.paths(0)['carrier']

def scene_contract(*,scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        require_scenario(scenario)
    return _carrier_scene_contract()

def _workpiece_pair_refinement(scenario):
    # This Layout-B assembly installs the link6_static_mesh_v1 consumer below.
    # Other scenes with collision geometry keep their existing selection.
    if getattr(scenario, 'layout_b_workpiece', False):
        from _cr12_authored_collision_refinement import configuration
        return configuration(scenario.profile, scenario.scenario_id)
    return None


def author_mounted_scene(stage, *, scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        require_scenario(scenario)
    mounted.author_mounted_world(stage)
    m=2 if scenario is None else scenario.robot_count
    fine_config = _workpiece_pair_refinement(scenario)
    robots = [mounted.author_mounted_instance(stage, robot_root=fixture.paths(r,scenario=scenario)['robot'],
        initial_position=fixture.initial_station(r,scenario=scenario)[:3],
        initial_yaw=fixture.initial_station(r,scenario=scenario)[3],plural_instance=True,
        collision_refinement_config=fine_config) for r in range(m)]
    context = dict(schema='cr12_multi_robot_scene_v1', robots=robots, stage_object_id=hex(id(stage)),
        scene_path=SCENE_PATH, ground_path=mounted.GROUND,
        world_author_count=1, robot_author_count=m)
    if scenario is not None:
        context['scenario']=scenario.identity()
        for robot in robots: robot['scenario']=scenario.identity()
    if fine_config is not None:
        from _cr12_layout_b_workpiece import author
        context['workpiece']=author(stage,scenario)
        from _cr12_workpiece_pairs import KEY
        for robot in robots:
            robot['workpiece']=context['workpiece']
            robot['geometry'][KEY]=context['workpiece']
        context['demo_surfaces']=[]
    else:
        from _cr12_demo_surfaces import author as author_demo_surfaces
        context['demo_surfaces']=author_demo_surfaces(stage,scenario)
    context['topology'] = inspect_team_topology(stage, context)
    return context

author_scene = author_mounted_scene

def inspect_team_topology(stage, context):
    from pxr import UsdPhysics
    prims=list(stage.Traverse())
    observed=dict(rigid_bodies=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)],
        joints=[str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.Joint)],
        collisions=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)],
        articulations=[str(p.GetPath()) for p in prims if p.HasAPI(UsdPhysics.ArticulationRootAPI)],
        physics_scenes=[str(p.GetPath()) for p in prims if p.IsA(UsdPhysics.Scene)],
        filtered_pairs={str(p.GetPath()):list(map(str,UsdPhysics.FilteredPairsAPI(p).GetFilteredPairsRel().GetTargets()))
            for p in prims if p.HasAPI(UsdPhysics.FilteredPairsAPI)})
    wanted=dict(rigid_bodies=[],joints=[],collisions=[mounted.GROUND],articulations=[])
    m=len(context['robots'])
    if context.get('workpiece'):wanted['collisions'].append(context['workpiece']['collision_path'])
    for r,ctx in enumerate(context['robots']):
        p=fixture.paths(r,robot_count=m);info=ctx['info']
        if info['body_paths']['agv']!=p['articulation'] or ctx['carrier_path']!=p['carrier']:
            raise ValueError('Actual Stage robot namespace mapping differs')
        wanted['rigid_bodies'].extend([*info['body_paths'].values(),p['carrier']])
        wanted['joints'].extend([*info['joint_paths'].values(),p['mount']])
        wanted['collisions'].extend([*(v['path'] for v in info['colliders']),p['shape']])
        wanted['articulations'].append(p['articulation'])
    for key,paths in wanted.items():
        if len(paths)!=len(set(paths)) or set(observed[key])!=set(paths):
            raise ValueError('Actual shared Stage topology differs: '+key)
    if observed['physics_scenes']!=[SCENE_PATH] or any(observed['filtered_pairs'].values()):
        raise ValueError('One physics scene and no added collision filtering required')
    return dict(observed,status='PASS',rigid_body_count=8*m,joint_count=7*m,collider_count=len(wanted['collisions']),
        original_mesh_count=10*m,carrier_shape_count=m,ground_shape_count=1,
        source='actual_composed_Stage_not_native_mapping')

def configuration_snapshot(stage,settings,physx,extensions,contract,*,context=None):
    if not isinstance(context,dict) or len(context.get('robots',())) not in (2,3):
        raise ValueError('Explicit two-instance scene context required')
    rows=[mounted.configuration_snapshot(stage,settings,physx,extensions,contract,context=c)
        for c in context['robots']]
    topology=inspect_team_topology(stage,context)
    problems=[f'robot{r}:{p}' for r,row in enumerate(rows) for p in row['admission_problems']]
    return dict(schema='cr12_multi_robot_scene_readback_v1', observed=rows[0]['observed'],
        admission_problems=problems,
        evidence=dict(robots=rows,topology=topology,demo_surfaces=context.get("demo_surfaces",[]),workpiece=context.get('workpiece'),
            geometry=rows[0]['evidence']['geometry'],
            geometry_admission=dict(status='PASS' if not problems and topology['status']=='PASS' else 'NOT_ESTABLISHED',
                problems=problems,scope='both per-instance actual composed readbacks and full shared Stage topology')))

def geometry_contract(*,scenario=None):
    if scenario is not None:
        from _cr12_shared_task_scenario import require_scenario
        require_scenario(scenario)
    m=2 if scenario is None else scenario.robot_count
    pairs=m*(m-1)//2
    fine_config = _workpiece_pair_refinement(scenario)
    refinement = {} if fine_config is None else dict(collision_refinement=fine_config)
    return dict(schema='cr12_multi_robot_mounted_geometry_v1',world_count=1,physics_scene_count=1,
        robots=[dict(robot_id=r,**fixture.paths(r,scenario=scenario)) for r in range(m)],
        rigid_body_count=8*m,joint_count=7*m,collider_count=11*m+1+int(getattr(scenario,'layout_b_workpiece',False)),original_mesh_count=10*m,
        carrier_shape_count=m,ground_shape_count=1,original_mesh_cross_pairs=100*pairs,
        carrier_cross_pairs=21*pairs,native_directed_peer_filters=64*m*(m-1),contact_offset_each_m=mounted.OFFSET,
        carrier_mass_kg=1.,carrier_com_local=[0.,0.,0.],carrier_diagonal_inertia=[.01]*3,
        mount_excluded=True,added_collision_filters=[],native_mapping_recheck_required=True,
        **refinement,**({} if scenario is None else dict(scenario=scenario.identity())))

def apply_sleep_off(stage,context,*,timing):
    from _cr12_sleep_off_override import apply_sleep_off as apply
    records=[]
    context['sleep_off_records']=records
    for r,ctx in enumerate(context['robots']):
        records.append(apply(stage,ctx['info'],profile=context.get('scenario',{}).get('profile',fixture.PROFILE),timing=timing))
    return copy.deepcopy(records)

def verify_sleep_off(stage,context,*,timing,phase='BEFORE_FIRST_PLAY'):
    from _cr12_sleep_off_override import verify_sleep_off as verify
    records=context.get('sleep_off_records',())
    if len(records)!=len(context['robots']):raise ValueError('All pre-PLAY sleep-off records required')
    return [verify(stage,c['info'],records[r],phase=phase,timing=timing) for r,c in enumerate(context['robots'])]

def validate_slot_geometry(context,sample,*,phase):
    return mounted.validate_current_geometry(context,sample,execution_phase=phase,
        profile=context.get('scenario',{}).get('profile',fixture.PROFILE))

def _carrier_side_boxes(c,s):
    values=[mounted._bounds(x['local_bbox_min'],x['local_bbox_max'],s['body_poses'][x['body']])
        for x in c['info']['colliders']]
    local=np.eye(4);local[:3,3]=mounted.SHAPE_CENTER
    values.append(mounted._bounds([-mounted.SIZE/2]*3,[mounted.SIZE/2]*3,
        pc._transform(s['carrier']['pose'])@local))
    return [(lo-mounted.OFFSET,hi+mounted.OFFSET) for lo,hi in values]

def cross_geometry(context,samples,*,side_cache=None):
    m=len(context['robots'])
    if len(samples)!=m or m not in (2,3):raise ValueError('Bounded team candidate slots required')
    if m==3:
        checks=[dict(robot_pair=[i,j],**cross_geometry(dict(robots=[context['robots'][i],context['robots'][j]]),[samples[i],samples[j]]))
            for i,j in itertools.combinations(range(m),2)]
        return dict(robot_pairs=checks,logical_shape_pairs=363,contact_proven=False)
    scenes=[dict(c,prim_path=c['info']['body_paths']['agv'].rsplit('/',1)[0]) for c in context['robots']]
    mesh_cache, carrier_cache = (None, None) if side_cache is None else side_cache
    result=check_cross_geometry(scenes[0],samples[0]['body_poses'],scenes[1],samples[1]['body_poses'],side_cache=mesh_cache)
    boxes=[]
    for ctx,sample in zip(context['robots'],samples):
        key=(id(ctx),id(sample))
        if carrier_cache is None:
            side=_carrier_side_boxes(ctx,sample)
        else:
            if key not in carrier_cache:
                carrier_cache[key]=_carrier_side_boxes(ctx,sample)
            side=carrier_cache[key]
        boxes.append(side)
    gaps=[]
    for i,j in itertools.product(range(11),repeat=2):
        if i!=10 and j!=10:continue
        lo0,hi0=boxes[0][i];lo1,hi1=boxes[1][j]
        gap=float(np.max(np.maximum(lo1-hi0,lo0-hi1)));gaps.append(gap)
        if gap<0:raise DriveCheckError('cross_geometry','Cross-carrier candidate overlap',left=i,right=j)
    return dict(result,carrier_cross_pairs=21,carrier_min_axis_gap_m=min(gaps),
        logical_shape_pairs=121,contact_proven=False)

GEOMETRY_SUMMARY_FIELDS=('status','configurations_checked','shape_pairs_each','evidence_kind','physics_operations')


def geometry_record(result, phases, clock, *, measured_sources=None):
    """Compact complete successes linked to the recorded real source boundaries."""
    if measured_sources is not None:
        prior, current = measured_sources
        # References point to the two full team-source packets in this episode.
        from _cr12_native_time import NATIVE_DT, TIME_RESIDUAL_S
        if (isinstance(prior, dict) and isinstance(current, dict)
                and isinstance(prior.get('clock'), list) and len(prior['clock']) == 2
                and isinstance(clock, list) and len(clock) == 2
                and all(isinstance(c[0], (int, np.integer)) and isinstance(c[1], (int, float, np.number))
                        for c in (prior['clock'], clock))
                and type(prior.get('sequence')) is int and type(current.get('sequence')) is int
                and prior['clock'] == result.get('clock')
                and current.get('clock') == clock and clock[0] == prior['clock'][0] + 1
                and abs(clock[1] - prior['clock'][1] - NATIVE_DT) <= TIME_RESIDUAL_S
                and 0 < prior['sequence'] < current['sequence']):
            projected = geometry_record(result, phases, prior['clock'])
            if projected['geometry_evidence'] == 'compact_pass_v1':
                return dict(projected, geometry_evidence='compact_measured_v2',
                            source_boundary=prior, target_boundary=current)
        return dict(geometry_evidence='full_diagnostic_v1', result=result)

    m=len(phases)
    pairs=9*m*(m-1)//2
    local=result.get('local')
    cross=result.get('cross')
    if (set(result)==set(GEOMETRY_SUMMARY_FIELDS).union(('clock','phases','local','cross')) and result['status']=='PASS'
            and result.get('clock')==clock and result.get('phases')==phases
            and result['configurations_checked']==pairs and result['shape_pairs_each']==121
            and isinstance(local,list) and len(local)==m
            and all(isinstance(group,list) and len(group)==3 and all(
                isinstance(check,dict) and check.get('status')=='PASS' and isinstance(check.get('evidence'),dict)
                and {'carrier_geometry','original_collision','original_envelope'}<=check['evidence'].keys()
                and {'physics_operations','original_numeric_guards_relaxed'}<=check.keys()
                and check.get('problems')==[] for check in group) for group in local)
            and isinstance(cross,list) and len(cross)==pairs and all(isinstance(check,dict)
                and check.get('logical_shape_pairs')==121 and {'robot_pair','left','right','logical_pairs','coarse_tests','coarse_separated','fine_pairs_checked',
                     'minimum_axis_gap_m','gap_basis','roots','carrier_cross_pairs','carrier_min_axis_gap_m','contact_proven'}<=check.keys()
                for check in cross)):
        summary=dict(geometry_evidence='compact_pass_v1',result={k:result[k] for k in GEOMETRY_SUMMARY_FIELDS})
        from _cr12_workpiece_pairs import KEY, SHAPES
        pair_rows = [row['evidence'].get(KEY) for group in local for row in group]
        if any(row is not None for row in pair_rows):
            if not all(isinstance(row, dict) and set(row) == SHAPES
                       and all(isinstance(shape, dict) and shape.get('separated') is True
                               for shape in row.values()) for row in pair_rows):
                return dict(geometry_evidence='full_diagnostic_v1', result=result)
            summary[KEY]=[[row['evidence'][KEY] for row in group] for group in local]
        return summary
    return dict(geometry_evidence='full_diagnostic_v1',result=result)


def validate_team_candidates(context,samples,q_commands=None,carrier_poses=None,phases=('PASSIVE','PASSIVE')):
    """Both actuals, simultaneous FK mid/end, and all mixed slot combinations.

    The mount relation comes from each supplied actual carrier/AGV pair. A
    proposed carrier origin is never treated as an AGV station origin.
    """
    m=len(context['robots'])
    if len(samples)!=m or m not in (2,3) or any(tuple(s['clock'])!=tuple(samples[0]['clock']) for s in samples):
        raise ValueError('Joint geometry requires one common completed clock')
    if len(phases)!=m:raise ValueError('Each slot requires its own session phase')
    q_commands=(None,)*m if q_commands is None else q_commands
    carrier_poses=(None,)*m if carrier_poses is None else carrier_poses
    if len(q_commands)!=m or len(carrier_poses)!=m:raise ValueError('One joint/carrier candidate row per robot required')
    variants=[];local_results=[]
    for r,(ctx,s) in enumerate(zip(context['robots'],samples)):
        q0=pc._array(s['q'],(6,),'actual q');q1=q0 if q_commands[r] is None else pc._array(q_commands[r],(6,),'candidate q')
        c0=pc._transform(s['carrier']['pose']);c1=c0 if carrier_poses[r] is None else pc._transform(carrier_poses[r])
        b0=pc._transform(s['body_poses']['agv']);mount=np.linalg.inv(c0)@b0
        p0,w0=pc.pose_to_wxyz(c0);p1,w1=pc.pose_to_wxyz(c1)
        # Quaternion shortest-arc normalized interpolation is exact at endpoints
        # and for the midpoint of this planar carrier segment.
        if np.dot(w0,w1)<0:w1=-w1
        wm=w0+w1;wm=wm/np.linalg.norm(wm)
        cm=pc.pose_from_wxyz((p0+p1)*.5,wm)
        rows=[s]
        for u,c in ((.5,cm),(1.,c1)):
            v=copy.deepcopy(s);q=q0+u*(q1-q0);base=c@mount
            v.update(q=q.copy(),root_pose=base.copy(),body_poses=ctx['model'].forward(q,base))
            v['carrier']['pose']=c.copy();rows.append(v)
        checks=[validate_slot_geometry(ctx,v,phase=phases[r]) for v in rows]
        from _cr12_workpiece_pairs import KEY, require_pairs
        if KEY in ctx.get('geometry',{}):
            for variant,check in zip(rows,checks):
                check['evidence'][KEY]=require_pairs(ctx,variant['body_poses']['link_6'])
        if any(x['status']!='PASS' for x in checks):
            raise ValueError('Robot local candidate geometry failed: '+str(dict(robot_id=r,checks=checks)))
        variants.append(rows);local_results.append(checks)
    side_cache=({}, {})  # Variants and contexts stay alive throughout this call.
    cross=[dict(robot_pair=[r,s],left=i,right=j,**cross_geometry(dict(robots=[context['robots'][r],context['robots'][s]]),(variants[r][i],variants[s][j]),side_cache=side_cache))
        for r,s in itertools.combinations(range(m),2) for i,j in itertools.product(range(3),repeat=2)]
    return dict(status='PASS',clock=list(samples[0]['clock']),phases=list(phases),local=local_results,
        cross=cross,configurations_checked=9*(m*(m-1)//2),shape_pairs_each=121,
        evidence_kind='ACTUAL_AND_NOMINAL_FK_MID_ENDPOINT_MIXED_NOT_CONTINUOUS_SWEPT',physics_operations=0)

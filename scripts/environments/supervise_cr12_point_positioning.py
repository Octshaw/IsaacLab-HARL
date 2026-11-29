"""Prepare the source-2110 isolated fixture and launch its single owned process."""
import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from _cr12_authored_collision_refinement import restore_context
from _cr12_multi_robot_runtime import plain, scene
from _cr12_surface_contract import POINT_INPUT, natural_record
from _cr12_transport_envelope import DEFAULT_URDF, load_cr12_geometry
from run_cr12_bounded_motion import phases
from run_cr12_point_positioning import EXPERIMENT, HORIZON, PointMotion, camera, fixture, pc
from supervise_cr12_speed_regression import read, sha
import json

ROOT=camera.ROOT
GROUP=ROOT/'logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning'
CACHE=GROUP.parent/'s2_b_r5_b_r1_guard_reference_alignment'
D=GROUP.parent/'s2_b_r5_speed_integration/D/launch01/attempt_01'


def prepare(folder):
    meta=read(CACHE/'D_identity.json')
    index=read(D/'s2_natural_independent_review.json')['raw']['native']['numeric']['replay_index']
    entry=next(x for x in index if (x['event'],x['robot'],x['task'])==('m2_arm_started',2,3))
    path=ROOT/meta['journal']
    with path.open('rb') as stream:
        context=next(json.loads(line) for line in stream if b'"m2_native_context"' in line[:100])
        stream.seek(0)
        getter=next(r for r in (json.loads(line) for line in stream if b'"get_dof_limits"' in line[:150])
                    if r['robot_id']==2 and r['api']=='get_dof_limits')
        pos=entry['reference']['byte_begin']
        stream.seek(pos-2*1024*1024)
        stream.readline()
        while stream.tell()<pos:
            offset=stream.tell()
            line=stream.readline()
            if b'"m2_source_boundary"' in line[:100]:
                boundary=json.loads(line)
                if boundary['journal_sequence']==meta['initial']['boundary']:
                    break
        else:
            raise ValueError('Indexed team entry missing')
        stream.seek(pos)
        event=json.loads(stream.readline())
    ref=event['task_reference']
    assert ref==meta['segment'] and boundary['clock']==entry['clock']==meta['initial']['clock']
    samples=boundary['samples']
    active=samples[2]
    assert ref['q_start']==active['q'] and ref['actual_base']==active['body_poses']['agv']
    def pose(s,parked):
        return dict(q=s['q'],dq=[0.]*6 if parked else s['dq'],q_target=s['q'],v_target=[0.]*6,
                    carrier=s['carrier']['pose'],root=s['root_pose'],standard_servo=True,
                    source_dq=s['dq'],source_root_com_velocity=s['root_com_velocity_w'],
                    source_root_link_velocity=s['root_link_velocity_w'],source_agv=s['body_poses']['agv'],
                    source_agv_velocity=s['body_link_velocity_w'][0],source_carrier_velocity=s['carrier']['link_velocity_w'])
    initial=dict(pose(active,False),robot_id=2,task_id=3,parked_peers=[pose(samples[0],True),pose(samples[1],True),None],
                 mount=np.linalg.solve(active['carrier']['pose'],ref['actual_base']).tolist(),offset=[0.]*3,yaw=0.,
                 segments=['A'],historical_limits=getter['packet']['values'][0],joint_endpoint=ref['q_endpoint_ik'],fixed_world_goal=ref['fixed_world_goal'],
                 waypoint_observation=dict(initial_hold_steps=0,max_hold_steps=120+1080,expected_play_s=2500),
                 source=dict(path=meta['journal'],clock=boundary['clock'],offset=offset,source_ref=event['source_ref'],
                             segment=ref),root_velocity_initialization='STOPPED pose and active joint rates; base twist defaults')
    c=fixture()
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    motion=PointMotion(initial,c.speed)
    for robot in context['robots']:
        robot.update(model=model,envelope_geometry=load_cr12_geometry(),configuration=SimpleNamespace(**robot['configuration']),
                     scenario=context['scenario'],static_obstacle_paths=(c.scenario.fixture_manifest()['workpiece']['prim_path']+'/Mesh',))
        restore_context(robot)
    for sample in samples:
        sample['body_poses']={k:np.asarray(v) for k,v in sample['body_poses'].items()}
    bound=motion.bind(active,model,c.scenario,2,3,initial['historical_limits'])
    assert bound==ref and motion.total==1718 and motion.total+1<c.SOURCE_LIMIT
    geometry=[]
    for k in np.linspace(0,motion.joint_steps,17,dtype=int):
        qs=[s['q'] for s in samples]
        qs[2]=motion.at(k)['q']
        checked=scene.validate_team_candidates(context,samples,qs,None,phases('A',2))
        geometry.append(dict(step=int(k),status=checked['status']))
    f=natural_record(POINT_INPUT,folder,HORIZON,3600,3720)
    f.pop('c1_experiment',None)
    f.update(positioning_contract=c.scenario.positioning_contract,local_experiment=EXPERIMENT,mode='bounded_motion',
             classification='CONTROLLED_R2_T3_POINT_POSITIONING',initial=initial,history_record=initial['source'],
             servo_config=c.servo_settings,local_speed=c.speed)
    assert f['standard_servo']==read(D/'episode_000/preflight.json')['standard_servo']==f['servo_config']
    assert read(D/'episode_000/preflight.json')['asset_sha256']==f['asset_sha256']
    for name in ('supervise_cr12_point_positioning','run_cr12_point_positioning','run_cr12_bounded_motion',
                 'run_cr12_waypoint_observation','review_cr12_bounded_motion','review_cr12_point_positioning','check_cr12_point_positioning',
                 '_cr12_arm_positioning_session','_cr12_layout_b_scenario'):
        p=Path(__file__).with_name(name+'.py')
        f['direct_input_sha256'][p.resolve().relative_to(ROOT).as_posix()]=sha(p)
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/'attempt_01').exists():
        raise FileExistsError(folder/'attempt_01')
    camera.atomic_compact_json(folder/'frozen.json',plain(f))
    camera.atomic_compact_json(folder/'geometry_screen.json',dict(historical_entry=bound,geometry=geometry))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','launch'])
    parser.add_argument('label')
    args=parser.parse_args()
    folder=GROUP/args.label
    if args.action=='prepare':
        prepare(folder)
    else:
        f=read(folder/'frozen.json')
        assert read(folder/'cpu.json')['passed'] and not (folder/'attempt_01').exists()
        for k,v in {**f['direct_input_sha256'],**f['asset_sha256']}.items():
            assert sha(ROOT/k)==v,k
        prior=sum(read(p)['elapsed_s'] for p in GROUP.glob('*/attempt_01/owner.json'))
        camera.run_owned(f,folder/'attempt_01',prior,Path(__file__).with_name('run_cr12_point_positioning.py'),f['limits']['owned_tree_s'])

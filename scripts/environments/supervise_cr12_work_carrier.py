"""Prepare or launch the single R5-B controlled continuation route."""
import argparse
import json
from pathlib import Path

import numpy as np

from _cr12_multi_robot_runtime import plain
from _cr12_point_to_point import geometry_indices
from _cr12_surface_contract import frozen
from _cr12_speed_integration import MOTION,SERVO
from prepare_cr12_speed_schedule import GROUP,station
from review_cr12_surface_schedule import SurfaceStudy
from run_cr12_work_carrier import EXPERIMENT, PARK, WARM, camera, compile_leg, fixture
from supervise_cr12_speed_regression import read, sha


def prepare(folder,source):
    reviewed=read(source/'motion_review.json')
    if not (reviewed['motion_complete_verified'] and reviewed['transport_geometry_at_rest'][-1]['envelope_contained']):
        raise ValueError('Missing sealed stationary feedback or measured transport envelope')
    end=reviewed['source_boundaries']
    files=source/'probe_trace.jsonl'
    # A bounded tail seek reads the final team sample after all pending efforts.
    last=None
    with files.open('rb') as stream:
        stream.seek(max(0,files.stat().st_size-2500000))
        if stream.tell():stream.readline()
        for line in stream:
            if b'"m2_source_boundary"' in line[:100]:
                last=json.loads(line)
    if last is None or last['clock'][0]!=end:
        raise ValueError('Last complete reviewed A source missing')
    from types import SimpleNamespace
    from _cr12_authored_collision_refinement import restore_context
    from _cr12_multi_robot_runtime import pc,scene
    from _cr12_transport_envelope import DEFAULT_URDF,load_cr12_geometry
    with files.open('rb') as stream:
        event=next(json.loads(line) for line in stream if b'"m2_native_context"' in line[:100])
    ctx=event['robots'][1]
    ctx.update(model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF),envelope_geometry=load_cr12_geometry(),
               configuration=SimpleNamespace(**ctx['configuration']),scenario=event['scenario'])
    ctx['static_obstacle_paths']=(fixture(2400).scenario.fixture_manifest()['workpiece']['prim_path']+'/Mesh',)
    restore_context(ctx)
    terminal=scene.validate_slot_geometry(ctx,last['samples'][1],phase='TRANSPORT_JOINT_HOLD')
    camera.atomic_compact_json(source.parent/'terminal_transport.json',plain(dict(
        source_sequence=last['journal_sequence'],clock=last['clock'],result=terminal)))
    if terminal['status']!='PASS':
        raise ValueError('Measured A terminal failed the original transport geometry')
    prior=read(source/'preflight.json')
    def pose(s,qref):
        return dict(q=s['q'],dq=s['dq'],root=s['root_pose'],carrier=s['carrier']['pose'],
                    q_target=qref,v_target=[0.]*6,standard_servo=True,
                    source_root_com_velocity=s['root_com_velocity_w'])
    samples=last['samples']
    target=prior['initial']['joint_endpoint']
    initial=dict(prior['initial'])
    initial.update(pose(samples[1],target),parked_peers=[
        None if i==1 else pose(s,s['q']) for i,s in enumerate(samples)],segments=['B'],
        joint_endpoint=target,offset=[0.,0.,0.],yaw=0.,route_selection='direct',
        root_velocity_initialization='STOPPED controlled initialization; measured joint velocities, default base twist')
    initial.pop('waypoint_observation',None)
    initial.pop('fixed_world_goal',None)
    c=fixture(2400)
    plan=compile_leg(c.scenario,samples)
    assert plan['point_to_point']['selection']==initial['route_selection']
    assert WARM+plan['target_count']+PARK+4<c.SOURCE_LIMIT
    study=SurfaceStudy(1,c.scenario)
    study.parked=[dict(body_poses={name:np.asarray(pose) for name,pose in s['body_poses'].items()},
                       carrier=dict(pose=np.asarray(s['carrier']['pose']))) for s in samples]
    geometry=[]
    for i in sorted(geometry_indices(plan['target_count'],plan['point_to_point'])):
        checked=study.geometry(station(plan['A'][i]),np.asarray(target),'TRANSPORT_JOINT_HOLD')
        geometry.append(dict(index=i,**checked))
    if any(x['failures'] or not x['contained'] for x in geometry):
        raise ValueError('Controlled transport candidate geometry failed')
    folder.mkdir(parents=True,exist_ok=False)
    f=frozen(c,folder)
    f.pop('c1_experiment')
    f.update(local_experiment=EXPERIMENT,initial=initial,servo_config=c.servo_settings,local_speed=c.speed,
             classification='CONTROLLED_STATION_T2_TO_T1_NONZERO_HOLD',mode='bounded_motion',history_record=initial['source'])
    for path in (MOTION,SERVO,*[Path(__file__).with_name(n+'.py') for n in (
            'supervise_cr12_work_carrier','run_cr12_work_carrier','run_cr12_bounded_motion','review_cr12_bounded_motion',
            '_cr12_task_station_planar_contract','_cr12_speed_integration','_cr12_planning_speed_margin_policy',
            '_cr12_standard_joint_servo','_cr12_formal_servo','_cr12_identifiable_translation_contract')]):
        f['direct_input_sha256'][path.resolve().relative_to(camera.ROOT).as_posix()]=sha(path)
    camera.atomic_compact_json(folder/'frozen.json',f)
    camera.atomic_compact_json(folder/'cpu.json',plain(dict(passed=True,route=plan['point_to_point'],metrics=plan['metrics'],
           quantization=plan['quantization'],screen=geometry,A_final_clock=last['clock'],
           fixed_nonzero_target=target,earlier_journal_sha256=reviewed['journal_sha256'],
           physical_continuity=False,local_hold_intervals=PARK)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','launch'])
    parser.add_argument('label')
    parser.add_argument('--source',type=Path)
    args=parser.parse_args()
    folder=GROUP/'B'/args.label
    if args.action=='prepare':
        prepare(folder,args.source)
    else:
        f=read(folder/'frozen.json')
        assert read(folder/'cpu.json')['passed']
        for k,v in f['direct_input_sha256'].items():
            assert sha(camera.ROOT/k)==v,k
        prior=sum(read(path)['elapsed_s'] for path in GROUP.glob('*/launch*/attempt_01/owner.json'))
        camera.run_owned(f,folder/'attempt_01',prior,Path(__file__).with_name('run_cr12_work_carrier.py'),f['limits']['owned_tree_s'])

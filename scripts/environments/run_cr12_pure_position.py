"""Single explicitly selected local pure-native r1/t1 experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

from _cr12_surface_contract import POINT_INPUT, natural_record
from _cr12_native_position_servo import IDENTITY
from run_cr12_point_positioning import HORIZON, PointRuntime, camera, fixture, pc
from _cr12_speed_integration import work_for

EXPERIMENT='S2_B_R6_B_PURE_NATIVE_POSITION'
CONFIG=Path(__file__).with_name('configs')/(IDENTITY+'.json')
GROUP=camera.ROOT/'logs/scan_assignment/s2_b_r6_b_pure_native_acceleration'
HISTORY=GROUP.parent/'s2_b_r5_b_r5_t1_contact_diagnosis'

def pure_fixture():
    c=fixture()
    c.servo_settings=json.loads(CONFIG.read_bytes())
    c.speed=dict(work_for(c.scenario,1),robot_ids=[0,1,2])
    c.record_software_gains=False
    return c

def selected(f):
    c=pure_fixture()
    if (f['local_experiment']!=EXPERIMENT or f['positioning_contract']!=c.scenario.positioning_contract
            or f['servo_config']!=c.servo_settings or f['standard_servo']!=c.servo_settings
            or f['local_speed']!=c.speed or f['limits']!=c.LIMITS):
        raise ValueError('Frozen pure position candidate differs from local factory')
    return c

def prepare(folder):
    meta=json.loads((HISTORY/'fast_sources.json').read_bytes())
    ref=meta['arm']['task_reference']
    # The compact saved entry omits root twists. Read only its indexed source boundary.
    with (Path(meta['attempt'])/'episode_000/probe_trace.jsonl').open('rb') as stream:
        stream.seek(meta['checkpoint'])
        while stream.tell()<meta['arm_anchor']['byte_begin']:
            line=stream.readline()
            if b'"m2_source_boundary"' in line[:100]:
                row=json.loads(line)
                if row['clock']==meta['arm']['clock']:
                    break
        else:
            raise ValueError('Missing indexed source 6683')
    assert row['clock'][0]==6683
    def pose(i):
        sample=row['samples'][i]
        for field in ('q','dq','root_pose','body_poses','carrier'):
            assert sample[field]==meta['team_at_entry'][i][field]
        return dict(q=sample['q'],dq=sample['dq'],q_target=sample['q'],v_target=[0.]*6,
                    carrier=sample['carrier']['pose'],root=sample['root_pose'],source_agv=sample['body_poses']['agv'],
                    root_com_twist=sample['root_com_velocity_w'],standard_servo=True)
    init=dict(pose(1),robot_id=1,task_id=1,parked_peers=[pose(0),None,pose(2)],
              mount=np.linalg.solve(pose(1)['carrier'],ref['actual_base']).tolist(),offset=[0.]*3,yaw=0.,
              segments=['A'],joint_endpoint=ref['q_endpoint_ik'],fixed_world_goal=ref['fixed_world_goal'],
              waypoint_observation=dict(initial_hold_steps=0,max_hold_steps=120+1080,expected_play_s=2500),
              source=dict(clock=row['clock'],source_sequence=row['journal_sequence'],segment=ref))
    c=pure_fixture()
    f=natural_record(POINT_INPUT,folder,HORIZON,3600,3720)
    f.pop('c1_experiment',None)
    f.update(mode='bounded_motion',classification='CONTROLLED_R1_T1_PURE_NATIVE',initial=init,
             local_experiment=EXPERIMENT,positioning_contract=c.scenario.positioning_contract,
             servo_config=c.servo_settings,standard_servo=c.servo_settings,local_speed=c.speed)
    scripts=Path(__file__).parent
    for p in [CONFIG,Path(__file__),HISTORY/'fast_sources.json',*[scripts/name for name in (
            '_cr12_native_position_servo.py','_cr12_workpiece_pairs.py','analyze_cr12_surface_domain.py',
            '_cr12_multi_robot_scene.py','_cr12_formal_servo.py','run_cr12_isolated_camera.py',
            'run_cr12_point_positioning.py','run_cr12_bounded_motion.py','run_cr12_waypoint_observation.py',
            'review_cr12_point_positioning.py','review_cr12_bounded_motion.py')]]:
        f['direct_input_sha256'][p.resolve().relative_to(camera.ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    selected(f)
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/'attempt_01').exists():raise FileExistsError(folder)
    camera.atomic_compact_json(folder/'frozen.json',f)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--child',type=Path)
    parser.add_argument('--prepare')
    parser.add_argument('--launch')
    args=parser.parse_args()
    if args.child:
        f=json.loads((args.child/'preflight.json').read_bytes())
        c=selected(f)
        camera.atomic_compact_json(args.child/'loaded_candidate.json',dict(servo=c.servo_settings,speed=c.speed,
            positioning_contract=f['positioning_contract'],asset_sha256=f['asset_sha256']))
        camera.child(args.child,selected_contract=c,isolated_runtime=PointRuntime)
    elif args.prepare:
        prepare(GROUP/args.prepare)
    elif args.launch:
        folder=GROUP/args.launch
        f=json.loads((folder/'frozen.json').read_bytes())
        selected(f)
        from _cr12_m2_a_representative import verify_inputs
        verify_inputs(f)
        assert json.loads((folder/'cpu.json').read_bytes())['passed'] and not (folder/'attempt_01').exists()
        prior=sum(json.loads(p.read_bytes())['elapsed_s'] for p in GROUP.glob('*/attempt_01/owner.json'))
        camera.run_owned(f,folder/'attempt_01',prior,Path(__file__).resolve(),f['limits']['owned_tree_s'])

if __name__=='__main__':
    main()

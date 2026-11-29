"""Prepare and check the two local segments. A separate explicit invocation opens the Job."""
import argparse
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from _cr12_authored_collision_refinement import restore_context
from _cr12_bounded_motion import CONFIG, LocalMotion, load_speed
from _cr12_multi_robot_runtime import pc, plain, scene
from _cr12_planning_speed_margin_policy import LAYOUT_B_POLICY
from _cr12_reselected_control import NOMINAL_SPEED
from _cr12_standard_joint_servo import CONFIG as BASE, settings
from _cr12_surface_contract import frozen
from _cr12_task_station_planar_contract import _series
from _cr12_transport_envelope import DEFAULT_URDF, load_cr12_geometry
from run_cr12_bounded_motion import MotionFixture, camera, phases

ROOT = camera.ROOT
GROUP = ROOT/'logs/scan_assignment/s2_b_r5_a_bounded_motion'
OLD = GROUP.parent/'s2_b_r4_standard_servo_runtime/launch01/attempt_01'
ENTRY = Path(__file__).with_name('run_cr12_bounded_motion.py')
WALL = 1050


def joint_budget(intervals):
    # R1's 638 complete source-to-source intervals gave p95=1.703 s.
    # Keep the existing W8 handoff and 120 s startup/closing allowance.
    seconds_per_boundary=1.71
    physics=intervals+1
    play=math.ceil(seconds_per_boundary*physics)+8
    return dict(planned_physics=physics,seconds_per_boundary=seconds_per_boundary,
                estimated_physics_s=physics*seconds_per_boundary,play_limit_s=play,owned_limit_s=play+120)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def history(*, joint_only=False):
    numeric = json.loads((OLD/'s2_natural_independent_review.json').read_bytes())['raw']['native']['numeric']
    assert numeric['verified'] and numeric['complete']
    index = numeric['replay_index']
    target = next(x for x in index if x['event']=='m2_route_begin' and x['robot']==1 and x['clock'][0]==17630)
    journal = OLD/'episode_000/probe_trace.jsonl'
    source = dict(path=str(journal.relative_to(ROOT)),records={})
    def read_record(stream, name):
        pos = stream.tell()
        line = stream.readline()
        source['records'][name] = dict(offset=pos,length=len(line),sha256=digest(line))
        return json.loads(line)
    with journal.open('rb') as stream:
        stream.seek(target['reference']['byte_begin'])
        route = read_record(stream,'route')
        assert route['journal_sequence']==target['reference']['journal_sequence'] and route['transport_admission']=='measured_envelope'
        # Search backwards only within the indexed event's immediately preceding boundary.
        stream.seek(target['reference']['byte_begin']-1024*1024)
        stream.readline()
        while stream.tell()<target['reference']['byte_begin']:
            pos = stream.tell()
            line = stream.readline()
            if b'"m2_source_boundary"' in line[:90]:
                candidate = json.loads(line)
                if candidate['clock'][0]==target['clock'][0]:
                    stream.seek(pos)
                    boundary = read_record(stream,'team_boundary')
                    break
        else:
            raise ValueError('No same-clock team boundary in the indexed local window')
        first = next(x for x in index if x['event']=='m2_source_boundary')
        stream.seek(0)
        while stream.tell()<first['reference']['byte_begin']:
            pos = stream.tell()
            if b'"m2_native_context"' in stream.readline()[:90]:
                stream.seek(pos)
                context = read_record(stream,'context')
                break
        else:
            raise ValueError('Native geometry context absent before indexed first boundary')
    source.update(time=target['clock'],admission=route['transport_admission'],source_ref=route['source_ref'],
                  search_bounds_bytes=[first['reference']['byte_begin'],1024*1024,target['reference']['byte_end']-target['reference']['byte_begin']])
    departure = next(x for x in numeric['segment_starts'] if x['event']=='m3n4_departure_start' and x['robot_id']==1)
    plan = route['plan']
    samples = boundary['samples']
    for sample in samples:
        sample['body_poses'] = {name:np.asarray(pose) for name,pose in sample['body_poses'].items()}
    def stopped(s):
        return dict(q=s['q'],dq=s['dq'],root=s['root_pose'],carrier=s['carrier']['pose'],q_target=s['q'],
                    v_target=[0.]*6,standard_servo=True,source_root_com_velocity=s['root_com_velocity_w'])
    data = stopped(samples[1])
    peers = [stopped(s) if r!=1 else None for r,s in enumerate(samples)]
    for peer in filter(None, peers):
        peer['dq'] = [0.]*6
    ratio = .035/np.linalg.norm(plan['displacement_vector_agv_world'])
    assert plan['point_to_point']['selection']=='direct' and 0<ratio<1
    data.update(robot_id=1,task_id=2,parked_peers=peers,source=source,mount=plan['M0'],
                offset=(ratio*np.array(plan['displacement_vector_agv_world'])).tolist(),yaw=float(ratio*plan['delta_yaw_rad']),
                joint_endpoint=(np.asarray(departure['q_endpoint'])+.03*(np.asarray(departure['q_start'])-departure['q_endpoint'])).tolist(),
                departure=departure,root_velocity_initialization='stationary controlled root; original residual recorded')
    if joint_only:
        # Indexed R4 source on the same straight six-joint departure arc, at t2.
        start=next(x for x in index if x['event']=='m2_source_boundary' and x['clock'][0]==14521)
        with journal.open('rb') as stream:
            stream.seek(start['reference']['byte_begin'])
            row=read_record(stream,'joint_start')
        assert row['clock']==start['clock'] and row['journal_sequence']==start['reference']['journal_sequence']
        assert departure['step'] < row['clock'][0] < departure['step']+departure['arc_steps']
        samples=row['samples']
        for sample in samples:
            sample['body_poses']={k:np.asarray(v) for k,v in sample['body_poses'].items()}
        source['joint_start_clock']=row['clock']
        source['joint_start_sequence']=row['journal_sequence']
        data.update(stopped(samples[1]))
        peers=[stopped(s) if r!=1 else None for r,s in enumerate(samples)]
        for peer in filter(None,peers):
            peer['dq']=[0.]*6
        data.update(segments=['A'],q_target=data['q'],dq=[0.]*6,source_dq=samples[1]['dq'],
                    joint_endpoint=departure['q_endpoint'],offset=[0.]*3,yaw=0.,parked_peers=peers)
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    geo = load_cr12_geometry()
    for robot in context['robots']:
        robot.update(model=model,envelope_geometry=geo,configuration=SimpleNamespace(**robot['configuration']),scenario=context['scenario'])
        restore_context(robot)
    return data, context, samples


def verify_cpu(initial, context, samples, speed):
    motion = LocalMotion(initial,speed)
    law = [motion.at(i) for i in range(1,motion.total+1)]
    base = settings()
    assert BASE.name==speed['servo_base'] and base['max_velocity_rad_s']==.2
    owned=joint_budget(motion.total)['owned_limit_s'] if initial.get('segments')==['A'] else WALL
    fixture = MotionFixture(12*math.ceil((motion.total+24)/12),owned)
    for k in base:
        if k!='max_velocity_rad_s':
            assert fixture.servo_settings[k]==base[k]
    assert speed['robot_ids']==[0,1,2] and speed['joint_reference_rad_s']==math.pi/6 and speed['carrier_reference_m_s']==1.
    asset = [float(j.find('limit').get('velocity')) for j in ET.parse(DEFAULT_URDF).findall('joint') if j.get('type')=='revolute']
    assert len(asset)==6 and speed['joint_reference_rad_s']<speed['native_joint_rad_s']<speed['actual_joint_guard_rad_s']<min(asset)
    for guard in [.25,speed['actual_joint_guard_rad_s']]:
        ctl = pc.CommandIntegrator(np.zeros(6),actual_speed_limit=guard)
        ctl.check_actual(np.zeros(6),np.full(6,guard))
        try:
            ctl.check_actual(np.zeros(6),np.full(6,guard+1e-6))
        except pc.PoseCheckError:
            pass
        else:
            raise AssertionError('Actual-speed violation accepted')
    v=np.stack([r['v'] for r in law]); a=np.stack([r['a'] for r in law]); q=np.stack([r['q'] for r in law])
    assert abs(v).max()<=speed['joint_reference_rad_s'] and abs(a).max()<=speed['joint_acceleration_rad_s2']
    assert np.max(np.abs(np.diff(q,axis=0)/pc.DT-(v[:-1]+v[1:])/2)) < .0001
    assert not v[[0,motion.b_end-1,-1]].any() and not a[[0,motion.b_end-1,-1]].any()
    np.testing.assert_allclose(q[-1],initial['joint_endpoint'])
    metrics = _series([r['carrier'] for r in law])
    assert metrics['linear_speed']<=.1 and metrics['angular_speed']<=.15 and metrics['linear_acceleration']<=.1 and metrics['angular_acceleration']<=.3
    # Check local starts, ends, midpoints and intermediate poses with the mounted team geometry.
    checks=[]
    base_checks=np.linspace(motion.warm+1,motion.warm+motion.carrier_steps+1,9,dtype=int) if motion.has_carrier else ()
    for n in (1,*base_checks,*np.linspace(motion.b_end,motion.b_end+motion.joint_steps,9,dtype=int)):
        ref=law[n-1]
        res=scene.validate_team_candidates(context,samples,[None,ref['q'],None],[None,ref['carrier'],None],phases(ref['phase']))
        assert res['status']=='PASS'
        checks.append(dict(n=int(n),phase=ref['phase'],mixed=res['configurations_checked']))
    return fixture,dict(passed=True,steps=motion.total,warm=motion.warm,B=motion.b_end-motion.warm,A=motion.total-motion.b_end,
        joint_steps=motion.joint_steps,carrier_steps=motion.carrier_steps if motion.has_carrier else 0,local_geometry=checks,
        native_guard=speed['actual_joint_guard_rad_s'],asset_rad_s=asset,
        manufacturer_max_deg_s=[120,120,180,234,240,240],r4_joint=NOMINAL_SPEED,r4_carrier=LAYOUT_B_POLICY.planning_v_max,
        reference_joint_peak=np.max(abs(v),axis=0),reference_accel_peak=np.max(abs(a),axis=0),
        carrier_float32={k:v for k,v in metrics.items() if k not in ('velocity','acceleration')},
        analytic_carrier_peak=max(r['carrier_ref_speed_m_s'] for r in law),speed=speed)


def prepare(label, group=GROUP, *, joint_only=False):
    init,context,samples=history(joint_only=joint_only)
    speed=load_speed()
    fixture,checked=verify_cpu(init,context,samples,speed)
    folder=group/label
    folder.mkdir(parents=True,exist_ok=False)
    f=frozen(fixture,folder)
    f.pop('c1_experiment',None)
    f.update(initial=init,mode='bounded_motion',servo_config=fixture.servo_settings,local_speed=speed,
             classification='BOUNDED_CONTROLLED_MOTION_ONLY',history_record=init['source'])
    paths=[Path(__file__),ENTRY,CONFIG,BASE]
    paths += [ENTRY.with_name(name+'.py') for name in ('_cr12_bounded_motion','_cr12_formal_servo',
        '_cr12_pose_control','_cr12_identifiable_translation_adapter','_cr12_multi_robot_runtime','run_cr12_isolated_camera')]
    f['direct_input_sha256'].update({p.resolve().relative_to(ROOT).as_posix():digest(p.read_bytes()) for p in paths})
    checked.update(predicted_wall_s=35045.828/27110*checked['steps'],owned_limit_s=WALL,closing_reserve_s=120)
    camera.atomic_compact_json(folder/'frozen.json',plain(f))
    restored=json.loads((folder/'frozen.json').read_bytes())
    assert restored==plain(f)
    actual=LocalMotion(restored['initial'],restored['local_speed'])
    original=LocalMotion(init,speed)
    for n in range(1,original.total+1):
        assert plain(actual.at(n))==plain(original.at(n))
    checked['frozen_json_roundtrip_frames']=actual.total
    if joint_only:
        from review_cr12_bounded_motion import counter_test
        budget=joint_budget(actual.total)
        checked.update(counter=counter_test(restored),displacement_rad=actual.dq.tolist(),
                       terminal_hold=120,planned_physics=actual.total+1,
                       budget=budget,predicted_wall_s=budget['estimated_physics_s'],
                       owned_limit_s=budget['owned_limit_s'],predicted_wall_with_reserve_s=budget['owned_limit_s'])
    camera.atomic_compact_json(folder/'cpu.json', plain(checked))
    print(json.dumps(plain(checked),allow_nan=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','launch'])
    parser.add_argument('label',choices=['launch01','launch02','launch03','launch04'])
    parser.add_argument('--representative-joint',action='store_true')
    args=parser.parse_args()
    group=GROUP.parent/'s2_b_r5_a_r1_representative_motion' if args.representative_joint else GROUP
    if not args.representative_joint and args.label not in ('launch01','launch02'):
        parser.error('Historical group supports two attempts')
    if args.action=='prepare':
        prepare(args.label,group,joint_only=args.representative_joint)
    else:
        folder=group/args.label
        previous=list(group.glob('*/attempt_01/preflight.json'))
        if len(previous)!=int(args.label[-2:])-1:
            raise ValueError('Unexpected attempt ledger')
        prior=sum(json.loads(p.with_name('owner.json').read_bytes())['elapsed_s'] for p in previous)
        f=json.loads((folder/'frozen.json').read_bytes())
        if json.loads((folder/'cpu.json').read_bytes())['passed'] is not True:
            raise ValueError('CPU checks incomplete')
        if prior+120>=1800:
            raise ValueError('No owned time for initialization and normal closeout')
        owned=f['limits']['owned_tree_s']
        if args.representative_joint and json.loads((folder/'cpu.json').read_bytes())['predicted_wall_with_reserve_s']>min(owned,1800-prior):
            raise ValueError('Planned local motion and closing reserve exceed remaining owned time')
        camera.run_owned(f,folder/'attempt_01',prior,ENTRY,min(owned,1800-prior))

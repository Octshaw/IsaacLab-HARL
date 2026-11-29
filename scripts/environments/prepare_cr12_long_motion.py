"""Prepare the R6 joint-only input from the indexed R4 r1/t2 positioning arc."""
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import numpy as np

from _cr12_authored_collision_refinement import restore_context
from _cr12_bounded_motion import LocalMotion
from _cr12_demo_spec import motion_for
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_multi_robot_runtime import pc, plain, scene
from _cr12_surface_contract import frozen
from _cr12_transport_envelope import DEFAULT_URDF, load_cr12_geometry
from audit_cr12_physical_candidate import gravity
from review_cr12_bounded_motion import counter_test
from run_cr12_bounded_motion import phases
from run_cr12_waypoint_observation import LONG_EXPERIMENT, SHARED_SERVO, camera, long_motion_speed, observation_fixture, sources
from supervise_cr12_bounded_motion import OLD
from supervise_cr12_waypoint_observation import SHARED_GROUP, budget_checks

ROOT = camera.ROOT


def read(path):
    return json.loads(path.read_bytes())


def positioning_input(prior):
    numeric = read(OLD/'s2_natural_independent_review.json')['raw']['native']['numeric']
    assert numeric['verified'] and numeric['complete']
    start = next(x for x in numeric['replay_index'] if x['event']=='m2_arm_started' and x['robot']==1 and x['task']==2)
    path = OLD/'episode_000/probe_trace.jsonl'
    records = {}
    def record(stream, key):
        pos = stream.tell()
        line = stream.readline()
        records[key] = dict(offset=pos, length=len(line), sha256=hashlib.sha256(line).hexdigest())
        return json.loads(line)

    with path.open('rb') as stream:
        pos = start['reference']['byte_begin']
        stream.seek(pos)
        event = record(stream, 'arm_start')
        assert event['journal_sequence']==start['reference']['journal_sequence']
        stream.seek(pos-1024*1024)
        stream.readline()
        while stream.tell()<pos:
            offset = stream.tell()
            line = stream.readline()
            if b'"m2_source_boundary"' in line[:90] and json.loads(line)['clock']==start['clock']:
                stream.seek(offset)
                boundary = record(stream, 'team_boundary')
                break
        else:
            raise ValueError('Missing indexed arm-entry boundary')
        evidence = prior['history_record']['records']['context']
        stream.seek(evidence['offset'])
        context = record(stream, 'context')
        assert records['context']==evidence
    ref = event['task_reference']
    samples = boundary['samples']
    source = dict(path=path.relative_to(ROOT).as_posix(), records=records, clock=start['clock'],
                  segment=ref, source_ref=event['source_ref'])
    def parked(s):
        return dict(q=s['q'], dq=[0.]*6, source_dq=s['dq'], root=s['root_pose'], carrier=s['carrier']['pose'],
                    q_target=s['q'], v_target=[0.]*6, standard_servo=True, source_root_com_velocity=s['root_com_velocity_w'])
    s = samples[1]
    assert ref['q_start']==s['q']==event['actual_q'] and ref['actual_base']==s['body_poses']['agv']
    assert ref['fixed_world_goal']==event['request']['task']['world_goal']
    data = dict(parked(s), robot_id=1, task_id=2, parked_peers=[parked(samples[0]),None,parked(samples[2])],
                source=source,mount=np.linalg.solve(s['carrier']['pose'],ref['actual_base']),offset=[0.]*3,yaw=0.,
                joint_endpoint=ref['q_endpoint_ik'], fixed_world_goal=ref['fixed_world_goal'], segments=['A'],
                root_velocity_initialization='controlled zero velocities before PLAY; historical residuals retained')
    model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    for robot in context['robots']:
        robot.update(model=model,envelope_geometry=load_cr12_geometry(),configuration=SimpleNamespace(**robot['configuration']),
                     scenario=context['scenario'])
        restore_context(robot)
    for sample in samples:
        sample['body_poses']={k:np.asarray(v) for k,v in sample['body_poses'].items()}
    return data,context,samples


def prepare_long(folder,remaining):
    old = read(SHARED_GROUP/'launch01/frozen.json')
    previous = SHARED_GROUP/'launch01/attempt_01'
    loaded = read(previous/'loaded_candidate.json')
    review = read(previous/'motion_review.json')
    assert review['motion_complete_verified'] and loaded['servo']==old['servo_config']
    speed = long_motion_speed()
    init,context,samples = positioning_input(old)
    obs = dict(initial_hold_steps=240,expected_hold_steps=528,max_hold_steps=960)
    init['waypoint_observation'] = obs
    motion = LocalMotion(init,speed)
    rate = review['first_to_last_source_wall_s']/(review['source_boundaries']-1)
    obs['expected_play_s'] = math.ceil((motion.warm+motion.joint_steps+obs['expected_hold_steps']+1)*rate)
    owned = math.ceil((motion.total+1)*1.95)+128
    if remaining < owned:
        raise ValueError('Insufficient remaining wall time for full observation and review')
    fixture = observation_fixture(12*math.ceil((motion.total+24)/12),owned,speed,LONG_EXPERIMENT)
    if (folder/'cpu.json').exists() or (folder/'attempt_01').exists():
        raise FileExistsError(folder)
    folder.mkdir(parents=True,exist_ok=True)
    f = frozen(fixture,folder)
    f.pop('c1_experiment',None)
    f.update(initial=plain(init),local_speed=speed,mode='bounded_motion',servo_config=fixture.servo_settings,
             local_experiment=LONG_EXPERIMENT,classification='LOCAL_FULL_POSITIONING_JOINT_ARC',history_record=init['source'])
    f['direct_input_sha256'].update(sources(LONG_EXPERIMENT))
    for name in ('prepare_cr12_long_motion.py','supervise_cr12_waypoint_observation.py','review_cr12_bounded_motion.py',
                 'review_cr12_waypoint_observation.py','_cr12_reselected_control.py','_cr12_standard_joint_servo.py'):
        p=Path(__file__).resolve().with_name(name)
        f['direct_input_sha256'][p.relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    camera.atomic_compact_json(folder/'frozen.json',plain(f))
    disk=read(folder/'frozen.json')
    assert disk['asset_sha256']==old['asset_sha256']
    assert dict(disk['servo_config'],max_velocity_rad_s=.8)==loaded['servo']
    assert disk['servo_config']==dict(read(SHARED_SERVO),max_velocity_rad_s=speed['native_joint_rad_s'])
    assert speed['robot_ids']==[0,1,2] and disk['servo_config']['joint_names']==['joint_'+str(k) for k in range(1,7)]
    law=LocalMotion(disk['initial'],disk['local_speed'])
    axes={k:np.stack([r[k] for r in (law.at(n) for n in range(law.total+1))]) for k in ('q','v','a')}
    path=folder/'reference.npz'
    np.savez_compressed(path,**axes)
    with np.load(path) as saved:
        q,v,a=(saved[k] for k in ('q','v','a'))
    for key,values in zip(('q','v','a'),(q,v,a)):
        np.testing.assert_array_equal(values,axes[key])
    end=law.warm+law.joint_steps
    np.testing.assert_allclose(q[[0,law.warm,end,-1]],[init['q'],init['q'],init['joint_endpoint'],init['joint_endpoint']],atol=1e-14,rtol=0)
    assert not v[[0,law.warm,end,-1]].any() and not a[[0,law.warm,end,-1]].any()
    assert np.max(abs(np.diff(q,axis=0)/pc.DT-(v[1:]+v[:-1])/2))<.0001
    assert abs(v).max()<=speed['joint_reference_rad_s'] and abs(a).max()<=speed['joint_acceleration_rad_s2']
    asset=[float(j.find('limit').get('velocity')) for j in ET.parse(DEFAULT_URDF).findall('joint') if j.get('type')=='revolute']
    assert speed['joint_reference_rad_s']<speed['native_joint_rad_s']<speed['actual_joint_guard_rad_s']<min(asset)
    ctl=pc.CommandIntegrator(init['q'],profile=motion_for(fixture.CANDIDATE,scenario=fixture.scenario),actual_speed_limit=speed['actual_joint_guard_rad_s'])
    for qr,vr in zip(q,v):
        ctl.check_actual(qr,vr)
    geometry=[]
    for n in np.linspace(law.warm,end,9,dtype=int):
        check=scene.validate_team_candidates(context,samples,[None,q[n],None],None,phases('A'))
        assert check['status']=='PASS'
        geometry.append(dict(step=int(n),status=check['status']))
    model=context['robots'][1]['model']
    base=samples[1]['body_poses']['agv']
    bodies=load_accepted_inputs(DEFAULT_URDF)['bodies']
    loads=[gravity(model,q[n],base,bodies)['hold'] for n in np.linspace(law.warm,end,9,dtype=int)]
    assert law.total==law.warm+law.joint_steps+960 and disk['limits']['measurement_intervals']>=law.total
    cpu=dict(passed=True,reference_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source=init['source']['clock'],
             q_start=q[0],q_end=q[-1],displacement=law.dq,peak_speed_deg_s=np.degrees(abs(v).max(axis=0)),
             peak_acceleration_deg_s2=np.degrees(abs(a).max(axis=0)),analytic_peak_jerk_rad_s3=60*abs(law.dq)/(law.joint_steps*pc.DT)**3,
             sampled_gravity_peak_Nm=np.max(np.abs(loads),axis=0),hardware_asset_rad_s=asset,geometry=geometry,
             historical_endpoint_fk_error=pc.pose_error(pc.scanner_from_ee(model.forward(q[-1],base)['link_6']),init['fixed_world_goal']),
             warm=law.warm,joint_steps=law.joint_steps,motion_s=law.joint_steps*pc.DT,max_hold=960,
             max_submissions_per_robot=law.total,max_sources=law.total+1,counter=counter_test(disk),budget=budget_checks(disk),
             recent_wall_s_per_source=rate,full_owned_estimate_s=(law.total+1)*rate+120,maximum_estimate_s=owned)
    camera.atomic_compact_json(folder/'cpu.json',plain(cpu))
    print(json.dumps({k:plain(cpu[k]) for k in ('warm','joint_steps','motion_s','max_sources','peak_speed_deg_s','full_owned_estimate_s')}))

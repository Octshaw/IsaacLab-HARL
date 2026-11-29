"""Local trajectory and WORLD packet arithmetic, with native velocities reported separately."""
import json
import math
from pathlib import Path

import numpy as np

from _cr12_bounded_motion import LocalMotion, load_speed
from _cr12_identifiable_translation_contract import H
from _cr12_mobile_native import THRESHOLDS
from _cr12_multi_robot_runtime import pc, plain
from _cr12_planning_speed_margin_policy import LAYOUT_B_POLICY, E_OBS, NATIVE_FD_LINEAR_BOUND
from _cr12_reselected_control import smooth
from _cr12_task_station_planar_contract import _series
from run_cr12_isolated_camera import atomic_compact_json
from supervise_cr12_bounded_motion import GROUP


INTERMEDIATE = Path(__file__).with_name('configs')/'cr12_bounded_carrier_intermediate_v1.json'


def intermediate():
    options=json.loads(INTERMEDIATE.read_bytes())
    assert options.pop('base')=='cr12_bounded_motion_speed_v1.json'
    return dict(load_speed(),**options)


def carrier_input(initial, distance):
    scale=distance/np.linalg.norm(initial['offset'])
    return dict(initial,segments=['B'],offset=(scale*np.asarray(initial['offset'])).tolist(),
                yaw=float(scale*initial['yaw']),joint_endpoint=initial['q'])


def audit_packets(initial, speed):
    motion=LocalMotion(initial,speed)
    distance=np.linalg.norm(motion.offset)
    turn=abs(motion.yaw)
    n=motion.carrier_steps
    T=n*H
    times=dict(translation_v=1.875*distance/speed['carrier_reference_m_s'],
               translation_a=math.sqrt(10/math.sqrt(3)*distance/speed['carrier_acceleration_m_s2']),
               yaw_v=1.875*turn/speed['yaw_reference_rad_s'],
               yaw_a=math.sqrt(10/math.sqrt(3)*turn/speed['yaw_acceleration_rad_s2']))
    # Analytic Carrier offset rotates with the AGV. Its velocity and acceleration
    # therefore include the lever, angular acceleration and centripetal terms.
    z=np.array([0.,0.,1.])
    lever=(np.asarray(initial['carrier'])-motion.agv)[:3,3]
    nominal=[]
    packed=[]
    rates=[]
    for i in range(n+3):
        u=min(i/n,1.)
        angle=motion.yaw*smooth(u)
        rot=pc.rotation_axis_angle(z,angle)
        f1=30*u*u*(1-u)**2/T
        f2=60*u*(1-u)*(1-2*u)/T**2
        arm=rot@lever
        tangent=motion.offset+motion.yaw*np.cross(z,arm)
        rates.append([np.linalg.norm(f1*tangent),np.linalg.norm(f2*tangent+(motion.yaw*f1)**2*np.cross(z,np.cross(z,arm)))])
        agv=motion.agv.copy()
        agv[:3,3]+=smooth(u)*motion.offset
        agv[:3,:3]=rot@agv[:3,:3]
        nominal.append(agv@pc.inverse_pose(motion.mount))
        ref=motion.at(motion.warm+1+i)
        packed.append(ref['carrier'])
    analytic_xyz=np.array(nominal)[:,:3,3]
    packet_xyz=np.array(packed)[:,:3,3]
    eps=np.spacing(abs(packet_xyz.astype(np.float32))).astype(float)/2
    err=packet_xyz-analytic_xyz
    assert np.all(abs(err)<=eps+1e-14)
    bound=(eps[2:]+2*eps[1:-1]+eps[:-2])/H**2
    actual=np.diff(err,n=2,axis=0)/H**2
    assert np.all(abs(actual)<=bound+1e-11)
    metrics=lambda seq:{k:v for k,v in _series(seq).items() if k not in ('velocity','acceleration')}
    cp=metrics(packed); ap=metrics([v@motion.mount for v in packed])
    quat_eps=2*2**-24
    etheta=4*math.asin(quat_eps/(1-quat_eps))
    lever_error=2*np.linalg.norm(motion.mount[:3,3])*math.sin(etheta/2)
    xyz_bound=np.linalg.norm(bound,axis=1).max()+4*lever_error/H**2
    analytic_linear_accel=10/math.sqrt(3)*distance/T**2
    # Uniform over the continuous arc, including the rotating mount.
    alpha=10/math.sqrt(3)*turn/T**2
    omega=1.875*turn/T
    accel_upper=analytic_linear_accel+np.linalg.norm(lever)*(alpha+omega**2)+xyz_bound
    angular_upper=alpha+4*1.001*etheta/H**2
    assert max(cp['linear_acceleration'],ap['linear_acceleration'])<=accel_upper<=THRESHOLDS['reference_linear_acceleration_mps2']
    assert max(cp['angular_acceleration'],ap['angular_acceleration'])<=angular_upper<=THRESHOLDS['reference_angular_acceleration_rps2']
    guard=speed.get('actual_carrier_linear_m_s',THRESHOLDS['base_linear_speed_mps'])
    margin=guard+5e-6-NATIVE_FD_LINEAR_BOUND-2*(E_OBS+LAYOUT_B_POLICY.e_q)/H
    assert max(cp['linear_speed'],ap['linear_speed'])<=margin and max(cp['angular_speed'],ap['angular_speed'])<=.15
    return plain(dict(length_m=distance,yaw_rad=motion.yaw,time_terms_s=times,limiting=max(times,key=times.get),
        discrete_intervals=n,seconds=T,analytic_AGV_v=1.875*distance/T,analytic_AGV_a=analytic_linear_accel,
        analytic_Carrier_v_on_grid=np.max(rates,axis=0)[0],analytic_Carrier_a_on_grid=np.max(rates,axis=0)[1],
        packet_Carrier=cp,packet_AGV=ap,xyz_max_epsilon_m=eps.max(axis=0),
        xyz_fd_error_peak_m_s2=np.max(abs(actual),axis=0),xyz_fd_error_bound_m_s2=bound.max(axis=0),
        linear_input_upper_m_s2=accel_upper,angular_input_upper_rad_s2=angular_upper,
        guarded_planning_speed_m_s=margin,native_linear_guard_m_s=guard))


def prior_native():
    frames=[]
    with (GROUP/'launch02/attempt_01/probe_trace.jsonl').open('rb') as stream:
        for row in map(json.loads,stream):
            if row['event']=='m2_source_boundary':
                frames.append(row['samples'])
    records={}
    for r in (1,2):
        s1,s2=frames[0][r],frames[1][r]
        by_point={}
        for name,get in [('root',lambda s:s['root_link_velocity_w']),('agv',lambda s:s['body_link_velocity_w'][0]),
                         ('carrier',lambda s:s['carrier']['link_velocity_w'])]:
            v1,v2=np.asarray(get(s1))[:3],np.asarray(get(s2))[:3]
            by_point[name]=dict(v1=v1,v2=v2,dv_over_h=(v2-v1)/H,accel_norm=np.linalg.norm(v2-v1)/H)
        records[r]=by_point
    return plain(records)


if __name__=='__main__':
    f=json.loads((GROUP/'launch02/frozen.json').read_bytes())
    init=f['initial']
    out=dict(R5_A=audit_packets(init,load_speed()),R1_candidate=audit_packets(carrier_input(init,.34),intermediate()),
             R5_A_initial_native_steps_1_2=prior_native())
    monitor_rows=[]
    for dq in (.249,.251):
        monitor=pc.PoseMonitor()
        try:
            state=monitor.observe(1,pc.DT,np.eye(4),np.eye(4),np.eye(4),np.full(6,dq))['status']
        except pc.PoseCheckError as error:
            state=error.category
        monitor_rows.append(dict(step=1,synthetic_dq_rad_s=dq,state=state))
    assert [row['state'] for row in monitor_rows]==['RUNNING','PHYSICS_GUARD']
    out['formal_monitor_cpu']=monitor_rows
    dest=GROUP.parent/'s2_b_r5_a_r1_representative_motion'/'carrier_limits.json'
    atomic_compact_json(dest,out)
    print(json.dumps(out['R1_candidate'],allow_nan=False))

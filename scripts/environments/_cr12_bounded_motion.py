"""One opt-in local motion using the existing rest-to-rest quintic and mount transform."""
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

import _cr12_pose_control as pc
from _cr12_reselected_control import smooth
from _cr12_task_station_planar_contract import H, _packet, _xyzw

CONFIG = Path(__file__).with_name('configs') / 'cr12_bounded_motion_speed_v1.json'


class WaypointPositioning:
    """Adapt an existing frozen local joint arc to the standard-servo positioning check."""
    contract = 'formal_joint_waypoint_v1'

    def __init__(self, motion, model, sample, goal, actual_speed_limit):
        from _cr12_reselected_control import BRIDGE_STEPS, Timing
        from _cr12_speed_integration import motion_config
        self.motion = motion
        self.model = model
        self.base = np.array(sample['body_poses']['agv'], copy=True)
        self.start_clock = tuple(sample['clock'])
        self.goal = np.array(goal, copy=True)
        reference_steps = motion.joint_steps + BRIDGE_STEPS
        total_steps = reference_steps + motion_config()['positioning_after_bridge_intervals']
        if getattr(motion,'positioning_contract',None):
            from types import SimpleNamespace
            from _cr12_demo_reference import make_monitor
            self.monitor=make_monitor(motion.segment,SimpleNamespace(profile=pc.FORMAL_PROFILE),
                                      positioning_contract=motion.positioning_contract)
        else:
            self.monitor = pc.PoseMonitor(Timing(pc.FORMAL_PROFILE, reference_steps, total_steps),
                                          motion_speed_limit=actual_speed_limit)

    def joint(self, step):
        return self.motion.at(self.motion.b_end + step)['q']

    def fk(self, q):
        return pc.scanner_from_ee(self.model.forward(q, self.base)['link_6'])

    def observe(self, sample, committed_step):
        from _cr12_demo_reference import feedback_reference, observe_positioning
        # The native effort owner has already paired this commit to its next measured source.
        step = committed_step - self.start_clock[0] + 1
        reference = feedback_reference('ARM_POSITIONING', self, step, True)
        scanner = pc.scanner_from_ee(sample['body_poses']['link_6'])
        return observe_positioning(self.monitor, step, sample, self.start_clock, scanner, reference, self.goal)


def load_speed():
    return json.loads(CONFIG.read_bytes())


def duration(distance, speed, acceleration):
    return max(1.875 * distance / speed, math.sqrt(10 / math.sqrt(3) * distance / acceleration))


def frozen_joint_arrays(f):
    record = f.get('joint_reference_file')
    if record is None:
        return None
    path = Path(__file__).resolve().parents[2] / record['path']
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != record['sha256']:
        raise ValueError('Frozen joint reference identity changed')
    with np.load(io.BytesIO(data), allow_pickle=False) as archive:
        arrays = {key:archive[key] for key in ('q','v','a')}
    for value in arrays.values():
        value.setflags(write=False)
    return arrays


class LocalMotion:
    def __init__(self, initial, speed, joint_arrays=None):
        self.joint_arrays = joint_arrays
        self.q0 = np.asarray(initial['q'])
        self.dq = np.asarray(initial['joint_endpoint']) - self.q0
        self.mount = np.asarray(initial['mount'])
        self.agv = np.asarray(initial['carrier']) @ self.mount
        self.offset = np.asarray(initial['offset'])
        self.yaw = initial['yaw']
        self.carrier_steps = max(1, math.ceil(max(
            duration(np.linalg.norm(self.offset), speed['carrier_reference_m_s'], speed['carrier_acceleration_m_s2']),
            duration(abs(self.yaw), speed['yaw_reference_rad_s'], speed['yaw_acceleration_rad_s2'])) / H))
        self.joint_steps = max(1, math.ceil(duration(np.max(np.abs(self.dq)), speed['joint_reference_rad_s'],
                                                     speed['joint_acceleration_rad_s2']) / pc.DT))
        # Original route includes the initial target and two repeated end packets.
        observation = initial.get('waypoint_observation', {})
        self.warm = observation.get('initial_hold_steps', 24)
        self.b_end = self.warm + self.carrier_steps + 3 + 30
        self.has_carrier = initial.get('segments') != ['A']
        if not self.has_carrier:
            if np.any(self.offset) or self.yaw:
                raise ValueError('Stationary joint fixture received a moving base reference')
            self.b_end = self.warm
        self.total = self.b_end + self.joint_steps + observation.get('max_hold_steps', 120)

    def sends_carrier(self, n):
        return self.has_carrier and self.warm < n <= self.warm+self.carrier_steps+3

    def at(self, n):
        u = np.clip((n-self.warm-1)/self.carrier_steps, 0., 1.)
        f = smooth(u)
        agv = self.agv.copy()
        agv[:3, 3] += self.offset*f
        agv[:3, :3] = pc.rotation_axis_angle([0, 0, 1], self.yaw*f) @ self.agv[:3, :3]
        packet = _packet(agv @ pc.inverse_pose(self.mount)).astype(np.float32)
        if self.joint_arrays is None:
            j = np.clip((n-self.b_end)/self.joint_steps, 0., 1.)
            t = self.joint_steps*pc.DT
            q = self.q0 + self.dq*smooth(j)
            v = self.dq*30*j**2*(1-j)**2/t
            a = self.dq*60*j*(1-j)*(1-2*j)/t**2
        else:
            q, v, a = (self.joint_arrays[key][n] for key in ('q','v','a'))
        return dict(q=q, v=v, a=a, packet=packet, carrier=_xyzw(packet),
                    carrier_ref_speed_m_s=30*u**2*(1-u)**2*np.linalg.norm(self.offset)/(self.carrier_steps*H),
                    carrier_ref_accel_m_s2=60*u*(1-u)*(1-2*u)*np.linalg.norm(self.offset)/(self.carrier_steps*H)**2,
                    phase='INITIAL_HOLD' if n<=self.warm else ('B' if n<=self.b_end else 'A'))

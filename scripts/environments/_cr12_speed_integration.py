"""Frozen experiment inputs for the R5-B surface scene."""
import json
import math
from pathlib import Path

CONFIG = Path(__file__).with_name('configs')
MOTION = CONFIG / 'cr12_m3n4_speed_r5b_v1.json'
SERVO = CONFIG / 'cr12_shared_joint_servo_r5b_v1.json'


def motion_config(carrier_profile=None):
    value = json.loads(MOTION.read_bytes())
    if carrier_profile is not None:
        profile = json.loads(carrier_profile)
        work = {**value['profiles']['work'], **profile}
        return dict(identity=profile['schema'], servo_base=SERVO.name, shared_profile='work',
                    profiles={'work': work}, positioning_after_bridge_intervals=value['positioning_after_bridge_intervals'])
    if value['servo_base'] != SERVO.name or set(value['robot_profile']) != {'r0','r1','r2'}:
        raise ValueError('R5-B work profile or servo selection differs')
    return value


def freeze_carrier(profile):
    """Canonical run-owned bytes. A missing selection retains historical G."""
    if profile is None:
        return None
    fields = {
        'carrier_reference_m_s', 'carrier_acceleration_m_s2', 'yaw_reference_rad_s',
        'yaw_acceleration_rad_s2', 'input_linear_speed_m_s', 'input_linear_acceleration_m_s2',
        'input_yaw_speed_rad_s', 'input_angular_acceleration_rad_s2', 'actual_yaw_guard_rad_s',
    }
    if (not isinstance(profile, dict) or profile.get('schema') != 'cr12_carrier_direct_v1'
            or set(profile) != fields | {'schema'}
            or any(type(profile[k]) not in (int, float) or not math.isfinite(profile[k])
                   or profile[k] <= 0 for k in fields)):
        raise ValueError('Invalid shared Carrier motion profile')
    return json.dumps(profile, sort_keys=True, separators=(',', ':')).encode()


def work_for(scenario, robot):
    cfg = getattr(scenario, 'work_motion', None)
    if getattr(scenario, 'carrier_profile_bytes', None):
        return dict(scenario.shared_work_items)
    return None if cfg is None else cfg['profiles'][cfg['robot_profile'][f'r{robot}']]


def servo_config():
    return json.loads(SERVO.read_bytes())

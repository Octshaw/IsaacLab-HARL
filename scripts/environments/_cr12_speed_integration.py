"""Frozen experiment inputs for the R5-B surface scene."""
import json
from pathlib import Path

CONFIG = Path(__file__).with_name('configs')
MOTION = CONFIG / 'cr12_m3n4_speed_r5b_v1.json'
SERVO = CONFIG / 'cr12_shared_joint_servo_r5b_v1.json'


def motion_config():
    value = json.loads(MOTION.read_bytes())
    if value['servo_base'] != SERVO.name or set(value['robot_profile']) != {'r0','r1','r2'}:
        raise ValueError('R5-B work profile or servo selection differs')
    return value


def work_for(scenario, robot):
    cfg = getattr(scenario, 'work_motion', None)
    return None if cfg is None else cfg['profiles'][cfg['robot_profile'][f'r{robot}']]


def servo_config():
    return json.loads(SERVO.read_bytes())

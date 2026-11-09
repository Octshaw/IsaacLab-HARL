"""Approved two-task CR12 inputs, frozen before execution (WORLD scanner poses).

The bytes are little-endian float64, row-major 4x4 T_WS. Nominal joints explain
the original FK fixture; they are never direct runtime joint commands. Runtime
does not read dated evidence or reconstruct goals from an arrival sample.
"""
from __future__ import annotations

import hashlib
import math

import numpy as np


GOAL_BYTES_HEX = (
    '5d33ed5d44b6ebbf68cd29eb92ffdfbf213c06325243813fb20169bceba6dc3f35fe379d0e00e03f764e204b6cb6ebbf76069b329d80623fdbacf8dfba9fbdbf04f5beca5546793f05f5beca5546793fcdc99925b0ffef3fb1eacd1d8e1a0740000000000000000000000000000000000000000000000000000000000000f03f',
    '4c8831416fe8eebf019964b5a18fd0bfd2c90bbc4937873f023005656f18e43faf71f9ccfc90d03f868995c19de8eebfa9a02cc7b7ce7a3fe31d91083b439e3f50755ba2acf4823f51755ba2acf4823f1c6ef7544cffef3f2a482063751a0740000000000000000000000000000000000000000000000000000000000000f03f',
)
GOAL_SHA256 = (
    '086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b',
    '600488100a2c9f58254dfb17abf5acd1a14a1a6b6968a914af8c4d727feb0591',
)
STATIONS = ((0.3, 0.0, 0.053, math.pi/12), (0.45, 0.10, 0.053, math.pi/6))
NOMINAL_Q_DEG = ((0., .5, -.5, 0., .5, 0.), (0., .75, -.5, 0., .5, 0.))
GOAL_ENCODING = 'little-endian-float64-row-major-4x4'
DERIVED_URDF_SHA256 = '7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9'


def _task_id(task_id):
    if type(task_id) is not int or task_id not in (0, 1):
        raise ValueError('this explicit fixture has exactly task0 and task1')
    return task_id


def world_goal(task_id):
    task_id = _task_id(task_id)
    raw = bytes.fromhex(GOAL_BYTES_HEX[task_id])
    if hashlib.sha256(raw).hexdigest() != GOAL_SHA256[task_id]:
        raise ValueError('frozen WORLD scanner goal bytes changed')
    return np.frombuffer(raw, dtype='<f8').reshape(4, 4).copy()


def station(task_id):
    return STATIONS[_task_id(task_id)]


def task_input(task_id):
    """Independent request geometry; adapter generates all execution identities."""
    task_id = _task_id(task_id)
    result = dict(world_goal=world_goal(task_id).tolist(), world_goal_sha256=GOAL_SHA256[task_id],
        world_goal_bytes_hex=GOAL_BYTES_HEX[task_id], goal_encoding=GOAL_ENCODING,
        base_goal_xyzyaw=list(station(task_id)), base_goal_frame='world / AGV link origin')
    if task_id == 0:
        result.update(source='MobileBasePlan configured END_POSE and GOAL_Q_DEG',
            stance_selection='one original configured fixture stance')
    else:
        result.update(position_units='m', angle_units='rad',
            world_goal_frame='WORLD scanner origin and axes; T_WS column-vector transform',
            nominal_q_degrees=list(NOMINAL_Q_DEG[task_id]),
            nominal_q_radians=np.deg2rad(NOMINAL_Q_DEG[task_id]).tolist(),
            source='Pre-execution fixed fixture FK: current accepted derived URDF; KinematicModel.forward(q_nominal,station1); scanner_from_ee/T_ES',
            actual_q_must_equal_nominal=False)
    return result


def fixture_manifest():
    return dict(schema='cr12_two_task_fixed_inputs_v1', E=1, M=1, N=2,
        fixed_before_episode=True, goal_encoding=GOAL_ENCODING,
        derived_urdf_sha256=DERIVED_URDF_SHA256,
        tasks=[dict(task_id=k, nominal_q_degrees=list(NOMINAL_Q_DEG[k]), task=task_input(k))
               for k in (0, 1)],
        identities='task descriptors only; execution goal/capture/claim identities are adapter generated')

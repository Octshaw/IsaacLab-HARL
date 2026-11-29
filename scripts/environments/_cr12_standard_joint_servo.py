"""Named, single-owner effort transactions. The caller owns the physics clock."""
import json
import time
from pathlib import Path

import numpy as np

from _cr12_asset_math import JOINT_NAMES
from _cr12_pose_control import DT

CONFIG = Path(__file__).parent / 'configs/cr12_standard_joint_servo_v1.json'


def settings():
    return json.loads(CONFIG.read_bytes())


def reference(segment, step):
    q = segment.joint(step)
    if getattr(segment,'work',None):
        u=float(np.clip(step/segment.arc_steps,0.,1.))
        return q,(segment.q1-segment.q0)*(30*u*u*(1-u)**2/(segment.arc_steps*DT))
    return q, (q - segment.joint(step - 1)) / DT


def select_gravity(vector, meta, names, expected):
    ids = [list(meta.dof_names).index(n) for n in names]
    width = len(ids)
    extra = 0 if meta.fixed_base else 6
    if vector.shape != (1, width + extra) or not np.isfinite(vector).all():
        raise ValueError(f'Gravity compensation shape or values invalid: {vector}')
    # The 4.5 docs give length, not ordering. Use the measured loaded pose
    # to distinguish the base wrench from torque, before submitting effort.
    offsets = (0, 6) if extra else (0,)
    errors = {i: float(np.linalg.norm(vector[0, i + np.asarray(ids)] - expected)) for i in offsets}
    offset = min(errors, key=errors.get)
    scale = float(np.linalg.norm(expected))
    if (len(errors) > 1 and np.isclose(*errors.values())) or errors[offset] > max(.02, .02 * scale):
        raise ValueError(f'Gravity layout/sign unresolved at this pose: model={expected}, actual={vector}, errors={errors}')
    return offset, ids


class JointServo:
    def __init__(self, view, cfg, owner):
        from isaaclab.actuators import IdealPDActuator, IdealPDActuatorCfg
        from isaaclab.utils.types import ArticulationActions
        import torch

        self.torch = torch
        self.action = ArticulationActions
        self.view = view
        self.owner = owner
        names = cfg['joint_names']
        if names != list(JOINT_NAMES) or sorted(view.shared_metatype.dof_names) != sorted(names) or view.count != 1:
            raise ValueError('Explicit servo requires one identified six-axis articulation')
        params = dict(joint_names_expr=names)
        for prop, key in [('stiffness','kp'), ('damping','kd'), ('effort_limit','effort_limit'),
                          ('effort_limit_sim','effort_limit')]:
            params[prop] = dict(zip(names,cfg[key]))
        params['velocity_limit_sim'] = cfg['max_velocity_rad_s']
        self.actuator = IdealPDActuator(IdealPDActuatorCfg(**params),names,slice(None),1,'cpu')
        self.ids = [list(view.shared_metatype.dof_names).index(n) for n in names]
        self.offset = None
        self.last = None
        self.write_started = None
        self.closed = False

    def handoff(self, previous, successor):
        if self.closed or self.owner != previous or successor is None:
            raise ValueError('Invalid effort ownership transfer')
        self.owner = successor

    def prepare(self, owner, step, q, dq, qref, vref, model_hold):
        if self.closed or self.owner != owner or self.write_started is not None:
            raise ValueError('Effort owner or previous write invalid')
        if self.last is not None and step != self.last + 1:
            raise ValueError('Effort proposal must follow last committed Physics boundary')
        start = time.perf_counter()
        vector = self.view.get_gravity_compensation_forces().copy()
        fetched = time.perf_counter()
        if self.offset is None:
            self.offset, self.ids = select_gravity(vector,self.view.shared_metatype,JOINT_NAMES,model_hold)
        gravity = vector[0,self.offset + np.array(self.ids)]
        values = [np.array(x,np.float32,copy=True).reshape(1,6) for x in (qref,vref,gravity,q,dq)]
        if not all(np.isfinite(v).all() for v in values):
            raise ValueError('Non-finite explicit servo input')
        pos,vel,ff,actual,speed = [self.torch.from_numpy(x) for x in values]
        converted = time.perf_counter()
        action = self.action(joint_positions=pos,joint_velocities=vel,joint_efforts=ff)
        out = self.actuator.compute(action,actual,speed)
        if out.joint_positions is not None or out.joint_velocities is not None:
            raise ValueError('Explicit actuator returned a second command channel')
        effort = out.joint_efforts.detach().numpy()[0].copy()
        raw = self.actuator.computed_effort.detach().numpy()[0].copy()
        if not np.isfinite(effort).all() or not np.isfinite(raw).all():
            raise ValueError('Invalid actuator output')
        return dict(step=step,owner=owner,q_ref=values[0][0],dq_ref=values[1][0],gravity_native=vector[0],
                    gravity=gravity,raw=raw,effort=effort,offset=self.offset,ids=self.ids,
                    gravity_s=fetched-start,conversion_s=converted-fetched,pd_s=time.perf_counter()-converted)

    def commit(self, owner, command, clock, record):
        step = command['step']
        if (self.closed or self.owner != owner or command['owner'] != owner or clock()[0] != step
                or self.write_started is not None or (self.last is not None and self.last+1 != step)):
            raise ValueError('Stale effort transaction')
        values = np.empty((1,6),np.float32)
        values[0,self.ids] = command['effort']
        self.write_started = step
        returned = False
        start = time.perf_counter()
        try:
            self.view.set_dof_actuation_forces(values,np.array([0],np.uint32))
            returned = True
            back = self.view.get_dof_actuation_forces().copy()
            if clock()[0] != step or not np.array_equal(back,values):
                raise ValueError(f'Effort readback mismatch: {back} vs {values}')
            record(dict(kind='commit',step=step,owner=owner,setter=values[0],getter=back[0],
                        write_read_s=time.perf_counter()-start))
        except BaseException:
            self.closed = True
            record(dict(kind='failed_write',step=step,owner=owner,setter_returned=returned))
            raise
        self.last = step
        self.write_started = None

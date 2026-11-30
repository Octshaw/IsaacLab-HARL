"""Explicit mobile-only native reader and pose-only root-link writer.

No runtime package is imported here.  Runtime objects are supplied by the sole
Host; this module never steps physics, changes USD, writes velocity, or changes
joint state.  CPU doubles test the contract, not PhysX support for moving roots.

Installed 4.5 basis: articulation.py write_root_link_pose_to_sim; its data
adapter treats native root/link transforms as link XYZW poses, but native
velocities as world COM twists.  Native setters are NOT kinematic targets.
"""
from __future__ import annotations

import copy
import math

import numpy as np

import _cr12_pose_control as pc
import _cr12_acceleration_diagnostic_contract as acceleration_contract
from _cr12_asset_math import BODY_NAMES, JOINT_NAMES


WRITE_API = 'Articulation.write_root_link_pose_to_sim -> ArticulationView.set_root_transforms'
GETTERS = ('get_root_transforms', 'get_root_velocities', 'get_link_transforms',
           'get_link_velocities', 'get_coms', 'get_dof_positions',
           'get_dof_velocities', 'get_jacobians')
THRESHOLDS = {
    'root_body_position_m': 1e-5, 'root_body_rotation_rad': 1e-5,
    'fk_position_m': 1e-4, 'fk_rotation_rad': 1e-4,
    'jacobian_max_abs': 1e-4, 'instantaneous_twist_max_abs': 1e-4,
    'position_tracking_m': .0005, 'rotation_tracking_rad': .001,
    # Two float32 pose errors (5e-6 each) divided by dt, plus half-step
    # maximum reference acceleration.  These are NOT tracking tolerance/dt.
    'fd_linear_mps': .0017, 'fd_angular_rps': .0025,
    'native_pose_resolution_m': 5e-6, 'native_rotation_resolution_rad': 5e-6,
    'reference_linear_acceleration_mps2': .1,
    'reference_angular_acceleration_rps2': .3,
    # Root/agv world link-origin limits, independent of the FK/FD checks.
    # Native velocity resolution is bounded by 5e-6 at each endpoint;
    # acceleration allowance = 2 * 5e-6 / (1/120) = .0012.
    'base_linear_speed_mps': .1, 'base_angular_speed_rps': .15,
    'base_linear_acceleration_mps2': .1, 'base_angular_acceleration_rps2': .3,
    'native_linear_velocity_resolution_mps': 5e-6,
    'native_angular_velocity_resolution_rps': 5e-6,
    'native_linear_acceleration_allowance_mps2': .0012,
    'native_angular_acceleration_allowance_rps2': .0012,
    'mechanism_window_ticks': 120,
}


def _fail(message, **details):
    raise pc.PoseCheckError('MOBILE_NATIVE', message, **details)


def _paths(values):
    if isinstance(values, str):
        return [values]
    return [item for value in values for item in _paths(value)]


def _plain(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    return value


def _clock(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 2
            or type(value[0]) is not int or value[0] < 0
            or not math.isfinite(float(value[1])) or float(value[1]) < 0):
        _fail('Invalid Host physics clock', value=value)
    return value[0], float(value[1])


def _pose_xyzw(value):
    value = pc._array(value, (7,), 'native XYZW pose')
    return pc.pose_from_wxyz(value[:3], value[[6, 3, 4, 5]])


def _pose_vector(value):
    p, q = pc.pose_to_wxyz(value)
    return np.r_[p, q]


def interval_twist(previous, current, dt):
    """World link-origin interval-average translation and rotation-vector/dt."""
    previous, current = pc._transform(previous), pc._transform(current)
    if not math.isfinite(dt) or dt <= 0:
        _fail('Interval dt must be positive')
    relative = np.eye(4)
    relative[:3, :3] = current[:3, :3] @ previous[:3, :3].T
    _, q = pc.pose_to_wxyz(relative)
    length = float(np.linalg.norm(q[1:]))
    angular = (2 * q[1:] if length < 1e-12 else
               2 * math.atan2(length, q[0]) * q[1:] / length)
    return np.r_[(current[:3, 3]-previous[:3, 3])/dt, angular/dt]


def com_to_link_twist(com_twist, link_pose, com_position_local):
    """v_link = v_COM - omega cross (R_world_link * c_link)."""
    result = pc._array(com_twist, (6,), 'world COM twist')
    offset = pc._transform(link_pose)[:3, :3] @ pc._array(com_position_local, (3,), 'COM offset')
    result[:3] -= np.cross(result[3:], offset)
    return result


class NativeBaseProvider:
    """Independent copies from native getters at an unchanged Host clock."""

    def __init__(self, robot, info, model, *, clock, synchronize,
                 physics_in_progress=None, expected_device='cuda:0', layout='fixed', carrier_provider=None,
                 retain_return_buffers=False):
        if expected_device not in ('cuda:0', 'cpu'):
            _fail('Only the explicit runtime cuda:0 or CPU test device is allowed')
        self.robot, self.info, self.model = robot, info, model
        self.clock, self.synchronize = clock, synchronize
        self.physics_in_progress = physics_in_progress or (lambda: False)
        self.expected_device = expected_device
        if layout not in ('fixed', 'carrier_floating') or ((layout == 'carrier_floating') != (carrier_provider is not None)):
            _fail('Carrier provider requires the explicit floating layout')
        self.layout, self.carrier_provider = layout, carrier_provider
        # Installed tensors/api.py:get_coms explicitly passes device=-1; the
        # other seven state getters allocate on the simulation frontend device.
        self.getter_devices = {name: ('cpu' if name == 'get_coms' else expected_device)
                               for name in GETTERS}
        self.getter_metadata = {}
        self.mapping = pc.resolve_mapping(robot.body_names, robot.joint_names, robot.is_fixed_base, layout=layout)
        self.body_ids, self.joint_ids = self.mapping['body_ids'], self.mapping['joint_ids']
        self.view = robot.root_physx_view
        self.read_attempts = self.read_count = self.synchronization_calls = 0
        self.getter_counts = {name: 0 for name in GETTERS}
        self.identity = self._identity()
        self.last_sample = None
        self._template = None
        self.partial_raw_read = None
        self.diagnostic_packets = {}
        self._captured_sample = None
        # Explicit diagnostic opt-in. These references are never sample inputs;
        # the original copying/order below is unchanged, and the owner releases
        # them at the current callback boundary.
        self.retain_return_buffers = bool(retain_return_buffers)
        self.return_buffers = {}

    def _identity(self):
        robot, view, info = self.robot, self.robot.root_physx_view, self.info
        if (not robot.is_initialized or bool(robot.is_fixed_base) != (self.layout == 'fixed') or robot.num_instances != 1
                or robot.num_bodies != 7 or robot.num_joints != 6
                or len(info['colliders']) != 10):
            _fail('Native fixed 7-body/6-DOF/10-collider identity changed')
        mapping = pc.resolve_mapping(robot.body_names, robot.joint_names, robot.is_fixed_base, layout=self.layout)
        if mapping != self.mapping:
            _fail('Native body/joint names or indices changed')
        bodies, joints = info['body_paths'], info['joint_paths']
        links, dofs, roots = (_paths(getattr(view, key)) for key in ('link_paths', 'dof_paths', 'prim_paths'))
        expected_roots = [info['fixed_joint']] if self.layout == 'fixed' else [bodies['agv']]
        binding_valid = (sorted(info['fixed_bindings'], key=len) == [[], [bodies['agv']]]
                         if self.layout == 'fixed' else info.get('fixed_bindings') == []
                         and info.get('layout') == 'carrier_floating')
        if (set(bodies) != set(BODY_NAMES) or set(joints) != set(JOINT_NAMES)
                or len(links) != 7 or len(dofs) != 6 or len(roots) != 1
                or roots != info['articulation_roots'] or roots != expected_roots
                or [links[i] for i in self.body_ids] != [bodies[n] for n in BODY_NAMES]
                or [dofs[i] for i in self.joint_ids] != [joints[n] for n in JOINT_NAMES]
                or not binding_valid):
            _fail('Native root/body/joint mapping differs from inspected fixed asset')
        colliders = [(item['path'], item['body']) for item in info['colliders']]
        if (len(set(p for p, _ in colliders)) != 10
                or any(name not in bodies or not path.startswith(bodies[name]+'/') for path, name in colliders)):
            _fail('Collider ownership or unique paths changed')
        return {'robot_object_id': id(robot), 'view_object_id': id(view),
                'fixed_base': bool(robot.is_fixed_base), 'body_count': 7, 'joint_count': 6,
                'collider_count': 10, 'root_paths': roots, 'body_paths': links,
                'joint_paths': dofs, 'colliders': colliders,
                'body_indices': list(self.body_ids), 'joint_indices': list(self.joint_ids)}

    def _get(self, name, shape):
        raw = getattr(self.view, name)()
        if self.retain_return_buffers and name in ('get_root_velocities', 'get_link_velocities'):
            self.return_buffers[name] = raw
        self.getter_counts[name] += 1
        if self.layout == 'carrier_floating' and self.partial_raw_read is not None:
            copied_raw = raw.clone() if hasattr(raw, 'clone') else raw.copy()
            if hasattr(copied_raw, 'detach'):
                copied_raw = copied_raw.detach().cpu().numpy()
            self.partial_raw_read['getters'][name] = dict(values=np.asarray(copied_raw).tolist(),
                shape=list(raw.shape), dtype=str(raw.dtype), device=str(getattr(raw, 'device', 'cpu')))
        if tuple(raw.shape) != shape or str(raw.dtype) not in ('float32', 'torch.float32'):
            _fail('Native getter shape/dtype mismatch', getter=name, shape=list(raw.shape), dtype=str(raw.dtype))
        device = str(getattr(raw, 'device', 'cpu'))
        self.getter_metadata[name] = {'dtype': str(raw.dtype), 'device': device, 'shape': list(raw.shape)}
        if device != self.getter_devices[name]:
            _fail('Native getter device mismatch', getter=name, device=device,
                  expected_device=self.getter_devices[name])
        if name == 'get_root_transforms':
            self._template = raw.clone() if hasattr(raw, 'clone') else raw.copy()
        copied = raw.clone() if hasattr(raw, 'clone') else raw.copy()
        if hasattr(copied, 'detach'):
            copied = copied.detach().cpu().numpy()
        copied = np.array(copied, dtype=np.float64, copy=True)
        if not np.isfinite(copied).all():
            _fail('Nonfinite native getter', getter=name)
        return copied

    def read(self):
        if self.layout == 'carrier_floating' and self._captured_sample is not None:
            sample, self._captured_sample = self._captured_sample, None
            if sample['clock'] != _clock(self.clock()):
                _fail('Captured native sample crossed the physics boundary')
            return sample
        self.read_attempts += 1
        if self.retain_return_buffers:
            self.return_buffers.clear()
        if self.physics_in_progress():
            _fail('Native read requested while Host physics dispatcher is active')
        before = _clock(self.clock())
        if self.layout == 'carrier_floating':
            self.partial_raw_read = dict(clock=list(before), phase='S4', source='native_getters', getters={}, complete=False)
        identity = self._identity()
        if identity != self.identity or self.robot.root_physx_view is not self.view:
            _fail('Articulation or view identity changed')
        self.synchronization_calls += 1
        synchronized = self.synchronize()
        if synchronized is False:
            _fail('Native kinematic synchronization explicitly failed')
        if _clock(self.clock()) != before:
            _fail('Kinematic synchronization advanced physics clock')
        root_raw = self._get('get_root_transforms', (1, 7))[0]
        root_com_twist = self._get('get_root_velocities', (1, 6))[0]
        raw_poses = self._get('get_link_transforms', (1, 7, 7))[0, self.body_ids]
        com_twists = self._get('get_link_velocities', (1, 7, 6))[0, self.body_ids]
        coms = self._get('get_coms', (1, 7, 7))[0, self.body_ids]
        q = self._get('get_dof_positions', (1, 6))[0, self.joint_ids]
        dq = self._get('get_dof_velocities', (1, 6))[0, self.joint_ids]
        shape = (1, 6, 6, 6) if self.layout == 'fixed' else (1, 7, 6, 12)
        raw_j = self._get('get_jacobians', shape)
        columns = self.joint_ids if self.layout == 'fixed' else self.mapping['arm_columns']
        native_j = raw_j[0, self.mapping['jacobian_row']][:, columns].copy()
        poses = {name: _pose_xyzw(row) for name, row in zip(BODY_NAMES, raw_poses)}
        root = _pose_xyzw(root_raw)
        link_twists = np.array([com_to_link_twist(twist, poses[name], com[:3])
                               for name, twist, com in zip(BODY_NAMES, com_twists, coms)])
        root_link_twist = com_to_link_twist(root_com_twist, root, coms[0, :3])
        if _clock(self.clock()) != before:
            _fail('Native getters advanced or crossed a physics boundary')
        sample = dict(clock=before, root_pose=root, body_poses=poses, q=q, dq=dq,
                      jacobian=native_j, com_local=coms[:, :3].copy(),
                      root_com_velocity_w=root_com_twist, root_link_velocity_w=root_link_twist,
                      body_com_velocity_w=com_twists, body_link_velocity_w=link_twists,
                      identity=copy.deepcopy(identity), source='independent_native_getters',
                      synchronization_calls=self.synchronization_calls)
        if self.layout == 'carrier_floating':
            sample['carrier'] = self.carrier_provider.read(phase='S4')
            if tuple(sample['carrier']['clock']) != before or _clock(self.clock()) != before:
                _fail('Carrier and articulation snapshots crossed clocks')
            sample['layout'] = self.layout
            self.partial_raw_read['complete'] = True
        self.read_count += 1
        self.last_sample = sample
        return sample

    def capture_post_physics(self):
        if self.layout != 'carrier_floating' or self._captured_sample is not None:
            _fail('Carrier raw sample may be captured only once before consumption')
        sample = self.read()
        self._captured_sample = sample
        return sample

    def release_return_buffers(self):
        """Drop optional native-buffer references before leaving their owner."""
        self.return_buffers.clear()

    def diagnostic_snapshot(self, phase):
        """Carrier-only opt-in: unsynchronized native pose/twist at S2a/S4a."""
        if self.layout != 'carrier_floating' or phase not in ('S2a', 'S4a') or self.physics_in_progress():
            _fail('Invalid carrier diagnostic snapshot phase')
        before = _clock(self.clock())
        packet = dict(phase=phase, clock=list(before), source='native_getters_without_kinematic_sync',
                      articulation={}, carrier=None, complete=False)
        self.partial_raw_read = dict(clock=list(before), phase=phase, source='native_getters', getters={}, complete=False)
        self.diagnostic_packets[phase] = packet
        for name, shape in (('get_root_transforms', (1, 7)), ('get_root_velocities', (1, 6))):
            value = self._get(name, shape)
            packet['articulation'][name] = value.tolist()
        packet['carrier'] = _plain(self.carrier_provider.read(phase=phase))
        if _clock(self.clock()) != before:
            _fail('Diagnostic getters advanced physics clock')
        packet['complete'] = True
        self.partial_raw_read['complete'] = True
        return copy.deepcopy(packet)

    def summary(self):
        result = dict(read_attempts=self.read_attempts, native_reads=self.read_count,
                    synchronization_calls=self.synchronization_calls,
                    synchronization_api='SimulationView.update_articulations_kinematic',
                    synchronization_advances_clock=False, getter_calls=dict(self.getter_counts),
                    getter_expected_devices=dict(self.getter_devices),
                    getter_metadata=copy.deepcopy(self.getter_metadata),
                    identity=_plain(self.identity), device=self.expected_device,
                    actual_source='native backend getters; never robot.data root command cache',
                    pose_convention='world link frame, native XYZW; exported WXYZ',
                    velocity_convention='world COM twists; link origins subtract omega cross R*c')
        if self.layout == 'carrier_floating':
            result.update(layout=self.layout, mapping=copy.deepcopy(self.mapping),
                          carrier=self.carrier_provider.summary(), partial_raw_read=copy.deepcopy(self.partial_raw_read),
                          diagnostic_packets=copy.deepcopy(self.diagnostic_packets))
        return result


class RootMotionWriter:
    """One prepared pose write followed by exactly one Host physics step.

    All checks use post-physics native copies.  observe_hold performs no writes.
    Any failed write/observation poisons this object; it cannot silently retry.
    """

    def __init__(self, provider, *, dt=1/120, position_tolerance_m=.0005,
                 rotation_tolerance_rad=.001, clock_contract=None):
        if (abs(dt-1/120) > 1e-12 or position_tolerance_m != THRESHOLDS['position_tracking_m']
                or rotation_tolerance_rad != THRESHOLDS['rotation_tracking_rad']):
            _fail('Mobile native thresholds must equal the frozen profile')
        self.provider, self.dt = provider, dt
        if clock_contract is not None:
            from _cr12_native_time import NativeClockContract
            if type(clock_contract) is not NativeClockContract:
                _fail('Explicit frozen native clock contract required')
        self.clock_contract = clock_contract
        self.measurement_dt = dt if clock_contract is None else clock_contract.native_dt
        self.initial = provider.read()
        if clock_contract is not None:
            clock_contract.evidence(self.initial['clock'], 0)
        self.last = self.initial
        self.pending = None
        self._prepared_token = None
        self.poisoned = False
        self.write_attempts = self.write_calls = self.observations = self.hold_observations = 0
        self.last_navigation_tick = 0
        self.thresholds = dict(THRESHOLDS)
        self.check_counts = {key: 0 for key in ('clock', 'identity', 'root_body', 'fk', 'jacobian',
                            'instantaneous_twist', 'root_tracking', 'root_interval_velocity',
                            'base_native_speed', 'base_actual_increment', 'base_native_acceleration')}
        self.maxima = {}
        self.window_rows = []
        self.mechanism_window = None
        self.last_record = self.first_failure = None
        self._check_spatial(self.initial)

    def _ready(self):
        if self.poisoned:
            _fail('Mobile native writer is poisoned after a prior failure')
        if self.provider.physics_in_progress():
            _fail('Root operation requested inside physics dispatcher')

    def prepare(self, pose, *, reference_twist_w, navigation_tick):
        self._ready()
        if self.pending is not None or _clock(self.provider.clock()) != self.last['clock']:
            _fail('Prepare requires the last observed OPEN physics boundary')
        if type(navigation_tick) is not int or navigation_tick != self.last_navigation_tick+1:
            _fail('Navigation command index must advance once')
        if self.clock_contract is not None and navigation_tick > 720:
            _fail('Frozen native motion route permits only 720 pose submissions')
        command = {'pose': pc._transform(pose),
                   'reference_twist_w': pc._array(reference_twist_w, (6,), 'reference link-origin twist'),
                   'navigation_tick': navigation_tick, 'before_clock': self.last['clock'], 'submitted': False}
        self.pending = command
        # The public token contains no mutable command buffers.  The writer
        # retains its own copied pose/reference and rejects foreign/reused tokens.
        self._prepared_token = object()
        return self._prepared_token

    def submit(self, prepared):
        self._ready()
        if prepared is not self._prepared_token or self.pending is None or self.pending['submitted']:
            _fail('Submit requires the one owned unsubmitted preparation')
        prepared = self.pending
        if _clock(self.provider.clock()) != prepared['before_clock']:
            _fail('Physics advanced between root prepare and submit')
        self.write_attempts += 1
        self.poisoned = True
        vector = _pose_vector(prepared['pose'])[None, :]
        template = self.provider._template
        value = (template.new_tensor(vector) if hasattr(template, 'new_tensor') else
                 np.array(vector, dtype=np.float32))
        try:
            self.provider.robot.write_root_link_pose_to_sim(value)
            if _clock(self.provider.clock()) != prepared['before_clock']:
                _fail('Root writer advanced physics clock')
        except BaseException as exc:
            self.first_failure = dict(mode='ROOT_WRITE', clock=list(_clock(self.provider.clock())),
                command_root_pose_wxyz=vector[0].tolist(), error=str(exc),
                details=_plain(getattr(exc, 'details', {})), checks_passed=False,
                actual_readback_after_failed_write=False)
            self.last_record = copy.deepcopy(self.first_failure)
            raise
        prepared['submitted'] = True
        self.write_calls += 1
        self.last_navigation_tick = prepared['navigation_tick']
        self.poisoned = False
        return {'api': WRITE_API, 'clock': list(prepared['before_clock']),
                'navigation_tick': prepared['navigation_tick'], 'root_pose_wxyz': vector[0].tolist(),
                'root_velocity_writes': 0}

    def _metric(self, name, value, threshold):
        value = float(value)
        self.maxima[name] = max(value, self.maxima.get(name, 0.))
        if not math.isfinite(value) or value > threshold:
            _fail('Native mobile consistency failed', metric=name, actual=value, threshold=threshold)

    def _check_spatial(self, sample):
        self.check_counts['identity'] += 1
        p, a = pc.pose_error(sample['root_pose'], sample['body_poses']['agv'])
        self._metric('root_body_position_m', p, THRESHOLDS['root_body_position_m'])
        self._metric('root_body_rotation_rad', a, THRESHOLDS['root_body_rotation_rad'])
        self._metric('root_body_twist_max_abs', np.max(np.abs(
            sample['root_com_velocity_w']-sample['body_com_velocity_w'][0])), 1e-4)
        self.check_counts['root_body'] += 1
        poses, origins, axes = self.provider.model._chain(sample['q'], sample['root_pose'])
        for name in BODY_NAMES:
            p, a = pc.pose_error(sample['body_poses'][name], poses[name])
            self._metric('fk_position_m', p, THRESHOLDS['fk_position_m'])
            self._metric('fk_rotation_rad', a, THRESHOLDS['fk_rotation_rad'])
        self.check_counts['fk'] += 1
        actor_j, expected_j = self.provider.model.jacobians(sample['q'], sample['root_pose'], sample['com_local'][-1])
        if self.provider.layout == 'carrier_floating':
            if not hasattr(self, 'floating_jacobian_adapter'):
                self.floating_jacobian_adapter = pc.select_jacobian_adapter(sample['jacobian'], actor_j, expected_j)
            if self.floating_jacobian_adapter['reference_point'] == 'actor':
                expected_j = actor_j
        self._metric('jacobian_max_abs', np.max(np.abs(sample['jacobian']-expected_j)), THRESHOLDS['jacobian_max_abs'])
        self.check_counts['jacobian'] += 1
        base_twist = sample['root_link_velocity_w']
        for index, name in enumerate(BODY_NAMES):
            pose = sample['body_poses'][name]
            com_world = pose[:3, 3] + pose[:3, :3] @ sample['com_local'][index]
            expected = np.r_[base_twist[:3]+np.cross(base_twist[3:], com_world-sample['root_pose'][:3, 3]), base_twist[3:]]
            for joint in range(index):
                expected += np.r_[np.cross(axes[joint], com_world-origins[joint]), axes[joint]] * sample['dq'][joint]
            self._metric('instantaneous_twist_max_abs', np.max(np.abs(
                sample['body_com_velocity_w'][index]-expected)), THRESHOLDS['instantaneous_twist_max_abs'])
        self.check_counts['instantaneous_twist'] += 1

    def observe(self):
        self._ready()
        if self.pending is None or not self.pending['submitted']:
            _fail('Post-physics observation requires a submitted root command')
        return self._observe(self.pending['pose'], self.pending['reference_twist_w'], moving=True)

    def _check_base_motion_limits(self, sample, row, *,
            acceleration_policy=acceleration_contract.STOP_ON_MODEL_BUDGET,
            acceleration_scope=None, acceleration_sink=None):
        """Actual agv link-origin world motion, at consecutive native clocks.

        Arm links can have additional joint motion; their twists are separately
        checked against the actual dq and original kinematic chain.
        """
        twist = sample['root_link_velocity_w']
        previous_twist = self.last['root_link_velocity_w']
        increment_p, increment_a = pc.pose_error(sample['root_pose'], self.last['root_pose'])
        metrics = {
            'base_linear_speed_mps': float(np.linalg.norm(twist[:3])),
            'base_angular_speed_rps': float(np.linalg.norm(twist[3:])),
            'base_translation_increment_m': increment_p,
            'base_rotation_increment_rad': increment_a,
            'base_linear_acceleration_mps2': float(np.linalg.norm(twist[:3]-previous_twist[:3])/self.measurement_dt),
            'base_angular_acceleration_rps2': float(np.linalg.norm(twist[3:]-previous_twist[3:])/self.measurement_dt),
        }
        # Preserve every measured value on failure, even when the first guard
        # rejects; a later guard must not hide the observed failed-tick motion.
        row.update(metrics)
        for key, value in metrics.items():
            self.maxima[key] = max(value, self.maxima.get(key, 0.))
        if acceleration_policy != acceleration_contract.STOP_ON_MODEL_BUDGET:
            # The original metrics were already measured above. Save the two
            # diagnostic facts before another hard check can reject this row;
            # no exception is caught or poison state cleared to continue.
            observation = acceleration_contract.evaluate_acceleration(self.last, sample,
                policy=acceleration_policy, scope=acceleration_scope,
                thresholds=THRESHOLDS, h=self.measurement_dt)
            row['acceleration'] = observation
            if not callable(acceleration_sink):
                _fail('Diagnostic writer requires its durable observation sink')
            acceleration_sink(copy.deepcopy(observation))
        elif acceleration_scope is not None:
            _fail('Legacy/fresh acceleration STOP cannot claim diagnostic scope')
        self._metric('base_linear_speed_mps', metrics['base_linear_speed_mps'],
            getattr(self,'linear_speed_limit',THRESHOLDS['base_linear_speed_mps'])+THRESHOLDS['native_linear_velocity_resolution_mps'])
        self._metric('base_angular_speed_rps', metrics['base_angular_speed_rps'],
            getattr(self,'angular_speed_limit',THRESHOLDS['base_angular_speed_rps'])+THRESHOLDS['native_angular_velocity_resolution_rps'])
        self.check_counts['base_native_speed'] += 1
        increment_dt = getattr(self, 'increment_dt', self.dt)
        self._metric('base_translation_increment_m', increment_p,
            getattr(self,'linear_speed_limit',THRESHOLDS['base_linear_speed_mps'])*increment_dt+2*THRESHOLDS['native_pose_resolution_m'])
        self._metric('base_rotation_increment_rad', increment_a,
            getattr(self,'angular_speed_limit',THRESHOLDS['base_angular_speed_rps'])*increment_dt+2*THRESHOLDS['native_rotation_resolution_rad'])
        self.check_counts['base_actual_increment'] += 1
        if acceleration_policy == acceleration_contract.STOP_ON_MODEL_BUDGET:
            self._metric('base_linear_acceleration_mps2', metrics['base_linear_acceleration_mps2'],
                THRESHOLDS['base_linear_acceleration_mps2']+THRESHOLDS['native_linear_acceleration_allowance_mps2'])
            self._metric('base_angular_acceleration_rps2', metrics['base_angular_acceleration_rps2'],
                THRESHOLDS['base_angular_acceleration_rps2']+THRESHOLDS['native_angular_acceleration_allowance_rps2'])
        self.check_counts['base_native_acceleration'] += 1

    def observe_hold(self, reference_pose):
        self._ready()
        if self.pending is not None:
            _fail('Hold observation cannot discard a pending root command')
        return self._observe(pc._transform(reference_pose), np.zeros(6), moving=False)

    def _observe(self, reference_pose, reference_twist, *, moving):
        self.poisoned = True
        row = {'navigation_tick': self.last_navigation_tick, 'mode': 'NAVIGATING' if moving else 'NO_ROOT_WRITE',
               'command_root_pose_wxyz': _pose_vector(reference_pose).tolist(),
               'reference_twist_w': reference_twist.tolist(), 'write_calls': self.write_calls}
        try:
            sample = self.provider.read()
            before, after = self.last['clock'], sample['clock']
            row.update(clock=list(after), actual_root_pose_wxyz=_pose_vector(sample['root_pose']).tolist(),
                       root_com_velocity_w=sample['root_com_velocity_w'].tolist(),
                       root_link_velocity_w=sample['root_link_velocity_w'].tolist(),
                       q=sample['q'].tolist(), dq=sample['dq'].tolist())
            if self.clock_contract is not None:
                # Copy all successfully read native pose/twist fields BEFORE
                # any consistency guard. Failed checks must not hide this tick.
                row.update(native_packet=dict(clock=list(after), source=sample['source'],
                    root_pose_wxyz=_pose_vector(sample['root_pose']).tolist(),
                    body_poses_wxyz={k:_pose_vector(v).tolist() for k,v in sample['body_poses'].items()},
                    root_com_velocity_w=sample['root_com_velocity_w'].tolist(),
                    root_link_velocity_w=sample['root_link_velocity_w'].tolist(),
                    body_com_velocity_w=sample['body_com_velocity_w'].tolist(),
                    body_link_velocity_w=sample['body_link_velocity_w'].tolist(),
                    com_local=sample['com_local'].tolist(), q=sample['q'].tolist(), dq=sample['dq'].tolist()),
                    velocity_reference_point='agv link origin in world; native COM converted using actual rotation')
                self.last_record = row
                average = interval_twist(self.last['root_pose'], sample['root_pose'], self.measurement_dt)
                row.update(interval_twist_w=average.tolist(), fd_denominator_s=self.measurement_dt,
                    fd_linear_error_mps=float(np.linalg.norm(sample['root_link_velocity_w'][:3]-average[:3])),
                    fd_angular_error_rps=float(np.linalg.norm(sample['root_link_velocity_w'][3:]-average[3:])))
            self.last_record = row
            if after[0] != before[0]+1 or abs(after[1]-before[1]-self.dt) > 1e-7:
                _fail('Observation must follow exactly one Host dt', before=before, after=after)
            if self.clock_contract is not None:
                row['clock_evidence'] = self.clock_contract.evidence(
                    after, after[0]-self.clock_contract.initial_clock[0])
            self.check_counts['clock'] += 1
            self._check_spatial(sample)
            self._check_base_motion_limits(sample, row)
            p, a = pc.pose_error(sample['root_pose'], reference_pose)
            self._metric('position_tracking_m', p, THRESHOLDS['position_tracking_m'])
            self._metric('rotation_tracking_rad', a, THRESHOLDS['rotation_tracking_rad'])
            self.check_counts['root_tracking'] += 1
            average = interval_twist(self.last['root_pose'], sample['root_pose'], self.measurement_dt)
            row['interval_twist_w'] = average.tolist()
            linear_error = float(np.linalg.norm(sample['root_link_velocity_w'][:3]-average[:3]))
            angular_error = float(np.linalg.norm(sample['root_link_velocity_w'][3:]-average[3:]))
            row.update(fd_linear_error_mps=linear_error, fd_angular_error_rps=angular_error,
                       position_tracking_m=p, rotation_tracking_rad=a)
            self._metric('fd_linear_mps', linear_error, THRESHOLDS['fd_linear_mps'])
            self._metric('fd_angular_rps', angular_error, THRESHOLDS['fd_angular_rps'])
            self.check_counts['root_interval_velocity'] += 1
            self.observations += 1
            if not moving:
                self.hold_observations += 1
            if moving and self.last_navigation_tick <= THRESHOLDS['mechanism_window_ticks']:
                self.window_rows.append(copy.deepcopy(row))
            if moving and self.last_navigation_tick == THRESHOLDS['mechanism_window_ticks']:
                expected_p, expected_a = pc.pose_error(reference_pose, self.initial['root_pose'])
                measured_p, measured_a = pc.pose_error(sample['root_pose'], self.initial['root_pose'])
                if expected_p < .005 or expected_a < .005:
                    _fail('Initial window is not independently distinguishable from zero motion')
                if measured_p < expected_p-2*THRESHOLDS['position_tracking_m'] or measured_a < expected_a-2*THRESHOLDS['rotation_tracking_rad']:
                    _fail('Initial mechanism window did not demonstrate native movement')
                self.mechanism_window = dict(ticks=self.last_navigation_tick,
                    expected_translation_m=expected_p, measured_translation_m=measured_p,
                    expected_rotation_rad=expected_a, measured_rotation_rad=measured_a,
                    raw_row_count=len(self.window_rows), completed=True)
            self.last, self.pending = sample, None
            self._prepared_token = None
            self.poisoned = False
            row['checks_passed'] = True
            return {'sample': sample, 'checks': copy.deepcopy(self.check_counts), 'record': copy.deepcopy(row)}
        except BaseException as exc:
            row.update(checks_passed=False, error=str(exc), details=_plain(getattr(exc, 'details', {})))
            self.first_failure = copy.deepcopy(row)
            if moving and self.last_navigation_tick <= THRESHOLDS['mechanism_window_ticks']:
                self.window_rows.append(copy.deepcopy(row))
            raise

    def summary(self, *, include_window_rows=False):
        observed = self.provider.last_sample if self.provider.last_sample is not None else self.last
        result = dict(provider=self.provider.summary(), write_api=WRITE_API,
                    root_write_attempts=self.write_attempts, root_write_calls=self.write_calls,
                    root_velocity_writes=0, joint_state_writes=0, physics_step_calls=0,
                    observations=self.observations, hold_no_write_checks=self.hold_observations,
                    thresholds=dict(self.thresholds), check_counts=dict(self.check_counts), maxima=dict(self.maxima),
                    initial_root_pose_wxyz=_pose_vector(self.initial['root_pose']).tolist(),
                    current_root_pose_wxyz=_pose_vector(observed['root_pose']).tolist(),
                    current_native_snapshot_clock=list(observed['clock']),
                    last_accepted_root_pose_wxyz=_pose_vector(self.last['root_pose']).tolist(),
                    last_accepted_clock=list(self.last['clock']),
                    mechanism_window=copy.deepcopy(self.mechanism_window),
                    mechanism_window_raw_count=len(self.window_rows),
                    last_record=copy.deepcopy(self.last_record), first_failure=copy.deepcopy(self.first_failure),
                    poisoned=self.poisoned, pending_command=self.pending is not None,
                    evidence_limit='CPU doubles do not qualify PhysX; pose state setter, no velocity injection/CCD guarantee')
        if include_window_rows:
            result['mechanism_window_rows'] = copy.deepcopy(self.window_rows)
        if self.clock_contract is not None:
            result['clock_contract'] = self.clock_contract.summary()
            result['measurement_dt_s'] = self.measurement_dt
        return result

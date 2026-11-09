"""NumPy-only SE(2), FK, interval enclosures and guards for one frozen route.

This module never steps physics, imports Isaac/Torch or writes robot state.
Geometry results bound current OBJ body-local boxes, not cooked-mesh contacts.
Native movement, velocity semantics and Camera following remain runtime checks.
"""
from __future__ import annotations

import hashlib
import itertools
import math
from pathlib import Path

import numpy as np

import _cr12_pose_control as pc
import _cr12_mobile_base_profile as profile

DEFAULT_URDF = (Path(__file__).resolve().parents[2] /
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/'
    'derived/fixed_lift0_v1/cr12_fixed_lift0.urdf')


class MobileBaseError(RuntimeError):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.category = code
        self.details = details


def _require(condition, code, message, **details):
    if not condition:
        raise MobileBaseError(code, message, **details)


def _array(value, shape, name):
    try:
        result = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise MobileBaseError('mobile_input', f'Invalid {name}') from exc
    _require(result.shape == shape and np.isfinite(result).all(), 'mobile_input', f'Invalid {name}')
    return result


def _pose(value):
    value = _array(value, (4, 4), 'SE3 pose')
    rotation = value[:3, :3]
    _require(np.allclose(value[3], [0, 0, 0, 1], rtol=0, atol=1e-12)
        and np.allclose(rotation.T @ rotation, np.eye(3), rtol=0, atol=1e-6)
        and abs(np.linalg.det(rotation)-1.) <= 1e-6, 'mobile_input', 'Pose must be a proper rigid transform')
    return value


def _tick(value):
    _require(type(value) is int and value >= 0, 'mobile_clock', 'Tick must be a nonnegative Python integer')
    return value


def wrap_yaw(angle):
    _require(type(angle) in (float, int) and math.isfinite(angle), 'mobile_input', 'Yaw must be finite')
    return math.atan2(math.sin(angle), math.cos(angle))


def se2_pose(x, y, z, yaw):
    values = _array([x, y, z, yaw], (4,), 'xyzyaw')
    return pc.pose_from_wxyz(values[:3], [math.cos(values[3]/2), 0., 0., math.sin(values[3]/2)])


def wxyz_to_xyzw(quaternion):
    q = _array(quaternion, (4,), 'WXYZ quaternion')
    _require(abs(float(q@q)-1.) <= 1e-6, 'mobile_input', 'Quaternion must be unit length')
    return q[[1, 2, 3, 0]]


def xyzw_to_wxyz(quaternion):
    q = _array(quaternion, (4,), 'XYZW quaternion')
    _require(abs(float(q@q)-1.) <= 1e-6, 'mobile_input', 'Quaternion must be unit length')
    return q[[3, 0, 1, 2]]


def link_to_com_velocity(linear_link_world, angular_world, rotation_world_link, com_offset_link):
    """v_C = v_L + omega_W cross (R_WL c_L); same instantaneous sample."""
    rotation = _array(rotation_world_link, (3, 3), 'link rotation')
    check = np.eye(4); check[:3, :3] = rotation; _pose(check)
    return (_array(linear_link_world, (3,), 'link velocity')
        + np.cross(_array(angular_world, (3,), 'angular velocity'),
                   rotation @ _array(com_offset_link, (3,), 'local COM offset')))


def com_to_link_velocity(linear_com_world, angular_world, rotation_world_link, com_offset_link):
    correction = link_to_com_velocity(np.zeros(3), angular_world, rotation_world_link, com_offset_link)
    return _array(linear_com_world, (3,), 'COM velocity') - correction


def interval_velocity(before_pose, after_pose, dt=profile.DT):
    """Finite displacement / dt at the LINK origin; not instantaneous COM speed."""
    a, b = _pose(before_pose), _pose(after_pose)
    _require(type(dt) in (int, float) and math.isfinite(dt) and dt > 0,
             'mobile_clock', 'Positive finite dt required')
    relative = np.eye(4); relative[:3, :3] = b[:3, :3] @ a[:3, :3].T
    q = pc.pose_to_wxyz(relative)[1]
    sine = float(np.linalg.norm(q[1:]))
    angular = np.zeros(3) if sine < 1e-15 else q[1:] * (2*math.atan2(sine, q[0])/sine/dt)
    return (b[:3, 3]-a[:3, 3])/dt, angular


class MobileBasePlan:
    """One nominal route and one docking candidate, fixed before the claim.

    Target bytes are immutable; all array getters return independent copies.
    The supplied model must be the existing validated six-axis KinematicModel.
    """
    __slots__ = ('_target_bytes', '_target_sha256')

    def __init__(self, model):
        _require(type(model) is pc.KinematicModel, 'mobile_input', 'Use the original CR12 FK model')
        target = pc.scanner_from_ee(model.forward(np.radians(profile.GOAL_Q_DEG),
                                                se2_pose(*profile.END_POSE))['link_6'])
        object.__setattr__(self, '_target_bytes', np.asarray(target, dtype='<f8').tobytes())
        object.__setattr__(self, '_target_sha256', hashlib.sha256(self._target_bytes).hexdigest())

    def __setattr__(self, name, value):
        raise AttributeError('MobileBasePlan is immutable')

    @property
    def world_goal(self):
        return np.frombuffer(self._target_bytes, dtype='<f8').reshape(4, 4).copy()

    @property
    def world_goal_sha256(self):
        return self._target_sha256

    @property
    def plan_id(self):
        return profile.PROFILE_NAME + ':' + self._target_sha256

    def base_relative_goal(self, actual_root):
        return pc.inverse_pose(_pose(actual_root)) @ self.world_goal

    def sample(self, tick):
        tick = _tick(tick)
        u = min(tick / profile.NAVIGATION_TICKS, 1.)
        s = 10*u**3-15*u**4+6*u**5
        ds = (30*u**2-60*u**3+30*u**4)/6.
        dds = (60*u-180*u**2+120*u**3)/36.
        delta = np.asarray(profile.END_POSE)-np.asarray(profile.START_POSE)
        xyz_yaw = np.asarray(profile.START_POSE) + delta*s
        return dict(tick=tick, time_s=tick*profile.DT, root_pose=se2_pose(*xyz_yaw),
            link_linear_velocity_world=delta[:3]*ds, angular_velocity_world=np.array([0., 0., delta[3]*ds]),
            link_linear_acceleration_world=delta[:3]*dds,
            angular_acceleration_world=np.array([0., 0., delta[3]*dds]),
            path_progress_m=float(delta[0]*s), remaining_path_m=float(delta[0]*(1-s)))

    def validate_root_tracking(self, actual_root, reference_tick):
        actual = _pose(actual_root)
        expected = self.sample(reference_tick)['root_pose']
        position, angle = pc.pose_error(actual, expected)
        _require(position <= profile.BASE_POSITION_ERROR_M + 1e-12
            and angle <= profile.BASE_ORIENTATION_ERROR_RAD + 1e-12,
            'mobile_tracking', 'Actual base left the frozen swept envelope',
            position_error_m=position, orientation_error_rad=angle)
        return dict(position_error_m=position, orientation_error_rad=angle)

    def validate_tracking(self, actual_root, reference_tick, q):
        errors = self.validate_root_tracking(actual_root, reference_tick)
        q = _array(q, (6,), 'transport joint state')
        _require(np.all(np.abs(q-np.asarray(profile.TRANSPORT_Q)) <= profile.TRANSPORT_Q_ERROR_RAD + 1e-12),
            'mobile_transport', 'Transport q deviation exceeds the frozen enclosure')
        return dict(**errors, max_transport_q_error_rad=float(np.max(np.abs(q))))


class MechanismWindow:
    """Uses every actual boundary 0..120. Passing this is only root-tracking evidence."""
    def __init__(self, plan, *, use_actual_envelope=False):
        _require(type(use_actual_envelope) is bool, 'mobile_input', 'Explicit envelope selector must be bool')
        self.use_actual_envelope = use_actual_envelope
        self.plan = plan
        self._start = self._last = None
        self._last_tick = -1
        self.passed = False

    def observe(self, tick, actual_root, q):
        tick = _tick(tick)
        _require(not self.passed and tick == self._last_tick+1 and tick <= profile.MECHANISM_WINDOW_TICKS,
                 'mobile_clock', 'Mechanism window requires exactly ordered boundaries 0..120')
        actual = _pose(actual_root)
        errors = (self.plan.validate_root_tracking(actual, tick) if self.use_actual_envelope
                  else self.plan.validate_tracking(actual, tick, q))
        if self._start is None:
            self._start = actual.copy()
        self._last = actual.copy(); self._last_tick = tick
        result = dict(passed=False, tick=tick, **errors)
        if tick == profile.MECHANISM_WINDOW_TICKS:
            expected_translation, expected_angle = pc.pose_error(
                self.plan.sample(tick)['root_pose'], self.plan.sample(0)['root_pose'])
            translation, angle = pc.pose_error(actual, self._start)
            lower_translation = expected_translation - 2*profile.BASE_POSITION_ERROR_M
            lower_angle = expected_angle - 2*profile.BASE_ORIENTATION_ERROR_RAD
            _require(lower_translation > 4*profile.FLOAT_POSITION_RESOLUTION_M
                and lower_angle > 4*profile.FLOAT_ANGLE_RESOLUTION_RAD
                and translation >= lower_translation-1e-12 and angle >= lower_angle-1e-12,
                'mobile_mechanism', 'The first-second native motion is not distinguishable from zero')
            self.passed = True
            result.update(passed=True, observed_translation_m=translation, observed_angle_rad=angle,
                expected_translation_m=expected_translation, expected_angle_rad=expected_angle,
                required_translation_m=lower_translation, required_angle_rad=lower_angle)
        return result


class BaseHoldMonitor:
    """121 consecutive samples across 120 actual ticks, without root writes."""
    def __init__(self, plan, *, use_actual_envelope=False, clock_contract=None):
        _require(type(use_actual_envelope) is bool, 'mobile_input', 'Explicit envelope selector must be bool')
        if clock_contract is not None:
            from _cr12_native_time import NativeClockContract
            _require(type(clock_contract) is NativeClockContract, 'mobile_clock', 'Frozen native clock contract required')
        self.use_actual_envelope, self.clock_contract = use_actual_envelope, clock_contract
        self.plan = plan
        self._last_tick = None
        self._start_tick = None
        self.samples = 0
        self.reached = False

    def observe(self, tick, actual_root, q, linear_link_world, angular_world, *, native_clock=None):
        tick = _tick(tick)
        _require(not self.reached and (self._last_tick is None or tick == self._last_tick+1),
                 'mobile_clock', 'Hold samples must be consecutive and not repeated after success')
        if self.clock_contract is not None:
            self.clock_contract.evidence(native_clock, tick)
        if self.use_actual_envelope:
            self.plan.validate_root_tracking(actual_root, profile.NAVIGATION_TICKS)
        else:
            self.plan.validate_tracking(actual_root, profile.NAVIGATION_TICKS, q)
        speed = float(np.linalg.norm(_array(linear_link_world, (3,), 'hold link velocity')))
        omega = float(np.linalg.norm(_array(angular_world, (3,), 'hold angular velocity')))
        _require(speed <= profile.BASE_HOLD_LINEAR_SPEED_M_S and omega <= profile.BASE_HOLD_ANGULAR_SPEED_RAD_S,
                 'mobile_parking', 'Base is not stationary at the measured parking boundary')
        if self._start_tick is None:
            self._start_tick = tick
        self._last_tick = tick; self.samples += 1
        self.reached = self.samples == profile.BASE_HOLD_SAMPLES
        return dict(reached=self.reached, samples=self.samples,
                     stable_span_s=(tick-self._start_tick)*(self.clock_contract.native_dt
                         if self.clock_contract is not None else profile.DT),
                    linear_speed_m_s=speed, angular_speed_rad_s=omega)


def _corners(lower, upper):
    lower, upper = _array(lower, (3,), 'bbox minimum'), _array(upper, (3,), 'bbox maximum')
    _require(np.all(upper > lower), 'mobile_geometry', 'Bounds must have positive extent')
    return np.asarray(list(itertools.product(*zip(lower, upper))))


def swept_aabb_between_roots(local_points, before_root, after_root, *, extra_radius_m=0.):
    """Enclose linear translation plus shortest-arc root rotation for ALL interval times.

    Endpoint union alone is insufficient. This uses a midpoint rotation and the
    chord bound 2*r*sin(delta_angle/4), plus explicit uncertainty radius.
    """
    points = np.asarray(local_points, dtype=np.float64)
    _require(points.ndim == 2 and points.shape[1] == 3 and len(points)>0 and np.isfinite(points).all(),
             'mobile_geometry', 'Finite nonempty local points required')
    a, b = _pose(before_root), _pose(after_root)
    _require(type(extra_radius_m) in (int, float) and math.isfinite(extra_radius_m) and extra_radius_m >= 0,
             'mobile_geometry', 'Finite nonnegative interval radius required')
    relative = np.eye(4); relative[:3, :3] = b[:3, :3] @ a[:3, :3].T
    q = pc.pose_to_wxyz(relative)[1]; sine = float(np.linalg.norm(q[1:]))
    angle = 2*math.atan2(sine, q[0])
    half_rotation = np.eye(3) if sine < 1e-15 else pc.rotation_axis_angle(q[1:]/sine, angle*.5)
    rotated = points @ (half_rotation @ a[:3, :3]).T
    radius = float(np.max(np.linalg.norm(points, axis=1)))
    inflation = 2*radius*math.sin(abs(angle)*.25)+extra_radius_m
    lower = rotated.min(axis=0)+np.minimum(a[:3, 3], b[:3, 3])-inflation
    upper = rotated.max(axis=0)+np.maximum(a[:3, 3], b[:3, 3])+inflation
    return lower, upper, float(inflation)


def _overlap(a, b):
    return bool(np.all(a[1] >= b[0]) and np.all(b[1] >= a[0]))


class MobileSweptGuard:
    """Frozen q-neighbourhood plus root errors, contact offset and interval rotation.

    All ten shapes contribute to environment sweeps. Only agv-ground contact is
    exempt; same-body/adjacent-body self pairs use the original exemption rule.
    Root errors are common rigid motion and cancel for self distance. Self proof
    uses root-frame boxes plus isotropic q error and worst-rotated contact cube.
    """
    def __init__(self, model, colliders, obstacles=()):
        from _cr12_collision_refinement import _validate_colliders
        self.model = model
        self.plan = MobileBasePlan(model)
        self.colliders = _validate_colliders(colliders)
        self.points, self.joint_radii, self.root_radii = [], [], []
        poses = model.forward(np.zeros(6), np.eye(4))
        for item in self.colliders:
            corners = _corners(item['local_bbox_min'], item['local_bbox_max'])
            count = pc.BODY_NAMES.index(item['body'])
            local_radius = float(np.linalg.norm(corners, axis=1).max())
            levers = [sum(np.linalg.norm(v) for v in model.origins[j+1:count])+local_radius for j in range(count)]
            joint_radius = sum(2*math.sin(profile.TRANSPORT_Q_ERROR_RAD/2)*lever for lever in levers)
            transform = poses[item['body']]
            points = corners @ transform[:3, :3].T + transform[:3, 3]
            self.points.append(points); self.joint_radii.append(float(joint_radius))
            self.root_radii.append(float(np.linalg.norm(points, axis=1).max()+joint_radius))
        self.obstacles = []
        for obstacle in obstacles:
            _require(isinstance(obstacle, dict) and set(obstacle) == {'name', 'lower', 'upper'}
                and type(obstacle['name']) is str and bool(obstacle['name']),
                'mobile_geometry', 'Obstacle requires name/lower/upper')
            points = _corners(obstacle['lower'], obstacle['upper'])
            self.obstacles.append((obstacle['name'], (points.min(axis=0), points.max(axis=0))))
        self.self_evidence = self._check_self()

    def _check_self(self):
        minimum, checked, exempt = math.inf, 0, 0
        for i, j in itertools.combinations(range(len(self.points)), 2):
            if abs(pc.BODY_NAMES.index(self.colliders[i]['body'])-pc.BODY_NAMES.index(self.colliders[j]['body'])) <= 1:
                exempt += 1; continue
            checked += 1
            # q=0 body axes coincide. Root rigid rotation preserves separation;
            # a world contact cube has support <=sqrt(3)*offset in any root axis.
            a, b = self.points[i], self.points[j]
            # Factor out their common ancestor, including all upstream joint
            # rotations. Treating shared q errors as independent shape motion
            # would invent relative deformation and spuriously reject link4/6.
            left_count = pc.BODY_NAMES.index(self.colliders[i]['body'])
            right_count = pc.BODY_NAMES.index(self.colliders[j]['body'])
            far_index = j if right_count > left_count else i
            near_count, far_count = sorted((left_count, right_count))
            far = self.colliders[far_index]
            local_radius = float(np.linalg.norm(_corners(far['local_bbox_min'], far['local_bbox_max']),axis=1).max())
            relative_radius = sum(2*math.sin(profile.TRANSPORT_Q_ERROR_RAD/2)
                * (sum(np.linalg.norm(v) for v in self.model.origins[k+1:far_count])+local_radius)
                for k in range(near_count, far_count))
            inflation = relative_radius+2*math.sqrt(3)*profile.CONTACT_OFFSET_M
            gap = float(np.max(np.maximum(b.min(axis=0)-a.max(axis=0), a.min(axis=0)-b.max(axis=0)))-inflation)
            minimum = min(minimum, gap)
            _require(gap > 1e-6, 'mobile_geometry', 'Transport neighbourhood lacks forbidden self separation',
                     left=self.colliders[i]['path'], right=self.colliders[j]['path'], gap_m=gap)
        return dict(forbidden_pairs=checked, exempt_pairs=exempt, minimum_separation_m=minimum)

    def check_interval(self, next_tick, actual_root=None, actual_q=None):
        next_tick = _tick(next_tick)
        _require(1 <= next_tick <= profile.NAVIGATION_TICKS, 'mobile_clock', 'Navigation interval index must be 1..720')
        if actual_root is not None or actual_q is not None:
            _require(actual_root is not None and actual_q is not None, 'mobile_input', 'Supply both actual base and joints')
            self.plan.validate_tracking(actual_root, next_tick-1, actual_q)
        before = self.plan.sample(next_tick-1)['root_pose']; after = self.plan.sample(next_tick)['root_pose']
        boxes, minimum_ground, maximum_inflation = [], math.inf, 0.
        for index, (item, points) in enumerate(zip(self.colliders, self.points)):
            uncertainty = (profile.CONTACT_OFFSET_M+profile.BASE_POSITION_ERROR_M+self.joint_radii[index]
                + 2*self.root_radii[index]*math.sin(profile.BASE_ORIENTATION_ERROR_RAD/2))
            lower, upper, inflation = swept_aabb_between_roots(points, before, after, extra_radius_m=uncertainty)
            boxes.append((lower, upper)); maximum_inflation=max(maximum_inflation, inflation)
            if item['body'] != 'agv':
                minimum_ground=min(minimum_ground, float(lower[2]))
                _require(lower[2] >= -1e-6, 'mobile_geometry', 'Expanded arm sweep crosses ground', path=item['path'])
            for name, obstacle in self.obstacles:
                _require(not _overlap((lower, upper), obstacle), 'mobile_geometry', 'Expanded sweep intersects obstacle',
                         obstacle=name, path=item['path'], interval=next_tick)
        return dict(interval=next_tick, lower=np.min([b[0] for b in boxes], axis=0).tolist(),
            upper=np.max([b[1] for b in boxes], axis=0).tolist(), minimum_arm_ground_m=minimum_ground,
            maximum_inflation_m=maximum_inflation, obstacle_shape_checks=len(self.obstacles)*len(boxes),
            agv_ground_exempt_shapes=sum(c['body']=='agv' for c in self.colliders))


def run_mobile_preflight(derived_urdf=None):
    """Finite CPU qualification of this sole route, not a native-motion pass."""
    from _cr12_collision_refinement import load_accepted_inputs
    path = Path(DEFAULT_URDF if derived_urdf is None else derived_urdf).resolve(strict=True)
    _require(path == DEFAULT_URDF.resolve(), 'mobile_input', 'Only the accepted fixed_lift0_v1 URDF is allowed')
    geometry = load_accepted_inputs(path)
    model = pc.KinematicModel.from_derived_urdf(path)
    plan = MobileBasePlan(model)
    guard = MobileSweptGuard(model, geometry['colliders'])
    intervals = [guard.check_interval(tick) for tick in range(1, profile.NAVIGATION_TICKS+1)]
    # Preserve the exact existing world-AABB gate in addition to the new
    # conservative transport enclosure. No existing guard is replaced here.
    from _cr12_runtime_support import _check_geometry
    for tick in range(profile.NAVIGATION_TICKS+1):
        _check_geometry(geometry['colliders'], model.forward(np.zeros(6), plan.sample(tick)['root_pose']),
                        profile.CONTACT_OFFSET_M)
    arm_evidence = _nominal_post_parking_arm(model, geometry['colliders'], plan)
    window = MechanismWindow(plan)
    for tick in range(profile.MECHANISM_WINDOW_TICKS+1):
        mechanism = window.observe(tick, plan.sample(tick)['root_pose'], np.zeros(6))
    max_v=1.875*.3/6.; max_a=10*math.sqrt(3)/3*.3/36.
    max_w=1.875*(math.pi/12)/6.; max_alpha=10*math.sqrt(3)/3*(math.pi/12)/36.
    _require(max_v <= profile.LINEAR_SPEED_LIMIT and max_a <= profile.LINEAR_ACCELERATION_LIMIT
        and max_w <= profile.YAW_SPEED_LIMIT and max_alpha <= profile.YAW_ACCELERATION_LIMIT,
        'mobile_preflight', 'Analytic trajectory extrema exceed frozen engineering limits')
    return dict(status=profile.PREFLIGHT_PASS, passed=True, profile=profile.profile_manifest(),
        source=dict(derived_urdf=str(path), derived_sha256=hashlib.sha256(path.read_bytes()).hexdigest()),
        target_world_matrix=plan.world_goal.tolist(), target_world_sha256=plan.world_goal_sha256,
        target_digest_encoding='row-major little-endian float64 matrix bytes', plan_id=plan.plan_id,
        docking_candidates=1, interval_count=len(intervals), collision_shapes=len(guard.colliders),
        original_navigation_AABB_checks=profile.NAVIGATION_TICKS+1,
        nominal_post_parking_arm=arm_evidence,
        minimum_arm_ground_m=min(x['minimum_arm_ground_m'] for x in intervals),
        maximum_interval_inflation_m=max(x['maximum_inflation_m'] for x in intervals),
        environment_swept_lower=np.min([x['lower'] for x in intervals],axis=0).tolist(),
        environment_swept_upper=np.max([x['upper'] for x in intervals],axis=0).tolist(),
        per_shape_q_displacement_bound_m=guard.joint_radii, self_enclosure=guard.self_evidence,
        agv_ground_exempt_shapes=intervals[0]['agv_ground_exempt_shapes'], ground_clearance_claim_for_agv=False,
        environment_obstacles=[], environment_scope='free scene and ground only; aircraft not loaded',
        mechanism_reference_window=mechanism,
        analytic_extrema=dict(linear_speed_m_s=max_v,linear_acceleration_m_s2=max_a,
            yaw_speed_rad_s=max_w,yaw_acceleration_rad_s2=max_alpha),
        admission_reserve_ticks=profile.ADMISSION_RESERVE_TICKS,
        physics_runtime_performed=False, native_motion_established=False,
        limitations=['swept local OBJ AABBs, not exact cooked meshes or CCD',
            'reference and error-envelope proof requires runtime rejection of any envelope departure',
            'self/ground proof is transport q-neighbourhood only; original arm guards still required after parking'])


def _nominal_post_parking_arm(model, colliders, plan):
    """One original-math ideal-actuator segment, NOT a native/PD prediction."""
    from _cr12_policy_path_preflight import _nominal_dls, _shape_math, _continuous_nominal_geometry
    from _cr12_pose_continuation import FrozenPoseSegment
    from _cr12_runtime_support import _check_geometry
    root = plan.sample(profile.NAVIGATION_TICKS)['root_pose']
    q, dq = np.zeros(6), np.zeros(6)
    integrator = pc.CommandIntegrator(q)
    segment = FrozenPoseSegment(pc.scanner_from_ee(model.forward(q, root)['link_6']), plan.world_goal)
    monitor = pc.PoseMonitor()
    corners, levers = _shape_math(model, colliders)
    minimum_ground = minimum_self = math.inf
    checks = 0
    for tick in range(1, pc.MAX_STEPS+1):
        reference = segment.reference(tick*profile.DT)
        proposal = integrator.propose(q, dq, _nominal_dls(model, q, root, reference))
        for _, poses in model.sanity_samples(q, proposal.q, root):
            _check_geometry(colliders, poses, profile.CONTACT_OFFSET_M); checks += 1
        ground, gap = _continuous_nominal_geometry(model, colliders, corners, levers, root, q, proposal.q)
        minimum_ground, minimum_self = min(minimum_ground, ground), min(minimum_self, gap)
        integrator.commit(proposal, proposal.q, proposal.dq)
        q, dq = proposal.q.astype(np.float64), proposal.dq.astype(np.float64)
        integrator.check_actual(q, dq)
        poses = model.forward(q, root)
        _check_geometry(colliders, poses, profile.CONTACT_OFFSET_M); checks += 1
        result = monitor.observe(tick, tick*profile.DT, pc.scanner_from_ee(poses['link_6']),
                                 reference, plan.world_goal, dq)
        if monitor.reached:
            break
    _require(monitor.reached, 'mobile_preflight', 'Sole docking candidate fails original nominal arm arrival')
    return dict(ideal_actuator_only=True, ticks_to_arrival=tick, original_AABB_checks=checks,
        stable_samples=monitor.stable_count, position_error_m=result['position_error_m'],
        orientation_error_rad=result['orientation_error_rad'],
        minimum_arm_ground_bound_m=minimum_ground, minimum_forbidden_self_bound_m=minimum_self,
        final_q_rad=q.tolist(), trust_anchor_q_rad=integrator.initial_q.tolist(),
        physics_executed=False, camera_executed=False)

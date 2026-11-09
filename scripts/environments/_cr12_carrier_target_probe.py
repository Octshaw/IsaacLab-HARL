"""Bounded, simulator-free protocol for the explicit USD carrier target probe.

The injected runtime owns the sole physics clock, native getters and one USD
transform-op setter. This module never imports Kit, torch, USD or a simulator.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

PROFILE_NAME = "cr12_carrier_target_usd_xform_probe_v1"
PASS = "CR12_SINGLE_CARRIER_USD_TARGET_CAPABILITY_PASS"
DT = 1.0 / 120.0
POSITION_TOL_M = 1e-6
ROTATION_TOL_RAD = 1e-6
MAX_INIT_TICKS = 4
MAX_PROBE_TICKS = 12
MAX_TOTAL_TICKS = 16
MAX_TARGET_CALLS = 4
HOLD_TICKS = 2
TARGETS = ((0.0001, math.radians(0.01)), (0.0003, math.radians(0.03)),
           (0.0002, math.radians(0.02)))
NATIVE_SOURCE = "native_rigid_body_view"
SETTER_API = "UsdGeom.XformOp.Set"


def target_pose(index):
    x, yaw = TARGETS[index]
    return [x, 0.0, 0.053, 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)]


def target_matrix(index):
    """USD/Gf row-vector convention, translation in the last row."""
    x, yaw = TARGETS[index]
    c, s = math.cos(yaw), math.sin(yaw)
    return [[c, s, 0.0, 0.0], [-s, c, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0],
            [x, 0.0, 0.053, 1.0]]


def profile_manifest():
    return dict(schema="cr12_carrier_target_probe_v1", name=PROFILE_NAME,
        setter_api=SETTER_API, op_type="transform", time_code="default",
        nominal_dt_s=DT, actual_dt_source="physics callback step_size; not fitted",
        targets=[dict(index=i, x_m=x, yaw_rad=yaw, pose_xyzw=target_pose(i),
                      matrix4x4=target_matrix(i)) for i, (x, yaw) in enumerate(TARGETS)],
        position_tolerance_m=POSITION_TOL_M, rotation_tolerance_rad=ROTATION_TOL_RAD,
        tolerance_source="1e-6 allowance exceeds float32 resolution at z=.053 and unit quaternion; minimum target separation 1e-4 m",
        raw_twist_match_tolerance="2 * pose_tolerance / actual_callback_dt",
        max_initialization_ticks=MAX_INIT_TICKS, max_probe_ticks=MAX_PROBE_TICKS,
        max_total_ticks=MAX_TOTAL_TICKS, max_target_calls=MAX_TARGET_CALLS,
        planned_target_steps=3, planned_hold_steps=HOLD_TICKS,
        cr12="NOT_APPLICABLE", mount="NOT_APPLICABLE", camera="NOT_APPLICABLE",
        claim=0, learning="NOT_APPLICABLE", mounted_motion="NOT_RUN")


class ProbeError(RuntimeError):
    def __init__(self, category, message, **details):
        super().__init__(message)
        self.category, self.details = category, details


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _vector(value, count):
    if not isinstance(value, (list, tuple)) or len(value) != count or not all(_number(x) for x in value):
        raise ProbeError("INVALID_EVIDENCE", "Expected finite numeric vector", count=count)
    return [float(x) for x in value]


def _norm(a):
    return math.sqrt(sum(x*x for x in a))


def _quat(q):
    q = _vector(q, 4)
    n = _norm(q)
    if abs(n-1.0) > 1e-5:
        raise ProbeError("INVALID_EVIDENCE", "Native quaternion is not unit", norm=n)
    return [x/n for x in q]


def _mul(a, b):
    x, y, z, w = a
    X, Y, Z, W = b
    return [w*X+x*W+y*Z-z*Y, w*Y-x*Z+y*W+z*X,
            w*Z+x*Y-y*X+z*W, w*W-x*X-y*Y-z*Z]


def _rotation_vector(first, second):
    a, b = _quat(first), _quat(second)
    q = _mul(b, [-a[0], -a[1], -a[2], a[3]])
    if q[3] < 0:
        q = [-x for x in q]
    n = _norm(q[:3])
    if n < 1e-18:
        return [0.0]*3
    angle = 2.0*math.atan2(n, q[3])
    return [x*angle/n for x in q[:3]]


def pose_error(actual, reference):
    a, b = _vector(actual, 7), _vector(reference, 7)
    return dict(position_m=_norm([a[i]-b[i] for i in range(3)]),
                rotation_rad=_norm(_rotation_vector(a[3:], b[3:])))


def _pose_matches(actual, reference):
    e = pose_error(actual, reference)
    return e['position_m'] <= POSITION_TOL_M and e['rotation_rad'] <= ROTATION_TOL_RAD


def interval_twist(first, second, actual_dt):
    if not _number(actual_dt) or actual_dt <= 0:
        raise ProbeError("CLOCK_INVALID", "FD requires positive actual callback interval")
    a, b = _vector(first, 7), _vector(second, 7)
    return [(b[i]-a[i])/actual_dt for i in range(3)] + [
        x/actual_dt for x in _rotation_vector(a[3:], b[3:])]


def _clock(value):
    v = copy.deepcopy(value)
    if not isinstance(v, dict) or any(type(v.get(k)) is not int or v[k] < 0 for k in ('step', 'callback_count')):
        raise ProbeError("CLOCK_INVALID", "Clock needs nonnegative integer step and callback_count")
    if not _number(v.get('time_s')) or v['time_s'] < 0:
        raise ProbeError("CLOCK_INVALID", "Clock time is not finite/nonnegative")
    h = v.get('last_callback_dt_s')
    if h is not None and (not _number(h) or h <= 0):
        raise ProbeError("CLOCK_INVALID", "Invalid callback step_size")
    return dict(step=v['step'], time_s=float(v['time_s']), callback_count=v['callback_count'],
                last_callback_dt_s=None if h is None else float(h))


def _same_clock(a, b):
    return a == b


def _default_serialize(buffer):
    return dict(matrix4x4=copy.deepcopy(buffer), metadata=dict(api=SETTER_API,
        dtype="float64", device="cpu", shape=[4, 4], op_type="transform", time_code="default"))


class CarrierTargetProbe:
    """One-shot protocol; ports must not run hidden physics or return USD echoes.

    clock_reader() -> {step,time_s,callback_count,last_callback_dt_s}
    actual_reader() -> {clock,pose_xyzw,raw_twist_w,source,view_path,metadata}
    target_factory(matrix_rows) -> the actual object passed to target_setter
    target_serializer(buffer) -> {matrix4x4,metadata}; no native getter
    evidence_sink(row) -> synchronously persist a detached JSON-compatible row
    step_once() -> exactly one simulation step, completed before returning
    """
    def __init__(self, *, actual_reader, target_setter, step_once, clock_reader,
                 evidence_sink, target_factory=copy.deepcopy,
                 target_serializer=_default_serialize, after_target_return=lambda: None):
        self.actual_reader, self.target_setter = actual_reader, target_setter
        self.step_once, self.clock_reader, self.evidence_sink = step_once, clock_reader, evidence_sink
        self.target_factory, self.target_serializer = target_factory, target_serializer
        self.after_target_return = after_target_return
        self.started = False
        self.rows = []
        self.target_attempts = self.target_returns = self.step_attempts = self.physics_ticks = 0
        self.call_accepted_count = 0
        self.secondary_errors = []
        self.pose_matches = self.consumption_observations = self.hold_observations = 0
        self.initial_clock = self.last_clock = self.last_actual = None
        self.identity = None
        self.status = "NOT_RUN"
        self.failure = None
        self.stage = "NOT_RUN"

    def _emit(self, event, **fields):
        row = copy.deepcopy(dict(sequence=len(self.rows), event=event, **fields))
        json.dumps(row, allow_nan=False)
        self.evidence_sink(copy.deepcopy(row))
        self.rows.append(row)

    def _now(self):
        v = _clock(self.clock_reader())
        self.last_clock = v
        if self.initial_clock is not None:
            self.physics_ticks = v['step']-self.initial_clock['step']
        if v['step'] > MAX_TOTAL_TICKS or v['callback_count'] > MAX_TOTAL_TICKS:
            raise ProbeError("PHYSICS_BUDGET", "Observed total controlled physics exceeded16", clock=v)
        return v

    def _read(self, phase):
        before = self._now()
        self.stage = phase
        sample = copy.deepcopy(self.actual_reader())
        # Save each successfully returned raw packet before its numerical guards.
        self._emit("actual_read", phase=phase, actual=sample)
        after = self._now()
        if not isinstance(sample, dict) or sample.get('source') != NATIVE_SOURCE:
            raise ProbeError("ACTUAL_SOURCE", "Actual must be an independent native rigid-body view", phase=phase)
        if not _same_clock(before, after) or not _same_clock(_clock(sample.get('clock')), before):
            raise ProbeError("CLOCK_INVALID", "Getter advanced/crossed physics or returned stale clock", phase=phase)
        identity = (sample.get('view_path'), copy.deepcopy(sample.get('metadata')))
        if not isinstance(identity[0], str) or not identity[0].startswith('/World/') or not isinstance(identity[1], dict):
            raise ProbeError("ACTUAL_SOURCE", "Native path/getter metadata is absent")
        metadata = identity[1]
        if metadata.get('pose_api') != 'RigidBodyView.get_transforms' or metadata.get('twist_api') != 'RigidBodyView.get_velocities':
            raise ProbeError("ACTUAL_SOURCE", "Pose or twist is not from the independent native getter")
        if self.identity is None:
            self.identity = identity
        elif identity != self.identity:
            raise ProbeError("ACTUAL_SOURCE", "Native view identity/metadata changed")
        _vector(sample.get('pose_xyzw'), 7)
        _quat(sample['pose_xyzw'][3:])
        _vector(sample.get('raw_twist_w'), 6)
        self.last_actual = copy.deepcopy(sample)
        return sample

    def _step(self, phase):
        before = self._now()
        if self.step_attempts >= MAX_PROBE_TICKS or before['step'] >= MAX_TOTAL_TICKS or before['callback_count'] >= MAX_TOTAL_TICKS:
            raise ProbeError("PHYSICS_BUDGET", "Probe step budget exhausted before dispatch")
        self.stage = phase
        self._emit("physics_before", phase=phase, clock=before)
        if not _same_clock(before, self._now()):
            raise ProbeError("CLOCK_INVALID", "Physics journal advanced the clock before dispatch")
        self.step_attempts += 1
        try:
            self.step_once()
        except Exception:
            # Read only the clock after a dispatcher failure, never another getter.
            try:
                after = self._now()
                self._emit("physics_exception_clock", phase=phase, before=before, after=after,
                           probe_physics_ticks=self.physics_ticks)
            except Exception as secondary:
                self.secondary_errors.append(dict(stage="physics_exception_clock", error=repr(secondary)))
            raise
        after = self._now()
        self._emit("physics_return", phase=phase, before=before, after=after,
                   probe_physics_ticks=self.physics_ticks)
        h = after['last_callback_dt_s']
        if (after['step']-before['step'] != 1 or after['callback_count']-before['callback_count'] != 1
                or h is None or abs((after['time_s']-before['time_s'])-h) > 1e-12
                or abs(h-DT) > 1e-8):
            raise ProbeError("CLOCK_INVALID", "Dispatch did not produce one actual nominal-dt callback", before=before, after=after)
        return h

    def _target(self, index):
        reference = target_pose(index)
        pre = self._read("target_pre")
        if _pose_matches(pre['pose_xyzw'], reference):
            raise ProbeError("TARGET_UNIDENTIFIABLE", "Target matches pre-state within resolution", index=index)
        buffer = self.target_factory(target_matrix(index))
        packet = copy.deepcopy(self.target_serializer(buffer))
        matrix = packet.get('matrix4x4') if isinstance(packet, dict) else None
        if not isinstance(matrix, list) or len(matrix) != 4:
            raise ProbeError("INPUT_INVALID", "Serialized actual setter buffer is not4x4")
        for row in matrix:
            _vector(row, 4)
        metadata = packet.get('metadata')
        if (matrix != target_matrix(index) or not isinstance(metadata, dict)
                or any(metadata.get(k) != v for k, v in dict(api=SETTER_API, dtype='float64', device='cpu',
                        shape=[4,4], op_type='transform', time_code='default').items())):
            raise ProbeError("INPUT_INVALID", "Actual setter buffer/metadata differ from frozen USD target")
        packet['sha256'] = hashlib.sha256(json.dumps(matrix, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        if self.target_attempts >= MAX_TARGET_CALLS:
            raise ProbeError("TARGET_BUDGET", "Target budget exhausted before call")
        self.stage = "target_submit"
        if not _same_clock(_clock(pre['clock']), self._now()):
            raise ProbeError("CLOCK_INVALID", "Input preparation advanced physics after pre actual")
        # Failure here prevents the API call; packet and pre actual cannot alias buffer.
        self._emit("target_before", target_index=index, input=packet, reference_pose_xyzw=reference,
                   pre_actual=pre, clock=self._now())
        before = self._now()
        if not _same_clock(_clock(pre['clock']), before):
            raise ProbeError("CLOCK_INVALID", "Input journal advanced physics before setter")
        self.target_attempts += 1
        try:
            returned = self.target_setter(buffer)
        except Exception as exc:
            try:
                self._emit("target_exception", target_index=index, exception_type=type(exc).__name__,
                           message=str(exc), backend_support="UNKNOWN_WITHOUT_SAME_RUN_NATIVE_LOG",
                           clock=self._now())
            except Exception as secondary:
                self.secondary_errors.append(dict(stage="target_exception_recording", error=repr(secondary)))
            raise
        self.target_returns += 1
        self.call_accepted_count += int(returned is not False)
        self._emit("target_return", target_index=index, returned=returned if type(returned) in (bool, int, float, str, type(None)) else repr(returned), clock=self._now())
        self.after_target_return()
        if returned is False:
            raise ProbeError("CALL_REJECTED", "USD setter explicitly returnedFalse", target_index=index)
        if not _same_clock(before, self._now()):
            raise ProbeError("CLOCK_INVALID", "Setter advanced physics")
        immediate = self._read("target_immediate")
        if not _pose_matches(immediate['pose_xyzw'], pre['pose_xyzw']):
            raise ProbeError("IMMEDIATE_RELOCATION", "Actual changed before the designated physics step", target_index=index)
        h = self._step("target_physics")
        post = self._read("target_post")
        error = pose_error(post['pose_xyzw'], reference)
        if not _pose_matches(post['pose_xyzw'], reference):
            raise ProbeError("POST_STEP_TARGET_MISMATCH", "Independent post-physics pose did not match target", target_index=index, error=error)
        if _pose_matches(post['pose_xyzw'], pre['pose_xyzw']):
            raise ProbeError("NO_ACTUAL_MOTION", "Post pose is indistinguishable from pre pose", target_index=index)
        self.pose_matches += 1
        fd = interval_twist(pre['pose_xyzw'], post['pose_xyzw'], h)
        tolerances = dict(linear_m_s=2*POSITION_TOL_M/h, angular_rad_s=2*ROTATION_TOL_RAD/h)
        matches = {}
        for name, sample in (('immediate', immediate), ('post', post)):
            raw = sample['raw_twist_w']
            linear = _norm([raw[i]-fd[i] for i in range(3)])
            angular = _norm([raw[i]-fd[i] for i in range(3,6)])
            matches[name] = dict(linear_error_m_s=linear, angular_error_rad_s=angular,
                matched=linear <= tolerances['linear_m_s'] and angular <= tolerances['angular_rad_s'],
                source_clock=sample['clock'])
        consumed = any(v['matched'] for v in matches.values())
        self._emit("target_assessment", target_index=index, pose_error=error,
                   post_step_pose_matched=True, actual_dt_s=h, fd_twist_w=fd,
                   native_twist_matches=matches, tolerances=tolerances,
                   target_consumption_observed=consumed)
        if not consumed:
            raise ProbeError("CONSUMPTION_NOT_ESTABLISHED", "Post-step pose matched but no independent native motion-phase twist supports consumption", target_index=index)
        self.consumption_observations += 1

    def _hold(self):
        pre = self._read("hold_pre")
        reference = target_pose(len(TARGETS)-1)
        calls = self.target_attempts
        h = self._step("hold_physics")
        post = self._read("hold_post")
        fd = interval_twist(pre['pose_xyzw'], post['pose_xyzw'], h)
        velocity_ok = (_norm(post['raw_twist_w'][:3]) <= 2*POSITION_TOL_M/h and
                       _norm(post['raw_twist_w'][3:]) <= 2*ROTATION_TOL_RAD/h)
        stable = (_pose_matches(post['pose_xyzw'], reference) and
                  _pose_matches(post['pose_xyzw'], pre['pose_xyzw']) and velocity_ok)
        self._emit("hold_assessment", new_clock=post['clock'], no_target_call=self.target_attempts == calls,
                   stable=stable, fd_twist_w=fd, raw_twist_w=post['raw_twist_w'])
        if not stable or self.target_attempts != calls:
            raise ProbeError("NO_SUBMISSION_HOLD_NOT_ESTABLISHED", "New post-physics hold observation was not stable")
        self.hold_observations += 1

    def run(self):
        if self.started:
            raise ProbeError("REENTRY", "Probe may be run only once")
        self.started = True
        self.status = "RUNNING"
        try:
            self.initial_clock = self._now()
            if (self.initial_clock['step'] > MAX_INIT_TICKS or
                    self.initial_clock['callback_count'] > MAX_INIT_TICKS or
                    self.initial_clock['step'] != self.initial_clock['callback_count']):
                raise ProbeError("INITIALIZATION_BUDGET", "Initialization clocks exceed/miscount the four-tick cap")
            self._emit("probe_begin", profile=profile_manifest(), clock=self.initial_clock)
            initial = self._read("initial")
            if not _pose_matches(initial['pose_xyzw'], [0.,0.,.053,0.,0.,0.,1.]):
                raise ProbeError("INITIAL_POSE", "Carrier initial native pose differs from frozen B0")
            for index in range(len(TARGETS)):
                self._target(index)
            for _ in range(HOLD_TICKS):
                self._hold()
            self.status = PASS
        except Exception as exc:
            category = getattr(exc, 'category', 'API_EXCEPTION_UNCLASSIFIED')
            self.status = "POST_STEP_POSE_MATCHED" if category == 'CONSUMPTION_NOT_ESTABLISHED' else "STOPPED"
            self.failure = dict(category=category, stage=self.stage, exception_type=type(exc).__name__,
                message=str(exc), details=copy.deepcopy(getattr(exc, 'details', {})),
                backend_support="UNKNOWN_WITHOUT_SAME_RUN_NATIVE_LOG")
            # Optional recording failure cannot replace the original error.
            try:
                self._emit("probe_stopped", failure=self.failure, last_clock=self.last_clock)
            except Exception as secondary:
                self.failure['secondary_recording_error'] = repr(secondary)
        return self.summary()

    def summary(self):
        return copy.deepcopy(dict(status=self.status, profile=PROFILE_NAME,
            target_call_attempts=self.target_attempts, target_call_returns=self.target_returns,
            target_call_accepted_count=self.call_accepted_count,
            call_acceptance_source="API return only; not backend target acceptance",
            target_acceptance_confirmed=self.consumption_observations == len(TARGETS),
            all_targets_consumption_confirmed=self.consumption_observations == len(TARGETS),
            post_step_pose_matches=self.pose_matches,
            target_consumption_observations=self.consumption_observations,
            no_submission_hold_observations=self.hold_observations,
            initialization_physics_ticks=None if self.initial_clock is None else self.initial_clock['step'],
            probe_step_attempts=self.step_attempts, probe_physics_ticks=self.physics_ticks,
            total_controlled_physics_ticks=None if self.last_clock is None else self.last_clock['step'],
            initial_clock=self.initial_clock, last_clock=self.last_clock,
            last_complete_actual=self.last_actual, failure=self.failure, saved_event_count=len(self.rows),
            secondary_errors=self.secondary_errors,
            layers=dict(D_target_call_accepted=self.call_accepted_count > 0,
                E_target_consumption_observed=self.consumption_observations > 0,
                F_repeated_target_and_no_submission_hold_observed=self.status == PASS,
                G_cr12_mounted_motion="NOT_RUN"),
            cr12_guards="NOT_APPLICABLE", claim=0, camera="NOT_APPLICABLE", learning="NOT_APPLICABLE"))

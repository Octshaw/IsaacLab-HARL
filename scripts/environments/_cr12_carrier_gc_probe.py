"""Five-step GC carrier pose protocol; no simulator or tensor imports.

Ports supply the actual CPU tensors and independent native observations.  This
module separates requested/submitted/actual poses and raw/FD/reference twists.
Velocity phase is deliberately not qualified by this pose-only experiment.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import struct

from _cr12_carrier_target_probe import (
    ProbeError, _clock, _number, _quat, _vector, interval_twist, pose_error,
    target_pose,
)
from _cr12_native_time import NATIVE_DT, NOMINAL_DT as DT, TIME_RESIDUAL_S

PROFILE_NAME = "cr12_carrier_gpu_dynamics_cpu_tensor_probe_v1"
PASS = "GC_TARGET_POSE_PROTOCOL_PASS"
VELOCITY_STATUS = "VELOCITY_PHASE_NOT_ESTABLISHED"
POSITION_TOL_M = ROTATION_TOL_RAD = 1e-6
MAX_INIT_TICKS, MAX_PROBE_TICKS, MAX_TOTAL_TICKS = 4, 5, 9
MAX_TARGET_CALLS, HOLD_TICKS = 3, 2
BODY_PATH = "/World/Carrier"
SETTER_API = "RigidBodyView.set_kinematic_targets"
NATIVE_SOURCE = "native_rigid_body_view"


def float32(value):
    return struct.unpack("f", struct.pack("f", value))[0]


def submitted_pose(index):
    return [float32(v) for v in target_pose(index)]


def profile_manifest():
    return dict(schema="cr12_carrier_gc_probe_v1", name=PROFILE_NAME,
        setter_api=SETTER_API, body_path=BODY_PATH, frame="world",
        nominal_dt_s=DT, expected_callback_dt_s=NATIVE_DT,
        actual_dt_source="physics callback step_size; fixed float32 expectation; not fitted",
        clock_tolerance_s=TIME_RESIDUAL_S,
        targets=[dict(index=i, requested_pose_xyzw=target_pose(i),
                      submitted_pose_xyzw=submitted_pose(i)) for i in range(3)],
        target_dtype="torch.float32", target_device="cpu", target_shape=[1, 7],
        index_dtype="torch.int32", logical_index_dtype="uint32", indices=[0],
        position_tolerance_m=POSITION_TOL_M, rotation_tolerance_rad=ROTATION_TOL_RAD,
        comparison_reference="actual submitted float32 target; requested float64 also recorded",
        velocity_phase_status=VELOCITY_STATUS, velocity_numerical_gate="NONE",
        velocity_reference_point="COM/world; COM=(0,0,0), coincident with link origin",
        max_initialization_ticks=MAX_INIT_TICKS, max_probe_ticks=MAX_PROBE_TICKS,
        max_total_ticks=MAX_TOTAL_TICKS, max_target_calls=MAX_TARGET_CALLS,
        planned_target_steps=3, planned_hold_steps=HOLD_TICKS, max_resets=1,
        cr12="NOT_RUN", mount="NOT_RUN", camera="NOT_APPLICABLE", claim=0,
        learning="NOT_RUN", mounted_motion="NOT_RUN")


def _matches(a, b):
    error = pose_error(a, b)
    return error['position_m'] <= POSITION_TOL_M and error['rotation_rad'] <= ROTATION_TOL_RAD


def _descriptor(value, dtype, shape):
    return (isinstance(value, dict) and value.get('dtype') == dtype
            and value.get('device') == 'cpu' and value.get('shape') == shape
            and value.get('contiguous') is True)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                      allow_nan=False).encode()).hexdigest()


def _json_raw(value):
    """Preserve nonfinite input as an explicit marker, never as a numeric actual."""
    if isinstance(value, float) and not math.isfinite(value):
        return {'nonfinite': repr(value)}
    if isinstance(value, dict):
        return {k: _json_raw(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_raw(v) for v in value]
    return copy.deepcopy(value)


class CarrierGCProbe:
    """Run once, with exactly three target steps then two target-free steps.

    target_factory(requested_pose_xyzw) -> (actual_target_tensor, actual_index_tensor)
    target_serializer(pair) -> {target:[[...]], indices:[0], metadata:{...}}
    target_setter(pair) -> native API return (normally None)
    actual_reader() -> {clock,pose_xyzw,raw_twist_w,source,view_path,metadata}
    after_target_return() checks the same-call native error latch before physics.
    evidence_sink(row) durably persists a detached JSON object before returning.
    If a getter raises after partial reads, the port must persist those raw fields;
    an exception.partial_actual dictionary is additionally retained here if given.
    """
    def __init__(self, *, actual_reader, target_setter, step_once, clock_reader,
                 evidence_sink, target_factory, target_serializer,
                 after_target_return=lambda: None):
        self.actual_reader, self.target_setter = actual_reader, target_setter
        self.step_once, self.clock_reader, self.evidence_sink = step_once, clock_reader, evidence_sink
        self.target_factory, self.target_serializer = target_factory, target_serializer
        self.after_target_return = after_target_return
        self.started = False
        self.rows, self.secondary_errors = [], []
        self.target_attempts = self.target_returns = self.call_accepted_count = 0
        self.step_attempts = self.physics_ticks = self.pose_matches = 0
        self.pose_responses = self.hold_observations = 0
        self.initial_clock = self.last_clock = self.last_actual = self.last_raw_actual = None
        self.confirmed_actual = self.identity = None
        self.status = self.stage = "NOT_RUN"
        self.failure = None

    def _emit(self, event, **fields):
        row = _json_raw(dict(sequence=len(self.rows), event=event, **fields))
        json.dumps(row, allow_nan=False)
        self.evidence_sink(copy.deepcopy(row))
        self.rows.append(row)

    def _now(self):
        clock = _clock(self.clock_reader())
        self.last_clock = clock
        if self.initial_clock is not None:
            self.physics_ticks = clock['step'] - self.initial_clock['step']
        if (clock['step'] != clock['callback_count'] or clock['step'] > MAX_TOTAL_TICKS
                or (self.initial_clock is not None and not 0 <= self.physics_ticks <= MAX_PROBE_TICKS)):
            raise ProbeError("PHYSICS_BUDGET", "Observed clock exceeds/miscounts the frozen GC caps", clock=clock)
        if clock['step'] and (clock['last_callback_dt_s'] is None
                             or abs(clock['last_callback_dt_s'] - NATIVE_DT) > TIME_RESIDUAL_S):
            raise ProbeError("CLOCK_INVALID", "Callback h differs from the frozen native representation", clock=clock)
        return clock

    def _unchanged(self, before, message):
        if before != self._now():
            raise ProbeError("CLOCK_INVALID", message, before=before, after=self.last_clock)

    def _read(self, phase):
        self.stage = phase
        before = self._now()
        try:
            sample = copy.deepcopy(self.actual_reader())
        except Exception as exc:
            partial = copy.deepcopy(getattr(exc, 'partial_actual', None))
            self.last_raw_actual = partial
            try:
                self._emit("actual_read_exception", phase=phase, partial_actual=partial,
                           exception_type=type(exc).__name__, message=str(exc))
            except Exception as secondary:
                self.secondary_errors.append(dict(stage="actual_read_exception", error=repr(secondary)))
            raise
        self.last_raw_actual = copy.deepcopy(sample)
        self._emit("actual_read", phase=phase, actual=sample)
        self._unchanged(before, "Native getter or evidence journal advanced physics")
        if not isinstance(sample, dict) or _clock(sample.get('clock')) != before:
            raise ProbeError("CLOCK_INVALID", "Native packet has a stale or unknown clock", phase=phase)
        metadata = sample.get('metadata')
        if (sample.get('source') != NATIVE_SOURCE or sample.get('view_path') != BODY_PATH
                or not isinstance(metadata, dict)
                or metadata.get('pose_api') != 'RigidBodyView.get_transforms'
                or metadata.get('twist_api') != 'RigidBodyView.get_velocities'
                or type(metadata.get('backend_ordinal')) is not int or metadata['backend_ordinal'] != -1
                or metadata.get('cpu_copy_from_cuda') is not False
                or not _descriptor(metadata.get('pose_descriptor'), 'torch.float32', [1, 7])
                or not _descriptor(metadata.get('twist_descriptor'), 'torch.float32', [1, 6])):
            raise ProbeError("ACTUAL_SOURCE", "Actual must be the unconverted CPU backend pose/twist getters")
        identity = (sample['view_path'], copy.deepcopy(metadata))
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
        if self.step_attempts >= MAX_PROBE_TICKS or before['step'] >= MAX_TOTAL_TICKS:
            raise ProbeError("PHYSICS_BUDGET", "No additional diagnostic step is authorized")
        self.stage = phase
        self._emit("physics_before", phase=phase, clock=before)
        self._unchanged(before, "Physics journal advanced clock before dispatch")
        self.step_attempts += 1
        try:
            self.step_once()
        except Exception:
            try:
                self._emit("physics_exception_clock", phase=phase, before=before, after=self._now())
            except Exception as secondary:
                self.secondary_errors.append(dict(stage="physics_exception_clock", error=repr(secondary)))
            raise
        after = self._now()
        self._emit("physics_return", phase=phase, before=before, after=after,
                   probe_physics_ticks=self.physics_ticks)
        h = after['last_callback_dt_s']
        if (after['step'] - before['step'] != 1 or after['callback_count'] - before['callback_count'] != 1
                or h is None or abs(h - NATIVE_DT) > TIME_RESIDUAL_S
                or abs(after['time_s'] - before['time_s'] - h) > TIME_RESIDUAL_S):
            raise ProbeError("CLOCK_INVALID", "Expected exactly one callback with the frozen native h", before=before, after=after)
        self._unchanged(after, "Physics-return journal advanced an extra clock")
        return h

    def _input(self, pair, index):
        if not isinstance(pair, tuple) or len(pair) != 2:
            raise ProbeError("INPUT_INVALID", "Factory must return the actual target/index tuple")
        packet = copy.deepcopy(self.target_serializer(pair))
        metadata = packet.get('metadata') if isinstance(packet, dict) else None
        if (not isinstance(metadata, dict) or metadata.get('api') != SETTER_API
                or metadata.get('frame') != 'world' or metadata.get('body_path') != BODY_PATH
                or not _descriptor(metadata.get('target'), 'torch.float32', [1, 7])
                or not _descriptor(metadata.get('indices'), 'torch.int32', [1])
                or metadata['indices'].get('logical_dtype') != 'uint32'
                or packet.get('indices') != [0] or type(packet['indices'][0]) is not int
                or packet.get('target') != [submitted_pose(index)]):
            raise ProbeError("INPUT_INVALID", "Actual CPU target/index packet differs from the frozen input")
        packet['sha256'] = _digest(packet)
        return packet

    def _pre(self, phase):
        sample = self._read(phase)
        if self.confirmed_actual is None or not _matches(sample['pose_xyzw'], self.confirmed_actual['pose_xyzw']):
            raise ProbeError("PRE_STATE_MISMATCH", "Pre actual differs from the previously confirmed actual")
        if sample['clock'] != self.confirmed_actual['clock']:
            raise ProbeError("CLOCK_INVALID", "Unscheduled physics occurred between protocol observations")
        return sample

    def _target(self, index):
        if index != self.target_attempts or index >= MAX_TARGET_CALLS:
            raise ProbeError("TARGET_BUDGET", "Targets may only be submitted once in the frozen order")
        requested, reference = target_pose(index), submitted_pose(index)
        pre = self._pre("target_pre")
        if _matches(pre['pose_xyzw'], reference):
            raise ProbeError("TARGET_UNIDENTIFIABLE", "Target is not distinct from pre actual")
        pair = self.target_factory(copy.deepcopy(requested))
        packet = self._input(pair, index)
        self.stage = "target_submit"
        self._unchanged(pre['clock'], "Input creation advanced physics")
        self._emit("target_before", target_index=index, input=packet, pre_actual=pre,
                   requested_pose_xyzw=requested, submitted_pose_xyzw=reference,
                   quantization_error=pose_error(reference, requested), clock=self._now())
        self._unchanged(pre['clock'], "Input journal advanced physics before setter")
        self.target_attempts += 1
        try:
            returned = self.target_setter(pair)
        except Exception as exc:
            try:
                self._emit("target_exception", target_index=index, exception_type=type(exc).__name__,
                           message=str(exc), clock=self._now())
            except Exception as secondary:
                self.secondary_errors.append(dict(stage="target_exception", error=repr(secondary)))
            raise
        self.target_returns += 1
        self._emit("target_return", target_index=index,
                   returned=returned if type(returned) in (bool, int, float, str, type(None)) else repr(returned),
                   clock=self._now())
        self.after_target_return()
        if returned is False:
            raise ProbeError("CALL_REJECTED", "Target API explicitly returned False")
        self._unchanged(pre['clock'], "Target call/error observation advanced physics")
        self.call_accepted_count += 1
        immediate = self._read("target_immediate")
        if not _matches(immediate['pose_xyzw'], pre['pose_xyzw']):
            raise ProbeError("IMMEDIATE_STATE_CHANGE_OBSERVED", "Actual changed without designated physics", target_index=index)
        h = self._step("target_physics")
        post = self._read("target_post")
        error = pose_error(post['pose_xyzw'], reference)
        matched = _matches(post['pose_xyzw'], reference)
        moved = not _matches(post['pose_xyzw'], pre['pose_xyzw'])
        self._emit("target_assessment", target_index=index, pose_error=error,
                   requested_pose_error=pose_error(post['pose_xyzw'], requested), actual_dt_s=h,
                   fd_twist_w=interval_twist(pre['pose_xyzw'], post['pose_xyzw'], h),
                   reference_interval_twist_w=interval_twist(
                       [0., 0., .053, 0., 0., 0., 1.] if index == 0 else target_pose(index-1), requested, h),
                   raw_pre_twist_w=pre['raw_twist_w'], raw_immediate_twist_w=immediate['raw_twist_w'],
                   raw_post_twist_w=post['raw_twist_w'], velocity_phase_status=VELOCITY_STATUS,
                   physics_coupled_pose_response=matched and moved, post_step_pose_matched=matched,
                   actual_motion_distinguishable=moved)
        self._unchanged(post['clock'], "Assessment journal advanced physics")
        if not matched:
            raise ProbeError("POST_STEP_TARGET_MISMATCH", "Independent post actual did not match submitted target", target_index=index, error=error)
        self.pose_matches += 1
        if not moved:
            raise ProbeError("NO_ACTUAL_MOTION", "Post actual is indistinguishable from pre actual")
        self.pose_responses += 1
        self.confirmed_actual = copy.deepcopy(post)

    def _hold(self):
        pre = self._pre("hold_pre")
        calls = self.target_attempts
        h = self._step("hold_physics")
        post = self._read("hold_post")
        stable = _matches(post['pose_xyzw'], submitted_pose(2)) and _matches(post['pose_xyzw'], pre['pose_xyzw'])
        self._emit("hold_assessment", new_clock=post['clock'], no_target_call=self.target_attempts == calls,
                   stable=stable, fd_twist_w=interval_twist(pre['pose_xyzw'], post['pose_xyzw'], h),
                   reference_interval_twist_w=[0.]*6, raw_twist_w=post['raw_twist_w'],
                   velocity_phase_status=VELOCITY_STATUS)
        self._unchanged(post['clock'], "Hold assessment journal advanced physics")
        if not stable or self.target_attempts != calls:
            raise ProbeError("NO_SUBMISSION_HOLD_NOT_ESTABLISHED", "New target-free pose observation was not stable")
        self.hold_observations += 1
        self.confirmed_actual = copy.deepcopy(post)

    def run(self):
        if self.started:
            raise ProbeError("REENTRY", "GC probe may only run once")
        self.started = True
        self.status = "RUNNING"
        try:
            self.initial_clock = self._now()
            if self.initial_clock['step'] > MAX_INIT_TICKS:
                raise ProbeError("INITIALIZATION_BUDGET", "Initialization exceeds four physics ticks")
            self._emit("probe_begin", profile=profile_manifest(), clock=self.initial_clock)
            initial = self._read("initial")
            if initial['clock'] != self.initial_clock:
                raise ProbeError("CLOCK_INVALID", "Physics advanced after initialization admission")
            if not _matches(initial['pose_xyzw'], [0., 0., .053, 0., 0., 0., 1.]):
                raise ProbeError("INITIAL_POSE", "Initial actual is not frozen B0")
            self.confirmed_actual = copy.deepcopy(initial)
            for index in range(3):
                self._target(index)
            for _ in range(HOLD_TICKS):
                self._hold()
            if (self.pose_responses, self.hold_observations, self.physics_ticks,
                    self.target_attempts, self.call_accepted_count) != (3, 2, 5, 3, 3):
                raise ProbeError("PROTOCOL_INCOMPLETE", "Five-step GC contract did not complete")
            self.status = PASS
        except Exception as exc:
            self.status = "STOPPED"
            self.failure = dict(category=getattr(exc, 'category', 'API_EXCEPTION_UNCLASSIFIED'),
                stage=self.stage, exception_type=type(exc).__name__, message=str(exc),
                details=copy.deepcopy(getattr(exc, 'details', {})),
                backend_support="UNKNOWN_WITHOUT_SAME_RUN_NATIVE_LOG")
            try:
                self._emit("probe_stopped", failure=self.failure, last_clock=self.last_clock)
            except Exception as secondary:
                self.failure['secondary_recording_error'] = repr(secondary)
        return self.summary()

    def summary(self):
        return _json_raw(dict(status=self.status, profile=PROFILE_NAME,
            target_call_attempts=self.target_attempts, target_call_returns=self.target_returns,
            target_call_accepted_count=self.call_accepted_count,
            call_acceptance_source="normal API return plus same-call native error port; not pose response",
            post_step_pose_matches=self.pose_matches, physics_coupled_pose_responses=self.pose_responses,
            no_submission_hold_observations=self.hold_observations,
            target_pose_protocol_complete=self.status == PASS, velocity_phase_status=VELOCITY_STATUS,
            initialization_physics_ticks=None if self.initial_clock is None else self.initial_clock['step'],
            probe_step_attempts=self.step_attempts, probe_physics_ticks=self.physics_ticks,
            total_controlled_physics_ticks=None if self.last_clock is None else self.last_clock['step'],
            initial_clock=self.initial_clock, last_clock=self.last_clock,
            last_complete_actual=self.last_actual, last_raw_actual=self.last_raw_actual,
            failure=self.failure, secondary_errors=self.secondary_errors, saved_event_count=len(self.rows),
            layers=dict(C_target_call_accepted=self.call_accepted_count > 0,
                D_physics_coupled_target_pose_response=self.status == PASS,
                E_repeated_target_and_no_submission_hold=self.status == PASS,
                F_velocity_phase_evidence=VELOCITY_STATUS, H_cr12_mounted_motion="NOT_RUN"),
            claim=0, camera="NOT_APPLICABLE", learning="NOT_RUN"))

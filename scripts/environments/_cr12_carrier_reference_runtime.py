"""Bounded Poisson callback observer; importing this module never imports Kit.

The installed demo class is supplied after App construction.  The adapter calls
its original methods; this module neither creates a stage nor advances physics.
"""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
import struct
import threading
from collections.abc import Mapping


BODY_PATH = '/World/MovingBody'
NATIVE_DT = struct.unpack('f', struct.pack('f', 1.0 / 60.0))[0]
TIME_TOLERANCE_S = 1e-12
POSITION_TOLERANCE_STAGE = 1e-4
ROTATION_TOLERANCE_RAD = 1e-6
INITIAL_POSE = (115., 0., 150., 0., 0., 0., 1.)
EXPECTED_X = (115.02741241455078, 115.10964965820312, 115.24665832519531)
PASS = 'REFERENCE_TARGET_POSE_RESPONSE_OBSERVED'


def protocol_manifest():
    return dict(schema='cr12_poisson_reference_callback_v1', cases=['R1', 'D1'],
        native_dt_s=NATIVE_DT, time_tolerance_s=TIME_TOLERANCE_S,
        position_tolerance_stage=POSITION_TOLERANCE_STAGE,
        rotation_tolerance_rad=ROTATION_TOLERANCE_RAD, meters_per_stage_unit=.01,
        expected_x=list(EXPECTED_X), initial_pose_xyzw=list(INITIAL_POSE),
        target_limit=3, callback_limit=6, initialization_completed_limit=4,
        measurement_interval_limit=5, drain_completed_limit=4, total_physics_limit=13,
        observation='next legacy callback before source target method',
        velocity_phase='UNKNOWN', explicit_simulate_fetch_render_calls=0)


def plain(value):
    return json.loads(json.dumps(value, allow_nan=False))


def raw_evidence(value):
    """Retain invalid numerical values explicitly without nonstandard JSON NaN."""
    if isinstance(value, float) and not math.isfinite(value):
        return {'invalid_float': repr(value)}
    if isinstance(value, dict):
        return {str(k): raw_evidence(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [raw_evidence(v) for v in value]
    return value


def copied_failure_details(value):
    """Preserve exception evidence in strict JSON, with explicit logging defects.

    This handles already copied Python/NumPy values only. It never calls a
    native getter, substitutes zero, or promotes invalid evidence to a pass.
    """
    issues=[]
    active=set()
    def fallback(item):
        try:return repr(item)
        except BaseException:return '<repr unavailable for '+type(item).__name__+'>'
    def convert(item,path):
        if item is None or isinstance(item,(str,bool,int)):return item
        if isinstance(item,float):
            if math.isfinite(item):return item
            issues.append(dict(path=path,type='NonfiniteFailureDetail',message=repr(item)))
            return dict(invalid_float=repr(item))
        if isinstance(item,Path):return str(item)
        container=isinstance(item,(Mapping,list,tuple)) or type(item).__module__.split('.')[0]=='numpy'
        if container:
            if id(item) in active:
                issues.append(dict(path=path,type='CyclicFailureDetail',message='Cycle retained as explicit marker'))
                return dict(unserializable_type=type(item).__name__,original_repr='<cycle>')
            active.add(id(item))
            try:
                if isinstance(item,Mapping):return {str(k):convert(v,path+'.'+str(k)) for k,v in item.items()}
                if isinstance(item,(list,tuple)):return [convert(v,path+'['+str(i)+']') for i,v in enumerate(item)]
                return convert(item.tolist(),path)
            finally:active.remove(id(item))
        issues.append(dict(path=path,type='UnserializableFailureDetail',message=type(item).__name__))
        return dict(unserializable_type=type(item).__name__,original_repr=fallback(item))
    copied=convert(value,'details')
    return plain(copied),issues


class ReferenceFailure(RuntimeError):
    def __init__(self, category, message):
        self.category = category
        super().__init__(message)


class DurableJournal:
    """One serial JSONL writer; the lock is never held by a native caller."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._sequence = 0

    def write(self, row):
        copied = plain(row)
        with self._lock:
            self._sequence += 1
            copied['journal_sequence'] = self._sequence
            with self.path.open('a', encoding='utf-8', newline='\n') as stream:
                stream.write(json.dumps(copied, ensure_ascii=False, allow_nan=False) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
        return copied['journal_sequence']


def array_snapshot(value):
    """Copy an original CPU NumPy/Torch buffer without a CUDA-to-CPU copy."""
    module = type(value).__module__
    if module.startswith('numpy'):
        device = 'cpu'
        shape, dtype = list(value.shape), str(value.dtype)
        strides = list(value.strides)
        contiguous = bool(value.flags.c_contiguous)
        address = int(value.ctypes.data)
        values = value.copy().tolist()
    elif module.startswith('torch'):
        device = str(value.device)
        if value.device.type != 'cpu':
            raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Original tensor is not CPU')
        shape, dtype = list(value.shape), str(value.dtype)
        strides = [int(v) * int(value.element_size()) for v in value.stride()]
        contiguous = bool(value.is_contiguous())
        address = int(value.data_ptr())
        values = value.detach().clone().tolist()
    else:
        raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Unsupported original buffer type')
    return dict(values=plain(raw_evidence(values)), descriptor=dict(type=module+'.'+type(value).__name__,
        dtype=dtype, shape=shape, strides_bytes=strides, contiguous=contiguous,
        device=device, device_ordinal=-1, data_address=address, cpu_copy_from_cuda=False))


def input_snapshot(target, indices):
    t, i = array_snapshot(target), array_snapshot(indices)
    index_descriptor = dict(i['descriptor'], logical_dtype='uint32',
        native_descriptor_dtype='int32' if i['descriptor']['dtype'].startswith('torch.') else 'uint32')
    return dict(target=t['values'], indices=i['values'], metadata=dict(
        target=t['descriptor'], indices=index_descriptor,
        api='RigidBodyView.set_kinematic_targets', frame='world', body_path=BODY_PATH,
        note='input storage copied before frontend conversion; native descriptor dtype follows installed frontend'))


def torch_cpu_buffers(target, indices):
    # This is the explicit D1 conversion only, never used by R1.
    import torch
    return (torch.tensor(target.tolist(), dtype=torch.float32, device='cpu').contiguous(),
            torch.tensor(indices.tolist(), dtype=torch.int32, device='cpu').contiguous())


def native_actual_snapshot(native, sim_view, *, emit=None):
    partial = dict(source='native_rigid_body_view', body_path=BODY_PATH)
    for name, getter in (('pose', native.get_transforms), ('twist', native.get_velocities)):
        partial[name] = array_snapshot(getter())
        if emit is not None:
            emit(dict(event='native_getter_partial', getter=name, partial=plain(partial)))
    return dict(source='native_rigid_body_view', body_path=BODY_PATH, frame='world',
        meters_per_stage_unit=.01, pose_xyzw=partial['pose']['values'][0],
        raw_twist=partial['twist']['values'][0], metadata=dict(
            pose=partial['pose']['descriptor'], twist=partial['twist']['descriptor'],
            pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
            backend_ordinal=int(sim_view.device_ordinal), reference_point='UNKNOWN',
            position_units='source stage-coordinate contract; initial B0 must qualify',
            velocity_units='UNKNOWN (raw native); no scaling applied'))


def pose_error(a, b):
    distance = math.dist(a[:3], b[:3])
    qa = [x / math.sqrt(sum(v*v for v in a[3:])) for x in a[3:]]
    qb = [x / math.sqrt(sum(v*v for v in b[3:])) for x in b[3:]]
    angle = 2 * math.acos(min(1., max(0., abs(sum(x*y for x, y in zip(qa, qb))))))
    return distance, angle


class _TensorFactory:
    def __init__(self, original, runtime):
        self._original, self._runtime = original, runtime

    def create_simulation_view(self, frontend_name, *args, **kwargs):
        r = self._runtime
        if frontend_name != 'numpy' or args or kwargs or r.simulation_view_creations:
            raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Source view creation differs')
        r.simulation_view_creations += 1
        selected = 'numpy' if r.case_id == 'R1' else 'torch'
        r.emit(dict(event='simulation_view_create_attempt', source_frontend=frontend_name, selected_frontend=selected))
        return self._original.create_simulation_view(selected)

    def __getattr__(self, name):
        return getattr(self._original, name)


class _TargetView:
    def __init__(self, native, runtime):
        self._native, self._runtime = native, runtime

    def set_kinematic_targets(self, target, indices):
        return self._runtime.submit(target, indices)

    def __getattr__(self, name):
        return getattr(self._native, name)


class ReferenceRuntime:
    def __init__(self, *, case_id, journal, request_stop, identity, snapshot_actual=None,
                 snapshot_input=None, adapt_buffers=None, native_error_check=None, view_ready=None,
                 expected_phase=None):
        if case_id not in ('R1', 'D1'):
            raise ValueError('Exactly R1 or D1 is required')
        if case_id == 'R1' and adapt_buffers is not None:
            raise ValueError('R1 cannot adapt source buffers')
        self.case_id, self.identity = case_id, plain(identity)
        if expected_phase not in (None, 'BETWEEN_PRE_AND_POST', 'OUTSIDE_STEP'):
            raise ValueError('Invalid cross-case phase')
        self.expected_phase = expected_phase
        self._journal = journal.write if isinstance(journal, DurableJournal) else journal
        self._request_stop = request_stop
        self._actual = snapshot_actual
        self._input = snapshot_input or input_snapshot
        self._adapt = adapt_buffers or (torch_cpu_buffers if case_id == 'D1' else None)
        self._native_error_check = native_error_check or (lambda: None)
        self._view_ready = view_ready or (lambda native, sim: {})
        self._lock = threading.RLock()
        self._armed = False
        self._stopped = False
        self._legacy_busy = False
        self._legacy_thread = None
        self._target_closed = False
        self._seal_started = False
        self._phase = None
        self._event_sequence = 0
        self._pre = self._post = 0
        self._pre_time = self._post_time = 0.
        self._last_event = 'REGISTERED'
        self._initial_post = self._sealed_post = None
        self._current = self.last_observed = self.last_accepted = None
        self.last_read_attempt = None
        self._source_target_for_callback = 0
        self.native = self.sim_view = None
        self.view_evidence = None
        self.first_failure = None
        self.secondary_errors = []
        self.sealed_probe = None
        self.source_calls = dict(create=0, tensor_start=0, target=0)
        self.simulation_view_creations = 0
        self.protocol_callbacks = self.legacy_callbacks = self.drain_legacy_callbacks = 0
        self.protocol_callback_attempts = self.last_observed_callback = 0
        self.target_attempts = self.target_returns = self.responses = self.holds = 0
        self.measured_intervals = 0
        self.submitted_inputs = []
        self.interval_evidence = []

    def emit(self, row):
        self._journal(plain(dict(row, case_id=self.case_id)))

    def arm_play(self, *, scene_identity=None, generation=1):
        with self._lock:
            if self._armed or generation != 1 or self._pre or self._post:
                raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Only one fresh PLAY is allowed')
            if scene_identity is not None and scene_identity != self.identity.get('scene'):
                raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Scene identity mismatch')
            self._armed = True
        self.emit(dict(event='play_armed', identity=self.identity, generation=generation,
                       counters=dict(pre=0, post=0), public_subscriptions_registered_before_play=True))

    def clock(self):
        with self._lock:
            phase = 'BETWEEN_PRE_AND_POST' if self._pre == self._post + 1 else 'OUTSIDE_STEP'
            return dict(pre_count=self._pre, post_count=self._post,
                pending=self._pre-self._post, started_time_s=self._pre_time,
                completed_time_s=self._post_time, dt_s=NATIVE_DT,
                event_sequence=self._event_sequence, phase=phase,
                last_public_event=self._last_event, play_generation=1,
                scene=self.identity.get('scene'))

    def _physics_limits(self):
        """Default historical bounds; explicit diagnostic subclasses may narrow/extend."""
        return dict(total_physics=13, drain_physics=4, init_physics=4)

    def _physics(self, kind, dt):
        try:
            with self._lock:
                expected = self._pre == self._post if kind == 'pre' else self._pre == self._post + 1
                self._event_sequence += 1
                if kind == 'pre':
                    self._pre += 1
                    self._pre_time += float(dt)
                else:
                    self._post += 1
                    self._post_time += float(dt)
                self._last_event = kind
                armed, stopped = self._armed, self._stopped
            stamp = self.clock()
            self.emit(dict(event='physics_'+kind, clock=stamp, callback_dt_s=dt,
                           thread_id=threading.get_ident()))
            if not armed or stopped or not expected:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Unpaired or out-of-generation physics event')
            self._check_dt(dt)
            counts = self.physics_counts()
            limits = self._physics_limits()
            if (counts['started'] > limits['total_physics'] or counts['completed'] > limits['total_physics'] or
                    counts['drain_completed'] > limits['drain_physics'] or
                    counts['initialization_completed'] > limits['init_physics']):
                raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE', 'Physics counter limit exceeded')
        except BaseException as exc:
            self.fail(exc, where='physics_'+kind)

    def on_pre(self, dt):
        self._physics('pre', dt)

    def on_post(self, dt):
        self._physics('post', dt)

    def _check_dt(self, dt):
        if type(dt) not in (int, float) or not math.isfinite(dt) or abs(dt-NATIVE_DT) > TIME_TOLERANCE_S:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Callback dt is not the frozen native 60 Hz step')

    def _open(self):
        with self._lock:
            if self._target_closed or self.first_failure is not None:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Target gate is closed')

    def operation(self, name, callback):
        before = self.clock()
        try:
            value = callback()
        except BaseException as exc:
            self.emit(dict(event='operation_exception', operation=name, before_clock=before,
                after_clock=self.clock(), exception_type=type(exc).__name__, message=str(exc)))
            raise
        after = self.clock()
        if before != after:
            self.emit(dict(event='operation_crossed_physics', operation=name, before_clock=before, after_clock=after))
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', name+' crossed a physics event')
        self._native_error_check()
        return value, before

    def attach_view(self, native, sim_view):
        self._open()
        self.native, self.sim_view = native, sim_view
        evidence, stamp = self.operation('view_ready', lambda: self._view_ready(native, sim_view))
        self.view_evidence = plain(evidence)
        self.emit(dict(event='view_ready', clock=stamp, evidence=self.view_evidence,
            native_view_id=hex(id(native)), simulation_view_id=hex(id(sim_view))))

    def _read(self, phase):
        self._open()
        def partial_emit(row):
            packet = dict(**row, phase=phase, before_clock=before, after_clock=self.clock())
            self.last_read_attempt = plain(packet)
            self.emit(packet)
            if packet['after_clock'] != before:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Native field getter crossed a physics event')
            self._native_error_check()
        def read():
            if self._actual is None:
                return native_actual_snapshot(self.native, self.sim_view, emit=partial_emit)
            return self._actual(self.native, self.sim_view)
        # Capture the returned packet before checking the operation clock or values.
        before = self.clock()
        self.last_read_attempt = dict(phase=phase, before_clock=before, complete=False)
        try:
            sample = plain(raw_evidence(read()))
        except BaseException as exc:
            self.emit(dict(event='native_read_exception', phase=phase, before_clock=before,
                after_clock=self.clock(), exception_type=type(exc).__name__, message=str(exc)))
            raise
        sample.update(clock=before, after_clock=self.clock(), identity=self.identity)
        self.last_read_attempt = dict(phase=phase, actual=copy.deepcopy(sample), complete=True)
        self.emit(dict(event='actual_read', phase=phase, actual=sample))
        if before != sample['after_clock']:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Native getters crossed a physics event')
        self._native_error_check()
        if (sample.get('source') != 'native_rigid_body_view' or sample.get('body_path') != BODY_PATH
                or sample.get('frame') != 'world' or sample.get('meters_per_stage_unit') != .01):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Actual source/frame/units are not qualified')
        for field, length in (('pose_xyzw', 7), ('raw_twist', 6)):
            values = sample.get(field)
            if (type(values) is not list or len(values) != length or
                    any(type(x) not in (float, int) or not math.isfinite(x) for x in values)):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Nonfinite or invalid native '+field)
        if abs(sum(v*v for v in sample['pose_xyzw'][3:])-1.) > 1e-5:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Invalid native quaternion')
        self.last_observed = copy.deepcopy(sample)
        return sample

    def run_legacy(self, demo, dt, original_dispatch):
        with self._lock:
            self.legacy_callbacks += 1
            if self._target_closed:
                self.drain_legacy_callbacks += 1
                closed = True
            else:
                closed = False
            reentrant = self._legacy_busy
            current_thread = threading.get_ident()
            wrong_thread = self._legacy_thread is not None and self._legacy_thread != current_thread
            if not closed and not reentrant:
                self._legacy_busy = True
                self._legacy_thread = current_thread
        if closed:
            try:
                self.emit(dict(event='late_legacy_no_target', clock=self.clock(), thread_id=current_thread))
            except BaseException as exc:
                self.fail(exc, where='late_legacy_recording')
            return
        if reentrant or wrong_thread:
            self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Legacy reentry or thread changed'), where='legacy_entry')
            return
        try:
            self._check_dt(dt)
            if not self._armed:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Legacy callback preceded PLAY admission')
            self.emit(dict(event='legacy_enter', clock=self.clock(), thread_id=current_thread,
                           invocation=self.legacy_callbacks))
            original_dispatch()
        except BaseException as exc:
            self.fail(exc, where='legacy_callback')
        finally:
            with self._lock:
                self._legacy_busy = False

    def callback(self, demo, dt, original_target):
        self._open()
        if self.native is None or self.source_calls['tensor_start'] != 1:
            raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Original tensor initialization was not completed once')
        self.protocol_callback_attempts += 1
        index = self.protocol_callback_attempts
        sample = self._read('callback_pre_write')
        self.last_observed_callback = index
        stamp = sample['clock']
        if index > 6 or stamp['pending'] not in (0, 1):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Invalid protocol callback or phase')
        if self._phase is None:
            if self.expected_phase is not None and stamp['phase'] != self.expected_phase:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'D1 phase differs from admitted R1 phase')
            self._phase = stamp['phase']
            self._initial_post = stamp['post_count']
            if self._initial_post > 4:
                raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE', 'Initialization exceeded four completed steps')
            self._require_match(sample['pose_xyzw'], INITIAL_POSE, 'REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Initial pose differs')
        else:
            previous = self._current['clock']
            if (stamp['phase'] != self._phase or
                    any(stamp[k] != previous[k]+1 for k in ('pre_count', 'post_count')) or
                    abs(stamp['completed_time_s']-previous['completed_time_s']-NATIVE_DT) > TIME_TOLERANCE_S):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Next callback does not contain exactly one same-phase physics opportunity')
            expected = self.submitted_inputs[min(index-2, 2)]['target'][0]
            fd = [(b-a)*.01/NATIVE_DT for a, b in zip(self._current['pose_xyzw'][:3], sample['pose_xyzw'][:3])]
            reference_previous = INITIAL_POSE if index == 2 else self.submitted_inputs[min(index-3, 2)]['target'][0]
            evidence = dict(event='interval_evidence', callback=index,
                previous_clock=previous, observed_clock=stamp, observed_pose_xyzw=sample['pose_xyzw'],
                submitted_target_xyzw=expected, raw_native_twist=sample['raw_twist'],
                fd_linear_mps=fd, reference_linear_mps=[(b-a)*.01/NATIVE_DT for a,b in zip(reference_previous[:3],expected[:3])],
                pose_error_stage_rad=list(pose_error(sample['pose_xyzw'], expected)), velocity_phase='UNKNOWN')
            self.interval_evidence.append(copy.deepcopy(evidence))
            self.measured_intervals += 1
            self.emit(evidence)
            self._require_match(sample['pose_xyzw'], expected, 'REFERENCE_RESPONSE_NOT_OBSERVED', 'Next-callback target pose mismatch')
            if index <= 4:
                if self._matches(sample['pose_xyzw'], self._current['pose_xyzw']):
                    raise ReferenceFailure('REFERENCE_RESPONSE_NOT_OBSERVED', 'No distinguishable target response')
                self.responses += 1
            else:
                self.holds += 1
        self._current = self.last_accepted = copy.deepcopy(sample)
        self.protocol_callbacks = index
        self._source_target_for_callback = 0
        if index <= 3:
            self.source_calls['target'] += 1
            original_target()
            if self._source_target_for_callback != 1:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Original target method did not submit exactly once')
        elif index == 6:
            self.seal()

    @staticmethod
    def _matches(a, b):
        distance, angle = pose_error(a, b)
        return distance <= POSITION_TOLERANCE_STAGE and angle <= ROTATION_TOLERANCE_RAD

    def _require_match(self, a, b, category, message):
        if not self._matches(a, b):
            raise ReferenceFailure(category, message)

    def submit(self, target, indices):
        self._open()
        index = self.protocol_callbacks
        if not 1 <= index <= 3 or self.target_attempts >= 3 or self._source_target_for_callback:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Unexpected source target invocation')
        source_packet = plain(self._input(target, indices))
        self.emit(dict(event='source_input', callback=index, packet=source_packet, clock=self.clock()))
        buffers = (target, indices) if self._adapt is None else self._adapt(target, indices)
        submitted = plain(self._input(*buffers))
        expected = [[EXPECTED_X[index-1], 0., 150., 0., 0., 0., 1.]]
        if (source_packet.get('target') != expected or submitted.get('target') != expected or
                source_packet.get('indices') != [0] or submitted.get('indices') != [0]):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Original target/index differs from the frozen source prefix')
        double_x = 115.+125.*(math.sin(2.*math.pi*.2*(index*NATIVE_DT)-math.pi/2.)+1.)
        row = dict(event='target_before', callback=index, source_input=source_packet, submitted_input=submitted,
            source_double_x_stage=double_x, quantization_error_stage=EXPECTED_X[index-1]-double_x,
            pre_actual=self._current, clock=self.clock(), case_id=self.case_id)
        self.emit(row)  # Must succeed durably before a native attempt.
        self._open()
        before = self.clock()
        self.target_attempts += 1
        self._source_target_for_callback += 1
        try:
            returned = self.native.set_kinematic_targets(*buffers)
        except BaseException as exc:
            self.emit(dict(event='target_exception', callback=index, before_clock=before,
                after_clock=self.clock(), exception_type=type(exc).__name__, message=str(exc)))
            raise
        self.target_returns += 1
        self.emit(dict(event='target_return', callback=index, returned=returned,
                       before_clock=before, after_clock=self.clock()))
        if self.clock() != before:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Native target call advanced physics')
        self._native_error_check()
        self._open()
        if returned is False:
            raise ReferenceFailure('REFERENCE_RESPONSE_NOT_OBSERVED', 'Native target call rejected')
        self.submitted_inputs.append(copy.deepcopy(submitted))
        immediate = self._read('target_immediate')
        if immediate['clock'] != self._current['clock']:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Immediate getter has a different physics identity')
        self._require_match(immediate['pose_xyzw'], self._current['pose_xyzw'],
                            'REFERENCE_RESPONSE_NOT_OBSERVED', 'Immediate relocation or echo')
        return returned

    def physics_counts(self):
        with self._lock:
            end = self._post if self._sealed_post is None else self._sealed_post
            initialization = end if self._initial_post is None else self._initial_post
            measurement = 0 if self._initial_post is None else max(0, end-self._initial_post)
            drain = 0 if self._sealed_post is None else max(0, self._post-self._sealed_post)
            return dict(started=self._pre, completed=self._post, pending=self._pre-self._post,
                initialization_completed=initialization, measurement_completed=measurement,
                drain_completed=drain, total_completed=self._post)

    def summary(self):
        with self._lock:
            complete = (self.protocol_callbacks == 6 and self.responses == 3 and self.holds == 2
                        and self.target_attempts == 3 and self.target_returns == 3 and self.first_failure is None)
            category = PASS if complete else ('RUNNING' if self.first_failure is None else self.first_failure['category'])
            return plain(dict(case_id=self.case_id, status=category, first_failure=self.first_failure,
                source_calls=self.source_calls, simulation_view_creations=self.simulation_view_creations,
                protocol_callbacks=self.protocol_callbacks, legacy_callbacks=self.legacy_callbacks,
                protocol_callback_attempts=self.protocol_callback_attempts,
                last_observed_callback=self.last_observed_callback,
                drain_legacy_callbacks=self.drain_legacy_callbacks, target_attempts=self.target_attempts,
                target_returns=self.target_returns, responses=self.responses, holds=self.holds,
                measured_intervals=self.measured_intervals, physics=self.physics_counts(),
                phase_contract_observed=complete, observed_phase=self._phase,
                expected_phase=self.expected_phase,
                last_observed=self.last_observed, last_accepted=self.last_accepted,
                last_read_attempt=self.last_read_attempt,
                target_gate_closed=self._target_closed, stopped_event_observed=self._stopped,
                view_evidence=self.view_evidence, velocity_phase='UNKNOWN',
                secondary_errors=self.secondary_errors, probe_evidence_complete=complete,
                app_close_returned='UNKNOWN', post_close_clock_evidence='UNKNOWN'))

    def seal(self):
        with self._lock:
            self._target_closed = True
            if self._sealed_post is None:
                self._sealed_post = self._post
            if self._seal_started:
                return
            self._seal_started = True
            packet = self.summary()
        try:
            receipt = self.emit(dict(event='probe_sealed', probe=packet))
            if isinstance(receipt, dict) and receipt.get('schema') in ('cr12_atomic_probe_seal_receipt_v1','cr12_lightweight_seal_v1'):
                packet = receipt['sealed_probe']
            with self._lock:
                if self.sealed_probe is None:
                    self.sealed_probe = plain(packet)
        except BaseException as exc:
            if getattr(self,'failed_closeout_enabled',False):
                ReferenceRuntime.fail(self,exc,where='probe_seal_recording',
                    category='OBSERVATION_CONTRACT_NOT_ESTABLISHED')
            else:
                with self._lock:
                    self.secondary_errors.append(dict(where='probe_seal_recording', type=type(exc).__name__, message=str(exc)))
                    if self.first_failure is None:
                        self.first_failure = dict(category='OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                            where='probe_seal_recording', type=type(exc).__name__, message=str(exc), clock=self.clock())
        finally:
            try:
                self._request_stop('reference_probe_finished_or_failed')
            except BaseException as exc:
                if getattr(self,'failed_closeout_enabled',False):
                    ReferenceRuntime.fail(self,exc,where='request_stop',category='BUDGET_OR_CLOSEOUT_FAILURE')
                else:
                    with self._lock:
                        self.secondary_errors.append(dict(where='request_stop', type=type(exc).__name__, message=str(exc)))
                        if self.first_failure is None:
                            self.first_failure = dict(category='BUDGET_OR_CLOSEOUT_FAILURE', where='request_stop',
                                type=type(exc).__name__, message=str(exc), clock=self.clock())

    def fail(self, exc, *, where,category=None):
        category = category if category is not None else getattr(exc, 'category', 'OBSERVATION_CONTRACT_NOT_ESTABLISHED')
        from contextlib import nullcontext
        # Explicit closeout users serialize gate closure and primary selection.
        # Legacy callers retain the same runtime-lock-only selection semantics.
        serialization=getattr(self,'_failure_latch_lock',None)
        with serialization if serialization is not None else nullcontext():
            before=getattr(self,'_before_failure_latch',None)
            before_error=None
            if callable(before):
                try:before(exc,where=where)
                except BaseException as secondary:before_error=secondary
            with self._lock:
                self._target_closed = True
                record = dict(category=category, where=where, type=type(exc).__name__, message=str(exc), clock=self.clock())
                first=self.first_failure is None
                if first:self.first_failure = record
                else:self.secondary_errors.append(record)
                if before_error is not None:self.secondary_errors.append(dict(where='failure_before_latch_hook',
                    type=type(before_error).__name__,message=str(before_error)))
        after=getattr(self,'_after_failure_latch',None)
        if callable(after):
            try:after(record,first=first)
            except BaseException as secondary:
                with self._lock:self.secondary_errors.append(dict(where='failure_latched_hook',
                    type=type(secondary).__name__,message=str(secondary)))
        # The primary category/text/clock are latched before optional detail
        # work. Legacy runtimes have no hook and keep their original record.
        try:
            detail_hook=getattr(self,'_failure_record_details',None)
            if callable(detail_hook):
                extra=detail_hook(exc,where=where)
                if not isinstance(extra,dict) or set(extra)&set(record):
                    raise TypeError('Failure detail hook cannot replace the original first-error fields')
                extra=plain(extra)
                with self._lock:record.update(extra)
        except BaseException as secondary:
            with self._lock:
                self.secondary_errors.append(dict(where='failure_details_recording',type=type(secondary).__name__,message=str(secondary)))
        try:
            self.emit(dict(event='failure', failure=record, primary=self.first_failure))
        except BaseException as secondary:
            with self._lock:
                self.secondary_errors.append(dict(where='failure_recording', type=type(secondary).__name__, message=str(secondary)))
        self.seal()

    def abort(self, exception=None, *, category=None, where='main_abort'):
        if exception is None:
            exception = ReferenceFailure(category or 'OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'External stop request')
        elif category is not None:
            exception = ReferenceFailure(category, str(exception))
        self.fail(exception, where=where)

    def observe_stopped(self, original_cleanup=None):
        try:
            if not self._target_closed:
                self.fail(ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'STOPPED preceded probe seal'), where='stopped')
            before = self.clock()
            with self._lock:
                self._stopped = True
            if original_cleanup is not None:
                original_cleanup()
            self.emit(dict(event='source_STOPPED_cleanup', before_clock=before, after_clock=self.clock(),
                           probe_already_sealed=self.sealed_probe is not None))
        except BaseException as exc:
            self.fail(exc, where='source_STOPPED_cleanup')


def build_reference_demo(base_class, runtime, *, is_stopped_event=None):
    """Return an instance-local subclass. No installed/global object is patched."""
    class ReferenceDemo(base_class):
        def create(self, stage):
            runtime.source_calls['create'] += 1
            if runtime.source_calls['create'] != 1:
                raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Original create called more than once')
            result = super().create(stage)
            runtime.emit(dict(event='source_create_return', source_class=base_class.__module__+'.'+base_class.__name__))
            return result

        def on_tensor_start(self, tensor_api):
            runtime._open()
            runtime.source_calls['tensor_start'] += 1
            if runtime.source_calls['tensor_start'] != 1:
                raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Original tensor start repeated')
            result, _ = runtime.operation('source_tensor_start',
                lambda: super(ReferenceDemo, self).on_tensor_start(_TensorFactory(tensor_api, runtime)))
            runtime.attach_view(self._movingRB, self.sim)
            self._movingRB = _TargetView(self._movingRB, runtime)
            return result

        def _on_physics_step(self, dt):
            runtime.run_legacy(self, dt, lambda: super(ReferenceDemo, self)._on_physics_step(dt))

        def on_physics_step(self, dt):
            runtime.callback(self, dt, lambda: super(ReferenceDemo, self).on_physics_step(dt))

        def on_simulation_event(self, event):
            if is_stopped_event is not None and is_stopped_event(event):
                scoped=getattr(runtime,'failed_closeout_enabled',False)
                if scoped:runtime._source_stopped_callback_depth+=1
                try:runtime.observe_stopped(lambda: super(ReferenceDemo, self).on_simulation_event(event))
                finally:
                    if scoped:
                        runtime._source_stopped_callback_depth-=1
                        runtime.current_boundary_handoff.wake()
            else:
                return super().on_simulation_event(event)

    ReferenceDemo.__name__ = 'BoundedPoissonReferenceDemo'
    return ReferenceDemo

"""Metre/120 Hz data adapter over the frozen sequential owner and closeout.

The old Poisson files and their globals remain untouched. Only the scene-specific
read/protocol/target boundaries are overridden; physics is never advanced here.
"""
from __future__ import annotations
import copy
import math
import threading

import _cr12_carrier_transfer_contract as c
from _cr12_carrier_reference_runtime import (
    ReferenceFailure, ReferenceRuntime, array_snapshot, build_reference_demo,
    input_snapshot, plain, pose_error, raw_evidence,
)
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime


def target_buffers(index):
    import numpy as np
    return np.array([c.target_pose(index)], dtype=np.float32), np.array([0], dtype=np.uint32)


def carrier_on_tensor_start(demo, tensor_api):
    sim = tensor_api.create_simulation_view('numpy')
    demo.sim = sim
    demo._movingRB = sim.create_rigid_body_view(c.BODY_PATH)
    if demo._movingRB.count != 1:
        raise ReferenceFailure('VIEW_OR_FRONTEND_NOT_ESTABLISHED', 'Carrier view must contain exactly one body')


def carrier_on_physics_step(demo, dt):
    demo._carrier_target_index += 1
    target, indices = target_buffers(demo._carrier_target_index)
    demo._movingRB.set_kinematic_targets(target, indices)


def build_carrier_demo(base_class, runtime, *, is_stopped_event):
    """Reuse the instance-local factory/dispatch/target wrapper, not Poisson scene."""
    cls = build_reference_demo(base_class, runtime, is_stopped_event=is_stopped_event)
    cls.__name__ = 'BoundedMinimalRigidCarrierDemo'
    return cls


def carrier_input_snapshot(target, indices):
    packet = input_snapshot(target, indices)
    packet['metadata']['body_path'] = c.BODY_PATH
    return packet


class CarrierTransferRuntime(SequentialLegacyRuntime):
    def __init__(self, *, execution_case, run_role, **kwargs):
        c.require_case(execution_case)
        if run_role != execution_case:
            raise ValueError('Minimal carrier case and role must match')
        # Compatibility constructor values select the existing NumPy factory
        # and owner fields only. No old scene, target, or initialization claim
        # is reused; every outward packet identifies the new carrier source.
        super().__init__(execution_case='OFF_NUMPY_TARGET', run_role='OFF_NUMPY_TARGET', **kwargs)
        self.execution_case = self.run_role = execution_case
        self._input = carrier_input_snapshot

    def emit(self, row):
        owner = self._seq_owner
        packet = dict(row, case_id=self.execution_case, run_role=self.run_role,
            profile=c.CANDIDATE, source_case_id=c.MINIMAL_RIGID,
            original_r1_qualification=False, original_d1_qualification=False,
            guard_schema=c.GUARD_SCHEMA)
        if owner is not None and owner['python_thread_id'] == threading.get_ident():
            packet.update(legacy_owner_token=owner['owner_token'],
                          legacy_accepted_sequence=owner['accepted_sequence'])
        self._journal(plain(packet))
        if row.get('event') in ('target_before', 'target_return'):
            self._guard()

    def clock(self):
        stamp = ReferenceRuntime.clock(self)
        stamp['dt_s'] = c.H
        return stamp

    def _check_dt(self, dt):
        if type(dt) not in (int, float) or not math.isfinite(dt) or abs(dt - c.H) > c.TIME_TOLERANCE_S:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Callback dt differs from frozen float32 120 Hz')

    def _validate_entry(self, owner):
        observed = plain(self._identity_check())
        owner['observed_identity'] = observed
        if not self._identity_matches(observed):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'PHASE_OR_GENERATION_VIOLATION: Stage or PLAY changed')
        stamp = owner['clock']
        if stamp['pending'] not in (0, 1) or stamp['play_generation'] != 1:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'PHASE_OR_GENERATION_VIOLATION: unpaired entry')
        if self._current is not None:
            previous = self._current['clock']
            if (stamp['phase'] != previous['phase']
                    or any(stamp[key] != previous[key] + 1 for key in ('pre_count', 'post_count'))
                    or abs(stamp['completed_time_s'] - previous['completed_time_s'] - c.H) > c.TIME_TOLERANCE_S
                    or owner['view_identity'] != self._seq_last_view):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'PHASE_OR_GENERATION_VIOLATION: not the next 120 Hz same-phase interval')
        self._check_dt(owner['callback_dt_s'])
        self._guard()

    def _guard(self):
        identity = super()._guard()
        if self.initialization_view_identity is not None and int(self.native.max_shapes) != 1:
            raise ReferenceFailure('VIEW_OR_FRONTEND_NOT_ESTABLISHED', 'Carrier collision shape count changed')
        return identity

    def _initialization_view_ready(self, native, sim):
        self._guard()
        facts = plain(self._source_view_ready(native, sim))
        identity = dict(backend_ordinal=int(sim.device_ordinal), count=int(native.count),
            max_shapes=int(native.max_shapes), valid=bool(sim.is_valid), frontend=type(sim._frontend).__name__,
            prim_paths=list(native.prim_paths), stage_identity=copy.deepcopy(self.identity),
            simulation_view_id=hex(id(sim)), rigid_view_id=hex(id(native)),
            simulation_backend_type=type(sim._backend).__module__ + '.' + type(sim._backend).__name__,
            rigid_backend_type=type(native._backend).__module__ + '.' + type(native._backend).__name__)
        self.initialization_view_identity = plain(identity)
        self.emit(dict(event='initialization_view_identity', evidence=identity, clock=self.clock()))
        if (identity['backend_ordinal'] != -1 or identity['count'] != 1 or identity['max_shapes'] != 1
                or not identity['valid'] or identity['frontend'] != 'FrontendNumpy'
                or identity['prim_paths'] != [c.BODY_PATH] or self.simulation_view_creations != 1
                or self.source_calls['tensor_start'] != 1 or not self.source_tensor_start_returned):
            raise ReferenceFailure('VIEW_OR_FRONTEND_NOT_ESTABLISHED', 'Dedicated NumPy carrier view identity is not established')
        for getter, width in (('get_masses', 1), ('get_coms', 7), ('get_inertias', 9)):
            self._snapshot(native, getter, width, parameter=True)
        expected = dict(get_masses=[c.MASS_KG], get_coms=list(c.COM),
            get_inertias=[c.DIAGONAL_INERTIA[0], 0., 0., 0., c.DIAGONAL_INERTIA[1], 0., 0., 0., c.DIAGONAL_INERTIA[2]])
        for getter, values in expected.items():
            actual = self.native_parameter_packets[getter]['values'][0]
            if any(abs(a - b) > 1e-6 for a, b in zip(actual, values)):
                raise ReferenceFailure('CONFIGURATION_NOT_ESTABLISHED', 'Native carrier parameters differ: ' + getter)
        self.native_parameters_complete = True
        return dict(facts, **identity, native_parameters={key: value['values'] for key, value in self.native_parameter_packets.items()})

    def _initial_actual(self, native, sim):
        pose = self._snapshot(native, 'get_transforms', 7)
        twist = self._snapshot(native, 'get_velocities', 6)
        return dict(source='native_rigid_body_view', body_path=c.BODY_PATH, frame='world',
            meters_per_stage_unit=c.METERS_PER_UNIT, pose_xyzw=pose['values'][0], raw_twist=twist['values'][0],
            metadata=dict(pose=pose['descriptor'], twist=twist['descriptor'],
                pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
                backend_ordinal=int(sim.device_ordinal), reference_point='UNKNOWN',
                position_units='metres from admitted stage contract', velocity_units='UNKNOWN (raw native); no scaling applied'))

    def _read(self, phase):
        self._open()
        self._snapshot_phase = phase
        before = self.clock()
        self.last_read_attempt = dict(phase=phase, before_clock=before, complete=False)
        try:
            sample = plain(raw_evidence(self._initial_actual(self.native, self.sim_view)))
        except BaseException as exc:
            self.emit(dict(event='native_read_exception', phase=phase, before_clock=before,
                after_clock=self.clock(), exception_type=type(exc).__name__, message=str(exc)))
            raise
        sample.update(clock=before, after_clock=self.clock(), identity=copy.deepcopy(self.identity))
        self.last_read_attempt = dict(phase=phase, actual=copy.deepcopy(sample), complete=True)
        self.emit(dict(event='actual_read', phase=phase, actual=sample))
        if before != sample['after_clock']:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Native getters crossed physics')
        self._guard()
        if (sample['source'] != 'native_rigid_body_view' or sample['body_path'] != c.BODY_PATH
                or sample['frame'] != 'world' or sample['meters_per_stage_unit'] != 1.):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Carrier actual source/frame/units differ')
        for field, width in (('pose_xyzw', 7), ('raw_twist', 6)):
            values = sample[field]
            if (type(values) is not list or len(values) != width
                    or any(type(value) not in (float, int) or not math.isfinite(value) for value in values)):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Invalid native carrier ' + field)
        if abs(sum(value * value for value in sample['pose_xyzw'][3:]) - 1.) > 1e-5:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Invalid native quaternion')
        self.last_observed = copy.deepcopy(sample)
        if phase == 'callback_pre_write' and not self.initialization_boundary_reached:
            self.initialization_callback_attempts += 1
            if (self.initialization_callback_attempts != 1 or not self.native_parameters_complete
                    or not self.source_tensor_start_returned
                    or self.source_calls != dict(create=1, tensor_start=1, target=0)):
                raise ReferenceFailure('CONFIGURATION_NOT_ESTABLISHED', 'Fresh carrier initialization prefix differs')
            self._require_match(sample['pose_xyzw'], c.INITIAL_POSE, 'CONFIGURATION_NOT_ESTABLISHED', 'Initial native B0 differs')
            self.endpoint_state_evidence = self._endpoint('initialization_endpoint', sample)
            self.initialization_boundary_reached = True
            self.emit(dict(event='initialization_boundary', actual=sample, endpoint_state_evidence=self.endpoint_state_evidence,
                view_evidence=self.view_evidence, clock=sample['clock']))
        return sample

    @staticmethod
    def _matches(a, b):
        distance, angle = pose_error(a, b)
        return distance <= c.POSITION_TOLERANCE_M and angle <= c.ROTATION_TOLERANCE_RAD

    def callback(self, demo, dt, original_target):
        self._guard()
        if self.native is None or self.source_calls['tensor_start'] != 1:
            raise ReferenceFailure('VIEW_OR_FRONTEND_NOT_ESTABLISHED', 'Carrier tensor initialization incomplete')
        self.protocol_callback_attempts += 1
        index = self.protocol_callback_attempts
        sample = self._read('callback_pre_write')
        self.last_observed_callback = index
        stamp = sample['clock']
        if index > 6 or stamp['pending'] not in (0, 1):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Invalid carrier callback or phase')
        if self._phase is None:
            if self.expected_phase is not None and stamp['phase'] != self.expected_phase:
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Carrier actual phase differs from explicit expectation')
            self._phase, self._initial_post = stamp['phase'], stamp['post_count']
            if self._initial_post > 4:
                raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE', 'Carrier initialization exceeded four completed steps')
            self._require_match(sample['pose_xyzw'], c.INITIAL_POSE, 'CONFIGURATION_NOT_ESTABLISHED', 'Initial native B0 differs')
        else:
            previous = self._current['clock']
            if (stamp['phase'] != self._phase
                    or any(stamp[key] != previous[key] + 1 for key in ('pre_count', 'post_count'))
                    or abs(stamp['completed_time_s'] - previous['completed_time_s'] - c.H) > c.TIME_TOLERANCE_S):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Not exactly one same-phase carrier physics interval')
            expected = self.submitted_inputs[min(index - 2, 2)]['target'][0]
            previous_reference = c.INITIAL_BUFFER_POSE if index == 2 else self.submitted_inputs[min(index - 3, 2)]['target'][0]
            evidence = dict(event='interval_evidence', callback=index, previous_clock=previous, observed_clock=stamp,
                observed_pose_xyzw=sample['pose_xyzw'], submitted_target_xyzw=expected, raw_native_twist=sample['raw_twist'],
                fd_linear_mps=[(b - a) / c.H for a, b in zip(self._current['pose_xyzw'][:3], sample['pose_xyzw'][:3])],
                reference_linear_mps=[(b - a) / c.H for a, b in zip(previous_reference[:3], expected[:3])],
                pose_error_stage_rad=list(pose_error(sample['pose_xyzw'], expected)), velocity_phase='UNKNOWN')
            self.interval_evidence.append(copy.deepcopy(evidence))
            self.measured_intervals += 1
            self.emit(evidence)
            self._require_match(sample['pose_xyzw'], expected, 'TARGET_POSE_RESPONSE_MISMATCH', 'Next-callback target pose mismatch')
            if index <= 4:
                if self._matches(sample['pose_xyzw'], self._current['pose_xyzw']):
                    raise ReferenceFailure('TARGET_POSE_RESPONSE_MISMATCH', 'No distinguishable carrier target response')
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
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Frozen target generator did not submit exactly once')
        elif index == 6:
            self.seal()

    def submit(self, target, indices):
        self._guard()
        index = self.protocol_callbacks
        if not 1 <= index <= 3 or self.target_attempts >= 3 or self._source_target_for_callback:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Unexpected carrier target invocation')
        source_packet = plain(self._input(target, indices))
        self.emit(dict(event='source_input', callback=index, packet=source_packet, clock=self.clock()))
        submitted = plain(self._input(target, indices))
        for packet in (source_packet, submitted):
            target_meta, index_meta = packet['metadata']['target'], packet['metadata']['indices']
            if (packet['target'] != [c.target_pose(index)] or packet['indices'] != [0]
                    or target_meta['dtype'] != 'float32' or target_meta['shape'] != [1, 7]
                    or index_meta['dtype'] != 'uint32' or index_meta['shape'] != [1]
                    or any(meta['device'] != 'cpu' or not meta['contiguous'] for meta in (target_meta, index_meta))):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Carrier buffer differs from frozen NumPy float32/uint32 target')
        self.emit(dict(event='target_before', callback=index, source_input=source_packet, submitted_input=submitted,
            source_double_x_stage=c.REQUESTED_X[index - 1], quantization_error_stage=c.TARGET_X[index - 1] - c.REQUESTED_X[index - 1],
            pre_actual=self._current, clock=self.clock()))
        self._open()
        before = self.clock()
        self.target_attempts += 1
        self._source_target_for_callback += 1
        try:
            returned = self.native.set_kinematic_targets(target, indices)
        except BaseException as exc:
            self.emit(dict(event='target_exception', callback=index, before_clock=before,
                after_clock=self.clock(), exception_type=type(exc).__name__, message=str(exc)))
            raise ReferenceFailure('TARGET_API_REJECTED', str(exc)) from exc
        self.target_returns += 1
        self.emit(dict(event='target_return', callback=index, returned=returned, before_clock=before, after_clock=self.clock()))
        if self.clock() != before:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Carrier target setter crossed physics')
        self._native_error_check()
        self._open()
        if returned is False:
            raise ReferenceFailure('TARGET_API_REJECTED', 'Carrier target API returned false')
        self.submitted_inputs.append(copy.deepcopy(submitted))
        immediate = self._read('target_immediate')
        if immediate['clock'] != self._current['clock']:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Immediate carrier read has a different clock')
        self._require_match(immediate['pose_xyzw'], self._current['pose_xyzw'],
                            'TARGET_POSE_RESPONSE_MISMATCH', 'Immediate relocation or echo')
        return returned

    def summary(self):
        result = super().summary()
        if result['first_failure'] is None and result['probe_evidence_complete']:
            result['status'] = c.PASS
        result.update(profile=c.CANDIDATE, source_case_id=c.MINIMAL_RIGID,
            transfer_contract=c.protocol_manifest(), geometry_contract=c.geometry_contract(),
            backend_contract=c.backend_contract(), parameter_contract=c.parameter_contract(),
            parameter_contract_sha256=c.parameter_hash(), current_fresh_initialization_required=True,
            minimal_carrier_configuration_established=bool(self.initialization_boundary_reached
                and self.native_parameters_complete), mounted_cr12_backend_admission='NOT_RUN',
            cr12_full_transport_qualified=False)
        return plain(result)

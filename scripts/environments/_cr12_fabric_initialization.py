"""Zero-target initialization endpoint over the existing Poisson observer.

Only the supplied installed demo creates its original NumPy views.  This module
does not import Kit, create a view, advance physics, or submit a motion target.
"""
from __future__ import annotations

import copy
import math

from _cr12_carrier_reference_runtime import (
    BODY_PATH, INITIAL_POSE, ReferenceFailure, ReferenceRuntime, array_snapshot, plain,
)
from _cr12_fabric_intervention_contract import ENDPOINT, LIMITS, require_role


REACHED = 'INITIALIZATION_BOUNDARY_REACHED'
NOT_REACHED = 'INITIALIZATION_BOUNDARY_NOT_REACHED'


class InitializationRuntime(ReferenceRuntime):
    """Keep original initialization; intercept before source target generation."""

    def __init__(self, *, run_role, journal, request_stop, identity, native_error_check,
                 view_ready, endpoint_state_check, identity_check, execution_case=None):
        self.execution_case = execution_case
        if execution_case is None:
            self.run_role = require_role(run_role)
        else:
            from _cr12_fabric_off_execution_contract import INIT, require_case
            if require_case(execution_case) != INIT or run_role != execution_case:
                raise ValueError('Initialization execution opt-in requires matching OFF_INIT_CONFIRM role')
            self.run_role = execution_case
        for hook in (native_error_check, view_ready, endpoint_state_check, identity_check):
            if not callable(hook):
                raise TypeError('Initialization identity/error/state hooks are required')
        self._source_view_ready = view_ready
        self._endpoint_state_check = endpoint_state_check
        self._identity_check = identity_check
        self.target_policy_closed = True
        self.blocked_target_invocations = 0
        self.initialization_callback_attempts = 0
        self.initialization_boundary_reached = False
        self.source_tensor_start_returned = False
        self.native_parameter_packets = {}
        self.native_parameters_complete = False
        self.endpoint_state_evidence = None
        self.initialization_view_identity = None
        super().__init__(case_id='R1', journal=journal, request_stop=request_stop,
            identity=identity, native_error_check=native_error_check,
            view_ready=self._initialization_view_ready, snapshot_actual=self._initial_actual)

    def emit(self, row):
        row = dict(row, run_role=self.run_role, independent_initialization=True)
        if self.execution_case is None:
            super().emit(row)
        else:
            from _cr12_fabric_off_execution_contract import CANDIDATE
            # Keep internal case_id=R1: the original factory uses it for NumPy.
            self._journal(plain(dict(row, case_id=self.execution_case, profile=CANDIDATE,
                source_case_id='R1', original_r1_qualification=False, original_d1_qualification=False)))

    def _guard(self):
        self._open()
        self._native_error_check()
        if not self._armed or self._stopped or not self._legacy_busy:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Native initialization read is outside original legacy callback')
        observed = plain(self._identity_check())
        keys = ('stage', 'stage_id', 'scene', 'generation')
        if (any(key not in self.identity or observed.get(key) != self.identity[key] for key in keys)
                or self.identity['generation'] != 1 or self.identity['scene'] != '/World/physicsScene'):
            self.emit(dict(event='initialization_identity_rejected', expected=self.identity, observed=observed))
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Original Stage/scene generation changed or is unknown')
        if self.clock()['pending'] not in (0, 1):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED', 'Unpaired initialization clock')
        frozen = self.initialization_view_identity
        if self.execution_case is not None and frozen is not None:
            view = dict(simulation_view_id=hex(id(self.sim_view)), rigid_view_id=hex(id(self.native)),
                backend_ordinal=int(self.sim_view.device_ordinal), count=int(self.native.count),
                valid=bool(self.sim_view.is_valid), frontend=type(self.sim_view._frontend).__name__,
                prim_paths=list(self.native.prim_paths))
            if any(view[key] != frozen[key] for key in view):
                self.emit(dict(event='execution_view_identity_rejected', expected=frozen,
                               observed=view, clock=self.clock()))
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                       'Original NumPy view identity changed')
        return observed

    def operation(self, name, callback):
        self._guard()
        value, before = super().operation(name, callback)
        self._guard()
        if name == 'source_tensor_start':
            self.source_tensor_start_returned = True
            self.emit(dict(event='source_tensor_start_return', before_clock=before,
                after_clock=self.clock(), source_calls=copy.deepcopy(self.source_calls)))
        return value, before

    @staticmethod
    def _validate_packet(packet, width):
        descriptor = packet.get('descriptor', {})
        values = packet.get('values')
        if (descriptor.get('shape') != [1, width] or descriptor.get('dtype') != 'float32'
                or not descriptor.get('type', '').startswith('numpy.')
                or descriptor.get('device') != 'cpu' or descriptor.get('device_ordinal') != -1
                or descriptor.get('cpu_copy_from_cuda') is not False
                or type(values) is not list or len(values) != 1
                or type(values[0]) is not list or len(values[0]) != width
                or any(type(value) not in (float, int) or not math.isfinite(value) for value in values[0])):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Original NumPy native buffer shape/type/finite values are not established')

    def _snapshot(self, native, getter, width, *, parameter=False):
        identity = self._guard()
        before = self.clock()
        packet = array_snapshot(getattr(native, getter)())
        row = dict(event='native_parameter' if parameter else 'native_getter_partial',
            getter=getter, packet=packet, before_clock=before, after_clock=self.clock(),
            identity=identity, phase=getattr(self, '_snapshot_phase', 'initialization_zero_target'))
        # Store and write the acquired raw prefix before clock or numeric assertions.
        if parameter:
            self.native_parameter_packets[getter] = copy.deepcopy(packet)
        self.last_read_attempt = plain(row)
        self.emit(row)
        if before != row['after_clock']:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Native initialization field getter crossed a physics event')
        self._guard()
        self._validate_packet(packet, width)
        return packet

    def _initialization_view_ready(self, native, sim):
        self._guard()
        facts = plain(self._source_view_ready(native, sim))
        identity = dict(backend_ordinal=int(sim.device_ordinal), count=int(native.count),
            valid=bool(sim.is_valid), frontend=type(sim._frontend).__name__,
            prim_paths=list(native.prim_paths), stage_identity=copy.deepcopy(self.identity),
            simulation_view_id=hex(id(sim)), rigid_view_id=hex(id(native)),
            simulation_backend_type=type(sim._backend).__module__+'.'+type(sim._backend).__name__,
            rigid_backend_type=type(native._backend).__module__+'.'+type(native._backend).__name__)
        self.initialization_view_identity = plain(identity)
        self.emit(dict(event='initialization_view_identity', evidence=identity, clock=self.clock()))
        if (identity['backend_ordinal'] != -1 or identity['count'] != 1 or not identity['valid']
                or identity['frontend'] != 'FrontendNumpy' or identity['prim_paths'] != [BODY_PATH]
                or self.simulation_view_creations != 1 or self.source_calls['tensor_start'] != 1
                or not self.source_tensor_start_returned):
            raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED',
                                   'Original NumPy MovingBody view identity is not established')
        for getter, width in (('get_masses', 1), ('get_coms', 7), ('get_inertias', 9)):
            self._snapshot(native, getter, width, parameter=True)
        self.native_parameters_complete = True
        return dict(facts, **identity, native_parameters={key: value['values']
            for key, value in self.native_parameter_packets.items()})

    def _initial_actual(self, native, sim):
        pose = self._snapshot(native, 'get_transforms', 7)
        twist = self._snapshot(native, 'get_velocities', 6)
        return dict(source='native_rigid_body_view', body_path=BODY_PATH, frame='world',
            meters_per_stage_unit=.01, pose_xyzw=pose['values'][0], raw_twist=twist['values'][0],
            metadata=dict(pose=pose['descriptor'], twist=twist['descriptor'],
                pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
                backend_ordinal=int(sim.device_ordinal), reference_point='UNKNOWN',
                position_units='source stage-coordinate contract; initial B0 must qualify',
                velocity_units='UNKNOWN (raw native); no scaling applied'))

    def callback(self, demo, dt, original_target):
        # The original target callable is intentionally never invoked.
        self.finish_initialization(demo, dt)

    def finish_initialization(self, demo, dt):
        self._guard()
        self._check_dt(dt)
        self.initialization_callback_attempts += 1
        if (self.initialization_callback_attempts != 1 or self.native is None or self.sim_view is None
                or self.source_calls != dict(create=1, tensor_start=1, target=0)
                or not self.source_tensor_start_returned or not self.native_parameters_complete):
            raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED',
                                   'Original initialization did not complete exactly once')
        sample = self._read('initialization_zero_target')
        self.last_observed_callback = 1
        stamp = sample['clock']
        if stamp['post_count'] > LIMITS['init_physics']:
            raise ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE', 'Initialization completed-event limit exceeded')
        self._require_match(sample['pose_xyzw'], INITIAL_POSE,
                            'REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Initial native pose differs')
        endpoint = (self._endpoint_state_check if self.execution_case is None else
                    lambda: self._endpoint_state_check(phase='initialization_endpoint'))
        state, state_clock = self.operation('initialization_endpoint_state', endpoint)
        self.endpoint_state_evidence = plain(state)
        self.emit(dict(event='initialization_endpoint_state', evidence=self.endpoint_state_evidence,
                       clock=state_clock))
        if state_clock != stamp:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Endpoint configuration and initial sample crossed physics')
        self._guard()
        self._phase = stamp['phase']
        self._initial_post = stamp['post_count']
        self._current = self.last_accepted = copy.deepcopy(sample)
        self.emit(dict(event='initialization_boundary', endpoint=ENDPOINT, actual=sample,
            view_evidence=self.view_evidence, endpoint_state_evidence=self.endpoint_state_evidence, clock=stamp))
        self.initialization_boundary_reached = True
        self.seal()

    def submit(self, target, indices):
        self.blocked_target_invocations += 1
        error = ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                 'Motion target policy is permanently closed for initialization diagnosis')
        self.fail(error, where='zero_target_policy')
        raise error

    def _physics(self, kind, dt):
        super()._physics(kind, dt)
        counts = self.physics_counts()
        if (counts['started'] > LIMITS['total_physics'] or counts['completed'] > LIMITS['total_physics']
                or counts['initialization_completed'] > LIMITS['init_physics']
                or counts['drain_completed'] > LIMITS['drain_physics']):
            self.fail(ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE',
                'Independent initialization physics boundary exceeded'), where='initialization_physics_'+kind)

    def summary(self):
        summary = super().summary()
        complete = (self.initialization_boundary_reached and self.first_failure is None
            and self.target_attempts == self.target_returns == self.blocked_target_invocations == 0
            and self.source_calls == dict(create=1, tensor_start=1, target=0)
            and self.simulation_view_creations == 1 and self.native_parameters_complete)
        summary.update(run_role=self.run_role, endpoint=ENDPOINT,
            status=REACHED if complete else (self.first_failure['category'] if self.first_failure else NOT_REACHED),
            initialization_status=REACHED if complete else NOT_REACHED,
            initialization_boundary_reached=self.initialization_boundary_reached,
            initialization_callback_attempts=self.initialization_callback_attempts,
            source_tensor_start_returned=self.source_tensor_start_returned,
            target_policy_closed=True, blocked_target_invocations=self.blocked_target_invocations,
            native_parameters_complete=self.native_parameters_complete,
            native_parameter_packets=copy.deepcopy(self.native_parameter_packets),
            initialization_view_identity=copy.deepcopy(self.initialization_view_identity),
            endpoint_state_evidence=copy.deepcopy(self.endpoint_state_evidence),
            original_r1_qualified=False, d1_qualified=False, probe_evidence_complete=complete,
            phase_contract_observed=complete, velocity_phase='INITIAL_STATIC_SAMPLE_NO_MOTION_CLAIM')
        if self.execution_case is not None:
            from _cr12_fabric_off_execution_contract import CANDIDATE
            summary.update(case_id=self.execution_case, profile=CANDIDATE, source_case_id='R1',
                original_r1_qualification=False, original_d1_qualification=False)
        return plain(summary)

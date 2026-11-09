"""Opt-in Fabric-off observer over the unchanged original six-callback protocol.

No Kit import, view factory, target formula or physics-driving loop lives here.
The installed source still creates the one NumPy view and all three targets.
"""
from __future__ import annotations

import copy

from _cr12_carrier_reference_runtime import INITIAL_POSE, ReferenceFailure, ReferenceRuntime, plain
from _cr12_fabric_initialization import InitializationRuntime, REACHED, NOT_REACHED
from _cr12_fabric_off_execution_contract import CANDIDATE, TARGET, require_case


class FabricOffTargetRuntime(InitializationRuntime):
    """Reuse initialization read guards and the original ReferenceRuntime protocol."""

    def __init__(self, *, execution_case, run_role, journal, request_stop, identity,
                 native_error_check, view_ready, identity_check, endpoint_state_check,
                 expected_phase=None):
        if require_case(execution_case) != TARGET or run_role != execution_case:
            raise ValueError('Target opt-in requires matching OFF_NUMPY_TARGET case and role')
        for hook in (native_error_check, view_ready, identity_check, endpoint_state_check):
            if not callable(hook):
                raise TypeError('Native identity/error/state hooks are required')
        self.execution_case = self.run_role = execution_case
        self._source_view_ready = view_ready
        self._identity_check = identity_check
        self._endpoint_state_check = endpoint_state_check
        self.source_tensor_start_returned = False
        self.native_parameter_packets = {}
        self.native_parameters_complete = False
        self.initialization_view_identity = None
        self.initialization_boundary_reached = False
        self.initialization_callback_attempts = 0
        self.endpoint_state_evidence = None
        self.execution_endpoint_state_evidence = None
        self._endpoint_checked = False
        self._snapshot_phase = 'initialization_parameters'
        # Internal R1 selects original NumPy buffers; outward case is independent.
        ReferenceRuntime.__init__(self, case_id='R1', journal=journal,
            request_stop=request_stop, identity=identity, native_error_check=native_error_check,
            view_ready=self._initialization_view_ready, snapshot_actual=self._initial_actual,
            expected_phase=expected_phase)

    def emit(self, row):
        self._journal(plain(dict(row, case_id=self.execution_case, run_role=self.run_role,
            profile=CANDIDATE, source_case_id='R1', original_r1_qualification=False,
            original_d1_qualification=False)))
        # The formal setter calls emit immediately before/after the native API.
        # Guard after the durable raw record, including mutations during writing.
        if row.get('event') in ('target_before', 'target_return'):
            self._guard()

    def _endpoint(self, phase, sample):
        state, stamp = self.operation(phase+'_state',
            lambda: self._endpoint_state_check(phase=phase))
        copied = plain(state)
        self.emit(dict(event=phase+'_state', evidence=copied, clock=stamp))
        if stamp != sample['clock']:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED',
                                   'Endpoint configuration and native sample crossed physics')
        return copied

    def _read(self, phase):
        self._snapshot_phase = phase
        sample = ReferenceRuntime._read(self, phase)
        if phase == 'callback_pre_write' and not self.initialization_boundary_reached:
            self.initialization_callback_attempts += 1
            if (self.initialization_callback_attempts != 1 or not self.native_parameters_complete
                    or not self.source_tensor_start_returned
                    or self.source_calls != dict(create=1, tensor_start=1, target=0)):
                raise ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED',
                                       'Original initialization prefix differs')
            self._require_match(sample['pose_xyzw'], INITIAL_POSE,
                                'REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'Initial native pose differs')
            self.endpoint_state_evidence = self._endpoint('initialization_endpoint', sample)
            self.initialization_boundary_reached = True
            self.emit(dict(event='initialization_boundary', actual=sample,
                endpoint_state_evidence=self.endpoint_state_evidence,
                view_evidence=self.view_evidence, clock=sample['clock']))
        return sample

    def callback(self, demo, dt, original_target):
        self._guard()
        return ReferenceRuntime.callback(self, demo, dt, original_target)

    def submit(self, target, indices):
        self._guard()
        return ReferenceRuntime.submit(self, target, indices)

    def _physics(self, kind, dt):
        # Target case retains original 13 total / 4 init / 4 drain bounds.
        return ReferenceRuntime._physics(self, kind, dt)

    def seal(self):
        if not self._seal_started and self.first_failure is None and self.protocol_callbacks == 6:
            self.execution_endpoint_state_evidence = self._endpoint('execution_endpoint', self._current)
            self._endpoint_checked = True
        return ReferenceRuntime.seal(self)

    def summary(self):
        result = ReferenceRuntime.summary(self)
        complete = bool(result['probe_evidence_complete'] and self.initialization_boundary_reached
                        and self.native_parameters_complete and self._endpoint_checked)
        result.update(case_id=self.execution_case, run_role=self.run_role, profile=CANDIDATE,
            source_case_id='R1', original_r1_qualification=False, original_d1_qualification=False,
            original_r1_qualified=False, d1_qualified=False,
            initialization_status=REACHED if self.initialization_boundary_reached else NOT_REACHED,
            initialization_boundary_reached=self.initialization_boundary_reached,
            initialization_callback_attempts=self.initialization_callback_attempts,
            source_tensor_start_returned=self.source_tensor_start_returned,
            native_parameters_complete=self.native_parameters_complete,
            native_parameter_packets=copy.deepcopy(self.native_parameter_packets),
            initialization_view_identity=copy.deepcopy(self.initialization_view_identity),
            endpoint_state_evidence=copy.deepcopy(self.endpoint_state_evidence),
            execution_endpoint_state_evidence=copy.deepcopy(self.execution_endpoint_state_evidence),
            execution_endpoint_checked=self._endpoint_checked,
            probe_evidence_complete=complete, phase_contract_observed=complete,
            velocity_phase='UNKNOWN')
        return plain(result)

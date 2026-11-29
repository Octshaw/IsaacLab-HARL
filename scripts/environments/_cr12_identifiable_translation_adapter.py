"""Explicit carrier-only mutation port; all articulation control stays read-only."""
from __future__ import annotations

import copy
import numpy as np

import _cr12_pose_control as pc
from _cr12_identifiable_translation_contract import freeze_targets
from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter
from _cr12_mounted_numpy_adapter import MountedNumpyAdapter, MountedAdapterError


class LatestRecord:
    """Count and latest record only; the durable journal owns complete history."""
    def __init__(self):
        self.count = 0
        self.latest = None

    def append(self, row):
        self.count += 1
        self.latest = row

    def __len__(self):
        return self.count

    def __getitem__(self, index):
        if index != -1 or self.latest is None:
            raise IndexError('Only the current record is retained in the execution process')
        return self.latest


class ActualOnlyController(pc.CommandIntegrator):
    def propose(self, *args, **kwargs):
        raise MountedAdapterError('Identifiable translation forbids joint command proposals')

    def commit(self, *args, **kwargs):
        raise MountedAdapterError('Identifiable translation forbids joint command commits')


class IdentifiableTranslationNumpyAdapter(DriveEvidenceNumpyAdapter):
    """One existing NumPy view, with one scoped carrier target forwarding port."""
    def __init__(self, *args, sample_limit=95, compact_evidence=True, motion_profile=None, **kwargs):
        if sample_limit != 95 or compact_evidence is not True:
            raise ValueError('Translation requires the explicit compact 95-sample maximum')
        # Do not expand the old adapter's public profile acceptance.
        super().__init__(*args, sample_limit=4, compact_evidence=True, **kwargs)
        self.motion_profile = motion_profile
        self.sample_limit = 95
        self.drive_target_samples = LatestRecord()
        self.contact_samples = LatestRecord()
        self.frozen_targets = None
        self._carrier_scope = None
        self.carrier_submit_attempts = self.carrier_submit_returns = 0

    def start_controller(self, sample):
        self._validate_sample(sample)
        if self.controller is not None:
            self._reject('Controller must be initialized once at the first fresh sample')
        from _cr12_demo_spec import motion_for
        self.controller = ActualOnlyController(sample['q'],
            actual_speed_limit=getattr(self.configuration,'ACTUAL_JOINT_SPEED_LIMIT',.25),
            limits=self.parameter_admission['joints']['get_dof_limits'],
            profile=motion_for(self.candidate_profile) if getattr(self,'motion_profile',None) is None else self.motion_profile)
        self._controller_id = id(self.controller)
        self._initial_anchor = self.controller.initial_q.copy()
        self._trust = self.controller.trust_radians.copy()
        self._readiness_state = self.controller_state()
        self._ready_clock = None
        self.controller.check_actual(sample['q'], sample['dq'])
        self._emit(dict(event='mounted_readiness_controller_created', clock=list(sample['clock']),
            state=self.controller_state()))

    def controller_state(self):
        value=super().controller_state()
        if value is not None and self.controller.profile.trust_policy==pc.NO_INITIAL_ANCHOR_BOX:
            value.update(profile=self.controller.profile.name,trust_policy=self.controller.profile.trust_policy)
        return value

    def check_passive(self, sample):
        self._validate_sample(sample)
        forbidden = [key for key in self.calls if ('.set_' in key or '.write_' in key or '.apply_' in key)
            and key != 'carrier.set_kinematic_targets_hook']
        if (self.controller_state() != self._readiness_state or self.q_ref is not None
                or self.hold_submissions or self._reference_bytes is not None or forbidden):
            self._reject('Authored-target controller continuity or forbidden-write contract changed')
        self.controller.check_actual(sample['q'], sample['dq'])
        return self.controller_state()

    def _call(self, scope, api, operation, *, array=False):
        if scope == 'carrier' and api == 'set_kinematic_targets_hook':
            if self._carrier_scope is None or self.setter_hook is None or array:
                self._reject('Carrier mutation requires the runtime-owned one-use submission scope')
            if self._carrier_scope['used']:
                self._reject('Carrier submission scope was already consumed')
            self._carrier_scope['used'] = True
            # Preserve the original identity/clock checks and exception evidence.
            return MountedNumpyAdapter._call(self, scope, api, operation, array=False)
        return super()._call(scope, api, operation, array=array)

    def submit_carrier_target(self, target, indices):
        self._guard()
        if self._carrier_scope is not None or not callable(self.setter_hook):
            self._reject('Carrier submission scope is unavailable or reentrant')
        if (not isinstance(target, np.ndarray) or target.shape != (1, 7) or target.dtype != np.float32
                or not target.flags.c_contiguous or not np.isfinite(target).all()
                or not isinstance(indices, np.ndarray) or indices.shape != (1,) or indices.dtype != np.uint32
                or not indices.flags.c_contiguous or indices.tolist() != [0]):
            self._reject('Carrier actual arguments must be contiguous float32[1,7] and uint32[1]')
        self._carrier_scope = dict(target=target, indices=indices, used=False)
        self.carrier_submit_attempts += 1
        try:
            returned = self.carrier.view.set_kinematic_targets(target, indices)
            self.carrier_submit_returns += 1
            return returned
        finally:
            self._carrier_scope = None

    def capture_drive_targets(self, sample, source_snapshot=None):
        row = super().capture_drive_targets(sample, source_snapshot=source_snapshot)
        # Use the copied actual getter packets, never a literal historical zero.
        if row['comparison']['status'] != 'SAMPLED_NATIVE_TARGETS_MATCH_SOURCE':
            self._reject('Fresh native arm targets do not exactly match the admitted source')
        frozen = freeze_targets(row)
        if self.frozen_targets is None:
            self.frozen_targets = frozen
            self._emit(dict(event='identifiable_translation_arm_targets_frozen',
                evidence=copy.deepcopy(frozen), clock=list(sample['clock'])))
        elif frozen != self.frozen_targets:
            self._reject('Previously frozen native arm target identity or values changed')
        return row

    def summary(self, *, compact=False):
        if not compact:
            raise MountedAdapterError('Translation execution summaries must use compact cached evidence')
        value = dict(initialized=self.initialized, identity=copy.deepcopy(self.identity),
            first_failure=copy.deepcopy(self.first_failure), calls=dict(self.calls),
            q_ref=None, hold_submissions=self.hold_submissions,
            controller_generation=None if self.controller is None else self.controller.generation,
            readiness_controller=self.controller_state(),
            carrier_submit_attempts=self.carrier_submit_attempts,
            carrier_submit_returns=self.carrier_submit_returns,
            frozen_targets_ref='identifiable_translation_arm_targets_frozen')
        return value

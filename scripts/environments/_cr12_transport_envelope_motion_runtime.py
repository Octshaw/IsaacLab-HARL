"""One actual-envelope protected NAV720/PARK120 composition, no physics loop."""
from __future__ import annotations

import copy
import hashlib
import json

import numpy as np

import _cr12_mobile_base_profile as mobile
import _cr12_pose_control as pc
from _cr12_mobile_base import MechanismWindow, BaseHoldMonitor
from _cr12_mobile_native import RootMotionWriter, THRESHOLDS
from _cr12_native_time import NativeClockContract
from _cr12_runtime_support import DriveCheckError
from _cr12_transport_envelope_runtime import EnvelopeHoldControl, _plain
from _cr12_transport_envelope_motion_profile import validate_profile_manifest
from _cr12_transport_envelope_contract import candidate_manifest
from _cr12_transport_path import CircleFootprint


def _digest_json(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


class EnvelopeMotionControl(EnvelopeHoldControl):
    """Reuse actual admission, frozen reference, command and recording seams.

    The old zero-q moving constructor and swept certificate are never called.
    Shared monitors explicitly keep root qualification and use the new actual
    envelope checks for joints. Only the Host advances physics.
    """
    MAX_TICKS = 840
    RAW_NAME = 'transport_envelope_motion_ticks.jsonl'
    ADMITTED_PHASE = 'NAVIGATING'

    def __init__(self, context, mobile_manifest, runtime_manifest, *, provider=None, camera_pose_reader=None):
        self.clock_contract = None
        self.prepared_root = None
        self.reference_sample = None
        self.scene_scope = self.path_admission = None
        self.scene_scope_digest = self.path_digest = None
        self.window_result = self.hold_result = None
        self.navigation_complete = self.parking_complete = False
        super().__init__(context, mobile_manifest, runtime_manifest,
                         provider=provider, camera_pose_reader=camera_pose_reader)
        self.window = MechanismWindow(self.plan, use_actual_envelope=True)
        self.hold = BaseHoldMonitor(self.plan, use_actual_envelope=True, clock_contract=self.clock_contract)
        self.window_result = self.window.observe(0, self.actual['root_pose'], self.actual['q'])

    def _validate_runtime_manifest(self, value):
        validate_profile_manifest(value)

    def _make_writer(self):
        self.clock_contract = NativeClockContract(tuple(self.session.baseline), max_business_ticks=self.MAX_TICKS)
        return RootMotionWriter(self.provider, clock_contract=self.clock_contract)

    def _clock_matches(self, clock, business_step):
        self.clock_contract.evidence(clock, business_step)
        return True

    @property
    def transport_active(self):
        return self.phase in ('NAVIGATING', 'PARK', 'WINDOW_COMPLETE')

    @property
    def window_complete(self):
        return (self.failure is None and self.phase == 'WINDOW_COMPLETE'
            and self.last_fully_guarded_tick == self.MAX_TICKS and self.navigation_ticks == 720
            and self.hold_ticks == 120 and self.hold.reached and self.hold.samples == 121
            and self.navigation_complete and self.parking_complete and self.writer.write_calls == 720)

    def _admission_guard(self, sample):
        scope = copy.deepcopy(self.context.run.get('envelope_motion_scene_scope'))
        path = copy.deepcopy(self.context.run.get('envelope_motion_path_admission'))
        if not isinstance(scope, dict) or not isinstance(path, dict):
            raise DriveCheckError('envelope_motion_scene', 'Current observed scene/path admission is required')
        payload = dict(scope);revision = payload.pop('scene_identity_sha256', None)
        bounds = candidate_manifest()['bounds_B_m']
        footprint = CircleFootprint(tuple(bounds['lower']), tuple(bounds['upper']),
            source='frozen strict_body_xy visual union collision; agv origin circle').diagnostics()
        expected_route = [[mobile.START_POSE[0], mobile.START_POSE[1], mobile.START_POSE[3]],
                          [mobile.END_POSE[0], mobile.END_POSE[1], mobile.END_POSE[3]]]
        if (scope.get('status') != 'SCENE_SCOPE_CONFIRMED' or revision != _digest_json(payload)
                or scope.get('robot_root') != '/World/CR12' or scope.get('robot_count') != 1
                or not scope.get('robot_colliders') or scope.get('external_obstacle_colliders') != []
                or scope.get('support_ground') != '/World/Ground/CollisionPlane'
                or scope.get('clock') != list(sample['clock']) or scope.get('scene_mutation_performed') is not False
                or path.get('status') != 'PATH_ADMITTED' or path.get('path_admitted') is not True
                or path.get('map_revision') != revision or path.get('waypoints_xy_yaw') != expected_route
                or path.get('footprint') != footprint or path.get('empty_scene_declared') is not True
                or path.get('checked_segments') != 1 or path.get('blockers') != []):
            raise DriveCheckError('envelope_motion_scene', 'Scene/path identity differs from the frozen single free-scene route')
        self.plan.validate_root_tracking(sample['root_pose'], 0)
        self.scene_scope, self.path_admission = scope, path
        self.scene_scope_digest, self.path_digest = _digest_json(scope), _digest_json(path)

    def _target_guard(self):
        super()._target_guard()
        if self.scene_scope_digest is not None and (
                _digest_json(self.context.run.get('envelope_motion_scene_scope')) != self.scene_scope_digest
                or _digest_json(self.context.run.get('envelope_motion_path_admission')) != self.path_digest):
            raise DriveCheckError('envelope_motion_scene', 'Admitted route/scene evidence changed after the claim')

    def _interval(self, sample, current):
        next_tick = self.session.index+1
        command = self.plan.sample(next_tick)['root_pose'] if next_tick <= 720 else None
        return self.geometry.interval(sample['q'], sample['root_pose'], current,
                                      root_command=command, native_motion=True)

    def prepare_tick(self):
        if self.phase == 'NAVIGATING' and self.navigation_ticks >= 120 and not (
                self.window.passed and self.writer.mechanism_window is not None
                and self.writer.mechanism_window['completed']):
            raise DriveCheckError('mobile_mechanism', 'The full first120 mechanism must pass before route continuation')
        if self.session.index >= 840:
            raise DriveCheckError('envelope_budget', 'Motion diagnostic ends at exactly 840 business ticks')
        super().prepare_tick()
        next_tick = self.session.index+1
        if self.phase == 'NAVIGATING':
            if next_tick > 720 or next_tick != self.navigation_ticks+1:
                raise DriveCheckError('envelope_budget', 'NAV command index must be the frozen 1..720 schedule')
            self.reference_sample = self.plan.sample(next_tick)
            self.prepared_root = self.writer.prepare(self.reference_sample['root_pose'],
                reference_twist_w=np.r_[self.reference_sample['link_linear_velocity_world'],
                                       self.reference_sample['angular_velocity_world']], navigation_tick=next_tick)
        elif self.phase == 'PARK':
            if self.navigation_ticks != 720 or self.writer.write_calls != 720 or self.prepared_root is not None:
                raise DriveCheckError('envelope_root_write', 'PARK follows NAV720 with no further root command')
            self.reference_sample = self.plan.sample(720)
        else:
            raise DriveCheckError('envelope_phase', 'Only NAV and PARK can prepare a controlled tick')

    def submit_root(self):
        self._controller_guard(self.generation_at_freeze+self.session.index+1)
        self.check_counts['command_commit'] += 1
        if self.phase == 'NAVIGATING':
            if self.prepared_root is None or self.writer.write_calls >= 720:
                raise DriveCheckError('envelope_root_write', 'NAV requires one owned prepared root pose')
            self.writer.submit(self.prepared_root)
        elif self.phase != 'PARK' or self.writer.pending is not None or self.writer.write_calls != 720:
            raise DriveCheckError('envelope_root_write', 'PARK forbids pending or additional root writes')

    def observe_physics(self):
        previous = self.actual
        phase = self.phase
        try:
            result = (self.writer.observe() if phase == 'NAVIGATING' else
                      self.writer.observe_hold(self.plan.sample(720)['root_pose']))
            self.actual = result['sample']
            self.pending_row = copy.deepcopy(result['record'])
            self._assert_sample(self.actual, business_step=self.session.index+1)
            self.post_envelope = self.geometry.check(self.actual['q'], self.actual['root_pose'])
            self.check_counts['post_envelope'] += 1
            if phase == 'NAVIGATING':
                self.navigation_ticks += 1
                self.prepared_root = None
                if self.navigation_ticks <= 120:
                    self.window_result = self.window.observe(self.navigation_ticks, self.actual['root_pose'], self.actual['q'])
            else:
                self.hold_ticks += 1
            margin = self.post_envelope['minimum_moving_margin_m']
            self.minimum_moving_margin_m = margin if self.minimum_moving_margin_m is None else min(self.minimum_moving_margin_m, margin)
        finally:
            if self.provider.last_sample is not None:
                self.actual = self.provider.last_sample
                distance = float(np.linalg.norm(self.actual['root_pose'][:3, 3]-previous['root_pose'][:3, 3]))
                self.actual_path_length_m += distance
                if phase == 'NAVIGATING':
                    self.actual_navigation_path_length_m += distance
            if self.writer.last_record is not None:
                self.pending_row = copy.deepcopy(self.writer.last_record)

    def frame_guard(self, root):
        self.plan.validate_root_tracking(root, min(self.session.index+1, 720))
        self._target_guard()
        self.check_counts['root_frame'] += 1

    def _after_camera_tick(self, tick):
        if tick['step'] == 720:
            if not self.window.passed or not self.writer.mechanism_window or not self.writer.mechanism_window['completed']:
                raise DriveCheckError('mobile_mechanism', 'NAV720 cannot finish without the complete mechanism window')
            self.navigation_complete = True
            self.phase = 'PARK'
            self._event('PARK')
        if self.phase == 'PARK':
            self.hold_result = self.hold.observe(tick['step'], self.actual['root_pose'], self.actual['q'],
                self.actual['root_link_velocity_w'][:3], self.actual['root_link_velocity_w'][3:],
                native_clock=self.actual['clock'])
            self.parking_complete = self.hold.reached
        if tick['step'] == 840 and not (self.hold.reached and self.hold.samples == 121 and self.hold_ticks == 120):
            raise DriveCheckError('mobile_parking', 'Diagnostic stop requires 120 new PARK ticks and 121 actual samples')

    def _flush_row(self, failure=None):
        if self.pending_row is None:
            self.pending_row = {}
        self.pending_row.update(physics_phase='NAVIGATING' if self.recorder.result.get('completed_physics_steps', 0) <= 720 else 'PARK',
            navigation_ticks=self.navigation_ticks, parking_new_ticks=self.hold_ticks,
            parking_samples=self.hold.samples, scene_identity_sha256=self.scene_scope_digest,
            path_identity_sha256=self.path_digest, plan_id=self.plan.plan_id)
        super()._flush_row(failure)

    def motion_summary(self):
        return _plain(dict(navigation_ticks=self.navigation_ticks, parking_new_ticks=self.hold_ticks,
            parking_samples=self.hold.samples, navigation_complete=self.navigation_complete,
            parking_complete=self.parking_complete, mechanism=copy.deepcopy(self.window_result),
            native_mechanism=copy.deepcopy(self.writer.mechanism_window), parking=copy.deepcopy(self.hold_result),
            scene_scope=copy.deepcopy(self.scene_scope), path_admission=copy.deepcopy(self.path_admission),
            scene_identity_sha256=self.scene_scope_digest, path_identity_sha256=self.path_digest,
            clock_contract=self.clock_contract.summary(), root_pose_write_budget=720,
            parking_target_is_frozen_B1=True, ready_for_arm=False,
            actual_envelope_used=True, legacy_zero_q_contract_used=False))

    def envelope_hold_summary(self):
        value = super().envelope_hold_summary()
        value['motion'] = self.motion_summary()
        return value

    def summary(self):
        value = super().summary()
        value.update(navigation_ticks=self.navigation_ticks, hold_ticks=self.hold_ticks,
            expected_path_length_m=.3, actual_navigation_path_length_m=self.actual_navigation_path_length_m,
            motion=self.motion_summary(), moving_mechanism_pass=bool(self.window.passed and
                self.writer.mechanism_window and self.writer.mechanism_window['completed']))
        return value

    def diagnostic_summary(self):
        value = super().diagnostic_summary()
        value['motion'] = self.motion_summary()
        return value

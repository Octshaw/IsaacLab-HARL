"""Explicit one-binding stationary envelope control; Host owns every physics tick."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import numpy as np

import _cr12_pose_control as pc
import _cr12_mobile_base_profile as mobile
from _cr12_mobile_base import MobileBasePlan
from _cr12_mobile_execution import _plain, _digest
from _cr12_mobile_native import NativeBaseProvider, RootMotionWriter, THRESHOLDS
from _cr12_runtime_support import DriveCheckError, _clock
from _cr12_transport_envelope_interval import CachedEnvelopeGeometry
from _cr12_transport_envelope_hold_profile import validate_profile_manifest, MAX_TICKS, RAW_NAME


def _pose(transform):
    p, q = pc.pose_to_wxyz(transform)
    return np.r_[p, q].tolist()


def _compact_envelope(value):
    if value is None:
        return None
    return {k: copy.deepcopy(value[k]) for k in ('input_status', 'containment_status', 'contained',
        'minimum_fixed_margin_m', 'minimum_moving_margin_m', 'violations', 'parts_bounds_B',
        'nominal_collision_minimum_arm_z_m') if k in value}


def _compact_interval(value):
    if value is None:
        return None
    return {k: copy.deepcopy(v) for k, v in value.items()
            if k not in ('source_uncertainty_basis', 'assumptions')}


class EnvelopeHoldControl:
    """No old mobile ctor, zero-q monitor, sweep, root setter or alternate loop.

    Optional provider/camera reader are explicit CPU-test ports. Runtime uses
    the original native provider and actual Camera pose reader by default.
    """
    MAX_TICKS = MAX_TICKS
    RAW_NAME = RAW_NAME
    ADMITTED_PHASE = 'ENVELOPE_HOLD'

    def _validate_runtime_manifest(self, value):
        validate_profile_manifest(value)

    def _make_writer(self):
        return RootMotionWriter(self.provider)

    def _clock_matches(self, clock, business_step):
        return (clock[0] == self.session.baseline[0]+business_step and
                abs(clock[1]-self.session.baseline[1]-business_step*pc.DT) <= 1e-7)

    def _interval(self, sample, current):
        return self.geometry.interval(sample['q'], sample['root_pose'], current)

    def _admission_guard(self, sample):
        """The stationary default adds no other route or initialization work."""

    def _after_camera_tick(self, tick):
        """Optional explicit motion monitor; stationary default is unchanged."""

    def __init__(self, context, mobile_manifest, runtime_manifest, *, provider=None,
                 camera_pose_reader=None):
        mobile.validate_profile_manifest(mobile_manifest)
        self._validate_runtime_manifest(runtime_manifest)
        self.context, self.session = context, context.session
        self.scene, self.capture, self.recorder = context.scene, context.capture, context.recorder
        self.diagnostic = copy.deepcopy(runtime_manifest)
        self.plan = MobileBasePlan(self.session.model)  # immutable original Scanner goal only
        self.target = self.plan.world_goal
        self.target.setflags(write=False)
        self.goal_hash = _digest(self.target)
        self.provider = provider if provider is not None else NativeBaseProvider(
            self.scene['robot'], self.scene['info'], self.session.model,
            clock=lambda: _clock(self.scene['sim']),
            synchronize=self.scene['robot']._physics_sim_view.update_articulations_kinematic,
            physics_in_progress=lambda: bool(self.scene.get('mobile_physics_in_progress', False)),
            expected_device=str(self.scene['robot'].device))
        self.writer = self._make_writer()
        self.actual = self.writer.initial
        self.reference = self.actual['root_pose'].copy()
        self.reference.setflags(write=False)
        self.geometry = CachedEnvelopeGeometry(self.session.model)
        self.phase, self.binding, self.failure = 'PRECLAIM', None, None
        self._reference_bytes = None
        self.q_ref_freezes = 0
        self.q_ref_source = None
        self.admission_preview = None
        self.admission_observed_snapshot = None
        self.initial_controller = self.session.controller_ref
        self.initial_controller_id = id(self.initial_controller)
        self.initial_anchor = self.initial_controller.initial_q.copy()
        self.initial_trust = self.initial_controller.trust_radians.copy()
        self.generation_at_freeze = None
        self.navigation_ticks = self.hold_ticks = self.arm_start_step = 0
        self.last_fully_guarded_tick = 0
        self.actual_path_length_m = 0.
        self.actual_navigation_path_length_m = 0.
        self.camera_off_checks = self.camera_render_checks = self.camera_on_during_navigation = 0
        self.camera_identity = copy.deepcopy(self.capture.device_identity())
        self.latest_camera = copy.deepcopy(context.run['initial_camera'])
        self.camera_state = copy.deepcopy(self.capture.summary())
        self.event_origin = self.camera_state['unique_product_event_count']
        self.camera_pose_reader = camera_pose_reader
        self.stage_events = []
        self.command_input = self.pending_row = None
        self.pre_envelope = self.post_envelope = self.pre_interval = None
        self.last_raw_step = -1
        self.check_counts = dict(initial_envelope=0, binding_admission=0, pre_envelope=0,
            pre_interval=0, post_envelope=0, native_cache=0, root_frame=0,
            controller_continuity=0, pre_actual_control=0, command_commit=0, fully_guarded=0)
        self.minimum_moving_margin_m = None
        self.minimum_pre_remaining_m = None
        self.raw_path = Path(self.session.args.output_dir)/self.RAW_NAME
        self.raw_path.open('x', encoding='utf-8').close()
        self._assert_sample(self.actual, business_step=0)
        self.session.controller_ref.check_actual(self.actual['q'], self.actual['dq'])
        self.initial_envelope = self.geometry.check(self.actual['q'], self.actual['root_pose'])
        self.check_counts['initial_envelope'] += 1
        self.initial_snapshot = self._snapshot()
        if self.initial_snapshot['clock'][0] != 2 or self.session.index != 0:
            raise DriveCheckError('envelope_initialization', 'Original warm2/business0 boundary required')
        from _cr12_pose_continuation import FrozenPoseSegment
        self.session.target = FrozenPoseSegment(self.session.actual_scanner, self.target)
        self._event('PRECLAIM')

    @property
    def transport_q(self):
        if self._reference_bytes is None:
            raise DriveCheckError('envelope_binding', 'Reference is unavailable before admitted claim')
        return np.frombuffer(self._reference_bytes, dtype='<f8').copy()

    @property
    def transport_active(self):
        return self.phase in ('ENVELOPE_HOLD', 'WINDOW_COMPLETE')

    @property
    def ready_for_arm(self):
        return False

    @property
    def window_complete(self):
        return (self.failure is None and self.phase == 'WINDOW_COMPLETE' and
                self.hold_ticks == self.MAX_TICKS and self.last_fully_guarded_tick == self.MAX_TICKS)

    def _event(self, phase):
        row = dict(phase=phase, business_step=self.session.index,
            physics_clock=list(_clock(self.scene['sim'])), goal_hash=self.goal_hash)
        self.stage_events.append(row)
        self.recorder.emit('mobile_stage', **row)

    def _target_guard(self):
        if _digest(self.target) != self.goal_hash or self.plan.world_goal_sha256 != self.goal_hash:
            raise DriveCheckError('envelope_target', 'Frozen Scanner target changed')
        if self.capture.device_identity() != self.camera_identity:
            raise DriveCheckError('envelope_identity', 'Camera/product identity changed')

    def _assert_sample(self, sample, *, business_step):
        clock = _clock(self.scene['sim'])
        if (sample is None or tuple(sample['clock']) != clock or
                not self._clock_matches(clock, business_step) or
                sample['source'] != 'independent_native_getters' or
                sample['identity'] != self.provider.identity):
            raise DriveCheckError('envelope_freshness', 'Actual native source/identity/clock differs from Host boundary')
        for field in ('q', 'dq'):
            if not np.allclose(getattr(self.session, field), sample[field], atol=1e-7, rtol=0):
                raise DriveCheckError('envelope_native_cache', 'Independent native joint sources differ', field=field)
        for body, pose in self.session.poses.items():
            p, a = pc.pose_error(pose, sample['body_poses'][body])
            if p > 1e-5 or a > 1e-5:
                raise DriveCheckError('envelope_native_cache', 'Native body cache differs', body=body)
        self.check_counts['native_cache'] += 1

    def _controller_guard(self, expected_generation):
        c = self.session.controller_ref
        if (c is not self.initial_controller or id(c) != self.initial_controller_id or
                not np.array_equal(c.initial_q, self.initial_anchor) or
                not np.array_equal(c.trust_radians, self.initial_trust) or
                c.generation != expected_generation):
            raise DriveCheckError('envelope_controller_continuity', 'Integrator/anchor/trust/generation changed')
        self.check_counts['controller_continuity'] += 1

    def _snapshot(self):
        state = self.session.current_state()
        c, native = self.session.controller_ref, self.actual
        return copy.deepcopy(_plain(dict(clock=list(native['clock']), business_tick=state['step'],
            q=state['q'], dq=state['dq'], q_cmd=state['q_cmd'], dq_cmd=state['dq_cmd'],
            native_q=native['q'], native_dq=native['dq'], root_pose_wxyz=_pose(native['root_pose']),
            root_link_velocity_w=native['root_link_velocity_w'], root_com_velocity_w=native['root_com_velocity_w'],
            native_identity=native['identity'], integrator_generation=c.generation,
            integrator_previous=c.previous, trust_anchor_q=c.initial_q, trust_radians=c.trust_radians,
            controller_object_id=self.initial_controller_id, camera_state=self.camera_state,
            camera_identity=self.camera_identity, native_provider=self.provider.summary(),
            goal_hash=self.goal_hash, q_cmd_provenance='original verified command cache', dt=pc.DT)))

    def begin(self, binding, target):
        if (self.phase != 'PRECLAIM' or self.binding is not None or self.q_ref_freezes or
                _digest(target) != self.goal_hash or binding.robot_id != 0 or binding.task_id != 0):
            raise DriveCheckError('envelope_binding', 'Only one matching legal robot/task binding is admitted')
        # Retain identity immediately: later admission refusal does not undo claim.
        self.binding = binding
        self._target_guard()
        self.check_off_boundary()
        sample = self.provider.read()
        self._assert_sample(sample, business_step=self.session.index)
        self.actual = sample
        self.admission_observed_snapshot = self._snapshot()
        self._admission_guard(sample)
        self.session.controller_ref.check_actual(sample['q'], sample['dq'])
        admitted = self.geometry.check(sample['q'], sample['root_pose'])
        interval = self._interval(sample, admitted)
        c = self.session.controller_ref
        generation, previous = c.generation, c.previous
        preview = c.propose(sample['q'], sample['dq'], sample['q'])
        if c.generation != generation or not np.array_equal(c.previous, previous):
            raise DriveCheckError('envelope_controller_continuity', 'Admission preview changed controller state')
        self._reference_bytes = np.asarray(sample['q'], dtype='<f8').tobytes()
        self.q_ref_freezes = 1
        self.generation_at_freeze = generation
        self.q_ref_source = _plain(dict(clock=list(sample['clock']), source=sample['source'],
            identity=sample['identity'], binding=binding.summary(), actual_q=sample['q'],
            reference_sha256=hashlib.sha256(self._reference_bytes).hexdigest()))
        self.admission_preview = _plain(dict(generation_before=generation, generation_after=c.generation,
            previous_before=previous, previous_after=c.previous, q=preview.q, dq=preview.dq,
            committed=False, submitted=False, physics_steps=0))
        self.pre_envelope, self.pre_interval = admitted, interval
        self.binding_snapshot = self._snapshot()
        self.check_counts['binding_admission'] += 1
        self.phase = self.ADMITTED_PHASE
        self._event(self.phase)

    def check_off_boundary(self):
        self._target_guard()
        evidence = self.capture.assert_off('stationary_envelope_hold')
        retained, state = self.capture.peek_retained_snapshot(), self.capture.summary()
        if (retained['errors'] or retained['raw_copy_present'] or
                state['unique_product_event_count'] != self.event_origin or state['request'] is not None or
                not state['initialized'] or not state['device_identity_valid'] or state['released']):
            raise DriveCheckError('envelope_camera', 'Stationary hold requires initialized OFF with no request/data/events')
        self.camera_state, self.off_evidence = copy.deepcopy(state), copy.deepcopy(evidence)
        self.camera_off_checks += 1

    def prepare_tick(self):
        if not self.transport_active or self.phase == 'WINDOW_COMPLETE' or self.binding is None or self.session.index >= self.MAX_TICKS:
            raise DriveCheckError('envelope_budget', 'Diagnostic phase/budget forbids another physics tick')
        self._target_guard()
        self._assert_sample(self.actual, business_step=self.session.index)
        self._controller_guard(self.generation_at_freeze+self.session.index)
        c = self.session.controller_ref
        self.command_input = _plain(dict(q=self.actual['q'], dq=self.actual['dq'], actual_q=self.actual['q'],
            actual_dq=self.actual['dq'], previous_cmd=c.previous, generation=c.generation,
            transport_q=self.transport_q, q_ref=self.transport_q, dt=pc.DT, clock=list(self.actual['clock'])))
        self.pending_row = None
        self.post_envelope = None
        self.pre_envelope = self.pre_interval = None
        c.check_actual(self.actual['q'], self.actual['dq'])
        self.check_counts['pre_actual_control'] += 1
        self.pre_envelope = self.geometry.check(self.actual['q'], self.actual['root_pose'])
        self.check_counts['pre_envelope'] += 1
        self.pre_interval = self._interval(self.actual, self.pre_envelope)
        self.check_counts['pre_interval'] += 1
        remaining = self.pre_interval['minimum_remaining_space_m']
        self.minimum_pre_remaining_m = remaining if self.minimum_pre_remaining_m is None else min(self.minimum_pre_remaining_m, remaining)

    def submit_root(self):
        # Called after the original executor has verified both targets/commit.
        if self.writer.pending is not None or self.writer.write_calls or self.writer.write_attempts:
            raise DriveCheckError('envelope_root_write', 'Stationary profile forbids business root writes')
        self._controller_guard(self.generation_at_freeze+self.session.index+1)
        self.check_counts['command_commit'] += 1

    def observe_physics(self):
        previous = self.actual
        try:
            result = self.writer.observe_hold(self.reference)
            self.actual = result['sample']
            self.pending_row = copy.deepcopy(result['record'])
            self._assert_sample(self.actual, business_step=self.session.index+1)
            self.post_envelope = self.geometry.check(self.actual['q'], self.actual['root_pose'])
            self.check_counts['post_envelope'] += 1
            self.hold_ticks += 1
            margin = self.post_envelope['minimum_moving_margin_m']
            self.minimum_moving_margin_m = margin if self.minimum_moving_margin_m is None else min(self.minimum_moving_margin_m, margin)
        finally:
            if self.provider.last_sample is not None:
                self.actual = self.provider.last_sample
                self.actual_path_length_m += float(np.linalg.norm(self.actual['root_pose'][:3, 3]-previous['root_pose'][:3, 3]))
            if self.writer.last_record is not None:
                self.pending_row = copy.deepcopy(self.writer.last_record)

    def frame_guard(self, root):
        p, a = pc.pose_error(root, self.reference)
        if p > THRESHOLDS['position_tracking_m'] or a > THRESHOLDS['rotation_tracking_rad']:
            raise DriveCheckError('envelope_root_frame', 'Actual base departed the stationary native root allowance',
                                 position_error_m=p, orientation_error_rad=a)
        self._target_guard()
        self.check_counts['root_frame'] += 1

    def _flush_row(self, failure=None):
        step = self.recorder.result.get('completed_physics_steps', 0)
        if step <= 0 or self.last_raw_step == step:
            return
        sample = getattr(self.session, 'sample', {})
        row = copy.deepcopy(self.pending_row or {})
        native_current = self.actual is not None and self.actual['clock'][0] == self.initial_snapshot['clock'][0]+step
        session_current = sample.get('step') == step
        row.update(business_step=step, clock=(list(self.actual['clock']) if native_current else
            [self.initial_snapshot['clock'][0]+step, sample.get('physics_time_s')] if session_current else None),
            q=(sample.get('q') if session_current else self.actual['q'] if native_current else None),
            dq=(sample.get('dq') if session_current else self.actual['dq'] if native_current else None),
            q_source='original_executor_native_state' if session_current else 'independent_native_getters' if native_current else 'UNKNOWN',
            native_sample_current=native_current, q_cmd=list(self.session.submitted_q), dq_cmd=list(self.session.submitted_dq),
            q_ref=None if self._reference_bytes is None else self.transport_q,
            q_ref_sha256=None if self.q_ref_source is None else self.q_ref_source['reference_sha256'],
            integrator_generation=self.session.controller_ref.generation,
            command_input=copy.deepcopy(self.command_input), binding=None if self.binding is None else self.binding.summary(),
            execution_phase=self.phase, goal_hash=self.goal_hash, fully_guarded=failure is None,
            first_failure=copy.deepcopy(failure), pre_envelope=_compact_envelope(self.pre_envelope),
            pre_interval=_compact_interval(self.pre_interval), post_envelope=_compact_envelope(self.post_envelope),
            guard_status={k:v for k,v in sample.items() if k.startswith('guard_')},
            native_check_counts=copy.deepcopy(self.writer.check_counts), native_maxima=copy.deepcopy(self.writer.maxima),
            envelope_check_counts=copy.deepcopy(self.check_counts), actual_path_length_m=self.actual_path_length_m,
            check_order=['clock','joint','contact','native_clock_FK_J_twist_motion_FD','native_cache',
                         'post_envelope','geometry','frame','render_clock','camera_off_mount'])
        with self.raw_path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(_plain(row), allow_nan=False, separators=(',', ':'))+'\n')
        self.last_raw_step, self.pending_row = step, None

    def after_tick(self, tick):
        self.check_off_boundary()
        if tick['rendered']:
            reader = self.camera_pose_reader
            if reader is None:
                from _cr12_camera_mount import actual_camera_pose
                reader = actual_camera_pose
            self.latest_camera = reader(self.capture.camera, tick['poses']['link_6'],
                self.context.run['mobile_camera_config'], clock=_clock(self.scene['sim']), phase=self.phase)
            self.camera_render_checks += 1
            aggregate = self.context.run['mount_aggregate']
            aggregate['count'] += 1
            for key in ('position_error_m', 'orientation_error_rad'):
                aggregate['maximum_'+key] = max(aggregate['maximum_'+key], self.latest_camera[key])
        self._after_camera_tick(tick)
        self.last_fully_guarded_tick = tick['step']
        self.check_counts['fully_guarded'] += 1
        if tick['step'] == self.MAX_TICKS:
            self.phase = 'WINDOW_COMPLETE'
            self._event(self.phase)
        self._flush_row()

    def activate_arm(self, tick):
        raise DriveCheckError('envelope_phase', 'Stationary diagnostic never admits Scanner or Camera requests')

    def boundary(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import ExecutionBoundaryEvidence
        self.check_off_boundary()
        valid = (self.binding is not None and self.last_fully_guarded_tick == self.session.index
            and self.writer.observations == self.session.index and not self.writer.poisoned)
        if not valid:
            raise DriveCheckError('envelope_boundary', 'Nonterminal boundary lacks all actual guarded ticks')
        return ExecutionBoundaryEvidence(physics_step=self.session.index, goal_id=self.binding.goal_id,
            capture_id=self.binding.capture_id, off_confirmed=self.off_evidence['updates_enabled'] is False,
            holding=False, resource_healthy=self.camera_state['device_identity_valid'] and not self.camera_state['errors'],
            native_valid=valid, no_pending_data=not self.camera_state['retained_snapshot_state']['raw_copy_present'],
            continuous_hold=False, hold_basis='park')

    def abort(self, exc):
        if self.failure is None:
            self.failure = _plain(dict(category=getattr(exc, 'category', type(exc).__name__), message=str(exc),
                details=getattr(exc, 'details', {}), phase=self.phase,
                observed_physics_steps=self.recorder.result.get('completed_physics_steps', 0),
                attempted_business_step=(self.recorder.result.get('completed_physics_steps', 0)
                    if self.recorder.result.get('completed_physics_steps', 0) > self.last_fully_guarded_tick
                    else self.session.index+1),
                last_fully_guarded_tick=self.last_fully_guarded_tick, status='STOP_UNCONFIRMED',
                execution_binding_started=self.binding is not None, no_release_or_retirement_inferred=True))
        self.phase = 'STOP_UNCONFIRMED'
        self._flush_row(self.failure)

    def envelope_hold_summary(self):
        return _plain(dict(profile=copy.deepcopy(self.diagnostic), geometry=self.geometry.metadata,
            geometry_source_loaded_once=True, q_ref=None if self._reference_bytes is None else self.transport_q,
            q_ref_freeze_count=self.q_ref_freezes, q_ref_source=copy.deepcopy(self.q_ref_source),
            admission_preview=copy.deepcopy(self.admission_preview), initial_snapshot=copy.deepcopy(self.initial_snapshot),
            admission_observed_snapshot=copy.deepcopy(self.admission_observed_snapshot),
            binding_snapshot=copy.deepcopy(getattr(self, 'binding_snapshot', None)),
            check_counts=copy.deepcopy(self.check_counts), minimum_moving_margin_m=self.minimum_moving_margin_m,
            minimum_pre_remaining_m=self.minimum_pre_remaining_m,
            last_pre_envelope=copy.deepcopy(self.pre_envelope), last_post_envelope=copy.deepcopy(self.post_envelope),
            last_pre_interval=copy.deepcopy(self.pre_interval), first_failure=copy.deepcopy(self.failure),
            observed_business_ticks=self.recorder.result.get('completed_physics_steps', 0),
            last_fully_guarded_tick=self.last_fully_guarded_tick, old_zero_q_guard_used=False,
            continuous_intersample_dynamics='CONDITIONAL_NOT_PROVED', runtime_task_complete=False))

    def summary(self):
        return _plain(dict(phase=self.phase, plan_id=self.plan.plan_id, goal_hash=self.goal_hash,
            goal_hash_unchanged=_digest(self.target)==self.goal_hash, world_goal=self.target,
            transport_q=None if self._reference_bytes is None else self.transport_q,
            binding=None if self.binding is None else self.binding.summary(), navigation_ticks=0, hold_ticks=self.hold_ticks,
            arm_start_step=0, expected_path_length_m=0., actual_path_length_m=self.actual_path_length_m,
            actual_navigation_path_length_m=0., camera_off_checks=self.camera_off_checks,
            camera_render_checks=self.camera_render_checks, camera_on_during_navigation=self.camera_on_during_navigation,
            camera_identity=self.camera_identity, raw_path=str(self.raw_path), native=self.writer.summary(),
            stage_events=self.stage_events, failure=self.failure, last_fully_guarded_tick=self.last_fully_guarded_tick,
            envelope_runtime=self.envelope_hold_summary(), moving_mechanism_pass=False))

    def diagnostic_summary(self):
        steps = self.recorder.result.get('completed_physics_steps', 0)
        complete = self.failure is None and steps == self.MAX_TICKS and self.last_fully_guarded_tick == self.MAX_TICKS
        return _plain(dict(**copy.deepcopy(self.diagnostic), initial_snapshot=self.initial_snapshot,
            completed_business_ticks=steps, stop_reason='WINDOW_COMPLETE' if complete else 'PHYSICAL_OR_ENGINEERING_GUARD' if self.failure else 'RUNNING',
            first_failure=self.failure, raw_path=str(self.raw_path), last_fully_guarded_tick=self.last_fully_guarded_tick,
            diagnostic_evidence_complete=(complete or self.failure is not None) and self.last_raw_step==steps,
            envelope_runtime=self.envelope_hold_summary(), native=self.writer.summary(),
            counters=dict(warm_ticks=self.initial_snapshot['clock'][0], physics_ticks=steps,
                root_pose_writes=self.writer.write_calls, root_velocity_writes=0, joint_state_writes=0,
                camera_begin_calls=self.camera_state['lifecycle']['begin_calls'],
                host_capture_request_starts=self.context.requests_started,
                camera_on_count=self.camera_on_during_navigation, render_calls=self.session.stats['render_calls'],
                command_submissions=self.session.stats['submitted_target_checks'],
                integrator_generation=self.session.controller_ref.generation)))

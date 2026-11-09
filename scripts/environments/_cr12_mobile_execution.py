"""Private mobile execution stages. Host alone owns physics and authority."""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import _cr12_pose_control as pc
import _cr12_mobile_base_profile as profile
from _cr12_mobile_base import MobileBasePlan, MobileSweptGuard, MechanismWindow, BaseHoldMonitor
from _cr12_mobile_native import NativeBaseProvider, RootMotionWriter
from _cr12_runtime_support import DriveCheckError, _clock


def _plain(value):
    if isinstance(value, np.ndarray):
        return _plain(value.tolist())
    if isinstance(value, np.generic):
        return _plain(value.item())
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {'nonfinite_observation': str(value)}
    return value


def _digest(matrix):
    return hashlib.sha256(np.asarray(matrix, dtype='<f8').tobytes()).hexdigest()


class MobileExecutionControl:
    """One binding, one plan, no cancellation/recovery or alternate routes."""
    def __init__(self, context, manifest):
        profile.validate_profile_manifest(manifest)
        self.context, self.session = context, context.session
        self.scene, self.capture = context.scene, context.capture
        self.recorder = context.recorder
        self.plan = MobileBasePlan(self.session.model)
        self.sweep = MobileSweptGuard(self.session.model, self.session.info['colliders'])
        self.window, self.hold = MechanismWindow(self.plan), BaseHoldMonitor(self.plan)
        self.provider = NativeBaseProvider(self.scene['robot'], self.scene['info'], self.session.model,
            clock=lambda: _clock(self.scene['sim']),
            synchronize=self.scene['robot']._physics_sim_view.update_articulations_kinematic,
            physics_in_progress=lambda: bool(self.scene.get('mobile_physics_in_progress', False)),
            expected_device=str(self.scene['robot'].device))
        self.writer = RootMotionWriter(self.provider)
        self.actual = self.writer.initial
        self.plan.validate_tracking(self.actual['root_pose'], 0, self.actual['q'])
        self.window_result = self.window.observe(0, self.actual['root_pose'], self.actual['q'])
        self.hold_result = None
        self.transport_q = np.asarray(profile.TRANSPORT_Q, dtype=np.float64)
        self.transport_q.setflags(write=False)
        self.phase = 'PRECLAIM'
        self.binding = None
        self.target = self.plan.world_goal
        self.target.setflags(write=False)
        self.goal_hash = _digest(self.target)
        if self.goal_hash != self.plan.world_goal_sha256:
            raise DriveCheckError('mobile_target', 'Target hash convention differs from frozen CPU plan')
        self.navigation_ticks = self.hold_ticks = self.arm_start_step = 0
        self.camera_off_checks = self.camera_render_checks = 0
        self.camera_on_during_navigation = 0
        self.actual_path_length_m = 0.
        self.actual_navigation_path_length_m = 0.
        self.stage_events = []
        self.failure = None
        self.prepared = None
        self.last_guard = None
        self.last_raw_step = -1
        self.raw_path = Path(self.session.args.output_dir) / 'mobile_native_ticks.jsonl'
        self.raw_path.open('x', encoding='utf-8').close()
        self.latest_camera = copy.deepcopy(context.run['initial_camera'])
        self.camera_identity = copy.deepcopy(self.capture.device_identity())
        self.event_origin = self.capture.summary()['unique_product_event_count']
        from _cr12_pose_continuation import FrozenPoseSegment
        self.session.target = FrozenPoseSegment(self.session.actual_scanner, self.target)
        self._event('PRECLAIM', step=0)

    @property
    def transport_active(self):
        return self.phase in ('NAVIGATING', 'BASE_HOLD')

    @property
    def ready_for_arm(self):
        return self.phase == 'BASE_HOLD_READY'

    def _event(self, phase, *, step):
        self.stage_events.append(dict(phase=phase, business_step=step,
            physics_clock=list(_clock(self.scene['sim'])), goal_hash=self.goal_hash))
        self.recorder.emit('mobile_stage', **self.stage_events[-1])

    def _target_guard(self):
        if _digest(self.target) != self.goal_hash or self.plan.world_goal_sha256 != self.goal_hash:
            raise DriveCheckError('mobile_target', 'Frozen Scanner world target changed')
        if self.capture.device_identity() != self.camera_identity:
            raise DriveCheckError('mobile_identity', 'Camera/product identity changed')

    def begin(self, binding, target):
        if self.phase != 'PRECLAIM' or self.binding is not None or _digest(target) != self.goal_hash:
            raise DriveCheckError('mobile_binding', 'Exactly one matching claim may start navigation')
        if binding.robot_id != 0 or binding.task_id != 0:
            raise DriveCheckError('mobile_binding', 'Only the frozen robot/task pair is admitted')
        self._target_guard()
        self.binding = binding
        self.phase = 'NAVIGATING'
        self._event(self.phase, step=self.session.index)

    def check_off_boundary(self):
        self._target_guard()
        self.capture.assert_off('mobile_navigation_or_parking')
        snapshot = self.capture.peek_retained_snapshot()
        state = self.capture.summary()
        if snapshot['errors'] or state['unique_product_event_count'] != self.event_origin or state['request'] is not None:
            raise DriveCheckError('mobile_camera', 'Navigation requires OFF with no request, data, or new product event')
        self.camera_off_checks += 1

    def prepare_tick(self):
        self._target_guard()
        if not self.transport_active or self.binding is None:
            raise DriveCheckError('mobile_phase', 'Transport requires the retained active claim')
        if self.phase == 'NAVIGATING':
            next_tick = self.navigation_ticks+1
            if next_tick > profile.NAVIGATION_TICKS:
                raise DriveCheckError('mobile_budget', 'Frozen route cannot extend or replan')
            self.last_guard = self.sweep.check_interval(next_tick, self.actual['root_pose'], self.actual['q'])
            sample = self.plan.sample(next_tick)
            self.prepared = self.writer.prepare(sample['root_pose'],
                reference_twist_w=np.r_[sample['link_linear_velocity_world'], sample['angular_velocity_world']],
                navigation_tick=next_tick)
        else:
            if self.hold_ticks >= profile.BASE_HOLD_MAX_TICKS:
                raise DriveCheckError('mobile_parking', 'Parking did not complete within its 120-tick allowance')
            self.plan.validate_tracking(self.actual['root_pose'], profile.NAVIGATION_TICKS, self.actual['q'])

    def submit_root(self):
        if self.phase == 'NAVIGATING':
            if self.prepared is None:
                raise DriveCheckError('mobile_order', 'Missing swept/admitted root command')
            self.writer.submit(self.prepared)
        elif self.prepared is not None:
            raise DriveCheckError('mobile_order', 'Parking/arm cannot replay a root command')

    def _append(self, record):
        row = dict(record or {})
        row.update(business_step=self.recorder.result.get('completed_physics_steps', self.session.index),
            execution_phase=self.phase, goal_hash=self.goal_hash,
            binding=None if self.binding is None else self.binding.summary(),
            q_cmd=list(self.session.submitted_q), dq_cmd=list(self.session.submitted_dq),
            actual_path_length_m=self.actual_path_length_m,
            native_source='independent_native_getters')
        if self.actual is not None and row['business_step'] <= profile.MECHANISM_WINDOW_TICKS:
            row.update(body_link_poses={k: np.r_[pc.pose_to_wxyz(v)[0],pc.pose_to_wxyz(v)[1]]
                for k,v in self.actual['body_poses'].items()},
                body_com_velocity_w=self.actual['body_com_velocity_w'],
                body_link_velocity_w=self.actual['body_link_velocity_w'])
        with self.raw_path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(_plain(row), allow_nan=False, separators=(',', ':'))+'\n')
        self.last_raw_step = row['business_step']

    def observe_physics(self):
        previous = self.actual
        displacement_recorded = False
        try:
            result = (self.writer.observe() if self.phase == 'NAVIGATING' else
                      self.writer.observe_hold(self.plan.sample(profile.NAVIGATION_TICKS)['root_pose']))
            self.actual = result['sample']
            displacement = float(np.linalg.norm(self.actual['root_pose'][:3,3]-previous['root_pose'][:3,3]))
            self.actual_path_length_m += displacement
            if self.phase == 'NAVIGATING':
                self.actual_navigation_path_length_m += displacement
            displacement_recorded = True
            for name, pose in self.session.poses.items():
                p, a = pc.pose_error(pose, self.actual['body_poses'][name])
                if p > 1e-5 or a > 1e-5:
                    raise DriveCheckError('mobile_native_cache', 'Post-update body cache differs from independent native state', body=name)
            if (not np.allclose(self.session.q, self.actual['q'], rtol=0, atol=1e-7)
                    or not np.allclose(self.session.dq, self.actual['dq'], rtol=0, atol=1e-7)):
                raise DriveCheckError('mobile_native_cache', 'Native joint sources differ at one boundary')
            if self.phase == 'NAVIGATING':
                self.navigation_ticks += 1
                self.prepared = None
                self.plan.validate_tracking(self.actual['root_pose'], self.navigation_ticks, self.actual['q'])
                if self.navigation_ticks <= profile.MECHANISM_WINDOW_TICKS:
                    self.window_result = self.window.observe(self.navigation_ticks,self.actual['root_pose'],self.actual['q'])
            elif self.phase == 'BASE_HOLD':
                self.hold_ticks += 1
            self._append(result['record'])
        except BaseException as exc:
            if self.provider.last_sample is not None:
                self.actual = self.provider.last_sample
                if not displacement_recorded:
                    displacement = float(np.linalg.norm(self.actual['root_pose'][:3,3]-previous['root_pose'][:3,3]))
                    self.actual_path_length_m += displacement
                    if self.phase == 'NAVIGATING':
                        self.actual_navigation_path_length_m += displacement
            self._append({**(self.writer.last_record or {}), 'post_native_failure':str(exc),
                          'failure_details':_plain(getattr(exc,'details',{}))})
            raise

    def frame_guard(self, root):
        # q-neighbourhood is a transport-only limit; arm retains original trust/limits.
        reference_tick = self.navigation_ticks if self.phase == 'NAVIGATING' else profile.NAVIGATION_TICKS
        checked_q = self.actual['q'] if self.transport_active else self.transport_q
        self.plan.validate_tracking(root, reference_tick, checked_q)
        self._target_guard()

    def after_tick(self, tick):
        self.check_off_boundary()
        if tick['rendered']:
            from _cr12_camera_mount import actual_camera_pose
            self.latest_camera = actual_camera_pose(self.capture.camera, tick['poses']['link_6'],
                self.context.run['mobile_camera_config'], clock=_clock(self.scene['sim']), phase=self.phase)
            self.camera_render_checks += 1
            aggregate = self.context.run['mount_aggregate']
            aggregate['count'] += 1
            for key in ('position_error_m','orientation_error_rad'):
                aggregate['maximum_'+key] = max(aggregate['maximum_'+key],self.latest_camera[key])
        if self.phase == 'NAVIGATING' and self.navigation_ticks == profile.NAVIGATION_TICKS:
            if not self.window.passed or self.writer.mechanism_window is None:
                raise DriveCheckError('mobile_mechanism', 'Navigation cannot finish without identifiable native mechanism evidence')
            self.phase = 'BASE_HOLD'
            self._event(self.phase, step=tick['step'])
        if self.phase == 'BASE_HOLD':
            twist = self.actual['root_link_velocity_w']
            self.hold_result = self.hold.observe(tick['step'], self.actual['root_pose'],
                self.actual['q'], twist[:3], twist[3:])
            if self.hold_result['reached']:
                self.phase = 'BASE_HOLD_READY'
                self._event(self.phase, step=tick['step'])

    def activate_arm(self, tick):
        if not self.ready_for_arm or self.hold_ticks != profile.BASE_HOLD_MAX_TICKS:
            raise DriveCheckError('mobile_phase', 'Original Scanner control requires completed measured parking')
        self.phase = 'ARM_POSITIONING'
        self.arm_start_step = tick['step']
        self._event(self.phase, step=tick['step'])

    def boundary(self):
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_execution_adapter import ExecutionBoundaryEvidence
        self.check_off_boundary()
        if self.binding is None:
            raise DriveCheckError('mobile_binding', 'NAV continuation requires its original binding')
        return ExecutionBoundaryEvidence(physics_step=self.session.index,
            goal_id=self.binding.goal_id,capture_id=self.binding.capture_id,
            off_confirmed=True,holding=False,resource_healthy=True,native_valid=True,
            no_pending_data=True,continuous_hold=False,hold_basis='park')

    def abort(self, exc):
        if self.failure is None:
            self.failure = dict(category=getattr(exc,'category',type(exc).__name__),message=str(exc),
                details=_plain(getattr(exc,'details',{})),phase=self.phase,
                observed_physics_steps=self.recorder.result.get('completed_physics_steps',0),
                status='STOP_UNCONFIRMED',execution_binding_started=self.binding is not None,
                no_release_or_retirement_inferred=True)
            if self.last_raw_step != self.failure['observed_physics_steps']:
                self._append({'failure':self.failure})
        self.phase = 'STOP_UNCONFIRMED'

    def summary(self):
        return _plain(dict(phase=self.phase,plan_id=self.plan.plan_id,goal_hash=self.goal_hash,
            goal_hash_unchanged=_digest(self.target)==self.goal_hash,
            world_goal=self.target,transport_q=self.transport_q,binding=None if self.binding is None else self.binding.summary(),
            navigation_ticks=self.navigation_ticks,hold_ticks=self.hold_ticks,
            arm_start_step=self.arm_start_step,mechanism_window=self.window_result,
            base_hold=self.hold_result,expected_path_length_m=.3,actual_path_length_m=self.actual_path_length_m,
            actual_navigation_path_length_m=self.actual_navigation_path_length_m,
            camera_off_checks=self.camera_off_checks,camera_render_checks=self.camera_render_checks,
            camera_on_during_navigation=self.camera_on_during_navigation,camera_identity=self.camera_identity,
            raw_path=str(self.raw_path),native=self.writer.summary(),stage_events=self.stage_events,
            failure=self.failure,last_swept_interval=self.last_guard))


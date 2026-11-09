"""Private short carrier route composition; the original Host owns physics."""
from __future__ import annotations
import copy
import hashlib
import json
import math
import numpy as np

import _cr12_pose_control as pc
from _cr12_carrier_motion_profile import (PROFILE_NAME, MAX_TICKS, NAV_TICKS, PARK_TICKS,
    RAW_NAME, START_POSE, END_POSE, validate_profile_manifest, candidate_clock_manifest)
from _cr12_mobile_base import MobileBasePlan, MechanismWindow, se2_pose, interval_velocity
from _cr12_mobile_native import NativeBaseProvider, THRESHOLDS
from _cr12_native_time import NativeClockContract, NATIVE_DT
from _cr12_runtime_support import DriveCheckError, _clock
from _cr12_transport_envelope_runtime import EnvelopeHoldControl, _plain
from _cr12_transport_envelope_contract import candidate_manifest
from _cr12_transport_path import CircleFootprint, ObstacleMap, check_path


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


class CarrierShortPlan:
    """One short base reference; preserve the original immutable Scanner task."""
    __slots__ = ('_goal',)
    def __init__(self, model):
        object.__setattr__(self, '_goal', MobileBasePlan(model))
    def __setattr__(self, key, value): raise AttributeError('CarrierShortPlan is immutable')
    @property
    def world_goal(self): return self._goal.world_goal
    @property
    def world_goal_sha256(self): return self._goal.world_goal_sha256
    @property
    def plan_id(self): return 'cr12_carrier_quintic_10mm_1deg_120ticks_v1'
    def sample(self, tick):
        if type(tick) is not int or not 0 <= tick <= MAX_TICKS:
            raise DriveCheckError('carrier_clock', 'Short plan requires integer business tick 0..240')
        u = min(tick, NAV_TICKS)/NAV_TICKS
        s = 10*u**3-15*u**4+6*u**5
        ds = (30*u*u-60*u**3+30*u**4)/(NAV_TICKS*NATIVE_DT)
        dds = (60*u-180*u*u+120*u**3)/(NAV_TICKS*NATIVE_DT)**2
        root = se2_pose(.01*s, 0., .053, math.pi/180*s)
        return dict(root_pose=root, carrier_target_pose=root.copy(),
            link_linear_velocity_world=np.array([.01*ds,0.,0.]),
            angular_velocity_world=np.array([0.,0.,math.pi/180*ds]),
            link_linear_acceleration_world=np.array([.01*dds,0.,0.]),
            angular_acceleration_world=np.array([0.,0.,math.pi/180*dds]), navigation_tick=min(tick,NAV_TICKS))
    def validate_root_tracking(self, actual, tick):
        p, a = pc.pose_error(actual, self.sample(tick)['root_pose'])
        if p > .0005 or a > .001:
            raise DriveCheckError('carrier_agv_tracking', 'Actual agv exceeds the single total tracking allowance',
                                 position_error_m=p, orientation_error_rad=a)
        return dict(position_error_m=p, orientation_error_rad=a)


class AgvParkingMonitor:
    """Exact tick120..240 sequence; never slides or waits after a failed sample."""
    def __init__(self, plan, clock):
        self.plan, self.clock = plan, clock
        self.samples, self.reached = 0, False
    def observe(self, tick, sample):
        if tick != NAV_TICKS+self.samples or self.reached:
            raise DriveCheckError('carrier_parking', 'PARK needs exact ordered tick120..240 samples')
        self.clock.evidence(sample['clock'], tick)
        errors = self.plan.validate_root_tracking(sample['root_pose'], NAV_TICKS)
        twist = np.asarray(sample['root_link_velocity_w'])
        v, w = float(np.linalg.norm(twist[:3])), float(np.linalg.norm(twist[3:]))
        if not np.isfinite(twist).all() or v > 1e-4 or w > 1e-4:
            raise DriveCheckError('carrier_parking', 'Actual agv has not stopped at the frozen final target',
                                 linear_speed_m_s=v, angular_speed_rad_s=w)
        self.samples += 1
        self.reached = self.samples == PARK_TICKS+1
        return dict(reached=self.reached, samples=self.samples, stable_span_s=(self.samples-1)*NATIVE_DT,
                    linear_speed_m_s=v, angular_speed_rad_s=w, **errors)


def admit_carrier_scene(scene):
    """Read composed roles and exact loaded collision scope, without stepping."""
    from _cr12_kinematic_carrier import validate_carrier_composition
    before = _clock(scene['sim'])
    stage, physics, world = scene['stage'], scene['usd_physics'], scene['world']
    if (scene['prim_path'] != '/World/CR12' or world['ground_path'] != '/World/Ground/CollisionPlane'
            or len(world['_instances']) != 1 or world['_instances'][0] is not scene or world['stage'] is not stage):
        raise DriveCheckError('carrier_scene', 'Exact single robot and original ground identity required')
    topology = validate_carrier_composition(stage, scene['info'])
    expected = {row['path'] for row in scene['info']['colliders']}
    robot, ground, unexpected, objects = [], [], [], []
    allowed = {'/World/CR12','/World/CR12Carrier','/World/CR12CarrierMount',
               '/World/Ground','/World/Light','/World/CameraInterfaceFixture'}
    for prim in stage.Traverse():
        path = str(prim.GetPath())
        if path.startswith('/World/') and path.count('/') == 2:
            if path not in allowed:
                raise DriveCheckError('carrier_scene', 'Unexpected world role', path=path)
            objects.append(dict(path=path, type=str(prim.GetTypeName())))
        has_collision = prim.HasAPI(physics.CollisionAPI)
        if (path == '/World/CR12Carrier' or path.startswith('/World/CR12Carrier/')
                or path == '/World/CR12CarrierMount') and has_collision:
            raise DriveCheckError('carrier_scene', 'Carrier/mount must have no CollisionAPI', path=path)
        if not has_collision or physics.CollisionAPI(prim).GetCollisionEnabledAttr().Get() is False:
            continue
        if path.startswith('/World/CR12/'): robot.append(path)
        elif path == world['ground_path']: ground.append(path)
        else: unexpected.append(path)
    if len(expected) != 10 or set(robot) != expected or ground != [world['ground_path']] or unexpected:
        raise DriveCheckError('carrier_scene', 'Loaded collider set differs from original CR12 and ground',
                             actual=robot, expected=sorted(expected), unexpected=unexpected)
    if _clock(scene['sim']) != before:
        raise DriveCheckError('carrier_scene', 'Read-only composition admission crossed a physics boundary')
    scope = dict(status='SCENE_SCOPE_CONFIRMED', clock=list(before), robot_root='/World/CR12', robot_count=1,
        robot_colliders=sorted(robot), support_ground=world['ground_path'], external_obstacle_colliders=[],
        loaded_world_objects=sorted(objects,key=lambda x:x['path']), topology=topology,
        source='current composed stage roles and exact CollisionAPI traversal',
        coverage='loaded scene only; carrier/mount have no geometry; unknown physical maps excluded',
        robot_collider_set_matches_original_inspection=True, scene_mutation_performed=False,
        physics_steps=0, unknown_real_world_map='NOT_ASSESSED')
    revision = _digest(scope); scope['scene_identity_sha256'] = revision
    bounds = candidate_manifest()['bounds_B_m']
    footprint = CircleFootprint(tuple(bounds['lower']), tuple(bounds['upper']),
                               source='frozen strict_body_xy visual union collision; agv origin circle')
    obstacles = ObstacleMap((), source=scope['source'], revision=revision, scope=scope['coverage'],
                           state='CURRENT_OFFLINE_SNAPSHOT', explicit_empty_scene=True)
    path = check_path(((START_POSE[0], START_POSE[1], START_POSE[3]),
                       (END_POSE[0], END_POSE[1], END_POSE[3])), footprint=footprint,
        obstacle_map=obstacles, expected_map_revision=revision, source='short B0-to-B1 route; 120 integer ticks')
    if not path['path_admitted']:
        raise DriveCheckError('carrier_path', 'Short reference failed original circle path admission', result=path)
    return scope, path


class CarrierMotionControl(EnvelopeHoldControl):
    MAX_TICKS, RAW_NAME, ADMITTED_PHASE = MAX_TICKS, RAW_NAME, 'NAVIGATING'
    def __init__(self, context, mobile_manifest, runtime_manifest, *, provider=None, camera_pose_reader=None):
        self.clock_contract = None
        self.prepared_root = self.reference_sample = None
        self.scene_scope = self.path_admission = None
        self.scene_scope_digest = self.path_digest = None
        self.window_result = self.hold_result = None
        self.navigation_complete = self.parking_complete = False
        self.attempt_state = None
        self._unadvanced_failure_written = False
        if provider is None:
            scene, session = context.scene, context.session
            if scene.get('carrier_provider') is None or scene['info'].get('layout') != 'carrier_floating':
                raise DriveCheckError('carrier_setup', 'Initialized two-view carrier layout required')
            provider = NativeBaseProvider(scene['robot'], scene['info'], session.model,
                clock=lambda: _clock(scene['sim']), synchronize=scene['robot']._physics_sim_view.update_articulations_kinematic,
                physics_in_progress=lambda: bool(scene.get('mobile_physics_in_progress', False)),
                expected_device=str(scene['robot'].device), layout='carrier_floating',
                carrier_provider=scene['carrier_provider'])
        try:
            super().__init__(context, mobile_manifest, runtime_manifest, provider=provider, camera_pose_reader=camera_pose_reader)
        except BaseException as exc:
            # Host cannot yet own this object if its factory has not returned.
            # Preserve only already copied data; never retry a native getter.
            evidence = dict(error=str(exc), error_type=type(exc).__name__,
                category=getattr(exc, 'category', None), details=_plain(copy.deepcopy(getattr(exc, 'details', {}))),
                provider_summary=None, last_sample=None, source='cached_constructor_failure_no_native_reread')
            context.recorder.result['carrier_control_initialization_failure'] = evidence
            try:
                evidence['provider_summary'] = _plain(copy.deepcopy(provider.summary()))
                evidence['last_sample'] = _plain(copy.deepcopy(provider.last_sample))
            except BaseException as recording_exc:
                evidence['cache_copy_error'] = dict(error=str(recording_exc), error_type=type(recording_exc).__name__)
            raise
        self.window = MechanismWindow(self.plan, use_actual_envelope=True)
        self.hold = AgvParkingMonitor(self.plan, self.clock_contract)
        self.window_result = self.window.observe(0, self.actual['root_pose'], self.actual['q'])
    def _validate_runtime_manifest(self, value): validate_profile_manifest(value)
    def _make_writer(self):
        from _cr12_kinematic_carrier import CarrierMotionWriter
        self.plan = CarrierShortPlan(self.session.model)
        self.clock_contract = NativeClockContract(tuple(self.session.baseline), max_business_ticks=MAX_TICKS)
        return CarrierMotionWriter(self.provider, clock_contract=self.clock_contract)
    def _clock_matches(self, clock, business_step):
        self.clock_contract.evidence(clock, business_step); return True
    @property
    def transport_active(self): return self.phase in ('NAVIGATING','PARK','WINDOW_COMPLETE')
    @property
    def window_complete(self):
        return (self.failure is None and self.phase == 'WINDOW_COMPLETE' and self.last_fully_guarded_tick == MAX_TICKS
            and self.navigation_ticks == NAV_TICKS and self.hold_ticks == PARK_TICKS and self.hold.reached
            and self.hold.samples == 121 and self.writer.write_calls == NAV_TICKS
            and self.navigation_complete and self.parking_complete)
    def _admission_guard(self, sample):
        scope = copy.deepcopy(self.context.run.get('carrier_scene_scope'))
        path = copy.deepcopy(self.context.run.get('carrier_path_admission'))
        if not isinstance(scope,dict) or not isinstance(path,dict):
            raise DriveCheckError('carrier_scene', 'Observed composition/path evidence required')
        content = dict(scope); revision = content.pop('scene_identity_sha256',None)
        bounds = candidate_manifest()['bounds_B_m']
        footprint = CircleFootprint(tuple(bounds['lower']),tuple(bounds['upper']),
            source='frozen strict_body_xy visual union collision; agv origin circle').diagnostics()
        route = [[START_POSE[0],START_POSE[1],START_POSE[3]],[END_POSE[0],END_POSE[1],END_POSE[3]]]
        if (revision != _digest(content) or scope.get('status') != 'SCENE_SCOPE_CONFIRMED'
                or scope.get('clock') != list(sample['clock']) or scope.get('robot_root') != '/World/CR12'
                or scope.get('scene_mutation_performed') is not False or scope.get('robot_count') != 1
                or scope.get('external_obstacle_colliders') != [] or path.get('map_revision') != revision
                or path.get('status') != 'PATH_ADMITTED' or path.get('path_admitted') is not True
                or path.get('waypoints_xy_yaw') != route or path.get('footprint') != footprint
                or path.get('checked_segments') != 1 or path.get('blockers') != []):
            raise DriveCheckError('carrier_scene', 'Scene/path evidence differs from the declared short route')
        self.plan.validate_root_tracking(sample['root_pose'],0)
        self.scene_scope, self.path_admission = scope, path
        self.scene_scope_digest, self.path_digest = _digest(scope), _digest(path)
    def _target_guard(self):
        super()._target_guard()
        if self.scene_scope_digest is not None and (
                _digest(self.context.run.get('carrier_scene_scope')) != self.scene_scope_digest or
                _digest(self.context.run.get('carrier_path_admission')) != self.path_digest):
            raise DriveCheckError('carrier_scene', 'Frozen composition/path evidence changed')
    def _interval(self, sample, current):
        tick = self.session.index+1
        command = self.plan.sample(tick)['root_pose'] if tick <= NAV_TICKS else None
        return self.geometry.interval(sample['q'], sample['root_pose'], current, root_command=command, native_motion=True)
    def begin_physics_attempt(self):
        self.attempt_state = dict(attempted_business_tick=self.session.index+1,
            physics_clock_before=list(_clock(self.scene['sim'])),
            carrier_target_count_before=self.writer.write_calls)
    def prepare_tick(self):
        if self.attempt_state is None or self.attempt_state['attempted_business_tick'] != self.session.index+1:
            self.begin_physics_attempt()
        super().prepare_tick()
        tick = self.session.index+1
        if self.phase == 'NAVIGATING':
            if tick > NAV_TICKS or tick != self.navigation_ticks+1:
                raise DriveCheckError('carrier_budget', 'NAV requires ordered 1..120 targets')
            self.reference_sample = self.plan.sample(tick)
            self.prepared_root = self.writer.prepare(self.reference_sample['root_pose'],
                reference_twist_w=np.r_[self.reference_sample['link_linear_velocity_world'],
                                       self.reference_sample['angular_velocity_world']], navigation_tick=tick)
        elif self.phase != 'PARK' or self.navigation_ticks != NAV_TICKS or self.writer.write_calls != NAV_TICKS or self.prepared_root is not None:
            raise DriveCheckError('carrier_phase', 'PARK requires completed NAV with no pending target')
    def submit_root(self):
        self._controller_guard(self.generation_at_freeze+self.session.index+1)
        self.check_counts['command_commit'] += 1
        if self.phase == 'NAVIGATING':
            if self.prepared_root is None or self.writer.write_calls >= NAV_TICKS:
                raise DriveCheckError('carrier_target', 'NAV requires one owned admitted target')
            self.writer.submit(self.prepared_root)
        elif self.phase != 'PARK' or self.writer.pending is not None or self.writer.write_calls != NAV_TICKS:
            raise DriveCheckError('carrier_target', 'PARK forbids further target submission')
    def capture_post_physics(self):
        """Only raw native acquisition, before executor numerical guards."""
        try:
            return self.writer.capture_post_physics()
        finally:
            if self.provider.last_sample is not None:
                previous = self.actual
                self.actual = self.provider.last_sample
                if self.actual['clock'][0] > previous['clock'][0]:
                    distance = float(np.linalg.norm(self.actual['root_pose'][:3,3]-previous['root_pose'][:3,3]))
                    self.actual_path_length_m += distance
                    if self.phase == 'NAVIGATING': self.actual_navigation_path_length_m += distance
            if self.writer.last_record is not None:
                self.pending_row = copy.deepcopy(self.writer.last_record)
    def observe_physics(self):
        phase = self.phase
        try:
            result = self.writer.observe() if phase == 'NAVIGATING' else self.writer.observe_hold(self.plan.sample(NAV_TICKS)['root_pose'])
            self.actual, self.pending_row = result['sample'], copy.deepcopy(result['record'])
            self._assert_sample(self.actual,business_step=self.session.index+1)
            self.post_envelope = self.geometry.check(self.actual['q'],self.actual['root_pose'])
            self.check_counts['post_envelope'] += 1
            if phase == 'NAVIGATING':
                self.navigation_ticks += 1; self.prepared_root = None
                self.window_result = self.window.observe(self.navigation_ticks,self.actual['root_pose'],self.actual['q'])
            else: self.hold_ticks += 1
            margin = self.post_envelope['minimum_moving_margin_m']
            self.minimum_moving_margin_m = margin if self.minimum_moving_margin_m is None else min(margin,self.minimum_moving_margin_m)
        finally:
            if self.provider.last_sample is not None:
                self.actual = self.provider.last_sample
            if self.writer.last_record is not None: self.pending_row = copy.deepcopy(self.writer.last_record)
    def frame_guard(self, root):
        self.plan.validate_root_tracking(root,min(self.session.index+1,NAV_TICKS))
        self._target_guard(); self.check_counts['root_frame'] += 1
    def _after_camera_tick(self, tick):
        if tick['step'] == NAV_TICKS:
            if not self.window.passed or not self.writer.mechanism_window or not self.writer.mechanism_window['completed']:
                raise DriveCheckError('carrier_mechanism', 'Short NAV must demonstrate identifiable actual movement')
            self.navigation_complete = True; self.phase = 'PARK'; self._event('PARK')
        if self.phase == 'PARK':
            self.hold_result = self.hold.observe(tick['step'],self.actual)
            self.parking_complete = self.hold.reached
        if tick['step'] == MAX_TICKS and not (self.hold.reached and self.hold.samples == 121 and self.hold_ticks == 120):
            raise DriveCheckError('carrier_parking','Exactly120 new PARK ticks and121 samples required')
    def _flush_row(self, failure=None):
        if self.pending_row is None: self.pending_row = {}
        step = self.recorder.result.get('completed_physics_steps',0)
        reference = self.plan.sample(min(step,NAV_TICKS)) if step >= 0 else None
        attempt = self.execution_attempt_summary()
        self.pending_row.update(record_kind='physical_tick',
            physics_phase='NAVIGATING' if step <= NAV_TICKS else 'PARK',
            navigation_ticks=self.navigation_ticks, parking_new_ticks=self.hold_ticks,
            parking_samples=getattr(getattr(self,'hold',None),'samples',0),
            scene_identity_sha256=None if self.scene_scope is None else self.scene_scope['scene_identity_sha256'],
            scope_content_sha256=self.scene_scope_digest, path_identity_sha256=self.path_digest,
            carrier_target_submissions=self.writer.write_calls, cr12_root_pose_writes=0, cr12_root_velocity_writes=0,
            target_submitted_this_tick=attempt['target_submitted_this_attempt'],
            physics_occurred=attempt['physics_occurred'], execution_attempt=attempt, plan_id=self.plan.plan_id,
            reference_instantaneous_twist_w=None if reference is None else np.r_[reference['link_linear_velocity_world'],reference['angular_velocity_world']],
            reference_interval_twist_w=None if step <= 0 else np.r_[interval_velocity(
                self.plan.sample(min(step-1,NAV_TICKS))['root_pose'],self.plan.sample(min(step,NAV_TICKS))['root_pose'],NATIVE_DT)],
            provider_partial_raw_read=copy.deepcopy(getattr(self.provider,'partial_raw_read',None)))
        if failure is not None and not attempt['physics_occurred'] and not self._unadvanced_failure_written:
            # The preceding successful physical row remains immutable. This is
            # a failed next attempt, not another physics sample or a padded tick.
            row = dict(record_kind='failed_unadvanced_attempt', business_step=step,
                attempted_business_tick=attempt['attempted_business_tick'], execution_attempt=attempt,
                physics_occurred=False, target_submitted_this_tick=attempt['target_submitted_this_attempt'],
                native_sample_current=False, last_confirmed_native_clock=list(self.actual['clock']),
                fully_guarded=False, first_failure=copy.deepcopy(failure), goal_hash=self.goal_hash,
                binding=None if self.binding is None else self.binding.summary(),
                command_input=copy.deepcopy(self.command_input),
                q_cmd=list(self.session.submitted_q), dq_cmd=list(self.session.submitted_dq),
                guard_status={'post_physics_guards':'NOT_RUN'},
                writer_attempt_record=copy.deepcopy(self.writer.last_record),
                provider_partial_raw_read=copy.deepcopy(getattr(self.provider,'partial_raw_read',None)))
            with self.raw_path.open('a',encoding='utf-8') as stream:
                stream.write(json.dumps(_plain(row),allow_nan=False,separators=(',',':'))+'\n')
            self._unadvanced_failure_written = True
            return
        super()._flush_row(failure)
    def execution_attempt_summary(self):
        state = copy.deepcopy(self.attempt_state)
        current = list(_clock(self.scene['sim']))
        if state is None:
            return dict(attempted_business_tick=None, physics_clock_before=None, physics_clock_current=current,
                        carrier_target_count_before=self.writer.write_calls,
                        carrier_target_count_current=self.writer.write_calls,
                        target_submitted_this_attempt=False, physics_occurred=False)
        state.update(physics_clock_current=current, carrier_target_count_current=self.writer.write_calls,
            target_submitted_this_attempt=self.writer.write_calls > state['carrier_target_count_before'],
            physics_occurred=current[0] > state['physics_clock_before'][0])
        return state
    def carrier_summary(self):
        return _plain(dict(navigation_ticks=self.navigation_ticks, parking_new_ticks=self.hold_ticks,
            parking_samples=self.hold.samples, navigation_complete=self.navigation_complete, parking_complete=self.parking_complete,
            mechanism=self.window_result, native_mechanism=self.writer.mechanism_window, parking=self.hold_result,
            scene_scope=self.scene_scope,path_admission=self.path_admission,scope_content_sha256=self.scene_scope_digest,
            clock_contract=dict(candidate_clock_manifest(), initial_native_clock=list(self.clock_contract.initial_clock),
                                admitted_max_business_ticks=MAX_TICKS),
            carrier_target_budget=120,carrier_target_submissions=self.writer.write_calls,parking_target_submissions=0,
            execution_attempt=self.execution_attempt_summary(),
            ready_for_arm=False,actual_envelope_used=True,legacy_zero_q_contract_used=False))
    def envelope_hold_summary(self):
        result = super().envelope_hold_summary(); result['carrier_motion'] = self.carrier_summary(); return result
    def summary(self):
        result = super().summary()
        result.update(navigation_ticks=self.navigation_ticks,hold_ticks=self.hold_ticks,expected_path_length_m=.01,
            actual_navigation_path_length_m=self.actual_navigation_path_length_m,
            carrier_motion=self.carrier_summary(),moving_mechanism_pass=bool(self.navigation_complete))
        return result
    def diagnostic_summary(self):
        result = super().diagnostic_summary(); result['carrier_motion'] = self.carrier_summary()
        result['counters'].update(root_pose_writes=0,root_velocity_writes=0,
            carrier_target_submissions=self.writer.write_calls,parking_target_submissions=0)
        return result

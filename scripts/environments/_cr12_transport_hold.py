"""Explicit stationary diagnostic; original transport controller and guards remain owners."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import numpy as np
import _cr12_pose_control as pc
import _cr12_mobile_base_profile as mobile
from _cr12_mobile_execution import MobileExecutionControl, _plain
from _cr12_runtime_support import DriveCheckError

PROFILE = 'cr12_transport_hold_baseline_v1'
C0 = 'C0_NO_ROOT_SETTER'
C1 = 'C1_FIXED_B0_SETTER'
B0 = (0., 0., .053, 1., 0., 0., 0.)
MAX_TICKS = 120


def profile_manifest(intervention_id, comparison_contract):
    value = dict(profile=PROFILE, intervention_id=intervention_id,
        stationary_root_pose_wxyz=list(B0), maximum_business_ticks=120, warm_ticks=2,
        tree_timeout_seconds=900, constructor_timeout_seconds=180,
        comparison_contract=copy.deepcopy(comparison_contract))
    validate_manifest(value)
    return value


def validate_manifest(value):
    if not isinstance(value, dict) or value.get('profile') != PROFILE:
        raise ValueError('Explicit transport diagnostic profile required')
    if value.get('intervention_id') not in (C0, C1):
        raise ValueError('Only C0 and C1 are authorized')
    fields = dict(stationary_root_pose_wxyz=list(B0), maximum_business_ticks=120,
            warm_ticks=2, tree_timeout_seconds=900, constructor_timeout_seconds=180)
    if set(value) != set(fields) | {'profile','intervention_id','comparison_contract'}:
        raise ValueError('Unexpected diagnostic manifest fields')
    for key, expected in fields.items():
        if type(value.get(key)) is not type(expected) or value.get(key) != expected:
            raise ValueError('Frozen diagnostic differs: '+key)
    if any(type(v) is not float for v in value['stationary_root_pose_wxyz']):
        raise ValueError('Frozen B0 requires seven explicit float components')
    if not isinstance(value.get('comparison_contract'), dict) or not value['comparison_contract']:
        raise ValueError('Pre-registered comparison contract required')


class StationaryPlan:
    """Only base references change; original goal and all original thresholds remain."""
    def __init__(self, original):
        self.original = original
    def __getattr__(self, name):
        return getattr(self.original, name)
    def sample(self, tick):
        return self.original.sample(0)
    def validate_tracking(self, actual_root, tick, actual_q):
        return self.original.validate_tracking(actual_root, 0, actual_q)


class StationaryWindow:
    passed = False
    def observe(self, *args):
        return dict(status='NOT_APPLICABLE_STATIONARY_DIAGNOSTIC', passed=False,
                    native_moving_mechanism_pass=False)


class StationaryWriter:
    """Reuse one initialized writer; no extra native read, setter, or physics tick."""
    def __init__(self, original, reference, intervention):
        self.original = original
        self.reference = reference.copy()
        self.reference.setflags(write=False)
        self.intervention = intervention
    def __getattr__(self, name):
        return getattr(self.original, name)
    def prepare(self, pose, **kwargs):
        if self.intervention != C1 or not np.array_equal(pose, self.reference):
            raise DriveCheckError('transport_diagnostic', 'Only C1 may prepare frozen B0')
        return self.original.prepare(self.reference, **kwargs)
    def submit(self, token):
        if self.intervention != C1:
            raise DriveCheckError('transport_diagnostic', 'C0 forbids root pose submission')
        return self.original.submit(token)
    def observe(self):
        try:
            if self.intervention == C0:
                result = self.original.observe_hold(self.reference)
            else:
                self.original._ready()
                pending = self.original.pending
                if pending is None or not pending['submitted'] or not np.array_equal(pending['pose'], self.reference):
                    raise DriveCheckError('transport_diagnostic', 'C1 observation requires submitted fixed B0')
                # Original native checks; only the dynamic 120-tick movement qualification is N/A.
                result = self.original._observe(self.reference, np.zeros(6), moving=False)
            result['record']['mode'] = self.intervention
            return result
        finally:
            for row in (self.original.last_record, self.original.first_failure):
                if row is not None:
                    row['mode'] = self.intervention
    def summary(self):
        value = self.original.summary()
        value['stationary_diagnostic_observations'] = value.pop('hold_no_write_checks')
        value['mechanism_window'] = None
        value['moving_mechanism_qualification'] = 'NOT_APPLICABLE_STATIONARY_DIAGNOSTIC'
        return value


def _pose(value):
    p, q = pc.pose_to_wxyz(value)
    return np.r_[p, q].tolist()


class TransportHoldControl(MobileExecutionControl):
    def __init__(self, context, mobile_manifest, diagnostic):
        validate_manifest(diagnostic)
        super().__init__(context, mobile_manifest)
        self.diagnostic = copy.deepcopy(diagnostic)
        self.intervention = diagnostic['intervention_id']
        self.plan = StationaryPlan(self.plan)
        self.sweep.plan = self.plan
        self.window = StationaryWindow()
        self.window_result = self.window.observe()
        self.reference = self.plan.sample(0)['root_pose'].copy()
        if not np.allclose(_pose(self.reference), B0, rtol=0, atol=1e-15):
            raise DriveCheckError('transport_diagnostic', 'Original B0 differs from pre-App freeze')
        self.reference.setflags(write=False)
        self.writer = StationaryWriter(self.writer, self.reference, self.intervention)
        self.raw_path = Path(self.session.args.output_dir) / 'transport_hold_ticks.jsonl'
        self.raw_path.open('x', encoding='utf-8').close()
        self.pending_row = None
        self.command_input = None
        self.last_fully_guarded_tick = 0
        self.initial_snapshot = self._initial_snapshot()
        if self.initial_snapshot['clock'][0] != 2 or self.session.index != 0:
            raise DriveCheckError('transport_diagnostic', 'Original warm2/business0 initialization required')
        self.recorder.result['transport_diagnostic'] = self.diagnostic_summary()
        self.recorder.save()

    def _initial_snapshot(self):
        state, native = self.session.current_state(), self.writer.initial
        integrator = self.session.controller_ref
        value = dict(clock=list(native['clock']), business_tick=state['step'],
            q=state['q'], dq=state['dq'], q_cmd=state['q_cmd'], dq_cmd=state['dq_cmd'],
            q_cmd_provenance='session command cache initialized from original integrator',
            root_pose_wxyz=_pose(native['root_pose']), root_link_velocity_w=native['root_link_velocity_w'],
            root_com_velocity_w=native['root_com_velocity_w'],
            native_q=native['q'], native_dq=native['dq'],
            integrator_generation=integrator.generation, integrator_previous=integrator.previous,
            trust_anchor_q=integrator.initial_q, trust_radians=integrator.trust_radians,
            body_names=list(self.scene['robot'].body_names), joint_names=list(self.scene['robot'].joint_names),
            joint_ids=list(self.session.joint_ids), body_ids=copy.deepcopy(self.session.body_ids),
            collider_paths=[c['path'] for c in self.session.info['colliders']],
            camera_state=self.capture.summary(), camera_identity=self.camera_identity,
            native_provider=self.provider.summary(), body_link_poses={k:_pose(v) for k,v in native['body_poses'].items()},
            body_com_velocity_w=native['body_com_velocity_w'], body_link_velocity_w=native['body_link_velocity_w'],
            existing_initialization_readbacks={k:copy.deepcopy(self.recorder.result.get(k, 'UNKNOWN'))
                for k in ('initialization','initial_joint_state','physx_readback','root_anchor',
                          'external_forces_readbacks','simulation')},
            readback_time_semantics='existing setup readbacks retain their recorded phase; not new t0 getters',
            extra_force_or_torque='UNKNOWN_NOT_REQUESTED', transport_q=self.transport_q,
            goal_hash=self.goal_hash, dt=mobile.DT)
        robot = self.scene['robot']
        value['target_buffer_q'] = robot.data.joint_pos_target[0,self.session.joint_ids].detach().cpu().tolist()
        value['target_buffer_dq'] = robot.data.joint_vel_target[0,self.session.joint_ids].detach().cpu().tolist()
        value['target_buffer_provenance'] = 'read-only original cached target buffers; not independent native getter'
        return copy.deepcopy(_plain(value))

    @property
    def ready_for_arm(self):
        return False

    def prepare_tick(self):
        self._target_guard()
        if not self.transport_active or self.binding is None or self.navigation_ticks >= MAX_TICKS:
            raise DriveCheckError('transport_diagnostic', 'Diagnostic phase/budget forbids another tick')
        integrator = self.session.controller_ref
        self.command_input = _plain(dict(q=self.session.q.copy(), dq=self.session.dq.copy(),
            actual_q=self.session.q.copy(), actual_dq=self.session.dq.copy(), previous_cmd=integrator.previous,
            generation=integrator.generation, transport_q=self.transport_q, dt=mobile.DT,
            clock=list(self.actual['clock'])))
        self.last_guard = self.sweep.check_interval(self.navigation_ticks+1, self.actual['root_pose'], self.actual['q'])
        if self.intervention == C1:
            self.prepared = self.writer.prepare(self.reference, reference_twist_w=np.zeros(6),
                                                navigation_tick=self.navigation_ticks+1)

    def submit_root(self):
        if self.intervention == C1:
            self.writer.submit(self.prepared)
        elif self.prepared is not None or self.writer.pending is not None or self.writer.write_calls:
            raise DriveCheckError('transport_diagnostic', 'C0 must not prepare or submit root state')

    def _append(self, record):
        # Delay emission until original geometry/frame/render guards have run or failed.
        self.pending_row = {**(self.pending_row or {}), **copy.deepcopy(record or {})}

    def _flush_row(self, failure=None):
        step = self.recorder.result.get('completed_physics_steps', 0)
        if step <= 0 or self.last_raw_step == step:
            return
        row = dict(self.pending_row or {})
        row.update(business_step=step, intervention_id=self.intervention, mode=self.intervention,
            binding=None if self.binding is None else self.binding.summary(),
            command_input=copy.deepcopy(self.command_input), q_cmd=list(self.session.submitted_q),
            dq_cmd=list(self.session.submitted_dq), post_physics_q=self.session.q.copy(),
            post_physics_dq=self.session.dq.copy(), execution_phase=self.phase,
            goal_hash=self.goal_hash, actual_path_length_m=self.actual_path_length_m,
            transport_error_rad=(None if row.get('q') is None else
                np.abs(np.asarray(row['q'])-self.transport_q)),
            transport_constraint_limit_rad=mobile.TRANSPORT_Q_ERROR_RAD,
            guard_status={k:v for k,v in self.session.sample.items() if k.startswith('guard_')},
            check_order=['clock','joint','contact','native_clock_FK_J_twist_motion_FD',
                         'native_cache','transport','geometry','frame','render_clock','camera_off_mount'],
            native_maxima=copy.deepcopy(self.writer.maxima), native_check_counts=copy.deepcopy(self.writer.check_counts),
            render_count=self.session.stats['render_calls'],
            contact_max_force_n=(getattr(self.session,'force',None)
                if self.session.sample.get('guard_contact') == 'PASS' else None),
            first_failure=copy.deepcopy(failure), moving_mechanism_pass=False)
        if self.actual is not None:
            row.update(native_snapshot_clock=list(self.actual['clock']),
                native_snapshot_matches_business_tick=(self.actual['clock'][0] == self.initial_snapshot['clock'][0]+step),
                body_link_poses={k:_pose(v) for k,v in self.actual['body_poses'].items()},
                body_com_velocity_w=self.actual['body_com_velocity_w'],
                body_link_velocity_w=self.actual['body_link_velocity_w'])
        if failure is None:
            row.update(fully_guarded=True, transport_constraint_pass=True,
                frame_errors=copy.deepcopy(self.session.fixed_errors),
                minimum_arm_collision_z_m=self.session.minimum_z)
            self.last_fully_guarded_tick = step
        else:
            row.update(fully_guarded=False, transport_constraint_pass=(
                bool(np.all(np.abs(np.asarray(row['q'])-self.transport_q) <=
                            mobile.TRANSPORT_Q_ERROR_RAD+mobile.NUMERICAL_EPSILON))
                if row.get('q') is not None else None))
        with self.raw_path.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(_plain(row),allow_nan=False,separators=(',',':'))+'\n')
        self.last_raw_step, self.pending_row = step, None

    def after_tick(self, tick):
        super().after_tick(tick)
        self._flush_row()

    def activate_arm(self, tick):
        raise DriveCheckError('transport_diagnostic', 'Diagnostic never admits arm or Camera requests')

    def abort(self, exc):
        super().abort(exc)
        self._flush_row(self.failure)

    def summary(self):
        value = super().summary()
        value.update(diagnostic_profile=PROFILE, intervention_id=self.intervention,
            expected_path_length_m=0., mechanism_window=self.window_result,
            original_move_scan_pass=False, moving_mechanism_pass=False,
            last_fully_guarded_tick=self.last_fully_guarded_tick)
        return value

    def diagnostic_summary(self):
        steps = self.recorder.result.get('completed_physics_steps',0)
        category = None if self.failure is None else self.failure['category']
        reason = ('WINDOW_COMPLETE' if self.failure is None and steps == MAX_TICKS else
                  'TRANSPORT_GUARD' if category == 'mobile_transport' else
                  'OTHER_PHYSICAL_GUARD' if category and (category.startswith('mobile_') or
                      category in ('contact','geometry','frame','PHYSICS_GUARD','JOINT_GUARD')) else
                  'ENGINEERING_ERROR' if self.failure else 'RUNNING')
        return _plain(dict(**self.diagnostic, initial_snapshot=copy.deepcopy(self.initial_snapshot),
            completed_business_ticks=steps, stop_reason=reason, first_failure=copy.deepcopy(self.failure),
            transport_constraint_pass=(False if reason=='TRANSPORT_GUARD' else True if reason=='WINDOW_COMPLETE' else None),
            diagnostic_evidence_complete=(reason in ('WINDOW_COMPLETE','TRANSPORT_GUARD') and self.last_raw_step==steps),
            raw_path=str(self.raw_path), last_fully_guarded_tick=self.last_fully_guarded_tick,
            counters=dict(warm_ticks=self.initial_snapshot['clock'][0], physics_ticks=steps,
                root_pose_writes=self.writer.write_calls, root_velocity_writes=0, joint_state_writes=0,
                camera_begin_calls=self.capture.summary()['lifecycle']['begin_calls'],
                host_capture_request_starts=self.context.requests_started,
                camera_on_count=self.camera_on_during_navigation,
                render_calls=self.session.stats['render_calls'],
                command_submissions=self.session.stats['submitted_target_checks'],
                integrator_generation=self.session.controller_ref.generation),
            original_host_horizon=360, original_claim_admission_ticks=3132,
            diagnostic_cap_is_terminal_time_limit=False, original_move_scan_pass=False,
            moving_mechanism_pass=False, native=self.writer.summary()))

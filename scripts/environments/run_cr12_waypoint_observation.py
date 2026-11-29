"""Opt-in single-arc experiment with a frozen WORLD Scanner waypoint."""
import argparse
import hashlib
import inspect
import json
from pathlib import Path

import numpy as np

import _cr12_failure_closeout_contract as closeout
from _cr12_bounded_motion import CONFIG, LocalMotion, WaypointPositioning, frozen_joint_arrays, load_speed
from _cr12_formal_servo import author_drives
from _cr12_multi_robot_runtime import pc
from _cr12_standard_joint_servo import CONFIG as SERVO
from run_cr12_bounded_motion import MotionFixture, MotionRuntime, camera
from run_cr12_carrier_poisson_reference import close_reference
from run_cr12_carrier_transfer import candidate_outer_steps


CANDIDATE_T = 'S2_B_R5_A_R4_CANDIDATE_T'
SHARED_EXPERIMENT = 'S2_B_R5_A_R5_SHARED_SERVO'
SHARED_SERVO = SERVO.with_name('cr12_shared_joint_servo_r5_v1.json')


LONG_EXPERIMENT = 'S2_B_R5_A_R6_SHARED_SERVO_LONG_MOTION'
J1_EXPERIMENT = 'S2_B_R5_A_R8_SHARED_J1_SAME_REFERENCE'
J1_GROUP = camera.ROOT/'logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native'
J1_SERVO = J1_GROUP/'cr12_shared_j1_damping_r8_v1.json'
LONG_PROFILE = CONFIG.with_name('cr12_long_motion_r6_v1.json')
BATCH_SHORT = 'S2_B_R5_B_SHORT_REGRESSION'
BATCH_SERVO = SERVO.with_name('cr12_shared_joint_servo_r5b_v1.json')
WORK_PROFILE = CONFIG.with_name('cr12_proposed_work_motion_v1.json')


def long_motion_speed():
    overrides = json.loads(LONG_PROFILE.read_bytes())
    work = json.loads(WORK_PROFILE.read_bytes())
    assert overrides.pop('work_profile') == WORK_PROFILE.name
    assert overrides['servo_base'] == SHARED_SERVO.name
    assert set(work['robot_profile'].values()) == {'work'}
    limits = work['profiles']['work']['arm_joint_reference_limit_rad_s']
    assert len(limits) == 6 and len(set(limits)) == 1
    return dict(load_speed(), joint_reference_rad_s=limits[0], **overrides)


def observation_fixture(horizon, owned_s, speed, experiment=None):
    fixture = MotionFixture(horizon, owned_s, observation=True)
    expected = load_speed()
    if experiment == CANDIDATE_T:
        expected['joint_acceleration_rad_s2'] = 0.2
        fixture.LIMITS['cumulative_tree_s'] = 5400.
    elif experiment == BATCH_SHORT:
        fixture.servo_settings = json.loads(BATCH_SERVO.read_bytes())
        fixture.record_software_gains = True
        fixture.LIMITS['soft_resource_wall'] = True
        expected.update(servo_base=BATCH_SERVO.name, native_joint_rad_s=1.92, actual_joint_guard_rad_s=2.)
    elif experiment in (SHARED_EXPERIMENT, LONG_EXPERIMENT, J1_EXPERIMENT):
        if experiment in (LONG_EXPERIMENT, J1_EXPERIMENT):
            expected = long_motion_speed()
        servo_file = J1_SERVO if experiment == J1_EXPERIMENT else SHARED_SERVO
        expected['servo_base'] = servo_file.name
        fixture.servo_settings = dict(json.loads(servo_file.read_bytes()), max_velocity_rad_s=speed['native_joint_rad_s'])
        fixture.record_software_gains = True
        fixture.LIMITS['cumulative_tree_s'] = 7200.
    elif experiment is not None:
        raise ValueError('Unknown local waypoint experiment')
    if speed != expected:
        raise ValueError('Frozen speed configuration differs from the selected waypoint experiment')
    fixture.speed = dict(speed)
    return fixture


class WaypointRuntime(MotionRuntime):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.goal = None
        self.positioning = None
        self.eta_recorded = False
        self.waypoint_config = self.initial['waypoint_observation']

    def set_closeout_play_deadline(self, deadline_s):
        budget = self._failed_closeout_budget
        latest = min(budget['owned_hard_deadline_s'], budget['cumulative_hard_deadline_s']) - 70.
        actual = min(deadline_s, latest)
        self.profile.LIMITS['playing_s'] = actual - self.original_play_started_at
        super().set_closeout_play_deadline(actual)

    def _refresh_failure_deadlines(self):
        # Motion has been gated at latch. Keep the fixed failure origin and
        # the original raw owned/closing limits for every cleanup consumer.
        self.failed_closeout_deadlines = closeout.failure_deadlines(
            self._failed_closeout_budget, self.failure_at_s,
            previous=self.failed_closeout_deadlines, still_playing=False)
        return self.failed_closeout_deadlines

    def begin_waypoint_closeout(self):
        if self.failed_closeout_deadlines is not None:
            return self.failed_closeout_deadlines
        budget = self._failed_closeout_budget
        origin = budget['earlier_closing_started_s']
        if origin is None:
            origin = self._now()
        return closeout.failure_deadlines(budget, origin, still_playing=False)

    def observation_complete(self, samples):
        s = samples[self.scan_robot]
        clock = s['clock']
        if self.goal is None:
            base = np.array(s['body_poses']['agv'], copy=True)
            model = self.context['robots'][self.scan_robot]['model']
            self.goal = pc.scanner_from_ee(model.forward(self.initial['joint_endpoint'], base)['link_6'])
            if 'fixed_world_goal' in self.initial:
                self.goal = np.array(self.initial['fixed_world_goal'], copy=True)
            self.goal.setflags(write=False)
            self.event('waypoint_goal', clock=clock, base_world=base, target_world=self.goal,
                       guard_contract=getattr(self.motion,'positioning_contract',WaypointPositioning.contract))
        elapsed = self._now() - self.original_play_started_at
        if not self.eta_recorded and elapsed >= self.waypoint_config['expected_play_s']:
            self.eta_recorded = True
            self.event('waypoint_eta', clock=clock, consumed=self.submitted, elapsed_s=elapsed,
                       max_remaining_estimate_s=elapsed*(self.motion.total-self.submitted)/max(1,self.submitted))
        if self.submitted < self.motion.b_end:
            return False
        if self.submitted == self.motion.b_end:
            model = self.context['robots'][self.scan_robot]['model']
            self.positioning = WaypointPositioning(self.motion, model, s, self.goal,
                                                  self.profile.speed['actual_joint_guard_rad_s'])
            return False
        prior = self.servo_team.last[self.scan_robot]['step']
        try:
            observation = self.positioning.observe(s, prior)
        except pc.PoseCheckError:
            self.event('waypoint_observation', clock=clock, consumed=self.submitted, prior_step=prior,
                       monitor=self.positioning.monitor.last_sample)
            raise
        self.event('waypoint_observation', clock=clock, consumed=self.submitted, prior_step=prior,
                   monitor=observation)
        return self.positioning.monitor.reached


def sources(experiment=None):
    items = (LocalMotion, MotionRuntime, WaypointRuntime, MotionFixture, pc.stable_waypoint_sample,
             close_reference, candidate_outer_steps, closeout.failure_deadlines, closeout.active_owner_wait_budget,
             camera.CameraRuntime.begin_hold_measurement, author_drives)
    from _cr12_demo_reference import feedback_reference
    from _cr12_reselected_control import Timing
    from _cr12_speed_integration import MOTION, motion_config
    items += (feedback_reference, Timing, motion_config)
    paths = {Path(inspect.getfile(item)).resolve() for item in items} | {CONFIG.resolve(), SERVO.resolve(), MOTION.resolve()}
    if experiment in (LONG_EXPERIMENT, J1_EXPERIMENT):
        paths.update((LONG_PROFILE.resolve(), WORK_PROFILE.resolve()))
    if experiment in (SHARED_EXPERIMENT, LONG_EXPERIMENT, J1_EXPERIMENT):
        paths.add(SHARED_SERVO.resolve())
    if experiment == BATCH_SHORT:
        paths.add(BATCH_SERVO.resolve())
    if experiment == J1_EXPERIMENT:
        paths.add(J1_SERVO)
    return {p.relative_to(camera.ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--child',type=Path,required=True)
    folder=parser.parse_args().child
    f=json.loads((folder/'preflight.json').read_bytes())
    selected=sources(f.get('local_experiment'))
    if any(f['direct_input_sha256'][k]!=v for k,v in selected.items()):
        raise ValueError('Loaded waypoint sources or speed parameters differ from freeze')
    camera.atomic_compact_json(folder/'loaded_inputs.json',selected)
    fixture=observation_fixture(f['scenario']['horizon'],f['limits']['owned_tree_s'],f['local_speed'],f.get('local_experiment'))
    assert fixture.LIMITS==f['limits']
    fixture.joint_arrays=frozen_joint_arrays(f)
    if f.get('local_experiment') in (CANDIDATE_T, SHARED_EXPERIMENT, LONG_EXPERIMENT, J1_EXPERIMENT, BATCH_SHORT):
        assert fixture.servo_settings == f['servo_config']
        camera.atomic_compact_json(folder/'loaded_candidate.json',dict(
            experiment=f['local_experiment'], speed=fixture.speed, servo=fixture.servo_settings,
            joint_reference_file=f.get('joint_reference_file'),
            preflight_sha256=hashlib.sha256((folder/'preflight.json').read_bytes()).hexdigest()))
    camera.child(folder,selected_contract=fixture,isolated_runtime=WaypointRuntime)

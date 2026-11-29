"""Short local motion only. The caller supplies a frozen start and an owned deadline."""
import argparse
import copy
import json
from pathlib import Path

import numpy as np

import run_cr12_isolated_camera as camera
from _cr12_acceleration_diagnostic_contract import ACCELERATION_GATES
from _cr12_bounded_motion import LocalMotion, load_speed
from _cr12_formal_servo import author_drives
from _cr12_identifiable_translation_contract import pair_metrics, source_pose_metrics
from _cr12_identifiable_translation_runtime import TranslationGuardWriter
from _cr12_multi_robot_runtime import MultiRobotRuntime, pc, plain, scene
from _cr12_standard_joint_servo import settings
from _cr12_surface_contract import R4, SurfaceContract


class MotionFixture(SurfaceContract):
    def __init__(self, horizon, wall, *, observation=None):
        super().__init__(horizon, owned_wall=wall, task_wall=wall-120, input_path=R4)
        self.speed = load_speed()
        self.servo_settings = dict(settings(), max_velocity_rad_s=self.speed['native_joint_rad_s'])
        self.LIMITS['cumulative_tree_s'] = 3600. if observation else 1800.

    def apply_c1(self, stage, team, runtime):
        if list(runtime.robot_ids) != self.speed['robot_ids']:
            raise ValueError('Selected team differs from speed configuration')
        return author_drives(stage, team, runtime, speed=self.speed, servo_config=self.servo_settings)


def phases(segment, active=1):
    result=['IDLE_MAINTENANCE']*3
    result[active]='TRANSPORT_JOINT_HOLD' if segment=='B' else 'ARM_POSITIONING'
    return result


class MotionRuntime(camera.CameraRuntime):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.motion = LocalMotion(self.initial, self.profile.speed, getattr(self.profile, 'joint_arrays', None))
        self.submitted = 0
        self.finished_motion = False
        self.capability = None
        self.frozen_mount = None
        self.last_phase = 'INITIAL_HOLD'
        self.last_carrier = None

    def record(self, row):
        self.event('r5_fixture', **row)

    def persist(self):
        camera.atomic_compact_json(self.folder/'motion_status.json', plain(dict(
            submitted=self.submitted, total=self.motion.total, phase=self.last_phase,
            window_complete=self.finished_motion, first_failure=self.first_failure,
            camera_business_on=any(s.camera_on for s in self.slots))))

    def _initialize_team(self, demo):
        # The historical isolated servo entry writes measured DOFs after PLAY.
        # This entry has already authored its initial poses on the stopped Stage.
        MultiRobotRuntime._initialize_team(self, demo)

    def after_outer_update(self, outer):
        if self._initial_post is None and self.initialization_boundary_reached:
            stamp = self._idle_stamp()
            if stamp is not None and self.current_boundary_handoff.ready(stamp):
                self.start_clock = tuple(self.slots[self.scan_robot].sample['clock'])
                self.begin_hold_measurement(stamp)

    def geometry(self, samples, qs, carriers, phase, kind):
        slot_phases=phases(phase,self.scan_robot)
        checks = scene.validate_team_candidates(self.context, samples, qs, carriers, slot_phases)
        self.event('r5_geometry', kind=kind, clock=samples[0]['clock'], phase=phase,
                   result=scene.geometry_record(checks, slot_phases, list(samples[0]['clock'])))
        self.common_candidates += 1

    def feedback(self, slot, contacts):
        a, sample = slot.adapter, slot.sample
        if slot.previous is None:
            a.start_controller(sample)
            slot.writer = TranslationGuardWriter(a.provider)
            slot.last_target = np.array(sample['carrier']['pose'])
        else:
            if a.provider.read() is not sample:
                raise ValueError('Source cache lost its current physical boundary')
            slot.writer._reference = slot.last_target
            slot.writer._check_spatial(sample)
        a._validate_sample(sample)
        a.controller.check_actual(sample['q'], sample['dq'])
        self.servo_team.feedback(slot)
        failures = list(source_pose_metrics(sample)['failures'])
        pair = None
        if slot.previous is not None:
            from _cr12_speed_integration import work_for
            pair = pair_metrics(slot.previous, sample, root_linear_fd_revision=self.root_linear_fd_revision,work=work_for(self.scenario,slot.robot))
            for failure in pair['failures']:
                # The original isolated arm fixture records mounted model acceleration
                # during stationary arm activity. Moving Carrier checks are retained.
                if (slot.robot!=self.scan_robot or self.last_phase!='B') and failure['gate'] in ACCELERATION_GATES and np.isfinite(failure['value']):
                    self.event('r5_stationary_model_acceleration', robot_id=slot.robot, observation=failure)
                else:
                    failures.append(failure)
        response = {}
        if slot.robot==self.scan_robot:
            mount = pc.inverse_pose(sample['carrier']['pose']) @ sample['body_poses']['agv']
            if self.frozen_mount is None:
                self.frozen_mount = mount
                # One native interval may elapse before the first tensor getter.
                if np.max(np.abs(sample['q']-self.initial['q'])) > self.profile.speed['native_joint_rad_s']*pc.DT+.001:
                    raise ValueError('Stopped transport posture was not materialized on the first Native sample')
            if self.last_carrier is not None:
                for name, actual, expected, limits in (
                    ('carrier_packet',sample['carrier']['pose'],self.last_carrier,(1e-6,1e-6)),
                    ('root_tracking',sample['root_pose'],self.last_carrier,(.0005,.001)),
                    ('mount_propagation',mount,self.frozen_mount,(50e-6,.001))):
                    response[name] = pc.pose_error(actual,expected)
                    if any(v>limit for v,limit in zip(response[name],limits)):
                        failures.append(dict(gate=name, value=response[name], limit=limits))
        self.event('r5_source_checks', robot_id=slot.robot, source_ref=slot.source_ref, phase=self.last_phase,
                   actual_guard=a.controller.actual_speed_limit, response=response, failures=failures,
                   pair=None if pair is None else pair['metrics'], contact_complete=contacts['complete'],
                   spatial=slot.writer.maxima)
        if failures:
            raise ValueError(str(failures))

    def _carrier_submit(self, robot, target, indices):
        self._guard()
        slot = self.slots[robot]
        cap = self.capability
        if (robot!=self.scan_robot or cap is None or cap[0]!=self.native_clock()
                or cap[1] is not target or cap[2] is not indices or cap[3]!=slot.source_ref):
            raise ValueError('Local Carrier write differs from the owned prepared packet')
        self.capability = None
        self.event('r5_carrier_before', source_ref=slot.source_ref, target=target, view=hex(id(slot.adapter.raw_carrier)))
        result = slot.adapter.raw_carrier.set_kinematic_targets(target, indices)
        self._guard()
        if result is False or self.native_clock()!=cap[0]:
            raise ValueError('Native Carrier set failed or lost its clock')
        self.event('r5_carrier_return', source_ref=slot.source_ref, target=target, returned=result)
        return result

    def callback(self, demo, dt, original_target):
        self._guard()
        self.protocol_callback_attempts += 1
        if self.team is None:
            self._initialize_team(demo)
        packet = self.team.capture_boundary()
        self.event('m2_source_boundary', **packet)
        samples = packet['samples']
        for slot, sample in zip(self.slots,samples):
            slot.previous, slot.previous_ref = slot.sample, slot.source_ref
            slot.sample = sample
            slot.source_ref = self._source_ref(slot.robot,sample)
        self._current = dict(clock=self.clock())
        self._phase = self.clock()['phase']
        for slot, contacts in zip(self.slots,packet['contacts']):
            self.feedback(slot,contacts)
        if self.slots[0].previous is not None:
            self.geometry([s.previous for s in self.slots],[s['q'] for s in samples],
                          [s['carrier']['pose'] for s in samples],self.last_phase,'measured')
        self.geometry(samples,None,None,self.last_phase,'actual')
        self.initialization_boundary_reached = True
        self.protocol_callbacks += 1
        self.last_observed_callback = self.protocol_callbacks
        self.last_accepted = dict(clock=self.clock())
        self.last_observed = copy.deepcopy(self.last_accepted)
        reached = self.observation_complete(samples)
        if reached or self.submitted == self.motion.total:
            self.finished_motion = reached or 'waypoint_observation' not in self.initial
            self.event('r5_window_complete' if self.finished_motion else 'waypoint_observation_exhausted',
                       clock=self.native_clock(), steps=self.submitted)
            self.persist()
            self.seal()
            return
        n = self.submitted+1
        ref = self.motion.at(n)
        active = self.slots[self.scan_robot]
        proposals = [self.servo_team.prepare(s,reference=(ref['q'],ref['v']) if s is active else None)
                     for s in self.slots]
        targets = [None]*len(self.slots)
        send = self.motion.sends_carrier(n)
        if n==self.motion.warm+1:
            self.frozen_mount = pc.inverse_pose(active.sample['carrier']['pose']) @ active.sample['body_poses']['agv']
        if send:
            targets[self.scan_robot] = ref['carrier']
        self.geometry(samples,[p['q_ref'] for p in proposals],targets,ref['phase'],'nominal')
        limit = self.profile.speed['native_joint_rad_s']
        self.geometry(samples,[s['q']+pc.DT*np.clip(s['dq'],-limit,limit) for s in samples],
                      targets,ref['phase'],'predicted')
        self.event('r5_reference', n=n, clock=self.native_clock(), **ref)
        for s, p in zip(self.slots,proposals):
            self.servo_team.commit(s,p)
        if send:
            target = ref['packet'][None,:]
            indices = np.array([0],np.uint32)
            self.capability = (self.native_clock(),target,indices,active.source_ref)
            try:
                active.adapter.submit_carrier_target(target,indices)
            finally:
                self.capability = None
            self.last_carrier = active.last_target = ref['carrier']
        self.last_phase = ref['phase']
        self.submitted = n

    def observation_complete(self, samples):
        return False


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--child', type=Path, required=True)
    folder = parser.parse_args().child
    f = json.loads((folder/'preflight.json').read_bytes())
    if f['initial'].get('segments')==['A']:
        import hashlib
        import inspect
        from _cr12_bounded_motion import CONFIG
        from _cr12_standard_joint_servo import CONFIG as SERVO
        paths=[Path(inspect.getfile(item)).resolve() for item in
               (LocalMotion,MotionRuntime.after_outer_update,camera.CameraRuntime.begin_hold_measurement,author_drives)]
        selected={p.relative_to(camera.ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in paths+[CONFIG.resolve(),SERVO.resolve()]}
        if any(f['direct_input_sha256'][k]!=v for k,v in selected.items()) or load_speed()!=f['local_speed']:
            raise ValueError('Loaded child sources or speed parameters differ from CPU freeze')
        camera.atomic_compact_json(folder/'loaded_inputs.json',selected)
    camera.child(folder, selected_contract=MotionFixture(f['scenario']['horizon'],f['limits']['owned_tree_s']),
                 isolated_runtime=MotionRuntime)

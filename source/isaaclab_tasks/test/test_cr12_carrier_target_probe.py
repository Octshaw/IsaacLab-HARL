"""Actual pure protocol with an explicitly synthetic native/physics fixture."""
import copy
import math
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_carrier_target_probe as probe


class SyntheticWorld:
    def __init__(self, mode='normal', warm=2):
        self.mode = mode
        self.h = struct.unpack('f', struct.pack('f', probe.DT))[0]
        self.tick = self.callbacks = warm
        self.time = warm*self.h
        self.pose = [0.,0.,.053,0.,0.,0.,1.]
        self.twist = [0.]*6
        self.pending = None
        self.saved, self.order, self.buffers = [], [], []
        self.sets = self.steps = self.reads = 0
        self.clock_broken = False

    def clock(self):
        if self.clock_broken:
            raise RuntimeError('secondary clock failure')
        return dict(step=self.tick, time_s=self.time, callback_count=self.callbacks,
                    last_callback_dt_s=self.h if self.tick else None)

    def read(self):
        self.reads += 1
        self.order.append('read')
        if self.mode == 'read_exception' and self.sets:
            raise RuntimeError('native getter failure')
        pose = copy.deepcopy(self.pending if self.mode == 'echo' and self.pending is not None else self.pose)
        result = dict(clock=self.clock(), pose_xyzw=pose, raw_twist_w=list(self.twist),
            source=probe.NATIVE_SOURCE, view_path='/World/Carrier',
            metadata=dict(pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
                          device='cpu', evidence_kind='EXPLICIT_SYNTHETIC_NATIVE_DOUBLE'))
        if self.mode == 'source_echo':
            result['source'] = 'authored_usd_target'
        if self.mode == 'stale' and self.steps:
            result['clock']['step'] -= 1
        return result

    def save(self, row):
        self.order.append(row['event'])
        self.saved.append(copy.deepcopy(row))

    def factory(self, matrix):
        buffer = copy.deepcopy(matrix)
        self.buffers.append(buffer)
        return buffer

    def set(self, matrix):
        self.order.append('set')
        self.sets += 1
        assert self.saved[-1]['event'] == 'target_before'
        if self.mode == 'set_exception':
            raise RuntimeError('ordinary setter error without backend evidence')
        if self.mode == 'set_false':
            return False
        yaw = math.atan2(matrix[0][1], matrix[0][0])
        target = [matrix[3][0], matrix[3][1], matrix[3][2], 0.,0.,math.sin(yaw/2),math.cos(yaw/2)]
        self.pending = target
        if self.mode == 'teleport':
            self.pose = list(target)
        if self.mode == 'immediate_twist':
            self.twist = probe.interval_twist(self.pose, target, self.h)
        return True

    def step(self):
        self.order.append('step')
        self.steps += 1
        advance = 2 if self.mode == 'double_step' else 1
        if self.mode == 'over_budget':
            advance = 17
        self.tick += advance
        self.callbacks += advance
        self.time += advance*self.h
        if self.mode == 'callback_mismatch':
            self.callbacks -= 1
        if self.mode == 'step_and_clock_exception':
            self.clock_broken = True
            raise RuntimeError('primary dispatcher error')
        if self.pending is not None:
            old = list(self.pose)
            if self.mode != 'no_motion':
                self.pose = self.pending
            self.pending = None
            self.twist = probe.interval_twist(old, self.pose, self.h)
            if self.mode in ('zero_twist', 'immediate_twist') or (self.mode == 'second_zero' and self.steps == 2):
                self.twist = [0.]*6
        else:
            self.twist = [0.]*6
            if self.mode == 'hold_drift':
                self.pose[0] += 1e-4

    def make(self, **overrides):
        ports = dict(actual_reader=self.read, target_setter=self.set, step_once=self.step,
                     clock_reader=self.clock, evidence_sink=self.save, target_factory=self.factory)
        ports.update(overrides)
        return probe.CarrierTargetProbe(**ports)


class CarrierTargetProbeTests(unittest.TestCase):
    def test_three_targets_two_new_hold_ticks_and_native_callback_fd(self):
        world = SyntheticWorld()
        machine = world.make()
        result = machine.run()
        self.assertEqual(result['status'], probe.PASS)
        self.assertEqual((world.sets, world.steps), (3, 5))
        self.assertEqual((result['initialization_physics_ticks'], result['probe_physics_ticks'],
                          result['total_controlled_physics_ticks']), (2, 5, 7))
        self.assertEqual(result['target_consumption_observations'], 3)
        self.assertEqual(result['no_submission_hold_observations'], 2)
        assessments = [r for r in world.saved if r['event'] == 'target_assessment']
        self.assertTrue(all(r['actual_dt_s'] == world.h for r in assessments))
        self.assertNotEqual(world.h, probe.DT)
        self.assertAlmostEqual(assessments[0]['fd_twist_w'][0], .0001/world.h)
        holds = [r for r in world.saved if r['event'] == 'hold_assessment']
        self.assertEqual([r['new_clock']['step'] for r in holds], [6,7])
        self.assertTrue(all(r['no_target_call'] for r in holds))
        self.assertEqual(result['cr12_guards'], 'NOT_APPLICABLE')
        self.assertEqual(result['layers']['G_cr12_mounted_motion'], 'NOT_RUN')
        with self.assertRaises(probe.ProbeError):
            machine.run()

    def test_input_snapshot_is_actual_buffer_before_call_and_not_alias(self):
        world = SyntheticWorld()
        machine = world.make()
        machine.run()
        rows = [r for r in world.saved if r['event'] == 'target_before']
        for index, row in enumerate(rows):
            self.assertEqual(row['input']['matrix4x4'], probe.target_matrix(index))
            self.assertEqual(row['input']['metadata']['time_code'], 'default')
            self.assertEqual(row['pre_actual']['clock'], row['clock'])
        world.buffers[0][3][0] = 99.
        rows[0]['pre_actual']['pose_xyzw'][0] = 99.
        self.assertEqual(machine.rows[2]['event'], 'actual_read')
        frozen = next(r for r in machine.rows if r['event'] == 'target_before')
        self.assertEqual(frozen['input']['matrix4x4'], probe.target_matrix(0))
        self.assertEqual(frozen['pre_actual']['pose_xyzw'][0], 0.)

    def test_zero_twist_pose_match_is_not_consumption_and_stops(self):
        world = SyntheticWorld('zero_twist')
        result = world.make().run()
        self.assertEqual(result['status'], 'POST_STEP_POSE_MATCHED')
        self.assertEqual((world.sets, world.steps), (1,1))
        self.assertTrue(result['layers']['D_target_call_accepted'])
        self.assertFalse(result['layers']['E_target_consumption_observed'])
        self.assertEqual(result['post_step_pose_matches'], 1)
        self.assertEqual(result['failure']['category'], 'CONSUMPTION_NOT_ESTABLISHED')

    def test_echo_teleport_no_motion_and_invalid_actual_source_rejected(self):
        cases = [('echo','IMMEDIATE_RELOCATION',0), ('teleport','IMMEDIATE_RELOCATION',0),
                 ('no_motion','POST_STEP_TARGET_MISMATCH',1), ('source_echo','ACTUAL_SOURCE',0)]
        for mode, category, steps in cases:
            with self.subTest(mode=mode):
                world = SyntheticWorld(mode)
                result = world.make().run()
                self.assertEqual(result['failure']['category'], category)
                self.assertEqual(world.steps, steps)
                self.assertFalse(result['layers']['E_target_consumption_observed'])

    def test_call_exception_false_and_native_error_after_true_do_not_step(self):
        for mode in ('set_exception', 'set_false'):
            with self.subTest(mode=mode):
                world = SyntheticWorld(mode)
                result = world.make().run()
                self.assertEqual(world.steps, 0)
                self.assertEqual(result['target_call_attempts'], 1)
                self.assertFalse(result['layers']['D_target_call_accepted'])
                self.assertNotIn('UNSUPPORTED', result['failure']['category'])
        world = SyntheticWorld()
        def native_error():
            raise RuntimeError('same-run native error; no further getter or physics')
        result = world.make(after_target_return=native_error).run()
        self.assertEqual((result['target_call_attempts'], result['target_call_returns']), (1,1))
        self.assertEqual(world.steps, 0)
        self.assertTrue(result['layers']['D_target_call_accepted'])
        self.assertEqual(world.reads, 2)

    def test_earlier_consumption_positive_is_retained_on_later_failure(self):
        world = SyntheticWorld('second_zero')
        result = world.make().run()
        self.assertEqual(result['target_consumption_observations'], 1)
        self.assertTrue(result['layers']['E_target_consumption_observed'])
        self.assertFalse(result['layers']['F_repeated_target_and_no_submission_hold_observed'])
        self.assertFalse(result['all_targets_consumption_confirmed'])
        self.assertEqual(world.steps, 2)

    def test_immediate_native_motion_phase_can_support_post_fetch_zero(self):
        world = SyntheticWorld('immediate_twist')
        result = world.make().run()
        self.assertEqual(result['status'], probe.PASS)
        rows = [r for r in world.saved if r['event'] == 'target_assessment']
        self.assertTrue(all(r['native_twist_matches']['immediate']['matched'] for r in rows))
        self.assertTrue(all(not r['native_twist_matches']['post']['matched'] for r in rows))

    def test_clock_budgets_stale_packet_and_new_hold_observation(self):
        for mode in ('double_step','callback_mismatch','over_budget','stale','hold_drift'):
            with self.subTest(mode=mode):
                world = SyntheticWorld(mode)
                result = world.make().run()
                self.assertNotEqual(result['status'], probe.PASS)
                self.assertFalse(result['layers']['F_repeated_target_and_no_submission_hold_observed'])
        world = SyntheticWorld(warm=5)
        result = world.make().run()
        self.assertEqual(result['failure']['category'], 'INITIALIZATION_BUDGET')
        self.assertEqual((world.sets, world.steps), (0,0))

    def test_getter_or_recording_failure_preserves_primary_and_no_extra_dispatch(self):
        world = SyntheticWorld('read_exception')
        result = world.make().run()
        self.assertEqual(world.steps, 0)
        self.assertEqual(result['failure']['message'], 'native getter failure')
        world = SyntheticWorld('set_exception')
        def save(row):
            if row['event'] in ('target_exception','probe_stopped'):
                raise ValueError('secondary serialization failure')
            world.save(row)
        result = world.make(evidence_sink=save).run()
        self.assertIn('ordinary setter error', result['failure']['message'])
        self.assertEqual(world.steps, 0)
        self.assertTrue(result['secondary_errors'])
        world = SyntheticWorld('step_and_clock_exception')
        result = world.make().run()
        self.assertEqual(result['failure']['message'], 'primary dispatcher error')
        self.assertEqual(world.steps, 1)
        self.assertTrue(result['secondary_errors'])

    def test_frozen_metadata_and_pre_call_durable_write_cannot_be_skipped(self):
        world = SyntheticWorld()
        def serialize(buffer):
            return dict(matrix4x4=buffer, metadata=dict(api='RigidBodyView.set_kinematic_targets'))
        result = world.make(target_serializer=serialize).run()
        self.assertEqual(result['failure']['category'], 'INPUT_INVALID')
        self.assertEqual((world.sets, world.steps), (0,0))
        world = SyntheticWorld()
        def save(row):
            if row['event'] == 'target_before':
                raise OSError('durable input write failed')
            world.save(row)
        result = world.make(evidence_sink=save).run()
        self.assertEqual((world.sets, world.steps), (0,0))
        self.assertEqual(result['failure']['message'], 'durable input write failed')
        p = probe.profile_manifest()
        self.assertEqual((p['max_initialization_ticks'],p['max_probe_ticks'],p['max_total_ticks'],p['max_target_calls']), (4,12,16,4))
        self.assertEqual(len(set(probe.TARGETS)), 3)
        self.assertTrue(all(0 < abs(x) <= .001 and abs(yaw) <= math.radians(.1) for x,yaw in probe.TARGETS))

    def test_input_or_journal_cannot_hide_physics_before_setter_or_dispatch(self):
        for port in ('factory', 'target_before', 'physics_before'):
            with self.subTest(port=port):
                world = SyntheticWorld()
                def factory(matrix):
                    if port == 'factory':
                        world.step()
                    return world.factory(matrix)
                def save(row):
                    world.save(row)
                    if row['event'] == port:
                        world.step()
                result = world.make(target_factory=factory, evidence_sink=save).run()
                self.assertEqual(result['failure']['category'], 'CLOCK_INVALID')
                self.assertEqual(world.steps, 1)
                self.assertEqual(result['probe_step_attempts'], 0)
                self.assertEqual(world.sets, 1 if port == 'physics_before' else 0)


if __name__ == '__main__':
    unittest.main()

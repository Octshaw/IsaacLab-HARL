"""Real GC helper, Torch CPU buffers, explicitly synthetic native/physics ports.

No Kit, native simulation, CUDA operation, or previous physical qualification.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import torch
import _cr12_carrier_gc_probe as gc


def descriptor(tensor):
    return dict(dtype=str(tensor.dtype), device=str(tensor.device),
                shape=list(tensor.shape), contiguous=tensor.is_contiguous())


class Fixture:
    """CPU tensor allocation is real; all dynamics/getter ports are synthetic."""
    def __init__(self, mode='zero', initialization=2):
        self.mode = mode
        self.tick = initialization
        self.h = gc.NATIVE_DT
        self.time = self.tick * self.h
        self.pose = torch.tensor([[0., 0., .053, 0., 0., 0., 1.]], dtype=torch.float32)
        self.twist = torch.zeros((1, 6), dtype=torch.float32)
        self.pending = None
        self.rows = []
        self.buffers = []
        self.calls = self.steps = self.reads = 0
        self.after_calls = 0
        self.return_value = None
        self.on_sink = self.on_read = self.on_step = self.on_factory = self.on_serialize = None
        self.on_after = None

    def clock(self):
        return dict(step=self.tick, callback_count=self.tick, time_s=self.time,
                    last_callback_dt_s=self.h if self.tick else None)

    def advance(self):
        self.tick += 1
        self.time += self.h

    def read(self):
        self.reads += 1
        packet = dict(clock=self.clock(), pose_xyzw=self.pose[0].tolist(),
            raw_twist_w=self.twist[0].tolist(), source='native_rigid_body_view',
            view_path='/World/Carrier', metadata=dict(pose_api='RigidBodyView.get_transforms',
                twist_api='RigidBodyView.get_velocities', backend_ordinal=-1,
                cpu_copy_from_cuda=False, pose_descriptor=descriptor(self.pose),
                twist_descriptor=descriptor(self.twist), fixture='SYNTHETIC_NATIVE_PORTS'))
        if self.on_read:
            self.on_read(packet)
        return packet

    def factory(self, requested):
        pair = (torch.tensor([requested], dtype=torch.float32, device='cpu'),
                torch.tensor([0], dtype=torch.int32, device='cpu'))
        self.buffers.append(pair)
        if self.on_factory:
            self.on_factory(pair)
        return pair

    def serialize(self, pair):
        target, index = pair
        packet = dict(target=target.clone().tolist(), indices=index.clone().tolist(),
            metadata=dict(api=gc.SETTER_API, frame='world', body_path='/World/Carrier',
                          target=descriptor(target), indices=dict(descriptor(index),
                          logical_dtype='uint32', descriptor_dtype='int32')))
        if self.on_serialize:
            self.on_serialize(packet)
        return packet

    def setter(self, pair):
        self.calls += 1
        target, indices = pair
        self.pending = target.clone()
        if self.mode == 'teleport':
            self.pose.copy_(target)
        elif self.mode == 'call_exception':
            raise RuntimeError('synthetic backend exception')
        elif self.mode == 'setter_step':
            self.advance()
        elif self.mode == 'mutate_buffer':
            target.fill_(123.)
            indices.fill_(99)
        return self.return_value

    def after(self):
        self.after_calls += 1
        if self.on_after:
            self.on_after()

    def step(self):
        self.steps += 1
        previous = self.pose[0].tolist()
        if self.pending is not None and self.mode != 'no_motion':
            self.pose.copy_(self.pending)
        self.pending = None
        if self.mode == 'nonzero_raw':
            self.twist[0].copy_(torch.tensor([9., 8., 7., 6., 5., 4.]))
        elif self.mode == 'fd_raw':
            self.twist[0].copy_(torch.tensor(gc.interval_twist(previous, self.pose[0].tolist(), self.h)))
        self.advance()
        if self.on_step:
            self.on_step()

    def sink(self, row):
        self.rows.append(copy.deepcopy(row))
        if self.on_sink:
            self.on_sink(row)

    def make(self):
        return gc.CarrierGCProbe(actual_reader=self.read, target_setter=self.setter,
            step_once=self.step, clock_reader=self.clock, evidence_sink=self.sink,
            target_factory=self.factory, target_serializer=self.serialize,
            after_target_return=self.after)


class CarrierGCProbeTests(unittest.TestCase):
    def test_three_targets_reverse_and_two_hold_zero_raw_complete_pose_only(self):
        f = Fixture()
        p = f.make()
        result = p.run()
        self.assertEqual(result['status'], gc.PASS)
        self.assertEqual((f.calls, f.steps, f.reads), (3, 5, 14))
        self.assertEqual(result['total_controlled_physics_ticks'], 7)
        self.assertEqual(result['velocity_phase_status'], 'VELOCITY_PHASE_NOT_ESTABLISHED')
        self.assertEqual(result['layers']['F_velocity_phase_evidence'], gc.VELOCITY_STATUS)
        responses = [row for row in f.rows if row['event'] == 'target_assessment']
        self.assertEqual(len(responses), 3)
        self.assertGreater(responses[0]['fd_twist_w'][0], 0)
        self.assertLess(responses[2]['fd_twist_w'][0], 0)
        self.assertTrue(all(row['raw_post_twist_w'] == [0.]*6 for row in responses))
        holds = [row for row in f.rows if row['event'] == 'hold_assessment']
        self.assertEqual([row['new_clock']['step'] for row in holds], [6, 7])
        self.assertTrue(all(row['stable'] and row['no_target_call'] for row in holds))
        self.assertTrue(all(row['returned'] is None for row in f.rows if row['event'] == 'target_return'))
        self.assertTrue(result['layers']['E_repeated_target_and_no_submission_hold'])
        self.assertEqual(gc.profile_manifest()['max_resets'], 1)
        with self.assertRaises(gc.ProbeError):
            p.run()

    def test_finite_raw_phase_is_never_silently_qualified(self):
        for mode in ('nonzero_raw', 'fd_raw'):
            with self.subTest(mode=mode):
                f = Fixture(mode)
                result = f.make().run()
                self.assertEqual(result['status'], gc.PASS)
                self.assertEqual(result['velocity_phase_status'], gc.VELOCITY_STATUS)

    def test_actual_cpu_tensor_input_snapshot_does_not_alias_mutated_buffer(self):
        f = Fixture('mutate_buffer')
        p = f.make()
        self.assertEqual(p.run()['status'], gc.PASS)
        packets = [r['input'] for r in f.rows if r['event'] == 'target_before']
        for i, packet in enumerate(packets):
            self.assertEqual(packet['target'], [gc.submitted_pose(i)])
            self.assertEqual(packet['indices'], [0])
            self.assertEqual(packet['metadata']['indices']['descriptor_dtype'], 'int32')
            self.assertEqual(packet['metadata']['target']['device'], 'cpu')
            self.assertTrue(torch.all(f.buffers[i][0] == 123.))
            saved_hash = packet.pop('sha256')
            self.assertEqual(saved_hash, gc._digest(packet))
        f.rows[0]['profile']['name'] = 'caller mutation'
        self.assertEqual(p.rows[0]['profile']['name'], gc.PROFILE_NAME)

    def test_none_return_native_latch_and_rejected_call_do_not_dispatch(self):
        for kind in ('false', 'exception', 'native_after_return'):
            with self.subTest(kind=kind):
                f = Fixture('call_exception' if kind == 'exception' else 'zero')
                if kind == 'false':
                    f.return_value = False
                if kind == 'native_after_return':
                    def reject():
                        raise RuntimeError('synthetic same-call plugin error')
                    f.on_after = reject
                result = f.make().run()
                self.assertEqual((f.calls, f.steps), (1, 0))
                self.assertEqual(result['target_call_returns'], 0 if kind == 'exception' else 1)
                self.assertEqual(result['target_call_accepted_count'], 0)
                self.assertFalse(result['layers']['C_target_call_accepted'])
                self.assertFalse(result['layers']['D_physics_coupled_target_pose_response'])

    def test_teleport_no_motion_and_echo_reject_at_first_boundary(self):
        for mode in ('teleport', 'no_motion', 'echo'):
            with self.subTest(mode=mode):
                f = Fixture(mode)
                if mode == 'echo':
                    def echo(packet):
                        packet['source'] = 'target_cache'
                    f.on_read = echo
                result = f.make().run()
                self.assertEqual(result['status'], 'STOPPED')
                self.assertEqual(f.steps, 1 if mode == 'no_motion' else 0)
                self.assertEqual(result['post_step_pose_matches'], 0)
                if mode == 'no_motion':
                    assessment = next(row for row in f.rows if row['event'] == 'target_assessment')
                    self.assertEqual(assessment['fd_twist_w'], [0.]*6)
                    self.assertFalse(assessment['post_step_pose_matched'])
                    self.assertFalse(assessment['physics_coupled_pose_response'])
                    self.assertGreater(assessment['reference_interval_twist_w'][0], 0)

    def test_native_cpu_origin_and_backend_metadata_are_required(self):
        for kind in ('cuda_descriptor', 'copied_from_cuda', 'ordinal', 'wrong_shape', 'identity_changed'):
            with self.subTest(kind=kind):
                f = Fixture()
                def corrupt(packet):
                    m = packet['metadata']
                    if kind == 'cuda_descriptor': m['pose_descriptor']['device'] = 'cuda:0'
                    elif kind == 'copied_from_cuda': m['cpu_copy_from_cuda'] = True
                    elif kind == 'ordinal': m['backend_ordinal'] = 0
                    elif kind == 'wrong_shape': m['twist_descriptor']['shape'] = [6]
                    elif f.reads > 1: m['fixture'] = 'another view'
                f.on_read = corrupt
                result = f.make().run()
                self.assertEqual(result['failure']['category'], 'ACTUAL_SOURCE')
                self.assertEqual((f.calls, f.steps), (0, 0))

    def test_actual_target_and_index_descriptors_and_values_are_enforced(self):
        for kind in ('dtype', 'device', 'shape', 'indices', 'target', 'frame', 'contiguous'):
            with self.subTest(kind=kind):
                f = Fixture()
                def corrupt(packet):
                    if kind == 'indices': packet['indices'] = [0, 0]
                    elif kind == 'target': packet['target'][0][0] = 0.1
                    elif kind == 'frame': packet['metadata']['frame'] = 'local'
                    else: packet['metadata']['target'][kind] = {'dtype':'torch.float64', 'device':'cuda:0',
                        'shape':[7], 'contiguous':False}[kind]
                f.on_serialize = corrupt
                result = f.make().run()
                self.assertEqual(result['failure']['category'], 'INPUT_INVALID')
                self.assertEqual((f.calls, f.steps), (0, 0))

    def test_input_and_journal_hidden_steps_are_rejected_before_next_dispatch(self):
        for phase in ('factory', 'target_before', 'physics_before', 'target_assessment'):
            with self.subTest(phase=phase):
                f = Fixture()
                if phase == 'factory':
                    f.on_factory = lambda pair: f.advance()
                else:
                    f.on_sink = lambda row: f.advance() if row['event'] == phase else None
                result = f.make().run()
                self.assertEqual(result['failure']['category'], 'CLOCK_INVALID')
                self.assertLessEqual(f.calls, 1)
                self.assertLessEqual(f.steps, 1)
                self.assertFalse(result['target_pose_protocol_complete'])

    def test_clock_initialization_extra_step_reset_and_callback_dt_are_rejected(self):
        for kind in ('init_over', 'double_step', 'reset', 'wrong_h', 'stale_read', 'setter_step'):
            with self.subTest(kind=kind):
                f = Fixture('setter_step' if kind == 'setter_step' else 'zero', 5 if kind == 'init_over' else 2)
                if kind == 'double_step': f.on_step = f.advance
                if kind == 'reset': f.on_step = lambda: setattr(f, 'tick', 0)
                if kind == 'wrong_h': f.h = gc.DT
                if kind == 'stale_read': f.on_read = lambda p: p['clock'].update(step=0, callback_count=0)
                result = f.make().run()
                self.assertEqual(result['status'], 'STOPPED')
                self.assertLessEqual(f.steps, 1)
                self.assertLessEqual(f.calls, 1)
        f = Fixture(initialization=4)
        self.assertEqual(f.make().run()['total_controlled_physics_ticks'], 9)

    def test_partial_nonfinite_and_stale_actual_are_retained_without_command_fill(self):
        for kind in ('partial', 'nonfinite'):
            with self.subTest(kind=kind):
                f = Fixture()
                def corrupt(packet):
                    if f.steps:
                        if kind == 'partial':
                            exc = RuntimeError('synthetic twist getter failed')
                            exc.partial_actual = dict(clock=f.clock(), pose_xyzw=packet['pose_xyzw'],
                                                      raw_twist_w='UNKNOWN')
                            raise exc
                        packet['raw_twist_w'][0] = float('nan')
                f.on_read = corrupt
                result = f.make().run()
                self.assertEqual(result['status'], 'STOPPED')
                self.assertEqual(f.steps, 1)
                self.assertEqual(result['physics_coupled_pose_responses'], 0)
                json.dumps(result, allow_nan=False)
                self.assertEqual(result['last_complete_actual']['clock']['step'], 2)
                self.assertEqual(result['last_raw_actual']['clock']['step'], 3)
                if kind == 'nonfinite':
                    self.assertEqual(result['last_raw_actual']['raw_twist_w'][0], {'nonfinite':'nan'})

    def test_pre_state_and_hold_drift_fail_without_extra_calls(self):
        for kind in ('pre_drift', 'hold_drift'):
            with self.subTest(kind=kind):
                f = Fixture()
                if kind == 'pre_drift':
                    def drift(packet):
                        if f.reads == 5: packet['pose_xyzw'][0] += 2e-6
                    f.on_read = drift
                else:
                    def drift():
                        if f.steps == 4: f.pose[0, 0] += 2e-6
                    f.on_step = drift
                result = f.make().run()
                self.assertEqual(result['status'], 'STOPPED')
                self.assertEqual((f.calls, f.steps), (1, 1) if kind == 'pre_drift' else (3, 4))
                self.assertEqual(result['no_submission_hold_observations'], 0)

    def test_prior_positive_prefix_is_preserved_on_later_failure(self):
        f = Fixture()
        def miss_second():
            if f.steps == 2: f.pose[0, 0] = 0.
        f.on_step = miss_second
        result = f.make().run()
        self.assertEqual((result['physics_coupled_pose_responses'], f.calls, f.steps), (1, 2, 2))
        self.assertFalse(result['layers']['D_physics_coupled_target_pose_response'])
        self.assertFalse(result['layers']['E_repeated_target_and_no_submission_hold'])

    def test_durable_input_failure_blocks_call_and_secondary_preserves_primary(self):
        for phase in ('target_before', 'target_exception'):
            with self.subTest(phase=phase):
                f = Fixture('call_exception' if phase == 'target_exception' else 'zero')
                def fail(row):
                    if row['event'] in (phase, 'probe_stopped'):
                        raise OSError('synthetic evidence sink failed')
                f.on_sink = fail
                result = f.make().run()
                self.assertEqual(f.steps, 0)
                self.assertEqual(f.calls, 1 if phase == 'target_exception' else 0)
                self.assertEqual(result['failure']['exception_type'], 'RuntimeError' if f.calls else 'OSError')
                self.assertIn('secondary_recording_error', result['failure'])

    def test_antipodal_quaternion_and_original_usd_profile_are_preserved(self):
        f = Fixture()
        def antipodal(packet):
            packet['pose_xyzw'][3:] = [-x for x in packet['pose_xyzw'][3:]]
        f.on_read = antipodal
        self.assertEqual(f.make().run()['status'], gc.PASS)
        import _cr12_carrier_target_probe as old
        self.assertEqual(old.profile_manifest()['max_probe_ticks'], 12)
        self.assertEqual(old.SETTER_API, 'UsdGeom.XformOp.Set')
        self.assertNotEqual(old.PROFILE_NAME, gc.PROFILE_NAME)
        self.assertFalse(any(k.startswith(('omni.', 'isaacsim.', 'isaaclab.', 'carb.')) for k in sys.modules))


if __name__ == '__main__':
    unittest.main(verbosity=2)

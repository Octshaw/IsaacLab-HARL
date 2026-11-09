"""Accepted A/B/C candidates recomputed by current production pure functions.

The pinned compact input is HISTORICAL_ACTUAL from the accepted single-task
run. B is an input trajectory; C is NOMINAL FK, retaining historical dq only
as a pointwise input. No native response or live controller is reconstructed.
Only this CPU test reads the dated cache; production has no such dependency.
"""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_pose_control as pc
import _cr12_task_station_planar_contract as planar
import _cr12_task_station_planar_handoff as handoff
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_transport_envelope import DEFAULT_URDF
from _cr12_two_task_fixture import world_goal, station
from _cr12_acceleration_diagnostic_contract import TWO_TASK_PROFILE

CACHE = ROOT/'logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/history_terminal_cache.json'
CACHE_SHA256 = 'a44ca685bd5ffae9cc018dca8045c0d01fb8d420e1349d10a20bd1718e833af9'
ACCEPTED_TARGET_SHA256 = '550b22e7ec16912b4494c21eac6a67ed35dccf305469d20c224882d283f70450'
NUMERIC = {}


class ReadonlyHistoricalIntegrator(pc.CommandIntegrator):
    """Numerical snapshot for propose only, never a runtime transfer entry."""
    def __init__(self, state):
        super().__init__(state['initial_q'], limits=state['limits'])
        np.testing.assert_array_equal(self.trust_radians, state['trust_radians'])
        self._previous = np.asarray(state['previous'], dtype=np.float32).copy()
        self.generation = int(state['generation'])

    def commit(self, *args, **kwargs):
        raise RuntimeError('Historical CPU snapshot has no commit or native path')


class TwoTaskCandidateMathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = CACHE.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == CACHE_SHA256
        cls.cache = json.loads(raw)
        assert cls.cache['evidence_kind'] == 'HISTORICAL_ACTUAL'
        cls.sample = copy.deepcopy(cls.cache['sample'])
        for key in ('q', 'dq', 'root_pose', 'jacobian', 'com_local', 'body_link_velocity_w'):
            cls.sample[key] = np.asarray(cls.sample[key], dtype=float)
        cls.sample['body_poses'] = {k: np.asarray(v, dtype=float) for k,v in cls.sample['body_poses'].items()}
        cls.sample['carrier']['link_velocity_w'] = np.asarray(cls.sample['carrier']['raw_twist'], dtype=float)
        cls.model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
        cls.plan = planar.compile_trajectory(cls.sample, task_id=1, profile=TWO_TASK_PROFILE)

    def snapshot(self):
        return ReadonlyHistoricalIntegrator(self.cache['controller'])

    def test_A_historical_actual_joint_hold_keeps_previous_and_nonzero_actual_dq(self):
        control = self.snapshot(); before = control.previous
        generation = control.generation; sample = self.sample
        proposal = control.propose(sample['q'], sample['dq'], sample['q'].copy())
        np.testing.assert_array_equal(proposal.q, before)
        np.testing.assert_array_equal(proposal.q, self.cache['native_targets']['position'])
        np.testing.assert_array_equal(proposal.dq, np.zeros(6))
        self.assertTrue(np.any(sample['dq']))
        self.assertGreater(float(np.max(np.abs(proposal.q-sample['q']))), .00125)
        np.testing.assert_array_equal(control.previous, before)
        self.assertEqual(control.generation, generation)
        with self.assertRaises(pc.PoseCheckError):
            control._proposal_limits(sample['q'], sample['q'])
        bad_dq = sample['dq'].copy(); bad_dq[0] = .251
        with self.assertRaises(pc.PoseCheckError):
            control.propose(sample['q'], bad_dq, sample['q'])
        NUMERIC['A'] = dict(evidence_kind='HISTORICAL_ACTUAL_POINTWISE_CPU',
            generation=generation, q_cmd=proposal.q.tolist(), dq_cmd=proposal.dq.tolist(),
            max_qcmd_actual_rad=float(np.max(np.abs(proposal.q-sample['q']))),
            actual_dq=sample['dq'].tolist(), native_calls=0, commits=0)

    def test_B_current_formal_compiler_matches_accepted903_packet_bytes(self):
        plan = self.plan
        self.assertEqual(plan['metrics']['target_sha256'], ACCEPTED_TARGET_SHA256)
        self.assertEqual(plan['metrics']['submissions'], 903)
        self.assertEqual(plan['metrics']['measurements'], 903)
        self.assertEqual(plan['metrics']['no_submission'], 0)
        np.testing.assert_array_equal(plan['targets_xyzw'][0], self.sample['carrier']['pose_xyzw'])
        np.testing.assert_array_equal(plan['targets_xyzw'][900], plan['targets_xyzw'][901])
        np.testing.assert_array_equal(plan['targets_xyzw'][901], plan['targets_xyzw'][902])
        self.assertTrue(planar.station_metrics(plan['A'][-1], station(1))['passed'])
        residual = planar.residual_budget(self.sample, plan)
        self.assertTrue(residual['passed'])
        NUMERIC['B'] = dict(evidence_kind='NOMINAL_FLOAT32_INPUT_NOT_NATIVE_RESPONSE',
            target_sha256=plan['metrics']['target_sha256'], first_packet=plan['targets_xyzw'][0].tolist(),
            last_packet=plan['targets_xyzw'][-1].tolist(), submissions=903, residual_budget=residual,
            extra_native_calls=0)

    def test_C_nominal_second_endpoint_current_DLS_uses_first_reference_DT(self):
        sample = copy.deepcopy(self.sample); root = self.plan['A'][-1]
        sample['root_pose'] = root.copy()
        sample['body_poses'] = self.model.forward(sample['q'], root)
        sample['jacobian'] = self.model.jacobians(sample['q'], root, sample['com_local'][-1])[1]
        scanner = pc.scanner_from_ee(sample['body_poses']['link_6'])
        segment = FrozenPoseSegment(scanner, world_goal(1))
        reference = segment.reference(pc.DT)
        self.assertFalse(np.array_equal(reference, segment.reference(0)))
        qik, dls = handoff.numpy_dls_actual(sample, reference, self.model)
        control = self.snapshot(); before = control.previous; generation = control.generation
        proposal = control.propose(sample['q'], sample['dq'], qik)
        self.assertAlmostEqual(float(np.max(np.abs(proposal.q-before))), 9.094947017729282e-13, places=18)
        self.assertAlmostEqual(float(np.max(np.abs(proposal.dq))), 1.0913936421275139e-10, places=17)
        old_qik, _ = handoff.numpy_dls_actual(sample, world_goal(0), self.model)
        with self.assertRaises(pc.PoseCheckError):
            control.propose(sample['q'], sample['dq'], old_qik)
        np.testing.assert_array_equal(control.previous, before)
        self.assertEqual(control.generation, generation)
        NUMERIC['C'] = dict(evidence_kind='NOMINAL_FK_POINTWISE_CPU_NOT_DYNAMICS',
            reference_time_s=pc.DT, fixed_goal=world_goal(1).tolist(), q_cmd=proposal.q.tolist(),
            dq_cmd=proposal.dq.tolist(), dls=dls, historical_dq_retained=True,
            simulated_transport_commits=0, actual_native_calls=0, generation_unchanged=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""K8 enumeration/negative CPU contracts, with explicitly SYNTHETIC task advances.

Full original-math geometry qualification is the separately recorded bounded
_cr12_learning_l3_path_preflight CLI run; this module does not repeat it.
"""
from __future__ import annotations

import copy
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_learning_l3_path_preflight as paths


def synthetic_advance(state, model, colliders, corners, levers, root, target, task_id, metrics):
    """Zero-motion one-tick stand-in; never presented as original path evidence."""
    integrator = state['integrator']
    proposal = integrator.propose(state['q'], state['dq'], state['q'])
    integrator.commit(proposal, proposal.q, proposal.dq)
    state['q'], state['dq'] = proposal.q.astype(np.float64), proposal.dq.astype(np.float64)
    metrics['minimum_arm_ground_bound_m'] = 1.
    metrics['minimum_forbidden_self_separation_bound_m'] = 1.
    return dict(task_id=task_id, ideal_ticks_to_arrival=1, stable_samples=0,
                position_error_m=0., orientation_error_rad=0.)


class LearningL3PathContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(paths.previous, '_advance_nominal_task', side_effect=synthetic_advance):
            cls.synthetic = paths.run_learning_path_preflight(workers=1)

    def test_every_synthetic_local_prefix_and_parallel_combination_is_counted(self):
        result = self.synthetic
        self.assertEqual(result['profile'], 'cr12_partitioned_m2n4_learning_l3_v1')
        self.assertEqual((result['episode_count'], result['episode_prefix_count'], result['nominal_task_segment_count']), (8, 1020, 2040))
        self.assertEqual((result['local_complete_sequence_count'], result['parallel_complete_sequence_combinations']), (512, 65536))
        for depth in range(1, 9):
            self.assertEqual(sum(row['episode_count'] == depth for row in result['episode_prefixes']), 2*(2**depth))
        self.assertEqual(result['metrics']['production_AABB_checks'], 0)  # Explicit synthetic boundary.
        self.assertFalse(result['physics_runtime_performed'])
        self.assertFalse(result['policy_sampling_performed'])
        self.assertTrue(result['cross_robot_envelope']['all_relative_progress_and_waits'])

    def test_synthetic_handoffs_copy_clock_controller_state_without_reanchor(self):
        for row in self.synthetic['episode_prefixes']:
            self.assertEqual(row['start_integrator_generation'], 2*(row['episode_count']-1))
            self.assertEqual(row['end_integrator_generation'], 2*row['episode_count'])
            self.assertTrue(row['zero_step_handoff'])
            self.assertTrue(row['original_trust_anchor_preserved'])
        paths._validate_tree(self.synthetic['episode_prefixes'])

    def test_missing_duplicate_or_changed_parent_state_blocks(self):
        rows = self.synthetic['episode_prefixes']
        child = next(index for index, row in enumerate(rows) if row['parent'] is not None)
        variants = [rows[:-1], [*rows, rows[0]]]
        for field, value in (('start_state_sha256', '0'*64), ('start_integrator_generation', -1)):
            changed = copy.deepcopy(rows)
            changed[child][field] = value
            variants.append(changed)
        for index, changed in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(paths.LearningPathPreflightError):
                paths._validate_tree(changed)

    def test_mask_root_and_worker_changes_refuse_before_any_nominal_advance(self):
        narrowed = paths.base.EXPECTED_MASK.copy()
        narrowed[0, 0, 1] = False
        roots = [dict(robot_id=robot, prim_path=f'/World/CR12_{robot}', expected_root_pose=root)
                 for robot, root in enumerate(paths.base._roots(None))]
        roots[0]['expected_root_pose'][0, 3] = .01
        for arguments in (dict(feasible_mask=narrowed), dict(instance_specs=roots),
                          dict(workers=True), dict(workers=5), dict(workers=0)):
            with self.subTest(arguments=tuple(arguments)), patch.object(paths, '_branch_job') as job:
                with self.assertRaises((paths.LearningPathPreflightError, paths.base.PolicyPathPreflightError)):
                    paths.run_learning_path_preflight(**arguments)
                job.assert_not_called()

    def test_advance_rejection_preserves_exact_failed_candidate(self):
        with patch.object(paths.previous, '_advance_nominal_task', side_effect=RuntimeError('synthetic guard refusal')):
            with self.assertRaises(paths.LearningPathPreflightError) as failed:
                paths.run_learning_path_preflight(workers=1)
        self.assertEqual(failed.exception.candidate, 'r0:01')
        self.assertIn('synthetic guard refusal', str(failed.exception))

    def test_import_loads_no_tensor_model_or_simulator(self):
        code = "import sys; sys.path.insert(0,sys.argv[1]); import _cr12_learning_l3_path_preflight; assert not any(k.split('.')[0] in ('torch','harl','isaaclab','isaacsim','omni','pxr') for k in sys.modules)"
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code, str(ROOT/'scripts/environments')],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)

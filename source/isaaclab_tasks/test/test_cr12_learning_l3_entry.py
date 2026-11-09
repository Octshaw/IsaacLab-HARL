"""L3 entry and immutable admission CPU tests; no App, CUDA or policy sampling."""
from __future__ import annotations

import ast
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import run_cr12_learning_update as E
import _cr12_learning_l3_profile as P
import _cr12_policy_startup_recovery as R
from _cr12_runtime_support import DriveCheckError


def business_fixture():
    rows = [dict(episode_generation=episode, task_id=task, robot_id=task//2,
        request=dict(acquired=True, off_confirmed=True), retired_after_receipt=True,
        artifact_saved=True, metadata_saved=True) for episode in range(1, 9) for task in range(4)]
    claims = [dict(episode_generation=r['episode_generation'], task_id=r['task_id'], robot_id=r['robot_id']) for r in rows]
    deliveries = [dict(r, outcome='completed', acquired=True) for r in claims]
    histories = [dict(episode_generation=episode, completion_count=[2, 2], coverage_after_transition=[True]*4,
        updated_failed_pairs=[[False]*4]*2, sidecar_critic_dimension=143, sidecar_audit_dimension=143,
        terminated=True, truncated=False) for episode in range(1, 9)]
    return SimpleNamespace(requests=rows, claims=claims, deliveries=deliveries), histories


class LearningEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()
        self.args = SimpleNamespace(integration_case=E.PROFILE_NAME, policy_seed=P.FORMAL_SEED,
            manual_check=False, output_dir=self.directory, policy_preflight=self.directory/'preflight.json',
            kit_args=' '.join(R.recovery_manifest()['kit_tokens']))
        self.frozen = dict(profile=P.profile_manifest(), cpu_checks_passed=True,
            path_preflight=dict(profile=P.PROFILE_NAME, passed=True, status='NOMINAL_LEARNING_L3_PATH_PREFLIGHT_PASS',
                                episode_count=8, physics_runtime_performed=False, policy_sampling_performed=False),
            startup_recovery=R.recovery_manifest(),
            direct_input_sha256={E.ENTRY: hashlib.sha256((ROOT/E.ENTRY).read_bytes()).hexdigest()},
            repository_head='a'*40, dirty_state_classification='CPU synthetic dirty worktree',
            installed_model_source_sha256={str(ROOT/E.ENTRY): hashlib.sha256((ROOT/E.ENTRY).read_bytes()).hexdigest()})

    def validate(self):
        self.args.policy_preflight.write_text(json.dumps(self.frozen), encoding='utf-8')
        E.validate_case(self.args)

    def test_fixed_k8_capacity2048_single_reviewed_update_profile(self):
        self.validate()
        manifest = P.profile_manifest()
        self.assertEqual((manifest['collector_capacity'], manifest['process_transition_limit'],
                          manifest['max_business_physics_ticks']), (2048, 2048, 24576))
        self.assertEqual(manifest['episode_count'], 8)
        self.assertEqual(manifest['camera_request_limit_per_robot'], 16)
        self.assertEqual(manifest['seed'], 20261009)
        for field in ('checkpoint_allowed',
                      'disk_training_rehydration_supported'):
            self.assertIs(manifest[field], False)
        json.dumps(manifest, allow_nan=False)

    def test_preapp_wrong_path_profile_cpu_and_startup_fail_closed(self):
        original = copy.deepcopy(self.frozen)
        mutations = [('cpu_checks_passed', False), ('profile', {}), ('startup_recovery', {}),
                     ('direct_input_sha256', {})]
        for key, value in mutations:
            self.frozen = copy.deepcopy(original)
            self.frozen[key] = value
            with self.subTest(key=key), self.assertRaises((ValueError, TypeError)):
                self.validate()
        self.frozen = original
        self.args.policy_preflight = self.directory/'elsewhere.json'
        with self.assertRaises(ValueError): self.validate()

    def test_old_single_episode_preflight_and_sampling_evidence_are_rejected(self):
        for field, value in (('status', 'NOMINAL_PATH_PREFLIGHT_PASS'), ('physics_runtime_performed', True),
                             ('policy_sampling_performed', True), ('profile', 'old'), ('passed', False)):
            original = self.frozen['path_preflight'][field]
            self.frozen['path_preflight'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError): self.validate()
            self.frozen['path_preflight'][field] = original

    def test_fixed_seed_mode_hash_and_conflicting_candidate_rejected(self):
        for field, value in (('policy_seed', 12345), ('policy_seed', True), ('manual_check', True),
                             ('integration_case', 'old_eval')):
            original = getattr(self.args, field)
            setattr(self.args, field, value)
            with self.subTest(field=field), self.assertRaises(ValueError): self.validate()
            setattr(self.args, field, original)
        self.args.kit_args += ' --/app/window/x=65'
        with self.assertRaises(ValueError): self.validate()
        self.args.kit_args = ' '.join(R.recovery_manifest()['kit_tokens'])
        self.frozen['direct_input_sha256'][E.ENTRY] = '0'*64
        with self.assertRaises(ValueError): self.validate()

    def test_eight_distinct_same_task_episodes_pass_business_projection(self):
        host, histories = business_fixture()
        E.verify_business(host, histories, ())

    def test_duplicate_episode_task_wrong_owner_no_c_and_pending_fail(self):
        mutations = [lambda h, t: t[1].update(episode_generation=1),
            lambda h, t: h.requests[-1].update(task_id=2),
            lambda h, t: h.claims[-1].update(robot_id=0),
            lambda h, t: h.deliveries[-1].update(outcome='released'),
            lambda h, t: t[1].update(terminated=False, truncated=True),
            lambda h, t: t[1].update(sidecar_critic_dimension=145),
            lambda h, t: h.requests[-1].update(retired_after_receipt=False),
            lambda h, t: h.requests[-1].update(artifact_saved=False)]
        for change in mutations:
            host, histories = business_fixture()
            change(host, histories)
            with self.subTest(change=change), self.assertRaises(DriveCheckError):
                E.verify_business(host, histories, ())
        host, histories = business_fixture()
        with self.assertRaises(DriveCheckError): E.verify_business(host, histories, (object(),))

    def test_entry_has_one_host_one_facade_and_delegates_one_batch_without_forbidden_operations(self):
        tree = ast.parse((ROOT/E.ENTRY).read_text(encoding='utf-8'))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        names = [node.func.id if isinstance(node.func, ast.Name) else
                 node.func.attr if isinstance(node.func, ast.Attribute) else '' for node in calls]
        for expected in ('CR12IntegrationHost', '_compose_event_assignment_runtime_facade', 'run_cr12_learning_update_backend'):
            self.assertEqual(names.count(expected), 1)
        self.assertFalse({'backward', 'compute_returns', 'finish_rollout', 'load', 'step',
                          'acquire_reviewed_execution_permit'} & set(names))
        setup = ast.parse((ROOT/'scripts/environments/run_cr12_single_view_capture.py').read_text(encoding='utf-8'))
        fn = next(n for n in setup.body if isinstance(n, ast.FunctionDef) and n.name == 'initialize_dual_capture_runs')
        self.assertEqual(ast.literal_eval(fn.args.kw_defaults[-1]), 2)
        self.assertIn(P.PROFILE_NAME, ast.unparse(fn))

    def test_uninitialized_host_failure_does_not_invoke_native_snapshot_or_summary(self):
        host = SimpleNamespace(contexts={}, admitted_reset_count=0,
            summary=Mock(side_effect=AssertionError('Uninitialized summary must not be read')))
        recorder = SimpleNamespace(result={})
        with patch.object(E, 'preserve_failure', side_effect=AssertionError('Uninitialized physical snapshot')):
            E.preserve_learning_failure(host, self.args, recorder)
        self.assertEqual(recorder.result['learning_failure_diagnostics'], dict(setup_not_started=True,
            host_context_count=0, native_diagnostics_invoked=False,
            basis='No initialized Host contexts; physical snapshot/summary is unavailable'))
        host.summary.assert_not_called()
        self.assertNotIn('host_summary', recorder.result)

    def test_initialized_host_failure_keeps_existing_diagnostics(self):
        host = SimpleNamespace(contexts={0: object()}, summary=Mock(return_value={'physical': 'retained'}))
        recorder = SimpleNamespace(result={})
        with patch.object(E, 'preserve_failure') as preserve:
            E.preserve_learning_failure(host, self.args, recorder)
        preserve.assert_called_once_with(host, self.args, recorder)
        self.assertEqual(recorder.result['host_summary'], {'physical': 'retained'})

    def test_source_authority_keeps_worktree_hashes_separate_from_head(self):
        value = E.source_authority(self.frozen)
        self.assertEqual(value['repository_head'], 'a'*40)
        self.assertEqual(value['repo_source_hashes'], self.frozen['direct_input_sha256'])
        self.assertIsNot(value['repo_source_hashes'], self.frozen['direct_input_sha256'])
        for key in ('repository_head', 'dirty_state_classification', 'installed_model_source_sha256'):
            invalid = copy.deepcopy(self.frozen)
            invalid.pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError): E.source_authority(invalid)

    def test_partial_or_unknown_update_failure_never_becomes_clean_premutation_failure(self):
        for update, expected in (({'mutation_started': True}, 'CR12_LEARNING_L3_PARTIAL_UPDATE_FAIL'),
                ({'mutation_started': False, 'partial_update': True}, 'CR12_LEARNING_L3_PARTIAL_UPDATE_FAIL'),
                ({}, 'CR12_LEARNING_L3_UPDATE_STATE_UNKNOWN_FAIL'),
                ({'mutation_started': False}, 'CR12_LEARNING_L3_PREMUTATION_FAIL')):
            with self.subTest(update=update):
                self.assertEqual(E.classify_update_failure(TypeError('local'),
                    {'learning_update': {'update': update}}), expected)

    def test_durable_zero_mutation_state_precedes_host_construction(self):
        tree = ast.parse((ROOT/E.ENTRY).read_text(encoding='utf-8'))
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'run_learning_update')
        host_call = next(n for n in ast.walk(fn) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Name) and n.func.id == 'CR12IntegrationHost')
        saves = [n for n in ast.walk(fn) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Attribute) and n.func.attr == 'save']
        self.assertTrue(any(n.lineno < host_call.lineno for n in saves))


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""Mobile outer-entry CPU contracts; no simulator or learning model is constructed."""
from __future__ import annotations
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import run_cr12_mobile_base_scan as E
import _cr12_policy_startup_recovery as R


def business_fixture():
    claim = dict(robot_id=0, task_id=0, episode_generation=1, claim_token=12,
                 goal_id='g12', capture_id='c12', attempt_id='a12')
    delivery = dict(claim, outcome='completed', acquired=True, facts_consume_token=22,
                    authority_receipt_id=33)
    request = dict(claim, request=dict(acquired=True, off_confirmed=True),
                   retired_after_receipt=True, artifact_saved=True, metadata_saved=True)
    history = dict(episode_generation=1, completion_count=[1], completed_tasks=[True],
        coverage_after_transition=[True], updated_ownership=[-1], updated_failed_pairs=[[False]],
        terminated=True, truncated=False, sidecar_critic_dimension=43, sidecar_audit_dimension=43,
        sidecar_bootstrap_present=False, sidecar_terminal_audit_projection=[0.]*43,
        facts_consume_token=22, authority_receipt_id=33)
    return SimpleNamespace(claims=[claim], deliveries=[delivery], requests=[request]), [history]


class MobileEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name).resolve()
        self.frozen = dict(profile=E.profile_manifest(), cpu_checks_passed=True,
            path_preflight=dict(profile=E.profile_manifest(), passed=True,
                physics_runtime_performed=False, status='CR12_MOBILE_BASE_CPU_PREFLIGHT_PASS'),
            startup_recovery=R.recovery_manifest(),
            direct_input_sha256={E.ENTRY: hashlib.sha256((ROOT/E.ENTRY).read_bytes()).hexdigest()})
        self.args = SimpleNamespace(integration_case=E.PROFILE_NAME, manual_check=False,
            output_dir=self.directory, policy_preflight=self.directory/'preflight.json',
            kit_args=' '.join(R.recovery_manifest()['kit_tokens']))

    def validate(self):
        self.args.policy_preflight.write_text(json.dumps(self.frozen), encoding='utf-8')
        E.validate_case(self.args)

    def test_preapp_exact_profile_sources_and_startup(self):
        self.validate()
        original = copy.deepcopy(self.frozen)
        for key,value in [('profile', {}), ('cpu_checks_passed', False), ('startup_recovery', {}),
                          ('direct_input_sha256', {})]:
            with self.subTest(key=key), self.assertRaises((ValueError, TypeError)):
                self.frozen = copy.deepcopy(original); self.frozen[key] = value; self.validate()
        self.frozen = original
        self.frozen['profile']['num_tasks'] = True
        with self.assertRaises(ValueError): self.validate()

    def test_preapp_wrong_path_wrong_case_or_old_path_evidence_rejected(self):
        self.frozen['path_preflight']['status'] = 'NOMINAL_LEARNING_PATH_PREFLIGHT_PASS'
        with self.assertRaises(ValueError): self.validate()
        self.frozen['path_preflight']['status'] = 'CR12_MOBILE_BASE_CPU_PREFLIGHT_PASS'
        self.args.manual_check = True
        with self.assertRaises(ValueError): self.validate()
        self.args.manual_check = False
        self.args.policy_preflight = self.directory/'elsewhere.json'
        with self.assertRaises(ValueError): self.validate()

    def test_binding_without_camera_runner_uses_canonical_continuation(self):
        host = SimpleNamespace(adapter=SimpleNamespace(binding=object()), claims=[object()], runner=None,
            bind_effective_assignment=object(), assignment_problem=Mock(side_effect=AssertionError('second proposal')))
        facade = Mock()
        E.next_facade_step(host, facade)
        facade.step_without_new_claim.assert_called_once_with(action_builder=host.bind_effective_assignment)
        facade.capture_proposal_decision.assert_not_called()
        host.adapter.binding = None
        with self.assertRaises(RuntimeError): E.next_facade_step(host, facade)

    def test_first_task_zero_is_raw_legal_proposal_not_direct_effective_write(self):
        host = SimpleNamespace(adapter=SimpleNamespace(binding=None), claims=[], runner=None,
            bind_effective_assignment=object(), i=lambda value:value,
            assignment_problem=lambda:dict(feasible_mask='canonical mask', cost_matrix='native costs'))
        facade = Mock()
        E.next_facade_step(host, facade)
        facade.capture_proposal_decision.assert_called_once_with(feasible_mask='canonical mask', cost_matrix='native costs')
        facade.resolve_and_step_proposals.assert_called_once_with(raw_action_ids=[[0]], decoded_proposal=[[0]],
            decision=facade.capture_proposal_decision.return_value, action_builder=host.bind_effective_assignment)

    def test_terminal_43_and_receipt_identity_cannot_be_replaced_by_completed_flag(self):
        host, histories = business_fixture()
        E.verify_business(host, histories, [], critic_dimension=43)
        for field,value in [('facts_consume_token', 99), ('sidecar_terminal_audit_projection', [0.]*42),
                            ('completed_tasks', [False]), ('updated_ownership', [0]),
                            ('sidecar_terminal_audit_projection', [float('nan')]*43)]:
            bad = copy.deepcopy(histories); bad[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                E.verify_business(host, bad, [], critic_dimension=43)
        host.deliveries[0]['claim_token'] = 13
        with self.assertRaises(ValueError): E.verify_business(host, histories, [], critic_dimension=43)

    def test_pre_scene_failure_never_probes_native_context(self):
        host = SimpleNamespace(contexts={}, requests=[], claims=[], deliveries=[],
            mobile_execution_summary=Mock(side_effect=AssertionError('native not initialized')))
        recorder = SimpleNamespace(result={})
        E.preserve_mobile_failure(host, recorder)
        self.assertIs(recorder.result['mobile_failure_diagnostics']['setup_not_started'], True)
        host.mobile_execution_summary.assert_not_called()

    def test_admission_budget_error_marks_control_stop_without_inventing_binding(self):
        control=SimpleNamespace(failure=None, binding=None, abort=Mock())
        host=SimpleNamespace(contexts={},requests=[],claims=[],deliveries=[],mobile_control=control)
        recorder=SimpleNamespace(result={},secondary=Mock())
        error=RuntimeError('typed admission budget rejection is preserved by caller')
        E.preserve_mobile_failure(host,recorder,error)
        control.abort.assert_called_once_with(error)
        self.assertIsNone(control.binding)
        control.abort.side_effect=ValueError('secondary diagnostic')
        E.preserve_mobile_failure(host,recorder,error)
        recorder.secondary.assert_called_once()

    def test_entry_has_one_host_no_model_optimizer_or_process_creation(self):
        tree = ast.parse((ROOT/E.ENTRY).read_text(encoding='utf-8'))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        names = [n.func.id if isinstance(n.func,ast.Name) else n.func.attr if isinstance(n.func,ast.Attribute) else '' for n in calls]
        self.assertEqual(names.count('CR12IntegrationHost'), 1)
        self.assertFalse(set(names) & {'HAPPO','VCritic','backward','compute_returns','Popen','SimulationApp',
                                      'write_root_pose_to_sim','write_root_velocity_to_sim','manual_seed'})


if __name__ == '__main__': unittest.main()

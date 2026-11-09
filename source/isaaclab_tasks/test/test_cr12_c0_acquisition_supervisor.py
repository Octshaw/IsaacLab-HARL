"""Remaining-slot same-configuration authorization; synthetic ledgers, no process."""
from __future__ import annotations
import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cr12_transport_hold_supervisor as prior_tests
from test_cr12_mobile_startup_budget import write

S = prior_tests.S


class C0AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.prior = prior_tests.TransportBudgetTests()
        self.prior.setUp(); self.addCleanup(self.prior.doCleanups)
        self.root, self.output = self.prior.root, self.prior.output
        self.f3 = self.prior.frozen()
        self.f3.update(python='fixed-python', startup_recovery=prior_tests.recovery_manifest(),
                       installed_source_sha256={'installed.py': 'b'*64})
        config = self.root/'original_user.config.json'; config.write_text('{"unchanged":true}')
        patched = patch.object(S, 'SOURCE_CONFIG', config); patched.start(); self.addCleanup(patched.stop)
        self.f3.update(source_config_before={'sha256': S.sha(config)}, private_config_sha256='a'*64)
        self.execution = S.TRANSPORT_ENTRY
        path = self.root / self.execution
        path.parent.mkdir(exist_ok=True, parents=True); path.write_text('original execution')
        self.f3['direct_input_sha256'][self.execution] = S.sha(path)
        self.prior.base.failure(3, self.f3)
        S.reserve_attempt(3, self.f3); S.record_process_creation(3, pid=303)
        self.write_authorization()
        self.frozen = copy.deepcopy(self.f3)
        self.frozen['attempt_index'] = 4
        self.frozen['retry_reason'] = dict(kind=S.C0_ACQUISITION_KIND, previous_attempt=3,
            summary='Explicit user authorization to acquire C0 without a fix or new observation',
            evidence_sha256={self.auth_path.relative_to(self.root).as_posix(): S.sha(self.auth_path)})
        self.refresh_frozen_authorization()

    @property
    def auth_path(self): return self.output / S.C0_ACQUISITION_NAME

    def write_authorization(self):
        names = (S.TRANSPORT_AMENDMENT_NAME, 'attempt_03/preflight.json', 'attempt_03/result.json',
            'attempt_03/supervisor_result.json', 'app_budget/attempt_03_reserved.json',
            'app_budget/attempt_03_process_created.json')
        write(self.auth_path, dict(version=1, task=S.TASK, authorization_id=S.C0_ACQUISITION_ID,
            authorized_on='2026-10-11', attempt_index=4, previous_attempt=3, profile=S.TRANSPORT_PROFILE,
            intervention_id=S.INTERVENTIONS[0], historical_actual_processes_created=3,
            effective_maximum_apps=4, newly_added_apps=0, maximum_remaining_apps=1,
            allow_without_engineering_fix=True, allow_without_new_observation=True,
            same_configuration_required=True, user_request_sha256=S.C0_ACQUISITION_REQUEST_SHA256,
            previous_transport_authorization_sha256=S.sha(self.output / S.TRANSPORT_AMENDMENT_NAME),
            historical_evidence_sha256={(self.output / name).relative_to(self.root).as_posix():
                S.sha(self.output / name) for name in names}))

    def refresh_frozen_authorization(self):
        self.frozen['c0_acquisition_authorization_sha256'] = S.sha(self.auth_path)
        self.frozen['direct_input_sha256'][self.auth_path.relative_to(self.root).as_posix()] = S.sha(self.auth_path)

    def test_explicit_same_config_without_fix_observation_or_physical_code_change(self):
        before = {p: p.read_bytes() for p in (self.output / 'app_budget').iterdir()}
        admitted = S.retry_admission(4, self.frozen)
        self.assertEqual((admitted['actual_processes_created'], admitted['maximum_apps']), (3, 4))
        self.assertNotIn('changed_input_paths', self.frozen['retry_reason'])
        self.assertNotIn('new_evidence_objectives', self.frozen['retry_reason'])
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        self.assertEqual(S.effective_max_apps(), 4); self.assertEqual(S.MAX_APPS, 2)

    def test_authorization_schema_types_binding_and_history_are_required(self):
        original = S.read_json(self.auth_path)
        for key, value in (('newly_added_apps', 1), ('attempt_index', 3), ('maximum_remaining_apps', 2),
                           ('allow_without_engineering_fix', 1), ('same_configuration_required', False),
                           ('user_request_sha256', '0'*64), ('intervention_id', S.INTERVENTIONS[1])):
            bad = copy.deepcopy(original); bad[key] = value; write(self.auth_path, bad)
            with self.subTest(field=key), self.assertRaises(ValueError): S.retry_admission(4, self.frozen)
        write(self.auth_path, original)
        bad = copy.deepcopy(original); bad['historical_evidence_sha256'].pop(
            (self.output/'attempt_03/result.json').relative_to(self.root).as_posix())
        write(self.auth_path, bad)
        with self.assertRaises(ValueError): S.retry_admission(4, self.frozen)
        self.auth_path.unlink()
        with self.assertRaises(ValueError): S.retry_admission(4, self.frozen)

    def test_configuration_source_and_installed_identity_cannot_drift(self):
        for case in ('startup_token', 'python', 'profile', 'installed', 'execution', 'omit_input',
                     'new_execution', 'comparison', 'auth_hash', 'auth_not_frozen', 'private_config'):
            bad = copy.deepcopy(self.frozen)
            if case == 'startup_token': bad['startup_recovery']['kit_tokens'][0] = '--/app/window/x=65'
            elif case == 'python': bad['python'] = 'other-python'
            elif case == 'profile': bad['profile']['app_attempt_limit'] = 99
            elif case == 'installed': bad['installed_source_sha256']['installed.py'] = 'c'*64
            elif case == 'execution': bad['direct_input_sha256'][self.execution] = 'd'*64
            elif case == 'omit_input': del bad['direct_input_sha256'][self.execution]
            elif case == 'new_execution': bad['direct_input_sha256']['scripts/environments/new_runtime.py'] = 'e'*64
            elif case == 'comparison': bad['transport_diagnostic']['comparison_contract']['joint_and_command_atol'] = .1
            elif case == 'auth_hash': bad['c0_acquisition_authorization_sha256'] = 'f'*64
            elif case == 'private_config': bad['private_config_sha256'] = 'b'*64
            else: del bad['direct_input_sha256'][self.auth_path.relative_to(self.root).as_posix()]
            with self.subTest(case=case), self.assertRaises(ValueError): S.retry_admission(4, bad)

    def test_any_prior_physical_or_initial_evidence_rejects_this_exception(self):
        path = self.output/'attempt_03/result.json'; original = S.read_json(path)
        for field, value in (('completed_physics_steps', 1), ('completed_physics_steps', False),
                             ('controlled_step_attempted', True), ('authority_claims', [{'claim': 1}]),
                             ('authority_deliveries', [{'completed': 1}]), ('transport_diagnostic', {})):
            bad = copy.deepcopy(original); bad[field] = value; write(path, bad)
            self.write_authorization(); self.refresh_frozen_authorization()
            with self.subTest(field=field, value=value), self.assertRaises(RuntimeError):
                S.retry_admission(4, self.frozen)
        write(path, original); self.write_authorization(); self.refresh_frozen_authorization()
        (path.parent/'transport_hold_ticks.jsonl').write_text('')
        with self.assertRaises(RuntimeError): S.retry_admission(4, self.frozen)

    def test_prior_app_ready_or_unsafe_owned_tree_rejects(self):
        path = self.output/'attempt_03/supervisor_result.json'; original = S.read_json(path)
        for field, value in (('stage_names', ['app_ready']), ('app_ready_event', {'pid': 303}),
                             ('all_owned_processes_exited', False), ('remaining_owned_pids', [303]),
                             ('console_drain_complete', False), ('timed_out', True),
                             ('termination_requested', True), ('supervisor_errors', ['error'])):
            bad = copy.deepcopy(original); bad[field] = value; write(path, bad)
            self.write_authorization(); self.refresh_frozen_authorization()
            with self.subTest(field=field), self.assertRaises(RuntimeError): S.retry_admission(4, self.frozen)

    def test_only_fourth_c0_and_no_reuse_after_reservation_or_actual_creation(self):
        bad = copy.deepcopy(self.frozen); bad['transport_diagnostic']['intervention_id'] = S.INTERVENTIONS[1]
        with self.assertRaises(ValueError): S.retry_admission(4, bad)
        with self.assertRaises(ValueError): S.validate_transport_intent(self.frozen, 3)
        with self.assertRaises(ValueError): S.attempt_path(5)
        self.prior.base.failure(4, self.frozen)
        S.reserve_attempt(4, self.frozen)
        row = S.read_json(S.budget_file(4, 'reserved'))
        self.assertEqual(row['c0_acquisition_authorization_sha256'], S.sha(self.auth_path))
        with self.assertRaises(RuntimeError): S.retry_admission(4, self.frozen)
        S.record_process_creation(4, pid=404)
        self.assertEqual(S.budget_status()['actual_processes_created'], 4)
        with self.assertRaises(RuntimeError): S.retry_admission(4, self.frozen)
        with self.assertRaises(FileExistsError): S.record_process_creation(4, pid=404)

    def test_no_new_authorization_does_not_relax_existing_retry_conditions(self):
        bad = copy.deepcopy(self.frozen); bad['retry_reason']['kind'] = 'local_engineering_fix'
        with self.assertRaises(RuntimeError): S.retry_admission(4, bad)
        bad['retry_reason']['kind'] = 'instrumented_diagnostic'
        with self.assertRaises(RuntimeError): S.retry_admission(4, bad)

    def test_authorization_metadata_cannot_change_child_command_or_original_config(self):
        folder = self.output/'attempt_04'
        self.assertEqual(S.build_command(folder, self.frozen), S.build_command(folder, self.f3))
        S.SOURCE_CONFIG.write_text('{"unchanged":false}')
        with self.assertRaises(ValueError): S.retry_admission(4, self.frozen)


if __name__ == '__main__': unittest.main()

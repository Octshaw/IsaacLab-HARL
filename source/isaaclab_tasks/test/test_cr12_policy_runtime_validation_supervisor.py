"""Task budget/configuration CPU tests: no subprocess, Windows API, App or CUDA."""
from __future__ import annotations

import ast
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / 'logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/supervise_cr12_policy_runtime_validation.py'
spec = importlib.util.spec_from_file_location('_policy_runtime_validation_cpu', SCRIPT)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
R = S.load_module('_policy_runtime_validation_recovery_cpu', S.RECOVERY_PATH)


def frozen(index=1):
    names = [S.ENTRY, S.SELF_PATH.relative_to(ROOT).as_posix(),
             S.RECOVERY_PATH.relative_to(ROOT).as_posix(), S.OLD_PATH.relative_to(ROOT).as_posix()]
    return dict(task=S.TASK, attempt_index=index, cpu_checks_passed=True,
        path_preflight=dict(passed=True, status='NOMINAL_PATH_PREFLIGHT_PASS', physics_runtime_performed=False),
        profile=S.profile.profile_manifest(), startup_recovery=R.recovery_manifest(),
        direct_input_sha256={name: S.sha(ROOT / name) for name in names},
        retry_reason=dict(kind='startup_recovery' if index == 1 else 'new_startup_diagnostic',
            summary=f'CPU fixture diagnostic purpose {index}; never executable', previous_attempt=index-1,
            evidence_sha256={S.SELF_PATH.relative_to(ROOT).as_posix(): S.sha(S.SELF_PATH)}))


def natural_result():
    return dict(conda_exit_code=0, target_exit_code=0, all_owned_processes_exited=True,
        remaining_owned_pids=[], console_drain_complete=True, timed_out=False,
        termination_requested=False, supervisor_errors=[],
        stage_names=['process_started', 'app_constructor_begin', 'app_ready', 'app_close_begin'])


class RuntimeValidationSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name).resolve()
        self.patch = patch.object(S, 'OUTPUT', self.output)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def inputs(self, index):
        data = frozen(index)
        folder = S.attempt_path(index)
        folder.mkdir()
        S.exclusive_json(folder / 'preflight.json', data)
        return data

    def prior(self, index=1, *, entry=None, result=None, created=True):
        data = self.inputs(index)
        S.reserve_attempt(index, data)
        if created:
            S.record_process_creation(index, pid=1000+index)
        else:
            S.record_process_creation(index, error='CPU fake Popen failure; no process created')
        verdict = dict(integration_runtime_pass=False, classification='CR12_POLICY_EVALUATION_FAIL',
            all_owned_processes_exited=True, remaining_owned_pids=[],
            stage_names=['process_started', 'app_constructor_begin'])
        verdict.update(result or {})
        S.exclusive_json(S.attempt_path(index) / 'supervisor_result.json', verdict)
        if entry is not None:
            S.exclusive_json(S.attempt_path(index) / 'result.json', entry)
        return data

    def test_only_three_sequential_task_slots_and_actual_creation_counts(self):
        for index in (1, 2, 3):
            self.prior(index)
            status = S.budget_status()
            self.assertEqual(status['reserved_attempts'], index)
            self.assertEqual(status['actual_processes_created'], index)
            self.assertEqual(status['unknown_creation_attempts'], 0)
        with self.assertRaisesRegex(RuntimeError, 'three'):
            S.retry_admission(3, frozen(3))
        for index in (0, 4, True, '1', '../attempt_01'):
            with self.subTest(index=index), self.assertRaises(ValueError):
                S.attempt_path(index)

    def test_unknown_creation_blocks_and_cannot_reuse_reserved_attempt(self):
        data = self.inputs(1)
        S.reserve_attempt(1, data)
        self.assertEqual(S.budget_status()['actual_processes_created'], 0)
        self.assertEqual(S.budget_status()['unknown_creation_attempts'], 1)
        for index in (1, 2):
            with self.assertRaisesRegex(RuntimeError, 'Unresolved'):
                S.retry_admission(index, frozen(index))
        S.record_process_creation(1, pid=1001)
        with self.assertRaises(FileExistsError):
            S.record_process_creation(1, pid=1002)
        with self.assertRaises(ValueError):
            S.record_process_creation(1, error='cannot contradict creation')

    def test_failed_popen_is_zero_actual_but_attempt_is_not_overwritten(self):
        self.prior(created=False)
        status = S.budget_status()
        self.assertEqual(status['actual_processes_created'], 0)
        self.assertEqual(status['reserved_attempts'], 1)
        self.assertEqual(status['unknown_creation_attempts'], 0)
        self.assertEqual(S.retry_admission(2, frozen(2))['actual_processes_created'], 0)
        with self.assertRaisesRegex(RuntimeError, 'sequence'):
            S.retry_admission(1, frozen(1))

    def test_malformed_ledger_fails_closed(self):
        self.prior()
        path = S.budget_file(1, 'process_created')
        data = S.read_json(path)
        data['reservation_sha256'] = '0'*64
        path.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'process-creation'):
            S.budget_status()

    def test_pass_or_unclosed_tree_refuses_followup(self):
        self.prior(result={'integration_runtime_pass': True, 'classification': S.PASS})
        with self.assertRaisesRegex(RuntimeError, 'already passed'):
            S.retry_admission(2, frozen(2))
        path = S.attempt_path(1) / 'supervisor_result.json'
        result = S.read_json(path)
        result.update(integration_runtime_pass=False, classification='FAIL',
            all_owned_processes_exited=False, remaining_owned_pids=[1001])
        path.write_text(json.dumps(result), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'not confirmed closed'):
            S.retry_admission(2, frozen(2))

    def test_budget_guard_and_policy_outcome_are_not_engineering_retries(self):
        self.prior(entry={'policy_stop_reason': 'EXECUTION_BUDGET_ADMISSION_ABORT'})
        path = S.attempt_path(1) / 'result.json'
        for entry in ({'policy_stop_reason': 'EXECUTION_BUDGET_ADMISSION_ABORT'},
                {'policy_stop_reason': 'UNSAFE_DEADLINE_ABORT'},
                {'failures': [{'type': 'DriveCheckError', 'category': 'contact_monitor'}]},
                {'failures': [{'type': 'DriveCheckError', 'category': 'policy_outcome'}]}):
            path.write_text(json.dumps(entry), encoding='utf-8')
            with self.subTest(entry=entry), self.assertRaises(RuntimeError):
                S.retry_admission(2, frozen(2))
        result_path = S.attempt_path(1) / 'supervisor_result.json'
        result = S.read_json(result_path)
        result['stage_names'].append('app_ready')
        result_path.write_text(json.dumps(result), encoding='utf-8')
        path.write_text(json.dumps({'failures': [], 'policy_metrics': {'no_claim': 100}}), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'proven local'):
            S.retry_admission(2, frozen(2))

    def test_new_engineering_reason_required_after_python_wiring_error(self):
        self.prior(entry={'failures': [{'type': 'TypeError', 'category': 'runtime_exception'}]},
            result={'stage_names': ['process_started', 'app_constructor_begin', 'app_ready']})
        data = frozen(2)
        with self.assertRaisesRegex(RuntimeError, 'requires a local'):
            S.retry_admission(2, data)
        data['retry_reason']['kind'] = 'local_engineering_fix'
        S.retry_admission(2, data)
        previous = S.read_json(S.attempt_path(1) / 'preflight.json')['retry_reason']
        data['retry_reason'].update(summary=previous['summary'], evidence_sha256=previous['evidence_sha256'])
        with self.assertRaisesRegex(RuntimeError, 'no new'):
            S.retry_admission(2, data)

    def test_candidate_runtimeerror_is_eligible_only_before_host_and_business(self):
        entry = dict(failures=[{'type': 'RuntimeError', 'category': 'runtime_exception'}],
            policy_startup_recovery={'passed': False}, completed_physics_steps=0)
        self.prior(entry=entry, result={'stage_names': ['process_started', 'app_constructor_begin', 'app_ready']})
        data = frozen(2)
        data['retry_reason']['kind'] = 'local_engineering_fix'
        S.retry_admission(2, data)
        entry['completed_physics_steps'] = 1
        (S.attempt_path(1) / 'result.json').write_text(json.dumps(entry), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'proven local'):
            S.retry_admission(2, data)

    def test_current_frozen_profile_candidate_code_and_reason_required(self):
        data = frozen()
        S.check_frozen(data, 1)
        for field, value in (('task', 'old_task'), ('attempt_index', True),
                ('startup_recovery', {}), ('retry_reason', {}), ('cpu_checks_passed', False)):
            invalid = copy.deepcopy(data)
            invalid[field] = value
            with self.subTest(field=field), self.assertRaises((ValueError, TypeError)):
                S.check_frozen(invalid, 1)
        invalid = copy.deepcopy(data)
        invalid['direct_input_sha256'].pop(S.SELF_PATH.relative_to(ROOT).as_posix())
        with self.assertRaisesRegex(ValueError, 'Missing runtime'):
            S.check_frozen(invalid, 1)
        invalid = copy.deepcopy(data)
        invalid['retry_reason']['evidence_sha256'][S.SELF_PATH.relative_to(ROOT).as_posix()] = '0'*64
        with self.assertRaisesRegex(ValueError, 'evidence identity'):
            S.check_frozen(invalid, 1)

    def test_attempt_command_keeps_fixed_seed_modes_and_only_frozen_candidate(self):
        data = frozen(2)
        command = S.build_command(S.attempt_path(2), data)
        self.assertEqual(command[command.index('--policy-seed')+1], '20261009')
        self.assertEqual(command[command.index('--integration-case')+1], S.profile.PROFILE_NAME)
        self.assertEqual(command[command.index('--output-dir')+1], str(S.attempt_path(2)))
        self.assertEqual(command[command.index('--device')+1], 'cuda:0')
        self.assertIn('--enable_cameras', command)
        self.assertNotIn('--headless', command)
        self.assertNotIn('--record-handover-video', command)
        tokens = next(value[len('--kit_args='):] for value in command if value.startswith('--kit_args=')).split()
        self.assertIn('--/app/userConfigPath='+(S.attempt_path(2)/'private_config/user.config.json').as_posix(), tokens)
        for token in R.recovery_manifest()['kit_tokens']:
            self.assertEqual(tokens.count(token), 1)
        self.assertIn('--/app/window/scaleToMonitor=false', tokens)
        self.assertIn('--/app/window/dpiScaleOverride=1.0', tokens)
        data['startup_recovery']['kit_tokens'].append('--headless')
        with self.assertRaises(ValueError):
            S.build_command(S.attempt_path(2), data)

    def test_natural_exit_requires_all_owned_exit0_drain_and_close(self):
        good = natural_result()
        self.assertTrue(S.natural_exit_pass(good))
        for key, value in (('target_exit_code', 3221225477), ('conda_exit_code', 1),
                ('all_owned_processes_exited', False), ('remaining_owned_pids', [4]),
                ('console_drain_complete', False), ('timed_out', True),
                ('termination_requested', True), ('supervisor_errors', ['cleanup failed']),
                ('stage_names', ['process_started', 'app_constructor_begin', 'app_ready'])):
            invalid = copy.deepcopy(good)
            invalid[key] = value
            with self.subTest(key=key):
                self.assertFalse(S.natural_exit_pass(invalid))
        self.assertFalse(S.natural_exit_pass({}))

    def test_added_candidate_predicate_requires_exact_readback_and_cli(self):
        class Settings:
            def get(self, key):
                return R.SETTINGS[key]
        class Window:
            def get_width(self): return 1440
            def get_height(self): return 900
            def is_maximized(self): return False
        entry = {'policy_startup_recovery': R.sample_post_app(Settings(), Window())}
        result = dict(startup_recovery=R.recovery_manifest(), stage_names=['policy_startup_recovery_verified'],
            console_evidence={'final_kit_argv': R.recovery_manifest()['kit_tokens']})
        checks = S.completion_checks(entry, result, self.output)
        self.assertTrue(checks['startup_recovery'])
        self.assertFalse(checks['business'])  # A startup-only fixture never passes the business loop.
        for key, value in (('passed', False), ('candidate', 'other'), ('native_size', [120, 0]),
                ('native_maximized', True), ('checks', {}), ('composed_settings', {})):
            invalid = copy.deepcopy(entry)
            invalid['policy_startup_recovery'][key] = value
            with self.subTest(key=key):
                self.assertFalse(S.completion_checks(invalid, result, self.output)['startup_recovery'])
        for token in ('--/app/window/x=64', '--/app/window/x=65'):
            invalid = copy.deepcopy(result)
            invalid['console_evidence']['final_kit_argv'].append(token)
            self.assertFalse(S.completion_checks(entry, invalid, self.output)['startup_recovery'])

    def test_original_trace_and_audio_predicates_are_reused_unchanged(self):
        self.assertIs(S.validate_policy_trace, S.policy.validate_policy_trace)
        self.assertIs(S.scan_native_faults, S.policy.scan_native_faults)
        self.assertFalse(S.validate_policy_trace([], {}))
        audio = ('2026-10-09 13:20:00 [12,345ms] [Info] [carb.audio.notify] '
            'audio device notification DEVICE_REMOVED {device = 0x1a2B, direction = playback, context = 0Ab2}')
        gpu = '2026-10-09 13:20:00 [12,345ms] [Error] [gpu.foundation] DXGI_ERROR_DEVICE_REMOVED'
        path = self.output / 'fixture.log'
        path.write_text('\n'.join([audio]*25+[gpu]), encoding='utf-8')
        excluded, faults = S.scan_native_faults([path])
        self.assertEqual(excluded['count'], 25)
        self.assertEqual([row['text'] for row in faults], [gpu])

    def test_immutable_records_and_strict_json_refuse_replacement_or_bad_values(self):
        path = self.output / 'record.json'
        S.exclusive_json(path, {'value': 1})
        with self.assertRaises(FileExistsError):
            S.exclusive_json(path, {'value': 2})
        self.assertEqual(S.read_json(path), {'value': 1})
        for text in ('{"a":1,"a":2}', '{"a":NaN}'):
            path.write_text(text, encoding='utf-8')
            with self.assertRaises(ValueError):
                S.read_json(path)

    def test_source_keeps_one_popen_owned_job_and_no_old_module_mutation(self):
        tree = ast.parse(SCRIPT.read_text(encoding='utf-8'))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
        popens = [node for node in calls if isinstance(node.func, ast.Attribute) and node.func.attr == 'Popen']
        self.assertEqual(len(popens), 1)
        keywords = {node.arg: node.value for node in popens[0].keywords}
        self.assertEqual(ast.literal_eval(keywords['creationflags']), 4)
        self.assertNotIn('shell', keywords)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                        self.assertNotIn(target.value.id, {'policy', 'base', 'prepare', 'profile'})
        self.assertEqual(S.MAX_APPS, 3)
        self.assertIn('20261009_PolicyRuntimeValidation', S.MUTEX_NAME)


if __name__ == '__main__':
    unittest.main(verbosity=2)

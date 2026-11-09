"""Pure CPU L2 supervision predicates; no Popen, Win32, App or model execution."""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import supervise_cr12_learning_collection as S
import _cr12_policy_startup_recovery as R


def frozen(index=1):
    names = [S.ENTRY, S.SELF_PATH.relative_to(ROOT).as_posix(), S.RECOVERY_PATH.relative_to(ROOT).as_posix(),
        S.OLD_PATH.relative_to(ROOT).as_posix(), S.policy.HELPER_PATH.relative_to(ROOT).as_posix(),
        S.policy.PREPARE_PATH.relative_to(ROOT).as_posix(), 'scripts/environments/_cr12_learning_l2_profile.py']
    return dict(task=S.TASK, attempt_index=index, cpu_checks_passed=True,
        path_preflight=dict(profile=S.profile.PROFILE_NAME, passed=True,
            status='NOMINAL_LEARNING_PATH_PREFLIGHT_PASS', physics_runtime_performed=False, policy_sampling_performed=False),
        profile=S.profile.profile_manifest(), startup_recovery=R.recovery_manifest(),
        direct_input_sha256={name: S.sha(ROOT/name) for name in names},
        retry_reason=dict(kind='initial_collection' if index == 1 else 'local_engineering_fix',
            summary=f'CPU fixture only {index}; never executable', previous_attempt=index-1,
            evidence_sha256={S.ENTRY: S.sha(ROOT/S.ENTRY)}, cpu_checks_passed=True,
            changed_input_paths=[S.ENTRY]))


def natural_result():
    return dict(conda_exit_code=0, target_exit_code=0, all_owned_processes_exited=True,
        remaining_owned_pids=[], console_drain_complete=True, timed_out=False,
        termination_requested=False, supervisor_errors=[],
        stage_names=['process_started', 'app_constructor_begin', 'app_ready', 'app_close_begin'])


def synthetic_trace_fixture():
    """Saved CPU canonical rows plus explicitly synthetic Host diagnostics.

    These projected fake facts test the offline predicate only. No authority or
    collector object is reconstructed and no production evidence is modified.
    """
    directory = ROOT/'logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_backend_04'
    trace = [json.loads(line) for line in (directory/'trace.jsonl').read_text(encoding='utf-8').splitlines()]
    # The CPU suite subsequently performs negative live-resource probes. Use
    # the exact batch-completion projection, before those deliberate probes.
    collection = copy.deepcopy(trace[-1]['result'])
    claims, deliveries, requests = [], [], []
    pending = {}
    for slot in range(collection['collection_stats']['effective_length']):
        start, end = trace[2*slot+1:2*slot+3]
        reward, episode = end['reward'], end['reward']['transition_key'][1]
        facts = dict(episode_generation=[episode], transition_generation=[reward['transition_key'][2]],
            facts_consume_token=[reward['facts_consume_token']], authority_receipt_id=[reward['authority_receipt_id']],
            completion_signals=[[[False]*4 for _ in range(2)]], completed_tasks=[[False]*4],
            released_tasks=[[False]*4], new_failed_pairs=[[[False]*4 for _ in range(2)]])
        for robot in (0, 1):
            task = start['raw_action'][0][robot][0]
            if start['dvm'][0][robot][0] and task != 4:
                claim = dict(robot_id=robot, task_id=task, episode_generation=episode,
                    source_store_version=start['publication']['store_version'], global_start_step=slot*12,
                    committed_store_version=start['publication']['store_version']+1,
                    claim_token=len(claims)+1, goal_id=f'synthetic_goal_{slot}_{robot}',
                    capture_id=f'synthetic_capture_{slot}_{robot}', attempt_id='cpu_predicate_fixture')
                claims.append(claim)
                pending[episode, task] = claim
        for task, robot in reward['owners']:
            facts['completion_signals'][0][robot][task] = True
            facts['completed_tasks'][0][task] = True
            receipt = dict(pending.pop((episode, task)), facts_consume_token=reward['facts_consume_token'],
                authority_receipt_id=reward['authority_receipt_id'], transition_generation=reward['transition_key'][2],
                outcome='completed', acquired=True)
            deliveries.append(receipt)
            requests.append(dict(receipt, authority_receipt=receipt, retired_after_receipt=True))
        end['execution_after']['last_authority_result'] = facts
    return trace, dict(learning_collection=collection, authority_claims=claims,
                      authority_deliveries=deliveries, requests=requests)


class LearningSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name).resolve()
        self.context = patch.object(S, 'OUTPUT', self.output)
        self.context.start()
        self.addCleanup(self.context.stop)

    def prior(self, *, result=None, entry=None, created=True):
        folder = S.attempt_path(1)
        folder.mkdir()
        data = frozen()
        # Explicit old-byte fixture to exercise a changed-input retry; never run.
        data['direct_input_sha256'][S.ENTRY] = '0'*64
        S.exclusive_json(folder/'preflight.json', data)
        S.reserve_attempt(1, data)
        if created: S.record_process_creation(1, pid=111)
        else: S.record_process_creation(1, error='CPU fake creation failure')
        verdict = dict(integration_runtime_pass=False, classification='FAIL', all_owned_processes_exited=True,
            remaining_owned_pids=[], stage_names=['process_started', 'app_constructor_begin', 'app_ready'])
        verdict.update(result or {})
        S.exclusive_json(folder/'supervisor_result.json', verdict)
        S.exclusive_json(folder/'result.json', entry or dict(failures=[dict(type='TypeError')]))

    def test_fixed_two_app_budget_counts_actual_creation_and_requires_new_fix(self):
        self.prior()
        self.assertEqual(S.budget_status()['actual_processes_created'], 1)
        data = frozen(2)
        S.retry_admission(2, data)
        for key, value in (('cpu_checks_passed', False), ('changed_input_paths', [])):
            invalid = copy.deepcopy(data)
            invalid['retry_reason'][key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError): S.retry_admission(2, invalid)
        folder = S.attempt_path(2)
        folder.mkdir()
        S.exclusive_json(folder/'preflight.json', data)
        S.reserve_attempt(2, data)
        S.record_process_creation(2, pid=222)
        self.assertEqual(S.budget_status()['actual_processes_created'], 2)
        with self.assertRaisesRegex(RuntimeError, 'Both'): S.retry_admission(2, data)
        for index in (0, 3, True, '../1'):
            with self.subTest(index=index), self.assertRaises(ValueError): S.attempt_path(index)

    def test_unknown_and_no_process_facts_cannot_be_overwritten(self):
        folder = S.attempt_path(1)
        folder.mkdir()
        data = frozen()
        S.exclusive_json(folder/'preflight.json', data)
        S.reserve_attempt(1, data)
        self.assertEqual(S.budget_status()['actual_processes_created'], 0)
        with self.assertRaisesRegex(RuntimeError, 'Unresolved'): S.retry_admission(2, frozen(2))
        S.record_process_creation(1, error='CPU no process')
        self.assertEqual(S.budget_status()['unknown_creation_attempts'], 0)
        with self.assertRaises(ValueError): S.record_process_creation(1, pid=111)
        with self.assertRaises(FileExistsError): S.record_process_creation(1, error='duplicate')

    def test_first_pass_or_live_owned_tree_blocks_second_app(self):
        self.prior(result=dict(integration_runtime_pass=True, classification=S.PASS))
        with self.assertRaisesRegex(RuntimeError, 'already passed'): S.retry_admission(2, frozen(2))
        path = S.attempt_path(1)/'supervisor_result.json'
        row = S.read_json(path)
        row.update(integration_runtime_pass=False, classification='FAIL', all_owned_processes_exited=False,
                   remaining_owned_pids=[111])
        path.write_text(json.dumps(row), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'not confirmed closed'): S.retry_admission(2, frozen(2))

    def test_guard_budget_no_claim_and_incomplete_business_are_never_retried(self):
        self.prior()
        path = S.attempt_path(1)/'result.json'
        for row in (dict(learning_stop_reason='EXECUTION_BUDGET_ADMISSION_ABORT'),
                    dict(learning_stop_reason='UNSAFE_DEADLINE_ABORT'),
                    dict(failures=[dict(type='DriveCheckError')]),
                    dict(failures=[], learning_failure={'no_claim': 100}),
                    dict(failures=[dict(type='RuntimeError', message='L2_BUSINESS_INCOMPLETE')])):
            path.write_text(json.dumps(row), encoding='utf-8')
            with self.subTest(row=row), self.assertRaises(RuntimeError): S.retry_admission(2, frozen(2))

    def test_current_bytes_profile_cross_episode_path_candidate_and_reason_required(self):
        data = frozen()
        S.check_frozen(data, 1)
        for key, value in (('task', 'old'), ('attempt_index', True), ('profile', {}),
                           ('cpu_checks_passed', False), ('startup_recovery', {}), ('retry_reason', {})):
            invalid = copy.deepcopy(data)
            invalid[key] = value
            with self.subTest(key=key), self.assertRaises((ValueError, TypeError)): S.check_frozen(invalid, 1)
        data['path_preflight']['status'] = 'NOMINAL_PATH_PREFLIGHT_PASS'
        with self.assertRaises(ValueError): S.check_frozen(data, 1)

    def constructor_defect_fixture(self):
        """Exact saved failure shape, synthetic local files; no process is created."""
        old_entry = json.loads((ROOT/'logs/scan_assignment/20261010_cr12_learning_l2/attempt_01/result.json').read_text(encoding='utf-8'))
        result = dict(natural_result(), process_exit_pass=True, native_fault_evidence=[],
                      source_config_unchanged=True, input_code_unchanged=True)
        self.prior(entry=old_entry, result=result)
        folder = S.attempt_path(1)
        (folder/'learning_execution_trace.jsonl').write_text('', encoding='utf-8')
        result = S.read_json(folder/'supervisor_result.json')
        backend = 'scripts/environments/_cr12_event_learning_backend.py'
        repaired = self.output/backend
        repaired.parent.mkdir(parents=True)
        repaired.write_text('# CPU fixture repaired constructor; never executable\n', encoding='utf-8')
        installed = self.output/'installed/valuenorm.py'
        installed.parent.mkdir()
        installed.write_text('# CPU fixture unchanged installed source\n', encoding='utf-8')
        previous = S.read_json(folder/'preflight.json')
        previous['direct_input_sha256'][backend] = '0'*64
        previous['installed_model_source_sha256'] = {str(installed): S.sha(installed)}
        (folder/'preflight.json').write_text(json.dumps(previous), encoding='utf-8')
        data = frozen(2)
        data['direct_input_sha256'][backend] = S.sha(repaired)
        data['installed_model_source_sha256'] = previous['installed_model_source_sha256']
        data['retry_reason']['changed_input_paths'].append(backend)
        repro = self.output/'repro'
        repro.mkdir()
        cpu_path, fix_path = repro/'cpu_admission_after_fix.json', repro/'engineering_fix_01.json'
        S.exclusive_json(cpu_path, dict(passed=True, app_launches_during_cpu=0, cuda_used=False,
                                      source_sha256={backend: S.sha(repaired)}))
        S.exclusive_json(fix_path, dict(kind='local_engineering_fix',
            observed_failure='ValueNorm device-changing Parameter.to loses registration',
            app_1_failure_sha256=S.sha(folder/'result.json'), app_1_supervisor_sha256=S.sha(folder/'supervisor_result.json'),
            installed_source=str(installed), strict_validator_unchanged=True, statistics_or_math_changed=False,
            physical_steps_in_failed_attempt=0, formal_seed=20261009, cpu_summary_sha256=S.sha(cpu_path)))
        data['retry_reason']['evidence_sha256'] = {p.relative_to(self.output).as_posix(): S.sha(p)
            for p in (fix_path, cpu_path, folder/'result.json', folder/'supervisor_result.json')}
        return old_entry, result, data, folder

    def test_exact_evidenced_zero_step_valuenorm_constructor_can_use_second_fix_slot(self):
        entry, result, data, folder = self.constructor_defect_fixture()
        with patch.object(S, 'ROOT', self.output):
            self.assertTrue(S.evidenced_valuenorm_constructor_failure(entry, result, folder, data))
            self.assertEqual(S.retry_admission(2, data)['actual_processes_created'], 1)
        self.assertFalse((S.attempt_path(2)).exists())

    def test_typed_contract_retry_requires_exact_error_no_physics_no_setup_no_collector(self):
        entry, result, data, folder = self.constructor_defect_fixture()
        mutations = [lambda row: row.update(completed_physics_steps=1),
            lambda row: row.update(completed_physics_steps=False),
            lambda row: row.update(controlled_step_attempted=True),
            lambda row: row.update(instance_setup=[]), lambda row: row.update(host_summary={}),
            lambda row: row.update(learning_collection={}), lambda row: row.update(learning_failure={}),
            lambda row: row.update(requests=[{}]),
            lambda row: row['failures'][0].update(message='live_valuenorm: some other contract failure'),
            lambda row: row['failures'][0].update(type='OtherContractError'),
            lambda row: row['secondary_failures'].append({'type': 'DriveCheckError'})]
        with patch.object(S, 'ROOT', self.output):
            for change in mutations:
                invalid = copy.deepcopy(entry)
                change(invalid)
                with self.subTest(change=change):
                    self.assertFalse(S.evidenced_valuenorm_constructor_failure(invalid, result, folder, data))
            for key, value in (('native_fault_evidence', [{}]), ('process_exit_pass', False),
                                ('source_config_unchanged', False), ('target_exit_code', 1)):
                with self.subTest(result_field=key):
                    self.assertFalse(S.evidenced_valuenorm_constructor_failure(entry,
                        dict(result, **{key: value}), folder, data))
            (folder/'learning_execution_trace.jsonl').write_text('{}\n', encoding='utf-8')
            self.assertFalse(S.evidenced_valuenorm_constructor_failure(entry, result, folder, data))

    def test_constructor_exception_requires_frozen_failure_fix_cpu_and_unchanged_installed_source(self):
        entry, result, data, folder = self.constructor_defect_fixture()
        fix_path = self.output/'repro/engineering_fix_01.json'
        original = S.read_json(fix_path)
        with patch.object(S, 'ROOT', self.output):
            invalid = copy.deepcopy(data)
            invalid['retry_reason']['evidence_sha256'].pop(fix_path.relative_to(self.output).as_posix())
            self.assertFalse(S.evidenced_valuenorm_constructor_failure(entry, result, folder, invalid))
            for key, value in (('strict_validator_unchanged', False), ('statistics_or_math_changed', True),
                                ('formal_seed', 12345), ('app_1_failure_sha256', '0'*64),
                                ('cpu_summary_sha256', '0'*64)):
                fix_path.write_text(json.dumps(dict(original, **{key: value})), encoding='utf-8')
                data['retry_reason']['evidence_sha256'][fix_path.relative_to(self.output).as_posix()] = S.sha(fix_path)
                with self.subTest(fix_field=key):
                    self.assertFalse(S.evidenced_valuenorm_constructor_failure(entry, result, folder, data))
            fix_path.write_text(json.dumps(original), encoding='utf-8')
            data['retry_reason']['evidence_sha256'][fix_path.relative_to(self.output).as_posix()] = S.sha(fix_path)
            installed = next(iter(data['installed_model_source_sha256']))
            Path(installed).write_text('# changed installed ValueNorm\n', encoding='utf-8')
            self.assertFalse(S.evidenced_valuenorm_constructor_failure(entry, result, folder, data))

    def test_command_preserves_successful_gui_candidate_seed_and_unique_private_directory(self):
        command = S.build_command(S.attempt_path(1), frozen())
        self.assertEqual(S.ROOT, ROOT)
        for flag, value in (('--policy-seed', '20261009'), ('--integration-case', S.profile.PROFILE_NAME),
                            ('--device', 'cuda:0')):
            self.assertEqual(command[command.index(flag)+1], value)
        self.assertIn('--enable_cameras', command)
        self.assertNotIn('--headless', command)
        self.assertNotIn('--record-handover-video', command)
        kit = next(row[len('--kit_args='):] for row in command if row.startswith('--kit_args=')).split()
        for token in R.recovery_manifest()['kit_tokens']:
            self.assertEqual(kit.count(token), 1)
        self.assertIn('--/app/userConfigPath='+(S.attempt_path(1)/'private_config/user.config.json').as_posix(), kit)

    def test_native_audio_exclusion_does_not_hide_gpu_failure_after_twenty_notices(self):
        audio = ('2026-10-09 13:20:00 [12,345ms] [Info] [carb.audio.notify] '
            'audio device notification DEVICE_REMOVED {device = 0x1a2B, direction = playback, context = 0Ab2}')
        fault = '[Error] [gpu.foundation] DXGI_ERROR_DEVICE_REMOVED'
        path = self.output/'console.log'
        path.write_text('\n'.join([audio]*25+[fault]), encoding='utf-8')
        excluded, faults = S.scan_native_faults([path])
        self.assertEqual(excluded['count'], 25)
        self.assertEqual([row['text'] for row in faults], [fault])

    def test_natural_exit_missing_or_invalid_any_key_fails_closed(self):
        good = natural_result()
        self.assertTrue(S.natural_exit_pass(good))
        for key in good:
            invalid = copy.deepcopy(good)
            invalid.pop(key)
            with self.subTest(missing=key): self.assertFalse(S.natural_exit_pass(invalid))
        for key, value in (('target_exit_code', 1), ('conda_exit_code', 1), ('timed_out', True),
                            ('remaining_owned_pids', [111]), ('termination_requested', True)):
            invalid = dict(good, **{key: value})
            with self.subTest(key=key): self.assertFalse(S.natural_exit_pass(invalid))

    def test_candidate_readback_and_each_cli_token_required(self):
        class Settings:
            def get(self, key): return R.SETTINGS[key]
        class Window:
            def get_width(self): return 1440
            def get_height(self): return 900
            def is_maximized(self): return False
        entry = dict(policy_startup_recovery=R.sample_post_app(Settings(), Window()))
        result = dict(startup_recovery=R.recovery_manifest(), stage_names=['policy_startup_recovery_verified'],
            console_evidence=dict(final_kit_argv=R.recovery_manifest()['kit_tokens']))
        self.assertTrue(S.startup_recovery_pass(entry, result))
        for key, value in (('passed', False), ('native_size', [120, 0]), ('checks', {})):
            invalid = copy.deepcopy(entry)
            invalid['policy_startup_recovery'][key] = value
            with self.subTest(key=key): self.assertFalse(S.startup_recovery_pass(invalid, result))
        result['console_evidence']['final_kit_argv'].append('--/app/window/x=65')
        self.assertFalse(S.startup_recovery_pass(entry, result))

    def test_canonical_cpu_projection_with_synthetic_host_facts_passes_offline_trace_only(self):
        trace, entry = synthetic_trace_fixture()
        self.assertTrue(S.validate_learning_trace(trace, entry))
        self.assertFalse(all(v is True for v in S.completion_checks(entry, {}, self.output).values()))
        self.assertEqual(entry['learning_collection']['seal']['source_kind'], 'cpu_synthetic')

    def test_trace_raw_logprob_reward_current_terminal_and_receipt_mutations_fail_closed(self):
        trace, entry = synthetic_trace_fixture()
        mutations = [lambda t, e: t[2]['raw_action'][0][0].__setitem__(0, 4),
            lambda t, e: t[2]['behavior_logprob'][0][0].__setitem__(0, 0.),
            lambda t, e: t[2]['reward'].__setitem__('physics_step_after', 11),
            lambda t, e: t[2]['reward']['team'][0][0].__setitem__(0, 1.),
            lambda t, e: t[3]['identity'].__setitem__('publication_identity', 'stale'),
            lambda t, e: e['authority_deliveries'][0].__setitem__('claim_token', 999),
            lambda t, e: t.pop(), lambda t, e: e['requests'].pop()]
        for change in mutations:
            bad_t, bad_e = copy.deepcopy(trace), copy.deepcopy(entry)
            change(bad_t, bad_e)
            with self.subTest(change=change): self.assertFalse(S.validate_learning_trace(bad_t, bad_e))

    def test_source_one_owned_popen_no_old_module_mutation_and_180_1800_limits(self):
        source = S.SELF_PATH.read_text(encoding='utf-8')
        tree = ast.parse(source)
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        popens = [n for n in calls if isinstance(n.func, ast.Attribute) and n.func.attr == 'Popen']
        self.assertEqual(len(popens), 1)
        self.assertEqual(ast.literal_eval(next(k.value for k in popens[0].keywords if k.arg == 'creationflags')), 4)
        self.assertNotIn('shell', {k.arg for k in popens[0].keywords})
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign):
                for target in n.targets:
                    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name):
                        self.assertNotIn(target.value.id, {'base', 'policy', 'prepare', 'profile'})
        self.assertIn('app_limit_seconds=180.', source)
        self.assertIn('total_limit_seconds=1800.', source)
        self.assertIn('20261010_LearningL2', S.MUTEX_NAME)
        self.assertEqual(S.MAX_APPS, 2)

    def test_episode_artifact_paths_and_missing_completion_data_cannot_pass(self):
        row = dict(episode_generation=0, robot_id=0, task_id=0, claim_token=1)
        a = S.request_directory(self.output, row)
        b = S.request_directory(self.output, dict(row, episode_generation=1))
        self.assertNotEqual(a, b)
        self.assertIn('episode_000', a.parts)
        checks = S.completion_checks({}, {}, self.output)
        self.assertEqual(sum(value is True for value in checks.values()), 0)
        self.assertEqual(len([name for name in checks if name != 'predicate_error']), 19)


if __name__ == '__main__':
    unittest.main(verbosity=2)

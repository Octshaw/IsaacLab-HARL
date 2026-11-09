"""Native milestone CPU admission and raw-log tests; never constructs a Kit App."""
from __future__ import annotations

import copy
import ctypes
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import supervise_cr12_carrier_poisson_reference as s
import run_cr12_carrier_poisson_reference as entry
from test_cr12_carrier_poisson_supervisor import AdmissionFixture, reference_records, write


class NativeSupervisorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Read only DLL bytes; never load nvcuda or initialize CUDA.
        cls.driver_sha = s.owned.sha('C:/Windows/System32/nvcuda.dll')

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.f = AdmissionFixture(temporary.name)
        for owner, name, value in ((s, 'ROOT', self.f.root), (s, 'OUTPUT', self.f.output),
                (s, 'RECOVERY_MODE', True), (s, 'NATIVE_MODE', True),
                (s, 'RECOVERY_ROLES', {'DIAG_NATIVE', 'R1', 'D1'}),
                (s, 'LEDGER_SCHEMA', s.NATIVE_LEDGER_SCHEMA), (s, 'CANDIDATE', entry.NATIVE_CANDIDATE),
                (s, 'LIMITS', copy.deepcopy(entry.NATIVE_LIMITS)), (s.owned, 'SOURCE_CONFIG', self.f.source)):
            p = patch.object(owner, name, value); p.start(); self.addCleanup(p.stop)
        write(self.f.root/'capture_plan.json', dict(evidence_kind='CPU_SYNTHETIC', automatic_replay=False))

    def frozen(self, index=1, role='DIAG_NATIVE', kind='diagnostic'):
        result = self.f.frozen(index, 'D1' if role == 'D1' else 'R1', kind)
        result.update(run_role=role, diagnostic_environment={}, execution_conditions=dict(
            entry.RECOVERY_EXECUTION_CONDITIONS,
            native_capture='cuda_driver_error_log' if role == 'DIAG_NATIVE' else 'none'))
        result['recovery_reason'].update(purpose='CPU fixture admission', change='Bounded native observation',
            falsifier='Constructor or first-play failure prevents a valid reference',
            semantic_impact='Original protocol unchanged; DIAG cannot qualify formal reference',
            previous_evidence=[dict(path='cpu.json', sha256=s.owned.sha(self.f.root/'cpu.json'),
                                    review='Synthetic CPU evidence only')])
        if role == 'DIAG_NATIVE':
            result['capture_plan'] = dict(tool='cuda_driver_error_log', output='capture/cuda_driver.log',
                driver_path='C:/Windows/System32/nvcuda.dll', driver_sha256=self.driver_sha,
                driver_version='32.0.16.1060', plan_path='capture_plan.json',
                plan_sha256=s.owned.sha(self.f.root/'capture_plan.json'),
                external_tool_process=False, automatic_replay=False, cuda_launch_blocking=False)
            result['diagnostic_contract'] = dict(endpoint='first_play', play=True, physics_cap=5, target_calls=0)
        return result

    def complete(self, index, frozen, extra=None):
        attempt = s.attempt_path(index)
        outer = dict(case_id=frozen['case_id'], run_role=frozen['run_role'],
            all_owned_processes_exited=True, milestone_stop_required=False, elapsed_seconds=20.,
            stage_names=['app_constructor_begin'], app_ready_event=None, total_physics=None)
        outer.update(extra or {})
        write(attempt/'preflight.json', frozen); write(attempt/'supervisor_result.json', outer)
        common = dict(attempt_index=index, case_id=frozen['case_id'], run_role=frozen['run_role'],
                      preflight_sha256=s.owned.sha(attempt/'preflight.json'))
        s.append_ledger(dict(common, event='reserved', recovery_kind=frozen['recovery_reason']['kind']))
        s.append_ledger(dict(common, event='process_created', pid=123, app_budget_consumed=1))
        s.append_ledger(dict(common, event='completed', elapsed_seconds=outer['elapsed_seconds'],
            supervisor_sha256=s.owned.sha(attempt/'supervisor_result.json')))

    def monitor(self, *, previous_bytes=0):
        frozen = self.frozen(); attempt = s.attempt_path(1)
        monitor = s.NativeCaptureMonitor(attempt, frozen, started=time.monotonic(), previous_bytes=previous_bytes)
        monitor.path.parent.mkdir(parents=True)
        return monitor

    def supplemented(self, index=1):
        frozen = self.frozen(index)
        frozen['execution_conditions']['native_supplement'] = s.NATIVE_SUPPLEMENT
        frozen['capture_plan']['supplement'] = dict(tool=s.NATIVE_SUPPLEMENT,
            library_path=s.CUPTI_LIBRARY, library_sha256=s.owned.sha(s.CUPTI_LIBRARY),
            file_version='2023.1.1.0', expected_api_version=18,
            output='capture/cupti_driver.jsonl', max_bytes=134217728, stack_frames=48, ring_events=256)
        return frozen

    def test_supplement_exact_installed_tool_and_formal_isolation(self):
        original, frozen = self.frozen(), self.supplemented()
        s.validate_recovery_contract(original, 1); s.validate_recovery_contract(frozen, 1)
        self.assertFalse(s.same_execution(original, frozen))
        changes = [('tool','cupti_driver_callbacks'), ('library_path','foreign.dll'),
            ('library_sha256','wrong'), ('file_version','2023.0.0.0'), ('expected_api_version',19),
            ('output','../cupti.jsonl'), ('max_bytes',134217729), ('stack_frames',49), ('ring_events',257)]
        for key, value in changes:
            with self.subTest(supplement=key), self.assertRaises(ValueError):
                bad = copy.deepcopy(frozen); bad['capture_plan']['supplement'][key] = value
                s.validate_recovery_contract(bad, 1)
        for role in ('R1','D1'):
            with self.subTest(formal=role), self.assertRaises(ValueError):
                bad = self.frozen(role=role); bad['execution_conditions']['native_supplement'] = s.NATIVE_SUPPLEMENT
                s.validate_recovery_contract(bad, 1)
        for condition in ('ABSENT', None, 'cupti_driver_callbacks'):
            with self.subTest(condition=condition), self.assertRaises(ValueError):
                bad = copy.deepcopy(frozen)
                if condition == 'ABSENT': del bad['execution_conditions']['native_supplement']
                else: bad['execution_conditions']['native_supplement'] = condition
                s.validate_recovery_contract(bad, 1)
        for role in ('R1','D1'):
            with self.subTest(clean_formal=role):
                formal = self.frozen(role=role); s.validate_recovery_contract(formal, 1)
                env, _, removed = s.build_child_environment(formal,
                    {'CUDA_LOG_FILE':'foreign', 'CUDA_LAUNCH_BLOCKING':'1'}, attempt=s.attempt_path(1))
                self.assertNotIn('CUDA_LOG_FILE', env); self.assertNotIn('CUDA_LAUNCH_BLOCKING', env)
                self.assertEqual(set(removed), {'CUDA_LOG_FILE','CUDA_LAUNCH_BLOCKING'})

    def test_supplement_external_stop_starts_closeout_without_scientific_promotion(self):
        for category in ('TOOL_NOT_APPLICABLE','TOOL_ERROR','NATIVE_FATAL'):
            with self.subTest(category=category):
                attempt = self.f.output/category; attempt.mkdir()
                monitor = s.NativeCaptureMonitor(attempt, self.supplemented(), started=time.monotonic())
                packet = dict(schema='cr12_native_capture_stop_v1', source=s.NATIVE_SUPPLEMENT,
                    reason=category, category=category, fatal=category=='NATIVE_FATAL', capture_truncated=False)
                write(attempt/'capture_stop_request.json', packet)
                original = (attempt/'capture_stop_request.json').read_bytes()
                captured = monitor.poll(); self.assertEqual(captured['stop_reason'], category)
                self.assertEqual(captured['external_stop_request']['packet'], packet)
                self.assertIsNone(captured['first_native_failure'])
                budget = s.RecoveryStageBudget(100.,7200.,role_bounds=s.role_limits(self.supplemented()))
                budget.observe('app_constructor_begin',101.)
                budget.observe('closing_begin',110.)
                self.assertEqual(budget.hard_deadline(),230.)
                budget.observe('closing_begin',120.)
                self.assertEqual(budget.hard_deadline(),230.)
                self.assertEqual(budget.stop_reason(225.),'closing')
                # Driver monitor may find a later known fatal; the first stop packet stays intact.
                monitor._stop_request('KNOWN_FATAL_CUDA_DRIVER_ERROR',fatal=True)
                self.assertEqual((attempt/'capture_stop_request.json').read_bytes(), original)
                outcome = s.recovery_outcome({'classification':category},
                    {'all_owned_processes_exited':True},run_role='DIAG_NATIVE')
                self.assertEqual(outcome['milestone_state'],'RECOVERY_PENDING')
                self.assertFalse(outcome['valid_experiment_established'])

    def test_supplement_truncation_and_bad_control_packet_are_bounded(self):
        for invalid in (False, True):
            with self.subTest(invalid_control=invalid):
                attempt=self.f.output/str(invalid);attempt.mkdir()
                raw=attempt/'raw.log';raw.write_bytes(b'preserve original bytes')
                monitor=s.NativeCaptureMonitor(attempt,self.supplemented(),started=time.monotonic())
                if invalid:
                    (attempt/'capture_stop_request.json').write_text('{broken',encoding='utf-8')
                else:
                    write(attempt/'capture_stop_request.json',dict(reason='CAPTURE_TRUNCATED',
                        source=s.NATIVE_SUPPLEMENT,capture_truncated=True,fatal=False))
                summary=monitor.poll()
                self.assertEqual(summary['stop_reason'],'INVALID_CAPTURE_STOP_REQUEST' if invalid else 'CAPTURE_TRUNCATED')
                self.assertEqual(summary['capture_truncated'],not invalid)
                self.assertIsNone(summary['first_native_failure'])
                self.assertEqual(raw.read_bytes(),b'preserve original bytes')
        monitor=self.monitor()
        with patch.object(s,'LIMITS',dict(s.LIMITS,capture_attempt_bytes=1)):
            monitor.path.write_bytes(b'raw')
            self.assertTrue(monitor.poll()['capture_truncated'])
        self.assertEqual(monitor.path.read_bytes(),b'raw')

    def test_supplement_atomic_first_request_survives_driver_writer_race(self):
        monitor=self.monitor();destination=monitor.attempt/'capture_stop_request.json'
        original_rename=s.os.rename
        packet=dict(reason='TOOL_NOT_APPLICABLE',source=s.NATIVE_SUPPLEMENT,fatal=False,capture_truncated=False)
        def competing_writer(source,target):
            write(destination,packet)
            return original_rename(source,target)
        with patch.object(s.os,'rename',side_effect=competing_writer):
            monitor._stop_request('KNOWN_FATAL_CUDA_DRIVER_ERROR',fatal=True)
        self.assertEqual(s.owned.read_json(destination),packet)
        self.assertEqual(monitor.stop_reason,'TOOL_NOT_APPLICABLE')
        self.assertFalse(destination.with_suffix('.json.supervisor.tmp').exists())

    def test_native_profile_budget_and_previous_mode_are_separate(self):
        self.assertEqual(s.app_limit(), 6); self.assertEqual(s.cumulative_tree_limit(), 7200)
        for role, expected in [('DIAG_NATIVE', (600, 1800, 120)), ('R1', (180, 600, 60)), ('D1', (180, 600, 60))]:
            with self.subTest(role=role):
                bounds = s.role_limits(self.frozen(role=role))
                self.assertEqual(tuple(bounds.values()), expected)
                b = s.RecoveryStageBudget(100., 7200., role_bounds=bounds)
                b.observe('app_constructor_begin', 101.)
                self.assertIsNone(b.stop_reason(101.+expected[0]-5.01))
                self.assertEqual(b.stop_reason(101.+expected[0]-5), 'constructor')
                b.observe('app_ready', 101.+expected[0]-.01)
                self.assertFalse(b.evidence(101.+expected[0])['constructor_limit_exceeded'])
                b.observe('closing_begin', 102.+expected[0])
                self.assertEqual(b.hard_deadline(), 102.+expected[0]+expected[2])
        near = s.RecoveryStageBudget(100., 70., role_bounds=s.role_limits(self.frozen()))
        self.assertEqual(near.stop_reason(160.), 'milestone_cumulative')
        self.assertEqual(near.hard_deadline(), 170.)
        s.configure_recovery_milestone()
        self.assertFalse(s.NATIVE_MODE); self.assertEqual(s.cumulative_tree_limit(), 3600)
        self.assertEqual(s.LEDGER_SCHEMA, s.RECOVERY_LEDGER_SCHEMA)
        s.configure_native_recovery_milestone()
        self.assertEqual(s.OUTPUT, entry.NATIVE_OUTPUT); self.assertEqual(s.LIMITS, entry.NATIVE_LIMITS)

    def test_cpu_prepare_private_config_exact_python_and_env_isolation(self):
        frozen = self.frozen(); original = self.f.source.read_bytes()
        with patch.object(s.subprocess, 'Popen') as launch:
            s.prepare_attempt(1, frozen)
        launch.assert_not_called(); self.assertEqual(self.f.source.read_bytes(), original)
        current = s.check_frozen(1); command = s.build_command(s.attempt_path(1), current)
        self.assertIn(str(s.owned.ENV_PREFIX/'python.exe'), command)
        self.assertIn('--native-recovery-milestone', command); self.assertNotIn('--recovery-milestone', command)
        kit = next(v for v in command if v.startswith('--kit_args='))
        self.assertIn(s.DEFERRED_VIEWPORT_TOKEN, kit)
        self.assertIn('--/app/userConfigPath='+(s.attempt_path(1)/'private_config/user.config.json').as_posix(), kit)
        inherited = {'CUDA_LOG_FILE':'foreign.log', 'CUDA_LAUNCH_BLOCKING':'1', 'KEEP':'value'}
        for role in ('DIAG_NATIVE', 'R1', 'D1'):
            with self.subTest(role=role):
                env, overrides, removed = s.build_child_environment(self.frozen(role=role), inherited, attempt=s.attempt_path(1))
                self.assertNotIn('CUDA_LAUNCH_BLOCKING', env); self.assertIn('CUDA_LAUNCH_BLOCKING', removed)
                self.assertEqual(env['KEEP'], 'value')
                if role == 'DIAG_NATIVE':
                    self.assertEqual(env['CUDA_LOG_FILE'], str(s.attempt_path(1)/'capture/cuda_driver.log'))
                    self.assertEqual(overrides['CUDA_LOG_FILE'], env['CUDA_LOG_FILE'])
                else:
                    self.assertNotIn('CUDA_LOG_FILE', env); self.assertIn('CUDA_LOG_FILE', removed)
        self.assertEqual(inherited['CUDA_LOG_FILE'], 'foreign.log')
        self.assertEqual(s.read_ledger(), {})

    def test_capture_plan_and_zero_target_contract_fail_closed(self):
        frozen = self.frozen(); s._validate_common(frozen, 1)
        changes = [('automatic_replay', True), ('external_tool_process', True), ('cuda_launch_blocking', True),
                   ('driver_sha256', 'wrong'), ('driver_path', 'C:/Windows/System32/kernel32.dll'),
                   ('driver_version', 'UNKNOWN'), ('output', '../capture/cuda_driver.log'), ('plan_sha256', 'wrong')]
        for key, value in changes:
            with self.subTest(plan=key), self.assertRaises(ValueError):
                invalid = copy.deepcopy(frozen); invalid['capture_plan'][key] = value
                s.validate_recovery_contract(invalid, 1)
        for change in ({'target_calls':1}, {'physics_cap':6}, {'play':False}, {'endpoint':'source_create'}):
            with self.subTest(contract=change), self.assertRaises(ValueError):
                invalid = copy.deepcopy(frozen); invalid['diagnostic_contract'].update(change)
                s.validate_recovery_contract(invalid, 1)
        for role in ('R1', 'D1'):
            with self.subTest(formal_plan=role), self.assertRaises(ValueError):
                invalid = self.frozen(role=role); invalid['capture_plan'] = frozen['capture_plan']
                s.validate_recovery_contract(invalid, 1)
        with self.assertRaises(ValueError):
            invalid = copy.deepcopy(frozen); invalid['diagnostic_environment'] = {'CUDA_LAUNCH_BLOCKING':'1'}
            s.validate_recovery_contract(invalid, 1)

    def test_six_shared_apps_three_diagnostics_cumulative_and_unresolved_gates(self):
        for i, role in enumerate(('DIAG_NATIVE', 'R1', 'DIAG_NATIVE', 'R1', 'DIAG_NATIVE', 'R1'), 1):
            self.complete(i, self.frozen(i, role))
        state = s.read_ledger(); self.assertEqual(len(state), 6)
        self.assertEqual(s.cumulative_tree_seconds(state), 120.)
        with self.assertRaises(ValueError): s.attempt_path(7)
        with self.assertRaises(ValueError): s.admit_recovery_case(7, self.frozen(7), state)
        # Independent three-diagnostic cap at slot four, without running any process.
        rows = s._jsonl(s.OUTPUT/'repro/app_ledger.jsonl')
        four = [dict(row, run_role='DIAG_NATIVE') for row in rows[:12]]
        with self.assertRaises(ValueError): s.ledger_state(four)
        state3 = s.ledger_state(four[:9])
        with self.assertRaises(ValueError): s.admit_recovery_case(4, self.frozen(4), state3)
        exhausted = copy.deepcopy(state3); exhausted[1]['elapsed_seconds'] = 7160.
        with self.assertRaises(ValueError): s.admit_recovery_case(4, self.frozen(4, 'R1'), exhausted)
        with self.assertRaises(ValueError): s.ledger_state([rows[0], rows[0]])

    def test_retry_requires_constructor_before_useful_capture_and_only_once(self):
        first = self.frozen(); self.complete(1, first)
        second = self.frozen(2, kind='same_condition_retry'); s.admit_case(2, second)
        outer_path = s.attempt_path(1)/'supervisor_result.json'
        base = s.owned.read_json(outer_path)
        state = s.read_ledger()
        for changed in ({'app_ready_event':{}}, {'total_physics':1},
                        {'capture_summary':{'supported_native_entries':1}},
                        {'capture_summary':{'first_native_failure':{'code':700}}}):
            with self.subTest(previous=changed), patch.object(s, 'read_ledger', return_value=state):
                write(outer_path, dict(base, **changed))
                with self.assertRaises(ValueError): s.admit_case(2, second)
        write(outer_path, base)
        self.complete(2, second)
        with self.assertRaises(ValueError): s.admit_case(3, self.frozen(3, kind='same_condition_retry'))
        cosmetic = copy.deepcopy(first); cosmetic['capture_plan']['plan_sha256'] = 'new review only'
        self.assertTrue(s.same_execution(first, cosmetic))

    def test_formal_reference_needs_clean_capture_and_d1_matches_fresh_r1(self):
        attempt = s.attempt_path(1); record, outer = reference_records(attempt)
        record['run_role'] = outer['run_role'] = 'R1'; write(attempt/'result.json', record)
        frozen = self.frozen(role='R1', kind='initial_case')
        outer.update(capture_summary=dict(capture_validity='NOT_RUN', read_error=None,
            capture_truncated=False, first_native_failure=None), target_image_matches_expected=True)
        self.complete(1, frozen, outer)
        reference = s.reconcile_attempt(1); self.assertTrue(reference['qualified'], reference)
        d1 = self.frozen(2, 'D1', 'conditional_d1')
        d1.update(r1_attempt=1, r1_reference=reference['r1_reference']); s.admit_case(2, d1)
        for key, value in [('native_capture','cuda_driver_error_log'), ('cuda_launch_blocking',True),
                           ('viewport_startup','changed')]:
            with self.subTest(changed=key), self.assertRaises(ValueError):
                bad = copy.deepcopy(d1); bad['execution_conditions'][key] = value; s.admit_case(2, bad)
        for modified in ({'capture_truncated':True}, {'read_error':'failed'}, {'capture_validity':'NATIVE_ENTRIES_PRESENT_UNREVIEWED'}):
            with self.subTest(capture=modified):
                bad = copy.deepcopy(outer); bad['capture_summary'].update(modified)
                self.assertFalse(s.native_formal_capture_clean(frozen, bad))
        self.assertFalse(s.native_formal_capture_clean(self.frozen(), outer))
        verdict = s.recovery_outcome(record, outer, run_role='DIAG_NATIVE')
        self.assertFalse(verdict['valid_experiment_established'])
        self.assertTrue(verdict['diagnostic_only'])

    def test_driver_log_normal_capability_and_first_fatal_partial_line(self):
        monitor = self.monitor()
        self.assertEqual(monitor.poll()['capture_validity'], 'NOT_CONFIRMED')
        monitor.path.write_bytes(b'CUDA driver log initialized\ncuDeviceGetAttribute returned CUDA_ERROR_NOT_SUPPORTED\n')
        observed = monitor.poll(); self.assertEqual(observed['supported_native_entries'], 1)
        self.assertIsNone(observed['first_native_failure']); self.assertIsNone(observed['stop_reason'])
        self.assertEqual(observed['capture_validity'], 'NATIVE_ENTRIES_PRESENT_UNREVIEWED')
        with monitor.path.open('ab') as stream: stream.write(b'cuStreamSynchronize -> CUDA_ERROR_ILLEGAL_')
        self.assertIsNone(monitor.poll()['first_native_failure'])
        with monitor.path.open('ab') as stream: stream.write(b'ADDRESS (700)\nCUDA error 719\n')
        original = monitor.path.read_bytes(); observed = monitor.poll(final=True)
        self.assertEqual(observed['first_native_failure']['code'], 700)
        self.assertEqual(observed['first_native_failure']['line'], 3)
        stop = s.owned.read_json(monitor.attempt/'capture_stop_request.json')
        self.assertEqual(stop['reason'], 'KNOWN_FATAL_CUDA_DRIVER_ERROR'); self.assertTrue(stop['fatal'])
        self.assertEqual(monitor.path.read_bytes(), original)
        self.assertEqual(s.owned.read_json(monitor.attempt/'first_native_failure.json')['code'], 700)
        self.assertFalse((monitor.attempt/'capture_stop_request.json.tmp').exists())
        for line in ('CUDA error 700', 'error code: 710', 'CUresult=719'):
            with self.subTest(fatal=line): self.assertIsNotNone(s.fatal_cuda_line(line))
        for line in ('line 700 queried cuDeviceGet', 'CUDA_ERROR_NOT_SUPPORTED', 'cuGetProcAddress symbol not found', 'error 1700'):
            with self.subTest(capability=line): self.assertIsNone(s.fatal_cuda_line(line))

    def test_single_and_cumulative_output_caps_preserve_raw_and_observe_growth(self):
        for previous, cap, total in ((0, 100, 1000), (90, 1000, 150)):
            with self.subTest(previous=previous):
                attempt = self.f.output/f'bytes_{previous}'; attempt.mkdir()
                monitor = s.NativeCaptureMonitor(attempt, self.frozen(), started=time.monotonic(), previous_bytes=previous)
                monitor.path.parent.mkdir(); raw = b'original raw bytes'*8; monitor.path.write_bytes(raw)
                with patch.object(s, 'LIMITS', dict(s.LIMITS, capture_attempt_bytes=cap, capture_total_bytes=total)):
                    result = monitor.poll()
                    self.assertTrue(result['capture_truncated']); self.assertIsNotNone(result['limit_first_observation'])
                    self.assertEqual(result['stop_reason'], 'CAPTURE_TRUNCATED_OUTPUT_LIMIT')
                    (attempt/'closeout.txt').write_bytes(b'closeout')
                    final = monitor.poll(final=True)
                    self.assertGreater(final['closeout_growth_after_limit_bytes'], 0)
                    self.assertGreater(final['attempt_limit_overshoot_bytes']+final['cumulative_limit_overshoot_bytes'], 0)
                    self.assertEqual(monitor.path.read_bytes(), raw)

    def test_truncated_input_and_numeric_fatal_at_end_cannot_look_clean(self):
        monitor = self.monitor(); monitor.path.write_bytes(b'CUDA error 710')
        self.assertIsNone(monitor.poll()['first_native_failure'])
        self.assertEqual(monitor.poll(final=True)['first_native_failure']['code'], 710)
        monitor.path.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'truncated'): monitor.poll()

    def test_readonly_current_cpu_process_metadata_and_registry_projection(self):
        kernel = ctypes.WinDLL('kernel32', use_last_error=True); ntdll = ctypes.WinDLL('ntdll')
        kernel.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
        info = s.process_image_and_parent(kernel, ntdll, kernel.GetCurrentProcess())
        self.assertEqual(info['query_errors'], [])
        self.assertEqual(Path(info['image_path']).resolve(), Path(sys.executable).resolve())
        self.assertEqual(info['parent_pid'], os.getppid())
        registry = object.__new__(s.NativeProcessRegistry)
        registry.records = {os.getpid():dict(native_identity=info)}
        owned_row = dict(pid=os.getpid(), creation_filetime=123, ownership='CPU_FIXTURE', actual_exit_code=259)
        with patch.object(s.ProcessRegistry, 'snapshot', return_value=[owned_row]):
            result = registry.snapshot()[0]
        self.assertEqual(result['creation_filetime'], 123); self.assertEqual(result['parent_pid'], os.getppid())
        self.assertEqual(result['ownership'], 'CPU_FIXTURE')


if __name__ == '__main__':
    unittest.main(verbosity=2)

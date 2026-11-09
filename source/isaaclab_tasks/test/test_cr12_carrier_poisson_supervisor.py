"""Targeted CPU supervision admission; fake event/physics ports are not runtime evidence."""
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
import supervise_cr12_carrier_poisson_reference as s
import _cr12_carrier_reference_runtime as rr
from test_cr12_carrier_reference_runtime import Fixture


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, allow_nan=False), encoding='utf-8')


def reference_records(attempt):
    """Use the real new wrapper and original target AST, with explicit fake physics."""
    attempt.mkdir(parents=True, exist_ok=True)
    journal = rr.DurableJournal(attempt/'probe_trace.jsonl')
    f = Fixture(journal=journal)
    f.complete()
    f.runtime.observe_stopped()
    runtime = f.runtime.summary()
    entry = dict(case_id='R1', runtime=runtime, sealed_probe=f.runtime.sealed_probe,
        reference_configuration=dict(admission_problems=[], evidence_kind='CPU_FAKE_SCENE'),
        native_view=dict(backend_ordinal=-1, frontend='FrontendNumpy', count=1, valid=True,
                         native_parameters={'get_masses': [[1.]]}),
        simulation_stop_requested=True, simulation_stopped_event_observed=True,
        native_errors=[], secondary_failures=[], lab_reset_calls=0,
        explicit_simulate_fetch_render_calls=0, business_transitions=0, no_cr12=True,
        stage_outer_updates=2, playing_outer_updates=6, stage_elapsed_s=.01, playing_elapsed_s=.02,
        probe_evidence_complete=True, app_close_returned='NOT_OBSERVED', post_close_clock_evidence='UNKNOWN')
    write(attempt/'result.json', entry)
    write(attempt/'probe_result.json', {'probe': f.runtime.sealed_probe})
    records = [dict(pid=21, creation_filetime=101, actual_exit_code=0),
               dict(pid=22, creation_filetime=102, actual_exit_code=0)]
    outer = dict(case_id='R1', conda_pid=21, target_pid=22, conda_exit_code=0, target_exit_code=0,
        job_assigned=True, process_resumed=True, all_owned_processes_exited=True,
        remaining_owned_pids=[], console_drain_complete=True, timed_out=False,
        termination_requested=False, supervisor_errors=[],
        stage_names=['process_started', 'app_constructor_begin', 'app_ready', 'app_close_begin'],
        owned_process_exit_records=records, owned_process_identities_complete=True,
        process_exit_pass=True, source_config_unchanged=True, frozen_inputs_unchanged=True,
        native_fault_evidence=[], startup_diagnostics_result={'status': 'PASS'})
    write(attempt/'supervisor_result.json', outer)
    (attempt/'force_events.jsonl').write_text('', encoding='utf-8')
    return entry, outer


class AdmissionFixture:
    def __init__(self, path):
        self.root, self.output = Path(path), Path(path)/'task'
        self.source = self.root/'source.json'
        write(self.source, {'persistent': {'app': {'window': {'width': 1440, 'height': 900, 'maximized': False}}}})
        for name in s.REQUIRED:
            p = self.root/name; p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('# CPU fixture '+name, encoding='utf-8')
        self.installed = self.root/'installed_source.py'
        self.installed.write_text('# synthetic installed source', encoding='utf-8')
        write(self.root/'cpu.json', {'evidence_kind': 'CPU_SYNTHETIC'})
        (self.output/'repro').mkdir(parents=True)
    def frozen(self, index=1, case='R1', kind='initial_case'):
        return dict(candidate=s.CANDIDATE, case_id=case, attempt_index=index,
            profile=s.protocol_manifest(), comparison=copy.deepcopy(s.COMPARISON), limits=copy.deepcopy(s.LIMITS),
            cpu_checks_passed=True, startup_recovery=s.recovery_manifest(),
            direct_input_sha256={p: s.owned.sha(self.root/p) for p in s.REQUIRED},
            installed_source_sha256={str(self.installed): s.owned.sha(self.installed)},
            cpu_evidence_sha256={'cpu.json': s.owned.sha(self.root/'cpu.json')},
            recovery_reason=dict(kind=kind, previous_attempt=index-1))
    def ledger_complete(self, index, frozen, outer):
        attempt = self.output/f'attempt_{index:02d}'
        write(attempt/'preflight.json', frozen)
        write(attempt/'supervisor_result.json', outer)
        common = dict(attempt_index=index, case_id=frozen['case_id'], preflight_sha256=s.owned.sha(attempt/'preflight.json'))
        s.append_ledger(dict(common, event='reserved', recovery_kind=frozen['recovery_reason']['kind']))
        s.append_ledger(dict(common, event='process_created', pid=21, app_budget_consumed=1))
        s.append_ledger(dict(common, event='completed', supervisor_sha256=s.owned.sha(attempt/'supervisor_result.json')))


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.f = AdmissionFixture(temporary.name)
        for owner, name, value in ((s, 'ROOT', self.f.root), (s, 'OUTPUT', self.f.output),
                                  (s.owned, 'SOURCE_CONFIG', self.f.source)):
            p = patch.object(owner, name, value); p.start(); self.addCleanup(p.stop)

    def test_prepare_uses_private_copy_and_cpu_command_without_launch(self):
        frozen = self.f.frozen()
        original = self.f.source.read_bytes()
        with patch.object(s.subprocess, 'Popen') as launch:
            s.prepare_attempt(1, frozen)
        launch.assert_not_called()
        current = s.check_frozen(1)
        command = s.build_command(s.attempt_path(1), current)
        self.assertEqual(command[command.index('--case-id')+1], 'R1')
        self.assertEqual(command[command.index('--device')+1], 'cpu')
        self.assertEqual(self.f.source.read_bytes(), original)
        self.assertEqual(s.read_ledger(), {})
        for index in (0, 4, True, 1., '1'):
            with self.subTest(index=index), self.assertRaises(ValueError): s.attempt_path(index)

    def test_strict_frozen_inputs_and_no_navigation_admission(self):
        original = self.f.frozen()
        for change in ({'cpu_checks_passed': 1}, {'installed_source_sha256': {}},
                       {'limits': dict(s.LIMITS, apps=True)}, {'comparison': {}},
                       {'profile': {}}, {'case_id': 'third_mode'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                s._validate_common(dict(original, **change), 1)
        name = 'AgentRead/nav.md'; write(self.f.root/name, {})
        frozen = copy.deepcopy(original); frozen['direct_input_sha256'][name] = s.owned.sha(self.f.root/name)
        with self.assertRaises(ValueError): s._validate_common(frozen, 1)
        (self.f.root/s.ENTRY).write_text('# changed', encoding='utf-8')
        with patch.object(s.owned, 'check_input_desktop') as desktop, patch.object(s.subprocess, 'Popen') as launch:
            with self.assertRaises(ValueError): s.prepare_attempt(1, original)
        desktop.assert_not_called(); launch.assert_not_called()

    def test_shared_ledger_rejects_duplicate_unknown_or_second_recovery(self):
        common = dict(schema=s.LEDGER_SCHEMA, case_id='R1', preflight_sha256='a')
        reserved = dict(common, event='reserved', attempt_index=1, recovery_kind='initial_case')
        for rows in ([reserved, reserved], [dict(reserved, attempt_index=2)],
                     [reserved, dict(common, event='completed', attempt_index=1)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError): s.ledger_state(rows)
        s.append_ledger({k:v for k,v in reserved.items() if k != 'schema'})
        write(s.attempt_path(1)/'preflight.json', {})
        with self.assertRaises(ValueError): s.admit_case(2, self.f.frozen(2))
        rows = []
        for i in (1, 2, 3):
            rows.extend([dict(common, attempt_index=i, event=e,
                recovery_kind='initial_case' if i == 1 else 'constructor_same_configuration')
                for e in ('reserved','process_created','completed')])
        with self.assertRaises(ValueError): s.ledger_state(rows)

    def test_constructor_recovery_requires_real_constructor_same_case_and_bytes(self):
        one = self.f.frozen()
        outer = dict(all_owned_processes_exited=True, app_ready_event=None, target_attempts=None,
            total_physics=None, stage_names=['process_started','app_constructor_begin'])
        self.f.ledger_complete(1, one, outer)
        two = self.f.frozen(2, kind='constructor_same_configuration')
        s.admit_case(2, two)
        for change in ({'case_id':'D1'}, {'comparison': dict(s.COMPARISON, parameter_abs=1.)},
                       {'direct_input_sha256': {}}, {'recovery_reason': {'kind':'initial_case','previous_attempt':1}}):
            with self.subTest(change=change), self.assertRaises(ValueError): s.admit_case(2, dict(two, **change))
        self.assertFalse((s.attempt_path(2)).exists())

    def test_stop_classification_distinguishes_physics_from_reviewable_typeerror(self):
        clean = dict(status='FAILED', classification='UNCLASSIFIED_EXCEPTION', native_errors=[],
            failures=[dict(type='TypeError')], runtime=dict(target_attempts=0,
                physics=dict(started=0, completed=0)))
        self.assertIs(s.candidate_stop_required(clean), False)
        for change in ({'classification':'OBSERVATION_CONTRACT_NOT_ESTABLISHED'},
                       {'classification':'REFERENCE_CONFIGURATION_NOT_ESTABLISHED'},
                       {'classification':'COOKING_FAILURE'},
                       {'runtime':dict(target_attempts=1, physics=dict(started=0,completed=0))},
                       {'runtime':dict(target_attempts=0, physics=dict(started=1,completed=0))}):
            with self.subTest(change=change): self.assertIs(s.candidate_stop_required(dict(clean, **change)), True)
        self.assertIsNone(s.candidate_stop_required(dict(clean, failures=[dict(type='RuntimeError')])))
        self.assertIsNone(s.candidate_stop_required({}))

    def test_actual_wrapper_journal_reconciles_without_postclose_python_marker(self):
        attempt = s.attempt_path(1)
        entry, outer = reference_records(attempt)
        write(attempt/'preflight.json', self.f.frozen())
        result = s.reconcile_attempt(1)
        self.assertTrue(result['qualified'], result)
        self.assertEqual(result['protocol_records']['actual_reads'], 9)
        self.assertEqual(result['app_close_returned'], 'NOT_OBSERVED')
        self.assertEqual(result['post_close_clock_evidence'], 'UNKNOWN')
        self.assertEqual(entry['runtime']['physics']['drain_completed'], 1)

    def test_d1_gate_uses_saved_r1_and_exact_semantic_reference(self):
        entry, outer = reference_records(s.attempt_path(1))
        self.f.ledger_complete(1, self.f.frozen(), outer)
        admitted = s.reconcile_attempt(1)
        two = self.f.frozen(2, 'D1')
        two.update(r1_attempt=1, r1_reference=admitted['r1_reference'])
        s.admit_case(2, two)
        for change in ({'r1_reference': {}}, {'r1_attempt': True}, {'case_id':'R1'},
                       {'direct_input_sha256': {}}, {'comparison': dict(s.COMPARISON, parameter_abs=9.)}):
            with self.subTest(change=change), self.assertRaises(ValueError): s.admit_case(2, dict(two, **change))
        self.assertEqual(entry['sealed_probe']['holds'], 2)

    def test_response_evidence_does_not_hide_drain_force_or_late_records(self):
        entry, outer = reference_records(s.attempt_path(1))
        for mutate in ('drain', 'pending', 'missing_stop', 'native_error', 'source_changed',
                       'stage_updates', 'play_updates', 'stage_time', 'play_time'):
            e, o = copy.deepcopy(entry), copy.deepcopy(outer)
            if mutate == 'drain': e['runtime']['physics']['drain_completed'] = 5
            if mutate == 'pending': e['runtime']['physics']['pending'] = 1
            if mutate == 'missing_stop': e['simulation_stopped_event_observed'] = False
            if mutate == 'native_error': e['native_errors'] = [{'physics_relevant':True}]
            if mutate == 'source_changed': o['frozen_inputs_unchanged'] = False
            if mutate == 'stage_updates': e['stage_outer_updates'] = 121
            if mutate == 'play_updates': e['playing_outer_updates'] = 61
            if mutate == 'stage_time': e['stage_elapsed_s'] = 120.0001
            if mutate == 'play_time': e['playing_elapsed_s'] = 30.0001
            with self.subTest(mutate=mutate): self.assertFalse(all(s.completion_checks(e,o,s.attempt_path(1))['checks'].values()))
        rows = s._jsonl(s.attempt_path(1)/'probe_trace.jsonl')
        rows.append(dict(rows[-1], event='physics_pre', journal_sequence=len(rows)+1))
        (s.attempt_path(1)/'probe_trace.jsonl').write_text('\n'.join(json.dumps(x) for x in rows), encoding='utf-8')
        self.assertFalse(s.protocol_record_checks(entry,s.attempt_path(1))['complete'])

    def test_real_force_journal_prevents_natural_qualification(self):
        entry, outer = reference_records(s.attempt_path(1))
        write(s.attempt_path(1)/'preflight.json', self.f.frozen())
        base = dict(schema='cr12_gc_force_v1', request_id='cpu-force', actor='root',
            api='TerminateProcess', reason='CPU_SYNTHETIC', pid=22, creation_filetime=102,
            ownership='verified_same_attempt_job', exit_code_requested=124)
        rows = [dict(base,event='request'), dict(base,event='return',returned=True,actual_exit_code=124)]
        (s.attempt_path(1)/'force_events.jsonl').write_text('\n'.join(json.dumps(x) for x in rows), encoding='utf-8')
        self.assertFalse(s.reconcile_attempt(1)['qualified'])

    def test_original_deadlines_and_no_new_process_platform_or_cr12_imports(self):
        b = s.StageBudget(0.); b.observe('app_constructor_begin', 1.); b.observe('app_ready', 182.)
        self.assertTrue(b.evidence(183.)['constructor_limit_exceeded'])
        b = s.StageBudget(0.); b.observe('work_failed', 30.); b.observe('closing_begin', 31.)
        self.assertEqual(b.stop_reason(85.), 'closing'); self.assertEqual(b.hard_deadline(), 90.)
        tree = ast.parse((ROOT/s.SELF).read_text(encoding='utf-8-sig'))
        classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        self.assertEqual(classes, [])
        imports = [n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        self.assertFalse(any(v.startswith(('isaaclab', 'omni', 'torch', 'pxr', '_cr12_lifecycle')) for v in imports))
        self.assertIs(s.StageBudget.__module__, sys.modules['supervise_cr12_carrier_gc_target_capability'].__name__)


if __name__ == '__main__': unittest.main()

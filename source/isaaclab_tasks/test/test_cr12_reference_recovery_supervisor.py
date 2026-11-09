"""Only new recovery admission/budget logic; no App, CUDA or old test-suite run."""
from __future__ import annotations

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
from test_cr12_carrier_poisson_supervisor import AdmissionFixture, reference_records, write
from test_cr12_carrier_reference_runtime import Fixture


class RecoverySupervisorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.f = AdmissionFixture(temporary.name)
        values = ((s, 'ROOT', self.f.root), (s, 'OUTPUT', self.f.output),
            (s, 'RECOVERY_MODE', True), (s, 'LEDGER_SCHEMA', s.RECOVERY_LEDGER_SCHEMA),
            (s, 'CANDIDATE', 'source_poisson_recovery_milestone_v1'),
            (s, 'LIMITS', dict(s.LIMITS, apps=6, cumulative_tree_s=3600)),
            (s.owned, 'SOURCE_CONFIG', self.f.source))
        for owner, name, value in values:
            p = patch.object(owner, name, value); p.start(); self.addCleanup(p.stop)

    def evidence(self):
        return [dict(path='cpu.json', sha256=s.owned.sha(self.f.root/'cpu.json'),
                     review='CPU-only explicit fixture evidence; not native evidence')]

    def frozen(self, index=1, role='R1', kind='initial_case'):
        frozen = self.f.frozen(index, 'D1' if role == 'D1' else 'R1', kind)
        frozen.update(run_role=role, execution_conditions=dict(loader='complete_source',
            graphics='D3D12', pipeline='original_GPU', early_native_log=True,
            cuda_launch_blocking=False), diagnostic_environment={})
        frozen['recovery_reason'].update(purpose='Establish original full reference',
            previous_evidence=self.evidence(), change='Early initialization observation',
            falsifier='Failure before tensor start disproves valid target qualification',
            semantic_impact='Original scene, callback, target and tolerances preserved')
        if role == 'DIAG':
            frozen['diagnostic_contract'] = dict(endpoint='source_create', play=False,
                                               physics_cap=0, target_calls=0)
        return frozen

    def complete(self, index, frozen, outer=None):
        outer = dict(dict(all_owned_processes_exited=True, milestone_stop_required=False,
            elapsed_seconds=36., run_role=frozen['run_role']), **(outer or {}))
        attempt = s.attempt_path(index)
        write(attempt/'preflight.json', frozen)
        write(attempt/'supervisor_result.json', outer)
        common = dict(attempt_index=index, case_id=frozen['case_id'], run_role=frozen['run_role'],
                      preflight_sha256=s.owned.sha(attempt/'preflight.json'))
        s.append_ledger(dict(common, event='reserved', recovery_kind=frozen['recovery_reason']['kind']))
        s.append_ledger(dict(common, event='process_created', pid=123, app_budget_consumed=1))
        s.append_ledger(dict(common, event='completed', elapsed_seconds=outer['elapsed_seconds'],
            supervisor_sha256=s.owned.sha(attempt/'supervisor_result.json')))

    def qualified_r1(self):
        entry, outer = reference_records(s.attempt_path(1))
        entry['run_role'] = outer['run_role'] = 'R1'
        write(s.attempt_path(1)/'result.json', entry)
        self.complete(1, self.frozen(), outer)
        reference = s.reconcile_attempt(1)
        self.assertTrue(reference['qualified'], reference)
        return reference

    def test_native_startup_failure_stops_attempt_but_not_recovery(self):
        startup = dict(classification='REFERENCE_CONFIGURATION_NOT_ESTABLISHED',
            native_errors=[dict(physics_relevant=True, message='PhysX GPU error 700')],
            runtime=dict(target_attempts=0, simulation_view_creations=0,
                physics=dict(started=1, completed=1), first_failure=dict(
                    category='REFERENCE_CONFIGURATION_NOT_ESTABLISHED')))
        outer = dict(all_owned_processes_exited=True)
        actual = s.recovery_outcome(startup, outer, run_role='R1')
        self.assertEqual(actual['attempt_state'], 'ATTEMPT_STOP')
        self.assertEqual(actual['milestone_state'], 'RECOVERY_PENDING')
        self.assertFalse(actual['milestone_stop_required'])
        self.assertFalse(actual['valid_experiment_established'])
        open_tree = s.recovery_outcome(startup, {}, run_role='R1')
        self.assertTrue(open_tree['milestone_stop_required'])
        self.assertEqual(open_tree['milestone_reason'], 'owned_tree_not_known_closed')

    def test_valid_target_failure_and_explicit_backend_unsupported_are_not_startup(self):
        fixture = Fixture(); fixture.no_response = True
        fixture.physics(); fixture.physics()
        entry = dict(reference_configuration=dict(admission_problems=[]),
            native_view=dict(backend_ordinal=-1, count=1, valid=True),
            runtime=fixture.runtime.summary())
        self.assertFalse(entry['runtime']['phase_contract_observed'])
        self.assertEqual(entry['runtime']['observed_phase'], 'BETWEEN_PRE_AND_POST')
        outer = dict(all_owned_processes_exited=True)
        for kind in ('REFERENCE_RESPONSE_NOT_OBSERVED', 'BACKEND_UNSUPPORTED'):
            sample = copy.deepcopy(entry); sample['runtime']['first_failure']['category'] = kind
            with self.subTest(kind=kind):
                verdict = s.recovery_outcome(sample, outer, run_role='R1')
                self.assertEqual(verdict['milestone_state'], 'VALID_CASE_FAILURE')
                self.assertTrue(verdict['milestone_stop_required'])
        startup = {'classification':'BACKEND_UNSUPPORTED'}
        self.assertTrue(s.recovery_outcome(startup, outer, run_role='R1')['milestone_stop_required'])
        native = copy.deepcopy(entry)
        native['runtime']['first_failure'] = dict(category='REFERENCE_CONFIGURATION_NOT_ESTABLISHED',
            where='native_logger', message='GPU Rigid Body View kinematic target setting not implemented.')
        self.assertTrue(s.recovery_outcome(native, outer, run_role='R1')['milestone_stop_required'])
        native['runtime']['target_attempts'] = 0
        self.assertFalse(s.recovery_outcome(native, outer, run_role='R1')['milestone_stop_required'])
        native['runtime']['first_failure']['message'] = 'Extension display mode not supported'
        native['runtime']['target_attempts'] = 1
        self.assertFalse(s.recovery_outcome(native, outer, run_role='R1')['milestone_stop_required'])
        r1 = s.recovery_outcome({}, outer, run_role='R1', qualified=True)
        d1 = s.recovery_outcome({}, outer, run_role='D1', qualified=True)
        self.assertFalse(r1['milestone_stop_required'])
        self.assertTrue(d1['milestone_stop_required'])

    def test_all_roles_share_six_app_ledger_and_cumulative_deadline(self):
        roles = ('DIAG', 'R1', 'D1', 'R1', 'D1', 'DIAG')
        for index, role in enumerate(roles, 1):
            self.complete(index, self.frozen(index, role))
        self.assertEqual(len(s.read_ledger()), 6)
        self.assertEqual(s.cumulative_tree_seconds(s.read_ledger()), 216.)
        for index in (0, 7, True, 1.0):
            with self.subTest(index=index), self.assertRaises(ValueError): s.attempt_path(index)
        budget = s.RecoveryStageBudget(100., 70.)
        budget.observe('app_constructor_begin', 101.)
        self.assertEqual(budget.hard_deadline(), 170.)
        self.assertIsNone(budget.stop_reason(159.99))
        self.assertEqual(budget.stop_reason(160.), 'milestone_cumulative')
        self.assertTrue(budget.evidence(170.1)['hard_deadline_exceeded'])
        with self.assertRaises(ValueError): s.RecoveryStageBudget(100., 0.)
        bad = copy.deepcopy(s.read_ledger()); bad[1]['elapsed_seconds'] = float('nan')
        with self.assertRaises(ValueError): s.cumulative_tree_seconds(bad)

    def test_prepare_is_cpu_only_and_diag_contract_cannot_submit_targets(self):
        frozen = self.frozen(role='DIAG', kind='diagnostic')
        original = self.f.source.read_bytes()
        with patch.object(s.subprocess, 'Popen') as launch:
            s.prepare_attempt(1, frozen)
        launch.assert_not_called()
        command = s.build_command(s.attempt_path(1), s.check_frozen(1))
        self.assertIn('--recovery-milestone', command)
        self.assertEqual(command[command.index('--run-role')+1], 'DIAG')
        self.assertEqual(self.f.source.read_bytes(), original)
        for invalid in ({'target_calls':1}, {'play':True}, {'physics_cap':1}, {'endpoint':'constructor'}):
            bad = copy.deepcopy(frozen); bad['diagnostic_contract'].update(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                s.validate_recovery_contract(bad, 1)
        formal = self.frozen(); formal['diagnostic_contract'] = frozen['diagnostic_contract']
        with self.assertRaises(ValueError): s.validate_recovery_contract(formal, 1)

    def test_unchanged_retry_is_explicit_once_and_no_cosmetic_new_purpose(self):
        one = self.frozen(); self.complete(1, one)
        two = self.frozen(2, kind='same_condition_retry')
        s.admit_case(2, two)
        for kind in ('startup_repair', 'engineering_repair', 'diagnostic'):
            sample = copy.deepcopy(two); sample['recovery_reason']['kind'] = kind
            with self.subTest(kind=kind), self.assertRaises(ValueError): s.admit_case(2, sample)
        self.complete(2, two)
        with self.assertRaises(ValueError): s.admit_case(3, self.frozen(3, kind='same_condition_retry'))

    def test_direct_startup_repair_can_follow_native_failure_but_not_change_physics(self):
        one = self.frozen(); self.complete(1, one)
        two = self.frozen(2, kind='startup_repair')
        p = self.f.root/s.ENTRY; p.write_text('# direct source-backed loader repair', encoding='utf-8')
        two['direct_input_sha256'][s.ENTRY] = s.owned.sha(p)
        two['execution_conditions']['loader'] = 'complete_source_with_required_extension_order'
        s._validate_common(two, 2); s.admit_case(2, two)
        for key in ('installed_source_sha256', 'asset_sha256', 'profile', 'limits', 'comparison'):
            bad = copy.deepcopy(two); bad[key] = {'changed':True}
            with self.subTest(key=key), self.assertRaises(ValueError): s.admit_case(2, bad)
        for key in ('purpose', 'change', 'falsifier', 'semantic_impact', 'previous_evidence'):
            bad = copy.deepcopy(two); del bad['recovery_reason'][key]
            with self.subTest(key=key), self.assertRaises(ValueError): s.admit_case(2, bad)

    def test_d1_requires_complete_formal_r1_and_matching_common_conditions(self):
        reference = self.qualified_r1()
        two = self.frozen(2, 'D1', 'conditional_d1')
        two.update(r1_attempt=1, r1_reference=reference['r1_reference'])
        s.admit_case(2, two)
        for change in ({'r1_attempt':True}, {'r1_reference':{}},
                       {'execution_conditions':dict(two['execution_conditions'], early_native_log=False)}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                s.admit_case(2, dict(two, **change))
        old_entry = (s.attempt_path(1)/'result.json').read_bytes()
        sample = copy.deepcopy(two); sample['direct_input_sha256'][s.ENTRY] = 'different'
        with self.assertRaises(ValueError): s.admit_case(2, sample)
        self.assertEqual((s.attempt_path(1)/'result.json').read_bytes(), old_entry)

    def test_diag_cannot_qualify_d1_even_with_synthetic_complete_protocol(self):
        entry, outer = reference_records(s.attempt_path(1))
        entry['run_role'] = outer['run_role'] = 'DIAG'
        write(s.attempt_path(1)/'result.json', entry)
        self.complete(1, self.frozen(role='DIAG'), outer)
        actual = s.reconcile_attempt(1)
        self.assertFalse(actual['qualified'])
        self.assertFalse(actual['checks']['formal_role'])
        two = self.frozen(2, 'D1', 'conditional_d1'); two.update(r1_attempt=1, r1_reference={})
        with self.assertRaises(ValueError): s.admit_case(2, two)

    def test_narrow_reporting_compatibility_keeps_semantics_frozen(self):
        reference = self.qualified_r1()
        previous = s.owned.read_json(s.attempt_path(1)/'preflight.json')
        two = self.frozen(2, 'D1', 'conditional_d1')
        two.update(r1_attempt=1, r1_reference=reference['r1_reference'])
        path = s.ENTRY; before = two['direct_input_sha256'][path]
        (self.f.root/path).write_text('# reporting field only; CPU synthetic review', encoding='utf-8')
        after = two['direct_input_sha256'][path] = s.owned.sha(self.f.root/path)
        two['reference_input_compatibility'] = dict(classification='reporting_only', changed_paths=[path],
            reference_sha256={path:before}, current_sha256={path:after},
            review='Only reporting, not physical startup or observation', evidence=self.evidence())
        s._validate_common(two, 2); s.admit_case(2, two)
        for key in ('classification', 'changed_paths', 'reference_sha256', 'current_sha256', 'review', 'evidence'):
            bad = copy.deepcopy(two); del bad['reference_input_compatibility'][key]
            with self.subTest(key=key), self.assertRaises(ValueError): s._match_reference_inputs(previous, bad)
        two['execution_conditions']['early_native_log'] = False
        with self.assertRaises(ValueError): s._match_reference_inputs(previous, two)

    def test_completed_milestone_or_valid_failure_cannot_gain_retry_by_new_reason(self):
        one = self.frozen()
        self.complete(1, one, {'milestone_stop_required':True})
        two = self.frozen(2, kind='startup_repair')
        two['execution_conditions']['loader'] = 'different'
        with self.assertRaises(ValueError): s.admit_case(2, two)

    def test_diagnostic_cuda_environment_is_explicit_isolated_and_not_formal(self):
        inherited = {'CUDA_LAUNCH_BLOCKING': '1', 'UNAFFECTED': 'preserved'}
        for role in ('R1', 'D1', 'DIAG'):
            frozen = self.frozen(role=role)
            with self.subTest(formal_or_default_role=role):
                env, overrides, removed = s.build_child_environment(frozen, inherited)
                self.assertNotIn('CUDA_LAUNCH_BLOCKING', env)
                self.assertNotIn('CUDA_LAUNCH_BLOCKING', overrides)
                self.assertEqual(removed, ['CUDA_LAUNCH_BLOCKING'])
                self.assertEqual(env['UNAFFECTED'], 'preserved')
                self.assertEqual(inherited['CUDA_LAUNCH_BLOCKING'], '1')
        diagnostic = self.frozen(role='DIAG')
        diagnostic['diagnostic_environment'] = {'CUDA_LAUNCH_BLOCKING':'1'}
        diagnostic['execution_conditions']['cuda_launch_blocking'] = True
        s.validate_recovery_contract(diagnostic, 1)
        env, overrides, removed = s.build_child_environment(diagnostic, inherited)
        self.assertEqual(env['CUDA_LAUNCH_BLOCKING'], '1')
        self.assertEqual(overrides['CUDA_LAUNCH_BLOCKING'], '1')
        self.assertEqual(removed, [])
        for change in ({'diagnostic_environment': {'CUDA_LAUNCH_BLOCKING':1}},
                       {'diagnostic_environment': {'CUDA_LAUNCH_BLOCKING':'0'}},
                       {'diagnostic_environment': {'CUDA_VISIBLE_DEVICES':'0'}},
                       {'diagnostic_environment': None}, {'run_role':'R1'}, {'run_role':'D1'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                s.build_child_environment(dict(diagnostic, **change), inherited)
        for value in (False, 1, 'true', None):
            bad = copy.deepcopy(diagnostic); bad['execution_conditions']['cuda_launch_blocking'] = value
            with self.subTest(condition=value), self.assertRaises(ValueError):
                s.build_child_environment(bad, inherited)
        changed_environment = copy.deepcopy(diagnostic); changed_environment['diagnostic_environment'] = {}
        self.assertFalse(s.same_execution(diagnostic, changed_environment))
        with patch.object(s, 'RECOVERY_MODE', False):
            env, overrides, removed = s.build_child_environment({}, inherited)
            self.assertEqual(env['CUDA_LAUNCH_BLOCKING'], '1')
            self.assertEqual(overrides, s.owned.OVERRIDES)
            self.assertEqual(removed, [])

    def test_deferred_viewport_token_is_frozen_and_recovery_only(self):
        frozen = self.frozen()
        command = s.build_command(s.attempt_path(1), frozen)
        self.assertNotIn(s.DEFERRED_VIEWPORT_TOKEN, ' '.join(command))
        frozen['execution_conditions']['viewport_startup'] = s.DEFERRED_VIEWPORT
        s.validate_recovery_contract(frozen, 1)
        command = s.build_command(s.attempt_path(1), frozen)
        self.assertEqual(' '.join(command).count(s.DEFERRED_VIEWPORT_TOKEN), 1)
        self.assertEqual(frozen['startup_recovery'], s.recovery_manifest())
        self.assertEqual(frozen['profile'], s.protocol_manifest())
        for invalid in ('arbitrary_viewport', False, True, 1, ''):
            bad = copy.deepcopy(frozen); bad['execution_conditions']['viewport_startup'] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                s.validate_recovery_contract(bad, 1)
        with patch.object(s, 'RECOVERY_MODE', False):
            command = s.build_command(s.attempt_path(1), frozen)
            self.assertNotIn(s.DEFERRED_VIEWPORT_TOKEN, ' '.join(command))
        reference = self.frozen()
        with self.assertRaises(ValueError): s._match_reference_inputs(reference, frozen)

    def test_readonly_installed_audit_additions_preserve_prior_bytes_and_d1_strictness(self):
        before = self.frozen()
        added_path = self.f.root/'additional_viewport_source.py'
        added_path.write_text('# installed viewport startup source fixture', encoding='utf-8')
        additions = {str(added_path): s.owned.sha(added_path)}
        after = copy.deepcopy(before)
        after['installed_source_sha256'].update(additions)
        after['source_audit'] = dict(installed_additions=additions,
            review='Readonly installed dependency expansion, no installed edits', evidence=self.evidence())
        original = self.f.installed.read_bytes()
        s.validate_installed_audit_expansion(before, after)
        self.assertEqual(self.f.installed.read_bytes(), original)
        for kind in ('remove_prior', 'change_prior', 'missing_audit', 'wrong_addition', 'missing_review', 'bad_evidence'):
            bad = copy.deepcopy(after)
            if kind == 'remove_prior': del bad['installed_source_sha256'][str(self.f.installed)]
            elif kind == 'change_prior': bad['installed_source_sha256'][str(self.f.installed)] = 'changed'
            elif kind == 'missing_audit': del bad['source_audit']
            elif kind == 'wrong_addition': bad['source_audit']['installed_additions'] = {}
            elif kind == 'missing_review': del bad['source_audit']['review']
            else: bad['source_audit']['evidence'][0]['sha256'] = 'wrong'
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                s.validate_installed_audit_expansion(before, bad)
        with self.assertRaises(ValueError): s._match_reference_inputs(before, after)
        added_path.write_text('# drift after frozen audit', encoding='utf-8')
        with self.assertRaises(ValueError): s.validate_installed_audit_expansion(before, after)

    def test_audit_metadata_alone_does_not_create_a_new_runtime_retry_condition(self):
        one = self.frozen(); self.complete(1, one)
        two = self.frozen(2, kind='startup_repair')
        path = self.f.root/'additional_audit_source.py'; path.write_text('# readonly', encoding='utf-8')
        additions = {str(path): s.owned.sha(path)}
        two['installed_source_sha256'].update(additions)
        two['source_audit'] = dict(installed_additions=additions, review='Readonly audit', evidence=self.evidence())
        with self.assertRaises(ValueError): s.admit_case(2, two)
        two['recovery_reason']['kind'] = 'same_condition_retry'
        s.admit_case(2, two)
        self.complete(2, two)
        three = copy.deepcopy(two)
        three['attempt_index'] = 3; three['recovery_reason']['previous_attempt'] = 2
        path = self.f.root/'another_audit_source.py'; path.write_text('# readonly too', encoding='utf-8')
        additions = {str(path): s.owned.sha(path)}
        three['installed_source_sha256'].update(additions)
        three['source_audit']['installed_additions'] = additions
        with self.assertRaises(ValueError): s.admit_case(3, three)


if __name__ == '__main__':
    unittest.main(verbosity=2)

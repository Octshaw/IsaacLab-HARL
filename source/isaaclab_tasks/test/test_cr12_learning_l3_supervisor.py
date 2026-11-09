"""L3 offline predicate tests with explicitly synthetic JSON, never a learner run."""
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
import supervise_cr12_learning_update as S
import _cr12_policy_startup_recovery as R

D = 'a'*64
E = 'b'*64


def frozen(index=1):
    names = [S.ENTRY, S.SELF_PATH.relative_to(ROOT).as_posix(), S.RECOVERY_PATH.relative_to(ROOT).as_posix(),
        S.OLD_PATH.relative_to(ROOT).as_posix(), S.policy.HELPER_PATH.relative_to(ROOT).as_posix(),
        S.policy.PREPARE_PATH.relative_to(ROOT).as_posix(), 'scripts/environments/_cr12_learning_l3_profile.py',
        'scripts/environments/_cr12_learning_l3_path_preflight.py',
        'scripts/environments/_cr12_event_learning_update_backend.py',
        'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_event_training_adapter.py']
    return dict(task=S.TASK, attempt_index=index, cpu_checks_passed=True,
        path_preflight=dict(profile=S.profile.PROFILE_NAME, passed=True, episode_count=8,
            status='NOMINAL_LEARNING_L3_PATH_PREFLIGHT_PASS', physics_runtime_performed=False, policy_sampling_performed=False),
        profile=S.profile.profile_manifest(), startup_recovery=R.recovery_manifest(), repository_head='a'*40,
        dirty_state_classification='CPU synthetic predicate input; never launch',
        installed_model_source_sha256={str(ROOT/S.ENTRY): S.sha(ROOT/S.ENTRY)},
        direct_input_sha256={name: S.sha(ROOT/name) for name in names},
        retry_reason=dict(kind='initial_collection' if index == 1 else 'local_engineering_fix',
            summary=f'CPU fixture only {index}; never executable', previous_attempt=index-1,
            evidence_sha256={S.ENTRY: S.sha(ROOT/S.ENTRY)}, cpu_checks_passed=True, changed_input_paths=[S.ENTRY]))


def natural_result():
    return dict(conda_exit_code=0, target_exit_code=0, all_owned_processes_exited=True,
        remaining_owned_pids=[], console_drain_complete=True, timed_out=False,
        termination_requested=False, supervisor_errors=[], process_exit_pass=True,
        stage_names=['process_started', 'app_constructor_begin', 'app_ready', 'app_close_begin'])


def zero_update():
    return dict(status='FAIL', mutation_started=False, mutation_completed=False,
                real_permit_count=0, transaction_count=0, partial_update=False)


def synthetic_update_fixture():
    """Handwritten schema examples test predicates; they are not canonical evidence."""
    T = 40
    collection = dict(collection_stats=dict(effective_length=T, completed_episodes=8,
        actual_i3_calls=T, stages=dict(policy_rows=48, forced_rows=32, no_claim_policy_rows=16),
        target_terminal_keys=[[0, ep, 5] for ep in range(8)]),
        models={'synthetic': True}, terminal_history=[], seal={'slots': []},
        guard=dict(actual_actor_forward_calls=[24, 24], actual_critic_forward_calls=T))
    trace = [dict(event='l3_collection_started'), dict(event='learning_initialized',
        initial_identity=dict(episode_generations=[0], transition_generations=[0]), models=collection['models'])]
    claims, deliveries, requests, pending = [], [], [], {}
    for slot in range(T):
        ep, turn = divmod(slot, 5)
        first, second = turn in (1, 2), turn in (3, 4)
        raw = [0, 2] if first else [1, 3] if second else [4, 4]
        dvm = turn in (0, 1, 3)
        done = turn == 4
        identity = dict(episode_generations=[ep], transition_generations=[turn])
        ownership = [-1]*4
        if not dvm:
            for robot, task in enumerate(raw): ownership[task] = robot
        mask = [[task//2 == robot and (turn < 3 or task % 2 == 1) for task in range(4)]+[True]
                for robot in (0, 1)]
        start = dict(event='proposal_before_physics', slot=slot, identity=identity,
            publication=dict(episode_generation=[ep], transition_generation=[turn], store_version=slot+1, ownership=[ownership]),
            raw_action=[[[r] for r in raw]], behavior_logprob=[[[ -.5 if dvm else 0.] for _ in raw]],
            dvm=[[[dvm] for _ in raw]], available_actions=[mask], proposal_present=[[[dvm] for _ in raw]],
            row_kind=[[0 if dvm else 1]*2],
            policy_row_inputs=[dict(robot_id=i, observation=[0.]*145) for i in (0, 1)] if dvm else [])
        owners = [[task, robot] for robot, task in enumerate(raw)] if not dvm else []
        facts = dict(episode_generation=[ep], transition_generation=[turn+1], facts_consume_token=[100+slot],
            authority_receipt_id=[200+slot], completed_tasks=[[False]*4], completion_signals=[[[False]*4 for _ in (0, 1)]],
            released_tasks=[[False]*4], new_failed_pairs=[[[False]*4 for _ in (0, 1)]])
        if dvm and turn != 0:
            for robot, task in enumerate(raw):
                claim = dict(robot_id=robot, task_id=task, episode_generation=ep, source_store_version=slot+1,
                    committed_store_version=slot+2, global_start_step=slot*12, claim_token=len(claims)+1,
                    goal_id=f'synthetic_g_{slot}_{robot}', capture_id=f'synthetic_c_{slot}_{robot}', attempt_id='NO_RUNTIME')
                claims.append(claim)
                pending[ep, task] = claim
        for task, robot in owners:
            facts['completed_tasks'][0][task] = facts['completion_signals'][0][robot][task] = True
            receipt = dict(pending.pop((ep, task)), facts_consume_token=100+slot,
                authority_receipt_id=200+slot, transition_generation=turn+1, outcome='completed', acquired=True)
            deliveries.append(receipt)
            requests.append(dict(receipt, authority_receipt=receipt, retired_after_receipt=True))
        history = [dict(episode_generation=ep, facts_consume_token=100+slot, authority_receipt_id=200+slot,
                       sidecar_terminal_audit_projection=[0.]*143)] if done else []
        reward = dict(transition_key=[0, ep, turn+1], facts_consume_token=100+slot, authority_receipt_id=200+slot,
            physics_step_before=slot*12, physics_step_after=(slot+1)*12, delta_seconds=.1, owners=owners,
            delta_completion=len(owners), team=[[[len(owners)-.0004]]*2])
        end = dict(event='canonical_slot_committed', slot=slot, current=identity,
            next=dict(episode_generations=[ep+1 if done else ep], transition_generations=[0 if done else turn+1]),
            collector_consumptions=slot+1, domain_identity='SYNTHETIC_NOT_RUNTIME', tensor_digest=D,
            raw_action=start['raw_action'], behavior_logprob=start['behavior_logprob'], dvm=start['dvm'],
            active=[[[1.]], [[1.]]], effective=[[-1, -1] if turn == 0 else raw], critic_value=[[.1]],
            reward=reward, execution_after=dict(last_authority_result=facts), terminal_history=history, done=[[done, done]])
        collection['seal']['slots'].append(dict(slot=slot, tensor_digest=D, reward_transition_key=reward['transition_key']))
        collection['terminal_history'].extend(history)
        trace.extend((start, end))
    trace.append(dict(event='exact_prefix_sealed_readonly_preflight', result=copy.deepcopy(collection)))
    names = ('k8_complete', 'actor_and_critic_slots', 'original_behavior', 'active_dvm_minimum',
        'real_task_minimum', 'multiple_candidate_minimum', 'reward_completion_once', 'team_reward_equal',
        'terminal_alignment', 'contiguous_identity', 'real_counts', 'finite_reward_value')
    admission = dict(status='PASS', effective_length=T, completed_episodes=8,
        per_actor=[dict(actor_id=i, active_dvm_rows=24, task_proposals=16, multiple_task_candidates=16, no_claim=8) for i in (0, 1)],
        source_state='SEALED_TRANSFERRED', target_state_before_update='SEALED_READY', real_permit_count=1,
        real_permit_consumed=True, frozen_collection_digest=D, checks={k: True for k in names})
    audit = dict(actor_order=[0, 1], device='cuda:0', profile_name=S.profile.PROFILE_NAME,
        resolved_T=T, real_rollout_steps=T, resolved_E=1, resolved_M=2, resolved_N=4,
        critic_physical_rows=T, actor_active_and_dvm_rows=[[0, 24], [1, 24]],
        actor_expected_training_rows=[[0, 24], [1, 24]], actor_observed_training_rows=[[0, 24], [1, 24]],
        real_environment_resets=1, event_return_compute_count=1,
        proposal_effective_authority_separate=True, actor_expected_backward=[[0, 1], [1, 1]],
        actor_expected_step=[[0, 1], [1, 1]], critic_expected_backward=1, critic_expected_step=1, valuenorm_expected_update=1)
    for key in ('actor_evidence_reconciliation_digest', 'historical_actor_observation_digest',
            'historical_available_action_mask_digest', 'original_proposal_action_digest',
            'original_behavior_logprob_digest', 'dvm_digest', 'active_mask_digest',
            'effective_assignment_evidence_digest', 'selected_reason_grid_digest',
            'timeout_critic_evidence_digest', 'event_return_result_digest',
            'critic_training_slice_digest', 'final_structural_return_slot_digest', 'next_current_bundle_digest'):
        audit[key] = D
    counts = dict(successful_real_full_learner_transactions=1, s10_entries=1, actor_backward_by_actor=[1, 1],
        actor_optimizer_step_by_actor=[1, 1], critic_backward=1, critic_optimizer_step=1, live_valuenorm_update=1,
        training_mode_entries=1, rollout_mode_restorations=1, critic_rollovers=1, terminal_ledger_resets=1, actor_storage_rollovers=2)
    segments = []
    for actor in (0, 1):
        segments.append(dict(actor_id=actor, actor_order_position=actor, skipped=False,
            observed_backward_count=1, expected_backward_count=1, observed_step_count=1, expected_step_count=1,
            factor_pre_evaluation_count=1, factor_post_evaluation_count=1, factor_update_count=1,
            prior_accumulation_preserved=True, factor_before_digest=D,
            factor_transition=dict(shape=[T, 1, 1], skipped_actor=False, factor_before_digest=D, factor_after_digest=D,
                finite=True, strictly_positive=True, off_dvm_exact_one=True, recurrence_exact=True),
            step_receipts=[dict(loss_value=.2, aggregate_gradient_norm=.1, target_parameter_mutated=True,
                target_optimizer_mutated=True, foreign_components_unchanged=True, gradients_clean_after=True,
                parameter_digest_before=D, parameter_digest_after=E, optimizer_digest_before=D, optimizer_digest_after=E,
                optimizer_step_vector_before=[], optimizer_step_vector_after=[[0, 1.]])]))
    vn = dict(pre_fingerprint=D, post_fingerprint=E, state_mutated=True, finite=True,
              normalize_same_object=True, normalize_same_digest=True)
    critic = dict(observed_backward_count=1, observed_step_count=1, observed_valuenorm_count=1,
        valid_nonzero_count=1, valid_zero_effective_count=0, actor_components_unchanged=True,
        actor_optimizers_unchanged=True, gradients_clean_after=True, valuenorm_enabled=True, remainder_safe=False,
        partitions_by_epoch=[[list(range(T))]], per_epoch_backward_count=[1], per_epoch_step_count=[1], per_epoch_valuenorm_count=[1],
        step_receipts=[dict(epoch=0, minibatch=0, canonical_indices=list(range(T)),
            loss_value=.1, aggregate_gradient_norm=.2, gradient_classification='VALID_NONZERO_UPDATE',
            critic_parameter_mutated=True, critic_optimizer_mutated=True, valuenorm_mutated=True, actors_unchanged=True,
            gradients_clean_after=True, critic_parameter_digest_before=D, critic_parameter_digest_after=E,
            critic_optimizer_digest_before=D, critic_optimizer_digest_after=E,
            optimizer_step_vector_before=[], optimizer_step_vector_after=[[0, 1.]], valuenorm_receipt=vn)])
    quiet = {k: True for k in ('gradients_clean', 'actor_modes_rollout', 'critic_mode_rollout',
        'critic_cursor_reset', 'actor_cursors_reset', 'event_returns_compute_once_reset',
        'next_rollout_guards_established', 'checkpoint_boundary_eligible_by_state_machine')}
    quiet.update({k: 0 for k in ('pending_backward_permits', 'pending_optimizer_permits',
        'pending_valuenorm_permits', 'unconsumed_terminal_keys', 'incomplete_actor_receipts', 'incomplete_critic_receipts')})
    quiet['route_poisoned'] = False
    tx = dict(transaction_success=True, frozen_inputs_unchanged=True, authority_digest=D, immutable_plan_digest=D,
        rollout_complete_digest=D, actor_parameter_mutation_by_actor=[[0, True], [1, True]], critic_parameter_mutated=True,
        live_valuenorm_mutated=True, actor_sequence_receipt=dict(actor_order=[0, 1], actor_segments=segments,
            initial_factor_digest=D, final_factor_digest=D, critic_unchanged=True, critic_optimizer_unchanged=True,
            live_valuenorm_unchanged=True, gradients_clean_after=True), critic_sequence_receipt=critic,
        rollover_evidence=dict(operation_order=['critic_buffer.after_update', 'terminal_ledger.reset',
            'actor_storage[0].rollover', 'actor_storage[1].rollover'], critic_rollover_count=1,
            terminal_ledger_reset_count=1, actor_storage_rollover_count=2,
            terminal_keys_before=collection['collection_stats']['target_terminal_keys'], terminal_keys_after=[],
            final_current_slot_reused=[True, True]), quiescence_evidence=quiet,
        mode_entry_receipt=dict(actor_modes_after=[True, True], critic_mode_after=True, gradients_clean=True),
        mode_restore_receipt=dict(actor_modes_after=[False, False], critic_mode_after=False, gradients_clean=True))
    resource = dict(source_kind='cr12_runtime', phase='open', poisoned=False, active_requests=0,
        live_bindings=0, pending_receipts=0, pending_terminal_artifacts=0, cameras_off=[True, True], resources_healthy=[True, True])
    before = dict(parameter_count=1, state_count=0, param_groups=[{'lr': .0005}], states=[dict(parameter_index=0, step=0.)])
    after = dict(parameter_count=1, state_count=1, param_groups=[{'lr': .0005}],
        states=[dict(parameter_index=0, step=1., populated=True, moments={k: dict(finite=True, l2=.2)
            for k in ('exp_avg', 'exp_avg_sq')})])
    update = dict(status='PASS', mutation_started=True, mutation_completed=True, partial_update=False,
        transaction_count=1, real_permit_count=1, checkpoint_calls=0,
        source_state='SEALED_TRANSFERRED', target_state='UPDATE_CONSUMED',
        canonical=dict(classification=S.PASS, real_audit=audit, r5_transaction=tx, exact_execution_counts=counts,
            next_rollout_ready=False, checkpoint_weight_io=0, training_campaigns=0, evaluation_playback=0, public_route_activations=0),
        immutable_plan=dict(expected_actor_backward=[[0, 1], [1, 1]], expected_actor_optimizer_step=[[0, 1], [1, 1]],
            expected_critic_backward=1, expected_critic_optimizer_step=1, expected_live_valuenorm_update=1,
            resolved_config=dict(critic_epoch_count=1, critic_minibatch_count=1)),
        actual_counts=dict(backward=3, actor0_steps=1, actor1_steps=1, critic_steps=1, valuenorm_updates=1,
            event_returns=1, critic_rollover=1, checkpoint=0, finish_rollout=0, stock_returns=0),
        valuenorm=[dict(recurrence_exact=True, before={'mean': 0.}, after={'mean': .1}, expected={'mean': .1})],
        parameter_delta=[dict(component=c, finite=True, l2=.2, nonzero=1) for c in ('actor0', 'actor1', 'critic')],
        adam=dict(before=[copy.deepcopy(before) for _ in range(3)], after=[copy.deepcopy(after) for _ in range(3)]),
        progression=dict(completed_updates_before=0, completed_updates_after=1, record_completed_update_calls=1, mark_update_complete_calls=1),
        physical_counters_before={'business_transitions': T}, physical_counters_after={'business_transitions': T},
        resources_after=resource, resource_boundary_unchanged=True)
    update['runtime_guard'] = dict(transaction_complete=True, optimizer_mutation_complete=True,
        value_normalizer_mutation_complete=True, partial_update=False, active_backward=False,
        active_optimizer_step=False, active_load=False, poisoned=False)
    update['binding_execution_counts'] = {operation+suffix: 1 for operation in ('real_permit_acquire',
        'reviewed_transaction', 'progression_record_completed_update', 'guard_mark_update_complete')
        for suffix in ('_calls', '_returns')}
    update['returns_advantages'] = dict(returns=dict(count=T, finite=True), denormalized_baseline={'finite': True},
        normalized_critic_values={'finite': True}, per_actor=[dict(actor_id=i, valid_count=24,
        raw={'finite': True}, normalized={'finite': True}) for i in (0, 1)])
    update['actor_evaluations'] = [dict(actor_id=i, phase=p, logprob_statistics={'finite': True},
        behavior_ratio=dict(finite=True, minimum=.9), entropy=.5) for i in (0, 1)
        for p in ('factor_pre', 'factor_post', 'loss_current')]
    update['factor_statistics'] = [dict(actor_id=i, off_dvm_exact_one=True,
        off_dvm_prior_factor_preserved=True, **{k: dict(finite=True, minimum=.9) for k in ('ratio', 'before', 'after')})
        for i in (0, 1)]
    state = dict(collection=collection, admission=admission, update=update, strategy_quality='NOT_EVALUATED')
    trace.extend([dict(event='l3_data_admitted'), dict(event='l3_real_permit_acquired'),
        dict(event='l3_real_permit_consumed'), dict(event='reviewed_pre_mutation_plan'),
        *[dict(event='before_optimizer_step') for _ in range(3)], dict(event='before_valuenorm_update'),
        dict(event='post_update_numeric_audit'), dict(event='l3_reviewed_update_completed', summary=copy.deepcopy(state))])
    return trace, dict(learning_update=state, authority_claims=claims, authority_deliveries=deliveries,
        requests=requests, host_summary=dict(learning_counters={'business_transitions': T}), strategy_quality='NOT_EVALUATED')


class LearningL3SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name).resolve()
        self.patcher = patch.object(S, 'OUTPUT', self.output)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def prior(self, entry=None, result=None):
        folder = S.attempt_path(1)
        folder.mkdir()
        data = frozen()
        data['direct_input_sha256'][S.ENTRY] = '0'*64
        S.exclusive_json(folder/'preflight.json', data)
        S.reserve_attempt(1, data)
        S.record_process_creation(1, pid=111)
        verdict = dict(natural_result(), integration_runtime_pass=False, classification='FAIL')
        verdict.update(result or {})
        S.exclusive_json(folder/'supervisor_result.json', verdict)
        S.exclusive_json(folder/'result.json', entry or dict(failures=[dict(type='TypeError')],
            learning_update=dict(update=zero_update(), admission={'status': 'NOT_REACHED'})))

    def test_budget_only_two_created_apps_new_fix_required(self):
        self.prior()
        data = frozen(2)
        self.assertEqual(S.retry_admission(2, data)['actual_processes_created'], 1)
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
        with self.assertRaises(RuntimeError): S.retry_admission(2, data)

    def test_any_partial_unknown_permit_transaction_or_admission_fail_stops(self):
        self.prior()
        path = S.attempt_path(1)/'result.json'
        original = S.read_json(path)
        for change in (lambda x: x['learning_update']['update'].update(mutation_started=True),
                lambda x: x['learning_update']['update'].pop('mutation_started'),
                lambda x: x['learning_update']['update'].update(partial_update=True),
                lambda x: x['learning_update']['update'].update(real_permit_count=1),
                lambda x: x['learning_update']['update'].update(transaction_count=1),
                lambda x: x['learning_update']['admission'].update(status='FAIL'),
                lambda x: x.update(learning_stop_reason='EXECUTION_BUDGET_ADMISSION_ABORT'),
                lambda x: x.update(failures=[{'type': 'DriveCheckError'}]),
                lambda x: x.update(failures=[{'type': 'Cr12LearningUpdateError', 'message': 'L3_DATA_MINIMUM'}])):
            value = copy.deepcopy(original)
            change(value)
            path.write_text(json.dumps(value), encoding='utf-8')
            with self.subTest(change=change), self.assertRaises(RuntimeError): S.retry_admission(2, frozen(2))

    def test_pass_and_live_tree_refuse_repeat(self):
        self.prior(result=dict(classification=S.PASS, integration_runtime_pass=True))
        with self.assertRaises(RuntimeError): S.retry_admission(2, frozen(2))
        path = S.attempt_path(1)/'supervisor_result.json'
        value = S.read_json(path)
        value.update(classification='FAIL', integration_runtime_pass=False, remaining_owned_pids=[111], all_owned_processes_exited=False)
        path.write_text(json.dumps(value), encoding='utf-8')
        with self.assertRaises(RuntimeError): S.retry_admission(2, frozen(2))

    def test_frozen_l3_only_and_command_180_4200_configuration(self):
        data = frozen()
        S.check_frozen(data, 1)
        for key, value in (('status', 'NOMINAL_LEARNING_PATH_PREFLIGHT_PASS'), ('episode_count', 2),
                ('episode_count', True), ('physics_runtime_performed', True), ('policy_sampling_performed', True)):
            changed = copy.deepcopy(data)
            changed['path_preflight'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError): S.check_frozen(changed, 1)
        cmd = S.build_command(S.attempt_path(1), data)
        self.assertIn(S.ENTRY, cmd)
        self.assertIn('20261009', cmd)
        self.assertIn('cuda:0', cmd)
        self.assertNotIn('--headless', cmd)
        self.assertIn('--enable_cameras', cmd)
        for token in R.recovery_manifest()['kit_tokens']: self.assertEqual(cmd[-1].count(token), 1)
        source = S.SELF_PATH.read_text(encoding='utf-8')
        self.assertIn('total_limit_seconds=4200.', source)
        self.assertIn('app_limit_seconds=180.', source)
        self.assertEqual(sum(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == 'Popen' for n in ast.walk(ast.parse(source))), 1)

    def test_natural_exit_needs_target_conda_tree_console_and_no_termination(self):
        self.assertTrue(S.natural_exit_pass(natural_result()))
        for key, value in (('target_exit_code', 1), ('conda_exit_code', None), ('all_owned_processes_exited', False),
                ('remaining_owned_pids', [1]), ('console_drain_complete', False), ('timed_out', True),
                ('termination_requested', True), ('supervisor_errors', ['error']), ('stage_names', [])):
            with self.subTest(key=key): self.assertFalse(S.natural_exit_pass(dict(natural_result(), **{key: value})))

    def test_synthetic_trace_admission_and_full_receipt_predicates(self):
        trace, entry = synthetic_update_fixture()
        self.assertTrue(S.validate_learning_trace(trace, entry))
        self.assertTrue(S.training_admission_checks(entry, trace))
        checks = S.reviewed_update_checks(entry, trace)
        self.assertTrue(all(v is True for v in checks.values()), checks)
        json.dumps(entry, allow_nan=False)

    def test_raw_reward_identity_terminal_forced_and_collection_mismatch_rejected(self):
        changes = [lambda tr, en: tr[2].update(event='wrong'),
            lambda tr, en: tr[2]['raw_action'][0][0].__setitem__(0, 2),
            lambda tr, en: tr[3]['reward'].update(delta_completion=99),
            lambda tr, en: tr[7]['behavior_logprob'][0][0].__setitem__(0, -.5),
            lambda tr, en: tr[11]['terminal_history'][0].update(sidecar_terminal_audit_projection=[]),
            lambda tr, en: en['authority_deliveries'][0].update(claim_token=-1),
            lambda tr, en: en['requests'][0].update(retired_after_receipt=False)]
        for change in changes:
            trace, entry = synthetic_update_fixture()
            change(trace, entry)
            with self.subTest(change=change): self.assertFalse(S.validate_learning_trace(trace, entry))

    def test_admission_thresholds_recount_not_status(self):
        for key, value in (('active_dvm_rows', 15), ('task_proposals', 7), ('multiple_task_candidates', 3), ('no_claim', 0)):
            trace, entry = synthetic_update_fixture()
            entry['learning_update']['admission']['per_actor'][0][key] = value
            with self.subTest(key=key): self.assertFalse(S.training_admission_checks(entry, trace))

    def test_success_receipt_cannot_hide_missing_steps_nonfinite_zero_delta_or_bad_s10(self):
        changes = [lambda u: u['canonical']['exact_execution_counts'].update(critic_optimizer_step=0),
            lambda u: u['actual_counts'].update(actor0_steps=0),
            lambda u: u['canonical']['r5_transaction']['actor_sequence_receipt']['actor_segments'][0]['step_receipts'][0].update(loss_value=float('nan')),
            lambda u: u['canonical']['r5_transaction']['actor_sequence_receipt']['actor_segments'][1]['factor_transition'].update(off_dvm_exact_one=False),
            lambda u: u['canonical']['r5_transaction']['critic_sequence_receipt']['step_receipts'][0].update(gradient_classification='VALID_ZERO_EFFECTIVE_UPDATE'),
            lambda u: u['parameter_delta'][0].update(l2=0.),
            lambda u: u['adam']['after'][1]['states'][0].update(step=0.),
            lambda u: u['valuenorm'][0].update(recurrence_exact=False),
            lambda u: u['canonical']['r5_transaction']['quiescence_evidence'].update(route_poisoned=True),
            lambda u: u['progression'].update(record_completed_update_calls=2),
            lambda u: u['binding_execution_counts'].update(reviewed_transaction_returns=0),
            lambda u: u['runtime_guard'].update(partial_update=True),
            lambda u: u['returns_advantages']['returns'].update(finite=False),
            lambda u: u['physical_counters_after'].update(business_transitions=41),
            lambda u: u['resources_after'].update(active_requests=1),
            lambda u: u.update(checkpoint_calls=1),
            lambda u: u['canonical'].update(next_rollout_ready=True)]
        for change in changes:
            trace, entry = synthetic_update_fixture()
            change(entry['learning_update']['update'])
            trace[-1]['summary'] = copy.deepcopy(entry['learning_update'])
            with self.subTest(change=change):
                self.assertFalse(all(v is True for v in S.reviewed_update_checks(entry, trace).values()))

    def test_missing_result_never_passes_even_with_natural_exit(self):
        checks = S.completion_checks({}, natural_result(), self.output)
        self.assertIs(checks['natural_exit'], True)
        self.assertFalse(all(v is True for v in checks.values()))

    def test_saved_real_907_single_partition_false_flag_is_correct_without_execution(self):
        path = ROOT/'logs/scan_assignment/20261010_cr12_learning_l3/attempt_01/result.json'
        entry = S.read_json(path)
        update = entry['learning_update']['update']
        critic = update['canonical']['r5_transaction']['critic_sequence_receipt']
        self.assertEqual(update['canonical']['real_audit']['resolved_T'], 907)
        self.assertEqual(critic['partitions_by_epoch'], [[list(range(907))]])
        self.assertIs(critic['remainder_safe'], False)
        self.assertTrue(S.critic_partition_checks(critic, update['immutable_plan'], 907))

    def test_partition_flag_is_derived_and_missing_duplicate_or_wrong_plan_counts_fail(self):
        _, entry = synthetic_update_fixture()
        update = entry['learning_update']['update']
        original = update['canonical']['r5_transaction']['critic_sequence_receipt']
        for change in (lambda c: c.update(remainder_safe=True),
                lambda c: c['partitions_by_epoch'][0][0].pop(),
                lambda c: c['partitions_by_epoch'][0][0].__setitem__(0, 1),
                lambda c: c['partitions_by_epoch'][0][0].__setitem__(0, False),
                lambda c: c['partitions_by_epoch'][0].append([0]),
                lambda c: c['step_receipts'][0]['canonical_indices'].pop(),
                lambda c: c['step_receipts'][0].update(minibatch=1),
                lambda c: c.update(per_epoch_step_count=[2])):
            critic = copy.deepcopy(original)
            change(critic)
            with self.subTest(change=change):
                self.assertFalse(S.critic_partition_checks(critic, update['immutable_plan'], 40))
        wrong_plan = copy.deepcopy(update['immutable_plan'])
        wrong_plan['expected_critic_backward'] = 2
        self.assertFalse(S.critic_partition_checks(original, wrong_plan, 40))

    def test_unequal_partitions_true_flag_needs_exact_coverage_and_matching_receipts(self):
        _, entry = synthetic_update_fixture()
        update = entry['learning_update']['update']
        critic = update['canonical']['r5_transaction']['critic_sequence_receipt']
        plan = update['immutable_plan']
        plan['resolved_config']['critic_minibatch_count'] = 2
        for key in ('expected_critic_backward', 'expected_critic_optimizer_step', 'expected_live_valuenorm_update'):
            plan[key] = 2
        critic.update(remainder_safe=True, partitions_by_epoch=[[[0, 1, 2], [3, 4]]],
            per_epoch_backward_count=[2], per_epoch_step_count=[2], per_epoch_valuenorm_count=[2])
        critic['step_receipts'] = [dict(epoch=0, minibatch=i, canonical_indices=part)
                                  for i, part in enumerate(critic['partitions_by_epoch'][0])]
        self.assertTrue(S.critic_partition_checks(critic, plan, 5))
        critic['remainder_safe'] = False
        self.assertFalse(S.critic_partition_checks(critic, plan, 5))

    def test_all_completion_groups_with_synthetic_k8_and_saved_l2_json_schema(self):
        """Old JSON supplies field layout only; fake request IO is explicit here."""
        saved = ROOT/'logs/scan_assignment/20261010_cr12_learning_l2/attempt_02'
        entry = S.read_json(saved/'result.json')
        result = S.read_json(saved/'supervisor_result.json')
        trace, projection = synthetic_update_fixture()
        T = projection['learning_update']['collection']['collection_stats']['effective_length']
        old_collection = entry.pop('learning_collection')
        collection = copy.deepcopy(old_collection)
        synthetic = projection['learning_update']['collection']
        for key in ('collection_stats', 'seal', 'guard'):
            collection[key].update(copy.deepcopy(synthetic[key]))
        collection['terminal_history'] = []
        for ep, old in enumerate(synthetic['terminal_history']):
            history = dict(copy.deepcopy(old_collection['terminal_history'][0]), **old)
            history.update(env_id=0, transition_generation=5, completion_count=[2, 2])
            collection['terminal_history'].append(history)
            trace[2*(ep*5+4)+3]['terminal_history'] = [copy.deepcopy(history)]
        collection['collection_stats'].update(collector_consumptions=T, storage_imports=T,
            actor_state_slots=[T+1]*2, critic_state_slots=T+1,
            terminal_keys=synthetic['collection_stats']['target_terminal_keys'])
        collection['seal'].update(effective_length=T, completed_episodes=8)
        collection['counters'].update(admitted_resets=1, logical_rebuilds=8, business_transitions=T,
            business_physics_ticks=12*T, setup_physics_ticks=0, collector_consumptions=T, storage_imports=T)
        projection['learning_update']['collection'] = collection
        host = entry['host_summary']
        host.update(total_transitions=T, process_transition_limit=2048, request_count=32, bind_count=32,
            delivered_count=32, completed_episode_count=8, learning_counters={'business_transitions': T})
        host['rebuilds'] = [host['rebuilds'][0]] + [copy.deepcopy(host['rebuilds'][1]) for _ in range(8)]
        projection.pop('host_summary')
        entry.update(projection, classification=S.PASS, learning_profile=S.profile.profile_manifest(),
            completed_physics_steps=T*12, terminal_history=collection['terminal_history'],
            terminal_transport=dict(historical_rows=8, pending_slots_after_facade=0, ack_completed=True))
        entry['custody_after_rebuild']['count'] = 32
        for camera in entry['camera_backends_final'].values():
            camera.update(max_requests=16, request_count=16)
            for k in ('begin_calls', 'off_confirmed_count', 'retire_effective_count'): camera['lifecycle'][k] = 16
        identities = entry['device_identity_samples']
        entry['device_identity_samples'] = [copy.deepcopy(next(r for r in identities if r['robot_id'] == i))
                                           for i in (0, 1) for _ in range(17)]
        for robot in entry['instance_setup']:
            robot['physical_summary']['guard_pass_counts'] = {k: 12*T for k in S.base.GUARDS}
        trace[1]['models'] = copy.deepcopy(collection['models'])
        trace[2*T+2]['result'] = copy.deepcopy(collection)
        trace[-1]['summary'] = copy.deepcopy(entry['learning_update'])
        result['stage_names'].append('learning_update_completed')
        token = '--/app/userConfigPath='+(self.output/'private_config/user.config.json').as_posix()
        result['console_evidence']['final_kit_argv'] = [token if t.startswith('--/app/userConfigPath=') else t
            for t in result['console_evidence']['final_kit_argv']]
        result['console_evidence']['loaded_user_configs'] = [str(self.output/'private_config/user.config.json')]
        (self.output/'learning_update_trace.jsonl').write_text('\n'.join(json.dumps(r) for r in trace), encoding='utf-8')
        with patch.object(S.base, 'request_complete', return_value=True):
            checks = S.completion_checks(entry, result, self.output)
        self.assertTrue(all(v is True for v in checks.values()), checks)


if __name__ == '__main__':
    unittest.main(verbosity=2)

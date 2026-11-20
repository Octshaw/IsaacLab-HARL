"""R3-A CPU canonical-fixture history tests; no learner update or native App."""
from contextlib import ExitStack
from dataclasses import fields
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_assignment_bounded_policy_actions as r2

r1, f = r2.r1, r2.f
i4 = importlib.import_module("test_assignment_phase_b2_i4_authoritative_prereset_terminal_critic_sidecar_pure")
base = i4.BASE
history = importlib.import_module(f.PACKAGE + ".assignment_bounded_policy_history")
Reason, Kind = f.Reason, history.ActorHistoryKind


class CpuStream:
    """Existing pure facade/domain plus controlled D12-shaped physical reports.

    No PhysX runs. Rewards are explicitly labeled fixtures. Terminal sidecars
    are produced by the original canonical finalization/transport factories.
    """
    def __init__(self, M, N, name, *, mixed=False, failure=False):
        self.M, self.N, self.name = M, N, name
        self.wrapper, self.raw, _, self.domain = base._compose(envs=1, robots=M, tasks=N)
        self.wrapper.reset()
        self.problem = i4._problem(E=1, M=M, N=N)
        self.scale = f.SCHEMA.build_event_policy_scale_contract_v2(
            M=M, N=N, ordered_agent_names=self.problem["agent_names"], ordered_task_ids=tuple(range(N)),
            scene_env_spacing=12., sim_dt_seconds=1/120, control_decimation=12, episode_time_limit_seconds=42.)
        self.steps = 0
        if mixed:
            base._seed(self.domain, [[0] + [-1] * (M - 1)])
            self.problem["feasible_mask"][:, 1] = False
        self.failure_fixture = failure
        self.current = self.capture()

    def capture(self):
        physical = f.EVIDENCE.capture_event_policy_physical_problem_evidence_v2(
            assignment_problem=self.problem, episode_progress_steps=torch.tensor([self.steps]), scale_contract=self.scale)
        snapshot = f.EVIDENCE.capture_current_event_policy_evidence_snapshot_v2(
            current_publication=self.domain.current_read_port.read_current(),
            current_open_window_view=self.domain.interstep_fence_read_port.read(),
            physical_evidence=physical, scale_contract=self.scale)
        actual = r1.identity(snapshot, instance=self.name, taskset=self.name + "/tasks")
        obs = r1.project(snapshot, (10, 300), actual)
        return r2.actions.lift_bounded_policy_decision(observation=obs,
            decision=r2.i2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=snapshot))

    def step(self, models, *, raw=300, complete=False, timeout=False, real_sample=False, ledger=None):
        timeout = timeout or self.failure_fixture
        decision = self.current
        sample = r2.sample(models, decision, deterministic=True) if real_sample else r2.controlled_sample(models, decision, raw)
        receipt = r2.actions.map_bounded_policy_actions(sample=sample, observation=decision.observation)
        facade = self.wrapper._event_runtime_facade
        resolved = r2.actions.resolve_bounded_policy_proposals(receipt=receipt,
            adapter=r2.proposal.EventProposalAdapter(facade.resolved_assignment_profile),
            current_publication=self.domain.current_read_port.read_current(),
            current_open_window_view=self.domain.interstep_fence_read_port.read())

        def physical_step(command):
            self.raw.step_calls += 1
            self.raw.last_actions = command.clone()
            self.raw.validation.validate_physical_step_entry_for_active_call()
            self.raw.validation.validate_physical_finalization_for_active_call()
            admission = None if ledger is None else ledger.begin_transition(
                admitted_publication=self.domain.current_read_port.read_current(),
                physics_step_before=self.steps * 12)
            state = self.domain.current_read_port.read_current().lifecycle_state
            coverage = state.task_state == int(f.TaskState.COMPLETED)
            completion = torch.zeros(1, self.M, self.N, dtype=torch.bool)
            if complete:
                for task in range(self.N):
                    owner = int(state.ownership[0, task])
                    if owner >= 0:
                        completion[0, owner, task] = True
            self.steps += 1
            report = i4.DOMAIN._StagedPreResetPhysicalReport(
                device=torch.device("cpu"), coverage_before_transition=coverage,
                raw_new_candidate=completion, physical_truncated=torch.tensor([timeout]),
                time_limit_reached=torch.tensor([timeout]),
                pre_reset_critic_physical_snapshot=i4.SIDECAR.capture_pre_reset_critic_physical_snapshot_v2(
                    assignment_problem=self.problem, episode_progress_steps=torch.tensor([self.steps]),
                    scale_contract=self.scale))
            outcome = self.domain.environment_port.finalize_physical_transition(report)
            if ledger is not None:
                self.ledger_receipt = ledger.complete_transition(
                    admission=admission, outcome=outcome, physics_step_after=self.steps * 12)
            terminated, truncated = outcome.terminated.clone(), outcome.truncated.clone()
            if bool((terminated | truncated).any()):
                self.raw.validation.validate_reset_entry_for_active_call()
                with self.domain.environment_port.episode_rebuild(**base._reset_args(self.domain)) as rebuild:
                    rebuild.commit_physical_reset_complete()
                self.steps = 0
                self.problem["base_pos"] += 120.  # Reset state deliberately differs from pre-reset.
            return (self.raw._obs(), {a: torch.zeros(1) for a in self.raw.possible_agents},
                    {a: terminated for a in self.raw.possible_agents},
                    {a: truncated for a in self.raw.possible_agents}, {})

        with patch.object(self.raw, "step", side_effect=physical_step):
            committed = facade.step_resolved_proposals(resolution=resolved.resolution,
                action_builder=lambda env, assignment: assignment.clone())
        if self.failure_fixture:
            # Controlled terminal metadata fixture, as in the existing I5a
            # synthetic-history tests. Does NOT prove physical pair-failure wiring.
            reason = int(Reason.NO_FEASIBLE_TASKS_REMAIN)
            old = committed.terminal_historical_payload[0]
            sidecar = old.optional_sidecar
            audit = i4.SIDECAR.TerminalAuditProjectionV2._create(key=old.key, termination_reason=reason,
                critic_schema_version=sidecar.critic_schema_version,
                semantic_evidence=sidecar.terminal_audit_projection.semantic_evidence)
            replacement = i4.SIDECAR.EventTerminalCriticSidecarV2._create(
                key=old.key, reason=reason, terminated=True, truncated=False,
                published_store_version=old.published_store_version,
                source_p2_publication_identity=sidecar.source_p2_publication_identity,
                terminal_audit_projection=audit, bootstrap_critic_obs=None,
                critic_schema_version=sidecar.critic_schema_version, critic_block_layout=sidecar.critic_block_layout,
                physical_provenance=sidecar.physical_provenance)
            terminal = object.__new__(type(old))
            for item in fields(old):
                object.__setattr__(terminal, item.name, getattr(old, item.name))
            for name, value in dict(termination_reason=reason, terminated=True, truncated=False,
                                    optional_sidecar=replacement).items():
                object.__setattr__(terminal, name, value)
            copied = object.__new__(type(committed))
            for item in fields(committed):
                object.__setattr__(copied, item.name, getattr(committed, item.name))
            object.__setattr__(copied, "terminal_historical_payload", (terminal,))
            committed = copied
        effective = r2.actions.bind_bounded_effective_result(resolver_result=resolved, authoritative_result=committed)
        self.current = self.capture()
        return effective


def collector(initial, K, namespace):
    args = r2.profiles.Cr12LearningProfileV1().model_args()
    args.update(episode_length=K, n_rollout_threads=1, gamma=.999, gae_lambda=1.,
                use_gae=True, use_proper_time_limits=True)
    return history.BoundedHistoryCollector(buffer_args=args, initial=initial,
        source_namespace=namespace, behavior_policy_version="cpu-frozen-policy-v1")


def append(store, effective, next_decision, *, reward=.25, next_namespace=None):
    evidence = history.capture_bounded_reward_evidence(effective=effective,
        fixture_reward=torch.tensor([[reward]]), fixture_id="R3A-controlled-D12-reward")
    return store.append(slot=store.next_slot, effective=effective, reward=evidence,
        next_decision=next_decision, value_preds=torch.tensor([[.5]]),
        next_critic_rnn=torch.zeros(1, 1, 256), behavior_policy_version="cpu-frozen-policy-v1",
        next_source_namespace=next_namespace)


class BoundedHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from harl.common.valuenorm import ValueNorm
        cls.guard = ExitStack()
        cls.addClassCleanup(cls.guard.close)
        cls.traps = [cls.guard.enter_context(patch.object(owner, name,
            side_effect=AssertionError("forbidden R3-A operation: " + name)))
            for owner, name in ((torch.optim.Adam, "step"), (torch.Tensor, "backward"),
                                (torch.autograd, "backward"), (ValueNorm, "update"),
                                (torch, "save"), (torch, "load"))]
        old_threads = torch.get_num_threads()
        cls.addClassCleanup(torch.set_num_threads, old_threads)
        torch.set_num_threads(2)
        torch.manual_seed(12345)
        a = CpuStream(3, 50, "episode-A", mixed=True)
        cls.models = r2.models_api.build_bounded_policy_models(observation=a.current.observation,
            model_args=r2.profiles.Cr12LearningProfileV1().model_args(), device=torch.device("cpu"))
        cls.store = collector(a.current, 4, "cpu-domain-A")
        cls.initial = a.current
        first = a.step(cls.models, complete=True)
        cls.records = [append(cls.store, first, a.current)]
        timeout = a.step(cls.models, timeout=True)
        b = CpuStream(5, 100, "episode-B")
        b.problem["viewpoint_pos"] += 24.
        b.current = b.capture()
        cls.records.append(append(cls.store, timeout, b.current, next_namespace="cpu-domain-B"))
        conflict = b.step(cls.models, raw=2)
        cls.records.append(append(cls.store, conflict, b.current))
        last = b.step(cls.models)
        cls.records.append(append(cls.store, last, b.current))
        cls.a, cls.b = a, b

    @classmethod
    def tearDownClass(cls):
        assert all(trap.call_count == 0 for trap in cls.traps)
        print("R3-A forbidden-operation calls: 0; canonical CPU history slots:", cls.store.next_slot)

    def test_t01_t04_capacity_common_time_and_single_critic(self):
        store = self.store
        self.assertEqual(store.critic_buffer.share_obs.shape, (5, 1, 19741))
        self.assertEqual(store.critic_buffer.rewards.shape, (4, 1, 1))
        self.assertEqual(store.critic_buffer.rewards.sum().item(), 1.)
        self.assertEqual(len(store.actor_storages), 10)
        for storage in store.actor_storages:
            self.assertEqual(storage.obs.shape, (5, 1, 19751))
            self.assertEqual(storage.available_actions.shape, (5, 1, 301))
            self.assertEqual(storage.next_action_slot, 4)
        self.assertEqual(len({r.schema_identity for r in store.records}), 1)
        self.assertEqual([len(r.instance.robots) for r in store.records], [3, 3, 5, 5])
        self.assertEqual([len(r.instance.tasks) for r in store.records], [50, 50, 100, 100])
        self.assertEqual([r.rollout_slot for r in store.records], [0, 1, 2, 3])
        self.assertEqual(len({key for r in store.records for key in r.transition_keys}), 4)
        self.assertTrue(all(r.behavior_policy_version == "cpu-frozen-policy-v1" for r in store.records))

    def test_t05_t06_qualifications_and_no_nan_training_payload(self):
        storages = self.store.actor_storages
        self.assertEqual([int(s.sample_kinds[0, 0, 0]) for s in storages[:4]],
                         [Kind.FORCED_CONTINUE, Kind.FORCED_NOOP, Kind.ACTIVE_NO_CLAIM, Kind.INACTIVE])
        for storage in storages:
            self.assertTrue(torch.isfinite(storage.action_logprobs).all())
            absent = ~storage.sample_present
            self.assertTrue((storage.action_logprobs[absent] == 0).all())
            self.assertTrue((storage.action_ids[absent] == 0).all())
            selected = storage.selected_samples()
            self.assertEqual(len(selected["env_id"]), int(storage.sample_present.sum()))
            self.assertTrue(torch.isfinite(selected["action_logprobs"]).all())
        raw_sample = self.records[0].effective.resolver_result.receipt.sample
        self.assertTrue(torch.isnan(raw_sample.behavior_logprob[0, 0, 0]))
        self.assertEqual(raw_sample.policy_raw_capacity[0, 0, 0].item(), -1)

    def test_t07_t08_raw_conflict_and_historical_mask(self):
        first, conflict = self.records[0], self.records[2]
        self.assertEqual(self.store.actor_storages[2].action_ids[0, 0, 0].item(), 300)
        self.assertEqual(first.effective.resolver_result.receipt.resolver_raw_actual[0, 2].item(), 50)
        self.assertEqual([s.action_ids[2, 0, 0].item() for s in self.store.actor_storages[:5]], [2] * 5)
        self.assertEqual(conflict.effective.effective_assignment.tolist(), [[2, -1, -1, -1, -1]])
        old = self.store.actor_storages[0].available_actions[0]
        new = self.store.actor_storages[0].available_actions[1]
        self.assertTrue(old[0, 0])  # forced owned task before completion
        self.assertFalse(new[0, 0])  # completed task after the canonical transition
        self.store.actor_storages[0].available_actions.zero_()
        self.assertTrue(self.store.actor_storages[0].available_actions[0, 0, 0])

    def test_t09_t12_mapping_and_partial_presence(self):
        self.assertIs(self.records[0].instance, self.records[1].instance)
        self.assertIs(self.records[2].instance, self.records[3].instance)
        self.assertIsNot(self.records[0].instance, self.records[2].instance)
        self.assertEqual(len(self.store.instances), 2)
        for i in (3, 4):
            self.assertEqual(self.store.actor_storages[i].sample_present[:, 0, 0].tolist(), [False, False, True, True])
        for i in range(5, 10):
            self.assertFalse(self.store.actor_storages[i].sample_present.any())
        for record in self.records:
            identity = record.effective.resolver_result.receipt.canonical_identity
            self.assertEqual(identity.M, len(record.instance.robots))
            self.assertEqual(identity.N, len(record.instance.tasks))
            self.assertEqual(record.transition_keys[0][2], identity.episode_generations[0])

    def test_t10_t11_timeout_and_rollout_boundary(self):
        cb = self.store.critic_buffer
        self.assertEqual(cb.termination_reason[:, 0, 0].tolist(), [0, int(Reason.TIME_LIMIT), 0, 0])
        self.assertEqual(cb.masks[:, 0, 0].tolist(), [1., 1., 0., 1., 1.])
        record = self.records[1].terminal_correlation.records[0]
        self.assertTrue(record.truncated and not record.terminated)
        self.assertEqual(record.critic_dimension, 1520)
        self.assertEqual(self.records[1].bootstrap_source(0)[0], "TIME_LIMIT_PRE_RESET_ACTUAL_V2")
        self.assertIs(self.records[1].bootstrap_source(0)[1], record)
        self.assertEqual(cb.timeout_bootstrap_value_ready[:, 0, 0].tolist(), [True, False, True, True])
        terminal_obs = record.bootstrap_critic_obs
        self.assertIsNot(record.source_p2_publication_identity,
                         self.records[1].next_decision.observation.actual.canonical_identity.p2_publication_identity)
        terminal_obs.zero_()
        self.assertTrue(record.bootstrap_critic_obs.count_nonzero() > 0)
        self.assertTrue(self.records[-1].rollout_boundary)
        self.assertEqual(self.records[-1].bootstrap_source(0)[0], "NEXT_CURRENT")
        self.assertFalse(self.records[1].rollout_boundary)
        self.assertEqual(self.b.raw.reset_calls, 1)
        self.assertTrue(torch.equal(cb.share_obs[-1], self.b.current.observation.semantic_share_obs))
        with self.assertRaisesRegex(history.BoundedHistoryError, "R3-B"):
            cb.compute_event_returns()

    def test_t10_true_success_and_unrecoverable_terminal(self):
        for failure, reason in ((False, Reason.ALL_TASKS_COMPLETED), (True, Reason.NO_FEASIBLE_TASKS_REMAIN)):
            stream = CpuStream(1, 1, "terminal-" + str(failure), failure=failure)
            store = collector(stream.current, 1, "terminal-domain-" + str(failure))
            effective = stream.step(self.models, raw=0 if not failure else 300, complete=not failure)
            record = append(store, effective, stream.current)
            terminal = record.terminal_correlation.records[0]
            self.assertEqual(terminal.termination_reason, int(reason))
            self.assertTrue(terminal.terminated and not terminal.truncated)
            self.assertIsNone(terminal.bootstrap_critic_obs)
            self.assertEqual(record.bootstrap_source(0)[0], "TRUE_TERMINATION_ZERO")
            self.assertEqual(store.critic_buffer.masks[-1, 0, 0].item(), 0.)

    def test_t13_all_no_dvm_still_has_critic(self):
        stream = CpuStream(3, 50, "all-forced")
        stream.problem["feasible_mask"].zero_()
        stream.current = stream.capture()
        store = collector(stream.current, 1, "all-forced-domain")
        with ExitStack() as guard:
            mocks = [guard.enter_context(patch.object(a, "get_actions", side_effect=AssertionError("no forward")))
                     for a in self.models.actors]
            effective = stream.step(self.models, real_sample=True)
        append(store, effective, stream.current)
        self.assertTrue(all(m.call_count == 0 for m in mocks))
        self.assertTrue(all(not s.sample_present.any() for s in store.actor_storages))
        self.assertEqual(store.next_slot, 1)
        self.assertEqual(store.critic_buffer.rewards[0, 0, 0].item(), .25)

    def test_t14_errors_are_rejected_before_storage_mutation(self):
        stream = CpuStream(3, 50, "negative")
        store = collector(stream.current, 2, "negative-domain")
        effective = stream.step(self.models)
        reward = history.capture_bounded_reward_evidence(effective=effective,
            fixture_reward=torch.ones(1, 1), fixture_id="negative-fixture")
        kwargs = dict(slot=0, effective=effective, reward=reward, next_decision=stream.current,
            value_preds=torch.zeros(1, 1), next_critic_rnn=torch.zeros(1, 1, 256),
            behavior_policy_version="cpu-frozen-policy-v1")
        wrong = r1.project(stream.current.observation.source_snapshot, (5, 100), stream.current.observation.actual)
        wrong_decision = r2.actions.lift_bounded_policy_decision(observation=wrong,
            decision=stream.current.actual_decision)
        for change in ({"slot": 1}, {"behavior_policy_version": "new-policy"}, {"next_decision": wrong_decision}):
            with self.assertRaises(history.BoundedHistoryError):
                store.append(**dict(kwargs, **change))
        bad_mapping = r1.project(stream.current.observation.source_snapshot, (10, 300),
            r1.identity(stream.current.observation.source_snapshot, instance="wrong", taskset="wrong"))
        with self.assertRaisesRegex(history.BoundedHistoryError, "inside an episode"):
            store.append(**dict(kwargs, next_decision=r2.actions.lift_bounded_policy_decision(
                observation=bad_mapping, decision=stream.current.actual_decision)))
        receipt = effective.resolver_result.receipt
        # Deliberately corrupt test-only sealed evidence to exercise ingestion checks.
        old = receipt.sample._policy_raw_capacity.clone()
        receipt.sample._policy_raw_capacity[0, 0, 0] = 50
        with self.assertRaises(ValueError):
            store.append(**kwargs)
        receipt.sample._policy_raw_capacity.copy_(old)
        self.assertEqual(store.next_slot, 0)
        self.assertEqual(store.critic_buffer.rewards.count_nonzero().item(), 0)
        store.append(**kwargs)
        with self.assertRaisesRegex(history.BoundedHistoryError, "duplicate"):
            store.append(**kwargs)
        self.assertEqual(store.next_slot, 1)

    def test_history_logprob_real_happo_no_grad(self):
        stream = CpuStream(3, 50, "real-policy")
        store = collector(stream.current, 1, "real-policy-domain")
        effective = stream.step(self.models, real_sample=True)
        append(store, effective, stream.current)
        for i, storage in enumerate(store.actor_storages):
            selected = storage.selected_samples()
            if not len(selected["env_id"]):
                continue
            with torch.no_grad():
                lp, _, _ = self.models.actors[i].evaluate_actions(selected["obs"], torch.zeros(1, 1, 256),
                    selected["action_ids"], torch.ones(1, 1), available_actions=selected["available_actions"])
            torch.testing.assert_close(lp, selected["action_logprobs"], rtol=0, atol=0)

    def test_original_reward_ledger_receipt_enters_once(self):
        contract = importlib.import_module(f.PACKAGE + ".assignment_cr12_learning_contract")
        stream = CpuStream(2, 4, "ledger-fixture", mixed=True)
        store = collector(stream.current, 1, "ledger-domain")
        ledger = contract.Cr12TeamRewardLedgerV1(run_instance_id="cpu-ledger-D12",
            current_read_port=stream.domain.current_read_port)
        effective = stream.step(self.models, complete=True, ledger=ledger)
        reward = history.capture_bounded_reward_evidence(effective=effective, ledger=ledger,
            ledger_receipt=stream.ledger_receipt)
        store.append(slot=0, effective=effective, reward=reward, next_decision=stream.current,
            value_preds=torch.zeros(1, 1), next_critic_rnn=torch.zeros(1, 1, 256),
            behavior_policy_version="cpu-frozen-policy-v1")
        self.assertEqual(reward.source_kind, "cr12_reward_ledger_v1")
        self.assertEqual(stream.ledger_receipt.delta_completion, 1)
        self.assertAlmostEqual(store.critic_buffer.rewards[0, 0, 0].item(), 1 - .004 * .1, places=6)
        self.assertIs(store.records[0].reward.ledger_receipt, stream.ledger_receipt)


if __name__ == "__main__":
    unittest.main(verbosity=2)

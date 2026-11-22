"""CPU-only integration over actual CR12 bridge, synthetic clocks/poses/RGBA."""
from contextlib import contextmanager
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

import torch
import test_cr12_shared_requests_camera as shared
from harl.common.valuenorm import ValueNorm
from _cr12_bounded_continuous_training import BoundedContinuousTrainingDriver, BoundedTrainingEpisode
from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_bounded_policy_checkpoint as cp
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_history import ActorHistoryKind
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_models import build_bounded_policy_models
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import REWARD_CONTRACT_VERSION
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningProfileV1


class EpisodeScenario:
    """Delegate the original scenario; shorten only the synthetic observation budget."""
    def __init__(self, scenario, intervals):
        self.scenario = scenario
        self.business_interval_limit = intervals

    def __getattr__(self, name):
        return getattr(self.scenario, name)


class ContinuousTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = {}
        self.capacity = PolicyCapacity(4, 8)
        torch.manual_seed(224)
        threads = torch.get_num_threads()
        self.addCleanup(torch.set_num_threads, threads)
        torch.set_num_threads(2)

    def episode(self):
        i = len(self.fixtures)
        fixture = shared.SharedCameraFixture(build_bridge=False)
        scenario = EpisodeScenario(fixture.scenario, 12 if i == 1 else 120)
        name = f"cpu-synthetic-episode-{i}"
        bridge = MultiRobotLifecycleBridge(
            run_instance_id=name, problem_provider=scenario.assignment_problem,
            camera_team=fixture.team, on_new_binding=lambda *args: None,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.),
            arm_reach_m=3., scenario=scenario,
        )
        fixture.bridge = bridge
        self.fixtures[name] = fixture
        return BoundedTrainingEpisode(bridge, capacity=self.capacity, taskset_id="shared-development", samples=fixture.samples(1))

    @contextmanager
    def next_episode(self, previous):
        self.assertTrue(previous.bridge.finished)
        self.assertEqual(previous.bridge.counts["terminal_ack_count"], 1)
        yield self.episode()
        self.fixtures[previous.namespace].close()

    def driver(self, episode, *, K, no_claim=False):
        profile = Cr12LearningProfileV1()
        args = profile.model_args()
        models = build_bounded_policy_models(observation=episode.current.observation, model_args=args, device=torch.device("cpu"))
        # Fix initial logits once. All draws and subsequent updates use HARL.
        with torch.no_grad():
            for actor, priorities in zip(models.actors, ((1, 0), (2, 3))):
                bias = list(actor.actor.parameters())[-1]
                bias[priorities[0]] = 12.
                bias[priorities[1]] = 6.
                if no_claim:
                    bias[-1] = 24.
        buffer = dict(profile.algo_args(), episode_length=K, n_rollout_threads=1)
        state = cp.BoundedOptimizationState(
            models=models, value_normalizer=ValueNorm(1), model_args=args,
            algo_args=dict(train=profile.train_args(K), algo=profile.algo_args()), buffer_args=buffer,
            total_update_count=8, order_seed_base=0, reward_contract=REWARD_CONTRACT_VERSION,
        )
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=shared.ROOT, text=True).strip()
        return BoundedContinuousTrainingDriver(state, episode, repository_head=head)

    def advance(self, episode):
        fixture = self.fixtures[episode.namespace]
        bridge = fixture.bridge
        fixture.begin()
        live = [r for r in bridge.robot_ids if bridge.adapter.binding_for(r) is not None]
        block = len(bridge.blocks)
        if episode.namespace.endswith("-2"):
            # Cross K with two live bindings. Then release execution resources
            # only through real completed captures, staggering the two robots.
            selected = [(), (0,), (0,), (1,), (1,)][block]
            live = [r for r in live if r in selected]
        if episode.namespace.endswith("-1"):
            live = []  # C1 no-reset TIME_LIMIT with requests still active.
        if live:
            fixture.start_capture(live)
            fixture.data_off(live)
        fixture.intervals()
        fixture.finish(live)

    def test_two_updates(self):
        first = self.episode()
        driver = self.driver(first, K=4)
        state = driver.state
        actor_before = [p.detach().clone() for p in state.models.actors[0].actor.parameters()]
        def update():
            tx = driver.run_update(advance_d12=self.advance, next_episode=self.next_episode)
            self.assertTrue(tx.transaction_success)
            return state.last_update.rollout
        a = update()
        self.assertTrue(any(not torch.equal(p, q) for p, q in zip(actor_before, state.models.actors[0].actor.parameters())))
        self.assertEqual([r.terminal_correlation.termination_reason.item() for r in a.history.records], [0, 1, 3, 0])
        self.assertEqual(len(a.timeout_evidence), 1)
        self.assertEqual(a.event_result.trace_continue_masks.flatten().tolist(), [1., 0., 0., 1.])
        self.assertEqual([r.bootstrap_source(0)[0] for r in a.history.records],
                         ["NEXT_CURRENT", "TRUE_TERMINATION_ZERO", "TIME_LIMIT_PRE_RESET_ACTUAL_V2", "NEXT_CURRENT"])
        self.assertFalse(torch.equal(a.timeout_evidence[0][2], a.history.records[2].next_decision.observation.semantic_share_obs))
        bridge = driver.episode.bridge
        bindings = [bridge.adapter.binding_for(i) for i in bridge.robot_ids]
        self.assertTrue(all(bindings))
        after_first = [p.detach().clone() for p in state.models.critic.critic.parameters()]
        first_vn = state.value_normalizer.running_mean.clone()
        old_samples = [r.effective.resolver_result.receipt.sample for r in a.history.records]
        saved = [(s.policy_raw_capacity, s.behavior_logprob, s.historical_capacity_mask) for s in old_samples]
        first_steps = list(state.actor_steps.values())
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(Exception, "episode boundary"):
                state.save(Path(directory)/"invalid", kind=cp.STRICT_BOUNDARY)
            state.save(Path(directory)/"active", kind=cp.OPTIMIZATION_STATE)
            self.assertIs(driver.episode.bridge, bridge)
            for i, binding in enumerate(bindings):
                self.assertIs(bridge.adapter.binding_for(i), binding)
            def continued(ep):
                if bridge is ep.bridge and len(bridge.blocks) == 1:
                    self.assertTrue(all(bridge.adapter.binding_for(i) is b for i,b in enumerate(bindings)))
                self.advance(ep)
                sample = ep.resolved.receipt.sample
                with torch.no_grad():
                    for i, actor in enumerate(state.models.actors):
                        if not sample.decision.decision_valid_mask[0, i, 0]:
                            continue
                        obs = sample.decision.observation.actor_obs[:, i]
                        ones = obs.new_ones((1, 1))
                        lp, _, _ = actor.evaluate_actions(
                            obs, obs.new_zeros((1, *state.models.rnn_shape)),
                            sample.policy_raw_capacity[:, i], ones, sample.historical_capacity_mask[:, i], ones,
                        )
                        torch.testing.assert_close(lp, sample.behavior_logprob[:, i])
            tx = driver.run_update(advance_d12=continued, next_episode=self.next_episode)
            self.assertTrue(tx.transaction_success)
            b = state.last_update.rollout
            state.save(Path(directory)/"strict", kind=cp.STRICT_BOUNDARY)
            resumed = self.driver(self.episode(), K=4)
            resumed.state.load(Path(directory)/"active")
            self.assertEqual(resumed.state.metadata["consumed_d12"], 4)
            self.assertTrue(resumed.run_update(advance_d12=self.advance, next_episode=self.next_episode).transaction_success)
            event, = resumed.state.metadata["restart_events"]
            self.assertEqual((event["interrupted_episodes"], event["generated_reward"], event["generated_terminal"]), (1, 0, False))
            self.assertNotEqual(event["new_source"]["instance_id"], event["previous_source"]["instance_id"])
            self.assertEqual(resumed.state.metadata["consumed_d12"], 8)
            self.fixtures[resumed.episode.namespace].close()
        records = a.history.records + b.history.records
        self.assertEqual(len({r.transition_keys[0] for r in records}), 8)
        self.assertEqual(len({id(r.reward.ledger_receipt) for r in records}), 8)
        self.assertEqual(state.metadata["consumed_d12"], 8)
        self.assertEqual(state.critic_steps, 2)
        self.assertEqual(first_steps, [1, 1, 0, 0])
        self.assertEqual(list(state.actor_steps.values()), [2, 2, 0, 0])
        self.assertEqual(state.metadata["actor_sample_counts"], [5, 5, 0, 0])
        for i, actor in enumerate(state.models.actors):
            adam_steps = {float(s["step"]) for s in actor.actor_optimizer.state.values()}
            self.assertEqual(adam_steps, {2.} if i < 2 else set())
        self.assertEqual({float(s["step"]) for s in state.models.critic.critic_optimizer.state.values()}, {2.})
        for segment in tx.actor_sequence_receipt.actor_segments:
            self.assertTrue(segment.factor_transition.off_dvm_exact_one)
            if segment.skipped:
                self.assertTrue(segment.prior_accumulation_preserved)
        self.assertEqual(state.progression.state.completed_update_index, 2)
        self.assertEqual(b.history.records[-1].terminal_correlation.termination_reason.item(), 1)
        self.assertEqual(state.metadata["completed_episodes"], 3)
        self.assertEqual(sum(r.reward.ledger_receipt.delta_completion for r in records), 8)
        self.assertAlmostEqual(sum(r.reward.ledger_receipt.team_reward for r in records), 8-.0004*8)
        self.assertTrue(any(not torch.equal(x, y) for x,y in zip(after_first,state.models.critic.critic.parameters())))
        self.assertFalse(torch.equal(first_vn,state.value_normalizer.running_mean))
        self.assertNotEqual(a.history.behavior_policy_version,b.history.behavior_policy_version)
        self.assertIs(a.history.records[-1].next_decision, b.history.records[0].effective.resolver_result.receipt.sample.decision)
        for sample,(raw,lp,mask) in zip(old_samples,saved):
            self.assertTrue(torch.equal(raw,sample.policy_raw_capacity))
            torch.testing.assert_close(lp,sample.behavior_logprob,equal_nan=True)
            self.assertTrue(torch.equal(mask,sample.historical_capacity_mask))
        kinds = {int(v) for storage in b.history.actor_storages for v in storage.sample_kinds.flatten()}
        self.assertTrue({ActorHistoryKind.FORCED_CONTINUE,ActorHistoryKind.FORCED_NOOP} <= kinds)
        print("CPU actor steps", first_steps, list(state.actor_steps.values()),
              "actor samples", state.metadata["actor_sample_counts"],
              "returns", [owner.event_result.returns.flatten().tolist() for owner in (a, b)],
              "K1 timeout/next normalized values", a.timeout_evidence[0][3].item(), a.next_value.item())
        self.fixtures[driver.episode.namespace].close()

    def test_active_no_claim_and_failed_partial(self):
        ep = self.episode()
        driver = self.driver(ep, K=2, no_claim=True)
        self.addCleanup(self.fixtures[ep.namespace].close)
        driver.run_update(advance_d12=self.advance, next_episode=self.next_episode)
        owner = driver.state.last_update.rollout
        for storage in owner.history.actor_storages[:2]:
            self.assertTrue((storage.sample_kinds == ActorHistoryKind.ACTIVE_NO_CLAIM).all())
        def partial(source):
            fixture = self.fixtures[source.namespace]
            fixture.begin()
            fixture.intervals(3)
        with self.assertRaisesRegex(RuntimeError, "did not finish"):
            driver.run_update(advance_d12=partial, next_episode=self.next_episode)
        self.assertEqual(driver.state.metadata["consumed_d12"], 2)
        self.assertTrue(driver.state.guard.snapshot().poisoned)

"""Focused policy bridge checks: real canonical authority, explicitly fake physics.

The deterministic actors below are test inputs, never the formal evaluation
policy.  The single fresh-HARL smoke uses CPU seed 12345, never the formal seed.
No Isaac/Kit/CUDA initialization, learner, returns or checkpoint operations.
"""
from __future__ import annotations

import ast
import json
from contextlib import ExitStack
from fractions import Fraction
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
# This loader establishes canonical package paths without task __init__/Isaac.
import test_cr12_lifecycle_execution_adapter as canonical
import test_cr12_dual_execution_adapter as synthetic
import test_cr12_dual_lifecycle_integration as physical
import test_cr12_camera_capture as events
import _cr12_camera_capture as camera
import _cr12_capture_runner as capture_runner
import _cr12_lifecycle_host as hosts
import run_cr12_single_view_capture as capture_entry
import run_cr12_dual_lifecycle_integration as dual_entry
from _cr12_event_policy_bridge import Cr12EventPolicyBridgeV1
from _cr12_policy_profile import (
    PROFILE_NAME, CPU_TEST_SEED, FORMAL_SEED, build_fresh_policy_models,
)

I1 = canonical.module("assignment_event_policy_evidence")
I2 = canonical.module("assignment_event_policy_decision")
I3 = canonical.module("assignment_event_actor_collection")


class TestActor:
    """Explicit CPU test actor with distinguishable behavior probabilities."""
    __test__ = False

    def __init__(self, actions=(), *, fallback=4, logprob=-0.73):
        self.actions, self.fallback, self.logprob = list(actions), fallback, logprob
        self.calls = []

    def get_actions(self, obs, rnn, masks, available_actions, deterministic=False):
        if deterministic:
            raise AssertionError("Canonical sampler must request stochastic mode")
        action = self.actions.pop(0) if self.actions else self.fallback
        if action == "first":
            action = int(available_actions[0, :4].nonzero()[0])
        self.calls.append(dict(obs=obs.clone(), available=available_actions.clone(), action=action))
        return (torch.full((len(obs), 1), action, dtype=torch.int64),
                torch.full((len(obs), 1), self.logprob, dtype=torch.float32), rnn.clone())


class TestCritic:
    __test__ = False

    def __init__(self):
        self.calls = []

    def get_values(self, obs, rnn, masks):
        self.calls.append(obs.detach().clone())
        return torch.zeros((len(obs), 1), dtype=torch.float32), rnn.clone()


class PolicyFixture:
    """Production Host/Camera FSM around shared fake physics and fake events."""

    def __init__(self, directory, actors=None, *, case=PROFILE_NAME):
        self.recorder, self.resources = physical.single.QuietRecorder(), {}
        self.sim, stream = physical.SharedSim(), events.Stream()
        self.args = SimpleNamespace(device="cpu", output_dir=Path(directory), integration_case=case)
        config = SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.)
        runs = []
        for robot_id in (0, 1):
            runtime = events.runtime_fixture()
            runtime.stream = stream
            runtime.source_now = Fraction(2, 120)
            runtime.context = SimpleNamespace(get_rendering_event_stream=lambda: stream, get_stage_id=lambda: 7)
            runtime.product.path = f"/Render/PolicyTest_R{robot_id}"
            runtime.product_path_for_name = lambda name, path=runtime.product.path: path
            runtime.prim_exists = lambda path: False
            runtime.product_camera_targets = lambda path, r=robot_id: [f"/World/CR12_{r}/Camera"]
            context = {}
            cap = camera.OwnedCameraCapture.prepare(f"/World/CR12_{robot_id}/Camera", (4, 3),
                lambda context=context: context, runtime=runtime, max_requests=2, integration_mode=True,
                product_name=f"PolicyTest_R{robot_id}", camera_name=f"camera{robot_id}", observer_name=f"obs{robot_id}")
            cap.initialize_off()
            self.sim.captures.append(cap)
            self.sim.runtimes.append(runtime)
            rec = physical.single.QuietRecorder()
            rec.result["initialization"] = {"before_reset_clock": [0, 0.]}
            runs.append(dict(robot_id=robot_id, recorder=rec, resources={"capture": cap},
                scene={"sim": self.sim, "robot": object(), "robot_id": robot_id,
                       "root_path": f"/World/CR12_{robot_id}"}, initial={"baseline": (2, 2/120)},
                receive_context=context, mount_aggregate={"count": 0, "maximum_position_error_m": 0.,
                    "maximum_orientation_error_rad": 0.}, initial_camera={}, initial_parameters={}))
        self.host = hosts.CR12IntegrationHost(self.args, None, self.recorder, self.resources, {}, config,
            setup=lambda: runs, session_factory=physical.FakeDualSession,
            instance_specs=dual_entry.instance_specs(),
            cross_checker=lambda *args: dict(logical_pairs=100, coarse_tests=1, coarse_separated=True,
                fine_pairs_checked=0, minimum_axis_gap_m=1., gap_basis="CPU FAKE"))
        d = self.host.domain
        runtime = canonical.S.EventProfileSynchronousRuntimeCoordinator(environment=self.host,
            current_read_port=d.current_read_port, production_claim_port=d.production_claim_port,
            physical_step_admission_port=d.physical_step_admission_port,
            standalone_reset_admission_port=d.standalone_reset_admission_port,
            terminal_consumer_port=d.terminal_consumer_port, fence_read_port=d.interstep_fence_read_port)
        self.facade = canonical.F._compose_event_assignment_runtime_facade(
            resolved_assignment_profile=self.host.profile, runtime_domain=d, synchronous_runtime=runtime)
        self.facade.reset()
        self.actors = actors or (TestActor(), TestActor())
        self.critic = TestCritic()
        self.bridge = Cr12EventPolicyBridgeV1(host=self.host, facade=self.facade,
            actors=self.actors, critic=self.critic,
            trace_sink=lambda row: json.dumps(row, allow_nan=False))


def envelope(bundle, actors):
    return I3.collect_event_policy_proposals_v2(decision_bundle=bundle, actors=actors,
        rnn_states=torch.zeros((1, 2, 1, 256)), masks=torch.ones((1, 2, 1)))


def canonical_bundle(host, problem, scale):
    physical_evidence = I1.capture_event_policy_physical_problem_evidence_v2(
        assignment_problem=problem, episode_progress_steps=canonical.i([host.step_count // 12]),
        scale_contract=scale)
    evidence = I1.capture_current_event_policy_evidence_snapshot_v2(
        current_publication=host.domain.current_read_port.read_current(),
        current_open_window_view=host.domain.interstep_fence_read_port.read(),
        physical_evidence=physical_evidence, scale_contract=scale)
    return I2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=evidence)


class PolicyBridgeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        # Only native camera/physics checks are fake; canonical authority is untouched.
        self.stack.enter_context(patch.object(capture_entry, "native_validity", lambda *a: {"CPU_FAKE": True}))
        self.stack.enter_context(patch.object(capture_runner, "actual_camera_pose",
            lambda *a, **k: {"position_error_m": 0., "orientation_error_rad": 0.}))

    def tearDown(self):
        self.stack.close()

    def fixture(self, actors=None):
        return PolicyFixture(self.directory, actors)

    def test_open_capture_fixed_fields_shapes_and_partition(self):
        f = self.fixture()
        bundle = f.bridge.capture_current_decision()
        f.bridge.validate_current_decision(bundle)
        e = bundle.evidence_snapshot
        self.assertEqual(tuple(e.actor_obs.shape), (1, 2, 145))
        self.assertEqual(tuple(e.semantic_share_obs.shape), (1, 143))
        self.assertEqual(tuple(bundle.available_actions_bool.shape), (1, 2, 5))
        self.assertEqual(bundle.available_actions_bool.tolist(), [[[True, True, False, False, True], [False, False, True, True, True]]])
        self.assertEqual(bundle.decision_valid_mask.tolist(), [[[True], [True]]])
        self.assertEqual(e.scale_contract["ordered_agent_names"], ("cr12_0", "cr12_1"))
        self.assertEqual(e.scale_contract["ordered_task_ids"], (0, 1, 2, 3))
        names = [b.name for b in e.actor_block_layout]
        self.assertEqual(names, ["actor_robot_identity_one_hot", "global_robot_physical_state",
            "global_robot_lifecycle_state", "task_pose", "task_lifecycle_state", "task_ownership",
            "current_robot_owned_task", "failed_pair_state", "explicit_physical_feasibility",
            "geometric_pair_ranking_cost", "robot_workload", "episode_physical_progress_fraction"])
        self.assertEqual([b.name for b in e.critic_block_layout], names[1:])
        torch.testing.assert_close(e.actor_obs[0, :, :2], torch.eye(2))
        self.assertEqual(e.actor_obs.dtype, torch.float32)
        self.assertIs(e.source_publication, f.facade.read_current())

    def test_untyped_bundle_and_envelope_rejected_before_side_effects(self):
        f = self.fixture()
        with self.assertRaises(TypeError):
            f.bridge.validate_current_decision(SimpleNamespace())
        with self.assertRaises(TypeError):
            f.bridge.step_policy_proposals(SimpleNamespace())
        self.assertEqual(f.sim.steps, 0)
        self.assertEqual(f.host.adapter.bind_count, 0)

    def test_canonical_position_quaternion_fov_and_workload_normalization(self):
        h = synthetic.DualFakeHost()
        problem = synthetic.physical_problem()
        problem["scanner_quat"] *= -2
        problem["viewpoint_quat"] *= -3
        bundle = canonical_bundle(h, problem, synthetic.scale())
        e = bundle.evidence_snapshot
        blocks = {b.name: e.actor_obs[0, 0, b.start:b.stop] for b in e.actor_block_layout}
        robots = blocks["global_robot_physical_state"].reshape(2, 16)
        torch.testing.assert_close(robots[:, :3], problem["base_pos"][0]/4)
        torch.testing.assert_close(robots[:, 5:8], problem["scanner_pos"][0]/4)
        torch.testing.assert_close(robots[:, 8:12], torch.tensor([[1., 0., 0., 0.]]*2))
        torch.testing.assert_close(robots[:, 12], problem["arm_reach"]/4)
        torch.testing.assert_close(robots[:, 15], torch.cos(torch.deg2rad(problem["scanner_fov_deg"])*.5))
        tasks = blocks["task_pose"].reshape(4, 7)
        torch.testing.assert_close(tasks[:, :3], problem["viewpoint_pos"][0]/4)
        torch.testing.assert_close(tasks[:, 3:], torch.tensor([[1., 0., 0., 0.]]*4))
        torch.testing.assert_close(blocks["geometric_pair_ranking_cost"], (problem["cost_matrix"]/4).flatten())
        self.assertEqual(blocks["robot_workload"].tolist(), [0., 0.])

    def test_raw_no_claim_keeps_logprob_and_active_without_new_binding(self):
        f = self.fixture()
        bundle = f.bridge.capture_current_decision()
        proposal = envelope(bundle, f.actors)
        old_logprob = proposal.action_logprobs.clone()
        result = f.bridge.step_policy_proposals(proposal, bundle=bundle)
        self.assertEqual(proposal.action_ids.tolist(), [[[4], [4]]])
        self.assertEqual(result.resolution.decoded_proposal.tolist(), [[-1, -1]])
        self.assertEqual(result.admitted_effective_assignment.tolist(), [[-1, -1]])
        torch.testing.assert_close(proposal.action_logprobs, old_logprob)
        self.assertTrue(bool(proposal.decision_valid_mask.all()))
        self.assertEqual(f.bridge.trace_records[-1]["active"], [[[1.], [1.]]])
        self.assertEqual(f.host.adapter.bind_count, 0)
        self.assertEqual(f.sim.steps, 12)

    def test_stale_transition_foreign_domain_and_closed_window_are_rejected(self):
        f = self.fixture()
        old = f.bridge.capture_current_decision()
        f.bridge.step_policy_proposals(envelope(old, f.actors), bundle=old)
        with self.assertRaises(Exception):
            f.bridge.validate_current_decision(old)
        with self.assertRaises(Exception):
            f.bridge.step_policy_proposals(envelope(old, f.actors), bundle=old)
        before = f.sim.steps
        foreign = synthetic.DualFakeHost()
        other = canonical_bundle(foreign, synthetic.physical_problem(), synthetic.scale())
        with self.assertRaises(Exception):
            f.bridge.validate_current_decision(other)
        current = f.bridge.capture_current_decision()
        f.host.domain.physical_step_admission_port.begin_physical_step_admission()
        with self.assertRaises(Exception):
            f.bridge.validate_current_decision(current)
        with self.assertRaises(Exception):
            f.bridge.capture_current_decision()
        self.assertEqual(f.sim.steps, before)

    def test_old_episode_evidence_rejected_by_canonical_identity(self):
        h = synthetic.DualFakeHost()
        old = canonical_bundle(h, synthetic.physical_problem(), synthetic.scale())
        old_episode = tuple(old.evidence_identity.episode_generations)
        h.facade.reset()  # Real admission/rebuild, fake physical host; no live claims.
        self.assertNotEqual(tuple(h.facade.read_current().episode_generation.tolist()), old_episode)
        with self.assertRaises(RuntimeError):
            old.evidence_snapshot.validate_current(
                current_publication=h.facade.read_current(),
                current_open_window_view=h.domain.interstep_fence_read_port.read())

    def test_same_window_i42_rejects_changed_physical_cost(self):
        route = canonical.module("assignment_event_learned_route")
        f = self.fixture()
        bundle = f.bridge.capture_current_decision()
        source = bundle.evidence_snapshot.physical_evidence
        decision = f.facade.capture_proposal_decision(
            feasible_mask=source.explicit_physical_feasibility,
            cost_matrix=source.geometric_pair_ranking_cost + 1.,
            available_mask=(bundle.available_actions_bool[..., :4]
                & bundle.policy_row_mask.expand(-1, -1, 4)).contiguous())
        with self.assertRaises(RuntimeError):
            route._validate_adapter_binding(bundle=bundle, decision=decision)
        self.assertEqual(f.sim.steps, 0)
        self.assertEqual(f.host.adapter.bind_count, 0)

    def test_forced_long_binding_skips_actor_and_preserves_request_identity(self):
        f = self.fixture((TestActor([1]), TestActor([3])))
        f.bridge.collect_evaluation_transition()
        bindings = tuple(f.host.adapter.binding_for(r) for r in (0, 1))
        runners = tuple(c.runner for c in f.host._ordered())
        start_generation = f.facade.read_current().transition_generation.clone()
        for _ in range(8):
            b = f.bridge.capture_current_decision()
            self.assertFalse(bool(b.decision_valid_mask.any()))
            proposal = envelope(b, f.actors)
            self.assertTrue(bool(proposal.forced_row_mask.all()))
            self.assertEqual(proposal.action_ids.tolist(), [[[1], [3]]])
            f.bridge.step_policy_proposals(proposal, bundle=b)
        self.assertEqual([len(a.calls) for a in f.actors], [1, 1])
        self.assertEqual(f.host.adapter.bind_count, 2)
        self.assertTrue(all(f.host.adapter.binding_for(r) is bindings[r] for r in (0, 1)))
        self.assertTrue(all(c.runner is runners[c.robot_id] for c in f.host._ordered()))
        self.assertEqual([c.session.submissions for c in f.host._ordered()], [1, 1])
        self.assertGreater(int(f.facade.read_current().transition_generation[0]), int(start_generation[0]))
        self.assertEqual(f.facade.read_current().lifecycle_state.ownership.tolist(), [[-1, 0, -1, 1]])

    def test_synthetic_canonical_conflict_loser_retains_proposal_and_probability(self):
        # Deliberate synthetic canonical arbitration; formal partition is unchanged.
        h = synthetic.DualFakeHost()
        problem = synthetic.physical_problem()
        problem["feasible_mask"] = torch.ones((1, 2, 4), dtype=torch.bool)
        bundle = canonical_bundle(h, problem, synthetic.scale())
        proposal = envelope(bundle, (TestActor([0], logprob=-.41), TestActor([0], logprob=-1.17)))
        source = bundle.evidence_snapshot.physical_evidence
        decision = h.facade.capture_proposal_decision(feasible_mask=source.explicit_physical_feasibility,
            cost_matrix=source.geometric_pair_ranking_cost,
            available_mask=(bundle.available_actions_bool[..., :4]
                & bundle.policy_row_mask.expand(-1, -1, 4)).contiguous())
        resolution = h.facade.resolve_proposals(raw_action_ids=proposal.action_ids.squeeze(-1),
            decoded_proposal=proposal.action_ids.squeeze(-1), decision=decision)
        self.assertEqual(proposal.action_ids.tolist(), [[[0], [0]]])
        torch.testing.assert_close(proposal.action_logprobs, torch.tensor([[[-.41], [-1.17]]]))
        self.assertTrue(bool(proposal.decision_valid_mask.all()))
        self.assertEqual(int((resolution.requested_task_by_robot == 0).sum()), 1)
        self.assertEqual(int((resolution.requested_task_by_robot == -1).sum()), 1)
        self.assertEqual(h.adapter.bind_count, 0)

    def test_terminal_history_retains_old_143_state_and_ack_stops_episode(self):
        f = self.fixture((TestActor([1, 0]), TestActor([3, 2])))
        old_bundle = f.bridge.capture_current_decision()
        waiting_owned = closing_owned = False
        for _ in range(160):
            if f.host.finished:
                break
            f.bridge.collect_evaluation_transition()
            if not f.host.finished:
                current = f.facade.read_current()
                for c in f.host._ordered():
                    if c.runner is not None:
                        phase = str(c.runner.request.state)
                        if "WAIT" in phase or "CLOS" in phase:
                            self.assertEqual(int(current.lifecycle_state.ownership[0, c.runner.binding.task_id]), c.robot_id)
                            waiting_owned |= "WAIT" in phase
                            closing_owned |= "CLOS" in phase
        self.assertTrue(f.host.finished)
        self.assertEqual(len(f.bridge.terminal_history), 1)
        history = f.bridge.terminal_history[0]
        self.assertEqual(history.completion_count.tolist(), [2, 2])
        self.assertEqual(history.coverage_after_transition.tolist(), [True]*4)
        self.assertEqual(history.optional_sidecar.critic_dimension, 143)
        self.assertEqual(history.optional_sidecar.terminal_audit_projection.semantic_evidence.numel(), 143)
        self.assertEqual(f.facade.read_current().lifecycle_state.completion_count.tolist(), [[0, 0]])
        self.assertEqual(f.host.domain.terminal_consumer_port.capture_pending_terminal_artifacts(), ())
        self.assertEqual([x["task_id"] for x in f.host.claims], [1, 3, 0, 2])
        self.assertEqual(len(f.host.deliveries), 4)
        self.assertTrue(all(r["retired_after_receipt"] for r in f.host.requests))
        self.assertTrue(all(r.pending.custody is not None for r in f.host.adapter.history))
        self.assertTrue(waiting_owned)
        self.assertTrue(closing_owned)
        old_data = tuple(r.pending.custody.rgba.tobytes() for r in f.host.adapter.history)
        before = f.sim.steps
        with self.assertRaises(Exception):
            f.bridge.collect_evaluation_transition()
        with self.assertRaises(Exception):
            f.bridge.validate_current_decision(old_bundle)
        self.assertEqual(f.sim.steps, before)
        self.assertEqual(old_data, tuple(r.pending.custody.rgba.tobytes() for r in f.host.adapter.history))

    def test_budget_rejection_after_real_claim_and_batch_binding_before_motion(self):
        f = self.fixture()
        for _ in range(270):
            f.bridge.collect_evaluation_transition()
        f.actors[0].actions.append(0)
        f.actors[1].actions.append(2)
        b = f.bridge.capture_current_decision()
        p = envelope(b, f.actors)
        before = f.sim.steps
        with self.assertRaisesRegex(Exception, "case_budget|Insufficient time"):
            f.bridge.step_policy_proposals(p, bundle=b)
        self.assertEqual(f.sim.steps, before)
        self.assertEqual(f.host.adapter.bind_count, 2)
        self.assertEqual([f.host.adapter.binding_for(r).task_id for r in (0, 1)], [0, 2])
        self.assertEqual([c.requests_started for c in f.host._ordered()], [0, 0])
        self.assertEqual(f.host.claims, [])
        diagnostic = f.host.policy_execution_snapshot()
        self.assertEqual(diagnostic["admitted_publication_snapshot"]["ownership"], [[0, -1, 1, -1]])
        self.assertFalse(diagnostic["admitted_snapshot_is_current_authority"])
        self.assertEqual(p.action_ids.tolist(), [[[0], [2]]])
        self.assertTrue(bool(p.decision_valid_mask.all()))
        self.assertFalse(f.host.finished)
        self.assertEqual(f.bridge.trace_records[-1]["status"], "aborted_no_completed_transition")
        self.assertEqual(f.bridge.trace_records[-1]["raw_action"], [[0, 2]])
        self.assertEqual(f.bridge.trace_records[-1]["decoded_action"], [[0, 2]])
        self.assertEqual(f.bridge.trace_records[-1]["dvm"], [[[True], [True]]])
        with self.assertRaises(Exception):
            f.facade.read_current()
        self.assertEqual(len(f.bridge.terminal_history), 0)

    def test_budget_rejection_keeps_other_robot_active_and_does_not_fake_terminal(self):
        f = self.fixture()
        for _ in range(269):
            f.bridge.collect_evaluation_transition()
        f.actors[0].actions.append(0)
        f.bridge.collect_evaluation_transition()
        active = f.host.contexts[0].runner
        self.assertIsNotNone(active)
        f.actors[1].actions.append(2)
        before = f.sim.steps
        with self.assertRaisesRegex(Exception, "case_budget|Insufficient time"):
            f.bridge.collect_evaluation_transition()
        self.assertIs(f.host.contexts[0].runner, active)
        self.assertIsNotNone(f.host.adapter.binding_for(1))
        self.assertIsNone(f.host.contexts[1].runner)
        self.assertEqual([c.requests_started for c in f.host._ordered()], [1, 0])
        self.assertEqual(f.sim.steps, before)
        self.assertEqual(f.host.deliveries, [])
        self.assertFalse(f.host.finished)
        self.assertEqual(len(f.bridge.terminal_history), 0)
        diagnostic = f.host.policy_execution_snapshot()
        self.assertEqual(diagnostic["admitted_publication_snapshot"]["ownership"], [[0, -1, 1, -1]])
        self.assertEqual([r["runner_present"] for r in diagnostic["robots"]], [True, False])

    def test_fresh_cpu_models_have_explicit_architecture_and_actual_sampler(self):
        self.assertEqual(CPU_TEST_SEED, 12345)
        self.assertNotEqual(CPU_TEST_SEED, FORMAL_SEED)
        self.assertFalse(torch.cuda.is_initialized())
        f = self.fixture()
        with self.assertRaises(ValueError):
            build_fresh_policy_models(synthetic.scale(), device="cpu", seed=CPU_TEST_SEED, purpose="cpu_test")
        models = build_fresh_policy_models(f.host.scale, device="cpu", seed=CPU_TEST_SEED, purpose="cpu_test")
        json.dumps(models.manifest, allow_nan=False)
        self.assertEqual(len(models.actors), 2)
        self.assertIsNot(models.actors[0], models.actors[1])
        for actor in models.actors:
            widths = [(m.in_features, m.out_features) for m in actor.actor.modules() if isinstance(m, torch.nn.Linear)]
            self.assertEqual(widths, [(145, 256), (256, 256), (256, 5)])
            self.assertTrue(all(p.device.type == "cpu" for p in actor.actor.parameters()))
        widths = [(m.in_features, m.out_features) for m in models.critic.critic.modules() if isinstance(m, torch.nn.Linear)]
        self.assertEqual(widths, [(143, 256), (256, 256), (256, 1)])
        bridge = Cr12EventPolicyBridgeV1(host=f.host, facade=f.facade, actors=models.actors,
            critic=models.critic, policy_manifest=models.manifest)
        bundle = bridge.capture_current_decision()
        proposal = envelope(bundle, models.actors)
        self.assertTrue(bool(torch.isfinite(proposal.action_logprobs).all()))
        self.assertTrue(bool(bundle.available_actions_bool.gather(-1, proposal.action_ids).all()))
        with torch.inference_mode():
            values, _ = models.critic.get_values(bundle.evidence_snapshot.semantic_share_obs,
                torch.zeros((1, 1, 256)), torch.ones((1, 1)))
        self.assertEqual(tuple(values.shape), (1, 1))
        self.assertTrue(bool(torch.isfinite(values).all()))
        self.assertFalse(torch.cuda.is_initialized())

    def test_source_boundaries_no_proxy_training_returns_or_checkpoint(self):
        forbidden = {"finish_rollout", "compute_returns", "compute_event_returns", "backward", "train",
            "execute_real_isaac_single_transaction_v1", "execute_full_learner_transaction_v1",
            "save_optimization_checkpoint", "load_optimization_checkpoint", "torch_load",
            "assignment_to_env_actions", "viewpoint_assignment_to_actions"}
        for name in ("_cr12_event_policy_bridge.py", "_cr12_policy_profile.py", "run_cr12_policy_evaluation.py"):
            path = ROOT / "scripts/environments" / name
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            calls = {n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
                for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, (ast.Attribute, ast.Name))}
            self.assertFalse(calls & forbidden, (name, calls & forbidden))
        source = (ROOT / "scripts/environments/run_cr12_dual_lifecycle_integration.py").read_text(encoding="utf-8")
        self.assertIn("def next_proposals", source)
        self.assertIn("72", source)
        self.assertIn("record_handover_video", (ROOT / "scripts/environments/_cr12_lifecycle_host.py").read_text(encoding="utf-8"))

    def test_new_profile_is_explicit_and_accepted_dual_defaults_remain(self):
        self.assertEqual(hosts.CASE_LIMITS["normal"], (320, 2))
        self.assertEqual(hosts.CASE_LIMITS["cancel_then_reclaim"], (480, 3))
        self.assertEqual(hosts.CASE_LIMITS["dual_normal_staggered"], (420, 2))
        self.assertEqual(hosts.CASE_LIMITS[PROFILE_NAME], (420, 2))
        old = physical.DualFixture(self.directory)
        self.assertEqual(old.host.case, "dual_normal_staggered")
        self.assertEqual(dual_entry.next_proposals(old.host, old.facade.read_current()), ([0, 2], [0, 2]))
        with self.assertRaisesRegex(ValueError, "profile|explicit"):
            Cr12EventPolicyBridgeV1(host=old.host, facade=old.facade,
                actors=(TestActor(), TestActor()), critic=TestCritic())
        old.step()
        self.assertEqual([x["task_id"] for x in old.host.claims], [0, 2])
        self.assertEqual(old.sim.steps, 12)


if __name__ == "__main__":
    unittest.main(verbosity=2)

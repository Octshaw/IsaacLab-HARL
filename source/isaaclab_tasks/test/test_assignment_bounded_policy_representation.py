"""R1 CPU-only semantic oracles using the existing real v2 capture fixture."""
from dataclasses import FrozenInstanceError, replace
import importlib
from pathlib import Path
import sys
import unittest

import torch


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts" / "environments"))
import test_assignment_phase_b2_i1_immutable_policy_evidence_current_projectors_pure as fixture

policy = importlib.import_module(fixture.PACKAGE + ".assignment_bounded_policy_representation")


def identity(snapshot, *, instance="scene-A", taskset="views-A"):
    return policy.ActualPolicyIdentity(
        instance, taskset,
        tuple(policy.EntitySlot(key, i, i) for i, key in enumerate(snapshot.scale_contract["ordered_agent_names"])),
        tuple(policy.EntitySlot(f"{taskset}/view-{i}", i, i) for i in snapshot.scale_contract["ordered_task_ids"]),
        snapshot.identity,
    )


def project(snapshot, capacity=(10, 300), actual=None):
    return policy.project_bounded_policy_observation(
        snapshot=snapshot, actual=identity(snapshot) if actual is None else actual,
        capacity=policy.PolicyCapacity(*capacity),
    )


def block(output, name, *, actor=False):
    layout = output.actor_block_layout if actor else output.critic_block_layout
    row = next(row for row in layout if row.name == name)
    tensor = output.actor_obs if actor else output.semantic_share_obs
    return tensor[..., row.start:row.stop].reshape(*tensor.shape[:-1], *row.shape)


def source_block(snapshot, name, shape):
    row = next(row for row in snapshot.critic_block_layout if row.name == name)
    return snapshot.semantic_share_obs[:, row.start:row.stop].reshape(snapshot.identity.num_envs, *shape)


def custom_snapshot(*, keys, offset=0.0):
    M, N, E = len(keys), 4, 2
    problem = fixture._problem(E=E, M=M, N=N)
    problem["agent_names"] = keys
    problem["viewpoint_pos"] = problem["viewpoint_pos"] + offset
    scale = fixture.SCHEMA.build_event_policy_scale_contract_v2(
        M=M, N=N, ordered_agent_names=keys, ordered_task_ids=tuple(range(N)),
        scene_env_spacing=12.0, sim_dt_seconds=0.01, control_decimation=4,
        episode_time_limit_seconds=40.0,
    )
    publication, domain, _, _ = fixture._publication(E=E, M=M, N=N)
    open_view, _ = fixture._open_view(domain)
    physical = fixture.EVIDENCE.capture_event_policy_physical_problem_evidence_v2(
        assignment_problem=problem, episode_progress_steps=torch.tensor([0, 100]), scale_contract=scale,
    )
    return fixture.EVIDENCE.capture_current_event_policy_evidence_snapshot_v2(
        current_publication=publication, current_open_window_view=open_view,
        physical_evidence=physical, scale_contract=scale,
    )


class BoundedPolicyTests(unittest.TestCase):
    def equal(self, actual, expected):
        self.assertTrue(torch.equal(actual, expected), f"tensor mismatch: {actual.shape}, {expected.shape}")

    def assert_semantics(self, snapshot, output):
        """Independent semantic shapes; compare every real block, not just lengths."""
        M, N, E = snapshot.identity.M, snapshot.identity.N, snapshot.identity.num_envs
        Mc, Nc = output.capacity.M_max, output.capacity.N_max
        shapes = {
            "global_robot_physical_state": (M, 16), "global_robot_lifecycle_state": (M, 5),
            "task_pose": (N, 7), "task_lifecycle_state": (N, 6),
            "failed_pair_state": (M, N), "explicit_physical_feasibility": (M, N),
            "geometric_pair_ranking_cost": (M, N), "robot_workload": (M, 1),
            "episode_physical_progress_fraction": (1,),
        }
        for name, shape in shapes.items():
            target = block(output, name)
            region = (slice(None), *(slice(size) for size in shape))
            self.equal(target[region], source_block(snapshot, name, shape))
            padding = target.clone()
            padding[region] = 0
            self.assertEqual(torch.count_nonzero(padding).item(), 0, name)
        ownership = block(output, "task_ownership")
        old_owner = source_block(snapshot, "task_ownership", (N, M + 1))
        self.equal(ownership[:, :N, :M], old_owner[:, :, :M])
        self.equal(ownership[:, :N, Mc], old_owner[:, :, M])
        self.assertEqual(ownership[:, N:].count_nonzero().item(), 0)
        self.assertEqual(ownership[:, :N, M:Mc].count_nonzero().item(), 0)
        current = block(output, "current_robot_owned_task")
        old_current = source_block(snapshot, "current_robot_owned_task", (M, N + 1))
        self.equal(current[:, :M, :N], old_current[:, :, :N])
        self.equal(current[:, :M, Nc], old_current[:, :, N])
        self.assertEqual(current[:, M:].count_nonzero().item(), 0)
        self.assertEqual(current[:, :M, N:Nc].count_nonzero().item(), 0)
        actor_id = block(output, "actor_robot_identity_one_hot", actor=True)
        self.equal(actor_id[:, :M, :M], torch.eye(M).expand(E, M, M))
        self.assertEqual(actor_id[:, M:].count_nonzero().item(), 0)
        self.assertEqual(actor_id[:, :, M:].count_nonzero().item(), 0)
        self.assertNotIn("actor_robot_identity_one_hot", [row.name for row in output.critic_block_layout])
        for row in output.critic_block_layout:
            expected = block(output, row.name).unsqueeze(1).expand(E, Mc, *row.shape)
            self.equal(block(output, row.name, actor=True), expected)
        self.equal(output.robot_valid, (torch.arange(Mc) < M).expand(E, Mc))
        self.equal(output.task_valid, (torch.arange(Nc) < N).expand(E, Nc))
        self.equal(block(output, "robot_valid"), output.robot_valid.float())
        self.equal(block(output, "task_valid"), output.task_valid.float())
        self.assertEqual(output.actor_obs.shape, (E, Mc, 5 * Mc * Nc + 25 * Mc + 15 * Nc + 1))
        self.assertEqual(output.semantic_share_obs.shape, (E, 5 * Mc * Nc + 24 * Mc + 15 * Nc + 1))
        self.assertEqual(output.actor_obs.device.type, "cpu")
        self.assertIs(output.source_snapshot, snapshot)
        self.assertIs(output.actual.canonical_identity, snapshot.identity)

    def test_t1_historical_m2_n4(self):
        snapshot = fixture._snapshot(M=2, N=4)[0]
        self.assertEqual(snapshot.actor_obs.shape[-1], 145)
        self.assertEqual(snapshot.semantic_share_obs.shape[-1], 143)
        output = project(snapshot)
        self.assert_semantics(snapshot, output)
        self.assertEqual(tuple(t.actual_id for t in output.actual.tasks), (0, 1, 2, 3))
        self.assertEqual((snapshot.identity.M, snapshot.identity.N), (2, 4))

    def test_t2_m3_n50_candidate_capacity(self):
        snapshot = fixture._snapshot(M=3, N=50)[0]
        output = project(snapshot)
        self.assert_semantics(snapshot, output)
        self.assertEqual((output.capacity.actor_dimension, output.capacity.critic_dimension,
                          output.capacity.action_dimension), (19751, 19741, 301))
        self.equal(output.robot_valid.sum(-1), torch.tensor([3, 3]))
        self.equal(output.task_valid.sum(-1), torch.tensor([50, 50]))
        self.assertEqual(block(output, "robot_workload")[0, 1, 0].item(), torch.tensor(1 / 50).item())
        self.assertEqual(block(output, "episode_physical_progress_fraction")[1, 0].item(), torch.tensor(0.1).item())

    def test_t3_second_actual_scale_same_schema(self):
        first = project(fixture._snapshot(M=3, N=50)[0])
        problem = fixture._problem(M=5, N=100)
        problem["viewpoint_pos"] += 24.0
        snapshot = fixture._snapshot(M=5, N=100, problem=problem)[0]
        output = project(snapshot, actual=identity(snapshot, taskset="views-B"))
        self.assert_semantics(snapshot, output)
        self.assertEqual(first.schema_identity, output.schema_identity)
        self.assertEqual(first.actor_obs.shape, output.actor_obs.shape)
        self.equal(output.robot_valid.sum(-1), torch.tensor([5, 5]))
        self.equal(output.task_valid.sum(-1), torch.tensor([100, 100]))
        self.equal(block(output, "task_pose")[:, :100, :3], problem["viewpoint_pos"] / 12)
        self.assertNotEqual(first.actual.mapping_identity, output.actual.mapping_identity)

    def test_t4_full_capacity_has_no_padding(self):
        snapshot = fixture._snapshot(M=10, N=300)[0]
        output = project(snapshot)
        self.assert_semantics(snapshot, output)
        self.assertTrue(output.robot_valid.all().item() and output.task_valid.all().item())
        self.equal(output.actor_obs[..., :-310], snapshot.actor_obs)
        self.equal(output.semantic_share_obs[..., :-310], snapshot.semantic_share_obs)

    def test_t5_owned_unowned_and_current_none_sentinels(self):
        output = project(fixture._snapshot(M=2, N=4)[0])
        owners = block(output, "task_ownership")
        current = block(output, "current_robot_owned_task")
        self.assertEqual(owners[0, 0, 0].item(), 1)
        self.assertEqual(owners[0, 1, 10].item(), 1)
        self.assertEqual(owners[0, 1, 2].item(), 0)
        self.assertEqual(current[0, 0, 0].item(), 1)
        self.assertEqual(current[0, 1, 300].item(), 1)
        self.assertEqual(current[0, 1, 4].item(), 0)
        self.equal(owners[:, :4].sum(-1), torch.ones(2, 4))
        self.equal(current[:, :2].sum(-1), torch.ones(2, 2))

    def test_t6_invalid_slots_have_no_business_state(self):
        output = project(fixture._snapshot(M=2, N=4)[0])
        for name in ("global_robot_physical_state", "global_robot_lifecycle_state", "current_robot_owned_task"):
            self.assertEqual(block(output, name)[:, 2:].count_nonzero().item(), 0, name)
        for name in ("task_pose", "task_lifecycle_state", "task_ownership"):
            self.assertEqual(block(output, name)[:, 4:].count_nonzero().item(), 0, name)
        for name in ("failed_pair_state", "explicit_physical_feasibility", "geometric_pair_ranking_cost"):
            self.assertEqual(block(output, name)[:, 2:].count_nonzero().item(), 0, name)
            self.assertEqual(block(output, name)[:, :, 4:].count_nonzero().item(), 0, name)
        self.assertTrue(output.robot_valid[0, 0].item())  # EXECUTING still exists.
        self.assertTrue(output.task_valid[0, 0].item())  # CLAIMED still exists.
        self.assertTrue(output.task_valid[0, 3].item())  # COMPLETED still exists.

    def test_t7_explicit_identity_stability_and_different_tasksets(self):
        keys = ("robot-z", "robot-2", "robot-a")
        snapshot = custom_snapshot(keys=keys)
        actual = identity(snapshot)
        first, repeated = project(snapshot, actual=actual), project(snapshot, actual=actual)
        self.assertEqual(first.actual.mapping_identity, repeated.actual.mapping_identity)
        self.equal(first.actor_obs, repeated.actor_obs)
        next_capture = custom_snapshot(keys=keys, offset=6)
        next_identity = identity(next_capture)
        self.assertEqual(actual.mapping_identity, next_identity.mapping_identity)
        other = project(next_capture, actual=identity(next_capture, instance="scene-B", taskset="views-B"))
        self.assertNotEqual(first.actual.mapping_identity, other.actual.mapping_identity)
        self.assertEqual(first.actual.tasks[0].actual_id, other.actual.tasks[0].actual_id)
        self.assertFalse(torch.equal(block(first, "task_pose"), block(other, "task_pose")))
        self.assertEqual(tuple(r.external_key for r in first.actual.robots), keys)
        self.assertEqual(tuple(r.slot for r in first.actual.robots), (0, 1, 2))
        self.assert_semantics(snapshot, first)
        with self.assertRaises(FrozenInstanceError):
            actual.robots = tuple(reversed(actual.robots))

    def test_t8_representation_errors_fail_without_clipping(self):
        snapshot = fixture._snapshot(M=2, N=4)[0]
        actual = identity(snapshot)
        error = policy.BoundedPolicyRepresentationError
        for capacity in ((1, 4), (2, 3)):
            with self.subTest(capacity=capacity), self.assertRaisesRegex(error, "capacity mismatch"):
                project(snapshot, capacity)
        for changes in (
            {"tasks": (actual.tasks[0], replace(actual.tasks[1], actual_id=0), *actual.tasks[2:])},
            {"robots": (actual.robots[0], replace(actual.robots[1], external_key=actual.robots[0].external_key))},
            {"tasks": (replace(actual.tasks[0], slot=1), *actual.tasks[1:])},
        ):
            with self.subTest(changes=changes), self.assertRaises(error):
                replace(actual, **changes)
        wrong_names = replace(actual, robots=tuple(replace(r, external_key=f"other-{r.actual_id}") for r in actual.robots))
        with self.assertRaisesRegex(error, "external robot keys"):
            project(snapshot, actual=wrong_names)
        with self.assertRaisesRegex(error, "canonical source identity"):
            project(fixture._snapshot(M=2, N=4)[0], actual=actual)
        # Test-only corruption of an otherwise real sealed source, never production bypass.
        broken = fixture._snapshot(M=2, N=4)[0]
        rows = broken.critic_block_layout
        object.__setattr__(broken, "_critic_block_layout", (replace(rows[0], stop=rows[0].stop + 1), *rows[1:]))
        with self.assertRaisesRegex(error, "block layout/shape"):
            project(broken)
        broken = fixture._snapshot(M=2, N=4)[0]
        object.__setattr__(broken, "_actor_obs", broken.actor_obs[..., :-1])
        with self.assertRaisesRegex(error, "tensor shape"):
            project(broken)

    def test_t9_canonical_inputs_and_returned_tensors_are_isolated(self):
        problem = fixture._problem(M=2, N=4)
        tensors = fixture._state_tensors(M=2, N=4)
        snapshot, publication, open_view, *_ = fixture._snapshot(M=2, N=4, problem=problem, tensors=tensors)
        fields = ("actor_obs", "semantic_share_obs", "task_state", "robot_state", "ownership",
                  "current_owned_task_id", "cumulative_failed_pairs", "completion_count")
        before = {name: getattr(snapshot, name).clone() for name in fields}
        before_problem = {name: value.clone() for name, value in problem.items() if isinstance(value, torch.Tensor)}
        before_states = [value.clone() for value in tensors]
        original_identity, original_scale = snapshot.identity, snapshot.scale_contract
        output = project(snapshot)
        for name, old in before.items():
            self.equal(getattr(snapshot, name), old)
        for name, old in before_problem.items():
            self.equal(problem[name], old)
        for value, old in zip(tensors, before_states):
            self.equal(value, old)
        self.assertIs(snapshot.identity, original_identity)
        self.assertIs(snapshot.scale_contract, original_scale)
        self.assertEqual(snapshot.scale_contract["ordered_task_ids"], (0, 1, 2, 3))
        snapshot.validate_current(current_publication=publication, current_open_window_view=open_view)
        for name in ("actor_obs", "semantic_share_obs", "robot_valid", "task_valid"):
            old = getattr(output, name)
            getattr(output, name).zero_()
            self.equal(getattr(output, name), old)

    def test_t10_other_capacities_are_parameter_driven(self):
        snapshot = fixture._snapshot(M=2, N=4)[0]
        small = project(snapshot, (4, 7))
        exact = project(snapshot, (2, 4))
        self.assert_semantics(snapshot, small)
        self.assert_semantics(snapshot, exact)
        self.assertEqual(exact.actor_obs.shape[-1], 151)
        self.assertEqual(exact.semantic_share_obs.shape[-1], 149)
        self.assertNotEqual(small.schema_identity, exact.schema_identity)
        self.assertEqual(small.actual.mapping_identity, exact.actual.mapping_identity)


if __name__ == "__main__":
    unittest.main(verbosity=2)

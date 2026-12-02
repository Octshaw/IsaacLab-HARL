"""Real bounded Actor, Claim transaction and Collector over synthetic physical D12s."""
from dataclasses import replace
from functools import partial
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from test_cr12_unified_capacity_training import CPUHost, ROOT
from _cr12_bounded_training_config import TrainingConfig
import _cr12_multi_robot_bridge as bridge_module
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_checkpoint import BoundedOptimizationState
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_history import ActorHistoryKind
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from run_cr12_native_bounded_training import _optimize


def collect_cpu_windows(tmp_path, monkeypatch, provider, windows, inspect, *, route_check=None):
    cfg = replace(TrainingConfig.read(ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json'),
                  rollout=windows, checkpoint_output=None)
    contract = cfg.contract()
    contract.training_capacity = PolicyCapacity(*cfg.capacity)
    host = CPUHost(None, tmp_path, contract, {})
    monkeypatch.setattr(bridge_module, 'MultiRobotLifecycleBridge',
                        partial(bridge_module.MultiRobotLifecycleBridge, spatial_allocation=provider,
                                route_proposal_conflict=route_check))

    class CollectionVerified(Exception):
        pass

    def inspect_before_optimization(state, **kwargs):
        history = state.active_rollout.history
        assert history.full and len(history.records) == windows
        assert np.allclose(history.critic_buffer.rewards[:, 0, 0], -0.0004)
        inspect(history, host)
        raise CollectionVerified

    monkeypatch.setattr(BoundedOptimizationState, 'update', inspect_before_optimization)
    try:
        with pytest.raises(CollectionVerified):
            _optimize(host, None, 'R3_CPU_ONLY', cfg)
    finally:
        if hasattr(host, 'fixture'):
            host.fixture.close()


class ScriptedOccupancy:
    """Synthetic spatial evidence isolates changing legality from execution physics.

    The first two vehicles' proposals compete at OPEN 1. At the second OPEN
    their owner temporarily occupies every alternative for the unbound vehicle.
    At the third it has cleared all but the original contested station.
    """

    def snapshot(self, samples, current_tasks):
        blocked = np.zeros((3, 50), dtype=bool)
        reasons = {}
        for robot in (0, 1):
            owner = 1 - robot
            if current_tasks[robot] is None and current_tasks[owner] is not None:
                tasks = range(50) if samples[0]['clock'][0] < 27 else ((12, 37)[robot],)
                for task in tasks:
                    blocked[robot, task] = True
                    reasons[robot, task] = ((owner, 'actual'),)
        return SimpleNamespace(blocked=blocked, reasons=reasons)

    def conflicts(self, robot, task, peer, other_task):
        return {(robot, task), (peer, other_task)} == {(0, 12), (1, 37)}


def test_route_loser_keeps_actor_sample_and_cannot_block_later_proposal(tmp_path, monkeypatch):
    """Three real stochastic proposals, controlled conflict witnesses, synthetic feedback."""
    calls = []
    rejected = []

    class Occupancy:
        def snapshot(self, samples, current_tasks):
            return SimpleNamespace(blocked=np.zeros((3, 50), dtype=bool), reasons={})

        def conflicts(self, robot, task, peer, peer_task):
            # The last proposal would conflict only with the rejected proposal.
            return (peer, peer_task) in rejected

    def route_check(robot, task, accepted, *, source_clock):
        assert len(source_clock) == 2
        calls.append((robot, task, accepted))
        if len(calls) == 2:
            rejected.append((robot, task))
            return dict(reason='synthetic_route_conflict', blocker=accepted[0][0])

    def inspect(history, host):
        bridge = host.fixture.bridge
        first, second, third = bridge.decisions
        early, loser, late = (row[0] for row in calls[:3])
        assert calls[1][2] == calls[2][2] == ((early, first['raw'][0][early]),)
        assert first['resolution']['interpretations'][0][loser] == 'ROUTE_CONFLICT_LOSER'
        assert first['effective'][0][loser] == -1 and first['bindings'][loser] is None
        assert first['bindings'][late]['task_id'] == first['raw'][0][late]
        assert first['route_arbitration']['rejections'][str(loser)]['evidence']['blocker'] == early
        accepted = bridge.decisions[1]['bindings'][loser]
        assert accepted and accepted['task_id'] == second['raw'][0][loser]
        assert second['decision_valid'][0][loser] and second['route_arbitration']['proposals_checked'] == 1
        assert third['route_arbitration']['proposals_checked'] == 0
        assert bridge.counts['bind_count'] == 3 and not bridge.current().lifecycle_state.cumulative_failed_pairs.any()
        sample = history.records[0].effective.resolver_result.receipt.sample
        kept = history.actor_storages[loser].selected_samples()
        assert kept['rollout_slot'].tolist() == [0, 1]
        assert kept['action_ids'][0].item() == first['raw'][0][loser]
        assert kept['action_logprobs'][0].item() == sample.behavior_logprob[0, loser].item()
        assert torch.equal(kept['available_actions'][0].bool(), sample.historical_capacity_mask[0, loser])
        assert kept['available_actions'][:, first['raw'][0][loser]].all()
        old = sample.decision.actual_decision.evidence_snapshot.physical_evidence.route_conflicts
        with pytest.raises(RuntimeError, match='original common pre-Claim OPEN'):
            old(0, loser, first['raw'][0][loser], ())

    collect_cpu_windows(tmp_path, monkeypatch, Occupancy(), 3, inspect, route_check=route_check)


def test_spatial_loser_raw_mask_logprob_and_forced_wait_in_bounded_collector(tmp_path, monkeypatch):
    def inspect(history, host):
        first, waiting, restored = history.records
        assert len({row.behavior_policy_version for row in history.records}) == 1
        assert all(row.reward.ledger_receipt.team_reward == pytest.approx(-0.0004) for row in history.records)
        assert all(row.terminal_correlation.records == (None,) for row in history.records)
        receipt = first.effective.resolver_result.receipt
        actions = receipt.resolver_raw_actual[0].tolist()
        assert all(0 <= action < 50 for action in actions)
        assert len(set(actions)) == 3
        row = host.fixture.bridge.decisions[0]
        losers = [r for r in (0, 1) if not row['resolution']['winner_mask'][0][r]]
        assert len(losers) == 1
        loser = losers[0]
        assert row['resolution']['interpretations'][0][loser] == 'SPATIAL_CONFLICT_LOSER'
        assert row['bindings'][loser] is None
        assert row['effective'][0][loser] == -1
        for winner in {0, 1, 2} - {loser}:
            assert row['effective'][0][winner] == actions[winner]
            assert row['bindings'][winner]['task_id'] == actions[winner]
        assert row['raw'][0] == actions
        start_sample = receipt.sample
        actor = history.actor_storages[loser]
        selected = actor.selected_samples()
        assert actor.sample_present.flatten().tolist() == [True, False, True]
        assert actor.sample_kinds.flatten()[0] == ActorHistoryKind.ACTIVE_TASK
        assert actor.sample_kinds.flatten()[1] == ActorHistoryKind.FORCED_NOOP
        assert selected['rollout_slot'].tolist() == [0, 2]
        assert selected['action_ids'][0].item() == actions[loser]
        assert selected['action_logprobs'][0].item() == start_sample.behavior_logprob[0, loser].item()
        assert torch.equal(selected['available_actions'][0].bool(), start_sample.historical_capacity_mask[0, loser])
        assert selected['available_actions'][0, actions[loser]]
        assert not selected['available_actions'][1, actions[loser]]
        wait_sample = waiting.effective.resolver_result.receipt.sample
        assert not wait_sample.decision.decision_valid_mask.any()
        assert not wait_sample.historical_capacity_mask[0, loser, :300].any()
        wait_open = host.fixture.bridge.decisions[1]
        assert wait_open['bindings'][loser] is None
        status = wait_open['spatial_allocation']
        assert not status['needs_clearance']
        assert status['rows'][loser]['kind'] == 'SPATIALLY_BLOCKED'
        assert status['rows'][loser]['base_count'] > 1
        assert status['rows'][loser]['selectable_count'] == 0
        assert status['rows'][loser]['blocked']
        assert all(history.actor_storages[r].sample_kinds.flatten()[1] == ActorHistoryKind.FORCED_CONTINUE
                   for r in {0, 1, 2} - {loser})
        assert all(not s.sample_present.any() for s in history.actor_storages[3:])
        assert restored.effective.resolver_result.receipt.sample.decision.decision_valid_mask[0, loser]
        assert not host.fixture.bridge.current().lifecycle_state.cumulative_failed_pairs.any()

    collect_cpu_windows(tmp_path, monkeypatch, ScriptedOccupancy(), 3, inspect)


def test_all_unbound_blocked_records_unmet_demand_without_false_episode_terminal(tmp_path, monkeypatch):
    class Occupancy:
        def snapshot(self, samples, current_tasks):
            # The next physical boundary supplies fresh, cleared peer poses in this fixture.
            blocked = np.full((3, 50), samples[0]['clock'][0] == 1)
            reasons = {(r,t): (((r+1) % 3, 'actual'),) for r,t in zip(*blocked.nonzero())}
            return SimpleNamespace(blocked=blocked, reasons=reasons)

        def conflicts(self, robot, task, peer, other_task):
            return False

    def inspect(history, host):
        demanded, reopened = host.fixture.bridge.decisions
        status = demanded['spatial_allocation']
        assert status['needs_clearance']
        assert [r['base_count'] for r in status['rows']] == [28, 37, 49]
        assert all(r['kind'] == 'SPATIALLY_BLOCKED' and r['blocked'] for r in status['rows'])
        assert demanded['bindings'] == [None, None, None]
        assert not reopened['spatial_allocation']['needs_clearance']
        assert np.asarray(reopened['decision_valid']).sum() == 3
        assert all(s.sample_present.flatten().tolist() == [False, True] for s in history.actor_storages[:3])
        assert all(row.terminal_correlation.records == (None,) for row in history.records)

    collect_cpu_windows(tmp_path, monkeypatch, Occupancy(), 2, inspect)


@pytest.fixture
def composed_spatial_scenario(monkeypatch):
    import test_cr12_layout_b_integration as layout
    from test_cr12_carrier_motion_runtime import cpu_usd
    from _cr12_multi_robot_scene import author_mounted_scene
    from _cr12_spatial_allocation import CR12SpatialAllocation

    cfg = TrainingConfig.read(ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json')
    scene = cfg.contract().load_scenario()
    _, _, Usd, _, _ = cpu_usd()
    team = author_mounted_scene(Usd.Stage.CreateInMemory(), scenario=scene)
    provider = CR12SpatialAllocation(scene, team)
    original_samples = layout.Fixture.samples

    def initial_station_feedback(fixture, step):
        samples = original_samples(fixture, step)
        for row in samples:
            # Synthetic stationary Carrier/AGV start, composed mesh geometry, no Physics.
            row['carrier']['pose'] = row['body_poses']['agv']
        return samples

    monkeypatch.setattr(layout.Fixture, 'samples', initial_station_feedback)
    return scene, provider


def test_composed_station_geometry_rejects_r1_pair_and_actor_reselects(tmp_path, monkeypatch, composed_spatial_scenario):
    scene, provider = composed_spatial_scenario

    def inspect(history, host):
        first, second = host.fixture.bridge.decisions
        assert first['raw'] == [[12, 37, 16]]
        assert first['resolution']['interpretations'][0].count('SPATIAL_CONFLICT_LOSER') == 1
        assert first['spatial_allocation']['rows'][1]['conflicting_winners'] == [dict(robot=0, task=12)]
        assert first['effective'] == [[12, -1, 16]]
        assert len([b for b in first['bindings'] if b]) == 2
        assert all(row['selectable_count'] > 0 for row in first['spatial_allocation']['rows'])
        next_row = second['spatial_allocation']['rows'][1]
        assert 0 < next_row['selectable_count'] < next_row['base_count']
        assert (0, 'accepted_station') in next_row['blocked']['37']
        alternate = second['raw'][0][1]
        assert 0 <= alternate < 50 and alternate != 37
        assert second['effective'][0] == [12, alternate, 16]
        assert not provider.conflicts(1, alternate, 0, 12)
        assert not provider.conflicts(1, alternate, 2, 16)
        actor = history.actor_storages[1].selected_samples()
        assert actor['action_ids'].flatten().tolist() == [37, alternate]
        assert actor['available_actions'][:, 37].tolist() == [1., 0.]

    collect_cpu_windows(tmp_path, monkeypatch, provider, 2, inspect)


def test_compatible_three_proposal_cpu_replay_in_one_claim_transaction(composed_spatial_scenario):
    import test_cr12_layout_b_integration as layout

    scene, provider = composed_spatial_scenario
    fixture = layout.Fixture(scenario=scene, build_bridge=False)
    proposals = [12, 33, 16]
    try:
        bridge = bridge_module.MultiRobotLifecycleBridge(
            run_instance_id='S5_R3_COMPATIBLE_CPU_EXTERNAL_REPLAY', problem_provider=scene.assignment_problem,
            camera_team=fixture.team, on_new_binding=lambda *args: None,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.,
            scenario=scene, proposal_method='bounded_happo', spatial_allocation=provider)
        fixture.bridge = bridge
        # Select the prepared-domain adapter and inject external proposals only in
        # the CPU fixture. No policy sample, logprob or learning collector is created.
        bridge.solver = SimpleNamespace(solve=lambda problem: torch.tensor([proposals]),
                                        identity=lambda: {'method':'CPU_EXTERNAL_REPLAY'}, last_call=None)
        fixture.block()
        row, = bridge.decisions
        assert row['method'] == 'CPU_EXTERNAL_REPLAY' and bridge.collection is None
        assert row['resolution']['winner_mask'] == [[True, True, True]]
        assert row['raw'] == row['effective'] == [proposals]
        assert [b['task_id'] for b in row['bindings']] == proposals
        assert bridge.counts['claim_batches'] == 1 and bridge.counts['bind_count'] == 3
        assert not bridge.current().lifecycle_state.cumulative_failed_pairs.any()
    finally:
        fixture.close()


@pytest.mark.parametrize("blocker", ["parked_base", "departing", "arm_only", "moving_base"])
def test_cpu_open_after_unserved_idle_window(tmp_path, monkeypatch, blocker):
    """Exercise the live OPEN gate following an actual collected all-idle window.

    Synthetic shapes/stations put each required station at the next robot's
    measured footprint. The underlying scene/learner supplies base eligibility.
    """
    import test_cr12_layout_b_integration as layout
    from _cr12_multi_robot_runtime import MultiRobotRuntime, ReferenceFailure
    from _cr12_spatial_allocation import CR12SpatialAllocation
    from _cr12_task_station_planar_contract import RESPONSE_LIMITS

    cfg = TrainingConfig.read(ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json')
    scene = cfg.contract().load_scenario()
    stations = []
    for r in range(3):
        station = list(scene.initial_station((r + 1) % 3))
        if blocker == 'arm_only':
            station[0] += 1.
        stations.append(station)
    synthetic = SimpleNamespace(robot_count=3, task_count=50, legal_tasks=scene.legal_tasks,
                                station=lambda r,t: stations[r])
    colliders = [dict(body=name, local_bbox_min=[-.1]*3, local_bbox_max=[.1]*3)
                 for name in ('agv', 'link_6')]
    provider = CR12SpatialAllocation(synthetic, dict(robots=[dict(info=dict(colliders=colliders))]*3))
    original_samples = layout.Fixture.samples

    def samples_at_rest(fixture, step):
        samples = original_samples(fixture, step)
        for r, row in enumerate(samples):
            row['carrier']['pose'] = row['body_poses']['agv']
            row['carrier']['link_velocity_w'] = np.zeros(6)
            row['body_link_velocity_w'] = np.zeros((7, 6))
            if blocker == 'moving_base' and r == 1:
                row['body_link_velocity_w'][0, 0] = 2 * RESPONSE_LIMITS['parking_linear_mps']
            arm = row['body_poses']['agv'].copy()
            arm[0, 3] += 1.
            row['body_poses']['link_6'] = arm
        return samples

    monkeypatch.setattr(layout.Fixture, 'samples', samples_at_rest)

    def inspect(history, host):
        bridge = host.fixture.bridge
        assert len(bridge.decisions) == 1 and len(bridge.blocks[0]['intervals']) == 12
        assert bridge.decisions[0]['spatial_allocation']['needs_clearance']
        assert not history.records[0].next_decision.decision_valid_mask.any()
        assert bridge.counts['bind_count'] == 0 and not bridge.finished

        episode = SimpleNamespace(bridge=bridge, current=history.records[0].next_decision)
        gate = SimpleNamespace(active=False, permit=False, stopped=lambda: False, serviced_clock=bridge._last_step)
        runtime = MultiRobotRuntime.__new__(MultiRobotRuntime)
        runtime.current_boundary_handoff = gate
        runtime.spatial_allocation = provider
        runtime.bridge = bridge
        runtime.bounded_episode = episode
        runtime.bounded_parked = True
        runtime._idle_stamp = runtime.native_clock = lambda: bridge._last_step
        events = []
        runtime.event = lambda event, **kwargs: events.append((event,kwargs))
        runtime.slots = [SimpleNamespace(sample=s, binding=None, needs_arm=False, source_valid=True, phase='IDLE_MAINTENANCE')
                         for s in host.fixture.samples(bridge._last_step)]
        if blocker == 'departing':
            runtime.slots[0].phase = 'DEPARTING'
        runtime._begin_block = lambda: events.append(('begin', {}))
        runtime._dispatch_waiting = lambda: events.append(('dispatch', {}))
        if blocker == 'parked_base':
            with pytest.raises(ReferenceFailure) as exc:
                runtime.open_bounded_d12(episode)
            assert exc.value.category == 'SPATIAL_CLEARANCE_UNAVAILABLE'
            assert len(events) == 1 and events[0][0] == 'spatial_clearance_unavailable'
            assert len(events[0][1]['unmet_requests']) == 114
            assert all(v['blocking_robots'] == [(v['robot']+1)%3] for v in events[0][1]['unmet_requests'])
            assert runtime.bounded_parked and not gate.permit
        else:
            runtime.open_bounded_d12(episode)
            assert [e for e,_ in events] == ['begin','dispatch'] and gate.permit
        assert not bridge.finished and not bridge.births
        assert bridge.counts['terminal_ack_count'] == bridge.counts['completion_count'] == 0

    collect_cpu_windows(tmp_path, monkeypatch, provider, 1, inspect)

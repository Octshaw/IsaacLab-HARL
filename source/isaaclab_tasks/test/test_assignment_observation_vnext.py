"""Check the scoped vNext inputs through the canonical CPU decision and terminal paths."""
import importlib
from pathlib import Path
import sys
from unittest.mock import patch

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_assignment_bounded_policy_history as history_fixture

r2 = history_fixture.r2
r1 = r2.r1
vn = importlib.import_module(r2.f.PACKAGE + ".assignment_observation_vnext")
returns = importlib.import_module(r2.f.PACKAGE + ".assignment_bounded_policy_returns")


def features(e, m, n):
    return dict(center=torch.tensor([[2., 4., 6.]]).expand(e, -1),
                station_xy=torch.ones(e, m, n, 2) * 6,
                reserved_station=torch.zeros(e, m, 3), start_disk=torch.arange(e*m*(m-1)).reshape(e,m,m-1),
                spatial_blocked=torch.zeros(e, m, n, dtype=torch.bool),
                execution_phase=torch.zeros(e, m, dtype=torch.int64), remaining_time=torch.zeros(e, m, 2),
                remaining_time_valid=torch.ones(e, m, 2, dtype=torch.bool),
                current_wait_duration=torch.zeros(e, m), nominal=torch.ones(e, m, n, 2)*vn.TIME_S,
                nominal_valid=torch.ones(e, m, n, 2, dtype=torch.bool), target_gaps=torch.ones(e, m, n, 3))


def lift(snapshot, data, instance, cap):
    bundle = r2.i2.seal_current_event_policy_decision_bundle_v2(evidence_snapshot=snapshot)
    actual = r1.identity(snapshot, instance=instance, taskset=instance + "/tasks")
    obs = r1.policy.project_bounded_policy_observation(snapshot=snapshot, actual=actual, capacity=cap,
                                                       vnext_inputs=(bundle, data))
    return r2.actions.lift_bounded_policy_decision(observation=obs, decision=bundle)


def test_schema_rows_padding_validity_and_physical_scale():
    snap = r2.f._snapshot(E=2,M=3,N=4)[0]
    cap = r1.policy.PolicyCapacity(10,300,True)
    data = features(2,3,4)
    data["nominal"][...,1] = float("nan")
    data["nominal_valid"][...,1] = False
    data["target_gaps"][:,1,:,2] = -4.
    obs = lift(snap,data,"s",cap).observation
    assert (obs.actor_obs.shape,obs.semantic_share_obs.shape) == ((2,10,16951),(2,19941))
    common = r1.block(obs,"robot_physical_state")
    torch.testing.assert_close(common[:,:3,:3], (snap.physical_evidence.base_pos-data["center"][:,None])/4)
    assert not common[:,3:].any()
    assert not r1.block(obs,"reserved_station").any()
    owner = r1.block(obs,"task_owner")
    assert torch.equal(owner[:,:4,-1].bool(),snap.ownership==-1)
    assert not owner[:,4:].any()
    assert torch.equal(r1.block(obs,"start_disk")[:,:3,:2],data["start_disk"]/4)
    assert not r1.block(obs,"start_disk")[:,:3,2:].any()
    x = r1.block(obs,"local_candidates",actor=True)
    legal = x[:,:3,:4,9].bool()
    assert legal.any()
    assert not x[:,3:].any() and not x[:,:,4:].any()
    assert torch.all(x[:,:3,:4,2][legal] == 1)
    assert torch.all(x[:,:3,:4,3] == 0) and torch.all(x[:,:3,:4,5] == 0)
    torch.testing.assert_close(x[:,1,:4,8], -legal[:,1].float())
    assert not torch.isnan(x).any()
    assert not any(r.name=="local_candidates" for r in obs.critic_block_layout)


class VNextStream(history_fixture.CpuStream):
    def capture(self):
        canonical = super().capture().observation.source_snapshot
        return lift(canonical, features(1,self.M,self.N), self.name, r1.policy.PolicyCapacity(4,8,True))


def test_timeout_uses_old_post_values_through_harl_buffer():
    from harl.common.valuenorm import ValueNorm
    s = VNextStream(2,4,"old")
    models = r2.models_api.build_bounded_policy_models(observation=s.current.observation,
        model_args=r2.profiles.Cr12LearningProfileV1().model_args(),device=torch.device("cpu"))
    start = s.current.observation
    store = history_fixture.collector(s.current,1,"old")
    rollout = returns.BoundedLearningRollout(history=store,models=models,value_normalizer=ValueNorm(1))
    sidecar = history_fixture.i4.SIDECAR
    capture = sidecar.capture_pre_reset_critic_physical_snapshot_v2
    terminal_data = features(1,2,4)
    terminal_data["start_disk"].fill_(12.)
    with patch.object(sidecar,"capture_pre_reset_critic_physical_snapshot_v2",
                      side_effect=lambda **kw:capture(**kw,vnext_features=terminal_data)):
        effective = s.step(models,raw=8,timeout=True)
    new = VNextStream(2,4,"new")
    reward = history_fixture.history.capture_bounded_reward_evidence(effective=effective,
        fixture_reward=torch.zeros(1,1),fixture_id="cpu-timeout")
    rollout.append(effective=effective,reward=reward,next_decision=new.current,next_source_namespace="new")
    rollout.freeze_returns()
    key, mapping, obs, value = rollout.timeout_evidence[0]
    assert mapping == start.actual.mapping_identity
    row = next(r for r in start.critic_block_layout if r.name=="start_disk")
    old_start = obs[0,row.start:row.stop].reshape(4,3)
    assert old_start[0,0] == 3 and old_start[1,0] == 3
    assert torch.isfinite(value).all() and not torch.equal(obs,new.current.observation.semantic_share_obs)


def test_vnext_checkpoint_round_trip_after_real_cpu_update(tmp_path):
    import test_assignment_bounded_policy_checkpoint as checkpoints
    stream = VNextStream(2,4,"update-domain")
    state = checkpoints.state_for(stream,K=4)
    owner = state.begin_rollout(checkpoints.history_for(state,stream))
    for reward in (.1,.3,-.2,.25):
        checkpoints.r3b.record(owner,stream,reward=reward)
    state.update(repository_head=checkpoints.r3b.HEAD,update_id="vnext-cpu-contract")
    state.save(tmp_path,kind=checkpoints.api.OPTIMIZATION_STATE)
    next_domain = VNextStream(2,4,"restart-domain")
    restored = checkpoints.state_for(next_domain,K=4)
    restored.load(tmp_path)
    assert restored.metadata["consumed_d12"] == 4
    assert sum(restored.actor_steps.values()) > 0 and restored.critic_steps == state.critic_steps
    assert restored.semantic_config["observation"]["phase"] == vn.PHASES
    assert restored.models.schema_identity == state.models.schema_identity
    # Both frozen policies see the identical new-domain OPEN after the round trip.
    before = r2.sample(state.models, next_domain.current, deterministic=True)
    after = r2.sample(restored.models, next_domain.current, deterministic=True)
    assert torch.equal(before.policy_raw_capacity, after.policy_raw_capacity)
    legacy = history_fixture.CpuStream(2,4,"legacy").current
    with pytest.raises(ValueError, match="capacity/schema identity mismatch"):
        r2.sample(restored.models, legacy, deterministic=True)

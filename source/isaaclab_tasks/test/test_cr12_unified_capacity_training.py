"""Two CPU processes exercise the production learner with synthetic CR12 feedback."""
import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import tempfile
import sys
from unittest.mock import patch

import pytest
from types import SimpleNamespace

import psutil
import torch
import test_cr12_layout_b_integration as layout
from _cr12_bounded_continuous_training import BoundedTrainingEpisode
from _cr12_bounded_training_config import DEVELOPMENT, PILOT, TrainingConfig
from _cr12_layout_b_scenario import CONFIG_PATH
from _cr12_native_bounded_training import NativeTrainingHost
from _cr12_scan_task_input import EXECUTION_SCHEMA
from _cr12_shared_task_scenario import scenario_from_identity
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_checkpoint import BoundedOptimizationState
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_optimization_checkpoint import export_value_normalizer_checkpoint_state
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from run_cr12_native_bounded_training import optimize

ROOT = layout.ROOT


def execution_fixture(path):
    doc = json.loads(CONFIG_PATH.read_bytes())
    pairs = [(0, 0), (0, 4), (1, 1), (1, 5), (2, 2), (2, 6)]
    value = dict(schema=EXECUTION_SCHEMA, taskset_sha256=doc['task_source']['taskset_sha256'],
                 scene_ref=doc['registration']['scene_ref'], pair_semantics='complete_allowed_set',
                 feasibility_source='SYNTHETIC_CPU_FIXTURE_ONLY', ordered_robot_ids=['cr12_0','cr12_1','cr12_2'],
                 pairs=[dict(robot_id=r, task_id=t, station_frame='WORLD / AGV link origin',
                             station_source='CPU fixture', station_xyzyaw=doc['tasks'][t]['station_xyzyaw'])
                        for r,t in pairs])
    path.write_text(json.dumps(value), encoding='utf8')


class CPUHost(NativeTrainingHost):
    def start_episode(self):
        scene = self.contract.load_scenario()
        if scene.robot_count == 3:
            fixture = layout.Fixture(scenario=scene, build_bridge=False)
        else:
            fixture = layout.old.SharedCameraFixture(scenario=scene, build_bridge=False)
        self.fixture = fixture
        assert fixture.bridge is None
        # Match the production bridge namespace before its authority or ledger opens.
        from _cr12_multi_robot_bridge import MultiRobotLifecycleBridge
        bridge = MultiRobotLifecycleBridge(run_instance_id=f'cpu-{self.attempt.name}-{len(self.stages)}',
            problem_provider=scene.assignment_problem, camera_team=fixture.team, on_new_binding=lambda *args: None,
            camera_config=SimpleNamespace(near_m=.01, far_m=10., horizontal_fov_deg=60.), arm_reach_m=3.,
            scenario=scene, proposal_method='bounded_happo',
            episode_horizon=self.contract.training_horizon)
        assert bridge.collection is None and bridge.probe_collection is None and bridge.solver is None
        fixture.bridge = bridge
        ep = BoundedTrainingEpisode(bridge, capacity=self.contract.training_capacity,
            taskset_id=self.contract.training_taskset_id, samples=fixture.samples(1))
        assert bridge.solver is ep and bridge.collection is ep
        self.resources = {'runtime': SimpleNamespace(open_bounded_d12=self.block, clock=self.stamp)}
        self.stages.append(dict(namespace=ep.namespace, scenario=scene.identity(),
                                taskset=ep.taskset_id, source='synthetic physical feedback'))
        self.last_boundary = self.stamp()
        return ep

    def block(self, episode):
        f = self.fixture
        if f.scenario.robot_count == 3:
            f.block()
        else:
            f.begin()
            f.intervals()
            f.finish()
        receipt = episode.completed[0].resolver_result.receipt
        s = receipt.sample
        assert not s.decision.decision_valid_mask[:, f.scenario.robot_count:].any()
        assert not s.historical_capacity_mask[:, :f.scenario.robot_count, f.scenario.task_count:-1].any()
        raw = receipt.resolver_raw_actual
        assert ((raw >= 0) & (raw <= f.scenario.task_count)).all()
        assert len(f.bridge.blocks[-1]['intervals']) == 12

    def stamp(self):
        return (self.fixture.bridge.run_instance_id, self.fixture.bridge._last_step)

    def pump_to_pause(self):
        pass  # block() returns only after the production bridge finishes all 12 intervals.


def assert_tree_equal(live, saved):
    if isinstance(saved, torch.Tensor):
        assert live.dtype == saved.dtype and torch.equal(live, saved)
    elif isinstance(saved, dict):
        assert live.keys() == saved.keys()
        for key, value in saved.items():
            assert_tree_equal(live[key], value)
    elif isinstance(saved, (list, tuple)):
        assert len(live) == len(saved)
        for value, expected in zip(live, saved):
            assert_tree_equal(value, expected)
    else:
        assert live == saved


def audit_restore(state, path):
    saved = state.validate(path)
    parts = state._components()
    for kind, records in [('actor_modules', saved.actor_states), ('actor_optimizers', saved.actor_optimizer_states)]:
        assert len(records) == 10
        for (slot, module), (name, expected) in zip(parts[kind], records):
            assert slot == name
            assert_tree_equal(module.state_dict(), expected)
    assert_tree_equal(parts['critic_module'].state_dict(), saved.critic_state)
    assert_tree_equal(parts['critic_optimizer'].state_dict(), saved.critic_optimizer_state)
    assert_tree_equal(export_value_normalizer_checkpoint_state(state.value_normalizer), saved.value_normalizer_state)
    assert_tree_equal(state.state_dict(), saved.continuation_state)
    assert state.progression.state == saved.progression
    assert [bool(x['state']) for _, x in saved.actor_optimizer_states] == [True]*3 + [False]*7


def run_worker(directory, resume):
    actual = PILOT if resume else DEVELOPMENT
    config = replace(TrainingConfig.read(actual), capacity=[10,300], horizon=120, rollout=2, updates=1,
                     checkpoint_input=str(directory/'A/checkpoint_1') if resume else None,
                     mode='resume' if resume else 'fresh', checkpoint_output=None if resume else '.',
                     execution_file=None if resume else str(directory/'pairs.json'))
    contract = config.contract()
    contract.training_capacity = PolicyCapacity(*config.capacity)
    attempt = directory/('B' if resume else 'A')
    attempt.mkdir()
    host = CPUHost(None, attempt, contract, {})
    head = subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip()
    if resume:
        load = BoundedOptimizationState.load
        def checked_load(state, path):
            assert not host.stages
            result = load(state, path)
            audit_restore(state, path)
            return result
        with patch.object(BoundedOptimizationState, 'load', checked_load):
            optimize(host, None, head, config)
    else:
        optimize(host, None, head, config)
    host.fixture.close()
    mem = psutil.Process().memory_info()
    (attempt/'process.json').write_text(json.dumps(dict(pid=os.getpid(), peak_working_set=mem.peak_wset
        if hasattr(mem,'peak_wset') else None, rss_at_end=mem.rss)), encoding='utf8')


def run_pair(directory):
    execution_fixture(directory/'pairs.json')
    for mode in ('A','B'):
        subprocess.run([sys.executable,'-B','-X','utf8',__file__,str(directory),mode],check=True,cwd=ROOT)
    a,b = [json.loads((directory/m/'training.json').read_bytes()) for m in ('A','B')]
    for i,record in enumerate((a,b),1):
        model = record['learner']
        assert (model['parameters'], model['actor_dim'], model['critic_dim'], model['action_dim']) == (57562377,19751,19741,301)
        u, = record['updates']
        assert u['index'] == i and u['critic_steps'] == i and u['s10'] and u['critic_slots'] == 2
        assert u['consumed_d12'] == 2*i and len(set(map(tuple,record['collected_keys']))) == 2
        factor = u['factor']
        assert factor['order'] == u['order'] and factor['chain_matches'] and factor['off_dvm_exact_one']
        assert factor['skipped_preserved'] and sorted(factor['skipped']) == list(range(4-i, 10))
        assert sorted(u['order']) == list(range(10)) and u['changed'][-2:] == [True,True]
        assert u['changed'][3:10] == [False]*7
    reject_incompatible_capacity(directory/'A/checkpoint_1')
    first,second=a['updates'][0],b['updates'][0]
    assert b['learner']['loaded']['manifest']==first['manifest_sha256']
    assert b['learner']['loaded']['actor_steps']==first['actor_steps']
    for i,step in enumerate(second['actor_steps'].values()):
        delta=sum(row['dvm'][i] for row in b['finished_d12'])
        assert step==list(first['actor_steps'].values())[i]+bool(delta)
    event,=second['restart_events']
    assert event['previous_source']['M_actual']==3 and event['new_source']['M_actual']==2
    assert event['interrupted_episodes']==1 and event['generated_reward']==0 and not event['generated_terminal']


def reject_incompatible_capacity(checkpoint):
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_optimization_checkpoint import OptimizationCheckpointValidationError
    config = replace(TrainingConfig.read(PILOT), mode='resume', checkpoint_input=str(checkpoint),
                     rollout=2, updates=1)
    host = SimpleNamespace(start_episode=lambda: pytest.fail('Incompatible checkpoint opened an episode'))
    with pytest.raises(OptimizationCheckpointValidationError, match='semantic reconstruction configuration mismatch'):
        optimize(host, None, 'unused-before-update', config)


def test_training_identity_and_geometry(tmp_path):
    from _cr12_multi_robot_scene import geometry_contract
    path = tmp_path/'pairs.json'
    execution_fixture(path)
    config = replace(TrainingConfig.read(DEVELOPMENT), execution_file=str(path), horizon=24)
    with pytest.raises(ValueError, match='taskset identity'):
        replace(config, taskset_sha256='0'*64).contract()
    contract = config.contract()
    scene = contract.load_scenario()
    identity = scene.identity()
    assert not scene.probe_only and scene.probe_completion is None
    assert scene.legal_tasks(0) == (0, 4) and scene.request_limit(0) == 2
    assert identity == scenario_from_identity(identity).identity()
    assert contract.profile_manifest()['training'] and contract.scene_contract()
    geometry = geometry_contract(scenario=scene)
    assert len(geometry['robots']) == 3 and geometry['collider_count'] == 35
    original = layout.load_scenario()
    assert original.probe_only and original.identity()['scope'] == 'PROBE_ONLY'
    assert identity['file_sha256'] == original.file_sha256
    assert identity['taskset_sha256'] != identity['file_sha256']
    pair_doc = json.loads(path.read_bytes())
    pair_doc['pairs'][0]['station_xyzyaw'][0] += .001
    path.write_text(json.dumps(pair_doc), encoding='utf8')
    moved = config.contract().load_scenario().identity()
    assert moved['taskset_sha256'] == identity['taskset_sha256']
    assert moved['task_goal_sha256'] == identity['task_goal_sha256']
    assert moved['execution_sha256'] != identity['execution_sha256']
    with pytest.raises(ValueError, match='identity differs'):
        scenario_from_identity(identity)


def test_supervisor_prepares_training_without_app(tmp_path):
    from run_cr12_native_bounded_training import supervise
    path = tmp_path/'pairs.json'
    execution_fixture(path)
    config = replace(TrainingConfig.read(DEVELOPMENT), execution_file=str(path))
    class StopBeforeJob(Exception):
        pass
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='cr12_cpu_preflight_') as group:
        attempt = Path(group)/'attempt_01'
        with patch('_cr12_owned_process.WindowsJob', side_effect=StopBeforeJob), pytest.raises(StopBeforeJob):
            supervise(attempt, config)
        frozen = json.loads((attempt/'pilot.json').read_bytes())
        assert TrainingConfig(**frozen['training']).contract(frozen=frozen).METHOD == 'bounded_happo'


def test_native_technical_domain_preflight(tmp_path):
    import hashlib
    from _cr12_multi_robot_scene import geometry_contract
    from _cr12_layout_b_workpiece import geometry
    from _cr12_task_station_planar_contract import compile_trajectory
    path = DEVELOPMENT.parent/'cr12_layout_b_m3n50_technical_validation_pairs_v1.json'
    cfg = replace(TrainingConfig.read(DEVELOPMENT), execution_file=str(path))
    doc = json.loads(path.read_bytes())
    source = ROOT/doc['station_config']
    historical = json.loads(source.read_bytes())
    assert hashlib.sha256(source.read_bytes()).hexdigest() == doc['station_config_sha256']
    assert (ROOT/doc['native_prefix_report']).is_file()
    contract = cfg.contract()
    contract.training_capacity = PolicyCapacity(*cfg.capacity)
    scene = contract.load_scenario()
    assert geometry(scene)[0]['sha256'] == historical['workpiece']['sha256']
    assert len(geometry_contract(scenario=scene)['robots']) == 3
    assert scene.identity()['scope'] == 'BOUNDED_TRAINING'
    assert scene.task_count == 50 and scene.feasibility_source == 'TECHNICAL_VALIDATION_ONLY'
    assert (cfg.horizon, cfg.rollout, cfg.updates, cfg.mode, cfg.checkpoint_output) == (120, 2, 1, 'fresh', '.')
    for row in doc['pairs']:
        r, t = row['robot_id'], row['task_id']
        assert [r,t] in historical['probe_requests'] and scene.legal_tasks(r) == (t,)
        assert list(scene.station(r,t)) == historical['tasks'][t]['station_xyzyaw']
        assert scene.identity()['task_goal_sha256'][t] == historical['tasks'][t]['world_goal_sha256']
        assert list(scene.initial_station(r)) == historical['robots'][r]['initial_station']
    host = CPUHost(None, tmp_path, contract, {})
    class StopBeforeOptimization(Exception):
        pass
    def inspect(state, **kwargs):
        history = state.active_rollout.history
        assert len(state.models.actors) == 10 and sum(p.numel() for actor in state.models.actors for p in actor.actor.parameters()) + sum(p.numel() for p in state.models.critic.critic.parameters()) == 57562377
        assert len(history.records) == 2 and not any(state.actor_steps.values()) and not state.critic_steps
        assert host.fixture.bridge.probe_collection is None
        for row in doc['pairs']:
            pose = layout.se2_pose(*scene.initial_station(row['robot_id']))
            xyz, q = layout.old.old.pc.pose_to_wxyz(pose)
            carrier = layout.np.array([*xyz, *q[1:], q[0]], dtype=layout.np.float32).astype(float)
            plan = compile_trajectory(carrier, pose, profile=contract.CANDIDATE, robot_id=row['robot_id'],
                task_id=row['task_id'], first_route=True, scenario=scene, planning_policy=scene.planning_policy)
            assert plan['metrics']['submissions'] <= contract.CARRIER_LIMITS[row['robot_id']]
        for item in host.slots:
            behavior = item['behavior']
            assert behavior['mask_shape'] == [10,301]
            assert sum(behavior['robot_valid']) == 3 and sum(behavior['task_valid']) == 50
            for r in range(3):
                assert set(behavior['legal_indices'][r]) <= {*scene.legal_tasks(r), 300}
        raise StopBeforeOptimization
    try:
        with patch.object(BoundedOptimizationState, 'update', inspect), pytest.raises(StopBeforeOptimization):
            optimize(host, None, 'cpu-preflight-only', cfg)
    finally:
        host.fixture.close()


def test_cross_process_unified_training(tmp_path):
    with tempfile.TemporaryDirectory(dir=tmp_path) as directory:
        run_pair(Path(directory))


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('mode',choices=('A','B','both'))
    args=parser.parse_args()
    if args.mode=='both':
        args.directory.mkdir(parents=True)
        run_pair(args.directory.resolve())
    else:
        run_worker(args.directory.resolve(), args.mode=='B')

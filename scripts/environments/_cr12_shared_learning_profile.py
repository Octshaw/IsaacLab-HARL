"""Explicit A+B selection over the unchanged current shared execution contract."""
import hashlib
import json

NAME = 'cr12_shared_happo_learning_ab_v1'
SEED = 20261114
ORDER_SEED = 20261114
SOURCES = {'scripts/environments/'+name+'.py' for name in (
    '_cr12_shared_learning_profile', '_cr12_shared_learning', '_cr12_shared_actor_snapshot',
    'prepare_cr12_shared_learning')}
TESTS = {'source/isaaclab_tasks/test/'+name+'.py' for name in ('test_cr12_shared_learning','test_cr12_delayed_first_route')}


def learning_manifest(base):
    scenario = base.load_scenario()
    execution = scenario.execution_contract()
    return dict(profile=NAME, initialization_seed=SEED,
        sampling_rng='torch CPU default generator; continues after model initialization; no reseed',
        order_seed=ORDER_SEED, actor_selection='stochastic', learner_device='cpu', domain_device='cpu',
        native_source_kind='cr12_runtime', episodes=1, reviewed_updates=1,
        scene=dict(scenario_name=scenario.scenario_id, scenario=scenario.identity(),
            allowed_pairs=[[scenario.legal_pair(r, t) for t in range(4)] for r in (0, 1)],
            requests_per_robot=[scenario.request_limit(r) for r in (0, 1)],
            business_interval_limit=execution['business_interval_limit'],
            goals=[scenario.world_goal(t).tolist() for t in range(4)],
            motion=base.motion_contract(), execution=execution))


class SharedLearningExecutionContract:
    METHOD = 'happo'
    SOLVER_SEED = None
    SHARED_LEARNING = True

    def __init__(self, base):
        self.base = base
        self.learning = learning_manifest(base)

    def __getattr__(self, name):
        return getattr(self.base, name)

    def profile_manifest(self):
        value = self.base.profile_manifest()
        return dict(value, method=self.METHOD, shared_learning=self.learning,
            scope='one shared on-policy episode, one reviewed update, actor-only W0/W1; no native evaluation')

    def execution_conditions(self):
        return dict(self.base.execution_conditions(), qualification_scope=self.profile_manifest()['scope'])

    def contract_sha256(self):
        return hashlib.sha256(json.dumps(self.profile_manifest(), sort_keys=True,
            separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def build_learning_profile(contract):
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12SharedLearningProfileV1
    manifest = learning_manifest(contract)
    ticks = manifest['scene']['business_interval_limit']
    if ticks % 12:
        raise ValueError('Current horizon must contain complete D12 blocks')
    return Cr12SharedLearningProfileV1(collector_capacity=ticks//12, episode_count=1,
        process_transition_limit=ticks//12, episode_transition_limit=ticks//12,
        scene_contract_json=json.dumps(manifest['scene'], sort_keys=True, separators=(',', ':')))

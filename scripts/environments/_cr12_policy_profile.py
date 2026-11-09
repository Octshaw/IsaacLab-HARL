"""Explicit fixed CR12 evaluation profile; importing this module creates no model."""
from __future__ import annotations

import copy
from dataclasses import dataclass
import math
import random

PROFILE_NAME = 'cr12_partitioned_m2n4_policy_eval_v1'
FORMAL_SEED = 20261009
CPU_TEST_SEED = 12345
NUM_ENVS, NUM_ROBOTS, NUM_TASKS = 1, 2, 4
ACTOR_DIM, CRITIC_DIM, ACTION_DIM = 145, 143, 5
HOST_TRANSITIONS, CONTROL_DECIMATION, REQUESTS_PER_ROBOT = 420, 12, 2


def model_args():
    """Explicit HARL constructor fields; no training runner configuration."""
    return dict(hidden_sizes=[256, 256], activation_func='relu',
        use_feature_normalization=True, initialization_method='orthogonal_', gain=.01,
        use_naive_recurrent_policy=False, use_recurrent_policy=False, recurrent_n=1,
        data_chunk_length=10, lr=.0005, critic_lr=.0005, opti_eps=.00001,
        weight_decay=0, std_x_coef=1, std_y_coef=.5, ppo_epoch=5, critic_epoch=5,
        use_clipped_value_loss=True, clip_param=.2, actor_num_mini_batch=2,
        critic_num_mini_batch=2, entropy_coef=.01, value_loss_coef=1,
        use_max_grad_norm=True, max_grad_norm=10., use_huber_loss=True,
        use_policy_active_masks=True, huber_delta=10., action_aggregation='prod',
        share_param=False, fixed_order=False)


def profile_manifest():
    """Return the pre-sampling fixed inputs, suitable for direct JSON recording."""
    return dict(profile=PROFILE_NAME, seed=FORMAL_SEED, sampling='stochastic',
        num_envs=NUM_ENVS, num_robots=NUM_ROBOTS, num_tasks=NUM_TASKS,
        ordered_agent_names=['cr12_0', 'cr12_1'], ordered_task_ids=[0, 1, 2, 3],
        actor_dimension=ACTOR_DIM, critic_dimension=CRITIC_DIM, action_dimension=ACTION_DIM,
        actor_args=model_args(), critic_args=model_args(), share_param=False,
        physics_dt_seconds=1/120, control_decimation=CONTROL_DECIMATION,
        max_host_transitions=HOST_TRANSITIONS, max_business_physics_ticks=5040,
        request_limit_per_robot=REQUESTS_PER_ROBOT, request_reserve_ticks=1812,
        episode_count=1, checkpoint_source=None, model_source='fresh_initialization',
        input_normalization='canonical event v2 fixed scales plus network input LayerNorm',
        value_normalizer_created=False, reward='unchanged Host zero interface placeholder',
        actor_quality_evaluated=False, critic_quality_evaluated=False)


def plain(value):
    """Convert immutable schema mappings to ordinary JSON data, without reflection."""
    from collections.abc import Mapping
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


@dataclass(frozen=True)
class FreshPolicyModelsV1:
    actors: tuple
    critic: object
    manifest: dict
    schema_descriptor: object


def build_fresh_policy_models(scale_contract, *, device, seed=FORMAL_SEED, purpose='formal'):
    """Construct fixed fresh networks once; never load weights or run an update.

    CPU tests have a separate explicit seed. CUDA is touched only when the caller
    explicitly selects cuda:0 after its admitted App construction.
    """
    import gymnasium as gym
    import numpy as np
    import torch
    from harl.algorithms.actors.happo import HAPPO
    from harl.algorithms.critics.v_critic import VCritic
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_schema_contract_v2 import (
        build_assignment_event_profile_schema_v2_descriptor)

    target = torch.device(device)
    if purpose not in ('formal', 'cpu_test'):
        raise ValueError('An explicit formal or cpu_test construction purpose is required')
    if purpose == 'formal' and (seed != FORMAL_SEED or target not in (torch.device('cpu'), torch.device('cuda:0'))):
        raise ValueError('Formal policy seed/device differs from the frozen profile')
    if purpose == 'cpu_test' and (seed != CPU_TEST_SEED or target.type != 'cpu'):
        raise ValueError('CPU tests require their separate fixed seed and CPU device')
    schema = build_assignment_event_profile_schema_v2_descriptor(scale_contract=scale_contract)
    scale = schema['scale_contract']
    if ((scale['M'], scale['N']) != (NUM_ROBOTS, NUM_TASKS)
            or tuple(scale['ordered_agent_names']) != ('cr12_0', 'cr12_1')
            or tuple(scale['ordered_task_ids']) != (0, 1, 2, 3)
            or (schema['actor_schema']['dimension'], schema['critic_schema']['dimension']) != (ACTOR_DIM, CRITIC_DIM)):
        raise ValueError('Canonical schema differs from fixed E1/M2/N4 CR12 policy inputs')
    expected_scales = {'scene_env_spacing': 1., 'sim_dt_seconds': 1/120,
        'physical_control_step_seconds': .1, 'episode_time_limit_seconds': 42.}
    if (scale['control_decimation'] != CONTROL_DECIMATION
            or scale['episode_horizon_steps'] != HOST_TRANSITIONS
            or any(not math.isclose(float(scale[name]), expected, rel_tol=0., abs_tol=1.e-12)
                   for name, expected in expected_scales.items())):
        raise ValueError('Canonical CR12 scales/timebase differ from the frozen policy profile')
    random.seed(seed)
    np.random.seed(seed)
    # Seed CPU directly so the CPU test path does not invoke a CUDA API.
    torch.random.default_generator.manual_seed(seed)
    if target.type == 'cuda':
        torch.cuda.manual_seed_all(seed)
    actor_args, critic_args = model_args(), model_args()
    actors = tuple(HAPPO(copy.deepcopy(actor_args),
        gym.spaces.Box(-np.inf, np.inf, shape=(ACTOR_DIM,), dtype=np.float32),
        gym.spaces.Discrete(ACTION_DIM), device=target) for _ in range(NUM_ROBOTS))
    critic = VCritic(copy.deepcopy(critic_args),
        gym.spaces.Box(-np.inf, np.inf, shape=(CRITIC_DIM,), dtype=np.float32), device=target)
    for actor in actors:
        actor.prep_rollout()
    critic.prep_rollout()

    def describe(module, expected_linear):
        layers = []
        for name, item in module.named_modules():
            if isinstance(item, torch.nn.Linear):
                layers.append(dict(name=name, kind='Linear', input=int(item.in_features), output=int(item.out_features)))
            elif isinstance(item, torch.nn.LayerNorm):
                layers.append(dict(name=name, kind='LayerNorm', normalized_shape=[int(n) for n in item.normalized_shape]))
            elif isinstance(item, torch.nn.ReLU):
                layers.append(dict(name=name, kind='ReLU'))
        actual = [(r['input'], r['output']) for r in layers if r['kind'] == 'Linear']
        if actual != expected_linear:
            raise ValueError(f'Installed HARL network structure differs: {actual}')
        parameters = tuple(module.parameters())
        if any(p.dtype != torch.float32 or p.device != target for p in parameters):
            raise ValueError('Policy parameter dtype/device differs from the fixed profile')
        return dict(layers=layers, parameter_count=sum(p.numel() for p in parameters),
                    dtype='torch.float32', device=str(target), training=module.training)

    manifest = profile_manifest()
    manifest.update(seed=seed, construction_purpose=purpose, device=str(target),
        actor_models=[describe(a.actor, [(145, 256), (256, 256), (256, 5)]) for a in actors],
        critic_model=describe(critic.critic, [(143, 256), (256, 256), (256, 1)]),
        schema=plain(schema), actor_optimizer_type=[type(a.actor_optimizer).__name__ for a in actors],
        critic_optimizer_type=type(critic.critic_optimizer).__name__,
        optimizer_objects_created=True, optimizer_updates_executed=0,
        seed_frozen_before_first_sampling=True, rnn_placeholder_shape=[1, 256])
    return FreshPolicyModelsV1(actors, critic, manifest, schema)

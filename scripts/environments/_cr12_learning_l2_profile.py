"""Frozen two-episode collection inputs; import has no runtime/model side effects."""
from __future__ import annotations

PROFILE_NAME = 'cr12_partitioned_m2n4_learning_l2_v1'
FORMAL_SEED = 20261009
EPISODE_COUNT = 2
T_MAX = 840
EPISODE_TRANSITIONS = 420
CONTROL_DECIMATION = 12
MAX_BUSINESS_PHYSICS_TICKS = 10080
CAMERA_REQUEST_LIMIT = 4
PASS = 'CR12_LEARNING_L2_REAL_COLLECTION_PASS'


def profile_manifest():
    """Task manifest, separate from the exact L1 model/schema configuration."""
    return dict(profile=PROFILE_NAME, version=1, seed=FORMAL_SEED,
        sampling='stochastic', device='cuda:0', num_envs=1, num_robots=2, num_tasks=4,
        ordered_agent_names=['cr12_0', 'cr12_1'], ordered_task_ids=[0, 1, 2, 3],
        actor_dimension=145, critic_dimension=143, action_dimension=5,
        episode_count=EPISODE_COUNT, collector_capacity=T_MAX,
        process_transition_limit=T_MAX, episode_transition_limit=EPISODE_TRANSITIONS,
        max_business_physics_ticks=MAX_BUSINESS_PHYSICS_TICKS,
        control_decimation=CONTROL_DECIMATION, physics_dt_seconds=1/120,
        camera_request_limit_per_robot=CAMERA_REQUEST_LIMIT, request_reserve_ticks=1812,
        reward='delta_authority_completion - 0.004 * actual_physics_seconds',
        gamma=.999, gae_lambda=1., use_gae=True, use_proper_time_limits=True,
        actor_epochs=1, critic_epochs=1, actor_minibatches=1, critic_minibatches=1,
        hidden_sizes=[256, 256], feature_normalization='LayerNorm', recurrent=False,
        share_param=False, model_source='fresh_initialization', checkpoint_source=None,
        value_normalizer_created=True, model_initializations=1, rng_seedings=1,
        admitted_initial_resets=1, same_host_domain_camera_across_episodes=True,
        actor_quality_evaluated=False, critic_quality_evaluated=False,
        returns_allowed=False, optimizer_allowed=False, execution_permit_allowed=False,
        checkpoint_allowed=False, disk_training_rehydration_supported=False,
        capture_artifacts='eight request-owned PNG plus metadata; episode-separated; no video')

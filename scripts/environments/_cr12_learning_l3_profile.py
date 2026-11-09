"""Explicit K8 collection and one reviewed-update limits; inert on import."""
from __future__ import annotations

PROFILE_NAME = 'cr12_partitioned_m2n4_learning_l3_v1'
FORMAL_SEED = 20261009
EPISODE_COUNT = 8
T_MAX = 2048
EPISODE_TRANSITIONS = 420
CONTROL_DECIMATION = 12
MAX_BUSINESS_PHYSICS_TICKS = 24576
CAMERA_REQUEST_LIMIT = 16
MIN_EFFECTIVE_ACTOR_ROWS = 16
MIN_TASK_PROPOSALS = 8
MIN_TWO_TASK_CHOICES = 4
PASS = 'CR12_LEARNING_L3_REAL_REVIEWED_UPDATE_PASS'


def build_learning_profile():
    """Build the unchanged canonical L1 configuration only when requested."""
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningProfileV1
    return Cr12LearningProfileV1(collector_capacity=T_MAX, episode_count=EPISODE_COUNT,
        process_transition_limit=T_MAX, episode_transition_limit=EPISODE_TRANSITIONS,
        control_decimation=CONTROL_DECIMATION, physics_dt_seconds=1/120)


def profile_manifest():
    """Frozen task inputs; this metadata neither mints nor consumes a permit."""
    return dict(profile=PROFILE_NAME, version=1, seed=FORMAL_SEED,
        sampling='stochastic', device='cuda:0', num_envs=1, num_robots=2, num_tasks=4,
        ordered_agent_names=['cr12_0', 'cr12_1'], ordered_task_ids=[0, 1, 2, 3],
        actor_dimension=145, critic_dimension=143, action_dimension=5,
        episode_count=EPISODE_COUNT, collector_capacity=T_MAX,
        process_transition_limit=T_MAX, episode_transition_limit=EPISODE_TRANSITIONS,
        max_business_physics_ticks=MAX_BUSINESS_PHYSICS_TICKS,
        control_decimation=CONTROL_DECIMATION, physics_dt_seconds=1/120,
        camera_request_limit_per_robot=CAMERA_REQUEST_LIMIT,
        camera_request_limit_total=32, requests_per_robot_per_episode=2,
        request_reserve_ticks=1812,
        reward='delta_authority_completion - 0.004 * actual_physics_seconds',
        gamma=.999, gae_lambda=1., use_gae=True, use_proper_time_limits=True,
        actor_epochs=1, critic_epochs=1, actor_minibatches=1, critic_minibatches=1,
        hidden_sizes=[256, 256], feature_normalization='LayerNorm', recurrent=False,
        share_param=False, model_source='fresh_initialization', checkpoint_source=None,
        value_normalizer_created=True, model_initializations=1, rng_seedings=1,
        admitted_initial_resets=1, same_host_domain_camera_across_episodes=True,
        minimum_effective_actor_rows_per_robot=MIN_EFFECTIVE_ACTOR_ROWS,
        minimum_task_proposals_per_robot=MIN_TASK_PROPOSALS,
        minimum_two_task_choices_per_robot=MIN_TWO_TASK_CHOICES,
        maximum_reviewed_updates=1, same_process_live_collection_required=True,
        final_quiescent_boundary_required=True, business_physics_during_update=False,
        actor_quality_evaluated=False, critic_quality_evaluated=False,
        returns_allowed=True, optimizer_allowed=True, execution_permit_allowed=True,
        update_route='original reviewed execute_real_isaac_single_transaction_v1 only',
        update_admission='complete K8, exact seal, data gates, original admission and single-use permit',
        checkpoint_allowed=False, disk_training_rehydration_supported=False,
        capture_artifacts='32 request-owned PNG plus metadata; episode-separated; no video')

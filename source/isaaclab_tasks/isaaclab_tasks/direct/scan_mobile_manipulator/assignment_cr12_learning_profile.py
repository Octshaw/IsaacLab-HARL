"""Explicit CR12 L1 learning metadata; creates no model, runner or simulator.

Hyperparameters and resource budgets below are a named first-engineering-run
candidate, not project defaults, permission to run, or optimal training values.
The existing evaluation profile and v2 feature layout are not modified.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json

from .assignment_cr12_learning_contract import REWARD_CONTRACT_VERSION, Cr12LearningContractError, _require, _integer
from .assignment_event_profile_schema_contract_v2 import (
    build_event_policy_scale_contract_v2, build_assignment_event_profile_schema_v2_descriptor,
)


LEARNING_PROFILE_VERSION = "cr12_partitioned_m2n4_learning_v1"
BACKEND_CONTRACT_VERSION = "cr12_learning_backend_contract_v1"
PREFIX_SEAL_CONTRACT_VERSION = "cr12_exact_completed_prefix_v1"
ORDERED_AGENT_NAMES = ("cr12_0", "cr12_1")
ORDERED_TASK_IDS = (0, 1, 2, 3)


def _plain(value):
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class Cr12LearningProfileV1:
    collector_capacity: int = 2048
    episode_count: int = 8
    process_transition_limit: int = 2048
    episode_transition_limit: int = 420
    control_decimation: int = 12
    physics_dt_seconds: float = 1/120

    def __post_init__(self):
        for name in ("collector_capacity", "episode_count", "process_transition_limit", "episode_transition_limit", "control_decimation"):
            _integer(getattr(self, name), name, 1)
        _require(self.collector_capacity <= self.process_transition_limit, "profile_budget", "Collector capacity cannot exceed the process business limit")
        _require(self.episode_transition_limit == 420 and self.control_decimation == 12
                 and type(self.physics_dt_seconds) is float and self.physics_dt_seconds == 1/120,
                 "profile_timebase", "v1 preserves the evaluated CR12 episode and physical timebase")

    @property
    def profile_version(self):
        return LEARNING_PROFILE_VERSION

    @property
    def camera_lifetime_requests_per_robot(self):
        return self.episode_count*2

    def schema_descriptor(self):
        scale = build_event_policy_scale_contract_v2(M=2, N=4,
            ordered_agent_names=ORDERED_AGENT_NAMES, ordered_task_ids=ORDERED_TASK_IDS,
            scene_env_spacing=1., sim_dt_seconds=self.physics_dt_seconds,
            control_decimation=self.control_decimation, episode_time_limit_seconds=42.)
        return build_assignment_event_profile_schema_v2_descriptor(scale_contract=scale)

    def validate_schema(self, schema):
        _require(isinstance(schema, Mapping) and _plain(schema) == _plain(self.schema_descriptor()),
                 "profile_schema", "The complete ordered canonical v2 schema/scales must match")

    def model_args(self):
        """Fresh independent HAPPO/VCritic constructor inputs, never eval defaults."""
        return dict(hidden_sizes=[256,256], activation_func="relu",
            use_feature_normalization=True, initialization_method="orthogonal_", gain=.01,
            use_naive_recurrent_policy=False, use_recurrent_policy=False, recurrent_n=1,
            data_chunk_length=10, lr=.0005, critic_lr=.0005, opti_eps=.00001,
            weight_decay=0, std_x_coef=1, std_y_coef=.5, ppo_epoch=1, critic_epoch=1,
            use_clipped_value_loss=True, clip_param=.2, actor_num_mini_batch=1,
            critic_num_mini_batch=1, entropy_coef=.01, value_loss_coef=1,
            use_max_grad_norm=True, max_grad_norm=10., use_huber_loss=True,
            use_policy_active_masks=True, huber_delta=10., action_aggregation="prod",
            share_param=False, fixed_order=False)

    def algo_args(self):
        args=self.model_args()
        args.update(gamma=.999, gae_lambda=1., use_gae=True, use_proper_time_limits=True)
        return args

    def train_args(self, effective_length=None):
        length=self.collector_capacity if effective_length is None else effective_length
        _integer(length, "effective_length", 1)
        _require(length <= self.collector_capacity, "profile_budget", "Exact T_eff exceeds online capacity")
        return dict(episode_length=length, n_rollout_threads=1, use_valuenorm=True)

    def to_metadata(self):
        """Fresh JSON-safe metadata; callers cannot mutate the profile through it."""
        schema = _plain(self.schema_descriptor())
        return dict(profile_version=LEARNING_PROFILE_VERSION, backend_contract_version=BACKEND_CONTRACT_VERSION,
            dimensions=dict(E=1, M=2, N=4, actor=145, critic=143, action=5),
            ordered_env_ids=[0], ordered_agent_names=list(ORDERED_AGENT_NAMES), ordered_task_ids=list(ORDERED_TASK_IDS),
            schema=schema, schema_feature_extension=None,
            action_semantics=dict(no_claim_id=4, storage_action="raw proposal", execution_action="effective assignment",
                actor_loss="active AND decision_valid", forced_rows="retained in actor storage and critic time line"),
            reward=dict(contract_version=REWARD_CONTRACT_VERSION, formula="DeltaC - 0.004 * DeltaTau_seconds",
                completion_unit="new owner-qualified episode/task completion", time_unit="controlled business physics seconds",
                source="current retained-domain canonical authority result", team_broadcast=True,
                warm_setup_is_business_time=False, abnormal_partial_is_training_slot=False),
            timebase=dict(physics_dt_seconds=self.physics_dt_seconds, control_decimation=self.control_decimation,
                control_step_seconds=self.physics_dt_seconds*self.control_decimation),
            models=dict(actors=2, share_actor_parameters=False, actor_linear_layers=[[145,256],[256,256],[256,5]],
                critic_linear_layers=[[143,256],[256,256],[256,1]], hidden_activation="ReLU",
                input_layer_norm=True, use_recurrent_policy=False, dtype="torch.float32",
                construction="existing explicit fresh model constructor; no load", seed_candidate=20261009,
                reseed_each_episode=False, frozen_through_collection=True),
            model_constructor_args=self.model_args(), algo_args=self.algo_args(), train_args=self.train_args(),
            value_normalizer=dict(required=True, shape=[1], dtype="torch.float32", norm_axes=1,
                beta=.99999, per_element_update=False, epsilon=.00001, update_in_L1=False,
                collector_values="normalized critic outputs; denormalize with the frozen pre-update snapshot for returns"),
            budgets=dict(episode_transitions=self.episode_transition_limit,
                process_business_transitions=self.process_transition_limit,
                process_business_physics_ticks=self.process_transition_limit*self.control_decimation,
                requests_per_robot_per_episode=2, camera_lifetime_requests_per_robot=self.camera_lifetime_requests_per_robot,
                request_reserve_ticks=1812, completed_episode_target=self.episode_count,
                cap_reached="abort batch without manufactured terminal or extra sampling", physical_reset="initial only",
                logical_rebuild="preserve actual/controller/clock and lifetime resource counters"),
            collector=dict(capacity=self.collector_capacity, seal_contract_version=PREFIX_SEAL_CONTRACT_VERSION,
                exact_length="actual complete committed prefix T_eff", final_boundary="legal terminal, copy/ACK, physical quiescence",
                no_padding=True, no_DVM_compression=True, update_ownership="single transfer; source permanently retired"),
            update_candidate=dict(gamma=.999, gae_lambda=1., actor_epochs=1, critic_epochs=1,
                actor_num_mini_batch=1, critic_num_mini_batch=1, value_normalization=True,
                actor_order_source="immutable reviewed optimization plan frozen before permit",
                optimizer_counter_source="derived from the immutable actual T_eff plan",
                status="future first engineering candidate, not optimal parameters or runtime authorization"),
            compatibility=dict(exact_profile_schema_reward_and_ordered_ids=True,
                actual_T_eff="per-rollout evidence separate from configuration capacity", checkpoint_load_save_in_L1=False,
                optimizer_backward_rollover_progression_in_L1=False))

    @property
    def fingerprint(self):
        return hashlib.sha256(json.dumps(self.to_metadata(), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()

    def validate_metadata(self, metadata):
        _require(isinstance(metadata, Mapping) and _plain(metadata) == self.to_metadata(),
                 "profile_metadata", "Foreign cardinality, reward, schema or budget metadata is incompatible")

    def validate_model_manifest(self, manifest):
        """Read-only check of the existing fresh model constructor's actual report."""
        _require(isinstance(manifest, Mapping), "model_manifest", "Model manifest required")
        self.validate_schema(manifest.get("schema"))
        _require(manifest.get("actor_args") == self.model_args() and manifest.get("critic_args") == self.model_args(),
                 "model_config", "Actual constructor inputs must use the explicit learning candidate")
        _require(manifest.get("share_param") is False and manifest.get("actor_dimension") == 145
                 and manifest.get("critic_dimension") == 143 and manifest.get("action_dimension") == 5,
                 "model_manifest", "Independent actors and exact v2 dimensions required")
        actors = manifest.get("actor_models", ())
        _require(len(actors) == 2, "model_manifest", "Exactly two actor descriptions required")
        for item, expected in [(actor, [(145,256),(256,256),(256,5)]) for actor in actors] + [
                (manifest.get("critic_model", {}), [(143,256),(256,256),(256,1)])]:
            actual = [(layer.get("input"), layer.get("output")) for layer in item.get("layers", ()) if layer.get("kind") == "Linear"]
            _require(actual == expected and item.get("dtype") == "torch.float32", "model_structure", "Actual linear structure/dtype differs")

    def validate_live_models(self, *, actors, critic, live_value_normalizer):
        """Inspect actual CPU/runtime objects without forward, RNG or state mutation.

Metadata alone cannot establish independent parameters or the installed layer
structure. This gate supplements, never replaces, reviewed optimizer guards.
"""
        import torch
        from harl.algorithms.actors.happo import HAPPO
        from harl.algorithms.critics.v_critic import VCritic
        from harl.common.valuenorm import ValueNorm
        _require(type(actors) is tuple and len(actors) == 2 and all(type(a) is HAPPO for a in actors)
                 and type(critic) is VCritic, "live_model_type", "Two canonical HAPPO actors and one VCritic required")
        _require(type(live_value_normalizer) is ValueNorm, "live_valuenorm", "The explicit learning profile requires real ValueNorm")
        networks=tuple(a.actor for a in actors)+(critic.critic,)
        expected=([(145,256),(256,256),(256,5)],)*2+([(143,256),(256,256),(256,1)],)
        device=None
        seen_parameters=set()
        seen_storages=set()
        for network, linear in zip(networks,expected):
            actual=[(m.in_features,m.out_features) for m in network.modules() if isinstance(m,torch.nn.Linear)]
            norms=[tuple(m.normalized_shape) for m in network.modules() if isinstance(m,torch.nn.LayerNorm)]
            _require(actual == linear and (linear[0][0],) in norms
                     # Installed MLPLayer reuses one stateless ReLU at both
                     # Sequential positions; count positions, not unique objects.
                     and sum(isinstance(m,torch.nn.ReLU) for _,m in network.named_modules(remove_duplicate=False)) == 2,
                     "live_model_structure", "Actual layers/input normalization differ from the frozen v2 architecture")
            parameters=tuple(network.parameters())
            _require(bool(parameters), "live_model_parameters", "Network has no parameters")
            for parameter in parameters:
                if device is None:
                    device=parameter.device
                storage_key=(str(parameter.device),parameter.untyped_storage().data_ptr())
                _require(id(parameter) not in seen_parameters and storage_key not in seen_storages,
                         "shared_parameters", "Actor/critic parameter objects and storage must be independent")
                _require(parameter.dtype == torch.float32 and parameter.device == device
                         and bool(torch.isfinite(parameter.detach()).all()),
                         "live_model_parameters", "Finite float32 parameters on one device required")
                seen_parameters.add(id(parameter)); seen_storages.add(storage_key)
        _require(all(a.ppo_epoch == 1 and a.actor_num_mini_batch == 1 for a in actors)
                 and critic.critic_epoch == 1 and critic.critic_num_mini_batch == 1,
                 "live_model_config", "Actual epoch/minibatch fields must match the candidate")
        for network, optimizer in zip(networks,tuple(a.actor_optimizer for a in actors)+(critic.critic_optimizer,)):
            _require(type(optimizer) is torch.optim.Adam, "live_optimizer_config", "Expected the original Adam implementation")
            groups=optimizer.param_groups
            actual_params=[p for group in groups for p in group["params"]]
            _require(len(actual_params) == len(tuple(network.parameters()))
                     and {id(p) for p in actual_params} == {id(p) for p in network.parameters()},
                     "live_optimizer_binding", "Optimizer must own this network's parameters exactly once")
            _require(all(group["lr"] == .0005 and group["eps"] == .00001 and group["weight_decay"] == 0 for group in groups),
                     "live_optimizer_config", "Actual original LR/epsilon/weight-decay must match the frozen constructor inputs")
        vn=live_value_normalizer
        _require(vn.input_shape == 1 and vn.norm_axes == 1 and vn.beta == .99999
                 and vn.per_element_update is False and vn.epsilon == .00001,
                 "live_valuenorm", "ValueNorm scalar contract/config differs")
        expected_shapes={"running_mean":(1,),"running_mean_sq":(1,),"debiasing_term":()}
        state=vn.state_dict()
        _require(set(state) == set(expected_shapes) and all(tuple(state[k].shape) == shape
                 and state[k].dtype == torch.float32 and state[k].device == device
                 and bool(torch.isfinite(state[k]).all()) for k,shape in expected_shapes.items()),
                 "live_valuenorm", "ValueNorm statistics must have the expected finite dtype/device/shape")
        return dict(device=str(device), actors=2, shared_parameters=False, value_normalizer=True)



SHARED_LEARNING_PROFILE_VERSION = "cr12_shared_happo_learning_ab_v1"
SHARED_SEED = 20261114


@dataclass(frozen=True, slots=True)
class Cr12SharedLearningProfileV1(Cr12LearningProfileV1):
    """One current shared episode; bounds/scene are supplied by its execution contract."""
    scene_contract_json: str = ""
    scene_env_spacing: float = 4.

    def __post_init__(self):
        for name in ("collector_capacity", "episode_transition_limit", "process_transition_limit"):
            _integer(getattr(self, name), name, 1)
        scene = json.loads(self.scene_contract_json)
        _require(self.episode_count == 1 and self.control_decimation == 12
                 and self.physics_dt_seconds == 1/120 and self.scene_env_spacing == 4.,
                 "shared_timebase", "Shared K1 profile preserves current timebase and scales")
        _require(self.collector_capacity == self.process_transition_limit == self.episode_transition_limit
                 and scene["business_interval_limit"] == self.collector_capacity*self.control_decimation,
                 "shared_budget", "Capacity must derive from the current execution horizon")
        _require(scene["scenario_name"] == "cr12_shared_task_m2n4_staggered_multidirection_v1"
                 and scene["allowed_pairs"] == [[True, True, False, False], [True, False, True, True]]
                 and scene["requests_per_robot"] == [2, 3],
                 "shared_scene", "Only the explicit current shared scenario is admitted")

    @property
    def profile_version(self):
        return SHARED_LEARNING_PROFILE_VERSION

    @property
    def camera_lifetime_requests_per_robot(self):
        return (2, 3)

    def schema_descriptor(self):
        scale = build_event_policy_scale_contract_v2(M=2, N=4,
            ordered_agent_names=ORDERED_AGENT_NAMES, ordered_task_ids=ORDERED_TASK_IDS,
            scene_env_spacing=self.scene_env_spacing, sim_dt_seconds=self.physics_dt_seconds,
            control_decimation=self.control_decimation,
            episode_time_limit_seconds=self.episode_transition_limit*self.control_decimation*self.physics_dt_seconds)
        return build_assignment_event_profile_schema_v2_descriptor(scale_contract=scale)

    def to_metadata(self):
        result = Cr12LearningProfileV1.to_metadata(self)
        result.update(profile_version=self.profile_version, scene_contract=json.loads(self.scene_contract_json),
                      learner_device="cpu", domain_device="cpu", native_source_kind="cr12_runtime")
        result["models"]["seed_candidate"] = SHARED_SEED
        result["budgets"].update(requests_per_robot_per_episode=[2, 3], camera_lifetime_requests_per_robot=[2, 3])
        result["budgets"].pop("request_reserve_ticks")
        result["update_candidate"]["status"] = "one authorized shared on-policy reviewed update"
        result["compatibility"].update(actor_only_W0_W1=True, full_optimization_checkpoint=False)
        return result

def build_cr12_learning_profile_v1(**kwargs):
    return Cr12LearningProfileV1(**kwargs)


@dataclass(frozen=True, slots=True)
class Cr12LearningCounterEvidenceV1:
    """Observed counters; import inserts never claim additional real steps/resets."""
    admitted_resets: int
    logical_rebuilds: int
    business_transitions: int
    business_physics_ticks: int
    setup_physics_ticks: int
    collector_consumptions: int
    storage_imports: int

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            _integer(getattr(self, name), name)

    def validate(self, *, profile, effective_length, completed_episodes, transferred=False):
        _require(type(profile) in (Cr12LearningProfileV1, Cr12SharedLearningProfileV1) and type(transferred) is bool,
                 "counter_profile", "Exact profile and explicit transfer status required")
        _integer(effective_length, "effective_length", 1)
        _integer(completed_episodes, "completed_episodes", 1)
        _require(effective_length <= profile.collector_capacity and completed_episodes <= profile.episode_count,
                 "counter_budget", "Prefix/episode count exceeds the declared capacity")
        _require(self.admitted_resets == 1 and self.logical_rebuilds == completed_episodes,
                 "reset_counters", "One admitted initial reset and separately counted terminal rebuilds required")
        _require(self.business_transitions == self.collector_consumptions == effective_length
                 and self.business_physics_ticks == effective_length*profile.control_decimation,
                 "step_counters", "Real business, physics and collector counts must agree without import inflation")
        _require(self.storage_imports == (effective_length if transferred else 0),
                 "import_counters", "Migration insert count is independent of physics/collector consumption")
        return self

"""R2 fixed-capacity independent HARL construction; no runner or update path."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

import torch

from .assignment_bounded_policy_representation import BoundedPolicyObservation, PolicyCapacity


@dataclass(frozen=True, slots=True)
class BoundedPolicyModels:
    capacity: PolicyCapacity
    schema_identity: str
    actors: tuple
    critic: object
    actor_space: object
    critic_space: object
    action_space: object
    device: torch.device
    rnn_shape: tuple[int, int]

    def validate_observation(self, observation: BoundedPolicyObservation) -> None:
        if (type(observation) is not BoundedPolicyObservation or observation.capacity != self.capacity
                or observation.schema_identity != self.schema_identity):
            raise ValueError("bounded model capacity/schema identity mismatch")
        if observation.actor_obs.device != self.device:
            raise ValueError("bounded observation/model device mismatch")


def build_bounded_policy_models(*, observation: BoundedPolicyObservation, model_args: dict,
                                device: torch.device) -> BoundedPolicyModels:
    """Use caller's existing profile.model_args(), unchanged; seed at caller boundary.

    Construction creates separate HAPPO objects/Adam instances and one VCritic.
    There is no ValueNorm update, checkpoint IO, optimizer step or actual-M binding.
    """
    if type(observation) is not BoundedPolicyObservation:
        raise TypeError("R1 BoundedPolicyObservation required")
    return build_capacity_models(observation.capacity, observation.schema_identity, model_args, device)


def build_capacity_models(capacity, schema_identity, model_args, device):
    """Allocate the same optimizer targets before binding a fresh physical domain."""
    import gymnasium as gym
    import numpy as np
    from harl.algorithms.actors.happo import HAPPO
    from harl.algorithms.critics.v_critic import VCritic

    if model_args.get("share_param") is not False:
        raise ValueError("bounded Independent HAPPO requires share_param=False")
    target = torch.device(device)
    actor_space = gym.spaces.Box(-np.inf, np.inf, (capacity.actor_dimension,), dtype=np.float32)
    critic_space = gym.spaces.Box(-np.inf, np.inf, (capacity.critic_dimension,), dtype=np.float32)
    action_space = gym.spaces.Discrete(capacity.action_dimension)
    actors = tuple(HAPPO(deepcopy(model_args), actor_space, action_space, device=target)
                   for _ in range(capacity.M_max))
    critic = VCritic(deepcopy(model_args), critic_space, device=target)
    for actor in actors:
        actor.prep_rollout()
    critic.prep_rollout()
    return BoundedPolicyModels(capacity, schema_identity, actors, critic,
                               actor_space, critic_space, action_space, target,
                               (model_args["recurrent_n"], model_args["hidden_sizes"][-1]))


@torch.no_grad()
def bounded_policy_values(*, models: BoundedPolicyModels, observation: BoundedPolicyObservation,
                          rnn_states: torch.Tensor, masks: torch.Tensor):
    """One centralized value per environment; never concatenate actor rows."""
    models.validate_observation(observation)
    return models.critic.get_values(observation.semantic_share_obs, rnn_states, masks)

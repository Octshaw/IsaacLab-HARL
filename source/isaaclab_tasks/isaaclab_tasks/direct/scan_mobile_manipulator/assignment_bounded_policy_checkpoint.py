"""Bounded optimization continuation through the original atomic checkpoint API.

No environment stepping, sampling loop, HAPPO math, or physical-state restore.
The owner binds supplied histories to real R3-B completion facts and persists
only optimization state plus stable source/restart metadata.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import random

import numpy as np
import torch

from . import assignment_optimization_checkpoint as checkpoint
from .assignment_bounded_policy_representation import EXPLICIT_VALIDITY_V1, PREFIX_MAPPING_V1
from .assignment_bounded_policy_actions import BOUNDED_ACTION_CODEC_V1
from .assignment_bounded_policy_returns import BoundedLearningRollout, _require
from .assignment_bounded_policy_update import BoundedReviewedUpdate, digest, R5
from .assignment_event_training_control import B2RUpdateStageV1


BOUNDED_CHECKPOINT_V1 = "bounded_optimization_runtime_v1"
STRICT_BOUNDARY = "strict_boundary"
OPTIMIZATION_STATE = "optimization_state"


def _actual_manifest(observation):
    actual = observation.actual
    return dict(instance_id=actual.instance_id, taskset_id=actual.taskset_id,
        mapping_identity=actual.mapping_identity, M_actual=actual.M_actual, N_actual=actual.N_actual,
        robots=[(r.external_key,r.actual_id,r.slot) for r in actual.robots],
        tasks=[(t.external_key,t.actual_id,t.slot) for t in actual.tasks],
        episode_generations=actual.canonical_identity.episode_generations,
        transition_generations=actual.canonical_identity.transition_generations)


class BoundedOptimizationState:
    """One learner's mutable continuation state; callers supply complete rollouts.

    Python/NumPy RNG and named CPU generators are opt-in because only sources
    actually used by the caller belong in its checkpoint. Torch CPU is used by
    the installed categorical policy. Actor order is the reviewed deterministic
    seed + update-index derivation, not an untracked new random stream.
    """
    def __init__(self, *, models, value_normalizer, model_args, algo_args, buffer_args,
                 total_update_count, order_seed_base, reward_contract,
                 rng_sources=("torch_cpu",), generators=None):
        _require(models.device.type == "cpu", "bounded checkpoint v1 is CPU-only")
        _require(models.critic.args == model_args, "live model constructor arguments differ")
        _require(type(order_seed_base) is int and type(reward_contract) is str and bool(reward_contract),
                 "explicit order source and reward semantics required")
        self.models, self.value_normalizer = models, value_normalizer
        self.algo_args, self.buffer_args = copy.deepcopy(algo_args), copy.deepcopy(buffer_args)
        self.order_seed_base = order_seed_base
        self.rng_sources = tuple(sorted(rng_sources))
        self.generators = dict(sorted((generators or {}).items()))
        _require(len(set(self.rng_sources)) == len(self.rng_sources)
                 and set(self.rng_sources) <= {"python", "numpy", "torch_cpu"} and "torch_cpu" in self.rng_sources,
                 "declare exactly the CPU RNG sources used by this learner")
        _require(all(type(name) is str and name and generator.device.type == "cpu"
                     for name,generator in self.generators.items()), "named RNGs must be CPU generators")
        self.names = tuple(f"independent_actor_slot_{i}" for i in range(models.capacity.M_max))
        self.progression = checkpoint.OptimizationProgressionTracker(
            checkpoint.OptimizationProgressionState.after_update(0,total_update_count))
        self.guard = checkpoint.OptimizationCheckpointRuntimeGuard()
        self.semantic_config = dict(schema=BOUNDED_CHECKPOINT_V1, capacity=[models.capacity.M_max,models.capacity.N_max],
            policy_schema=models.schema_identity, validity=EXPLICIT_VALIDITY_V1, mapping=PREFIX_MAPPING_V1,
            action_codec=BOUNDED_ACTION_CODEC_V1, no_claim=models.capacity.N_max, actor_slot_order=list(self.names),
            actor_dimension=models.capacity.actor_dimension, critic_dimension=models.capacity.critic_dimension,
            model_args=copy.deepcopy(model_args), algo_args=copy.deepcopy(algo_args),
            buffer_semantics={k:buffer_args[k] for k in ("episode_length","n_rollout_threads","gamma","gae_lambda","use_gae","use_proper_time_limits")},
            reward_contract=reward_contract, schedule=dict(kind="linear",total_update_count=total_update_count),
            rng_sources=list(self.rng_sources), generator_names=list(self.generators),
            actor_order=dict(rule="base_seed_plus_next_update_index_minus_one",base_seed=order_seed_base))
        self.actor_steps = dict.fromkeys(self.names,0)
        if models.capacity.observation_vnext:
            from . import assignment_observation_vnext as vnext
            self.semantic_config.update(validity=vnext.VALIDITY, observation=vnext.semantics())
        self.critic_steps = 0
        self.metadata = dict(schema=BOUNDED_CHECKPOINT_V1, actor_sample_counts=[0]*len(self.names),
            consumed_d12=0, completed_episodes=0, interrupted_episodes=0, restart_count=0, restart_events=[],
            last_transaction=None, last_consumed_rollout=[], actual_instances=[], episode_active=[],
            final_source=None, checkpoint_kind=None)
        self.active_rollout = None
        self.last_update = None
        self.needs_restart = False

    def _components(self):
        actors = tuple((name,actor.actor) for name,actor in zip(self.names,self.models.actors))
        optimizers = tuple((name,actor.actor_optimizer) for name,actor in zip(self.names,self.models.actors))
        for (_,module),(_,optimizer) in zip(actors,optimizers):
            _require(tuple(id(p) for p in module.parameters()) == tuple(id(p) for g in optimizer.param_groups for p in g["params"]),
                     "Actor Adam parameter binding mismatch")
        critic = self.models.critic
        _require(tuple(id(p) for p in critic.critic.parameters()) ==
                 tuple(id(p) for g in critic.critic_optimizer.param_groups for p in g["params"]), "Critic Adam parameter binding mismatch")
        return dict(actor_modules=actors,actor_optimizers=optimizers,critic_module=critic.critic,
                    critic_optimizer=critic.critic_optimizer,value_normalizer=self.value_normalizer)

    def _rng_state(self):
        result = {}
        if "python" in self.rng_sources:
            result["python"] = random.getstate()
        if "numpy" in self.rng_sources:
            name,keys,pos,gauss,cached = np.random.get_state()
            result["numpy"] = (name,keys.tolist(),int(pos),int(gauss),float(cached))
        if "torch_cpu" in self.rng_sources:
            result["torch_cpu"] = torch.get_rng_state().clone()
        result["generators"] = {name:g.get_state().clone() for name,g in self.generators.items()}
        return result

    def state_dict(self):
        return dict(schema=checkpoint.OPTIMIZATION_CONTINUATION_STATE_V1,
            actor_step_counts=dict(self.actor_steps),critic_step_count=self.critic_steps,
            payload=dict(metadata=copy.deepcopy(self.metadata),rng=self._rng_state(),
                         next_actor_order_seed=self.order_seed_base+self.progression.state.next_update_index-1))

    def validate_checkpoint_state(self, state, progression, *, optimizer_states=None, critic_optimizer_state=None):
        checkpoint._require_exact_keys("bounded continuation payload",state["payload"],
                                       {"metadata","rng","next_actor_order_seed"})
        payload, meta = state["payload"], state["payload"]["metadata"]
        checkpoint._require_exact_keys("bounded runtime metadata",meta,set(self.metadata))
        _require(meta["schema"] == BOUNDED_CHECKPOINT_V1 and meta["checkpoint_kind"] in (STRICT_BOUNDARY,OPTIMIZATION_STATE),
                 "bounded checkpoint kind/schema mismatch")
        _require(progression.total_update_count == self.progression.state.total_update_count
                 and payload["next_actor_order_seed"] == self.order_seed_base+progression.next_update_index-1,
                 "order RNG derivation/progression mismatch")
        tx=meta["last_transaction"]
        _require(type(tx) is dict and tx["completed_update"] == progression.completed_update_index
                 and tx["s10"] is True and tx["order_seed"] == self.order_seed_base+progression.completed_update_index-1,
                 "checkpoint does not bind the last real completed update")
        # Saved groups retain the LR used by the completed update. The next
        # position is applied only before the next collection (Phase B convention).
        used_position=checkpoint.OptimizationProgressionState.after_update(
            progression.completed_update_index-1,progression.total_update_count)
        saved_actors=optimizer_states if optimizer_states is not None else tuple(
            (name,a.actor_optimizer.state_dict()) for name,a in zip(self.names,self.models.actors))
        saved_critic=critic_optimizer_state if critic_optimizer_state is not None else self.models.critic.critic_optimizer.state_dict()
        actor_lr=checkpoint.linear_lr_for_next_update(self.semantic_config["model_args"]["lr"],used_position)
        critic_lr=checkpoint.linear_lr_for_next_update(self.semantic_config["model_args"]["critic_lr"],used_position)
        _require(all(g["lr"] == actor_lr for _,optimizer in saved_actors for g in optimizer["param_groups"])
                 and all(g["lr"] == critic_lr for g in saved_critic["param_groups"]),
                 "saved optimizer LR disagrees with completed schedule position")
        _require(tuple(state["actor_step_counts"]) == self.names and len(meta["actor_sample_counts"]) == len(self.names),
                 "capacity actor continuation order mismatch")
        for value in (*meta["actor_sample_counts"],meta["consumed_d12"],meta["completed_episodes"],
                      meta["interrupted_episodes"],meta["restart_count"]):
            _require(type(value) is int and value >= 0,"invalid sample/episode progression")
        _require(meta["consumed_d12"] == progression.completed_update_index*self.buffer_args["episode_length"]*self.buffer_args["n_rollout_threads"],
                 "consumed D12 and completed fixed-size update history disagree")
        _require(all(n <= meta["consumed_d12"] for n in meta["actor_sample_counts"]),
                 "Actor sample counts exceed consumed D12")
        _require(bool(meta["episode_active"]) and all(type(x) is bool for x in meta["episode_active"]),
                 "saved episode status missing")
        _require(meta["checkpoint_kind"] != STRICT_BOUNDARY or not any(meta["episode_active"]),
                 "strict checkpoint cannot interrupt an active episode")
        rng=payload["rng"]
        _require(set(rng) == set(self.rng_sources)|{"generators"} and tuple(rng["generators"]) == tuple(self.generators),
                 "RNG source inventory mismatch")
        # Validate on private generators: validation must not consume live RNG.
        if "python" in rng:
            random.Random().setstate(rng["python"])
        if "numpy" in rng:
            ns=list(rng["numpy"]); ns[1]=np.asarray(ns[1],dtype=np.uint32)
            np.random.RandomState().set_state(tuple(ns))
        if "torch_cpu" in rng:
            torch.Generator(device="cpu").set_state(rng["torch_cpu"])
        for value in rng["generators"].values():
            torch.Generator(device="cpu").set_state(value)

    def load_state_dict(self,state):
        """Apply validated continuation or the original loader's rollback backup."""
        payload=state["payload"]
        self.actor_steps=dict(state["actor_step_counts"])
        self.critic_steps=state["critic_step_count"]
        self.metadata=copy.deepcopy(payload["metadata"])
        rng=payload["rng"]
        if "python" in rng:
            random.setstate(rng["python"])
        if "numpy" in rng:
            ns=list(rng["numpy"]); ns[1]=np.asarray(ns[1],dtype=np.uint32)
            np.random.set_state(tuple(ns))
        if "torch_cpu" in rng:
            torch.set_rng_state(rng["torch_cpu"])
        for name,value in rng["generators"].items():
            self.generators[name].set_state(value)

    def begin_rollout(self, history, *, restart=False):
        """Bind supplied empty history; does not step/reset an environment."""
        _require(self.active_rollout is None and not self.guard.snapshot().poisoned,
                 "previous rollout/update is unfinished or poisoned")
        _require(history.next_slot == 0 and history.K == self.buffer_args["episode_length"]
                 and history.E == self.buffer_args["n_rollout_threads"],"history K/E mismatch")
        _require(all(getattr(history.critic_buffer,key) == self.buffer_args[key]
                     for key in ("gamma","gae_lambda","use_gae","use_proper_time_limits")),
                 "history GAE settings differ from checkpoint semantics")
        self.models.validate_observation(history._current.observation)
        _require(not self.needs_restart or restart,"loaded optimization state starts in a new episode, not old physical state")
        _require(self.progression.state.next_update_index <= self.progression.state.total_update_count,"schedule is complete")
        if restart:
            _require(all(e == -1 for e in history._current.observation.actual.canonical_identity.transition_generations),
                     "restart must bind a new unstepped episode")
            interrupted=sum(self.metadata["episode_active"])
            self.metadata["restart_count"]+=1
            self.metadata["interrupted_episodes"]+=interrupted
            self.metadata["restart_events"].append(dict(kind="optimization_restart",interrupted_episodes=interrupted,
                previous_source=copy.deepcopy(self.metadata["final_source"]),
                new_source=_actual_manifest(history._current.observation),generated_reward=0,generated_terminal=False))
        self.needs_restart=False
        for actor in self.models.actors:
            lr=checkpoint.linear_lr_for_next_update(float(self.semantic_config["model_args"]["lr"]),self.progression.state)
            for group in actor.actor_optimizer.param_groups:
                group["lr"]=lr
        for group in self.models.critic.critic_optimizer.param_groups:
            group["lr"]=checkpoint.linear_lr_for_next_update(float(self.semantic_config["model_args"]["critic_lr"]),self.progression.state)
        self.guard.mark_rollout_or_update_started()
        self.active_rollout=BoundedLearningRollout(history=history,models=self.models,value_normalizer=self.value_normalizer)
        return self.active_rollout

    def update(self, *, repository_head, update_id):
        """One real R3-B transaction; no collection or repeat loop."""
        owner=self.active_rollout
        _require(owner is not None,"no owned rollout to update")
        try:
            owner.freeze_returns()
            binding=BoundedReviewedUpdate(rollout=owner,algo_args=self.algo_args,repository_head=repository_head,
                update_id=update_id,order_seed=self.order_seed_base+self.progression.state.next_update_index-1,
                progression=self.progression)
            transaction=binding.execute_once()
            R5.validate_quiescence_claim_v1(transaction.quiescence_evidence)
            h=owner.history
            for i,name in enumerate(self.names):
                self.actor_steps[name]+=owner.counter.actor_step_by_actor[i]
                self.metadata["actor_sample_counts"][i]+=int(h.actor_storages[i].sample_present.sum())
            self.critic_steps+=owner.counter.critic_step_executed
            self.metadata["consumed_d12"]+=h.K*h.E
            self.metadata["completed_episodes"]+=sum(sum(x is not None for x in r.terminal_correlation.records) for r in h.records)
            self.metadata["last_consumed_rollout"]=[dict(slot=r.rollout_slot,keys=r.transition_keys,
                mapping_identity=r.instance.mapping_identity,behavior_version=r.behavior_policy_version) for r in h.records]
            self.metadata["actual_instances"]=[_actual_manifest(r.effective.resolver_result.receipt.sample.decision.observation)
                                                for r in h.records]
            self.metadata["episode_active"]=(h.records[-1].terminal_correlation.termination_reason[:,0] == 0).tolist()
            self.metadata["final_source"]=_actual_manifest(h._current.observation)
            self.metadata["checkpoint_kind"]=OPTIMIZATION_STATE if any(self.metadata["episode_active"]) else STRICT_BOUNDARY
            self.metadata["last_transaction"]=dict(update_id=update_id,completed_update=self.progression.state.completed_update_index,
                s10=True,receipt_digest=transaction.evidence_digest,order=list(binding.order.actor_order),
                order_seed=binding.order.rng_seed,order_evidence=digest(binding.order),
                repository_head=repository_head,source_hashes=[(s.path,s.sha256) for s in binding.authority.base_authority.repo_source_hashes],
                installed_harl_hashes=[(s.path,s.sha256) for s in binding.authority.base_authority.installed_harl_source_hashes],
                checkpoint_source_hashes=[(str(p),hashlib.sha256(p.read_bytes()).hexdigest())
                                          for p in (Path(__file__),Path(checkpoint.__file__))])
            self.last_update=binding
            self.active_rollout=None
            self.guard.mark_update_complete()
            return transaction
        except BaseException:
            self.guard.mark_update_failed()
            raise

    def save(self, checkpoint_root, *, kind, failure_injector=None):
        _require(self.active_rollout is None and self.last_update is not None,"save requires this process's completed Reviewed update")
        binding=self.last_update
        _require(binding.rollout.route_state.machine.current is B2RUpdateStageV1.S10_QUIESCENT
                 and not binding.rollout.route_state.route_poisoned
                 and binding.progression_after == self.progression.state,"save boundary/progression differs from S10")
        R5.validate_quiescence_claim_v1(binding.transaction.quiescence_evidence)
        _require(kind in (STRICT_BOUNDARY,OPTIMIZATION_STATE)
                 and (kind != STRICT_BOUNDARY or not any(self.metadata["episode_active"])),"invalid checkpoint episode boundary")
        state=self.state_dict()
        state["payload"]["metadata"]["checkpoint_kind"]=kind
        self.validate_checkpoint_state(state,self.progression.state)
        return checkpoint.save_optimization_checkpoint(checkpoint_root=checkpoint_root,boundary=self.guard.snapshot(),
            **self._components(),progression=self.progression.state,semantic_config=self.semantic_config,
            continuation_state=state,failure_injector=failure_injector)

    def load(self, checkpoint_path, *, apply_failure_injector=None):
        _require(self.active_rollout is None,"cannot load over an unconsumed rollout")
        result=checkpoint.load_optimization_checkpoint(checkpoint_path,expected_semantic_config=self.semantic_config,
            **self._components(),progression_tracker=self.progression,runtime_guard=self.guard,
            continuation_target=self,apply_failure_injector=apply_failure_injector)
        self.needs_restart=True
        self.last_update=None
        return result

    def validate(self, checkpoint_path):
        return checkpoint.validate_optimization_checkpoint(checkpoint_path,expected_semantic_config=self.semantic_config,
            **self._components(),continuation_validator=self.validate_checkpoint_state)

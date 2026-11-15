"""Actor-only export and fresh-process CPU verification; no simulator or training."""
import argparse
import hashlib
import json
from pathlib import Path


def state_digest(state):
    value = hashlib.sha256()
    for name, tensor in sorted(state.items()):
        value.update(name.encode())
        value.update(str((tensor.dtype, tuple(tensor.shape))).encode())
        value.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return value.hexdigest()


def actor_outputs(actors, probes):
    import torch
    result = []
    for row in probes:
        actor = actors[row['actor_id']]
        actor.prep_rollout()
        obs = torch.tensor([row['observation']], dtype=torch.float32)
        available = torch.tensor([row['available']], dtype=torch.float32)
        rnn, masks = torch.zeros((1, 1, 256)), torch.ones((1, 1))
        with torch.inference_mode():
            action, _, _ = actor.get_actions(obs, rnn, masks, available, deterministic=True)
            _, _, distribution = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
        result.append(dict(slot=row['slot'], actor_id=row['actor_id'],
            probabilities=distribution.probs[0].tolist(), deterministic_action=int(action.item())))
    return result


def save_snapshot(directory, label, models, semantics):
    import torch
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/(label + '_actors.pt')
    if path.exists():
        raise FileExistsError(path)
    states = [dict((k, v.detach().cpu().clone()) for k, v in a.actor.state_dict().items()) for a in models.actors]
    torch.save(states, path)
    manifest = dict(semantics, snapshot=label, actor_only=True, optimizer_included=False,
        actor_state_sha256=[state_digest(s) for s in states], file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        tensors=[{k: dict(shape=list(v.shape), dtype=str(v.dtype)) for k, v in s.items()} for s in states],
        actor_constructor_args=models.manifest['model_args'], dimensions=[145, 143, 5],
        mode='eval', device='cpu')
    (directory/(label + '_manifest.json')).write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding='utf-8')
    return manifest


class InferenceActor:
    """Original HARL policy network without the training algorithm/optimizer."""
    def __init__(self, args, obs_space, action_space, device):
        from harl.models.policy_models.stochastic_policy import StochasticPolicy
        self.actor = StochasticPolicy(args, obs_space, action_space, device=device)

    def prep_rollout(self):
        self.actor.eval()

    def get_actions(self, obs, rnn_states, masks, available_actions=None, deterministic=True):
        if deterministic is not True:
            raise ValueError('Frozen inference cannot sample stochastic actions')
        return self.actor(obs, rnn_states, masks, available_actions, deterministic=True)


def load_snapshot(directory, label, *, inference_only=False):
    import gymnasium as gym
    import numpy as np
    import torch
    if inference_only:
        constructor = InferenceActor
    else:
        from harl.algorithms.actors.happo import HAPPO
        constructor = HAPPO
    directory = Path(directory)
    manifest = json.loads((directory/(label+'_manifest.json')).read_text(encoding='utf-8'))
    path = directory/(label+'_actors.pt')
    if hashlib.sha256(path.read_bytes()).hexdigest() != manifest['file_sha256']:
        raise ValueError('Snapshot file digest mismatch')
    states = torch.load(path, map_location='cpu', weights_only=True)
    if len(states) != 2 or manifest['dimensions'] != [145, 143, 5]:
        raise ValueError('Fixed actor schema mismatch')
    actors = []
    for index, state in enumerate(states):
        actor = constructor(manifest['actor_constructor_args'],
            gym.spaces.Box(-np.inf, np.inf, shape=(145,), dtype=np.float32), gym.spaces.Discrete(5),
            device=torch.device('cpu'))
        expected = actor.actor.state_dict()
        if set(state) != set(expected) or any(state[k].dtype != expected[k].dtype or state[k].shape != expected[k].shape
                or not bool(torch.isfinite(state[k]).all()) for k in expected):
            raise ValueError('Strict keys/dtype/shape/finite check failed')
        actor.actor.load_state_dict(state, strict=True)
        actor.prep_rollout()
        if inference_only:
            actor.actor.requires_grad_(False)
        if state_digest(actor.actor.state_dict()) != manifest['actor_state_sha256'][index]:
            raise ValueError('Full weight comparison failed')
        if not any(isinstance(m, torch.nn.LayerNorm) and tuple(m.normalized_shape) == (145,) for m in actor.actor.modules()):
            raise ValueError('Input LayerNorm missing')
        actors.append(actor)
    return tuple(actors), manifest


def verify(directory, *, labels=('W0', 'W1')):
    import math
    import os
    import torch
    directory = Path(directory)
    reference = json.loads((directory/'actual_dvm_probes.json').read_text(encoding='utf-8'))
    result = dict(status='PASS' if labels == ('W0', 'W1') else 'W0_ONLY_PASS_W1_NOT_VERIFIED',
        pid=os.getpid(), evidence='fresh independent CPU process',
        actual_dvm_count=len(reference['probes']), snapshots={}, source_kind=reference['source_kind'])
    loaded, manifests = {}, {}
    for label in labels:
        actors, manifest = load_snapshot(directory, label)
        manifests[label] = manifest
        outputs = actor_outputs(actors, reference['probes'])
        if len(outputs) != len(reference[label]):
            raise ValueError('Probe count mismatch')
        maximum = 0.
        for expected, actual in zip(reference[label], outputs):
            delta = float((torch.tensor(expected['probabilities'])-torch.tensor(actual['probabilities'])).abs().max())
            maximum = max(maximum, delta)
            if delta > 1e-7 or expected['deterministic_action'] != actual['deterministic_action']:
                raise ValueError(label+' in-memory/reload output mismatch')
        result['snapshots'][label] = dict(strict_load=True, full_weights_equal=True,
            layernorm_preserved=True, eval_mode=True, max_probability_error=maximum,
            deterministic_actions_equal=True, actor_state_sha256=manifest['actor_state_sha256'])
        loaded[label] = outputs
    for key in (() if labels != ('W0', 'W1') else ('profile', 'source_authority', 'run_id', 'source_kind', 'initialization_seed',
                'sampling_rng', 'sampling_rng_state_before_collection', 'order_seed', 'actor_constructor_args')):
        if manifests['W0'].get(key) != manifests['W1'].get(key):
            raise ValueError('W0/W1 semantic manifest mismatch: '+key)
    for probe, output in zip(reference['probes'], loaded['W0']):
        if abs(math.exp(probe['behavior_logprob'])-output['probabilities'][probe['raw_action']]) > 1e-7:
            raise ValueError('Stored behavior logprob differs from the reloaded W0 distribution')
    result['historical_behavior_probability_equal'] = True
    if labels != ('W0', 'W1'):
        result['W0_vs_W1'] = dict(status='NOT_RUN_W1_NOT_AVAILABLE', behavioral_comparison=None)
    elif reference['probes']:
        result['W0_vs_W1'] = dict(max_probability_change=max(abs(a-b) for x, y in zip(loaded['W0'], loaded['W1'])
            for a, b in zip(x['probabilities'], y['probabilities'])),
            deterministic_action_changes=sum(x['deterministic_action'] != y['deterministic_action']
                for x, y in zip(loaded['W0'], loaded['W1'])))
    else:
        result['W0_vs_W1'] = dict(status='NO_ACTUAL_DVM_OBSERVATIONS', behavioral_comparison=None)
    name = 'independent_cpu_reload_result.json' if labels == ('W0', 'W1') else 'independent_cpu_W0_reload_result.json'
    (directory/name).write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--snapshot', choices=('W0', 'W0_W1'), default='W0_W1')
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, labels=('W0',) if args.snapshot == 'W0' else ('W0', 'W1')), indent=2))

"""Frozen B-W1 inference over the existing canonical decision bundle; no learner."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/shared_learning'
METHOD = 'frozen_W1'
VERSION = 'cr12_shared_frozen_w1_provider_v1'
SOURCES = {'scripts/environments/'+n+'.py' for n in (
    '_cr12_shared_frozen_policy', '_cr12_shared_actor_snapshot', 'prepare_cr12_shared_learning')}
TESTS = {'source/isaaclab_tasks/test/test_cr12_shared_frozen_policy.py'}


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snapshot_identity():
    manifest = json.loads((SOURCE/'W1_manifest.json').read_text(encoding='utf-8'))
    result = json.loads((SOURCE/'learning_result.json').read_text(encoding='utf-8'))
    if (manifest['snapshot'] != 'W1' or manifest['source_kind'] != 'cr12_runtime'
            or manifest['update_state'] != 'S10_COMPLETE' or not manifest['actor_only']
            or manifest['optimizer_included'] or result['update_count'] != 1
            or result['status'] != 'W1_EXPORTED' or result['binding_state'] != 'COMPLETE'
            or result['progression_before']['completed_update_index'] != 0
            or result['progression_after']['completed_update_index'] != 1
            or manifest['progression'] != result['progression_after']):
        raise ValueError('W1 must originate from the accepted real B transaction/S10')
    file_sha = sha(SOURCE/'W1_actors.pt')
    if file_sha != manifest['file_sha256']:
        raise ValueError('Original W1 file digest differs')
    return dict(policy_source=METHOD, inference_mode='deterministic', training_updates=0,
        snapshot_directory=str(SOURCE), file_sha256=file_sha, manifest_sha256=sha(SOURCE/'W1_manifest.json'),
        actor_state_sha256=manifest['actor_state_sha256'], initialization_seed=20261114,
        source_run=manifest['run_id'], update_state=manifest['update_state'], progression=manifest['progression'])


class FrozenW1ExecutionContract:
    METHOD = METHOD
    SOLVER_SEED = None
    SHARED_LEARNED_EVAL = True
    SHARED_LEARNING = False

    def __init__(self, base):
        self.base = base
        self.frozen_policy = snapshot_identity()

    def __getattr__(self, name): return getattr(self.base, name)

    def profile_manifest(self):
        return dict(self.base.profile_manifest(), method=self.METHOD, shared_learned_eval=self.frozen_policy,
            scope='one frozen W1 deterministic native evaluation; no learner, update, or W2')

    def execution_conditions(self):
        return dict(self.base.execution_conditions(), qualification_scope=self.profile_manifest()['scope'])

    def contract_sha256(self):
        return hashlib.sha256(json.dumps(self.profile_manifest(), sort_keys=True, separators=(',', ':')).encode()).hexdigest()


class InferenceOnlyGuard:
    """Observe and reject training/sampling entrypoints; does not alter controls."""
    def __enter__(self):
        import torch
        from contextlib import ExitStack
        from unittest.mock import patch
        from harl.common.valuenorm import ValueNorm
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_event_training_adapter import Cr12ReviewedUpdateBindingV1
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_rollout_seal import Cr12CommittedPrefixJournalV1
        self.stack = ExitStack()
        self.counts = {}
        for obj, name, key in ((torch.Tensor, 'backward', 'Tensor.backward'),
                (torch.autograd, 'backward', 'autograd.backward'), (torch.optim.Adam, '__init__', 'Adam.construct'),
                (torch.optim.Adam, 'step', 'Adam.step'), (ValueNorm, 'update', 'ValueNorm.update'),
                (torch.distributions.Categorical, 'sample', 'Categorical.sample'),
                (Cr12ReviewedUpdateBindingV1, 'execute_once', 'reviewed_update'),
                (Cr12CommittedPrefixJournalV1, 'seal_completed_prefix', 'training_rollout_seal')):
            self.counts[key] = 0
            def denied(*args, _key=key, **kwargs):
                self.counts[_key] += 1
                raise RuntimeError('Frozen W1 inference forbids '+_key)
            self.stack.enter_context(patch.object(obj, name, denied))
        return self

    def close(self): self.stack.close()


class FrozenW1Provider:
    def __init__(self, *, contract, output_dir, source_kind='cr12_runtime'):
        import random
        import numpy as np
        import torch
        from _cr12_shared_actor_snapshot import load_snapshot, state_digest
        from _cr12_shared_learning_profile import build_learning_profile
        self.output = Path(output_dir)/'frozen_policy'
        if SOURCE == self.output or SOURCE in self.output.parents:
            raise ValueError('Original B snapshot directory is read-only')
        self.output.mkdir(parents=True, exist_ok=True)
        self.identity_record = snapshot_identity()
        if self.identity_record != contract.frozen_policy:
            raise ValueError('Frozen W1 source changed after input binding')
        expected = build_learning_profile(contract.base)
        manifest = json.loads((SOURCE/'W1_manifest.json').read_text(encoding='utf-8'))
        if manifest['profile'] != expected.to_metadata() or manifest['actor_constructor_args'] != expected.model_args():
            raise ValueError('Canonical observation/order/action/Actor architecture differs from W1')
        random.seed(20261114); np.random.seed(20261114); torch.random.default_generator.manual_seed(20261114)
        self.guard = InferenceOnlyGuard().__enter__()
        try:
            with torch.random.fork_rng(devices=[]):
                self.actors, self.manifest = load_snapshot(SOURCE, 'W1', inference_only=True)
            self.before = [state_digest(a.actor.state_dict()) for a in self.actors]
        except BaseException:
            self.guard.close()
            raise
        self.calls = [0, 0]
        self.last_call = None
        self.closed = False
        self.state = dict(status='W1_STRICTLY_LOADED', source_kind=source_kind, **self.identity_record,
            actor_state_before=self.before, actor_only=True, critic_created=False, optimizer_created=False,
            training_trajectory_created=False, training_progression=False, W2_created=False)
        self.persist()

    def identity(self):
        return dict(method=METHOD, provider=VERSION, solver_seed=None, policy_source=METHOD,
            inference_mode='deterministic', training_updates=0)

    def select(self, bundle):
        import torch
        from _cr12_shared_actor_snapshot import state_digest
        if self.closed: raise RuntimeError('Frozen inference session already closed')
        raw = bundle.forced_action_id[..., 0].clone()
        logprob = torch.zeros((1, 2, 1), dtype=torch.float32)
        probabilities = [None, None]
        observations = bundle.evidence_snapshot.actor_obs
        rng = torch.get_rng_state().clone()
        for r in (0, 1):
            if not bool(bundle.decision_valid_mask[0, r, 0]): continue
            actor = self.actors[r]
            if actor.actor.training or any(p.requires_grad for p in actor.actor.parameters()):
                raise RuntimeError('Frozen Actor must remain eval and gradient-disabled')
            obs = observations[:, r]; available = bundle.available_actions_bool[:, r].float()
            rnn, masks = torch.zeros((1, 1, 256)), torch.ones((1, 1))
            with torch.inference_mode():
                action, lp, _ = actor.get_actions(obs, rnn, masks, available, deterministic=True)
                _, _, dist = actor.actor.evaluate_actions(obs, rnn, action, masks, available)
            raw[0, r] = action.item(); logprob[0, r, 0] = lp.item()
            probabilities[r] = dist.probs[0].tolist()
            self.calls[r] += 1
        if not torch.equal(rng, torch.get_rng_state()):
            raise RuntimeError('Deterministic inference consumed sampling RNG')
        self.last_call = dict(actor_calls=list(self.calls), probabilities=probabilities,
            observation_sha256=state_digest({'actor_observations': observations}),
            actor_state_sha256=self.before, snapshot_file_sha256=self.identity_record['file_sha256'],
            snapshot_manifest_sha256=self.identity_record['manifest_sha256'], no_grad=True, rng_unchanged=True)
        return raw, logprob

    def record(self, row):
        if any(x[0] for x in row['decision_valid'][0]):
            names=('block_index','source_step','source_time','domain_identity','window_identity','store_version',
                'decision_valid','legal_mask','raw','decoded','effective','resolution','bindings','actor_observation',
                'behavior_logprob','policy_state','policy_observation_identity','frozen_inference')
            with (self.output/'decisions.jsonl').open('a', encoding='utf-8') as f:
                f.write(json.dumps({k:row[k] for k in names}, allow_nan=False)+'\n')

    def persist(self):
        self.state.update(actor_calls=list(self.calls), forbidden_operation_counts=dict(self.guard.counts))
        (self.output/'deployment_result.json').write_text(json.dumps(self.state, indent=2, allow_nan=False), encoding='utf-8')

    def finish(self, *, complete, failure=None):
        if self.closed: return
        from _cr12_shared_actor_snapshot import state_digest
        after = [state_digest(a.actor.state_dict()) for a in self.actors]
        unchanged = after == self.before and snapshot_identity() == self.identity_record
        self.state.update(status='FROZEN_INFERENCE_COMPLETE' if complete else 'FROZEN_PREFIX_PRESERVED',
            execution_complete=bool(complete), failure=failure, actor_state_after=after, weights_unchanged=unchanged,
            no_forbidden_operations=not any(self.guard.counts.values()))
        self.persist(); self.guard.close(); self.closed = True
        if not unchanged or any(self.guard.counts.values()):
            raise RuntimeError('Frozen inference parameters or no-training contract changed')

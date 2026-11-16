"""CPU-only S2 queries on retained C observations; never creates a simulator or learner.

Uses the existing strict Actor loader and original HARL deterministic API. Outputs
are derived evidence in a fresh directory; all source files remain read-only.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import csv
import hashlib
import importlib.abc
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TASK = ROOT / 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator'
FORBIDDEN = {'omni', 'carb', 'isaacsim', 'isaaclab', 'pxr', 'warp', 'usdrt', 'cupy', 'cuda'}
# Same absolute probability tolerance as the existing frozen business reviewer.
ATOL = 1e-7


class NoNative(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in FORBIDDEN:
            raise ImportError('S2_CPU_ONLY forbids ' + fullname)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)


def stats(values):
    import numpy as np
    x = np.asarray(values, dtype=np.float64)
    if not len(x):
        return None
    return dict(n=len(x), minimum=float(x.min()), p05=float(np.quantile(x, .05)),
                median=float(np.median(x)), p95=float(np.quantile(x, .95)),
                maximum=float(x.max()), mean=float(x.mean()), first=float(x[0]), last=float(x[-1]))


def query(actor, observation, mask):
    import torch
    obs = torch.tensor([observation], dtype=torch.float32)
    available = torch.tensor([mask], dtype=torch.float32)
    rnn, alive = torch.zeros((1, 1, 256)), torch.ones((1, 1))
    with torch.inference_mode():
        action, logprob, _ = actor.get_actions(obs, rnn, alive, available, deterministic=True)
        _, _, distribution = actor.actor.evaluate_actions(obs, rnn, action, alive, available)
    probabilities = distribution.probs[0].numpy().copy()
    require(bool(torch.isfinite(distribution.probs).all()) and bool(torch.isfinite(logprob).all()),
            'Nonfinite inference')
    return probabilities, int(action.item()), float(logprob.item())


def layout_from_manifest(manifest):
    layout, offset = [], 0
    sizes = {'M': 2, 'N': 4, 'M+1': 3, 'N+1': 5}
    for block in manifest['profile']['schema']['actor_schema']['blocks']:
        shape = [sizes[x] if isinstance(x, str) else x for x in block['shape']]
        width = math.prod(shape)
        layout.append(dict(name=block['name'], start=offset, stop=offset + width,
                           shape=shape, columns=block['column_order'],
                           normalization=block['normalization_rule']))
        offset += width
    require(offset == 145, 'Actor schema width')
    return layout


def audit_observation(row, layout, horizon):
    """Check saved semantics against the source-defined projection, never replace inputs."""
    import numpy as np
    obs = np.asarray(row['actor_observation'], dtype=np.float32)
    require(obs.shape == (1, 2, 145) and bool(np.isfinite(obs).all()), 'Observation shape/finite')
    require(np.array_equal(obs[0, :, :2], np.eye(2, dtype=np.float32)), 'Actor ordering')
    require(np.array_equal(obs[0, 0, 2:], obs[0, 1, 2:]), 'Shared canonical state differs by Actor')
    blocks = {b['name']: obs[0, 0, b['start']:b['stop']].reshape(b['shape']) for b in layout[1:]}
    state = row['policy_state']
    tasks, robots, owners = (np.array(state[k][0]) for k in ('task_state', 'robot_state', 'ownership'))
    require(np.array_equal(blocks['task_lifecycle_state'], np.eye(6)[tasks]), 'Task one-hot')
    require(np.array_equal(blocks['global_robot_lifecycle_state'][:, :4], np.eye(4)[robots]), 'Robot state')
    require(np.array_equal(blocks['global_robot_lifecycle_state'][:, 4], robots != 3), 'Robot availability')
    require(np.array_equal(blocks['task_ownership'], np.eye(3)[np.where(owners < 0, 2, owners)]), 'Owner one-hot')
    current = np.array([int(np.flatnonzero(owners == r)[0]) if (owners == r).any() else 4 for r in (0, 1)])
    require(np.array_equal(blocks['current_robot_owned_task'], np.eye(5)[current]), 'Owned task one-hot')
    require(float(obs[0, 0, -1]) == float(np.float32(row['block_index'] - 1) / np.float32(horizon)),
            'Recorded progress disagrees with completed D12 count / horizon')
    failed, feasible = blocks['failed_pair_state'], blocks['explicit_physical_feasibility']
    require(bool(np.isin(failed, [0, 1]).all() and np.isin(feasible, [0, 1]).all()), 'Pair fields not binary')
    # Independent audit of the existing I2 predicates; inference always uses the saved mask.
    legal = ((robots == 1)[:, None] & (tasks == 0)[None, :] & (owners == -1)[None, :]
             & ~failed.astype(bool) & feasible.astype(bool))
    dvm = (robots == 1) & legal.any(axis=1)
    expected = np.zeros((2, 5), dtype=bool)
    expected[:, :4] = legal
    expected[:, 4] = robots != 0
    for robot in (0, 1):
        if robots[robot] == 0:
            require(current[robot] < 4, 'Executing row without owner')
            expected[robot, current[robot]] = True
    require(np.array_equal(expected, row['legal_mask'][0]), 'Saved mask vs I2 semantics')
    require(np.array_equal(dvm, np.asarray(row['decision_valid'])[0, :, 0]), 'Saved DVM vs I2 semantics')
    return obs


def summarize(rows):
    result = dict(count=len(rows), actors=dict(Counter(str(x['actor']) for x in rows)))
    if not rows:
        return result
    result.update(block_first=rows[0]['block'], block_last=rows[-1]['block'],
                  action_changes=sum(x['action_W0'] != x['action_W1'] for x in rows),
                  pair_order_flips=sum(x['margin_W0'] * x['margin_W1'] < 0 for x in rows if x['two_actions']),
                  any_legal_pair_order_flip_rows=sum(x['legal_pair_order_flips'] > 0 for x in rows),
                  legal_pair_order_flips=sum(x['legal_pair_order_flips'] for x in rows),
                  no_claim_W0=sum(x['action_W0'] == 4 for x in rows),
                  no_claim_W1=sum(x['action_W1'] == 4 for x in rows))
    for key in ('p_no_claim_W0', 'p_no_claim_W1', 'delta_p_no_claim', 'margin_W0', 'margin_W1', 'delta_margin',
                'no_claim_minus_best_task_W0', 'no_claim_minus_best_task_W1'):
        result[key] = stats([x[key] for x in rows if x[key] is not None])
    return result


def observations_summary(rows, originals, layout):
    import numpy as np
    result = {}
    for actor in (0, 1):
        chosen = [x for x in rows if x['actor'] == actor]
        if not chosen:
            continue
        x = np.asarray([originals[v['block']]['actor_observation'][0][actor] for v in chosen], dtype=np.float32)
        groups = {}
        for block in layout:
            lo, hi = block['start'], block['stop']
            span = np.ptp(x[:, lo:hi], axis=0)
            groups[block['name']] = dict(start=lo, stop=hi, changed_exact=int((span > 0).sum()),
                changed_over_1e_6=int((span > 1e-6).sum()), maximum_range=float(span.max()),
                range_by_dimension=span.tolist(), first_to_last_linf=float(np.abs(x[-1, lo:hi] - x[0, lo:hi]).max()))
        progress = x[:, -1].astype(float)
        margin = np.array([v['no_claim_minus_best_task_W1'] for v in chosen])
        correlation = float(np.corrcoef(progress, margin)[0, 1]) if len(x) > 1 and np.ptp(margin) > 0 else None
        result[str(actor)] = dict(rows=len(x), groups=groups, progress=stats(progress),
                                 progress_margin_pearson=correlation, correlation_is_not_causation=True)
    return result


def training_evidence(directory, actors):
    import numpy as np
    learning = read(directory / 'learning_result.json')
    probes = read(directory / 'actual_dvm_probes.json')
    slots = [json.loads(line) for line in (directory / 'committed_slots.jsonl').read_text().splitlines()]
    require([x['slot'] for x in slots] == list(range(878)), 'B committed slot sequence')
    require(sum(bool(x['terminal']) for x in slots) == 1 and slots[-1]['terminal'], 'B terminal')
    require(all(abs(x['reward'] - (len(x['completions']) - .004*x['seconds'])) < 1e-12 for x in slots), 'B reward ledger')
    decisions, maximum = [], 0.
    for i, probe in enumerate(probes['probes']):
        r, slot, raw = probe['actor_id'], probe['slot'], probe['raw_action']
        require(slots[slot]['raw'][0][r][0] == raw, 'B probe/slot raw')
        require(slots[slot]['behavior_logprob'][0][r][0] == probe['behavior_logprob'], 'B probe/slot logprob')
        item = dict(actor=r, slot=slot, block=slot+1, sampled_action=raw,
                    behavior_logprob=probe['behavior_logprob'], mask=probe['available'],
                    recorded_return='NOT_AVAILABLE', raw_advantage='NOT_AVAILABLE',
                    normalized_advantage='NOT_AVAILABLE', numeric_factor='NOT_AVAILABLE')
        for label in ('W0', 'W1'):
            p, action, _ = query(actors[label][r], probe['observation'], probe['available'])
            reference = probes[label][i]
            error = float(np.max(np.abs(p - np.array(reference['probabilities']))))
            maximum = max(maximum, error)
            require(reference['actor_id'] == r and reference['slot'] == slot and
                    action == reference['deterministic_action'] and error <= ATOL, 'B stored probe reproduction')
            item['probabilities_'+label] = p.tolist()
            item['deterministic_action_'+label] = action
            item['chosen_probability_'+label] = float(p[raw])
        require(abs(math.exp(probe['behavior_logprob'])-item['chosen_probability_W0']) <= ATOL, 'B behavior probability')
        decisions.append(item)
    return dict(actual_actor_decisions=decisions, probe_reproduction_max_probability_error=maximum,
        slots=len(slots), nominal_business_seconds=sum(x['seconds'] for x in slots),
        reward_sum=sum(x['reward'] for x in slots),
        completion_events=[dict(slot=x['slot'], block=x['slot']+1, completed_task_owners=x['completions'],
                                reward=x['reward']) for x in slots if x['completions']],
        returns_and_advantages_recorded_summary=learning['returns_advantages'],
        original_update_audit=learning['post_update_audit'], data_admission=learning['data_admission'],
        actor_order=learning['immutable_plan']['actor_order'],
        return_digest=learning['immutable_plan']['returns_training_slice_digest'],
        update_count=learning['update_count'], progression_before=learning['progression_before'],
        progression_after=learning['progression_after'],
        per_decision_training_values='NOT_AVAILABLE: retained artifacts provide aggregates/digests, not row values; no returns or update recomputed')


def plot(rows, events, horizon, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    r1 = [x for x in rows if x['actor'] == 1]
    two = [x for x in r1 if x['two_actions']]
    fig, axes = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True)
    for label, color in (('W0', '#2676ab'), ('W1', '#c74c35')):
        legend = 'W0 counterfactual on C observations' if label == 'W0' else 'W1 replay on C observations'
        # No Actor1 DVM between block 1 and block 299: do not interpolate this gap.
        axes[0].scatter([r1[0]['business_s']], [r1[0]['p_no_claim_'+label]], s=20, color=color)
        axes[0].plot([x['business_s'] for x in r1[1:]], [x['p_no_claim_'+label] for x in r1[1:]], label=legend, color=color)
        axes[1].plot([x['business_s'] for x in two], [x['margin_'+label] for x in two], color=color, label=legend)
    axes[0].set_ylabel('Actor1 P(NO_CLAIM)')
    axes[1].set_ylabel('P(NO_CLAIM) - P(t3)\nonly {t3, NO_CLAIM} legal')
    axes[1].axhline(0, color='black', lw=.8)
    for ax in axes:
        for event in events:
            ax.axvline(event['business_s'], color='#777777', linestyle=':', lw=.9)
        ax.axvline(horizon, color='black', linestyle='--', lw=1)
        ax.grid(alpha=.2)
    for event in events:
        axes[0].text(event['business_s']+.6, .98, 'Complete t'+str(event['task_id']),
                     transform=axes[0].get_xaxis_transform(), va='top', rotation=90, fontsize=8)
    axes[0].text(horizon, .98, 'Horizon', transform=axes[0].get_xaxis_transform(), va='top', ha='right', fontsize=8)
    axes[1].annotate('Next OPEN after t0 claim: only t3/NO_CLAIM',
                     xy=(two[0]['business_s'], two[0]['margin_W1']), xytext=(.30, .88), textcoords='axes fraction',
                     arrowprops={'arrowstyle': '->', 'color': '#555555'}, fontsize=8)
    axes[1].set_ylim(-.002, max(x['margin_W1'] for x in two)*1.35)
    axes[0].legend(loc='lower right', fontsize=9)
    axes[1].set_xlabel('C business time at decision (s; initial pre-business decision shown at 0)')
    fig.suptitle('Frozen Actor1 on one retained C trajectory — CPU offline queries, no rollout')
    fig.tight_layout()
    fig.savefig(output / 'no_claim_probability_and_margin.png', dpi=180)
    fig.savefig(output / 'no_claim_probability_and_margin.pdf')
    plt.close(fig)


def analyze(args):
    import numpy as np
    import torch
    from _cr12_shared_actor_snapshot import load_snapshot, state_digest

    archive, decisions, deployment, metrics, learning = (p.resolve() for p in
        (args.snapshots, args.decisions, args.deployment, args.metrics, args.learning))
    output = args.output.resolve()
    for protected in (archive, decisions.parent.parent, learning):
        require(output != protected and protected not in output.parents, 'Output cannot be inside original input directories')
    output.mkdir(parents=True, exist_ok=False)
    sources = [Path(__file__), ROOT/'scripts/environments/_cr12_shared_actor_snapshot.py',
               ROOT/'scripts/environments/_cr12_shared_frozen_policy.py', ROOT/'scripts/environments/_cr12_multi_robot_bridge.py']
    sources += [TASK/name for name in ('assignment_event_profile_schema_contract_v2.py', 'assignment_event_policy_evidence.py',
        'assignment_event_policy_decision.py', 'assignment_event_gae_returns.py', 'assignment_event_happo_policy_math.py',
        'assignment_cr12_learning_contract.py', 'assignment_cr12_learning_profile.py')]
    inputs = list(archive.iterdir()) + [decisions, deployment, metrics,
        learning/'learning_result.json', learning/'actual_dvm_probes.json', learning/'committed_slots.jsonl'] + sources
    before = {str(p): sha(p) for p in inputs if p.is_file()}
    provenance = dict(created_local=datetime.now().astimezone().isoformat(), argv=sys.argv,
        repository_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        branch=subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip(),
        worktree_status=subprocess.check_output(['git', 'status', '--porcelain=v1', '--untracked-files=all'], cwd=ROOT, text=True),
        executable=sys.executable, python=sys.version, torch=torch.__version__, numpy=np.__version__,
        source_sha256_before=before, absolute_probability_tolerance=ATOL,
        tolerance_source='Existing _cr12_multi_robot_business_review.py frozen probability comparison; not fitted to results')
    write_json(output/'input_identity.json', provenance)
    try:
        for line in (archive/'SHA256SUMS').read_text().splitlines():
            digest, name = line.split('  ', 1)
            require(sha(archive/name) == digest, 'S1 SHA256SUMS: '+name)
        actors, manifests = {}, {}
        with torch.random.fork_rng(devices=[]):
            for label in ('W0', 'W1'):
                actors[label], manifests[label] = load_snapshot(archive, label, inference_only=True)
        manifest = manifests['W1']
        require(manifest['profile']['ordered_agent_names'] == ['cr12_0', 'cr12_1'] and
                manifest['profile']['ordered_task_ids'] == [0, 1, 2, 3], 'Ordered IDs')
        require(manifests['W0']['profile'] == manifest['profile'], 'W0/W1 schema mismatch')
        model_structure = []
        for group in actors.values():
            for actor in group:
                require(not actor.actor.training and not any(p.requires_grad for p in actor.actor.parameters()), 'Frozen Actor mode')
                require(all(p.device.type == 'cpu' and p.dtype == torch.float32 for p in actor.actor.parameters()), 'CPU float32')
                require(not actor.actor.use_recurrent_policy and not actor.actor.use_naive_recurrent_policy, 'Nonrecurrent Actor')
        for actor in actors['W1']:
            model_structure.append(dict(linears=[[int(m.in_features), int(m.out_features)] for m in actor.actor.modules() if isinstance(m, torch.nn.Linear)],
                layer_norm_shapes=[[int(x) for x in m.normalized_shape] for m in actor.actor.modules() if isinstance(m, torch.nn.LayerNorm)],
                dtype='float32', device='cpu', eval=True, requires_grad=False, recurrent=False))
        rng = torch.get_rng_state().clone()
        dep = read(deployment)
        require(dep['weights_unchanged'] and dep['no_forbidden_operations'] and dep['training_updates'] == 0, 'C frozen deployment')
        require(dep['actor_state_before'] == dep['actor_state_after'] == manifest['actor_state_sha256'], 'C Actor identity')
        require(dep['file_sha256'] == sha(archive/'W1_actors.pt') and dep['manifest_sha256'] == sha(archive/'W1_manifest.json'), 'C snapshot identity')
        met = read(metrics)
        require(met['verified'] and not met['errors'], 'Existing C metrics not verified')
        met = met['result']
        full = {x['block']: x for x in met['decision_table']}
        horizon = manifest['profile']['schema']['scale_contract']['episode_horizon_steps']
        require(list(full) == list(range(1, horizon+1)), 'C full decision projection coverage')
        original_list = [json.loads(line) for line in decisions.read_text(encoding='utf-8').splitlines()]
        originals = {x['block_index']: x for x in original_list}
        require(len(originals) == len(original_list), 'Duplicate saved decision windows')
        expected_windows = [k for k,x in full.items() if np.asarray(x['decision_valid']).any()]
        require(list(originals) == expected_windows, 'Saved DVM windows vs existing full metric projection')
        dt = met['time_contract']['physics_dt']
        events = [dict(task_id=x['task_id'], robot_id=x['robot_id'], source_step=x['source_step'],
            block=x['authority_receipt_id'], business_s=(x['source_step']-2)*dt,
            authority_reference=x['authority_reference']) for x in met['task_table']]
        completion = {x['task_id']: x['block'] for x in events}
        require(set(completion) == {0, 1, 2}, 'C completed task set')
        layout = layout_from_manifest(manifest)
        rows, calls, identities = [], [0, 0], set()
        probability_error = logprob_error = chosen_error = 0.
        domain = original_list[0]['domain_identity']
        for block, row in originals.items():
            context = 'block '+str(block)
            obs = audit_observation(row, layout, horizon)
            fi, identity = row['frozen_inference'], row['policy_observation_identity']
            require(fi['observation_sha256'] == state_digest({'actor_observations': torch.from_numpy(obs)}), 'Observation digest '+context)
            require(fi['actor_state_sha256'] == manifest['actor_state_sha256'] and
                    fi['snapshot_file_sha256'] == dep['file_sha256'] and fi['snapshot_manifest_sha256'] == dep['manifest_sha256'], 'Actor identity '+context)
            require(fi['no_grad'] and fi['rng_unchanged'], 'C recorded inference mode '+context)
            require(row['domain_identity'] == domain and identity['open_window_identity'] == row['window_identity'] and
                    identity['episode_generations'] == [0] and identity['transition_generations'] == [block-2], 'Window identity '+context)
            key = (domain, block, identity['p2_publication_identity'], identity['open_window_identity'])
            require(key not in identities, 'Duplicate identity'); identities.add(key)
            for key1, key2 in [('source_step','source_step'), ('source_time','source_time'), ('raw','raw_action_ids'),
                              ('decoded','decoded_proposal'), ('effective','effective'), ('decision_valid','decision_valid')]:
                require(row[key1] == full[block][key2], 'DVM vs independent metric '+key1+' '+context)
            for robot in (0, 1):
                raw, mask = row['raw'][0][robot], row['legal_mask'][0][robot]
                require(0 <= raw <= 4 and mask[raw], 'Illegal saved action '+context)
                if not row['decision_valid'][0][robot][0]:
                    require(fi['probabilities'][robot] is None and row['behavior_logprob'][0][robot][0] == 0, 'Forced row represented as Actor')
                    continue
                calls[robot] += 1
                p1, a1, lp1 = query(actors['W1'][robot], obs[0, robot].tolist(), mask)
                saved = np.array(fi['probabilities'][robot])
                require(saved.shape == (5,) and np.isfinite(saved).all() and np.all(saved[~np.array(mask)] == 0), 'Saved distribution schema')
                pe = float(np.max(np.abs(p1-saved))); le = abs(lp1-row['behavior_logprob'][0][robot][0])
                ce = abs(float(p1[raw])-math.exp(row['behavior_logprob'][0][robot][0]))
                probability_error, logprob_error, chosen_error = max(probability_error, pe), max(logprob_error, le), max(chosen_error, ce)
                require(a1 == raw and pe <= ATOL and le <= ATOL and ce <= ATOL, 'W1 reproduction mismatch '+context)
                p0, a0, _ = query(actors['W0'][robot], obs[0, robot].tolist(), mask)
                tasks = [t for t in range(4) if mask[t]]
                require(bool(tasks) and mask[4], 'DVM legal task/NO_CLAIM invariant')
                best0, best1 = max(tasks, key=lambda t:p0[t]), max(tasks, key=lambda t:p1[t])
                legal_ids = tasks + [4]
                flips = sum((float(p0[u])-float(p0[v]))*(float(p1[u])-float(p1[v])) < 0
                            for i,u in enumerate(legal_ids) for v in legal_ids[i+1:])
                phase = ('initial' if block == 1 else 'post_t2_pre_t1' if block <= completion[1]
                         else 't1_complete_t0_claim' if block == completion[1]+1
                         else 't0_execution' if block <= completion[0] else 'only_t3_uncompleted')
                item = dict(block=block, actor=robot, phase=phase, business_s=max(0., (row['source_step']-2)*dt),
                    source_step=row['source_step'], source_time=row['source_time'], mask=''.join(str(int(x)) for x in mask),
                    raw=raw, effective=row['effective'][0][robot], action_W0=a0, action_W1=a1,
                    p_no_claim_W0=float(p0[4]), p_no_claim_W1=float(p1[4]), delta_p_no_claim=float(p1[4])-float(p0[4]),
                    best_task_W0=best0, best_task_W1=best1, best_task_probability_W0=float(p0[best0]),
                    best_task_probability_W1=float(p1[best1]), two_actions=tasks == [3],
                    margin_W0=float(p0[4])-float(p0[3]) if tasks == [3] else None,
                    margin_W1=float(p1[4])-float(p1[3]) if tasks == [3] else None,
                    no_claim_minus_best_task_W0=float(p0[4])-float(p0[best0]),
                    no_claim_minus_best_task_W1=float(p1[4])-float(p1[best1]), legal_pair_order_flips=flips,
                    progress=float(obs[0, robot, -1]), observation_sha256=fi['observation_sha256'],
                    window_identity=row['window_identity'], p2_identity=identity['p2_publication_identity'])
                item['delta_margin'] = item['margin_W1']-item['margin_W0'] if item['two_actions'] else None
                for label, probabilities in [('W0', p0), ('W1', p1)]:
                    item.update({label+'_p'+str(t):float(v) for t,v in enumerate(probabilities)})
                rows.append(item)
            require(calls == fi['actor_calls'], 'C Actor cumulative calls '+context)
        require(calls == dep['actor_calls'], 'Deployment total Actor calls')
        phases = {name:[x for x in rows if x['phase'] == name] for name in dict.fromkeys(x['phase'] for x in rows)}
        phases['horizon_last_100_blocks_subset'] = [x for x in rows if x['block'] > horizon-100]
        two = [x for x in rows if x['two_actions']]
        counts = Counter()
        for x in full.values():
            for robot in (0, 1):
                valid = x['decision_valid'][0][robot][0]; raw = x['raw_action_ids'][0][robot]
                counts['active_NO_CLAIM' if valid and raw == 4 else 'active_task' if valid else 'forced_NO_CLAIM' if raw == 4 else 'forced_Continue'] += 1
        training = training_evidence(learning, actors)
        require(torch.equal(rng, torch.get_rng_state()), 'Inference consumed RNG')
        require(all([state_digest(a.actor.state_dict()) for a in actors[label]] == manifests[label]['actor_state_sha256']
                    for label in actors), 'Model parameters changed')
        require(all(sha(Path(p)) == h for p,h in before.items()), 'Input bytes changed')
        obs_results = {name:observations_summary(group, originals, layout) for name,group in phases.items()}
        obs_results['all_actor_decisions'] = observations_summary(rows, originals, layout)
        result = dict(status='PASS', scope='CPU queries on C observations; W0 is counterfactual, not a native rollout',
            source_identity=provenance, actor_state_sha256={label:m['actor_state_sha256'] for label,m in manifests.items()},
            model_structure=model_structure,
            installed_harl_source_sha256={str(Path(m.__file__).resolve()):sha(m.__file__) for name,m in tuple(sys.modules.items())
                if name.startswith('harl.') and getattr(m, '__file__', '').endswith('.py')},
            replay=dict(windows=len(originals), dvm_rows=len(rows), actor_calls=calls, deterministic_actions_matching=len(rows),
                max_probability_error=probability_error, max_logprob_error=logprob_error, max_chosen_probability_vs_exp_logprob=chosen_error,
                mask_shape_identity_nonfinite_anomalies=0, input_bytes_unchanged=True, actor_weights_unchanged=True, rng_unchanged=True),
            full_C_counts=dict(counts), missing_all_forced_windows=horizon-len(originals),
            overall=summarize(rows), two_candidate_t3_no_claim=summarize(two),
            phases={name:summarize(group) for name,group in phases.items()},
            phase_by_actor={name:{str(r):summarize([x for x in group if x['actor'] == r]) for r in (0,1)} for name,group in phases.items()},
            completions=events, horizon=dict(blocks=horizon, business_seconds=met['time_contract']['evaluation_horizon_s']),
            observation_layout=layout, observation_variation=obs_results,
            training=training, forbidden_imports=[n for n in sys.modules if n.split('.')[0] in FORBIDDEN])
        require(not result['forbidden_imports'], 'Native import')
        write_json(output/'diagnosis.json', result)
        with (output/'counterfactual_decisions.csv').open('x', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        plot(rows, events, result['horizon']['business_seconds'], output)
        print(json.dumps(dict(status='PASS', dvm_rows=len(rows), actor_calls=calls, replay=result['replay'],
                             two_candidate=result['two_candidate_t3_no_claim'], output=str(output)), indent=2))
    except BaseException as exc:
        write_json(output/'diagnosis_failure.json', dict(status='FAILED', error=repr(exc),
            source_bytes_unchanged=all(sha(Path(p)) == h for p,h in before.items())))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshots', type=Path, required=True)
    parser.add_argument('--decisions', type=Path, required=True)
    parser.add_argument('--deployment', type=Path, required=True)
    parser.add_argument('--metrics', type=Path, required=True)
    parser.add_argument('--learning', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New directory; existing outputs are never overwritten')
    args = parser.parse_args()
    sys.meta_path.insert(0, NoNative())
    analyze(args)


if __name__ == '__main__':
    main()

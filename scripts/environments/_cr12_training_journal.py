"""Append evidence from parked Collector and S10 boundaries. Single writer per fresh attempt."""
from functools import wraps
import json
import os
from pathlib import Path
import shutil
import sys
import time

from _cr12_compact_closeout_io import atomic_compact_json


def optional_export(method):
    """Keep observation errors distinct from optimizer and checkpoint errors."""
    @wraps(method)
    def call(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except Exception as exc:
            self.error(method.__name__, exc)
    return call


def resources(folder):
    import torch

    row = dict(pid=os.getpid(), rss_bytes=None, peak_working_set_bytes=None,
               process_gpu_memory_bytes=None, device_total_used_memory_bytes=None,
               gpu_device=None, gpu_source='NOT_AVAILABLE', free_disk_bytes=None)
    try:
        import psutil
        mem = psutil.Process().memory_info()
        row.update(rss_bytes=mem.rss, peak_working_set_bytes=getattr(mem, 'peak_wset', None))
    except Exception:
        # psutil may be unavailable or deny access to an individual counter.
        pass
    try:
        row['free_disk_bytes'] = shutil.disk_usage(folder).free
    except OSError:
        pass
    # A CPU learner does not own the renderer's GPU allocator. Never initialize CUDA here.
    if torch.cuda.is_initialized():
        try:
            device = torch.cuda.current_device()
            free, total = torch.cuda.mem_get_info(device)
            row.update(gpu_device=device, device_total_used_memory_bytes=total-free,
                       gpu_source='torch.cuda.mem_get_info on initialized device')
        except (RuntimeError, OSError):
            pass
    return row


def directory_stats(folder):
    count = size = 0
    def failed(exc):
        raise exc
    try:
        for root, _, names in os.walk(folder, onerror=failed):
            for name in names:
                size += (Path(root)/name).stat().st_size
                count += 1
    except OSError:
        return dict(files=None, bytes=None)
    return dict(files=count, bytes=size)


class TrainingJournal:
    def __init__(self, attempt):
        self.attempt = attempt
        self.streams = {}
        self.written = {}
        self.synced = {}
        self.errors = {}
        self.disabled = set()
        self.latest_checkpoint = None
        self.index = None
        self.archived = False
        self.last_review = None

    def error(self, operation, exc):
        previous = self.errors.get(operation, {})
        self.errors[operation] = dict(count=previous.get('count', 0)+1,
                                      error=f'{type(exc).__name__}: {exc}')
        if not previous:
            print(f'Training evidence {operation}: {exc}', file=sys.stderr)

    def write(self, stream, data):
        if stream in self.disabled:
            return
        try:
            line = json.dumps(dict(attempt=str(self.attempt.resolve()), **data),
                              allow_nan=False, separators=(',', ':')) + '\n'
            if stream not in self.streams:
                self.streams[stream] = (self.attempt/f'training_{stream}.jsonl').open(
                    'x', encoding='utf8', newline='\n')
            self.streams[stream].write(line)
            self.written[stream] = self.written.get(stream, 0)+1
        except Exception as exc:
            self.disabled.add(stream)
            self.error(stream, exc)

    def flush(self):
        for name, stream in self.streams.items():
            if name in self.disabled or self.synced.get(name) == self.written.get(name):
                continue
            try:
                stream.flush()
                os.fsync(stream.fileno())
                self.synced[name] = self.written[name]
            except OSError as exc:
                self.disabled.add(name)
                self.error(name, exc)

    @optional_export
    def progress(self):
        atomic_compact_json(self.attempt/'training_progress.json', dict(
            schema='append_training_progress_v1', written=self.written, fsynced=self.synced,
            export_errors=self.errors, last_reviewed_update=self.last_review,
            latest_checkpoint=self.latest_checkpoint))

    @optional_export
    def boundary(self, event, **fields):
        self.write('events', dict(event=event, monotonic_s=time.perf_counter(),
                                  resources=resources(self.attempt), **fields))

    @optional_export
    def start(self, config, loaded):
        parent = None
        if loaded is not None:
            parent = dict(manifest_sha256=loaded['manifest'], generation=loaded['generation'],
                          generation_directory=loaded['generation_directory'], path=config.checkpoint_input,
                          update=loaded['index'], consumed_d12=loaded['consumed_d12'])
        self.latest_checkpoint = parent
        self.boundary('FRESH_START' if parent is None else 'RESUME_FROM_CHECKPOINT',
                      parent=parent, config=config.record())
        self.flush()
        self.progress()

    def begin(self, index, consumed):
        self.index, self.base = index, consumed
        self.archived = False
        self.collection_s = None
        self.boundary('rollout_begin', rollout=index, consumed_before=consumed)
        self.started = time.perf_counter()

    @property
    def archive_name(self):
        return f'training_rollout_{self.index:06d}.json'

    @optional_export
    def committed_lightweight_slot(self, row, physical, history):
        # Called only after the actual bounded Collector appended this transition.
        physical['critic_value']=history.critic_buffer.value_preds[row.rollout_slot].reshape(-1).tolist()
        self.slot(row,physical)
        self.flush()

    @optional_export
    def slot(self, row, physical):
        receipt = row.reward.ledger_receipt
        decision = row.effective.resolver_result.receipt.sample.decision
        experiment={}
        if 'experiment_prefix' in physical:
            experiment=dict(experiment_prefix=physical['experiment_prefix'],episode_folder=physical['episode_folder'],
                behavior=physical['behavior'],dvm=physical['dvm'],critic_slots=1,critic_value=physical['critic_value'])
        self.write('slots', dict(**experiment,rollout=self.index, slot=row.rollout_slot,
            global_d12=self.base+row.rollout_slot+1, namespace=row.source_namespace,
            next_namespace=row.next_source_namespace, transition=row.transition_keys[0],
            behavior_version=row.behavior_policy_version, behavior_digest=physical['behavior_digest'],
            collector_slot=row.rollout_slot, behavior_archive=self.archive_name, block=physical['block'],
            facts_token=receipt.facts_consume_token, authority_receipt=receipt.authority_receipt_id,
            ledger_namespace=receipt.run_instance_id, ledger_contract=receipt.contract_version,
            store_version=receipt.admitted_publication.store_version, completions=receipt.delta_completion,
            delta_seconds=receipt.delta_seconds, reward=receipt.team_reward,
            physics_before=receipt.physics_step_before, physics_after=receipt.physics_step_after,
            dvm_count=int(decision.decision_valid_mask.sum()),
            forced_continue=int(decision.actual_decision.forced_continuation_mask.sum()),
            padding_robots=int((~decision.observation.robot_valid).sum()),
            terminal=row.terminal_correlation.records[0] is not None,
            terminal_reason=int(row.terminal_correlation.termination_reason.item()),
            bootstrap=row.bootstrap_source(0)[0], actual=[len(row.instance.robots),len(row.instance.tasks)],
            capacity=[decision.observation.capacity.M_max,decision.observation.capacity.N_max],
            taskset=row.instance.taskset_id, mapping=row.instance.mapping_identity))

    @optional_export
    def archive(self, slots):
        if self.index is not None and slots and not self.archived:
            atomic_compact_json(self.attempt/self.archive_name, dict(rollout=self.index, finished_d12=slots))
            self.archived = True

    def before_review(self, slots):
        self.collection_s = time.perf_counter()-self.started
        self.boundary('rollout_collected', rollout=self.index)
        self.archive(slots)
        self.flush()
        self.progress()

    @optional_export
    def reviewed(self, update, rows, state, checkpoint, elapsed, old_norm, new_norm, episode_count):
        self.last_review = update['index']
        samples = [int(s.sample_present.sum()) for s in state.last_update.rollout.history.actor_storages]
        previous_checkpoint = self.latest_checkpoint
        if checkpoint.get('validated'):
            checkpoint['output'] = directory_stats(checkpoint['path'])
            self.latest_checkpoint = checkpoint
        business = sum(r.reward.ledger_receipt.delta_seconds for r in rows)
        learning=update.get('recorded_learning_metrics',{})
        self.write('updates', dict(**learning,update=self.index, rollout=self.index,
            global_d12=[self.base+1,state.metadata['consumed_d12']],
            namespaces=list(dict.fromkeys(r.source_namespace for r in rows)),
            samples=samples, skipped=len(update['factor']['skipped']), factor=update['factor'],
            actor_steps=update['actor_steps'], critic_steps=state.critic_steps,
            actor_step_delta=list(state.last_update.rollout.counter.actor_step_by_actor),
            critic_step_delta=state.last_update.rollout.counter.critic_step_executed,
            actor_lr=[a.actor_optimizer.param_groups[0]['lr'] for a in state.models.actors],
            critic_lr=state.models.critic.critic_optimizer.param_groups[0]['lr'],
            value_norm_sha256=[old_norm,new_norm], s10=state.metadata['last_transaction']['s10'],
            transaction=update['transaction'], order_seed=state.metadata['last_transaction']['order_seed'],
            restart_events=state.metadata['restart_events'], collection_s=self.collection_s,
            d12_per_s=len(rows)/self.collection_s if self.collection_s else None,
            business_seconds=business, physics_intervals=sum(r.reward.ledger_receipt.physics_step_after-
                r.reward.ledger_receipt.physics_step_before for r in rows),
            reviewed_s=update['update_s'], collector_bytes=update['collector_bytes'],
            reward=sum(r.reward.ledger_receipt.team_reward for r in rows),
            completions=sum(r.reward.ledger_receipt.delta_completion for r in rows),
            episodes_completed=state.metadata['completed_episodes'], episodes_started_in_attempt=episode_count,
            checkpoint=checkpoint, previous_checkpoint=previous_checkpoint,
            checkpoint_phase_s=elapsed, resources=resources(self.attempt), output=directory_stats(self.attempt)))
        self.flush()
        self.progress()

    def close(self, slots, outcome):
        self.archive(slots)
        self.boundary('training_end', outcome=outcome)
        self.flush()
        for name, stream in self.streams.items():
            try:
                stream.close()
            except OSError as exc:
                self.error(name, exc)
        self.progress()

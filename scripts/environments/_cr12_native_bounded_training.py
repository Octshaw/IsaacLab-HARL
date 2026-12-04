"""Pull complete Native CR12 decision blocks from the original outer-update owner."""
from contextlib import contextmanager
import hashlib
import math
import time
from types import SimpleNamespace

from _cr12_compact_closeout_io import CompactRecorder, atomic_compact_json
from _cr12_multi_robot_runtime import run_multi_robot_baseline
from run_cr12_carrier_poisson_reference import close_reference


def behavior_digest(sample):
    digest = hashlib.sha256()
    for value in (sample.policy_raw_capacity, sample.behavior_logprob, sample.historical_capacity_mask):
        digest.update(value.contiguous().cpu().numpy().tobytes())
    return digest.hexdigest()


class NativeTrainingHost:
    def __init__(self, app, attempt, contract, frozen):
        self.app, self.attempt, self.contract, self.frozen = app, attempt, contract, frozen
        self.resources = {}
        self.recorder = self.steps = None
        self.stages = []
        self.slots = []
        self.updates = []
        self.collected_keys = []
        self.journal = None

    def save(self):
        if self.journal is not None:
            return
        atomic_compact_json(self.attempt / 'training.json', dict(
            learner=getattr(self, 'learner', None), stages=self.stages, finished_d12=self.slots, collected_keys=self.collected_keys, updates=self.updates))

    def start_episode(self):
        started = time.perf_counter()
        folder = self.attempt / f'episode_{len(self.stages):03d}'
        folder.mkdir()
        representative = 'representative' in self.frozen
        if representative:
            atomic_compact_json(folder/'preflight.json',self.frozen)
            # Transparent NTFS compression preserves every original journal byte/offset.
            import subprocess
            try:
                compression = subprocess.run(['compact.exe', '/C', str(folder)], capture_output=True)
                storage = dict(ntfs_compression_exit=compression.returncode)
            except OSError as error:
                storage = dict(ntfs_compression_error=str(error))
            atomic_compact_json(folder/'storage.json', storage)
        episode_inputs=self.frozen
        if self.frozen.get('training',{}).get('pool_file'):
            from _cr12_bounded_training_config import TrainingConfig
            config=TrainingConfig(**self.frozen['training'])
            ordinal=getattr(self,'first_draw',0)+len(self.stages)
            capacity=self.contract.training_capacity
            self.contract=config.contract(episode=ordinal)
            self.contract.training_capacity=capacity
            scene=self.contract.load_scenario()
            episode_inputs=dict(self.frozen,instance_ordinal=ordinal,scenario=scene.identity(),scene_contract=self.contract.scene_contract(),
                                limits=self.contract.LIMITS)
            atomic_compact_json(folder/'instance.json',dict(ordinal=ordinal,instance=scene._document['instance'],
                                                          taskset=scene.taskset_sha256,execution=scene.execution_sha256))
        self.resources = {}
        self.recorder = CompactRecorder(folder, self.contract.CASE)
        self.recorder.result.update(no_cr12=False, no_mount=False, candidate=self.contract.CANDIDATE)
        args = SimpleNamespace(case_id=self.contract.CASE, run_role=self.contract.CASE, output_dir=folder)
        self.steps = run_multi_robot_baseline(args, episode_inputs, self.recorder, self.app,
                                              self.resources, candidate_contract=self.contract)
        runtime = self.pump_to_pause()
        if representative:
            return runtime
        stage = dict(runtime.identity)
        if any(previous['stage']['stage_id'] == stage['stage_id'] for previous in self.stages):
            raise RuntimeError('Episode replacement reused the preceding physical Stage')
        self.stages.append(dict(namespace=runtime.run_instance_id, stage=stage, initialization_s=time.perf_counter()-started,
                                initial=runtime.clock(), native_views=runtime.team._initial_identity,
                                sources=[s.source_ref for s in runtime.slots],
                                camera_isolation=runtime.camera_team.isolation))
        self.last_boundary = self.stamp()
        if self.journal is not None:
            self.journal.boundary('episode_ready', namespace=runtime.run_instance_id, folder=folder.name)
        self.save()
        return runtime.bounded_episode

    def pump_to_pause(self):
        for runtime in self.steps:
            if runtime.first_failure:
                raise RuntimeError(str(runtime.first_failure))
            if runtime.bounded_parked:
                return runtime
        runtime = self.resources['runtime']
        if (getattr(getattr(self,'contract',None),'natural_terminal',False) and runtime.first_failure is None
                and runtime._complete and runtime.sealed_probe is not None and runtime.bridge.finished
                and runtime.bridge.counts['completion_count']==self.contract.scenario.task_count):
            return runtime
        if ('representative' in (getattr(self, 'frozen', None) or {}) and runtime.first_failure is None
                and runtime.bridge is not None and runtime.bridge.administrative_horizon is not None):
            return runtime
        raise RuntimeError(f'Native outer loop stopped before decision boundary: {self.resources["runtime"].first_failure}')

    def advance_d12(self, episode):
        started = time.perf_counter()
        input_record = getattr(episode.bridge, 'vnext_open', None)
        runtime = self.resources['runtime']
        try:
            runtime.open_bounded_d12(episode)
        except Exception as exc:
            runtime.fail(exc, where='bounded_open')
            raise
        self.pump_to_pause()
        effective, evidence = episode.completed
        row = episode.bridge.blocks[-1]
        sample = effective.resolver_result.receipt.sample
        receipt = evidence.ledger_receipt
        terminal = []
        for item in effective.authoritative_result.terminal_historical_payload:
            sidecar = item.optional_sidecar
            obs = None if sidecar is None else sidecar.bootstrap_critic_obs
            terminal.append(dict(reason=item.termination_reason, receipt=item.authority_receipt_id,
                                 token=item.facts_consume_token, store_version=item.published_store_version,
                                 pre_reset_actual_critic=None if obs is None else obs.tolist()))
        # Active raw/logprob and the exact sampling mask survive the physical transaction.
        # Store legal indices per slot to reconstruct the full bool mask without padded zeros.
        obs = sample.decision.observation
        mask = sample.historical_capacity_mask[0]
        behavior = dict(raw_capacity=sample.policy_raw_capacity.flatten().tolist(),
                        logprob=[v if math.isfinite(v) else None for v in sample.behavior_logprob.flatten().tolist()],
                        mask_shape=list(mask.shape), legal_indices=[v.nonzero().flatten().tolist() for v in mask],
                        robot_valid=obs.robot_valid.flatten().tolist(), task_valid=obs.task_valid.flatten().tolist(),
                        raw_actual=effective.resolver_result.receipt.resolver_raw_actual.tolist(),
                        decoded=effective.resolver_result.receipt.decoded_actual.tolist(),
                        effective=effective.effective_assignment.tolist())
        if input_record is not None and input_record[0] is sample.decision.actual_decision:
            bundle, features = input_record
            candidate_rows = []
            decoded = effective.resolver_result.receipt.decoded_actual[0]
            for r in range(obs.actual.M_actual):
                t = int(decoded[r])
                if bool(bundle.decision_valid_mask[0,r,0]) and t >= 0:
                    candidate_rows.append(dict(robot=r, task=t, nominal_s=features['nominal'][0,r,t].tolist(),
                        valid=features['nominal_valid'][0,r,t].tolist(), gaps_m=features['target_gaps'][0,r,t].tolist()))
            behavior['vnext'] = dict(schema=obs.schema_identity, physical_source='sampled_open',
                phase=features['execution_phase'][0].tolist(), remaining_s=features['remaining_time'][0].tolist(),
                remaining_valid=features['remaining_time_valid'][0].tolist(),
                wait_s=features['current_wait_duration'][0].tolist(), sampled_candidates=candidate_rows)
        self.slots.append(dict(namespace=episode.namespace, block=row['block_index'], elapsed_s=time.perf_counter()-started,
                               behavior=behavior,
                               start=row['start_step'], end=row['end_step'], intervals=len(row['intervals']),
                               receipt=[receipt.run_instance_id, *receipt.transition_key], reward=receipt.team_reward,
                               authority_receipt=receipt.authority_receipt_id,
                               completions=receipt.delta_completion, terminal=row['terminal'],
                               terminal_history=terminal, ack=episode.bridge.counts['terminal_ack_count'],
                               dvm=sample.decision.decision_valid_mask.flatten().tolist(),
                               behavior_digest=behavior_digest(sample), clock=runtime.clock()))
        if getattr(runtime,'lightweight',False):
            self.slots[-1]['experiment_prefix']=runtime._evidence_prefix()
            self.slots[-1]['episode_folder']=runtime.output_dir.name
        self.last_boundary = self.stamp()
        self.save()

    def stamp(self):
        r = self.resources['runtime']
        return dict(stage=r.identity, clock=r._idle_stamp(), namespace=r.run_instance_id,
                    bindings=[id(s.binding) if s.binding is not None else None for s in r.slots],
                    controllers=[id(s.session.controller) if s.session is not None else None for s in r.slots],
                    cameras=[id(c) for c in r.camera_team.owners.values()],
                    store_version=r.bridge.current().store_version)

    @contextmanager
    def next_episode(self, ended):
        if not ended.bridge.finished or not ended.bridge.last_result.terminal_historical_payload:
            raise RuntimeError('Physical replacement requires the acknowledged terminal D12')
        self.close_episode(replace=True)
        yield self.start_episode()

    def close_episode(self, *, replace=False):
        if self.recorder is None:
            return
        resources = self.resources
        runtime = resources.get('runtime')
        if replace:
            atomic_compact_json(self.attempt/'episode_close.json', dict(started=time.monotonic()))
        if self.journal is not None and replace:
            self.journal.boundary('episode_terminal_ack', namespace=runtime.run_instance_id)
        if runtime is not None and runtime.first_failure is None and runtime.sealed_probe is None:
            runtime.retaining_app_for_next_episode = replace
            runtime.seal()
        if self.steps is not None:
            self.steps.close()
        if runtime is not None:
            runtime.compact_exit = not replace
        close_reference(self.recorder, resources, self.app, lambda *args: None, retain_app=replace)
        if not replace:
            return
        result = self.recorder.result
        released = runtime.camera_release_result or {}
        if (runtime.first_failure or result['secondary_failures'] or not runtime._stopped
                or result.get('source_on_shutdown_returned') is not True
                or not all(released.get(r, {}).get('result', {}).get('complete') for r in runtime.robot_ids)):
            raise RuntimeError('Old Stage teardown incomplete; see its result.json')
        # close_reference retains these observers through App exit. A reusable
        # App instead retires each old subscription before opening a fresh Stage.
        resources['logging'].remove_logger(resources.pop('logger_handle'))
        for name in ('source_update', 'pre', 'post', 'physics_errors', 'stopped_sub'):
            resources.pop(name, None)
        resources['fabric_observer'].hooks = None
        self.stages[-1]['close'] = dict(stop_returned=result['simulation_stop_returned'],
                                        stopped=runtime._stopped, camera=released, clock=runtime.clock())
        self.recorder.save()
        self.recorder.trace.close()
        self.recorder = self.steps = None
        atomic_compact_json(self.attempt/'episode_close.json', dict(started=None))
        self.save()

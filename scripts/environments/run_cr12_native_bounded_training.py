"""Run configured bounded HAPPO in one owned headless Isaac App."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

from _cr12_bounded_training_config import PILOT, TrainingConfig

ROOT = Path(__file__).resolve().parents[2]
CAMERA_EXTENSION = 'isaacsim.sensors.camera'


def resumed_component_digests(module, optimizer):
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_training_evidence import canonical_digest_v1

    adam = optimizer.state_dict()
    # Serialized Adam uses integer parameter indices. Keep their order and
    # identities in the sequence accepted by the existing evidence serializer.
    return dict(weights=canonical_digest_v1(module.state_dict()),
                adam=canonical_digest_v1((adam['param_groups'], sorted(adam['state'].items()))))


def optimize(host, episode, head, config=None):
    config = config or TrainingConfig.read(PILOT)
    if not config.append_evidence and config.recording_mode != 'lightweight':
        return _optimize(host, episode, head, config)
    from _cr12_training_journal import TrainingJournal
    journal = host.journal = TrainingJournal(host.attempt)
    outcome = 'interrupted'
    try:
        journal.boundary('host_ready')
        if config.mode == 'fresh':
            journal.start(config, None)
        result = _optimize(host, episode, head, config)
        outcome = 'updates_completed'
        return result
    finally:
        journal.close(host.slots, outcome)


def _optimize(host, episode, head, config):
    import torch
    from harl.common.valuenorm import ValueNorm
    from _cr12_bounded_continuous_training import BoundedContinuousTrainingDriver
    from _cr12_native_bounded_training import behavior_digest
    from _cr12_layout_b_collection import array_metadata
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_models import build_capacity_models
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import (
        PolicyCapacity, bounded_schema_identity, build_assignment_event_profile_schema_v2_descriptor)
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_schema_contract_v2 import build_event_policy_scale_contract_v2
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_checkpoint import (
        BoundedOptimizationState, STRICT_BOUNDARY, OPTIMIZATION_STATE,
    )
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningProfileV1
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import REWARD_CONTRACT_VERSION

    profile = Cr12LearningProfileV1()
    torch.set_num_threads(2)
    journal = getattr(host, 'journal', None)
    capacity = PolicyCapacity(*config.capacity, observation_vnext=config.observation_vnext)
    if config.mode == 'resume' and episode is not None:
        raise ValueError('Resume must load before creating the new episode')
    if config.mode == 'fresh':
        if episode is None:
            episode = host.start_episode()
        torch.manual_seed(config.seed)
    args = profile.model_args()
    started = time.perf_counter()
    scale = build_event_policy_scale_contract_v2(M=len(config.robots), N=len(config.tasks),
        ordered_agent_names=tuple(config.robots), ordered_task_ids=tuple(config.tasks), scene_env_spacing=4.,
        sim_dt_seconds=1/120, control_decimation=12, episode_time_limit_seconds=config.horizon/120)
    descriptor = build_assignment_event_profile_schema_v2_descriptor(scale_contract=scale)
    models = build_capacity_models(capacity, bounded_schema_identity(capacity, descriptor), args, 'cpu')
    construction_s = time.perf_counter() - started
    state = BoundedOptimizationState(
        models=models, value_normalizer=ValueNorm(1), model_args=args,
        algo_args=dict(train=profile.train_args(config.rollout), algo=profile.algo_args()),
        buffer_args=dict(profile.algo_args(), episode_length=config.rollout, n_rollout_threads=1),
        total_update_count=config.schedule, order_seed_base=config.seed, reward_contract=REWARD_CONTRACT_VERSION)
    loaded = None
    if config.mode == 'resume':
        from _cr12_compact_closeout_io import atomic_compact_json
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_training_evidence import canonical_digest_v1

        started = time.perf_counter()
        result = state.load(Path(config.checkpoint_input))
        if config.pool_file:
            host.first_draw=(state.metadata['completed_episodes']+state.metadata['interrupted_episodes']
                             +sum(state.metadata['episode_active']))
        loaded = dict(manifest=hashlib.sha256((result.generation_directory/"checkpoint_manifest.json").read_bytes()).hexdigest(), seconds=time.perf_counter()-started,
                      index=state.progression.state.completed_update_index, actor_steps=dict(state.actor_steps),
                      critic_steps=state.critic_steps, final_source=state.metadata['final_source'],
                      generation=result.generation, generation_directory=str(result.generation_directory),
                      consumed_d12=state.metadata['consumed_d12'], actor_samples=state.metadata['actor_sample_counts'].copy(),
                      actors={name: resumed_component_digests(actor.actor, actor.actor_optimizer)
                              for name, actor in zip(state.names, models.actors)},
                      critic=resumed_component_digests(models.critic.critic, models.critic.critic_optimizer),
                      value_norm=canonical_digest_v1(state.value_normalizer.state_dict()),
                      rng=canonical_digest_v1(torch.get_rng_state()))
        atomic_compact_json(host.attempt/'resume_load.json', loaded)
    if state.progression.state.completed_update_index + config.updates > config.schedule:
        raise ValueError('Requested updates exceed remaining optimization schedule')
    if journal is not None and loaded is not None:
        journal.start(config, loaded)
    if episode is None:
        # A physical restart may consume torch randomness during initialization.
        # Keep the restored learner RNG at its saved position for the next draw.
        with torch.random.fork_rng(devices=[]):
            episode = host.start_episode()
        if loaded is not None:
            loaded['rng_after_episode_setup'] = canonical_digest_v1(torch.get_rng_state())
    models.validate_observation(episode.current.observation)
    actual = episode.current.observation.actual
    if (tuple(r.external_key for r in actual.robots) != tuple(config.robots)
            or tuple(t.actual_id for t in actual.tasks) != tuple(config.tasks)
            or episode.bridge.business_interval_limit != config.horizon):
        raise ValueError('Actual episode differs from frozen training configuration')
    host.learner = dict(config=config.record(), construction_s=construction_s, loaded=loaded,
                        actor_dim=capacity.actor_dimension, critic_dim=capacity.critic_dimension,
                        action_dim=capacity.action_dimension, policy_schema=models.schema_identity,
                        parameters=sum(p.numel() for module in [a.actor for a in models.actors]+[models.critic.critic]
                                       for p in module.parameters()))
    host.save()
    if journal is not None:
        journal.boundary('learner_ready', namespace=episode.namespace, parameters=host.learner['parameters'],
                         actor_dim=capacity.actor_dimension, critic_dim=capacity.critic_dimension,
                         action_dim=capacity.action_dimension, policy_schema=models.schema_identity)
    driver = BoundedContinuousTrainingDriver(state, episode, repository_head=head)
    def weights(module):
        h = hashlib.sha256()
        for t in module.state_dict().values():
            h.update(t.detach().cpu().contiguous().numpy().tobytes())
        return h.hexdigest()
    def digests():
        return [weights(a.actor) for a in models.actors] + [weights(models.critic.critic), weights(state.value_normalizer)]

    def record_history(owner):
        if owner is not None:
            for row in owner.history.records:
                key = list(row.transition_keys[0])
                if key not in host.collected_keys:
                    host.collected_keys.append(key)
            host.save()

    def advance(source):
        if journal is None:
            record_history(state.active_rollout)
        host.advance_d12(source)

    def appended(row):
        physical=host.slots[-1]
        if config.recording_mode=='lightweight':
            # The physical D12 may belong to the preceding (already closed) episode.
            journal.committed_lightweight_slot(row,physical,state.active_rollout.history)
        else:
            journal.slot(row,physical)

    prior_samples = []
    for _ in range(config.updates):
        observer = {}
        before = digests()
        if journal is not None:
            host.slots.clear()
            host.updates.clear()
            journal.begin(state.progression.state.next_update_index, state.metadata['consumed_d12'])
            observer = dict(on_append=appended,
                            before_review=lambda: journal.before_review(host.slots))
        try:
            from contextlib import nullcontext
            measurement=nullcontext()
            if config.recording_mode=='lightweight':
                from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_training_actor_mutation import record_actor_entropy
                measurement=record_actor_entropy()
            with measurement as entropy:
                tx = driver.run_update(advance_d12=advance, next_episode=host.next_episode, **observer)
        finally:
            if journal is None:
                record_history(state.active_rollout)
        owner = state.last_update.rollout
        if journal is None:
            record_history(owner)
        else:
            journal.boundary('reviewed_s10', update=state.progression.state.completed_update_index,
                             transaction=tx.evidence_digest, reviewed_s=driver.reviewed_update_seconds)
            journal.flush()
        rows = owner.history.records
        keys = [r.transition_keys[0] for r in rows]
        preserved = [behavior_digest(r.effective.resolver_result.receipt.sample) for r in rows]
        d12s = host.slots[-config.rollout:]
        if (host.last_boundary != host.stamp() or preserved != [s['behavior_digest'] for s in d12s]
                or any(behavior_digest(sample) != digest for sample, digest in prior_samples)
                or not tx.transaction_success):
            raise RuntimeError('Update crossed a physical boundary or changed behavior evidence')
        prior_samples = [(r.effective.resolver_result.receipt.sample, digest) for r, digest in zip(rows, preserved)]
        kind = OPTIMIZATION_STATE if any(state.metadata['episode_active']) else STRICT_BOUNDARY
        index = state.progression.state.completed_update_index
        arrays = array_metadata([(str(i), s) for i, s in enumerate(owner.history.actor_storages)]
                                + [('critic', owner.history.critic_buffer)])
        segments = tx.actor_sequence_receipt.actor_segments
        factor = dict(order=[s.actor_id for s in segments], skipped=[s.actor_id for s in segments if s.skipped],
                      chain_matches=all(a.factor_transition.factor_after_digest == b.factor_before_digest
                                        for a, b in zip(segments, segments[1:])),
                      off_dvm_exact_one=all(s.factor_transition.off_dvm_exact_one for s in segments),
                      skipped_preserved=all(s.prior_accumulation_preserved for s in segments if s.skipped))
        after = digests()
        host.updates.append(dict(factor=factor, index=state.progression.state.completed_update_index, transaction=tx.evidence_digest,
                                 paused_boundary=host.last_boundary, after_update=host.stamp(),
                                 reason=[r.terminal_correlation.termination_reason.item() for r in rows],
                                 bootstrap=[r.bootstrap_source(0)[0] for r in rows],
                                 behavior_version=owner.history.behavior_policy_version, historical_digest=preserved,
                                 keys=keys, critic_slots=len(rows), consumed_d12=state.metadata['consumed_d12'],
                                 actor_steps=dict(state.actor_steps), critic_steps=state.critic_steps,
                                 cumulative_actor_samples=list(state.metadata['actor_sample_counts']),
                                 collector_bytes=sum(v['counted_bytes'] for v in arrays),
                                 update_s=driver.reviewed_update_seconds, s10=state.metadata['last_transaction']['s10'],
                                 order=state.metadata['last_transaction']['order'], restart_events=state.metadata['restart_events'],
                                 changed=[x != y for x, y in zip(before, after)], checkpoint_kind=kind))
        if config.recording_mode=='lightweight':
            host.updates[-1]['recorded_learning_metrics']=dict(
                actor_loss_by_minibatch={s.actor_id:[step.loss_value for step in s.step_receipts] for s in segments},
                critic_loss_by_minibatch=[step.loss_value for step in tx.critic_sequence_receipt.step_receipts],
                entropy_by_minibatch={i:entropy.get(id(actor),[]) for i,actor in enumerate(state.models.actors)},
                physical_prefixes=[dict(episode=slot['episode_folder'],block=slot['block'],prefix=slot['experiment_prefix'])
                                   for slot in d12s],
                recording_complete_for_update=(not journal.errors and all(
                    slot['experiment_prefix']['committed_block']==slot['block'] and not slot['experiment_prefix']['failure']
                    for slot in d12s)))
        host.save()
        checkpoint = dict(status='not_scheduled')
        started = time.perf_counter()
        try:
            if config.checkpoint_output is not None and (index % config.checkpoint_interval == 0
                                                        or index == config.schedule):
                where = host.attempt / config.checkpoint_output / f'checkpoint_{index}'
                checkpoint = dict(status='save_started', path=str(where))
                if journal is not None:
                    journal.boundary('checkpoint_begin', update=index)
                started = time.perf_counter()
                saved = state.save(where, kind=kind)
                save_s = time.perf_counter() - started
                checkpoint.update(status='published', manifest_sha256=saved.manifest_sha256,
                                  generation=saved.generation, generation_directory=str(saved.generation_directory),
                                  consumed_d12=state.metadata['consumed_d12'], save_s=save_s)
                state.validate(where)
                checkpoint.update(status='validated', validated=True, update=index)
                if loaded is not None:
                    atomic_compact_json(where/(saved.generation_directory.name + '.resume_origin.json'),
                        dict(checkpoint_manifest=saved.manifest_sha256, resumed_from=loaded['generation_directory'],
                             resumed_from_manifest=loaded['manifest'], resumed_at_update=loaded['index']))
                host.updates[-1].update(checkpoint=str(where), manifest_sha256=saved.manifest_sha256,
                                        validated=True, save_s=save_s)
                host.save()
        except Exception as exc:
            checkpoint['error'] = f'{type(exc).__name__}: {exc}'
            raise
        finally:
            if journal is not None:
                phase_s = None if checkpoint['status'] == 'not_scheduled' else time.perf_counter()-started
                journal.reviewed(host.updates[-1], rows, state, checkpoint, phase_s,
                                 before[-1], after[-1], len(host.stages))


def child(attempt):
    from _cr12_compact_closeout_io import atomic_compact_json
    from _windows_runtime_startup import prepare_windows_runtime_args
    import run_cr12_carrier_transfer as carrier
    frozen = json.loads((attempt/'pilot.json').read_text(encoding='utf8'))
    carrier.read_failed_closeout_entry_budget(frozen)
    carrier.read_wait_policy_entry(frozen)
    representative = 'representative' in frozen
    if representative:
        from _cr12_m2_a_representative import contract_from_record, verify_inputs
        verify_inputs(frozen)
        contract = contract_from_record(frozen)
    else:
        run = TrainingConfig(**frozen["training"])
        if run.recording_mode=='lightweight':
            from _cr12_m2_a_representative import verify_inputs
            verify_inputs(frozen)
        contract = run.contract(frozen=frozen)
    app = host = profiler = None
    status = dict(app_attempts=0)
    def persist():
        atomic_compact_json(attempt/'native.json', status)
    try:
        if representative and 's4_native_profile' in frozen:
            from _cr12_s4_p1_profiler import install
            status['s4_native_profile'] = frozen['s4_native_profile']
            profiler = install(attempt)
        from isaaclab.app import AppLauncher
        parser = argparse.ArgumentParser()
        AppLauncher.add_app_launcher_args(parser)
        config = attempt/'private_config'/'user.config.json'
        config.parent.mkdir()
        config.write_text('{}', encoding='utf8')
        args = parser.parse_args(['--headless','--enable_cameras','--device','cpu',
                                  f'--kit_args=--/app/userConfigPath={config.as_posix()} --enable {CAMERA_EXTENSION}'])
        prepare_windows_runtime_args(args)
        status.update(app_attempts=1, phase='constructor_begin', kit_args=args.kit_args)
        persist()
        started = time.perf_counter()
        launcher_type=AppLauncher
        if hasattr(contract,'warmup_natural_cameras'):
            from run_cr12_isolated_camera import single_stage_launcher
            launcher_type=single_stage_launcher(AppLauncher)
        launcher = launcher_type(args, fast_shutdown=True)
        app = launcher.app
        import carb
        import omni.kit.app
        settings = carb.settings.get_settings()
        manager = omni.kit.app.get_app().get_extension_manager()
        status.update(phase='app_ready', constructor_s=time.perf_counter()-started, headless=launcher._headless, enable_cameras=launcher._enable_cameras,
                      experience=launcher._sim_experience_file, vulkan=settings.get('/app/vulkan'),
                      camera_extension_id=manager.get_enabled_extension_id(CAMERA_EXTENSION),
                      renderer_gpu=settings.get('/renderer/activeGpu'))
        persist()
        if not launcher._headless or not launcher._enable_cameras or status['vulkan'] is not False:
            raise RuntimeError('Expected headless D3D12 with task camera support')
        from _cr12_native_bounded_training import NativeTrainingHost
        from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
        host = NativeTrainingHost(app, attempt, contract, frozen)
        if representative:
            runtime = host.start_episode()
            phase = 'representative_parked' if runtime.bounded_parked else 'representative_time_limit'
            if getattr(contract,'natural_terminal',False) and runtime._complete:
                phase = 'natural_terminal_complete'
            if profiler is not None and runtime.bridge.administrative_horizon is not None:
                phase = 'profile_administrative_horizon'
                status['administrative_horizon'] = runtime.bridge.administrative_horizon
                status['retained_task_ids'] = [
                    None if slot.binding is None else slot.binding.task_id for slot in runtime.slots]
            status.update(phase=phase,update_count=0,clock=runtime.clock(),
                          counts=dict(runtime.bridge.counts),ledger=runtime.bridge.nearest_reward.summary())
        else:
            contract.training_capacity = PolicyCapacity(*run.capacity, observation_vnext=run.observation_vnext)
            optimize(host, None, frozen['repository_head'], run)
            final_index = host.updates[-1]['index']
            parent = host.learner['loaded']
            completed = final_index - (0 if parent is None else parent['index'])
            status.update(phase='two_updates_completed' if completed == 2 else 'updates_completed',
                          update_count=completed, final_update_index=final_index)
    except BaseException as exc:
        status.update(phase='failed', error=traceback.format_exc())
        persist()
        runtime = host.resources.get('runtime') if host is not None else None
        if runtime is not None and runtime.first_failure is None and runtime.sealed_probe is None:
            runtime.fail(exc, where='bounded_training_host')
        raise
    finally:
        import psutil
        if profiler is not None:
            try:
                profiler.save()
            except Exception:
                status['profile_save_error'] = traceback.format_exc()
        memory = psutil.Process().memory_info()
        status.update(close_started=app is not None, rss_before_close=memory.rss,
                      peak_working_set_before_close=getattr(memory, 'peak_wset', None))
        persist()
        if app is not None:
            if host is not None and host.recorder is not None:
                host.close_episode()
                status.update(close_call_returned=host.recorder.result.get('app_close_returned') is True)
            else:
                app.close()
                status.update(close_call_returned=True)
            persist()


def supervise(attempt, run=None, *, representative_record=None):
    from _cr12_compact_closeout_io import atomic_compact_json
    from _cr12_owned_process import WindowsJob
    from supervise_cr12_carrier_poisson_reference import build_child_environment, build_failed_closeout_administrative_budget
    if representative_record is not None:
        from _cr12_m2_a_representative import contract_from_record, verify_inputs
        frozen=representative_record
        verify_inputs(frozen)
        contract_from_record(frozen)
        if attempt != ROOT/frozen['run_group']['output_relative_path']/'attempt_01':
            raise ValueError('Expected the selected fresh representative attempt path')
    else:
        contract = run.contract()
        frozen = dict(candidate=contract.CANDIDATE, scenario=contract.load_scenario().identity(),
                  scene_contract=contract.scene_contract(), limits=contract.LIMITS, attempt_index=1,
                  run_group=dict(output_relative_path=attempt.parent.relative_to(ROOT).as_posix()),
                  training=run.record(), observation_selection=run.scenario, closeout_contract='failed_closeout_v1',
                  wait_policy='fixed_5s_active_scope_v1', normal_watchdog_s=5.,
                  repository_head=subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip())
        if run.pool_file:
            from _cr12_failure_closeout_contract import W8_POLICY
            frozen.update(wait_policy=W8_POLICY,normal_watchdog_s=8.)
        if run.recording_mode=='lightweight':
            from _cr12_surface_contract import select_recording
            from _cr12_mounted_transfer_scene import ASSET, CONFIG, DEFAULT_URDF
            from hashlib import sha256
            paths=[Path(__file__),CONFIG,*(Path(__file__).with_name(name) for name in (
                '_cr12_bounded_training_config.py','_cr12_native_bounded_training.py','_cr12_bounded_continuous_training.py',
                '_cr12_training_journal.py','_cr12_shared_frozen_policy.py','_cr12_rgbd_scan.py'))]
            if run.pool_file:
                from _cr12_surface_contract import STARTUP_INPUT, FORCE_CONFIG
                from _cr12_arm_link_gravity import CONFIG as gravity
                from _cr12_speed_integration import MOTION
                paths.extend([Path(run.pool_file),Path(run.pool_file).with_name('viewpoints.csv'),STARTUP_INPUT,
                              FORCE_CONFIG,gravity,MOTION,MOTION.parent/'cr12_carrier_direct_v1.json',
                              MOTION.parent/'trackscan_sharp49_ideal_v1.json',STARTUP_INPUT.parent/'scene.json',
                              STARTUP_INPUT.parent/'s2a_r5b_execution.json',
                              *[Path(__file__).with_name(name) for name in ('_cr12_surface_instances.py','_cr12_surface_contract.py',
                                '_cr12_point_to_point.py','_cr12_task_station_planar_contract.py','_cr12_multi_robot_control.py',
                                '_cr12_reselected_control.py','_cr12_standard_joint_servo.py','_cr12_formal_servo.py',
                                '_cr12_arm_link_gravity.py','_cr12_failure_closeout_contract.py','_cr12_layout_b_scenario.py',
                                '_cr12_authored_collision_refinement.py','_cr12_mounted_transfer_scene.py',
                                '_cr12_workpiece_pairs.py','_cr12_spatial_allocation.py',
                                '_cr12_route_compatibility.py','_cr12_route_admission.py','_cr12_route_refinement.py')]])
            if run.execution_file:paths.append(Path(run.execution_file))
            package=ROOT/'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator'
            paths.append(package/'assignment_event_training_actor_mutation.py')
            if run.pool_file:
                paths.append(package/'assignment_cr12_execution_adapter.py')
                paths.extend(package/name for name in ('assignment_event_policy_evidence.py',
                    'assignment_event_policy_decision.py','assignment_event_proposal_adapter.py',
                    'assignment_event_runtime_facade.py','assignment_bounded_policy_actions.py',
                    'assignment_event_learned_route.py','assignment_harl_wrapper.py'))
            if run.observation_vnext:
                paths.append(Path(__file__).with_name('_cr12_observation_features.py'))
                paths.extend(package / (name + '.py') for name in (
                    'assignment_observation_vnext', 'assignment_bounded_policy_representation',
                    'assignment_bounded_policy_history', 'assignment_bounded_policy_returns',
                    'assignment_bounded_policy_checkpoint', 'assignment_event_terminal_critic_sidecar',
                    'assignment_lifecycle_transaction_runtime', 'assignment_lifecycle_transition_contract',
                    'assignment_lifecycle_authority_runtime', 'assignment_initial_claim_runtime',
                    'assignment_event_profile_runtime_domain'))
            def digests(files):
                return {str(p.resolve().relative_to(ROOT)) if p.resolve().is_relative_to(ROOT) else str(p.resolve()):
                        sha256(p.read_bytes()).hexdigest() for p in files}
            frozen['direct_input_sha256']=digests(paths)
            frozen['asset_sha256']=digests([DEFAULT_URDF,ASSET,*sorted((ASSET.parent/'configuration').glob('*.usd'))])
            select_recording(frozen,'lightweight')
    attempt.mkdir(parents=True)
    atomic_compact_json(attempt/'pilot.json', frozen)
    start = time.monotonic()
    limits = frozen['limits']
    budget = build_failed_closeout_administrative_budget(frozen, started=start, prior_cumulative_s=0,
        cumulative_limit_s=limits['owned_tree_s'], issued_at_s=time.monotonic(), attempt=attempt)
    env, _, _ = build_child_environment(frozen, attempt=attempt, administrative_budget=budget)
    env['HEADLESS'] = '1'
    job = WindowsJob()
    process = None
    result = dict(forced=False, app_launch_commands=0)
    if representative_record is not None:
        result['administrative_budget'] = budget
    deadline = budget['owned_hard_deadline_s'] if budget['owned_hard_deadline_s'] is not None else float('inf')
    try:
        with (attempt/'console.txt').open('xb') as log:
            process = subprocess.Popen([sys.executable, '-B', '-X', 'utf8', '-u', str(Path(__file__).resolve()),
                '--child', str(attempt)], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW | 4)
            job.assign(process)
            job.resume(process)
            result.update(app_launch_commands=1, pid=process.pid)
            from _cr12_failure_closeout_contract import poll_stop_origin
            trace_offset=0
            trace_episode=0
            constructor_deadline = None
            while job.pids():
                if limits.get('soft_resource_wall'):
                    trace=attempt/f'episode_{trace_episode:03d}'/'entry_trace.jsonl'
                    trace_offset,stop=poll_stop_origin(trace,trace_offset)
                    if stop is not None:deadline=min(deadline,stop+limits['closing_s'])
                    if (attempt/f'episode_{trace_episode+1:03d}').is_dir():
                        trace_episode+=1
                        trace_offset=0
                if (attempt/'native.json').exists():
                    snapshot = json.loads((attempt/'native.json').read_text(encoding='utf8'))
                    if snapshot['phase'] == 'constructor_begin':
                        if constructor_deadline is None:
                            constructor_deadline = time.monotonic()+limits['constructor_s']
                    else:
                        constructor_deadline = None
                    if snapshot.get('close_started'):
                        deadline = min(deadline, time.monotonic()+limits['closing_s'])
                if process.poll() is not None:
                    deadline = min(deadline, time.monotonic()+limits['closing_s'])
                close_at = None
                if (attempt/'episode_close.json').exists():
                    close_at = json.loads((attempt/'episode_close.json').read_text(encoding='utf8'))['started']
                if time.monotonic() >= min(deadline, constructor_deadline or deadline,
                                           close_at+limits['closing_s'] if close_at else deadline):
                    result.update(forced=True, pids_before_stop=job.pids())
                    job.terminate()
                    break
                time.sleep(.25)
            result.update(exit_code=process.wait(), remaining=job.pids())
    finally:
        job.close()
        result.update(elapsed_s=time.monotonic()-start)
        atomic_compact_json(attempt/'owner.json', result)
    if result['exit_code']:
        return result['exit_code']
    status_path = attempt/'native.json'
    status = json.loads(status_path.read_bytes()) if status_path.exists() else {}
    if representative_record is not None:
        if 's4_native_profile' in frozen:
            return 0 if (profile_prefix_complete(status) and status.get('close_started')
                         and not result['forced'] and not result['remaining']) else 1
        expected_phase=('natural_terminal_complete' if (frozen.get('surface_input','').startswith('s2a_') or frozen.get('execution_recovery')=='arm_deadline_v1') else 'representative_parked')
        if frozen['limits'].get('soft_resource_wall'):
            # The owned tree can exit inside App.close. Its Python return remains a separate receipt.
            return 0 if status.get('phase')==expected_phase and status.get('close_started') and not result['forced'] and not result['remaining'] else 1
        return 0 if status.get('phase')==expected_phase and status.get('close_call_returned') and not result['forced'] else 1
    return 0 if status.get('phase') in ('updates_completed','two_updates_completed') else 1


def profile_prefix_complete(status):
    """Recognize the profiling TIME_LIMIT receipt without relaxing natural-terminal acceptance."""
    counts = status.get('counts', {})
    horizon = status.get('administrative_horizon') or {}
    outcome = horizon.get('outcome', {})
    expected_counts = dict(business_intervals=120, blocks_completed=10, finalize_count=10,
                           completion_count=0, bind_count=3, receipt_count=0,
                           camera_retire_count=0, adapter_retire_count=0,
                           terminal_ack_count=1, logical_rebuild_count=0)
    return (status.get('phase') == 'profile_administrative_horizon'
            and status.get('app_attempts') == 1 and status.get('update_count') == 0
            and 'profile_save_error' not in status
            and all(counts.get(k) == v for k, v in expected_counts.items())
            and horizon.get('terminal_history_ack') == 'ACKNOWLEDGED_WITHOUT_RESET_BINDINGS_RETAINED'
            and outcome.get('truncated') == [True] and outcome.get('terminated') == [False]
            and outcome.get('updated_ownership') == [[0,-1,1,2]]
            and status.get('retained_task_ids') == [0,2,3])


if __name__ == '__main__':
    if sys.argv[1:2] == ['--child']:
        child(Path(sys.argv[2]).resolve(strict=True))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("attempt", type=Path)
        parser.add_argument("--config", type=Path, default=PILOT)
        parser.add_argument("--execution-file", type=Path, help="Versioned Layout-B allowed pairs and stations")
        parser.add_argument("--representative-preflight", type=Path, help="Frozen external-nearest M2-A verification")
        parser.add_argument("--surface-input", type=Path, help="M3/N4 versioned natural execution input, no policy update")
        parser.add_argument("--surface-horizon",type=int)
        parser.add_argument("--surface-request-wall-s",type=float)
        parser.add_argument("--surface-owned-wall-s",type=float)
        parser.add_argument("--recording-mode",choices=("full","lightweight"))
        parser.add_argument("--s4-a-p1", action="store_true", help="Measure the first 120 S3 business intervals")
        parser.add_argument("--carrier-motion-profile", type=Path, help="Freeze this shared Carrier JSON into the run")
        args = parser.parse_args()
        carrier_profile = json.loads(args.carrier_motion_profile.read_bytes()) if args.carrier_motion_profile else None
        if args.carrier_motion_profile and not isinstance(carrier_profile, dict):
            parser.error('--carrier-motion-profile requires a profile object')
        if args.representative_preflight and carrier_profile is not None:
            parser.error('A representative preflight already freezes its Carrier selection')
        if args.s4_a_p1 and args.surface_input is None:
            parser.error('--s4-a-p1 requires --surface-input')
        from dataclasses import replace
        if args.surface_input:
            from _cr12_surface_contract import natural_record
            if None in (args.surface_horizon,args.surface_request_wall_s,args.surface_owned_wall_s):
                parser.error('Surface execution requires explicit horizon, request wall and owned-tree wall')
            record=natural_record(args.surface_input,args.attempt.resolve().parent,args.surface_horizon,
                                  args.surface_request_wall_s,args.surface_owned_wall_s,carrier_profile=carrier_profile)
            if args.recording_mode:
                from _cr12_surface_contract import select_recording
                select_recording(record,args.recording_mode)
            if args.s4_a_p1:
                from _cr12_surface_contract import select_s4_p1_profile
                select_s4_p1_profile(record)
            raise SystemExit(supervise(args.attempt.resolve(),representative_record=record))
        if args.representative_preflight and args.recording_mode:
            parser.error('A representative preflight already freezes its recording mode')
        if args.representative_preflight:
            raise SystemExit(supervise(args.attempt.resolve(),representative_record=json.loads(args.representative_preflight.read_bytes())))
        run = TrainingConfig.read(args.config)
        if carrier_profile is not None:
            run = replace(run, carrier_profile=carrier_profile)
        if args.recording_mode:
            run = replace(run,recording_mode=args.recording_mode)
        if args.execution_file:
            run = replace(run, execution_file=str(args.execution_file.resolve(strict=True)))
        raise SystemExit(supervise(args.attempt.resolve(), run))

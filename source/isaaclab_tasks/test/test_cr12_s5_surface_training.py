"""Exercise the normal S5 supervisor and Stage input handoff without constructing an App."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import pytest
import test_cr12_layout_b_integration as layout
from _cr12_bounded_training_config import TrainingConfig
from _cr12_compact_closeout_io import CompactRecorder
from _cr12_demo_spec import contract_from_frozen
from _cr12_failure_closeout_contract import poll_stop_origin
from _cr12_m2_a_representative import verify_inputs
from _cr12_native_bounded_training import NativeTrainingHost
from _cr12_surface_contract import STARTUP_INPUT
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from run_cr12_native_bounded_training import supervise


def test_pool_supervisor_and_per_stage_inputs():
    root=layout.ROOT
    cfg=TrainingConfig.read(root/'scripts/environments/configs/cr12_s5_surface_pool_v1/training.json')

    class StopBeforeNative(Exception):
        pass

    from supervise_cr12_carrier_poisson_reference import build_child_environment
    from run_cr12_carrier_transfer import read_failed_closeout_entry_budget, read_wait_policy_entry

    def check_child_inputs(frozen, **kwargs):
        result = build_child_environment(frozen, **kwargs)
        env = result[0]
        read_failed_closeout_entry_budget(frozen, environ=env)
        assert read_wait_policy_entry(frozen, environ=env)['normal_watchdog_s'] == 8
        return result

    with tempfile.TemporaryDirectory(dir=root,prefix='cr12_s5_cpu_') as group:
        attempt=Path(group)/'attempt_01'
        with patch('supervise_cr12_carrier_poisson_reference.build_child_environment',check_child_inputs), \
                patch('_cr12_owned_process.WindowsJob',side_effect=StopBeforeNative), pytest.raises(StopBeforeNative):
            supervise(attempt,cfg)
        frozen=json.loads((attempt/'pilot.json').read_bytes())
        verify_inputs(frozen)
        assert frozen['normal_watchdog_s']==8 and frozen['recording_mode']=='lightweight'
        assert 'representative' not in frozen and not frozen.get('nearest_reward_ledger')
        contract=contract_from_frozen(frozen)
        contract.training_capacity=PolicyCapacity(*cfg.capacity)
        host=NativeTrainingHost(None,attempt,contract,frozen)
        host.first_draw=1
        with patch('_cr12_native_bounded_training.run_multi_robot_baseline',side_effect=StopBeforeNative) as call:
            with pytest.raises(StopBeforeNative):
                host.start_episode()
        host.recorder.trace.close()
        stage_record=call.call_args.args[1]
        derived=contract_from_frozen(stage_record)
        assert derived.training_taskset_id!=contract.training_taskset_id
        assert stage_record['instance_ordinal']==1
        stage=json.loads((attempt/'episode_000/instance.json').read_bytes())
        assert stage['taskset']==derived.training_taskset_id
        settings=json.loads(STARTUP_INPUT.read_bytes())
        assert derived.servo_settings['drive_type']=='force' and derived.formal_force
        assert derived.arm_gravity['identity']==derived.servo_settings['gravity_selection']
        assert derived.METHOD=='bounded_happo' and not hasattr(derived,'settings')
        assert derived.scenario.execution_recovery is None
        assert derived.scenario.positioning_contract==settings['positioning_contract']
        assert derived.scenario.departure_contract==settings['departure_contract']
        for key in ('frame_pose_guard','off_policy','measurement_profile','scan_contract'):
            source='camera_pose_guard' if key=='frame_pose_guard' else key
            assert getattr(derived,key)==settings[source]
        assert json.loads(derived.scenario.carrier_profile_bytes)==cfg.carrier_profile


def test_retained_stage_stop_and_final_close(tmp_path):
    for name,retain in [('episode_000',True),('episode_001',False)]:
        folder=tmp_path/name
        folder.mkdir()
        recorder=CompactRecorder(folder,'cpu')
        try:
            recorder.note_stop_intent('stage_end',closeout_contract='failed_closeout_v1',retain_app=retain)
            _,origin=poll_stop_origin(folder/'entry_trace.jsonl',0)
            assert (origin is None)==retain
        finally:
            recorder.trace.close()


def test_fixed_k_can_collect_across_sampled_time_limits(tmp_path):
    from dataclasses import replace
    from test_cr12_unified_capacity_training import CPUHost
    from run_cr12_native_bounded_training import _optimize
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_checkpoint import BoundedOptimizationState

    cfg=replace(TrainingConfig.read(layout.ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/training.json'),
                horizon=12,rollout=2,checkpoint_output=None)

    class SampledCPUHost(CPUHost):
        def start_episode(self):
            if hasattr(self,'fixture'):
                self.fixture.close()
            self.contract=cfg.contract(episode=len(self.stages))
            self.contract.training_capacity=PolicyCapacity(*cfg.capacity)
            episode=super().start_episode()
            assert not episode.bridge.births
            assert not episode.bridge.current().lifecycle_state.cumulative_failed_pairs.any()
            return episode

    class CollectorFull(Exception):
        pass

    def stop_at_review(state,**kwargs):
        rows=state.active_rollout.history.records
        assert len(rows)==2
        assert [r.source_namespace for r in rows]==[s['namespace'] for s in host.stages[:2]]
        assert [r.next_source_namespace for r in rows]==[s['namespace'] for s in host.stages[1:]]
        assert len({s['taskset'] for s in host.stages})==3
        raise CollectorFull

    host=SampledCPUHost(None,tmp_path,cfg.contract(),{})
    try:
        with patch.object(BoundedOptimizationState,'update',stop_at_review),pytest.raises(CollectorFull):
            _optimize(host,None,'CPU_FIXTURE',cfg)
    finally:
        if hasattr(host,'fixture'):
            host.fixture.close()


def test_configured_task_count_uses_registered_shape(tmp_path):
    from dataclasses import replace
    from _cr12_surface_instances import materialize
    from _cr12_layout_b_scenario import load_training_scenario
    from review_cr12_surface_pool import open_episode

    cfg = TrainingConfig.read(layout.ROOT/'scripts/environments/configs/cr12_s5_surface_pool_v1/training.json')
    execution = materialize(cfg.pool_file, range(len(cfg.robots)), 7, cfg.instance_seed, 0,
                            'fixed', cfg.pool_sha256, cache=tmp_path)
    taskset = load_training_scenario(execution, cfg.horizon, cfg.carrier_profile).taskset_sha256
    cfg = replace(cfg, tasks=list(range(7)), taskset_sha256=taskset, instance_mode='fixed')
    result = open_episode(cfg.contract(), cfg, 0)
    assert result['valid_tasks'] == 7 and result['mask_shape'] == [10, 301]

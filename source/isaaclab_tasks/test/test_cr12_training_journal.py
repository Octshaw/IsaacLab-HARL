"""CPU physical feedback with the real Collector, Reviewed update and R3-C publication."""
from contextlib import contextmanager
from dataclasses import replace
import json
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest
import torch

from test_cr12_unified_capacity_training import CPUHost, PILOT, PolicyCapacity, TrainingConfig, assert_tree_equal, optimize
from test_cr12_native_bounded_training import FixtureHost
from _cr12_training_journal import resources


class JournalCPUHost(CPUHost):
    @contextmanager
    def next_episode(self, ended):
        assert ended.bridge.counts['terminal_ack_count'] == 1
        old = self.fixture
        try:
            yield self.start_episode()
        finally:
            old.close()


def read_rows(folder, stream):
    return [json.loads(line) for line in (folder/f'training_{stream}.jsonl').read_text().splitlines()]


def run(folder, config, host_type=JournalCPUHost):
    folder.mkdir(parents=True)
    contract = config.contract()
    contract.training_capacity = PolicyCapacity(*config.capacity)
    host = host_type(None, folder, contract, {})
    try:
        optimize(host, None, subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(), config)
    finally:
        host.fixture.close()
    return host


def test_multik_resume_and_legacy_equivalence(tmp_path):
    cfg = replace(TrainingConfig.read(PILOT), horizon=36, rollout=2, updates=2, schedule=4,
                  checkpoint_interval=2, append_evidence=True)
    a = tmp_path/'new'/'A'
    host = run(a, cfg)
    slots = read_rows(a, 'slots')
    updates = read_rows(a, 'updates')
    assert [s['global_d12'] for s in slots] == [1,2,3,4]
    assert len({tuple(s['transition']) for s in slots}) == 4
    assert slots[1]['namespace'] == slots[2]['namespace'] != slots[3]['namespace']
    assert [s['bootstrap'] for s in slots] == ['NEXT_CURRENT']*2+['TIME_LIMIT_PRE_RESET_ACTUAL_V2','NEXT_CURRENT']
    assert slots[2]['terminal'] and slots[2]['next_namespace'] == slots[3]['namespace']
    assert [s['global_d12'] for s in updates] == [[1,2],[3,4]]
    assert [s['checkpoint']['status'] for s in updates] == ['not_scheduled','validated']
    assert len(host.slots)==2 and len(host.updates)==1 and not host.collected_keys
    assert not (a/'training.json').exists()
    for row in slots:
        physical = json.loads((a/row['behavior_archive']).read_bytes())['finished_d12'][row['slot']]
        behavior = physical['behavior']
        mask = torch.zeros(behavior['mask_shape'], dtype=torch.bool)
        for robot, choices in enumerate(behavior['legal_indices']):
            mask[robot, choices] = True
        raw = torch.tensor(behavior['raw_capacity'], dtype=torch.int64)
        logprob = torch.tensor([float('nan') if v is None else v for v in behavior['logprob']],
                               dtype=torch.float32)
        digest = hashlib.sha256(b''.join(v.numpy().tobytes() for v in (raw,logprob,mask))).hexdigest()
        assert digest == row['behavior_digest'] == physical['behavior_digest']
        assert row['authority_receipt']==physical['authority_receipt'] and row['facts_token'] is not None
        assert row['physics_after']-row['physics_before']==12
        assert row['dvm_count']==sum(physical['dvm']) and row['padding_robots']==2
        assert 'behavior' not in row and 'logprob' not in row
    for u in updates:
        assert u['s10'] and len(u['transaction'])==64 and u['skipped']>=2
        assert u['critic_step_delta']==1 and u['actor_step_delta'][2:]==[0,0]
        assert u['actor_steps']==host.updates[-1]['actor_steps'] or u['update']==1
        assert u['resources']['rss_bytes']>0 and u['physics_intervals']==24
    pointer = json.loads((a/'checkpoint_2/latest.json').read_bytes())
    assert pointer['manifest_sha256']==updates[-1]['checkpoint']['manifest_sha256']
    assert updates[-1]['checkpoint']['output']['bytes']>0
    progress = json.loads((a/'training_progress.json').read_bytes())
    assert progress['export_errors']=={} and progress['fsynced']['slots']==4
    assert read_rows(a,'events')[1]['event']=='FRESH_START'
    # Identical synthetic namespaces, seed, learner and task. Compare the actual original projections.
    legacy = run(tmp_path/'legacy'/'A', replace(cfg, append_evidence=False))
    for s, old in zip(slots, legacy.slots, strict=True):
        assert (s['behavior_digest'],s['reward'],s['transition'])==(old['behavior_digest'],old['reward'],old['receipt'])
    assert [(u['actor_steps'],u['critic_steps'],u['factor']) for u in updates]==[
        (u['actor_steps'],u['critic_steps'],u['factor']) for u in legacy.updates]
    gen = Path('checkpoint_2')/pointer['generation_directory']
    for tensor_path in (a/gen).rglob('*.pt'):
        relative = tensor_path.relative_to(a/gen)
        if relative.parts[0] != 'continuation':
            assert_tree_equal(torch.load(tensor_path, weights_only=True),
                              torch.load(legacy.attempt/gen/relative, weights_only=True))
    # New interpreter with no learner/episode or writer carried across.
    subprocess.run([sys.executable,'-B','-X','utf8',__file__,str(tmp_path)],check=True)
    b=tmp_path/'B'
    resume=next(r for r in read_rows(b,'events') if r['event']=='RESUME_FROM_CHECKPOINT')
    assert resume['parent']['manifest_sha256']==pointer['manifest_sha256'] and resume['parent']['update']==2
    us=read_rows(b,'updates')
    assert len(us)==1 and us[0]['update']==3 and us[0]['global_d12']==[5,6]
    assert us[0]['restart_events'][-1]['interrupted_episodes']==1
    assert us[0]['restart_events'][-1]['generated_reward']==0
    assert slots[-1]['namespace']!=read_rows(b,'slots')[0]['namespace']


def test_partial_d12_and_export_failure(tmp_path):
    cfg=replace(TrainingConfig.read(PILOT), append_evidence=True)
    p=tmp_path/'partial'
    class Partial(FixtureHost):
        stop_after_three=True
    p.mkdir()
    host=Partial(None,p,None,None)
    try:
        with pytest.raises(RuntimeError, match='before decision boundary'):
            optimize(host,None,'partial',cfg)
        assert host.resources['runtime'].bridge.counts['business_intervals']==3
        assert not (p/'training_slots.jsonl').exists() and not (p/'training_updates.jsonl').exists()
        assert read_rows(p,'events')[-1]['outcome']=='interrupted'
    finally:
        host.close_episode()
    a=tmp_path/'fault'
    class BrokenSlotExport(JournalCPUHost):
        def start_episode(self):
            (self.attempt/'training_slots.jsonl').mkdir(exist_ok=True)
            return super().start_episode()
    run(a,replace(cfg,horizon=120,rollout=2,updates=1,checkpoint_output=None),BrokenSlotExport)
    status=json.loads((a/'training_progress.json').read_bytes())
    assert status['export_errors']['slots'] and 'slots' not in status['fsynced']
    assert read_rows(a,'updates')[0]['s10']


def test_resource_unavailable_and_configuration(tmp_path, monkeypatch):
    monkeypatch.setattr(torch.cuda,'is_initialized',lambda:False)
    sample=resources(tmp_path)
    assert sample['device_total_used_memory_bytes'] is None and sample['process_gpu_memory_bytes'] is None
    assert not TrainingConfig.read(PILOT).append_evidence and TrainingConfig.read(PILOT).checkpoint_interval==1
    cfg=TrainingConfig.read(PILOT.with_name('cr12_bounded_training_10_300_m2n4_long_pilot_v1.json'))
    assert cfg.contract().training_horizon==6144 and cfg.capacity==[10,300] and cfg.mode=='fresh'
    assert (cfg.rollout,cfg.updates,cfg.schedule,cfg.checkpoint_interval)==(32,12,12,4)


def test_10_300_completion_in_compact_history(tmp_path):
    from test_cr12_normal_completion_reward import CompletionHost
    cfg = replace(TrainingConfig.read(PILOT), capacity=[10, 300], horizon=120,
                  rollout=3, updates=1, checkpoint_output=None, append_evidence=True)
    folder = tmp_path/'completion'
    run(folder, cfg, CompletionHost)
    slots = read_rows(folder, 'slots')
    update, = read_rows(folder, 'updates')
    assert [r['completions'] for r in slots] == [0, 1, 0]
    assert slots[1]['reward'] == pytest.approx(.9996)
    assert update['reward'] == pytest.approx(sum(r['reward'] for r in slots))
    assert update['completions'] == 1 and update['s10']
    assert update['episodes_started_in_attempt'] == 1
    assert all(r['padding_robots'] == 8 and r['capacity'] == [10, 300] for r in slots)
    assert all(r['actual'] == [2, 4] for r in slots)
    assert update['actor_step_delta'][2:] == [0]*8 and update['critic_step_delta'] == 1


if __name__=='__main__':
    root=Path(sys.argv[1])
    run(root/'B',replace(TrainingConfig.read(PILOT),horizon=36,rollout=2,updates=1,schedule=4,
        checkpoint_interval=2, mode='resume',checkpoint_input=str(root/'new/A/checkpoint_2'),append_evidence=True))

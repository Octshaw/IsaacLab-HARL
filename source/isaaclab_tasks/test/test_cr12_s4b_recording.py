"""CPU only. Camera/Physics inputs in the transaction fixtures are synthetic."""
import sys
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'scripts/environments'))
from _cr12_lightweight_recording import LightweightJournal, experiment_status, read_batches
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_surface_contract import RECOVERY_INPUT, ROOT, natural_record, select_recording, select_s4_p1_profile


def checkpoint(journal, block):
    return journal.write(dict(event='m2_evidence_checkpoint',block_index=block),return_prefix=True)


def test_runtime_business_summary_keeps_tail_and_legacy_counter():
    from test_cr12_multi_robot_bridge import TeamFixture
    from test_cr12_multi_robot_dispatcher import LightRuntime
    from run_cr12_carrier_transfer import project_lifecycle_business_transitions

    host, team = LightRuntime(), TeamFixture()
    try:
        rt, bridge = host.r, team.bridge
        rt.bridge = bridge
        rt.lightweight = True
        empty = rt.summary()['multi_robot']['business']['business_history']
        assert empty['last_decision'] is empty['last_block'] is None
        team.begin(); team.intervals(); team.finish()
        team.begin()  # An interrupted OPEN can be newer than the latest settled block.
        rt.first_failure = dict(category='SYNTHETIC_FAILURE', where='synthetic_during_open')
        full = bridge.summary()
        result = dict(runtime=rt.summary())
        project_lifecycle_business_transitions(result, SimpleNamespace(LIFECYCLE_RECONNECTION=True))
        probe = result['runtime']
        assert probe['first_failure'] == rt.first_failure and result['business_transitions'] == 1
        assert probe['recording_mode'] == 'lightweight' and not probe['probe_evidence_complete']
        summaries = [probe['multi_robot']['business'], probe['lifecycle_reconnection']['business']]
        for summary in summaries:
            assert 'decisions' not in summary and 'blocks' not in summary
            history = summary['business_history']
            assert history['decision_count'] == 2 and history['block_count'] == 1
            assert history['last_decision'] == full['decisions'][-1]
            assert history['last_block'] == full['blocks'][-1]
            assert probe[history['prefix_field']] is probe['experiment_prefix']
            assert summary['last_outcome'] == full['last_outcome']
        rt.lightweight = False
        full_probe = rt.summary()
        for section in ('multi_robot', 'lifecycle_reconnection'):
            business = full_probe[section]['business']
            assert business['blocks'] == bridge.blocks and business['decisions'] == bridge.decisions
            assert 'business_history' not in business
    finally:
        team.close(); host.close()


def test_partial_and_poison(tmp_path,monkeypatch):
    from unittest.mock import patch
    j=LightweightJournal(tmp_path/'episode',identity={'episode':'cpu'})
    state={'event':'m2_binding','robot_id':1,'binding':{'task_id':2}}
    receipt=j.write(state,return_prefix=True)
    state['binding']['task_id']=3
    assert receipt['schema']=='cr12_memory_event_v1' and j.snapshot_prefix()['last_sequence']==0
    checkpoint(j,1)
    assert list(read_batches(j.folder))[0][1][0]['binding']['task_id']==2
    with patch('_cr12_lightweight_recording.os.fsync',side_effect=OSError('flush failed')):
        checkpoint(j,2)
    j.write_probe_seal(dict(event='probe_sealed',probe={}))
    prefix=j.snapshot_prefix()
    assert prefix['failure'] and prefix['committed_block']==1 and not prefix['sealed']
    assert len(list(j.folder.glob('*.partial')))==1 and len(list(read_batches(j.folder)))==1
    only=next(j.folder.glob('*.z'))
    only.write_bytes(only.read_bytes()[:-1])
    with pytest.raises(ValueError,match='damaged'):
        list(read_batches(j.folder))


def test_factory_modes(tmp_path,monkeypatch):
    # The frozen preparation entry installs a process-local import guard.
    monkeypatch.setattr(sys,"meta_path",list(sys.meta_path))
    from _cr12_bounded_training_config import TrainingConfig, PILOT
    from _cr12_m2_a_representative import contract_from_record
    from dataclasses import replace
    config=TrainingConfig.read(PILOT)
    assert config.contract().recording_mode=='full' and 'recording_mode' not in config.record()
    light=replace(config,recording_mode='lightweight')
    assert TrainingConfig(**light.record()).contract().recording_mode=='lightweight'
    with pytest.raises(ValueError):replace(config,recording_mode='other')
    frozen=natural_record(RECOVERY_INPUT,ROOT/'cpu_s4b_only',120,14400,25200)
    select_s4_p1_profile(frozen)
    for mode in ('full','lightweight'):
        current=copy.deepcopy(frozen)
        select_recording(current,mode)
        result=contract_from_record(json.loads(json.dumps(current)))
        assert result.recording_mode==mode and result.formal_force
        from run_cr12_carrier_transfer import create_execution_journal
        from _cr12_compact_evidence import TrackedDurableJournal
        compact,w=create_execution_journal(SimpleNamespace(output_dir=tmp_path,case_id=result.CASE),current,result)
        assert compact and isinstance(w,LightweightJournal if mode=='lightweight' else TrackedDurableJournal)
    (tmp_path/'training').mkdir()
    compact,w=create_execution_journal(SimpleNamespace(output_dir=tmp_path/'training',case_id='cpu'),
        {'training':light.record(),'attempt_index':1},light.contract())
    assert compact and isinstance(w,LightweightJournal)


@pytest.mark.parametrize('light,fail_write',[(False,False),(True,False),(True,True)])
def test_mixed_d12_and_paper_data(tmp_path,monkeypatch,light,fail_write):
    from test_cr12_s3b_recovery import test_m3_five_bindings_and_independent_business_replay as run
    from test_cr12_multi_robot_bridge import B
    from _cr12_compact_evidence import TrackedDurableJournal
    journal=(LightweightJournal(tmp_path/'experiment',identity={'source':'CPU_FIXTURE','M':3,'N':4})
             if light else TrackedDurableJournal(tmp_path/'full.jsonl',identity={'source':'CPU_FIXTURE'}))
    if fail_write:
        from _cr12_lightweight_recording import publish
        def fail_third(temp,path):
            if path.name.startswith('00000003-'):raise OSError('Injected post-authority write failure')
            publish(temp,path)
        monkeypatch.setattr('_cr12_lightweight_recording.publish',fail_third)
    saved_begin=B.MultiRobotLifecycleBridge.begin_block
    saved_finish=B.MultiRobotLifecycleBridge.finish_block
    saved_callback=MultiRobotRuntime.callback
    def begin(b,*args,**kw):
        if not b.blocks:
            b.lightweight=light
            original=b.emit
            def record(event,**row):
                journal.write(dict(event=event,**row))
                original(event,**row)
            b.emit=record
            b.camera_team.lightweight=light
            original_cam=b.camera_team.emit
            def camera(event,**row):
                journal.write(dict(event=event,**row))
                original_cam(event,**row)
            b.camera_team.emit=camera
            for owner in b.camera_team.owners.values():owner.lightweight=light
        return saved_begin(b,*args,**kw)
    def finish(b,samples,bounds,**kw):
        slots=[SimpleNamespace(sample=s,phase='CPU',session=None) for s in samples]
        host=SimpleNamespace(slots=slots,lightweight=light,camera_team=b.camera_team,profile=SimpleNamespace(),
            output_dir=tmp_path,artifacts=[],event=lambda e,**p:journal.write(dict(event=e,**p)),
            _check_task_wall=lambda s:None)
        kw['on_delivery']=lambda r,receipt:MultiRobotRuntime._save_delivery(host,r,receipt)
        row=saved_finish(b,samples,bounds,**kw)
        checkpoint(journal,row['block_index'])
        return row
    def callback(runtime,*args):
        # Original fixture supplies FK at q=0. Use a stationary synthetic carrier and dq.
        old=runtime.event
        def event(name,**p):
            if name=='m2_source_boundary':
                samples=[dict(s,q=np.zeros(6),dq=np.zeros(6),carrier=dict(s['carrier'],
                    pose=s['body_poses']['agv'],link_velocity_w=np.zeros(6))) for s in p['samples']]
                packet=dict(event=name,clock=samples[0]['clock'],samples=samples)
                journal.write(packet if light else B.plain(packet))
            elif name=='m2_interval_phase':
                journal.write(dict(event=name,**p))
            return old(name,**p)
        runtime.event=event
        try:return saved_callback(runtime,*args)
        finally:runtime.event=old
    monkeypatch.setattr(B.MultiRobotLifecycleBridge,'begin_block',begin)
    monkeypatch.setattr(B.MultiRobotLifecycleBridge,'finish_block',finish)
    monkeypatch.setattr(MultiRobotRuntime,'callback',callback)
    run(monkeypatch,tmp_path,12)
    rewards=[json.loads(line) for line in (tmp_path/'nearest_reward.jsonl').read_text().splitlines()]
    assert sum(r['team_reward'] for r in rewards if r['event']=='reward')==pytest.approx(3.9984)
    if light:
        journal.write_probe_seal(dict(event='probe_sealed',probe={'status':'CPU_FIXTURE_COMPLETE'}))
        if fail_write:
            assert journal.snapshot_prefix()['failure']['event']=='m2_evidence_checkpoint'
            assert [h['block'] for h,_ in read_batches(journal.folder)]==[1,2]
            status=experiment_status(journal.folder)
            assert status['outcome']=='interrupted' and status['last_complete_d12']==2 and status['recording_error']
            return
        assert not journal.snapshot_prefix()['failure'],journal.snapshot_prefix()
        batches=list(read_batches(journal.folder))
        assert [h['block'] for h,_ in batches]==[1,2,3,4,4] and batches[-1][0]['kind']=='seal'
        rows=[row for _,items in batches for row in items]
    else:
        rows=[json.loads(l) for l in journal.path.read_bytes().splitlines()]
    def events(name):return [r for r in rows if r['event']==name]
    ends=events('m2_block_complete')
    amounts=[len(r['complete']) for r in ends]
    assert amounts==[1,1,0,2]
    assert np.sum(np.cumsum([0]+amounts[:-1])*.1/4)==pytest.approx(.125)
    assert len(events('m2_binding'))==5 and len(events('m2_adapter_retired'))==5
    starts=events('m2_block_begin')
    assert starts[-1]['effective'][0]==[1,-1,2] and not starts[-1]['legal_mask'][0][1][2]
    assert ends[2]['outcome']['new_failed_pairs'][0][1][2] and ends[-1]['terminal']
    assert len(events('m2_camera_cancel_before_on'))==1 and all(not r['on_policy'] for r in starts)
    if light:
        poses=events('trajectory')
        assert experiment_status(journal.folder)['outcome']=='terminated'
        assert len(poses)==len(events('m2_interval_phase'))==48
        assert poses[-1]['clock'][0]-poses[0]['clock'][0]==47
        positions=np.array([[r[1][3::4] for r in sample['robots']] for sample in poses])
        assert np.linalg.norm(np.diff(positions,axis=0),axis=-1).sum()==0
        assert len(events('m2_scan_delivery'))==4 and not list(tmp_path.rglob('*.png'))
    else:
        assert len(events('m2_artifact_saved'))==4 and len(list(tmp_path.rglob('*.png')))==4


def test_actual_collector_records(tmp_path, monkeypatch):
    # Some geometry fixtures install the GUI preparation import boundary at
    # collection time. Preserve that process boundary for the separate HARL test.
    if any(type(f).__module__ == '_cr12_gui_preparation' for f in sys.meta_path):
        import subprocess
        node = str(Path(__file__).resolve()) + '::test_actual_collector_records'
        import os
        assert not os.environ.get('CR12_ISOLATED_COLLECTOR_TEST'), 'Collector process also inherited preparation guard'
        subprocess.run([sys.executable, '-B', '-m', 'pytest', '-q', node], check=True,
                       env=dict(os.environ, CR12_ISOLATED_COLLECTOR_TEST='1'))
        return
    # Reuse the mixed C/R/F bounded transaction without invoking the optimizer.
    from test_cr12_s3b_recovery import test_bounded_collector_mixed_release_and_new_claim
    from test_cr12_multi_robot_bridge import B
    from _cr12_training_journal import TrainingJournal
    from _cr12_native_bounded_training import behavior_digest
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_history import BoundedHistoryCollector
    store=LightweightJournal(tmp_path/'physics',identity={'source':'CPU'})
    learning=TrainingJournal(tmp_path)
    learning.begin(1,0)
    original=BoundedHistoryCollector.append
    finish=B.MultiRobotLifecycleBridge.finish_block
    def publish(b,*args,**kw):
        row=finish(b,*args,**kw)
        store.write(dict(event='m2_block_complete',**row))
        checkpoint(store,row['block_index'])
        return row
    def append(history,**kw):
        result=original(history,**kw)
        row=history.records[-1]
        sample=row.effective.resolver_result.receipt.sample
        prefix=store.snapshot_prefix()
        logprob=sample.behavior_logprob.flatten().tolist()
        slot=dict(block=row.rollout_slot+1,behavior_digest=behavior_digest(sample),dvm=sample.decision.decision_valid_mask.flatten().tolist(),
            behavior=dict(raw=sample.policy_raw_capacity.flatten().tolist(),logprob=[p if np.isfinite(p) else None for p in logprob]),
            episode_folder='physics',experiment_prefix=prefix)
        learning.committed_lightweight_slot(row,slot,history)
        return result
    monkeypatch.setattr(B.MultiRobotLifecycleBridge,'lightweight',True)
    monkeypatch.setattr(B.MultiRobotLifecycleBridge,'finish_block',publish)
    monkeypatch.setattr(BoundedHistoryCollector,'append',append)
    test_bounded_collector_mixed_release_and_new_claim()
    assert not learning.errors and learning.synced['slots']==3
    rows=[json.loads(line) for line in (tmp_path/'training_slots.jsonl').read_bytes().splitlines()]
    assert [r['dvm_count'] for r in rows]==[2,0,2]
    assert [r['critic_slots'] for r in rows]==[1,1,1] and all(np.isfinite(r['critic_value']).all() for r in rows)
    assert all(r['block']==r['experiment_prefix']['committed_block'] for r in rows)
    assert all(p is None for p in rows[1]['behavior']['logprob'])
    learning.close([], 'cpu_collection_only')


def test_loss_observer_cpu(monkeypatch):
    import torch
    from test_cr12_multi_robot_bridge import B
    from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_event_training_actor_mutation as actor_module
    actor=SimpleNamespace(clip_param=.2,entropy_coef=.01)
    x=torch.ones((1,1))
    inputs=SimpleNamespace(obs=x,rnn_states=x,actions=x,masks=x,available_actions=x,
                           behavior_old_logprobs=x,advantages=x)
    monkeypatch.setattr(actor_module,'_actor_evaluate_v1',lambda **kw:(x,torch.tensor(.75)))
    args=dict(actor=actor,inputs=inputs,loss_indices=(0,),factor_before=x)
    expected=actor_module._actor_loss_v1(**args)
    with actor_module.record_actor_entropy() as observed:
        assert torch.equal(actor_module._actor_loss_v1(**args),expected)
    assert observed=={id(actor):[.75]}


def test_ordinary_release_lightweight(monkeypatch):
    from test_cr12_s3b_recovery import test_release_with_peer_completion_and_rearm
    from test_cr12_multi_robot_bridge import B
    monkeypatch.setattr(B.MultiRobotLifecycleBridge,'lightweight',True)
    test_release_with_peer_completion_and_rearm(0,(0,))


def test_short_batch_write(tmp_path,monkeypatch):
    j=LightweightJournal(tmp_path/'episode',identity={'episode':'cpu'})
    original=Path.open
    class ShortFile:
        def __init__(self,stream):self.stream=stream
        def __enter__(self):return self
        def __exit__(self,*exc):self.stream.close()
        def write(self,data):return self.stream.write(data[:5])
    def short(path,*args,**kwargs):
        stream=original(path,*args,**kwargs)
        return ShortFile(stream) if path.suffix=='.partial' else stream
    monkeypatch.setattr(Path,'open',short)
    checkpoint(j,1)
    assert j.failure and j.snapshot_prefix()['last_sequence']==0 and not list(read_batches(j.folder))
    assert experiment_status(j.folder)['recording_error']


def test_side_cache_near_original_overlap_boundary():
    from test_cr12_dual_runtime_support import make_scene, poses, support
    left, right = make_scene(0), make_scene(1)
    left_poses = poses(0)
    cache = {}
    variants = [poses(0), poses(0)]
    for index, right_poses in enumerate(variants):
        for transform in right_poses.values():
            transform[1, 3] = .204 + (1 if index == 0 else -1) * 1e-10
        args = (left, left_poses, right, right_poses)
        if index == 0:
            assert support.check_cross_geometry(*args, side_cache=cache) == support.check_cross_geometry(*args)
        else:
            diagnostics = []
            for opt in ({}, {"side_cache": cache}):
                with pytest.raises(support.DriveCheckError) as exc:
                    support.check_cross_geometry(*args, **opt)
                diagnostics.append(exc.value.details)
            assert diagnostics[0] == diagnostics[1]

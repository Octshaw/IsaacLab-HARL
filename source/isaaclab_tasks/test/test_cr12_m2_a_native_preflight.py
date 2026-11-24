"""Offline tests. Device, joints and source clocks in the fixture are synthetic."""
import json
import time
from types import SimpleNamespace

import test_cr12_layout_b_integration as layout
import test_cr12_m3n50_a2_integration as baseline
from _cr12_m2_a_representative import MAP, RepresentativeContract
from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
from _cr12_shared_task_scenario import scenario_from_identity


def test_single_pair_identity_and_cache():
    contract = RepresentativeContract()
    scene = contract.scenario
    old = baseline.load_training_scenario(baseline.MAP, scene.horizon)
    assert scene.identity()['task_goal_sha256'] == old.identity()['task_goal_sha256']
    rows = json.loads(MAP.read_bytes())['pairs']
    assert rows == [r for r in json.loads(baseline.MAP.read_bytes())['pairs'] if r['robot_id'] == 1]
    assert [list(scene.legal_tasks(r)) for r in range(3)] == [[], [13], []]
    reuse = FrozenScenarioReuse.from_frozen({},run_id='CPU_TEST',role='NATIVE')
    with reuse.activate():
        for _ in range(2):
            assert scenario_from_identity(scene.identity()).identity() == scene.identity()
    assert reuse.summary()['hits'] >= 1


def test_external_nearest_owned_chain_and_park(tmp_path):
    contract = RepresentativeContract()
    f = layout.Fixture(scenario=contract.scenario)
    try:
        baseline.run_chain(f, tmp_path, representative=contract)
        opens = [p for event,p in f.events if event == 'representative_open']
        assert [p['task13_legal'] for p in opens] == [[False,True,False],[False]*3]
        assert not any(p['on_policy'] for p in opens)
        assert f.bridge._pending is None and f.bridge.nearest_reward.admission is None
        rows = [json.loads(line) for line in (tmp_path/'nearest_reward.jsonl').read_text().splitlines()]
        receipt, next_open = rows[-2:]
        assert receipt['delta_completion'] == 1 and receipt['team_reward'] == .9996
        assert next_open['event'] == 'next_open'
        assert next_open['authority_receipt_id'] == receipt['authority_receipt_id']
        assert next_open['completed_transition_key'] == receipt['transition_key']
        assert not receipt['terminated'] and not receipt['truncated']
        from _cr12_m2_a_representative import RepresentativeEvidence
        sink = RepresentativeEvidence(tmp_path)
        # Handoff is a separate CPU host test. This event represents its returned pause.
        events = f.events + [('bounded_business_paused',{})]
        for seq,(event,fields) in enumerate(events,1):
            sink.consume(dict(fields,event=event),dict(journal_sequence=seq))
        sink.finish()
        assert sink.result['completed'],sink.errors
    finally:
        f.close()


def test_command_budget_and_finite_host_close(tmp_path, monkeypatch):
    from _cr12_m2_a_representative import SELECTION, contract_from_record
    from _cr12_multi_robot_runtime import nearest_reward_output
    from _cr12_native_bounded_training import NativeTrainingHost
    from supervise_cr12_carrier_poisson_reference import build_child_environment, build_failed_closeout_administrative_budget
    from run_cr12_carrier_transfer import read_failed_closeout_entry_budget, read_wait_policy_entry
    contract = RepresentativeContract()
    group = 'logs/scan_assignment/20261122_m3n50_m2_a'
    attempt = layout.ROOT/group/'attempt_01'
    frozen = json.loads(json.dumps(dict(representative=SELECTION,candidate=contract.CANDIDATE,
        profile=contract.profile_manifest(),scenario=contract.scenario.identity(),scene_contract=contract.scene_contract(),
        limits=contract.LIMITS,nearest_reward_ledger=True,run_group=dict(output_relative_path=group),attempt_index=1,
        wait_policy='fixed_5s_active_scope_v1',normal_watchdog_s=5.,closeout_contract='failed_closeout_v1')))
    assert contract_from_record(frozen).METHOD == 'nearest'
    assert nearest_reward_output(frozen,tmp_path) == tmp_path/'nearest_reward.jsonl'
    start = time.monotonic()
    packet = build_failed_closeout_administrative_budget(frozen,started=start,issued_at_s=time.monotonic(),
        prior_cumulative_s=0,cumulative_limit_s=contract.LIMITS['cumulative_tree_s'],attempt=attempt)
    env,_,_ = build_child_environment(frozen,attempt=attempt,administrative_budget=packet)
    assert read_failed_closeout_entry_budget(frozen,environ=env)==packet
    assert read_wait_policy_entry(frozen,environ=env)['normal_watchdog_s']==5.
    calls = []
    runtime = SimpleNamespace(first_failure=None,sealed_probe=None,bounded_parked=True,seal=lambda:calls.append('seal'))
    host = NativeTrainingHost(object(),tmp_path,contract,frozen)
    host.resources['runtime']=runtime
    host.recorder=object()
    def steps():
        try:
            yield runtime
            raise AssertionError('extra outer update after parked D12')
        finally:
            calls.append('closed generator')
    host.steps=steps()
    assert host.pump_to_pause() is runtime
    def close(recorder,resources,app,observe,*,retain_app):
        assert not retain_app and resources['runtime'].compact_exit
        calls.append('original close_reference')
    monkeypatch.setattr('_cr12_native_bounded_training.close_reference',close)
    host.close_episode()
    assert calls==['seal','closed generator','original close_reference']


def test_review_three_products_and_parked_boundary():
    from _cr12_multi_robot_business_review import BusinessCameraSink
    from _cr12_multi_robot_handoff_review import HandoffReviewSink
    contract = RepresentativeContract()
    f = layout.Fixture(scenario=contract.scenario)
    try:
        business = BusinessCameraSink(scenario=contract.scenario, require_complete=False)
        for seq,(event,data) in enumerate(f.events,1):
            if event=='m2_camera_initialized_one':
                business.consume(dict(event=event,**data),dict(journal_sequence=seq))
        assert not business.errors and len(business.initialized_cameras)==3
    finally:
        f.close()
    # Replay the post-finalize edge against a copied released boundary.
    sink = HandoffReviewSink(contract=contract,scenario=contract.scenario)
    sink.outer=9
    sink.active=True
    sink.permitted=False
    sink.pre=sink.post=sink.last_source=15
    sink.collected=12
    sink.finalized=1
    stamp=dict(pre_count=15,post_count=15,pending=0,phase='OUTSIDE_STEP')
    sink.native=stamp
    sink.released=dict(clock=stamp)
    sink.service=dict(clock=stamp,finalized=0)
    sink._consume(dict(event='bounded_business_paused',outer_id=9,clock=stamp,collected=12,finalized=1,Ak_identity=None),{})
    assert sink.representative_paused and not sink.active and not sink.permitted and sink.service is None

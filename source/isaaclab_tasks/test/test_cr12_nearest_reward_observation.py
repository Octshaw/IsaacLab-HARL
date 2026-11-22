"""CPU_SYNTHETIC_PHYSICAL_FEEDBACK. All captures use the original software FSM."""
import json
from types import SimpleNamespace

import pytest

from test_cr12_shared_requests_camera import ROOT, SharedCameraFixture
from _cr12_demo_spec import current_contract
from _cr12_multi_robot_runtime import nearest_reward_output
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import Cr12LearningContractError
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_lifecycle_transition_contract import TaskLifecycleState


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def test_nearest_preflight_reaches_runtime_factory(tmp_path, monkeypatch):
    """Run the integrated child's normal runner down to the native constructor boundary."""
    import _cr12_multi_robot_runtime as runtime
    import run_cr12_carrier_transfer as carrier
    from run_cr12_shared_speed_margin import run_shared

    config = ROOT/'scripts/environments/configs/cr12_staggered_nearest_reward_observation_v1.json'
    frozen = json.loads(config.read_text(encoding='utf-8'))
    contract = current_contract(frozen['observation_selection'])
    frozen['profile'] = contract.profile_manifest()
    def construct(**kwargs):
        return SimpleNamespace(scenario=kwargs['candidate_contract'].load_scenario(), tracking_diagnostic=None, frozen_policy=None,
                               nearest_reward_path=kwargs['nearest_reward_path'])
    def candidate(*args, runtime_class, **kwargs):
        return runtime_class()
    monkeypatch.setattr(runtime, 'MultiRobotRuntime', construct)
    monkeypatch.setattr(carrier, 'run_candidate', candidate)
    native = run_shared(SimpleNamespace(output_dir=tmp_path), frozen, SimpleNamespace(note_stop_intent=None, mark=None),
                        None, {'journal': SimpleNamespace(snapshot_prefix=None)})
    assert native.nearest_reward_path == tmp_path/'nearest_reward.jsonl'
    assert native.scenario.identity() == contract.load_scenario().identity()


@pytest.fixture
def run_case(tmp_path, request):
    def make(enabled=True, directory=None):
        contract = current_contract('staggered-multidirection-demo')
        frozen = dict(profile=contract.profile_manifest())
        if enabled:
            frozen['nearest_reward_ledger'] = True
        path = nearest_reward_output(frozen, directory or tmp_path)
        f = SharedCameraFixture(scenario=contract.load_scenario(), nearest_reward_path=path)
        request.addfinalizer(f.close)
        return f, path
    return make


def test_nearest_default_and_observed_business_match(run_case):
    def execute(f):
        first = f.begin()
        f.start_capture((1,))
        f.intervals()
        f.finish()
        second = f.begin()
        f.data_off((1,))
        f.intervals()
        f.finish((1,))
        assert f.bridge.last_result.environment_result[1] is None
        assert f.bridge.collection is f.bridge.learning is None
        for row in (first, second):
            assert row['method'] == 'nearest' and 'behavior_logprob' not in row
        # Facts tokens are newly issued for each transaction, including independent fixture runs.
        outcomes = [{k: v for k, v in r['outcome'].items() if k != 'facts_consume_token'} for r in f.bridge.blocks]
        return ([(r['solver_proposal'], r['effective'], r['legal_mask']) for r in (first, second)],
                outcomes, dict(f.bridge.counts), [e for e, _ in f.events])

    baseline, path = run_case(False)
    assert path is None and baseline.bridge.nearest_reward is None
    expected = execute(baseline)
    observed, path = run_case()
    assert execute(observed) == expected
    assert read_rows(path)[0]['policy_source'] == 'EXTERNAL_NEAREST'


def test_nearest_origin_delivery_next_open_and_success(run_case, monkeypatch):
    f, path = run_case()
    b = f.bridge
    observer = b.nearest_reward
    ledger = observer.ledger
    assert ledger.domain_identity is b.domain.current_read_port.domain_identity

    # Inspect actual settlement at the entry to delivery ACK and before logical rebuild.
    ack = b.adapter.ack_authority_deliveries
    def checked_ack(outcome):
        receipt = ledger.receipts[-1]
        assert receipt.result is outcome.result
        assert receipt.admitted_publication is b._admission.admitted_publication
        assert read_rows(path)[-1]['authority_receipt_id'] == receipt.authority_receipt_id
        return ack(outcome)
    monkeypatch.setattr(b.adapter, 'ack_authority_deliveries', checked_ack)
    reset = b.reset
    def checked_reset():
        if b.last_outcome is not None:
            receipt = ledger.receipts[-1]
            assert b.current().result is receipt.result and receipt.result is b.last_outcome.result
            assert read_rows(path)[-1]['terminated'] is True
            assert b.counts['camera_retire_count'] == b.counts['adapter_retire_count'] == 4
        return reset()
    monkeypatch.setattr(b, 'reset', checked_reset)

    first = b.begin_block(f.samples(1), f.facts(1))
    assert observer.admission is None and first['effective'] == [[1, 2]]
    b.set_business_origin(3, f.samples(3)[0]['clock'][1])
    assert observer.admission.admitted_publication is b._admission.admitted_publication
    f.start_capture((0, 1))
    binding = b.adapter.binding_for(1)
    f.intervals()
    f.finish()
    assert ledger.receipts[0].team_reward == pytest.approx(-.0004)
    assert ledger.receipts[0].delta_completion == 0
    f.begin()
    assert b.adapter.binding_for(1) is binding
    admission = observer.admission
    f.data_off((1,))
    f.intervals()
    row = f.finish((1,))
    assert not row['terminal'] and b.counts['terminal_ack_count'] == 0
    receipt = ledger.receipts[-1]
    delivery = f.team.deliveries[1]
    assert receipt.team_reward == pytest.approx(.9996)
    assert delivery.binding is binding and delivery.pending.custody is f.team.archives[-1]['custody']
    assert delivery.result is receipt.result and receipt.completed_task_owners == ((2, 1),)
    assert delivery.facts_consume_token == receipt.facts_consume_token
    assert b.counts['adapter_retire_count'] == b.counts['camera_retire_count'] == 1
    with pytest.raises(Cr12LearningContractError, match='already consumed'):
        ledger.complete_transition(admission=admission, outcome=b.last_outcome, physics_step_after=row['end_step'])
    assert len(ledger.receipts) == 2

    preclaim_version = b.current().store_version
    third = f.begin()
    records = read_rows(path)
    window = records[-1]
    assert window['event'] == 'next_open' and window['store_version'] == preclaim_version
    assert window['completed_transition_key'] == list(receipt.transition_key)
    assert window['completed_task_owners'] == [[2, 1]]
    assert window['task_state'][0][2] == int(TaskLifecycleState.COMPLETED) and window['ownership'][0][2] == -1
    assert records[0]['actual_robot_ids'] == [0, 1] and records[0]['actual_task_ids'] == [0, 1, 2, 3]
    assert window['decision_valid_mask'] == third['decision_valid'] == [[[False], [True]]]
    assert window['available_actions'] == third['legal_mask']
    assert not any(row[2] for row in window['available_actions'][0])
    assert b.current().store_version > preclaim_version
    f.start_capture((1,))
    f.data_off((0, 1))
    f.intervals()
    f.finish((0, 1))
    f.begin()
    active = tuple(r for r in b.robot_ids if b.adapter.binding_for(r) is not None)
    f.start_capture(active)
    f.data_off(active)
    f.intervals()
    final = f.finish(active)
    assert final['terminal'] and b.finished and b.counts['terminal_ack_count'] == 1
    assert b.counts['logical_rebuild_count'] == 1
    records = read_rows(path)
    rewards = [r for r in records if r['event'] == 'reward']
    assert [r['team_reward'] for r in rewards] == pytest.approx([-.0004, .9996, 1.9996, .9996])
    assert [r['physics_step_before'] for r in rewards] == [3, 15, 27, 39]
    assert [r['physics_step_after'] for r in rewards] == [15, 27, 39, 51]
    assert all(r['delta_seconds'] == pytest.approx(.1) for r in rewards)
    assert len(rewards) == len(ledger.receipts) == len(b.blocks) == b.counts['finalize_count'] == 4
    assert b.counts['business_intervals'] == 48
    for r, block in zip(rewards, b.blocks, strict=True):
        assert r['authority_receipt_id'] == block['outcome']['authority_receipt_id'][0]
        assert r['facts_consume_token'] == block['outcome']['facts_consume_token'][0]
        assert r['delta_completion'] == len(block['receipts'])
    terminal = records[-1]
    assert records[-2] == rewards[-1] and sum(r['event'] == 'next_open' for r in records) == 2
    assert terminal['event'] == 'terminal_ack' and terminal['logical_rebuild_count'] == 1
    assert terminal['transition_key'] == rewards[-1]['transition_key']
    assert terminal['facts_consume_token'] == rewards[-1]['facts_consume_token']
    assert terminal['authority_receipt_id'] == rewards[-1]['authority_receipt_id']
    assert all(v == int(TaskLifecycleState.COMPLETED) for v in terminal['task_state'])
    assert b.current().episode_generation.item() == ledger.receipts[-1].episode_generation + 1
    assert b.summary()['nearest_reward']['error'] is b.summary()['nearest_reward']['export_error'] is None
    print('CPU_SYNTHETIC_PHYSICAL_FEEDBACK nearest receipts:', path)


def test_nearest_partial_and_foreign_admission(run_case):
    f, path = run_case()
    other, _ = run_case(False)
    other.begin()
    obs = f.bridge.nearest_reward
    with pytest.raises(Cr12LearningContractError, match='another retained domain'):
        obs.ledger.begin_transition(admitted_publication=other.bridge.current(), physics_step_before=3)
    f.begin()
    f.intervals()
    f.finish()
    f.begin()
    f.intervals(4)
    with pytest.raises(RuntimeError, match='full current common D12'):
        f.finish()
    assert f.bridge.failure is not None and len(obs.ledger.receipts) == 1 and obs.ledger.poisoned
    abort = read_rows(path)[-1]
    assert abort['event'] == 'aborted_admission' and (abort['physics_step_before'], abort['physics_step_after']) == (15, 19)


def test_nearest_export_failure_preserves_delivery(run_case, tmp_path):
    f, path = run_case(directory=tmp_path/'missing')
    f.begin()
    f.start_capture((1,))
    f.data_off((1,))
    f.intervals()
    row = f.finish((1,))
    observer = f.bridge.nearest_reward
    assert not path.exists() and observer.export_error['event'] == 'source'
    assert observer.ledger.receipts[-1].team_reward == pytest.approx(.9996)
    assert len(row['receipts']) == f.bridge.counts['adapter_retire_count'] == f.bridge.counts['camera_retire_count'] == 1
    assert f.begin()['method'] == 'nearest'


def test_nearest_post_authority_failure_keeps_only_observed_facts(run_case):
    f, path = run_case()
    f.begin()
    f.start_capture((1,))
    f.data_off((1,))
    f.intervals()
    def unavailable(robot, delivery):
        assert f.bridge.nearest_reward.ledger.receipts[-1].result is delivery.result
        raise OSError('synthetic delivery sink unavailable')
    with pytest.raises(OSError, match='synthetic delivery sink'):
        f.finish((1,), on_delivery=unavailable)
    assert [r['event'] for r in read_rows(path)] == ['source', 'reward']
    assert f.bridge.nearest_reward.ledger.receipts[-1].team_reward == pytest.approx(.9996)
    assert f.bridge.counts['receipt_count'] == 1
    assert f.bridge.counts['camera_retire_count'] == f.bridge.counts['adapter_retire_count'] == 0


def test_nearest_configuration_excludes_training(run_case, tmp_path):
    with pytest.raises(ValueError, match='external nearest'):
        nearest_reward_output(dict(training={}, profile=dict(method='nearest'), nearest_reward_ledger=True), tmp_path)
    with pytest.raises(ValueError, match='boolean'):
        nearest_reward_output(dict(nearest_reward_ledger='false'), tmp_path)
    f, _ = run_case()
    with pytest.raises(ValueError, match='Bounded training'):
        f.bridge.initial_learning_bundle(f.samples(1))

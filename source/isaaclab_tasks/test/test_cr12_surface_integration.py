"""S2-A surface selection and independent reopened artifact checks, CPU only."""
import hashlib
import json

import numpy as np
import pytest
from test_cr12_rgbd_scan import OpticalPort
from _cr12_m2_a_representative import contract_from_record
from _cr12_multi_robot_runtime import nearest_reward_output
from _cr12_rgbd_scan import digest, export, reconstruct
from _cr12_surface_contract import CONFIG, ROOT, ROUTED, S2A, S2A_EXTERNAL, S2A_ASSIGNED, natural_record
from _cr12_surface_delivery_review import SurfaceDeliveryReview


@pytest.mark.parametrize('entry',[S2A,S2A_EXTERNAL,S2A_ASSIGNED])
def test_cli_record_before_and_after_persistence(entry,tmp_path):
    record = natural_record(entry,ROOT/'cpu_surface_input_fixture',30000,28800,46800)
    for value in (record,json.loads(json.dumps(record))):
        contract = contract_from_record(value)
        assert contract.scenario.robot_count==3 and contract.scenario.task_count==4
        assert contract.c1_robots==(0,1,2) and len(contract.scenario.endpoint_seeds)==12
        assert contract.limits()['playing_updates']>=30008
        assert contract.METHOD==record['profile']['method']
        assert nearest_reward_output(value,tmp_path)==tmp_path/'nearest_reward.jsonl'


def test_single_replaced_configuration_and_departure():
    def read(name):
        return json.loads((CONFIG/name).read_bytes())
    prior = read(ROUTED.name)
    current = read(S2A.name)
    maps = [read(cfg['execution']) for cfg in (prior,current)]
    rows = [{(r['robot_id'],r['task_id']):r for r in m['pairs']} for m in maps]
    assert rows[0].keys()==rows[1].keys()
    assert [k for k in rows[0] if rows[0][k]!=rows[1][k]]==[(0,3)]
    excluded = read('s2a_excluded_configurations.json')[-1]
    keys = ('robot_id','task_id','world_goal_sha256','station_xyzyaw','endpoint_seed')
    assert all(excluded[k]==rows[0][0,3][k] for k in keys)
    assert rows[1][0,3]['world_goal_sha256']==excluded['world_goal_sha256']
    departures = [read(cfg['departure_waypoints']) for cfg in (prior,current)]
    assert [k for k in departures[0] if departures[0][k]!=departures[1][k]]==['r0_t3']
    assert (prior['drive'],prior['route_config'])==(current['drive'],current['route_config'])


def test_reopen_exact_delivered_scan(tmp_path):
    rgba = np.zeros((3,4,4),np.uint8)
    depth = np.full(rgba.shape[:2],.3,np.float32)
    packet,scan = reconstruct(OpticalPort(),{'distance_to_image_plane':depth},rgba,1.)
    metadata = dict(task_id=3,scan=scan)
    receipt = dict(task_id=3,robot_id=0,capture_id='test_capture')
    export(tmp_path,dict(packet,rgba=rgba,metadata=metadata))
    path = tmp_path/'capture.png'
    record = dict(receipt=receipt,metadata=metadata,relative_path='capture.png',
                  file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),rgba_sha256=digest(rgba),task_id=3)
    (tmp_path/'metadata.json').write_text(json.dumps(record))
    def review():
        sink = SurfaceDeliveryReview(tmp_path,None)
        sink.consume(dict(event='m2_receipt',receipt=receipt,metadata=metadata),dict(journal_sequence=1))
        sink.consume(dict(event='m2_artifact_saved',**record),dict(journal_sequence=2))
        return sink
    assert review().summary()['captures']==[3]
    np.save(tmp_path/'depth.npy',depth+.01)
    assert review().errors


def test_natural_host_accepts_only_completed_terminal():
    from types import SimpleNamespace
    from _cr12_native_bounded_training import NativeTrainingHost
    from _cr12_surface_contract import SurfaceContract
    c = SurfaceContract(30000,input_path=S2A_ASSIGNED)
    host = NativeTrainingHost(None,None,c,dict(representative=True))
    bridge = SimpleNamespace(finished=True, counts=dict(completion_count=4),administrative_horizon=None)
    runtime = SimpleNamespace(first_failure=None, _complete=True, sealed_probe={}, bridge=bridge)
    host.steps = iter(())
    host.resources['runtime'] = runtime
    assert c.park_after_delivery(runtime,dict(terminal=True)) is False
    assert host.pump_to_pause() is runtime
    bridge.counts['completion_count'] = 3
    with pytest.raises(RuntimeError,match='before decision boundary'):
        host.pump_to_pause()


@pytest.mark.parametrize('adapted,remaining,limit',[(True,0,10.),(True,1,18.),(True,11,98.),(False,11,10.)])
def test_fixed_post_off_deadline_and_real_delivery(adapted,remaining,limit):
    from types import SimpleNamespace
    from _cr12_failure_closeout_contract import active_owner_wait_budget, W8_POLICY
    from _cr12_multi_robot_runtime import MultiRobotRuntime, ReferenceFailure

    runtime = object.__new__(MultiRobotRuntime)
    clock = [100.]
    runtime._now = lambda: clock[0]
    runtime.profile = SimpleNamespace(post_off_d12_budget=adapted,TASK_EXECUTION_SECONDS=[28800.])
    runtime.wait_policy, runtime.normal_watchdog_s = W8_POLICY, 8.
    runtime.camera_initialized, runtime.camera_team = True, None
    binding = SimpleNamespace(robot_id=0,task_id=2,claim_token='t',goal_id='g',attempt_id='a',
                              capture_id='c',episode_generation=1)
    slot = SimpleNamespace(robot=0,binding=binding,requests_started=1,request_started=0.)
    runtime.slots = [slot]
    runtime._start_completion_tail(slot,remaining)
    if adapted:
        for _ in range(remaining):
            clock[0] += 1.22
            runtime._check_task_wall(slot)
            budget = active_owner_wait_budget(runtime)
            tail = next(t for t in budget['terms'] if t['scope']=='COMPLETION_TAIL')
            assert tail['deadline_s']==100.+limit and budget['timeout_s']==8.
        delivery_start = clock[0]
        clock[0] += 9.
        runtime._check_delivered_wall(delivery_start,[0])
        clock[0] += 1.01
        with pytest.raises(ReferenceFailure,match='delivery and retirement'):
            runtime._check_delivered_wall(delivery_start,[0])
    clock[0] = 100.+limit+.01
    assert active_owner_wait_budget(runtime)['timeout_s']==0.
    with pytest.raises(ReferenceFailure,match='Completion tail'):
        runtime._check_task_wall(slot)

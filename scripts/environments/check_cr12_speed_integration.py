"""Exercise R5-B binding, time budgets and formal motion settings without an App."""
import json
from pathlib import Path
from types import SimpleNamespace
import time
from tempfile import TemporaryDirectory

from _cr12_failure_closeout_contract import active_owner_wait_budget, failure_deadlines, poll_stop_origin
from _cr12_m2_a_representative import contract_from_record, verify_inputs
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_surface_contract import R4,R5B,ROOT,natural_record
from _cr12_speed_integration import servo_config,work_for
from prepare_cr12_speed_schedule import GROUP,HORIZON
from run_cr12_carrier_transfer import read_failed_closeout_entry_budget
from supervise_cr12_carrier_poisson_reference import build_failed_closeout_administrative_budget,build_child_environment


def check():
    group=GROUP/'D/launch01'
    frozen=natural_record(R5B,group,HORIZON,28800.,46800.)
    frozen=json.loads(json.dumps(frozen))
    contract=contract_from_record(frozen)
    verify_inputs(frozen)
    assert contract.standard_servo and contract.natural_terminal and contract.post_off_d12_budget
    assert not contract.SHARED_LEARNING and frozen.get('training') is None
    assert contract.record_software_gains and contract.servo_settings==servo_config()
    assert contract.settings['initial_task_ids']==[0,2,3] and contract.settings['followup_task_ids']==[None,1,None]
    assert [work_for(contract.scenario,i) for i in range(3)]==[contract.speed]*3
    now=time.monotonic()
    prior=2*46800.
    budget=build_failed_closeout_administrative_budget(frozen,started=now-100000.,
            prior_cumulative_s=prior,cumulative_limit_s=46800.,issued_at_s=now,attempt=group/'attempt_01')
    env,_,_=build_child_environment(frozen,attempt=group/'attempt_01',administrative_budget=budget)
    assert read_failed_closeout_entry_budget(frozen,environ=env)==budget
    assert budget['owned_hard_deadline_s'] is budget['cumulative_hard_deadline_s'] is None
    binding=SimpleNamespace(robot_id=1,task_id=2,claim_token='cpu',goal_id=1,attempt_id=1,capture_id=1,episode_generation=1)
    slot=SimpleNamespace(robot=1,binding=binding,requests_started=1,request_started=now-90000.,
                         completion_tail_started=None)
    rt=SimpleNamespace(profile=contract,slots=[slot],normal_watchdog_s=8.,wait_policy=frozen['wait_policy'],
                       original_play_started_at=now-90000.,camera_initialized=True,camera_team=None,_now=lambda:now)
    wait=active_owner_wait_budget(rt)
    assert wait['timeout_s']==8. and len(wait['terms'])==1
    MultiRobotRuntime._check_task_wall(rt,slot)
    slot.completion_tail_started=now-9.
    tail=active_owner_wait_budget(rt)
    assert tail['timeout_s']==1. and tail['selected'][0]['scope']=='COMPLETION_TAIL'
    slot.completion_tail_started=None
    snapshot=dict(binding=dict(vars(binding),request_ordinal=0),request_ids=vars(binding),
                  retired=False,evidence_revision='cpu',bound_generation=1,active_generation=1,
                  historical_backend_retired=False,close_boundary=None,capture_boundary=dict(wall_time=now-58.))
    rt.camera_team=SimpleNamespace(wait_scope_snapshot=lambda robot:snapshot)
    snapshot['state']='WAITING_DATA'
    capture=active_owner_wait_budget(rt)
    assert capture['timeout_s']==2. and capture['selected'][0]['scope']=='ACTIVE_CAPTURE'
    snapshot.update(state='CAPTURE_CLOSING',close_boundary=dict(wall_time=now-29.))
    off=active_owner_wait_budget(rt)
    assert off['timeout_s']==1. and off['selected'][0]['scope']=='ACTIVE_OFF'
    deadline=failure_deadlines(budget,now,still_playing=True)
    assert deadline['soft_deadline_s']==now+55 and deadline['hard_deadlines_s']=={'closing':now+60}
    with TemporaryDirectory() as td:
        trace=Path(td)/'timing.jsonl'
        trace.write_bytes(b'{"phase":"ready"}\n{"phase":"stop_')
        size,origin=poll_stop_origin(trace,0)
        assert origin is None
        with trace.open('ab') as stream:stream.write(b'intent","closing_origin_s":50}\n')
        _,origin=poll_stop_origin(trace,size)
        assert origin==50.
    old=json.loads(json.dumps(natural_record(R4,group,HORIZON,28800.,46800.)))
    r4=contract_from_record(old)
    base_execution=json.loads(Path(r4.scenario.execution_file).read_bytes())
    batch_execution=json.loads(Path(contract.scenario.execution_file).read_bytes())
    assert batch_execution.pop('work_motion')=='cr12_m3n4_speed_r5b_v1.json' and batch_execution==base_execution
    assert {key for key in contract.settings if contract.settings[key]!=r4.settings[key]}=={'execution','arm_control','drive'}
    assert not r4.LIMITS.get('soft_resource_wall') and not getattr(r4.scenario,'work_motion',None)
    assert old['surface_input']!=frozen['surface_input'] and r4.settings['initial_task_ids']==contract.settings['initial_task_ids']
    output=GROUP/'C'
    output.mkdir(parents=True,exist_ok=True)
    (output/'formal_preflight.json').write_text(json.dumps(frozen,indent=2)+'\n')
    (output/'cpu_contracts.json').write_text(json.dumps(dict(passed=True,source_hashes=len(frozen['direct_input_sha256']),
             asset_hashes=len(frozen['asset_sha256']),overdue_owned=budget,overdue_play_request=wait,
             independent_tail=tail,independent_capture=capture,independent_off=off,independent_close=deadline,R4_default_checked=True),indent=2)+'\n')
    print('Formal parent/child record, inputs, expired estimates, W8, tail, close and R4 default verified.')


if __name__=='__main__':
    check()

"""Pure contracts for the explicitly enabled M2 failure-closeout revision.

No runtime, simulator, clock, IO or device is created by this module.
"""
from __future__ import annotations
import copy
import math

CONTRACT = 'failed_closeout_v1'
from _cr12_demo_spec import PROFILE as DEMO_PROFILE
PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2'
PROFILES=(PROFILE,DEMO_PROFILE)
CLOCK_DOMAIN = 'python.time.monotonic.system_wide'
ADMIN_SCHEMA = 'cr12_failed_closeout_administrative_budget_v1'
FIXED_WAIT_POLICY = 'fixed_5s_active_scope_v1'
W8_POLICY = 'fixed_8s_active_scope_v1'
CAMERA_STATES = frozenset(('READY_OFF','MOVING_OFF','ARRIVED_HOLD_OFF','CAPTURE_STARTING',
    'WAITING_DATA','DATA_RECEIVED','CAPTURE_CLOSING','CLOSING_AFTER_FAILURE',
    'SUCCEEDED_OFF','FAILED_OFF','STOP_UNCONFIRMED'))
CAPTURE_STATES = frozenset(('CAPTURE_STARTING','WAITING_DATA','DATA_RECEIVED'))
CLOSING_STATES = frozenset(('CAPTURE_CLOSING','CLOSING_AFTER_FAILURE'))
TERMINAL_STATES = frozenset(('SUCCEEDED_OFF','FAILED_OFF','STOP_UNCONFIRMED'))


def validate_wait_policy(wait_policy=None,normal_watchdog_s=None):
    """An explicit selection is required for W5; absence retains the legacy W1."""
    if wait_policy is None:
        if normal_watchdog_s is not None and (type(normal_watchdog_s) not in (int,float)
                or not math.isfinite(normal_watchdog_s) or normal_watchdog_s!=1.):
            raise ValueError('Unselected wait policy requires the legacy one-second watchdog')
        return dict(wait_policy=None,normal_watchdog_s=1.)
    if type(wait_policy) is not str or wait_policy not in (FIXED_WAIT_POLICY,W8_POLICY):
        raise ValueError('Unknown explicit normal wait policy')
    if (type(normal_watchdog_s) not in (int,float) or not math.isfinite(normal_watchdog_s)
            or normal_watchdog_s!=(8. if wait_policy==W8_POLICY else 5.)):
        raise ValueError('Fixed wait policy requires its exact explicit numeric duration')
    return dict(wait_policy=wait_policy,normal_watchdog_s=float(normal_watchdog_s))


def failed_closeout_manifest(*,wait_policy=None,normal_watchdog_s=None,profile=PROFILE):
    if profile not in PROFILES: raise ValueError("Unknown closeout profile")
    selected=validate_wait_policy(wait_policy,normal_watchdog_s)
    value=dict(schema='cr12_failed_closeout_contract_manifest_v1',closeout_contract=CONTRACT,
        profile=profile,clock_domain=CLOCK_DOMAIN,normal_watchdog_s=selected['normal_watchdog_s'],closing_seconds=60.,
        closing_reserve_s=5.,owned_reserve_s=10.,cumulative_reserve_s=10.,
        camera_capture_states=sorted(CAPTURE_STATES),camera_closing_states=sorted(CLOSING_STATES),
        camera_terminal_states=sorted(TERMINAL_STATES),capture_seconds=60.,off_seconds=30.,
        completion_tail_seconds=10.,failure_irrevocable=True,
        seal='existing_atomic_probe_seal_after_nonblocking_idle_control',
        cleanup='original_main_after_timeline_stop_and_STOPPED_context',
        synchronous_calls_interruptible=False)
    if selected['wait_policy'] is not None:value['wait_policy']=selected['wait_policy']
    return value


def finite(value,name):
    if type(value) not in (int,float) or not math.isfinite(value):
        raise ValueError('Finite administrative/source value required: '+name)
    return float(value)


SOFT_PLAN = 'RESOURCE_ESTIMATES_ONLY'

def poll_stop_origin(trace, offset):
    if not trace.exists():
        return offset,None
    import json
    earliest=None
    with trace.open('rb') as stream:
        stream.seek(offset)
        for line in stream:
            if not line.endswith(b'\n'):
                break
            offset+=len(line)
            if b'stop_intent' in line:
                row=json.loads(line)
                retained = row.get('retain_app') is True and row.get('failure_at_source_s') is None
                if row.get('phase')=='stop_intent' and not retained and row.get('closing_origin_s') is not None:
                    origin=finite(row['closing_origin_s'],'closing origin')
                    earliest=origin if earliest is None else min(origin,earliest)
    return offset,earliest


def apply_resource_plan(budget, limits):
    if limits.get('soft_resource_wall'):
        budget.update(deadline_kind=SOFT_PLAN, owned_hard_deadline_s=None, cumulative_hard_deadline_s=None)
    return budget


def validate_administrative_budget(value):
    if not isinstance(value,dict):raise ValueError('Original administrative budget object required')
    result=copy.deepcopy(value)
    soft_plan = result.get('deadline_kind') == SOFT_PLAN
    for key,expected in (('schema',ADMIN_SCHEMA),('closeout_contract',CONTRACT),('candidate',result.get('candidate') if result.get('candidate') in PROFILES else PROFILE),
            ('deadline_kind',SOFT_PLAN if soft_plan else 'RAW_HARD_NOT_RESERVE_SUBTRACTED'),
            ('clock_domain',CLOCK_DOMAIN),('source','owned_supervisor_before_resume')):
        if result.get(key)!=expected:raise ValueError('Administrative budget identity differs: '+key)
    for key,expected in (('closing_seconds',60.),('closing_reserve_s',5.),
            ('owned_reserve_s',10.),('cumulative_reserve_s',10.)):
        if finite(result.get(key),key)!=expected:raise ValueError('Original administrative reserve differs: '+key)
    for key in ('supervisor_started_s','issued_at_s',
            'owned_limit_s','cumulative_limit_s','prior_cumulative_s'):
        result[key]=finite(result.get(key),key)
    if (result['issued_at_s']<result['supervisor_started_s'] or result['owned_limit_s']<=0
            or result['prior_cumulative_s']<0 or result['cumulative_limit_s']<=0 or (not soft_plan and result['cumulative_limit_s']<=result['prior_cumulative_s'])):
        raise ValueError('Administrative budget chronology or remaining allocation differs')
    for key,expected in (
        ('owned_hard_deadline_s',result['supervisor_started_s']+result['owned_limit_s']),
        ('cumulative_hard_deadline_s',result['supervisor_started_s']+result['cumulative_limit_s']-result['prior_cumulative_s'])):
        if soft_plan:
            if key not in result or result[key] is not None or result.get('play_hard_deadline_s') is not None:
                raise ValueError('Resource estimate has an unexpected hard deadline')
            continue
        if abs(finite(result.get(key),key)-expected)>1e-6:raise ValueError('Administrative hard deadline mapping differs: '+key)
    for key in ('earlier_closing_started_s','play_hard_deadline_s'):
        result.setdefault(key,None)
        if result[key] is not None:result[key]=finite(result[key],key)
    if not isinstance(result.get('run_group'),str) or not result['run_group'] or result.get('attempt_index')!=1:
        raise ValueError('Owned attempt identity is required')
    return result


def failure_deadlines(budget,failure_at_s,*,previous=None,still_playing=True):
    """Deduct the original reserves once from raw hard deadlines, never renew."""
    failure_at_s=finite(failure_at_s,'failure_at_s')
    origin=min(failure_at_s,budget['earlier_closing_started_s']) if budget['earlier_closing_started_s'] is not None else failure_at_s
    hard=dict(closing=origin+budget['closing_seconds'],owned=budget['owned_hard_deadline_s'],
        cumulative=budget['cumulative_hard_deadline_s'])
    reserves=dict(closing=budget['closing_reserve_s'],owned=budget['owned_reserve_s'],cumulative=budget['cumulative_reserve_s'])
    for key in ('owned','cumulative'):
        if hard[key] is None:
            del hard[key],reserves[key]
    soft={key:hard[key]-reserves[key] for key in hard}
    if still_playing and budget['play_hard_deadline_s'] is not None:
        hard['PLAY']=budget['play_hard_deadline_s'];reserves['PLAY']=0.;soft['PLAY']=hard['PLAY']
    if previous is not None:
        origin=min(origin,previous['closing_origin_s'])
        # An applicable PLAY term selected at failure remains part of that
        # fixed allocation after STOPPED; removing it must not renew time.
        for key,value in previous['hard_deadlines_s'].items():
            hard[key]=min(hard.get(key,value),value)
            reserves[key]=previous['reserves_s'][key]
        soft={key:hard[key]-reserves[key] for key in hard}
    deadline=min(soft.values())
    return dict(schema='cr12_failed_closeout_deadlines_v1',closeout_contract=CONTRACT,
        failure_at_s=failure_at_s,closing_origin_s=origin,hard_deadlines_s=hard,reserves_s=reserves,
        soft_terms_s=soft,soft_deadline_s=deadline,selected=[key for key,value in soft.items() if value==deadline],
        source=budget['source'],clock_domain=budget['clock_domain'],continuation_allowed=False)


def active_owner_wait_budget(runtime):
    """Pure copied scope selection; history is retained and explicitly excluded."""
    selected=validate_wait_policy(getattr(runtime,'wait_policy',None),getattr(runtime,'normal_watchdog_s',None))
    watchdog=selected['normal_watchdog_s']
    now=finite(runtime._now(),'budget sampled_at_s');terms=[];excluded=[]
    def add(scope,started,limit,**identity):
        started=finite(started,scope+' started');limit=finite(limit,scope+' limit')
        if started>now:raise ValueError('Active scope start is in the future: '+scope)
        terms.append(dict(scope=scope,started_at_s=started,deadline_s=started+limit,
            remaining_s=max(0.,started+limit-now),applicable_reason='CURRENT_ACTIVE_OPERATION',**identity))
    terms.append(dict(scope='NORMAL_ENGINEERING_WATCHDOG',started_at_s=now,deadline_s=now+watchdog,
        remaining_s=watchdog,applicable_reason='ORIGINAL_ONE_SECOND_ADMINISTRATIVE_CAP'
        if selected['wait_policy'] is None else ('EXPLICIT_FIXED_EIGHT_SECOND_ADMINISTRATIVE_CAP'
        if selected['wait_policy']==W8_POLICY else 'EXPLICIT_FIXED_FIVE_SECOND_ADMINISTRATIVE_CAP')))
    started=getattr(runtime,'original_play_started_at',None)
    resource_plan = getattr(getattr(runtime,'profile',None),'LIMITS',{}).get('soft_resource_wall',False)
    if started is not None and not resource_plan:add('PLAY',started,runtime.profile.LIMITS['playing_s'])
    if not runtime.camera_initialized:
        if runtime.camera_initial_started is not None:
            add('CAMERA_INITIALIZATION',runtime.camera_initial_started,60.)
        elif getattr(runtime,'camera_init_returns',0)>0:
            raise ValueError('Active Camera initialization lacks its original start')
        else:excluded.append(dict(scope='CAMERA_INITIALIZATION',reason='OPERATION_NOT_STARTED'))
    for slot in runtime.slots:
        binding=slot.binding
        ids=None if binding is None else {key:getattr(binding,key) for key in
            ('robot_id','task_id','claim_token','goal_id','attempt_id','capture_id','episode_generation')}
        if binding is not None:
            if slot.requests_started<1:raise ValueError('Active request ordinal missing')
            if not resource_plan:add('ACTIVE_TASK',slot.request_started,runtime.profile.TASK_EXECUTION_SECONDS[slot.requests_started-1],
                robot_id=slot.robot,request_ordinal=slot.requests_started,binding=ids)
        tail=getattr(slot,'completion_tail_started',None)
        if tail is not None:
            if binding is None:raise ValueError('Active completion tail has no current binding')
            add('COMPLETION_TAIL',tail,getattr(slot,'completion_tail_limit_s',10.),robot_id=slot.robot,binding=ids)
        snapshot=None if runtime.camera_team is None else runtime.camera_team.wait_scope_snapshot(slot.robot)
        if snapshot is None:continue
        state=snapshot['state']
        if state not in CAMERA_STATES:raise ValueError('Unknown Camera request state: '+str(state))
        team_ids=snapshot['binding'];request_ids=snapshot['request_ids']
        if any(team_ids.get(key)!=value for key,value in request_ids.items()):
            raise ValueError('Camera FSM and owned request identity differ')
        if team_ids.get('robot_id')!=slot.robot or team_ids.get('request_ordinal')!=slot.requests_started-1:
            raise ValueError('Camera scope robot/request generation differs')
        if ids is not None and any(team_ids.get(key)!=value for key,value in ids.items()):
            raise ValueError('Camera scope does not match current execution binding')
        identity=dict(robot_id=slot.robot,request_ordinal=slot.requests_started,binding=team_ids,
            state=state,evidence_revision=snapshot['evidence_revision'],retired=snapshot['retired'],
            bound_generation=snapshot['bound_generation'],active_generation=snapshot['active_generation'],
            historical_backend_retired=snapshot['historical_backend_retired'])
        capture=snapshot['capture_boundary'];close=snapshot['close_boundary']
        if snapshot['retired'] and state not in TERMINAL_STATES:
            raise ValueError('Retired Camera request retains an active FSM stage')
        if state in CLOSING_STATES:
            if binding is None or snapshot['retired'] or not isinstance(close,dict):
                raise ValueError('Active Camera closing lacks current identity/start')
            add('ACTIVE_OFF',close.get('wall_time'),30.,**identity)
        elif state in CAPTURE_STATES:
            if binding is None or snapshot['retired'] or not isinstance(capture,dict) or close is not None:
                raise ValueError('Active Camera capture lacks current identity/start')
            add('ACTIVE_CAPTURE',capture.get('wall_time'),60.,**identity)
        else:
            if state not in TERMINAL_STATES and (capture is not None or close is not None):
                raise ValueError('Inactive Camera stage has inconsistent operation boundaries')
            excluded.append(dict(scope='CAMERA_CAPTURE_OFF',reason='TERMINAL_OR_RETIRED_CAMERA_STAGE'
                if state in TERMINAL_STATES else 'NO_ACTIVE_CAPTURE_OR_OFF',
                capture_boundary=capture,close_boundary=close,**identity))
    timeout=min(term['remaining_s'] for term in terms)
    return dict(schema='cr12_active_wait_budget_v1',closeout_contract=CONTRACT,sampled_at_s=now,
        timeout_s=timeout,terms=terms,excluded=excluded,
        **({} if selected['wait_policy'] is None else selected),
        selected=[dict(scope=term['scope'],robot_id=term.get('robot_id'),deadline_s=term['deadline_s'])
                  for term in terms if term['remaining_s']==timeout])

"""Explicit fixed parking observation disposition, with no native/control ports."""
from __future__ import annotations
import copy

PROFILE = 'cr12_task_station_parking_observation_v1'
VERSION = 'cr12_parking_observation_consumer_v1'
PASS = 'LIMITED_TASK_STATION_PARKING_OBSERVATION_COMPLETE'
SPEED_GATES = frozenset(('root_parking_linear_mps', 'root_parking_angular_rps',
                       'carrier_parking_linear_mps', 'carrier_parking_angular_rps'))
H = 0.008333333767950535
START, END, COUNT = 903, 1023, 121


def manifest():
    return dict(schema=VERSION, profile=PROFILE, parking_rows=[START,END], samples=COUNT,
        no_submission_rows=[904,END], no_submission_intervals=120, span_s=120*H,
        speed_predicates=sorted(SPEED_GATES), linear_norm_limit_mps=1e-4,
        angular_norm_limit_rps=1e-4, frame='world', reference_point='each object link origin',
        speed_failure_disposition='latch original fixed PARK nonqualification; continue bounded observation',
        other_failure_disposition='unchanged necessary hard checks stop; no partial promotion',
        continuity='previous complete observation, not previous qualified parking sample',
        completion='fixed observation and original PARK qualification are independent',
        analysis='same-boundary complete observation snapshot; no PARK prerequisite or control authority',
        sliding_window=False, early_success_exit=False, actual_arm_enable=False, camera_requests=0)


def initial_state():
    return dict(schema=VERSION, status='NOT_STARTED', observation_status='NOT_RUN',
        observed_count=0, attempted_count=0, qualified_count=0, count=0,
        observed_complete=False, all_samples_pass=True, passed=False,
        first_clock=None, last_clock=None, last_observed_clock=None,
        first_speed_failure=None, first_hard_failure=None, first_failure=None,
        consecutive_qualified_count=0, current_qualified_start=None,
        longest_qualified_count=0, longest_qualified_start=None, longest_qualified_end=None,
        speed_qualified_counts={key:0 for key in sorted(SPEED_GATES)})


def advance(state, result):
    """Apply independently recomputed metrics; never mask non-speed failures."""
    if state.get('schema') != VERSION or result.get('policy_version') != VERSION:
        raise ValueError('Parking observation policy/state mismatch')
    if state['first_hard_failure'] is not None or state['observed_complete']:
        raise ValueError('Parking observation already ended')
    row=result['row']; clock=result['clock']
    if row != START+state['observed_count'] or not START <= row <= END:
        raise ValueError('Parking observation row gap, duplicate or reorder')
    if state['last_observed_clock'] is not None:
        before=state['last_observed_clock']
        if clock[0]!=before[0]+1 or abs(clock[1]-before[1]-H)>1e-12:
            raise ValueError('Parking observation clocks are not consecutive')
    failures=result['failures']; speed=result['speed_failures']
    if any(v['gate'] not in SPEED_GATES for v in speed) or any(v['gate'] in SPEED_GATES for v in failures):
        raise ValueError('Parking failure disposition is not the exact four-speed split')
    if (result['passed'] is not (not failures) or
            result['sample_qualified'] is not (not failures and not speed)):
        raise ValueError('Parking result flags do not match their numeric failure sets')
    value=copy.deepcopy(state);value['attempted_count']+=1
    if value['first_clock'] is None:value['first_clock']=list(clock)
    if speed:
        failure=dict(row=row,clock=list(clock),failures=copy.deepcopy(speed))
        value['first_speed_failure']=value['first_speed_failure'] or failure
        value['first_failure']=value['first_failure'] or failure
        value['all_samples_pass']=False
    if failures:
        failure=dict(row=row,clock=list(clock),failures=copy.deepcopy(failures))
        value['first_hard_failure']=failure
        value['first_failure']=value['first_failure'] or failure
        value['all_samples_pass']=False
        value['status']='NOT_ESTABLISHED'
        value['observation_status']='PREFIX_ONLY' if value['observed_count'] else 'NOT_RUN'
        return value
    value['observed_count']+=1
    value['last_clock']=value['last_observed_clock']=list(clock)
    for gate in SPEED_GATES:
        metric=result['metrics'][gate]
        value['speed_qualified_counts'][gate]+=int(metric['value']<=metric['limit'])
    if result['sample_qualified']:
        value['qualified_count']+=1;value['count']=value['qualified_count']
        if value['consecutive_qualified_count']==0:value['current_qualified_start']=row
        value['consecutive_qualified_count']+=1
        if value['consecutive_qualified_count']>value['longest_qualified_count']:
            value['longest_qualified_count']=value['consecutive_qualified_count']
            value['longest_qualified_start']=value['current_qualified_start']
            value['longest_qualified_end']=row
    else:
        value['consecutive_qualified_count']=0;value['current_qualified_start']=None
    value['observed_complete']=value['observed_count']==COUNT
    value['passed']=value['observed_complete'] and value['all_samples_pass']
    value['status']='PASS' if value['passed'] else 'NOT_ESTABLISHED' if not value['all_samples_pass'] else 'PREFIX_ONLY'
    value['observation_status']='PARKING_OBSERVATION_COMPLETE' if value['observed_complete'] else 'PREFIX_ONLY'
    return value

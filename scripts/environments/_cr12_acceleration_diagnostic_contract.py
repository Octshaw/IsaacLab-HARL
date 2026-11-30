"""Pure root-acceleration disposition for one explicitly admitted profile.

The original writer's norm(delta)/h is the canonical predicate.  The legacy
pair's norm(delta/h) remains visible in its metrics; a one-ULP difference is
neither rounded away nor used to manufacture a second physical event.
Native provenance and durable acquisition remain the caller/reviewer's work.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import numpy as np

STOP_ON_MODEL_BUDGET = 'STOP_ON_MODEL_BUDGET'
RECORD_MODEL_BUDGET_EVENT = 'RECORD_MODEL_BUDGET_EVENT'
VERSION = 'cr12_acceleration_model_diagnostic_v1'
EVENT_SCHEMA = 'cr12_root_model_budget_event_v1'
SUMMARY_SCHEMA = 'cr12_root_model_budget_summary_v1'
PROFILE = 'cr12_task_station_planar_acceleration_diagnostic_v1'
ARM_PROFILE = 'cr12_task_station_arm_positioning_v1'
HOLD_PROFILE = 'cr12_task_station_hold_camera_v1'
LIFECYCLE_PROFILE = 'cr12_task_station_lifecycle_m1n1_v1'
TWO_TASK_PROFILE = 'cr12_task_station_lifecycle_m1n2_v1'
MULTI_ROBOT_PROFILE = 'cr12_task_station_lifecycle_m2n4_baseline_v1'
SHARED_PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_v1'
SHARED_SPEED_MARGIN_PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2'
from _cr12_demo_spec import PROFILE as DEMO_PROFILE
SHARED_PROFILES = (SHARED_PROFILE, SHARED_SPEED_MARGIN_PROFILE, DEMO_PROFILE)
MULTI_ROBOT_PHASES = frozenset(('P0_CONSUMPTION','MOVE','ENDPOINT_REPEAT','ENDPOINT_REPEAT_PARK','PARK',
    'ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD','TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE','CANCEL_HOLD'))
TWO_TASK_PHASES = frozenset(('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD','TRANSPORT_JOINT_HOLD'))
LIFECYCLE_PHASES = frozenset(('ARM_POSITIONING','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD'))
HOLD_PHASES = frozenset(('ARM_POSITIONING', 'HOLD_CAPTURE', 'HOLD_OFF', 'FINAL_FEEDBACK'))
HOLD_PHASE_FIELDS = ('execution_phase', 'positioned_at', 'hold_off_started_at', 'final_feedback_command_id')
PROFILES = frozenset((PROFILE, 'cr12_task_station_parking_observation_v1',
    'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE, MULTI_ROBOT_PROFILE, *SHARED_PROFILES))
H = 0.008333333767950535
TIME_TOLERANCE_S = 1e-12
REFERENCE_POINT = 'world link origin'
ACCELERATION_GATES = ('base_linear_acceleration_mps2', 'base_angular_acceleration_rps2')
_ORIGINAL = dict(base_linear_acceleration_mps2=.1, base_angular_acceleration_rps2=.3,
    native_linear_acceleration_allowance_mps2=.0012, native_angular_acceleration_allowance_rps2=.0012)


def plain(value):
    if isinstance(value, np.ndarray): return value.tolist()
    if isinstance(value, np.generic): return value.item()
    if isinstance(value, dict): return {str(k): plain(v) for k,v in value.items()}
    if isinstance(value, (tuple,list)): return [plain(v) for v in value]
    return value


def _encoded(value):
    return json.dumps(plain(value),sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def _require(value, message):
    if not value: raise ValueError(message)


def comparison_limits(thresholds=None):
    thresholds = _ORIGINAL if thresholds is None else thresholds
    _require(all(thresholds.get(key) == value for key,value in _ORIGINAL.items()),
             'Acceleration policy cannot change the original threshold expressions')
    return {
        ACCELERATION_GATES[0]: thresholds['base_linear_acceleration_mps2']+thresholds['native_linear_acceleration_allowance_mps2'],
        ACCELERATION_GATES[1]: thresholds['base_angular_acceleration_rps2']+thresholds['native_angular_acceleration_allowance_rps2']}


def phase_for_row(row, profile=PROFILE, *, phase_context=None):
    _require(profile in PROFILES, 'Unknown diagnostic profile')
    if profile in (MULTI_ROBOT_PROFILE,*SHARED_PROFILES):
        robots=range(2)
        if profile in SHARED_PROFILES:
            from _cr12_shared_task_scenario import execution_contract_for_profile
            maximum=execution_contract_for_profile(profile)['business_interval_limit']
        else:maximum=5676
        if isinstance(phase_context,dict) and phase_context.get('actual_scene') is not None:
            from _cr12_shared_task_scenario import scenario_from_identity
            scenario=scenario_from_identity(phase_context['actual_scene'])
            _require(scenario.profile==profile, 'Diagnostic actual scene/profile mismatch')
            robots=range(scenario.robot_count)
            maximum=scenario.execution_contract()['business_interval_limit']
        _require(type(row) is int and 1<=row<=maximum and isinstance(phase_context,dict),
            'M2 diagnostic requires its actual global business row and slot context')
        phase=phase_context.get('execution_phase')
        _require(phase in MULTI_ROBOT_PHASES and type(phase_context.get('robot_id')) is int
            and phase_context['robot_id'] in robots,
            'M2 diagnostic robot/phase missing')
        return phase
    maximum = 5544 if profile == TWO_TASK_PROFILE else 2832 if profile == LIFECYCLE_PROFILE else 2824 if profile == HOLD_PROFILE else (1983 if profile == ARM_PROFILE else 1023)
    _require(type(row) is int and 1 <= row <= maximum,
             'Diagnostic row must be within 1..'+str(maximum))
    if profile == TWO_TASK_PROFILE and row > 1023:
        _require(isinstance(phase_context,dict), 'Two-task phase requires its current segment context')
        phase=phase_context.get('execution_phase'); n=row-1023
        start=phase_context.get('segment_start_command_id'); task=phase_context.get('task_index')
        _require(phase in TWO_TASK_PHASES and type(start) is int and 0<=start<n
            and type(task) is int and task in (0,1), 'Two-task global/local segment mapping invalid')
        local=n-start
        if phase=='TRANSPORT_JOINT_HOLD':
            _require(task==1 and phase_context.get('segment_kind')=='TRANSPORT' and 1<=local<=903,
                'Second transport is exactly within its 903-command domain')
            return phase
        _require(phase_context.get('segment_kind')=='ARM', 'Active phase requires its arm segment')
        positioned=phase_context.get('positioned_at'); off=phase_context.get('hold_off_started_at')
        _require(phase_context.get('final_feedback_command_id') is None, 'Two-task tails fuse final feedback')
        if phase=='ARM_POSITIONING':
            _require(local<=960 and positioned is None and off is None, 'Task-local positioning exceeds 960')
        else:
            _require(type(positioned) is int and 1<=positioned-start<=960 and n>positioned,
                'Current hold must follow this task positioning result')
            if phase=='HOLD_CAPTURE':
                _require(n<=positioned+600 and off is None, 'Current capture hold exceeds 600')
            else:
                _require(type(off) is int and positioned<=off<=positioned+600, 'Current OFF origin invalid')
                if phase=='HOLD_OFF':
                    _require(off<n<=off+240, 'Current OFF hold exceeds 240')
                else:
                    begin=phase_context.get('completion_hold_started_at'); end=phase_context.get('completion_feedback_command_id')
                    _require(type(begin) is int and type(end) is int and off<=begin<=off+240
                        and begin<n<=end<=4521 and 1<=end-begin<=12,
                        'Current completion tail exceeds fixed D12 endpoint')
        return phase
    if profile in (HOLD_PROFILE,LIFECYCLE_PROFILE) and row > 1023:
        _require(isinstance(phase_context, dict), 'Hold diagnostic requires its current phase context')
        phase = phase_context.get('execution_phase')
        positioned = phase_context.get('positioned_at')
        off = phase_context.get('hold_off_started_at')
        final = phase_context.get('final_feedback_command_id')
        n = row - 1023
        _require(phase in (LIFECYCLE_PHASES if profile == LIFECYCLE_PROFILE else HOLD_PHASES), 'Unknown hold execution phase')
        if phase == 'ARM_POSITIONING':
            _require(n <= 960 and positioned is None and off is None and final is None,
                     'Positioning phase cannot consume a later hold context')
        else:
            _require(type(positioned) is int and 1 <= positioned <= 960 and n > positioned,
                     'Hold phase must follow this dynamic positioning boundary')
            if phase == 'HOLD_CAPTURE':
                _require(n <= positioned + 600 and off is None and final is None,
                         'Capture hold exceeds its independent 600-interval domain')
            else:
                _require(type(off) is int and positioned <= off <= positioned + 600,
                         'OFF hold start must belong to the bounded capture domain')
                if phase == 'HOLD_OFF':
                    _require(off < n <= off + 240 and final is None,
                             'OFF hold exceeds its independent 240-interval domain')
                elif phase == 'COMPLETION_BLOCK_HOLD':
                    start=phase_context.get('completion_hold_started_at')
                    end=phase_context.get('completion_feedback_command_id')
                    _require(profile == LIFECYCLE_PROFILE and type(start) is int and type(end) is int
                        and off <= start <= min(off+240,1800) and start < n <= end
                        and 1 <= end-start <= 12 and end <= 1809 and final is None,
                        'Completion hold must consume the fixed earliest whole block including final feedback')
                else:
                    _require(type(final) is int and n == final and off < n <= off + 241
                             and n <= positioned + 841,
                             'Final feedback must be exactly the one pending bounded command')
        return phase
    if row > 1023: return 'ARM_POSITIONING'
    if row == 1: return 'P0_CONSUMPTION'
    if row <= 901: return 'MOVE'
    if row == 902: return 'ENDPOINT_REPEAT'
    if row == 903: return 'ENDPOINT_REPEAT_PARK'
    return 'PARK'


def policy_manifest(profile=PROFILE):
    _require(profile in PROFILES, 'Unknown diagnostic profile')
    if profile in SHARED_PROFILES:
        from _cr12_shared_task_scenario import execution_contract_for_profile
        maximum=execution_contract_for_profile(profile)['business_interval_limit']
    else:maximum=5676 if profile==MULTI_ROBOT_PROFILE else 5544 if profile == TWO_TASK_PROFILE else 2832 if profile == LIFECYCLE_PROFILE else 2824 if profile == HOLD_PROFILE else (1983 if profile == ARM_PROFILE else 1023)
    return dict(policy_version=VERSION, profile=profile, event_schema=EVENT_SCHEMA,
        default_policy=STOP_ON_MODEL_BUDGET, admitted_policy=RECORD_MODEL_BUDGET_EVENT,
        affected_object='root', reference_point=REFERENCE_POINT, frame='world',
        affected_metrics=list(ACCELERATION_GATES), comparison_limits=comparison_limits(),
        comparison_expressions=['.1 + .0012', '.3 + .0012'], h_s=H,
        affected_rows=[1,maximum],
        canonical_arithmetic='norm(native_after - native_before) / h; original writer operation order',
        legacy_pair_arithmetic='norm((native_after - native_before) / h), retained without epsilon',
        diagnostic_pair_disposition='canonical writer predicate; legacy pair value remains reported even at a one-ULP boundary',
        fresh_admission=STOP_ON_MODEL_BUDGET, command_compiler='UNCHANGED', other_hard_gates='UNCHANGED',
        fd_role='fixed independent engineering consistency gate; no continuous-time acceleration guarantee',
        deviation_disposition='record and latch; not an execution failure or arm authorization',
        cleanup_and_drain='OUTSIDE_DIAGNOSTIC_SCOPE')


def _clock(value):
    _require(isinstance(value,(tuple,list)) and len(value)==2 and type(value[0]) is int
        and value[0]>=0 and not isinstance(value[1],bool) and math.isfinite(float(value[1]))
        and float(value[1])>=0, 'Invalid native completed clock')
    return [value[0],float(value[1])]


def _twist(sample):
    value=np.array(sample['root_link_velocity_w'],dtype=np.float64,copy=True)
    _require(value.shape==(6,) and np.isfinite(value).all(), 'Root native twist must be finite shape (6,)')
    return value


def validate_scope(previous, sample, *, policy, scope, h):
    _require(policy in (STOP_ON_MODEL_BUDGET,RECORD_MODEL_BUDGET_EVENT), 'Unknown acceleration policy')
    _require(not isinstance(h,bool) and h==H, 'Acceleration h differs from original native interval')
    before,after=_clock(previous['clock']),_clock(sample['clock'])
    _require(after[0]==before[0]+1 and abs(after[1]-before[1]-h)<=TIME_TOLERANCE_S,
             'Acceleration requires consecutive native boundaries')
    _require(plain(previous['identity'])==plain(sample['identity'])
        and plain(previous['carrier']['identity'])==plain(sample['carrier']['identity']),
        'Acceleration source identity changed')
    if policy==STOP_ON_MODEL_BUDGET:
        _require(scope is None, 'Legacy/fresh STOP scope must not claim post-admission diagnostic authority')
        return before,after
    _require(isinstance(scope,dict), 'Post-admission acceleration scope is required')
    _require(scope.get('policy_version')==VERSION and scope.get('profile') in PROFILES,
             'Acceleration policy version/profile mismatch')
    _require(scope.get('reference_point',REFERENCE_POINT)==REFERENCE_POINT
        and scope.get('frame','world')=='world', 'Acceleration reference point/frame mismatch')
    _require(isinstance(scope.get('attempt_id'),str) and bool(scope['attempt_id']), 'Attempt identity missing')
    row=scope.get('row');phase=phase_for_row(row, scope['profile'], phase_context=scope)
    _require(scope.get('phase')==phase, 'Acceleration row/phase mismatch')
    baseline=_clock(scope['baseline_clock'])
    _require(2<=baseline[0]<=4 and after[0]==baseline[0]+row
        and abs(after[1]-baseline[1]-row*h)<=TIME_TOLERANCE_S,
        'Acceleration not strictly after this fresh admission boundary')
    for key,actual in (('expected_articulation_identity',sample['identity']),
                       ('expected_carrier_identity',sample['carrier']['identity'])):
        _require(isinstance(scope.get(key),dict) and bool(scope[key]) and plain(scope[key])==plain(actual),
                 'Acceleration expected identity mismatch: '+key)
    for state in (previous,sample):
        _require(state.get('source')=='independent_native_getters', 'Acceleration requires original native sample source')
    admission=scope['admission_ref'];refs=scope['raw_refs']
    _require(isinstance(admission,dict) and admission.get('event')=='task_station_planar_admission'
        and type(admission.get('journal_sequence')) is int and admission['journal_sequence']>0,
        'Durable fresh admission reference missing')
    _require(isinstance(refs,dict) and set(refs)=={'previous','current'}, 'Both original raw sample references required')
    for ref in refs.values():
        _require(isinstance(ref,dict) and ref.get('event')=='mounted_native_sample'
            and type(ref.get('journal_sequence')) is int and ref['journal_sequence']>0,
            'Original mounted native sample reference required')
    _require(refs['previous']['journal_sequence']<refs['current']['journal_sequence']
        and admission['journal_sequence']<refs['current']['journal_sequence'],
        'Diagnostic sample references are not after admission/in original order')
    return before,after


def evaluate_acceleration(previous, sample, *, policy=STOP_ON_MODEL_BUDGET, scope=None,
                          thresholds=None, h=H):
    """Calculate both original root metrics without throwing on budget excess."""
    before,after=validate_scope(previous,sample,policy=policy,scope=scope,h=h)
    old,new=_twist(previous),_twist(sample)
    with np.errstate(over='ignore', invalid='ignore'):delta=new-old
    _require(np.isfinite(delta).all() and np.isfinite(delta/h).all(), 'Nonfinite acceleration difference')
    limits=comparison_limits(thresholds)
    metrics={key:dict(value=float(np.linalg.norm(delta[part])/h),limit=limits[key])
        for key,part in zip(ACCELERATION_GATES,(slice(0,3),slice(3,6)))}
    _require(all(math.isfinite(value['value']) for value in metrics.values()), 'Nonfinite acceleration norm')
    for value in metrics.values(): value['exceeded']=value['value']>value['limit']
    binding=dict(attempt_id=None,profile=None,row=None,phase='FRESH_OR_LEGACY',raw_refs=None,
                 admission_ref=None,baseline_clock=None)
    if scope is not None:
        binding={key:copy.deepcopy(scope[key]) for key in binding}
        if scope.get('actual_scene') is not None:
            binding['actual_scene']=copy.deepcopy(scope['actual_scene'])
        if scope['profile'] in (MULTI_ROBOT_PROFILE,*SHARED_PROFILES):
            binding.update({key:copy.deepcopy(scope.get(key)) for key in ('robot_id','task_id','request_index',
                'execution_phase','segment_kind','segment_start_command_id','segment_start_clock','command_id')})
        if scope['profile'] in (HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE) and scope['row'] > 1023:
            binding.update({key:copy.deepcopy(scope[key]) for key in HOLD_PHASE_FIELDS})
            if scope['profile'] in (LIFECYCLE_PROFILE,TWO_TASK_PROFILE):
                binding.update({key:copy.deepcopy(scope.get(key)) for key in ('completion_hold_started_at','completion_feedback_command_id')})
            if scope['profile']==TWO_TASK_PROFILE:
                binding.update({key:copy.deepcopy(scope[key]) for key in ('task_index','segment_kind','segment_start_command_id')})
    keydata=[binding['attempt_id'],binding['profile'],VERSION,before,after,'root']
    interval_key=hashlib.sha256(_encoded(keydata)).hexdigest()
    result=dict(schema=VERSION,policy_version=VERSION,policy=policy,**binding,before_clock=before,clock=after,
        object='root',reference_point=REFERENCE_POINT,frame='world',h_s=h,
        previous_native_twist_world=old.tolist(),native_twist_world=new.tolist(),
        acceleration_world=(delta/h).tolist(),metrics=metrics,interval_key=interval_key,
        canonical_arithmetic='norm(delta)/h',events=[],hard_failures=[])
    for metric,axis,part,unit in zip(ACCELERATION_GATES,('linear','angular'),
            (slice(0,3),slice(3,6)),('m/s^2','rad/s^2')):
        info=metrics[metric]
        if not info['exceeded']: continue
        if policy==STOP_ON_MODEL_BUDGET:
            result['hard_failures'].append(dict(gate=metric,value=info['value'],limit=info['limit']))
            continue
        event=dict(schema=EVENT_SCHEMA,event='MODEL_BUDGET_EXCEEDED',severity='MODEL_DEVIATION',
            event_id=hashlib.sha256(_encoded([interval_key,metric])).hexdigest(),interval_key=interval_key,
            policy_version=VERSION,policy=policy,**copy.deepcopy(binding),before_clock=before[:],clock=after[:],
            object='root',reference_point=REFERENCE_POINT,frame='world',metric=metric,axis=axis,unit=unit,
            previous_native_vector=old[part].tolist(),native_vector=new[part].tolist(),
            acceleration_vector=(delta[part]/h).tolist(),h_s=h,value=info['value'],limit=info['limit'],
            excess=info['value']-info['limit'],ratio=info['value']/info['limit'],
            canonical_arithmetic='norm(delta)/h')
        result['events'].append(event)
    return result


def _event_summary(event):
    return {key:copy.deepcopy(event[key]) for key in ('event_id','interval_key','metric','axis','unit',
        'row','phase','before_clock','clock','value','limit','excess','ratio','raw_refs')}


class AccelerationAccumulator:
    """Bounded state; duplicate callers may repeat the current interval only.

    Coverage is evaluable native intervals, not qualified source/consumption.
    The durable journal owns complete events. UNKNOWN/gaps break runs and never
    erase earlier deviation; no cleanup/drain observation can pass this scope.
    """
    def __init__(self, attempt_id, profile=PROFILE, policy_version=VERSION):
        _require(isinstance(attempt_id,str) and bool(attempt_id) and profile in PROFILES
            and policy_version==VERSION, 'Accumulator identity/version mismatch')
        self.attempt_id,self.profile,self.policy_version=attempt_id,profile,policy_version
        self._last_key=self._last_digest=None;self._last_clock=None;self._last_row=None
        self._run=0;self._axis_runs={axis:0 for axis in ('linear','angular')};self._broken=False
        self._run_start=None;self._axis_run_starts={axis:None for axis in self._axis_runs}
        self._value=dict(schema=SUMMARY_SCHEMA,attempt_id=attempt_id,profile=profile,policy_version=policy_version,
            acceleration_model_consistency='NO_EVENT_IN_OBSERVED_RANGE',observed_interval_count=0,
            observed_first=None,observed_last=None,event_count=0,interval_count_with_deviation=0,
            first_model_deviation=None,last_model_deviation=None,peak_events={},phase_event_counts={},
            longest_consecutive_deviation_intervals=0,longest_consecutive_deviation_run=None,
            unknown_interval_count=0,coverage_gap_count=0,
            axis_statistics={axis:dict(event_count=0,longest_consecutive_deviation_intervals=0,
                longest_consecutive_deviation_run=None,first_event=None,last_event=None,
                peak_event=None) for axis in ('linear','angular')},
            coverage_semantics='evaluable native intervals; does not certify full source, consumption, PARK or execution',
            actual_arm_enable=('CONTROLLED_BY_ARM_SESSION' if self.profile in (ARM_PROFILE,HOLD_PROFILE,LIFECYCLE_PROFILE,TWO_TASK_PROFILE,*SHARED_PROFILES) else 'BLOCKED'))

    def observe(self, observation):
        _require(observation.get('schema')==VERSION and observation.get('policy_version')==self.policy_version
            and observation.get('profile')==self.profile and observation.get('attempt_id')==self.attempt_id
            and observation.get('policy')==RECORD_MODEL_BUDGET_EVENT
            and not observation.get('hard_failures'), 'Accumulator requires same-policy evaluated diagnostic interval')
        _require(observation.get('phase')==phase_for_row(observation.get('row'), self.profile, phase_context=observation),
                 'Accumulator phase/row mismatch')
        key=observation['interval_key'];fingerprint=hashlib.sha256(_encoded(observation)).hexdigest()
        if key==self._last_key:
            _require(fingerprint==self._last_digest,'Repeated interval changed numeric fact or provenance')
            return []
        clock=_clock(observation['clock']);row=observation['row']
        adjacent=(self._last_clock is not None and clock[0]==self._last_clock[0]+1
            and abs(clock[1]-self._last_clock[1]-H)<=TIME_TOLERANCE_S and row==self._last_row+1)
        if self._last_clock is not None:
            _require(clock[0]>self._last_clock[0] and row>self._last_row, 'Out-of-order diagnostic interval')
            if not adjacent:self._value['coverage_gap_count']+=1
        if self._broken or not adjacent:
            self._run=0;self._axis_runs={axis:0 for axis in self._axis_runs}
            self._run_start=None;self._axis_run_starts={axis:None for axis in self._axis_runs}
        events=observation['events'];axes={event['axis'] for event in events}
        _require(len(axes)==len(events) and axes<={'linear','angular'}, 'Repeated/unknown metric in interval')
        location=dict(before_clock=copy.deepcopy(observation['before_clock']),clock=clock,row=row,
                      phase=observation['phase'],raw_refs=copy.deepcopy(observation['raw_refs']))
        state=self._value;state['observed_interval_count']+=1
        if state['observed_first'] is None:state['observed_first']=copy.deepcopy(location)
        state['observed_last']=location
        if events and not self._run:self._run_start=copy.deepcopy(location)
        if not events:self._run_start=None
        self._run=self._run+1 if events else 0
        if self._run>state['longest_consecutive_deviation_intervals']:
            state['longest_consecutive_deviation_intervals']=self._run
            state['longest_consecutive_deviation_run']=dict(first=copy.deepcopy(self._run_start),
                last=copy.deepcopy(location),interval_count=self._run)
        if events:
            state['acceleration_model_consistency']='DEVIATION';state['interval_count_with_deviation']+=1
        for axis in self._axis_runs:
            if axis in axes and not self._axis_runs[axis]:self._axis_run_starts[axis]=copy.deepcopy(location)
            if axis not in axes:self._axis_run_starts[axis]=None
            self._axis_runs[axis]=self._axis_runs[axis]+1 if axis in axes else 0
            stats=state['axis_statistics'][axis]
            if self._axis_runs[axis]>stats['longest_consecutive_deviation_intervals']:
                stats['longest_consecutive_deviation_intervals']=self._axis_runs[axis]
                stats['longest_consecutive_deviation_run']=dict(first=copy.deepcopy(self._axis_run_starts[axis]),
                    last=copy.deepcopy(location),interval_count=self._axis_runs[axis])
        for event in events:
            _require(event['interval_key']==key and event['metric'] in ACCELERATION_GATES,
                     'Event does not belong to this root interval')
            item=_event_summary(event);axis=event['axis'];stats=state['axis_statistics'][axis]
            state['event_count']+=1;stats['event_count']+=1
            if state['first_model_deviation'] is None:state['first_model_deviation']=copy.deepcopy(item)
            state['last_model_deviation']=copy.deepcopy(item)
            if stats['first_event'] is None:stats['first_event']=copy.deepcopy(item)
            stats['last_event']=copy.deepcopy(item)
            if stats['peak_event'] is None or item['value']>stats['peak_event']['value']:
                stats['peak_event']=copy.deepcopy(item);state['peak_events'][axis]=copy.deepcopy(item)
            state['phase_event_counts'][event['phase']]=state['phase_event_counts'].get(event['phase'],0)+1
        self._last_key,self._last_digest,self._last_clock,self._last_row=key,fingerprint,clock,row
        self._broken=False
        return copy.deepcopy(events)

    def mark_unknown(self, clock=None, row=None, reason='required acceleration evidence unavailable'):
        self._value['unknown_interval_count']+=1
        self._value['last_unknown']=dict(clock=plain(clock),row=row,reason=str(reason))
        self._broken=True;self._run=0;self._axis_runs={axis:0 for axis in self._axis_runs}
        self._run_start=None;self._axis_run_starts={axis:None for axis in self._axis_runs}

    def summary(self):
        return copy.deepcopy(self._value)

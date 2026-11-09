"""Offline, preregistered transport comparisons. No simulator or state setters.

Numbers below classify cross-run observations; they never replace a safety guard.
Missing historical measurements stay missing, including when source defaults are
known. All differences retain the original tick and absolute coordinate origin.
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import _cr12_mobile_base_profile as mobile

SCHEMA = 'cr12_transport_hold_analysis_v1'
INTERVENTIONS = ('H0_MOVING_ROOT', 'C0_NO_ROOT_SETTER', 'C1_FIXED_B0_SETTER')
JOINT_ATOL = 2e-6
POSE_ATOL = 1e-5
TWIST_ATOL = 1e-5
CLOCK_ATOL = 1e-7
INITIAL_FIELDS = ('clock', 'q', 'dq', 'q_cmd', 'dq_cmd', 'root_pose_wxyz',
                  'root_link_velocity_w', 'root_com_velocity_w',
                  'integrator_generation', 'integrator_previous', 'trust_anchor_q')
VECTOR_FIELDS = ('q', 'dq', 'q_cmd', 'dq_cmd')


class AnalysisError(ValueError):
    pass


def comparison_contract():
    return dict(schema=SCHEMA, version=1, rtol=0., joint_and_command_atol=JOINT_ATOL,
        root_position_atol_m=POSE_ATOL, root_rotation_atol_rad=POSE_ATOL,
        native_twist_component_atol=TWIST_ATOL, native_clock_atol_s=CLOCK_ATOL,
        discrete_identity_comparison='exact', initial_required_fields=list(INITIAL_FIELDS),
        joint_basis='Two 1e-6 initial q/dq readback checks: _cr12_runtime_support.initialize_fixed_cr12_state; applied conservatively as a preregistered numeric-close label to all six joint/command components, not a statistical equivalence claim.',
        pose_basis='Two existing 5e-6 endpoint readback budgets; equals existing 1e-5 initial root check.',
        twist_basis='Two existing 5e-6 native velocity endpoint budgets; not the larger FD guard.',
        clock_basis='Existing _cr12_mobile_native.RootMotionWriter one-step clock check, 1e-7.',
        alignment='identical business tick and native clock; no shift, interpolation, re-zeroing or fitted tolerance',
        post_root_differences_are_intervention_outcomes=True,
        missing_fields='UNKNOWN; no defaults or reverse inference from later ticks',
        full_initial_comparability_requires_all_fields=True,
        unique_root_cause_claim_allowed=False, runtime_thresholds_changed=False,
        dt=mobile.DT, transport_q_rad=list(mobile.TRANSPORT_Q),
        transport_guard_rad=mobile.TRANSPORT_Q_ERROR_RAD,
        transport_guard_numerical_epsilon=mobile.NUMERICAL_EPSILON,
        diagnostic_profile='cr12_transport_hold_baseline_v1',
        interventions=list(INTERVENTIONS), maximum_diagnostic_ticks=120)


def validate_comparison_contract(value):
    """Exact preregistration bytes in JSON value form, including bool/int types."""
    def compare(actual, expected, path):
        if type(actual) is not type(expected):
            raise AnalysisError(path+': incorrect type')
        if isinstance(expected, dict):
            if actual.keys() != expected.keys():
                raise AnalysisError(path+': keys differ')
            for key in expected:
                compare(actual[key], expected[key], path+'.'+key)
        elif isinstance(expected, list):
            if len(actual) != len(expected):
                raise AnalysisError(path+': length differs')
            for i, item in enumerate(expected):
                compare(actual[i], item, path+f'[{i}]')
        elif actual != expected:
            raise AnalysisError(path+': frozen value differs')
    compare(value, comparison_contract(), 'comparison_contract')


def _number(value, name):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise AnalysisError(f'{name}: finite numeric value required')
    return float(value)


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise AnalysisError(f'{name}: integer >= {minimum} required')
    return value


def _vector(value, length, name):
    if not isinstance(value, (list, tuple)) or len(value) != length:
        raise AnalysisError(f'{name}: {length} components required')
    return [_number(v, f'{name}[{i}]') for i, v in enumerate(value)]


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise AnalysisError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def _bad_constant(value):
    raise AnalysisError(f'nonfinite JSON constant: {value}')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),
                      object_pairs_hook=_pairs, parse_constant=_bad_constant)


def read_jsonl(path):
    return [json.loads(line, object_pairs_hook=_pairs, parse_constant=_bad_constant)
            for line in Path(path).read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def _get(value, *keys):
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return copy.deepcopy(value)


def _choose(record, *keys):
    values = [(key, record[key]) for key in keys if key in record]
    if not values:
        return None
    if any(value != values[0][1] for _, value in values[1:]):
        raise AnalysisError(f'conflicting aliases: {keys}')
    return copy.deepcopy(values[0][1])


def pose_difference(first, second):
    a, b = _vector(first, 7, 'first pose'), _vector(second, 7, 'second pose')
    qa, qb = a[3:], b[3:]
    na, nb = math.sqrt(sum(x*x for x in qa)), math.sqrt(sum(x*x for x in qb))
    if not na or not nb or abs(na-1) > 1e-3 or abs(nb-1) > 1e-3:
        raise AnalysisError('pose quaternion is not normalized within original tolerance')
    qa, qb = [x/na for x in qa], [x/nb for x in qb]
    # Quaternion chord avoids acos loss of precision for the tiny observed angles.
    chord = min(math.sqrt(sum((a-b)**2 for a, b in zip(qa, qb))),
                math.sqrt(sum((a+b)**2 for a, b in zip(qa, qb))))
    return dict(position_m=math.dist(a[:3], b[:3]),
                rotation_rad=4*math.asin(min(1., chord/2)))


def _conditions(result):
    native = _get(result, 'mobile_execution', 'native', 'provider', 'identity')
    if native is not None:
        native = {k: v for k, v in native.items() if k not in ('robot_object_id', 'view_object_id')}
    init = _get(result, 'initialization') or {}
    def camera_clock(key):
        value = _get(result, key)
        return None if value is None else {k: value.get(k) for k in ('before', 'after')}
    return dict(simulation=_get(result, 'simulation'), pd_selection=_get(result, 'pd_selection'),
        physical_backend=_get(result, 'physical_backend'),
        physx_readback=_get(result, 'physx_readback'), control=_get(result, 'control'),
        native_mapping=native, goal_hash=_get(result, 'mobile_execution', 'goal_hash'),
        transport_q=_get(result, 'mobile_execution', 'transport_q'),
        camera_frozen_config=_get(result, 'camera_config_frozen_before_app'),
        initialization={k: init.get(k) for k in ('reset_calls', 'before_reset_clock',
            'after_reset_clock', 'baseline_clock', 'hidden_settle_steps', 'joint_state_writes',
            'root_state_writes', 'jacobian_extra_steps')},
        camera_prepare_clock=camera_clock('camera_prepare_clock'),
        camera_initialize_clock=camera_clock('camera_initialize_clock'))


def case_from_records(result, rows, *, intervention_id):
    """Detach existing H0 or new diagnostic raw evidence without filling gaps.

    New records keep original native q/dq, independently adding session
    post_physics_q/dq, submitted_q_cmd/submitted_dq_cmd aliases and command_input. The new initial
    snapshot is result.transport_diagnostic.initial_snapshot (flat named fields).
    """
    if intervention_id not in INTERVENTIONS:
        raise AnalysisError('unknown intervention')
    initial, provenance = {}, {}
    initial_quality = {}
    snapshot = _get(result, 'transport_diagnostic', 'initial_snapshot')
    if intervention_id != 'H0_MOVING_ROOT' and isinstance(snapshot, dict):
        for key in INITIAL_FIELDS:
            if key in snapshot:
                initial[key] = copy.deepcopy(snapshot[key])
                provenance[key] = 'result.transport_diagnostic.initial_snapshot.'+key
                initial_quality[key] = 'EXPLICIT_DIAGNOSTIC_SNAPSHOT'
    if intervention_id == 'H0_MOVING_ROOT':
        sources = {'q': ('initial_joint_state', 'q_rad'),
                   'dq': ('initial_joint_state', 'dq_rad_s'),
                   'clock': ('initialization', 'baseline_clock'),
                   'root_pose_wxyz': ('mobile_execution', 'native', 'initial_root_pose_wxyz')}
        for key, path in sources.items():
            value = _get(result, *path)
            if value is not None:
                initial[key], provenance[key] = value, 'result.'+'.'.join(path)
                initial_quality[key] = ('INITIALIZATION_CACHE_READBACK_NOT_INDEPENDENT_NATIVE'
                                        if key in ('q', 'dq') else 'SAVED_OBSERVATION')
        claims = result.get('authority_claims', [])
        if len(claims) == 1 and claims[0].get('global_start_step') == 0 and 'q_cmd_at_accept' in claims[0]:
            initial['q_cmd'] = copy.deepcopy(claims[0]['q_cmd_at_accept'])
            provenance['q_cmd'] = 'result.authority_claims[0].q_cmd_at_accept (claim boundary, not integrator snapshot)'
            initial_quality['q_cmd'] = 'CLAIM_COMMAND_OBSERVATION'
    normal = []
    for raw in rows:
        row = dict(business_tick=_choose(raw, 'business_tick', 'business_step'),
            clock=_get(raw, 'clock'), q=_get(raw, 'q'), dq=_get(raw, 'dq'),
            post_physics_q=_get(raw, 'post_physics_q'), post_physics_dq=_get(raw, 'post_physics_dq'),
            q_cmd=_choose(raw, 'q_cmd', 'submitted_q_cmd'),
            dq_cmd=_choose(raw, 'dq_cmd', 'submitted_dq_cmd'),
            root_pose_wxyz=_get(raw, 'actual_root_pose_wxyz'),
            root_link_velocity_w=_get(raw, 'root_link_velocity_w'),
            root_com_velocity_w=_get(raw, 'root_com_velocity_w'),
            interval_twist_w=_get(raw, 'interval_twist_w'), command_input=_get(raw, 'command_input'),
            root_write_calls=_get(raw, 'write_calls'),
            native_checks_passed=_get(raw, 'checks_passed'),
            post_native_failure=_get(raw, 'post_native_failure'))
        normal.append(row)
    first = (result.get('failures') or [None])[0]
    return copy.deepcopy(dict(schema=SCHEMA, intervention_id=intervention_id,
        initial=initial, initial_provenance=provenance, initial_quality=initial_quality,
        conditions=_conditions(result),
        rows=normal, first_failure=first,
        runtime_diagnostic=_get(result, 'transport_diagnostic'),
        native_counts=_get(result, 'mobile_execution', 'native'),
        auxiliary_initialization_observations={k: _get(result, k) for k in
            ('camera_prepare_clock', 'camera_initialize_clock', 'initialization')},
        source_boundary=('H0 q/dq are initialization cache readbacks after the setter; root pose is independent native and q_cmd is claim-boundary evidence. This is not an atomic native/controller t0 snapshot.'
                         if intervention_id == 'H0_MOVING_ROOT' else 'new explicit diagnostic initial snapshot')))


def _clock(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise AnalysisError(f'{name}: step/time pair required')
    return [_integer(value[0], name+'.step'), _number(value[1], name+'.time')]


def _validated_rows(case):
    initial_clock = _clock(case['initial'].get('clock'), 'initial.clock')
    rows = case['rows']
    if not isinstance(rows, list) or not rows:
        raise AnalysisError('nonempty measured rows required')
    if case['intervention_id'] != 'H0_MOVING_ROOT' and len(rows) > 120:
        raise AnalysisError('diagnostic window exceeds 120 ticks')
    for expected, row in enumerate(rows, 1):
        if _integer(row['business_tick'], 'business_tick', 1) != expected:
            raise AnalysisError('business ticks must start at one and remain consecutive')
        step, time = _clock(row['clock'], 'row.clock')
        if step != initial_clock[0]+expected or abs(time-initial_clock[1]-expected*mobile.DT) > CLOCK_ATOL:
            raise AnalysisError('native clock shifted, skipped or inconsistent with business tick')
        for key in VECTOR_FIELDS:
            _vector(row[key], 6, key)
        for key in ('q', 'dq'):
            cached = row.get('post_physics_'+key)
            if cached is not None:
                # This is the existing same-boundary native/cache guard, not a
                # cross-run tolerance or a claim that the two sources are aliases.
                difference = _component_diff(row[key], cached, 1e-7)
                if not difference['numeric_close']:
                    raise AnalysisError('session and native '+key+' differ beyond original 1e-7 guard')
        _vector(row['root_pose_wxyz'], 7, 'root pose')
        for key in ('root_link_velocity_w', 'root_com_velocity_w', 'interval_twist_w'):
            _vector(row[key], 6, key)
    return rows


def _component_diff(first, second, atol):
    delta = [b-a for a, b in zip(_vector(first, 6, 'first'), _vector(second, 6, 'second'))]
    return dict(delta=delta, max_abs=max(map(abs, delta)), atol=atol,
                numeric_close=all(abs(x) <= atol for x in delta))


def _contains_missing(value):
    if value is None:
        return True
    if isinstance(value, dict):
        return any(_contains_missing(x) for x in value.values())
    if isinstance(value, list):
        return any(_contains_missing(x) for x in value)
    return False


def compare_aligned_cases(first, second):
    """Absolute, aligned comparison. Does not assign a unique physical cause."""
    left, right = _validated_rows(first), _validated_rows(second)
    init = {}
    for key in INITIAL_FIELDS:
        a, b = first['initial'].get(key), second['initial'].get(key)
        if a is None or b is None:
            init[key] = dict(status='UNKNOWN', missing_from=[name for name, value in
                ((first['intervention_id'], a), (second['intervention_id'], b)) if value is None])
            continue
        if key == 'clock':
            ca, cb = _clock(a, 'left initial'), _clock(b, 'right initial')
            passed = ca[0] == cb[0] and abs(ca[1]-cb[1]) <= CLOCK_ATOL
            facts = dict(first=ca, second=cb)
        elif key == 'integrator_generation':
            passed = _integer(a, key) == _integer(b, key)
            facts = dict(first=a, second=b)
        elif key == 'root_pose_wxyz':
            facts = pose_difference(a, b)
            passed = facts['position_m'] <= POSE_ATOL and facts['rotation_rad'] <= POSE_ATOL
        else:
            facts = _component_diff(a, b, TWIST_ATOL if 'velocity' in key else JOINT_ATOL)
            passed = facts['numeric_close']
        init[key] = dict(status='MATCH' if passed else 'MISMATCH', **facts)
    conditions = {}
    for key in sorted(set(first['conditions']) | set(second['conditions'])):
        a, b = first['conditions'].get(key), second['conditions'].get(key)
        conditions[key] = ('UNKNOWN' if _contains_missing(a) or _contains_missing(b)
                           else 'MATCH' if a == b else 'MISMATCH')
    aligned = []
    maxima = {key: [0.]*6 for key in VECTOR_FIELDS}
    for a, b in zip(left, right):
        ca, cb = _clock(a['clock'], 'left'), _clock(b['clock'], 'right')
        if a['business_tick'] != b['business_tick'] or ca[0] != cb[0] or abs(ca[1]-cb[1]) > CLOCK_ATOL:
            raise AnalysisError('cross-run tick/clock alignment differs; shifting is prohibited')
        vectors = {key: _component_diff(a[key], b[key], JOINT_ATOL) for key in VECTOR_FIELDS}
        for key in VECTOR_FIELDS:
            maxima[key] = [max(old, abs(new)) for old, new in zip(maxima[key], vectors[key]['delta'])]
        aligned.append(dict(business_tick=a['business_tick'], first_clock=ca, second_clock=cb,
            first={key: copy.deepcopy(a[key]) for key in VECTOR_FIELDS},
            second={key: copy.deepcopy(b[key]) for key in VECTOR_FIELDS}, differences=vectors,
            root_pose_difference=pose_difference(a['root_pose_wxyz'], b['root_pose_wxyz']),
            root_link_twist_difference=_component_diff(a['root_link_velocity_w'], b['root_link_velocity_w'], TWIST_ATOL),
            root_com_twist_difference=_component_diff(a['root_com_velocity_w'], b['root_com_velocity_w'], TWIST_ATOL),
            interval_twist_difference=_component_diff(a['interval_twist_w'], b['interval_twist_w'], TWIST_ATOL),
            command_input_first=copy.deepcopy(a.get('command_input')),
            command_input_second=copy.deepcopy(b.get('command_input')),
            session_post_physics_first={k: copy.deepcopy(a.get('post_physics_'+k)) for k in ('q', 'dq')},
            session_post_physics_second={k: copy.deepcopy(b.get('post_physics_'+k)) for k in ('q', 'dq')}))
    missing = [k for k, v in init.items() if v['status'] == 'UNKNOWN']
    mismatch = [k for k, v in init.items() if v['status'] == 'MISMATCH']
    condition_match = all(v == 'MATCH' for v in conditions.values())
    available_match = condition_match and not mismatch and all(
        init[key]['status'] == 'MATCH' for key in ('clock', 'q', 'dq', 'q_cmd', 'root_pose_wxyz'))
    nonindependent = [key for key in INITIAL_FIELDS if any(case.get('initial_quality', {}).get(key)
        == 'INITIALIZATION_CACHE_READBACK_NOT_INDEPENDENT_NATIVE' for case in (first, second))]
    full = not missing and not mismatch and not nonindependent and condition_match
    def threshold(rows):
        for row in rows:
            exceeded = [i for i, q in enumerate(row['q']) if abs(q-mobile.TRANSPORT_Q[i]) >
                        mobile.TRANSPORT_Q_ERROR_RAD+mobile.NUMERICAL_EPSILON]
            if exceeded:
                return dict(tick=row['business_tick'], joints_one_based=[i+1 for i in exceeded],
                    q_rad=copy.deepcopy(row['q']), q_deg=[math.degrees(x) for x in row['q']])
        return None
    return dict(schema=SCHEMA, comparison_contract=comparison_contract(),
        first_intervention=first['intervention_id'], second_intervention=second['intervention_id'],
        initial_field_comparison=init, missing_initial_fields=missing, mismatched_initial_fields=mismatch,
        nonindependent_initial_fields=nonindependent,
        first_initial_provenance=copy.deepcopy(first.get('initial_provenance', {})),
        second_initial_provenance=copy.deepcopy(second.get('initial_provenance', {})),
        configuration_comparison=conditions, observed_available_initial_match=not mismatch,
        available_observations_match=available_match,
        full_initial_comparability='MATCH' if full else 'INCONCLUSIVE',
        common_aligned_ticks=len(aligned), first_total_ticks=len(left), second_total_ticks=len(right),
        aligned_ticks=aligned, per_joint_max_abs_difference=maxima,
        all_joint_and_command_components_numeric_close=all(x <= JOINT_ATOL for v in maxima.values() for x in v),
        first_transport_crossing=threshold(left), second_transport_crossing=threshold(right),
        unique_root_cause_claim_allowed=False,
        interpretation='An independently validated C0 transport crossing with zero business root setters shows that such a crossing can occur without root motion/setter; missing H0 initial fields prevent complete initial-state equivalence or a unique-cause claim.',
        root_differences_used_as_initial_match_gate_only=True,
        alignment_shift_ticks=0, zero_point_shift_applied=False)


def conditional_zero_twist_analysis(*, root_com_offset_link=None):
    """Nominal mathematics only: assumes subsequent native twist stays zero.

    This is not a prediction of actual root positions or PhysX velocities. The
    original guard compares native link-origin twist with measured interval FD.
    """
    offset = None if root_com_offset_link is None else _vector(root_com_offset_link, 3, 'COM offset')
    def sample(tick):
        u = min(tick/mobile.NAVIGATION_TICKS, 1.)
        s = 10*u**3-15*u**4+6*u**5
        ds = (30*u**2-60*u**3+30*u**4)/6.
        return s, ds
    amplitude = (mobile.END_POSE[0]-mobile.START_POSE[0], mobile.END_POSE[3]-mobile.START_POSE[3])
    limits = (mobile.NATIVE_FD_LINEAR_TOLERANCE_M_S, mobile.NATIVE_FD_ANGULAR_TOLERANCE_RAD_S)
    metrics = []
    for tick in range(1, mobile.NAVIGATION_TICKS+1):
        before, _ = sample(tick-1)
        progress, speed = sample(tick)
        row = dict(tick=tick, time_s=tick*mobile.DT,
            interval_link_linear_mps=amplitude[0]*(progress-before)/mobile.DT,
            interval_angular_rps=amplitude[1]*(progress-before)/mobile.DT,
            instantaneous_link_linear_mps=amplitude[0]*speed,
            instantaneous_angular_rps=amplitude[1]*speed)
        if offset is not None:
            yaw, old_yaw = amplitude[1]*progress, amplitude[1]*before
            def rotated(angle):
                return (math.cos(angle)*offset[0]-math.sin(angle)*offset[1],
                        math.sin(angle)*offset[0]+math.cos(angle)*offset[1], offset[2])
            r, old = rotated(yaw), rotated(old_yaw)
            omega = row['instantaneous_angular_rps']
            row['instantaneous_com_linear_world'] = [row['instantaneous_link_linear_mps']-omega*r[1], omega*r[0], 0.]
            row['interval_com_linear_world'] = [row['interval_link_linear_mps']+(r[0]-old[0])/mobile.DT,
                                                 (r[1]-old[1])/mobile.DT, 0.]
        metrics.append(row)
    crossings = {}
    for label, interval_key, instant_key, limit, resolution in (
        ('linear', 'interval_link_linear_mps', 'instantaneous_link_linear_mps', limits[0], mobile.FLOAT_POSITION_RESOLUTION_M),
        ('angular', 'interval_angular_rps', 'instantaneous_angular_rps', limits[1], mobile.FLOAT_ANGLE_RESOLUTION_RAD)):
        budget = 2*resolution/mobile.DT
        def first(key, subtract=0.):
            for i, row in enumerate(metrics):
                if row[key]-subtract > limit:
                    return dict(tick=row['tick'], time_s=row['time_s'], value=row[key],
                        value_after_subtracted_budget=row[key]-subtract,
                        previous_value=0. if i == 0 else metrics[i-1][key], threshold=limit)
            return None
        crossings[label] = dict(nominal_interval_fd=first(interval_key),
            instantaneous_reference=first(instant_key),
            interval_lower_bound_with_endpoint_errors=first(interval_key, budget),
            two_endpoint_error_budget_per_second=budget)
    select = sorted({1, 11, 120, *[v[k]['tick'] for v in crossings.values()
                    for k in ('nominal_interval_fd', 'instantaneous_reference', 'interval_lower_bound_with_endpoint_errors')]})
    return dict(schema=SCHEMA, classification='CONDITIONAL_NOMINAL_CPU_ANALYSIS_NOT_PHYSX',
        profile=mobile.PROFILE_NAME, dt=mobile.DT, navigation_ticks=mobile.NAVIGATION_TICKS,
        assumed_native_link_and_com_twist=[0.]*6, crossings=crossings,
        selected_reference_samples=[metrics[i-1] for i in select], root_com_offset_link=offset,
        formulas=dict(progress='10u^3-15u^4+6u^5; u=t/6',
            guard_comparison='world link-origin instantaneous native twist versus adjacent measured poses / dt',
            com_conversion='v_COM = v_link + omega cross (R_WL c_L)'),
        boundaries=['Only H0 ticks1..11 measured zero native root twist; later native twist UNKNOWN.',
            'Nominal crossings additionally assume actual root poses follow this nominal route. Tracking guard tolerances alone do not guarantee these crossing ticks.',
            'Endpoint-error lower bounds require actual positions within 5e-6 of nominal at both endpoints, a stronger condition than the tracking guard.',
            'Instantaneous reference velocity and interval-average FD have different threshold crossings; neither is substituted into a native getter.',
            'COM and link origins differ when angular motion and a nonzero local COM offset are present; the actual FD guard uses link origin.',
            'No App, physics, model, CUDA, root velocity write, state mutation or permission to continue the failed rollout.'])

"""Fixed sparse sleep observations for the one-parameter intervention.

The original numerical gate still decides execution. This scheduler consumes
already copied source packets and never calls a velocity getter or physics.
"""
from __future__ import annotations

import copy
import numpy as np

from _cr12_root_link_sleep_state import RootLinkSleepState, SleepEvidenceError, validate_first
from _cr12_root_body_twist_reread import comparison, plain

PROFILE = 'cr12_task_station_sleep_off_intervention_v1'
ARM_PROFILE = 'cr12_task_station_arm_positioning_v1'
HOLD_PROFILE = 'cr12_task_station_hold_camera_v1'
LIFECYCLE_PROFILE = 'cr12_task_station_lifecycle_m1n1_v1'
TWO_TASK_PROFILE = 'cr12_task_station_lifecycle_m1n2_v1'
SCHEMA = 'cr12_sleep_off_observation_v1'
EVENT_PREFIX = 'sleep_off_observation_'
FIXED_ROWS = (919, 1023)
QUERY_LIMIT = 3
# Same expression and number as RootMotionWriter._check_spatial; this selects
# an optional fault-associated observation, not a replacement business guard.
ORIGINAL_ROOT_BODY_LIMIT = 1e-4
COMPARISON_DOMAIN = 'ADMITTED_POST_PRECHECK_PARKING_SOURCE_READS'


def initial_comparison_summary():
    return dict(comparison_domain=COMPARISON_DOMAIN, observed_rows=0,
        first_row=None, last_row=None, first_exact_inequality=None,
        first_original_threshold_exceeded=None, first_all_links_zero=None,
        exact_inequality_rows=0, original_threshold_exceeded_rows=0,
        all_links_zero_rows=0, max_abs=0., linear_max_abs_mps=0., angular_max_abs_rps=0.,
        max_difference_by_component=[0.]*6)


def accumulate_comparison(summary, *, root, link, root_body_index, row, clock, native_sample_ref):
    """Copied-value statistics only; finite shapes are validated by the caller."""
    root = np.asarray(root, dtype=np.float64)
    link = np.asarray(link, dtype=np.float64)
    body = link[root_body_index]
    compared = comparison(root, body)
    point = dict(row=row, clock=list(clock), root=root.tolist(), agv_link=body.tolist(),
        difference=compared['difference'], native_sample_ref=copy.deepcopy(native_sample_ref))
    summary['observed_rows'] += 1
    if summary['first_row'] is None:
        summary['first_row'] = row
    summary['last_row'] = row
    for key in ('max_abs', 'linear_max_abs_mps', 'angular_max_abs_rps'):
        summary[key] = max(summary[key], compared[key])
    summary['max_difference_by_component'] = np.maximum(
        summary['max_difference_by_component'], np.abs(root-body)).tolist()
    if not compared['exact_equal']:
        summary['exact_inequality_rows'] += 1
        if summary['first_exact_inequality'] is None:
            summary['first_exact_inequality'] = copy.deepcopy(point)
    exceeded = compared['max_abs'] > ORIGINAL_ROOT_BODY_LIMIT
    if exceeded:
        summary['original_threshold_exceeded_rows'] += 1
        if summary['first_original_threshold_exceeded'] is None:
            summary['first_original_threshold_exceeded'] = copy.deepcopy(point)
    if np.all(link == 0.):
        summary['all_links_zero_rows'] += 1
        if summary['first_all_links_zero'] is None:
            summary['first_all_links_zero'] = dict(point, L0=link.tolist(), root_all_zero=bool(np.all(root == 0.)))
    return compared, bool(exceeded)


class SleepOffObservations:
    """At most two fixed samples plus one first original-gate failure sample."""
    def __init__(self, profile=PROFILE):
        if profile not in (PROFILE, ARM_PROFILE, HOLD_PROFILE, LIFECYCLE_PROFILE, TWO_TASK_PROFILE):
            raise ValueError('Explicit sleep-off prefix profile required')
        self.profile = profile
        self.observations = []
        self.last_result = None
        self._seen_rows = set()
        self._first_threshold_row = None
        self.comparison_summary = initial_comparison_summary()

    def observe(self, first, scope, **ports):
        quiet = dict(schema=SCHEMA, triggered=False, comparison_observed=False,
            transaction_status='NOT_RUN', sleep_query='NOT_RUN', sleep_state='UNKNOWN',
            original_guard_allowed=True, context_valid=True, original_sample_unchanged=True,
            counts=dict(attempted=0, returned=0, exception=0), refs=[], error=None)
        arrays = validate_first(first, scope, expected_profile=self.profile)
        row = scope['relative_row']
        if row in self._seen_rows:
            return dict(quiet, reason='ROW_ALREADY_OBSERVED')
        clock = [scope['context']['clock']['post_count'], scope['context']['clock']['completed_time_s']]
        compared, exceeded = accumulate_comparison(self.comparison_summary,
            root=arrays['root'][0], link=arrays['link'][0], root_body_index=scope['mapping']['root_body_index'],
            row=row, clock=clock, native_sample_ref=scope.get('native_sample_ref'))
        self._seen_rows.add(row)
        first_threshold = exceeded and self._first_threshold_row is None
        if first_threshold:
            self._first_threshold_row = row
        reason = ('FIXED_ROW' if row in FIXED_ROWS else
            'ORIGINAL_ROOT_BODY_THRESHOLD_EXCEEDED' if first_threshold else None)
        if reason is None:
            return dict(quiet, comparison_observed=True, reason='NOT_A_SCHEDULED_QUERY', first_comparison=compared)
        if len(self.observations) >= QUERY_LIMIT:
            raise SleepEvidenceError('Authorized sparse sleep observation budget exceeded')
        selected_scope = dict(copy.deepcopy(scope), observation_reason=reason,
            observation_ordinal=len(self.observations)+1, original_threshold_exceeded=exceeded)
        transaction = RootLinkSleepState(profile=self.profile, schema=SCHEMA,
            event_prefix=EVENT_PREFIX, observe_equal=True)
        result = transaction.observe(first, selected_scope, **ports)
        result.update(comparison_observed=True, row=row, clock=clock, observation_reason=reason,
            ordinal=selected_scope['observation_ordinal'], scope=plain(selected_scope),
            original_guard=dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None),
            original_source_status='NOT_RUN', original_execution_error=None)
        self.observations.append(copy.deepcopy(result))
        self.last_result = copy.deepcopy(result)
        return result

    def record_result(self, result):
        if not result.get('triggered'):
            return
        ordinal = result['ordinal']
        if not 1 <= ordinal <= len(self.observations) or self.observations[ordinal-1]['row'] != result['row']:
            raise SleepEvidenceError('Sparse observation result has no selected row')
        self.observations[ordinal-1] = copy.deepcopy(result)
        self.last_result = copy.deepcopy(result)

    def record_original(self, row, *, guard, source_status, error=None):
        for point in self.observations:
            if point['row'] == row:
                point.update(original_guard=copy.deepcopy(guard), original_source_status=source_status,
                    original_execution_error=copy.deepcopy(error))
                self.last_result = copy.deepcopy(point)
                return copy.deepcopy(point)
        return None

    def summary(self):
        total = {kind:sum(point['counts'][kind] for point in self.observations)
            for kind in ('attempted', 'returned', 'exception')}
        native = {kind:sum(point.get('native_counts', {}).get(kind, 0) for point in self.observations)
            for kind in ('attempted', 'returned', 'exception')}
        return dict(schema=SCHEMA, profile=self.profile, fixed_rows=list(FIXED_ROWS), query_limit=QUERY_LIMIT,
            observations=copy.deepcopy(self.observations), total_counts=total, total_native_counts=native,
            comparison_summary=copy.deepcopy(self.comparison_summary),
            fixed_rows_observed=[row for row in FIXED_ROWS if any(p['row'] == row for p in self.observations)],
            missing_fixed_rows=[row for row in FIXED_ROWS if not any(p['row'] == row for p in self.observations)],
            extra_velocity_getters=0, extra_physics=0, extra_update=0,
            sparse_state_samples_are_not_continuous_sleep_guarantee=True)

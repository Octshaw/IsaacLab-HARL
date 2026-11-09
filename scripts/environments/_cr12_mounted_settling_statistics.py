"""Pure finite-window statistics; missing evidence never becomes a ready sample."""
from __future__ import annotations

import copy
import math

from _cr12_mounted_drive_contract import H, TIME_TOLERANCE_S


def readiness_statistics(rows, *, expected_samples=60, h=H,
        time_tolerance_s=TIME_TOLERANCE_S, window_complete=None, truncation_reason=None):
    """Recompute boolean predicates from unsmoothed speed and full-admission facts.

    A missing/invalid clock, speed, or other-admission fact ends the valid prefix.
    `relapse_sample_count` counts every false sample after pair confirmation;
    `relapse_episode_count` counts contiguous false episodes. Neither is silently
    substituted for the other. A prefix cannot establish future continuity.
    """
    if type(expected_samples) is not int or expected_samples < 1:
        raise ValueError('Positive fixed sample count required')
    valid = []
    invalid = None
    for offset, original in enumerate(rows):
        row = copy.deepcopy(original)
        try:
            step, value = row['clock']
            if (type(step) is not int or step != offset+1 or not 1 <= step <= expected_samples
                    or type(value) not in (int, float) or not math.isfinite(value)
                    or abs(value-step*h) > time_tolerance_s
                    or (valid and abs(value-valid[-1]['time_s']-h) > time_tolerance_s)):
                raise ValueError('missing, duplicate, skipped, out-of-window or invalid clock')
            linear, angular = row['linear_speed_mps'], row['angular_speed_rps']
            if any(type(speed) not in (int, float) or not math.isfinite(speed) or speed < 0
                    for speed in (linear, angular)):
                raise ValueError('missing or invalid speed')
            if row.get('other_admission_pass') is not True:
                raise ValueError('full current-sample hard/field admission not established')
            linear_pass, angular_pass = linear <= 1e-4, angular <= 1e-4
            valid.append(dict(index=step, time_s=value, linear_speed_mps=linear,
                angular_speed_rps=angular, linear_pass=linear_pass, angular_pass=angular_pass,
                other_admission_pass=True, complete_pass=linear_pass and angular_pass,
                failed_subitems=[name for name, passed in
                    (('linear_speed', linear_pass), ('angular_speed', angular_pass)) if not passed]))
        except (KeyError, TypeError, ValueError) as exc:
            invalid = dict(row_offset=offset, clock=row.get('clock'), status='UNKNOWN', reason=str(exc))
            break
    coverage_complete = len(valid) == expected_samples and invalid is None and len(rows) == expected_samples
    complete = coverage_complete and window_complete is not False
    runs = []
    start = None
    for index, row in enumerate(valid):
        if row['complete_pass'] and start is None:
            start = index
        if start is not None and (not row['complete_pass'] or index == len(valid)-1):
            end = index if row['complete_pass'] else index-1
            first, last = valid[start], valid[end]
            runs.append(dict(start_index=first['index'], end_index=last['index'],
                start_time_s=first['time_s'], end_time_s=last['time_s'], sample_count=end-start+1,
                interval_count=end-start, span_s=last['time_s']-first['time_s']))
            start = None
    longest_count = max((run['sample_count'] for run in runs), default=0)
    longest = [copy.deepcopy(run) for run in runs if run['sample_count'] == longest_count]
    pair_run = next((run for run in runs if run['sample_count'] >= 2), None)
    pair = None if pair_run is None else dict(pair_start=pair_run['start_index'],
        pair_confirmed=pair_run['start_index']+1, start_time_s=pair_run['start_time_s'],
        confirmed_time_s=valid[pair_run['start_index']]['time_s'],
        confirmation_span_s=valid[pair_run['start_index']]['time_s']-pair_run['start_time_s'])
    confirmed = None if pair is None else pair['pair_confirmed']
    relapses = [] if pair is None else [row for row in valid if row['index'] > confirmed and not row['complete_pass']]
    episodes = []
    for row in relapses:
        if not episodes or row['index'] != episodes[-1]['end_index']+1:
            episodes.append(dict(start_index=row['index'], end_index=row['index'],
                start_time_s=row['time_s'], end_time_s=row['time_s'], sample_count=1))
        else:
            episodes[-1].update(end_index=row['index'], end_time_s=row['time_s'],
                sample_count=episodes[-1]['sample_count']+1)
    first_relapse = None if not relapses else copy.deepcopy(relapses[0])
    recovered = [] if first_relapse is None else [copy.deepcopy(run) for run in runs
        if run['start_index'] > first_relapse['index']]
    prefix_trailing = copy.deepcopy(runs[-1]) if runs and valid[-1]['complete_pass'] else None
    first_single = next((dict(index=row['index'], time_s=row['time_s']) for row in valid if row['complete_pass']), None)
    ready_count = sum(row['complete_pass'] for row in valid)
    pair_status = 'READINESS_PAIR_OBSERVED' if pair else 'NOT_OBSERVED' if complete else 'UNKNOWN'
    relapse_status = ('NOT_APPLICABLE_NO_PAIR' if complete and pair is None else
        'OBSERVED' if relapses else 'NOT_OBSERVED' if complete else 'UNKNOWN')
    if pair is None:
        continuity = 'NOT_APPLICABLE_NO_PAIR' if complete else 'UNKNOWN'
    elif not complete:
        continuity = 'UNKNOWN'
    else:
        continuity = 'FALSE' if relapses else 'TRUE'
    return dict(schema='cr12_readiness_persistence_statistics_v1', expected_samples=expected_samples,
        window_complete=complete, coverage_complete=coverage_complete,
        window_status='PASSIVE_WINDOW_CAPTURE_COMPLETE' if complete else 'PREFIX_ONLY' if valid else 'NOT_ESTABLISHED',
        valid_prefix_sample_count=len(valid), supplied_sample_count=len(rows),
        truncated=not complete, truncation_reason=copy.deepcopy(truncation_reason) or invalid
            or (None if complete else 'expected complete legal window not established'),
        first_invalid_sample=invalid, rows=valid, ready_sample_count=ready_count,
        ready_ratio_in_valid_prefix=None if not valid else ready_count/len(valid),
        first_single_ready=first_single, readiness_pair_status=pair_status, first_pair=pair,
        ready_runs=runs, longest_ready_runs=longest, longest_ready_sample_count=longest_count,
        longest_tie_policy='all tied longest intervals, chronological order',
        trailing_ready_run=prefix_trailing if complete else None,
        trailing_ready_run_status='ESTABLISHED' if complete else 'UNKNOWN_TRUNCATED_WINDOW',
        valid_prefix_trailing_ready_run=prefix_trailing,
        relapse_after_first_pair=dict(status=relapse_status, first_relapse=first_relapse,
            relapse_sample_count=len(relapses), relapse_episode_count=len(episodes),
            relapse_count=len(episodes), unqualified_sample_count_after_first_pair=len(relapses),
            count_definition='sample count = each complete false after confirmation; episode count = each contiguous false run',
            episodes=episodes, subsequent_ready_runs=recovered,
            subsequent_ready_run_observed=bool(recovered), subsequent_ready_pair_observed=any(run['sample_count'] >= 2 for run in recovered),
            absence_after_prefix_not_proven=not complete),
        continuity_to_window_end=continuity, endpoint_index=expected_samples,
        from_play_to_last_valid_sample_s=None if not valid else valid[-1]['time_s'],
        first_to_last_valid_sample_span_s=None if not valid else valid[-1]['time_s']-valid[0]['time_s'],
        planned_from_play_to_end_s=expected_samples*h, planned_first_to_last_span_s=(expected_samples-1)*h,
        motion_qualification=False, milestone_stop_required=True)

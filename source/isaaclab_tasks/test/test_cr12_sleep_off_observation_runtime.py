"""Short runtime fragments and one real readonly endpoint; no physics replay."""
from __future__ import annotations

import copy
from pathlib import Path
import sys
from types import MethodType
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'scripts/environments'), str(Path(__file__).parent)]
import test_cr12_root_link_sleep_state_runtime as old
import test_cr12_task_station_acceleration_diagnostic_runtime as previous
import _cr12_sleep_off_intervention_profile as profile
import _cr12_sleep_off_observation as scheduled
import _cr12_task_station_planar_handoff as handoff
from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime
from _cr12_mobile_native import RootMotionWriter
from _cr12_carrier_reference_runtime import ReferenceFailure
from test_cr12_task_station_parking_observation_handoff import fixture as endpoint_fixture


class Fixture(previous.Fixture):
    def __init__(self):
        with patch.object(previous, 'c', profile):
            super().__init__()


def fragment(*, result=None, row=919, **kwargs):
    runtime = old.fragment(row=row, **kwargs)
    runtime.contract = profile
    runtime._sleep_profile = runtime._reread_profile = False
    runtime._sleep_off_profile = True
    runtime._sleep_off_cache = runtime._sleep_off_current_row = None
    runtime._sleep_off_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
    result = old.outcome(value=False) if result is None else copy.deepcopy(result)
    result.update(row=row, clock=list(runtime.sample['clock']), comparison_observed=True,
        ordinal=1, observation_reason='FIXED_ROW' if row in scheduled.FIXED_ROWS else 'ORIGINAL_ROOT_BODY_THRESHOLD_EXCEEDED')
    summary = scheduled.SleepOffObservations().summary()
    summary['observations'] = [result] if result['triggered'] else []
    def observe(sample, **arguments):
        runtime.trace.append('scheduled_sleep_query')
        runtime.observed_arguments = arguments
        return copy.deepcopy(result)
    def record_original(actual_row, **fields):
        if not result['triggered']:
            return None
        result.update(original_guard=copy.deepcopy(fields['guard']),
            original_source_status=fields['source_status'], original_execution_error=copy.deepcopy(fields.get('error')))
        return copy.deepcopy(result)
    runtime.backend.observe_sleep_off = observe
    runtime.backend.sleep_off_observations_summary = lambda:copy.deepcopy(summary)
    runtime.backend.record_sleep_off_original = record_original
    return runtime


class SleepOffRuntimeTests(unittest.TestCase):
    def test_new_profile_short_initialization_has_no_query_or_old_one_query(self):
        fixture = Fixture(); self.addCleanup(fixture.close)
        calls = []
        fixture.runtime._sleep_state_query = lambda *args:calls.append(args) or False
        fixture.runtime._sleep_body_path_encoder = lambda path:123
        fixture.step(); fixture.step(); fixture.step()
        runtime = fixture.runtime
        self.assertIsNone(runtime.first_failure, runtime.first_failure)
        self.assertTrue(runtime._sleep_off_profile and runtime._parking_observation_profile)
        self.assertFalse(runtime._sleep_profile or runtime._reread_profile)
        self.assertEqual(calls, [])
        self.assertEqual(runtime.summary()['sleep_off_observations']['observations'], [])
        self.assertFalse(runtime.backend.sleep_state_summary()['enabled'])
        self.assertFalse(any(name in sys.modules for name in ('omni.kit', 'isaacsim', 'torch')))

    def test_fixed_query_boolean_unknown_and_small_exact_difference_never_end_at_919(self):
        for value in (True, False, None):
            with self.subTest(value=value):
                runtime = fragment(result=old.outcome(value=value))
                runtime.sample['root_com_velocity_w'][4] = .00005
                old.old.run_fragment(runtime)
                evidence = runtime.saved[-1]
                self.assertEqual(evidence['status'], 'COMPLETE')
                self.assertTrue(evidence['sleep_off_comparison_observed'])
                self.assertEqual(evidence['sleep_off_observation']['original_source_status'], 'COMPLETE')
                self.assertEqual(evidence['sleep_off_observation']['original_guard']['writer_status'], 'PASSED')
                self.assertNotIn('seal', runtime.trace)
                self.assertNotIn('analysis', runtime.trace)
                self.assertNotIn('diagnostic', runtime.trace)
                self.assertNotIn('sleep_query_diagnostic', runtime.trace)
                self.assertLess(runtime.trace.index('targets'), runtime.trace.index('scheduled_sleep_query'))
                self.assertLess(runtime.trace.index('scheduled_sleep_query'), runtime.trace.index('original_writer'))

    def test_original_root_body_hard_error_still_stops_with_partial(self):
        runtime = fragment(row=910)
        writer = RootMotionWriter.__new__(RootMotionWriter)
        writer.check_counts = dict(identity=0, root_body=0, clock=0); writer.maxima = {}
        writer.initial = dict(root_pose=np.eye(4))
        def original(sample, reference, **kwargs):
            runtime.trace.append('original_writer')
            return RootMotionWriter._check_spatial(writer, sample)
        writer.check_next = original; runtime.writer = writer
        with self.assertRaises(Exception) as raised:
            old.old.run_fragment(runtime)
        self.assertEqual(raised.exception.details['metric'], 'root_body_twist_max_abs')
        evidence = runtime.saved[-1]
        self.assertEqual(evidence['status'], 'PARTIAL')
        self.assertIsNone(evidence['source_receipt'])
        self.assertEqual(evidence['sleep_off_observation']['original_guard']['root_body_status'], 'FAILED')
        self.assertEqual(evidence['sleep_off_observation']['original_source_status'], 'PARTIAL')
        self.assertNotIn('parking', runtime.trace)

    def test_invalid_query_context_blocks_original_dependent_path(self):
        runtime = fragment(row=1023, result=old.outcome(context_valid=False))
        runtime._sleep_off_original_guard = dict(root_body_status='PASSED', writer_status='PASSED', error=None)
        with self.assertRaisesRegex(ReferenceFailure, 'original writer was not executed'):
            old.old.run_fragment(runtime)
        self.assertNotIn('original_writer', runtime.trace)
        self.assertEqual(runtime.saved[-1]['sleep_off_observation']['original_guard']['writer_status'], 'NOT_RUN')

    def test_prior_hard_failure_does_not_claim_comparison_or_query(self):
        runtime = fragment(earlier_error=ReferenceFailure('SOURCE_INVALID', 'independent contact failure'))
        with self.assertRaises(ReferenceFailure): old.old.run_fragment(runtime)
        self.assertNotIn('scheduled_sleep_query', runtime.trace)
        self.assertNotIn('sleep_off_comparison_observed', runtime.saved[-1])
        self.assertNotIn('sleep_off_observation', runtime.saved[-1])

    def test_row1023_actual_analysis_preview_with_park_false_and_deviation_no_authority(self):
        # Only one terminal callback. Coverage/receipt are declared synthetic
        # endpoint fixtures, not a claim of 1023 simulated or replayed rows.
        sample, kw, original_controller = endpoint_fixture()
        kw['request'] = handoff.make_fixture_request(kw['model'], 'CPU_ONLY', profile=profile.CANDIDATE)
        kw['source_receipt']['acceleration']['profile'] = profile.CANDIDATE
        kw['acceleration_diagnostics']['profile'] = profile.CANDIDATE
        runtime = fragment(row=1023, result=old.outcome(value=False))
        runtime.sample = sample
        runtime.backend.provider.read = lambda:sample
        runtime.request = runtime._request_frozen = copy.deepcopy(kw['request'])
        runtime._receipt = lambda actual:copy.deepcopy(kw['source_receipt'])
        runtime._capture_context = lambda:copy.deepcopy(kw['context'])
        runtime._acceleration_summary = lambda:copy.deepcopy(kw['acceleration_diagnostics'])
        runtime._last_target = copy.deepcopy(kw['last_target'])
        runtime.parking = copy.deepcopy(kw['parking'])
        runtime.backend.model = kw['model']
        runtime.backend._readiness_state = copy.deepcopy(kw['initial_controller'])
        runtime.backend.controller_state = lambda:copy.deepcopy(kw['controller'])
        runtime.backend.check_passive = lambda actual:copy.deepcopy(kw['controller'])
        runtime.backend.capture_drive_targets = lambda *args:copy.deepcopy(kw['drive_targets'])
        runtime.backend.frozen_targets = copy.deepcopy(kw['frozen_targets'])
        runtime.backend.parameter_admission = dict(joints=dict(get_dof_limits=copy.deepcopy(kw['joint_limits'])))
        runtime.readonly_handoff = None
        runtime._readonly_export = MethodType(TaskStationPlanarRuntime._readonly_export, runtime)
        old.old.run_fragment(runtime)
        self.assertIn('seal', runtime.trace)
        evidence = runtime.saved[-1]
        self.assertEqual(evidence['sleep_off_observation']['original_source_status'], 'COMPLETE')
        self.assertEqual(runtime.handoff['status'], 'READONLY_ANALYSIS_EXPORTED')
        self.assertEqual(runtime.handoff['preview_status'], 'CPU_PREVIEW_ACCEPTED')
        handoff_event = next(event for event in runtime.rows if event['event'] == 'task_station_planar_handoff')
        result = handoff_event['evidence']
        self.assertFalse(result['snapshot']['parking']['passed'])
        self.assertTrue(result['snapshot']['parking']['observed_complete'])
        self.assertEqual(result['snapshot']['acceleration_diagnostics']['model_consistency'], 'DEVIATION')
        self.assertEqual(result['control_authority'], 'NONE')
        self.assertFalse(result['actual_arm_enable'])
        self.assertEqual(result['commit_calls'], 0)
        self.assertEqual(original_controller.generation, 0)


if __name__ == '__main__': unittest.main(verbosity=2)

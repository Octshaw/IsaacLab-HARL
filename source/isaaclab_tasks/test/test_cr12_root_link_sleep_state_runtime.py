"""Short CPU runtime ports; no native imports or full trajectory replay."""
from __future__ import annotations

import copy
from pathlib import Path
import sys
from unittest.mock import patch
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'scripts/environments'), str(Path(__file__).parent)]
import test_cr12_root_body_twist_reread_runtime as old
import _cr12_root_link_sleep_state_profile as profile
import _cr12_task_station_planar_contract as c
import _cr12_task_station_parking_observation_profile as parking_profile
from _cr12_mobile_native import RootMotionWriter
from _cr12_carrier_reference_runtime import ReferenceFailure


class Fixture(old.previous.Fixture):
    def __init__(self):
        with patch.object(old.previous, 'c', profile):
            super().__init__()


def outcome(*, triggered=True, value=True, query='RETURNED', context_valid=True):
    interpretable = triggered and query == 'RETURNED' and type(value) is bool and context_valid
    return dict(triggered=triggered,
        transaction_status='COMPLETE' if interpretable else 'INCONCLUSIVE' if triggered else 'NOT_RUN',
        sleep_query=query if triggered else 'NOT_RUN',
        sleep_state=('API_REPORTED_TRUE' if value else 'API_REPORTED_FALSE') if interpretable else 'UNKNOWN',
        raw_return=dict(type=type(value).__name__, value=value),
        context_valid=context_valid, original_guard_allowed=context_valid, original_sample_unchanged=True,
        counts=dict(attempted=int(triggered and query != 'NOT_AVAILABLE'),
            returned=int(triggered and query == 'RETURNED'), exception=int(triggered and query == 'EXCEPTION')),
        refs=[dict(event='root_link_sleep_state_begin', journal_sequence=7)] if triggered else [],
        error=None if context_valid else dict(type='ValueError', message='synthetic owner invalid'))


def fragment(*, result=None, **kwargs):
    runtime = old.fragment(**kwargs)
    runtime.contract = profile
    runtime._reread_profile = False
    runtime._sleep_profile = True
    runtime._sleep_cache = runtime._sleep_trigger_clock = runtime._sleep_last_row = None
    runtime._sleep_endpoint = False
    runtime._sleep_source_status = 'NOT_RUN'
    runtime._sleep_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
    runtime._sleep_execution_error = None
    result = outcome() if result is None else result
    def observe(sample, **arguments):
        runtime.trace.append('sleep_query_diagnostic')
        runtime.observed_arguments = arguments
        return copy.deepcopy(result)
    runtime.backend.observe_sleep_state = observe
    runtime.backend.sleep_state_summary = lambda: copy.deepcopy(result)
    return runtime


class SleepRuntimeTests(unittest.TestCase):
    def test_actual_initialization_ports_new_profile_and_old_default_do_not_query(self):
        fixture = Fixture(); self.addCleanup(fixture.close)
        calls = []
        fixture.runtime._sleep_state_query = lambda *args: calls.append(args) or True
        fixture.runtime._sleep_body_path_encoder = lambda path: 123
        fixture.step(); fixture.step(); fixture.step()
        runtime = fixture.runtime
        self.assertIsNone(runtime.first_failure, runtime.first_failure)
        self.assertFalse(runtime._reread_profile)
        self.assertTrue(runtime._sleep_profile and runtime._parking_observation_profile)
        self.assertEqual(runtime.request['profile'], profile.CANDIDATE)
        self.assertEqual(calls, [])
        self.assertEqual(runtime.summary()['root_link_sleep_state']['trigger_status'], 'NOT_REACHED')
        self.assertEqual(runtime.backend.sleep_state_summary()['transaction_status'], 'NOT_RUN')
        self.assertFalse(any(x['event'].startswith(('root_link_sleep_state_', 'root_body_twist_reread_'))
            for x in fixture.rows))
        with patch.object(old.previous, 'c', parking_profile):
            ordinary = old.previous.Fixture()
        self.addCleanup(ordinary.close); ordinary.step()
        self.assertFalse(ordinary.runtime._sleep_profile)
        self.assertNotIn('root_link_sleep_state', ordinary.runtime.summary())
        self.assertFalse(any(name in sys.modules for name in ('torch', 'omni.kit', 'isaacsim')))

    def test_only_fresh_baseline_domain_calls_new_observer(self):
        for b in (2, 4):
            for row in (0, 902, 903, 1023, 1024):
                with self.subTest(b=b, row=row):
                    runtime = fragment(row=row, b=b, result=outcome(triggered=False))
                    runtime._observe_sleep(runtime.sample, row, {})
                    self.assertEqual('sleep_query_diagnostic' in runtime.trace, 903 <= row <= 1023)
                    if 903 <= row <= 1023:
                        self.assertEqual(runtime.observed_arguments['baseline_completed'], b)
                        self.assertEqual(runtime.observed_arguments['relative_row'], row)

    def test_true_false_and_unknown_do_not_upgrade_original_partial(self):
        for result in (outcome(value=True), outcome(value=False), outcome(value=None),
                       outcome(query='EXCEPTION'), outcome(query='NOT_AVAILABLE')):
            with self.subTest(state=result['sleep_state'], query=result['sleep_query']):
                runtime = fragment(result=result)
                writer = RootMotionWriter.__new__(RootMotionWriter)
                writer.check_counts = dict(identity=0, root_body=0, clock=0)
                writer.maxima = {}
                writer.initial = dict(root_pose=np.eye(4))
                def original(actual, reference, **kwargs):
                    runtime.trace.append('original_writer')
                    return RootMotionWriter._check_spatial(writer, actual)
                writer.check_next = original
                runtime.writer = writer
                before = copy.deepcopy(runtime.sample)
                with self.assertRaises(Exception) as raised:
                    old.run_fragment(runtime)
                self.assertEqual(raised.exception.category, 'MOBILE_NATIVE')
                self.assertEqual(raised.exception.details['metric'], 'root_body_twist_max_abs')
                evidence = runtime.saved[-1]
                self.assertEqual(evidence['status'], 'PARTIAL')
                self.assertIsNone(evidence['source_receipt'])
                diagnostic = evidence['root_link_sleep_state']
                self.assertEqual(diagnostic['original_guard']['root_body_status'], 'FAILED')
                self.assertEqual(diagnostic['original_source_status'], 'PARTIAL')
                self.assertEqual(diagnostic['sleep_state'], result['sleep_state'])
                self.assertTrue(np.array_equal(runtime.sample['root_com_velocity_w'], before['root_com_velocity_w']))
                self.assertNotIn('parking', runtime.trace)
                self.assertNotIn('diagnostic', runtime.trace)  # Old L-to-R port.

    def test_optional_unknown_preserves_writer_and_same_boundary_endpoint(self):
        for query in ('RETURNED', 'EXCEPTION', 'NOT_AVAILABLE'):
            with self.subTest(query=query):
                runtime = fragment(result=outcome(value=None, query=query))
                runtime.sample['root_com_velocity_w'][4] = .00005
                old.run_fragment(runtime)
                evidence = runtime.saved[-1]
                diagnostic = evidence['root_link_sleep_state']
                self.assertEqual(evidence['status'], 'COMPLETE')
                self.assertEqual(diagnostic['original_source_status'], 'COMPLETE')
                self.assertEqual(diagnostic['sleep_state'], 'UNKNOWN')
                self.assertTrue(diagnostic['endpoint_reached'])
                self.assertEqual(diagnostic['stop_reason'], 'DIAGNOSTIC_ENDPOINT')
                self.assertLess(runtime.trace.index('targets'), runtime.trace.index('sleep_query_diagnostic'))
                self.assertLess(runtime.trace.index('sleep_query_diagnostic'), runtime.trace.index('original_writer'))
                self.assertLess(runtime.trace.index('sample_saved'), runtime.trace.index('seal'))
                self.assertNotIn('analysis', runtime.trace)
                self.assertFalse(any(isinstance(x, tuple) and x[0] == 'unexpected_submit' for x in runtime.trace))

    def test_invalid_context_stops_dependent_original_path(self):
        runtime = fragment(result=outcome(context_valid=False))
        with self.assertRaisesRegex(ReferenceFailure, 'original writer was not executed'):
            old.run_fragment(runtime)
        self.assertNotIn('original_writer', runtime.trace)
        self.assertNotIn('parking', runtime.trace)
        self.assertNotIn('analysis', runtime.trace)
        diagnostic = runtime.saved[-1]['root_link_sleep_state']
        self.assertEqual(diagnostic['original_guard']['writer_status'], 'NOT_RUN')
        self.assertEqual(diagnostic['original_source_status'], 'PARTIAL')
        self.assertEqual(diagnostic['sleep_state'], 'UNKNOWN')

    def test_prior_and_later_original_failures_keep_their_actual_disposition(self):
        prior = fragment(earlier_error=ReferenceFailure('SOURCE_INVALID', 'prior geometry failure'))
        with self.assertRaises(ReferenceFailure): old.run_fragment(prior)
        self.assertNotIn('sleep_query_diagnostic', prior.trace)
        self.assertEqual(prior.saved[-1]['root_link_sleep_state']['original_guard']['writer_status'], 'NOT_RUN')
        later = fragment(response_pass=False)
        with self.assertRaises(ReferenceFailure): old.run_fragment(later)
        self.assertEqual(later.saved[-1]['error']['category'], 'TASK_STATION_PLANAR_RESPONSE_FAILED')
        self.assertEqual(later.saved[-1]['status'], 'COMPLETE')
        self.assertEqual(later.saved[-1]['root_link_sleep_state']['original_guard']['writer_status'], 'PASSED')
        self.assertFalse(later.saved[-1]['root_link_sleep_state']['endpoint_reached'])

    def test_no_trigger_continues_to_original_endpoint_analysis(self):
        runtime = fragment(result=outcome(triggered=False)); old.run_fragment(runtime)
        self.assertNotIn('seal', runtime.trace)
        last = fragment(row=1023, result=outcome(triggered=False)); old.run_fragment(last)
        self.assertIn('analysis', last.trace)
        self.assertIn('seal', last.trace)
        diagnostic = last.saved[-1]['root_link_sleep_state']
        self.assertEqual(diagnostic['trigger_status'], 'NOT_REPRODUCED')
        self.assertEqual(diagnostic['sleep_query'], 'NOT_RUN')
        self.assertFalse(diagnostic['endpoint_reached'])


if __name__ == '__main__': unittest.main(verbosity=2)

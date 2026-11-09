"""Short production-runtime ports; no full trajectory or native imports.

Callback fragments explicitly supply an already reached synthetic row. They
exercise scheduling and failure disposition, not historical or physics coverage.
The small live fixture tests actual initialization/profile/adapter forwarding.
"""
from __future__ import annotations

import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))
import test_cr12_task_station_acceleration_diagnostic_runtime as previous
import _cr12_task_station_planar_contract as c
import _cr12_root_body_twist_reread_profile as profile
import _cr12_task_station_parking_observation_profile as old_profile
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime
from _cr12_mobile_native import RootMotionWriter


class Fixture(previous.Fixture):
    def __init__(self, **kwargs):
        with patch.object(previous, 'c', profile):
            super().__init__(**kwargs)


def outcome(*, triggered=True, partial=False):
    return dict(triggered=triggered,
        transaction_status='PARTIAL' if partial else 'COMPLETE' if triggered else 'NOT_RUN',
        context_valid=not partial if triggered else None, original_sample_unchanged=True,
        counts={kind: dict(attempted=int(triggered and not (partial and kind == 'root')), returned=int(triggered and not partial),
            exception=int(partial and kind == 'link')) for kind in ('link', 'root')},
        refs=[dict(event='root_body_twist_reread_begin', journal_sequence=7)] if triggered else [],
        error=dict(type='ValueError', message='synthetic native/context rejection') if partial else None)


def fragment(*, row=919, b=2, result=None, writer_error=None, earlier_error=None,
             response_pass=True, parking_error=None):
    r = object.__new__(TaskStationPlanarRuntime)
    r.contract = profile
    r._reread_profile = r._parking_observation_profile = r._diagnostic_profile = True
    r._reread_cache = r._reread_trigger_clock = r._reread_last_row = None
    r._reread_endpoint = False
    r._reread_original_guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
    r._reread_source_status = 'NOT_RUN'; r._reread_execution_error = None
    r.first_failure = None; r.secondary_errors = []
    r._initial_post = b
    r._complete_samples = b+row-1
    r._partial_samples = 0
    r.protocol_callback_attempts = b+row-1
    r.measurement_rows_attempted = row-1
    r.initialization_callback_attempts = b
    r.preplay_composed_snapshot = {}
    r.trace = []; r.rows = []; r.saved = []
    r._raw_prefix = dict(last_sequence=1)
    r._evidence_seal_status = 'NOT_SEALED'
    r._terminal_raw_recorded = False
    r._acceleration_interval_ref = None
    r._active_acceleration_scope = None
    r._current_native_ref = None
    r._previous_native_ref = dict(event='mounted_native_sample', journal_sequence=1)
    r._acceleration_accumulator = SimpleNamespace(mark_unknown=lambda **kw: r.trace.append('acceleration_unknown'))
    r._guard = lambda: r.trace.append('guard')
    r.clock = lambda: dict(pre_count=b+row, post_count=b+row, completed_time_s=(b+row)*c.H,
                          phase='OUTSIDE_STEP', pending=0)
    r._read = lambda phase: dict(clock=r.clock())
    r._decision = lambda sample: dict(complete_pass=False, consecutive_passes=0)
    pose = np.eye(4)
    sample = dict(clock=[b+row, (b+row)*c.H], root_pose=pose.copy(), body_poses={'agv':pose.copy()},
        root_com_velocity_w=np.array([0., 0., 0., 0., .000149, 0.]), body_com_velocity_w=np.zeros((7, 6)))
    r.sample = sample
    r._previous_valid = dict(clock=[b+row-1, (b+row-1)*c.H])
    r._previous_receipt = {}
    r.baseline = dict(clock=[b, b*c.H])
    r.request = r._request_frozen = dict(scope='FIXTURE_ONLY')
    r.plan = dict(targets_xyzw=np.tile([0., 0., 0., 0., 0., 0., 1.], (903, 1)))
    r.stop_baseline = copy.deepcopy(sample)
    r._original_pair_count = r._source_valid_count = b+row-1
    r.consumption_observations = r.responses = r.target_attempts = r.target_returns = 903
    r._pending_target = None
    r._last_target = dict(consumed=True)
    r.holds = max(0, row-904)
    r.no_submission_qualified_observations = r.no_submission_qualified_pairs = 0
    r._previous_stop_ready = False
    r.measurement_rows_complete = r.measured_intervals = row-1
    r.protocol_callbacks = b+row-1
    r.clocks = {}
    r._endpoint_checked = False
    r._ready_streak = 0
    r.parking = dict(observed_complete=False)
    r._last_response = None
    r.endpoint_metrics = {}
    r._terminal_raw_recorded = False
    r.motion_completed_fact = dict(status='PASS')
    r.handoff = dict(status='NOT_ESTABLISHED', snapshot_ref=None, preview_status='NOT_RUN')
    r._acceleration_scope = lambda sample, row: None
    r._forbidden_writes_zero = lambda: True
    r._receipt = lambda sample: dict(clock=list(sample['clock']), checks=['SYNTHETIC_PORT_FRAGMENT'])
    r._endpoint = lambda *args: dict(synthetic_endpoint=True)
    r._readonly_export = lambda *args: r.trace.append('analysis')
    r._latch_stop_intent = lambda reason: r.trace.append(('stop', reason))
    r._mark = lambda event, **kw: r.trace.append(event)
    r.seal = lambda: r.trace.append('seal')
    r._submit_index = lambda index: r.trace.append(('unexpected_submit', index))
    r._sample_record = lambda evidence: (r.saved.append(copy.deepcopy(evidence)), r.trace.append('sample_saved'))
    def emit(event):
        r._raw_prefix['last_sequence'] += 1
        r.rows.append(copy.deepcopy(event))
        r.trace.append(event['event'])
    r.emit = emit
    def mounted(sample, index):
        r.trace.append('mounted')
        if earlier_error is not None: raise earlier_error
        r._current_native_ref = dict(event='mounted_native_sample', journal_sequence=3, clock=sample['clock'])
        return {}
    r._mounted_checks = mounted
    result = outcome() if result is None else result
    def observe(sample, **kwargs):
        r.trace.append('diagnostic')
        r.observed_arguments = kwargs
        return copy.deepcopy(result)
    r.backend = SimpleNamespace(provider=SimpleNamespace(read=lambda: sample),
        controller_state=lambda: {}, check_passive=lambda sample: r.trace.append('passive') or {},
        capture_drive_targets=lambda *args: r.trace.append('targets') or {},
        observe_root_body_reread=observe, root_body_reread_summary=lambda: copy.deepcopy(result),
        release_root_body_reread_buffers=lambda: r.trace.append('release_buffers'))
    def check_next(actual, reference, **kwargs):
        r.trace.append('original_writer')
        r.writer.check_counts['clock'] += 1
        if writer_error is not None: raise writer_error
        r.writer.check_counts['root_body'] += 1
        return dict(checks_passed=True)
    r.writer = SimpleNamespace(initial=dict(root_pose=pose.copy()), check_counts=dict(root_body=1, clock=1),
                               check_next=check_next)
    def park(sample, evidence, row):
        r.trace.append('parking')
        if parking_error is not None: raise parking_error
        evidence['parking'] = dict(passed=True, sample_qualified=False)
    r._record_parking = park
    r.response_pass = response_pass
    return r


def run_fragment(runtime):
    with (patch.object(c, 'pair_metrics', return_value=dict(passed=True)),
          patch.object(c, 'response_metrics', return_value=dict(passed=runtime.response_pass)),
          patch.object(c, 'endpoint_metrics', return_value=dict(passed=True))):
        runtime.callback(None, c.H, None)


class RereadRuntimeTests(unittest.TestCase):
    def test_explicit_profile_and_old_default_short_actual_ports(self):
        f = Fixture(); self.addCleanup(f.close)
        f.step(); f.step(); f.step()
        r = f.runtime
        self.assertIsNone(r.first_failure, r.first_failure)
        self.assertEqual(r.request['profile'], profile.CANDIDATE)
        self.assertTrue(r._parking_observation_profile and r._diagnostic_profile)
        self.assertEqual(r.summary()['root_body_twist_reread']['trigger_status'], 'NOT_REACHED')
        self.assertFalse(any(x['event'].startswith('root_body_twist_reread_') for x in f.rows))
        self.assertEqual(r.backend.root_body_reread_summary()['transaction_status'], 'NOT_RUN')
        with patch.object(previous, 'c', old_profile):
            old = previous.Fixture()
        self.addCleanup(old.close); old.step()
        self.assertFalse(old.runtime._reread_profile)
        self.assertNotIn('root_body_twist_reread', old.runtime.summary())
        self.assertFalse(any(name in sys.modules for name in ('torch', 'omni.kit', 'isaacsim')))

    def test_scope_uses_fresh_baseline_and_fixed_rows(self):
        for b in (2, 4):
            for row in (0, 902, 903, 919, 1023, 1024):
                with self.subTest(b=b, row=row):
                    r = fragment(row=row, b=b, result=outcome(triggered=False))
                    r._observe_reread(r.sample, row, {})
                    self.assertEqual('diagnostic' in r.trace, 903 <= row <= 1023)
                    if 903 <= row <= 1023:
                        self.assertEqual(r.observed_arguments['baseline_completed'], b)
                        self.assertEqual(r.observed_arguments['relative_row'], row)
                        self.assertEqual(r.sample['clock'][0], b+row)

    def test_completed_diagnostic_preserves_original_source_failure(self):
        r = fragment()
        # Execute the original source method until its unchanged first error;
        # the following model path is deliberately absent and must not run.
        writer = RootMotionWriter.__new__(RootMotionWriter)
        writer.check_counts = dict(identity=0, root_body=0, clock=0)
        writer.maxima = {}
        def original(actual, reference, **kwargs):
            r.trace.append('original_writer')
            return RootMotionWriter._check_spatial(writer, actual)
        writer.initial = dict(root_pose=np.eye(4)); writer.check_next = original
        r.writer = writer
        before = copy.deepcopy(r.sample)
        with self.assertRaises(Exception) as raised: run_fragment(r)
        self.assertEqual(raised.exception.category, 'MOBILE_NATIVE')
        self.assertEqual(raised.exception.details['metric'], 'root_body_twist_max_abs')
        self.assertEqual(r.saved[-1]['status'], 'PARTIAL')
        self.assertIsNone(r.saved[-1]['source_receipt'])
        d = r.saved[-1]['root_body_twist_reread']
        self.assertEqual(d['transaction_status'], 'COMPLETE')
        self.assertEqual(d['original_guard']['root_body_status'], 'FAILED')
        self.assertEqual(d['original_source_status'], 'PARTIAL')
        self.assertNotIn('parking', r.trace)
        self.assertTrue(np.array_equal(r.sample['root_com_velocity_w'], before['root_com_velocity_w']))
        self.assertEqual(r.trace[-1], 'release_buffers')

    def test_partial_diagnostic_never_executes_original_writer(self):
        r = fragment(result=outcome(partial=True))
        with self.assertRaisesRegex(ReferenceFailure, 'writer was not executed'): run_fragment(r)
        self.assertNotIn('original_writer', r.trace)
        d = r.saved[-1]['root_body_twist_reread']
        self.assertEqual(d['original_guard']['root_body_status'], 'NOT_RUN')
        self.assertEqual(d['original_guard']['writer_status'], 'NOT_RUN')
        self.assertEqual(d['transaction_status'], 'PARTIAL')
        self.assertEqual(r.saved[-1]['error']['category'], 'ROOT_BODY_TWIST_REREAD_INCONCLUSIVE')
        self.assertEqual(r.trace[-1], 'release_buffers')

    def test_earlier_independent_hard_failure_prevents_diagnostic(self):
        r = fragment(earlier_error=ReferenceFailure('SOURCE_INVALID', 'prior geometry failure'))
        r._reread_original_guard['root_body_status'] = 'PASSED'  # previous-row state must be reset
        with self.assertRaises(ReferenceFailure): run_fragment(r)
        self.assertNotIn('diagnostic', r.trace)
        self.assertNotIn('original_writer', r.trace)
        self.assertEqual(r.saved[-1]['root_body_twist_reread']['original_guard']['root_body_status'], 'NOT_RUN')
        self.assertEqual(r.trace[-1], 'release_buffers')

    def test_original_complete_source_stops_same_boundary_after_response_and_parking(self):
        r = fragment()
        r.sample['root_com_velocity_w'][4] = .00005  # finite inequality inside the original limit
        run_fragment(r)
        self.assertEqual(r.saved[-1]['status'], 'COMPLETE')
        d = r.saved[-1]['root_body_twist_reread']
        self.assertTrue(d['endpoint_reached'])
        self.assertEqual(d['stop_reason'], 'DIAGNOSTIC_ENDPOINT')
        self.assertEqual(d['original_guard']['writer_status'], 'PASSED')
        self.assertEqual(d['original_source_status'], 'COMPLETE')
        self.assertLess(r.trace.index('targets'), r.trace.index('diagnostic'))
        self.assertLess(r.trace.index('diagnostic'), r.trace.index('original_writer'))
        self.assertLess(r.trace.index('parking'), r.trace.index('sample_saved'))
        self.assertLess(r.trace.index('sample_saved'), r.trace.index('seal'))
        self.assertNotIn('analysis', r.trace)
        self.assertFalse(any(isinstance(x, tuple) and x[0]=='unexpected_submit' for x in r.trace))

    def test_later_response_or_parking_hard_failure_is_not_overwritten(self):
        for mode in ('response', 'parking'):
            with self.subTest(mode=mode):
                r = fragment(response_pass=mode != 'response',
                    parking_error=ReferenceFailure('ORIGINAL_STATION_FAIL', 'station') if mode=='parking' else None)
                with self.assertRaises(ReferenceFailure): run_fragment(r)
                evidence = r.saved[-1]
                self.assertEqual(evidence['status'], 'COMPLETE')
                self.assertEqual(evidence['root_body_twist_reread']['original_guard']['root_body_status'], 'PASSED')
                self.assertFalse(evidence['root_body_twist_reread']['endpoint_reached'])
                self.assertIn(evidence['error']['category'], ('TASK_STATION_PLANAR_RESPONSE_FAILED', 'ORIGINAL_STATION_FAIL'))

    def test_no_trigger_continues_and_fixed_last_row_keeps_original_analysis(self):
        r = fragment(result=outcome(triggered=False)); run_fragment(r)
        self.assertNotIn('seal', r.trace)
        self.assertNotIn('analysis', r.trace)
        last = fragment(row=1023, result=outcome(triggered=False)); run_fragment(last)
        self.assertIn('analysis', last.trace)
        self.assertIn('seal', last.trace)
        self.assertFalse(last._reread_endpoint)
        self.assertEqual(last.saved[-1]['root_body_twist_reread']['trigger_status'], 'NOT_REPRODUCED')


if __name__ == '__main__':
    unittest.main(verbosity=2)

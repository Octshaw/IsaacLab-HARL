"""Small real-port fragments; the one full synthetic route is owned by review Q.

The parking fragments call the production consumer with real numerical metrics,
not a second callback loop. Constructed terminal counters are explicitly unit
inputs and do not claim a physically acquired observation window.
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
import test_cr12_task_station_acceleration_diagnostic_runtime as diagnostic
import _cr12_task_station_planar_contract as base
import _cr12_task_station_parking_observation_profile as c
import _cr12_parking_observation_contract as parking
from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime


class Fixture(diagnostic.Fixture):
    """Original serial callback/provider fixture, explicitly selecting new policy."""
    def __init__(self, **kwargs):
        with patch.object(diagnostic, 'c', c):
            super().__init__(**kwargs)


def sample(row, *, root_twist=None, carrier_twist=None, position_error=0.):
    pose = base.mobile.se2_pose(*base.END_POSE)
    pose[0, 3] += position_error
    return dict(clock=[2+row, (2+row)*base.H], root_pose=pose,
        root_link_velocity_w=np.zeros(6) if root_twist is None else np.asarray(root_twist),
        body_poses=dict(agv=pose.copy()), body_link_velocity_w=np.zeros((7, 6)),
        carrier=dict(pose=pose.copy(), link_velocity_w=np.zeros(6)
            if carrier_twist is None else np.asarray(carrier_twist)))


def parking_fragment(*, observation=True):
    runtime = object.__new__(TaskStationPlanarRuntime)
    runtime._parking_observation_profile = observation
    runtime._pending_target = None
    runtime.target_attempts = runtime.responses = 903
    runtime._last_target = dict(target_index=902, consumed=True)
    runtime.baseline = dict(clock=[2, 2*base.H])
    runtime.parking = parking.initial_state() if observation else dict(passed=False,
        count=0, attempted_count=0, first_clock=None, last_clock=None,
        first_failure=None, status='NOT_ESTABLISHED')
    runtime.rows = []
    runtime._raw_prefix = dict(last_sequence=0)
    def emit(row):
        runtime._raw_prefix['last_sequence'] += 1
        runtime.rows.append(copy.deepcopy(row))
    runtime.emit = emit
    runtime.clock = lambda: {}
    return runtime


def observed_fragment(failed_rows=(903,)):
    runtime = parking_fragment()
    for row in range(903, 1024):
        twist = [.0002, 0., 0., 0., 0., 0.] if row in failed_rows else None
        runtime._record_parking(sample(row, root_twist=twist), {}, row)
    return runtime


def analysis_fragment(operation):
    runtime = observed_fragment()
    runtime._initial_post = 2
    runtime.motion_completed_fact = dict(status='PASS')
    runtime.first_analysis_error = None
    runtime.request = dict(scope='FIXTURE_ONLY')
    runtime._guard = lambda: dict(stage='unit-fragment')
    runtime._capture_context = lambda: dict(clock=[1025, 1025*base.H], owner='unit-fragment')
    state = dict(initial_q=[0.]*6, previous=[0.]*6, generation=0, trust_radians=[.1]*6)
    runtime.backend = SimpleNamespace(model=None, controller_state=lambda: copy.deepcopy(state),
        _readiness_state=state, frozen_targets={},
        parameter_admission=dict(joints=dict(get_dof_limits=[[-1., 1.]]*6)))
    runtime._acceleration_summary = lambda: dict(acceleration_model_consistency='DEVIATION')
    runtime.readonly_handoff = operation
    return runtime


def result(status='CPU_PREVIEW_REJECTED', *, snapshot=True):
    return dict(status='READONLY_ANALYSIS_EXPORTED' if snapshot else 'READONLY_ANALYSIS_BLOCKED',
        snapshot=dict(control_authority='NONE', actual_arm_enable=False) if snapshot else None,
        preview=dict(status=status), actual_arm_enable=False, control_authority='NONE')


class ParkingObservationRuntimeTests(unittest.TestCase):
    def test_explicit_profile_real_first_pair_and_diagnostic_response(self):
        f = Fixture()
        self.addCleanup(f.close)
        f.step(); f.step()
        r = f.runtime
        controller = copy.deepcopy(r.backend.controller_state())
        self.assertEqual(r._initial_post, 2)
        self.assertEqual(r.request['profile'], c.CANDIDATE)
        self.assertEqual(r.parking, parking.initial_state())
        f.disturbances[1] = [.0009, 0., 0., 0., 0., 0.]
        f.step()
        self.assertIsNone(r.first_failure, r.first_failure)
        self.assertEqual((r.responses, r.target_attempts), (1, 2))
        self.assertEqual(r.backend.controller_state(), controller)
        summary = r.summary()
        self.assertEqual(summary['acceleration_diagnostics']['profile'], c.CANDIDATE)
        self.assertEqual(summary['acceleration_diagnostics']['acceleration_model_consistency'], 'DEVIATION')
        self.assertFalse(summary['parking_observation_complete'])
        self.assertFalse(summary['actual_arm_enable'])
        self.assertEqual(summary['control_authority'], 'NONE')
        self.assertIsNone(summary['first_speed_failure'])
        self.assertIsNone(summary['first_execution_failure'])
        self.assertFalse(any(name in sys.modules for name in ('torch', 'omni.kit', 'isaacsim')))

    def test_fresh_pair_still_stops_before_record_scope_or_target(self):
        f = Fixture()
        self.addCleanup(f.close)
        f.step(); f.step([.0009, 0., 0., 0., 0., 0.])
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.target_attempts, 0)
        self.assertFalse(any(row['event'] == 'task_station_planar_acceleration_interval' for row in f.rows))

    def test_speed_disposition_preserves_fixed_observations_and_sticky_qualification(self):
        cases = ((903,), tuple(range(903, 1024)), (930, 960), (), (1023,))
        for failures in cases:
            with self.subTest(failures=failures[:3], size=len(failures)):
                r = observed_fragment(failures)
                self.assertEqual(r.parking['observed_count'], 121)
                self.assertEqual(r.parking['attempted_count'], 121)
                self.assertEqual(r.parking['qualified_count'], 121-len(failures))
                self.assertEqual(r.parking['count'], 121-len(failures))
                self.assertEqual(r.parking['last_observed_clock'], sample(1023)['clock'])
                self.assertEqual(r.parking['last_clock'], sample(1023)['clock'])
                self.assertTrue(r.parking['observed_complete'])
                self.assertEqual(r.parking['passed'], not failures)
                self.assertEqual(len(r.rows), 121)
                self.assertIsNone(r.parking['first_hard_failure'])
                if failures:
                    self.assertEqual(r.parking['first_speed_failure']['row'], failures[0])
                with self.assertRaises(Exception):
                    r._record_parking(sample(1024), {}, 1024)
                self.assertEqual(len(r.rows), 121)

    def test_each_original_speed_predicate_has_only_qualification_effect(self):
        for object_name in ('root', 'carrier'):
            for axis in (0, 3):
                with self.subTest(object_name=object_name, axis=axis):
                    r = parking_fragment()
                    twist = np.zeros(6); twist[axis] = .0002
                    current = sample(903, **{object_name+'_twist': twist})
                    r._record_parking(current, {}, 903)
                    fact = r.rows[-1]['evidence']
                    self.assertTrue(fact['passed'])
                    self.assertFalse(fact['sample_qualified'])
                    self.assertEqual(len(fact['speed_failures']), 1)
                    self.assertEqual((r.parking['observed_count'], r.parking['count']), (1, 0))

    def test_old_default_first_speed_failure_still_stops(self):
        r = parking_fragment(observation=False)
        with self.assertRaisesRegex(Exception, 'Fixed parking sample rejected'):
            r._record_parking(sample(903, root_twist=[.0002, 0., 0., 0., 0., 0.]), {}, 903)
        self.assertEqual((r.parking['attempted_count'], r.parking['count']), (1, 0))
        with self.assertRaisesRegex(Exception, 'uninterrupted prefix'):
            r._record_parking(sample(904), {}, 904)

    def test_observation_cannot_skip_duplicate_reorder_or_have_pending_target(self):
        for mutation in ('skip', 'duplicate', 'wrong_clock', 'pending', 'not_consumed', 'repeat_submission'):
            with self.subTest(mutation=mutation):
                r = parking_fragment()
                r._record_parking(sample(903), {}, 903)
                current, row = sample(904), 904
                if mutation == 'skip': current, row = sample(905), 905
                elif mutation == 'duplicate': current, row = sample(903), 903
                elif mutation == 'wrong_clock': current['clock'][1] += base.H
                elif mutation == 'pending': r._pending_target = 902
                elif mutation == 'not_consumed': r._last_target['consumed'] = False
                elif mutation == 'repeat_submission': r.target_attempts += 1
                with self.assertRaises(Exception): r._record_parking(current, {}, row)
                self.assertFalse(r.parking['observed_complete'])

    def test_coincident_station_hard_failure_is_saved_and_stops(self):
        r = parking_fragment()
        current = sample(903, root_twist=[.0002, 0., 0., 0., 0., 0.], position_error=.00051)
        with self.assertRaisesRegex(Exception, 'hard predicate failed'):
            r._record_parking(current, {}, 903)
        self.assertEqual((r.parking['attempted_count'], r.parking['observed_count']), (1, 0))
        self.assertIsNotNone(r.parking['first_hard_failure'])
        self.assertIsNotNone(r.parking['first_speed_failure'])
        self.assertEqual(len(r.rows), 1)

    def test_readonly_analysis_independent_of_park_and_preview_result(self):
        for status, snapshot in (('CPU_PREVIEW_ACCEPTED', True), ('CPU_PREVIEW_REJECTED', True),
                ('CPU_PREVIEW_MISSING_INPUT', True), ('CPU_PREVIEW_MISSING_INPUT', False)):
            with self.subTest(status=status, snapshot=snapshot):
                seen = []
                def operation(current, **kwargs):
                    seen.append(copy.deepcopy(kwargs))
                    value = result(status, snapshot=snapshot)
                    if status == 'CPU_PREVIEW_REJECTED':
                        value['preview']['error'] = dict(type='PoseCheckError', message='Numerical rejection')
                    return value
                r = analysis_fragment(operation)
                before = copy.deepcopy(r.parking)
                evidence = dict(drive_targets={}, source_receipt={})
                r._readonly_export(sample(1023), evidence)
                self.assertFalse(seen[0]['parking']['passed'])
                self.assertTrue(seen[0]['parking']['observed_complete'])
                self.assertEqual(r.parking, before)
                self.assertEqual(r.handoff['preview_status'], status)
                self.assertEqual(r.handoff['snapshot_ref'] is not None, snapshot)
                self.assertIsNotNone(r.handoff['analysis_ref'])
                self.assertEqual(evidence['handoff'], r.handoff)
                self.assertIsNone(r.first_analysis_error)

    def test_analysis_error_separate_but_source_controller_and_persistence_still_hard(self):
        def preview_error(*args, **kwargs):
            value = result('CPU_PREVIEW_ERROR')
            value['preview']['error'] = dict(type='ValueError', message='Preview implementation failed')
            return value
        r = analysis_fragment(preview_error)
        r._readonly_export(sample(1023), dict(drive_targets={}, source_receipt={}))
        self.assertEqual(r.handoff['preview_status'], 'CPU_PREVIEW_ERROR')
        self.assertIsNotNone(r.handoff['snapshot_ref'])
        self.assertEqual(r.first_analysis_error['raw_ref'], r.handoff['analysis_ref'])
        def bad_analysis(*args, **kwargs): raise ValueError('preview implementation failed')
        r = analysis_fragment(bad_analysis)
        r._readonly_export(sample(1023), dict(drive_targets={}, source_receipt={}))
        self.assertEqual(r.handoff['status'], 'READONLY_ANALYSIS_ERROR')
        self.assertEqual(r.rows[-1]['event'], 'task_station_planar_analysis_failure')
        self.assertEqual(r.first_analysis_error['raw_ref'], r.handoff['error_ref'])
        self.assertTrue(r.parking['observed_complete'])
        class SourceError(ValueError): category = 'READONLY_ANALYSIS_SOURCE_INVALID'
        def source_error(*args, **kwargs): raise SourceError('identity invalid')
        r = analysis_fragment(source_error)
        with self.assertRaises(SourceError):
            r._readonly_export(sample(1023), dict(drive_targets={}, source_receipt={}))
        self.assertIsNone(r.first_analysis_error)
        r = analysis_fragment(lambda *args, **kwargs: result())
        r.emit = lambda row: (_ for _ in ()).throw(OSError('durability failed'))
        with self.assertRaises(OSError):
            r._readonly_export(sample(1023), dict(drive_targets={}, source_receipt={}))
        r = analysis_fragment(lambda *args, **kwargs: result())
        def mutation(*args, **kwargs):
            r.backend.controller_state = lambda: dict(generation=1)
            return result()
        r.readonly_handoff = mutation
        with self.assertRaisesRegex(Exception, 'changed owner or runtime controller'):
            r._readonly_export(sample(1023), dict(drive_targets={}, source_receipt={}))

    def test_completion_requires_whole_source_window_not_park_or_analysis_success(self):
        r = observed_fragment()
        r._initial_post = 2
        r.measurement_rows_complete = r.measured_intervals = 1023
        r.target_returns = r.consumption_observations = 903
        r.holds = 120; r.central_rows_passed = 4; r.target_exceptions = 0
        r.motion_completed_fact = dict(status='PASS')
        r._endpoint_checked = r.initialization_boundary_reached = True
        r._durable_samples = r._complete_samples = 1025; r._partial_samples = 0
        r._forbidden_writes_zero = lambda: True
        r.first_failure = None; r._evidence_seal_status = 'NOT_SEALED'
        r.handoff = dict(snapshot_ref=None, preview_status='NOT_RUN')
        self.assertFalse(r.parking['passed'])
        self.assertTrue(r._complete())
        for name, wrong in (('holds', 119), ('target_returns', 902), ('_partial_samples', 1),
                ('_endpoint_checked', False), ('first_failure', dict(category='SOURCE_INVALID')),
                ('_evidence_seal_status', 'EVIDENCE_SEAL_INCOMPLETE')):
            original = getattr(r, name); setattr(r, name, wrong)
            self.assertFalse(r._complete(), name)
            setattr(r, name, original)
        r.parking['observed_complete'] = False
        self.assertFalse(r._complete())


if __name__ == '__main__':
    unittest.main(verbosity=2)

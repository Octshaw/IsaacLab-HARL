"""Diagnostic disposition on the real serial callback ports; CPU dynamics only."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))
import test_cr12_task_station_planar_runtime as previous
import _cr12_task_station_planar_contract as base
import _cr12_task_station_acceleration_diagnostic_profile as c
import _cr12_acceleration_diagnostic_contract as acceleration
from _cr12_task_station_planar_handoff import make_fixture_request, validate_request, HandoffError


class Fixture(previous.Fixture):
    """Reuse all existing native-shaped providers and the one callback loop."""
    def __init__(self, **kwargs):
        self.disturbances = {}
        with patch.object(previous, 'c', c):
            super().__init__(**kwargs)

    def step(self, twist=None, *, inside=False):
        runtime = self.runtime
        row = 0 if runtime._initial_post is None else runtime._post+1-runtime._initial_post
        delta = self.disturbances.get(row)
        if delta is None:
            return super().step(twist, inside=inside)
        original = self.ports.fx.state
        def disturbed(pose, velocity):
            return original(pose, np.asarray(velocity)+np.asarray(delta))
        with patch.object(self.ports.fx, 'state', side_effect=disturbed):
            return super().step(twist, inside=inside)


class DiagnosticRuntimeTests(unittest.TestCase):
    def fixture(self, **kwargs):
        result = Fixture(**kwargs)
        self.addCleanup(result.close)
        return result

    def observations(self, fixture):
        return [r for r in fixture.rows if r['event'] == 'task_station_planar_acceleration_interval']

    def test_profile_defaults_fresh_and_first_measurement_scope(self):
        f = self.fixture()
        f.step(); f.step()
        self.assertEqual(f.runtime._initial_post, 2)
        self.assertEqual(self.observations(f), [])
        self.assertEqual(f.runtime.request['profile'], c.CANDIDATE)
        fresh = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample'][-1]
        self.assertEqual(fresh['source_receipt']['acceleration']['policy'], acceleration.STOP_ON_MODEL_BUDGET)
        f.disturbances[1] = np.array([.0009, 0., 0., 0., 0., 0.])
        f.step()
        r = f.runtime
        self.assertIsNone(r.first_failure, r.first_failure)
        self.assertFalse(r.writer.poisoned)
        self.assertEqual((r.responses, r.target_attempts), (1, 2))
        rows = self.observations(f)
        self.assertEqual(len(rows), 1)
        fact = rows[0]['observation']
        self.assertEqual((fact['row'], fact['phase']), (1, 'P0_CONSUMPTION'))
        self.assertEqual(len(fact['events']), 1)
        self.assertGreater(fact['events'][0]['value'], .1+.0012)
        evidence = [x['evidence'] for x in f.rows if x['event'] == 'mounted_drive_evidence_sample'][-1]
        self.assertEqual(evidence['status'], 'COMPLETE')
        self.assertTrue(evidence['original_motion']['checks_passed'])
        self.assertTrue(evidence['response']['passed'])
        response = next(x for x in f.rows if x['event'] == 'task_station_planar_response')
        self.assertEqual(response['source_receipt'], evidence['source_receipt'])
        self.assertEqual(response['acceleration_interval_ref'], evidence['acceleration_interval_ref'])
        self.assertEqual(evidence['source_receipt']['acceleration']['interval_ref']['journal_sequence'], rows[0]['journal_sequence'])
        self.assertIn('NOT_ASSERTED_WITHIN_BUDGET', evidence['source_receipt']['acceleration']['disposition'])
        self.assertEqual(r.summary()['acceleration_diagnostics']['acceleration_model_consistency'], 'DEVIATION')
        self.assertIsNone(r.summary()['first_execution_failure'])
        self.assertEqual(base.profile_manifest()['schema'], base.CANDIDATE)
        self.assertNotIn('acceleration_diagnostics', base.profile_manifest())
        self.assertNotEqual(c.contract_sha256(), base.contract_sha256())
        self.assertFalse(any(name in sys.modules for name in ('torch', 'omni.kit', 'isaacsim')))

    def test_new_fresh_and_old_default_still_stop_without_diagnostic_authority(self):
        f = self.fixture()
        f.step(); f.step([.0009, 0., 0., 0., 0., 0.])
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.target_attempts, 0)
        self.assertEqual(self.observations(f), [])
        old = previous.Fixture()
        self.addCleanup(old.close)
        old.step(); old.step(); old.step([.0009, 0., 0., 0., 0., 0.])
        self.assertIsNotNone(old.runtime.first_failure)
        self.assertEqual(old.runtime.target_attempts, 1)
        self.assertNotIn('acceleration_diagnostics', old.runtime.summary())

    def test_both_axes_sticky_recovery_and_duplicate_fact(self):
        f = self.fixture()
        f.step()
        f.step([-.00045, 0., 0., 0., 0., -.0013])
        self.assertEqual(f.runtime._initial_post, 2, f.runtime.first_failure)
        f.step([.00045, 0., 0., 0., 0., .0013])
        self.assertIsNone(f.runtime.first_failure, f.runtime.first_failure)
        observation = self.observations(f)[0]['observation']
        self.assertEqual({e['axis'] for e in observation['events']}, {'linear', 'angular'})
        count = len(f.rows)
        ref = f.runtime._record_acceleration(copy.deepcopy(observation))
        self.assertEqual(len(f.rows), count)
        self.assertEqual(ref['row'], 1)
        f.step()
        summary = f.runtime.summary()['acceleration_diagnostics']
        self.assertEqual(summary['event_count'], 2)
        self.assertEqual(summary['observed_interval_count'], 2)
        self.assertEqual(summary['acceleration_model_consistency'], 'DEVIATION')
        self.assertEqual(f.runtime.secondary_errors, [])

    def test_diagnostic_fact_survives_later_fd_hard_failure_as_partial(self):
        f = self.fixture()
        f.step(); f.step()
        f.step([.002, 0., 0., 0., 0., 0.])
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.target_attempts, 1)
        self.assertEqual(f.runtime.responses, 0)
        rows = self.observations(f)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]['observation']['events']), 1)
        sample = [r['evidence'] for r in f.rows if r['event'] == 'mounted_drive_evidence_sample'][-1]
        self.assertEqual(sample['status'], 'PARTIAL')
        self.assertIsNone(sample['source_receipt'])
        self.assertEqual(sample['acceleration_interval_ref']['journal_sequence'], rows[0]['journal_sequence'])
        self.assertIn('fd_linear', str(f.runtime.first_failure))
        self.assertIsNotNone(f.runtime.summary()['first_model_deviation'])
        self.assertIsNotNone(f.runtime.summary()['first_execution_failure'])
        saved = len(rows)
        f.step()
        self.assertEqual(len(self.observations(f)), saved)

    def test_durable_diagnostic_failure_never_qualifies_or_submits_next(self):
        f = self.fixture()
        f.step(); f.step()
        original = f.runtime._journal
        def broken(row):
            if row['event'] == 'task_station_planar_acceleration_interval':
                raise OSError('CPU diagnostic durable write failure')
            return original(row)
        f.runtime._journal = broken
        f.step([.0009, 0., 0., 0., 0., 0.])
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.responses, 0)
        self.assertEqual(f.runtime.target_attempts, 1)
        self.assertEqual(f.runtime._evidence_seal_status, 'EVIDENCE_SEAL_INCOMPLETE')
        self.assertIsNone(f.runtime._seq_owner)
        self.assertIsNotNone(f.runtime.summary()['first_model_deviation'])
        self.assertIsNone(f.runtime.summary()['first_model_deviation']['raw_ref'])

    def test_request_binding_and_summary_remain_small_and_readonly(self):
        f = self.fixture()
        f.step(); f.step(); f.step()
        request = make_fixture_request(f.runtime.backend.model, 'another_attempt', profile=c.CANDIDATE)
        validate_request(request, f.runtime.backend.model)
        request['profile'] = 'UNKNOWN'
        with self.assertRaises(HandoffError): validate_request(request, f.runtime.backend.model)
        with (patch.object(f.runtime.backend, 'summary', side_effect=AssertionError('native/history revisit')),
              patch.object(f.runtime, '_evidence_prefix', side_effect=AssertionError('journal revisit'))):
            summary = f.runtime.summary()
        self.assertLess(len(json.dumps(summary)), 1024*1024)
        self.assertNotIn('targets_xyzw', json.dumps(summary))
        self.assertEqual(summary['acceleration_diagnostics']['event_count'], 0)

    def test_response_decision_write_failure_has_no_qualified_consumption(self):
        f = self.fixture()
        f.step(); f.step()
        original = f.runtime._journal
        def broken(row):
            if row['event'] == 'task_station_planar_response':
                raise OSError('CPU required response decision write failure')
            return original(row)
        f.runtime._journal = broken
        f.step([.0009, 0., 0., 0., 0., 0.])
        self.assertEqual(len(self.observations(f)), 1)
        self.assertEqual(f.runtime.responses, 0)
        self.assertEqual(f.runtime.target_attempts, 1)
        self.assertEqual(f.runtime._pending_target, 0)
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime._evidence_seal_status, 'EVIDENCE_SEAL_INCOMPLETE')

    def test_complete_route_parking_and_real_readonly_handoff_with_deviation(self):
        # Root's combined suite runs this sole long path once. Short tests above
        # isolate the new disposition and error ports without repeating it.
        f = self.fixture()
        f.disturbances[450] = np.array([.0009, 0., 0., 0., 0., 0.])
        f.finish()
        r = f.runtime
        summary = r.summary()
        self.assertIsNone(r.first_failure, r.first_failure)
        self.assertEqual(summary['status'], c.PASS)
        self.assertTrue(summary['limited_task_station_planar_protocol_pass'])
        self.assertTrue(r.parking['passed'])
        self.assertEqual((r.responses, r.holds, r.parking['count']), (903, 120, 121))
        diagnostics = summary['acceleration_diagnostics']
        self.assertEqual(diagnostics['durable_interval_count'], 1023)
        self.assertEqual(diagnostics['acceleration_model_consistency'], 'DEVIATION')
        self.assertGreaterEqual(diagnostics['event_count'], 1)
        observations = self.observations(f)
        self.assertEqual([o['observation']['row'] for o in observations], list(range(1, 1024)))
        for row in (1, 901, 902, 903, 904, 1023):
            self.assertEqual(observations[row-1]['observation']['phase'], acceleration.phase_for_row(row))
        handoff = next(x['evidence'] for x in f.rows if x['event'] == 'task_station_planar_handoff')
        self.assertEqual(handoff['snapshot']['acceleration_diagnostics'], diagnostics)
        self.assertFalse(handoff['actual_arm_enable'])
        self.assertIsNone(summary['first_execution_failure'])
        self.assertEqual(r.backend.controller.generation, 0)
        self.assertIsNone(r.backend.q_ref)


if __name__ == '__main__':
    unittest.main(verbosity=2)

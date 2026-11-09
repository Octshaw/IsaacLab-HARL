"""Sparse scheduled query ports; synthetic CPU packets, no native modules."""
from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'scripts/environments'), str(Path(__file__).parent)]
import test_cr12_root_link_sleep_state_capture as old
import _cr12_sleep_off_observation as scheduled
from _cr12_root_body_twist_reread import diagnostic_snapshot


def pure_fixture(row=919, *, difference=0., answer=False):
    first, scope, ports, events = old.pure_fixture()
    completed = row+2
    context = old.context(completed)
    scope.update(profile=scheduled.PROFILE, relative_row=row, context=context)
    root = np.zeros((1, 6), np.float32); root[0, 4] = difference
    for kind, array in (('root', root), ('link', np.zeros((1, 7, 6), np.float32))):
        first[kind].update(value=array, packet=diagnostic_snapshot(array)[1],
            before_clock=[completed, completed*old.NATIVE_DT], after_clock=[completed, completed*old.NATIVE_DT])
    ports['sample'].update(clock=[completed, completed*old.NATIVE_DT],
        root_com_velocity_w=root[0].astype(np.float64), body_com_velocity_w=first['link']['value'][0].astype(np.float64))
    ports.update(context_now=lambda:copy.deepcopy(context), query_sleep=lambda *_:answer)
    return first, scope, ports, events


def adapter_fixture(row=919, *, difference=0.):
    f = old.Fixture(); previous = f.adapter
    f.adapter = old.TaskStationPlanarNumpyAdapter(f.sim, f.carrier, info=f.fx.info, model=f.fx.model,
        expected_bodies=old.APPROVED_BODIES, usd_bodies=f.usd_bodies, configuration=f.configuration,
        selected_pd=old.PD, ground_path=previous.ground_path, clock=f.fx.clock, guard=f.guard,
        record=lambda event:f.rows.append(copy.deepcopy(event)))
    f.fx.tick = row+2; f.fx.time = f.fx.tick*old.NATIVE_DT
    f.art.values['get_root_velocities'][:] = 0
    f.art.values['get_root_velocities'][0, 4] = difference
    f.art.values['get_link_velocities'][:] = 0
    f.sleep_calls = []
    f.adapter.enable_sleep_off_observations(profile=scheduled.PROFILE, attempt_id='SYNTHETIC_ONLY',
        query_sleep=lambda *args:f.sleep_calls.append(args) or False,
        encode_body_path=lambda path:123456, context_now=lambda:old.context(f.fx.tick),
        event_ref=lambda event:dict(event=event, journal_sequence=len(f.rows)))
    return f, f.adapter.initialize()['first_sample']


class SleepOffCaptureTests(unittest.TestCase):
    def test_fixed_equal_packets_query_and_first_hard_error_deduplicate_at_three(self):
        schedule = scheduled.SleepOffObservations()
        selected = []
        for row, difference in ((918, 1e-7), (919, 0.), (950, .0002), (950, .0002), (951, .0003), (1023, 0.)):
            first, scope, ports, events = pure_fixture(row, difference=difference)
            result = schedule.observe(first, scope, **ports)
            if result['triggered']:
                selected.append(row)
                self.assertEqual(result['sleep_state'], 'API_REPORTED_FALSE')
                self.assertTrue(events[0]['event'].endswith('_begin'))
                self.assertEqual(events[2]['event'], scheduled.EVENT_PREFIX+'attempt')
            else:
                self.assertEqual(events, [])
        self.assertEqual(selected, [919, 950, 1023])
        summary = schedule.summary()
        self.assertEqual(summary['total_counts'], dict(attempted=3, returned=3, exception=0))
        self.assertEqual(summary['fixed_rows_observed'], [919, 1023])
        self.assertEqual(summary['missing_fixed_rows'], [])
        self.assertEqual(summary['comparison_summary']['observed_rows'], 5)
        self.assertEqual(summary['comparison_summary']['first_exact_inequality']['row'], 918)
        self.assertEqual(summary['comparison_summary']['first_original_threshold_exceeded']['row'], 950)
        self.assertEqual(summary['comparison_summary']['first_all_links_zero']['L0'], [[0.]*6]*7)

    def test_original_hard_failure_before_919_is_only_early_query_exception(self):
        schedule = scheduled.SleepOffObservations()
        for row, difference, selected in ((903, 1e-7, False), (910, .00015, True)):
            first, scope, ports, events = pure_fixture(row, difference=difference)
            result = schedule.observe(first, scope, **ports)
            self.assertEqual(result['triggered'], selected)
        self.assertEqual(result['observation_reason'], 'ORIGINAL_ROOT_BODY_THRESHOLD_EXCEEDED')
        coincident = scheduled.SleepOffObservations()
        first, scope, ports, _ = pure_fixture(919, difference=.00015)
        result = coincident.observe(first, scope, **ports)
        self.assertEqual(result['observation_reason'], 'FIXED_ROW')
        self.assertTrue(result['scope']['original_threshold_exceeded'])
        self.assertEqual(coincident.summary()['total_counts']['attempted'], 1)

    def test_true_false_unknown_and_ordinary_exception_do_not_change_guard_or_sample(self):
        for answer in (True, False, None, 0, np.bool_(False), 'false'):
            with self.subTest(answer=str(answer)):
                first, scope, ports, events = pure_fixture(answer=answer)
                digest = old.probe.sample_digest(ports['sample'])
                result = scheduled.SleepOffObservations().observe(first, scope, **ports)
                self.assertTrue(result['original_guard_allowed'])
                self.assertEqual(old.probe.sample_digest(ports['sample']), digest)
                expected = 'API_REPORTED_TRUE' if answer is True else 'API_REPORTED_FALSE' if answer is False else 'UNKNOWN'
                self.assertEqual(result['sleep_state'], expected)
        first, scope, ports, _ = pure_fixture()
        def failure(*args): raise RuntimeError('ordinary query exception')
        ports['query_sleep'] = failure
        result = scheduled.SleepOffObservations().observe(first, scope, **ports)
        self.assertEqual(result['sleep_query'], 'EXCEPTION')
        self.assertTrue(result['original_guard_allowed'])

    def test_real_adapter_ports_two_fixed_rows_and_counts_leave_original_getters_untouched(self):
        fixture, sample = adapter_fixture(); adapter = fixture.adapter
        self.assertIs(adapter.provider.read(), sample)  # Consume the initialization capture.
        for row in (919, 1023):
            if row != 919:
                fixture.fx.tick = row+2; fixture.fx.time = fixture.fx.tick*old.NATIVE_DT
                sample = adapter.provider.capture_post_physics()
            before = dict(calls=list(fixture.art.calls), getters=copy.deepcopy(adapter.getter_packets),
                sync=fixture.sim.sync_calls, counts=copy.deepcopy(adapter.provider.getter_counts))
            result = adapter.observe_sleep_off(sample, relative_row=row, baseline_completed=2,
                native_sample_ref=dict(event='mounted_native_sample', journal_sequence=len(fixture.rows)))
            self.assertTrue(result['triggered'])
            self.assertEqual(result['native_counts'], dict(attempted=1, returned=1, exception=0))
            self.assertEqual(fixture.art.calls, before['calls'])
            self.assertEqual(adapter.getter_packets, before['getters'])
            self.assertEqual(fixture.sim.sync_calls, before['sync'])
            self.assertEqual(adapter.provider.getter_counts, before['counts'])
            self.assertFalse(adapter.sleep_state_summary()['enabled'])
            self.assertIsNone(adapter._root_body_reread)
        self.assertEqual(len(fixture.sleep_calls), 2)
        self.assertEqual(adapter.sleep_off_observations_summary()['total_native_counts']['attempted'], 2)
        self.assertEqual(adapter.observe_sleep_off(sample, relative_row=1023, baseline_completed=2)['reason'], 'ROW_ALREADY_OBSERVED')
        self.assertEqual(len(fixture.sleep_calls), 2)

    def test_invalid_context_and_persistence_still_stop_only_dependent_path(self):
        for mode in ('context', 'persistence'):
            with self.subTest(mode=mode):
                first, scope, ports, _ = pure_fixture()
                if mode == 'context':
                    def query(*args):
                        scope['context']['owner']['owner_token'] += 1
                        return False
                    ports.update(query_sleep=query, context_now=lambda:copy.deepcopy(scope['context']))
                else:
                    def save(row): raise OSError('durability failed')
                    ports['durable_save'] = save
                schedule = scheduled.SleepOffObservations()
                result = schedule.observe(first, scope, **ports)
                self.assertFalse(result['original_guard_allowed'])
                self.assertEqual(schedule.observe(first, scope, **ports)['reason'], 'ROW_ALREADY_OBSERVED')

    def test_old_one_query_keeps_exact_difference_selection_and_single_use(self):
        first, scope, ports, _ = pure_fixture()
        scope['profile'] = old.probe.PROFILE
        previous = old.probe.RootLinkSleepState()
        self.assertFalse(previous.observe(first, scope, **ports)['triggered'])
        first['root']['value'][0, 4] = np.float32(1e-7)
        self.assertTrue(previous.observe(first, scope, **ports)['triggered'])
        self.assertEqual(previous.observe(first, scope, **ports)['reason'], 'ALREADY_USED')


if __name__ == '__main__': unittest.main(verbosity=2)

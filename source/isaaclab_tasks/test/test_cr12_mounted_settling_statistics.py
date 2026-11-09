"""Adversarial finite-window statistics; no simulator imports or physics."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts/environments'))
from _cr12_mounted_drive_contract import H
from _cr12_mounted_settling_statistics import readiness_statistics


def rows(values):
    return [dict(clock=[index, index*H], linear_speed_mps=0. if value else .0002,
        angular_speed_rps=0., other_admission_pass=True) for index, value in enumerate(values, 1)]


class SettlingStatisticsTests(unittest.TestCase):
    def test_all_false_complete_is_valid_diagnostic_without_pair(self):
        result = readiness_statistics(rows([False]*60))
        self.assertTrue(result['window_complete'])
        self.assertEqual(result['ready_sample_count'], 0)
        self.assertIsNone(result['first_pair'])
        self.assertEqual(result['readiness_pair_status'], 'NOT_OBSERVED')
        self.assertIsNone(result['trailing_ready_run'])
        self.assertEqual(result['longest_ready_runs'], [])
        self.assertFalse(result['motion_qualification'])
        self.assertTrue(result['milestone_stop_required'])

    def test_first_pair_59_60_spans_one_interval_not_half_second(self):
        result = readiness_statistics(rows([False]*58+[True]*2))
        self.assertEqual((result['first_pair']['pair_start'], result['first_pair']['pair_confirmed']), (59, 60))
        self.assertEqual(result['first_pair']['confirmation_span_s'], H)
        self.assertEqual(result['trailing_ready_run']['span_s'], H)
        self.assertEqual(result['trailing_ready_run']['sample_count'], 2)
        self.assertEqual(result['planned_from_play_to_end_s'], 60*H)
        self.assertEqual(result['planned_first_to_last_span_s'], 59*H)
        self.assertEqual(result['continuity_to_window_end'], 'TRUE')

    def test_early_pair_relapse_multiple_false_samples_then_tail_recovery(self):
        result = readiness_statistics(rows([True]*3+[False]*2+[True]+[False]+[True]*53))
        relapse = result['relapse_after_first_pair']
        self.assertEqual(result['first_pair']['pair_confirmed'], 2)
        self.assertEqual(relapse['first_relapse']['index'], 4)
        self.assertEqual(relapse['first_relapse']['failed_subitems'], ['linear_speed'])
        self.assertEqual((relapse['relapse_sample_count'], relapse['relapse_episode_count']), (3, 2))
        self.assertTrue(relapse['subsequent_ready_pair_observed'])
        self.assertEqual(result['continuity_to_window_end'], 'FALSE')
        self.assertEqual(result['trailing_ready_run']['sample_count'], 53)
        self.assertEqual(result['trailing_ready_run']['span_s'], 52*H)

    def test_tied_longest_runs_and_empty_tail(self):
        result = readiness_statistics(rows([True, True, False, True, True]+[False]*55))
        self.assertEqual([(run['start_index'], run['end_index']) for run in result['longest_ready_runs']], [(1, 2), (4, 5)])
        self.assertIsNone(result['trailing_ready_run'])
        self.assertEqual(result['longest_ready_sample_count'], 2)

    def test_isolated_passes_never_form_pair_and_zero_span(self):
        result = readiness_statistics(rows([True, False]*30))
        self.assertIsNone(result['first_pair'])
        self.assertEqual(result['ready_sample_count'], 30)
        self.assertEqual(result['ready_ratio_in_valid_prefix'], .5)
        self.assertTrue(all(run['span_s'] == 0 and run['sample_count'] == 1 for run in result['ready_runs']))

    def test_missing_field_skip_and_hard_failure_end_prefix_without_future_claims(self):
        for mutation in ('missing_speed', 'missing_admission', 'hard_failure', 'skip', 'bad_time', 'nonfinite'):
            with self.subTest(mutation=mutation):
                values = rows([True]*60)
                if mutation == 'missing_speed': values[5].pop('angular_speed_rps')
                elif mutation == 'missing_admission': values[5].pop('other_admission_pass')
                elif mutation == 'hard_failure': values[5]['other_admission_pass'] = False
                elif mutation == 'skip': values[5]['clock'] = [7, 7*H]
                elif mutation == 'bad_time': values[5]['clock'][1] += 1e-8
                else: values[5]['linear_speed_mps'] = float('nan')
                result = readiness_statistics(values)
                self.assertEqual(result['valid_prefix_sample_count'], 5)
                self.assertFalse(result['window_complete'])
                self.assertIsNone(result['trailing_ready_run'])
                self.assertEqual(result['valid_prefix_trailing_ready_run']['sample_count'], 5)
                self.assertEqual(result['continuity_to_window_end'], 'UNKNOWN')
                self.assertEqual(result['relapse_after_first_pair']['status'], 'UNKNOWN')
                self.assertTrue(result['relapse_after_first_pair']['absence_after_prefix_not_proven'])

    def test_incomplete_prefix_without_pair_is_unknown_and_endpoint_failure_stays_truncated(self):
        result = readiness_statistics(rows([False]*10))
        self.assertEqual(result['readiness_pair_status'], 'UNKNOWN')
        self.assertEqual(result['continuity_to_window_end'], 'UNKNOWN')
        result = readiness_statistics(rows([True]*60), window_complete=False, truncation_reason='endpoint failure')
        self.assertTrue(result['coverage_complete'])
        self.assertFalse(result['window_complete'])
        self.assertIsNone(result['trailing_ready_run'])
        self.assertEqual(result['truncation_reason'], 'endpoint failure')

    def test_recompute_original_predicate_ignores_supplied_green_boolean(self):
        values = rows([True]*60)
        values[3].update(linear_speed_mps=.00010000001, angular_speed_rps=.00010000001, complete_pass=True)
        result = readiness_statistics(values)
        self.assertEqual(result['ready_sample_count'], 59)
        self.assertEqual(result['relapse_after_first_pair']['first_relapse']['failed_subitems'], ['linear_speed', 'angular_speed'])
        self.assertEqual(result['continuity_to_window_end'], 'FALSE')

    def test_clock_arithmetic_one_through_sixty_four_is_exact_without_fitting(self):
        accumulated = 0.
        for index in range(1, 65):
            accumulated += H
            self.assertEqual(accumulated, index*H)
            self.assertLessEqual(abs(accumulated-index*H), 1e-12)
        result = readiness_statistics(rows([True]*60))
        self.assertEqual(result['longest_ready_runs'][0]['span_s'], 59*H)


if __name__ == '__main__': unittest.main()

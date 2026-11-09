"""Offline arithmetic and synthetic evidence tests; no App or native runtime."""
import copy
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_transport_hold_analysis as analysis


def records(count=3):
    pose = [0., 0., .053, 1., 0., 0., 0.]
    initial = dict(clock=[2, 2/120], q=[0.]*6, dq=[0.]*6, q_cmd=[0.]*6,
        dq_cmd=[0.]*6, root_pose_wxyz=pose, root_link_velocity_w=[0.]*6,
        root_com_velocity_w=[0.]*6, integrator_generation=0,
        integrator_previous=[0.]*6, trust_anchor_q=[0.]*6)
    result = dict(transport_diagnostic=dict(initial_snapshot=initial),
        initial_joint_state=dict(q_rad=[0.]*6, dq_rad_s=[0.]*6),
        authority_claims=[dict(global_start_step=0, q_cmd_at_accept=[0.]*6)],
        initialization=dict(reset_calls=1, before_reset_clock=[0, 0.],
            after_reset_clock=[2, 2/120], baseline_clock=[2, 2/120],
            hidden_settle_steps=0, joint_state_writes=1, root_state_writes=0,
            jacobian_extra_steps=0),
        mobile_execution=dict(goal_hash='synthetic_goal', transport_q=[0.]*6,
            native=dict(initial_root_pose_wxyz=pose,
                provider=dict(identity=dict(body_count=7, robot_object_id=1, view_object_id=2)))),
        simulation=dict(dt=1/120, render_interval=2), pd_selection=dict(name='synthetic_fixed'),
        physical_backend=dict(synthetic=True), physx_readback=dict(synthetic=True),
        control=dict(integrator_gain_per_s=2.), camera_config_frozen_before_app=dict(synthetic=True),
        camera_prepare_clock=dict(before=[0, 0.], after=[0, 0.]),
        camera_initialize_clock=dict(before=[2, 2/120], after=[2, 2/120]))
    rows = [dict(business_step=tick, clock=[2+tick, (2+tick)/120],
        q=[tick*1e-5]*6, dq=[1e-3]*6, q_cmd=[-tick*1e-6]*6, dq_cmd=[-1.2e-4]*6,
        actual_root_pose_wxyz=pose, root_link_velocity_w=[0.]*6,
        root_com_velocity_w=[0.]*6, interval_twist_w=[0.]*6, write_calls=0,
        checks_passed=True, command_input=dict(q=[0.]*6, dq=[0.]*6,
            previous_cmd=[0.]*6, generation=tick-1, transport_q=[0.]*6)) for tick in range(1, count+1)]
    return copy.deepcopy(result), copy.deepcopy(rows)


def case(intervention='C0_NO_ROOT_SETTER', count=3):
    result, rows = records(count)
    return analysis.case_from_records(result, rows, intervention_id=intervention)


class TransportHoldAnalysisTests(unittest.TestCase):
    def test_contract_fixed_and_detached(self):
        first = analysis.comparison_contract()
        self.assertEqual((first['joint_and_command_atol'], first['root_position_atol_m'],
                          first['native_clock_atol_s']), (2e-6, 1e-5, 1e-7))
        first['transport_q_rad'][0] = 3
        self.assertEqual(analysis.comparison_contract()['transport_q_rad'], [0.]*6)
        self.assertFalse(first['runtime_thresholds_changed'])
        analysis.validate_comparison_contract(analysis.comparison_contract())
        for key, value in (('maximum_diagnostic_ticks', True), ('joint_and_command_atol', 3e-6), ('rtol', 0)):
            with self.subTest(key=key):
                changed = analysis.comparison_contract()
                changed[key] = value
                with self.assertRaises(analysis.AnalysisError):
                    analysis.validate_comparison_contract(changed)

    def test_historical_cache_and_missing_fields_reject_full_comparability(self):
        historical = case('H0_MOVING_ROOT')
        self.assertEqual(historical['initial']['q'], [0.]*6)
        self.assertIn('CACHE', historical['initial_quality']['q'])
        self.assertNotIn('integrator_previous', historical['initial'])
        self.assertNotIn('root_link_velocity_w', historical['initial'])
        comparison = analysis.compare_aligned_cases(historical, case())
        self.assertTrue(comparison['observed_available_initial_match'])
        self.assertEqual(comparison['full_initial_comparability'], 'INCONCLUSIVE')
        self.assertEqual(comparison['nonindependent_initial_fields'], ['q', 'dq'])
        self.assertFalse(comparison['unique_root_cause_claim_allowed'])
        self.assertTrue(comparison['available_observations_match'])

    def test_full_synthetic_initial_snapshot_and_inputs_detached(self):
        result, rows = records()
        first = analysis.case_from_records(result, rows, intervention_id='C0_NO_ROOT_SETTER')
        before = copy.deepcopy(first)
        result['transport_diagnostic']['initial_snapshot']['q'][0] = 99
        rows[0]['q'][0] = 99
        second = case('C1_FIXED_B0_SETTER')
        output = analysis.compare_aligned_cases(first, second)
        self.assertEqual(first, before)
        self.assertEqual(output['full_initial_comparability'], 'MATCH')
        output['aligned_ticks'][0]['first']['q'][0] = 99
        self.assertEqual(first, before)

    def test_process_ids_and_gui_update_counts_are_not_physical_comparability(self):
        result, rows = records()
        original = analysis.case_from_records(result, rows, intervention_id='C0_NO_ROOT_SETTER')
        result['mobile_execution']['native']['provider']['identity']['robot_object_id'] = 444
        result['camera_initialize_clock']['app_update_events_before'] = 55
        result['camera_initialize_clock']['app_update_events_after'] = 55
        other = analysis.case_from_records(result, rows, intervention_id='C1_FIXED_B0_SETTER')
        output = analysis.compare_aligned_cases(original, other)
        self.assertTrue(output['available_observations_match'])
        self.assertEqual(other['auxiliary_initialization_observations']['camera_initialize_clock']['app_update_events_after'], 55)

    def test_all_six_axes_and_four_channels_compared(self):
        first = case()
        for field in ('q', 'dq', 'q_cmd', 'dq_cmd'):
            for joint in range(6):
                with self.subTest(field=field, joint=joint):
                    second = copy.deepcopy(first)
                    second['rows'][0][field][joint] += 4e-6
                    output = analysis.compare_aligned_cases(first, second)
                    self.assertFalse(output['all_joint_and_command_components_numeric_close'])
                    self.assertAlmostEqual(output['per_joint_max_abs_difference'][field][joint], 4e-6)

    def test_alignment_rejects_clock_shift_gap_duplicate_and_noninteger(self):
        for mutation in ('clock_step', 'clock_time', 'gap', 'duplicate', 'bool_tick'):
            with self.subTest(mutation=mutation):
                second = case()
                if mutation == 'clock_step': second['rows'][0]['clock'][0] += 1
                elif mutation == 'clock_time': second['rows'][0]['clock'][1] += 1/120
                elif mutation == 'gap': second['rows'][1]['business_tick'] = 3
                elif mutation == 'duplicate': second['rows'][1]['business_tick'] = 1
                else: second['rows'][0]['business_tick'] = True
                with self.assertRaises(analysis.AnalysisError):
                    analysis.compare_aligned_cases(case(), second)

    def test_initial_offset_not_removed_and_configuration_mismatch_reported(self):
        second = case()
        second['initial']['q'][4] = 1e-4
        second['conditions']['pd_selection']['name'] = 'different'
        output = analysis.compare_aligned_cases(case(), second)
        self.assertEqual(output['mismatched_initial_fields'], ['q'])
        self.assertEqual(output['configuration_comparison']['pd_selection'], 'MISMATCH')
        self.assertFalse(output['zero_point_shift_applied'])
        self.assertEqual(output['alignment_shift_ticks'], 0)

    def test_distinct_native_session_readbacks_and_command_aliases(self):
        result, rows = records()
        rows[0]['post_physics_q'] = list(rows[0]['q'])
        rows[0]['submitted_q_cmd'] = list(rows[0]['q_cmd'])
        parsed = analysis.case_from_records(result, rows, intervention_id='C0_NO_ROOT_SETTER')
        self.assertEqual(parsed['rows'][0]['q'], rows[0]['q'])
        rows[0]['post_physics_q'][0] += 4e-8
        parsed = analysis.case_from_records(result, rows, intervention_id='C0_NO_ROOT_SETTER')
        comparison = analysis.compare_aligned_cases(case(), parsed)
        self.assertEqual(comparison['aligned_ticks'][0]['second']['q'], rows[0]['q'])
        self.assertNotEqual(comparison['aligned_ticks'][0]['session_post_physics_second']['q'], rows[0]['q'])
        rows[0]['post_physics_q'][0] += 2e-7
        parsed = analysis.case_from_records(result, rows, intervention_id='C0_NO_ROOT_SETTER')
        with self.assertRaises(analysis.AnalysisError):
            analysis.compare_aligned_cases(case(), parsed)
        rows[0]['submitted_q_cmd'][0] += 1e-6
        with self.assertRaises(analysis.AnalysisError):
            analysis.case_from_records(result, rows, intervention_id='C0_NO_ROOT_SETTER')

    def test_common_prefix_retains_absolute_threshold_and_failure_tick(self):
        first, second = case(count=2), case(count=3)
        second['rows'][2]['q'][4] = .0017685126513242722
        output = analysis.compare_aligned_cases(first, second)
        self.assertEqual(output['common_aligned_ticks'], 2)
        self.assertEqual(output['second_transport_crossing']['tick'], 3)
        self.assertEqual(output['second_transport_crossing']['joints_one_based'], [5])
        self.assertEqual(output['second_transport_crossing']['q_rad'][4], second['rows'][2]['q'][4])

    def test_missing_malformed_and_nonfinite_measurements_fail_closed(self):
        for value in (None, [0.]*5, [float('nan')]*6, [True]*6):
            with self.subTest(value=repr(value)):
                second = case()
                second['rows'][0]['q'] = value
                with self.assertRaises(analysis.AnalysisError):
                    analysis.compare_aligned_cases(case(), second)

    def test_quaternion_sign_equivalence_and_tiny_rotation(self):
        a = [0., 0., .053, 1., 0., 0., 0.]
        b = [0., 0., .053, -1., 0., 0., 0.]
        self.assertEqual(analysis.pose_difference(a, b)['rotation_rad'], 0.)
        b[3:] = [math.cos(2e-6/2), 0., 0., math.sin(2e-6/2)]
        self.assertAlmostEqual(analysis.pose_difference(a, b)['rotation_rad'], 2e-6, places=14)

    def test_conditional_crossings_distinguish_interval_reference_and_bound(self):
        output = analysis.conditional_zero_twist_analysis()
        expected = {'linear': (26, 26, 34), 'angular': (34, 33, 42)}
        for name, values in expected.items():
            with self.subTest(component=name):
                got = output['crossings'][name]
                self.assertEqual(tuple(got[k]['tick'] for k in ('nominal_interval_fd',
                    'instantaneous_reference', 'interval_lower_bound_with_endpoint_errors')), values)
                self.assertLessEqual(got['nominal_interval_fd']['previous_value'], got['nominal_interval_fd']['threshold'])
                self.assertGreater(got['nominal_interval_fd']['value'], got['nominal_interval_fd']['threshold'])
        self.assertIn('NOT_PHYSX', output['classification'])
        json.dumps(output, allow_nan=False)

    def test_conditional_com_and_link_reference_points_are_distinct(self):
        output = analysis.conditional_zero_twist_analysis(root_com_offset_link=[.009847509674727917, .0006037831190042198, .6100607514381409])
        row = output['selected_reference_samples'][-1]
        self.assertNotEqual(row['instantaneous_com_linear_world'], [row['instantaneous_link_linear_mps'], 0., 0.])
        self.assertNotEqual(row['interval_com_linear_world'], row['instantaneous_com_linear_world'])
        self.assertEqual(output['assumed_native_link_and_com_twist'], [0.]*6)

    def test_conditional_formula_matches_existing_cpu_plan(self):
        from _cr12_mobile_base import MobileBasePlan
        output = analysis.conditional_zero_twist_analysis()
        for row in output['selected_reference_samples']:
            tick = row['tick']
            old, new = MobileBasePlan.sample(None, tick-1), MobileBasePlan.sample(None, tick)
            self.assertAlmostEqual(float(new['link_linear_velocity_world'][0]), row['instantaneous_link_linear_mps'], places=14)
            self.assertAlmostEqual(float(new['angular_velocity_world'][2]), row['instantaneous_angular_rps'], places=14)
            self.assertAlmostEqual(float((new['root_pose'][0, 3]-old['root_pose'][0, 3])*120), row['interval_link_linear_mps'], places=12)
        self.assertNotIn('torch', sys.modules)
        self.assertNotIn('isaacsim', sys.modules)

    def test_strict_json_rejects_duplicate_and_nonfinite_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'evidence.json'
            for text in ('{"q": 1, "q": 2}', '{"q": NaN}', '{"q": Infinity}'):
                with self.subTest(text=text):
                    path.write_text(text, encoding='utf-8')
                    with self.assertRaises(analysis.AnalysisError):
                        analysis.read_json(path)


if __name__ == '__main__':
    unittest.main()

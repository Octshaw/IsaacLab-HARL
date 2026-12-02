"""Formal pure-function tests. Numeric models do not authenticate native state."""
import copy
import csv
import importlib.abc
import json
from pathlib import Path
import sys
import unittest


class CpuOnly(importlib.abc.MetaPathFinder):
    forbidden = {'omni', 'carb', 'pxr', 'torch', 'warp', 'isaacsim', 'isaaclab', 'cupy'}
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in self.forbidden:
            raise ImportError('Formal CPU tests prohibit '+fullname)


sys.meta_path.insert(0, CpuOnly())
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_task_station_planar_contract as c
import _cr12_identifiable_translation_contract as old

DESIGN = ROOT/'scripts/environments/configs/pre/station'


def receipt(sample):
    return dict(clock=list(sample['clock']), identity=copy.deepcopy(sample['identity']),
        owner_token=sample['clock'][0], phase='OUTSIDE_STEP', pending=0,
        checks=sorted(c.REQUIRED_SOURCE_CHECKS))


class TaskStationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oracle = json.loads((DESIGN/'planar_candidate.json').read_text(encoding='utf-8'))
        first = json.loads((DESIGN/'first_boundary_checks.json').read_text(encoding='utf-8'))
        cls.baseline = first['source']['base_points']
        cls.baseline['carrier']['pose_xyzw'] = first['source']['carrier_packet_xyzw']
        cls.plan = c.compile_trajectory(cls.baseline)
        cls.model = c.pc.KinematicModel.from_derived_urdf(c.mobile.DEFAULT_URDF)

    def sample(self, row, mode='interval_average', *, b=2):
        """NOMINAL_MODEL only: root=AGV; no fabricated arm/native-source proof."""
        result = copy.deepcopy(self.baseline)
        index = min(row-1, c.TARGET_COUNT-1)
        A = self.plan['A'][index].copy(); C = self.plan['C'][index].copy()
        if row == 1:
            va = vc = np.zeros(6)
        elif mode == 'interval_average':
            before = min(row-2, c.TARGET_COUNT-1)
            va = c.native.interval_twist(self.plan['A'][before], A, c.H)
            vc = c.native.interval_twist(self.plan['C'][before], C, c.H)
        else:
            u = min(row-1, c.N)/c.N
            ds = (30*u*u-60*u**3+30*u**4)/(c.N*c.H)
            va = np.r_[self.plan['displacement_vector_agv_world']*ds, 0., 0., self.plan['delta_yaw_rad']*ds]
            vc = va.copy()
            vc[:3] -= np.cross(va[3:], A[:3, 3]-C[:3, 3])
        result.update(clock=[b+row, (b+row)*c.H], root_pose=A.copy(), root_link_velocity_w=va.copy())
        result['body_poses']['agv'] = A.copy()
        result['body_link_velocity_w'][0] = va.copy()
        result['carrier'].update(pose=C.copy(), link_velocity_w=vc.copy(),
            pose_xyzw=self.plan['targets_xyzw'][index].copy())
        return result

    def run_response(self, row, *, sample=None, previous=None, plan=None, stop=None, b=2):
        baseline = copy.deepcopy(self.baseline); baseline['clock'] = [b, b*c.H]
        return c.response_metrics(baseline,
            baseline if row == 1 else self.sample(row-1, b=b) if previous is None else previous,
            self.sample(row, b=b) if sample is None else sample,
            row=row, plan=self.plan if plan is None else plan, stop_baseline=stop)

    def test_isolated_profile_exact_long_indices_and_limits(self):
        self.assertEqual(old.N, 80)
        self.assertEqual(old.LIMITS['total_physics'], 99)
        self.assertEqual(c.CANDIDATE, 'cr12_task_station_planar_motion_v1')
        self.assertEqual(c.SAMPLE_LIMIT, 1027)
        self.assertEqual(c.LIMITS['total_physics'], 1031)
        self.assertEqual(c.LIMITS['playing_s'], 360)
        self.assertTrue(c.profile_manifest()['comparison']['equality_required_before_motion'])
        self.assertIsNone(c.AQ)
        for b in (2, 3, 4):
            rows = [c.row_contract(b, row) for row in range(1024)]
            self.assertEqual([r['submit_target_index'] for r in rows if r['submit_target_index'] is not None], list(range(903)))
            self.assertEqual([r['consumed_target_index'] for r in rows if r['consumed_target_index'] is not None], list(range(903)))
            self.assertEqual([r['row'] for r in rows if r['central_velocity_witness']], [450, 451, 452, 453])
            self.assertEqual([r['parking_index'] for r in rows if r['parking_index'] is not None], list(range(1, 122)))
            self.assertEqual(rows[-1]['absolute_completed'], b+1023)
            self.assertLessEqual(rows[-1]['last_possible_completed_with_four_drain'], 1031)
        counts = dict(attempted=903, returned=903, consumed=903, measurements=1023, no_submission=120, parking_samples=121)
        self.assertTrue(c.completion_counts(**counts)['passed'])
        for key in counts:
            bad = dict(counts); bad[key] -= 1
            self.assertFalse(c.completion_counts(**bad)['passed'])

    def test_original_fixed_task_goal_is_not_actual_ee(self):
        task = c.task_definition(self.model)
        self.assertEqual(task['scope'], 'FIXTURE_ONLY')
        self.assertFalse(task['authority_transaction'])
        self.assertEqual(task['world_goal_sha256'], c.WORLD_GOAL_SHA256)
        self.assertEqual(bytes.fromhex(task['world_goal_bytes_hex']),
            np.asarray(task['world_goal'], dtype='<f8').tobytes())
        original = c.mobile.MobileBasePlan(self.model)
        np.testing.assert_array_equal(task['world_goal'], original.world_goal)
        actual = c.pc.scanner_from_ee(self.model.forward(np.zeros(6), c.mobile.se2_pose(*c.START_POSE))['link_6'])
        self.assertGreater(c.pc.pose_error(actual, task['world_goal'])[0], .3)

    def test_exact_float32_oracle_fresh_budget_and_rotation_mapping(self):
        columns = ('carrier_x', 'carrier_y', 'carrier_z', 'carrier_qx', 'carrier_qy', 'carrier_qz', 'carrier_qw')
        with (DESIGN/'trajectory.csv').open(encoding='utf-8', newline='') as stream:
            expected = np.asarray([[float(row[key]) for key in columns] for row in csv.DictReader(stream)], dtype=np.float32)
        self.assertEqual(self.plan['targets_xyzw'].tobytes(), expected.tobytes())
        for key in ('linear_Aq_mps2', 'angular_Aq_rps2', 'domain_position_error_bound_m',
                'domain_rotation_error_bound_rad', 'agv_position_bound_including_M0_lever_m'):
            self.assertEqual(self.plan['quantization'][key], self.oracle['selected']['quantization'][key])
        self.assertEqual(self.plan['quantization']['angular_Log_lipschitz_factor'], 1.001)
        self.assertTrue(c.residual_budget(self.baseline, self.plan)['passed'])
        self.assertGreater(self.plan['metrics']['witness']['carrier']['angular_margin_rps'], 0.)
        np.testing.assert_array_equal(self.plan['targets_xyzw'][900], self.plan['targets_xyzw'][902])
        self.assertLess(np.max(np.abs(self.plan['C']@self.plan['M0']-self.plan['A'])), 1e-15)
        signed = self.plan['targets_xyzw'].copy(); signed[::2, 3:] *= -1
        for original, packet in zip(self.plan['C'][::90], signed[::90]):
            np.testing.assert_allclose(c._xyzw(packet), original, rtol=0, atol=1e-15)
        # Nonzero admitted roll/pitch survive world-Z left multiplication.
        A = c.mobile.se2_pose(*c.START_POSE)
        A[:3, :3] = c.pc.rotation_axis_angle([1, 0, 0], .0002)@c.pc.rotation_axis_angle([0, 1, 0], -.0003)
        packet = c._packet(A).astype(np.float32)
        A = c._xyzw(packet)
        tilted = c.compile_trajectory(packet, A)
        expected_rotation = c.pc.rotation_axis_angle([0, 0, 1], tilted['delta_yaw_rad'])@A[:3, :3]
        self.assertLess(np.max(np.abs(tilted['A'][-1, :3, :3]-expected_rotation)), 1e-7)
        self.assertNotEqual(tilted['targets_xyzw'][-1, 3], 0.)
        self.assertNotEqual(tilted['targets_xyzw'][-1, 4], 0.)
        self.assertLess(abs(tilted['A'][-1, 2, 3]-A[2, 3]), 1e-8)
        for bad in ([1.01, 0, .053, 0, 0, 0, 1], [0, 0, .053, 0, 0, 0, 2],
                [float('nan'), 0, .053, 0, 0, 0, 1], [.1234567891, 0, .053, 0, 0, 0, 1]):
            with self.assertRaises(ValueError): c.compile_trajectory(bad, A)

    def test_admission_source_pair_and_four_independent_residual_failures(self):
        now = copy.deepcopy(self.baseline)
        previous = copy.deepcopy(now); previous['clock'] = [1, c.H]
        self.assertTrue(c.admission_metrics(previous, now, previous_receipt=receipt(previous),
            current_receipt=receipt(now), plan=self.plan)['passed'])
        for name in ('missing_previous', 'previous_invalid', 'inside_step', 'clock_1ns', 'generation',
                'wrong_mount', 'owner_sequence', 'missing_native_reference'):
            with self.subTest(name=name):
                a = copy.deepcopy(previous); b = copy.deepcopy(now); ra = receipt(a); rb = receipt(b)
                if name == 'missing_previous': a = None
                elif name == 'previous_invalid': ra['checks'].remove('geometry_envelope')
                elif name == 'inside_step': rb['phase'] = 'INSIDE_STEP'
                elif name == 'clock_1ns': b['clock'][1] += 1e-9; rb['clock'] = b['clock'][:]
                elif name == 'generation': b['identity']['play_generation'] = 7; rb['identity'] = copy.deepcopy(b['identity'])
                elif name == 'wrong_mount': b['root_pose'][0][3] += .001
                elif name == 'owner_sequence': rb['owner_token'] = ra['owner_token']
                elif name == 'missing_native_reference': rb['checks'].remove('instantaneous_twist')
                self.assertFalse(c.admission_metrics(a, b, previous_receipt=ra, current_receipt=rb, plan=self.plan)['passed'])
        q = self.plan['quantization']
        for point in ('carrier', 'agv'):
            for kind in ('linear', 'angular'):
                bad = copy.deepcopy(now)
                limit, budget, index = (.1, q['linear_Aq_mps2'], 0) if kind == 'linear' else (.3, q['angular_Aq_rps2'], 3)
                twist = np.zeros(6); twist[index] = (limit-budget-2*5e-6/c.H)*c.H+1e-6
                if point == 'carrier': bad['carrier']['link_velocity_w'] = twist
                else: bad['body_link_velocity_w'][0] = twist
                checked = c.residual_budget(bad, self.plan)
                self.assertFalse(checked['passed'])
                self.assertIn(point+'_start_'+kind+'_budget', [v['gate'] for v in checked['failures']])

    def test_two_positive_models_include_first_pair_and_all_1022_internal_pairs(self):
        for mode in ('interval_average', 'analytic_endpoint'):
            prior = copy.deepcopy(self.baseline); stop = None; witness = []
            for row in range(1, 1024):
                current = self.sample(row, mode)
                result = c.response_metrics(self.baseline, prior, current, row=row, plan=self.plan, stop_baseline=stop)
                self.assertTrue(result['passed'], (mode, row, result['failures']))
                if result['central_velocity_witness']: witness.append(row)
                if row == 903: stop = current
                prior = current
            self.assertEqual(witness, [450, 451, 452, 453])
        for b in (3, 4):
            self.assertTrue(self.run_response(1, b=b)['passed'])

    def test_first_boundary_consumption_clock_and_native_acceleration(self):
        self.assertTrue(self.run_response(1)['passed'])
        for kind in ('position', 'rotation', 'stale', 'time_1ns', 'acceleration'):
            current = self.sample(1)
            if kind == 'position': current['carrier']['pose'][0, 3] += 2e-6
            elif kind == 'rotation':
                current['carrier']['pose'][:3, :3] = c.pc.rotation_axis_angle([0, 0, 1], 2e-6)
            elif kind == 'stale': current['clock'] = self.baseline['clock'][:]
            elif kind == 'time_1ns': current['clock'][1] += 1e-9
            else: current['root_link_velocity_w'] = np.asarray(self.baseline['root_link_velocity_w'])+np.array([.001, 0, 0, 0, 0, 0])
            self.assertFalse(self.run_response(1, sample=current)['passed'], kind)

    def test_propagation_direction_yaw_velocity_and_frozen_mount_negatives(self):
        for kind in ('stationary_agv', 'translation_without_yaw', 'zero_twists', 'reverse', 'half_gain',
                'different_M0', 'identity', 'wrong_COM_reference'):
            sample = self.sample(451); plan = copy.deepcopy(self.plan)
            if kind == 'stationary_agv': sample['body_poses']['agv'] = np.asarray(self.baseline['body_poses']['agv'])
            elif kind == 'translation_without_yaw': sample['body_poses']['agv'][:3, :3] = np.eye(3)
            elif kind == 'zero_twists':
                sample['carrier']['link_velocity_w'] = np.zeros(6)
                sample['body_link_velocity_w'][0] = np.zeros(6)
                sample['root_link_velocity_w'] = np.zeros(6)
            elif kind == 'reverse': sample['body_poses']['agv'][0, 3] *= -1
            elif kind == 'half_gain': sample['body_poses']['agv'][0, 3] *= .5
            elif kind == 'different_M0': plan['M0'][0, 3] += .001
            elif kind == 'identity': sample['carrier']['identity']['view_object_id'] = 'OTHER'
            else: sample['body_link_velocity_w'][0][:3] += np.cross(sample['body_link_velocity_w'][0][3:], [.1, 0, 0])
            self.assertFalse(self.run_response(451, sample=sample, plan=plan)['passed'], kind)
        # The real small COM lever can evade FD; preserve original conversion/source gate.
        com = np.array([.009847509674727917, .0006037831190042198, .6100607514381409])
        sample = self.sample(452, 'analytic_endpoint'); link = sample['body_link_velocity_w'][0]
        raw = link.copy(); raw[:3] += np.cross(link[3:], sample['body_poses']['agv'][:3, :3]@com)
        converted = c.native.com_to_link_twist(raw, sample['body_poses']['agv'], com)
        np.testing.assert_allclose(converted, link, rtol=0, atol=1e-15)
        self.assertLess(np.linalg.norm(raw[:3]-link[:3]), .0017)
        self.assertGreater(np.max(np.abs(raw-link)), 1e-4)

    def test_true_stop_two_points_and_station_independent_from_propagation(self):
        stop = self.sample(903); current = self.sample(904)
        current['carrier']['pose'][0, 3] += 2e-6
        current['carrier']['link_velocity_w'][0] = 2e-6/c.H
        result = self.run_response(904, sample=current, stop=stop)
        self.assertTrue(result['passed'], result['failures'])
        self.assertNotIn('carrier_consumption_position_m', result['metrics'])
        self.assertFalse(c.parking_metrics(current, row=904, baseline_clock=self.baseline['clock'],
            previous_parking_clock=stop['clock'])['passed'])
        for point in ('carrier', 'agv'):
            for angle in (False, True):
                bad = self.sample(904)
                pose = bad['carrier']['pose'] if point == 'carrier' else bad['body_poses']['agv']
                if angle: pose[:3, :3] = c.pc.rotation_axis_angle([0, 0, 1], .0011)@pose[:3, :3]
                else: pose[0, 3] += 51e-6
                result = self.run_response(904, sample=bad, stop=stop)
                expected = point+'_no_submission_'+('rotation_rad' if angle else 'drift_m')
                self.assertIn(expected, [f['gate'] for f in result['failures']])
        wrong_last = self.sample(903); wrong_last['carrier']['pose'][0, 3] += 2e-6
        self.assertFalse(self.run_response(903, sample=wrong_last)['passed'])
        station = c.mobile.se2_pose(*c.END_POSE)
        nominal = station.copy(); nominal[0, 3] -= 490e-6
        actual = nominal.copy(); actual[0, 3] -= 40e-6
        self.assertLess(c.pc.pose_error(actual, nominal)[0], 50e-6)
        self.assertTrue(c.station_metrics(nominal)['passed'])
        self.assertFalse(c.station_metrics(actual)['passed'])
        actual_endpoint = self.sample(903)
        actual_endpoint['body_poses']['agv'] = actual
        result = c.endpoint_metrics(self.baseline, actual_endpoint, self.plan)
        self.assertIn('actual_agv_fixed_station_position_m', [f['gate'] for f in result['failures']])

    def test_fixed_parking_first_middle_last_failure_and_motion_separate(self):
        prior = None
        for row in c.PARK_ROWS:
            sample = self.sample(row)
            result = c.parking_metrics(sample, row=row, baseline_clock=self.baseline['clock'], previous_parking_clock=prior)
            self.assertTrue(result['passed'], result)
            self.assertEqual(result['parking_index'], row-902)
            prior = sample['clock']
        self.assertEqual(result['span_s'], 120*c.H)
        for row in (903, 950, 1023):
            current = self.sample(row); current['root_link_velocity_w'][0] = 1.0001e-4
            result = c.parking_metrics(current, row=row, baseline_clock=self.baseline['clock'],
                previous_parking_clock=None if row == 903 else self.sample(row-1)['clock'])
            self.assertFalse(result['passed'])
        current = self.sample(903); current['root_link_velocity_w'][0] = 1.0001e-4
        self.assertTrue(self.run_response(903, sample=current)['passed'])
        self.assertFalse(c.parking_metrics(current, row=903, baseline_clock=self.baseline['clock'])['passed'])
        self.assertFalse(c.parking_metrics(self.sample(950), row=950,
            baseline_clock=self.baseline['clock'])['passed'])
        with self.assertRaises(ValueError):
            c.parking_metrics(self.sample(1023), row=1024, baseline_clock=self.baseline['clock'])


class EndpointYawDutyTests(unittest.TestCase):
    """Synthetic endpoint requirements, never evidence of a Native completion."""
    def layout_route(self, delta):
        from _cr12_layout_b_scenario import load_scenario
        scenario = load_scenario()
        start = list(scenario.initial_station(0)); start[3] -= delta
        packet = c._packet(c.mobile.se2_pose(*start)).astype(np.float32).astype(float)
        actual = c._xyzw(packet)
        plan = c.compile_trajectory(packet, actual, profile=scenario.profile,
            robot_id=0, task_id=0, first_route=True, scenario=scenario,
            planning_policy=scenario.planning_policy)
        return plan, scenario

    @staticmethod
    def sample(plan, row):
        index = max(0, min(row-1, plan['target_count']-1))
        carrier = np.asarray(plan['B0_pose'] if row == 0 else plan['C'][index]).copy()
        agv = np.asarray(plan['A0_pose'] if row == 0 else plan['A'][index]).copy()
        return dict(clock=[2+row, (2+row)*c.H], source='independent_native_getters',
            identity={'test': 'SYNTHETIC_ARTICULATION'}, root_pose=agv.copy(),
            root_link_velocity_w=np.zeros(6), body_poses={'agv': agv},
            body_link_velocity_w=np.zeros((1, 6)),
            carrier=dict(pose=carrier, pose_xyzw=c._packet(carrier),
                link_velocity_w=np.zeros(6), identity={'test': 'SYNTHETIC_CARRIER'}))

    def response(self, plan, current, previous=None):
        row = plan['target_count']
        return c.response_metrics(self.sample(plan, 0),
            self.sample(plan, row-1) if previous is None else previous,
            current, row=row, plan=plan)

    def test_exact_zero_and_signed_near_zero_keep_actual_diagnostic(self):
        for delta in (0., 1e-8, -1e-8):
            with self.subTest(delta=delta):
                plan, _ = self.layout_route(delta)
                base = self.sample(plan, 0); end = self.sample(plan, plan['target_count'])
                result = c.endpoint_metrics(base, end, plan)
                self.assertTrue(result['passed'], result['failures'])
                point = result['points']['agv']
                self.assertEqual(point['yaw_gain_role'], 'DIAGNOSTIC_ONLY')
                if delta == 0:
                    self.assertEqual(plan['delta_yaw_rad'], 0.)
                    self.assertIsNone(point['yaw_gain'])
                    self.assertEqual(result['points']['carrier']['yaw_gain_role'], 'NOT_APPLICABLE_ZERO_COMMAND')
                else:
                    self.assertEqual(np.sign(plan['delta_yaw_rad']), np.sign(delta))
                    self.assertEqual(result['points']['carrier']['yaw_gain_role'], 'HARD_RESPONSE_CHECK')
                    self.assertEqual(point['yaw_gain'], point['yaw_numerator_world_z_rad']/point['yaw_denominator_rad'])
                self.assertTrue(self.response(plan, end)['passed'])

    def test_decoded_zero_defers_only_to_existing_absolute_endpoint_check(self):
        plan, _ = self.layout_route(0.)
        # Endpoint fixture: nonzero nominal component, identical decoded rotations.
        plan['delta_yaw_rad'] = 1.e-8
        base = self.sample(plan, 0)
        end = self.sample(plan, plan['target_count'])
        result = c.endpoint_metrics(base, end, plan)
        self.assertTrue(result['passed'], result['failures'])
        carrier = result['points']['carrier']
        self.assertEqual(carrier['yaw_gain_role'], 'ABSOLUTE_ENDPOINT_QUANTIZATION_LIMITED')
        self.assertEqual(carrier['decoded_target_yaw_rad'], 0.)
        self.assertEqual(carrier['yaw_gain'], 0.)
        end['carrier']['pose'][:3,:3] = c.pc.rotation_axis_angle([1,0,0], .002) @ end['carrier']['pose'][:3,:3]
        for nominal in (0., 1.e-8):
            plan['delta_yaw_rad'] = nominal
            bad = self.response(plan, end)
            self.assertIn('carrier_endpoint_rotation_rad', [x['gate'] for x in bad['failures']])

    def test_reverse_carrier_response_rejected_for_either_turn_direction(self):
        for delta in (-.0005, .0005):
            plan, _ = self.layout_route(delta)
            base = self.sample(plan, 0)
            end = self.sample(plan, plan['target_count'])
            end['carrier']['pose'][:3,:3] = c.pc.rotation_axis_angle([0,0,1], -delta) @ base['carrier']['pose'][:3,:3]
            result = c.endpoint_metrics(base, end, plan)
            self.assertIn('carrier_yaw_gain', [x['gate'] for x in result['failures']])
            self.assertLess(result['points']['carrier']['yaw_gain'], 0)

    def test_subtolerance_yaw_is_not_a_percentage_accuracy_requirement(self):
        for delta in (1e-4, -1e-4):
            plan, _ = self.layout_route(delta); row = plan['target_count']
            current = self.sample(plan, row); previous = self.sample(plan, row-1)
            for sample in (current, previous):
                sample['body_poses']['agv'][:3, :3] = plan['A'][0][:3, :3]
                sample['root_pose'] = sample['body_poses']['agv'].copy()
            result = c.endpoint_metrics(self.sample(plan, 0), current, plan)
            self.assertTrue(result['passed'], result['failures'])
            self.assertLess(abs(result['points']['agv']['yaw_gain']), 1e-8)
            # This intentional counterexample distinguishes relative calibration
            # from the retained absolute station and frozen-M0 requirements.
            response = self.response(plan, current, previous)
            self.assertTrue(response['passed'], response['failures'])

    def test_meaningful_missing_reversed_half_yaw_and_roll_pitch_reject(self):
        TaskStationContractTests.setUpClass()
        fixture = TaskStationContractTests(); plan = fixture.plan
        for kind in ('missing', 'reversed', 'half', 'roll', 'pitch'):
            with self.subTest(kind=kind):
                current = fixture.sample(903); previous = fixture.sample(902)
                for sample in (current, previous):
                    pose = sample['body_poses']['agv']
                    if kind in ('roll', 'pitch'):
                        axis = [1, 0, 0] if kind == 'roll' else [0, 1, 0]
                        pose[:3, :3] = c.pc.rotation_axis_angle(axis, .002)@pose[:3, :3]
                    else:
                        ratio = {'missing': 0., 'reversed': -1., 'half': .5}[kind]
                        pose[:3, :3] = c.pc.rotation_axis_angle([0, 0, 1], ratio*plan['delta_yaw_rad'])@plan['A'][0][:3, :3]
                    sample['root_pose'] = pose.copy()
                endpoint = c.endpoint_metrics(fixture.baseline, current, plan)
                self.assertIn('actual_agv_fixed_station_rotation_rad', [x['gate'] for x in endpoint['failures']])
                response = fixture.run_response(903, sample=current, previous=previous)
                self.assertIn('frozen_M0_propagation_rad', [x['gate'] for x in response['failures']])

    def test_wrap_uses_existing_shortest_full_rotation(self):
        for sign in (-1., 1.):
            start = c.mobile.se2_pose(0., 0., 0., sign*np.deg2rad(179.))
            end = c.mobile.se2_pose(0., 0., 0., -sign*np.deg2rad(179.))
            self.assertAlmostEqual(c.native.interval_twist(start, end, 1.)[5], sign*np.deg2rad(2.), places=13)
            self.assertAlmostEqual(c.pc.pose_error(end, start)[1], np.deg2rad(2.), places=13)
        # Real compiled Layout-B routes approach the same pi target from both
        # representations; no new angle normalization implementation is used.
        for delta in (-1e-4, 1e-4):
            plan, _ = self.layout_route(delta)
            self.assertAlmostEqual(plan['delta_yaw_rad'], delta, places=10)
            self.assertTrue(c.endpoint_metrics(self.sample(plan, 0), self.sample(plan, plan['target_count']), plan)['passed'])

    def test_retained_carrier_yaw_translation_position_and_lateral(self):
        TaskStationContractTests.setUpClass(); fixture = TaskStationContractTests()
        for kind, gate in (('carrier_yaw', 'carrier_yaw_gain'),
                ('carrier_translation', 'carrier_translation_gain'),
                ('agv_translation', 'agv_translation_gain'),
                ('position', 'actual_agv_fixed_station_position_m'), ('lateral', 'agv_lateral_m')):
            with self.subTest(kind=kind):
                current = fixture.sample(903)
                if kind == 'carrier_yaw':
                    current['carrier']['pose'][:3, :3] = fixture.plan['C'][0][:3, :3]
                elif kind.endswith('translation'):
                    point = current['carrier']['pose'] if kind.startswith('carrier') else current['body_poses']['agv']
                    initial = fixture.plan['C'][0] if kind.startswith('carrier') else fixture.plan['A'][0]
                    point[:3, 3] = initial[:3, 3]+.5*(point[:3, 3]-initial[:3, 3])
                else:
                    current['body_poses']['agv'][0 if kind == 'position' else 1, 3] += .002
                checked = c.endpoint_metrics(fixture.baseline, current, fixture.plan)
                self.assertIn(gate, [x['gate'] for x in checked['failures']])

    def test_source_identity_clock_and_nonfinite_still_reject(self):
        plan, scenario = self.layout_route(0.); row = plan['target_count']
        from _cr12_multi_robot_control import validate_slot_source
        for kind in ('identity', 'carrier_identity', 'clock', 'nan_pose', 'inf_pose', 'nan_twist', 'inf_twist'):
            with self.subTest(kind=kind):
                current = self.sample(plan, row)
                if kind == 'identity': current['identity']['test'] = 'WRONG'
                elif kind == 'carrier_identity': current['carrier']['identity']['test'] = 'WRONG'
                elif kind == 'clock': current['clock'][0] += 1
                elif 'pose' in kind: current['body_poses']['agv'][0, 3] = np.nan if kind.startswith('nan') else np.inf
                else: current['body_link_velocity_w'][0, 0] = np.nan if kind.startswith('nan') else np.inf
                def check():
                    return validate_slot_source(current, self.sample(plan, row-1), robot_id=0,
                        phase='MOVE', plan=plan, route_baseline=self.sample(plan, 0), route_row=row, scenario=scenario)
                if kind.startswith(('nan', 'inf')):
                    expected = c.pc.PoseCheckError if 'pose' in kind else ValueError
                    with self.assertRaises(expected): check()
                else:
                    self.assertFalse(check()['passed'])


if __name__ == '__main__':
    unittest.main()

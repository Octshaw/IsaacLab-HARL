"""Pure fixed-observation disposition and entry budget regressions, CPU only."""
import copy
import unittest
from unittest.mock import patch
import test_cr12_task_station_planar_contract as fixture
import _cr12_task_station_planar_contract as old
import _cr12_task_station_acceleration_diagnostic_profile as diagnostic
import _cr12_task_station_parking_observation_profile as contract
import _cr12_parking_observation_contract as parking
import _cr12_acceleration_diagnostic_contract as acceleration
import supervise_cr12_task_station_parking_observation as supervisor
import run_cr12_task_station_parking_observation as entry


class ParkingObservationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.TaskStationContractTests.setUpClass()
        cls.fixture=fixture.TaskStationContractTests('test_original_fixed_task_goal_is_not_actual_ee')

    def sample(self,row=903):return self.fixture.sample(row)
    def metrics(self,sample,row=903,previous=None):
        return old.parking_metrics(sample,row=row,baseline_clock=[2,2*old.H],
            previous_parking_clock=previous,parking_policy=parking.VERSION)

    def test_exact_four_speed_split_and_old_default(self):
        for name,part,gate in [('root',0,'root_parking_linear_mps'),('root',3,'root_parking_angular_rps'),
                ('carrier',0,'carrier_parking_linear_mps'),('carrier',3,'carrier_parking_angular_rps')]:
            with self.subTest(gate=gate):
                sample=self.sample();twist=sample['root_link_velocity_w'] if name=='root' else sample['carrier']['link_velocity_w']
                twist[part]=0.0002
                legacy=old.parking_metrics(sample,row=903,baseline_clock=[2,2*old.H])
                current=self.metrics(sample)
                self.assertFalse(legacy['passed']);self.assertTrue(current['passed'])
                self.assertFalse(current['sample_qualified']);self.assertEqual(current['metrics'],legacy['metrics'])
                self.assertEqual([v['gate'] for v in current['speed_failures']],[gate])
                state=parking.advance(parking.initial_state(),current)
                self.assertEqual((state['observed_count'],state['qualified_count']),(1,0))
                self.assertFalse(state['all_samples_pass']);self.assertIsNotNone(state['first_speed_failure'])

    def test_fixed_window_qualification_and_observation_are_independent(self):
        for mode in ('all_good','first_bad_then_good','all_bad','brief_good_then_bad'):
            with self.subTest(mode=mode):
                state=parking.initial_state()
                for row in range(903,1024):
                    sample=self.sample(row)
                    bad=(mode=='first_bad_then_good' and row==903) or mode=='all_bad' or (mode=='brief_good_then_bad' and row==910)
                    if bad:sample['root_link_velocity_w'][0]=0.0002
                    result=self.metrics(sample,row,state['last_observed_clock'])
                    state=parking.advance(state,result)
                self.assertTrue(state['observed_complete']);self.assertEqual(state['observed_count'],121)
                self.assertEqual(state['passed'],mode=='all_good')
                self.assertEqual(state['qualified_count'],{'all_good':121,'first_bad_then_good':120,'all_bad':0,'brief_good_then_bad':120}[mode])
                if mode=='first_bad_then_good':
                    self.assertEqual(state['first_speed_failure']['row'],903)
                    self.assertEqual(state['consecutive_qualified_count'],120)
                    self.assertEqual((state['longest_qualified_start'],state['longest_qualified_end']),(904,1023))

    def test_temporal_station_and_invalid_actual_are_not_speed_warnings(self):
        first=self.sample();first['root_link_velocity_w'][0]=.0002
        for failure in ('station','clock','prefix'):
            with self.subTest(failure=failure):
                sample=copy.deepcopy(first);row=903
                if failure=='station':sample['body_poses']['agv'][0,3]+=.001
                if failure=='clock':sample['clock'][0]+=1
                if failure=='prefix':row=904;sample=self.sample(row)
                result=self.metrics(sample,row)
                self.assertFalse(result['passed']);self.assertTrue(result['failures'])
                self.assertTrue(all(f['gate'] not in parking.SPEED_GATES for f in result['failures']))
        for key in ('nan','inf'):
            with self.subTest(key=key):
                sample=self.sample();sample['root_link_velocity_w'][0]=float(key)
                with self.assertRaises(ValueError):self.metrics(sample)
        with self.assertRaises(ValueError):old.parking_metrics(first,row=903,baseline_clock=[2,2*old.H],parking_policy='skip_all')

    def test_invalid_progress_cannot_fill_or_slide_window(self):
        result=self.metrics(self.sample());state=parking.advance(parking.initial_state(),result)
        self.assertFalse(state['observed_complete']);self.assertFalse(state['passed'])
        for row in (903,905,1024):
            with self.subTest(row=row):
                bad=copy.deepcopy(result);bad.update(row=row,clock=[2+row,(2+row)*old.H])
                with self.assertRaises(ValueError):parking.advance(state,bad)
        bad=copy.deepcopy(result);bad['row']=904
        with self.assertRaises(ValueError):parking.advance(state,bad)
        bad=copy.deepcopy(result);bad['policy_version']='UNKNOWN'
        with self.assertRaises(ValueError):parking.advance(parking.initial_state(),bad)

    def test_hard_failure_retains_speed_fact_without_qualified_sample(self):
        sample=self.sample();sample['root_link_velocity_w'][0]=.0002;sample['body_poses']['agv'][0,3]+=.001
        state=parking.advance(parking.initial_state(),self.metrics(sample))
        self.assertEqual(state['observed_count'],0);self.assertIsNotNone(state['first_hard_failure'])
        self.assertIsNotNone(state['first_speed_failure']);self.assertFalse(state['all_samples_pass'])
        with self.assertRaises(ValueError):parking.advance(state,self.metrics(self.sample()))

    def test_profile_budget_and_entry_are_explicit_with_old_defaults(self):
        shared=supervisor.configure()
        self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(2,1800))
        self.assertEqual(shared.transfer_helpers().contract.CANDIDATE,parking.PROFILE)
        self.assertEqual(contract.limits()['apps'],2);self.assertEqual(contract.limits()['cumulative_tree_s'],1800)
        self.assertEqual(contract.LIMITS['total_physics'],1031)
        self.assertEqual(contract.profile_manifest()['parking_observation']['schema'],parking.VERSION)
        self.assertEqual(contract.profile_manifest()['acceleration_diagnostics']['profile'],parking.PROFILE)
        with self.assertRaises(ValueError):shared.attempt_path(3)
        shared.configure_task_station_acceleration_diagnostic()
        self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(3,2700))
        self.assertNotIn('parking_observation',diagnostic.profile_manifest())
        self.assertNotIn('parking_observation',old.profile_manifest())
        self.assertEqual(acceleration.AccelerationAccumulator('test',parking.PROFILE).summary()['profile'],parking.PROFILE)
        with patch.object(entry,'run_planar',return_value='RESULT') as run:
            self.assertEqual(entry.run_observation(1,2,3,4,5),'RESULT')
            self.assertIs(run.call_args.kwargs['candidate_contract'],contract)
        with patch.object(entry.mounted,'main',return_value=7) as main:
            self.assertEqual(entry.main(['--fixture']),7)
            self.assertIs(main.call_args.kwargs['candidate_contract'],contract)


if __name__=='__main__':unittest.main()

"""CPU/NOMINAL_MODEL migration tests for the actual formal pure contract.

Dated design code is a read-only input oracle only. It never participates in
production imports, native acquisition, or a runtime source-validity decision.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_identifiable_translation_contract as c
import _cr12_compact_closeout_contract as old
import _cr12_mounted_drive_contract as old_drive

PLAN=ROOT/'logs/scan_assignment/20261019_cr12_motion_codesign/repro'


def oracle_module():
    # Fixtures only: no oracle evaluate()/passed field is used as the new result.
    sys.path.insert(0,str(PLAN))
    spec=importlib.util.spec_from_file_location('_identifiable_fixture_oracle',PLAN/'check_response_criteria.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


class IdentifiableContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((PLAN/'states60.json').read_text(encoding='utf-8'))
        cls.v2=json.loads((PLAN/'trajectory_v2.json').read_text(encoding='utf-8'))
        cls.oracle=oracle_module()

    def receipt(self,sample,**updates):
        result=dict(clock=list(sample['clock']),identity=copy.deepcopy(sample['identity']),
            owner_token=sample['clock'][0],phase='OUTSIDE_STEP',pending=0,
            checks=sorted(c.REQUIRED_SOURCE_CHECKS))
        result.update(updates)
        return result

    def historical_pair(self):
        a,b=copy.deepcopy(self.data['states'][:2])
        return a,b

    def fixture(self):
        s=self.data['states'][0]['sample']
        plan=c.compile_trajectory(s['carrier']['pose_xyzw'],s['body_poses']['agv'])
        oracle_plan=self.oracle.make_targets(np.asarray(s['carrier']['pose_xyzw'][:3]))
        return self.oracle.make_fixture(self.data,oracle_plan),plan

    def sample_from_bodies(self,bodies,row,baseline_completed=2):
        sample=copy.deepcopy(self.data['states'][0]['sample'])
        sample['clock']=[baseline_completed+row,(baseline_completed+row)*c.H]
        decoded={name:self.oracle.decoded(packet) for name,packet in bodies.items()}
        sample['root_pose']=decoded['root'][0].tolist()
        sample['root_link_velocity_w']=decoded['root'][1].tolist()
        sample['root_com_velocity_w']=bodies['root']['com_twist_world'][:]
        sample['body_poses']['agv']=decoded['agv'][0].tolist()
        sample['body_link_velocity_w'][0]=decoded['agv'][1].tolist()
        sample['body_com_velocity_w'][0]=bodies['agv']['com_twist_world'][:]
        sample['carrier'].update(pose=decoded['carrier'][0].tolist(),pose_xyzw=bodies['carrier']['pose_xyzw'][:],
            com_velocity_w=bodies['carrier']['com_twist_world'][:],link_velocity_w=decoded['carrier'][1].tolist(),
            clock=sample['clock'][:])
        return sample

    def evaluate_formal_fixture(self,fixture,plan):
        baseline=self.sample_from_bodies(fixture['baseline'],0)
        previous=baseline;stop=None;results=[]
        for row in fixture['rows']:
            i=row['row_index'];sample=self.sample_from_bodies(row['bodies'],i)
            result=c.response_metrics(baseline,previous,sample,row=i,plan=plan,stop_baseline=stop)
            results.append(result)
            if i==83:stop=sample
            previous=sample
        return results

    def test_profile_isolation_and_all_99_clock_positions(self):
        self.assertEqual(c.CASE,'MOUNTED_IDENTIFIABLE_TRANSLATION')
        self.assertEqual(c.LIMITS['total_physics'],99)
        self.assertEqual(c.SAMPLE_LIMIT,95)
        self.assertEqual(old.LIMITS['target_calls'],0)
        self.assertEqual(old_drive.motion_contract()['target_calls'],0)
        with self.assertRaises(ValueError):c.require_case(old.CASE)
        for baseline in (2,3,4):
            submissions=[];consumed=[];stopped=[]
            for row in range(92):
                spec=c.row_contract(baseline,row)
                self.assertEqual(spec['absolute_completed'],baseline+row)
                if spec['submit_target_index'] is not None:submissions.append(spec['submit_target_index'])
                if spec['consumed_target_index'] is not None:consumed.append(spec['consumed_target_index'])
                if spec['phase']=='NO_SUBMISSION':stopped.append(row)
            self.assertEqual(submissions,list(range(83)))
            self.assertEqual(consumed,list(range(83)))
            self.assertEqual(stopped,list(range(84,92)))
            self.assertLessEqual(c.row_contract(baseline,91)['last_possible_completed_with_four_drain'],99)
        self.assertTrue(c.completion_counts(attempted=83,returned=83,consumed=83,measurements=91,no_submission=8)['passed'])
        for field in ('returned','consumed','measurements','no_submission'):
            counts=dict(attempted=83,returned=83,consumed=83,measurements=91,no_submission=8);counts[field]-=1
            self.assertFalse(c.completion_counts(**counts)['passed'])

    def test_compilation_matches_v2_bytes_and_preserves_fresh_quaternion(self):
        sample=self.data['states'][0]['sample']
        plan=c.compile_trajectory(sample['carrier']['pose_xyzw'],sample['body_poses']['agv'])
        for field,key in (('targets','target_float32_xyz'),('offsets','design_offset_m'),
                ('design','target_float64_design_xyz'),('velocity','u_cmd_world_mps'),('acceleration','a_cmd_world_mps2')):
            expected=np.asarray([row[key] for row in self.v2['targets']],dtype=plan[field].dtype)
            self.assertEqual(plan[field].tobytes(),expected.tobytes())
        self.assertEqual(plan['targets_xyzw'].shape,(83,7))
        self.assertEqual(plan['targets_xyzw'].dtype,np.float32)
        self.assertEqual(plan['metrics']['full_coordinate_acceleration_bound_mps2'],0.02941398658447769)
        for x in (-1.,-.5,0.,.5,1.):
            B0=np.array([x,0.,.053,0.,0.,np.sin(.2),np.cos(.2)],dtype=np.float32)
            A0=c._xyzw(B0)
            compiled=c.compile_trajectory(B0,A0)
            np.testing.assert_array_equal(compiled['targets_xyzw'][:,3:],np.tile(B0[3:],(83,1)))
            self.assertLess(compiled['metrics']['max_acceleration_mps2'],.05)
            self.assertGreater(compiled['metrics']['central_margin_after_two_end_allowance_mps'],0)
            B0[3:]*=-1
            flipped=c.compile_trajectory(B0,A0)
            self.assertLess(c.pc.pose_error(c._xyzw(flipped['targets_xyzw'][0]),A0)[1],1e-12)
        for bad in ([1.01,0.,.053,0.,0.,0.,1.],[float('nan'),0.,.053,0.,0.,0.,1.],
                [.123456789123,0.,.053,0.,0.,0.,1.]):
            with self.assertRaises(ValueError):c.compile_trajectory(bad,np.eye(4))

    def test_two_velocity_models_direct_formal_response_functions(self):
        for phase in ('interval_average','analytic_endpoint'):
            with self.subTest(phase=phase):
                fixture,plan=self.fixture()
                if phase=='analytic_endpoint':
                    for row in fixture['rows']:
                        u=min(row['row_index']-1,c.N)/c.N
                        vx=30*c.D/(c.N*c.H)*u*u*(1-u)*(1-u)
                        for name,p in row['bodies'].items():
                            pose,_=self.oracle.decoded(p)
                            row['bodies'][name]=self.oracle.packet(name,pose,np.array([vx,0.,0.,0.,0.,0.]),
                                np.asarray(p['com_local']),row['row_index'],fixture['expected_identity'])
                results=self.evaluate_formal_fixture(fixture,plan)
                self.assertEqual(len(results),91)
                self.assertTrue(all(r['passed'] for r in results),[r['failures'] for r in results if not r['passed']][:1])
                self.assertEqual([r['row'] for r in results if r['central_velocity_witness']],[40,41,42,43])
                self.assertEqual(sum(r['old_readiness_observation'] for r in results[83:]),8)
                # Eight qualifying observations contain seven internal adjacent pairs.
                self.assertEqual(sum(a['old_readiness_observation'] and b['old_readiness_observation']
                    for a,b in zip(results[83:-1],results[84:])),7)

    def test_eight_admission_negative_families_and_permitted_contact(self):
        a,b=self.historical_pair();sa=a['sample'];sb=b['sample']
        self.assertTrue(c.admission_metrics(sa,sb,previous_receipt=self.receipt(sa),current_receipt=self.receipt(sb))['passed'])
        initial=c.admission_metrics(None,sa,previous_receipt=None,current_receipt=self.receipt(sa))
        self.assertFalse(initial['passed']);self.assertEqual(initial['failures'][0]['gate'],'need_previous_valid_sample')
        frozen=c.freeze_targets(a['drive_targets'])
        passed=[]
        for name in ('agv_excess_first_interval_residual','carrier_residual_independent','authored_target_changed',
                'wrong_clock','unsafe_mount','pair_time_error_1ns','controller_generation_changed','previous_state_invalid'):
            current=copy.deepcopy(sb);prior=copy.deepcopy(sa)
            rp=self.receipt(prior);rc=self.receipt(current)
            with self.subTest(name=name):
                if name=='agv_excess_first_interval_residual':current['body_link_velocity_w'][0][0]=.01
                elif name=='carrier_residual_independent':current['carrier']['link_velocity_w'][1]=.01
                elif name=='wrong_clock':rc['phase']='INSIDE_STEP'
                elif name=='pair_time_error_1ns':current['clock'][1]+=1e-9;rc['clock']=current['clock'][:]
                elif name=='previous_state_invalid':rp['checks'].remove('geometry_envelope')
                elif name=='unsafe_mount':
                    current['root_pose'][0][3]+=.001
                    self.assertFalse(c.source_pose_metrics(current)['passed'])
                elif name=='authored_target_changed':
                    target=copy.deepcopy(b['drive_targets']);target['position']['packet']['values'][0][0]=float(np.float32(.001))
                    self.assertFalse(c.unchanged_arm_state(b['controller'],a['controller'],target,frozen)['passed'])
                    passed.append(name);continue
                elif name=='controller_generation_changed':
                    ctrl=copy.deepcopy(b['controller']);ctrl['generation']=1
                    self.assertFalse(c.unchanged_arm_state(ctrl,a['controller'],b['drive_targets'],frozen)['passed'])
                    passed.append(name);continue
                self.assertFalse(c.admission_metrics(prior,current,previous_receipt=rp,current_receipt=rc)['passed'])
                passed.append(name)
        self.assertEqual(len(passed),8)
        # Contract imposes no extra zero-contact gate; original <=0.1 N contact
        # execution is a completed source check, independently tested in runtime.
        self.assertIn('contacts',c.REQUIRED_SOURCE_CHECKS)
        self.assertTrue(c.admission_metrics(sa,sb,previous_receipt=self.receipt(sa),current_receipt=self.receipt(sb))['passed'])
        # COM cannot substitute: alter COM only; link-origin budget is unchanged.
        shifted=copy.deepcopy(sb);shifted['carrier']['com_velocity_w'][0]=10.;shifted['body_com_velocity_w'][0][0]=10.
        self.assertEqual(c.residual_budget(sb),c.residual_budget(shifted))

    def test_twenty_response_negative_families_call_formal_functions(self):
        rejected=[]
        for name,kind in (('carrier_moves_agv_stationary','stationary'),('old_passive_scale_only','passive_only'),
                ('wrong_direction','wrong_direction'),('half_amplitude','half_gain'),('old_mount_tracking_accepts_15_percent_lag','slow_separation')):
            with self.subTest(name=name):
                fixture,plan=self.fixture();self.oracle.replace_body_motion(fixture,kind,self.data)
                results=self.evaluate_formal_fixture(fixture,plan)
                self.assertTrue(any(not r['passed'] for r in results));rejected.append(name)
        fixture,plan=self.fixture()
        baseline=self.sample_from_bodies(fixture['baseline'],0)
        prior=self.sample_from_bodies(fixture['rows'][38]['bodies'],39)
        current=self.sample_from_bodies(fixture['rows'][39]['bodies'],40)
        for name,missing in (('submitted_cache_as_actual','native_layout'),('unknown_native_velocity_reference','instantaneous_twist'),
                ('missing_actual_hard_checks','geometry_envelope'),('true_reentrant_callback','identity_clock')):
            # These are receipt-consumer tests, not authentication of arbitrary
            # synthetic source tags. Actual getter/owner ports have runtime tests.
            with self.subTest(name=name):
                receipt=self.receipt(current);receipt['checks'].remove(missing)
                self.assertFalse(c.source_receipt_metrics(current,receipt)['passed']);rejected.append(name)
        for name in ('stale_native_clock','wrong_stage_identity','wrong_body_identity','illegal_owner_sequence'):
            with self.subTest(name=name):
                altered=copy.deepcopy(current);receipt=self.receipt(altered)
                if name=='stale_native_clock':altered['clock']=prior['clock'][:]
                elif name=='wrong_stage_identity':altered['identity']['view_object_id']='OTHER_STAGE'
                elif name=='wrong_body_identity':altered['carrier']['identity']['prim_paths']=['/World/OTHER_BODY']
                else:receipt['owner_token']=prior['clock'][0]
                result=c.admission_metrics(prior,altered,previous_receipt=self.receipt(prior),current_receipt=receipt)
                self.assertFalse(result['passed']);rejected.append(name)
        altered=copy.deepcopy(plan);altered['M0']=np.eye(4)
        self.assertFalse(c.response_metrics(baseline,prior,current,row=40,plan=altered)['passed'])
        rejected.append('per_step_mount_recenter')
        for name in ('carrier','agv','root'):
            if name=='carrier':current['carrier']['link_velocity_w']=[0.]*6
            elif name=='agv':current['body_link_velocity_w'][0]=[0.]*6
            else:current['root_link_velocity_w']=[0.]*6
        result=c.response_metrics(baseline,prior,current,row=40,plan=plan)
        self.assertFalse(result['passed']);self.assertIn('carrier_fd_linear_mps',[f['gate'] for f in result['failures']])
        rejected.append('poses_move_native_velocities_all_zero')
        self.assertIsNone(c.row_contract(2,84)['submit_target_index'])
        self.assertFalse(c.completion_counts(attempted=84,returned=84,consumed=83,measurements=91,no_submission=7)['passed'])
        rejected.append('submission_during_no_submission_window')
        stopped=self.sample_from_bodies(fixture['rows'][82]['bodies'],83)
        drift=copy.deepcopy(stopped);drift['clock']=[86,86*c.H]
        for pose in (drift['carrier']['pose'],drift['body_poses']['agv'],drift['root_pose']):pose[0][3]+=100e-6
        result=c.response_metrics(baseline,stopped,drift,row=84,plan=plan,stop_baseline=stopped)
        self.assertIn('agv_no_submission_drift_m',[f['gate'] for f in result['failures']]);rejected.append('post_stop_common_drift')
        for name,distance,intervals,stationary in (('old_5um_single_interval',5e-6,1,True),
                ('old_100um_single_interval',100e-6,1,False),('5um_with_preferred_83_submission_schedule',5e-6,80,True)):
            with self.subTest(name=name):
                alt=self.oracle.make_targets(np.asarray(self.data['states'][0]['sample']['carrier']['pose_xyzw'][:3]),
                    distance=distance,intervals=intervals)
                model=self.oracle.make_fixture(self.data,alt)
                if stationary:self.oracle.replace_body_motion(model,'stationary',self.data)
                results=self.evaluate_formal_fixture(model,plan)
                self.assertTrue(any(not r['passed'] for r in results))
                if distance==100e-6:
                    self.assertTrue(any('base_linear_acceleration_mps2' in [f['gate'] for f in r['failures']] for r in results))
                rejected.append(name)
        self.assertEqual(len(rejected),20);self.assertEqual(len(set(rejected)),20)

    def test_current_and_previous_receipt_strict_binding_not_boolean_labels(self):
        a,b=self.historical_pair();sa=a['sample'];sb=b['sample']
        for fake in (None,{'passed':True,'source_state_valid':True},
                dict(self.receipt(sb),owner_token=True),dict(self.receipt(sb),pending=1)):
            self.assertFalse(c.admission_metrics(sa,sb,previous_receipt=self.receipt(sa),current_receipt=fake)['passed'])
        mismatch=copy.deepcopy(sb);mismatch['clock'][1]+=1e-9
        self.assertFalse(c.admission_metrics(sa,mismatch,previous_receipt=self.receipt(sa),current_receipt=self.receipt(mismatch))['passed'])
        self.assertFalse(c.source_receipt_metrics(sb,dict(self.receipt(sb),checks=['native_layout']))['passed'])

    def test_original_mount_and_tracking_points_are_not_replaced_by_M0(self):
        # 496um carrier-root plus 9um root-agv is permitted by the original
        # separate gates, although carrier-agv is 505um. Do not add a new gate.
        sample=copy.deepcopy(self.data['states'][0]['sample'])
        carrier=np.asarray(sample['carrier']['pose']);root=carrier.copy();agv=carrier.copy()
        root[0,3]+=496e-6;agv[0,3]+=505e-6
        sample['root_pose']=root.tolist();sample['body_poses']['agv']=agv.tolist()
        self.assertTrue(c.source_pose_metrics(sample)['passed'])
        plan=c.compile_trajectory(sample['carrier']['pose_xyzw'],agv)
        self.assertGreater(plan['error_budget']['remaining_propagation_budget_m'],0)
        baseline=copy.deepcopy(sample);baseline['clock']=[2,2*c.H]
        observed=copy.deepcopy(baseline);observed['clock']=[3,3*c.H]
        for key in ('root_link_velocity_w',):observed[key]=[0.]*6;baseline[key]=[0.]*6
        observed['body_link_velocity_w'][0]=[0.]*6;baseline['body_link_velocity_w'][0]=[0.]*6
        result=c.response_metrics(baseline,baseline,observed,row=1,plan=plan)
        self.assertAlmostEqual(result['metrics']['original_root_target_tracking_m']['value'],496e-6)
        self.assertAlmostEqual(result['metrics']['frozen_M0_propagation_m']['value'],0.)
        # Root/carrier final-reference tracking remains present after row83.
        fixture,normal_plan=self.fixture()
        normal_base=self.sample_from_bodies(fixture['baseline'],0)
        stopped=self.sample_from_bodies(fixture['rows'][82]['bodies'],83)
        after=self.sample_from_bodies(fixture['rows'][83]['bodies'],84)
        stop_result=c.response_metrics(normal_base,stopped,after,row=84,plan=normal_plan,stop_baseline=stopped)
        for name in ('carrier','root'):
            self.assertIn('original_'+name+'_target_tracking_m',stop_result['metrics'])


if __name__=='__main__':unittest.main(verbosity=2)

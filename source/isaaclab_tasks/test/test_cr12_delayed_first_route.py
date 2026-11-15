"""Scoped admission checks; copied CPU samples are not native physics proof."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import test_cr12_shared_runtime_integration as native
import test_cr12_shared_requests_camera as shared
import _cr12_task_station_planar_contract as c
from _cr12_demo_spec import current_contract
from _cr12_multi_robot_business_review import BusinessCameraSink


def receipt(sample):
    return dict(clock=list(sample['clock']), identity=copy.deepcopy(sample['identity']),
        owner_token=sample['clock'][0], phase='OUTSIDE_STEP', pending=0, checks=sorted(c.REQUIRED_SOURCE_CHECKS))


def check_delayed_negatives(test, runtime, slot):
    """Use the exact step14 actual/receipt/plan from the lifecycle regression."""
    previous, sample, plan = slot.previous, slot.sample, slot.plan
    def check(a=previous, b=sample, p=plan, ra=None, rb=None, origin=None):
        return c.shared_first_route_admission_metrics(a,b,plan=p,
            previous_receipt=slot.previous_receipt if ra is None else ra,
            current_receipt=slot.receipt if rb is None else rb,
            team_origin=runtime.business_origin if origin is None else origin)
    good=check()
    test.assertTrue(good['passed'],good)
    test.assertEqual(set(good['budgets']),{'carrier','agv'})
    for case in ('stale_receipt','identity','nonadjacent','baseline','residual'):
        with test.subTest(delayed_negative=case):
            a,b,p,ra,rb=map(copy.deepcopy,(previous,sample,plan,slot.previous_receipt,slot.receipt))
            if case=='stale_receipt':rb['clock']=list(previous['clock'])
            if case=='identity':rb['identity']={}
            if case=='nonadjacent':a['clock']=[sample['clock'][0]-2,sample['clock'][1]-2*c.H];ra['clock']=list(a['clock'])
            if case=='baseline':p['B0_xyzw'][0]+=.0001
            if case=='residual':
                speed=(.1-p['quantization']['linear_Aq_mps2']-2*5e-6/c.H)*c.H+1e-6
                b['carrier']['link_velocity_w'][0]=speed
            result=check(a,b,p,ra,rb)
            test.assertFalse(result['passed'],case)
            if case=='residual':test.assertIn('carrier_start_linear_budget',[x['gate'] for x in result['failures']])
    for origin in ([1,c.H],[14,14*c.H],[2,0.]):
        with test.subTest(invalid_team_origin=origin),test.assertRaises(ValueError):check(origin=origin)
    wrong=copy.deepcopy(plan);wrong['continuation']=True
    with test.assertRaises(ValueError):check(p=wrong)
    for binding in (None,copy.copy(slot.binding)):
        with test.assertRaises(RuntimeError):runtime.bridge.require_task_write(slot.robot,binding,step=sample['clock'][0])
    with test.assertRaises(RuntimeError):runtime.bridge.require_task_write(slot.robot,slot.binding,step=sample['clock'][0]-1)


class DelayedFirstRouteTests(unittest.TestCase):
    def test_original_fresh_window_and_profile_stay_strict(self):
        path=Path(__file__).resolve().parents[3]/'logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/first_boundary_checks.json'
        first=json.loads(path.read_text())
        baseline=first['source']['base_points'];baseline['carrier']['pose_xyzw']=first['source']['carrier_packet_xyzw']
        plan=c.compile_trajectory(baseline)
        for step in (1,2,3,4,5,14):
            with self.subTest(step=step):
                a,b=copy.deepcopy(baseline),copy.deepcopy(baseline)
                a['clock']=[step-1,(step-1)*c.H];b['clock']=[step,step*c.H]
                value=c.admission_metrics(a,b,previous_receipt=receipt(a),current_receipt=receipt(b),plan=plan)
                self.assertEqual(value['passed'],2<=step<=4,value)
                with self.assertRaises(ValueError):
                    c.shared_first_route_admission_metrics(a,b,previous_receipt=receipt(a),
                        current_receipt=receipt(b),plan=plan,team_origin=[2,2*c.H])

    def test_current_nearest_initial_claims_and_original_origin(self):
        contract=current_contract('staggered-multidirection-demo')
        with patch.object(native,'SharedCameraFixture',lambda **kw:shared.SharedCameraFixture(scenario=contract.load_scenario(),**kw)), \
             patch.object(native,'CpuProfile',lambda scenario:contract), \
             patch.object(native,'BusinessCameraSink',lambda **kw:BusinessCameraSink(scenario=kw['scenario'],method='nearest')):
            f=native.SharedRuntimeFixture()
        self.addCleanup(f.close)
        for _ in range(3):self.assertTrue(f.advance(),f.runtime.first_failure)
        self.assertEqual(f.runtime.business_origin[0],2)
        self.assertEqual([s.requests_started for s in f.runtime.slots],[1,1])
        self.assertTrue(all(s.plan is not None and s.carrier_returns>0 for s in f.runtime.slots))
        self.assertIsNone(f.numeric.failure)
        self.assertFalse(f.business_review.errors)
        f.runtime.bridge.fail(RuntimeError('SYNTHETIC bounded nearest regression end'))

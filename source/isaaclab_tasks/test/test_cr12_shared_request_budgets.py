"""Production pre-call budgets at injected CPU boundary counters; no native App.

The large count prefixes below are synthetic and do not claim that those calls
were executed. The final allowed call and refused next call use real software
ports against explicit NumPy and Camera device doubles.
"""
from fractions import Fraction
import unittest

from test_cr12_shared_requests_camera import SharedCameraFixture, old_camera_event
from test_cr12_shared_requests_control import shared_arm_fixture
from test_cr12_multi_robot_control import goal_fixture
from _cr12_mounted_numpy_adapter import MountedAdapterError


class SharedRequestBudgetTests(unittest.TestCase):
    def test_target_getter_last_allowed_and_next_refused_before_device(self):
        evidence=[]
        for robot,task,limit in ((0,1,23703),(1,2,24377)):
            for kind in ('position','velocity'):
                with self.subTest(robot=robot,kind=kind):
                    f,_,_=shared_arm_fixture(robot,task)
                    a=f.adapter;api='get_dof_'+kind+'_targets';key='articulation.'+api
                    a.calls[key]=limit-1  # Explicit synthetic budget-prefix input.
                    before=f.art.calls.count(api)
                    getattr(a.robot.root_physx_view,api)()
                    self.assertEqual(a.calls[key],limit)
                    self.assertEqual(f.art.calls.count(api),before+1)
                    with self.assertRaisesRegex(MountedAdapterError,'getter budget exhausted'):
                        getattr(a.robot.root_physx_view,api)()
                    self.assertEqual(a.calls[key],limit)
                    self.assertEqual(f.art.calls.count(api),before+1)
                    self.assertIsNotNone(a.first_failure)
                    evidence.append(dict(robot=robot,kind=kind,synthetic_prefix=limit-1,
                        actual_allowed_calls=1,refused_device_calls=0,limit=limit))
        # This new profile allowance does not create a cap on the old profile.
        f,_,_=goal_fixture();api='get_dof_position_targets';key='articulation.'+api
        f.adapter.calls[key]=24377
        getattr(f.adapter.robot.root_physx_view,api)()
        self.assertEqual(f.adapter.calls[key],24378)
        self.evidence=dict(scope='CPU_INJECTED_COUNTER_BOUNDARY',getters=evidence,
            combined_arithmetic_bound=2*(23703+24377),old_profile_unchanged=True)

    def test_off_monitor_last_outer_duplicate_and_per_robot_team_refusal(self):
        evidence=[]
        for robot,prefix,other,reason in ((0,2399,0,'r0'),(1,3599,0,'r1'),(1,2399,2400,'team')):
            with self.subTest(limit=reason):
                f=SharedCameraFixture();self.addCleanup(f.close)
                f.begin();f.start_capture((robot,))
                f.frame+=1;f.source+=Fraction(1,10)
                owner=f.team.owners[robot]
                f.stream.emit(old_camera_event(owner.product_path,f.frame,f.source))
                f.team.accept_snapshot(robot,now=f.wall)
                f.runtimes[robot].source_now=f.source
                f.team.request_off(robot,f.wall)
                f.team.off_outer_attempts.update({robot:prefix,1-robot:other})
                f.frame+=1;f.source+=Fraction(1,30);f.outer+=1;f.wall+=.01
                f.stream.emit(old_camera_event('/Render/SYNTHETIC_VIEWPORT',f.frame,f.source))
                first=f.team.observe_outer(f.outer,f.wall)[robot]
                self.assertTrue(first['render_opportunity']['consumed'])
                self.assertEqual(f.team.off_outer_attempts[robot],prefix+1)
                self.assertEqual(f.team.off_opportunity_consumptions[robot],1)
                repeated=f.team.observe_outer(f.outer,f.wall)[robot]
                self.assertTrue(repeated['render_opportunity']['duplicate_outer'])
                self.assertFalse(repeated['render_opportunity']['consumed'])
                self.assertEqual(f.team.off_outer_attempts[robot],prefix+1)
                self.assertEqual(f.team.off_opportunity_consumptions[robot],1)
                before=owner.global_render_summary()
                with self.assertRaisesRegex(RuntimeError,'OFF observation budget exhausted'):
                    f.team.observe_outer(f.outer+1,f.wall)
                self.assertEqual(owner.global_render_summary(),before)
                self.assertEqual(f.team.off_outer_attempts[robot],prefix+1)
                evidence.append(dict(robot=robot,limit=reason,synthetic_prefix=prefix,
                    synthetic_peer_prefix=other,actual_allowed_outers=1,
                    actual_opportunities=1,duplicate_extra_calls=0,refused_next_device_calls=0))
        self.evidence=dict(scope='CPU_INJECTED_COUNTER_BOUNDARY',off=evidence)


if __name__=='__main__':unittest.main(verbosity=2)

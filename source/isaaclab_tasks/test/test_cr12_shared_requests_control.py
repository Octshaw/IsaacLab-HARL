"""Shared request ordinal/control history; native actual ports are SYNTHETIC."""
import copy
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from test_cr12_arm_positioning_adapter import (Fixture,PD,APPROVED_BODIES,source_fixture,
    ArmPositioningNumpyAdapter,context,receipt)
from test_cr12_multi_robot_control import native_sample,move_clock
from _cr12_shared_task_scenario import load_scenario
from _cr12_multi_robot_control import MultiRobotArmSession,controller_state
from _cr12_arm_positioning_session import ArmPositioningError
from _cr12_mobile_base import se2_pose
from _cr12_native_time import NATIVE_DT


def shared_arm_fixture(robot=1,task=2,*,scenario=None,begin=True):
    scenario=load_scenario() if scenario is None else scenario;f=Fixture();old=f.adapter;f.permutation=None
    from _cr12_demo_spec import motion_for
    from _cr12_speed_integration import work_for
    speed=work_for(scenario,robot)
    if speed:
        f.configuration.ACTUAL_JOINT_SPEED_LIMIT=speed['actual_joint_guard_rad_s']
    f.adapter=ArmPositioningNumpyAdapter(f.sim,f.carrier,info=f.fx.info,model=f.fx.model,
        expected_bodies=APPROVED_BODIES,usd_bodies=f.usd_bodies,configuration=f.configuration,
        selected_pd=PD,ground_path=old.ground_path,clock=f.fx.clock,guard=f.guard,record=lambda row:f.rows.append(copy.deepcopy(row)),
        candidate_profile=scenario.profile,robot_id=robot,execution_scenario=scenario,
        motion_profile=motion_for(scenario.profile,scenario=scenario))
    a=f.adapter;a.capture_context=lambda:context(f);f.art.shared_metatype.dof_types=[0]*6
    initial=a.initialize()['first_sample'];a.start_controller(initial);a.provider.read()
    source=source_fixture()
    for item in source['joints']:
        for prop in item['properties'].values():prop['value']=0.
    a.source_snapshot=source
    f.art.values['get_dof_position_targets']=np.zeros((1,6),np.float32)
    f.art.values['get_dof_velocity_targets']=np.zeros((1,6),np.float32)
    q=np.radians([0,.5,-.5,0,.5,0]);s=native_sample(f,1025,q=q,base=se2_pose(*scenario.station(robot,task)))
    a.drive_target_samples.count=1024;a.capture_drive_targets(s)
    def predicted(actual,proposal):return a.model.sanity_samples(actual['q'],proposal,actual['body_poses']['agv'])
    kw=dict(profile=scenario.profile,scenario=scenario,request=scenario.make_request(a.model,'SYNTHETIC_ONLY',robot,task),
        context=context(f),source_receipt=receipt(s),baseline_completed=2,first_arm_boundary=1025,
        predicted_guard=predicted,source_ref=dict(event='mounted_native_sample',journal_sequence=100))
    if begin:a.begin_arm(s,**kw)
    return f,s,kw


def feedback_steps(f,s,kw,count,*,adapter_endpoints=False):
    """Every synthetic interval runs real prepare/commit/observe; no generation edits."""
    a=f.adapter;session=a.arm_session
    for index in range(count):
        if adapter_endpoints and index in (0,count-1):
            # Real target API/readback on explicit NumPy device doubles.
            if session.command is None:s=native_sample(f,s['clock'][0])
            command=a.prepare_arm(s,context=context(f),source_ref=kw['source_ref'],predicted_guard=kw['predicted_guard'])
            a.submit_prepared_arm(command,s,context=context(f),source_ref=kw['source_ref'])
            s=native_sample(f,s['clock'][0]+1)
        else:
            command=session.prepare(s,context=context(f),source_ref=kw['source_ref'])
            session.committed(command,s,context(f),command['proposal'].q,command['proposal'].dq)
            move_clock(f,s,s['clock'][0]+1)
        session.observe(s,context=context(f),source_ref=kw['source_ref'])
    return s


def finish_positioned_request(f,s,kw):
    session=f.adapter.arm_session
    s=feedback_steps(f,s,kw,600,adapter_endpoints=True)
    if not session.historical_positioned:raise AssertionError('Formal monitor did not qualify synthetic goal')
    session.request_hold_off();session.request_completion_block_hold(session.feedback_count);session.complete_request()
    return s


class SharedRequestControlTests(unittest.TestCase):
    def test_same_controller_third_transport_retarget_and_final_idle_feedback(self):
        f,s,kw=shared_arm_fixture();a=f.adapter;session=a.arm_session;scenario=kw['scenario']
        self.assertIsInstance(session,MultiRobotArmSession);self.assertEqual(a.sample_limit,12700)
        controller=session.controller;initial=controller.initial_q.copy();trust=controller.trust_radians.copy()
        handoffs=[]
        for ordinal,task in enumerate((2,3,0)):
            if ordinal:
                before=controller_state(controller)
                request=scenario.make_request(session.model,'SYNTHETIC_ONLY',1,task)
                session.begin_transport_hold(s,request=request,context=context(f),source_ref=kw['source_ref'],
                    completion_record={'evidence':'SYNTHETIC_OWN_RECEIPT_AND_RETIREMENT','ordinal':ordinal-1},route_targets=903)
                self.assertEqual(before,controller_state(controller));self.assertEqual(session.request_index,ordinal)
                frozen=session.transport_q_hold.copy()
                s=feedback_steps(f,s,kw,903,adapter_endpoints=True)
                np.testing.assert_array_equal(session.transport_q_hold,frozen)
                # This is supplied plant data, not runtime teleport or a dynamics claim.
                s=native_sample(f,s['clock'][0],base=se2_pose(*scenario.station(1,task)))
                session.retarget_positioning(s,context=context(f),source_ref=kw['source_ref'])
                command=session.prepare(s,context=context(f),source_ref=kw['source_ref'])
                self.assertEqual(command['evidence']['reference_time_s'],1/120)
                self.assertEqual(command['evidence']['local_step'],1)
                handoffs.append(dict(ordinal=ordinal,command_before=before['generation'],phase=session.phase,
                    fresh_scanner=session.initial_scanner.tolist(),goal_sha256=request['task']['world_goal_sha256']))
            s=finish_positioned_request(f,s,kw)
            self.assertIs(session.controller,controller)
            self.assertEqual(session.feedback_count,session.commits)
            np.testing.assert_array_equal(controller.initial_q,initial);np.testing.assert_array_equal(controller.trust_radians,trust)
        self.assertEqual(session.request_index,2);self.assertEqual(session.used_task_ids,{0,2,3})
        self.assertEqual(session.command_limit,11673);self.assertEqual(session.request_limit,3)
        with self.assertRaises(ArmPositioningError):session.begin_transport_hold(s,
            request=scenario.make_request(session.model,'SYNTHETIC_ONLY',1,2),context=context(f),source_ref=kw['source_ref'],
            completion_record={'receipt':'SYNTHETIC'},route_targets=903)
        session.enter_idle(s,context=context(f),source_ref=kw['source_ref'],retirement_record={'receipt':'SYNTHETIC_OWN'})
        frozen=session.idle_q_reference.copy()
        def idle_context():
            c=context(f);c['maintenance_scope']=dict(robot_id=1,reference_sha256=session.idle_reference_digest,
                view_identity=copy.deepcopy(c['view_identity']),Ak_identity={'evidence':'SYNTHETIC_CPU_NO_CLAIM'})
            return c
        for _ in range(24):
            command=session.prepare(s,context=idle_context(),source_ref=kw['source_ref'])
            session.committed(command,s,idle_context(),command['proposal'].q,command['proposal'].dq)
            move_clock(f,s,s['clock'][0]+1);session.observe(s,context=idle_context(),source_ref=kw['source_ref'])
        np.testing.assert_array_equal(session.idle_q_reference,frozen)
        self.assertIsNone(session.pending);self.assertIsNone(session.command)
        # Exact root terminal ordering: final own feedback, no new writes, then stop.
        session.stop();self.assertEqual(session.phase,'STOPPED')
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=idle_context(),source_ref=kw['source_ref'])
        self.evidence=dict(label='PRODUCTION_CONTROL_SOFTWARE_SYNTHETIC_ACTUALS',requests=3,handoffs=handoffs,
            same_controller=True,initial_and_trust_unchanged=True,generation=controller.generation,
            feedback=session.feedback_count,pending=session.pending,maintenance_feedback=session.maintenance_feedback,
            command_limit=session.command_limit,source_limit=a.sample_limit)

    def test_reject_pending_wrong_goal_quota_and_old_profile(self):
        f,s,kw=shared_arm_fixture();session=f.adapter.arm_session;scenario=kw['scenario']
        s=finish_positioned_request(f,s,kw)
        request=scenario.make_request(session.model,'SYNTHETIC_ONLY',1,3)
        bad=copy.deepcopy(request);bad['task']['world_goal'][0][3]+=.01
        with self.assertRaises(ValueError):session.begin_transport_hold(s,request=bad,context=context(f),
            source_ref=kw['source_ref'],completion_record={'receipt':'SYNTHETIC'},route_targets=903)
        with self.assertRaises(ArmPositioningError):session.begin_transport_hold(s,request=request,context=context(f),
            source_ref=kw['source_ref'],completion_record={},route_targets=903)
        session.begin_transport_hold(s,request=request,context=context(f),source_ref=kw['source_ref'],
            completion_record={'receipt':'SYNTHETIC'},route_targets=903)
        command=session.prepare(s,context=context(f),source_ref=kw['source_ref'])
        session.committed(command,s,context(f),command['proposal'].q,command['proposal'].dq)
        with self.assertRaises(ArmPositioningError):session.retarget_positioning(s,context=context(f),source_ref=kw['source_ref'])
        self.assertIsNotNone(session.pending)
        # Old profile retains its input and two-request cap; no shared fallback.
        from test_cr12_multi_robot_control import goal_fixture
        legacy,_,_=goal_fixture();self.assertEqual(legacy.adapter.arm_session.request_limit,2)
        self.assertEqual(legacy.adapter.arm_session.command_limit,4653)


if __name__=='__main__':unittest.main(verbosity=2)

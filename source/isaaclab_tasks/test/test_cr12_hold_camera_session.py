"""Short SYNTHETIC boundary fixtures: no route replay, native or Camera calls."""
from __future__ import annotations
import copy
import unittest
import numpy as np
from test_cr12_arm_positioning_session import session_fixture, context
from test_cr12_arm_positioning_contract import fixture as response_fixture
from _cr12_arm_positioning_session import HOLD_PROFILE, ArmPositioningError, controller_state
import _cr12_arm_positioning_contract as contract
import _cr12_acceleration_diagnostic_contract as acceleration
from _cr12_native_time import NATIVE_DT


def seeded_boundary(n_p=600):
    """Explicit synthetic monitor/controller state just before dynamic success."""
    f,s,session,kw=session_fixture(goal_state=True,profile=HOLD_PROFILE)
    n=n_p-1
    session.commits=session.feedback_count=session.proposals=n
    session.controller.generation=n
    session.controller._previous=np.asarray(s['q'],np.float32)
    session.expected_controller=controller_state(session.controller)
    session.monitor.last_step=n
    session.monitor.stable_count=120
    session.monitor.stable_start=(n_p-120)*NATIVE_DT
    session.monitor.progress_start=n*NATIVE_DT
    session.monitor.progress_rho=0.
    f.fx.tick=session.c0+n;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
    return f,s,session,kw


def advance(f,s,session,kw):
    command=session.prepare(s,context=context(f),source_ref=kw['source_ref'])
    proposal=command['proposal']
    session.committed(command,s,context(f),proposal.q,proposal.dq)  # SYNTHETIC CPU commit only.
    f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
    return session.observe(s,context=context(f),source_ref=kw['source_ref'])


class HoldCameraSessionTests(unittest.TestCase):
    def test_dynamic_success_same_controller_and_original_reference(self):
        for n_p in (600,777,960):
            with self.subTest(synthetic_dynamic_success=n_p):
                f,s,session,kw=seeded_boundary(n_p)
                active=session.controller;old=controller_state(session.old_controller)
                initial=active.initial_q.copy();trust=active.trust_radians.copy()
                success=advance(f,s,session,kw)
                self.assertEqual(session.phase,'HOLD_CAPTURE')
                self.assertEqual(session.positioned_at,n_p)
                self.assertTrue(session.historical_positioned)
                self.assertEqual(success['monitor']['status'],'POSE_REACHED')
                self.assertTrue(success['hold']['passed'])
                next_row=advance(f,s,session,kw)
                self.assertIsNone(next_row['monitor'])
                self.assertEqual(next_row['phase_context']['execution_phase'],'HOLD_CAPTURE')
                self.assertTrue(next_row['hold']['passed'])
                np.testing.assert_array_equal(next_row['reference'],success['reference'])
                self.assertIs(session.controller,active)
                np.testing.assert_array_equal(active.initial_q,initial)
                np.testing.assert_array_equal(active.trust_radians,trust)
                self.assertEqual(controller_state(session.old_controller),old)
                self.assertEqual(active.generation,n_p+1)
                self.assertEqual(session.monitor.last_step,n_p)

    def test_hold_loss_is_sticky_request_failure_not_invalid_controller(self):
        f,s,session,kw=seeded_boundary();advance(f,s,session,kw)
        s['dq']=np.full(6,.011)  # Below original .25 control guard, above .01 capture hold.
        row=advance(f,s,session,kw)
        self.assertFalse(row['hold']['passed']);self.assertIsNone(session.failure)
        first=copy.deepcopy(session.hold_failure)
        session.request_hold_off()
        s['dq']=np.zeros(6);row=advance(f,s,session,kw)
        self.assertTrue(row['hold']['passed']);self.assertEqual(session.hold_failure,first)
        self.assertTrue(session.historical_positioned);self.assertEqual(session.phase,'HOLD_OFF')
        session.stop(ValueError('SYNTHETIC source invalid'))
        self.assertTrue(session.historical_positioned);self.assertTrue(session.positioned)
        self.assertEqual(session.phase,'STOPPED')
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=context(f),source_ref=kw['source_ref'])

    def test_prepared_command_cannot_cross_a_phase_transition(self):
        f,s,session,kw=seeded_boundary();advance(f,s,session,kw)
        command=session.prepare(s,context=context(f),source_ref=kw['source_ref'])
        session.request_hold_off()
        with self.assertRaises(ArmPositioningError):session.validate_command(command,s,context(f))
        self.assertEqual(session.controller.generation,600);self.assertIsNone(session.pending)

    def test_final_feedback_once_pending_and_no_new_command(self):
        f,s,session,kw=seeded_boundary();advance(f,s,session,kw)
        session.request_hold_off()
        command=session.prepare(s,context=context(f),source_ref=kw['source_ref']);p=command['proposal']
        session.committed(command,s,context(f),p.q,p.dq)
        phase=session.request_final_feedback()
        self.assertEqual(phase['final_feedback_command_id'],601)
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=context(f),source_ref=kw['source_ref'])
        f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
        row=session.observe(s,context=context(f),source_ref=kw['source_ref'])
        self.assertEqual(row['execution_phase'],'FINAL_FEEDBACK');self.assertIsNone(session.pending)
        self.assertEqual(session.phase,'STOPPED');self.assertTrue(session.historical_positioned)
        with self.assertRaises(ArmPositioningError):session.observe(s,context=context(f),source_ref=kw['source_ref'])
        f,s,session,kw=seeded_boundary();advance(f,s,session,kw);session.request_hold_off()
        self.assertEqual(session.request_final_feedback()['execution_phase'],'STOPPED')
        self.assertEqual(session.controller.generation,600)

    def test_dynamic_domains_and_1801_only_pending_feedback(self):
        contexts=[(1024,dict(execution_phase='ARM_POSITIONING',positioned_at=None,hold_off_started_at=None,final_feedback_command_id=None)),
            (1624,dict(execution_phase='HOLD_CAPTURE',positioned_at=600,hold_off_started_at=None,final_feedback_command_id=None)),
            (2583,dict(execution_phase='HOLD_CAPTURE',positioned_at=960,hold_off_started_at=None,final_feedback_command_id=None)),
            (2823,dict(execution_phase='HOLD_OFF',positioned_at=960,hold_off_started_at=1560,final_feedback_command_id=None)),
            (2824,dict(execution_phase='FINAL_FEEDBACK',positioned_at=960,hold_off_started_at=1560,final_feedback_command_id=1801))]
        for row,ctx in contexts:
            with self.subTest(row=row):
                self.assertEqual(acceleration.phase_for_row(row,HOLD_PROFILE,phase_context=ctx),ctx['execution_phase'])
        for row,ctx in ((1984,contexts[0][1]),(1623,contexts[1][1]),(2584,contexts[2][1]),
                        (2824,contexts[3][1]),(2825,contexts[4][1])):
            with self.subTest(invalid=row),self.assertRaises(ValueError):
                acceleration.phase_for_row(row,HOLD_PROFILE,phase_context=ctx)
        with self.assertRaises(ValueError):acceleration.phase_for_row(1024,HOLD_PROFILE)
        self.assertEqual(acceleration.phase_for_row(1023,HOLD_PROFILE),'PARK')
        with self.assertRaises(ValueError):acceleration.phase_for_row(1984,acceleration.ARM_PROFILE)
        self.assertEqual(acceleration.policy_manifest(HOLD_PROFILE)['affected_rows'],[1,2824])

    def test_real_session_last_1801_feedback_uses_separate_phase(self):
        f,s,session,kw=seeded_boundary(960);advance(f,s,session,kw)
        # SYNTHETIC endpoint fixture, not a 840-step simulation/replay.
        session.commits=session.feedback_count=session.proposals=1800
        session.controller.generation=1800;session.expected_controller=controller_state(session.controller)
        session.phase='HOLD_OFF';session.hold_off_started_at=1560
        f.fx.tick=session.c0+1800;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
        command=session.prepare(s,context=context(f),source_ref=kw['source_ref']);p=command['proposal']
        session.committed(command,s,context(f),p.q,p.dq)
        self.assertEqual(session.controller.generation,1801)
        session.request_final_feedback()
        f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
        row=session.observe(s,context=context(f),source_ref=kw['source_ref'])
        self.assertEqual(row['command_id'],1801);self.assertEqual(row['execution_phase'],'FINAL_FEEDBACK')
        self.assertIsNone(row['monitor']);self.assertIsNone(session.pending)
        self.assertEqual(session.monitor.last_step,960)
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=context(f),source_ref=kw['source_ref'])

    def test_active_receipt_binds_dynamic_phase_and_keeps_all_source_checks(self):
        data=response_fixture(2824,b=4);sample=data[2]
        receipt=dict(clock=sample['clock'],identity=sample['identity'],phase='OUTSIDE_STEP',pending=0,
            owner_token=sample['clock'][0],profile=HOLD_PROFILE,execution_phase='FINAL_FEEDBACK',
            positioned_at=960,hold_off_started_at=1560,final_feedback_command_id=1801,
            checks=sorted(contract.ACTIVE_SOURCE_CHECKS),controller_generation=1801,last_committed_command_id=1801,
            acceleration=dict(profile=HOLD_PROFILE,policy_version=acceleration.VERSION,
                policy=acceleration.RECORD_MODEL_BUDGET_EVENT,interval_ref=dict(
                    event='task_station_planar_acceleration_interval',journal_sequence=5,
                    clock=sample['clock'],row=2824)))
        self.assertTrue(contract.active_source_receipt_metrics(sample,receipt)['passed'])
        for key,value in (('positioned_at',600),('hold_off_started_at',1559),
                          ('final_feedback_command_id',1800),('execution_phase','HOLD_OFF'),
                          ('controller_generation',1800)):
            bad=copy.deepcopy(receipt);bad[key]=value
            with self.subTest(key=key):self.assertFalse(contract.active_source_receipt_metrics(sample,bad)['passed'])
        bad=copy.deepcopy(receipt);bad['checks'].remove('contacts')
        self.assertFalse(contract.active_source_receipt_metrics(sample,bad)['passed'])

    def test_cross_phase_pair_acceleration_and_active_geometry_contract_remain(self):
        acc=acceleration.AccelerationAccumulator('SYNTHETIC',profile=HOLD_PROFILE)
        for row,phase in ((1623,'ARM_POSITIONING'),(1624,'HOLD_CAPTURE')):
            data=response_fixture(row)
            scope=data[-1];scope.update(profile=HOLD_PROFILE,phase=phase,execution_phase=phase,
                positioned_at=None if phase=='ARM_POSITIONING' else 600,
                hold_off_started_at=None,final_feedback_command_id=None)
            data[2]['root_link_velocity_w'][0]=.0009
            response=contract.active_response_metrics(data[0],data[1],data[2],row=row,
                plan=data[3],stop_baseline=data[4],acceleration_scope=scope)
            self.assertTrue(response['passed']);self.assertEqual(response['phase'],phase)
            observation=acceleration.evaluate_acceleration(data[1],data[2],scope=scope,
                policy=acceleration.RECORD_MODEL_BUDGET_EVENT)
            acc.observe(observation)
        summary=acc.summary()
        self.assertEqual(summary['observed_interval_count'],2)
        self.assertEqual(summary['coverage_gap_count'],0)
        self.assertEqual(summary['longest_consecutive_deviation_intervals'],2)
        self.assertEqual(summary['acceleration_model_consistency'],'DEVIATION')
        self.assertEqual(set(summary['phase_event_counts']),{'ARM_POSITIONING','HOLD_CAPTURE'})

    def test_adapter_new_profile_limit_and_prefix_registration(self):
        from test_cr12_arm_positioning_adapter import adapter_fixture
        from _cr12_sleep_off_observation import SleepOffObservations
        from _cr12_sleep_off_override import HOLD_PROFILE as override_profile
        f,s,kw=adapter_fixture(profile=HOLD_PROFILE)
        self.assertEqual(f.adapter.sample_limit,2828)
        f.adapter.begin_arm(s,**kw)
        self.assertEqual(f.adapter.arm_session.profile,HOLD_PROFILE)
        self.assertEqual(f.adapter.arm_summary()['profile'],HOLD_PROFILE)
        self.assertEqual(SleepOffObservations(profile=HOLD_PROFILE).profile,HOLD_PROFILE)
        self.assertEqual(override_profile,HOLD_PROFILE)


if __name__=='__main__':unittest.main()

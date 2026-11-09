"""Formal M2 math/ports with explicit SYNTHETIC actuals; no App/native runtime."""
from __future__ import annotations
import copy
import math
import unittest
from unittest.mock import patch
import numpy as np
from test_cr12_arm_positioning_adapter import adapter_fixture,context,receipt
from _cr12_multi_robot_control import MultiRobotArmSession,make_prediction_guard,validate_slot_source
from _cr12_multi_robot_fixture import PROFILE,station,initial_station,make_request
from _cr12_task_station_planar_handoff import digest
from _cr12_native_time import NATIVE_DT
from _cr12_mobile_base import se2_pose
import _cr12_task_station_planar_contract as route
import _cr12_pose_control as pc
import _cr12_identifiable_translation_contract as source_contract
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_shared_speed_margin_profile as shared_profile


def move_clock(f,sample,step):
    f.fx.tick=step;f.fx.time=step*NATIVE_DT;sample['clock']=[step,f.fx.time]
    sample['carrier']['clock']=list(sample['clock'])


def native_sample(f,step,*,q=None,base=None):
    """Change only explicit synthetic plant ports, then use the real provider."""
    targets={key:f.art.values[key].copy() for key in
        ('get_dof_position_targets','get_dof_velocity_targets')}
    f.fx.tick=step;f.fx.time=step*NATIVE_DT
    if q is not None:f.fx.q=np.asarray(q,dtype=float).copy()
    root=f.fx.root if base is None else base
    f.fx.carrier_pose=root.copy();f.fx.state(root,np.zeros(6));f.refresh_parameters()
    f.art.values.update(targets)
    return f.adapter.provider.read()


def goal_fixture(*,begin=True):
    f,s,kw=adapter_fixture(profile=PROFILE)
    q=np.radians((0.,.5,-.5,0.,.5,0.));base=se2_pose(*station(0))
    s=native_sample(f,1164,q=q,base=base)
    kw.update(context=context(f),source_receipt=receipt(s),first_arm_boundary=1164)
    if begin:f.adapter.begin_arm(s,**kw)
    return f,s,kw


class MultiRobotRouteTests(unittest.TestCase):
    def test_actual_near_far_and_reverse_routes_keep_quantized_guards(self):
        rows=[]
        for robot in (0,1):
            for task in (2*robot,2*robot+1):
                for first in (True,False):
                    with self.subTest(robot=robot,task=task,first=first):
                        start=initial_station(robot) if first else station(2*robot+1-(task%2))
                        nominal=se2_pose(*start);packet=route._packet(nominal).astype(np.float32)
                        actual=route._xyzw(packet.astype(float))
                        plan=route.compile_trajectory(packet.astype(float),actual,profile=PROFILE,
                            robot_id=robot,task_id=task,first_route=first)
                        self.assertEqual(plan['target_count'],plan['route_steps']+3)
                        self.assertLessEqual(plan['target_count'],1042 if first else 903)
                        self.assertEqual(plan['metrics']['no_submission'],120 if first else 0)
                        self.assertEqual(plan['quantization']['domain_position_error_bound_m'],math.sqrt(3)*2**-22)
                        self.assertLessEqual(plan['quantization']['linear_Aq_mps2'],.1)
                        np.testing.assert_array_equal(plan['targets_xyzw'][0],packet)
                        np.testing.assert_array_equal(plan['targets_xyzw'][-1],plan['targets_xyzw'][-2])
                        self.assertEqual(plan['delta_yaw_rad']<0,not first and task%2==0)
                        rows.append(dict(robot=robot,task=task,first=first,targets=plan['target_count'],
                            yaw=plan['delta_yaw_rad'],quantization=plan['quantization']))
        self.evidence=dict(label='SYNTHETIC_NOMINAL_ROUTE_INPUTS',routes=rows)

    def test_wrong_robot_and_nonlegal_start_reject_before_any_native_target(self):
        p=route._packet(se2_pose(*initial_station(0))).astype(np.float32).astype(float)
        with self.assertRaises(ValueError):route.compile_trajectory(p,route._xyzw(p),profile=PROFILE,robot_id=1,task_id=0,first_route=True)
        p=route._packet(se2_pose(.2,.2,.053,0)).astype(np.float32).astype(float)
        with self.assertRaises(ValueError):route.compile_trajectory(p,route._xyzw(p),profile=PROFILE,robot_id=0,task_id=0,first_route=True)


class MultiRobotSourceReductionTests(unittest.TestCase):
    """Few copied v2 numeric boundaries; no plant rollout or native claim."""
    @classmethod
    def setUpClass(cls):
        cls.scenario=shared_profile.load_scenario()
        packet=route._packet(se2_pose(*cls.scenario.initial_station(0))).astype(np.float32).astype(float)
        cls.base_pose=route._xyzw(packet)
        cls.plan=route.compile_trajectory(packet,cls.base_pose,profile=shared_profile.CANDIDATE,
            robot_id=0,task_id=1,first_route=True,scenario=cls.scenario,
            planning_policy=shared_profile.PLANNING_POLICY)

    def sample(self,row):
        if row==0:
            carrier=agv=self.base_pose;vc=va=np.zeros(6)
        else:
            index=min(row-1,self.plan['target_count']-1)
            carrier=self.plan['C'][index];agv=self.plan['A'][index]
            before_c=self.base_pose if row==1 else self.plan['C'][min(row-2,self.plan['target_count']-1)]
            before_a=self.base_pose if row==1 else self.plan['A'][min(row-2,self.plan['target_count']-1)]
            vc=route.native.interval_twist(before_c,carrier,route.H)
            va=route.native.interval_twist(before_a,agv,route.H)
        return dict(clock=[2+row,(2+row)*route.H],source='independent_native_getters',
            identity={'test':'SYNTHETIC_ARTICULATION'},root_pose=carrier.copy(),root_link_velocity_w=vc.copy(),
            body_poses={'agv':agv.copy()},body_link_velocity_w=np.array([va]),
            carrier=dict(pose=carrier.copy(),pose_xyzw=route._packet(carrier),link_velocity_w=vc.copy(),
                identity={'test':'SYNTHETIC_CARRIER'}))

    def test_route_reuses_source_math_with_exact_public_response_outputs(self):
        central=self.plan['central_rows'][0];count=self.plan['target_count']
        for row,damaged in ((1,False),(central,False),(count,False),(count+1,False),(central,True)):
            with self.subTest(row=row,damaged=damaged):
                base=self.sample(0);previous=self.sample(row-1);sample=self.sample(row)
                if damaged:
                    sample['root_pose'][0,3]+=.002
                    sample['root_link_velocity_w'][0]+=.2
                stop=self.sample(count) if row>count else None
                pose=source_contract.source_pose_metrics(sample)
                pair=source_contract.pair_metrics(previous,sample)
                response=route.response_metrics(base,previous,sample,row=row,plan=self.plan,stop_baseline=stop)
                inputs=source_contract.plain([base,previous,sample,self.plan])
                # Spies execute the real checks; the public response above is
                # the independent, unreused composition for the same inputs.
                with patch.object(source_contract,'source_pose_metrics',wraps=source_contract.source_pose_metrics) as pose_call, \
                     patch.object(source_contract,'pair_metrics',wraps=source_contract.pair_metrics) as pair_call, \
                     patch.object(route,'source_pose_metrics',wraps=route.source_pose_metrics) as route_pose, \
                     patch.object(route,'pair_metrics',wraps=route.pair_metrics) as route_pair:
                    checked=validate_slot_source(sample,previous,robot_id=0,phase='MOVE',plan=self.plan,
                        route_baseline=base,route_row=row,stop_baseline=stop,scenario=self.scenario)
                self.assertEqual((pose_call.call_count,pair_call.call_count,route_pose.call_count,route_pair.call_count),(1,1,0,0))
                self.assertEqual(checked['pose'],pose);self.assertEqual(checked['pair'],pair)
                self.assertEqual(checked['route'],response)
                self.assertEqual(checked['failures'],pose['failures']+pair['failures']+response['failures'])
                self.assertEqual(checked['passed'],not damaged,checked['failures'])
                self.assertEqual(source_contract.plain([base,previous,sample,self.plan]),inputs)
                self.assertIsNot(checked['pair'],checked['route']['pair'])
                self.assertIsNot(checked['pair']['metrics'],checked['route']['pair']['metrics'])
                self.assertIsNot(checked['pose']['metrics']['original_absolute_mount_m'],
                    checked['route']['metrics']['original_absolute_mount_m'])

    def test_nonroute_checks_and_malformed_source_order_remain(self):
        sample=self.sample(1);previous=self.sample(0)
        for damaged in (False,True):
            with self.subTest(damaged=damaged):
                current=copy.deepcopy(sample)
                if damaged:current['root_pose'][0,3]+=.002
                checked=validate_slot_source(current,previous,robot_id=0,phase='MOVE')
                self.assertIsNone(checked['route'])
                self.assertEqual(checked['pose'],source_contract.source_pose_metrics(current))
                self.assertEqual(checked['pair'],source_contract.pair_metrics(previous,current))
                self.assertEqual(checked['passed'],not damaged)
        first=validate_slot_source(sample,None,robot_id=0,phase='MOVE')
        self.assertTrue(first['passed']);self.assertIsNone(first['pair']);self.assertIsNone(first['route'])
        parked=self.sample(self.plan['target_count'])
        station_checked=validate_slot_source(parked,self.sample(self.plan['target_count']-1),
            robot_id=0,phase='PARK',plan=self.plan,scenario=self.scenario)
        self.assertTrue(station_checked['passed'],station_checked['failures'])
        self.assertIsNone(station_checked['route']);self.assertTrue(station_checked['station']['passed'])
        malformed=copy.deepcopy(sample);malformed['body_link_velocity_w']=np.zeros((1,5))
        with self.assertRaisesRegex(ValueError,'Invalid finite agv twist') as direct:
            source_contract.source_pose_metrics(malformed)
        with self.assertRaises(type(direct.exception)) as checked:
            validate_slot_source(malformed,previous,robot_id=0,phase='MOVE',route_row=1)
        self.assertEqual(str(checked.exception),str(direct.exception))
        with self.assertRaisesRegex(Exception,'Route response needs frozen baseline'):
            validate_slot_source(sample,previous,robot_id=0,phase='MOVE',route_row=1)

    def test_business_acceleration_diagnostic_still_records_without_hard_failure(self):
        base=self.sample(0);previous=self.sample(0);sample=self.sample(1)
        # Under the FD bound but above the model acceleration budget.
        sample['root_link_velocity_w'][0]=.0012
        scope=dict(policy_version=acceleration.VERSION,profile=shared_profile.CANDIDATE,
            attempt_id='SYNTHETIC_CPU_SOURCE_REDUCTION',row=1,phase='MOVE',execution_phase='MOVE',robot_id=0,
            baseline_clock=base['clock'],expected_articulation_identity=sample['identity'],
            expected_carrier_identity=sample['carrier']['identity'],
            admission_ref={'event':'task_station_planar_admission','journal_sequence':1},
            raw_refs={'previous':{'event':'mounted_native_sample','journal_sequence':2},
                'current':{'event':'mounted_native_sample','journal_sequence':3}})
        checked=validate_slot_source(sample,previous,robot_id=0,phase='MOVE',plan=self.plan,
            route_baseline=base,route_row=1,acceleration_scope=scope,scenario=self.scenario)
        response=route.response_metrics(base,previous,sample,row=1,plan=self.plan,
            acceleration_policy=acceleration.RECORD_MODEL_BUDGET_EVENT,acceleration_scope=scope)
        self.assertEqual(checked['route'],response)
        self.assertTrue(checked['passed'],checked['failures'])
        self.assertTrue(checked['pair']['acceleration']['events'])
        self.assertFalse(source_contract.pair_metrics(previous,sample)['passed'])


class MultiRobotControlTests(unittest.TestCase):
    def test_first_prediction_uses_published_session_and_two_preparations_do_not_write(self):
        from test_cr12_multi_robot_native import TeamFixture
        geometry=TeamFixture().context['robots'][0]
        fixtures=[goal_fixture(begin=False),goal_fixture(begin=False)]
        outer={'phase':'ARM_ADMISSION'};records=[];commands=[]
        for f,s,kw in fixtures:
            guard=make_prediction_guard(f.adapter,geometry,records.append)
            kw['predicted_guard']=guard
            f.adapter.begin_arm(s,**kw)
            commands.append(f.adapter.prepare_arm(s,context=context(f),source_ref=kw['source_ref'],predicted_guard=guard))
        self.assertEqual(outer['phase'],'ARM_ADMISSION')
        self.assertEqual([r['evidence']['execution_phase'] for r in records],['ARM_POSITIONING']*4)
        for f,_,_ in fixtures:self.assertEqual(f.adapter.arm_counts['position']['attempted'],0)
        for (f,s,kw),command in zip(fixtures,commands):
            proposals=f.adapter.arm_session.proposals
            f.adapter.submit_prepared_arm(command,s,context=context(f),source_ref=kw['source_ref'])
            self.assertEqual(f.adapter.arm_session.proposals,proposals)
        self.evidence={'label':'SYNTHETIC_INDEPENDENT_ADAPTER_PORTS_REAL_GEOMETRY_AND_CONTROL',
            'outer_phase':'ARM_ADMISSION','actual_session_phase':'ARM_POSITIONING','prepare_all_before_any_write':True}

    def test_task_feedback_idle_real_integrator_disturbance_and_next_request_same_controller(self):
        f,s,kw=goal_fixture();a=f.adapter;session=a.arm_session;source=kw['source_ref']
        self.assertIsInstance(session,MultiRobotArmSession);self.assertEqual(session.c0,1164)
        controller=session.controller;old=copy.deepcopy(session.old_state)
        # Real pure proposals/commits/monitor for a SYNTHETIC positioned prefix;
        # last task command and both idle commands use actual formal adapter ports.
        for n in range(1,600):
            cmd=session.prepare(s,context=context(f),source_ref=source);p=cmd['proposal']
            session.committed(cmd,s,context(f),p.q,p.dq)
            move_clock(f,s,1164+n);session.observe(s,context=context(f),source_ref=source)
        s=native_sample(f,1763)
        command=a.prepare_arm(s,context=context(f),source_ref=source,predicted_guard=kw['predicted_guard'])
        proposals=session.proposals
        tx=a.submit_prepared_arm(command,s,context=context(f),source_ref=source)
        self.assertTrue(tx['committed']);self.assertEqual(session.proposals,proposals)
        s=native_sample(f,1764);session.observe(s,context=context(f),source_ref=source)
        self.assertTrue(session.historical_positioned)
        session.request_hold_off();session.request_completion_block_hold(session.feedback_count);session.complete_request()
        session.enter_idle(s,context=context(f),source_ref=source,retirement_record={'evidence':'SYNTHETIC_CPU_RECEIPT_BOUNDARY'})
        frozen=session.idle_q_reference.copy();previous=controller.previous.copy();native=f.art.values['get_dof_position_targets'][0].copy()
        def idle_context():
            value=context(f);value['maintenance_scope']=dict(robot_id=0,
                reference_sha256=session.idle_reference_digest,view_identity=copy.deepcopy(value['view_identity']),
                Ak_identity={'evidence':'SYNTHETIC_CPU_NO_AUTHORITY_CLAIM'})
            return value
        a.capture_context=idle_context
        first=a.prepare_arm(s,context=idle_context(),source_ref=source,predicted_guard=kw['predicted_guard'])
        p=first['proposal']
        deltas=dict(actual=(p.q.astype(float)-s['q']).tolist(),previous=(p.q.astype(float)-previous).tolist(),
            native_target=(p.q.astype(float)-native).tolist(),dq_cmd=p.dq.tolist())
        self.assertGreater(float(np.max(np.abs(p.dq))),0.)
        self.assertFalse(np.array_equal(p.q,frozen))
        a.submit_prepared_arm(first,s,context=idle_context(),source_ref=source)
        disturbed=s['q'].copy();disturbed[0]+=.001
        s=native_sample(f,1765,q=disturbed)
        session.observe(s,context=idle_context(),source_ref=source)
        second=a.prepare_arm(s,context=idle_context(),source_ref=source,predicted_guard=kw['predicted_guard'])
        self.assertNotEqual(float(second['proposal'].raw_delta[0]),float(first['proposal'].raw_delta[0]))
        a.submit_prepared_arm(second,s,context=idle_context(),source_ref=source)
        s=native_sample(f,1766);session.observe(s,context=idle_context(),source_ref=source)
        np.testing.assert_array_equal(session.idle_q_reference,frozen)
        self.assertFalse(np.shares_memory(session.idle_q_reference,session.controller.previous))
        a.capture_context=lambda:context(f)
        request=make_request(session.model,'SYNTHETIC_ONLY',0,1)
        session.begin_transport_hold(s,request=request,context=context(f),source_ref=source,
            completion_record={'evidence':'SYNTHETIC_NEW_BINDING_BOUNDARY'},route_targets=903)
        self.assertIs(session.controller,controller);self.assertEqual(session.old_state,old)
        self.assertEqual(controller.generation,602)
        self.assertEqual(session.phase,'TRANSPORT_JOINT_HOLD')
        next_command=a.prepare_arm(s,context=context(f),source_ref=source,predicted_guard=kw['predicted_guard'])
        self.assertEqual(next_command['evidence']['local_step'],1)
        self.assertEqual(next_command['evidence']['global_command_id'],603)
        self.evidence=dict(label='REAL_INTEGRATOR_AND_FORMAL_ADAPTER_SYNTHETIC_FEEDBACK',first_idle_deltas=deltas,
            q_ref_idle=frozen.tolist(),same_controller=True,maintenance_commits=session.maintenance_commits,
            maintenance_feedback=session.maintenance_feedback,old_controller_unchanged=True)

    def test_prepared_submission_rejects_changed_source_and_does_not_reprepare(self):
        f,s,kw=goal_fixture();a=f.adapter;source=kw['source_ref']
        command=a.prepare_arm(s,context=context(f),source_ref=source,predicted_guard=kw['predicted_guard'])
        count=a.arm_session.proposals
        damaged=copy.deepcopy(s);damaged['q'][0]+=.0001
        with self.assertRaises(Exception):a.submit_prepared_arm(command,damaged,context=context(f),source_ref=source)
        self.assertEqual(a.arm_session.proposals,count)
        self.assertEqual(a.arm_counts['position']['attempted'],0)

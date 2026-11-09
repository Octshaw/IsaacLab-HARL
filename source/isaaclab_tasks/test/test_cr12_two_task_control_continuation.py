"""Real control APIs with explicitly SYNTHETIC boundary/response fixtures.

No historical trajectory is replayed and no native modules/App are imported.
The near-positioned setup is a numerical fixture, not execution of599 steps.
"""
from __future__ import annotations
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import test_cr12_lifecycle_reconnection_bridge as canonical_q  # Fixed-environment CPU tensors before native import barrier.
from test_cr12_arm_positioning_session import session_fixture, context
import _cr12_pose_control as pc
import _cr12_mobile_base as mobile
import _cr12_task_station_planar_contract as planar
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_arm_positioning_contract as active
from _cr12_arm_positioning_session import controller_state, ArmPositioningError, ArmPositioningSession
from _cr12_task_station_planar_handoff import make_fixture_request,digest
from _cr12_native_time import NATIVE_DT
from _cr12_two_task_fixture import station


def completed_session_fixture(runtime_item=None, *, pending_final=False):
    """Seed599 SYNTHETIC prefix, then real prepare/commit/feedback through609.

    Returns namespace f/sample/session/kw/records. All state and native-shaped
    arrays are CPU doubles. Records are produced at real session boundaries.
    The last two complete source tuples are608/609; no original history claims.
    """
    f,s,session,kw=session_fixture(goal_state=True,profile=acceleration.TWO_TASK_PROFILE)
    r=None
    if runtime_item is not None:
        # Preserve the actual runtime's initialized adapter, views, setter ports
        # and old controller. Only CPU numerical boundary history is seeded.
        r=runtime_item.runtime;f=runtime_item.ports;f.adapter=r.backend
        s=copy.deepcopy(s);s['identity']=copy.deepcopy(r.backend.provider.identity)
        s['carrier']['identity']=copy.deepcopy(r._previous_valid['carrier']['identity'])
        s['q']=np.asarray(s['q'],np.float32).astype(float)
        s['body_poses']=f.fx.model.forward(s['q'],s['root_pose'])
        s['jacobian']=f.fx.model.jacobians(s['q'],s['root_pose'],s['com_local'][-1])[1]
        r._initial_post=2;r._pre=r._post=1025;r._pre_time=r._post_time=1025*NATIVE_DT
        f.fx.tick=1025;f.fx.time=1025*NATIVE_DT
    def current_context():
        if r is None:return context(f)
        clock=r.clock()
        return dict(identity=copy.deepcopy(r.identity),view_identity=r._view_ids(),clock=clock,
            owner=dict(clock=copy.deepcopy(clock),owner_token=clock['post_count'],accepted_sequence=clock['post_count']))
    def set_clock(n):
        f.fx.tick=n;f.fx.time=n*NATIVE_DT;s['clock']=[n,f.fx.time]
        if r is not None:r._pre=r._post=n;r._pre_time=r._post_time=f.fx.time
    if r is not None:
        kw.update(context=current_context(),source_receipt=dict(clock=list(s['clock']),identity=copy.deepcopy(s['identity']),
            phase='OUTSIDE_STEP',pending=0,owner_token=1025,checks=kw['source_receipt']['checks']))
        session=ArmPositioningSession(s,model=f.fx.model,old_controller=r.backend.controller,
            record=r.emit,**kw)
    session.commits=session.feedback_count=session.proposals=599
    session.controller.generation=599
    session.controller._previous=np.asarray(s['q'],np.float32)
    session.expected_controller=controller_state(session.controller)
    session.monitor.last_step=599;session.monitor.stable_count=120
    session.monitor.stable_start=480*NATIVE_DT
    session.monitor.progress_start=599*NATIVE_DT;session.monitor.progress_rho=0.
    set_clock(session.c0+599)
    rows=[]
    def advance():
        cmd=session.prepare(s,context=current_context(),source_ref=dict(event='mounted_native_sample',journal_sequence=f.fx.tick,clock=list(s['clock'])))
        p=cmd['proposal'];session.committed(cmd,s,current_context(),p.q,p.dq)
        set_clock(f.fx.tick+1)
        s['carrier']['clock']=list(s['clock'])
        n=session.controller.generation
        ref=dict(event='mounted_native_sample',journal_sequence=f.fx.tick*10,clock=list(s['clock']))
        receipt=dict(profile=acceleration.TWO_TASK_PROFILE,clock=list(s['clock']),identity=copy.deepcopy(s['identity']),
            phase='OUTSIDE_STEP',pending=0,owner_token=f.fx.tick,checks=sorted(active.ACTIVE_SOURCE_CHECKS),
            controller_generation=n,last_committed_command_id=n,**session.phase_context(),
            acceleration=dict(profile=acceleration.TWO_TASK_PROFILE,policy_version=acceleration.VERSION,
                policy=acceleration.RECORD_MODEL_BUDGET_EVENT,interval_ref=dict(event='task_station_planar_acceleration_interval',
                    journal_sequence=f.fx.tick*10+1,clock=list(s['clock']),row=1023+n)))
        targets=dict(status='COMPLETE',clock=list(s['clock']),expected_command=copy.deepcopy(session.last_committed),
            position=dict(valid=True,packet=dict(values=[session.last_committed['q_cmd']])),
            velocity=dict(valid=True,packet=dict(values=[session.last_committed['dq_cmd']])))
        feedback=session.observe(s,context=current_context(),source_ref=ref)
        rows.append(dict(sample=copy.deepcopy(s),source_receipt=receipt,source_ref=ref,
            record_ref=dict(event='arm_positioning_sample',journal_sequence=f.fx.tick*10+2,clock=list(s['clock'])),
            drive_targets=targets,feedback=feedback))
        return feedback
    advance()
    session.request_hold_off();advance()
    session.request_completion_block_hold(609)
    while session.feedback_count<(608 if pending_final else 609):advance()
    if pending_final:
        # Leave609 genuinely committed and pending. The integration fixture's
        # next actual runtime callback must consume it before C0 is serviced.
        cmd=session.prepare(s,context=current_context(),source_ref=rows[-1]['source_ref'])
        p=cmd['proposal'];session.committed(cmd,s,current_context(),p.q,p.dq)
    else:
        session.complete_request()
    f.adapter.arm_session=session  # explicit physical/session fixture attachment
    f.fx.q=np.asarray(s['q']).copy()
    f.art.values['get_dof_position_targets']=np.asarray([session.last_committed['q_cmd']],np.float32)
    f.art.values['get_dof_velocity_targets']=np.asarray([session.last_committed['dq_cmd']],np.float32)
    for field,api in (('q','get_dof_positions'),('dq','get_dof_velocities')):
        f.adapter.getter_packets['articulation.'+api]['values']=[np.asarray(s[field]).tolist()]
    return SimpleNamespace(f=f,sample=s,session=session,kw=kw,records=rows[-2:],all_short_records=rows)


def attach_runtime_handoff_fixture(item, *, pending_final=False):
    """Explicit SYNTHETIC prefix on the supplied actual runtime; no new owner.

    Parent test must establish real C0/receipt/Camera retirement itself. This
    only seeds skipped physical history and never creates an execution claim.
    Later same-boundary control and actual callbacks use original runtime APIs.
    """
    r=item.runtime
    baseline=copy.deepcopy(r._previous_valid)
    baseline['clock']=[2,2*NATIVE_DT];baseline['carrier']['clock']=list(baseline['clock'])
    v=completed_session_fixture(item,pending_final=pending_final);p=item.ports;s=v.sample;n=s['clock'][0]
    p.fx.q=np.asarray(s['q']).copy();p.fx.carrier_pose=np.asarray(s['carrier']['pose']).copy()
    p.fx.state(np.asarray(s['root_pose']),np.zeros(6));p.refresh_parameters()
    p.carrier.command=p.fx.carrier_pose.copy();p.carrier.velocity=np.zeros(6)
    p.art.values['get_dof_position_targets']=np.asarray([v.session.last_committed['q_cmd']],np.float32)
    p.art.values['get_dof_velocity_targets']=np.asarray([v.session.last_committed['dq_cmd']],np.float32)
    for field,api in (('q','get_dof_positions'),('dq','get_dof_velocities')):
        r.backend.getter_packets['articulation.'+api]['values']=[np.asarray(s[field]).tolist()]
    r.backend.provider.last_sample=copy.deepcopy(s)
    r.backend.provider._captured_sample=None
    r.backend.drive_target_samples.count=n
    r.backend.drive_target_samples.latest=copy.deepcopy(v.records[-1]['drive_targets'])
    contact=copy.deepcopy(r.backend.contact_samples[-1]);contact['clock']=list(s['clock'])
    contact['evidence_kind']='SYNTHETIC_SKIPPED_PREFIX_LAST_CONTACT'
    r.backend.contact_samples.latest=contact;r.backend.contact_samples.count=n
    r.backend.provider.carrier_provider.last_sample=copy.deepcopy(s['carrier'])
    # Cached diagnostic snapshots are explicitly setup projections; next real
    # source read replaces them through the unchanged getters and time gates.
    for provider in (r.backend.provider,r.backend.provider.carrier_provider):
        if isinstance(provider.partial_raw_read,dict):
            provider.partial_raw_read=copy.deepcopy(provider.partial_raw_read)
            provider.partial_raw_read['clock']=list(s['clock'])
            provider.partial_raw_read['evidence_kind']='SYNTHETIC_SKIPPED_PREFIX_CACHE'
    r.baseline=baseline
    if pending_final:
        # This branch executes an actual first-request callback, so retain the
        # explicitly synthetic original route/drift inputs it legitimately
        # consumes. The ordinary handoff fixture does not execute this prefix.
        r.plan=planar.compile_trajectory(baseline)
        r.stop_baseline=copy.deepcopy(s)
        r.stop_baseline['clock']=[905,905*NATIVE_DT]
        r.stop_baseline['carrier']['clock']=list(r.stop_baseline['clock'])
    r._admission=dict(passed=True,evidence_kind='SYNTHETIC_SKIPPED_PREFIX_ADMISSION')
    r.emit(dict(event='task_station_planar_admission',evidence_kind='SYNTHETIC_SKIPPED_PREFIX_ADMISSION',
        baseline=baseline,source='CPU setup; no actual prefix callbacks executed'))
    for row in v.records:
        r.emit(dict(event='mounted_native_sample',sample=row['sample'],
            evidence_kind='SYNTHETIC_CPU_COMPLETE_BOUNDARY',callback=row['sample']['clock'][0]))
        row['source_ref']=copy.deepcopy(r._current_native_ref)
        r.emit(dict(event='arm_positioning_sample',evidence_kind='SYNTHETIC_CPU_COMPLETE_BOUNDARY',
            evidence=dict(status='COMPLETE',sample=row['sample'],source_receipt=row['source_receipt'],
                drive_targets=row['drive_targets'],feedback=row['feedback'])))
        row['record_ref']=dict(event='arm_positioning_sample',clock=list(row['sample']['clock']),
            journal_sequence=r._raw_prefix['last_sequence'])
    r._previous_valid=copy.deepcopy(s);r._previous_receipt=copy.deepcopy(v.records[-1]['source_receipt'])
    r._current_native_ref=copy.deepcopy(v.records[-1]['source_ref'])
    r._previous_native_ref=copy.deepcopy(r._current_native_ref)
    r.validated_source_tail=copy.deepcopy(v.records)
    r.arm_baseline=[1025,1025*NATIVE_DT];r.arm_phase=v.session.phase
    r.arm_last_feedback=copy.deepcopy(v.session.last_feedback)
    r.arm_last_source_ref=copy.deepcopy(v.records[-1]['record_ref'])
    r.protocol_callbacks=r.protocol_callback_attempts=n
    r._seq_entries=r._seq_exits=r._seq_last_exit=n
    r._seq_last_view=r._view_ids()
    r._current=copy.deepcopy(r._current)
    r._current.update(clock=copy.deepcopy(r.clock()),after_clock=copy.deepcopy(r.clock()),
        pose_xyzw=np.asarray(s['carrier']['pose_xyzw']).tolist(),raw_twist=[0.]*6)
    r.last_accepted=copy.deepcopy(r._current)
    r.legacy_callbacks=n;r.last_observed_callback=n
    r._pending_target=None;r._submission_scope=None
    r.target_attempts=r.target_returns=r.responses=r.consumption_observations=903
    r.writer.last=copy.deepcopy(s)
    r._last_sample_clock=list(s['clock'])
    # Original geometry fixture lacked the active-profile kwargs. Its meaning
    # remains expressly synthetic; production geometry is never replaced.
    r.geometry_check=lambda sample,**kwargs:dict(status='PASS',source='SYNTHETIC_CPU_GEOMETRY',clock=list(sample['clock']))
    return v


def handoff_context(f):
    value=context(f)
    value['owner'].update(scope_kind='SAME_BOUNDARY_HANDOFF',owner_token=1000000001,
        original_callback_exited=True)
    return value


def start_transport(value):
    s,f,session=value.sample,value.f,value.session
    request=make_fixture_request(f.fx.model,'SYNTHETIC_ONLY',profile=acceleration.TWO_TASK_PROFILE,task_id=1)
    session.begin_transport_hold(s,request=request,context=handoff_context(f),
        source_ref=value.records[-1]['source_ref'],completion_record={'source':'SYNTHETIC receipt projection; no authority assertion'})
    return request


class TwoTaskControlTests(unittest.TestCase):
    def test_real_adapter_handoff_transaction_and_partial_failure_keep_truth(self):
        for fail_velocity in (False,True):
            with self.subTest(fail_velocity=fail_velocity):
                v=completed_session_fixture();f=v.f;a=f.adapter
                start_transport(v);a.capture_context=lambda:handoff_context(f)
                before=controller_state(v.session.controller)
                if fail_velocity:
                    original=a._authorized_arm_target
                    def fail(kind,*args,**kwargs):
                        if kind=='velocity':raise RuntimeError('SYNTHETIC velocity port failure')
                        return original(kind,*args,**kwargs)
                    a._authorized_arm_target=fail
                    with self.assertRaises(RuntimeError):a.submit_arm(v.sample,context=handoff_context(f),
                        source_ref=v.records[-1]['source_ref'],predicted_guard=lambda *args:None)
                    self.assertEqual(a.arm_last_transaction['setter_returns'],['position'])
                    self.assertFalse(a.arm_last_transaction['committed'])
                    self.assertEqual(controller_state(v.session.controller),before)
                    self.assertIsNone(v.session.pending)
                    self.assertIsNotNone(v.session.failure)
                else:
                    tx=a.submit_arm(v.sample,context=handoff_context(f),source_ref=v.records[-1]['source_ref'],predicted_guard=lambda *args:None)
                    self.assertTrue(tx['committed']);self.assertEqual(tx['command_id'],610)
                    self.assertEqual(tx['setter_returns'],['position','velocity'])
                    self.assertEqual(v.session.pending['command_id'],610)
                    self.assertEqual(v.session.controller.generation,610)

    def test_runtime_preclaim_uses_existing_source_pair_without_getters_or_mutation(self):
        # Import canonical's CPU stubs before its actual runtime constructor.
        from test_cr12_two_task_continuation_runtime import TwoTaskRuntimeFixture
        item=TwoTaskRuntimeFixture();self.addCleanup(item.close)
        self.addCleanup(item.runtime.camera_capture.release)
        item.step();item.outer(1);v=attach_runtime_handoff_fixture(item);r=item.runtime
        self.addCleanup(lambda:r.lifecycle_bridge.fail(RuntimeError('SYNTHETIC finite CPU boundary')))
        request=make_fixture_request(r.backend.model,'SYNTHETIC_ONLY',profile=acceleration.TWO_TASK_PROFILE,task_id=1)
        before=controller_state(v.session.controller);calls=copy.deepcopy(r.backend.calls)
        pair=copy.deepcopy(r.validated_source_tail)
        result=r.prepare_second_transport(v.sample,pair[-1]['source_receipt'],pair[-1]['source_ref'],request)
        self.assertEqual(result['extra_native_calls'],0);self.assertEqual(result['extra_source_reads'],0)
        self.assertEqual(result['plan']['metrics']['measurements'],903)
        self.assertEqual(r.backend.calls,calls);self.assertEqual(controller_state(v.session.controller),before)
        self.assertIsNone(r.second_transport);self.assertEqual(v.session.phase,'REQUEST_COMPLETE')
        for mode in ('source_ref','nonadjacent','native_targets','pending','geometry'):
            with self.subTest(mode=mode):
                r.validated_source_tail=copy.deepcopy(pair);r._pending_target=None
                r.geometry_check=lambda *args,**kwargs:dict(status='PASS')
                ref=copy.deepcopy(pair[-1]['source_ref'])
                if mode=='source_ref':ref['journal_sequence']+=1
                elif mode=='nonadjacent':r.validated_source_tail[0]['sample']['clock'][0]-=1
                elif mode=='native_targets':r.validated_source_tail[-1]['drive_targets']['position']['packet']['values'][0][0]+=.1
                elif mode=='pending':r._pending_target=0
                else:r.geometry_check=lambda *args,**kwargs:dict(status='NOT_ESTABLISHED')
                with self.assertRaises(Exception):r.prepare_second_transport(v.sample,pair[-1]['source_receipt'],ref,request)
                self.assertEqual(controller_state(v.session.controller),before)
                self.assertEqual(r.backend.calls,calls);self.assertIsNone(r.second_transport)

    def test_same_session_joint_hold_and_retarget_keep_global_generation(self):
        v=completed_session_fixture();f,s,session=v.f,v.sample,v.session
        original=session.controller;before=controller_state(original);old_goal=session.goal.copy()
        start_transport(v);q_hold=session.transport_q_hold.copy();g=original.generation
        for i in range(1,904):
            cmd=session.prepare(s,context=handoff_context(f) if i==1 else context(f),source_ref=v.records[-1]['source_ref'])
            self.assertIsNone(cmd['evidence']['reference'])
            self.assertFalse(cmd['evidence']['dls']['world_goal_tracking'])
            self.assertEqual(cmd['evidence']['local_step'],i)
            p=cmd['proposal'];session.committed(cmd,s,handoff_context(f) if i==1 else context(f),p.q,p.dq)
            f.fx.tick+=1;f.fx.time=f.fx.tick*NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
            session.observe(s,context=context(f),source_ref=v.records[-1]['source_ref'])
        self.assertIs(session.controller,original)
        self.assertEqual(original.generation,g+903)
        np.testing.assert_array_equal(original.initial_q,before['initial_q'])
        np.testing.assert_array_equal(original.trust_radians,before['trust_radians'])
        np.testing.assert_array_equal(session.transport_q_hold,q_hold)
        self.assertIsNone(session.pending)
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=context(f),source_ref=v.records[-1]['source_ref'])
        base=mobile.se2_pose(*station(1));s['body_poses']=f.fx.model.forward(s['q'],base)
        s['root_pose']=base;s['jacobian']=f.fx.model.jacobians(s['q'],base,s['com_local'][-1])[1]
        session.retarget_positioning(s,context=context(f),source_ref=v.records[-1]['source_ref'])
        cmd=session.prepare(s,context=context(f),source_ref=v.records[-1]['source_ref'])
        self.assertEqual(cmd['evidence']['local_step'],1)
        self.assertEqual(cmd['evidence']['command_id'],g+904)
        np.testing.assert_array_equal(cmd['evidence']['reference'],session.segment.reference(pc.DT))
        self.assertFalse(np.array_equal(old_goal,session.goal));self.assertFalse(session.positioned)
        self.assertEqual(len(session.completed_task_contexts),1)

    def test_new_handoff_scope_required_without_old_owner_token_reuse(self):
        v=completed_session_fixture();ctx=handoff_context(v.f)
        request=make_fixture_request(v.f.fx.model,'SYNTHETIC_ONLY',profile=acceleration.TWO_TASK_PROFILE,task_id=1)
        v.session.begin_transport_hold(v.sample,request=request,context=ctx,source_ref=v.records[-1]['source_ref'],completion_record={'synthetic':True})
        bad=copy.deepcopy(ctx);bad['owner']['original_callback_exited']=False
        with self.assertRaises(ArmPositioningError):v.session.prepare(v.sample,context=bad,source_ref=v.records[-1]['source_ref'])
        old=copy.deepcopy(ctx);old['owner']['owner_token']=old['owner']['accepted_sequence']
        with self.assertRaises(ArmPositioningError):v.session.prepare(v.sample,context=old,source_ref=v.records[-1]['source_ref'])
        cmd=v.session.prepare(v.sample,context=ctx,source_ref=v.records[-1]['source_ref'])
        self.assertEqual(cmd['evidence']['global_command_id'],610)
        self.assertEqual(cmd['evidence']['local_step'],1)

    def test_original_failure_and_pending_block_second_transport(self):
        for mode in ('failure','pending','wrongtask'):
            with self.subTest(mode=mode):
                v=completed_session_fixture();before=controller_state(v.session.controller)
                if mode=='failure':v.session.stop(ValueError('SYNTHETIC sticky'))
                elif mode=='pending':v.session.pending={'command_id':610}
                request=make_fixture_request(v.f.fx.model,'SYNTHETIC_ONLY',profile=acceleration.TWO_TASK_PROFILE,task_id=0 if mode=='wrongtask' else 1)
                with self.assertRaises(ArmPositioningError):v.session.begin_transport_hold(v.sample,request=request,
                    context=handoff_context(v.f),source_ref=v.records[-1]['source_ref'],completion_record={'synthetic':True})
                self.assertEqual(controller_state(v.session.controller),before)

    def test_second_plan_is_current_identity_and903_with_exact_fixed_station(self):
        v=completed_session_fixture();plan=planar.compile_trajectory(v.sample,task_id=1,profile=acceleration.TWO_TASK_PROFILE)
        self.assertEqual(plan['metrics']['measurements'],903);self.assertEqual(plan['metrics']['no_submission'],0)
        np.testing.assert_array_equal(plan['targets_xyzw'][0],v.sample['carrier']['pose_xyzw'])
        np.testing.assert_array_equal(plan['targets_xyzw'][-3],plan['targets_xyzw'][-1])
        self.assertTrue(planar.station_metrics(plan['A'][-1],station(1))['passed'])
        self.assertFalse(planar.station_metrics(plan['A'][-1])['passed'])
        self.assertTrue(planar.residual_budget(v.sample,plan)['passed'])
        for row in v.records:self.assertTrue(active.active_source_receipt_metrics(row['sample'],row['source_receipt'])['passed'])

    def test_new_phase_uses_global_row_and_task_local_domain(self):
        ctx=dict(task_index=1,segment_kind='TRANSPORT',segment_start_command_id=609,
            execution_phase='TRANSPORT_JOINT_HOLD')
        self.assertEqual(acceleration.phase_for_row(1023+610,acceleration.TWO_TASK_PROFILE,phase_context=ctx),'TRANSPORT_JOINT_HOLD')
        self.assertEqual(acceleration.phase_for_row(1023+1512,acceleration.TWO_TASK_PROFILE,phase_context=ctx),'TRANSPORT_JOINT_HOLD')
        with self.assertRaises(ValueError):acceleration.phase_for_row(1023+1513,acceleration.TWO_TASK_PROFILE,phase_context=ctx)
        with self.assertRaises(ValueError):acceleration.phase_for_row(1023+610,acceleration.LIFECYCLE_PROFILE,phase_context=ctx)


if __name__=='__main__':unittest.main()

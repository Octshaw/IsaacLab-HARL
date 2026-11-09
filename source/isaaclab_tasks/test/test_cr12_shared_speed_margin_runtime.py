"""Short formal v2 execution seams; plant, Camera and completion inputs SYNTHETIC.

No App, native physics, dated repro import, or reconstructed old rollout is
used. The entry prefix executes original owner/dispatch/source methods. The
separate arm seam declares completion inputs and covers software transitions,
not the omitted native trajectory or prior request history.
"""
from __future__ import annotations
import copy
from fractions import Fraction
import json
import queue
from pathlib import Path
import sys
import tempfile
import threading
from types import MethodType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import numpy as np
import _cr12_shared_speed_margin_profile as profile
import _cr12_acceleration_diagnostic_contract as acceleration
import _cr12_camera_mount as mount
import _cr12_pose_control as pc
import _cr12_mobile_native as native
from _cr12_multi_robot_runtime import MultiRobotRuntime,Slot
from _cr12_multi_robot_handoff import advance_original_outer_update
from _cr12_multi_robot_control import make_prediction_guard,controller_state
from _cr12_carrier_reference_runtime import ReferenceRuntime,ReferenceFailure,copied_failure_details,plain
from _cr12_compact_evidence import TrackedDurableJournal
from _cr12_mobile_base import se2_pose
from _cr12_transport_envelope import DEFAULT_URDF
from _cr12_task_station_planar_handoff import digest
from _cr12_arm_positioning_session import ArmPositioningError
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
from _cr12_mounted_numpy_adapter import MountedNumpyAdapter,MountedAdapterError
from test_cr12_multi_robot_source_dispatch import RuntimeFixture
from test_cr12_shared_requests_camera import SharedCameraFixture,old_camera_event
from test_cr12_shared_requests_control import shared_arm_fixture,feedback_steps
from test_cr12_arm_positioning_adapter import context
from test_cr12_multi_robot_native import TeamFixture


class EntryCpuFixture(RuntimeFixture):
    def __init__(self,runtime_factory,resources):
        self.scenario=profile.load_scenario();self.apps=0;self.frame=100;self.inject_speed_at=None
        camera=SharedCameraFixture(initialize_camera=False,build_bridge=False,scenario=self.scenario)
        def factory(**kwargs):
            for name in ('output_dir','evidence_prefix','stop_intent','lifecycle_mark'):kwargs.pop(name)
            def record(row):
                self.rows.append(copy.deepcopy(row))
                return resources['journal'].write(row,return_prefix=True)
            kwargs['journal']=record
            return runtime_factory(**kwargs)
        super().__init__(runtime_class=factory)
        self.business=camera;self.runtime._now=lambda:self.apps*profile.H
        self.runtime.camera_team=camera.team
        self.runtime.camera_config=mount.resolve_virtual_mount(DEFAULT_URDF)
        camera.team.emit=self.runtime.event
        self.context['scenario']=self.scenario.identity()
        for robot,(ctx,f) in enumerate(zip(self.context['robots'],self.native.fixtures)):
            ctx['scenario']=self.scenario.identity()
            base=se2_pose(*self.scenario.initial_station(robot))
            f.fx.root=base.copy();f.fx.carrier_pose=base.copy()
            f.fx.q=np.deg2rad([0.,.5,-.5,0.,.5,0.]);f.fx.dq=np.zeros(6)
            f.fx.state(base,np.zeros(6));f.refresh_parameters()
            f.art.values['get_dof_position_targets']=np.zeros((1,6),np.float32)
            f.art.values['get_dof_velocity_targets']=np.zeros((1,6),np.float32)
            owner=camera.team.owners[robot];owner.camera.prim_path=owner.camera_prim_path
            def world_pose(*,camera_axes,robot=robot):
                assert camera_axes=='world'
                sample=self.runtime.slots[robot].sample
                return pc.pose_to_wxyz(sample['body_poses']['link_6']@self.runtime.camera_config.t_ec)
            owner.camera.get_world_pose=world_pose

    def update(self):
        for robot,f in enumerate(self.native.fixtures):
            drive={key:f.art.values[key].copy() for key in ('get_dof_position_targets','get_dof_velocity_targets')}
            before=f.fx.root.copy();target=f.carrier.command
            actual=f.fx.carrier_pose.copy() if target is None else target.copy()
            twist=native.interval_twist(before,actual,profile.H)
            if self.inject_speed_at==self.runtime._post+1 and robot==0:twist[:3]=[.2,0,0]
            f.fx.carrier_pose=actual.copy();f.carrier.velocity=twist.copy()
            f.fx.state(actual,twist);f.refresh_parameters();f.art.values.update(drive)
        self.native.tick=self.runtime._post+1
        self.runtime.on_pre(profile.H);self.runtime.on_post(profile.H);self.demo._on_physics_step(profile.H)
        self.frame+=1;source=Fraction(1000+self.apps,120)
        for device in self.business.runtimes.values():device.source_now=source
        self.business.stream.emit(old_camera_event('/Render/SYNTHETIC_VIEWPORT',self.frame,source))

    def advance(self):
        self.apps+=1
        result=advance_original_outer_update(SimpleNamespace(update=self.update),self.runtime,self.apps)
        if self.runtime.bridge is not None:self.business.bridge=self.runtime.bridge
        return result


def export_entry_prefix(output_dir):
    """Real thin entry/profile/runtime, with only the native platform replaced."""
    import run_cr12_shared_speed_margin as entry
    import run_cr12_carrier_transfer as platform
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    raw_path=output_dir/'probe_trace.jsonl'
    if raw_path.exists():raise FileExistsError(raw_path)
    identity=dict(scope='SYNTHETIC_CPU_ENTRY_SOURCE_PREFIX',profile=profile.CANDIDATE,App=0)
    resources={'journal':TrackedDurableJournal(raw_path,identity=identity)}
    recorder=SimpleNamespace(note_stop_intent=lambda *a,**k:None,mark=lambda *a,**k:None)
    args=SimpleNamespace(output_dir=output_dir)
    frozen=dict(direct_input_sha256={},request_sha256='SYNTHETIC_CPU_REQUEST',attempt_index=1)
    def native_platform_port(args,frozen,recorder,app,resources,*,candidate_contract,candidate_scene,
                             runtime_class,source_class_factory,preplay_hook):
        if candidate_contract is not profile:raise AssertionError('Real entry selected wrong profile')
        f=EntryCpuFixture(runtime_class,resources);r=f.runtime
        try:
            for _ in range(3):
                if not f.advance():raise AssertionError(r.first_failure)
            f.inject_speed_at=4
            if f.advance():raise AssertionError('Original actual speed rejection was not reached')
            r.close_camera()
            summary=r.summary()
            if summary['first_failure'] is None:raise AssertionError('Failure not retained')
            return dict(summary=summary,source_boundaries=f.native.sim.sync_calls,
                selected=[copy.deepcopy(row) for row in f.rows if row['event'] in
                    ('m2_evaluation_configuration','m2_route_begin','m2_carrier_target_before','m2_carrier_target_return','failure')])
        finally:f.close()
    try:
        # The replaced function owns native App/Stage services. All policy,
        # runtime, control and source code below the supplied factory is real.
        with patch.object(platform,'run_candidate',native_platform_port):
            result=entry.run_shared(args,frozen,recorder,SimpleNamespace(evidence='SYNTHETIC_APP_PORT_NO_APP'),resources)
        prefix=resources['journal'].snapshot_prefix()
    finally:resources['journal'].close()
    summary_path=output_dir/'runtime_summary.json'
    with summary_path.open('x',encoding='utf-8') as stream:json.dump(result['summary'],stream,ensure_ascii=False,indent=2,allow_nan=False)
    return dict(raw_path=str(raw_path),summary_path=str(summary_path),prefix=prefix,identity=identity,
        summary=result['summary'],selected=result['selected'],source_boundaries=result['source_boundaries'],
        scope='SYNTHETIC_NATIVE_PORTS_ACTUAL_FORMAL_ENTRY_RUNTIME_AND_ORIGINAL_FAILURE_GUARD',App=0)


def bare_reference():
    runtime=ReferenceRuntime.__new__(ReferenceRuntime)
    runtime._lock=threading.RLock();runtime.first_failure=None;runtime.secondary_errors=[]
    runtime.clock=lambda:dict(post_count=4,completed_time_s=4*profile.H)
    runtime.rows=[];runtime.emit=lambda row:runtime.rows.append(plain(row));runtime.seal=lambda:None
    return runtime


class SharedSpeedMarginRuntimeTests(unittest.TestCase):
    @staticmethod
    def _source_gate_seam(*, numeric_bad=False, context_bad=False):
        """Real source/arm consumers after a declared accepted-writer CPU prefix.

        This is a gate-order seam, not qualification of the omitted route,
        RootMotionWriter checks, or native physics. All adapter/session/actual
        and source-reducer checks below that prefix remain the production ones.
        """
        scenario=profile.load_scenario()
        f,s,kw=shared_arm_fixture(robot=1,task=2,scenario=scenario)
        a=f.adapter
        a.submit_arm(s,context=context(f),source_ref=kw['source_ref'],predicted_guard=kw['predicted_guard'])
        targets={key:f.art.values[key].copy() for key in
            ('get_dof_position_targets','get_dof_velocity_targets')}
        f.fx.tick+=1;f.fx.time=f.fx.tick*profile.H
        f.fx.state(f.fx.root,np.zeros(6));f.refresh_parameters();f.art.values.update(targets)
        if numeric_bad:
            # The invalid actual is supplied by the synthetic native getter,
            # not by changing check_actual or its return value.
            f.art.values['get_dof_velocities'][0,a.provider.joint_ids[0]]=.5
        s=a.provider.read()
        a.provider._captured_sample=s  # Original source -> same copied cache handoff.
        if context_bad:
            wrong=context(f);wrong['identity']['generation']+=1
            a.capture_context=lambda:copy.deepcopy(wrong)
        r=MultiRobotRuntime.__new__(MultiRobotRuntime)
        r.profile=profile;r.scenario=scenario;r._business_started=False
        r.slots=[Slot(0),Slot(1)];slot=r.slots[1]
        slot.adapter=a;slot.sample=s  # Slot.session reads the actual adapter session.
        slot.phase='ARM_POSITIONING';slot.last_target=s['carrier']['pose'].copy()
        prefix=[]
        def accepted_writer_prefix(sample,target,**kwargs):
            if sample is not s or target is not slot.last_target:
                raise AssertionError('Declared CPU prefix must retain the same copied source/target')
            prefix.append(dict(clock=list(sample['clock']),no_submission=kwargs['no_submission']))
        slot.writer=SimpleNamespace(check_next=accepted_writer_prefix)
        return r,slot,f,prefix

    def test_m32_numeric_first_is_not_equivalent_to_direct_capture(self):
        evidence=[]
        for mode in ('numeric_and_context','context_only','direct_capture_comparison'):
            with self.subTest(mode=mode):
                r,slot,f,prefix=self._source_gate_seam(
                    numeric_bad=mode!='context_only',context_bad=True)
                a=f.adapter;before=dict(a.drive_target_attempts)
                if mode=='numeric_and_context':
                    with self.assertRaises(pc.PoseCheckError) as caught:
                        r._source_checks(slot,contacts={})
                    self.assertEqual(caught.exception.category,'PHYSICS_GUARD')
                    self.assertIn('Actual joint speed exceeds',str(caught.exception))
                    self.assertEqual(len(prefix),1)
                else:
                    with self.assertRaises(ArmPositioningError) as caught:
                        if mode=='context_only':r._source_checks(slot,contacts={})
                        else:a.capture_arm_targets(slot.sample)
                    self.assertIn('Arm Stage/PLAY/view identity changed',str(caught.exception))
                    self.assertEqual(len(prefix),int(mode=='context_only'))
                self.assertEqual(a.drive_target_attempts,before)
                evidence.append(dict(mode=mode,type=type(caught.exception).__name__,
                    message=str(caught.exception),target_getters_attempted=0))
        self.evidence=dict(scope='SYNTHETIC_ACCEPTED_WRITER_PREFIX_GATE_ORDER_ONLY',
            retained_site='MultiRobotRuntime._source_checks numeric-first actual check',cases=evidence)

    def test_m31_same_source_mount_once_and_failure_priority(self):
        evidence=[]
        for mode in ('valid','mount_only','mount_and_source','source_only'):
            with self.subTest(mode=mode):
                r,slot,f,prefix=self._source_gate_seam()
                s=slot.sample
                if mode in ('mount_only','mount_and_source'):s['carrier']['pose'][0,3]+=.001
                if mode in ('mount_and_source','source_only'):s['body_poses']['agv'][0,3]+=.001
                original=pc.pose_error;mount_calls=[];pose_calls=[]
                def counted(actual,target):
                    pose_calls.append((actual,target))
                    if actual is s['carrier']['pose'] and target is s['root_pose']:
                        mount_calls.append((actual,target))
                    return original(actual,target)
                with patch.object(pc,'pose_error',side_effect=counted):
                    if mode=='valid':
                        r._source_checks(slot,contacts={})
                        self.assertTrue(slot.source_evidence['checks']['passed'])
                        category=None
                    else:
                        with self.assertRaises(ReferenceFailure) as caught:
                            r._source_checks(slot,contacts={})
                        category=caught.exception.category
                        self.assertEqual(category,'NATIVE_SOURCE_CONSISTENCY_FAILED'
                            if mode=='source_only' else 'MOUNTED_GEOMETRY_FAILURE')
                        if mode!='source_only':
                            self.assertEqual(str(caught.exception),'Original authored mount tracking failed')
                self.assertEqual(len(prefix),1)
                self.assertEqual(len(mount_calls),1)
                # The reducer normalizes/copies poses, so identity-only spying
                # would miss the old second mount calculation. This non-route,
                # no-previous seam needs exactly mount + root/body, or only the
                # first mount computation when its original early guard fails.
                expected_calls=2 if mode in ('valid','source_only') else 1
                self.assertEqual(len(pose_calls),expected_calls)
                evidence.append(dict(mode=mode,mount_pose_error_calls=1,
                    all_pose_error_calls=len(pose_calls),category=category))
        self.evidence=dict(scope='SYNTHETIC_ACCEPTED_WRITER_PREFIX_REAL_MOUNT_AND_REDUCER',cases=evidence)

    def test_formal_entry_prefix_actual_speed_details_and_atomic_target_refs(self):
        with tempfile.TemporaryDirectory() as directory:
            result=export_entry_prefix(directory)
            failure=result['summary']['first_failure']
            self.assertEqual(failure['category'],'MOBILE_NATIVE')
            self.assertEqual(failure['details']['metric'],'base_linear_speed_mps')
            self.assertGreater(failure['details']['actual'],.1+5e-6)
            self.assertEqual(failure['details']['threshold'],.1+5e-6)
            self.assertEqual(failure['failure_context']['association'],'EXACT_FAILING_SLOT')
            slot=failure['failure_context']['slots'][0]
            self.assertEqual((slot['robot_id'],slot['copied_source_clock'][0]),(0,4))
            self.assertFalse(slot['source_accepted'])
            self.assertEqual(slot['previous_source_ref']['physics_step'],3)
            for field,event in (('carrier_target_before_ref','m2_carrier_target_before'),('carrier_target_return_ref','m2_carrier_target_return')):
                ref=slot[field]
                matches=[row for row in result['selected'] if row['event']==event and row['robot_id']==0
                    and row['target_index']==ref['target_index'] and row['clock']==ref['clock']]
                self.assertEqual(len(matches),1)
                self.assertLess(ref['journal_sequence'],slot['source_ref']['journal_sequence'])
            configuration=next(row['configuration'] for row in result['selected'] if row['event']=='m2_evaluation_configuration')
            self.assertEqual(configuration['execution_profile'],profile.CANDIDATE)
            self.assertEqual(configuration['planning_policy'],profile.PLANNING_POLICY.identity())
            self.assertEqual(configuration['metric_schema'],'cr12_shared_task_evaluation_metrics_v1')
            self.assertEqual(result['source_boundaries'],4)
            self.evidence=dict(scope=result['scope'],App=0,source_boundaries=4,first_failure=failure,
                configuration=configuration,route_targets=[row['plan']['target_count'] for row in result['selected'] if row['event']=='m2_route_begin'],
                accepted_source_step=3,observed_rejected_source_step=4,full_episode=False)

    def test_original_actual_threshold_and_old_c758_reject(self):
        limit=native.THRESHOLDS['base_linear_speed_mps']+native.THRESHOLDS['native_linear_velocity_resolution_mps']
        for value in (np.nextafter(limit,-np.inf),limit):
            native.RootMotionWriter._metric(SimpleNamespace(maxima={}), 'base_linear_speed_mps',value,limit)
        for value in (np.nextafter(limit,np.inf),float('nan'),float('inf'),-float('inf'),
            np.linalg.norm([.1000449105679775,.00008096962455258745,-.00018163393581303796])):
            with self.subTest(value=value),self.assertRaises(pc.PoseCheckError):
                native.RootMotionWriter._metric(SimpleNamespace(maxima={}), 'base_linear_speed_mps',value,limit)

    def test_reference_default_hook_failure_and_deferred_base_path_preserve_primary(self):
        first=ReferenceFailure('ORIGINAL_CATEGORY','first actual error')
        first.details={'metric':'base_linear_speed_mps','actual':.2,'threshold':.1+5e-6}
        original=bare_reference();original.fail(first,where='original')
        self.assertNotIn('details',original.first_failure)
        broken=bare_reference()
        def fail_hook(*a,**k):raise TypeError('SYNTHETIC detail hook failure')
        broken._failure_record_details=fail_hook
        broken.fail(first,where='original')
        self.assertEqual(broken.first_failure['message'],'first actual error')
        self.assertEqual(broken.secondary_errors[0]['where'],'failure_details_recording')
        detailed=bare_reference();detailed.slots=[];detailed._copied_failure_evidence={}
        detailed._remember_failure=MethodType(MultiRobotRuntime._remember_failure,detailed)
        detailed._failure_record_details=MethodType(MultiRobotRuntime._failure_record_details,detailed)
        detailed._remember_failure(first,None,'SYNTHETIC_DEFERRED_CAPTURE')
        detailed._seq_flushing=False;detailed._seq_events=queue.SimpleQueue()
        detailed._seq_events.put(('sequential_deferred_failure',{'evidence':'SYNTHETIC_DEFERRED_PORT'},first,'sequential_deferred_failure'))
        SequentialLegacyRuntime._flush_deferred(detailed)
        self.assertEqual(detailed.first_failure['details'],first.details)
        ReferenceRuntime.fail(detailed,ValueError('second'),where='secondary')
        self.assertEqual(detailed.first_failure['message'],'first actual error')

    def test_nonfinite_and_unserializable_details_are_tagged_and_secondary(self):
        r=bare_reference();r.slots=[];r._copied_failure_evidence={}
        r._remember_failure=MethodType(MultiRobotRuntime._remember_failure,r)
        r._failure_record_details=MethodType(MultiRobotRuntime._failure_record_details,r)
        error=ReferenceFailure('MOBILE_NATIVE','keep original nonfinite error')
        error.details=dict(actual=float('nan'),positive=float('inf'),negative=-float('inf'),opaque=object())
        ReferenceRuntime.fail(r,error,where='test')
        detail=r.first_failure['details']
        self.assertEqual(detail['actual'],{'invalid_float':'nan'})
        self.assertEqual(detail['positive'],{'invalid_float':'inf'})
        self.assertEqual(detail['negative'],{'invalid_float':'-inf'})
        self.assertIn('original_repr',detail['opaque']);self.assertEqual(len(r.secondary_errors),4)
        json.dumps(r.first_failure,allow_nan=False)
        self.assertEqual(r.first_failure['message'],'keep original nonfinite error')
        self.evidence=dict(first_failure=r.first_failure,secondary_errors=r.secondary_errors)

    def test_exact_profile_phase_and_business_boundary(self):
        for phase in acceleration.MULTI_ROBOT_PHASES:
            self.assertEqual(acceleration.phase_for_row(14100,profile.CANDIDATE,
                phase_context=dict(robot_id=1,execution_phase=phase)),phase)
        for row,chosen in ((14101,profile.CANDIDATE),(12697,acceleration.SHARED_PROFILE)):
            with self.assertRaises(ValueError):acceleration.phase_for_row(row,chosen,
                phase_context=dict(robot_id=1,execution_phase='MOVE'))
        with self.assertRaises(ValueError):acceleration.phase_for_row(1,profile.CANDIDATE+'_unknown',phase_context={})

    def test_arm_admission_uses_published_v2_session_and_real_prediction(self):
        scenario=profile.load_scenario();f,s,kw=shared_arm_fixture(robot=1,task=2,scenario=scenario,begin=False)
        rows=[];guard=make_prediction_guard(f.adapter,TeamFixture().context['robots'][1],rows.append)
        kw['predicted_guard']=guard
        f.adapter.begin_arm(s,**kw)
        session=f.adapter.arm_session
        self.assertEqual(session.profile,profile.CANDIDATE)
        self.assertEqual((session.command_limit,session.request_limit,session.continuation_route_cap),(13077,3,3413))
        self.assertEqual(f.adapter.sample_limit,14104)
        self.assertEqual(rows[-1]['evidence']['execution_phase'],'ARM_POSITIONING')
        self.assertEqual(f.adapter.arm_counts['position']['attempted'],0)
        for field in ('identity','clock','source'):
            bad=copy.deepcopy(s)
            if field=='identity':bad['identity']['view_object_id']+=1
            elif field=='clock':bad['clock']=[bad['clock'][0]+1,bad['clock'][1]]
            else:bad['source']='WRONG_SOURCE'
            with self.assertRaises(ArmPositioningError):session.check_sample(bad,context(f))
        # The immutable request owns the WORLD frame; it is not a free sample
        # tag that can make a local vector a world observation.
        bad_request=copy.deepcopy(kw['request']);bad_request['task']['base_goal_frame']='LOCAL'
        with self.assertRaises(ValueError):scenario.validate_request(bad_request,f.adapter.model)
        self.evidence=dict(scope='SYNTHETIC_ARM_ADMISSION_INPUT_PRODUCTION_SESSION_AND_GEOMETRY',
            profile=session.profile,source_limit=f.adapter.sample_limit,command_limit=session.command_limit,
            request_limit=session.request_limit,continuation_route_cap=session.continuation_route_cap,
            prediction_phase=rows[-1]['evidence']['execution_phase'],native_writes=0)

    def test_original_source_dtype_copy_and_contact_rejection(self):
        raw=np.zeros((1,6),dtype=np.float32)
        def source_port(value):
            return SimpleNamespace(view=SimpleNamespace(get_root_velocities=lambda:value),retain_return_buffers=False,
                getter_counts={'get_root_velocities':0},layout='fixed',partial_raw_read=None,
                getter_metadata={},getter_devices={'get_root_velocities':'cpu'})
        copied=native.NativeBaseProvider._get(source_port(raw),'get_root_velocities',(1,6))
        raw[:]=9
        np.testing.assert_array_equal(copied,np.zeros((1,6)))
        self.assertEqual(copied.dtype,np.float64)
        for invalid in (np.zeros((1,6),np.float64),np.zeros(6,np.float32),np.full((1,6),np.nan,np.float32)):
            with self.assertRaises(pc.PoseCheckError):native.NativeBaseProvider._get(source_port(invalid),'get_root_velocities',(1,6))
        force=np.array([[[.2,0,0]]],dtype=np.float32)
        view=SimpleNamespace(get_contact_force_matrix=lambda dt:force.copy(),get_net_contact_forces=lambda dt:force[0].copy())
        port=SimpleNamespace(_guard=lambda:(1,profile.H),contact_samples=[],contacts={'synthetic_pair':{'view':view}},
            _contact_identity=lambda name:{'filter_count':1},_call=lambda kind,name,invoke,array=False:invoke(),
            _emit=lambda row:None,first_failure=None)
        port._reject=MethodType(MountedNumpyAdapter._reject,port)
        with self.assertRaisesRegex(MountedAdapterError,'Forbidden body pair exceeds original 0.1 N'):
            MountedNumpyAdapter.read_contacts(port)
        self.assertFalse(port.contact_samples[-1]['complete'])

    def test_declared_completion_continuation_third_quota_and_final_command_boundary(self):
        scenario=profile.load_scenario();f,s,kw=shared_arm_fixture(robot=1,task=2,scenario=scenario)
        session=f.adapter.arm_session;controller=session.controller
        before=controller_state(controller)
        # Explicit synthetic completion input: no old rollout, C or source
        # qualification is inferred. The production handoff performs all its
        # immutable request, identity, controller, quota and target-cap checks.
        session.command=None;session.phase='REQUEST_COMPLETE'
        session.last_feedback=dict(clock=list(s['clock']),evidence='SYNTHETIC_COMPLETED_REQUEST_INPUT')
        session.request_index=1;session.used_task_ids={2,3}
        request=scenario.make_request(session.model,'SYNTHETIC_ONLY',1,0)
        for bad_count in (0,3414):
            with self.assertRaises(ArmPositioningError):session.begin_transport_hold(s,request=request,
                context=context(f),source_ref=kw['source_ref'],completion_record={'scope':'SYNTHETIC'},route_targets=bad_count)
        session.begin_transport_hold(s,request=request,context=context(f),source_ref=kw['source_ref'],
            completion_record={'scope':'SYNTHETIC_COMPLETION_BOUNDARY'},route_targets=1)
        self.assertEqual(session.request_index,2);self.assertEqual(session.phase,'TRANSPORT_JOINT_HOLD')
        self.assertIs(session.controller,controller);self.assertEqual(controller_state(controller),before)
        s=feedback_steps(f,s,kw,1,adapter_endpoints=True)
        session.retarget_positioning(s,context=context(f),source_ref=kw['source_ref'])
        self.assertEqual(session.phase,'ARM_POSITIONING')
        self.assertEqual(session.feedback_count,session.commits)
        session.phase='REQUEST_COMPLETE';session.command=None
        with self.assertRaises(ArmPositioningError):session.begin_transport_hold(s,request=request,
            context=context(f),source_ref=kw['source_ref'],completion_record={'scope':'SYNTHETIC'},route_targets=1)
        session.phase='ARM_POSITIONING';session.commits=13077
        with self.assertRaises(ArmPositioningError):session.prepare(s,context=context(f),source_ref=kw['source_ref'])
        self.evidence=dict(scope='DECLARED_COMPLETION_AND_QUOTA_COUNTER_INPUTS_NOT_NATIVE_HISTORY',
            actual_short_transport_feedback=1,request_index=2,request_limit=3,command_limit=13077,
            continuation_cap=3413,controller_object_preserved=session.controller is controller,
            third_request_native='RUNTIME_NOT_EXERCISED',fourth_request_rejected=True,next_command_after_limit_rejected=True)

    def test_declared_route_endpoint_and_120_observation_phase_boundary(self):
        import _cr12_task_station_planar_contract as planar
        scenario=profile.load_scenario();cases=[]
        for robot,task in ((0,0),(1,2)):
            packet=planar._packet(se2_pose(*scenario.initial_station(robot))).astype(np.float32).astype(float)
            plan=planar.compile_trajectory(packet,planar._xyzw(packet),profile=profile.CANDIDATE,
                robot_id=robot,task_id=task,first_route=True,scenario=scenario,planning_policy=scenario.planning_policy)
            count=plan['metrics']['submissions']
            def state(step,*,endpoint):
                pose=plan['A'][-1 if endpoint else 0].copy();carrier=plan['C'][-1 if endpoint else 0].copy()
                return dict(clock=[step,step*profile.H],root_pose=pose,body_poses={'agv':pose.copy()},
                    root_link_velocity_w=np.zeros(6),body_link_velocity_w=np.zeros((7,6)),
                    carrier=dict(pose=carrier,link_velocity_w=np.zeros(6)),
                    declared_input_scope='ALREADY_ACCEPTED_SYNTHETIC_SOURCE_BOUNDARY_FOR_PHASE_ONLY')
            for relative,requests in ((count,1),(count+119,1),(count+120,1),(count,2)):
                step=2+relative;sample=state(step,endpoint=True)
                slots=[Slot(0),Slot(1)];selected=slots[robot]
                for s in slots:
                    s.adapter=SimpleNamespace(arm_session=None)
                    s.sample=copy.deepcopy(sample);s.source_ref={'scope':'SYNTHETIC_PREVIOUS_SOURCE'}
                selected.plan=plan;selected.route_start=2;selected.route_baseline=state(2,endpoint=False)
                selected.phase='ROUTE' if relative==count else 'OBSERVE'
                selected.binding=SimpleNamespace(task_id=task);selected.requests_started=requests
                events=[]
                def source_port(s,unused):
                    # This is the explicit unit-test seam: source admission is
                    # supplied, not re-created, bypassed in production or claimed
                    # as execution of the omitted trajectory.
                    self.assertEqual(s.sample['declared_input_scope'],'ALREADY_ACCEPTED_SYNTHETIC_SOURCE_BOUNDARY_FOR_PHASE_ONLY')
                runtime=SimpleNamespace(slots=slots,_guard=lambda:None,protocol_callback_attempts=0,
                    _waiting_main=False,team=SimpleNamespace(capture_boundary=lambda:dict(samples=[copy.deepcopy(sample) for _ in slots],contacts=[None,None])),
                    event=lambda event,**fields:events.append(dict(event=event,**fields)),
                    _source_ref=lambda r,s:dict(scope='SYNTHETIC_SOURCE_PORT',robot_id=r,physics_step=step),
                    clock=lambda:dict(post_count=step,completed_time_s=step*profile.H,phase='OUTSIDE_STEP',pending=0),
                    native_clock=lambda:(step,step*profile.H),_source_checks=source_port,
                    _common_geometry=lambda:None,_complete_source_receipt=lambda s:None,
                    initialization_boundary_reached=True,_cache_camera_context=lambda s:None,
                    protocol_callbacks=0,_business_started=False,bridge=None)
                MultiRobotRuntime.callback(runtime,None,profile.H,None)
                self.assertEqual(selected.route_completed,relative)
                expected=requests>1 or relative==count+120
                self.assertEqual(selected.needs_arm,expected)
                self.assertEqual(runtime._waiting_main,expected)
                if relative==count:
                    endpoint=next(row for row in events if row['event']=='m2_route_complete')
                    self.assertTrue(endpoint['metrics']['passed'],endpoint['metrics'])
                    self.assertIsNotNone(selected.stop_baseline)
                    if requests==1:self.assertEqual(selected.phase,'OBSERVE')
                cases.append(dict(robot_id=robot,request_ordinal=requests,compiled_targets=count,
                    route_relative_boundary=relative,needs_arm=selected.needs_arm,waiting_original_main=runtime._waiting_main))
        self.evidence=dict(scope='ORIGINAL_CALLBACK_PHASE_BRANCHES_WITH_DECLARED_ACCEPTED_SOURCE_AND_GEOMETRY_INPUTS',
            omitted_route_or_120_interval_execution=False,source_guard_qualification=False,
            actual_native_physics=False,cases=cases,
            downstream_arm_session='Covered separately by actual begin_arm/prediction/controller test; no native endpoint claim')


if __name__=='__main__':unittest.main(verbosity=2)

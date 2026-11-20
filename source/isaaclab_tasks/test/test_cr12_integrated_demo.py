"""Integrated-demo production interfaces and ideal-feedback CPU paths. No native imports."""
import itertools,json,os,unittest,copy
from unittest.mock import patch
from types import SimpleNamespace
from _cr12_demo_ik_parking_fixture import SAMPLE as ACTUAL_PARKING
from pathlib import Path
import numpy as np
import _cr12_pose_control as pc
import _cr12_integrated_demo_profile as demo
import _cr12_shared_speed_margin_profile as old
from _cr12_demo_reference import TaskJointArcReference
from _cr12_demo_spec import motion_for,PROFILE,positioning_limit,request_limit
from _cr12_mobile_base import se2_pose
from _cr12_transport_envelope import DEFAULT_URDF,load_cr12_geometry,check_envelope
from _cr12_transport_envelope_contract import candidate_manifest
from _cr12_task_station_planar_handoff import numpy_dls_actual

class IntegratedDemoTests(unittest.TestCase):
    def test_actual_parking_and_nearby_inputs_no_residual_gate(self):
        from _cr12_demo_reference import make_reference
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);goal=demo.load_scenario().world_goal(2)
        results=[]
        for dx,dq in ((0.,0.),(1e-6,1e-4),(-1e-6,-1e-4),(2e-6,-5e-5)):
            sample=copy.deepcopy(ACTUAL_PARKING)
            sample['q']=(np.array(sample['q'])+dq).tolist()
            sample['body_poses']['agv'][0][3]+=dx
            if dx or dq:sample['body_poses']=model.forward(sample['q'],sample['body_poses']['agv'])
            segment=make_reference(PROFILE,sample,goal,model)
            np.testing.assert_array_equal(segment.reference(20.),goal)
            np.testing.assert_array_equal(segment.reference(26.),goal)
            np.testing.assert_array_equal(segment.goal,goal)
            diagnostics=segment.record()['ik_diagnostics']
            if dx==dq==0.:
                self.assertTrue(all(np.hypot(d['position_residual_m'],d['orientation_residual_rad'])>1e-8 for d in diagnostics))
            self.assertTrue(all(d['diagnostic_only'] for d in diagnostics))
            results.append(dict(dx_m=dx,synthetic_q_offset_rad=dq,diagnostics=diagnostics,selected_seed_index=segment.selected_seed_index))
        output=os.environ.get('CR12_CPU_ARTIFACT_ROOT')
        if output:Path(output,'ik_necessity_regression.json').write_text(json.dumps(dict(scope='Actual parked-source plus three synthetic nearby inputs; not dynamics',cases=results),indent=2))

    def test_solver_status_and_finite_wrong_endpoint_do_not_create_arrival(self):
        from _cr12_single_view_capture import check_arrived_hold,CaptureRequestError
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);goal=demo.load_scenario().world_goal(2)
        q=np.array(ACTUAL_PARKING['q'])
        # Finite bounded but wrong endpoint; even a success flag is not task success.
        for success in (False,True):
            fake=SimpleNamespace(x=q,success=success,status=0 if not success else 1,message='synthetic solver status',nfev=1)
            with patch('_cr12_demo_reference.least_squares',return_value=fake):segment=TaskJointArcReference(ACTUAL_PARKING,goal,model)
            self.assertEqual(segment.record()['ik_diagnostics'][0]['solver_success'],success)
            actual=pc.scanner_from_ee(model.forward(q,segment.base)['link_6'])
            np.testing.assert_array_equal(segment.reference(20),goal)
            monitor=pc.PoseMonitor(profile=motion_for(PROFILE))
            with self.assertRaises(pc.PoseCheckError):
                for n in range(1,3121):monitor.observe(n,n*pc.DT,actual,segment.reference(n*pc.DT),goal,np.zeros(6))
            self.assertFalse(monitor.reached)
            with self.assertRaises(CaptureRequestError):check_arrived_hold(*pc.pose_error(actual,goal),np.zeros(6))

    def test_bad_numerical_outputs_and_original_command_checks(self):
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);goal=demo.load_scenario().world_goal(2)
        for bad in (np.full(6,np.nan),np.full(6,np.inf),np.zeros(5)):
            fake=SimpleNamespace(x=bad,success=True,status=1,message='synthetic malformed endpoint',nfev=1)
            with patch('_cr12_demo_reference.least_squares',return_value=fake),self.assertRaises(pc.PoseCheckError):
                TaskJointArcReference(ACTUAL_PARKING,goal,model)
        # The endpoint is not a command. Real least_squares is bounded; any
        # downstream DLS output still passes the existing command checks.
        controller=pc.CommandIntegrator(np.zeros(6),profile=motion_for(PROFILE))
        for bad in (pc.JOINT_LIMITS[:,1]+1.,np.array([0.,.5,0.,0.,0.,0.]),np.full(6,np.nan)):
            with self.assertRaises(pc.PoseCheckError):controller.propose(np.zeros(6),np.zeros(6),bad)
            self.assertEqual(controller.generation,0)

    def test_retarget_uses_same_reference_factory_and_preserves_goal(self):
        from _cr12_multi_robot_control import MultiRobotArmSession
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);goal=demo.load_scenario().world_goal(2)
        sample=copy.deepcopy(ACTUAL_PARKING);controller=pc.CommandIntegrator(np.zeros(6),profile=motion_for(PROFILE))
        fake=SimpleNamespace(_current_boundary=lambda *a,**k:None,phase='TRANSPORT_JOINT_HOLD',pending=None,command=None,
            feedback_count=10,segment_start_command_id=0,transport_target_count=10,last_feedback=dict(clock=sample['clock']),
            commits=10,profile=PROFILE,goal=goal,model=model,controller=controller,scenario=None,request=None,_emit=lambda *a,**k:None,phase_context=lambda:{})
        MultiRobotArmSession.retarget_positioning(fake,sample,context={},source_ref={})
        initial=TaskJointArcReference(sample,goal,model)
        np.testing.assert_array_equal(fake.segment.q1,initial.q1)
        np.testing.assert_array_equal(fake.segment.reference(26.),goal)
        self.assertEqual(fake.phase,'ARM_POSITIONING');self.assertFalse(fake.monitor.reached)
        self.assertEqual(controller.generation,0)

    def test_identity_budget_and_default_isolation(self):
        from _cr12_shared_task_scenario import scenario_from_identity
        from _cr12_gui_observation import manifest
        from observe_cr12_shared_gui import supervisor_command
        a,b=old.load_scenario(),demo.load_scenario()
        self.assertNotEqual(a.identity(),b.identity());self.assertEqual(scenario_from_identity(b.identity()).identity(),b.identity())
        for r in (0,1):
            self.assertEqual(a.initial_station(r),b.initial_station(r))
            for t in range(4):
                self.assertEqual(a.legal_pair(r,t),b.legal_pair(r,t))
                if b.legal_pair(r,t):self.assertEqual(a.station(r,t),b.station(r,t))
        budget=b.execution_contract();self.assertEqual(budget['business_interval_limit'],20580)
        self.assertEqual(budget['source_limit'],20584);self.assertEqual(budget['physics_limit'],20588)
        self.assertEqual(demo.motion_contract()['arm_positioning']['local_positioning_limit_each'],3120)
        self.assertEqual(demo.hold_camera_contract()['positioning_feedback_limit'],3120)
        self.assertEqual(positioning_limit(a.profile),960);self.assertEqual(request_limit(PROFILE),3961)
        self.assertEqual(pc.FORMAL_PROFILE.trust_degrees,(5.,)*6)
        self.assertEqual(motion_for(PROFILE).trust_degrees,(5.,25.,5.,5.,5.,5.))
        self.assertNotIn('scenario',manifest());self.assertEqual(manifest(PROFILE)['scenario'],PROFILE)
        self.assertNotIn('--scenario',supervisor_command(Path('x'),prepare=True))
        self.assertIn('integrated-demo',supervisor_command(Path('x'),prepare=True,scenario='integrated-demo'))

    def test_actual_fresh_adapter_fixes_profile_before_handoff(self):
        from types import SimpleNamespace
        from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter,ActualOnlyController
        for selected in (old.CANDIDATE,PROFILE):
            fake=SimpleNamespace(candidate_profile=selected,controller=None,
                parameter_admission=dict(joints=dict(get_dof_limits=pc.JOINT_LIMITS)),
                _validate_sample=lambda s:None,_emit=lambda row:None)
            fake.controller_state=lambda:dict(q=fake.controller.initial_q.tolist(),trust=fake.controller.trust_radians.tolist())
            IdentifiableTranslationNumpyAdapter.start_controller(fake,dict(q=np.zeros(6),dq=np.zeros(6),clock=[2,.0166667]))
            self.assertIsInstance(fake.controller,ActualOnlyController)
            self.assertEqual(fake.controller.profile,motion_for(selected))
            copy=pc.CommandIntegrator(fake.controller.initial_q,limits=fake.controller.limits,dt=fake.controller.dt,profile=fake.controller.profile)
            np.testing.assert_array_equal(copy.trust_radians,fake._trust)

    def test_original_integrator_guards_retained(self):
        c=pc.CommandIntegrator(np.zeros(6),profile=motion_for(PROFILE));anchor=c.initial_q.copy()
        for q,dq,ik in ((np.zeros(6),np.ones(6)*.26,np.zeros(6)),(np.zeros(6),np.zeros(6),np.ones(6)*.036),
                         (np.radians([6,0,0,0,0,0]),np.zeros(6),np.zeros(6))):
            with self.assertRaises(pc.PoseCheckError):c.propose(q,dq,ik)
        p=c.propose(np.zeros(6),np.zeros(6),np.array([0,.01,0,0,0,0]));c.commit(p,p.q,p.dq)
        np.testing.assert_array_equal(c.initial_q,anchor)
        with self.assertRaises(pc.PoseCheckError):c.commit(p,p.q,p.dq)

    def test_patterns_camera_fixed_world_and_geometry_refinement(self):
        from _cr12_demo_surfaces import pattern_color
        from _cr12_collision_refinement import box_from_bounds,pair_separation
        from _cr12_camera_mount import resolve_virtual_mount
        s=demo.load_scenario();raw=json.loads(s.raw);mount=resolve_virtual_mount(DEFAULT_URDF)
        for t,board in enumerate(raw['surfaces']):
            camera=s.world_goal(t)@mount.t_sc;local=np.linalg.inv(camera)@np.array(board['world_transform'])
            np.testing.assert_allclose(local[:3,3],[1.2,0,0],atol=1e-12)
            self.assertFalse(board['collision']);self.assertFalse(board['emissive'])
            self.assertEqual(len({pattern_color(t,i,j) for i in range(30) for j in range(21)}),2)
        a=np.eye(4);a[:3,:3]=pc.rotation_axis_angle([0,0,1],np.pi/4);b=a.copy();b[:3,3]=[-.2,.2,0]
        box=lambda x:box_from_bounds([-1,-.05,-.05],[1,.05,.05],x)
        self.assertTrue(pair_separation(box(a),box(b),margin=.002)['separated'])
        self.assertFalse(pair_separation(box(a),box(a),margin=.002)['separated'])
        envelope=candidate_manifest('integrated_demo');self.assertEqual(envelope['bounds_B_m']['upper'][0],1.05)
        self.assertEqual(envelope['moving_internal_margin_m'],.02)

    def test_supervisor_deadlines_bind_derived_budget_before_app(self):
        from _cr12_gui_preparation import ROOT
        import supervise_cr12_carrier_poisson_reference as supervision
        from _cr12_failure_closeout_contract import validate_administrative_budget
        relative='logs/scan_assignment/20261112_cr12_fixed5s_handoff_cpu_demo'
        frozen=dict(candidate=PROFILE,closeout_contract='failed_closeout_v1',limits=demo.limits(),attempt_index=1,
            run_group=dict(output_relative_path=relative))
        packet=supervision.build_failed_closeout_administrative_budget(frozen,started=10.,prior_cumulative_s=0.,
            cumulative_limit_s=demo.LIMITS['cumulative_tree_s'],issued_at_s=11.,attempt=ROOT/relative/'attempt_01')
        self.assertEqual(validate_administrative_budget(packet)['owned_limit_s'],18975.)
        self.assertEqual(packet['closing_seconds'],60)

    def test_capture_budget_and_media_time_mapping(self):
        from _cr12_single_view_capture import SingleViewRequest
        from _cr12_demo_media import timeline,project
        f=SingleViewRequest('g','a','p','c',delivery_policy='raw-held-with-custody',execution_profile=PROFILE)
        self.assertEqual((f.pose_steps,f.total_steps),(3120,3960))
        self.assertEqual(SingleViewRequest('g','a','p','c').pose_steps,960)
        rows=[dict(encoded_index=i,request=dict(clock=dict(completed_time_s=t))) for i,t in enumerate([0.,0.,.1,.3])]
        selected,stats=timeline(rows);self.assertEqual([r['encoded_index'] for r in selected],[1,2,3])
        self.assertEqual(stats['equal_clock_frames_folded'],1)
        camera=dict(view=np.eye(4).tolist(),projection=np.eye(4).tolist(),uv_zero=[.5,.5],uv_one=[1.,1.])
        self.assertEqual(project([0,0,0],camera),(640.,360.))
        self.assertEqual(project([.5,.5,0],camera),(960.,180.))

    def test_nineteen_production_reference_prefixes_ideal_feedback(self):
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);scenario=demo.load_scenario()
        geometry=load_cr12_geometry();colliders=[dict(body=p.body,path=p.name,local_bbox_min=p.lower,local_bbox_max=p.upper) for p in geometry.collision_parts]
        from _cr12_runtime_support import _check_geometry
        rows=[];ends={}
        for r,legal in ((0,[0,1]),(1,[0,2,3])):
            for length in range(1,len(legal)+1):
                for order in itertools.permutations(legal,length):
                    q=np.zeros(6) if length==1 else ends[r,order[:-1]].copy();start=q.copy();dq=np.zeros(6)
                    base=se2_pose(*scenario.station(r,order[-1]));goal=scenario.world_goal(order[-1])
                    def sample(q,dq):
                        com=np.tile([.03,.02,.04],(7,1))
                        return dict(q=q,dq=dq,body_poses=model.forward(q,base),com_local=com,
                            jacobian=model.jacobians(q,base,com[-1])[0],layout='carrier_floating',
                            identity=dict(body_paths=list(pc.BODY_NAMES),joint_paths=list(pc.JOINT_NAMES),fixed_base=False,
                                body_indices=list(range(7)),joint_indices=list(range(6))))
                    reference=TaskJointArcReference(sample(q,dq),goal,model)
                    replay=TaskJointArcReference(sample(q.copy(),dq.copy()),goal.copy(),model)
                    np.testing.assert_array_equal(reference.q1,replay.q1)
                    c=pc.CommandIntegrator(np.zeros(6),profile=motion_for(PROFILE));c._previous=q.astype(np.float32)
                    monitor=pc.PoseMonitor(profile=c.profile);rawmax=0.;first_reached=None
                    for n in range(1,3121):
                        ref=reference.reference(n*pc.DT);qik,_=numpy_dls_actual(sample(q,dq),ref,model)
                        p=c.propose(q,dq,qik);rawmax=max(rawmax,float(np.max(np.abs(p.raw_delta))))
                        c.commit(p,p.q,p.dq);q=p.q.astype(float);dq=p.dq.astype(float)
                        monitor.observe(n,n*pc.DT,pc.scanner_from_ee(model.forward(q,base)['link_6']),ref,goal,dq)
                        if monitor.reached and first_reached is None:first_reached=n
                        if n%40==0:
                            _check_geometry(colliders,model.forward(q,base),.002,refine=True)
                    self.assertIsNotNone(first_reached);np.testing.assert_array_equal(c.initial_q,np.zeros(6))
                    self.assertTrue(check_envelope(start,geometry=geometry,candidate=candidate_manifest('integrated_demo'))['contained'])
                    ends[r,order]=q.copy();pe,ae=pc.pose_error(pc.scanner_from_ee(model.forward(q,base)['link_6']),goal)
                    rows.append(dict(robot=r,order=order,q_start_deg=np.degrees(start).tolist(),q_end_deg=np.degrees(q).tolist(),
                        first_reached_step=first_reached,raw_dls_max_rad=rawmax,position_error_m=pe,angle_error_rad=ae))
        self.assertEqual(len(rows),19)
        output=os.environ.get('CR12_CPU_ARTIFACT_ROOT')
        if output:Path(output,'demo_prefixes.json').write_text(json.dumps(dict(scope='PRODUCTION_REFERENCE_DLS_INTEGRATOR_MONITOR_WITH_IDEAL_CPU_FEEDBACK_NOT_NATIVE',paths=rows),indent=2))

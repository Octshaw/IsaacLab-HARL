"""N15 formal CPU contracts, synthetic device data; no simulator or dated logs."""
from pathlib import Path
import copy,sys,unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'scripts/environments'))
from _cr12_gui_preparation import cpu_context
cpu_context()
import _cr12_pose_control as pc
import _cr12_reselected_control as new
from _cr12_transport_envelope import DEFAULT_URDF
from _cr12_layout_b_scenario import load_scenario,CONTROLLED_PATH,RESELECTED_PATH
from _cr12_demo_reference import make_reference,make_monitor,TaskJointArcReference
from _cr12_demo_spec import current_contract,contract_from_frozen,positioning_limit
from _cr12_identifiable_translation_adapter import ActualOnlyController
from _cr12_multi_robot_control import MultiRobotArmSession
from _cr12_identifiable_translation_contract import REQUIRED_SOURCE_CHECKS
from _cr12_native_time import NATIVE_DT
from _cr12_mobile_base import se2_pose

def fixture():
    scenario=load_scenario(CONTROLLED_PATH);model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    choice=scenario._document['control_execution']['requests'][1]
    q=np.array(choice['endpoint_seed']);base=se2_pose(*scenario.station(1,29))
    controller=ActualOnlyController(q,limits=pc.JOINT_LIMITS.astype(np.float32).astype(float),profile=pc.select_motion_profile(pc.DEMO_NO_ANCHOR))
    sample=dict(q=q+np.array([.0002,-.0001,0.,0.,0.,0.]),dq=np.zeros(6),com_local=np.zeros((7,3)),
        identity=dict(fixture='SYNTHETIC_N15',body_paths=['/World/CR12_1/'+n for n in pc.BODY_NAMES],
            joint_paths=['/World/CR12_1/joints/'+n for n in pc.JOINT_NAMES],fixed_base=False,
            body_indices=list(range(7)),joint_indices=list(range(6))),source='independent_native_getters',layout='carrier_floating')
    sample['com_local'][-1]=[.01,.02,.03]
    refresh(sample,model,base,1000)
    request=scenario.make_request(model,'SYNTHETIC_N15',1,29)
    return scenario,model,controller,sample,request

def refresh(s,model,base,step):
    s['clock']=[step,step*NATIVE_DT];s['body_poses']=model.forward(s['q'],base)
    s['jacobian']=model.jacobians(s['q'],base,s['com_local'][-1])[1]

def context(s):
    n=s['clock'][0];clock=dict(pre_count=n,post_count=n,pending=0,completed_time_s=s['clock'][1],phase='OUTSIDE_STEP')
    return dict(clock=clock,identity=dict(fixture='N15_CPU_STAGE'),view_identity=dict(fixture='N15_CPU_VIEW'),
        owner=dict(clock=copy.deepcopy(clock),owner_token=n,accepted_sequence=n))

class ControlledFirstRequestTests(unittest.TestCase):
    def test_inward_float32_domain_and_original_command_margin(self):
        limits=pc.JOINT_LIMITS.astype(np.float32).astype(float);lo,hi=new.planning_domain(limits)
        self.assertTrue(np.all(lo>=limits[:,0]+.02));self.assertTrue(np.all(hi<=limits[:,1]-.02))
        self.assertTrue(np.all(np.nextafter(lo.astype(np.float32),np.float32(-np.inf)).astype(float)<limits[:,0]+.02))
        c=pc.CommandIntegrator(np.zeros(6),limits=limits,profile=pc.select_motion_profile(pc.DEMO_NO_ANCHOR))
        c._command_limits(lo,'lower');c._command_limits(hi,'upper')
        with self.assertRaises(pc.PoseCheckError):c._command_limits(np.nextafter(lo.astype(np.float32),np.float32(-np.inf)).astype(float),'outside')

    def test_actual_start_base_goal_and_old_version_semantics(self):
        s,m,c,a,req=fixture();goal=s.world_goal(29)
        first=make_reference(s.profile,a,goal,m,scenario=s,request=req,controller=c)
        changed=copy.deepcopy(a);changed['q'][0]+=.005;base=a['body_poses']['agv'].copy();base[0,3]+=.0001;refresh(changed,m,base,1000)
        second=make_reference(s.profile,changed,goal,m,scenario=s,request=req,controller=c)
        np.testing.assert_array_equal(second.q0,changed['q']);np.testing.assert_array_equal(second.base,base)
        self.assertNotEqual(first.arc_steps,second.arc_steps)
        np.testing.assert_array_equal(second.reference(1000.),goal)
        old=load_scenario(RESELECTED_PATH)
        oldref=make_reference(old.profile,a,old.world_goal(29),m,scenario=old,request=req,controller=c)
        self.assertIsInstance(oldref,TaskJointArcReference);self.assertEqual(positioning_limit(old.profile),3120)

    def test_proposal_readback_failure_prediction_and_hold_do_not_advance(self):
        s,m,old,a,req=fixture();c=pc.CommandIntegrator(old.initial_q,limits=old.limits,profile=old.profile)
        ref=make_reference(s.profile,a,s.world_goal(29),m,scenario=s,request=req,controller=c)
        p,_,_=new.propose(c,a,ref,1);previous=c.previous.copy()
        for n in (1,ref.arc_steps,ref.reference_steps,ref.reference_steps+10):ref.pose(n);ref.increment(n,a)
        p2,_,_=new.propose(c,a,ref,1);np.testing.assert_array_equal(p.q,p2.q)
        np.testing.assert_array_equal(c.previous,previous);self.assertEqual(c.generation,0)
        with self.assertRaises(pc.PoseCheckError):c.commit(p,p.q+.001,p.dq)
        np.testing.assert_array_equal(c.previous,previous);self.assertEqual(c.generation,0)
        c.commit(p,p.q,p.dq)
        with self.assertRaises(pc.PoseCheckError):c.commit(p,p.q,p.dq)
        self.assertEqual(c.generation,1)
        np.testing.assert_array_equal(ref.increment(ref.reference_steps+1,a),np.zeros(6))
        np.testing.assert_array_equal(ref.pose(ref.reference_steps+1),ref.goal)

    def test_session_once_only_commit_observe_and_actual_previous_difference(self):
        s,m,c,a,req=fixture();before=c.previous.copy();rows=[]
        receipt=dict(clock=a['clock'],identity=a['identity'],phase='OUTSIDE_STEP',pending=0,owner_token=1000,checks=sorted(REQUIRED_SOURCE_CHECKS))
        session=MultiRobotArmSession(a,profile=s.profile,model=m,request=req,old_controller=c,context=context(a),
            source_receipt=receipt,baseline_completed=2,source_ref={'fixture':'CPU'},record=rows.append,first_arm_boundary=1000,scenario=s)
        self.assertFalse(np.array_equal(a['q'],session.controller.previous))
        cmd=session.prepare(a,context=context(a),source_ref={});self.assertIs(cmd,session.prepare(a,context=context(a),source_ref={}))
        self.assertEqual(session.commits,0);self.assertEqual(session.controller.generation,0)
        p=cmd['proposal'];session.committed(cmd,a,context(a),p.q,p.dq)
        with self.assertRaises(Exception):session.committed(cmd,a,context(a),p.q,p.dq)
        q=np.asarray(a['q']);a['q']=q+.5*(p.q-q);a['dq']=(a['q']-q)/pc.DT
        refresh(a,m,a['body_poses']['agv'],1001)
        session.observe(a,context=context(a),source_ref={})
        with self.assertRaises(Exception):session.observe(a,context=context(a),source_ref={})
        self.assertEqual(session.feedback_count,1);self.assertEqual(session.commits,1)
        self.assertIsNotNone(session.prepare(a,context=context(a),source_ref={}))
        np.testing.assert_array_equal(c.previous,before)

    def test_bridge_true_goal_continuity_and_timing_monitor(self):
        s,m,c,a,req=fixture();ref=make_reference(s.profile,a,s.world_goal(29),m,scenario=s,request=req,controller=c)
        for n in (ref.arc_steps,ref.reference_steps):
            pe,ae=pc.pose_error(ref.pose(n),ref.pose(n+1));self.assertLess(pe,1e-5);self.assertLess(ae,1e-5)
        np.testing.assert_allclose(ref.pose(ref.reference_steps),ref.goal,atol=1e-15)
        mon=make_monitor(ref,c);self.assertEqual(mon.profile.reference_seconds,ref.reference_steps*pc.DT)
        self.assertEqual(mon.profile.max_steps,ref.total_steps)

    def test_entry_config_station_budget_geometry_and_registration(self):
        from _cr12_shared_task_scenario import scenario_from_identity
        from _cr12_multi_robot_scene import geometry_contract
        contract=current_contract(new.SELECTION);s=contract.load_scenario();old=load_scenario(RESELECTED_PATH)
        self.assertEqual(s._goals,old._goals);self.assertEqual(s._initial,old._initial)
        self.assertEqual(s._document['probe_requests'],[[0,0],[1,29],[2,2]])
        for choice in s._document['control_execution']['requests']:
            self.assertEqual(list(s.station(choice['robot_id'],choice['task_id'])),choice['station_xyzyaw'])
        self.assertEqual(scenario_from_identity(s.identity()).identity(),s.identity())
        self.assertEqual(contract_from_frozen(dict(observation_selection=new.SELECTION,profile=contract.profile_manifest())).contract_sha256(),contract.contract_sha256())
        self.assertEqual(contract.BUSINESS_INTERVAL_LIMIT,24708);self.assertEqual(contract.BUSINESS_TRANSITION_LIMIT,2059)
        self.assertEqual(contract.SOURCE_LIMIT,24712);self.assertEqual(contract.TOTAL_PHYSICS_LIMIT,24716)
        self.assertEqual(geometry_contract(scenario=s)['collision_refinement']['carrier_geometry_mode'],'carrier_authored_cube_obb_v1')
        self.assertEqual(contract.profile_manifest()['control_execution']['version'],new.VERSION)
        self.assertNotIn('control_execution',current_contract('layout-b-m3n50-reselected-first-requests').profile_manifest())
        # Exercise the actual CLI selector and shared main. Stop at the existing
        # App-owning port, before it is entered; no Native initialization.
        import json,runpy,tempfile
        from unittest.mock import patch
        import run_cr12_shared_speed_margin as entry
        with tempfile.TemporaryDirectory() as folder:
            frozen=Path(folder)/'preflight.json'
            frozen.write_text(json.dumps({'observation_selection':new.SELECTION}),encoding='utf8')
            with patch.object(entry.mounted,'main',return_value=0) as port,patch.object(sys,'argv',['run_cr12_layout_b_probe.py','--preflight',str(frozen)]):
                with self.assertRaises(SystemExit) as stopped:
                    runpy.run_path(str(ROOT/'scripts/environments/run_cr12_layout_b_probe.py'),run_name='__main__')
            self.assertEqual(stopped.exception.code,0)
            loaded=port.call_args.kwargs['candidate_contract']
            self.assertEqual(loaded.contract_sha256(),contract.contract_sha256())
            self.assertEqual(port.call_args.kwargs['validator'].__module__,'_cr12_integrated_demo_supervision')

if __name__=='__main__':unittest.main()

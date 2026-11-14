"""Contract-scoped production mathematics; synthetic ports, no App/prepare/raw replay."""
from pathlib import Path
import sys,copy,json,unittest
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
from _cr12_gui_preparation import cpu_context
cpu_context()
import numpy as np
import _cr12_pose_control as pc
import _cr12_demo_spec as spec
from _cr12_shared_task_scenario import scenario_from_identity
from _cr12_arm_positioning_session import controller_state,numeric_state
# The business reader imports torch but performs no tensor/device work here.
# Import before legacy NumPy fixture modules install their narrower import barrier.
import _cr12_multi_robot_review as review

# Native 4729b331/source7106 compact extract. No submitted failed command.
INITIAL=[-3.455119440332055e-05,-1.4488702618109528e-05,3.06193542201072e-05,-5.359466013032943e-05,.00020031908934470266,.0001643115101614967]
ACTUAL=[-.05182124301791191,.37722092866897583,-.07351715117692947,-.001997301820665598,.08025500923395157,.0015679084463045]
DQ=[-.0001181506086140871,-.03473326563835144,-.022799722850322723,-.011623216792941093,-.008401615545153618,.010477498173713684]
PREVIOUS=[-.052797142416238785,.3576115071773529,-.08722484111785889,-.010500882752239704,.07490506023168564,.007566061802208424]
REFERENCE=[-.05259358137845993,.3639691472053528,-.08273496478796005,-.007724008522927761,.07668983191251755,.005557750817388296]

def real_controller(motion):
    c=pc.CommandIntegrator(INITIAL,profile=motion)
    c._previous=np.array(PREVIOUS,dtype=np.float32);c.generation=6081
    return c

class InitialAnchorPolicyTests(unittest.TestCase):
    def new_motion(self,selection='staggered-multidirection-demo'):
        s=spec.current_contract(selection).load_scenario()
        return spec.motion_for(s.profile,scenario=s)

    def test_real_idle_old_rejects_new_production_allows_without_commit(self):
        old=real_controller(pc.MotionProfile('integrated_task_demo_v1'))
        with self.assertRaisesRegex(pc.PoseCheckError,'q_proposal exceeds the fixed initial-anchor'):
            old.propose(ACTUAL,DQ,REFERENCE)
        new=real_controller(self.new_motion());before=numeric_state(new)
        p=new.propose(ACTUAL,DQ,REFERENCE)
        expected=(np.array(PREVIOUS,dtype=np.float32).astype(float)+2*pc.DT*(np.array(REFERENCE)-ACTUAL)).astype(np.float32)
        np.testing.assert_array_equal(p.q,expected)
        self.assertEqual(numeric_state(new),before)
        self.assertAlmostEqual(np.degrees(p.q[2]-new.initial_q[2]),-5.0081720308135615)

    def test_legacy_profiles_and_whole_box_angles_unchanged(self):
        for name,angles in [('formal',(5,)*6),('manual_visible_local_v1',(5,)*6),('shared_m2n1',(5,30,5,5,30,5)),('integrated_task_demo_v1',(5,25,5,5,5,5))]:
            m=pc.select_motion_profile(name);self.assertEqual(m.trust_policy,pc.FIXED_INITIAL_ANCHOR_BOX)
            np.testing.assert_array_equal(m.trust_degrees,angles)
            c=pc.CommandIntegrator(np.zeros(6),profile=m)
            with self.assertRaisesRegex(pc.PoseCheckError,'actual q exceeds'):
                c.check_actual(np.radians([6,0,0,0,0,0]),np.zeros(6))
        from _cr12_policy_path_preflight import _radius
        self.assertEqual(_radius([1.,2.],np.radians(pc.FORMAL_PROFILE.trust_degrees)),6*np.sin(np.radians(2.5)))

    def test_explicit_selection_and_old_identity_restore(self):
        for selection in ('baseline','integrated-demo','staggered-multidirection-demo'):
            old=spec.selected_contract(selection);new=spec.current_contract(selection)
            a,b=old.load_scenario(),new.load_scenario()
            self.assertEqual(a.raw,b.raw);self.assertEqual(old.limits(),new.limits())
            self.assertEqual(old.execution_conditions(),new.execution_conditions())
            budget=b.execution_contract();policy=budget.pop('control_policy')
            self.assertEqual(budget,a.execution_contract());self.assertEqual(policy['trust_policy'],pc.NO_INITIAL_ANCHOR_BOX)
            self.assertNotEqual(a.execution_contract_sha256(),b.execution_contract_sha256())
            for c in (old,new):
                frozen=dict(observation_selection=selection,profile=c.profile_manifest())
                restored=spec.contract_from_frozen(frozen)
                self.assertEqual(restored.profile_manifest(),c.profile_manifest())
                scene=scenario_from_identity(c.load_scenario().identity())
                self.assertEqual(spec.motion_for(scene.profile,scenario=scene).trust_policy,
                    pc.FIXED_INITIAL_ANCHOR_BOX if c is old else pc.NO_INITIAL_ANCHOR_BOX)
        self.assertIsNone(spec.current_contract('central-camera-check').load_scenario().control_revision)
        historical=spec.selected_contract('staggered-multidirection-demo').load_scenario()
        self.assertEqual(historical.execution_contract_sha256(),'2d0a155b65967a80cf6609c0f9a1252b0ff5898ca4ab0099aff76e7ad450570e')

    def test_all_three_boxes_disabled_but_not_other_numeric_guards(self):
        c=pc.CommandIntegrator(np.zeros(6),profile=self.new_motion());q=np.radians([6,0,0,0,0,0])
        c.check_actual(q,np.zeros(6));c._command_limits(q,'q_IK')
        c._previous=q.astype(np.float32);c.propose(q,np.zeros(6),q)
        np.testing.assert_array_equal(c.initial_q,np.zeros(6))
        z=np.zeros(6)
        def rejected(actual,ik,pattern,previous=None,dq=None):
            d=pc.CommandIntegrator(z,profile=self.new_motion())
            if previous is not None:d._previous=np.asarray(previous,dtype=np.float32)
            with self.assertRaisesRegex(pc.PoseCheckError,pattern):d.propose(actual,z if dq is None else dq,ik)
        rejected([3.1,0,0,0,0,0],z,'Actual joint exceeds hard limit')
        rejected(z,[3.05,0,0,0,0,0],'hard-limit margin')
        rejected(z,[.04,0,0,0,0,0],'Raw DLS update')
        rejected(z,z,'Accumulated command error',previous=[.04,0,0,0,0,0])
        rejected(z,z,'Actual joint speed',dq=[.26,0,0,0,0,0])
        rejected([float('nan'),0,0,0,0,0],z,'non-finite')
        rejected(z,[float('inf'),0,0,0,0,0],'non-finite')
        d=pc.CommandIntegrator(z,profile=self.new_motion())
        with self.assertRaisesRegex(pc.PoseCheckError,'Submitted position step'):
            d._proposal_limits(np.array([.00126,0,0,0,0,0]),z)
        with self.assertRaisesRegex(pc.PoseCheckError,'hard-limit margin'):
            d._proposal_limits(np.array([3.05,0,0,0,0,0]),z)
        # Given unchanged raw delta and gain, reachable command speed is <=~.07,
        # so a .15 violation is already prevented by earlier checks. No bypass.
        p=d.propose(z,z,np.array([.035,0,0,0,0,0]));self.assertLess(max(abs(p.dq)),.15)
        rejected(z,[.08,0,0,0,0,0],'Raw DLS update')

    def test_fresh_adapter_uses_explicit_motion_and_legacy_default(self):
        from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter,ActualOnlyController
        for motion in (None,self.new_motion()):
            fake=SimpleNamespace(candidate_profile=spec.PROFILE,controller=None,motion_profile=motion,
                parameter_admission=dict(joints=dict(get_dof_limits=pc.JOINT_LIMITS)),_validate_sample=lambda s:None,_emit=lambda row:None)
            fake.controller_state=lambda:controller_state(fake.controller)
            IdentifiableTranslationNumpyAdapter.start_controller(fake,dict(q=np.array(INITIAL),dq=np.zeros(6),clock=[2,2*pc.DT]))
            self.assertIsInstance(fake.controller,ActualOnlyController)
            self.assertEqual(fake.controller.profile,motion or spec.motion_for(spec.PROFILE))
            np.testing.assert_array_equal(fake.controller.initial_q,INITIAL)

    def test_commit_identity_generation_and_reviewer_state(self):
        from _cr12_multi_robot_numeric_review import NumericSourceSink
        c=real_controller(self.new_motion());p=c.propose(ACTUAL,DQ,REFERENCE);anchor=c.initial_q.copy()
        c.commit(p,p.q,p.dq);self.assertEqual(c.generation,6082);np.testing.assert_array_equal(c.initial_q,anchor)
        with self.assertRaisesRegex(pc.PoseCheckError,'Stale or foreign'):c.commit(p,p.q,p.dq)
        saved=controller_state(c);sink=object.__new__(NumericSourceSink)
        sink._state(saved,c,saved['object_id'])
        bad=copy.deepcopy(saved);bad['trust_policy']=pc.FIXED_INITIAL_ANCHOR_BOX
        with self.assertRaises(Exception):sink._state(bad,c,saved['object_id'])
        p2=c.propose(ACTUAL,DQ,REFERENCE);wrong=p2.q.astype(float);wrong[0]+=.0001
        with self.assertRaisesRegex(pc.PoseCheckError,'Submitted targets differ'):c.commit(p2,wrong,p2.dq)
        self.assertEqual(c.generation,6082)

    def test_real_session_clone_idle_transport_and_retarget_preserve_policy(self):
        from test_cr12_arm_positioning_adapter import adapter_fixture,context,receipt
        from test_cr12_multi_robot_control import native_sample
        from _cr12_mobile_base import se2_pose
        from _cr12_multi_robot_control import MultiRobotArmSession
        from _cr12_identifiable_translation_adapter import ActualOnlyController
        scene=spec.current_contract('staggered-multidirection-demo').load_scenario()
        f,_,_=adapter_fixture()
        sample=native_sample(f,1164,q=np.zeros(6),base=se2_pose(*scene.station(0,1)))
        old=ActualOnlyController(INITIAL,profile=spec.motion_for(scene.profile,scenario=scene))
        session=MultiRobotArmSession(model=f.adapter.model,request=scene.make_request(f.adapter.model,'SYNTHETIC_CPU',0,1),
            sample=sample,old_controller=old,context=context(f),source_receipt=receipt(sample),baseline_completed=2,
            source_ref={},record=lambda r:None,profile=scene.profile,first_arm_boundary=1164,scenario=scene)
        self.assertEqual(numeric_state(session.controller),numeric_state(old))
        self.assertIsNot(session.controller,old)
        cmd=session.prepare(sample,context=context(f),source_ref={});p=cmd['proposal']
        session.committed(cmd,sample,context(f),p.q,p.dq)
        sample=native_sample(f,1165,q=p.q);session.observe(sample,context=context(f),source_ref={})
        ctl=session.controller;before=numeric_state(ctl)
        # Explicit synthetic terminal-prefix fixture, NOT arrival/Camera/authority proof.
        session.phase='REQUEST_COMPLETE'
        session.enter_idle(sample,context=context(f),source_ref={},retirement_record={'SYNTHETIC_ONLY':True})
        self.assertEqual(numeric_state(ctl),before)
        np.testing.assert_array_equal(session.idle_q_reference,p.q)
        session.begin_transport_hold(sample,request=scene.make_request(f.adapter.model,'SYNTHETIC_CPU',0,0),
            context=context(f),source_ref={},completion_record={'SYNTHETIC_ONLY':True},route_targets=1)
        self.assertEqual(numeric_state(ctl),before)
        cmd=session.prepare(sample,context=context(f),source_ref={});p=cmd['proposal']
        session.committed(cmd,sample,context(f),p.q,p.dq)
        sample=native_sample(f,1166,q=p.q,base=se2_pose(*scene.station(0,0)))
        session.observe(sample,context=context(f),source_ref={})
        before=numeric_state(ctl)
        session.retarget_positioning(sample,context=context(f),source_ref={})
        self.assertIs(session.controller,ctl);self.assertEqual(numeric_state(ctl),before)
        np.testing.assert_array_equal(ctl.initial_q,INITIAL)
        self.assertEqual(ctl.profile.trust_policy,pc.NO_INITIAL_ANCHOR_BOX)
        self.assertEqual(numeric_state(old),{k:v for k,v in session.old_state.items() if k!='object_id'})

    def test_numeric_reader_restores_frozen_policy_and_rejects_drift(self):
        from test_cr12_arm_positioning_adapter import adapter_fixture,context,receipt
        from test_cr12_multi_robot_control import native_sample
        from _cr12_mobile_base import se2_pose
        from _cr12_multi_robot_control import MultiRobotArmSession
        from _cr12_multi_robot_numeric_review import NumericSourceSink
        from _cr12_identifiable_translation_adapter import ActualOnlyController
        for factory in (spec.selected_contract,spec.current_contract):
            contract=factory('staggered-multidirection-demo')
            # This is a synthetic route-complete boundary, not a replay of a native route.
            scene=spec.contract_from_frozen(dict(observation_selection='staggered-multidirection-demo',
                profile=contract.profile_manifest())).load_scenario()
            f,_,_=adapter_fixture();model=f.adapter.model
            sample=native_sample(f,1164,q=np.zeros(6),base=se2_pose(*scene.station(0,1)))
            old=ActualOnlyController(INITIAL,profile=spec.motion_for(scene.profile,scenario=scene))
            session=MultiRobotArmSession(model=model,request=scene.make_request(model,'SYNTHETIC_CPU',0,1),
                sample=sample,old_controller=old,context=context(f),source_receipt=receipt(sample),
                baseline_completed=2,source_ref={},record=lambda r:None,profile=scene.profile,
                first_arm_boundary=1164,scenario=scene)
            command=session.prepare(sample,context=context(f),source_ref={})
            event=dict(event='arm_positioning_transfer',robot_id=0,evidence=session.transfer)
            def reader():
                s=NumericSourceSink(dict(robots=[dict(model=model)]*2,scenario=scene.identity()))
                s.sources[0]=sample;s.baseline=[2,2*pc.DT]
                s.routes[0]=dict(metrics=dict(measurements=1162),task_id=1)
                s.route_rows[0]=1162;s.route_base[0]=dict(clock=[2,2*pc.DT])
                s.route_history[0]=[dict(complete=True)]
                s.first_proposals[0]=(dict(evidence=command['evidence']),{})
                return s
            sink=reader();sink._consume(event,{})
            self.assertEqual(numeric_state(sink.controls[0]['controller']),numeric_state(session.controller))
            np.testing.assert_array_equal(sink.controls[0]['command'].q,command['proposal'].q)
            changed=copy.deepcopy(event)
            changed['evidence']['old_controller']['profile']=(pc.DEMO_NO_ANCHOR
                if old.profile.trust_policy==pc.FIXED_INITIAL_ANCHOR_BOX else spec.MOTION)
            with self.assertRaisesRegex(ValueError,'Fixed motion profile differs'):
                reader()._consume(changed,{})

    def test_review_entry_selects_recorded_contract_before_streaming(self):
        import tempfile
        from unittest.mock import patch
        class Selected(Exception):pass
        for selection in ('baseline','integrated-demo','staggered-multidirection-demo'):
            for factory in (spec.selected_contract,spec.current_contract):
                contract=factory(selection);scene=contract.load_scenario();captured={}
                def inspect(**kwargs):
                    captured.update(kwargs);raise Selected()
                with tempfile.TemporaryDirectory() as temp:
                    path=Path(temp)/'nonexistent_raw.jsonl'
                    path.with_name('preflight.json').write_text(json.dumps(dict(
                        observation_selection=selection,profile=contract.profile_manifest())),encoding='utf8')
                    with patch.object(review,'NativeAndNumericSink',side_effect=inspect):
                        with self.assertRaises(Selected):review.review_attempt_raw(path,identity=dict(profile=scene.profile))
                self.assertEqual(captured['scenario'].identity(),scene.identity())
                self.assertEqual(captured['contract'].scene_contract(),contract.scene_contract())
                self.assertEqual(spec.motion_for(scene.profile,scenario=captured['scenario']).name,
                    spec.motion_for(scene.profile,scenario=scene).name)

if __name__=='__main__':unittest.main()

"""Production FD disposition consumers; saved samples and explicit CPU doubles only."""
import copy,json,unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from _cr12_demo_fd_fixture import DATA
from test_cr12_arm_positioning_adapter import receipt
import _cr12_demo_fd_diagnostic as fd
import _cr12_identifiable_translation_contract as c
import _cr12_integrated_demo_profile as demo
import _cr12_pose_control as pc
from _cr12_identifiable_translation_runtime import TranslationGuardWriter
from _cr12_mobile_native import RootMotionWriter
from _cr12_multi_robot_control import validate_slot_source
from _cr12_multi_robot_numeric_review import NumericSourceSink,RouteMotionDiagnostics
from _cr12_shared_task_scenario import load_scenario,scenario_from_identity
from _cr12_transport_envelope import DEFAULT_URDF

def arrays(s):
    z=copy.deepcopy(s)
    for k in ('root_pose','root_com_velocity_w','root_link_velocity_w','body_com_velocity_w','body_link_velocity_w','com_local','q','dq','jacobian'):
        if k in z:z[k]=np.asarray(z[k],float)
    if 'body_poses' in z:z['body_poses']={k:np.asarray(v,float) for k,v in z['body_poses'].items()}
    for k in ('pose','link_velocity_w','com_velocity_w'):z['carrier'][k]=np.asarray(z['carrier'][k],float)
    return z

def writer(a):
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    return TranslationGuardWriter(SimpleNamespace(read=lambda:a,model=model,layout='carrier_floating'))

class DemoFDDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.a,self.b=map(arrays,DATA['pair'])
        self.scenario=load_scenario(profile=demo.CANDIDATE,planning_policy=demo.PLANNING_POLICY,root_linear_fd_revision=fd.REVISION)
    def test_actual_pair_writer_source_and_legacy(self):
        old=writer(self.a)
        with self.assertRaises(pc.PoseCheckError) as caught:old.check_next(self.b,self.b['carrier']['pose'])
        self.assertEqual(caught.exception.details['metric'],'fd_linear_mps');self.assertTrue(old.poisoned)
        new=writer(self.a);row=new.check_next(self.b,self.b['carrier']['pose'],root_linear_fd_revision=fd.REVISION)
        self.assertFalse(new.poisoned);self.assertIs(new.last,self.b);self.assertTrue(row['checks_passed'])
        self.assertEqual(row['fd_linear_error_mps'],.0017048128264013952)
        self.assertTrue(row['root_linear_fd_diagnostic']['exceeded'])
        checked=validate_slot_source(self.b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
        self.assertTrue(checked['passed'],checked['failures'])
        old_scenario=load_scenario(profile=demo.CANDIDATE,planning_policy=demo.PLANNING_POLICY)
        old_check=validate_slot_source(self.b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=old_scenario)
        self.assertEqual({f['gate'] for f in old_check['failures']},{'root_fd_linear_mps','agv_fd_linear_mps'})

    def test_window_last_and_slot_isolation(self):
        # Real saved root/carrier values. Missing historical FK/J arrays are NOT synthesized as feedback.
        # Spatial port is stubbed only in this continuity test; full actual pair above uses original spatial checks.
        stats=fd.Summary(fd.REVISION);slots=[]
        for r in (0,1):
            samples=[arrays(x['sample']) for x in DATA['window'] if x['robot']==r]
            for s in samples:s['identity']={'test_slot':r,'native_view':s['common_sync']['articulation_view_id']}
            w=writer(self.a);w.last=w.initial=samples[0];w._check_spatial=lambda s:None
            for s in samples[1:]:
                row=w.check_next(s,s['carrier']['pose'],root_linear_fd_revision=fd.REVISION)
                self.assertIs(w.last,s);self.assertFalse(w.poisoned);self.assertTrue(row['checks_passed'])
            self.assertEqual(w.observations,51);slots.append(w)
        self.assertIsNot(slots[0].last,slots[1].last)

    def test_bad_outputs_and_mixed_failures_still_reject(self):
        cases=[('speed','base_linear_speed_mps'),('jump','base_translation_increment_m'),
            ('angular','root_fd_angular_rps'),('carrier','carrier_fd_linear_mps'),('clock','adjacent_actual_clock'),
            ('identity','pair_articulation_identity')]
        for kind,gate in cases:
            b=copy.deepcopy(self.b)
            if kind=='speed':b['root_link_velocity_w'][0]=.2
            if kind=='jump':b['root_pose'][0,3]+=.002
            if kind=='angular':b['root_link_velocity_w'][3]=.02
            if kind=='carrier':b['carrier']['link_velocity_w'][0]=.003
            if kind=='clock':b['clock'][0]+=1
            if kind=='identity':b['identity']['view_object_id']+=1
            checked=validate_slot_source(b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
            self.assertFalse(checked['passed']);self.assertIn(gate,[f['gate'] for f in checked['failures']])
        for value in (np.nan,np.inf):
            b=copy.deepcopy(self.b);b['root_link_velocity_w'][0]=value
            with self.assertRaises(ValueError):c.pair_metrics(self.a,b,root_linear_fd_revision=fd.REVISION)
        with self.assertRaises((ValueError,TypeError)):c.pair_metrics(None,self.b,root_linear_fd_revision=fd.REVISION)
        # Writer continues to later angular check instead of returning after the diagnostic.
        b=copy.deepcopy(self.b);b['root_link_velocity_w'][3]=.003
        w=writer(self.a);w._check_spatial=lambda s:None
        w.last=copy.deepcopy(self.a);w.last['root_link_velocity_w'][3]=.003
        previous=w.last
        with self.assertRaises(pc.PoseCheckError) as caught:w.check_next(b,b['carrier']['pose'],root_linear_fd_revision=fd.REVISION)
        self.assertTrue(w.poisoned);self.assertIs(w.last,previous)
        self.assertEqual(caught.exception.details['metric'],'fd_angular_rps')

    def test_version_and_independent_review_cannot_trust_flags(self):
        old=load_scenario(profile=demo.CANDIDATE,planning_policy=demo.PLANNING_POLICY)
        self.assertNotIn('root_linear_fd_revision',old.identity())
        self.assertIsNone(fd.for_scenario(scenario_from_identity(old.identity())))
        self.assertEqual(fd.for_scenario(scenario_from_identity(self.scenario.identity())),fd.REVISION)
        self.assertNotEqual(old.execution_contract_sha256(),self.scenario.execution_contract_sha256())
        bad=self.scenario.identity();bad.pop('root_linear_fd_revision')
        with self.assertRaises(ValueError):scenario_from_identity(bad)
        model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
        context=dict(robots=[dict(model=model),dict(model=model)],scenario=self.scenario.identity())
        sink=NumericSourceSink(context,scenario=self.scenario)
        sink.previous[1]=self.a;sink.sources[1]=self.b
        checked=validate_slot_source(self.b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
        record=dict(event='m2_slot_source',robot_id=1,clock=self.b['clock'],source_receipt=receipt(self.b),
            route_row=None,phase='ARM_POSITIONING',task_id=None,checks=checked)
        sink._consume(record,dict(journal_sequence=1))
        self.assertEqual(sink.source_receipts[1]['identity'],self.b['identity'])
        self.assertEqual(sink.source_receipts[1]['clock'],self.b['clock'])
        self.assertEqual(sink.summary()['root_linear_fd_diagnostics']['rows'][0]['exceeded_count'],1)
        # Real event order: bind before first route; retirement then new binding
        # before retarget. A cached route is not the current lifecycle owner.
        sink._consume(dict(event='m2_binding',robot_id=1,binding={'task_id':2}),dict(journal_sequence=2))
        record['task_id']=2
        sink._consume(record,dict(journal_sequence=3))
        sink._consume(dict(event='m2_adapter_retired',robot_id=1),dict(journal_sequence=4))
        record['task_id']=None
        sink._consume(record,dict(journal_sequence=5))
        sink._consume(dict(event='m2_binding',robot_id=1,binding={'task_id':3}),dict(journal_sequence=6))
        record['task_id']=3
        sink._consume(record,dict(journal_sequence=7))
        forged_task=copy.deepcopy(record);forged_task['task_id']=2
        with self.assertRaisesRegex(ValueError,'lifecycle binding'):sink._consume(forged_task,dict(journal_sequence=8))
        forged=copy.deepcopy(record);forged['checks']['pair']['root_linear_fd_diagnostic']['root']['exceeded']=False
        with self.assertRaisesRegex(ValueError,'linear FD diagnosis differs'):sink._consume(forged,dict(journal_sequence=2))

    def test_planning_premises_pass_fail_and_outside(self):
        # Minimal synthetic route association; actual production offline premise consumer.
        I=np.eye(4);sample=copy.deepcopy(self.b)
        def source(k,v):return dict(clock=[k,k*c.H],identity={'x':1},carrier_identity={'x':2},
            root=I.copy(),agv=I.copy(),carrier=I.copy(),velocity=np.array([v,0,0,0,0,0.]))
        for value,outside,expected in ((0.,False,'OFFLINE_PREDICATES_SATISFIED'),(.002,False,'OFFLINE_PREDICATE_FAILURE'),(.002,True,'NOT_APPLICABLE_OUTSIDE_ACTIVE_TARGET_CONSUMPTION')):
            d=RouteMotionDiagnostics(self.scenario);targets=np.array([[0,0,0,0,0,0,1.]]*2)
            plan=dict(targets_xyzw=targets,route_steps=1,target_count=2,metrics=dict(measurements=2),M0=I,
                planning_policy={},delta_yaw_rad=0.)
            d.consume(dict(event='m2_route_begin',robot_id=0,task_id=0,clock=[0,0.],plan=plan),dict(journal_sequence=1))
            active=d.active[0];k=3 if outside else 1
            active['pending']=dict(index=k-1,clock=[k-1,(k-1)*c.H],returned=True,target=targets[min(k-1,1)][None].astype(np.float32))
            d._observe(active,source(k-1,value),source(k,value),dict(journal_sequence=2))
            self.assertEqual(active['last']['premises_status'],expected)
            self.assertEqual(d.errors,0)

    def test_full_review_selects_recorded_revision_not_current_default(self):
        import _cr12_multi_robot_review as review
        old=load_scenario(profile=demo.CANDIDATE,planning_policy=demo.PLANNING_POLICY)
        class Inspected(Exception):pass
        for recorded in (None,old,self.scenario,demo.load_scenario()):
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/'probe_trace.jsonl'
                if recorded is not None:
                    p.with_name('preflight.json').write_text(json.dumps({'profile':{'scenario':recorded.identity()}}))
                def inspect(path,*,sinks,**kwargs):
                    selected=sinks[1].scenario
                    self.assertEqual(fd.for_scenario(selected),None if recorded is None else fd.for_scenario(recorded))
                    self.assertEqual(sinks[0].contract.scene_contract(),__import__('_cr12_multi_robot_scene').scene_contract(scenario=selected))
                    raise Inspected()
                with patch.object(review,'review_stream',side_effect=inspect),self.assertRaises(Inspected):
                    review.review_attempt_raw(p,identity={'profile':demo.CANDIDATE})

if __name__=='__main__':unittest.main()

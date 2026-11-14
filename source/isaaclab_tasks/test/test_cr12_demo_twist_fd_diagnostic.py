"""v2 increment: saved native samples + identified mathematical/port doubles.

Run explicitly for this revision; not added to every manual launch's test suite.
"""
import copy, unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from _cr12_demo_twist_fd_fixture import DATA
from test_cr12_demo_fd_diagnostic import arrays,writer
import _cr12_demo_fd_diagnostic as fd
import _cr12_integrated_demo_profile as demo
import _cr12_identifiable_translation_contract as c
import _cr12_mobile_native as n
import _cr12_pose_control as pc
import _cr12_task_station_planar_contract as planar
from _cr12_multi_robot_control import validate_slot_source
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_transport_envelope import DEFAULT_URDF

class TwistFDTests(unittest.TestCase):
    def setUp(self):
        self.a,self.b=map(arrays,DATA['pair']);self.scenario=demo.load_scenario()
        self.model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)

    def test_actual_pair_all_three_writer_and_source_semantics(self):
        for revision,metric in ((None,'fd_linear_mps'),(fd.REVISION,'fd_angular_rps'),(fd.TWIST_REVISION,None)):
            w=writer(self.a)
            if metric:
                with self.assertRaises(pc.PoseCheckError) as e:w.check_next(self.b,self.b['carrier']['pose'],root_linear_fd_revision=revision)
                self.assertEqual(e.exception.details['metric'],metric);self.assertTrue(w.poisoned);self.assertIs(w.last,self.a)
            else:
                row=w.check_next(self.b,self.b['carrier']['pose'],root_linear_fd_revision=revision)
                self.assertTrue(row['checks_passed']);self.assertIs(w.last,self.b);self.assertFalse(w.poisoned)
                self.assertEqual(row['fd_angular_error_rps'],.002500785380510241)
                self.assertTrue(row['root_angular_fd_diagnostic']['exceeded'])
            pair=c.pair_metrics(self.a,self.b,root_linear_fd_revision=revision)
            gates={x['gate'] for x in pair['failures']}
            self.assertEqual(gates,({'root_fd_linear_mps','agv_fd_linear_mps','root_fd_angular_rps','agv_fd_angular_rps'} if revision is None else
                {'root_fd_angular_rps','agv_fd_angular_rps'} if revision==fd.REVISION else set()))
        checked=validate_slot_source(self.b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
        self.assertTrue(checked['passed'],checked['failures'])

    def test_saved_window_continuity_and_two_slots(self):
        slots=[]
        for robot in (0,1):
            ss=[arrays(x['sample']) for x in DATA['window'] if x['robot']==robot]
            w=writer(self.a);w.last=w.initial=ss[0]
            # Compact window lacks FK/J: only spatial port stubbed here, not in full pair test.
            w._check_spatial=lambda s:None
            for s in ss[1:]:
                row=w.check_next(s,s['carrier']['pose'],root_linear_fd_revision=fd.TWIST_REVISION)
                self.assertIs(w.last,s);self.assertTrue(row['checks_passed'])
            self.assertEqual(w.observations,51);self.assertFalse(w.poisoned);slots.append(w)
        self.assertIsNot(slots[0].last,slots[1].last)

    def coherent(self,omega):
        s=copy.deepcopy(self.a);s['dq'][:]=0;omega=np.array(omega,float);root=s['root_pose']
        s['root_link_velocity_w']=np.r_[np.zeros(3),omega]
        s['root_com_velocity_w']=np.r_[np.cross(omega,root[:3,:3]@s['com_local'][0]),omega]
        for i,name in enumerate(n.BODY_NAMES):
            pose=s['body_poses'][name];com=pose[:3,3]+pose[:3,:3]@s['com_local'][i]
            s['body_com_velocity_w'][i]=np.r_[np.cross(omega,com-root[:3,3]),omega]
            s['body_link_velocity_w'][i]=n.com_to_link_twist(s['body_com_velocity_w'][i],pose,s['com_local'][i])
        t=copy.deepcopy(s);t['clock']=[s['clock'][0]+1,s['clock'][1]+c.H];t['carrier']['clock']=list(t['clock'])
        return s,t

    def test_coherent_bias_and_remaining_actual_consumers(self):
        for omega,passes in ((.004,True),(.2,False)):
            a,b=self.coherent([0,0,omega]);w=writer(a);w._check_spatial(b)
            checked=validate_slot_source(b,a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
            self.assertEqual(checked['passed'],passes)
            if passes:
                self.assertTrue(w.check_next(b,b['carrier']['pose'],root_linear_fd_revision=fd.TWIST_REVISION)['checks_passed'])
            else:
                self.assertIn('base_angular_speed_rps',[x['gate'] for x in checked['failures']])
                with self.assertRaises(pc.PoseCheckError):w.check_next(b,b['carrier']['pose'],root_linear_fd_revision=fd.TWIST_REVISION)
        for kind,gate in (('jump','base_rotation_increment_rad'),('carrier_linear','carrier_fd_linear_mps'),
                          ('carrier_angular','carrier_fd_angular_rps'),('clock','adjacent_actual_clock'),('identity','pair_articulation_identity')):
            b=copy.deepcopy(self.b)
            if kind=='jump':b['root_pose'][:3,:3]=pc.rotation_axis_angle([1,0,0],.002)@b['root_pose'][:3,:3]
            elif kind=='carrier_linear':b['carrier']['link_velocity_w'][0]=.003
            elif kind=='carrier_angular':b['carrier']['link_velocity_w'][5]=.004
            elif kind=='clock':b['clock'][0]+=1
            else:b['identity']['view_object_id']+=1
            checked=validate_slot_source(b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
            self.assertFalse(checked['passed']);self.assertIn(gate,[x['gate'] for x in checked['failures']])
        for value in (np.nan,np.inf):
            b=copy.deepcopy(self.b);b['root_link_velocity_w'][5]=value
            with self.assertRaises(ValueError):c.pair_metrics(self.a,b,root_linear_fd_revision=fd.TWIST_REVISION)
        from _cr12_single_view_capture import check_arrived_hold,CaptureRequestError
        with self.assertRaises(CaptureRequestError):check_arrived_hold(0.,np.deg2rad(.3),np.zeros(6))
        with self.assertRaises(CaptureRequestError):check_arrived_hold(0.,0.,np.full(6,.02))

    def test_central_witness_still_required(self):
        # Synthetic static route at a declared central row. Frozen plan validator is
        # stubbed, actual pair and planar response/witness consumers are executed.
        a,b=self.coherent([0,0,.004]);pose=b['carrier']['pose']
        from scipy.spatial.transform import Rotation
        target=np.r_[pose[:3,3],Rotation.from_matrix(pose[:3,:3]).as_quat()]
        plan=dict(profile=demo.CANDIDATE,metrics={'submissions':2,'measurements':2},central_rows=[1],endpoint_rows=[],
            targets_xyzw=np.array([target,target]),M0=pc.inverse_pose(a['carrier']['pose'])@a['body_poses'][n.BODY_NAMES[0]],
            B0_pose=a['carrier']['pose'],direction_world=[1,0,0],delta_yaw_rad=.1)
        with patch.object(planar,'validate_plan_execution_identity',return_value=self.scenario):
            out=planar.response_metrics(a,a,b,plan=plan,row=1)
        self.assertFalse(out['passed'])
        gates={x['gate'] for x in out['failures']}
        for name in ('carrier','agv'):
            for path in ('native','fd'):self.assertIn(name+'_central_'+path+'_world_z_angular_rps',gates)
        self.assertNotIn('agv_fd_angular_rps',gates)

    def test_review_recomputes_flags_attribution_and_statistics(self):
        sink=NumericSourceSink(dict(robots=[dict(model=self.model),dict(model=self.model)],scenario=self.scenario.identity()),scenario=self.scenario)
        sink.previous[1]=self.a;sink.sources[1]=self.b
        sink._consume(dict(event='m2_binding',robot_id=1,binding={'task_id':3}),{})
        checked=validate_slot_source(self.b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
        row=dict(event='m2_slot_source',robot_id=1,clock=self.b['clock'],route_row=None,phase='ARM_POSITIONING',task_id=3,checks=checked)
        sink._consume(row,dict(journal_sequence=9))
        summary=sink.summary()['root_linear_fd_diagnostics'];r=summary['rows'][0]
        self.assertEqual(r['comparisons'],1);self.assertEqual(r['exceeded_count'],1)
        self.assertEqual(r['angular']['comparisons'],1);self.assertEqual(r['angular']['exceeded_count'],1)
        for field in ('root_linear_fd_diagnostic','root_angular_fd_diagnostic'):
            bad=copy.deepcopy(row);bad['checks']['pair'][field]['root']['exceeded']=False
            with self.assertRaises(ValueError):sink._consume(bad,{})
        bad=copy.deepcopy(row);bad['task_id']=2
        with self.assertRaisesRegex(ValueError,'lifecycle binding'):sink._consume(bad,{})
        seal=dict(event='probe_sealed',probe={'root_fd_final_receipt_diagnostics':summary})
        sink._consume(seal,{})
        self.assertTrue(sink.root_fd_statistics_verified)
        for field in ('comparisons','exceeded_count','max_residual_rps'):
            bad=copy.deepcopy(seal);bad['probe']['root_fd_final_receipt_diagnostics']['rows'][0]['angular'][field]+=1
            with self.assertRaisesRegex(ValueError,'statistics'):sink._consume(bad,{})
        # Local successes can exceed final receipts; never assert equality to locals.
        seal['probe']['root_linear_fd_diagnostics']={'rows':[{'comparisons':2}]}
        sink._consume(seal,{})

    def test_runtime_receipt_aggregate_only_after_emission(self):
        from _cr12_multi_robot_runtime import MultiRobotRuntime
        checked=validate_slot_source(self.b,self.a,robot_id=1,phase='ARM_POSITIONING',scenario=self.scenario)
        slot=SimpleNamespace(sample=self.b,session=None,robot=1,source_ref={'clock':self.b['clock']},
            source_evidence={'checks':checked,'task_id':3,'phase':'ARM_POSITIONING'})
        emitted=[]
        runtime=SimpleNamespace(_seq_owner={'owner_token':'cpu-owner'},root_linear_fd_revision=fd.TWIST_REVISION,
            root_fd_receipt_summary=fd.Summary(fd.TWIST_REVISION),event=lambda *a,**kw:emitted.append((a,kw)))
        MultiRobotRuntime._complete_source_receipt(runtime,slot)
        self.assertEqual(emitted[0][0],('m2_slot_source',))
        self.assertEqual(runtime.root_fd_receipt_summary.result()['rows'][0]['angular']['comparisons'],1)

if __name__=='__main__':unittest.main()

"""Independent numeric replay of real formal ports; synthetic plant only."""
from __future__ import annotations
import copy
import unittest
import numpy as np
from test_cr12_multi_robot_native import TeamFixture,namespaced
from test_cr12_arm_positioning_adapter import receipt
from test_cr12_mounted_drive_capture import source_fixture
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_multi_robot_control import make_prediction_guard,validate_slot_source
from _cr12_multi_robot_fixture import PROFILE,station,make_request
from _cr12_multi_robot_scene import validate_team_candidates
from _cr12_task_station_planar_handoff import plain
from _cr12_mobile_base import se2_pose
from _cr12_native_time import NATIVE_DT


def short_prefix(*,return_live=False):
    f=TeamFixture(adapter_factory=ArmPositioningNumpyAdapter,adapter_kwargs={'sample_limit':5680})
    rows=[]
    def record(row):rows.append(plain(copy.deepcopy(row)))
    f.team.record=record
    for r,a in enumerate(f.team.adapters):
        a.record=lambda row,r=r:record(dict(row,robot_id=r))
        a.source_snapshot=namespaced(source_fixture(),r)
        for item in a.source_snapshot['joints']:
            for prop in item['properties'].values():prop['value']=0.
        f.fixtures[r].art.shared_metatype.dof_types=[0]*6
        def context(r=r,a=a):
            clock=dict(pre_count=f.tick,post_count=f.tick,pending=0,completed_time_s=f.tick*NATIVE_DT,phase='OUTSIDE_STEP',play_generation=1)
            return dict(identity={'stage':'SYNTHETIC_NUMERIC','stage_id':1,'generation':1},
                view_identity={'simulation_view_id':hex(id(f.sim)),'rigid_view_id':hex(id(a.raw_carrier))},
                clock=clock,owner={'clock':copy.deepcopy(clock),'owner_token':f.tick,'accepted_sequence':f.tick})
        a.capture_context=context
        plant=f.fixtures[r];plant.fx.q=np.radians((0.,.5,-.5,0.,.5,0.))
        base=se2_pose(*station(2*r));plant.fx.carrier_pose=base.copy();plant.fx.state(base,np.zeros(6));plant.refresh_parameters()
        plant.art.values['get_dof_position_targets']=np.zeros((1,6),np.float32)
        plant.art.values['get_dof_velocity_targets']=np.zeros((1,6),np.float32)
    f.team.initialize()
    def boundary():
        packet=f.team.capture_boundary();record(dict(event='m2_source_boundary',**packet));samples=f.consume()
        for r,(a,s) in enumerate(zip(f.team.adapters,samples)):
            if a.controller is None:a.start_controller(s)
            if a.arm_session is None:a.capture_drive_targets(s)
            else:a.capture_arm_targets(s)
        return samples
    samples=boundary();f.tick=2;samples=boundary()
    record(dict(event='m2_business_origin',clock=[2,2*NATIVE_DT]));f.tick=3;samples=boundary()
    commands=[]
    for r,(a,s) in enumerate(zip(f.team.adapters,samples)):
        guard=make_prediction_guard(a,f.context['robots'][r],lambda row,r=r:record(dict(row,robot_id=r)))
        source={'event':'m2_source_boundary','journal_sequence':next(i+1 for i,x in reversed(list(enumerate(rows))) if x['event']=='m2_source_boundary')}
        a.begin_arm(s,profile=PROFILE,request=make_request(a.model,'SYNTHETIC_NO_ROUTE_CLAIM',r,2*r),context=a.capture_context(),
            source_receipt=receipt(s),baseline_completed=2,predicted_guard=guard,source_ref=source,first_arm_boundary=3)
        commands.append(a.prepare_arm(s,context=a.capture_context(),source_ref=source,predicted_guard=guard))
    q=[c['proposal'].q for c in commands];phases=['ARM_POSITIONING']*2
    checked=validate_team_candidates(f.context,samples,q,phases=phases)
    record(dict(event='m2_common_geometry',clock=list(samples[0]['clock']),q_commands=q,carrier_poses=None,phases=phases,result=checked))
    for a,s,c in zip(f.team.adapters,samples,commands):a.submit_prepared_arm(c,s,context=a.capture_context(),source_ref=c['evidence']['source_ref'])
    previous=samples;f.tick=4;samples=boundary()
    for r,(a,s) in enumerate(zip(f.team.adapters,samples)):
        record(dict(event='m2_slot_source',robot_id=r,clock=list(s['clock']),phase='ARM_POSITIONING',source_receipt=receipt(s),
            checks=validate_slot_source(s,previous[r],robot_id=r,phase='ARM_POSITIONING')))
        a.observe_arm(s,context=a.capture_context(),source_ref={'event':'m2_source_boundary','journal_sequence':len(rows)})
    return (f.context,rows,f,boundary,samples) if return_live else (f.context,rows)


def replay(context,rows):
    sink=NumericSourceSink(context)
    for i,row in enumerate(rows,1):
        if not sink.consume(row,{'journal_sequence':i}):break
    return sink.finish()


class MultiRobotNumericReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.context,cls.rows=short_prefix()
    def test_real_two_slot_proposals_targets_commit_feedback_recomputed(self):
        result=replay(self.context,self.rows)
        self.assertTrue(result['prefix_verified'],result['first_failure']);self.assertFalse(result['complete'])
        self.assertEqual([v['commits'] for v in result['counts']],[1,1])
        self.assertEqual([v['feedback'] for v in result['counts']],[1,1])
        self.assertEqual(result['source_boundaries'],4)
        self.evidence=dict(label='REAL_FORMAL_TEAM_NATIVE_CONTROL_AND_REVIEW_SYNTHETIC_PLANT_NO_ROUTE_CLAIM',review=result)
    def test_tampered_proposal_target_source_contact_and_clock_rejected(self):
        cases=('proposal','readback','source','contact','clock')
        for case in cases:
            with self.subTest(case=case):
                rows=copy.deepcopy(self.rows)
                if case=='proposal':next(x for x in rows if x['event']=='arm_positioning_proposal')['evidence']['q_cmd'][0]+=.001
                elif case=='readback':next(x for x in rows if x['event']=='arm_positioning_readback')['packet']['values'][0][0]+=.001
                elif case=='source':next(x for x in rows if x['event']=='m2_source_boundary')['samples'][0]['body_com_velocity_w'][0][0]=.01
                elif case=='contact':next(x for x in rows if x['event']=='m2_source_boundary')['contacts'][0]['bodies']['agv']['force_matrix'][0][0][0]=.101
                else:next(x for x in rows if x['event']=='arm_positioning_feedback')['evidence']['clock'][0]+=1
                result=replay(self.context,rows);self.assertFalse(result['prefix_verified']);self.assertIsNotNone(result['first_failure'])

    def test_stream_finish_exposes_prefix_without_claiming_completion(self):
        sink=NumericSourceSink(self.context)
        for i,row in enumerate(self.rows,1):self.assertTrue(sink.consume(row,{'journal_sequence':i}))
        sink.finish();result=sink.summary()
        self.assertTrue(result['verified']);self.assertTrue(result['prefix_verified']);self.assertFalse(result['complete'])
        self.assertEqual(result['route_history'],[[],[]])

    def test_current_authored_target_source_and_native_return_fields(self):
        context,rows,f,_,_=short_prefix(return_live=True)
        snapshots=[a.source_snapshot for a in f.team.adapters]
        for corrupt in (False,True):
            with self.subTest(corrupt=corrupt):
                preplay=copy.deepcopy(snapshots)
                if corrupt:preplay[0]['joints'][0]['properties']['position_target']['value']=1.
                sink=NumericSourceSink(context,preplay=preplay)
                for i,row in enumerate(rows,1):sink.consume(row,{'journal_sequence':i})
                result=sink.finish();self.assertEqual(result['verified'],not corrupt)
                if not corrupt:self.assertEqual(result['authored_target_comparisons'],[3,3])
        altered=copy.deepcopy(rows)
        target_return=next(x for x in altered if x['event']=='arm_positioning_target_return')
        target_return.update(returned=True,returned_type='builtins.bool')
        # A different arm return alone cannot replace the actual native return.
        self.assertFalse(replay(context,altered)['verified'])
        native_return=next(x for x in altered if x['event']=='mounted_native_return'
            and x['scope']=='articulation' and x['api']=='set_dof_position_targets')
        native_return['returned']=True
        self.assertTrue(replay(context,altered)['verified'])

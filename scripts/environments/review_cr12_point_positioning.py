"""Independent candidate reducer over the existing native numeric journal consumer."""
from types import SimpleNamespace

import numpy as np

import _cr12_pose_control as pc
from _cr12_demo_reference import POINT_TO_POINT, feedback_reference, make_monitor, observe_positioning


class PointReview:
    def __init__(self,f):
        self.f=f
        self.mon=None
        self.summary=dict(first_divergence=None,progress_comparisons=[],peak={},last=None,entry=None)

    def bind(self,row,motion,sample,model,scenario,limits,source_seq):
        assert self.mon is None and self.f['positioning_contract']==row['positioning_contract']==POINT_TO_POINT
        assert row['source_ref']['journal_sequence']==source_seq and list(sample['clock'])==row['clock']
        np.testing.assert_array_equal(row['dq'],sample['dq'])
        np.testing.assert_array_equal(row['carrier'],sample['carrier']['pose'])
        np.testing.assert_array_equal(row['limits'],limits)
        self.active=self.f['initial']['robot_id']
        seg=motion.bind(sample,model,scenario,self.active,self.f['initial']['task_id'],limits)
        assert seg==row['segment']
        self.start=sample['clock']
        self.seg=motion.segment
        self.mon=make_monitor(self.seg,SimpleNamespace(profile=pc.FORMAL_PROFILE),positioning_contract=POINT_TO_POINT)
        init=self.f['initial']
        self.summary['entry']=dict(clock=self.start,q=sample['q'],dq=sample['dq'],segment=seg,
            max_dq_delta_rad_s=max(abs(sample['dq']-init['dq'])),max_q_delta_rad=max(abs(sample['q']-init['q'])),
            base_delta=pc.pose_error(sample['body_poses']['agv'],init['source_agv']),
            carrier_delta=pc.pose_error(sample['carrier']['pose'],init['carrier']),
            root_delta=pc.pose_error(sample['root_pose'],init['root']),endpoint_q_delta=max(abs(self.seg.q1-init['joint_endpoint'])))
    def observe(self,row,sample,model,paired):
        k=row['consumed']
        assert (self.active,row['prior_step']) in paired and row['prior_step']==sample['clock'][0]-1
        assert k==sample['clock'][0]-self.start[0] and row['clock']==list(sample['clock'])
        actual=pc.scanner_from_ee(sample['body_poses']['link_6'])
        ref=feedback_reference('ARM_POSITIONING',self.seg,k,True)
        fk=pc.scanner_from_ee(model.forward(sample['q'],sample['body_poses']['agv'])['link_6'])
        before=self.mon.progress_start,self.mon.progress_rho
        try:
            m=observe_positioning(self.mon,k,sample,self.start,actual,ref,self.seg.goal)
        except pc.PoseCheckError:
            m=self.mon.last_sample
            assert m['status']=='FAIL'
        assert m==row['monitor']
        cur=dict(k=k,source=sample['clock'][0],**m)
        diag=m.get('tracking_diagnostics',{})
        if 'DIVERGENCE' in diag and self.summary['first_divergence'] is None:
            self.summary['first_divergence']=cur
        if self.mon.progress_start!=before[0]:
            self.summary['progress_comparisons'].append(dict(k=k,source=sample['clock'][0],previous=before[1],
                  rho=self.mon.progress_rho,trigger='NO_PROGRESS' in diag))
        for name,val in dict(reference_position_m=m['reference_position_error_m'],reference_angle_rad=m['reference_orientation_error_rad'],
                             native_fk_position_m=pc.pose_error(actual,fk)[0],native_fk_angle_rad=pc.pose_error(actual,fk)[1]).items():
            if val>=self.summary['peak'].get(name,{}).get('value',0):
                self.summary['peak'][name]=dict(k=k,value=val)
        self.summary.update(last=cur,stable_start_s=self.mon.stable_start,reached=self.mon.reached)

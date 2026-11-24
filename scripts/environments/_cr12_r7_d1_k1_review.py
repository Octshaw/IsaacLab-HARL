"""Additional R7 observations in the existing independent, single-pass R4 review."""
import math
import numpy as np
from _cr12_r4_d1_review import D1Evidence
from _cr12_r7_d1_k1 import K0, K1, KD
from _cr12_r4_d1_representative import BASE


class D1K1Evidence(D1Evidence):
    def __init__(self, folder):
        super().__init__(folder)
        self.overlay = None
        self.initial = {}
        self.points = {4029:{},4849:{}}

    def consume(self, row, ref):
        super().consume(row, ref)
        event = row['event']
        robot = row.get('robot_id')
        seq = ref['journal_sequence']
        if event=='r7_preplay_stiffness':
            self.overlay = dict(seq=seq, **row['evidence'])
        elif event=='mounted_parameter_admission':
            self.initial[robot]=dict(seq=seq,clock=row['clock'],**row['evidence'])
        elif robot==1:
            if event=='mounted_native_getter' and row.get('api') in ('get_dof_position_targets','get_dof_velocity_targets'):
                point=self.points.get(row['before_clock'][0])
                if point is not None:
                    point.setdefault(row['api'],dict(seq=seq,values=row['packet']['values']))
            elif event=='mounted_native_sample':
                point=self.points.get(row['sample']['clock'][0])
                if point is not None:
                    point['sample']=row['sample']
            elif event in ('arm_positioning_feedback','arm_positioning_proposal'):
                e=row['evidence']
                point=self.points.get(e['clock'][0])
                if point is not None:
                    point['feedback' if event.endswith('feedback') else 'candidate']=dict(seq=seq,**e)

    def finish(self):
        super().finish()
        overlay=self.overlay or {}
        props=overlay.get('property_paths',[])
        paths_ok=set(self.children)=={0,1,2} and all(
            self.children[i]['dof_paths'][self.children[i]['joint_names'].index('joint_4')]
            +'.drive:angular:physics:stiffness'==path for i,path in enumerate(props))
        usd_ok=(len(props)==3 and paths_ok and overlay['strongest_layers'][1]==overlay['session']
                and np.allclose(overlay['before_Nm_per_degree'],math.radians(200),rtol=1e-6)
                and np.allclose(overlay['after_Nm_per_degree'],np.radians([200,300,200]),rtol=1e-6))
        native_ok=set(self.initial)=={0,1,2} and usd_ok
        for robot,admission in self.initial.items():
            joint=admission['joints']
            native_ok &= (admission['seq']>overlay.get('seq',float('inf')) and
                          joint['get_dof_stiffnesses']==(K1 if robot==1 else K0)
                          and joint['get_dof_dampings']==KD and joint['get_dof_max_forces']==BASE
                          and np.allclose(joint['get_dof_max_velocities'],[.2]*6))
        if self.first_intent and not native_ok:
            self.errors.append('A2 without matched R7 team parameter evidence')
        self.result['r7']=dict(preplay=self.overlay,initial=self.initial,usd_verified=bool(usd_ok),
                               team_parameters_verified=bool(native_ok),boundaries=self.points)

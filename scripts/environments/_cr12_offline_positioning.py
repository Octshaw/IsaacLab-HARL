"""Check discrete native-position targets against a composed scene snapshot, on CPU."""
from types import SimpleNamespace

import numpy as np

import _cr12_pose_control as pc
import _cr12_workpiece_pairs as workpiece
from _cr12_authored_collision_refinement import restore_context
from _cr12_mobile_base import se2_pose
from _cr12_mounted_transfer_scene import OFFSET, validate_current_geometry
from _cr12_multi_robot_scene import cross_geometry
from _cr12_reselected_control import ActualStartReference
from _cr12_standard_joint_servo import reference
from _cr12_transport_envelope import DEFAULT_URDF, load_cr12_geometry


class PositioningStudy:
    def __init__(self, scene, evidence):
        self.scene=scene
        self.model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
        self.contexts=[]
        self.parked=[]
        self.work=evidence['workpiece']
        if self.work['placement']!=scene._document['workpiece']:
            raise ValueError('Snapshot and preparation workpiece differ')
        for r,row in enumerate(evidence['robots']):
            g=row['evidence']['geometry']
            info=dict(colliders=g['colliders'],body_paths=g['body_paths'],
                      collision_refinement_config=g['collision_refinement']['config'])
            ctx=dict(info=info,geometry=dict(g,**{workpiece.KEY:self.work}),envelope_geometry=load_cr12_geometry(),
                     configuration=SimpleNamespace(CONTACT_OFFSET=OFFSET))
            restore_context(ctx)
            if ctx['_collision_refiner'].error:
                raise ValueError(ctx['_collision_refiner'].error)
            self.contexts.append(ctx)
            self.parked.append(self.sample(np.zeros(6),se2_pose(*scene.initial_station(r))))

    def sample(self,q,base):
        return dict(q=q,dq=np.zeros(6),body_poses=self.model.forward(q,base),root_pose=base,carrier=dict(pose=base))

    def mounted(self,r,sample,phase):
        ctx=self.contexts[r]
        checked=validate_current_geometry(ctx,sample,execution_phase=phase,profile=self.scene.profile)
        if checked['problems']:
            return checked['problems']
        from _cr12_runtime_support import DriveCheckError
        for j,peer in enumerate(self.parked):
            if r!=j:
                try:
                    cross_geometry(dict(robots=(ctx,self.contexts[j])),(sample,peer))
                except DriveCheckError as exc:
                    return [str(exc)]
        return []

    def segment(self,r,base,q0,goal,seed):
        return ActualStartReference(self.sample(q0,base),goal,self.model,pc.JOINT_LIMITS,seed,
                                    scenario=self.scene,robot=r)

    def path(self,r,segment,*,all_failures=False,full_mounted=False):
        """The standard servo repeats q1 through bridge, acquisition and endpoint hold."""
        from time import perf_counter
        started=perf_counter()
        rows=[]
        fine=0
        checked=0
        for k in range(segment.arc_steps+1):
            q=reference(segment,k)[0].astype(np.float32).astype(float)
            s=self.sample(q,segment.base)
            checks=workpiece.check(self.contexts[r],s['body_poses']['link_6'])
            fine+=sum(row['status']!='SCREEN_SEPARATED' for row in checks.values())
            problems={key:row for key,row in checks.items() if not row['separated']}
            if full_mounted:
                other=self.mounted(r,s,'ARM_POSITIONING')
                if other:
                    problems['mounted']=other
            checked+=1
            if problems:
                rows.append(dict(index=k,problems=problems))
                if not all_failures:
                    break
        return dict(arc_steps=segment.arc_steps,checked=checked,refined_shapes=fine,
                    failed=rows,seconds=perf_counter()-started)

    def check_plan(self,r,goal,plan,*,full_mounted=False):
        base=se2_pose(*plan['station_xyzyaw'])
        dep=np.asarray(plan['departure'])
        seed=np.asarray(plan['endpoint_seed'])
        hold=self.mounted(r,self.sample(dep,base),'TRANSPORT_JOINT_HOLD')
        paths={}
        for label,start in [('zero',np.zeros(6)),('departure',dep)]:
            seg=self.segment(r,base,start,goal,seed)
            paths[label]=self.path(r,seg,full_mounted=full_mounted)
        return dict(hold_problems=hold,paths=paths,
                    passed=not hold and all(not row['failed'] for row in paths.values()))


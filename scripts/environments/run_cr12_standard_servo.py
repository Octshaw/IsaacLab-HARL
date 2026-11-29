"""Opt-in S2-B-R3 fixture, reusing the mounted camera runtime and its one clock."""
import argparse
import copy
import json
import time
from pathlib import Path

import numpy as np

import run_cr12_isolated_camera as camera
from _cr12_asset_math import JOINT_NAMES
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_acceleration_diagnostic_contract import ACCELERATION_GATES
from _cr12_identifiable_translation_contract import pair_metrics, source_pose_metrics
from _cr12_kinematic_carrier import CarrierMotionWriter
from _cr12_multi_robot_runtime import MultiRobotRuntime, pc, plain, scene
from _cr12_reselected_control import ActualStartReference
from _cr12_standard_joint_servo import JointServo, reference, settings
from _cr12_surface_contract import S2A_ASSIGNED, SurfaceContract
from _cr12_transport_envelope import DEFAULT_URDF
from audit_cr12_physical_candidate import gravity
from run_cr12_j4_stiffness_probe import root_vector


class ServoFixture(SurfaceContract):
    def __init__(self, robot, wall, horizon=900):
        super().__init__(horizon, owned_wall=wall, task_wall=wall-120, input_path=S2A_ASSIGNED)
        self.servo_robot = robot

    def apply_c1(self,stage,team,runtime):
        from pxr import Usd, UsdPhysics
        base = super().apply_c1(stage,team,runtime)
        cfg = settings()
        ctx = team['robots'][self.servo_robot]
        with Usd.EditContext(stage,stage.GetSessionLayer()):
            for name,cap in zip(JOINT_NAMES,cfg['effort_limit']):
                prim = stage.GetPrimAtPath(ctx['info']['joint_paths'][name])
                drive = UsdPhysics.DriveAPI(prim,'angular')
                if drive.GetTypeAttr().Get() != cfg['drive_type']:
                    raise ValueError('Expected angular force drive')
                drive.CreateStiffnessAttr().Set(0.)
                drive.CreateDampingAttr().Set(0.)
                drive.CreateMaxForceAttr().Set(cap)
        ctx['selected_pd'] = dict(ctx['selected_pd'],name=cfg['identity'],stiffness=[0.]*6,
                                  damping=[0.]*6, effort_limits=cfg['effort_limit'])
        ctx['configuration'] = copy.copy(ctx['configuration'])
        ctx['configuration'].EFFORT_LIMITS = cfg['effort_limit']
        return dict(initial_c1=base,isolated_servo=cfg,robot=self.servo_robot)


class ServoRuntime(camera.CameraRuntime):
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self.start_k = self.initial['start_k']
        self.steps = self.initial.get('window_steps')
        self.bodies = load_accepted_inputs(DEFAULT_URDF)['bodies']
        self.trace = None
        self.owner = (self.run_instance_id,self.scan_robot,self.scan_task)
        self.predicted = None

    def record(self,row):
        if self.trace is None:
            self.trace = (self.folder/'servo.jsonl').open('x',encoding='utf8',buffering=1)
        self.trace.write(json.dumps(plain(row),allow_nan=False,separators=(',',':'))+'\n')

    def persist(self):
        super().persist()
        if self.trace is not None:
            self.trace.flush()

    def _initialize_team(self,demo):
        MultiRobotRuntime._initialize_team(self,demo)
        a = self.slots[self.scan_robot].adapter
        view = a.articulation
        self.servo = JointServo(view,settings(),self.owner)
        ids = self.servo.ids
        idx = np.array([0],np.uint32)
        view.set_root_transforms(root_vector(self.initial['root'])[None,:],idx)
        view.set_root_velocities(np.asarray(self.initial['root_com_velocity'],np.float32)[None,:],idx)
        for field,setter in [('q',view.set_dof_positions),('dq',view.set_dof_velocities)]:
            values=np.empty((1,6),np.float32)
            values[0,ids]=self.initial[field]
            setter(values,idx)
        self.record(dict(kind='setup',parameters=a.parameter_admission,identity=a._current_identity(),
                         cfg=settings(),owner=self.owner))

    def _source_checks(self,s,contacts):
        if s.robot != self.scan_robot:
            return super()._source_checks(s,contacts)
        a=s.adapter
        sample=s.sample
        if s.writer is None:
            s.writer=CarrierMotionWriter(a.provider,clock_contract=None)
            a.start_controller(sample)  # existing check_actual and hard limits only
            s.last_target=np.asarray(self.initial['carrier'])
        else:
            if a.provider.read() is not sample:
                raise ValueError('Mounted sample cache identity changed')
        s.writer._check_spatial(sample)
        a._validate_sample(sample)
        a.controller.check_actual(sample['q'],sample['dq'])
        for pose in (sample['root_pose'],sample['carrier']['pose']):
            pe,ae=pc.pose_error(pose,self.initial['carrier'])
            if pe>.0005 or ae>.001:
                raise ValueError(f'Station tracking failed: {pe}, {ae}')
        # Use the original R8 mounted arm-positioning disposition. The two
        # carrier planning acceleration budgets remain measured diagnostics.
        checks=source_pose_metrics(sample)
        failures=list(checks['failures'])
        if s.previous is not None:
            pair=pair_metrics(s.previous,sample,root_linear_fd_revision=self.root_linear_fd_revision)
            for failure in pair['failures']:
                if failure['gate'] in ACCELERATION_GATES and np.isfinite(failure['value']):
                    self.record(dict(kind='carrier_model_acceleration',step=sample['clock'][0],observation=failure))
                else:
                    failures.append(failure)
        if failures:
            raise ValueError(str(failures))
        s.source_evidence=dict(clock=list(sample['clock']),source_ref=s.source_ref,phase='EXPLICIT_SERVO',checks=checks)
        peak=max(b['max_forbidden_pair_force_n'] for b in contacts['bodies'].values())
        self.record(dict(kind='feedback',step=sample['clock'][0],time=sample['clock'][1],q=sample['q'],dq=sample['dq'],
                         root=sample['root_pose'],carrier=sample['carrier']['pose'],scanner=pc.scanner_from_ee(sample['body_poses']['link_6']),
                         forbidden_N=peak,prior_commit=self.servo.last,predicted=self.predicted,source_ref=s.source_ref))

    def geometry(self,samples,commands,carriers,kind):
        phases=['PASSIVE']*len(self.slots)
        phases[self.scan_robot]='ARM_POSITIONING'
        t=time.perf_counter()
        result=scene.validate_team_candidates(self.context,samples,q_commands=commands,carrier_poses=carriers,phases=phases)
        if result['status']!='PASS':
            raise ValueError(str(result))
        self.common_candidates+=1
        self.record(dict(kind=kind,step=self.native_clock()[0],duration=time.perf_counter()-t,
                         configurations_checked=result['configurations_checked'],status=result['status']))

    def _common_geometry(self,commands=None,carriers=None):
        samples=[s.sample for s in self.slots]
        if self.slots[0].previous is not None:
            self.geometry([s.previous for s in self.slots],[s['q'] for s in samples],
                          [s['carrier']['pose'] for s in samples],'measured_interval_geometry')
        else:
            self.geometry(samples,None,None,'initial_geometry')

    def make_segment(self,s,ctl):
        model=self.context['robots'][s.robot]['model']
        sample=s.sample
        if self.start_k:
            original=self.initial['original_reference']
            base=np.asarray(original['actual_base'])
            sample=dict(q=original['q_start'],body_poses=model.forward(original['q_start'],base))
        segment=ActualStartReference(sample,self.goal,model,ctl.limits,self.initial['seed'])
        if self.start_k:
            np.testing.assert_allclose(segment.q1,original['q_endpoint_ik'],atol=2e-6,rtol=0)
            if segment.arc_steps!=original['arc_steps']:
                raise ValueError('Original full trajectory phase changed')
        self.record(dict(kind='reference',value=segment.record(),start_k=self.start_k))
        return segment

    def reference_pose(self,n):
        seg=self.view_slot.session.segment
        return seg.fk(seg.joint(n+self.start_k))

    def bind(self,s,stamp):
        super().bind(s,stamp)
        if self.initial.get('resume_to_scan'):
            seg=self.view_slot.session.segment
            # The monitor counts elapsed samples since this controlled restart.
            self.monitor=pc.PoseMonitor(camera.Timing(s.adapter.controller.profile,
                seg.reference_steps-self.start_k,seg.total_steps-self.start_k))

    def after_outer_update(self,outer):
        super().after_outer_update(outer)
        if not self.initial.get('observe_motion_mount') or self.view_slot is None:
            return
        stamp=self._idle_stamp()
        if stamp is None or self.view_slot.camera_on:
            return
        slot=self.slots[self.scan_robot]
        elapsed=slot.sample['clock'][0]-self.start_clock[0]
        if elapsed%120==0:
            from _cr12_camera_mount import actual_camera_pose
            owner=self.camera_team.owners[self.scan_robot]
            pose=actual_camera_pose(owner.camera,slot.sample['body_poses']['link_6'],self.camera_config,
                clock=slot.sample['clock'],phase='MOVING_OFF',require_match=False,
                publication_mode='engine_published',expected_camera_prim_path=owner.camera_prim_path)
            self.record(dict(kind='motion_mount',source_ref=slot.source_ref,elapsed=elapsed,
                             link6=slot.sample['body_poses']['link_6'],pose=pose))

    def submit_correction(self,s,n):
        self._guard()
        sample=s.sample
        step=sample['clock'][0]
        if step != self.start_clock[0]+n-1:
            raise ValueError('Servo phase differs from current Physics')
        if self.steps and n>self.steps:
            self.record(dict(kind='window_complete',step=step))
            self.seal()
            return
        segment=self.view_slot.session.segment
        qref,vref=reference(segment,self.start_k+n)
        q,dq=np.asarray(sample['q']),np.asarray(sample['dq'])
        base=sample['body_poses']['agv']
        model=self.context['robots'][s.robot]['model']
        hold=gravity(model,q,base,self.bodies)['hold']
        if self.servo.offset is None:
            self.record(dict(kind='gravity_admission',actual=self.servo.view.get_gravity_compensation_forces().copy(),
                             model=hold,q=q,base=base))
        cmd=self.servo.prepare(self.owner,step,q,dq,qref,vref,hold)
        # The measured velocity predicts a single bounded step; the nominal
        # path and next measured segment are checked as separate geometries.
        projected=q+pc.DT*np.clip(dq,-.2,.2)
        for endpoint,kind in ((projected,'predicted_geometry'),(qref,'nominal_geometry')):
            commands=[None]*len(self.slots)
            commands[s.robot]=endpoint
            self.geometry([slot.sample for slot in self.slots],commands,None,kind)
        self.record(dict(kind='proposal',k=self.start_k+n,model_hold=hold,**cmd))
        self.servo.commit(self.owner,cmd,self.native_clock,self.record)
        self.predicted=projected


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--child',type=Path,required=True)
    folder=p.parse_args().child
    frozen=json.loads((folder/'preflight.json').read_bytes())
    camera.child(folder,selected_contract=ServoFixture(frozen['initial']['robot_id'],frozen['limits']['owned_tree_s'],frozen['scenario']['horizon']),
                 isolated_runtime=ServoRuntime)

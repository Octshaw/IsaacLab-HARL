"""Effort commands under the formal runtime's existing team clock, owner and task admission."""
import copy
import numpy as np

import _cr12_pose_control as pc
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_standard_joint_servo import JointServo,settings
from _cr12_transport_envelope import DEFAULT_URDF
from audit_cr12_physical_candidate import gravity
from _cr12_native_position_servo import IDENTITY as NATIVE_POSITION, NativePositionServo

NATIVE_FORCE = 'cr12_native_force_arm_gravity_disabled_v1'
NATIVE_MODES = {NATIVE_POSITION: ('acceleration', 2), NATIVE_FORCE: ('force', 1)}


def author_drives(stage,team,runtime,*,speed=None,servo_config=None):
    from pxr import Usd,UsdPhysics
    cfg=settings() if servo_config is None else dict(servo_config)
    if speed is not None:
        cfg['max_velocity_rad_s']=speed['native_joint_rad_s']
    if runtime._armed or runtime.sim_view is not None or team['stage_object_id']!=hex(id(stage)):
        raise ValueError('Servo drive configuration requires the stopped current Stage')
    pure=cfg['identity'] in NATIVE_MODES
    if pure and cfg['drive_type']!=NATIVE_MODES[cfg['identity']][0]:
        raise ValueError('Native candidate identity and angular drive type differ')
    kp=cfg['kp'] if pure else [0.]*6
    kd=cfg['kd'] if pure else [0.]*6
    with Usd.EditContext(stage,stage.GetSessionLayer()):
        for ctx in team['robots']:
            for name,cap,k,d in zip(cfg['joint_names'],cfg['effort_limit'],kp,kd):
                prim=stage.GetPrimAtPath(ctx['info']['joint_paths'][name])
                drive=UsdPhysics.DriveAPI(prim,'angular')
                if pure:
                    drive.CreateTypeAttr().Set(cfg['drive_type'])
                if drive.GetTypeAttr().Get()!=cfg['drive_type']:
                    raise ValueError('Unexpected angular drive type at '+str(prim.GetPath()))
                if getattr(getattr(runtime,'profile',None),'formal_force',False):
                    # USD joint state and USD angular target both use degrees.
                    state=prim.GetAttribute('state:angular:physics:position')
                    initial_position=state.Get() if state else None
                    if initial_position is None:
                        initial_position=0.0  # Untouched revolute joint at its authored rest transform.
                    drive.CreateTargetPositionAttr().Set(float(initial_position))
                    drive.CreateTargetVelocityAttr().Set(0.)
                drive.CreateStiffnessAttr().Set(float(np.radians(k)))
                drive.CreateDampingAttr().Set(float(np.radians(d)))
                drive.CreateMaxForceAttr().Set(cap)
                if speed is not None:
                    attr=prim.GetAttribute('physxJoint:maxJointVelocity')
                    if not attr.Set(float(np.degrees(cfg['max_velocity_rad_s']))):
                        raise ValueError('Could not author angular velocity limit at '+str(prim.GetPath()))
            ctx['selected_pd']=dict(ctx['selected_pd'],name=cfg['identity'],stiffness=kp,damping=kd,
                                    effort_limits=cfg['effort_limit'])
            ctx['configuration']=copy.copy(ctx['configuration'])
            ctx['configuration'].EFFORT_LIMITS=cfg['effort_limit']
            if speed is not None:
                ctx['selected_pd']['velocity_limit']=cfg['max_velocity_rad_s']
                ctx['configuration'].VELOCITY_LIMIT=cfg['max_velocity_rad_s']
                ctx['configuration'].ACTUAL_JOINT_SPEED_LIMIT=speed['actual_joint_guard_rad_s']
    return dict(configuration=cfg,robots=list(runtime.robot_ids),session_layer=stage.GetSessionLayer().identifier)


class FormalServoTeam:
    def __init__(self,runtime,cfg=None):
        self.runtime=runtime
        self.cfg=settings() if cfg is None else cfg
        self.pure=self.cfg['identity'] in NATIVE_MODES
        self.bodies=None if self.pure else load_accepted_inputs(DEFAULT_URDF)['bodies']
        self.drives={}
        self.holds={}
        self.last={}
        self.prepared={}
        for slot in runtime.slots:
            owner=self.owner(slot)
            driver=NativePositionServo if self.pure else JointServo
            self.drives[slot.robot]=driver(slot.adapter.articulation,self.cfg,owner)
            self.read_parameters(slot,'initialization')

    def owner(self,slot):
        if slot.phase=='RETRACTING':
            return (self.runtime.run_instance_id,slot.robot,'departure:'+slot.delivery.binding.capture_id)
        return (self.runtime.run_instance_id,slot.robot,None if slot.binding is None else slot.binding.capture_id)

    def read_parameters(self,slot,phase):
        view=slot.adapter.articulation
        ids=self.drives[slot.robot].ids
        values={}
        if self.pure:
            if phase=='initialization' and self.cfg['identity']==NATIVE_FORCE:
                zeros=np.zeros((1,6),dtype=np.float32)
                if view.set_dof_actuation_forces(zeros,np.array([0],dtype=np.uint32)) is False:
                    raise ValueError('Could not clear the initial external effort buffer')
                values['initial_external_effort_clear']=True
            for key in ('get_drive_types','get_dof_limits','get_dof_position_targets','get_dof_velocity_targets','get_dof_actuation_forces'):
                values[key]=getattr(view,key)()[0,ids].copy().tolist()
            np.testing.assert_array_equal(values['get_drive_types'],[NATIVE_MODES[self.cfg['identity']][1]]*6)
            np.testing.assert_array_equal(values['get_dof_actuation_forces'],[0.]*6)
            if phase=='initialization' and not getattr(self.runtime.profile,'formal_force',False):
                init=self.runtime.initial
                pose=init if slot.robot==init['robot_id'] else init['parked_peers'][slot.robot]
                for key,target in [('get_dof_position_targets','q_target'),('get_dof_velocity_targets','v_target')]:
                    np.testing.assert_allclose(values[key],pose[target],rtol=0,atol=3e-7)
        for key,expected in [('get_dof_stiffnesses',self.cfg['kp'] if self.pure else [0.]*6),
                ('get_dof_dampings',self.cfg['kd'] if self.pure else [0.]*6),
                ('get_dof_max_forces',self.cfg['effort_limit']),('get_dof_max_velocities',[self.cfg['max_velocity_rad_s']]*6)]:
            values[key]=getattr(view,key)()[0,ids].tolist()
            np.testing.assert_allclose(values[key],expected,rtol=1e-6,atol=0.)
        software={}
        if not self.pure and getattr(self.runtime.profile,'record_software_gains',False):
            actuator=self.drives[slot.robot].actuator
            software['software_servo']=dict(identity=self.cfg['identity'],actuator=type(actuator).__name__,
                joint_names=self.cfg['joint_names'],kp=self.cfg['kp'],kd=self.cfg['kd'],
                stiffness_tensor=actuator.stiffness.detach().cpu().reshape(-1).tolist(),
                damping_tensor=actuator.damping.detach().cpu().reshape(-1).tolist())
        self.runtime.event('r4_servo_parameters',robot_id=slot.robot,phase=phase,clock=self.runtime.native_clock(),
            view=hex(id(view)),ids=ids,names=list(view.shared_metatype.dof_names),values=values,**software)

    def feedback(self,slot):
        r=slot.robot
        if r not in self.last:
            return None
        last=self.last[r]
        step=slot.sample['clock'][0]
        if last['step']+1!=step:
            raise ValueError('Effort feedback skipped its physical interval')
        if self.pure:
            view=self.drives[r].view
            ids=self.drives[r].ids
            feedback=[]
            for item in last['target_calls']:
                current=getattr(view,'get_dof_'+item['suffix'])()[0,ids].copy()
                np.testing.assert_array_equal(current,item['getter'])
                feedback.append(dict(suffix=item['suffix'],getter=current))
            external=view.get_dof_actuation_forces()[0,ids].copy()
            np.testing.assert_array_equal(external,[0.]*6)
            self.runtime.event('native_position_feedback',robot_id=r,source_ref=slot.source_ref,
                prior_step=last['step'],command_id=last['command_id'],owner=last['owner'],
                target_calls=feedback,external=external)
            return last
        getter=self.drives[r].view.get_dof_actuation_forces()[0].copy()
        np.testing.assert_array_equal(getter,last['getter'])
        self.runtime.event('r4_servo_feedback',robot_id=r,source_ref=slot.source_ref,prior_step=last['step'],
                           owner=last['owner'],getter=getter)
        return last

    def prepare(self,slot,*,reference=None):
        rt=self.runtime
        rt._guard()
        r,sample=slot.robot,slot.sample
        drive=self.drives[r]
        owner=self.owner(slot)
        if owner!=drive.owner:
            previous=drive.owner
            drive.handoff(previous,owner)
            rt.event('r4_servo_handoff',robot_id=r,previous=previous,owner=owner,source_ref=slot.source_ref)
            phase='retraction' if slot.phase=='RETRACTING' else 'claim' if slot.binding is not None else 'idle'
            self.read_parameters(slot,phase)
        session=slot.session
        if reference is not None:
            if session is not None:
                raise ValueError('Controlled reference conflicts with an active task')
            qr,vr=reference
            k=None
        elif session is None:
            if r not in self.holds:
                self.holds[r]=np.array(sample['q'],copy=True)
            qr,vr=self.holds[r],np.zeros(6)
            k=None
        else:
            qr,vr=session.prepare(sample,context=rt._capture_context(r),source_ref=slot.source_ref)
            k=session.commits+1-session.segment_start_command_id
        model=rt.context['robots'][r]['model']
        hold=gravity(model,sample['q'],sample['body_poses']['agv'],self.bodies)['hold'] if not self.pure and drive.offset is None else None
        cmd=drive.prepare(owner,sample['clock'][0],sample['q'],sample['dq'],qr,vr,hold)
        unrestricted={}
        if (session is not None and session.phase=='ARM_POSITIONING' and session.segment_kind=='ARM'
                and getattr(rt.scenario,'fixed_entry_reference_pair',None)==(r,session.task_id)):
            qr0,vr0=session.nominal_arm_reference
            unrestricted=dict(nominal_q_ref=qr0,nominal_dq_ref=vr0)
        self.prepared[r]=(slot.source_ref,cmd)
        rt.event('native_position_proposal' if self.pure else 'r4_servo_proposal',robot_id=r,source_ref=slot.source_ref,local_step=k,slot_phase=slot.phase,
            phase=None if session is None else session.phase,segment=None if session is None else session.segment_kind,
            session_command_id=None if session is None else session.commits+1,**unrestricted,**cmd)
        return cmd

    def commit(self,slot,cmd):
        rt=self.runtime
        rt._guard()
        r=slot.robot
        owner=self.owner(slot)
        source,prepared=self.prepared.pop(r)
        if source!=slot.source_ref or prepared is not cmd:
            raise ValueError('Prepared effort does not belong to this source boundary')
        def record(receipt):
            if receipt['kind']=='commit':
                self.last[r]=dict(receipt,q_ref=cmd['q_ref'].tolist())
            if self.pure and receipt['kind']=='failed_write':
                slot.last_transaction=dict(receipt,source_ref=slot.source_ref)
            rt.event(('native_position_' if self.pure else 'r4_servo_')+receipt['kind'],robot_id=r,source_ref=slot.source_ref,**receipt)
        self.drives[r].commit(owner,cmd,rt.native_clock,record)
        s=slot.session
        if s is not None:
            s.proposals+=1
            s.commits+=1
            s.last_committed=dict(command_id=s.commits,clock=list(slot.sample['clock']),q_ref=cmd['q_ref'].tolist())
            if self.pure:
                s.last_committed.update(mode='native_position_velocity',dq_ref=cmd['dq_ref'].tolist(),
                                        native_command_id=cmd['command_id'],owner=owner)
            else:
                s.last_committed.update(mode='effort',getter=self.last[r]['getter'].tolist())
            s.pending=dict(s.last_committed)
            s._last_actual=slot.sample
            if s.phase=='IDLE_MAINTENANCE':
                s.maintenance_commits+=1
            slot.last_transaction=dict(s.last_committed)


def projected_joint(sample,limit=.2):
    return np.asarray(sample['q'])+pc.DT*np.clip(sample['dq'],-limit,limit)

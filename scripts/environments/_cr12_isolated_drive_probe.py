"""Explicit single-mounted-articulation diagnostic, never an MRTA task profile.

Reuse the admitted serial owner, native provider, command checks and v2 close.
The only new control input is the user-specified finite diagnostic sequence.
"""
from __future__ import annotations
import copy
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import _cr12_mounted_transfer_contract as old
import _cr12_pose_control as pc
from _cr12_mounted_numpy_adapter import MountedNumpyAdapter
from _cr12_mounted_transfer_runtime import MountedTransferRuntime, plain
from _cr12_carrier_reference_runtime import ReferenceRuntime, ReferenceFailure, array_snapshot
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
from _cr12_tracking_diagnostic import TrackingDiagnostic
from _cr12_kinematic_carrier import CarrierMotionWriter

ROOT=old.ROOT
OUTPUT=None  # supplied by explicit entry/supervisor, never a dated production dependency
CANDIDATE='cr12_isolated_dual_target_drive_probe_v1'
BASELINE='baseline_v1'
ZERO_GRAVITY='zero_gravity_v1'
ZERO_CANDIDATE='cr12_isolated_drive_zero_gravity_v1'
CASE='ISOLATED_CR12_DRIVE'
PASS='ISOLATED_DRIVE_SEQUENCE_COMPLETE'
CASES=ACTIVE_CASES=frozenset((CASE,))
BODY_PATH=old.BODY_PATH
SCENE_PATH=old.SCENE_PATH
EXPECTED_PHASE=old.EXPECTED_PHASE
DIAGNOSTIC_ENV_KEYS=old.DIAGNOSTIC_ENV_KEYS
GUARD_SCHEMA=old.GUARD_SCHEMA
H=old.H
LIMITS=dict(old.LIMITS,apps=1,owned_tree_s=1800,cumulative_tree_s=1800,
    playing_s=1500,playing_updates=3000,init_physics=2,measurement_intervals=720,
    total_physics=722,drain_physics=1,target_calls=1,protocol_callbacks=722)
scene_contract=old.scene_contract
observation_contract=old.observation_contract
execution_conditions=old.execution_conditions
def require_case(case):
    if case!=CASE:raise ValueError('Explicit isolated CR12 case required')
    return case
def limits(case=CASE):require_case(case);return dict(LIMITS)
def protocol_manifest():return dict(schema=CANDIDATE,init_max=2,phases=[120,480,120],total_max=722,
    target_input='frozen historical velocity direction, current native initial targets',MRTA=False)

def select_contract(experiment=BASELINE):
    """Explicit isolated condition; never changes the original module defaults."""
    if experiment not in (BASELINE,ZERO_GRAVITY):raise ValueError('Unknown isolated experiment')
    names=('ROOT','OUTPUT','CANDIDATE','CASE','PASS','CASES','ACTIVE_CASES','BODY_PATH','SCENE_PATH',
        'EXPECTED_PHASE','DIAGNOSTIC_ENV_KEYS','GUARD_SCHEMA','H','LIMITS',
        'require_case','limits','scene_contract','observation_contract','execution_conditions','protocol_manifest')
    selected=SimpleNamespace(**{name:globals()[name] for name in names},EXPERIMENT=experiment)
    if experiment==ZERO_GRAVITY:
        selected.CANDIDATE=ZERO_CANDIDATE
        selected.scene_contract=lambda:dict(scene_contract(),gravity=0.)
    return selected

def experiment_manifest(experiment):
    selected=select_contract(experiment)
    return dict(schema='cr12_isolated_drive_condition_v1',condition=experiment,
        base_sequence=CANDIDATE,gravity_magnitude=selected.scene_contract()['gravity'],
        gravity_direction=[0.,0.,-1.],diagnostic_version='joint_target_boundary_observation_v2')

def weights():
    n=np.arange(1,481,dtype=float)
    return np.where(n<=120,(1-np.cos(np.pi*n/120))/2,
        np.where(n<=360,1.,(1+np.cos(np.pi*(n-360)/120))/2))

class Sequence:
    def __init__(self,q0,v0,vref):
        self.q0=pc._array(q0,(6,),'initial target').astype(np.float32)
        self.v0=pc._array(v0,(6,),'initial velocity target').astype(np.float32)
        self.vref=pc._array(vref,(6,),'frozen velocity direction')
        self.integral=np.cumsum(weights())*pc.DT
    def target(self,k):
        if type(k) is not int or not 1<=k<=720:raise ValueError('Finite experiment interval required')
        if k<=120:return 'A',self.q0.copy(),self.v0.copy()
        n=min(k-120,480)
        q=(self.q0.astype(float)+self.vref*self.integral[n-1]).astype(np.float32)
        previous=self.q0 if n==1 else (self.q0.astype(float)+self.vref*self.integral[n-2]).astype(np.float32)
        v=((q.astype(float)-previous.astype(float))/pc.DT).astype(np.float32)
        if k>600:v=np.zeros(6,np.float32)
        return 'B' if k<=600 else 'C',q,v

class ProbeDiagnostic(TrackingDiagnostic):
    def __init__(self,path,run_id,selected=None):
        self.selected=selected or select_contract()
        super().__init__(path,run_id)
    def _write(self,row):
        if row.get('phase')=='CONFIGURATION':row=dict(row,manifest=self.selected.protocol_manifest())
        return super()._write(row)
    def observe_boundary(self,runtime,row):
        try:
            self.last_observed_clock=dict(value=list(row['clock']),domain='native_physics_post_count_and_completed_time_s',
                source='existing_source_snapshot',source_ref=row['source_ref'],phase=row['phase'])
            self._write(dict(row,owner_scope=self.owner_scope(runtime)))
        except Exception as error:self._error('isolated_boundary',error)

class ProbeAdapter(MountedNumpyAdapter):
    def targets(self):
        view=self.robot.root_physx_view;ids=self.provider.joint_ids
        p=view.get_dof_position_targets();v=view.get_dof_velocity_targets()
        return p[0,ids].copy(),v[0,ids].copy(),dict(position=array_snapshot(p),velocity=array_snapshot(v))
    def submit_proposal(self,sample,controller,proposal):
        self._validate_sample(sample);before=self._guard()
        q,v=np.zeros((1,6),np.float32),np.zeros((1,6),np.float32)
        q[0,self.provider.joint_ids]=proposal.q;v[0,self.provider.joint_ids]=proposal.dq
        view=self.robot.root_physx_view;indices=np.array([0],np.uint32)
        tx=dict(clock=list(before),generation_before=controller.generation,position=q.tolist(),velocity=v.tolist(),
            joint_ids=list(self.provider.joint_ids),setter_returns=[],committed=False)
        self._emit(dict(event='isolated_target_attempt',transaction=copy.deepcopy(tx)))
        view.set_dof_position_targets(q,indices);tx['setter_returns'].append('position')
        view.set_dof_velocity_targets(v,indices);tx['setter_returns'].append('velocity')
        qp,vp,packets=self.targets();tx['readbacks']=packets
        if not np.array_equal(qp,proposal.q) or not np.array_equal(vp,proposal.dq):
            self._reject('Public native joint target readback differs from admitted original controller buffers')
        if self._guard()!=before:self._reject('Joint submission crossed physics clock')
        controller.commit(proposal,qp,vp)
        tx.update(committed=True,generation_after=controller.generation)
        self._emit(dict(event='isolated_target_commit',transaction=tx))
        return tx

class ProbeRuntime(MountedTransferRuntime):
    def __init__(self,*,execution_case,run_role,vref,diagnostic_path,prediction_check,selected_contract=None,**kwargs):
        require_case(execution_case);require_case(run_role)
        super().__init__(execution_case=old.CASE,run_role=old.CASE,**kwargs)
        self.contract=selected_contract or select_contract();self.execution_case=self.run_role=CASE
        self.vref=np.asarray(vref);self.prediction_check=prediction_check
        self.sequence=None;self.controller=None;self.active=None;self.completed=0
        self.phase_counts=dict(A=0,B=0,C=0);self.initial_targets=None;self.last_sample=None
        self.diagnostic=ProbeDiagnostic(diagnostic_path,self.contract.CANDIDATE,self.contract) if diagnostic_path else None
        self.optional_disabled={};self.sync_count=0
    def emit(self,row):
        # Numerical evidence once per boundary; suppress repeated meshes, copies,
        # and generic getter payloads. Original errors and guards still propagate.
        event=row.get('event','')
        if event in ('mounted_native_getter','mounted_native_call','mounted_native_return',
            'mounted_initial_native_state','mounted_contact_sample','actual_read'):
            return None
        return self._journal(plain(dict(row,profile=self.contract.CANDIDATE,case_id=CASE,run_role=CASE)))
    def _physics_limits(self):return LIMITS
    def _physics(self,kind,dt):ReferenceRuntime._physics(self,kind,dt)
    def perform_target(self):
        raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','No original carrier motion sequence in isolated experiment')
    def _optional(self):
        result={}
        for name in ('get_dof_actuation_forces','get_dof_projected_joint_forces'):
            if name in self.optional_disabled:continue
            try:
                self._guard()
                # Like N22 optional diagnostics, do not route an optional API
                # exception through the formal adapter's failure latch.
                before=list(self.native_clock())
                value=getattr(self.backend.articulation,name)()[0,self.backend.provider.joint_ids].tolist()
                result[name]=dict(values=value,before_clock=before,after_clock=list(self.native_clock()))
            except Exception as e:self.optional_disabled[name]=str(e)
        return result
    def callback(self,demo,dt,original_target):
        self._guard();self.protocol_callback_attempts+=1
        current=self._read('isolated_boundary');self._current=current;self._phase=current['clock']['phase']
        initial=self.backend is None
        if initial:
            self.backend=self.backend_factory(self);admitted=self.backend.initialize()
            self.writer=CarrierMotionWriter(self.backend.provider,clock_contract=None)
            sample=self.writer.initial;self._initial_post=int(sample['clock'][0])
            self.controller=pc.CommandIntegrator(sample['q'],limits=self.backend.parameter_admission['joints']['get_dof_limits'],
                profile=pc.select_motion_profile(pc.DEMO_NO_ANCHOR))
            q0,v0,packets=self.backend.targets()
            self.controller._previous=q0.copy()
            self.sequence=Sequence(q0,v0,self.vref);self.initial_targets=packets
            self.active=dict(position=q0.tolist(),velocity=v0.tolist(),commit_clock=None,generation=0,origin='NATIVE_INITIAL_TARGET_READBACK')
            self.initialization_boundary_reached=True
            self.emit(dict(event='isolated_initialized',clock=sample['clock'],q=sample['q'],dq=sample['dq'],
                targets=packets,identity=self.backend.identity,parameters=self.backend.parameter_admission,
                natural_root_pose=sample['root_pose'],natural_carrier_pose=sample['carrier']['pose']))
            # Existing carrier port, constant actual initial pose; no transport.
            self.backend.carrier.submit_target(np.asarray(sample['carrier']['pose'],np.float32))
        else:
            sample=self.backend.provider.read()
            self.writer._check_spatial(sample)
            self.completed=int(sample['clock'][0])-self._initial_post
        self.sync_count+=1
        qactive,vactive,packets=self.backend.targets()
        # Preserve genuine feedback even when the following original check rejects.
        self.emit(dict(event='isolated_source',clock=list(sample['clock']),q=sample['q'],dq=sample['dq'],
            active=copy.deepcopy(self.active),target_readbacks=packets,experiment_interval=self.completed))
        if not np.array_equal(qactive,self.active['position']) or not np.array_equal(vactive,self.active['velocity']):
            self.backend._reject('Active targets differ from last committed command')
        self.controller.check_actual(sample['q'],sample['dq'])
        contacts=self.backend.read_contacts();geometry=self.geometry_check(sample)
        if geometry['status']!='PASS':raise ReferenceFailure('MOUNTED_GEOMETRY_FAILURE','Original single-instance geometry rejected')
        phase='INIT' if initial else self.sequence.target(self.completed)[0]
        if not initial:self.phase_counts[phase]+=1
        row=dict(event='isolated_boundary',phase=phase,clock=list(sample['clock']),experiment_interval=self.completed,
            identity=self.backend.identity,source_ref=dict(event='provider.read_consuming_initial_capture_once',clock=list(sample['clock'])),
            q=sample['q'],dq=sample['dq'],active=copy.deepcopy(self.active),target_readbacks=packets,
            link_2=sample['body_poses']['link_2'],link_3=sample['body_poses']['link_3'],
            body_velocities=sample.get('body_com_velocity_w'),optional=self._optional(),contacts=contacts,
            checks=dict(actual='PASS',geometry=geometry['status'],contacts='PASS'),
            contact_max={k:v.get('max_forbidden_pair_force_n') for k,v in contacts.get('bodies',{}).items()})
        self.emit(row)
        if self.diagnostic:self.diagnostic.observe_boundary(self,plain(row))
        self.last_sample=sample;self.protocol_callbacks+=1
        if self.completed==720:
            self.seal();return
        phase,q,v=self.sequence.target(self.completed+1)
        self.controller._proposal_limits(q.astype(float),np.asarray(sample['q']))
        if not np.isfinite(v).all() or np.max(np.abs(v))>.15:
            raise pc.PoseCheckError('COMMAND_REJECTED','Command velocity exceeds 0.15 rad/s or is non-finite')
        predicted=self.prediction_check(sample,q)
        if predicted['status']!='PASS':raise ReferenceFailure('MOUNTED_GEOMETRY_FAILURE','Original prediction geometry rejected')
        proposal=pc.CommandProposal(self.controller,self.controller.generation,q,v,q.astype(float)-np.asarray(sample['q']))
        tx=self.backend.submit_proposal(sample,self.controller,proposal)
        self.active=dict(position=q.tolist(),velocity=v.tolist(),commit_clock=list(sample['clock']),
            generation=self.controller.generation,origin='COMMITTED',phase=phase)
    def summary(self):
        result=SequentialLegacyRuntime.summary(self)
        result.update(case_id=CASE,run_role=CASE,profile=self.contract.CANDIDATE,status=PASS if self.completed==720 and not self.first_failure else
            ('RUNNING' if self.first_failure is None else self.first_failure['category']),
            experiment_completed=self.completed,phase_counts=self.phase_counts,initial_targets=self.initial_targets,
            last_active=self.active,source_sync_count=self.sync_count,MRTA=False,Camera='NOT_APPLICABLE',
            joint_state_writes=0,training=0,diagnostic=None if self.diagnostic is None else self.diagnostic.summary())
        result['native_api_call_counts']={} if self.backend is None else dict(self.backend.calls)
        return result

"""Passive bounded readiness then the existing mounted short-motion protocol."""
import copy
import math
import threading
import numpy as np
import _cr12_mounted_readiness_contract as c
import _cr12_mounted_transfer_contract as old
import _cr12_pose_control as pc
from _cr12_mobile_native import THRESHOLDS
from _cr12_mounted_transfer_runtime import MountedTransferRuntime,MountedCarrierWriter,FreshMountedClock,plain,ReferenceFailure

class ReadinessWindow:
    """Pure decision port: hard guards are performed before add; only speed can wait."""
    def __init__(self):self.rows=[];self.streak=0;self.ready=False
    def add(self,clock,twist):
        step,time=clock;v=np.asarray(twist,dtype=float)
        if (self.ready or type(step) is not int or not 1<=step<=4 or v.shape!=(6,)
                or not np.isfinite(v).all() or not math.isfinite(time) or abs(time-step*c.H)>c.TIME_TOLERANCE_S
                or (self.rows and (step!=self.rows[-1]['clock'][0]+1
                    or abs(time-self.rows[-1]['clock'][1]-c.H)>c.TIME_TOLERANCE_S))):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Readiness needs new consecutive actual initialization clocks <=4')
        linear,angular=(float(np.linalg.norm(v[s])) for s in (slice(0,3),slice(3,6)))
        passed=linear<=1e-4 and angular<=1e-4
        self.streak=self.streak+1 if passed else 0
        self.ready=self.streak==2
        row=dict(clock=list(clock),linear_speed_mps=linear,angular_speed_rps=angular,
            linear_pass=linear<=1e-4,angular_pass=angular<=1e-4,complete_pass=passed,
            consecutive_passes=self.streak,ready=self.ready,exhausted=step==4 and not self.ready)
        self.rows.append(row)
        return copy.deepcopy(row)

class ReadinessCarrierWriter(MountedCarrierWriter):
    def bind_motion_origin(self,sample):
        if (getattr(self,'motion_origin_bound',False) or self.write_attempts or self.write_calls or self.observations
                or self.hold_observations or self.last_navigation_tick or self.poisoned or self.first_failure
                or any(getattr(self,key) is not None for key in ('pending','_prepared_token','_captured_clock','_parking_candidate_clock'))
                or self.provider._captured_sample is not None or tuple(sample['clock'])!=tuple(self.provider.clock())):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Motion origin cannot discard prior commands/state')
        self.readiness_initial=copy.deepcopy(self.initial)
        self.initial=self.last=copy.deepcopy(sample)
        self.clock_contract=FreshMountedClock(sample['clock']);self.measurement_dt=c.H
        self.motion_origin_bound=True

class MountedReadinessRuntime(MountedTransferRuntime):
    def __init__(self,*,execution_case,run_role,**kwargs):
        c.require_case(execution_case)
        if run_role!=execution_case:raise ValueError('Readiness role differs')
        self.readiness=ReadinessWindow()
        self.readiness_samples=[]
        self.clocks={key:None for key in ('last_valid_readiness_clock','q_ref_frozen_clock','target_submitted_clock',
            'last_legitimate_actual_clock','last_accepted_motion_clock','drain_end_clock')}
        super().__init__(execution_case=old.CASE,run_role=old.CASE,**kwargs)
        self.execution_case=self.run_role=execution_case

    def emit(self,row):
        owner=self._seq_owner
        packet=dict(row,case_id=self.execution_case,run_role=self.run_role,profile=c.CANDIDATE,
            source_case_id=c.CASE,original_r1_qualification=False,original_d1_qualification=False,guard_schema=c.GUARD_SCHEMA)
        if owner is not None and owner['python_thread_id']==threading.get_ident():
            packet.update(legacy_owner_token=owner['owner_token'],legacy_accepted_sequence=owner['accepted_sequence'])
        self._journal(plain(packet))
        if row.get('event') in ('target_return','target_exception'):
            self.clocks['target_submitted_clock']=copy.deepcopy(row['before_clock'])
        if row.get('event') in ('target_before','target_return'):self._guard()

    def _physics(self,kind,dt):
        super()._physics(kind,dt)
        if kind=='post' and self._sealed_post is not None and self._post>self._sealed_post:
            self.clocks['drain_end_clock']=copy.deepcopy(self.clock())

    def _mounted_checks(self,sample,index):
        self.clocks['last_legitimate_actual_clock']=copy.deepcopy(self.clock())
        checks=super()._mounted_checks(sample,index)
        position,angle=pc.pose_error(sample['carrier']['pose'],sample['root_pose'])
        checks['mount']=dict(position_error_m=position,rotation_error_rad=angle,
            position_limit_m=THRESHOLDS['position_tracking_m'],rotation_limit_rad=THRESHOLDS['rotation_tracking_rad'])
        self.emit(dict(event='mounted_readiness_mount_guard',evidence=checks['mount'],clock=self.clock()))
        self.writer._metric('readiness_mount_position_m',position,THRESHOLDS['position_tracking_m'])
        self.writer._metric('readiness_mount_rotation_rad',angle,THRESHOLDS['rotation_tracking_rad'])
        return checks

    def callback(self,demo,dt,original_target):
        if self.readiness.ready:
            try:super().callback(demo,dt,original_target)
            finally:
                if self.mounted_observations:
                    self.clocks['last_accepted_motion_clock']=copy.deepcopy(self.last_accepted['clock'])
            return
        self._guard()
        self.initialization_callback_attempts+=1
        current=self._read('readiness_pre_write')
        self._phase=current['clock']['phase']
        self._current=copy.deepcopy(current)
        if self.backend is None:
            self.backend=self.backend_factory(self)
            self.readiness_admission=self.backend.initialize()
            self.clocks['last_legitimate_actual_clock']=copy.deepcopy(self.clock())
            self.writer=ReadinessCarrierWriter(self.backend.provider)
            sample=self.writer.initial
            self.backend.start_controller(sample)
        else:
            sample=self.backend.provider.read()
        # Full raw sample is saved before any new numeric decision.
        self.clocks['last_legitimate_actual_clock']=copy.deepcopy(self.clock())
        checks=self._mounted_checks(sample,len(self.readiness.rows)+1)
        if self.readiness.rows:self.writer._check_spatial(sample)
        state=self.backend.check_passive(sample)
        if self.target_attempts or self.writer.write_attempts or self.writer.write_calls:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Readiness performed a business write')
        decision=self.readiness.add(tuple(sample['clock']),sample['root_link_velocity_w'])
        evidence=plain(dict(decision=decision,sample=sample,carrier_actual=current,checks=checks,
            controller=state,writer=self.writer.summary(),backend=self.backend.summary(),physics=self.physics_counts(),
            carrier_target_attempts=self.target_attempts,q_ref_freezes=0,controller_commits=0))
        self.readiness_samples.append(evidence)
        self.emit(dict(event='mounted_readiness_sample',evidence=evidence,clock=self.clock()))
        if decision['complete_pass']:self.clocks['last_valid_readiness_clock']=copy.deepcopy(self.clock())
        if decision['exhausted']:
            raise ReferenceFailure(c.NOT_READY,'No consecutive complete readiness pair within four global completed intervals')
        if not decision['ready']:return
        self.emit(dict(event='mounted_readiness_pass',clock=self.clock(),sample_count=len(self.readiness.rows)))
        self.backend.grant_readiness(sample)
        self.writer.bind_motion_origin(sample)
        self._initial_post=current['clock']['post_count']
        self.initial_carrier=copy.deepcopy(current);self.initial_agv=copy.deepcopy(sample)
        self.target=c.target_pose(current['pose_xyzw'])
        self.backend.freeze_q_ref(sample)
        self.clocks['q_ref_frozen_clock']=copy.deepcopy(self.clock())
        self.mounted_initialization=plain(dict(admission={k:v for k,v in self.readiness_admission.items()
            if k not in ('provider','first_sample')},checks=checks,initial_agv=sample,initial_carrier=current,
            target_xyzw=self.target,q_ref=self.backend.summary(),writer=self.writer.summary()))
        self.emit(dict(event='mounted_initialization',evidence=self.mounted_initialization,clock=self.clock()))
        self.endpoint_state_evidence=self._endpoint('initialization_endpoint',current)
        self.initialization_boundary_reached=True
        self.emit(dict(event='initialization_boundary',actual=current,clock=current['clock'],
            endpoint_state_evidence=self.endpoint_state_evidence,view_evidence=self.view_evidence))
        self.protocol_callback_attempts=self.protocol_callbacks=1;self.last_accepted=copy.deepcopy(current)
        self.backend.submit_hold(sample)
        self.source_calls['target']+=1;original_target()
        if self.target_attempts!=1:raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Readiness target count differs')

    def summary(self):
        value=super().summary();guard=value['sequential_guard'];expected=len(self.readiness.rows)+3
        guard['complete']=bool(self.readiness.ready and guard['accepted_entries']==guard['completed_exits']==guard['last_exit_sequence']==expected
            and guard['active_owner'] is None and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned'] and not guard['rejections']
            and not guard['exit_recording_errors'] and self.first_failure is None)
        value.update(profile=c.CANDIDATE,source_case_id=c.CASE,transfer_contract=c.protocol_manifest(),
            readiness_status='MOUNTED_INITIALIZATION_READINESS_PASS' if self.readiness.ready else c.NOT_READY,
            readiness_samples=copy.deepcopy(self.readiness_samples),readiness_complete=self.readiness.ready,
            readiness_sample_count=len(self.readiness.rows),actual_legacy_callback_expected=expected if self.readiness.ready else self.initialization_callback_attempts,
            evidence_clocks=copy.deepcopy(self.clocks),sequential_contract_complete=guard['complete'])
        if value['probe_evidence_complete']:value['status']=c.PASS
        return plain(value)

    def seal(self):
        if self.protocol_callbacks==4 and self.first_failure is None:
            self.clocks['last_accepted_motion_clock']=copy.deepcopy(self.clock())
        return super().seal()

"""Four original legacy callbacks; unchanged CR12 guards and one carrier target."""
from __future__ import annotations
import copy
import math
import threading
import numpy as np

import _cr12_mounted_transfer_contract as c
import _cr12_pose_control as pc
from _cr12_carrier_reference_runtime import ReferenceRuntime, ReferenceFailure, plain as _json_copy, raw_evidence, input_snapshot, pose_error
from _cr12_mobile_native import _plain as _native_plain
from _cr12_carrier_transfer_runtime import CarrierTransferRuntime
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
from _cr12_kinematic_carrier import CarrierMotionWriter


def plain(value):
    return _json_copy(_native_plain(value))


class FreshMountedClock:
    """Actual first legacy origin, never the old SimulationContext warm2 claim."""
    native_dt = c.H
    max_business_ticks = 3
    def __init__(self, origin):
        self.initial_clock = tuple(origin)
        step, value = self.initial_clock
        if type(step) is not int or not 0 <= step <= 4 or not math.isfinite(value) or abs(value-step*c.H)>c.TIME_TOLERANCE_S:
            raise ValueError('Fresh mounted origin is not an observed bounded 120Hz clock')
    def evidence(self, actual, tick):
        expected = (self.initial_clock[0]+tick,self.initial_clock[1]+tick*c.H)
        if type(tick) is not int or not 0 <= tick <= 3 or actual[0]!=expected[0] or abs(actual[1]-expected[1])>c.TIME_TOLERANCE_S:
            raise ValueError('Mounted observation must be one of three exact fresh intervals')
        return dict(actual_native_clock=list(actual),expected_native_clock=list(expected),
                    initial_native_clock=list(self.initial_clock),business_tick=tick,native_dt_s=c.H,
                    residual_s=actual[1]-expected[1],residual_tolerance_s=c.TIME_TOLERANCE_S)
    def summary(self):
        return dict(schema='cr12_fresh_mounted_legacy_clock_v1',initial_native_clock=list(self.initial_clock),
                    native_dt_s=c.H,interval_limit=3,old_warm2_claim=False,fitted_dt=False)


class MountedCarrierWriter(CarrierMotionWriter):
    def __init__(self, provider):
        # Preserve the original constructor's native read and every spatial
        # guard. Its old exact warm2 clock type belongs to SimulationContext;
        # this explicit profile instead binds the observed first legacy origin.
        super().__init__(provider,clock_contract=None)
        self.clock_contract = FreshMountedClock(self.initial['clock'])
        self.measurement_dt = c.H
        self.clock_contract.evidence(self.initial['clock'],0)

    def summary(self,**kwargs):
        result=super().summary(**kwargs)
        result['clock_contract']=self.clock_contract.summary()
        result['evidence_limit']='Original numeric guards over three fresh intervals; no 120-tick mechanism or 121-sample parking qualification'
        return result


class MountedTransferRuntime(CarrierTransferRuntime):
    def __init__(self, *, execution_case,run_role,backend_factory,geometry_check,**kwargs):
        c.require_case(execution_case)
        if run_role!=execution_case: raise ValueError('Mounted role differs')
        SequentialLegacyRuntime.__init__(self,execution_case='OFF_NUMPY_TARGET',run_role='OFF_NUMPY_TARGET',**kwargs)
        self.execution_case = self.run_role = execution_case
        self.backend_factory,self.geometry_check = backend_factory,geometry_check
        self.backend = self.writer = None
        self.initial_carrier = self.initial_agv = self.observed_agv = self.target = None
        self.mounted_observations = []
        self.mounted_initialization = None
        self.propagation = None

    def emit(self,row):
        owner=self._seq_owner
        packet=dict(row,case_id=self.execution_case,run_role=self.run_role,profile=c.CANDIDATE,
            source_case_id=c.CASE,original_r1_qualification=False,original_d1_qualification=False,guard_schema=c.GUARD_SCHEMA)
        if owner is not None and owner['python_thread_id']==threading.get_ident():
            packet.update(legacy_owner_token=owner['owner_token'],legacy_accepted_sequence=owner['accepted_sequence'])
        self._journal(plain(packet))
        if row.get('event') in ('target_before','target_return'): self._guard()

    def fail(self,exc,*,where):
        try:
            if self._is_owner():
                with self._lock:self._target_closed=True
                self.emit(dict(event='mounted_guard_failure',where=where,error_type=type(exc).__name__,
                    category=getattr(exc,'category',None),message=str(exc),details=copy.deepcopy(getattr(exc,'details',{})),
                    backend=None if self.backend is None else self.backend.summary(),
                    writer=None if self.writer is None else self.writer.summary(),clock=self.clock()))
        except BaseException as secondary:
            with self._lock:
                self.secondary_errors.append(dict(where='mounted_failure_recording',
                    type=type(secondary).__name__,message=str(secondary)))
        finally:
            # Diagnostic failure must never replace the actual guard failure
            # or skip its inherited latch, seal and stop request.
            SequentialLegacyRuntime.fail(self,exc,where=where)

    def _validate_entry(self,owner):
        super()._validate_entry(owner)
        if owner['clock']['phase']!='OUTSIDE_STEP' or owner['clock']['pending']!=0:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted native provider requires actual OUTSIDE_STEP')

    def _physics(self,kind,dt):
        ReferenceRuntime._physics(self,kind,dt)
        counts=self.physics_counts()
        if counts['started']>11 or counts['completed']>11 or counts['measurement_completed']>3:
            self.fail(ReferenceFailure('BUDGET_OR_CLOSEOUT_FAILURE','Mounted physics budget exceeded'),where='physics_'+kind)

    def native_clock(self):
        self._guard()
        stamp=self.clock()
        if stamp['pending'] or stamp['phase']!='OUTSIDE_STEP':
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted read is not outside actual physics')
        return stamp['post_count'],stamp['completed_time_s']

    def _initialization_view_ready(self,native,sim):
        self._guard()
        facts=plain(self._source_view_ready(native,sim))
        identity=dict(backend_ordinal=int(sim.device_ordinal),count=int(native.count),max_shapes=int(native.max_shapes),
            valid=bool(sim.is_valid),frontend=type(sim._frontend).__name__,prim_paths=list(native.prim_paths),
            stage_identity=copy.deepcopy(self.identity),simulation_view_id=hex(id(sim)),rigid_view_id=hex(id(native)),
            simulation_backend_type=type(sim._backend).__module__+'.'+type(sim._backend).__name__,
            rigid_backend_type=type(native._backend).__module__+'.'+type(native._backend).__name__)
        self.initialization_view_identity=plain(identity)
        self.emit(dict(event='initialization_view_identity',evidence=identity,clock=self.clock()))
        if (identity['backend_ordinal']!=-1 or identity['count']!=1 or identity['max_shapes']!=1 or not identity['valid']
                or identity['frontend']!='FrontendNumpy' or identity['prim_paths']!=[c.BODY_PATH]
                or self.simulation_view_creations!=1 or not self.source_tensor_start_returned):
            raise ReferenceFailure('VIEW_OR_FRONTEND_NOT_ESTABLISHED','Mounted dedicated carrier view differs')
        for getter,width in (('get_masses',1),('get_coms',7),('get_inertias',9)):
            self._snapshot(native,getter,width,parameter=True)
        expected=dict(get_masses=[1.],get_coms=[0.,0.,0.,0.,0.,0.,1.],
                      get_inertias=[.01,0.,0.,0.,.01,0.,0.,0.,.01])
        if any(any(abs(a-b)>1e-6 for a,b in zip(self.native_parameter_packets[k]['values'][0],v)) for k,v in expected.items()):
            raise ReferenceFailure('CONFIGURATION_NOT_ESTABLISHED','Mounted carrier mass/COM/inertia differ')
        self.native_parameters_complete=True
        return dict(facts,**identity)

    def _initial_actual(self,native,sim):
        sample=CarrierTransferRuntime._initial_actual(self,native,sim)
        sample['body_path']=c.BODY_PATH
        return sample

    def _read(self,phase):
        self._open();self._snapshot_phase=phase;before=self.clock()
        self.last_read_attempt=dict(phase=phase,before_clock=before,complete=False)
        sample=plain(raw_evidence(self._initial_actual(self.native,self.sim_view)))
        sample.update(clock=before,after_clock=self.clock(),identity=copy.deepcopy(self.identity))
        self.last_read_attempt=dict(phase=phase,actual=copy.deepcopy(sample),complete=True)
        self.emit(dict(event='actual_read',phase=phase,actual=sample))
        if before!=sample['after_clock'] or before['pending'] or before['phase']!='OUTSIDE_STEP':
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted actual crossed physics or wrong phase')
        self._guard()
        for field,width in (('pose_xyzw',7),('raw_twist',6)):
            if len(sample[field])!=width or not all(math.isfinite(v) for v in sample[field]):
                raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Invalid mounted native buffer')
        if abs(sum(x*x for x in sample['pose_xyzw'][3:])-1)>1e-5:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Invalid mounted native rotation')
        self.last_observed=copy.deepcopy(sample)
        return sample

    def _mounted_checks(self,sample,index):
        # Copy and preserve all acquired native values before numeric guards.
        self.emit(dict(event='mounted_native_sample',callback=index,sample=sample,
                       provider_summary=self.backend.provider.summary(),clock=self.clock()))
        contacts=self.backend.read_contacts()
        geometry=self.geometry_check(sample)
        self.emit(dict(event='mounted_geometry',callback=index,evidence=geometry,clock=self.clock()))
        if geometry.get('status')!='PASS':
            raise ReferenceFailure('MOUNTED_GEOMETRY_FAILURE','Current native body geometry or fixed envelope is not admitted')
        self.backend.controller.check_actual(sample['q'],sample['dq'])
        return dict(contacts=contacts,geometry=geometry)

    def callback(self,demo,dt,original_target):
        self._guard();self.protocol_callback_attempts+=1;index=self.protocol_callback_attempts
        if index>4:raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted callback budget exceeded')
        current=self._read('callback_pre_write');self.last_observed_callback=index
        if index==1:
            self._phase,self._initial_post=current['clock']['phase'],current['clock']['post_count']
            self._current=copy.deepcopy(current)
            self.initial_carrier=copy.deepcopy(current)
            self.target=c.target_pose(current['pose_xyzw'])
            self.backend=self.backend_factory(self)
            admitted=self.backend.initialize()
            self.writer=MountedCarrierWriter(self.backend.provider)
            initial=self.writer.initial
            self.initial_agv=copy.deepcopy(initial)
            self.backend.freeze_q_ref(initial)
            checks=self._mounted_checks(initial,index)
            for name,limit in (('root_link_velocity_w',c.INITIAL_ROOT_LINEAR_SPEED_MPS),):
                if np.linalg.norm(initial[name][:3])>limit or np.linalg.norm(initial[name][3:])>c.INITIAL_ROOT_ANGULAR_SPEED_RPS:
                    raise ReferenceFailure('MOUNTED_INITIAL_STATE_NOT_ADMITTED','Current root speed exceeds frozen input feasibility bound')
            self.mounted_initialization=plain(dict(admission={k:v for k,v in admitted.items() if k not in ('provider','first_sample')},
                checks=checks,initial_agv=initial,initial_carrier=current,target_xyzw=self.target,
                q_ref=self.backend.summary(),writer=self.writer.summary()))
            self.emit(dict(event='mounted_initialization',evidence=self.mounted_initialization,clock=self.clock()))
            self.initialization_callback_attempts=1
            self.endpoint_state_evidence=self._endpoint('initialization_endpoint',current)
            self.initialization_boundary_reached=True
            self.emit(dict(event='initialization_boundary',actual=current,clock=current['clock'],
                endpoint_state_evidence=self.endpoint_state_evidence,view_evidence=self.view_evidence))
            self.protocol_callbacks=1;self.last_accepted=copy.deepcopy(current)
            self.backend.submit_hold(initial)
            self.source_calls['target']+=1
            original_target()
            if self.target_attempts!=1:raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted source did not submit exactly one target')
            return
        previous=self._current
        if (any(current['clock'][k]!=previous['clock'][k]+1 for k in ('pre_count','post_count'))
                or abs(current['clock']['completed_time_s']-previous['clock']['completed_time_s']-c.H)>c.TIME_TOLERANCE_S):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted next callback is not one fresh interval')
        interval=dict(event='interval_evidence',callback=index,previous_clock=previous['clock'],observed_clock=current['clock'],
            observed_pose_xyzw=current['pose_xyzw'],submitted_target_xyzw=self.target,raw_native_twist=current['raw_twist'],
            fd_linear_mps=[(b-a)/c.H for a,b in zip(previous['pose_xyzw'][:3],current['pose_xyzw'][:3])],
            reference_linear_mps=[(b-a)/c.H for a,b in zip((self.initial_carrier['pose_xyzw'] if index==2 else self.target)[:3],self.target[:3])],
            pose_error_stage_rad=list(pose_error(current['pose_xyzw'],self.target)),velocity_phase='UNKNOWN')
        self.interval_evidence.append(copy.deepcopy(interval));self.measured_intervals+=1;self.emit(interval)
        sample=self.writer.capture_post_physics()
        checks=self._mounted_checks(sample,index)
        guarded=self.writer.observe() if index==2 else self.writer.observe_hold(self.target_matrix)
        self.emit(dict(event='mounted_original_guards',callback=index,evidence=guarded,clock=self.clock()))
        self._require_match(current['pose_xyzw'],self.target,'TARGET_POSE_RESPONSE_MISMATCH','Mounted carrier target/hold differs')
        if index==2:
            carrier_dx=current['pose_xyzw'][0]-self.initial_carrier['pose_xyzw'][0]
            agv_dx=float(sample['root_pose'][0,3]-self.initial_agv['root_pose'][0,3])
            self.propagation=dict(carrier_delta_world_m=[b-a for a,b in zip(self.initial_carrier['pose_xyzw'][:3],current['pose_xyzw'][:3])],
                agv_delta_world_m=(sample['root_pose'][:3,3]-self.initial_agv['root_pose'][:3,3]).tolist(),
                raw_forward_min_m=c.RAW_PROPAGATION_MIN_M,strong_propagation='NOT_ESTABLISHED')
            self.emit(dict(event='mounted_raw_propagation',callback=index,evidence=self.propagation,clock=self.clock()))
            if carrier_dx<=c.RAW_PROPAGATION_MIN_M or agv_dx<=c.RAW_PROPAGATION_MIN_M:
                raise ReferenceFailure('MOUNTED_RAW_PROPAGATION_NOT_OBSERVED','Native carrier and agv did not both show the frozen positive raw displacement')
            self.observed_agv=copy.deepcopy(sample);self.responses+=1
            hold=None
        else:
            p,a=pc.pose_error(sample['root_pose'],self.observed_agv['root_pose'])
            v,w=(float(np.linalg.norm(sample['root_link_velocity_w'][s])) for s in (slice(0,3),slice(3,6)))
            hold=dict(position_drift_m=p,rotation_drift_rad=a,linear_speed_mps=v,angular_speed_rps=w)
            self.emit(dict(event='mounted_hold',callback=index,evidence=hold,clock=self.clock()))
            if p>c.HOLD_RAW_POSITION_TOLERANCE_M or a>c.HOLD_RAW_ROTATION_TOLERANCE_RAD or v>c.HOLD_LINEAR_SPEED_MPS or w>c.HOLD_ANGULAR_SPEED_RPS:
                raise ReferenceFailure('MOUNTED_HOLD_NOT_OBSERVED','Fresh mounted hold differs from the fixed short observation contract')
            self.holds+=1
        self.mounted_observations.append(plain(dict(callback=index,checks=checks,guarded=guarded,hold=hold)))
        self._current=self.last_accepted=copy.deepcopy(current);self.protocol_callbacks=index
        if index<4:self.backend.submit_hold(sample)
        else:self.seal()

    def perform_target(self):
        if self.protocol_callbacks!=1 or self.target_attempts:
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Unexpected mounted target source call')
        self.target_matrix=pc.pose_from_wxyz(self.target[:3],[self.target[6],*self.target[3:6]])
        reference=np.r_[(np.asarray(self.target[:3])-np.asarray(self.initial_carrier['pose_xyzw'][:3]))/c.H,np.zeros(3)]
        token=self.writer.prepare(self.target_matrix,reference_twist_w=reference,navigation_tick=1)
        result=self.writer.submit(token)
        self.emit(dict(event='mounted_target_submission',evidence=result,clock=self.clock()))

    def submit(self,target,indices,invoke=None):
        self._guard()
        packet=plain(input_snapshot(target,indices));packet['metadata']['body_path']=c.BODY_PATH
        if (self.target_attempts or packet['target']!=[self.target] or packet['indices']!=[0]
                or packet['metadata']['target']['dtype']!='float32' or packet['metadata']['indices']['dtype']!='uint32'
                or any(m['device']!='cpu' or not m['contiguous'] for m in (packet['metadata']['target'],packet['metadata']['indices']))):
            raise ReferenceFailure('OBSERVATION_CONTRACT_NOT_ESTABLISHED','Mounted actual target buffer differs from frozen generator')
        self.emit(dict(event='source_input',callback=1,packet=packet,clock=self.clock()))
        self.emit(dict(event='target_before',callback=1,source_input=copy.deepcopy(packet),submitted_input=copy.deepcopy(packet),
                       pre_actual=self._current,clock=self.clock()))
        before=self.clock();self.target_attempts+=1
        try:returned=(lambda:self.native.set_kinematic_targets(target,indices))() if invoke is None else invoke()
        except BaseException as exc:
            self.emit(dict(event='target_exception',callback=1,before_clock=before,after_clock=self.clock(),
                           exception_type=type(exc).__name__,message=str(exc)))
            raise ReferenceFailure('TARGET_API_REJECTED',str(exc)) from exc
        self.target_returns+=1
        self.emit(dict(event='target_return',callback=1,returned=returned,before_clock=before,after_clock=self.clock()))
        if returned is False or before!=self.clock():raise ReferenceFailure('TARGET_API_REJECTED','Mounted target rejection or crossed clock')
        self.submitted_inputs.append(copy.deepcopy(packet));immediate=self._read('target_immediate')
        self._require_match(immediate['pose_xyzw'],self._current['pose_xyzw'],'TARGET_POSE_RESPONSE_MISMATCH','Immediate relocation/echo')
        return returned

    def seal(self):
        if self._is_owner() and not self._seal_started and self.first_failure is None and self.protocol_callbacks==4:
            self.execution_endpoint_state_evidence=self._endpoint('execution_endpoint',self._current);self._endpoint_checked=True
        return SequentialLegacyRuntime.seal(self)

    def summary(self):
        result=SequentialLegacyRuntime.summary(self)
        complete=bool(self.protocol_callbacks==4 and self.responses==1 and self.holds==2 and self.target_attempts==self.target_returns==1
            and self.measured_intervals==3 and self.initialization_boundary_reached and self._endpoint_checked and self.first_failure is None)
        guard=result['sequential_guard']
        guard['complete']=bool(guard['accepted_entries']==guard['completed_exits']==guard['last_exit_sequence']==4
            and guard['active_owner'] is None and not guard['lock_locked'] and not guard['legacy_busy']
            and not guard['deferred_failures_pending'] and not guard['deferred_cleanups_pending']
            and guard['stop_requested'] and guard['stop_request_returned'] and not guard['rejections']
            and not guard['exit_recording_errors'] and self.first_failure is None)
        result.update(profile=c.CANDIDATE,source_case_id=c.CASE,transfer_contract=c.protocol_manifest(),
            status=c.PASS if complete else 'RUNNING' if self.first_failure is None else self.first_failure['category'],
            probe_evidence_complete=complete,phase_contract_observed=complete,sequential_contract_complete=guard['complete'],
            mounted_initialization=copy.deepcopy(self.mounted_initialization),mounted_observations=copy.deepcopy(self.mounted_observations),
            mounted_backend=None if self.backend is None else self.backend.summary(),
            mounted_writer=None if self.writer is None else self.writer.summary(),strong_propagation='NOT_ESTABLISHED',
            mounted_raw_propagation=copy.deepcopy(self.propagation),
            mechanism_qualification=False,parking_qualification=False,cr12_full_transport_qualified=False)
        return plain(result)

"""N28 explicit single-CR12 route/prefix/deceleration diagnostic; no MRTA owner.

The original scenario supplies immutable r1/task29 inputs only. There are no
peer slots, authority events or Camera. Original sessions/ports own arm writes.
"""
import copy
import math
from types import SimpleNamespace
import numpy as np
import _cr12_isolated_drive_probe as isolated
import _cr12_pose_control as pc
import _cr12_task_station_planar_contract as planar
import _cr12_identifiable_translation_contract as source_contract
import _cr12_acceleration_diagnostic_contract as accel
from _cr12_arm_positioning_adapter import ArmPositioningNumpyAdapter
from _cr12_arm_positioning_session import require,plain,digest
from _cr12_multi_robot_control import MultiRobotArmSession,validate_slot_source
from _cr12_identifiable_translation_runtime import TranslationGuardWriter
from _cr12_demo_fd_diagnostic import for_scenario
from _cr12_demo_spec import current_contract
from _cr12_carrier_reference_runtime import ReferenceFailure,ReferenceRuntime
from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime

ROOT=isolated.ROOT
OUTPUT=None
CANDIDATE='cr12_single_high_configuration_deceleration_v1'
CASE=isolated.CASE
PASS='HIGH_CONFIGURATION_DECELERATION_HOLD_COMPLETE'
CASES=ACTIVE_CASES=isolated.ACTIVE_CASES
BODY_PATH=isolated.BODY_PATH
SCENE_PATH=isolated.SCENE_PATH
EXPECTED_PHASE=isolated.EXPECTED_PHASE
DIAGNOSTIC_ENV_KEYS=isolated.DIAGNOSTIC_ENV_KEYS
GUARD_SCHEMA=isolated.GUARD_SCHEMA
H=isolated.H
EXPERIMENT=CANDIDATE
SELECTION='layout-b-m3n50-controlled-long27000'
PREFIX_STEPS=2925
DECEL_STEPS=120
HOLD_STEPS=240
LIMITS=dict(isolated.LIMITS,playing_s=1800,playing_updates=5000,total_physics=5000,
    init_physics=2,measurement_intervals=4997,target_calls=903,protocol_callbacks=4999,legacy_callbacks=4999)
require_case=isolated.require_case
scene_contract=isolated.scene_contract
observation_contract=isolated.observation_contract
execution_conditions=isolated.execution_conditions
def limits(case=CASE):require_case(case);return dict(LIMITS)
def protocol_manifest():return dict(schema=CANDIDATE,selection=SELECTION,source_pair=[1,29],
    positioning_local_feedback=PREFIX_STEPS,deceleration_intervals=120,hold_intervals=240,
    total_max=5000,owned_tree_s=1800,MRTA=False,Camera=False,
    switching='after original session feedback2925; last committed readback target',
    control='actual_start_ff_previous_reference_dls_v1',deceleration='cosine120_float64_sum_float32_position_difference_velocity_v1')

class Deceleration:
    def __init__(self,q,v):
        self.q0=pc._array(q,(6,),'last committed position').astype(np.float32)
        self.v0=pc._array(v,(6,),'last committed velocity').astype(np.float32)
        self.integral=np.cumsum([.5*(1+math.cos(math.pi*k/120)) for k in range(1,121)],dtype=np.float64)*pc.DT
    def target(self,k):
        if type(k) is not int or not 1<=k<=360:raise ValueError('Finite N28 interval required')
        n=min(k,120)
        q=(self.q0.astype(float)+self.v0.astype(float)*self.integral[n-1]).astype(np.float32)
        previous=self.q0 if n==1 else (self.q0.astype(float)+self.v0.astype(float)*self.integral[n-2]).astype(np.float32)
        v=((q.astype(float)-previous.astype(float))/pc.DT).astype(np.float32) if k<=120 else np.zeros(6,np.float32)
        return q,v

class HighConfigurationSession(MultiRobotArmSession):
    """Original prefix; explicit experiment target after completed local2925.

    ARM_POSITIONING remains the physical geometry/port scope. experiment_phase
    distinguishes the target's meaning; scanner monitor is called ONLY in PREFIX.
    """
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.experiment_phase='PREFIX';self.deceleration=None;self.switch_record=None
    def begin_deceleration(self,sample,context):
        self._check_live(sample,context)
        require(self.feedback_count==PREFIX_STEPS and self.commits==PREFIX_STEPS and self.pending is None and self.command is None,
            'N28 switch must follow completed local prefix feedback and no candidate')
        self.deceleration=Deceleration(self.last_committed['q_cmd'],self.last_committed['dq_cmd'])
        self.experiment_phase='DECEL'
        self.switch_record=plain(dict(clock=sample['clock'],q=sample['q'],dq=sample['dq'],root_pose=sample['root_pose'],
            local_feedback=self.feedback_count,last_committed=self.last_committed,context=context,
            reference=self.segment.record(),reference_pose=self.segment.pose(self.feedback_count),
            e_q=np.asarray(self.last_committed['q_cmd'])-sample['q']))
        self._emit('n28_switch',evidence=self.switch_record)
    def prepare(self,sample,*,context,source_ref):
        if self.deceleration is None:return super().prepare(sample,context=context,source_ref=source_ref)
        self._current_boundary(sample,context)
        require(self.pending is None,'Previous experiment command lacks feedback')
        if self.command is not None:
            self.validate_command(self.command,sample,context);return self.command
        n=self.commits+1;k=n-PREFIX_STEPS
        q,v=self.deceleration.target(k)
        self.controller._proposal_limits(q.astype(float),np.asarray(sample['q']))
        if not np.isfinite(v).all() or np.max(abs(v))>.15:raise pc.PoseCheckError('COMMAND_REJECTED','Original command velocity limit')
        p=pc.CommandProposal(self.controller,self.controller.generation,q,v,q.astype(float)-sample['q'])
        e=plain(dict(command_id=n,clock=sample['clock'],context=context,source_ref=source_ref,source_digest=digest(sample),
            controller_id=hex(id(self.controller)),generation=self.controller.generation,reference=None,
            q_cmd=q,dq_cmd=v,raw_delta=p.raw_delta,phase_context=self.phase_context(),
            local_step=n,experiment_interval=k,experiment_phase='DECEL' if k<=120 else 'HOLD'))
        self.command=dict(proposal=p,evidence=e,used=False);self.proposals+=1;self._emit('proposal',evidence=e)
        return self.command
    def observe(self,sample,*,context,source_ref):
        if self.deceleration is None:return super().observe(sample,context=context,source_ref=source_ref)
        self._current_boundary(sample,context)
        require(self.pending is not None,'Experiment feedback requires pending commit')
        n=self.pending['command_id'];stamp=self.pending['clock']
        require(n==self.feedback_count+1 and sample['clock'][0]==stamp[0]+1 and abs(sample['clock'][1]-stamp[1]-H)<1e-12,
            'Experiment requires adjacent actual feedback')
        self.feedback_count+=1;self.pending=None
        self.experiment_phase='DECEL' if n-PREFIX_STEPS<=120 else 'HOLD'
        row=plain(dict(command_id=n,clock=sample['clock'],source_ref=source_ref,q=sample['q'],dq=sample['dq'],
            last_committed=self.last_committed,local_step=n,experiment_interval=n-PREFIX_STEPS,
            experiment_phase=self.experiment_phase,scanner_monitor='NOT_APPLICABLE_EXPERIMENT_TARGET',phase_context=self.phase_context()))
        self.last_feedback=copy.deepcopy(row);self._emit('feedback',evidence=row);return row

class HighConfigurationAdapter(ArmPositioningNumpyAdapter):
    def __init__(self,*args,execution_scenario,**kwargs):
        from _cr12_demo_spec import motion_for
        # Match MultiRobotRuntime's explicit scenario-based controller selection.
        super().__init__(*args,execution_scenario=execution_scenario,
            motion_profile=motion_for(execution_scenario.profile,scenario=execution_scenario),**kwargs)

    def begin_probe_arm(self,sample,*,request,context,source_receipt,baseline_completed,source_ref,predicted_guard,scenario):
        self._validate_sample(sample);self.check_passive(sample);self._arm_context(context)
        require(self.arm_session is None and callable(predicted_guard),'One actual-state takeover required')
        session=HighConfigurationSession(sample,profile=self.arm_profile,model=self.model,request=request,
            old_controller=self.controller,context=context,source_receipt=source_receipt,baseline_completed=baseline_completed,
            source_ref=source_ref,record=self._emit,first_arm_boundary=sample['clock'][0],scenario=scenario)
        self.arm_session=session
        try:
            command=session.prepare(sample,context=context,source_ref=source_ref)
            predicted_guard(sample,command['proposal'].q);self._arm_context(context)
            self._emit(dict(event='arm_positioning_transfer',evidence=copy.deepcopy(session.transfer)))
        except Exception as error:session.stop(error);raise

def make_probe_adapter(runtime, *args, **kwargs):
    spec = getattr(runtime, 'drive_pair', None)
    if spec is None:
        return HighConfigurationAdapter(*args, **kwargs)
    from _cr12_high_configuration_drive_pair import DrivePairAdapter
    return DrivePairAdapter(*args, drive_pair=spec, **kwargs)


class HighConfigurationRuntime(isolated.ProbeRuntime):
    def __init__(self,*,scenario,static_reuse=None,**kwargs):
        super().__init__(vref=np.zeros(6),selected_contract=__import__(__name__),**kwargs)
        self.scenario=scenario;self.previous=None;self.previous_receipt=None;self.plan=None
        self.route_baseline=None;self.route_start=None;self.stop_baseline=None;self.route_submitted=0
        self.route_complete=False;self.session=None;self.last_target=None;self.first_admission=None
        self.prefix_feedback=0;self.decel_feedback=0;self.hold_feedback=0
        self.receipt=None;self.source_ref=None;self.expected_physics=None
        self.last_acceleration=None
        from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
        self.static_reuse=static_reuse or FrozenScenarioReuse(run_id=CANDIDATE,role='CPU_FIXTURE',frozen_sources=scenario.identity())
    def _physics_limits(self):return LIMITS
    def capture_context(self):
        self._guard();a=self.backend
        return dict(owner=copy.deepcopy(self._seq_owner),identity=copy.deepcopy(self.identity),clock=self.clock(),
            view_identity=dict(simulation_view_id=hex(id(self.sim_view)),articulation_view_id=hex(id(a.articulation)),rigid_view_id=hex(id(a.raw_carrier))))
    def emit(self,row):
        event=row.get('event','')
        if event in ('mounted_native_getter','mounted_native_call','mounted_native_return','mounted_initial_native_state',
                     'mounted_contact_sample','actual_read'):return None
        if event=='mounted_native_sample' and not row.get('n28_source'):return None
        return self._journal(plain(dict(row,profile=CANDIDATE,case_id=CASE,run_role=CASE)))
    def _scope(self,s,current_ref):
        if self.route_start is None or s['clock'][0]<=self.route_start:return None
        return dict(policy_version=accel.VERSION,profile=self.scenario.profile,attempt_id=CANDIDATE,
            row=s['clock'][0]-self.route_start,phase='ARM_POSITIONING' if self.session else 'PARK' if self.route_submitted==self.plan['metrics']['submissions'] else 'MOVE',
            execution_phase='ARM_POSITIONING' if self.session else 'PARK' if self.route_submitted==self.plan['metrics']['submissions'] else 'MOVE',
            baseline_clock=list(self.route_baseline['clock']),admission_ref=self.first_admission,
            expected_articulation_identity=s['identity'],expected_carrier_identity=s['carrier']['identity'],
            raw_refs=dict(previous=self.source_ref,current=current_ref),
            robot_id=1,task_id=29,actual_scene=self.scenario.identity())
    def _accel(self,row):
        receipt=self.emit(dict(event='n28_acceleration',observation=row))
        self.last_acceleration=receipt
    def callback(self,demo,dt,original_target):
        with self.static_reuse.activate():return self._callback(demo,dt,original_target)
    def _callback(self,demo,dt,original_target):
        self._guard();self.protocol_callback_attempts+=1
        current=self._read('n28_boundary');self._current=current;self._phase=current['clock']['phase']
        initial=self.backend is None
        if initial:
            self.backend=self.backend_factory(self);self.backend.initialize()
            self.writer=TranslationGuardWriter(self.backend.provider);sample=self.writer.initial
            self.backend.start_controller(sample);self.last_target=sample['carrier']['pose'].copy()
            self.initialization_boundary_reached=True;self._initial_post=int(sample['clock'][0])
            self.emit(dict(event='n28_initialized',sample=sample,parameters=self.backend.parameter_admission,identity=self.backend.identity))
        else:sample=self.backend.provider.read()
        self.sync_count+=1;self.last_sample=sample
        sequence=self.emit(dict(event='mounted_native_sample',n28_source=True,sample=sample,session_commits=None if self.session is None else self.session.commits))
        ref=dict(event='mounted_native_sample',journal_sequence=sequence,clock=list(sample['clock']),robot_id=1,task_id=29)
        scope=self._scope(sample,ref)
        if not initial:self.writer.check_next(sample,self.last_target,no_submission=self.plan is None or sample['clock'][0]-self.route_start>self.plan['metrics']['submissions'],
            acceleration_policy=accel.STOP_ON_MODEL_BUDGET if scope is None else accel.RECORD_MODEL_BUDGET_EVENT,
            acceleration_scope=scope,acceleration_sink=self._accel if scope else None,root_linear_fd_revision=for_scenario(self.scenario))
        a=self.backend
        targets=a.capture_drive_targets(sample) if self.session is None else a.capture_arm_targets(sample)
        contacts=a.read_contacts();geometry=self.geometry_check(sample)
        if geometry['status']!='PASS':raise ReferenceFailure('MOUNTED_GEOMETRY_FAILURE',str(geometry))
        row=None if self.plan is None else sample['clock'][0]-self.route_start
        if self.plan is not None and row==self.plan['metrics']['submissions']:self.stop_baseline=copy.deepcopy(sample)
        route_row=row if row is not None and 1<=row<=self.plan['metrics']['measurements'] else None
        # At route row0 admission is still based on the initial station, not endpoint.
        checked=validate_slot_source(sample,self.previous,robot_id=1,phase='ARM_POSITIONING' if self.session else 'MOVE' if self.plan is None or row<=self.plan['metrics']['submissions'] else 'PARK',
            plan=self.plan if row and row>0 else None,route_baseline=self.route_baseline,route_row=route_row,stop_baseline=self.stop_baseline,
            session=self.session,drive_targets=targets,joint_ids=a.provider.joint_ids,acceleration_scope=scope,scenario=self.scenario)
        require(checked['passed'],str(checked['failures']))
        self.receipt=dict(clock=list(sample['clock']),identity=copy.deepcopy(sample['identity']),phase='OUTSIDE_STEP',pending=0,
            owner_token=self._seq_owner['owner_token'],checks=sorted(source_contract.REQUIRED_SOURCE_CHECKS))
        if self.session is not None and self.session.pending is not None:
            self.session.observe(sample,context=self.capture_context(),source_ref=ref)
        phase='INIT' if self.plan is None else 'ROUTE' if row<=self.plan['metrics']['submissions'] else 'ARRIVAL_OBSERVE' if row<=self.plan['metrics']['measurements'] else self.session.experiment_phase
        self.emit(dict(event='n28_boundary',clock=list(sample['clock']),phase=phase,route_row=row,q=sample['q'],dq=sample['dq'],
            root_pose=sample['root_pose'],link_2=sample['body_poses']['link_2'],link_3=sample['body_poses']['link_3'],body_velocities=sample['body_com_velocity_w'],
            source_ref=ref,target_readbacks={k:targets[k]['packet'] for k in ('position','velocity')},
            last_committed=None if self.session is None else self.session.last_committed,local_feedback=0 if self.session is None else self.session.feedback_count,
            checks=checked,geometry=geometry,contact_max={k:v.get('max_forbidden_pair_force_n') for k,v in contacts.get('bodies',{}).items()},optional=self._optional()))
        if self.diagnostic:
            self.diagnostic.observe_boundary(self,plain(dict(event='n28_diagnostic',clock=list(sample['clock']),phase=phase,source_ref=ref,q=sample['q'],dq=sample['dq'])))
        self.protocol_callbacks+=1
        if self.plan is None and self.previous is not None:
            plan=planar.compile_trajectory(sample,profile=self.scenario.profile,robot_id=1,task_id=29,first_route=True,scenario=self.scenario,planning_policy=self.scenario.planning_policy)
            admission=planar.admission_metrics(self.previous,sample,previous_receipt=self.previous_receipt,current_receipt=self.receipt,plan=plan)
            require(admission['passed'],str(admission))
            self.plan=plan;self.route_baseline=copy.deepcopy(sample);self.route_start=int(sample['clock'][0]);self._initial_post=self.route_start
            self.expected_physics=self.route_start+plan['metrics']['measurements']+PREFIX_STEPS+360+1
            require(self.expected_physics<=5000,'Compiled finite experiment exceeds authorized Physics')
            sequence=self.emit(dict(event='task_station_planar_admission',clock=list(sample['clock']),evidence=admission))
            self.first_admission=dict(event='task_station_planar_admission',journal_sequence=sequence)
            self.emit(dict(event='n28_route_begin',clock=list(sample['clock']),plan=plan,admission=admission,expected_physics=self.expected_physics))
        if self.plan is not None and sample['clock'][0]-self.route_start==self.plan['metrics']['measurements'] and self.session is None:
            self.route_complete=True
            request=self.scenario.make_request(a.model,CANDIDATE,1,29)
            a.begin_probe_arm(sample,request=request,context=self.capture_context(),source_receipt=self.receipt,
                baseline_completed=self.route_start,source_ref=ref,predicted_guard=self.prediction_check,scenario=self.scenario)
            self.session=a.arm_session
            self.emit(dict(event='n28_takeover',clock=list(sample['clock']),reference=self.session.segment.record(),transfer=self.session.transfer))
        if self.session is not None:
            n=self.session.feedback_count
            self.prefix_feedback=min(n,PREFIX_STEPS);self.decel_feedback=max(0,min(n-PREFIX_STEPS,120));self.hold_feedback=max(0,n-PREFIX_STEPS-120)
            if n==PREFIX_STEPS and self.session.deceleration is None:
                self.session.begin_deceleration(sample,self.capture_context())
                if getattr(self,'drive_pair',None) is not None:
                    a.write_experimental_max_forces_once(self, sample, targets, ref)
            if n==PREFIX_STEPS+360:self.completed=360;self.seal();return
            tx=a.submit_arm(sample,context=self.capture_context(),source_ref=ref,predicted_guard=self.prediction_check)
            self.active=dict(position=tx['model_q'],velocity=tx['model_dq'],commit_clock=list(sample['clock']),generation=tx['generation_after'])
        if self.plan is not None and self.route_submitted<self.plan['metrics']['submissions']:
            target=np.array([self.plan['targets_xyzw'][self.route_submitted]],np.float32);ids=np.array([0],np.uint32)
            a.submit_carrier_target(target,ids);self.last_target=self.plan['C'][self.route_submitted].copy();self.route_submitted+=1
        self.previous=copy.deepcopy(sample);self.previous_receipt=copy.deepcopy(self.receipt);self.source_ref=ref
    def summary(self):
        result=SequentialLegacyRuntime.summary(self)
        result.update(case_id=CASE,run_role=CASE,profile=CANDIDATE,status=PASS if self.completed==360 and not self.first_failure else 'HIGH_CONFIGURATION_NOT_REACHED' if self.prefix_feedback<PREFIX_STEPS else 'EXPERIMENT_FIRST_FAILURE',
            route_targets=self.route_submitted,route_complete=self.route_complete,prefix_feedback=self.prefix_feedback,deceleration_feedback=self.decel_feedback,
            hold_feedback=self.hold_feedback,expected_physics=self.expected_physics,source_sync_count=self.sync_count,
            session=None if self.session is None else self.session.summary(),MRTA=False,Camera='NOT_APPLICABLE',joint_state_writes=0,
            diagnostic=None if self.diagnostic is None else self.diagnostic.summary())
        result['static_scenario_reuse']=self.static_reuse.summary()
        return result

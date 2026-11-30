"""One-pass M2 review: authenticated bytes, physical ownership and semantics.

The execution process never calls this module. Source-sized state is bounded by
two adjacent boundaries; task/block indices are compact and explicitly counted.
"""
from __future__ import annotations
import copy
import hashlib
import json
from collections import deque
from types import SimpleNamespace
from pathlib import Path
import numpy as np
import _cr12_multi_robot_profile as profile
import _cr12_multi_robot_scene as scene
import _cr12_pose_control as pc
from _cr12_transport_envelope import DEFAULT_URDF,load_cr12_geometry
from _cr12_multi_robot_stream import review_stream
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_multi_robot_numeric_review import NumericSourceSink
from _cr12_multi_robot_handoff_review import HandoffReviewSink
from _cr12_compact_evidence import EvidenceIntegrityError


def require(value,message):
    if not value:raise EvidenceIntegrityError('M2 physical owner: '+message)


class PhysicalOwnerSink:
    def __init__(self,*,contract=profile):
        self.contract=contract
        self.scenario=contract.load_scenario() if hasattr(contract,'load_scenario') else None
        self.M=2 if self.scenario is None else self.scenario.robot_count
        self.limits=contract.LIMITS
        self.pre=self.post=0;self.pre_time=self.post_time=0.;self.play=0
        self.owner=None;self.handoff=None;self.entries=self.exits=0
        self.creates=self.views=self.tensor_starts=self.source_boundaries=0
        self.last_source=None;self.last_geometry=None;self.sealed_at=None;self.probe=None
        self.stopped=False;self.stop_requested=False;self.failure=None;self.errors=[];self.verified=False
        self.scene_verified=False;self.configuration=None;self.active={};self.Ak=None;self.final=False
        self.arm_intents={};self.carrier_pending={};self.carrier_counts=[0]*self.M;self.arm_counts=[0]*self.M
        self.source_create=None;self.stage_identity=None;self.guard_view=None;self.tail_feedback=0
        self.forbidden=[];self.event_counts={};self.handoff_count=0;self.thread_ids=set();self.last_exit=None
        self.last_sequence=0;self.camera_release=None
        self.boundary_tail=deque(maxlen=256)

    def consume(self,row,ref):
        self.event_counts[row.get('event')]=self.event_counts.get(row.get('event'),0)+1
        if row.get('event') in ('physics_pre','physics_post','sequential_legacy_entry','sequential_legacy_exit',
            'm2_camera_owner_wait','m2_source_boundary','m2_interval','m2_block_begin','m2_block_complete',
            'm2_handoff_enter','m2_handoff_exit','m2_failure','failure','probe_sealed',
            'sequential_stop_requested','source_STOPPED_cleanup'):
            # Bounded forensic projection from this same traversal. Never retain
            # copied native source arrays, geometry, or full probe payloads.
            keys=('event','clock','before_clock','after_clock','physics_step','physics_time',
                'accepted_sequence','owner_token','legacy_owner_token','legacy_accepted_sequence',
                'waited_seconds','completion_signal','owner_absent','lock_locked','legacy_busy','block_index')
            self.boundary_tail.append(dict(reference=copy.deepcopy(ref),
                **{k:copy.deepcopy(row[k]) for k in keys if k in row}))
        if self.errors:return
        try:
            require(ref['journal_sequence']>self.last_sequence,'Raw event order differs');self.last_sequence=ref['journal_sequence']
            self._consume(row)
        except Exception as error:
            self.errors.append(dict(event=row.get('event'),reference=copy.deepcopy(ref),type=type(error).__name__,message=str(error)))

    def _stamp(self,stamp):
        require(stamp['pre_count']==self.pre and stamp['post_count']==self.post
            and stamp['pending']==self.pre-self.post and stamp['play_generation']==1,'Physics counter/PLAY identity differs')
        require(abs(stamp['started_time_s']-self.pre_time)<=1e-12 and abs(stamp['completed_time_s']-self.post_time)<=1e-12,
            'Actual accumulated physics time differs')
        require(stamp['phase']==('OUTSIDE_STEP' if self.pre==self.post else 'BETWEEN_PRE_AND_POST'),'Physics phase differs')

    def _write_scope(self,row,*,context=None):
        require(self.sealed_at is None and not self.final and self.Ak is not None,'Control target after seal/terminal or without Ak')
        r=row['robot_id'];owner=self.handoff or self.owner
        require(owner is not None and row.get('legacy_owner_token')==owner['owner_token']
            and self.pre==self.post and self.last_geometry==[self.post,self.post_time],
            'Target lacks current original/same-boundary owner and common candidate check')
        if r in self.active:
            if 'binding' in row:require(row['binding']==self.active[r],'Carrier uses foreign/retired binding')
        else:
            require(context is not None,'Unbound task cannot submit carrier target')
            scope=context.get('maintenance_scope',{})
            require(scope.get('robot_id')==r and scope.get('reference_sha256')
                and scope.get('view_identity')==context['view_identity']
                and scope.get('Ak_identity',{}).get('object_id')==self.Ak
                and scope['Ak_identity'].get('physics_step')==self.post,'Idle lacks exact current device/Ak/reference scope')
        if context is not None:
            require(context['owner']==owner,'Control intent owner identity differs')
            self._stamp(context['clock'])

    def _consume(self,row):
        event=row['event']
        if event=='carrier_scene_configuration':
            from _cr12_mounted_transfer_scene import validate_mounted_geometry
            config=row['configuration'];require(config['observed']==self.contract.scene_contract()
                and config['admission_problems']==[],'Actual composed scene differs')
            robots=config['evidence']['robots'];require(len(robots)==self.M,'Two actual composed instances required')
            for r,robot in enumerate(robots):
                checked=validate_mounted_geometry(robot['evidence']['geometry'])
                require(checked['status']=='PASS','Independent composed geometry admission failed')
                require(robot['observed']==self.contract.scene_contract() and robot['admission_problems']==[],
                    'Per-instance scene readback differs')
            topology=config['evidence']['topology'];observed=topology.get('observed',topology)
            require(len(observed['rigid_bodies'])==8*self.M and len(observed['joints'])==7*self.M
                and len(observed['collisions'])==11*self.M+1+int(getattr(self.scenario,'layout_b_workpiece',False))
                and len(observed['articulations'])==self.M
                and observed['physics_scenes']==[scene.SCENE_PATH] and not any(observed['filtered_pairs'].values()),
                'Shared actual Stage topology/filtering differs')
            self.configuration=config;self.scene_verified=True
        elif event=='source_stage_identity':
            require(self.stage_identity is None,'Stage identity replaced');self.stage_identity=row['identity']
        elif event=='source_create_return':self.creates+=1;require(self.creates==1,'Source create repeated')
        elif event=='simulation_view_create_attempt':
            self.views+=1;require(self.views==1 and row['source_frontend']==row['selected_frontend']=='numpy','View factory differs')
        elif event=='source_tensor_start_return':
            self.tensor_starts+=1;require(self.tensor_starts==1 and row['before_clock']==row['after_clock'],'Tensor init repeated/crossed physics')
        elif event=='play_armed':
            self.play+=1;require(self.play==1 and row['generation']==1 and row['counters']=={'pre':0,'post':0},'Extra/reset PLAY')
        elif event in ('physics_pre','physics_post'):
            require(self.play==1 and not self.stopped,'Physics outside sole PLAY')
            require(abs(row['callback_dt_s']-self.contract.H)<=1e-12,'Native physics dt changed')
            if event=='physics_pre':
                require(self.pre==self.post,'Unpaired physics pre');self.pre+=1;self.pre_time+=float(row['callback_dt_s'])
            else:
                require(self.pre==self.post+1,'Unpaired physics post');self.post+=1;self.post_time+=float(row['callback_dt_s'])
            self._stamp(row['clock']);require(self.pre<=self.limits['total_physics'] and self.post<=self.limits['total_physics'],'Total physics bound exceeded')
            if self.sealed_at is not None:require(self.post-self.sealed_at<=4,'Drain bound exceeded')
        elif event=='sequential_legacy_entry':
            require(self.owner is None and self.handoff is None and self.entries==self.exits,'Overlapping original owner')
            self._stamp(row['clock']);require(self.pre==self.post,'Original owner is not at completed boundary')
            self.entries+=1;require(row['owner_token']==row['accepted_sequence']==self.entries==self.post
                and row['previous_exit_sequence']==self.exits,'Owner sequence lacks unique physical boundary')
            require(row['nonblocking_acquire'] is True and row['previous_owner_released'] is True,'Owner acquire/release differs')
            self.owner={k:v for k,v in row.items() if k not in ('event','profile','case_id','run_role','source_case_id',
                'original_r1_qualification','original_d1_qualification','journal_sequence','journal_identity',
                'legacy_owner_token','legacy_accepted_sequence')}
            self.thread_ids.add((row['python_thread_id'],row['native_thread_id']))
        elif event=='sequential_legacy_exit':
            require(self.owner is not None and row['owner_token']==self.owner['owner_token'],'Foreign/missing owner exit')
            self._stamp(row['clock']);require(row['clock']==self.owner['clock'],'Original owner crossed physics')
            for key in ('python_thread_id','native_thread_id'):require(row[key]==self.owner[key],'Owner thread changed during callback')
            require(row['owner_valid'] and row['physics_identity_unchanged'] and row['thread_identity_unchanged']
                and row['view_identity_unchanged'],'Original exit guard rejected')
            self.exits+=1;self.last_exit=copy.deepcopy(row);self.owner=None
        elif event=='m2_handoff_enter':
            owner=row['owner'];self._stamp(owner['clock'])
            require(self.owner is None and self.handoff is None and self.entries==self.exits==self.post
                and owner['scope_kind']=='SAME_BOUNDARY_HANDOFF' and owner['original_callback_exited'] is True
                and owner['owner_token']!=owner['accepted_sequence']==self.post,'Invalid handoff owner')
            self.handoff=copy.deepcopy(owner);self.handoff_count+=1
        elif event=='m2_handoff_exit':
            require(self.handoff==row['owner'],'Handoff owner changed');self._stamp(row['clock']);self.handoff=None
        elif event=='m2_source_boundary':
            require(self.owner is not None and self.sealed_at is None and row['clock']==[self.post,self.post_time],
                'Source outside current original physical owner')
            self.source_boundaries+=1;require(self.source_boundaries<=self.limits['source_acquisition'] and self.source_boundaries==self.post,
                'Source boundary missed/duplicated')
            self.last_source=list(row['clock'])
        elif event=='m2_common_geometry':
            require(row['clock']==self.last_source,'Candidate geometry does not bind current source');self.last_geometry=list(row['clock'])
        elif event=='m2_binding':
            r=row['robot_id'];require(r not in self.active,'Live binding replaced');self.active[r]=row['binding']
        elif event=='m2_block_begin':
            require(self.Ak is None,'New team admission before prior finalize');self.Ak=row['Ak_identity']
        elif event=='m2_block_complete':
            require(row['Ak_identity']==self.Ak,'Wrong team finalize admission');self.Ak=None;self.final=row['terminal']
        elif event=='m2_adapter_retired':
            require(row['robot_id'] in self.active,'Retirement without active binding');del self.active[row['robot_id']]
        elif event in ('native_position_proposal','native_position_commit','native_position_failed_write'):
            owner=self.handoff or self.owner
            r=row['robot_id']
            require(getattr(self.contract,'formal_force',False) and owner is not None and self.sealed_at is None
                and not self.final and row['legacy_owner_token']==owner['owner_token']
                and self.pre==self.post==row['step'] and self.last_source==row['source_ref']['clock']
                and row['owner'][1:]==[r,self.active[r]['capture_id'] if r in self.active else None],
                'Native target lost current physical owner, source or capture')
            if event=='native_position_proposal' and row['session_command_id'] is not None:
                self.arm_counts[r]+=1
                require(self.arm_counts[r]==row['session_command_id']<=self.limits['joint_commands_each_robot'][r],
                    'Native session command identity or original command budget differs')
        elif event=='m2_carrier_target_before':
            self._write_scope(row);r=row['robot_id'];require(r not in self.carrier_pending,'Repeated pending carrier write')
            require(row['Ak_identity']==self.Ak and row['clock']==[self.post,self.post_time],'Carrier task/Ak clock differs')
            self.carrier_pending[r]=copy.deepcopy(row);self.carrier_counts[r]+=1
            caps=self.limits.get('carrier_targets_each_robot_by_id',[1945,1945])
            require(self.carrier_counts[r]<=caps[r] and sum(self.carrier_counts)<=self.limits['carrier_targets'],'Carrier per-robot/coupled bound exceeded')
        elif event in ('m2_carrier_target_return','m2_carrier_target_exception'):
            r=row['robot_id'];before=self.carrier_pending.pop(r,None);require(before is not None,'Carrier result lacks preceding attempt')
            for k in ('clock','target','indices','binding','Ak_identity','carrier_view_id'):
                require(row[k]==before[k],'Carrier transaction changed: '+k)
        elif event=='arm_positioning_intent':
            e=row['evidence'];self._write_scope(row,context=e['context']);self.arm_intents[row['robot_id']]=copy.deepcopy(e)
            self.arm_counts[row['robot_id']]+=1
            require(self.arm_counts[row['robot_id']]<=self.limits.get('joint_commands_each_robot',[4653,4653])[row['robot_id']],'Joint per-robot command bound exceeded')
        elif event=='arm_positioning_target_attempt':
            intent=self.arm_intents.get(row['robot_id']);require(intent is not None,'Joint setter has no admitted intent')
            self._write_scope(row,context=intent['context']);require(row['command_id']==intent['command_id'],'Joint command identity differs')
        elif event=='probe_sealed':
            require(self.sealed_at is None,'Repeated seal');self.sealed_at=self.post;self.probe=row['probe']
        elif event=='sequential_stop_requested':
            require(self.owner is None and self.handoff is None and row['actual_request_returned'] is True
                and row['issued_after_owner_release'] is True,'Stop lacks original owner release/return');self.stop_requested=True
        elif event=='source_STOPPED_cleanup':
            require(self.sealed_at is not None and row['owner_absent'] is True and row['before_clock']==row['after_clock'],
                'STOPPED cleanup crossed owner or physics');self.stopped=True
        elif event=='m2_camera_released':
            require(self.camera_release is None,'Camera release repeated');self.camera_release=copy.deepcopy(row['evidence'])
        elif event in ('failure','first_failure','probe_failure','m2_failure','sequential_deferred_failure'):
            if self.failure is None:self.failure=copy.deepcopy(row)
        elif event in ('sequential_legacy_rejected','operation_crossed_physics','source_STOPPED_cleanup_not_executed'):
            require(False,'Rejected ownership/cleanup contract: '+event)
        if event=='mounted_native_call':
            api=row.get('api','')
            if any(part in api for part in ('set_root','set_transforms','set_velocities','set_dof_positions','set_dof_velocities')):
                self.forbidden.append(copy.deepcopy(row));require(False,'Forbidden actual-state setter observed')

    def finish(self):
        if not self.errors:
            try:
                require(self.pre==self.post and self.owner is None and self.handoff is None,'Unpaired physics/owner at raw end')
                require(self.entries==self.exits,'Missing durable original callback exit')
                require(self.sealed_at is not None,'Missing physical seal')
            except Exception as error:self.errors.append(dict(type=type(error).__name__,message=str(error)))
        self.verified=not self.errors

    def summary(self):
        return dict(name='m2_physical_owner',verified=self.verified,errors=self.errors,physics=dict(pre=self.pre,post=self.post,
            time_s=self.post_time,sealed_at=self.sealed_at,drain=None if self.sealed_at is None else self.post-self.sealed_at),
            scene_verified=self.scene_verified,source_boundaries=self.source_boundaries,entries=self.entries,exits=self.exits,
            handoffs=self.handoff_count,thread_count=len(self.thread_ids),stop_requested=self.stop_requested,stopped=self.stopped,
            zero_forbidden_writes=not self.forbidden,carrier_counts=self.carrier_counts,joint_commands=self.arm_counts,
            camera_release=self.camera_release,first_runtime_failure=self.failure,
            complete=bool(self.verified and self.final and self.scene_verified and self.stopped and self.stop_requested
                and isinstance(self.camera_release,dict) and set(self.camera_release)=={str(r) for r in range(self.M)}
                and all(v.get('returned') is True for v in self.camera_release.values())
                and self.creates==self.views==self.tensor_starts==1),event_counts=self.event_counts,
            boundary_tail=list(self.boundary_tail),boundary_tail_capacity=256,
            retained_source_payloads=0,retained_owner_payloads=int(self.owner is not None)+int(self.handoff is not None))


class NativeAndNumericSink:
    def __init__(self,*,scenario=None,contract=profile):
        self.scenario=scenario;self.contract=contract
        self.context=None;self.preplay=None;self.numeric=None;self.provenance=None;self.errors=[];self.finished=False
        from _cr12_multi_robot_numeric_review import RouteMotionDiagnostics
        self.motion=RouteMotionDiagnostics(scenario) if scenario is not None and scenario.planning_policy is not None else None
    def consume(self,row,ref):
        if self.motion is not None:self.motion.consume(row,ref)
        if self.errors:return
        try:
            if row['event']=='m2_preplay_composed':self.preplay=copy.deepcopy(row['evidence'])
            if row['event']=='m2_native_context':
                require(self.context is None,'Native context replaced')
                model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF);geometry=load_cr12_geometry()
                robots=[]
                for r,value in enumerate(row['robots']):
                    c=copy.deepcopy(value);c['model']=model;c['envelope_geometry']=geometry
                    c['configuration']=SimpleNamespace(**c['configuration']);robots.append(c)
                self.context=dict(robots=robots)
                if self.scenario is not None:
                    require(row.get('scenario')==self.scenario.identity(),'Native context scenario identity differs')
                    self.context['scenario']=copy.deepcopy(row['scenario'])
                    for robot in robots:
                        robot['scenario']=copy.deepcopy(row['scenario'])
                        if getattr(self.scenario,'layout_b_workpiece',False):
                            robot['static_obstacle_paths']=(self.scenario.fixture_manifest()['workpiece']['prim_path']+'/Mesh',)
                from _cr12_authored_collision_refinement import restore_context
                for robot in robots:restore_context(robot)
                if getattr(self.contract,'standard_servo',False):
                    from review_cr12_formal_servo import FormalNumeric
                    self.numeric=FormalNumeric(self.context,scenario=self.scenario,
                        force_config=self.contract.servo_settings if getattr(self.contract,'formal_force',False) else None,
                        startup_linear_budget=getattr(self.contract,'startup_linear_budget',None),
                        preplay=self.preplay)
                else:
                    self.numeric=NumericSourceSink(self.context,preplay=self.preplay,scenario=self.scenario,
                        geometry_evidence=getattr(self.contract,'geometry_evidence',None))
                from _cr12_multi_robot_provenance_review import NativeProvenanceSink
                self.provenance=NativeProvenanceSink(self.context,scenario=self.scenario,source_limit=self.contract.SOURCE_LIMIT,
                    target_getter_limits=self.contract.LIMITS.get('joint_target_getters_each_kind_by_id',(10337,10337)),
                    target_getter_total=self.contract.LIMITS['joint_target_getters_total'])
            if self.numeric is not None:self.numeric.consume(row,ref)
            if self.provenance is not None:self.provenance.consume(row,ref)
        except Exception as error:self.errors.append(dict(event=row.get('event'),reference=ref,type=type(error).__name__,message=str(error)))
    def finish(self):
        self.finished=True
        if self.numeric is not None:self.numeric.finish()
        if self.provenance is not None:self.provenance.finish()
    def summary(self):
        numeric=None if self.numeric is None else self.numeric.summary()
        provenance=None if self.provenance is None else self.provenance.summary()
        return dict(name='m2_native_and_numeric',verified=bool(self.finished and not self.errors
            and (numeric is None or numeric.get('verified') is True) and (provenance is None or provenance.get('verified') is True)),
            complete=bool(numeric and numeric.get('complete') is True and provenance and provenance.get('complete') is True),
            errors=self.errors,numeric=numeric,provenance=provenance,context_initialized=self.context is not None,
            **({} if self.motion is None else dict(route_motion_diagnostics=self.motion.summary())))


def review_attempt_raw(path,**kwargs):
    from _cr12_frozen_scenario_reuse import FrozenScenarioReuse
    preflight=Path(path).parent/'preflight.json'
    try:frozen=json.loads(preflight.read_text(encoding='utf8')) if preflight.is_file() else {}
    except (ValueError,UnicodeError):return _review_attempt_raw(path,**kwargs)
    if frozen.get('profile',{}).get('scenario',{}).get('scope')!='PROBE_ONLY' and 'representative' not in frozen:
        return _review_attempt_raw(path,**kwargs)
    context=FrozenScenarioReuse.from_frozen(frozen,run_id=str(Path(path).parent),role='INDEPENDENT_REVIEWER')
    with context.activate():result=_review_attempt_raw(path,**kwargs)
    result['frozen_scenario_reuse']=context.summary()
    return result


def _review_attempt_raw(path,*,identity,expected_prefixes=(),require_handoff=False,expected_administrative_budget=None,
        expected_wait_policy=None):
    scenario=None;contract=profile;evaluation=None;closeout_contract=None
    from _cr12_failure_closeout_contract import validate_wait_policy
    if expected_wait_policy is not None and (not isinstance(expected_wait_policy,dict)
            or set(expected_wait_policy)!={'wait_policy','normal_watchdog_s'}):
        raise ValueError('External wait policy must be the exact two-field identity')
    selected_wait_policy=validate_wait_policy(**(expected_wait_policy or {}))
    record=None;natural_surface=False
    from _cr12_shared_task_scenario import PROFILES
    if identity.get('profile') in PROFILES:
        if identity['profile']=='cr12_task_station_lifecycle_m2n4_shared_eval_v1':
            import _cr12_shared_eval_profile as contract
        else:
            from _cr12_demo_spec import selected_contract
            contract=selected_contract(identity['profile'])
        from _cr12_shared_evaluation_stream import SharedEvaluationSink
        # Never select a new disposition merely from today's demo default.
        from _cr12_shared_task_scenario import load_scenario,scenario_from_identity
        from _cr12_demo_spec import PROFILE as DEMO_PROFILE
        scenario=(load_scenario(profile=identity['profile'],planning_policy=contract.PLANNING_POLICY)
            if identity['profile']==DEMO_PROFILE else contract.load_scenario())
        preflight=Path(path).parent/'preflight.json';binding=None
        if preflight.is_file():
            data=preflight.read_bytes()
            try:
                record=json.loads(data)
                closeout_contract=record.get('closeout_contract')
                binding=dict(path=preflight.name,sha256=hashlib.sha256(data).hexdigest(),
                    direct_input_sha256=record.get('direct_input_sha256'),request_sha256=record.get('request_sha256'))
            except (ValueError,UnicodeError) as error:
                binding=dict(path=preflight.name,sha256=hashlib.sha256(data).hexdigest(),parse_error=str(error))
        natural_surface=record is not None and 'surface_budget' in record and (record.get('surface_input','').startswith('s2a_') or record.get('execution_recovery')=='arm_deadline_v1')
        if natural_surface:
            from _cr12_m2_a_representative import contract_from_record
            contract=contract_from_record(record,offline_review=True)
            scenario=contract.scenario
        elif record is not None and record.get('profile',{}).get('scenario',{}).get('control_revision') is not None:
            from _cr12_demo_spec import contract_from_frozen
            contract=contract_from_frozen(record)
            scenario=contract.load_scenario()
        elif record is not None and identity['profile']==DEMO_PROFILE:
            scenario=scenario_from_identity(record['profile']['scenario'])
            # Same physical scene/limits, but scene identity follows recorded revision.
            class RecordedScenarioContract:
                def __init__(self,base,recorded):self.base=base;self.recorded=recorded
                def __getattr__(self,name):return getattr(self.base,name)
                def load_scenario(self):return self.recorded
                def scene_contract(self):
                    from _cr12_multi_robot_scene import scene_contract
                    return scene_contract(scenario=self.recorded)
            contract=RecordedScenarioContract(contract,scenario)
        evaluation=None if getattr(scenario,'probe_only',False) or (record and 'representative' in record) else SharedEvaluationSink(scenario,preflight_binding=binding)
    if record is not None:
        preflight_wait_policy=validate_wait_policy(record.get('wait_policy'),record.get('normal_watchdog_s'))
        if preflight_wait_policy!=selected_wait_policy:
            raise ValueError('Preflight normal wait policy differs from the external review selection')
        if preflight_wait_policy['wait_policy'] is not None and closeout_contract!='failed_closeout_v1':
            raise ValueError('Fixed-5s preflight lacks the explicit failed-closeout contract')
    physics=PhysicalOwnerSink(contract=contract);native=NativeAndNumericSink(scenario=scenario,contract=contract)
    business=BusinessCameraSink(require_complete=False,scenario=scenario,
        method=getattr(contract,'METHOD','nearest'),solver_seed=getattr(contract,'SOLVER_SEED',None),
        initial_task_ids=getattr(contract,'settings',{}).get('initial_task_ids'),
        followup_task_ids=getattr(contract,'settings',{}).get('followup_task_ids'))
    if closeout_contract=='failed_closeout_v1' and expected_administrative_budget is None:
        raise ValueError('Failed-closeout review requires the actual command/entry administrative budget binding')
    handoff=HandoffReviewSink(required=require_handoff,closeout_contract=closeout_contract,
        expected_administrative_budget=expected_administrative_budget,expected_wait_policy=expected_wait_policy,scenario=scenario,contract=contract)
    sinks=(physics,native,business,handoff)+(() if evaluation is None else (evaluation,))
    representative = record is not None and 'representative' in record and not natural_surface
    if natural_surface:
        from _cr12_surface_delivery_review import SurfaceDeliveryReview
        sinks += (SurfaceDeliveryReview(Path(path).parent,contract),)
    if representative:
        from _cr12_m2_a_representative import RepresentativeEvidence
        if 'c1_experiment' in record:
            from _cr12_m2_b_c1_review import C1Evidence as RepresentativeEvidence
        elif 'stiffness_experiment' in record:
            from _cr12_r7_d1_k1_review import D1K1Evidence as RepresentativeEvidence
        elif 'drive_experiment' in record:
            from _cr12_r4_d1_review import D1Evidence as RepresentativeEvidence
        sinks += (RepresentativeEvidence(Path(path).parent),)
    transport=review_stream(path,identity=identity,sinks=sinks,expected_prefixes=expected_prefixes)
    p,n,b,h=transport['sinks'][:4];verified=transport['semantic_verified'] is True
    evaluation_save_error=None
    if evaluation is not None:
        try:evaluation.save(Path(path).parent)
        except BaseException as error:
            evaluation_save_error=dict(type=type(error).__name__,message=str(error),stage='EVALUATION_ARTIFACT_SAVE')
            verified=False
    complete=bool(verified and p['complete'] and n['complete'] and b['tasks']==[0,1,2,3]
        and (b['retirements']==5 and b['cancelled_requests']==1 and b['failed_pairs']==[(1,2)]
             and b['completed_tasks_by_robot']==[[0,1],[],[2,3]] and b['request_counts']==[2,1,2]
             if getattr(scenario,'execution_recovery',None) else b['retirements']==4) and b['terminal_acks']==1 and not b['failed_runtime']
        and (not (require_handoff or h['observed']) or h['complete']))
    surface_review=transport['sinks'][-1] if natural_surface else None
    if natural_surface:complete=bool(complete and surface_review['complete'])
    probe=getattr(scenario,'probe_only',False)
    if probe:
        # A bounded TIME_LIMIT closes the observed prefix, not all N task requests.
        complete=bool(verified and p['complete'] and (n.get('provenance') or {}).get('complete')
            and b['blocks']>0 and b['collector_commits']==b['blocks']
            and b['camera_initialized']==scenario.robot_count and b['retirements']==len(b['tasks'])
            and (b['probe_goal_complete'] if getattr(scenario,'probe_completion',None) is not None
                else b['terminal_acks']+b['horizon_acks']==1) and not b['failed_runtime']
            and p['first_runtime_failure'] is None
            and (not (require_handoff or h['observed']) or h['complete']))
    errors=list(transport['errors'])
    if evaluation_save_error is not None:errors.append(evaluation_save_error)
    for s in (p,n,b,h):errors.extend(s.get('errors',[]))
    if surface_review:errors.extend(surface_review['errors'])
    if evaluation is not None:errors.extend(evaluation.errors)
    for s in (n.get('numeric'),n.get('provenance')):
        if s and s.get('first_failure'):errors.append(s['first_failure'])
    sequential=dict(passed=p['verified'],entries=p['entries'],exits=p['exits'],handoffs=p['handoffs'],errors=p['errors'])
    layers=dict(RAW_PREFIX='PASS' if transport['integrity_verified'] else 'INCOMPLETE',
        INDEPENDENT_SEMANTICS='PASS' if complete else 'PREFIX_ONLY' if verified else 'INCOMPLETE',PHYSICAL_STOP='STOP_UNCONFIRMED')
    if probe:
        clean=b['verified'] and verified
        release=p['camera_release']
        released=isinstance(release,dict) and set(release)=={str(r) for r in range(scenario.robot_count)} and all(v.get('returned') is True for v in release.values())
        layers.update(SCENE='PASS' if p['scene_verified'] and (n.get('provenance') or {}).get('complete') else 'NOT_ESTABLISHED',
            CAMERA_INITIALIZATION='PASS' if clean and b['camera_initialized']==scenario.robot_count else 'NOT_ESTABLISHED',
            D12='PASS' if clean and b['blocks'] else 'NOT_OBSERVED' if b['blocks']==0 else 'FAILED',
            REWARD_COLLECTOR='PASS' if clean and b['blocks'] and b['collector_commits']==b['blocks'] else 'NOT_OBSERVED' if b['blocks']==0 else 'FAILED',
            TERMINAL='PASS' if clean and b['terminal_acks']+b['horizon_acks']==1 else 'NOT_OBSERVED',
            RUNTIME='FAILED' if b['failed_runtime'] or p['first_runtime_failure'] is not None else 'NO_RECORDED_FAILURE',
            CAMERA_RELEASE='PASS' if released else 'NOT_EXECUTED' if p['event_counts'].get('m2_camera_release_not_executed') else 'NOT_ESTABLISHED',
            RESOURCE_CLOSEOUT='PASS' if p['complete'] else 'NOT_ESTABLISHED',
            FORMAL_STATIC_FEASIBILITY='NOT_APPLICABLE_PROBE_ONLY')
        if scenario.scenario_id in ('cr12_layout_b_m3n50_first_requests_v1','cr12_layout_b_m3n50_reselected_first_requests_v1','cr12_layout_b_m3n50_controlled_first_requests_v1'):
            expected=[{t for rr,t in scenario._document['probe_requests'] if rr==r} for r in range(scenario.robot_count)]
            requests_closed=(clean and n['complete'] and b['retirements']==3
                and all(set(tasks)==want for tasks,want in zip(b['completed_tasks_by_robot'],expected)))
            layers.update(FIRST_REQUEST_EXECUTION='PASS' if requests_closed else 'NOT_ESTABLISHED',
                N50_EPISODE='SUCCESS' if len(b['tasks'])==scenario.task_count else 'INCOMPLETE')
        if getattr(scenario,'probe_completion',None) is not None:
            layers['FINITE_PROBE_GOAL']='PASS' if clean and b['probe_goal_complete'] else 'NOT_ESTABLISHED'
    return dict(schema='cr12_m2_all_event_independent_review_v1',verified=verified,complete=complete,
        surface_delivery=surface_review,representative=transport['sinks'][-1] if representative else None,
        review_scope='REPRESENTATIVE_NATIVE_ONLY' if representative else ('CONTROLLED_FIRST_REQUESTS_PROBE' if getattr(scenario,'probe_completion',None) is not None
            else 'BOUNDED_PROBE_PREFIX') if probe else 'FULL_TASK_DEMO',
        scene_verified=bool(p['scene_verified'] and (n.get('provenance') or {}).get('complete')),
        zero_forbidden_writes=bool(p['verified'] and p['zero_forbidden_writes']),errors=errors,transport=transport,
        sequential_legacy=sequential,sequential_failure_prefix=dict(prefix_verified=p['verified'],last_source_boundary=p['source_boundaries']),
        native=n,business=b,physics=p,handoff=h,physical_decision_obtained=complete,
        evaluation=None if evaluation is None else evaluation.summary(),
        layers=layers)

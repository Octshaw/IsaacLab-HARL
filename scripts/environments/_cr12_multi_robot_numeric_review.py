"""Bounded, independent M2 numeric replay of ordered copied journal records.

Only two adjacent source pairs, current routes and outstanding commands are
retained. This reader creates no native objects and grants no write authority.
"""
from __future__ import annotations
from pathlib import Path
import copy
import math
from types import SimpleNamespace
import numpy as np
import _cr12_pose_control as pc
import _cr12_mobile_native as native
import _cr12_task_station_planar_contract as planar
import _cr12_multi_robot_scene as scene
from _cr12_multi_robot_fixture import PROFILE,validate_request,paths
from _cr12_mounted_numpy_adapter import CONTACT_LIMIT_N
from _cr12_asset_math import BODY_NAMES
from _cr12_multi_robot_control import validate_slot_source,MAX_COMMANDS
from _cr12_arm_positioning_session import numeric_state,plain,digest
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_demo_reference import make_reference,make_monitor
from _cr12_reselected_control import ActualStartReference,propose as controlled_propose,enabled as controlled_enabled
from _cr12_demo_spec import positioning_limit,request_limit,motion_for
from _cr12_task_station_planar_handoff import numpy_dls_actual
from _cr12_single_view_capture import check_arrived_hold
from _cr12_native_time import NATIVE_DT


def require(value,message):
    if not value:raise ValueError(message)


def same(left,right):return plain(left)==plain(right)


def source_copy(value):
    sample=copy.deepcopy(value)
    for key in ('q','dq','jacobian','com_local','root_pose','root_com_velocity_w',
            'root_link_velocity_w','body_com_velocity_w','body_link_velocity_w'):
        sample[key]=np.array(sample[key],dtype=np.float64,order='C',copy=True)
    sample['body_poses']={k:np.asarray(v,dtype=float) for k,v in sample['body_poses'].items()}
    for key in ('pose','pose_xyzw','link_velocity_w','com_velocity_w'):
        if key in sample['carrier']:sample['carrier'][key]=np.asarray(sample['carrier'][key],dtype=float)
    return sample


class SpatialNumericChecks:
    """Pure metric receiver for the unchanged original spatial-check method.

    No RootMotionWriter is fabricated: that method uses only this explicitly
    initialized model/layout, its metric receiver and its numeric counters.
    """
    def __init__(self,model):
        self.provider=SimpleNamespace(model=model,layout='carrier_floating')
        self.check_counts={k:0 for k in ('identity','root_body','fk','jacobian','instantaneous_twist')}
        self.maxima={}
    def _metric(self,name,value,threshold):
        native.RootMotionWriter._metric(self,name,value,threshold)
    def check(self,sample):
        native.RootMotionWriter._check_spatial(self,sample)


def review_direct_packets(plan, source, profile):
    """Independent translation differences of the recorded setter payload at both origins."""
    import hashlib
    packets = np.asarray(plan['targets_xyzw'], dtype=np.float32)
    metrics = plan['metrics']
    require(hashlib.sha256(packets.tobytes()).hexdigest() == metrics['target_sha256'], 'Carrier packet digest differs')
    require(np.array_equal(packets[0], source['carrier']['pose_xyzw']), 'Carrier first packet/source differs')
    mount = pc.inverse_pose(planar._xyzw(packets[0])) @ source['body_poses']['agv']
    require(np.allclose(mount, plan['M0'], rtol=0, atol=1e-12), 'Carrier mount/source differs')
    xyz = packets[:, :3].astype(float)
    quat = packets[:, 3:].astype(float)
    quat /= np.linalg.norm(quat, axis=1)[:, None]
    lever = mount[:3, 3]
    cross = np.cross(quat[:, :3], lever)
    agv = xyz + lever + 2*(quat[:, 3:] * cross + np.cross(quat[:, :3], cross))
    peaks = []
    for name, positions in (('carrier', xyz), ('agv', agv)):
        speeds = np.diff(positions, prepend=positions[:1], axis=0)/NATIVE_DT
        accel = np.diff(speeds, prepend=speeds[:1], axis=0)/NATIVE_DT
        peak = float(np.max(np.linalg.norm(accel, axis=1)))
        require(math.isclose(peak, metrics['float32_metrics'][name]['linear_acceleration'],
                             abs_tol=1e-9), 'Carrier decoded acceleration differs')
        peaks.extend((peak, metrics['carrier_input']['nominal'][name]['linear_acceleration']))
    demand = max(peaks)
    require(math.isclose(demand, metrics['carrier_input']['linear_d_mps2'], abs_tol=1e-9)
            and demand <= profile['input_linear_acceleration_m_s2'] + 1e-9, 'Carrier D demand differs')


class RouteMotionDiagnostics:
    """Small offline reductions of copied source; never a runtime receipt.

    This observer also sees a final acquired source which the writer rejected.
    Its separate acceptance counters must not turn those calculations into
    runtime-executed checks. Native provenance remains the other sink's job.
    """
    def __init__(self,scenario):
        self.M=scenario.robot_count;self.robots=range(self.M)
        self.scenario=scenario;self.previous=[None]*self.M;self.active=[None]*self.M
        self.routes=[];self.errors=0;self.first_error=None

    def consume(self,row,ref):
        try:self._consume(row,ref)
        except Exception as error:
            self.errors+=1
            if self.first_error is None:self.first_error=dict(event=row.get('event'),reference=copy.deepcopy(ref),
                type=type(error).__name__,message=str(error))

    @staticmethod
    def _source(sample):
        result=dict(clock=list(sample['clock']),identity=copy.deepcopy(sample['identity']),
            carrier_identity=copy.deepcopy(sample['carrier']['identity']))
        for name,value in (('root',sample['root_pose']),('agv',sample['body_poses']['agv']),
                ('carrier',sample['carrier']['pose']),('velocity',sample['root_link_velocity_w'])):
            result[name]=np.array(value,dtype=float,copy=True)
            if result[name].shape!=((6,) if name=='velocity' else (4,4)) or not np.isfinite(result[name]).all():
                raise ValueError('Invalid shape/nonfinite diagnostic source '+name)
        return result

    def _consume(self,row,ref):
        event=row.get('event');r=row.get('robot_id')
        if event=='m2_route_begin':
            plan=row['plan'];m=plan['metrics'];targets=np.asarray(plan['targets_xyzw'],dtype=float)
            state=dict(robot_id=r,task_id=row['task_id'],baseline_clock=list(row['clock']),
                N=plan['route_steps'],target_count=plan['target_count'],measurement_count=m['measurements'],
                route_reference=copy.deepcopy(ref),distance_m=m.get('distance_m'),duration_s=m.get('duration_s'),
                delta_yaw_rad=plan.get('delta_yaw_rad'),frozen_M0=plain(plan['M0']),
                planning_policy=copy.deepcopy(plan.get('planning_policy')),route_cap=plan.get('route_cap'),
                frozen_M0_lever_m=float(np.linalg.norm(np.asarray(plan['M0'])[:3,3])),
                submitted=0,returned=0,accepted_consumptions=0,observed_sources=0,accepted_sources=0,
                observed_speed_peak=None,active_speed_peak=None,accepted_speed_peak=None,phase_accepted_counts={},
                active_intervals=0,premises_pass=0,premises_fail=0,premises_unknown=0,
                outside_active_sources=0,premise_maxima={},premise_limits={},premise_min_margins={},
                first_premise_failure=None,last_observed=None)
            if 'point_to_point' in plan:
                state.update(waypoints=plan['point_to_point']['waypoints'],selection=plan['point_to_point']['selection'],
                    observed_agv_path_m=0.,observed_transport_time_s=0.)
            self.routes.append(state)
            self.active[r]=dict(report=state,targets=targets,M0=np.asarray(plan['M0'],dtype=float),last=None,pending=None)
        elif event=='m2_source_boundary':
            for robot,sample in enumerate(row['samples']):
                current=self._source(sample);old=self.previous[robot];active=self.active[robot]
                if active is not None:self._observe(active,old,current,ref)
                self.previous[robot]=current
        elif r in self.robots and self.active[r] is not None:
            active=self.active[r];report=active['report']
            if event=='m2_carrier_target_before':
                report['submitted']+=1
                active['pending']=dict(index=row['target_index'],clock=list(row['clock']),returned=False,
                    target=np.asarray(row['target'],dtype=np.float32))
            elif event=='m2_carrier_target_return':
                report['returned']+=int(row.get('returned') is not False)
                pending=active['pending']
                if pending is not None and row['target_index']==pending['index'] and list(row['clock'])==pending['clock']:
                    pending['returned']=row.get('returned') is not False
            elif event=='m2_slot_source':
                last=active['last']
                if last is None or last['clock']!=list(row['clock']):
                    raise ValueError('Accepted slot lacks its current diagnostic copied source')
                if last['runtime_source_accepted']:raise ValueError('Repeated diagnostic acceptance')
                last['runtime_source_accepted']=True;last['runtime_phase']=row['phase']
                last['runtime_later_checks_executed']='SOURCE_RECEIPT_REPORTED_SEPARATE_REVIEW'
                report['accepted_sources']+=1
                phase=row['phase'];report['phase_accepted_counts'][phase]=report['phase_accepted_counts'].get(phase,0)+1
                if last['scope']=='ACTIVE_TARGET_CONSUMPTION':report['accepted_consumptions']+=1
                for key in ('observed_speed_peak','active_speed_peak'):
                    if report[key] is not None and report[key]['clock']==last['clock']:report[key]=copy.deepcopy(last)
                self._peak(report,'accepted_speed_peak',last)

    @staticmethod
    def _peak(report,key,observation):
        previous=report[key]
        if previous is None or observation['speed_mps']>previous['speed_mps']:
            report[key]=observation

    def _observe(self,active,previous,current,ref):
        report=active['report'];local=current['clock'][0]-report['baseline_clock'][0]
        if local<1:return
        scope='ACTIVE_TARGET_CONSUMPTION' if local<=report['target_count'] else 'OUTSIDE_ACTIVE_CONSUMPTION'
        if scope=='ACTIVE_TARGET_CONSUMPTION' and previous is not None and 'observed_agv_path_m' in report:
            report['observed_agv_path_m']+=float(np.linalg.norm(current['agv'][:2,3]-previous['agv'][:2,3]))
            report['observed_transport_time_s']+=float(current['clock'][1]-previous['clock'][1])
        speed=float(np.linalg.norm(current['velocity'][:3]))
        from _cr12_speed_integration import work_for
        work=work_for(self.scenario,report['robot_id'])
        speed_cap=work['carrier_actual_guard_m_s'] if work else native.THRESHOLDS['base_linear_speed_mps']
        limit=speed_cap+native.THRESHOLDS['native_linear_velocity_resolution_mps']
        value=dict(clock=current['clock'],source_reference=copy.deepcopy(ref),route_row=local,
            speed_mps=speed,actual_limit_mps=limit,actual_margin_mps=limit-speed,scope=scope,
            runtime_source_accepted=False,runtime_phase='NOT_OBSERVED_AT_THIS_BOUNDARY',
            runtime_later_checks_executed='UNKNOWN',offline_recomputation_only=True)
        active['last']=value;report['last_observed']=value;report['observed_sources']+=1
        self._peak(report,'observed_speed_peak',value)
        if scope!='ACTIVE_TARGET_CONSUMPTION':
            value['premises_status']='NOT_APPLICABLE_OUTSIDE_ACTIVE_TARGET_CONSUMPTION'
            report['outside_active_sources']+=1;return
        report['active_intervals']+=1
        self._peak(report,'active_speed_peak',value)
        if previous is None or current['clock'][0]!=previous['clock'][0]+1 or abs(
                current['clock'][1]-previous['clock'][1]-NATIVE_DT)>1e-12:
            report['premises_unknown']+=1;value['premises_status']='UNKNOWN_NONADJACENT_SOURCE';return
        if current['identity']!=previous['identity'] or current['carrier_identity']!=previous['carrier_identity']:
            report['premises_unknown']+=1;value['premises_status']='UNKNOWN_CHANGED_IDENTITY';return
        pending=active['pending']
        associated=bool(pending is not None and pending['returned'] and pending['index']==local-1
            and pending['clock'][0]+1==current['clock'][0]
            and np.array_equal(pending['target'],np.asarray(active['targets'][local-1],np.float32)[None]))
        value['recorded_target_association']=associated
        if not associated:
            report['premises_unknown']+=1;value['premises_status']='UNKNOWN_TARGET_ASSOCIATION';return
        metrics={};M0=active['M0'];failures=[]
        def upper(name,actual,bound):
            actual=float(actual);metrics[name]=dict(value=actual,limit=bound,margin=bound-actual)
            report['premise_maxima'][name]=max(actual,report['premise_maxima'].get(name,0.))
            report['premise_limits'][name]=bound
            report['premise_min_margins'][name]=min(bound-actual,report['premise_min_margins'].get(name,bound))
            if not math.isfinite(actual) or actual>bound:failures.append(dict(gate=name,**metrics[name]))
        upper('frozen_M0_lever_m',np.linalg.norm(M0[:3,3]),.00051)
        for label,sample,index in (('previous',previous,max(0,local-2)),('current',current,local-1)):
            target=planar._xyzw(active['targets'][index])
            upper(label+'_root_AGV_m',pc.pose_error(sample['root'],sample['agv'])[0],1e-5)
            upper(label+'_frozen_M0_propagation_m',pc.pose_error(sample['agv'],sample['carrier']@M0)[0],50e-6)
            position,angle=pc.pose_error(sample['carrier'],target)
            upper(label+'_carrier_consumption_m',position,1e-6)
            upper(label+'_carrier_consumption_rad',angle,1e-6)
        fd=native.interval_twist(previous['root'],current['root'],NATIVE_DT)
        upper('root_native_minus_FD_mps',np.linalg.norm(current['velocity'][:3]-fd[:3]),.0017)
        value['premises_status']='OFFLINE_PREDICATES_SATISFIED' if not failures else 'OFFLINE_PREDICATE_FAILURE'
        value['baseline_endpoint']=local==1
        report['premises_fail' if failures else 'premises_pass']+=1
        if failures and report['first_premise_failure'] is None:
            report['first_premise_failure']=dict(clock=current['clock'],source_reference=copy.deepcopy(ref),failures=failures)

    def summary(self):
        return plain(dict(schema='cr12_route_motion_offline_diagnostics_v1',routes=self.routes,
            errors=self.errors,first_error=self.first_error,raw_decodes=0,native_operations=0,
            meaning='COPIED_SOURCE_OFFLINE_RECOMPUTATION; acceptance only from distinct m2_slot_source events',
            route_observation_scope='from route begin through the next route begin or observed end; active peak is separately scoped',
            continuous_time_speed_bound='UNKNOWN',outside_active_margin_guarantee='NOT_APPLICABLE',
            source_and_control_verdict='SEPARATE_NUMERIC_AND_PROVENANCE_REVIEW'))


class NumericSourceSink:
    def __init__(self,context,*,preplay=None,scenario=None,geometry_evidence=None):
        require(geometry_evidence in (None,'compact_pass_v1'),'Unknown frozen geometry representation')
        self.geometry_evidence=geometry_evidence
        self.geometry_counts={}
        self.geometry_bytes=0
        require(isinstance(context,dict), 'Actual authored numeric context required')
        if scenario is not None:
            from _cr12_shared_task_scenario import require_scenario
            require_scenario(scenario)
            require(context.get('scenario')==scenario.identity(),'Numeric scene/scenario differs')
        elif context.get('scenario') is not None:
            from _cr12_shared_task_scenario import scenario_from_identity
            scenario=scenario_from_identity(context['scenario'])
        self.M=2 if scenario is None else scenario.robot_count;self.N=4 if scenario is None else scenario.task_count
        self.robots=range(self.M)
        require(len(context.get('robots',()))==self.M, 'Actual numeric context count differs')
        self.scenario=scenario;self.profile=PROFILE if scenario is None else scenario.profile
        from _cr12_demo_fd_diagnostic import Summary,for_scenario
        self.root_linear_fd_revision=for_scenario(scenario)
        self.root_linear_fd_summary=Summary(self.root_linear_fd_revision)
        self.root_fd_statistics_verified=None
        self.request_limits=(2,2) if scenario is None else tuple(scenario.request_limit(r) for r in self.robots)
        self.execution=None if scenario is None else scenario.execution_contract()
        self.command_limits=(MAX_COMMANDS,MAX_COMMANDS) if scenario is None else tuple(self.execution['joint_limits'])
        self.carrier_limits=(1945,1945) if scenario is None else tuple(self.execution['carrier_limits'])
        self.context=context;self.baseline=None;self.last_sequence=0;self.source_count=0
        self.preplay=copy.deepcopy(preplay);self.authored_checks=[0]*self.M
        self.finished=False;self.verified=False;self.complete=False
        self.sources=[None]*self.M;self.previous=[None]*self.M;self.source_ref=None
        self.source_receipts=[None]*self.M;self.previous_receipts=[None]*self.M
        self.delayed_admissions=[None]*self.M
        self.spatial=[SpatialNumericChecks(c['model']) for c in context['robots']]
        self.routes=[None]*self.M;self.route_base=[None]*self.M;self.stop_base=[None]*self.M
        self.diagnostic_tasks=[None]*self.M
        self.departures=[]
        self.mounted_refs=[None]*self.M
        self.execution_bindings=[None]*self.M
        self.retired_receipts=[None]*self.M
        self.adapter_retired=[False]*self.M
        self.camera_bindings=[None]*self.M
        self.controls=[None]*self.M;self.first_proposals=[None]*self.M;self.targets=[None]*self.M
        self.getters=[{} for _ in self.robots];self.native_returns=[{} for _ in self.robots];self.slot_checks=[0]*self.M;self.route_rows=[0]*self.M
        self.common_geometry=0;self.acceleration_events=[0]*self.M;self.failure=None;self.last_common_clock=None;self.last_common_q=None
        self.last_common_carriers=None;self.route_history=[[] for _ in self.robots];self.carrier_pending=[None]*self.M
        self.carrier_counts=[dict(attempts=0,returns=0,consumed=0) for _ in self.robots]
        self.counts=[dict(proposals=0,commits=0,feedback=0,position_attempts=0,velocity_attempts=0,
            position_returns=0,velocity_returns=0,position_readbacks=0,velocity_readbacks=0) for _ in self.robots]

    def consume(self,row,ref):
        """Return False and retain first discrepancy; never erase a prefix."""
        if self.failure is not None:return False
        try:
            require(not self.finished,'Numeric reader consumed after finish')
            seq=ref.get('journal_sequence',row.get('journal_sequence'))
            require(type(seq) is int and seq>self.last_sequence,'Numeric reader needs strictly ordered journal references')
            self.last_sequence=seq
            self._consume(row,dict(ref,journal_sequence=seq))
            return True
        except Exception as exc:
            self.failure=dict(type=type(exc).__name__,message=str(exc),event=row.get('event'),
                reference=copy.deepcopy(ref),robot_id=row.get('robot_id'))
            return False

    def _source(self,r,clock):
        sample=self.sources[r]
        require(sample is not None and same(sample['clock'],clock),'Event does not bind current own copied source')
        return sample

    def _route_arguments(self,r):
        if not getattr(self.scenario,'route_planner',None):
            return {}
        from _cr12_point_to_point import peer_disks
        return dict(peer_footprints=peer_disks(self.sources,r))

    def _state(self,saved,c,identity):
        require(saved.get('object_id')==identity and same({k:v for k,v in saved.items() if k!='object_id'},numeric_state(c)),
            'Persistent numeric controller or identity changed')

    def _consume(self,row,ref):
        event=row.get('event');r=row.get('robot_id');e=row.get('evidence',row)
        if event=='probe_sealed':
            from _cr12_demo_fd_diagnostic import angular_enabled,verify_summary
            if angular_enabled(self.root_linear_fd_revision):
                verify_summary(self.root_linear_fd_summary.result(),row['probe'].get('root_fd_final_receipt_diagnostics'))
                self.root_fd_statistics_verified=True
            return
        if event=='m2_preplay_composed':
            require(self.preplay is None or same(self.preplay,row['evidence']),'PrePLAY source snapshot changed')
            self.preplay=copy.deepcopy(row['evidence']);return
        if event=='m2_business_origin':
            require(self.baseline is None,'Repeated business origin')
            value=row.get('clock',row.get('baseline_clock',[row.get('physics_step'),row.get('physics_time')]))
            require(isinstance(value,(tuple,list)) and len(value)==2 and type(value[0]) is int and 2<=value[0]<=4,
                'Business baseline must come from actual b=2..4')
            self.baseline=list(value);return
        if event=='m2_source_boundary':
            require(len(row['samples'])==len(row['contacts'])==self.M,'Common source requires two native/contact rows')
            if self.sources[0] is not None:
                require(row['clock'][0]==self.sources[0]['clock'][0]+1,'Source boundary skipped/repeated')
            receipt=row['sync_receipt'];clock=row['clock']
            require(same(receipt['clock'],clock),'Shared sync receipt clock differs')
            for robot in self.robots:
                sample=source_copy(row['samples'][robot])
                require(same(sample['clock'],clock) and same(sample['carrier']['clock'],clock)
                    and sample['source']=='independent_native_getters','Common clock/native source differs')
                sync=sample['common_sync']
                require(sync['robot_id']==robot and sync['local_instance_row']==0
                    and sync['sequence']==receipt['sequence'] and same(sync['clock'],clock),'Per-child sync share differs')
                if self.sources[robot] is not None:
                    require(same(sample['identity'],self.sources[robot]['identity']),'Own source identity changed')
                self._native_source(robot,sample)
                self.spatial[robot].check(sample)
                self._contacts(row['contacts'][robot],clock,robot)
                self.previous[robot]=self.sources[robot];self.sources[robot]=sample
            require(self.sources[0]['identity']!=self.sources[1]['identity'],'Cross-robot source identities alias')
            self.source_count+=1
            if self.scenario is not None: require(self.source_count<=self.execution['source_limit'],'Shared source budget exceeded')
            self.source_ref=copy.deepcopy(ref);return
        if r not in self.robots:
            if event=='m2_common_geometry':
                require(same(row['clock'],self.sources[0]['clock']),'Common geometry source clock differs')
                mode=row.get('geometry_evidence')
                if self.geometry_evidence:
                    require(mode in ('compact_pass_v1','full_diagnostic_v1') and all(
                        isinstance(row.get(k),list) and len(row[k])==self.M for k in ('q_commands','carrier_poses','phases')),
                        'Geometry mode or independent reconstruction inputs missing')
                else:
                    require(mode is None,'Geometry mode differs from full frozen selection')
                checked=scene.validate_team_candidates(self.context,self.sources,row.get('q_commands'),
                    row.get('carrier_poses'),row['phases'])
                if mode=='compact_pass_v1':
                    expected={k:checked[k] for k in scene.GEOMETRY_SUMMARY_FIELDS}
                    require(checked['status']=='PASS' and same(expected,row['result']),
                        'Independent actual/mixed geometry summary differs')
                    from _cr12_workpiece_pairs import KEY
                    projected=scene.geometry_record(checked,row['phases'],checked['clock'])
                    require(same(projected.get(KEY),row.get(KEY)),'End-link/workpiece shape evidence differs')
                    verification='INDEPENDENT_GEOMETRY_RECOMPUTATION_AND_SUMMARY_MATCH'
                else:
                    require(same(checked,row['result']),'Independent actual/mixed geometry differs')
                    verification='FULL_RESULT_EQUALITY'
                self.geometry_counts[verification]=self.geometry_counts.get(verification,0)+1
                self.geometry_bytes+=ref.get('byte_end',0)-ref.get('byte_begin',0)
                self.common_geometry+=1;self.last_common_clock=list(row['clock'])
                self.last_common_q=copy.deepcopy(row.get('q_commands'))
                self.last_common_carriers=copy.deepcopy(row.get('carrier_poses'))
            return
        # A lifecycle binding precedes route construction, and may be replaced
        # while the previous compiled route remains cached. Use its real events.
        # BusinessCameraSink independently validates these bindings/retirements.
        if event=='mounted_native_sample':
            self.mounted_refs[r]=dict(event=event,journal_sequence=ref['journal_sequence'],robot_id=r,
                physics_step=row['sample']['clock'][0],clock=row['sample']['clock'])
            return
        if event=='m2_camera_retired':
            self.retired_receipts[r]=row['receipt']
            self.adapter_retired[r]=False
            return
        if event=='m3n4_departure_start':
            self._departure_start(r,row)
            return
        if event in ('m2_camera_on','m2_camera_data','m2_receipt') and (self.controls[r] or {}).get('departing'):
            require(False,'Business scan or delivery during stationary departure')
        if event=='m2_binding':
            self.execution_bindings[r]=copy.deepcopy(row['binding'])
            self.diagnostic_tasks[r]=row['binding']['task_id'];return
        if event=='m2_camera_bound':
            self.camera_bindings[r]=copy.deepcopy(row['binding']);return
        if event=='m2_adapter_retired':
            self.adapter_retired[r]=self.retired_receipts[r] is not None and same(row.get('receipt'),self.retired_receipts[r])
            self.diagnostic_tasks[r]=None;return
        if event=='mounted_native_getter':
            self.getters[r][row['scope']+'.'+row['api']]=copy.deepcopy(row);return
        if event=='mounted_native_return':
            self.native_returns[r][row['scope']+'.'+row['api']]=copy.deepcopy(row);return
        if event=='mounted_drive_target_sample':
            sample=self._source(r,e['clock'])
            for kind in ('position','velocity'):
                raw=self.getters[r].get('articulation.get_dof_'+kind+'_targets')
                require(raw is not None and same(raw['before_clock'],e['clock']) and same(raw['after_clock'],e['clock'])
                    and same(raw['packet'],e[kind]['packet']),'Source target copy lacks current native getter')
            if self.controls[r] is None and self.preplay is not None:
                from _cr12_mounted_drive_capture import resolve_target_mapping,compare_target_evidence
                source=self.preplay[r];mapping=resolve_target_mapping(source,**e['native_mapping_metadata'])
                require(same(mapping,e['mapping']),'Passive native target mapping differs')
                comparison=compare_target_evidence(source,mapping,e['position']['packet']['values'],
                    e['velocity']['packet']['values'],sample['q'],sample['dq'],compact=True)
                require(comparison['status']=='SAMPLED_NATIVE_TARGETS_MATCH_SOURCE' and same(comparison,e['comparison']),
                    'Passive targets differ from current prePLAY authored source')
                self.authored_checks[r]+=1
            self.targets[r]=copy.deepcopy(e);return
        if event=='task_station_planar_admission' and row.get('admission_kind')==planar.SHARED_FIRST_ROUTE_ADMISSION:
            sample=self._source(r,row['clock'])
            require(self.baseline is not None and same(row['team_origin'],self.baseline)
                and not self.route_history[r] and self.controls[r] is None,
                'Delayed admission lacks original team origin or replaces an existing route')
            plan=planar.compile_trajectory(sample,profile=self.profile,robot_id=r,task_id=self.diagnostic_tasks[r],
                first_route=True,scenario=self.scenario,planning_policy=self.scenario.planning_policy,**self._route_arguments(r))
            checked=planar.shared_first_route_admission_metrics(self.previous[r],sample,
                previous_receipt=self.previous_receipts[r],current_receipt=self.source_receipts[r],
                plan=plan,team_origin=self.baseline)
            require(checked['passed'] and same(checked,e),'Independent delayed first-route admission differs')
            self.delayed_admissions[r]=dict(clock=list(row['clock']),task=self.diagnostic_tasks[r]);return
        if event=='m2_route_unavailable':
            from _cr12_point_to_point import select
            sample=self._source(r,row['source_ref']['clock'])
            base=np.asarray(sample['body_poses']['agv'])
            start=[*base[:3,3],math.atan2(base[1,0],base[0,0])]
            route=select(start,self.scenario.station(r,row['task_id']),self.scenario._document['workpiece']['expected_world_bounds'],
                self._route_arguments(r)['peer_footprints'],self.scenario.route_planner,self.scenario.coordinate_domain_m)
            require(not route['waypoints'] and same(row['route'],route) and same(row['binding'],self.execution_bindings[r])
                and row['task_id']==self.diagnostic_tasks[r] and same(self.mounted_refs[r],row['source_ref']),
                'Unmatched route failure or current binding/source')
            return
        if event=='m2_route_begin':
            sample=self._source(r,row['clock'])
            if row.get('admission_kind') is not None:
                require(row['admission_kind']==planar.SHARED_FIRST_ROUTE_ADMISSION and row['first_route']
                    and same(row['team_origin'],self.baseline)
                    and same(self.delayed_admissions[r],dict(clock=list(row['clock']),task=row['task_id'])),
                    'Route lacks matching independently recomputed delayed admission')
            plan=planar.compile_trajectory(sample,profile=self.profile,robot_id=r,task_id=row['task_id'],first_route=row['first_route'],scenario=self.scenario,
                **({} if self.scenario is None else dict(planning_policy=self.scenario.planning_policy)),**self._route_arguments(r))
            require(same(plan,row['plan']),'Independent compiled route differs')
            if 'carrier_input' in plan['metrics']:
                review_direct_packets(row['plan'], sample, plan['scenario']['carrier_profile'])
            history=self.route_history[r]
            require(len(history)<self.request_limits[r] and row['first_route']==(not history),'Route order/first flag differs')
            if history:
                require(self.route_rows[r]==self.routes[r]['metrics']['measurements'] and self.carrier_pending[r] is None,
                    'New route discarded prior actual consumption/observation')
                require(row['task_id'] not in [h['task_id'] for h in history],'Same task route repeated')
            departing=(self.controls[r] or {}).get('departing')
            if departing or row.get('transport_admission')=='measured_envelope':
                state=self.controls[r]
                require(state and not row['first_route'] and state['delivered_before_handoff']
                    and same(row['source_ref'],self.mounted_refs[r]) and same(row['request'],state['request']),
                    'Transport admission lacks new binding and current source')
                envelope=scene.validate_slot_geometry(self.context['robots'][r],sample,phase='TRANSPORT_JOINT_HOLD')
                require(envelope['status']=='PASS','Transport starts outside measured envelope')
            if departing:
                state=self.controls[r]
                require(state['monitor'].reached and state['pending'] is None
                    and same(row['source_ref'],self.mounted_refs[r]) and same(state['last_feedback']['clock'],sample['clock'])
                    and same(row['request'],state['request']) and not row['first_route'],
                    'Departure route lacks current stable feedback and bound request')
                state['departure_record'].update(route_clock=list(sample['clock']),route_targets=plan['target_count'])
                state.update(departing=False,phase='TRANSPORT_JOINT_HOLD',segment_start=state['controller'].generation,
                    segment_clock=list(sample['clock']),transport_targets=plan['target_count'],reference=sample['q'].copy())
            history.append(dict(task_id=row['task_id'],first_route=row['first_route'],clock=list(row['clock']),
                target_count=plan['target_count'],measurement_count=plan['metrics']['measurements'],attempts=0,returns=0,complete=False))
            self.routes[r]=plan;self.route_base[r]=copy.deepcopy(sample);self.stop_base[r]=None;self.route_rows[r]=0;return
        if event=='m2_carrier_target_before':
            sample=self._source(r,row['clock']);plan=self.routes[r];history=self.route_history[r][-1]
            require(self.baseline is not None and plan is not None and self.carrier_pending[r] is None,
                'Carrier target lacks origin/route or discarded previous pending response')
            index=history['attempts'];require(row['target_index']==index and index<plan['target_count']
                and row['task_id']==history['task_id'] and row['indices']==[0]
                and same(row['target'],np.asarray(plan['targets_xyzw'][index],dtype=np.float32)[None]),
                'Carrier native target differs from compiled next float32 row')
            require(same(self.last_common_clock,sample['clock']) and self.last_common_carriers is not None
                and same(self.last_common_carriers[r],plan['C'][index]),'Carrier target lacks common candidate admission')
            self.carrier_counts[r]['attempts']+=1;history['attempts']+=1
            require(self.carrier_counts[r]['attempts']<=self.carrier_limits[r],'Per-device carrier budget exceeded')
            if self.scenario is not None:
                require(sum(x['attempts'] for x in self.carrier_counts)<=self.execution['carrier_total'],'Coupled shared carrier budget exceeded')
            self.carrier_pending[r]=dict(before=copy.deepcopy(row),returned=False);return
        if event=='m2_carrier_target_return':
            pending=self.carrier_pending[r]
            require(pending is not None and not pending['returned'] and row.get('returned') is not False
                and same({k:v for k,v in row.items() if k not in ('event','returned','journal_sequence','journal_identity')},
                    {k:v for k,v in pending['before'].items() if k not in ('event','journal_sequence','journal_identity')}),
                'Carrier return is unmatched/repeated or failed')
            pending['returned']=True;self.carrier_counts[r]['returns']+=1;self.route_history[r][-1]['returns']+=1;return
        if event=='m2_slot_source':
            sample=self._source(r,row['clock']);route_row=row.get('route_row')
            self.previous_receipts[r]=self.source_receipts[r]
            self.source_receipts[r]=copy.deepcopy(row['source_receipt'])
            if route_row is not None:
                require(route_row==self.route_rows[r]+1,'Route-local response skipped/repeated')
                if route_row<=self.routes[r]['target_count']:
                    pending=self.carrier_pending[r]
                    require(pending is not None and pending['returned'] and pending['before']['target_index']==route_row-1
                        and sample['clock'][0]==pending['before']['clock'][0]+1,
                        'Carrier response lacks own preceding target return/next actual boundary')
                    self.carrier_pending[r]=None;self.carrier_counts[r]['consumed']+=1
            checked=validate_slot_source(sample,self.previous[r],robot_id=r,phase=row['phase'],plan=self.routes[r],
                route_baseline=self.route_base[r],route_row=route_row,stop_baseline=self.stop_base[r],
                acceleration_scope=row.get('acceleration_scope'),**({} if self.scenario is None else dict(scenario=self.scenario)))
            require(checked['passed'],'Independent source/response failed: '+str(checked['failures']))
            from _cr12_demo_fd_diagnostic import verify_record
            verify_record(checked,row['checks'],self.root_linear_fd_revision)
            task=self.diagnostic_tasks[r]
            if self.root_linear_fd_revision is not None:
                require(row.get('task_id')==task,'Linear FD task attribution differs from actual lifecycle binding')
            self.root_linear_fd_summary.consume(checked['pair'],robot=r,task=task,phase=row['phase'],
                source=dict(clock=list(sample['clock']),raw_reference=copy.deepcopy(ref)))
            active=self.controls[r]
            if active is not None and active['last'] is not None:
                target=self.targets[r];require(target is not None and same(target['clock'],sample['clock'])
                    and same(target['expected_command'],active['last']),'Current source lacks own last native targets')
                ids=target['native_mapping_metadata']['provider_joint_ids']
                require(sorted(ids)==list(range(6)),'Active target mapping differs')
                for kind,key in (('position','q_cmd'),('velocity','dq_cmd')):
                    packet=target[kind]['packet']
                    require(packet['descriptor']['shape']==[1,6] and packet['descriptor']['dtype']=='float32'
                        and np.array_equal(np.asarray(packet['values'],np.float32)[0,ids],np.asarray(active['last'][key],np.float32)),
                        'Current source target differs from independently committed command')
            if route_row is not None:
                self.route_rows[r]=route_row
                if route_row==self.routes[r]['target_count']:self.stop_base[r]=copy.deepcopy(sample)
            if checked['pair'] and checked['pair'].get('acceleration'):
                self.acceleration_events[r]+=len(checked['pair']['acceleration']['events'])
            self.slot_checks[r]+=1;return
        if event=='m2_route_complete':
            sample=self._source(r,row['clock']);plan=self.routes[r];history=self.route_history[r][-1]
            require(not history['complete'] and self.route_rows[r]==plan['target_count']
                and history['returns']==plan['target_count'] and row['task_id']==history['task_id'],
                'Motion completion precedes full route consumption')
            metrics=planar.endpoint_metrics(self.route_base[r],sample,plan)
            require(metrics['passed'] and same(metrics,row['metrics']),'Independent route endpoint differs')
            history['complete']=True;return
        if event=='arm_positioning_proposal' and self.controls[r] is None:
            require(self.first_proposals[r] is None,'Repeated proposal before first transfer')
            self.first_proposals[r]=(copy.deepcopy(row),copy.deepcopy(ref));return
        if event=='arm_positioning_transfer':
            require(self.controls[r] is None,'Second controller transfer is forbidden')
            sample=self._source(r,e['clock']);goal=validate_request(e['request'],self.context['robots'][r]['model'],scenario=self.scenario)
            require(e['request']['robot_id']==r and same(e['baseline_completed'],self.baseline[0]),'Transfer robot/baseline differs')
            if self.scenario is not None:
                require(self.routes[r] is not None and self.route_rows[r]==self.routes[r]['metrics']['measurements']
                    and self.route_history[r][-1]['complete'] and self.routes[r]['task_id']==e['request']['task_id']
                    and sample['clock'][0]==self.route_base[r]['clock'][0]+self.routes[r]['metrics']['measurements'],
                    'Shared first arm transfer skips its actual route/120 observation prefix')
            old,new=e['old_controller'],e['new_controller']
            require(old['profile']==motion_for(self.profile,scenario=self.scenario).name,'Fixed motion profile differs from admitted scenario')
            c=pc.CommandIntegrator(old['initial_q'],limits=old['limits'],
                dt=old['dt'],profile=pc.select_motion_profile(old['profile']))
            from _cr12_reselected_control import training_a2
            if controlled_enabled(self.scenario) or training_a2(self.scenario):
                c._previous=np.asarray(old['previous'],np.float32).copy();c.generation=old['generation']
            self._state(old,c,old['object_id']);self._state(new,c,new['object_id'])
            require(old['object_id']!=new['object_id'] and same(goal,e['fixed_world_goal']), 'Transfer goal/one-way identity differs')
            scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
            require(same(scanner,e['initial_scanner']),'Transfer used nonactual initial Scanner')
            segment=make_reference(self.profile,sample,goal,self.context['robots'][r]['model'],scenario=self.scenario,request=e['request'],controller=c)
            self.controls[r]=dict(controller=c,identity=new['object_id'],old_identity=old['object_id'],
                request=copy.deepcopy(e['request']),goal=goal,segment=segment,monitor=make_monitor(segment,c),
                segment_start=0,segment_clock=list(sample['clock']),phase='ARM_POSITIONING',reference=None,
                positioned=None,off=None,tail=None,command=None,pending=None,last=None,last_feedback=None,
                context=copy.deepcopy(e['context']),intent=None,attempts=[],returns=[],readbacks={},last_actual=None,
                request_index=0,arm_start=0,transport_targets=None)
            buffered=self.first_proposals[r];require(buffered is not None,'Transfer lacks its first prepared proposal')
            self.first_proposals[r]=None;self._proposal(r,buffered[0]['evidence']);return
        state=self.controls[r]
        if event=='m2_arm_started':
            from _cr12_reselected_control import training_a2
            if training_a2(self.scenario):
                from _cr12_single_view_capture import CAPTURE_STEPS, CLOSE_STEPS
                segment=state['segment']
                expected=dict(binding=self.camera_bindings[r], positioning_version=self.scenario.positioning_version,
                              pose_steps=segment.total_steps,total_steps=segment.total_steps+CAPTURE_STEPS+CLOSE_STEPS,start_step=0)
                require(same(row['clock'],state['segment_clock']) and same(row['request'],state['request'])
                        and same(row['task_reference'],segment.record()) and same(row['camera_timing'],expected),
                        'A2 actual-start plan or bound Camera timing differs')
            return
        if state is None:return
        c=state['controller'];count=self.counts[r]
        if event=='arm_positioning_proposal':self._proposal(r,e);return
        if event=='arm_positioning_intent':
            sample=self._source(r,e['clock']);p=state['command'];require(p is not None and state['intent'] is None,'Intent lacks unique prepared proposal')
            require(e['command_id']==c.generation+1 and e['source_digest']==digest(sample) and e['committed'] is False,'Intent source/generation differs')
            require(same(self.last_common_clock,e['clock']),'Target intent precedes common candidate geometry')
            require(self.last_common_q is not None and same(self.last_common_q[r],p.q),'Target intent differs from jointly checked candidate')
            self._state(e['controller_before'],c,state['identity']);ids=e['joint_ids']
            require(sorted(ids)==list(range(6)) and e['indices']==[0] and e['dtype']=='float32' and e['indices_dtype']=='uint32','Intent local mapping differs')
            for kind,value in (('position',p.q),('velocity',p.dq)):
                expected=np.empty((1,6),np.float32);expected[0,ids]=value
                require(same(expected,e[kind]),'Native intent differs from recomputed proposal')
            state['intent']=copy.deepcopy(e);state['attempts']=[];state['returns']=[];state['readbacks']={};state['ready']=False;return
        if event in ('arm_positioning_target_attempt','arm_positioning_target_return','arm_positioning_readback'):
            require(state['intent'] is not None and row['command_id']==c.generation+1 and same(row['clock'],state['intent']['clock']),
                'Target operation escaped own intent')
            kind=row['kind'];require(kind in ('position','velocity'),'Unknown target kind')
            if event.endswith('_attempt'):
                require(kind==('position' if not state['attempts'] else 'velocity') and len(state['attempts'])<2,'Repeated/out-of-order target attempt')
                state['attempts'].append(kind);count[kind+'_attempts']+=1
            elif event.endswith('_return'):
                returned=row['returned'];kind_name=type(returned).__module__+'.'+type(returned).__name__
                raw=self.native_returns[r].get('articulation.set_dof_'+kind+'_targets')
                value_matches=(same(raw.get('returned'),returned) and row['returned_type']==kind_name
                    if raw is not None and returned!='OBJECT' else raw is not None
                    and raw.get('returned')=='OBJECT:'+row['returned_type'].rsplit('.',1)[-1])
                require(state['attempts']==state['returns']+[kind] and returned is not False and value_matches
                    and same(raw['before_clock'],row['clock']) and same(raw['after_clock'],row['clock']),
                    'Target return lacks corresponding one-use attempt')
                state['returns'].append(kind);count[kind+'_returns']+=1
            else:
                packet=row['packet'];require(state['returns']==['position','velocity'] and kind not in state['readbacks'], 'Readback before returns/repeated')
                require(packet['descriptor']['shape']==[1,6] and packet['descriptor']['dtype']=='float32'
                    and same(packet['values'],state['intent'][kind]),'Readback differs from exact float32 intent')
                raw=self.getters[r].get('articulation.get_dof_'+kind+'_targets')
                require(raw is not None and same(raw['packet'],packet) and same(raw['before_clock'],row['clock'])
                    and same(raw['after_clock'],row['clock']),'Readback lacks the corresponding native getter packet')
                state['readbacks'][kind]=np.asarray(packet['values'],np.float32);count[kind+'_readbacks']+=1
            return
        if event=='arm_positioning_commit_ready':
            require(state['intent'] is not None and not state['ready'] and row['generation_before']==c.generation
                and row['command_id']==c.generation+1 and state['returns']==['position','velocity']
                and set(state['readbacks'])=={'position','velocity'} and row['readbacks_match'] is True
                and row['position_and_velocity_returned'] is True,'Commit-ready lacks both exact native target readbacks')
            state['ready']=True;return
        if event in ('arm_positioning_commit','arm_positioning_transaction_failure'):
            if not e['committed']:
                require(e['generation_after']==c.generation and e['pending'] is None,'Partial target failure fabricated commit')
                state['transaction_failure']=copy.deepcopy(e);return
            require(state['intent'] is not None and state.get('ready') is True and state['returns']==['position','velocity'] and set(state['readbacks'])=={'position','velocity'},
                'Commit lacks two independently matched target readbacks')
            p=state['command'];ids=state['intent']['joint_ids'];before=c.generation
            c.commit(p,state['readbacks']['position'][0,ids],state['readbacks']['velocity'][0,ids])
            pending=dict(command_id=c.generation,clock=state['intent']['clock'],q_cmd=p.q.tolist(),dq_cmd=p.dq.tolist(),
                generation=c.generation,controller_id=state['identity'])
            require(e['generation_before']==before and e['generation_after']==c.generation and same(e['pending'],pending),'Commit/pending history differs')
            if 'controller_after' in e:self._state(e['controller_after'],c,state['identity'])
            state['pending']=pending;state['last']=copy.deepcopy(pending);state['command']=None;state['intent']=None
            count['commits']+=1;return
        if event=='arm_positioning_feedback':self._feedback(r,e);return
        if event=='arm_positioning_hold_off_scope':
            require(state['positioned'] is not None and state['phase']=='HOLD_CAPTURE','OFF precedes independently positioned feedback')
            state['off']=count['feedback'];state['phase']='HOLD_OFF'
            require(e['phase_context']['hold_off_started_at']==state['off'],'OFF local feedback differs');return
        if event=='arm_positioning_completion_scope':
            require(state['phase']=='HOLD_OFF' and state['tail'] is None,'Completion tail precedes OFF or is replaced')
            end=e['phase_context']['completion_feedback_command_id'];n=count['feedback']
            require(n+int(state['pending'] is not None)<=end<=min(n+12,self.command_limits[r],state['arm_start']+request_limit(self.profile,True,segment=state['segment'])),'Completion tail budget differs')
            state['tail']=end;state['phase']='STOPPED' if end==n else 'COMPLETION_BLOCK_HOLD';return
        if event=='arm_positioning_request_complete':
            require(state['phase']=='STOPPED' and state['pending'] is None and count['feedback']==state['tail'],'Request completed before final own feedback')
            state['phase']='REQUEST_COMPLETE';return
        if event=='arm_positioning_idle_reference':
            require(state['phase']=='REQUEST_COMPLETE' and state['pending'] is None and state['last_feedback'] is not None,'Idle lacks prior final feedback')
            reference=np.asarray(state['last']['q_cmd'],float).copy()
            expected=digest(dict(robot_id=r,q_ref=reference,last_committed=state['last'],last_feedback_clock=state['last_feedback']['clock']))
            require(same(reference,row['q_ref_idle']) and row['reference_sha256']==expected,'Idle reanchored reference/digest')
            state.update(reference=reference,phase='IDLE_MAINTENANCE',segment_start=c.generation,segment_clock=list(row['clock']),idle_digest=expected);return
        if event=='arm_positioning_transport_handoff':
            sample=self._source(r,row['clock']);require(state['phase'] in ('REQUEST_COMPLETE','IDLE_MAINTENANCE') and state['pending'] is None,'Transport loses own final feedback')
            goal=validate_request(row['request'],self.context['robots'][r]['model'],scenario=self.scenario);ctx=row['phase_context']
            require(state['request_index']+1<self.request_limits[r] and row['request']['robot_id']==r
                and row['request']['task_id']!=state['request']['task_id'], 'Next fixed request identity/quota differs')
            require((ctx['transport_target_count'] is None and getattr(self.scenario,'route_planner',None))
                or (type(ctx['transport_target_count']) is int and 1<=ctx['transport_target_count']<=(903 if self.scenario is None else self.scenario.continuation_route_cap)),
                'Transport target scope differs')
            require(same(row['q_hold'],sample['q']) and ctx['segment_start_command_id']==c.generation,'Transport reference/history differs')
            state['previous_task']=state['request']['task_id']
            state['delivered_before_handoff']=self.adapter_retired[r] and self.retired_receipts[r].get('task_id')==state['previous_task'] and same(row.get('completion_record'),self.retired_receipts[r])
            state.update(request=copy.deepcopy(row['request']),goal=goal,reference=sample['q'].copy(),phase='TRANSPORT_JOINT_HOLD',
                request_index=state['request_index']+1,segment_start=c.generation,segment_clock=list(row['clock']),positioned=None,off=None,tail=None,
                transport_targets=ctx['transport_target_count']);self.adapter_retired[r]=False;return
        if event=='arm_positioning_task_retarget':
            sample=self._source(r,row['clock']);require(state['phase']=='TRANSPORT_JOINT_HOLD' and state['pending'] is None
                and c.generation-state['segment_start']==state['transport_targets'],'Retarget skipped own route feedback')
            scanner=pc.scanner_from_ee(sample['body_poses']['link_6']);require(same(scanner,row['initial_scanner']) and same(state['goal'],row['fixed_world_goal']),'Retarget substitutes commanded pose')
            segment=make_reference(self.profile,sample,state['goal'],self.context['robots'][r]['model'],scenario=self.scenario,request=state['request'],controller=c)
            state.update(segment=segment,monitor=make_monitor(segment,c),phase='ARM_POSITIONING',
                segment_start=c.generation,segment_clock=list(row['clock']),arm_start=c.generation,reference=None);return

    def _departure_start(self,r,row):
        from _cr12_surface_contract import CONFIG
        import json
        state=self.controls[r]
        source=row['source_ref']
        sample=self._source(r,source['clock'])
        binding=row['binding']
        require(same(source,self.mounted_refs[r]) and state['phase']=='TRANSPORT_JOINT_HOLD'
            and state['segment_start']==state['controller'].generation and state['pending'] is None
            and same(state['segment_clock'],sample['clock']) and state['delivered_before_handoff']
            and state['previous_task']==row['from_task'] and state['request']['task_id']==row['task_id']
            and binding['robot_id']==r and binding['task_id']==self.diagnostic_tasks[r]==row['task_id']
            and same(binding,self.execution_bindings[r])
            and all(self.camera_bindings[r].get(k)==binding[k] for k in ('robot_id','task_id','capture_id','claim_token','attempt_id','goal_id')),
            'Departure lacks current source, prior retirement or new binding')
        require(self.scenario.scenario_id=='cr12_layout_b_m3n4_surface_v1','Unexpected departure scenario')
        name=getattr(self.scenario,'departure_file',None) or ('prepared_departures.json'
                if Path(self.scenario.execution_file).name=='prepared_execution.json' else 'departure_waypoints.json')
        waypoint=json.loads((CONFIG/name).read_bytes())[f"r{r}_t{row['from_task']}"]
        require(same(waypoint,row['waypoint']),'Departure waypoint differs from selected station')
        envelope=scene.validate_slot_geometry(self.context['robots'][r],sample,phase='TRANSPORT_JOINT_HOLD')
        require(envelope['problems']==['original_envelope_not_contained'],'Departure lacks original envelope reason')
        model=self.context['robots'][r]['model']
        endpoint=model.forward(waypoint,sample['body_poses']['agv'])['link_6']
        segment=ActualStartReference(sample,pc.scanner_from_ee(endpoint),model,state['controller'].limits,waypoint)
        require(same(segment.record(),row['segment']),'Departure actual-start reference differs')
        record=dict(robot_id=r,from_task=row['from_task'],task_id=row['task_id'],start=sample['clock'],
                    feedback=0,stable=False,route_clock=None)
        self.departures.append(record)
        state.update(segment=segment,monitor=make_monitor(segment,state['controller']),phase='ARM_POSITIONING',
            arm_start=state['controller'].generation,departing=True,departure_record=record)

    def _proposal(self,r,e):
        state=self.controls[r];c=state['controller'];sample=self._source(r,e['clock']);n=c.generation+1
        require(state['pending'] is None and state['command'] is None and n<=self.command_limits[r],'Proposal skips pending/duplicates command')
        ctx=e['phase_context'];local=n-state['segment_start'];phase=state['phase']
        self._context(r,e['context'],sample,phase)
        require(e['command_id']==n and e['global_command_id']==n and e['local_step']==local
            and e['generation']==c.generation and e['controller_id']==state['identity'] and e['source_digest']==digest(sample)
            and ctx['execution_phase']==phase and ctx['robot_id']==r and ctx['task_id']==state['request']['task_id']
            and ctx['segment_start_command_id']==state['segment_start'] and same(ctx['segment_start_clock'],state['segment_clock']),
            'Proposal source/controller/global/request/segment clock differs')
        if state.get('departing'):
            require(same(e['source_ref'],self.mounted_refs[r]),'Departure proposal lost its mounted source')
        if phase=='ARM_POSITIONING':require(local<=positioning_limit(self.profile,segment=state['segment']),'Positioning budget exceeded')
        elif phase=='TRANSPORT_JOINT_HOLD':require(local<=state['transport_targets'],'Transport budget exceeded')
        elif phase=='HOLD_CAPTURE':require(n<=state['positioned']+601,'Capture budget exceeded')
        elif phase=='HOLD_OFF':require(n<=state['off']+241,'OFF budget exceeded')
        elif phase=='COMPLETION_BLOCK_HOLD':require(n<=state['tail'],'Fixed tail exceeded')
        elif phase!='IDLE_MAINTENANCE':require(False,'Closed phase proposed')
        if phase not in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
            require(n-state['arm_start']<=request_limit(self.profile,phase=='COMPLETION_BLOCK_HOLD',segment=state['segment']),'Request budget exceeded')
        if phase in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
            reference=None;qik=state['reference'].copy();dls=dict(mode='FIXED_JOINT_REFERENCE',world_goal_tracking=False,
                q_hold=qik,reference_locked_at=state['segment_clock'],kind=phase)
        else:
            reference=state['segment'].reference(local*pc.DT)
            if isinstance(state['segment'],ActualStartReference):
                p,qik,dls=controlled_propose(c,sample,state['segment'],local)
            else:qik,dls=numpy_dls_actual(sample,reference,self.context['robots'][r]['model'])
        if phase in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE') or not isinstance(state['segment'],ActualStartReference):
            p=c.propose(sample['q'],sample['dq'],qik)
        for key,value in dict(reference=reference,q_ik=qik,dls=dls,q_cmd=p.q,dq_cmd=p.dq,raw_delta=p.raw_delta,reference_time_s=local*pc.DT).items():
            require(same(value,e[key]),'Independent DLS/integrator proposal differs: '+key)
        state['command']=p;state['last_actual']=copy.deepcopy(sample);self.counts[r]['proposals']+=1

    def _context(self,r,context,sample,phase):
        from _cr12_root_body_twist_reread import validate_context
        validate_context(context,context);state=self.controls[r]
        require(same(context['identity'],state['context']['identity'])
            and same(context['view_identity'],state['context']['view_identity']),
            'Numerical command escaped its original Stage/PLAY/exact views')
        clock=context['clock'];owner=context['owner'];step=sample['clock'][0]
        require(clock['post_count']==step and clock['completed_time_s']==sample['clock'][1],
            'Numerical command owner is not current copied source')
        handoff=owner.get('scope_kind')=='SAME_BOUNDARY_HANDOFF'
        require(owner['accepted_sequence']==step and ((handoff and owner.get('original_callback_exited') is True
            and owner['owner_token']!=step) or (not handoff and owner.get('scope_kind') is None and owner['owner_token']==step)),
            'Numerical command has no valid callback or same-boundary owner')
        if phase=='IDLE_MAINTENANCE':
            scope=context.get('maintenance_scope')
            require(isinstance(scope,dict) and scope.get('robot_id')==r
                and scope.get('reference_sha256')==state.get('idle_digest')
                and same(scope.get('view_identity'),context['view_identity'])
                and isinstance(scope.get('Ak_identity'),dict) and bool(scope['Ak_identity']),
                'Idle proposal lacks exact device/reference/view/current Ak scope')

    def _feedback(self,r,e):
        state=self.controls[r];pending=state['pending'];sample=self._source(r,e['clock']);count=self.counts[r]
        require(pending is not None and same(e['last_committed'],pending) and e['command_id']==count['feedback']+1
            and sample['clock'][0]==pending['clock'][0]+1 and abs(sample['clock'][1]-pending['clock'][1]-NATIVE_DT)<=1e-12,
            'Feedback is not own next physical interval')
        scanner=pc.scanner_from_ee(sample['body_poses']['link_6']);phase=state['phase'];n=pending['command_id'];local=n-state['segment_start']
        require(e['execution_phase']==phase and e['local_step']==local and same(e['scanner'],scanner)
            and same(e['q'],sample['q']) and same(e['dq'],sample['dq'])
            and same(e['q_change'],sample['q']-state['last_actual']['q'])
            and same(e['dq_change'],sample['dq']-state['last_actual']['dq']),'Feedback actual/phase differs')
        if phase in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
            require(e['reference'] is None and same(e['joint_reference_hold']['reference'],state['reference'])
                and same(e['joint_reference_hold']['q_error'],sample['q']-state['reference']),'Joint hold reference changed')
        else:
            reference=state['segment'].reference(local*pc.DT);require(same(e['reference'],reference),'Feedback reference differs')
            if state.get('departing'):
                require(same(e['source_ref'],self.mounted_refs[r]),'Departure feedback lost its mounted source')
                monitor=state['monitor'].observe(local,sample['clock'][1]-state['segment_clock'][1],scanner,
                    reference,state['segment'].goal,sample['dq'],guards_passed=True)
                require(same(e.get('departure_monitor'),monitor) and e.get('monitor') is None
                    and not e.get('historical_positioned'),'Departure monitor or task arrival differs')
                state['departure_record'].update(feedback=local,stable=state['monitor'].reached)
            elif state['positioned'] is None:
                monitor=state['monitor'].observe(local,sample['clock'][1]-state['segment_clock'][1],scanner,reference,state['goal'],sample['dq'],guards_passed=True)
                require(same(e['monitor'],monitor),'Original PoseMonitor replay differs')
                if state['monitor'].reached:state['positioned']=n;state['phase']='HOLD_CAPTURE'
            if state['positioned'] is not None:
                pe,ae=pc.pose_error(scanner,state['goal']);check_arrived_hold(pe,ae,sample['dq'])
                require(e['hold']['passed'] is True and e['hold']['position_error_m']==pe and e['hold']['orientation_error_rad']==ae,'Hold residual evidence differs')
            if phase=='COMPLETION_BLOCK_HOLD' and n==state['tail']:state['phase']='STOPPED'
        state['pending']=None;state['last_feedback']=copy.deepcopy(e);count['feedback']+=1

    def _contacts(self,row,clock,r):
        require(same(row['clock'],clock) and row['native_dt_s']==NATIVE_DT
            and set(row['bodies'])==set(BODY_NAMES)|{'carrier'},'Contact sample clock/body domain differs')
        own=paths(r,scenario=self.scenario);body_paths={n:own['robot']+'/'+n for n in BODY_NAMES}
        peer_paths=set()
        for other in self.robots:
            if other==r:continue
            peer=paths(other,scenario=self.scenario)
            peer_paths.update({peer['robot']+'/'+n for n in BODY_NAMES}|{peer['carrier']})
        peer_paths.update(self.context['robots'][r].get('static_obstacle_paths',()))
        for name,item in row['bodies'].items():
            identity=item['identity'];sensor=own['carrier'] if name=='carrier' else body_paths[name]
            if name=='carrier':expected={self.context['robots'][r]['ground_path'],*body_paths.values(),*peer_paths}
            else:
                index=BODY_NAMES.index(name)
                expected={body_paths[other] for j,other in enumerate(BODY_NAMES) if abs(index-j)>1}|{own['carrier']}|peer_paths
                if name!='agv':expected.add(self.context['robots'][r]['ground_path'])
            require(identity['sensor_paths']==[sensor] and set(identity['filter_paths'])==expected
                and len(identity['filter_paths'])==len(expected),'Contact namespace/peer-filter mapping differs')
            forces=np.asarray(item['force_matrix'],float);net=np.asarray(item['net_forces'],float)
            require(forces.shape==(1,item['identity']['filter_count'],3) and net.shape==(1,3)
                and np.isfinite(forces).all() and np.isfinite(net).all(),'Contact shape/finite differs')
            require(float(np.linalg.norm(forces[0],axis=-1).max())<=CONTACT_LIMIT_N,'Forbidden contact force')
            for api,value in (('get_contact_force_matrix',forces),('get_net_contact_forces',net)):
                raw=self.getters[r].get('contact:'+name+'.'+api)
                require(raw is not None and same(raw['before_clock'],clock) and same(raw['after_clock'],clock)
                    and same(raw['packet']['values'],value),'Contact copy lacks current original native getter')

    def _native_source(self,r,sample):
        """Rebuild the provider copy from current exact-child getter packets."""
        clock=sample['clock'];identity=sample['identity'];info=self.context['robots'][r]['info']
        bi=identity['body_indices'];ji=identity['joint_indices']
        require(sorted(bi)==list(range(7)) and sorted(ji)==list(range(6))
            and identity['fixed_base'] is False and identity['root_paths']==[info['body_paths']['agv']]
            and [identity['body_paths'][i] for i in bi]==[info['body_paths'][n] for n in BODY_NAMES],
            'Original exact-child/body mapping differs')
        from _cr12_asset_math import JOINT_NAMES
        require([identity['joint_paths'][i] for i in ji]==[info['joint_paths'][n] for n in JOINT_NAMES],
            'Original six named joint columns differ')
        def get(scope,api,shape):
            row=self.getters[r].get(scope+'.'+api)
            require(row is not None and same(row['before_clock'],clock) and same(row['after_clock'],clock),
                'Source lacks current original native getter '+scope+'.'+api)
            packet=row['packet'];meta=packet['descriptor'];values=np.asarray(packet['values'],float)
            require(meta['shape']==list(shape) and meta['dtype']=='float32' and values.shape==shape
                and np.isfinite(values).all() and np.array_equal(values,values.astype(np.float32).astype(float)),
                'Source native getter shape/dtype/finite differs')
            return values
        root=native._pose_xyzw(get('articulation','get_root_transforms',(1,7))[0])
        root_com=get('articulation','get_root_velocities',(1,6))[0]
        body_rows=get('articulation','get_link_transforms',(1,7,7))[0,bi]
        body_com=get('articulation','get_link_velocities',(1,7,6))[0,bi]
        com=get('articulation','get_coms',(1,7,7))[0,bi]
        poses={name:native._pose_xyzw(value) for name,value in zip(BODY_NAMES,body_rows)}
        mapping=pc.resolve_mapping([identity['body_paths'][i].rsplit('/',1)[-1] for i in range(7)],
            [identity['joint_paths'][i].rsplit('/',1)[-1] for i in range(6)],False,layout='carrier_floating')
        jac=get('articulation','get_jacobians',(1,7,6,12))[0,mapping['jacobian_row']][:,mapping['arm_columns']].copy()
        derived=dict(root_pose=root,body_poses=poses,q=get('articulation','get_dof_positions',(1,6))[0,ji],
            dq=get('articulation','get_dof_velocities',(1,6))[0,ji],jacobian=jac,com_local=com[:,:3],
            root_com_velocity_w=root_com,root_link_velocity_w=native.com_to_link_twist(root_com,root,com[0,:3]),
            body_com_velocity_w=body_com,body_link_velocity_w=np.asarray([native.com_to_link_twist(t,poses[n],p[:3])
                for n,t,p in zip(BODY_NAMES,body_com,com)]))
        for key,value in derived.items():require(same(sample[key],value),'Copied source differs from native getters: '+key)
        vector=get('carrier','get_transforms',(1,7))[0];pose=native._pose_xyzw(vector)
        twist=get('carrier','get_velocities',(1,6))[0];center=get('carrier','get_coms',(1,7))[0]
        for key,value in dict(pose_xyzw=vector,pose=pose,com_local_xyz_xyzw=center,com_velocity_w=twist,
                link_velocity_w=native.com_to_link_twist(twist,pose,center[:3])).items():
            require(same(sample['carrier'][key],value),'Copied carrier differs from native getter: '+key)

    def summary(self):
        return plain(dict(schema='cr12_m2_numeric_incremental_review_v1',independently_recomputed=self.failure is None,
            root_linear_fd_diagnostics=self.root_linear_fd_summary.result(),
            root_fd_statistics_verified=self.root_fd_statistics_verified,departure_segments=self.departures,
            verified=self.verified,prefix_verified=self.finished and self.failure is None,complete=self.complete,
            first_failure=self.failure,last_sequence=self.last_sequence,baseline_clock=self.baseline,
            source_boundaries=self.source_count,slot_source_checks=self.slot_checks,route_rows=self.route_rows,
            common_geometry=self.common_geometry,geometry_verification=self.geometry_counts,geometry_bytes=self.geometry_bytes,counts=self.counts,acceleration_deviations=self.acceleration_events,
            authored_target_comparisons=self.authored_checks,carrier_counts=self.carrier_counts,route_history=self.route_history,
            pending=[None if s is None else s['pending'] for s in self.controls],
            phases=[None if s is None else s['phase'] for s in self.controls],
            retained_source_boundaries=2 if self.previous[0] is not None else int(self.sources[0] is not None),
            authority_receipts_and_resource_exit='SEPARATE_REVIEW_REQUIRED',native_operations=0,
            **({} if self.scenario is None else dict(scenario=self.scenario.identity(),
                third_mobile_request_exercised=any(len(h)==3 for h in self.route_history)))))

    def finish(self):
        self.finished=True;self.verified=self.failure is None
        coverage=(all(len(history)==2 for history in self.route_history) if self.scenario is None else
            sorted(row['task_id'] for history in self.route_history for row in history)==list(range(self.N)))
        if self.scenario is not None and self.scenario.scenario_id in ('cr12_layout_b_m3n50_first_requests_v1','cr12_layout_b_m3n50_reselected_first_requests_v1','cr12_layout_b_m3n50_controlled_first_requests_v1'):
            # This selection qualifies its three requests, never N50 SUCCESS.
            coverage=sorted((r,row['task_id']) for r,history in enumerate(self.route_history) for row in history)==sorted(map(tuple,self.scenario._document['probe_requests']))
        self.complete=bool(self.verified and self.baseline is not None and all(self.authored_checks) and coverage
            and all(s is not None and s['request_index']==len(self.route_history[r])-1 and s['phase'] in ('REQUEST_COMPLETE','IDLE_MAINTENANCE')
                and s['pending'] is None for r,s in enumerate(self.controls))
            and all(history and len(history)<=self.request_limits[r] and all(row['complete'] for row in history)
                for r,history in enumerate(self.route_history))
            and all(self.route_rows[r]==self.routes[r]['metrics']['measurements'] for r in self.robots))
        return self.summary()

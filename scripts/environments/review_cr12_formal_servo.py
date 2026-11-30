"""Single-pass numeric consumer for the owned joint commands of the formal multi-robot runtime."""
from collections import Counter
from types import SimpleNamespace
import numpy as np
import _cr12_pose_control as pc
from _cr12_demo_reference import feedback_reference, make_monitor, observe_positioning
from _cr12_collision_refinement import load_accepted_inputs
from _cr12_multi_robot_scene import GEOMETRY_SUMMARY_FIELDS,geometry_record,validate_team_candidates
from _cr12_workpiece_pairs import KEY as WORKPIECE_PAIRS
from _cr12_multi_robot_numeric_review import NumericSourceSink,same
from _cr12_standard_joint_servo import settings
from _cr12_transport_envelope import DEFAULT_URDF
from audit_cr12_physical_candidate import gravity


class FormalNumeric:
    def __init__(self,context,scenario=None,*,force_config=None,preplay=None,startup_linear_budget=None):
        self.context=context
        self.native=NumericSourceSink(context,scenario=scenario,geometry_evidence='compact_pass_v1')
        self.scenario=self.native.scenario
        self.bindings={}
        self.selected_geometry={}
        self.compiled={}
        self.startup_linear_budget=startup_linear_budget
        self.start_admissions={}
        self.routes=[]
        self.starts=[]
        self.carrier_count=Counter()
        from _cr12_speed_integration import servo_config
        self.cfg=servo_config() if getattr(self.scenario,'work_motion',None) else settings()
        self.force=force_config is not None
        self.preplay=preplay
        self.gravity_checked=False
        self.awaiting_hold_feedback=set()
        self.pending_hold_phase={}
        self.runtime_failure=None
        self.initialized=set()
        if self.force:
            self.cfg=force_config
            assert all(WORKPIECE_PAIRS in ctx['geometry'] for ctx in context['robots'])
        self.bodies=None if self.force else load_accepted_inputs(DEFAULT_URDF)['bodies']
        self.slots=range(len(context['robots']))
        self.last={}
        self.pending={}
        self.owner={}
        self.refs={}
        self.segments={}
        self.holds={}
        self.ids={}
        self.writes=Counter()
        self.pairs=Counter()
        self.geom=Counter()
        self.replay=Counter()
        self.arrivals=[]
        self.sources=self.previous=None
        self.phase_writes=Counter()
        self.peak={}
        self.motion={}
        self.work_speeds={}
        self.awaiting_position_feedback=set()
        self.position_checks={}
        self.position_results=[]
        self.continuation={}
        self.clip=Counter()
        self.first_error=None
        self.closed=False
        self.partial=[]
        self.index=[]

    def consume(self,row,ref):
        ev=row['event']
        if ev in ('m2_route_begin','m2_arm_started','m3n4_departure_start','r4_servo_handoff','m2_camera_on',
                  'm2_camera_off','m2_receipt','m2_artifact_saved','m2_adapter_retired','m2_team_writes_closed') or (
                  ev=='m2_source_boundary' and row['clock'][0]%120==1):
            self.index.append(dict(event=ev,robot=row.get('robot_id'),task=row.get('task_id'),
                                   clock=row.get('clock') or (row.get('source_ref') or {}).get('clock'),reference=dict(ref)))
        if self.first_error:return
        try:
            if row['event'] in ('mounted_native_getter','m2_source_boundary','m2_common_geometry'):
                self.native._consume(row,ref)
            if ev == 'm2_source_boundary':
                self.previous_team_source=getattr(self,'current_team_source',None)
                self.current_team_source=dict(sequence=ref['journal_sequence'],clock=row['clock'])
            self._consume(row)
        except Exception as exc:
            self.first_error=dict(sequence=ref['journal_sequence'],reference=dict(ref),event=row['event'],error=repr(exc))

    def _consume(self,row):
        ev=row['event']
        r=row.get('robot_id')
        if self.force and ev in ('r4_servo_proposal','r4_servo_feedback','r4_servo_commit','r4_servo_failed_write'):
            raise ValueError('Explicit effort writer in native Force stream')
        if ev.startswith('native_position_'):
            assert self.force and self.gravity_checked and self.initialized==set(self.slots)
            assert not self.closed and not self.partial and self.runtime_failure is None
        if self.force and ev in ('m2_failure','probe_failure','first_failure','failure') and self.runtime_failure is None:
            self.runtime_failure=row
        if ev=='formal_arm_link_gravity':
            assert self.force and not self.gravity_checked
            usd,native=row['usd'],row['native']
            groups=[[ctx['info']['body_paths'][f'link_{i}'] for i in range(1,7)] for ctx in self.context['robots']]
            chosen=set(sum(groups,[]))
            assert usd['groups']==groups and len(chosen)==18
            assert set(usd['before'])==set(usd['after']) and len(usd['before'])==24
            assert {p for p,v in usd['before'].items() if v!=usd['after'][p]}==chosen
            np.testing.assert_allclose(native['global_gravity'],[0,0,-9.81],rtol=0,atol=.001)
            assert len(native['robots'])==len(groups)
            for ctx,group,data in zip(self.context['robots'],groups,native['robots']):
                paths=ctx['info']['body_paths']
                assert sorted(data['names'])==sorted(paths) and all(usd['after'][p] is True for p in group)
                assert data['flags']==[int(bool(usd['after'][paths[n]])) for n in data['names']]
                assert data['carrier_path']==ctx['carrier_path'] and data['carrier']==[int(bool(usd['after'][ctx['carrier_path']]))]
            self.gravity_checked=True
        elif ev=='m2_source_boundary':
            self.previous,self.sources=self.sources,row['samples']
            self.selected_geometry.clear()
            if getattr(self.scenario,'work_motion',None):
                for robot,sample in enumerate(self.sources):
                    if self.force:
                        assert np.max(np.abs(sample['dq']))<=self.cfg['actual_speed_guard_rad_s']
                    speed=self.work_speeds.setdefault(robot,dict(carrier_linear_m_s=0.,root_linear_m_s=0.,
                        joint_actual_rad_s=0.,joint_reference_rad_s=0.,submitted_packet_linear_m_s=0.))
                    for key,value in [('carrier_linear_m_s',np.linalg.norm(sample['carrier']['link_velocity_w'][:3])),
                                      ('root_linear_m_s',np.linalg.norm(sample['root_link_velocity_w'][:3])),
                                      ('joint_actual_rad_s',np.max(np.abs(sample['dq'])))]:
                        speed[key]=max(speed[key],float(value))
            if self.previous is None:
                for i in self.slots:self.holds[i]=self.sources[i]['q']
        elif ev=='m2_binding':
            self.bindings[r]=row['binding']['capture_id']
        elif ev=='m2_adapter_retired':
            self.bindings.pop(r,None)
        elif ev=='r4_servo_parameters':
            val=row['values'];ids=[row['names'].index(n) for n in self.cfg['joint_names']]
            assert ids==row['ids']
            for k,expected in [('get_dof_max_forces',self.cfg['effort_limit']),('get_dof_stiffnesses',self.cfg['kp'] if self.force else [0]*6),('get_dof_dampings',self.cfg['kd'] if self.force else [0]*6),
                               ('get_dof_max_velocities',[self.cfg['max_velocity_rad_s']]*6)]:
                np.testing.assert_allclose(val[k],expected,rtol=1e-6,atol=0)
            if self.force:
                assert val['get_drive_types']==[1]*6 and val['get_dof_actuation_forces']==[0]*6 and 'software_servo' not in row
                if row['phase']=='initialization':
                    assert r not in self.initialized and val['initial_external_effort_clear'] is True
                    startup={j['joint_name']:j['properties'] for j in self.preplay[r]['joints']}
                    for field,attr in [('get_dof_position_targets','position_target'),('get_dof_velocity_targets','velocity_target')]:
                        expected=[startup[name][attr]['value'] for name in self.cfg['joint_names']]
                        np.testing.assert_array_equal(val[field],np.float32(np.radians(expected)))
                    self.initialized.add(r)
            elif getattr(self.scenario,'work_motion',None):
                sw=row['software_servo']
                assert sw['actuator']=='IdealPDActuator' and sw['joint_names']==self.cfg['joint_names'] and sw['identity']==self.cfg['identity']
                for k,t in [('kp','stiffness_tensor'),('kd','damping_tensor')]:
                    assert sw[k]==self.cfg[k]
                    np.testing.assert_array_equal(sw[t],np.float32(self.cfg[k]))
            self.ids[r]=ids
        elif ev=='mounted_native_sample':
            self.refs[r]=row['journal_sequence']
        elif ev=='r4_servo_handoff':
            assert self.owner.get(r,row['previous'])==row['previous'] and row['owner']!=row['previous']
            self.owner[r]=row['owner']
        elif ev in ('m2_arm_started','m3n4_departure_start'):
            from _cr12_reselected_control import ActualStartReference
            sample=self.native.sources[r]
            model=self.context['robots'][r]['model']
            if ev=='m2_arm_started':
                if r in self.continuation:
                    route=self.continuation.pop(r)
                    assert route['park_clock']==row['clock'] and route['task']==row['task_id']
                    assert row['source_ref']['journal_sequence']==self.refs[r]
                    np.testing.assert_array_equal(row['actual_q'],sample['q'])
                goal=self.scenario.world_goal(row['task_id'])
                seed=self.scenario.endpoint_seeds[r,row['task_id']]
            else:
                import json
                from pathlib import Path
                waypoints=Path(self.scenario.execution_file).parent/self.scenario.departure_file
                seed=json.loads(waypoints.read_bytes())[f"r{r}_t{row['from_task']}"]
                np.testing.assert_array_equal(seed,row['waypoint'])
                assert self.position_checks[r][2]['task']==row['from_task']
                goal=pc.scanner_from_ee(model.forward(seed,sample['body_poses']['agv'])['link_6'])
            getter=self.native.getters[r]['articulation.get_dof_limits']
            limits=np.asarray(getter['packet']['values'])[0,self.ids[r]]
            segment=ActualStartReference(sample,goal,model,limits,seed,scenario=self.scenario,robot=r)
            seg=segment.record()
            observed=row['task_reference' if ev=='m2_arm_started' else 'segment']
            for key in ('actual_base','q_start','q_endpoint_ik','arc_steps','fixed_world_goal','reference_steps','positioning_steps'):
                np.testing.assert_allclose(observed[key],seg[key],rtol=0,atol=1e-7)
            self.segments[r]=seg
            departure=ev=='m3n4_departure_start'
            contract=getattr(self.scenario,'departure_contract' if departure else 'positioning_contract',None)
            if getattr(self.scenario,'departure_contract',None) or 'positioning_contract' in row:
                assert row.get('positioning_contract')==contract
            monitor=make_monitor(segment,SimpleNamespace(profile=pc.FORMAL_PROFILE),positioning_contract=contract)
            result=dict(robot=r,task=row['task_id'],segment='DEPARTURE' if departure else 'ARM',
                        contract=contract or 'PoseMonitor',start=list(sample['clock']),first_diagnostic={},
                        no_progress=[],reached=None,hard_failure=None)
            self.position_results.append(result)
            self.position_checks[r]=(segment,monitor,result)
            self.starts.append(dict(robot_id=r,task_id=row['task_id'],event=ev,step=sample['clock'][0],
                                    q_start=seg['q_start'],q_endpoint=seg['q_endpoint_ik'],arc_steps=seg['arc_steps'],
                                    reference_steps=seg['reference_steps']))
        elif ev=='task_station_planar_admission' and self.startup_linear_budget:
            assert row['evidence']['passed'] and r not in self.start_admissions
            self.start_admissions[r]=(row['clock'],row['evidence']['budgets'])
        elif ev=='m2_route_begin':
            from _cr12_task_station_planar_contract import compile_trajectory,residual_budget
            prior=self.position_checks.get(r)
            if not row['first_route'] and prior and prior[2]['segment']=='DEPARTURE':
                from _cr12_multi_robot_scene import validate_slot_geometry
                outcome=prior[2]
                assert prior[1].reached and not prior[1].failure and outcome['reached']==row['clock']
                assert row['source_ref']['journal_sequence']==self.refs[r] and row['task_id']==outcome['task']
                assert row['transport_admission']=='measured_envelope'
                assert validate_slot_geometry(self.context['robots'][r],self.native.sources[r],phase='TRANSPORT_JOINT_HOLD')['status']=='PASS'
                outcome['route_source']=row['source_ref']
            plan=compile_trajectory(self.native.sources[r],profile=self.scenario.profile,robot_id=r,task_id=row['task_id'],
                first_route=row['first_route'],scenario=self.scenario,planning_policy=self.scenario.planning_policy,
                **self.native._route_arguments(r))
            assert same(row['plan'],plan)
            if 'carrier_input' in plan['metrics']:
                from _cr12_multi_robot_numeric_review import review_direct_packets
                review_direct_packets(row['plan'], self.native.sources[r], plan['scenario']['carrier_profile'])
            if row['first_route'] and self.startup_linear_budget:
                boundary=residual_budget(self.native.sources[r],plan,startup_linear_budget=self.startup_linear_budget)
                clock,budgets=self.start_admissions.pop(r)
                assert clock==row['clock'] and boundary['passed'] and same(boundary['budgets'],budgets)
            self.compiled[r]=plan
            self.routes.append(dict(robot_id=r,task_id=row['task_id'],first_route=row['first_route'],
                                    step=self.native.sources[r]['clock'][0],targets=plan['target_count'],
                                    q_at_start=self.sources[r]['q'],distance_m=plan['metrics'].get('distance_m')))
            if not row['first_route']:self.holds[r]=self.sources[r]['q']
            if not row['first_route'] and getattr(self.scenario,'departure_contract',None):
                self.continuation[r]=dict(baseline=self.native.sources[r],task=row['task_id'],park_clock=None)
        elif ev=='m2_route_complete' and r in self.continuation:
            from _cr12_task_station_planar_contract import endpoint_metrics
            route=self.continuation[r]
            sample=self.native.sources[r]
            plan=self.compiled[r]
            assert sample['clock'][0]-route['baseline']['clock'][0]==plan['metrics']['submissions']
            assert plan['metrics']['no_submission']==0 and list(sample['clock'])==row['clock']
            measured=endpoint_metrics(route['baseline'],sample,plan)
            assert measured['passed'] and same(measured,row['metrics'])
            route['park_clock']=row['clock']
        elif ev=='m2_carrier_target_before':
            targets=self.compiled[r]['targets_xyzw']
            index=row['target_index']
            target=targets[index]
            np.testing.assert_array_equal(row['target'],np.float32(target)[None])
            if r in self.work_speeds and index>0:
                displacement=np.asarray(target[:3],dtype=float)-targets[index-1][:3]
                peak=self.work_speeds[r]
                peak['submitted_packet_linear_m_s']=max(peak['submitted_packet_linear_m_s'],
                                                        float(np.linalg.norm(displacement)/pc.DT))
            self.carrier_count[r]+=1
        elif ev=='arm_positioning_idle_reference':
            np.testing.assert_array_equal(row['q_ref_idle'],self.last[r]['q_ref'])
            self.holds[r]=row['q_ref_idle']
        elif ev in ('r4_servo_proposal','native_position_proposal'):
            assert r not in self.awaiting_position_feedback and r not in self.awaiting_hold_feedback
            if r in self.position_checks:
                monitor=self.position_checks[r][1]
                result=self.position_checks[r][2]
                assert monitor.failure is None or ('cancel_reference' in result and row['phase'] in
                    ('CANCEL_HOLD','IDLE_MAINTENANCE','TRANSPORT_JOINT_HOLD'))
            sample=self.sources[r];step=sample['clock'][0]
            assert row['source_ref']['journal_sequence']==self.refs[r] and row['step']==step
            assert r not in self.pending and (r not in self.last or self.last[r]['step']+1==step)
            assert row['owner']==self.owner.setdefault(r,row['owner']) and row['owner'][1]==r
            assert row['owner'][2]==self.bindings.get(r)
            phase=row['phase']
            if phase=='ARM_POSITIONING':
                assert not self.position_checks[r][1].reached
            if phase in ('HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD'):
                _,monitor,outcome=self.position_checks[r]
                assert monitor.reached and outcome['segment']=='ARM'
            if phase=='CANCEL_HOLD':
                assert self.position_checks[r][2]['capture_id']==self.bindings[r]
                qr=np.asarray(self.position_checks[r][2]['cancel_reference']);vr=np.zeros(6)
            elif phase is None or phase in ('IDLE_MAINTENANCE','TRANSPORT_JOINT_HOLD'):
                qr=np.asarray(self.holds[r]);vr=np.zeros(6)
            else:
                seg=self.segments[r];k=row['local_step']
                def at(n):
                    u=np.clip(n/seg['arc_steps'],0,1)
                    a=np.array(seg['q_start'])
                    return a+(seg['q_endpoint_ik']-a)*(u**3*(10+u*(-15+6*u)))
                qr=at(k);vr=(qr-at(k-1))/pc.DT
                if getattr(self.scenario,'work_motion',None):
                    u=np.clip(k/seg['arc_steps'],0.,1.)
                    vr=(np.asarray(seg['q_endpoint_ik'])-seg['q_start'])*30*u**2*(1-u)**2/(seg['arc_steps']*pc.DT)
                if (phase=='ARM_POSITIONING' and self.position_checks[r][2]['segment']=='ARM'
                        and getattr(self.scenario,'fixed_entry_reference_pair',None)==(r,self.position_checks[r][2]['task'])):
                    np.testing.assert_allclose(row['nominal_q_ref'],qr,atol=2e-7,rtol=0)
                    np.testing.assert_allclose(row['nominal_dq_ref'],vr,atol=2e-7,rtol=0)
                    qr=np.array(seg['q_start']);vr=np.zeros(6)
            np.testing.assert_allclose(row['q_ref'],qr,atol=2e-7,rtol=0)
            np.testing.assert_allclose(row['dq_ref'],vr,atol=2e-7,rtol=0)
            if self.force:
                assert row['command_id']==step+1 and not any(key in row for key in ('effort','raw','gravity'))
                assert self.writes[r]==self.pairs[r]
                self.pending[r]=row
                return
            ids=np.array(self.ids[r]);g=np.array(row['gravity_native'])[6+ids]
            np.testing.assert_array_equal(g,row['gravity'])
            model=self.context['robots'][r]['model']
            expected=gravity(model,sample['q'],sample['body_poses']['agv'],self.bodies)['hold']
            delta=np.max(np.abs(g-expected));self.peak['gravity_model_Nm']=max(self.peak.get('gravity_model_Nm',0),float(delta))
            assert np.linalg.norm(g-expected)<=max(.02,.02*np.linalg.norm(expected))
            raw=np.float32(self.cfg['kp'])*(np.float32(qr)-np.float32(sample['q']))+np.float32(self.cfg['kd'])*(np.float32(vr)-np.float32(sample['dq']))+np.float32(g)
            cap=self.cfg['effort_limit']
            np.testing.assert_allclose(row['raw'],raw,rtol=2e-6,atol=3e-5)
            np.testing.assert_allclose(row['effort'],np.clip(raw,-np.array(cap),cap),rtol=2e-6,atol=3e-5)
            self.clip[r]+=int(np.count_nonzero(abs(raw)>cap))
            self.pending[r]=row
        elif ev in ('r4_nominal_geometry','r4_predicted_geometry','r4_measured_geometry'):
            self.geom[ev]+=1
            measured=ev=='r4_measured_geometry'
            samples=self.native.previous if measured else self.native.sources
            qs=([v['q'] for v in self.sources] if measured else
                [self.pending[i]['q_ref'] for i in self.slots] if ev=='r4_nominal_geometry' else
                [np.asarray(v['q'])+pc.DT*np.clip(v['dq'],-self.cfg['max_velocity_rad_s'],self.cfg['max_velocity_rad_s']) for v in self.sources])
            np.testing.assert_allclose(row['q_commands'],qs,atol=2e-7,rtol=0)
            if measured:np.testing.assert_array_equal(row['carrier_poses'],[v['carrier']['pose'] for v in self.sources])
            result=validate_team_candidates(self.context,samples,q_commands=qs,carrier_poses=row['carrier_poses'],phases=row['phases'])
            assert row['geometry_evidence'] in ('compact_pass_v1','compact_measured_v2','full_diagnostic_v1')
            if row['geometry_evidence']=='compact_measured_v2':
                assert measured and same(row['clock'],self.current_team_source['clock'])
                expected=geometry_record(result,row['phases'],row['clock'],
                    measured_sources=(self.previous_team_source,self.current_team_source))
                assert expected['geometry_evidence']=='compact_measured_v2'
                assert all(same(row.get(k),v) for k,v in expected.items())
            wanted={k:result[k] for k in GEOMETRY_SUMMARY_FIELDS} if row['geometry_evidence'] in ('compact_pass_v1','compact_measured_v2') else result
            assert result['status']=='PASS' and same(wanted,row['result'])
            if row['geometry_evidence']=='compact_pass_v1':
                expected=geometry_record(result,row['phases'],result['clock'])
                assert same(expected.get(WORKPIECE_PAIRS),row.get(WORKPIECE_PAIRS))
            self.selected_geometry[ev]=row['clock'][0]
            self.replay[ev]+=1
        elif ev in ('r4_servo_commit','native_position_commit'):
            prop=self.pending.pop(r)
            assert prop['step']==row['step'] and row['owner']==prop['owner']
            assert self.selected_geometry.get('r4_predicted_geometry')==self.selected_geometry.get('r4_nominal_geometry')==row['step']
            if self.force:
                assert row['source_ref']==prop['source_ref'] and row['command_id']==prop['command_id']
                calls=row['target_calls']
                assert [v['suffix'] for v in calls]==['position_targets','velocity_targets']
                for call,key in zip(calls,('q_ref','dq_ref')):
                    for field in ('setter','getter'):
                        np.testing.assert_array_equal(call[field],prop[key])
            else:
                for key in ('setter','getter'):np.testing.assert_array_equal(np.array(row[key])[self.ids[r]],prop['effort'])
            if r in self.work_speeds:
                peak=self.work_speeds[r]
                peak['joint_reference_rad_s']=max(peak['joint_reference_rad_s'],float(np.max(np.abs(prop['dq_ref']))))
            self.last[r]=dict(prop,target_calls=calls) if self.force else dict(prop,getter=row['getter'])
            self.writes[r]+=1
            self.phase_writes[str((r,prop['slot_phase'],prop['phase']))]+=1
        elif ev in ('r4_servo_failed_write','native_position_failed_write'):
            if self.force:
                prop=self.pending[r]
                assert all(row[key]==prop[key] for key in ('owner','source_ref','command_id','step'))
                calls=row['target_calls']
                assert [v['suffix'] for v in calls]==['position_targets','velocity_targets'][:len(calls)]
                for call,key in zip(calls,('q_ref','dq_ref')):
                    np.testing.assert_array_equal(call['setter'],prop[key])
            self.partial.append(row)
        elif ev in ('r4_servo_feedback','native_position_feedback'):
            prop=self.last[r];s=self.sources[r]
            assert prop['step']==row['prior_step']==s['clock'][0]-1 and prop['owner']==row['owner']
            if self.force:
                assert row['source_ref']['journal_sequence']==self.refs[r] and row['command_id']==prop['command_id']
                assert self.pairs[r]+1==self.writes[r] and row['external']==[0]*6
                assert [v['suffix'] for v in row['target_calls']]==['position_targets','velocity_targets']
                for actual,prior in zip(row['target_calls'],prop['target_calls']):
                    np.testing.assert_array_equal(actual['getter'],prior['getter'])
            else:
                np.testing.assert_array_equal(row['getter'],prop['getter'])
            self.pairs[r]+=1
            phase=prop['phase'] or prop['slot_phase']
            key=f'r{r}/{phase}'
            stats=self.motion.setdefault(key,dict(intervals=0,max_abs_q_minus_ref_rad=0.,max_abs_dq_rad_s=0.,**({} if self.force else dict(max_abs_request_Nm=0.))))
            stats['intervals']+=1
            fields=[('max_abs_q_minus_ref_rad',np.asarray(s['q'])-prop['q_ref']),('max_abs_dq_rad_s',s['dq'])]
            if not self.force:
                fields.append(('max_abs_request_Nm',prop['effort']))
            for field,v in fields:
                stats[field]=max(stats[field],float(np.max(np.abs(v))))
            if prop['phase']=='ARM_POSITIONING':
                self.awaiting_position_feedback.add(r)
            elif self.force and prop['phase'] is not None:
                self.awaiting_hold_feedback.add(r)
        elif self.force and ev in ('arm_positioning_hold_off_scope','arm_positioning_completion_scope'):
            # Camera work can advance a hold after its setter and before next-source feedback.
            if self.writes[r]>self.pairs[r]:
                prop=self.last[r]
                context=row['phase_context']
                previous=self.pending_hold_phase.get(r,prop['phase'])
                transition=('HOLD_CAPTURE','HOLD_OFF') if ev=='arm_positioning_hold_off_scope' else ('HOLD_OFF','COMPLETION_BLOCK_HOLD')
                assert (previous,context['execution_phase'])==transition
                assert row['clock']==prop['source_ref']['clock'] and context['robot_id']==r
                assert context['command_id']==prop['session_command_id']
                assert self.position_checks[r][2]['task']==context['task_id']
                self.pending_hold_phase[r]=transition[1]
        elif ev=='arm_positioning_feedback' and row['evidence']['execution_phase']=='ARM_POSITIONING':
            self._position_feedback(r,row['evidence'])
        elif ev=='arm_positioning_feedback' and self.force:
            self.awaiting_hold_feedback.remove(r)
            e=row['evidence'];prop=self.last[r];sample=self.native.sources[r]
            assert self.writes[r]==self.pairs[r] and prop['step']+1==sample['clock'][0]
            assert e['source_ref']['journal_sequence']==self.refs[r]
            assert e['execution_phase']==self.pending_hold_phase.pop(r,prop['phase'])
            scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
            for key in ('q','dq'):
                np.testing.assert_array_equal(e[key],sample[key])
            np.testing.assert_array_equal(e['scanner'],scanner)
            if e['execution_phase']=='CANCEL_HOLD':
                segment,_,outcome=self.position_checks[r]
                target=segment.fk(outcome['cancel_reference'])
                np.testing.assert_allclose(e['reference'],target,rtol=0,atol=1e-12)
                p,a=pc.pose_error(scanner,target)
                hold=e['cancel_hold']
                assert hold['clock']==list(sample['clock'])
                np.testing.assert_allclose([p,a,max(abs(np.asarray(sample['dq'])))],
                    [hold['position_error_m'],hold['orientation_error_rad'],hold['max_abs_dq']],rtol=0,atol=1e-12)
                assert hold['passed']==bool(p<=pc.POSITION_TOLERANCE and a<=pc.ANGLE_TOLERANCE and hold['max_abs_dq']<=.01)
                previous=self.native.previous[r]
                pp,pa=pc.pose_error(pc.scanner_from_ee(previous['body_poses']['link_6']),target)
                assert hold['continuous']==bool(hold['passed'] and pp<=pc.POSITION_TOLERANCE and pa<=pc.ANGLE_TOLERANCE
                                               and max(abs(np.asarray(previous['dq'])))<=.01)
            elif e['execution_phase'] in ('TRANSPORT_JOINT_HOLD','IDLE_MAINTENANCE'):
                np.testing.assert_allclose(e['joint_reference_hold']['reference'],prop['q_ref'],atol=2e-7,rtol=0)
            else:
                from _cr12_multi_robot_control import check_arrived_hold, CaptureRequestError
                p,a=pc.pose_error(scanner,self.scenario.world_goal(e['task_id']))
                try:
                    check_arrived_hold(p,a,sample['dq'])
                    passed=True
                except CaptureRequestError:
                    passed=False
                assert e['hold']['passed']==passed
                np.testing.assert_allclose([p,a],[e['hold']['position_error_m'],e['hold']['orientation_error_rad']],rtol=0,atol=1e-12)
        elif ev=='m2_team_writes_closed':
            if self.force:
                assert self.gravity_checked and self.initialized==set(self.slots) and not self.partial and not self.pending and not self.awaiting_hold_feedback
                assert set(self.last)==set(self.slots) and self.writes==self.pairs and not self.awaiting_position_feedback
                assert all(self.last[i]['step']+1==row['clock'][0] for i in self.slots)
            self.closed=True

    def finish(self):
        pass

    def _position_feedback(self,r,e):
        segment,monitor,outcome=self.position_checks[r]
        prop=self.last[r]
        sample=self.native.sources[r]
        k=e['local_step']
        assert prop['segment']==outcome['segment'] and prop['phase']=='ARM_POSITIONING'
        assert prop['local_step']==k and prop['step']+1==sample['clock'][0]==k+outcome['start'][0]
        assert self.pairs[r]==self.writes[r] and k==monitor.last_step+1
        self.awaiting_position_feedback.remove(r)
        assert e['clock']==list(sample['clock']) and e['source_ref']['journal_sequence']==self.refs[r]
        scanner=pc.scanner_from_ee(sample['body_poses']['link_6'])
        reference=feedback_reference('ARM_POSITIONING',segment,k,True)
        np.testing.assert_allclose(e['reference'],reference,rtol=0,atol=1e-12)
        np.testing.assert_array_equal(e['scanner'],scanner)
        key='departure_monitor' if outcome['segment']=='DEPARTURE' else 'monitor'
        if (getattr(self.scenario,'execution_recovery',None) and outcome['segment']=='ARM'
                and np.array_equal(prop['q_ref'],np.float32(segment.q0)) and not np.any(prop['dq_ref'])):
            outcome['fixed_feedbacks']=outcome.get('fixed_feedbacks',0)+1
        try:
            measured=observe_positioning(monitor,k,sample,outcome['start'],scanner,reference,segment.goal)
        except pc.PoseCheckError as exc:
            assert e.get(key) is None
            if getattr(self.scenario,'departure_contract',None):
                assert e['positioning_failure']==monitor.last_sample
            if e.get('arm_deadline_failure') is not None:
                assert getattr(self.scenario,'execution_recovery',None)=='arm_deadline_v1'
                assert outcome['segment']=='ARM' and exc is monitor.failure and exc.details.get('reason')=='arrival_window_exhausted'
                assert k==segment.total_steps
                count=outcome.get('fixed_feedbacks',0)
                expected=dict(capture_id=prop['owner'][2],start_step=outcome['start'][0],step=sample['clock'][0],
                              deadline=k,fixed_feedbacks=count,entry_q=segment.q0.tolist(),
                              endpoint_q=segment.q1.tolist(),target_error_ratio=monitor.last_sample['rho'])
                assert e['arm_deadline_failure']==expected
                outcome.update(capture_id=expected['capture_id'],deadline_failure=expected,
                               cancel_reference=list(prop['q_ref'] if count==k else sample['q']))
                return
            outcome['hard_failure']=dict(category=exc.category,clock=list(sample['clock']),k=k)
            return
        assert measured==e[key]
        if key=='departure_monitor':
            assert e['monitor'] is None and not e.get('historical_positioned')
        else:
            assert bool(e.get('historical_positioned'))==monitor.reached
        for name in measured.get('tracking_diagnostics',{}):
            outcome['first_diagnostic'].setdefault(name,k)
            if name=='NO_PROGRESS':
                outcome['no_progress'].append(dict(k=k,**measured['tracking_diagnostics'][name]))
        if monitor.reached:
            outcome['reached']=list(sample['clock'])
            self.arrivals.append(dict(robot=r,segment=prop['segment'],owner=prop['owner'],step=sample['clock'][0],
                error=[measured['position_error_m'],measured['orientation_error_rad']]))

    def summary(self):
        return dict(verified=self.first_error is None,complete=self.closed and self.first_error is None
            and not self.awaiting_position_feedback and not any(p['hard_failure'] for p in self.position_results),
            first_failure=self.first_error,writes=dict(self.writes),paired=dict(self.pairs),phases=dict(self.phase_writes),
            geometry=dict(self.geom),geometry_replayed=dict(self.replay),clipped_axes=dict(self.clip),peak=self.peak,
            arrivals=self.arrivals,positioning=self.position_results,partial_writes=self.partial,prepared_uncommitted=sorted(self.pending),
            **(dict(drive='force',gravity_verified=self.gravity_checked,native_drive_torque_Nm='UNKNOWN',
                     actual_saturation='UNKNOWN',first_runtime_failure=self.runtime_failure) if self.force else {}),
            actual_source_boundaries=self.native.source_count,actual_geometry=self.native.common_geometry,
            carrier_submissions=dict(self.carrier_count),routes=self.routes,segment_starts=self.starts,tracking_by_phase=self.motion,
            replay_index=self.index,work_speed_peaks=self.work_speeds,
            unpaired={r:self.writes[r]-self.pairs[r] for r in self.slots})

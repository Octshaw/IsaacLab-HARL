"""Compact fact projection during the one authenticated raw traversal.

Only adjacent AGV poses are retained. Authority, device and numeric validators
remain separate; this sink neither creates completion nor runs a second pass.
"""
from __future__ import annotations
import copy
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from _cr12_shared_evaluation import SCHEMA, reduce_trace, solver_clock_costs

PHASE = dict(ROUTE='MOVE', TRANSPORT_JOINT_HOLD='MOVE', ARM_POSITIONING='POSITION',
    HOLD_CAPTURE='CAPTURE_WAIT', HOLD_OFF='OFF_WAIT', COMPLETION_BLOCK_HOLD='HOLD',
    IDLE_JOINT_HOLD='IDLE', IDLE_MAINTENANCE='IDLE', INITIAL_AUTHORED='IDLE', OBSERVE='OBSERVE')


def binding(value):
    return dict(robot_id=value['robot_id'], task_id=value['task_id'],
        claim_id=value.get('claim_token', value.get('claim_id')), capture_id=value.get('capture_id'))


def scalar(value):
    while isinstance(value,(list,tuple)) and len(value)==1: value=value[0]
    return value


class SharedEvaluationSink:
    def __init__(self, scenario, *, preflight_binding=None):
        self.scenario=scenario
        self.preflight_binding=copy.deepcopy(preflight_binding)
        self.configuration=None; self.origin=None; self.last_time=None; self.last_step=None
        self.events=[]; self.pre_origin=[]; self.errors=[]; self.solver_calls=[]
        self.current_source={}; self.active={}; self.end_reason='INCOMPLETE'
        self.actual=[dict(first=None,last=None,count=0,missing=0,subtotals=defaultdict(lambda:dict(translation_m=0.,abs_yaw_rad=0.,segments=0))) for _ in (0,1)]
        self.phases=[[],[]]; self.phase_last=[None,None]
        self.result=None; self.verified=False; self.task_rows=[]; self.decision_rows=[]

    def _add(self, kind, absolute_time, ref, **fields):
        value=dict(kind=kind,event_id=f"{ref['journal_sequence']}:{kind}:{fields.get('robot_id','team')}",
            source_reference=copy.deepcopy(ref), **fields)
        if self.origin is None:
            self.pre_origin.append((float(absolute_time),value)); return
        value['t_s']=float(absolute_time)-self.origin['source_time']
        self.events.append(value)

    def _time(self, row):
        if 'clock' in row:return float(row['clock'][1])
        for key in ('source_time','physics_time','end_time','common_sim_time_s'):
            if row.get(key) is not None:return float(row[key])
        if self.last_time is not None:return self.last_time
        if self.current_source:return next(iter(self.current_source.values()))['time']
        raise ValueError('No observed common source clock for evaluation event')

    def consume(self,row,ref):
        if self.errors:return
        try:self._consume(row,ref)
        except Exception as error:self.errors.append(dict(event=row.get('event'),reference=copy.deepcopy(ref),type=type(error).__name__,message=str(error)))

    def _consume(self,row,ref):
        event=row['event']
        if event=='m2_evaluation_configuration':
            if self.configuration is not None:raise ValueError('Evaluation configuration repeated')
            c=copy.deepcopy(row['configuration'])
            if c['scenario']!=self.scenario.identity():raise ValueError('Evaluation scenario differs')
            if c['evaluation_horizon_s']!=self.scenario.evaluation_horizon_s:raise ValueError('Evaluation H changed')
            if c['business_interval_limit']!=self.scenario.business_interval_limit or c['physics_dt']!=self.scenario.physics_dt or c['logical_business_dt']!=1/120:
                raise ValueError('Evaluation time bases differ')
            policy=self.scenario.planning_policy
            if policy is not None and (c.get('execution_profile')!=self.scenario.profile
                    or c.get('planning_policy')!=policy.identity()):
                raise ValueError('Evaluation execution profile/planning policy differs')
            if policy is not None and c.get('metric_schema')!=SCHEMA['schema']:
                raise ValueError('Evaluation metric version differs')
            if policy is None and (c.get('execution_profile',self.scenario.profile)!=self.scenario.profile
                    or c.get('planning_policy') is not None):
                raise ValueError('Legacy evaluation cannot claim another planning policy')
            self.configuration=c
        elif event=='m2_source_boundary':
            for robot,sample in enumerate(row['samples']):
                transform=sample['body_poses']['agv']
                source=dict(step=int(sample['clock'][0]),time=float(sample['clock'][1]),
                    xyz=[float(transform[i][3]) for i in range(3)],yaw=math.atan2(transform[1][0],transform[0][0]),ref=copy.deepcopy(ref))
                self.current_source[robot]=source
                if self.origin is not None and source['step']==self.origin['source_step']:
                    self.actual[robot].update(first=source,last=source,count=1)
        elif event=='m2_business_origin':
            if self.origin is not None:raise ValueError('Repeated evaluation business origin')
            self.origin=dict(source_step=int(row['physics_step']),source_time=float(row['physics_time']),reference=copy.deepcopy(ref))
            self.last_step,self.last_time=self.origin['source_step'],self.origin['source_time']
            for absolute,value in self.pre_origin:
                value['t_s']=absolute-self.last_time;self.events.append(value)
            self.pre_origin=[]
            for robot,source in self.current_source.items():
                if source['step']==self.last_step:self.actual[robot].update(first=source,last=source,count=1)
        elif event=='m2_interval':
            self.last_step=int(row['physics_step']);self.last_time=float(row['physics_time'])
        elif event=='m2_interval_phase':
            if self.origin is None:raise ValueError('Phase interval precedes actual business origin')
            step=int(row['source_step']);now=float(row['source_time']);items=row['robots']
            for robot in (0,1):
                value=items.get(str(robot),items.get(robot));phase=PHASE.get(value['phase'],value['phase'])
                if value['phase']=='INITIAL_AUTHORED' and robot in self.active:
                    raise ValueError('Initial unassigned phase contradicts a live binding')
                if phase not in ('MOVE','POSITION','CAPTURE_WAIT','OFF_WAIT','HOLD','IDLE','OBSERVE'):raise ValueError('Unknown actual interval phase: '+phase)
                current=self.current_source.get(robot);a=self.actual[robot];previous=a['last']
                if current is None or current['step']!=step:raise ValueError('Phase does not bind the copied current source')
                if previous is None:
                    a.update(first=current,last=current,count=1);a['missing']+=1
                else:
                    if step!=previous['step']+1:a['missing']+=1
                    else:
                        part=a['subtotals'][phase]
                        part['translation_m']+=math.dist(previous['xyz'],current['xyz'])
                        delta=current['yaw']-previous['yaw'];part['abs_yaw_rad']+=abs(math.atan2(math.sin(delta),math.cos(delta)))
                        part['segments']+=1
                    a['last']=current;a['count']+=1
                begin=(previous['time'] if previous is not None and step==previous['step']+1
                    else now-self.scenario.physics_dt)-self.origin['source_time']
                end=now-self.origin['source_time']
                if abs(begin)<1e-10:begin=0.
                runs=self.phases[robot]
                if runs and runs[-1]['phase']==phase and abs(runs[-1]['end_s']-begin)<1e-9:
                    runs[-1]['end_s']=end;runs[-1]['t_s']=end
                else:runs.append(dict(kind='phase_interval',event_id=f"{ref['journal_sequence']}:phase:{robot}",
                    t_s=end,source_reference=copy.deepcopy(ref),robot_id=robot,phase=phase,begin_s=begin,end_s=end))
        elif event=='m2_binding':
            b=row['binding'];self.active[b['robot_id']]=copy.deepcopy(b)
            self._add('claim',self._time(row),ref,**binding(b))
        elif event=='m2_block_begin':
            if row.get('scenario')!=self.scenario.identity():raise ValueError('Decision lacks same scenario identity')
            self.last_time=float(row['source_time']);self.last_step=int(row['source_step']) if self.origin is None else self.last_step
            rows=[]
            for r in (0,1):
                valid=bool(row['decision_valid'][0][r][0]);effective=int(row['effective'][0][r])
                rows.append(dict(robot_id=r,decision_valid=valid,forced_continuation=not valid and effective>=0,
                    raw_proposal=int(row['solver_proposal'][0][r]),effective_assignment=effective,
                    legal_mask=row['legal_mask'][0][r][:4],cost_row_m=row['problem']['cost_matrix'][0][r]))
            self._add('decision',row['source_time'],ref,window_id=row['block_index'],rows=rows)
            measurement=row.get('solver_measurement')
            if measurement is not None:self.solver_calls.append(copy.deepcopy(measurement))
            self.decision_rows.append(dict(block=row['block_index'],source_step=row['source_step'],source_time=row['source_time'],
                method=row['method'],solver_proposal=copy.deepcopy(row['solver_proposal']),raw_action_ids=copy.deepcopy(row['raw_action_ids']),
                decoded_proposal=copy.deepcopy(row['decoded_proposal']),decision_valid=copy.deepcopy(row['decision_valid']),
                effective=copy.deepcopy(row['effective']),cost_matrix=copy.deepcopy(row['problem']['cost_matrix']),reference=copy.deepcopy(ref)))
        elif event=='m2_route_begin':
            robot=row['robot_id'];b=self.active[robot];plan=row['plan'];metrics=plan['metrics']
            # Original compiler measured the current actual start to fixed pair end.
            self._add('planned_route',self._time(row),ref,**binding(b),route_length_m=float(metrics['distance_m']),
                plan_duration_s=float(metrics['duration_s']))
        elif event=='m2_block_complete':
            outcome=row['outcome'];time_s=float(row['end_time']);rid=scalar(outcome['authority_receipt_id'])
            self._add('block',time_s,ref,start_step=row['start_step'],end_step=row['end_step'])
            for robot in row['complete']:
                b=self.active[robot];task=b['task_id']
                if not outcome['completed_tasks'][0][task] or not outcome['completion_signals'][0][robot][task]:
                    raise ValueError('Claimed C is absent from original authority outcome')
                self._add('authority_C',time_s,ref,**binding(b),receipt_id=rid,authority_reference=copy.deepcopy(ref))
                self.task_rows.append(dict(**binding(b),source_step=row['end_step'],source_time=time_s,
                    world_goal_sha256=self.scenario.identity()['task_goal_sha256'][task],
                    authority_receipt_id=rid,authority_reference=copy.deepcopy(ref),artifact=None,
                    camera_retired=False,adapter_retired=False))
            if outcome['truncated']==[True]:self.end_reason='ADMINISTRATIVE_HORIZON'
            elif outcome['terminated']==[True]:self.end_reason='TASKS_COMPLETE'
        elif event in ('m2_receipt','m2_camera_retired','m2_adapter_retired','m2_artifact_saved'):
            receipt=row['receipt'];b=binding(receipt);kind={'m2_receipt':'receipt_delivery','m2_camera_retired':'camera_retire',
                'm2_adapter_retired':'adapter_retire','m2_artifact_saved':'artifact'}[event]
            fields=dict(**b,receipt_id=scalar(receipt['authority_receipt_id']))
            if kind=='artifact':fields.update(path=row['path'],metadata_reference=row['metadata_path'],rgba_sha256=row['rgba_sha256'])
            self._add(kind,self._time(row),ref,**fields)
            task=next((t for t in self.task_rows if t['capture_id']==b['capture_id']),None)
            if task is not None:
                if kind=='artifact':
                    task['artifact']={k:row[k] for k in ('path','metadata_path','rgba_sha256','file_sha256') if k in row}
                    task['request_ordinal']=(row.get('metadata') or {}).get('request_ordinal')
                elif kind=='camera_retire':task['camera_retired']=True
                elif kind=='adapter_retire':task['adapter_retired']=True
            if kind=='adapter_retire':self.active.pop(b['robot_id'],None)
        elif event=='m2_terminal_ack':self._add('terminal_ACK',self._time(row),ref)
        elif event in ('m2_local_scope_start','m2_local_scope_end'):
            fields=binding(row);fields.update(scope=row['scope'],monotonic_s=row.get('monotonic_s'),outer_counter=row.get('outer_counter'),
                source_step=row.get('source_step'),clock_domain=row.get('clock_domain'),scope_generation=row.get('scope_generation'),
                run_instance_id=row.get('run_instance_id'),episode_generation=row.get('episode_generation'))
            self._add('local_clock_start' if event.endswith('start') else 'local_clock_end',self._time(row),ref,**fields)
        elif event in ('m2_failure','failure','first_failure','m2_artifact_failure'):
            if self.end_reason!='ADMINISTRATIVE_HORIZON':self.end_reason='ENGINEERING_OR_EXECUTION_FAILURE'

    def finish(self):
        try:
            c=self.configuration or {}
            if self.configuration is None:raise ValueError('Missing predeclared evaluation configuration')
            observed=None if self.origin is None else max(0.,self.last_time-self.origin['source_time'])
            meta=dict(scenario_id=self.scenario.scenario_id,scenario_sha256=self.scenario.file_sha256,
                method=c['method'],solver_seed=c.get('solver_seed'),instance_seed=c.get('instance_seed'),source_version=c.get('source_version'),
                goal_pair_identity=self.scenario.identity(),initial_state_reference=None if self.origin is None else self.origin['reference'],
                input_evidence_level='INDEPENDENT_AUTHENTICATED_RUNTIME_FACT_PROJECTION',business_origin=self.origin or {},
                observed_until_s=observed,evaluation_horizon_s=self.scenario.evaluation_horizon_s,
                observed_end_reason=self.end_reason,resource_closeout_status='UNKNOWN',physical_stop='STOP_UNCONFIRMED',
                full_episode_evidence=True,source_step_window=None if self.origin is None else [self.origin['source_step'],self.last_step])
            if c.get('policy_source')=='frozen_W1':
                meta.update({k:c[k] for k in ('policy_source','inference_mode','training_updates','actor_state_sha256')})
            if self.scenario.planning_policy is not None:
                meta.update(execution_profile=self.scenario.profile,planning_policy=self.scenario.planning_policy.identity(),
                    metric_schema=c.get('metric_schema'))
            events=self.events+[e for runs in self.phases for e in runs]
            self.result=reduce_trace(meta,events)
            actual=[]
            for robot,a in enumerate(self.actual):
                first,last=a['first'],a['last'];complete=bool(self.origin is not None and first and last and not a['missing'] and
                    first['step']==self.origin['source_step'] and last['step']==self.last_step and a['count']==self.last_step-self.origin['source_step']+1)
                parts=dict(a['subtotals'])
                actual.append(dict(robot_id=robot,status='OBSERVED_COMPLETE_SOURCE_WINDOW' if complete else 'UNKNOWN_INCOMPLETE_SOURCE',
                    total_translation_m=sum(p['translation_m'] for p in parts.values()) if complete else None,
                    total_abs_yaw_rad=sum(p['abs_yaw_rad'] for p in parts.values()) if complete else None,
                    observed_segment_subtotals=parts,missing_adjacent_pairs=a['missing'],source_rows=a['count'],
                    endpoint_straight_line_m=math.dist(first['xyz'],last['xyz']) if first and last else None))
                latest=self.current_source.get(robot)
                full_source=bool(complete and latest and last and latest['step']==last['step'])
                actual[-1].update(accepted_source_prefix_end_step=None if last is None else last['step'],
                    last_acquired_source_step=None if latest is None else latest['step'],
                    path_value_scope='ACCEPTED_BUSINESS_SOURCE_PREFIX',
                    full_attempt_translation_m=None,full_attempt_abs_yaw_rad=None,
                    full_attempt_path_status='UNKNOWN',
                    full_attempt_path_reason='WHOLE_ATTEMPT_PHYSICAL_PATH_NOT_ESTABLISHED' if full_source
                        else 'FINAL_SOURCE_NOT_ACCEPTED_OR_INCOMPLETE')
            self.result['cost']['actual_AGV']=actual
            self.result['timing']['solver_clocks']=solver_clock_costs(self.solver_calls)
            self.result['time_contract']={k:c.get(k) for k in ('physics_dt','logical_business_dt','business_interval_limit','evaluation_horizon_s')}
            self.result['preflight_binding']=self.preflight_binding
            self.result['task_table']=self.task_rows;self.result['decision_table']=self.decision_rows
            self.result['projection_errors']=copy.deepcopy(self.errors)
            self.verified=not self.errors and self.result['consistency']['passed']
        except Exception as error:self.errors.append(dict(type=type(error).__name__,message=str(error)))

    def summary(self):
        return dict(name='shared_evaluation_metrics',verified=self.verified,errors=self.errors,result=self.result,
            retained_full_source_payloads=0,retained_adjacent_AGV_poses=sum(a['last'] is not None for a in self.actual)+len(self.current_source),
            compact_projection_events=len(self.events)+sum(map(len,self.phases)),raw_decodes=0)

    def save(self, directory):
        directory=Path(directory)
        with (directory/'evaluation_metrics.json').open('x',encoding='utf-8') as f:
            json.dump(self.summary(),f,ensure_ascii=False,indent=2,allow_nan=False)
        for filename,rows in (('evaluation_tasks.csv',self.task_rows),('evaluation_decisions.csv',self.decision_rows)):
            with (directory/filename).open('x',encoding='utf-8-sig',newline='') as f:
                if rows:
                    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader()
                    for row in rows:writer.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in row.items()})

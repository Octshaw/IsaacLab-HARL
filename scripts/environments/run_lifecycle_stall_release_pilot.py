"""Run the fixed six-case H2 CPU model pilot through the formal lifecycle chain."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys
import time
from types import ModuleType

from _lifecycle_h2_model import load_config,PositionExecutionModel
from _lifecycle_h2_evaluation import reduce_events

ROOT=Path(__file__).resolve().parents[2]


def lifecycle_types():
    # Same namespace-only loading used by the project's pure lifecycle entries.
    # The modules themselves keep their canonical identities and real classes;
    # package discovery must not import Isaac/AppLauncher for a CPU model.
    source=ROOT/'source/isaaclab_tasks/isaaclab_tasks'
    for name,path in (('isaaclab_tasks',source),('isaaclab_tasks.direct',source/'direct'),
        ('isaaclab_tasks.direct.scan_mobile_manipulator',source/'direct/scan_mobile_manipulator')):
        if name not in sys.modules:
            package=ModuleType(name);package.__package__=name;package.__path__=[str(path)]
            sys.modules[name]=package
    from _lifecycle_model_bridge import ModelLifecycleBridge,ModelFeedback
    return ModelLifecycleBridge,ModelFeedback


class EventLog:
    def __init__(self,path,config,case,method):
        self.stream=Path(path).open('x',encoding='utf-8',newline='\n')
        self.config=config;self.case=case;self.method=method;self.seq=0;self.time_s=0.

    def emit(self,event,**fields):
        self.seq+=1
        row=dict(seq=self.seq,t_s=self.time_s,event=event,case_id=self.case,method=self.method,
            config_id=self.config['config_id'],evidence_level=self.config['evidence_level'],**fields)
        self.stream.write(json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
        self.stream.flush()

    def close(self):self.stream.close()


def binding_fields(binding,config):
    result={key:binding[key] for key in ('robot_id','task_id','attempt_id','claim_token')}
    goal=config['task_goals'][str(binding['task_id'])]
    return dict(result,goal_id=goal['goal_id'],goal_sha256=goal['goal_sha256'],
        execution_binding=binding)


def run_case(path,config,case,method):
    Bridge,Feedback=lifecycle_types()
    log=EventLog(path,config,case,method);model=PositionExecutionModel(config,case,log.emit)
    last_authority={};bridge=None;error=None;reason='horizon';started=time.perf_counter()

    def bridge_event(event,**fields):
        nonlocal last_authority
        if event=='model_claim':
            log.emit('Claim',**binding_fields(fields['binding'],config),authority_ref=fields['authority_ref'])
        elif event=='model_decision':
            log.emit('Decision',model_step=fields['step'],
                **{key:fields[key] for key in ('cost_matrix','nominal_feasible','retry_eligible',
                    'available','decision_valid','proposal','effective') if key in fields})
        elif event=='model_authority_transition':
            last_authority=fields
        elif event=='model_delivery':
            receipt=fields['receipt'];kind='Complete' if receipt['outcome']=='completed' else 'Release'
            ref={key:receipt[key] for key in ('facts_consume_token','authority_receipt_id','transition_generation')}
            ref.update({key:last_authority[key] for key in
                ('completed_tasks','released_tasks','updated_ownership','updated_failed_pairs')})
            log.emit(kind,**binding_fields(receipt,config),authority_ref=ref,
                acquired=receipt['acquired'],execution_outcome=receipt['outcome'])

    try:
        bridge=Bridge(run_instance_id=f'h2:{config["config_id"][:12]}:{case}:{method}',
            model_dt_s=config['model_dt_s'],horizon_steps=config['horizon_steps'],
            problem_provider=model.problem,on_new_binding=model.start,emit=bridge_event)
        for step in range(1,config['horizon_steps']+1):
            log.time_s=round((step-1)*config['model_dt_s'],10)
            bridge.open_step(model.eligible_pairs(step-1))
            log.time_s=round(step*config['model_dt_s'],10)
            model.advance(step)
            outcomes={r:(attempt.stop_reason if attempt and attempt.handoff_ready
                and (attempt.stop_reason=='completed' or method=='recovery') else None)
                for r,attempt in enumerate(model.attempts)}
            result=bridge.finish_step(model.feedback(step,Feedback),outcomes)
            for receipt in result['receipts']:
                model.retire(receipt.binding.robot_id,step,receipt.pending.outcome)
            if result['terminated']:
                reason='all_completed';break
    except Exception as exc:
        # Engineering errors retain their own exception and observed prefix.
        # This is never fed into the stall detector or converted into Release.
        reason='implementation_error';error=dict(type=type(exc).__name__,message=str(exc))
    try:
        state=bridge.current_state() if bridge is not None and bridge.initialized else None
        owners=None if state is None else state['ownership'][0]
        completed=[] if state is None else [t for t,value in enumerate(state['task_state'][0]) if value==4]
        assignments=None if owners is None else [next((t for t,owner in enumerate(owners) if owner==r),-1) for r in (0,1)]
    except Exception as exc:
        state=None;owners=assignments=None;completed=[]
        if error is None:error=dict(type=type(exc).__name__,message=str(exc));reason='implementation_error'
    log.emit('End',reason=reason,observed_until_s=log.time_s,cpu_wall_s=time.perf_counter()-started,
        final_task_owners=owners,final_robot_assignments=assignments,completed_tasks=completed,
        authority_final_state=state,error=error,injection_status=model.disturbance.final_status())
    log.close()
    # Reopen durable events; the evaluation does not trust the runner's counters.
    with Path(path).open(encoding='utf-8') as stream:
        return reduce_events((json.loads(line) for line in stream),config)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--reduce-only',action='store_true',help='Read this run\'s fixed config/events; do not execute the model')
    args=parser.parse_args()
    if args.reduce_only:
        config=json.loads((args.output_dir/'config.json').read_text(encoding='utf-8'))
    else:
        config=load_config();args.output_dir.mkdir(parents=True,exist_ok=False)
        with (args.output_dir/'config.json').open('x',encoding='utf-8') as stream:
            json.dump(config,stream,ensure_ascii=False,indent=2,allow_nan=False)
    results=[]
    for case in config['cases']:
        for method in config['methods']:
            path=args.output_dir/f'{case}__{method}.jsonl'
            if args.reduce_only:
                with path.open(encoding='utf-8') as stream:
                    result=reduce_events((json.loads(line) for line in stream),config)
            else:result=run_case(path,config,case,method)
            result['event_file']=path.name;results.append(result)
            print(json.dumps(dict(case=case,method=method,valid=result['validation']['pass'],
                errors=result['validation']['errors'][:3],metrics=result['metrics']),
                ensure_ascii=False,allow_nan=False),flush=True)
    with (args.output_dir/'results.json').open('x',encoding='utf-8') as stream:
        json.dump(dict(config_id=config['config_id'],results=results),stream,ensure_ascii=False,indent=2,allow_nan=False)
    fields=('case','method','completed_at_H','completion_fraction_at_H','AUC_H','makespan_s',
        'attempts','retries','same_pair_retries','releases','short_pause_false_releases','end_reason','cpu_wall_s')
    with (args.output_dir/'results.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for result in results:
            m=result['metrics']
            writer.writerow(dict(case=result['case_id'],method=result['method'],completed_at_H=m['completed_count_at_H'],
                completion_fraction_at_H=m['completion_fraction_at_H'],AUC_H=m['completion_auc_at_H'],
                makespan_s=m['makespan_s'],attempts=m['attempt_count'],retries=m['retry_count'],
                same_pair_retries=m['same_pair_retry_count'],releases=m['release_count'],
                short_pause_false_releases=m['short_pause_false_release_count'],end_reason=m['end_reason'],cpu_wall_s=m['cpu_wall_s']))
    return int(any(not r['validation']['pass'] or r['metrics']['end_reason']=='implementation_error' for r in results))


if __name__=='__main__':raise SystemExit(main())

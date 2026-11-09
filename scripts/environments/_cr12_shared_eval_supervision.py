"""Explicit shared evaluation admission, reusing the original owned supervisor."""
from pathlib import Path
import _cr12_multi_robot_supervision as prior
import _cr12_shared_eval_profile as contract

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_shared_evaluation.py'
SELF='scripts/environments/supervise_cr12_shared_evaluation.py'
FIRST_REASON='bounded_immutable_shared_scenario_nearest_evaluation'
COMMON=prior.COMMON+('shared_evaluation_references',)
REFERENCES=(
 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261030/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_PLAN.md',
 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/shared_fixture.json',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_route_inputs.json',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan_02.json',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/business_cpu_06.json',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_cpu_04.json',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_cpu_05.json',
 'logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metric_schema.json')
NEW_SOURCES={ENTRY,SELF,'scripts/environments/_cr12_shared_eval_supervision.py',
 'scripts/environments/_cr12_shared_eval_profile.py','scripts/environments/_cr12_shared_task_scenario.py',
 'scripts/environments/_cr12_shared_evaluation_provider.py','scripts/environments/_cr12_shared_evaluation.py',
 'scripts/environments/_cr12_shared_evaluation_stream.py',
 'scripts/environments/configs/cr12_shared_task_m2n4_development_v1.json'}
REQUIRED=prior.REQUIRED|prior.HANDOFF_CPU_SOURCES|NEW_SOURCES
require,sha,exact,read_json=prior.require,prior.sha,prior.exact,prior.read_json

def required_cpu_inputs(frozen):
    return {p for p in NEW_SOURCES if p.endswith('.py')}

def read_prior(frozen):
    refs=frozen.get('shared_evaluation_references') or {}
    require(set(refs)==set(REFERENCES),'Exact accepted shared scenario and backend references required')
    for name,digest in refs.items():require(sha(ROOT/name)==digest,'Bound shared reference changed: '+name)
    return True

def cpu_source_map(report):
    """Accept the two actual CPU record formats without inventing a rerun.

    Some route records bind an after-test snapshot only; their scope remains
    exactly that. When before/after observations exist, both must agree for
    every initially observed source. All returned versions are checked against
    current bytes and frozen admission by the original validator.
    """
    # The standalone common-clock runner stores unittest failures and errors
    # together under failures. Accept that actual format without rewriting its
    # immutable result, while retaining the usual separate-errors contract.
    standalone=type(report.get('tests')) is int and report['tests']>0 and 'errors' not in report
    require(report.get('status')=='PASS' and (standalone or report.get('errors')==[]) and report.get('failures')==[],
        'Shared CPU result is not PASS')
    require(not report.get('forbidden_imports') and not any(report.get(k,0) for k in
        ('apps_created','native_operations','physics_steps','cuda_operations')),'Shared CPU evidence crossed its scope')
    sources=report.get('source_sha256_after',report.get('source_sha256'))
    require(type(sources) is dict and bool(sources),'CPU source version map missing')
    before=report.get('source_sha256_before')
    if before is not None:
        require(type(before) is dict and all(sources.get(k)==v for k,v in before.items()),'CPU source changed during check')
    require(report.get('source_hashes_unchanged',True) is True,'CPU reported source drift')
    return sources

def validate_frozen(frozen,*,index=None):
    require(frozen.get('profile',{}).get('method')=='nearest','Only nearest is authorized for a real App')
    return prior.validate_frozen(frozen,index=index,contract=contract,required=REQUIRED,
        reference_validator=read_prior,first_reason=FIRST_REASON,cpu_inputs=required_cpu_inputs(frozen),
        cpu_report_validator=cpu_source_map)

def same_execution(left,right):
    return all(exact(left.get(k),right.get(k)) for k in COMMON+('direct_input_sha256',))

def admit_case(index,frozen,state,*,shared):
    require(index==len(state)+1 and index<=2 and all(v['events'][-1]=='completed' for v in state.values())
        and shared.cumulative_tree_seconds(state)<23000,'Shared App/tree budget or reservation unresolved')
    read_prior(frozen);reason=frozen['recovery_reason']
    if index==1:
        require(reason['kind']==FIRST_REASON,'Explicit first shared nearest purpose required');return
    old=read_json(shared.attempt_path(index-1)/'preflight.json')
    outer=read_json(shared.attempt_path(index-1)/'supervisor_result.json')
    require(outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids')==[]
        and outer.get('owned_remainder_status')=='OWNED_REMAINDER_ZERO'
        and outer.get('milestone_stop_required') is False,'Prior actual result forbids another App')
    require(all(exact(old.get(k),frozen.get(k)) for k in COMMON),'Repair changed approved execution conditions')
    if reason['kind']=='same_configuration_constructor_recovery':
        require(outer.get('constructor_recovery_eligible') is True and old['direct_input_sha256']==frozen['direct_input_sha256'],
            'Same-configuration constructor recovery not established');return
    require(reason['kind']=='reviewed_engineering_fix' and outer.get('engineering_recovery_eligible') is True,
        'Only evidenced ordinary engineering recovery is allowed')
    before,after=old['direct_input_sha256'],frozen['direct_input_sha256'];repair=reason.get('repair') or {}
    changed=sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p))
    require(bool(changed) and repair.get('changed_paths')==changed
        and repair.get('reference_sha256')=={p:before.get(p) for p in changed}
        and repair.get('current_sha256')=={p:after.get(p) for p in changed}
        and repair.get('physical_contract_unchanged') is True,'Repair needs exact source delta and unchanged physical contract')
    prior.mounted.review(repair.get('evidence'))

def interval_contract(callbacks=None):return prior.interval_contract(callbacks,contract=contract)
def raw_checks(entry,attempt,*,shared):return prior.raw_checks(entry,attempt,shared=shared,contract=contract)
def completion_checks(entry,outer,attempt,*,shared):
    return prior.completion_checks(entry,outer,attempt,shared=shared,contract=contract,reference_validator=read_prior)

def outcome(entry,outer):
    value=prior.outcome(entry,outer)
    failure=(entry.get('runtime') or {}).get('first_failure') or next(iter(entry.get('failures') or []),{})
    unresolved=outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids',[])!=[]
    # A valid physical prefix is preserved; it does not make an unrelated
    # Python import/index/serialization failure a new physical falsifier.
    physical=failure.get('category') in ('MOBILE_NATIVE','PHYSICS_GUARD','MOUNTED_GEOMETRY_FAILURE',
        'MOTION_START_ADMISSION_NOT_ESTABLISHED','PLANAR_MOTION_START_ADMISSION_NOT_ESTABLISHED',
        'ORIGINAL_MOTION_GUARD_FAILURE','TASK_STATION_PLANAR_RESPONSE_FAILED','TASK_STATION_ENDPOINT_FAILED',
        'CURRENT_HOLD','CAMERA_REQUEST_FAILED','CAPTURE_REQUEST_FAILED','BUDGET_OR_CLOSEOUT_FAILURE')
    engineering=bool(not outer.get('advance_allowed') and not unresolved and not physical
        and failure.get('type') in ('KeyError','AttributeError','NameError','UnboundLocalError','TypeError',
                                  'IndexError','ImportError','ModuleNotFoundError','OSError'))
    if engineering:
        value.update(milestone_state='RECOVERY_PENDING',milestone_stop_required=False,
            milestone_reason='shared_ordinary_engineering_repair',engineering_recovery_eligible=True)
    value['shared_evaluation_status']='PASS' if outer.get('advance_allowed') is True else 'NOT_ESTABLISHED'
    return value

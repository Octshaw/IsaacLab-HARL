"""M2 admission and post-owned-exit incremental review; no full raw hydration."""
from __future__ import annotations
import copy
import hashlib
import json
import math
from pathlib import Path
import _cr12_multi_robot_profile as contract
import _cr12_multi_robot_scene as scene
import _cr12_mounted_transfer_supervision as mounted
import _cr12_mounted_drive_supervision as drive
import _cr12_role_aware_closeout as closeout
from _cr12_policy_startup_recovery import recovery_manifest

ROOT=contract.ROOT
ENTRY='scripts/environments/run_cr12_multi_robot_baseline.py'
SELF='scripts/environments/supervise_cr12_multi_robot_baseline.py'
HELPER='scripts/environments/_cr12_multi_robot_supervision.py'
NEW_CPU_SOURCES={ENTRY,SELF,HELPER,'scripts/environments/supervise_cr12_carrier_poisson_reference.py',
    'scripts/environments/_cr12_two_task_run_group.py','scripts/environments/_cr12_mounted_numpy_adapter.py',
    'scripts/environments/_cr12_mounted_transfer_scene.py','scripts/environments/_cr12_sleep_off_override.py'}|{
    'scripts/environments/_cr12_multi_robot_'+name+'.py' for name in
    ('profile','fixture','scene','native','runtime','control','bridge','camera','stream','review','business_review',
     'numeric_review','provenance_review')}
REQUIRED=set(mounted.REQUIRED)|NEW_CPU_SOURCES|{
    'scripts/environments/_cr12_supervision_persistence.py','scripts/environments/_cr12_compact_evidence.py',
    'scripts/environments/_cr12_compact_closeout_io.py','scripts/environments/_cr12_arm_positioning_adapter.py',
    'scripts/environments/_cr12_arm_positioning_session.py','scripts/environments/_cr12_task_station_planar_contract.py',
    'scripts/environments/_cr12_acceleration_diagnostic_contract.py'}
NEW_CPU_TESTS={'source/isaaclab_tasks/test/test_cr12_multi_robot_'+name+'.py' for name in
    ('bridge','control','native','numeric_review','provenance_review','review','dispatcher',
     'source_dispatch','stream','supervision')}
REQUIRED|=NEW_CPU_TESTS
COMMON=tuple(k for k in mounted.COMMON if k!='minimal_carrier_reference')+('run_group','multi_robot_references','handoff_references')
FIRST_REASON='bounded_shared_world_multi_robot_baseline'
ENTRY_DECLARATION_ERROR='Independent execution cannot inherit diagnostic tools or old qualification fields'
HANDOFF_TIMEOUT_MESSAGE='Current native callback/source/durable release did not arrive within original owner wait'
HANDOFF_REPAIR_ACTION='move_first_route_planning_to_same_c2_main_thread_before_next_update_v1'
HANDOFF_REPAIR_SCHEMA='cr12_m2_c2_first_dispatch_timeout_reclassification_v1'
REFERENCES=(
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261029/CR12_FIXED_SCALE_MULTI_ROBOT_BASELINE_INTEGRATION_PLAN.md',
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261028/CR12_TWO_TASK_ENGINEERING_RECOVERY_AND_RUNTIME_REPORT.md',
    'logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/fixture_geometry.json',
    'logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/budget_plan_02.json',
    'logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/cpu_final02.json',
    'logs/scan_assignment/20261028_cr12_two_task_recovery/repro/two_task_business_facts.json',
    'logs/scan_assignment/20261028_cr12_two_task_recovery/repro/native_resource_facts.json')
HANDOFF_CPU_TESTS={'source/isaaclab_tasks/test/test_cr12_multi_robot_'+name+'.py' for name in
    ('handoff','handoff_review','handoff_supervision','preapp','offline_import',
     'source_dispatch','dispatcher','control','supervision')}
HANDOFF_CPU_SOURCES={'scripts/environments/_cr12_multi_robot_handoff.py',
    'scripts/environments/_cr12_multi_robot_handoff_review.py','scripts/environments/run_cr12_carrier_transfer.py'}
HANDOFF_REFERENCES=(
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261030/CR12_FIXED_SCALE_MULTI_ROBOT_BASELINE_INTEGRATION_RUNTIME_REPORT.md',
    'logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/post_attempt02_entry_diagnosis.md',
    'logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/post_attempt02_timeline_findings.md',
    'logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/attempt02_independent_review_recovery_01.json',
    'logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/actual_facts_02.json')
sha,read_json,read_rows,exact=mounted.sha,mounted.read_json,mounted.read_rows,mounted.exact
require=mounted._require

def required_cpu_inputs(frozen):
    """New handoff authorization uses targeted current Q, not old numerical suites.

    REQUIRED still freezes the complete production/source closure. A source
    binding does not claim every historical method was rerun; CPU reports keep
    their selected methods and accepted prior references remain separate.
    """
    from _cr12_two_task_run_group import is_multi_robot_handoff_group
    if is_multi_robot_handoff_group(frozen):
        values=NEW_CPU_SOURCES|HANDOFF_CPU_SOURCES|HANDOFF_CPU_TESTS
        if (frozen.get('recovery_reason') or {}).get('handoff_timeout_reclassification') is not None:
            values=values|{'source/isaaclab_tasks/test/test_cr12_multi_robot_handoff_recovery.py'}
        return values
    return NEW_CPU_SOURCES|NEW_CPU_TESTS


def read_prior(frozen):
    refs=frozen.get('multi_robot_references') or {}
    require(set(refs)==set(REFERENCES),'Exact accepted design and small runtime references required')
    for name,digest in refs.items():require(sha(ROOT/name)==digest,'Bound direct reference changed: '+name)
    from _cr12_two_task_run_group import is_multi_robot_handoff_group
    if is_multi_robot_handoff_group(frozen):
        handoff=frozen.get('handoff_references') or {}
        require(set(handoff)==set(HANDOFF_REFERENCES),'Exact accepted M2 failure-prefix small references required')
        for name,digest in handoff.items():require(sha(ROOT/name)==digest,'Bound handoff reference changed: '+name)
    # User acceptance is not silently converted into a new historical review.
    # This validates only their byte identity; no old raw is opened or decoded.
    return True

def validate_frozen(frozen,*,index=None,contract=contract,required=None,reference_validator=None,first_reason=FIRST_REASON,cpu_inputs=None,cpu_report_validator=None):
    from _cr12_two_task_run_group import validate_run_group
    validate_run_group(frozen,candidate_contract=contract)
    actual=frozen.get('attempt_index');case=contract.require_case(frozen.get('case_id'))
    require(frozen.get('candidate')==contract.CANDIDATE and frozen.get('run_role')==case
        and type(actual) is int and 1<=actual<=contract.LIMITS['apps'] and (index is None or index==actual)
        and frozen.get('cpu_checks_passed') is True,'M2 identity/CPU/App bound differs')
    expected=dict(profile=contract.profile_manifest(),protocol=contract.protocol_manifest(),
        observation_contract=contract.observation_contract(),motion_contract=contract.motion_contract(),
        scene_contract=contract.scene_contract(),geometry_contract=scene.geometry_contract(**(dict(scenario=contract.load_scenario()) if getattr(contract,'SHARED_TASK_EVALUATION',False) else {})),
        backend_contract=contract.backend_contract(),limits=contract.limits(),
        startup_recovery=recovery_manifest(),execution_conditions=contract.execution_conditions())
    for key,value in expected.items():require(exact(frozen.get(key),value),'M2 frozen contract differs: '+key)
    for key in ('capture_plan','native_supplement','diagnostic_contract','r1_attempt','r1_reference',
        'historical_init_reference','init_attempt','init_reference','closeout_recovery','minimal_carrier_reference'):
        require(key not in frozen,'M2 forbids inherited experiment reservation: '+key)
    require(frozen.get('diagnostic_environment',{})=={},'M2 requires original uninstrumented execution')
    closeout.validate_policy(frozen.get('closeout_policy'),frozen.get('helper_images'))
    for value in frozen['helper_images'].values():require(sha(value['path'])==value['sha256'],'Helper image changed')
    reason=frozen.get('recovery_reason') or {}
    require(reason.get('kind') in (first_reason,'reviewed_engineering_fix','same_configuration_constructor_recovery')
        and reason.get('previous_attempt')==actual-1,'Explicit M2 first purpose/recovery binding required')
    for key in ('purpose','change','falsifier','semantic_impact'):
        require(type(reason.get(key)) is str and bool(reason[key].strip()),'Missing reason '+key)
    mounted.review(reason.get('previous_evidence'))
    require((REQUIRED if required is None else required)<=set(frozen.get('direct_input_sha256') or {}),'M2 required direct source bindings missing')
    for key in ('direct_input_sha256','installed_source_sha256','asset_sha256','cpu_evidence_sha256'):
        values=frozen.get(key);require(type(values) is dict and bool(values),'Missing '+key)
        for name,digest in values.items():
            path=Path(name)
            if key=='installed_source_sha256':require(path.is_absolute(),'Installed source needs absolute path')
            path=path if path.is_absolute() and key in ('installed_source_sha256','asset_sha256') else mounted.repository_path(name)
            require(sha(path)==digest,'Frozen input changed: '+name)
    covered=set()
    for name in frozen['cpu_evidence_sha256']:
        if Path(name).suffix!='.json':continue
        report=read_json(mounted.repository_path(name))
        if cpu_report_validator is None:
            require(report.get('status')=='PASS' and report.get('errors')==[] and report.get('failures')==[]
                and report.get('source_hashes_unchanged',report.get('source_bytes_unchanged_during_check')) is True,
                'M2 CPU report is not stable PASS')
            source_map=report['source_sha256']
        else:source_map=cpu_report_validator(report)
        for source,digest in source_map.items():
            path=Path(source);path=path if path.is_absolute() else mounted.repository_path(source)
            relative=path.resolve().relative_to(ROOT).as_posix()
            require(sha(path)==digest and frozen['direct_input_sha256'].get(relative)==digest,'CPU source binding differs: '+relative)
            covered.add(relative)
    require((required_cpu_inputs(frozen) if cpu_inputs is None else cpu_inputs)<=covered,'M2 implementation or formal Q lacks current CPU binding')
    (read_prior if reference_validator is None else reference_validator)(frozen)
    return True

def same_execution(left,right):return all(exact(left.get(k),right.get(k)) for k in COMMON+('direct_input_sha256',))

def admit_case(index,frozen,state,*,shared):
    """The sole recovery uses existing saved review; never decode an old raw again."""
    require(index==len(state)+1 and index<=2 and all(v['events'][-1]=='completed' for v in state.values())
        and shared.cumulative_tree_seconds(state)<9000,'M2 App/tree budget or reservation unresolved')
    read_prior(frozen);reason=frozen['recovery_reason']
    if index==1:
        require(reason['kind']==FIRST_REASON,'Explicit first M2 purpose required');return
    old=read_json(shared.attempt_path(index-1)/'preflight.json')
    outer=read_json(shared.attempt_path(index-1)/'supervisor_result.json')
    reclassified=False
    if reason.get('handoff_timeout_reclassification') is not None:
        record=reason['handoff_timeout_reclassification'];path=mounted.repository_path(record['path'])
        actual=reclassify_handoff_timeout(shared.attempt_path(index-1))
        require(index==2 and reason['kind']=='reviewed_engineering_fix'
            and record.get('action')==HANDOFF_REPAIR_ACTION and sha(path)==record.get('sha256')
            and exact(read_json(path),actual) and actual['engineering_recovery_eligible'],
            'Only the exact reviewed first-dispatch C2 handoff repair may use this recovery slot')
        reclassified=True
    if reason.get('entry_preflight_reclassification') is not None:
        record=reason['entry_preflight_reclassification'];path=mounted.repository_path(record['path'])
        actual=reclassify_entry_preflight(shared.attempt_path(index-1))
        require(index==2 and reason['kind']=='reviewed_engineering_fix' and 'diagnostic_environment' not in frozen
            and sha(path)==record['sha256'] and exact(read_json(path),actual) and actual['engineering_recovery_eligible'],
            'Exact immutable entry-declaration reclassification required')
        reclassified=True
    require(outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids')==[]
        and outer.get('owned_remainder_status')=='OWNED_REMAINDER_ZERO'
        and (outer.get('milestone_stop_required') is False or reclassified),'Prior actual result forbids another App')
    require(all(exact(old.get(k),frozen.get(k)) for k in COMMON),'Repair altered frozen physical conditions')
    if reason['kind']=='same_configuration_constructor_recovery':
        require(outer.get('constructor_recovery_eligible') is True and old['direct_input_sha256']==frozen['direct_input_sha256'],
            'Same-configuration constructor recovery not established');return
    require(reason['kind']=='reviewed_engineering_fix' and (outer.get('engineering_recovery_eligible') is True or reclassified),
        'Only evidenced ordinary engineering recovery is allowed')
    before,after=old['direct_input_sha256'],frozen['direct_input_sha256'];repair=reason.get('repair') or {}
    changed=sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p))
    require(bool(changed) and repair.get('changed_paths')==changed and repair.get('reference_sha256')=={p:before.get(p) for p in changed}
        and repair.get('current_sha256')=={p:after.get(p) for p in changed} and repair.get('physical_contract_unchanged') is True,
        'Engineering repair must bind exact source delta without changing physical contract')
    mounted.review(repair.get('evidence'))

def handoff_timeout_recovery_checks(entry,outer,end,frozen,cache,window,ledger,roles):
    """Exact saved C2 engineering diagnosis; never a generic timeout exception."""
    runtime=entry.get('runtime') or {};multi=runtime.get('multi_robot') or {}
    counts=(multi.get('business') or {}).get('counts') or {};slots=multi.get('slots') or []
    first=runtime.get('first_failure') or {};physics=runtime.get('physics') or {}
    result=cache.get('result') or {};transport=result.get('transport') or {};events=transport.get('event_counts') or {}
    handoff=result.get('handoff') or {};byseq={row.get('journal_sequence'):row for row in window.get('rows',[])}
    def at(sequence,event,**values):
        row=byseq.get(sequence,{})
        return row.get('event')==event and all(row.get(key)==value for key,value in values.items())
    def clock2(value):return isinstance(value,dict) and value.get('pre_count')==value.get('post_count')==2 and value.get('pending')==0
    known=end.get('known_facts') or {};records=known.get('owned_process_exit_records') or []
    core=[row for row in roles if row.get('event')=='core_normal_exit_observed'];closing=outer.get('closeout_started_elapsed_s')
    primary=dict(category='M2_HANDOFF_NOT_ESTABLISHED',where='m2_current_boundary_handoff',
        type='ReferenceFailure',message=HANDOFF_TIMEOUT_MESSAGE)
    native=entry.get('native_errors') or []
    return dict(
        exact_identity=entry.get('candidate')==outer.get('candidate')==frozen.get('candidate')==contract.CANDIDATE
            and frozen.get('attempt_index')==1 and frozen.get('run_group',{}).get('group_id')=='20261030_cr12_m2_handoff_recovery',
        exact_primary=all(first.get(key)==value for key,value in primary.items()) and clock2(first.get('clock')),
        exactly_two_initial_boundaries=physics==dict(started=2,completed=2,pending=0,initialization_completed=2,
            measurement_completed=0,drain_completed=0,total_completed=2)
            and multi.get('common_source_boundaries')==multi.get('common_scene_updates')==2,
        no_motion_target=entry.get('target_attempts')==runtime.get('target_attempts')==runtime.get('target_returns')==0
            and runtime.get('source_calls',{}).get('target')==0 and len(slots)==2
            and [slot.get('robot_id') for slot in slots]==[0,1]
            and all(all(slot.get(key)==0 for key in ('carrier_attempts','carrier_returns','route_submitted','route_completed'))
                and all(value==0 for api,value in (slot.get('adapter',{}).get('calls') or {}).items() if '.set_' in api)
                and slot.get('adapter',{}).get('arm_positioning',{}).get('transactions')==0 for slot in slots),
        no_D12_or_completion=all(counts.get(key)==0 for key in ('blocks_completed','business_intervals','finalize_count',
            'completion_count','receipt_count','camera_retire_count','adapter_retire_count','logical_rebuild_count','terminal_ack_count'))
            and counts.get('baseline_calls')==counts.get('claim_batches')==1 and counts.get('bind_count')==2
            and multi.get('artifacts')==[],
        exact_cache_prefix=transport.get('integrity_verified') is True and transport.get('decode_passes')==1
            and transport.get('rows')==346 and result.get('physical_decision_obtained') is False
            and (result.get('native') or {}).get('verified') is True and handoff.get('verified') is True
            and handoff.get('complete') is False and handoff.get('physics_pre')==handoff.get('physics_post')==2,
        one_c1_service_permission=events.get('m2_main_service_enter')==events.get('m2_main_service_done')==events.get('m2_next_update_permitted')==1
            and events.get('m2_outer_enter')==events.get('physics_pre')==events.get('physics_post')==2
            and events.get('m2_interval',0)==events.get('m2_block_complete',0)==events.get('m2_outer_unadmitted_native',0)==0,
        exact_targeted_range=window.get('scope')=='ONE_TARGETED_CURRENT_C2_RANGE_NOT_A_SECOND_COMPLETE_REVIEW'
            and window.get('raw_full_redecode') is False and window.get('historical_raw_reads')==0
            and window.get('cached_raw_sha256')==transport.get('file_sha256')
            and window.get('sequence_from')==299 and window.get('sequence_through')==345
            and window.get('range_bytes_read')==window.get('byte_end',0)-window.get('byte_begin',0)
            and len(byseq)==len(window.get('rows',[])),
        planning_after_timeout=at(324,'m2_slot_source',robot_id=1)
            and at(325,'m2_handoff_wait_end',outer_id=2,outcome='TIMEOUT') and clock2(byseq.get(325,{}).get('clock'))
            and at(328,'m2_next_update_blocked',outer_id=2,reason='STOP_OR_FAILURE')
            and at(330,'task_station_planar_admission',robot_id=0) and at(331,'m2_route_begin',robot_id=0,task_id=0)
            and at(332,'task_station_planar_admission',robot_id=1) and at(333,'m2_route_begin',robot_id=1,task_id=2)
            and at(334,'sequential_deferred_failure') and byseq.get(334,{}).get('failure')==primary,
        held_zero_and_original_resource=bool(records) and records==outer.get('owned_process_exit_records')
            and all(row.get('actual_exit_code')==0 for row in records)
            and known.get('all_owned_processes_exited') is True and known.get('remaining_owned_pids')==[]
            and known.get('owned_process_identities_complete') is True and known.get('forced_termination_any') is False
            and outer.get('resource_closeout_pass') is True and outer.get('core_exit_status')=='CORE_NATURAL_EXIT_PASS'
            and outer.get('owned_remainder_status')=='OWNED_REMAINDER_ZERO' and outer.get('supervisor_errors')==[],
        actual_core_observation=len(core)==1 and type(closing) in (int,float)
            and closing<=core[0].get('observed_at',float('inf'))<=closing+frozen['closeout_policy']['core_wait_s'],
        original_STOP_preserved=outer.get('classification')=='MILESTONE_STOP' and outer.get('milestone_stop_required') is True
            and outer.get('engineering_recovery_eligible') is False and outer.get('supervisor_exit_code')==1,
        one_charged_attempt=len(ledger)==3 and [row.get('event') for row in ledger]==['reserved','process_created','completed']
            and all(row.get('attempt_index')==1 for row in ledger) and ledger[1].get('app_budget_consumed')==1
            and ledger[-1].get('remaining_app_slots')==end.get('remaining_app_slots')==1
            and ledger[-1].get('elapsed_seconds')==outer.get('elapsed_seconds')==end.get('cumulative_tree_s')
            and end.get('remaining_cumulative_tree_s')==9000-end.get('cumulative_tree_s',0),
        exact_secondary_native_error_preserved=len(native)==1 and native[0].get('source')=='omni.physx.plugin'
            and native[0].get('message')=='Subscription cannot be changed during the event call.')


def reclassify_handoff_timeout(attempt):
    """Bind the actual saved failure and one extracted range; never read a raw."""
    attempt=Path(attempt).resolve()
    require(attempt==ROOT/'logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_01',
        'Only this authorized group first C2 dispatch timeout may be supplemented')
    repro=attempt.parent/'repro'
    names=('result.json','supervisor_result.json','attempt_end.json','preflight.json','m2_independent_review.json')
    paths={name:attempt/name for name in names};saved={name:read_json(path) for name,path in paths.items()}
    window_path=repro/'attempt01_targeted_dispatch_window.json';ledger_path=repro/'app_ledger.jsonl'
    roles_path=attempt/'process_roles.jsonl';archive=repro/'attempt01_source_archive/_cr12_multi_robot_supervision.py'
    window=read_json(window_path);ledger=read_rows(ledger_path);roles=read_rows(roles_path)
    entry,outer,end,frozen,cache=(saved[name] for name in names)
    checks=handoff_timeout_recovery_checks(entry,outer,end,frozen,cache,window,ledger,roles)
    checks.update(executed_source_archived=sha(archive)==frozen['direct_input_sha256'][HELPER],
        exact_ledger_bindings=all(row.get('preflight_sha256')==sha(paths['preflight.json']) for row in ledger)
            and ledger[-1].get('supervisor_sha256')==sha(paths['supervisor_result.json'])
            and end.get('ledger_binding',{}).get('preflight_sha256')==sha(paths['preflight.json']),
        exact_cache_entry_binding=cache.get('binding',{}).get('entry_sha256')==sha(paths['result.json'])
            and cache.get('binding',{}).get('require_handoff') is True)
    bound=list(paths.values())+[window_path,ledger_path,roles_path,archive]
    return dict(schema=HANDOFF_REPAIR_SCHEMA,candidate=contract.CANDIDATE,attempt_index=1,allowed_next_attempt=2,
        repair_action=HANDOFF_REPAIR_ACTION,checks=checks,engineering_recovery_eligible=all(checks.values()),
        classifier_sha256=sha(Path(__file__)),input_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in bound},
        cached_raw_sha256=cache.get('result',{}).get('transport',{}).get('file_sha256'),
        original_verdict={key:outer.get(key) for key in ('classification','milestone_stop_required','engineering_recovery_eligible','supervisor_exit_code')},
        original_first_failure=entry.get('runtime',{}).get('first_failure'),
        secondary_native_errors=entry.get('native_errors'),native_clean_claimed=False,
        original_independent_review={key:cache.get('result',{}).get(key) for key in ('verified','complete','errors')},
        physical_stop='STOP_UNCONFIRMED',owned_attempts_consumed=1,remaining_app_slots=end.get('remaining_app_slots'),
        owned_tree_seconds_charged=end.get('cumulative_tree_s'),raw_reads=0,new_raw_decodes=0,
        historical_results_rewritten=False,recovery_scope='Only move first route planning/journaling into the existing same-C2 main service; preserve source/Ak/targets/math and the one-second owner wait.')


def entry_preflight_declaration_failure(entry,outer):
    """Exact pre-App schema error only; never a generic ValueError exemption."""
    failures=entry.get('failures') or [];failure=failures[0] if len(failures)==1 else {}
    trace=failure.get('traceback','')
    return bool(entry.get('candidate')==outer.get('candidate')==contract.CANDIDATE
        and entry.get('case_id')==outer.get('case_id')==outer.get('run_role')==contract.CASE
        and failure.get('category')=='UNCLASSIFIED_EXCEPTION' and failure.get('type')=='ValueError'
        and failure.get('message')==ENTRY_DECLARATION_ERROR
        and all(v in trace for v in ('run_cr12_mounted_transfer.py','early_preflight(',
            'run_cr12_carrier_transfer.py','reject_execution_instrumentation(',
            'run_cr12_carrier_poisson_reference.py'))
        and outer.get('stage_names')==['process_started','work_failed','simulation_stop_before']
        and outer.get('app_ready_event') is None and outer.get('total_physics') in (None,0)
        and outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids')==[]
        and outer.get('owned_remainder_status')=='OWNED_REMAINDER_ZERO'
        and outer.get('forced_termination_any') is False and outer.get('supervisor_errors')==[]
        and outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True
        and not entry.get('runtime') and not entry.get('sealed_probe') and entry.get('native_errors')==[]
        and entry.get('app_close_started') is False and entry.get('entry_exit_code')==1
        and all(entry.get(k)==0 for k in ('stage_outer_updates','playing_outer_updates','closing_outer_updates',
            'explicit_simulate_fetch_render_calls','lab_reset_calls','business_transitions','target_attempts'))
        and (outer.get('transfer_validation') or {}).get('physical_decision_obtained') is False)

def reclassify_entry_preflight(attempt):
    """Read small saved entry/owned facts; preserve old verdict and charged slot."""
    attempt=Path(attempt).resolve();require(attempt.name=='attempt_01','Only first M2 entry failure is eligible')
    entry=read_json(attempt/'result.json');outer=read_json(attempt/'supervisor_result.json')
    frozen=read_json(attempt/'preflight.json');end=read_json(attempt/'attempt_end.json')
    startup=read_rows(attempt/'startup_diagnostics.jsonl')
    ledger=read_rows(attempt.parent/'repro/app_ledger.jsonl')
    forbidden=('capture_plan','native_supplement','diagnostic_contract','closeout_recovery','r1_reference','r1_attempt','capture_reference')
    modules=('isaaclab.app','isaacsim','isaacsim.simulation_app','omni.kit.app','carb.settings','torch')
    known=end.get('known_facts') or {};binding=end.get('ledger_binding') or {};last=ledger[-1] if ledger else {}
    checks=dict(exact_entry_failure=entry_preflight_declaration_failure(entry,outer),
        sole_empty_forbidden_declaration=(type(frozen.get('diagnostic_environment')) is dict
            and frozen['diagnostic_environment']=={} and not any(k in frozen for k in forbidden)),
        exact_frozen_identity=frozen.get('candidate')==contract.CANDIDATE and frozen.get('attempt_index')==1
            and frozen.get('case_id')==frozen.get('run_role')==contract.CASE,
        startup_prefix=[r.get('sequence') for r in startup]==[0,1,2,3]
            and [r.get('stage') for r in startup]==['entry_begin','exception','exit',None]
            and all((r.get('modules') or {}).get(m,{}).get('loaded') is False for r in startup[:3] for m in modules)
            and (startup[1].get('message') or {}).get('value')==ENTRY_DECLARATION_ERROR,
        no_current_runtime_raw=not (attempt/'probe_trace.jsonl').exists(),
        held_exit_facts=known.get('all_owned_processes_exited') is True and known.get('remaining_owned_pids')==[]
            and known.get('owned_process_identities_complete') is True and known.get('forced_termination_any') is False
            and bool(known.get('owned_process_exit_records')),
        attempt_end_binding=binding==dict(attempt_index=1,case_id=contract.CASE,run_role=contract.CASE,
            preflight_sha256=sha(attempt/'preflight.json')),
        charged_completed_slot=len(ledger)==3 and [r.get('event') for r in ledger]==['reserved','process_created','completed']
            and all(r.get('attempt_index')==1 and r.get('preflight_sha256')==binding.get('preflight_sha256') for r in ledger)
            and ledger[1].get('app_budget_consumed')==1 and last.get('remaining_app_slots')==1
            and end.get('remaining_app_slots')==1 and last.get('process_created') is True,
        charged_owned_time=type(outer.get('elapsed_seconds')) in (int,float)
            and 0<outer['elapsed_seconds']<4500 and end.get('cumulative_tree_s')==outer['elapsed_seconds']
            and end.get('remaining_cumulative_tree_s')==9000-outer['elapsed_seconds']
            and last.get('elapsed_seconds')==outer['elapsed_seconds'])
    names=('result.json','supervisor_result.json','preflight.json','attempt_end.json','startup_diagnostics.jsonl')
    paths=[attempt/n for n in names]+[attempt.parent/'repro/app_ledger.jsonl']
    return dict(schema='cr12_m2_entry_preflight_reclassification_v1',candidate=contract.CANDIDATE,attempt_index=1,
        checks=checks,engineering_recovery_eligible=all(checks.values()),
        classifier_sha256=sha(Path(__file__)),input_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in paths},
        original_verdict=dict(classification=outer.get('classification'),milestone_stop_required=outer.get('milestone_stop_required'),
            engineering_recovery_eligible=outer.get('engineering_recovery_eligible')),
        recovery_scope='Remove only the empty diagnostic_environment input declaration; unchanged original rejection guard.',
        owned_attempts_consumed=1,remaining_app_slots=end.get('remaining_app_slots'),
        owned_tree_seconds_charged=end.get('cumulative_tree_s'),remaining_cumulative_tree_s=end.get('remaining_cumulative_tree_s'),
        constructor_observed=False,native_runtime_established=False,raw_decodes=0,
        resource_result='Owned remainder zero; actual exit code 1 remains failure, not natural-zero success.',
        historical_results_rewritten=False,physical_stop='STOP_UNCONFIRMED')

def interval_contract(callbacks=None,*,contract=contract):
    return dict(contract.protocol_manifest(),callback_limit=contract.SOURCE_LIMIT if callbacks is None else callbacks,native_pair_clock=True)


def expected_closeout_administrative_budget(entry,attempt):
    """Bind new raw semantics to actual supervisor/entry small records, not self-reported raw values."""
    attempt=Path(attempt)
    frozen_path=attempt/'preflight.json'
    frozen=read_json(frozen_path) if frozen_path.is_file() else {}
    selected=frozen.get('closeout_contract')
    if selected is None:
        require(entry.get('closeout_contract') is None,'Entry software contract has no frozen authorization')
        return None,None
    require(selected=='failed_closeout_v1' and entry.get('closeout_contract')==selected,
        'Entry and frozen failed-closeout contract differ')
    from _cr12_failure_closeout_contract import validate_administrative_budget,PROFILES
    packet=entry.get('failed_closeout_administrative_budget')
    validate_administrative_budget(packet)
    require(packet.get('candidate') in PROFILES and packet.get('candidate')==frozen.get('candidate')==entry.get('candidate') and packet.get('attempt_index')==1
        and Path(packet.get('attempt_path','')).resolve()==attempt.resolve()
        and Path(packet.get('run_group','')).resolve()==attempt.resolve().parent,
        'Administrative packet is for another owned attempt')
    command_path=attempt/'command.json'
    require(command_path.is_file(),'Missing actual supervisor administrative packet')
    command=read_json(command_path)
    require(command.get('closeout_contract')==selected
        and exact(command.get('failed_closeout_administrative_budget'),packet),
        'Child administrative packet differs from the actual owned supervisor')
    outer_path=attempt/'supervisor_result.json'
    if outer_path.is_file():
        outer=read_json(outer_path)
        require(outer.get('closeout_contract')==selected
            and exact(outer.get('failed_closeout_administrative_budget'),packet),
            'Post-owned supervisor administrative packet differs')
    play=entry.get('failed_closeout_play_hard_deadline_s')
    require(play is None or type(play) in (int,float) and math.isfinite(play)
        and play>=packet['supervisor_started_s'],'Invalid actual entry PLAY hard deadline')
    expected=dict(administrative_budget=copy.deepcopy(packet),play_hard_deadline_s=play)
    encoded=json.dumps(packet,sort_keys=True,allow_nan=False,separators=(',',':')).encode('utf-8')
    # The outer result is legitimately extended after review. Bind its budget
    # value, not its changing complete-file hash, so the one-pass cache can reuse.
    source_binding=dict(preflight_sha256=sha(frozen_path),command_sha256=sha(command_path),
        administrative_packet_sha256=hashlib.sha256(encoded).hexdigest(),
        expected=copy.deepcopy(expected))
    return expected,source_binding


def expected_wait_policy(entry,attempt):
    """Authorize W5 from immutable external inputs, not the raw configuration row."""
    from _cr12_failure_closeout_contract import validate_wait_policy
    attempt=Path(attempt);preflight_path=attempt/'preflight.json'
    frozen=read_json(preflight_path) if preflight_path.is_file() else {}
    selected=validate_wait_policy(frozen.get('wait_policy'),frozen.get('normal_watchdog_s'))
    entered=validate_wait_policy(entry.get('wait_policy'),entry.get('normal_watchdog_s'))
    require(selected==entered,'Entry wait policy differs from frozen authorization')
    if selected['wait_policy'] is None:return None,None
    require(frozen.get('closeout_contract')==entry.get('closeout_contract')=='failed_closeout_v1',
        'W5 requires the explicit failed-closeout contract')
    command_path=attempt/'command.json';require(command_path.is_file(),'Missing actual W5 command')
    command=read_json(command_path)
    require(validate_wait_policy(command.get('wait_policy'),command.get('normal_watchdog_s'))==selected,
        'Actual command wait policy differs')
    encoded=(command.get('child_environment_overrides') or {}).get('CR12_WAIT_POLICY_JSON')
    require(type(encoded) is str and exact(json.loads(encoded),selected),'Actual W5 child environment differs')
    argv=command.get('argv') or []
    for option,value in (('--wait-policy',selected['wait_policy']),('--normal-watchdog-s',str(selected['normal_watchdog_s']))):
        require(argv.count(option)==1 and argv.index(option)+1<len(argv)
            and argv[argv.index(option)+1]==value,'Actual W5 child argv differs: '+option)
    outer_path=attempt/'supervisor_result.json'
    if outer_path.is_file():
        outer=read_json(outer_path)
        require(validate_wait_policy(outer.get('wait_policy'),outer.get('normal_watchdog_s'))==selected,
            'Post-owned supervisor wait policy differs')
    return selected,dict(preflight_sha256=sha(preflight_path),command_sha256=sha(command_path),
        expected=copy.deepcopy(selected))


def actual_app_close_marker(attempt,outer):
    """A compact durable call-site marker survives a native process exit in close()."""
    path=Path(attempt)/'entry_trace.jsonl'
    if not path.is_file():return dict(observed=False,reason='MISSING_COMPACT_ENTRY_TRACE')
    rows=[row for row in read_rows(path) if row.get('event')=='closeout_timing'
        and row.get('phase')=='app_close_call_begin']
    if len(rows)!=1:return dict(observed=False,reason='ACTUAL_CALL_MARKER_NOT_UNIQUE')
    row=rows[0];operation=row.get('operation') or {};started=operation.get('started_at_s')
    stamp=row.get('monotonic_seconds')
    observed=(row.get('pid')==outer.get('target_pid') and operation.get('consumer')=='APP_CLOSE'
        and operation.get('actual_attempt') is True and operation.get('status')=='RETURN_NOT_OBSERVED'
        and type(started) in (int,float) and type(stamp) in (int,float)
        and math.isfinite(started) and math.isfinite(stamp) and started<=stamp)
    return dict(observed=observed,source=path.name,sha256=sha(path),marker=copy.deepcopy(row),
        return_observed=False,scope='ACTUAL_CALL_SITE_ONLY_NOT_CLOSE_RETURN')


def raw_checks(entry,attempt,*,shared,contract=contract):
    """Exactly one current raw traversal. Missing/failed semantics remain incomplete."""
    attempt=Path(attempt);runtime=entry.get('runtime') or {};sealed=entry.get('sealed_probe') or {}
    refs=[]
    for value in (runtime,sealed):
        reference=value.get('raw_evidence_ref')
        if isinstance(reference,dict) and reference not in refs:refs.append(reference)
    if not refs:
        return dict(complete=False,verified=False,compact_seal_verified=False,errors=['No authenticated current raw prefix'],
            physical_decision_obtained=False,sequential_legacy={},sequential_failure_prefix={},raw_decodes=0)
    identity=refs[0]['identity']
    require(all(r['identity']==identity for r in refs),'Current raw prefix identities differ')
    require(identity==dict(attempt=str(attempt.resolve()),attempt_index=int(attempt.name.rsplit('_',1)[1]),
        profile=contract.CANDIDATE,case_id=contract.CASE),'Raw writer identity does not belong to this M2 attempt')
    path=attempt/'probe_trace.jsonl';stat=path.stat();cache=attempt/'m2_independent_review.json'
    from _cr12_two_task_run_group import is_multi_robot_handoff_group
    handoff_required=getattr(contract,'SHARED_TASK_EVALUATION',False) or is_multi_robot_handoff_group(dict(run_group={'group_id':attempt.parent.name}))
    binding=dict(entry_sha256=sha(attempt/'result.json'),prefixes=refs,raw_bytes=stat.st_size,
        raw_mtime_ns=stat.st_mtime_ns,raw_path=path.name)
    if handoff_required:binding['require_handoff']=True
    expected_admin,admin_binding=expected_closeout_administrative_budget(entry,attempt)
    if admin_binding is not None:binding['failed_closeout_administrative_binding']=admin_binding
    expected_wait,wait_binding=expected_wait_policy(entry,attempt)
    if wait_binding is not None:binding['wait_policy_binding']=wait_binding
    if cache.exists():
        saved=read_json(cache)
        require(saved.get('binding')==binding,'Saved single-pass review no longer binds immutable attempt inputs')
        return dict(copy.deepcopy(saved['result']),raw_decodes_this_call=0,
            reuse_scope='persisted original single-pass result; no raw decode or new semantic claim')
    started=attempt/'m2_independent_review_started.json'
    require(not started.exists(),'Prior full review began without a final record; explicit bounded offline recovery is required')
    from _cr12_supervision_persistence import exclusive
    exclusive(started,dict(schema='cr12_m2_single_pass_review_started_v1',binding=binding,
        decoded_rows='NOT_YET_OBSERVED',one_full_traversal_reserved=True))
    from _cr12_multi_robot_review import review_attempt_raw
    review_options={'require_handoff':True} if handoff_required else {}
    if expected_admin is not None:review_options['expected_administrative_budget']=expected_admin
    if expected_wait is not None:review_options['expected_wait_policy']=expected_wait
    reviewed=review_attempt_raw(path,identity=identity,expected_prefixes=tuple(refs),**review_options)
    transport=reviewed.get('transport') or {}
    verified=reviewed.get('verified') is True
    result=dict(reviewed,complete=verified and reviewed.get('complete') is True,
        compact_seal_verified=transport.get('integrity_verified') is True,
        errors=copy.deepcopy(reviewed.get('errors',transport.get('errors',[]))),raw_decodes=transport.get('decode_passes',0),
        raw_decodes_this_call=transport.get('decode_passes',0),
        sequential_legacy=copy.deepcopy(reviewed.get('sequential_legacy') or {}),
        sequential_failure_prefix=copy.deepcopy(reviewed.get('sequential_failure_prefix') or {}))
    exclusive(cache,dict(schema='cr12_m2_single_pass_review_record_v1',binding=binding,result=result))
    return result

def import_failure_review_checks(entry,outer,error,started,end,*,entry_sha256,raw_stat,identity):
    """Admission for the recorded import failure before stream review began."""
    trace=error.get('traceback','');binding=started.get('binding') or {};refs=[]
    for value in (entry.get('runtime') or {},entry.get('sealed_probe') or {}):
        ref=value.get('raw_evidence_ref')
        if isinstance(ref,dict) and ref not in refs:refs.append(ref)
    known=end.get('known_facts') or {}
    return dict(exact_import_failure=error.get('phase')=='OFFLINE_REVIEW'
        and error.get('type')=='ModuleNotFoundError' and error.get('message')=="No module named 'omni.kit'"
        and error.get('physical_attempt_end_recorded') is True and error.get('official_supervisor_exit_code')==1
        and all(t in trace for t in ('from _cr12_multi_robot_review import review_attempt_raw',
            'from _cr12_multi_robot_business_review import BusinessCameraSink',
            'from isaaclab_tasks.direct.scan_mobile_manipulator.solvers.nearest_solver import NearestAssignmentSolver'))
        and 'in review_attempt_raw' not in trace and 'in review_stream' not in trace,
        reserved_before_decode=started.get('schema')=='cr12_m2_single_pass_review_started_v1'
            and started.get('decoded_rows')=='NOT_YET_OBSERVED' and started.get('one_full_traversal_reserved') is True,
        exact_entry_prefix_binding=bool(refs) and all(r.get('identity')==identity for r in refs)
            and binding==dict(entry_sha256=entry_sha256,prefixes=refs,raw_path='probe_trace.jsonl',
                raw_bytes=raw_stat['bytes'],raw_mtime_ns=raw_stat['mtime_ns']),
        owned_physical_end=known.get('all_owned_processes_exited') is True and known.get('remaining_owned_pids')==[]
            and known.get('owned_process_identities_complete') is True and bool(known.get('owned_process_exit_records')),
        original_offline_error=outer.get('candidate')==contract.CANDIDATE and outer.get('attempt')==2
            and outer.get('classification')=='SUPERVISOR_REVIEW_ERROR' and outer.get('review_status')=='ERROR',
        no_further_app=end.get('remaining_app_slots')==outer.get('remaining_app_slots')==0
            and (end.get('ledger_binding') or {}).get('attempt_index')==2)

def review_import_failure_once(attempt,cpu_evidence):
    """Explicit first full decode after the proven import-before-open failure.

    This path never writes the original review, supervisor, ledger, or physical
    result. The new fixed reservation prohibits repeating a partial/full decode.
    """
    attempt=Path(attempt).resolve()
    require(attempt==contract.OUTPUT/'attempt_02','Only the current exhausted-budget attempt is in scope')
    repro=attempt.parent/'repro';reserved=repro/'attempt02_import_recovery_started_01.json'
    cache=repro/'attempt02_independent_review_recovery_01.json';failed=repro/'attempt02_import_recovery_error_01.json'
    require(not any(p.exists() for p in (reserved,cache,failed)) and not (attempt/'m2_independent_review.json').exists(),
        'Full offline recovery was already reserved or a prior full review exists')
    names=('result.json','supervisor_result.json','review_error.json','m2_independent_review_started.json','attempt_end.json','preflight.json')
    paths={name:attempt/name for name in names};saved={name:read_json(path) for name,path in paths.items()}
    entry,outer=saved['result.json'],saved['supervisor_result.json']
    identity=dict(attempt=str(attempt),attempt_index=2,profile=contract.CANDIDATE,case_id=contract.CASE)
    raw=attempt/'probe_trace.jsonl';stat=raw.stat()
    checks=import_failure_review_checks(entry,outer,saved['review_error.json'],saved['m2_independent_review_started.json'],
        saved['attempt_end.json'],entry_sha256=sha(paths['result.json']),raw_stat=dict(bytes=stat.st_size,mtime_ns=stat.st_mtime_ns),identity=identity)
    require(all(checks.values()),'Import-before-open recovery facts differ: '+str(checks))
    cpu_path=Path(cpu_evidence).resolve();require(cpu_path.parent==repro,'Current offline CPU report required')
    cpu=read_json(cpu_path)
    require(cpu.get('status')=='PASS' and cpu.get('scope')=='CPU_OFFLINE_IMPORT_WITHOUT_TASK_NAMESPACE'
        and cpu.get('source_hashes_unchanged') is True and cpu.get('forbidden_imports')==[]
        and cpu.get('namespace_stubs_created')==0 and cpu.get('actual_raw_reads')==0,
        'Standalone offline import CPU evidence missing')
    bound=cpu.get('source_sha256') or {}
    require({HELPER,'scripts/environments/_cr12_multi_robot_business_review.py',
        'scripts/environments/_cr12_multi_robot_review.py','source/isaaclab_tasks/test/test_cr12_multi_robot_offline_import.py'}<=set(bound),
        'Standalone CPU coverage omits repaired production review')
    for name,digest in bound.items():require(sha(mounted.repository_path(name))==digest,'Offline CPU source changed: '+name)
    # Import before reserving: another import failure must not be mistaken for
    # an entered stream. The only stream call is below the exclusive record.
    from _cr12_multi_robot_review import review_attempt_raw
    from _cr12_supervision_persistence import exclusive
    immutable={path.relative_to(ROOT).as_posix():sha(path) for path in paths.values()}
    prefixes=saved['m2_independent_review_started.json']['binding']['prefixes']
    record=dict(schema='cr12_m2_import_before_decode_recovery_v1',checks=checks,original_inputs=immutable,
        cpu_evidence=dict(path=cpu_path.relative_to(ROOT).as_posix(),sha256=sha(cpu_path)),
        original_reservation=saved['m2_independent_review_started.json'],full_decode_previously_entered=False,
        monitor_tail_reads='Separate live-tail observations are not a full review; this is the first full traversal.',
        owned_facts=copy.deepcopy(saved['attempt_end.json']),
        original_runtime_first_failure=copy.deepcopy(outer.get('original_runtime_first_failure')),
        original_supervisor_classification=outer.get('classification'),original_supervisor_exit_code=1,
        apps_created=0,remaining_app_slots=0,old_artifacts_rewritten=False)
    exclusive(reserved,dict(record,state='FIRST_FULL_DECODE_RESERVED'))
    try:
        result=review_attempt_raw(raw,identity=identity,expected_prefixes=tuple(prefixes))
        unchanged=all(sha(ROOT/name)==digest for name,digest in immutable.items())
        require(unchanged,'Immutable original small result changed during supplemental review')
        record.update(state='SUPPLEMENTAL_REVIEW_RECORDED',result=result,original_small_artifacts_unchanged=unchanged,
            full_decode_passes=(result.get('transport') or {}).get('decode_passes'))
        exclusive(cache,record)
        return record
    except BaseException as exc:
        exclusive(failed,dict(record,state='SUPPLEMENTAL_REVIEW_ERROR',error=dict(type=type(exc).__name__,message=str(exc))))
        raise

def completion_checks(entry,outer,attempt,*,shared,contract=contract,reference_validator=None):
    frozen=read_json(Path(attempt)/'preflight.json');runtime=entry.get('runtime') or {}
    raw=raw_checks(entry,attempt,shared=shared,contract=contract)
    audit=shared.execution_native_audit(entry,outer,frozen)
    p=runtime.get('physics') or {};limits=contract.LIMITS
    physics=all(type(p.get(k)) is int and 0<=p[k]<=cap for k,cap in
        (('started',contract.TOTAL_PHYSICS_LIMIT),('completed',contract.TOTAL_PHYSICS_LIMIT),('initialization_completed',4),('measurement_completed',contract.BUSINESS_INTERVAL_LIMIT),('drain_completed',4)))
    physics=physics and p.get('pending')==0 and p.get('started')==p.get('completed')==p.get('total_completed') \
        and p.get('total_completed')==sum(p.get(k,99999) for k in ('initialization_completed','measurement_completed','drain_completed'))
    bounds=all(type(entry.get(k)) in (int,float) and math.isfinite(entry[k]) and 0<=entry[k]<=cap for k,cap in
        (('stage_outer_updates',limits['stage_updates']),('playing_outer_updates',limits['playing_updates']),('stage_elapsed_s',limits['stage_s']),('playing_elapsed_s',limits['playing_s'])))
    checks=dict(candidate_identity=entry.get('candidate')==contract.CANDIDATE
        and entry.get('case_id')==entry.get('run_role')==outer.get('run_role')==contract.CASE
        and exact(entry.get('profile'),contract.profile_manifest()) and exact(entry.get('protocol'),contract.protocol_manifest()),
        bound_direct_references=(read_prior if reference_validator is None else reference_validator)(frozen),shared_scene_and_native_mapping=raw.get('scene_verified') is True,
        full_independent_semantics=raw.get('complete') is True,compact_seal_integrity=raw.get('compact_seal_verified') is True,
        zero_forbidden_writes=raw.get('zero_forbidden_writes') is True,native_clean=audit['clean'],bounded_physics=physics and bounds,
        stop_and_recording=entry.get('simulation_stop_requested') is True and entry.get('simulation_stop_returned') is True
            and entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True
            and runtime.get('secondary_errors')==[] and outer.get('supervisor_errors')==[],
        source_exit_cleanup=closeout.source_cleanup_returned(entry),
        compact_recording_clean=entry.get('compact_recording_failures',[])==[] and entry.get('secondary_failures')==[],
        app_close_call_observed=entry.get('app_close_started') is True and 'app_close_begin' in (outer.get('stage_names') or []),
        frozen_inputs=outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True,
        startup=outer.get('startup_diagnostics_result',{}).get('status')=='PASS')
    roles=read_rows(Path(attempt)/'process_roles.jsonl') if (Path(attempt)/'process_roles.jsonl').exists() else []
    expected_run=None
    if frozen.get('wait_policy')=='fixed_5s_active_scope_v1':
        expected_run=dict(run_group=str(Path(attempt).resolve().parent),attempt_path=str(Path(attempt).resolve()),
            attempt_index=frozen['attempt_index'],candidate=frozen['candidate'])
        raw['actual_app_close_observation']=actual_app_close_marker(attempt,outer)
        checks['app_close_call_observed']=raw['actual_app_close_observation']['observed']
    facts=closeout.summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],roles,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=all(checks.values()),
        expected_run_identity=expected_run)
    raw.setdefault('layers',{}).update(CORE_EXIT=facts['core_exit_status'],
        RESOURCE_CLOSEOUT='PASS' if facts['resource_closeout_pass'] else 'FAIL',PHYSICAL_STOP='STOP_UNCONFIRMED')
    raw['bounded_physics']=physics and bounds
    return dict(checks=checks,protocol_records=raw,native_capture_audit=audit,role_aware_closeout=facts)

def outcome(entry,outer):
    runtime=entry.get('runtime') or {};raw=outer.get('transfer_validation') or {}
    passed=outer.get('advance_allowed') is True
    unresolved=outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids',[])!=[]
    failure=runtime.get('first_failure') or next(iter(entry.get('failures') or []),{})
    constructor=(not unresolved and 'app_constructor_begin' in (outer.get('stage_names') or [])
        and outer.get('app_ready_event') is None and 'app_ready' not in (outer.get('stage_names') or []))
    physical=bool(raw.get('physical_decision_obtained')) or failure.get('category') in (
        'MOBILE_NATIVE','PHYSICS_GUARD','MOUNTED_GEOMETRY_FAILURE','MOTION_START_ADMISSION_NOT_ESTABLISHED',
        'ORIGINAL_MOTION_GUARD_FAILURE','TASK_STATION_PLANAR_RESPONSE_FAILED','TASK_STATION_ENDPOINT_FAILED',
        'CURRENT_HOLD','CAMERA_REQUEST_FAILED','CAPTURE_REQUEST_FAILED')
    entry_declaration=entry_preflight_declaration_failure(entry,outer)
    # The message alone does not identify which forbidden field was supplied.
    # Its sole exception is the independently bound offline record admitted above.
    engineering=bool(not passed and not unresolved and not physical and failure.get('type') in (
        'KeyError','AttributeError','NameError','UnboundLocalError','TypeError','OSError'))
    stop=passed or unresolved or physical or not (constructor or engineering)
    value=drive.outcome(entry,outer,completion_reason='limited_shared_world_m2n4_complete')
    value.update(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING',milestone_stop_required=bool(stop),
        milestone_reason='limited_shared_world_m2n4_complete' if passed else 'owned_remainder_unresolved' if unresolved
            else 'valid_physical_or_business_result' if physical else 'same_configuration_constructor_recovery' if constructor
            else 'reviewed_m2_engineering_repair_only' if engineering else 'bounded_m2_stop',
        constructor_recovery_eligible=bool(constructor and not physical and not passed),engineering_recovery_eligible=engineering,
        entry_preflight_declaration_review_required=entry_declaration,
        physical_stop='STOP_UNCONFIRMED',learning='NOT_RUN',scanning='RGBA_INTERFACE_ONLY',
        multi_robot_baseline_status='PASS' if passed else 'NOT_ESTABLISHED')
    return value

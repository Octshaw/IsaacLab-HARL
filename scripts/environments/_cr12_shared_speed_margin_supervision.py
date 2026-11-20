"""Explicit v2 admission; one attempt only, including entry/construction failure."""
import _cr12_shared_eval_supervision as prior
import _cr12_shared_speed_margin_profile as contract

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_shared_speed_margin.py'
SELF = 'scripts/environments/supervise_cr12_shared_speed_margin.py'
FIRST_REASON = 'bounded_shared_nearest_active_consumption_linear_margin'
CLOSEOUT_FIRST_REASON = 'bounded_shared_nearest_failed_closeout_v1'
FIXED5S_FIRST_REASON = 'bounded_shared_nearest_fixed5s_active_scope_v1'
COMMON = prior.COMMON + ('speed_margin_references','closeout_contract','closeout_contract_manifest','closeout_references',
    'wait_policy','normal_watchdog_s','fixed5s_references')
REFERENCES = (
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261104/CR12_LINEAR_SPEED_CONTRACT_AND_PLANNING_MARGIN_REVIEW_PLAN.md',
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261104/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_RUNTIME_REPORT.md',
) + tuple('logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/' + name for name in (
    'single_margin_candidate_cpu.json', 'single_margin_candidate_compiler.diff',
    'margin_budget.json', 'source_contract_audit.json', 'route_margin_review.json',
    'reference_quantity_alignment.json', 'route_input_extract.json'))
NEW_SOURCES = prior.NEW_SOURCES | {
    ENTRY, SELF, 'scripts/environments/_cr12_shared_speed_margin_supervision.py',
    'scripts/environments/_cr12_shared_speed_margin_profile.py',
    'scripts/environments/_cr12_planning_speed_margin_policy.py',
    # Runtime resolves the active receipt validator with __import__ at first Arm use.
    # Bind it explicitly even when a selected CPU path has not entered that phase.
    'scripts/environments/_cr12_arm_positioning_contract.py',
}
NEW_TESTS = {'source/isaaclab_tasks/test/test_cr12_shared_speed_margin_' + name + '.py'
             for name in ('policy', 'budget', 'runtime', 'review', 'supervision')}
REQUIRED = prior.REQUIRED | NEW_SOURCES | NEW_TESTS
CLOSEOUT_SOURCES = {'scripts/environments/' + name + '.py' for name in (
    '_cr12_failure_closeout_contract','_cr12_multi_robot_runtime','_cr12_multi_robot_handoff',
    '_cr12_sequential_legacy_runtime','_cr12_carrier_reference_runtime','_cr12_multi_robot_camera',
    '_cr12_compact_closeout_io','_cr12_compact_evidence','_cr12_multi_robot_handoff_review',
    '_cr12_multi_robot_review','_cr12_multi_robot_supervision','_cr12_two_task_run_group','supervise_cr12_carrier_poisson_reference',
    'run_cr12_carrier_transfer','run_cr12_carrier_poisson_reference')}
CLOSEOUT_TESTS = {'source/isaaclab_tasks/test/test_cr12_failed_closeout_' + name + '.py'
    for name in ('fixture','runtime','entry_budget','persistence')} | {
    'source/isaaclab_tasks/test/test_cr12_atomic_probe_seal.py'}
FIXED5S_SOURCES = CLOSEOUT_SOURCES | {'scripts/environments/' + name + '.py' for name in (
    '_cr12_role_aware_closeout','_cr12_shared_speed_margin_supervision','supervise_cr12_shared_speed_margin')}
FIXED5S_TESTS = {'source/isaaclab_tasks/test/test_cr12_fixed5s_' + name + '.py'
    for name in ('handoff','policy_entry','closeout','fixture')}
FIXED5S_REFERENCES = (
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261105/CR12_HANDOFF_WATCHDOG_AND_CRITICAL_PATH_REVISION_PLAN.md',
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261105/CR12_ACTIVE_SCOPE_AND_FAILURE_CLOSEOUT_IMPLEMENTATION_AND_RUNTIME_REPORT.md',
) + tuple('logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/' + name for name in (
    'watchdog_cpu_version_summary.json','cpu_closeout01.json','core_held_observations_01.json'))
CLOSEOUT_REFERENCES = (
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261104/CR12_HANDOFF_WAIT_AND_FAILURE_CLOSEOUT_REVIEW_PLAN.md',
    'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261104/CR12_SHARED_TASK_SPEED_MARGIN_IMPLEMENTATION_AND_RUNTIME_REPORT.md',
) + tuple('logs/scan_assignment/20261104_cr12_handoff_closeout_review/repro/' + name for name in (
    'cpu_candidatefinal01.json','cpu_persistencefinal01.json','cpu_final_coverage.json',
    'c3261_wait_targeted_extract.json'))
require, sha, exact, read_json = prior.require, prior.sha, prior.exact, prior.read_json
cpu_source_map = prior.cpu_source_map


def required_cpu_inputs(frozen):
    inputs={p for p in NEW_SOURCES if p.endswith('.py')} | NEW_TESTS
    if frozen.get('closeout_contract')=='failed_closeout_v1':inputs|=CLOSEOUT_SOURCES|CLOSEOUT_TESTS
    if frozen.get('wait_policy')=='fixed_5s_active_scope_v1':inputs|=FIXED5S_SOURCES|FIXED5S_TESTS
    if frozen.get('gui_observation') is not None:
        from _cr12_gui_observation import SOURCES,TEST
        inputs |= SOURCES | {TEST}
    if frozen.get('candidate')=='cr12_task_station_lifecycle_m2n4_integrated_demo_v1':
        from _cr12_integrated_demo_supervision import DEMO_SOURCES,DEMO_TESTS
        inputs |= DEMO_SOURCES | DEMO_TESTS
    return inputs


def validate_wait_identity(frozen):
    from _cr12_failure_closeout_contract import validate_wait_policy
    identity=validate_wait_policy(frozen.get('wait_policy'),frozen.get('normal_watchdog_s'))
    if identity['wait_policy'] is None:
        require('fixed5s_references' not in frozen,'Legacy W1 cannot inherit W5 references')
        return False
    require(frozen.get('closeout_contract')=='failed_closeout_v1','W5 requires the approved closeout contract')
    refs=frozen.get('fixed5s_references') or {}
    require(set(refs)==set(FIXED5S_REFERENCES),'Exact accepted W5 design and prior evidence required')
    for name,digest in refs.items():require(sha(ROOT/name)==digest,'Bound W5 reference changed: '+name)
    return True


def validate_closeout_identity(frozen):
    fixed5s=validate_wait_identity(frozen)
    selected=frozen.get('closeout_contract')
    if selected is None:
        require('closeout_contract_manifest' not in frozen and 'closeout_references' not in frozen,
            'Legacy entry cannot silently inherit failed-closeout metadata')
        return False
    from _cr12_failure_closeout_contract import CONTRACT,failed_closeout_manifest
    require(selected==CONTRACT and exact(frozen.get('closeout_contract_manifest'),failed_closeout_manifest(
        wait_policy=frozen.get('wait_policy'),normal_watchdog_s=frozen.get('normal_watchdog_s'),profile=frozen.get('candidate'))),
        'Exact explicit failed-closeout software manifest required')
    refs=frozen.get('closeout_references') or {}
    require(set(refs)==set(CLOSEOUT_REFERENCES),'Exact accepted closeout design and runtime references required')
    for name,digest in refs.items():require(sha(ROOT/name)==digest,'Bound closeout reference changed: '+name)
    return True


def read_prior(frozen):
    prior.read_prior(frozen)
    refs = frozen.get('speed_margin_references') or {}
    require(set(refs) == set(REFERENCES), 'Exact accepted speed-margin references required')
    for name, digest in refs.items():
        require(sha(ROOT / name) == digest, 'Bound planning reference changed: ' + name)
    validate_closeout_identity(frozen)
    return True


def validate_frozen(frozen, *, index=None, contract=contract):
    if frozen.get('profile',{}).get('scenario',{}).get('control_revision') is not None:
        from _cr12_demo_spec import contract_from_frozen
        contract=contract_from_frozen(frozen)
    if frozen.get('gui_observation') is not None:
        from _cr12_gui_observation import manifest
        require(exact(frozen['gui_observation'],manifest(frozen.get('candidate'))),'Explicit GUI observation manifest differs')
    closeout=validate_closeout_identity(frozen)
    fixed5s=frozen.get('wait_policy')=='fixed_5s_active_scope_v1'
    first_reason=FIXED5S_FIRST_REASON if fixed5s else CLOSEOUT_FIRST_REASON if closeout else FIRST_REASON
    if frozen.get('profile', {}).get('shared_learned_eval') is not None:
        from _cr12_shared_frozen_policy import FrozenW1ExecutionContract
        require(type(contract) is FrozenW1ExecutionContract and exact(frozen['profile'],contract.profile_manifest())
            and frozen['profile'].get('shared_learning') is None,'Only the explicitly bound frozen W1 evaluation is admitted')
    elif frozen.get('profile', {}).get('shared_learning') is not None:
        from _cr12_shared_learning_profile import SharedLearningExecutionContract
        require(type(contract) is SharedLearningExecutionContract and exact(frozen['profile'],contract.profile_manifest()),
            'Only the explicitly bound shared HAPPO profile is admitted')
    elif frozen.get('profile',{}).get('probe_only') is not None:
        from _cr12_layout_b_profile import LayoutBExecutionContract
        require(type(contract) is LayoutBExecutionContract and exact(frozen['profile'],contract.profile_manifest()),
            'Only the exact non-training Layout-B probe is admitted')
    else:
        require(frozen.get('profile', {}).get('method') == 'nearest', 'Only nearest is authorized')
    require(type(frozen.get('attempt_index')) is int and frozen['attempt_index'] == 1
            and (index is None or index == 1), 'This group has one owned attempt; no recovery slot')
    reason = frozen.get('recovery_reason') or {}
    require(reason.get('kind') == first_reason and reason.get('previous_attempt') == 0,
            'Only the first authorized speed-margin purpose is allowed')
    return prior.prior.validate_frozen(frozen, index=index, contract=contract,
        required=REQUIRED|(CLOSEOUT_SOURCES|CLOSEOUT_TESTS if closeout else set())|
            (FIXED5S_SOURCES|FIXED5S_TESTS if fixed5s else set()),
        reference_validator=read_prior, first_reason=first_reason,
        cpu_inputs=required_cpu_inputs(frozen), cpu_report_validator=cpu_source_map)


def same_execution(left, right):
    return all(exact(left.get(k), right.get(k)) for k in COMMON + ('direct_input_sha256',))


def admit_case(index, frozen, state, *, shared):
    require(index == 1 and not state and shared.cumulative_tree_seconds(state) == 0,
            'The sole owned attempt is spent by any prior reservation or launch')
    closeout=validate_closeout_identity(frozen)
    first_reason=(FIXED5S_FIRST_REASON if frozen.get('wait_policy')=='fixed_5s_active_scope_v1'
        else CLOSEOUT_FIRST_REASON if closeout else FIRST_REASON)
    require(frozen['recovery_reason']['kind'] == first_reason,
            'No recovery or inherited balance is authorized')
    read_prior(frozen)


def interval_contract(callbacks=None, *, contract=contract):
    return prior.prior.interval_contract(callbacks, contract=contract)


def raw_checks(entry, attempt, *, shared, contract=contract):
    return prior.prior.raw_checks(entry, attempt, shared=shared, contract=contract)


def completion_checks(entry, outer, attempt, *, shared, contract=contract):
    return prior.prior.completion_checks(entry, outer, attempt, shared=shared,
                                       contract=contract, reference_validator=read_prior)


def outcome(entry, outer):
    value = prior.outcome(entry, outer)
    if outer.get('profile',{}).get('shared_learned_eval') is not None:
        value.update(policy_source='frozen_W1',inference_mode='deterministic',training_updates=0,
            learning='FROZEN_INFERENCE_ONLY_NO_TRAINING')
    value.update(engineering_recovery_eligible=False, constructor_recovery_eligible=False,
                 milestone_stop_required=True, owned_attempt_slots_remaining=0,
                 planning_policy_id=contract.PLANNING_POLICY.policy_id)
    if outer.get('closeout_contract')=='failed_closeout_v1':
        value.update(closeout_contract='failed_closeout_v1',
            failed_closeout_administrative_budget=outer.get('failed_closeout_administrative_budget'),
            failed_closeout_markers=outer.get('failed_closeout_markers',[]))
    if outer.get('wait_policy') is not None:
        value.update(wait_policy=outer['wait_policy'],normal_watchdog_s=outer.get('normal_watchdog_s'))
    if not outer.get('advance_allowed'):
        value.update(milestone_state='BOUNDED_ATTEMPT_CLOSED',
                     milestone_reason='sole_speed_margin_attempt_consumed_no_recovery_authorized')
    return value

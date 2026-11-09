"""Explicit fixed-observation profile on the existing independent raw reviewer."""
import _cr12_task_station_parking_observation_profile as contract
import _cr12_task_station_planar_supervision as planar

ROOT = contract.ROOT
ENTRY = 'scripts/environments/run_cr12_task_station_parking_observation.py'
SELF = 'scripts/environments/supervise_cr12_task_station_parking_observation.py'
HELPER = 'scripts/environments/_cr12_task_station_parking_observation_supervision.py'
NEW_CPU_SOURCES = planar.NEW_CPU_SOURCES | {ENTRY, SELF, HELPER,
    'scripts/environments/_cr12_task_station_parking_observation_profile.py',
    'scripts/environments/_cr12_parking_observation_contract.py',
    'scripts/environments/_cr12_acceleration_diagnostic_contract.py',
    'scripts/environments/_cr12_role_aware_closeout.py',
    'scripts/environments/_cr12_identifiable_translation_supervision.py',
    'scripts/environments/_cr12_identifiable_translation_runtime.py',
    'scripts/environments/_cr12_identifiable_translation_contract.py',
    'scripts/environments/_cr12_mobile_native.py'}
REQUIRED = planar.REQUIRED | NEW_CPU_SOURCES
COMMON = tuple(k for k in planar.COMMON if k not in (
    'prior_translation_reference', 'task_motion_design_reference')) + (
    'prior_acceleration_reference', 'parking_design_reference')
PRIOR = ROOT/'logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01'
DESIGN = ROOT/'logs/scan_assignment/20261021_cr12_parking_consumer_review/repro'
REFERENCE_FILES = frozenset(('preflight.json', 'result.json', 'supervisor_result.json'))
DESIGN_FILES = frozenset(('parking_candidate.py', 'candidate_cpu_results.json',
    'parking_source_audit.json', 'terminal_analysis.json'))
FIRST_REASON = 'bounded_task_station_parking_observation'


def read_prior(frozen):
    for field, folder, names in (
        ('prior_acceleration_reference', PRIOR, REFERENCE_FILES),
        ('parking_design_reference', DESIGN, DESIGN_FILES)):
        values = frozen.get(field) or {}
        planar.require(set(values) == names, 'Exact direct prerequisite bindings required: '+field)
        for name, digest in values.items():
            planar.require(planar.sha(folder/name) == digest, 'Historical prerequisite changed: '+name)
    entry = planar.read_json(PRIOR/'result.json')
    outer = planar.read_json(PRIOR/'supervisor_result.json')
    runtime = entry['runtime']; counts = runtime['task_station_planar']
    planar.require(entry['candidate'] == 'cr12_task_station_planar_acceleration_diagnostic_v1'
        and counts['target_attempts'] == counts['target_returns'] == counts['consumed_targets'] == 903
        and counts['no_submission_intervals'] == 0
        and counts['motion_complete']['status'] == 'PASS'
        and counts['parking']['passed'] is False and counts['parking']['attempted_count'] == 1
        and counts['parking']['first_failure']['row'] == 903
        and counts['handoff']['status'] == 'NOT_ESTABLISHED'
        and runtime['acceleration_diagnostics']['acceleration_model_consistency'] == 'DEVIATION'
        and outer['transfer_validation']['physical_decision_obtained'] is True
        and outer['all_owned_processes_exited'] is True and outer['remaining_owned_pids'] == [],
        'Accepted arrival, original PARK failure or resource facts differ')
    planar.require(planar.read_json(DESIGN/'candidate_cpu_results.json').get('status')
        == 'REVISION_CANDIDATE_CPU_SUPPORTED', 'Accepted parking candidate CPU evidence differs')
    return True


def validate_frozen(frozen, *, index=None):
    return planar.drive.validate_frozen(frozen, index=index, candidate_contract=contract,
        required_sources=REQUIRED, cpu_sources=NEW_CPU_SOURCES,
        reference_validator=read_prior, first_reason=FIRST_REASON)


def same_execution(left, right):
    return planar.drive.same_execution(left, right, common_keys=COMMON)


def admit_case(index, frozen, state, *, shared):
    return planar.drive.admit_case(index, frozen, state, shared=shared,
        candidate_contract=contract, common_keys=COMMON,
        reference_validator=read_prior, first_reason=FIRST_REASON)


def interval_contract(callbacks=None):
    return planar.interval_contract(callbacks, candidate_contract=contract)


def hydrate(entry, attempt):
    return planar.hydrate(entry, attempt, candidate_contract=contract)


def raw_checks(entry, attempt, *, shared):
    return planar.raw_checks(entry, attempt, shared=shared, candidate_contract=contract)


def completion_checks(entry, outer, attempt, *, shared):
    return planar.completion_checks(entry, outer, attempt, shared=shared,
        candidate_contract=contract, reference_validator=read_prior)


def outcome(entry, outer):
    value = planar.outcome(entry, outer)
    raw = outer.get('transfer_validation') or {}
    parking = raw.get('parking') or {}; model = raw.get('acceleration_diagnostics') or {}
    value.update(parking_observation_status=parking.get('observation_status', 'NOT_RUN'),
        original_fixed_park_status='ORIGINAL_FIXED_PARK_PASS' if parking.get('passed') is True else 'NOT_ESTABLISHED',
        first_speed_failure=parking.get('first_speed_failure'),
        acceleration_model_consistency=model.get('acceleration_model_consistency', 'UNKNOWN'),
        acceleration_diagnostics=model, first_model_deviation=raw.get('first_model_deviation'),
        first_execution_failure=raw.get('first_execution_failure',
            (entry.get('runtime') or {}).get('first_failure')),
        execution_completion_status='COMPLETE' if outer.get('advance_allowed') is True else 'INCOMPLETE',
        readonly_analysis=raw.get('readonly_handoff', {}),
        finite_simulation_diagnostic_only=True, actual_arm_enable=False, control_authority='NONE')
    if outer.get('advance_allowed') is True:
        value['milestone_reason'] = 'limited_task_station_parking_observation_complete'
    return value

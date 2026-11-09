"""Opt-in full-Poisson, uninstrumented Fabric-off execution contract."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'logs/scan_assignment/20261013_cr12_fabric_off_execution'
CANDIDATE = 'cr12_fabric_off_reference_exec_v1'
INIT = 'OFF_INIT_CONFIRM'
TARGET = 'OFF_NUMPY_TARGET'
CASES = frozenset((INIT, TARGET))
EXTENSION = 'omni.physx.fabric'
DIAGNOSTIC_ENV_KEYS = ('CUDA_LOG_FILE', 'CUDA_LAUNCH_BLOCKING')
LIMITS = dict(apps=4, constructor_s=180, owned_tree_s=900, closing_s=60,
    stage_updates=120, stage_s=120, playing_updates=60, playing_s=30,
    init_physics=4, measurement_intervals=5, drain_physics=4, total_physics=13,
    target_calls=3, protocol_callbacks=6, play_generations=1, lab_reset_calls=0,
    explicit_simulate_fetch_render_calls=0, cumulative_tree_s=3600)


def require_case(case):
    if case not in CASES:
        raise ValueError('Unknown independent Fabric-off execution case')
    return case


def limits(case):
    require_case(case)
    return (dict(LIMITS, measurement_intervals=0, total_physics=8,
                 target_calls=0, protocol_callbacks=0) if case == INIT else dict(LIMITS))


def profile_manifest():
    return dict(schema=CANDIDATE, cases=sorted(CASES), source_case_id='R1',
        source_frontend='numpy', expected_fabric_enabled=False, fast_shutdown=True,
        project_native_capture='NOT_APPLICABLE', project_cupti_registration=False,
        original_r1_qualification=False, original_d1_qualification=False,
        observation='next same original legacy callback before target write',
        physics='full original Poisson GPU dynamics GPU broadphase TGS 60Hz asynchronous',
        velocity='native raw preserved; reference point and phase may remain UNKNOWN')


def fabric_contract(case):
    require_case(case)
    return dict(extension=EXTENSION, required_enabled=False,
        intervention_phase='after_original_constructor_before_experiment_stage',
        endpoint=('first_original_tensor_start_and_initial_native_read_v1' if case == INIT
                  else 'original_three_targets_five_intervals_two_holds_v1'),
        tensor_start_calls=1, simulation_view_creations=1,
        target_calls=limits(case)['target_calls'], source_case_id='R1')


def execution_conditions(base_conditions):
    values = dict(base_conditions)
    values.pop('native_supplement', None)
    values.update(native_capture='none', cuda_launch_blocking=False,
                  app_fast_shutdown=True, fabric_enabled=False,
                  project_cupti_registration=False)
    return values

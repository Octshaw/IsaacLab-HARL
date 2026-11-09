"""Task-local Fabric intervention contracts; no simulator or CUDA imports."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "logs/scan_assignment/20261013_cr12_fabric_intervention"
CANDIDATE = "source_poisson_fabric_intervention_v1"
OFF_CAPTURE = "DIAG_FABRIC_OFF_CAPTURE"
OFF_CONFIRM = "DIAG_FABRIC_OFF_CONFIRM"
ON_MATCH = "DIAG_FABRIC_ON_MATCH"
ROLES = frozenset((OFF_CAPTURE, OFF_CONFIRM, ON_MATCH))
CAPTURE_ROLES = frozenset((OFF_CAPTURE, ON_MATCH))
EXTENSION = "omni.physx.fabric"
ENDPOINT = "first_original_tensor_start_and_initial_native_read_v1"
LIMITS = dict(apps=4, constructor_s=180, owned_tree_s=900, closing_s=60,
    stage_updates=120, stage_s=120, playing_updates=60, playing_s=30,
    init_physics=4, measurement_intervals=0, drain_physics=4, total_physics=8,
    target_calls=0, protocol_callbacks=0, play_generations=1, lab_reset_calls=0,
    explicit_simulate_fetch_render_calls=0, cumulative_tree_s=3600,
    on_match_apps=1, capture_attempt_bytes=536870912, capture_total_bytes=1073741824)


def require_role(role):
    if role not in ROLES:
        raise ValueError("Unknown independent Fabric initialization role")
    return role


def expected_fabric_enabled(role):
    return require_role(role) == ON_MATCH


def is_capture_role(role):
    return require_role(role) in CAPTURE_ROLES


def fabric_contract(role):
    return dict(extension=EXTENSION, required_enabled=expected_fabric_enabled(role),
        intervention_phase="after_original_constructor_before_experiment_stage",
        endpoint=ENDPOINT, tensor_start_calls=1, target_calls=0)


def closeout_contract():
    return dict(kind="full_extension_shutdown_v1", setting="/app/fastShutdown", value=False,
        phase="app_constructor", scope="current_task_process_only",
        hypothesis="Use documented per-extension teardown after source STOPPED instead of immediate process exit; updater termination is not guaranteed")


def execution_conditions(base_conditions, role, *, full_extension_shutdown=False):
    if type(full_extension_shutdown) is not bool:
        raise TypeError("Explicit closeout variant must be bool")
    values = dict(base_conditions)
    values.pop("native_supplement", None)
    values["native_capture"] = "cuda_driver_error_log" if is_capture_role(role) else "none"
    if is_capture_role(role):
        values["native_supplement"] = "cupti_driver_callbacks_v1"
    if full_extension_shutdown:
        values["app_fast_shutdown"] = False
    return values


def profile_manifest():
    return dict(schema="cr12_fabric_zero_target_initialization_v1",
        roles=sorted(ROLES), endpoint=ENDPOINT, original_frontend="numpy",
        backend_ordinal=-1, moving_body_count=1, target_limit=0,
        initialization_completed_limit=4, drain_completed_limit=4,
        total_started_limit=8, total_completed_limit=8,
        play_generations=1, original_tensor_start_calls=1, simulation_view_creations=1,
        formal_r1_qualification=False, d1_qualification=False,
        observation="first original legacy callback before any original target generation",
        velocity_phase="INITIAL_STATIC_SAMPLE_NO_MOTION_CLAIM",
        explicit_simulate_fetch_render_calls=0)

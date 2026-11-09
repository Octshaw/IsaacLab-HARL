"""Explicit metre/120 Hz minimal rigid carrier; no simulator imports."""
from __future__ import annotations
from pathlib import Path
import struct
import hashlib
import json

from _cr12_sequential_legacy_contract import GUARD_SCHEMA, observation_contract

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'logs/scan_assignment/20261016_cr12_carrier_transfer'
CANDIDATE = 'cr12_minimal_rigid_carrier_numpy_v1'
MINIMAL_RIGID = 'MINIMAL_RIGID'
CONDITIONAL_MOUNTED = 'MOUNTED_CR12'
CASES = ACTIVE_CASES = frozenset((MINIMAL_RIGID,))
BODY_PATH = '/World/Carrier'
SCENE_PATH = '/World/physicsScene'
EXTENSION = 'omni.physx.fabric'
DIAGNOSTIC_ENV_KEYS = ('CUDA_LOG_FILE', 'CUDA_LAUNCH_BLOCKING')
METERS_PER_UNIT = 1.0
RATE_HZ = 120
H = NATIVE_DT = struct.unpack('f', struct.pack('f', 1.0 / RATE_HZ))[0]
TIME_TOLERANCE_S = 1e-12
POSITION_TOLERANCE_M = 1e-6
ROTATION_TOLERANCE_RAD = 1e-6
INITIAL_POSE = (0., 0., .053, 0., 0., 0., 1.)
INITIAL_BUFFER_POSE = tuple(struct.unpack('f', struct.pack('f', value))[0] for value in INITIAL_POSE)
REQUESTED_X = (.0001, .0003, .0002)
TARGET_X = EXPECTED_X = tuple(struct.unpack('f', struct.pack('f', x))[0] for x in REQUESTED_X)
CUBE_SIZE_M = .02
MASS_KG = 1.
COM = (0., 0., 0., 0., 0., 0., 1.)
DIAGONAL_INERTIA = (.01, .01, .01)
PASS = 'MINIMAL_RIGID_CARRIER_TARGET_POSE_PROTOCOL_PASS'
LIMITS = dict(apps=4, constructor_s=180, owned_tree_s=900, closing_s=60,
    stage_updates=120, stage_s=120, playing_updates=60, playing_s=30,
    init_physics=4, measurement_intervals=5, drain_physics=4, total_physics=13,
    target_calls=3, protocol_callbacks=6, play_generations=1, lab_reset_calls=0,
    explicit_simulate_fetch_render_calls=0, cumulative_tree_s=3600)


def require_case(case):
    if case not in ACTIVE_CASES:
        raise ValueError('Only stage A MINIMAL_RIGID is implemented and admitted')
    return case


def limits(case):
    require_case(case)
    return dict(LIMITS)


def target_pose(index):
    if type(index) is not int or not 1 <= index <= 3:
        raise ValueError('Frozen carrier target index must be 1, 2 or 3')
    return [struct.unpack('f', struct.pack('f', value))[0]
            for value in (REQUESTED_X[index - 1], *INITIAL_POSE[1:])]


def geometry_contract():
    return dict(body_path=BODY_PATH, body_type='Cube', size_m=CUBE_SIZE_M,
        scale=[1., 1., 1.], rigid_body_enabled=True, kinematic=True,
        collision_enabled=True, collision_shape_count=1, mass_kg=MASS_KG,
        com_xyz_xyzw=list(COM), principal_axes_wxyz=[1., 0., 0., 0.],
        diagonal_inertia_kg_m2=list(DIAGONAL_INERTIA), initial_pose_xyzw=list(INITIAL_POSE),
        ground_path='/World/Ground', ground_type='Cube', ground_cube_size=1.,
        ground_dimensions_m=[2., 2., .02], ground_center_m=[0., 0., -.01],
        ground_rigid_body=False, ground_z_m=0., rigid_body_count=1, collision_prim_count=2,
        collision_contact_offset_m=.002, collision_rest_offset_m=0.,
        geometric_ground_clearance_m=INITIAL_POSE[2] - CUBE_SIZE_M / 2.,
        mass_source='existing_carrier_engineering_values_explicitly_authored',
        collider_is_mass_distribution=False, automatic_mass_inertia=False,
        soft_bodies=0, attachments=0, joints=0, articulations=0, cr12=0)


def scene_contract():
    return dict(scene_path=SCENE_PATH, meters_per_unit=METERS_PER_UNIT, up_axis='Z',
        time_codes_per_second=float(RATE_HZ), gpu=True, broadphase='GPU', solver='TGS',
        rate=RATE_HZ, update_type='Asynchronous',
        gravity=struct.unpack('f', struct.pack('f', 9.81))[0],
        external_forces_every_iteration=True,
        fabric_enabled=False, suppress_readback=False)


def parameter_contract():
    """Expected native float32 rows; comparisons preserve the 1e-6 gate."""
    f32 = lambda value: struct.unpack('f', struct.pack('f', value))[0]
    return dict(schema='cr12_carrier_native_parameters_v1', body_path=BODY_PATH,
        count=1, max_shapes=1, dtype='float32', device='cpu',
        masses=[[f32(MASS_KG)]], coms=[[f32(x) for x in COM]],
        inertias=[[f32(x) for x in (.01, 0., 0., 0., .01, 0., 0., 0., .01)]],
        initial_transforms=[list(INITIAL_BUFFER_POSE)],
        parameter_abs=1e-6, parameter_rel=1e-6)


def parameter_hash():
    """SHA256 of UTF-8 canonical JSON of the expected parameter contract."""
    return hashlib.sha256(json.dumps(parameter_contract(), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def backend_contract():
    return dict(frontend='FrontendNumpy', selected_frontend='numpy', backend_ordinal=-1,
        simulation_view_creations=1, rigid_view_count=1, prim_paths=[BODY_PATH],
        max_shapes=1, stage_id_argument=-1, subspace_roots='UNMODIFIED_WORLD_DEFAULT',
        target_dtype='float32', target_shape=[1, 7], indices_dtype='uint32', indices=[0])


def protocol_manifest():
    return dict(schema='cr12_minimal_rigid_carrier_callback_v1', cases=sorted(CASES),
        body_path=BODY_PATH, native_dt_s=H, time_tolerance_s=TIME_TOLERANCE_S,
        position_tolerance_m=POSITION_TOLERANCE_M, rotation_tolerance_rad=ROTATION_TOLERANCE_RAD,
        meters_per_stage_unit=METERS_PER_UNIT, initial_pose_xyzw=list(INITIAL_POSE),
        initial_buffer_pose_xyzw=list(INITIAL_BUFFER_POSE),
        requested_x=list(REQUESTED_X), expected_x=list(TARGET_X),
        targets_xyzw=[target_pose(i) for i in range(1, 4)],
        target_limit=3, callback_limit=6, measurement_interval_limit=5, holds=2,
        initialization_completed_limit=4, drain_completed_limit=4, total_physics_limit=13,
        observation='next original legacy callback before target submission',
        velocity_phase='UNKNOWN', sequential_contract=observation_contract())


def profile_manifest():
    return dict(schema=CANDIDATE, cases=sorted(CASES), conditional_case=CONDITIONAL_MOUNTED,
        conditional_case_status='NOT_IMPLEMENTED_NOT_ADMITTED', source_case_id=MINIMAL_RIGID,
        source_frontend='numpy', original_r1_qualification=False, original_d1_qualification=False,
        expected_fabric_enabled=False, fast_shutdown=True, project_native_capture='NOT_APPLICABLE',
        project_cupti_registration=False, current_fresh_initialization_required=True,
        scene=scene_contract(), geometry=geometry_contract(), backend=backend_contract(),
        native_parameters=parameter_contract(), parameter_contract_sha256=parameter_hash(),
        protocol=protocol_manifest())


def execution_conditions(base=None):
    values = dict(base) if base is not None else dict(
        stopped_readiness='cooking_streaming_two_zero_updates_paced_250ms_v2',
        early_errors='logger_before_extensions_and_physx_error_events_v1',
        public_observer_order=0, viewport_startup='deferred_until_main_window_ready_v1')
    values.pop('native_supplement', None)
    values.update(native_capture='none', cuda_launch_blocking=False, app_fast_shutdown=True,
        fabric_enabled=False, project_cupti_registration=False,
        legacy_observation_contract=GUARD_SCHEMA,
        source_loader='repo_local_minimal_carrier_installed_AsyncDemoBase',
        physics_contract='minimal_rigid_carrier_m_120hz_gpu_async_v1')
    return values

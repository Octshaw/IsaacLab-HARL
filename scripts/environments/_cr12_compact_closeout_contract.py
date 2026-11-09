"""Four-sample native lifecycle smoke with compact, lossless evidence sealing."""
from _cr12_mounted_drive_contract import *
import _cr12_mounted_drive_contract as previous

OUTPUT = ROOT / 'logs/scan_assignment/20261019_cr12_compact_closeout'
CANDIDATE = 'cr12_mounted_compact_closeout_v1'
CASE = 'MOUNTED_SEAL_CLOSEOUT_SMOKE'
CASES = ACTIVE_CASES = frozenset((CASE,))
PASS = 'COMPACT_NATIVE_CAPTURE_COMPLETE'
PARTIAL = 'COMPACT_NATIVE_CAPTURE_PREFIX_ONLY'
NOT_ESTABLISHED = 'COMPACT_NATIVE_CAPTURE_NOT_ESTABLISHED'
SAMPLE_LIMIT = 4
COMPACT_SAMPLE_EVIDENCE = True
PERSISTENCE_STATISTICS = True
COMPACT_RUNTIME_EVIDENCE = True
SOURCE_EXIT_MODE = 'IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF'
LIMITS = dict(previous.LIMITS, apps=3, cumulative_tree_s=2700,
    constructor_s=180, owned_tree_s=900, closing_s=60,
    stage_updates=120, stage_s=120, playing_updates=60, playing_s=30,
    init_physics=SAMPLE_LIMIT, total_physics=8, drain_physics=4,
    measurement_intervals=0, protocol_callbacks=SAMPLE_LIMIT, legacy_callbacks=SAMPLE_LIMIT)


def require_case(case):
    if case != CASE:
        raise ValueError('Explicit compact mounted closeout profile required')
    return case


def limits(case=CASE):
    require_case(case)
    return dict(LIMITS)


def readiness_contract():
    return dict(previous.readiness_contract(), completed_indices=list(range(1, SAMPLE_LIMIT+1)),
        readiness_required_for_closeout_smoke=False, historical_trajectory_reproduction_required=False)


def backend_contract():
    return dict(previous.backend_contract(), target_getter_count_each=SAMPLE_LIMIT,
        compact_sample_evidence=True, compact_runtime_evidence=True,
        static_evidence='immutable raw admission events referenced by the compact seal')


def sealing_contract():
    return dict(schema='cr12_compact_evidence_sealing_v1',
        sample_limit=SAMPLE_LIMIT, raw_facts='durable original native events; no decimation',
        summary='small versioned projection with explicit raw-prefix references',
        prefix='byte boundary, sequence and incremental SHA256; later drain is outside the sealed prefix',
        stop='intent latched before seal; actual stop delivered only after durable owner exit',
        reconstruction='external CPU after owned processes exit; no native getters',
        source_exit_mode=SOURCE_EXIT_MODE, summary_engineering_size_target_bytes=1048576,
        original_source_on_shutdown_claim=False, motion_qualification=False)


def execution_conditions():
    return dict(previous.execution_conditions(), qualification_scope='compact_sealing_and_native_closeout_only',
        source_exit_mode=SOURCE_EXIT_MODE, sample_limit=SAMPLE_LIMIT)


def protocol_manifest():
    return dict(previous.protocol_manifest(), schema=CANDIDATE, case=CASE,
        completed_indices=list(range(1, SAMPLE_LIMIT+1)), callback_limit=SAMPLE_LIMIT,
        initialization_completed_limit=SAMPLE_LIMIT, total_physics_limit=8,
        readiness=readiness_contract(), sealing=sealing_contract(),
        phases=['pre-PLAY composed read only', 'four passive native samples',
            'durable compact prefix seal and owner release', 'bounded stop, private cleanup and App exit'],
        diagnostic_completion='four complete native captures and independently verified owned closeout',
        native_tested_sample_count=SAMPLE_LIMIT, historical_sixty_sample_replay='CPU_ONLY',
        motion_qualification=False)


def profile_manifest():
    return dict(previous.profile_manifest(), schema=CANDIDATE, case=CASE, source_case_id=CASE,
        historical_prerequisite='accepted sixty-sample acquisition with preserved CORE force124 closeout failure',
        backend=backend_contract(), protocol=protocol_manifest(), readiness=readiness_contract(),
        sealing=sealing_contract(), strongest_pass=PASS, motion_qualification=False)


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()

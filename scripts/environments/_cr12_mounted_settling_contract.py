"""Explicit sixty-sample passive window; all physical and numerical gates retained."""
from _cr12_mounted_drive_contract import *
import _cr12_mounted_drive_contract as previous

OUTPUT = ROOT / 'logs/scan_assignment/20261019_cr12_mounted_passive_settling'
CANDIDATE = 'cr12_mounted_passive_settling_v1'
CASE = 'MOUNTED_PASSIVE_SETTLING'
CASES = ACTIVE_CASES = frozenset((CASE,))
PASS = 'PASSIVE_WINDOW_CAPTURE_COMPLETE'
PARTIAL = 'PREFIX_ONLY'
NOT_ESTABLISHED = 'NOT_ESTABLISHED'
SAMPLE_LIMIT = 60
COMPACT_SAMPLE_EVIDENCE = True
PERSISTENCE_STATISTICS = True
LIMITS = dict(previous.LIMITS, init_physics=SAMPLE_LIMIT, total_physics=64,
    protocol_callbacks=SAMPLE_LIMIT, legacy_callbacks=SAMPLE_LIMIT, playing_updates=240, playing_s=120)


def require_case(case):
    if case != CASE:
        raise ValueError('Explicit mounted passive settling profile required')
    return case


def limits(case=CASE):
    require_case(case)
    return dict(LIMITS)


def readiness_contract():
    return dict(previous.readiness_contract(), completed_indices=list(range(1, SAMPLE_LIMIT+1)),
        single_point='all required current actual fields and unchanged hard guards; no smoothing',
        pair='first adjacent complete true samples; confirmation at second actual sample',
        run_duration='actual last time minus first time; K samples span K-1 intervals',
        longest_ties='retain all longest runs in chronological order',
        relapse='complete false samples after first pair; report false sample count and false episode count separately',
        trailing='whole-window trailing run only for complete legal coverage; prefix trailing run separately',
        continuity='from first pair confirmation through completed60; UNKNOWN for truncated window',
        additional_stability_threshold=None, motion_qualification=False)


def backend_contract():
    return dict(previous.backend_contract(), target_getter_count_each=SAMPLE_LIMIT,
        compact_sample_evidence=True, static_evidence='once at admission; per-sample identity references')


def execution_conditions():
    return dict(previous.execution_conditions(),
        qualification_scope='sixty_fixed_initialization_samples_readiness_persistence_only')


def protocol_manifest():
    return dict(previous.protocol_manifest(), schema=CANDIDATE, case=CASE,
        completed_indices=list(range(1, SAMPLE_LIMIT+1)), callback_limit=SAMPLE_LIMIT,
        initialization_completed_limit=SAMPLE_LIMIT, total_physics_limit=64,
        readiness=readiness_contract(),
        phases=['pre-PLAY composed read only', 'sixty passive initialization samples',
            'seal capture and command gates', 'bounded original stop and cleanup'],
        from_play_to_last_sample_s=SAMPLE_LIMIT*H, first_to_last_sample_span_s=(SAMPLE_LIMIT-1)*H,
        diagnostic_completion='60 complete legal captures; independent of readiness and source/native equality',
        milestone_stop_required=True, motion_qualification=False)


def profile_manifest():
    return dict(previous.profile_manifest(), schema=CANDIDATE, case=CASE, source_case_id=CASE,
        historical_prerequisite='limited acceptance of Scheme C native target evidence; independent new 3-App ledger',
        backend=backend_contract(), protocol=protocol_manifest(), readiness=readiness_contract(),
        strongest_pass=PASS, motion_qualification=False, milestone_stop_required=True)


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()

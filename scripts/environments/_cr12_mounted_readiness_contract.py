"""Explicit bounded passive initialization; old B and all numeric gates unchanged."""
from _cr12_mounted_transfer_contract import *
import _cr12_mounted_transfer_contract as previous

OUTPUT=ROOT/'logs/scan_assignment/20261016_cr12_mounted_readiness'
CANDIDATE='cr12_mounted_carrier_numpy_readiness_v2'
CASE='MOUNTED_READINESS'
CASES=ACTIVE_CASES=frozenset((CASE,))
PASS='MOUNTED_READINESS_AND_SHORT_TARGET_POSE_OBSERVED'
NOT_READY='MOUNTED_INITIALIZATION_READINESS_NOT_ESTABLISHED'
LIMITS=dict(previous.LIMITS,legacy_callbacks=7)

def require_case(case):
    if case!=CASE:raise ValueError('Explicit mounted readiness profile required')
    return case

def limits(case=CASE):require_case(case);return dict(LIMITS)

def readiness_contract():
    return dict(schema=CANDIDATE,maximum_global_completed_index=4,consecutive_complete_passes=2,
        only_velocity_miss_may_continue=True,linear_reference='world agv link origin',
        linear_norm_limit_mps=1e-4,angular_norm_limit_rps=1e-4,
        carrier_targets=0,joint_targets=0,root_state_writes=0,joint_state_writes=0,controller_commits=0,q_ref_freezes=0,
        controller_created='first complete native initialization sample; same object, initial_q, previous, trust and generation',
        q_ref_frozen='once from current actual q at first consecutive complete pass pair',
        motion_origin='current native clock and B0; no reset or new physics origin',
        mount_gate='explicit carrier/root relative pose under unchanged total tracking .0005m/.001rad budget',
        last_valid_readiness_clock='latest complete passing predicate, including a lone pass',
        target_submitted_clock='native setter attempt boundary, including a rejected attempt',
        last_legitimate_actual_clock='latest complete identity/clock-valid native sample, including numeric failure',
        last_accepted_motion_clock='latest fully guarded R2/R3/R4 only',
        drain_end_clock='last actual post event after seal; null if no drain')

def protocol_manifest():
    value=previous.protocol_manifest()
    value.update(schema='cr12_mounted_readiness_then_four_nodes_v2',case=CASE,callback_limit=7,
        protocol_node_count=4,owner_count='readiness sample count + 3',readiness=readiness_contract(),
        phases=['up to four passive initialization boundaries; first consecutive pair ends at R1',
            'R1 freeze current q_ref, original arm hold, one relative 5um target',
            'R2 next interval response','R3 first no-carrier-target hold','R4 second no-carrier-target hold'])
    return value

def profile_manifest():
    value=previous.profile_manifest()
    value.update(schema=CANDIDATE,case=CASE,source_case_id=CASE,
        conditional_on_current_milestone_minimal_carrier_pass=False,
        historical_prerequisite='immutable prior A PASS and B failure/frame repair; independent new ledger',
        protocol=protocol_manifest(),readiness=readiness_contract(),strongest_pass=PASS,
        q_ref_policy='preserve first controller; freeze current actual q once only after readiness')
    return value

def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

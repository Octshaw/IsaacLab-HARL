"""Explicit stationary runtime binding; the accepted CPU geometry contract stays unchanged."""
from __future__ import annotations
import copy

from _cr12_transport_envelope_contract import candidate_manifest

PROFILE_NAME = 'cr12_transport_envelope_hold_m1n1_v1'
PASS = 'CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_PASS'
TASK = 'cr12_transport_envelope_runtime'
MAX_TICKS = 120
MAX_APPS = 2
RAW_NAME = 'transport_envelope_ticks.jsonl'
CONTRACT_SHA256 = '2aa775136cf9d7d605b1fe98eae4fbc1dd44c487725d8d8a2ce077a7610602ec'


def profile_manifest():
    return dict(schema='cr12_transport_envelope_stationary_runtime_v1',name=PROFILE_NAME,
        case=PROFILE_NAME,max_business_ticks=120,warm_ticks=2,dt=1/120,control_decimation=12,
        max_transitions=10,original_horizon=360,original_claim_admission_ticks=3132,
        max_apps=2,constructor_timeout_seconds=180,tree_timeout_seconds=900,
        business_root_pose_writes=0,business_root_velocity_writes=0,extra_joint_state_writes=0,
        camera_requests=0,camera_on_count=0,raw_name=RAW_NAME,
        q_ref_policy='one copy of same-clock actual after legal claim and independent admission',
        control_policy='original propose(actual_q,actual_dq,frozen_q_ref), targets, verify, commit exactly once',
        diagnostic_cap_is_task_time_limit=False,preparation_ticks=0,
        startup_device='cuda:0',gui=True,graphics_api='D3D12',enable_cameras=True,
        external_forces_every_iteration=True,
        scene_scope='original single CR12 and support ground; no added skin/map/obstacle',
        cpu_envelope_contract=candidate_manifest(),cpu_envelope_contract_sha256=CONTRACT_SHA256,
        continuous_between_sample_velocity_bound='CONDITIONAL_NOT_FORMALLY_ESTABLISHED',
        runtime_qualification='REQUIRES_THIS_RUN_EVIDENCE',
        navigation='NOT_RUN',scanning='NOT_RUN',inter_task_transport='NOT_RUN')


def validate_profile_manifest(value):
    def exact(actual,expected):
        if type(actual) is not type(expected):return False
        if isinstance(expected,dict):return actual.keys()==expected.keys() and all(exact(actual[k],v) for k,v in expected.items())
        if isinstance(expected,list):return len(actual)==len(expected) and all(exact(a,b) for a,b in zip(actual,expected))
        return actual==expected
    if not exact(value,profile_manifest()):
        raise ValueError('Stationary envelope runtime profile differs from its fixed explicit contract')

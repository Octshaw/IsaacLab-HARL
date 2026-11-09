"""One fixed diagnostic reread on the unchanged parking-observation owner loop."""
from _cr12_task_station_planar_contract import *
import _cr12_task_station_planar_contract as base
import _cr12_parking_observation_contract as parking

CANDIDATE = 'cr12_root_body_twist_reread_diagnostic_v1'
PARKING_POLICY = parking.VERSION
ROOT_BODY_TWIST_REREAD = True
OUTPUT = ROOT/'logs/scan_assignment/20261023_cr12_root_body_twist_reread'
PASS = 'ROOT_BODY_TWIST_DIAGNOSTIC_ENDPOINT'
LIMITS = dict(base.LIMITS, apps=2, cumulative_tree_s=1800)


def limits(case=CASE):
    base.require_case(case)
    return dict(LIMITS)


def motion_contract(): return base.motion_contract(CANDIDATE)
def protocol_manifest(): return base.protocol_manifest(CANDIDATE)
def profile_manifest(): return base.profile_manifest(CANDIDATE)
def contract_sha256(): return base.contract_sha256(CANDIDATE)
def execution_conditions():
    return dict(base.execution_conditions(), qualification_scope=
        'fixed M1N1; one same-boundary root/body reread; original source unchanged; no arm/Camera/Host')
def __getattr__(name): return getattr(base, name)

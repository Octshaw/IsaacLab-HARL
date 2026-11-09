"""One sleep-state query on the unchanged parking-observation owner loop."""
from _cr12_task_station_planar_contract import *
import _cr12_task_station_planar_contract as base
import _cr12_parking_observation_contract as parking

CANDIDATE = 'cr12_root_link_sleep_state_diagnostic_v1'
PARKING_POLICY = parking.VERSION
ROOT_LINK_SLEEP_STATE = True
ROOT_BODY_TWIST_REREAD = False
OUTPUT = ROOT/'logs/scan_assignment/20261024_cr12_root_link_sleep_state'
PASS = 'ROOT_LINK_SLEEP_STATE_DIAGNOSTIC_ENDPOINT'
LIMITS = dict(base.LIMITS, apps=1, cumulative_tree_s=900)


def limits(case=CASE):
    base.require_case(case)
    return dict(LIMITS)


def motion_contract(): return base.motion_contract(CANDIDATE)
def protocol_manifest(): return base.protocol_manifest(CANDIDATE)
def profile_manifest(): return base.profile_manifest(CANDIDATE)
def contract_sha256(): return base.contract_sha256(CANDIDATE)
def execution_conditions():
    return dict(base.execution_conditions(), qualification_scope=
        'fixed M1N1; one sleep-state query at first root/link inequality; original source unchanged; no arm/Camera/Host')
def __getattr__(name): return getattr(base, name)

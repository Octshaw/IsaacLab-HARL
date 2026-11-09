"""Opt-in fixed observation over the unchanged task-station native owner loop."""
from _cr12_task_station_planar_contract import *
import _cr12_task_station_planar_contract as base
import _cr12_parking_observation_contract as parking

CANDIDATE = parking.PROFILE
PARKING_POLICY = parking.VERSION
OUTPUT = ROOT/'logs/scan_assignment/20261021_cr12_task_station_parking_observation'
PASS = parking.PASS
LIMITS = dict(base.LIMITS, apps=2, cumulative_tree_s=1800)

def limits(case=CASE):
    base.require_case(case)
    return dict(LIMITS)
def motion_contract(): return base.motion_contract(CANDIDATE)
def protocol_manifest(): return base.protocol_manifest(CANDIDATE)
def profile_manifest(): return base.profile_manifest(CANDIDATE)
def execution_conditions():
    return dict(base.execution_conditions(), qualification_scope=
        'fixed M1N1 station; 121 parking observations; independent readonly analysis; no arm/Camera/Host')
def contract_sha256(): return base.contract_sha256(CANDIDATE)
def __getattr__(name): return getattr(base,name)

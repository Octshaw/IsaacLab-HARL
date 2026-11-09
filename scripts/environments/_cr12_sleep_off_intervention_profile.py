"""One local session-layer sleep-threshold intervention on the existing route."""
from _cr12_task_station_planar_contract import *
import _cr12_task_station_planar_contract as base
import _cr12_parking_observation_contract as parking

CANDIDATE='cr12_task_station_sleep_off_intervention_v1'
PARKING_POLICY=parking.VERSION
SLEEP_OFF_INTERVENTION=True
ROOT_LINK_SLEEP_STATE=False
ROOT_BODY_TWIST_REREAD=False
OUTPUT=ROOT/'logs/scan_assignment/20261024_cr12_sleep_off_intervention'
PASS='LIMITED_SLEEP_OFF_OBSERVATION_COMPLETE'
LIMITS=dict(base.LIMITS,apps=2,cumulative_tree_s=1800)


def limits(case=CASE):
    base.require_case(case)
    return dict(LIMITS)


def motion_contract():return base.motion_contract(CANDIDATE)
def protocol_manifest():return base.protocol_manifest(CANDIDATE)
def profile_manifest():return base.profile_manifest(CANDIDATE)
def contract_sha256():return base.contract_sha256(CANDIDATE)
def execution_conditions():
    return dict(base.execution_conditions(),qualification_scope=
        'fixed M1N1; one pre-PLAY session articulation sleepThreshold=0 intervention; '
        'original source and fixed observation; conditional readonly analysis; no arm/Camera/Host')
def __getattr__(name):return getattr(base,name)

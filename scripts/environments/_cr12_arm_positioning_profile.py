"""Explicit same-App arm positioning; the old passive profiles remain unchanged."""
from _cr12_task_station_planar_contract import *
import _cr12_task_station_planar_contract as base
import _cr12_parking_observation_contract as parking

CANDIDATE=base.ARM_PROFILE
ARM_POSITIONING=True
SLEEP_OFF_INTERVENTION=True
ROOT_LINK_SLEEP_STATE=ROOT_BODY_TWIST_REREAD=False
PARKING_POLICY=parking.VERSION
OUTPUT=ROOT/'logs/scan_assignment/20261025_cr12_arm_positioning'
PASS='LIMITED_ARM_POSITIONING_COMPLETE'
PARTIAL='ARM_POSITIONING_PREFIX_ONLY'
NOT_ESTABLISHED='ARM_POSITIONING_NOT_ESTABLISHED'
PREFIX_MEASUREMENT_COUNT=1023
ARM_COMMAND_LIMIT=ARM_FEEDBACK_LIMIT=960
MEASUREMENT_COUNT=1983
SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=1987
TOTAL_PHYSICS_LIMIT=MAX_PHYSICS=1991
LIMITS=dict(base.LIMITS,apps=2,cumulative_tree_s=2400,owned_tree_s=1200,playing_s=720,
    measurement_intervals=1983,total_physics=1991,protocol_callbacks=1987,legacy_callbacks=1987,
    source_acquisition=1987,arm_commands=960,arm_feedback=960,joint_position_setters=960,
    joint_velocity_setters=960,joint_target_getters_each=2947,controller_commits=960)

def limits(case=CASE):base.require_case(case);return dict(LIMITS)
def motion_contract():return base.motion_contract(CANDIDATE)
def protocol_manifest():return base.protocol_manifest(CANDIDATE)
def profile_manifest():return base.profile_manifest(CANDIDATE)
def contract_sha256():return base.contract_sha256(CANDIDATE)
def backend_contract():return base.backend_contract(CANDIDATE)
def comparison_contract():return base.comparison_contract(CANDIDATE)
def sealing_contract():return base.sealing_contract(CANDIDATE)
def execution_conditions():return base.execution_conditions(CANDIDATE)
def __getattr__(name):return getattr(base,name)

class _PrefixContract:
    """Same new identity/manifests, fixed old mathematical prefix extent only."""
    MEASUREMENT_COUNT=1023
    SOURCE_LIMIT=SAMPLE_LIMIT=MAX_ACQUISITION=1027
    def __getattr__(self,name):return globals()[name] if name in globals() else getattr(base,name)
PREFIX_CONTRACT=_PrefixContract()

"""Explicit finite diagnostic profile; the existing trajectory and loop are reused."""
from __future__ import annotations

from _cr12_task_station_planar_contract import *
import _cr12_task_station_planar_contract as base
import _cr12_acceleration_diagnostic_contract as acceleration

CANDIDATE = acceleration.PROFILE
OUTPUT = ROOT / 'logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic'
# Completion and the independently reported model consistency are different facts.
PASS = base.DIAGNOSTIC_PASS


def motion_contract():
    return base.motion_contract(CANDIDATE)


def protocol_manifest():
    return base.protocol_manifest(CANDIDATE)


def profile_manifest():
    result = base.profile_manifest(CANDIDATE)
    result['strongest_pass'] = PASS
    return result


def contract_sha256():
    return hashlib.sha256(json.dumps(profile_manifest(), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def __getattr__(name):
    return getattr(base, name)

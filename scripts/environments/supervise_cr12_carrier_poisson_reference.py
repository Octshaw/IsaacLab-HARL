"""Three-App Poisson R1/conditional D1 admission over the existing owned runner.

Import and --prepare are CPU/file operations. Only the explicit run branch may
create a process. Historical supervisors, budgets and evidence remain separate.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
import uuid

import _cr12_owned_process as owned
import _cr12_private_user_config as private
import _cr12_fabric_intervention_contract as fabric
import _cr12_fabric_off_execution_contract as execution
import _cr12_role_aware_closeout as role_closeout
import _cr12_sequential_legacy_contract as sequential
from _cr12_fabric_intervention import OUTPUT_SETTINGS as FABRIC_OUTPUT_SETTINGS
from _cr12_policy_startup_recovery import recovery_manifest
from _cr12_carrier_reference_runtime import protocol_manifest, PASS, BODY_PATH, NATIVE_DT, TIME_TOLERANCE_S
from run_cr12_carrier_poisson_reference import CANDIDATE, LIMITS, COMPARISON
from supervise_cr12_carrier_gc_target_capability import (
    StageBudget, ProcessRegistry, job_force, summarize_force, final_exit_facts, exact,
    creation_time,append_force,FORCE_SCHEMA)

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT/'logs/scan_assignment/20261012_cr12_carrier_poisson_reference'
ENTRY = 'scripts/environments/run_cr12_carrier_poisson_reference.py'
SELF = 'scripts/environments/supervise_cr12_carrier_poisson_reference.py'
REQUIRED = {ENTRY, SELF, 'scripts/environments/_cr12_carrier_reference_runtime.py',
    'scripts/environments/supervise_cr12_carrier_gc_target_capability.py',
    'scripts/environments/_cr12_carrier_gc_probe.py',
    'scripts/environments/_cr12_carrier_target_probe.py',
    'scripts/environments/_cr12_native_time.py',
    'scripts/environments/run_cr12_carrier_target_capability_probe.py',
    'scripts/environments/_cr12_owned_process.py',
    'scripts/environments/_cr12_private_user_config.py',
    'scripts/environments/_cr12_mobile_startup_diagnostics.py',
    'scripts/environments/_cr12_mobile_window_observer.py',
    'scripts/environments/_cr12_policy_startup_recovery.py',
    'scripts/environments/_cr12_supervision_persistence.py',
    'scripts/environments/_windows_runtime_startup.py'}
LEDGER_SCHEMA = 'cr12_poisson_three_app_ledger_v1'
RECOVERY_MODE = False
NATIVE_MODE = False
FABRIC_MODE = False
EXEC_MODE = False
SEQ_MODE = False
TRANSFER_MODE = False
MOUNTED_MODE = False
FAILED_CLOSEOUT_CONTRACT = None
FAILED_CLOSEOUT_BUDGET_ENV = 'CR12_FAILED_CLOSEOUT_BUDGET_JSON'
WAIT_POLICY_ENV = 'CR12_WAIT_POLICY_JSON'
WAIT_POLICY = None
NORMAL_WATCHDOG_S = 1.0
SEQ_LEDGER_SCHEMA = 'cr12_sequential_legacy_four_app_ledger_v1'
EXEC_LEDGER_SCHEMA = 'cr12_fabric_off_execution_four_app_ledger_v1'
RECOVERY_LEDGER_SCHEMA = 'cr12_reference_recovery_six_app_ledger_v1'
NATIVE_LEDGER_SCHEMA = 'cr12_native_reference_recovery_six_app_ledger_v1'
FABRIC_LEDGER_SCHEMA = 'cr12_fabric_intervention_four_app_ledger_v1'
RECOVERY_ROLES = {'DIAG', 'R1', 'D1'}
DEFERRED_VIEWPORT = 'deferred_until_main_window_ready_v1'
DEFERRED_VIEWPORT_TOKEN = '--/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true'
NATIVE_SUPPLEMENT = 'cupti_driver_callbacks_v1'
CUPTI_LIBRARY = 'C:/isaacenvs/isaac45_harl/Lib/site-packages/torch/lib/cupti64_2023.1.1.dll'
MILESTONE_REASONS = {'initial_case', 'startup_repair', 'engineering_repair',
    'same_condition_retry', 'diagnostic', 'matched_reference', 'conditional_d1'}
RECOVERY_KINDS = {'constructor_same_configuration', 'reviewed_engineering_fix'}
STOP_CATEGORIES = {'REFERENCE_RESPONSE_NOT_OBSERVED', 'OBSERVATION_CONTRACT_NOT_ESTABLISHED',
    'REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'BUDGET_OR_CLOSEOUT_FAILURE',
    'PARSER_FAILURE', 'COOKING_FAILURE', 'NATIVE_PHYSICS_ERROR', 'BACKEND_UNSUPPORTED'}


def configure_recovery_milestone():
    """Explicit opt-in; importing this module preserves the historical task."""
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    TRANSFER_MODE = False
    SEQ_MODE = False
    from run_cr12_carrier_poisson_reference import RECOVERY_OUTPUT, RECOVERY_CANDIDATE, RECOVERY_LIMITS
    RECOVERY_MODE = True
    NATIVE_MODE = False
    FABRIC_MODE = False
    EXEC_MODE = False
    RECOVERY_ROLES = {'DIAG', 'R1', 'D1'}
    OUTPUT, CANDIDATE, LIMITS = RECOVERY_OUTPUT, RECOVERY_CANDIDATE, RECOVERY_LIMITS
    LEDGER_SCHEMA = RECOVERY_LEDGER_SCHEMA


def configure_native_recovery_milestone():
    """Separate authority/ledger; the two earlier modes remain opt-in and unchanged."""
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    TRANSFER_MODE = False
    SEQ_MODE = False
    from run_cr12_carrier_poisson_reference import NATIVE_OUTPUT, NATIVE_CANDIDATE, NATIVE_LIMITS
    RECOVERY_MODE = NATIVE_MODE = True
    FABRIC_MODE = False
    EXEC_MODE = False
    OUTPUT, CANDIDATE, LIMITS = NATIVE_OUTPUT, NATIVE_CANDIDATE, NATIVE_LIMITS
    LEDGER_SCHEMA = NATIVE_LEDGER_SCHEMA
    RECOVERY_ROLES = {'DIAG_NATIVE', 'R1', 'D1'}


def configure_fabric_intervention_milestone():
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    TRANSFER_MODE = False
    SEQ_MODE = False
    RECOVERY_MODE = FABRIC_MODE = True
    NATIVE_MODE = False
    EXEC_MODE = False
    OUTPUT, CANDIDATE, LIMITS = fabric.OUTPUT, fabric.CANDIDATE, fabric.LIMITS
    LEDGER_SCHEMA, RECOVERY_ROLES = FABRIC_LEDGER_SCHEMA, set(fabric.ROLES)


def configure_fabric_off_execution():
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    TRANSFER_MODE = False
    SEQ_MODE = False
    RECOVERY_MODE = EXEC_MODE = True
    NATIVE_MODE = FABRIC_MODE = False
    OUTPUT,CANDIDATE,LIMITS=execution.OUTPUT,execution.CANDIDATE,execution.LIMITS
    LEDGER_SCHEMA,RECOVERY_ROLES=EXEC_LEDGER_SCHEMA,set(execution.CASES)


def configure_sequential_legacy():
    """New ledger and observation contract; the validated closeout stays v1."""
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    TRANSFER_MODE = False
    RECOVERY_MODE = EXEC_MODE = SEQ_MODE = True
    NATIVE_MODE = FABRIC_MODE = False
    OUTPUT,CANDIDATE,LIMITS=sequential.OUTPUT,sequential.CANDIDATE,sequential.LIMITS
    LEDGER_SCHEMA,RECOVERY_ROLES=SEQ_LEDGER_SCHEMA,set(sequential.CASES)


def transfer_helpers(candidate=None):
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_lifecycle_m2n4_integrated_demo_v1':
        import _cr12_integrated_demo_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2':
        import _cr12_shared_speed_margin_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=="cr12_task_station_lifecycle_m2n4_shared_eval_v1":
        import _cr12_shared_eval_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_lifecycle_m2n4_baseline_v1':
        import _cr12_multi_robot_supervision
        return _cr12_multi_robot_supervision
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_lifecycle_m1n2_v1':
        import _cr12_two_task_continuation_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_lifecycle_m1n1_v1':
        import _cr12_lifecycle_reconnection_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_hold_camera_v1':
        import _cr12_hold_camera_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_arm_positioning_v1':
        import _cr12_arm_positioning_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_sleep_off_intervention_v1':
        import _cr12_sleep_off_intervention_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_root_link_sleep_state_diagnostic_v1':
        import _cr12_root_link_sleep_state_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_root_body_twist_reread_diagnostic_v1':
        import _cr12_root_body_twist_reread_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_parking_observation_v1':
        import _cr12_task_station_parking_observation_supervision as helpers
        return helpers
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_planar_acceleration_diagnostic_v1':
        import _cr12_task_station_acceleration_diagnostic_supervision
        return _cr12_task_station_acceleration_diagnostic_supervision
    if (CANDIDATE if candidate is None else candidate)=='cr12_task_station_planar_motion_v1':
        import _cr12_task_station_planar_supervision
        return _cr12_task_station_planar_supervision
    if (CANDIDATE if candidate is None else candidate)=='cr12_mounted_identifiable_translation_v1':
        import _cr12_identifiable_translation_supervision
        return _cr12_identifiable_translation_supervision
    if (CANDIDATE if candidate is None else candidate)=='cr12_mounted_compact_closeout_v1':
        import _cr12_compact_closeout_supervision
        return _cr12_compact_closeout_supervision
    if (CANDIDATE if candidate is None else candidate)=='cr12_mounted_passive_settling_v1':
        import _cr12_mounted_settling_supervision
        return _cr12_mounted_settling_supervision
    if (CANDIDATE if candidate is None else candidate)=='cr12_mounted_native_drive_evidence_v1':
        import _cr12_mounted_drive_supervision
        return _cr12_mounted_drive_supervision
    if candidate=='cr12_mounted_carrier_numpy_readiness_v2' or (candidate is None and CANDIDATE=='cr12_mounted_carrier_numpy_readiness_v2'):
        import _cr12_mounted_readiness_supervision
        return _cr12_mounted_readiness_supervision
    if candidate is None and MOUNTED_MODE:
        import _cr12_mounted_transfer_supervision
        return _cr12_mounted_transfer_supervision
    if candidate is not None:
        import _cr12_carrier_transfer_contract as minimal
        if candidate!=minimal.CANDIDATE:
            import _cr12_mounted_transfer_supervision
            if candidate!=_cr12_mounted_transfer_supervision.contract.CANDIDATE:
                raise ValueError('Unknown carrier transfer candidate')
            return _cr12_mounted_transfer_supervision
    import _cr12_carrier_transfer_supervision
    return _cr12_carrier_transfer_supervision


def configure_carrier_transfer():
    """Select new carrier evidence gates; retain the same owned/role loop."""
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, MOUNTED_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    MOUNTED_MODE=False
    import _cr12_carrier_transfer_contract as contract
    RECOVERY_MODE = EXEC_MODE = TRANSFER_MODE = True
    NATIVE_MODE = FABRIC_MODE = SEQ_MODE = False
    OUTPUT,CANDIDATE,LIMITS=contract.OUTPUT,contract.CANDIDATE,contract.LIMITS
    LEDGER_SCHEMA='cr12_carrier_transfer_four_app_ledger_v1'
    # A and conditionally admitted B consume this same four-App ledger.
    from _cr12_mounted_transfer_contract import ACTIVE_CASES as mounted_cases
    RECOVERY_ROLES=set(contract.ACTIVE_CASES)|set(mounted_cases)


def configure_mounted_transfer():
    """Conditional B shares A's four slots and cumulative owned-tree budget."""
    global RECOVERY_MODE, NATIVE_MODE, FABRIC_MODE, EXEC_MODE, SEQ_MODE, TRANSFER_MODE, MOUNTED_MODE, OUTPUT, CANDIDATE, LIMITS, LEDGER_SCHEMA, RECOVERY_ROLES
    import _cr12_mounted_transfer_contract as mounted
    import _cr12_carrier_transfer_contract as minimal
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=mounted.OUTPUT,mounted.CANDIDATE,mounted.LIMITS
    LEDGER_SCHEMA='cr12_carrier_transfer_four_app_ledger_v1'
    RECOVERY_ROLES=set(minimal.ACTIVE_CASES)|set(mounted.ACTIVE_CASES)


def configure_mounted_readiness():
    """New independent four-App ledger; the owned lifecycle itself is unchanged."""
    global RECOVERY_MODE,NATIVE_MODE,FABRIC_MODE,EXEC_MODE,SEQ_MODE,TRANSFER_MODE,MOUNTED_MODE,OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_mounted_readiness_contract as readiness
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=readiness.OUTPUT,readiness.CANDIDATE,readiness.LIMITS
    LEDGER_SCHEMA='cr12_mounted_readiness_four_app_ledger_v2'
    RECOVERY_ROLES=set(readiness.ACTIVE_CASES)


def capture_supported():
    return NATIVE_MODE or FABRIC_MODE


def configure_mounted_drive_evidence():
    """Independent read-only evidence budget; reuse the existing owned lifecycle."""
    global RECOVERY_MODE,NATIVE_MODE,FABRIC_MODE,EXEC_MODE,SEQ_MODE,TRANSFER_MODE,MOUNTED_MODE,OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_mounted_drive_contract as evidence
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=evidence.OUTPUT,evidence.CANDIDATE,evidence.LIMITS
    LEDGER_SCHEMA='cr12_mounted_drive_evidence_three_app_ledger_v1'
    RECOVERY_ROLES=set(evidence.ACTIVE_CASES)


def configure_mounted_settling():
    """Independent sixty-sample passive window; unchanged owned process lifecycle."""
    global RECOVERY_MODE,NATIVE_MODE,FABRIC_MODE,EXEC_MODE,SEQ_MODE,TRANSFER_MODE,MOUNTED_MODE,OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_mounted_settling_contract as settling
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=settling.OUTPUT,settling.CANDIDATE,settling.LIMITS
    LEDGER_SCHEMA='cr12_mounted_settling_three_app_ledger_v1'
    RECOVERY_ROLES=set(settling.ACTIVE_CASES)


def configure_compact_closeout():
    """Separate compact sealing smoke budget over unchanged role-aware ownership."""
    global RECOVERY_MODE,NATIVE_MODE,FABRIC_MODE,EXEC_MODE,SEQ_MODE,TRANSFER_MODE,MOUNTED_MODE,OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_compact_closeout_contract as compact
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=compact.OUTPUT,compact.CANDIDATE,compact.LIMITS
    LEDGER_SCHEMA='cr12_compact_closeout_three_app_ledger_v1'
    RECOVERY_ROLES=set(compact.ACTIVE_CASES)


def configure_identifiable_translation():
    """Explicit bounded translation profile; retain the owned process loop."""
    global RECOVERY_MODE,NATIVE_MODE,FABRIC_MODE,EXEC_MODE,SEQ_MODE,TRANSFER_MODE,MOUNTED_MODE,OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_identifiable_translation_contract as translation
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=translation.OUTPUT,translation.CANDIDATE,translation.LIMITS
    LEDGER_SCHEMA='cr12_identifiable_translation_three_app_ledger_v1'
    RECOVERY_ROLES=set(translation.ACTIVE_CASES)


def configure_task_station_planar_motion():
    """Independent fixed task station and PARK budget over the same owned loop."""
    global RECOVERY_MODE,NATIVE_MODE,FABRIC_MODE,EXEC_MODE,SEQ_MODE,TRANSFER_MODE,MOUNTED_MODE,OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_task_station_planar_contract as planar
    RECOVERY_MODE=EXEC_MODE=TRANSFER_MODE=MOUNTED_MODE=True
    NATIVE_MODE=FABRIC_MODE=SEQ_MODE=False
    OUTPUT,CANDIDATE,LIMITS=planar.OUTPUT,planar.CANDIDATE,planar.LIMITS
    LEDGER_SCHEMA='cr12_task_station_planar_three_app_ledger_v1'
    RECOVERY_ROLES=set(planar.ACTIVE_CASES)


def configure_task_station_acceleration_diagnostic():
    """Explicit new diagnostic semantics; unchanged owned scheduling and bounds."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_task_station_acceleration_diagnostic_profile as diagnostic
    configure_task_station_planar_motion()
    OUTPUT,CANDIDATE,LIMITS=diagnostic.OUTPUT,diagnostic.CANDIDATE,diagnostic.LIMITS
    LEDGER_SCHEMA='cr12_task_station_acceleration_diagnostic_three_app_ledger_v1'
    RECOVERY_ROLES=set(diagnostic.ACTIVE_CASES)


def uses_native_capture(frozen):
    return fabric.is_capture_role(frozen['run_role']) if FABRIC_MODE else frozen.get('run_role') == 'DIAG_NATIVE'


def configure_task_station_parking_observation():
    """New independent fixed observation budget; same physical and closeout loop."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_task_station_parking_observation_profile as observation
    configure_task_station_planar_motion()
    OUTPUT,CANDIDATE,LIMITS=observation.OUTPUT,observation.CANDIDATE,observation.LIMITS
    LEDGER_SCHEMA='cr12_task_station_parking_observation_two_app_ledger_v1'
    RECOVERY_ROLES=set(observation.ACTIVE_CASES)


def configure_root_body_twist_reread():
    """Independent diagnostic budget on the accepted parking owned loop."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_root_body_twist_reread_profile as diagnostic
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=diagnostic.OUTPUT,diagnostic.CANDIDATE,diagnostic.LIMITS
    LEDGER_SCHEMA='cr12_root_body_twist_reread_two_app_ledger_v1'
    RECOVERY_ROLES=set(diagnostic.ACTIVE_CASES)


def configure_root_link_sleep_state():
    """One explicitly authorized App on the existing owned loop."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_root_link_sleep_state_profile as diagnostic
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=diagnostic.OUTPUT,diagnostic.CANDIDATE,diagnostic.LIMITS
    LEDGER_SCHEMA='cr12_root_link_sleep_state_one_app_ledger_v1'
    RECOVERY_ROLES=set(diagnostic.ACTIVE_CASES)


def configure_sleep_off_intervention():
    """One intervention plus at most one justified engineering recovery App."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_sleep_off_intervention_profile as intervention
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=intervention.OUTPUT,intervention.CANDIDATE,intervention.LIMITS
    LEDGER_SCHEMA='cr12_sleep_off_intervention_two_app_ledger_v1'
    RECOVERY_ROLES=set(intervention.ACTIVE_CASES)


def configure_arm_positioning():
    """Approved independent two-App finite arm budget on the same owned loop."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_arm_positioning_profile as arm
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=arm.OUTPUT,arm.CANDIDATE,arm.LIMITS
    LEDGER_SCHEMA='cr12_arm_positioning_two_app_ledger_v1'
    RECOVERY_ROLES=set(arm.ACTIVE_CASES)


def configure_hold_camera():
    """New independent 2-App/2500s hold and Camera budget, original owned loop."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_hold_camera_profile as hold
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=hold.OUTPUT,hold.CANDIDATE,hold.LIMITS
    LEDGER_SCHEMA='cr12_hold_camera_two_app_ledger_v1'
    RECOVERY_ROLES=set(hold.ACTIVE_CASES)


def configure_lifecycle_reconnection():
    """Independent approved lifecycle budget; unchanged process-role policy."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_lifecycle_reconnection_profile as lifecycle
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=lifecycle.OUTPUT,lifecycle.CANDIDATE,lifecycle.LIMITS
    LEDGER_SCHEMA='cr12_lifecycle_reconnection_two_app_ledger_v1'
    RECOVERY_ROLES=set(lifecycle.ACTIVE_CASES)


def configure_two_task_continuation(*,output=None):
    """Independent explicit N2 budget; existing role classification is unchanged."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_two_task_continuation_profile as two
    configure_task_station_parking_observation()
    OUTPUT,CANDIDATE,LIMITS=two.OUTPUT,two.CANDIDATE,two.LIMITS
    LEDGER_SCHEMA='cr12_two_task_continuation_two_app_ledger_v1'
    if output is not None:
        from _cr12_two_task_run_group import validate_output
        OUTPUT=validate_output(output)
        LEDGER_SCHEMA='cr12_two_task_engineering_recovery_ledger_v1'
    RECOVERY_ROLES=set(two.ACTIVE_CASES)


def configure_multi_robot_baseline(*,output=None):
    """Independent authorized M2 budget; original process role/closeout rules."""
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_multi_robot_profile as multi
    from _cr12_two_task_run_group import validate_multi_robot_output
    configure_task_station_parking_observation()
    OUTPUT=validate_multi_robot_output(multi.OUTPUT if output is None else output)
    CANDIDATE,LIMITS=multi.CANDIDATE,multi.LIMITS
    LEDGER_SCHEMA='cr12_multi_robot_baseline_two_app_ledger_v1'
    RECOVERY_ROLES=set(multi.ACTIVE_CASES)


def configure_shared_evaluation(*,output=None):
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES
    import _cr12_shared_eval_profile as profile
    from _cr12_two_task_run_group import validate_shared_output
    configure_task_station_parking_observation()
    OUTPUT=validate_shared_output(profile.OUTPUT if output is None else output)
    CANDIDATE,LIMITS=profile.CANDIDATE,profile.LIMITS
    LEDGER_SCHEMA="cr12_shared_evaluation_two_app_ledger_v1"
    RECOVERY_ROLES=set(profile.ACTIVE_CASES)

def configure_shared_speed_margin(*,output=None,closeout_contract=None,wait_policy=None,normal_watchdog_s=None,scenario='baseline',shared_learning=False,shared_learned_eval=False):
    global OUTPUT,CANDIDATE,LIMITS,LEDGER_SCHEMA,RECOVERY_ROLES,FAILED_CLOSEOUT_CONTRACT,WAIT_POLICY,NORMAL_WATCHDOG_S
    from _cr12_demo_spec import current_contract
    profile=current_contract(scenario)
    if shared_learning and shared_learned_eval:raise ValueError('Training and frozen evaluation are exclusive')
    if shared_learned_eval:
        if scenario!='staggered-multidirection-demo':raise ValueError('Frozen W1 requires the bound staggered scene')
        from _cr12_shared_frozen_policy import FrozenW1ExecutionContract
        profile=FrozenW1ExecutionContract(profile)
    if shared_learning:
        if scenario!='staggered-multidirection-demo':raise ValueError('Shared learning requires the current staggered scene')
        from _cr12_shared_learning_profile import SharedLearningExecutionContract
        profile=SharedLearningExecutionContract(profile)
    if scenario in ('integrated-demo','central-camera-check','staggered-multidirection-demo','layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'):
        import _cr12_integrated_demo_supervision as selected_review
        selected_review.contract=profile
        if scenario in ('layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'):
            selected_review.ENTRY='scripts/environments/run_cr12_layout_b_probe.py'
    from _cr12_two_task_run_group import validate_speed_margin_output
    from _cr12_failure_closeout_contract import validate_wait_policy
    selected=validate_wait_policy(wait_policy,normal_watchdog_s)
    configure_task_station_parking_observation()
    if closeout_contract not in (None,'failed_closeout_v1'):
        raise ValueError('Unknown explicit failed-closeout software contract')
    OUTPUT=validate_speed_margin_output(profile.OUTPUT if output is None else output,closeout_contract=closeout_contract,
        wait_policy=wait_policy,normal_watchdog_s=normal_watchdog_s)
    FAILED_CLOSEOUT_CONTRACT=closeout_contract
    WAIT_POLICY,NORMAL_WATCHDOG_S=selected['wait_policy'],selected['normal_watchdog_s']
    CANDIDATE,LIMITS=profile.CANDIDATE,profile.LIMITS
    LEDGER_SCHEMA=("cr12_fixed5s_handoff_one_app_ledger_v1" if WAIT_POLICY else
        "cr12_handoff_closeout_recovery_one_app_ledger_v1" if closeout_contract else
        "cr12_shared_speed_margin_one_app_ledger_v1")
    RECOVERY_ROLES=set(profile.ACTIVE_CASES)

def cumulative_tree_limit():
    if CANDIDATE=='cr12_task_station_lifecycle_m2n4_integrated_demo_v1':return LIMITS['cumulative_tree_s']
    if CANDIDATE=='cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2':return 13000
    if CANDIDATE=="cr12_task_station_lifecycle_m2n4_shared_eval_v1":return 23000
    if CANDIDATE=='cr12_task_station_lifecycle_m2n4_baseline_v1':return 9000
    if CANDIDATE=='cr12_task_station_lifecycle_m1n2_v1':return 4800
    if CANDIDATE=='cr12_task_station_lifecycle_m1n1_v1':return 2500
    if CANDIDATE=='cr12_task_station_hold_camera_v1':return 2500
    if CANDIDATE=='cr12_task_station_arm_positioning_v1':return 2400
    if CANDIDATE=='cr12_task_station_sleep_off_intervention_v1':return 1800
    if CANDIDATE=='cr12_root_link_sleep_state_diagnostic_v1':return 900
    if CANDIDATE=='cr12_root_body_twist_reread_diagnostic_v1':return 1800
    if CANDIDATE=='cr12_task_station_parking_observation_v1':return 1800
    if CANDIDATE=='cr12_task_station_planar_acceleration_diagnostic_v1':return 2700
    if CANDIDATE=='cr12_task_station_planar_motion_v1':return 2700
    if CANDIDATE=='cr12_mounted_identifiable_translation_v1':return 2700
    if CANDIDATE in ('cr12_mounted_native_drive_evidence_v1','cr12_mounted_passive_settling_v1','cr12_mounted_compact_closeout_v1'):return 2700
    return 7200 if NATIVE_MODE else 3600


def role_limits(frozen):
    diagnostic = NATIVE_MODE and frozen.get('run_role') == 'DIAG_NATIVE'
    return dict(constructor_s=LIMITS['diag_constructor_s'] if diagnostic else LIMITS['constructor_s'],
        owned_tree_s=LIMITS['diag_owned_tree_s'] if diagnostic else LIMITS['owned_tree_s'],
        closing_s=LIMITS['diag_closing_s'] if diagnostic else LIMITS['closing_s'])


def app_limit():
    if CANDIDATE=='cr12_task_station_lifecycle_m2n4_integrated_demo_v1':return 1
    if CANDIDATE=='cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2':return 1
    if CANDIDATE=="cr12_task_station_lifecycle_m2n4_shared_eval_v1":return 2
    if CANDIDATE=='cr12_task_station_lifecycle_m2n4_baseline_v1':return 2
    if CANDIDATE=='cr12_task_station_lifecycle_m1n2_v1':return 2
    if CANDIDATE=='cr12_task_station_lifecycle_m1n1_v1':return 2
    if CANDIDATE=='cr12_task_station_hold_camera_v1':return 2
    if CANDIDATE=='cr12_task_station_arm_positioning_v1':return 2
    if CANDIDATE=='cr12_task_station_sleep_off_intervention_v1':return 2
    if CANDIDATE=='cr12_root_link_sleep_state_diagnostic_v1':return 1
    if CANDIDATE=='cr12_root_body_twist_reread_diagnostic_v1':return 2
    if CANDIDATE=='cr12_task_station_parking_observation_v1':return 2
    if CANDIDATE=='cr12_task_station_planar_acceleration_diagnostic_v1':return 3
    if CANDIDATE=='cr12_task_station_planar_motion_v1':return 3
    if CANDIDATE=='cr12_mounted_identifiable_translation_v1':return 3
    if CANDIDATE in ('cr12_mounted_native_drive_evidence_v1','cr12_mounted_passive_settling_v1','cr12_mounted_compact_closeout_v1'):return 3
    return 4 if FABRIC_MODE or EXEC_MODE else (6 if RECOVERY_MODE else 3)


def attempt_path(index):
    if type(index) is not int or not 1 <= index <= app_limit():
        raise ValueError('Attempt is outside this task unified App budget')
    return OUTPUT/f'attempt_{index:02d}'


def _jsonl(path):
    def reject(value):
        raise ValueError('Nonfinite JSON: '+value)
    return [json.loads(line, parse_constant=reject)
            for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def ledger_state(rows):
    """Fail closed on an interrupted reservation; never silently reuse an App slot."""
    state = {}
    for row in rows:
        index = row.get('attempt_index')
        if (row.get('schema') != LEDGER_SCHEMA or type(index) is not int or not 1 <= index <= app_limit()
                or row.get('case_id') not in (RECOVERY_ROLES if TRANSFER_MODE else execution.CASES if EXEC_MODE else ('R1', 'D1'))):
            raise ValueError('Foreign or malformed unified App ledger')
        if RECOVERY_MODE and (row.get('run_role') not in RECOVERY_ROLES
                or row['case_id'] != (row['run_role'] if EXEC_MODE else ('D1' if row['run_role'] == 'D1' else 'R1'))):
            raise ValueError('Recovery ledger role and tensor case differ')
        event = row.get('event')
        if event == 'reserved':
            if index != len(state)+1 or index in state:
                raise ValueError('App reservation duplicated or noncontiguous')
            state[index] = dict(row, events=['reserved'])
        else:
            current = state.get(index)
            binding = ('case_id', 'preflight_sha256', 'run_role') if RECOVERY_MODE else ('case_id', 'preflight_sha256')
            if current is None or any(row.get(k) != current.get(k) for k in binding):
                raise ValueError('App ledger event does not bind its reservation')
            no_process = RECOVERY_MODE and event == 'completed' and row.get('process_created') is False
            expected = 'process_created' if current['events'] == ['reserved'] and not no_process else 'completed'
            if event != expected or current['events'][-1] == 'completed':
                raise ValueError('App creation/completion duplicated or reordered')
            current['events'].append(event)
            current.update(row)
    if RECOVERY_MODE:
        cumulative_tree_seconds(state)
        if NATIVE_MODE and sum(v.get('run_role') == 'DIAG_NATIVE' for v in state.values()) > 3:
            raise ValueError('The native milestone allows at most three diagnostic Apps')
        if FABRIC_MODE and sum(v.get('run_role') == fabric.ON_MATCH for v in state.values()) > 1:
            raise ValueError('Fabric intervention permits at most one matched-on App')
    elif sum(v.get('recovery_kind') in RECOVERY_KINDS for v in state.values()) > 1:
        raise ValueError('The shared recovery opportunity was consumed twice')
    return state


def cumulative_tree_seconds(state):
    elapsed = 0.0
    for row in state.values():
        if row['events'][-1] != 'completed':
            continue
        value = row.get('elapsed_seconds')
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('Completed recovery App has no trustworthy elapsed time')
        elapsed += value
    return elapsed


class RecoveryStageBudget(StageBudget):
    """One extra cumulative deadline on the existing owned-process budget."""
    def __init__(self, started, remaining_s, *, role_bounds=None):
        super().__init__(started)
        if not math.isfinite(remaining_s) or remaining_s <= 0:
            raise ValueError('Milestone cumulative owned-tree budget exhausted')
        self.milestone_deadline = started + remaining_s
        self.role_bounds = role_bounds

    def deadlines(self):
        if self.role_bounds is None:
            limits = super().deadlines()
        else:
            cap = self.role_bounds
            limits = [(self.started+cap['owned_tree_s'], self.started+cap['owned_tree_s']-10, 'owned_tree')]
            if self.constructor is not None and (self.ready is None or self.ready-self.constructor > cap['constructor_s']):
                limits.append((self.constructor+cap['constructor_s'], self.constructor+cap['constructor_s']-5, 'constructor'))
            if self.closing is not None:
                limits.append((self.closing+cap['closing_s'], self.closing+cap['closing_s']-5, 'closing'))
        return limits + [(self.milestone_deadline,
            self.milestone_deadline-10, 'milestone_cumulative')]

    def evidence(self, ended):
        result = super().evidence(ended)
        if self.role_bounds is not None:
            result['role_limits'] = self.role_bounds
            result['constructor_limit_exceeded'] = (self.ready is not None
                and self.ready-self.constructor > self.role_bounds['constructor_s'])
        return result


def read_ledger():
    path = OUTPUT/'repro/app_ledger.jsonl'
    state = ledger_state(_jsonl(path)) if path.exists() else {}
    for index, row in state.items():
        attempt = attempt_path(index)
        if owned.sha(attempt/'preflight.json') != row['preflight_sha256']:
            raise ValueError('Reserved preflight bytes changed')
        if row['events'][-1] == 'completed' and owned.sha(attempt/'supervisor_result.json') != row['supervisor_sha256']:
            raise ValueError('Completed supervisor bytes changed')
    return state


def append_ledger(row):
    path = OUTPUT/'repro/app_ledger.jsonl'
    existing = _jsonl(path) if path.exists() else []
    row = dict(schema=LEDGER_SCHEMA, recorded_at=owned.now(), **row)
    ledger_state(existing+[row])
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(row, allow_nan=False)+'\n')
        stream.flush(); os.fsync(stream.fileno())


def validate_hashes(frozen):
    required=transfer_helpers(frozen.get('candidate')).REQUIRED if TRANSFER_MODE else REQUIRED
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing reference, reused supervisor or startup dependencies')
    if SEQ_MODE and not {'scripts/environments/_cr12_sequential_legacy_contract.py',
            'scripts/environments/_cr12_sequential_legacy_runtime.py'} <= set(frozen['direct_input_sha256']):
        raise ValueError('Sequential contract and implementation must be frozen')
    if EXEC_MODE and not {'scripts/environments/_cr12_fabric_off_execution_contract.py',
            'scripts/environments/_cr12_role_aware_closeout.py','scripts/environments/_cr12_fabric_intervention.py',
            'scripts/environments/_cr12_fabric_initialization.py','scripts/environments/_cr12_fabric_off_target_runtime.py'} <= set(frozen['direct_input_sha256']):
        raise ValueError('Execution contract and role-aware closeout inputs must be frozen')
    if FABRIC_MODE and not {'scripts/environments/_cr12_fabric_intervention_contract.py',
            'scripts/environments/_cr12_fabric_initialization.py',
            'scripts/environments/_cr12_fabric_intervention.py',
            'scripts/environments/_cr12_cupti_callback_capture.py'} <= set(frozen['direct_input_sha256']):
        raise ValueError('Fabric profile must freeze its shared contract and unchanged capture adapter')
    for group in ('direct_input_sha256', 'installed_source_sha256', 'cpu_evidence_sha256'):
        if type(frozen.get(group)) is not dict or not frozen[group]:
            raise ValueError('Nonempty source/installed/CPU evidence maps are required')
        for name, digest in frozen[group].items():
            path = Path(name)
            if group != 'installed_source_sha256':
                if path.is_absolute(): raise ValueError('Repository evidence paths must be relative')
                path = (ROOT/path).resolve(strict=True)
                if not path.is_relative_to(ROOT) or 'AgentRead' in path.parts:
                    raise ValueError('Evidence escapes the repository or includes navigation')
            elif not path.is_absolute():
                raise ValueError('Installed inputs require explicit absolute paths')
            if owned.sha(path) != digest:
                raise ValueError('Frozen input changed: '+name)
    for name, digest in frozen.get('asset_sha256', {}).items():
        path = Path(name)
        if owned.sha(path if path.is_absolute() else ROOT/path) != digest:
            raise ValueError('Frozen local asset changed: '+name)


def _validate_common(frozen, index):
    if TRANSFER_MODE:
        if frozen.get('candidate') in ('cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):
            if frozen.get('closeout_contract')!=FAILED_CLOSEOUT_CONTRACT:
                raise ValueError('Supervisor explicit closeout contract and frozen entry differ')
            from _cr12_failure_closeout_contract import validate_wait_policy
            if validate_wait_policy(frozen.get('wait_policy'),frozen.get('normal_watchdog_s'))!=dict(
                    wait_policy=WAIT_POLICY,normal_watchdog_s=NORMAL_WATCHDOG_S):
                raise ValueError('Supervisor explicit wait policy and frozen entry differ')
        if frozen.get('candidate') in ('cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):
            from _cr12_two_task_run_group import validate_run_group
            two=transfer_helpers(frozen['candidate']).contract
            if validate_run_group(frozen,candidate_contract=two)!=OUTPUT:
                raise ValueError('Supervisor ledger and frozen run-group output differ')
        transfer_helpers(frozen.get('candidate')).validate_frozen(frozen,index=index)
        validate_hashes(frozen)
        return
    if not FABRIC_MODE and frozen.get('closeout_recovery') is not None:
        raise ValueError('Full extension closeout recovery is restricted to the independent Fabric profile')
    if (frozen.get('candidate') != CANDIDATE or frozen.get('case_id') not in (execution.CASES if EXEC_MODE else ('R1', 'D1'))
            or type(frozen.get('attempt_index')) is not int or frozen['attempt_index'] != index
            or frozen.get('cpu_checks_passed') is not True
            or not exact(frozen.get('limits'), execution.limits(frozen['case_id']) if EXEC_MODE else LIMITS) or not exact(frozen.get('comparison'), COMPARISON)
            or not exact(frozen.get('profile'), sequential.profile_manifest() if SEQ_MODE else execution.profile_manifest() if EXEC_MODE else fabric.profile_manifest() if FABRIC_MODE else protocol_manifest())
            or not exact(frozen.get('startup_recovery'), recovery_manifest())):
        raise ValueError('Reference identity, CPU admission or frozen contracts differ')
    validate_hashes(frozen)
    if RECOVERY_MODE:
        validate_recovery_contract(frozen, index)


def validate_recovery_contract(frozen, index):
    if SEQ_MODE:
        return validate_sequential_contract(frozen,index)
    if EXEC_MODE:
        return validate_execution_contract(frozen,index)
    role, reason = frozen.get('run_role'), frozen.get('recovery_reason') or {}
    if (role not in RECOVERY_ROLES or frozen['case_id'] != ('D1' if role == 'D1' else 'R1')
            or type(frozen.get('execution_conditions')) is not dict or not frozen['execution_conditions']
            or reason.get('kind') not in (MILESTONE_REASONS | {'conditional_confirmation', 'matched_on_comparison', 'reviewed_engineering_fix'} if FABRIC_MODE else MILESTONE_REASONS)
            or type(reason.get('previous_attempt')) is not int or reason['previous_attempt'] != index-1):
        raise ValueError('Recovery role, purpose or common execution conditions are absent')
    for field in ('purpose', 'change', 'falsifier', 'semantic_impact'):
        if type(reason.get(field)) is not str or not reason[field].strip():
            raise ValueError('Recovery purpose requires '+field)
    _review_evidence(dict(evidence=reason.get('previous_evidence')))
    validate_recovery_environment(frozen)
    recovery_viewport_tokens(frozen)
    if FABRIC_MODE:
        validate_fabric_contract(frozen)
    elif NATIVE_MODE:
        validate_native_capture_plan(frozen)
        if role == 'DIAG_NATIVE':
            if not exact(frozen.get('diagnostic_contract'),
                    dict(endpoint='first_play', play=True, physics_cap=5, target_calls=0)):
                raise ValueError('DIAG_NATIVE uses the frozen first-play, zero-target five-event prefix')
        elif frozen.get('diagnostic_contract') is not None:
            raise ValueError('Formal cases cannot retain a native diagnostic contract')
    elif role == 'DIAG':
        diag = frozen.get('diagnostic_contract') or {}
        if (diag.get('endpoint') not in ('source_create', 'first_play')
                or type(diag.get('play')) is not bool
                or diag['play'] != (diag['endpoint'] == 'first_play')
                or type(diag.get('physics_cap')) is not int or not 0 <= diag['physics_cap'] <= 13
                or (diag['play'] and diag['physics_cap'] < 1)
                or (not diag['play'] and diag['physics_cap'] != 0)
                or type(diag.get('target_calls')) is not int or diag['target_calls'] != 0):
            raise ValueError('DIAG needs a frozen no-target endpoint and bounded physics contract')
    elif frozen.get('diagnostic_contract') is not None:
        raise ValueError('A DIAG contract cannot qualify a formal reference case')


def validate_recovery_environment(frozen):
    """One documented process-local DIAG setting; never inherit it into R1/D1."""
    diagnostic = frozen.get('diagnostic_environment', {})
    if EXEC_MODE:
        if diagnostic != {}:raise ValueError('Uninstrumented execution rejects diagnostic environment')
        return {}
    if capture_supported():
        if not exact(diagnostic, {}) or (frozen.get('execution_conditions') or {}).get('cuda_launch_blocking') is not False:
            raise ValueError('Native capture cannot stack CUDA_LAUNCH_BLOCKING or arbitrary environment settings')
        return {}
    if type(diagnostic) is not dict or not (exact(diagnostic, {})
            or exact(diagnostic, {'CUDA_LAUNCH_BLOCKING': '1'})):
        raise ValueError('Only the frozen CUDA_LAUNCH_BLOCKING=1 diagnostic environment is allowed')
    blocking = bool(diagnostic)
    if blocking and frozen.get('run_role') != 'DIAG':
        raise ValueError('Synchronous CUDA diagnostics cannot become a formal R1/D1 condition')
    if (frozen.get('execution_conditions') or {}).get('cuda_launch_blocking') is not blocking:
        raise ValueError('Frozen execution conditions must state the actual CUDA diagnostic timing setting')
    return diagnostic


def build_failed_closeout_administrative_budget(frozen, *, started, prior_cumulative_s,
        cumulative_limit_s, issued_at_s, attempt):
    """Transmit real supervisor hard deadlines; reserve subtraction belongs to the consumer.

    Windows Python time.monotonic uses the same system-wide clock in this parent
    and its fixed-environment child. No epoch/native-time conversion is made.
    """
    if (frozen.get('closeout_contract')!='failed_closeout_v1' or frozen.get('candidate') not in (
            'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')):
        raise ValueError('Administrative transfer requires the explicit approved software contract')
    values=(started,prior_cumulative_s,cumulative_limit_s,issued_at_s)
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in values):
        raise ValueError('Finite supervisor monotonic timestamps and accounting required')
    limits=frozen['limits'];owned_limit=limits['owned_tree_s'];closing=limits['closing_s']
    expected=13000
    if frozen['candidate']=='cr12_task_station_lifecycle_m2n4_integrated_demo_v1':
        from _cr12_demo_spec import contract_from_frozen
        expected=contract_from_frozen(frozen).LIMITS['owned_tree_s']
    if (owned_limit!=expected or cumulative_limit_s!=expected or closing!=60 or
            prior_cumulative_s<0 or (not limits.get('soft_resource_wall') and prior_cumulative_s>=cumulative_limit_s) or issued_at_s<started):
        raise ValueError('Original one-attempt hard administrative limits required')
    attempt=Path(attempt).resolve()
    if (frozen.get('attempt_index')!=1 or attempt.name!='attempt_01' or
            attempt.parent!=ROOT/frozen['run_group']['output_relative_path']):
        raise ValueError('Budget must bind the exact fresh owned attempt')
    from _cr12_failure_closeout_contract import apply_resource_plan
    return apply_resource_plan(dict(schema='cr12_failed_closeout_administrative_budget_v1',
        closeout_contract='failed_closeout_v1',candidate=frozen['candidate'],
        clock_domain='python.time.monotonic.system_wide',source='owned_supervisor_before_resume',
        clock_implementation=time.get_clock_info('monotonic').implementation,
        supervisor_started_s=started,issued_at_s=issued_at_s,run_group=str(attempt.parent),
        attempt_path=str(attempt),attempt_index=1,owned_limit_s=owned_limit,
        cumulative_limit_s=cumulative_limit_s,prior_cumulative_s=prior_cumulative_s,
        owned_hard_deadline_s=started+owned_limit,
        cumulative_hard_deadline_s=started+cumulative_limit_s-prior_cumulative_s,
        closing_seconds=closing,closing_reserve_s=5.,owned_reserve_s=10.,cumulative_reserve_s=10.,
        earlier_closing_started_s=None,play_hard_deadline_s=None,
        deadline_kind='RAW_HARD_NOT_RESERVE_SUBTRACTED'),limits)


def build_child_environment(frozen, inherited=None, *, attempt=None,administrative_budget=None):
    env = dict(os.environ if inherited is None else inherited)
    overrides, removed = dict(owned.OVERRIDES), []
    env.update(overrides)
    # Never inherit a previous group's dynamic deadline into an unrelated run.
    inherited_closeout_budget=env.pop(FAILED_CLOSEOUT_BUDGET_ENV,None)
    inherited_wait_policy=env.pop(WAIT_POLICY_ENV,None)
    from _cr12_failure_closeout_contract import validate_wait_policy
    selected_wait=validate_wait_policy(frozen.get('wait_policy'),frozen.get('normal_watchdog_s'))
    if selected_wait['wait_policy'] is not None:
        if (frozen.get('closeout_contract')!='failed_closeout_v1' or frozen.get('candidate') not in (
                'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')):
            raise ValueError('W5 child environment requires the explicitly frozen speed-margin closeout contract')
        value=json.dumps(selected_wait,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        env[WAIT_POLICY_ENV]=overrides[WAIT_POLICY_ENV]=value
    elif inherited_wait_policy is not None:removed.append(WAIT_POLICY_ENV)
    if frozen.get('closeout_contract')=='failed_closeout_v1':
        if administrative_budget is None:
            raise ValueError('Explicit failed closeout requires actual supervisor hard deadlines')
        from _cr12_failure_closeout_contract import validate_administrative_budget
        # Validate a detached normalized copy; preserve the exact transmitted
        # packet so command/result and child input share one JSON identity.
        validate_administrative_budget(administrative_budget)
        if (attempt is None or administrative_budget.get('attempt_path')!=str(Path(attempt).resolve())
                or administrative_budget.get('run_group')!=str(Path(attempt).resolve().parent)
                or administrative_budget.get('candidate')!=frozen.get('candidate')
                or administrative_budget.get('attempt_index')!=frozen.get('attempt_index')):
            raise ValueError('Administrative deadlines belong to a different execution identity')
        value=json.dumps(administrative_budget,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        env[FAILED_CLOSEOUT_BUDGET_ENV]=overrides[FAILED_CLOSEOUT_BUDGET_ENV]=value
    else:
        if frozen.get('closeout_contract') is not None or administrative_budget is not None:
            raise ValueError('No administrative deadline transfer for an unknown/legacy contract')
        if inherited_closeout_budget is not None:removed.append(FAILED_CLOSEOUT_BUDGET_ENV)
    if RECOVERY_MODE:
        diagnostic = validate_recovery_environment(frozen)
        env.pop('CUDA_LAUNCH_BLOCKING', None)
        if not diagnostic:
            removed.append('CUDA_LAUNCH_BLOCKING')
        env.update(diagnostic)
        overrides.update(diagnostic)
    if capture_supported() or EXEC_MODE:
        env.pop('CUDA_LOG_FILE', None)
        if uses_native_capture(frozen):
            if attempt is None:
                raise ValueError('Native logging requires its exact fresh attempt output path')
            path = native_capture_path(attempt, frozen)
            env['CUDA_LOG_FILE'] = str(path)
            overrides['CUDA_LOG_FILE'] = str(path)
        else:
            removed.append('CUDA_LOG_FILE')
    return env, overrides, removed


def validate_native_capture_plan(frozen):
    role, plan = frozen.get('run_role'), frozen.get('capture_plan')
    expected = 'cuda_driver_error_log' if uses_native_capture(frozen) else 'none'
    if (frozen.get('execution_conditions') or {}).get('native_capture') != expected:
        raise ValueError('Frozen native capture condition differs from the run role')
    if not uses_native_capture(frozen):
        if plan is not None or 'native_supplement' in (frozen.get('execution_conditions') or {}):
            raise ValueError('Formal R1/D1 cannot retain a diagnostic capture plan')
        return
    required = {'tool', 'output', 'driver_path', 'driver_sha256', 'driver_version',
                'plan_path', 'plan_sha256', 'external_tool_process', 'automatic_replay', 'cuda_launch_blocking'}
    if type(plan) is not dict or not required <= set(plan):
        raise ValueError('Native capture plan is incomplete')
    if (plan['tool'] != 'cuda_driver_error_log' or plan['output'] != 'capture/cuda_driver.log'
            or any(plan[k] is not False for k in ('external_tool_process', 'automatic_replay', 'cuda_launch_blocking'))
            or Path(plan['driver_path']).resolve() != Path('C:/Windows/System32/nvcuda.dll').resolve()
            or type(plan['driver_version']) is not str or not re.fullmatch(r'\d+(?:\.\d+){3}', plan['driver_version'])):
        raise ValueError('Only the audited process-local CUDA driver error log is admitted')
    if owned.sha(plan['driver_path']) != plan['driver_sha256']:
        raise ValueError('Audited CUDA driver bytes changed')
    _review_evidence(dict(evidence=[dict(path=plan['plan_path'], sha256=plan['plan_sha256'],
        review='Frozen capture plan; replay off and driver-in-target scope explicitly declared')]))
    validate_native_supplement(frozen)


def validate_native_supplement(frozen):
    plan = frozen.get('capture_plan') or {}
    conditions = frozen.get('execution_conditions') or {}
    if 'supplement' not in plan:
        if 'native_supplement' in conditions:
            raise ValueError('Supplement execution condition has no frozen capture plan')
        return
    supplement = plan['supplement']
    expected = dict(tool=NATIVE_SUPPLEMENT, library_path=CUPTI_LIBRARY,
        file_version='2023.1.1.0', expected_api_version=18,
        output='capture/cupti_driver.jsonl', max_bytes=134217728, stack_frames=48, ring_events=256)
    if (not uses_native_capture(frozen) or type(supplement) is not dict
            or set(supplement) != set(expected) | {'library_sha256'}
            or conditions.get('native_supplement') != NATIVE_SUPPLEMENT
            or any(not exact(supplement.get(key), value) for key, value in expected.items())):
        raise ValueError('Only the frozen bounded CUPTI driver callback supplement is admitted')
    if owned.sha(CUPTI_LIBRARY) != supplement['library_sha256']:
        raise ValueError('Audited CUPTI library bytes changed')


def native_capture_path(attempt, frozen):
    path = (Path(attempt)/frozen['capture_plan']['output']).resolve()
    if not path.is_relative_to(Path(attempt).resolve()) or path.name != 'cuda_driver.log':
        raise ValueError('Native capture output escaped its owned attempt')
    return path


def validate_execution_contract(frozen,index):
    case=execution.require_case(frozen.get('case_id'));reason=frozen.get('recovery_reason') or {}
    from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
    if (frozen.get('run_role')!=case or not exact(frozen.get('fabric_contract'),execution.fabric_contract(case))
            or not exact(frozen.get('execution_conditions'),execution.execution_conditions(RECOVERY_EXECUTION_CONDITIONS))
            or frozen.get('diagnostic_environment',{})!={}
            or any(frozen.get(k) is not None for k in ('capture_plan','diagnostic_contract','closeout_recovery',
                'native_supplement','r1_reference','r1_attempt','capture_reference','capture_attempt'))):
        raise ValueError('Independent uninstrumented Fabric-off execution contract differs')
    if (reason.get('kind') not in {'initial_case','same_condition_retry','engineering_repair','reviewed_engineering_fix','conditional_target'}
            or type(reason.get('previous_attempt')) is not int or reason['previous_attempt']!=index-1
            or any(type(reason.get(k)) is not str or not reason[k].strip() for k in ('purpose','change','falsifier','semantic_impact'))):
        raise ValueError('Execution attempt needs a precise prior-evidence repair purpose')
    _review_evidence(dict(evidence=reason.get('previous_evidence')))
    recovery_viewport_tokens(frozen)
    role_closeout.validate_policy(frozen.get('closeout_policy'),frozen.get('helper_images'))
    for row in frozen['helper_images'].values():
        if owned.sha(row['path'])!=row['sha256']:raise ValueError('Audited helper image changed')
    historical=frozen.get('historical_fabric_on') or {}
    if (historical.get('result_path')!='logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
            or owned.sha(ROOT/historical['result_path'])!=historical.get('result_sha256')):
        raise ValueError('Execution must retain the exact original Poisson scene reference')
    if case==execution.INIT and any(k in frozen for k in ('init_attempt','init_reference')):
        raise ValueError('Fresh initialization cannot import an old qualification')
    if frozen.get('closeout_recovery_audit') is not None and (index<=1 or case!=execution.INIT
            or reason.get('kind')!='reviewed_engineering_fix'):
        raise ValueError('Supplemental closure audit is only a fresh reviewed initialization repair')


def validate_sequential_contract(frozen,index):
    case=sequential.require_case(frozen.get('case_id'))
    from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
    if (frozen.get('run_role')!=case
            or not exact(frozen.get('fabric_contract'),sequential.fabric_contract(case))
            or not exact(frozen.get('sequential_contract'),sequential.observation_contract())
            or not exact(frozen.get('execution_conditions'),sequential.execution_conditions(RECOVERY_EXECUTION_CONDITIONS))
            or frozen.get('diagnostic_environment',{})!={}
            or any(frozen.get(k) is not None for k in ('capture_plan','diagnostic_contract','closeout_recovery',
                'native_supplement','r1_reference','r1_attempt','capture_reference','capture_attempt',
                'init_attempt','init_reference','closeout_recovery_audit'))):
        raise ValueError('Sequential execution must retain the exact uninstrumented observation contract')
    reason=frozen.get('recovery_reason') or {}
    if (reason.get('kind') not in {'initial_case','same_condition_retry','engineering_repair','reviewed_engineering_fix'}
            or type(reason.get('previous_attempt')) is not int or reason['previous_attempt']!=index-1
            or any(type(reason.get(k)) is not str or not reason[k].strip() for k in ('purpose','change','falsifier','semantic_impact'))):
        raise ValueError('Sequential attempt needs a precise evidence-backed purpose')
    _review_evidence(dict(evidence=reason.get('previous_evidence')))
    recovery_viewport_tokens(frozen)
    role_closeout.validate_policy(frozen.get('closeout_policy'),frozen.get('helper_images'))
    for row in frozen['helper_images'].values():
        if owned.sha(row['path'])!=row['sha256']:raise ValueError('Audited helper image changed')
    sequential.validate_initialization_compatibility(frozen)


def validate_fabric_contract(frozen):
    role = fabric.require_role(frozen.get('run_role'))
    from run_cr12_carrier_poisson_reference import RECOVERY_EXECUTION_CONDITIONS
    closeout = frozen.get('closeout_recovery')
    if closeout is not None and not exact(closeout, fabric.closeout_contract()):
        raise ValueError('Unknown Fabric closeout recovery contract')
    if (frozen.get('case_id') != 'R1' or frozen.get('diagnostic_contract') is not None
            or not exact(frozen.get('fabric_contract'), fabric.fabric_contract(role))
            or not exact(frozen.get('execution_conditions'), fabric.execution_conditions(RECOVERY_EXECUTION_CONDITIONS, role,
                full_extension_shutdown=closeout is not None))):
        raise ValueError('Fabric intervention has a separate exact zero-target NumPy initialization contract')
    if any(key in frozen for key in ('r1_reference', 'r1_attempt', 'reference_input_compatibility')):
        raise ValueError('Fabric diagnostics cannot import or confer formal R1/D1 qualification')
    historical = frozen.get('historical_fabric_on') or {}
    if (historical.get('result_path') != 'logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
            or owned.sha(ROOT/historical['result_path']) != historical.get('result_sha256')):
        raise ValueError('Fabric intervention must bind the preserved complete historical on-scene')
    validate_native_capture_plan(frozen)
    if fabric.is_capture_role(role) and 'supplement' not in (frozen.get('capture_plan') or {}):
        raise ValueError('Fabric capture keeps the same driver and CUPTI observation conditions')
    if role == fabric.ON_MATCH:
        justification = frozen.get('on_match_justification') or {}
        differences = justification.get('common_condition_changes')
        if (type(differences) is not list or not differences
                or any(type(value) is not str or not value.strip() for value in differences)
                or type(justification.get('distinguishing_question')) is not str
                or not justification['distinguishing_question'].strip()):
            raise ValueError('The one ON_MATCH requires a distinct common-condition question')
        _review_evidence(justification)
    elif frozen.get('on_match_justification') is not None:
        raise ValueError('Only ON_MATCH can consume the matched comparison authority')


def recovery_viewport_tokens(frozen):
    setting = (frozen.get('execution_conditions') or {}).get('viewport_startup')
    if setting is None:
        return []
    if setting != DEFERRED_VIEWPORT:
        raise ValueError('Unknown recovery viewport startup condition')
    return [DEFERRED_VIEWPORT_TOKEN]


def recovery_outcome(entry, outer, *, run_role, qualified=False):
    """Native origin stops an App; experimental evidence decides milestone scope."""
    if TRANSFER_MODE:
        return transfer_helpers(entry.get('candidate',outer.get('candidate'))).outcome(entry,outer)
    if EXEC_MODE:
        return execution_outcome(entry,outer)
    if FABRIC_MODE:
        return fabric_outcome(entry, outer, run_role=run_role)
    runtime = entry.get('runtime') or {}
    failure = runtime.get('first_failure') or {}
    category = failure.get('category') or entry.get('classification')
    config, view = entry.get('reference_configuration') or {}, entry.get('native_view') or {}
    observation = runtime.get('last_observed') or {}
    stamp = observation.get('clock') or {}
    phase = runtime.get('observed_phase')
    valid_observation = (phase in ('BETWEEN_PRE_AND_POST', 'OUTSIDE_STEP')
        and stamp.get('phase') == phase and stamp.get('play_generation') == 1
        and exact(stamp, observation.get('after_clock')) and bool(observation.get('identity'))
        and observation.get('source') == 'native_rigid_body_view'
        and observation.get('body_path') == BODY_PATH
        and observation.get('frame') == 'world' and observation.get('meters_per_stage_unit') == .01
        and type(observation.get('pose_xyzw')) is list and len(observation['pose_xyzw']) == 7
        and all(type(v) in (int, float) and math.isfinite(v) for v in observation['pose_xyzw'])
        and type(stamp.get('pre_count')) is int and type(stamp.get('post_count')) is int
        and stamp['pre_count']-stamp['post_count'] == stamp.get('pending')
        and stamp.get('pending') in (0, 1))
    established = (bool(config) and config.get('admission_problems') == []
        and view.get('backend_ordinal') == -1 and view.get('count') == 1 and view.get('valid') is True
        and valid_observation
        and type(runtime.get('target_attempts')) is int and runtime['target_attempts'] > 0)
    if NATIVE_MODE and run_role == 'DIAG_NATIVE':
        established = False
    errors = [failure] + [v for v in entry.get('native_errors', []) if isinstance(v, dict)]
    specific_rejection = any('kinematic target' in v.get('message', '').lower()
        and any(word in v.get('message', '').lower() for word in ('not implemented', 'not supported', 'unsupported'))
        for v in errors)
    explicit_unsupported = category == 'BACKEND_UNSUPPORTED' or (specific_rejection
        and type(runtime.get('target_attempts')) is int and runtime['target_attempts'] > 0)
    response_gate = failure.get('where') == 'legacy_callback' and failure.get('message') in (
        'Next-callback target pose mismatch', 'No distinguishable target response',
        'Native target call rejected', 'Immediate relocation or echo')
    valid_failure = run_role in ('R1', 'D1') and (explicit_unsupported or
        (established and response_gate and category == 'REFERENCE_RESPONSE_NOT_OBSERVED'))
    state, reason, stop = 'RECOVERY_PENDING', 'startup_or_probe_repair_remains_authorized', False
    if qualified and run_role == 'D1':
        state, reason, stop = 'MILESTONE_STOP', 'formal_R1_and_D1_qualified', True
    elif qualified and run_role == 'R1':
        reason = 'qualified_R1_allows_matching_fresh_D1'
    elif valid_failure:
        state, reason, stop = 'VALID_CASE_FAILURE', 'unsupported_backend' if explicit_unsupported else 'valid_native_target_failure', True
    elif outer.get('all_owned_processes_exited') is not True:
        state, reason, stop = 'MILESTONE_STOP', 'owned_tree_not_known_closed', True
    return dict(attempt_state='ATTEMPT_COMPLETE' if qualified else 'ATTEMPT_STOP',
        milestone_state=state, milestone_stop_required=stop, milestone_reason=reason,
        valid_experiment_established=established, failure_category=category,
        diagnostic_only=run_role in ('DIAG', 'DIAG_NATIVE'))


def candidate_stop_required(entry, read_error=None, native_faults=()):
    """Only positively identified ordinary wiring failures may get source review."""
    runtime = entry.get('runtime') or {}
    failure = runtime.get('first_failure') or {}
    category = entry.get('classification', failure.get('category'))
    physics = runtime.get('physics') or {}
    if (category in STOP_CATEGORIES or failure.get('category') in STOP_CATEGORIES
            or entry.get('probe_evidence_complete') is True or native_faults
            or any(v.get('physics_relevant') is True for v in entry.get('native_errors', []) if isinstance(v, dict))
            or runtime.get('target_attempts') or physics.get('completed') or physics.get('started')):
        return True
    failures = entry.get('failures') or []
    first = failures[0] if failures else {}
    known_zero = (type(runtime.get('target_attempts')) is int and runtime['target_attempts'] == 0
        and type(physics.get('started')) is int and physics['started'] == 0
        and type(physics.get('completed')) is int and physics['completed'] == 0
        and entry.get('native_errors') == [] and entry.get('status') == 'FAILED'
        and category in ('ENGINEERING_ERROR', 'UNCLASSIFIED_EXCEPTION')
        and first.get('type') in ('TypeError', 'AttributeError', 'ImportError', 'ModuleNotFoundError', 'NameError', 'KeyError'))
    return False if not read_error and known_zero else None


def protocol_record_checks(entry, attempt):
    """Reconcile durable producer records; no new native read or target evaluation."""
    result = dict(complete=False, errors=[])
    try:
        rows = _jsonl(attempt/'probe_trace.jsonl')
        if [v['journal_sequence'] for v in rows] != list(range(1, len(rows)+1)):
            raise ValueError('Protocol journal sequence is incomplete')
        if any(v.get('case_id', entry['case_id'] if v.get('event') == 'native_parameter' else None)
               != entry['case_id'] for v in rows):
            raise ValueError('Journal case identity changed')
        groups = {name: [v for v in rows if v.get('event') == name] for name in
                  ('target_before', 'target_return', 'actual_read', 'interval_evidence', 'probe_sealed', 'failure', 'play_armed')}
        before, returned, intervals = (groups[k] for k in ('target_before', 'target_return', 'interval_evidence'))
        actuals = groups['actual_read']
        callbacks = [v for v in actuals if v['phase'] == 'callback_pre_write']
        immediate = [v for v in actuals if v['phase'] == 'target_immediate']
        if (len(before) != 3 or len(returned) != 3 or len(callbacks) != 6 or len(immediate) != 3
                or len(intervals) != 5 or len(groups['probe_sealed']) != 1 or groups['failure']
                or len(groups['play_armed']) != 1):
            raise ValueError('Incomplete three-target/six-callback/five-interval journal')
        manifest = protocol_manifest()
        for i, (b, r, im) in enumerate(zip(before, returned, immediate), 1):
            target = [[manifest['expected_x'][i-1], 0., 150., 0., 0., 0., 1.]]
            if (b['callback'] != i or r['callback'] != i or r.get('returned') is False
                    or not (b['journal_sequence'] < r['journal_sequence'] < im['journal_sequence'])
                    or b['source_input']['target'] != target or b['submitted_input']['target'] != target
                    or b['submitted_input']['indices'] != [0]
                    or b['clock'] != r['before_clock'] or r['before_clock'] != r['after_clock']):
                raise ValueError('Original target, normal return or durable call ordering differs')
        phases = {v['actual']['clock']['phase'] for v in callbacks}
        if len(phases) != 1:
            raise ValueError('Legacy observation phase changed')
        for previous, current in zip(callbacks, callbacks[1:]):
            p, c = previous['actual']['clock'], current['actual']['clock']
            if any(c[k] != p[k]+1 for k in ('pre_count', 'post_count')):
                raise ValueError('Missing or repeated same-phase physical opportunity')
        for i, row in enumerate(intervals, 2):
            if row['callback'] != i or row['velocity_phase'] != 'UNKNOWN':
                raise ValueError('Unexpected interval order or unsupported velocity claim')
            errors = row['pose_error_stage_rad']
            if not (0 <= errors[0] <= COMPARISON['position_stage_cm_abs']
                    and 0 <= errors[1] <= COMPARISON['rotation_rad_abs']):
                raise ValueError('Saved target or hold pose error exceeds the frozen gate')
        seal = groups['probe_sealed'][0]
        disk = owned.read_json(attempt/'probe_result.json')
        disk = disk.get('probe', disk)
        if not exact(seal['probe'], entry['sealed_probe']) or not exact(disk, seal['probe']):
            raise ValueError('Durable seal and entry projection disagree')
        if any(v['journal_sequence'] > seal['journal_sequence'] for v in before+intervals):
            raise ValueError('Target or measurement followed the sealed stop latch')
        physics_pre = physics_post = 0
        for row in rows:
            if row.get('event') not in ('physics_pre', 'physics_post'): continue
            if row['event'] == 'physics_pre':
                if physics_pre != physics_post: raise ValueError('Repeated unpaired pre event')
                physics_pre += 1
            else:
                if physics_pre != physics_post+1: raise ValueError('Post event lacks its pre event')
                physics_post += 1
            clock = row['clock']
            if (clock['pre_count'] != physics_pre or clock['post_count'] != physics_post
                    or clock['pending'] != physics_pre-physics_post or clock['play_generation'] != 1):
                raise ValueError('Physical journal counter identity changed')
        result['journal_physics'] = dict(started=physics_pre, completed=physics_post, pending=physics_pre-physics_post)
        counters = entry['runtime']['physics']
        if physics_pre != counters['started'] or physics_post != counters['completed']:
            raise ValueError('Persisted late physical events disagree with final runtime counters')
        result.update(complete=True, target_inputs=3, target_returns=3, actual_reads=9,
            callbacks=6, intervals=5, holds=2, legacy_phase=next(iter(phases)), journal_rows=len(rows))
    except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
        result['errors'].append(repr(exc))
    return result


def fabric_record_checks(entry, attempt, *, target_prefix=False):
    """Reconcile the one original initialization read, never the R1 target protocol."""
    result = dict(complete=False, errors=[])
    try:
        rows = _jsonl(Path(attempt)/'probe_trace.jsonl')
        if [row['journal_sequence'] for row in rows] != list(range(1,len(rows)+1)):
            raise ValueError('Initialization journal sequence is not complete')
        def one(event):
            found = [row for row in rows if row.get('event') == event]
            if len(found) != 1: raise ValueError('Expected one '+event)
            return found[0]
        runtime, sealed = entry['runtime'], entry['sealed_probe']
        boundary, seal, view = (one(name) for name in
            ('initialization_boundary','probe_sealed','view_ready'))
        actual = (next(row for row in rows if row.get('event')=='actual_read'
            and row.get('phase')=='callback_pre_write') if target_prefix else one('actual_read'))
        tensor, create = one('source_tensor_start_return'), one('simulation_view_create_attempt')
        identity = one('initialization_view_identity')['evidence']
        endpoint = one('initialization_endpoint_state')
        sample = actual['actual']; stamp = sample['clock']
        if ((not target_prefix and (actual.get('phase') != 'initialization_zero_target' or boundary.get('endpoint') != fabric.ENDPOINT
                or any(row.get('event','').startswith('target_') for row in rows)
                or any(row.get('event') in ('interval_evidence','source_input','hold_evidence') for row in rows)))
                or create.get('source_frontend') != 'numpy' or create.get('selected_frontend') != 'numpy'
                or tensor.get('source_calls') != dict(create=1,tensor_start=1,target=0)
                or tensor.get('before_clock') != tensor.get('after_clock')):
            raise ValueError('Original NumPy/once-tensor/zero-target evidence differs')
        if not (create['journal_sequence'] < tensor['journal_sequence'] < view['journal_sequence']
                < actual['journal_sequence'] < endpoint['journal_sequence'] < boundary['journal_sequence'] < seal['journal_sequence']):
            raise ValueError('Initialization and sealing order is not established')
        if (not exact(seal['probe'],sealed) or not exact(boundary['actual'],sample)
                or (not target_prefix and (not exact(runtime.get('last_observed'),sample) or not exact(runtime.get('last_accepted'),sample)
                    or not exact(sealed.get('last_observed'),sample) or not exact(sealed.get('last_accepted'),sample)))
                or not exact(boundary['view_evidence'],view['evidence'])
                or not exact(runtime.get('view_evidence'),view['evidence'])
                or not exact(runtime.get('initialization_view_identity'),identity)
                or not exact(runtime.get('endpoint_state_evidence'),endpoint['evidence'])
                or not exact(boundary['endpoint_state_evidence'],endpoint['evidence'])
                or not exact(entry['fabric_intervention']['snapshots']['initialization_endpoint'],endpoint['evidence'])):
            raise ValueError('Durable initial read/view/state and sealed facts disagree')
        if target_prefix:
            first_target=next(row for row in rows if row.get('event')=='target_before')
            if not boundary['journal_sequence']<first_target['journal_sequence']<seal['journal_sequence']:
                raise ValueError('Fresh native initialization did not precede the first target')
        if (sample.get('source') != 'native_rigid_body_view' or sample.get('body_path') != BODY_PATH
                or sample.get('frame') != 'world' or sample.get('meters_per_stage_unit') != .01
                or stamp != sample.get('after_clock') or stamp != boundary['clock'] or stamp != endpoint['clock']
                or stamp.get('phase') not in ('BETWEEN_PRE_AND_POST','OUTSIDE_STEP')
                or stamp.get('play_generation') != 1 or stamp.get('pending') not in (0,1)
                or type(stamp.get('pre_count')) is not int or type(stamp.get('post_count')) is not int
                or stamp['pre_count']-stamp['post_count'] != stamp['pending']):
            raise ValueError('Initial native getter source/clock/phase is not established')
        stage = sample.get('identity') or {}
        if (any(key not in stage for key in ('stage','stage_id','scene','generation'))
                or stage['generation'] != 1 or stage['scene'] != '/World/physicsScene'
                or not exact(identity.get('stage_identity'),stage)
                or identity.get('prim_paths') != [BODY_PATH] or identity.get('backend_ordinal') != -1
                or identity.get('count') != 1 or identity.get('valid') is not True
                or identity.get('frontend') != 'FrontendNumpy'):
            raise ValueError('Original MovingBody view and Stage identity differ')
        from _cr12_fabric_initialization import InitializationRuntime
        for field, width in (('pose_xyzw',7),('raw_twist',6)):
            values = sample.get(field)
            if (type(values) is not list or len(values) != width
                    or any(type(value) not in (int,float) or not math.isfinite(value) for value in values)):
                raise ValueError('Invalid initial native '+field)
        from _cr12_carrier_reference_runtime import INITIAL_POSE, pose_error, NATIVE_DT, TIME_TOLERANCE_S
        distance,angle=pose_error(sample['pose_xyzw'],INITIAL_POSE)
        if distance>COMPARISON['position_stage_cm_abs'] or angle>COMPARISON['rotation_rad_abs']:
            raise ValueError('Initial native pose differs from the original source configuration')
        for key,width in (('pose',7),('twist',6)):
            values=sample['pose_xyzw'] if key=='pose' else sample['raw_twist']
            InitializationRuntime._validate_packet(dict(values=[values],descriptor=sample['metadata'][key]),width)
        parameters = [row for row in rows if row.get('event') == 'native_parameter']
        if len(parameters) != 3: raise ValueError('Initial native parameter prefix is incomplete or repeated')
        for getter,width in (('get_masses',1),('get_coms',7),('get_inertias',9)):
            matched=[row for row in parameters if row.get('getter')==getter]
            if len(matched)!=1:raise ValueError('Missing initial parameter '+getter)
            packet=matched[0];InitializationRuntime._validate_packet(packet['packet'],width)
            if (packet['before_clock'] != packet['after_clock'] or packet['before_clock'] != stamp
                    or not exact(packet['identity'],stage)
                    or not exact(packet['packet'],runtime['native_parameter_packets'][getter])
                    or not exact(packet['packet'],sealed['native_parameter_packets'][getter])):
                raise ValueError('Parameter clock, identity or raw bytes differ')
        pre=post=0
        for row in rows:
            event=row.get('event')
            if event not in ('physics_pre','physics_post'):continue
            if event=='physics_pre':
                if pre!=post:raise ValueError('Repeated unpaired pre')
                pre+=1
            else:
                if pre!=post+1:raise ValueError('Unpaired post')
                post+=1
            if any(row['clock'].get(k)!=v for k,v in dict(pre_count=pre,post_count=post,pending=pre-post,play_generation=1).items()):
                raise ValueError('Journal physical clock counters differ')
            if (abs(row['clock']['started_time_s']-pre*NATIVE_DT)>TIME_TOLERANCE_S
                    or abs(row['clock']['completed_time_s']-post*NATIVE_DT)>TIME_TOLERANCE_S):
                raise ValueError('Recorded native clock differs from the frozen 60Hz step')
        if runtime['physics']['started']!=pre or runtime['physics']['completed']!=post:
            raise ValueError('Late raw physical events differ from final counters')
        result.update(complete=True,journal_rows=len(rows),journal_physics=dict(started=pre,completed=post,pending=pre-post),
            initialization_phase=stamp['phase'],initialization_post_count=stamp['post_count'])
    except Exception as exc:
        result['errors'].append(repr(exc))
    return result


def target_initialization_record_checks(entry,attempt):
    result=fabric_record_checks(entry,attempt,target_prefix=True)
    try:
        rows=_jsonl(Path(attempt)/'probe_trace.jsonl')
        callbacks=[row for row in rows if row.get('event')=='actual_read' and row.get('phase')=='callback_pre_write']
        if len(callbacks)!=6:raise ValueError('Target endpoint requires all six callback reads')
        last=callbacks[-1]['actual']
        for projection in (entry['runtime'],entry['sealed_probe']):
            if (any(not exact(projection.get(name),last) for name in ('last_observed','last_accepted'))
                    or projection.get('observed_phase')!=last['clock']['phase']):
                raise ValueError('Final accepted native sample and clock differ from sixth callback raw')
        endpoint=[row for row in rows if row.get('event')=='execution_endpoint_state']
        if len(endpoint)!=1 or endpoint[0]['clock']!=last['clock']:
            raise ValueError('Execution endpoint and final native sample crossed physics')
    except Exception as exc:
        result['complete']=False;result['errors'].append(repr(exc))
    return result


def fabric_native_audit(entry, outer, attempt):
    """Bounded recorded API returns; a nonfatal unresolved error blocks confirmation."""
    result=dict(clean=False,capture_complete=False,blocking_returns=[],errors=[],
        return_policy='Nonquery returns block automatic confirmation pending semantic review; only known fatal codes are fatal')
    try:
        frozen=owned.read_json(Path(attempt)/'preflight.json');role=frozen['run_role']
        capture=outer.get('capture_summary') or {}
        normal_errors=[row for row in entry.get('native_errors',[]) if
            row.get('physics_relevant') is not False or row.get('graphics_relevant') is True]
        result['normal_native_errors']=len(normal_errors)
        clean=(not normal_errors and entry.get('secondary_failures')==[]
            and outer.get('native_fault_evidence')==[] and not outer.get('supervisor_errors')
            and capture.get('capture_truncated') is False and capture.get('read_error') is None
            and capture.get('first_native_failure') is None and capture.get('external_stop_request') is None)
        if role==fabric.OFF_CONFIRM:
            result['capture_complete']=(capture.get('capture_validity')=='NOT_RUN'
                and outer.get('cuda_log_file_effective')=='UNSET' and outer.get('cuda_launch_blocking_effective')=='UNSET'
                and frozen.get('capture_plan') is None and 'native_supplement' not in frozen['execution_conditions'])
        else:
            plan=frozen['capture_plan'];spec=plan['supplement']
            lines=_jsonl(Path(attempt)/spec['output'])
            def single(event):
                matches=[row for row in lines if row.get('event')==event]
                if len(matches)!=1:raise ValueError('Capture missing/repeated '+event)
                return matches[0]
            start=single('capture_start');close=single('capture_stop');summary=close['summary']
            coverage=single('callback_coverage_begin');single('callback_coverage_end')
            loaded=single('cupti_loaded_library')
            status=[single(name) for name in ('cupti_get_version','cupti_subscribe','cupti_enable_driver_domain')]
            result['capture_complete']=(start.get('pid')==outer.get('target_pid')==coverage.get('pid')
                and start.get('phase')=='target_before_app_launcher' and exact(start.get('spec'),spec)
                and Path(loaded.get('path','UNKNOWN')).resolve()==Path(spec['library_path']).resolve()
                and all(row.get('result')==0 for row in status) and status[0].get('api_version')==18
                and summary.get('closed') is True and summary.get('tool_error') is None
                and summary.get('capture_truncated') is False and close.get('subscription_close_errors')==[]
                and summary.get('callback_counts',{}).get('callbacks',0)>0
                and outer.get('cuda_launch_blocking_effective')=='UNSET'
                and outer.get('cuda_log_file_effective')==str((Path(attempt)/plan['output']).resolve()))
            clean = clean and summary.get('first_error') is None and summary.get('first_fatal') is None
            for row in lines:
                if row.get('event')=='driver_api' and row.get('pid')!=outer.get('target_pid'):
                    raise ValueError('CUPTI callback PID differs from the owned target')
                if row.get('event')!='driver_api' or row.get('site')!='exit' or row.get('result')==0:continue
                function,code=row.get('function',''),row.get('result')
                # Official query status600 is a normal pending result, not an error.
                if code==600 and function.startswith(('cuEventQuery','cuStreamQuery')):continue
                result['blocking_returns'].append(dict(source='CUPTI',seq=row.get('seq'),function=function,result=code))
            driver=Path(attempt)/plan['output']
            if driver.exists():
                for number,line in enumerate(driver.read_text(encoding='utf-8',errors='replace').splitlines(),1):
                    match=re.search(r'Returning\s+(\d+)\s+.*?\sfrom\s+(cu\w+)',line)
                    if match and int(match[1]) and not (int(match[1])==600 and match[2].startswith(('cuEventQuery','cuStreamQuery'))):
                        result['blocking_returns'].append(dict(source='CUDA_LOG_FILE',line=number,function=match[2],result=int(match[1])))
            result['capture_summary']=dict(callbacks=summary.get('callback_counts',{}).get('callbacks'),
                unpersisted_events_evicted=summary.get('unpersisted_events_evicted'),
                full_trace=False,first_error=summary.get('first_error'),first_fatal=summary.get('first_fatal'))
        result['clean']=clean and result['capture_complete'] and not result['blocking_returns']
    except Exception as exc:
        result['errors'].append(repr(exc))
    return result


def fabric_completion_checks(entry, outer, attempt, *, execution_case=False):
    frozen=owned.read_json(Path(attempt)/'preflight.json');role=frozen['run_role']
    state=entry.get('fabric_intervention') or {};snapshots=state.get('snapshots') or {}
    runtime=entry.get('runtime') or {};sealed=entry.get('sealed_probe') or {};p=runtime.get('physics') or {}
    expected=False if execution_case else fabric.expected_fabric_enabled(role);before=snapshots.get('before_intervention') or {}
    phases=['after_intervention','after_stage','pre_play']
    if runtime.get('initialization_boundary_reached') is True:phases.append('initialization_endpoint')
    if execution_case and role==execution.TARGET and runtime.get('status')==PASS:phases.append('execution_endpoint')
    critical=('omni.physx','omni.physx.tensors','omni.physics.tensors','omni.physx.demos','omni.physx.commands')
    intervention=(state.get('schema')=='cr12_fabric_intervention_state_v1' and state.get('role')==role
        and state.get('extension')==fabric.EXTENSION and state.get('required_enabled') is expected
        and state.get('dependencies_isolated') is True and before.get('fabric_enabled') is True
        and state.get('event_capture_errors')==[] and state.get('intervention_count')==(0 if expected else 1)
        and state.get('call_result')==('NOT_REQUESTED_ON_MATCH' if expected else True)
        and before.get('stage_present') is False and before.get('timeline_playing') is False
        and all((before.get('critical_extensions') or {}).get(name) is True for name in critical)
        and state.get('intervention_applied') is (not expected)
        and all((snapshots.get(name) or {}).get('fabric_enabled') is expected
            and exact((snapshots.get(name) or {}).get('critical_extensions'),before.get('critical_extensions')) for name in phases))
    intervention = intervention and all((snapshots.get(name) or {}).get('stage_present') is True
        for name in phases if name in ('after_stage','pre_play','initialization_endpoint','execution_endpoint'))
    for boundary in ('initialization_endpoint','execution_endpoint'):
        if boundary not in phases:continue
        admitted=(snapshots.get('pre_play') or {}).get('output_settings') or {}
        endpoint=(snapshots.get(boundary) or {}).get('output_settings') or {}
        intervention = intervention and all(name in admitted and name in endpoint
            and exact(admitted[name],endpoint[name]) for name in FABRIC_OUTPUT_SETTINGS)
    for name in phases:
        changes=(snapshots.get(name) or {}).get('changes_from_baseline') or {}
        if changes.get('version_changed') or any(value != fabric.EXTENSION and
                any(token in value.lower() for token in ('physx','physics','fabric','renderer','usdrt'))
                for value in changes.get('disabled',[])):
            intervention=False
    config=entry.get('reference_configuration') or {}
    historical=owned.read_json(ROOT/frozen['historical_fabric_on']['result_path'])
    expected_config=dict(historical.get('reference_configuration') or {},fabric_enabled=expected)
    settings=entry.get('source_kit_settings') or {};old_settings=historical.get('source_kit_settings') or {}
    scene_matches=(exact(config,expected_config) and bool(old_settings) and settings.keys()==old_settings.keys()
        and all(type(settings.get(name)) is dict and type(old_settings.get(name)) is dict
            and all(key in settings[name] and key in old_settings[name]
                and exact(settings[name][key],old_settings[name][key]) for key in ('requested','observed'))
            for name in old_settings))
    counts=(all(type(p.get(key)) is int and p[key]>=0 for key in ('started','completed','pending',
        'initialization_completed','measurement_completed','drain_completed','total_completed'))
        and p.get('started',99)<=8 and p.get('completed',99)<=8 and p.get('initialization_completed',99)<=4
        and p.get('drain_completed',99)<=4 and p.get('measurement_completed')==0 and p.get('pending')==0
        and p.get('started')==p.get('completed')==p.get('total_completed')
        and p.get('total_completed')==p.get('initialization_completed',99)+p.get('drain_completed',99))
    raw=fabric_record_checks(entry,attempt)
    native=execution_native_audit(entry,outer,frozen) if execution_case else fabric_native_audit(entry,outer,attempt)
    outer_bounds=all(type(entry.get(name)) in (int,float) and math.isfinite(entry[name]) and 0<=entry[name]<=limit
        for name,limit in (('stage_outer_updates',120),('playing_outer_updates',60),('stage_elapsed_s',120),('playing_elapsed_s',30)))
    zero=(runtime.get('source_calls')==dict(create=1,tensor_start=1,target=0)
        and all(runtime.get(name)==0 for name in ('target_attempts','target_returns','protocol_callbacks','blocked_target_invocations'))
        and runtime.get('target_policy_closed') is True and runtime.get('target_gate_closed') is True
        and runtime.get('original_r1_qualified') is False and runtime.get('d1_qualified') is False)
    close=((execution_case or outer.get('process_exit_pass') is True) and outer.get('target_image_matches_expected') is True
        and outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True
        and outer.get('startup_diagnostics_result',{}).get('status')=='PASS'
        and outer.get('supervisor_errors')==[] and entry.get('simulation_stop_requested') is True
        and entry.get('simulation_stopped_event_observed') is True and runtime.get('stopped_event_observed') is True)
    if frozen.get('closeout_recovery') is not None:
        close = close and exact(entry.get('closeout_recovery'), frozen['closeout_recovery']) \
            and entry.get('effective_app_fast_shutdown') is False
    checks=dict(A_fabric_intervention=intervention,
        B_original_scene=bool(config) and config.get('admission_problems')==[] and config.get('fabric_enabled') is expected and scene_matches,
        C_initialization_boundary=runtime.get('initialization_boundary_reached') is True
            and runtime.get('initialization_status')=='INITIALIZATION_BOUNDARY_REACHED' and raw['complete'],
        D_original_tensor_view=runtime.get('source_tensor_start_returned') is True and runtime.get('simulation_view_creations')==1
            and runtime.get('source_calls')==dict(create=1,tensor_start=1,target=0),
        E_legal_initial_native_read=raw['complete'] and runtime.get('native_parameters_complete') is True
            and sealed.get('initialization_boundary_reached') is True,
        F_no_unresolved_native_or_capture_error=native['clean'] and runtime.get('first_failure') is None
            and runtime.get('secondary_errors')==[] and sealed.get('first_failure') is None,
        G_zero_target_counts_stop_and_exit=zero and counts and outer_bounds and close
            and entry.get('run_role')==role and outer.get('run_role')==role
            and entry.get('lab_reset_calls')==0 and entry.get('explicit_simulate_fetch_render_calls')==0
            and entry.get('business_transitions')==0 and entry.get('no_cr12') is True)
    return dict(checks=checks,protocol_records=raw,native_capture_audit=native)


def fabric_outcome(entry, outer, *, run_role):
    passed=outer.get('diagnostic_initialization_pass') is True
    checks=outer.get('completion_checks') or {}
    errors=[value for value in entry.get('native_errors',[]) if value.get('physics_relevant') or value.get('graphics_relevant')]
    related_native=bool(errors or (outer.get('capture_summary') or {}).get('first_native_failure'))
    state,reason,stop='RECOVERY_PENDING','ordinary_initialization_or_recording_repair_remains_authorized',False
    if outer.get('all_owned_processes_exited') is not True:
        state,reason,stop='MILESTONE_STOP','owned_tree_not_known_closed',True
    elif passed and run_role==fabric.OFF_CAPTURE:
        reason='complete_A_to_G_allows_fresh_uninstrumented_confirmation'
    elif passed:
        state,reason,stop='MILESTONE_STOP','bounded_initialization_comparison_complete',True
    elif (checks.get('A_fabric_intervention') and checks.get('B_original_scene') and related_native
            and outer.get('process_exit_pass') is True
            and (entry.get('runtime') or {}).get('target_attempts')==0):
        state,reason,stop='MILESTONE_STOP','effective_fabric_intervention_native_failure',True
    return dict(attempt_state='ATTEMPT_COMPLETE' if passed else 'ATTEMPT_STOP',
        milestone_state=state,milestone_reason=reason,milestone_stop_required=stop,
        diagnostic_only=True,valid_experiment_established=False,
        original_r1_qualified=False,d1_qualified=False,
        failure_category=entry.get('classification'))


def execution_native_audit(entry,outer,frozen):
    errors=[]
    if (entry.get('project_native_capture')!='NOT_APPLICABLE'
            or entry.get('project_cupti_registration') is not False
            or entry.get('project_native_capture_adapter_loaded') is not False
            or entry.get('project_native_capture_resource_present') is not False
            or entry.get('project_capture_violation_observed')
            or entry.get('effective_app_fast_shutdown') is not True
            or outer.get('cuda_log_file_effective')!='UNSET' or outer.get('cuda_launch_blocking_effective')!='UNSET'
            or frozen.get('capture_plan') is not None or frozen.get('native_supplement') is not None):
        errors.append('Uninstrumented/default-fast-shutdown effective state is not established')
    if (not isinstance(entry.get('native_errors'),list)
            or any(r.get('physics_relevant') or r.get('graphics_relevant') for r in entry.get('native_errors',[]))
            or entry.get('secondary_failures')!=[] or outer.get('native_fault_evidence')!=[]):
        errors.append('Native, graphics or recording error remains')
    return dict(clean=not errors,errors=errors,capture_coverage='NOT_APPLICABLE',
        scope='Ordinary errors and actual native records; no project CUPTI or driver capture claim')


def lifecycle_main_seal_owner_check(row,interval_contract,count,last_exit):
    """Pure evidence seal inside its control scope, after callback owner exit."""
    if not (interval_contract and interval_contract.get('schema') in (
            'cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
            and row.get('event')=='probe_sealed' and row.get('legacy_owner_token') is None
            and row.get('legacy_accepted_sequence') is None):
        return False
    guard=row.get('probe',{}).get('sequential_guard',{})
    physics=row.get('probe',{}).get('physics',{})
    if (any(guard.get(k)!=count for k in ('accepted_entries','completed_exits','last_exit_sequence'))
            or guard.get('active_owner') is not None
            or type(guard.get('control_owner')) is not int or guard['control_owner']<=0
            or guard.get('lock_locked') is not True or guard.get('legacy_busy') is not False
            or not last_exit['journal_sequence']<row['journal_sequence']
            or physics.get('started')!=last_exit['clock']['pre_count']
            or physics.get('completed')!=last_exit['clock']['post_count']
            or physics.get('pending')!=0 or last_exit['clock']['pending']!=0):
        raise ValueError('Lifecycle seal lacks its post-callback control scope and current native boundary')
    return True


def same_boundary_owner_intervals(rows, *, require_complete=True):
    """N2's single main-thread control scope is not an extra physics callback."""
    begins=[r for r in rows if r.get('event')=='lifecycle_runtime_same_boundary_owner_enter']
    ends=[r for r in rows if r.get('event')=='lifecycle_runtime_same_boundary_owner_exit']
    if len(begins)>1 or len(ends)!=len(begins):raise ValueError('Handoff control scope lacks one matching exit')
    result={}
    for begin,end in zip(begins,ends):
        owner=begin['owner'];step=owner['accepted_sequence'];clock=begin['before']['clock']
        previous=[r for r in rows if r.get('event')=='sequential_legacy_exit' and r.get('accepted_sequence')==step]
        following=[r for r in rows if r.get('event')=='sequential_legacy_entry' and r.get('accepted_sequence')==step+1]
        if (owner.get('scope_kind')!='SAME_BOUNDARY_HANDOFF' or owner.get('handoff_serial')!=1
                or owner.get('owner_token')==step or begin.get('legacy_callback') is not False
                or end.get('legacy_callback') is not False or end.get('valid_owner') is not True
                or end.get('release_pending') is not True or end.get('physics_unchanged') is not True
                or not exact(owner,end['owner']) or not exact(clock,end['current_clock'])
                or not previous or not previous[0]['journal_sequence']<begin['journal_sequence']<end['journal_sequence']
                or (following and end['journal_sequence']>=following[0]['journal_sequence'])
                or clock['post_count']!=step or clock['pending']!=0
                or (require_complete and end.get('error') is not None)):
            raise ValueError('Same-boundary main owner lacks original callback exit/clock/real scope identity')
        between=[r for r in rows if begin['journal_sequence']<r['journal_sequence']<end['journal_sequence']]
        if any(r.get('event') in ('sequential_legacy_entry','sequential_legacy_exit','mounted_native_sample') for r in between):
            raise ValueError('Same-boundary scope added a callback or duplicated the actual source')
        result[owner['owner_token']] = (begin,end)
    return result


def sequential_record_checks(entry,attempt,*,require_complete=True,interval_contract=None,raw_rows=None):
    """Reconcile owner entry/exit separately from the unchanged physical gates."""
    result=dict(complete=False,errors=[],thread_migration='LEGACY_THREAD_MIGRATION_NOT_OBSERVED',
        observation_contract='LEGACY_OBSERVATION_CONTRACT_NOT_ESTABLISHED',
        true_reentrancy='NOT_OBSERVED_IN_TESTED_WINDOW')
    native_dt=NATIVE_DT if interval_contract is None else interval_contract['native_dt_s']
    clock_tolerance=TIME_TOLERANCE_S if interval_contract is None else interval_contract['time_tolerance_s']
    callback_limit=6 if interval_contract is None else interval_contract.get('callback_limit',6)
    try:
        rows=_jsonl(Path(attempt)/'probe_trace.jsonl') if raw_rows is None else raw_rows
        entries=[r for r in rows if r.get('event')=='sequential_legacy_entry']
        exits=[r for r in rows if r.get('event')=='sequential_legacy_exit']
        rejected=[r for r in rows if r.get('event')=='sequential_legacy_rejected']
        result.update(accepted_entries=len(entries),completed_exits=len(exits),rejections=len(rejected))
        if any(r.get('classification')=='TRUE_REENTRANCY' for r in rejected):
            result['true_reentrancy']='TRUE_REENTRANCY'
        if [r.get('journal_sequence') for r in rows]!=list(range(1,len(rows)+1)):
            raise ValueError('Sequential journal sequence is incomplete')
        count=len(entries)
        if not 1<=count<=callback_limit or len(exits)!=count or rejected or (require_complete and count!=callback_limit):
            raise ValueError('Accepted entries need matching durable exits without rejection')
        runtime=entry['runtime'];sealed=entry['sealed_probe'];final=runtime['sequential_guard']
        if any(not exact(summary.get('sequential_contract'),sequential.observation_contract())
                for summary in (runtime,sealed)):
            raise ValueError('Runtime observation contract differs')
        native_events={'simulation_view_create_attempt','view_ready','source_tensor_start_return',
            'initialization_view_identity','native_parameter','native_getter_partial','actual_read',
            'initialization_boundary','initialization_endpoint_state','execution_endpoint_state',
            'source_input','target_before','target_return','interval_evidence','probe_sealed','legacy_enter'}
        previous=None;migrations=0;active_by_sequence={}
        identity=entries[0]['identity'];view=exits[0]['view_identity'];phase=entries[0]['clock']['phase']
        if identity.get('generation')!=1 or identity.get('playing') is not True:
            raise ValueError('Current Stage and active PLAY identity are not established')
        if set(view)!={'simulation_view_id','rigid_view_id'} or not all(isinstance(v,str) and v for v in view.values()):
            raise ValueError('Original native view identities are absent')
        for index,(begin,end) in enumerate(zip(entries,exits),1):
            expected_class=('FIRST_CALLBACK' if previous is None else
                'SAME_THREAD_SERIAL' if all(previous[k]==begin[k] for k in ('python_thread_id','native_thread_id')) else 'THREAD_MIGRATED_SERIAL')
            if (any(r.get('accepted_sequence')!=index or r.get('owner_token')!=index for r in (begin,end))
                    or begin.get('classification')!=expected_class or begin.get('previous_exit_sequence')!=index-1
                    or begin.get('nonblocking_acquire') is not True or begin.get('previous_owner_released') is not True
                    or end.get('body_complete') is not True or end.get('owner_valid') is not True
                    or end.get('physics_identity_unchanged') is not True or end.get('release_pending') is not True
                    or end.get('dispatch_status') not in (('RETURNED',) if require_complete else ('RETURNED','RAISED','FAILURE_LATCHED'))
                    or (require_complete and end.get('dispatch_error') is not None)
                    or end.get('entry_monotonic_ns')!=begin.get('monotonic_ns')
                    or any(row.get('monotonic_clock')!='perf_counter_ns' for row in (begin,end))
                    or not begin['journal_sequence']<end['journal_sequence']
                    or not begin['monotonic_ns']<=end['monotonic_ns']):
                raise ValueError('Accepted owner/exit ordering or durable release prefix differs')
            for field in ('python_thread_id','native_thread_id','monotonic_ns'):
                if any(type(row.get(field)) is not int or row[field]<=0 for row in (begin,end)):
                    raise ValueError('Actual thread or monotonic identity is absent')
            if (any(begin[k]!=end[k] for k in ('python_thread_id','native_thread_id','clock','identity'))
                    or not exact(begin['identity'],identity) or not exact(end['view_identity'],view)
                    or not exact(begin['view_identity'],dict(simulation_view_id=None,rigid_view_id=None) if index==1 else view)):
                raise ValueError('Callback identity changed between entry and exit')
            clock=begin['clock']
            if (clock.get('phase')!=phase or phase not in ('OUTSIDE_STEP','BETWEEN_PRE_AND_POST')
                    or clock.get('play_generation')!=1 or clock.get('scene')!=identity.get('scene')
                    or clock.get('pending')!=(0 if phase=='OUTSIDE_STEP' else 1)
                    or clock.get('pre_count')-clock.get('post_count')!=clock.get('pending')
                    or abs(clock.get('dt_s')-native_dt)>clock_tolerance):
                raise ValueError('Callback phase/generation/native interval differs')
            if previous is not None:
                if (not previous['journal_sequence']<begin['journal_sequence']
                        or not previous['monotonic_ns']<=begin['monotonic_ns']
                        or any(clock[k]!=previous['clock'][k]+1 for k in ('pre_count','post_count'))
                        or abs(clock['completed_time_s']-previous['clock']['completed_time_s']-native_dt)>clock_tolerance):
                    raise ValueError('Callback did not follow the preceding durable exit and one physical interval')
            migrations+=int(expected_class=='THREAD_MIGRATED_SERIAL')
            active_by_sequence[index]=(begin,end)
            previous=end
        handoffs=(same_boundary_owner_intervals(rows,require_complete=require_complete)
            if interval_contract and interval_contract.get('schema')=='cr12_task_station_lifecycle_m1n2_v1' else {})
        for row in rows:
            event=row.get('event');token=row.get('legacy_owner_token');sequence=row.get('legacy_accepted_sequence')
            if event not in native_events and token is None and sequence is None:continue
            if lifecycle_main_seal_owner_check(row,interval_contract,count,exits[-1]):continue
            is_handoff=token in handoffs
            if is_handoff:
                handoff_begin,handoff_end=handoffs[token]
                owner=handoff_begin['owner']
                if sequence!=owner['accepted_sequence']:
                    raise ValueError('Handoff native record changed its source boundary')
                begin=dict(handoff_begin,clock=handoff_begin['before']['clock']);end=handoff_end
            elif type(token) is not int or token!=sequence or token not in active_by_sequence:
                raise ValueError('Native/protocol record lacks its accepted owner')
            else:begin,end=active_by_sequence[token]
            if not begin['journal_sequence']<=row['journal_sequence']<=end['journal_sequence']:
                raise ValueError('Native/protocol record escaped the accepted ownership interval')
            clocks=[row[k] for k in ('clock','before_clock','after_clock') if k in row]
            if isinstance(row.get('actual'),dict):
                clocks += [row['actual'][k] for k in ('clock','after_clock') if k in row['actual']]
            def owner_clock_matches(value):
                if (interval_contract is not None and interval_contract.get('native_pair_clock') is True
                        and (event.startswith('mounted_') or
                            (interval_contract.get('schema') == 'cr12_mounted_identifiable_translation_v1'
                             and event.startswith('identifiable_translation_')) or
                            (interval_contract.get('schema') in ('cr12_task_station_planar_motion_v1',
                                'cr12_task_station_planar_acceleration_diagnostic_v1', 'cr12_task_station_parking_observation_v1', 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', 'cr12_task_station_arm_positioning_v1', 'cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
                             and event.startswith('task_station_planar_')) or
                            (interval_contract.get('schema') in ('cr12_task_station_arm_positioning_v1','cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
                             and event.startswith('arm_positioning_')))
                        and isinstance(value,list) and len(value)==2):
                    return (type(value[0]) is int and value[0]==begin['clock']['post_count']
                        and type(value[1]) in (int,float) and math.isfinite(value[1])
                        and abs(value[1]-begin['clock']['completed_time_s'])<=clock_tolerance)
                return exact(value,begin['clock'])
            if any(not owner_clock_matches(value) for value in clocks):
                raise ValueError('Native operation clock differs from its owner entry')
        seals=[r for r in rows if r.get('event')=='probe_sealed']
        if len(seals)!=1 or not exact(seals[0]['probe'],sealed):
            raise ValueError('Sequential seal does not match its durable projection')
        prefix=sealed['sequential_guard'];last=entries[-1]
        expected_owner={key:last[key] for key in ('owner_token','accepted_sequence','python_thread_id','native_thread_id')}
        lifecycle_main_seal=(interval_contract is not None
            and interval_contract.get('schema') in ('cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
            and exits[-1]['journal_sequence']<seals[0]['journal_sequence'])
        if lifecycle_main_seal:
            if not lifecycle_main_seal_owner_check(seals[0],interval_contract,count,exits[-1]):
                raise ValueError('Lifecycle main seal lacks the exited callback and current control scope')
        elif (prefix.get('accepted_entries')!=count or prefix.get('completed_exits')!=count-1 or prefix.get('last_exit_sequence')!=count-1
                or prefix.get('lock_locked') is not True or prefix.get('legacy_busy') is not True
                or not exact(prefix.get('active_owner'),expected_owner) or prefix.get('complete') is not False
                or not last['journal_sequence']<seals[0]['journal_sequence']<exits[-1]['journal_sequence']):
            raise ValueError('Seal must retain its actual active-entry/durable-exit prefix')
        for summary in (prefix,final):
            if (summary.get('schema')!=sequential.GUARD_SCHEMA or summary.get('thread_migrations')!=migrations
                    or summary.get('rejections')!=[] or summary.get('exit_recording_errors')!=[]
                    or summary.get('deferred_failures_pending')!=0 or summary.get('deferred_cleanups_pending')!=0):
                raise ValueError('Sequential guard retained a rejected/incomplete recording state')
        if (any(final.get(k)!=count for k in ('accepted_entries','completed_exits','last_exit_sequence'))
                or any(final.get(k) is not None for k in ('active_owner','control_owner'))
                or final.get('lock_locked') is not False or final.get('legacy_busy') is not False
                or (require_complete and (final.get('complete') is not True or runtime.get('sequential_contract_complete') is not True))):
            raise ValueError('Final durable exit and ownership release are not established')
        stops=[row for row in rows if row.get('event')=='sequential_stop_requested']
        if len(stops)!=1:raise ValueError('Exactly one actual post-exit stop delivery is required')
        stop=stops[0]
        if (not exits[-1]['journal_sequence']<stop['journal_sequence'] or stop.get('last_exit_sequence')!=count
                or stop.get('active_owner') is not None or stop.get('lock_locked') is not False
                or stop.get('monotonic_clock')!='perf_counter_ns'
                or stop.get('actual_request_returned') is not True
                or not exits[-1]['monotonic_ns']<=stop['issued_monotonic_ns']
                or (not lifecycle_main_seal and not stop['queued_monotonic_ns']<=exits[-1]['monotonic_ns'])
                or not stop['queued_monotonic_ns']<=stop['issued_monotonic_ns']<=stop['returned_monotonic_ns']
                or final.get('stop_request_pending') is not False or final.get('stop_requested') is not True
                or final.get('stop_request_returned') is not True
                or not stop.get('reasons') or not exact(final.get('stop_reasons'),stop['reasons'])
                or final.get('stop_queued_monotonic_ns')!=stop['queued_monotonic_ns']
                or final.get('stop_issued_monotonic_ns')!=stop['issued_monotonic_ns']):
            raise ValueError('Actual stop delivery did not follow the durable owner exit and release')
        cleanups=[row for row in rows if row.get('event')=='source_STOPPED_cleanup']
        if (len(cleanups)!=1 or any(row.get('event')=='source_STOPPED_cleanup_not_executed' for row in rows)
                or final.get('cleanup_dispatch')!='ORIGINAL_STOPPED_CALL_CONTEXT_ONLY'
                or final.get('cleanup_rejections')!=[]):
            raise ValueError('Original STOPPED cleanup was rejected or moved out of its source context')
        cleanup=cleanups[0];requested=cleanup.get('sequential_cleanup_request') or {}
        if (cleanup.get('cleanup_context_retained') is not True or cleanup.get('owner_absent') is not True
                or not exits[-1]['journal_sequence']<cleanup['journal_sequence']
                or any(type(cleanup.get('cleanup_'+field)) is not int
                    or cleanup['cleanup_'+field]<=0 or cleanup['cleanup_'+field]!=requested.get(field)
                    for field in ('python_thread_id','native_thread_id'))):
            raise ValueError('USD cleanup did not retain the original STOPPED callback thread after owner exit')
        result.update(complete=True,thread_migrations=migrations,
            same_boundary_control_scopes=len(handoffs),
            thread_migration='LEGACY_THREAD_MIGRATION_OBSERVED' if migrations else 'LEGACY_THREAD_MIGRATION_NOT_OBSERVED',
            full_protocol_ownership=count==callback_limit and require_complete,
            observation_contract='LEGACY_OBSERVATION_CONTRACT_PASS' if require_complete else 'VALID_SERIAL_FAILURE_PREFIX')
    except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:
        result['errors'].append(repr(exc))
    return result


def execution_completion_checks(entry,outer,attempt):
    frozen=owned.read_json(Path(attempt)/'preflight.json');case=frozen['case_id']
    common=fabric_completion_checks(entry,outer,attempt,execution_case=True)
    if case==execution.INIT:
        checks=dict(common['checks']);checks['experiment_bounds_and_stop']=checks.pop('G_zero_target_counts_stop_and_exit')
        raw=common['protocol_records']
    else:
        target=completion_checks(entry,outer,attempt,reference_only=True)
        checks={k:v for k,v in target['checks'].items() if k!='natural_owned_exit'}
        checks.update(A_fabric_intervention=common['checks']['A_fabric_intervention'],
            B_original_scene=common['checks']['B_original_scene'],
            native_uninstrumented_clean=common['native_capture_audit']['clean'])
        runtime=entry.get('runtime') or {};snapshots=(entry.get('fabric_intervention') or {}).get('snapshots') or {}
        checks['execution_endpoint_state']=bool(runtime.get('execution_endpoint_checked') is True
            and exact(runtime.get('execution_endpoint_state_evidence'),snapshots.get('execution_endpoint')))
        initialization=target_initialization_record_checks(entry,attempt)
        checks['fresh_initialization_native_prefix']=(initialization['complete']
            and runtime.get('initialization_boundary_reached') is True and runtime.get('native_parameters_complete') is True
            and runtime.get('source_tensor_start_returned') is True and runtime.get('simulation_view_creations')==1)
        checks['current_initialization_reference_matched']=entry.get('initialization_reference_matched') is True
        raw=target['protocol_records']
        raw['initialization_prefix']=initialization
    checks['execution_identity']=(entry.get('candidate')==CANDIDATE and entry.get('case_id')==case
        and entry.get('run_role')==outer.get('run_role')==case
        and entry.get('original_r1_qualification') is False and entry.get('original_d1_qualification') is False)
    if SEQ_MODE:
        serial=sequential_record_checks(entry,attempt)
        raw['sequential_legacy']=serial
        checks['sequential_legacy_contract']=serial['complete']
        try:
            sequential.validate_initialization_compatibility(frozen)
            historical_valid=True
        except (OSError,KeyError,TypeError,ValueError):historical_valid=False
        checks['historical_initialization_reference']=(historical_valid
            and exact(entry.get('historical_init_reference'),frozen.get('historical_init_reference'))
            and entry.get('historical_initialization_is_current_app') is False
            and entry.get('current_fresh_initialization_required') is True)
        failure=(entry.get('runtime') or {}).get('first_failure') or {}
        raw['sequential_failure_prefix']=(sequential_record_checks(entry,attempt,require_complete=False)
            if failure.get('category')=='REFERENCE_RESPONSE_NOT_OBSERVED' else dict(complete=False,reason='NOT_A_RESPONSE_FAILURE'))
    experiment_pass=all(checks.values())
    try:role_events=_jsonl(Path(attempt)/'process_roles.jsonl')
    except (OSError,ValueError):role_events=[]
    facts=role_closeout.summarize_closeout(entry,outer,outer.get('owned_process_exit_records') or [],role_events,
        policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],experiment_pass=experiment_pass)
    return dict(checks=checks,protocol_records=raw,native_capture_audit=common['native_capture_audit'],role_aware_closeout=facts,
        old_all_process_natural_exit=outer.get('process_exit_pass') is True)


def execution_outcome(entry,outer):
    case=entry.get('case_id') or outer.get('case_id');advance=outer.get('advance_allowed') is True
    runtime=entry.get('runtime') or {};failure=runtime.get('first_failure') or {}
    actual=runtime.get('last_observed') or {};clock=actual.get('clock') or {};config=entry.get('reference_configuration') or {}
    established=(case==execution.TARGET and config.get('admission_problems')==[] and config.get('fabric_enabled') is False
        and runtime.get('initialization_boundary_reached') is True and runtime.get('target_attempts',0)>0
        and clock.get('phase') in ('OUTSIDE_STEP','BETWEEN_PRE_AND_POST') and clock.get('play_generation')==1
        and exact(clock,actual.get('after_clock')) and actual.get('source')=='native_rigid_body_view')
    if SEQ_MODE:
        established=established and (outer.get('sequential_failure_prefix') or {}).get('complete') is True
    physical_failure=established and failure.get('category')=='REFERENCE_RESPONSE_NOT_OBSERVED'
    stop=bool((advance and case==execution.TARGET) or physical_failure or outer.get('all_owned_processes_exited') is not True)
    reason=('qualified_initialization_allows_fresh_target' if advance and case==execution.INIT else
        'bounded_target_protocol_complete' if advance else 'credible_target_response_failure' if physical_failure else
        'owned_remainder_unresolved' if outer.get('all_owned_processes_exited') is not True else 'evidence_based_engineering_recovery_only')
    return dict(attempt_state='ATTEMPT_COMPLETE' if advance else 'ATTEMPT_STOP',
        milestone_state='MILESTONE_STOP' if stop else 'RECOVERY_PENDING',milestone_reason=reason,milestone_stop_required=stop,
        original_r1_qualified=False,d1_qualified=False,original_r1_qualification=False,original_d1_qualification=False,
        init_qualification=bool(advance and case==execution.INIT),target_pose_protocol_qualification=bool(advance and case==execution.TARGET),
        physical_target_failure=physical_failure)


def completion_checks(entry, outer, attempt, *, reference_only=False):
    if TRANSFER_MODE:
        return transfer_helpers(entry.get('candidate',outer.get('candidate'))).completion_checks(entry,outer,attempt,shared=sys.modules[__name__])
    if EXEC_MODE and not reference_only:
        return execution_completion_checks(entry,outer,attempt)
    if FABRIC_MODE:
        return fabric_completion_checks(entry, outer, attempt)
    runtime, sealed = entry.get('runtime') or {}, entry.get('sealed_probe') or {}
    p = runtime.get('physics') or {}
    integer_fields = ('started', 'completed', 'pending', 'initialization_completed',
                      'measurement_completed', 'drain_completed', 'total_completed')
    counts = (all(type(p.get(k)) is int and p[k] >= 0 for k in integer_fields)
        and p.get('initialization_completed', 99) <= 4 and p.get('measurement_completed') == 5
        and p.get('drain_completed', 99) <= 4 and p.get('total_completed', 99) <= 13
        and p.get('pending') == 0 and p.get('started') == p.get('completed') == p.get('total_completed')
        and p.get('total_completed') == sum(p.get(k, 99) for k in integer_fields[3:6]))
    raw = protocol_record_checks(entry, attempt)
    expected_counts = dict(protocol_callbacks=6, target_attempts=3, target_returns=3,
                           responses=3, holds=2, measured_intervals=5, simulation_view_creations=1)
    protocol = (runtime.get('status') == sealed.get('status') == PASS
        and runtime.get('first_failure') is None and sealed.get('first_failure') is None
        and all(type(runtime.get(k)) is int and runtime[k] == v for k,v in expected_counts.items())
        and exact(runtime.get('source_calls'), dict(create=1, tensor_start=1, target=3))
        and runtime.get('target_gate_closed') is True and runtime.get('phase_contract_observed') is True
        and raw['complete'])
    config = entry.get('reference_configuration') or {}
    view = entry.get('native_view') or {}
    outer_budget = all(type(entry.get(field)) is int and 0 <= entry[field] <= limit
        for field, limit in (('stage_outer_updates', LIMITS['stage_updates']),
                             ('playing_outer_updates', LIMITS['playing_updates'])))
    outer_budget = outer_budget and all(type(entry.get(field)) in (int, float)
        and math.isfinite(entry[field]) and 0 <= entry[field] <= limit
        for field, limit in (('stage_elapsed_s', LIMITS['stage_s']),
                             ('playing_elapsed_s', LIMITS['playing_s'])))
    return dict(protocol_records=raw, checks=dict(
        source_configuration=(config.get('admission_problems') == [] and bool(config)
            and view.get('backend_ordinal') == -1 and view.get('count') == 1 and view.get('valid') is True
            and view.get('frontend') == ('FrontendNumpy' if entry.get('case_id') == 'R1' or EXEC_MODE else 'FrontendTorch')),
        sealed_pose_protocol=protocol,
        stop_and_budget=(counts and outer_budget and entry.get('simulation_stop_requested') is True
            and entry.get('simulation_stopped_event_observed') is True
            and runtime.get('stopped_event_observed') is True),
        no_physical_or_recording_errors=(isinstance(entry.get('native_errors'), list)
            and not any(v.get('physics_relevant') is not False for v in entry['native_errors'])
            and entry.get('secondary_failures') == [] and runtime.get('secondary_errors') == []
            and outer.get('native_fault_evidence') == []),
        unchanged_scope=(entry.get('lab_reset_calls') == 0
            and entry.get('explicit_simulate_fetch_render_calls') == 0
            and entry.get('business_transitions') == 0 and entry.get('no_cr12') is True),
        natural_owned_exit=outer.get('process_exit_pass') is True,
        frozen_inputs=(outer.get('frozen_inputs_unchanged') is True and outer.get('source_config_unchanged') is True),
        startup=outer.get('startup_diagnostics_result', {}).get('status') == 'PASS'))


def _planar_constructor_no_trace_review(entry, process, frozen, attempt):
    """Qualify missing capture only from pre-constructor and owned-exit facts."""
    attempt = Path(attempt)
    path = attempt/'startup_diagnostics.jsonl'
    errors = []
    try:
        rows = _jsonl(path)
        stages = [r.get('stage') for r in rows if r.get('event') == 'milestone']
        startup = bool(rows and [r.get('sequence') for r in rows] == list(range(len(rows)))
            and all(r.get('pid') == process.get('target_pid') for r in rows)
            and stages.count('constructor_begin') == 1 and stages[-1] == 'constructor_begin'
            and not any(s in stages for s in ('constructor_return', 'app_ready')))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        startup = False
        errors.append(repr(exc))
    target = [r for r in process.get('owned_process_exit_records', [])
        if r.get('pid') == process.get('target_pid')]
    checks = dict(
        matching_candidate=frozen.get('candidate') in ('cr12_task_station_planar_motion_v1',
            'cr12_task_station_planar_acceleration_diagnostic_v1', 'cr12_task_station_parking_observation_v1', 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', 'cr12_task_station_arm_positioning_v1', 'cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
            and all(v.get('candidate') == frozen.get('candidate') for v in (entry, process)),
        constructor_raw_prefix=startup,
        target_identity=len(target) == 1 and type(target[0].get('creation_filetime')) is int
            and target[0]['creation_filetime'] > 0,
        constructor_not_returned=(process.get('stage_names') or []).count('app_constructor_begin') == 1
            and 'app_ready' not in (process.get('stage_names') or []) and process.get('app_ready_event') is None,
        no_physical_evidence=not entry.get('runtime') and not entry.get('sealed_probe')
            and entry.get('target_attempts') == 0 and entry.get('playing_outer_updates') == 0
            and entry.get('probe_evidence_complete') is False and process.get('total_physics') in (None, 0)
            and not (attempt/'probe_result.json').exists() and not (attempt/'probe_trace.jsonl').exists(),
        owned_exit_known=process.get('all_owned_processes_exited') is True
            and process.get('remaining_owned_pids') == [] and process.get('owned_process_identities_complete') is True
            and all(type(r.get('actual_exit_code')) is int and r['actual_exit_code'] != 259
                for r in process.get('owned_process_exit_records', [])),
        no_forced_close=process.get('forced_termination_any') is False
            and process.get('force_requested_any') is False and process.get('force_record_complete') is True)
    reason = frozen.get('recovery_reason') or {}
    consumed = (reason.get('constructor_fresh_recovery_ordinal') == 1
        or reason.get('kind') == 'same_configuration_constructor_recovery')
    return dict(schema='cr12_planar_constructor_no_trace_review_v1', checks=checks,
        evidence_qualified=all(checks.values()), constructor_fresh_recovery_consumed=consumed,
        constructor_recovery_eligible=all(checks.values()) and not consumed,
        startup_sha256=owned.sha(path) if path.is_file() else None, errors=errors,
        trace_status='MISSING', trace_sha256=None, physical_evidence_status='NOT_ESTABLISHED')


def reconcile_attempt(index):
    """Read-only independent qualification; never rewrite raw or supervisor exits."""
    attempt = attempt_path(index)
    entry = owned.read_json(attempt/'result.json')
    outer = owned.read_json(attempt/'supervisor_result.json')
    frozen = owned.read_json(attempt/'preflight.json')
    if entry.get('case_id') != frozen.get('case_id') or outer.get('case_id') != frozen.get('case_id'):
        raise ValueError('Case identity differs between persisted artifacts')
    records = outer.get('owned_process_exit_records', [])
    force = summarize_force(attempt/'force_events.jsonl', {(v['pid'], v['creation_filetime']) for v in records})
    process = dict(outer, **force)
    process.update(final_exit_facts(records, identities_complete=bool(records)
        and outer.get('owned_process_identities_complete') is True and not outer.get('unidentified_job_close')))
    codes = {v['pid']: v['actual_exit_code'] for v in records}
    process['conda_exit_code'] = codes.get(outer.get('conda_pid'))
    process['target_exit_code'] = codes.get(outer.get('target_pid'))
    process['process_exit_pass'] = bool(owned.natural_exit_pass(process)
        and force['forced_termination_any'] is False and force['force_record_complete'] is True
        and not force['force_requested_any'])
    if EXEC_MODE:
        process['entry_result_sha256']=owned.sha(attempt/'result.json')
        process['all_owned_processes_exited']=bool(process['all_owned_processes_exited']
            and outer.get('all_owned_processes_exited') is True and outer.get('remaining_owned_pids')==[])
    result = completion_checks(entry, process, attempt)
    if RECOVERY_MODE and not FABRIC_MODE and not EXEC_MODE:
        result['checks']['formal_role'] = frozen.get('run_role') in ('R1', 'D1')
        result['checks']['role_identity'] = entry.get('run_role') == outer.get('run_role') == frozen.get('run_role')
        result['checks']['supervisor_clean'] = outer.get('supervisor_errors') == []
    if NATIVE_MODE:
        result['checks']['native_capture_clean'] = native_formal_capture_clean(frozen, outer)
    trace = attempt/'probe_trace.jsonl'
    planar_missing_trace = (TRANSFER_MODE and CANDIDATE in ('cr12_task_station_planar_motion_v1',
        'cr12_task_station_planar_acceleration_diagnostic_v1', 'cr12_task_station_parking_observation_v1', 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', 'cr12_task_station_arm_positioning_v1', 'cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
        and frozen.get('candidate') == CANDIDATE and not trace.exists())
    result.update(case_id=frozen['case_id'], qualified=all(result['checks'].values()),
        result_sha256=owned.sha(attempt/'result.json'), supervisor_sha256=owned.sha(attempt/'supervisor_result.json'),
        trace_sha256=None if planar_missing_trace else owned.sha(trace),
        app_close_returned=entry.get('app_close_returned', 'NOT_OBSERVED'),
        post_close_clock_evidence=entry.get('post_close_clock_evidence', 'UNKNOWN'))
    if EXEC_MODE:
        result.update(result['role_aware_closeout']);result['qualified']=False
        process.update(result['role_aware_closeout'])
        if TRANSFER_MODE:
            result['transfer_validation']=result['protocol_records']
            process['transfer_validation']=result['protocol_records']
        if SEQ_MODE:
            result['sequential_legacy_audit']=result['protocol_records']['sequential_legacy']
            result['sequential_failure_prefix']=result['protocol_records']['sequential_failure_prefix']
            process['sequential_failure_prefix']=result['sequential_failure_prefix']
        if result['advance_allowed'] and frozen['case_id']==execution.INIT:
            result['init_reference']=dict(result_sha256=result['result_sha256'],
                supervisor_result_sha256=result['supervisor_sha256'],probe_trace_sha256=result['trace_sha256'])
    if FABRIC_MODE:
        result['diagnostic_initialization_pass'] = result['qualified']
        result['qualified'] = False
        if result['diagnostic_initialization_pass']:
            result['capture_reference'] = {key: result[key] for key in ('result_sha256','supervisor_sha256','trace_sha256')}
        process['diagnostic_initialization_pass'] = result['diagnostic_initialization_pass']
        process['completion_checks'] = result['checks']
    if result['qualified']:
        result['r1_reference'] = dict(native_parameters=entry['native_view']['native_parameters'],
            semantic_configuration=entry['reference_configuration'], legacy_phase=result['protocol_records']['legacy_phase'])
    if RECOVERY_MODE:
        result.update(run_role=frozen['run_role'], **recovery_outcome(entry, process,
            run_role=frozen['run_role'], qualified=result['qualified']))
    if planar_missing_trace:
        reviewed = _planar_constructor_no_trace_review(entry, process, frozen, attempt)
        result.update(trace_status='MISSING', constructor_no_trace_review=reviewed,
            constructor_recovery_eligible=reviewed['constructor_recovery_eligible'])
        if not reviewed['evidence_qualified']:
            result.update(milestone_state='MILESTONE_STOP', milestone_stop_required=True,
                milestone_reason='missing_trace_constructor_evidence_not_established',
                engineering_recovery_eligible=False)
        elif reviewed['constructor_fresh_recovery_consumed']:
            result['milestone_reason'] = 'constructor_fresh_recovery_consumed_reviewed_fix_required'
    return result


def _review_evidence(reason):
    if type(reason.get('evidence')) is not list or not reason['evidence']:
        raise ValueError('Engineering recovery needs direct source/CPU review evidence')
    for item in reason['evidence']:
        path = (ROOT/item['path']).resolve(strict=True)
        if (not path.is_relative_to(ROOT) or not item.get('review') or owned.sha(path) != item['sha256']):
            raise ValueError('Recovery review evidence is missing or changed')


def admit_case(index, frozen):
    state = read_ledger()
    if index != len(state)+1 or any(v['events'][-1] != 'completed' for v in state.values()):
        raise ValueError('App index is not fresh or a prior reservation/created process is unresolved')
    if TRANSFER_MODE:
        return transfer_helpers(frozen.get('candidate')).admit_case(index,frozen,state,shared=sys.modules[__name__])
    if SEQ_MODE:
        return admit_sequential_case(index,frozen,state)
    if EXEC_MODE:
        return admit_execution_case(index,frozen,state)
    if FABRIC_MODE:
        return admit_fabric_case(index, frozen, state)
    if RECOVERY_MODE:
        return admit_recovery_case(index, frozen, state)
    case, reason = frozen['case_id'], frozen.get('recovery_reason') or {}
    kind = reason.get('kind')
    prior_cases = [v['case_id'] for v in state.values()]
    if not state:
        if case != 'R1' or kind != 'initial_case' or reason.get('previous_attempt') != 0:
            raise ValueError('The first App must be the original R1 case')
        return
    previous_index = max(state)
    previous = owned.read_json(attempt_path(previous_index)/'preflight.json')
    outer = owned.read_json(attempt_path(previous_index)/'supervisor_result.json')
    if outer.get('all_owned_processes_exited') is not True:
        raise ValueError('The preceding owned process tree is not known closed')
    if kind == 'initial_case':
        if case != 'D1' or 'D1' in prior_cases or reason.get('previous_attempt') != previous_index:
            raise ValueError('Only one new D1 case may follow qualified R1')
    elif kind in RECOVERY_KINDS:
        if any(v.get('recovery_kind') in RECOVERY_KINDS for v in state.values()):
            raise ValueError('The two cases share only one recovery opportunity')
        if case != previous['case_id'] or reason.get('previous_attempt') != previous_index:
            raise ValueError('Recovery must preserve the immediately preceding case')
        if kind == 'constructor_same_configuration':
            if (outer.get('app_ready_event') is not None
                    or outer.get('stage_names', []).count('app_constructor_begin') != 1
                    or outer.get('target_attempts') not in (None, 0)
                    or outer.get('total_physics') not in (None, 0)):
                raise ValueError('Constructor recovery requires no completed constructor or physics evidence')
            for key in ('direct_input_sha256', 'installed_source_sha256', 'asset_sha256',
                        'profile', 'limits', 'comparison', 'startup_recovery'):
                if not exact(previous.get(key), frozen.get(key)):
                    raise ValueError('Same-configuration recovery changed '+key)
        else:
            _review_evidence(reason)
            if outer.get('candidate_stop_required') is not False:
                raise ValueError('Physical, phase, parser/cooking or unknown failure cannot be retried')
            for key in ('installed_source_sha256', 'asset_sha256', 'profile', 'limits', 'comparison', 'startup_recovery'):
                if not exact(previous.get(key), frozen.get(key)):
                    raise ValueError('Engineering repair changes a frozen experiment condition: '+key)
    else:
        raise ValueError('No authorized fresh-case or shared-recovery reason')
    if case == 'D1':
        r1 = frozen.get('r1_attempt')
        if type(r1) is not int or r1 not in state or state[r1]['case_id'] != 'R1':
            raise ValueError('D1 requires an explicit completed R1 attempt')
        reference = reconcile_attempt(r1)
        if not reference['qualified'] or not exact(frozen.get('r1_reference'), reference['r1_reference']):
            raise ValueError('Saved R1 does not qualify D1 or the comparison reference differs')
        r1_frozen = owned.read_json(attempt_path(r1)/'preflight.json')
        for key in ('direct_input_sha256', 'installed_source_sha256', 'asset_sha256',
                    'profile', 'limits', 'comparison', 'startup_recovery'):
            if not exact(r1_frozen.get(key), frozen.get(key)):
                raise ValueError('R1/D1 has an undeclared common input difference: '+key)


_COMMON_CONDITIONS = ('installed_source_sha256', 'asset_sha256', 'profile', 'limits',
    'comparison', 'startup_recovery', 'execution_conditions')


def same_execution(left, right):
    if TRANSFER_MODE:
        return transfer_helpers(left.get('candidate')).same_execution(left,right)
    keys = _COMMON_CONDITIONS + ('direct_input_sha256', 'run_role', 'diagnostic_contract', 'diagnostic_environment')
    if capture_supported():
        # Plan prose/hash alone is not a new experiment or a new retry condition.
        lp, rp = left.get('capture_plan') or {}, right.get('capture_plan') or {}
        if not all(exact(lp.get(k), rp.get(k)) for k in
                ('tool', 'driver_path', 'driver_sha256', 'driver_version', 'automatic_replay', 'cuda_launch_blocking', 'supplement')):
            return False
    if FABRIC_MODE and not exact(left.get('fabric_contract'), right.get('fabric_contract')):
        return False
    if FABRIC_MODE and not exact(left.get('historical_fabric_on'),right.get('historical_fabric_on')):
        return False
    if FABRIC_MODE and not exact(left.get('closeout_recovery'),right.get('closeout_recovery')):
        return False
    if EXEC_MODE and any(not exact(left.get(k),right.get(k)) for k in
            ('case_id','closeout_policy','helper_images','historical_fabric_on','fabric_contract')):
        return False
    if SEQ_MODE and any(not exact(left.get(k),right.get(k)) for k in
            ('sequential_contract','historical_init_reference')):
        return False
    return all(exact(left.get(key), right.get(key)) for key in keys)


def _match_reference_inputs(reference, frozen):
    for key in _COMMON_CONDITIONS:
        if not exact(reference.get(key), frozen.get(key)):
            raise ValueError('Fresh matched R1 required after common condition change: '+key)
    old, new = reference['direct_input_sha256'], frozen['direct_input_sha256']
    if exact(old, new):
        return
    compatibility = frozen.get('reference_input_compatibility') or {}
    changed = sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    if (compatibility.get('classification') != 'reporting_only'
            or compatibility.get('changed_paths') != changed
            or compatibility.get('reference_sha256') != {k: old.get(k) for k in changed}
            or compatibility.get('current_sha256') != {k: new.get(k) for k in changed}
            or not compatibility.get('review')):
        raise ValueError('R1/D1 common source changed without a narrow reporting-only review')
    _review_evidence(compatibility)


def validate_installed_audit_expansion(previous, frozen):
    """Readonly audit inputs may grow; every previously frozen installed byte stays."""
    old, new = previous.get('installed_source_sha256'), frozen.get('installed_source_sha256')
    if exact(old, new):
        return
    if (type(old) is not dict or type(new) is not dict or not old
            or not old.keys() <= new.keys() or any(new[k] != v for k, v in old.items())):
        raise ValueError('Recovery cannot remove or modify an installed source input')
    additions = {k: new[k] for k in new.keys() - old.keys()}
    audit = frozen.get('source_audit') or {}
    if not additions or not exact(audit.get('installed_additions'), additions) or not audit.get('review'):
        raise ValueError('Added installed dependencies need an exact readonly source audit')
    _review_evidence(audit)
    for name, digest in additions.items():
        path = Path(name)
        if not path.is_absolute() or owned.sha(path.resolve(strict=True)) != digest:
            raise ValueError('Added installed source bytes differ from the direct audit: '+name)


def admit_sequential_case(index,frozen,state):
    validate_sequential_contract(frozen,index)
    if index>4 or cumulative_tree_seconds(state)>=3600:
        raise ValueError('Sequential milestone App/tree budget exhausted')
    reason=frozen['recovery_reason']
    if not state:
        if reason['kind']!='initial_case':raise ValueError('First sequential target must declare initial_case')
        return
    last=max(state);previous=owned.read_json(attempt_path(last)/'preflight.json')
    outer=owned.read_json(attempt_path(last)/'supervisor_result.json')
    if outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids')!=[]:
        raise ValueError('Previous sequential owned tree is not known closed')
    no_data_constructor=(outer.get('app_ready_event') is None and outer.get('total_physics') in (None,0)
        and outer.get('target_attempts') in (None,0))
    artifacts_present=all((attempt_path(last)/name).exists() for name in ('result.json','probe_trace.jsonl'))
    if not artifacts_present and not no_data_constructor:
        raise ValueError('Prior physical evidence cannot be reconciled')
    reconciled=reconcile_attempt(last) if artifacts_present else {}
    if outer.get('milestone_stop_required') is True or reconciled.get('milestone_stop_required') is True:
        raise ValueError('A valid bounded outcome ended this sequential milestone')
    for key in _COMMON_CONDITIONS+('closeout_policy','helper_images','historical_fabric_on',
                                  'fabric_contract','sequential_contract','historical_init_reference'):
        if not exact(previous.get(key),frozen.get(key)):
            raise ValueError('Sequential physical/observation contract changed: '+key)
    identical=same_execution(previous,frozen)
    if reason['kind']=='same_condition_retry':
        if (not identical or not no_data_constructor
                or any(row.get('recovery_kind')=='same_condition_retry' for row in state.values())):
            raise ValueError('Only one unchanged no-data constructor retry is allowed')
    elif identical or reason['kind'] not in ('engineering_repair','reviewed_engineering_fix'):
        raise ValueError('A fresh sequential App requires a concrete reviewed engineering change')


def admit_execution_case(index,frozen,state):
    validate_execution_contract(frozen,index)
    if index>4 or cumulative_tree_seconds(state)>=3600:raise ValueError('Execution milestone App/tree budget exhausted')
    case=frozen['case_id'];reason=frozen['recovery_reason']
    if not state:
        if case!=execution.INIT or reason['kind']!='initial_case':raise ValueError('Fresh uninstrumented initialization must be first')
        return
    last=max(state);previous=owned.read_json(attempt_path(last)/'preflight.json')
    outer=owned.read_json(attempt_path(last)/'supervisor_result.json')
    audited_recovery=validate_execution_closeout_recovery(frozen,last,outer) if frozen.get('closeout_recovery_audit') else False
    if not audited_recovery and (outer.get('all_owned_processes_exited') is not True or outer.get('remaining_owned_pids')!=[]):
        raise ValueError('Previous execution owned tree is not closed')
    if outer.get('milestone_stop_required') is True and not audited_recovery:raise ValueError('The bounded execution outcome ended this milestone')
    validate_installed_audit_expansion(previous,frozen)
    for key in ('asset_sha256','profile','comparison','historical_fabric_on'):
        if not exact(previous.get(key),frozen.get(key)):raise ValueError('Physical execution contract changed: '+key)
    identical=same_execution(dict(previous,installed_source_sha256=frozen['installed_source_sha256']),frozen)
    if reason['kind']=='same_condition_retry':
        if (not identical or outer.get('app_ready_event') is not None or outer.get('total_physics') not in (None,0)
                or any(r.get('recovery_kind')=='same_condition_retry' for r in state.values())):
            raise ValueError('Only one unchanged constructor failure without data may retry')
    elif identical:raise ValueError('A repeated execution requires a specific engineering change')
    elif case==execution.INIT and reason['kind'] not in ('engineering_repair','reviewed_engineering_fix'):
        raise ValueError('Further initialization needs an evidence-backed engineering repair')
    if case==execution.TARGET:
        if reason['kind'] not in ('conditional_target','engineering_repair','reviewed_engineering_fix'):
            raise ValueError('Target case is conditional on this milestone initialization')
        index_init=frozen.get('init_attempt')
        if type(index_init) is not int or index_init not in state or state[index_init]['case_id']!=execution.INIT:
            raise ValueError('Target requires a fresh same-milestone initialization')
        reference=reconcile_attempt(index_init)
        if reference.get('advance_allowed') is not True or not exact(frozen.get('init_reference'),reference.get('init_reference')):
            raise ValueError('Current initialization has not qualified under the new closeout contract')
        initial=owned.read_json(attempt_path(index_init)/'preflight.json')
        for key in ('installed_source_sha256','asset_sha256','profile','comparison','startup_recovery',
                    'execution_conditions','closeout_policy','helper_images','historical_fabric_on'):
            if not exact(initial.get(key),frozen.get(key)):raise ValueError('Fresh matched initialization required: '+key)
        old,new=initial['direct_input_sha256'],frozen['direct_input_sha256']
        if not exact(old,new):
            compatibility=frozen.get('execution_input_compatibility') or {}
            changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
            if (compatibility.get('classification') not in ('reporting_only','post_close_helpers_only')
                    or compatibility.get('changed_paths')!=changed
                    or compatibility.get('reference_sha256')!={k:old.get(k) for k in changed}
                    or compatibility.get('current_sha256')!={k:new.get(k) for k in changed}):
                raise ValueError('Changed execution sources require matched initialization or a narrow post-execution review')
            _review_evidence(compatibility)


def validate_execution_closeout_recovery(frozen,index,outer):
    """Separate closure proof admits a fresh engineering INIT, never prior PASS."""
    reference=frozen.get('closeout_recovery_audit') or {};reason=frozen.get('recovery_reason') or {}
    if (frozen.get('case_id')!=execution.INIT or reason.get('kind')!='reviewed_engineering_fix'
            or reason.get('previous_attempt')!=index or set(reference)!={'path','sha256'}):
        raise ValueError('Supplemental closure belongs only to a reviewed fresh initialization repair')
    audit_path=(ROOT/reference['path']).resolve(strict=True)
    if not audit_path.is_relative_to((OUTPUT/'repro').resolve()) or owned.sha(audit_path)!=reference['sha256']:
        raise ValueError('Supplemental closure audit path/hash differs')
    audit=owned.read_json(audit_path);attempt=attempt_path(index)
    expected_bindings={name:owned.sha(attempt/name) for name in
        ('preflight.json','result.json','supervisor_result.json','force_events.jsonl','process_roles.jsonl')}
    guard="RuntimeError('Active Job PID reused after held identity exited; conservative emergency closeout required')"
    entry=owned.read_json(attempt/'result.json');runtime=entry.get('runtime') or {}
    previous=owned.read_json(attempt/'preflight.json');unidentified=outer.get('unidentified_job_close') or {}
    if (audit.get('schema')!='cr12_execution_supplemental_closeout_v1' or audit.get('candidate')!=CANDIDATE
            or audit.get('attempt_index')!=index or audit.get('outcome')!='PRIOR_ATTEMPT_CLOSED_FOR_ENGINEERING_RECOVERY_ONLY'
            or audit.get('original_qualification_unchanged') is not True or audit.get('init_qualification') is not False
            or audit.get('read_only_audit') is not True or audit.get('no_process_created') is not True
            or audit.get('all_queried_identities_absent') is not True or audit.get('bindings')!=expected_bindings
            or type(audit.get('observed_at_unix_seconds')) not in (int,float)
            or not math.isfinite(audit['observed_at_unix_seconds'])
            or audit['observed_at_unix_seconds']<unidentified.get('request_wall_time_s',math.inf)
            or outer.get('supervisor_errors')!=[guard,'cleanup: '+guard,'job_close: '+guard]
            or outer.get('milestone_reason')!='owned_remainder_unresolved'
            or outer.get('init_qualification') is not False or outer.get('advance_allowed') is not False
            or outer.get('case_id')!=execution.INIT or outer.get('native_fault_evidence')!=[]
            or entry.get('native_errors')!=[] or runtime.get('first_failure') is not None
            or runtime.get('initialization_boundary_reached') is not True or runtime.get('target_attempts')!=0
            or unidentified.get('api')!='CloseHandle(KILL_ON_JOB_CLOSE)' or unidentified.get('returned') is not True
            or unidentified.get('targets')!='UNKNOWN' or unidentified.get('record_complete') is not False):
        raise ValueError('Supplemental closure cannot override a different stop or qualify prior evidence')
    failures=entry.get('secondary_failures') or []
    if any(row.get('phase')!='stop' or '[WinError 5]' not in row.get('message','')
            or 'result.json.tmp' not in row.get('message','') for row in failures):
        raise ValueError('An unrelated entry error requires its own reviewed recovery')
    records=outer.get('owned_process_exit_records') or [];observed=audit.get('identities') or []
    expected={(r['pid'],r['creation_filetime']) for r in records}
    if (not records or len(expected)!=len(records) or len(observed)!=len(records)
            or {(r.get('pid'),r.get('creation_filetime')) for r in observed}!=expected
            or any(r.get('actual_exit_code')!=0 or r.get('ownership')!='verified_same_attempt_job' for r in records)
            or any(set(r)!={'pid','creation_filetime','original_actual_exit_code','status','open_process_winerror'}
                or r.get('original_actual_exit_code')!=0 or r.get('status')!='ABSENT'
                or r.get('open_process_winerror')!=87 for r in observed)):
        raise ValueError('Complete original held-zero and subsequent absent identity proof is required')
    source='scripts/environments/_cr12_owned_process.py'
    job=dict(returned=True,targets='UNKNOWN',kill_on_job_close=True,breakaway_allowed=False,
        source_path=source,source_sha256=previous['direct_input_sha256'][source])
    repairs=audit.get('repair_source_sha256') or {}
    if (audit.get('job_close')!=job or owned.sha(ROOT/source)!=job['source_sha256']
            or SELF not in repairs or len(repairs)<2
            or any(frozen['direct_input_sha256'].get(path)!=digest or owned.sha(ROOT/path)!=digest
                for path,digest in repairs.items())
            or repairs[SELF]==previous['direct_input_sha256'][SELF]):
        raise ValueError('Recovery audit must bind the unchanged owned Job and actual reviewed supervisor repair')
    return True


def admit_fabric_case(index, frozen, state):
    validate_recovery_contract(frozen, index)
    role, reason = frozen['run_role'], frozen['recovery_reason']
    if index > 4 or cumulative_tree_seconds(state) >= 3600:
        raise ValueError('Fabric four-App or cumulative owned-tree budget exhausted')
    if role == fabric.ON_MATCH and any(v['run_role'] == role for v in state.values()):
        raise ValueError('Only one distinct matched Fabric-on App is authorized')
    if not state:
        if role != fabric.OFF_CAPTURE or reason['kind'] not in ('initial_case','diagnostic'):
            raise ValueError('First Fabric App must capture the Fabric-off intervention')
        if frozen.get('closeout_recovery') is not None:
            raise ValueError('Closeout recovery requires an observed prior closeout failure')
        return
    previous_index = max(state)
    previous = owned.read_json(attempt_path(previous_index)/'preflight.json')
    outer = owned.read_json(attempt_path(previous_index)/'supervisor_result.json')
    if outer.get('all_owned_processes_exited') is not True:
        raise ValueError('Previous Fabric owned tree has not closed')
    if outer.get('milestone_stop_required') is True and not (role == fabric.ON_MATCH
            and outer.get('milestone_reason') == 'effective_fabric_intervention_native_failure'):
        raise ValueError('The completed Fabric branch has no authorized automatic continuation')
    validate_installed_audit_expansion(previous, frozen)
    for key in ('asset_sha256','profile','limits','comparison','historical_fabric_on'):
        if not exact(previous.get(key), frozen.get(key)):
            raise ValueError('Fabric recovery changed physical or protocol conditions: '+key)
    if not exact(previous.get('closeout_recovery'), frozen.get('closeout_recovery')):
        if (previous.get('closeout_recovery') is not None or frozen.get('closeout_recovery') is None
                or role != fabric.OFF_CAPTURE or previous.get('run_role') != fabric.OFF_CAPTURE
                or reason['kind'] != 'reviewed_engineering_fix'):
            raise ValueError('Closeout transition requires a reviewed fresh OFF_CAPTURE engineering fix')
        prior = reconcile_attempt(previous_index)
        if (not all(value for key,value in prior['checks'].items() if key != 'G_zero_target_counts_stop_and_exit')
                or prior['checks'].get('G_zero_target_counts_stop_and_exit') is not False
                or outer.get('forced_termination_any') is not True
                or outer.get('target_exit_code') != 0 or outer.get('conda_exit_code') != 0):
            raise ValueError('Full extension closeout repair must bind an observed sidecar closeout failure after valid initialization')
    identical = same_execution(dict(previous, installed_source_sha256=frozen['installed_source_sha256']), frozen)
    if reason['kind'] == 'same_condition_retry':
        if (not identical or outer.get('app_ready_event') is not None
                or outer.get('total_physics') not in (None,0)
                or (outer.get('capture_summary') or {}).get('first_native_failure') is not None):
            raise ValueError('One unchanged retry requires constructor failure before useful native failure data')
        for i, row in state.items():
            old = owned.read_json(attempt_path(i)/'preflight.json')
            if row.get('recovery_kind') == 'same_condition_retry' and same_execution(old, frozen):
                raise ValueError('The one unchanged constructor retry is consumed')
    elif identical:
        raise ValueError('A repeated Fabric observation needs a new discriminating change')
    if role == fabric.ON_MATCH and reason['kind'] != 'matched_on_comparison':
        raise ValueError('ON_MATCH must declare its distinct matching question')
    if role == fabric.OFF_CONFIRM:
        if reason['kind'] != 'conditional_confirmation':
            raise ValueError('Uninstrumented confirmation is a conditional initialization branch')
        capture_index = frozen.get('capture_attempt')
        if (type(capture_index) is not int or capture_index not in state
                or state[capture_index]['run_role'] != fabric.OFF_CAPTURE):
            raise ValueError('Fresh confirmation requires a completed OFF_CAPTURE')
        reference = reconcile_attempt(capture_index)
        if (reference.get('diagnostic_initialization_pass') is not True
                or not exact(frozen.get('capture_reference'), reference.get('capture_reference'))):
            raise ValueError('Capture has not independently passed all A-G initialization gates')
        captured = owned.read_json(attempt_path(capture_index)/'preflight.json')
        for key in ('direct_input_sha256','installed_source_sha256','asset_sha256','profile',
                    'limits','comparison','startup_recovery','fabric_contract','historical_fabric_on','closeout_recovery'):
            if not exact(captured.get(key), frozen.get(key)):
                raise ValueError('Fresh capture required after common initialization input change: '+key)
        a, b = dict(captured['execution_conditions']), dict(frozen['execution_conditions'])
        for values in (a,b):
            values.pop('native_capture',None); values.pop('native_supplement',None)
        if not exact(a,b):
            raise ValueError('Confirmation may remove observation tools only')


def admit_recovery_case(index, frozen, state):
    validate_recovery_contract(frozen, index)
    if index > 6 or cumulative_tree_seconds(state) >= cumulative_tree_limit():
        raise ValueError('Six-App or cumulative owned-tree milestone budget exhausted')
    role, reason = frozen['run_role'], frozen['recovery_reason']
    if NATIVE_MODE and role == 'DIAG_NATIVE' and sum(v['run_role'] == 'DIAG_NATIVE' for v in state.values()) >= 3:
        raise ValueError('The three DIAG_NATIVE App slots have already been consumed')
    kind = reason['kind']
    if not state:
        if role == 'D1' or kind in ('same_condition_retry', 'conditional_d1', 'matched_reference'):
            raise ValueError('First recovery App must establish startup or formal R1')
        return
    previous_index = max(state)
    previous = owned.read_json(attempt_path(previous_index)/'preflight.json')
    outer = owned.read_json(attempt_path(previous_index)/'supervisor_result.json')
    if outer.get('all_owned_processes_exited') is not True:
        raise ValueError('The preceding owned tree must close before any fresh App')
    if outer.get('milestone_stop_required') is True:
        raise ValueError('A valid scientific failure, completed milestone or authorization boundary stops this branch')
    validate_installed_audit_expansion(previous, frozen)
    # Added readonly audit paths are metadata; asset/physics changes remain forbidden.
    for key in ('asset_sha256', 'profile', 'limits', 'comparison'):
        if not exact(previous.get(key), frozen.get(key)):
            raise ValueError('Recovery changes an unauthorized experiment condition: '+key)
    identical = same_execution(dict(previous, installed_source_sha256=frozen['installed_source_sha256']), frozen)
    if kind == 'same_condition_retry':
        if NATIVE_MODE and (outer.get('app_ready_event') is not None
                or outer.get('total_physics') not in (None, 0)
                or (outer.get('capture_summary') or {}).get('supported_native_entries', 0) != 0
                or (outer.get('capture_summary') or {}).get('first_native_failure') is not None):
            raise ValueError('Native milestone unchanged retry is only for constructor failure before useful capture')
        if not identical:
            raise ValueError('Unchanged retry must preserve its role and every execution input')
        for i, row in state.items():
            old = owned.read_json(attempt_path(i)/'preflight.json')
            same_old = dict(old, installed_source_sha256=frozen['installed_source_sha256'])
            if row.get('recovery_kind') == 'same_condition_retry' and same_execution(same_old, frozen):
                raise ValueError('One unchanged retry for these execution conditions is already consumed')
    elif identical:
        raise ValueError('Identical repeated observation requires the single explicit unchanged retry')
    if role == 'D1':
        r1 = frozen.get('r1_attempt')
        if type(r1) is not int or r1 not in state or state[r1].get('run_role') != 'R1':
            raise ValueError('Only a completed formal R1 can qualify fresh D1; DIAG is insufficient')
        reference = reconcile_attempt(r1)
        if not reference['qualified'] or not exact(frozen.get('r1_reference'), reference.get('r1_reference')):
            raise ValueError('Saved formal R1 does not qualify D1 or the reference differs')
        _match_reference_inputs(owned.read_json(attempt_path(r1)/'preflight.json'), frozen)


def check_frozen(index):
    attempt = attempt_path(index)
    frozen = owned.read_json(attempt/'preflight.json')
    _validate_common(frozen, index)
    source, _ = private.snapshot(owned.SOURCE_CONFIG)
    prepared, _ = private.snapshot(attempt/'private_config/user.config.json')
    if source != frozen['private_config']['source_before'] or prepared != frozen['private_config']['private_pre_app']:
        raise ValueError('Source or private config changed before App')
    admit_case(index, frozen)
    if frozen['recovery_reason']['kind'] == 'constructor_same_configuration':
        old = owned.read_json(attempt_path(index-1)/'preflight.json')
        if old['private_config']['private_pre_app']['sha256'] != prepared['sha256']:
            raise ValueError('Constructor recovery changed private config bytes')
    return frozen


def prepare_attempt(index, frozen):
    """Root supplies frozen inputs; this writes only a fresh task-private attempt."""
    attempt = attempt_path(index)
    if attempt.exists(): raise FileExistsError(attempt)
    frozen = json.loads(json.dumps(frozen, allow_nan=False))
    _validate_common(frozen, index)
    admit_case(index, frozen)
    metadata, _, _ = private.prepare(owned.SOURCE_CONFIG, attempt/'private_config/user.config.json')
    frozen['private_config'] = metadata
    owned.exclusive_json(attempt/'source_private_config_summary.json', metadata)
    owned.exclusive_json(attempt/'preflight.json', frozen)
    return check_frozen(index)


def process_image_and_parent(kernel, ntdll, handle):
    """Read only the already-owned handle; never enumerate or attach other processes.

    Microsoft documents QueryFullProcessImageNameW and ProcessBasicInformation's
    InheritedFromUniqueProcessId. Parent identity is informational, not ownership.
    """
    result = dict(image_path='UNKNOWN', parent_pid='UNKNOWN', query_errors=[])
    try:
        query = kernel.QueryFullProcessImageNameW
        query.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        query.restype = wintypes.BOOL
        capacity = wintypes.DWORD(32768); text_buffer = ctypes.create_unicode_buffer(capacity.value)
        if not query(handle, 0, text_buffer, ctypes.byref(capacity)):
            raise ctypes.WinError(ctypes.get_last_error())
        result['image_path'] = text_buffer.value
    except Exception as exc:
        result['query_errors'].append('image: '+repr(exc))
    try:
        class BasicInformation(ctypes.Structure):
            _fields_ = [('ExitStatus', ctypes.c_long), ('PebBaseAddress', ctypes.c_void_p),
                ('AffinityMask', ctypes.c_size_t), ('BasePriority', ctypes.c_long),
                ('UniqueProcessId', ctypes.c_size_t), ('InheritedFromUniqueProcessId', ctypes.c_size_t)]
        query = getattr(ntdll, 'NtQueryInformationProcess')
        query.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.ULONG,
                          ctypes.POINTER(wintypes.ULONG)]
        query.restype = ctypes.c_long
        info, returned = BasicInformation(), wintypes.ULONG()
        status = query(handle, 0, ctypes.byref(info), ctypes.sizeof(info), ctypes.byref(returned))
        if status < 0:
            raise OSError(f'ProcessBasicInformation NTSTATUS=0x{status & 0xffffffff:08x}')
        result['parent_pid'] = int(info.InheritedFromUniqueProcessId)
    except Exception as exc:
        result['query_errors'].append('parent: '+repr(exc))
    return result


class NativeProcessRegistry(ProcessRegistry):
    def add(self, pid, *, suspended_handle=None):
        value = super().add(pid, suspended_handle=suspended_handle)
        if 'native_identity' not in value:
            value['native_identity'] = process_image_and_parent(self.kernel, self.job.ntdll, value['handle'])
        return value

    def snapshot(self):
        return [dict(row, **self.records[row['pid']]['native_identity']) for row in super().snapshot()]


class RoleProcessRegistry(NativeProcessRegistry):
    """Opt-in role evidence over the same Job/held handles and force capability."""
    def __init__(self,job,*,attempt,frozen,started):
        super().__init__(job)
        self.started=started;self.role_path=Path(attempt)/'process_roles.jsonl'
        self.auxiliary_reclaim_requested=set()
        self.exited_listed_observed=set()
        self.durable_exit_identities=set()
        self.force_request_pids=set();self.held_snapshot_sequence=0
        self.core_observation_run_identity=dict(run_group=str(Path(attempt).resolve().parent),
            attempt_path=str(Path(attempt).resolve()),attempt_index=frozen['attempt_index'],candidate=frozen['candidate'])
        self.persist_all_observed_exits=frozen.get('candidate') in ('cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1')
        self.identity_path=Path(attempt)/'process_identity_observations.jsonl'
        self.identity_path.open('x',encoding='utf-8').close()
        self.kernel.GetProcessId.argtypes=[wintypes.HANDLE];self.kernel.GetProcessId.restype=wintypes.DWORD
        self.role_path.open('x',encoding='utf-8').close()
        self.roles=role_closeout.RoleTracker(policy=frozen['closeout_policy'],helper_images=frozen['helper_images'],
            record=self.record_role,require_core_observation=True)

    def record_role(self,row):
        with self.role_path.open('a',encoding='utf-8') as handle:
            handle.write(json.dumps(row,allow_nan=False)+'\n');handle.flush();os.fsync(handle.fileno())

    def add(self,pid,*,suspended_handle=None):
        value=super().add(pid,suspended_handle=suspended_handle)
        if 'execution_metadata' not in value:
            metadata=owned.owned_process_metadata(self.job,value['handle'],
                image_path=value['native_identity'].get('image_path'),parent_pid=value['native_identity'].get('parent_pid'),
                creation_filetime=value['creation_filetime'])
            if metadata.get('same_attempt_job') is True:value['execution_metadata']=metadata
        return value

    def snapshot(self):
        rows=[dict(row,**{k:v for k,v in self.records[row['pid']].get('execution_metadata',{}).items()
            if k not in ('creation_filetime','pid','ownership')}) for row in super().snapshot()]
        if getattr(self,'persist_all_observed_exits',False):
            for row in rows:
                identity=(row['pid'],row['creation_filetime'])
                if row.get('actual_exit_code') is not None and row['actual_exit_code']!=259 and identity not in self.durable_exit_identities:
                    self.verify_held_identity(self.records[row['pid']])
                    self.record_identity(dict(event='HELD_IDENTITY_EXIT_OBSERVED',pid=row['pid'],
                        creation_filetime=row['creation_filetime'],actual_exit_code=row['actual_exit_code'],
                        role=self.roles.identities.get(row['pid'],{}).get('role','UNKNOWN'),
                        ownership=row.get('ownership')))
                    self.durable_exit_identities.add(identity)
        self.held_snapshot_sequence+=1
        return rows

    def force(self,pids,path,started,reason,*,api='TerminateProcess'):
        try:return super().force(pids,path,started,reason,api=api)
        finally:
            # This small administrative journal records requests, including an
            # API error followed by a natural exit. A return code alone cannot
            # certify that no force request was made.
            if Path(path).is_file():
                self.force_request_pids.update(row['pid'] for row in _jsonl(path) if row.get('event')=='request')

    def observe_core_after_snapshot(self,*,budget,result):
        """The actual loop service: held snapshot -> clock -> durable CORE row.

        No entry result or simulation qualification is read here. In particular,
        the timestamp is not sampled before snapshot queries or journal writes.
        """
        records=self.snapshot()
        now=time.monotonic()-self.started
        snapshot=role_closeout.core_snapshot_records(records,self.roles.identities)
        identity=dict(sequence=self.held_snapshot_sequence,source='held_process_handles',
            returned_at=now,sha256=role_closeout.core_snapshot_sha256(snapshot))
        observation=self.roles.observe_core_exit(records,now=now,
            closing_at=None if budget.closing is None else budget.closing-self.started,
            run_identity=self.core_observation_run_identity,snapshot_identity=identity,
            forced_pids=self.force_request_pids)
        result['last_core_exit_observation']=dict(observation,snapshot_identity=identity)
        return dict(records=records,observed_at=now,observation=observation)

    def observe(self,pids):
        for pid in pids:
            if pid in self.records:
                value=self.records[pid]
                self.verify_held_identity(value)
                code=self.job.exit_code(value['handle'])
                if code!=259 and pid not in self.exited_listed_observed:
                    self.exited_listed_observed.add(pid)
                    self.record_identity(dict(event='EXITED_HELD_IDENTITY_STILL_LISTED',pid=pid,
                        creation_filetime=value['creation_filetime'],actual_exit_code=code))
        super().observe(pids)
        rows={r['pid']:r for r in self.snapshot()}
        now=time.monotonic()-self.started
        for pid in pids:
            if pid in rows and rows[pid].get('ownership')=='verified_same_attempt_job':self.roles.observe(rows[pid],now)

    def record_identity(self,row):
        with self.identity_path.open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(dict(row,elapsed_seconds=time.monotonic()-self.started),allow_nan=False)+'\n')
            stream.flush();os.fsync(stream.fileno())

    def verify_held_identity(self,value):
        actual_pid=int(self.kernel.GetProcessId(value['handle']))
        actual_birth=creation_time(self.kernel,value['handle'])
        if actual_pid!=value['pid'] or actual_birth!=value['creation_filetime']:
            self.record_identity(dict(event='HELD_IDENTITY_MISMATCH',pid=value['pid'],
                creation_filetime=value['creation_filetime'],actual_pid=actual_pid,actual_creation_filetime=actual_birth))
            raise RuntimeError('Held process handle identity differs from its frozen PID and creation time')

    def bind_target(self,pid):
        self.roles.refresh(time.monotonic()-self.started,target_pid=pid)

    def reclaim_helpers(self,*,attempt,budget,journal,result,observed_snapshot=None):
        if budget.closing is None:return
        observed_snapshot=(self.observe_core_after_snapshot(budget=budget,result=result)
            if observed_snapshot is None else observed_snapshot)
        records=observed_snapshot['records']
        if not core_records_ready_to_read(self.roles,records):return
        entry,error=owned.read_entry_result(attempt)
        sealed=not error and role_closeout.sealed_stop_evidence(entry or {})
        now=time.monotonic()-self.started
        def helper_grace_source():
            # Called once at the first original joint qualification, not each
            # poll. The target has exited; this sealed entry is stable. Sample
            # the grace origin after the source hash, never before slow IO.
            digest=owned.sha(Path(attempt)/'result.json')
            return dict(entry_result_sha256=digest,observed_at=time.monotonic()-self.started)
        decision=self.roles.reclaim_decision(records,now=now,closing_at=budget.closing-self.started,
            sealed_stop=sealed,helper_grace_source=helper_grace_source)
        decision['pids']=[pid for pid in decision['pids'] if pid not in self.auxiliary_reclaim_requested]
        decision['eligible']=decision['eligible'] and bool(decision['pids'])
        if not decision['eligible']:return
        now=time.monotonic()-self.started
        self.roles._emit(dict(decision,event='helper_reclaim_decision',observed_at=now,
            closing_at=budget.closing-self.started,sealed_stop_evidence=sealed,
            entry_result_sha256=(decision['helper_grace_entry_result_sha256']
                if 'helper_grace_entry_result_sha256' in decision else owned.sha(Path(attempt)/'result.json')),
            core_exit_records=[dict(pid=r['pid'],creation_filetime=r['creation_filetime'],actual_exit_code=r['actual_exit_code'])
                for r in records if self.roles.identities[r['pid']]['role']==role_closeout.CORE]))
        result['termination_requested']=True
        self.auxiliary_reclaim_requested.update(decision['pids'])
        self.force(decision['pids'],journal,self.started,'role_aware_auxiliary_reclaim')


def compact_remainder_closeout(attempt,index,frozen,result,*,elapsed_prior,ledger_common):
    """Do not replace live-process supervision with expensive artifact review.

    This branch runs only after the existing emergency cleanup attempts. It
    records the unresolved facts without reading raw/result files or hashing
    frozen inputs. Its only hash binds the new small supervisor record to the
    already reserved App ledger.
    """
    if frozen.get('candidate') not in ('cr12_mounted_compact_closeout_v1',
            'cr12_mounted_identifiable_translation_v1', 'cr12_task_station_planar_motion_v1',
            'cr12_task_station_planar_acceleration_diagnostic_v1', 'cr12_task_station_parking_observation_v1', 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', 'cr12_task_station_arm_positioning_v1', 'cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):
        return None
    unresolved = (bool(result.get('remaining_owned_pids'))
        or result.get('all_owned_processes_exited') is not True
        or any(row.get('actual_exit_code') == 259 for row in result.get('owned_process_exit_records', [])))
    if not unresolved:
        return None
    elapsed = result['elapsed_seconds']
    result.update(passed=False, qualified_case=False, advance_allowed=False, process_exit_pass=False,
        resource_closeout_pass=False, all_processes_natural_exit=False, core_exit_status='FAIL',
        auxiliary_reclaim_status='UNRESOLVED', owned_remainder_status='NOT_ZERO',
        all_owned_processes_exited=False,
        diagnostic_capture_complete=False, diagnostic_success=False,
        classification='OWNED_REMAINDER_UNRESOLVED', entry_classification='NOT_READ_WHILE_OWNED_REMAINDER',
        total_physics=None, target_attempts=None, probe_evidence_complete=False,
        app_close_returned='UNKNOWN', post_close_clock_evidence='UNKNOWN',
        attempt_state='ATTEMPT_STOP', milestone_state='MILESTONE_STOP', milestone_stop_required=True,
        milestone_reason='owned_remainder_unresolved', candidate_stop_required=True,
        motion_qualification=False, cr12_mounted_motion='NOT_RUN',
        original_r1_qualified=False, d1_qualified=False, init_qualification=False,
        target_pose_protocol_qualification=False, native_closeout_smoke_status='FAIL',
        native_closeout_tested_sample_count=None,
        postprocess_s=0., postprocess_status='NOT_RUN_OWNED_REMAINDER',
        postprocess_timing_scope='heavy artifact reads, hashes and reconstruction skipped; exit facts preserved',
        postprocess_started_owned_remainder=list(result.get('remaining_owned_pids') or []),
        completion_checks=dict(owned_remainder_zero=False, offline_review_completed=False),
        protocol_record_checks=dict(complete=False, status='NOT_RUN_OWNED_REMAINDER'),
        transfer_validation=dict(complete=False, status='NOT_RUN_OWNED_REMAINDER'),
        cumulative_tree_s=elapsed_prior+elapsed,
        remaining_cumulative_tree_s=max(0.,frozen['limits']['cumulative_tree_s']-elapsed_prior-elapsed),
        remaining_app_slots=frozen['limits']['apps']-index, supervisor_exit_code=1)
    result['supervisor_errors'].append('Owned identities remain unresolved after bounded emergency cleanup; offline review skipped')
    path=Path(attempt)/'supervisor_result.json'
    owned.exclusive_json(path,result)
    if ledger_common is not None:
        append_ledger(dict(ledger_common,event='completed',supervisor_sha256=owned.sha(path),
            supervisor_exit_code=1,qualified_case=False,elapsed_seconds=elapsed,
            process_created=result['process_created'],milestone_state='MILESTONE_STOP',
            milestone_stop_required=True,cumulative_tree_s=result['cumulative_tree_s'],
            remaining_app_slots=result['remaining_app_slots'],advance_allowed=False,
            init_qualification=False,target_pose_protocol_qualification=False))
    print(json.dumps(dict(case_id=result['case_id'],classification=result['classification'],
        elapsed_seconds=elapsed,remaining_owned_pids=result.get('remaining_owned_pids'),
        postprocess_status=result['postprocess_status'],forced_termination_any=result.get('forced_termination_any'))),flush=True)
    return 1


def core_records_ready_to_read(roles,records):
    bypid={row['pid']:row for row in records}
    if roles.target_pid not in bypid or roles.launch_pid not in bypid:return False
    if set(bypid)!=set(roles.identities):return False
    return all(row['actual_exit_code']==0 for pid,row in bypid.items()
        if roles.identities[pid]['role']!=role_closeout.AUXILIARY)


def execution_job_force(registry,pids,journal,started,reason,*,close=False,result):
    """Emergency group action cannot recurse into a failed role observation."""
    requests=[];unknown=[]
    for pid in pids:
        try:
            value=registry.records.get(pid) or registry.add(pid)
            registry.verify_held_identity(value)
            if registry.job.exit_code(value['handle'])!=259:continue
            belongs=wintypes.BOOL()
            if not registry.kernel.IsProcessInJob(value['handle'],registry.job.handle,ctypes.byref(belongs)) or not belongs.value:
                raise RuntimeError('Emergency identity lacks current Job membership')
            row=dict(schema=FORCE_SCHEMA,event='request',request_id=uuid.uuid4().hex,actor='supervisor',
                api='CloseHandle(KILL_ON_JOB_CLOSE)' if close else 'TerminateJobObject',reason=reason,pid=pid,
                creation_filetime=value['creation_filetime'],ownership='verified_same_attempt_job',
                exit_code_requested=1 if close else 124,wall_time_s=time.time(),elapsed_seconds=time.monotonic()-started)
            append_force(journal,row);requests.append(row)
            registry.force_request_pids.add(pid)
        except Exception as exc:unknown.append(dict(pid=pid,error=repr(exc)))
    action=dict(api='CloseHandle(KILL_ON_JOB_CLOSE)' if close else 'TerminateJobObject',reason=reason,
        listed_pids=list(pids),known_requested_identities=[dict(pid=r['pid'],creation_filetime=r['creation_filetime']) for r in requests],
        unknown_identities=unknown,request_elapsed_seconds=time.monotonic()-started,returned=None)
    result.setdefault('emergency_job_actions',[]).append(action)
    append_force(Path(journal).with_name('emergency_job_actions.jsonl'),dict(action,event='request'))
    ctypes.set_last_error(0)
    returned=bool(registry.kernel.CloseHandle(registry.job.handle) if close else registry.kernel.TerminateJobObject(registry.job.handle,124))
    error=ctypes.get_last_error() if not returned else 0
    if close and returned:registry.job.handle=None
    action.update(returned=returned,winerror=error,return_elapsed_seconds=time.monotonic()-started)
    append_force(Path(journal).with_name('emergency_job_actions.jsonl'),dict(action,event='return'))
    for row in requests:
        append_force(journal,dict(row,event='return',returned=returned,winerror=error,wall_time_s=time.time(),
            elapsed_seconds=time.monotonic()-started,actual_exit_code=registry.job.exit_code(registry.records[row['pid']]['handle'])))
    if unknown:
        result['unidentified_job_close']=dict(action,actor='supervisor',targets='PARTIALLY_UNKNOWN',record_complete=False)
    if not returned:
        raise OSError(error,'Recorded emergency Job action did not succeed')


def execution_cleanup_targets(registry,active):
    """Allow already-requested helper exits the existing final five-second reserve."""
    return [pid for pid in active if not (pid in registry.auxiliary_reclaim_requested
        and registry.roles.identities.get(pid,{}).get('role')==role_closeout.AUXILIARY)]


def execution_stop_stamp(item,received,started,*,closeout_contract=None):
    if item['stage']!='execution_stop_requested':return received
    actual=item.get('monotonic_seconds')
    if type(actual) not in (int,float) or not math.isfinite(actual) or not started<=actual<=received:
        raise RuntimeError('Invalid actual first stop request monotonic timestamp')
    if closeout_contract=='failed_closeout_v1':
        marker=item.get('marker_at_s');source=item.get('failure_at_source_s')
        if (item.get('closeout_contract')!=closeout_contract or type(marker) not in (int,float)
                or not math.isfinite(marker) or not actual<=marker<=received):
            raise RuntimeError('Failed-closeout marker lacks its source/actual monotonic distinction')
        if source is not None and (type(source) not in (int,float) or not math.isfinite(source)
                or not actual<=source<=marker):
            raise RuntimeError('Failure source timestamp cannot renew or follow its actual marker')
    elif closeout_contract is not None or any(k in item for k in ('failure_at_source_s','marker_at_s','closeout_contract')):
        raise RuntimeError('Failure source timestamps require the explicit software contract')
    return actual


_FATAL_CUDA_NAMES = {'CUDA_ERROR_ILLEGAL_ADDRESS': 700, 'CUDA_ERROR_ASSERT': 710,
                     'CUDA_ERROR_LAUNCH_FAILED': 719}
_CUDA_RESULT = re.compile(r'\b(?:CUDA\s+)?(?:error(?:\s+code)?|CUresult)\s*[:=(]?\s*(700|710|719)\b', re.I)
_NATIVE_ENTRY = re.compile(r'\b(?:cu[A-Z][A-Za-z0-9_]*|CUDA_ERROR_[A-Z_]+)\b')


def fatal_cuda_line(line):
    for name, code in _FATAL_CUDA_NAMES.items():
        if re.search(r'\b'+name+r'\b', line):
            return dict(code=code, name=name)
    match = _CUDA_RESULT.search(line)
    if match:
        return dict(code=int(match[1]), name=next(k for k,v in _FATAL_CUDA_NAMES.items() if v == int(match[1])))
    return None


def attempt_output_bytes(attempt):
    root = Path(attempt).resolve()
    total = 0
    if not root.exists():
        return 0
    for path in root.rglob('*'):
        if not path.resolve().is_relative_to(root):
            raise ValueError('Output-size observation refuses a path outside its attempt')
        if path.is_file():
            total += path.stat().st_size
    return total


class NativeCaptureMonitor:
    """Tail one driver log and stat only this task's outputs; no native API calls."""
    def __init__(self, attempt, frozen, *, started, previous_bytes=0):
        self.attempt, self.frozen, self.started = Path(attempt), frozen, started
        self.previous_bytes = previous_bytes
        self.path = native_capture_path(attempt, frozen) if uses_native_capture(frozen) else None
        self.offset, self.pending, self.line_count, self.supported_native_entries = 0, b'', 0, 0
        self.first_native_failure = None
        self.capture_truncated = False
        self.output_bytes = 0
        self.stop_reason = None
        self.limit_first_observation = None
        self.read_error = None
        self.external_stop_request = None

    def _stop_request(self, reason, *, fatal=False, capture_truncated=False):
        destination = self.attempt/'capture_stop_request.json'
        if destination.exists():
            self.observe_external_stop_request()
            return
        packet = dict(schema='cr12_native_capture_stop_v1', reason=reason, fatal=fatal,
            capture_truncated=capture_truncated, run_role=self.frozen['run_role'],
            attempt_index=self.frozen['attempt_index'], source='owned_native_capture_monitor',
            observed_at=owned.now(), observed_monotonic_s=time.monotonic(),
            first_native_failure=self.first_native_failure, current_attempt_bytes=self.output_bytes,
            cumulative_attempt_bytes=self.previous_bytes+self.output_bytes)
        temporary = destination.with_suffix('.json.supervisor.tmp')
        owned.exclusive_json(temporary, packet)
        try:
            # No check-then-replace race with the target-side supplement writer.
            if os.name == 'nt':
                os.rename(temporary, destination)
            else:
                os.link(temporary, destination)
                temporary.unlink()
            self.stop_reason = reason
        except FileExistsError:
            temporary.unlink()
            self.observe_external_stop_request()

    def _line(self, raw):
        self.line_count += 1
        line = raw.decode('utf-8', errors='replace').rstrip('\r\n')
        if _NATIVE_ENTRY.search(line):
            self.supported_native_entries += 1
        fatal = fatal_cuda_line(line)
        if fatal and self.first_native_failure is None:
            self.first_native_failure = dict(fatal, source='CUDA_LOG_FILE',
                path=str(self.path), line=self.line_count, raw_line=line,
                observed_at=owned.now(), observed_monotonic_s=time.monotonic(),
                observed_elapsed_s=time.monotonic()-self.started,
                time_basis='supervisor observation arrival, not native occurrence time',
                native_pid='UNKNOWN unless present and independently parsed from original log')
            owned.exclusive_json(self.attempt/'first_native_failure.json', self.first_native_failure)
            self._stop_request('KNOWN_FATAL_CUDA_DRIVER_ERROR', fatal=True)

    def observe_external_stop_request(self):
        """A target-side tool failure starts closeout, without scientific promotion."""
        path = self.attempt/'capture_stop_request.json'
        if self.external_stop_request is not None or not path.exists():
            return
        try:
            if path.stat().st_size > 65536:
                raise ValueError('Capture stop request exceeds its small control-message bound')
            packet = owned.read_json(path)
            if (type(packet) is not dict or type(packet.get('reason')) is not str
                    or not packet['reason'].strip()):
                raise ValueError('Capture stop request has no reason')
            if packet.get('source') == 'owned_native_capture_monitor':
                return
        except (OSError, ValueError, TypeError) as exc:
            packet = dict(reason='INVALID_CAPTURE_STOP_REQUEST', read_error=repr(exc))
        self.external_stop_request = dict(packet=packet, observed_at=owned.now(),
            observed_monotonic_s=time.monotonic(), path=str(path))
        if self.stop_reason is None:
            self.stop_reason = packet['reason']
        if packet.get('capture_truncated') is True:
            self.capture_truncated = True

    def poll(self, *, final=False):
        self.observe_external_stop_request()
        self.output_bytes = attempt_output_bytes(self.attempt)
        if (self.output_bytes >= LIMITS['capture_attempt_bytes'] or
                self.previous_bytes+self.output_bytes >= LIMITS['capture_total_bytes']):
            self.capture_truncated = True
            if self.limit_first_observation is None:
                self.limit_first_observation = dict(observed_at=owned.now(),
                    observed_monotonic_s=time.monotonic(), attempt_bytes=self.output_bytes,
                    cumulative_bytes=self.previous_bytes+self.output_bytes)
            self._stop_request('CAPTURE_TRUNCATED_OUTPUT_LIMIT', capture_truncated=True)
        if self.path is not None and self.path.exists():
            size = self.path.stat().st_size
            if size < self.offset:
                raise ValueError('Native driver log was truncated after capture began')
            with self.path.open('rb') as stream:
                stream.seek(self.offset)
                while True:
                    chunk = stream.read(65536)
                    if not chunk:
                        break
                    self.offset += len(chunk)
                    packets = (self.pending+chunk).split(b'\n')
                    self.pending = packets.pop()
                    for raw in packets:
                        self._line(raw)
                    if len(self.pending) > 1048576:
                        self.capture_truncated = True
                        self._stop_request('CAPTURE_TRUNCATED_OVERSIZE_LOG_LINE', capture_truncated=True)
                        break
                    if not final:
                        break
            if final and self.pending and len(self.pending) <= 1048576:
                self._line(self.pending); self.pending = b''
        return self.summary()

    def summary(self):
        present = self.path is not None and self.path.exists()
        return dict(tool='cuda_driver_error_log' if self.path else 'NONE',
            external_tool_process=False, tool_process='NONE_DRIVER_IN_TARGET' if self.path else 'NONE',
            capture_file=str(self.path) if self.path else None, capture_file_exists=present,
            captured_bytes=self.path.stat().st_size if present else 0,
            lines=self.line_count, supported_native_entries=self.supported_native_entries,
            capture_validity=('NOT_RUN' if self.path is None else
                'NATIVE_ENTRIES_PRESENT_UNREVIEWED' if self.supported_native_entries else 'NOT_CONFIRMED'),
            first_native_failure=self.first_native_failure, capture_truncated=self.capture_truncated,
            external_stop_request=self.external_stop_request,
            supplement=(self.frozen.get('capture_plan') or {}).get('supplement'),
            stop_reason=self.stop_reason, attempt_output_bytes_observed=self.output_bytes,
            cumulative_output_bytes_observed=self.previous_bytes+self.output_bytes,
            read_error=self.read_error, limit_first_observation=self.limit_first_observation,
            output_limit_enforcement='Polled soft threshold; owned closeout may add bytes; raw output is never truncated',
            attempt_limit_overshoot_bytes=max(0, self.output_bytes-LIMITS['capture_attempt_bytes']),
            cumulative_limit_overshoot_bytes=max(0, self.previous_bytes+self.output_bytes-LIMITS['capture_total_bytes']),
            closeout_growth_after_limit_bytes=(max(0, self.output_bytes-self.limit_first_observation['attempt_bytes'])
                if self.limit_first_observation else 0),
            attribution='Driver logging is inherited by this owned process tree; per-line PID/context attribution requires offline evidence',
            coverage='A file or native entry is not proof of complete coverage, error-free initialization, or formal qualification')


def native_formal_capture_clean(frozen, outer):
    capture = outer.get('capture_summary') or {}
    return (frozen.get('run_role') in ('R1', 'D1') and frozen.get('capture_plan') is None
        and 'native_supplement' not in (frozen.get('execution_conditions') or {})
        and (frozen.get('execution_conditions') or {}).get('native_capture') == 'none'
        and (frozen.get('execution_conditions') or {}).get('cuda_launch_blocking') is False
        and capture.get('capture_validity') == 'NOT_RUN' and capture.get('read_error') is None
        and capture.get('capture_truncated') is False and capture.get('first_native_failure') is None
        and capture.get('external_stop_request') is None
        and outer.get('target_image_matches_expected') is True)


def build_command(attempt, frozen):
    tokens = ['--/app/userConfigPath='+(attempt/'private_config/user.config.json').as_posix(),
              '--/app/window/scaleToMonitor=false', '--/app/window/dpiScaleOverride=1.0']
    tokens += frozen['startup_recovery']['kit_tokens']
    if RECOVERY_MODE:
        tokens += recovery_viewport_tokens(frozen)
    command = [owned.CONDA, 'run', '--no-capture-output', '-p', str(owned.ENV_PREFIX),
        str(owned.ENV_PREFIX/'python.exe') if capture_supported() or EXEC_MODE else 'python',
        '-u', '-X', 'utf8', '-B', transfer_helpers(frozen.get('candidate')).ENTRY if TRANSFER_MODE else ENTRY, '--output-dir', str(attempt),
        '--preflight', str(attempt/'preflight.json'), '--case-id', frozen['case_id'],
        '--device', 'cpu', '--enable_cameras', '--info', '--mobile-startup-diagnostics',
        '--kit_args='+' '.join(tokens)]
    if TRANSFER_MODE:
        command += ['--run-role',frozen['run_role']]
        if frozen.get('closeout_contract') is not None:
            command += ['--closeout-contract',frozen['closeout_contract']]
        if frozen.get('wait_policy') is not None:
            from _cr12_failure_closeout_contract import validate_wait_policy
            selected_wait=validate_wait_policy(frozen['wait_policy'],frozen.get('normal_watchdog_s'))
            command += ['--wait-policy',selected_wait['wait_policy'],'--normal-watchdog-s',str(selected_wait['normal_watchdog_s'])]
    elif SEQ_MODE:
        command += ['--sequential-legacy-milestone','--run-role',frozen['run_role']]
    elif EXEC_MODE:
        command += ['--fabric-off-execution-milestone','--run-role',frozen['run_role']]
    elif FABRIC_MODE:
        command += ['--fabric-intervention-milestone', '--run-role', frozen['run_role']]
        if frozen.get('closeout_recovery') is not None:
            command += ['--full-extension-shutdown']
    elif NATIVE_MODE:
        command += ['--native-recovery-milestone', '--run-role', frozen['run_role']]
    elif RECOVERY_MODE:
        command += ['--recovery-milestone', '--run-role', frozen['run_role']]
    return command


def supervise(index):
    if CANDIDATE not in ('cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):return _supervise(index)
    from _cr12_supervision_persistence import AttemptPersistence
    persistence=AttemptPersistence(attempt_path(index),index=index,append_ledger=append_ledger,
        app_limit=app_limit(),cumulative_limit=cumulative_tree_limit(),read_entry=owned.read_entry_result)
    try:return _supervise(index,persistence=persistence)
    except BaseException as exc:
        return persistence.fail(exc)


def _supervise(index,*,persistence=None):
    attempt = attempt_path(index)
    frozen = check_frozen(index)
    if not owned.check_input_desktop()['input_desktop_opened']:
        raise RuntimeError('No input desktop')
    command = build_command(attempt, frozen)
    started, epoch = time.monotonic(), time.time()
    prior_state = read_ledger() if RECOVERY_MODE else {}
    elapsed_prior = cumulative_tree_seconds(prior_state) if RECOVERY_MODE else 0.
    budget = (RecoveryStageBudget(started, cumulative_tree_limit()-elapsed_prior,
        role_bounds=role_limits(frozen) if capture_supported() or EXEC_MODE else None) if RECOVERY_MODE else StageBudget(started))
    administrative_budget=(build_failed_closeout_administrative_budget(frozen,started=started,
        prior_cumulative_s=elapsed_prior,cumulative_limit_s=cumulative_tree_limit(),
        issued_at_s=time.monotonic(),attempt=attempt) if frozen.get('closeout_contract')=='failed_closeout_v1' else None)
    env, environment_overrides, environment_removed = build_child_environment(frozen, attempt=attempt,
        administrative_budget=administrative_budget)
    capture = None
    if capture_supported():
        previous_bytes = sum(attempt_output_bytes(attempt_path(i)) for i in prior_state)
        if previous_bytes >= LIMITS['capture_total_bytes']:
            raise ValueError('Native milestone cumulative output budget already exhausted')
        capture = NativeCaptureMonitor(attempt, frozen, started=started, previous_bytes=previous_bytes)
        if capture.path is not None:
            if capture.path.exists():
                raise FileExistsError('A fresh native attempt cannot reuse a driver log')
            capture.path.parent.mkdir(parents=True, exist_ok=True)
    journal = attempt/'force_events.jsonl'
    record = dict(task='cr12_carrier_poisson_reference', attempt=index, case_id=frozen['case_id'], recorded_at=owned.now(),
        cwd=str(ROOT), argv=command, windows_command_line=subprocess.list2cmdline(command),
        child_environment_overrides=environment_overrides, limits=frozen['limits'],
        preflight_sha256=owned.sha(attempt/'preflight.json'), tensor_device='cpu',
        rendering_gpu='0 requested separately; same-run native graphics evidence required')
    if RECOVERY_MODE:
        record.update(task='cr12_reference_recovery_milestone', run_role=frozen['run_role'],
            recovery_reason=frozen['recovery_reason'], execution_conditions=frozen['execution_conditions'],
            child_environment_removed=environment_removed,
            cuda_launch_blocking_effective=env.get('CUDA_LAUNCH_BLOCKING', 'UNSET'),
            prior_cumulative_tree_s=elapsed_prior, cumulative_tree_limit_s=cumulative_tree_limit(),
            remaining_app_slots_before=app_limit()+1-index)
    if capture_supported():
        record.update(task='cr12_fabric_intervention' if FABRIC_MODE else 'cr12_native_reference_recovery_milestone', capture_plan=frozen.get('capture_plan'),
            cuda_log_file_effective=env.get('CUDA_LOG_FILE', 'UNSET'), role_limits=role_limits(frozen),
            tool_process='NONE_DRIVER_IN_TARGET' if uses_native_capture(frozen) else 'NONE',
            prior_attempt_output_bytes=capture.previous_bytes,
            native_diagnostic_apps_before=sum(v['run_role'] == 'DIAG_NATIVE' for v in prior_state.values()))
    if FABRIC_MODE and frozen.get('closeout_recovery') is not None:
        record['closeout_recovery'] = frozen['closeout_recovery']
    if EXEC_MODE:
        record.update(task='cr12_fabric_off_execution',candidate=CANDIDATE,closeout_policy=frozen['closeout_policy'],
            helper_images=frozen['helper_images'],project_native_capture='NOT_APPLICABLE',project_cupti_registration=False,
            cuda_log_file_effective=env.get('CUDA_LOG_FILE','UNSET'),role_limits=role_limits(frozen))
    if SEQ_MODE:
        record.update(task='cr12_sequential_legacy',sequential_contract=frozen['sequential_contract'],
            historical_init_reference=frozen['historical_init_reference'])
    if TRANSFER_MODE:
        record.update(task='cr12_carrier_transfer',profile=frozen['profile'],protocol=frozen['protocol'],
            observation_contract=frozen['observation_contract'],scene_contract=frozen['scene_contract'],
            backend_contract=frozen['backend_contract'])
    if administrative_budget is not None:
        record.update(closeout_contract=frozen['closeout_contract'],
            closeout_contract_manifest=frozen['closeout_contract_manifest'],
            failed_closeout_administrative_budget=administrative_budget)
    if frozen.get('wait_policy') is not None:
        record.update(wait_policy=frozen['wait_policy'],normal_watchdog_s=frozen['normal_watchdog_s'])
    if EXEC_MODE:
        record['core_observation_run_identity']=dict(run_group=str(attempt.resolve().parent),
            attempt_path=str(attempt.resolve()),attempt_index=index,candidate=frozen['candidate'])
    result = dict(record, conda_pid=None, target_pid=None, conda_exit_code=None, target_exit_code=None,
        timed_out=False, termination_requested=False, forced_termination_any=False,
        job_assigned=False, process_resumed=False, all_owned_processes_exited=False,
        remaining_owned_pids=[], console_drain_complete=False, supervisor_errors=[],
        stage_names=[], stage_events=[], app_ready_event=None, process_created=False,
        app_attempts_consumed=0, budget_stop_reason=None)
    events, seen = queue.Queue(), set()
    job = process = reader = target = observer = registry = None

    def consume():
        nonlocal target
        while True:
            try:
                kind, item, received, stamp = events.get_nowait()
            except queue.Empty:
                return
            if kind == 'eof':
                result['console_drain_complete'] = True
            elif kind == 'error':
                result['supervisor_errors'].append(item)
            else:
                if target is None:
                    target = job.open_owned_process(item['pid'])
                    result['target_pid'] = item['pid']
                    if capture_supported() or EXEC_MODE:
                        metadata = registry.add(item['pid'])['native_identity']
                        result['target_process_identity'] = metadata
                        result['target_image_matches_expected'] = (metadata['image_path'] != 'UNKNOWN'
                            and Path(metadata['image_path']).resolve() == (owned.ENV_PREFIX/'python.exe').resolve())
                        if metadata['image_path'] != 'UNKNOWN' and not result['target_image_matches_expected']:
                            raise RuntimeError('Native capture target image is not the fixed Isaac Python')
                        if EXEC_MODE:registry.bind_target(item['pid'])
                if item['pid'] != result['target_pid']:
                    raise RuntimeError('Foreign runtime event')
                budget.observe(item['stage'], stamp)
                if EXEC_MODE and item['stage'] in ('execution_stop_requested','simulation_stop_before','app_close_begin'):
                    closing_stamp=execution_stop_stamp(item,stamp,started,
                        closeout_contract=frozen.get('closeout_contract'))
                    budget.observe('closing_begin',closing_stamp)
                    if frozen.get('closeout_contract')=='failed_closeout_v1' and item['stage']=='execution_stop_requested':
                        result.setdefault('failed_closeout_markers',[]).append(dict(
                            closing_started_s=closing_stamp,failure_at_source_s=item.get('failure_at_source_s'),
                            marker_at_s=item['marker_at_s'],supervisor_received_s=stamp,
                            closing_hard_deadline_s=budget.closing+role_limits(frozen)['closing_s'],
                            closing_soft_deadline_s=budget.closing+role_limits(frozen)['closing_s']-5.))
                result['stage_names'].append(item['stage'])
                result['stage_events'].append(dict(stage=item['stage'], pid=item['pid'], elapsed_seconds=stamp-started))
                if item['stage'] == 'app_ready':
                    result['app_ready_event'] = item
                    result['app_creation_seconds'] = stamp-budget.constructor
                print('[POISSON_REFERENCE_SUPERVISOR] '+item['stage']+f' {stamp-started:.3f}s', flush=True)

    try:
        job = owned.WindowsJob()
        registry = (RoleProcessRegistry(job,attempt=attempt,frozen=frozen,started=started) if EXEC_MODE else
                    NativeProcessRegistry(job) if capture_supported() else ProcessRegistry(job))
        from _cr12_mobile_window_observer import OwnedWindowObserver
        observer = OwnedWindowObserver(attempt/'startup_windows.jsonl', attempt_id=attempt.name)
        observer.collect([], 'supervisor_before_process', force=True)
        check_frozen(index)
        owned.exclusive_json(OUTPUT/f'repro/attempt_{index:02d}_reserved.json', record)
        ledger_common = dict(attempt_index=index, case_id=frozen['case_id'],
            preflight_sha256=record['preflight_sha256'])
        if RECOVERY_MODE:
            ledger_common['run_role'] = frozen['run_role']
        reserved = dict(ledger_common, event='reserved', recovery_kind=frozen['recovery_reason']['kind'])
        if RECOVERY_MODE:
            reserved.update(recovery_reason=frozen['recovery_reason'],
                execution_conditions=frozen['execution_conditions'], remaining_app_slots=app_limit()-index,
                prior_cumulative_tree_s=elapsed_prior)
        append_ledger(reserved)
        owned.exclusive_json(attempt/'command.json', record)
        with journal.open('x', encoding='utf-8'):
            pass
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, creationflags=0x00000004)
        result.update(conda_pid=process.pid, process_created=True, app_attempts_consumed=1)
        registry.add(process.pid, suspended_handle=wintypes.HANDLE(int(process._handle)))
        owned.exclusive_json(OUTPUT/f'repro/attempt_{index:02d}_process_created.json',
            dict(pid=process.pid, recorded_at=owned.now(), app_budget_consumed=1))
        append_ledger(dict(ledger_common, event='process_created', pid=process.pid, app_budget_consumed=1))
        job.assign(process)
        result['job_assigned'] = True
        if EXEC_MODE:registry.roles.launch_pid=process.pid
        registry.observe([process.pid])
        reader = threading.Thread(target=owned.drain_output,
            args=(process.stdout, attempt/'console.log', events), daemon=True)
        reader.start()
        job.resume(process)
        result['process_resumed'] = True
        while True:
            consume()
            active = job.pids()
            seen.update(active)
            registry.observe(active)
            core_snapshot=(registry.observe_core_after_snapshot(budget=budget,result=result)
                if EXEC_MODE and budget.closing is not None else None)
            owned.observe_owned_windows(observer, active, result)
            now = time.monotonic()
            if capture is not None:
                observed = capture.poll()
                if observed['stop_reason'] is not None:
                    budget.observe('closing_begin', now)
            if EXEC_MODE and now < budget.hard_deadline():
                registry.reclaim_helpers(attempt=attempt,budget=budget,journal=journal,result=result,
                    observed_snapshot=core_snapshot)
            reason = budget.stop_reason(now)
            if capture is not None and capture.capture_truncated:
                reason = 'capture_output_limit'
            if reason is not None:
                result['budget_stop_reason'] = reason+'_cleanup_reserve'
                result['budget_stop_requested_elapsed_s'] = now-started
            if reason or result['supervisor_errors'] or (process.poll() is not None and not active):
                break
            time.sleep(.1)
    except BaseException as exc:
        result['supervisor_errors'].append(repr(exc))
        result['supervisor_traceback'] = traceback.format_exc()
    finally:
        try:
            consume()
            if process is not None:
                if result['job_assigned']:
                    active = job.pids()
                    registry.observe(active)
                    if EXEC_MODE:registry.observe_core_after_snapshot(budget=budget,result=result)
                else:
                    active = [process.pid] if process.poll() is None else []
                if active:
                    emergency=execution_cleanup_targets(registry,active) if EXEC_MODE else active
                    if emergency:
                        result['termination_requested'] = True
                        registry.force(emergency, journal, started, result['budget_stop_reason'] or 'supervisor_exception_cleanup')
                while time.monotonic() < budget.hard_deadline()-1:
                    active = job.pids() if result['job_assigned'] else ([process.pid] if process.poll() is None else [])
                    if not active:
                        break
                    if result['job_assigned']:
                        registry.observe(active)
                    time.sleep(.05)
                if active and result['job_assigned']:
                    if EXEC_MODE:execution_job_force(registry,active,journal,started,'bounded_group_fallback',result=result)
                    else:job_force(registry, active, journal, started, 'bounded_group_fallback')
                    while job.pids() and time.monotonic() < budget.hard_deadline():
                        time.sleep(.01)
                    active = job.pids()
                result['remaining_owned_pids'] = active
                result['all_owned_processes_exited'] = not active
                result['conda_exit_code'] = process.poll()
            else:
                result['all_owned_processes_exited'] = True
            if reader is not None:
                reader.join(timeout=max(0, min(1, budget.hard_deadline()-time.monotonic())))
                consume()
            if target is not None:
                result['target_exit_code'] = job.exit_code(target)
            owned.observe_owned_windows(observer, result['remaining_owned_pids'], result, force=True)
        except BaseException as exc:
            result['supervisor_errors'].append('cleanup: '+repr(exc))
        finally:
            if job is not None:
                try:
                    active = job.pids()
                    if active:
                        result['termination_requested'] = True
                        if EXEC_MODE:execution_job_force(registry,active,journal,started,'final_job_close_fallback',close=True,result=result)
                        else:job_force(registry, active, journal, started, 'final_job_close_fallback', close=True)
                    else:
                        job.close()
                except BaseException as exc:
                    result['supervisor_errors'].append('job_close: '+repr(exc))
                    # Job handle still bounds ownership even if PID identity recording failed.
                    # Preserve this incomplete force source instead of silently relying on OS exit.
                    result['unidentified_job_close'] = dict(actor='supervisor',
                        api='CloseHandle(KILL_ON_JOB_CLOSE)', reason=repr(exc), targets='UNKNOWN',
                        request_wall_time_s=time.time(), returned=None, record_complete=False)
                    if job.handle:
                        result['unidentified_job_close']['returned'] = bool(job.kernel.CloseHandle(job.handle))
                        if result['unidentified_job_close']['returned']:
                            job.handle = None
                if registry is not None:
                    try:
                        result['owned_process_exit_records'] = (registry.observe_core_after_snapshot(
                            budget=budget,result=result)['records'] if EXEC_MODE else registry.snapshot())
                        result.update(final_exit_facts(result['owned_process_exit_records'],
                            identities_complete=not bool(result.get('unidentified_job_close'))))
                        result.update(summarize_force(journal, {(r['pid'], r['creation_filetime'])
                            for r in result['owned_process_exit_records']}))
                        if result.get('unidentified_job_close'):
                            result.update(forced_termination_any=None, force_record_complete=False)
                        final_codes = {r['pid']: r['actual_exit_code'] for r in result['owned_process_exit_records']}
                        result['conda_exit_code'] = final_codes.get(result['conda_pid'], result['conda_exit_code'])
                        result['target_exit_code'] = final_codes.get(result['target_pid'], result['target_exit_code'])
                    except BaseException as exc:
                        result['supervisor_errors'].append('force_accounting: '+repr(exc))
                        result.update(forced_termination_any=None, force_record_complete=False)
                    registry.close()
                if target is not None:
                    job.kernel.CloseHandle(target)
    ended = time.monotonic()
    # Heavy artifact reconstruction and frozen-input hashing start only after
    # the owned-process cleanup and final held-handle observations above.
    postprocess_started = ended
    result.update(ended_at=owned.now(), elapsed_seconds=ended-started, seen_owned_pids=sorted(seen),
        deadline_evidence=budget.evidence(ended))
    if EXEC_MODE:
        result['closeout_started_elapsed_s']=None if budget.closing is None else budget.closing-started
    result['timed_out'] = result['deadline_evidence']['hard_deadline_exceeded']
    result['process_exit_pass'] = bool(owned.natural_exit_pass(result)
        and result.get('forced_termination_any') is False and result.get('force_record_complete') is True
        and not result.get('force_requested_any'))
    if persistence is not None:
        persistence.physical_end(result,ledger_common=locals().get('ledger_common'),elapsed_prior=elapsed_prior)
    unresolved_exit = compact_remainder_closeout(attempt,index,frozen,result,
        elapsed_prior=elapsed_prior,ledger_common=locals().get('ledger_common'))
    if unresolved_exit is not None:
        return unresolved_exit
    result['console_evidence'] = owned.console_evidence(attempt)
    result['kit_log'] = owned.copy_same_run_kit_log(result, attempt, epoch)
    paths = [attempt/'console.log']
    if result['kit_log'].get('destination'):
        paths.append(Path(result['kit_log']['destination']))
    result['excluded_audio_notifications'], result['native_fault_evidence'] = owned.scan_native_faults(paths)
    entry, result['entry_read_error'] = owned.read_entry_result(attempt)
    entry = entry or {}
    if EXEC_MODE and (attempt/'result.json').exists():
        result['entry_result_sha256'] = owned.sha(attempt/'result.json')
    runtime = entry.get('runtime') or {}
    result.update(entry_classification=entry.get('classification', 'NOT_OBSERVED'),
        target_attempts=runtime.get('target_attempts', entry.get('target_attempts')),
        total_physics=(runtime.get('physics') or {}).get('total_completed'),
        probe_evidence_complete=entry.get('probe_evidence_complete') is True,
        app_close_returned=entry.get('app_close_returned', 'NOT_OBSERVED'),
        post_close_clock_evidence=entry.get('post_close_clock_evidence', 'UNKNOWN'))
    result['candidate_stop_required'] = candidate_stop_required(entry, result['entry_read_error'], result['native_fault_evidence'])
    after, _ = private.snapshot(owned.SOURCE_CONFIG)
    result['source_config_unchanged'] = after == frozen['private_config']['source_before']
    try:
        validate_hashes(frozen)
        result['frozen_inputs_unchanged'] = True
    except Exception as exc:
        result['frozen_inputs_unchanged'] = False
        result['frozen_input_error'] = repr(exc)
    result['startup_diagnostics_result'] = owned.startup_diagnostic_checks(result, attempt)
    if capture is not None:
        offline_started = time.monotonic()
        try:
            result['capture_summary'] = capture.poll(final=True)
        except Exception as exc:
            capture.read_error = repr(exc)
            result['supervisor_errors'].append('native_capture_final_read: '+repr(exc))
            result['capture_summary'] = capture.summary()
        result['capture_summary']['offline_final_parse_s'] = time.monotonic()-offline_started
        result['capture_summary']['target_image_matches_expected'] = result.get('target_image_matches_expected', False)
        owned.exclusive_json(attempt/'capture_result.json', result['capture_summary'])
    if persistence is not None:persistence.begin_review()
    completed = completion_checks(entry, result, attempt)
    if persistence is not None:persistence.review_complete(completed)
    result['completion_checks'] = completed['checks']
    result['protocol_record_checks'] = completed['protocol_records']
    if EXEC_MODE:
        result.update(completed['role_aware_closeout'])
        result['execution_native_audit'] = completed['native_capture_audit']
        result['effective_app_fast_shutdown'] = entry.get('effective_app_fast_shutdown', 'NOT_OBSERVED')
        if TRANSFER_MODE:
            result['transfer_validation']=completed['protocol_records']
        if SEQ_MODE:
            result['sequential_legacy_audit']=completed['protocol_records']['sequential_legacy']
            result['sequential_failure_prefix']=completed['protocol_records']['sequential_failure_prefix']
    if FABRIC_MODE:
        result['fabric_native_audit'] = completed['native_capture_audit']
        result['effective_app_fast_shutdown'] = entry.get('effective_app_fast_shutdown', 'NOT_OBSERVED')
    result['qualified_case'] = all(completed['checks'].values()) and not result['supervisor_errors']
    if RECOVERY_MODE:
        if EXEC_MODE:
            result['qualified_case'] = False
            result['original_r1_qualified'] = result['d1_qualified'] = False
        elif FABRIC_MODE:
            result['diagnostic_initialization_pass'] = all(result['completion_checks'].values()) and not result['supervisor_errors']
            result['qualified_case'] = False
            result['original_r1_qualified'] = result['d1_qualified'] = False
        else:
            result['completion_checks']['formal_role'] = frozen['run_role'] in ('R1', 'D1')
            result['completion_checks']['role_identity'] = entry.get('run_role') == frozen['run_role']
            if NATIVE_MODE:
                result['completion_checks']['native_capture_clean'] = native_formal_capture_clean(frozen, result)
            result['qualified_case'] = all(result['completion_checks'].values()) and not result['supervisor_errors']
        result.update(recovery_outcome(entry, result, run_role=frozen['run_role'], qualified=result['qualified_case']))
        result.update(cumulative_tree_s=elapsed_prior+result['elapsed_seconds'],
            remaining_cumulative_tree_s=max(0., cumulative_tree_limit()-elapsed_prior-result['elapsed_seconds']),
            remaining_app_slots=app_limit()-index)
        if not result['milestone_stop_required'] and (index >= app_limit() or result['remaining_cumulative_tree_s'] <= 0):
            result.update(milestone_state='MILESTONE_STOP', milestone_stop_required=True,
                milestone_reason='shared_App_or_cumulative_tree_budget_exhausted')
        result['candidate_stop_required'] = result['milestone_stop_required']
        if capture_supported() and capture.previous_bytes+attempt_output_bytes(attempt) >= LIMITS['capture_total_bytes']:
            result.update(milestone_state='MILESTONE_STOP', milestone_stop_required=True,
                milestone_reason='cumulative_native_capture_output_limit', candidate_stop_required=True)
    result['passed'] = result['advance_allowed'] if EXEC_MODE else result['diagnostic_initialization_pass'] if FABRIC_MODE else result['qualified_case']
    result['classification'] = PASS if result['passed'] else (result['milestone_state'] if RECOVERY_MODE else 'POISSON_REFERENCE_STOP')
    if FABRIC_MODE and result['passed']:
        result['classification'] = 'FABRIC_OFF_UNINSTRUMENTED_CONFIRMATION' if frozen['run_role'] == fabric.OFF_CONFIRM else 'INITIALIZATION_BOUNDARY_REACHED'
    if TRANSFER_MODE and result['passed']:
        result['classification']=transfer_helpers(frozen.get('candidate')).contract.PASS
    elif EXEC_MODE and result['passed']:
        result['classification'] = ('FABRIC_OFF_UNINSTRUMENTED_INITIALIZATION_PASS' if frozen['case_id'] == execution.INIT
                                    else 'FABRIC_OFF_NUMPY_TARGET_POSE_PROTOCOL_PASS')
    result['cr12_mounted_motion'] = ('LIMITED_RAW_POSE_OBSERVED' if result['passed'] else 'NOT_ESTABLISHED') if MOUNTED_MODE and TRANSFER_MODE else 'NOT_RUN'
    if frozen.get('candidate')=='cr12_mounted_carrier_numpy_readiness_v2' and not (entry.get('runtime') or {}).get('target_attempts',0):
        result['cr12_mounted_motion']='NOT_RUN'
    if frozen.get('candidate') in ('cr12_mounted_native_drive_evidence_v1','cr12_mounted_passive_settling_v1'):
        result['cr12_mounted_motion']='NOT_RUN'
        result['diagnostic_capture_complete']=result['passed']
        result['motion_qualification']=False
    if frozen.get('candidate')=='cr12_mounted_compact_closeout_v1':
        result['cr12_mounted_motion']='NOT_RUN'
        result['motion_qualification']=False
        result['native_closeout_smoke_status']='PASS' if result['passed'] else 'FAIL'
        result['native_closeout_tested_sample_count']=(result.get('transfer_validation') or {}).get('readiness_samples',0)
        result['postprocess_s']=time.monotonic()-postprocess_started
        result['postprocess_timing_scope']='after owned cleanup/held-handle exit facts; excludes final supervisor JSON/ledger write'
        result['postprocess_started_owned_remainder']=list(result['remaining_owned_pids'])
    if frozen.get('candidate')=='cr12_mounted_identifiable_translation_v1':
        # The helper owns the new limited protocol projection; old mechanism,
        # PARK and passive-diagnostic success fields do not confer this result.
        result['cr12_mounted_motion']=('LIMITED_IDENTIFIABLE_TRANSLATION_OBSERVED'
            if result['passed'] else 'NOT_ESTABLISHED')
        result['motion_qualification']=False
        result['postprocess_s']=time.monotonic()-postprocess_started
        result['postprocess_timing_scope']='after owned cleanup/held-handle exit facts; excludes final supervisor JSON/ledger write'
        result['postprocess_started_owned_remainder']=list(result['remaining_owned_pids'])
    if frozen.get('candidate') in ('cr12_task_station_planar_motion_v1',
            'cr12_task_station_planar_acceleration_diagnostic_v1', 'cr12_task_station_parking_observation_v1', 'cr12_root_body_twist_reread_diagnostic_v1', 'cr12_root_link_sleep_state_diagnostic_v1', 'cr12_task_station_sleep_off_intervention_v1', 'cr12_task_station_arm_positioning_v1', 'cr12_task_station_hold_camera_v1','cr12_task_station_lifecycle_m1n1_v1','cr12_task_station_lifecycle_m1n2_v1','cr12_task_station_lifecycle_m2n4_baseline_v1','cr12_task_station_lifecycle_m2n4_shared_eval_v1','cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2','cr12_task_station_lifecycle_m2n4_integrated_demo_v1'):
        result['cr12_mounted_motion']=((result.get('transfer_validation') or {}).get(
            'planar_motion_status', 'NOT_ESTABLISHED'))
        result['motion_qualification']=False
        result['postprocess_s']=time.monotonic()-postprocess_started
        result['postprocess_timing_scope']='after owned cleanup/held-handle exit facts; excludes final supervisor JSON/ledger write'
        result['postprocess_started_owned_remainder']=list(result['remaining_owned_pids'])
    result['supervisor_exit_code'] = 0 if result['passed'] else 1
    if persistence is None:owned.exclusive_json(attempt/'supervisor_result.json', result)
    else:persistence.final_summary(result)
    if result['process_created'] or (RECOVERY_MODE and 'ledger_common' in locals()):
        completed_row = dict(ledger_common, event='completed',
            supervisor_sha256=owned.sha(attempt/'supervisor_result.json'),
            supervisor_exit_code=result['supervisor_exit_code'], qualified_case=result['qualified_case'])
        if RECOVERY_MODE:
            completed_row.update(elapsed_seconds=result['elapsed_seconds'], process_created=result['process_created'],
                milestone_state=result['milestone_state'], milestone_stop_required=result['milestone_stop_required'],
                cumulative_tree_s=result['cumulative_tree_s'], remaining_app_slots=result['remaining_app_slots'])
        if capture_supported():
            completed_row.update(attempt_output_bytes_final=attempt_output_bytes(attempt),
                native_diagnostic_apps_consumed=int(frozen['run_role'] == 'DIAG_NATIVE'))
        if FABRIC_MODE:
            completed_row.update(diagnostic_initialization_pass=result['diagnostic_initialization_pass'],
                fabric_on_match_consumed=int(frozen['run_role'] == fabric.ON_MATCH))
        if EXEC_MODE:
            completed_row.update(advance_allowed=result['advance_allowed'],init_qualification=result['init_qualification'],
                target_pose_protocol_qualification=result['target_pose_protocol_qualification'],
                attempt_output_bytes_final=attempt_output_bytes(attempt))
        append_ledger(completed_row)
    print(json.dumps({k: result[k] for k in ('case_id', 'classification', 'entry_classification',
        'total_physics', 'elapsed_seconds', 'process_exit_pass', 'candidate_stop_required',
        'forced_termination_any')}), flush=True)
    return result['supervisor_exit_code']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', type=int, required=True)
    parser.add_argument('--recovery-milestone', action='store_true')
    parser.add_argument('--native-recovery-milestone', action='store_true')
    parser.add_argument('--fabric-intervention-milestone', action='store_true')
    parser.add_argument('--fabric-off-execution-milestone', action='store_true')
    parser.add_argument('--sequential-legacy-milestone', action='store_true')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--prepare', action='store_true')
    action.add_argument('--reconcile', action='store_true')
    parser.add_argument('--preflight-input', type=Path)
    args = parser.parse_args()
    if sum((args.native_recovery_milestone,args.recovery_milestone,args.fabric_intervention_milestone,args.fabric_off_execution_milestone,args.sequential_legacy_milestone)) > 1:
        parser.error('Select only one explicitly authorized milestone')
    if args.sequential_legacy_milestone:
        configure_sequential_legacy()
    elif args.fabric_off_execution_milestone:
        configure_fabric_off_execution()
    elif args.fabric_intervention_milestone:
        configure_fabric_intervention_milestone()
    elif args.native_recovery_milestone:
        configure_native_recovery_milestone()
    elif args.recovery_milestone:
        configure_recovery_milestone()
    attempt_path(args.attempt)
    if (os.name != 'nt' or Path.cwd().resolve() != ROOT
            or Path(sys.executable).resolve() != (owned.ENV_PREFIX/'python.exe').resolve() or sys.flags.utf8_mode != 1):
        raise RuntimeError('Fixed Windows environment, cwd and UTF8 required')
    if args.prepare:
        if args.preflight_input is None: parser.error('--prepare requires --preflight-input')
        prepare_attempt(args.attempt, owned.read_json(args.preflight_input))
        print(json.dumps(dict(prepared=True, attempt=args.attempt, process_created=False)))
        return 0
    if args.preflight_input is not None: parser.error('--preflight-input belongs only to --prepare')
    if args.reconcile:
        value = reconcile_attempt(args.attempt)
        print(json.dumps(value, allow_nan=False))
        return 0 if (value['advance_allowed'] if EXEC_MODE else value['qualified']) else 1
    return supervise(args.attempt)


if __name__ == '__main__':
    raise SystemExit(main())


"""Bounded source Poisson reference. Import is stdlib-only; root supervisor launches.

The installed source class is loaded only inside the charged App. No Lab physics
context, alternate scene, CUDA warmup, target math substitute or runtime fallback.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import threading
import time
import traceback

import run_cr12_carrier_target_capability_probe as recording
import _cr12_fabric_intervention_contract as fabric
import _cr12_fabric_off_execution_contract as off_execution
import _cr12_sequential_legacy_contract as sequential

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT/'logs/scan_assignment/20261012_cr12_carrier_poisson_reference'
I = Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim')
POISSON = I/'extsPhysics/omni.physx.internal/omni/physxinternal/scripts/internalScenes/DeformableBodyPoissonDemo.py'
CANDIDATE = 'source_poisson_r1_conditional_torch_d1_v1'
LIMITS = dict(apps=3, constructor_s=180, owned_tree_s=600, closing_s=60,
              stage_updates=120, stage_s=120, playing_updates=60, playing_s=30,
              init_physics=4, measurement_intervals=5, drain_physics=4,
              total_physics=13, target_calls=3, protocol_callbacks=6, play_generations=1,
              lab_reset_calls=0, explicit_simulate_fetch_render_calls=0)
RECOVERY_OUTPUT = ROOT/'logs/scan_assignment/20261013_cr12_reference_recovery'
RECOVERY_CANDIDATE = 'source_poisson_recovery_milestone_v1'
RECOVERY_LIMITS = dict(LIMITS, apps=6, cumulative_tree_s=3600)
NATIVE_OUTPUT = ROOT/'logs/scan_assignment/20261013_cr12_native_reference_recovery'
NATIVE_CANDIDATE = 'source_poisson_native_initialization_recovery_v1'
NATIVE_LIMITS = dict(RECOVERY_LIMITS, cumulative_tree_s=7200, diag_apps=3,
    diag_constructor_s=600, diag_owned_tree_s=1800, diag_closing_s=120,
    diag_stage_s=600, diag_playing_s=300, diag_total_physics=16,
    capture_attempt_bytes=536870912, capture_total_bytes=1073741824)
RECOVERY_EXECUTION_CONDITIONS = dict(
    source_loader='installed_file_original_class_and_manager_empty_stage',
    stopped_readiness='cooking_streaming_two_zero_updates_paced_250ms_v2',
    early_errors='logger_before_extensions_and_physx_error_events_v1',
    public_observer_order=0, physics_contract='original_poisson_60hz_async_complete_scene',
    cuda_launch_blocking=False,
    viewport_startup='deferred_until_main_window_ready_v1')
VIEWPORT_DEFER_KEY = '/exts/omni.kit.viewport.window/startup/disableWindowOnLoad'
VIEWPORT_DEFER_TOKEN = '--'+VIEWPORT_DEFER_KEY+'=true'
COMPARISON = dict(position_stage_cm_abs=1e-4, rotation_rad_abs=1e-6,
                  parameter_abs=1e-6, parameter_rel=1e-6, clock_abs_s=1e-12)


class ReferenceConfigurationError(RuntimeError):
    category = 'REFERENCE_CONFIGURATION_NOT_ESTABLISHED'


class ReferenceBudgetError(RuntimeError):
    category = 'BUDGET_OR_CLOSEOUT_FAILURE'


def execution_enabled(args):
    return (getattr(args, 'fabric_off_execution_milestone', False)
            or getattr(args, 'sequential_legacy_milestone', False))


def execution_contract(args):
    return sequential if getattr(args, 'sequential_legacy_milestone', False) else off_execution


def active_limits(recorder):
    """Only native diagnostic wall time changes; formal/default bounds are stable."""
    if recorder.result.get('sequential_legacy_milestone'):
        return sequential.limits(recorder.result['case_id'])
    if recorder.result.get('fabric_off_execution_milestone'):
        return off_execution.limits(recorder.result['case_id'])
    if recorder.result.get('fabric_intervention_milestone'):
        return fabric.LIMITS
    if recorder.result.get('native_recovery_milestone') and recorder.result.get('run_role') == 'DIAG_NATIVE':
        return dict(LIMITS, constructor_s=600, owned_tree_s=1800, closing_s=120,
                    stage_s=600, playing_s=300)
    return LIMITS


def native_capture_witness(recorder, phase):
    """Inspect already loaded modules. Never load nvcuda or call a CUDA API."""
    if recorder.result.get('fabric_off_execution_milestone') or recorder.result.get('sequential_legacy_milestone'):
        return
    if not (recorder.result.get('native_recovery_milestone') or recorder.result.get('fabric_intervention_milestone')):
        return
    row = dict(event='native_capture_witness', phase=phase, pid=os.getpid(),
        parent_pid=os.getppid(), native_thread_id=threading.get_native_id(), executable=sys.executable, unix_seconds=time.time(),
        monotonic_seconds=time.monotonic(), cuda_log_file=os.environ.get('CUDA_LOG_FILE', 'UNSET'),
        cuda_launch_blocking=os.environ.get('CUDA_LAUNCH_BLOCKING', 'UNSET'), modules={})
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel.GetModuleHandleW.restype = wintypes.HMODULE
        kernel.GetModuleFileNameW.argtypes = [wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
        kernel.GetModuleFileNameW.restype = wintypes.DWORD
        for name in ('nvcuda.dll', 'PhysXGpu_64.dll', 'PhysX_64.dll', 'omni.physx.plugin.dll'):
            handle = kernel.GetModuleHandleW(name)
            if handle:
                buffer = ctypes.create_unicode_buffer(32768)
                length = kernel.GetModuleFileNameW(handle, buffer, len(buffer))
                row['modules'][name] = buffer.value if 0 < length < len(buffer) else 'PATH_UNKNOWN'
            else:
                row['modules'][name] = 'NOT_LOADED_AT_SAMPLE'
    recorder.row(row)


def native_capture_check(recorder, resources):
    """Bounded text inspection only; no context creation, synchronization or recovery."""
    if recorder.result.get('fabric_off_execution_milestone') or recorder.result.get('sequential_legacy_milestone'):
        execution_instrumentation_state(recorder, resources)
        return
    fabric_capture = (recorder.result.get('fabric_intervention_milestone')
                      and fabric.is_capture_role(recorder.result.get('run_role')))
    if not ((recorder.result.get('native_recovery_milestone')
            and recorder.result.get('run_role') == 'DIAG_NATIVE') or fabric_capture):
        return
    if (recorder.result.get('first_driver_fatal_observed') or recorder.result.get('first_driver_error_observed')
            or recorder.result.get('native_capture_stop')):
        raise ReferenceConfigurationError('Latched native capture failure forbids further execution')
    supplement = resources.get('native_supplement')
    if supplement is not None:
        supplement.check()
    stop = recorder.output/'capture_stop_request.json'
    if stop.exists():
        request = json.loads(stop.read_text(encoding='utf-8'))
        recorder.result.setdefault('native_capture_stop', request)
        raise ReferenceConfigurationError('Native capture requested stop: '+str(request.get('reason')))
    path = recorder.output/'capture/cuda_driver.log'
    if path.exists():
        with path.open('rb') as stream:
            stream.seek(resources.get('capture_read_offset', 0))
            data = stream.read(1024*1024)
            resources['capture_read_offset'] = stream.tell()
        text = resources.get('capture_partial_line', '')+data.decode('utf-8', errors='replace')
        lines = text.split('\n')
        resources['capture_partial_line'] = lines.pop()
        for line in lines:
            relevant_return = re.search(r'Returning\s+([1-9]\d*)\s*\([^)]*\)\s+from\s+(cuMemFreeHost|cuMemcpyDtoH\w*)', line)
            fatal = re.search(r'Returning\s+(700|710|719)\s*\(', line)
            if fatal or (fabric_capture and relevant_return):
                first = dict(line=line, observed_unix_seconds=time.time(),
                             phase=resources.get('construction_phase', 'UNKNOWN'))
                recorder.result.setdefault('first_driver_fatal_observed' if fatal else 'first_driver_error_observed', first)
                recorder.save()
                raise ReferenceConfigurationError('Relevant CUDA driver error return: '+line)


def start_native_supplement(values, output, recorder, resources):
    """Frozen official CUPTI subscription before AppLauncher/Kit imports, DIAG only."""
    if '--fabric-off-execution-milestone' in values or '--sequential-legacy-milestone' in values:
        early_execution_preflight(values, output, recorder, resources)
        return
    fabric_mode = '--fabric-intervention-milestone' in values
    if '--native-recovery-milestone' not in values and not fabric_mode:
        return
    if fabric_mode and ('--native-recovery-milestone' in values or '--recovery-milestone' in values):
        raise ValueError('Independent Fabric profile cannot stack historical milestone flags')
    frozen = json.loads((output/'preflight.json').read_text(encoding='utf-8'))
    supplement = (frozen.get('capture_plan') or {}).get('supplement')
    if supplement is None:
        return
    role = frozen.get('run_role')
    expected_candidate = fabric.CANDIDATE if fabric_mode else NATIVE_CANDIDATE
    expected_output = fabric.OUTPUT if fabric_mode else NATIVE_OUTPUT
    expected_limits = fabric.LIMITS if fabric_mode else NATIVE_LIMITS
    eligible_role = role in fabric.CAPTURE_ROLES if fabric_mode else role == 'DIAG_NATIVE'
    if (frozen.get('candidate') != expected_candidate or not eligible_role
            or values[values.index('--run-role')+1] != role
            or Path(values[values.index('--preflight')+1]).resolve() != output/'preflight.json'
            or output.parent != expected_output or frozen.get('limits') != expected_limits
            or frozen.get('execution_conditions', {}).get('native_supplement') != 'cupti_driver_callbacks_v1'
            or os.environ.get('CUDA_LAUNCH_BLOCKING') not in (None, '', '0')
            or Path(os.environ.get('CUDA_LOG_FILE', '')).resolve() != output/'capture/cuda_driver.log'):
        raise ValueError('Early CUPTI capture requires the exact native diagnostic process contract')
    helper = 'scripts/environments/_cr12_cupti_callback_capture.py'
    if frozen.get('direct_input_sha256', {}).get(helper) != hashlib.sha256((ROOT/helper).read_bytes()).hexdigest():
        raise ValueError('CUPTI adapter was not frozen as a direct runtime input')
    plan = frozen['capture_plan']
    path = ROOT/plan['plan_path']
    if hashlib.sha256(path.read_bytes()).hexdigest() != plan['plan_sha256']:
        raise ValueError('Supplement capture plan changed before target initialization')
    recorder.result.update(candidate=expected_candidate, run_role=role,
        native_supplement=dict(tool=supplement['tool'], coverage='before AppLauncher import through before app.close'))
    recorder.save()
    from _cr12_cupti_callback_capture import start_capture
    resources['native_supplement'] = start_capture(output, supplement)
    resources['native_supplement'].phase('entry_before_app_launcher_import')
    recorder.row(dict(event='native_supplement_started', tool=supplement['tool'], pid=os.getpid(),
                      unix_seconds=time.time()))


def execution_instrumentation_state(recorder, resources=None):
    """Witness Python module/resource presence without importing or loading a tool."""
    loaded = '_cr12_cupti_callback_capture' in sys.modules
    resource_present = (resources or {}).get('native_supplement') is not None
    state = dict(project_native_capture_adapter_loaded=loaded,
        project_native_capture_resource_present=resource_present,
        project_cupti_registration=False if not loaded and not resource_present else 'UNKNOWN_PROJECT_CAPTURE_PRESENT')
    changed = any(recorder.result.get(key) != value for key, value in state.items())
    recorder.result.update(state)
    if (loaded or resource_present) and not recorder.result.get('project_capture_violation_observed'):
        recorder.result['project_capture_violation_observed'] = dict(state)
        changed = True
    # Stable clean checks introduce no file I/O inside a native getter window.
    if changed:
        recorder.save()
    if loaded or resource_present or recorder.result.get('project_capture_violation_observed'):
        raise ReferenceConfigurationError('Uninstrumented execution found the project capture module or resource')


def early_execution_preflight(values, output, recorder, resources=None):
    """Reject project native instrumentation before importing the App launcher."""
    sequential_mode = '--sequential-legacy-milestone' in values
    contract = sequential if sequential_mode else off_execution
    if (sequential_mode and '--fabric-off-execution-milestone' in values) or any(flag in values for flag in ('--native-recovery-milestone', '--recovery-milestone',
            '--fabric-intervention-milestone', '--full-extension-shutdown')):
        raise ValueError('Fabric-off execution cannot stack historical or shutdown-variant flags')
    case = contract.require_case(values[values.index('--case-id')+1])
    role = values[values.index('--run-role')+1]
    frozen = json.loads((output/'preflight.json').read_text(encoding='utf-8'))
    if (role != case or frozen.get('case_id') != case or frozen.get('run_role') != case
            or frozen.get('candidate') != contract.CANDIDATE
            or frozen.get('profile') != contract.profile_manifest()
            or frozen.get('limits') != contract.limits(case)
            or output.parent != contract.OUTPUT
            or Path(values[values.index('--preflight')+1]).resolve() != output/'preflight.json'):
        raise ValueError('Early execution identity differs from its independent frozen contract')
    reject_execution_instrumentation(frozen, values)
    recorder.result.update(candidate=contract.CANDIDATE, run_role=case,
        fabric_off_execution_milestone=not sequential_mode, source_case_id='R1',
        original_r1_qualification=False, original_d1_qualification=False,
        project_native_capture='NOT_APPLICABLE',
        external_native_injection='UNKNOWN_NOT_AUDITED',
        uninstrumented_environment={key: 'UNSET' for key in off_execution.DIAGNOSTIC_ENV_KEYS})
    if sequential_mode:
        recorder.result.update(sequential_legacy_milestone=True,
            sequential_contract=sequential.observation_contract())
    execution_instrumentation_state(recorder, resources)


def reject_execution_instrumentation(frozen, values):
    forbidden = ('capture_plan', 'native_supplement', 'diagnostic_environment',
                 'diagnostic_contract', 'closeout_recovery', 'r1_reference', 'r1_attempt', 'capture_reference')
    if any(key in frozen for key in forbidden):
        raise ValueError('Independent execution cannot inherit diagnostic tools or old qualification fields')
    if any(key in os.environ for key in off_execution.DIAGNOSTIC_ENV_KEYS):
        raise ValueError('Diagnostic environment must be removed before the target starts')
    if any(any(word in str(value).lower() for word in
               ('cupti', 'cuda_log_file', 'cuda_launch_blocking', '--profiler', '--/app/fastshutdown'))
           for value in values):
        raise ValueError('Uninstrumented execution received diagnostic or shutdown override arguments')


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix+'.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        json.dump(recording.detached(value), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, path)


class Recorder(recording.Recorder):
    def __init__(self, output, case_id):
        self.output = Path(output)
        self.path = self.output/'result.json'
        if self.path.exists():
            raise FileExistsError(self.path)
        self.trace = (self.output/'entry_trace.jsonl').open('x', encoding='utf-8')
        self.lock = threading.RLock()
        self.result = dict(candidate=CANDIDATE, case_id=case_id, status='RUNNING',
            classification='NOT_RUN', failures=[], secondary_failures=[], native_errors=[],
            probe_evidence_complete=False, simulation_stop_requested=False,
            simulation_stop_returned='NOT_OBSERVED', simulation_stopped_event_observed=False,
            app_close_started=False, app_close_returned='NOT_OBSERVED',
            post_close_clock_evidence='UNKNOWN', source_cleanup='NOT_OBSERVED',
            stage_outer_updates=0, playing_outer_updates=0, closing_outer_updates=0,
            render_event_count='UNKNOWN', explicit_simulate_fetch_render_calls=0,
            lab_reset_calls=0, no_cr12=True, no_mount=True, business_transitions=0,
            target_attempts=0, pre_app_cuda_numeric_warmup='OMITTED', output_complete=False)
        self.save()


def check_semantic_match(expected, actual, path='semantic'):
    """Predeclared cross-process comparison, excluding identities at construction."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        if set(expected) != set(actual):
            raise ReferenceConfigurationError(path+': keys differ')
        for key in expected:
            check_semantic_match(expected[key], actual[key], path+'.'+key)
    elif isinstance(expected, (list, tuple)) and isinstance(actual, (list, tuple)):
        if len(expected) != len(actual):
            raise ReferenceConfigurationError(path+': length differs')
        for index, (left, right) in enumerate(zip(expected, actual)):
            check_semantic_match(left, right, path+'.'+str(index))
    elif type(expected) in (int, float) and type(actual) in (int, float):
        if not math.isfinite(actual) or not math.isclose(expected, actual,
                abs_tol=COMPARISON['parameter_abs'], rel_tol=COMPARISON['parameter_rel']):
            raise ReferenceConfigurationError(path+': numeric value differs')
    elif type(expected) is not type(actual) or expected != actual:
        raise ReferenceConfigurationError(path+': value/type differs')


def validate_arguments(args):
    execution_mode = execution_enabled(args)
    contract = execution_contract(args)
    if (args.case_id not in (contract.CASES if execution_mode else ('R1', 'D1')) or args.device != 'cpu' or args.headless
            or not args.enable_cameras or args.livestream not in (-1, 0)
            or getattr(args, 'xr', False) or getattr(args, 'distributed', False)):
        raise ValueError('Reference requires GUI/D3D12/GPU0 and CPU tensor frontend')
    if sys.flags.utf8_mode != 1:
        raise ValueError('UTF8 mode is required')
    if any(os.environ.get(k) not in (None, '', '0') for k in ('HEADLESS', 'LIVESTREAM', 'XR')):
        raise ValueError('Environment changes GUI mode')
    if os.environ.get('ENABLE_CAMERAS') not in (None, '', '1'):
        raise ValueError('Environment changes extension mode')
    args.output_dir = args.output_dir.resolve(strict=True)
    native = getattr(args, 'native_recovery_milestone', False)
    fabric_mode = getattr(args, 'fabric_intervention_milestone', False)
    if getattr(args, 'sequential_legacy_milestone', False) and getattr(args, 'fabric_off_execution_milestone', False):
        raise ValueError('Sequential legacy has an independent profile and cannot stack the old execution flag')
    if execution_mode and (native or fabric_mode or getattr(args, 'recovery_milestone', False)):
        raise ValueError('Fabric-off execution cannot stack historical milestone flags')
    if getattr(args, 'full_extension_shutdown', False) and not fabric_mode:
        raise ValueError('Full extension shutdown recovery is independent Fabric task only')
    if fabric_mode and (native or getattr(args, 'recovery_milestone', False)):
        raise ValueError('Independent Fabric profile cannot stack historical milestone flags')
    milestone = getattr(args, 'recovery_milestone', False) or native or fabric_mode or execution_mode
    args.recovery_milestone = milestone
    role = getattr(args, 'run_role', None) or args.case_id
    diagnostic_role = 'DIAG_NATIVE' if native else 'DIAG'
    if execution_mode:
        if contract.require_case(role) != args.case_id:
            raise ValueError('Execution role must equal its independent case')
    elif fabric_mode:
        fabric.require_role(role)
        if args.case_id != 'R1':
            raise ValueError('Fabric initialization uses original NumPy and cannot run D1')
    elif (role not in (diagnostic_role, 'R1', 'D1') or (role == diagnostic_role and (not milestone or args.case_id != 'R1'))
            or (role != diagnostic_role and role != args.case_id)):
        raise ValueError('Run role must match its scientific case; DIAG is separately qualified')
    args.run_role = role
    output_root = contract.OUTPUT if execution_mode else fabric.OUTPUT if fabric_mode else NATIVE_OUTPUT if native else RECOVERY_OUTPUT if milestone else OUTPUT
    if args.output_dir.parent != output_root or args.output_dir.name not in tuple(
            f'attempt_{i:02d}' for i in range(1, (5 if execution_mode or fabric_mode else 7 if milestone else 4))):
        raise ValueError('Expected a supervisor-prepared independent reference attempt')
    args.preflight = args.preflight.resolve(strict=True)
    if args.preflight != args.output_dir/'preflight.json':
        raise ValueError('Preflight must belong to this attempt')
    private = args.output_dir/'private_config/user.config.json'
    tokens = [s for s in args.kit_args.split() if s.startswith('--/app/userConfigPath=')]
    if len(tokens) != 1 or Path(tokens[0].split('=', 1)[1]).resolve(strict=True) != private:
        raise ValueError('One prepared task-private user config is required')
    args.private_user_config = str(private)
    if not args.mobile_startup_diagnostics:
        raise ValueError('Existing startup diagnostics are required')


def validate_fabric_frozen(args, frozen):
    role = fabric.require_role(args.run_role)
    expected_closeout = fabric.closeout_contract() if getattr(args, 'full_extension_shutdown', False) else None
    if frozen.get('closeout_recovery') != expected_closeout:
        raise ValueError('Explicit shutdown variant differs from frozen closeout recovery')
    if (frozen.get('profile') != fabric.profile_manifest()
            or frozen.get('fabric_contract') != fabric.fabric_contract(role)
            or frozen.get('diagnostic_contract') is not None
            or frozen.get('diagnostic_environment') or frozen.get('r1_reference') or frozen.get('r1_attempt')):
        raise ValueError('Fabric profile must freeze its independent zero-target initialization contract')
    capture = frozen.get('capture_plan')
    if not fabric.is_capture_role(role):
        if capture or os.environ.get('CUDA_LOG_FILE') not in (None, ''):
            raise ValueError('Uninstrumented Fabric confirmation must remove native tools and driver environment')
    else:
        if (not capture or capture.get('tool') != 'cuda_driver_error_log'
                or capture.get('output') != 'capture/cuda_driver.log'
                or any(capture.get(k) is not False for k in ('external_tool_process', 'automatic_replay', 'cuda_launch_blocking'))):
            raise ValueError('Fabric capture must preserve the verified driver observation conditions')
        expected = dict(tool='cupti_driver_callbacks_v1',
            library_path='C:/isaacenvs/isaac45_harl/Lib/site-packages/torch/lib/cupti64_2023.1.1.dll',
            library_sha256='26fcbaa723970aaa75a0a48b1f4707af405c2558015ea29009ee96bd54661e2f',
            file_version='2023.1.1.0', expected_api_version=18, output='capture/cupti_driver.jsonl',
            max_bytes=134217728, stack_frames=48, ring_events=256)
        if capture.get('supplement') != expected:
            raise ValueError('Fabric capture must preserve the verified bounded CUPTI conditions')
        if Path(os.environ.get('CUDA_LOG_FILE', '')).resolve() != args.output_dir/'capture/cuda_driver.log':
            raise ValueError('Driver log must belong to the actual Fabric target process')
        for name, digest in ((capture['driver_path'], capture['driver_sha256']),
                             (capture['plan_path'], capture['plan_sha256']),
                             (expected['library_path'], expected['library_sha256'])):
            path = Path(name)
            if not path.is_absolute(): path = ROOT/path
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError('Fabric capture input changed: '+name)
    historical = frozen.get('historical_fabric_on') or {}
    expected_path = 'logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
    if (historical.get('result_path') != expected_path
            or hashlib.sha256((ROOT/expected_path).read_bytes()).hexdigest() != historical.get('result_sha256')):
        raise ValueError('Historical Fabric-on comparison evidence changed or is missing')


def validate_execution_frozen(args, frozen):
    from _cr12_role_aware_closeout import validate_policy
    contract = execution_contract(args)
    case = contract.require_case(args.case_id)
    reject_execution_instrumentation(frozen, [args.kit_args])
    if (args.run_role != case or frozen.get('profile') != contract.profile_manifest()
            or frozen.get('fabric_contract') != contract.fabric_contract(case)):
        raise ValueError('Independent execution profile or precise Fabric-off contract differs')
    validate_policy(frozen.get('closeout_policy'), frozen.get('helper_images'))
    historical = frozen.get('historical_fabric_on') or {}
    expected_path = 'logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/result.json'
    if (historical.get('result_path') != expected_path
            or hashlib.sha256((ROOT/expected_path).read_bytes()).hexdigest() != historical.get('result_sha256')):
        raise ValueError('Frozen original complete-scene comparison evidence differs')
    if getattr(args, 'sequential_legacy_milestone', False):
        if (frozen.get('sequential_contract') != sequential.observation_contract()
                or any(key in frozen for key in ('init_attempt', 'init_reference', 'closeout_recovery_audit'))):
            raise ValueError('Sequential execution requires its new observation contract and explicit historical reference')
        sequential.validate_initialization_compatibility(frozen)
        return
    if case == off_execution.INIT:
        if 'init_attempt' in frozen or 'init_reference' in frozen:
            raise ValueError('Fresh initialization cannot inherit a prior qualification')
        return
    index = frozen.get('init_attempt')
    if type(index) is not int or not 1 <= index < frozen.get('attempt_index', 0):
        raise ValueError('Target case requires an earlier initialization in this milestone')
    directory = off_execution.OUTPUT/f'attempt_{index:02d}'
    reference = {key: hashlib.sha256((directory/name).read_bytes()).hexdigest()
                 for key, name in (('result_sha256','result.json'),
                    ('supervisor_result_sha256','supervisor_result.json'),
                    ('probe_trace_sha256','probe_trace.jsonl'))}
    if frozen.get('init_reference') != reference:
        raise ValueError('Current initialization qualification reference differs')
    result = json.loads((directory/'result.json').read_text(encoding='utf-8'))
    outer = json.loads((directory/'supervisor_result.json').read_text(encoding='utf-8'))
    if (result.get('candidate') != off_execution.CANDIDATE or result.get('case_id') != off_execution.INIT
            or result.get('run_role') != off_execution.INIT or result.get('target_attempts') != 0
            or result.get('runtime', {}).get('initialization_boundary_reached') is not True
            or result.get('runtime', {}).get('source_calls') != dict(create=1, tensor_start=1, target=0)
            or result.get('project_native_capture') != 'NOT_APPLICABLE'
            or result.get('project_cupti_registration') is not False
            or outer.get('candidate') != off_execution.CANDIDATE or outer.get('case_id') != off_execution.INIT
            or outer.get('advance_allowed') is not True or outer.get('init_qualification') is not True):
        raise ValueError('Only this milestone qualified uninstrumented initialization can unlock targets')


def validate_frozen(args):
    from _cr12_policy_startup_recovery import validate_manifest, validate_entry_tokens
    frozen = json.loads(args.preflight.read_text(encoding='utf-8'))
    native = getattr(args, 'native_recovery_milestone', False)
    fabric_mode = getattr(args, 'fabric_intervention_milestone', False)
    execution_mode = execution_enabled(args)
    contract = execution_contract(args)
    milestone = getattr(args, 'recovery_milestone', False) or native or fabric_mode or execution_mode
    candidate = contract.CANDIDATE if execution_mode else fabric.CANDIDATE if fabric_mode else NATIVE_CANDIDATE if native else RECOVERY_CANDIDATE if milestone else CANDIDATE
    limits = contract.limits(args.case_id) if execution_mode else fabric.LIMITS if fabric_mode else NATIVE_LIMITS if native else RECOVERY_LIMITS if milestone else LIMITS
    if (frozen.get('candidate') != candidate or frozen.get('case_id') != args.case_id
            or frozen.get('cpu_checks_passed') is not True or frozen.get('limits') != limits
            or frozen.get('comparison') != COMPARISON):
        raise ValueError('Reference preflight identity, CPU or frozen contracts differ')
    if milestone:
        expected_conditions = dict(RECOVERY_EXECUTION_CONDITIONS)
        diagnostic_env = frozen.get('diagnostic_environment') or {}
        if execution_mode:
            validate_execution_frozen(args, frozen)
            expected_conditions = contract.execution_conditions(RECOVERY_EXECUTION_CONDITIONS)
        if fabric_mode:
            validate_fabric_frozen(args, frozen)
            expected_conditions = fabric.execution_conditions(RECOVERY_EXECUTION_CONDITIONS, args.run_role,
                full_extension_shutdown=getattr(args, 'full_extension_shutdown', False))
        if native:
            if diagnostic_env:
                raise ValueError('Native capture cannot stack CUDA_LAUNCH_BLOCKING')
            is_diag = args.run_role == 'DIAG_NATIVE'
            expected_conditions['native_capture'] = 'cuda_driver_error_log' if is_diag else 'none'
            capture = frozen.get('capture_plan')
            supplement = (capture or {}).get('supplement')
            if supplement is not None:
                if not is_diag or supplement.get('tool') != 'cupti_driver_callbacks_v1':
                    raise ValueError('CUPTI supplement is native diagnostic only')
                expected_conditions['native_supplement'] = 'cupti_driver_callbacks_v1'
                if hashlib.sha256(Path(supplement['library_path']).read_bytes()).hexdigest() != supplement['library_sha256']:
                    raise ValueError('CUPTI installed library bytes changed')
            if is_diag:
                if (not capture or capture.get('tool') != 'cuda_driver_error_log'
                        or capture.get('output') != 'capture/cuda_driver.log'
                        or capture.get('external_tool_process') is not False
                        or capture.get('automatic_replay') is not False
                        or capture.get('cuda_launch_blocking') is not False):
                    raise ValueError('Missing supported in-target native capture plan')
                expected_log = args.output_dir/'capture/cuda_driver.log'
                if Path(os.environ.get('CUDA_LOG_FILE', '')).resolve() != expected_log:
                    raise ValueError('CUDA_LOG_FILE must point to this actual target attempt')
                for name, digest in ((capture['driver_path'], capture['driver_sha256']),
                                     (capture['plan_path'], capture['plan_sha256'])):
                    path = Path(name)
                    if not path.is_absolute(): path = ROOT/path
                    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                        raise ValueError('Native capture input changed: '+name)
                if frozen.get('diagnostic_contract') != dict(endpoint='first_play', play=True, physics_cap=5, target_calls=0):
                    raise ValueError('Native diagnostic requires the reviewed five-event no-target prefix')
            elif capture or os.environ.get('CUDA_LOG_FILE') not in (None, ''):
                raise ValueError('Formal reference must remove native capture')
        if diagnostic_env:
            if args.run_role != 'DIAG' or diagnostic_env != {'CUDA_LAUNCH_BLOCKING': '1'}:
                raise ValueError('Only DIAG may use the specific child-local CUDA debugging environment')
            expected_conditions['cuda_launch_blocking'] = True
        if (frozen.get('run_role') != args.run_role
                or frozen.get('execution_conditions') != expected_conditions):
            raise ValueError('Missing explicit milestone role or execution conditions')
        if os.environ.get('CUDA_LAUNCH_BLOCKING') not in (
                ('1',) if diagnostic_env else (None, '', '0')):
            raise ValueError('Actual CUDA debugging environment differs from frozen role')
        viewport_tokens = [v for v in args.kit_args.split() if v.startswith('--'+VIEWPORT_DEFER_KEY+'=')]
        if viewport_tokens != [VIEWPORT_DEFER_TOKEN]:
            raise ValueError('Exactly one deferred viewport startup argument is required')
        if args.run_role == 'DIAG':
            diag = frozen.get('diagnostic_contract') or {}
            if (diag.get('endpoint') not in ('source_create', 'first_play')
                    or diag.get('play') is not (diag.get('endpoint') == 'first_play')
                    or type(diag.get('physics_cap')) is not int or not 0 <= diag['physics_cap'] <= 13
                    or (diag.get('play') and diag['physics_cap'] < 1)
                    or (not diag.get('play') and diag['physics_cap'] != 0)
                    or diag.get('target_calls') != 0):
                raise ValueError('DIAG requires a frozen smaller no-target endpoint')
    required = {'scripts/environments/run_cr12_carrier_poisson_reference.py',
                'scripts/environments/_cr12_carrier_reference_runtime.py',
                'scripts/environments/supervise_cr12_carrier_poisson_reference.py',
                'scripts/environments/run_cr12_carrier_target_capability_probe.py',
                'scripts/environments/_cr12_mobile_startup_diagnostics.py',
                'scripts/environments/_cr12_policy_startup_recovery.py',
                'scripts/environments/_windows_runtime_startup.py'}
    if execution_mode:
        required |= {'scripts/environments/_cr12_fabric_off_execution_contract.py',
                     'scripts/environments/_cr12_role_aware_closeout.py',
                     'scripts/environments/_cr12_fabric_intervention_contract.py',
                     'scripts/environments/_cr12_fabric_intervention.py',
                     'scripts/environments/_cr12_fabric_initialization.py',
                     'scripts/environments/_cr12_fabric_off_target_runtime.py'}
    if getattr(args, 'sequential_legacy_milestone', False):
        required |= {'scripts/environments/_cr12_sequential_legacy_contract.py',
                     'scripts/environments/_cr12_sequential_legacy_runtime.py'}
    if fabric_mode:
        required |= {'scripts/environments/_cr12_fabric_intervention_contract.py',
                     'scripts/environments/_cr12_fabric_intervention.py',
                     'scripts/environments/_cr12_fabric_initialization.py'}
        if fabric.is_capture_role(args.run_role):
            required.add('scripts/environments/_cr12_cupti_callback_capture.py')
    if not required <= set(frozen['direct_input_sha256']):
        raise ValueError('Missing direct reference dependencies')
    source_required = (POISSON,
        I/'extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py',
        I/'extsPhysics/omni.physx.demos/omni/physxdemos/__init__.py',
        I/'extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda')
    installed_paths = {Path(p).resolve() for p in frozen['installed_source_sha256']}
    if not all(p.resolve() in installed_paths for p in source_required):
        raise ValueError('Missing original demo/base/loader/resource frozen sources')
    for group in ('direct_input_sha256', 'installed_source_sha256', 'cpu_evidence_sha256'):
        if type(frozen[group]) is not dict or not frozen[group]:
            raise ValueError('Missing frozen group: '+group)
        for name, expected in frozen[group].items():
            path = Path(name)
            if not path.is_absolute(): path = ROOT/path
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError('Frozen input changed: '+name)
    validate_manifest(frozen['startup_recovery']); validate_entry_tokens(args, frozen)
    if args.case_id == 'D1' and not frozen.get('r1_reference'):
        raise ValueError('D1 requires frozen qualified R1 evidence')
    return frozen


def load_source_class():
    """Called after App startup, avoiding the unrelated internal demo registry."""
    spec = importlib.util.spec_from_file_location('_cr12_installed_poisson_source', POISSON)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.DeformableBodyPoissonDemo


def apply_source_settings(demo, settings):
    result = {}
    for key, value in demo.kit_settings.items():
        before = settings.get(key)
        settings.set(key, value)
        after = settings.get(key)
        result[key] = dict(before=before, requested=value, observed=after)
        if type(after) is not type(value) or after != value:
            raise ReferenceConfigurationError('Source Kit setting did not apply: '+key)
    return result


def stage_marker(recorder, resources, name, settings=None):
    """Read-only construction witnesses; no updates or native simulation calls."""
    if not recorder.result.get('recovery_milestone'):
        return
    resources['construction_phase'] = name
    if resources.get('native_supplement') is not None:
        resources['native_supplement'].phase(name)
    packet = dict(event='construction_boundary', phase=name, unix_seconds=time.time())
    if settings is not None:
        packet['settings'] = {key: recording.detached(settings.get(key)) for key in (
            '/persistent/physics/useActiveCudaContext', '/physics/cudaDevice',
            '/physics/maxNumberOfPhysXErrors', '/physics/suppressReadback',
            '/persistent/physics/overrideGPUSettings', '/physics/updateToUsd',
            '/physics/updateVelocitiesToUsd')}
    recorder.row(packet)
    native_capture_witness(recorder, name)


def error_event_packet(event, phase, clock):
    """Carb Item is not a Mapping. Copy the one documented optional string key."""
    packet = dict(event='physx_error_event', type=int(event.type),
        unix_seconds=time.time(), construction_phase=phase, clock=clock,
        error_string='UNKNOWN', payload_type=type(event.payload).__name__)
    try:
        value = event.payload['errorString']
        if value is not None:
            packet['error_string'] = str(value)
    except Exception as exc:
        packet['payload_read_note'] = type(exc).__name__+': '+str(exc)
    return packet


def wait_stopped_readiness(app, timeline, cooking, context, recorder, native_check, started):
    """Installed cooking tests' update/wait/final-update sequence, bounded here.

    No cook request or PLAY. All updates consume the existing stopped Stage budget.
    A zero read is followed by another update to catch back-to-back cooking work.
    """
    limits = active_limits(recorder)
    consecutive_ready = 0
    rows = []
    while consecutive_ready < 2:
        native_check()
        if timeline.is_playing():
            raise ReferenceConfigurationError('Cooking readiness must stay stopped')
        if (recorder.result['stage_outer_updates'] >= limits['stage_updates']
                or time.monotonic()-started >= limits['stage_s']):
            raise ReferenceBudgetError('Stopped cooking readiness budget exhausted')
        # Background MDL/streaming work must get wall time between polls. The
        # prior unpaced 120-update attempt exhausted in 2.531 s with 8 loads left.
        # No physics step is requested; both original Stage bounds remain hard.
        if rows:
            time.sleep(min(.25, max(0., limits['stage_s']-(time.monotonic()-started))))
            native_check()
            if timeline.is_playing():
                raise ReferenceConfigurationError('Readiness pacing must stay stopped')
            if time.monotonic()-started >= limits['stage_s']:
                raise ReferenceBudgetError('Stopped readiness pacing reached wall-clock bound')
        recorder.result['stage_outer_updates'] += 1
        app.update()
        native_check()
        if timeline.is_playing() or time.monotonic()-started >= limits['stage_s']:
            raise ReferenceBudgetError('Stopped readiness update crossed its state/time bound')
        tasks = cooking.get_num_collision_tasks()
        loading = tuple(context.get_stage_loading_status())
        streaming = context.get_stage_streaming_status()
        if type(tasks) is not int or tasks < 0 or len(loading) != 3 or type(streaming) is not bool:
            raise ReferenceConfigurationError('Unrecognized public cooking/loading readback')
        # Same loading-index interpretation as installed SimulationApp utils.
        ready = tasks == 0 and loading[2] == 0 and not streaming
        consecutive_ready = consecutive_ready+1 if ready else 0
        row = dict(event='stopped_cooking_readiness', outer_update=recorder.result['stage_outer_updates'],
            collision_tasks=tasks, loading_status=loading, streaming_busy=streaming,
            consecutive_ready=consecutive_ready, elapsed_s=time.monotonic()-started)
        recorder.row(row); rows.append(row)
    recorder.result['stopped_readiness'] = dict(ready=True, samples=rows, physics_warmup=0)
    recorder.save()


def restore_deferred_viewport(app, timeline, settings, workspace, viewport_getter, recorder, native_check, started):
    """Use the installed menu callback after the native main window is admitted.

    Four stopped updates cover the installed docking delegate's three-frame
    lookup. They consume the existing Stage budget, not physics warmup.
    """
    limits = active_limits(recorder)
    native_check()
    if (settings.get(VIEWPORT_DEFER_KEY) is not True
            or settings.get('/exts/omni.kit.viewport.window/startup/windowName') != 'Viewport'
            or settings.get('/exts/omni.kit.viewport.window/startup/windowNames') not in (None, [], {})
            or settings.get('/exts/omni.kit.viewport.window/windowMenu/entryCount') != 2
            or settings.get('/exts/omni.kit.viewport.window/startup/singleTabGroup') is not False):
        raise ReferenceConfigurationError('Deferred viewport settings differ from reviewed source defaults')
    if timeline.is_playing() or workspace.get_window('Viewport') is not None:
        raise ReferenceConfigurationError('Viewport must be deferred until stopped main-window admission')
    if (recorder.result['stage_outer_updates'] >= limits['stage_updates']
            or time.monotonic()-started >= limits['stage_s']):
        raise ReferenceBudgetError('Deferred viewport Stage budget exhausted before creation')
    recorder.row(dict(event='viewport_restore_begin', route='Workspace.show_window', name='Viewport'))
    workspace.show_window('Viewport')
    for _ in range(4):
        native_check()
        if timeline.is_playing():
            raise ReferenceConfigurationError('Viewport restoration must stay stopped')
        if (recorder.result['stage_outer_updates'] >= limits['stage_updates']
                or time.monotonic()-started >= limits['stage_s']):
            raise ReferenceBudgetError('Deferred viewport Stage budget exhausted')
        recorder.result['stage_outer_updates'] += 1
        app.update()
        native_check()
    if timeline.is_playing() or time.monotonic()-started >= limits['stage_s']:
        raise ReferenceBudgetError('Deferred viewport update crossed its state/time bound')
    api, window = viewport_getter(usd_context_name='', window_name='Viewport', wrap_legacy=False)
    if window is None or api is None:
        raise ReferenceConfigurationError('Original viewport callback did not create its window')
    packet = dict(event='viewport_restore_observed', visible=bool(window.visible),
        width=float(window.width), height=float(window.height), docked=bool(window.docked),
        resolution=list(api.resolution), updates_enabled=bool(api.updates_enabled),
        usd_context_name=api.usd_context_name, stage_outer_updates=recorder.result['stage_outer_updates'])
    recorder.row(packet)
    recorder.result['viewport_restoration'] = packet
    recorder.save()
    if (not packet['visible'] or not packet['updates_enabled'] or packet['usd_context_name'] != ''
            or len(packet['resolution']) != 2
            or not all(math.isfinite(v) and v > 0 for v in
                       [packet['width'], packet['height'], *packet['resolution']])):
        raise ReferenceConfigurationError('Deferred viewport did not establish visible positive geometry')


def scene_snapshot(stage, settings, physx, extensions, *, expected_fabric_enabled=True):
    if type(expected_fabric_enabled) is not bool:
        raise ValueError('Fabric admission must require an exact declared Boolean state')
    from pxr import UsdGeom, UsdPhysics, PhysxSchema
    scenes = [p for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)]
    if len(scenes) != 1 or str(scenes[0].GetPath()) != '/World/physicsScene':
        raise ReferenceConfigurationError('Expected exactly the original physics scene')
    scene = UsdPhysics.Scene(scenes[0]); api = PhysxSchema.PhysxSceneAPI(scenes[0])
    attrs = dict(gpu=api.GetEnableGPUDynamicsAttr(), broadphase=api.GetBroadphaseTypeAttr(),
        solver=api.GetSolverTypeAttr(), rate=api.GetTimeStepsPerSecondAttr(),
        update_type=api.GetUpdateTypeAttr(), external_forces=api.GetEnableExternalForcesEveryIterationAttr(),
        gravity=scene.GetGravityMagnitudeAttr())
    values = {name: recording.detached(attr.Get()) for name, attr in attrs.items()}
    authored = {name: bool(attr.HasAuthoredValueOpinion()) for name, attr in attrs.items()}
    override = int(physx.get_overwrite_gpu_setting())
    suppress = settings.get('/physics/suppressReadback')
    source_objects = []
    # Keep compact structural facts, not the deformable's large point/tet arrays.
    scalar_attrs = ('physics:kinematicEnabled', 'physics:density', 'physics:velocity',
        'physics:angularVelocity', 'xformOp:translate', 'xformOp:orient', 'xformOp:scale', 'size',
        'physxDeformable:simulationHexahedralResolution', 'physxDeformable:collisionSimplification',
        'physxDeformableBodyMaterial:poissonsRatio', 'physxDeformableBodyMaterial:youngsModulus')
    for prim in stage.Traverse():
        path = str(prim.GetPath())
        if not (path.startswith('/World') or path.startswith('/groundPlane')): continue
        row = dict(path=path, type=prim.GetTypeName(), apis=list(prim.GetAppliedSchemas()),
            attributes={n: recording.detached(prim.GetAttribute(n).Get()) for n in scalar_attrs if prim.HasAttribute(n)},
            relationships={str(rel.GetName()):[str(v) for v in rel.GetTargets()] for rel in prim.GetRelationships()})
        source_objects.append(row)
    snapshot = dict(meters_per_unit=UsdGeom.GetStageMetersPerUnit(stage),
        up_axis=str(UsdGeom.GetStageUpAxis(stage)), time_codes_per_second=stage.GetTimeCodesPerSecond(),
        default_prim=str(stage.GetDefaultPrim().GetPath()), scene_values=values,
        authored=authored, gpu_override=override, suppress_readback=suppress,
        fabric_enabled=extensions.is_extension_enabled('omni.physx.fabric'),
        tensors_enabled=extensions.is_extension_enabled('omni.physx.tensors'), objects=source_objects)
    required = dict(gpu=True, broadphase='GPU', solver='TGS', rate=60,
                    update_type=str(PhysxSchema.Tokens.asynchronous), external_forces=False, gravity=0.0)
    problems = [k for k,v in required.items() if values.get(k) != v]
    if (snapshot['meters_per_unit'] != .01 or snapshot['up_axis'] != 'Z'
            or snapshot['time_codes_per_second'] != 60 or snapshot['default_prim'] != '/World'
            or override not in (-1,1) or suppress is not False
            or snapshot['fabric_enabled'] is not expected_fabric_enabled or not snapshot['tensors_enabled']):
        problems.append('stage/backend/settings')
    snapshot['admission_problems'] = problems
    return snapshot


def run_reference(args, frozen, recorder, app, resources):
    execution_mode = execution_enabled(args)
    fabric_mode = getattr(args, 'fabric_intervention_milestone', False) or execution_mode
    source_case = 'R1' if execution_mode else args.case_id
    limits = active_limits(recorder)
    stage_started = time.monotonic()
    import carb
    import carb.logging
    import omni.kit.app
    import omni.usd
    import omni.timeline
    import omni.physx
    from _cr12_carrier_reference_runtime import ReferenceRuntime, DurableJournal, build_reference_demo, array_snapshot
    settings = carb.settings.get_settings()
    extensions = omni.kit.app.get_app().get_extension_manager()
    from omni.physx.bindings._physx import SimulationEvent
    timeline = resources['timeline'] = omni.timeline.get_timeline_interface()
    if timeline.is_playing():
        raise ReferenceConfigurationError('Unexpected playing stage before reference load')
    physx = omni.physx.get_physx_interface()
    journal = resources['journal'] = DurableJournal(args.output_dir/'probe_trace.jsonl')
    stop_request = resources['stop_request'] = threading.Event()
    def request_stop(reason):
        if execution_mode:
            with recorder.lock:
                first = not stop_request.is_set()
                stop_request.set()
                if first:
                    recorder.result['first_stop_request_monotonic_seconds'] = time.monotonic()
                    recorder.result['first_stop_request_unix_seconds'] = time.time()
                    recorder.emit('execution_stop_requested', reason=str(reason),
                                  monotonic_seconds=recorder.result['first_stop_request_monotonic_seconds'],
                                  unix_seconds=recorder.result['first_stop_request_unix_seconds'])
            return
        stop_request.set()
    def write(row):
        row = dict(row)
        row.setdefault('case_id', args.case_id)
        journal.write(row)
        if row.get('event') == 'probe_sealed':
            atomic_json(args.output_dir/'probe_result.json', row['probe'])
    def native_check():
        if stop_request.is_set():
            raise ReferenceConfigurationError('Latched failure or stop request forbids further initialization/PLAY')
        native_capture_check(recorder, resources)
        errors = [v for v in recorder.result['native_errors']
                  if v['physics_relevant'] or v.get('graphics_relevant')]
        if errors: raise ReferenceConfigurationError('Native initialization error observed: '+errors[0]['message'])
    def view_ready(native, sim):
        if int(sim.device_ordinal) != -1 or native.count != 1 or not sim.is_valid:
            raise ReferenceConfigurationError('Source view identity/CPU backend is not established')
        frontend = type(sim._frontend).__name__
        if frontend != ('FrontendNumpy' if source_case == 'R1' else 'FrontendTorch'):
            raise ReferenceConfigurationError('Unexpected actual frontend '+frontend)
        parameters = {}
        for name in (() if fabric_mode else ('get_masses', 'get_coms', 'get_inertias')):
            packet = array_snapshot(getattr(native, name)())
            write(dict(event='native_parameter', getter=name, packet=packet))
            parameters[name] = packet['values']
        facts = dict(backend_ordinal=int(sim.device_ordinal), frontend=frontend,
                     count=int(native.count), valid=bool(sim.is_valid), native_parameters=parameters,
                     simulation_view_id=hex(id(sim)), rigid_view_id=hex(id(native)))
        recorder.result['native_view'] = facts
        recorder.save()
        if args.case_id == 'D1':
            check_semantic_match(frozen['r1_reference']['native_parameters'], parameters, 'native_parameters')
        return facts
    def current_identity():
        context = omni.usd.get_context()
        stage = context.get_stage()
        value = dict(stage=str(stage.GetRootLayer().identifier) if stage is not None else None,
            stage_id=int(context.get_stage_id()), scene='/World/physicsScene', generation=1)
        if getattr(args, 'sequential_legacy_milestone', False):
            value['playing'] = bool(timeline.is_playing())
        return value
    def endpoint_state_check(phase='initialization_endpoint'):
        if phase not in ('initialization_endpoint', 'execution_endpoint'):
            raise ReferenceConfigurationError('Unknown Fabric evidence endpoint')
        if execution_mode:
            execution_instrumentation_state(recorder, resources)
        state = resources['fabric_observer'].snapshot(phase)
        recorder.save()
        return state
    runtime_kwargs = dict(journal=write, request_stop=request_stop, native_error_check=native_check,
        view_ready=view_ready, identity=dict(stage='fresh_current_stage', scene='/World/physicsScene', generation=1))
    if execution_mode:
        if getattr(args, 'sequential_legacy_milestone', False):
            from _cr12_sequential_legacy_runtime import SequentialLegacyRuntime
            init_result = sequential.read_historical_initialization(frozen)['result']
            runtime = resources['runtime'] = SequentialLegacyRuntime(execution_case=args.case_id, run_role=args.run_role,
                **runtime_kwargs, identity_check=current_identity, endpoint_state_check=endpoint_state_check,
                expected_phase=init_result['runtime']['observed_phase'])
        elif args.case_id == off_execution.INIT:
            from _cr12_fabric_initialization import InitializationRuntime
            runtime = resources['runtime'] = InitializationRuntime(execution_case=args.case_id, run_role=args.run_role,
                **runtime_kwargs, identity_check=current_identity, endpoint_state_check=endpoint_state_check)
        else:
            from _cr12_fabric_off_target_runtime import FabricOffTargetRuntime
            init_result = json.loads((off_execution.OUTPUT/f"attempt_{frozen['init_attempt']:02d}"/'result.json').read_text(encoding='utf-8'))
            runtime = resources['runtime'] = FabricOffTargetRuntime(execution_case=args.case_id, run_role=args.run_role,
                **runtime_kwargs, identity_check=current_identity, endpoint_state_check=endpoint_state_check,
                expected_phase=init_result['runtime']['observed_phase'])
    elif fabric_mode:
        from _cr12_fabric_initialization import InitializationRuntime
        runtime = resources['runtime'] = InitializationRuntime(run_role=args.run_role, **runtime_kwargs,
            identity_check=current_identity, endpoint_state_check=endpoint_state_check)
    else:
        runtime = resources['runtime'] = ReferenceRuntime(case_id=args.case_id, **runtime_kwargs,
            expected_phase=(frozen.get('r1_reference') or {}).get('legacy_phase'))
    def logger(source, level, filename, line, message):
        if int(level) < int(carb.logging.LEVEL_ERROR): return
        relevant = any(s in (str(source)+' '+str(message)).lower() for s in ('physx', 'physics', 'tensor', 'deformable', 'cooking'))
        graphics = getattr(args, 'recovery_milestone', False) and (
            str(source).lower().startswith('carb.graphics') or str(source) == 'omni.kit.renderer.plugin')
        row = dict(source=str(source), level=int(level), filename=str(filename), line=int(line),
                   message=str(message), physics_relevant=relevant, graphics_relevant=graphics, unix_seconds=time.time(),
                   construction_phase=resources.get('construction_phase', 'UNKNOWN'))
        if getattr(args, 'native_recovery_milestone', False) or fabric_mode:
            row.update(pid=os.getpid(), native_thread_id=threading.get_native_id())
        with recorder.lock:
            recorder.result['native_errors'].append(row)
        recorder.row(dict(event='native_error', **row)); recorder.save()
        if relevant or graphics: runtime.abort(str(message), category='REFERENCE_CONFIGURATION_NOT_ESTABLISHED', where='native_logger')
    log = resources['logging'] = carb.logging.acquire_logging()
    resources['logger_handle'] = log.add_logger(logger)
    if getattr(args, 'recovery_milestone', False):
        def physics_error(event):
            packet = error_event_packet(event, resources.get('construction_phase', 'UNKNOWN'), runtime.clock())
            if getattr(args, 'native_recovery_milestone', False) or fabric_mode:
                packet.update(pid=os.getpid(), native_thread_id=threading.get_native_id())
            try:
                write(packet)
            finally:
                runtime.abort(packet, category='REFERENCE_CONFIGURATION_NOT_ESTABLISHED', where='physx_error_event')
        resources['physics_errors'] = physx.get_error_event_stream().create_subscription_to_pop(physics_error)
        import omni.ui
        from omni.kit.viewport.utility import get_active_viewport_and_window
        stage_marker(recorder, resources, 'viewport_restore_before', settings)
        restore_deferred_viewport(app, timeline, settings, omni.ui.Workspace, get_active_viewport_and_window,
                                  recorder, native_check, stage_started)
        stage_marker(recorder, resources, 'viewport_restore_return', settings)
    stage_marker(recorder, resources, 'extensions_before', settings)
    for name in ('omni.physx.demos', 'omni.physx.commands'):
        extensions.set_extension_enabled_immediate(name, True)
        if not extensions.is_extension_enabled(name):
            raise ReferenceConfigurationError('Required installed extension could not enable: '+name)
    import omni.physxdemos as demos
    native_check()
    stage_marker(recorder, resources, 'extensions_ready', settings)
    # Fixed public subscriptions are phase witnesses; original legacy drives P.
    diagnostic = frozen.get('diagnostic_contract') if getattr(args, 'run_role', None) in ('DIAG', 'DIAG_NATIVE') else None
    def diagnostic_witness(kind, dt):
        getattr(runtime, 'on_'+kind)(dt)
        if runtime.physics_counts()['started'] > diagnostic['physics_cap']:
            runtime.abort('DIAG physics cap exceeded', category='BUDGET_OR_CLOSEOUT_FAILURE')
    resources['pre'] = physx.subscribe_physics_on_step_events(
        (lambda dt: diagnostic_witness('pre', dt)) if diagnostic else runtime.on_pre, True, 0)
    resources['post'] = physx.subscribe_physics_on_step_events(
        (lambda dt: diagnostic_witness('post', dt)) if diagnostic else runtime.on_post, False, 0)
    P = load_source_class()
    Wrapped = build_reference_demo(P, runtime, is_stopped_event=lambda e: e.type == int(SimulationEvent.STOPPED))
    if diagnostic:
        def diagnostic_legacy(self, dt):
            # Original first tensor initialization is retained. No target method.
            write(dict(event='diagnostic_first_legacy', clock=runtime.clock(), dt=dt))
            recorder.result['diagnostic_endpoint_observed'] = 'first_play'
            runtime.seal()
        Wrapped.on_physics_step = diagnostic_legacy
    omni.usd.get_context().close_stage()
    if fabric_mode:
        from _cr12_fabric_intervention import FabricIntervention
        def fabric_record(row):
            write(row)
            recorder.save()
        observer = resources['fabric_observer'] = FabricIntervention(
            manager=extensions, settings=settings, timeline=timeline,
            stage_getter=lambda: omni.usd.get_context().get_stage(),
            record=fabric_record, run_role=args.run_role,
            **({'execution_case': args.case_id} if execution_mode else {}))
        recorder.result['fabric_intervention'] = observer.evidence
        observer.register_events()
    stage_marker(recorder, resources, 'demo_constructor_before', settings)
    demo = resources['demo'] = Wrapped()
    demo.on_startup()
    stage_marker(recorder, resources, 'demo_startup_return', settings)
    if fabric_mode:
        resources['fabric_observer'].apply_before_stage()
        recorder.save()
        native_check()
    loading = dict(done=False, error=None, stage=None)
    started = stage_started
    def stage_opened(res, error):
        try:
            if not res or error: raise ReferenceConfigurationError('Empty source Stage failed: '+str(error))
            stage = omni.usd.get_context().get_stage()
            stage.SetTimeCodesPerSecond(60)
            stage_marker(recorder, resources, 'source_create_before', settings)
            demo.create(stage)
            stage_marker(recorder, resources, 'source_create_return', settings)
            if fabric_mode:
                resources['fabric_observer'].snapshot('after_stage')
                recorder.save()
            loading.update(done=True, stage=stage)
        except BaseException as exc:
            loading.update(done=True, error=exc)
    demos.Manager.open_new_stage(demo, stage_opened)
    # Match Manager's first post-create update settings application, before PLAY.
    applied = dict(done=False)
    def first_update(event):
        if not loading['done'] or loading['error'] or applied['done']: return
        applied['done'] = True
        try:
            recorder.result['source_kit_settings'] = apply_source_settings(demo, settings)
            demo.update(loading['stage'], event.payload['dt'], None, physx)
            recorder.save()
        except BaseException as exc: loading['error'] = exc
    resources['source_update'] = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(first_update)
    while not loading['done'] or (not loading['error'] and not applied['done']):
        native_check()
        if recorder.result['stage_outer_updates'] >= limits['stage_updates'] or time.monotonic()-started >= limits['stage_s']:
            raise ReferenceConfigurationError('Stopped Stage/resource loading budget exhausted')
        recorder.result['stage_outer_updates'] += 1
        app.update()
    native_check()
    if loading['error']: raise loading['error']
    if getattr(args, 'recovery_milestone', False):
        stage_marker(recorder, resources, 'stopped_readiness', settings)
        wait_stopped_readiness(app, timeline, omni.physx.get_physx_cooking_interface(),
                              omni.usd.get_context(), recorder, native_check, stage_started)
    if time.monotonic()-stage_started >= limits['stage_s']:
        raise ReferenceConfigurationError('Stopped Stage/resource loading wall-clock limit exceeded')
    native_check()
    if fabric_mode:
        resources['fabric_observer'].snapshot('pre_play')
        recorder.save()
    config = scene_snapshot(loading['stage'], settings, physx, extensions,
        **({'expected_fabric_enabled': False if execution_mode else fabric.expected_fabric_enabled(args.run_role)} if fabric_mode else {}))
    recorder.result['reference_configuration'] = config
    stage_identity = dict(stage=str(loading['stage'].GetRootLayer().identifier),
        stage_id=int(omni.usd.get_context().get_stage_id()), scene='/World/physicsScene', generation=1)
    runtime.identity.update(stage_identity)
    recorder.result['stage_identity'] = stage_identity
    write(dict(event='source_stage_identity', identity=stage_identity))
    recorder.save()
    if config['admission_problems']:
        raise ReferenceConfigurationError('Source effective configuration not established: '+repr(config['admission_problems']))
    recorder.result['reference_configuration_observed'] = True
    if fabric_mode:
        comparison = frozen['historical_fabric_on']
        historical = json.loads((ROOT/comparison['result_path']).read_text(encoding='utf-8'))
        expected_config = copy.deepcopy(historical['reference_configuration'])
        expected_config['fabric_enabled'] = False if execution_mode else fabric.expected_fabric_enabled(args.run_role)
        check_semantic_match(expected_config, config, 'historical_complete_scene_except_fabric')
        # Source settings must preserve requested/observed values; before-values are
        # witnessed separately because disabling Fabric may itself change output routing.
        for key, values in historical['source_kit_settings'].items():
            for field in ('requested', 'observed'):
                check_semantic_match(values[field], recorder.result['source_kit_settings'][key][field],
                                     'original_source_setting.'+key+'.'+field)
        recorder.result['fabric_historical_comparison'] = dict(
            matched_except_declared_fabric=True, reference=comparison,
            expected_fabric_enabled=False if execution_mode else fabric.expected_fabric_enabled(args.run_role),
            endpoint_difference=(
                'Fresh uninstrumented initial native state confirmation; historical capture has no target response' if execution_mode and args.case_id == off_execution.INIT else
                'Fresh uninstrumented original three-target and two-hold protocol; historical capture has no target response' if execution_mode else
                'New diagnostic reads original initial state; old capture stopped before target generation'),
            historical_reference_not_formal_R1=True)
        if execution_mode and args.case_id == off_execution.TARGET:
            check_semantic_match(init_result['reference_configuration'], config, 'current_uninstrumented_initialization_scene')
            for key, values in init_result['source_kit_settings'].items():
                for field in ('requested', 'observed'):
                    check_semantic_match(values[field], recorder.result['source_kit_settings'][key][field],
                        'current_uninstrumented_initialization_setting.'+key+'.'+field)
            recorder.result['initialization_reference_matched'] = True
    if args.case_id == 'D1':
        check_semantic_match(frozen['r1_reference']['semantic_configuration'], config, 'scene')
    resources['stopped'] = threading.Event()
    def simulation_event(event):
        if event.type == int(SimulationEvent.STOPPED):
            resources['stopped'].set()
            recorder.result['simulation_stopped_event_observed'] = True
            recorder.result['source_cleanup'] = 'OBSERVED' if runtime.summary()['stopped_event_observed'] else 'NOT_OBSERVED'
            recorder.row(dict(event='simulation_stopped', time=time.monotonic()))
            recorder.save()
    resources['stopped_sub'] = physx.get_simulation_event_stream_v2().create_subscription_to_pop(simulation_event)
    recorder.result['stage_elapsed_s'] = time.monotonic()-stage_started
    recorder.save()
    if recorder.result['stage_elapsed_s'] > limits['stage_s']:
        raise ReferenceBudgetError('Stopped Stage/resource loading wall-clock limit exceeded')
    stage_marker(recorder, resources, 'pre_play_admitted', settings)
    native_check()
    if diagnostic and diagnostic['endpoint'] == 'source_create':
        recorder.result['diagnostic_endpoint_observed'] = 'source_create'
        runtime.seal()
        recorder.save()
        return
    runtime.arm_play(scene_identity='/World/physicsScene', generation=1)
    recorder.emit('reference_play_begin', case_id=args.case_id)
    timeline.play()
    resources['played'] = True
    stage_marker(recorder, resources, 'first_play', settings)
    started = time.monotonic()
    while not stop_request.is_set():
        native_check()
        if (recorder.result['playing_outer_updates'] >= limits['playing_updates']
                or time.monotonic()-started >= limits['playing_s']):
            runtime.abort('PLAY outer-update/wall-clock limit', category='BUDGET_OR_CLOSEOUT_FAILURE')
            break
        recorder.result['playing_outer_updates'] += 1
        app.update()
    recorder.result['playing_elapsed_s'] = time.monotonic()-started
    if recorder.result['playing_elapsed_s'] > limits['playing_s']:
        runtime.abort('PLAY update returned after the wall-clock limit', category='BUDGET_OR_CLOSEOUT_FAILURE')
    recorder.result['runtime'] = runtime.summary()
    recorder.result['sealed_probe'] = copy.deepcopy(runtime.sealed_probe)
    recorder.save()


def main_cleanup_context(resources,recorder):
    """Copied proof of this original main call site, not a native global join."""
    return dict(schema='cr12_main_cleanup_context_v1',source='original_close_reference_main',
        phase='MAIN_AFTER_TIMELINE_STOP_AND_STOPPED',observed_at_s=time.monotonic(),
        main_thread_id=threading.get_ident(),
        timeline_stop_returned=recorder.result.get('simulation_stop_returned') is True,
        stopped_observed=recorder.result.get('simulation_stopped_event_observed') is True,
        outside_entry_update=not resources.get('entry_update_active',False),
        stopped_callback_thread_id=resources.get('stopped_callback_thread_id'),
        stopped_callback_active=resources.get('stopped_callback_active'),
        stopped_callback_returned_at_s=resources.get('stopped_callback_python_return_at_s'))


def cleanup_operation_projection(*, consumer, qualification=None, actual_attempt=False,
                                 returned=False, error=None, started_at_s=None, returned_at_s=None):
    """Describe an existing call; this projection grants no SDK permission."""
    if not actual_attempt:
        status='NOT_EXECUTED'
    elif error is not None:
        status='EXCEPTION'
    elif returned:
        status='RETURNED'
    else:
        status='RETURN_NOT_OBSERVED'
    return dict(consumer=consumer,status=status,actual_attempt=bool(actual_attempt),
        returned=bool(returned) if actual_attempt else False,started_at_s=started_at_s,
        returned_at_s=returned_at_s,qualification=copy.deepcopy(qualification),
        error=copy.deepcopy(error),grants_sdk_permission=False,
        retry_allowed=False if actual_attempt else 'ORIGINAL_QUALIFICATION_REQUIRED')


def close_reference(recorder, resources, app, observer, *, retain_app=False):
    limits = active_limits(recorder)
    compact = bool(getattr(recorder,'compact_mode',False))
    mark = recorder.mark if compact else lambda *a,**k: None
    def closing_save():
        if not compact:return recorder.save()
        try:return recorder.save()
        except Exception as exc:
            recorder.result['secondary_failures'].append(dict(phase='closing_result_save',
                type=type(exc).__name__,message=str(exc),status='EVIDENCE_SEAL_INCOMPLETE'))
            mark('closing_result_save_exception',type=type(exc).__name__,message=str(exc))
    runtime = resources.get('runtime'); timeline = resources.get('timeline')
    failed_contract=bool(runtime is not None and getattr(runtime,'failed_closeout_enabled',False))
    consumers=recorder.result.setdefault('cleanup_consumers',{}) if failed_contract else {}
    if not failed_contract:recorder.emit('simulation_stop_before')
    if runtime is not None and runtime.sealed_probe is None:
        category = recorder.result.get('classification', 'REFERENCE_CONFIGURATION_NOT_ESTABLISHED')
        if category == 'NOT_RUN': category = 'REFERENCE_CONFIGURATION_NOT_ESTABLISHED'
        if not failed_contract or runtime.first_failure is None:
            runtime.abort('Entry closing without a completed probe', category=category)
    if failed_contract:
        if runtime.first_failure is not None:runtime.current_boundary_handoff.close('STOP_OR_FAILURE')
        recorder.emit('simulation_stop_before')
    if failed_contract and getattr(runtime, 'begin_waypoint_closeout', None):
        recorder.result['waypoint_closeout'] = runtime.begin_waypoint_closeout()
    def close_work_allowed():
        if not failed_contract:return True
        deadline=(runtime.failed_closeout_deadlines or {}).get('soft_deadline_s')
        if 'waypoint_closeout' in recorder.result:
            deadline = recorder.result['waypoint_closeout']['soft_deadline_s']
        return runtime.failed_closeout_owner_idle() and (deadline is None or time.monotonic()<deadline)
    if timeline is not None and close_work_allowed():
        recorder.result['simulation_stop_requested'] = True; closing_save()
        try:
            mark('timeline_stop_begin')
            if close_work_allowed():
                timeline.stop()
                mark('timeline_stop_return')
                recorder.result['simulation_stop_returned'] = True; closing_save()
            else:
                recorder.result['simulation_stop_operation']=dict(status='NOT_EXECUTED',
                    reason='QUALIFICATION_EXPIRED_DURING_PRE_STOP_PERSISTENCE')
            stopped = resources.get('stopped')
            began = time.monotonic()
            while (recorder.result.get('simulation_stop_returned') is True
                    and resources.get('played') and stopped is not None and not stopped.is_set()):
                if failed_contract and runtime.first_failure is not None:
                    recorder.result['STOPPED_observation']='NOT_OBSERVED_NO_FAILURE_RECOVERY_UPDATE'
                    break
                if time.monotonic()-began >= limits['closing_s']-5:
                    raise RuntimeError('STOPPED not observed within bounded closeout')
                recorder.result['closing_outer_updates'] += 1
                resources['entry_update_active']=True
                try:app.update()
                finally:resources['entry_update_active']=False
        except BaseException as exc:
            mark('timeline_stop_exception',type=type(exc).__name__,message=str(exc))
            recorder.result['secondary_failures'].append(dict(phase='stop', message=str(exc)))
    elif timeline is not None:
        recorder.result['simulation_stop_operation']=dict(status='NOT_EXECUTED',
            reason='OWNER_ACTIVE_OR_ORIGINAL_SOFT_DEADLINE',independent_physical_stop='UNKNOWN')
    cleanup_context=None;cleanup_qualification=None
    if failed_contract:
        cleanup_context=main_cleanup_context(resources,recorder)
        cleanup_qualification=runtime.cleanup_context_eligible(cleanup_context)
        resources['main_cleanup_context']=cleanup_context
        recorder.result['main_cleanup_qualification']=copy.deepcopy(cleanup_qualification)
        runtime._entry_cleanup_context=copy.deepcopy(cleanup_context)
        try:runtime.close_camera(cleanup_context=cleanup_context)
        except BaseException as exc:
            recorder.result['secondary_failures'].append(dict(phase='camera_release',type=type(exc).__name__,message=str(exc)))
        recorder.result['device_release_closeout']=dict(
            camera_release_attempted=runtime.camera_release_attempted,
            camera_release_result=copy.deepcopy(runtime.camera_release_result),
            qualification=copy.deepcopy(cleanup_qualification),
            observed_at_s=time.monotonic(),scope='POST_SNAPSHOT_ACTUAL_CLOSEOUT_FACTS')
        consumers['camera_device_release']=dict(
            consumer='CAMERA_DEVICE_RELEASE',actual_attempt=bool(runtime.camera_release_attempted),
            result=copy.deepcopy(runtime.camera_release_result),qualification=copy.deepcopy(cleanup_qualification),
            status=(runtime.camera_release_result or {}).get('status','UNKNOWN')
                if isinstance(runtime.camera_release_result,dict) else 'UNKNOWN',
            grants_sdk_permission=False,sdk_dispatch_join='NOT_ESTABLISHED_BY_PYTHON_BODY_IDLE')
        consumers['stopped_callback']=dict(
            observed_at_s=time.monotonic(),timeline_stop_returned=cleanup_context['timeline_stop_returned'],
            stopped_observed=cleanup_context['stopped_observed'],
            callback_thread_id=cleanup_context['stopped_callback_thread_id'],
            callback_active=cleanup_context['stopped_callback_active'],
            callback_returned_at_s=cleanup_context['stopped_callback_returned_at_s'],
            evidence_scope='MAIN_CLOSE_REFERENCE_OBSERVATION_NOT_NATIVE_DISPATCH_JOIN',
            late_observation_cannot_backdate_prior_release=True)
    if runtime is not None:
        mark('closing_summary_begin')
        closing_summary = (runtime.failed_closeout_summary_copy()
            if failed_contract and runtime.first_failure is not None else runtime.summary())
        mark('closing_summary_return')
        recorder.result['runtime'] = closing_summary
        recorder.result['sealed_probe'] = copy.deepcopy(runtime.sealed_probe)
        recorder.result['probe_evidence_complete'] = bool((runtime.sealed_probe or {}).get('probe_evidence_complete'))
        recorder.result['classification'] = (closing_summary if compact else runtime.summary())['status']
        if (recorder.result.get('run_role') in ('DIAG', 'DIAG_NATIVE') and runtime.first_failure is None
                and recorder.result.get('diagnostic_endpoint_observed')):
            recorder.result['classification'] = 'DIAGNOSTIC_ENDPOINT_REACHED'
        recorder.result['target_attempts'] = runtime.target_attempts
        recorder.result['source_fidelity_observed'] = bool(runtime.source_calls['create'] == 1
            and runtime.source_calls['tensor_start'] == 1 and runtime.simulation_view_creations == 1)
        recorder.result['source_cleanup'] = 'OBSERVED' if (closing_summary if compact else runtime.summary())['stopped_event_observed'] else 'NOT_OBSERVED'
        if runtime.sealed_probe is not None and not (recorder.output/'probe_result.json').exists():
            if compact:
                from _cr12_compact_closeout_io import atomic_compact_json
                try:atomic_compact_json(recorder.output/'probe_result.json',runtime.sealed_probe)
                except Exception as exc:
                    recorder.result['secondary_failures'].append(dict(phase='closing_probe_save',
                        type=type(exc).__name__,message=str(exc),status='EVIDENCE_SEAL_INCOMPLETE'))
                    mark('closing_probe_save_exception',type=type(exc).__name__,message=str(exc))
            else:atomic_json(recorder.output/'probe_result.json', runtime.sealed_probe)
    source_allowed=(not failed_contract or cleanup_qualification.get('eligible') is True)
    private_operation=(consumers.get('private_source_cleanup') if resources.get('source_on_shutdown_actual_attempt')
        else None) or cleanup_operation_projection(consumer='PRIVATE_SOURCE_CLEANUP',qualification=cleanup_qualification)
    if failed_contract:consumers['private_source_cleanup']=private_operation
    if resources.get('demo') is not None and (not resources.get('played') or
            recorder.result['simulation_stopped_event_observed']) and source_allowed and not resources.get('source_on_shutdown_actual_attempt'):
        try:
            resources['source_on_shutdown_actual_attempt']=True
            private_started=time.monotonic()
            private_operation.update(cleanup_operation_projection(consumer='PRIVATE_SOURCE_CLEANUP',
                qualification=cleanup_qualification,actual_attempt=True,started_at_s=private_started))
            mark('source_on_shutdown_begin',operation=private_operation)
            resources['demo'].on_shutdown()
            private_operation.update(cleanup_operation_projection(consumer='PRIVATE_SOURCE_CLEANUP',
                qualification=cleanup_qualification,actual_attempt=True,returned=True,
                started_at_s=private_started,returned_at_s=time.monotonic()))
            mark('source_on_shutdown_return',operation=private_operation)
            cleanup=getattr(resources['demo'],'_compact_shutdown_result',None) if compact else None
            if cleanup is not None:
                recorder.result['source_exit_cleanup']=cleanup
                recorder.result['source_on_shutdown_returned']='NOT_CALLED_PRIVATE_EXIT'
            else:recorder.result['source_on_shutdown_returned'] = True
            if runtime is not None:
                runtime.native = runtime.sim_view = None
        except BaseException as exc:
            private_operation.update(status='EXCEPTION',error=dict(type=type(exc).__name__,message=str(exc)))
            mark('source_on_shutdown_exception',type=type(exc).__name__,message=str(exc),operation=private_operation)
            recorder.result['secondary_failures'].append(dict(phase='source_on_shutdown', message=str(exc)))
    elif resources.get('demo') is not None and failed_contract and not resources.get('source_on_shutdown_actual_attempt'):
        recorder.result['source_exit_cleanup']=dict(status='NOT_EXECUTED',qualification=cleanup_qualification)
    if retain_app:
        return
    app_close_allowed=app is not None and close_work_allowed()
    recorder.result['app_close_started'] = bool(resources.get('app_close_actual_attempt'))
    app_operation=(consumers.get('app_close') if resources.get('app_close_actual_attempt') else None) or \
        cleanup_operation_projection(consumer='APP_CLOSE',qualification=dict(
            eligible=app_close_allowed,source='ORIGINAL_MAIN_CLOSE_WORK_ALLOWED'))
    if failed_contract:consumers['app_close']=app_operation
    if resources.get('native_supplement') is not None:
        try:
            resources['native_supplement'].close()
            recorder.result['native_supplement_close'] = 'RETURNED_BEFORE_APP_CLOSE'
        except BaseException as exc:
            recorder.result['secondary_failures'].append(dict(phase='native_supplement_close', message=str(exc)))
            recorder.result['native_supplement_close'] = 'FAILED_BEFORE_APP_CLOSE'
    closing_save()
    if app_close_allowed and not resources.get('app_close_actual_attempt'):
        recorder.emit('app_close_begin')
        observer('app_close_begin')
        # Retain counter subscriptions and source STOPPED callback through close.
        if close_work_allowed() and not resources.get('app_close_actual_attempt'):
            resources['app_close_actual_attempt']=True
            recorder.result['app_close_started']=True
            app_started=time.monotonic()
            app_operation.update(cleanup_operation_projection(consumer='APP_CLOSE',
                qualification=app_operation['qualification'],actual_attempt=True,started_at_s=app_started))
            recorder.result['app_close_operation']=app_operation
            mark('app_close_call_begin',operation=app_operation)
            try:app.close()
            except BaseException as exc:
                app_operation.update(status='EXCEPTION',error=dict(type=type(exc).__name__,message=str(exc)))
                mark('app_close_call_exception',operation=app_operation)
                closing_save()
                raise
            app_operation.update(cleanup_operation_projection(consumer='APP_CLOSE',
                qualification=app_operation['qualification'],actual_attempt=True,returned=True,
                started_at_s=app_started,returned_at_s=time.monotonic()))
            mark('app_close_call_return',operation=app_operation)
            recorder.result['app_close_returned'] = True
            recorder.result['post_close_clock_evidence'] = (dict(kind='retained_public_event_counters_read_after_close_return',
                clock=runtime.clock(), independent_native_read=False) if runtime is not None else 'UNKNOWN')
            closing_save(); observer('app_close_return')
        else:
            if not resources.get('app_close_actual_attempt'):
                recorder.result['app_close_operation']=dict(status='NOT_EXECUTED',actual_attempt=False,
                    reason='QUALIFICATION_EXPIRED_DURING_PRE_CLOSE_PERSISTENCE',disposition='ORIGINAL_OUTER_SUPERVISION')
            closing_save()
    elif app is not None and not resources.get('app_close_actual_attempt'):
        recorder.result['app_close_operation']=dict(status='NOT_EXECUTED',actual_attempt=False,reason='OWNER_ACTIVE_OR_ORIGINAL_SOFT_DEADLINE',
            disposition='ORIGINAL_OUTER_SUPERVISION')
        closing_save()
    return


def launch_reference_app(launcher_type, args):
    # Public SimulationApp launcher option: False tears down each extension;
    # it does not guarantee driver-spawned updater processes exit naturally.
    kwargs = ({'fast_shutdown': True} if execution_enabled(args) else
              {'fast_shutdown': False} if getattr(args, 'full_extension_shutdown', False) else {})
    return launcher_type(args, **kwargs)


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    output = Path(values[values.index('--output-dir')+1]).resolve(strict=True)
    case_id = values[values.index('--case-id')+1]
    from _cr12_mobile_startup_diagnostics import StartupDiagnostics
    observer = StartupDiagnostics(output/'startup_diagnostics.jsonl')
    observer('entry_begin', dict(argv=values, executable=sys.executable))
    recorder = Recorder(output, case_id); resources = {}; app = None; exit_code = 1
    recorder.result['native_recovery_milestone'] = '--native-recovery-milestone' in values
    recorder.result['fabric_intervention_milestone'] = '--fabric-intervention-milestone' in values
    recorder.result['fabric_off_execution_milestone'] = '--fabric-off-execution-milestone' in values
    recorder.result['sequential_legacy_milestone'] = '--sequential-legacy-milestone' in values
    if recorder.result['native_recovery_milestone'] or recorder.result['fabric_intervention_milestone']:
        native_capture_witness(recorder, 'entry_before_app_launcher_import')
    recorder.emit('process_started', case_id=case_id)
    try:
        start_native_supplement(values, output, recorder, resources)
        observer('app_launcher_import_before')
        from isaaclab.app import AppLauncher
        observer('app_launcher_import_after')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--output-dir', type=Path, required=True)
        parser.add_argument('--preflight', type=Path, required=True)
        parser.add_argument('--case-id', choices=('R1','D1', *sorted(off_execution.CASES)), required=True)
        parser.add_argument('--recovery-milestone', action='store_true')
        parser.add_argument('--native-recovery-milestone', action='store_true')
        parser.add_argument('--fabric-intervention-milestone', action='store_true')
        parser.add_argument('--fabric-off-execution-milestone', action='store_true')
        parser.add_argument('--sequential-legacy-milestone', action='store_true')
        parser.add_argument('--full-extension-shutdown', action='store_true')
        parser.add_argument('--run-role', choices=('DIAG', 'DIAG_NATIVE', 'R1', 'D1', *sorted(fabric.ROLES), *sorted(off_execution.CASES)))
        parser.add_argument('--mobile-startup-diagnostics', action='store_true')
        AppLauncher.add_app_launcher_args(parser)
        args = parser.parse_args(values); validate_arguments(args); frozen = validate_frozen(args)
        recorder.result.update(candidate=frozen['candidate'], run_role=args.run_role,
            recovery_milestone=args.recovery_milestone,
            native_recovery_milestone=args.native_recovery_milestone,
            fabric_intervention_milestone=args.fabric_intervention_milestone,
            fabric_off_execution_milestone=args.fabric_off_execution_milestone,
            sequential_legacy_milestone=args.sequential_legacy_milestone,
            execution_conditions=frozen.get('execution_conditions'),
            diagnostic_contract=frozen.get('diagnostic_contract'),
            diagnostic_environment=dict(CUDA_LAUNCH_BLOCKING=os.environ.get('CUDA_LAUNCH_BLOCKING', 'UNSET'),
                                        CUDA_LOG_FILE=os.environ.get('CUDA_LOG_FILE', 'UNSET')))
        if execution_enabled(args):
            recorder.result.update(profile=frozen['profile'], fabric_contract=frozen['fabric_contract'],
                closeout_policy=frozen['closeout_policy'], original_r1_qualification=False,
                original_d1_qualification=False)
        if args.sequential_legacy_milestone:
            recorder.result.update(sequential_contract=sequential.observation_contract(),
                historical_init_reference=frozen['historical_init_reference'],
                initialization_compatibility=frozen['initialization_compatibility'],
                historical_initialization_is_current_app=False,
                current_fresh_initialization_required=True)
        if frozen.get('closeout_recovery') is not None:
            recorder.result['closeout_recovery'] = frozen['closeout_recovery']
        from _windows_runtime_startup import prepare_windows_runtime_args
        recorder.result['startup'] = prepare_windows_runtime_args(args, [sys.argv[0], *values])
        if recorder.result['startup']['requested_backend'] != 'D3D12': raise ValueError('D3D12 required')
        recorder.save(); observer('pre_app_validation_complete', dict(args=args))
        recorder.emit('app_constructor_begin'); observer('constructor_begin', dict(args=args))
        launcher = launch_reference_app(AppLauncher, args); app = launcher.app
        observer('constructor_return', dict(args=args))
        native_capture_witness(recorder, 'constructor_return')
        native_capture_check(recorder, resources)
        import carb
        import omni.appwindow
        settings = carb.settings.get_settings()
        if args.fabric_intervention_milestone:
            recorder.result['effective_app_fast_shutdown'] = settings.get('/app/fastShutdown')
            recorder.save()
            if args.full_extension_shutdown and recorder.result['effective_app_fast_shutdown'] is not False:
                raise ReferenceConfigurationError('Full extension shutdown option was not effective')
        if execution_enabled(args):
            recorder.result['effective_app_fast_shutdown'] = settings.get('/app/fastShutdown')
            recorder.save()
            if recorder.result['effective_app_fast_shutdown'] is not True:
                raise ReferenceConfigurationError('Independent execution must use original fast shutdown True')
        effective = dict(experience=launcher._sim_experience_file, kit_log_file=settings.get('/log/file'),
            vulkan=settings.get('/app/vulkan'), headless=launcher._headless,
            enable_cameras=launcher._enable_cameras, livestream=launcher._livestream, xr=launcher._xr,
            launcher_gpu=launcher.device_id, renderer_gpu=settings.get('/renderer/activeGpu'),
            cuda_device=settings.get('/physics/cudaDevice'), user_config=settings.get('/app/userConfigPath'))
        recorder.result['effective_startup'] = effective; recorder.save()
        recorder.emit('app_ready', **effective); observer('app_ready', effective)
        if (effective['vulkan'] is not False or effective['headless'] or not effective['enable_cameras']
                or effective['livestream'] != 0 or effective['xr'] or effective['launcher_gpu'] != 0
                or effective['renderer_gpu'] != 0 or Path(effective['user_config']).resolve() != Path(args.private_user_config)):
            raise ReferenceConfigurationError('Effective startup configuration differs')
        from _cr12_policy_startup_recovery import sample_post_app
        recovery = sample_post_app(settings, omni.appwindow.get_default_app_window())
        recorder.result['policy_startup_recovery'] = recovery; recorder.save()
        if not recovery['passed']: raise ReferenceConfigurationError('Window startup condition differs')
        run_reference(args, frozen, recorder, app, resources)
        runtime = resources['runtime']; summary = runtime.summary()
        recorder.result.update(status='PROBE_FINISHED_PENDING_CLOSEOUT', runtime=summary)
        recorder.save(); recorder.emit('work_done', case_id=case_id)
        exit_code = 0
    except BaseException as exc:
        category = getattr(exc, 'category', 'UNCLASSIFIED_EXCEPTION')
        failure = dict(category=category, type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
        recorder.result['failures'].append(failure)
        recorder.result.update(status='FAILED', classification=category)
        recorder.save(); recorder.emit('work_failed', failure=failure); observer('exception', failure)
    finally:
        close_reference(recorder, resources, app, observer)
        recorder.result['entry_exit_code'] = exit_code; recorder.save()
        observer('exit', dict(exit_code=exit_code))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())

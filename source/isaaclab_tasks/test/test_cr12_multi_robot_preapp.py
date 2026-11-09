"""Original no-instrumentation gate and opt-in, real frozen-input pre-App probe.

The executable probe consumes an already prepared, source-bound preflight. It
does not repair hashes, reserve an attempt, instantiate AppLauncher, or import
Kit. The AppLauncher parser itself is outside this CPU probe.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import run_cr12_carrier_poisson_reference as original
import run_cr12_carrier_transfer as minimal
import _cr12_multi_robot_profile as profile
import _cr12_multi_robot_supervision as admission
import supervise_cr12_carrier_poisson_reference as supervisor
import supervise_cr12_multi_robot_baseline as selector
from _windows_runtime_startup import prepare_windows_runtime_args

ATTEMPT01 = ROOT / 'logs/scan_assignment/20261029_cr12_multi_robot_baseline/attempt_01'
FORBIDDEN = ('capture_plan', 'native_supplement', 'diagnostic_environment',
             'diagnostic_contract', 'closeout_recovery', 'r1_reference',
             'r1_attempt', 'capture_reference')


class MemoryRecorder:
    def __init__(self):
        self.result = {}
        self.saves = 0

    def save(self):
        self.saves += 1


def check_preapp(preflight):
    """Real M2 frozen validator, supervisor argv, and entry pre-App validators.

    This reads the supplied attempt in place and writes no runtime artifact.
    Missing or stale CPU evidence fails in the original validator.
    """
    path = Path(preflight).resolve(strict=True)
    before = path.read_bytes()
    frozen = json.loads(before)
    admission.validate_frozen(frozen)
    assert 'diagnostic_environment' not in frozen
    saved = {k: v for k, v in vars(supervisor).items() if k.isupper()}
    try:
        selector.configure(path.parent.parent)
        command = supervisor.build_command(path.parent, frozen)
    finally:
        for key, value in saved.items():
            setattr(supervisor, key, value)
    values = command[command.index(admission.ENTRY) + 1:]
    recorder = MemoryRecorder()
    checked = minimal.early_preflight(values, path.parent, recorder, {},
        candidate_contract=profile, validator=admission.validate_frozen)
    assert checked == frozen
    assert recorder.result['candidate'] == profile.CANDIDATE
    assert recorder.result['project_native_capture_adapter_loaded'] is False
    assert recorder.result['project_native_capture_resource_present'] is False
    assert recorder.saves > 0

    # Parse only the known supervisor argv with stdlib. This is explicit CPU
    # input reconstruction, not a substituted AppLauncher parser.
    parser = argparse.ArgumentParser()
    for name in ('output-dir', 'preflight'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('case-id', 'run-role', 'device', 'kit_args'):
        parser.add_argument('--' + name, required=True)
    for name in ('enable_cameras', 'info', 'mobile-startup-diagnostics'):
        parser.add_argument('--' + name, action='store_true')
    args = parser.parse_args(values)
    args.headless = False
    args.livestream = -1
    args.xr = False
    args.distributed = False
    minimal.validate_arguments(args, frozen, candidate_contract=profile)
    windows = prepare_windows_runtime_args(args, [admission.ENTRY, *values])
    assert windows['requested_backend'] == 'D3D12'
    assert args.kit_args.split().count('--/app/vulkan=false') == 1
    assert path.read_bytes() == before
    loaded = [name for name in sys.modules
              if name.split('.')[0] in ('omni', 'carb', 'isaacsim', 'isaaclab', 'pxr')]
    assert not loaded, loaded
    return dict(status='PASS', preflight=str(path),
        preflight_sha256=hashlib.sha256(before).hexdigest(), command=command,
        actual_functions=['validate_frozen', 'build_command', 'early_preflight',
                          'reject_execution_instrumentation', 'validate_arguments',
                          'prepare_windows_runtime_args'],
        recorder_writes='MEMORY_ONLY', requested_backend=windows['requested_backend'],
        app_launcher_parser_executed=False, app_launcher_imported=False,
        forbidden_imports=loaded, apps_created=0, physics_steps=0,
        original_preflight_unchanged=True)


class MultiRobotPreAppRejectionTests(unittest.TestCase):
    def test_original_gate_rejects_empty_declaration_and_accepts_absence(self):
        frozen = json.loads((ATTEMPT01 / 'preflight.json').read_text(encoding='utf-8'))
        self.assertEqual(frozen['diagnostic_environment'], {})
        with self.assertRaisesRegex(ValueError, 'Independent execution cannot inherit'):
            original.reject_execution_instrumentation(frozen, [])
        clean = copy.deepcopy(frozen)
        del clean['diagnostic_environment']
        self.assertIsNone(original.reject_execution_instrumentation(clean, []))
        self.assertEqual(frozen['diagnostic_environment'], {})
        self.evidence = dict(actual_original_reject=True, actual_failed_input=True,
            absent_declaration_accepted=True, production_gate_unchanged=True,
            frozen_source_validator_exercised=False, apps_created=0)

    def test_old_and_m2_candidates_keep_all_forbidden_fields(self):
        for candidate in (profile.CANDIDATE, original.off_execution.CANDIDATE):
            self.assertIsNone(original.reject_execution_instrumentation({'candidate': candidate}, []))
            for key in FORBIDDEN:
                with self.subTest(candidate=candidate, key=key):
                    with self.assertRaisesRegex(ValueError, 'Independent execution cannot inherit'):
                        original.reject_execution_instrumentation({'candidate': candidate, key: {}}, [])

    def test_environment_and_command_diagnostic_bans_are_unchanged(self):
        for key in original.off_execution.DIAGNOSTIC_ENV_KEYS:
            with self.subTest(environment_key=key), patch.dict(os.environ, {key: ''}):
                with self.assertRaisesRegex(ValueError, 'Diagnostic environment must be removed'):
                    original.reject_execution_instrumentation({}, [])
        for token in ('--cupti', 'CUDA_LOG_FILE=test', 'CUDA_LAUNCH_BLOCKING=1',
                      '--profiler', '--/app/fastShutdown=true'):
            with self.subTest(argument=token):
                with self.assertRaisesRegex(ValueError, 'Uninstrumented execution received'):
                    original.reject_execution_instrumentation({}, [token])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--preflight', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    options = parser.parse_args()
    if options.report.exists():
        raise FileExistsError(options.report)
    result = check_preapp(options.preflight)
    with options.report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({k: result[k] for k in ('status', 'preflight', 'apps_created')}))

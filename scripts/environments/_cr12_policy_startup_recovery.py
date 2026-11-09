"""Fixed task-private window candidate and read-only post-App verification.

The supported appwindow keys come from the installed 1.1.9 SETTINGS.md and
IAppWindow.h. This is a bounded recovery candidate, not a root-cause claim.
Importing this module does not import Isaac/Kit/torch or change any settings.
"""
from __future__ import annotations

import json

CANDIDATE = 'explicit_window_placement_and_restore_cli_v1'
SETTINGS = {
    '/app/window/x': 64,
    '/app/window/y': 64,
    '/app/window/maximized': False,
    '/persistent/app/window/width': 1440,
    '/persistent/app/window/height': 900,
    '/persistent/app/window/maximized': False,
}


def recovery_manifest():
    return {
        'candidate': CANDIDATE,
        'kit_tokens': ['--'+key+'='+('false' if value is False else str(value))
                       for key, value in SETTINGS.items()],
        'expected_settings': dict(SETTINGS),
        'expected_native_size': [1440, 900],
        'scope': 'per-App CLI geometry/normal-state override; source private config and old DPI settings retained',
        'root_cause_status': 'UNKNOWN',
    }


def validate_manifest(value):
    # JSON type equality is intentional: True must not pass an integer field.
    if json.dumps(value, sort_keys=True, allow_nan=False) != json.dumps(recovery_manifest(), sort_keys=True):
        raise ValueError('Startup recovery candidate differs from the frozen bounded candidate')


def validate_entry_tokens(args, frozen):
    if 'startup_recovery' not in frozen:
        return  # Previously accepted private entry behaviour remains available.
    manifest = frozen['startup_recovery']
    validate_manifest(manifest)
    tokens = args.kit_args.split()
    for token in manifest['kit_tokens']:
        prefix = token.split('=', 1)[0]+'='
        if tokens.count(token) != 1 or sum(value.startswith(prefix) for value in tokens) != 1:
            raise ValueError('Missing, repeated or conflicting recovery argument: '+prefix)


def sample_post_app(settings, window):
    """Only getters; no resize, setting mutation, update, render or simulation."""
    values = {key: settings.get(key) for key in SETTINGS}
    size = [window.get_width(), window.get_height()]
    maximized = window.is_maximized()
    checks = {key: type(values[key]) is type(expected) and values[key] == expected
              for key, expected in SETTINGS.items()}
    checks['native_size_1440x900'] = all(type(v) is int for v in size) and size == [1440, 900]
    checks['native_not_maximized'] = maximized is False
    return {'candidate': CANDIDATE,
        'sample_boundary': 'AppLauncher returned, before policy Host construction; not creation-time settings',
        'read_only': True, 'composed_settings': values, 'native_size': size,
        'native_maximized': maximized, 'checks': checks, 'passed': all(checks.values()),
        'root_cause_status': 'UNKNOWN'}


def record_post_app(args, recorder):
    frozen = json.loads(args.policy_preflight.read_text(encoding='utf-8-sig'))
    if 'startup_recovery' not in frozen:
        return
    validate_entry_tokens(args, frozen)
    import carb
    import omni.appwindow
    record = sample_post_app(carb.settings.get_settings(), omni.appwindow.get_default_app_window())
    recorder.result['policy_startup_recovery'] = record
    recorder.save()
    recorder.emit('policy_startup_recovery_verified', passed=record['passed'], candidate=CANDIDATE)
    if not record['passed']:
        raise RuntimeError('Frozen startup recovery candidate differs at the post-App boundary')

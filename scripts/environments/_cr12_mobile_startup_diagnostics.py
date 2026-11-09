"""Explicit mobile-only, read-only startup observations; no Isaac imports.

Setting observations are NOT values consumed at native window creation. The
settings API is used only if the original AppLauncher import already loaded it.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time

SCHEMA = 'cr12_mobile_startup_diagnostics_v1'
KEYS = ('/app/window/width', '/app/window/height', '/app/window/x', '/app/window/y',
        '/app/window/maximized', '/app/window/scaleToMonitor', '/app/window/dpiScaleOverride',
        '/persistent/app/window/width', '/persistent/app/window/height',
        '/persistent/app/window/maximized', '/app/renderer/resolution/width',
        '/app/renderer/resolution/height', '/app/vulkan', '/app/userConfigPath', '/log/file')
MODULES = ('isaaclab.app', 'isaacsim', 'isaacsim.simulation_app', 'omni.kit.app',
           'carb.settings', 'torch', 'numpy', '_cr12_lifecycle_host', '_cr12_mobile_native')


def typed(value):
    """Detach Namespace contents before AppLauncher mutates its __dict__."""
    if value is None or type(value) in (bool, int, float, str):
        result = value
    elif isinstance(value, Path):
        result = str(value)
    elif isinstance(value, (list, tuple)):
        result = [typed(item) for item in value]
    elif isinstance(value, dict):
        result = {str(key): typed(item) for key, item in value.items()}
    else:
        result = 'UNKNOWN'
    return {'type': type(value).__name__, 'value': result}


class StartupDiagnostics:
    def __init__(self, path):
        self.path = Path(path)
        self.stream = self.path.open('x', encoding='utf-8', buffering=1)
        self.lock = threading.RLock()
        self.sequence = 0
        self.errors = []
        self.settings = None
        self.subscriptions = []
        self.subscribed = False
        self.closed = False

    def emit(self, event, **details):
        with self.lock:
            row = dict(schema=SCHEMA, sequence=self.sequence, event=event,
                       utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       unix_seconds=time.time(), monotonic_seconds=time.monotonic(),
                       pid=os.getpid(), python_thread_id=threading.get_ident(),
                       native_thread_id=threading.get_native_id(), **details)
            self.stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False)+'\n')
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.sequence += 1

    def unknown(self, phase, error):
        text = type(error).__name__+': '+str(error)
        self.errors.append({'phase': phase, 'error': text})
        try:
            self.emit('observation_unavailable', phase=phase, status='UNKNOWN', error=text)
        except Exception:
            # An auxiliary write error must never replace the application error.
            try:
                print('[mobile startup diagnostic unavailable] '+phase+': '+text, file=sys.stderr, flush=True)
            except Exception:
                pass

    def read_setting(self, key):
        try:
            value = self.settings.get(key)
            return dict(status='UNKNOWN' if value is None else 'OBSERVED', **typed(value))
        except Exception as error:
            return {'status': 'UNKNOWN', 'error': type(error).__name__+': '+str(error)}

    def observe_settings(self, boundary, *, subscribe=False):
        if self.settings is None:
            module = sys.modules.get('carb.settings')
            if module is None:
                self.emit('settings_unavailable', boundary=boundary, status='UNKNOWN',
                          reason='carb.settings not already loaded; diagnostic does not import it')
                return
            self.settings = module.get_settings()
        self.emit('settings_snapshot', boundary=boundary,
                  values={key: self.read_setting(key) for key in KEYS},
                  meaning='Observed settings database; native consumption instant UNKNOWN')
        if subscribe and not self.subscribed:
            self.subscribed = True
            for key in KEYS:
                def changed(item, event_type, observed_key=key):
                    try:
                        self.emit('setting_change', key=observed_key, change_type=str(event_type),
                                  observed_value=self.read_setting(observed_key),
                                  native_window_consumed_value='UNKNOWN')
                    except Exception as error:
                        self.unknown('settings_callback', error)
                try:
                    handle = self.settings.subscribe_to_node_change_events(key, changed)
                    self.subscriptions.append((handle, changed))
                    self.emit('setting_subscription', key=key, status='REGISTERED')
                except Exception as error:
                    self.unknown('subscribe:'+key, error)

    def private_snapshot(self, path):
        path = Path(path)
        data = path.read_bytes()
        config = json.loads(data.decode('utf-8-sig'))
        selected = {}
        for key in KEYS:
            value = config
            for part in key.strip('/').split('/'):
                if not isinstance(value, dict) or part not in value:
                    value = None
                    break
                value = value[part]
            selected[key] = typed(value)
        self.emit('private_file_snapshot', path=str(path), sha256=hashlib.sha256(data).hexdigest(),
                  values=selected, meaning='file content only; merged/native values UNKNOWN')

    def __call__(self, stage, details=None):
        if self.closed:
            return
        details = {} if details is None else details
        try:
            args = details.get('args')
            row = {key: typed(value) for key, value in details.items() if key != 'args'}
            row['modules'] = {key: {'loaded': key in sys.modules,
                                   'file': getattr(sys.modules.get(key), '__file__', None)} for key in MODULES}
            if args is not None:
                row['parameters'] = {key: typed(value) for key, value in vars(args).items()}
                row['parameter_container_type'] = type(args).__name__
            self.emit('milestone', stage=stage, **row)
            if stage == 'args_parsed' and args is not None:
                self.private_snapshot(args.private_user_config)
            if stage in ('app_launcher_import_after', 'constructor_begin', 'constructor_return', 'app_ready'):
                self.observe_settings(stage, subscribe=stage == 'app_launcher_import_after')
            if stage in ('app_close_begin', 'exit'):
                self.unsubscribe()
            if stage == 'exit':
                self.emit('diagnostic_end', observation_errors=self.errors)
                self.stream.close()
                self.closed = True
        except Exception as error:
            self.unknown(stage, error)

    def unsubscribe(self):
        handles, self.subscriptions = self.subscriptions, []
        for handle, callback in handles:
            try:
                self.settings.unsubscribe_to_change_events(handle)
            except Exception as error:
                self.unknown('unsubscribe', error)


def bootstrap(argv):
    """Called by the mobile script only, before its normal shared imports.

    The supervisor has already prepared an actual attempt directory. Do not
    create directories or an App when a caller merely asks for help/imports.
    """
    if '--mobile-startup-diagnostics' not in argv:
        return None
    positions = [index for index, token in enumerate(argv) if token == '--output-dir']
    if len(positions) != 1 or positions[0]+1 >= len(argv):
        raise ValueError('Diagnostic requires one explicit --output-dir')
    output = Path(argv[positions[0]+1]).resolve(strict=True)
    root = Path(__file__).resolve().parents[2] / 'logs/scan_assignment/20261010_cr12_native_root_move_scan'
    if output.parent != root or output.name not in ('attempt_02', 'attempt_03', 'attempt_04'):
        raise ValueError('Diagnostic output must be an authorized mobile recovery attempt')
    observer = StartupDiagnostics(output / 'startup_diagnostics.jsonl')
    observer('entry_begin', {'argv': list(argv), 'executable': sys.executable})
    return observer

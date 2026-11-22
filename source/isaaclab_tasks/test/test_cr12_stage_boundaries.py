"""Exercise the actual Stage callback block with a deferred CPU event source."""
import ast
import inspect
import json
import os
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'scripts/environments'))
import run_cr12_carrier_transfer as carrier
from _cr12_compact_closeout_io import CompactRecorder


def callback_block(recorder, demo, manager, stage):
    # Execute the same nested callbacks and registration statements without
    # constructing Kit or consuming an outer update in the test process.
    body = ast.parse(inspect.getsource(carrier.candidate_outer_steps)).body[0].body
    first = next(i for i, node in enumerate(body) if isinstance(node, ast.Assign)
                 and ast.unparse(node.targets[0]) == 'stage_sequence')
    end = next(i for i in range(first, len(body)) if isinstance(body[i], ast.While))
    wrapper = ast.parse('def register():\n    pass').body[0]
    wrapper.body = body[first:end] + ast.parse('return loading').body
    omni = Mock()
    omni.usd.get_context.return_value.get_stage.return_value = stage
    subscribe = omni.kit.app.get_app.return_value.get_update_event_stream.return_value.create_subscription_to_pop
    scope = dict(vars(carrier), recorder=recorder, demo=demo, demos=SimpleNamespace(Manager=manager),
                 frozen={'observation_selection': 'layout-b-training'}, resources={}, omni=omni,
                 observer=Mock(), shared=Mock(), settings=object(), physx=object(),
                 runtime=SimpleNamespace(run_instance_id='cpu-episode'))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[wrapper], type_ignores=[])),
                 carrier.__file__, 'exec'), scope)
    loading = scope['register']()
    manager.open_new_stage.assert_called_once()
    subscribe.assert_called_once()
    return manager.open_new_stage.call_args.args[1], subscribe.call_args.args[0], loading


def test_stage_boundary_order_and_persistence(tmp_path):
    recorder = CompactRecorder(tmp_path, 'cpu')
    def phases():
        rows = [json.loads(line) for line in (tmp_path/'entry_trace.jsonl').read_text().splitlines()]
        return [row for row in rows if row['event'] == 'stage_boundary']
    demo, manager, stage = Mock(), Mock(), object()
    manager.open_new_stage.side_effect = lambda *_: check_last('STAGE_OPEN_REQUEST')
    demo.create.side_effect = lambda *_: check_last('DEMO_CREATE_ENTERED')
    demo.update.side_effect = lambda *_: check_last('FIRST_SOURCE_UPDATE_ENTERED')
    def check_last(name):
        assert phases()[-1]['phase'] == name
    event = SimpleNamespace(payload={'dt': 1/120})
    try:
        opened, update, loading = callback_block(recorder, demo, manager, stage)
        assert update(event) is None
        assert opened(True, None) is None
        assert loading == dict(done=True, stage=stage, error=None)
        assert update(event) is None and update(event) is None
        demo.create.assert_called_once_with(stage)
        demo.update.assert_called_once()
        rows = phases()
        assert [r['phase'] for r in rows] == [
            'STAGE_OPEN_REQUEST', 'STAGE_OPEN_REQUEST_RETURNED', 'OPENED_CALLBACK_ENTERED',
            'DEMO_CREATE_ENTERED', 'DEMO_CREATE_RETURNED', 'FIRST_SOURCE_UPDATE_ENTERED',
            'FIRST_SOURCE_UPDATE_RETURNED']
        assert [r['sequence'] for r in rows] == list(range(1, 8))
        assert [r['stage_python_id'] for r in rows] == ['NOT_AVAILABLE']*3 + [hex(id(stage))]*4
        assert all(a['monotonic_ns'] <= b['monotonic_ns'] for a, b in zip(rows, rows[1:]))
        assert all((r['namespace'], r['pid'], r['python_thread_id'], r['native_thread_id']) ==
                   ('cpu-episode', os.getpid(), threading.get_ident(), threading.get_native_id()) for r in rows)
    finally:
        recorder.trace.close()


def test_trace_failure_preserves_callback_error():
    recorder, demo = Mock(), Mock()
    recorder.row.side_effect = OSError('trace unavailable')
    cause = RuntimeError('create failed')
    demo.create.side_effect = cause
    opened, update, loading = callback_block(recorder, demo, Mock(), object())
    assert opened(True, None) is None
    assert update(SimpleNamespace(payload={'dt': 1/120})) is None
    assert loading['done'] and loading['error'] is cause
    assert recorder.row.call_args.args[0]['phase'] == 'DEMO_CREATE_ENTERED'
    demo.update.assert_not_called()

"""Sequential ownership with real CPU threads; every physics/native port is fake."""
from __future__ import annotations
import copy
from pathlib import Path
import queue
import sys
import threading
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))
import _cr12_carrier_reference_runtime as rr
import _cr12_sequential_legacy_runtime as sequential
import test_cr12_fabric_off_runtime as old
from test_cr12_carrier_reference_runtime import Fixture as OriginalFixture


class Worker:
    """Keep two real threads alive so OS thread-id reuse cannot fake migration."""
    def __init__(self):
        self.commands = queue.Queue()
        self.thread = threading.Thread(target=self.loop)
        self.thread.start()
    def loop(self):
        while True:
            task = self.commands.get()
            if task is None:
                return
            function, finished, errors = task
            try:
                function()
            except BaseException as exc:
                errors.append(exc)
            finally:
                finished.set()
    def call(self, function):
        finished, errors = threading.Event(), []
        self.commands.put((function, finished, errors))
        if not finished.wait(3):
            raise AssertionError('SYNTHETIC CPU worker did not return')
        if errors:
            raise errors[0]
    def close(self):
        self.commands.put(None)
        self.thread.join(3)
        if self.thread.is_alive():
            raise AssertionError('SYNTHETIC worker leaked')


class Fixture(old.Fixture):
    def __init__(self, *, expected_phase='OUTSIDE_STEP'):
        with patch.object(old, 'FabricOffTargetRuntime', sequential.SequentialLegacyRuntime):
            super().__init__(expected_phase=expected_phase)
        self.playing = True
        self.runtime._identity_check = lambda: dict(copy.deepcopy(self.current_identity), playing=self.playing)
        self.values['get_masses'] = np.array([[300000.]], dtype=np.float32)
        self.values['get_inertias'] = np.array([[500000000., 0., 0., 0., 272500000., 0., 0., 0., 272500000.]], dtype=np.float32)
    def step(self):
        self.physics(outside=True)


def complete_fixture(*, migrate=False, stopped=True):
    """Reusable synthetic trace for the independent supervisor validator."""
    f = Fixture()
    if migrate:
        workers = [Worker(), Worker()]
        try:
            for index in range(6):
                workers[index % 2].call(f.step)
        finally:
            for worker in workers:
                worker.close()
    else:
        for _ in range(6):
            f.step()
    if stopped:
        f.demo.on_simulation_event('STOPPED')
    return f


class SequentialLegacyRuntimeTests(unittest.TestCase):
    def assert_released(self, f):
        guard = f.runtime.summary()['sequential_guard']
        self.assertIsNone(guard['active_owner'])
        self.assertFalse(guard['lock_locked'])
        self.assertFalse(guard['legacy_busy'])
        self.assertEqual(guard['deferred_failures_pending'], 0)
        self.assertEqual(guard['deferred_cleanups_pending'], 0)
        return guard

    def test_same_and_migrated_serial_full_original_protocol(self):
        for migrated in (False, True):
            with self.subTest(migrated=migrated):
                f = complete_fixture(migrate=migrated)
                result = f.runtime.summary()
                self.assertEqual(result['status'], rr.PASS, result['first_failure'])
                self.assertTrue(result['sequential_contract_complete'])
                self.assertEqual((result['protocol_callbacks'], result['responses'], result['holds'], result['measured_intervals']), (6, 3, 2, 5))
                self.assertEqual((f.native_setters, result['target_attempts'], result['target_returns']), (3, 3, 3))
                self.assertEqual([v['target'][0][0] for v in f.runtime.submitted_inputs], list(rr.EXPECTED_X))
                self.assertEqual(result['source_calls'], dict(create=1, tensor_start=1, target=3))
                self.assertEqual(f.frontends, ['numpy'])
                self.assertEqual(f.rigid_creations, ['/World/MovingBody'])
                entries = [r for r in f.rows if r['event'] == 'sequential_legacy_entry']
                exits = [r for r in f.rows if r['event'] == 'sequential_legacy_exit']
                self.assertEqual((len(entries), len(exits)), (6, 6))
                self.assertEqual(result['sequential_guard']['thread_migrations'], 5 if migrated else 0)
                for i, (entry, end) in enumerate(zip(entries, exits)):
                    self.assertEqual(entry['owner_token'], end['owner_token'])
                    self.assertEqual(entry['clock'], end['clock'])
                    self.assertEqual(entry['python_thread_id'], end['python_thread_id'])
                    self.assertEqual(entry['native_thread_id'], end['native_thread_id'])
                    self.assertTrue(end['physics_identity_unchanged'])
                    self.assertTrue(entry['observed_identity']['playing'])
                    if i:
                        self.assertLess(exits[i-1]['monotonic_ns'], entry['monotonic_ns'])
                        self.assertEqual(entry['previous_exit_sequence'], i)
                sealed = f.runtime.sealed_probe['sequential_guard']
                self.assertEqual((sealed['accepted_entries'], sealed['completed_exits']), (6, 5))
                self.assertEqual(sealed['active_owner']['owner_token'], 6)
                self.assertFalse(sealed['complete'])
                self.assertFalse(sealed['stop_request_pending'])
                self.assertIsNone(sealed['stop_queued_monotonic_ns'])
                self.assertEqual(len(f.stop_requests), 1)
                for row in f.rows:
                    if row['event'] == 'native_parameter':
                        self.assertEqual(row['identity'], f.runtime.identity)
                        self.assertNotIn('playing', row['identity'])
                self.assert_released(f)

    def test_foreign_overlap_returns_without_waiting_for_native_or_journal(self):
        for location in ('native', 'journal'):
            with self.subTest(location=location):
                f = Fixture(); entered, release = threading.Event(), threading.Event()
                def wait_owner():
                    entered.set()
                    if not release.wait(3):
                        raise AssertionError('SYNTHETIC owner wait expired')
                if location == 'native':
                    f.setter_mutation = lambda world: wait_owner()
                else:
                    f.journal_mutation = lambda row, world: wait_owner() if row['event'] == 'target_before' else None
                owner = threading.Thread(target=f.step)
                owner.start()
                self.assertTrue(entered.wait(3))
                before_rows, before_getters = len(f.rows), len(f.getters)
                contender = threading.Thread(target=lambda: f.demo._on_physics_step(rr.NATIVE_DT))
                try:
                    contender.start(); contender.join(.5)
                    self.assertFalse(contender.is_alive(), 'contender waited for owner or journal')
                    self.assertEqual((len(f.rows), len(f.getters)), (before_rows, before_getters))
                    self.assertTrue(f.runtime._target_closed)
                    self.assertIsNone(f.runtime.sealed_probe, 'foreign thread sealed owner state')
                finally:
                    release.set(); owner.join(3); contender.join(3)
                self.assertFalse(owner.is_alive())
                self.assertEqual(f.runtime.first_failure['message'], 'TRUE_REENTRANCY')
                self.assertEqual(f.native_setters, int(location == 'native'))
                self.assertEqual(f.runtime.summary()['true_reentrancy'], 'OBSERVED')
                self.assert_released(f)

    def test_same_thread_reentry_is_rejected_without_releasing_outer_owner(self):
        f = Fixture()
        snapshots = []
        def nested(world):
            token = world.runtime._seq_owner
            world.demo._on_physics_step(rr.NATIVE_DT)
            snapshots.append((world.runtime._seq_owner is token, world.runtime._seq_lock.locked()))
        f.setter_mutation = nested
        f.step()
        self.assertEqual(snapshots, [(True, True)])
        self.assertEqual(f.native_setters, 1)
        self.assertEqual(f.runtime.first_failure['message'], 'TRUE_REENTRANCY')
        self.assert_released(f)

    def test_exception_finally_and_failed_exit_recording_release_once(self):
        for where in ('getter', 'entry_record', 'exit_record'):
            with self.subTest(where=where):
                f = Fixture()
                if where == 'getter':
                    f.fail_getter = 'get_transforms'
                else:
                    event = 'sequential_legacy_entry' if where == 'entry_record' else 'sequential_legacy_exit'
                    def broken(row, world):
                        if row['event'] == event:
                            raise OSError('SYNTHETIC durable failure')
                    f.journal_mutation = broken
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assert_released(f)
                prior = f.native_setters
                f.step()
                self.assertEqual(f.native_setters, prior)
                if where == 'exit_record':
                    self.assertEqual(f.runtime._seq_exits, 0)
                    self.assertTrue(f.runtime._seq_exit_errors)

    def test_stale_busy_owner_or_exit_sequence_never_auto_cleared(self):
        for kind in ('busy', 'owner', 'exit'):
            with self.subTest(kind=kind):
                f = Fixture()
                if kind == 'busy': f.runtime._legacy_busy = True
                elif kind == 'owner': f.runtime._seq_owner = dict(python_thread_id=-1, owner_token=99, accepted_sequence=99, native_thread_id=-1)
                else: f.runtime._seq_last_exit = 1
                f.step()
                self.assertEqual(f.native_setters, 0)
                self.assertEqual(f.runtime.first_failure['message'], 'STALE_OR_INCOMPLETE_GUARD')
                self.assertFalse(f.runtime.summary()['sequential_contract_complete'])
                if kind == 'busy': self.assertTrue(f.runtime._legacy_busy)
                if kind == 'owner': self.assertIsNotNone(f.runtime._seq_owner)
                self.assertFalse(f.runtime._seq_lock.locked())

    def test_migrated_thread_does_not_excuse_repeated_or_skipped_clock(self):
        for kind in ('repeat', 'skip'):
            with self.subTest(kind=kind):
                f = Fixture(); workers = [Worker(), Worker()]
                try:
                    workers[0].call(f.step)
                    before = len(f.getters)
                    if kind == 'repeat': workers[1].call(lambda: f.demo._on_physics_step(rr.NATIVE_DT))
                    else:
                        f.physics(legacy=False, outside=True)
                        workers[1].call(f.step)
                    self.assertEqual(len(f.getters), before)
                    self.assertEqual(f.native_setters, 1)
                    self.assertIn('PHASE_OR_GENERATION_VIOLATION', f.runtime.first_failure['message'])
                    self.assert_released(f)
                finally:
                    for worker in workers: worker.close()

    def test_stage_play_view_and_phase_changes_reject(self):
        for kind in ('stage', 'generation', 'playing', 'view', 'view_valid', 'phase'):
            with self.subTest(kind=kind):
                f = Fixture(); f.step()
                if kind == 'stage': f.current_identity['stage_id'] += 1
                elif kind == 'generation': f.current_identity['generation'] += 1
                elif kind == 'playing': f.playing = False
                elif kind == 'view': f.runtime.native = copy.copy(f.native)
                elif kind == 'view_valid': f.sim.is_valid = False
                if kind == 'phase': f.physics(outside=False)
                else: f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.native_setters, 1)
                self.assert_released(f)

    def test_getter_setter_cross_clock_and_dispatch_tail_view_are_rejected(self):
        for kind in ('getter_clock', 'setter_clock', 'getter_view', 'tail_view'):
            with self.subTest(kind=kind):
                f = Fixture()
                if kind == 'getter_clock': f.cross_getter = 'get_transforms'
                elif kind == 'setter_clock': f.setter_mutation = lambda w: w.runtime.on_pre(rr.NATIVE_DT)
                elif kind == 'getter_view':
                    f.journal_mutation = lambda r,w: setattr(w.runtime, 'native', copy.copy(w.native)) if r['event'] == 'native_getter_partial' else None
                else:
                    original = f.runtime.callback
                    def tail(*args):
                        original(*args); f.runtime.native = copy.copy(f.native)
                    f.runtime.callback = tail
                f.step()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assert_released(f)
                self.assertTrue(any(r['event'] in ('native_getter_partial','target_return') for r in f.rows))

    def test_stopped_cleanup_retains_original_context_and_overlap_never_executes_cleanup(self):
        normal = complete_fixture(stopped=False)
        worker = Worker(); observed = []
        try:
            def stopped_call():
                caller = (threading.get_ident(), threading.get_native_id())
                normal.runtime.observe_stopped(lambda: observed.append(
                    (caller, (threading.get_ident(), threading.get_native_id()), normal.runtime._seq_owner)))
            worker.call(stopped_call)
        finally:
            worker.close()
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0][0], observed[0][1])
        self.assertIsNone(observed[0][2])
        cleaned = next(row for row in normal.rows if row['event'] == 'source_STOPPED_cleanup')
        self.assertEqual(cleaned['cleanup_python_thread_id'], cleaned['sequential_cleanup_request']['python_thread_id'])
        self.assertEqual(cleaned['cleanup_native_thread_id'], cleaned['sequential_cleanup_request']['native_thread_id'])
        self.assertTrue(cleaned['cleanup_context_retained'])
        self.assertTrue(normal.runtime._stopped)
        self.assert_released(normal)

        f = Fixture(); entered, release = threading.Event(), threading.Event()
        f.setter_mutation = lambda w: (entered.set(), release.wait(3))
        owner = threading.Thread(target=f.step); owner.start(); self.assertTrue(entered.wait(3))
        cleanups = []
        stopped = threading.Thread(target=lambda: f.runtime.observe_stopped(lambda: cleanups.append(threading.get_ident())))
        try:
            stopped.start(); stopped.join(.5)
            self.assertFalse(stopped.is_alive(), 'STOPPED contender waited for native owner')
            self.assertEqual(cleanups, [])
            self.assertTrue(f.runtime._target_closed)
            late = threading.Thread(target=lambda: f.demo._on_physics_step(rr.NATIVE_DT))
            late.start(); late.join(.5); self.assertFalse(late.is_alive())
        finally:
            release.set(); owner.join(3); stopped.join(3)
        self.assertEqual(cleanups, [])
        self.assertEqual(f.native_setters, 1)
        before = f.native_setters
        f.demo._on_physics_step(rr.NATIVE_DT)
        self.assertEqual(f.native_setters, before)
        self.assertFalse(f.runtime._stopped)
        self.assertIn('cleanup NOT_EXECUTED', f.runtime.first_failure['message'])
        rejected = [row for row in f.rows if row['event'] == 'source_STOPPED_cleanup_not_executed']
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]['cleanup_status'], 'NOT_EXECUTED')
        self.assertFalse(any(row['event'] == 'source_STOPPED_cleanup' for row in f.rows))
        self.assertEqual(len(f.runtime.summary()['sequential_guard']['cleanup_rejections']), 1)
        self.assertGreaterEqual(f.runtime.drain_legacy_callbacks, 2)
        self.assert_released(f)

    def test_external_failure_defers_seal_while_native_owner_is_active(self):
        f = Fixture(); entered, release = threading.Event(), threading.Event()
        f.setter_mutation = lambda w: (entered.set(), release.wait(3))
        owner = threading.Thread(target=f.step); owner.start(); self.assertTrue(entered.wait(3))
        try:
            f.runtime.abort(rr.ReferenceFailure('REFERENCE_CONFIGURATION_NOT_ESTABLISHED', 'SYNTHETIC external native error'))
            self.assertIsNone(f.runtime.sealed_probe)
            self.assertTrue(f.runtime._target_closed)
        finally:
            release.set(); owner.join(3)
        self.assertEqual(f.runtime.first_failure['message'], 'SYNTHETIC external native error')
        self.assertIsNotNone(f.runtime.sealed_probe)
        self.assert_released(f)

    def test_queued_reentry_precedes_later_owner_exception(self):
        f = Fixture()
        def reject_then_raise(world):
            contender = threading.Thread(target=lambda: world.demo._on_physics_step(rr.NATIVE_DT))
            contender.start(); contender.join(.5)
            self.assertFalse(contender.is_alive())
            raise RuntimeError('SYNTHETIC later native exception')
        f.setter_mutation = reject_then_raise
        f.step()
        self.assertEqual(f.runtime.first_failure['message'], 'TRUE_REENTRANCY')
        self.assertTrue(any(row.get('message') == 'SYNTHETIC later native exception'
                            for row in f.runtime.secondary_errors))
        self.assert_released(f)

    def test_actual_stop_follows_durable_exit_release_and_is_sent_once(self):
        for failure in (False, True):
            with self.subTest(failure=failure):
                f = Fixture(); observed = []
                def actual_stop(reason):
                    observed.append((f.runtime._seq_owner, f.runtime._seq_lock.locked(),
                                     f.runtime._seq_exits, f.rows[-1]['event']))
                    f.playing = False
                    f.stop_requests.append(reason)
                f.runtime._seq_actual_request_stop = actual_stop
                if failure:
                    f.fail_getter = 'get_transforms'
                for _ in range(1 if failure else 6):
                    f.step()
                self.assertEqual(observed, [(None, False, 1 if failure else 6, 'sequential_legacy_exit')])
                guard = self.assert_released(f)
                self.assertTrue(guard['stop_requested'])
                self.assertTrue(guard['stop_request_returned'])
                self.assertFalse(guard['stop_request_pending'])
                f.runtime.abort('SYNTHETIC later abort')
                self.assertEqual(len(observed), 1)
                requests = [row for row in f.rows if row['event'] == 'sequential_stop_requested']
                self.assertEqual(len(requests), 1)
                exits = [row for row in f.rows if row['event'] == 'sequential_legacy_exit']
                self.assertGreaterEqual(requests[0]['issued_monotonic_ns'], exits[-1]['monotonic_ns'])

    def test_stop_delivery_contender_returns_without_duplicate_or_wait(self):
        f = Fixture(); entered, release = threading.Event(), threading.Event()
        calls = []
        def actual(reason):
            calls.append(reason); entered.set()
            if not release.wait(3): raise AssertionError('SYNTHETIC stop timeout')
        f.runtime._seq_actual_request_stop = actual
        f.runtime._target_closed = True
        f.runtime._queue_stop('SYNTHETIC sealed request')
        owner = threading.Thread(target=f.runtime._flush_stop)
        contender = threading.Thread(target=f.runtime._flush_stop)
        owner.start(); self.assertTrue(entered.wait(3))
        try:
            contender.start(); contender.join(.5)
            self.assertFalse(contender.is_alive())
            self.assertEqual(calls, ['SYNTHETIC sealed request'])
        finally:
            release.set(); owner.join(3); contender.join(3)
        self.assertFalse(owner.is_alive())
        f.runtime._flush_stop()
        rows = [row for row in f.rows if row['event'] == 'sequential_stop_requested']
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['issued_after_owner_release'])
        self.assertFalse(f.runtime._seq_stop_delivery_lock.locked())

    def test_close_latch_is_rechecked_after_successful_owner_acquire(self):
        f = Fixture(); lock = f.runtime._seq_lock
        class CloseOnAcquire:
            def acquire(self, blocking=True):
                f.runtime._target_closed = True
                return lock.acquire(blocking=blocking)
            def release(self): return lock.release()
            def locked(self): return lock.locked()
        f.runtime._seq_lock = CloseOnAcquire()
        f.step()
        self.assertEqual(f.runtime._seq_entries, 0)
        self.assertEqual(f.native_setters, 0)
        self.assertEqual(f.runtime.drain_legacy_callbacks, 1)
        self.assertIsNone(f.runtime.first_failure)
        self.assertTrue(any(row['event'] == 'late_legacy_no_target' for row in f.rows))
        self.assert_released(f)

    def test_exit_native_thread_mismatch_and_stop_callback_failure_are_not_pass(self):
        for kind in ('exit_thread', 'stop_error'):
            with self.subTest(kind=kind):
                f = Fixture()
                if kind == 'exit_thread':
                    original = f.runtime.callback
                    value = [101]
                    def tail(*args):
                        original(*args); value[0] = 102
                    f.runtime.callback = tail
                    with patch.object(sequential.threading, 'get_native_id', side_effect=lambda: value[0]):
                        f.step()
                    exit_row = next(r for r in f.rows if r['event'] == 'sequential_legacy_exit')
                    self.assertFalse(exit_row['thread_identity_unchanged'])
                else:
                    calls = []
                    def broken(reason):
                        calls.append(reason); raise RuntimeError('SYNTHETIC stop failure')
                    f.runtime._seq_actual_request_stop = broken
                    for _ in range(6): f.step()
                    self.assertEqual(len(calls), 1)
                    self.assertFalse(f.runtime.summary()['sequential_guard']['stop_request_returned'])
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertFalse(f.runtime.summary()['sequential_contract_complete'])
                self.assert_released(f)

    def test_old_default_thread_rejection_and_physical_response_gate_unchanged(self):
        for factory in (OriginalFixture, old.Fixture):
            with self.subTest(factory=factory.__module__):
                f = factory(); f.physics()
                thread = threading.Thread(target=f.physics)
                thread.start(); thread.join(3)
                self.assertFalse(thread.is_alive())
                self.assertEqual(f.runtime.first_failure['message'], 'Legacy reentry or thread changed')
                self.assertNotIn('sequential_guard', f.runtime.summary())
        f = Fixture(); f.no_response = True
        f.step(); f.step()
        self.assertEqual(f.runtime.first_failure['category'], 'REFERENCE_RESPONSE_NOT_OBSERVED')
        self.assertEqual(f.native_setters, 1)
        self.assertEqual(f.runtime.last_observed_callback, 2)
        self.assertEqual(f.runtime.interval_evidence[-1]['fd_linear_mps'], [0., 0., 0.])
        self.assert_released(f)


if __name__ == '__main__': unittest.main(verbosity=2)

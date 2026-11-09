"""SYNTHETIC CPU query ports; no native packages, App, or route execution."""
from __future__ import annotations

import copy
import importlib.abc
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))


class _NativeBarrier(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'omni', 'carb', 'isaacsim', 'isaaclab', 'torch', 'pxr',
                                     'warp', 'cupy', 'cuda', 'usdrt'}:
            raise ImportError('CPU_ONLY: '+fullname)


sys.meta_path.insert(0, _NativeBarrier())
import _cr12_root_link_sleep_state as probe
from _cr12_root_body_twist_reread import diagnostic_snapshot
from _cr12_task_station_planar_adapter import TaskStationPlanarNumpyAdapter
from _cr12_mobile_native import GETTERS
from _cr12_asset_math import APPROVED_BODIES
from _cr12_native_time import NATIVE_DT
from test_cr12_mounted_numpy_adapter import Fixture, PD


def context(completed=921):
    clock = dict(pre_count=completed, post_count=completed, pending=0,
        completed_time_s=completed*NATIVE_DT, phase='OUTSIDE_STEP', play_generation=1)
    identity = dict(stage='SYNTHETIC_STAGE', stage_id=47, play_generation=1)
    return dict(clock=clock, owner=dict(clock=copy.deepcopy(clock), owner_token=completed,
        accepted_sequence=completed, python_thread_id=1, observed_identity=copy.deepcopy(identity)),
        identity=identity, view_identity=dict(simulation_view_id='SYNTHETIC_SIM',
        rigid_view_id='SYNTHETIC_CARRIER'))


def pure_fixture():
    root = np.zeros((1, 6), np.float32); root[0, 4] = -.00015
    link = np.zeros((1, 7, 6), np.float32)
    first = {}
    ctx = context()
    for i, (kind, value) in enumerate((('root', root), ('link', link))):
        first[kind] = dict(api=probe.APIS[kind], value=value.copy(),
            packet=diagnostic_snapshot(value)[1],
            raw_ref=dict(event='mounted_native_getter', journal_sequence=10+i),
            before_clock=[921, 921*NATIVE_DT], after_clock=[921, 921*NATIVE_DT])
    scope = dict(profile=probe.PROFILE, attempt_id='SYNTHETIC_ONLY', relative_row=919,
        baseline_completed=2, context=ctx,
        native_sample_ref=dict(event='mounted_native_sample', journal_sequence=20),
        mapping=dict(root_body_index=0, root_path='/agv', articulation_paths=['/agv'],
            body_paths=['/agv']+['/link'+str(i) for i in range(1, 7)]))
    sample = dict(clock=[921, 921*NATIVE_DT], root_com_velocity_w=root[0].astype(np.float64),
        body_com_velocity_w=link[0].astype(np.float64), q=np.zeros(6))
    events = []
    def save(row):
        events.append(copy.deepcopy(row))
        return dict(event=row['event'], journal_sequence=len(events))
    ports = dict(sample=sample, context_now=lambda:copy.deepcopy(ctx),
        query_sleep=lambda stage, path:True, encode_body_path=lambda path:123456,
        durable_save=save)
    return first, scope, ports, events


def adapter_fixture(*, enabled=True, query_sleep=None):
    f = Fixture(); old = f.adapter
    f.adapter = TaskStationPlanarNumpyAdapter(f.sim, f.carrier, info=f.fx.info, model=f.fx.model,
        expected_bodies=APPROVED_BODIES, usd_bodies=f.usd_bodies, configuration=f.configuration,
        selected_pd=PD, ground_path=old.ground_path, clock=f.fx.clock, guard=f.guard,
        record=lambda row:f.rows.append(copy.deepcopy(row)))
    f.fx.tick = 921; f.fx.time = 921*NATIVE_DT
    f.art.values['get_root_velocities'][0, 4] = -.00015
    f.art.values['get_link_velocities'][:] = 0
    f.sleep_calls = []
    def query(stage_id, encoded):
        f.sleep_calls.append((stage_id, encoded))
        return True if query_sleep is None else query_sleep(stage_id, encoded)
    if enabled:
        f.adapter.enable_sleep_state_diagnostic(profile=probe.PROFILE, attempt_id='SYNTHETIC_ONLY',
            query_sleep=query, encode_body_path=lambda path:123456,
            context_now=lambda:context(f.fx.tick),
            event_ref=lambda event:dict(event=event, journal_sequence=len(f.rows)))
    return f, f.adapter.initialize()['first_sample']


class SleepStateCaptureTests(unittest.TestCase):
    def test_actual_true_false_once_original_packets_and_no_extra_native_calls(self):
        for answer in (True, False):
            with self.subTest(answer=answer):
                f, sample = adapter_fixture(query_sleep=lambda *_:answer); a = f.adapter
                packets = copy.deepcopy(a.getter_packets); partial = copy.deepcopy(a.provider.partial_raw_read)
                digest = probe.sample_digest(sample); counts = dict(a.provider.getter_counts)
                calls = list(f.art.calls); sync = f.sim.sync_calls
                def forbidden():
                    raise AssertionError('No added identity/is_valid/getter check permitted')
                a._current_identity = forbidden
                r = a.observe_sleep_state(sample, relative_row=919, baseline_completed=2,
                    native_sample_ref=dict(event='mounted_native_sample', journal_sequence=99))
                self.assertEqual(r['transaction_status'], 'COMPLETE')
                self.assertEqual(r['sleep_state'], 'API_REPORTED_TRUE' if answer else 'API_REPORTED_FALSE')
                self.assertTrue(r['original_guard_allowed']); self.assertTrue(r['context_valid'])
                self.assertTrue(r['original_sample_unchanged']); self.assertIsNone(a.first_failure)
                self.assertEqual(f.sleep_calls, [(47, 123456)])
                self.assertEqual(r['native_counts'], dict(attempted=1, returned=1, exception=0))
                self.assertEqual(a.getter_packets, packets); self.assertEqual(a.provider.partial_raw_read, partial)
                self.assertEqual(a.provider.getter_counts, counts); self.assertEqual(f.art.calls, calls)
                self.assertEqual(probe.sample_digest(sample), digest); self.assertEqual(f.sim.sync_calls, sync)
                self.assertEqual(a.provider.return_buffers, {}); self.assertIsNone(a._root_body_reread)
                self.assertEqual(calls[-8:], list(GETTERS))
                self.assertFalse(r['source_receipt_issued'])
                before = len(f.rows)
                self.assertEqual(a.observe_sleep_state(sample, relative_row=919,
                    baseline_completed=2)['reason'], 'ALREADY_USED')
                self.assertEqual(len(f.rows), before); self.assertEqual(len(f.sleep_calls), 1)

    def test_optional_nonbool_and_exception_allow_original_guard(self):
        for answer in (None, 0, 1, np.bool_(True), 'true', [True], object(), np.array([True])):
            with self.subTest(type=type(answer).__name__, value=str(answer)):
                first, scope, ports, events = pure_fixture()
                ports['query_sleep'] = lambda *_:answer
                r = probe.RootLinkSleepState().observe(first, scope, **ports)
                self.assertEqual(r['sleep_state'], 'UNKNOWN'); self.assertEqual(r['sleep_query'], 'RETURNED')
                self.assertTrue(r['original_guard_allowed']); self.assertTrue(r['context_valid'])
                self.assertEqual(r['counts'], dict(attempted=1, returned=1, exception=0))
                names = [e['event'] for e in events]
                self.assertLess(names.index(probe.EVENT_PREFIX+'returned'), names.index(probe.EVENT_PREFIX+'context'))
                json.dumps(events, allow_nan=False)
        def fail(*_): raise RuntimeError('SYNTHETIC ordinary optional query exception')
        f, sample = adapter_fixture(query_sleep=fail)
        r = f.adapter.observe_sleep_state(sample, relative_row=919, baseline_completed=2)
        self.assertEqual(r['sleep_query'], 'EXCEPTION'); self.assertTrue(r['original_guard_allowed'])
        self.assertEqual(r['native_counts'], dict(attempted=1, returned=0, exception=1))
        self.assertIsNone(f.adapter.first_failure)

    def test_unavailable_binding_is_unknown_without_native_query(self):
        for case in ('query', 'encoder', 'stage', 'owner_stage', 'path', 'encoded_bool', 'encoded_negative', 'encode_error'):
            with self.subTest(case=case):
                first, scope, ports, events = pure_fixture(); calls = []
                ports['query_sleep'] = lambda *args:calls.append(args)
                if case == 'query': ports['query_sleep'] = None
                elif case == 'encoder': ports['encode_body_path'] = None
                elif case == 'stage': scope['context']['identity']['stage_id'] = None
                elif case == 'owner_stage': scope['context']['owner']['observed_identity']['stage_id'] = 48
                elif case == 'path': scope['mapping']['root_path'] = '/wrong'
                elif case == 'encoded_bool': ports['encode_body_path'] = lambda _:True
                elif case == 'encoded_negative': ports['encode_body_path'] = lambda _:-1
                else:
                    def fail(_): raise RuntimeError('SYNTHETIC encoder unavailable')
                    ports['encode_body_path'] = fail
                r = probe.RootLinkSleepState().observe(first, scope, **ports)
                self.assertEqual(r['sleep_query'], 'NOT_AVAILABLE'); self.assertEqual(calls, [])
                self.assertTrue(r['original_guard_allowed']); self.assertTrue(r['context_valid'])
                self.assertEqual(r['counts']['attempted'], 0)

    def test_after_context_changes_preserve_return_but_block_original_guard(self):
        for case in ('clock', 'owner', 'identity', 'view', 'throw'):
            with self.subTest(case=case):
                first, scope, ports, events = pure_fixture(); called = [False]
                def query(*_): called[0] = True; return True
                def current():
                    out = copy.deepcopy(scope['context'])
                    if called[0]:
                        if case == 'clock': out['clock']['post_count'] += 1
                        elif case == 'owner': out['owner']['owner_token'] += 1
                        elif case == 'identity': out['identity']['play_generation'] += 1
                        elif case == 'view': out['view_identity']['rigid_view_id'] = 'CHANGED'
                        else: raise RuntimeError('SYNTHETIC context unavailable')
                    return out
                ports.update(query_sleep=query, context_now=current)
                r = probe.RootLinkSleepState().observe(first, scope, **ports)
                self.assertFalse(r['original_guard_allowed']); self.assertFalse(r['context_valid'])
                self.assertEqual(r['raw_return'], dict(type='builtins.bool', value=True))
                self.assertTrue(any(e['event'].endswith('_returned') for e in events))

    def test_existing_severe_error_and_sample_mutation_are_hard(self):
        for case in ('before', 'after', 'sample'):
            with self.subTest(case=case):
                first, scope, ports, events = pure_fixture(); called = [False]
                def query(*_):
                    called[0] = True
                    if case == 'sample': ports['sample']['q'][0] = 1.
                    return False
                def monitor():
                    if case == 'before' or (case == 'after' and called[0]):
                        raise RuntimeError('SYNTHETIC existing native error monitor')
                ports.update(query_sleep=query, severe_error=monitor)
                r = probe.RootLinkSleepState().observe(first, scope, **ports)
                self.assertFalse(r['original_guard_allowed']); self.assertTrue(r['context_valid'])
                self.assertEqual(called[0], case != 'before')
                self.assertEqual(r['original_sample_unchanged'], case != 'sample')

    def test_persistence_failure_latches_and_never_retries(self):
        for suffix in ('begin', 'returned', 'end'):
            with self.subTest(suffix=suffix):
                first, scope, ports, events = pure_fixture(); save = ports['durable_save']; calls = []
                def fail(row):
                    if row['event'] == probe.EVENT_PREFIX+suffix: raise OSError('SYNTHETIC persistence failure')
                    return save(row)
                ports.update(durable_save=fail, query_sleep=lambda *args:(calls.append(args) or True))
                tx = probe.RootLinkSleepState(); r = tx.observe(first, scope, **ports)
                self.assertFalse(r['original_guard_allowed']); self.assertTrue(tx.used)
                self.assertEqual(len(calls), 0 if suffix == 'begin' else 1)
                self.assertEqual(tx.observe(first, scope, **ports)['reason'], 'ALREADY_USED')
                if suffix != 'begin': self.assertEqual(r['raw_return']['value'], True)

    def test_equal_signedzero_small_difference_and_explicit_domain(self):
        for value in (0., -0., 1e-7):
            with self.subTest(value=value):
                first, scope, ports, events = pure_fixture(); first['root']['value'][:] = 0
                first['root']['value'][0, 4] = value
                r = probe.RootLinkSleepState().observe(first, scope, **ports)
                self.assertEqual(r['triggered'], value != 0.)
                if value == 0.: self.assertEqual(events, [])
        f, sample = adapter_fixture()
        for row in (0, 1, 902, 1024):
            with self.subTest(row=row):
                self.assertEqual(f.adapter.observe_sleep_state(sample, relative_row=row,
                    baseline_completed=2)['reason'], 'OUTSIDE_PARKING_DOMAIN')
        self.assertEqual(f.sleep_calls, [])

    def test_invalid_original_evidence_cannot_query(self):
        for case in ('profile', 'baseline', 'index', 'clock', 'ref', 'shape', 'finite'):
            with self.subTest(case=case):
                first, scope, ports, events = pure_fixture()
                if case == 'profile': scope['profile'] = 'OLD_PROFILE'
                elif case == 'baseline': scope['baseline_completed'] = 3
                elif case == 'index': scope['mapping']['root_body_index'] = 7
                elif case == 'clock': first['root']['after_clock'][0] -= 1
                elif case == 'ref': first['root']['raw_ref'] = {}
                elif case == 'shape': first['link']['value'] = np.zeros((1, 6), np.float32)
                else: first['root']['value'][0, 0] = np.nan
                with self.assertRaises(ValueError): probe.RootLinkSleepState().observe(first, scope, **ports)
                self.assertEqual(events, [])

    def test_default_off_and_reread_mutually_exclusive(self):
        f, sample = adapter_fixture(enabled=False); calls = list(f.art.calls)
        self.assertEqual(f.adapter.observe_sleep_state(sample, relative_row=919,
            baseline_completed=2)['reason'], 'DISABLED')
        self.assertEqual(f.art.calls, calls); self.assertEqual(f.adapter.provider.return_buffers, {})
        from _cr12_root_body_twist_reread import PROFILE as OLD_PROFILE
        for order in ('sleep_first', 'reread_first'):
            with self.subTest(order=order):
                f = Fixture(); a = f.adapter
                base = dict(attempt_id='SYNTHETIC_ONLY', context_now=context,
                    event_ref=lambda event:dict(event=event, journal_sequence=1))
                sleep = lambda:a.enable_sleep_state_diagnostic(profile=probe.PROFILE,
                    query_sleep=lambda *_:True, encode_body_path=lambda _:123456, **base)
                old = lambda:a.enable_root_body_reread(profile=OLD_PROFILE, **base)
                first, second = (sleep, old) if order == 'sleep_first' else (old, sleep)
                first()
                with self.assertRaises(ValueError): second()


if __name__ == '__main__':
    unittest.main()

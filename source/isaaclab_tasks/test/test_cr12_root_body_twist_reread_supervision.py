"""SYNTHETIC local diagnostic records and short original review ports only.

The local record builder does not claim a 919-step route or authenticate the
entire source contract. review_transaction is deliberately tested at its narrow
post-source-reconstruction boundary. No full trajectory or old raw is replayed.
"""
from __future__ import annotations

from collections import defaultdict
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'scripts/environments'), str(Path(__file__).parent)]
# Installs the explicit forbidden-native-import barrier before project imports.
import test_cr12_root_body_twist_reread_capture as capture
import test_cr12_root_body_twist_reread_runtime as runtime_tests
import _cr12_root_body_twist_reread_supervision as h
from _cr12_mobile_native import RootMotionWriter


def records(*, mode='source_fail'):
    """One real adapter acquisition/transaction; synthetic boundary metadata."""
    f = capture.Fixture()
    f.fx.tick = 921; f.fx.time = 921*capture.NATIVE_DT
    f.art.values['get_root_velocities'][:] = 0.
    f.art.values['get_root_velocities'][0, 4] = np.float32(-1e-7 if mode=='source_pass' else -.00015)
    f.art.values['get_link_velocities'][:] = 0.
    ctx = capture.context()
    # Actual owner admission adds the observed PLAY fact; runtime.identity
    # remains the static Stage/scene/generation identity.
    ctx['owner'].update(identity=dict(ctx['identity'], playing=True),
        view_identity=copy.deepcopy(ctx['view_identity']))
    rows = []
    def emit(row):
        row = copy.deepcopy(row)
        row.update(journal_sequence=len(rows)+1, legacy_owner_token=921, legacy_accepted_sequence=921)
        rows.append(row)
    emit(dict(event='task_station_planar_admission', clock=dict(post_count=2, completed_time_s=2*capture.NATIVE_DT)))
    emit(dict(event='sequential_legacy_entry', **copy.deepcopy(ctx['owner'])))
    original = f.adapter
    adapter = capture.TaskStationPlanarNumpyAdapter(f.sim, f.carrier, info=f.fx.info, model=f.fx.model,
        expected_bodies=capture.APPROVED_BODIES, usd_bodies=f.usd_bodies, configuration=f.configuration,
        selected_pd=capture.PD, ground_path=original.ground_path, clock=f.fx.clock, guard=f.guard, record=emit)
    f.adapter = adapter
    adapter.enable_root_body_reread(profile=h.contract.CANDIDATE, attempt_id='SYNTHETIC_ONLY',
        context_now=lambda:copy.deepcopy(ctx),
        event_ref=lambda event:dict(event=event, journal_sequence=len(rows)))
    sample = adapter.initialize()['first_sample']
    emit(dict(event='mounted_native_sample', sample=capture.probe.plain(sample), clock=copy.deepcopy(ctx['clock'])))
    native_ref = dict(event='mounted_native_sample', journal_sequence=len(rows), clock=list(sample['clock']))
    if mode == 'native_error': f.fail_getter = 'get_link_velocities'
    elif mode == 'invalid_return': f.art.values['get_link_velocities'] = None
    else:
        def repair_link_return(name, fixture):
            if name == 'get_link_velocities':
                fixture.art.values[name][:] = fixture.art.values['get_root_velocities'][:, None, :]
        f.getter_mutation = repair_link_return
    transaction = adapter.observe_root_body_reread(sample, relative_row=919, baseline_completed=2,
        native_sample_ref=native_ref)
    guard = dict(root_body_status='NOT_RUN', writer_status='NOT_RUN', error=None)
    error = None
    source = None
    if transaction['transaction_status'] == 'COMPLETE':
        writer = RootMotionWriter.__new__(RootMotionWriter)
        writer.check_counts = defaultdict(int, identity=0, root_body=0)
        writer.maxima = {}
        writer.provider = adapter.provider
        before = dict(writer.check_counts)
        try:
            RootMotionWriter._check_spatial(writer, sample)
        except Exception as exc:
            error = dict(type=type(exc).__name__, message=str(exc), category=exc.category,
                details=copy.deepcopy(exc.details))
            guard = dict(root_body_status='FAILED', writer_status='FAILED', writer_checks_before=before,
                writer_checks_after=dict(writer.check_counts), error=copy.deepcopy(error))
        else:
            # The outer source/route review is a separate caller. This local
            # positive fixture supplies its certificate as a declared input.
            guard = dict(root_body_status='PASSED', writer_status='PASSED', writer_checks_before=before,
                writer_checks_after=dict(writer.check_counts), error=None)
            source = dict(clock=list(sample['clock']), fixture='SYNTHETIC_OUTER_SOURCE_PREVALIDATED')
    else:
        error = dict(type='ReferenceFailure', message='Fixed diagnostic reread was partial; original writer was not executed',
            category='ROOT_BODY_TWIST_REREAD_INCONCLUSIVE', details=copy.deepcopy(transaction['error']))
    rt = runtime_tests.fragment()
    rt._reread_cache = adapter.root_body_reread_summary()
    rt._reread_trigger_clock = list(sample['clock'])
    rt._reread_last_row = 919
    rt._reread_original_guard = guard
    rt._reread_source_status = 'COMPLETE' if source is not None else 'PARTIAL'
    rt._reread_endpoint = source is not None
    rt._reread_execution_error = error
    rt.first_failure = error
    summary = rt._reread_summary()
    evidence = dict(status='COMPLETE' if source is not None else 'PARTIAL', sample=capture.probe.plain(sample),
        source_receipt=source, error=error, root_body_twist_reread=copy.deepcopy(summary))
    emit(dict(event='mounted_drive_evidence_sample', evidence=evidence, clock=copy.deepcopy(ctx['clock'])))
    adapter.release_root_body_reread_buffers()
    entry = dict(runtime=dict(root_body_twist_reread=summary, mounted_backend=dict(identity=copy.deepcopy(adapter.identity))))
    return entry, rows, [sample], [rows[-1]], Path('SYNTHETIC_ONLY')


def review(bundle):
    return h.review_transaction(*bundle)


def event(bundle, suffix):
    return next(row for row in bundle[1] if row['event']==capture.probe.EVENT_PREFIX+suffix)


def add_earlier_difference(bundle):
    """Add a declared earlier caller-authenticated group, without long replay."""
    entry, rows, samples, decisions, attempt = bundle
    previous = copy.deepcopy(samples[0])
    previous['clock'] = [920, 920*capture.NATIVE_DT]
    previous['root_com_velocity_w'][:] = 0.
    previous['root_com_velocity_w'][0] = 1e-7
    previous['body_com_velocity_w'][:] = 0.
    insertion = next(i for i,r in enumerate(rows) if r.get('event')=='mounted_native_call'
        and r.get('api')=='update_articulations_kinematic')
    cutoff = rows[insertion]['journal_sequence']
    def shift(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if key == 'journal_sequence' and type(item) is int and item >= cutoff: value[key] += 9
                else: shift(item)
        elif isinstance(value, list):
            for item in value: shift(item)
    # Deep-copy sharing means the summary and decision must be shifted once.
    shift(rows)
    entry['runtime']['root_body_twist_reread'] = copy.deepcopy(decisions[0]['evidence']['root_body_twist_reread'])
    extra = [dict(event='mounted_native_call', scope='simulation',
        api='update_articulations_kinematic', journal_sequence=cutoff)]
    for i, api in enumerate(h.planar.native.GETTERS, 1):
        extra.append(dict(event='mounted_native_getter', scope='articulation', api=api,
            before_clock=previous['clock'], after_clock=previous['clock'], journal_sequence=cutoff+i))
    rows[insertion:insertion] = extra
    samples.insert(0, previous)
    decisions.insert(0, dict(evidence=dict(status='COMPLETE', sample=capture.probe.plain(previous))))


class RereadSupervisionTests(unittest.TestCase):
    def test_observed_play_identity_and_static_context_remain_distinct(self):
        original = records()
        ctx = event(original, 'begin')['scope']['context']
        owner = next(row for row in original[1] if row['event']=='sequential_legacy_entry')
        self.assertNotIn('playing', ctx['identity'])
        self.assertIs(owner['identity']['playing'], True)
        self.assertEqual(ctx['owner']['identity'], owner['identity'])
        self.assertTrue(review(original)['independently_verified'])
        for mode in ('playing_false', 'static_stage_changed', 'owner_identity_changed'):
            with self.subTest(mode=mode):
                value = copy.deepcopy(original)
                owner = next(row for row in value[1] if row['event']=='sequential_legacy_entry')
                if mode == 'playing_false':
                    owner['identity']['playing'] = False
                for row in value[1]:
                    context = row.get('scope', {}).get('context') if isinstance(row.get('scope'), dict) else None
                    if context is None:
                        continue
                    if mode == 'playing_false':
                        context['owner']['identity']['playing'] = False
                    elif mode == 'static_stage_changed':
                        context['identity']['stage'] = 'CHANGED_STAGE'
                    else:
                        context['owner']['identity']['stage'] = 'CHANGED_OWNER_STAGE'
                with self.assertRaisesRegex(ValueError, 'actual admitted owner/Stage/view/PLAY boundary'):
                    review(value)

    def test_complete_transaction_keeps_original_partial_source_failure(self):
        bundle = records()
        result = review(bundle)
        self.assertTrue(result['independently_verified'])
        self.assertEqual(result['transaction_status'], 'COMPLETE')
        self.assertEqual(result['original_source_status'], 'PARTIAL')
        self.assertEqual(result['original_guard']['root_body_status'], 'FAILED')
        self.assertFalse(result['diagnostic_endpoint'])
        self.assertEqual(result['extra_getters'], 2)
        self.assertTrue(result['comparisons']['R1_minus_L1_AGV']['exact_equal'])
        self.assertFalse(result['comparisons']['R0_minus_L0_AGV']['exact_equal'])
        self.assertEqual(result['canonical_source'], 'NOT_SELECTED')

    def test_small_difference_endpoint_does_not_claim_full_original_route(self):
        result = review(records(mode='source_pass'))
        self.assertTrue(result['diagnostic_endpoint'])
        self.assertEqual(result['original_source_status'], 'COMPLETE')
        self.assertLess(result['first_read_consistency_cpu']['max_abs'], 1e-4)
        self.assertNotIn('protocol_complete', result)
        self.assertEqual(result['trigger_row'], 919)

    def test_native_exception_and_invalid_return_remain_partial_no_second_getter(self):
        for mode in ('native_error', 'invalid_return'):
            with self.subTest(mode=mode):
                result = review(records(mode=mode))
                self.assertEqual(result['transaction_status'], 'PARTIAL')
                self.assertEqual(result['original_source_status'], 'PARTIAL')
                self.assertEqual(result['original_guard']['writer_status'], 'NOT_RUN')
                self.assertEqual(result['native_counts']['root']['attempted'], 0)
                self.assertEqual(result['extra_getters'], 1)

    def test_first_read_copy_owner_sequence_and_clock_tampering_rejected(self):
        original = records()
        for mode in ('missing_first', 'overwrite', 'clock', 'owner', 'native_ref', 'mapping', 'sample_digest'):
            with self.subTest(mode=mode):
                value = copy.deepcopy(original); begin = event(value, 'begin')
                if mode == 'missing_first': del begin['first']['link']
                elif mode == 'overwrite': value[3][0]['evidence']['sample']['body_com_velocity_w'][0][4] = .1
                elif mode == 'clock': begin['first']['root']['after_clock'][0] += 1
                elif mode == 'owner': begin['legacy_owner_token'] -= 1
                elif mode == 'native_ref': begin['scope']['native_sample_ref']['journal_sequence'] = 1
                elif mode == 'mapping': begin['scope']['mapping']['root_body_index'] = 1
                else: begin['sample_sha256'] = '0'*64
                with self.assertRaises((ValueError, KeyError)):
                    review(value)

    def test_extra_call_order_update_physics_and_earlier_difference_rejected(self):
        original = records()
        for mode in ('second_round', 'order', 'physics', 'update', 'earlier_difference', 'port_count', 'native_count'):
            with self.subTest(mode=mode):
                value = copy.deepcopy(original); rows = value[1]
                attempts = [r for r in rows if r['event'].endswith('_attempt')]
                if mode == 'second_round':
                    extra = copy.deepcopy(attempts[0]); extra['journal_sequence'] = len(rows)+1; rows.append(extra)
                elif mode == 'order': attempts[0]['kind'] = 'root'
                elif mode in ('physics', 'update'):
                    buffer = event(value, 'buffer')
                    buffer['event'] = 'physics_pre' if mode == 'physics' else 'mounted_native_call'
                    if mode == 'update': buffer.update(scope='simulation', api='update_articulations_kinematic')
                elif mode == 'earlier_difference': add_earlier_difference(value)
                elif mode == 'port_count': event(value, 'end')['counts']['link']['attempted'] = 0
                else: event(value, 'native_counts')['native_counts']['root']['attempted'] = 0
                if mode == 'earlier_difference':
                    with self.assertRaisesRegex(ValueError, 'earlier in-range'):
                        review(value)
                else:
                    with self.assertRaises((ValueError, KeyError)):
                        review(value)

    def test_reread_equality_never_restores_original_source_or_error(self):
        original = records()
        for mode in ('source_restored', 'guard_pass', 'error_erased', 'summary_equal'):
            with self.subTest(mode=mode):
                value = copy.deepcopy(original)
                summary = value[0]['runtime']['root_body_twist_reread']
                ev = value[3][0]['evidence']
                if mode == 'source_restored': ev['source_receipt'] = {'fake':'not_authorized'}
                elif mode == 'guard_pass': summary['original_guard']['root_body_status'] = 'PASSED'
                elif mode == 'error_erased': ev['error'] = None
                else: event(value, 'end')['comparisons']['R0_minus_L0_AGV']['exact_equal'] = True
                with self.assertRaises(ValueError): review(value)

    def test_no_trigger_short_actual_callback_and_raw_pipeline(self):
        import test_cr12_task_station_parking_observation_supervision as old
        with patch.object(old, 'c', h.contract), patch.object(old.observation_runtime, 'c', h.contract):
            attempt, entry, outer, fixture = old.actual_records(self)
        result = h.raw_checks(entry, attempt, shared=old.shared)
        self.assertEqual(result['errors'], [], result)
        self.assertEqual(result['root_body_twist_reread']['trigger_status'], 'NOT_REACHED')
        self.assertEqual(result['root_body_twist_reread']['extra_getters'], 0)
        self.assertFalse(any(row['event'].startswith(capture.probe.EVENT_PREFIX) for row in fixture.rows))

    def test_direct_final_candidate_binding_limits_and_stop_outcome(self):
        frozen = dict(prior_parking_reference={n:h.planar.sha(h.PRIOR/n) for n in h.REFERENCE_FILES},
            reread_design_reference={n:h.planar.sha(h.DESIGN/n) for n in h.DESIGN_FILES})
        self.assertTrue(h.read_prior(frozen))
        self.assertEqual((h.contract.LIMITS['apps'], h.contract.LIMITS['cumulative_tree_s']), (2, 1800))
        raw = dict(root_body_twist_reread=review(records()), protocol_complete=False, errors=[])
        value = h.outcome({'runtime':{}}, dict(transfer_validation=raw, advance_allowed=False,
            all_owned_processes_exited=True, remaining_owned_pids=[]))
        self.assertTrue(value['diagnostic_success'])
        self.assertFalse(value['original_business_complete'])
        self.assertFalse(value['actual_arm_enable'])
        self.assertTrue(value['milestone_stop_required'])
        self.assertFalse(value['engineering_recovery_eligible'])
        changed = copy.deepcopy(frozen); changed['reread_design_reference']['cpu_results_03.json'] = '0'*64
        with self.assertRaises(ValueError): h.read_prior(changed)


if __name__ == '__main__':
    unittest.main(verbosity=2)

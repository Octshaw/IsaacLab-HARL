"""Small authenticated synthetic streams, independent of execution fixtures.

These tests prove reviewer discrimination, not an old or current Kit schedule.
No cpu_support, task namespace, native objects, or old raw are imported/read.
"""
from __future__ import annotations
import copy
from pathlib import Path
import sys
import tempfile
import unittest
from _cr12_compact_evidence import TrackedDurableJournal
from _cr12_multi_robot_stream import review_stream
from _cr12_multi_robot_handoff_review import HandoffReviewSink

PREFIX='@actual_exit_prefix'


def clock(pre,post=None):
    post=pre if post is None else post
    return dict(pre_count=pre,post_count=post,pending=pre-post,started_time_s=pre/120,
        completed_time_s=post/120,dt_s=1/120,event_sequence=pre+post,
        phase='OUTSIDE_STEP' if pre==post else 'BETWEEN_PRE_AND_POST',
        last_public_event='post' if pre==post and pre else 'pre' if pre else None,
        play_generation=1,scene='/SyntheticOnly')


def stream_rows(*,blocks=3,zero=True,delayed=True):
    rows=[];outer=0;collected=finalized=0;Ak=None;last_exit=None
    def add(event,**payload):rows.append(dict(event=event,**copy.deepcopy(payload)))
    def state():return dict(collected=collected,finalized=finalized,Ak_identity=Ak,waiting_main=collected==12)
    def zero_outer(c):
        nonlocal outer
        outer+=1;add('m2_outer_enter',outer_id=outer,pre_clock=c)
        add('m2_outer_return',outer_id=outer,pre_clock=c,post_clock=c,target_clock=c)
        if c['post_count']==0:add('m2_main_service_skip',outer_id=outer,clock=c,reason='NO_NATIVE_SOURCE_YET')
        else:
            add('m2_main_service_enter',outer_id=outer,clock=c,exit=last_exit,**state())
            add('m2_main_service_done',outer_id=outer,clock=c,**state())
        add('m2_next_update_permitted',outer_id=outer,clock=c,reason='ZERO_PHYSICS',**state())
    if zero:zero_outer(clock(0))
    for step in range(1,blocks*12+2):
        outer+=1;c=clock(step);before=clock(step-1)
        add('m2_outer_enter',outer_id=outer,pre_clock=before)
        add('physics_pre',clock=clock(step,step-1),callback_dt_s=1/120)
        # Some returned updates have begun native work but have not reached
        # post/callback. Others return after the complete callback release.
        lag=delayed and step in (13,25)
        if lag:
            pending=clock(step,step-1)
            add('m2_outer_return',outer_id=outer,pre_clock=before,post_clock=pending,target_clock=pending)
            add('m2_handoff_wait_begin',outer_id=outer,target_pre=step,clock=pending)
        add('physics_post',clock=c,callback_dt_s=1/120)
        add('sequential_legacy_entry',clock=c,owner_token=step,accepted_sequence=step)
        add('m2_source_boundary',clock=[step,step/120])
        if step>1:
            add('m2_interval',physics_step=step,physics_time=step/120);collected+=1
        add('sequential_legacy_exit',clock=c,owner_token=step,accepted_sequence=step,
            body_complete=True,release_pending=True)
        last_exit=dict(clock=c,owner_token=step,accepted_sequence=step,callback_outer_id=outer,durable_prefix=PREFIX)
        add('m2_callback_released',outer_id=outer,clock=c,exit=last_exit,
            owner_absent=True,lock_locked=False,legacy_busy=False)
        if lag:add('m2_handoff_wait_end',outer_id=outer,target_pre=step,clock=c,outcome='READY',waited_seconds=.01)
        else:add('m2_outer_return',outer_id=outer,pre_clock=before,post_clock=c,target_clock=c)
        add('m2_main_service_enter',outer_id=outer,clock=c,exit=last_exit,**state())
        terminal=step==blocks*12+1
        if collected==12:
            add('m2_block_complete',block_index=finalized+1,Ak_identity=Ak,end_step=step,
                intervals=[dict(physics_step=n) for n in range(step-11,step+1)],terminal=terminal)
            finalized+=1;Ak=None
        if terminal:
            add('m2_terminal_ack',count=1,physics_added=0)
            add('probe_sealed',probe={'raw_evidence_ref':'@actual_current_prefix'})
            add('m2_next_update_blocked',outer_id=outer,reason='TERMINAL',clock=c,**state())
        else:
            if Ak is None:
                Ak=1000+finalized;collected=0
                add('m2_block_begin',block_index=finalized+1,source_step=step,Ak_identity=Ak)
            if step==1:add('m2_business_origin',physics_step=step,physics_time=step/120,Ak_identity=Ak)
            add('m2_main_service_done',outer_id=outer,clock=c,**state())
            add('m2_next_update_permitted',outer_id=outer,clock=c,reason='CURRENT_BOUNDARY_SERVICED',**state())
            if zero and step==2:zero_outer(c)
    return rows


def check_rows(rows,*,required=True):
    identity={'scope':'EXPLICIT_SYNTHETIC_HANDOFF_REVIEW_ONLY'}
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'synthetic.jsonl';journal=TrackedDurableJournal(path,identity=identity)
        last_exit=None
        def resolve(value):
            if value==PREFIX:return copy.deepcopy(last_exit)
            if value=='@actual_current_prefix':return journal.snapshot_prefix()
            if isinstance(value,dict):return {k:resolve(v) for k,v in value.items()}
            if isinstance(value,list):return [resolve(v) for v in value]
            return value
        for row in rows:
            receipt=journal.write(resolve(copy.deepcopy(row)),return_prefix=True)
            if row['event']=='sequential_legacy_exit':last_exit=receipt
        journal.close();sink=HandoffReviewSink(required=required)
        result=review_stream(path,identity=identity,sinks=(sink,),require_seal=False)
        return result,result['sinks'][0]


class TestHandoffReview(unittest.TestCase):
    def test_three_d12_terminal_and_delayed_native_with_zero_physics(self):
        result,sink=check_rows(stream_rows())
        self.assertTrue(result['integrity_verified'],result)
        self.assertTrue(sink['verified'],sink['errors']);self.assertTrue(sink['complete'])
        self.assertEqual((sink['finalized'],sink['intervals'],sink['physics_post']),(3,36,37))
        self.assertEqual(sink['event_counts']['m2_handoff_wait_begin'],2)
        self.assertEqual(sink['event_counts']['m2_main_service_skip'],1)
        self.assertEqual(sink['retained_source_payloads'],0)
        self.assertLessEqual(len(sink['boundary_tail']),48)
        self.assertFalse(sink['runtime_readiness_predicate_used'])
        self.assertNotIn('cpu_support',sys.modules)
        self.assertFalse(any(n=='isaaclab_tasks' or n.startswith('isaaclab_tasks.') for n in sys.modules))

    def test_missing_entire_schema_and_each_required_relation_are_rejected(self):
        _,old=check_rows([dict(event='legacy_only')],required=False)
        self.assertTrue(old['verified']);self.assertFalse(old['observed'])
        _,new=check_rows([dict(event='legacy_only')],required=True)
        self.assertFalse(new['verified'])
        for event in ('m2_outer_enter','m2_outer_return','m2_callback_released','m2_source_boundary',
                'sequential_legacy_exit','m2_main_service_enter','m2_main_service_done',
                'm2_next_update_permitted','m2_block_complete','m2_block_begin','m2_terminal_ack'):
            with self.subTest(missing=event):
                rows=[r for r in stream_rows() if r['event']!=event]
                _,sink=check_rows(rows);self.assertFalse(sink['verified'],event)

    def test_stale_release_forged_prefix_wrong_outer_and_counter_claims(self):
        modes=('stale_clock','wrong_owner','wrong_callback_outer','forged_prefix','main_clock',
            'lying_finalized','lying_Ak','early_permission','duplicate_service','fake_skip','missing_interval')
        for mode in modes:
            with self.subTest(mode=mode):
                rows=stream_rows(blocks=2);release=next(r for r in rows if r['event']=='m2_callback_released')
                service=next(r for r in rows if r['event']=='m2_main_service_enter')
                done=next(r for r in rows if r['event']=='m2_main_service_done')
                if mode=='stale_clock':release['exit']['clock']=clock(0)
                elif mode=='wrong_owner':release['exit']['owner_token']+=1
                elif mode=='wrong_callback_outer':release['exit']['callback_outer_id']-=1
                elif mode=='forged_prefix':release['exit']['durable_prefix']={'schema':'forged'}
                elif mode=='main_clock':service['clock']=clock(0)
                elif mode=='lying_finalized':done['finalized']+=1
                elif mode=='lying_Ak':done['Ak_identity']=666
                elif mode=='early_permission':
                    i=rows.index(done);permit=rows.pop(i+1);rows.insert(i,permit)
                elif mode=='duplicate_service':rows.insert(rows.index(done),copy.deepcopy(service))
                elif mode=='fake_skip':service.update(event='m2_main_service_skip',reason='NO_NATIVE_SOURCE_YET')
                else:rows.remove(next(r for r in rows if r['event']=='m2_interval'))
                _,sink=check_rows(rows);self.assertFalse(sink['verified'],mode)

    def test_extra_native_interval_and_thirteenth_before_finalize_rejected(self):
        rows=stream_rows(blocks=2)
        i=next(i for i,r in enumerate(rows) if r['event']=='m2_main_service_enter' and r['clock']['post_count']==13)
        rows.insert(i,dict(event='physics_pre',clock=clock(14,13),callback_dt_s=1/120))
        _,sink=check_rows(rows);self.assertFalse(sink['verified'])
        self.assertTrue(any('multiple intervals' in e['message'] or 'Thirteenth' in e['message'] for e in sink['errors']))

    def test_failure_close_does_not_require_future_source_or_admission(self):
        rows=stream_rows(blocks=1)
        i=next(i for i,r in enumerate(rows) if r['event']=='m2_main_service_enter')
        rows=rows[:i]
        last=rows[-1];outer=last['outer_id'];c=last['post_clock']
        rows.extend([dict(event='failure',message='synthetic requested stop'),
            dict(event='m2_next_update_blocked',outer_id=outer,clock=c,reason='STOP_OR_FAILURE')])
        _,sink=check_rows(rows);self.assertTrue(sink['verified'],sink['errors']);self.assertFalse(sink['complete'])
        rows.append(dict(event='m2_outer_enter',outer_id=outer+1,pre_clock=c))
        _,sink=check_rows(rows);self.assertFalse(sink['verified'])

    def test_original_exit_can_finish_after_failure_block_or_stop_then_seal(self):
        original=stream_rows(blocks=1)
        i=next(i for i,r in enumerate(original) if r['event']=='sequential_legacy_exit')
        exit_row=original[i];release=original[i+1];outer=release['outer_id'];c=exit_row['clock']
        returned=original[i+2]
        for cause in ('failure','later_seal','unconfirmed_stop'):
            with self.subTest(cause=cause):
                rows=copy.deepcopy(original[:i])
                if cause=='failure':rows.append(dict(event='failure',message='synthetic stop during callback'))
                rows.extend([returned,dict(event='m2_next_update_blocked',outer_id=outer,
                    reason='STOP_OR_FAILURE',clock=c),exit_row,release])
                if cause=='later_seal':rows.append(dict(event='probe_sealed',probe={'raw_evidence_ref':'@actual_current_prefix'}))
                _,sink=check_rows(rows)
                self.assertEqual(sink['verified'],cause!='unconfirmed_stop',sink['errors'])
                self.assertFalse(sink['complete'])

    def test_atomic_exit_receipt_is_not_the_later_writer_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            journal=TrackedDurableJournal(Path(temp)/'atomic.jsonl',identity={'scope':'SYNTHETIC_ONLY'})
            self.assertEqual(journal.write(dict(event='first')),1)
            receipt=journal.write(dict(event='sequential_legacy_exit'),return_prefix=True)
            self.assertEqual(journal.write(dict(event='later_outer_return')),3)
            self.assertEqual(receipt['last_sequence'],2)
            self.assertEqual(receipt['write_count'],2)
            self.assertNotEqual(receipt['prefix_sha256'],journal.snapshot_prefix()['prefix_sha256'])
            journal.close()


if __name__=='__main__':unittest.main()

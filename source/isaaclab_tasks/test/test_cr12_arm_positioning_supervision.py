"""Independent journal reconstruction, using explicit SYNTHETIC CPU ports."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
sys.path.insert(0,str(Path(__file__).parent))
from test_cr12_arm_positioning_adapter import adapter_fixture,context,next_sample,RawArt
import _cr12_arm_positioning_supervision as review
import _cr12_arm_positioning_session as session


def fixture(*,feedback=True,second=False,failure=None):
    f,s,kw=adapter_fixture();samples=[s]
    def source(sample):
        ref=dict(event='mounted_native_sample',journal_sequence=len(f.rows)+1)
        f.rows.append(dict(event='mounted_native_sample',sample=session.plain(sample)))
        return ref
    kw['source_ref']=source(s)
    f.adapter.begin_arm(s,**kw)
    if failure=='ack':f.arm_failure_event='arm_positioning_commit'
    if failure=='ready':f.arm_failure_event='arm_positioning_commit_ready'
    if failure=='readback':f.target_mismatch=True
    try:f.adapter.submit_arm(s,context=context(f),source_ref=kw['source_ref'],predicted_guard=kw['predicted_guard'])
    except (OSError,RuntimeError):pass
    if feedback and failure is None:
        sample=next_sample(f);samples.append(sample);ref=source(sample)
        f.adapter.capture_arm_targets(sample)
        f.adapter.observe_arm(sample,context=context(f),source_ref=ref)
        if second:f.adapter.submit_arm(sample,context=context(f),source_ref=ref,predicted_guard=kw['predicted_guard'])
    rows=[dict(row,journal_sequence=i) for i,row in enumerate(f.rows,1)]
    return f,samples,kw,rows


def run(f,samples,kw,rows):
    return review.review_transactions(rows,samples,f.adapter.model,kw['request'])


class ArmPositioningSupervisionTests(unittest.TestCase):
    def test_contact_selector_preserves_linear_order_identity_duplicates_and_visible_scope(self):
        indexer=review.planar.mounted._contact_getter_index
        c1=[1,.1];c2=[2,.2]
        def contact(body,clock,seq):
            return dict(event='mounted_contact_sample',body=body,clock=clock,journal_sequence=seq)
        def getter(scope,api,clock,seq):
            return dict(event='mounted_native_getter',scope=scope,api=api,before_clock=clock,journal_sequence=seq)
        rows=[getter('contact:agv','get_contact_force_matrix',c1,1),contact('agv',c1,2),
            getter('contact:agv','get_contact_force_matrix',c2,3),contact('link_1',c1,4),
            getter('contact:agv','get_contact_force_matrix',c1,5),contact('agv',c2,6),
            getter('articulation','get_dof_position_targets',c1,7),
            getter('articulation','get_dof_position_targets',c1,8),dict(event='other',journal_sequence=9)]
        for visible in (rows,rows[2:],list(reversed(rows))):
            index=indexer(visible)
            for clock in (c1,c2,[9,.9]):
                with self.subTest(clock=clock,visible=len(visible)):
                    expected=[r for r in visible if r.get('event')=='mounted_contact_sample' and r['clock']==clock]
                    actual=[r for r in index['contacts_by_clock'].get(tuple(clock),[]) if r['clock']==clock]
                    self.assertEqual(actual,expected)
                    self.assertTrue(all(a is e for a,e in zip(actual,expected)))
                    expected=[r for r in visible if r.get('event')=='mounted_native_getter'
                        and r['scope']=='contact:agv' and r['api']=='get_contact_force_matrix' and r['before_clock']==clock]
                    actual=index['getters_by_key'].get(('contact:agv','get_contact_force_matrix',tuple(clock)),[])
                    self.assertEqual(actual,expected)
                    self.assertTrue(all(a is e for a,e in zip(actual,expected)))
            for body in ('agv','link_1','missing'):
                expected=[r for r in visible if r.get('event')=='mounted_contact_sample' and r['body']==body]
                actual=index['contacts_by_body'].get(body,[])
                self.assertEqual(actual,expected)
                self.assertTrue(all(a is e for a,e in zip(actual,expected)))
        index=indexer(rows)
        self.assertEqual(len(index['getters_by_key'][('articulation','get_dof_position_targets',tuple(c1))]),2)
        self.assertIs(index['events']['other'][0],rows[-1])

    def test_partial_contacts_default_and_reused_index_retain_duplicate_missing_and_value_checks(self):
        f,s,kw=adapter_fixture();f.adapter.read_contacts()
        rows=[copy.deepcopy(r) for r in f.rows if (r.get('event')=='mounted_contact_sample' and r['body']=='agv')
            or (r.get('event')=='mounted_native_getter' and r.get('scope')=='contact:agv')]
        for seq,row in enumerate(rows,1):
            row.update(journal_sequence=seq,legacy_owner_token=s['clock'][0],legacy_accepted_sequence=s['clock'][0])
        entry=dict(carrier_configuration=dict(evidence=dict(geometry=dict(body_paths=f.fx.info['body_paths']))))
        decision=dict(legacy_owner_token=s['clock'][0],journal_sequence=100)
        def check(values,explicit):
            kwargs=dict(candidate_contract=review.contract)
            if explicit:kwargs['contact_index']=review.planar.mounted._contact_getter_index(values)
            return review.planar._partial_contact_failures(entry,values,s,decision,**kwargs)
        self.assertEqual(check(rows,False),([],[]));self.assertEqual(check(rows,True),([],[]))
        for mode in ('duplicate','missing','forbidden','mismatch','owner'):
            with self.subTest(mode=mode):
                values=copy.deepcopy(rows)
                packet=next(r for r in values if r.get('api')=='get_contact_force_matrix')
                contact=next(r for r in values if r['event']=='mounted_contact_sample')
                if mode=='duplicate':values.append(copy.deepcopy(packet))
                elif mode=='missing':values.remove(packet)
                elif mode=='owner':packet['legacy_owner_token']+=1
                else:
                    contact['evidence']['force_matrix'][0][0][0]=float(np.float32(.11))
                    if mode=='forbidden':packet['packet']['values'][0][0][0]=float(np.float32(.11))
                default=check(values,False);indexed=check(values,True)
                self.assertEqual(default,indexed)
                if mode=='forbidden':self.assertEqual(len(default[0]),1);self.assertEqual(default[1],[])
                else:self.assertEqual(default[0],[]);self.assertTrue(default[1])

    def test_active_target_index_keeps_original_sequence_window_and_wrong_clock_duplicate(self):
        f,s,kw,rows=fixture(second=True);transactions=run(f,s,kw,rows)
        decision=dict(evidence=dict(status='COMPLETE',arm_tick=1,sample=session.plain(s[-1]),
            drive_targets=copy.deepcopy(f.adapter.drive_target_samples[-1])))
        review._active_targets(rows,[decision],transactions)
        attempt=next(r for r in rows if r['event']=='mounted_drive_target_attempt'
            and r.get('phase')=='ARM_POSITIONING' and r['kind']=='position')
        raw=next(r for r in rows if r['event']=='mounted_drive_target_raw' and r['kind']=='position'
            and r['evidence']['before_clock']==list(s[-1]['clock']))
        native=next(r for r in rows if r['event']=='mounted_native_getter'
            and r.get('api')=='get_dof_position_targets'
            and attempt['journal_sequence']<r['journal_sequence']<raw['journal_sequence'])
        for mode in ('missing','duplicate_wrong_clock','packet'):
            with self.subTest(mode=mode):
                values=copy.deepcopy(rows)
                found=next(r for r in values if r['journal_sequence']==native['journal_sequence'])
                if mode=='missing':values.remove(found)
                elif mode=='duplicate_wrong_clock':
                    extra=copy.deepcopy(found);extra['before_clock'][0]+=1;values.append(extra)
                else:found['packet']['values'][0][0]+=.01
                with self.assertRaises(ValueError):review._active_targets(values,[decision],transactions)

    def test_arm_native_pair_clocks_bind_exact_original_serial_owner(self):
        from test_cr12_sequential_legacy_runtime import complete_fixture
        import supervise_cr12_carrier_poisson_reference as shared
        fixture=complete_fixture()
        entry=dict(runtime=fixture.runtime.summary(),sealed_probe=fixture.runtime.sealed_probe)
        original=copy.deepcopy(fixture.rows)
        begin=next(r for r in original if r['event']=='sequential_legacy_entry')
        clock=[begin['clock']['post_count'],begin['clock']['completed_time_s']]
        native=dict(event='arm_positioning_target_return',clock=clock,
            legacy_owner_token=begin['owner_token'],legacy_accepted_sequence=begin['accepted_sequence'])
        index=next(i for i,r in enumerate(original) if r['event']=='sequential_legacy_exit')
        original.insert(index,native)
        raw=[dict(r,journal_sequence=i) for i,r in enumerate(original,1)]
        interval=dict(schema=review.contract.CANDIDATE,native_pair_clock=True,callback_limit=6,
            native_dt_s=begin['clock']['dt_s'],time_tolerance_s=review.contract.TIME_TOLERANCE_S)
        def check(rows=raw,policy=interval):
            return shared.sequential_record_checks(entry,'.',raw_rows=rows,interval_contract=policy)
        self.assertTrue(check()['complete'],check())
        for mode in ('count','time','boolean','nonfinite','owner','unknown_schema','old_schema','unknown_event'):
            with self.subTest(mode=mode):
                rows=copy.deepcopy(raw);policy=copy.deepcopy(interval)
                row=next(r for r in rows if r['event']=='arm_positioning_target_return')
                if mode=='count':row['clock'][0]+=1
                elif mode=='time':row['clock'][1]+=review.contract.H
                elif mode=='boolean':row['clock'][0]=True
                elif mode=='nonfinite':row['clock'][1]=float('nan')
                elif mode=='owner':row['legacy_owner_token']+=1
                elif mode=='unknown_schema':policy['schema']='UNKNOWN'
                elif mode=='old_schema':policy['schema']=review.sleep.contract.CANDIDATE
                else:row['event']='unknown_target_return'
                self.assertFalse(check(rows,policy)['complete'])

    def terminal_fixture(self):
        clock=[1625,1625*review.contract.H];stamp=dict(post_count=clock[0],completed_time_s=clock[1],pending=0)
        monitor=dict(status='POSE_REACHED',stable_count=121)
        feedback=dict(command_id=600,clock=clock,monitor=monitor)
        controller=dict(object_id='ACTIVE',generation=600)
        state=dict(phase='POSITIONED',positioned=True,commits=600,feedback_count=600,
            controller=controller,pending=None,camera_requests=0,host_transactions=0,last_feedback=feedback)
        def row(event,seq,**extra):
            return dict(event=event,journal_sequence=seq,clock=stamp,
                legacy_owner_token=1625,legacy_accepted_sequence=1625,**extra)
        source=row('arm_positioning_sample',10,evidence=dict(status='COMPLETE',phase='ARM_POSITIONING',
            arm_tick=600,relative_row=1623,controller=controller,sample={'clock':clock},feedback=feedback))
        endpoint=row('execution_endpoint_state',11,evidence={'native':'SYNTHETIC_FINAL_ENDPOINT'})
        terminal=row('arm_positioning_terminal',12,status='POSITIONED',arm_tick=600,
            physical_stop='STOP_UNCONFIRMED',session=state)
        prefix=dict(schema='cr12_raw_prefix_reference_v1',identity={'profile':review.contract.CANDIDATE},
            last_sequence=12,byte_end=1234,prefix_sha256='SYNTHETIC_ONLY',failure=None)
        runtime=dict(sample_coverage={'last_clock':clock},raw_evidence_ref=prefix,
            static_event_refs={'execution_endpoint_state':dict(event='execution_endpoint_state',journal_sequence=11)},
            execution_endpoint_state_evidence=endpoint['evidence'],arm_positioning=dict(last_source_ref=dict(
                event='arm_positioning_sample',journal_sequence=10,clock=clock)),
            stop_intent=dict(clock=stamp,target_gate_closed=True,reason='arm_positioning_positioned'))
        entry=dict(candidate=review.contract.CANDIDATE,runtime=runtime,sealed_probe=copy.deepcopy(runtime),
            fabric_intervention={'snapshots':{'execution_endpoint':endpoint['evidence']}})
        sealed=row('probe_sealed',13,probe=entry['sealed_probe'])
        transactions=dict(independently_verified=True,transferred=True,positioned=True,commits=600,
            feedback=600,pending=None,transfer=dict(c0=1025,t0=1025*review.contract.H),monitor=monitor,
            controller_id='ACTIVE',controller={'generation':600})
        return entry,[source,endpoint,terminal,sealed],transactions

    def test_terminal_tail_binds_verified_feedback_endpoint_stop_and_seal(self):
        entry,rows,transactions=self.terminal_fixture()
        proof=review.terminal_evidence_checks(entry,rows,transactions)
        self.assertTrue(proof['verified']);self.assertEqual(proof['final_sample_duration'],'NOT_RECORDED')
        for mode in ('missing','clock','owner','ordering','outside_seal','monitor','pending','unverified'):
            with self.subTest(mode=mode):
                e,r,t=copy.deepcopy((entry,rows,transactions))
                if mode=='missing':r.pop(2)
                elif mode=='clock':r[0]['evidence']['sample']['clock']=[1624,1624*review.contract.H]
                elif mode=='owner':r[1]['legacy_owner_token']=1624
                elif mode=='ordering':r[1]['journal_sequence']=9
                elif mode=='outside_seal':r[2]['journal_sequence']=14
                elif mode=='monitor':r[0]['evidence']['feedback']['monitor']={'status':'RUNNING'}
                elif mode=='pending':t['pending']={'command_id':600}
                else:t['independently_verified']=False
                with self.assertRaises(ValueError):review.terminal_evidence_checks(e,r,t)

    def test_arm_private_cleanup_registration_preserves_all_original_conditions(self):
        from test_cr12_compact_closeout_supervision import private_cleanup
        from _cr12_role_aware_closeout import source_cleanup_returned
        entry=dict(candidate=review.contract.CANDIDATE,source_on_shutdown_returned='NOT_CALLED_PRIVATE_EXIT',
            source_exit_cleanup=private_cleanup())
        self.assertTrue(source_cleanup_returned(entry))
        for key in ('subscriptions_released','source_views_released','tensor_restore_returned','tensor_api_released'):
            value=copy.deepcopy(entry);value['source_exit_cleanup'][key]=False
            self.assertFalse(source_cleanup_returned(value))
        value=copy.deepcopy(entry);value['candidate']='UNREGISTERED'
        self.assertFalse(source_cleanup_returned(value))

    def test_arm_terminal_timing_substitution_keeps_other_real_markers_mandatory(self):
        entry,rows,transactions=self.terminal_fixture()
        entry['first_stop_request_monotonic_seconds']=1.
        proof=review.terminal_evidence_checks(entry,rows,transactions)
        raw=dict(complete=True,errors=[],arm_terminal_evidence=proof)
        phases=('stop_intent','compact_seal_begin','probe_write_begin','probe_write_return','compact_seal_return',
            'main_stop_received','timeline_stop_begin','timeline_stop_return',
            'source_STOPPED_cleanup_begin','source_STOPPED_cleanup_return','STOPPED_observed',
            'closing_summary_begin','closing_summary_return','source_on_shutdown_begin',
            'source_views_release_begin','source_views_release_return','tensor_restore_begin','tensor_restore_return',
            'fabric_restore_skipped','source_on_shutdown_return','app_close_call_begin')
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'entry_trace.jsonl'
            marks=[dict(event='closeout_timing',phase=phase,monotonic_seconds=float(i+2),pid=99,
                python_thread_id=1,native_thread_id=1,owner_active=False) for i,phase in enumerate(phases)]
            path.write_text(''.join(json.dumps(r)+'\n' for r in marks),encoding='utf-8')
            def check(e=entry,r=raw,c=review.contract):
                return review.planar._completion_timing_checks(e,{'target_pid':99},directory,r,candidate_contract=c)
            result=check();self.assertTrue(result['complete'],result)
            self.assertFalse(result['final_sample_markers_observed'])
            self.assertEqual(result['final_sample_duration'],'NOT_RECORDED')
            self.assertFalse(check(r=dict(raw,arm_terminal_evidence={}))['complete'])
            self.assertFalse(check(e=dict(entry,candidate='UNREGISTERED'))['complete'])
            path.write_text(''.join(json.dumps(r)+'\n' for r in marks if r['phase']!='tensor_restore_return'),encoding='utf-8')
            self.assertFalse(check()['complete'])

    def test_arm_static_endpoint_references_preserve_both_phase_boundaries(self):
        from _cr12_compact_evidence import resolve_static_reference,EvidenceIntegrityError
        event='execution_endpoint_state'
        first=dict(event=event,journal_sequence=1,evidence={'phase':'prefix'},
            clock=dict(post_count=1025,completed_time_s=1025/120))
        reference=dict(event=event,journal_sequence=1)
        prefix=dict(event='arm_positioning_prefix_complete',journal_sequence=2,boundary=[1025,1025/120],
            runtime=dict(static_event_refs={event:reference},execution_endpoint_state_evidence=first['evidence']))
        final=dict(event=event,journal_sequence=3,evidence={'phase':'positioned'},
            clock=dict(post_count=1625,completed_time_s=1625/120))
        summary=dict(profile=review.contract.CANDIDATE)
        self.assertIs(resolve_static_reference(summary,[first],event,reference),first)
        self.assertIs(resolve_static_reference(summary,[first,prefix,final],event,dict(event=event,journal_sequence=3)),final)
        for mode in ('old_profile','old_ref','wrong_prefix','duplicate','wrong_clock'):
            with self.subTest(mode=mode):
                rows=copy.deepcopy([first,prefix,final]);s=copy.deepcopy(summary);ref=dict(event=event,journal_sequence=3)
                if mode=='old_profile':s['profile']=review.sleep.contract.CANDIDATE
                elif mode=='old_ref':ref['journal_sequence']=1
                elif mode=='wrong_prefix':rows[1]['runtime']['execution_endpoint_state_evidence']={}
                elif mode=='duplicate':rows.append(dict(final,journal_sequence=4))
                else:rows[0]['clock']['post_count']=1024
                with self.assertRaises(EvidenceIntegrityError):resolve_static_reference(s,rows,event,ref)

    def test_only_new_profile_hydrates_actual_active_sources_and_contact_groups(self):
        from test_cr12_compact_evidence import fixture as compact_fixture
        from _cr12_compact_evidence import hydrate_runtime_summary,verify_prefix,EvidenceIntegrityError
        with tempfile.TemporaryDirectory() as directory:
            journal,identity,full,entry=compact_fixture(directory)
            rows=verify_prefix(Path(directory)/'probe_trace.jsonl',entry['runtime']['raw_evidence_ref'])['rows']
            selected=[r for r in rows if r.get('event')=='mounted_drive_evidence_sample'][-1]
            selected['event']='arm_positioning_sample'
            selected['evidence']['phase']='ARM_POSITIONING';selected['evidence'].pop('decision')
            new=copy.deepcopy(entry['runtime']);new['profile']=review.contract.CANDIDATE
            hydrated=hydrate_runtime_summary(new,rows)
            self.assertEqual(len(hydrated['drive_evidence_samples']),2)
            self.assertEqual(len(hydrated['mounted_backend']['contacts']),2)
            self.assertEqual(hydrated['drive_evidence_samples'][-1]['phase'],'ARM_POSITIONING')
            with self.assertRaises(EvidenceIntegrityError):hydrate_runtime_summary(entry['runtime'],rows)

    def test_original_math_native_none_dual_readback_commit_and_next_feedback(self):
        f,s,kw,rows=fixture(second=True)
        result=run(f,s,kw,rows)
        self.assertTrue(result['independently_verified'])
        self.assertEqual((result['commits'],result['feedback']), (2,1))
        self.assertFalse(result['positioned'])
        self.assertEqual(result['pending']['command_id'],2)
        self.assertEqual(result['controller']['generation'],2)
        self.assertEqual(result['physical_stop'],'STOP_UNCONFIRMED')
        self.assertEqual(result['setter_counts']['position']['attempted'],2)
        self.assertEqual(result['post_submit_readbacks']['velocity']['returned'],2)

    def test_stale_cross_app_goal_controller_reference_and_proposal_tampering_rejected(self):
        for mode in ('stage','clock','goal','controller','reference','qik','qcmd','source','generation','transfer'):
            with self.subTest(mode=mode):
                f,s,kw,rows=fixture();rows=copy.deepcopy(rows)
                p=next(r['evidence'] for r in rows if r['event']=='arm_positioning_proposal')
                t=next(r['evidence'] for r in rows if r['event']=='arm_positioning_transfer')
                if mode=='stage':p['context']['identity']['stage']='OTHER_APP'
                elif mode=='clock':p['clock'][0]+=1
                elif mode=='goal':t['request']['task']['world_goal'][0][3]+=.001
                elif mode=='controller':p['controller_id']='other'
                elif mode=='reference':p['reference'][0][3]+=.001
                elif mode=='qik':p['q_ik'][0]+=.001
                elif mode=='qcmd':p['q_cmd'][0]+=.001
                elif mode=='source':p['source_ref']['journal_sequence']=1
                elif mode=='generation':p['generation']=1
                else:t['new_controller']['object_id']=t['old_controller']['object_id']
                with self.assertRaises((RuntimeError,ValueError,KeyError)):run(f,s,kw,rows)

    def test_missing_native_call_false_normal_return_bad_readback_and_missing_ready_rejected(self):
        for mode in ('nativecall','false','readback','ready','duplicate','wrongindex','dtype'):
            with self.subTest(mode=mode):
                f,s,kw,rows=fixture();rows=copy.deepcopy(rows)
                if mode=='nativecall':rows=[r for r in rows if not(r['event']=='mounted_native_call'
                    and r.get('api')=='set_dof_velocity_targets')]
                elif mode=='false':
                    r=next(r for r in rows if r['event']=='arm_positioning_target_return');r['returned']=False;r['returned_type']='builtins.bool'
                elif mode=='readback':next(r for r in rows if r['event']=='arm_positioning_readback')['packet']['values'][0][0]+=.001
                elif mode=='ready':rows=[r for r in rows if r['event']!='arm_positioning_commit_ready']
                elif mode=='duplicate':
                    r=copy.deepcopy(next(r for r in rows if r['event']=='arm_positioning_target_attempt'));r['journal_sequence']=100000;rows.append(r)
                elif mode=='wrongindex':next(r for r in rows if r['event']=='arm_positioning_intent')['evidence']['indices']=[1]
                else:next(r for r in rows if r['event']=='arm_positioning_readback')['packet']['descriptor']['dtype']='float64'
                with self.assertRaises((RuntimeError,ValueError,KeyError)):run(f,s,kw,rows)

    def test_partial_write_preserved_no_commit_and_postcommit_ack_failure_truth(self):
        for mode in ('ready','readback','ack'):
            with self.subTest(mode=mode):
                f,s,kw,rows=fixture(feedback=False,failure=mode)
                result=run(f,s,kw,rows)
                self.assertEqual(result['commits'],int(mode=='ack'))
                self.assertEqual(result['controller']['generation'],int(mode=='ack'))
                self.assertEqual(result['setter_counts']['position']['attempted'],1)
                self.assertEqual(result['feedback'],0)
                self.assertFalse(result['positioned'])
                self.assertEqual(result['pending'] is not None,mode=='ack')

    def test_feedback_is_distinct_actual_and_requires_admitted_source(self):
        f,s,kw,rows=fixture()
        with self.assertRaises(ValueError):review.review_transactions(rows,s,f.adapter.model,kw['request'],source_admitted=set())
        feedback=next(r['evidence'] for r in rows if r['event']=='arm_positioning_feedback')
        feedback['q'][0]+=.001
        with self.assertRaises(ValueError):run(f,s,kw,rows)

    def test_resource_failure_does_not_reopen_valid_physical_result(self):
        entry=dict(runtime=dict(first_failure=None));raw=dict(errors=[],physical_decision_obtained=True,
            valid_failure_prefix=False,arm_positioning=dict(independently_verified=True,positioned=True,transferred=True))
        outer=dict(transfer_validation=raw,advance_allowed=False,all_owned_processes_exited=True,remaining_owned_pids=[])
        with patch.object(review.planar,'outcome',return_value=dict(milestone_stop_required=False)):
            value=review.outcome(entry,outer)
        self.assertTrue(value['milestone_stop_required']);self.assertEqual(value['positioning_status'],'POSITIONED')
        self.assertFalse(value['engineering_recovery_eligible']);self.assertEqual(value['physical_stop'],'STOP_UNCONFIRMED')

if __name__=='__main__':unittest.main()

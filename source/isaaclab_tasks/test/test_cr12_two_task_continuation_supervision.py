"""Short SYNTHETIC journals; canonical/Camera facts come from actual producers."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import test_cr12_two_task_lifecycle_bridge as bridge_q
import _cr12_two_task_continuation_supervision as review
import supervise_cr12_carrier_poisson_reference as shared


class CanonicalRows(bridge_q.TwoTaskFixture):
    """Runtime wrappers/physics are SYNTHETIC; no replacement authority/receipt."""
    def __init__(self):
        self.rows=[]
        super().__init__(emit=self.add)

    def add(self,event,**fields):
        row=dict(event=event,journal_sequence=len(self.rows)+1,**bridge_q.B._plain(fields))
        self.rows.append(row)
        return row

    def bind(self,binding,proof):
        publication=self.owner.bind_request(binding.summary(),readiness=proof,
            boundary=proof.boundary,candidate_task=proof.candidate_task,
            previous_receipt=proof.previous_receipt,previous_custody=proof.previous_custody)
        self.add('lifecycle_runtime_request_bound',task_index=binding.task_id,binding=binding.summary(),
            readiness=proof.summary(),bind=publication,request=dict(state='READY_OFF',completed_physics_steps=0))

    def complete_block(self):
        bridge=self.bridge;k=bridge.binding.task_id
        self.add('lifecycle_runtime_write_admission',binding=bridge.binding.summary())
        for step in range(bridge._last_step+1,bridge._last_step+13):
            bridge.require_completed_boundary(step);bridge.require_task_write(step)
            source=self.add('mounted_native_sample',sample=dict(clock=[step,step/120],kind='SYNTHETIC_CPU'))
            bridge.observe_completed(step,step/120,dict(event=source['event'],journal_sequence=source['journal_sequence']),
                'SYNTHETIC_PHASE')
        ids,raw=self.capture();sample=bridge_q.one.sample(bridge._last_step)
        completion=bridge.prepare_completion(raw,bridge._last_step,dict(kind='SYNTHETIC_CPU'))
        boundary=bridge_q.one.boundary(bridge,True)
        eligible=self.owner.eligible_to_retire(ids,hold_verified=True)
        self.add('lifecycle_runtime_final_control_feedback',task_index=k,pending=None,
            clock=dict(post_count=bridge._last_step,completed_time_s=bridge._last_step/120))
        self.add('lifecycle_runtime_completion_prepared',task_index=k,
            evidence=dict(expected_revision=eligible['evidence_revision']),boundary=boundary)
        def retire(receipt):
            return self.owner.retire_request(ids,authority_receipt=receipt,hold_verified=True,
                receipt_validator=lambda received,request: received is bridge.receipt and request==ids)
        return bridge.finish_block(sample,boundary,completion,
            self.owner.completion_evidence_guard(ids,expected_revision=eligible['evidence_revision'],hold_verified=True),retire)


def actual_canonical_rows():
    item=CanonicalRows()
    try:
        item.start();item.complete_block();item.next_task();item.complete_block()
        json.dumps(item.bridge.summary())  # Nested immutable custody must stay serializable.
        return copy.deepcopy(item.rows)
    finally:item.owner.release()


def owner_rows():
    clock=dict(post_count=20,pre_count=20,pending=0,completed_time_s=20/120)
    owner=dict(owner_token=1000000001,accepted_sequence=20,scope_kind='SAME_BOUNDARY_HANDOFF',handoff_serial=1)
    return [dict(event='sequential_legacy_exit',accepted_sequence=20,journal_sequence=1),
        dict(event='lifecycle_runtime_same_boundary_owner_enter',journal_sequence=2,owner=owner,
            before=dict(clock=clock),legacy_callback=False),
        dict(event='synthetic_joint_commit',journal_sequence=3),
        dict(event='lifecycle_runtime_same_boundary_owner_exit',journal_sequence=4,owner=copy.deepcopy(owner),
            current_clock=copy.deepcopy(clock),legacy_callback=False,valid_owner=True,release_pending=True,
            physics_unchanged=True,error=None),
        dict(event='sequential_legacy_entry',accepted_sequence=21,journal_sequence=5)]


class TwoTaskSupervisionTests(unittest.TestCase):
    def test_failed_partial_block_keeps_unconsumed_source_and_secondary_error(self):
        item=CanonicalRows();self.addCleanup(item.owner.release);item.start()
        bridge=item.bridge;step=bridge._last_step+1
        source=item.add('mounted_native_sample',sample=dict(clock=[step,step/120],kind='SYNTHETIC_CPU'))
        bridge.observe_completed(step,step/120,dict(event=source['event'],journal_sequence=source['journal_sequence']),
            'SYNTHETIC_PHASE')
        item.add('mounted_native_sample',sample=dict(clock=[step+1,(step+1)/120],kind='SYNTHETIC_UNCONSUMED_CPU'))
        bridge.fail(RuntimeError('SYNTHETIC source failure after last delivered interval'))
        entry=dict(runtime=dict(first_failure={'kind':'SYNTHETIC_CPU'}))
        result=review.failure_prefix_checks(entry,item.rows)
        self.assertEqual(result['complete_business_blocks'],0)
        self.assertEqual(result['partial_business_intervals'],1)
        self.assertEqual(result['business_intervals_total_consumed'],1)
        self.assertEqual(result['sources_after_last_business_delivery'][0]['clock'][0],step+1)
        changed=copy.deepcopy(item.rows)
        failure=next(row for row in changed if row['event']=='lifecycle_failure')
        failure['abnormal_admission']=dict(type='TypeError',message='SYNTHETIC secondary failure')
        self.assertEqual(review.failure_prefix_checks(entry,changed)['canonical_failure_delivery_status'],'FAILED')
        failure['partial_intervals'][0]['time']+=1
        with self.assertRaises(ValueError):review.failure_prefix_checks(entry,changed)

    def test_claim_only_failure_prefix_without_artifact_remains_reviewable(self):
        # Real original claim/binding/proof; physical review results below are
        # explicitly synthetic so this exercises the missing-artifact reducer.
        item=CanonicalRows();self.addCleanup(item.owner.release);item.start()
        decoded=dict(raw_rows=copy.deepcopy(item.rows),entry={'runtime':{}},prefix_verification={'SYNTHETIC':True})
        def synthetic_arm(*a,**kw):
            kw['result'].update(arm_positioning={'positioned':False},complete=False)
        camera=dict(verified=True,complete=False,camera_on=False,artifact=None)
        with patch.object(review.arm,'_review_decoded',side_effect=synthetic_arm), \
                patch.object(review,'phase_checks',return_value={}), \
                patch.object(review,'transport_checks',return_value={'complete':False}), \
                patch.object(review.hold,'camera_checks',return_value=camera), \
                patch.object(review.hold,'two_request_reuse_checks',return_value={'bindings':1,'retirements':0}), \
                patch.object(review,'execution_budgets',return_value={}), \
                patch.object(review,'terminal_checks',return_value=None):
            result=review.raw_checks({},ROOT,shared=shared,decoded=decoded)
        self.assertEqual(result['errors'],[])
        self.assertFalse(result['complete']);self.assertTrue(result['valid_failure_prefix'])
        self.assertEqual(result['layers']['ARTIFACTS_SAVED'],0)
        self.assertEqual(result['lifecycle_reconnection']['committed_claim_count'],1)
        self.assertEqual(result['lifecycle_reconnection']['completion_count'],0)

    def test_actual_canonical_two_completion_projection(self):
        result=review.lifecycle_checks(actual_canonical_rows())
        self.assertTrue(result['complete'])
        self.assertEqual((result['completion_count'],result['receipt_count'],result['camera_retire_count'],
            result['adapter_retire_count'],result['terminal_ack_count']),(2,2,2,2,1))
        self.assertEqual(result['business_intervals'],24)
        self.assertEqual([r['binding']['task_id'] for r in result['requests']],[0,1])

    def test_canonical_proof_receipt_epoch_and_source_corruption_rejected(self):
        original=actual_canonical_rows()
        for mode in ('proof','receipt','epoch','source','terminal'):
            with self.subTest(mode=mode):
                rows=copy.deepcopy(original)
                if mode=='proof':review.events(rows,'lifecycle_runtime_request_bound')[1]['readiness']['proof_object_id']+=1
                elif mode=='receipt':review.events(rows,'lifecycle_receipt')[1]['receipt']['authority_receipt_id']+=1
                elif mode=='epoch':review.events(rows,'lifecycle_claim_bound')[1]['binding']['episode_generation']+=1
                elif mode=='source':review.events(rows,'lifecycle_block_complete')[0]['intervals'][0]['source_ref']['journal_sequence']=999999
                else:review.events(rows,'lifecycle_block_complete')[0]['terminal']=True
                with self.assertRaises(ValueError):review.lifecycle_checks(rows)

    def test_C0_prefix_is_nonterminal_and_retains_delivery(self):
        rows=actual_canonical_rows();end=review.events(rows,'lifecycle_nonterminal_task_delivered')[0]['journal_sequence']
        value=review.lifecycle_checks([r for r in rows if r['journal_sequence']<=end])
        self.assertFalse(value['complete']);self.assertEqual(value['completion_count'],1)
        self.assertEqual(value['receipt_count'],1);self.assertEqual(value['terminal_ack_count'],0)

    def test_distinct_main_owner_is_not_callback_or_source_reacquisition(self):
        original=owner_rows();self.assertEqual(len(shared.same_boundary_owner_intervals(original)),1)
        for mode in ('token','clock','source','callback','error'):
            with self.subTest(mode=mode):
                rows=copy.deepcopy(original)
                if mode=='token':rows[1]['owner']['owner_token']=20
                elif mode=='clock':rows[3]['current_clock']['post_count']+=1
                elif mode=='source':rows[2]['event']='mounted_native_sample'
                elif mode=='callback':rows[2]['event']='sequential_legacy_entry'
                else:rows[3]['error']={'type':'SYNTHETIC'}
                with self.assertRaises(ValueError):shared.same_boundary_owner_intervals(rows)

    def test_explicit_profile_budget_and_reference_inputs(self):
        contract=review.contract
        self.assertEqual(contract.BUSINESS_TRANSITION_LIMIT,462)
        self.assertEqual(contract.LIMITS['apps'],2)
        self.assertEqual(contract.LIMITS['carrier_targets'],1806)
        self.assertEqual(contract.LIMITS['total_physics'],5552)
        self.assertTrue(all((ROOT/name).is_file() for name in review.NEW_CPU_SOURCES))
        self.assertEqual(len(review.contract.profile_manifest()['tasks']['tasks']),2)

    def test_transport903_and_retarget_first_command_independent_pure_replay(self):
        # The setup expressly seeds599 synthetic steps. This checks only the
        # real903 transport transactions and next retarget proposal, not an
        # invented complete raw prefix or native physical response.
        import test_cr12_two_task_control_continuation as control
        from _cr12_pose_continuation import FrozenPoseSegment
        import _cr12_two_task_fixture as fixed
        v=control.completed_session_fixture();f,s,session=v.f,v.sample,v.session
        control.start_transport(v);g=session.controller.generation
        for index in range(1,904):
            ctx=control.handoff_context(f) if index==1 else control.context(f)
            cmd=session.prepare(s,context=ctx,source_ref=v.records[-1]['source_ref'])
            before=control.controller_state(session.controller)
            values,_=review.arm.recompute_proposal(s,f.fx.model,session.controller,segment=None,
                local_step=index,transport_q=session.transport_q_hold,segment_clock=session.segment_start_clock)
            self.assertEqual(control.controller_state(session.controller),before)
            for key,value in values.items():
                self.assertTrue(review.exact(cmd['evidence'][key],review.arm.session.plain(value)),key)
            p=cmd['proposal'];session.committed(cmd,s,ctx,p.q,p.dq)
            f.fx.tick+=1;f.fx.time=f.fx.tick*control.NATIVE_DT;s['clock']=[f.fx.tick,f.fx.time]
            session.observe(s,context=control.context(f),source_ref=v.records[-1]['source_ref'])
        base=control.mobile.se2_pose(*fixed.station(1));s['body_poses']=f.fx.model.forward(s['q'],base)
        s['root_pose']=base;s['jacobian']=f.fx.model.jacobians(s['q'],base,s['com_local'][-1])[1]
        session.retarget_positioning(s,context=control.context(f),source_ref=v.records[-1]['source_ref'])
        cmd=session.prepare(s,context=control.context(f),source_ref=v.records[-1]['source_ref'])
        segment=FrozenPoseSegment(control.pc.scanner_from_ee(s['body_poses']['link_6']),fixed.world_goal(1))
        values,_=review.arm.recompute_proposal(s,f.fx.model,session.controller,segment=segment,local_step=1)
        for key,value in values.items():self.assertTrue(review.exact(cmd['evidence'][key],review.arm.session.plain(value)),key)
        self.assertEqual(cmd['evidence']['command_id'],g+904)
        np.testing.assert_array_equal(values['reference'],segment.reference(control.pc.DT))

    def test_compact_two_request_endpoints_keep_prefix_and_exact_current_reference(self):
        compact=dict(profile=review.contract.CANDIDATE)
        event='execution_endpoint_state'
        first=dict(event=event,journal_sequence=1,clock=dict(post_count=1025),evidence={'kind':'SYNTHETIC_PREFIX'})
        prefix=dict(event='arm_positioning_prefix_complete',journal_sequence=2,boundary=[1025,1025/120],
            runtime=dict(static_event_refs={event:dict(event=event,journal_sequence=1)},
                execution_endpoint_state_evidence=copy.deepcopy(first['evidence'])))
        later=[dict(event=event,journal_sequence=k+3,clock=dict(post_count=1634+1200*k),evidence={'task':k}) for k in (0,1)]
        rows=[first,prefix,*later];reference=dict(event=event,journal_sequence=4)
        self.assertIs(review.arm.evidence.resolve_static_reference(compact,rows,event,reference),later[-1])
        for mode in ('old','prefix','clock'):
            with self.subTest(mode=mode):
                copy_rows=copy.deepcopy(rows);ref=copy.deepcopy(reference)
                if mode=='old':ref['journal_sequence']=3
                elif mode=='prefix':copy_rows[1]['runtime']['execution_endpoint_state_evidence']={}
                else:copy_rows[-1]['clock']['post_count']=1634
                with self.assertRaises(ValueError):review.arm.evidence.resolve_static_reference(compact,copy_rows,event,ref)


if __name__=='__main__':unittest.main(verbosity=2)

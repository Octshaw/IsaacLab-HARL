"""Short CPU-only profile, owned dispatch and raw business reviewer checks."""
from pathlib import Path
import copy
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import _cr12_lifecycle_reconnection_profile as profile
import _cr12_hold_camera_profile as previous
import _cr12_lifecycle_reconnection_supervision as review
import run_cr12_lifecycle_reconnection as entry
import supervise_cr12_lifecycle_reconnection as wrapper
import supervise_cr12_carrier_poisson_reference as shared


class AcceptedPriorBindingTests(unittest.TestCase):
    def test_actual_compact_prior_schema_without_historical_raw_hydration(self):
        frozen=dict(prior_hold_camera_reference={name:review.planar.sha(review.PRIOR/name)
            for name in review.REFERENCE_FILES},lifecycle_design_reference=dict(
                path=review.DESIGN.relative_to(ROOT).as_posix(),sha256=review.planar.sha(review.DESIGN)))
        self.assertTrue(review.read_prior(frozen))


def synthetic_business_rows():
    """SYNTHETIC journal only; canonical authority is tested in the bridge Q."""
    rows=[]
    def add(event,**fields):
        row=dict(event=event,journal_sequence=len(rows)+1,**copy.deepcopy(fields));rows.append(row);return row
    binding=dict(run_instance_id='SYNTHETIC',env_id=0,episode_generation=1,robot_id=0,task_id=0,
        claim_token=1,source_store_version=1,committed_store_version=2,goal_id='g',attempt_id='a',capture_id='c')
    add('lifecycle_runtime_request_bound',binding=binding)
    add('lifecycle_claim_bound',binding=binding)
    add('lifecycle_runtime_claim_service',clock={'post_count':1},evidence={'initial_off':{'updates_enabled':False}})
    add('lifecycle_origin',step=2)
    for k in (1,2):
        start=2+12*(k-1);admitted=dict(episode_generation=[1],transition_generation=[k-1],store_version=k+1)
        add('lifecycle_block_begin',block_index=k,start_step=start,end_step=start+12,binding=binding,admitted=admitted)
        if k==1:add('lifecycle_runtime_write_admission',binding=binding)
        intervals=[]
        for step in range(start+1,start+13):
            source=add('mounted_native_sample',sample={'clock':[step,step/120]})
            intervals.append(dict(step=step,time=step/120,
                source_ref={key:source[key] for key in ('event','journal_sequence')},phase='SYNTHETIC'))
        final=k==2
        if final:
            add('lifecycle_runtime_final_control_feedback',pending=None,clock={'post_count':26})
            add('lifecycle_runtime_completion_prepared',evidence={'expected_revision':8,'pending':None},
                boundary=dict(off_confirmed=True,holding=True,resource_healthy=True,native_valid=True,
                    continuous_hold=True,no_pending_data=False))
        outcome=dict(episode_generation=[1],transition_generation=[k],facts_consume_token=[k],
            authority_receipt_id=[k],completion_signals=[[[final]]],completed_tasks=[[final]],released_tasks=[[False]],
            updated_completion_count=[[int(final)]],updated_task_state=[[4 if final else 1]],updated_ownership=[[-1 if final else 0]])
        add('lifecycle_block_complete',block_index=k,start_step=start,end_step=start+12,intervals=intervals,
            binding=binding,admitted=admitted,outcome=outcome,terminal=final,completion=final)
    ids={key:binding[key] for key in ('goal_id','attempt_id','capture_id')}
    guard=dict(evidence_revision=8,active_callbacks=0,active_operations=0,off_confirmed=True,
        holding=True,resource_healthy=True,guard_active=True,guard_sequence=1,
        fresh_identity_validated=True,fsm_acquired_accepted=True,request=ids,source_frame=77)
    add('lifecycle_completion_consumed',physics_step=26,custody_metadata=dict(ids,source_frame=77),
        evidence=guard,outcome=outcome)
    receipt=dict(binding,outcome='completed',acquired=True,transition_generation=2,facts_consume_token=2,authority_receipt_id=2)
    for event in ('receipt','camera_retired','adapter_retired'):add('lifecycle_'+event,receipt=receipt)
    add('lifecycle_rebuild',physics_added=0)
    add('lifecycle_terminal_ack',physics_added=0,history_count=1,pending_artifacts=0)
    return rows


class LifecycleSupervisionTests(unittest.TestCase):
    def test_exact_new_bounds_preserve_old_defaults(self):
        old=copy.deepcopy(previous.profile_manifest())
        self.assertEqual((profile.MEASUREMENT_COUNT,profile.SOURCE_LIMIT,profile.TOTAL_PHYSICS_LIMIT,
            profile.ARM_COMMAND_LIMIT),(2832,2836,2840,1809))
        for key,value in dict(apps=2,cumulative_tree_s=2500,owned_tree_s=1250,playing_s=850,
                playing_updates=3720,post_positioning_updates=1200,joint_target_getters_each=4645,
                hold_capture_ticks=600,hold_off_ticks=240,ordinary_request_ticks=1800,
                completion_tail_intervals=12,completion_tail_s=10).items():
            with self.subTest(key=key):self.assertEqual(profile.LIMITS[key],value)
        self.assertEqual(previous.profile_manifest(),old)
        self.assertEqual(previous.SOURCE_LIMIT,2828)
        self.assertEqual(profile.profile_manifest()['lifecycle']['lifecycle_extra_physics'],0)
        self.assertEqual(profile.protocol_manifest()['lifecycle']['tail']['additional_FINAL1'],0)

    def test_owned_dispatch_and_thin_entry(self):
        try:
            self.assertIs(wrapper.configure(),shared)
            self.assertIs(shared.transfer_helpers(),review)
            self.assertEqual((shared.app_limit(),shared.cumulative_tree_limit()),(2,2500))
            self.assertEqual(shared.role_limits(dict(run_role=profile.CASE)),
                dict(constructor_s=180,owned_tree_s=1250,closing_s=60))
            with self.assertRaises(ValueError):shared.attempt_path(3)
        finally:shared.configure_hold_camera()
        with patch.object(entry.mounted,'main',return_value=0) as main:
            self.assertEqual(entry.main(['CPU_ONLY']),0)
            self.assertIs(main.call_args.kwargs['candidate_contract'],profile)
            self.assertIs(main.call_args.kwargs['validator'],review.validate_frozen)
        values=[object() for _ in range(5)]
        with patch.object(entry,'run_planar',return_value=42) as run:
            self.assertEqual(entry.run_lifecycle_reconnection(*values),42)
            run.assert_called_once_with(*values,candidate_contract=profile)

    def test_no_claim_never_accepts_task_write_or_receipt(self):
        self.assertFalse(review.lifecycle_checks([])['complete'])
        with self.assertRaises(ValueError):review.lifecycle_checks([
            dict(event='lifecycle_runtime_write_admission',journal_sequence=1)])

    def test_duplicate_business_event_rejected(self):
        rows=[dict(event='lifecycle_receipt',journal_sequence=i) for i in (1,2)]
        with self.assertRaises(ValueError):review.lifecycle_checks(rows)

    def test_synthetic_two_blocks_guard_receipt_and_terminal_review(self):
        original=synthetic_business_rows();result=review.lifecycle_checks(original)
        self.assertTrue(result['complete'])
        self.assertTrue(result['claim_before_control'])
        self.assertEqual((result['business_transition_count'],result['business_intervals'],result['completion_count']),(2,24,1))
        self.assertEqual(original,synthetic_business_rows())

    def test_source_identity_guard_and_receipt_mutations_rejected(self):
        for mode in ('claim_after_write','duplicate_interval','source_clock','changed_binding',
                'unadmitted_publication','repeat_C','wrong_state','active_callback','revision','wrong_receipt',
                'retire_before_receipt','extra_physics','write_after_final'):
            with self.subTest(mode=mode):
                rows=synthetic_business_rows()
                one=lambda event:next(r for r in rows if r['event']==event)
                blocks=[r for r in rows if r['event']=='lifecycle_block_complete']
                if mode=='claim_after_write':one('lifecycle_claim_bound')['journal_sequence']=9
                elif mode=='duplicate_interval':blocks[0]['intervals'][1]['step']=3
                elif mode=='source_clock':one('mounted_native_sample')['sample']['clock'][0]=99
                elif mode=='changed_binding':blocks[-1]['binding']['claim_token']=2
                elif mode=='unadmitted_publication':blocks[-1]['admitted']['store_version']=99
                elif mode=='repeat_C':blocks[0]['outcome']['completion_signals']=[[[True]]]
                elif mode=='wrong_state':blocks[-1]['outcome']['updated_task_state']=[[1]]
                elif mode=='active_callback':one('lifecycle_completion_consumed')['evidence']['active_callbacks']=1
                elif mode=='revision':one('lifecycle_completion_consumed')['evidence']['evidence_revision']=9
                elif mode=='wrong_receipt':one('lifecycle_receipt')['receipt']['facts_consume_token']=99
                elif mode=='retire_before_receipt':one('lifecycle_camera_retired')['journal_sequence']=1
                elif mode=='extra_physics':one('lifecycle_rebuild')['physics_added']=1
                else:rows.append(dict(event='arm_positioning_intent',journal_sequence=len(rows)+1))
                with self.assertRaises(ValueError):review.lifecycle_checks(rows)

    def test_post_C_delivery_failure_preserves_actual_C_and_receipt(self):
        rows=synthetic_business_rows();end=next(r['journal_sequence'] for r in rows if r['event']=='lifecycle_receipt')
        rows=[r for r in rows if r['journal_sequence']<=end]
        rows.append(dict(event='lifecycle_failure',journal_sequence=end+1,message='SYNTHETIC retirement failed'))
        result=review.lifecycle_checks(rows)
        self.assertFalse(result['complete']);self.assertEqual(result['completion_count'],1)
        self.assertEqual(result['receipt_count'],1);self.assertEqual(result['camera_retire_count'],0)

    def test_later_physical_review_failure_preserves_independent_business_layers(self):
        decoded=dict(raw_rows=synthetic_business_rows(),entry={},prefix_verification={'SYNTHETIC':True})
        with (patch.object(review,'hydrate',return_value=decoded) as hydrate,
              patch.object(review.arm,'_review_decoded',side_effect=ValueError('SYNTHETIC physical projection failed'))):
            result=review.raw_checks({},'SYNTHETIC_NO_DISK',shared=None)
        hydrate.assert_called_once()
        self.assertFalse(result['complete']);self.assertFalse(result['protocol_complete'])
        self.assertEqual(result['lifecycle_reconnection']['completion_count'],1)
        self.assertEqual(result['lifecycle_reconnection']['receipt_count'],1)
        self.assertEqual(result['layers']['AUTHORITY_COMPLETION'],'ACCEPTED_C')
        self.assertEqual(result['layers']['RECEIPT_DELIVERY'],'PASS')
        self.assertIn('SYNTHETIC physical projection failed',result['errors'][0])

    def test_main_thread_seal_requires_exact_released_owner_boundary(self):
        clock=dict(post_count=14,pre_count=14,pending=0,phase='OUTSIDE_STEP')
        last=dict(journal_sequence=20,clock=clock)
        guard=dict(accepted_entries=14,completed_exits=14,last_exit_sequence=14,
            active_owner=None,control_owner=16304,lock_locked=True,legacy_busy=False)
        row=dict(event='probe_sealed',journal_sequence=21,probe={'sequential_guard':guard,
            'physics':dict(started=14,completed=14,pending=0)})
        contract={'schema':profile.CANDIDATE}
        self.assertTrue(shared.lifecycle_main_seal_owner_check(row,contract,14,last))
        self.assertFalse(shared.lifecycle_main_seal_owner_check(row,{'schema':previous.CANDIDATE},14,last))
        self.assertFalse(shared.lifecycle_main_seal_owner_check(dict(row,event='native_parameter'),contract,14,last))
        for mode in ('active','locked','missing_exit','wrong_clock','early_seal'):
            with self.subTest(mode=mode):
                bad=copy.deepcopy(row)
                if mode=='active':bad['probe']['sequential_guard']['active_owner']={'owner_token':14}
                elif mode=='locked':bad['probe']['sequential_guard']['lock_locked']=False
                elif mode=='missing_exit':bad['probe']['sequential_guard']['completed_exits']=13
                elif mode=='wrong_clock':bad['probe']['physics']['completed']=15
                else:bad['journal_sequence']=19
                with self.assertRaises(ValueError):shared.lifecycle_main_seal_owner_check(bad,contract,14,last)

    def test_new_scope_uses_verified_business_counter_preserves_legacy_zero(self):
        entry=dict(lab_reset_calls=0,explicit_simulate_fetch_render_calls=0,business_transitions=0,
            runtime=dict(hold_camera={'learning':'NOT_RUN'},lifecycle_reconnection={'business':dict(
                blocks_completed=2,finalize_count=2,business_intervals=24,physics_calls=0,native_calls=0,camera_calls=0)}))
        raw={'lifecycle_reconnection':dict(verified=True,business_transition_count=2,business_intervals=24)}
        self.assertTrue(review.planar.execution_scope_checks(entry,raw,candidate_contract=profile))
        self.assertEqual(entry['business_transitions'],0)
        for mode in ('extra_physics','wrong_count','unverified','learning'):
            with self.subTest(mode=mode):
                e,r=copy.deepcopy((entry,raw))
                if mode=='extra_physics':e['explicit_simulate_fetch_render_calls']=1
                elif mode=='wrong_count':e['runtime']['lifecycle_reconnection']['business']['blocks_completed']=3
                elif mode=='unverified':r['lifecycle_reconnection']['verified']=False
                else:e['runtime']['hold_camera']['learning']='RUN'
                self.assertFalse(review.planar.execution_scope_checks(e,r,candidate_contract=profile))
        self.assertFalse(review.planar.execution_scope_checks(dict(entry,business_transitions=2),raw,candidate_contract=previous))

    def test_recorded_main_seal_control_scope_after_1658_callback_exits(self):
        last=dict(journal_sequence=118200,clock=dict(pre_count=1658,post_count=1658,pending=0))
        row=dict(event='probe_sealed',journal_sequence=118220,probe=dict(
            physics=dict(started=1658,completed=1658,pending=0),sequential_guard=dict(
            accepted_entries=1658,completed_exits=1658,last_exit_sequence=1658,
            active_owner=None,control_owner=16304,lock_locked=True,legacy_busy=False)))
        self.assertTrue(shared.lifecycle_main_seal_owner_check(row,{'schema':profile.CANDIDATE},1658,last))
        row['probe']['sequential_guard']['control_owner']=None
        with self.assertRaises(ValueError):shared.lifecycle_main_seal_owner_check(row,{'schema':profile.CANDIDATE},1658,last)

    def test_future_entry_projection_is_explicit_profile_only(self):
        from run_cr12_carrier_transfer import project_lifecycle_business_transitions
        entry=dict(business_transitions=0,runtime={'lifecycle_reconnection':{'business':{'blocks_completed':138}}})
        old=copy.deepcopy(entry)
        project_lifecycle_business_transitions(old,previous)
        self.assertEqual(old,entry)
        project_lifecycle_business_transitions(entry,profile)
        self.assertEqual(entry['business_transitions'],138)

    def test_current_capture_and_business_layers_override_legacy_not_run(self):
        business=review.lifecycle_checks(synthetic_business_rows())
        layers=dict(CAMERA='NOT_RUN',HOST='NOT_RUN',PHYSICAL_STOP='STOP_UNCONFIRMED',RESOURCE_CLOSEOUT='PASS')
        layers.update(review.business_layers(business))
        layers.update(review.physical_capture_layers({'positioned':True},dict(complete=True,
            data_received=True,off_confirmed=True,artifact={'verified':True})))
        self.assertEqual(layers['CAMERA'],'ACQUIRED');self.assertEqual(layers['HOST'],'CANONICAL_LIFECYCLE')
        self.assertEqual(layers['CURRENT_COMPLETION_EVIDENCE'],'PASS')
        self.assertEqual(layers['SINGLE_BINDING_CONTINUATION'],'PASS')
        self.assertEqual(layers['PHYSICAL_EXECUTION_AND_CAPTURE'],'PASS')
        self.assertEqual(layers['ARTIFACT_SAVED'],'PASS')
        self.assertEqual(layers['PHYSICAL_STOP'],'STOP_UNCONFIRMED')


if __name__=='__main__':unittest.main()

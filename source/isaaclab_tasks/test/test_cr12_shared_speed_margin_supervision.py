"""One-attempt v2 selector and real persistence with synthetic process seams."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import supervise_cr12_shared_speed_margin as wrapper
import supervise_cr12_shared_evaluation as old_wrapper
import supervise_cr12_carrier_poisson_reference as shared
import run_cr12_shared_speed_margin as entry
import run_cr12_shared_evaluation as old_entry
import _cr12_shared_speed_margin_supervision as review
import _cr12_shared_speed_margin_profile as profile
import _cr12_shared_eval_profile as old_profile
import _cr12_arm_positioning_contract as arm_contract
import _cr12_acceleration_diagnostic_contract as acceleration
from _cr12_multi_robot_runtime import MultiRobotRuntime,ReferenceFailure
from _cr12_two_task_run_group import validate_run_group,validate_speed_margin_output
import test_cr12_failure_safe_supervision as fixture


class SpeedMarginSupervisionTests(unittest.TestCase):
    def setUp(self):
        names=('CANDIDATE','OUTPUT','LIMITS','LEDGER_SCHEMA','RECOVERY_ROLES','RECOVERY_MODE',
               'NATIVE_MODE','FABRIC_MODE','EXEC_MODE','SEQ_MODE','TRANSFER_MODE','MOUNTED_MODE')
        old={name:getattr(shared,name) for name in names}
        self.addCleanup(lambda:[setattr(shared,name,value) for name,value in old.items()])
        wrapper.configure()

    def test_precise_selector_single_slot_and_old_defaults(self):
        self.assertIs(entry.contract,profile)
        self.assertIs(shared.transfer_helpers(),review)
        self.assertEqual(shared.app_limit(),1)
        self.assertEqual(shared.cumulative_tree_limit(),13000)
        self.assertEqual(shared.LIMITS['owned_tree_s'],13000)
        self.assertEqual(shared.LIMITS['playing_s'],12500)
        self.assertEqual(shared.LIMITS['playing_updates'],19144)
        self.assertEqual(shared.LIMITS['total_physics'],14108)
        self.assertEqual(shared.LEDGER_SCHEMA,'cr12_shared_speed_margin_one_app_ledger_v1')
        self.assertEqual(review.interval_contract()['schema'],profile.CANDIDATE)
        old_wrapper.configure()
        self.assertEqual(shared.app_limit(),2)
        self.assertEqual(shared.cumulative_tree_limit(),23000)
        self.assertEqual(old_profile.BUSINESS_INTERVAL_LIMIT,12696)
        self.assertIs(old_entry.contract,old_profile)
        self.assertEqual(old_profile.EVALUATION_HORIZON_S,12696*profile.H)

    def test_exact_authorization_path_schema_and_no_inherited_group(self):
        with tempfile.TemporaryDirectory() as folder:
            auth=Path(folder)/'request.txt';auth.write_text('SYNTHETIC AUTHORIZATION',encoding='utf-8')
            digest=hashlib.sha256(auth.read_bytes()).hexdigest()
            value=dict(request_sha256=digest,run_group=dict(schema='cr12_shared_speed_margin_run_group_v1',
                group_id=profile.OUTPUT.name,output_relative_path=profile.OUTPUT.relative_to(ROOT).as_posix(),
                authorization=dict(path=str(auth),sha256=digest)))
            self.assertEqual(validate_run_group(value,candidate_contract=profile),profile.OUTPUT)
            for mode in ('old_schema','old_group','missing','auth'):
                with self.subTest(mode=mode):
                    bad=copy.deepcopy(value)
                    if mode=='old_schema':bad['run_group']['schema']='cr12_shared_evaluation_run_group_v1'
                    elif mode=='old_group':bad['run_group']['output_relative_path']=old_profile.OUTPUT.relative_to(ROOT).as_posix()
                    elif mode=='missing':bad.pop('run_group')
                    else:bad['request_sha256']='0'*64
                    with self.assertRaises(ValueError):validate_run_group(bad,candidate_contract=profile)
        for path in (old_profile.OUTPUT,ROOT/'logs/scan_assignment/20261104_cr12_shared_speed_margin/other'):
            with self.assertRaises(ValueError):validate_speed_margin_output(path)

    def test_any_spent_attempt_forbids_recovery_before_reference_reads(self):
        frozen=dict(profile={'method':'nearest'},attempt_index=2,
                    recovery_reason=dict(kind='reviewed_engineering_fix',previous_attempt=1))
        with self.assertRaises(ValueError):review.validate_frozen(frozen,index=2)
        lookup=SimpleNamespace(cumulative_tree_seconds=lambda state:0.)
        for state in ({1:{'events':['reserved']}},{1:{'events':['reserved','process_created','completed']}}):
            with self.subTest(state=state):
                with self.assertRaises(ValueError):review.admit_case(2,frozen,state,shared=lookup)
                with self.assertRaises(ValueError):review.admit_case(1,frozen,state,shared=lookup)

    def test_engineering_constructor_and_physical_outcomes_have_no_second_slot(self):
        for kind in ('TypeError','constructor','MOBILE_NATIVE'):
            with self.subTest(kind=kind):
                outer=dict(advance_allowed=False,all_owned_processes_exited=True,remaining_owned_pids=[],
                    stage_names=['app_constructor_begin'] if kind=='constructor' else ['app_constructor_begin','app_ready'],
                    transfer_validation={},native_fault_evidence=[])
                failed=dict(runtime={'first_failure':dict(type=kind,category=kind)})
                value=review.outcome(failed,outer)
                self.assertTrue(value['milestone_stop_required'])
                self.assertFalse(value['engineering_recovery_eligible'])
                self.assertFalse(value['constructor_recovery_eligible'])
                self.assertEqual(value['owned_attempt_slots_remaining'],0)
                self.assertEqual(value['physical_stop'],'STOP_UNCONFIRMED')

    def test_actual_outer_preserves_first_failure_exit_charge_and_review_error(self):
        attempt,result,first=fixture.FailureSafeSupervisorTests.run_outer(self,'review_error',candidate=profile.CANDIDATE)
        end=fixture.read(attempt/'attempt_end.json')
        self.assertEqual(result['original_runtime_first_failure'],first)
        self.assertEqual(result['review_status'],'ERROR')
        self.assertEqual(result['remaining_app_slots'],0)
        self.assertEqual(end['remaining_app_slots'],0)
        self.assertEqual(end['remaining_cumulative_tree_s'],13000-result['elapsed_seconds'])
        self.assertEqual(result['owned_process_exit_records'][2]['actual_exit_code'],7)
        self.evidence=dict(actual_supervisor_and_persistence=True,synthetic_processes=True,
            owned_exit_saved_before_review=True,remaining_attempts=0,apps_created=0)

    def test_actual_outer_summary_serialization_and_empty_artifact(self):
        attempt,result,first=fixture.FailureSafeSupervisorTests.run_outer(self,'summary_serialization_error',candidate=profile.CANDIDATE)
        self.assertEqual(result['original_runtime_first_failure'],first)
        self.assertEqual(result['classification'],'SUPERVISOR_PERSISTENCE_ERROR')
        self.assertEqual(result['remaining_app_slots'],0)
        with tempfile.TemporaryDirectory() as folder:
            raw=review.raw_checks(dict(runtime={},sealed_probe={}),folder,shared=shared)
            self.assertFalse(raw['complete']);self.assertEqual(raw['raw_decodes'],0)

    def test_dynamic_arm_contract_binding_and_exact_receipt_limits(self):
        name='scripts/environments/_cr12_arm_positioning_contract.py'
        self.assertIn(name,review.REQUIRED)
        self.assertIn(name,review.required_cpu_inputs({}))
        for contract,row,limits in ((profile,14100,(12093,13077)),
                                    (old_profile,12696,(10999,11673))):
            for robot,command in enumerate(limits):
                with self.subTest(profile=contract.CANDIDATE,robot=robot):
                    sample=dict(clock=[row+2,(row+2)*profile.H],identity={'robot_id':robot})
                    receipt=dict(profile=contract.CANDIDATE,robot_id=robot,
                        execution_phase='ARM_POSITIONING',clock=sample['clock'],identity=sample['identity'],
                        phase='OUTSIDE_STEP',pending=0,owner_token=7,
                        checks=sorted(arm_contract.ACTIVE_SOURCE_CHECKS),
                        last_committed_command_id=command,controller_generation=command,relative_row=row,
                        acceleration=dict(profile=contract.CANDIDATE,policy_version=acceleration.VERSION,
                            policy=acceleration.RECORD_MODEL_BUDGET_EVENT,
                            interval_ref=dict(event='task_station_planar_acceleration_interval',
                                journal_sequence=123,clock=sample['clock'],row=row)))
                    self.assertTrue(arm_contract.active_source_receipt_metrics(sample,receipt)['passed'])
                    for mode in ('row','command'):
                        bad=copy.deepcopy(receipt)
                        if mode=='row':
                            bad['relative_row']+=1;bad['acceleration']['interval_ref']['row']+=1
                        else:
                            bad['last_committed_command_id']+=1;bad['controller_generation']+=1
                        self.assertFalse(arm_contract.active_source_receipt_metrics(sample,bad)['passed'])
        self.evidence=dict(scope='POST_OWNED_COVERAGE_REPAIR_NOT_NATIVE',
            exact_v2_and_v1_limits=True,explicit_required_and_cpu_binding=name)

    def test_real_first_active_receipt_and_transport_checks(self):
        runtime=MultiRobotRuntime.__new__(MultiRobotRuntime)
        runtime.profile=profile;runtime._initial_post=2;runtime._seq_owner={'owner_token':7}
        events=[];runtime.event=lambda name,**fields:events.append((name,fields))
        sample=dict(clock=[3,3*profile.H],identity={'robot_id':0})
        session=SimpleNamespace(phase='ARM_POSITIONING',commits=1,
            controller=SimpleNamespace(generation=1))
        session.phase_context=lambda:dict(robot_id=0,execution_phase=session.phase)
        slot=SimpleNamespace(sample=sample,robot=0,session=session,source_valid=False,source_evidence={},
            acceleration_ref=dict(event='task_station_planar_acceleration_interval',
                journal_sequence=123,clock=sample['clock'],row=1))
        runtime._complete_source_receipt(slot)
        self.assertTrue(slot.source_valid);self.assertEqual(events[-1][0],'m2_slot_source')
        for mode in ('clock','row','sequence','identity'):
            with self.subTest(corrupt=mode):
                bad=copy.deepcopy(slot.receipt)
                if mode=='clock':bad['acceleration']['interval_ref']['clock']=[2,2*profile.H]
                elif mode=='row':bad['acceleration']['interval_ref']['row']=2
                elif mode=='sequence':bad['acceleration']['interval_ref']['journal_sequence']=0
                else:bad['identity']={'robot_id':1}
                self.assertFalse(arm_contract.active_source_receipt_metrics(sample,bad)['passed'])
        slot.source_valid=False;slot.acceleration_ref['journal_sequence']=0
        before=len(events)
        with self.assertRaises(ReferenceFailure) as caught:runtime._complete_source_receipt(slot)
        self.assertEqual(caught.exception.category,'ACTIVE_SOURCE_RECEIPT_FAILED')
        self.assertFalse(slot.source_valid);self.assertEqual(len(events),before)
        slot.acceleration_ref['journal_sequence']=124;session.phase='TRANSPORT_JOINT_HOLD'
        runtime._complete_source_receipt(slot)
        self.assertTrue(slot.source_valid)
        self.assertIn('carrier_response',slot.receipt['checks'])
        self.assertNotIn('fixed_station',slot.receipt['checks'])
        slot.receipt['checks'].remove('carrier_response')
        self.assertFalse(arm_contract.active_source_receipt_metrics(sample,slot.receipt)['passed'])
        self.evidence=dict(scope='POST_OWNED_COVERAGE_REPAIR_NOT_NATIVE',
            actual_runtime_receipt_method=True,synthetic_copied_sample=True,
            no_receipt_on_rejected_acceleration_ref=True)


if __name__=='__main__':unittest.main(verbosity=2)

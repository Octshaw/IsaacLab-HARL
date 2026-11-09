"""Offline intervention/branch/budget witnesses, never a PhysX or App qualification."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import supervise_cr12_mobile_base_scan as S
from _cr12_transport_hold_analysis import comparison_contract
from _cr12_policy_startup_recovery import recovery_manifest
from _cr12_mobile_native import THRESHOLDS,WRITE_API,GETTERS
import test_cr12_mobile_startup_budget as budget_tests
from test_cr12_mobile_startup_budget import write
from test_cr12_mobile_base_supervisor import natural


def manifest(kind):
    return dict(profile=S.TRANSPORT_PROFILE,intervention_id=kind,stationary_root_pose_wxyz=[0.,0.,.053,1.,0.,0.,0.],
        maximum_business_ticks=120,warm_ticks=2,tree_timeout_seconds=900,constructor_timeout_seconds=180,
        comparison_contract=comparison_contract())


def fixture(folder,*,kind=S.INTERVENTIONS[0],failure=True):
    """Hand-authored native-shaped evidence. No controller/physics result is fabricated as real."""
    folder.mkdir(exist_ok=True,parents=True)
    ticks=11 if failure else 120; ref=[0.,0.,.053,1.,0.,0.,0.]
    binding=dict(run_instance_id=folder.name,env_id=0,episode_generation=0,robot_id=0,task_id=0,
        claim_token=0,source_store_version=1,committed_store_version=2,goal_id='g0',capture_id='c0',attempt_id=folder.name)
    goal=[[float(i==j) for j in range(4)] for i in range(4)]
    goal_hash='a'*64
    initial=dict(q=[0.]*6,dq=[0.]*6,q_cmd=[0.]*6,dq_cmd=[0.]*6,integrator_previous=[0.]*6,
        integrator_generation=0,business_tick=0,clock=[2,2/120],root_pose_wxyz=ref,root_link_velocity_w=[0.]*6)
    primary=None if not failure else dict(category='mobile_transport',observed_physics_steps=ticks,
        message='Transport q deviation exceeds the frozen enclosure',phase='NAVIGATING')
    metrics={k:0. for k in (*S._motion_limits(THRESHOLDS),'root_body_position_m','root_body_rotation_rad',
        'fk_position_m','fk_rotation_rad','jacobian_max_abs','instantaneous_twist_max_abs',
        'position_tracking_m','rotation_tracking_rad','fd_linear_mps','fd_angular_rps','root_body_twist_max_abs')}
    counts={**{k:ticks+1 for k in ('identity','root_body','fk','jacobian','instantaneous_twist')},
        **{k:ticks for k in ('clock','root_tracking','root_interval_velocity','base_native_speed','base_actual_increment','base_native_acceleration')}}
    native=dict(write_api=WRITE_API,thresholds=copy.deepcopy(THRESHOLDS),root_write_calls=0 if kind==S.INTERVENTIONS[0] else ticks,
        root_write_attempts=0 if kind==S.INTERVENTIONS[0] else ticks,root_velocity_writes=0,joint_state_writes=0,
        physics_step_calls=0,observations=ticks,stationary_diagnostic_observations=ticks,mechanism_window=None,
        moving_mechanism_qualification='NOT_APPLICABLE_STATIONARY_DIAGNOSTIC',first_failure=None,poisoned=False,
        pending_command=False,maxima=metrics,check_counts=counts,provider=dict(device='cuda:0',native_reads=ticks+1,
            read_attempts=ticks+1,synchronization_calls=ticks+1,synchronization_advances_clock=False,
            getter_calls={k:ticks+1 for k in GETTERS},identity=dict(fixed_base=True,body_count=7,joint_count=6,
                collider_count=10,body_paths=[str(i) for i in range(7)],joint_paths=[str(i) for i in range(6)],
                body_indices=list(range(7)),joint_indices=list(range(6)))))
    rows=[]
    for i in range(1,ticks+1):
        fail=failure and i==ticks; q=[0.]*6
        if fail:q[4]=.0018
        row=dict(business_step=i,intervention_id=kind,mode=kind,binding=binding,goal_hash=goal_hash,
            clock=[i+2,(i+2)/120],actual_root_pose_wxyz=ref,command_root_pose_wxyz=ref,
            root_link_velocity_w=[0.]*6,interval_twist_w=[0.]*6,write_calls=0 if kind==S.INTERVENTIONS[0] else i,
            q=q,dq=[0.]*6,post_physics_q=q,post_physics_dq=[0.]*6,q_cmd=[0.]*6,dq_cmd=[0.]*6,
            command_input=dict(actual_q=[0.]*6,actual_dq=[0.]*6,previous_cmd=[0.]*6,generation=i-1,
                transport_q=[0.]*6,dt=1/120,clock=[i+1,(i+1)/120]),
            checks_passed=True,fully_guarded=not fail,moving_mechanism_pass=False,first_failure=primary if fail else None,
            transport_error_rad=q,transport_constraint_limit_rad=S.math.radians(.1),transport_constraint_pass=not fail,
            fd_linear_error_mps=0.,fd_angular_error_rps=0.,render_count=(i-1 if fail else i)//2,
            guard_status={f'guard_{k}':'NOT_RUN' if fail and k in ('geometry','frame','render_clock') else 'PASS'
                          for k in ('clock','joint','contact','geometry','frame','render_clock')})
        row.update({k:0. for k in S._motion_limits(THRESHOLDS)})
        rows.append(row)
    declared=manifest(kind);native['initial_root_pose_wxyz']=ref
    d=dict(**declared,initial_snapshot=initial,completed_business_ticks=ticks,
        stop_reason='TRANSPORT_GUARD' if failure else 'WINDOW_COMPLETE',first_failure=primary,
        transport_constraint_pass=not failure,diagnostic_evidence_complete=True,
        raw_path=str(folder/'transport_hold_ticks.jsonl'),last_fully_guarded_tick=ticks-int(failure),native=native,
        original_move_scan_pass=False,moving_mechanism_pass=False,diagnostic_cap_is_terminal_time_limit=False,
        original_host_horizon=360,original_claim_admission_ticks=3132,
        initial_comparability=dict(schema='cr12_transport_hold_analysis_v1',available_observations_match=True,
            full_initial_comparability='INCONCLUSIVE',missing_initial_fields=['integrator_generation']),
        counters=dict(physics_ticks=ticks,warm_ticks=2,root_pose_writes=native['root_write_calls'],root_velocity_writes=0,
            joint_state_writes=0,command_submissions=ticks,integrator_generation=ticks,camera_begin_calls=0,camera_on_count=0),
        lifecycle=dict(claims=1,preallocated_claim_requests=1,capture_requests=0,deliveries=0,pending_terminal_slots=0,retained_binding=True))
    entry=dict(transport_diagnostic=d,completed_physics_steps=ticks,failures=[] if not failure else [primary],secondary_failures=[],
        host_summary=dict(global_physics_ticks=ticks,last_completed_guarded_tick=ticks-int(failure),total_transitions=(ticks-1)//12 if failure else ticks//12),
        mobile_execution=dict(adapter_binding=binding,goal_hash=goal_hash,goal_hash_unchanged=True,arm_start_step=0,hold_ticks=0,
            pending_result=False,camera_on_during_navigation=0,camera_off_checks=ticks),
        authority_claims=[dict(binding,global_start_step=0,target_matrix=goal)],authority_deliveries=[],requests=[{'preallocated':True}],
        terminal_transport=dict(historical_rows=0,ack_completed=False),
        camera_backend=dict(request_count=0,lifecycle={'begin_calls':0},product_event_count=0,unique_product_event_count=0,
            request=None,camera_update_count=0,acquired=False,retirements=[],off={'updates_enabled':False},errors=[],
            switches=[dict(actual=False,requested=False)]),camera_resources_released=True,resource_release_before_stop=True,
        simulation_stop_returned=True,camera_release=dict(complete=True,errors=[]),
        app=dict(device='cuda:0',headless=False,enable_cameras=True,vulkan_setting=False),
        gui_startup_diagnostics=dict(after_app={'frozen_startup_checks_passed':True}))
    recovery=recovery_manifest()
    entry['policy_startup_recovery']=dict(passed=True,read_only=True,candidate=recovery['candidate'],
        native_size=recovery['expected_native_size'],native_maximized=False,composed_settings=recovery['expected_settings'],
        checks={k:True for k in (*recovery['expected_settings'],'native_size_1440x900','native_not_maximized')})
    result=natural();result['stage_names'].append('policy_startup_recovery_verified')
    result.update(process_exit_pass=True,input_code_unchanged=True,source_config_unchanged=True,native_fault_evidence=[],
        startup_recovery=recovery,kit_log={'actual_graphics_api':'D3D12'},console_evidence=dict(
            final_kit_argv=['--/app/vulkan=false','--/app/window/scaleToMonitor=false','--/app/window/dpiScaleOverride=1.0',
                '--/app/userConfigPath='+(folder/'private_config/user.config.json').as_posix(),*recovery['kit_tokens']],
            loaded_user_configs=[str(folder/'private_config/user.config.json')]))
    frozen=dict(transport_diagnostic=declared,path_preflight=dict(target_world_sha256=goal_hash,target_world_matrix=goal))
    write(folder/'preflight.json',frozen)
    save_rows(folder,rows)
    return entry,result,rows,frozen


def save_rows(folder,rows):
    (folder/'transport_hold_ticks.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in rows),encoding='utf-8')


class TransportSupervisionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.folder=Path(tmp.name)
        p=patch.object(S.subprocess,'Popen',side_effect=AssertionError('No App/process in CPU test'))
        p.start();self.addCleanup(p.stop)

    def test_valid_c0_transport_failure_is_diagnostic_complete_without_transport_pass(self):
        entry,result,rows,_=fixture(self.folder)
        checks=S.transport_completion_checks(entry,result,self.folder)
        self.assertTrue(all(checks.values()),checks)
        self.assertFalse(entry['transport_diagnostic']['transport_constraint_pass'])
        self.assertEqual(entry['transport_diagnostic']['initial_comparability']['full_initial_comparability'],'INCONCLUSIVE')

    def test_c0_and_c1_complete_windows_have_distinct_write_counts(self):
        for kind in S.INTERVENTIONS:
            entry,result,rows,_=fixture(self.folder,kind=kind,failure=False)
            with self.subTest(kind=kind):self.assertTrue(all(S.transport_completion_checks(entry,result,self.folder).values()))
            self.assertFalse(entry['transport_diagnostic']['moving_mechanism_pass'])

    def test_stationary_zero_writes_fixed_b0_and_no_velocity_injection_are_numeric(self):
        entry,result,rows,_=fixture(self.folder,kind=S.INTERVENTIONS[1],failure=False)
        for case in ('missing_write','moving_reference','extra_velocity','fake_clock','feedback_input','generation','false_transport'):
            changed=copy.deepcopy(rows);bad=copy.deepcopy(entry)
            if case=='missing_write':changed[4]['write_calls']=0
            elif case=='moving_reference':changed[4]['command_root_pose_wxyz'][0]=.01
            elif case=='extra_velocity':bad['transport_diagnostic']['native']['root_velocity_writes']=1
            elif case=='fake_clock':changed[4]['clock'][0]+=1
            elif case=='feedback_input':changed[4]['command_input']['actual_q'][0]=.01
            elif case=='generation':changed[4]['command_input']['generation']=0
            else:changed[-1]['q'][4]=.002
            save_rows(self.folder,changed)
            with self.subTest(case=case):self.assertFalse(all(S.transport_completion_checks(bad,result,self.folder).values()))

    def test_independent_native_and_cache_use_original_tolerance_without_false_exactness(self):
        entry,result,rows,_=fixture(self.folder,failure=False)
        rows[4]['post_physics_q'][0]=5e-8
        rows[5]['command_input']['actual_q'][0]=5e-8
        # Separate source arrays in actual JSON, unlike Python list aliases in this fixture.
        rows[4]['q']=[0.]*6;rows[4]['transport_error_rad']=[0.]*6
        save_rows(self.folder,rows)
        self.assertTrue(S.transport_completion_checks(entry,result,self.folder)['stationary_raw_and_feedback'])
        rows[4]['post_physics_q'][0]=2e-7;save_rows(self.folder,rows)
        self.assertFalse(S.transport_completion_checks(entry,result,self.folder)['stationary_raw_and_feedback'])

    def test_failure_tick_must_be_first_actual_transport_crossing_with_earlier_guards_passed(self):
        entry,result,rows,_=fixture(self.folder)
        for case in ('wrong_first','too_small','extra_tick','contact_failed','hidden_first','missing_initial','camera_on','receipt'):
            bad=copy.deepcopy(entry);changed=copy.deepcopy(rows)
            if case=='wrong_first':bad['transport_diagnostic']['first_failure']['category']='native'
            elif case=='too_small':changed[-1]['q'][4]=.001
            elif case=='extra_tick':changed.append(copy.deepcopy(changed[-1]))
            elif case=='contact_failed':changed[-1]['guard_status']['guard_contact']='FAIL'
            elif case=='hidden_first':changed[-2]['q'][4]=.002
            elif case=='missing_initial':del bad['transport_diagnostic']['initial_snapshot']['q']
            elif case=='camera_on':bad['camera_backend']['lifecycle']['begin_calls']=1
            else:bad['authority_deliveries']=[{'outcome':'completed'}]
            save_rows(self.folder,changed)
            with self.subTest(case=case):self.assertFalse(all(S.transport_completion_checks(bad,result,self.folder).values()))

    def test_diagnostic_command_and_bounds_keep_legacy_default(self):
        old=dict(startup_recovery=recovery_manifest())
        original=S.build_command(self.folder,old)
        self.assertIn(S.ENTRY,original);self.assertNotIn('--intervention-id',original)
        old['transport_diagnostic']=manifest(S.INTERVENTIONS[0]);old['startup_diagnostics']=S.STARTUP_DIAGNOSTICS
        new=S.build_command(self.folder,old)
        self.assertIn(S.TRANSPORT_ENTRY,new);self.assertNotIn(S.ENTRY,new)
        self.assertEqual(new[new.index('--intervention-id')+1],S.INTERVENTIONS[0])
        self.assertEqual(next(x for x in new if x.startswith('--kit_args=')),next(x for x in original if x.startswith('--kit_args=')))


class TransportBudgetTests(unittest.TestCase):
    def setUp(self):
        self.base=budget_tests.StartupBudgetTests();self.base.setUp();self.addCleanup(self.base.doCleanups)
        self.root,self.output=self.base.root,self.base.output
        self.base.original['path_preflight'].update(target_world_sha256='a'*64,
            target_world_matrix=[[float(i==j) for j in range(4)] for i in range(4)])
        second=self.base.frozen();self.base.failure(2,second);self.base.reservation(2);S.record_process_creation(2,pid=202)
        names=[S.AMENDMENT_NAME]
        for i in (1,2):names.extend([f'app_budget/attempt_{i:02d}_reserved.json',f'app_budget/attempt_{i:02d}_process_created.json',
            f'attempt_{i:02d}/preflight.json',f'attempt_{i:02d}/result.json',f'attempt_{i:02d}/supervisor_result.json'])
        value=dict(version=1,task=S.TASK,amendment_id=S.TRANSPORT_AMENDMENT_ID,authorized_on='2026-10-11',
            historical_effective_maximum_apps=3,historical_actual_processes_created=2,retained_original_balance=1,
            newly_added_apps=1,maximum_new_apps=2,effective_maximum_apps=4,allowed_new_attempts=[3,4],
            user_request_sha256=S.TRANSPORT_REQUEST_SHA256,previous_amendment_sha256=S.sha(self.output/S.AMENDMENT_NAME),
            purpose='bounded_transport_hold_root_setter_discrimination',historical_evidence_sha256={
                (self.output/p).relative_to(self.root).as_posix():S.sha(self.output/p) for p in names})
        write(self.output/S.TRANSPORT_AMENDMENT_NAME,value)

    def frozen(self,index=3,kind=S.INTERVENTIONS[0]):
        frozen=self.base.frozen(2)
        frozen.update(transport_diagnostic=manifest(kind),transport_authorization_amendment_sha256=S.sha(self.output/S.TRANSPORT_AMENDMENT_NAME))
        frozen['retry_reason']=dict(kind='transport_hold_baseline' if index==3 else 'conditional_fixed_setter' if kind==S.INTERVENTIONS[1] else 'local_engineering_fix')
        return frozen

    def test_append_max4_keeps_prior2_and3_ledger_bytes(self):
        before={i:(self.output/f'app_budget/attempt_{i:02d}_reserved.json').read_bytes() for i in (1,2)}
        frozen=self.frozen();self.assertEqual(S.retry_admission(3,frozen)['actual_processes_created'],2)
        self.base.failure(3,frozen);S.reserve_attempt(3,frozen);S.record_process_creation(3,pid=303)
        status=S.budget_status();self.assertEqual((status['maximum_apps'],status['actual_diagnostic_processes_created']),(4,1))
        for i in (1,2):self.assertEqual((self.output/f'app_budget/attempt_{i:02d}_reserved.json').read_bytes(),before[i])
        with self.assertRaises(ValueError):S.attempt_path(5)
        with self.assertRaises(FileExistsError):S.record_process_creation(3,pid=303)

    def test_c0_mandatory_and_exact_preregistered_comparison(self):
        with self.assertRaises(ValueError):S.retry_admission(3,self.frozen(kind=S.INTERVENTIONS[1]))
        bad=self.frozen();bad['transport_diagnostic']['comparison_contract']['joint_and_command_atol']=.1
        with self.assertRaises(ValueError):S.retry_admission(3,bad)
        bad=self.frozen();bad['transport_diagnostic']['maximum_business_ticks']=121
        with self.assertRaises(ValueError):S.retry_admission(3,bad)

    def prior_c0(self,*,failure):
        frozen=self.frozen();folder=self.output/'attempt_03'
        entry,result,rows,minimal=fixture(folder,failure=failure)
        self.base.failure(3,frozen)
        write(folder/'result.json',entry);write(folder/'supervisor_result.json',result)
        self.base.reservation(3,maximum=4)
        reservation=S.read_json(S.budget_file(3,'reserved'));reservation['transport_authorization_amendment_sha256']=S.sha(self.output/S.TRANSPORT_AMENDMENT_NAME)
        write(S.budget_file(3,'reserved'),reservation);S.record_process_creation(3,pid=303)
        return entry,result,rows,minimal

    def test_c1_requires_full_valid_c0_and_available_comparison_not_full_historical_snapshot(self):
        entry,result,rows,_=self.prior_c0(failure=False)
        self.assertTrue(all(S.transport_completion_checks(entry,result,self.output/'attempt_03').values()))
        self.assertEqual(S.retry_admission(4,self.frozen(4,S.INTERVENTIONS[1]))['actual_processes_created'],3)
        entry['transport_diagnostic']['initial_comparability']['available_observations_match']=False
        write(self.output/'attempt_03/result.json',entry)
        with self.assertRaises(RuntimeError):S.retry_admission(4,self.frozen(4,S.INTERVENTIONS[1]))

    def test_c0_engineering_replacement_requires_changed_tested_evidence(self):
        entry,result,rows,_=self.prior_c0(failure=False)
        entry['transport_diagnostic']['stop_reason']='ENGINEERING_ERROR'
        entry['failures']=[dict(type='KeyError',message='missing new diagnostic field')]
        write(self.output/'attempt_03/result.json',entry)
        path=self.root/self.base.changed;path.write_text('tested local fix')
        frozen=self.frozen(4)
        frozen['retry_reason'].update(changed_input_paths=[self.base.changed],cpu_checks_passed=True,
            previous_failure_sha256=S.sha(self.output/'attempt_03/result.json'))
        self.assertEqual(S.retry_admission(4,frozen)['actual_processes_created'],3)
        frozen['retry_reason']['cpu_checks_passed']=False
        with self.assertRaises(RuntimeError):S.retry_admission(4,frozen)

    def test_actual_transport_guard_or_other_safety_failure_stops_remaining_app(self):
        entry,result,rows,minimal=self.prior_c0(failure=True)
        for reason in ('TRANSPORT_GUARD','OTHER_PHYSICAL_GUARD','WINDOW_COMPLETE'):
            entry['transport_diagnostic']['stop_reason']=reason;write(self.output/'attempt_03/result.json',entry)
            for kind in S.INTERVENTIONS:
                with self.subTest(reason=reason,kind=kind),self.assertRaises(RuntimeError):S.retry_admission(4,self.frozen(4,kind))

    def test_unknown_creation_refused_and_no_process_not_counted_as_app(self):
        frozen=self.frozen();self.base.failure(3,frozen);S.reserve_attempt(3,frozen)
        with self.assertRaises(RuntimeError):S.retry_admission(4,self.frozen(4))
        S.record_process_creation(3,error='Popen creation failure')
        self.assertEqual(S.budget_status()['actual_processes_created'],2)


if __name__=='__main__':unittest.main()

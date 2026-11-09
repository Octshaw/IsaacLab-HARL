"""Synthetic offline supervision predicates. No Popen, App, model or PhysX execution."""
from __future__ import annotations
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import supervise_cr12_mobile_base_scan as S
from _cr12_mobile_native import THRESHOLDS, WRITE_API, GETTERS
from _cr12_policy_startup_recovery import recovery_manifest
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cr12_mobile_base_entry import business_fixture


def write(path, value):
    path.write_text(json.dumps(value, allow_nan=False), encoding='utf-8')


def natural():
    return dict(conda_exit_code=0, target_exit_code=0, all_owned_processes_exited=True,
        remaining_owned_pids=[], console_drain_complete=True, timed_out=False, termination_requested=False,
        supervisor_errors=[], job_assigned=True, process_resumed=True,
        stage_names=['process_started','app_constructor_begin','app_ready','app_close_begin'])


def synthetic_mobile(folder):
    """Handwritten native-shaped records only; not a physical qualification fixture."""
    ticks = 852
    goal = [[float(i==j) for j in range(4)] for i in range(4)]
    digest = hashlib.sha256(struct.pack('<16d', *(v for row in goal for v in row))).hexdigest()
    binding = dict(robot_id=0, task_id=0, claim_token=3, goal_id='g3', capture_id='c3', attempt_id='a3', episode_generation=1)
    identity = dict(fixed_base=True, body_count=7, joint_count=6, collider_count=10,
        body_paths=[f'body{i}' for i in range(7)], joint_paths=[f'joint{i}' for i in range(6)],
        root_paths=['fixedroot'], colliders=[[f'c{i}', 'agv'] for i in range(10)],
        body_indices=list(range(7)), joint_indices=list(range(6)))
    spatial = ('identity','root_body','fk','jacobian','instantaneous_twist')
    maxima = {k:0. for k in ('root_body_position_m','root_body_rotation_rad','fk_position_m','fk_rotation_rad',
        'jacobian_max_abs','instantaneous_twist_max_abs','position_tracking_m','rotation_tracking_rad',
        'fd_linear_mps','fd_angular_rps','root_body_twist_max_abs')}
    provider = dict(device='cuda:0', identity=identity, native_reads=ticks+1, read_attempts=ticks+1,
        synchronization_calls=ticks+1, synchronization_advances_clock=False,
        getter_calls={k:ticks+1 for k in GETTERS})
    expected = S._pose_error(S._reference_pose(120), S._reference_pose(0))
    native = dict(write_api=WRITE_API, thresholds=copy.deepcopy(THRESHOLDS), root_write_attempts=720,
        root_write_calls=720, root_velocity_writes=0, joint_state_writes=0, physics_step_calls=0,
        observations=ticks, hold_no_write_checks=ticks-720, first_failure=None, poisoned=False,
        pending_command=False, provider=provider, maxima=maxima,
        check_counts={**{k:ticks+1 for k in spatial}, **{k:ticks for k in ('clock','root_tracking','root_interval_velocity',
            'base_native_speed','base_actual_increment','base_native_acceleration')}},
        initial_root_pose_wxyz=S._reference_pose(0), current_root_pose_wxyz=S._reference_pose(720),
        mechanism_window=dict(completed=True, ticks=120, raw_row_count=120,
            expected_translation_m=expected[0], expected_rotation_rad=expected[1],
            measured_translation_m=expected[0], measured_rotation_rad=expected[1]), mechanism_window_raw_count=120)
    rows=[]
    for i in range(1,ticks+1):
        pose, prev = S._reference_pose(i), S._reference_pose(i-1)
        interval=[(pose[k]-prev[k])*120 for k in range(3)]+[0.,0.,
            (2*math.atan2(pose[6],pose[3])-2*math.atan2(prev[6],prev[3]))*120]
        previous_velocity=rows[-1]['root_link_velocity_w'] if rows else [0.]*6
        increment=S._pose_error(pose,prev)
        metrics=dict(base_linear_speed_mps=S._norm(interval[:3]),base_angular_speed_rps=S._norm(interval[3:]),
            base_translation_increment_m=increment[0],base_rotation_increment_rad=increment[1],
            base_linear_acceleration_mps2=S._norm([x-y for x,y in zip(interval[:3],previous_velocity[:3])])*120,
            base_angular_acceleration_rps2=S._norm([x-y for x,y in zip(interval[3:],previous_velocity[3:])])*120)
        row=dict(business_step=i, navigation_tick=min(i,720), write_calls=min(i,720),
            mode='NAVIGATING' if i<=720 else 'NO_ROOT_WRITE', clock=[i+2,(i+2)/120],
            actual_root_pose_wxyz=pose, command_root_pose_wxyz=pose, root_link_velocity_w=interval,
            interval_twist_w=interval, fd_linear_error_mps=0., fd_angular_error_rps=0.,
            q=[0.]*6, q_cmd=[0.]*6, dq_cmd=[0.]*6, binding=copy.deepcopy(binding), goal_hash=digest,
            native_source='independent_native_getters', checks_passed=True)
        row.update(metrics)
        for key,value in metrics.items():maxima[key]=max(maxima.get(key,0.),value)
        if i<=120:
            row.update(body_link_poses={n:pose for n in ('agv','link_1','link_2','link_3','link_4','link_5','link_6')},
                       body_com_velocity_w=[[0.]*6 for _ in range(7)], body_link_velocity_w=[[0.]*6 for _ in range(7)])
        rows.append(row)
    phases=[dict(phase=p,business_step=t,goal_hash=digest) for p,t in
        [('PRECLAIM',0),('NAVIGATING',0),('BASE_HOLD',720),('BASE_HOLD_READY',840),('ARM_POSITIONING',840)]]
    execution=dict(native=native, raw_path=str(folder/'mobile_native_ticks.jsonl'), mechanism_window=dict(passed=True),
        navigation_ticks=720, hold_ticks=120, arm_start_step=840, base_hold=dict(reached=True,samples=121,stable_span_s=1.),
        failure=None, phase='ARM_POSITIONING', actual_path_length_m=.3, world_goal=goal, goal_hash=digest,
        goal_hash_unchanged=True,binding=binding,stage_events=phases,camera_on_during_navigation=0,
        camera_off_checks=840,camera_render_checks=420,camera_identity={'synthetic':True})
    entry=dict(mobile_execution=execution,completed_physics_steps=ticks,
        authority_claims=[dict(binding,target_matrix=goal)], device_identity_samples=[{'synthetic':True}],
        requests=[dict(global_start_step=840)])
    write(folder/'preflight.json',dict(path_preflight=dict(target_world_sha256=digest,target_world_matrix=goal)))
    return entry,rows


class MobileSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.directory=Path(self.temp.name).resolve()

    def raw(self, rows):
        (self.directory/'mobile_native_ticks.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')

    def test_numeric_native_navigation_hold_and_identity_schema(self):
        entry,rows=synthetic_mobile(self.directory); self.raw(rows)
        checks=S.mobile_checks(entry,self.directory)
        self.assertTrue(all(checks.values()),checks)
        # Small feedback commands are lawful; transport is not forced zero velocity.
        rows[1]['q_cmd'][0]=1e-6; rows[1]['dq_cmd'][0]=.00012; self.raw(rows)
        self.assertTrue(S.mobile_checks(entry,self.directory)['B_navigation_and_measured_hold'])

    def test_raw_zero_motion_wrong_binding_and_write_during_hold_rejected(self):
        original,rows=synthetic_mobile(self.directory)
        mutations=[('zero',119,'actual_root_pose_wxyz',S._reference_pose(0),'A_native_mechanism'),
            ('holdwrite',725,'write_calls',721,'B_navigation_and_measured_hold'),
            ('claim',12,'binding',{},'B_fixed_goal_and_identity'),
            ('speed',800,'root_link_velocity_w',[.02,0.,0.,0.,0.,0.],'B_navigation_and_measured_hold')]
        for label,index,key,value,group in mutations:
            changed=copy.deepcopy(rows);changed[index][key]=value; self.raw(changed)
            with self.subTest(case=label): self.assertFalse(S.mobile_checks(original,self.directory)[group])

    def test_guard_maxima_counts_late_camera_and_missing_native_fail_closed(self):
        entry,rows=synthetic_mobile(self.directory);self.raw(rows)
        for label in ('jacobian','count','camera','missing'):
            bad=copy.deepcopy(entry)
            if label=='jacobian': bad['mobile_execution']['native']['maxima']['jacobian_max_abs']=.01
            elif label=='count': bad['mobile_execution']['native']['check_counts']['fk']=1
            elif label=='camera': bad['requests'][0]['global_start_step']=0
            else: bad['mobile_execution'].pop('native')
            with self.subTest(case=label): self.assertFalse(all(S.mobile_checks(bad,self.directory).values()))

    def test_120_window_and_later_partial_failure_retain_independent_facts(self):
        entry,rows=synthetic_mobile(self.directory)
        native=entry['mobile_execution']['native']
        rows=rows[:120];self.raw(rows)
        entry['completed_physics_steps']=120
        native.update(root_write_attempts=120,root_write_calls=120,observations=120,hold_no_write_checks=0)
        native['check_counts']={k:121 if k in ('identity','root_body','fk','jacobian','instantaneous_twist') else 120
            for k in native['check_counts']}
        native['provider'].update(native_reads=121,read_attempts=121,synchronization_calls=121,
            getter_calls={k:121 for k in GETTERS})
        native['current_root_pose_wxyz']=rows[-1]['actual_root_pose_wxyz']
        result=S.mobile_checks(entry,self.directory)
        self.assertTrue(result['A_native_mechanism']);self.assertTrue(result['A_native_consistency'])
        self.assertFalse(result['B_navigation_and_measured_hold'])
        rows.append(dict(business_step=121,checks_passed=False,error='post-physics failure'));self.raw(rows)
        entry['completed_physics_steps']=121
        native.update(first_failure={'tick':121},poisoned=True)
        result=S.mobile_checks(entry,self.directory)
        self.assertTrue(result['A_native_mechanism']);self.assertFalse(result['A_native_consistency'])
        # Successful parking remains a fact after a later Scanner failure.
        entry,rows=synthetic_mobile(self.directory);rows[-1]['checks_passed']=False;self.raw(rows)
        entry['mobile_execution'].update(phase='STOP_UNCONFIRMED',failure={'phase':'ARM_POSITIONING'})
        result=S.mobile_checks(entry,self.directory)
        self.assertTrue(result['A_native_mechanism']);self.assertTrue(result['B_navigation_and_measured_hold'])
        self.assertFalse(result['A_native_consistency'])

    def test_measured_speed_increment_acceleration_fields_fail_closed(self):
        entry,rows=synthetic_mobile(self.directory)
        for key,limit in S._motion_limits(THRESHOLDS).items():
            changed=copy.deepcopy(rows);changed[50][key]=limit+.01;self.raw(changed)
            with self.subTest(metric=key):
                result=S.mobile_checks(entry,self.directory)
                self.assertFalse(result['A_native_consistency']);self.assertFalse(result['A_native_mechanism'])
        changed=copy.deepcopy(rows);del changed[5]['base_translation_increment_m'];self.raw(changed)
        self.assertFalse(S.mobile_checks(entry,self.directory)['A_native_consistency'])

    def test_natural_exit_requires_owned_tree_actual_zero_and_complete_drain(self):
        result=natural();self.assertTrue(S.natural_exit_pass(result))
        for key,value in [('target_exit_code',False),('target_exit_code',None),('conda_exit_code',1),
                          ('job_assigned',False),('remaining_owned_pids',[123]),('console_drain_complete',False),
                          ('termination_requested',True)]:
            bad=copy.deepcopy(result);bad[key]=value
            with self.subTest(key=key):self.assertFalse(S.natural_exit_pass(bad))

    def test_missing_completion_is_closed_and_no_runtime_calls(self):
        with patch.object(S.subprocess,'Popen',side_effect=AssertionError('CPU test must not spawn')):
            checks=S.completion_checks({},natural(),self.directory)
        self.assertFalse(any(checks.values()),checks)
        result=natural();result['process_exit_pass']=True
        checks=S.completion_checks({},result,self.directory)
        self.assertTrue(checks['E_natural_exit'])
        self.assertFalse(all(checks.values()))

    def test_terminal_ack_trace_shapes_and_one_claim_with_delayed_request(self):
        host,histories=business_fixture()
        current=dict(episode_generation=[2],transition_generation=[0],completion_count=[[0]],ownership=[[-1]])
        terminal=dict(completion_count=[[1]],ownership=[[-1]],facts_consume_token=[22],authority_receipt_id=[33])
        T=71
        summary=dict(total_transitions=T,request_count=1,bind_count=1,delivered_count=1,
            transaction_count=T,robots=1,tasks=1,num_envs=1,global_physics_ticks=T*12,task_physics_ticks=T*12,
            setup_ticks=0,partial_block_ticks=0,terminal_finished=True,proxy_env_constructed=False,
            rebuilds=[dict(kind='initial'),dict(kind='safe_terminal_logical',physics_unchanged=True,
                clock_before=[854,854/120],clock_after=[854,854/120])])
        host.requests[0]['authority_receipt']=host.deliveries[0]
        entry=dict(terminal_history=histories,host_summary=summary,authority_claims=host.claims,
            authority_deliveries=host.deliveries,requests=host.requests,terminal_critic_dimension=43,
            terminal_before_reset=terminal,current_after_reset=current,
            terminal_transport=dict(historical_rows=1,pending_slots_after_facade=0,ack_completed=True),
            custody_after_rebuild=dict(count=1,all_readonly=True,rgba_sha256=['a'*64]),completed_physics_steps=T*12,
            initialization=dict(after_reset_clock=[2,2/120],before_reset_clock=[0,0.],reset_calls=1,hidden_settle_steps=0),
            camera_backend_final=dict(max_requests=1,request_count=1,errors=[],close_evidence_errors=[],
                lifecycle={k:1 for k in ('prepare_calls','initialize_calls','begin_calls','off_confirmed_count',
                    'retire_effective_count','release_effective_count')}),device_identity_samples=[{},{}],device_identity_unchanged=True)
        before=dict(episode_generation=[1],transition_generation=[0],completion_count=[[0]],ownership=[[-1]])
        rows=[]
        for i in range(1,T+1):
            after=copy.deepcopy(current) if i==T else dict(episode_generation=[1],transition_generation=[i],
                completion_count=[[0]],ownership=[[0]])
            rows.append(dict(index=i,event='mobile_canonical_transition',before=before,after=after,
                claim_committed=i==1,admitted_effective_assignment=[[0]],claims=1,
                deliveries=int(i==T),requests=int(i==T),terminal_history=histories if i==T else []))
            before=after
        path=self.directory/'mobile_lifecycle_trace.jsonl'
        path.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
        # Artifact verification is exercised by the unchanged original helper; this case isolates D and trace shape.
        with patch.object(S.base,'request_complete',return_value=True):
            result=S.lifecycle_checks(entry,self.directory)
            self.assertTrue(all(result.values()),result)
            entry['terminal_transport']['pending_slots_after_facade']=1
            self.assertFalse(S.lifecycle_checks(entry,self.directory)['D_authority_terminal_ack'])
            entry['terminal_transport']['pending_slots_after_facade']=0
            rows[5]['claim_committed']=True
            path.write_text(''.join(json.dumps(r)+'\n' for r in rows),encoding='utf-8')
            self.assertFalse(S.lifecycle_checks(entry,self.directory)['lifecycle_trace'])

    def test_exact_audio_info_excluded_before_real_native_fault_cap(self):
        audio='2026-10-10 10:00:00 [1,234ms] [Info] [carb.audio.notify] audio device notification DEVICE_REMOVED {device = 0xabc, direction = playback, context = abc}'
        path=self.directory/'console.log'
        path.write_text('\n'.join([audio]*30+['GPU crash detected: DXGI_ERROR_DEVICE_REMOVED']),encoding='utf-8')
        excluded,faults=S.scan_native_faults([path])
        self.assertEqual(excluded['count'],30)
        self.assertEqual(len(faults),1)
        self.assertIn('GPU crash',faults[0]['text'])

    def reserve(self,index):
        folder=S.attempt_path(index);folder.mkdir()
        write(folder/'preflight.json',{})
        S.exclusive_json(S.budget_file(index,'reserved'),dict(task=S.TASK,attempt_index=index,
            maximum_apps=2,attempt=str(folder),preflight_sha256=S.sha(folder/'preflight.json')))

    def test_budget_creation_fact_and_unknown_refusal_no_popen(self):
        with patch.object(S,'OUTPUT',self.directory):
            (self.directory/'app_budget').mkdir()
            self.assertEqual(S.budget_status()['actual_processes_created'],0)
            self.reserve(1)
            self.assertEqual(S.budget_status()['unknown_creation_attempts'],1)
            with self.assertRaises(RuntimeError):S.retry_admission(2,{})
            S.record_process_creation(1,pid=123)
            self.assertEqual(S.budget_status()['actual_processes_created'],1)
            with self.assertRaises(FileExistsError):S.record_process_creation(1,pid=123)
            self.reserve(2);S.record_process_creation(2,pid=456)
            self.assertEqual(S.budget_status()['actual_processes_created'],2)
            with self.assertRaises(RuntimeError):S.retry_admission(2,{})
            with self.assertRaises(ValueError):S.attempt_path(3)

    def test_only_tested_ordinary_local_fix_is_retryable(self):
        with patch.object(S,'OUTPUT',self.directory):
            (self.directory/'app_budget').mkdir();self.reserve(1);S.record_process_creation(1,pid=123)
            folder=S.attempt_path(1)
            prior=dict(profile=S.profile_manifest(),path_preflight={'frozen':'same'},direct_input_sha256={'entry':'old'})
            write(folder/'preflight.json',prior)
            result=dict(all_owned_processes_exited=True,remaining_owned_pids=[],timed_out=False,
                termination_requested=False,native_fault_evidence=[],integration_runtime_pass=False)
            entry=dict(failures=[{'type':'KeyError'}],secondary_failures=[],authority_deliveries=[])
            write(folder/'result.json',entry);write(folder/'supervisor_result.json',result)
            frozen=copy.deepcopy(prior);frozen['direct_input_sha256']['entry']='new'
            frozen['retry_reason']=dict(kind='local_engineering_fix',cpu_checks_passed=True,
                changed_input_paths=['entry'],previous_failure_sha256=S.sha(folder/'result.json'))
            self.assertEqual(S.retry_admission(2,frozen)['actual_processes_created'],1)
            for label in ('native','completed','timeout','profile','untested','wronghash'):
                badentry,badresult,badfrozen=copy.deepcopy(entry),copy.deepcopy(result),copy.deepcopy(frozen)
                if label=='native':badentry['failures']=[{'type':'PoseCheckError'}]
                elif label=='completed':badentry['authority_deliveries']=[{'outcome':'completed'}]
                elif label=='timeout':badresult['timed_out']=True
                elif label=='profile':badfrozen['profile']={}
                elif label=='untested':badfrozen['retry_reason']['cpu_checks_passed']=False
                else:badfrozen['retry_reason']['previous_failure_sha256']='x'*64
                write(folder/'result.json',badentry);write(folder/'supervisor_result.json',badresult)
                with self.subTest(case=label),self.assertRaises(RuntimeError):S.retry_admission(2,badfrozen)

    def test_frozen_command_keeps_gui_cuda_camera_and_recovery_tokens(self):
        command=S.build_command(self.directory,dict(startup_recovery=recovery_manifest()))
        self.assertEqual(command.count(S.ENTRY),1)
        self.assertIn('--enable_cameras',command);self.assertNotIn('--headless',command)
        self.assertIn('--mobile-preflight',command);self.assertNotIn('--policy-seed',command)
        self.assertEqual(command[command.index('--device')+1],'cuda:0')
        kit=next(x for x in command if x.startswith('--kit_args='))
        for token in recovery_manifest()['kit_tokens']:self.assertEqual(kit.count(token),1)


if __name__=='__main__':unittest.main()

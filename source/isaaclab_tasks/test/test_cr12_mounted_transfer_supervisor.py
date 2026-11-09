"""Mounted-only CPU gates over the real new adapter/runtime and explicit fake ports."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
import supervise_cr12_carrier_poisson_reference as s
import _cr12_mounted_transfer_supervision as h
import _cr12_mounted_transfer_contract as c
import _cr12_mounted_transfer_scene as scene
import test_cr12_carrier_transfer_supervisor as a
import test_cr12_mounted_transfer_runtime as ports
from test_cr12_carrier_poisson_supervisor import write
from _cr12_transport_envelope import load_cr12_geometry

R=ROOT/'logs/scan_assignment/20261016_cr12_carrier_transfer/repro'


class MountedTransferSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.a=a.CarrierTransferSupervisorTests();self.a.setUp();self.addCleanup(self.a.doCleanups)
        self.root=self.a.root
        for owner,key,value in ((s,'MOUNTED_MODE',True),(s,'CANDIDATE',c.CANDIDATE),
            (s,'LIMITS',c.LIMITS),(s,'RECOVERY_ROLES',{c.CASE,a.c.MINIMAL_RIGID}),(h,'ROOT',self.root)):
            p=patch.object(owner,key,value);p.start();self.addCleanup(p.stop)
        for name in h.REQUIRED:
            path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('# CPU fake source '+name)

    def frozen(self):
        frozen=self.a.frozen(index=2,kind='conditional_mounted')
        frozen.update(candidate=c.CANDIDATE,case_id=c.CASE,run_role=c.CASE,profile=c.profile_manifest(),
            protocol=c.protocol_manifest(),observation_contract=c.observation_contract(),motion_contract=c.motion_contract(),
            scene_contract=c.scene_contract(),geometry_contract=scene.geometry_manifest(),backend_contract=c.backend_contract(),
            limits=c.limits(),execution_conditions=c.execution_conditions(),minimal_carrier_reference={'SYNTHETIC':True})
        write(self.root/'cpu.json',dict(status='PASS',errors=[],failures=[],source_hashes_unchanged=True,
            source_sha256={p:s.owned.sha(self.root/p) for p in h.REQUIRED}))
        frozen['direct_input_sha256']={p:s.owned.sha(self.root/p) for p in h.REQUIRED}
        frozen['asset_sha256']={'cpu.json':s.owned.sha(self.root/'cpu.json')}
        frozen['cpu_evidence_sha256']={'cpu.json':s.owned.sha(self.root/'cpu.json')}
        frozen['recovery_reason']['previous_evidence'][0]['sha256']=s.owned.sha(self.root/'cpu.json')
        return frozen

    def records(self,migrate=False,*,fixture_factory=None,callback_count=4,candidate_contract=c):
        c=candidate_contract
        _,entry,outer=self.a.base.records(case=s.execution.TARGET)
        frozen=self.frozen();attempt=s.attempt_path(2);attempt.mkdir(exist_ok=True)
        configuration=json.loads((R/'mounted_transfer_scene_fixture_02.json').read_text(encoding='utf-8'))['configuration']
        state=a.old_state.FabricSupervisorTests.state(self,s.fabric.OFF_CAPTURE);state['role']=c.CASE
        state['snapshots']['execution_endpoint']=copy.deepcopy(state['snapshots']['initialization_endpoint'])
        geometry=configuration['evidence']['geometry'];attrs=geometry['objects'][c.SCENE_PATH]['attributes']
        keys=('physxScene:enableGPUDynamics','physxScene:broadphaseType','physxScene:solverType',
            'physxScene:timeStepsPerSecond','physxScene:updateType','physxScene:enableExternalForcesEveryIteration')
        for phase in ('initialization_endpoint','execution_endpoint'):
            state['snapshots'][phase]['current_scene_attributes']={k:attrs[k] for k in keys}
        fixture=(fixture_factory or ports.Fixture)()
        # Match the actual CPU USD principal-axis convention; the adapter's
        # standalone analytic fixture legitimately uses a different eigenbasis.
        fixture.ports.com_principal=[]
        for name,path in geometry['body_paths'].items():
            attrs=geometry['objects'][path]['attributes'];q=attrs['physics:principalAxes']
            fixture.ports.com_principal.append([*q[1:],q[0]])
            fixture.ports.usd_bodies[name]['diagonalInertia']=attrs['physics:diagonalInertia']
        fixture.ports.refresh_parameters()
        fixture.runtime._endpoint_state_check=lambda phase:copy.deepcopy(state['snapshots'][phase])
        old_factory=fixture.runtime.backend_factory
        def backend(runtime):
            value=old_factory(runtime);value.ground_path=scene.GROUND;return value
        fixture.runtime.backend_factory=backend
        context=dict(geometry=geometry,info=dict(colliders=geometry['colliders']),envelope_geometry=load_cr12_geometry())
        fixture.runtime.geometry_check=lambda sample:scene.validate_current_geometry(context,sample)
        workers=[ports.Worker(),ports.Worker()] if migrate else []
        try:
            for i in range(callback_count):
                if workers:workers[i%2].call(fixture.step)
                else:fixture.step()
        finally:
            for worker in workers:worker.close()
        fixture.step();fixture.demo.on_simulation_event('STOPPED')
        fixture.rows.insert(0,dict(event='carrier_scene_configuration',configuration=configuration))
        entry.update(candidate=c.CANDIDATE,case_id=c.CASE,run_role=c.CASE,carrier_transfer_milestone=False,
            mounted_transfer_milestone=True,no_cr12=False,no_mount=False,strong_propagation='NOT_ESTABLISHED',
            profile=c.profile_manifest(),protocol=c.protocol_manifest(),runtime=fixture.runtime.summary(),sealed_probe=fixture.runtime.sealed_probe,
            fabric_intervention=state,carrier_configuration=configuration,native_view=fixture.runtime.initialization_view_identity)
        outer.update(candidate=c.CANDIDATE,case_id=c.CASE,run_role=c.CASE)
        write(attempt/'preflight.json',frozen)
        # Owned closeout facts are explicit synthetic scaffolding, independent
        # of the actual new numerical runtime/adapter executed above.
        (attempt/'process_roles.jsonl').write_bytes((s.attempt_path(1)/'process_roles.jsonl').read_bytes())
        self.a.save(attempt,entry,outer,fixture.rows)
        return frozen,entry,outer,fixture

    def test_real_mounted_runtime_original_guards_and_raw_packets(self):
        for migration in (False,True):
            with self.subTest(migration=migration):
                frozen,entry,outer,fixture=self.records(migration)
                self.assertIsNone(entry['runtime']['first_failure'])
                with patch.object(h,'read_minimal_reference',return_value={'CPU_ONLY_REFERENCE_PORT':True}):
                    checked=s.completion_checks(entry,outer,s.attempt_path(2))
                self.assertTrue(checked['protocol_records']['complete'],checked['protocol_records'])
                self.assertTrue(all(checked['checks'].values()),checked['checks'])
                self.assertTrue(checked['role_aware_closeout']['advance_allowed'],checked['role_aware_closeout'])
                self.assertFalse(s.sequential_record_checks(entry,s.attempt_path(2))['complete'])
                outcome=h.outcome(entry,dict(outer,advance_allowed=True))
                self.assertEqual(outcome['strong_propagation'],'NOT_ESTABLISHED');self.assertTrue(outcome['milestone_stop_required'])
                self.assertFalse(outcome['mechanism_qualification']);self.assertFalse(outcome['minimal_carrier_qualification'])

    def test_missing_owner_target_hold_contact_parameter_and_native_projection_fail(self):
        _,entry,outer,fixture=self.records()
        for problem in ('owner','target','hold','contact','force','parameter','projection','speed','geometry','q_ref','phase','cleanup','summary'):
            with self.subTest(problem=problem):
                rows=copy.deepcopy(fixture.rows);bad=copy.deepcopy(entry)
                def one(event):return next(r for r in rows if r.get('event')==event)
                if problem=='owner':rows.remove(one('sequential_legacy_exit'))
                elif problem=='target':one('target_before')['submitted_input']['target'][0][0]+=.0001
                elif problem=='hold':rows.remove(one('mounted_hold'))
                elif problem=='contact':rows.remove(one('mounted_contact_sample'))
                elif problem=='force':one('mounted_contact_sample')['evidence']['force_matrix'][0][0][0]=.2
                elif problem=='parameter':one('mounted_parameter_admission')['evidence']['bodies']['agv']['mass']+=1
                elif problem=='projection':one('mounted_native_sample')['sample']['q'][0]+=.01
                elif problem=='speed':one('mounted_original_guards')['evidence']['record']['base_linear_acceleration_mps2']=0.
                elif problem=='geometry':one('mounted_geometry')['evidence']['status']='BAD'
                elif problem=='q_ref':one('mounted_q_ref_frozen')['evidence']['actual_q'][0]=.3
                elif problem=='phase':one('actual_read')['actual']['clock']['phase']='BETWEEN_PRE_AND_POST'
                elif problem=='cleanup':one('source_STOPPED_cleanup')['cleanup_context_retained']=False
                else:bad['runtime']['last_accepted']['pose_xyzw'][0]=99.
                self.a.save(s.attempt_path(2),bad,outer,rows)
                self.assertFalse(h.raw_checks(bad,s.attempt_path(2),shared=s)['complete'])

    def test_conditional_prepare_gate_and_same_ledger_budget_no_app(self):
        frozen=self.frozen()
        with patch.object(h,'read_minimal_reference',return_value={}):h.validate_frozen(frozen,index=2)
        for key,value in (('case_id','MINIMAL_RIGID'),('limits',dict(c.limits(),apps=5)),('motion_contract',{}),
            ('diagnostic_environment',{'CUDA_LOG_FILE':'bad'}),('capture_plan',{}),('asset_sha256',{})):
            with self.subTest(key=key),self.assertRaises((ValueError,KeyError)):
                bad=copy.deepcopy(frozen);bad[key]=value
                with patch.object(h,'read_minimal_reference',return_value={}):h.validate_frozen(bad,index=2)
        command=s.build_command(s.attempt_path(2),frozen)
        self.assertIn(h.ENTRY,command);self.assertEqual(s.app_limit(),4);self.assertEqual(s.cumulative_tree_limit(),3600)
        env,_,_=s.build_child_environment(frozen,{'CUDA_LOG_FILE':'x','CUDA_LAUNCH_BLOCKING':'1'})
        self.assertNotIn('CUDA_LOG_FILE',env);self.assertNotIn('CUDA_LAUNCH_BLOCKING',env);self.assertFalse(s.capture_supported())
        self.assertEqual(s.LEDGER_SCHEMA,'cr12_carrier_transfer_four_app_ledger_v1')

    def test_real_A_reference_uses_immutable_snapshot_not_changed_current_entry(self):
        path=ROOT/'logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_01'
        frozen=dict(attempt_index=2,minimal_carrier_reference=dict(attempt_index=1,
            **{key:s.owned.sha(path/name) for key,name in h.REFERENCE_FILES.items()}))
        with patch.object(h,'ROOT',ROOT):value=h.read_minimal_reference(frozen)
        self.assertTrue(value['supervisor_result']['minimal_carrier_qualification'])
        bad=copy.deepcopy(frozen);bad['minimal_carrier_reference']['result_sha256']='0'*64
        with self.assertRaises(ValueError):h.read_minimal_reference(bad)

    def test_5um_feasible_only_limited_claim_no_threshold_change(self):
        motion=c.motion_contract();self.assertLess(motion['target_plus_1um_and_initial_speed_bound_acceleration_mps2'],.1012)
        self.assertGreater(motion['suggested_100um_exact_velocity_acceleration_mps2'],.1012)
        self.assertLess(c.TARGET_DELTA_X_M,motion['original_two_endpoint_pose_allowance_m'])
        self.assertEqual(c.native_thresholds(),ports.rt.CarrierMotionWriter.__init__.__globals__['THRESHOLDS'])
        for field in ('mechanism_qualification','parking_qualification','full_transport_qualification'):
            with self.subTest(field=field):self.assertFalse(motion[field])

    def test_unknown_observation_and_native_guard_stop_without_auto_retry(self):
        closed=dict(advance_allowed=False,all_owned_processes_exited=True)
        for category in ('MOUNTED_BACKEND_NOT_ESTABLISHED','MOUNTED_GEOMETRY_FAILURE',
                'MOBILE_NATIVE','OBSERVATION_CONTRACT_NOT_ESTABLISHED'):
            with self.subTest(category=category):
                value=h.outcome(dict(runtime=dict(first_failure=dict(category=category,type='ReferenceFailure'))),closed)
                self.assertTrue(value['milestone_stop_required']);self.assertFalse(value['mounted_short_pose_observed'])
        value=h.outcome(dict(runtime=dict(first_failure=dict(category='OBSERVATION_CONTRACT_NOT_ESTABLISHED',type='KeyError'))),closed)
        self.assertFalse(value['milestone_stop_required'])
        self.assertEqual(value['milestone_reason'],'reviewed_mounted_engineering_repair_only')


if __name__=='__main__':unittest.main()

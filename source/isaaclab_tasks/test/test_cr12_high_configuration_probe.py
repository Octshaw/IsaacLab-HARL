"""N28 synthetic CPU boundaries; no Native response claims."""
from pathlib import Path
import sys,copy,json,tempfile,math,unittest
from unittest.mock import patch
import numpy as np
R=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(R/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_high_configuration_probe as c
import test_cr12_mounted_transfer_runtime as reused
from test_cr12_mounted_drive_capture import source_fixture
from _cr12_asset_math import APPROVED_BODIES
from _cr12_mobile_base import se2_pose
from _cr12_mobile_native import interval_twist

class Fixture(reused.Fixture):
    def __init__(self,diagnostic=None):
        self.scenario=c.current_contract(c.SELECTION).scenario
        def make(**kwargs):
            kwargs.update(execution_case=c.CASE,run_role=c.CASE)
            return c.HighConfigurationRuntime(**kwargs,scenario=self.scenario,diagnostic_path=diagnostic,
                prediction_check=lambda s,q:dict(status='PASS',scope='SYNTHETIC_GEOMETRY_ONLY'))
        with patch.object(reused.rt,'MountedTransferRuntime',side_effect=make):super().__init__()
        p=self.ports;p.art.shared_metatype.dof_types=[0]*6
        p.fx.root=se2_pose(*self.scenario.initial_station(1));p.fx.carrier_pose=p.fx.root.copy()
        p.fx.q=np.zeros(6);p.fx.dq=np.zeros(6);p.fx.state(p.fx.root,np.zeros(6))
        p.art.values.update(get_dof_position_targets=np.zeros((1,6),np.float32),get_dof_velocity_targets=np.zeros((1,6),np.float32))
        self.last=None
    def sink(self,row):
        # Only selected evidence in memory; the runtime still exercises writes.
        self.sequence_count=getattr(self,'sequence_count',0)+1
        row=dict(copy.deepcopy(row),journal_sequence=self.sequence_count)
        if row['event'] not in ['n28_source','n28_boundary','n28_acceleration'] and not row['event'].startswith(('arm_positioning_','mounted_')):self.rows.append(row)
        if row['event']=='n28_boundary':self.last_boundary=row
        # Disk-free unit fixture retains DurableJournal.write's public int return.
        # Real writer integration is covered in test_cr12_high_configuration_journal.
        return self.sequence_count
    def backend(self,runtime):
        p=self.ports;snapshot=source_fixture()
        for item in snapshot['joints']:
            for prop in item['properties'].values():prop['value']=0.
        def setter(target,ids):
            runtime.target_attempts+=1
            value=p.carrier.set_kinematic_targets(target,ids);runtime.target_returns+=1;return value
        return c.make_probe_adapter(runtime,p.sim,p.carrier,info=p.fx.info,model=p.fx.model,
            expected_bodies=APPROVED_BODIES,usd_bodies=p.usd_bodies,configuration=p.configuration,
            selected_pd=reused.PD,ground_path='/World/Ground',clock=runtime.native_clock,guard=runtime._guard,
            record=runtime.emit,carrier_path=c.BODY_PATH,profile=self.scenario.profile,execution_scenario=self.scenario,
            robot_id=1,source_snapshot=snapshot,capture_context=runtime.capture_context,setter_hook=setter)
    def step(self,**kwargs):
        p=self.ports;r=self.runtime
        old=p.fx.state
        def state(*args):
            targets={k:p.art.values[k].copy() for k in ('get_dof_position_targets','get_dof_velocity_targets')}
            q=p.fx.q.copy();p.fx.q=targets['get_dof_position_targets'][0].astype(float)
            p.fx.dq=(p.fx.q-q)/c.H
            p.carrier.velocity=args[1].copy()
            old(*args);p.art.values.update(targets)
        p.fx.state=state
        try:super().step(**kwargs)
        finally:p.fx.state=old
    def run_until(self,count):
        for _ in range(count):
            self.step()
            if self.runtime.first_failure:raise AssertionError(self.runtime.first_failure)

class HighConfigurationTests(unittest.TestCase):
    def test_deceleration_independent_scalar_math_and_continuity(self):
        q=np.array([.001,.22,.436,-.02,-.68,-.18],np.float32);v=np.array([.0001,.021,.0417,-.002,-.065,-.017],np.float32)
        seq=c.Deceleration(q,v);prev=q;total=0.
        for k in range(1,361):
            if k<=120:total+=.5*(1+math.cos(math.pi*k/120))
            wanted=(q.astype(float)+v.astype(float)*(total/120)).astype(np.float32)
            velocity=((wanted.astype(float)-prev.astype(float))*120).astype(np.float32)
            actual,dq=seq.target(k);np.testing.assert_array_equal(actual,wanted);np.testing.assert_array_equal(dq,velocity)
            self.assertLessEqual(np.max(abs(dq)),.15);self.assertLessEqual(np.max(abs(actual-prev)),.00125);prev=actual
        np.testing.assert_array_equal(seq.target(120)[1],np.zeros(6));np.testing.assert_array_equal(seq.target(121)[0],seq.target(120)[0])
    def test_single_source_route_bootstrap(self):
        f=Fixture();f.run_until(4);r=f.runtime
        self.assertEqual(r.route_start,2);self.assertEqual(r.plan['metrics']['submissions'],903)
        self.assertEqual(r.plan['metrics']['no_submission'],120);self.assertEqual(r.expected_physics,4311)
        self.assertEqual(f.ports.sim.sync_calls,4);self.assertFalse(r.backend.peer_body_paths)
        self.assertEqual(r.backend.identity['articulation']['count'],1)
    def test_real_route_prefix_switch_and_full_experiment_cpu(self):
        f=Fixture();f.run_until(4310);r=f.runtime
        self.assertEqual(r.summary()['status'],c.PASS);self.assertEqual(r.session.c0,1025)
        self.assertEqual(r.session.switch_record['clock'][0],3950)
        self.assertEqual(r.session.switch_record['local_feedback'],2925)
        self.assertEqual((r.prefix_feedback,r.decel_feedback,r.hold_feedback),(2925,120,240))
        self.assertEqual(r.session.commits,3285);self.assertEqual(r.session.controller.generation,3285)
        self.assertEqual(f.ports.sim.sync_calls,4310);self.assertEqual(f.ports.fx.robot.writes,0)
        self.assertEqual(r.route_submitted,903);self.assertTrue(r.route_complete)
        self.assertEqual(r.session.segment.record()['kind'],'actual_start_ff_previous_reference_dls_v1')
        self.assertEqual(r.session.monitor._last_step if hasattr(r.session.monitor,'_last_step') else 2925,2925)
        f.step();self.assertEqual(f.ports.sim.sync_calls,4310)
    def test_optional_diagnostic_keeps_commands(self):
        with tempfile.TemporaryDirectory() as d:
            fs=[Fixture(),Fixture(Path(d)/'diagnostic.jsonl')]
            try:
                for f in fs:f.run_until(4)
                np.testing.assert_array_equal(fs[0].ports.carrier.command,fs[1].ports.carrier.command)
                self.assertEqual(fs[0].runtime.target_returns,fs[1].runtime.target_returns)
            finally:fs[1].runtime.diagnostic.close(fs[1].runtime)
            self.assertTrue(fs[1].runtime.diagnostic.summary()['closed'])
    def test_source_and_owner_failures_propagate(self):
        f=Fixture();f.run_until(2)
        with self.assertRaises(Exception):f.runtime.backend.provider.read()
        f=Fixture();f.run_until(2);f.ports.fail_getter='get_dof_positions';f.step()
        self.assertIsNotNone(f.runtime.first_failure);self.assertEqual(f.runtime.prefix_feedback,0)
    def test_original_guard_and_supervisor_compatibility(self):
        controller=c.pc.CommandIntegrator(np.zeros(6),profile=c.pc.select_motion_profile(c.pc.DEMO_NO_ANCHOR))
        with self.assertRaises(c.pc.PoseCheckError):controller._proposal_limits(np.array([.036,0,0,0,0,0]),np.zeros(6))
        import _cr12_high_configuration_supervision as supervision
        outcome=supervision.outcome({},dict(advance_allowed=True))
        self.assertIs(outcome['init_qualification'],False);self.assertIs(outcome['target_pose_protocol_qualification'],False)
        self.assertEqual(c.LIMITS['total_physics'],5000);self.assertEqual(c.LIMITS['owned_tree_s'],1800)

if __name__=='__main__':unittest.main(verbosity=2)

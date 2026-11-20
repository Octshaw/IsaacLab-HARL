"""Bounded CPU checks on real serial-owner/provider/target transaction boundaries."""
from pathlib import Path
import copy
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
R=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(R/'scripts/environments'),str(Path(__file__).parent)]
import _cr12_isolated_drive_probe as c
import test_cr12_mounted_transfer_runtime as reused
from _cr12_asset_math import APPROVED_BODIES

# The source vector is supplied to the fixture by the preparation runner; no
# reusable test or production module depends on a dated local evidence path.
VREF=np.array([0.,0.02,0.04175305366516113,0.,-0.06,-0.02])
class Fixture(reused.Fixture):
    def __init__(self,diagnostic=None):
        def make(**kwargs):
            kwargs.update(execution_case=c.CASE,run_role=c.CASE)
            return c.ProbeRuntime(**kwargs,vref=VREF,diagnostic_path=diagnostic,
                prediction_check=lambda s,q:dict(status='PASS',scope='CPU_GEOMETRY_FIXTURE_ONLY'))
        with patch.object(reused.rt,'MountedTransferRuntime',side_effect=make):super().__init__()
        p=self.ports
        p.art.values.update(get_dof_position_targets=np.zeros((1,6),np.float32),get_dof_velocity_targets=np.zeros((1,6),np.float32))
        original_state=p.fx.state
        def preserve_targets(*args):
            targets={k:p.art.values[k].copy() for k in ('get_dof_position_targets','get_dof_velocity_targets')}
            original_state(*args);p.art.values.update(targets)
        p.fx.state=preserve_targets
    def backend(self,runtime):
        p=self.ports
        return c.ProbeAdapter(p.sim,p.carrier,info=p.fx.info,model=p.fx.model,
            expected_bodies=APPROVED_BODIES,usd_bodies=p.usd_bodies,configuration=p.configuration,
            selected_pd=reused.PD,ground_path='/World/Ground',clock=runtime.native_clock,
            guard=runtime._guard,record=runtime.emit,carrier_path=c.BODY_PATH)
    def step(self,**kwargs):
        # Analytical response fixture only, explicitly not Native validation.
        p=self.ports
        if 'get_dof_position_targets' in p.art.values:
            p.fx.q=np.asarray(p.art.values['get_dof_position_targets'])[0].copy()
            p.fx.dq=np.asarray(p.art.values['get_dof_velocity_targets'])[0].copy()
        super().step(**kwargs)

class ProbeTests(unittest.TestCase):
    def test_supervisor_outcome_satisfies_existing_completion_fields(self):
        import _cr12_isolated_drive_supervision as supervision
        for passed in (False,True):
            result=supervision.outcome({},dict(advance_allowed=passed))
            self.assertIs(result['init_qualification'],False)
            self.assertIs(result['target_pose_protocol_qualification'],False)
            self.assertTrue(result['milestone_stop_required'])
            self.assertEqual(result['milestone_state'],'MILESTONE_STOP')
    def test_sequence_quantization_phases_and_original_limits(self):
        q0=np.zeros(6,np.float32);s=c.Sequence(q0,q0,VREF);previous=q0
        self.assertAlmostEqual(float(c.weights().sum()),360.,places=12)
        counts=dict(A=0,B=0,C=0)
        guard=c.pc.CommandIntegrator(q0,profile=c.pc.select_motion_profile(c.pc.DEMO_NO_ANCHOR))
        for k in range(1,721):
            phase,q,v=s.target(k);counts[phase]+=1
            self.assertEqual(q.dtype,np.float32);self.assertEqual(v.dtype,np.float32)
            self.assertTrue(np.array_equal(v,((q.astype(float)-previous.astype(float))/c.pc.DT).astype(np.float32)))
            guard._command_limits(q,'CPU target');self.assertLessEqual(np.max(np.abs(q-previous)),.00125)
            self.assertLessEqual(np.max(np.abs(v)),.15);previous=q
        self.assertEqual(counts,dict(A=120,B=480,C=120))
        np.testing.assert_array_equal(previous,(3*VREF).astype(np.float32))
    def test_real_owner_adapter_sequence_without_extra_sync(self):
        f=Fixture()
        for _ in range(721):
            f.step()
            if f.runtime.first_failure:break
        self.assertIsNone(f.runtime.first_failure,f.runtime.first_failure)
        self.assertEqual(f.runtime.completed,720)
        self.assertEqual(f.runtime.phase_counts,dict(A=120,B=480,C=120))
        self.assertEqual(f.ports.sim.sync_calls,721)
        self.assertEqual(f.runtime.physics_counts()['completed'],721)
        self.assertEqual(f.runtime.controller.generation,720)
        self.assertEqual(f.ports.fx.robot.writes,0)
        boundaries=[r for r in f.rows if r['event']=='isolated_boundary']
        for prior,row in zip(boundaries,boundaries[1:]):self.assertEqual(row['active']['commit_clock'],list(prior['clock']))
    def test_diagnostic_does_not_change_targets_or_commit_order_and_closes(self):
        with tempfile.TemporaryDirectory() as d:
            fs=[Fixture(),Fixture(Path(d)/'diag.jsonl')]
            try:
                for f in fs:
                    for _ in range(4):f.step()
                    self.assertIsNone(f.runtime.first_failure)
            finally:fs[1].runtime.diagnostic.close(fs[1].runtime)
            def key(f):
                # Allocation addresses differ; compare actual command semantics.
                result=[]
                for r in f.rows:
                    if not r['event'].startswith('isolated_target_'):continue
                    tx=copy.deepcopy(r['transaction'])
                    for packet in tx.get('readbacks',{}).values():packet['descriptor'].pop('data_address',None)
                    result.append((r['event'],tx))
                return result
            self.assertEqual(key(fs[0]),key(fs[1]))
            diag=fs[1].runtime.diagnostic;diag.close(fs[1].runtime)
            self.assertTrue(diag.summary()['closed']);self.assertTrue(diag.close_state['flush_returned'])
            data=[json.loads(x) for x in (Path(d)/'diag.jsonl').read_text().splitlines()]
            self.assertEqual(data[-1]['phase'],'CLOSE');self.assertEqual(data[1]['owner_scope']['kind'],'CALLBACK_OWNER')
    def test_readback_failure_never_commits_and_preserves_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            f=Fixture(Path(d)/'failed.jsonl');f.ports.target_mismatch=True;f.step()
            self.assertIsNotNone(f.runtime.first_failure)
            self.assertEqual(f.runtime.controller.generation,0)
            self.assertFalse(any(r['event']=='isolated_target_commit' for r in f.rows))
            f.runtime.diagnostic.close(f.runtime);self.assertTrue(f.runtime.diagnostic.closed)
    def test_original_command_actual_rejection_and_no_mrta(self):
        f=Fixture();f.step()
        with self.assertRaises(c.pc.PoseCheckError):f.runtime.controller._proposal_limits(np.ones(6)*.04,np.zeros(6))
        self.assertFalse(f.runtime.summary()['MRTA'])
        self.assertEqual(f.runtime.summary()['Camera'],'NOT_APPLICABLE')
        self.assertEqual(c.LIMITS['total_physics'],722);self.assertEqual(c.LIMITS['apps'],1)

if __name__=='__main__':unittest.main()

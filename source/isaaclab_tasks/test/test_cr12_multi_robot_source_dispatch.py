"""Actual owner/source/bridge/dispatch with explicitly synthetic NumPy plant."""
from __future__ import annotations
import copy
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
import numpy as np
from test_cr12_multi_robot_native import TeamFixture,namespaced
from test_cr12_mounted_drive_capture import source_fixture
import test_cr12_multi_robot_bridge as business
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_carrier_reference_runtime import build_reference_demo
from _cr12_compact_evidence import TrackedDurableJournal
from _cr12_multi_robot_profile import CASE,H
from _cr12_multi_robot_fixture import paths


class RuntimeFixture:
    """The runtime owns real serial scopes; only simulator/image IO are doubles."""
    def __init__(self, *, runtime_class=MultiRobotRuntime, candidate_contract=None):
        scenario=None if candidate_contract is None else candidate_contract.load_scenario()
        robots=range(2 if scenario is None else scenario.robot_count)
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.native=TeamFixture(scenario=scenario);self.context=self.native.context
        self.context['topology']={'evidence':'SYNTHETIC_CPU_NOT_STAGE'}
        for c in self.context['robots']:c['frames']={}
        self.journal=TrackedDurableJournal(self.root/'probe_trace.jsonl',identity={'test':'M2_SYNTHETIC_RUNTIME'})
        self.rows=[];self.stops=[]
        def write(row):
            self.rows.append(copy.deepcopy(row))
            return self.journal.write(row,return_prefix=True)
        identity=dict(stage='SYNTHETIC_CPU_STAGE',stage_id=1,scene='/World/physicsScene',generation=1)
        self.runtime=runtime_class(execution_case=CASE,run_role=CASE,output_dir=self.root,
            evidence_prefix=self.journal.snapshot_prefix,stop_intent=lambda *a,**k:None,lifecycle_mark=lambda *a,**k:None,
            journal=write,request_stop=self.stops.append,identity=identity,native_error_check=lambda:None,
            **({} if candidate_contract is None else dict(candidate_contract=candidate_contract)),
            view_ready=lambda native,sim:{'evidence':'SYNTHETIC_VIEW'},identity_check=lambda:dict(identity,playing=True),
            endpoint_state_check=lambda **kw:{'evidence':'SYNTHETIC_ENDPOINT'},expected_phase='OUTSIDE_STEP')
        runtime=self.runtime;sim=self.native.sim
        sim.create_rigid_body_view=lambda path:self.native.fixtures[[paths(r,scenario=scenario)['carrier'] for r in robots].index(path)].carrier
        snapshots=[]
        for r,f in enumerate(self.native.fixtures):
            snapshot=namespaced(source_fixture(),r,scenario)
            for joint in snapshot['joints']:
                for prop in joint['properties'].values():prop['value']=0.
            snapshots.append(snapshot);f.art.shared_metatype.dof_types=[0]*6
            f.art.values['get_dof_position_targets']=np.zeros((1,6),np.float32)
            f.art.values['get_dof_velocity_targets']=np.zeros((1,6),np.float32)
        runtime.set_preplay_evidence(self.context,snapshots)
        fixture=self
        class Source:
            def __init__(self):self.sim=None;self.context=fixture.context
            def create(self,stage):return None
            def on_tensor_start(self,tensors):
                self.sim=tensors.create_simulation_view('numpy')
                self._carriers=tuple(self.sim.create_rigid_body_view(paths(r,scenario=scenario)['carrier']) for r in robots)
                self._movingRB=self._carriers[0]
            def _on_physics_step(self,dt):
                if self.sim is None:self.on_tensor_start(SimpleNamespace(create_simulation_view=lambda frontend:sim))
                self.on_physics_step(dt)
            def on_physics_step(self,dt):raise AssertionError('Old target source must not run')
            def on_simulation_event(self,event):return None
        self.demo=build_reference_demo(Source,runtime,is_stopped_event=lambda event:event=='STOPPED')()
        self.demo.create(None);runtime.arm_play(scene_identity=identity['scene'])
        self.business=None

    def step(self):
        self.native.tick=self.runtime._post+1
        self.runtime.on_pre(H);self.runtime.on_post(H);self.demo._on_physics_step(H)
        return self.runtime.first_failure

    def bind(self):
        self.business=business.TeamFixture(on_binding=self.runtime._new_binding)
        self.runtime.camera_team=self.business.team;self.runtime.camera_initialized=True
        self.runtime.bridge=self.business.bridge
        self.runtime.bridge.preclaim_validator=self.runtime._preclaim_validate
        self.runtime.bridge.emit=self.runtime.event;self.business.team.emit=self.runtime.event
        return self.runtime._begin_block()

    def close(self):
        if self.business:self.business.close()
        self.journal.close();self.temp.cleanup()


class MultiRobotSourceDispatchTests(unittest.TestCase):
    def test_real_owner_two_source_copies_and_claim_before_first_targets(self):
        from test_cr12_multi_robot_handoff import HandoffFixture
        f=HandoffFixture()
        try:
            self.assertTrue(f.advance(),f.runtime.first_failure)
            self.assertEqual([s.carrier_returns for s in f.runtime.slots],[0,0])
            decision=f.runtime.bridge.decisions[-1]
            self.assertEqual(sum(x is not None for x in decision['bindings']),2)
            self.assertTrue(f.advance(),f.runtime.first_failure)
            self.assertEqual(f.runtime.simulation_view_creations,1)
            self.assertEqual(f.native.sim.sync_calls,2)
            self.assertEqual([s.carrier_returns for s in f.runtime.slots],[1,1])
            self.assertEqual([s.session for s in f.runtime.slots],[None,None])
            self.assertEqual(f.runtime.bridge._origin[0],2)
            names=[r['event'] for r in f.rows]
            self.assertLess(names.index('m2_binding'),names.index('m2_carrier_target_before'))
            self.assertEqual(f.runtime._seq_entries,f.runtime._seq_exits)
            self.evidence={'scope':'ACTUAL_RUNTIME_OWNER_SOURCE_AND_FIRST_DISPATCH_SYNTHETIC_PLANT',
                'common_source_boundaries':2,'carrier_returns':[s.carrier_returns for s in f.runtime.slots],
                'bindings':decision['bindings'],'scene_updates':f.native.sim.sync_calls}
        finally:f.close()

    def test_peer_setter_failure_preserves_prior_actual_submission_and_seals(self):
        from test_cr12_multi_robot_handoff import HandoffFixture
        f=HandoffFixture()
        try:
            self.assertTrue(f.advance(),f.runtime.first_failure)
            def fail(*a):raise OSError('SYNTHETIC second robot target IO failure')
            f.native.fixtures[1].carrier.set_kinematic_targets=fail
            self.assertFalse(f.advance());self.assertIsNotNone(f.runtime.first_failure)
            self.assertEqual([s.carrier_returns for s in f.runtime.slots],[1,0])
            self.assertEqual([s.carrier_attempts for s in f.runtime.slots],[1,1])
            self.assertTrue(f.runtime._target_closed);self.assertIsNotNone(f.runtime.sealed_probe)
            self.assertEqual(len(f.runtime.bridge.births),2)
            self.assertEqual(f.runtime.bridge.counts['completion_count'],0)
        finally:f.close()

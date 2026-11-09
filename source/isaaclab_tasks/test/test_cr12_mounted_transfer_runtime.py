"""Actual mounted adapter/writer/serial runtime with synthetic analytical physics."""
from __future__ import annotations
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/environments'))
sys.path.insert(0,str(Path(__file__).parent))
import _cr12_mounted_transfer_contract as c
import _cr12_mounted_transfer_runtime as rt
from _cr12_carrier_transfer_runtime import build_carrier_demo
from _cr12_mounted_numpy_adapter import MountedNumpyAdapter
from _cr12_mobile_native import interval_twist
from test_cr12_carrier_transfer_runtime import dispatch_method,Worker
from test_cr12_mounted_numpy_adapter import Fixture as AdapterFixture,PD
from _cr12_asset_math import APPROVED_BODIES


class Fixture:
    def __init__(self):
        self.ports=AdapterFixture();p=self.ports
        p.fx.tick,p.fx.time=0,0.
        p.sim._backend=SimpleNamespace(kind='SYNTHETIC_SIM')
        p.carrier._backend=SimpleNamespace(kind='SYNTHETIC_RIGID')
        p.sim.create_rigid_body_view=lambda path:p.carrier
        self.rows,self.stops,self.frontends=[],[],[]
        self.no_response=self.no_agv=self.bad_velocity=self.bad_geometry=False
        self.playing=True
        self.identity=dict(stage='SYNTHETIC_MOUNTED_STAGE',stage_id=37,scene=c.SCENE_PATH,generation=1)
        self.runtime=rt.MountedTransferRuntime(execution_case=c.CASE,run_role=c.CASE,journal=self.sink,
            request_stop=self.stops.append,identity=self.identity,native_error_check=lambda:None,
            view_ready=lambda native,sim:dict(evidence_kind='CPU_FAKE_CARRIER_VIEW'),
            identity_check=lambda:dict(self.identity,playing=self.playing),
            endpoint_state_check=lambda phase:dict(phase=phase,source='CPU_FAKE_ENDPOINT'),
            expected_phase='OUTSIDE_STEP',backend_factory=self.backend,
            geometry_check=lambda sample:dict(status='NOT_ESTABLISHED' if self.bad_geometry else 'PASS',
                source='CPU_FAKE_GEOMETRY_NOT_REAL_SCENE',clock=list(sample['clock'])))
        runtime=self.runtime
        class Source:
            _can_callback_physics_step=dispatch_method('_can_callback_physics_step')
            _on_physics_step=dispatch_method('_on_physics_step')
            def __init__(self):self._is_stopped=self._tensor_started=False
            def create(self,stage):pass
            def on_tensor_start(self,api):
                self.sim=api.create_simulation_view('numpy');self._movingRB=self.sim.create_rigid_body_view(c.BODY_PATH)
            def on_physics_step(self,dt):runtime.perform_target()
            def on_simulation_event(self,event):pass
        self.demo=build_carrier_demo(Source,runtime,is_stopped_event=lambda e:e=='STOPPED')()
        def create(frontend):self.frontends.append(frontend);return p.sim
        self.demo._tensor_api=SimpleNamespace(create_simulation_view=create)
        self.demo.create('CPU_FAKE_STAGE');runtime.arm_play(scene_identity=c.SCENE_PATH)

    def sink(self,row):self.rows.append(dict(copy.deepcopy(row),journal_sequence=len(self.rows)+1))

    def backend(self,runtime):
        p=self.ports
        return MountedNumpyAdapter(p.sim,p.carrier,info=p.fx.info,model=p.fx.model,
            expected_bodies=APPROVED_BODIES,usd_bodies=p.usd_bodies,configuration=p.configuration,
            selected_pd=PD,ground_path='/World/Ground',clock=runtime.native_clock,
            guard=runtime._guard,record=runtime.emit,carrier_path=c.BODY_PATH,setter_hook=runtime.submit)

    def step(self,*,inside=False):
        runtime,p=self.runtime,self.ports
        runtime.on_pre(c.H)
        if inside:self.demo._on_physics_step(c.H)
        previous=p.fx.root.copy()
        if p.carrier.command is not None and not self.no_response:p.fx.carrier_pose=p.carrier.command.copy()
        actual=previous if self.no_agv else p.fx.carrier_pose.copy()
        twist=interval_twist(previous,actual,c.H)
        if self.bad_velocity:twist[0]=.02
        p.fx.tick+=1;p.fx.time+=c.H
        p.fx.state(actual,twist);p.refresh_parameters()
        runtime.on_post(c.H)
        if not inside:self.demo._on_physics_step(c.H)


def complete_fixture(*,migrate=False,drain=True,stopped=True):
    f=Fixture()
    if migrate:
        workers=[Worker(),Worker()]
        try:
            for i in range(4):workers[i%2].call(f.step)
        finally:
            for worker in workers:worker.close()
    else:
        for _ in range(4):f.step()
    if drain:f.step()
    if stopped:f.demo.on_simulation_event('STOPPED')
    return f


class MountedTransferRuntimeTests(unittest.TestCase):
    def test_actual_adapter_original_writer_four_callbacks_and_three_holds_commands(self):
        for migration in (False,True):
            with self.subTest(migration=migration):
                f=complete_fixture(migrate=migration);s=f.runtime.summary()
                self.assertEqual(s['first_failure'],None)
                self.assertEqual(s['status'],c.PASS)
                self.assertEqual((s['protocol_callbacks'],s['responses'],s['holds'],s['target_returns']),(4,1,2,1))
                self.assertTrue(s['sequential_guard']['complete'])
                self.assertEqual(s['physics'],dict(started=5,completed=5,pending=0,initialization_completed=1,
                    measurement_completed=3,drain_completed=1,total_completed=5))
                self.assertEqual(f.runtime.backend.hold_submissions,3)
                self.assertEqual(f.frontends,['numpy']);self.assertEqual(f.ports.fx.robot.writes,0)
                self.assertEqual(s['mounted_writer']['root_write_calls'],0)
                self.assertEqual(s['mounted_writer']['observations'],3)
                self.assertFalse(s['mechanism_qualification'])
                self.assertGreater(s['mounted_raw_propagation']['agv_delta_world_m'][0],1e-6)
                self.assertLess(s['mounted_writer']['maxima']['base_linear_acceleration_mps2'],.1012)

    def test_actual_first_origin_is_preserved_without_warm2_or_extra_steps(self):
        f=Fixture();f.step()
        self.assertEqual(f.runtime.writer.clock_contract.initial_clock,(1,c.H))
        for origin in ((2,2*c.H),(4,4*c.H),(0,0.)):
            with self.subTest(origin=origin):self.assertEqual(rt.FreshMountedClock(origin).initial_clock,origin)
        for origin in ((5,5*c.H),(1,2*c.H),(1,float('nan'))):
            with self.subTest(origin=origin),self.assertRaises(ValueError):rt.FreshMountedClock(origin)
        for tick,clock in ((4,(5,5*c.H)),(1,(3,3*c.H)),(1,(2,2*c.H+1e-9))):
            with self.subTest(tick=tick,clock=clock),self.assertRaises(ValueError):rt.FreshMountedClock((1,c.H)).evidence(clock,tick)

    def test_inside_phase_is_rejected_before_native_initialization(self):
        f=Fixture();f.step(inside=True)
        self.assertIsNotNone(f.runtime.first_failure)
        self.assertEqual(f.runtime.simulation_view_creations,0)
        self.assertEqual(f.ports.carrier.calls,0)

    def test_nonresponse_and_absent_mount_propagation_never_qualify_holds(self):
        for flag in ('no_response','no_agv'):
            with self.subTest(flag=flag):
                f=Fixture();f.step();setattr(f,flag,True);f.step()
                s=f.runtime.summary();self.assertIsNotNone(s['first_failure'])
                self.assertEqual(s['target_returns'],1);self.assertEqual(s['holds'],0)
                self.assertFalse(s['probe_evidence_complete'])
                self.assertTrue(any(r['event']=='mounted_native_sample' and r['callback']==2 for r in f.rows))
                old=f.ports.carrier.calls;f.step();self.assertEqual(f.ports.carrier.calls,old)

    def test_original_native_acceleration_guard_keeps_raw_and_details(self):
        f=Fixture();f.step();f.bad_velocity=True;f.step()
        self.assertIsNotNone(f.runtime.first_failure)
        failures=[r for r in f.rows if r['event']=='mounted_guard_failure']
        self.assertTrue(failures)
        self.assertEqual(failures[-1]['details']['metric'],'base_linear_acceleration_mps2')
        self.assertGreater(failures[-1]['details']['actual'],failures[-1]['details']['threshold'])
        self.assertEqual(f.runtime.target_attempts,1)

    def test_geometry_and_native_contact_reject_before_target(self):
        f=Fixture();f.bad_geometry=True;f.step()
        self.assertIsNotNone(f.runtime.first_failure);self.assertEqual(f.runtime.target_attempts,0)
        f=Fixture()
        original=f.backend
        def with_contact(runtime):
            adapter=original(runtime);initialize=adapter.initialize
            def init():
                value=initialize();f.ports.contact_views[0].forces[:]=1.;return value
            adapter.initialize=init;return adapter
        f.runtime.backend_factory=with_contact;f.step()
        self.assertIsNotNone(f.runtime.first_failure);self.assertEqual(f.runtime.target_attempts,0)

    def test_diagnostic_failure_preserves_primary_guard_and_closes_target_gate(self):
        for broken in ('journal','summary'):
            with self.subTest(broken=broken):
                f=Fixture();f.step();f.bad_velocity=True
                if broken=='journal':
                    original=f.runtime._journal
                    def write(row):
                        if row['event']=='mounted_guard_failure':raise RuntimeError('diagnostic journal failure')
                        original(row)
                    f.runtime._journal=write
                else:
                    original=f.runtime.backend.summary
                    count=[0]
                    def summary():
                        count[0]+=1
                        if count[0]==1:raise RuntimeError('diagnostic summary failure')
                        return original()
                    f.runtime.backend.summary=summary
                f.step()
                self.assertEqual(f.runtime.first_failure['message'],'Native mobile consistency failed')
                self.assertTrue(f.runtime._target_closed)
                self.assertTrue(any(e['where']=='mounted_failure_recording' for e in f.runtime.secondary_errors))
                self.assertEqual(f.runtime.target_attempts,1)
                f.step();self.assertEqual(f.runtime.target_attempts,1)

    def test_duplicate_callback_and_stage_mutation_close_target_gate(self):
        for change in ('duplicate','stage'):
            with self.subTest(change=change):
                f=Fixture();f.step()
                if change=='stage':f.identity['stage_id']+=1
                f.demo._on_physics_step(c.H)
                self.assertIsNotNone(f.runtime.first_failure);self.assertEqual(f.runtime.target_attempts,1)
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])

    def test_submitted_input_actual_and_control_have_independent_copies(self):
        f=Fixture();f.step()
        before=next(row for row in f.rows if row['event']=='target_before')
        self.assertEqual(before['pre_actual']['pose_xyzw'][0],0.)
        self.assertEqual(f.runtime.last_observed['pose_xyzw'][0],0.)
        self.assertGreater(before['submitted_input']['target'][0][0],0.)
        f.ports.carrier.command[0,3]=.25
        self.assertLess(before['submitted_input']['target'][0][0],1e-5)
        self.assertEqual(f.runtime.writer.initial['root_pose'][0,3],0.)


if __name__=='__main__':unittest.main()

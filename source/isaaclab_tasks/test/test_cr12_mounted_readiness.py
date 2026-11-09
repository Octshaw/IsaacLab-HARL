"""Actual readiness ports with analytical CPU doubles; no App or physical claim."""
import copy
import inspect
import unittest
from unittest.mock import patch
import numpy as np
import test_cr12_mounted_transfer_runtime as legacy
import _cr12_mounted_readiness_contract as c
import _cr12_mounted_readiness_runtime as rt
from _cr12_mounted_readiness_adapter import ReadinessNumpyAdapter
import _cr12_mounted_readiness_supervision as supervision
import supervise_cr12_carrier_poisson_reference as shared
import run_cr12_mounted_transfer as old_entry
from _cr12_mobile_native import interval_twist

class Fixture(legacy.Fixture):
    def __init__(self):
        def factory(**kwargs):
            kwargs.update(execution_case=c.CASE,run_role=c.CASE)
            return rt.MountedReadinessRuntime(**kwargs)
        with patch.object(legacy.rt,'MountedTransferRuntime',factory):super().__init__()

    def backend(self,runtime):
        with patch.object(legacy,'MountedNumpyAdapter',ReadinessNumpyAdapter):return super().backend(runtime)

    def step(self,twist=None):
        runtime,p=self.runtime,self.ports
        runtime.on_pre(c.H)
        previous=p.fx.root.copy()
        if p.carrier.command is not None and not self.no_response:p.fx.carrier_pose=p.carrier.command.copy()
        actual=previous if self.no_agv else p.fx.carrier_pose.copy()
        velocity=interval_twist(previous,actual,c.H) if twist is None else np.asarray(twist,dtype=float)
        p.fx.tick+=1;p.fx.time+=c.H
        p.fx.state(actual,velocity);p.refresh_parameters()
        runtime.on_post(c.H);self.demo._on_physics_step(c.H)

def finish(f):
    for _ in range(3):f.step()
    f.step();f.demo.on_simulation_event('STOPPED')
    return f.runtime.summary()

class ReadinessTests(unittest.TestCase):
    def test_first_consecutive_pair_and_fourth_global_cutoff(self):
        for values,wanted in (([1,1],2),([0,1,1],3),([0,0,1,1],4),([1,0,1,1],4),
                ([0,0,0,1],None),([1,0,1,0],None),([0,0,0,0],None)):
            with self.subTest(values=values):
                window=rt.ReadinessWindow()
                for i,v in enumerate(values,1):row=window.add((i,i*c.H),[0 if v else .0002,0,0,0,0,0])
                self.assertEqual(window.ready,wanted is not None)
                self.assertEqual(row['exhausted'],wanted is None)
                if wanted:self.assertEqual(row['clock'][0],wanted)
        window=rt.ReadinessWindow();window.add((3,3*c.H),np.zeros(6))
        self.assertTrue(window.add((4,4*c.H),np.zeros(6))['ready'])

    def test_bad_clock_repeats_skips_nonfinite_and_norm(self):
        for clock in ((0,0.),(5,5*c.H),(1,float('nan')),(1,float('inf')),(1,c.H+1e-8)):
            with self.subTest(clock=clock),self.assertRaises(Exception):rt.ReadinessWindow().add(clock,np.zeros(6))
        for clock in ((1,c.H),(3,3*c.H),(2,2*c.H+1e-8)):
            with self.subTest(clock=clock):
                w=rt.ReadinessWindow();w.add((1,c.H),np.zeros(6))
                with self.assertRaises(Exception):w.add(clock,np.zeros(6))
        for twist in ([.00008,.00008,0,0,0,0],[0,0,0,.00008,.00008,0],[float('nan')]*6):
            with self.subTest(twist=twist):
                if np.isfinite(twist).all():self.assertFalse(rt.ReadinessWindow().add((1,c.H),twist)['complete_pass'])
                else:
                    with self.assertRaises(Exception):rt.ReadinessWindow().add((1,c.H),twist)

    def test_actual_ports_ready2_3_4_and_original_motion(self):
        for n in (2,3,4):
            with self.subTest(n=n):
                f=Fixture()
                for _ in range(n-2):f.step([.0002,0,0,0,0,0])
                f.step();backend=f.runtime.backend;controller=backend.controller;previous=controller.previous.copy()
                self.assertIsNone(backend.q_ref);self.assertEqual(f.runtime.target_attempts,0)
                f.ports.fx.q[:]=.0001;f.step()
                self.assertTrue(f.runtime.readiness.ready);self.assertIs(backend.controller,controller)
                self.assertTrue(np.array_equal(backend.q_ref,f.runtime.initial_agv['q']))
                self.assertTrue(np.array_equal(controller.initial_q,np.zeros(6)))
                self.assertTrue(np.array_equal(controller.previous,previous))
                self.assertFalse(backend.q_ref.flags.writeable)
                s=finish(f)
                self.assertIsNone(s['first_failure']);self.assertEqual(s['status'],c.PASS)
                self.assertEqual(s['sequential_guard']['accepted_entries'],n+3)
                self.assertTrue(s['sequential_guard']['complete'])
                self.assertEqual(s['protocol_callbacks'],4);self.assertEqual(s['target_attempts'],1)
                self.assertEqual((s['responses'],s['holds'],s['measured_intervals']),(1,2,3))
                self.assertEqual(s['physics']['initialization_completed'],n)
                self.assertEqual(s['physics']['measurement_completed'],3)
                self.assertEqual(s['physics']['drain_completed'],1)
                self.assertEqual(s['mounted_backend']['controller_generation'],3)
                self.assertEqual(s['evidence_clocks']['last_accepted_motion_clock']['post_count'],n+3)
                sealed=next(r['probe'] for r in f.rows if r['event']=='probe_sealed')
                self.assertEqual(sealed['evidence_clocks']['last_accepted_motion_clock']['post_count'],n+3)
                self.assertEqual(s['evidence_clocks']['drain_end_clock']['post_count'],n+4)
                self.assertEqual(s['strong_propagation'],'NOT_ESTABLISHED')

    def test_fourth_only_first_pass_stops_without_freeze_or_writes(self):
        f=Fixture()
        for _ in range(3):f.step([.0002,0,0,0,0,0])
        f.step();s=f.runtime.summary()
        self.assertEqual(s['first_failure']['category'],c.NOT_READY)
        self.assertEqual(s['readiness_sample_count'],4);self.assertEqual(s['target_attempts'],0)
        self.assertIsNone(s['mounted_backend']['q_ref']);self.assertEqual(s['mounted_backend']['controller_generation'],0)
        self.assertIsNone(s['evidence_clocks']['q_ref_frozen_clock'])
        self.assertIsNone(s['evidence_clocks']['target_submitted_clock'])
        self.assertIsNone(s['evidence_clocks']['last_accepted_motion_clock'])
        self.assertEqual(s['evidence_clocks']['last_valid_readiness_clock']['post_count'],4)
        self.assertTrue(s['target_gate_closed'])
        f.step();self.assertEqual(f.runtime.summary()['readiness_sample_count'],4)
        self.assertEqual(f.runtime.target_attempts,0)

    def test_hard_geometry_contact_joint_and_native_guard_never_settle(self):
        for kind in ('geometry','joint','contact','jacobian'):
            with self.subTest(kind=kind):
                f=Fixture()
                if kind=='geometry':f.bad_geometry=True
                if kind=='joint':f.ports.fx.dq[:]=.3
                if kind=='contact':
                    original=f.runtime.backend_factory
                    def factory(runtime):
                        backend=original(runtime);initialize=backend.initialize
                        def init():
                            value=initialize();f.ports.contact_views[0].forces[:]=1.;return value
                        backend.initialize=init;return backend
                    f.runtime.backend_factory=factory
                if kind=='jacobian':
                    f.ports.getter_mutation=lambda name,p:p.art.values[name].fill(7) if name=='get_jacobians' else None
                f.step();s=f.runtime.summary()
                self.assertIsNotNone(s['first_failure']);self.assertEqual(s['target_attempts'],0)
                self.assertEqual(s['initialization_callback_attempts'],1)
                self.assertIsNotNone(s['evidence_clocks']['last_legitimate_actual_clock'])

    def test_unready_adapter_blocks_freeze_hold_and_controller_reset(self):
        for operation in ('freeze','hold','reset','recreate'):
            with self.subTest(operation=operation):
                f=Fixture();f.step();b=f.runtime.backend;s=f.runtime.writer.initial
                if operation=='reset':b.controller.generation=1
                with self.assertRaises(Exception):
                    if operation=='freeze':b.freeze_q_ref(s)
                    elif operation=='hold':b.submit_hold(s)
                    elif operation=='recreate':b.start_controller(s)
                    else:b.check_passive(s)
                self.assertEqual(b.hold_submissions,0);self.assertEqual(f.ports.carrier.calls,0)

    def test_com_does_not_replace_link_origin(self):
        f=Fixture();f.step([.00011,0,0,0,0,.00009])
        decision=f.runtime.readiness.rows[0]
        self.assertFalse(decision['linear_pass']);self.assertTrue(decision['angular_pass'])
        self.assertEqual(f.runtime.target_attempts,0)

    def test_native_failure_after_target_keeps_submitted_actual_prefix(self):
        f=Fixture();f.step();f.step();f.step([.02,0,0,0,0,0])
        s=f.runtime.summary();self.assertEqual(s['target_attempts'],1);self.assertEqual(s['holds'],0)
        self.assertEqual(s['first_failure']['category'],'MOBILE_NATIVE')
        self.assertEqual(s['evidence_clocks']['target_submitted_clock']['post_count'],2)
        self.assertEqual(s['evidence_clocks']['last_legitimate_actual_clock']['post_count'],3)
        self.assertIsNone(s['evidence_clocks']['last_accepted_motion_clock'])

    def test_generation_stale_reentry_and_budget_fail_closed(self):
        for kind in ('generation','stale','reentrant','drain','total'):
            with self.subTest(kind=kind):
                f=Fixture();f.step()
                if kind=='generation':f.identity['generation']=2;f.step()
                elif kind=='stale':f.demo._on_physics_step(c.H)
                elif kind=='reentrant':
                    before=f.runtime.geometry_check
                    def reenter(sample):f.demo._on_physics_step(c.H);return before(sample)
                    f.runtime.geometry_check=reenter;f.step()
                elif kind=='drain':
                    f.step();finish(f)
                    for _ in range(4):f.runtime.on_pre(c.H);f.runtime.on_post(c.H)
                else:
                    f.runtime._pre=f.runtime._post=11;f.runtime.on_pre(c.H)
                self.assertIsNotNone(f.runtime.first_failure)

    def test_explicit_entry_and_independent_supervisor_defaults(self):
        self.assertEqual(inspect.signature(old_entry.main).parameters['candidate_contract'].default,legacy.c)
        self.assertNotEqual(c.OUTPUT,legacy.c.OUTPUT)
        shared.configure_mounted_readiness()
        self.assertEqual(shared.RECOVERY_ROLES,{c.CASE});self.assertEqual(shared.OUTPUT,c.OUTPUT)
        self.assertIs(shared.transfer_helpers(),supervision)
        shared.configure_mounted_transfer()
        self.assertEqual(shared.CANDIDATE,legacy.c.CANDIDATE)
        self.assertEqual(shared.OUTPUT,legacy.c.OUTPUT)
        shared.configure_carrier_transfer()
        self.assertNotEqual(shared.CANDIDATE,c.CANDIDATE)

    def test_serial_thread_migration_and_next_joint_failure_preserve_actual_acceptance(self):
        f=Fixture();workers=[legacy.Worker(),legacy.Worker()]
        try:
            for i in range(5):workers[i%2].call(f.step)
        finally:
            for worker in workers:worker.close()
        f.step();f.demo.on_simulation_event('STOPPED')
        self.assertTrue(f.runtime.summary()['sequential_guard']['complete'])
        self.assertGreater(f.runtime.summary()['sequential_guard']['thread_migrations'],0)
        f=Fixture();f.step();f.step()
        def rejected(*args):raise legacy.rt.pc.PoseCheckError('COMMAND_REJECTED','CPU injected next-command rejection')
        f.runtime.backend.controller.propose=rejected;f.step()
        self.assertEqual(f.runtime.last_accepted['clock']['post_count'],3)
        self.assertEqual(f.runtime.clocks['last_accepted_motion_clock']['post_count'],3)
        self.assertEqual(f.runtime.backend.hold_submissions,1)

if __name__=='__main__':unittest.main()

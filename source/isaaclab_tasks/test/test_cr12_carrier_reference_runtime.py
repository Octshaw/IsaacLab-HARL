"""Actual new wrapper with installed method AST and explicitly synthetic physics."""
from __future__ import annotations
import ast
import copy
import json
import math
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_carrier_reference_runtime as rr

SOURCE = Path('C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physx.internal/omni/physxinternal/scripts/internalScenes/DeformableBodyPoissonDemo.py')


class ZeroTwist:
    def __init__(self, axis, angle):
        if tuple(axis) != (1., 0., 0.) or angle != 0.:
            raise AssertionError('Only the installed zero-twist prefix is emulated on CPU')
    def GetQuat(self): return self
    def GetImaginary(self): return (0., 0., 0.)
    def GetReal(self): return 1.


def source_method(name):
    tree = ast.parse(SOURCE.read_text(encoding='utf-8-sig'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'DeformableBodyPoissonDemo')
    node = copy.deepcopy(next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name))
    scope = dict(np=np, math=math, Gf=SimpleNamespace(Vec3f=lambda x:tuple(x),
        Vec3d=lambda *x:tuple(x), Rotation=ZeroTwist, Quatf=lambda x:x))
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), str(SOURCE), 'exec'), scope)
    return scope[name]


class FakeInstalledDemo:
    """No Stage/Kit: source target+view methods, and explicit create/dispatch ports."""
    on_physics_step = source_method('on_physics_step')
    on_tensor_start = source_method('on_tensor_start')
    def __init__(self):
        self._tensor_started = False
        self._is_stopped = False
        self._tensor_api = None
        self.create_body_ran = self.cleanup_ran = 0
    def create(self, stage):
        self.create_body_ran += 1
        self.stage_received = stage
        self._time = 0.
        self._movingRBinitialX = 115.
        self._bodyHeight = 150.
        return 'FULL_FAKE_CREATE_RETURN'
    def _on_physics_step(self, dt):
        if self._is_stopped: return
        if not self._tensor_started:
            self._tensor_started = True
            self.on_tensor_start(self._tensor_api)
        self.on_physics_step(dt)
    def on_simulation_event(self, event):
        self.cleanup_ran += 1
        self._time = 0.


class FakeNative:
    count = 1
    prim_paths = [rr.BODY_PATH]
    def __init__(self, world): self.world = world
    def get_transforms(self):
        if self.world.pose_failure: raise RuntimeError('synthetic pose getter failure')
        value = np.array([self.world.pose], dtype=np.float32)
        if self.world.read_cross_step:
            self.world.runtime.on_post(rr.NATIVE_DT)
        return self.world.represent(value)
    def get_velocities(self):
        if self.world.twist_failure: raise RuntimeError('synthetic twist getter failure')
        return self.world.represent(np.zeros((1, 6), dtype=np.float32))
    def set_kinematic_targets(self, target, indices):
        self.world.native_calls += 1
        self.world.native_inputs.append((target, indices))
        self.world.target = target.tolist()[0]
        if self.world.reenter: self.world.demo._on_physics_step(rr.NATIVE_DT)
        if self.world.teleport: self.world.pose = list(self.world.target)
        if self.world.setter_error: raise RuntimeError('synthetic target failure')
        return self.world.setter_return


class FakeSimulationView:
    device_ordinal = -1
    is_valid = True
    def __init__(self, world): self.world = world
    def create_rigid_body_view(self, path):
        if path != rr.BODY_PATH: raise AssertionError(path)
        self.world.rigid_view_creations += 1
        return self.world.native


class Fixture:
    def __init__(self, case='R1', *, expected_phase=None, journal=None, actual=None):
        self.pose = list(rr.INITIAL_POSE)
        self.target = None
        self.rows, self.stop_requests, self.native_inputs = [], [], []
        self.native_calls = self.rigid_view_creations = 0
        self.selected_frontends = []
        self.pose_failure = self.twist_failure = self.read_cross_step = False
        self.reenter = self.teleport = self.setter_error = False
        self.no_response = False
        self.setter_return = None
        self.native = FakeNative(self)
        self.sim = FakeSimulationView(self)
        self.runtime = rr.ReferenceRuntime(case_id=case, journal=journal or self.rows.append,
            request_stop=self.stop_requests.append, identity=dict(stage='CPU_FAKE_STAGE',scene='CPU_FAKE_SCENE',generation=1),
            snapshot_actual=actual, expected_phase=expected_phase,
            view_ready=lambda native,sim:dict(evidence_kind='SYNTHETIC_VIEW_PORTS',count=native.count,
                ordinal=sim.device_ordinal, paths=native.prim_paths))
        self.demo = rr.build_reference_demo(FakeInstalledDemo, self.runtime,
            is_stopped_event=lambda event:event=='STOPPED')()
        self.demo._tensor_api = SimpleNamespace(create_simulation_view=self.create_view)
        self.create_result = self.demo.create('SYNTHETIC_STAGE_TOKEN')
        self.runtime.arm_play(scene_identity='CPU_FAKE_SCENE')
    def create_view(self, frontend):
        self.selected_frontends.append(frontend)
        return self.sim
    def represent(self, array):
        if self.runtime.case_id == 'D1':
            import torch
            return torch.tensor(array.tolist(), dtype=torch.float32, device='cpu')
        return array
    def physics(self, *, legacy=True, phase='between'):
        self.runtime.on_pre(rr.NATIVE_DT)
        if phase == 'between' and legacy: self.demo._on_physics_step(rr.NATIVE_DT)
        if self.target is not None and not self.no_response: self.pose = list(self.target)
        self.runtime.on_post(rr.NATIVE_DT)
        if phase == 'outside' and legacy: self.demo._on_physics_step(rr.NATIVE_DT)
    def complete(self):
        for _ in range(6): self.physics()
        return self.runtime.summary()


class ReferenceRuntimeTests(unittest.TestCase):
    def test_real_adapter_original_ast_r1_six_callbacks_five_intervals(self):
        f = Fixture()
        s = f.complete()
        self.assertEqual(s['status'], rr.PASS)
        self.assertEqual(s['source_calls'], dict(create=1,tensor_start=1,target=3))
        self.assertEqual(f.create_result,'FULL_FAKE_CREATE_RETURN')
        self.assertEqual(f.demo.create_body_ran,1)
        self.assertEqual(f.selected_frontends,['numpy'])
        self.assertEqual(f.rigid_view_creations,1)
        self.assertEqual((s['responses'],s['holds'],s['measured_intervals']),(3,2,5))
        self.assertEqual((s['physics']['initialization_completed'],s['physics']['measurement_completed'],s['physics']['drain_completed']),(0,5,1))
        self.assertEqual(s['physics']['started'],6)
        self.assertEqual(f.demo._time,3*rr.NATIVE_DT)
        self.assertTrue(all(x['raw_native_twist']==[0.]*6 for x in f.runtime.interval_evidence))
        self.assertEqual(s['velocity_phase'],'UNKNOWN')
        self.assertEqual([r['submitted_input']['target'][0][0] for r in f.rows if r['event']=='target_before'],list(rr.EXPECTED_X))

    def test_d1_original_source_method_with_only_cpu_factory_and_buffers(self):
        import torch
        f = Fixture('D1',expected_phase='BETWEEN_PRE_AND_POST')
        s = f.complete()
        self.assertEqual(s['status'],rr.PASS)
        self.assertEqual(f.selected_frontends,['torch'])
        self.assertEqual(f.native_calls,3)
        for target,indices in f.native_inputs:
            with self.subTest(dtype=str(target.dtype)):
                self.assertEqual(str(target.device),'cpu')
                self.assertEqual(target.dtype,torch.float32)
                self.assertEqual(indices.dtype,torch.int32)
        before=[r for r in f.rows if r['event']=='target_before'][0]
        self.assertEqual(before['source_input']['metadata']['target']['dtype'],'float32')
        self.assertEqual(before['submitted_input']['metadata']['target']['dtype'],'torch.float32')
        self.assertFalse(torch.cuda.is_initialized())

    def test_durable_before_call_and_independent_input_copies(self):
        f = Fixture()
        f.physics()
        row=next(r for r in f.rows if r['event']=='target_before')
        target,indices=f.native_inputs[0]
        target[:]=-99
        indices[:]=99
        self.assertEqual(row['submitted_input']['target'][0][0],rr.EXPECTED_X[0])
        self.assertEqual(row['submitted_input']['indices'],[0])
        self.assertLess([r['event'] for r in f.rows].index('target_before'),[r['event'] for r in f.rows].index('target_return'))
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'journal.jsonl'
            journal=rr.DurableJournal(path)
            journal.write(dict(event='one',values=[1,2]))
            self.assertEqual(json.loads(path.read_text())['journal_sequence'],1)

    def test_journal_failure_prevents_native_and_latches_late_callbacks(self):
        rows=[]
        def sink(row):
            if row['event']=='target_before': raise OSError('synthetic durable failure')
            rows.append(copy.deepcopy(row))
        f=Fixture(journal=sink)
        f.physics()
        time=f.demo._time
        f.physics()
        self.assertEqual(f.native_calls,0)
        self.assertEqual(f.demo._time,time)
        self.assertTrue(f.runtime.summary()['target_gate_closed'])
        self.assertTrue(f.stop_requests)

    def test_no_response_saves_current_actual_and_fd_before_assert(self):
        f=Fixture()
        f.no_response=True
        f.physics()
        f.physics()
        s=f.runtime.summary()
        self.assertEqual(s['status'],'REFERENCE_RESPONSE_NOT_OBSERVED')
        self.assertEqual(s['target_attempts'],1)
        self.assertEqual((s['protocol_callback_attempts'],s['last_observed_callback'],s['protocol_callbacks']),(2,2,1))
        self.assertEqual(s['last_observed']['clock']['post_count'],1)
        self.assertEqual(s['last_accepted']['clock']['post_count'],0)
        self.assertEqual(s['measured_intervals'],1)
        self.assertEqual(f.runtime.interval_evidence[0]['fd_linear_mps'],[0.,0.,0.])
        self.assertEqual(f.runtime.sealed_probe['last_observed']['clock']['post_count'],1)

    def test_immediate_echo_native_reject_and_exception_stop_prefix(self):
        for mode in ('teleport','false_return','exception'):
            with self.subTest(mode=mode):
                f=Fixture()
                if mode=='teleport':f.teleport=True
                elif mode=='false_return':f.setter_return=False
                else:f.setter_error=True
                f.physics()
                f.physics()
                self.assertNotEqual(f.runtime.summary()['status'],rr.PASS)
                self.assertEqual(f.native_calls,1)
                self.assertEqual(f.runtime.source_calls['target'],1)

    def test_getter_partial_and_cross_step_are_preserved_then_stop(self):
        for mode in ('twist_failure','cross_step'):
            with self.subTest(mode=mode):
                f=Fixture()
                if mode=='twist_failure':f.twist_failure=True
                else:f.read_cross_step=True
                f.physics()
                self.assertEqual(f.native_calls,0)
                self.assertTrue(any(r['event']=='native_getter_partial' and r['getter']=='pose' for r in f.rows))
                self.assertEqual(f.runtime.summary()['status'],'OBSERVATION_CONTRACT_NOT_ESTABLISHED')

    def test_phase_count_dt_and_generation_reject(self):
        for mode in ('unpaired','wrong_dt','second_play','expected_phase','phase_change'):
            with self.subTest(mode=mode):
                f=Fixture(expected_phase='OUTSIDE_STEP' if mode=='expected_phase' else None)
                if mode=='unpaired':f.runtime.on_post(rr.NATIVE_DT)
                elif mode=='wrong_dt':
                    f.runtime.on_pre(1/60)
                    f.demo._on_physics_step(rr.NATIVE_DT)
                elif mode=='second_play':
                    with self.assertRaises(rr.ReferenceFailure): f.runtime.arm_play()
                    continue
                elif mode=='phase_change':
                    f.physics()
                    f.physics(phase='outside')
                else:f.physics()
                self.assertEqual(f.runtime.summary()['status'],'OBSERVATION_CONTRACT_NOT_ESTABLISHED')

    def test_reentry_and_changed_legacy_thread_latch_without_deadlock(self):
        f=Fixture()
        f.reenter=True
        f.physics()
        self.assertEqual(f.native_calls,1)
        self.assertEqual(f.runtime.summary()['status'],'OBSERVATION_CONTRACT_NOT_ESTABLISHED')
        g=Fixture()
        g.physics()
        g.runtime.on_pre(rr.NATIVE_DT)
        thread=threading.Thread(target=lambda:g.demo._on_physics_step(rr.NATIVE_DT))
        thread.start()
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(g.runtime.target_attempts,1)
        self.assertEqual(g.runtime.summary()['status'],'OBSERVATION_CONTRACT_NOT_ESTABLISHED')

    def test_seal_before_source_cleanup_and_drain_never_generates_target(self):
        f=Fixture()
        f.complete()
        sealed=copy.deepcopy(f.runtime.sealed_probe)
        for _ in range(2):f.physics()
        self.assertEqual(f.native_calls,3)
        self.assertEqual(f.demo._time,3*rr.NATIVE_DT)
        f.demo.on_simulation_event('STOPPED')
        self.assertEqual(f.demo.cleanup_ran,1)
        self.assertEqual(f.demo._time,0.)
        self.assertEqual(f.runtime.sealed_probe,sealed)
        self.assertEqual(f.runtime.summary()['app_close_returned'],'UNKNOWN')
        events=[r['event'] for r in f.rows]
        self.assertLess(events.index('probe_sealed'),events.index('source_STOPPED_cleanup'))

    def test_pending_step_partitions_and_budget_excess_preserve_observed_pass(self):
        f=Fixture()
        f.complete()
        for _ in range(4):f.physics()
        s=f.runtime.summary()
        self.assertEqual(s['physics']['drain_completed'],5)
        self.assertEqual(s['physics']['total_completed'],10)
        self.assertEqual(sum(s['physics'][k] for k in ('initialization_completed','measurement_completed','drain_completed')),10)
        self.assertEqual(s['status'],'BUDGET_OR_CLOSEOUT_FAILURE')
        self.assertEqual(f.runtime.sealed_probe['status'],rr.PASS)
        self.assertEqual(f.native_calls,3)

    def test_native_error_after_none_return_retains_return_but_no_immediate(self):
        f=Fixture()
        def check():
            if f.native_calls:raise rr.ReferenceFailure('REFERENCE_RESPONSE_NOT_OBSERVED','synthetic native log error')
        f.runtime._native_error_check=check
        f.physics()
        self.assertEqual((f.runtime.target_attempts,f.runtime.target_returns),(1,1))
        self.assertFalse(any(r['event']=='actual_read' and r['phase']=='target_immediate' for r in f.rows))
        self.assertEqual(f.runtime.summary()['status'],'REFERENCE_RESPONSE_NOT_OBSERVED')

    def test_nonfinite_raw_is_persisted_but_not_promoted_to_legal_observation(self):
        f=Fixture()
        f.pose[0]=math.nan
        f.physics()
        s=f.runtime.summary()
        partial=next(r for r in f.rows if r['event']=='native_getter_partial' and r['getter']=='pose')
        self.assertEqual(partial['partial']['pose']['values'][0][0],{'invalid_float':'nan'})
        self.assertIsNone(s['last_observed'])
        self.assertIsNotNone(s['last_read_attempt'])
        self.assertEqual((s['protocol_callback_attempts'],s['last_observed_callback']),(1,0))
        self.assertEqual(f.native_calls,0)
        self.assertEqual(s['status'],'OBSERVATION_CONTRACT_NOT_ESTABLISHED')

    def test_stop_queue_error_and_stopped_cleanup_error_do_not_erase_prior_probe(self):
        f=Fixture()
        f.runtime._request_stop=lambda reason:(_ for _ in ()).throw(RuntimeError('synthetic stop queue failure'))
        f.complete()
        self.assertEqual(f.runtime.sealed_probe['status'],rr.PASS)
        self.assertEqual(f.runtime.summary()['status'],'BUDGET_OR_CLOSEOUT_FAILURE')
        g=Fixture()
        g.complete()
        frozen=copy.deepcopy(g.runtime.sealed_probe)
        g.runtime.observe_stopped(lambda:(_ for _ in ()).throw(RuntimeError('synthetic cleanup failure')))
        self.assertTrue(g.runtime.summary()['stopped_event_observed'])
        self.assertEqual(g.runtime.sealed_probe,frozen)

    def test_concurrent_seal_is_one_durable_packet_without_holding_native_lock(self):
        entered=threading.Event()
        release=threading.Event()
        rows=[]
        def sink(row):
            if row['event']=='probe_sealed':
                entered.set()
                if not release.wait(2):raise RuntimeError('synthetic seal wait timeout')
            rows.append(copy.deepcopy(row))
        f=Fixture(journal=sink)
        first=threading.Thread(target=f.runtime.seal)
        first.start()
        self.assertTrue(entered.wait(2))
        # A second thread can take the state lock while the first persists.
        second=threading.Thread(target=f.runtime.seal)
        second.start()
        second.join(timeout=2)
        self.assertFalse(second.is_alive())
        release.set()
        first.join(timeout=2)
        self.assertFalse(first.is_alive())
        self.assertEqual(len([r for r in rows if r['event']=='probe_sealed']),1)
        self.assertEqual(len(f.stop_requests),1)

    def test_pre_c1_pending_seal_and_independent_initialization_drain_budgets(self):
        for initial_completed in (0,4):
            with self.subTest(initial_completed=initial_completed):
                f=Fixture()
                for _ in range(initial_completed):f.physics(legacy=False)
                f.runtime.on_pre(rr.NATIVE_DT)
                f.runtime.abort(RuntimeError('synthetic native failure before c1'),
                                category='REFERENCE_CONFIGURATION_NOT_ESTABLISHED')
                sealed=copy.deepcopy(f.runtime.sealed_probe)
                self.assertEqual(sealed['physics']['initialization_completed'],initial_completed)
                self.assertEqual(sealed['physics']['pending'],1)
                self.assertEqual(sealed['physics']['drain_completed'],0)
                f.runtime.on_post(rr.NATIVE_DT)
                for _ in range(3):f.physics(legacy=False)
                s=f.runtime.summary()
                self.assertEqual(s['physics']['initialization_completed'],initial_completed)
                self.assertEqual(s['physics']['measurement_completed'],0)
                self.assertEqual(s['physics']['drain_completed'],4)
                self.assertEqual(s['physics']['total_completed'],initial_completed+4)
                self.assertEqual(s['physics']['pending'],0)
                self.assertFalse(any(e.get('category')=='BUDGET_OR_CLOSEOUT_FAILURE' for e in s['secondary_errors']))
                self.assertEqual(f.runtime.sealed_probe,sealed)
                self.assertEqual(f.native_calls,0)
                f.physics(legacy=False)
                s=f.runtime.summary()
                self.assertEqual(s['physics']['drain_completed'],5)
                self.assertEqual(s['physics']['total_completed'],initial_completed+5)
                self.assertEqual(s['physics']['initialization_completed'],initial_completed)
                self.assertTrue(any(e.get('category')=='BUDGET_OR_CLOSEOUT_FAILURE' for e in s['secondary_errors']))
                self.assertEqual(s['first_failure']['category'],'REFERENCE_CONFIGURATION_NOT_ESTABLISHED')
        with self.subTest(initialization_exceeded=True):
            f=Fixture()
            for _ in range(5):f.physics(legacy=False)
            s=f.runtime.summary()
            self.assertEqual(s['status'],'BUDGET_OR_CLOSEOUT_FAILURE')
            self.assertEqual(s['physics']['initialization_completed'],5)
            self.assertEqual(s['physics']['total_completed'],5)
            self.assertEqual(s['physics']['drain_completed'],0)


if __name__=='__main__':
    unittest.main(verbosity=2)

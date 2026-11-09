"""New opt-in runtime guards; installed method AST with synthetic CPU physics only."""
import copy
import ctypes
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
sys.path.insert(0, str(Path(__file__).parent))
import _cr12_carrier_reference_runtime as rr
import _cr12_fabric_initialization as initialization
import _cr12_fabric_intervention as intervention
import _cr12_fabric_off_execution_contract as contract
import _cr12_fabric_intervention_contract as old_contract
import _cr12_owned_process as owned
from _cr12_fabric_off_target_runtime import FabricOffTargetRuntime
from test_cr12_fabric_initialization import Fixture as OldFixture, FakeNative, OriginalDispatchDemo


class FakeManager:
    def __init__(self):
        self.enabled = {name: name+'-SYNTHETIC' for name in intervention.CRITICAL}
        self.enabled[contract.EXTENSION] = contract.EXTENSION+'-SYNTHETIC'
        self.calls = []
    def is_extension_enabled(self, name): return name in self.enabled
    def get_extensions(self):
        return [dict(name=name, id=value, enabled=True) for name, value in self.enabled.items()]
    def subscribe_to_extension_enable(self, on, off, **kwargs): return (on, off)
    def set_extension_enabled_immediate(self, name, value):
        self.calls.append((name, value)); self.enabled.pop(name); return True


class Native(FakeNative):
    def set_kinematic_targets(self, target, indices):
        f = self.fixture
        f.native_setters += 1
        f.pending_target = target.copy()
        if f.setter_mutation:
            f.setter_mutation(f)
        return None


class Fixture(OldFixture):
    def __init__(self, case=contract.TARGET, *, expected_phase=None):
        super().__init__()  # Existing fake ports, no actual Stage/Kit/native module.
        self.rows.clear(); self.stop_requests.clear(); self.getters.clear()
        self.frontends.clear(); self.rigid_creations.clear()
        self.case, self.pending_target = case, None
        self.endpoint_phases = []
        self.no_response = False
        self.setter_mutation = self.journal_mutation = None
        self.endpoint_failure = None
        self.native = Native(self)
        kwargs = dict(execution_case=case, run_role=case, journal=self.sink,
            request_stop=self.stop_requests.append, identity=self.current_identity,
            native_error_check=self.check_native, view_ready=lambda native, sim: dict(fake=True),
            endpoint_state_check=self.endpoint, identity_check=lambda: copy.deepcopy(self.current_identity))
        self.runtime = (initialization.InitializationRuntime(**kwargs) if case == contract.INIT else
                        FabricOffTargetRuntime(**kwargs, expected_phase=expected_phase))
        self.demo = rr.build_reference_demo(OriginalDispatchDemo, self.runtime,
            is_stopped_event=lambda event: event == 'STOPPED')()
        self.demo._tensor_api = SimpleNamespace(create_simulation_view=self.create_view)
        self.demo.create('SYNTHETIC_STAGE_TOKEN')
        self.runtime.arm_play(scene_identity='/World/physicsScene')

    def sink(self, row):
        self.rows.append(copy.deepcopy(row))
        if self.journal_mutation:
            self.journal_mutation(row, self)

    def endpoint(self, phase=None):
        self.endpoint_checks += 1
        self.endpoint_phases.append(phase)
        if phase == self.endpoint_failure:
            raise intervention.InterventionError('SYNTHETIC Fabric re-enabled')
        return dict(fabric_enabled=False, fake=True, phase=phase)

    def physics(self, *, outside=False, legacy=True):
        self.runtime.on_pre(rr.NATIVE_DT)
        if legacy and not outside:
            self.demo._on_physics_step(rr.NATIVE_DT)
        if self.pending_target is not None and not self.no_response:
            self.values['get_transforms'] = self.pending_target.copy()
        self.runtime.on_post(rr.NATIVE_DT)
        if legacy and outside:
            self.demo._on_physics_step(rr.NATIVE_DT)


class FabricOffRuntimeTests(unittest.TestCase):
    def test_explicit_new_case_init_zero_target_old_default_preserved(self):
        for outside in (False, True):
            with self.subTest(outside=outside):
                f = Fixture(contract.INIT); f.physics(outside=outside)
                s = f.runtime.summary()
                self.assertEqual(s['status'], initialization.REACHED)
                self.assertEqual(s['case_id'], contract.INIT)
                self.assertEqual(s['source_case_id'], 'R1')
                self.assertEqual(f.frontends, ['numpy'])
                self.assertEqual(f.native_setters, 0)
                self.assertEqual(f.demo._time, 0.)
                self.assertEqual(f.endpoint_phases, ['initialization_endpoint'])
                self.assertFalse(s['original_r1_qualification'])
                self.assertTrue(all(r['case_id'] == contract.INIT for r in f.rows))
        old = OldFixture(); old.physics()
        self.assertEqual(old.runtime.summary()['case_id'], 'R1')
        self.assertNotIn('profile', old.runtime.summary())
        self.assertEqual(old.native_setters, 0)

    def test_original_six_callbacks_three_targets_five_intervals_two_holds(self):
        for outside in (False, True):
            with self.subTest(outside=outside):
                phase = 'OUTSIDE_STEP' if outside else 'BETWEEN_PRE_AND_POST'
                f = Fixture(expected_phase=phase)
                for _ in range(6): f.physics(outside=outside)
                s = f.runtime.summary()
                self.assertEqual(s['status'], rr.PASS, s['first_failure'])
                self.assertTrue(s['probe_evidence_complete'])
                self.assertEqual((s['protocol_callbacks'], s['responses'], s['holds'], s['measured_intervals']), (6, 3, 2, 5))
                self.assertEqual(s['source_calls'], dict(create=1, tensor_start=1, target=3))
                self.assertEqual((s['target_attempts'], s['target_returns'], f.native_setters), (3, 3, 3))
                self.assertEqual(f.frontends, ['numpy'])
                self.assertEqual(s['observed_phase'], phase)
                self.assertEqual(f.endpoint_phases, ['initialization_endpoint', 'execution_endpoint'])
                self.assertEqual([p['target'][0][0] for p in f.runtime.submitted_inputs], list(rr.EXPECTED_X))
                events = [r['event'] for r in f.rows]
                self.assertLess(events.index('initialization_endpoint_state'), events.index('target_before'))
                self.assertLess(events.index('execution_endpoint_state'), events.index('probe_sealed'))
                self.assertTrue(all(r['case_id'] == contract.TARGET for r in f.rows))
                self.assertEqual(s['last_observed']['raw_twist'], [0.]*6)
                self.assertEqual(s['velocity_phase'], 'UNKNOWN')
                sealed = copy.deepcopy(f.runtime.sealed_probe)
                f.physics(outside=outside)
                f.demo.on_simulation_event('STOPPED')
                self.assertEqual(f.runtime.sealed_probe, sealed)
                self.assertEqual(f.native_setters, 3)
                self.assertEqual(f.demo._time, 0.)

    def test_invalid_optin_roles_and_expected_phase_reject(self):
        f = Fixture()
        common = dict(journal=f.rows.append, request_stop=f.stop_requests.append, identity=f.current_identity,
            native_error_check=f.check_native, view_ready=lambda *a: {}, endpoint_state_check=f.endpoint,
            identity_check=lambda: f.current_identity)
        for case, role in ((contract.TARGET, 'R1'), (contract.INIT, contract.INIT), ('R1', 'R1')):
            with self.subTest(case=case, role=role):
                with self.assertRaises(ValueError):
                    FabricOffTargetRuntime(execution_case=case, run_role=role, **common)
        for kwargs in (dict(execution_case=contract.TARGET, run_role=contract.TARGET),
                       dict(run_role=contract.INIT), dict(execution_case=contract.INIT, run_role='OFF_CAPTURE')):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError): initialization.InitializationRuntime(**kwargs, **common)
        wrong = Fixture(expected_phase='OUTSIDE_STEP'); wrong.physics()
        self.assertEqual(wrong.native_setters, 0)
        self.assertIsNotNone(wrong.runtime.first_failure)

    def test_getter_raw_prefix_identity_view_and_clock_failures(self):
        for case in (contract.INIT, contract.TARGET):
            for mutation in ('stage', 'clock', 'view', 'native_error', 'nan'):
                with self.subTest(case=case, mutation=mutation):
                    f = Fixture(case)
                    if mutation == 'stage': f.identity_change_getter = 'get_transforms'
                    elif mutation == 'clock': f.cross_getter = 'get_transforms'
                    elif mutation == 'native_error': f.native_error_getter = 'get_transforms'
                    elif mutation == 'nan': f.values['get_transforms'][0, 0] = np.nan
                    else:
                        f.journal_mutation = lambda r, w: setattr(w.sim, 'is_valid', False) if r['event'] == 'native_getter_partial' else None
                    f.physics()
                    self.assertIsNotNone(f.runtime.first_failure)
                    self.assertEqual(f.native_setters, 0)
                    self.assertTrue(any(r['event'] == 'native_getter_partial' for r in f.rows))

    def test_setter_pre_and_post_guards_preserve_raw_before_failure(self):
        for mutation in ('before_stage', 'after_stage', 'after_view', 'after_clock'):
            with self.subTest(mutation=mutation):
                f = Fixture()
                if mutation == 'before_stage':
                    f.journal_mutation = lambda r, w: w.current_identity.update(stage_id=999) if r['event'] == 'target_before' else None
                elif mutation == 'after_stage': f.setter_mutation = lambda w: w.current_identity.update(stage_id=999)
                elif mutation == 'after_view': f.setter_mutation = lambda w: setattr(w.native, 'count', 2)
                else: f.setter_mutation = lambda w: w.runtime.on_post(rr.NATIVE_DT)
                f.physics()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertEqual(f.native_setters, int(mutation != 'before_stage'))
                self.assertTrue(any(r['event'] == 'target_before' for r in f.rows))
                if mutation != 'before_stage': self.assertTrue(any(r['event'] == 'target_return' for r in f.rows))
                saved = f.native_setters
                f.physics()
                self.assertEqual(f.native_setters, saved)

    def test_endpoint_failure_before_t1_or_before_final_seal(self):
        for phase in ('initialization_endpoint', 'execution_endpoint'):
            with self.subTest(phase=phase):
                f = Fixture(); f.endpoint_failure = phase
                for _ in range(6 if phase == 'execution_endpoint' else 1): f.physics()
                self.assertEqual(f.native_setters, 3 if phase == 'execution_endpoint' else 0)
                self.assertEqual(f.runtime.first_failure['category'], 'INTERVENTION_NOT_ISOLATED')
                self.assertFalse(f.runtime.summary()['probe_evidence_complete'])
                self.assertIsNotNone(f.runtime.sealed_probe)
                self.assertTrue(f.runtime.summary()['target_gate_closed'])

    def test_physical_response_failure_records_last_actual_fd_not_accepted_rollback(self):
        f = Fixture(); f.no_response = True
        f.physics(); accepted = copy.deepcopy(f.runtime.last_accepted)
        f.physics()
        self.assertEqual(f.runtime.first_failure['category'], 'REFERENCE_RESPONSE_NOT_OBSERVED')
        self.assertEqual(f.runtime.last_observed_callback, 2)
        self.assertEqual(f.runtime.last_accepted, accepted)
        self.assertEqual(f.runtime.interval_evidence[-1]['fd_linear_mps'], [0., 0., 0.])
        self.assertEqual(f.native_setters, 1)
        f.physics(); self.assertEqual(f.native_setters, 1)

    def test_clock_gap_reentry_initial_and_drain_budgets(self):
        for mode in ('gap', 'reentry', 'init', 'drain'):
            with self.subTest(mode=mode):
                f = Fixture()
                if mode == 'reentry': f.setter_mutation = lambda w: w.demo._on_physics_step(rr.NATIVE_DT)
                if mode == 'init':
                    for _ in range(5): f.physics(legacy=False)
                elif mode == 'drain':
                    for _ in range(6): f.physics()
                    for _ in range(5): f.physics(legacy=False)
                else:
                    f.physics()
                    if mode == 'gap': f.physics(legacy=False); f.physics()
                self.assertIsNotNone(f.runtime.first_failure)
                self.assertTrue(f.runtime.summary()['target_gate_closed'])

    def test_fabric_newcases_single_disable_and_both_endpoint_settings(self):
        for case in contract.CASES:
            for phase in ('initialization_endpoint', 'execution_endpoint'):
                with self.subTest(case=case, phase=phase):
                    manager = FakeManager(); settings = {key: index for index, key in enumerate(intervention.OUTPUT_SETTINGS)}
                    helper = intervention.FabricIntervention(manager=manager,
                        settings=SimpleNamespace(get=settings.get), timeline=SimpleNamespace(is_playing=lambda: False),
                        stage_getter=lambda: None, record=lambda r: None, run_role=case, execution_case=case)
                    helper.register_events(); helper.apply_before_stage(); helper.snapshot('pre_play'); helper.snapshot(phase)
                    self.assertEqual(helper.evidence['intervention_count'], 1)
                    settings[intervention.OUTPUT_SETTINGS[0]] = 'CHANGED'
                    with self.assertRaises(intervention.InterventionError): helper.snapshot(phase)
                    self.assertEqual(helper.evidence['snapshots'][phase]['output_settings'][intervention.OUTPUT_SETTINGS[0]], 'CHANGED')

    def test_helper_old_role_default_and_new_role_without_optin(self):
        manager = FakeManager()
        kwargs = dict(manager=manager, settings=SimpleNamespace(get=lambda key: None),
            timeline=SimpleNamespace(is_playing=lambda: False), stage_getter=lambda: None,
            record=lambda row: None)
        old = intervention.FabricIntervention(run_role=old_contract.ON_MATCH, **kwargs)
        old.apply_before_stage()
        self.assertTrue(old.expected)
        self.assertEqual(manager.calls, [])
        for values in (dict(run_role=contract.INIT),
                       dict(run_role='OFF_CAPTURE', execution_case=contract.INIT)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                intervention.FabricIntervention(**values, **kwargs)

    def test_owned_metadata_same_handle_unicode_and_bounded_unknown(self):
        class Fn:
            def __init__(self, call): self.call = call
            def __call__(self, *args): return self.call(*args)
        class US(ctypes.Structure):
            _fields_ = [('Length', ctypes.c_uint16), ('MaximumLength', ctypes.c_uint16), ('Buffer', ctypes.c_void_p)]
        for mode in ('valid', 'not_owned', 'denied', 'bad_pointer', 'oversize'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                binary = Path(tmp)/'specific.exe'; binary.write_bytes(b'SYNTHETIC_FILE_ONLY')
                command = '"specific.exe" --synthetic 中文'.encode('utf-16-le')
                calls = []
                def in_job(handle, job, ptr):
                    calls.append(('job', handle)); ptr._obj.value = mode != 'not_owned'; return 1
                def query(handle, cls, buffer, size, returned):
                    calls.append(('query', handle, cls))
                    if mode == 'denied': return -1073741790
                    required = ctypes.sizeof(US)+len(command)+2
                    returned._obj.value = 999999 if mode == 'oversize' else required
                    if buffer is None: return -1073741820
                    value = US.from_buffer(buffer)
                    address = ctypes.addressof(buffer)+ctypes.sizeof(US)
                    value.Length = len(command); value.MaximumLength = len(command)+2
                    value.Buffer = address if mode != 'bad_pointer' else 1
                    ctypes.memmove(address, command, len(command))
                    return 0
                job = SimpleNamespace(handle=7, kernel=SimpleNamespace(IsProcessInJob=Fn(in_job)),
                    ntdll=SimpleNamespace(NtQueryInformationProcess=Fn(query)))
                row = owned.owned_process_metadata(job, 9, image_path=str(binary), parent_pid=3, creation_filetime=11)
                self.assertEqual(row['command_line'], command.decode('utf-16-le') if mode == 'valid' else 'UNKNOWN')
                self.assertEqual(row['same_attempt_job'], mode != 'not_owned')
                self.assertTrue(all(call[1] == 9 for call in calls))
                self.assertEqual(row['purpose'], 'UNKNOWN')
                self.assertEqual(row['publisher'], 'UNKNOWN')
                if mode == 'not_owned': self.assertEqual(len(calls), 1)


if __name__ == '__main__': unittest.main(verbosity=2)

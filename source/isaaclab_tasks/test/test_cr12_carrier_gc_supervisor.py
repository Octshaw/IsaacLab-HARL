"""CPU-only GC supervision: temporary files and fake Win32 handles, no App."""
from __future__ import annotations
import ast
import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts/environments'))
import _cr12_carrier_gc_probe as gc
import supervise_cr12_carrier_gc_target_capability as s
import run_cr12_carrier_gc_target_capability_probe as entry_ports


class FrozenFixture:
    def __init__(self, root):
        self.root = Path(root)
        self.output = self.root/'task'
        self.source = self.root/'source.json'
        config = {'persistent': {'app': {'window': {'width': 1440, 'height': 900, 'maximized': False}}}}
        self.write(self.source, config)
        for name in s.REQUIRED:
            p = self.root/name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('# temporary CPU source '+name, encoding='utf-8')
        installed = self.root/'installed.py'
        installed.write_text('# temporary installed-source fixture', encoding='utf-8')
        self.write(self.root/'cpu.json', {'kind': 'synthetic admission evidence'})
        self.values = {}
        for index in (1, 2):
            private = self.output/f'attempt_{index:02d}/private_config/user.config.json'
            self.write(private, config)
            self.values[index] = dict(candidate=s.CANDIDATE, cpu_checks_passed=True,
                profile=gc.profile_manifest(), limits=copy.deepcopy(s.LIMITS),
                startup_recovery=s.recovery_manifest(),
                direct_input_sha256={name: s.owned.sha(self.root/name) for name in s.REQUIRED},
                installed_source_sha256={str(installed): s.owned.sha(installed)},
                cpu_evidence_sha256={'cpu.json': s.owned.sha(self.root/'cpu.json')},
                private_config=dict(source_before=s.private.snapshot(self.source)[0],
                    private_pre_app=s.private.snapshot(private)[0]),
                retry_reason=dict(kind='constructor_same_configuration'))
            self.save(index)
        self.prior = dict(all_owned_processes_exited=True, pose_protocol_pass=False,
            app_ready_event=None, probe_physics=0, target_attempts=0,
            stage_names=['process_started', 'app_constructor_begin'], candidate_stop_required=None)
        self.save_prior()

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, allow_nan=False), encoding='utf-8')

    def save(self, index):
        self.write(self.output/f'attempt_{index:02d}/preflight.json', self.values[index])

    def save_prior(self):
        self.write(self.output/'attempt_01/supervisor_result.json', self.prior)


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.f = FrozenFixture(temporary.name)
        for owner, name, value in ((s, 'ROOT', self.f.root), (s, 'OUTPUT', self.f.output),
                                  (s.owned, 'SOURCE_CONFIG', self.f.source)):
            p = patch.object(owner, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_exact_gc_cpu_admission_and_two_app_cap(self):
        frozen = s.check_frozen(1)
        command = s.build_command(s.attempt_path(1), frozen)
        self.assertEqual(command[command.index('--device')+1], 'cpu')
        self.assertNotIn('--headless', command)
        self.assertEqual(s.LIMITS['closing_s'], 60)
        for index in (0, 3, True, 1.0, '1'):
            with self.subTest(index=index), self.assertRaises(ValueError):
                s.attempt_path(index)
        original = copy.deepcopy(self.f.values[1])
        for field, value in (('cpu_checks_passed', 1), ('installed_source_sha256', {}),
                             ('cpu_evidence_sha256', {}), ('candidate', 'old_GPU_backend')):
            with self.subTest(field=field):
                self.f.values[1] = dict(original, **{field: value})
                self.f.save(1)
                with self.assertRaises(ValueError):
                    s.check_frozen(1)

    def test_source_change_is_rejected_before_desktop_or_process(self):
        (self.f.root/s.ENTRY).write_text('# changed', encoding='utf-8')
        with patch.object(s.owned, 'check_input_desktop') as desktop, patch.object(s.subprocess, 'Popen') as process:
            with self.assertRaises(ValueError):
                s.supervise(1)
        desktop.assert_not_called()
        process.assert_not_called()

    def test_constructor_retry_is_same_configuration_no_data_only(self):
        s.check_frozen(2)
        original = copy.deepcopy(self.f.prior)
        for change in ({'stage_names': []}, {'stage_names': ['app_constructor_begin']*2},
                       {'app_ready_event': {'pid': 1}}, {'probe_physics': 1}, {'target_attempts': 1},
                       {'all_owned_processes_exited': False}):
            with self.subTest(change=change):
                self.f.prior = dict(original, **change)
                self.f.save_prior()
                with self.assertRaises(ValueError):
                    s.check_frozen(2)

    def test_gc_mismatch_reviewed_retry_and_mechanism_stop_are_separate(self):
        self.f.prior.update(candidate_stop_required=False, gc_configuration_observed=False,
                            entry_classification='CONFIGURATION_MISMATCH', app_ready_event={'pid': 1})
        self.f.values[2]['retry_reason'] = dict(kind='reviewed_gc_configuration_fix',
            evidence={'path': 'cpu.json', 'sha256': s.owned.sha(self.f.root/'cpu.json'), 'review': 'explicit source fix'})
        self.f.save(2)
        self.f.save_prior()
        s.check_frozen(2)
        original = copy.deepcopy(self.f.prior)
        for change in ({'candidate_stop_required': True}, {'candidate_stop_required': None},
                       {'entry_classification': 'POST_STEP_TARGET_MISMATCH'},
                       {'gc_configuration_observed': True}, {'pose_protocol_pass': True}):
            with self.subTest(change=change):
                self.f.prior = dict(original, **change)
                self.f.save_prior()
                with self.assertRaises(ValueError):
                    s.check_frozen(2)

    def test_missing_evidence_is_not_zero_and_completed_physics_requires_stop(self):
        initial = dict(status='FAILED', classification='CONFIGURATION_MISMATCH',
            initialization_physics=2, target_attempts=0, probe_physics=0, native_errors=[])
        self.assertIs(s.candidate_stop_required(initial, None, []), False)
        for entry in ({}, {'status': 'FAILED'}, dict(initial, target_attempts=False)):
            with self.subTest(entry=entry):
                self.assertIsNone(s.candidate_stop_required(entry, None, []))
        for field, value in (('target_attempts', 1), ('probe_physics', 1),
                             ('pose_protocol_pass', True), ('native_errors', ['backend rejected'])):
            with self.subTest(field=field):
                self.assertIs(s.candidate_stop_required(dict(initial, **{field: value}), None, []), True)
        self.assertIs(s.candidate_stop_required({}, 'missing result', ['same-run native fault']), True)


class DeadlineTests(unittest.TestCase):
    def test_earliest_closing_event_includes_force_reserve_and_never_extends_tree(self):
        for stage in ('work_done', 'work_failed', 'closing_begin'):
            with self.subTest(stage=stage):
                b = s.StageBudget(100.)
                b.observe(stage, 120.)
                b.observe('closing_begin', 130.)
                self.assertEqual(b.closing, 120.)
                self.assertIsNone(b.stop_reason(174.999))
                self.assertEqual(b.stop_reason(175.), 'closing')
                self.assertEqual(b.hard_deadline(), 180.)
                self.assertFalse(b.evidence(179.9)['hard_deadline_exceeded'])
        b = s.StageBudget(0.)
        b.observe('work_done', 580.)
        self.assertEqual(b.hard_deadline(), 600.)
        self.assertEqual(b.stop_reason(590.), 'owned_tree')

    def test_late_ready_cannot_erase_constructor_overrun(self):
        b = s.StageBudget(0.)
        b.observe('app_constructor_begin', 1.)
        self.assertEqual(b.stop_reason(176.), 'constructor')
        b.observe('app_ready', 181.01)
        self.assertEqual(b.hard_deadline(), 181.)
        self.assertTrue(b.evidence(182.)['constructor_limit_exceeded'])
        with self.assertRaises(ValueError):
            b.observe('app_constructor_begin', 190.)


class FakeJob:
    """No Windows API calls: process handles are integer keys into this fixture."""
    def __init__(self):
        self.handle = 999
        self.states = {10: dict(creation=10010, exit=259, belongs=True),
                       11: dict(creation=10011, exit=259, belongs=True)}
        self.calls = []
        self.kernel = SimpleNamespace(
            OpenProcess=Mock(side_effect=lambda access, inherit, pid: pid),
            GetProcessTimes=Mock(side_effect=self.times), IsProcessInJob=Mock(side_effect=self.belongs),
            TerminateProcess=Mock(side_effect=self.terminate_pid),
            TerminateJobObject=Mock(side_effect=self.terminate_job), CloseHandle=Mock(side_effect=self.close_handle))

    @staticmethod
    def handle_value(handle):
        return getattr(handle, 'value', handle)

    def times(self, handle, created, exited, kernel, user):
        stamp = self.states[self.handle_value(handle)]['creation']
        created._obj.dwHighDateTime = stamp >> 32
        created._obj.dwLowDateTime = stamp & 0xffffffff
        return True

    def belongs(self, handle, job, output):
        output._obj.value = self.states[self.handle_value(handle)]['belongs']
        return True

    def terminate_pid(self, handle, code):
        pid = self.handle_value(handle)
        self.calls.append(('TerminateProcess', pid, code))
        self.states[pid]['exit'] = code
        return True

    def terminate_job(self, handle, code):
        self.calls.append(('TerminateJobObject', code))
        for value in self.states.values():
            if value['belongs']:
                value['exit'] = code
        return True

    def close_handle(self, handle):
        if handle == self.handle:
            self.terminate_job(handle, 1)
        return True

    def pids(self):
        return [pid for pid, value in self.states.items() if value['belongs'] and value['exit'] == 259]

    def exit_code(self, handle):
        return self.states[self.handle_value(handle)]['exit']


def force_rows(actor='root', request_id='r1', pid=10, creation=10010):
    row = dict(schema=s.FORCE_SCHEMA, event='request', request_id=request_id,
        actor=actor, api='TerminateProcess', reason='CPU fixture', pid=pid, creation_filetime=creation,
        ownership='verified_same_attempt_job', exit_code_requested=124, wall_time_s=1., elapsed_seconds=1.)
    return [row, dict(row, event='return', returned=True, winerror=0, actual_exit_code=124)]


class ForceTests(unittest.TestCase):
    def test_all_force_actors_merge_and_unknown_cannot_become_natural(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'force_events.jsonl'
            path.touch()
            self.assertIs(s.summarize_force(path, {(10, 10010)})['forced_termination_any'], False)
            for row in force_rows()+force_rows('supervisor', 'r2'):
                s.append_force(path, row)
            result = s.summarize_force(path, {(10, 10010)})
            self.assertIs(result['forced_termination_any'], True)
            self.assertTrue(result['force_record_complete'])
            self.assertEqual({r['actor'] for r in result['force_events']}, {'root', 'supervisor'})
        for kind in ('request_only', 'foreign_identity', 'return_only', 'bad_return', 'duplicate'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'force_events.jsonl'
                rows = force_rows()
                if kind == 'request_only':
                    rows = rows[:1]
                elif kind == 'foreign_identity':
                    rows[0]['creation_filetime'] += 1
                elif kind == 'return_only':
                    rows = rows[1:]
                elif kind == 'bad_return':
                    rows[1]['returned'] = 1
                else:
                    rows = rows[:1]*2
                for row in rows:
                    s.append_force(path, row)
                result = s.summarize_force(path, {(10, 10010)})
                self.assertFalse(result['force_record_complete'])
                self.assertIsNot(result['forced_termination_any'], False)

    def test_actual_force_code_checks_identity_and_preserves_request_before_call(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'force_events.jsonl'
            job = FakeJob()
            registry = s.ProcessRegistry(job)
            registry.observe([10])
            original = job.kernel.TerminateProcess.side_effect
            def terminate(handle, code):
                self.assertEqual(json.loads(path.read_text().splitlines()[-1])['event'], 'request')
                return original(handle, code)
            job.kernel.TerminateProcess.side_effect = terminate
            registry.force([10], path, 0., 'CPU deadline')
            result = s.summarize_force(path, {(10, 10010)})
            self.assertTrue(result['forced_termination_any'])
            self.assertEqual(registry.snapshot()[0]['actual_exit_code'], 124)
            registry.close()
        for kind in ('creation', 'membership'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                job = FakeJob()
                registry = s.ProcessRegistry(job)
                registry.observe([10])
                job.states[10]['creation' if kind == 'creation' else 'belongs'] = 20000 if kind == 'creation' else False
                with self.assertRaises(RuntimeError):
                    registry.force([10], Path(directory)/'force_events.jsonl', 0., 'must reject')
                job.kernel.TerminateProcess.assert_not_called()
                registry.close()

    def test_unassigned_child_and_job_close_fallback_are_recorded(self):
        # Even a fully exited known subset cannot certify an unknown whole tree.
        exited = [dict(pid=10, actual_exit_code=124)]
        self.assertTrue(s.final_exit_facts(exited, identities_complete=True)['all_owned_processes_exited'])
        unknown = s.final_exit_facts(exited, identities_complete=False)
        self.assertIsNone(unknown['all_owned_processes_exited'])
        self.assertFalse(unknown['owned_process_identities_complete'])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'force_events.jsonl'
            job = FakeJob()
            job.states[10]['belongs'] = False
            registry = s.ProcessRegistry(job)
            registry.add(10, suspended_handle=10)
            registry.force([10], path, 0., 'assignment failed before resume')
            rows = s.summarize_force(path, {(10, 10010)})['force_events']
            self.assertEqual(rows[0]['ownership'], 'created_suspended_by_supervisor')
            self.assertEqual(job.states[10]['exit'], 124)
            registry.close()
            job.kernel.CloseHandle.assert_not_called()  # Borrowed Popen handle stays with Popen.
        for close in (False, True):
            with self.subTest(close=close), tempfile.TemporaryDirectory() as directory:
                job = FakeJob()
                registry = s.ProcessRegistry(job)
                path = Path(directory)/'force_events.jsonl'
                s.job_force(registry, job.pids(), path, 0., 'CPU fallback', close=close)
                result = s.summarize_force(path, {(10, 10010), (11, 10011)})
                self.assertTrue(result['forced_termination_any'])
                self.assertEqual({v['actual_exit_code'] for v in registry.snapshot()}, {1 if close else 124})
                self.assertEqual(result['force_events'][0]['api'], 'CloseHandle(KILL_ON_JOB_CLOSE)' if close else 'TerminateJobObject')
                registry.close()


class ProtocolProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Execute the real five-step helper once with explicitly synthetic list ports.
        state = dict(tick=2, pose=gc.submitted_pose(0), pending=None)
        state['pose'] = [0., 0., gc.float32(.053), 0., 0., 0., 1.]
        rows = []
        def clock():
            return dict(step=state['tick'], callback_count=state['tick'], time_s=state['tick']*gc.NATIVE_DT,
                        last_callback_dt_s=gc.NATIVE_DT)
        def descriptor(shape, dtype='torch.float32'):
            return dict(dtype=dtype, device='cpu', shape=shape, contiguous=True)
        def read():
            return dict(clock=clock(), pose_xyzw=state['pose'][:], raw_twist_w=[0.]*6,
                source='native_rigid_body_view', view_path='/World/Carrier', metadata=dict(
                    pose_api='RigidBodyView.get_transforms', twist_api='RigidBodyView.get_velocities',
                    backend_ordinal=-1, cpu_copy_from_cuda=False, fixture='PURE_CPU_SYNTHETIC_PORTS',
                    pose_descriptor=descriptor([1, 7]), twist_descriptor=descriptor([1, 6])))
        def serialize(pair):
            return dict(target=copy.deepcopy(pair[0]), indices=pair[1][:], metadata=dict(api=gc.SETTER_API,
                frame='world', body_path='/World/Carrier', target=descriptor([1, 7]),
                indices=dict(descriptor([1], 'torch.int32'), logical_dtype='uint32')))
        def setter(pair):
            state['pending'] = pair[0][0][:]
        def step():
            if state['pending'] is not None:
                state['pose'], state['pending'] = state['pending'], None
            state['tick'] += 1
        probe = gc.CarrierGCProbe(actual_reader=read, target_setter=setter, step_once=step,
            clock_reader=clock, evidence_sink=lambda row: rows.append(copy.deepcopy(row)),
            target_factory=lambda q: ([[gc.float32(v) for v in q]], [0]), target_serializer=serialize)
        summary = probe.run()
        if summary['status'] != gc.PASS:
            raise AssertionError(summary)
        cls.rows = rows
        cls.entry = dict(status='WORK_COMPLETED_PENDING_PROCESS_EXIT', classification=gc.PASS,
            initialization_physics=2, probe_physics=5, total_physics=7, reset_calls=1,
            target_attempts=3, actual_api_returns=3, gc_configuration_observed=True,
            pose_protocol_pass=True, repeated_target_and_hold_observed=True,
            velocity_phase_status=gc.VELOCITY_STATUS, native_errors=[], secondary_failures=[],
            cleanup_physics_unchanged=True, app_close_returned=True, output_complete=True, probe=summary)

    def test_real_protocol_receipts_allow_zero_raw_but_no_velocity_qualification(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path/'probe_trace.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in self.rows), encoding='utf-8')
            self.assertTrue(s.protocol_record_checks(self.entry, path)['complete'])
            result = dict(native_fault_evidence=[], process_exit_pass=True,
                source_config_unchanged=True, frozen_inputs_unchanged=True, startup_diagnostics_result={'status': 'PASS'})
            checks = s.completion_checks(self.entry, result, path)
            self.assertTrue(all(checks.values()), checks)
            self.assertEqual(self.entry['velocity_phase_status'], 'VELOCITY_PHASE_NOT_ESTABLISHED')
        # Exercise the entry's real clock, recorder, native snapshot and target
        # serialization ports. Only tensors/native physics are explicit fakes.
        class FakeTensor:
            def __init__(self, values, dtype='torch.float32'):
                self.values, self.dtype, self.device = copy.deepcopy(values), dtype, 'cpu'
                self.shape = (len(values), len(values[0])) if isinstance(values[0], list) else (len(values),)
            def is_contiguous(self): return True
            def detach(self): return self
            def clone(self): return FakeTensor(self.values, self.dtype)
            def tolist(self): return copy.deepcopy(self.values)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            recorder = entry_ports.Recorder(path)
            try:
                clock = entry_ports.PhysicsClock(recorder)
                for _ in range(2): clock.callback(gc.NATIVE_DT)
                clock.begin_probe()
                state = dict(pose=[0., 0., gc.float32(.053), 0., 0., 0., 1.], pending=None)
                native = SimpleNamespace(get_transforms=lambda: FakeTensor([state['pose']]),
                                         get_velocities=lambda: FakeTensor([[0.]*6]))
                view = SimpleNamespace(device_ordinal=-1)
                def setter(buffers): state['pending'] = buffers[0].tolist()[0]
                def step():
                    clock.before_step()
                    if state['pending'] is not None:
                        state['pose'], state['pending'] = state['pending'], None
                    clock.callback(gc.NATIVE_DT)
                probe = gc.CarrierGCProbe(actual_reader=lambda: entry_ports.read_native_actual(
                    native, view, clock, recorder, SimpleNamespace(check=lambda: None)),
                    target_setter=setter, step_once=step, clock_reader=clock.read, evidence_sink=recorder.row,
                    target_factory=lambda q: (FakeTensor([[gc.float32(v) for v in q]]), FakeTensor([0], 'torch.int32')),
                    target_serializer=entry_ports.serialize_target_buffers)
                summary = probe.run()
                self.assertEqual(summary['status'], gc.PASS)
                receipt = s.protocol_record_checks(dict(initialization_physics=2), path)
                self.assertTrue(receipt['complete'], receipt)
                rows = [json.loads(line) for line in (path/'probe_trace.jsonl').read_text(encoding='utf-8').splitlines()]
                self.assertEqual(sum(r['event'] == 'actual_read' for r in rows), 14)
                self.assertEqual(sum(r['event'] == 'physics_return' for r in rows), 5)
                self.assertEqual(sum(r['event'] == 'native_getter_return' for r in rows), 28)
            finally:
                recorder.trace.close()

    def test_partial_stale_cuda_copy_and_extra_submit_cannot_grant_complete_protocol(self):
        for kind in ('partial', 'extra_submit', 'stale', 'cuda_copy', 'input_changed', 'hold_call'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                rows = copy.deepcopy(self.rows)
                if kind == 'partial':
                    rows = rows[:8]
                elif kind == 'extra_submit':
                    rows.append(copy.deepcopy(next(r for r in rows if r['event'] == 'target_before')))
                elif kind == 'stale':
                    next(r for r in rows if r['event'] == 'physics_return')['after']['step'] -= 1
                elif kind == 'cuda_copy':
                    next(r for r in rows if r['event'] == 'actual_read')['actual']['metadata']['cpu_copy_from_cuda'] = True
                elif kind == 'input_changed':
                    next(r for r in rows if r['event'] == 'target_before')['input']['target'][0][0] += .001
                else:
                    next(r for r in rows if r['event'] == 'hold_assessment')['no_target_call'] = False
                path = Path(directory)
                (path/'probe_trace.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8')
                self.assertFalse(s.protocol_record_checks(self.entry, path)['complete'])

    def test_new_supervisor_is_separate_and_only_one_suspended_process_site(self):
        tree = ast.parse(Path(s.__file__).read_text(encoding='utf-8'))
        imports = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertFalse(imports & {'_cr12_lifecycle_host', 'torch', 'isaaclab', 'omni', 'carb'})
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        popen = [n for n in calls if ast.unparse(n.func) == 'subprocess.Popen']
        self.assertEqual(len(popen), 1)
        self.assertEqual(next(k.value.value for k in popen[0].keywords if k.arg == 'creationflags'), 4)
        self.assertNotEqual(s.OUTPUT, ROOT/'logs/scan_assignment/20261012_cr12_carrier_target_capability')


if __name__ == '__main__':
    unittest.main(verbosity=2)

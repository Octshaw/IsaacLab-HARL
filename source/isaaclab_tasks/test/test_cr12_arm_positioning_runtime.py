"""Short production callback/adapter integration, explicit SYNTHETIC prefix.

The 1023-row prefix counters are fixture assumptions, not replayed physics.
The real c0 continuation, native-shaped NumPy ports, integrator and next active
callback are exercised. No App or installed native code is imported.
"""
from __future__ import annotations
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'scripts/environments'), str(Path(__file__).parent)]
from test_cr12_arm_positioning_adapter import adapter_fixture, context, next_sample
from test_cr12_root_body_twist_reread_runtime import fragment
import _cr12_pose_control as pc
import _cr12_arm_positioning_profile as profile
import _cr12_task_station_planar_contract as planar
import _cr12_acceleration_diagnostic_contract as acceleration
from _cr12_task_station_planar_runtime import TaskStationPlanarRuntime
from _cr12_arm_positioning_runtime import ArmPositioningRuntime
from _cr12_identifiable_translation_runtime import TranslationGuardWriter
from _cr12_runtime_support import _check_geometry
from _cr12_carrier_reference_runtime import ReferenceFailure
from _cr12_task_station_planar_handoff import digest


class IntegratedFixture:
    def __init__(self):
        self.f, sample, kw = adapter_fixture()
        a = self.f.adapter
        r = ArmPositioningRuntime.__new__(ArmPositioningRuntime)
        r.__dict__.update(fragment(row=1023).__dict__)
        self.runtime = r
        r.contract = profile
        r.arm_profile = profile
        r._arm_positioning_profile = True
        r._reread_profile = r._sleep_profile = r._sleep_off_profile = False
        r._parking_observation_profile = r._diagnostic_profile = True
        r.arm_phase = 'PASSIVE_PREFIX'
        r.arm_baseline = None
        r.arm_attempted = r.arm_complete = r.arm_durable = r.arm_partial = 0
        r.arm_prefix_runtime = r.arm_prefix_ref = r.arm_transfer = None
        r.arm_last_feedback = r.arm_last_transaction = r.arm_last_source_ref = None
        r.arm_last_error = None; r.arm_positioned = False
        r.fixture_attempt_id = 'SYNTHETIC_ONLY'
        r.sample_limit = 1987
        r.backend = a
        r.preplay_composed_snapshot = copy.deepcopy(a.source_snapshot)
        a.drive_target_samples.count = 1024  # c0 capture belongs to the callback below.
        r.sample = sample
        r.request = r._request_frozen = copy.deepcopy(kw['request'])
        r._post = sample['clock'][0]
        r.clock = lambda: copy.deepcopy(context(self.f)['clock'])
        r._capture_context = lambda: context(self.f)
        r._seq_owner = copy.deepcopy(context(self.f)['owner'])
        r._guard = self.f.guard
        r._read = lambda reason: dict(clock=r.clock())
        r._sealed_post = r._stop_intent_evidence = None
        r._durable_samples = r._complete_samples = 1024
        r._partial_samples = 0
        r._first_sample_clock = [1, planar.H]
        r._last_sample_clock = [1024, 1024*planar.H]
        r._source_valid_count = r._original_pair_count = 1024
        r._admission = dict(passed=True)
        r.source_calls = dict(target=0)
        r._static_refs = {'task_station_planar_admission':dict(event='task_station_planar_admission',journal_sequence=1)}
        r._initial_post = 2
        r.initialization_boundary_reached = True
        r.central_rows_passed = 4
        r.target_exceptions = 0
        r.holds = 119
        r._previous_native_ref = dict(event='mounted_native_sample',journal_sequence=1,clock=[1024,1024*planar.H])
        r._current_native_ref = None
        r._acceleration_accumulator = acceleration.AccelerationAccumulator('SYNTHETIC_ONLY',profile=profile.CANDIDATE)
        r._last_acceleration_result = r._first_model_deviation = r._acceleration_first_ref = None
        r._acceleration_interval_ref = None
        r._acceleration_durable_intervals = 0
        r.parking = dict(passed=False,count=0,attempted_count=121,observed_count=121,
            observed_complete=True,first_hard_failure=None,first_failure={'speed':'SYNTHETIC_PARK_NOT_ESTABLISHED'},
            status='NOT_ESTABLISHED')
        r._last_target = dict(target_index=902,consumed=True,returned=True)
        r.handoff = dict(status='READONLY_ANALYSIS_EXPORTED',snapshot_ref={'event':'SYNTHETIC_PREFIX_ORACLE'},
            preview_status='CPU_PREVIEW_ACCEPTED')
        r._previous_valid = copy.deepcopy(sample)
        r._previous_valid['clock'] = [1024,1024*planar.H]
        origin = planar.mobile.se2_pose(0.,0.,.053,0.)
        r.baseline = copy.deepcopy(sample)
        r.baseline.update(clock=[2,2*planar.H],root_pose=origin.copy(),
            body_poses=a.model.forward(sample['q'],origin))
        r.baseline['carrier']['pose'] = origin.copy()
        r.baseline['carrier']['pose_xyzw'] = np.array([0.,0.,.053,0.,0.,0.,1.], dtype=np.float32).astype(np.float64)
        r.baseline['carrier']['pose'] = planar._xyzw(r.baseline['carrier']['pose_xyzw'])
        r.baseline['carrier']['clock'] = r.baseline['clock']
        r.plan = planar.compile_trajectory(r.baseline)
        r.stop_baseline = copy.deepcopy(sample); r.stop_baseline['clock'] = [905,905*planar.H]
        a.provider._captured_sample = sample
        r.writer = TranslationGuardWriter(a.provider)
        r.writer.last = copy.deepcopy(r._previous_valid)
        a.provider._captured_sample = sample
        # Restore real callback guards/receipt paths overridden by the short
        # legacy fragment. Only unexecuted prefix coverage is synthetic.
        for name in ('_acceleration_scope','_receipt','_forbidden_writes_zero','_mounted_checks'):
            r.__dict__.pop(name,None)
        r._record_parking = lambda actual,evidence,row:evidence.update(parking=copy.deepcopy(r.parking))
        r._readonly_export = lambda actual,evidence:evidence.update(handoff=copy.deepcopy(r.handoff))
        self.boxes = [dict(body=name,path='/SYNTHETIC/'+name,
            local_bbox_min=[-.001,-.001,-.001],local_bbox_max=[.001,.001,.001]) for name in pc.BODY_NAMES]
        def geometry(actual, **kwargs):
            minimum = _check_geometry(self.boxes,actual['body_poses'],.0001)
            return dict(status='PASS',minimum_arm_z=minimum,evidence='SYNTHETIC_BOX_GEOMETRY',
                execution_phase=kwargs.get('execution_phase','PASSIVE'))
        r.geometry_check = geometry
        def prediction(actual,qcmd):
            rows=[]
            for label,poses in a.model.sanity_samples(actual['q'],qcmd,actual['body_poses']['agv']):
                projected=copy.deepcopy(actual);projected['body_poses']=poses
                rows.append(dict(label=label,**geometry(projected,execution_phase='ARM_POSITIONING')))
            return dict(status='PASS',samples=rows,evidence='SYNTHETIC_BOX_GEOMETRY_ACTUAL_FK_FUNCTION')
        r.predicted_geometry_check = prediction
        r.rows=[];r.saved=[];r.trace=[];r._raw_prefix={'last_sequence':100}
        def emit(row):
            r._raw_prefix['last_sequence']+=1
            row=copy.deepcopy(row);row['journal_sequence']=r._raw_prefix['last_sequence'];r.rows.append(row)
            if row['event']=='mounted_native_sample':
                r._current_native_ref=dict(event='mounted_native_sample',journal_sequence=row['journal_sequence'],clock=list(row['sample']['clock']))
        r.emit=emit
        a.record=emit
        def prefix_record(evidence):
            r.saved.append(copy.deepcopy(evidence));emit(dict(event='mounted_drive_evidence_sample',evidence=evidence))
            r._durable_samples+=1;r._complete_samples+=int(evidence['status']=='COMPLETE')
            r.trace.append('prefix_source_durable')
        r._sample_record=prefix_record
        r._sample_backend_summary=lambda:a.summary(compact=True)
        r.physics_counts=lambda:dict(initialization_completed=2,measurement_completed=r.protocol_callback_attempts-2,
            drain_completed=0,total_completed=r.protocol_callback_attempts)
        r._latch_stop_intent=lambda why:(setattr(r,'_stop_intent_evidence',{'reason':why}),r.trace.append('stop'))
        r.seal=lambda:r.trace.append('seal')
        r._endpoint=lambda *args:dict(evidence='SYNTHETIC_ENDPOINT')

    def c0(self):
        r=self.runtime
        # The untouched source/guard code is used, while the unexecuted route
        # counters and its snapshot are explicit prefix fixture assumptions.
        with patch.object(TaskStationPlanarRuntime,'summary',return_value={
                'status':'SYNTHETIC_COMPLETE_PREFIX','actual_arm_enable':False,
                'control_authority':'NONE','controller_generation':0}), \
                patch.object(planar,'response_metrics',return_value={'passed':True}), \
                patch.object(planar,'endpoint_metrics',return_value={'passed':True}):
            r.callback(None,planar.H,None)

    def advance(self):
        sample=next_sample(self.f)
        self.f.adapter.provider._captured_sample=sample
        self.runtime._seq_owner=copy.deepcopy(context(self.f)['owner'])
        self.runtime._post=sample['clock'][0]
        self.runtime.callback(None,planar.H,None)
        return sample


class ArmPositioningRuntimeTests(unittest.TestCase):
    def test_c0_persistent_transfer_first_pair_next_real_callback_and_second_pair(self):
        f=IntegratedFixture();r=f.runtime;before=digest(r.sample)
        f.c0()
        self.assertEqual(r.arm_phase,'ARM_POSITIONING')
        self.assertEqual(r.backend.arm_session.controller.generation,1)
        self.assertEqual(r.backend.controller.generation,0)
        self.assertEqual(digest(r.sample),before)
        self.assertNotIn('seal',r.trace);self.assertNotIn('stop',r.trace)
        events=[x['event'] for x in r.rows]
        self.assertLess(events.index('mounted_drive_evidence_sample'),events.index('arm_positioning_prefix_complete'))
        self.assertLess(events.index('arm_positioning_prefix_complete'),events.index('arm_positioning_intent'))
        controller=r.backend.arm_session.controller
        f.advance()
        self.assertIs(r.backend.arm_session.controller,controller)
        self.assertEqual(controller.generation,2)
        self.assertEqual(r.arm_complete,1)
        row=next(x['evidence'] for x in r.rows if x['event']=='arm_positioning_sample')
        self.assertEqual(row['source_receipt']['controller_generation'],1)
        self.assertEqual(row['drive_targets']['comparison']['command_id'],1)
        self.assertEqual(row['feedback']['command_id'],1)
        self.assertEqual(row['acceleration_interval_ref']['row'],1024)
        self.assertEqual(row['original_motion']['same_point_pair'],row['response']['pair'])
        self.assertFalse(r.arm_positioned)
        self.assertEqual(r.backend.arm_counts['position']['attempted'],2)
        self.assertFalse(any(x in sys.modules for x in ('torch','omni.kit','isaacsim')))

    def test_next_contact_failure_keeps_first_pending_and_never_submits_again(self):
        f=IntegratedFixture();r=f.runtime;f.c0()
        f.f.contact_views[0].forces[0,0,0]=.101
        with self.assertRaises(Exception):f.advance()
        self.assertEqual(r.arm_phase,'FAILED')
        self.assertEqual(r.backend.arm_session.controller.generation,1)
        self.assertIsNotNone(r.backend.arm_session.pending)
        self.assertEqual(r.backend.arm_counts['position']['attempted'],1)
        row=next(x['evidence'] for x in r.rows if x['event']=='arm_positioning_sample')
        self.assertEqual(row['status'],'PARTIAL');self.assertIsNone(row['source_receipt'])
        self.assertIsNone(row['acceleration_interval_ref'])
        diagnostic=r._acceleration_accumulator.summary()
        self.assertEqual(diagnostic['unknown_interval_count'],1)
        self.assertEqual(diagnostic['last_unknown']['row'],1024)
        # An earlier source exception has no packet/decision to persist; its
        # original error still survives and the interval remains UNKNOWN.
        f=IntegratedFixture();r=f.runtime;f.c0()
        r._read=lambda reason:(_ for _ in ()).throw(RuntimeError('SYNTHETIC original source error'))
        with self.assertRaisesRegex(RuntimeError,'SYNTHETIC original source error'):f.advance()
        self.assertEqual(r.arm_last_error['message'],'SYNTHETIC original source error')
        self.assertEqual(r._acceleration_accumulator.summary()['last_unknown']['row'],1024)
        self.assertEqual(r.backend.arm_counts['position']['attempted'],1)

    def test_geometry_admission_failure_does_not_write_first_command(self):
        f=IntegratedFixture();r=f.runtime
        r.predicted_geometry_check=lambda *args:dict(status='NOT_ESTABLISHED',reason='SYNTHETIC_GEOMETRY')
        with self.assertRaises(ReferenceFailure):f.c0()
        self.assertEqual(r.backend.arm_counts['position']['attempted'],0)
        self.assertEqual(r.backend.arm_session.controller.generation,0)
        self.assertIsNotNone(r.backend.arm_session.failure)
        self.assertEqual(r.saved[0]['controller']['generation'],0)

    def test_terminal_feedback_never_sends_command_961(self):
        f=IntegratedFixture();r=f.runtime;f.c0();session=r.backend.arm_session
        # One final callback only; previous 959 commits/feedback are explicit
        # synthetic bookkeeping. Original final PoseMonitor timeout runs here.
        self.fast_forward(f,960)
        with self.assertRaisesRegex(Exception,'stable arrival window|960'):
            f.advance()
        self.assertEqual(r.backend.arm_counts['position']['attempted'],1)
        self.assertEqual(r.backend.arm_session.controller.generation,960)
        self.assertEqual(r.arm_phase,'FAILED')
        row=[x['evidence'] for x in r.rows if x['event']=='arm_positioning_sample'][-1]
        self.assertEqual(row['relative_row'],1983)
        self.assertEqual(row['status'],'COMPLETE')
        self.assertEqual(row['source_receipt']['controller_generation'],960)
        self.assertEqual(row['feedback']['command_id'],960)
        self.assertEqual(row['feedback']['monitor']['status'],'FAIL')

    def test_original_monitor_positioned_stops_and_seals_without_next_command(self):
        f=IntegratedFixture();r=f.runtime;f.c0();session=r.backend.arm_session
        # This final boundary uses original FK/provider/guards/PoseMonitor.
        # The preceding 599 ticks and 120 stable observations are SYNTHETIC.
        self.fast_forward(f,600)
        f.f.fx.q=np.radians(planar.GOAL_Q_DEG)
        session.monitor.stable_count=120
        session.monitor.stable_start=4.
        f.advance()
        self.assertEqual(session.monitor.last_sample['status'],'POSE_REACHED')
        self.assertEqual(session.monitor.last_sample['stable_count'],121)
        self.assertEqual(r.arm_phase,'POSITIONED')
        self.assertTrue(r.arm_positioned);self.assertTrue(session.positioned)
        self.assertIsNone(session.pending)
        self.assertEqual(r.backend.arm_counts['position']['attempted'],1)
        self.assertEqual(r.trace[-2:],['stop','seal'])
        terminal=[x for x in r.rows if x['event']=='arm_positioning_terminal'][-1]
        self.assertEqual(terminal['physical_stop'],'STOP_UNCONFIRMED')

    @staticmethod
    def fast_forward(f,n):
        r=f.runtime;session=r.backend.arm_session
        session.commits=n;session.feedback_count=n-1
        session.controller.generation=n
        from _cr12_arm_positioning_session import controller_state
        session.expected_controller=controller_state(session.controller)
        session.pending['command_id']=n;session.last_committed['command_id']=n
        session.last_committed['generation']=n
        session.monitor.last_step=n-1
        session.monitor.stable_count=0
        r.protocol_callback_attempts=r.arm_baseline[0]+n-1
        r._previous_valid=copy.deepcopy(r.sample)
        r._previous_valid['clock']=[r.arm_baseline[0]+n-1,(r.arm_baseline[0]+n-1)*planar.H]
        r.writer.last=copy.deepcopy(r._previous_valid)
        ArmPositioningRuntimeTests.filler_clock(f,r.arm_baseline[0]+n-1)
        r._previous_native_ref=dict(event='mounted_native_sample',journal_sequence=1000,clock=r._previous_valid['clock'])
        r._raw_prefix['last_sequence']=1000
        r.backend.contact_samples.latest['clock']=list(r._previous_valid['clock'])
        r.backend.drive_target_samples.count=r.arm_baseline[0]+n-1

    @staticmethod
    def filler_clock(f,completed):
        f.f.fx.tick=completed;f.f.fx.time=completed*planar.H

    def test_old_profile_endpoint_has_no_continuation_and_original_limit(self):
        old=fragment(row=1023)
        self.assertFalse(old._continues_after_prefix())
        self.assertEqual(old._measurement_limit(),1023)
        self.assertEqual(planar.MEASUREMENT_COUNT,1023)


if __name__=='__main__':unittest.main(verbosity=2)

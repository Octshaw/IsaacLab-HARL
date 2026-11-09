"""Formal CPU ports around real production handoff/owner/main/seal code.

All native, physics-counter and image inputs are explicitly SYNTHETIC. This
module never starts an App or reads an earlier attempt journal. Production
handshake predicates, owner acquire/release, fail/seal and reviewer code are
not replaced. No dated repro, candidate runtime or alternate state machine is imported.
"""
from __future__ import annotations
import copy
from pathlib import Path
import os
import sys
import tempfile
import threading
import time
from unittest.mock import patch
from types import SimpleNamespace,MethodType
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'scripts/environments'),str(Path(__file__).parent)]
ARTIFACT_ROOT=Path(os.environ.get('CR12_CPU_ARTIFACT_ROOT',tempfile.gettempdir()))
ARTIFACT_ROOT.mkdir(parents=True,exist_ok=True)

from test_cr12_multi_robot_handoff import HandoffFixture
from test_cr12_shared_speed_margin_runtime import EntryCpuFixture
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_multi_robot_handoff import advance_original_outer_update
from _cr12_compact_evidence import TrackedDurableJournal
from _cr12_multi_robot_stream import review_stream
from run_cr12_carrier_transfer import _write_runtime_evidence
import _cr12_shared_speed_margin_profile as profile
import _cr12_pose_control as pc
from _cr12_mobile_base import se2_pose
from test_cr12_multi_robot_dispatcher import SyntheticCompletedSession
import supervise_cr12_carrier_poisson_reference as supervision
import run_cr12_carrier_poisson_reference as entry_shared
from _cr12_compact_closeout_io import CompactRecorder


def administrative_packet(*,started=0.,issued=100.,prior=0.):
    """Actual supervisor builder with original limits; no attempt is created."""
    group='logs/scan_assignment/20261105_cr12_handoff_closeout_recovery'
    frozen=dict(candidate=profile.CANDIDATE,closeout_contract='failed_closeout_v1',attempt_index=1,
        run_group={'output_relative_path':group},limits=profile.limits(),
        execution_conditions=profile.execution_conditions(),diagnostic_environment={})
    packet=supervision.build_failed_closeout_administrative_budget(frozen,started=started,
        prior_cumulative_s=prior,cumulative_limit_s=13000.,issued_at_s=issued,
        attempt=ROOT/group/'attempt_01')
    return frozen,packet


def configure_fixture(fixture,clock,*,earlier_closing=None):
    fixture.clock=clock;fixture.runtime._now=clock
    frozen,packet=administrative_packet(issued=clock())
    packet['earlier_closing_started_s']=earlier_closing
    fixture.administrative_packet=copy.deepcopy(packet)
    fixture.runtime.configure_failed_closeout(packet)
    def wait(seconds):
        threading.Event().wait(.001)
        clock.advance(seconds)
    install_wait_port(fixture.runtime.current_boundary_handoff,wait)
    return frozen,packet


def install_wait_port(gate,call):
    """Synthetic wait keeps Condition.wait's unlock/relock ownership semantics."""
    def wait(seconds):
        gate.condition.release()
        try:return call(seconds)
        finally:gate.condition.acquire()
    gate.condition.wait=wait


def cleanup_through_original_entry(fixture,clock,*,observe_stopped=True):
    """Run original main close_reference with synthetic timeline/App device IO."""
    runtime=fixture.runtime;calls=[]
    recorder=CompactRecorder(runtime.output_dir,'SYNTHETIC_CPU_ONLY')
    recorder.result.update(candidate=profile.CANDIDATE,limits=profile.limits(),
        closeout_contract='failed_closeout_v1',classification=profile.PARTIAL)
    stopped=threading.Event()
    resources=dict(runtime=runtime,stopped=stopped,played=True,entry_update_active=False,
        stopped_callback_active=False)
    def stop():
        calls.append('timeline.stop')
        if observe_stopped:
            resources['stopped_callback_active']=True
            resources['stopped_callback_thread_id']=threading.get_ident()
            runtime.observe_stopped();stopped.set()
            resources['stopped_callback_active']=False
            resources['stopped_callback_python_return_at_s']=clock()
            recorder.result['simulation_stopped_event_observed']=True
    resources['timeline']=SimpleNamespace(stop=stop)
    def update():calls.append('app.update');raise AssertionError('Failure closeout must not update')
    app=SimpleNamespace(update=update,close=lambda:calls.append('app.close'))
    fake_time=SimpleNamespace(monotonic=clock,time=time.time,get_clock_info=time.get_clock_info)
    with patch.object(entry_shared,'time',fake_time):
        entry_shared.close_reference(recorder,resources,app,lambda *a,**k:None)
    return dict(calls=calls,result=recorder.result,resources=resources)


class ControlledPorts:
    """Explicit after-append barriers and a real production persistence seam."""
    def install_persistence(self):
        self.observer=None;self.marks=[];self.worker_errors=[];self.threads=[]
        recorder=SimpleNamespace(mark=lambda *a,**k:self.marks.append((a,k)))
        def write(row):
            receipt=_write_runtime_evidence(row,journal=self.journal,compact=True,
                multi_robot=True,output_dir=self.runtime.output_dir,recorder=recorder)
            copied=copy.deepcopy(row)
            if isinstance(receipt,dict) and receipt.get('schema')=='cr12_atomic_probe_seal_receipt_v1':
                copied['probe']=copy.deepcopy(receipt['sealed_probe'])
            self.rows.append(copied)
            if self.observer is not None:self.observer(copied)
            return receipt
        self.runtime._journal=write

    def worker(self,call):
        def invoke():
            try:call()
            except BaseException as error:self.worker_errors.append(error)
        thread=threading.Thread(target=invoke,name='SYNTHETIC_controlled_callback')
        self.threads.append(thread);thread.start();return thread

    def join(self):
        for thread in self.threads:
            thread.join(5)
            if thread.is_alive():raise AssertionError('Synthetic fixture worker did not terminate')
        if self.worker_errors:raise AssertionError(repr(self.worker_errors))

    def callback(self):
        self.demo._on_physics_step(profile.H)

    def advance(self,update=None,*,stop=None):
        self.apps+=1
        def normal():self.native_boundary();self.callback()
        result=advance_original_outer_update(SimpleNamespace(update=normal if update is None else update),
            self.runtime,self.apps,stop=stop)
        if self.runtime.bridge is not None:self.business.bridge=self.runtime.bridge
        return result

    def transport_review(self):
        """Fresh fixture file only; transport integrity is not business PASS."""
        return review_stream(self.journal.path,identity=self.journal.identity,sinks=[])

    def observed_state(self):
        r=self.runtime
        return dict(scope='SYNTHETIC_CPU_NOT_NATIVE',clock=r.clock(),first_failure=copy.deepcopy(r.first_failure),
            entries=r._seq_entries,exits=r._seq_exits,last_exit=r._seq_last_exit,
            owner_absent=r._seq_owner is None,owner_lock_locked=r._seq_lock.locked(),busy=r._legacy_busy,
            permit=r.current_boundary_handoff.permit,
            counts=None if r.bridge is None else copy.deepcopy(r.bridge.counts),
            carrier_attempts=[s.carrier_attempts for s in r.slots],
            carrier_returns=[s.carrier_returns for s in r.slots],
            joint=[None if s.session is None else dict(phase=s.session.phase,
                commits=getattr(s.session,'commits',None),feedback=getattr(s.session,'feedback_count',None),
                pending=copy.deepcopy(s.session.pending)) for s in r.slots],
            artifacts=len(r.artifacts),stop_calls=len(self.stops),raw_prefix=self.journal.snapshot_prefix())


class SharedHandoffFixture(ControlledPorts,EntryCpuFixture):
    """Frozen shared v2 initial scene; real runtime with NumPy/Camera IO ports."""
    def __init__(self,output_dir=None,*,runtime_class=MultiRobotRuntime):
        if output_dir is None:output_dir=tempfile.mkdtemp(prefix='formal_closeout_',dir=ARTIFACT_ROOT)
        output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
        actual=TrackedDurableJournal(output_dir/'synthetic_trace.jsonl',identity=dict(
            scope='SYNTHETIC_HANDOFF_CLOSEOUT_CPU',profile=profile.CANDIDATE))
        self.stops=[]
        def factory(**kwargs):
            kwargs.update(output_dir=output_dir,evidence_prefix=actual.snapshot_prefix,
                stop_intent=lambda *a,**k:None,lifecycle_mark=lambda *a,**k:None,
                candidate_contract=profile)
            return runtime_class(**kwargs)
        super().__init__(factory,{'journal':actual})
        # RuntimeFixture owns an unused empty journal for its old constructor
        # seam; all shared events already used the explicitly supplied writer.
        self.journal.close();self.journal=actual
        self.install_persistence()

    native_boundary=HandoffFixture.native_boundary

    def close(self):
        self.join()
        super().close()


# All closeout tests use the exact opted-in shared v2 production runtime.
# Old partition behavior is tested separately, never force-enabled here.
FormalHandoffFixture=SharedHandoffFixture


class DeclaredCompletionSession(SyntheticCompletedSession):
    """Explicit physical-completion/control input, not a numerical controller."""
    def __init__(self,clock,robot):
        super().__init__(clock)
        self.command_limit=profile.JOINT_LIMITS[robot]
        self.idle_reference_digest='SYNTHETIC_COMPLETION_ONLY_IDLE_REFERENCE'
        self.last_feedback=dict(evidence='SYNTHETIC_PHYSICAL_COMPLETION_INPUT',clock=list(clock))
    def stop(self,error=None):self.phase='STOPPED'


class SharedCompletionPorts:
    """Short real main/D12/Camera/C chain with declared completion/control IO.

    This port deliberately omits route dynamics and joint-command evolution.
    It does not claim their counts or numerical PASS. It never mocks owner,
    fail/seal, handoff predicates, authority, receipt/custody or reviewer rules.
    """
    def __init__(self,fixture):
        self.f=fixture;self.r=fixture.runtime;self.dispatches=[]
        self.completing=();self.actions=None;self.after_event=None
        r=self.r
        if getattr(fixture,'clock',None) is not None:
            fixture.clock.bind(fixture.business)
        def dispatch(owner):
            owner._guard()
            for slot in owner.slots:
                if slot.binding is None:owner.bridge.require_idle(slot.robot,owner._post)
                else:
                    owner.bridge.require_task_write(slot.robot,slot.binding,owner._post)
                    if slot.phase=='CLAIMED':
                        slot.phase='ROUTE'
                        if slot.session is not None:slot.session.phase='TRANSPORT_JOINT_HOLD'
            self.dispatches.append(dict(clock=owner.clock(),phases=[s.phase for s in owner.slots]))
        def boundary(owner,demo,dt,unused):
            owner._guard();owner._current=dict(clock=owner.clock())
            for slot in owner.slots:
                slot.sample=copy.deepcopy(slot.sample);slot.sample['clock']=list(owner.native_clock())
                slot.sample['carrier']['clock']=list(owner.native_clock())
                slot.source_ref=dict(event='SYNTHETIC_COMPLETION_BOUNDARY',robot_id=slot.robot,
                    physics_step=owner._post,clock=list(owner.native_clock()))
                slot.source_valid=True
                if slot.session is not None:slot.session.last_hold=dict(passed=True,clock=list(owner.native_clock()))
            owner.event('m2_source_boundary',clock=list(owner.native_clock()),
                scope='SYNTHETIC_COMPLETION_PORT_NOT_NUMERIC_SOURCE_REVIEW',
                samples=[dict(robot_id=s.robot,clock=list(s.sample['clock'])) for s in owner.slots])
            owner.bridge.observe_interval(*owner.native_clock(),{s.robot:s.source_ref for s in owner.slots})
            owner._waiting_main=owner.bridge.block_ready
        r._dispatch=MethodType(dispatch,r);r.callback=MethodType(boundary,r)
        fixture.observer=self.observe

    def observe(self,row):
        r=self.r
        if row['event']=='m2_main_service_enter' and self.actions is not None:
            action=self.actions;self.actions=None;action()
        if row['event']=='m2_callback_released' and r.bridge.block_ready:
            for robot in self.completing:
                slot=r.slots[robot]
                slot.adapter.arm_session=DeclaredCompletionSession(slot.sample['clock'],robot)
                slot.camera_off=True;slot.was_positioned=False
                station=r.scenario.station(robot,slot.binding.task_id);pose=se2_pose(*station)
                slot.sample['body_poses']['agv']=pose.copy();slot.sample['carrier']['pose']=pose.copy()
                slot.sample['carrier']['pose_xyzw']=np.r_[pose[:3,3],
                    [0,0,np.sin(station[2]/2),np.cos(station[2]/2)]].astype(np.float32).astype(float)
            self.completing=()
        if self.after_event is not None:self.after_event(row)

    def block(self,completed=(),actions=None):
        self.completing=tuple(completed);self.actions=actions
        target=self.r.bridge.counts['blocks_completed']+1
        while self.r.bridge.counts['blocks_completed']<target:
            okay=self.f.advance()
            if self.r.first_failure is not None:raise AssertionError(self.r.first_failure)
            if not okay and not self.r._complete:raise AssertionError('No continuation without terminal/failure')
        return self.r.bridge.counts['completion_count']

    def three_completions(self):
        x=self.f.business
        if getattr(self.f,'clock',None) is None:self.r._now=lambda:x.wall
        self.block((1,),lambda:(x.start_capture((0,1)),x.data_off((1,))))
        self.block((0,),lambda:(x.start_capture((1,)),x.data_off((0,))))
        self.block((1,),lambda:x.data_off((1,)))
        return self.r.bridge.counts['completion_count']

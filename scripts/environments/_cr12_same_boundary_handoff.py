"""One real serial control scope after C0; never a synthetic legacy callback."""
from __future__ import annotations
from contextlib import contextmanager
import copy
import threading
import time
from _cr12_carrier_reference_runtime import ReferenceFailure

def require(value,message):
    if not value:raise ReferenceFailure('SAME_BOUNDARY_HANDOFF_REJECTED',message)

@contextmanager
def same_boundary_handoff(runtime,*,stamp,binding):
    r=runtime
    require(getattr(r.arm_profile,'TWO_TASK_CONTINUATION',False),'Explicit N2 profile required')
    require(threading.get_ident()==r._camera_main_thread,'Handoff must run on original main thread')
    require(r.lifecycle_bridge.binding is binding and not r.lifecycle_write_closed,
        'Current admitted binding1 write permission required')
    r.lifecycle_bridge.require_task_write(stamp['post_count'])
    require(getattr(r,'_handoff_scope_count',0)==0,'Only one task0 to task1 handoff is authorized')
    require(r._seq_lock.acquire(blocking=False),'Original serial owner is still active')
    owner=None;error=None
    try:
        require(r._seq_owner is None and not r._legacy_busy and not r._seq_stop.is_set()
            and not r._target_closed and r.first_failure is None,'Serial owner or failure gate is not idle')
        require(r.clock()==stamp and stamp['phase']=='OUTSIDE_STEP' and stamp['pending']==0
            and stamp['pre_count']==stamp['post_count'],'Handoff left the verified native boundary')
        require(r._seq_entries==r._seq_exits==r._seq_last_exit==stamp['post_count'],
            'Original callback has not durably exited at current boundary')
        require(r.backend.arm_session.pending is None,'Old joint command is still pending')
        r._handoff_scope_count=1
        owner=dict(r._stamp(),owner_token=1_000_000_001,accepted_sequence=stamp['post_count'],
            scope_kind='SAME_BOUNDARY_HANDOFF',handoff_serial=1,
            previous_exit_sequence=r._seq_last_exit,original_callback_exited=True,
            previous_owner_released=True,nonblocking_acquire=True,
            binding=binding.summary(),callback_dt_s=None)
        r._seq_owner=owner
        r._legacy_busy=True
        r._seq_control_owner=threading.get_ident()
        r._camera_owner_idle.clear()
        r._guard()
        before=dict(clock=copy.deepcopy(stamp),view=r._view_ids(),
            callbacks=r.protocol_callback_attempts,sources=r._source_valid_count,
            target_attempts=r.target_attempts,joint_transactions=r.backend.arm_transactions,
            controller_generation=r.backend.arm_session.controller.generation,
            physics=copy.deepcopy(r.physics_counts()))
        r._lifecycle_event('same_boundary_owner_enter',owner=owner,before=before,
            new_control_scope=True,legacy_callback=False,source_reacquisition=False)
        yield owner
        r._guard()
        require(r.clock()==stamp and r.physics_counts()==before['physics'],
            'Native clock advanced during handoff')
        require(r.protocol_callback_attempts==before['callbacks'] and r._source_valid_count==before['sources'],
            'Handoff must not dispatch a callback or duplicate a source')
        require(r.target_attempts==before['target_attempts']+1
            and r.backend.arm_transactions==before['joint_transactions']+1
            and r.backend.arm_session.controller.generation==before['controller_generation']+1,
            'One joint transaction then one carrier target required')
    except BaseException as exc:
        error=exc
        raise
    finally:
        try:
            if owner is not None:
                r._lifecycle_event('same_boundary_owner_exit',owner=owner,
                    current_clock=r.clock(),view_identity=r._view_ids(),
                    valid_owner=r._seq_owner is owner,legacy_callback=False,
                    physics_unchanged=r.clock()==stamp,error=None if error is None else str(error),
                    controller_generation=r.backend.arm_session.controller.generation,
                    joint_pending=copy.deepcopy(r.backend.arm_session.pending),
                    release_pending=True,monotonic_ns=time.perf_counter_ns())
        finally:
            if owner is not None:
                r._seq_owner=None;r._legacy_busy=False;r._seq_control_owner=None
                r._camera_owner_idle.set()
            r._seq_lock.release()
            r._flush_stop()

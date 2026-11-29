"""Opt-in compact result persistence and audited immediate-App-exit cleanup."""
from __future__ import annotations
import json
import math
import os
from pathlib import Path
import threading
import time

import run_cr12_carrier_poisson_reference as shared


def atomic_compact_json(path, value):
    """Same flush/fsync/replace contract, with no whitespace or lossy conversion."""
    path=Path(path);temporary=path.with_suffix(path.suffix+'.tmp')
    data=json.dumps(shared.recording.detached(value),ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
    with temporary.open('w',encoding='utf-8',newline='\n') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    try:
        os.replace(temporary,path)
    except PermissionError as error:
        # A Windows reader can briefly deny delete sharing. Retry the already
        # fsynced file once; a persistent denial remains the original failure path.
        if getattr(error,'winerror',None) not in (5,32,33):
            raise
        time.sleep(.02)
        os.replace(temporary,path)
    return len(data.encode('utf-8'))


class CompactRecorder(shared.Recorder):
    compact_mode=True
    def __init__(self,output,case_id):
        self.save_count=0;self.save_seconds=0.;self.saved_bytes=0
        super().__init__(output,case_id)
        self.result['result_schema']='cr12_compact_closeout_result_v1'

    def mark(self,event,**fields):
        try:
            self.row(dict(event='closeout_timing',phase=event,monotonic_seconds=time.monotonic(),
                unix_seconds=time.time(),pid=os.getpid(),python_thread_id=threading.get_ident(),
                native_thread_id=threading.get_native_id(),**fields))
            return True
        except Exception as exc:
            # A broken evidence sink must not prevent the actual stop/close call.
            failure=dict(phase=event,type=type(exc).__name__,message=str(exc),status='EVIDENCE_SEAL_INCOMPLETE')
            self.result.setdefault('compact_recording_failures',[]).append(failure)
            self.result['output_complete']=False
            try:self.emit('compact_recording_failure',failure=failure)
            except Exception:pass
            return False

    def save(self):
        # No native calls and no runtime.summary() here. The caller owns the projection.
        with self.lock:
            start=time.monotonic();ordinal=self.save_count+1
            self.mark('result_write_begin',ordinal=ordinal)
            try:
                size=atomic_compact_json(self.path,self.result)
            except BaseException as exc:
                self.mark('result_write_exception',ordinal=ordinal,type=type(exc).__name__,message=str(exc))
                raise
            self.save_count=ordinal;self.save_seconds+=time.monotonic()-start;self.saved_bytes=size
            self.mark('result_write_return',ordinal=ordinal,file_bytes=size,duration_s=time.monotonic()-start)

    def note_stop_intent(self,reason,**fields):
        # Durable light marker starts the original external close timer. It does
        # not set the main-thread event; SequentialLegacy delivers that after exit.
        with self.lock:
            if (fields.get('closeout_contract') or self.result.get('closeout_contract'))=='failed_closeout_v1':
                marker,wall=time.monotonic(),time.time()
                failure_source=fields.get('failure_at_source_s')
                source=marker if failure_source is None else failure_source
                started=(self.result.get('failed_closeout_administrative_budget') or {}).get('supervisor_started_s')
                if (type(source) not in (int,float) or not math.isfinite(source) or source>marker
                        or started is not None and source<started):
                    raise ValueError('Failure source is not in the admitted monotonic administrative domain')
                supplied_origin=fields.get('closing_origin_s',source)
                if (type(supplied_origin) not in (int,float) or not math.isfinite(supplied_origin)
                        or supplied_origin>source or started is not None and supplied_origin<started):
                    raise ValueError('Original closing origin cannot renew or precede the owned attempt')
                previous=self.result.get('first_stop_request_monotonic_seconds')
                origin=supplied_origin if previous is None else min(supplied_origin,previous)
                existing=self.result.get('failed_closeout_stop_intent') or {}
                if previous is not None and origin==previous and (
                        failure_source is None or existing.get('failure_at_source_s') is not None):return
                self.result['first_stop_request_monotonic_seconds']=origin
                self.result.setdefault('first_stop_request_unix_seconds',wall)
                evidence=dict(closeout_contract='failed_closeout_v1',failure_at_source_s=failure_source,
                    marker_at_s=marker,closing_origin_s=origin,source_to_marker_s=marker-source,
                    source_kind='NORMAL_STOP_INTENT' if failure_source is None else 'FIRST_FAILURE_SOURCE',
                    clock_domain='python.time.monotonic.system_wide',unix_time_scope='MARKER_OBSERVATION_ONLY')
                self.result['failed_closeout_stop_intent']=evidence
                self.mark('stop_intent',reason=str(reason),**dict(fields,**evidence))
                self.emit('execution_stop_requested',reason=str(reason),monotonic_seconds=origin,
                    unix_seconds=wall,**evidence)
                return
            if 'first_stop_request_monotonic_seconds' in self.result:return
            mono,wall=time.monotonic(),time.time()
            self.result['first_stop_request_monotonic_seconds']=mono
            self.result['first_stop_request_unix_seconds']=wall
            self.mark('stop_intent',reason=str(reason),**fields)
            self.emit('execution_stop_requested',reason=str(reason),monotonic_seconds=mono,unix_seconds=wall)


def private_source_shutdown(demo,runtime,manager,mark):
    """Audited AsyncDemoBase unsubscribe/tensor cleanup, without Fabric restoration.

    The installed method restores the *pre-demo* enabled flag after resource
    cleanup; it performs no additional disposal after that call. Only this new
    single-use profile omits that reusable-App state restoration, with Fabric
    already off and consumers stopped. Original profiles call the original method.
    """
    if getattr(runtime,'failed_closeout_enabled',False):
        qualification=runtime.cleanup_context_eligible(getattr(runtime,'_entry_cleanup_context',None))
        if qualification.get('eligible') is not True:
            raise RuntimeError('Private shutdown lacks actual main STOPPED context: '+repr(qualification))
    if (getattr(runtime,'compact_exit',False) is not True
            or not runtime._stopped or not runtime._target_closed
            or runtime._seq_owner is not None or runtime._seq_lock.locked() or runtime._legacy_busy):
        raise RuntimeError('Private exit requires STOPPED, closed targets and released sequential owner')
    if getattr(demo,'_compact_shutdown_called',False):raise RuntimeError('Duplicate source shutdown')
    if manager.is_extension_enabled('omni.physx.fabric'):
        raise RuntimeError('Fabric must remain off before private exit cleanup')
    demo._compact_shutdown_called=True
    mark('source_views_release_begin')
    demo._movingRB=demo.sim=None
    demo._timeline_sub=None;demo._physics_update_sub=None;demo._simulation_event_subscription=None
    mark('source_views_release_return',subscriptions_released=True)
    mark('tensor_restore_begin',previous_enabled=demo._tensorapi_was_enabled)
    returned=manager.set_extension_enabled_immediate('omni.physx.tensors',demo._tensorapi_was_enabled)
    effective=manager.is_extension_enabled('omni.physx.tensors')
    mark('tensor_restore_return',returned=returned,effective_enabled=effective)
    if effective != demo._tensorapi_was_enabled:raise RuntimeError('Tensor state restoration not effective')
    demo._tensor_api=None
    mark('fabric_restore_skipped',mode='IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF',
        previous_enabled=demo._fabric_was_enabled,current_enabled=False,
        original_on_shutdown_called=False,reason='pre-demo extension-state restoration only; no next scene')
    return dict(schema='cr12_private_source_exit_v1',status='RETURNED',subscriptions_released=True,
        source_views_released=True,tensor_restore_returned=True,tensor_api_released=True,
        fabric_restore='NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT',original_on_shutdown_called=False,
        mode='IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF',preconditions=dict(simulation_stopped=True,
            owner_absent=True,target_gate_closed=True,immediate_app_exit=True,fabric_enabled=False),
        evidence_seal_status='SAVED' if runtime.sealed_probe is not None else 'EVIDENCE_SEAL_INCOMPLETE')

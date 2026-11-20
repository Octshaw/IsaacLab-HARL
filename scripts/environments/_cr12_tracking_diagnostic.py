"""Explicit read-only boundary diagnostics; no simulation advance or control verdict.

Existing source/transaction target packets are backend getter copies. Optional
solver-projected effort is not isolated PD drive output; actuation effort is the
external effort input. No saturation or new execution acceptance is inferred.
"""
from pathlib import Path
import json
import time
import copy
import numpy as np

VERSION='joint_target_boundary_observation_v2'
WINDOW='controlled_tracking_4320_v1'
SELECTION='layout-b-m3n50-tracking-diagnostic-4320'
SOURCE='scripts/environments/_cr12_tracking_diagnostic.py'
TEST='source/isaaclab_tasks/test/test_cr12_tracking_diagnostic.py'

def enabled(scenario):return getattr(scenario,'observation_window',None)==WINDOW

def manifest():
    return dict(version=VERSION,robots=[0,1],optional_physics_window=[3800,4200],
        phases=['SOURCE_AFTER_ORIGINAL_TARGET_READS_BEFORE_FEEDBACK','PREPARED_NOT_COMMITTED',
            'POST_COMMIT_AFTER_ORIGINAL_TARGET_READBACK','ACTUAL_ARM_TAKEOVER'],
        targets='reuse original backend get_dof_position_targets/get_dof_velocity_targets packets',
        optional_getters=['get_dof_positions','get_dof_velocities','get_dof_actuation_forces','get_dof_projected_joint_forces'],
        effort_semantics='external actuation input; solver incoming joint force projected on DOF, not isolated drive torque',
        direct_drive_torque='NOT_AVAILABLE',saturation_flag='NOT_AVAILABLE',substeps='UNKNOWN',
        errors='diagnostic only; disable failed optional getter; original execution exceptions propagate',
        advance_calls=0,buffer_bytes=65536)

class TrackingDiagnostic:
    def __init__(self,path,run_id):
        self.path=Path(path);self.run_id=run_id;self.file=None;self.errors=[];self.disabled={}
        self.sequence=0;self.counts={};self.elapsed={};self.source_first=set();self.closed=False
        self.last_observed_clock=None;self.close_started=False;self.close_state=None
        try:
            self.file=self.path.open('x',encoding='utf8',buffering=65536)
            self._write(dict(phase='CONFIGURATION',run_id=run_id,manifest=manifest()))
        except Exception as error:self._error('open',error)

    def _error(self,operation,error):
        record=dict(operation=operation,type=type(error).__name__,message=str(error))
        if len(self.errors)<16:self.errors.append(record)
        if self.close_state is not None:self.close_state['errors'].append(record)

    def _write(self,row):
        if self.file is None or self.closed:return
        line=json.dumps(dict(schema=VERSION,sequence=self.sequence+1,**row),separators=(',',':'),allow_nan=False)+'\n'
        self.file.write(line);self.sequence+=1

    def owner_scope(self,runtime):
        """Describe the existing guarded owner; never acquire one for diagnostics."""
        try:
            runtime._guard()
            owner=runtime._seq_owner
            if not isinstance(owner,dict):return dict(kind='UNKNOWN',reason='NO_OWNER_CONTEXT')
            evidence={k:copy.deepcopy(owner[k]) for k in ('scope_kind','classification','owner_token',
                'accepted_sequence','clock','previous_exit_sequence','original_callback_exited',
                'nonblocking_acquire','previous_owner_released') if k in owner}
            if owner.get('scope_kind')=='SAME_BOUNDARY_HANDOFF' and owner.get('original_callback_exited') is True:
                kind='SAME_BOUNDARY_HANDOFF'
            elif (owner.get('scope_kind') is None and owner.get('classification') in
                    ('FIRST_CALLBACK','SAME_THREAD_SERIAL','THREAD_MIGRATED_SERIAL')
                    and owner.get('nonblocking_acquire') is True and owner.get('previous_owner_released') is True):
                kind='CALLBACK_OWNER'
            else:kind='UNKNOWN'
            return dict(kind=kind,evidence=evidence,source='existing_guarded_sequential_owner')
        except Exception as error:
            return dict(kind='UNKNOWN',reason=dict(type=type(error).__name__,message=str(error)))

    def observe(self,phase,runtime,slot,*,packet=None,command=None,transaction=None):
        """Only this added observer is isolated. Call outside original try/except."""
        if self.closed or self.file is None or slot.robot not in (0,1) or slot.session is None:return
        if slot.session.phase not in ('ARM_POSITIONING','POSITIONED','HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD','FINAL_FEEDBACK','STOPPED','REQUEST_COMPLETE'):return
        started=time.perf_counter()
        try:self._observe(phase,runtime,slot,packet=packet,command=command,transaction=transaction)
        except Exception as error:self._error(phase,error)
        elapsed=time.perf_counter()-started
        metric=self.elapsed.setdefault(phase,dict(count=0,total_s=0.,max_s=0.))
        metric['count']+=1;metric['total_s']+=elapsed;metric['max_s']=max(metric['max_s'],elapsed)

    def _observe(self,phase,runtime,slot,*,packet,command,transaction):
        session=slot.session;sample=slot.sample;step=sample['clock'][0]
        self.last_observed_clock=dict(value=list(sample['clock']),domain='native_physics_post_count_and_completed_time_s',
            source='existing_source_snapshot',source_ref=copy.deepcopy(slot.source_ref),phase=phase)
        scope=self.owner_scope(runtime)
        core=dict(phase=phase,robot_id=slot.robot,task_id=None if slot.binding is None else slot.binding.task_id,
            binding=None if slot.binding is None else slot.binding.summary(),request_ordinal=slot.requests_started,
            joint_names=['joint_'+str(i) for i in range(1,7)],joint_ids=list(slot.adapter.provider.joint_ids),
            source_clock=list(sample['clock']),source_ref=slot.source_ref,execution_phase=session.phase,
            controller_generation=session.controller.generation,owner_context=scope['kind'],owner_scope=scope,
            local_step=session.controller.generation-session.segment_start_command_id,
            source_q=np.asarray(sample['q']).tolist(),source_dq=np.asarray(sample['dq']).tolist(),
            last_committed=session.last_committed,
            journal_anchor={k:runtime._raw_prefix.get(k) for k in ('last_sequence','byte_end')},
            observed_at_s=time.monotonic(),sequential_observation_not_atomic=True)
        if phase=='SOURCE_AFTER_ORIGINAL_TARGET_READS_BEFORE_FEEDBACK':
            targets=(slot.source_evidence or {}).get('drive_targets') or {}
            core['source_target_readbacks']={k:None if targets.get(k) is None else
                {key:targets[k].get(key) for key in ('api','unit','packet','before_clock','after_clock')} for k in ('position','velocity')}
            # Retain existing contact values only. No new sensor or contact query.
            contacts=packet['contacts'][slot.robot] if packet is not None else None
            if contacts is not None and (3800<=step<=4200 or (phase,slot.robot) not in self.source_first):
                core['contacts']=dict(clock=contacts['clock'],source=contacts['source'],bodies={})
                for name,body in contacts['bodies'].items():
                    matrix=np.asarray(body['force_matrix'])[0]
                    core['contacts']['bodies'][name]=dict(net_forces=body['net_forces'],
                        filtered_pair_count=len(matrix),nonzero_filtered_pairs=[dict(target=body['identity']['filter_paths'][i],force=force.tolist())
                            for i,force in enumerate(matrix) if np.any(force!=0)])
        if command is not None:
            e=command['evidence'];p=command['proposal']
            core['candidate']=dict(command_id=e['command_id'],generation=e['generation'],q=np.asarray(p.q).tolist(),
                dq=np.asarray(p.dq).tolist(),committed=False,source_ref=e.get('source_ref'))
        if transaction is not None:
            core['transaction']={k:transaction[k] for k in ('command_id','generation_before','generation_after','committed','status','readbacks')}
            core['transaction']['owner']=copy.deepcopy(transaction.get('context',{}).get('owner'))
        if phase=='ACTUAL_ARM_TAKEOVER':core['reference']=session.segment.record() if hasattr(session.segment,'record') else None
        optional=(3800<=step<=4200 or (phase,slot.robot) not in self.source_first)
        self.source_first.add((phase,slot.robot))
        if optional and phase!='PREPARED_NOT_COMMITTED':core['optional']=self._optional(runtime,slot)
        self._write(core);self.counts[phase]=self.counts.get(phase,0)+1

    def _optional(self,runtime,slot):
        rows={};view=slot.adapter.articulation;ids=list(slot.adapter.provider.joint_ids)
        for api in manifest()['optional_getters']:
            key=(slot.robot,api)
            if key in self.disabled:
                rows[api]=dict(status='DISABLED_AFTER_ERROR',reason=self.disabled[key]);continue
            began=time.perf_counter();before=list(runtime.native_clock())
            try:
                values=np.asarray(getattr(view,api)())
                # Shape is an observation property, never an execution gate.
                if values.shape!=(1,6):raise ValueError('Observed optional shape '+str(values.shape))
                copied=np.asarray(values[0,ids],dtype=float).copy()
                if not np.isfinite(copied).all():raise ValueError('Nonfinite optional sample')
                rows[api]=dict(status='AVAILABLE',values=copied.tolist(),shape=list(values.shape),
                    native_clock_before=before,native_clock_after=list(runtime.native_clock()),
                    call_elapsed_s=time.perf_counter()-began,source='direct_existing_numpy_articulation_backend_getter',
                    unit='rad' if api=='get_dof_positions' else 'rad/s' if api=='get_dof_velocities' else 'Nm revolute generalized effort')
            except Exception as error:
                reason=dict(type=type(error).__name__,message=str(error));self.disabled[key]=reason
                rows[api]=dict(status='NOT_AVAILABLE',reason=reason,call_elapsed_s=time.perf_counter()-began)
        return rows

    def close(self,runtime):
        if self.close_started:return
        self.close_started=True
        self.close_state=dict(called_at_s=time.monotonic(),wall_clock_domain='python.time.monotonic.system_wide',
            last_observed_clock=None,flush_returned=False,
            file_close_returned=False,completion_observed_at_s=None,errors=[])
        try:
            self.close_state['last_observed_clock']=copy.deepcopy(self.last_observed_clock)
            try:first_failure=runtime.first_failure
            except Exception as error:
                self._error('close_metadata',error);first_failure='UNKNOWN'
            self._write(dict(phase='CLOSE',first_failure=first_failure,close_call=copy.deepcopy(self.close_state),
                closure_result='PENDING_FILE_CLOSE_SEE_POST_CLOSE_SUMMARY',
                counts=self.counts,observation_elapsed=self.elapsed,errors=self.errors,
                disabled=[dict(robot_id=r,api=a,reason=e) for (r,a),e in self.disabled.items()]))
        except Exception as error:self._error('close_record',error)
        finally:
            if self.file is not None:
                try:self.file.flush();self.close_state['flush_returned']=True
                except Exception as error:self._error('flush',error)
                finally:
                    try:self.file.close();self.close_state['file_close_returned']=True
                    except Exception as error:self._error('file_close',error)
                    self.closed=bool(self.file.closed)
            self.close_state['file_closed']=self.closed
            self.close_state['completion_observed_at_s']=time.monotonic()

    def summary(self):
        return dict(version=VERSION,path=str(self.path),records=self.sequence,counts=dict(self.counts),closed=self.closed,
            close_state=copy.deepcopy(self.close_state),last_observed_clock=copy.deepcopy(self.last_observed_clock),
            errors=list(self.errors),optional_disabled=[dict(robot_id=r,api=a,reason=e) for (r,a),e in self.disabled.items()],
            observation_elapsed=self.elapsed,scope='READONLY_DIAGNOSTIC_NOT_EXECUTION_VERDICT')

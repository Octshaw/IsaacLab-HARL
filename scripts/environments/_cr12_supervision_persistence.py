"""N2 attempt facts survive optional offline review or summary serialization errors.

This owns files only. It never queries/kills a process, changes a role, advances
physics, claims business success, or reconstructs an unknown exit code.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import time
import traceback

FACT_KEYS=('task','attempt','case_id','run_role','candidate','recorded_at','ended_at','elapsed_seconds',
 'prior_cumulative_tree_s','cumulative_tree_limit_s','app_attempts_consumed','process_created',
 'conda_pid','target_pid','conda_exit_code','target_exit_code','owned_process_exit_records',
 'owned_process_identities_complete','all_owned_processes_exited','remaining_owned_pids','seen_owned_pids',
 'forced_termination_any','force_record_complete','force_requested_any','termination_requested',
 'deadline_evidence','timed_out','closeout_started_elapsed_s','process_exit_pass','stage_names','stage_events',
 'supervisor_errors','budget_stop_reason','entry_classification','entry_result_sha256','entry_read_error',
 'target_attempts','total_physics','probe_evidence_complete','app_close_returned','post_close_clock_evidence')

def exclusive(path,value):
    # Serialize before creating the final file; a TypeError must not leave a
    # truncated official summary that prevents the small honest fallback.
    text=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)
    with Path(path).open('x',encoding='utf-8') as stream:
        stream.write(text);stream.flush();os.fsync(stream.fileno())

def small_facts(result):return {key:result[key] for key in FACT_KEYS if key in result}

class AttemptPersistence:
    def __init__(self,attempt,*,index,append_ledger,app_limit,cumulative_limit,read_entry):
        self.attempt=Path(attempt);self.index=index;self.append_ledger=append_ledger
        self.app_limit=app_limit;self.cumulative_limit=cumulative_limit;self.read_entry=read_entry
        self.result=None;self.ledger_common=None;self.prior=0.;self.review_started=False
        self.postprocess_started=None;self.review_completed=False;self.phase='BEFORE_ATTEMPT_END'

    def physical_end(self,result,*,ledger_common,elapsed_prior):
        self.result=result;self.ledger_common=ledger_common;self.prior=elapsed_prior
        self.postprocess_started=time.monotonic()
        self.phase='ATTEMPT_END_PERSISTENCE'
        checkpoint=dict(schema='cr12_owned_attempt_end_v1',review_status='NOT_STARTED',
            business_success_not_implied=True,known_facts=small_facts(result),
            ledger_binding=ledger_common,cumulative_tree_s=elapsed_prior+result['elapsed_seconds'],
            remaining_cumulative_tree_s=max(0.,self.cumulative_limit-elapsed_prior-result['elapsed_seconds']),
            remaining_app_slots=self.app_limit-self.index,
            scope='Held-handle facts and owned time after cleanup, before full artifact review')
        exclusive(self.attempt/'attempt_end.json',checkpoint)
        self.phase='PRE_REVIEW_POSTPROCESS'

    def begin_review(self):self.review_started=True;self.phase='OFFLINE_REVIEW'

    def review_complete(self,completed):
        self.phase='REVIEW_RESULT_PERSISTENCE'
        raw=completed.get('protocol_records') or {}
        exclusive(self.attempt/'review_result.json',dict(schema='cr12_offline_review_result_v1',
            status='COMPLETE',checks=completed.get('checks'),semantic_complete=raw.get('complete'),
            errors=raw.get('errors',[]),native_operations=0,
            owned_time_excludes_offline_review=True,
            elapsed_postprocess_s=time.monotonic()-self.postprocess_started))
        self.review_completed=True;self.phase='FINAL_SUPERVISOR_PERSISTENCE'

    def final_summary(self,result):
        self.phase='FINAL_SUMMARY_SERIALIZATION'
        exclusive(self.attempt/'supervisor_result.json',result)
        self.phase='COMPLETED_LEDGER_PERSISTENCE'

    def fail(self,exc):
        """Best-effort small failure result; no guessed exit or successful C."""
        error=dict(schema='cr12_supervision_postprocess_error_v1',status='ERROR',
            phase=self.phase,
            type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),
            physical_attempt_end_recorded=(self.attempt/'attempt_end.json').exists(),
            official_supervisor_exit_code=1)
        errors=[]
        try:exclusive(self.attempt/'review_error.json',error)
        except BaseException as record_error:errors.append('review_error persistence: '+repr(record_error))
        if self.result is None:
            incomplete=dict(error,status='INCOMPLETE',reason='No trustworthy physical attempt-end checkpoint',
                missing=['owned elapsed time or final held facts'],persistence_errors=errors)
            try:exclusive(self.attempt/'supervisor_incomplete.json',incomplete)
            except BaseException:pass
            return 1
        value=small_facts(self.result)
        try:
            entry,read_error=self.read_entry(self.attempt)
            entry=entry or {};runtime=entry.get('runtime') or {}
            value.update(original_runtime_first_failure=runtime.get('first_failure'),
                original_entry_failures=entry.get('failures'),entry_read_error=read_error,
                entry_classification=entry.get('classification',value.get('entry_classification','UNKNOWN')))
        except BaseException as entry_error:value['failure_entry_read_error']=repr(entry_error)
        elapsed=value.get('elapsed_seconds')
        review_status='COMPLETE' if self.review_completed else 'ERROR' if self.review_started else 'NOT_STARTED'
        value.update(schema='cr12_failure_safe_supervisor_result_v1',
            classification='SUPERVISOR_REVIEW_ERROR' if self.phase=='OFFLINE_REVIEW' else 'SUPERVISOR_PERSISTENCE_ERROR',
            review_status=review_status,supervision_error=error,persistence_errors=errors,supervisor_exit_code=1,
            qualified_case=False,passed=False,advance_allowed=False,candidate_stop_required=True,
            milestone_stop_required=True,milestone_state='MILESTONE_STOP',
            milestone_reason='offline_review_or_persistence_error_preserved',
            resource_closeout_status='UNREVIEWED_KNOWN_EXIT_FACTS_PRESERVED',
            completion_checks={'offline_review_completed':False},
            cumulative_tree_s=self.prior+elapsed,remaining_cumulative_tree_s=max(0.,self.cumulative_limit-self.prior-elapsed),
            remaining_app_slots=self.app_limit-self.index,
            postprocess_s=time.monotonic()-self.postprocess_started,
            postprocess_timing_scope='After actual owned-attempt end; excluded from owned-tree charge')
        path=self.attempt/'supervisor_result.json'
        try:
            if path.exists():
                # A previously persisted summary is immutable. An incomplete
                # final write cannot be silently replaced by a fabricated one.
                raise FileExistsError('Original final path exists; preserved for inspection')
            exclusive(path,value)
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if self.ledger_common is None:raise ValueError('Missing actual ledger reservation binding')
            self.append_ledger(dict(self.ledger_common,event='completed',supervisor_sha256=digest,
                supervisor_exit_code=1,qualified_case=False,elapsed_seconds=elapsed,
                process_created=value.get('process_created') is True,
                milestone_state='MILESTONE_STOP',milestone_stop_required=True,
                cumulative_tree_s=value['cumulative_tree_s'],remaining_app_slots=value['remaining_app_slots'],
                advance_allowed=False,review_status=review_status))
        except BaseException as final_error:
            emergency=dict(schema='cr12_supervisor_incomplete_v1',status='INCOMPLETE',
                reason=repr(final_error),review_error_type=error['type'],supervisor_exit_code=1,
                attempt_index=self.index,elapsed_seconds=elapsed,cumulative_tree_s=self.prior+elapsed,
                process_created=value.get('process_created'),ledger_binding=self.ledger_common,
                attempt_end_path='attempt_end.json',known_exit_fact_count=len(value.get('owned_process_exit_records') or []),
                final_summary_exists=path.exists(),completed_ledger_not_assumed=True)
            try:exclusive(self.attempt/'supervisor_incomplete.json',emergency)
            except BaseException:
                # Last resort remains an append-only tiny line, not a success.
                try:
                    with (self.attempt/'supervisor_emergency.jsonl').open('a',encoding='utf-8') as stream:
                        stream.write(json.dumps(emergency,allow_nan=False)+'\n');stream.flush();os.fsync(stream.fileno())
                except BaseException:pass
        return 1

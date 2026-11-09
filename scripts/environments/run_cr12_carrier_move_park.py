"""One legal binding and bounded external-carrier move/park; no Scanner dispatch."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion'
ENTRY='scripts/environments/run_cr12_carrier_move_park.py'


def bootstrap_startup(argv):
    if '--mobile-startup-diagnostics' not in argv:return None
    positions=[i for i,v in enumerate(argv) if v=='--output-dir']
    if len(positions)!=1 or positions[0]+1>=len(argv):raise ValueError('One explicit owned output directory required')
    output=Path(argv[positions[0]+1]).resolve(strict=True)
    if output.parent!=OUTPUT or output.name not in ('attempt_01','attempt_02'):
        raise ValueError('Carrier startup observations are limited to this independent task')
    from _cr12_mobile_startup_diagnostics import StartupDiagnostics
    import sys
    observer=StartupDiagnostics(output/'startup_diagnostics.jsonl')
    observer('entry_begin',{'argv':list(argv),'executable':sys.executable})
    return observer


_startup_observer=None
if __name__=='__main__':
    import sys
    _startup_observer=bootstrap_startup(sys.argv)

from run_cr12_single_view_capture import main as capture_main
from _cr12_carrier_motion_profile import PROFILE_NAME,PASS,MAX_TICKS,profile_manifest,validate_profile_manifest

if _startup_observer is not None:_startup_observer('entry_imports_complete')


class CarrierRecordingError(RuntimeError):
    category='carrier_recording'


def configure_parser(parser):
    parser.add_argument('--integration-case',choices=(PROFILE_NAME,),required=True)
    parser.add_argument('--mobile-preflight',dest='policy_preflight',type=Path,required=True)
    parser.add_argument('--mobile-startup-diagnostics',action='store_true')


def validate_frozen_inputs(frozen,root=ROOT):
    from _cr12_policy_startup_recovery import validate_manifest
    from _cr12_mobile_base_profile import validate_profile_manifest as validate_mobile
    validate_profile_manifest(frozen.get('profile'));validate_mobile(frozen.get('mobile_profile'))
    validate_manifest(frozen.get('startup_recovery'))
    if frozen.get('cpu_checks_passed') is not True:raise ValueError('Targeted CPU admission must pass before App')
    if frozen.get('startup_diagnostics')!={
        'enabled':True,'schema':'cr12_mobile_startup_diagnostics_v1','trace':'startup_diagnostics.jsonl',
        'settings_observer':'already_loaded_carb_settings_read_only','window_observer':'owned_pid_win32_read_only'}:
        raise ValueError('Qualified read-only startup observations are required')
    inputs=frozen.get('direct_input_sha256')
    required={ENTRY,'scripts/environments/_cr12_carrier_motion_profile.py',
        'scripts/environments/_cr12_carrier_motion_runtime.py',
        'scripts/environments/_cr12_kinematic_carrier.py',
        'scripts/environments/_cr12_transport_envelope_interval.py','scripts/environments/_cr12_native_time.py',
        'scripts/environments/_cr12_transport_envelope_runtime.py','scripts/environments/_cr12_transport_path.py',
        'scripts/environments/_cr12_transport_envelope.py','scripts/environments/_cr12_transport_envelope_contract.py',
        'scripts/environments/_cr12_transport_recording.py','scripts/environments/_cr12_scan_executor.py',
        'scripts/environments/_cr12_lifecycle_host.py','scripts/environments/run_cr12_single_view_capture.py'}
    if not isinstance(inputs,dict) or not required<=set(inputs):raise ValueError('Actual envelope execution dependencies must be frozen')
    root=Path(root).resolve()
    for name,digest in inputs.items():
        path=(root/name).resolve(strict=True)
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Frozen source changed: '+name)
    installed=frozen.get('installed_source_sha256')
    if not isinstance(installed,dict) or not installed:raise ValueError('Installed native input hashes are required')
    for name,digest in installed.items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest()!=digest:raise ValueError('Installed source changed: '+name)


def validate_case(args):
    if args.integration_case!=PROFILE_NAME or args.manual_check or getattr(args,'record_handover_video',False):
        raise ValueError('Only the explicit bounded carrier move and parking case is allowed')
    path=args.policy_preflight.resolve(strict=True)
    if path!=args.output_dir.resolve()/'preflight.json':raise ValueError('Frozen inputs must belong to this attempt')
    frozen=json.loads(path.read_text(encoding='utf-8-sig'))
    if not args.mobile_startup_diagnostics:raise ValueError('Startup diagnostic opt-in required')
    validate_frozen_inputs(frozen)
    from _cr12_policy_startup_recovery import validate_entry_tokens
    validate_entry_tokens(args,frozen)


def preserve_carrier_diagnostic(host,recorder,frozen,*,window_complete=False,primary_error=None):
    """Reuse accepted v2 core before independently querying optional live ports."""
    import copy
    from run_cr12_mobile_base_scan import preserve_mobile_failure
    from _cr12_transport_recording import (physical_diagnostic,commit_physical,save_record,
        protect_cached_physical,secondary_once)
    if primary_error is not None:
        recorder.result.setdefault('transport_primary_failure',dict(type=type(primary_error).__name__,
            category=getattr(primary_error,'category','runtime_exception'),message=str(primary_error)))
        recorder.result['status']='FAILED'
    prior={k:copy.deepcopy(recorder.result[k]) for k in ('mobile_execution','host_summary') if k in recorder.result}
    try:preserve_mobile_failure(host,recorder,primary_error)
    except Exception as exc:secondary_once(recorder,exc,'envelope_cached_physical')
    finally:protect_cached_physical(recorder,prior)
    try:
        core=physical_diagnostic(host,recorder,{'transport_diagnostic':{'profile':PROFILE_NAME}},primary_error,diagnostic_tick_limit=MAX_TICKS)
        runtime=copy.deepcopy((recorder.result.get('mobile_execution') or {}).get('envelope_runtime'))
        motion=copy.deepcopy((recorder.result.get('mobile_execution') or {}).get('carrier_motion'))
        core.update(envelope_runtime=runtime,carrier_motion=motion,runtime_profile=profile_manifest(),
            original_host_horizon=360,original_claim_admission_ticks=3132,
            configured_limits_source='explicit frozen runtime profile; actual counters are separate',
            runtime_summary_status='AVAILABLE' if runtime is not None and motion is not None else 'UNKNOWN',
            moving_mechanism_pass=None if motion is None else (motion.get('mechanism') or {}).get('passed'))
        # Independent carrier evidence is cached before optional Camera/authority
        # reads. A partial getter packet remains partial, never filled from targets.
        native=core.get('native') or {}
        core['carrier_native_evidence']=copy.deepcopy((native.get('provider') or {}).get('carrier'))
        core['counters'].update(carrier_target_submissions=None if motion is None else motion.get('carrier_target_submissions'),
            parking_target_submissions=None if motion is None else motion.get('parking_target_submissions'))
        if core.get('first_failure') is not None:
            core['transport_constraint_pass']=None
            category=core['first_failure'].get('category','')
            if category in {'envelope_containment','envelope_pre_step','envelope_self_interval',
                    'envelope_ground_interval','envelope_joint_limit','envelope_root_frame',
                    'envelope_native_cache','envelope_freshness','forbidden_contact',
                    'COMMAND_REJECTED','PHYSICS_GUARD','JOINT_GUARD','MOBILE_NATIVE',
                    'geometry_guard','frame_guard','carrier_tracking','carrier_mount',
                    'carrier_parking','carrier_agv_tracking','carrier_agv_twist',
                    'carrier_native','carrier_topology_unsupported','CARRIER_NATIVE','carrier_mechanism'}:
                core['stop_reason']='OTHER_PHYSICAL_GUARD'
        observed=core.get('last_observed_physics_tick')
        last=core['physical_evidence']['last_observed']
        # Evidence completeness is separate from physical success. Preserve a
        # late failing sample, including its explicitly incomplete native packet.
        core['diagnostic_evidence_complete']=bool(core['physical_evidence']['raw_read_error'] is None
            and last.get('saved_raw_sample_available') is True
            and last.get('saved_raw_sample_tick')==observed
            and (core.get('first_failure') is not None or observed==MAX_TICKS))
        if not commit_physical(recorder,core):return
    except Exception as exc:
        secondary_once(recorder,exc,'envelope_physical_recording')
        recorder.result['transport_recording_incomplete']={'phase':'envelope_physical_recording','message':str(exc)}
        save_record(recorder,'envelope_physical_failure_save');return
    diagnostic=recorder.result['transport_diagnostic']
    if diagnostic.get('last_observed_physics_tick')!=core.get('last_observed_physics_tick'):return
    optional=diagnostic.setdefault('optional_diagnostics',{})
    def query(name,callback):
        try:
            value=callback();json.dumps(value,allow_nan=False)
            optional[name]={'status':'AVAILABLE','source':name};return value
        except Exception as exc:
            optional[name]={'status':'UNKNOWN','source':name,'type':type(exc).__name__,'message':str(exc)}
            secondary_once(recorder,exc,'envelope_optional_'+name);return None
    lifecycle=query('cached_host_lifecycle',lambda:dict(claims=len(host.claims),
        host_successful_begin_claim_records=len(host.claims),
        preallocated_claim_requests=len(host.requests),capture_requests=sum(c.requests_started for c in host.contexts.values()),
        deliveries=len(host.deliveries),retained_binding=host.adapter.binding is not None))
    if lifecycle is None:lifecycle={k:None for k in ('claims','preallocated_claim_requests','capture_requests','deliveries','retained_binding')}
    pending=query('pending_terminal_slots',lambda:len(host.domain.terminal_consumer_port.capture_pending_terminal_artifacts()))
    terminal={'historical_rows':0,'ack_completed':False} if window_complete and pending==0 else {'historical_rows':None,'ack_completed':None}
    lifecycle.update(pending_terminal_slots=pending,terminal_historical_rows=terminal['historical_rows'],
        terminal_ack_completed=terminal['ack_completed'])
    diagnostic['lifecycle']=lifecycle
    execution=recorder.result.get('mobile_execution') or {}
    admitted=execution.get('admitted_publication_snapshot')
    owned=(admitted or {}).get('ownership')
    lifecycle['authority_claim_committed']=(True if execution.get('adapter_binding') is not None or owned==[[0]] else None)
    lifecycle['authority_claim_evidence_source']='cached admitted publication / adapter binding; successful begin log is not authority'
    lifecycle['cached_admitted_publication']=admitted
    lifecycle['admitted_snapshot_is_current_authority']=False
    optional['terminal_transport']={'status':'AVAILABLE' if window_complete and pending==0 else 'UNKNOWN',
        'source':'successful bounded nonterminal loop plus legal pending query' if window_complete and pending==0 else 'no legal final terminal evidence'}
    camera=query('camera_summary',lambda:host.capture.summary())
    diagnostic['counters']['camera_begin_calls']=None if camera is None else camera.get('lifecycle',{}).get('begin_calls')
    diagnostic['counters']['host_capture_request_starts']=lifecycle['capture_requests']
    recorder.result.update(transport_diagnostic=diagnostic,carrier_motion_profile=profile_manifest(),
        diagnostic_window_complete=window_complete,terminal_transport=terminal,camera_backend_final=camera,
        case_work_pass=False,business_execution_pass=False,original_move_scan_pass=False,
        carrier_window_pass=bool(window_complete and diagnostic.get('first_failure') is None),
        navigation='COMPLETE' if window_complete else 'INCOMPLETE',scanning='NOT_RUN',inter_task_transport='NOT_RUN')
    if window_complete:
        def current():
            from _cr12_lifecycle_host import publication_summary
            return publication_summary(host.domain.current_read_port.read_current())
        recorder.result['current_at_diagnostic_stop']=query('current_authority',current)
    save_record(recorder,'envelope_optional_save')


def require_complete_recording(recorder):
    saved=recorder.result.get('transport_diagnostic',{})
    if ('transport_recording_incomplete' in recorder.result or recorder.result.get('secondary_failures')
            or saved.get('runtime_summary_status')!='AVAILABLE'
            or saved.get('numeric_evidence_valid') is not True
            or saved.get('diagnostic_evidence_complete') is not True
            or saved.get('lifecycle',{}).get('pending_terminal_slots')!=0
            or any(saved.get('optional_diagnostics',{}).get(name,{}).get('status')!='AVAILABLE'
                for name in ('camera_summary','current_authority','cached_host_lifecycle'))):
        raise CarrierRecordingError('Physical window reached its cap but final recording is incomplete')


def run_carrier(args,app,recorder,resources,expected,camera_config):
    from _cr12_policy_startup_recovery import record_post_app
    from _cr12_carrier_motion_runtime import CarrierMotionControl
    from run_cr12_mobile_base_scan import next_facade_step
    from _cr12_lifecycle_host import (CR12IntegrationHost,EventProfileSynchronousRuntimeCoordinator,
        _compose_event_assignment_runtime_facade,publication_summary)
    record_post_app(args,recorder)
    frozen=json.loads(args.policy_preflight.read_text(encoding='utf-8-sig'))
    if _startup_observer is not None:_startup_observer('cr12_host_constructor_begin')
    host=CR12IntegrationHost(args,app,recorder,resources,expected,camera_config,
        mobile_profile=frozen['mobile_profile'],carrier_motion_profile=frozen['profile'],
        mobile_control_factory=lambda context,manifest:CarrierMotionControl(context,manifest,frozen['profile']))
    resources['integration_host']=host
    recorder.result.update(carrier_motion_profile=profile_manifest(),integration_case=PROFILE_NAME,
        case_work_pass=False,business_execution_pass=False,original_move_scan_pass=False,
        navigation='INCOMPLETE',scanning='NOT_RUN',inter_task_transport='NOT_RUN',policy_quality='NOT_EVALUATED_NO_NETWORK')
    if _startup_observer is not None:_startup_observer('cr12_host_constructor_return')
    runtime=EventProfileSynchronousRuntimeCoordinator(environment=host,current_read_port=host.domain.current_read_port,
        production_claim_port=host.domain.production_claim_port,physical_step_admission_port=host.domain.physical_step_admission_port,
        standalone_reset_admission_port=host.domain.standalone_reset_admission_port,
        terminal_consumer_port=host.domain.terminal_consumer_port,fence_read_port=host.domain.interstep_fence_read_port)
    facade=_compose_event_assignment_runtime_facade(resolved_assignment_profile=host.profile,runtime_domain=host.domain,synchronous_runtime=runtime)
    resources['integration_facade']=facade
    try:
        if _startup_observer is not None:_startup_observer('cr12_initialization_begin')
        facade.reset()
        if _startup_observer is not None:
            _startup_observer('cr12_initialization_return');_startup_observer('business_begin')
        with (args.output_dir/'carrier_lifecycle_trace.jsonl').open('x',encoding='utf-8') as stream:
            while recorder.result['completed_physics_steps']<MAX_TICKS:
                receipt=next_facade_step(host,facade)
                if receipt.terminal_historical_payload or host.deliveries or host.finished:
                    raise RuntimeError('Motion diagnostic cannot produce terminal/delivery/task completion')
                row=dict(ordinary_nonterminal_transition=host.total_transitions,
                    physics_ticks=recorder.result['completed_physics_steps'],after=publication_summary(facade.read_current()),
                    terminal_historical_rows=0,terminal_ack_completed=False,claims=len(host.claims),deliveries=len(host.deliveries))
                stream.write(json.dumps(row,allow_nan=False)+'\n');stream.flush()
        if recorder.result['completed_physics_steps']!=MAX_TICKS:raise RuntimeError('Motion diagnostic cap exceeded')
        preserve_carrier_diagnostic(host,recorder,frozen,window_complete=True)
        require_complete_recording(recorder)
        motion=recorder.result['transport_diagnostic']['carrier_motion']
        if (motion.get('navigation_ticks')!=120 or motion.get('parking_new_ticks')!=120
                or motion.get('parking_samples')!=121 or (motion.get('mechanism') or {}).get('passed') is not True
                or (motion.get('parking') or {}).get('reached') is not True
                or motion.get('carrier_target_submissions')!=120 or motion.get('parking_target_submissions')!=0
                or motion.get('ready_for_arm') is not False):
            raise CarrierRecordingError('Motion/parking summaries do not establish the complete bounded run')
        recorder.emit('carrier_window_completed',physics_ticks=MAX_TICKS,task_completed=False)
    except BaseException as exc:
        recorder.result['mobile_stop_reason']='STOP_UNCONFIRMED'
        if not isinstance(exc,CarrierRecordingError):
            try:preserve_carrier_diagnostic(host,recorder,frozen,primary_error=exc)
            except Exception as secondary:recorder.secondary(secondary,'envelope_recording')
        raise


def main():
    return capture_main(capture_runner=run_carrier,configure_parser=configure_parser,pre_app_validator=validate_case,
        success_label=PASS,entry_source=__file__,**({} if _startup_observer is None else {'startup_observer':_startup_observer}))


if __name__=='__main__':raise SystemExit(main())




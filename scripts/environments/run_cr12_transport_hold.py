"""One bounded stationary CR12 diagnostic through the original M1/N1 Host."""
from __future__ import annotations

_startup_observer = None
if __name__ == '__main__':
    import sys
    if '--mobile-startup-diagnostics' in sys.argv:
        from _cr12_mobile_startup_diagnostics import bootstrap
        _startup_observer = bootstrap(sys.argv)

import json
from pathlib import Path
from run_cr12_single_view_capture import main as capture_main

PROFILE = 'cr12_transport_hold_baseline_v1'
ENTRY = 'scripts/environments/run_cr12_transport_hold.py'

if _startup_observer is not None:
    _startup_observer('entry_imports_complete')


def configure_parser(parser):
    parser.add_argument('--integration-case',choices=(PROFILE,),required=True)
    parser.add_argument('--intervention-id',choices=('C0_NO_ROOT_SETTER','C1_FIXED_B0_SETTER'),required=True)
    parser.add_argument('--mobile-preflight',dest='policy_preflight',type=Path,required=True)
    parser.add_argument('--mobile-startup-diagnostics',action='store_true')


def validate_case(args):
    from run_cr12_mobile_base_scan import validate_frozen_inputs
    from _cr12_transport_hold import validate_manifest
    from _cr12_policy_startup_recovery import validate_entry_tokens
    if args.integration_case != PROFILE or args.manual_check or getattr(args,'record_handover_video',False):
        raise ValueError('Only the explicit bounded stationary diagnostic is authorized')
    path = args.policy_preflight.resolve(strict=True)
    if path != args.output_dir.resolve()/'preflight.json':
        raise ValueError('Preflight must belong to this attempt')
    frozen = json.loads(path.read_text(encoding='utf-8-sig'))
    validate_manifest(frozen.get('transport_diagnostic'))
    if frozen['transport_diagnostic']['intervention_id'] != args.intervention_id:
        raise ValueError('Intervention differs from App-pre frozen manifest')
    if ENTRY not in frozen.get('direct_input_sha256',{}):
        raise ValueError('Diagnostic entry must be hash bound')
    if not args.mobile_startup_diagnostics or frozen.get('startup_diagnostics',{}).get('enabled') is not True:
        raise ValueError('Qualified startup observations must remain enabled')
    validate_frozen_inputs(frozen,Path(__file__).resolve().parents[2])
    validate_entry_tokens(args,frozen)


def preserve_diagnostic(host, recorder, frozen, *, window_complete=False, primary_error=None):
    from run_cr12_mobile_base_scan import preserve_mobile_failure
    from _cr12_transport_recording import (
        physical_diagnostic, commit_physical, save_record, secondary_once, protect_cached_physical)
    import copy
    # The original outer Recorder.fail retains sole ownership of failures[].
    # Cache the same exception here before any optional query or output attempt.
    if primary_error is not None:
        recorder.result.setdefault('transport_primary_failure', dict(
            type=type(primary_error).__name__, message=str(primary_error),
            category=getattr(primary_error, 'category', 'runtime_exception')))
        recorder.result['status'] = 'FAILED'
    cached_before = {key: copy.deepcopy(recorder.result[key]) for key in ('mobile_execution', 'host_summary')
                     if key in recorder.result}
    try:
        preserve_mobile_failure(host, recorder, primary_error)
    except Exception as exc:
        secondary_once(recorder, exc, 'transport_cached_host_summary')
    finally:
        protect_cached_physical(recorder, cached_before)
    try:
        candidate = physical_diagnostic(host, recorder, frozen, primary_error)
    except Exception as exc:
        secondary_once(recorder, exc, 'transport_physical_snapshot')
        recorder.result['transport_recording_incomplete'] = dict(
            phase='transport_physical_snapshot', type=type(exc).__name__, message=str(exc))
        save_record(recorder, 'transport_snapshot_failure_save')
        return
    if not commit_physical(recorder, candidate):
        return
    diagnostic = recorder.result['transport_diagnostic']
    if diagnostic.get('last_observed_physics_tick') != candidate.get('last_observed_physics_tick'):
        return  # A repeated older source cannot supersede already saved later evidence.
    optional = diagnostic.setdefault('optional_diagnostics', {})

    def query(name, callback):
        try:
            value = callback()
            json.dumps(value, allow_nan=False)
            optional[name] = dict(status='AVAILABLE', source=name,
                observed_physics_tick=diagnostic.get('last_observed_physics_tick'))
            return value
        except Exception as exc:
            optional[name] = dict(status='UNKNOWN', source=name,
                type=type(exc).__name__, message=str(exc))
            secondary_once(recorder, exc, 'transport_optional_'+name)
            return None

    lifecycle = query('cached_host_lifecycle', lambda: dict(
        claims=len(host.claims), preallocated_claim_requests=len(host.requests),
        capture_requests=sum(c.requests_started for c in host.contexts.values()),
        deliveries=len(host.deliveries), retained_binding=host.adapter.binding is not None))
    if lifecycle is None:
        lifecycle = {key: None for key in ('claims', 'preallocated_claim_requests', 'capture_requests',
                                          'deliveries', 'retained_binding')}
    pending = query('pending_terminal_slots', lambda:
        len(host.domain.terminal_consumer_port.capture_pending_terminal_artifacts()))
    terminal = dict(historical_rows=0, ack_completed=False) if window_complete and pending == 0 else dict(
        historical_rows=None, ack_completed=None)
    lifecycle.update(pending_terminal_slots=pending, terminal_historical_rows=terminal['historical_rows'],
                     terminal_ack_completed=terminal['ack_completed'])
    optional['terminal_transport'] = dict(
        status='AVAILABLE' if window_complete and pending == 0 else 'UNKNOWN',
        source='successful bounded loop forbids terminal receipts; legal pending query' if window_complete and pending == 0
            else 'no successful completion boundary; terminal facts not independently captured')
    diagnostic['lifecycle'] = lifecycle
    diagnostic['counters']['host_capture_request_starts'] = lifecycle['capture_requests']
    camera = query('camera_summary', lambda: host.capture.summary())
    diagnostic['counters']['camera_begin_calls'] = None if camera is None else camera.get('lifecycle', {}).get('begin_calls')
    try:
        from _cr12_transport_hold_analysis import case_from_records, compare_aligned_cases
        h0dir = recorder.output_dir.parent/'attempt_02' if hasattr(recorder,'output_dir') else host.args.output_dir.parent/'attempt_02'
        h0 = json.loads((h0dir/'result.json').read_text(encoding='utf-8-sig'))
        oldrows = [json.loads(s) for s in (h0dir/'mobile_native_ticks.jsonl').read_text().splitlines()]
        newrows = [json.loads(s) for s in Path(diagnostic['raw_path']).read_text().splitlines()]
        current = dict(recorder.result,transport_diagnostic=diagnostic)
        comparison = compare_aligned_cases(case_from_records(h0,oldrows,intervention_id='H0_MOVING_ROOT'),
            case_from_records(current,newrows,intervention_id=diagnostic['intervention_id']))
        diagnostic['initial_comparability'] = {k:v for k,v in comparison.items()
            if k not in ('aligned_ticks','per_tick')}
    except Exception as exc:
        diagnostic['initial_comparability'] = dict(status='INCONCLUSIVE',error=str(exc))
        diagnostic['comparison_recording_error'] = str(exc)
        secondary_once(recorder, exc, 'transport_optional_initial_comparability')
    recorder.result.update(transport_diagnostic=diagnostic, case_work_pass=False,
        business_execution_pass=False, original_move_scan_pass=False,
        diagnostic_window_complete=window_complete,
        terminal_transport=terminal, camera_backend_final=camera)
    # A failed in-flight transaction is not presented as a fresh authoritative read.
    if window_complete:
        def read_current():
            from _cr12_lifecycle_host import publication_summary
            return publication_summary(host.domain.current_read_port.read_current())
        recorder.result['current_at_diagnostic_stop'] = query('current_authority', read_current)
    save_record(recorder, 'transport_optional_save')


def run_diagnostic(args,app,recorder,resources,expected,camera_config):
    from _cr12_policy_startup_recovery import record_post_app
    from _cr12_transport_hold import TransportHoldControl,MAX_TICKS
    from _cr12_mobile_base_profile import profile_manifest
    from run_cr12_mobile_base_scan import next_facade_step, preserve_mobile_failure
    from _cr12_lifecycle_host import (CR12IntegrationHost,EventProfileSynchronousRuntimeCoordinator,
                                     _compose_event_assignment_runtime_facade,publication_summary)
    record_post_app(args,recorder)
    frozen = json.loads(args.policy_preflight.read_text(encoding='utf-8-sig'))
    diagnostic = frozen['transport_diagnostic']
    if _startup_observer is not None:
        _startup_observer('cr12_host_constructor_begin')
    host = CR12IntegrationHost(args,app,recorder,resources,expected,camera_config,
        mobile_profile=profile_manifest(),transport_hold_profile=diagnostic,
        mobile_control_factory=lambda context,manifest:TransportHoldControl(context,manifest,diagnostic))
    resources['integration_host'] = host
    recorder.result.update(mobile_profile=profile_manifest(),integration_case=PROFILE,
        case_work_pass=False,business_execution_pass=False,original_move_scan_pass=False,
        policy_quality='NOT_EVALUATED_NO_NETWORK')
    if _startup_observer is not None:
        _startup_observer('cr12_host_constructor_return')
    runtime = EventProfileSynchronousRuntimeCoordinator(environment=host,
        current_read_port=host.domain.current_read_port,production_claim_port=host.domain.production_claim_port,
        physical_step_admission_port=host.domain.physical_step_admission_port,
        standalone_reset_admission_port=host.domain.standalone_reset_admission_port,
        terminal_consumer_port=host.domain.terminal_consumer_port,
        fence_read_port=host.domain.interstep_fence_read_port)
    facade = _compose_event_assignment_runtime_facade(resolved_assignment_profile=host.profile,
        runtime_domain=host.domain,synchronous_runtime=runtime)
    resources['integration_facade'] = facade
    try:
        if _startup_observer is not None:
            _startup_observer('cr12_initialization_begin')
        facade.reset()
        if _startup_observer is not None:
            _startup_observer('cr12_initialization_return')
            _startup_observer('business_begin')
        with (args.output_dir/'transport_hold_lifecycle_trace.jsonl').open('x',encoding='utf-8') as stream:
            while recorder.result['completed_physics_steps'] < MAX_TICKS:
                receipt = next_facade_step(host,facade)
                if receipt.terminal_historical_payload or host.deliveries or host.finished:
                    raise RuntimeError('Stationary diagnostic unexpectedly produced terminal/delivery')
                row = dict(ordinary_nonterminal_transition=host.total_transitions,
                    physics_ticks=recorder.result['completed_physics_steps'],
                    after=publication_summary(facade.read_current()),terminal_historical_rows=0,
                    terminal_ack_completed=False,claims=len(host.claims),deliveries=len(host.deliveries))
                stream.write(json.dumps(row,allow_nan=False)+'\n'); stream.flush()
        if recorder.result['completed_physics_steps'] != MAX_TICKS:
            raise RuntimeError('Diagnostic cap exceeded')
        preserve_diagnostic(host,recorder,frozen,window_complete=True)
    except BaseException as exc:
        recorder.result['mobile_stop_reason'] = 'STOP_UNCONFIRMED'
        if host.mobile_control is None:
            recorder.result['transport_diagnostic'] = dict(**diagnostic,
                stop_reason='ENGINEERING_ERROR' if type(exc).__name__ in (
                    'TypeError','ValueError','KeyError','AttributeError','ImportError','ModuleNotFoundError',
                    'NameError','UnboundLocalError','FileNotFoundError','UnicodeEncodeError') else 'OTHER_PHYSICAL_GUARD',
                first_failure=dict(type=type(exc).__name__,category=getattr(exc,'category',None),message=str(exc)),
                diagnostic_evidence_complete=False,transport_constraint_pass=None,
                completed_business_ticks=recorder.result.get('completed_physics_steps',0))
        try:
            preserve_diagnostic(host,recorder,frozen,primary_error=exc)
        except Exception as diagnostic_error:
            recorder.secondary(diagnostic_error,'transport_diagnostic_recording')
        raise


def main():
    return capture_main(capture_runner=run_diagnostic,configure_parser=configure_parser,
        pre_app_validator=validate_case,success_label='CR12_TRANSPORT_HOLD_WINDOW_COMPLETED',
        entry_source=__file__,**({} if _startup_observer is None else {'startup_observer':_startup_observer}))


if __name__ == '__main__':
    raise SystemExit(main())

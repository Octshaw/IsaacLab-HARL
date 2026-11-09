"""One canonical M1/N1 claim: native base transport, original scan, receipt and ACK."""
from __future__ import annotations

_startup_observer = None
if __name__ == '__main__':
    import sys
    if '--mobile-startup-diagnostics' in sys.argv:
        from _cr12_mobile_startup_diagnostics import bootstrap
        _startup_observer = bootstrap(sys.argv)

import hashlib
import json
import math
from pathlib import Path

from run_cr12_single_view_capture import main as capture_main
from run_cr12_lifecycle_integration import historical_summary

if _startup_observer is not None:
    _startup_observer('entry_imports_complete')

ENTRY = 'scripts/environments/run_cr12_mobile_base_scan.py'
PROFILE_NAME = 'cr12_native_root_move_scan_m1n1_v1'
PASS = 'CR12_NATIVE_ROOT_MOVE_AND_SCAN_PASS'


def profile_manifest():
    from _cr12_mobile_base_profile import profile_manifest as build
    return build()


def configure_parser(parser):
    parser.add_argument('--integration-case', choices=(PROFILE_NAME,), required=True)
    # The destination preserves the read-only, previously qualified startup helper.
    parser.add_argument('--mobile-preflight', dest='policy_preflight', type=Path, required=True)
    parser.add_argument('--mobile-startup-diagnostics', action='store_true',
                        help='Read-only startup observations for the authorized recovery attempt')


def validate_frozen_inputs(frozen, root):
    from _cr12_policy_startup_recovery import validate_manifest
    from _cr12_mobile_base_profile import validate_profile_manifest
    root = Path(root).resolve()
    validate_profile_manifest(frozen.get('profile'))
    if frozen.get('cpu_checks_passed') is not True:
        raise ValueError('A fixed mobile profile and passing targeted CPU checks are required')
    path = frozen.get('path_preflight', {})
    validate_profile_manifest(path.get('profile'))
    if (path.get('passed') is not True
            or path.get('physics_runtime_performed') is not False
            or path.get('status') != 'CR12_MOBILE_BASE_CPU_PREFLIGHT_PASS'):
        raise ValueError('Missing frozen mobile path and margin admission')
    validate_manifest(frozen.get('startup_recovery'))
    inputs = frozen.get('direct_input_sha256')
    if not isinstance(inputs, dict) or ENTRY not in inputs:
        raise ValueError('Direct input hashes are required')
    for name, digest in inputs.items():
        source = (root / name).resolve(strict=True)
        if not source.is_relative_to(root) or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Frozen mobile source changed: ' + name)
    for name, digest in frozen.get('installed_source_sha256', {}).items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError('Frozen installed input changed: ' + name)


def validate_case(args):
    if (args.integration_case != PROFILE_NAME or args.manual_check
            or getattr(args, 'record_handover_video', False)):
        raise ValueError('Only the single mobile move-and-scan case is authorized')
    path = args.policy_preflight.resolve(strict=True)
    if path != args.output_dir.resolve() / 'preflight.json':
        raise ValueError('Preflight must belong to this attempt')
    frozen = json.loads(path.read_text(encoding='utf-8-sig'))
    if bool(getattr(args, 'mobile_startup_diagnostics', False)) != bool(frozen.get('startup_diagnostics', {}).get('enabled', False)):
        raise ValueError('Startup diagnostic opt-in differs from the frozen input')
    validate_frozen_inputs(frozen, Path(__file__).resolve().parents[2])
    from _cr12_policy_startup_recovery import validate_entry_tokens
    validate_entry_tokens(args, frozen)


def next_facade_step(host, facade):
    """A delayed Camera runner is not permission for another claim."""
    if host.adapter.binding is not None:
        return facade.step_without_new_claim(action_builder=host.bind_effective_assignment)
    if host.claims:
        raise RuntimeError('One claim already existed; a second proposal is forbidden')
    problem = host.assignment_problem()
    decision = facade.capture_proposal_decision(feasible_mask=problem['feasible_mask'],
                                                cost_matrix=problem['cost_matrix'])
    return facade.resolve_and_step_proposals(raw_action_ids=host.i([[0]]),
        decoded_proposal=host.i([[0]]), decision=decision, action_builder=host.bind_effective_assignment)


def verify_business(host, histories, pending, *, critic_dimension):
    if type(critic_dimension) is not int or critic_dimension != 43 or pending or len(histories) != 1:
        raise ValueError('M1/N1 requires one acknowledged canonical 43-value terminal row')
    final = histories[0]
    if (final['completion_count'] != [1] or final['coverage_after_transition'] != [True]
            or final['completed_tasks'] != [True]
            or final['updated_ownership'] != [-1] or final['updated_failed_pairs'] != [[False]]
            or final['terminated'] is not True or final['truncated'] is not False
            or final['sidecar_critic_dimension'] != critic_dimension
            or final['sidecar_audit_dimension'] != critic_dimension
            or final['sidecar_bootstrap_present'] is not False
            or len(final['sidecar_terminal_audit_projection']) != critic_dimension
            or any(type(x) not in (int, float) or not math.isfinite(x)
                   for x in final['sidecar_terminal_audit_projection'])):
        raise ValueError('Terminal authority completion or original critic sidecar differs')
    if not len(host.requests) == len(host.claims) == len(host.deliveries) == 1:
        raise ValueError('Exactly one request, claim and completed delivery are required')
    claim, delivery, request = host.claims[0], host.deliveries[0], host.requests[0]
    for row in (claim, delivery, request):
        if row['robot_id'] != 0 or row['task_id'] != 0 or row['episode_generation'] != final['episode_generation']:
            raise ValueError('Robot/task/old-episode attribution differs')
        for key in ('claim_token', 'goal_id', 'capture_id', 'attempt_id'):
            if row[key] != claim[key]:
                raise ValueError('Long request identity differs: ' + key)
    if (delivery['outcome'] != 'completed' or delivery['acquired'] is not True
            or delivery['facts_consume_token'] != final['facts_consume_token']
            or delivery['authority_receipt_id'] != final['authority_receipt_id']
            or request['retired_after_receipt'] is not True
            or request['request']['acquired'] is not True or request['request']['off_confirmed'] is not True
            or request['artifact_saved'] is not True or request['metadata_saved'] is not True):
        raise ValueError('Fresh capture, OFF, receipt, artifact and retirement must agree')


def preserve_mobile_failure(host, recorder, error=None):
    """Only cached diagnostic ports; preserve the original exception and live claim."""
    recorder.result.update(requests=host.requests, authority_claims=host.claims,
                           authority_deliveries=host.deliveries)
    control = getattr(host, 'mobile_control', None)
    if error is not None and control is not None and control.failure is None:
        try:
            control.abort(error)
        except Exception as diagnostic:
            recorder.secondary(diagnostic, 'mobile_abort_diagnostics')
    if not host.contexts:
        recorder.result['mobile_failure_diagnostics'] = {'setup_not_started': True,
            'host_context_count': 0, 'native_diagnostics_invoked': False}
        return
    recorder.result['mobile_execution'] = host.mobile_execution_summary()
    recorder.result['host_summary'] = host.summary()
    recorder.result['acknowledged_receipts_on_failure'] = [r.summary() for r in host.adapter.history]


def run_mobile(args, app, recorder, resources, expected, camera_config):
    from _cr12_policy_startup_recovery import record_post_app
    record_post_app(args, recorder)
    from _cr12_lifecycle_host import (CR12IntegrationHost, EventProfileSynchronousRuntimeCoordinator,
        _compose_event_assignment_runtime_facade, publication_summary)
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_profile_schema_contract_v2 import (
        event_policy_critic_observation_dimension_v2)
    import run_cr12_single_view_capture as shared
    if _startup_observer is not None:
        _startup_observer('cr12_host_constructor_begin')
    host = CR12IntegrationHost(args, app, recorder, resources, expected, camera_config,
                              mobile_profile=profile_manifest())
    if _startup_observer is not None:
        _startup_observer('cr12_host_constructor_return')
    resources['integration_host'] = host
    recorder.result.update(mobile_profile=profile_manifest(), integration_case=PROFILE_NAME,
                           case_work_pass=False, policy_quality='NOT_EVALUATED_NO_NETWORK')
    runtime = EventProfileSynchronousRuntimeCoordinator(environment=host,
        current_read_port=host.domain.current_read_port, production_claim_port=host.domain.production_claim_port,
        physical_step_admission_port=host.domain.physical_step_admission_port,
        standalone_reset_admission_port=host.domain.standalone_reset_admission_port,
        terminal_consumer_port=host.domain.terminal_consumer_port,
        fence_read_port=host.domain.interstep_fence_read_port)
    facade = _compose_event_assignment_runtime_facade(resolved_assignment_profile=host.profile,
        runtime_domain=host.domain, synchronous_runtime=runtime)
    resources['integration_facade'] = facade
    histories = []
    try:
        if _startup_observer is not None:
            _startup_observer('cr12_initialization_begin')
        facade.reset()
        if _startup_observer is not None:
            _startup_observer('cr12_initialization_return')
            _startup_observer('business_begin')
        with (args.output_dir / 'mobile_lifecycle_trace.jsonl').open('x', encoding='utf-8') as stream:
            while not host.finished:
                before = publication_summary(facade.read_current())
                receipt = next_facade_step(host, facade)
                rows = []
                for row in receipt.terminal_historical_payload:
                    value = historical_summary(row)
                    value['sidecar_terminal_audit_projection'] = (
                        row.optional_sidecar.terminal_audit_projection.semantic_evidence.detach().cpu().tolist())
                    rows.append(value)
                histories.extend(rows)
                event = dict(event='mobile_canonical_transition', index=host.total_transitions,
                    before=before, after=publication_summary(facade.read_current()), terminal_history=rows,
                    claim_committed=receipt.claim_artifact is not None,
                    admitted_effective_assignment=receipt.admitted_effective_assignment.detach().cpu().tolist(),
                    route_diagnostic=receipt.route_diagnostic,
                    claims=len(host.claims), deliveries=len(host.deliveries), requests=len(host.requests))
                stream.write(json.dumps(event, allow_nan=False)+'\n')
                stream.flush()
        pending = host.domain.terminal_consumer_port.capture_pending_terminal_artifacts()
        dimension = event_policy_critic_observation_dimension_v2(M=1, N=1)
        verify_business(host, histories, pending, critic_dimension=dimension)
        recorder.result.update(terminal_history=histories, terminal_before_reset=host.terminal_before_reset,
            terminal_transport=dict(historical_rows=1, pending_slots_after_facade=len(pending), ack_completed=not pending),
            current_after_reset=publication_summary(facade.read_current()), terminal_critic_dimension=dimension,
            mobile_execution=host.mobile_execution_summary())
        shared.finalize_capture_scene(host.scene, expected, recorder, resources, host.run['initial_parameters'],
            resources['last_integration_request'], total_steps=recorder.result['completed_physics_steps'])
        identities = host.identities
        custody = [r.pending.custody for r in host.adapter.history if r.pending.custody is not None]
        if len(custody) != 1 or custody[0].rgba.flags.writeable:
            raise ValueError('Exactly one immutable retired raw capture must survive terminal rebuild')
        recorder.result.update(camera_backend_final=host.capture.summary(),
            device_identity_samples=identities,
            device_identity_unchanged=len(identities) == 2 and identities[0] == identities[1],
            custody_after_rebuild=dict(count=1, all_readonly=True,
                rgba_sha256=[hashlib.sha256(custody[0].rgba.tobytes()).hexdigest()]),
            host_summary=host.summary(), requests=host.requests, authority_claims=host.claims,
            authority_deliveries=host.deliveries, case_work_pass=True, business_execution_pass=True,
            case_classification=PASS)
        shared.phase_saved(recorder, 'mobile_move_scan_completed', transitions=host.total_transitions,
                           claims=1, requests=1)
    except BaseException as exc:
        recorder.result['mobile_stop_reason'] = 'STOP_UNCONFIRMED'
        try:
            preserve_mobile_failure(host, recorder, exc)
            recorder.save()
        except Exception as diagnostic:
            recorder.secondary(diagnostic, 'mobile_failure_diagnostics')
        raise


def main():
    return capture_main(capture_runner=run_mobile, configure_parser=configure_parser,
        pre_app_validator=validate_case, success_label=PASS, entry_source=__file__,
        **({} if _startup_observer is None else {'startup_observer': _startup_observer}))


if __name__ == '__main__':
    raise SystemExit(main())

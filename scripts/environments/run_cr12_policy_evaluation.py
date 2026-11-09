"""Private fixed E1/M2/N4 policy evaluation; one episode, no learner or checkpoint."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from _cr12_policy_profile import PROFILE_NAME, FORMAL_SEED, profile_manifest
from run_cr12_single_view_capture import main as capture_main

PASS = 'CR12_POLICY_EVALUATION_COMPLETE_LOOP_PASS'


def configure_parser(parser):
    parser.add_argument('--integration-case', choices=(PROFILE_NAME,), required=True)
    parser.add_argument('--policy-seed', type=int, default=FORMAL_SEED)
    parser.add_argument('--policy-preflight', type=Path, required=True)


def validate_case(args):
    """Check this task's frozen inputs before any App/CUDA preparation."""
    if args.integration_case != PROFILE_NAME or args.policy_seed != FORMAL_SEED or args.manual_check:
        raise ValueError('Only the fixed fresh stochastic policy profile/seed is authorized')
    path = args.policy_preflight.resolve(strict=True)
    if path != args.output_dir / 'preflight.json':
        raise ValueError('Policy preflight must belong to this fresh attempt')
    frozen = json.loads(path.read_text(encoding='utf-8-sig'))
    if (frozen.get('profile') != profile_manifest() or frozen.get('cpu_checks_passed') is not True
            or frozen.get('path_preflight', {}).get('passed') is not True
            or frozen.get('path_preflight', {}).get('status') != 'NOMINAL_PATH_PREFLIGHT_PASS'
            or frozen.get('path_preflight', {}).get('physics_runtime_performed') is not False):
        raise ValueError('Missing passing CPU/path checks or changed frozen profile')
    root = Path(__file__).resolve().parents[2]
    inputs = frozen.get('direct_input_sha256', {})
    if not inputs or 'scripts/environments/run_cr12_policy_evaluation.py' not in inputs:
        raise ValueError('Direct policy input identities are missing')
    for name, digest in inputs.items():
        source = (root / name).resolve(strict=True)
        if not source.is_relative_to(root) or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Frozen policy input changed: ' + name)
    for name, digest in frozen.get('installed_model_source_sha256', {}).items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError('Installed model input changed: ' + name)
    from _cr12_policy_startup_recovery import validate_entry_tokens
    validate_entry_tokens(args, frozen)


def classify_failure(exc):
    seen, categories, current = set(), [], exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        categories.append(getattr(current, 'category', getattr(current, 'failure_code', '')))
        current = current.__cause__ or current.__context__
    if 'case_budget' in categories:
        return 'EXECUTION_BUDGET_ADMISSION_ABORT'
    if 'case_deadline' in categories:
        return 'UNSAFE_DEADLINE_ABORT'
    return 'POLICY_EXECUTION_ABORT'


def preserve_failure(host, args, recorder):
    """Preserve existing data and binding side effects without stepping/rollback."""
    from _cr12_camera_capture import save_rgba_png
    recorder.result.update(requests=host.requests, authority_claims=host.claims,
        authority_deliveries=host.deliveries,
        acknowledged_receipts_on_failure=[r.summary() for r in host.adapter.history])
    recorder.result['execution_at_failure'] = host.policy_execution_snapshot()
    retained = recorder.result['retained_on_failure'] = {}
    for c in host.contexts.values():
        try:
            peek = c.capture.peek_retained_snapshot()
            row = retained[str(c.robot_id)] = {k: v for k, v in peek.items() if k != 'snapshot'}
            if c.runner is not None:
                c.recorder.result['active_request_diagnostic'] = {
                    'record': c.runner.record, 'request': c.runner.request.summary()}
            if peek['snapshot'] is not None:
                path = args.output_dir / f'robot_{c.robot_id}' / 'retained_on_failure.png'
                path.parent.mkdir(parents=True, exist_ok=True)
                row.update(artifact=save_rgba_png(path, peek['snapshot']['rgba']),
                    artifact_path=str(path), metadata=peek['snapshot']['metadata'],
                    note='retained raw; acquired/OFF/authority/retirement remain distinct')
            c.recorder.save()
        except Exception as error:
            recorder.secondary(error, f'policy_preserve_robot_{c.robot_id}')


def verify_business(host, history, pending):
    from _cr12_runtime_support import DriveCheckError
    by_task = {row['task_id']: row for row in host.requests}
    if (pending or len(host.requests) != 4 or sorted(by_task) != list(range(4))
            or len(host.claims) != 4 or len(host.deliveries) != 4
            or any(r['outcome'] != 'completed' or not r['acquired'] for r in host.deliveries)
            or history['completion_count'] != [2, 2]
            or history['coverage_after_transition'] != [True] * 4
            or any(any(row) for row in history['updated_failed_pairs'])
            or history['sidecar_critic_dimension'] != 143 or history['sidecar_audit_dimension'] != 143
            or not history['terminated'] or history['truncated']):
        raise DriveCheckError('policy_outcome', 'Four owner-qualified C and old terminal history are required')
    for task, row in by_task.items():
        if (row['robot_id'] != task // 2 or not row['request']['acquired']
                or not row['request']['off_confirmed'] or not row['retired_after_receipt']):
            raise DriveCheckError('policy_attribution', 'Data/OFF/receipt/retirement attribution differs', task=task)
    if any(not row['artifact_saved'] or not row['metadata_saved'] for row in host.requests):
        raise DriveCheckError('artifact_delivery', 'Business C exists but minimal image/metadata delivery is incomplete')


def run_policy(args, app, recorder, resources, expected, camera_config):
    from _cr12_policy_startup_recovery import record_post_app
    record_post_app(args, recorder)
    from _cr12_lifecycle_host import (CR12IntegrationHost, EventProfileSynchronousRuntimeCoordinator,
        _compose_event_assignment_runtime_facade, publication_summary)
    from _cr12_event_policy_bridge import Cr12EventPolicyBridgeV1
    from _cr12_policy_profile import build_fresh_policy_models
    from _cr12_runtime_support import DriveCheckError, _clock
    from run_cr12_dual_lifecycle_integration import instance_specs
    from run_cr12_lifecycle_integration import historical_summary
    from run_cr12_single_view_capture import verify_final_capture_scene, phase_saved, release_capture_with_record

    host = CR12IntegrationHost(args, app, recorder, resources, expected, camera_config,
                               instance_specs=instance_specs())
    resources['integration_host'] = host
    runtime = EventProfileSynchronousRuntimeCoordinator(environment=host,
        current_read_port=host.domain.current_read_port, production_claim_port=host.domain.production_claim_port,
        physical_step_admission_port=host.domain.physical_step_admission_port,
        standalone_reset_admission_port=host.domain.standalone_reset_admission_port,
        terminal_consumer_port=host.domain.terminal_consumer_port, fence_read_port=host.domain.interstep_fence_read_port)
    facade = _compose_event_assignment_runtime_facade(resolved_assignment_profile=host.profile,
        runtime_domain=host.domain, synchronous_runtime=runtime)
    resources['integration_facade'] = facade
    recorder.result.update(integration_case=PROFILE_NAME, case_work_pass=False,
        policy_profile=profile_manifest(), policy_quality='NOT_EVALUATED_FRESH_NETWORK',
        reward_semantics='unchanged zero interface placeholder; not used for learning',
        interface_contract_result='NOT_REACHED', complete_loop_result='NOT_REACHED')
    bridge = None
    trace_path = args.output_dir / 'policy_execution_trace.jsonl'
    with trace_path.open('x', encoding='utf-8', newline='\n') as trace:
        def append_trace(row):
            trace.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
            trace.flush()
        try:
            facade.reset()
            models = build_fresh_policy_models(host.scale, device=args.device,
                                               seed=args.policy_seed, purpose='formal')
            recorder.result.update(policy_model=models.manifest, policy_schema=models.manifest['schema'],
                policy_trace_path=str(trace_path), schema_dimensions={'actor': 145, 'critic': 143},
                validation_layers={'SETUP_AND_MAPPING': 'PASS'})
            phase_saved(recorder, 'policy_models_ready', seed=args.policy_seed,
                        actor_obs=145, critic_obs=143, action_count=5, fresh=True)
            bridge = Cr12EventPolicyBridgeV1(host=host, facade=facade,
                actors=models.actors, critic=models.critic, policy_manifest=models.manifest,
                trace_sink=append_trace)
            while not host.finished:
                receipt = bridge.collect_evaluation_transition()
                if receipt.terminal_historical_payload:
                    if not host.finished or len(receipt.terminal_historical_payload) != 1:
                        raise DriveCheckError('policy_terminal', 'Exactly one old episode must terminate')
                    recorder.result['terminal_history'] = [historical_summary(row)
                        for row in receipt.terminal_historical_payload]
                    recorder.result['terminal_audit_projection'] = (
                        receipt.terminal_historical_payload[0].optional_sidecar.
                        terminal_audit_projection.semantic_evidence.detach().cpu().tolist())
            pending = host.domain.terminal_consumer_port.capture_pending_terminal_artifacts()
            recorder.result.update(terminal_before_reset=host.terminal_before_reset,
                current_after_reset=publication_summary(facade.read_current()),
                terminal_transport={'historical_rows': len(recorder.result.get('terminal_history', [])),
                    'pending_slots_after_facade': len(pending), 'ack_completed': not pending},
                policy_metrics=bridge.metrics(), interface_contract_result='PASS')
            verify_business(host, recorder.result['terminal_history'][0], pending)
            custody = [r.pending.custody for r in host.adapter.history if r.pending.custody is not None]
            if len(custody) != 4 or any(c.rgba.flags.writeable for c in custody):
                raise DriveCheckError('policy_custody', 'Four immutable captures must survive rebuild')
            recorder.result['custody_after_rebuild'] = {'count': len(custody), 'all_readonly': True,
                'rgba_sha256': [hashlib.sha256(c.rgba.tobytes()).hexdigest() for c in custody]}
            before = _clock(host.scene['sim'])
            for c in host._ordered():
                verify_final_capture_scene(c.scene, expected, c.recorder, c.resources,
                    c.run['initial_parameters'], c.resources['last_integration_request'],
                    total_steps=recorder.result['completed_physics_steps'])
            if _clock(host.scene['sim']) != before:
                raise DriveCheckError('final_clock', 'Final checks advanced physics')
            backends, releases = {}, {}
            for c in host._ordered():
                release = release_capture_with_record(c.capture, c.recorder)
                c.recorder.result.update(camera_resources_released=True, resource_release_before_stop=True)
                backend = c.capture.summary()
                identities = [r['identity'] for r in host.identities if r['robot_id'] == c.robot_id]
                counts = backend['lifecycle']
                if (len(identities) != 3 or any(r != identities[0] for r in identities)
                    or any(counts.get(k) != n for k, n in (('prepare_calls', 1), ('initialize_calls', 1),
                        ('begin_calls', 2), ('off_confirmed_count', 2), ('retire_effective_count', 2),
                        ('release_effective_count', 1)))
                    or release.get('complete') is not True or release.get('errors') != []):
                    raise DriveCheckError('policy_resources', 'Independent lifetime/capture/OFF counts differ',
                                          robot_id=c.robot_id)
                backends[str(c.robot_id)], releases[str(c.robot_id)] = backend, release
            recorder.result.update(camera_backends_final=backends, camera_releases=releases,
                camera_resources_released=True, resource_release_before_stop=True,
                device_identity_samples=host.identities, device_identity_unchanged=True,
                host_summary=host.summary(), requests=host.requests, authority_claims=host.claims,
                authority_deliveries=host.deliveries, parallel_evidence=host.parallel,
                cross_robot_geometry=host.cross_summary, artifact_delivery_pass=True,
                business_execution_pass=True, case_work_pass=True, case_classification=PASS,
                complete_loop_result='BUSINESS_PASS_PENDING_NATURAL_PROCESS_EXIT')
            phase_saved(recorder, 'policy_episode_completed', transitions=host.total_transitions,
                        requests=len(host.claims), next_episode_started=False)
        except BaseException as exc:
            recorder.result.update(case_classification=classify_failure(exc),
                complete_loop_result='FAIL', policy_stop_reason=classify_failure(exc))
            if bridge is not None:
                recorder.result['policy_metrics'] = bridge.metrics()
            try:
                preserve_failure(host, args, recorder)
            except Exception as diagnostic:
                recorder.secondary(diagnostic, 'policy_failure_diagnostics')
            recorder.save()
            raise


def main():
    return capture_main(capture_runner=run_policy, configure_parser=configure_parser,
        pre_app_validator=validate_case, success_label=PASS, entry_source=__file__,
        completion_label=lambda result: result['case_classification'])


if __name__ == '__main__':
    raise SystemExit(main())

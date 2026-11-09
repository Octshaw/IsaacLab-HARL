"""Private CR12 L2: two continuous real episodes, collect/seal only, no update."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from _cr12_learning_l2_profile import PROFILE_NAME, FORMAL_SEED, PASS, profile_manifest
from run_cr12_single_view_capture import main as capture_main
from run_cr12_policy_evaluation import preserve_failure, classify_failure

ENTRY = 'scripts/environments/run_cr12_learning_collection.py'


def configure_parser(parser):
    parser.add_argument('--integration-case', choices=(PROFILE_NAME,), required=True)
    parser.add_argument('--policy-seed', type=int, default=FORMAL_SEED)
    parser.add_argument('--policy-preflight', type=Path, required=True)


def validate_frozen_inputs(frozen, root):
    from _cr12_policy_startup_recovery import validate_manifest
    path = frozen.get('path_preflight', {})
    if (json.dumps(frozen.get('profile'), sort_keys=True, allow_nan=False)
            != json.dumps(profile_manifest(), sort_keys=True, allow_nan=False)
            or frozen.get('cpu_checks_passed') is not True
            or path.get('passed') is not True or path.get('profile') != PROFILE_NAME
            or path.get('status') != 'NOMINAL_LEARNING_PATH_PREFLIGHT_PASS'
            or path.get('physics_runtime_performed') is not False
            or path.get('policy_sampling_performed') is not False):
        raise ValueError('Missing fixed L2 profile or passing CPU/cross-episode path admission')
    validate_manifest(frozen.get('startup_recovery'))
    inputs = frozen.get('direct_input_sha256', {})
    if not isinstance(inputs, dict) or ENTRY not in inputs:
        raise ValueError('Direct L2 input identities are missing')
    for name, digest in inputs.items():
        source = (root / name).resolve(strict=True)
        if not source.is_relative_to(root) or hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Frozen L2 input changed: ' + name)
    for name, digest in frozen.get('installed_model_source_sha256', {}).items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError('Installed learning input changed: ' + name)


def validate_case(args):
    if (args.integration_case != PROFILE_NAME or type(args.policy_seed) is not int
            or args.policy_seed != FORMAL_SEED or args.manual_check
            or getattr(args, 'record_handover_video', False)):
        raise ValueError('Only the fixed two-episode fresh L2 collection profile is authorized')
    path = args.policy_preflight.resolve(strict=True)
    if path != args.output_dir.resolve() / 'preflight.json':
        raise ValueError('L2 preflight must belong to this fresh attempt')
    frozen = json.loads(path.read_text(encoding='utf-8-sig'))
    validate_frozen_inputs(frozen, Path(__file__).resolve().parents[2])
    from _cr12_policy_startup_recovery import validate_entry_tokens
    validate_entry_tokens(args, frozen)


def verify_business(host, histories, pending):
    """Old authority histories, request attribution and artifact status stay separate."""
    from _cr12_runtime_support import DriveCheckError
    episodes = [row['episode_generation'] for row in histories]
    if (pending or len(histories) != 2 or len(set(episodes)) != 2
            or episodes[1] != episodes[0]+1
            or len(host.requests) != len(host.claims) or len(host.requests) != len(host.deliveries)
            or len(host.requests) != 8):
        raise DriveCheckError('learning_outcome', 'Two distinct complete episodes and eight requests/claims/receipts required')
    for history in histories:
        if (history['completion_count'] != [2, 2] or history['coverage_after_transition'] != [True]*4
                or any(any(row) for row in history['updated_failed_pairs'])
                or history['sidecar_critic_dimension'] != 143 or history['sidecar_audit_dimension'] != 143
                or history['terminated'] is not True or history['truncated'] is not False):
            raise DriveCheckError('learning_terminal', 'Each old episode must retain its actual all-task terminal sidecar')
    for episode in episodes:
        for rows in (host.requests, host.claims, host.deliveries):
            selected = [row for row in rows if row['episode_generation'] == episode]
            if len(selected) != 4 or sorted(row['task_id'] for row in selected) != list(range(4)):
                raise DriveCheckError('learning_attribution', 'Each episode must own exactly one instance of each task')
            if any(row['robot_id'] != row['task_id']//2 for row in selected):
                raise DriveCheckError('learning_attribution', 'Claim owner differs from the fixed feasible partition')
    if any(row['outcome'] != 'completed' or row['acquired'] is not True for row in host.deliveries):
        raise DriveCheckError('learning_outcome', 'Only actual authority C can complete the batch')
    for row in host.requests:
        if (row['request']['acquired'] is not True or row['request']['off_confirmed'] is not True
                or row['retired_after_receipt'] is not True):
            raise DriveCheckError('learning_attribution', 'Data, OFF, receipt and retirement must all agree')
        if row['artifact_saved'] is not True or row['metadata_saved'] is not True:
            raise DriveCheckError('artifact_delivery', 'The eight request-owned PNG/metadata artifacts are incomplete')


def preserve_learning_failure(host, args, recorder):
    """Avoid native diagnostics when model construction failed before Host setup."""
    if not host.contexts:
        recorder.result['learning_failure_diagnostics'] = dict(
            setup_not_started=getattr(host, 'admitted_reset_count', 0) == 0,
            host_context_count=0, native_diagnostics_invoked=False,
            basis='No initialized Host contexts; physical snapshot/summary is unavailable')
        return
    preserve_failure(host, args, recorder)
    recorder.result['host_summary'] = host.summary()


def run_learning(args, app, recorder, resources, expected, camera_config):
    from _cr12_policy_startup_recovery import record_post_app
    record_post_app(args, recorder)
    from _cr12_lifecycle_host import (CR12IntegrationHost, EventProfileSynchronousRuntimeCoordinator,
        _compose_event_assignment_runtime_facade, publication_summary)
    from _cr12_event_learning_backend import collect_learning_episodes
    from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import (
        build_cr12_learning_profile_v1)
    from _cr12_runtime_support import DriveCheckError, _clock
    from run_cr12_dual_lifecycle_integration import instance_specs
    from run_cr12_single_view_capture import verify_final_capture_scene, phase_saved, release_capture_with_record

    learning_profile = build_cr12_learning_profile_v1(
        collector_capacity=840, process_transition_limit=840, episode_count=2)
    host = CR12IntegrationHost(args, app, recorder, resources, expected, camera_config,
        instance_specs=instance_specs(), learning_profile=learning_profile)
    resources['integration_host'] = host
    runtime = EventProfileSynchronousRuntimeCoordinator(environment=host,
        current_read_port=host.domain.current_read_port, production_claim_port=host.domain.production_claim_port,
        physical_step_admission_port=host.domain.physical_step_admission_port,
        standalone_reset_admission_port=host.domain.standalone_reset_admission_port,
        terminal_consumer_port=host.domain.terminal_consumer_port, fence_read_port=host.domain.interstep_fence_read_port)
    facade = _compose_event_assignment_runtime_facade(resolved_assignment_profile=host.profile,
        runtime_domain=host.domain, synchronous_runtime=runtime)
    resources['integration_facade'] = facade
    recorder.result.update(integration_case=PROFILE_NAME, learning_profile=profile_manifest(),
        case_work_pass=False, complete_loop_result='NOT_REACHED',
        policy_quality='NOT_EVALUATED_FRESH_NETWORK',
        learning_data_lifetime='canonical in-memory evidence only; JSON is not reloadable training data',
        no_learning_update_authorized=True)
    trace_path = args.output_dir / 'learning_execution_trace.jsonl'
    recorder.result['learning_trace_path'] = str(trace_path)
    with trace_path.open('x', encoding='utf-8', newline='\n') as trace:
        def append_trace(row):
            trace.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
            trace.flush()
        try:
            summary = collect_learning_episodes(host=host, facade=facade, trace_sink=append_trace, recorder=recorder)
            recorder.result['learning_collection'] = summary
            recorder.result.update(schema_dimensions={'actor': 145, 'critic': 143},
                                   validation_layers={'SETUP_AND_MAPPING': 'PASS'})
            histories = summary['terminal_history']
            pending = host.domain.terminal_consumer_port.capture_pending_terminal_artifacts()
            verify_business(host, histories, pending)
            recorder.result.update(terminal_history=histories,
                terminal_transport=dict(historical_rows=len(histories), pending_slots_after_facade=len(pending),
                                        ack_completed=not pending),
                current_after_reset=publication_summary(facade.read_current()))
            custody = [r.pending.custody for r in host.adapter.history if r.pending.custody is not None]
            if len(custody) != 8 or any(c.rgba.flags.writeable for c in custody):
                raise DriveCheckError('learning_custody', 'Eight immutable captures must survive both logical rebuilds')
            recorder.result['custody_after_rebuild'] = dict(count=8, all_readonly=True,
                rgba_sha256=[hashlib.sha256(c.rgba.tobytes()).hexdigest() for c in custody])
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
                if (len(identities) != 5 or any(row != identities[0] for row in identities)
                        or backend['max_requests'] != 4
                        or any(counts.get(key) != number for key, number in (('prepare_calls', 1),
                            ('initialize_calls', 1), ('begin_calls', 4), ('off_confirmed_count', 4),
                            ('retire_effective_count', 4), ('release_effective_count', 1)))
                        or release.get('complete') is not True or release.get('errors') != []):
                    raise DriveCheckError('learning_resources', 'Retained Camera lifetime or resource release differs',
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
            phase_saved(recorder, 'learning_collection_completed', transitions=host.total_transitions,
                        completed_episodes=2, requests=len(host.claims), optimizer_updates=0)
        except BaseException as exc:
            reason = classify_failure(exc)
            if reason == 'POLICY_EXECUTION_ABORT':
                reason = 'LEARNING_COLLECTION_ABORT'
            recorder.result.update(case_classification=reason, complete_loop_result='FAIL', learning_stop_reason=reason)
            try:
                preserve_learning_failure(host, args, recorder)
            except Exception as diagnostic:
                recorder.secondary(diagnostic, 'learning_failure_diagnostics')
            recorder.save()
            raise


def main():
    return capture_main(capture_runner=run_learning, configure_parser=configure_parser,
        pre_app_validator=validate_case, success_label=PASS, entry_source=__file__,
        completion_label=lambda result: result['case_classification'])


if __name__ == '__main__':
    raise SystemExit(main())

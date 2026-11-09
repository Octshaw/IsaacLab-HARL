"""Design-only probe: actual mobile Camera/FSM, synthetic device/events/binding.

No App, image acquisition, lifecycle transition, or physical hold is claimed.
This reproduces the current pre-ON cancellation gap without relaxing checks.
"""
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
import json
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'scripts/environments'), str(ROOT / 'source/isaaclab_tasks/test')]
from test_cr12_shared_requests_camera import SharedCameraFixture, old_camera_event


def main():
    f = SharedCameraFixture(build_bridge=False)
    result = {'evidence': 'CPU_REAL_CAMERA_SOFTWARE_SYNTHETIC_DEVICE_EVENTS_BINDING',
              'production_modified': False, 'native': False, 'checks': []}
    try:
        ids = dict(goal_id='SYNTHETIC_h2_goal', attempt_id='SYNTHETIC_app',
                   capture_id='SYNTHETIC_h2_capture', env_id=0, robot_id=0,
                   agent_id='cr12_0', task_id=0, claim_id=1, claim_token=1,
                   episode_generation=0, run_instance_id='SYNTHETIC_h2_camera')
        binding = SimpleNamespace(**ids, summary=lambda: dict(ids))
        proof = f.team.preclaim(0, 0, boundary={'physics_step': 12}, hold_verified=True)
        f.team.bind(0, binding, proof)
        f.team.start_positioning(0, 0.)
        owner, request = f.team.owners[0], f.team.requests[0]
        before = f.team.boundary_facts(0, binding)
        assert before['off_confirmed'] and before['no_pending_data'] and before['resource_healthy']
        assert owner._request is None and request.capture_boundary is None

        def rejection(label):
            try:
                owner.eligible_to_retire(f.team.ids[0], hold_verified=True)
            except Exception as exc:
                assert getattr(exc, 'category', None) == 'camera_capture_identity', repr(exc)
                result['checks'].append(dict(check=label, rejection=exc.category, message=str(exc)))
            else:
                raise AssertionError('Current unstarted bound request unexpectedly eligible')

        rejection('bound_pre_on_not_active_request')
        request.cancel(.1)
        f.team.request_off(0, .1)
        for index in range(1, 31):
            f.stream.emit(old_camera_event('/Render/SYNTHETIC_VIEWPORT', 200 + index,
                                          Fraction(6) + Fraction(index, 30)))
            f.team.observe_outer(index, .1 + index * .01)
        assert request.state == 'FAILED_OFF' and request.off_confirmed
        after = f.team.boundary_facts(0, binding)
        assert after['off_confirmed'] and after['no_pending_data']
        assert after['resource_healthy'] is False
        assert request.failure['category'] == 'CANCELLED'
        assert owner.peek_retained_snapshot()['errors'] == []
        rejection('off_confirmed_still_missing_active_request')
        result['checks'].append(dict(check='cancelled_fsm_conflated_with_device_health',
            request_failure=request.failure['category'], backend_errors=[], facts=after))
        result.update(pass_expected_gaps=True, before=before, after=after,
                      camera_on_request_count=len(owner._requests),
                      request_state=request.state, off_opportunities=owner._off['opportunity_count'],
                      image_present=owner.peek_retained_snapshot()['raw_copy_present'],
                      binding_scope='synthetic Camera binding only; no Claim or authority substituted')
    finally:
        f.team.release()
    target = Path(__file__).resolve().parents[1] / 'camera_boundary_cpu.json'
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()

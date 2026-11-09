"""Isolated design candidate, not production wiring or native evidence.

Run original CommandIntegrator, NumPy DLS and PoseMonitor against an explicit
ideal command-following CPU plant. No ownership, Camera or simulator is mocked
as passed here; the separate business seam owns those checks.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/environments'))
import _cr12_pose_control as pc
from _cr12_pose_continuation import FrozenPoseSegment
from _cr12_task_station_planar_handoff import numpy_dls_actual
from _cr12_shared_speed_margin_profile import load_scenario
from _cr12_mobile_base import se2_pose
from _cr12_single_view_capture import check_arrived_hold, CaptureRequestError


def source(model, q, dq, base):
    """Explicit CPU FK/Jacobian stimulus, never labelled native acquisition."""
    com = np.tile(np.array([.01, .02, .03]), (7, 1))
    return dict(q=q.copy(), dq=dq.copy(), body_poses=model.forward(q, base),
        jacobian=model.jacobians(q, base, com[-1])[0], com_local=com,
        layout='carrier_floating', identity=dict(
            body_paths=['/CPU/' + v for v in pc.BODY_NAMES],
            joint_paths=['/CPU/' + v for v in pc.JOINT_NAMES],
            fixed_base=False, body_indices=list(range(7)), joint_indices=list(range(6))))


def run(case, model, scenario, q0):
    base = se2_pose(*scenario.station(0, 0))
    goal = scenario.world_goal(0)
    q, dq = q0.copy(), np.zeros(6)
    control = pc.CommandIntegrator(q0)
    controller_identity = id(control)
    initial_anchor = control.initial_q.copy()
    segment = FrozenPoseSegment(pc.scanner_from_ee(model.forward(q, base)['link_6']), goal)
    monitor = pc.PoseMonitor()
    limited_q_ik = control.previous.astype(float)
    limited_q_ik[1] += np.radians(.5)
    max_position = max_angle = max_step = max_speed = 0.
    failed = None
    first_outside = None
    for n in range(1, 961):
        sample = source(model, q, dq, base)
        reference = segment.reference(n * pc.DT)
        limited = case == 'persistent' or case == 'short' and n <= 60
        q_ik = limited_q_ik if limited else numpy_dls_actual(sample, reference, model)[0]
        previous = control.previous.copy()
        proposal = control.propose(q, dq, q_ik)
        # Explicit CPU setter/readback substitute: no omitted submission is
        # reported as native; commit checks exact submitted float32 arrays.
        submitted_q, submitted_dq = proposal.q.copy(), proposal.dq.copy()
        control.commit(proposal, submitted_q, submitted_dq)
        q = submitted_q.astype(float)
        dq = (q - previous.astype(float)) / pc.DT
        max_step = max(max_step, float(np.max(np.abs(q - previous))))
        max_speed = max(max_speed, float(np.max(np.abs(dq))))
        scanner = pc.scanner_from_ee(model.forward(q, base)['link_6'])
        pe, ae = pc.pose_error(scanner, goal)
        max_position, max_angle = max(max_position, pe), max(max_angle, ae)
        if first_outside is None and (pe > pc.POSITION_TOLERANCE or ae > pc.ANGLE_TOLERANCE):
            first_outside = n
        try:
            feedback = monitor.observe(n, n * pc.DT, scanner, reference, goal, dq)
        except pc.PoseCheckError as error:
            failed = dict(category=error.category, message=str(error), details=error.details)
            feedback = dict(monitor.last_sample)
            break
        if monitor.reached:
            break
    if case == 'persistent':
        assert failed is not None and failed['category'] == 'NO_PROGRESS', failed
        assert n == 600 and not monitor.reached and first_outside < 480
    else:
        assert failed is None and monitor.reached, failed
    result = dict(case=case, steps=n, business_s=n*pc.DT, final_feedback=feedback,
        failure=failed, initial_goal_error=pc.pose_error(segment.initial, goal),
        first_outside_arrival_step=first_outside,
        max_position_error_m=max_position, max_orientation_error_rad=max_angle,
        max_submitted_step_rad=max_step, max_command_speed_rad_s=max_speed,
        high_level_goal_unchanged=np.array_equal(goal, scenario.world_goal(0)),
        reference_limit_q_rad=limited_q_ik.tolist(), final_q_rad=q.tolist())
    if case == 'persistent':
        q_hold = control.previous.astype(float).copy()
        hold_generation = control.generation
        hold_steps = []
        # The failed monitor remains latched as attempt history. It is not
        # reset/reused to claim scan arrival; cancellation uses a new purpose.
        monitor_failure = monitor.failure
        hold_scanner = pc.scanner_from_ee(model.forward(q_hold, base)['link_6'])
        try:
            check_arrived_hold(*pc.pose_error(pc.scanner_from_ee(model.forward(q, base)['link_6']), goal), dq)
        except CaptureRequestError as error:
            assert error.category == 'CAPTURE_HOLD_LOST'
            scan_hold_rejected = error.category
        else:
            raise AssertionError('Old scan-target hold must reject this stalled state')
        for _ in range(12):
            previous = control.previous.copy()
            proposal = control.propose(q, dq, q_hold)
            control.commit(proposal, proposal.q.copy(), proposal.dq.copy())
            q = proposal.q.astype(float); dq = (q - previous.astype(float)) / pc.DT
            control.check_actual(q, dq)
            check_arrived_hold(*pc.pose_error(pc.scanner_from_ee(model.forward(q, base)['link_6']), hold_scanner), dq)
            hold_steps.append(float(np.max(np.abs(q - previous))))
        assert id(control) == controller_identity
        assert np.array_equal(control.initial_q, initial_anchor)
        assert control.generation == hold_generation + 12
        assert monitor.failure is monitor_failure and not monitor.reached
        result['cancel_hold_numeric'] = dict(
            reference_source='last actually submitted/committed command at the consumed failure boundary',
            reference_q_rad=q_hold.tolist(), same_controller=True, same_trust_anchor=True,
            generation_before=hold_generation, generation_after=control.generation,
            maximum_command_discontinuity_rad=max(hold_steps),
            actual_velocity_max=float(np.max(np.abs(dq))),
            old_scan_goal_hold_rejected=scan_hold_rejected,
            original_hold_numeric_checks_pass_with_cancel_reference=True,
            scan_failure_latch_preserved=True,
            physical_hold_proven=False, cancel_phase_production_supported=False)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--output', required=True);args=p.parse_args()
    scenario=load_scenario()
    raw=json.loads(scenario.raw.decode('utf-8-sig'))
    model=pc.KinematicModel.from_derived_urdf(ROOT / raw['derived_urdf'])
    q0=np.array(raw['tasks'][0]['nominal_q_radians'],dtype=float)
    assert np.array_equal(q0,raw['tasks'][1]['nominal_q_radians'])
    rows=[run(case,model,scenario,q0) for case in ('normal','short','persistent')]
    # Existing production monitor's hard physical guard retains precedence.
    hard=pc.PoseMonitor()
    try:
        hard.observe(1,pc.DT,np.eye(4),np.eye(4),np.eye(4),np.full(6,.251))
    except pc.PoseCheckError as error:
        assert error.category=='PHYSICS_GUARD';hard_guard=error.category
    else:raise AssertionError('hard actual guard was weakened')
    result=dict(evidence_level='ISOLATED_SOURCE_CPU_CANDIDATE_IDEAL_PLANT_NOT_NATIVE',
        production_modified=False, selected_pair=[0,0], selected_phase='ARM_POSITIONING before Camera ON',
        intervention='task-stage fixed joint_2 +0.5 degree reference offset from entry last committed q',
        intervention_scope='only selected pair task-positioning; persists across release and excludes predeclared cancel/transport phases',
        normal_q_t1_equals_t0=True, short_intervention_steps=60,
        original_monitor=dict(reference_s=4.,progress_window_s=1.,minimum_decrease_fraction=.1,
            position_tolerance_m=.002,angle_tolerance_rad=pc.ANGLE_TOLERANCE,
            divergence_position_m=.03,divergence_angle_rad=float(np.radians(5)),divergence_steps=12),
        hard_guard=hard_guard, results=rows,
        limits=['ideal CPU command following, no native inertia or PD behavior',
            'no source, contact, geometry, Camera, authority or physical-clear qualification',
            'candidate cancellation phases are not yet accepted by production session/consumers'])
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(pass_all=True,results=[dict(case=r['case'],steps=r['steps'],
        failure=r['failure'],max_position_error_m=r['max_position_error_m'],
        max_orientation_error_rad=r['max_orientation_error_rad']) for r in rows]),ensure_ascii=False))


if __name__=='__main__':main()

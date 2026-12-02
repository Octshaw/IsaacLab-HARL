"""CPU contracts for time-aligned route previews, including the mounted carrier."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]/'scripts/environments'))
import _cr12_pose_control as pc
from _cr12_asset_math import BODY_NAMES
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_scene import _carrier_side_boxes
from _cr12_route_compatibility import compare_routes, route_envelope
from _cr12_transport_envelope import DEFAULT_URDF


def context(root):
    bodies = list(BODY_NAMES) + ['agv', 'link_2', 'link_6']
    shapes = [dict(path=f'{root}/{body}/shape{i}', body=body, local_bbox_min=[-.03]*3,
                   local_bbox_max=[.03]*3) for i, body in enumerate(bodies)]
    return dict(info=dict(colliders=shapes, body_paths=dict(agv=root+'/agv')),
                configuration=SimpleNamespace(CONTACT_OFFSET=.002),
                model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF))


def pose(x, y, yaw=0):
    return se2_pose(x, y, .053, yaw)


def sample(ctx, carrier, mount=None, q=None):
    q = np.zeros(6) if q is None else q
    base = carrier if mount is None else carrier @ mount
    return dict(q=q, body_poses=ctx['model'].forward(q, base), carrier=dict(pose=carrier))


def route(name, path):
    ctx = context('/World/'+name)
    return route_envelope(ctx, sample(ctx, path[0]), path[1:])


def test_staggered_crossing_remaining_reference_and_terminal_occupancy():
    xs = list(range(-3, 4))
    a = route('A', [pose(x, 0) for x in xs])
    b = route('B', [pose(0, y) for y in xs])
    together = compare_routes(a, b, all_conflicts=True)
    assert not together['compatible']
    assert together['first_conflict']['interval'] == 2
    assert together['conflict_ranges'] == [[2, 3]]
    assert compare_routes(a, b, right_delay=6)['compatible']
    past = route('A', [pose(2, 0), pose(3, 0)])
    assert compare_routes(past, b)['compatible']
    parked = route('A', [pose(-2, 0), pose(0, 0)])
    blocked = compare_routes(parked, b, right_delay=6)
    assert not blocked['compatible'] and blocked['first_conflict']['interval'] == 8


def test_different_mixed_variants_and_unmoved_third_peer():
    a = route('A', [pose(0, 0), pose(-2, 0)])
    b = route('B', [pose(2, 0), pose(0, 0)])
    witness = compare_routes(a, b)['first_conflict']
    assert (witness['left_variant'], witness['right_variant']) == ('actual', 'endpoint')
    assert compare_routes(b, route('C', [pose(2, 3)]))['compatible']
    assert not compare_routes(b, route('C', [pose(0, 0)]))['compatible']


def test_every_box_matches_production_under_measured_mount_and_joint_hold():
    ctx = context('/World/A')
    mount = pose(.004, -.002, .015)
    start = pose(.8, -.3, 3.10)
    targets = [pose(1., -.2, -3.13), pose(.7, .1, -3.01)]
    q = np.full(6, .018)
    hold = np.array([.03, .09, -.02, -.003, .01, -.03])
    actual = sample(ctx, start, mount, q)
    # The first actual side must use measured link feedback, even if it differs from FK.
    actual['body_poses']['link_2'][2, 3] += .00025
    env = route_envelope(ctx, actual, targets, transport_q=hold)
    previous = actual
    for k, target in enumerate(targets, 1):
        p0, w0 = pc.pose_to_wxyz(previous['carrier']['pose'])
        p1, w1 = pc.pose_to_wxyz(target)
        quat = w0 + (w1 if w0@w1 >= 0 else -w1)
        midpoint = pc.pose_from_wxyz((p0+p1)*.5, quat/np.linalg.norm(quat))
        rows = (previous, sample(ctx, midpoint, mount, (previous['q']+hold)*.5),
                sample(ctx, target, mount, hold))
        for v, row in enumerate(rows):
            boxes = _carrier_side_boxes(ctx, row)
            np.testing.assert_allclose(env.lower[k, v], [lo for lo, _ in boxes], atol=2e-14, rtol=0)
            np.testing.assert_allclose(env.upper[k, v], [hi for _, hi in boxes], atol=2e-14, rtol=0)
        previous = rows[-1]
    assert not env.lower.flags.writeable
    np.testing.assert_array_equal(env.lower[-1, 0], env.lower[-2, 2])
    assert env.preparation_s > 0 and env.nbytes > 0

    # A transport hold at rest can still command a joint different from feedback.
    parked = route_envelope(ctx, actual, transport_q=hold)
    for v, row in enumerate((actual, sample(ctx, start, mount, (q+hold)*.5), sample(ctx, start, mount, hold))):
        boxes = _carrier_side_boxes(ctx, row)
        for index in (0, -1):
            np.testing.assert_allclose(parked.lower[index, v], [lo for lo, _ in boxes], atol=2e-14, rtol=0)
            np.testing.assert_allclose(parked.upper[index, v], [hi for _, hi in boxes], atol=2e-14, rtol=0)
        np.testing.assert_array_equal(env.lower[0, v], parked.lower[0, v])


def test_distinct_instances_and_existing_margin_required():
    a = route('A', [pose(0, 0)])
    with pytest.raises(ValueError, match='distinct'):
        compare_routes(a, a)
    ctx = context('/World/B')
    ctx['configuration'].CONTACT_OFFSET = .001
    with pytest.raises(RuntimeError, match='margin'):
        route_envelope(ctx, sample(ctx, pose(0, 0)))


def test_known_first_feedback_projection_only_against_same_hypothesis():
    class LinearFixture:
        def forward(self, q, base):
            links = {name:base.copy() for name in BODY_NAMES}
            links['link_6'][:3, 3] += [q[0], 10., 0.]
            return links

    def side(name, x, nominal_offset, projected_offset):
        ctx = context('/World/'+name)
        ctx['model'] = LinearFixture()
        c = pose(x, 0)
        return route_envelope(ctx, sample(ctx, c), [c, c, c],
                              transport_q=np.array([nominal_offset]+[0.]*5),
                              projected_q=np.array([projected_offset]+[0.]*5))

    # Current scanner centers x=(0,4); nominal endpoints=(-1,2) and
    # immediate projected endpoints=(2,6) both pass their own mixed guards.
    left = side('A', 0, -1, 2)
    right = side('B', 4, -2, 2)
    assert compare_routes(left, right)['compatible']
    # Change only the first right feedback projection. The projected×projected
    # conflict must be found and must expire after the actual first interval.
    blocked = compare_routes(left, side('B', 4, -2, -2), all_conflicts=True)
    assert blocked['first_conflict']['basis'] == 'current_feedback_projection'
    assert blocked['first_conflict']['interval'] == 0
    assert blocked['conflict_ranges'] == [[0, 0]]

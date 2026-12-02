"""Time-aligned nominal transport occupancy in the existing mounted CR12 AABB contract.

The current measured body poses are authoritative at the starting boundary. Future
arm geometry assumes the supplied transport joint hold. The actual per-post guards
still consume fresh measurements, including joint feedback and scanner geometry.
"""
from __future__ import annotations

from dataclasses import dataclass
import itertools
from time import perf_counter

import numpy as np
from scipy.spatial.transform import Rotation

from _cr12_multi_robot_scene import mounted
from _cr12_runtime_support import _mesh_side_boxes


@dataclass(frozen=True, eq=False)
class RouteEnvelope:
    root: str
    shapes: tuple
    packets: int
    lower: np.ndarray
    upper: np.ndarray
    coarse_lower: np.ndarray
    coarse_upper: np.ndarray
    projected: RouteEnvelope | None
    preparation_s: float

    @property
    def nbytes(self):
        storage = sum(a.nbytes for a in (self.lower, self.upper, self.coarse_lower, self.coarse_upper))
        return storage + (0 if self.projected is None else self.projected.nbytes)


def _corners(lo, hi):
    return np.array(list(itertools.product(*zip(lo, hi))), dtype=float)


def _box_series(carriers, mount, link_fk, colliders):
    """Vectorize the production eight-corner world AABBs at a fixed arm hold."""
    base = carriers @ mount
    lower = np.empty((len(base), len(colliders)+1, 3))
    upper = np.empty_like(lower)
    for i, item in enumerate(colliders):
        poses = base @ link_fk[item['body']]
        corners = _corners(item['local_bbox_min'], item['local_bbox_max'])
        world = corners @ poses[:, :3, :3].transpose(0, 2, 1) + poses[:, None, :3, 3]
        lower[:, i] = world.min(axis=1) - mounted.OFFSET
        upper[:, i] = world.max(axis=1) + mounted.OFFSET
    center = np.eye(4)
    center[:3, 3] = mounted.SHAPE_CENTER
    poses = carriers @ center
    cube = _corners([-mounted.SIZE/2]*3, [mounted.SIZE/2]*3)
    world = cube @ poses[:, :3, :3].transpose(0, 2, 1) + poses[:, None, :3, 3]
    lower[:, -1] = world.min(axis=1) - mounted.OFFSET
    upper[:, -1] = world.max(axis=1) + mounted.OFFSET
    return lower, upper


def _midpoints(previous, targets):
    """Same shortest-arc normalized quaternion sum as validate_team_candidates."""
    rotations = Rotation.from_matrix(np.concatenate((previous[:1], targets))[:, :3, :3]).as_quat()
    q0, q1 = rotations[:-1], rotations[1:].copy()
    q1[np.sum(q0*q1, axis=1) < 0] *= -1
    mid = targets.copy()
    mid[:, :3, :3] = Rotation.from_quat(q0+q1).as_matrix()
    mid[:, :3, 3] = (previous[:, :3, 3]+targets[:, :3, 3])*.5
    return mid


def route_envelope(ctx, sample, carrier_targets=(), *, transport_q=None, projected_q=None):
    """Prepare one read-only side from a source sample and precisely its remaining packets."""
    started = perf_counter()
    source = np.asarray(sample['carrier']['pose'], dtype=float)
    targets = np.asarray(carrier_targets, dtype=float)
    if targets.shape == (0,):
        targets = np.empty((0, 4, 4))
    if targets.shape[1:] != (4, 4) or not np.isfinite(targets).all():
        raise ValueError('Expected a finite sequence of compiled carrier transforms')
    root = ctx['info']['body_paths']['agv'].rsplit('/', 1)[0]
    colliders = ctx['info']['colliders']
    actual = _mesh_side_boxes(dict(ctx, prim_path=root), sample['body_poses'])
    geometry = ctx.get('geometry', ctx['info'])
    carrier_shape = geometry.get('instance_paths', {}).get('shape', 'mounted carrier cube')
    shapes = tuple(row[0]['path'] for row in actual) + (carrier_shape,)
    q0 = np.asarray(sample['q'], dtype=float)
    hold = q0 if transport_q is None else np.asarray(transport_q, dtype=float)
    model = ctx['model']
    mount = np.linalg.inv(source) @ sample['body_poses']['agv']
    hold_fk = model.forward(hold, np.eye(4))
    midpoint_fk = hold_fk if np.array_equal(q0, hold) else model.forward((q0+hold)*.5, np.eye(4))
    parked = _box_series(source[None], mount, hold_fk, colliders)
    parked_mid = parked if midpoint_fk is hold_fk else _box_series(source[None], mount, midpoint_fk, colliders)
    n = len(targets)
    lower = np.empty((n+2, 3, len(shapes), 3))
    upper = np.empty_like(lower)
    for side, boxes, middle, column in ((lower, parked[0], parked_mid[0], 1),
                                        (upper, parked[1], parked_mid[1], 2)):
        side[0] = boxes[0]
        side[0, 0, :-1] = [row[column] for row in actual]
        side[0, 1] = middle[0]
    if n:
        previous = np.concatenate((source[None], targets[:-1]))
        mid = _midpoints(previous, targets)
        middles = _box_series(mid, mount, hold_fk, colliders)
        if midpoint_fk is not hold_fk:
            first_mid = _box_series(mid[:1], mount, midpoint_fk, colliders)
            for side, first in zip(middles, first_mid):
                side[0] = first[0]
        ends = _box_series(targets, mount, hold_fk, colliders)
        for side, middle, end in zip((lower, upper), middles, ends):
            side[1:n+1, 1] = middle
            side[1:n+1, 2] = end
            side[1, 0] = side[0, 0]
            side[2:n+1, 0] = end[:-1]
            side[-1] = end[-1]
    else:
        lower[-1], upper[-1] = lower[0], upper[0]
    coarse_lower = lower.min(axis=(1, 2))
    coarse_upper = upper.max(axis=(1, 2))
    for arr in (lower, upper, coarse_lower, coarse_upper):
        arr.setflags(write=False)
    # FormalServoTeam also validates the known q/dq projection over the immediate
    # physics interval. No later feedback velocities exist at this boundary.
    projected = None
    if projected_q is not None:
        projected = route_envelope(ctx, sample, targets[:1], transport_q=projected_q)
    return RouteEnvelope(root, shapes, n, lower, upper, coarse_lower, coarse_upper, projected, perf_counter()-started)


def _gaps(left, right, li, ri):
    alo, ahi = left.lower[li][:, :, None, :, None], left.upper[li][:, :, None, :, None]
    blo, bhi = right.lower[ri][:, None, :, None, :], right.upper[ri][:, None, :, None, :]
    return np.maximum(alo-bhi, blo-ahi).max(axis=-1)


def _witness(left, right, gaps, tick, basis):
    names = ('actual', 'midpoint', 'endpoint')
    v, w, i, j = np.argwhere(gaps < 0)[0]
    return dict(interval=tick, left_variant=names[v], right_variant=names[w],
                left_shape=left.shapes[i], right_shape=right.shapes[j], basis=basis,
                gap_m=float(gaps[v,w,i,j]))


def compare_routes(left, right, *, left_delay=0, right_delay=0, all_conflicts=False):
    """Check every simultaneous mixed pair; delay and terminal dwell use stationary occupancy.

    The interval ordinal is measured from the common current feedback boundary.
    The hold after the latest packet persists under this fixed reference assumption.
    """
    started = perf_counter()
    if left.root == right.root:
        raise ValueError('Two distinct mounted instances required')
    for delay in (left_delay, right_delay):
        if type(delay) is not int or delay < 0:
            raise ValueError('Launch delay must be a nonnegative physics interval count')
    count = max(left_delay + left.packets, right_delay + right.packets) + 1
    ticks = np.arange(count)
    li = np.clip(ticks-left_delay+1, 0, left.packets+1)
    ri = np.clip(ticks-right_delay+1, 0, right.packets+1)
    coarse_gap = np.maximum(left.coarse_lower[li]-right.coarse_upper[ri],
                            right.coarse_lower[ri]-left.coarse_upper[li]).max(axis=-1)
    candidates = np.flatnonzero(coarse_gap < 0)
    broad_s = perf_counter()-started
    first = None
    ranges = []
    checked = 0
    projected_checked = 0
    if (left.projected is None) != (right.projected is None):
        raise ValueError('Both sides must use the same team projection contract')
    if left.projected is not None:
        a, b = left.projected, right.projected
        i, j = int(left_delay == 0), int(right_delay == 0)
        if np.maximum(a.coarse_lower[i]-b.coarse_upper[j], b.coarse_lower[j]-a.coarse_upper[i]).max() < 0:
            projected_checked = 1
            gaps = _gaps(a, b, [i], [j])[0]
            if (gaps < 0).any():
                first = _witness(a, b, gaps, 0, 'current_feedback_projection')
                ranges.append([0, 0])
    for window in range(0, len(candidates), 32):
        if first is not None and not all_conflicts:
            break
        # Bound transient memory independently of the length of either route.
        times = candidates[window:window+32]
        gaps = _gaps(left, right, li[times], ri[times])
        checked += len(times)
        bad = gaps < 0
        for k in np.flatnonzero(bad.any(axis=(1, 2, 3, 4))):
            tick = int(times[k])
            if first is None:
                first = _witness(left, right, gaps[k], tick, 'transport_reference')
            if not all_conflicts:
                break
            if ranges and ranges[-1][1] == tick:
                continue
            if ranges and ranges[-1][1]+1 == tick:
                ranges[-1][1] = tick
            else:
                ranges.append([tick, tick])
    result = dict(compatible=first is None, first_conflict=first, interval_count=count,
                  broad_candidates=len(candidates), fine_intervals=checked, broad_s=broad_s,
                  projected_fine_intervals=projected_checked, comparison_s=perf_counter()-started)
    if all_conflicts:
        result['conflict_ranges'] = ranges
    return result

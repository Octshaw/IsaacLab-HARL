"""Temporary CR12 station restrictions at a common team observation boundary.

Only the AGV at its assigned station is compulsory for every measurement. Arm
poses evolve during positioning and departure. Include measured peer links
and the Carrier cube, but do not reserve a speculative arm or route sweep.
"""
from dataclasses import dataclass

import numpy as np

from _cr12_mobile_base import se2_pose
from _cr12_mounted_transfer_scene import OFFSET, _bounds
from _cr12_multi_robot_scene import _carrier_side_boxes


@dataclass(frozen=True)
class SpatialOccupancy:
    blocked: np.ndarray
    reasons: dict


@dataclass(frozen=True)
class SpatialObservation(SpatialOccupancy):
    station_xy: np.ndarray
    reserved_station: np.ndarray
    start_disk: np.ndarray
    aabb_min: np.ndarray
    disks: np.ndarray
    mover_radius: float

    def target_gaps(self, legal):
        """Compute goal disk minima only for current legal new-task edges."""
        legal = np.asarray(legal, dtype=bool)
        values = np.zeros((*legal.shape, 3))
        values[legal, :2] = self.aabb_min[legal]
        for robot in np.flatnonzero(legal.any(axis=1)):
            peers = self.disks[np.arange(len(self.disks)) != robot]
            if len(peers):
                centers = self.station_xy[robot, legal[robot]]
                distances = np.linalg.norm(centers[:, None] - peers[None, :, :2], axis=-1)
                values[robot, legal[robot], 2] = (distances - self.mover_radius - peers[:, 2]).min(axis=1)
        return values


def _separation(left, right):
    """Largest signed separating-axis gap for each expanded AABB pair."""
    return (np.maximum(left[..., 0, :] - right[..., 1, :],
                       right[..., 0, :] - left[..., 1, :]).max(axis=-1))


def _overlaps(left, right):
    """Touching at exactly zero remains allowed by the production guard."""
    return _separation(left, right) < 0


class CR12SpatialAllocation:
    def __init__(self, scenario, team_context):
        robots = team_context['robots']
        self.shape = (scenario.robot_count, scenario.task_count)
        if len(robots) != scenario.robot_count:
            raise ValueError('Station and composed robot count differ')
        self._contexts = []
        self._base_parts = []
        self._tasks = []
        self._index = []
        self._stations = []
        self.station_xy = np.zeros((*self.shape, 2))
        for robot, context in enumerate(robots):
            # Keep only geometry needed by the numerical guard, never native handles.
            colliders = tuple({key: item[key] for key in ('local_bbox_min', 'local_bbox_max', 'body')}
                              for item in context['info']['colliders'])
            self._contexts.append({'info': {'colliders': colliders}})
            base = [item for item in colliders if item['body'] == 'agv']
            self._base_parts.append([i for i, item in enumerate(colliders) if item['body'] == 'agv'])
            if not base:
                raise ValueError('Station comparison requires authored AGV colliders')
            tasks = tuple(scenario.legal_tasks(robot))
            boxes = np.empty((len(tasks), len(base), 2, 3), dtype=np.float64)
            for idx, task in enumerate(tasks):
                station = scenario.station(robot, task)
                self.station_xy[robot, task] = station[:2]
                pose = se2_pose(*station)
                for part, item in enumerate(base):
                    lo, hi = _bounds(item['local_bbox_min'], item['local_bbox_max'], pose)
                    boxes[idx, part] = (lo - OFFSET, hi + OFFSET)
            boxes.setflags(write=False)
            self._tasks.append(tasks)
            self._index.append({task: idx for idx, task in enumerate(tasks)})
            self._stations.append(boxes)
        self.station_xy.setflags(write=False)

    def _station(self, robot, task):
        return self._stations[robot][self._index[robot][task]]

    def conflicts(self, robot, task, peer, peer_task):
        return bool(_overlaps(self._station(robot, task)[:, None], self._station(peer, peer_task)).any())

    def _check_clock(self, samples):
        if len(samples) != self.shape[0] or len({tuple(s['clock']) for s in samples}) != 1:
            raise ValueError('Spatial occupancy requires one common observed team clock')

    def occupied_by(self, samples, robot, task):
        """Measured peers currently overlapping a single proposed station."""
        self._check_clock(samples)
        station = self._station(robot, task)[:, None]
        return tuple(peer for peer, sample in enumerate(samples) if peer != robot
                     and _overlaps(station, np.asarray(_carrier_side_boxes(self._contexts[peer], sample))).any())

    def parked_base_blockers(self, samples, base_eligibility):
        """Identify measured rigid-base blockers after the caller establishes an all-idle wait."""
        self._check_clock(samples)
        base = np.asarray(base_eligibility)
        if base.dtype != bool or base.shape != self.shape:
            raise ValueError('Expected actual boolean base eligibility')
        parts = [np.asarray(_carrier_side_boxes(ctx, sample))[indexes]
                 for ctx, sample, indexes in zip(self._contexts, samples, self._base_parts, strict=True)]
        blockers = {}
        for robot, task in zip(*np.nonzero(base)):
            station = self._station(robot, task)[:, None]
            peers = tuple(peer for peer, boxes in enumerate(parts) if peer != robot and _overlaps(station, boxes).any())
            if peers:
                blockers[int(robot), int(task)] = peers
        return blockers

    def snapshot(self, samples, current_tasks, *, observation=False):
        """Re-evaluate only unbound rows; ownership comes from this OPEN's publication."""
        m, _ = self.shape
        self._check_clock(samples)
        if len(current_tasks) != m:
            raise ValueError('Spatial occupancy requires one ownership row per robot')
        targets = [None if task is None or int(task) == -1 else self._station(r, int(task))
                   for r, task in enumerate(current_tasks)]
        reasons = {}
        blocked = np.zeros(self.shape, dtype=bool)
        if observation:
            minima = np.full((*self.shape, 2), np.inf)
        if any(target is None for target in targets):
            actual = [np.asarray(_carrier_side_boxes(ctx, sample))
                      for ctx, sample in zip(self._contexts, samples, strict=True)]
            for robot, stations in enumerate(self._stations):
                if targets[robot] is not None:
                    continue
                for peer, observed in enumerate(actual):
                    if peer == robot:
                        continue
                    sources = [('actual', observed)]
                    if targets[peer] is not None:
                        sources.append(('accepted_station', targets[peer]))
                    for kind, boxes in sources:
                        separation = _separation(stations[:, :, None], boxes)
                        if observation:
                            gap = separation.min(axis=(1, 2))
                            channel = 0 if kind == 'actual' else 1
                            idxs = list(self._tasks[robot])
                            minima[robot, idxs, channel] = np.minimum(minima[robot, idxs, channel], gap)
                            hits = gap < 0
                        else:
                            hits = (separation < 0).any(axis=(1, 2))
                        for idx in np.flatnonzero(hits):
                            task = self._tasks[robot][idx]
                            blocked[robot, task] = True
                            reasons.setdefault((robot, task), []).append((peer, kind))
        blocked.setflags(write=False)
        reasons = {key: tuple(value) for key, value in reasons.items()}
        if not observation:
            return SpatialOccupancy(blocked, reasons)
        from _cr12_point_to_point import base_radius, measured_disk
        disks = np.asarray([measured_disk(sample) for sample in samples])
        mover_radius = base_radius()
        distances = np.linalg.norm(disks[:, None, :2] - disks[None, :, :2], axis=-1)
        gaps = distances - mover_radius - disks[:, 2]
        starts = gaps[~np.eye(m, dtype=bool)].reshape(m, m - 1)
        reserved = np.zeros((m, 3))
        for robot, task in enumerate(current_tasks):
            if targets[robot] is not None:
                reserved[robot] = [*self.station_xy[robot, int(task)], 1.]
        minima[np.isposinf(minima)] = 0.
        for array in (starts, reserved, minima, disks):
            array.setflags(write=False)
        return SpatialObservation(blocked, reasons, self.station_xy, reserved, starts, minima, disks, mover_radius)

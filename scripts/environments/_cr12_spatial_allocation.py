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


def _overlaps(left, right):
    """Production cross-mesh AABB rejection: touching at zero gap is allowed."""
    return (np.maximum(left[..., 0, :] - right[..., 1, :],
                       right[..., 0, :] - left[..., 1, :]).max(axis=-1) < 0)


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
                pose = se2_pose(*scenario.station(robot, task))
                for part, item in enumerate(base):
                    lo, hi = _bounds(item['local_bbox_min'], item['local_bbox_max'], pose)
                    boxes[idx, part] = (lo - OFFSET, hi + OFFSET)
            boxes.setflags(write=False)
            self._tasks.append(tasks)
            self._index.append({task: idx for idx, task in enumerate(tasks)})
            self._stations.append(boxes)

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

    def snapshot(self, samples, current_tasks):
        """Re-evaluate only unbound rows; ownership comes from this OPEN's publication."""
        m, _ = self.shape
        self._check_clock(samples)
        if len(current_tasks) != m:
            raise ValueError('Spatial occupancy requires one ownership row per robot')
        targets = [None if task is None or int(task) == -1 else self._station(r, int(task))
                   for r, task in enumerate(current_tasks)]
        reasons = {}
        blocked = np.zeros(self.shape, dtype=bool)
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
                        hits = _overlaps(stations[:, :, None], boxes).any(axis=(1, 2))
                        for idx in np.flatnonzero(hits):
                            task = self._tasks[robot][idx]
                            blocked[robot, task] = True
                            reasons.setdefault((robot, task), []).append((peer, kind))
        blocked.setflags(write=False)
        return SpatialOccupancy(blocked, {key: tuple(value) for key, value in reasons.items()})

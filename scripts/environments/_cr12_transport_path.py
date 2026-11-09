"""CPU-only fixed-circle admission of finite nominal piecewise-linear paths.

All obstacle heights are projected. This intentionally rejects some passages
above/below geometry; it neither plans detours nor creates physics obstacles.
The circle is centred at the agv LINK origin, never at the COM or box centre.
No controller, simulator, Camera or authority is imported or modified.
"""
from __future__ import annotations

from dataclasses import dataclass
import itertools
import math


def _vector(value, count, name):
    if isinstance(value, (str, bytes)):
        raise ValueError(f'{name}: expected {count} finite numbers')
    try:
        result = tuple(float(x) for x in value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f'{name}: expected {count} finite numbers') from exc
    if len(result) != count or not all(math.isfinite(x) for x in result):
        raise ValueError(f'{name}: expected {count} finite numbers')
    return result


def _bounds(lower, upper, name):
    lo, hi = _vector(lower, 3, name+' lower'), _vector(upper, 3, name+' upper')
    if any(a > b for a, b in zip(lo, hi)):
        raise ValueError(name+': inverted bounds')
    return lo, hi


def _label(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name+': explicit nonempty provenance required')
    return value


@dataclass(frozen=True)
class NavigationMargins:
    """Review candidates, not site calibration or new production parameters.

    Contact offsets are one robot plus one obstacle offset. Map error is a
    single pairwise uncertainty budget. Internal arm clearance is NOT re-added.
    The orientation term covers permitted roll/pitch error of tall geometry;
    arbitrary nominal yaw is already enclosed by the origin-centred circle.
    """
    base_position_m: float = 0.0005
    base_orientation_rad: float = 0.001
    robot_contact_m: float = 0.002
    obstacle_contact_m: float = 0.002
    map_geometry_error_m: float = 0.01

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError('Invalid navigation margin: '+name)
        if self.base_orientation_rad > math.pi:
            raise ValueError('Orientation bound must not exceed pi')


@dataclass(frozen=True)
class CircleFootprint:
    bounds_lower_B_m: tuple[float, float, float]
    bounds_upper_B_m: tuple[float, float, float]
    source: str
    margins: NavigationMargins = NavigationMargins()

    def __post_init__(self):
        lo, hi = _bounds(self.bounds_lower_B_m, self.bounds_upper_B_m, 'envelope')
        if any(a >= b for a, b in zip(lo, hi)):
            raise ValueError('Envelope needs positive extent on every axis')
        _label(self.source, 'envelope source')
        if type(self.margins) is not NavigationMargins:
            raise ValueError('Explicit NavigationMargins required')
        object.__setattr__(self, 'bounds_lower_B_m', lo)
        object.__setattr__(self, 'bounds_upper_B_m', hi)

    @property
    def radius_m(self):
        lo, hi = self.bounds_lower_B_m, self.bounds_upper_B_m
        return max(math.hypot(x, y) for x, y in itertools.product((lo[0], hi[0]), (lo[1], hi[1])))

    @property
    def radius_3d_m(self):
        return max(math.hypot(*point)
                   for point in itertools.product(*zip(self.bounds_lower_B_m, self.bounds_upper_B_m)))

    def diagnostics(self):
        m = self.margins
        angular = 2*self.radius_3d_m*math.sin(m.base_orientation_rad/2)
        extra = m.base_position_m+angular+m.robot_contact_m+m.obstacle_contact_m+m.map_geometry_error_m
        if not math.isfinite(self.radius_m+extra):
            raise ValueError('Footprint/margins exceed finite numeric range')
        return dict(frame='agv_link_B', units='m', centre_B_m=[0., 0.], source=self.source,
            bounds_lower_B_m=list(self.bounds_lower_B_m), bounds_upper_B_m=list(self.bounds_upper_B_m),
            uninflated_radius_m=self.radius_m, radial_3d_bound_m=self.radius_3d_m,
            margins_m=dict(base_translation=m.base_position_m, orientation_support=angular,
                robot_contact=m.robot_contact_m, obstacle_contact=m.obstacle_contact_m,
                map_geometry_error=m.map_geometry_error_m),
            total_extra_radius_m=extra, navigation_radius_m=self.radius_m+extra,
            nominal_yaw_allowance='all yaw; no additional yaw sweep inflation',
            internal_arm_margin_added_again=False,
            calibrated=False)


@dataclass(frozen=True)
class ObstacleBox:
    name: str
    lower_world_m: tuple[float, float, float]
    upper_world_m: tuple[float, float, float]
    source: str
    evidence_kind: str

    def __post_init__(self):
        _label(self.name, 'obstacle identity'); _label(self.source, 'obstacle source')
        if self.evidence_kind not in ('ACTUAL_MODEL_CPU_PROXY', 'SYNTHETIC_TEST', 'EXTERNAL_DECLARED_PROXY'):
            raise ValueError('Unknown obstacle evidence kind')
        lo, hi = _bounds(self.lower_world_m, self.upper_world_m, self.name)
        object.__setattr__(self, 'lower_world_m', lo)
        object.__setattr__(self, 'upper_world_m', hi)


@dataclass(frozen=True)
class ObstacleMap:
    obstacles: tuple[ObstacleBox, ...]
    source: str
    revision: str
    scope: str
    state: str = 'UNKNOWN'
    frame: str = 'world'
    units: str = 'm'
    explicit_empty_scene: bool = False

    def __post_init__(self):
        object.__setattr__(self, 'obstacles', tuple(self.obstacles))
        _label(self.source, 'map source'); _label(self.revision, 'map revision'); _label(self.scope, 'map scope')
        if any(type(item) is not ObstacleBox for item in self.obstacles):
            raise ValueError('Map requires declared ObstacleBox geometry')
        if len({item.name for item in self.obstacles}) != len(self.obstacles):
            raise ValueError('Duplicate obstacle identity')
        if self.state not in ('CURRENT_OFFLINE_SNAPSHOT', 'UNKNOWN', 'STALE'):
            raise ValueError('Invalid map freshness state')
        if type(self.explicit_empty_scene) is not bool:
            raise ValueError('Explicit empty-scene flag must be bool')
        if self.obstacles and self.explicit_empty_scene:
            raise ValueError('Nonempty map cannot claim empty scene')


def _point_segment_distance(point, a, b):
    delta = (b[0]-a[0], b[1]-a[1]); squared = delta[0]**2+delta[1]**2
    t = 0. if squared == 0 else max(0., min(1., ((point[0]-a[0])*delta[0]+(point[1]-a[1])*delta[1])/squared))
    return math.hypot(point[0]-a[0]-t*delta[0], point[1]-a[1]-t*delta[1])


def _segment_intersects_box(a, b, lo, hi):
    # Closed-set slab intersection; a zero-width thin wall remains an obstacle.
    enter, leave = 0., 1.
    for axis in range(2):
        delta = b[axis]-a[axis]
        if delta == 0:
            if a[axis] < lo[axis] or a[axis] > hi[axis]:
                return False
        else:
            t0, t1 = sorted(((lo[axis]-a[axis])/delta, (hi[axis]-a[axis])/delta))
            enter, leave = max(enter, t0), min(leave, t1)
            if enter > leave:
                return False
    return True


def _segment_box_distance(a, b, lo, hi):
    if _segment_intersects_box(a, b, lo, hi):
        return 0.
    point_box = lambda p: math.hypot(*(max(lo[k]-p[k], 0., p[k]-hi[k]) for k in range(2)))
    corners = itertools.product((lo[0], hi[0]), (lo[1], hi[1]))
    return min(point_box(a), point_box(b), *(_point_segment_distance(p, a, b) for p in corners))


def check_path(waypoints_xy_yaw, *, footprint, obstacle_map, expected_map_revision,
               source, frame='world', units='m_rad'):
    """Admit ALL nominal line segments and yaw turns, conditional on containment.

    Repeated XY points represent in-place turns. There is no height filtering:
    every supplied non-ground obstacle is forbidden at every transport height.
    The ordinary support ground plane must be kept separate by the map owner;
    arm-ground/contact checks remain independent required execution guards.
    """
    result = dict(status='INPUT_INVALID', path_admitted=False, dynamic_execution_validated=False,
        containment_required_each_tick=True, method='origin_circle_piecewise_linear_capsules',
        projection='all obstacle heights; no vertex-height filtering',
        ground_scope='support ground is separate; no ground exemption for other obstacles',
        assumptions=['actual full robot remains in fixed envelope',
            'actual B origin follows admitted polyline within declared tracking bounds',
            'nominal roll/pitch are zero; orientation errors stay within declared bound',
            'map proxy coverage, registration and freshness are valid within declared scope',
            'self/arm-ground/native/velocity/contact guards remain independently active'])
    try:
        if type(footprint) is not CircleFootprint or type(obstacle_map) is not ObstacleMap:
            raise ValueError('Explicit footprint and map are required; missing map is not empty')
        _label(source, 'path source'); _label(expected_map_revision, 'expected map revision')
        if frame != 'world' or units != 'm_rad' or obstacle_map.frame != 'world' or obstacle_map.units != 'm':
            raise ValueError('World-frame metric path/map with radians required')
        points = tuple(_vector(p, 3, 'waypoint x/y/yaw') for p in waypoints_xy_yaw)
        if not 2 <= len(points) <= 128:
            raise ValueError('Finite path requires 2..128 declared waypoints')
        if any(not math.isfinite(b[k]-a[k]) for a,b in zip(points,points[1:]) for k in range(2)):
            raise ValueError('Path displacement exceeds finite numeric range')
        result.update(source=source, map_source=obstacle_map.source, map_revision=obstacle_map.revision,
            map_scope=obstacle_map.scope, footprint=footprint.diagnostics(), waypoints_xy_yaw=[list(p) for p in points])
        if (obstacle_map.state != 'CURRENT_OFFLINE_SNAPSHOT' or obstacle_map.revision != expected_map_revision
                or not obstacle_map.obstacles and not obstacle_map.explicit_empty_scene):
            return dict(result, status='MAP_UNKNOWN', reason='missing, stale, wrong-revision or undeclared empty map')
        radius = result['footprint']['navigation_radius_m']
        checks, blocked = [], []
        for index, (a, b) in enumerate(zip(points, points[1:])):
            for item in obstacle_map.obstacles:
                separation = _segment_box_distance(a, b, item.lower_world_m, item.upper_world_m)-radius
                if not math.isfinite(separation):
                    raise ValueError('Distance computation exceeds finite numeric range')
                row = dict(segment=index, obstacle=item.name, remaining_clearance_m=separation,
                    obstacle_source=item.source, evidence_kind=item.evidence_kind)
                checks.append(row)
                if separation <= 1e-12:
                    blocked.append(row)
        return dict(result, status='PATH_BLOCKED' if blocked else 'PATH_ADMITTED', path_admitted=not blocked,
            minimum_clearance_m=min((row['remaining_clearance_m'] for row in checks), default=None),
            empty_scene_declared=obstacle_map.explicit_empty_scene, checked_segments=len(points)-1,
            checks=checks, blockers=blocked,
            qualification='nominal CPU path only; no detour plan or actual motion established')
    except (TypeError, ValueError, OverflowError) as exc:
        return dict(result, reason=str(exc))

"""Authored body-vertex support after the unchanged AABB/OBB checks.

No simulator imports. A support certificate covers convex hulls of these exact
vertices plus WORLD cubes, not PhysX cooking, contact or continuous motion.
Snapshots are serialized once in scene context; step evidence contains IDs only.
"""
from dataclasses import dataclass, replace
from functools import lru_cache
import base64
import hashlib
import json

import numpy as np
from _cr12_collision_refinement import (
    box_from_bounds, pair_separation, _pose, WORLD_MARGIN_M, GAP_TOLERANCE_M)

VERSION = 'authored_body_vertex_support_v1'
PROVIDER = 'current_hull_normals_then_world_cube_support_lp_v1'
RESELECTED_ID = 'cr12_layout_b_m3n50_reselected_first_requests_v1'
CONTROLLED_ID='cr12_layout_b_m3n50_controlled_first_requests_v1'
LAYOUT_B_IDS = ('cr12_layout_b_m3n50_probe_v1', 'cr12_layout_b_m3n4_surface_v1', 'cr12_layout_b_m3n50_first_requests_v1', RESELECTED_ID, CONTROLLED_ID)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def configuration(profile, scenario):
    return dict(version=VERSION, provider=PROVIDER, profile=profile, scenario=scenario,
                margin_m=WORLD_MARGIN_M, tolerance_m=GAP_TOLERANCE_M,
                scope='NONADJACENT_SELF_OBB_UNRESOLVED_ONLY',
                **(dict(carrier_geometry_mode='carrier_authored_cube_obb_v1') if scenario in (RESELECTED_ID,CONTROLLED_ID) else {}))


@dataclass(frozen=True)
class CollisionSnapshot:
    path: str
    body: str
    metadata_json: str
    vertices_bytes: bytes
    lower: tuple
    upper: tuple
    identity: str

    @property
    def vertices(self):
        return np.frombuffer(self.vertices_bytes, dtype='<f8').reshape(-1, 3)

    def actual_identity(self):
        return digest(dict(path=self.path, body=self.body, metadata=self.metadata_json,
            vertices_sha256=hashlib.sha256(self.vertices_bytes).hexdigest(), lower=self.lower, upper=self.upper))

    @classmethod
    def from_mesh_points(cls, item, points, collider_to_body, *, body_path, scene_path,
                         approximation, provenance, profile):
        """The caller supplies the actual Mesh points; apply local transform ONCE.

        This pure boundary also accepts explicitly labelled CPU fixtures.
        Original enclosure bounds remain separate from exact vertex bounds.
        """
        raw = np.asarray(points)
        local = np.asarray(collider_to_body, dtype=np.float64)
        if (raw.ndim != 2 or raw.shape[1] != 3 or len(raw) == 0
                or not np.isfinite(raw).all() or local.shape != (4, 4)
                or not np.isfinite(local).all() or not np.array_equal(local[3], [0, 0, 0, 1])):
            raise ValueError('INVALID_AUTHORED_VERTEX_INPUT')
        # Local mesh transforms may contain scale; body poses must be rigid.
        vertices = np.asarray(raw, dtype=np.float64) @ local[:3, :3].T + local[:3, 3]
        if not np.isfinite(vertices).all():
            raise ValueError('NONFINITE_AUTHORED_BODY_VERTICES')
        lower, upper = tuple(item['local_bbox_min']), tuple(item['local_bbox_max'])
        box_from_bounds(lower, upper, np.eye(4))
        metadata = dict(version=VERSION, dtype='<f8', frame='RIGID_BODY_LINK_METRES',
            input_dtype=raw.dtype.str, collider_to_body=local.tolist(), body_path=body_path,
            scene_path=scene_path, approximation=str(approximation), provenance=provenance,
            profile=profile, point_count=len(vertices),
            vertex_bounds=[vertices.min(0).tolist(), vertices.max(0).tolist()])
        obj = cls(item['path'], item['body'], json.dumps(metadata, sort_keys=True),
                  vertices.astype('<f8').tobytes(), lower, upper, '')
        return replace(obj, identity=obj.actual_identity())

    def record(self):
        return dict(path=self.path, body=self.body, metadata=json.loads(self.metadata_json),
            vertices_base64=base64.b64encode(self.vertices_bytes).decode('ascii'),
            vertices_sha256=hashlib.sha256(self.vertices_bytes).hexdigest(),
            lower=list(self.lower), upper=list(self.upper), identity=self.identity)

    @classmethod
    def from_record(cls, record):
        raw = base64.b64decode(record['vertices_base64'], validate=True)
        obj = cls(record['path'], record['body'], json.dumps(record['metadata'], sort_keys=True),
                  raw, tuple(record['lower']), tuple(record['upper']), record['identity'])
        meta = json.loads(obj.metadata_json)
        if (obj.actual_identity() != obj.identity
                or hashlib.sha256(raw).hexdigest() != record['vertices_sha256']
                or meta['version'] != VERSION or meta['dtype'] != '<f8'
                or meta['frame'] != 'RIGID_BODY_LINK_METRES'
                or len(raw) != 24 * meta['point_count'] or not raw
                or not np.isfinite(obj.vertices).all()):
            raise ValueError('COLLISION_SNAPSHOT_IDENTITY_MISMATCH')
        box_from_bounds(obj.lower, obj.upper, np.eye(4))
        return obj


@dataclass(frozen=True)
class DirectionHint:
    axis: tuple
    frame_body: str | None
    source: str
    snapshot_ids: tuple


@lru_cache(maxsize=64)
def _hull_normals(vertices_bytes):
    from scipy.spatial import ConvexHull, QhullError
    try:
        vertices = np.frombuffer(vertices_bytes, dtype='<f8').reshape(-1, 3)
        normals = ConvexHull(vertices).equations[:, :3]
        # Removing duplicate normals changes search only, never the certificate.
        return tuple(map(tuple, np.unique(np.round(normals, 12), axis=0)))
    except QhullError:
        return ()


def candidate_directions(left, right):
    ids = (left.identity, right.identity)
    return tuple(DirectionHint(n, obj.body, 'current_bound_hull_face_normal', ids)
                 for obj in (left, right) for n in _hull_normals(obj.vertices_bytes))


def _support_lp_axis(va, vb, margin):
    """Propose n by maximizing expanded-hull gap with ||n||_1 <= 1.

    Variables n[3], max(A.n), min(B.n), abs(n)[3]. Solver success is
    never separation proof: caller recomputes all support values independently.
    """
    from scipy.optimize import linprog
    # Subtract a common origin for numerical conditioning; translation invariant.
    origin = va.mean(0)
    va, vb = va - origin, vb - origin
    constraints = np.zeros((len(va) + len(vb) + 7, 8))
    rhs = np.zeros(len(constraints))
    constraints[:len(va), :3] = va
    constraints[:len(va), 3] = -1
    constraints[len(va):len(va)+len(vb), :3] = -vb
    constraints[len(va):len(va)+len(vb), 4] = 1
    start = len(va) + len(vb)
    for j in range(3):
        constraints[start+2*j, j] = 1
        constraints[start+2*j+1, j] = -1
        constraints[start+2*j:start+2*j+2, 5+j] = -1
    constraints[-1, 5:] = 1
    rhs[-1] = 1
    result = linprog([0, 0, 0, 1, -1, 2*margin, 2*margin, 2*margin],
        A_ub=constraints, b_ub=rhs, bounds=[(None, None)]*5 + [(0, None)]*3, method='highs')
    return result.x[:3] if result.success and np.linalg.norm(result.x[:3]) > 0 else None


def refine_pair(left, right, body_poses, original_result, *, expected_ids, directions=(),
                margin=WORLD_MARGIN_M, tolerance=GAP_TOLERANCE_M):
    out = dict(original=original_result, fine=dict(status='NOT_ESTABLISHED', reason=None),
               separated=False, native_contact_proven=False, version=VERSION)
    try:
        if margin != WORLD_MARGIN_M or tolerance != GAP_TOLERANCE_M:
            raise ValueError('ORIGINAL_MARGIN_TOLERANCE_REQUIRED')
        ids = (left.identity, right.identity)
        if tuple(expected_ids) != ids or left.actual_identity() != left.identity or right.actual_identity() != right.identity:
            raise ValueError('GEOMETRY_IDENTITY_MISMATCH')
        a, b = _pose(body_poses[left.body]), _pose(body_poses[right.body])
        current = pair_separation(box_from_bounds(left.lower, left.upper, a), box_from_bounds(right.lower, right.upper, b), margin=margin)
        if (type(original_result['separated']) not in (bool, np.bool_)
                or not np.isfinite(float(original_result['gap_m']))
                or bool(current['separated']) != bool(original_result['separated'])
                or abs(current['gap_m']-float(original_result['gap_m'])) > 1e-12):
            raise ValueError('ORIGINAL_RESULT_NOT_CURRENT')
        out.update(snapshot_ids=list(ids), current_pose_sha256=digest({left.body:a.tolist(), right.body:b.tolist()}))
        if current['separated']:
            out.update(separated=True, fine=dict(status='NOT_NEEDED', reason='ORIGINAL_FAST_PATH'))
            return out
        va, vb = left.vertices @ a[:3, :3].T + a[:3, 3], right.vertices @ b[:3, :3].T + b[:3, 3]
        evidence, ignored = [], []
        def evaluate(axis, source):
            axis = np.asarray(axis, dtype=float)
            if axis.shape != (3,) or not np.isfinite(axis).all() or np.linalg.norm(axis) == 0:
                return
            axis = axis / np.linalg.norm(axis)
            for n in (axis, -axis):
                gap = float(np.min(vb @ n)-np.max(va @ n))
                penalty = float(2*margin*np.sum(abs(n)))
                evidence.append(dict(axis_world=n.tolist(), direction_source=source,
                    geometric_support_gap_m=gap, world_cube_penalty_m=penalty, gap_m=gap-penalty))
        for hint in (*directions, *candidate_directions(left, right)):
            if tuple(hint.snapshot_ids) != ids:
                ignored.append('DIRECTION_GEOMETRY_IDENTITY_MISMATCH')
                continue
            n = np.asarray(hint.axis, dtype=float)
            if n.shape != (3,) or not np.isfinite(n).all():
                ignored.append('INVALID_DIRECTION')
                continue
            if hint.frame_body is not None:
                n = _pose(body_poses[hint.frame_body])[:3, :3] @ n
            evaluate(n, hint.source)
            # One recomputed supporting plane is sufficient. Enumeration is
            # deterministic and shared by runtime/reviewer, not a cached PASS.
            if evidence and max(x['gap_m'] for x in evidence[-2:]) > tolerance:
                break
        if not evidence or max(x['gap_m'] for x in evidence) <= tolerance:
            axis = _support_lp_axis(va, vb, margin)
            if axis is not None:
                evaluate(axis, 'current_world_cube_support_lp')
        best = max(evidence, key=lambda x: x['gap_m']) if evidence else {}
        passed = bool(best and best['gap_m'] > tolerance)
        out.update(separated=passed, fine=dict(status='SEPARATED' if passed else 'OVERLAP_OR_UNRESOLVED',
            reason=None if passed else 'NO_CURRENT_VERTEX_SUPPORT_PROOF', **best,
            directions_evaluated=len(evidence), ignored_hints=ignored, margin=margin, tolerance=tolerance,
            evidence_level='BOUND_BODY_VERTEX_SUPPORT_NOT_COOKED_HULL',
            provenance=[json.loads(x.metadata_json)['provenance'] for x in (left, right)]))
    except (ValueError, KeyError, TypeError, IndexError, np.linalg.LinAlgError) as exc:
        out['fine']['reason'] = str(exc)
    return out


def pack_snapshots(snapshots, config):
    value = dict(config=config, snapshots=[x.record() for x in snapshots])
    return dict(value, identity=digest(value))


@dataclass(frozen=True)
class RefinementContext:
    identity: str
    snapshots: tuple = ()
    error: str | None = None

    def check(self, left, right, poses, original, margin):
        try:
            if self.error:
                raise ValueError(self.error)
            shapes = {x.path:x for x in self.snapshots}
            a, b = shapes[left['path']], shapes[right['path']]
            for item, obj in ((left, a), (right, b)):
                if (obj.body != item['body'] or obj.lower != tuple(item['local_bbox_min'])
                        or obj.upper != tuple(item['local_bbox_max'])):
                    raise ValueError('CURRENT_COLLIDER_SNAPSHOT_BINDING_MISMATCH')
            result = refine_pair(a, b, poses, original, expected_ids=(a.identity, b.identity), margin=margin)
            return dict(result, context_identity=self.identity, left=left['path'], right=right['path'])
        except (ValueError, KeyError, TypeError) as exc:
            return dict(original=original, fine=dict(status='NOT_ESTABLISHED', reason=str(exc)),
                        separated=False, context_identity=self.identity, native_contact_proven=False)


def restore_context(context):
    """Reconstruct once at initialization/review; missing historical data is legacy.

    Invalid new data cannot help a rejected OBB, but does not invalidate an
    independently separated old fast path. No current source-file substitution.
    """
    payload = context.get('geometry', {}).get('collision_refinement')
    context.pop('_collision_refiner', None)
    if payload is None:
        return
    try:
        config = payload['config']
        from _cr12_demo_spec import PROFILE
        selected = context['info'].get('collision_refinement_config')
        scene_id = context.get('scenario', {}).get('scenario_id')
        # Old review packets can lack both author selection and scene identity.
        historical = selected is None and scene_id is None
        if (config != configuration(PROFILE, config['scenario'])
                or selected is not None and config != selected
                or scene_id is not None and config['scenario'] != scene_id
                or historical and config['scenario'] not in LAYOUT_B_IDS
                or digest(dict(config=config, snapshots=payload['snapshots'])) != payload['identity']):
            raise ValueError('REFINEMENT_CONFIGURATION_IDENTITY_MISMATCH')
        shapes = tuple(CollisionSnapshot.from_record(x) for x in payload['snapshots'])
        if len({x.path for x in shapes}) != len(shapes):
            raise ValueError('DUPLICATE_COLLISION_SNAPSHOT')
        originals = {x['path']:x for x in context['info']['colliders']}
        for obj in shapes:
            item = originals[obj.path]
            meta = json.loads(obj.metadata_json)
            if (obj.body != item['body'] or meta['body_path'] != context['info']['body_paths'][obj.body]
                    or meta['profile'] != config['profile'] or meta['scene_path'] not in context['geometry']['physics_scenes']
                    or obj.lower != tuple(item['local_bbox_min']) or obj.upper != tuple(item['local_bbox_max'])):
                raise ValueError('SNAPSHOT_SCENE_BODY_BINDING_MISMATCH')
        context['_collision_refiner'] = RefinementContext(payload['identity'], shapes)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        context['_collision_refiner'] = RefinementContext(payload.get('identity', 'INVALID'), error=str(exc))

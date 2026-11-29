"""Two link_6 collision solids against the authored static workpiece triangles."""
import json
from functools import lru_cache
from types import SimpleNamespace

import numpy as np
from scipy.spatial import ConvexHull, QhullError

from _cr12_collision_refinement import WORLD_MARGIN_M, GAP_TOLERANCE_M

KEY = 'link6_static_mesh_v1'
SHAPES = {'link_6_collision', 'scanner_collision'}

@lru_cache(maxsize=4)
def parts_for(spec_json):
    from analyze_cr12_surface_domain import part_bounds
    return part_bounds(SimpleNamespace(_document={'workpiece': json.loads(spec_json)}), authored_points=True)

@lru_cache(maxsize=16)
def hull_points(data):
    vertices = np.frombuffer(data, '<f8').reshape(-1, 3)
    return vertices[ConvexHull(vertices).vertices]

def refine(parts, vertices, tf):
    # Hull minus triangle contains the origin iff the two source shapes intersect.
    # Preserve the existing two WORLD box margins when certifying separation.
    _, triangles, lo, hi = parts
    world = hull_points(vertices) @ tf[:3, :3].T + tf[:3, 3]
    broad = np.maximum(lo-world.max(0), world.min(0)-hi).max(1) - 2*WORLD_MARGIN_M
    nearby = np.flatnonzero(broad <= GAP_TOLERANCE_M)
    smallest = float(broad[broad > GAP_TOLERANCE_M].min(initial=np.inf))
    uncertain = None
    for j in nearby:
        difference = (world[:,None,:] - triangles[j]).reshape(-1,3)
        planes = ConvexHull(difference).equations
        signed = float(planes[:,3].max())
        if signed < -1e-12:
            return dict(status='SOURCE_INTERSECTION',face=int(j),support_m=signed,separated=False)
        clearance = float((planes[:,3] - 2*WORLD_MARGIN_M*np.abs(planes[:,:3]).sum(1)).max())
        smallest = min(smallest, clearance)
        if clearance <= GAP_TOLERANCE_M:
            uncertain = int(j)
    return dict(status='REFINED_SEPARATED' if uncertain is None else 'NOT_ESTABLISHED',
                separated=uncertain is None, face=uncertain, support_m=smallest)

def check(context, transform):
    from analyze_cr12_surface_domain import part_check
    work = context['geometry'][KEY]
    parts = parts_for(json.dumps(work['placement'],sort_keys=True))
    shapes = [dict(s,shape_id=s['path'].split('/')[-2]) for s in context['info']['colliders'] if s['body']=='link_6']
    if (len(shapes)!=2 or {s['shape_id'] for s in shapes}!=SHAPES
            or work['collision_path'] != work['placement']['prim_path']+'/Mesh'
            or work['sha256']!=work['placement']['sha256']):
        raise ValueError('Workpiece or end-link shape identity mismatch')
    snaps = {s.path:s for s in context['_collision_refiner'].snapshots}
    tf = np.asarray(transform)
    rows = part_check(parts,shapes,{'link_6':tf},snaps)
    for s in shapes:
        snap = snaps[s['path']]
        row = rows[s['shape_id']]
        row.update(path=s['path'],mesh=work['collision_path'],status='SCREEN_SEPARATED')
        if not row['separated']:
            try:
                row.update(refine(parts,snap.vertices_bytes,tf))
            except QhullError as exc:
                row.update(status='NOT_ESTABLISHED',reason=str(exc),separated=False)
    return rows

def require_pairs(context, transform):
    rows = check(context, transform)
    if not all(row['separated'] for row in rows.values()):
        raise ValueError('MOUNTED_GEOMETRY_FAILURE '+json.dumps(rows))
    return rows

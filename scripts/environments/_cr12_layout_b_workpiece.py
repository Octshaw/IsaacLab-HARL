"""Original OBJ as one visible static triangle mesh; no asset or pose rewrites."""
import hashlib
import numpy as np
from _cr12_scan_task_input import TASK_SOURCE
from component_mesh import load_obj_mesh,transform_vertices

def geometry(scenario):
    spec=scenario._document['workpiece'];path=TASK_SOURCE/spec['path']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=spec['sha256']:raise ValueError('Workpiece source changed')
    mesh=load_obj_mesh(path)
    world=np.asarray(transform_vertices(mesh.vertices,mesh_scale=spec['scale'],mesh_position=spec['translation'],
        mesh_orientation=spec['rotation_wxyz']))
    actual=np.array([world.min(0),world.max(0)])
    if not np.allclose(actual,spec['expected_world_bounds'],atol=1e-10,rtol=0):raise ValueError('Historical world placement differs')
    return spec,mesh,world

def author(stage,scenario):
    from pxr import Gf,Sdf,UsdGeom,UsdPhysics
    spec,source,world=geometry(scenario)
    # Bake the historical placement once into world-meter vertices, then author identity Xform.
    root=UsdGeom.Xform.Define(stage,spec['prim_path'])
    mesh=UsdGeom.Mesh.Define(stage,spec['prim_path']+'/Mesh')
    mesh.CreatePointsAttr().Set([Gf.Vec3f(*p) for p in world])
    mesh.CreateFaceVertexCountsAttr().Set([len(f) for f in source.faces])
    mesh.CreateFaceVertexIndicesAttr().Set([i for f in source.faces for i in f])
    mesh.CreateSubdivisionSchemeAttr().Set('none')
    mesh.CreateDoubleSidedAttr().Set(True)
    mesh.CreateDisplayColorAttr().Set([Gf.Vec3f(.55,.6,.65)])
    UsdPhysics.CollisionAPI.Apply(mesh.GetPrim()).CreateCollisionEnabledAttr().Set(True)
    UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr().Set('none')
    mesh.GetPrim().AddAppliedSchema('PhysxCollisionAPI')
    for name,value in [('contactOffset',spec['contact_offset_m']),('restOffset',spec['rest_offset_m'])]:
        mesh.GetPrim().CreateAttribute('physxCollision:'+name,Sdf.ValueTypeNames.Float).Set(value)
    points=np.asarray(mesh.GetPointsAttr().Get(),dtype=float)
    bounds=np.array([points.min(0),points.max(0)])
    # Quantization diagnostic only; source float64 bounds were checked above.
    return dict(prim_path=spec['prim_path'],collision_path=str(mesh.GetPath()),sha256=spec['sha256'],
        placement=spec,world_bounds=bounds.tolist(),source_world_bounds=spec['expected_world_bounds'],
        float32_bounds_error_m=float(np.max(np.abs(bounds-spec['expected_world_bounds']))),
        collision_representation='static_triangle_mesh',collision_enabled=bool(mesh.GetCollisionEnabledAttr().Get()) if hasattr(mesh,'GetCollisionEnabledAttr') else bool(UsdPhysics.CollisionAPI(mesh).GetCollisionEnabledAttr().Get()),
        rigid_body=False,vertex_count=len(points),face_count=len(source.faces),
        evidence_scope='COMPOSED_USD_NOT_PHYSX_CONTACT_VALIDATION')

def check_source_boxes(context,sample):
    """Use the original source-box refinement and margins against the static OBJ enclosure."""
    from _cr12_collision_refinement import box_from_bounds,pair_separation
    work=context.get('workpiece')
    if work is None:return []
    lo,hi=work['source_world_bounds'];obstacle=box_from_bounds(lo,hi,np.eye(4));rows=[]
    for shape in context['info']['colliders']:
        record=pair_separation(box_from_bounds(shape['local_bbox_min'],shape['local_bbox_max'],sample['body_poses'][shape['body']]),obstacle)
        rows.append(dict(shape=shape['path'],**record))
    return rows

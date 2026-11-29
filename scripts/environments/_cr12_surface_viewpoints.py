"""Sample a manually identified panel in the original WORLD mesh. CPU input preparation."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def component_labels(faces, nvertices):
    start=faces.ravel()
    end=faces[:,[1,2,0]].ravel()
    graph=coo_matrix((np.ones(len(start)),(start,end)),shape=(nvertices,nvertices))
    return connected_components(graph,directed=False)[1][faces[:,0]]


class Intersections:
    def __init__(self, triangles, indices=None):
        self.indices=np.arange(len(triangles)) if indices is None else indices
        self.a=triangles[self.indices,0]
        self.b=triangles[self.indices,1]-self.a
        self.c=triangles[self.indices,2]-self.a

    def first(self,origin,direction):
        h=np.cross(direction,self.c)
        det=np.einsum('ij,ij->i',self.b,h)
        offset=origin-self.a
        q=np.cross(offset,self.b)
        with np.errstate(divide='ignore',invalid='ignore'):
            u=np.einsum('ij,ij->i',offset,h)/det
            v=(q@direction)/det
            t=np.einsum('ij,ij->i',self.c,q)/det
            hits=(abs(det)>1e-12)&(u>=0)&(v>=0)&(u+v<=1)&(t>1e-8)
        if not hits.any():
            return None,None
        i=np.argmin(np.where(hits,t,np.inf))
        return int(self.indices[i]),float(t[i])


def generate(vertices, faces, region, count, seed, standoff, append, min_spacing=0.):
    from scipy.spatial.transform import Rotation
    from _cr12_scanner_measurement import profile
    triangles=np.asarray(vertices)[np.asarray(faces)]
    labels=component_labels(np.asarray(faces),len(vertices))
    world=Intersections(triangles)
    anchor=np.asarray(region['anchor_origin_world'])
    axis=np.asarray(region['anchor_axis_world'],dtype=float)
    if not np.isfinite(axis).all() or not np.linalg.norm(axis)>0:
        raise ValueError('Reference axis must have a finite nonzero direction')
    axis=axis/np.linalg.norm(axis)
    if not region['observation_y_signs'] or any(sign not in (-1,1) for sign in region['observation_y_signs']):
        raise ValueError('Observation sides must be -1 or +1 along WORLD Y')
    face,d=world.first(anchor,axis)
    if face is None: raise ValueError('Reference ray misses the source mesh')
    panel=int(labels[face])
    subset=np.flatnonzero(labels==panel)
    skin=Intersections(triangles,subset)
    rng=np.random.default_rng(seed)
    generated,manifest=[],[]
    bounds=region['xz_bounds_m']
    # Interlace front and rear candidates. Retain a rear candidate only if the full
    # source mesh gives that same visible skin point, including the original frame.
    nx=max(2,int(np.ceil(np.sqrt(count))))
    nz=max(2,int(np.ceil(count/nx)))
    cells=[(x,z) for z in range(nz) for x in range(nx)]
    params=profile()['derived_simulation_parameter']
    w,h=params['resolution']
    f=params['nominal_focal_px']
    near,far=params['measurement_depth_range_m']
    rejected=0
    for batch in range(12):
        for j in rng.permutation(len(cells)):
            ix,iz=cells[j]
            x,z=np.array(bounds[0])+(np.array(bounds[1])-bounds[0])*(
                (np.array([ix,iz])+rng.uniform(.08,.92,2))/[nx,nz])
            side=region['observation_y_signs'][len(generated)%len(region['observation_y_signs'])]
            origin=np.array([x,float(side)*2,z])
            forward=np.array([0.,-side,0.])
            fid,depth=skin.first(origin,forward)
            if fid is None: continue
            target=origin+depth*forward
            tri=triangles[fid]
            normal=np.cross(tri[1]-tri[0],tri[2]-tri[0])
            normal/=np.linalg.norm(normal)
            if normal@forward>0: normal=-normal
            camera=target+standoff*normal
            if min_spacing and any(np.linalg.norm(camera-v['camera_world_m'])<min_spacing for v in manifest):
                continue
            first,center=world.first(camera,-normal)
            if first is None or labels[first]!=panel or not np.isclose(center,standoff,rtol=0,atol=1e-6):
                rejected+=1
                continue
            append(generated,position=camera,target=target,direction=normal,sampled_distance=standoff,side=str(side))
            row=generated[-1].row
            R=Rotation.from_quat([float(row[k]) for k in ('qx','qy','qz','qw')]).as_matrix()
            rays=[]
            for sy in (-1,0,1):
                for sx in (-1,0,1):
                    i,t=world.first(camera,R@[1,-sx*(w-1)/(2*f),-sy*(h-1)/(2*f)])
                    rays.append(dict(offset=[sx,sy],face=i,z_m=t,panel=i is not None and bool(labels[i]==panel),
                                     in_range=t is not None and near<=t<=far))
            manifest.append(dict(candidate_id=len(manifest),target_world_m=target.tolist(),face=fid,
                normal_world=normal.tolist(),camera_world_m=camera.tolist(),quat_wxyz=[float(row[k]) for k in ('qw','qx','qy','qz')],
                center_z_m=center,nominal_standoff_m=standoff,side=side,rays=rays,seed=seed,measurement_profile=profile()['name']))
            if len(generated)==count:
                return generated,dict(anchor_face=face,anchor_z_m=d,component=panel,component_face_count=len(subset),
                    component_count=len(set(labels.tolist())),component_bounds=[triangles[subset].min((0,1)).tolist(),triangles[subset].max((0,1)).tolist()],
                    region=region,rejected_occluded=rejected,candidates=manifest)
    raise ValueError(f'Only {len(generated)} visible panel targets in the configured sampling region')

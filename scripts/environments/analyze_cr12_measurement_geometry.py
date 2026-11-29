"""Audit the frozen N50 poses against the original Layout-B triangles, in metres."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from trimesh.triangles import closest_point
from _cr12_layout_b_workpiece import geometry
from _cr12_m2_b_c1 import C1Representative
from _cr12_scanner_measurement import profile

ROS_IN_CAMERA = np.array([[0,0,1,0],[-1,0,0,0],[0,-1,0,0],[0,0,0,1.]])
ROOT = Path(__file__).resolve().parents[2]
T3 = ROOT/'logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01'


class Skin:
    def __init__(self, vertices, faces):
        self.faces = vertices[np.asarray(faces)]
        self.a = self.faces[:,0]
        self.e1 = self.faces[:,1] - self.a
        self.e2 = self.faces[:,2] - self.a

    def rays(self, tf):
        delta = tf[:3,3] - self.a
        q = np.cross(delta,self.e1)
        num = np.einsum('ij,ij->i',self.e2,q)

        def first(x, y):
            ray = tf[:3,:3] @ [x,y,1.]
            h = np.cross(ray,self.e2)
            det = np.einsum('ij,ij->i',self.e1,h)
            with np.errstate(divide='ignore',invalid='ignore'):
                u = np.einsum('ij,ij->i',delta,h)/det
                v = (q @ ray)/det
                t = num/det
                hit = (abs(det)>1e-12)&(u>=0)&(v>=0)&(u+v<=1)&(t>0)
            return float(np.min(t[hit])) if hit.any() else None
        return first

    def nearest(self, origin):
        pts = closest_point(self.faces,np.broadcast_to(origin,(len(self.faces),3)))
        d = np.linalg.norm(pts-origin,axis=1)
        i = np.argmin(d)
        return float(d[i]),pts[i].tolist()


def main(dest):
    scenario = C1Representative().scenario
    spec,mesh,vertices = geometry(scenario)
    skin = Skin(vertices,mesh.faces)
    cfg = profile()['derived_simulation_parameter']
    w,h = cfg['resolution']
    fx = cfg['nominal_focal_px']
    rows = []
    for row in scenario._imaging['tasks']:
        cam = np.array(row['desired_camera_world'])
        scanner = scenario.world_goal(row['task_id'])
        np.testing.assert_allclose(scanner @ scenario._imaging['mount']['T_SC'],cam,atol=1e-10)
        tf = cam @ ROS_IN_CAMERA
        ray = skin.rays(tf)
        samples = [ray(x/fx,y/fx) for y in np.linspace(-(h-1)/2,(h-1)/2,7)
                   for x in np.linspace(-(w-1)/2,(w-1)/2,9)]
        hits = [s for s in samples if s is not None]
        near,far = cfg['measurement_depth_range_m']
        lower = float(np.min((vertices-tf[:3,3])@tf[:3,2]))
        valid = sum(near<=s<=far for s in hits)
        rows.append(dict(task_id=row['task_id'],original_pose=row['original_pose'],scanner_world=scanner.tolist(),
            camera_world=cam.tolist(),camera_ros_to_world=tf.tolist(),axis=tf[:3,2].tolist(),center_z_m=ray(0,0),
            grid_hits=len(hits),grid_size=len(samples),grid_z_m=[min(hits),max(hits)] if hits else None,
            grid_valid=valid,min_mesh_axial_m=lower,classification='DISTANCE_TOO_FAR' if lower>far else
            'MEASURED_GEOMETRY_SAMPLED' if valid else 'NO_SAMPLED_REGION'))
    meta = json.loads((T3/'capture_metadata.json').read_bytes())['scan']
    z = np.load(T3/'depth.npy')
    k = np.array(meta['intrinsics_px'])
    actual = np.array(meta['camera_ros_to_world'])
    ray = skin.rays(actual)
    neighbors = []
    for v in (239,240):
        for u in (319,320):
            d = float(z[v,u])
            neighbors.append(dict(uv=[u,v],raw_m=d if np.isfinite(d) else None,
                                  mesh_m=ray(*(np.linalg.solve(k,[u,v,1])[:2]))))
    good = z[np.isfinite(z)&(z>=meta['clip_m'][0])&(z<=meta['clip_m'][1])]
    hist = dict(camera_ros_to_world=actual.tolist(),intrinsics=k.tolist(),center_m=ray(0,0),
        nearest_surface_m_and_world=skin.nearest(actual[:3,3]),center_pixels=neighbors,
        raw_valid=len(good),raw_z_range=[float(good.min()),float(good.max())],
        measurement_count=int(np.count_nonzero((good>=near)&(good<=far))))
    # Independent fixed scan fixture, looking +Y through a central section of the original skin.
    manual = np.array([[0,-1,0,0],[1,0,0,-2],[0,0,1,1.1],[0,0,0,1.]])
    stand = skin.rays(manual @ ROS_IN_CAMERA)(0,0)
    if stand is None: raise ValueError('Manual reference axis misses frozen skin')
    manual[:3,3] += (stand-.3)*manual[:3,0]
    summary = dict(tasks=len(rows),distance_too_far=sum(r['min_mesh_axial_m']>far for r in rows),
        sampled_valid=sum(bool(r['grid_valid']) for r in rows),center_misses=sum(r['center_z_m'] is None for r in rows),
        grid_misses=sum(not r['grid_hits'] for r in rows),unknown=sum(r['classification']=='NO_SAMPLED_REGION' for r in rows))
    out = dict(summary=summary,mesh=spec,task_source=scenario._document['task_source'],
        registration=scenario._document['registration'],T_SC=scenario._imaging['mount']['T_SC'],tasks=rows,t3=hist,
        manual_reference_world=manual.tolist(),manual_center_z_m=skin.rays(manual@ROS_IN_CAMERA)(0,0))
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'geometry.json').write_text(json.dumps(out,indent=2,allow_nan=False),encoding='utf8')
    fields = ['task_id','center_z_m','grid_hits','grid_size','grid_z_m','grid_valid','min_mesh_axial_m','classification']
    with (dest/'n50_geometry.csv').open('w',newline='',encoding='utf8') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    print(summary,hist,manual.tolist())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('dest',type=Path)
    main(parser.parse_args().dest)

"""Bounded first-station screening for authored surface targets, using the M1 tools."""
import argparse
import json
import math
from pathlib import Path
from functools import lru_cache
import numpy as np

import analyze_cr12_m3n50_domain as domain
from analyze_cr12_m3n50_recovery import Study, M1, read
import _cr12_pose_control as pc
from _cr12_scan_task_input import TASK_SOURCE,load_taskset_csv,derive_imaging_execution_targets
from _cr12_layout_b_workpiece import geometry
from _cr12_mobile_base import se2_pose
from _cr12_demo_reference import TaskJointArcReference
from _cr12_collision_refinement import WORLD_MARGIN_M,GAP_TOLERANCE_M
from _cr12_surface_viewpoints import component_labels

CONFIG=domain.CONFIG/'cr12_m3n4_surface_v1'
POOL=TASK_SOURCE/'configs/viewpoints/cr12_skin_pool_v1.csv'


def imaging(path,scene):
    reg=dict(scene._document['registration'])
    taskset=load_taskset_csv(path,reference_frame=reg['reference_frame'],scanner_frame=reg['scanner_frame'])
    reg['taskset_sha256']=taskset.taskset_sha256
    return taskset,reg,derive_imaging_execution_targets(taskset,reg,scenario=scene)


def part_bounds(scene, *, authored_points=False):
    _,mesh,v=geometry(scene)
    if authored_points:
        v=np.asarray(v,dtype=np.float32).astype(float)
    faces=np.asarray(mesh.faces)
    labels=component_labels(faces,len(v))
    tris=v[faces]
    # A single box around a curved panel covers empty space behind its edges.
    # Bin triangle centroids, then enclose ALL THREE vertices of each assigned
    # triangle. The union still encloses every face including the frame.
    bins=np.floor(tris.mean(axis=1)/.25).astype(int)
    _,groups=np.unique(np.column_stack((labels,bins)),axis=0,return_inverse=True)
    return (np.array([[tris[groups==i].min((0,1)),tris[groups==i].max((0,1))]
                     for i in np.unique(groups)]),tris,tris.min(1),tris.max(1))


@lru_cache(maxsize=16)
def hull_axes(vertices_bytes):
    from scipy.spatial import ConvexHull
    points=np.frombuffer(vertices_bytes,dtype='<f8').reshape(-1,3)
    return np.unique(ConvexHull(points).equations[:,:3].round(9),axis=0)


def part_check(parts,colliders,poses,snapshots):
    """Every part includes every source triangle. Prove separation on WORLD axes only."""
    parts,triangles,triangle_lo,triangle_hi=parts
    result={}
    for shape in colliders:
        tf=poses[shape['body']]
        lo,hi=np.array(shape['local_bbox_min']),np.array(shape['local_bbox_max'])
        center=tf[:3,:3]@((lo+hi)/2)+tf[:3,3]
        radius=abs(tf[:3,:3])@((hi-lo)/2)
        gap=np.maximum(parts[:,0]-(center+radius),(center-radius)-parts[:,1]).max(1)-2*WORLD_MARGIN_M
        if np.min(gap)<=GAP_TOLERANCE_M:
            points=snapshots[shape['path']].vertices@tf[:3,:3].T+tf[:3,3]
            unresolved=gap<=GAP_TOLERANCE_M
            boxes=parts[unresolved]
            # Exact convex support in sampled separating directions. A positive
            # gap proves separation; inconclusive axes do not prove collision.
            axes=np.vstack((np.eye(3),tf[:3,:3].T,
                [[1,1,0],[1,-1,0],[0,1,1],[0,1,-1],[1,0,1],[1,0,-1]]))
            axes/=np.linalg.norm(axes,axis=1)[:,None]
            projected=points@axes.T
            mid=boxes.mean(axis=1)@axes.T
            radii=(boxes[:,1]-boxes[:,0])@abs(axes.T)/2
            gaps=np.maximum(mid-radii-projected.max(0),projected.min(0)-mid-radii)-2*WORLD_MARGIN_M*abs(axes).sum(1)
            gap[unresolved]=np.maximum(gap[unresolved],gaps.max(1))
            if gap.min()<=GAP_TOLERANCE_M:
                margin=2*WORLD_MARGIN_M
                broad=np.maximum(triangle_lo-points.max(0),points.min(0)-triangle_hi).max(1)-margin
                near=broad<=GAP_TOLERANCE_M
                if near.any():
                    normals=hull_axes(snapshots[shape['path']].vertices_bytes)@tf[:3,:3].T
                    normals/=np.linalg.norm(normals,axis=1)[:,None]
                    active=triangles[near]
                    best=broad[near]
                    for block in np.array_split(normals,max(1,len(normals)//32)):
                        pv=points@block.T
                        tv=active@block.T
                        distance=np.maximum(tv.min(1)-pv.max(0),pv.min(0)-tv.max(1))-margin*abs(block).sum(1)
                        best=np.maximum(best,distance.max(1))
                        if best.min()>GAP_TOLERANCE_M: break
                    broad[near]=best
                gap=np.maximum(gap,broad.min())
        i=int(np.argmin(gap))
        result[shape['shape_id']]=dict(part=i,gap_m=float(gap[i]),separated=bool(gap[i]>GAP_TOLERANCE_M))
    return result


def stations(goal, angles=(0,-25,25,-50,50,-75,75), reaches=(1.10,1.25,.90,1.40), lateral=-.15):
    ee=pc.ee_from_scanner(goal)
    # Camera observes along its +X; station is behind the tool on the observation side.
    from _cr12_central_camera_check import T_SC
    cam=goal@T_SC
    angle=math.atan2(cam[1,0],cam[0,0])
    for deg in angles:
        yaw=angle+math.radians(deg)
        R=np.array([[math.cos(yaw),-math.sin(yaw)],[math.sin(yaw),math.cos(yaw)]])
        for reach in reaches:
            xy=ee[:2,3]-R@[reach,lateral]
            yield [*xy,.053,yaw]


def screen(dest, pool=POOL, representative=False):
    s=Study(1)
    _,_,im=imaging(pool,s.scene)
    if representative:
        from audit_cr12_physical_candidate import gravity
        from _cr12_collision_refinement import load_accepted_inputs
        from _cr12_transport_envelope import DEFAULT_URDF
        bodies=load_accepted_inputs(DEFAULT_URDF)['bodies']
        drive=read(CONFIG.parent/'cr12_full_arm_drive_tuned_r8_v1.json')
    parts=part_bounds(s.scene)
    snapshots={c.path:c for c in s.guard['_collision_refiner'].snapshots}
    bounds=s.guard['workpiece']['source_world_bounds']
    starts=[s.scene.initial_station(r) for r in range(3)]
    radius=read(M1/'pair_evidence.json')['base_radius_m']
    rows=[]
    for item in im['tasks']:
        cid=item['task_id']
        goal=np.array(item['execution_scanner_world'])
        np.testing.assert_allclose(goal@im['mount']['T_SC'],item['desired_camera_world'],atol=1e-9)
        found=set()
        for station in stations(goal):
            routes=[domain.route(starts[r],station,[v for j,v in enumerate(starts) if j!=r],
                bounds,radius,s.scene.planning_policy.planning_v_max) for r in range(3)]
            eligible=[r for r,rt in enumerate(routes) if rt['base_screen']]
            if representative: eligible=[r for r in eligible if r==1]
            row=dict(candidate_id=cid,station=station,routes=routes)
            rows.append(row)
            if not set(eligible)-found:
                continue
            base=se2_pose(*station)
            ref=TaskJointArcReference(dict(q=np.zeros(6),body_poses=s.model.forward(np.zeros(6),base)),goal,s.model)
            row['branch_diagnostics']=ref.ik_diagnostics
            row['trials']=[]
            for k,q in enumerate(ref.endpoint_solutions):
                pe,ae=pc.pose_error(pc.scanner_from_ee(s.model.forward(q,base)['link_6']),goal)
                tr=dict(branch=k,q=q.tolist(),fk_error=[pe,ae],joint_limit_margin_rad=float(np.min(np.minimum(q-pc.JOINT_LIMITS[:,0],pc.JOINT_LIMITS[:,1]-q))),checks=[])
                row['trials'].append(tr)
                if pe>pc.POSITION_TOLERANCE or ae>pc.ANGLE_TOLERANCE:continue
                if representative:
                    tau=gravity(s.model,q,base,bodies)['hold']
                    tr['hold_torque_Nm']=tau.tolist()
                    if np.any(abs(tau)>drive['max_force']) or max(abs(tau/drive['kp']))>.035:
                        continue
                fractions=np.linspace(0.,1.,31) if representative else (1.,0.,.25,.5,.75)
                for frac in fractions:
                    qnow=q*frac
                    local=domain.pose_check(s.guard,s.model,station,qnow,'ARM_POSITIONING')
                    boxes=part_check(parts,s.guard['info']['colliders'],s.model.forward(qnow,base),snapshots)
                    failed={key:v for key,v in boxes.items() if not v['separated']}
                    tr['checks'].append(dict(fraction=frac,local=local['status'],problems=local['problems'],
                        workpiece=failed,min_part_gap_m=min(i['gap_m'] for i in boxes.values())))
                    if local['status']!='PASS' or failed: break
                else:
                    row.update(candidate_robots=eligible,endpoint_seed=q.tolist(),branch=k)
                    found.update(eligible)
                    break
        print(cid,sorted(found),flush=True)
        domain.save(dest,rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('--pool',type=Path,default=POOL)
    p.add_argument('--representative',action='store_true')
    args=p.parse_args()
    args.output.parent.mkdir(parents=True,exist_ok=True)
    screen(args.output,args.pool,args.representative)

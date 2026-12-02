"""Limited peer-disk egress candidates for an already parked, bound transport."""
from itertools import combinations
import json
from time import perf_counter

import numpy as np

from _cr12_asset_math import BODY_NAMES
from _cr12_collision_refinement import GAP_TOLERANCE_M, box_from_bounds, pair_separation
from _cr12_mounted_transfer_scene import OFFSET
from _cr12_multi_robot_scene import validate_slot_geometry
from _cr12_route_compatibility import _midpoints
from _cr12_workpiece_pairs import KEY, check as workpiece_check


def egress_prefix(points, disk, mover_radius, *, position_error=0.):
    """Test EVERY centerline segment, including the exit segment and all later chords.

    Inside the disk the squared distance's derivative has its minimum at the
    start of each segment. Rounding of reference positions can change the radial
    distance by at most the compiler's existing per-position quantization bound.
    No tolerance applies to re-entry after an actual exit.
    """
    xy=np.asarray(points,dtype=float)[:,:2]-disk[:2]
    radius=mover_radius+disk[2]
    if (len(xy)<2 or not np.isfinite(xy).all() or not np.isfinite(radius) or radius<=0
            or not np.isfinite(position_error) or position_error<0):
        raise ValueError('Invalid egress polyline or disk')
    lengths=np.linalg.norm(xy,axis=1)
    outside=np.flatnonzero(lengths>radius)
    if not len(outside) or outside[0]==0:
        return dict(passed=False,reason='no_exit_from_start_disk')
    end=int(outside[0])
    step=np.diff(xy,axis=0)
    denom=np.einsum('ij,ij->i',step,step)
    t=np.clip(np.divide(-np.einsum('ij,ij->i',xy[:-1],step),denom,
                        out=np.zeros(len(step)),where=denom>0),0.,1.)
    closest=np.linalg.norm(xy[:-1]+t[:,None]*step,axis=1)
    if np.any(closest[end:]<=radius):
        return dict(passed=False,reason='reentered_disk',exit_index=end)
    loss=np.maximum.accumulate(lengths[:-1])[:end]-closest[:end]
    if np.any(loss>2*position_error):
        return dict(passed=False,reason='inward_prefix',max_radial_loss_m=float(loss.max()))
    return dict(passed=True,exit_index=end,last_inside_index=end-1,segments=len(step))


def _local_sample(ctx,source,carrier,mount,q):
    base=carrier@mount
    return dict(source,q=q,root_pose=base,body_poses=ctx['model'].forward(q,base),
                carrier=dict(source['carrier'],pose=carrier))


def parked_geometry(ctx,source,hold,projected,phase):
    carrier=source['carrier']['pose']
    mount=np.linalg.inv(carrier)@source['body_poses']['agv']
    samples=[source]
    for q in (hold,projected):
        samples.extend(_local_sample(ctx,source,carrier,mount,v) for v in ((source['q']+q)*.5,q))
    for sample in samples:
        result=validate_slot_geometry(ctx,sample,phase=phase)
        if result['status']!='PASS':
            return dict(passed=False,reason='peer_local',problems=result['problems'])
        if not all(x['separated'] for x in workpiece_check(ctx,sample['body_poses']['link_6']).values()):
            return dict(passed=False,reason='peer_workpiece')
    return dict(passed=True)


def _pair_support(ctx,items,i,j,poses,carrier):
    """Reuse the separating plane from the original OBB/authored consumer."""
    a=items[i]
    if j==len(items):
        from _cr12_carrier_box_refinement import refine
        if 'carrier_box_refinement' not in ctx['geometry']:
            return None
        result=refine(ctx['geometry'],a,poses[a['body']],carrier,{})
        proof=result.get('obb',{})
    else:
        b=items[j]
        def box(item):
            return box_from_bounds(item['local_bbox_min'],item['local_bbox_max'],poses[item['body']])
        proof=pair_separation(box(a),box(b))
        if not proof['separated']:
            refiner=ctx.get('_collision_refiner')
            if refiner is None:
                return None
            result=refiner.check(a,b,poses,proof,OFFSET)
            if not result['separated']:
                return None
            fine=result['fine']
            return np.asarray(fine['axis_world']),fine['geometric_support_gap_m']
    if not proof.get('separated'):
        return None
    axis=np.asarray(proof['axis_world'])
    return axis,proof['gap_m']+2*OFFSET*np.abs(axis).sum()


def transport_geometry(ctx,source,plan,hold,projected,envelope):
    """Check the mover at every nominal packet. Relative geometry after the
    first command is rigid at fixed q and mount. WORLD cube support still varies
    with orientation, and all ground and workpiece tests stay in WORLD.
    """
    started=perf_counter()
    C=plan['C']
    c0=source['carrier']['pose']
    mount=np.linalg.inv(c0)@source['body_poses']['agv']
    mids=_midpoints(np.concatenate((c0[None],C[:-1])),C)
    q0=np.asarray(source['q'])
    checks=[source]
    for q in (hold,projected):
        checks.extend((_local_sample(ctx,source,mids[0],mount,(q0+q)*.5),
                       _local_sample(ctx,source,C[0],mount,q)))
    for s in checks:
        local=validate_slot_geometry(ctx,s,phase='TRANSPORT_JOINT_HOLD')
        if local['status']!='PASS':
            return dict(passed=False,reason='local_geometry',problems=local['problems'])
        if not all(x['separated'] for x in workpiece_check(ctx,s['body_poses']['link_6']).values()):
            return dict(passed=False,reason='workpiece')
    # First current, mid and endpoint checked above. All subsequent currents
    # equal previous endpoints, and the terminal dwell repeats the last packet.
    lo=envelope.lower[2:len(C)+1,1:]
    hi=envelope.upper[2:len(C)+1,1:]
    items=ctx['info']['colliders']
    if not np.isfinite(lo).all() or not np.isfinite(hi).all():
        return dict(passed=False,reason='nonfinite_envelope')
    arm=[i for i,item in enumerate(items) if item['body']!='agv']
    if (lo[:,:,arm,2]+OFFSET < -1e-6).any() or (lo[:,:,-1,2]<=OFFSET).any():
        return dict(passed=False,reason='ground')
    rotations=np.stack((mids[1:,:3,:3],C[1:,:3,:3]),axis=1)
    fixed=_local_sample(ctx,source,C[0],mount,hold)
    refined=0
    for i,j in combinations(range(len(items)+1),2):
        is_carrier=j==len(items)
        if not is_carrier and abs(BODY_NAMES.index(items[i]['body'])-BODY_NAMES.index(items[j]['body']))<=1:
            continue
        gap=np.maximum(lo[:,:,i]-hi[:,:,j],lo[:,:,j]-hi[:,:,i]).max(axis=-1)
        ambiguous=gap<=0 if is_carrier else gap<0
        if ambiguous.any():
            proof=_pair_support(ctx,items,i,j,fixed['body_poses'],C[0])
            if proof is None:
                return dict(passed=False,reason='local_pair_unresolved',pair=[i,j])
            axis,raw_gap=proof
            # Transporting this same plane is valid for the same two rigid
            # shapes. Compute the original WORLD margin for every orientation.
            world=rotations[ambiguous]@(C[0,:3,:3].T@axis)
            support=raw_gap-2*OFFSET*np.abs(world).sum(axis=1)
            if not np.all(np.isfinite(support) & (support>GAP_TOLERANCE_M)):
                return dict(passed=False,reason='local_pair_support',pair=[i,j])
            refined+=1
    # Complete triangle mesh enclosed by its existing authored WORLD bounds.
    # Escalate only unresolved rows to the original workpiece partition boxes.
    started_workpiece=perf_counter()
    from _cr12_workpiece_pairs import parts_for
    work=ctx['geometry'][KEY]['placement']
    parts=parts_for(json.dumps(work,sort_keys=True))[0]
    bounds=(parts[:,0].min(axis=0),parts[:,1].max(axis=0))
    for side in (envelope,envelope.projected):
        if side is None:
            return dict(passed=False,reason='missing_projection')
        low,high=side.lower,side.upper
        if not np.isfinite(low).all() or not np.isfinite(high).all():
            return dict(passed=False,reason='nonfinite_workpiece_geometry')
        near=np.maximum(bounds[0]-high,low-bounds[1]).max(axis=-1)<=OFFSET+GAP_TOLERANCE_M
        if near.any():
            a,b=low[near],high[near]
            for k in range(0,len(a),128):
                g=np.maximum(parts[None,:,0]-b[k:k+128,None],a[k:k+128,None]-parts[None,:,1])
                if (g.max(axis=-1)<=OFFSET+GAP_TOLERANCE_M).any():
                    return dict(passed=False,reason='workpiece_part_unresolved')
    return dict(passed=True,packets=len(C),source_and_first_checks=len(checks),rigid_pairs_refined=refined,
                local_and_initial_workpiece_s=started_workpiece-started,
                all_packet_workpiece_s=perf_counter()-started_workpiece,terminal_dwell=True)

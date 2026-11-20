"""Explicit carrier Cube versus original body enclosure OBB refinement.

Only a new recorded mode enables this fallback. Keep the carrier's physical
collision requirement, original AABB result, world-cube margin and all phases.
"""
import itertools
import numpy as np
from _cr12_authored_collision_refinement import digest
from _cr12_collision_refinement import box_from_bounds,pair_separation,_pose

MODE='carrier_authored_cube_obb_v1'

def snapshot(raw):
    paths=raw['instance_paths'];shape=raw['objects'][paths['shape']];carrier=raw['objects'][paths['carrier']]
    attrs=shape['attributes'];size=float(attrs['size'])
    if shape['type']!='Cube' or attrs.get('physics:collisionEnabled') is not True or not np.isfinite(size) or size<=0:
        raise ValueError('Carrier refinement requires its enabled authored Cube')
    local=np.linalg.inv(_pose(carrier['pose_w']))@_pose(shape['pose_w'])
    value=dict(mode=MODE,shape_path=paths['shape'],carrier_path=paths['carrier'],
        scene_paths=raw['physics_scenes'],size_m=size,collider_to_carrier=local.tolist(),
        collision_enabled=True,contact_offset=attrs['physxCollision:contactOffset'],rest_offset=attrs['physxCollision:restOffset'],
        coordinate_frame='CUBE_LOCAL_METRES_TO_CARRIER_LINK',source='RECORDED_COMPOSED_CUBE_PARAMETERS_NOT_NEW_NATIVE')
    return dict(value,identity=digest(value))

def refine(raw,item,body_pose,carrier_pose,original):
    result=dict(original=original,mode=MODE,separated=False,native_contact_proven=False)
    try:
        saved=raw['carrier_box_refinement']
        # Bind parameters and local transform to this context's actual record;
        # no source OBJ and no inherited cached PASS substitute the Cube.
        if saved!=snapshot(raw):raise ValueError('Carrier Cube snapshot identity mismatch')
        from _cr12_collision_refinement import WORLD_MARGIN_M
        if abs(saved['contact_offset']-WORLD_MARGIN_M)>1e-8 or saved['rest_offset']!=0:
            raise ValueError('Original carrier collision offsets required')
        pose=_pose(carrier_pose)@np.array(saved['collider_to_carrier']);half=saved['size_m']/2
        proof=pair_separation(box_from_bounds([-half]*3,[half]*3,pose),
            box_from_bounds(item['local_bbox_min'],item['local_bbox_max'],body_pose),margin=WORLD_MARGIN_M)
        result.update(separated=proof['separated'],snapshot_identity=saved['identity'],
            body_path=item['path'],body=item['body'],body_bounds=[item['local_bbox_min'],item['local_bbox_max']],
            current_pose_sha256=digest(dict(carrier=_pose(carrier_pose).tolist(),body=_pose(body_pose).tolist())),
            obb=proof,evidence_kind='EXACT_AUTHORED_CUBE_AND_BODY_ENCLOSURE_NOT_COOKED_OR_CONTACT')
    except (ValueError,KeyError,TypeError,np.linalg.LinAlgError) as exc:result['reason']=str(exc)
    return result

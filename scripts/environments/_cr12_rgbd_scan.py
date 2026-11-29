"""One copied RGB-D frame and its optical-Z reconstruction in stage WORLD metres."""
import hashlib
import json

import numpy as np

CONTRACT = 'rgbd_pointcloud_v1'


def digest(array):
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def immutable(array):
    return np.frombuffer(array.tobytes(order='C'), dtype=array.dtype).reshape(array.shape)


def reconstruct(camera, frame, rgba, meters_per_unit, *, drawable=None, mounted=False, measurement_profile=None):
    """Called immediately after the SDK's single product callback filled both slots."""
    depth = frame.get('distance_to_image_plane')
    if not isinstance(depth, np.ndarray) or depth.dtype != np.float32:
        return None
    if depth.shape == (*rgba.shape[:2], 1):
        depth = depth[..., 0]
    if depth.shape != rgba.shape[:2]:
        return None
    near, far = map(float, camera.get_clipping_range())
    scale = float(meters_per_unit)
    if scale != 1.0:
        raise ValueError('Current scan calibration uses metre-scale stages')
    valid = np.isfinite(depth) & (depth > 0) & (depth >= near) & (depth <= far)
    measurement = {}
    if measurement_profile is not None:
        from _cr12_scanner_measurement import measured
        valid, measurement = measured(depth, valid, measurement_profile)
    v, u = np.nonzero(valid)
    if not len(v):
        return None
    uv = np.column_stack((u, v))
    method = 'Camera.get_world_points_from_image_coords'
    if drawable is None:
        k = np.asarray(camera.get_intrinsics_matrix())
        view = np.asarray(camera.get_view_matrix_ros())
        xyz = camera.get_world_points_from_image_coords(uv, depth[v, u])
        if mounted:
            # 4.5 get_world_points... uses the authored USD default transform.
            # A moving articulation can publish its current transform in Fabric.
            from _cr12_pose_control import pose_from_wxyz
            actual = pose_from_wxyz(*camera.get_world_pose(camera_axes='ros'))
            correction = actual @ view
            xyz = np.asarray(xyz) @ correction[:3,:3].T + correction[:3,3]
            view = np.linalg.inv(actual)
            method += ' + same-callback Camera.get_world_pose(ros)'
    else:
        # Hydra supplies Gf row-vector view/projection. Express pixel centers
        # in integer-index coordinates and convert USD eye axes to ROS optical.
        h,w=depth.shape
        p=drawable['projection']
        k=np.array([[w*p[0,0]/2,0,w*(1-p[2,0])/2-.5],
                    [0,h*p[1,1]/2,h*(1+p[2,1])/2-.5],[0,0,1]])
        view=np.diag([1.,-1.,-1.,1.]) @ drawable['view'].T
        eye=np.c_[u,v,np.ones(len(u))] @ np.linalg.inv(k).T * depth[v,u,None]
        tf=np.linalg.inv(view)
        xyz=eye @ tf[:3,:3].T + tf[:3,3]
        method='Hydra result view/projection and axial DistanceToImagePlaneSD'
    xyz=np.asarray(xyz,dtype=np.float32)
    if xyz.shape != (len(v), 3) or not np.isfinite(xyz).all():
        raise ValueError('SDK world-point reconstruction failed')
    meta = dict(contract=CONTRACT, depth_kind='distance_to_image_plane', depth_unit='m',
        meters_per_unit=scale, clip_m=[near, far], invalid='nonfinite, nonpositive or outside clip',
        intrinsics_px=k.tolist(), camera_ros_to_world=np.linalg.inv(view).tolist(),
        optical_axes='ROS +X right, +Y down, +Z forward; column vectors',
        pixel_order='integer (u,v), row-major valid depth only', method=method,
        point_count=len(xyz), depth_shape=list(depth.shape), depth_sha256=digest(depth),
        xyz_sha256=digest(xyz), rgba_sha256=digest(rgba),
        bounds_world_m=[xyz.min(axis=0).tolist(), xyz.max(axis=0).tolist()])
    meta.update(measurement)
    return dict(depth=immutable(depth), xyz_world=immutable(xyz)), meta


def verify_mounted_frame(drawable,metadata,mount,product,*,on_time,receive_clock):
    from _cr12_camera_mount import usd_camera_transform
    from _cr12_single_view_capture import check_arrived_hold
    import _cr12_pose_control as pc
    robot,t_ec=mount
    if drawable is None or drawable['product']!=product or metadata['render_product_path']!=product:
        raise ValueError('Mounted frame requires its owned drawable product')
    source=drawable['physical_context']
    clock=source['source_clock']
    ref=source['source_ref']
    if (drawable['frame']!=metadata['source_frame'] or source['robot_id']!=robot
            or metadata['camera_prim_path']!=f'/World/CR12_{robot}/link_6/SingleViewCamera'
            or source['capture_id']!=metadata['capture_id'] or ref['robot_id']!=robot
            or ref['physics_step']!=clock[0] or ref['clock']!=clock or ref['event']!='mounted_native_sample'
            or not on_time<=clock[1]<=receive_clock[1] or clock[0]>receive_clock[0]):
        raise ValueError('Mounted frame source or request differs')
    actual_usd=pc._transform(np.linalg.inv(np.asarray(drawable['view']).T))
    link=pc._transform(np.asarray(source['link6_world']))
    optical_mount=usd_camera_transform(t_ec)
    rendered_scanner=pc.scanner_from_ee(actual_usd@pc.inverse_pose(optical_mount))
    physical_scanner=pc.scanner_from_ee(link)
    goal=source['fixed_world_goal']
    relative=pc.pose_error(rendered_scanner,physical_scanner)
    task=pc.pose_error(rendered_scanner,goal)
    for error in (relative,task,pc.pose_error(physical_scanner,goal)):
        check_arrived_hold(*error,source['dq'])
    return dict(guard='owned_drawable_physical_hold_v1',source_ref=ref,link6_world=link.tolist(),
        dq=source['dq'],fixed_world_goal=goal,rendered_scanner_world=rendered_scanner.tolist(),
        physical_error_m_rad=list(relative),task_error_m_rad=list(task),
        timing='matched drawable view; latest completed mounted feedback at drawable notification during held request')


def validate_payload(data, metadata):
    scan = metadata.get('scan', {})
    depth, xyz, rgba = (data.get(key) for key in ('depth', 'xyz_world', 'rgba'))
    if (scan.get('contract') != CONTRACT or not isinstance(depth, np.ndarray)
            or not isinstance(xyz, np.ndarray) or not isinstance(rgba, np.ndarray)
            or depth.dtype != np.float32 or xyz.dtype != np.float32 or depth.shape != rgba.shape[:2]
            or xyz.ndim != 2 or xyz.shape != (scan.get('point_count'), 3) or not len(xyz)
            or not np.isfinite(xyz).all() or scan.get('depth_sha256') != digest(depth)
            or scan.get('xyz_sha256') != digest(xyz) or scan.get('rgba_sha256') != digest(rgba)):
        raise ValueError('Scan arrays and custody manifest differ')
    near, far = scan['clip_m']
    valid=np.isfinite(depth) & (depth>0) & (depth>=near) & (depth<=far)
    if 'measurement_profile' in scan:
        from _cr12_scanner_measurement import measured
        valid, expected = measured(depth, valid, scan['measurement_profile'])
        if any(scan.get(key) != value for key,value in expected.items()):
            raise ValueError('Scan measurement metadata differs from raw depth and profile')
    k=np.asarray(scan['intrinsics_px'])
    transform=np.asarray(scan['camera_ros_to_world'])
    if (np.count_nonzero(valid)!=len(xyz) or k.shape!=(3,3) or transform.shape!=(4,4)
            or not np.isfinite(k).all() or not np.isfinite(transform).all()):
        raise ValueError('Scan geometry and valid axial samples differ')


def export(folder, custody):
    from PIL import Image

    folder.mkdir(exist_ok=True, parents=True)
    metadata = custody['metadata']
    validate_payload(custody, metadata)
    Image.fromarray(custody['rgba']).save(folder/'capture.png')
    np.save(folder/'depth.npy', custody['depth'], allow_pickle=False)
    xyz = custody['xyz_world']
    header = ('ply\nformat binary_little_endian 1.0\nelement vertex %d\n'
              'property float x\nproperty float y\nproperty float z\nend_header\n') % len(xyz)
    with (folder/'pointcloud_world.ply').open('wb') as stream:
        stream.write(header.encode('ascii'))
        stream.write(xyz.astype('<f4',copy=False).tobytes(order='C'))
    (folder/'capture_metadata.json').write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding='utf8')

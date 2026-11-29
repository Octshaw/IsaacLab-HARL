"""Offline R2 check of a mounted capture, including independent raw-source and mesh comparisons."""
import json
from pathlib import Path
import numpy as np
from PIL import Image

from _cr12_camera_mount import resolve_scenario_mount
from _cr12_layout_b_workpiece import geometry
from _cr12_rgbd_scan import validate_payload, verify_mounted_frame
from _cr12_surface_contract import CONFIG,REVIEWED,PREPARED,S2A,S2A_ASSIGNED,SurfaceContract
from _cr12_surface_viewpoints import Intersections,component_labels
from _cr12_transport_envelope import DEFAULT_URDF


def review(folder):
    read=lambda name:json.loads((folder/name).read_bytes())
    m=read('capture_metadata.json')
    scan=m['scan']
    draw=scan['drawable']
    with Image.open(folder/'capture.png') as im:
        rgba=np.array(im)
    z=np.load(folder/'depth.npy',allow_pickle=False)
    with (folder/'pointcloud_world.ply').open('rb') as f:
        header,body=f.read().split(b'end_header\n',1)
    xyz=np.frombuffer(body,'<f4').reshape(-1,3)
    assert ('element vertex %d\n'%len(xyz)).encode() in header
    validate_payload(dict(rgba=rgba,depth=z,xyz_world=xyz),m)
    v,u=np.nonzero(np.isfinite(z)&(z>=.1)&(z<=.5))
    h,w=z.shape
    p=np.array(draw['projection'])
    # Invert the clip-space equations directly, with the stored image orientation.
    x=(2*(u+.5)/w-1+p[2,0])/p[0,0]
    y=(1-2*(v+.5)/h+p[2,1])/p[1,1]
    camera_world=np.linalg.inv(np.array(draw['view']).T)
    optical=np.stack([x*z[v,u],y*z[v,u],-z[v,u]],axis=1)
    rebuilt=optical@camera_world[:3,:3].T+camera_world[:3,3]
    max_diff=float(np.max(abs(rebuilt-xyz)))
    np.testing.assert_array_equal(rebuilt.astype(np.float32),xyz)
    frozen=read('preflight.json')
    selected=next(path for path in (REVIEWED,PREPARED,S2A,S2A_ASSIGNED)
                  if any(Path(name).name==path.name for name in frozen['direct_input_sha256']))
    c=SurfaceContract(frozen['scenario']['horizon'],input_path=selected)
    np.testing.assert_array_equal(frozen['initial']['scanner'],c.scenario.world_goal(m['task_id']))
    task=m['task_id']
    ref=m['frame_pose_check']['source_ref']
    events={}
    physical=None
    from _cr12_multi_robot_business_review import BusinessCameraSink
    sink=BusinessCameraSink(scenario=c.scenario)
    sink.frame_pose_guard=c.frame_pose_guard
    # Feed only the isolated request's real source/ON/data records to the camera reviewer.
    # The fixture has no natural Authority transition to review.
    r=m['robot_id']
    with (folder/'probe_trace.jsonl').open() as f:
        for line in f:
            row=json.loads(line)
            sequence=dict(journal_sequence=row['journal_sequence'])
            if row['event']=='m2_source_boundary':
                sink.observe_source(r,row['samples'][r],sequence)
            if row.get('robot_id')==r:
                if row['event']=='m2_camera_on':
                    sink.cameras[r]=dict(on=None,data=None,ids=row['ids'],scan_contract=c.scan_contract)
                if row['event'] in ('mounted_native_sample','m2_camera_on','m2_camera_data'):
                    sink.consume(row,sequence)
            if row['journal_sequence']==ref['journal_sequence']:
                assert row['event']==ref['event'] and row['robot_id']==m['robot_id']
                physical=row['sample']
            if row['event'] in ('m2_camera_on','m2_camera_data','m2_camera_off_requested'):
                events[row['event']]=row
    assert sink.cameras[r]['accepted_scan']['xyz_sha256']==scan['xyz_sha256']
    assert physical['clock']==ref['clock'] and events['m2_camera_data']['metadata']==m
    owner=read('native.json')['owner_summary']
    on=events['m2_camera_on']['on_boundary']
    assert draw['product']==m['render_product_path']==owner['render_product_path']
    assert draw['swh_frame']==m['source_frame']==m['rendering_frame']>on['source_frame_baseline']
    assert m['fresh'] and draw['generation']==m['project_request_generation']
    assert owner['off']['confirmed'] and not owner['off']['updates_enabled']
    assert owner['request_reuse']['windows'][-1]['business_off']
    assert read('camera_result.json')['phase_history'][-1]['state']=='SUCCEEDED_OFF'
    context=dict(robot_id=m['robot_id'],capture_id=on['capture_id'],source_clock=physical['clock'],source_ref=ref,
        link6_world=physical['body_poses']['link_6'],dq=physical['dq'],fixed_world_goal=c.scenario.world_goal(task).tolist())
    checked=verify_mounted_frame(dict(product=draw['product'],frame=draw['swh_frame'],view=draw['view'],physical_context=context),
        m,(m['robot_id'],resolve_scenario_mount(DEFAULT_URDF,c.scenario).t_ec),owner['render_product_path'],
        on_time=on['boundary']['simulation_time'],receive_clock=m['received_context']['source_clock'])
    np.testing.assert_allclose(checked['physical_error_m_rad'],m['frame_pose_check']['physical_error_m_rad'],rtol=0,atol=1e-12)
    spec,mesh,vertices=geometry(c.scenario)
    faces=np.asarray(mesh.faces)
    rays=Intersections(vertices[faces])
    labels=component_labels(faces,len(vertices))
    target=json.loads((CONFIG/'final_targets.json').read_bytes())[task]
    panel=labels[next(hit['first_face'] for hit in target['rays'] if hit['selected_panel'])]
    hits=[]
    for j in (80,240,400):
        for i in (80,320,560):
            direction=camera_world[:3,:3]@[(2*(i+.5)/w-1+p[2,0])/p[0,0],(1-2*(j+.5)/h+p[2,1])/p[1,1],-1]
            face,expected=rays.first(camera_world[:3,3],direction)
            hits.append(dict(pixel=[i,j],selected_panel=bool(face is not None and labels[face]==panel),
                expected_z=expected,measured_z=float(z[j,i]) if np.isfinite(z[j,i]) else None))
    return dict(valid_count=len(xyz),measured_range_m=[float(z[v,u].min()),float(z[v,u].max())],
        world_max_float32_rounding_m=max_diff,frame=draw['swh_frame'],renderer_frame=draw['renderer_frame'],
        source=ref,check=checked,mesh_samples=hits,custody_sha256=scan['xyz_sha256'],normal_off=True)


if __name__=='__main__':
    import sys
    directory=Path(sys.argv[1])
    result=review(directory)
    (directory/'independent_scan_review.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(result['valid_count'],result['measured_range_m'],result['mesh_samples'])

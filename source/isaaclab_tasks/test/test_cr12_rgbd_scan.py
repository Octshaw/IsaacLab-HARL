"""Synthetic camera port; real request, delivery, reward, retirement and reviewer."""
from fractions import Fraction
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import test_cr12_m3n50_a2_integration as base
import test_cr12_camera_capture as sdk
from _cr12_m2_a_representative import RepresentativeContract
from _cr12_multi_robot_business_review import BusinessCameraSink
from _cr12_rgbd_scan import CONTRACT, reconstruct, validate_payload


class OpticalPort:
    def get_clipping_range(self):
        return .01, 10.

    def get_intrinsics_matrix(self):
        return np.array([[500.,0.,320.],[0.,500.,240.],[0.,0.,1.]])

    def get_view_matrix_ros(self):
        view = np.eye(4)
        view[0,3] = -1.
        return view

    def get_world_points_from_image_coords(self, uv, z):
        return np.c_[1+(uv[:,0]-320)*z/500, (uv[:,1]-240)*z/500, z]

    def get_world_pose(self, camera_axes):
        assert camera_axes=='ros'
        return np.array([2.,0.,0.]), np.array([1.,0.,0.,0.])


def test_depth_validity_geometry_and_buffer_ownership():
    rgba=np.zeros((2,4,4),np.uint8)
    z=np.array([[np.nan,np.inf,-1,0],[.001,11,2,3]],np.float32)
    camera=OpticalPort()
    data,scan=reconstruct(camera,{'distance_to_image_plane':z},rgba,1.)
    expected=camera.get_world_points_from_image_coords(np.array([[2,1],[3,1]]),np.array([2,3]))
    np.testing.assert_allclose(data['xyz_world'],expected)
    mounted,manifest=reconstruct(camera,{'distance_to_image_plane':z},rgba,1.,mounted=True)
    np.testing.assert_allclose(mounted['xyz_world'],expected+[1.,0.,0.])
    assert manifest['camera_ros_to_world'][0][3]==2.
    z[:]=0
    assert data['depth'][1,2]==2
    validate_payload(dict(data,rgba=rgba),{'scan':scan})
    for key in ('depth','xyz_world'):
        with pytest.raises(ValueError):
            validate_payload({**data,key:None,'rgba':rgba},{'scan':scan})
        with pytest.raises(ValueError):
            data[key].setflags(write=True)
    for invalid in (z, np.zeros((0,),np.float32),None):
        assert reconstruct(camera,{'distance_to_image_plane':invalid},rgba,1.) is None


def scan_port(owner,monkeypatch):
    owner.scan_contract=CONTRACT
    camera=owner.camera
    optical=OpticalPort()
    for name in ('get_clipping_range','get_intrinsics_matrix','get_view_matrix_ros','get_world_points_from_image_coords','get_world_pose'):
        monkeypatch.setattr(camera,name,getattr(optical,name),raising=False)
    camera.prim=SimpleNamespace(GetStage=lambda:object())
    monkeypatch.setitem(sys.modules,'pxr',SimpleNamespace(UsdGeom=SimpleNamespace(GetStageMetersPerUnit=lambda stage:1.)))
    camera._rgb_annotator.attach=lambda paths:None
    camera._custom_annotators={'distance_to_image_plane':SimpleNamespace(detach=lambda paths:None,attach=lambda paths:None)}
    depth=np.full((480,640),np.inf,np.float32)
    original=type(camera).__mro__[1]._data_acquisition_callback
    def update(cam,event):
        original(cam,event)
        cam._current_frame['distance_to_image_plane']=depth
    monkeypatch.setattr(type(camera).__mro__[1],'_data_acquisition_callback',update)
    return depth


def test_rgbd_through_representative_delivery(tmp_path,monkeypatch):
    contract=RepresentativeContract()
    fixture=base.layout.Fixture(scenario=contract.scenario)
    try:
        owner=fixture.team.owners[1]
        depth=scan_port(owner,monkeypatch)
        def acquire_and_close(f,robots):
            assert robots==[1]
            def emit():
                f.frame+=1
                f.source+=Fraction(1,30)
                f.stream.emit(sdk.event(owner.product_path,f.frame,f.source))
            emit()
            assert owner.poll_snapshot() is None
            assert f.team.accept_snapshot(1,now=f.wall) is None
            assert not f.team.requests[1].acquired
            depth[100,200]=1.5
            emit()
            custody=f.team.accept_snapshot(1,now=f.wall)
            assert custody['metadata']['source_frame']==f.frame
            assert custody['xyz_world'].shape==(1,3)
            depth.fill(0)
            assert custody['depth'][100,200]==1.5
            f.runtimes[1].source_now=f.source
            f.team.request_off(1,f.wall,business_off=True)
            f.outer+=1
            f.team.observe_outer(f.outer,f.wall)
        monkeypatch.setattr(base.TeamFixture,'data_off',acquire_and_close)
        base.run_chain(fixture,tmp_path,representative=contract)
        receipt=fixture.team.deliveries[1]
        custody=receipt.pending.custody
        assert custody.depth[100,200]==1.5 and not custody.xyz_world.flags.writeable
        rows=[json.loads(s) for s in (tmp_path/'nearest_reward.jsonl').read_text().splitlines()]
        positive=[r for r in rows if r.get('delta_completion')]
        assert len(positive)==1 and positive[0]['team_reward']==pytest.approx(.9996)
        assert rows[-1]['event']=='next_open' and rows[-1]['authority_receipt_id']==positive[0]['authority_receipt_id']
        data=next(v for n,v in fixture.events if n=='m2_camera_data')
        on=next(v for n,v in fixture.events if n=='m2_camera_on')['on_boundary']
        def reviewer():
            sink=BusinessCameraSink(scenario=contract.scenario)
            sink.cameras[1]=dict(ids=fixture.team.ids[1],on=on,data=None,scan_contract=CONTRACT)
            return sink
        reviewer()._data(data)
        missing=dict(data,metadata=dict(data['metadata']))
        del missing['metadata']['scan']
        with pytest.raises((ValueError,RuntimeError,AssertionError)):
            reviewer()._data(missing)
    finally:
        fixture.close()


@pytest.mark.parametrize('lightweight',[False,True])
def test_two_scan_requests_keep_separate_clouds_and_close(monkeypatch,tmp_path,lightweight):
    from test_cr12_shared_requests_camera import SharedCameraFixture
    from run_cr12_isolated_camera import CameraRuntime

    f=SharedCameraFixture()
    try:
        owner=f.team.owners[1]
        depth=scan_port(owner,monkeypatch)
        depth[100,200]=1.5
        f.begin()
        f.start_capture((0,1))
        def send(frame,stamp):
            f.stream.emit(sdk.event(owner.product_path,frame,stamp))
        send(100,Fraction(31,5))
        first=f.team.accept_snapshot(1,now=f.wall)
        f.runtimes[1].source_now=Fraction(7)
        f.team.request_off(1,f.wall,business_off=True)
        f.team.observe_outer(1,f.wall)
        f.intervals()
        from _cr12_multi_robot_runtime import MultiRobotRuntime,Slot
        entries=[]
        host=SimpleNamespace(slots=[Slot(0),Slot(1)],lightweight=lightweight,camera_team=f.team,
            output_dir=tmp_path,artifacts=[],profile=SimpleNamespace(measurement_profile=True),
            event=lambda event,**fields:entries.append((event,fields)),_check_task_wall=lambda s:None)
        host.slots[1].sample=f.samples(f.bridge._last_step)[1]
        f.team.lightweight=owner.lightweight=lightweight
        f.finish((1,),on_delivery=lambda r,receipt:MultiRobotRuntime._save_delivery(host,r,receipt))
        assert entries[-1][0]==('m2_scan_delivery' if lightweight else 'm2_artifact_saved')
        assert entries[-1][1]['metadata']['scan']['point_count']==1
        assert bool(list(tmp_path.rglob('*.ply'))) is (not lightweight)
        assert bool(list(tmp_path.rglob('*.png'))) is (not lightweight)
        assert len(owner._retired_snapshots)==int(not lightweight)
        assert len(owner.retired_captures())==1
        events=dict((name,row) for name,row in f.events if row.get('robot_id')==1)
        receipt_row=events['m2_receipt']
        receipt=receipt_row['receipt']
        sink=BusinessCameraSink(scenario=f.scenario)
        sink.active[1]=receipt
        sink.cameras[1]=dict(ids=receipt,on=events['m2_camera_on']['on_boundary'],data=None,scan_contract=CONTRACT)
        sink._last_completion=dict(robots={1},receipts={1:receipt},cancelled=set(),outcome={k:receipt[k] for k in ('authority_receipt_id','facts_consume_token')})
        sink._data(events['m2_camera_data'])
        sink._receipt(receipt_row)
        tampered=dict(receipt_row['metadata'],scan={**receipt_row['metadata']['scan'],'xyz_sha256':'0'*64})
        sink._last_completion['receipts']={1:receipt}
        with pytest.raises((ValueError,RuntimeError,AssertionError)):
            sink._receipt(dict(receipt_row,metadata=tampered))
        f.begin()
        f.source=Fraction(7)
        f.start_capture((1,))
        send(100,Fraction(31,5))
        assert owner.poll_snapshot() is None
        depth[100,200]=2.
        send(102,Fraction(9))
        second=f.team.accept_snapshot(1,now=f.wall)
        assert second['metadata']['capture_id']!=first['metadata']['capture_id']
        assert second['metadata']['project_request_generation']!=first['metadata']['project_request_generation']
        for key in ('depth','xyz_world','rgba'):
            assert not np.shares_memory(first[key],second[key])
            assert not first[key].flags.writeable
        assert first['xyz_world'][0,2]==1.5 and second['xyz_world'][0,2]==2.
        f.runtimes[1].source_now=Fraction(10)
        f.team.request_off(1,f.wall,business_off=True)
        f.team.observe_outer(2,f.wall)
        assert f.team.requests[1].state=='SUCCEEDED_OFF'
        blocked=tmp_path/'occupied'
        blocked.touch()
        archive=SimpleNamespace(folder=blocked,scan_export_pending=second,frame_record={})
        CameraRuntime.archive_closed_scan(archive,f.team.requests[1])
        assert archive.frame_record['export_status']=='FAILED' and not f.team.requests[1].artifact_saved
        assert f.team.requests[1].acquired and f.team.requests[1].state=='SUCCEEDED_OFF'
    finally:
        f.close()


def test_drawable_joins_swh_to_exact_resource_and_copies_padded_rows():
    import ctypes
    from threading import RLock
    from _cr12_drawable_scan import DrawableScan

    owner=SimpleNamespace(_accepting=True,_snapshot=None,_active_generation=1,_baseline_frame=11,
        product_path='/Render/test_owned',resolution=(3,2))
    reader=DrawableScan.__new__(DrawableScan)
    reader.owner=owner
    reader.lock=RLock()
    reader.events={}
    reader.pending=None
    reader.diagnostics=dict(drawables=0,copies={},errors=[])
    requests={}
    def submit(callback,resource,metadata):
        requests[resource]=callback
    reader.interface=SimpleNamespace(capture_next_frame_rp_resource_callback=submit)
    projection=np.eye(4)
    projection[0,0]=2.
    projection[1,1]=3.
    reader.texture=SimpleNamespace(get_frame_info=lambda handle:dict(swh_frame_number=21,frame_number=20,
        view=np.eye(4),projection=projection),get_aov_info=lambda handle,include_texture:[
        dict(name=n,texture=dict(format=fmt,rp_resource=n)) for n,fmt in
        [('LdrColor','RGBA8_UNORM'),('DistanceToImagePlaneSD','R32_SFLOAT')]])
    reader.drawable(SimpleNamespace(payload=dict(result_handle=44)))
    z=np.array([[1,2,3,999],[4,5,6,999]],np.float32)
    pixels=np.arange(32,dtype=np.uint8).reshape(2,16)
    capsule=ctypes.PYFUNCTYPE(ctypes.py_object,ctypes.c_void_p,ctypes.c_char_p,ctypes.c_void_p)(
        ('PyCapsule_New',ctypes.pythonapi))
    for name,buf,fmt in [('LdrColor',pixels,'RGBA8_UNORM'),('DistanceToImagePlaneSD',z,'R32_SFLOAT')]:
        requests[name](capsule(buf.ctypes.data,None,None),buf.nbytes,3,2,fmt)
    z.fill(0)
    pixels.fill(0)
    def notify(frame,product=owner.product_path):
        reader.note_event(dict(source_frame=frame,render_product_path=product),
            dict(rendering_frame=frame,rendering_time=.1),object())
    notify(20)
    notify(21,'/Render/other')
    assert reader.take() is None
    notify(21)
    slot,(event,_,_)=reader.take()
    assert slot['renderer_frame']==20 and slot['frame']==event['source_frame']==21
    assert not reader.diagnostics['errors']
    rgba=slot['buffers']['LdrColor']
    depth=slot['buffers']['DistanceToImagePlaneSD']
    assert depth.tolist()==[[1,2,3],[4,5,6]] and rgba[1,0,0]==16
    packet,meta=reconstruct(OpticalPort(),{'distance_to_image_plane':depth},rgba,1.,drawable=slot)
    np.testing.assert_allclose(packet['xyz_world'][0],[-1/3,1/6,-1])
    assert meta['point_count']==6
    reader.pending=slot
    owner._active_generation=2
    assert reader.take() is None and reader.pending is None


@pytest.mark.parametrize('profile,expected_z',[(None,2.),('trackscan_sharp49_ideal_v1',.25)])
def test_initial_warmup_cannot_publish_and_owned_readback_closes(monkeypatch,profile,expected_z):
    from threading import RLock
    from test_cr12_shared_requests_camera import SharedCameraFixture
    from _cr12_drawable_scan import DrawableScan

    fixture=SharedCameraFixture()
    try:
        owner=fixture.team.owners[1]
        scan_port(owner,monkeypatch)
        owner.measurement_profile=profile
        warm=[]
        owner._warmup_before_first_request=True
        owner._initial_scan_warmup=lambda source,frame:warm.append(source['source_frame'])
        owner.camera.resume()
        owner._set_updates(True,'diagnostic')
        fixture.stream.emit(sdk.event(owner.product_path,90,Fraction(4)))
        owner.camera.pause()
        owner._set_updates(False,'diagnostic_off')
        owner._initial_scan_warmup=None
        assert warm==[90] and owner.poll_snapshot() is None and not owner._request_windows
        fixture.begin()
        fixture.start_capture((0,1))
        assert owner._baseline_frame>=90
        reader=DrawableScan.__new__(DrawableScan)
        reader.owner=owner
        reader.lock=RLock()
        reader.events={}
        reader.diagnostics={}
        owner._drawable_scan=reader
        pixels=np.full((480,640,4),25,np.uint8)
        depth=np.full((480,640),np.inf,np.float32)
        depth[30,10]=expected_z
        if profile:
            depth[30,11:13]=[.05,2.]
        reader.pending=dict(frame=100,renderer_frame=99,handle=1,product=owner.product_path,
            generation=owner._active_generation,view=np.eye(4),projection=np.eye(4),
            buffers=dict(LdrColor=pixels,DistanceToImagePlaneSD=depth))
        fixture.stream.emit(sdk.event(owner.product_path,100,Fraction(31,5)))
        custody=fixture.team.accept_snapshot(1,now=fixture.wall)
        assert custody['metadata']['scan']['drawable']['renderer_frame']==99
        assert custody['metadata']['source_frame']==100 and custody['xyz_world'].shape==(1,3)
        depth.fill(0)
        pixels.fill(0)
        assert custody['depth'][30,10]==expected_z and custody['rgba'][0,0,0]==25
        fixture.runtimes[1].source_now=Fraction(7)
        fixture.team.request_off(1,fixture.wall,business_off=True)
        fixture.team.observe_outer(1,fixture.wall)
        assert fixture.team.requests[1].state=='SUCCEEDED_OFF'
    finally:
        fixture.close()


def test_atomic_replace_survives_one_transient_windows_denial(tmp_path,monkeypatch):
    import _cr12_compact_closeout_io as io
    dest=tmp_path/'result.json'
    io.atomic_compact_json(dest,{'ordinal':1})
    replace=io.os.replace
    attempts=[]
    def locked_once(src,dst):
        attempts.append((src,dst))
        if len(attempts)==1:
            assert json.loads(dest.read_bytes())=={'ordinal':1}
            error=PermissionError('simulated sharing denial')
            error.winerror=5
            raise error
        replace(src,dst)
    monkeypatch.setattr(io.os,'replace',locked_once)
    io.atomic_compact_json(dest,{'ordinal':2})
    assert len(attempts)==2 and json.loads(dest.read_bytes())=={'ordinal':2}

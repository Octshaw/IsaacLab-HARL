"""Opt-in accepted-window OFF, using production Camera/Authority and synthetic SDK events."""
from fractions import Fraction
import numpy as np
import pytest
from test_cr12_shared_requests_camera import SharedCameraFixture
import test_cr12_camera_capture as sdk
from _cr12_camera_capture import CameraCaptureError
from _cr12_multi_robot_business_review import BusinessCameraSink

def test_product_reuse_business_close():
    f=SharedCameraFixture()
    try:
        f.begin();f.start_capture((0,1))
        port=f.runtimes[1];owner=f.team.owners[1]
        def send(frame,time):f.stream.emit(sdk.event(owner.product_path,frame,time))
        send(100,Fraction(31,5));snapshot=f.team.accept_snapshot(1,now=f.wall)
        assert snapshot is not None
        port.source_now=Fraction(7)
        f.team.request_off(1,f.wall,business_off=True)
        f.team.observe_outer(1,f.wall)
        assert f.team.requests[1].state=='SUCCEEDED_OFF' and owner._off['opportunity_count']==0
        send(101,Fraction(13,2))
        assert not owner._errors and owner._off['in_flight_event_count']==1
        f.intervals();f.finish((1,));f.begin()
        f.source=Fraction(7);f.start_capture((1,))
        send(99,Fraction(25,4));send(100,Fraction(31,5))
        assert owner.poll_snapshot() is None and not owner._errors
        send(102,Fraction(9))
        new=f.team.accept_snapshot(1,now=f.wall)
        assert new['metadata']['capture_id']!=snapshot['metadata']['capture_id']
        assert not snapshot['rgba'].flags.writeable and not np.shares_memory(new['rgba'],snapshot['rgba'])
        port.source_now=Fraction(10);port.product.hydra_texture.ignore_switch=True
        with pytest.raises(CameraCaptureError):f.team.request_off(1,f.wall,business_off=True)
    finally:f.close()


def test_post_off_new_source_remains_a_failure():
    f=SharedCameraFixture()
    try:
        f.begin();f.start_capture((0,1))
        owner=f.team.owners[1];port=f.runtimes[1]
        f.stream.emit(sdk.event(owner.product_path,100,Fraction(31,5)))
        f.team.accept_snapshot(1,now=f.wall)
        port.source_now=Fraction(7)
        f.team.request_off(1,f.wall,business_off=True)
        evidence=f.team.observe_outer(1,f.wall)[1]
        assert evidence['updates_enabled'] is False and evidence['confirmed']
        assert not evidence['diagnostic_quiet_confirmed'] and not owner._released
        sink=object.__new__(BusinessCameraSink)
        ids=f.team.ids[1]
        sink.cameras={1:dict(off=owner._off.copy(),ids=ids,last_outer=None,opportunities=0,quiet=0,data={'observed':True})}
        sink._camera_count=lambda *args:None
        sink._off(dict(robot_id=1,ids=ids,evidence=evidence))
        assert sink.cameras[1]['confirmed']
        f.stream.emit(sdk.event(owner.product_path,104,Fraction(8)))
        assert owner._errors and not owner._off['confirmed']
        with pytest.raises(CameraCaptureError):owner.eligible_to_retire(ids,hold_verified=True)
    finally:f.close()


@pytest.mark.parametrize('acquired', [False, True])
def test_cancel_uses_detailed_close_even_when_business_off_requested(acquired):
    fixture = SharedCameraFixture()
    try:
        fixture.begin()
        fixture.start_capture((0, 1))
        owner = fixture.team.owners[1]
        if acquired:
            fixture.stream.emit(sdk.event(owner.product_path, 100, Fraction(31, 5)))
            assert fixture.team.accept_snapshot(1, now=fixture.wall)
        request = fixture.team.requests[1]
        request.cancel(fixture.wall)
        fixture.runtimes[1].source_now = Fraction(7)
        fixture.team.request_off(1, fixture.wall, business_off=True)
        evidence = fixture.team.observe_outer(1, fixture.wall)[1]
        assert not evidence['confirmed'] and not evidence.get('business_off')
        assert not owner._released
    finally:
        fixture.close()

import numpy as np
import pytest

from test_cr12_rgbd_scan import OpticalPort
from _cr12_camera_mount import VirtualCameraConfig
from _cr12_rgbd_scan import reconstruct,validate_payload
from _cr12_scanner_measurement import NAME, configure, profile


def test_optical_selection():
    data=profile()
    spec=data['manufacturer_specification']
    params=data['derived_simulation_parameter']
    base=VirtualCameraConfig((0,0,0),(),(),'','')
    config=configure(base,NAME)
    assert base.horizontal_fov_deg==60
    assert config.resolution==(640,480)
    assert (config.near_m,config.far_m)==(.01,10.)
    np.testing.assert_allclose(params['measurement_depth_range_m'],
        spec['nominal_standoff_m']+np.array([-1,1])*spec['depth_of_field_m']/2)
    raw=config.usd_optics()
    apertures=np.array([raw['horizontalAperture'],raw['verticalAperture']])
    slope=apertures/raw['focalLength']
    np.testing.assert_allclose(.5*slope,[.6,.45])
    np.testing.assert_allclose(np.degrees(2*np.arctan(slope/2)),[params['horizontal_fov_deg'],params['vertical_fov_deg']])
    np.testing.assert_allclose(config.resolution/slope,np.repeat(params['nominal_focal_px'],2))
    with pytest.raises(ValueError):
        configure(base,'other')


def test_measurement_boundaries_and_raw_depth():
    z=np.array([[np.nan,np.inf,-1,0,.001,11,.02,.099,.1,.3,.5,.501,9]],np.float32)
    rgba=np.ones((*z.shape,4),np.uint8)
    data,scan=reconstruct(OpticalPort(),{'distance_to_image_plane':z},rgba,1.,measurement_profile=NAME)
    assert (scan['raw_invalid'],scan['near_excluded'],scan['far_excluded'],scan['effective_point_count'])==(6,2,2,3)
    np.testing.assert_array_equal(data['depth'],z)
    np.testing.assert_array_equal(data['xyz_world'][:,2],z[0,8:11])
    validate_payload(dict(data,rgba=rgba),{'scan':scan})
    with pytest.raises(ValueError):
        validate_payload(dict(data,rgba=rgba),{'scan':dict(scan,far_excluded=0)})
    assert reconstruct(OpticalPort(),{'distance_to_image_plane':z[:,:8]},rgba[:,:8],1.,measurement_profile=NAME) is None

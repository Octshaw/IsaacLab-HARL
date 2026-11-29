import copy
import numpy as np
import pytest
import _cr12_pose_control as pc
from _cr12_camera_mount import usd_camera_transform
from _cr12_rgbd_scan import verify_mounted_frame
from _cr12_surface_contract import ROOT,REVIEWED,UNIFIED,SurfaceContract,natural_record
from _cr12_m2_a_representative import contract_from_record,verify_inputs


def test_versioned_natural_selection():
    record=natural_record(REVIEWED,ROOT/'logs/scan_assignment/cpu_r2',240,400.,600.)
    verify_inputs(record)
    c=contract_from_record(record)
    assert c.frame_pose_guard=='owned_drawable_physical_hold_v1' and c.c1_robots==(0,1,2)
    assert SurfaceContract(240,input_path=UNIFIED).frame_pose_guard is None


def test_frame_at_notification_before_snapshot():
    link=np.eye(4)
    link[:3,3]=[1.25,-.7,.5]
    mount=np.eye(4)
    mount[0,3]=.14
    physical=pc.scanner_from_ee(link)
    ctx=dict(link6_world=link,robot_id=1,capture_id='new',source_clock=[242,2.0167],
        source_ref=dict(event='mounted_native_sample',robot_id=1,physics_step=242,clock=[242,2.0167]),
        fixed_world_goal=physical,dq=[.0077]*6)
    product='/Render/Owned1'
    goal=usd_camera_transform(link@mount)
    goal[0,3]+=.000123041
    from scipy.spatial.transform import Rotation
    goal[:3,:3]=goal[:3,:3]@Rotation.from_rotvec([0,.000102108,0]).as_matrix()
    slot=dict(view=np.linalg.inv(goal).T,product=product,frame=12,physical_context=ctx)
    meta=dict(source_frame=12,render_product_path=product,camera_prim_path='/World/CR12_1/link_6/SingleViewCamera',capture_id='new')
    assert verify_mounted_frame(slot,meta,(1,mount),product,on_time=2.,receive_clock=[244,2.04])['physical_error_m_rad'][0]<.002
    for key,value in [('source_frame',11),('render_product_path','wrong'),('capture_id','previous'),('camera_prim_path','wrong')]:
        with pytest.raises(ValueError):verify_mounted_frame(slot,dict(meta,**{key:value}),(1,mount),product,on_time=2.,receive_clock=[244,2.04])
    bad=copy.deepcopy(slot)
    bad['view'][3,0]+=.05
    with pytest.raises(Exception,match='arrival tolerance'):verify_mounted_frame(bad,meta,(1,mount),product,on_time=2.,receive_clock=[244,2.04])

    with pytest.raises(ValueError):verify_mounted_frame(slot,meta,(1,mount),product,on_time=2.02,receive_clock=[244,2.04])


def test_active_and_unsubmitted_gap_are_distinct():
    # R1 U2 joint_2, from the completed feedback and the separately replayed next proposal.
    actual=np.zeros(6)
    previous=actual.copy()
    previous[1]=-.0349868536
    controller=pc.CommandIntegrator(previous,profile=pc.select_motion_profile(pc.DEMO_NO_ANCHOR))
    controller._proposal_limits(previous,actual)
    proposed=previous.copy()
    proposed[1]=-.0350199946
    with pytest.raises(pc.PoseCheckError,match='Accumulated command error'):
        controller._proposal_limits(proposed,actual)
    assert controller.generation==0 and np.array_equal(controller.previous,previous.astype(np.float32))
    with pytest.raises(pc.PoseCheckError,match='Raw DLS update'):
        controller.propose(actual,actual,np.full(6,.1))

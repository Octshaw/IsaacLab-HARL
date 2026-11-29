"""CPU boundary checks for unified C1, the released graphics query and departing under a new request."""
import json
import sys
import types
from types import SimpleNamespace as NS
import numpy as np
import pytest
from _cr12_surface_contract import CONFIG,INPUT,ROOT,UNIFIED,SurfaceContract,natural_record
from _cr12_m2_a_representative import contract_from_record,verify_inputs
from _cr12_multi_robot_runtime import MultiRobotRuntime
from _cr12_multi_robot_control import MultiRobotArmSession
from _cr12_mobile_base import se2_pose
from _cr12_reselected_control import ActualStartReference
from _cr12_pose_control import CommandIntegrator
from analyze_cr12_m3n50_recovery import Study
from test_cr12_surface_n4 import layout,BoundedTrainingEpisode,PolicyCapacity


def test_unified_external_entry_preserves_goals_and_masks():
    c=contract_from_record(natural_record(UNIFIED,ROOT/'logs/scan_assignment/unified_cpu',240,400.,600.))
    old=SurfaceContract(240,input_path=INPUT)
    assert old.c1_robots==(1,) and c.c1_robots==(0,1,2)
    assert c.scan_contract==old.scan_contract and c.off_policy==old.off_policy
    assert c.scenario.planning_policy.identity()==old.scenario.planning_policy.identity()
    verify_inputs(natural_record(UNIFIED,ROOT/'logs/scan_assignment/unified_cpu',240,400.,600.))
    assert set(c.scenario.endpoint_seeds)==set(old.scenario.endpoint_seeds)
    for r,t in c.scenario.endpoint_seeds:
        assert np.array_equal(c.scenario.world_goal(t),old.scenario.world_goal(t))
        assert (c.scenario.station(r,t)==old.scenario.station(r,t))==((r,t)!=(0,3))
    f=layout.Fixture(scenario=c.scenario)
    try:
        e=BoundedTrainingEpisode(f.bridge,capacity=PolicyCapacity(10,300),taskset_id=c.scenario.taskset_sha256,samples=f.samples(1))
        mask=e.current.policy_action_mask[0]
        assert tuple(mask.shape)==(10,301) and not mask[3:].any() and not mask[:3,4:300].any()
        assert [mask[r,:4].nonzero().flatten().tolist() for r in range(3)]==[[0,3],[1,2],[2,3]]
    finally:f.close()


def test_completed_transform_publication_preserves_graphics_guard(monkeypatch):
    import _cr12_camera_mount as mount
    physx=types.ModuleType('omni.physx')
    calls=[]
    physx.get_physx_interface=lambda:NS(update_transformations=lambda *args:calls.append(args))
    monkeypatch.setitem(sys.modules,'omni.physx',physx)
    monkeypatch.setattr(mount,'actual_camera_pose',lambda *args,**kw:{'pass':False})
    monkeypatch.setattr(mount,'read_local_mount',lambda *args:{'pass':True})
    monkeypatch.setattr(mount,'read_optics',lambda *args:{})
    stamp={'post_count':12}
    slot=NS(robot=0,source_ref={},graphics_queries=0,session=NS(phase='HOLD_CAPTURE'),
            sample={'clock':[12,.1],'body_poses':{'link_6':np.eye(4)}})
    owner=NS(camera=None,camera_prim_path='camera',device_identity=lambda:{})
    runtime=NS(_request_limit=lambda r:4,slots=[slot],profile=NS(publish_current_physics_to_usd=True),
        camera_team=NS(owners={0:owner}),event=lambda *a,**kw:None,camera_config=None,
        scenario=None,_idle_stamp=lambda:stamp)
    with pytest.raises(Exception,match='Camera pose or mount differs'):
        MultiRobotRuntime._graphics.__wrapped__(runtime,slot,stamp)
    assert calls==[(False,True,False,False)]


def test_all_pair_evidence_and_unchanged_speed_policy():
    current=SurfaceContract(240,input_path=UNIFIED)
    old=SurfaceContract(240,input_path=INPUT)
    rows=json.loads((CONFIG/'unified_pair_inventory.json').read_bytes())
    assert {(v['robot_id'],v['task_id']) for v in rows}=={(r,t) for r in range(3) for t in range(4)}
    assert len(rows)==12
    first=json.loads((CONFIG/'pair_inventory.json').read_bytes())
    old_pairs={(v['robot_id'],v['task_id']):v for v in first}
    assert current.scenario.planning_policy.planning_v_max==old.scenario.planning_policy.planning_v_max
    for row in rows:
        key=row['robot_id'],row['task_id']
        assert row['experiment_permitted']==(key in current.scenario.endpoint_seeds)
        if key in current.scenario.endpoint_seeds:
            assert row['ideal_A2_reached'] and row['sampled_geometry_pass']
            assert not any(trial['camera_finished'] for trial in row['native_trials'])
            if key!=(0,3):
                assert old_pairs[key]['route']['target_sha256']==row['route']['target_sha256']
                assert old_pairs[key]['route']['float32_metrics']==row['route']['float32_metrics']
    assert not getattr(current,'publish_current_physics_to_usd',False)


def test_departure_uses_new_binding_goal_and_measured_transport_endpoint():
    from _cr12_demo_spec import motion_for
    c=SurfaceContract(240,input_path=UNIFIED)
    s=Study(1)
    waypoint=c.departure_waypoints['r1_t1']
    base=se2_pose(*c.scenario.station(1,1))
    sample=s.sample(np.asarray(c.scenario.endpoint_seeds[1,1]),base)
    sample['clock']=[60,.5]
    session=NS(phase='TRANSPORT_JOINT_HOLD',segment_start_command_id=12,commits=12,pending=None,command=None,
        robot_id=1,scenario=c.scenario,standard_servo=False,
        model=s.model,controller=CommandIntegrator(sample['q'],profile=motion_for(c.scenario.profile,scenario=c.scenario)),
        goal=c.scenario.world_goal(2),task_id=2)
    import _cr12_task_station_planar_contract as planar
    carrier=dict(pose=base,pose_xyzw=planar._packet(base).astype(np.float32))
    sample.update(carrier=carrier,root_pose=base,dq=np.zeros(6))
    context=dict(s.guard,scenario=c.scenario.identity())
    events=[]
    def event(kind,**fields):
        events.append(kind)
        return dict(last_sequence=len(events))
    binding=NS(task_id=2,summary=lambda:{'task_id':2})
    slot=NS(robot=1,sample=sample,requests_started=2,binding=binding,request={'task_id':2},source_ref={},
            phase='CLAIMED',session=session,delivery=NS(summary=lambda:{'prior_receipt':1}))
    def bind(sample,*,request,completion_record,**kw):
        assert completion_record=={'prior_receipt':1} and session.task_id==1
        session.task_id=request['task_id']
    session.task_id=1
    session.begin_transport_hold=bind
    session.start_departure=lambda sample,wp:MultiRobotArmSession.start_departure(session,sample,wp)
    session.resume_transport=lambda sample,count:MultiRobotArmSession.resume_transport(session,sample,count)
    team=NS(bridge=NS(require_task_write=lambda r,b,step:None),_business_started=True,
        native_clock=lambda:slot.sample['clock'],_handoff_active=True,profile=c,scenario=c.scenario,
        _planning_arguments=lambda:dict(planning_policy=c.scenario.planning_policy),context={'robots':[None,context]},
        _capture_context=lambda r:{},event=event)
    MultiRobotRuntime._begin_route.__wrapped__(team,slot)
    assert slot.phase=='DEPARTING' and events==['m3n4_departure_start']
    assert isinstance(session.segment,ActualStartReference) and session.task_id==2
    assert np.array_equal(session.goal,c.scenario.world_goal(2)) and not np.allclose(session.goal,session.segment.goal)
    with pytest.raises(Exception): MultiRobotArmSession.resume_transport(session,sample,4975)
    from _cr12_reselected_control import propose
    import _cr12_pose_control as pc
    from _cr12_native_time import NATIVE_DT
    sample['dq']=np.zeros(6)
    for n in range(1,session.segment.total_steps+1):
        cmd,_,_=propose(session.controller,sample,session.segment,n)
        session.controller.commit(cmd,cmd.q,cmd.dq)
        measured=s.sample(cmd.q.astype(float),base)
        measured['dq']=cmd.dq
        measured['clock']=[60+n,.5+n*NATIVE_DT]
        session.monitor.observe(n,n*NATIVE_DT,pc.scanner_from_ee(measured['body_poses']['link_6']),
            session.segment.reference(n*pc.DT),session.segment.goal,measured['dq'])
        session.commits+=1
        sample=measured
        if session.monitor.reached:break
    assert session.monitor.reached and session.monitor.last_sample['stable_count']>=121
    from _cr12_multi_robot_scene import validate_slot_geometry
    measured.update(carrier=carrier,root_pose=base)
    assert validate_slot_geometry(context,measured,phase='TRANSPORT_JOINT_HOLD')['status']=='PASS'
    session.last_feedback={'clock':measured['clock']}
    slot.sample=measured
    MultiRobotRuntime._begin_route.__wrapped__(team,slot)
    assert slot.phase=='ROUTE' and slot.route_start==measured['clock'][0] and slot.route_submitted==0
    assert events==['m3n4_departure_start','m2_route_begin'] and session.transport_target_count==4975
    assert session.phase=='TRANSPORT_JOINT_HOLD' and np.array_equal(session.transport_q_hold,measured['q'])
    assert np.linalg.norm(session.transport_q_hold)>0 and session.task_id==2
    # Same contained posture at a later claim can start the route immediately.
    session.task_id=1
    slot.phase='CLAIMED'
    events.clear()
    MultiRobotRuntime._begin_route.__wrapped__(team,slot)
    assert slot.phase=='ROUTE' and events==['m2_route_begin']

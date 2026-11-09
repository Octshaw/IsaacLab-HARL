"""Isolated SOURCE/CPU route and space preview; no production/profile mutation.

Only nominal FK samples and current production route/geometry mathematics.
No physics, native state, contact qualification, or continuous sweep proof.
"""
from __future__ import annotations
import json
import hashlib
import math
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT/'scripts/environments'))
import numpy as np
import _cr12_pose_control as pc
import _cr12_shared_speed_margin_profile as profile
import _cr12_task_station_planar_contract as route
import _cr12_multi_robot_scene as scene
from _cr12_mobile_base import se2_pose
from _cr12_transport_envelope import load_cr12_geometry,DEFAULT_URDF


def main():
    scenario=profile.load_scenario()
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    geometry=load_cr12_geometry()
    contexts=[]
    for r in (0,1):
        colliders=[dict(path=f'/World/CR12_{r}/{p.body}/collisions/{p.name}',body=p.body,
            local_bbox_min=list(p.lower),local_bbox_max=list(p.upper)) for p in geometry.collision_parts]
        contexts.append(dict(info=dict(colliders=colliders),model=model,
            configuration=SimpleNamespace(CONTACT_OFFSET=.002),geometry=dict(colliders=colliders),
            envelope_geometry=geometry,scenario=scenario.identity()))
    context=dict(robots=contexts)
    q_nom=np.radians([0.,.5,-.5,0.,.5,0.])
    q_hold=q_nom.copy();q_hold[1]+=math.radians(.5)
    def sample(base,q):
        return dict(clock=[1,profile.H],q=q,dq=np.zeros(6),root_pose=base,
            body_poses=model.forward(q,base),carrier=dict(pose=base))
    def plan(r,before,after):
        base=se2_pose(*scenario.station(r,before))
        return route.compile_trajectory(route._packet(base).astype(np.float32).astype(float),base,
            robot_id=r,task_id=after,first_route=False,profile=profile.CANDIDATE,
            scenario=scenario,planning_policy=profile.PLANNING_POLICY)
    retreat=plan(0,0,1);takeover=plan(1,3,0)
    previews=[]
    for name,p,r,other_station,phase,qs in (
        ('cancel_retreat_r0_t0_to_t1',retreat,0,scenario.station(1,3),'TRANSPORT_JOINT_HOLD',(q_hold,q_nom)),
        ('takeover_r1_t3_to_t0',takeover,1,scenario.station(0,1),'TRANSPORT_JOINT_HOLD',(q_hold,q_nom))):
        indices=sorted(set(int(round(i)) for i in np.linspace(0,p['target_count']-1,21)))
        gaps=[];carrier_gaps=[];envelope=[];errors=[]
        for i in indices:
            bases=[None,None];bases[r]=p['A'][i];bases[1-r]=se2_pose(*other_station)
            samples=[sample(b,q) for b,q in zip(bases,qs)]
            phases=['IDLE_MAINTENANCE','IDLE_MAINTENANCE'];phases[r]=phase
            try:
                checked=scene.validate_team_candidates(context,samples,phases=phases)
                gaps.extend(x['minimum_axis_gap_m'] for x in checked['cross'])
                carrier_gaps.extend(x['carrier_min_axis_gap_m'] for x in checked['cross'])
                envelope.append(checked['local'][r][0]['evidence']['original_envelope']['contained'])
            except Exception as exc:
                errors.append(dict(index=i,type=type(exc).__name__,message=str(exc)))
        previews.append(dict(name=name,nominal_q_hold_rad=q_hold.tolist(),samples=len(indices),
            min_original_cross_axis_gap_m=min(gaps) if gaps else None,
            min_carrier_cross_axis_gap_m=min(carrier_gaps) if carrier_gaps else None,
            all_transport_envelope_contained=all(envelope) and bool(envelope),errors=errors,
            route_targets=p['target_count'],duration_s=p['metrics']['duration_s'],
            distance_m=p['metrics']['distance_m'],delta_yaw_rad=p['delta_yaw_rad'],
            linear_Aq=p['quantization']['linear_Aq_mps2'],angular_Aq=p['quantization']['angular_Aq_rps2']))
    same=se2_pose(*scenario.station(0,0))
    try:
        scene.cross_geometry(context,[sample(same,q_hold),sample(same,q_nom)])
        same_station=dict(rejected=False)
    except Exception as exc:
        same_station=dict(rejected=True,type=type(exc).__name__,category=getattr(exc,'category',None),message=str(exc))
    goal=scenario.world_goal(0)
    actual=pc.scanner_from_ee(model.forward(q_hold,same)['link_6'])
    def count(a,b,margin=1):
        d=math.hypot(b[0]-a[0],b[1]-a[1])+margin*.0005
        yaw=abs((b[3]-a[3]+math.pi)%(2*math.pi)-math.pi)+margin*.001
        return max(900,math.ceil(max(900*profile.H,1.875*max(0.,d)/profile.PLANNING_POLICY.planning_v_max,
            1.875*max(0.,yaw)/.15)/profile.H))+3
    align=lambda n:12*math.ceil(n/12)
    r01=count(scenario.initial_station(0),scenario.station(0,1))
    r12=count(scenario.initial_station(1),scenario.station(1,2))
    r010=count(scenario.station(0,1),scenario.station(0,0))
    r001=count(scenario.station(0,0),scenario.station(0,1))
    r123=count(scenario.station(1,2),scenario.station(1,3))
    r130=count(scenario.station(1,3),scenario.station(1,0))
    normal=1800;failure_position=960;cancel_hold=240;retry_wait=12
    a_first=align(r01+120+normal+1)
    release=align(a_first+r010+failure_position+cancel_hold+r001+1)
    b_first=align(r12+120+normal+1)
    b_other=align(b_first+r123+normal+1)
    start=max(release,b_other)+retry_wait
    ends=dict(peer_takeover=align(start+r130+normal+1),same_pair_retry=align(start+r010+normal+1))
    business=max(ends.values());source=business+4
    earliest=[count(scenario.initial_station(r),scenario.station(r,t),-1)+120 for r,t in ((0,1),(1,2))]
    joint=[business-e for e in earliest];getters=[source+j+4 for j in joint]
    carrier_each=[r01+r010+r001+r010,r12+r123+r130]
    carrier_team=max(r01+r010+r001+r12+r123+r130,r01+r010+r001+r010+r12+r123)
    ratio=max(source/3194,sum(joint)/4338)
    play=math.ceil(1734.046*ratio*1.2/500)*500
    cancelled_ticks=align(r010+failure_position+cancel_hold+r001+1)
    out=dict(scope='NOMINAL_SOURCE_FK_DISCRETE_PREVIEW_NOT_NATIVE_NOT_CONTINUOUS_SWEPT',
        scenario=scenario.identity(),fixed_task0_goal_sha256=hashlib.sha256(goal.astype('<f8').tobytes()).hexdigest(),
        same_station=same_station,nominal_biased_pose_error=pc.pose_error(actual,goal),previews=previews,
        explicit_limitations=['No current native source or contacts','Only 21 nominal poses per new route',
            'q_hold is a proposed offset fixture, not observed cancellation state',
            'Production compile task_id=1 denotes retreat waypoint only in this candidate; production needs separate route purpose preserving binding t0'],
        budget=dict(scope='REVIEW_CANDIDATE_ONLY_ONE_TRIGGERED_R0_T0_CANCEL_CASE',
            source_start_tolerances_m_rad=[.0005,.001],normal_request_ticks=normal,
            failed_position_cap=failure_position,cancel_hold_total_cap=cancel_hold,
            retry_wait_candidate_ticks=retry_wait,request_limits=[3,3],team_attempt_limit=5,
            success_tasks=4,extra_retreat_is_not_a_request=True,
            upper_route_targets=dict(initial_r0_t1=r01,initial_r1_t2=r12,r0_t1_t0=r010,
                r0_retreat_t0_t1=r001,r1_t2_t3=r123,r1_takeover_t3_t0=r130),
            r0_first_completion_upper=a_first,r0_release_upper=release,
            r1_first_completion_upper=b_first,r1_other_completion_upper=b_other,
            recovery_start_upper=start,branch_business_upper=ends,
            business_interval_limit=business,business_transition_limit=business//12,
            source_limit=source,source_robot_rows=2*source,physics_limit=business+8,
            joint_limits=joint,target_getter_limits=getters,target_getter_total=2*sum(getters),
            carrier_limits=carrier_each,carrier_total=carrier_team,
            logical_horizon_s=business/120.,evaluation_horizon_s=business*profile.H,
            playing_s=play,owned_tree_s=play+500,
            playing_updates=source+5*1200+240,cancelled_request_ticks=cancelled_ticks,
            cancelled_request_wall_s=math.ceil(cancelled_ticks*play/business/500)*500,
            normal_request_wall_s=5000,camera_query_limits=[3600,3600],camera_team_queries=6000,
            camera_on_limit=4,accepted_rgba_limit=4,rgba_bytes=4915200,
            wall_scope='same prior conservative engineering scaling, not predicted throughput',
            same_pair_retry_scope='permanent command interference remains; branch bounds its fifth attempt, not successful recovery'),
        forbidden_imports=[n for n in sys.modules if n.split('.')[0] in ('omni','pxr','isaacsim','carb')])
    target=Path(__file__).parents[1]/'space_cpu.json'
    target.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(output=str(target),same_station=same_station,nominal_biased_pose_error=out['nominal_biased_pose_error'],previews=previews),ensure_ascii=False))


if __name__=='__main__':main()

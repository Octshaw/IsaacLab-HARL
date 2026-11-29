"""CPU coverage of formal positioning constructors, feedback and the measured departure handoff."""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch

import numpy as np

from _cr12_arm_positioning_session import ArmPositioningError
from _cr12_demo_reference import POINT_TO_POINT, PointToPointMonitor
from _cr12_m2_a_representative import contract_from_record, verify_inputs
from _cr12_mobile_base import se2_pose
from _cr12_multi_robot_runtime import MultiRobotRuntime, Slot, pc, plain
from _cr12_native_time import NATIVE_DT
from _cr12_root_body_twist_reread import RereadEvidenceError
from _cr12_standard_joint_servo import reference
from _cr12_surface_contract import INTEGRATED_INPUT, POINT_INPUT, R4, R5B, ROOT, natural_record
from review_cr12_formal_servo import FormalNumeric
from review_cr12_surface_schedule import SurfaceStudy

sys.path.insert(0,str(ROOT/'source/isaaclab_tasks/test'))
from test_cr12_shared_requests_control import shared_arm_fixture, context
from test_cr12_multi_robot_control import move_clock

GROUP=ROOT/'logs/scan_assignment/s2_b_r5_b_r3_contract_integration'
PRIOR=GROUP.parent/'s2_b_r5_speed_integration'
read=lambda p:json.loads(p.read_bytes())


def freeze(path):
    return plain(natural_record(path,GROUP,12000,28800,46800))


class BoundaryFixture:
    """Only native ports, accepted prior business state and prior route feedback are fixtures."""
    def __init__(self,c,r,t,study):
        self.c=c
        self.f,s,kw=shared_arm_fixture(r,t,scenario=c.scenario,begin=False)
        slot=Slot(r)
        slot.adapter=self.f.adapter
        slot.sample=s
        slot.source_valid=slot.needs_arm=True
        slot.receipt=kw['source_receipt']
        slot.source_ref=kw['source_ref']
        slot.request=kw['request']
        slot.binding=NS(task_id=t,summary=lambda:dict(task_id=slot.binding.task_id))
        slot.requests_started=1
        self.slot=slot
        self.events=[]
        def event(ev,**row):
            self.events.append(plain(dict(event=ev,**row)))
            return dict(last_sequence=len(self.events))
        slots=[Slot(i) for i in range(3)]
        for i,peer in enumerate(slots):
            base=se2_pose(*c.scenario.station(i,(0,2,3)[i]))
            peer.sample=study.sample(c.scenario.endpoint_seeds[i,(0,2,3)[i]],base)
            peer.sample['carrier']=dict(pose=base)
        slots[r]=slot
        contexts=[dict(v,model=study.model) for v in study.contexts]
        contexts[r].update(study.guard,scenario=c.scenario.identity())
        self.team=NS(slots=slots,scenario=c.scenario,profile=c,context=dict(robots=contexts,scenario=c.scenario.identity()),
                _initial_post=2,_handoff_active=True,_business_started=True,bridge=NS(require_task_write=self.claim),
                native_clock=lambda:slot.sample['clock'],_capture_context=lambda _:context(self.f),_now=lambda:0,
                _scope=lambda *a:None,camera_team=NS(start_positioning=lambda *a,**kw:{}),
                servo_team=NS(read_parameters=lambda *a:None),tracking_diagnostic=None,
                _planning_arguments=lambda:dict(planning_policy=c.scenario.planning_policy),
                _carrier_limit=lambda _:c.scenario.execution_contract()['carrier_limits'][r],event=event)
        self.review=FormalNumeric(self.team.context,c.scenario)
        self.review.ids[r]=list(range(6))
        self.review.native.getters[r]['articulation.get_dof_limits']=dict(packet=dict(values=[slot.adapter.controller.limits.tolist()]))
        self.arm()
    def claim(self,r,b,step):
        assert r==self.slot.robot and b is self.slot.binding and step==self.slot.sample['clock'][0]
    def sync(self):
        self.review.sources=self.review.native.sources=[x.sample for x in self.team.slots]
        self.review.refs[self.slot.robot]=self.slot.source_ref['journal_sequence']
    def arm(self):
        MultiRobotRuntime._begin_arm.__wrapped__(self.team,self.slot)
        self.sync()
        self.review._consume(self.events[-1])
        self.session=self.slot.session
    def set_pose(self,q,base,step,dq=None):
        from _cr12_task_station_planar_contract import _packet
        s=dict(self.slot.sample)
        s.update(q=np.asarray(q),dq=np.zeros(6) if dq is None else np.asarray(dq),root_pose=base,
                 body_poses=self.session.model.forward(q,base),carrier=dict(s['carrier'],pose=base,
                 pose_xyzw=_packet(base).astype(np.float32)))
        move_clock(self.f,s,step)
        self.slot.sample=s
        self.slot.source_ref=dict(event='mounted_native_sample',robot_id=self.slot.robot,clock=list(s['clock']),
                                  journal_sequence=step*100+self.slot.robot)
        self.sync()
        return s
    def departure(self):
        s=self.slot
        base=se2_pose(*self.c.scenario.station(1,2))
        src=self.set_pose(self.c.scenario.endpoint_seeds[1,2],base,1100)
        # The prior completed scan/retirement and next Claim are explicit CPU fixtures.
        self.session.phase='REQUEST_COMPLETE'
        self.session.last_feedback=dict(clock=src['clock'])
        s.delivery=NS(summary=lambda:dict(cpu_prior_retirement=True))
        s.request=self.c.scenario.make_request(self.session.model,'SYNTHETIC_ONLY',1,1)
        s.binding.task_id=1;s.requests_started=2;s.phase='CLAIMED'
        MultiRobotRuntime._begin_route.__wrapped__(self.team,s)
        assert s.phase=='DEPARTING' and s.plan is None
        self.review._consume(self.events[-1])
        return self.session.segment
    def feedback(self,k,q,dq=None):
        s=self.slot;session=self.session;r=s.robot
        before=s.sample
        # Represent one already committed explicit effort. The original session and
        # numeric reader own reference choice, subsequent feedback and success.
        ctx=context(self.f)
        if session.phase=='IDLE_MAINTENANCE':
            ctx['maintenance_scope']=dict(robot_id=r,reference_sha256=session.idle_reference_digest,
                                         view_identity=ctx['view_identity'],Ak_identity={'cpu':True})
        qr,vr=session.prepare(before,context=ctx,source_ref=s.source_ref)
        prop=dict(step=before['clock'][0],local_step=k,phase=session.phase,segment=session.segment_kind,
                  owner=['CPU',r,1],q_ref=qr,dq_ref=vr,effort=np.zeros(6))
        session.commits+=1
        session.pending=session.last_committed=dict(command_id=session.commits,clock=before['clock'],q_ref=qr.tolist())
        session._last_actual=before
        sample=self.set_pose(q,before['body_poses']['agv'],before['clock'][0]+1,dq)
        rv=self.review
        rv.last[r]=dict(prop,getter=[0.]*6)
        rv.writes[r]+=1
        rv._consume(dict(event='r4_servo_feedback',robot_id=r,prior_step=prop['step'],owner=prop['owner'],getter=[0.]*6))
        session.observe(sample,context=context(self.f),source_ref=s.source_ref)
        rv._consume(dict(event='arm_positioning_feedback',robot_id=r,evidence=session.last_feedback))

def expect_blocked(action,kind=ArmPositioningError,message='Transport requires the measured departure endpoint'):
    try:
        action()
    except kind as error:
        assert message in str(error)
        return
    raise AssertionError('Invalid handoff unexpectedly succeeded')


def historical_evidence(frozen,sched):
    """Use the existing numeric receipts and reference arrays, without rerunning the four plans."""
    g=GROUP.parent
    previous=read(PRIOR/'C/formal_preflight.json')
    assert previous['asset_sha256']==frozen['asset_sha256']
    for key in ('work_motion','standard_servo','scene_contract','scenario','limits','execution_conditions'):
        assert previous[key]==frozen[key],key
    r2_input=read(POINT_INPUT)
    combined=read(INTEGRATED_INPUT)
    assert combined.pop('departure_contract')==POINT_TO_POINT and combined==r2_input
    changed=[p for p,h in previous['direct_input_sha256'].items()
             if frozen['direct_input_sha256'].get(p)!=h]
    alpha=PRIOR/'A/launch01/attempt_01'
    am=read(g/'s2_b_r5_b_r1_guard_reference_alignment/A_identity.json')
    af=read(alpha/'preflight.json')
    ar=read(alpha/'motion_review.json')
    r2=g/'s2_b_r5_b_r2_point_to_point_positioning/launch01'
    r2_hashes=read(r2/'frozen.json')['direct_input_sha256']
    sources={name:dict(R2=r2_hashes.get(name),integrated=value)
             for name,value in frozen['direct_input_sha256'].items()
             if name.endswith(('_cr12_multi_robot_runtime.py','_cr12_multi_robot_control.py',
                 '_cr12_demo_reference.py','_cr12_reselected_control.py','_cr12_pose_control.py',
                 '_cr12_layout_b_scenario.py','_cr12_surface_contract.py','_cr12_m2_a_representative.py',
                 'review_cr12_formal_servo.py','_cr12_task_station_planar_contract.py','_cr12_formal_servo.py'))}
    for path in (alpha,g/'s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01',r2/'attempt_01'):
        assert read(path/'loaded_candidate.json')['servo']==frozen['standard_servo']
    ref=next(a['reference'] for a in sched['arms'] if a['departure'])
    final=af['initial']['joint_endpoint']
    np.testing.assert_array_equal(final,ref['q_endpoint_ik'])
    receipt=af['joint_reference_file']
    assert hashlib.sha256((ROOT/receipt['path']).read_bytes()).hexdigest()==receipt['sha256']
    with np.load(ROOT/receipt['path']) as z:
        actual=z['q'][am['origin']-1:am['origin']+am['joint_steps']]
        assert len(actual)==503
        np.testing.assert_allclose(actual[-1],final,rtol=0,atol=1e-12)
    rr=read(g/'s2_b_r4_standard_servo_runtime/launch01/attempt_01/s2_natural_independent_review.json')['raw']['native']['numeric']
    old_arrival=next(a for a in rr['arrivals'] if a['segment']=='DEPARTURE')
    route=next(a for a in rr['routes'] if not a['first_route'])
    assert rr['complete'] and route['step']==old_arrival['step']
    return dict(input_manifest_differences_from_R5B=changed,source_identities=sources,
                cpu_entry_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),asset_hashes_equal=len(frozen['asset_sha256']),
                schedule_sha256=hashlib.sha256((PRIOR/'C/schedule.json').read_bytes()).hexdigest(),
                frozen_cli_record_sha256=hashlib.sha256((PRIOR/'C/formal_preflight.json').read_bytes()).hexdigest(),
                R4_departure_start=next(x for x in rr['segment_starts'] if x['event']=='m3n4_departure_start'),
                R4_departure_arrival=old_arrival,R4_route_start=route['step'],
                A=dict(arc=am['joint_steps'],reference_sha256=receipt['sha256'],
                    duration_s=am['joint_steps']*pc.DT,actual_start_q_difference_rad=max(abs(np.asarray(am['initial']['q'])-ref['q_start'])),
                    base_difference_m_rad=pc.pose_error(am['initial']['base'],ref['actual_base']),
                    goal_difference_m_rad=pc.pose_error(am['goal'],ref['fixed_world_goal']),joint_endpoint_equal=True,
                    limits_rad_s_rad_s2=[af['local_speed'][k] for k in ('joint_reference_rad_s','joint_acceleration_rad_s2')],
                    native_endpoint=ar['waypoint']['measured_end']['step'],terminal_envelope=ar['transport_geometry_at_rest'][-1]['envelope_contained']),
                R2=read(r2/'attempt_01/motion_review.json')['point_positioning']['last'],
                historical_windows={k:dict(end=v['last_source'],reached=v['reached'],old_first=v['old_first'])
                                    for k,v in read(r2/'cpu.json')['historical'].items()})


def archived_formal_feedback(study):
    """Check the revised independent consumer against the original serialized 79 feedback rows."""
    cache=GROUP.parent/'s2_b_r5_b_r1_guard_reference_alignment'
    meta=read(cache/'D_identity.json')
    numeric=read(PRIOR/'D/launch01/attempt_01/s2_natural_independent_review.json')['raw']['native']['numeric']
    start=next(v for v in numeric['replay_index'] if v['event']=='m2_arm_started')
    c=contract_from_record(freeze(R5B))
    r=start['robot']
    rv=FormalNumeric(dict(robots=[dict(v,model=study.model) for v in study.contexts],scenario=c.scenario.identity()),c.scenario)
    frozen=read(GROUP.parent/'s2_b_r5_b_r2_point_to_point_positioning/launch01/frozen.json')
    rv.ids[r]=list(range(6))
    rv.native.getters[r]['articulation.get_dof_limits']=dict(packet=dict(values=[frozen['initial']['historical_limits']]))
    init=meta['initial']
    rv.native.sources[r]=dict(q=init['q'],clock=init['clock'],body_poses=dict(agv=init['base'],link_6=init['ee']))
    with np.load(cache/'D_sources.npz') as z,(ROOT/meta['journal']).open('rb') as stream:
        stream.seek(start['reference']['byte_begin'])
        rv._consume(json.loads(stream.readline()))
        i=0
        while i<len(z['clock']) and stream.tell()<meta['byte_range'][1]:
            line=stream.readline()
            if not line:break
            if b'arm_positioning_feedback' not in line[:100]:continue
            row=json.loads(line)
            if row['robot_id']!=r:continue
            e=row['evidence']
            assert e['command_id']==z['command_id'][i] and e['clock']==list(z['clock'][i])
            rv.native.sources[r]=dict(clock=e['clock'],dq=z['dq'][i],body_poses=dict(link_6=z['ee'][i]))
            rv.refs[r]=int(z['native_source'][i])
            rv.last[r]=dict(segment='ARM',phase='ARM_POSITIONING',step=int(z['prior'][i]),local_step=i+1)
            rv.writes[r]=rv.pairs[r]=i+1
            rv.awaiting_position_feedback.add(r)
            rv._consume(row)
            i+=1
    result=rv.position_results[-1]
    assert i==79 and result['hard_failure']['category']=='DIVERGENCE' and result['hard_failure']['clock'][0]==2189
    assert not result['first_diagnostic'] and result['reached'] is None
    return dict(original_feedback_rows=i,result=result)


def run():
    GROUP.mkdir(parents=True,exist_ok=True)
    frozen=freeze(INTEGRATED_INPUT)
    verify_inputs(frozen)
    c=contract_from_record(frozen)
    study=SurfaceStudy(1,c.scenario)
    current={}
    for r,t in enumerate((0,2,3)):
        b=BoundaryFixture(c,r,t,study)
        assert isinstance(b.session.monitor,PointToPointMonitor)
        current[f'r{r}/t{t}']=b.review.position_results[-1]
        if r==1:chain=b
    seg=chain.departure()
    dep=chain.session
    assert not np.allclose(dep.goal,seg.goal) and isinstance(dep.monitor,PointToPointMonitor)
    old=BoundaryFixture(contract_from_record(freeze(POINT_INPUT)),1,2,study)
    oldseg=old.departure()
    assert type(old.session.monitor) is pc.PoseMonitor and isinstance(old.review.position_checks[1][1],pc.PoseMonitor)
    base=seg.base
    def arrays(s):
        return np.asarray([reference(s,k) for k in range(s.total_steps+1)])
    a=arrays(seg)
    np.testing.assert_array_equal(a,arrays(oldseg))
    assert seg.record()==oldseg.record()
    # The pre-existing synchronous plan assumes ideal following. Compare its
    # actual phase-change index before and after selecting the new contract.
    from copy import deepcopy
    ideal=[deepcopy(b.session.monitor) for b in (old,chain)]
    for n,(qr,vr) in enumerate(a[1:],1):
        ref=seg.fk(qr)
        for m in ideal:
            m.observe(n,n*NATIVE_DT,ref,ref,seg.goal,vr)
        assert ideal[0].reached==ideal[1].reached
        if ideal[0].reached:break
    assert n==seg.reference_steps+120
    baseline=BoundaryFixture(contract_from_record(freeze(R4)),1,2,study)
    assert type(baseline.session.monitor) is pc.PoseMonitor
    baseline.departure()
    assert type(baseline.session.monitor) is pc.PoseMonitor
    slot=chain.slot
    # Constant measured start triggers both legacy conditions, then an offset
    # endpoint proves the accepted joint hold uses measured, non-ideal q.
    for k in range(1,seg.total_steps+1):
        q=seg.q0 if k<=seg.reference_steps+120 else seg.q1+np.array([.0001,0,0,0,0,0])
        chain.feedback(k,q)
        if k==seg.reference_steps+120:
            assert not dep.monitor.reached and slot.plan is None
            expect_blocked(lambda:dep.resume_transport(slot.sample,1961))
        if dep.monitor.reached:break
    outcome=chain.review.position_results[-1]
    assert set(outcome['first_diagnostic'])=={'DIVERGENCE','NO_PROGRESS'} and outcome['reached']==slot.sample['clock']
    assert k==seg.reference_steps+241 and not dep.historical_positioned
    final=slot.sample
    from _cr12_multi_robot_runtime import scene
    with patch.object(scene,'validate_slot_geometry',return_value=dict(status='FAIL',problems=['original_envelope_not_contained'])):
        try:
            MultiRobotRuntime._begin_route.__wrapped__(chain.team,slot)
        except Exception as error:
            assert getattr(error,'category',None)=='MOUNTED_GEOMETRY_FAILURE'
        else:
            raise AssertionError('Transport accepted a failed envelope')
    assert slot.plan is None and slot.phase=='DEPARTING'
    MultiRobotRuntime._begin_route.__wrapped__(chain.team,slot)
    route=chain.events[-1]
    chain.review._consume(route)
    assert slot.phase=='ROUTE' and route['clock']==outcome['reached']
    assert slot.route_baseline['clock']==final['clock'] and outcome['route_source']==slot.source_ref
    np.testing.assert_array_equal(dep.transport_q_hold,final['q'])
    assert not np.array_equal(dep.transport_q_hold,seg.q1)
    for key in ('agv','link_6'):
        np.testing.assert_array_equal(slot.route_baseline['body_poses'][key],final['body_poses'][key])
    np.testing.assert_array_equal(slot.route_baseline['carrier']['pose'],final['carrier']['pose'])
    count=slot.plan['metrics']['submissions']
    # Supply the producer's existing parked-route counter and measured station to
    # the real retarget entry without simulating a second Carrier trajectory.
    park=chain.set_pose(dep.transport_q_hold,slot.plan['A'][-1],final['clock'][0]+count)
    from _cr12_task_station_planar_contract import endpoint_metrics
    stop=endpoint_metrics(final,park,slot.plan)
    chain.review._consume(dict(event='m2_route_complete',robot_id=1,task_id=1,clock=park['clock'],metrics=plain(stop)))
    dep.commits+=count;dep.feedback_count=dep.commits
    dep.last_feedback=dict(clock=park['clock']);slot.needs_arm=True
    chain.arm()
    assert isinstance(dep.monitor,PointToPointMonitor) and np.array_equal(dep.goal,c.scenario.world_goal(1))
    current['r1/t1']=chain.review.position_results[-1]
    # Consume the real endpoint and maintain it through the original session
    # hold transitions. Sensor completion and host retirement here are test inputs.
    for k in range(1,dep.segment.total_steps+1):
        chain.feedback(k,dep.segment.joint(k))
        if dep.monitor.reached:break
    arrival=dep.monitor.last_step
    for phase in ('HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD'):
        assert dep.phase==phase
        chain.feedback(dep.commits+1-dep.segment_start_command_id,dep.segment.q1)
        assert dep.last_feedback['hold']['passed'] and dep.monitor.last_step==arrival
        if phase=='HOLD_CAPTURE':dep.request_hold_off()
        if phase=='HOLD_OFF':dep.request_completion_block_hold(dep.commits+1)
    dep.complete_request()
    dep.enter_idle(slot.sample,context=context(chain.f),source_ref=slot.source_ref,retirement_record={'cpu_receipt':True})
    chain.feedback(1,dep.idle_q_reference)
    assert dep.last_feedback['reference'] is None and dep.last_feedback['monitor'] is None
    assert dep.last_feedback['joint_reference_hold']['world_goal_tracking'] is False and dep.monitor.last_step==arrival
    # Replay the original threshold on the unchanged R2 departure constructor.
    for k in range(1,seg.arc_steps):
        try:old.feedback(k,oldseg.q0)
        except pc.PoseCheckError as error:
            assert error.category=='DIVERGENCE'
            old.review._consume(dict(event='arm_positioning_feedback',robot_id=1,evidence=old.session.last_feedback))
            break
    assert old.review.position_results[-1]['hard_failure']['category']=='DIVERGENCE'
    faults={}
    for mode in ('timeout','owner','speed','last_sample_success'):
        b=BoundaryFixture(c,1,2,study)
        s=b.departure()
        if mode=='timeout':
            for k in range(1,s.total_steps+1):
                try:b.feedback(k,s.q0)
                except pc.PoseCheckError as error:
                    assert error.category=='TIMEOUT' and k==s.total_steps
                    b.review._consume(dict(event='arm_positioning_feedback',robot_id=1,evidence=b.session.last_feedback))
                    break
            assert b.review.position_results[-1]['hard_failure']['category']=='TIMEOUT'
        elif mode=='last_sample_success':
            for k in range(1,s.total_steps+1):
                b.feedback(k,s.q0 if k<s.total_steps-120 else s.q1)
                assert b.session.monitor.reached==(k==s.total_steps)
            assert b.review.position_results[-1]['reached']==b.slot.sample['clock']
            continue
        elif mode=='speed':
            expect_blocked(lambda:b.feedback(1,s.q0,[2.1]*6),pc.PoseCheckError,'Actual joint speed exceeds 2.0')
        else:
            ctx=context(b.f);ctx['owner']['owner_token']=-3
            expect_blocked(lambda:b.session.check_sample(b.slot.sample,ctx),RereadEvidenceError,'owner token')
        expect_blocked(lambda:b.session.resume_transport(b.slot.sample,1961))
        assert b.slot.plan is None
        faults[mode]=True
    sched=read(PRIOR/'C/schedule.json')
    assert sched['passed'] and sched['critical_path_allowance_end']==sched['end']+3*(1080-120)+2*852
    result=dict(synthetic=True,formal_arm=current,departure=outcome,old_departure=old.review.position_results[-1],
        unchanged_reference_sha256=hashlib.sha256(a.tobytes()).hexdigest(),segment=seg.record(),
        first_final=seg.reference_steps,last_feedback=seg.total_steps,ideal_departure_before_after=[m.last_step for m in ideal],
        success_k=outcome['reached'][0]-outcome['start'][0],
        carrier=dict(source=outcome['route_source'],targets=count,held_q=final['q'],actual_base=base,
                     terminal_envelope='PASS',peer_slots=[0,2],park_clock=park['clock'],park_passed=stop['passed'],
                     measured_hold_max_difference=float(max(abs(final['q']-seg.q1)))),
        hard_faults=dict(faults,measured_transport_envelope=True),last_sample_success_verified=True,
        followup_hold_phases=['HOLD_CAPTURE','HOLD_OFF','COMPLETION_BLOCK_HOLD','IDLE_MAINTENANCE'],
        schedule=dict(earliest=sched['end'],budget=sched['critical_path_allowance_end'],horizon=sched['horizon']),
        evidence=historical_evidence(frozen,sched),old_D_reader=archived_formal_feedback(study))
    (GROUP/'formal_candidate.json').write_text(json.dumps(frozen,indent=2)+'\n',encoding='utf8')
    (GROUP/'cpu_coverage.json').write_text(json.dumps(plain(result),indent=2,allow_nan=False)+'\n',encoding='utf8')
    print('Verified',list(current),outcome['first_diagnostic'],outcome['reached'],faults)


if __name__=='__main__':
    run()


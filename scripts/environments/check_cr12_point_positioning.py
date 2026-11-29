"""Replay the sealed R1 sources and exercise just the two new contract branches."""
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np

from _cr12_demo_reference import POINT_TO_POINT, feedback_reference, make_monitor, observe_positioning
from _cr12_surface_contract import R4, R5B, SurfaceContract
from _cr12_transport_envelope import DEFAULT_URDF
from _cr12_bounded_motion import WaypointPositioning
from run_cr12_point_positioning import PointMotion, camera, fixture, pc
from supervise_cr12_point_positioning import CACHE, GROUP, read, sha
from _cr12_multi_robot_runtime import plain

CONTROL=SimpleNamespace(profile=pc.FORMAL_PROFILE)


def replay(label, model):
    sys.path.insert(0,str(CACHE/'repro'))
    from replay import make_segment
    meta=read(CACHE/(label+'_identity.json'))
    for path,checksum in meta['inputs'].items():
        assert sha(camera.ROOT/path)==checksum
    z=np.load(CACHE/(label+'_sources.npz'),allow_pickle=False)
    seg=make_segment(meta,model)
    old=make_monitor(seg,CONTROL)
    mon=make_monitor(seg,CONTROL,positioning_contract=POINT_TO_POINT)
    first=None
    diagnostic=None
    comparisons=[]
    for i,clock in enumerate(z['clock']):
        k=i+1
        assert clock[0]-meta['origin']==k and z['prior'][i]==clock[0]-1
        sample=dict(clock=clock,dq=z['dq'][i])
        actual=pc.scanner_from_ee(z['ee'][i])
        ref=feedback_reference('ARM_POSITIONING',seg,k,True)
        args=(k,sample,meta['initial']['clock'],actual,ref,seg.goal)
        if first is None:
            try:
                observe_positioning(old,*args)
            except pc.PoseCheckError as e:
                first=dict(source=int(clock[0]),category=e.category)
        before=mon.progress_start,mon.progress_rho
        result=observe_positioning(mon,*args)
        diag=result.get('tracking_diagnostics',{})
        if diagnostic is None and 'DIVERGENCE' in diag:
            diagnostic=dict(source=int(clock[0]),k=k,observation=result)
        if before[0]!=mon.progress_start:
            comparisons.append(dict(source=int(clock[0]),time=mon.progress_start,previous=before[1],
                                    rho=mon.progress_rho,trigger='NO_PROGRESS' in diag))
        if mon.reached:
            break
    assert first==dict(source={'D':2189,'A':344,'R8':314}[label],category='DIVERGENCE')
    assert diagnostic['source']==first['source']
    return dict(old_first=first,first_diagnostic=diagnostic,comparisons=comparisons,
                source_count=len(z['clock']),consumed=k,last_source=int(clock[0]),final=result,
                stable_start=mon.stable_start,reached=mon.reached,reference_steps=seg.reference_steps,
                total_steps=seg.total_steps)


def check(folder):
    from _cr12_formal_servo import FormalServoTeam
    from _cr12_m2_a_representative import contract_from_record
    from _cr12_surface_contract import natural_record,POINT_INPUT
    f=read(folder/'frozen.json')
    model=pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
    historical={k:replay(k,model) for k in ('D','R8','A')}
    c=fixture()
    assert c.load_scenario().positioning_contract==POINT_TO_POINT
    formal=natural_record(POINT_INPUT,folder,**f['surface_budget'])
    assert contract_from_record(plain(formal)).load_scenario().positioning_contract==POINT_TO_POINT
    try:
        FormalServoTeam.feedback(SimpleNamespace(last={2:dict(step=11)}),SimpleNamespace(robot=2,sample=dict(clock=[13,0.])))
    except ValueError as error:
        assert 'skipped its physical interval' in str(error)
    else:
        raise AssertionError('Skipped command feedback was accepted')
    for path in (R4,R5B):
        assert SurfaceContract(120,input_path=path).scenario.positioning_contract is None
    data=f['initial']
    src=dict(q=np.array(data['q']),dq=data['dq'],clock=data['source']['clock'],
             body_poses=model.forward(data['q'],data['source_agv']))
    motion=PointMotion(data,c.speed)
    motion.bind(src,model,c.scenario,2,3,data['historical_limits'])
    seg=motion.segment
    local=WaypointPositioning(motion,model,src,seg.goal,2.)
    assert type(local.monitor) is type(make_monitor(seg,CONTROL,positioning_contract=POINT_TO_POINT))
    assert type(make_monitor(seg,CONTROL)) is pc.PoseMonitor
    assert seg.reference_steps==seg.arc_steps+120 and seg.total_steps==seg.reference_steps+1080
    for k in (1,seg.arc_steps,seg.reference_steps,seg.total_steps):
        np.testing.assert_array_equal(feedback_reference('ARM_POSITIONING',seg,k,True),feedback_reference('ARM_POSITIONING',local,k,True))
    t=np.eye(4);bad=t.copy();bad[0,3]=.031
    def setup():
        return make_monitor(seg,CONTROL,positioning_contract=POINT_TO_POINT)
    for what in ('geometry','speed','clock','nonfinite','stable','timeout'):
        m=setup()
        try:
            for k in range(1,seg.total_steps+1):
                a=t if what=='stable' else bad
                v=np.zeros(6)
                if k==12 and what=='speed':v[0]=2.01
                if k==12 and what=='nonfinite':v[0]=np.nan
                m.observe(k+(what=='clock' and k==12),k*pc.DT,a,t,t,v,guards_passed=not(what=='geometry' and k==12))
                if m.reached:break
        except pc.PoseCheckError as err:
            assert err.category==('TIMEOUT' if what=='timeout' else 'PHYSICS_GUARD') and k==(seg.total_steps if what=='timeout' else 12)
            assert m.failure is err and not m.reached
        else:
            assert what=='stable' and k==seg.reference_steps+120 and m.stable_count==121
    np.testing.assert_array_equal(c.servo_settings['effort_limit'],[100,300,120,60,30,30])
    assert c.LIMITS['soft_resource_wall'] and f['normal_watchdog_s']==8.
    receipt=dict(passed=True,historical=historical,default_inputs=[R4.name,R5B.name],
                 faults=['geometry','speed','clock','nonfinite','timeout'],arc=seg.arc_steps,reference=seg.reference_steps,
                 total=seg.total_steps,first_possible_stable=seg.reference_steps+120)
    camera.atomic_compact_json(folder/'cpu.json',plain(receipt))
    print({k:(v['last_source'],v['reached'],[c['source'] for c in v['comparisons'] if c['trigger']]) for k,v in historical.items()})


if __name__=='__main__':
    check(GROUP/sys.argv[1])

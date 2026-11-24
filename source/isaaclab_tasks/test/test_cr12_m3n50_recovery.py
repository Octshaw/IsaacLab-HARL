"""CPU-only R1 trajectory evidence, real request budget and synthetic handoff."""
from fractions import Fraction
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
import test_cr12_layout_b_integration as layout
from test_cr12_multi_robot_bridge import TeamFixture
import analyze_cr12_m3n50_recovery as study
from _cr12_layout_b_scenario import load_training_scenario
from _cr12_single_view_capture import CaptureRequestError


@pytest.fixture(scope="module", autouse=True)
def prepared_evidence(tmp_path_factory):
    """A checkout without retained run files can regenerate these bounded cases."""
    original=study.OUT
    source=os.environ.get("CR12_R1_EVIDENCE")
    if source:
        study.OUT=Path(source)
    elif not (original/"r1_t41_SECOND.json").is_file():
        study.OUT=tmp_path_factory.mktemp("r1_evidence")
        for r,t in enumerate(study.CORE):
            case=study.Study(r)
            for mode in ("A0","A1","A2"):
                study.replay(case,t,mode,study.OUT)
            if r==0:
                study.replay(case,t,"A1_slow",study.OUT)
                study.audit(case,study.OUT)
            if r==1:
                study.chain(case,study.OUT)
    try:
        yield
    finally:
        study.OUT=original


def row(label):
    return study.read(study.OUT/(label+".json"))


def commands(label):
    with np.load(study.OUT/(label+".npz")) as data:
        return data["commands"]


def test_reproduce_training_and_compare_frozen_inputs(tmp_path):
    evidence=study.read(study.M1/"pair_evidence.json")["rows"]
    for r,t in enumerate(study.CORE):
        a,_,_=study.replay(study.Study(r),t,"A0",tmp_path)
        expected=next(p["ideal_tracking"] for p in evidence if (p["robot_id"],p["task_id"])==(r,t))
        assert (a["first_stop"],a["status"],a["reason"])==(expected["step"],expected["status"],expected["reason"])
        for mode in ("A1","A2"):
            v=row(f"r{r}_t{t}_{mode}")
            for key in ("goal","station","q_start","dq_start","limits","seed","training_seed_sign"):
                assert v[key]==a[key]
            assert v["branch_difference_rad"]<1e-6
            assert v["input_sha256"]==a["input_sha256"]


def test_distinct_rejections_and_unmodified_technical_map():
    c=study.Study(1).controller()
    q=np.zeros(6)
    off=np.array([.04,0,0,0,0,0])
    with pytest.raises(study.pc.PoseCheckError,match="Raw DLS"):
        c.propose(q,q,off)
    with pytest.raises(study.pc.PoseCheckError,match="Accumulated command error"):
        c.propose(off,q,off)
    assert c.generation==0
    technical=study.m1.CONFIG/"cr12_layout_b_m3n50_technical_validation_pairs_v1.json"
    scene=load_training_scenario(technical,120)
    assert [(r,t) for r in range(3) for t in scene.legal_tasks(r)]==[(0,0),(1,29),(2,2)]


def test_scan_and_departure_against_original_phase_geometry():
    case=study.Study(1)
    for label,expected in (("r1_t13_CHAIN_FIRST",False),("r1_t13_B2",True)):
        record=row(label)
        q=np.asarray(record["q_end"])
        scan=case.geometry(record["station"],q)
        hold=case.geometry(record["station"],q,"TRANSPORT_JOINT_HOLD")
        assert not scan["failures"] and hold["contained"] is expected
        assert bool(hold["failures"]) is (not expected)
        assert hold["moving_margin_m"]==pytest.approx(record["end_hold_geometry"]["moving_margin_m"])


def test_positioning_evidence_and_command_continuity():
    for label in ("r1_t13_A2","r2_t46_A2","r1_t13_CHAIN_FIRST","r1_t13_B2","r1_t41_SECOND"):
        record=row(label)
        traj=commands(label)
        assert record["status"]=="POSE_REACHED" and not record["geometry_failures"]
        assert not record["initial_geometry"]["failures"]
        q,dq=traj[:,0].astype(float),traj[:,1]
        prev=np.vstack((record["q_start"],q[:-1]))
        np.testing.assert_array_equal(((q-prev)/study.pc.DT).astype(np.float32),dq)
        assert np.max(abs(dq))<=.15 and np.max(abs(q-prev))<=.00125
        limits=np.asarray(record["limits"])
        assert (q>=limits[:,0]+.02).all() and (q<=limits[:,1]-.02).all()
        assert record["maxima"]["raw"]<=.035 and record["maxima"]["candidate_actual"]<=.035
        stable=record["snapshots"][-1]["monitor"]
        assert stable["stable_count"]>=121 and stable["stable_span_s"]>=1-1e-6
        assert stable["position_error_m"]<=.002 and stable["orientation_error_rad"]<=np.deg2rad(.25)
        np.testing.assert_array_equal(q[-1],record["q_end"])
    late=row("r0_t20_A1_slow")
    assert late["status"]=="POSE_REACHED" and late["geometry_failures"]
    chain=row("chain_r1")
    assert (chain["first"],chain["second"])==(13,41)
    e={x["stage"]:x["data"] for x in chain["events"]}
    first,depart,second=map(row,[e["first_scan"],e["stationary_departure"],e["second_scan"]])
    assert not first["end_hold_geometry"]["contained"]
    assert depart["end_hold_geometry"]["contained"] and not depart["end_hold_geometry"]["failures"]
    assert first["q_end"]==depart["q_start"]
    assert depart["initial_generation"]==first["final_generation"]+e["synthetic_device_tail"]["steps"]
    assert second["initial_generation"]==depart["final_generation"]+e["second_route"]["metrics"]["submissions"]
    assert depart["q_end"]==e["second_route"]["q_hold"]==second["q_start"]
    assert np.linalg.norm(depart["q_end"])>.05 and np.linalg.norm(np.subtract(depart["q_end"],depart["q_start"]))>1
    for probe in row("station_audit")["b1"]:
        assert "ik_failure" in probe or probe["hold"]["contained"] is False


def claim(f,task,step):
    def choose(problem):
        assert problem["available_mask"][0,1,task]
        return torch.tensor([[-1,task,-1]],dtype=torch.int64)
    f.bridge.solver=SimpleNamespace(solve=choose,identity=lambda:dict(method="SYNTHETIC_SCRIPTED_CLAIM"),last_call=None)
    facts={r:dict(source_valid=True,budget_ready=True,pending_clear=True,motion_ready=True,hold_verified=True,
                  boundary=dict(physics_step=step,physics_time=step*layout.NATIVE_DT,source_ref=f"synthetic_{r}")) for r in range(3)}
    f.bridge.begin_block(f.samples(step),facts)
    assert f.bridge.adapter.binding_for(1).task_id==task


def device_boundaries():
    """Two separate fixtures: aligned original timeout, then an interface-only receipt."""
    chain=row("chain_r1")
    events={e["stage"]:e["data"] for e in chain["events"]}
    scan=row(events["first_scan"])
    a,b=chain["first"],chain["second"]
    route_steps=events["initial_route"]["metrics"]["measurements"]
    result={}
    scene=load_training_scenario(study.M1/study.m1.MAP_NAME,30000)
    f=layout.Fixture(scenario=scene)
    try:
        claim(f,a,1)
        f.team.start_positioning(1,0.)
        req=f.team.requests[1]
        traj=commands(scan["label"])
        for i,(_,dq) in enumerate(traj,1):
            tick=dict(step=i,controlled_time_s=i*study.pc.DT,physics_time_s=(3+route_steps+i)*layout.NATIVE_DT,
                      pose_reached=i==scan["first_stop"],dq=dq.tolist())
            try:
                f.team.observe_tick(1,tick,updates_enabled=False,now=i*0.0001)
            except CaptureRequestError as exc:
                result["aligned"]=dict(task=a,category=exc.category,step=i,pose_limit=req.pose_steps,
                    total_limit=req.total_steps,clock_origin=3,route_steps=route_steps,
                    physics_step=3+route_steps+i,arm_arrival=scan["first_stop"],receipts=f.bridge.counts["receipt_count"])
                break
        assert result["aligned"]["category"]=="POSE_TIMEOUT" and i==3121 and result["aligned"]["receipts"]==0
    finally:
        f.close()
    f=layout.Fixture(scenario=scene)
    f.frame,f.source,f.wall,f.outer=100,Fraction(5),0.,0
    try:
        claim(f,a,1)
        first=f.bridge.adapter.binding_for(1).summary()
        f.bridge.set_business_origin(3,3*layout.NATIVE_DT)
        # Separate synthetic device success, using the original fixture's single
        # arrival tick. Its clock is deliberately not spliced into the motion.
        TeamFixture.start_capture(f,[1])
        TeamFixture.data_off(f,[1])
        for step in range(4,16):
            f.bridge.observe_interval(step,step*layout.NATIVE_DT,{r:dict(physics_step=step,robot_id=r,
                source_ref=f"fixture_{r}_{step}") for r in range(3)})
        boundaries={r:dict(physics_step=step,holding=True,native_valid=True,continuous_hold=True,
                          joint_pending=False) for r in range(3)}
        finished=f.bridge.finish_block(f.samples(step),boundaries,complete=[1])
        open_row=f.bridge.capture_learning_bundle()
        assert not open_row.available_actions_bool[0,:,a].any() and open_row.available_actions_bool[0,1,b]
        claim(f,b,step)
        second=f.bridge.adapter.binding_for(1).summary()
        assert finished["receipts"][0]["outcome"]=="completed" and finished["camera_boundary_facts"][1]["off_confirmed"]
        assert first["claim_token"]!=second["claim_token"] and first["capture_id"]!=second["capture_id"]
        result["boundary_only"]=dict(source="SYNTHETIC device fixture, independent epoch",first=first,
            receipt=finished["receipts"][0],second=second,open_step=step,completed_task_available=False,
            camera_off=True,camera_retirements=f.bridge.counts["camera_retire_count"],
            adapter_retirements=f.bridge.counts["adapter_retire_count"])
    finally:
        f.close()
    return result


def test_same_clock_camera_timeout_and_separate_authority_handoff():
    value=device_boundaries()
    if "CR12_R1_DEVICE_OUTPUT" in os.environ:
        study.m1.save(Path(os.environ["CR12_R1_DEVICE_OUTPUT"]),value)

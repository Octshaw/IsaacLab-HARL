"""Bounded, CPU-only M1-R1 control comparison on frozen M1 stations."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import analyze_cr12_m3n50_domain as m1
import _cr12_pose_control as pc
import _cr12_reselected_control as n15
from _cr12_demo_reference import TaskJointArcReference
from _cr12_demo_spec import motion_for
from _cr12_mobile_base import se2_pose
from _cr12_task_station_planar_handoff import numpy_dls_actual

M1 = m1.CONFIG / "cr12_m3n50_m1_cpu_v1"
OUT = Path(__file__).resolve().parents[2] / "logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01"
CORE = (20, 13, 46)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Study:
    def __init__(self, robot, scene=None):
        from _cr12_collision_refinement import load_accepted_inputs
        from _cr12_layout_b_scenario import load_training_scenario
        from _cr12_multi_robot_fixture import paths
        from _cr12_mounted_transfer_scene import OFFSET
        from _cr12_transport_envelope import DEFAULT_URDF

        self.robot = robot
        self.scene = scene or load_training_scenario(M1 / m1.MAP_NAME, 120)
        self.model = pc.KinematicModel.from_derived_urdf(DEFAULT_URDF)
        src = load_accepted_inputs(DEFAULT_URDF)
        self.guard = m1.source_context(src)
        self.guard["workpiece"] = dict(source_world_bounds=self.scene._document["workpiece"]["expected_world_bounds"])
        self.com = np.array([src["bodies"][name]["com"] for name in pc.BODY_NAMES])
        self.identity = dict(body_paths=list(pc.BODY_NAMES), joint_paths=list(pc.JOINT_NAMES),
                             body_indices=list(range(7)), joint_indices=list(range(6)), fixed_base=False)
        self.contexts, self.parked = [], []
        for r in range(3):
            ids = paths(r, scenario=self.scene)
            shapes = [dict(c, path=c["path"].replace("/World/CR12/", ids["robot"]+"/")) for c in src["colliders"]]
            self.contexts.append(dict(info=dict(body_paths={"agv":ids["articulation"]}, colliders=shapes),
                                      configuration=SimpleNamespace(CONTACT_OFFSET=OFFSET)))
            b = se2_pose(*self.scene.initial_station(r))
            self.parked.append(dict(body_poses=self.model.forward(np.zeros(6),b), carrier=dict(pose=b)))

    def sample(self, q, base):
        return dict(q=q, body_poses=self.model.forward(q,base), com_local=self.com, layout="carrier_floating",
                    identity=self.identity, jacobian=self.model.jacobians(q,base,self.com[-1])[0])

    def geometry(self, station, q, phase="ARM_POSITIONING"):
        from _cr12_layout_b_workpiece import check_source_boxes
        from _cr12_multi_robot_scene import cross_geometry
        from _cr12_runtime_support import DriveCheckError

        result = m1.pose_check(self.guard, self.model, station, q, phase)
        env = result["evidence"].get("original_envelope", {})
        base = se2_pose(*station)
        packet = dict(body_poses=self.model.forward(q,base), carrier=dict(pose=base))
        failures = list(result["problems"])
        failures.extend("workpiece:" + row["shape"] for row in check_source_boxes(self.guard,packet) if not row["separated"])
        team = list(self.parked)
        team[self.robot] = packet
        try:
            peers = cross_geometry(dict(robots=self.contexts),team)["robot_pairs"]
            gap = min(min(row["minimum_axis_gap_m"],row["carrier_min_axis_gap_m"]) for row in peers)
        except DriveCheckError as exc:
            failures.append(str(exc))
            gap = None
        return dict(failures=failures, moving_margin_m=env.get("minimum_moving_margin_m"),
                    violations=env.get("violations"), contained=env.get("contained"), peer_gap_m=gap)

    def controller(self):
        return pc.CommandIntegrator(np.zeros(6), profile=motion_for(self.scene.profile,scenario=self.scene))


def replay(study, task, mode, output, *, controller=None, start_q=None, start_dq=None, endpoint=None, base_override=None):
    """Recompute each float32 command. Geometry results are independent observations."""
    station = study.scene.station(study.robot,task)
    base = se2_pose(*station) if base_override is None else base_override
    if base_override is not None:
        station = [*base[:3,3], math.atan2(base[1,0],base[0,0])]
    ctrl = controller if controller is not None else study.controller()
    q = ctrl.previous.astype(float) if start_q is None else np.array(start_q, dtype=float)
    dq = np.zeros(6) if start_dq is None else np.array(start_dq)
    q0, dq0 = q.copy(), dq.copy()
    start_generation = ctrl.generation
    sample0 = study.sample(q,base)
    goal = study.scene.world_goal(task) if endpoint is None else pc.scanner_from_ee(study.model.forward(endpoint,base)["link_6"])
    original = TaskJointArcReference(sample0,goal,study.model) if endpoint is None else None
    seed = original.q1 if endpoint is None else endpoint
    if mode in ("A2","B2","SECOND","CHAIN_FIRST"):
        ref = n15.ActualStartReference(sample0,goal,study.model,ctrl.limits,seed)
        arc, ref_steps, limit = ref.arc_steps, ref.reference_steps, ref.total_steps
        monitor = n15.monitor(ref,ctrl)
    else:
        ref = original
        arc = 2400 if mode == "A0" else n15.arc_steps(q,ref.q1)
        if mode == "A1_slow":
            arc = math.ceil(1.875 * max(abs(ref.q1-q))/(.030*pc.DT))
        ref_steps, limit = arc, arc + 720
        monitor = pc.PoseMonitor(profile=ctrl.profile if mode=="A0" else n15.Timing(ctrl.profile,arc,limit))
    use_ff = isinstance(ref,n15.ActualStartReference)
    q1 = ref.q1
    trace, snapshots, observations, geometry_errors = [], [], [], []
    peaks = dict(raw=0., candidate_actual=0., delta_command=0., command_speed=0., scanner_ref_m=0., scanner_ref_rad=0.)
    travel = np.zeros(6)
    status, reason = "BUDGET", None
    initial_geo = study.geometry(station,q)
    for n in range(1,limit+1):
        u = min(n/arc,1.)
        qref = q0 + n15.smooth(u)*(q1-q0)
        vref = 30*u*u*(1-u)**2*(q1-q0)/(arc*pc.DT)
        target = ref.pose(n) if use_ff else ref.reference(n*pc.DT if mode=="A0" else 20*u)
        sample = study.sample(q,base)
        sample["dq"] = dq
        prev, before, before_dq = ctrl.previous.astype(float), q.copy(), dq.copy()
        ff = np.zeros(6)
        computed = None
        if not use_ff:
            qik,_ = numpy_dls_actual(sample,target,study.model)
            raw = qik-q
        try:
            if use_ff:
                command,qik,diag = n15.propose(ctrl,sample,ref,n)
                ff = diag["nominal_increment"]
                raw = qik-q
            else:
                command = ctrl.propose(q,dq,qik)
            computed = command.q.astype(float)
            ctrl.commit(command,command.q,command.dq)
            q, dq = computed, command.dq.astype(float)
            trace.append([command.q.copy(),command.dq.copy()])
            travel += abs(q-before)
            monitor.observe(n,n*pc.DT,pc.scanner_from_ee(study.model.forward(q,base)["link_6"]),target,goal,dq)
        except pc.PoseCheckError as exc:
            status, reason = exc.category,str(exc)
            if use_ff and computed is None:
                qik,_ = numpy_dls_actual(sample,ref.pose(n-1),study.model)
                raw = qik-before
                ff = ref.increment(n,sample)
        cmd_float = prev + ff + 2*pc.DT*raw
        actual_pose = pc.scanner_from_ee(study.model.forward(q,base)["link_6"])
        ref_err,goal_err = pc.pose_error(actual_pose,target),pc.pose_error(actual_pose,goal)
        for key,val in zip(peaks,(max(abs(raw)),max(abs(cmd_float-before)),max(abs(q-prev)),max(abs(dq)),*ref_err)):
            peaks[key] = max(peaks[key],float(val))
        if n==1 or n%40==0 or reason or monitor.reached or n==limit:
            geo = study.geometry(station,q)
            observations.append(n)
            if geo["failures"]:
                geometry_errors.append(dict(step=n,problems=geo["failures"]))
        if n==1 or n%1200==0 or reason or monitor.reached or n==limit:
            snapshots.append(dict(step=n,q_ref=qref.tolist(),dq_ref=vref.tolist(),scanner_reference=target.tolist(),
                ff=np.asarray(ff).tolist(),dls_raw=raw.tolist(),previous=prev.tolist(),actual_before=before.tolist(),
                actual_dq_before=before_dq.tolist(),candidate_float=cmd_float.tolist(),
                issued=None if computed is None else computed.tolist(),gap=float(max(abs(cmd_float-before))),
                scanner_ref_error=ref_err,scanner_goal_error=goal_err,monitor=monitor.last_sample))
        if reason or monitor.reached:
            if monitor.reached:
                status="POSE_REACHED"
            break
    label=f"r{study.robot}_t{task}_{mode}"
    array=np.array(trace,dtype=np.float32).reshape(-1,2,6)
    np.savez_compressed(output/(label+".npz"), commands=array)
    row=dict(label=label,robot=study.robot,task=task,mode=mode,station=list(station),goal=goal.tolist(),
             original_scan_goal=endpoint is None,q_start=q0.tolist(),dq_start=dq0.tolist(),
             limits=ctrl.limits.tolist(),seed_origin="selected Training endpoint" if endpoint is None else "outbound measured transport-contained waypoint",
             training_seed_sign=None if original is None else original.ik_diagnostics[original.selected_seed_index]["seed_sign"],
             seed=seed.tolist(),q_endpoint=q1.tolist(),q_end=q.tolist(),dq_end=dq.tolist(),
             ik_error=pc.pose_error(pc.scanner_from_ee(study.model.forward(q1,base)["link_6"]),goal),
             branch_difference_rad=float(max(abs(q1-seed))),reference_peak=float(1.875*max(abs(q1-q0))/(arc*pc.DT)),
             arc_steps=arc,reference_steps=ref_steps,limit=limit,first_stop=n,status=status,reason=reason,
             reference_fraction=min(n/ref_steps,1.),commits=len(trace),initial_generation=start_generation,
             final_generation=ctrl.generation,seconds=len(trace)*pc.DT,joint_travel_rad=travel.tolist(),
             maxima=peaks,geometry_steps=[0]+observations,geometry_failures=geometry_errors,initial_geometry=initial_geo,
             end_hold_geometry=study.geometry(station,q,"TRANSPORT_JOINT_HOLD"),snapshots=snapshots,
             input_sha256={name:digest(M1/name) for name in (m1.MAP_NAME,"pair_evidence.json","reference_schedule.json")})
    m1.save(output/(label+".json"),row)
    print(label,status,n,"geometry failures",len(geometry_errors),flush=True)
    return row,ctrl,array


def audit(study,output):
    from _cr12_mounted_transfer_scene import _bounds
    from _cr12_transport_envelope_contract import candidate_manifest

    table = read(M1/"pair_evidence.json")
    sched = read(M1/"reference_schedule.json")
    manifest = candidate_manifest("integrated_demo")
    empty = {}
    for t,degree in enumerate(sched["degrees"]):
        if degree:
            continue
        trials = [v for v in table["trials"] if v["task_id"]==t]
        counts = Counter()
        for v in trials:
            arm = v["arm"]
            counts["station_trials"] += 1
            counts["routes_pass"] += sum(x["base_screen"] for x in v["routes"])
            counts["ik_pass"] += (arm["position_error_m"]<=pc.POSITION_TOLERANCE and arm["angle_error_rad"]<=pc.ANGLE_TOLERANCE)
            counts["near_inward_limit"] += arm["joint_limit_margin_rad"]<=.020001
            reasons = str(arm["failures"])
            for key,phrase in (("self_box","Forbidden conservative"),("workpiece","workpiece_enclosure"),
                               ("carrier","carrier_shape_overlap"),("ground","ground")):
                counts[key] += phrase in reasons
        empty[t]=dict(counts)
    branches=[]
    scanner=next(p for p in study.guard["envelope_geometry"].parts if p.name=="scanner")
    lo, hi = (np.array(manifest["bounds_B_m"][k]) for k in ("lower","upper"))
    for robot,t in enumerate(CORE):
        peer_study = study if robot==study.robot else Study(robot)
        goal=study.scene.world_goal(t)
        for trial in [v for v in table["trials"] if v["task_id"]==t]:
            station=trial["station"]
            base=se2_pose(*station)
            # The scanner mesh is fixed to link_6, whose exact target pose
            # follows from the original scan goal independently of arm IK.
            lower,upper=_bounds(scanner.lower,scanner.upper,pc.inverse_pose(base)@pc.ee_from_scanner(goal))
            remaining=float(np.min(np.r_[lower-lo,hi-upper])-manifest["moving_internal_margin_m"])
            for sign in (-1,1):
                seed=np.zeros(6)
                seed[2]=sign*.001
                row=dict(robot=robot,task=t,trial=trial["id"],station=station,seed=seed.tolist(),
                         scanner_proxy_margin_m=remaining,base_screen=trial["routes"][robot]["base_screen"])
                try:
                    ref=n15.ActualStartReference(study.sample(np.zeros(6),base),goal,study.model,pc.JOINT_LIMITS,seed)
                    row.update(q=ref.q1.tolist(),ik_error=ref.endpoint_error,
                               scan=peer_study.geometry(station,ref.q1),
                               hold=peer_study.geometry(station,ref.q1,"TRANSPORT_JOINT_HOLD"))
                except pc.PoseCheckError as exc:
                    row.update(ik_failure=str(exc),details=exc.details)
                branches.append(row)
    m1.save(output/"station_audit.json",dict(envelope=manifest,b1=branches,missing_tasks=empty))


def carrier_segment(study,start,task,first,ctrl,dq,*,agv_start=None):
    from _cr12_task_station_planar_contract import compile_trajectory

    xyz,quat=pc.pose_to_wxyz(start)
    packet=np.asarray([*xyz,*quat[1:],quat[0]],dtype=np.float32).astype(float)
    extra={}
    if getattr(study.scene,'route_planner',None):
        from _cr12_point_to_point import peer_disks
        extra['peer_footprints']=peer_disks(study.parked,study.robot)
    plan=compile_trajectory(packet,start if agv_start is None else agv_start,**extra,profile=study.scene.profile,robot_id=study.robot,task_id=task,
          first_route=first,scenario=study.scene,planning_policy=study.scene.planning_policy)
    q=ctrl.previous.astype(float)
    qhold=q.copy()
    failures=[]
    poses=plan["A"]
    indices={len(poses)-1,*range(0,len(poses),40)}
    if "point_to_point" in plan:
        from _cr12_point_to_point import geometry_indices
        indices=geometry_indices(len(poses),plan["point_to_point"])
    for i,base in enumerate(poses):
        if not first:
            cmd=ctrl.propose(q,dq,qhold)
            ctrl.commit(cmd,cmd.q,cmd.dq)
            q,dq=cmd.q.astype(float),cmd.dq.astype(float)
        if i in indices:
            station=[*base[:3,3], math.atan2(base[1,0],base[0,0])]
            check=study.geometry(station,q,"PASSIVE" if first else "TRANSPORT_JOINT_HOLD")
            if check["failures"]:
                failures.append(dict(index=i,problems=check["failures"]))
    return dict(robot=study.robot,task=task,first=first,start=start.tolist(),end=poses[-1].tolist(),
                **({"path":plan["point_to_point"]} if "point_to_point" in plan else {}),
                q_hold=qhold.tolist(),q_end=q.tolist(),dq_end=np.asarray(dq).tolist(),generation=ctrl.generation,
                failures=failures,geometry_samples=len(indices),metrics=plan["metrics"])


def chain(study,output):
    r=study.robot
    ta=CORE[r]
    schedule=read(M1/"reference_schedule.json")
    options=[v for v in schedule["nominal_station_transitions"] if v["robot"]==r and v["previous"]==ta and v["route"]["base_screen"]]
    tb=min(options,key=lambda v:(v["route"]["nominal_submissions"],v["route"]["distance_m"],v["task"]))["task"]
    ctrl=study.controller()
    chainrow=dict(robot=r,first=ta,second=tb,events=[],
                  scope="Motion only with ideal feedback and parked peers. The assumed device tail has no receipt. See separate device_boundaries.json for the original request deadline and synthetic handoff.")
    def record(name,data,ok):
        chainrow["events"].append(dict(stage=name,data=data,passed=bool(ok)))
        m1.save(output/("chain.json" if r==0 else f"chain_r{r}.json"),chainrow)
        return bool(ok)
    first=carrier_segment(study,se2_pose(*study.scene.initial_station(r)),ta,True,ctrl,np.zeros(6))
    if not record("initial_route",first,not first["failures"]):
        return
    scan,ctrl,commands=replay(study,ta,"CHAIN_FIRST",output,controller=ctrl,base_override=np.array(first["end"]))
    def passed(row):
        return row["status"]=="POSE_REACHED" and not row["geometry_failures"] and not row["initial_geometry"]["failures"]
    if not record("first_scan",scan["label"],passed(scan)):
        return
    # Use a measured nonzero waypoint on this same outbound ideal trajectory.
    # Choose the furthest of a bounded set with verified original transport geometry.
    station=study.scene.station(r,ta)
    choices=[]
    for fraction in (.4,.3,.2,.1):
        i=int(fraction*scan["arc_steps"])-1
        target=commands[i,0].astype(float)
        g=study.geometry(station,target,"TRANSPORT_JOINT_HOLD")
        choices.append(dict(step=i+1,fraction=fraction,q=target.tolist(),geometry=g))
        if g["contained"] and not g["failures"]:
            break
    if not record("transport_waypoint",choices,g["contained"] and not g["failures"]):
        return
    # Model stable camera/receipt tail at a D12 boundary. No base submission.
    # Last accepted target stays in the original controller throughout.
    dq=np.array(scan["dq_end"])
    elapsed=first["metrics"]["measurements"]+scan["commits"]
    hold_steps=12+(-elapsed)%12
    for _ in range(hold_steps):
        q=ctrl.previous.astype(float)
        cmd=ctrl.propose(q,dq,q)
        ctrl.commit(cmd,cmd.q,cmd.dq)
        dq=cmd.dq.astype(float)
    record("synthetic_device_tail",dict(steps=hold_steps,through_interval=elapsed+hold_steps,
           q=ctrl.previous.tolist(),dq=dq.tolist(),generation=ctrl.generation),True)
    tuck,ctrl,_=replay(study,ta,"B2",output,controller=ctrl,start_dq=dq,endpoint=target,
                       base_override=np.array(first["end"]))
    if not record("stationary_departure",tuck["label"],passed(tuck) and not tuck["end_hold_geometry"]["failures"]):
        return
    move=carrier_segment(study,np.array(first["end"]),tb,False,ctrl,np.array(tuck["dq_end"]))
    if not record("second_route",move,not move["failures"]):
        return
    second,_,_=replay(study,tb,"SECOND",output,controller=ctrl,start_dq=move["dq_end"],base_override=np.array(move["end"]))
    record("second_scan",second["label"],passed(second))


def dense_geometry(study,output):
    """Check all commanded midpoints and endpoints of one positioning witness."""
    label=f"r{study.robot}_t{CORE[study.robot]}_A2"
    row=read(output/(label+".json"))
    with np.load(output/(label+".npz")) as data:
        commands=data["commands"][:,0].astype(float)
    previous=np.asarray(row["q_start"])
    samples=0
    failure=None
    for n,q in enumerate(commands,1):
        for point,v in (("midpoint",(previous+q)/2),("endpoint",q)):
            geometry=study.geometry(row["station"],v)
            samples+=1
            if geometry["failures"]:
                failure=dict(step=n,point=point,geometry=geometry)
                break
        if failure:
            break
        previous=q
    m1.save(output/(label+"_geometry.json"),dict(label=label,command_steps=len(commands),samples=samples,
            source_sha256=digest(output/(label+".npz")),failure=failure,
            initial_geometry=row["initial_geometry"],scope="local, workpiece and parked-peer source geometry at every commanded midpoint and endpoint"))


def main():
    from _cr12_gui_preparation import cpu_context
    cpu_context()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot",type=int,choices=range(3),required=True)
    parser.add_argument("--mode",choices=("core","slow","chain","audit","dense"),default="core")
    parser.add_argument("--output",type=Path,default=OUT)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    study=Study(args.robot)
    if args.mode=="core":
        for mode in ("A0","A1","A2"):
            replay(study,CORE[args.robot],mode,args.output)
    elif args.mode=="slow":
        replay(study,CORE[args.robot],"A1_slow",args.output)
    elif args.mode=="chain":
        chain(study,args.output)
    elif args.mode=="dense":
        dense_geometry(study,args.output)
    else:
        audit(study,args.output)


if __name__=="__main__":
    main()

"""Explicit N15 actual-start reference and feedforward/previous-reference DLS.

Pure numerical code. Native samples, command transactions and stage ownership
remain with the existing runtime; no dated evidence is imported here.
"""
import math
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import _cr12_pose_control as pc
from _cr12_task_station_planar_handoff import numpy_dls_actual

SCENARIO_ID='cr12_layout_b_m3n50_controlled_first_requests_v1'
SELECTION='layout-b-m3n50-controlled-first-requests'
VERSION='actual_start_ff_previous_reference_dls_v1'
TRAINING_A2='layout_b_training_a2_v1'
GAIN=2.0
NOMINAL_SPEED=.15-GAIN*.035-2.0**-22/pc.DT
BRIDGE_STEPS=120
SETTLE_STEPS=600

def enabled(scenario):return scenario is not None and scenario.scenario_id==SCENARIO_ID

def training_a2(scenario):
    return getattr(scenario, 'positioning_version', None) == TRAINING_A2

def planning_domain(limits):
    limits=pc._array(limits,(6,2),'actual joint limits')
    lo=limits[:,0]+.02;hi=limits[:,1]-.02
    lower=lo.astype(np.float32);upper=hi.astype(np.float32)
    lower=np.where(lower.astype(float)<lo,np.nextafter(lower,np.float32(np.inf)),lower)
    upper=np.where(upper.astype(float)>hi,np.nextafter(upper,np.float32(-np.inf)),upper)
    return lower.astype(float),upper.astype(float)

def arc_steps(q0,q1):return max(1,math.ceil(1.875*float(np.max(np.abs(np.asarray(q1)-q0)))/NOMINAL_SPEED/pc.DT))

def joint_arc_intervals(q0, q1, work):
    if work is None:
        return arc_steps(q0, q1)
    from _cr12_bounded_motion import duration
    travel = float(np.max(np.abs(np.asarray(q1) - q0)))
    return max(1, math.ceil(duration(travel, work['joint_reference_rad_s'], work['joint_acceleration_rad_s2'])/pc.DT))


def solve_endpoint(fk, goal, seed, domain):
    """Solve and quantize with the actual reference's endpoint acceptance."""
    lo, hi = domain
    def residual(q):
        pose = fk(q)
        return np.r_[goal[:3, 3] - pose[:3, 3], Rotation.from_matrix(goal[:3, :3] @ pose[:3, :3].T).as_rotvec()]
    solved = least_squares(residual, np.clip(np.asarray(seed, float), lo, hi), bounds=(lo, hi),
                           max_nfev=500, xtol=1e-12, ftol=1e-12, gtol=1e-12)
    q1 = solved.x.astype(np.float32).astype(float)
    endpoint = fk(q1)
    error = pc.pose_error(endpoint, goal)
    if error[0] > pc.POSITION_TOLERANCE or error[1] > pc.ANGLE_TOLERANCE:
        raise pc.PoseCheckError('COMMAND_REJECTED', 'Selected endpoint does not recover original goal', endpoint_error=error)
    return q1, endpoint, error, int(solved.nfev)

def positioning_cap(limits):
    # Existing actual guard permits hard-domain +/- .001; endpoints use the
    # original .02 command margin. Covers actual-start variation without a new
    # historical-q0 admission test or mutable frozen run budget.
    limits=np.asarray(limits,float);lo,hi=planning_domain(limits)
    span=np.maximum(hi-(limits[:,0]-.001),(limits[:,1]+.001)-lo)
    return arc_steps(np.zeros(6),span)+BRIDGE_STEPS+SETTLE_STEPS

def smooth(u):
    u=min(max(float(u),0.),1.);return 10*u**3-15*u**4+6*u**5

def blend(a,b,u):
    out=np.eye(4);out[:3,3]=a[:3,3]+u*(b[:3,3]-a[:3,3])
    out[:3,:3]=Rotation.from_rotvec(u*Rotation.from_matrix(b[:3,:3]@a[:3,:3].T).as_rotvec()).as_matrix()@a[:3,:3]
    return out

class Timing(pc.MotionProfile):
    def __init__(self,profile,reference_steps,total_steps):
        super().__init__(profile.name)
        object.__setattr__(self,'reference_steps',reference_steps);object.__setattr__(self,'total_steps',total_steps)
    @property
    def reference_seconds(self):return self.reference_steps*pc.DT
    @property
    def max_seconds(self):return self.total_steps*pc.DT
    @property
    def max_steps(self):return self.total_steps

class ActualStartReference:
    def __init__(self,sample,goal,model,limits,seed,*,scenario=None,robot=None):
        self.model=model;self.base=pc._transform(sample['body_poses']['agv']).copy()
        self.q0=pc._array(sample['q'],(6,),'actual q0');self.goal=pc._transform(goal).copy()
        self.initial=pc.scanner_from_ee(sample['body_poses']['link_6'])
        self.domain=planning_domain(limits)
        self.q1,self.endpoint,self.endpoint_error,self.nfev=solve_endpoint(self.fk,self.goal,seed,self.domain)
        from _cr12_speed_integration import work_for
        self.work=work_for(scenario,robot)
        self.arc_steps=joint_arc_intervals(self.q0,self.q1,self.work)
        allowance=scenario.work_motion['positioning_after_bridge_intervals'] if self.work else SETTLE_STEPS
        self.reference_steps=self.arc_steps+BRIDGE_STEPS
        self.total_steps=self.reference_steps+allowance
        for a in (self.base,self.q0,self.q1,self.goal,self.initial,self.endpoint):a.setflags(write=False)
    def fk(self,q):return pc.scanner_from_ee(self.model.forward(q,self.base)['link_6'])
    def joint(self,n):return self.q0+smooth(n/self.arc_steps)*(self.q1-self.q0)
    def pose(self,n):
        if n<self.arc_steps:return self.fk(self.joint(n))
        if n<=self.reference_steps:return blend(self.endpoint,self.goal,smooth((n-self.arc_steps)/BRIDGE_STEPS))
        return self.goal.copy()
    def reference(self,time):return self.pose(pc._time(time)/pc.DT)
    def increment(self,n,sample):
        if n<=self.arc_steps:return self.joint(n)-self.joint(n-1)
        if n<=self.reference_steps:
            nextq,_=numpy_dls_actual(sample,self.pose(n),self.model)
            previousq,_=numpy_dls_actual(sample,self.pose(n-1),self.model)
            return nextq-previousq
        return np.zeros(6)
    def record(self):
        return dict(kind=VERSION,actual_base=self.base.tolist(),q_start=self.q0.tolist(),q_endpoint_ik=self.q1.tolist(),
            fixed_world_goal=self.goal.tolist(),endpoint_error=list(self.endpoint_error),solver_nfev=self.nfev,
            planning_lower=self.domain[0].tolist(),planning_upper=self.domain[1].tolist(),
            arc_steps=self.arc_steps,bridge_steps=BRIDGE_STEPS,reference_steps=self.reference_steps,positioning_steps=self.total_steps,
            reference_seconds=self.reference_steps*pc.DT,positioning_total_seconds=self.total_steps*pc.DT,
            timing=('R5-B actual-start arc + 120 WORLD bridge + 1080 positioning allowance' if self.work else 'dynamic actual-start plan; five seconds are positioning allowance, not Camera capture'))

def propose(controller,sample,reference,n):
    qcorr,dls=numpy_dls_actual(sample,reference.pose(n-1),reference.model)
    controller.check_actual(sample['q'],sample['dq']);controller._command_limits(qcorr,'q_IK')
    raw=qcorr-np.asarray(sample['q'])
    if np.max(np.abs(raw))>.035:raise pc.PoseCheckError('COMMAND_REJECTED','Raw DLS update exceeds 0.035 rad')
    ff=reference.increment(n,sample)
    value=controller.previous.astype(float)+ff+GAIN*controller.dt*raw
    controller._proposal_limits(value,np.asarray(sample['q']))
    quantized=value.astype(np.float32);controller._proposal_limits(quantized.astype(float),np.asarray(sample['q']))
    velocity=((quantized.astype(float)-controller.previous.astype(float))/controller.dt).astype(np.float32)
    if not np.isfinite(velocity).all() or np.max(np.abs(velocity))>.15:
        raise pc.PoseCheckError('COMMAND_REJECTED','Command velocity exceeds 0.15 rad/s or is non-finite')
    return pc.CommandProposal(controller,controller.generation,quantized,velocity,raw),qcorr,dict(dls,command_algorithm=VERSION,nominal_increment=ff,feedback_reference=reference.pose(n-1))

def make_reference(scenario,request,sample,goal,model,controller):
    chosen=scenario._document['control_execution']['requests']
    choice=next(x for x in chosen if (x['robot_id'],x['task_id'])==(request['robot_id'],request['task_id']))
    return ActualStartReference(sample,goal,model,controller.limits,choice['endpoint_seed'])

def monitor(reference,controller):
    return pc.PoseMonitor(profile=Timing(controller.profile,reference.reference_steps,reference.total_steps),
                          motion_speed_limit=reference.work['actual_joint_guard_rad_s'] if reference.work else .25)

def request_limit(reference,tail=False):return reference.total_steps+(852 if tail else 841)

LONG_WALL_VERSION='controlled_first_requests_long_wall_27000_v1'

def execution_budget(scenario,base):
    """Frozen upper bounds, separately from each actual-start plan and Camera."""
    from _cr12_native_time import NATIVE_DT
    cfg=scenario._document['control_execution']
    cap=positioning_cap(cfg['budget_joint_limits']);rows=[]
    for r,t in scenario._document['probe_requests']:
        start=np.asarray(scenario.initial_station(r));end=np.asarray(scenario.station(r,t))
        distance=float(np.linalg.norm(end[:2]-start[:2]))+.0005
        yaw=abs(math.atan2(math.sin(end[3]-start[3]),math.cos(end[3]-start[3])))+.001
        route=math.ceil(max(900*NATIVE_DT,1.875*distance/scenario.planning_policy.planning_v_max,1.875*yaw/.15)/NATIVE_DT)+3
        rows.append(dict(robot_id=r,task_id=t,route_target_cap=route,post_route_observation=120,
            positioning_limit=cap,normal_request=cap+841,request_with_completion_tail=cap+852,
            full_request_intervals=route+120+cap+852))
    horizon=12*math.ceil(max(x['full_request_intervals'] for x in rows)/12)
    if scenario._document['probe_business_intervals']!=horizon:raise ValueError('Controlled first-request budget derivation differs')
    route=max(x['route_target_cap'] for x in rows)
    # At most one arm commit per source boundary, including peer maintenance.
    # Each per-kind target port is read once per source and once per commit.
    joints=max(max(base['joint_limits']),horizon+4)
    getters=max(max(base['target_getter_limits']),2*(horizon+4))
    value=dict(base);value.update(first_route_cap=route,continuation_route_cap=route,request_limits=[1]*3,
        joint_limits=[joints]*3,carrier_limits=[x['route_target_cap'] for x in rows],carrier_total=sum(x['route_target_cap'] for x in rows),
        target_getter_limits=[getters]*3,target_getter_total=6*getters,
        business_interval_limit=horizon,business_transition_limit=horizon//12,evaluation_horizon_s=horizon*NATIVE_DT,
        source_limit=horizon+4,source_robot_rows=3*(horizon+4),physics_limit=horizon+8,
        camera_query_limits=[1200]*3,camera_coupled_limit=3600,
        playing_updates=max(base['playing_updates'],horizon+8),
        resource_budget_source=dict(schema='actual_start_first_request_budget_v1',control_version=VERSION,routes=rows,
            endpoint_domain='actual limits plus original command margin, inward float32',
            q0_budget_domain='existing actual hard-limit guard incl 0.001 allowance; not historical q0 equality',
            actual_plan='arc(actual q0, resolved endpoint)+120 bridge+600 positioning allowance',
            camera='original fixed5s and OFF/tail remain independent; no mandatory positioning wait',
            collector_slots=horizon//12,initialization_cap=4,drain_cap=4,wall_wait_and_closeout_budgets='UNCHANGED'))
    value['demo_budget_derivation']=dict(source='N15 replaces legacy fixed20s/26s positioning derivation for this explicit scenario',
        positioning_steps_upper_bound=cap,reference_steps_upper_bound=cap-SETTLE_STEPS,
        original_camera_steps=600,bridge_steps=BRIDGE_STEPS,positioning_allowance_steps=SETTLE_STEPS,
        command_profile_and_all_numerical_guards='UNCHANGED',D12=12)
    if scenario.wall_contract==LONG_WALL_VERSION:
        value.update(task_execution_seconds=[27000.]*3,playing_s=27900,owned_tree_s=28800,cumulative_tree_s=28800,
            wall_contract=dict(version=LONG_WALL_VERSION,units='seconds',source='S3-C2-N19 explicit engineering resource choice',
                task_index='request ordinal, not robot ID',task_origin='original binding/request creation',
                play_origin='original PLAY',owned_cumulative_origin='original supervisor scopes',
                timing_and_wait_semantics='UNCHANGED; minimum active remaining; fixed watchdog 5s; no renewal',
                completion_time_guarantee=False))
        value['resource_budget_source']=dict(value['resource_budget_source'],
            wall_wait_and_closeout_budgets='N19 explicit task/PLAY/owned/cumulative only; wait and closeout mechanisms unchanged',
            wall_contract=LONG_WALL_VERSION)
    return value

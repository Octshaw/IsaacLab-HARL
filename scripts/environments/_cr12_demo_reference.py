"""Task-derived IK/FK reference only. Original DLS and command ownership stay outside."""
import copy
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
import _cr12_pose_control as pc
from _cr12_demo_spec import PROFILE,REFERENCE_SECONDS

class TaskJointArcReference:
    def __init__(self, sample, goal, model):
        self.model=model;self.base=pc._transform(sample['body_poses']['agv']).copy()
        self.q0=np.asarray(sample['q'],dtype=float).copy();self.goal=pc._transform(goal).copy()
        self.initial=pc.scanner_from_ee(sample['body_poses']['link_6']).copy()
        def residual(q):
            tf=pc.scanner_from_ee(model.forward(q,self.base)['link_6'])
            return np.r_[self.goal[:3,3]-tf[:3,3],Rotation.from_matrix(self.goal[:3,:3]@tf[:3,:3].T).as_rotvec()]
        solutions=[];self.ik_diagnostics=[]
        for sign in (-1,1):
            seed=self.q0.copy();seed[2]+=sign*.001
            solved=least_squares(residual,seed,bounds=(pc.JOINT_LIMITS[:,0]+.02,pc.JOINT_LIMITS[:,1]-.02),
                xtol=1e-12,gtol=1e-12,ftol=1e-12,max_nfev=500)
            # Model endpoint only: no residual/success gate and no direct joint write.
            # Reuse the numerical input/FK checks; bounded least_squares owns its bounds.
            q=pc._array(solved.x,(6,), 'IK model endpoint')
            error=residual(q)
            solutions.append(q)
            self.ik_diagnostics.append(dict(seed_sign=sign,solver_success=bool(solved.success),
                solver_status=int(solved.status),solver_message=str(solved.message),nfev=int(solved.nfev),
                position_residual_m=float(np.linalg.norm(error[:3])),
                orientation_residual_rad=float(np.linalg.norm(error[3:])),
                diagnostic_only=True))
        self.endpoint_solutions=tuple(q.copy() for q in solutions)
        self.selected_seed_index=min(range(len(solutions)),key=lambda i:np.linalg.norm(solutions[i]-self.q0))
        self.q1=solutions[self.selected_seed_index].copy()
        for a in (self.base,self.q0,self.q1,self.goal,self.initial):a.setflags(write=False)
    def reference(self,time):
        u=min(pc._time(time)/REFERENCE_SECONDS,1.);h=10*u**3-15*u**4+6*u**5
        if u==1.:return self.goal.copy()
        return pc.scanner_from_ee(self.model.forward(self.q0+h*(self.q1-self.q0),self.base)['link_6'])
    def record(self):
        return dict(kind='actual_start_task_IK_quintic_FK',q_start=self.q0.tolist(),q_endpoint_ik=self.q1.tolist(),
            actual_base=self.base.tolist(),fixed_world_goal=self.goal.tolist(),reference_seconds=20.,
            positioning_total_seconds=26.,endpoint_ik_compiled_once=True,nominal_seed_is_not_command=True,
            ik_diagnostics=copy.deepcopy(self.ik_diagnostics),selected_seed_index=self.selected_seed_index,
            endpoint_acceptance='No extra model residual or solver-success gate; actual WORLD arrival remains authoritative')

def make_reference(profile,sample,goal,model,*,scenario=None,request=None,controller=None):
    from _cr12_reselected_control import ActualStartReference, enabled, training_a2, make_reference as actual_reference
    if training_a2(scenario):
        seed = scenario.endpoint_seeds[request['robot_id'], request['task_id']]
        return ActualStartReference(sample, goal, model, controller.limits, seed, scenario=scenario, robot=request['robot_id'])
    if enabled(scenario):return actual_reference(scenario,request,sample,goal,model,controller)
    if profile==PROFILE:return TaskJointArcReference(sample,goal,model)
    from _cr12_pose_continuation import FrozenPoseSegment
    return FrozenPoseSegment(pc.scanner_from_ee(sample['body_poses']['link_6']),goal)

POINT_TO_POINT = 'cr12_explicit_point_to_point_v1'


class PointToPointMonitor(pc.PoseMonitor):
    """Only the two empirical trajectory checks are observations in this mode."""
    contract_id=POINT_TO_POINT

    def _tracking_condition(self, category, message, **details):
        if category not in ('DIVERGENCE','NO_PROGRESS'):
            return super()._tracking_condition(category,message,**details)
        diagnostics=self.last_sample.setdefault('tracking_diagnostics',{})
        diagnostics[category]=dict(step=self.last_step,**details)


def make_monitor(segment,controller,*,positioning_contract=None):
    from _cr12_reselected_control import ActualStartReference,Timing,monitor
    if positioning_contract is not None:
        if positioning_contract != POINT_TO_POINT or not isinstance(segment,ActualStartReference) or not segment.work:
            raise ValueError('Unsupported point-to-point positioning reference')
        return PointToPointMonitor(Timing(controller.profile,segment.reference_steps,segment.total_steps),
                                   motion_speed_limit=segment.work['actual_joint_guard_rad_s'])
    return monitor(segment,controller) if isinstance(segment,ActualStartReference) else pc.PoseMonitor(profile=controller.profile)


def feedback_reference(phase, segment, local_step, standard_servo):
    """WORLD reference at the consumed command index, on the segment's fixed base."""
    if phase in ('TRANSPORT_JOINT_HOLD', 'IDLE_MAINTENANCE'):
        return None
    if standard_servo:
        return segment.fk(segment.joint(local_step))
    return segment.reference(local_step * pc.DT)


def observe_positioning(monitor, local_step, sample, start_clock, scanner, reference, goal):
    """Advance the existing post-step monitor after the owner admits actual feedback."""
    return monitor.observe(local_step, sample['clock'][1] - start_clock[1],
                           scanner, reference, goal, sample['dq'], guards_passed=True)

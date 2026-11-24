"""Explicit reviewed integrated-demo identity; no simulator imports or global activation."""
import math
PROFILE = 'cr12_task_station_lifecycle_m2n4_integrated_demo_v1'
MOTION = 'integrated_task_demo_v1'
SCENARIO_ID = 'cr12_shared_task_m2n4_integrated_demo_v1'
FILE_SHA256 = 'f8393d0b3c0b1a0d06637c386338adddda0252434181583569cf6ed402e09f2b'
GOAL_SHA256 = ('045ab69f924429b2e929f7c28ace40dc4ab6d7c2e5c968e2c8396a2b6dc591fe',
 '4f1c8f0fcfb6fa3df9995aa3728f7d48617b1eec9a01c85125dc604dc98963d0',
 '3bb461308751950e385ec046d43be3da246b5a29082aac192c537c5f0e765e8a',
 '46841b542a32dc3e08f9d28c06223114ed09841e1926ab06600a4872f675c02b')
REFERENCE_SECONDS = 20.
POSITIONING_SECONDS = 26.  # Total from positioning start, NOT 20 + 26.
POSITIONING_STEPS = 3120
EXTRA_PER_REQUEST = POSITIONING_STEPS - 960
TRUST_DEGREES = (5.,25.,5.,5.,5.,5.)
CONTROL_REVISION = 'mobile_shared_initial_anchor_policy_v1'

def execution_budget(base):
    value=dict(base);extra=3*EXTRA_PER_REQUEST
    value.update(profile=PROFILE,business_interval_limit=base['business_interval_limit']+extra,
        business_transition_limit=base['business_transition_limit']+extra//12,
        source_limit=base['source_limit']+extra,source_robot_rows=base['source_robot_rows']+2*extra,
        physics_limit=base['physics_limit']+extra,
        joint_limits=[x+extra for x in base['joint_limits']], # Include maintenance while peer uses added time.
        target_getter_limits=[x+2*extra for x in base['target_getter_limits']],
        target_getter_total=base['target_getter_total']+8*extra,
        playing_updates=base['playing_updates']+extra,
        evaluation_horizon_s=(base['business_interval_limit']+extra)*base['physics_dt'])
    ratio=value['business_interval_limit']/base['business_interval_limit']
    for key in ('owned_tree_s','cumulative_tree_s','playing_s'):
        value[key]=math.ceil(base[key]*ratio)
    value['task_execution_seconds']=[float(math.ceil(x*ratio)) for x in base['task_execution_seconds']]
    value['demo_budget_derivation']=dict(positioning_total_seconds=26,reference_included_seconds=20,
        positioning_steps=3120,extra_per_request=2160,max_requests_one_robot=3,
        extra_business_steps=extra,D12=12,administrative_scale=ratio,
        retained='route/camera/OFF/W5/constructor/stage/closing bounds and physical controls')
    return value

def motion_for(profile, *, scenario=None):
    import _cr12_pose_control as pc
    revision=getattr(scenario,'control_revision',None)
    if revision is not None:
        if (revision!=CONTROL_REVISION or scenario.profile!=profile or
                profile not in (PROFILE,'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2')):
            raise ValueError('Unknown or mismatched shared motion control revision')
        return pc.select_motion_profile(pc.DEMO_NO_ANCHOR if profile==PROFILE else pc.MOBILE_NO_ANCHOR)
    return pc.select_motion_profile(MOTION if profile==PROFILE else 'formal')

def positioning_limit(profile,*,segment=None):
    from _cr12_reselected_control import ActualStartReference
    return segment.total_steps if isinstance(segment,ActualStartReference) else POSITIONING_STEPS if profile==PROFILE else 960
def request_limit(profile,tail=False,*,segment=None):
    from _cr12_reselected_control import ActualStartReference,request_limit as controlled_limit
    return controlled_limit(segment,tail) if isinstance(segment,ActualStartReference) else (1812 if tail else 1801)+(EXTRA_PER_REQUEST if profile==PROFILE else 0)

def selected_contract(selection='baseline'):
    if selection=='layout-b-m3n50-tracking-diagnostic-4320':
        from _cr12_layout_b_profile import LayoutBExecutionContract
        from _cr12_layout_b_scenario import load_scenario,CONTROLLED_PATH,PROBE_COMPLETION_VERSION
        from _cr12_reselected_control import LONG_WALL_VERSION
        from _cr12_tracking_diagnostic import WINDOW
        return LayoutBExecutionContract(load_scenario(CONTROLLED_PATH,wall_contract=LONG_WALL_VERSION,
            probe_completion=PROBE_COMPLETION_VERSION,observation_window=WINDOW))
    if selection=='layout-b-m3n50-controlled-goal-complete':
        from _cr12_layout_b_profile import LayoutBExecutionContract
        from _cr12_layout_b_scenario import load_scenario,CONTROLLED_PATH,PROBE_COMPLETION_VERSION
        from _cr12_reselected_control import LONG_WALL_VERSION
        return LayoutBExecutionContract(load_scenario(CONTROLLED_PATH,wall_contract=LONG_WALL_VERSION,
            probe_completion=PROBE_COMPLETION_VERSION))
    if selection=='layout-b-m3n50-controlled-long27000':
        from _cr12_layout_b_profile import LayoutBExecutionContract
        from _cr12_layout_b_scenario import load_scenario,CONTROLLED_PATH
        from _cr12_reselected_control import LONG_WALL_VERSION
        return LayoutBExecutionContract(load_scenario(CONTROLLED_PATH,wall_contract=LONG_WALL_VERSION))
    if selection in ('layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000'):
        from _cr12_layout_b_profile import LayoutBExecutionContract
        if selection=='layout-b-m3n50-controlled-short120':
            from _cr12_layout_b_scenario import load_scenario,CONTROLLED_PATH
            return LayoutBExecutionContract(load_scenario(CONTROLLED_PATH,observation_window='controlled_transport_120_v1'))
        if selection=='layout-b-m3n50-controlled-first-requests':
            from _cr12_layout_b_scenario import load_scenario,CONTROLLED_PATH
            return LayoutBExecutionContract(load_scenario(CONTROLLED_PATH))
        if selection=='layout-b-m3n50-reselected-first-requests':
            from _cr12_layout_b_scenario import load_scenario,RESELECTED_PATH
            return LayoutBExecutionContract(load_scenario(RESELECTED_PATH))
        if selection=='layout-b-m3n50-first-requests':
            from _cr12_layout_b_scenario import load_scenario,FIRST_REQUEST_PATH
            return LayoutBExecutionContract(load_scenario(FIRST_REQUEST_PATH))
        return LayoutBExecutionContract()
    if selection=='staggered-multidirection-demo':
        from _cr12_staggered_demo import contract
        return contract()
    if selection=='central-camera-check':
        from _cr12_integrated_demo_profile import CameraCheckContract
        return CameraCheckContract()
    if selection=='integrated-demo' or selection==PROFILE:
        import _cr12_integrated_demo_profile as contract
    elif selection=='baseline' or selection=='cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2':
        import _cr12_shared_speed_margin_profile as contract
    else: raise ValueError('Unknown explicit CR12 observation scenario: '+str(selection))
    return contract


class MotionPolicyContract:
    """Same scene/budgets, with one explicit frozen control revision."""
    def __init__(self, base, scenario):
        self.base,self.scenario=base,scenario
        import _cr12_integrated_demo_profile as demo
        import _cr12_shared_speed_margin_profile as baseline
        self.functions=demo if scenario.profile==PROFILE else baseline

    def load_scenario(self):return self.scenario

    def __getattr__(self,name):
        if name in ('scene_contract','lifecycle_contract','hold_camera_contract','motion_contract',
                    'protocol_manifest','profile_manifest','contract_sha256'):
            return lambda:getattr(self.functions,name)(scenario=self.scenario)
        return getattr(self.base,name)


def current_contract(selection='baseline'):
    """New manual runs only; recorded contracts must use contract_from_frozen."""
    base=selected_contract(selection)
    if selection not in ('baseline','integrated-demo','staggered-multidirection-demo'):return base
    from dataclasses import replace
    return MotionPolicyContract(base,replace(base.load_scenario(),control_revision=CONTROL_REVISION))


def contract_from_frozen(frozen):
    if 'representative' in frozen:
        from _cr12_m2_a_representative import contract_from_record
        return contract_from_record(frozen)
    if 'training' in frozen:
        from _cr12_bounded_training_config import TrainingConfig
        return TrainingConfig(**frozen['training']).contract(frozen=frozen)
    from _cr12_central_camera_check import selected_from_frozen
    from _cr12_shared_task_scenario import scenario_from_identity
    base=selected_contract(selected_from_frozen(frozen))
    identity=frozen.get('profile',{}).get('scenario')
    if identity is None:return base
    if getattr(base.load_scenario(),'probe_only',False):
        if (identity!=base.load_scenario().identity() or frozen.get('profile')!=base.profile_manifest()):
            raise ValueError('Layout-B exact probe identity differs')
        return base
    # Absence of revision restores the legacy mathematical policy, not today's default.
    result=MotionPolicyContract(base,scenario_from_identity(identity))
    if frozen.get("profile",{}).get("shared_learning") is not None:
        if frozen.get('profile',{}).get('shared_learned_eval') is not None:
            raise ValueError('Training and frozen evaluation are exclusive')
        from _cr12_shared_learning_profile import SharedLearningExecutionContract
        result=SharedLearningExecutionContract(result)
        if result.learning != frozen["profile"]["shared_learning"]:
            raise ValueError("Shared learning manifest differs from the current exact scene")
    if frozen.get('profile',{}).get('shared_learned_eval') is not None:
        from _cr12_shared_frozen_policy import FrozenW1ExecutionContract
        result=FrozenW1ExecutionContract(result)
        if result.frozen_policy != frozen['profile']['shared_learned_eval']:
            raise ValueError('Frozen W1 source differs from the bound evaluation input')
    return result

"""The explicitly approved immutable E1/M2/N4 shared development scenario.

The checked bytes are the complete design input. Goal bytes are independently
identified; nominal joints are provenance only and never control commands.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import numpy as np
import _cr12_pose_control as pc
from _cr12_native_time import NATIVE_DT
from _cr12_planning_speed_margin_policy import (PROFILE as SPEED_MARGIN_PROFILE,
    require_policy, policy_from_identity)

import _cr12_demo_spec as demo
PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_v1'
PROFILES = frozenset((PROFILE,SPEED_MARGIN_PROFILE,demo.PROFILE))
FILE_SHA256 = '4e6663fec01814a0bcf56da8c9487e7e2f2941fc9d3189732bd16298e8c0b6ea'
SCHEMA = 'cr12_shared_task_candidate_v1'
SCENARIO_ID = 'cr12_shared_task_m2n4_development_v1'
CONFIG_PATH = Path(__file__).resolve().parent/'configs'/f'{SCENARIO_ID}.json'
FEASIBLE = ((True, True, False, False), (True, False, True, True))
GOAL_ENCODING = 'little-endian-float64-row-major-4x4'
GOAL_SHA256 = (
    'd2411425508acb4ec8cfb18d9f09592739e6adeeaddbd9eedad49253e37f1a98',
    '3381227d155c5e725ef32fdfcb205c7535ad99e8e8df94e94f39d92d5e6eb3be',
    '7c6cc27550c85f3f74e2ae251290f17145f240e05ce5699a64d4397785f17a6f',
    'd2df1cb1d5623b855b43ebcbd11d266babc34686be300d8004822a8f82e9ee6b')


def _robot(r):
    if type(r) is not int or r not in (0, 1): raise ValueError('Explicit robot0 or robot1 required')
    return r


def _task(t):
    if type(t) is not int or t not in range(4): raise ValueError('Explicit task0 through task3 required')
    return t


def execution_contract_for_profile(profile):
    """Exact version selection; copies prevent callers changing canonical limits."""
    if profile not in PROFILES: raise ValueError('Unknown shared execution profile')
    if profile==demo.PROFILE:return demo.execution_budget(execution_contract_for_profile(SPEED_MARGIN_PROFILE))
    newer=profile==SPEED_MARGIN_PROFILE
    business=14100 if newer else 12696
    return dict(profile=profile,physics_dt=NATIVE_DT,logical_business_dt=1./120.,
        business_interval_limit=business,business_transition_limit=1175 if newer else 1058,
        source_limit=14104 if newer else 12700,source_robot_rows=28208 if newer else 25400,
        physics_limit=14108 if newer else 12704,
        joint_limits=[12093,13077] if newer else [10999,11673],
        carrier_limits=[7043,8563] if newer else [5887,7157],
        carrier_total=10453 if newer else 8737,
        target_getter_limits=[26201,27185] if newer else [23703,24377],
        target_getter_total=106772 if newer else 96160,
        first_route_cap=3630 if newer else 3035,continuation_route_cap=3413 if newer else 2854,
        evaluation_horizon_s=business*NATIVE_DT,request_limits=[2,3],
        task_execution_seconds=[5000.,5000.,5000.] if newer else [4500.,4500.,4500.],
        apps=1 if newer else 2,owned_tree_s=13000 if newer else 11500,
        cumulative_tree_s=13000 if newer else 23000,
        playing_s=12500 if newer else 11000,playing_updates=19144 if newer else 17740,
        constructor_s=180,stage_s=120,stage_updates=120,closing_s=60,
        camera_query_limits=[2400,3600],camera_coupled_limit=4800)


@dataclass(frozen=True)
class SharedTaskScenario:
    robot_count = 2
    task_count = 4
    probe_only = False
    coordinate_domain_m = 4.
    allow_station_translation_without_yaw = False
    raw: bytes = field(repr=False)
    execution_profile: str = PROFILE
    planning_policy: object = field(default=None,repr=False)
    root_linear_fd_revision: str = None
    camera_mount_selection: str = None
    camera_optics_representation: str = None
    layout_selection: str = None
    control_revision: str = None
    _goals: tuple = field(init=False, repr=False)
    _initial: tuple = field(init=False, repr=False)
    _pairs: tuple = field(init=False, repr=False)
    scenario_id = SCENARIO_ID
    schema_version = SCHEMA
    file_sha256 = FILE_SHA256
    physics_dt = NATIVE_DT

    @property
    def profile(self): return self.execution_profile

    def execution_contract(self):
        value=execution_contract_for_profile(self.execution_profile)
        if self.root_linear_fd_revision is not None:value['root_linear_fd_revision']=self.root_linear_fd_revision
        if self.control_revision is not None:
            motion=demo.motion_for(self.profile,scenario=self)
            value['control_policy']=dict(revision=self.control_revision,motion_profile=motion.name,trust_policy=motion.trust_policy)
        return value

    def execution_contract_sha256(self):
        return hashlib.sha256(json.dumps(self.execution_contract(),sort_keys=True,
            separators=(',',':'),allow_nan=False).encode()).hexdigest()

    @property
    def business_interval_limit(self): return self.execution_contract()['business_interval_limit']

    @property
    def evaluation_horizon_s(self): return self.execution_contract()['evaluation_horizon_s']

    @property
    def first_route_cap(self): return self.execution_contract()['first_route_cap']

    @property
    def continuation_route_cap(self): return self.execution_contract()['continuation_route_cap']

    def __post_init__(self):
        if self.control_revision is not None:demo.motion_for(self.profile,scenario=self)
        if self.camera_optics_representation is not None:
            from _cr12_camera_mount import LEGACY_OPTICS, RTX_OPTICS
            if self.camera_optics_representation not in (LEGACY_OPTICS,RTX_OPTICS):
                raise ValueError('Unknown explicit Camera optics representation')
        from _cr12_demo_fd_diagnostic import for_scenario
        for_scenario(self)
        if self.execution_profile not in PROFILES:
            raise ValueError('Unknown shared execution profile')
        if self.execution_profile in (SPEED_MARGIN_PROFILE,demo.PROFILE):
            require_policy(self.planning_policy,self.execution_profile)
        elif self.planning_policy is not None:
            raise ValueError('Legacy shared scenario cannot carry the speed-margin policy')
        expected_file=demo.FILE_SHA256 if self.profile==demo.PROFILE else FILE_SHA256
        expected_id=demo.SCENARIO_ID if self.profile==demo.PROFILE else SCENARIO_ID
        expected_goals=demo.GOAL_SHA256 if self.profile==demo.PROFILE else GOAL_SHA256
        if self.camera_mount_selection is not None:
            from _cr12_central_camera_check import MOUNT, FILE_SHA256 as camera_sha, SCENARIO_ID as camera_id
            if self.profile!=demo.PROFILE or self.camera_mount_selection!=MOUNT:
                raise ValueError('Unknown explicit shared Camera test scenario')
            expected_file,expected_id=camera_sha,camera_id
        if self.layout_selection is not None:
            import _cr12_staggered_demo as staggered
            from _cr12_central_camera_check import MOUNT
            if self.layout_selection!=staggered.SELECTION or self.profile!=demo.PROFILE or self.camera_mount_selection!=MOUNT:
                raise ValueError('Unknown explicit shared task layout')
            expected_file,expected_id,expected_goals=staggered.FILE_SHA256,staggered.SCENARIO_ID,staggered.GOAL_SHA256
        object.__setattr__(self,'file_sha256',expected_file)
        object.__setattr__(self,'scenario_id',expected_id)
        object.__setattr__(self,'_goal_hashes',expected_goals)
        if type(self.raw) is not bytes or hashlib.sha256(self.raw).hexdigest()!=expected_file:
            raise ValueError('Approved complete scenario file bytes changed')
        value=json.loads(self.raw.decode('utf-8-sig'))
        if (value.get('schema'),value.get('scenario_id'),value.get('E'),value.get('M'),value.get('N'))!=(SCHEMA,expected_id,1,2,4):
            raise ValueError('Shared scenario schema/identity/scale differs')
        if (value['units']!=dict(position='m',angle='rad',time='s') or value['world_up']!='Z'
                or value['transform_convention']!='T_AB expresses frame B in A; column vectors'
                or value['feasible_mask']!=[list(x) for x in FEASIBLE]):
            raise ValueError('Shared scenario frame/units/pair scope differs')
        goals=[]
        for t,task in enumerate(value['tasks']):
            goal=pc._transform(task['world_goal']); raw=np.asarray(goal,dtype='<f8').tobytes()
            if (task['task_id']!=t or task['goal_encoding']!=GOAL_ENCODING
                    or task['world_goal_frame']!='WORLD scanner origin and axes; T_WS column-vector transform'
                    or task['world_goal_bytes_hex']!=raw.hex() or task['world_goal_sha256']!=expected_goals[t]
                    or hashlib.sha256(raw).hexdigest()!=expected_goals[t]):
                raise ValueError('Fixed WORLD goal bytes/frame/identity differs')
            goals.append(raw)
        pairs=tuple((p['robot_id'],p['task_id'],tuple(p['station_xyzyaw'])) for p in value['pairs'])
        if ({(r,t) for r,t,_ in pairs}!={(r,t) for r in (0,1) for t in range(4) if FEASIBLE[r][t]}
                or len(pairs)!=5 or len(goals)!=4 or value['request_limits_each_robot']!=[2,3]):
            raise ValueError('Missing/extra pair or request quota')
        for p in value['pairs']:
            if p['station_frame']!='WORLD / AGV link origin' or p['target_goal_sha256']!=expected_goals[p['task_id']]:
                raise ValueError('Pair station frame or task-goal reference differs')
        object.__setattr__(self,'_goals',tuple(goals))
        object.__setattr__(self,'_pairs',pairs)
        object.__setattr__(self,'_initial',tuple(tuple(r['initial_station']) for r in value['robots']))

    def identity(self):
        value=dict(scenario_id=self.scenario_id,schema=self.schema_version,file_sha256=self.file_sha256,
            profile=self.profile,task_goal_sha256=list(self._goal_hashes))
        if self.profile in (SPEED_MARGIN_PROFILE,demo.PROFILE):
            value.update(planning_policy=require_policy(self.planning_policy,self.profile).identity(),
                execution_contract_sha256=self.execution_contract_sha256())
        if self.root_linear_fd_revision is not None:value['root_linear_fd_revision']=self.root_linear_fd_revision
        if self.camera_mount_selection is not None:value['camera_mount_selection']=self.camera_mount_selection
        if self.camera_optics_representation is not None:value['camera_optics_representation']=self.camera_optics_representation
        if self.layout_selection is not None:value['layout_selection']=self.layout_selection
        if self.control_revision is not None:value['control_revision']=self.control_revision
        return value

    def legal_pair(self,robot,task): return FEASIBLE[_robot(robot)][_task(task)]

    def require_pair(self,robot,task):
        if not self.legal_pair(robot,task): raise ValueError('Pair outside the approved shared workcell scope')

    def legal_tasks(self,robot): return tuple(t for t in range(4) if FEASIBLE[_robot(robot)][t])

    def request_limit(self,robot): return len(self.legal_tasks(robot))

    request_quota = request_limit

    def initial_station(self,robot): return self._initial[_robot(robot)]

    def station(self,robot,task):
        self.require_pair(robot,task)
        return next(s for r,t,s in self._pairs if (r,t)==(robot,task))

    def world_goal(self,task): return np.frombuffer(self._goals[_task(task)],dtype='<f8').reshape(4,4).copy()

    def task_input(self,robot,task):
        self.require_pair(robot,task)
        value=json.loads(self.raw.decode('utf-8-sig'))['tasks'][task]
        value.update(base_goal_xyzyaw=list(self.station(robot,task)),base_goal_frame='WORLD / AGV link origin')
        return value

    def make_request(self,model,attempt_id,robot_id,task_id):
        from _cr12_task_station_planar_handoff import digest
        self.require_pair(robot_id,task_id)
        if model is None or not isinstance(attempt_id,str) or not attempt_id: raise ValueError('Model and attempt identity required')
        value=dict(schema='cr12_multi_robot_fixture_request_v1',scope='FIXTURE_ONLY',profile=self.profile,
            case_id='MULTI_ROBOT_TASK_STATION',attempt_id=attempt_id,robot_id=robot_id,task_id=task_id,
            scenario=self.identity(),task=self.task_input(robot_id,task_id),claim_created=False,
            production_binding_created=False,authority_transaction=False,arm_enable=False,camera_requests=0)
        value['request_sha256']=digest(value)
        return value

    def validate_request(self,request,model):
        if not isinstance(request,dict) or request!=self.make_request(model,request.get('attempt_id'),request.get('robot_id'),request.get('task_id')):
            raise ValueError('Shared immutable request/scenario/goal changed')
        return self.world_goal(request['task_id'])

    def assignment_problem(self,samples):
        from _cr12_multi_robot_fixture import assignment_problem
        return assignment_problem(samples,scenario=self)

    def fixture_manifest(self):
        from _cr12_multi_robot_fixture import paths
        value=json.loads(self.raw.decode('utf-8-sig'))
        return dict(schema='cr12_multi_robot_fixed_inputs_v1',E=1,M=2,N=4,profile=self.profile,
            scenario=self.identity(),fixed_before_episode=True,goal_encoding=GOAL_ENCODING,
            derived_urdf_sha256=value['derived_urdf_sha256'],feasible_mask=[list(x) for x in FEASIBLE],
            robots=[dict(robot_id=r,initial_station=list(self.initial_station(r)),maximum_requests=self.request_limit(r),**paths(r)) for r in (0,1)],
            tasks=[dict(task_id=t,legal_robot_ids=[r for r in (0,1) if self.legal_pair(r,t)],task=value['tasks'][t]) for t in range(4)],
            pairs=value['pairs'],task_sequence=None,shared_physical_candidates=True,collision_filtering_added=False)


def load_scenario(path=CONFIG_PATH, *, profile=PROFILE, planning_policy=None,root_linear_fd_revision=None,camera_mount_selection=None,
                  camera_optics_representation=None,layout_selection=None,control_revision=None):
    if profile==demo.PROFILE and path==CONFIG_PATH:path=CONFIG_PATH.with_name(demo.SCENARIO_ID+'.json')
    if camera_mount_selection is not None:
        from _cr12_central_camera_check import CONFIG_PATH as camera_path
        path=camera_path
    if layout_selection is not None:
        from _cr12_staggered_demo import CONFIG_PATH as layout_path
        path=layout_path
    return SharedTaskScenario(Path(path).read_bytes(),execution_profile=profile,planning_policy=planning_policy,
        root_linear_fd_revision=root_linear_fd_revision,camera_mount_selection=camera_mount_selection,
        camera_optics_representation=camera_optics_representation,layout_selection=layout_selection,control_revision=control_revision)


def require_scenario(scenario, *, profile=None):
    from _cr12_layout_b_scenario import LayoutBScenario, LayoutBTrainingScenario
    if type(scenario) not in (SharedTaskScenario,LayoutBScenario,LayoutBTrainingScenario): raise ValueError('Explicit approved immutable shared scenario required')
    if profile is not None and scenario.profile!=profile:
        raise ValueError('Shared scenario and execution profile differ')
    return scenario


def scenario_from_identity(identity):
    from _cr12_frozen_scenario_reuse import active_context
    context=active_context()
    return _scenario_from_identity_uncached(identity) if context is None else context.resolve(identity,_scenario_from_identity_uncached)


def _scenario_from_identity_uncached(identity):
    if not isinstance(identity,dict) or identity.get('profile') not in PROFILES:
        raise ValueError('Unknown shared scenario execution identity')
    if identity.get('scope') == 'BOUNDED_TRAINING':
        from _cr12_layout_b_scenario import load_training_scenario
        scene = load_training_scenario(identity['execution_file'], identity['horizon'], identity.get('carrier_profile'))
        if scene.identity() != identity:
            raise ValueError('Layout-B training identity differs')
        return scene
    if identity.get('scenario_id') in ('cr12_layout_b_m3n50_probe_v1','cr12_layout_b_m3n50_first_requests_v1','cr12_layout_b_m3n50_reselected_first_requests_v1','cr12_layout_b_m3n50_controlled_first_requests_v1'):
        from _cr12_layout_b_scenario import load_scenario as load_layout_b,SCENARIO_PATHS
        scenario=load_layout_b(SCENARIO_PATHS[identity['scenario_id']],observation_window=identity.get('observation_window'),wall_contract=identity.get('wall_contract'),probe_completion=identity.get('probe_completion'))
        if identity!=scenario.identity():raise ValueError('Layout-B probe identity differs')
        return scenario
    profile=identity['profile']
    policy=policy_from_identity(identity.get('planning_policy')) if profile in (SPEED_MARGIN_PROFILE,demo.PROFILE) else None
    scenario=load_scenario(profile=profile,planning_policy=policy,
        root_linear_fd_revision=identity.get('root_linear_fd_revision'),camera_mount_selection=identity.get('camera_mount_selection'),
        camera_optics_representation=identity.get('camera_optics_representation'),layout_selection=identity.get('layout_selection'),
        control_revision=identity.get('control_revision'))
    if identity!=scenario.identity(): raise ValueError('Shared scenario identity differs at consumer')
    return scenario

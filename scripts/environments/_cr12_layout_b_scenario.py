"""Explicit E1/M3/N50 Layout-B scene and bounded PROBE_ONLY request scope.

No static capability mask is inferred from the offline tri-state evidence.
The legacy binary interface below describes this probe's request authorization.
"""
from dataclasses import dataclass
import copy
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import _cr12_pose_control as pc
from _cr12_shared_task_scenario import SharedTaskScenario, GOAL_ENCODING, execution_contract_for_profile
from _cr12_demo_spec import PROFILE
from _cr12_native_time import NATIVE_DT

CONFIG_PATH=Path(__file__).parent/'configs/cr12_layout_b_m3n50_probe_v1.json'
SCENARIO_ID='cr12_layout_b_m3n50_probe_v1'
SURFACE_ID='cr12_layout_b_m3n4_surface_v1'
PREPARED_ID='cr12_layout_b_prepared_surface_v1'
FIRST_REQUEST_ID='cr12_layout_b_m3n50_first_requests_v1'
FIRST_REQUEST_PATH=CONFIG_PATH.with_name(FIRST_REQUEST_ID+'.json')
RESELECTED_ID='cr12_layout_b_m3n50_reselected_first_requests_v1'
RESELECTED_PATH=CONFIG_PATH.with_name(RESELECTED_ID+'.json')
CONTROLLED_ID='cr12_layout_b_m3n50_controlled_first_requests_v1'
CONTROLLED_PATH=CONFIG_PATH.with_name(CONTROLLED_ID+'.json')
PROBE_COMPLETION_VERSION='controlled_first_requests_complete_d12_v1'
SCENARIO_PATHS={SCENARIO_ID:CONFIG_PATH,FIRST_REQUEST_ID:FIRST_REQUEST_PATH,RESELECTED_ID:RESELECTED_PATH,CONTROLLED_ID:CONTROLLED_PATH}

def _index(value,n):
    if type(value) is not int or not 0<=value<n:raise ValueError('Identity outside actual Layout-B dimensions')
    return value

@dataclass(frozen=True)
class LayoutBScenario(SharedTaskScenario):
    observation_window: str = None
    wall_contract: str = None
    probe_completion: str = None
    robot_count=3
    task_count=50
    probe_only=True
    layout_b_workpiece=True
    coordinate_domain_m=8.
    allow_station_translation_without_yaw=True

    def __post_init__(self):
        value=json.loads(self.raw)
        if self.probe_completion is not None and (self.probe_completion!=PROBE_COMPLETION_VERSION
                or value.get('scenario_id')!=CONTROLLED_ID):
            raise ValueError('Unknown or mismatched explicit controlled Probe completion contract')
        if self.wall_contract is not None:
            from _cr12_reselected_control import LONG_WALL_VERSION
            if (self.wall_contract!=LONG_WALL_VERSION or value.get('scenario_id')!=CONTROLLED_ID
                    or self.observation_window not in (None,'controlled_tracking_4320_v1')):
                raise ValueError('Unknown or mismatched explicit controlled long wall contract')
        if self.observation_window is not None and (self.observation_window not in ('controlled_transport_120_v1','controlled_tracking_4320_v1')
                or value.get('scenario_id')!=CONTROLLED_ID):
            raise ValueError('Unknown explicit controlled observation window')
        if self.observation_window=='controlled_tracking_4320_v1':
            from _cr12_reselected_control import LONG_WALL_VERSION
            if self.wall_contract!=LONG_WALL_VERSION or self.probe_completion!=PROBE_COMPLETION_VERSION:
                raise ValueError('Tracking window requires the explicit long wall and original goal completion identity')
        if (value.get('schema')!='cr12_layout_b_scene_probe_v1' or value.get('scenario_id') not in SCENARIO_PATHS
                or value.get('scope')!='PROBE_ONLY' or value.get('E')!=1 or value.get('M')!=3 or value.get('N')!=50
                or value.get('formal_static_feasibility') is not None):
            raise ValueError('Explicit Layout-B probe scope required; no formal mask')
        robots=value['robots'];tasks=value['tasks'];evidence=value['pair_evidence']
        if [r['robot_id'] for r in robots]!=list(range(3)) or [t['task_id'] for t in tasks]!=list(range(50)):
            raise ValueError('Ordered actual robot/task identities differ')
        if (len(evidence)!=150 or {(p['robot_id'],p['task_id']) for p in evidence}!={(r,t) for r in range(3) for t in range(50)}
                or any(p['status'] not in ('SUPPORTED_CANDIDATE','UNDETERMINED','EVIDENCED_INFEASIBLE') for p in evidence)):
            raise ValueError('All tri-state Pair evidence must remain explicit')
        selected=tuple(tuple(x) for x in value['probe_requests'])
        if value['scenario_id']==CONTROLLED_ID:
            from _cr12_reselected_control import VERSION
            cfg=value['control_execution']
            if cfg['version']!=VERSION or [(x['robot_id'],x['task_id']) for x in cfg['requests']]!=list(selected):
                raise ValueError('Controlled execution version/request selection differs')
            for item in cfg['requests']:
                pc._array(item['endpoint_seed'],(6,),'selected endpoint branch')
                if item['station_xyzyaw']!=tasks[item['task_id']]['station_xyzyaw']:
                    raise ValueError('Declared controlled station differs from scene task station')
        if value['scenario_id'] in (RESELECTED_ID,CONTROLLED_ID):
            if (len(selected)!=3 or selected[0]!=(0,0) or selected[2]!=(2,2) or selected[1][0]!=1
                    or type(selected[1][1]) is not int or not 0<=selected[1][1]<50 or selected[1][1] in (0,1,2)):
                raise ValueError('Reselected probe requires distinct original task IDs and unchanged r0/t0, r2/t2')
        elif selected!=((0,0),(1,1),(2,2)):raise ValueError('Unknown representative probe request scope')
        for r,t in selected:
            if next(p for p in evidence if (p['robot_id'],p['task_id'])==(r,t))['status']!='SUPPORTED_CANDIDATE':
                raise ValueError('Probe request lacks its declared source evidence')
        self._load_geometry(value, selected)

    def _load_geometry(self, value, selected):
        from _cr12_scan_task_input import load_taskset_csv,derive_imaging_execution_targets,TASK_SOURCE
        robots, tasks = value['robots'], value['tasks']
        source=value['task_source']
        source_root=Path(self.execution_file).parent if value['scenario_id']==PREPARED_ID else TASK_SOURCE
        taskset=load_taskset_csv(source_root/source['path'],reference_frame=source['reference_frame'],scanner_frame=source['scanner_frame'])
        if taskset.source_sha256!=source['sha256'] or taskset.taskset_sha256!=source['taskset_sha256']:
            raise ValueError('Original N50 source identity changed')
        # Same existing mount; deriving goals does not use this probe authorization.
        from _cr12_demo_spec import current_contract
        imaging=derive_imaging_execution_targets(taskset,value['registration'],scenario=current_contract('staggered-multidirection-demo').load_scenario())
        goals=tuple(pc._transform(t['execution_scanner_world']).astype('<f8').tobytes() for t in imaging['tasks'])
        for t,row in enumerate(tasks):
            if value['scenario_id']!=PREPARED_ID:
                pc._array(row['station_xyzyaw'],(4,),'station')
            if row['world_goal_sha256']!=hashlib.sha256(goals[t]).hexdigest():raise ValueError('Task goal changed')
        initial=tuple(tuple(pc._array(r['initial_station'],(4,),'initial station')) for r in robots)
        for key,val in dict(_goals=goals,_pairs=tuple((r,t,tuple(tasks[t]['station_xyzyaw'])) for r,t in selected),
                _initial=initial,_goal_hashes=tuple(hashlib.sha256(g).hexdigest() for g in goals),
                scenario_id=value['scenario_id'],schema_version=value['schema'],file_sha256=hashlib.sha256(self.raw).hexdigest(),
                _document=value,_imaging=imaging).items():object.__setattr__(self,key,val)
        return taskset

    def identity(self):
        return dict(scenario_id=self.scenario_id,schema=self.schema_version,file_sha256=self.file_sha256,
            profile=self.profile,E=1,M=3,N=self.task_count,scope='PROBE_ONLY',
            pair_semantics='probe_request_authorization_not_static_capability',
            task_goal_sha256=list(self._goal_hashes),planning_policy=self.planning_policy.identity(),
            execution_contract_sha256=self.execution_contract_sha256(),root_linear_fd_revision=self.root_linear_fd_revision,
            camera_mount_selection=self.camera_mount_selection,camera_optics_representation=self.camera_optics_representation,
            control_revision=self.control_revision,
            **({} if self.observation_window is None else dict(observation_window=self.observation_window)),
            **({} if self.wall_contract is None else dict(wall_contract=self.wall_contract)),
            **({} if self.probe_completion is None else dict(probe_completion=self.probe_completion)))

    def legal_pair(self,robot,task):
        _index(robot,3);_index(task,self.task_count)
        return (robot,task) in tuple((r,t) for r,t,_ in self._pairs)

    def legal_tasks(self,robot):return tuple(t for t in range(self.task_count) if self.legal_pair(robot,t))
    def initial_station(self,robot):return self._initial[_index(robot,3)]
    def world_goal(self,task):return np.frombuffer(self._goals[_index(task,self.task_count)],dtype='<f8').reshape(4,4).copy()
    def task_input(self,robot,task):
        self.require_pair(robot,task);goal=self.world_goal(task)
        return dict(task_id=task,world_goal=goal.tolist(),world_goal_sha256=self._goal_hashes[task],
            world_goal_bytes_hex=self._goals[task].hex(),goal_encoding=GOAL_ENCODING,
            world_goal_frame='WORLD scanner origin and axes; T_WS column-vector transform',
            base_goal_xyzyaw=list(self.station(robot,task)),base_goal_frame='WORLD / AGV link origin',
            source='immutable original N50 imaging conversion; PROBE_ONLY request')

    def fixture_manifest(self):
        from _cr12_multi_robot_fixture import paths
        return dict(schema='cr12_layout_b_probe_inputs_v1',E=1,M=3,N=50,scope='PROBE_ONLY',
            scenario=self.identity(),formal_static_feasibility=None,pair_evidence=copy.deepcopy(self._document['pair_evidence']),
            probe_requests=copy.deepcopy(self._document['probe_requests']),
            unauthorized_pair_meaning='not requested by this probe; capability remains unknown',
            robots=[dict(robot_id=r,initial_station=list(self.initial_station(r)),**paths(r,scenario=self)) for r in range(3)],
            tasks=copy.deepcopy(self._document['tasks']),workpiece=copy.deepcopy(self._document['workpiece']))

    def execution_contract(self):
        b=execution_contract_for_profile(PROFILE)
        if self.scenario_id==CONTROLLED_ID:
            from _cr12_reselected_control import execution_budget
            value=execution_budget(self,b)
            if self.probe_completion is not None:
                value['probe_completion']=dict(version=self.probe_completion,
                    requests=copy.deepcopy(self._document['probe_requests']),
                    boundary='request delivery and retirement then complete D12 reward/collector commit',
                    episode_terminal=False,reset=False)
            if self.observation_window is not None:
                tracking=self.observation_window=='controlled_tracking_4320_v1'
                horizon=4320 if tracking else 120
                full_horizon=value['business_interval_limit']
                initialization=value['resource_budget_source']['initialization_cap']
                drain=value['resource_budget_source']['drain_cap']
                value['resource_budget_source']=dict(value['resource_budget_source'],
                    full_request_horizon=full_horizon,collector_slots=horizon//12,observation_intervals=horizon)
                value.update(business_interval_limit=horizon,business_transition_limit=horizon//12,
                    evaluation_horizon_s=horizon*NATIVE_DT,source_limit=horizon+initialization,
                    source_robot_rows=self.robot_count*(horizon+initialization),physics_limit=horizon+initialization+drain,
                    observation_window=dict(version=self.observation_window,full_request_horizon=full_horizon,
                        H=horizon,D12=12,K=horizon//12,stopping='existing TIME_LIMIT complete-D12 pre-reset ACK',
                        request_capabilities_and_wall='UNCHANGED'))
                if tracking:
                    from _cr12_tracking_diagnostic import manifest
                    value['tracking_diagnostic']=manifest()
            return value
        if self.scenario_id in (FIRST_REQUEST_ID,RESELECTED_ID):
            return self._first_request_contract(b)
        # Compile resource bounds from all declared candidate station spans, not old demo caps.
        points=np.array([r['station_xyzyaw'] for r in self._document['tasks']]+[list(x) for x in self._initial])
        distance=float(np.linalg.norm(points[:,None,:2]-points[None,:,:2],axis=-1).max())+.0005
        route=math.ceil(max(900*NATIVE_DT,1.875*distance/self.planning_policy.planning_v_max,1.875*math.pi/.15)/NATIVE_DT)+3
        horizon=self._document['probe_business_intervals']
        if type(horizon) is not int or horizon!=24:raise ValueError('This representative probe is exactly a bounded D12 prefix, not a training horizon')
        b.update(first_route_cap=route,continuation_route_cap=route,request_limits=[1,1,1],
            joint_limits=[max(b['joint_limits'])]*3,carrier_limits=[route]*3,carrier_total=3*route,
            target_getter_limits=[max(b['target_getter_limits'])]*3,target_getter_total=6*max(b['target_getter_limits']),
            business_interval_limit=horizon,business_transition_limit=horizon//12,evaluation_horizon_s=horizon*NATIVE_DT,
            source_limit=horizon+4,source_robot_rows=3*(horizon+4),physics_limit=horizon+8,
            camera_query_limits=[1200]*3,camera_coupled_limit=3600,
            resource_budget_source=dict(max_station_span_m=distance,route_target_count=route,
                planning_v_max=self.planning_policy.planning_v_max,angular_v_max=.15,
                probe_horizon_is_not_route_duration=True,training_rollout_K_unchanged=True))
        return b

    def _first_request_contract(self,b):
        # Allocate only the three existing initial routes, in parallel. Use the
        # original start-station tolerance, time law and request/tail budgets.
        from _cr12_demo_spec import request_limit,positioning_limit
        routes=[]
        for r,t in self._document['probe_requests']:
            start=np.asarray(self.initial_station(r));end=np.asarray(self.station(r,t))
            distance=float(np.linalg.norm(end[:2]-start[:2]))+.0005
            yaw=abs(math.atan2(math.sin(end[3]-start[3]),math.cos(end[3]-start[3])))+.001
            targets=math.ceil(max(900*NATIVE_DT,1.875*distance/self.planning_policy.planning_v_max,1.875*yaw/.15)/NATIVE_DT)+3
            routes.append(dict(robot_id=r,task_id=t,route_target_cap=targets,post_route_observation=120,
                positioning_limit=positioning_limit(PROFILE),request_with_completion_tail=request_limit(PROFILE,True),
                full_request_intervals=targets+120+request_limit(PROFILE,True)))
        horizon=12*math.ceil(max(row['full_request_intervals'] for row in routes)/12)
        if self._document['probe_business_intervals']!=horizon:
            raise ValueError('First-request horizon differs from existing route/stage budgets')
        route=max(row['route_target_cap'] for row in routes)
        b.update(first_route_cap=route,continuation_route_cap=route,request_limits=[1]*3,
            joint_limits=[max(b['joint_limits'])]*3,carrier_limits=[row['route_target_cap'] for row in routes],
            carrier_total=sum(row['route_target_cap'] for row in routes),
            target_getter_limits=[max(b['target_getter_limits'])]*3,target_getter_total=6*max(b['target_getter_limits']),
            business_interval_limit=horizon,business_transition_limit=horizon//12,evaluation_horizon_s=horizon*NATIVE_DT,
            source_limit=horizon+4,source_robot_rows=3*(horizon+4),physics_limit=horizon+8,
            camera_query_limits=[1200]*3,camera_coupled_limit=3600,
            resource_budget_source=dict(schema='layout_b_first_request_parallel_budget_v1',routes=routes,
                aggregation='ceil(max(per_robot_route_plus_existing_request_budget)/12)*12',
                collector_slots=horizon//12,training_rollout_K_unchanged=True,
                initialization_cap=4,drain_cap=4,wall_wait_and_closeout_budgets='UNCHANGED'))
        return b

def load_scenario(path=CONFIG_PATH,*,observation_window=None,wall_contract=None,probe_completion=None):
    from _cr12_demo_spec import current_contract
    from _cr12_planning_speed_margin_policy import LAYOUT_B_POLICY
    old=current_contract('staggered-multidirection-demo').load_scenario()
    return LayoutBScenario(Path(path).read_bytes(),execution_profile=PROFILE,planning_policy=LAYOUT_B_POLICY,observation_window=observation_window,wall_contract=wall_contract,probe_completion=probe_completion,
        root_linear_fd_revision=old.root_linear_fd_revision,camera_mount_selection=old.camera_mount_selection,
        camera_optics_representation=old.camera_optics_representation,control_revision=old.control_revision)

@dataclass(frozen=True)
class LayoutBTrainingScenario(LayoutBScenario):
    """The original Layout-B world with an independently supplied execution domain."""
    execution_file: str = ""
    horizon: int = 0
    positioning_contract: str | None = None
    departure_contract: str | None = None
    execution_recovery: str | None = None
    fixed_entry_reference_pair: tuple | None = None
    carrier_profile_bytes: bytes | None = None
    probe_only = False

    def __post_init__(self):
        from _cr12_scan_task_input import compile_execution_inputs
        value = json.loads(self.raw)
        count={SCENARIO_ID:50,SURFACE_ID:4,PREPARED_ID:len(value['tasks'])}.get(value['scenario_id'])
        if (count is None or value['N']!=count or [r['robot_id'] for r in value['robots']] != list(range(3))
                or [t['task_id'] for t in value['tasks']] != list(range(count))):
            raise ValueError('Layout-B geometry source or ordered mapping differs')
        object.__setattr__(self,'task_count',count)
        if type(self.horizon) is not int or self.horizon <= 0 or self.horizon % 12:
            raise ValueError('Training horizon must contain complete D12 slots')
        taskset = self._load_geometry(value, ())
        execution = json.loads(Path(self.execution_file).read_text(encoding='utf8'))
        if 'work_motion' in execution:
            from _cr12_speed_integration import motion_config, MOTION
            if execution['work_motion'] != MOTION.name:
                raise ValueError('Unknown work motion selection')
            object.__setattr__(self,'work_motion',motion_config(self.carrier_profile_bytes) if self.carrier_profile_bytes else motion_config())
        if self.carrier_profile_bytes is not None:
            if not hasattr(self, 'work_motion'):
                raise ValueError('Shared Carrier selection requires a work-motion execution')
            object.__setattr__(self, 'shared_work_items', tuple(self.work_motion['profiles']['work'].items()))
        if 'route_planner' in execution:
            from _cr12_point_to_point import settings
            object.__setattr__(self,'departure_file',execution.get('departure_file'))
            object.__setattr__(self,'route_planner',settings(json.dumps(execution['route_planner']).encode()))
        compiled = compile_execution_inputs(taskset, self._imaging['execution_registration'], execution)
        if compiled['ordered_robot_ids'] != ('cr12_0', 'cr12_1', 'cr12_2'):
            raise ValueError('Layout-B ordered robot identities differ')
        object.__setattr__(self, '_pairs', tuple((r,t,s) for (r,t),s in compiled['stations'].items()))
        object.__setattr__(self, 'taskset_sha256', taskset.taskset_sha256)
        object.__setattr__(self, 'execution_sha256', compiled['execution_sha256'])
        object.__setattr__(self, 'feasibility_source', execution['feasibility_source'])
        if execution['feasibility_source'] == 'REPRESENTATIVE_NATIVE_ONLY':
            object.__setattr__(self,'representative_task_wall_s',execution['verification']['task_wall_s'])
        version = execution.get('positioning_version')
        if version is not None:
            from _cr12_reselected_control import TRAINING_A2
            if version != TRAINING_A2:
                raise ValueError('Unknown Layout-B training positioning version')
            seeds = {}
            for pair in execution['pairs']:
                r, t = pair['robot_id'], pair['task_id']
                if pair['world_goal_sha256'] != self._goal_hashes[t]:
                    raise ValueError('A2 endpoint seed belongs to a different WORLD goal')
                seeds[r, t] = tuple(pc._array(pair['endpoint_seed'], (6,), 'pair endpoint seed'))
            object.__setattr__(self, '_endpoint_seed_rows', tuple(seeds.items()))
            object.__setattr__(self, 'positioning_version', version)

    @property
    def endpoint_seeds(self):
        from types import MappingProxyType
        return MappingProxyType(dict(self._endpoint_seed_rows))

    def identity(self):
        result = super().identity()
        if self.carrier_profile_bytes is not None:
            result['carrier_profile'] = json.loads(self.carrier_profile_bytes)
        if hasattr(self, 'positioning_version'):
            result['positioning_version'] = self.positioning_version
        result.update(scope='BOUNDED_TRAINING', pair_semantics='complete_allowed_set',
                      taskset_sha256=self.taskset_sha256, workpiece_sha256=self._document['workpiece']['sha256'],
                      execution_file=self.execution_file, execution_sha256=self.execution_sha256,
                      feasibility_source=self.feasibility_source, horizon=self.horizon)
        return result

    def task_input(self, robot, task):
        row = super().task_input(robot, task)
        row['source'] = self.feasibility_source
        return row

    def fixture_manifest(self):
        return dict(schema='cr12_layout_b_training_inputs_v1', scenario=self.identity(),
                    ordered_robot_ids=[f'cr12_{r}' for r in range(3)], task_ids=list(range(self.task_count)),
                    pairs=self._pairs, workpiece=copy.deepcopy(self._document['workpiece']))

    def request_limit(self, robot):
        _index(robot, self.robot_count)
        return self.horizon // 12

    request_quota = request_limit

    def execution_contract(self):
        value = execution_contract_for_profile(PROFILE)
        h = self.horizon
        count = self.request_limit(0)
        # One new request per robot per decision is the existing lifecycle bound.
        points = np.asarray([*self._initial, *(s for _, _, s in self._pairs)])
        span = float(np.linalg.norm(np.ptp(points[:, :2], axis=0))) + .0005
        route = math.ceil(max(900*NATIVE_DT, 1.875*span/self.planning_policy.planning_v_max,
                              1.875*math.pi/.15)/NATIVE_DT)+3
        if getattr(self,'route_planner',None):
            # A simple roadmap path has at most four corners per box plus the final edge.
            edges=1+4*self.robot_count
            diagonal=math.sqrt(2)*2*self.coordinate_domain_m
            route=edges*math.ceil(max(900*NATIVE_DT,1.875*diagonal/self.planning_policy.planning_v_max,
                                      1.875*math.pi/.15)/NATIVE_DT)+3
        if self.carrier_profile_bytes:
            from _cr12_bounded_motion import duration
            work = dict(self.shared_work_items)
            edges = 1 + 4*self.robot_count if getattr(self, 'route_planner', None) else 1
            distance = 2*math.sqrt(2)*self.coordinate_domain_m if edges > 1 else span
            edge_time = max(duration(distance, min(self.planning_policy.planning_v_max, work['carrier_reference_m_s']),
                                     work['carrier_acceleration_m_s2']),
                            duration(math.pi, work['yaw_reference_rad_s'], work['yaw_acceleration_rad_s2']))
            route = 3 + edges*max(1, math.ceil(edge_time/NATIVE_DT))
        value.update(first_route_cap=route, continuation_route_cap=route, request_limits=[count]*3,
                     business_interval_limit=h, business_transition_limit=count, evaluation_horizon_s=h*NATIVE_DT,
                     physics_limit=h+8, source_limit=h+4, source_robot_rows=3*(h+4),
                     joint_limits=[h+4]*3,
                     # Admission budgets the full proposed route, including its unexecuted tail at H.
                     carrier_limits=[h+route]*3, carrier_total=3*(h+route),
                     target_getter_limits=[2*(h+4)]*3, target_getter_total=12*(h+4),
                     camera_query_limits=[1200*count]*3, camera_coupled_limit=3600*count,
                     task_execution_seconds=[getattr(self,'representative_task_wall_s',value['task_execution_seconds'][0])]*count)
        return value


def load_training_scenario(execution_file, horizon, carrier_profile=None):
    from _cr12_speed_integration import freeze_carrier
    if not execution_file:
        raise ValueError('Layout-B training requires an explicit Pair/Station execution file')
    from _cr12_demo_spec import current_contract
    from _cr12_planning_speed_margin_policy import LAYOUT_B_POLICY
    base = current_contract('staggered-multidirection-demo').load_scenario()
    execution=Path(execution_file).resolve(strict=True)
    from _cr12_planning_speed_margin_policy import WORK_POLICY
    policy = WORK_POLICY if 'work_motion' in json.loads(execution.read_bytes()) else LAYOUT_B_POLICY
    scene_path=execution.parent/'scene.json' if json.loads(execution.read_bytes())['scene_ref'] in (SURFACE_ID,PREPARED_ID) else CONFIG_PATH
    return LayoutBTrainingScenario(scene_path.read_bytes(), execution_profile=PROFILE,
        planning_policy=policy, root_linear_fd_revision=base.root_linear_fd_revision,
        camera_mount_selection=base.camera_mount_selection, camera_optics_representation=base.camera_optics_representation,
        control_revision=base.control_revision, execution_file=str(execution), horizon=horizon,
        carrier_profile_bytes=freeze_carrier(carrier_profile))

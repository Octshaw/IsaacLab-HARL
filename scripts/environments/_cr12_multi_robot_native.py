"""One scene synchronization, two exact independent NumPy native children.

The common receipt has one consumable share per robot. This layer creates no
SimulationView, physics loop or controller and never submits control targets.
"""
from __future__ import annotations
import copy
import itertools
from dataclasses import dataclass
import numpy as np
from _cr12_asset_math import BODY_NAMES
from _cr12_mobile_native import _clock
from _cr12_mounted_numpy_adapter import MountedNumpyAdapter
from _cr12_native_time import NATIVE_DT
from _cr12_multi_robot_fixture import PROFILE, paths
from _cr12_carrier_reference_runtime import copied_failure_details

@dataclass(frozen=True)
class SceneSyncReceipt:
    sequence:int
    clock:tuple
    simulation_view_id:int
    stage_identity:object
    play_identity:object
    owner_id:int

class TeamNative:
    def __init__(self,context,sim_view,carrier_views,*,clock,guard,record,
                 stage_identity,play_identity,setter_hooks=None,
                 adapter_factory=MountedNumpyAdapter,adapter_kwargs=None,scenario=None):
        self.robot_ids=tuple(range(2 if scenario is None else scenario.robot_count))
        setter_hooks=(None,)*len(self.robot_ids) if setter_hooks is None else setter_hooks
        if len(context.get('robots',()))!=len(self.robot_ids) or len(carrier_views)!=len(self.robot_ids) or len(setter_hooks)!=len(self.robot_ids):
            raise ValueError('Exactly two mounted native contexts required')
        if not all(callable(f) for f in (clock,guard,record,stage_identity,play_identity,adapter_factory)):
            raise TypeError('Explicit common owner, clock and identity ports required')
        if len({id(v) for v in carrier_views})!=len(self.robot_ids):raise ValueError('Carrier child views must be independent')
        if scenario is not None:
            from _cr12_shared_task_scenario import require_scenario
            require_scenario(scenario)
            if context.get('scenario')!=scenario.identity(): raise ValueError('Native scene/scenario identity differs')
        elif context.get('scenario') is not None: raise ValueError('Shared scene needs explicit native scenario')
        self.scenario=scenario
        self.source_limit=scenario.execution_contract()['source_limit'] if scenario is not None else 5680
        self.profile=PROFILE if scenario is None else scenario.profile
        self.context,self.sim=context,sim_view
        self.clock,self.guard,self.record=clock,guard,record
        self.stage_identity,self.play_identity=stage_identity,play_identity
        self.scene_updates=0;self.boundaries=0;self.initialized=False
        self._receipt=None;self._consumed=set();self._initial_identity=None
        self.last_boundary=None;self.last_failure=None
        self.adapters=[]
        for r,c in enumerate(context['robots']):
            p=paths(r,scenario=scenario)
            peers=[paths(j,scenario=scenario) for j in self.robot_ids if j!=r]
            if c['info']['body_paths']['agv']!=p['articulation'] or c['carrier_path']!=p['carrier']:
                raise ValueError('Robot context points at the wrong exact child namespace')
            extras=dict((adapter_kwargs[r] if isinstance(adapter_kwargs,(tuple,list)) else adapter_kwargs) or {})
            if len(self.robot_ids)==3:
                extras.update(team_robot_count=3,static_obstacle_paths=(context['workpiece']['collision_path'],))
            extras.update(candidate_profile=self.profile,robot_id=r,synchronize=lambda r=r:self.consume_sync(r),
                defer_initial_capture=True,peer_body_paths=tuple(path for peer in peers for path in (*(peer['robot']+'/'+n for n in BODY_NAMES),peer['carrier'])))
            self.adapters.append(adapter_factory(sim_view,carrier_views[r],info=c['info'],model=c['model'],
                expected_bodies=c['expected']['bodies'],usd_bodies=c['info']['bodies'],
                configuration=c['configuration'],selected_pd=c['selected_pd'],ground_path=c['ground_path'],
                carrier_path=c['carrier_path'],clock=clock,guard=guard,record=lambda row,r=r:record(dict(row,robot_id=r)),
                setter_hook=setter_hooks[r],**extras))
        self.adapters=tuple(self.adapters)

    def _identity(self):
        self.guard()
        return dict(stage=copy.deepcopy(self.stage_identity()),play=copy.deepcopy(self.play_identity()),
            sim_id=id(self.sim),clock=_clock(self.clock()))

    def initialize(self):
        if self.initialized:raise ValueError('Team native may initialize only once')
        self._initial_identity=self._identity()
        for adapter in self.adapters:adapter.initialize()
        if len({id(a.articulation) for a in self.adapters})!=len(self.robot_ids):
            raise ValueError('Robot articulation child views alias')
        if self._identity()!=self._initial_identity:raise ValueError('Native initialization crossed scene/clock')
        self.initialized=True
        evidence=dict(event='multi_robot_native_initialized',identity=self._initial_identity,
            children=[a.identity for a in self.adapters],scene_updates=0,initial_captures=0,
            contact_filters=[{k:a._contact_identity(k) for k in a.contacts} for a in self.adapters])
        self.record(evidence)
        return evidence

    def consume_sync(self,robot_id):
        if type(robot_id) is not int or robot_id not in self.robot_ids:raise ValueError('Invalid sync robot share')
        receipt=self._receipt
        if receipt is None or robot_id in self._consumed:raise ValueError('Missing or already-consumed robot sync share')
        current=self._identity()
        if (receipt.owner_id!=id(self) or receipt.simulation_view_id!=id(self.sim)
                or current['clock']!=receipt.clock or current['stage']!=receipt.stage_identity
                or current['play']!=receipt.play_identity):
            raise ValueError('Scene synchronization receipt crossed Stage/PLAY/view/clock')
        adapter=self.adapters[robot_id]
        if adapter.sim is not self.sim or adapter.provider._identity()!=adapter.provider.identity:
            raise ValueError('Sync share addressed to a changed exact child')
        self._consumed.add(robot_id)
        self.record(dict(event='multi_robot_sync_share_consumed',robot_id=robot_id,
            sync_sequence=receipt.sequence,clock=list(receipt.clock),simulation_view_id=id(self.sim),
            articulation_view_id=id(adapter.articulation),carrier_view_id=id(adapter.raw_carrier)))
        return True

    def capture_boundary(self):
        if not self.initialized:raise ValueError('Team native initialization is required')
        if self.last_failure is not None:raise ValueError('Team native is closed after failure')
        if self.scene_updates>=self.source_limit:raise ValueError('Authorized common source boundary budget exhausted')
        before=self._identity()
        if before['stage']!=self._initial_identity['stage'] or before['play']!=self._initial_identity['play']:
            raise ValueError('Stage or PLAY identity changed')
        if self.last_boundary is not None:
            old=tuple(self.last_boundary['clock'])
            if before['clock'][0]!=old[0]+1 or abs(before['clock'][1]-old[1]-NATIVE_DT)>1e-12:
                raise ValueError('Common source must advance exactly one completed interval')
        if any(a.provider._captured_sample is not None for a in self.adapters):
            raise ValueError('Each original writer must consume its preceding captured sample')
        current_robot=None
        try:
            self.scene_updates+=1
            self.record(dict(event='multi_robot_scene_sync_attempt',sequence=self.scene_updates,
                identity=before))
            returned=self.sim.update_articulations_kinematic()
            if returned is False or self._identity()!=before:
                raise ValueError('Common scene synchronization failed or crossed a boundary')
            self._receipt=SceneSyncReceipt(self.scene_updates,before['clock'],id(self.sim),
                copy.deepcopy(before['stage']),copy.deepcopy(before['play']),id(self))
            self._consumed=set()
            samples=[];contacts=[]
            for r,adapter in enumerate(self.adapters):
                current_robot=r
                sample=adapter.provider.capture_post_physics()
                sample['common_sync']=dict(sequence=self.scene_updates,robot_id=r,
                    clock=list(before['clock']),simulation_view_id=id(self.sim),
                    articulation_view_id=id(adapter.articulation),local_instance_row=0)
                if adapter.first_sample is None:adapter.first_sample=sample
                samples.append(sample);contacts.append(adapter.read_contacts())
            if self._consumed!=set(self.robot_ids) or self._identity()!=before:
                raise ValueError('Team capture did not consume both exact shares at one boundary')
            for field in ('q','dq','jacobian','root_pose','com_local'):
                if any(np.shares_memory(a[field],b[field]) for a,b in itertools.combinations(samples,2)):
                    raise ValueError('Copied sample arrays alias across robots: '+field)
            self.boundaries+=1
            self.last_boundary=dict(clock=list(before['clock']),sync_sequence=self.scene_updates,
                robot_source_rows=len(self.robot_ids),consumed_robot_ids=list(self.robot_ids))
            self.record(dict(event='multi_robot_boundary_capture',**self.last_boundary))
            return dict(samples=tuple(samples),contacts=tuple(contacts),
                sync_receipt=copy.deepcopy(self._receipt.__dict__),clock=list(before['clock']))
        except BaseException as exc:
            self.last_failure=dict(type=type(exc).__name__,message=str(exc),clock=list(before['clock']),
                sync_sequence=self.scene_updates,consumed_robot_ids=sorted(self._consumed),robot_id=current_robot)
            try:
                details,issues=copied_failure_details(getattr(exc,'details',None))
                self.last_failure.update(details=details,detail_recording_secondary=issues)
                self.record(dict(event='multi_robot_boundary_failure',**self.last_failure))
            except BaseException as secondary:
                self.last_failure['recording_secondary']=dict(type=type(secondary).__name__,message=str(secondary))
            raise

    def summary(self):
        return dict(schema='cr12_multi_robot_native_v1',initialized=self.initialized,
            scene_updates=self.scene_updates,source_boundaries=self.boundaries,robot_source_rows=len(self.robot_ids)*self.boundaries,
            last_boundary=copy.deepcopy(self.last_boundary),first_failure=copy.deepcopy(self.last_failure),
            adapters=[a.summary() for a in self.adapters],simulation_views_created=0,physics_steps=0,
            **({} if self.scenario is None else dict(scenario=self.scenario.identity(),source_limit=self.source_limit)))

"""Incremental identity/initial-parameter/common-sync checks for M2 evidence.

The numeric companion rebuilds every actual value and contact force from its
getter packet. This sink binds those packets to the one declared SimulationView,
two exact children, original parameter readbacks and one consumable scene sync.
No native view, lifecycle authority, physics or control object is created here.
"""
from __future__ import annotations
import copy
from collections import Counter
from collections.abc import Mapping
import numpy as np
from _cr12_asset_math import BODY_NAMES,JOINT_NAMES,JOINT_LIMITS,checked_physx_body_inertia
from _cr12_mounted_numpy_adapter import PARAMETERS
from _cr12_multi_robot_fixture import paths
from _cr12_native_time import NATIVE_DT


def require(value,message):
    if not value:raise ValueError('M2 native provenance: '+message)


def plain(value):
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,Mapping):return {str(k):plain(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [plain(v) for v in value]
    return value


def same(a,b):return plain(a)==plain(b)
def config_value(value,key):return value[key] if isinstance(value,Mapping) else getattr(value,key)


class NativeProvenanceSink:
    def __init__(self,context=None,*,source_limit=5680,target_getter_limits=(10337,10337),target_getter_total=41348,scenario=None):
        self.scenario=scenario
        if self.scenario is None and context is not None and context.get('scenario') is not None:
            from _cr12_shared_task_scenario import scenario_from_identity
            self.scenario=scenario_from_identity(context['scenario'])
        self.M=2 if self.scenario is None else self.scenario.robot_count;self.robots=range(self.M)
        self.context=context;self.children={};self.getters=[{} for _ in self.robots];self.parameter_checks=set()
        self.source_limit=source_limit
        self.target_getter_limits=tuple(target_getter_limits);self.target_getter_total=target_getter_total
        self.getter_api_counts=[Counter() for _ in self.robots]
        self.target_getter_counts=[dict(position=0,velocity=0) for _ in self.robots]
        self.initial=None;self.filters=None;self.active=None;self.shares={};self.capture=None
        self.boundaries=0;self.last_clock=None;self.owner_id=None;self.failure=None
        self.last_sequence=0;self.native_failures=[];self.verified=False;self.complete=False
        self.getter_count=[0]*self.M;self.contact_views=set()

    def consume(self,row,ref):
        if self.failure is not None:return False
        try:
            seq=ref['journal_sequence']
            require(type(seq) is int and seq>self.last_sequence,'journal sequence is not increasing')
            self.last_sequence=seq;self._consume(row)
            return True
        except Exception as error:
            self.failure=dict(type=type(error).__name__,message=str(error),event=row.get('event'),reference=copy.deepcopy(ref))
            return False

    def _consume(self,row):
        event=row.get('event');r=row.get('robot_id')
        if event=='m2_native_context':
            require(self.initial is None and not self.children,'numeric context arrived after native initialization')
            if self.context is None:self.context=dict(robots=copy.deepcopy(row['robots']))
            require(len(self.context['robots'])==self.M,'two numeric contexts required')
        elif event=='mounted_native_getter':
            require(r in self.robots,'native getter lacks robot identity')
            require(same(row['before_clock'],row['after_clock']),'getter crossed completed boundary')
            packet=row['packet'];meta=packet['descriptor'];value=np.asarray(packet['values'],dtype=float)
            require(meta['type']=='numpy.ndarray' and meta['device']=='cpu' and meta['dtype']=='float32'
                and meta['contiguous'] is True and meta['shape']==list(value.shape)
                and np.isfinite(value).all() and np.array_equal(value,value.astype(np.float32).astype(float)),
                'getter lacks exact contiguous finite CPU float32 packet')
            self.getters[r][row['scope']+'.'+row['api']]=copy.deepcopy(row);self.getter_count[r]+=1
            self.getter_api_counts[r][row['scope']+'.'+row['api']]+=1
            self._count_target_getter(r,row)
        elif event=='mounted_adapter_identity':
            require(r in self.robots and r not in self.children and self.context is not None,'repeated/foreign child initialization')
            child=row['identity'];arti=child['articulation'];info=self.context['robots'][r]['info']
            require(child['frontend']=='FrontendNumpy' and child['backend_ordinal']==-1 and child['valid'] is True
                and child['carrier_count']==child['carrier_max_shapes']==1 and child['carrier_paths']==[paths(r,scenario=self.scenario)['carrier']]
                and child['carrier_frontend_is_sim_frontend'] is True,'carrier/common frontend identity differs')
            require(arti['count']==1 and arti['homogeneous'] is True and arti['fixed_base'] is False
                and arti['max_links']==arti['link_count']==7 and arti['max_dofs']==arti['dof_count']==6
                and arti['max_shapes']==10 and arti['frontend_is_sim_frontend'] is True
                and arti['prim_paths']==[paths(r,scenario=self.scenario)['articulation']]
                and set(arti['body_names'])==set(BODY_NAMES) and set(arti['joint_names'])==set(JOINT_NAMES)
                and set(arti['link_paths'])==set(info['body_paths'].values())
                and set(arti['dof_paths'])==set(info['joint_paths'].values())
                and all(info['body_paths'][name]==path for name,path in zip(arti['body_names'],arti['link_paths']))
                and all(info['joint_paths'][name]==path for name,path in zip(arti['joint_names'],arti['dof_paths'])),
                'original 7/6/10 child layout differs')
            for peer in self.children.values():
                require(child['simulation_view_id']==peer['simulation_view_id']
                    and child['carrier_view_id']!=peer['carrier_view_id']
                    and arti['native_view_id']!=peer['articulation']['native_view_id'],'children alias or use separate simulations')
            self.children[r]=copy.deepcopy(child)
        elif event=='mounted_parameter_admission':
            require(r in self.children and r not in self.parameter_checks,'parameter admission lacks unique own child')
            self._parameters(r,row);self.parameter_checks.add(r)
        elif event=='multi_robot_native_initialized':
            require(self.initial is None and set(self.children)==self.parameter_checks==set(self.robots),'team initialized before both parameter readbacks')
            require(row['scene_updates']==row['initial_captures']==0 and same(row['children'],[self.children[r] for r in self.robots]),
                'team initialization substituted child identity or performed hidden capture')
            initial=row['identity'];require(initial['play']==1,'team native initialized outside first PLAY')
            require(all(hex(initial['sim_id'])==c['simulation_view_id'] for c in self.children.values()),'team/child SimulationView identity differs')
            self._carrier_parameters(initial['clock'])
            filters=row['contact_filters'];require(len(filters)==self.M,'two contact mappings required')
            for robot in self.robots:
                require(set(filters[robot])==set(BODY_NAMES)|{'carrier'},'contact body count differs')
                for name,item in filters[robot].items():self._contact_identity(robot,name,item)
            require(len(self.contact_views)==8*self.M,'16 distinct exact contact views required')
            self.initial=copy.deepcopy(initial);self.filters=copy.deepcopy(filters)
        elif event=='multi_robot_scene_sync_attempt':
            require(self.initial is not None and self.active is None,'scene sync repeated or precedes initialization')
            identity=row['identity'];clock=identity['clock']
            require(row['sequence']==self.boundaries+1<=self.source_limit and identity['sim_id']==self.initial['sim_id']
                and same(identity['stage'],self.initial['stage']) and identity['play']==self.initial['play'],
                'common sync sequence/Stage/PLAY/view differs')
            if self.last_clock is not None:
                require(clock[0]==self.last_clock[0]+1 and abs(clock[1]-self.last_clock[1]-NATIVE_DT)<=1e-12,
                    'common sync skipped or repeated completed interval')
            else:require(same(clock,self.initial['clock']),'first source sync moved past its native initialization boundary')
            self.active=copy.deepcopy(row);self.shares={};self.capture=None
        elif event=='multi_robot_sync_share_consumed':
            require(self.active is not None and r in self.robots and r not in self.shares,'sync share absent/reused/foreign')
            child=self.children[r]
            require(row['sync_sequence']==self.active['sequence'] and same(row['clock'],self.active['identity']['clock'])
                and row['simulation_view_id']==self.initial['sim_id']
                and hex(row['articulation_view_id'])==child['articulation']['native_view_id']
                and hex(row['carrier_view_id'])==child['carrier_view_id'],'share addressed to a different clock/child')
            self.shares[r]=copy.deepcopy(row)
        elif event=='multi_robot_boundary_capture':
            require(self.active is not None and set(self.shares)==set(self.robots) and self.capture is None,'capture lacks exactly two consumed shares')
            require(row['sync_sequence']==self.active['sequence'] and same(row['clock'],self.active['identity']['clock'])
                and row['robot_source_rows']==self.M and row['consumed_robot_ids']==list(self.robots),'capture summary differs from consumed shares')
            self.capture=copy.deepcopy(row)
        elif event=='m2_source_boundary':
            require(self.capture is not None and len(row['samples'])==len(row['contacts'])==self.M,'actual source lacks completed common capture')
            clock=row['clock'];receipt=row['sync_receipt'];identity=self.active['identity']
            require(same(clock,identity['clock']) and receipt['sequence']==self.active['sequence'] and same(receipt['clock'],clock)
                and receipt['simulation_view_id']==identity['sim_id'] and same(receipt['stage_identity'],identity['stage'])
                and receipt['play_identity']==identity['play'],'source receipt differs from the actual sync')
            if self.owner_id is None:self.owner_id=receipt['owner_id']
            require(type(self.owner_id) is int and self.owner_id>0 and receipt['owner_id']==self.owner_id,'scene sync owner changed')
            for robot in self.robots:
                sample=row['samples'][robot];sync=sample['common_sync'];share=self.shares[robot]
                require(same(sample['clock'],clock) and sync['robot_id']==robot and sync['sequence']==receipt['sequence']
                    and sync['local_instance_row']==0 and same(sync['clock'],clock)
                    and sync['simulation_view_id']==share['simulation_view_id']
                    and sync['articulation_view_id']==share['articulation_view_id']
                    and sample['carrier']['identity']['native_view_object_id']==share['carrier_view_id'],
                    'source copies switched child/share/clock identity')
                for name,body in row['contacts'][robot]['bodies'].items():
                    require(same(body['identity'],self.filters[robot][name]),'contact view/filter mapping changed after initialization')
            self.last_clock=list(clock);self.boundaries+=1;self.active=self.capture=None;self.shares={}
        elif event in ('mounted_native_exception','multi_robot_boundary_failure'):
            self.native_failures.append(dict(event=event,robot_id=r,type=row.get('type'),message=row.get('message')))
            if event=='mounted_native_exception' and r in self.robots:self._count_target_getter(r,row)

    def _count_target_getter(self,r,row):
        if row.get('scope')!='articulation':return
        for kind in ('position','velocity'):
            if row.get('api')=='get_dof_'+kind+'_targets':
                self.target_getter_counts[r][kind]+=1
                require(self.target_getter_counts[r][kind]<=self.target_getter_limits[r], 'Per-kind per-robot target getter cap exceeded')
                require(sum(sum(v.values()) for v in self.target_getter_counts)<=self.target_getter_total,'Coupled target getter cap exceeded')

    def _get(self,r,scope,api,shape,clock):
        row=self.getters[r].get(scope+'.'+api)
        require(row is not None and same(row['before_clock'],clock) and same(row['after_clock'],clock),
            'initial parameter lacks current getter: '+scope+'.'+api)
        value=np.asarray(row['packet']['values'],float)
        require(value.shape==shape,'initial parameter shape differs: '+api)
        return value

    def _parameters(self,r,row):
        context=self.context['robots'][r];clock=row['clock'];identity=self.children[r]['articulation'];e=row['evidence']
        values={api:self._get(r,'articulation',api,shape,clock) for api,shape in PARAMETERS.items()}
        bids=[identity['body_names'].index(n) for n in BODY_NAMES];jids=[identity['joint_names'].index(n) for n in JOINT_NAMES]
        masses=values['get_masses'][0,bids];coms=values['get_coms'][0,bids];inertias=values['get_inertias'][0,bids].reshape(7,3,3)
        bodies={}
        for i,name in enumerate(BODY_NAMES):
            expected=context['expected']['bodies'][name]
            tensor=checked_physx_body_inertia(inertias[i],coms[i,3:],context['info']['bodies'][name]['diagonalInertia'])
            wanted=np.asarray(expected.get('inertia3x3',expected.get('inertia')),float)
            require(np.isclose(masses[i],expected['mass'],rtol=1e-5,atol=1e-6)
                and np.allclose(coms[i,:3],expected['com'],rtol=0,atol=1e-5)
                and np.allclose(tensor,wanted,rtol=1e-4,atol=1e-6),'original body parameters differ: '+name)
            eigen=np.linalg.eigvalsh(tensor)
            require(eigen[0]>0 and eigen[0]+eigen[1]>=eigen[2]-1e-6,'original inertia validity differs')
            bodies[name]=dict(mass=float(masses[i]),com=coms[i].tolist(),inertia=tensor.tolist())
        config=context['configuration'];pd=context['selected_pd']
        require(np.isclose(masses.sum(),config_value(config,'EXPECTED_TOTAL_MASS_KG'),rtol=1e-5,atol=1e-6),'total native mass differs')
        expected=dict(get_dof_limits=JOINT_LIMITS,get_dof_stiffnesses=pd['stiffness'],get_dof_dampings=pd['damping'],
            get_dof_max_forces=config_value(config,'EFFORT_LIMITS'),get_dof_max_velocities=[config_value(config,'VELOCITY_LIMIT')]*6,
            get_dof_friction_coefficients=[0.]*6,get_dof_armatures=[0.]*6)
        joints={}
        for api,wanted in expected.items():
            actual=values[api][0,jids];rtol=0 if api in ('get_dof_friction_coefficients','get_dof_armatures') else 1e-4
            require(np.allclose(actual,wanted,rtol=rtol,atol=1e-6),'original joint parameter differs: '+api)
            joints[api]=actual.tolist()
        require(same(e['bodies'],bodies) and same(e['joints'],joints) and e['total_mass_kg']==float(masses.sum())
            and e['body_order']==list(BODY_NAMES) and e['joint_order']==list(JOINT_NAMES),'parameter admission does not match raw getters')

    def _carrier_parameters(self,clock):
        for r in self.robots:
            mass=self._get(r,'carrier','get_masses',(1,1),clock)[0,0]
            com=self._get(r,'carrier','get_coms',(1,7),clock)[0]
            inertia=self._get(r,'carrier','get_inertias',(1,9),clock)[0].reshape(3,3)
            require(mass==1. and np.allclose(com,[0,0,0,0,0,0,1],atol=1e-6,rtol=0)
                and np.allclose(inertia,np.eye(3)*.01,atol=1e-6,rtol=0),'carrier original mass/COM/inertia differs')

    def _contact_identity(self,r,name,item):
        own=paths(r,scenario=self.scenario);info=self.context['robots'][r]['info'];bodies=info['body_paths']
        peer_paths=[]
        for other in self.robots:
            if other==r:continue
            peer=paths(other,scenario=self.scenario)
            peer_paths.extend([peer['robot']+'/'+n for n in BODY_NAMES]+[peer['carrier']])
        peer_paths.extend(self.context['robots'][r].get('static_obstacle_paths',()))
        if name=='carrier':sensor=own['carrier'];filters=[*bodies.values(),self.context['robots'][r]['ground_path'],*peer_paths]
        else:
            sensor=bodies[name];index=BODY_NAMES.index(name)
            filters=[bodies[n] for i,n in enumerate(BODY_NAMES) if abs(index-i)>1]
            if name!='agv':filters.append(self.context['robots'][r]['ground_path'])
            filters.extend([own['carrier'],*peer_paths])
        require(item['sensor_paths']==[sensor] and item['sensor_count']==1 and item['filter_count']==len(filters)
            and len(item['filter_paths'])==len(filters) and set(item['filter_paths'])==set(filters),
            'initial own/peer contact mapping differs')
        require(item['native_view_id'] not in self.contact_views,'contact children alias')
        self.contact_views.add(item['native_view_id'])

    def finish(self):
        self.verified=self.failure is None
        self.complete=bool(self.verified and self.initial is not None and self.boundaries>0 and self.active is None and not self.native_failures)
        return self.summary()

    def summary(self):
        return dict(name='m2_native_provenance',verified=self.verified,complete=self.complete,
            first_failure=self.failure,initial_parameters_checked=sorted(self.parameter_checks),
            common_source_boundaries=self.boundaries,exact_contact_views=len(self.contact_views),getter_count=self.getter_count,
            getter_api_return_counts=[dict(v) for v in self.getter_api_counts],
            target_getter_attempt_counts=self.target_getter_counts,target_getter_limits=list(self.target_getter_limits),
            target_getter_total_limit=self.target_getter_total,
            native_failures=copy.deepcopy(self.native_failures),pending_sync=None if self.active is None else self.active['sequence'],
            retained_getter_packets=sum(len(v) for v in self.getters),retained_source_payloads=0,
            scope='native identity, original parameters and common scene sync; numeric/physics/business companions required',native_operations=0)

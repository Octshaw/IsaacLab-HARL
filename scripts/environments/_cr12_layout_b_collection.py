"""Bounded policy forward + original reward/R3-A collector for a finite probe.

No update, returns, checkpoint, reset-after-time-limit, or training configuration.
"""
import torch
import numpy as np
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_bounded_policy_representation as R
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_bounded_policy_actions as A
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_bounded_policy_models as M
from isaaclab_tasks.direct.scan_mobile_manipulator import assignment_bounded_policy_history as H
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_event_proposal_adapter import EventProposalAdapter
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_profile import Cr12LearningProfileV1
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_cr12_learning_contract import Cr12TeamRewardLedgerV1

def array_metadata(owners):
    """Observe existing dict/MRO-slot arrays without copying or moving their data.

    Repeated references to the same object are aliases and counted once. Distinct
    array views retain their logical size; this is not a storage/RSS/VRAM measure.
    """
    rows=[];seen={}
    for name,owner in owners:
        fields=set(getattr(owner,'__dict__',{}))
        for cls in type(owner).__mro__:
            slots=cls.__dict__.get('__slots__',())
            for field in ((slots,) if isinstance(slots,str) else slots):
                if field.startswith('__') and not field.endswith('__'):
                    field='_'+cls.__name__.lstrip('_')+field
                fields.add(field)
        for field in sorted(fields-{'__dict__','__weakref__'}):
            value=getattr(owner,field,None)
            if not (torch.is_tensor(value) or isinstance(value,np.ndarray)):continue
            key=name+'.'+field;alias=seen.get(id(value));seen.setdefault(id(value),key)
            size=value.numel()*value.element_size() if torch.is_tensor(value) else value.nbytes
            rows.append(dict(owner=name,field=field,shape=list(value.shape),dtype=str(value.dtype),
                bytes=size,alias_of=alias,counted_bytes=size if alias is None else 0))
    return rows

class LayoutBProbeCollection:
    def __init__(self,bridge):
        if not bridge.scenario.probe_only:raise ValueError('Probe collection requires explicit non-training scope')
        self.bridge=bridge;self.current=self.models=self.collector=None
        self.last_call=None;self.admission=None
        self.version='layout_b_untrained_bounded_probe_seed20261114'
        self.slots=bridge.scenario.execution_contract()['business_transition_limit']
        self.ledger=Cr12TeamRewardLedgerV1(run_instance_id=bridge.run_instance_id,
            current_read_port=bridge.domain.current_read_port,max_transitions=self.slots)

    def identity(self):
        return dict(method='bounded_probe',scope='PROBE_ONLY',policy_seed=20261114,
            policy_state='fresh untrained bounded actors; inference and collection only',update_count=0)

    def lift(self,bundle):
        b=self.bridge;s=bundle.evidence_snapshot
        actual=R.ActualPolicyIdentity(instance_id=b.run_instance_id,
            taskset_id=b.scenario._document['task_source']['taskset_sha256'],
            robots=tuple(R.EntitySlot(f'cr12_{r}',r,r) for r in range(3)),
            tasks=tuple(R.EntitySlot(f'task_{t}',t,t) for t in range(50)),canonical_identity=s.identity)
        observation=R.project_bounded_policy_observation(snapshot=s,actual=actual,capacity=R.PolicyCapacity(10,300))
        return A.lift_bounded_policy_decision(observation=observation,decision=bundle)

    def select(self,bundle):
        if self.current is None:
            self.current=self.lift(bundle)
            args=Cr12LearningProfileV1().model_args()
            with torch.random.fork_rng(devices=[]):
                torch.manual_seed(20261114)
                self.models=M.build_bounded_policy_models(observation=self.current.observation,model_args=args,device='cpu')
            args.update(episode_length=self.slots,n_rollout_threads=1,gamma=.999,gae_lambda=1.,use_gae=True,use_proper_time_limits=True)
            self.collector=H.BoundedHistoryCollector(buffer_args=args,initial=self.current,
                source_namespace=self.bridge.run_instance_id,behavior_policy_version=self.version)
            allocations=array_metadata([(f'actor_{i}',v) for i,v in enumerate(self.collector.actor_storages)]+[('critic',self.collector.critic_buffer)])
            self.bridge._emit('layout_b_probe_collector_allocation',K=self.slots,H=self.bridge.business_interval_limit,
                arrays=allocations,logical_array_bytes=sum(v['counted_bytes'] for v in allocations),
                scope='dict and inherited slots; object aliases counted once, distinct views logical sizes; excludes models/Python/allocator; not RSS or VRAM')
            self.rnn=torch.zeros(1,10,*self.models.rnn_shape);self.critic_rnn=torch.zeros(1,*self.models.rnn_shape)
        with torch.no_grad():
            sample=A.sample_bounded_policy_actions(models=self.models,decision=self.current,rnn_states=self.rnn,
                masks=torch.ones(1,10,1),deterministic=True)
            self.values,self.next_critic_rnn=M.bounded_policy_values(models=self.models,
                observation=self.current.observation,rnn_states=self.critic_rnn,masks=torch.ones(1,1))
        mapped=A.map_bounded_policy_actions(sample=sample,observation=self.current.observation)
        self.resolved=A.resolve_bounded_policy_proposals(receipt=mapped,adapter=EventProposalAdapter(self.bridge.profile),
            current_publication=self.bridge.current(),current_open_window_view=self.bridge.domain.interstep_fence_read_port.read())
        self.rnn=sample.next_rnn_states
        self.last_call=dict(raw_capacity=sample.policy_raw_capacity.tolist(),raw_actual=mapped.resolver_raw_actual.tolist(),
            decision_valid_mask=self.current.decision_valid_mask.tolist(),scope='PROBE_ONLY')
        return mapped.resolver_raw_actual,mapped.decoded_actual,self.resolved.resolution

    def begin_reward(self,step):
        self.admission=self.ledger.begin_transition(admitted_publication=self.bridge._admission.admitted_publication,physics_step_before=step)

    def complete_reward(self,outcome,step):
        self.reward=self.ledger.complete_transition(admission=self.admission,outcome=outcome,physics_step_after=step)
        self.admission=None
        return self.reward

    def complete(self,result):
        effective=A.bind_bounded_effective_result(resolver_result=self.resolved,authoritative_result=result)
        reward=H.capture_bounded_reward_evidence(effective=effective,ledger=self.ledger,ledger_receipt=self.reward)
        terminal=bool(result.terminal_historical_payload)
        next_decision=None if terminal else self.lift(self.bridge.capture_learning_bundle())
        self.collector.append(slot=self.collector.next_slot,effective=effective,reward=reward,next_decision=next_decision,
            value_preds=self.values,next_critic_rnn=self.next_critic_rnn,behavior_policy_version=self.version,
            terminal_without_reset=terminal)
        self.current=next_decision;self.critic_rnn=self.next_critic_rnn
        self.bridge._emit('layout_b_probe_collector_commit',slot=self.collector.next_slot-1,
            reward=self.reward.team_reward,transition_key=list(self.reward.transition_key),
            actual_M=3,actual_N=50,capacity_M=10,capacity_N=300,update_count=0,
            scope='PROBE_ONLY_NOT_FORMAL_TRAINING',terminal_count=len(result.terminal_historical_payload))

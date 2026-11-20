"""CPU-only bounded full-state continuation, including fresh A then fresh B."""
from contextlib import ExitStack
import copy
import importlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_assignment_bounded_policy_update as r3b

api=importlib.import_module(r3b.f.PACKAGE+".assignment_bounded_policy_checkpoint")
cp=api.checkpoint


def canonical(value):
    if isinstance(value,dict):
        return {str(type(k).__name__)+":"+str(k):canonical(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):
        return tuple(canonical(v) for v in value)
    return value


def dg(value):
    return api.digest(canonical(value))


def snapshot(state):
    models=state.models
    vn=r3b.returns.canonical_live_valuenorm_state_v1(state.value_normalizer)
    return dict(actors=[dg(a.actor.state_dict()) for a in models.actors],
        actor_adam=[dg(a.actor_optimizer.state_dict()) for a in models.actors],
        critic=dg(models.critic.critic.state_dict()),critic_adam=dg(models.critic.critic_optimizer.state_dict()),
        valuenorm=dg(vn),progression=state.progression.state.to_mapping(),
        continuation=dg(state.state_dict()),rng=dg(state._rng_state()),
        adam_steps=[list(sorted(set(r3b.steps(a.actor_optimizer)))) for a in models.actors],
        critic_steps=list(sorted(set(r3b.steps(models.critic.critic_optimizer)))),
        lr=[a.actor_optimizer.param_groups[0]["lr"] for a in models.actors]+[models.critic.critic_optimizer.param_groups[0]["lr"]])


def state_for(stream,*,K=4,task_actor=2,task=2):
    profile=r3b.r2.profiles.Cr12LearningProfileV1()
    models=r3b.models_for(stream,active_task_actor=task_actor,task=task)
    vn=r3b.ValueNorm(1)
    vn.update(torch.tensor([[2.],[6.]]))
    args=profile.algo_args()
    args.update(episode_length=K,n_rollout_threads=1)
    return api.BoundedOptimizationState(models=models,value_normalizer=vn,model_args=profile.model_args(),
        algo_args={"train":profile.train_args(K),"algo":profile.algo_args()},buffer_args=args,
        total_update_count=12,order_seed_base=0,reward_contract="controlled_cpu_D12_fixture_v1",
        rng_sources=("python","numpy","torch_cpu"),
        generators={"instance_selection":torch.Generator(device="cpu").manual_seed(199)})


def history_for(state,stream):
    return r3b.r3a.history.BoundedHistoryCollector(buffer_args=state.buffer_args,initial=stream.current,
        source_namespace=stream.name,behavior_policy_version="cpu-policy-update-"+str(state.progression.state.next_update_index))


def draws(state,*,preview=False):
    if preview:
        rng=state._rng_state()
        py=random.Random(); py.setstate(rng["python"])
        nr=np.random.RandomState(); ns=list(rng["numpy"]); ns[1]=np.asarray(ns[1],dtype=np.uint32); nr.set_state(tuple(ns))
        tr=torch.Generator(device="cpu"); tr.set_state(rng["torch_cpu"])
        gr=torch.Generator(device="cpu"); gr.set_state(rng["generators"]["instance_selection"])
        return [py.random(),float(nr.random_sample()),float(torch.rand((),generator=tr)),int(torch.randint(1,9,(),generator=gr))]
    return [random.random(),float(np.random.random_sample()),float(torch.rand(())),
            int(torch.randint(1,9,(),generator=state.generators["instance_selection"]))]


def perturb_instance(state,stream,values=None):
    values=draws(state) if values is None else values
    stream.problem["viewpoint_pos"]+=values[1]+values[2]+values[3]*.1
    stream.current=stream.capture()
    return values[0]*.1


def make_a():
    a=r3b.SmallStream(2,4,"process-A-small",mixed=True)
    state=state_for(a)
    delta=perturb_instance(state,a)
    owner=state.begin_rollout(history_for(state,a))
    r3b.record(owner,a,reward=.2+delta,complete=True)
    b=r3b.SmallStream(3,5,"process-A-large")
    b.problem["feasible_mask"][:,1]=False
    perturb_instance(state,b)
    r3b.record(owner,a,reward=.5,timeout=True,next_stream=b)
    r3b.record(owner,b,reward=-.1)
    r3b.record(owner,b,reward=.8)
    transaction=state.update(repository_head=r3b.HEAD,update_id="r3c-process-A-update-1")
    assert list(state.actor_steps.values()) == [1,0,1,0]
    assert transaction.transaction_success
    return state,b


def worker(role,root):
    torch.set_num_threads(2)
    random.seed(321 if role=="a" else 987)
    np.random.seed(321 if role=="a" else 987)
    torch.manual_seed(472 if role=="a" else 987)
    # Use the real stochastic HAPPO sampler (the older helper defaults to deterministic).
    original_sample=r3b.r2.sample
    def stochastic(models,decision,deterministic=True):
        return original_sample(models,decision,deterministic=False)
    with patch.object(r3b.r2,"sample",side_effect=stochastic):
        if role=="a":
            state,stream=make_a()
            before=snapshot(state)
            lifecycle=stream.domain.current_read_port.read_current()
            save=state.save(root/"checkpoint",kind=api.OPTIMIZATION_STATE)
            assert snapshot(state)==before
            assert stream.domain.current_read_port.read_current() is lifecycle
            validated=state.validate(root/"checkpoint")
            assert validated.manifest["schema"]==cp.OPTIMIZATION_CHECKPOINT_SCHEMA_V2
            receipt=dict(pid=os.getpid(),save_state=before,expected_draws=draws(state,preview=True),
                generation=save.generation,manifest_sha256=save.manifest_sha256,
                generation_directory=str(save.generation_directory),
                actual_scales=[[x["M_actual"],x["N_actual"]] for x in state.metadata["actual_instances"]],
                actor_steps=list(state.actor_steps.values()),episode_active=state.metadata["episode_active"],
                consumed_d12=state.metadata["consumed_d12"],completed_episodes=state.metadata["completed_episodes"],
                order=state.metadata["last_transaction"]["order"],same_process_save_unchanged=True)
            (root/"a.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
        else:
            a=json.loads((root/"a.json").read_text(encoding="utf-8"))
            stream=r3b.SmallStream(2,4,"process-B-new-taskset")
            state=state_for(stream)
            state.load(root/"checkpoint")
            loaded=snapshot(state)
            assert loaded==a["save_state"],"A-save/B-load complete state equality"
            actual_draws=draws(state)
            assert actual_draws==a["expected_draws"],"actual RNG continuation"
            delta=perturb_instance(state,stream,actual_draws)
            inactive_weights=dg(state.models.actors[2].actor.state_dict())
            inactive_adam=dg(state.models.actors[2].actor_optimizer.state_dict()["state"])
            owner=state.begin_rollout(history_for(state,stream),restart=True)
            lr2=state.models.actors[0].actor_optimizer.param_groups[0]["lr"]
            for reward in (.1+delta,.4,-.2,.6):
                r3b.record(owner,stream,reward=reward)
            state.update(repository_head=r3b.HEAD,update_id="r3c-process-B-update-2")
            assert list(state.actor_steps.values())==[2,1,1,0]
            assert state.critic_steps==2
            assert dg(state.models.actors[2].actor.state_dict())==inactive_weights
            assert dg(state.models.actors[2].actor_optimizer.state_dict()["state"])==inactive_adam
            assert state.progression.state.completed_update_index==2
            assert state.metadata["interrupted_episodes"]==1 and state.metadata["restart_count"]==1
            assert state.metadata["completed_episodes"]==a["completed_episodes"]
            event=state.metadata["restart_events"][0]
            assert event["generated_reward"]==0 and event["generated_terminal"] is False
            receipt=dict(pid=os.getpid(),loaded_state=loaded,final_state=snapshot(state),rng_continuity=True,
                actor_steps=list(state.actor_steps.values()),critic_steps=state.critic_steps,
                lr2=lr2,order=state.metadata["last_transaction"]["order"],
                consumed_d12=state.metadata["consumed_d12"],completed_episodes=state.metadata["completed_episodes"],
                restart_events=state.metadata["restart_events"],trained_inactive_preserved=True)
            (root/"b.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")


class BoundedCheckpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.temp=tempfile.TemporaryDirectory(prefix="bounded-r3c-")
        cls.root=Path(cls.temp.name).resolve()
        # Cleanup is only this newly created, verified temporary subtree.
        assert cls.root.parent==Path(tempfile.gettempdir()).resolve()
        cls.addClassCleanup(cls.temp.cleanup)
        for role in ("a","b"):
            run=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--worker",role,str(cls.root)],
                cwd=Path(__file__).resolve().parents[3],capture_output=True,text=True,timeout=120)
            (cls.root/(role+".log")).write_text(run.stdout+run.stderr,encoding="utf-8")
            if run.returncode:
                raise AssertionError(f"fresh worker {role} exit {run.returncode}:\n{run.stdout}\n{run.stderr}")
        cls.a=json.loads((cls.root/"a.json").read_text(encoding="utf-8"))
        cls.b=json.loads((cls.root/"b.json").read_text(encoding="utf-8"))
        assert cls.a["pid"]!=cls.b["pid"]!=os.getpid()
        print("R3C_FRESH_PROCESS_RESULT="+json.dumps(dict(process_a=cls.a,process_b=cls.b),sort_keys=True))

    def test_fresh_process_complete_state_and_continuation(self):
        self.assertEqual(self.a["save_state"],self.b["loaded_state"])
        self.assertEqual(self.a["actor_steps"],[1,0,1,0])
        self.assertEqual(self.b["actor_steps"],[2,1,1,0])
        self.assertEqual(self.b["critic_steps"],2)
        self.assertEqual(self.a["save_state"]["adam_steps"],[[1.],[],[1.],[]])
        self.assertEqual(self.b["final_state"]["adam_steps"],[[2.],[1.],[1.],[]])
        self.assertAlmostEqual(self.a["save_state"]["lr"][0],.0005*(1-1/12))
        self.assertAlmostEqual(self.b["lr2"],.0005*(1-2/12))
        self.assertNotEqual(self.b["final_state"]["valuenorm"],self.b["loaded_state"]["valuenorm"])
        for i in (0,1):
            self.assertNotEqual(self.b["final_state"]["actors"][i],self.b["loaded_state"]["actors"][i])
            self.assertNotEqual(self.b["final_state"]["actor_adam"][i],self.b["loaded_state"]["actor_adam"][i])
        self.assertNotEqual(self.b["final_state"]["critic"],self.b["loaded_state"]["critic"])
        self.assertTrue(self.b["rng_continuity"])
        self.assertEqual(self.a["order"],[0,1,3,2])
        self.assertEqual(self.b["order"],[1,3,2,0])
        self.assertEqual(self.b["consumed_d12"],8)

    def test_strict_success_boundary_and_partial_rejection(self):
        stream=r3b.SmallStream(1,1,"strict-success")
        state=state_for(stream,K=1,task_actor=0,task=0)
        owner=state.begin_rollout(history_for(state,stream))
        with self.assertRaisesRegex(Exception,"completed Reviewed"):
            state.save(self.root/"partial",kind=api.OPTIMIZATION_STATE)
        r3b.record(owner,stream,reward=1.,complete=True)
        self.assertEqual(int(owner.history.records[-1].terminal_correlation.termination_reason[0,0]),1)
        state.update(repository_head=r3b.HEAD,update_id="strict-success-update")
        before=snapshot(state)
        state.save(self.root/"strict",kind=api.STRICT_BOUNDARY)
        self.assertEqual(before,snapshot(state))
        fresh=r3b.SmallStream(2,4,"strict-new-instance")
        target=state_for(fresh,K=1)
        target.load(self.root/"strict")
        self.assertEqual(snapshot(target),before)
        self.assertEqual(target.metadata["episode_active"],[False])
        target.begin_rollout(history_for(target,fresh),restart=True)
        self.assertEqual(target.metadata["interrupted_episodes"],0)
        self.assertEqual(target.metadata["completed_episodes"],1)

    def test_incompatible_and_incomplete_load_preserves_target(self):
        target=state_for(r3b.SmallStream(3,5,"negative-target"))
        before=snapshot(target)
        for field,value in (("capacity",[5,8]),("policy_schema","wrong-schema"),
                            ("action_codec","wrong-codec"),("actor_slot_order",list(reversed(target.names)))):
            old=target.semantic_config[field]
            target.semantic_config[field]=value
            with self.assertRaisesRegex(Exception,"semantic reconstruction configuration mismatch"):
                target.load(self.root/"checkpoint")
            target.semantic_config[field]=old
            self.assertEqual(snapshot(target),before)
        with self.assertRaisesRegex(Exception,"latest.json is missing"):
            target.load(self.root/"missing-checkpoint")
        self.assertEqual(snapshot(target),before)
        artifact=self.root/"checkpoint"/"generation_00000000"/"continuation"/"state.pt"
        original=artifact.read_bytes()
        try:
            artifact.write_bytes(b"incomplete continuation artifact")
            with self.assertRaisesRegex(Exception,"digest mismatch"):
                target.load(self.root/"checkpoint")
            self.assertEqual(snapshot(target),before)
        finally:
            artifact.write_bytes(original)

    def test_runtime_rng_and_optimizer_apply_rollback(self):
        target=state_for(r3b.SmallStream(2,4,"rollback-target"))
        before=snapshot(target)
        def fail(phase):
            if phase=="after_all_components":
                # All restored components, including RNG/progression, must roll back.
                assert target.progression.state.completed_update_index==1
                raise RuntimeError("controlled complete-apply failure")
        with self.assertRaisesRegex(cp.OptimizationCheckpointLoadError,"TARGET_ROLLED_BACK"):
            target.load(self.root/"checkpoint",apply_failure_injector=fail)
        self.assertEqual(snapshot(target),before)
        self.assertFalse(target.guard.snapshot().active_load)
        target.load(self.root/"checkpoint")
        self.assertEqual(snapshot(target),self.a["save_state"])

    def test_adam_history_groups_moments_and_missing_entries(self):
        target=state_for(r3b.SmallStream(2,4,"adam-target"))
        validated=target.validate(self.root/"checkpoint")
        saved=dict(validated.actor_optimizer_states)
        empty=saved[target.names[1]]
        cp._validate_adam_state(empty,target.models.actors[1].actor_optimizer,label="empty",expected_steps=0)
        with self.assertRaisesRegex(Exception,"populated"):
            cp._validate_adam_state(empty,target.models.actors[1].actor_optimizer,label="legacy")
        faults=[]
        bad=copy.deepcopy(saved[target.names[0]]); bad["state"].pop(next(iter(bad["state"]))); faults.append(bad)
        bad=copy.deepcopy(saved[target.names[0]]); next(iter(bad["state"].values()))["step"].fill_(2); faults.append(bad)
        bad=copy.deepcopy(saved[target.names[0]]); next(iter(bad["state"].values()))["exp_avg"]=torch.zeros(1); faults.append(bad)
        bad=copy.deepcopy(empty); bad["param_groups"][0]["params"].pop(); faults.append(bad)
        bad=copy.deepcopy(empty); bad["param_groups"][0]["eps"]=99.; faults.append(bad)
        for i,bad in enumerate(faults):
            with self.assertRaises(cp.OptimizationCheckpointValidationError):
                cp._validate_adam_state(bad,target.models.actors[0 if i<3 else 1].actor_optimizer,
                    label="corrupt",expected_steps=1 if i<3 else 0)
        wrong_lr=copy.deepcopy(validated.actor_optimizer_states)
        wrong_lr[0][1]["param_groups"][0]["lr"]=.9
        with self.assertRaisesRegex(Exception,"LR disagrees"):
            target.validate_checkpoint_state(validated.continuation_state,validated.progression,
                optimizer_states=wrong_lr,critic_optimizer_state=validated.critic_optimizer_state)

    def test_failed_extended_save_preserves_previous_pointer(self):
        state,stream=make_a()
        root=self.root/"atomic-failure"
        state.save(root,kind=api.OPTIMIZATION_STATE)
        pointer=(root/"latest.json").read_bytes()
        before=snapshot(state)
        def fail(phase):
            if phase=="after_generation_publish":
                raise RuntimeError("controlled publish failure")
        with self.assertRaisesRegex(RuntimeError,"controlled publish failure"):
            state.save(root,kind=api.OPTIMIZATION_STATE,failure_injector=fail)
        self.assertEqual((root/"latest.json").read_bytes(),pointer)
        self.assertEqual(snapshot(state),before)
        self.assertEqual(state.validate(root).generation,0)
        self.assertFalse(list(root.glob(".generation*")))
        with self.assertRaisesRegex(Exception,"episode boundary"):
            state.save(root,kind=api.STRICT_BOUNDARY)


if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--worker":
        worker(sys.argv[2],Path(sys.argv[3]).resolve())
    else:
        unittest.main(verbosity=2)

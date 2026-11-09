"""CPU metadata/schema/model/ValueNorm interface checks, never an update."""
from dataclasses import replace
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import torch

from test_cr12_lifecycle_execution_adapter import module

P = module("assignment_cr12_learning_profile")
SC = module("assignment_event_profile_schema_contract_v2")
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"scripts/environments"))
import _cr12_policy_profile as evaluation


class LearningProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile=P.build_cr12_learning_profile_v1()
        cls.old_evaluation=evaluation.profile_manifest()
        import gymnasium as gym
        import numpy as np
        from harl.algorithms.actors.happo import HAPPO
        from harl.algorithms.critics.v_critic import VCritic
        torch.random.default_generator.manual_seed(evaluation.CPU_TEST_SEED)
        actors=tuple(HAPPO(cls.profile.model_args(),gym.spaces.Box(-np.inf,np.inf,shape=(145,),dtype=np.float32),
            gym.spaces.Discrete(5),device=torch.device("cpu")) for _ in range(2))
        critic=VCritic(cls.profile.model_args(),gym.spaces.Box(-np.inf,np.inf,shape=(143,),dtype=np.float32),device=torch.device("cpu"))
        def describe(network):
            return dict(layers=[dict(kind="Linear",input=m.in_features,output=m.out_features)
                for m in network.modules() if isinstance(m,torch.nn.Linear)],dtype=str(next(network.parameters()).dtype))
        manifest=dict(schema=cls.profile.schema_descriptor(),share_param=False,actor_dimension=145,critic_dimension=143,action_dimension=5,
            actor_args=cls.profile.model_args(),critic_args=cls.profile.model_args(),actor_models=[describe(a.actor) for a in actors],
            critic_model=describe(critic.critic),optimizer_updates_executed=0)
        cls.models=SimpleNamespace(actors=actors,critic=critic,manifest=manifest)

    def test_real_canonical_v2_dimensions_order_and_normalization(self):
        schema=self.profile.schema_descriptor()
        self.profile.validate_schema(schema)
        self.assertEqual((schema["actor_schema"]["dimension"],schema["critic_schema"]["dimension"]),(145,143))
        scale=schema["scale_contract"]
        self.assertEqual(tuple(scale["ordered_agent_names"]),("cr12_0","cr12_1"))
        self.assertEqual(tuple(scale["ordered_task_ids"]),(0,1,2,3))
        self.assertEqual((scale["scene_env_spacing"],scale["episode_horizon_steps"]),(1.,420))
        self.assertIsNone(self.profile.to_metadata()["schema_feature_extension"])

    def test_actual_cpu_models_have_independent_parameters_and_exact_layers(self):
        self.profile.validate_model_manifest(self.models.manifest)
        actor0=tuple(self.models.actors[0].actor.parameters())
        actor1=tuple(self.models.actors[1].actor.parameters())
        self.assertTrue(all(a is not b and a.data_ptr()!=b.data_ptr() for a,b in zip(actor0,actor1)))
        self.assertTrue(all(p.device.type=="cpu" and p.dtype==torch.float32 for p in actor0+actor1))
        self.assertEqual(self.models.manifest["optimizer_updates_executed"],0)

    def test_ValueNorm_constructor_and_read_only_roundtrip_do_not_update_statistics(self):
        from harl.common.valuenorm import ValueNorm
        vn=ValueNorm(1,device=torch.device("cpu"))
        before={k:v.detach().clone() for k,v in vn.state_dict().items()}
        values=torch.tensor([[.2],[.4]],dtype=torch.float32)
        restored=vn.denormalize(vn.normalize(values))
        self.assertEqual(tuple(restored.shape),(2,1))
        self.assertTrue(bool(torch.isfinite(restored).all()))
        self.assertTrue(all(torch.equal(before[k],v) for k,v in vn.state_dict().items()))
        self.assertTrue(self.profile.to_metadata()["value_normalizer"]["required"])

    def test_live_model_gate_reads_actual_parameters_and_leaves_all_state_unchanged(self):
        from harl.common.valuenorm import ValueNorm
        vn=ValueNorm(1,device=torch.device("cpu"))
        networks=tuple(a.actor for a in self.models.actors)+(self.models.critic.critic,vn)
        before=[{k:v.detach().clone() for k,v in net.state_dict().items()} for net in networks]
        rng=torch.random.get_rng_state().clone()
        report=self.profile.validate_live_models(actors=self.models.actors,critic=self.models.critic,live_value_normalizer=vn)
        self.assertEqual(report,dict(device="cpu",actors=2,shared_parameters=False,value_normalizer=True))
        self.assertTrue(torch.equal(rng,torch.random.get_rng_state()))
        self.assertTrue(all(torch.equal(old[k],v) for old,net in zip(before,networks) for k,v in net.state_dict().items()))
        self.assertTrue(all(not a.actor_optimizer.state for a in self.models.actors))
        self.assertFalse(self.models.critic.critic_optimizer.state)

    def test_live_model_gate_rejects_shared_actor_and_missing_or_wrong_ValueNorm(self):
        from harl.common.valuenorm import ValueNorm
        vn=ValueNorm(1,device=torch.device("cpu"))
        with self.assertRaisesRegex(P.Cr12LearningContractError,"shared_parameters"):
            self.profile.validate_live_models(actors=(self.models.actors[0],)*2,critic=self.models.critic,live_value_normalizer=vn)
        for invalid in (None,ValueNorm(2,device=torch.device("cpu"))):
            with self.assertRaisesRegex(P.Cr12LearningContractError,"live_valuenorm"):
                self.profile.validate_live_models(actors=self.models.actors,critic=self.models.critic,live_value_normalizer=invalid)

    def test_old_evaluation_defaults_and_seed_remain_unchanged(self):
        self.assertEqual(evaluation.profile_manifest(),self.old_evaluation)
        self.assertEqual(evaluation.FORMAL_SEED,20261009)
        self.assertFalse(self.old_evaluation["value_normalizer_created"])
        self.assertEqual(self.old_evaluation["actor_args"]["ppo_epoch"],5)
        self.assertEqual(self.profile.to_metadata()["update_candidate"]["actor_epochs"],1)
        self.assertEqual([a.ppo_epoch for a in self.models.actors],[1,1])
        self.assertEqual(self.models.critic.critic_epoch,1)

    def test_actual_constructor_config_and_exact_length_args(self):
        self.assertEqual(self.profile.algo_args()["gae_lambda"],1.)
        self.assertEqual(self.profile.algo_args()["gamma"],.999)
        self.assertEqual(self.profile.train_args(7),dict(episode_length=7,n_rollout_threads=1,use_valuenorm=True))
        bad=dict(self.models.manifest,actor_args=evaluation.model_args())
        with self.assertRaisesRegex(P.Cr12LearningContractError,"model_config"):
            self.profile.validate_model_manifest(bad)
        args=self.profile.model_args(); args["hidden_sizes"][0]=1
        self.assertEqual(self.profile.model_args()["hidden_sizes"],[256,256])

    def test_metadata_is_json_safe_defensive_and_exactly_compatible(self):
        metadata=json.loads(json.dumps(self.profile.to_metadata(),allow_nan=False))
        self.profile.validate_metadata(metadata)
        original=self.profile.fingerprint
        metadata["reward"]["formula"]="0"
        with self.assertRaisesRegex(P.Cr12LearningContractError,"profile_metadata"):
            self.profile.validate_metadata(metadata)
        self.assertEqual(self.profile.fingerprint,original)

    def test_old_cardinality_reward_schema_and_order_are_not_compatible(self):
        for path,value in (("dimensions",dict(E=1,M=3,N=12,actor=1,critic=1,action=13)),
                           ("ordered_task_ids",[3,2,1,0]), ("reward",{"formula":"old"})):
            metadata=self.profile.to_metadata(); metadata[path]=value
            with self.assertRaises(P.Cr12LearningContractError): self.profile.validate_metadata(metadata)
        schema=self.profile.to_metadata()["schema"]
        schema["actor_schema"]["dimension"]=146
        with self.assertRaisesRegex(P.Cr12LearningContractError,"profile_schema"):
            self.profile.validate_schema(schema)

    def test_budgets_are_candidate_metadata_with_separate_lifetimes(self):
        p=P.build_cr12_learning_profile_v1(collector_capacity=16,episode_count=2,process_transition_limit=32)
        b=p.to_metadata()["budgets"]
        self.assertEqual(b["camera_lifetime_requests_per_robot"],4)
        self.assertEqual(b["requests_per_robot_per_episode"],2)
        self.assertEqual(b["process_business_physics_ticks"],384)
        self.assertEqual(p.episode_transition_limit,420)
        self.assertNotEqual(p.fingerprint,self.profile.fingerprint)

    def test_invalid_budget_and_timebase_are_rejected(self):
        for kwargs in (dict(collector_capacity=0),dict(episode_count=True),dict(collector_capacity=2049),
                       dict(control_decimation=6),dict(physics_dt_seconds=float("nan")),dict(episode_transition_limit=421)):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(P.Cr12LearningContractError): P.build_cr12_learning_profile_v1(**kwargs)

    def test_observed_counter_evidence_keeps_import_separate_from_real_physics(self):
        online=P.Cr12LearningCounterEvidenceV1(1,2,7,84,2,7,0)
        self.assertIs(online.validate(profile=self.profile,effective_length=7,completed_episodes=2),online)
        moved=replace(online,storage_imports=7)
        self.assertIs(moved.validate(profile=self.profile,effective_length=7,completed_episodes=2,transferred=True),moved)
        self.assertEqual(moved.business_transitions,online.business_transitions)
        self.assertEqual(moved.collector_consumptions,online.collector_consumptions)

    def test_fake_resets_ticks_consume_or_import_counts_are_rejected(self):
        valid=P.Cr12LearningCounterEvidenceV1(1,2,7,84,2,7,0)
        for bad in (replace(valid,admitted_resets=2),replace(valid,logical_rebuilds=1),
                    replace(valid,business_physics_ticks=86),replace(valid,collector_consumptions=14),
                    replace(valid,storage_imports=7),replace(valid,business_transitions=8)):
            with self.subTest(bad=bad):
                with self.assertRaises(P.Cr12LearningContractError):
                    bad.validate(profile=self.profile,effective_length=7,completed_episodes=2)


if __name__=="__main__":
    unittest.main()

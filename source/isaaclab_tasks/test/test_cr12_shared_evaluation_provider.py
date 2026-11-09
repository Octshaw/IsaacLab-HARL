"""Formal original provider semantics and isolated persistent CPU RNG."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'scripts/environments'))
import torch
from _cr12_shared_evaluation_provider import ProposalProvider,original_solver


class SharedProviderTests(unittest.TestCase):
    def problem(self):
        return dict(num_envs=1,num_agents=2,num_viewpoints=4,
            cost_matrix=torch.tensor([[[1.,1.,2.,3.],[1.,2.,3.,4.]]]),
            available_mask=torch.ones((1,2,4),dtype=torch.bool))

    def test_nearest_original_row_order_tie_and_decoded_domain(self):
        p=ProposalProvider();answer=p.solve(self.problem())
        self.assertEqual(answer.tolist(),[[0,1]])
        problem=self.problem();problem['available_mask'][:]=False
        self.assertEqual(p.solve(problem).tolist(),[[-1,-1]])
        self.assertEqual(p.calls,2)
        for key in ('solver_wall_ns','solver_process_cpu_ns','solver_calling_thread_cpu_ns'):
            self.assertGreaterEqual(p.last_call[key],0)
        self.assertNotIn('solver_cpu_ns',p.last_call)

    def test_seed17_persists_across_calls_and_restores_external_rng(self):
        p=ProposalProvider('seeded_random',17);before=torch.get_rng_state().clone()
        actual=[]
        for _ in range(12):
            actual.append(p.solve(self.problem()).tolist())
            self.assertTrue(torch.equal(before,torch.get_rng_state()))
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(17);solver=original_solver('seeded_random')()
            expected=[solver.solve(self.problem()).tolist() for _ in range(12)]
        self.assertEqual(actual,expected)
        self.assertGreater(len({repr(x) for x in actual}),1)
        self.assertEqual(p.calls,12)

    def test_provider_scope_rejects_unapproved_method_and_seed(self):
        for method,seed in (('greedy',None),('nearest',17),('seeded_random',18)):
            with self.subTest(method=method,seed=seed),self.assertRaises(ValueError):ProposalProvider(method,seed)


if __name__=='__main__':unittest.main(verbosity=2)

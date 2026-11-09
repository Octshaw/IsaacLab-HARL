"""Synthetic CPU mathematics only: never formal CR12 rollout returns."""
import unittest

import torch
from harl.common.valuenorm import ValueNorm

from test_cr12_lifecycle_execution_adapter import module

GAE = module("assignment_event_gae_returns")
CONTRACT = module("assignment_lifecycle_transition_contract")
Reason = CONTRACT.TerminationReason


def synthetic_returns(rewards, reasons, *, values=None, next_value=5., timeout_values=None, normalizer=None):
    length = len(rewards)
    reason = torch.tensor(reasons, dtype=torch.int64).reshape(length, 1, 1)
    masks = torch.ones((length+1, 1, 1), dtype=torch.float32)
    masks[1:] = (reason == int(Reason.NONE)).to(torch.float32)
    timeout_mask = reason == int(Reason.TIME_LIMIT)
    return GAE.compute_event_gae_returns_v2(
        rewards=torch.tensor(rewards, dtype=torch.float32).reshape(length, 1, 1),
        value_preds=torch.tensor(values or [0.]*(length+1), dtype=torch.float32).reshape(length+1, 1, 1),
        next_value=torch.tensor([[next_value]], dtype=torch.float32), masks=masks,
        termination_reason=reason, timeout_bootstrap_masks=timeout_mask,
        timeout_bootstrap_value_preds=torch.tensor(timeout_values or [0.]*length, dtype=torch.float32).reshape(length, 1, 1),
        gamma=.999, gae_lambda=1., value_normalizer=normalizer)


class Cr12SyntheticReturnContractTests(unittest.TestCase):
    def test_true_terminal_zero_bootstrap_for_both_reasons(self):
        for reason in (Reason.ALL_TASKS_COMPLETED, Reason.NO_FEASIBLE_TASKS_REMAIN):
            with self.subTest(reason=reason):
                result = synthetic_returns([1.], [reason], values=[10., 0.], next_value=999.)
                torch.testing.assert_close(result.returns.flatten(), torch.tensor([1.]))

    def test_timeout_uses_old_episode_value_and_breaks_trace(self):
        result = synthetic_returns([2., 300.], [Reason.TIME_LIMIT, Reason.ALL_TASKS_COMPLETED],
            values=[20., 30., 0.], next_value=999., timeout_values=[7., 0.])
        torch.testing.assert_close(result.returns.flatten(), torch.tensor([8.993, 300.]))

    def test_ordinary_cut_uses_current_next_value_without_done(self):
        result = synthetic_returns([3.], [Reason.NONE], values=[30., 0.], next_value=5.)
        torch.testing.assert_close(result.returns.flatten(), torch.tensor([7.995]))

    def test_two_complete_episodes_do_not_share_gae_trace(self):
        result = synthetic_returns([1., 2., 100., 200.],
            [Reason.NONE, Reason.ALL_TASKS_COMPLETED, Reason.NONE, Reason.ALL_TASKS_COMPLETED])
        torch.testing.assert_close(result.returns.flatten(), torch.tensor([2.998, 2., 299.8, 200.]))

    def test_fresh_valuenorm_denormalization_is_read_only(self):
        normalizer = ValueNorm(1, device=torch.device("cpu"))
        before = {key: value.clone() for key, value in normalizer.state_dict().items()}
        result = synthetic_returns([1.], [Reason.ALL_TASKS_COMPLETED],
            values=[10., 0.], normalizer=normalizer)
        torch.testing.assert_close(result.returns.flatten(), torch.tensor([1.]))
        for key, value in normalizer.state_dict().items():
            self.assertTrue(torch.equal(before[key], value))


if __name__ == "__main__":
    unittest.main()

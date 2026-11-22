"""Shared production runtime and bounded optimizer, with synthetic plant/Kit IO."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import test_cr12_shared_runtime_integration as shared
import torch
import test_cr12_bounded_continuous_training as c3a
from _cr12_native_bounded_training import NativeTrainingHost
from _cr12_demo_spec import current_contract
from isaaclab_tasks.direct.scan_mobile_manipulator.assignment_bounded_policy_representation import PolicyCapacity
from run_cr12_native_bounded_training import optimize


class FixtureHost(NativeTrainingHost):
    def start_episode(self):
        contract = current_contract('staggered-multidirection-demo')
        camera = shared.SharedCameraFixture
        with patch.object(shared, 'CpuProfile', lambda scenario: contract), patch.object(
                shared, 'SharedCameraFixture', lambda **kw: camera(scenario=contract.load_scenario(), **kw)):
            self.fixture = shared.SharedRuntimeFixture()
        # This fixture's evaluation sinks recompute its seeded_random baseline.
        # Retain its numeric source reviewer; the real bounded transaction
        # checks behavior/Authority/collector identity for this policy.
        self.fixture.cpu_journal.sinks = [self.fixture.numeric]
        r = self.fixture.runtime
        r.run_instance_id = f'cpu-host-{len(self.stages)}'
        r.profile.training_horizon = 24
        r.profile.training_capacity = PolicyCapacity(4, 8)
        self.resources = {'runtime': r}
        def outer_steps():
            while self.fixture.advance():
                if getattr(self, 'stop_after_three', False) and r.bridge.counts['business_intervals'] == 3:
                    return
                yield r
        self.steps = outer_steps()
        self.pump_to_pause()
        self.stages.append(dict(namespace=r.run_instance_id))
        self.last_boundary = self.stamp()
        return r.bounded_episode

    def close_episode(self, *, replace=False):
        r = self.resources['runtime']
        if replace:
            assert r.bridge.finished and r.bridge.counts['terminal_ack_count'] == 1
            assert r.bounded_parked and not r.current_boundary_handoff.permit
        r.close_camera()
        self.fixture.close()


class NativeHostTests(unittest.TestCase):
    def test_parked_update_permission_and_partial_slot(self):
        with tempfile.TemporaryDirectory() as directory:
            host = FixtureHost(None, Path(directory), None, None)
            episode = host.start_episode()
            try:
                gate = host.resources['runtime'].current_boundary_handoff
                with self.assertRaisesRegex(Exception, 'lacks prior'):
                    gate.begin(gate.outer + 1)
                host.stop_after_three = True
                driver = c3a.ContinuousTests().driver(episode, K=3, no_claim=True)
                with self.assertRaisesRegex(RuntimeError, 'before decision boundary'):
                    driver.run_update(advance_d12=host.advance_d12, next_episode=host.next_episode)
                self.assertEqual(episode.bridge.counts['business_intervals'], 3)
                self.assertFalse(host.slots)
                self.assertEqual(driver.state.active_rollout.history.next_slot, 0)
                self.assertEqual(driver.state.critic_steps, 0)
                self.assertTrue(driver.state.guard.snapshot().poisoned)
            finally:
                host.close_episode()

    def test_host_clock_and_two_updates(self):
        threads = torch.get_num_threads()
        self.addCleanup(torch.set_num_threads, threads)
        head = subprocess.check_output(['git','rev-parse','HEAD'], cwd=shared.ROOT, text=True).strip()
        with tempfile.TemporaryDirectory() as directory:
            host = FixtureHost(None, Path(directory), None, None)
            episode = host.start_episode()
            try:
                optimize(host, episode, head)
                self.assertEqual([row['intervals'] for row in host.slots], [12]*6)
                self.assertEqual(len({tuple(row['receipt']) for row in host.slots}), 6)
                self.assertEqual([row['terminal'] for row in host.slots], [False, True]*3)
                self.assertEqual([row['reason'] for row in host.updates], [[0,3,0], [3,0,3]])
                self.assertEqual([row['consumed_d12'] for row in host.updates], [3,6])
                self.assertEqual([row['checkpoint_kind'] for row in host.updates],
                                 ['optimization_state','strict_boundary'])
                self.assertEqual(len(host.stages), 4)
                for row in host.updates:
                    self.assertEqual(row['paused_boundary'], row['after_update'])
                    self.assertTrue(row['validated'])
            finally:
                host.close_episode()

"""CPU Probe callback through the production MRO to a counting NumPy device."""
import inspect
import json
import unittest
from unittest.mock import Mock

import numpy as np

from test_cr12_high_configuration_probe import Fixture, c
import _cr12_high_configuration_drive_pair as pair
from _cr12_arm_positioning_session import controller_state
from _cr12_mounted_numpy_adapter import MountedAdapterError


class ForceDevice:
    """Only the two raw force ports are replaced. Keep their storage across ticks."""
    def __init__(self, view, mode):
        self.storage = np.array([view.fixture.configuration.EFFORT_LIMITS], dtype=np.float32)
        self.mode = mode
        self.calls = []
        self.stack = []
        self.written = []
        view.get_dof_max_forces = self.get
        view.set_dof_max_forces = self.set

    def get(self):
        self.calls.append("get")
        return self.storage

    def set(self, values, indices):
        self.calls.append("set")
        self.stack = [frame.function for frame in inspect.stack()]
        assert values.shape == (1, 6) and values.dtype == np.float32 and values.flags.c_contiguous
        assert indices.dtype == np.uint32 and indices.tolist() == [0]
        self.written.append(values.copy())
        if self.mode == "exception":
            raise RuntimeError("synthetic force port exception")
        if self.mode != "mismatch":
            self.storage[:] = values


class PairFixture(Fixture):
    def __init__(self, arm, anchor=None, mode=None):
        super().__init__()
        self.runtime.drive_pair = pair.identity(arm, anchor)
        self.device = ForceDevice(self.ports.art, mode)
        self.mode = mode
        self.start_calls = None

    def sink(self, row):
        if row["event"] == "arm_positioning_n28_switch":
            self.start_calls = len(self.device.calls)
            if self.mode == "indices":
                self.runtime.backend.provider.joint_ids = [0, 2, 1, 3, 4, 5]
        return super().sink(row)

    def short_failure_case(self):
        # Exercise the same callback after a synthetic prefix checkpoint for fault injection.
        self.run_until(1027)
        session = self.runtime.session
        session.commits = session.feedback_count = session.controller.generation = c.PREFIX_STEPS
        session.last_committed.update(command_id=c.PREFIX_STEPS, generation=c.PREFIX_STEPS)
        session.pending = session.command = None
        session.expected_controller = controller_state(session.controller)
        self.step()

    def event(self, name):
        return next(row for row in self.rows if row["event"] == name)


class SwitchTests(unittest.TestCase):
    def test_full_b0_and_d1_probe_dispatch(self):
        anchor = None
        for arm in ("B0", "D1"):
            with self.subTest(arm=arm):
                f = PairFixture(arm, anchor)
                f.run_until(3950)
                r, device = f.runtime, f.device
                before, returned, after = [f.event(event) for event in
                    ("r3_force_before", "r3_force_set_return", "r3_force_readback")]
                self.assertIs(type(r.backend), pair.DrivePairAdapter)
                self.assertIsInstance(r.backend, c.HighConfigurationAdapter)
                self.assertEqual(r.route_submitted, 903)
                self.assertEqual((r.session.c0, r.prefix_feedback, r.session.commits), (1025, 2925, 2926))
                self.assertEqual(before["clock"][0], 3950)
                self.assertEqual(before["clock"], after["readback_clock"])
                self.assertEqual((before["names"], before["joint_indices"]), (pair.NAMES, list(range(6))))
                self.assertEqual(before["before_nm"], [20, 60, 30, 10, 10, 5])
                expected = [20, 60, 30, 10, 10, 5] if arm == "B0" else [20, 100, 48.5, 10, 10, 5]
                self.assertEqual((before["requested_nm"], after["after_nm"]), (expected, expected))
                self.assertEqual(device.calls[f.start_calls:], ["get", "set", "get"])
                self.assertEqual(len(device.written), 1)
                np.testing.assert_array_equal(device.written[0], [expected])
                self.assertEqual((returned["stage"], returned["returned"]), ("BACKEND_SETTER_RETURNED", None))
                self.assertEqual((after["stage"], after["setter_calls"], after["getter_calls"]),
                                 ("POST_WRITE_READBACK_MATCHED", 1, 2))
                self.assertEqual(device.stack[:2], ["set", "write_experimental_max_forces_once"])
                self.assertIn("_callback", device.stack)
                self.assertIn("callback", device.stack)
                self.assertEqual(r.session.deceleration.q0.tolist(), before["nominal_anchor"]["position"])
                if arm == "B0":
                    anchor = before["active"]
                else:
                    self.assertEqual(before["nominal_anchor"], anchor)
                # Replay the transaction and then the original legacy callback at the same clock.
                with self.assertRaisesRegex(Exception, "already attempted"):
                    r.backend.write_experimental_max_forces_once(r, r.last_sample, {}, {})
                f.demo._on_physics_step(c.H)
                self.assertEqual(device.calls.count("set"), 1)
                print(json.dumps(dict(arm=arm, adapter=type(r.backend).__name__, caller=device.stack[:4][::-1],
                    boundary=before["clock"], ids=before["joint_indices"], before=before["before_nm"],
                    requested=expected, dtype=before["dtype"], returned=returned["returned"],
                    after=after["after_nm"], ports=device.calls[f.start_calls:], stage=after["stage"])), flush=True)

    def test_failures_stop_before_deceleration_submission(self):
        anchor = dict(position=[0.] * 6, velocity=[0.] * 6)
        for mode, ports, outcome, message in (
            ("exception", ["get", "set"], "BACKEND_SETTER_CALLED", "synthetic force port exception"),
            ("mismatch", ["get", "set", "get"], "POST_WRITE_READBACK_MISMATCHED", "getter differs"),
            ("indices", [], "WRITE_FAILED_BEFORE_BACKEND", "name/index mapping differs"),
        ):
            with self.subTest(mode=mode):
                f = PairFixture("D1", anchor, mode)
                f.short_failure_case()
                r = f.runtime
                failure = f.event("r3_force_failure")
                self.assertEqual(failure["outcome"], outcome)
                self.assertIn(message, failure["message"])
                self.assertEqual(r.first_failure["message"], failure["message"])
                self.assertEqual(f.device.calls[f.start_calls:], ports)
                self.assertEqual(failure["setter_returns"], int(mode == "mismatch"))
                self.assertEqual(r.session.commits, 2925)
                self.assertIsNone(r.session.pending)
                self.assertEqual(r.decel_feedback, 0)
                if mode == "mismatch":
                    self.assertEqual(f.event("r3_force_readback")["after_nm"], [20, 60, 30, 10, 10, 5])
                else:
                    self.assertFalse(any(row["event"] == "r3_force_readback" for row in f.rows))
                f.step()
                self.assertEqual(f.device.calls.count("set"), ports.count("set"))
                print(json.dumps(dict(fault=mode, outcome=outcome, ports=ports,
                    exception=failure["exception"], message=failure["message"], decel_feedback=0)), flush=True)

    def test_read_only_dispatch_and_nonexperiment(self):
        f = Fixture()
        f.run_until(1)
        self.assertIs(type(f.runtime.backend), c.HighConfigurationAdapter)
        self.assertFalse(hasattr(f.runtime.backend, "write_experimental_max_forces_once"))
        for api in ("set_dof_max_forces", "set_dof_positions", "set_dof_velocities",
                    "set_dof_stiffnesses", "set_dof_dampings", "set_dof_friction_coefficients",
                    "set_dof_armatures", "set_other"):
            with self.subTest(api=api):
                probe = PairFixture("B0")
                probe.run_until(1)
                operation = Mock()
                with self.assertRaisesRegex(MountedAdapterError, "forbids every runtime mutation"):
                    probe.runtime.backend._call("articulation", api, operation)
                operation.assert_not_called()
        self.assertEqual(list(inspect.signature(pair.DrivePairAdapter.write_experimental_max_forces_once).parameters),
                         ["self", "runtime", "sample", "targets", "source_ref"])

    def test_invalid_force_or_experiment_identity(self):
        for field, bad in (("requested_nm", [1.] * 6), ("experiment", "N30")):
            with self.subTest(field=field):
                f = PairFixture("B0")
                f.runtime.drive_pair[field] = bad
                f.step()
                self.assertIn("identity or force values differ", f.runtime.first_failure["message"])
                self.assertEqual(f.device.calls, [])

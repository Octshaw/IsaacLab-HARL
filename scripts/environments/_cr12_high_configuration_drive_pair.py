"""R3 single-boundary drive experiment, reachable only by its frozen pair arms."""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np

from _cr12_high_configuration_probe import Deceleration, HighConfigurationAdapter, PREFIX_STEPS, require

ROOT = Path(__file__).resolve().parents[2]
GROUP = ROOT / "logs/scan_assignment/20261123_cr12_phys_r3_drive_pair"
CONFIG = Path(__file__).parent / "configs/cr12_physical_dynamics_candidate_r2_v1.json"
NAMES = [f"joint_{i}" for i in range(1, 7)]


def identity(arm, anchor=None):
    require(arm in ("B0", "D1"), "Unknown R3 arm")
    config = json.loads(CONFIG.read_bytes())
    require(config["units"]["force"] == "Nm", "R2 maxForce unit changed")
    candidates = config["candidates"]
    base = candidates["D0"]["max_force_nm"]
    changed = candidates["D1"]["max_force_nm"]
    require(base == [20,60,30,10,10,5] and changed == [20,100,48.5,10,10,5], "R2 limits changed")
    require(candidates["D1"]["classification"] == "EXPERIMENTAL_DRIVE_HYPOTHESIS", "D1 identity changed")
    require((arm == "B0") == (anchor is None), "Only D1 consumes B0's target anchor")
    if anchor is not None:
        for k in ("position", "velocity"):
            v = np.asarray(anchor[k], dtype=np.float32)
            require(v.shape == (6,) and np.isfinite(v).all(), "Invalid paired target anchor")
    return dict(experiment="CR12-PHYS-R3", arm=arm, before_nm=base,
                requested_nm=base if arm == "B0" else changed, b0_anchor=anchor)


class DrivePairAdapter(HighConfigurationAdapter):
    """One six-axis force update on the mounted view at the paired switch."""

    def __init__(self, *args, drive_pair, **kwargs):
        spec = identity(drive_pair["arm"], deepcopy(drive_pair["b0_anchor"]))
        require(spec == drive_pair, "R3 experiment identity or force values differ")
        super().__init__(*args, **kwargs)
        self._pair_spec = spec
        self._force_attempted = False
        self._force_setter_calls = 0
        self._force_setter_returns = 0

    def write_experimental_max_forces_once(self, runtime, sample, targets, source_ref):
        spec = self._pair_spec
        require(not self._force_attempted, "R3 force transaction already attempted")
        self._force_attempted = True
        session = self.arm_session
        clock = tuple(sample["clock"])
        getters = 0
        stage = "WRITE_REQUESTED"

        def emit(event, **fields):
            runtime.emit(dict(event=event, stage=stage, experiment=spec["experiment"], arm=spec["arm"],
                              clock=list(clock), generation=session.controller.generation if session else None,
                              source_ref=source_ref, unit="Nm", getter_calls=getters,
                              setter_calls=self._force_setter_calls, setter_returns=self._force_setter_returns,
                              **fields))

        def get():
            def read():
                nonlocal getters
                getters += 1
                return view.get_dof_max_forces()
            result = self._call("articulation", "get_dof_max_forces", read, array=True)
            require(result.shape == (1, 6), "Unexpected maxForce getter shape")
            return result.copy()

        try:
            emit("r3_force_request", requested_nm=spec["requested_nm"])
            require(runtime.backend is self and runtime.drive_pair == spec and session is runtime.session
                    and session is not None, "R3 adapter/session owner differs")
            require(session.feedback_count == session.commits == session.controller.generation == PREFIX_STEPS
                    and session.pending is None and session.command is None and session.deceleration is not None
                    and session.switch_record["clock"] == list(clock), "R3 switch requires completed prefix")
            context = runtime.capture_context()
            self._arm_context(context)
            view = self.articulation
            ids = list(self.provider.joint_ids)
            names = list(view.shared_metatype.dof_names)
            require(view.count == 1 and len(names) == 6 and sorted(ids) == list(range(6))
                    and [names[j] for j in ids] == NAMES, "R3 articulation name/index mapping differs")
            self._validate_sample(sample)
            active = {k: np.asarray(targets[k]["packet"]["values"])[0, ids].tolist()
                      for k in ("position", "velocity")}
            require(active["position"] == list(session.last_committed["q_cmd"])
                    and active["velocity"] == list(session.last_committed["dq_cmd"]), "R3 active target differs")
            anchor = spec["b0_anchor"] or active
            before = get()
            request = before.copy()
            request[0, ids] = spec["requested_nm"]
            emit("r3_force_before", before_native=before, before_nm=before[0, ids], requested_native=request,
                 requested_nm=request[0, ids], dtype=str(request.dtype), instance_indices=[0], names=names,
                 joint_indices=ids, root_paths=sample["identity"]["root_paths"], view_id=hex(id(view)),
                 active=active, nominal_anchor=anchor, actual_q=sample["q"], actual_dq=sample["dq"],
                 root_pose=sample["root_pose"], previous=session.last_committed, context=context)
            require(np.array_equal(before[0, ids], spec["before_nm"]), "Unexpected original maxForce")
            native_values = request.copy()
            setter = view.set_dof_max_forces
            indices = np.array([0], np.uint32)
            # The mounted guard binds the original view, owner, stage and public clock.
            # Force writes have their own counts; the arm command ledger owns q/v targets only.
            require(self._guard() == clock, "R3 force write crossed its source boundary")
            stage = "BACKEND_SETTER_CALLED"
            self._force_setter_calls += 1
            returned = setter(native_values, indices)
            self._force_setter_returns += 1
            stage = "BACKEND_SETTER_RETURNED"
            emit("r3_force_set_return", previous_stage="BACKEND_SETTER_CALLED",
                 returned=returned, returned_clock=list(self._clock()))
            require(returned is not False, "Dynamic maxForce setter explicitly returned False")
            require(self._guard() == clock, "R3 force setter crossed its source boundary")
            after = get()
            require(self._guard() == clock, "R3 force readback crossed its source boundary")
            matched = np.array_equal(after, request)
            stage = "POST_WRITE_READBACK_MATCHED" if matched else "POST_WRITE_READBACK_MISMATCHED"
            emit("r3_force_readback", after_native=after, after_nm=after[0, ids], readback_clock=list(self._clock()))
            require(matched, "Dynamic maxForce getter differs from requested values")
            session.deceleration = Deceleration(anchor["position"], anchor["velocity"])
        except Exception as exc:
            emit("r3_force_failure", last_stage=stage,
                 outcome=stage if self._force_setter_calls else "WRITE_FAILED_BEFORE_BACKEND",
                 exception=type(exc).__name__, message=str(exc))
            raise

    def summary(self, *, compact=False):
        result = super().summary(compact=compact)
        result["experimental_max_force"] = dict(arm=self._pair_spec["arm"],
            setter_calls=self._force_setter_calls, setter_returns=self._force_setter_returns)
        return result

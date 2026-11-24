"""Exercise the actual preparation paths without access to old run directories."""
import builtins
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))


def test_representative_and_tuning_freeze_without_history(monkeypatch):
    import _cr12_m2_a_representative as m2
    import _cr12_r4_d1_representative as r4
    import _cr12_r7_d1_k1 as r7
    import supervise_cr12_full_arm_tuning as tuning

    # File verification uses the matching installed SDK and user-managed CR12
    # USDs. These CPU-only prepares never call prepare_attempt or launch Kit.
    if not tuning.t.GAIN_SOURCE.is_file():
        pytest.skip("The archived tuning SDK is required for full freeze validation")
    inputs = json.loads((tuning.PRE / "isolated_inputs_v1.json").read_bytes())
    if any(not (ROOT / key).is_file() for key in inputs["asset_sha256"] if not key.startswith("sdk/")):
        pytest.skip("Full preparation requires the external CR12 asset set")
    history = ROOT / "logs/scan_assignment"
    original_open = io.open

    def without_history(file, *args, **kwargs):
        if isinstance(file, (str, Path)) and Path(file).resolve().is_relative_to(history):
            pytest.fail(f"Preparation opened historical data: {file}")
        return original_open(file, *args, **kwargs)

    monkeypatch.setattr(io, "open", without_history)
    monkeypatch.setattr(builtins, "open", without_history)
    with tempfile.TemporaryDirectory(dir=ROOT, prefix="cpu_cr12_inputs_") as folder:
        base = Path(folder)
        for module, name in ((m2, "GROUP"), (r4, "R4_GROUP"), (r7, "R7_GROUP")):
            group = (base / name).relative_to(ROOT).as_posix()
            monkeypatch.setattr(module, name, group)
            record = json.loads(module.prepare().read_bytes())
            assert record["run_group"]["output_relative_path"] == group
        monkeypatch.setattr(tuning.t, "GROUP", base / "tuning")
        config = json.loads(tuning.C1.read_bytes())
        gains = {key: config[key] for key in ("kp", "kd", "max_force")}
        record = tuning.freeze(tuning.t.GROUP / "case", "C1", "a2", gains)
        assert not any(key.startswith("logs/") for key in record["direct_input_sha256"])
        # Canonical projection of the independently archived R8 C1 A2 inputs.
        payload = {key: record[key] for key in ("common", "cases", "goal", "seed", "settings")}
        data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        assert hashlib.sha256(data).hexdigest() == "d82d28dd4bc89ed8b9d09d58c4d3a46c840c0f942e4cd30f2912043b2b77ccd0"

"""CPU checks for the mounted CR12 drive reference. No Kit or physics initialization."""
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/environments"))
import _cr12_mounted_transfer_scene as scene

HISTORICAL = ROOT / "logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02"


def test_migration_matches_archived_selection_and_source_binding():
    files = [HISTORICAL / name for name in ("result.json", "preflight.json")]
    if not all(path.is_file() for path in files):
        pytest.skip("Historical migration comparison requires the local October receipts")
    result, preflight = [json.loads(path.read_bytes()) for path in files]
    selected, config = scene.selected_configuration()
    # JSON representation also distinguishes integer/float values and preserves array order.
    assert json.dumps(selected, sort_keys=True) == json.dumps(result["pd_selection"], sort_keys=True)
    assert scene.am.JOINT_NAMES == tuple(f"joint_{i}" for i in range(1, 7))
    for field, expected in [("stiffness", config.STIFFNESS), ("damping", config.DAMPING),
                            ("effort_limits", config.EFFORT_LIMITS)]:
        assert tuple(selected[field]) == expected
    assert selected["velocity_limit"] == config.VELOCITY_LIMIT
    path = scene.CONFIG.relative_to(ROOT).as_posix()
    bindings = [mapping[path] for mapping in preflight.values() if isinstance(mapping, dict) and path in mapping]
    digest = hashlib.sha256(scene.CONFIG.read_bytes()).hexdigest()
    assert bindings and all(value == digest for value in bindings)
    assert json.loads(scene.PD_REFERENCE.read_bytes())["config_source_sha256"] == {path: digest}


def test_production_selection_without_historical_inputs(monkeypatch, tmp_path):
    original_open = Path.open

    def without_history(path, *args, **kwargs):
        if path.is_relative_to(HISTORICAL):
            pytest.fail(f"Production PD selection opened historical input {path}")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", without_history)
    monkeypatch.chdir(tmp_path)
    selected, _ = scene.selected_configuration()
    assert selected["name"] == "baseline" and selected["changed_joints"] == []


def test_missing_reference_has_no_fallback(monkeypatch, tmp_path):
    missing = tmp_path / "missing-pd.json"
    monkeypatch.setattr(scene, "PD_REFERENCE", missing)
    with pytest.raises(FileNotFoundError) as error:
        scene.selected_configuration()
    assert Path(error.value.filename) == missing


@pytest.mark.parametrize("change", ["selection", "gain_order", "source_digest"])
def test_invalid_reference_rejected(monkeypatch, tmp_path, change):
    reference = json.loads(scene.PD_REFERENCE.read_bytes())
    message = "original configuration disagree"
    if change == "selection":
        reference["pd_selection"]["name"] = "other"
    elif change == "gain_order":
        reference["pd_selection"]["stiffness"].reverse()
    else:
        reference["config_source_sha256"][scene.CONFIG.relative_to(ROOT).as_posix()] = "0" * 64
        message = "does not bind current config source"
    path = tmp_path / "pd.json"
    path.write_text(json.dumps(reference), encoding="utf-8")
    monkeypatch.setattr(scene, "PD_REFERENCE", path)
    with pytest.raises(ValueError, match=message):
        scene.selected_configuration()

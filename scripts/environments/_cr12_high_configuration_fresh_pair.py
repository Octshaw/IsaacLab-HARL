"""Frozen path and reviewed B0 target binding for the fresh R3-R2 pair."""
import hashlib
import json
from pathlib import Path

from _cr12_high_configuration_drive_pair import CONFIG, ROOT, identity

GROUP = ROOT / "logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def config(arm):
    assert arm in ("B0", "D1")
    levels = read(CONFIG)["candidates"]
    return dict(experiment="CR12-PHYS-R3-R2", arm=arm, group=GROUP.relative_to(ROOT).as_posix(),
                output=(GROUP/arm/"attempt_01").relative_to(ROOT).as_posix(),
                requested_nm=levels["D0" if arm == "B0" else "D1"]["max_force_nm"],
                anchor_source="B0/repro/native_anchor.json" if arm == "D1" else None)


def reviewed_targets(report, replay):
    """Match the writer observations to the original independent command replay."""
    assert report["arm"] == "B0" and report["parameter_readback_verified"]
    assert replay["verified"] and not replay["errors"] and replay["carrier_targets"] == 903
    assert replay["prefix_feedback"] == 2925
    events = report["events"]
    before, ret, after = (events[k] for k in ("r3_force_before", "r3_force_set_return", "r3_force_readback"))
    switch = replay["switch"]
    clock = switch["clock"]
    ref = before["source_ref"]
    assert ref["clock"] == before["clock"] == ret["returned_clock"] == after["readback_clock"] == clock
    assert ref["event"] == "mounted_native_sample" and (ref["robot_id"], ref["task_id"]) == (1, 29)
    assert before["generation"] == switch["local_feedback"] == 2925
    assert ret["stage"] == "BACKEND_SETTER_RETURNED" and ret["returned"] is not False
    assert after["stage"] == "POST_WRITE_READBACK_MATCHED"
    assert (after["getter_calls"], after["setter_calls"], after["setter_returns"]) == (2, 1, 1)
    assert before["before_nm"] == before["requested_nm"] == after["after_nm"] == [20,60,30,10,10,5]
    assert ref["journal_sequence"] < events["switch_sequence"] < before["journal_sequence"] < ret["journal_sequence"] < after["journal_sequence"]
    last = switch["last_committed"]
    row, = (r for r in replay["derived"] if r["clock"] == clock)
    targets = dict(position=row["qt"], velocity=row["vt"])
    assert row["source_sequence"] == ref["journal_sequence"] and row["local_feedback"] == 2925
    assert targets == before["active"] == dict(position=last["q_cmd"], velocity=last["dq_cmd"])
    identity("D1", targets)
    return dict(clock=clock, generation=2925, source_ref=ref, readback_sequence=after["journal_sequence"], targets=targets)


def anchor_evidence():
    attempt = GROUP/"B0/attempt_01"
    reviewed = GROUP/"B0/repro/arm_review.json"
    report = read(reviewed)
    prepared = read(GROUP/"B0/repro/preflight_input.json")
    final = read(attempt/"preflight.json")
    assert final["fresh_pair"] == config("B0") and final["drive_pair"] == identity("B0")
    assert {k:v for k,v in final.items() if k != "private_config"} == prepared
    assert report["frozen_sha256"] == digest(attempt/"preflight.json")
    outer = read(attempt/"supervisor_result.json")
    assert outer["app_attempts_consumed"] == 1 and outer["frozen_inputs_unchanged"]
    entry = read(attempt/"result.json")
    assert entry["effective_startup"]["vulkan"] is False and entry["stage_identity"] == report["stage_identity"]
    assert Path(entry["effective_startup"]["user_config"]).resolve() == attempt/"private_config/user.config.json"
    replay_path = attempt/"independent_high_configuration_review.json"
    binding = reviewed_targets(report, read(replay_path))
    sources = [reviewed, replay_path] + [attempt/n for n in
        ("command.json", "preflight.json", "result.json", "supervisor_result.json", "probe_trace.jsonl")]
    return dict(origin="FRESH_NATIVE_REVIEWED_B0", pair=config("B0"), **binding,
                source_sha256={p.relative_to(GROUP).as_posix():digest(p) for p in sources})


def native_anchor():
    path = GROUP/"B0/repro/native_anchor.json"
    if not path.is_file():
        raise FileNotFoundError("D1_ANCHOR_PENDING: fresh reviewed B0 anchor required")
    proof = read(path)
    assert proof == anchor_evidence(), "Fresh B0 anchor or independently hashed source changed"
    return proof["targets"]


def validate(frozen, output):
    spec = frozen["drive_pair"]
    arm = spec["arm"]
    directory = GROUP/arm
    assert frozen["fresh_pair"] == config(arm) == read(directory/"config.json")
    assert output is None or Path(output).resolve() == directory
    assert frozen["fresh_pair"]["requested_nm"] == spec["requested_nm"]
    assert spec == identity(arm, native_anchor() if arm == "D1" else None)
    input_path = directory/"repro/preflight_input.json"
    if input_path.exists() or "private_config" in frozen:
        assert read(input_path) == {k:v for k,v in frozen.items() if k != "private_config"}
    if "private_config" in frozen:
        meta = frozen["private_config"]
        assert meta["source_before"]["sha256"] == frozen["private_source_sha256"]
        assert meta["private_pre_app"]["sha256"] == frozen["private_expected_sha256"]
        assert Path(meta["private_path"]).resolve() == directory/"attempt_01/private_config/user.config.json"
    if arm == "D1":
        anchor_path = GROUP/"B0/repro/native_anchor.json"
        baseline = read(GROUP/"B0/repro/preflight_input.json")
        evidence = dict(baseline["cpu_evidence_sha256"])
        evidence[anchor_path.relative_to(ROOT).as_posix()] = digest(anchor_path)
        assert frozen["cpu_evidence_sha256"] == evidence
        varying = {"drive_pair","fresh_pair","cpu_evidence_sha256","recovery_reason","private_config"}
        assert {k:v for k,v in frozen.items() if k not in varying} == {k:v for k,v in baseline.items() if k not in varying}

"""Prepare the M3/N4 full-cycle Native regression using the original supervised Surface host."""
import argparse
import json
from pathlib import Path

from _cr12_m2_a_representative import contract_from_record, verify_inputs
from _cr12_surface_contract import CONFIG, STARTUP_INPUT, natural_record, select_recording


def prepare(group):
    """Bind the original normal four-task schedule, Force drive, Carrier and all Pair departures."""
    carrier = json.loads((CONFIG.parent / "cr12_carrier_direct_v1.json").read_bytes())
    record = natural_record(STARTUP_INPUT, Path(group), horizon=14400, task_wall=14400,
                            owned_wall=25200, carrier_profile=carrier, observation_vnext=True)
    select_recording(record, "lightweight")
    verify_inputs(record)
    return contract_from_record(record), record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", type=Path, help="Fresh result group, containing attempt_01")
    parser.add_argument("--run", action="store_true", help="Launch using the existing Windows Job supervisor")
    args = parser.parse_args()
    group = args.group.resolve()
    contract, record = prepare(group)
    print(json.dumps(dict(actual=contract.settings["actual"], capacity=contract.settings["capacity"],
                          arm_control=contract.servo_settings["identity"], observation_vnext=contract.observation_vnext,
                          execution=contract.scenario.execution_file, waypoint_pairs=len(contract.departure_waypoints),
                          asset_hashes=len(record["asset_sha256"]), direct_input_hashes=len(record["direct_input_sha256"]),
                          attempt=str(group / "attempt_01"))), flush=True)
    if args.run:
        from run_cr12_native_bounded_training import supervise
        return supervise(group / "attempt_01", representative_record=record)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Explicit sleep-off intervention; reuse the existing owner and physics loop."""
import _cr12_sleep_off_intervention_profile as contract
import run_cr12_mounted_transfer as mounted
from run_cr12_task_station_planar_motion import run_planar


def run_sleep_off(args,frozen,recorder,app,resources):
    return run_planar(args,frozen,recorder,app,resources,candidate_contract=contract)


def main(argv=None):
    from _cr12_sleep_off_intervention_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,
        runner=run_sleep_off,recorder_type=CompactRecorder)


if __name__=='__main__':raise SystemExit(main())
